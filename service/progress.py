"""Local single-learner event log, Bayesian knowledge tracing and review scheduling."""
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from service import library

DAY = 86400
INTERVALS = (1, 3, 7, 14, 30)


def update(prior, correct, choices):
    """BKT observation followed by learning. Parameters are provisional."""
    slip, guess, learn = .1, 1 / choices, .12
    known = prior * (1-slip if correct else slip)
    unknown = (1-prior) * (guess if correct else 1-guess)
    posterior = known / (known + unknown)
    return posterior + (1-posterior) * learn


@contextmanager
def connect():
    path = Path(library.ROOT)
    path.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path / "learning.sqlite3")
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                course TEXT, session TEXT, position INTEGER, question TEXT,
                concept TEXT, correct INTEGER, options INTEGER, at INTEGER,
                PRIMARY KEY(course, session, position))""")
            yield db
    finally:
        db.close()


def log(course, session, attempts, results, now=None):
    """Record each submitted prefix once, including retries after network failure."""
    with connect() as db:
        for i, (attempt, result) in enumerate(zip(attempts, results, strict=True)):
            key = (course, session, i)
            values = (attempt.id, result["label"], int(result["correct"]), attempt.options)
            db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?)",
                       (*key, *values, int(time.time() if now is None else now)))
            existing = db.execute("""SELECT question,concept,correct,options FROM events
                WHERE course=? AND session=? AND position=?""", key).fetchone()
            if tuple(existing) != values:
                raise ValueError("Conflicting attempt")


def dashboard(course, graph, now=None):
    now = int(time.time() if now is None else now)
    topics = {label: dict(label=label, attempts=0, correct=0, mastery=None, due=None,
                          streak=0, last=None) for label in graph["items"]}
    history = []
    with connect() as db:
        for row in db.execute("SELECT * FROM events WHERE course=? ORDER BY at,rowid", (course,)):
            t = topics.get(row["concept"])
            if not t:
                continue
            ok = bool(row["correct"])
            t["mastery"] = update(t["mastery"] if t["attempts"] else .25, ok, row["options"])
            t["attempts"] += 1
            t["correct"] += int(ok)
            # Repeating the same question immediately cannot earn a longer review interval.
            if not ok:
                t["streak"] = 0
                t["due"] = row["at"] + 600
            elif not t["streak"] or row["at"] >= t["due"]:
                t["streak"] = min(t["streak"]+1, len(INTERVALS))
                t["due"] = row["at"] + INTERVALS[t["streak"]-1]*DAY
            t["last"] = row["at"]
            history.append(dict(label=t["label"], correct=ok, at=row["at"]))
    due = [t for t in topics.values() if t["due"] is not None and t["due"] <= now]
    unseen = [t for t in topics.values() if not t["attempts"]]
    def priority(t):
        parents = [topics[e["source"]] for e in graph["edges"]
                   if e["target"] == t["label"] and e["source"] in topics]
        return (sum(p["mastery"] is None or p["mastery"] < .5 for p in parents),
                t["mastery"] or 0, t["due"] or 0)
    pool = due or unseen or list(topics.values())
    next_topic = min(pool, key=priority) if pool else None
    return dict(topics=list(topics.values()), history=history[-10:][::-1],
                attempts=len(history), correct=sum(t["correct"] for t in topics.values()),
                due=len(due), recommendation=next_topic and next_topic["label"],
                reason="Review due" if due else "New topic" if unseen else "Extra practice")
