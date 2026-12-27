"""Fixed-protocol supervised pilots on authored pairs, scored on development only."""
import json
from pathlib import Path

import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from transformers import AutoModel, AutoTokenizer

from evaluation.dataset import DATA, load_cases
from scripts.eval_critic import metrics
from scripts.eval_retrieval import digest
from training.data import PAIRS, examples

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
SEEDS = (42, 123, 456)


def pool(model, batch):
    hidden = model(**batch).last_hidden_state
    mask = batch["attention_mask"].unsqueeze(-1)
    return torch.nn.functional.normalize((hidden * mask).sum(1) / mask.sum(1))


def tune(seed, train, y, dev, dest):
    torch.manual_seed(seed)
    model = AutoModel.from_pretrained(MODEL, revision=REV)
    model.requires_grad_(False)
    last = model.encoder.layer[-1]
    last.requires_grad_(True)
    head = torch.nn.Linear(model.config.hidden_size, 1)
    optimizer = torch.optim.AdamW([dict(params=last.parameters(), lr=2e-5),
                                   dict(params=head.parameters(), lr=0.003)])
    losses = []
    model.eval()
    last.train()
    for _ in range(5):
        total = 0
        for ids in torch.randperm(len(y)).split(8):
            batch = {k: v[ids] for k, v in train.items()}
            logits = head(pool(model, batch)).flatten()
            loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, y[ids])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total += loss.item() * len(ids)
        losses.append(total / len(y))
    model.eval()
    with torch.no_grad():
        probabilities = head(pool(model, dev)).flatten().sigmoid().tolist()
    checkpoint = dest / f"minilm-{seed}.pt"
    torch.save(dict(head=head.state_dict(), last=last.state_dict(), revision=REV), checkpoint)
    saved = torch.load(checkpoint, weights_only=True)
    restored = AutoModel.from_pretrained(MODEL, revision=saved["revision"]).eval()
    restored.encoder.layer[-1].load_state_dict(saved["last"])
    restored_head = torch.nn.Linear(restored.config.hidden_size, 1)
    restored_head.load_state_dict(saved["head"])
    with torch.no_grad():
        replay = restored_head(pool(restored, dev)).flatten().sigmoid().tolist()
    if replay != probabilities:
        raise ValueError("Checkpoint replay failed")
    return probabilities, losses


def main():
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    train = examples()
    dev = load_cases("dev")
    texts = [r["text"] for r in train]
    queries = [r["current_answer"] for r in dev]
    labels = [int(r["has_gap"]) for r in train]
    dest = Path("runs/classifiers")
    dest.mkdir(parents=True, exist_ok=True)
    results = {}

    def record(name, probs, **settings):
        rows = [dict(id=c["id"], has_gap=c["has_gap"], probability=float(p),
                     predicted_gap=bool(p >= 0.5)) for c, p in zip(dev, probs, strict=True)]
        results[name] = dict(settings=settings, metrics=metrics(rows), predictions=rows)
        print(name, results[name]["metrics"], flush=True)

    def fit(name, x, z):
        clf = LogisticRegression(C=1, max_iter=1000).fit(x, labels)
        record(name, clf.predict_proba(z)[:, 1], C=1)

    scaler = StandardScaler()
    fit("length", scaler.fit_transform([[len(s.split())] for s in texts]),
        scaler.transform([[len(s.split())] for s in queries]))
    vectorizer = TfidfVectorizer(ngram_range=(1, 2))
    fit("tfidf", vectorizer.fit_transform(texts), vectorizer.transform(queries))
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    x, z = [tokenizer(group, padding=True, truncation=True, max_length=128, return_tensors="pt")
            for group in (texts, queries)]
    model = AutoModel.from_pretrained(MODEL, revision=REV).eval()
    with torch.no_grad():
        fit("frozen", pool(model, x).numpy(), pool(model, z).numpy())
    for seed in SEEDS:
        probs, losses = tune(seed, x, torch.tensor(labels, dtype=torch.float32), z, dest)
        record(f"tuned-{seed}", probs, seed=seed, epochs=5, batch_size=8, loss=losses,
               encoder_lr=2e-5, head_lr=0.003)
    report = dict(stage="classifier", train_sha256=digest(PAIRS), cases_sha256=digest(DATA),
                  source_sha256=digest(Path(__file__)), lock_sha256=digest(Path("requirements.lock")),
                  encoder=MODEL, revision=REV, split="dev", train_n=len(train), results=results)
    (dest / "classifier-dev.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
