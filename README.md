# Socratic tutor for probability

A student can ask for a worked explanation or try explaining a concept and get a guiding question. A five-node LangGraph workflow chooses between those modes. Llama 3.2 runs locally through Ollama, and FAISS retrieves passages from course notes.

**Status — local prototype.** The repository includes a Streamlit chat app, one 48-page [CL205 lecture deck](data/raw_pdfs/Expectations.pdf), a saved index with 53 vectors of dimension 384, and a 16-case critic evaluation. There is no saved benchmark run or end-to-end quality or latency measurement.

## Try both modes

| Student input | Intended behavior |
| --- | --- |
| “Can you explain expected value using a biased coin?” | The teacher explains the concept step by step, prioritizing course notes over Wikipedia. |
| “Expected value is always the most likely outcome.” | The critic looks for a misconception. The guide uses its feedback to ask a question without giving away the answer. |

These are example inputs and intended behaviors. The model can misroute a message or miss a misconception.

## Run locally

Use Python 3.10+ and [Ollama](https://ollama.com/). Start the Ollama desktop app or run `ollama serve` in a separate terminal. From the repository root, run the following in a macOS or Linux shell.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull llama3.2
python -m scripts.index_data
python -m streamlit run app.py
```

The first setup needs network access for model downloads. Place additional course PDFs in `data/raw_pdfs/` and rerun indexing before restarting the app. The indexer reads lowercase `.pdf` files directly in that directory and overwrites the tracked files in `data/db/`.

**Use a trusted index.** The [loader](retriever/vector_store.py) enables pickle deserialization. Rebuild from trusted PDFs before starting the app or evaluation. Both the teacher and critic load the index at import time.

**Data flow.** The teaching path sends the current message to Wikipedia. Lookup failures fall back to the remaining context. Graph debugging is enabled and the workflow prints user input to the terminal. Use non-sensitive examples.

## How a turn works

```mermaid
flowchart TD
    UI[Streamlit chat] --> Router{Intent router}
    Router -->|TEACH_ME| Wiki[Wikipedia lookup]
    Wiki --> Teacher[Teacher]
    Router -->|EVALUATE_ME| Critic[Feynman critic]
    Critic -->|PASS or critique| Guide[Socratic guide]
    PDF[Course PDFs] --> MiniLM[MiniLM embeddings] --> DB[(FAISS)]
    DB -->|Top 2 chunks| Teacher
    DB -->|Top 4 chunks| Critic
    Teacher --> Reply[Chat reply]
    Guide --> Reply
```

- [Indexing](scripts/index_data.py) splits PDF pages into chunks of up to 500 characters with 50 characters of overlap and embeds them with `all-MiniLM-L6-v2`.
- The [router](agents/router/intent_router.py) classifies the latest message at temperature zero. Unrecognized outputs default to evaluation. Each turn visits three of the five nodes in the [graph](graph/workflow.py).
- The [researcher](agents/researcher/wiki_agent.py) requests a three-sentence summary of the first Wikipedia result. The [teacher](agents/guide/teacher_agent.py) combines it with retrieved text and chat history.
- The [critic](agents/critic/feynman_analyst.py) reviews the latest explanation against retrieved text. The [guide](agents/guide/socratic_guide.py) sees the feedback and chat history. A `PASS` prompts encouragement instead of a corrective question.
- [Streamlit](app.py) keeps conversation state within the session and renders block math. The current UI does not expose retrieved passages or page citations.

## Evaluate the critic

After setup, run these commands from the repository root.

```bash
python -m scripts.eval_critic
python -m scripts.debug_retrieval
python -m scripts.debug_retrieval2
```

The [evaluation script](scripts/eval_critic.py) calls the critic directly on eight explanations labeled correct and eight labeled as containing a conceptual gap. It prints each decision and overall accuracy. The other commands show retrieved text for random variables, conditional probability and independence.

**What the score means.** One example changes accuracy by 6.25 percentage points. The cases exercise retrieval and judgment together, so a wrong decision alone cannot identify which component failed. The suite bypasses routing, teaching and the final guiding question. Treat it as a smoke test.

**Known scoring mismatch.** The evaluator accepts any response starting with `PASS` after uppercasing. The guide requires exactly `PASS` after trimming whitespace. For example, `PASS.` counts as success for a correct explanation in the evaluator but triggers a corrective prompt in the app.

## ML engineering roadmap

The first question to answer is **does retrieval help the critic catch misconceptions without penalizing correct explanations?** Keep the model and prompt fixed while changing the evidence supplied to the critic.

| Priority | Work | Evidence to publish |
| --- | --- | --- |
| 1. Establish a baseline | Share one verdict parser between the evaluator and guide. Test punctuation, malformed outputs and fallback routing. Lock dependencies and record model digest, generation settings, corpus hash and Git commit. | A repeatable evaluation command, per-case predictions and a confusion matrix. |
| 2. Build a held-out set | Keep the existing 16 cases for development. Add independently reviewed explanations, including correct paraphrases, subtle errors and topics absent from the notes. Label supporting pages where available. Keep variants of the same underlying example in one split. | A dataset description, split counts and label guidelines. |
| 3. Isolate retrieval errors | Compare no context, BM25, MiniLM and manually selected evidence on the same examples. Tune chunk size and top-k on development data only. | Page hit rate at k on supported cases, gap precision, recall and F1, plus the false-positive rate on correct explanations. Break down results by evidence availability. |
| 4. Test the full tutor | Label intent on direct questions and multi-turn follow-ups. Review teaching answers for factual support and guiding questions for answer leakage. | Router macro-F1, a human review rubric and examples of failures by stage. |
| 5. Measure serving performance | Share the separately loaded embedding model and index. Add timeouts and bounded retries for transient failures. Test unavailable Wikipedia and Ollama services. | Before/after memory use and p50/p95 latency by route on named hardware, separating cold starts from warm requests. |

For the first experiment, inspect cases where manually selected evidence fixes a mistake. Check whether FAISS missed the relevant page or returned distracting passages. If the critic still fails with the right page, review the label and prompt before changing the retriever.

### Maintenance backlog

- Add CI for mocked graph paths and a small PDF indexing fixture. Keep model-dependent evaluation separate from fast tests.
- Replace or retire [the legacy chat loop](scripts/chat_loop.py), which imports the missing `agents.chat_agent` module. Use Streamlit today.
- Consolidate the retrieval inspection scripts and remove unused web wrappers once their intended scope is clear. The active graph uses Wikipedia directly.
- Make debug logging opt-in and show source pages in the UI so students can check the evidence.
