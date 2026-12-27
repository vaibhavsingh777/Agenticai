from pathlib import Path

from evaluation.dataset import load_cases

PAIRS = Path(__file__).with_name("pairs.tsv")


def examples():
    reserved = load_cases("dev") + load_cases("test")
    topics = {c["topic"] for c in reserved}
    seen = {c["current_answer"].casefold() for c in reserved}
    rows = []
    for number, line in enumerate(PAIRS.read_text().splitlines(), 1):
        topic, correct, incorrect = line.split("\t")
        for label, text in enumerate((correct, incorrect)):
            if topic in topics or not text.strip() or text.casefold() in seen:
                raise ValueError(f"Duplicate or reserved training input at line {number}")
            seen.add(text.casefold())
            rows.append(dict(id=f"train-{number}-{label}", topic=topic,
                             text=text, has_gap=bool(label)))
    return rows
