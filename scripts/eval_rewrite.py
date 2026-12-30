"""Compare query expansion strategies with a fixed four-chunk budget."""
import argparse
import json
import sys
from pathlib import Path
from time import monotonic

from retriever.ranking import fuse
from retriever.rewrite import expand, interleave, promote, rerank
from scripts.eval_networking import QUERIES, corpus, dense_rank
from scripts.eval_retrieval import digest, score, summarize

FRESH = Path("evaluation/networking_fresh.tsv")
SPLITS = {"direct": slice(0, 27), "paraphrase": slice(27, 54), "fresh": slice(54, None)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="Use saved expansions instead of Ollama")
    args = parser.parse_args()
    inputs = {str(p): digest(p) for p in (QUERIES, FRESH, Path("data/db/index.faiss"))}
    if args.replay:
        report = json.loads(args.replay.read_text())
        if report["inputs"] != inputs:
            raise ValueError("Replay requires the same queries and index")
        saved = report["expansions"]
    course, documents, pages, texts, store, remap = corpus()
    predictions = {key: [] for key in ("dense", "rewrite", "fusion", "interleave", "rerank")}
    expansions = {}
    lines = QUERIES.read_text().splitlines() + FRESH.read_text().splitlines()
    for i, line in enumerate(lines, 1):
        gold, query = line.split("\t")
        case = dict(id=i, pages=gold.split(","))
        if not set(case["pages"]) <= set(pages):
            raise ValueError(f"Invalid labels for {i}")
        if args.replay:
            expansions[query] = saved[query]
        else:
            start = monotonic()
            terms = expand(query, course["name"], timeout=60)
            expansions[query] = dict(terms=terms, seconds=monotonic() - start)
        original = dense_rank(store, remap, query)
        rewritten = dense_rank(store, remap, expansions[query]["terms"])
        record = expansions[query]
        shortlist = [pages[j] for j in original[:8]]
        if args.replay:
            if record["shortlist"] != shortlist:
                raise ValueError(f"Changed shortlist for {i}")
        else:
            record["shortlist"] = shortlist
            start = monotonic()
            record["selection"] = rerank(query, [texts[j] for j in original[:8]])
            record["rerank_seconds"] = monotonic() - start
            print(i, record["selection"], file=sys.stderr, flush=True)
        rankings = (original, rewritten, fuse(original, rewritten), interleave(original, rewritten),
                    promote(original[:8], record["selection"]))
        for rows, ranking in zip(predictions.values(), rankings, strict=True):
            rows.append(score(case, [pages[i] for i in ranking[:4]]))
    metrics = {split: {k: summarize(v[part]) for k, v in predictions.items()}
               for split, part in SPLITS.items()}
    print(json.dumps(dict(inputs=inputs,
                          documents=documents, metrics=metrics, expansions=expansions,
                          predictions=predictions), indent=2))


if __name__ == "__main__":
    main()
