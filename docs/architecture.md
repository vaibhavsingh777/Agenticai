# Petal system design

**Interview summary.** Petal separates answering questions from measuring learning. A local language model explains text from selected PDF pages. A deterministic quiz scorer records evidence of understanding. A small probabilistic model turns those observations into the next study recommendation.

```mermaid
flowchart TD
  UI[Browser] --> API[FastAPI]
  PDF[Course PDFs] --> Parse[Extract text with page metadata]
  Parse --> Index[MiniLM and FAISS]
  Parse --> Concepts[Concept graph and quiz items]
  API --> Search[Scope retrieval to course or lecture]
  Search --> Index
  Index --> Graph[LangGraph router]
  Graph --> Teacher[Teacher]
  Graph --> Critic[Critic and Socratic guide]
  Teacher --> UI
  Critic --> UI
  API --> Quiz[Adaptive quiz]
  Concepts --> Quiz
  Quiz --> Events[(SQLite quiz events)]
  Events --> BKT[Bayesian Knowledge Tracing]
  BKT --> Schedule[Review scheduler]
  Concepts --> Schedule
  Schedule --> UI
```

## Three paths to explain

1. **Ingestion.** [Indexing](../scripts/index_data.py) splits mounted PDFs within page boundaries into 500-character passages with 50 characters of overlap. [Browser uploads](../service/library.py) use 800 and 100. The catalog maps IDs to sources. A shared mounted index uses metadata filters. Uploaded courses build their own cached index. [Concept extraction](../service/concepts.py) builds a separate study graph per course.
2. **Inference.** [FastAPI](../service/api.py) accepts a bounded conversation, retrieves four chunks and passes the evidence to [LangGraph](../graph/workflow.py). The five nodes are router, Wikipedia researcher, teacher, critic and guide. Three run per turn. The API disables Wikipedia and explicit modes override routing. LangChain handles loaders, embeddings, retrieval and model calls. The study graph is data, separate from this execution graph.
3. **Learning.** [Diagnostics](../service/diagnostic.py) score choices against an answer key. The UI submits a round UUID and answer prefix. [SQLite](../service/progress.py) enforces uniqueness by course, session and answer position. A replay of the same prefix cannot double count. The endpoint trusts the local client to report options and sessions. It is unsuitable for graded exams.

## Estimation and recommendations

Each concept starts with an assumed 25% prior. For a correct response the likelihoods are 0.90 if known and 1 divided by the number of choices otherwise. Use their complements for a miss. Normalize by Bayes’ rule, then add 12% of the remaining probability as a learning transition. A correct four-option first answer therefore gives 60%. Unseen topics display no score. Replaying events recalculates estimates if parameters change.

A miss resets the review interval to ten minutes. Successful scheduled reviews advance through 1, 3, 7, 14 and 30 days. Early repeats cannot lengthen the interval. Due items come first, then new concepts, then optional practice. Within each group favor fewer unknown or weak prerequisites, then lower estimated mastery. This is a heuristic. No measured learning gain is claimed.

## Storage boundaries

| Location | Responsibility |
| --- | --- |
| Browser local storage | Chat history and last source |
| Docker documents volume | Uploaded PDFs, course graphs and learning.sqlite3 |
| Container data/db | Rebuildable mounted indexes and graphs |
| results, evaluation, training | Offline benchmarks, labels and training pairs |
| Local .mlflow and runs | Experiment database, checkpoints and scratch output |

The API uses a single inference slot and returns 429 on contention. SQLite fits one learner and avoids a separate database server. A multi-user deployment would require access controls and per-learner isolation. Quiz progress currently follows the course identifier and concept label. Renaming a folder or re-uploading a course can start a new history.
