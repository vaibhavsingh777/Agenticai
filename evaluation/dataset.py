import json
from pathlib import Path

DATA = Path(__file__).with_name("cases.jsonl")
BASELINE = {"rv", "sample-space", "mean", "continuous", "variance", "conditional",
            "independent-events", "types"}


def load_cases(split):
    if split not in {"baseline", "dev", "test"}:
        raise ValueError(split)
    rows = [json.loads(line) for line in DATA.read_text().splitlines()]
    if split == "baseline":
        return [r for r in rows if r["topic"] in BASELINE and r["split"] == "dev"]
    return [r for r in rows if r["split"] == split]
