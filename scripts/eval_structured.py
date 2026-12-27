"""Replay Phase 3 retrieval exactly, without sending labels to the model."""
import json
from datetime import datetime, timezone
from pathlib import Path

from agents.critic.structured import parse, review
from evaluation.dataset import DATA, load_cases
from scripts.eval_critic import metrics
from scripts.eval_retrieval import digest


def summary(rows):
    decided = [r for r in rows if r["predicted_gap"] is not None]
    return {
        "n": len(rows),
        "coverage": len(decided) / len(rows),
        "invalid": sum(r["verdict"] == "INVALID" for r in rows),
        "uncertain": sum(r["verdict"] == "UNCERTAIN" for r in rows),
        "correct_total": sum(r["has_gap"] == r["predicted_gap"] for r in decided),
        "decided": metrics(decided) if decided else None,
    }


def main():
    import ollama
    from retriever.vector_store import load_vector_store

    root = Path(__file__).resolve().parents[1]
    source = root / "results/ablation-dev.json"
    old = json.loads(source.read_text())
    client = ollama.Client(timeout=90)
    model = old["model"]
    if not any(m.model == model and m.digest == old["digest"] for m in client.list().models):
        raise ValueError("Expected the Phase 3 Ollama model and digest")
    for key, path in [("cases", DATA), ("index", Path("data/db/index.faiss")),
                      ("pdf", Path("data/raw_pdfs/Expectations.pdf"))]:
        if digest(path) != old[key + "_sha256"]:
            raise ValueError(f"Phase 3 input changed: {path}")
    store = load_vector_store()
    docs = [store.docstore.search(store.index_to_docstore_id[i]) for i in range(store.index.ntotal)]
    cases = {r["id"]: r for r in load_cases("dev")}
    now = datetime.now(timezone.utc)
    dest = root / "runs" / now.strftime("structured-%Y%m%dT%H%M%S%fZ.json")
    dest.parent.mkdir(exist_ok=True)
    report = dict(started=now.isoformat(), model=model, digest=old["digest"],
                  seed=42, temperature=0, baseline_sha256=digest(source),
                  prompt_source_sha256=digest(root / "agents/critic/structured.py"),
                  docstore_sha256=digest(Path("data/db/index.pkl")), results={})
    print(dest, flush=True)
    for variant in ["dense_control", "dense", "none", "bm25", "hybrid", "manual"]:
        method = variant.split("_")[0]
        rows = []
        for previous in old["results"][method]["predictions"]:
            case = cases[previous["id"]]
            chunks = [docs[i] for i in previous["chunks"]]
            if [d.metadata["page"] + 1 for d in chunks] != previous["retrieved"]:
                raise ValueError("Chunk order differs from baseline")
            raw = review(client, model, case["current_answer"],
                         [d.page_content for d in chunks], variant != "dense_control")
            try:
                output = parse(raw, len(chunks)).model_dump()
            except ValueError:
                output = {"verdict": "INVALID", "raw": raw}
            rows.append(dict(id=case["id"], has_gap=case["has_gap"],
                             predicted_gap={"PASS": False, "GAP": True}.get(output["verdict"]),
                             **output))
        result = dict(predictions=rows, supported=summary([r for r in rows if cases[r["id"]]["pages"]]))
        if method != "manual":
            result["all_dev"] = summary(rows)
        report["results"][variant] = result
        dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(variant, result.get("all_dev", result["supported"]), flush=True)


if __name__ == "__main__":
    main()
