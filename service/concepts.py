"""Course-local concept extraction. Edges are study suggestions, not mastery claims."""
import re
from collections import Counter

# Proposed prerequisites for the networking syllabus. Require a text match for each node.
NETWORK = {
    "Protocol stack": [], "Circuit switching": [], "Packet switching": [],
    "Application layer": ["Protocol stack"], "DNS": ["Application layer"],
    "HTTP": ["Application layer"], "Transport layer": ["Protocol stack"],
    "UDP": ["Transport layer"], "TCP": ["Transport layer"],
    "Flow control": ["TCP"], "Congestion control": ["TCP", "Packet switching"],
    "Network layer": ["Protocol stack", "Packet switching"],
    "IP address": ["Network layer"], "Subnet": ["IP address"],
    "DHCP": ["IP address"], "NAT": ["IP address"],
    "Routing": ["Network layer"], "Distance vector": ["Routing"],
    "Link state": ["Routing"], "BGP": ["Routing"], "Forwarding": ["Network layer"],
    "Switching fabric": ["Forwarding"],
}


def phrases(pages):
    """Rank repeated terms within each lecture, excluding common cross-course boilerplate."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    terms = {}
    for (doc, _), text in pages.items():
        terms.setdefault(doc, []).append(text)
    texts = ["\n".join(lines) for lines in terms.values()]
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2),
                          token_pattern=r"(?u)\b[^\W\d_][^\W\d_]+\b", sublinear_tf=True)
    try:
        matrix = vec.fit_transform(texts)
    except ValueError:
        return []
    vocab = vec.get_feature_names_out()
    result = []
    for row in matrix:
        taken = 0
        for j in sorted(row.indices, key=lambda i: -row[0, i] * (1.4 if " " in vocab[i] else 1)):
            label = str(vocab[j])
            if label in result or len(label) > 42 or not any(pattern(label).search(t) for t in pages.values()):
                continue
            result.append(label)
            taken += 1
            if taken == 3:
                break
    return result


def pattern(label):
    return re.compile(r"\b" + re.escape(label).replace(r"\ ", r"[\s-]+") + r"s?\b", re.I)


def build(course, pages):
    hits = {}
    def locate(label):
        regex = pattern(label)
        found = [key for key, text in pages.items() if regex.search(text)]
        if found:
            hits[label] = found

    for label in NETWORK:
        locate(label)
    curated = len(hits) >= 8 and "TCP" in hits and "Routing" in hits
    if not curated:
        hits.clear()
        for label in phrases(pages):
            locate(label)
    # Ensure even a short or diagram-heavy lecture is represented.
    covered = {d for refs in hits.values() for d, _ in refs}
    for ref in pages:
        if ref[0] not in covered:
            hits["Lecture " + str(len(hits)+1)] = [ref]
            covered.add(ref[0])
    order = list(pages)
    labels = sorted(hits, key=lambda k: order.index(hits[k][0]))
    nodes, edges = [], []
    for i, label in enumerate(labels):
        regex = pattern(label)
        refs = sorted(hits[label], key=lambda ref: -len(regex.findall(pages[ref])))
        nodes.append(dict(label=label, count=len(refs),
                          refs=[dict(document=d, page=p) for d, p in refs[:6]]))
        if curated:
            for parent in NETWORK.get(label, []):
                if parent in hits:
                    edges.append(dict(source=parent, target=label, basis="syllabus suggestion"))
        elif i:
            overlap = Counter({p: len(set(hits[p]).intersection(refs)) for p in labels[:i]})
            parent, count = overlap.most_common(1)[0]
            edges.append(dict(source=parent if count else labels[i-1], target=label,
                              basis="shared pages" if count else "reading order"))
    return dict(id=course, nodes=nodes, edges=edges, curated=curated)
