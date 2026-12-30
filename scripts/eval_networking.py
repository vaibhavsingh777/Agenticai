"""Local retrieval audit. Reference keys are lecture number and one-based PDF page."""
import json
from pathlib import Path

from retriever.ranking import BM25, fuse
from scripts.eval_retrieval import digest, score, summarize

QUERIES = Path("evaluation/networking.tsv")


def queries():
    for line in QUERIES.read_text().splitlines():
        keys, text = line.split("\t")
        yield keys.split(","), text


def corpus():
    from retriever.vector_store import load_vector_store
    from service.library import catalog

    course = next(entry for entry in catalog() if entry.get("name") == "Computer Networks")
    documents = [e["id"] for e in catalog()
                 if e.get("course") == course["id"] and not e.get("collection")]
    baseline = json.loads(Path("results/networking.json").read_text())
    if documents != baseline["documents"]:
        raise ValueError("Expected the original nine networking PDFs in lecture order")
    store = load_vector_store()
    ids, pages, texts = [], [], []
    for i, key in store.index_to_docstore_id.items():
        doc = store.docstore.search(key)
        m = doc.metadata
        if m.get("course") != course["id"]:
            continue
        ids.append(i)
        pages.append(f'{int(m["lecture"].split("_")[0])}.{m["page"]+1}')
        texts.append(doc.page_content)
    remap = {idx: local for local, idx in enumerate(ids)}
    return course, documents, pages, texts, store, remap


def dense_rank(store, remap, text):
    import numpy as np
    vector = store.embeddings.embed_query(text)
    _, indices = store.index.search(np.asarray([vector], dtype="float32"), store.index.ntotal)
    return [remap[i] for i in indices[0] if i in remap]


def main():
    from service.library import graph_for

    course, documents, pages, texts, store, remap = corpus()
    sparse = BM25(texts)
    rows = {name: [] for name in ("dense", "bm25", "hybrid")}
    for number, (gold, text) in enumerate(queries(), 1):
        if not set(gold) <= set(pages):
            raise ValueError(f"Missing source for query {number}")
        dense = dense_rank(store, remap, text)
        lexical = sparse.rank(text)
        for method, ranking in zip(rows, (dense, lexical, fuse(dense, lexical)), strict=True):
            rows[method].append(score(dict(id=number, pages=gold), [pages[i] for i in ranking[:4]]))
    graph = graph_for(course["id"])
    labels = {n["label"] for n in graph["nodes"]}
    edges = graph["edges"]
    if any(e[k] not in labels for e in edges for k in ("source", "target")):
        raise ValueError("Unknown concept in prerequisite graph")
    reachable = set()
    while len(reachable) < len(labels):
        ready = {k for k in labels - reachable if all(e["source"] in reachable
                 for e in edges if e["target"] == k)}
        if not ready:
            raise ValueError("Cycle or missing prerequisite")
        reachable.update(ready)
    report = dict(query_sha256=digest(QUERIES), index_sha256=digest(Path("data/db/index.faiss")),
                  documents=documents,
                  chunks=len(pages), nodes=len(labels), edges=len(edges), questions=len(graph["items"]),
                  direct={k:summarize(v[:27]) for k,v in rows.items()},
                  paraphrase={k:summarize(v[27:]) for k,v in rows.items()},
                  metrics={k:summarize(v) for k,v in rows.items()}, predictions=rows)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
