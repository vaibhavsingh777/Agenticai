"""Evaluate conceptual gap detection on the development cases."""

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from agents.decisions import is_pass
from evaluation.dataset import load_cases


def metrics(rows):
    """Positive means a conceptual gap. Undefined rates are reported as zero."""
    tp = fp = tn = fn = 0
    for row in rows:
        if row["has_gap"]:
            if row["predicted_gap"]:
                tp += 1
            else:
                fn += 1
        elif row["predicted_gap"]:
            fp += 1
        else:
            tn += 1
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "accuracy": (tp + tn) / len(rows),
        "precision": tp / max(tp + fp, 1),
        "recall": tp / max(tp + fn, 1),
        "f1": 2 * tp / max(2 * tp + fp + fn, 1),
        "false_positive_rate": fp / max(fp + tn, 1),
    }


def evaluate(critic, cases):
    rows = []
    for case in cases:
        start = perf_counter()
        feedback = critic({"current_answer": case["current_answer"]})["analyst_feedback"]
        if not feedback.strip():
            raise ValueError("Empty critic response")
        rows.append({
            **case, "feedback": feedback, "predicted_gap": not is_pass(feedback),
            "seconds": round(perf_counter() - start, 3),
        })
    return rows


def main():
    import argparse
    import ollama
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["baseline", "dev", "test"], default="baseline")
    split = parser.parse_args().split
    from agents.critic.feynman_analyst import feynman_analyst_node, llm

    root = Path(__file__).resolve().parents[1]
    model = next(m for m in ollama.list().models if m.model in {llm.model, llm.model + ":latest"})
    files = [*sorted(Path("data/raw_pdfs").glob("*.pdf")), Path("data/db/index.faiss")]
    report = {
        "started": datetime.now(timezone.utc).isoformat(),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "dirty": bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"])),
        "model": model.model, "digest": model.digest, "temperature": llm.temperature,
        "seed": llm.seed,
        "sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    }
    rows = evaluate(feynman_analyst_node, load_cases(split))
    report.update(split=split, metrics=metrics(rows), predictions=rows)
    dest = root / "runs" / (datetime.now(timezone.utc).strftime("critic-%Y%m%dT%H%M%S%fZ.json"))
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report["metrics"], indent=2))
    print(dest)


if __name__ == "__main__":
    main()
