"""Build a local page-aware index, keeping each lecture independently searchable."""
import hashlib
import json
import re
from pathlib import Path


def clean(text):
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line and
                     line.casefold() != "indian institute of technology kharagpur")


def main():
    from langchain_community.document_loaders import PyPDFLoader
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS

    root = Path("data/raw_pdfs")
    dest = Path("data/db")
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file())
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    from service.concepts import build
    from service.diagnostic import items
    chunks, catalog = [], []
    groups = {}
    files.sort(key=lambda p: re.sub(r"\d+", lambda m: m.group().zfill(8), str(p)))
    for path in files:
        folder = path.relative_to(root).parts[0] if path.parent != root else "Course files"
        course = hashlib.sha256(("course/" + folder).encode()).hexdigest()[:32]
        group = groups.setdefault(course, dict(folder=folder, docs=[], pages={}))
        key = hashlib.sha256(str(path).encode() + path.read_bytes()).hexdigest()[:32]
        pages = PyPDFLoader(str(path)).load()
        seen = set()
        start = len(chunks)
        for page in pages:
            body = clean(page.page_content)
            if not body or body in seen:
                continue
            seen.add(body)
            group["pages"][key, page.metadata["page"] + 1] = body
            page.page_content = body
            page.metadata.update(document=key, lecture=path.name, course=course)
            chunks.extend(splitter.split_documents([page]))
        if len(chunks) > start:
            label = re.sub(r"[_.]+", " ", path.name.removesuffix(".pdf").removesuffix(".pptx"))
            group["docs"].append(dict(id=key, course=course, name=label, pages=len(pages), chunks=len(chunks)-start))
            print(label, len(pages), len(chunks)-start, flush=True)
    embedding = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    if chunks:
        store = FAISS.from_documents(chunks, embedding)
    else:
        import faiss
        from langchain_community.docstore.in_memory import InMemoryDocstore
        store = FAISS(embedding, faiss.IndexFlatL2(len(embedding.embed_query("dimension"))),
                      InMemoryDocstore(), {})
    store.save_local(str(dest))
    for course, group in groups.items():
        if not group["docs"]:
            continue
        name = group["folder"].replace("_", " ")
        if name.lower() == "computernetworks":
            name = "Computer Networks"
        graph = build(course, group["pages"])
        graph["items"] = items(graph, group["pages"])
        (dest / f"{course}.json").write_text(json.dumps(graph))
        catalog.append(dict(id=course, course=course, name=name, collection=True))
        catalog.extend(group["docs"])
    (dest / "catalog.json").write_text(json.dumps(catalog, indent=2))
    print("Indexed", len(chunks), "chunks")


if __name__ == "__main__":
    main()
