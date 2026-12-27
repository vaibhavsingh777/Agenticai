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
