"""Local PDF library. Rebuild indexes from source bytes, never uploaded pickles."""
import os
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

ROOT = Path(os.getenv("PETAL_LIBRARY", "data/uploads"))


def documents():
    return [{"id": p.stem, "name": p.with_suffix(".txt").read_text()}
            for p in sorted(ROOT.glob("*.pdf"), key=lambda p: -p.stat().st_mtime)
            if p.with_suffix(".txt").exists()]


@lru_cache(maxsize=3)
def index(key):
    from langchain_community.document_loaders import PyPDFLoader
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    from langchain_community.vectorstores import FAISS
    from retriever.vector_store import load_vector_store

    path = ROOT / f"{key}.pdf"
    if not path.exists():
        raise FileNotFoundError
    pages = PyPDFLoader(str(path)).load()
    chunks = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100).split_documents(pages)
    if not chunks or len(chunks) > 3000:
        raise ValueError("No text or too many chunks")
    return FAISS.from_documents(chunks, load_vector_store().embeddings)


def add(data, name):
    ROOT.mkdir(parents=True, exist_ok=True)
    key = uuid4().hex
    path = ROOT / f"{key}.pdf"
    try:
        path.write_bytes(data)
        index(key)
        path.with_suffix(".txt").write_text(name)
    except Exception:
        path.unlink(missing_ok=True)
        raise HTTPException(422, "Use a readable, unlocked text PDF under 3,000 passages.") from None
    return {"id": key, "name": name}


def catalog():
    import json
    path = Path("data/db/catalog.json")
    return json.loads(path.read_text()) if path.exists() else []


def retrieve(key, message):
    for entry in catalog():
        if entry["id"] == key:
            from retriever.vector_store import load_vector_store
            store = load_vector_store()
            if entry.get("collection"):
                return store.similarity_search(message, k=4, filter={"course": key}, fetch_k=store.index.ntotal)
            return store.similarity_search(message, k=4, filter={"document": key},
                                           fetch_k=store.index.ntotal)
    for course in uploaded_courses():
        if course["id"] == key:
            return uploaded_index(tuple(course["members"])).similarity_search(message, k=4)
    return index(key).similarity_search(message, k=4)


def uploaded_courses():
    import json
    return [json.loads(p.read_text()) for p in sorted(ROOT.glob("*.course"))]


def listing():
    result = catalog()
    docs = {d["id"]: d for d in documents()}
    for course in uploaded_courses():
        result.append(dict(id=course["id"], course=course["id"], name=course["name"], collection=True))
        for key in course["members"]:
            if key in docs:
                result.append(dict(**docs.pop(key), course=course["id"]))
    return result + list(docs.values())


def create_course(name, members):
    import json
    from service.concepts import build
    from service.diagnostic import items
    from pypdf import PdfReader
    available = {d["id"] for d in documents()}
    for item in uploaded_courses():
        available.difference_update(item["members"])
    if not set(members) <= available or len(set(members)) != len(members):
        raise HTTPException(409, "Use distinct, unassigned uploads.")
    pages = {}
    for key in members:
        for i, page in enumerate(PdfReader(ROOT / f"{key}.pdf").pages, 1):
            text = page.extract_text().strip()
            if text:
                pages[key, i] = text
    course = uuid4().hex
    graph = build(course, pages)
    graph["items"] = items(graph, pages)
    graph.update(name=name, members=members, quiz_version=2)
    tmp = ROOT / f"{course}.tmp"
    tmp.write_text(json.dumps(graph))
    tmp.replace(ROOT / f"{course}.course")
    return {"id": course, "name": name}


@lru_cache(maxsize=8)
def _refresh_items(root, course):
    """Rebuild old uploaded quizzes without rewriting the learner's files."""
    import json
    from pypdf import PdfReader
    from service.diagnostic import items

    doc = json.loads((root / f"{course}.course").read_text())
    pages = {(key, i): p.extract_text() for key in doc["members"]
             for i, p in enumerate(PdfReader(root / f"{key}.pdf").pages, 1)}
    return items(doc, pages)


def graph_for(course):
    import json
    for doc in catalog():
        if doc.get("collection") and doc["id"] == course:
            return json.loads(Path(f"data/db/{course}.json").read_text())
    for doc in uploaded_courses():
        if doc["id"] == course:
            if doc.get("quiz_version") != 2:
                doc["items"] = _refresh_items(ROOT, course)
            return doc
    raise HTTPException(404, "Unknown course")


@lru_cache(maxsize=2)
def uploaded_index(members):
    from langchain_community.vectorstores import FAISS
    from retriever.vector_store import load_vector_store
    from langchain_community.document_loaders import PyPDFLoader
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = []
    for key in members:
        chunks.extend(splitter.split_documents(PyPDFLoader(str(ROOT / f"{key}.pdf")).load()))
    return FAISS.from_documents(chunks, load_vector_store().embeddings)


def pdf_file(key):
    if any(d["id"] == key for d in documents()):
        return ROOT / f"{key}.pdf"
    if any(d["id"] == key and not d.get("collection") for d in catalog()):
        from retriever.vector_store import load_vector_store
        store = load_vector_store()
        for doc_id in store.index_to_docstore_id.values():
            meta = store.docstore.search(doc_id).metadata
            if meta.get("document") == key:
                source = Path(meta["source"]).resolve()
                if source.is_relative_to(Path("data/raw_pdfs").resolve()) and source.is_file():
                    return source
    raise HTTPException(404, "Source unavailable")


def references(passages):
    refs = []
    for doc in passages:
        meta = doc.metadata
        key = meta.get("document") or Path(meta["source"]).stem
        ref = dict(document=key, page=meta["page"]+1)
        if ref not in refs:
            refs.append(ref)
    return refs
