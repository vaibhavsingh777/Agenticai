"""Paired development-only experiment with a fixed critic."""
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import numpy as np
import ollama

from agents.critic.feynman_analyst import llm, review, vector_store
from agents.decisions import is_pass
from evaluation.dataset import DATA, load_cases
from retriever.ranking import BM25, fuse, manual_chunks
from scripts.eval_critic import metrics
from scripts.eval_retrieval import digest, score, summarize, validate_pdf


def main():
    store = vector_store
    docs = [store.docstore.search(store.index_to_docstore_id[i]) for i in range(store.index.ntotal)]
    pdf = Path("data/raw_pdfs/Expectations.pdf")
    validate_pdf(pdf)
    if any(Path(d.metadata["source"]) != pdf for d in docs):
        raise ValueError("Use an index built only from Expectations.pdf")
    pages = [d.metadata["page"] + 1 for d in docs]
    sparse = BM25([d.page_content for d in docs])
    model = next(m for m in ollama.list().models if m.model in {llm.model, llm.model + ":latest"})
    root = Path(__file__).resolve().parents[1]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = root / "runs" / f"ablation-dev-{run_id}.json"
    print(out, flush=True)
    out.parent.mkdir(exist_ok=True)
    report = dict(started=datetime.now(timezone.utc).isoformat(), model=model.model,
                  digest=model.digest, seed=llm.seed, temperature=llm.temperature,
                  cases_sha256=digest(DATA), pdf_sha256=digest(pdf),
                  index_sha256=digest(Path("data/db/index.faiss")),
                  chunks=[dict(page=p, offset=i) for i, p in enumerate(pages)],
                  results={})
    cases = load_cases("dev")
    plans = {}
    for case in cases:
        query = case["current_answer"]
        vector = store.embeddings.embed_query(query)
        _, indices = store.index.search(np.asarray([vector], dtype="float32"), len(docs))
        dense = indices[0].tolist()
        lexical = sparse.rank(query)
        plans[case["id"]] = dict(none=[], dense=dense[:4], bm25=lexical[:4],
                                 hybrid=fuse(dense, lexical)[:4],
                                 manual=manual_chunks(pages, case["pages"]))
    for method in ("none", "dense", "bm25", "hybrid", "manual"):
        rows = []
        for case in cases:
            if method == "manual" and not case["pages"]:
                continue
            ids = plans[case["id"]][method]
            start = perf_counter()
            feedback = review(case["current_answer"], [docs[i] for i in ids])["analyst_feedback"]
            if not feedback.strip():
                raise ValueError("Blank model output")
            rows.append(dict(score(case, [pages[i] for i in ids]), chunks=ids,
                             has_gap=case["has_gap"], predicted_gap=not is_pass(feedback),
                             feedback=feedback, seconds=round(perf_counter() - start, 3)))
        result = dict(supported=metrics([r for r in rows if r["gold"]]), predictions=rows)
        if method != "manual":
            result["all_dev"] = metrics(rows)
        if method in ("dense", "bm25", "hybrid"):
            result["retrieval"] = summarize(rows)
        report["results"][method] = result
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(method, result["supported"], flush=True)


if __name__ == "__main__":
    main()
