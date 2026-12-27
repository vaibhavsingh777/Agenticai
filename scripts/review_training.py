"""Independent model pass over shuffled statements, without pair labels."""
import json
import random
from pathlib import Path

import ollama

from scripts.eval_retrieval import digest
from training.data import PAIRS, examples


def main():
    rows = examples()
    random.Random(42).shuffle(rows)
    model = "llama3.2:latest"
    verdicts = {}
    for row in rows:
        result = ollama.chat(model=model, options={"temperature": 0, "seed": 42},
            format={"type": "object", "properties": {"correct": {"type": "boolean"}},
                    "required": ["correct"]},
            messages=[{"role": "system", "content": "Is this mathematical statement correct as written?"},
                      {"role": "user", "content": row["text"]}])
        verdicts[row["id"]] = json.loads(result.message.content)["correct"]
    report = dict(train_sha256=digest(PAIRS), model=model, correct=verdicts,
                  disagreements=[r["id"] for r in rows if verdicts[r["id"]] == r["has_gap"]])
    Path("runs").mkdir(exist_ok=True)
    Path("runs/training-review.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["disagreements"])


if __name__ == "__main__":
    main()
