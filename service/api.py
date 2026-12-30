"""Local tutor inference. Start one worker per model host."""
import logging
from pathlib import Path
from typing import Literal
from contextlib import asynccontextmanager
from threading import BoundedSemaphore
from time import perf_counter
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, ConfigDict, Field

from service import library, diagnostic, progress
from starlette.concurrency import run_in_threadpool
from agents.runtime import CRITIC, MODEL

log = logging.getLogger("uvicorn.error")


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=2000)


class Turn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=4000)


class Conversation(Question):
    document: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    mode: Literal["auto", "teach", "check"] = "auto"
    history: list[Turn] = Field(default_factory=list, max_length=3)


class Course(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    members: list[str] = Field(min_length=1, max_length=100)


class Attempt(BaseModel):
    id: str = Field(max_length=24)
    options: int = Field(default=4, ge=2, le=4)
    choice: str = Field(max_length=100)


class Quiz(BaseModel):
    session: str | None = Field(default=None, pattern="^[a-f0-9-]{36}$")
    focus: str | None = None
    attempts: list[Attempt] = Field(default_factory=list, max_length=3)


class Answer(BaseModel):
    references: list[dict] = Field(default_factory=list)
    reply: str
    intent: str
    model: str
    critic: str


def load_runner():
    from graph.workflow import run_multi_agent
    return run_multi_agent


def model_ready():
    import ollama
    names = {m.model for m in ollama.Client(timeout=2).list().models}
    return MODEL in names or MODEL + ":latest" in names


def create_app(loader=load_runner, probe=model_ready):
    @asynccontextmanager
    async def lifespan(app):
        app.state.run = loader()
        yield

    app = FastAPI(title="Petal PDF tutor", lifespan=lifespan)
    slot = BoundedSemaphore(1)
    registry = CollectorRegistry()
    count = Counter("tutor_requests", "Chat responses", ["status", "intent"], registry=registry)
    latency = Histogram("tutor_duration_seconds", "Chat duration", ["intent"],
                        buckets=(.1, .5, 1, 2, 5, 10, 20, 40, 90, 180), registry=registry)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Check the request fields and use a message of 1 to 2000 characters"}, 422)

    @app.middleware("http")
    async def monitor(request: Request, call_next):
        if request.url.path not in ("/chat", "/conversation"):
            return await call_next(request)
        start = perf_counter()
        response = await call_next(request)
        elapsed = perf_counter() - start
        intent = getattr(request.state, "intent", "unknown")
        count.labels(str(response.status_code), intent).inc()
        latency.labels(intent).observe(elapsed)
        rid = uuid4().hex
        response.headers["X-Request-ID"] = rid
        log.info("chat id=%s status=%d intent=%s seconds=%.3f", rid, response.status_code, intent, elapsed)
        return response

    static = Path(__file__).with_name("static")
    app.mount("/static", StaticFiles(directory=static), name="static")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(static / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        try:
            available = probe()
        except Exception:
            available = False
        if not available:
            raise HTTPException(503, "Configured Ollama model unavailable")
        return {"model": MODEL, "critic": CRITIC}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(registry), headers={"Content-Type": CONTENT_TYPE_LATEST})

    @app.get("/documents")
    def documents():
        return library.listing()

    @app.get("/documents/{key}/pdf")
    def source_pdf(key: str):
        return FileResponse(library.pdf_file(key), media_type="application/pdf",
                            headers={"Content-Security-Policy": "sandbox", "Cache-Control": "no-store"})

    @app.get("/courses/{course}/progress")
    def learning_progress(course: str):
        return progress.dashboard(course, library.graph_for(course))

    @app.get("/courses/{course}/graph")
    def course_graph(course: str):
        return {k: v for k, v in library.graph_for(course).items() if k != "items"}

    @app.post("/courses/{course}/diagnostic")
    def diagnostic_round(course: str, body: Quiz):
        graph = library.graph_for(course)
        if len(graph.get("items", {})) < 2:
            raise HTTPException(422, "This course needs more readable concept passages for a quiz.")
        try:
            results = [diagnostic.grade(graph, a.id, a.choice) for a in body.attempts]
        except ValueError:
            raise HTTPException(422, "Question expired. Restart the quiz.") from None
        answers = {r["label"]: r["correct"] for r in results}
        if len(answers) != len(results):
            raise HTTPException(422, "Repeated question")
        if body.session and results:
            try:
                progress.log(course, body.session, body.attempts, results)
            except ValueError:
                raise HTTPException(409, "Quiz changed. Start a new round.") from None
        question = diagnostic.next_item(graph, answers, body.focus if not results else None)
        missed = [k for k, correct in answers.items() if not correct]
        # Prefer a missed prerequisite over its missed successor.
        review = next((k for k in missed if not any(e["target"] == k and e["source"] in missed
                       for e in graph["edges"])), None)
        return dict(results=results, question=question, review=review,
                    total=min(3, len(graph["items"])))

    @app.post("/courses")
    def create_course(body: Course):
        if not slot.acquire(blocking=False):
            raise HTTPException(429, "Tutor busy")
        try:
            return library.create_course(body.name, body.members)
        finally:
            slot.release()

    @app.post("/documents")
    async def upload(request: Request, name: str):
        if request.headers.get("content-type") != "application/pdf" or not name.lower().endswith(".pdf"):
            raise HTTPException(415, "Select a PDF file.")
        data = bytearray()
        async for part in request.stream():
            if len(data) + len(part) > 20 * 1024 * 1024:
                raise HTTPException(413, "Choose a PDF smaller than 20 MiB.")
            data.extend(part)
        if not data.startswith(b"%PDF-"):
            raise HTTPException(422, "Invalid PDF file.")
        if not slot.acquire(blocking=False):
            raise HTTPException(429, "Tutor busy. Please retry shortly.")
        try:
            return await run_in_threadpool(library.add, data, name)
        finally:
            slot.release()

    @app.post("/conversation")
    def conversation(body: Conversation, request: Request) -> Answer:
        messages = []
        for turn in body.history:
            messages.extend([("human", turn.question), ("ai", turn.answer)])
        return infer(body.message, request, dict(messages=messages, local_only=True, mode=body.mode), body.document)

    @app.post("/chat")
    def chat(body: Question, request: Request) -> Answer:
        return infer(body.message, request, {"messages": [], "local_only": True})

    def infer(message, request, state, document=None):
        if not slot.acquire(blocking=False):
            raise HTTPException(429, "Tutor busy", headers={"Retry-After": "2"})
        try:
            if document:
                state["passages"] = library.retrieve(document, message)
            refs = library.references(state.get("passages", []))
            reply, state = app.state.run(message, state)
            request.state.intent = state["user_intent"]
            return Answer(references=refs, reply=reply, intent=state["user_intent"], model=MODEL, critic=CRITIC)
        except (httpx.TimeoutException, TimeoutError):
            raise HTTPException(504, "Model timed out") from None
        except Exception as exc:
            log.error("Inference failed type=%s", type(exc).__name__)
            raise HTTPException(503, "Inference unavailable") from None
        finally:
            slot.release()

    return app


app = create_app()
