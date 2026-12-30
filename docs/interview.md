# Petal interview walkthrough

## One-minute pitch

I built Petal because I wanted to study from my own lecture slides and pick up where I left off. I can ask a question, inspect the pages the tutor used, then take a short quiz. When I miss a concept, Petal looks for a prerequisite I can practice.

I kept chat and assessment separate. The language model explains the material, while an answer key scores quizzes. That gives me a record of what I got right and wrong, which I use to estimate mastery and schedule review.

The hardest part was finding the right slide when I didn't know the vocabulary. MiniLM found a labeled page for all 27 direct questions but only 15 conversational versions. I tested rewriting and reranking. Neither consistently improved retrieval, so I kept the simpler search.

## Four résumé bullets

- Built a local RAG tutor with LangChain, LangGraph and Ollama, indexing 562 lecture slides into 644 page-linked chunks using MiniLM and FAISS.
- Benchmarked 5 retrieval strategies on 63 questions using Hit@4 and MRR@4, retaining dense search to avoid a median 524 ms query-rewriting call.
- Developed adaptive quizzes over a 21-concept networking graph with 20 prerequisite links, using Bayesian Knowledge Tracing and spaced repetition to recommend review topics.
- Packaged the single-learner application with FastAPI, SQLite and Docker Compose, with 45 automated tests covering retrieval reports, quiz scoring and learning progress.

## Three-minute demo

1. **Ground an explanation.** Select Computer Networks and ask “If I send four messages over TCP, will the receiver read four messages?” Open the retrieved pages. Look for the distinction between a byte stream and message boundaries. If the pages miss it, explain that retrieval can fail even when the answer sounds plausible.
2. **Show adaptation.** Select TCP in the concept graph. In a practice profile, answer incorrectly and look for Transport layer as the prerequisite. A correct first answer can lead to Flow control. Each submitted answer changes the local history.
3. **Show persistence.** Open Learning progress, reload and inspect the same concept. Explain that SQLite records quiz events and that mastery is recalculated from them.
4. **Defend the model choice.** Show the [experiment table](experiments.md#query-rewriting-and-reranking). Explain why the fresh result of 7/9 for reranking versus 6/9 for MiniLM was insufficient to justify switching.

## Questions to rehearse

**What did you train?** The serving path uses pretrained MiniLM and a local Llama model. The lecture PDFs supply searchable evidence. Indexing computes vectors without updating model weights. The mastery model uses assumed parameters.

**Why are there two graphs?** [LangGraph](../graph/workflow.py) decides which code runs during a chat turn. The [course graph](../service/concepts.py) describes concepts and suggested prerequisites. Networking has authored links. Other courses use heuristics, so a suggested dependency can be wrong.

**What does 60% mastery mean?** Starting with a 25% prior, a correct four-choice answer gives a posterior of 0.225 / (0.225 + 0.1875), or about 54.5%. The learning transition adds 12% of the remaining uncertainty, bringing the estimate to 60%. This is a model estimate. Repeated questions can reward memorization, and no student outcome study established learning gains.

**What exactly did you measure?** A hit means at least one of the first four chunks came from a labeled page. MRR@4 rewards earlier hits and assigns zero to misses. For a first match at rank two, the hit is 1 and reciprocal rank is 0.5. Neither metric establishes answer correctness. The 63 questions comprise 27 pairs and nine additional prompts, all authored against one course.

**Why did you stop?** For 11 of 27 paraphrases, no labeled page appeared in the first eight candidates. Reordering those candidates cannot recover those misses. If revisiting the project, I would inspect those labels and collect real student phrasing before adding another model.
