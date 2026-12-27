"""Measure citation agreement with labeled pages, not semantic entailment."""
import json
from pathlib import Path

from scripts.check_structured import check

BASE = Path("results/ablation-dev.json")
REPORT = Path("results/structured-dev.json")


def alignment(predictions, previous):
    rows = []
    for prediction, prior in zip(predictions, previous, strict=True):
        if prediction["id"] != prior["id"]:
            raise ValueError("Different case order")
        if not prior["gold"]:
            continue
        ref = prediction.get("evidence", 0)
        if not 0 <= ref <= len(prior["retrieved"]):
            raise ValueError("Invalid passage index")
        page = prior["retrieved"][ref - 1] if ref else None
        rows.append(dict(id=prior["id"], page=page, gold=prior["gold"],
                         available=bool(set(prior["gold"]) & set(prior["retrieved"])),
                         match=page in prior["gold"]))
    cited = sum(r["page"] is not None for r in rows)
    matches = sum(r["match"] for r in rows)
    available = sum(r["available"] for r in rows)
    return dict(metrics=dict(labeled=len(rows), available=available, cited=cited, matches=matches,
                             match_per_citation=matches / cited if cited else None,
                             match_when_available=matches / available if available else None),
                rows=rows)


def audit(path=REPORT):
    check(path, BASE)
    old = json.loads(BASE.read_text())["results"]
    return {k: alignment(v["predictions"], old[k.split("_")[0]]["predictions"])
            for k, v in json.loads(path.read_text())["results"].items()}


if __name__ == "__main__":
    results = audit()
    for key, result in results.items():
        print(key, result["metrics"])
    Path("runs").mkdir(exist_ok=True)
    Path("runs/evidence-dev.json").write_text(json.dumps(results, indent=2) + "\n")
