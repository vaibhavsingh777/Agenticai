# Petal · Socratic tutor for any pdf you give

A student can ask for a worked explanation or try explaining a concept and get a guiding question. A five-node LangGraph workflow chooses between those modes. Llama 3.2 runs locally through Ollama, and FAISS retrieves passages from course notes.

**Status — local prototype.** The repository includes a responsive web chat and a Streamlit app, one 48-page [CL205 lecture deck](data/raw_pdfs/Expectations.pdf), a saved index with 53 vectors of dimension 384, and a 48-case evaluation dataset. The [critic baseline](results/critic-baseline.json) covers one node. The FastAPI service has local latency measurements. End-to-end answer quality remains unmeasured.

See the [engineering decision log](decisions.md) for the experiment history, trade-offs and open questions.

## Web chat

The sidebar lists available PDFs and highlights the active document. On phones, open the library with the top-left button. Choose **Upload PDF** for another subject. Use trusted, unlocked, text-based files up to 20 MiB and 3,000 passages. Scans require OCR first. Switching sources starts a fresh chat. History restores its original source. Retrieval selects relevant passages and may miss material in long documents.

Docker stores uploaded files in the local documents volume. Native runs use `data/uploads/`. Removing chat history does not delete PDFs. All browsers connected to the same service share the library. Keep the service local. The benchmarks below apply to the original probability dataset.

With Ollama running and llama3.2 installed, start the local deployment with `TUTOR_CRITIC=structured docker compose up --build -d`. Open [Petal](http://localhost:8000/) once ready. Use Auto for routing, Teach me for explanations or Check my answer for feedback. Starter cards fill the input for editing. Enter sends and Shift+Enter adds a line.

History keeps up to 30 conversations in browser local storage. Anyone using the same browser profile can read them. Delete individual chats from History. Each follow-up sends up to three previous exchanges to the local service, with prior answers limited to 4,000 characters each. The teacher and guide see that context. Retrieval and the critic use the latest message, so include the claim you want checked.

The [frontend source](frontend/) builds into `service/static`. Run `npm --prefix frontend ci` and `npm --prefix frontend run build` after editing JS or CSS, then rebuild Compose. The HTML and mascot live in the static directory. Run `node frontend/smoke.cjs` from the repo root with Chrome installed and the service online for the two-turn browser test. The [API reference](http://localhost:8000/docs) remains available.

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

For the benchmark environment on Apple Silicon with Python 3.11, substitute `python -m pip install -r requirements.lock` for the requirements installation above.

The first setup needs network access for model downloads. Place additional course PDFs in `data/raw_pdfs/` and rerun indexing before restarting the app. The indexer reads lowercase `.pdf` files directly in that directory and overwrites the tracked files in `data/db/`.

**Use a trusted index.** The [loader](retriever/vector_store.py) enables pickle deserialization. Rebuild from trusted PDFs before starting the app or evaluation. Both the teacher and critic load the index at import time.

**Data flow.** Streamlit teaching requests send the current message to Wikipedia. The API skips that lookup. Graph debugging and prompt printing are disabled. Use non-sensitive examples.

## Local inference API

Run from the project root after installing dependencies, rebuilding a trusted index and starting Ollama. Use one Uvicorn worker. The single-turn endpoint starts fresh. The web chat supplies recent context. Both skip Wikipedia.

```bash
TUTOR_CRITIC=structured python -m uvicorn service.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Or use Docker Desktop with Ollama on the host and the desired model already pulled. The image runs as a non-root user. Compose mounts only the lecture directory read-only, caches the embedding model and rebuilds the index inside the container on startup. First startup needs network access. Docker Desktop must be able to reach Ollama at `host.docker.internal:11434`.

```bash
TUTOR_CRITIC=structured docker compose up --build
```

Open [Petal](http://127.0.0.1:8000/) to chat or use [API documentation](http://127.0.0.1:8000/docs) to test endpoints. You can also use another terminal.

```bash
curl -fsS http://127.0.0.1:8000/ready
curl -fsS http://127.0.0.1:8000/chat -H 'Content-Type: application/json' \
  -d '{"message":"Explain expected value in two sentences."}'
curl -fsS http://127.0.0.1:8000/metrics
```

Stop Compose with `docker compose down`. Set `TUTOR_MODEL` to a locally installed Ollama model and `TUTOR_CRITIC` to `original` (default) or `structured` before startup. Only llama3.2 was tested. The native process accepts `TUTOR_TIMEOUT` in seconds (default 90) for each Ollama client operation. A turn may make several calls.

| Endpoint | Behavior |
| --- | --- |
| GET /health | Process liveness after graph startup |
| GET /ready | Checks that Ollama lists the selected model, otherwise 503 |
| POST /conversation | Browser chat with optional mode and up to three previous exchanges |
| POST /chat | Accepts a message of 1–2000 characters and returns reply, intent, model and critic |
| GET /metrics | Prometheus counters by status and intent, plus duration histograms by intent |

Chat responses include an X-Request-ID. The application logs IDs, response status, route and duration. Validation errors omit the submitted text. Expect 422 for invalid messages, 429 if the worker is busy, 504 for detected timeouts and 503 for other inference failures. The API has no authentication or TLS. Keep it on loopback. The [CI workflow](.github/workflows/tests.yml) runs model-free tests and builds and checks the image. Deployment remains manual.

### Local HTTP measurements

Run `TUTOR_CRITIC=structured python -m scripts.bench_api --repeats 5` with Ollama running and a trusted index. The script starts and stops a temporary API process. The [saved benchmark](results/api-benchmark.json) used an Apple M5, Python 3.11, the rebuilt v1 index and local Llama 3.2. It ran one first request and five warm requests per route in sequence.

| Route | First request | Warm p50 | Warm p95 |
| --- | ---: | ---: | ---: |
| Teaching command | 2.31 s | 2.31 s | 2.81 s |
| Explanation evaluation | 3.30 s | 2.40 s | 3.12 s |

The API was ready in 2.59 seconds, with 568 MiB resident memory for the Python worker at readiness. Ollama memory is excluded. The model may already have been warm. The teaching command bypassed the LLM router. With five warm samples the nearest-rank p95 equals the maximum. These are smoke measurements on two prompts, unsuitable for estimating production tail latency or answer quality.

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
- The [router](agents/router/intent_router.py) routes explicit teaching commands directly and classifies other messages at temperature zero with two allowed outputs. Unrecognized outputs default to evaluation. Each turn visits three of the five nodes in the [graph](graph/workflow.py).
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

The [evaluation script](scripts/eval_critic.py) calls the critic directly on eight explanations labeled correct and eight labeled as containing a conceptual gap. It prints aggregate metrics and saves predictions, feedback, timings, model settings, Git state and input hashes to `runs/critic-*.json`. Run from a Git checkout with the model installed. The other commands show retrieved text for random variables, conditional probability and independence.

**What the score means.** One example changes accuracy by 6.25 percentage points. The cases exercise retrieval and judgment together, so a wrong decision alone cannot identify which component failed. The suite bypasses routing, teaching and the final guiding question. Treat it as a smoke test.

### Local baseline

The [saved run](results/critic-baseline.json) used Llama 3.2, temperature 0, seed 42 and a separately rebuilt index. The report records the parent commit with uncommitted changes. The PDF loader warned about incomplete math font parsing, so check formulas before relying on extracted equations.

| Actual label | Predicted gap | Predicted pass |
| --- | ---: | ---: |
| Gap | 4 | 4 |
| Correct | 0 | 8 |

Accuracy was **12/16 (75%)**. Gap precision was 100%, recall 50% and F1 66.7%. The critic missed misconceptions about sample space, expected value, continuous expectation and variance. Review the retrieved passages for these four cases before changing the prompt.

The [shared parser](agents/decisions.py) accepts only standalone `PASS` or `PASS.`, ignoring case and surrounding whitespace. The evaluator rejects blank responses. Run the model-free regression tests with `python -m unittest discover -s tests -v`. GitHub Actions runs the same command on pushes and pull requests.

## Development benchmark

The [dataset](evaluation/cases.jsonl) pairs a correct explanation with a misconception for each of 24 topics. Development includes the original 16 examples and 16 new ones. The remaining 16 examples cover eight separate topics reserved for testing. These are authored examples with provisional labels, pending independent review. They do not represent observed student performance.

Run from the repository root after rebuilding the trusted course index. The first command only needs the embedding model. The second also needs Ollama.

```bash
python -m scripts.eval_retrieval --split dev
python -m scripts.eval_critic --split dev
```

The retrieval report overwrites `runs/retrieval-dev.json`. The critic writes a timestamped report. Both accept `--split baseline` for the original examples and `--split test` for final evaluation. Keep test results out of model selection.

### How to read the labels

- `has_gap` marks a substantive error or missing core idea. Informal phrasing alone is acceptable. Review ambiguous cases against the lecture before freezing labels.
- `pages` lists one-based PDF pages that directly explain or refute the claim. Empty lists mean no direct evidence was assigned. Other useful pages may exist.
- A hit means at least one labeled page occurs in the first k **chunks**. Multiple chunks from one page consume multiple ranks, matching the critic. MRR@4 averages reciprocal first-hit rank with zero for misses. Both metrics exclude unlabeled cases.

### Results on 32 development cases

[MiniLM retrieval](results/retrieval-dev.json) found a labeled page for 12/20 queries at rank one, 12/20 within two and 13/20 within four. MRR@4 was 0.6125. Twelve queries had no page labels.

[The critic](results/critic-dev.json) scored 22/32 (68.75% accuracy), with 100% gap precision, 37.5% recall and 54.5% F1. It accepted all 16 correct explanations. The original 16-case score and this score use different examples.

| Evidence for the 16 misconceptions | Detected | Missed |
| --- | ---: | ---: |
| Labeled page in top four | 0 | 6 |
| Labeled page absent from top four | 1 | 3 |
| No page label assigned | 5 | 1 |

The two runs used the same FAISS index hash. The table joins their outputs by case ID. These small groups differ by topic and difficulty, so the counts cannot establish a causal effect of retrieval.

For the original four missed misconceptions, the variance evidence ranked first and the mean definition ranked fourth. Continuous expectation missed both labeled pages. Sample space had no direct page label.

## Retrieval ablation

Run `python -m scripts.ablation` after rebuilding the index with only Expectations.pdf and starting Ollama. The [experiment](scripts/ablation.py) writes a timestamped JSON file in `runs/`. The [saved report](results/ablation-dev.json) contains 148 local model responses with chunk IDs, page ranks and verdicts. The 16 test examples remain reserved.

Each condition uses the same Llama 3.2 critic, prompt template, seed 42 and temperature zero. Only the textbook field changes. The control leaves it empty. [BM25](retriever/ranking.py) uses unique normalized query terms, k1=1.5 and b=0.75. Hybrid sums 1/(60 + rank) across MiniLM and BM25 rankings. Automatic methods return up to four chunks. Manual selection cycles through labeled pages in order, taking at most four chunks. It requires labels and serves only as a diagnostic.

### Same 20 examples with labeled pages

| Context | Hit@4 | MRR@4 | Gaps detected / 10 | Correct answers flagged / 10 | Gap F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empty | — | — | 5 | 3 | 55.6% |
| MiniLM | 65% | 0.613 | 1 | 0 | 18.2% |
| BM25 | 50% | 0.467 | 1 | 1 | 16.7% |
| Hybrid | 80% | 0.600 | 0 | 0 | 0% |
| Manually selected | — | — | 2 | 2 | 28.6% |

Hybrid retrieved a labeled page for 16 of 20 queries, three more than MiniLM. Yet the critic passed every answer in this subset with hybrid context. Even manual evidence left eight misconceptions undetected. Keep MiniLM in the app while investigating the critic.

### All 32 development examples

| Context | Accuracy | Gap precision | Gap recall | Gap F1 |
| --- | ---: | ---: | ---: | ---: |
| Empty | 68.75% | 68.75% | 68.75% | 68.75% |
| MiniLM | 68.75% | 100% | 37.5% | 54.55% |
| BM25 | 59.38% | 80% | 25% | 38.10% |
| Hybrid | 62.50% | 100% | 25% | 40% |

**Scoring caveat.** The strict parser treats explanations ending in PASS as critiques. Seven empty-context responses had this format, including four labeled misconceptions. In a sensitivity check, accepting a final standalone PASS token with optional period reduced empty-context F1 to 56% and MiniLM F1 to 47.62%. This alternative can also misread prose. This motivated the structured experiment below.

## Structured critic experiment

Try the optional dense control with `TUTOR_CRITIC=structured python -m streamlit run app.py`. The default remains the original critic. The [structured critic](agents/critic/structured.py) returns a verdict, reason and passage number. The guide asks for clarification when the critic abstains or its output fails validation.

Run `python -m scripts.check_structured` to audit the [saved results](results/structured-dev.json) without model inference. To repeat the 180 calls, use `python -m scripts.eval_structured` with the original lecture deck, matching rebuilt index and local model digest. It replays the [Phase 3](results/ablation-dev.json) chunks in order and saves a timestamped report under `runs/`.

| Structured variant | Correct / 32 | Gaps caught / 16 | False alarms / 16 | Uncertain / 32 | Correct on shared 20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| MiniLM control | 25 | 10 | 0 | 3 | 14 |
| Guided MiniLM | 24 | 13 | 4 | 3 | 14 |
| Guided empty context | 26 | 11 | 1 | 0 | 15 |
| Guided BM25 | 21 | 13 | 5 | 5 | 12 |
| Guided hybrid | 21 | 12 | 3 | 7 | 12 |
| Guided manual pages | — | — | — | — | 10 |

All 180 responses passed format validation. Uncertain responses receive no credit in the correct counts. Manual pages were available on 20 examples and produced eight abstentions. The guided prompt adds checks for counterexamples and irrelevant evidence. Only the two MiniLM variants isolate this prompt change.

Empty context had the most correct decisions. The MiniLM control avoided false alarms and kept course evidence available, so it is the opt-in trial. These small development results do not establish whether the model used the cited passages correctly. See [decision 08](decisions.md) for the rollout criteria.

## Supervised misconception detection

The [training pilot](training/README.md) adds 64 synthetic statements on 16 separate topic IDs. The classifiers use statement text alone. They see no case IDs, retrieval context or evaluation examples during fitting. Labels remain provisional. A blind Llama check disagreed on 25/64 statements. The held-out test set remains unused for scoring.

| Method | Correct / 32 dev | Gaps caught / 16 | False alarms / 16 | Gap F1 |
| --- | ---: | ---: | ---: | ---: |
| Word count + logistic regression | 15 | 11 | 12 | 56.41% |
| TF-IDF + logistic regression | 17 | 10 | 9 | 57.14% |
| Frozen MiniLM + logistic regression | 20 | 8 | 4 | 57.14% |
| MiniLM last block + head, three-seed mean | 17 | 5 | 4 | 39.80% |
| Original MiniLM retrieval + Llama critic | 22 | 6 | 0 | 54.55% |

The original critic and frozen classifier use MiniLM differently. The former retrieves passages for Llama. The latter classifies embeddings directly. Frozen embeddings reduced false alarms relative to TF-IDF but missed two more gaps. No supervised model replaced the tutor.

Run these commands from the project root after dependency setup. The first training run needs the pinned Hugging Face model or its local cache. The optional label check needs Ollama.

```bash
.venv/bin/python -m scripts.review_training
.venv/bin/python -m scripts.classifiers
.venv-tracking/bin/python -m scripts.track runs/classifiers/classifier-dev.json
```

[Training code](scripts/classifiers.py) uses CPU, seeds 42, 123 and 456, five epochs, batch size eight and a fixed 0.5 threshold. Fine-tuned accuracy was 53.13% ± 3.13 percentage points (sample standard deviation). [Saved predictions](results/classifier-dev.json) include scores and losses. Each run overwrites local checkpoints and the report under `runs/classifiers/`. The script reloads each checkpoint to verify predictions. Import a run before changing settings to retain the report in MLflow.

## Reproduce and compare runs

[Benchmark v1](evaluation/v1.json) records SHA-256 hashes and ordered split IDs. From the repository root, verify the dataset and PDF with `python -m scripts.benchmark_version`. Add `--index data/db` to check the exact FAISS and pickle bytes. The original checked-in index differs from the benchmark rebuild. On the development machine the matching rebuild is in `runs/local/data/db`. For a new version, run `python -m scripts.benchmark_version --create evaluation/v2.json --index data/db` and commit the new manifest with the corresponding inputs. Existing manifests cannot be overwritten by this command.

### Local MLflow

Use the separate tracking environment to import the reviewed reports without rerunning Ollama. These commands use Python 3.11 and uv.

```bash
uv venv --python 3.11 .venv-tracking
uv pip sync --python .venv-tracking/bin/python tracking.lock
.venv-tracking/bin/python -m scripts.track
MLFLOW_DISABLE_TELEMETRY=true .venv-tracking/bin/mlflow server --host 127.0.0.1 --port 5001 --backend-store-uri "sqlite:///$PWD/.mlflow/runs.db" --no-serve-artifacts
```

Open [local MLflow](http://127.0.0.1:5001) and select **probability-tutor**. The default import creates 20 runs from six reports. Repeating the import skips completed variants. To import a new report, pass its path after `scripts.track`. Use `--manifest evaluation/v2.json` for a matching new version. Structured replay remains tied to the original Phase 3 report. Import is explicit after inference.

Compare the same split and stage. For structured runs inspect `all_dev.correct_total`, `all_dev.coverage` and `all_dev.decided.f1` together. Use `supported.*` when including manual evidence. The local database and artifacts are ignored by Git. To reproduce an older version, use its Git revision and corresponding benchmark files.

### Evidence audit

Run `python -m scripts.evidence` in the tutor environment to regenerate `runs/evidence-dev.json` from the reviewed reports. The [saved audit](results/evidence-dev.json) excludes the 12 examples without page labels. On 20 labeled examples, the MiniLM control had a labeled page available 13 times, cited a passage 17 times and matched a labeled page six times. Guided hybrid had 16 available, 14 cited and six matches. These counts measure page agreement only. Assess factual support by reviewing each passage against the stated reason.

## ML engineering roadmap

| Priority | Work | Evidence to publish |
| --- | --- | --- |
| 1. Verify repeatability | Repeat the baseline from a clean commit and compare predictions across runs. Record the embedding revision and check PDF math extraction. | Per-case agreement and a versioned index manifest. |
| 2. Build a held-out set | Keep the existing 16 cases for development. Add independently reviewed explanations, including correct paraphrases, subtle errors and topics absent from the notes. Label supporting pages where available. Keep variants of the same underlying example in one split. | A dataset description, split counts and label guidelines. |
| 3. Improve critic reliability | Review evidence references and reasons for false passes and abstentions. Tune chunk size and top-k on development data only. | Page hit rate at k on supported cases, gap precision, recall and F1, plus the false-positive rate on correct explanations. Break down results by evidence availability. |
| 4. Test the full tutor | Label intent on direct questions and multi-turn follow-ups. Review teaching answers for factual support and guiding questions for answer leakage. | Router macro-F1, a human review rubric and examples of failures by stage. |
| 5. Measure serving performance | Measure mixed traffic and tune concurrency. Evaluate bounded retries for transient failures. Test unavailable Wikipedia and Ollama services. | Before/after memory use and p50/p95 latency by route on named hardware, separating cold starts from warm requests. |

For the first experiment, inspect cases where manually selected evidence fixes a mistake. Check whether FAISS missed the relevant page or returned distracting passages. If the critic still fails with the right page, review the label and prompt before changing the retriever.

### Maintenance backlog

- Add CI for mocked graph paths and a small PDF indexing fixture. Keep model-dependent evaluation separate from fast tests.
- Replace or retire [the legacy chat loop](scripts/chat_loop.py), which imports the missing `agents.chat_agent` module. Use Streamlit today.
- Consolidate the retrieval inspection scripts and remove unused web wrappers once their intended scope is clear. The active graph uses Wikipedia directly.
- Show source pages in the UI so students can check the evidence.
