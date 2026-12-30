# Experiments and reproducibility

## Computer Networks

The [54 queries](../evaluation/networking.tsv) cover 27 topics across nine lecture PDFs (562 pages, 644 chunks). Each row starts with acceptable lecture.page references, using one-based PDF pages. The second half paraphrases the first half in order. Hit@4 counts questions with a labeled page among the first four chunks. MRR@4 averages reciprocal first-hit rank, assigning zero to misses.

| Retriever | Direct hits | Paraphrase hits | Overall Hit@4 | MRR@4 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM + FAISS | 27/27 | 15/27 | 77.8% | 0.579 |
| BM25 | 23/27 | 6/27 | 53.7% | 0.444 |
| Reciprocal rank fusion | 25/27 | 12/27 | 68.5% | 0.574 |

Direct labels came from slide inspection before ranking. Paraphrases were authored after inspecting direct results. These pairs share labels and are exploratory. Other pages may also be useful. Scores measure page retrieval only. [Saved predictions](../results/networking.json) include input hashes and per-query ranks.

With the original files under `data/raw_pdfs/computernetworks/` and native dependencies installed, rebuild in a separate checkout to preserve your active index. The evaluator checks file identities against the saved report.

```bash
python -m scripts.index_data
python -m scripts.eval_networking > networking-repeat.json
```

The graph has 21 concepts, 21 questions and 20 prerequisite edges. All endpoints exist and the graph is acyclic. Spot checks after cue scoring place TCP on lecture 4 page 2, HTTP on lecture 2 page 33 and DNS on lecture 2 page 52. Independent review of instructional quality remains open.

## Query rewriting and reranking

We added [nine questions](../evaluation/networking_fresh.tsv), one per lecture, before scoring. They use different page labels from the original pairs. These are authored questions from the same decks, including one about grading. The fresh set is exploratory and its baseline was visible before the reranker ran.

Each cell shows **hits in four chunks / MRR@4**. All searches use the same MiniLM index.

| Strategy | Direct (27) | Paraphrased (27) | Fresh (9) |
| --- | ---: | ---: | ---: |
| Original | 27 / .765 | 15 / .392 | 6 / .519 |
| Search generated terms alone | 16 / .414 | 10 / .278 | 4 / .361 |
| Reciprocal rank fusion, k=60 | 23 / .636 | 13 / .358 | 6 / .454 |
| Alternate unique chunks, original first | 24 / .707 | 15 / .398 | 4 / .444 |
| Promote one of eight original chunks | 27 / .648 | 14 / .327 | 7 / .454 |

Local Ollama Llama 3.2 3B Q4_K_M (digest prefix `a80c4f17acd5`, seed 42, temperature 0) generated terms from each question and course name. A separate constrained call selected one excerpt from the first 450 characters of each candidate. It picked position 1 or 8 on 45/63 questions. Median call times were 524 ms for rewriting and 466 ms for selection on the development machine. Timings include local request overhead and depend on caching.

**Decision.** Keep the original query. Only 16/27 paraphrases have a labeled page in the first eight chunks. Even a perfect selector over those eight could recover just one additional hit. Inspect alternative relevant pages for the other 11 before tuning the candidate search.

After building the same index, replay the [saved model outputs](../results/rewrite.json) without Ollama or regenerate with local Ollama. The replay checks the index, query hashes and candidate page order. It reuses recorded timings.

```bash
python -m scripts.eval_rewrite --replay results/rewrite.json > replay.json
TUTOR_MODEL=llama3.2 python -m scripts.eval_rewrite > regenerated.json
```

## Probability benchmark

The following reports describe the original probability benchmark. Run commands at the repository root. Reproducing model runs requires the matching original PDF and index. The saved evaluations can be inspected without them.

## Evaluate the critic

After setup, run these commands from the repository root.

```bash
python -m scripts.eval_critic
```

The [evaluation script](../scripts/eval_critic.py) calls the critic directly on eight explanations labeled correct and eight labeled as containing a conceptual gap. It prints aggregate metrics and saves predictions, feedback, timings, model settings, Git state and input hashes to `runs/critic-*.json`. Run from a Git checkout with the model installed.

**What the score means.** One example changes accuracy by 6.25 percentage points. The cases exercise retrieval and judgment together, so a wrong decision alone cannot identify which component failed. The suite bypasses routing, teaching and the final guiding question. Treat it as a smoke test.

### Local baseline

The [saved run](../results/critic-baseline.json) used Llama 3.2, temperature 0, seed 42 and a separately rebuilt index. The report records the parent commit with uncommitted changes. The PDF loader warned about incomplete math font parsing, so check formulas before relying on extracted equations.

| Actual label | Predicted gap | Predicted pass |
| --- | ---: | ---: |
| Gap | 4 | 4 |
| Correct | 0 | 8 |

Accuracy was **12/16 (75%)**. Gap precision was 100%, recall 50% and F1 66.7%. The critic missed misconceptions about sample space, expected value, continuous expectation and variance. Review the retrieved passages for these four cases before changing the prompt.

The [shared parser](../agents/decisions.py) accepts only standalone `PASS` or `PASS.`, ignoring case and surrounding whitespace. The evaluator rejects blank responses. Run the model-free regression tests with `python -m unittest discover -s tests -v`. GitHub Actions runs the same command on pushes and pull requests.

## Development benchmark

The [dataset](../evaluation/cases.jsonl) pairs a correct explanation with a misconception for each of 24 topics. Development includes the original 16 examples and 16 new ones. The remaining 16 examples cover eight separate topics reserved for testing. These are authored examples with provisional labels, pending independent review. They do not represent observed student performance.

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

[MiniLM retrieval](../results/retrieval-dev.json) found a labeled page for 12/20 queries at rank one, 12/20 within two and 13/20 within four. MRR@4 was 0.6125. Twelve queries had no page labels.

[The critic](../results/critic-dev.json) scored 22/32 (68.75% accuracy), with 100% gap precision, 37.5% recall and 54.5% F1. It accepted all 16 correct explanations. The original 16-case score and this score use different examples.

| Evidence for the 16 misconceptions | Detected | Missed |
| --- | ---: | ---: |
| Labeled page in top four | 0 | 6 |
| Labeled page absent from top four | 1 | 3 |
| No page label assigned | 5 | 1 |

The two runs used the same FAISS index hash. The table joins their outputs by case ID. These small groups differ by topic and difficulty, so the counts cannot establish a causal effect of retrieval.

For the original four missed misconceptions, the variance evidence ranked first and the mean definition ranked fourth. Continuous expectation missed both labeled pages. Sample space had no direct page label.

## Retrieval ablation

Run `python -m scripts.ablation` after rebuilding the index with only Expectations.pdf and starting Ollama. The [experiment](../scripts/ablation.py) writes a timestamped JSON file in `runs/`. The [saved report](../results/ablation-dev.json) contains 148 local model responses with chunk IDs, page ranks and verdicts. The 16 test examples remain reserved.

Each condition uses the same Llama 3.2 critic, prompt template, seed 42 and temperature zero. Only the textbook field changes. The control leaves it empty. [BM25](../retriever/ranking.py) uses unique normalized query terms, k1=1.5 and b=0.75. Hybrid sums 1/(60 + rank) across MiniLM and BM25 rankings. Automatic methods return up to four chunks. Manual selection cycles through labeled pages in order, taking at most four chunks. It requires labels and serves only as a diagnostic.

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

Try the optional dense control with `TUTOR_CRITIC=structured python -m streamlit run app.py`. The default remains the original critic. The [structured critic](../agents/critic/structured.py) returns a verdict, reason and passage number. The guide asks for clarification when the critic abstains or its output fails validation.

Run `python -m scripts.check_structured` to audit the [saved results](../results/structured-dev.json) without model inference. To repeat the 180 calls, use `python -m scripts.eval_structured` with the original lecture deck, matching rebuilt index and local model digest. It replays the [Phase 3](../results/ablation-dev.json) chunks in order and saves a timestamped report under `runs/`.

| Structured variant | Correct / 32 | Gaps caught / 16 | False alarms / 16 | Uncertain / 32 | Correct on shared 20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| MiniLM control | 25 | 10 | 0 | 3 | 14 |
| Guided MiniLM | 24 | 13 | 4 | 3 | 14 |
| Guided empty context | 26 | 11 | 1 | 0 | 15 |
| Guided BM25 | 21 | 13 | 5 | 5 | 12 |
| Guided hybrid | 21 | 12 | 3 | 7 | 12 |
| Guided manual pages | — | — | — | — | 10 |

All 180 responses passed format validation. Uncertain responses receive no credit in the correct counts. Manual pages were available on 20 examples and produced eight abstentions. The guided prompt adds checks for counterexamples and irrelevant evidence. Only the two MiniLM variants isolate this prompt change.

Empty context had the most correct decisions. The MiniLM control avoided false alarms and kept course evidence available, so it is the opt-in trial. These small development results do not establish whether the model used the cited passages correctly. See [decision 08](../decisions.md) for the rollout criteria.

## Supervised misconception detection

The [training pilot](../training/README.md) adds 64 synthetic statements on 16 separate topic IDs. The classifiers use statement text alone. They see no case IDs, retrieval context or evaluation examples during fitting. Labels remain provisional. A blind Llama check disagreed on 25/64 statements. The held-out test set remains unused for scoring.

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

[Training code](../scripts/classifiers.py) uses CPU, seeds 42, 123 and 456, five epochs, batch size eight and a fixed 0.5 threshold. Fine-tuned accuracy was 53.13% ± 3.13 percentage points (sample standard deviation). [Saved predictions](../results/classifier-dev.json) include scores and losses. Each run overwrites local checkpoints and the report under `runs/classifiers/`. The script reloads each checkpoint to verify predictions. Import a run before changing settings to retain the report in MLflow.

## Reproduce and compare runs

[Benchmark v1](../evaluation/v1.json) records SHA-256 hashes and ordered split IDs. From the repository root, verify the dataset and PDF with `python -m scripts.benchmark_version`. Add `--index data/db` to check the exact FAISS and pickle bytes. The original checked-in index differs from the benchmark rebuild. On the development machine the matching rebuild is in `runs/local/data/db`. For a new version, run `python -m scripts.benchmark_version --create evaluation/v2.json --index data/db` and commit the new manifest with the corresponding inputs. Existing manifests cannot be overwritten by this command.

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

Run `python -m scripts.evidence` in the tutor environment to regenerate `runs/evidence-dev.json` from the reviewed reports. The [saved audit](../results/evidence-dev.json) excludes the 12 examples without page labels. On 20 labeled examples, the MiniLM control had a labeled page available 13 times, cited a passage 17 times and matched a labeled page six times. Guided hybrid had 16 available, 14 cited and six matches. These counts measure page agreement only. Assess factual support by reviewing each passage against the stated reason.
