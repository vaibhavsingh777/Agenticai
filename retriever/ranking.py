"""Chunk rankings for the small in-memory lecture corpus."""
import math
import re
import unicodedata
from collections import Counter


def tokens(text):
    return re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold())


class BM25:
    def __init__(self, texts, k1=1.5, b=0.75):
        self.counts = [Counter(tokens(text)) for text in texts]
        n = len(self.counts)
        lengths = [sum(c.values()) for c in self.counts]
        if not sum(lengths):
            raise ValueError("No searchable text")
        avg = sum(lengths) / n
        self.norm = [k1 * (1 - b + b * length / avg) for length in lengths]
        self.k1 = k1
        df = Counter(term for counts in self.counts for term in counts)
        self.idf = {t: math.log1p((n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def rank(self, query):
        terms = sorted(set(tokens(query)) & self.idf.keys())
        scores = {}
        for i, counts in enumerate(self.counts):
            value = sum(self.idf[t] * counts[t] * (self.k1 + 1) /
                        (counts[t] + self.norm[i]) for t in terms if counts[t])
            if value:
                scores[i] = value
        return sorted(scores, key=lambda i: (-scores[i], i))


def fuse(*rankings, constant=60):
    scores = Counter()
    for ranking in rankings:
        for rank, idx in enumerate(ranking, 1):
            scores[idx] += 1 / (constant + rank)
    return sorted(scores, key=lambda i: (-scores[i], i))


def manual_chunks(pages, gold, limit=4):
    """Cover each labeled page before taking extra chunks from the same page."""
    groups = [[i for i, p in enumerate(pages) if p == g] for g in gold]
    if not all(groups):
        raise ValueError("Missing labeled page in index")
    return [group[j] for j in range(limit) for group in groups if j < len(group)][:limit]
