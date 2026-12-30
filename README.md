# Petal · A local study tutor for course PDFs

Ask questions about your lecture slides, check the pages behind an explanation, and practice with short quizzes. Petal uses your quiz history to suggest what to review next. It runs locally for one learner with Ollama, FastAPI and SQLite.

[System design](docs/architecture.md) · [Experiments and results](docs/experiments.md) · [Engineering decisions](decisions.md) · [Interview walkthrough](docs/interview.md)

## Run locally

Install Docker Desktop and Ollama, then start both. From the project root on macOS, run

```bash
ollama pull llama3.2
mkdir -p data/raw_pdfs
TUTOR_CRITIC=structured docker compose up --build -d
```

Open [Petal](http://localhost:8000/) after [readiness](http://localhost:8000/ready) returns your model. First startup downloads dependencies and MiniLM. Docker Desktop must reach host Ollama at `host.docker.internal:11434`. Use `docker compose logs -f tutor` to inspect startup and `docker compose down` to stop. Avoid deleting the documents volume unless you intend to erase uploaded courses and learning history.

## Study a course

1. Choose **Upload course folder** for up to 100 unlocked text PDFs of up to 20 MiB each. Alternatively put one subfolder per course under `data/raw_pdfs/` and restart the container. A single PDF upload supports chat only. To study one PDF with quizzes, put it in its own folder.
2. Select a course or lecture. Use **Teach me**, **Check my answer** or **Auto**. Expand **Retrieved pages** to open the relevant PDFs. These are passages supplied to the model. They do not guarantee that every claim is supported.
3. Select a concept in **Knowledge graph** or open **Diagnostic quiz**. A round covers up to three topics. Wrong answers favor prerequisites and correct ones favor successors.
4. Open **Learning progress**. Review your recent answers, due topics and estimated mastery. Select a row to practice. Every submitted answer is saved even if the round is closed early.

**Limitations.** The networking graph uses authored prerequisite suggestions and scenario questions. Other courses use TF-IDF terms, page overlap, reading order and fill-in-the-blank questions. At least two usable items are needed. Scanned pages need OCR. Extracted formulas, diagrams and inferred prerequisites may be incomplete. The mastery model uses assumed parameters and repeated questions can inflate estimates.

Generic quizzes skip repeated answers, ambiguous blanks and passages with too little context. Older folder uploads refresh their questions in memory on first use. Restart any quiz that was open during an upgrade.

## Retrieval quality

On nine Computer Networks PDFs, MiniLM retrieved a labeled page in the first four chunks for **27/27 direct questions and 15/27 conversational paraphrases**. The largest open issue is finding the right slide when a learner lacks the technical vocabulary. See the [paired benchmark](docs/experiments.md#computer-networks) for comparisons and limitations.

A [five-way comparison](docs/experiments.md#query-rewriting-and-reranking) across 63 questions found no consistent gain from local Llama 3.2 query rewriting or reranking. Petal keeps the original MiniLM search and avoids the extra model call.

## Data and privacy

Use trusted PDFs. Keep the unauthenticated service on loopback. All browsers share one learner profile, uploaded files and progress. Up to 30 chats stay in each browser and up to three previous exchanges accompany follow-ups. Removing a chat leaves the course and quiz results intact. The optional Streamlit demo in `app.py` uses Wikipedia. The main API skips it.

## Develop and test

Use Python 3.11. The lightweight test suite runs without model downloads. The frontend bundle is checked in for Docker.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-api.txt
python -m unittest discover -s tests
npm --prefix frontend ci
npm --prefix frontend run build
```

For native inference, install `requirements.txt`, run `python -m scripts.index_data`, then `TUTOR_CRITIC=structured python -m uvicorn service.api:app --no-access-log`. Rebuild only from trusted sources because FAISS loading uses pickle. Restart after reindexing. Generated indexes and personal files stay outside Git. For a full browser check with Chrome installed, use `mkdir -p runs && node frontend/smoke.cjs` against the running service.

[Interactive API](http://localhost:8000/docs) · [Prometheus metrics](http://localhost:8000/metrics) · [CI workflow](.github/workflows/tests.yml)
