"""Audit a saved structured comparison without model weights or network access."""
import json
from pathlib import Path

from agents.critic.structured import Verdict
from evaluation.dataset import DATA, load_cases
from scripts.eval_retrieval import digest
from scripts.eval_structured import summary


def check(report_path, baseline_path):
    report = json.loads(report_path.read_text())
    baseline = json.loads(baseline_path.read_text())
    if digest(baseline_path) != report["baseline_sha256"] or digest(DATA) != baseline["cases_sha256"]:
        raise ValueError("Benchmark input changed")
    for key in ("seed", "model", "digest", "temperature"):
        if report[key] != baseline[key]:
            raise ValueError(f"Changed model setting: {key}")
    dev = {case["id"]: case for case in load_cases("dev")}
    if set(report["results"]) != set(baseline["results"]) | {"dense_control"}:
        raise ValueError("Incomplete comparison")
    for variant, result in report["results"].items():
        method = variant.split("_")[0]
        rows = result["predictions"]
        original = baseline["results"][method]["predictions"]
        expected = [key for key, case in dev.items() if method != "manual" or case["pages"]]
        if [r["id"] for r in rows] != expected:
            raise ValueError(f"Unexpected cases in {variant}")
        for row, prior in zip(rows, original, strict=True):
            key = row["id"]
            if prior["id"] != key or row["has_gap"] != dev[key]["has_gap"]:
                raise ValueError(f"Case mismatch: {key}")
            if row["verdict"] != "INVALID":
                Verdict.model_validate({k: row[k] for k in Verdict.model_fields})
                if row["evidence"] > len(prior["chunks"]):
                    raise ValueError(f"Unknown passage: {key}")
            prediction = {"PASS": False, "GAP": True}.get(row["verdict"])
            if prediction is not row["predicted_gap"]:
                raise ValueError(f"Prediction mismatch: {key}")
        supported = [r for r in rows if dev[r["id"]]["pages"]]
        if result["supported"] != summary(supported):
            raise ValueError(f"Incorrect supported metrics: {variant}")
        if method != "manual" and result["all_dev"] != summary(rows):
            raise ValueError(f"Incorrect development metrics: {variant}")
        print(variant, len(rows), "verified")


if __name__ == "__main__":
    check(Path("results/structured-dev.json"), Path("results/ablation-dev.json"))
