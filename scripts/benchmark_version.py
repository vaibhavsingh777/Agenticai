"""Snapshot dataset identity and verify the files used for evaluation."""
import argparse
import json
from pathlib import Path

from evaluation.dataset import DATA, load_cases
from scripts.eval_retrieval import digest

MANIFEST = Path("evaluation/v1.json")
PDF = Path("data/raw_pdfs/Expectations.pdf")
if not PDF.exists():
    PDF = Path("runs/local/data/raw_pdfs/Expectations.pdf")


def inputs():
    return dict(cases_sha256=digest(DATA), pdf_sha256=digest(PDF),
                splits={s: [c["id"] for c in load_cases(s)] for s in ("baseline", "dev", "test")})


def verify(path=MANIFEST, index=None):
    manifest = json.loads(path.read_text())
    expected = inputs()
    if index:
        expected.update(index_sha256=digest(index / "index.faiss"),
                        docstore_sha256=digest(index / "index.pkl"))
    for key, value in expected.items():
        if manifest[key] != value:
            raise ValueError(f"{key} differs from {path}")
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path)
    parser.add_argument("--create", type=Path)
    args = parser.parse_args()
    if args.create:
        if not args.index:
            parser.error("--create requires --index")
        record = dict(version=args.create.stem, **inputs(),
                      index_sha256=digest(args.index / "index.faiss"),
                      docstore_sha256=digest(args.index / "index.pkl"))
        with args.create.open("x") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
    print("Verified", verify(args.create or MANIFEST, args.index)["version"])


if __name__ == "__main__":
    main()
