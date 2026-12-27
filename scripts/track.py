"""Import reviewed or newly generated benchmark JSON into local MLflow."""
import argparse
import json
import os
from pathlib import Path

from training.data import PAIRS, examples
from scripts.eval_critic import metrics as score_classifier
from evaluation.dataset import load_cases
from scripts.benchmark_version import MANIFEST, verify
from scripts.eval_retrieval import digest
from scripts.evidence import BASE, REPORT, audit

DEFAULT = [Path("results") / f"{name}.json" for name in
           ("critic-baseline", "critic-dev", "retrieval-dev", "ablation-dev", "structured-dev", "classifier-dev")]


def flatten(values, prefix=""):
    for key, value in values.items():
        name = prefix + key.replace("@", "_at_")
        if isinstance(value, dict):
            yield from flatten(value, name + ".")
        elif isinstance(value, (int, float)):
            yield name, value


def classifier_records(data, manifest):
    cases = load_cases("dev")
    if (data["train_sha256"] != digest(PAIRS) or data["train_n"] != len(examples())
            or data["cases_sha256"] != manifest["cases_sha256"] or data["split"] != "dev"):
        raise ValueError("Classifier input changed")
    for name, result in data["results"].items():
        rows = result["predictions"]
        for row, case in zip(rows, cases, strict=True):
            prob = row["probability"]
            if (row["id"] != case["id"] or row["has_gap"] != case["has_gap"]
                    or not 0 <= prob <= 1 or row["predicted_gap"] != (prob >= 0.5)):
                raise ValueError("Invalid classifier prediction")
        if score_classifier(rows) != result["metrics"]:
            raise ValueError("Classifier metrics changed")
        params = {k: data[k] for k in ("stage", "split", "train_sha256", "train_n",
                                        "cases_sha256", "lock_sha256", "source_sha256")}
        params.update(variant=name, dataset=manifest["version"], threshold=0.5)
        if name == "frozen" or name.startswith("tuned-"):
            params.update(model=data["encoder"], revision=data["revision"])
        params.update({k: v for k, v in result["settings"].items() if k != "loss"})
        yield params, result["metrics"], None


def records(path, manifest):
    data = json.loads(path.read_text())
    if data.get("stage") == "classifier":
        yield from classifier_records(data, manifest)
        return
    evidence = {}
    if "baseline_sha256" in data:
        kind = "structured"
        evidence = audit(path)
        origin = json.loads(BASE.read_text())
    elif "results" in data:
        kind, origin = "ablation", data
    elif "queries" in data:
        kind, origin = "retrieval", data
    else:
        kind = "critic"
        hashes = data["sha256"]
        origin = dict(index_sha256=hashes["data/db/index.faiss"],
                      pdf_sha256=hashes["data/raw_pdfs/Expectations.pdf"])
    for key in ("index_sha256", "pdf_sha256", "cases_sha256", "docstore_sha256"):
        if key in origin or key in data:
            if data.get(key, origin.get(key)) != manifest[key]:
                raise ValueError(f"{path} differs from benchmark version: {key}")
    split = data.get("split", "baseline" if kind == "critic" else "dev")
    cases = load_cases(split)
    if kind == "critic":
        for row, case in zip(data["predictions"], cases, strict=True):
            if any(row[k] != case[k] for k in ("current_answer", "has_gap")):
                raise ValueError("Critic cases changed")
    elif kind == "retrieval":
        if [q["id"] for q in data["queries"]] != manifest["splits"][split]:
            raise ValueError("Retrieval cases changed")
    elif kind == "ablation":
        if set(data["results"]) != {"none", "bm25", "dense", "hybrid", "manual"}:
            raise ValueError("Incomplete ablation")
        for method, group in data["results"].items():
            expected = [c["id"] for c in cases if method != "manual" or c["pages"]]
            if [r["id"] for r in group["predictions"]] != expected:
                raise ValueError("Ablation cases changed")
    for method, group in data.get("results", {"dense": data}).items():
        metrics = group.get("metrics")
        if metrics is None:
            metrics = {k: v for k, v in group.items() if k != "predictions"}
        if method in evidence:
            metrics = dict(metrics, evidence=evidence[method]["metrics"])
        params = {k: data[k] for k in ("model", "digest", "seed", "temperature",
                  "started", "commit", "dirty", "prompt_source_sha256") if k in data}
        params.update(stage=kind, variant=method, dataset=manifest["version"],
                      split="supported-dev" if method == "manual" else split,
                      index_sha256=manifest["index_sha256"], cases_sha256=manifest["cases_sha256"])
        yield params, dict(flatten(metrics)), evidence.get(method)


def main():
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    from mlflow.tracking import MlflowClient

    parser = argparse.ArgumentParser()
    parser.add_argument("reports", nargs="*", type=Path)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    manifest = verify(args.manifest)
    root = Path(".mlflow").resolve()
    root.mkdir(exist_ok=True)
    client = MlflowClient(tracking_uri=f"sqlite:///{root}/runs.db")
    name = "probability-tutor"
    experiment = client.get_experiment_by_name(name)
    eid = experiment.experiment_id if experiment else client.create_experiment(
        name, artifact_location=(root / "artifacts").as_uri())
    count = 0
    for path in args.reports or DEFAULT:
        for params, metrics, evidence in records(path, manifest):
            key = f"{digest(args.manifest)}-{digest(path)}-{params['variant']}"
            if client.search_runs([eid], f"tags.source_key = '{key}' AND attributes.status = 'FINISHED'"):
                continue
            label = "/".join(params[k] for k in ("stage", "variant", "split"))
            run = client.create_run(eid, run_name=label, tags={"source_key": key})
            rid = run.info.run_id
            try:
                for k, v in params.items():
                    client.log_param(rid, k, v)
                for k, v in metrics.items():
                    client.log_metric(rid, k, v)
                for artifact in (path, args.manifest):
                    client.log_artifact(rid, str(artifact))
                if params["stage"] == "classifier":
                    client.log_artifact(rid, str(PAIRS))
                    settings = json.loads(path.read_text())["results"][params["variant"]]["settings"]
                    for epoch, loss in enumerate(settings.get("loss", []), 1):
                        client.log_metric(rid, "train_loss", loss, step=epoch)
                if evidence:
                    client.log_dict(rid, evidence, "evidence.json")
                    client.log_artifact(rid, str(BASE), artifact_path="baseline")
            except Exception:
                client.set_terminated(rid, status="FAILED")
                raise
            client.set_terminated(rid)
            count += 1
    print(f"Imported {count} new runs into {name}")


if __name__ == "__main__":
    main()
