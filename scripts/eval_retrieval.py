"""Measure page evidence in the first four chunks returned to the critic."""
import argparse
import hashlib
import json
from pathlib import Path

from evaluation.dataset import DATA, load_cases


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(case, pages):
    rank = next((i for i, p in enumerate(pages[:4], 1) if p in case["pages"]), None)
    return {"id": case["id"], "gold": case["pages"], "retrieved": pages[:4], "rank": rank}


def summarize(rows):
    ranks = [r["rank"] for r in rows if r["gold"]]
    n = len(ranks)
    return {
        "supported": n, "unlabeled": len(rows) - n,
        **{f"hit@{k}": sum(bool(r and r <= k) for r in ranks) / n if n else None
           for k in (1, 2, 4)},
        "mrr@4": sum(1 / r for r in ranks if r) / n if n else None,
    }


def validate_pdf(pdf):
    if digest(pdf) != "74ae551b4fa15b6775cc0fd66dfa2ae6011b89d0f2a74a6ae12458d47411fa8c":
        raise ValueError("Page labels require the original Expectations.pdf")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["baseline", "dev", "test"], default="dev")
    parser.add_argument("--index", type=Path, default=Path("data/db"))
    args = parser.parse_args()
    pdf = Path("data/raw_pdfs/Expectations.pdf")
    validate_pdf(pdf)
    from retriever.vector_store import load_vector_store
    store = load_vector_store(str(args.index))
    rows = []
    for case in load_cases(args.split):
        docs = store.similarity_search(case["current_answer"], k=4)
        # Other documents occupy a rank but cannot match this deck's page numbers.
        pages = [d.metadata["page"] + 1 if Path(d.metadata["source"]) == pdf else None
                 for d in docs]
        rows.append(score(case, pages))
    report = dict(split=args.split, model="all-MiniLM-L6-v2", cases_sha256=digest(DATA),
                  pdf_sha256=digest(pdf), index_sha256=digest(args.index / "index.faiss"),
                  metrics=summarize(rows), queries=rows)
    path = Path("runs") / f"retrieval-{args.split}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(report["metrics"], path)


if __name__ == "__main__":
    main()
