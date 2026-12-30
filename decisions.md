# Tutor engineering decision log

Use this file to resume work. The [README](README.md) describes what runs today. This log records the alternatives, evidence and trade-offs behind changes. Entries 01–06 reconstruct earlier work from code and saved experiments. All entries below began on 2026-12-25.

When changing a decision, append a numbered entry with the date, status, rationale, evidence, consequences and a condition for revisiting it. Reference the earlier entry so the original reasoning stays visible. Keep exploratory results separate from changes to the live tutor.

## 01 · Keep the two tutoring modes · Adopted

Questions need explanations. Student claims need feedback that helps the student reason. Retain the five-node LangGraph workflow with three nodes per turn. The teacher uses two local chunks plus Wikipedia, while the critic uses four local chunks and passes feedback to the Socratic guide. Exact normalized TEACH_ME selects teaching. Unrecognized labels fall back to evaluation. This avoids routing ambiguous strings containing both labels to teaching. Revisit after collecting labeled multi-turn routing examples.

## 02 · Measure the critic before adding agents · Adopted

The original 16-case script exercises only the critic. A prior 93.75% figure had no saved run in the repository. Treat reproducible artifacts as the basis for performance claims. Keep local Ollama and MiniLM for these small experiments. GPU training infrastructure can wait until a measured bottleneck warrants it.

Use Llama 3.2 with temperature zero and seed 42, a Python 3.11 [dependency lock](requirements.lock), a trusted rebuilt index and saved per-case outputs. Keep routine reports under ignored `runs/` and copy reviewed runs into `results/`. The original reports were produced with uncommitted changes. A Git SHA alone cannot recreate that state. PDF math font extraction also needs review.

## 03 · Align verdict handling · Adopted for the original critic

The evaluator used a prefix check and the guide required an exact match. Share [one parser](agents/decisions.py) accepting standalone PASS with optional final period, ignoring case and surrounding whitespace. This prevents a critique beginning with PASS from being accepted. Blank evaluation output raises an error. Add regression tests to CI and keep model runs separate.

The [baseline](results/critic-baseline.json) accepted all eight correct explanations but caught four of eight gaps. Report gap precision, recall, F1 and confusion counts because accuracy hides missed misconceptions. One answer moves this small baseline by 6.25 percentage points.

## 04 · Group examples by topic · Adopted provisionally

Pair one correct explanation and one misconception per topic. Keep the original 16 cases inside the 32 development examples. Reserve 16 examples on eight other topics for final evaluation. Do not tune against test predictions. The [labels](evaluation/cases.jsonl) are authored and provisional. Review them independently before claiming generalization. Add real student examples only with appropriate consent and privacy safeguards.

## 05 · Separate evidence retrieval from judgment · Adopted

Use one-based pages from the single Expectations.pdf deck. Score a hit if any labeled page occurs in the top k chunks, with repeated pages consuming ranks as in the app. Exclude unlabeled cases from retrieval denominators. Missing labels do not prove evidence is absent. Keep all cases in the automatic critic comparison.

[MiniLM](results/retrieval-dev.json) hit 13/20 at four chunks. [The critic](results/critic-dev.json) caught 6/16 gaps overall and missed all six gaps with a retrieval hit. That association could reflect case difficulty. Compare the same cases across evidence conditions before changing the retriever.

## 06 · Compare five evidence conditions · Completed

Hold the critic fixed. Compare an empty textbook field, MiniLM, BM25, reciprocal rank fusion and manually labeled pages. BM25 uses k1=1.5 and b=0.75. Equal-weight fusion with constant 60 avoids calibrating lexical and vector scores on a tiny sample. Cap evidence at four chunks. Manual evidence uses labels, so it is a diagnostic available only on 20 cases. See the [ranking code](retriever/ranking.py) and [148 responses](results/ablation-dev.json).

Hybrid improved Hit@4 from 65% to 80% but the critic passed all 20 labeled cases. Manual evidence caught only 2/10 gaps. Keep MiniLM in the app and defer reranking until feedback quality can be measured reliably.

## 07 · Separate the verdict from prose · Experiment

Seven no-context outputs ended in PASS with extra text. Counting them as passes moved gap F1 from 68.75% to 56%. Avoid another fragile text heuristic. Compare schema-constrained PASS, GAP and UNCERTAIN with separate reasons and a passage number. Zero means no passage cited. Validate references against the supplied list. A valid number does not prove factual support.

Replay the exact Phase 3 chunk IDs for all five conditions. Add a dense control using the same schema without the extra mathematical checks. Only this control isolates the added guidance. The comparison with Phase 3 changes both prompt and output format. Require matching dataset, model, PDF and FAISS hashes. Report coverage, invalid counts and correct decisions over the full denominator alongside decided-only metrics. Keep the existing app behavior during the experiment.

## 08 · Offer structured feedback as an opt-in mode · Adopted for local trials

Use `TUTOR_CRITIC=structured` to select the dense control at graph initialization. Keep the original path as default for comparison. The dense control caught 10/16 gaps, flagged zero correct cases and deferred three cases. The extra guidance caught 13/16 gaps but flagged four correct answers and also deferred three. Prefer fewer unjustified corrections for this trial. This preference is a design choice pending student feedback.

A structured verdict takes precedence over any PASS text in its reason. Ask for clarification on UNCERTAIN or invalid output. The offline evaluator distinguishes these two outcomes for diagnosis. Network and model service errors still propagate. The original CLI benchmark stays on the original critic for reproducibility.

Revisit after independent label review, a check of citation relevance and evaluation of the guide's actual responses. Review false passes on expected value, the die example and the waiting-time example first. The graph smoke test used mocked model replies and real local retrieval. It verifies prompt selection, not the quality of the generated question.

## 09 · Evaluate abstentions alongside accuracy · Adopted

The [structured report](results/structured-dev.json) passed the [offline audit](scripts/check_structured.py) across 180 responses. No invalid format appeared. Guided hybrid had 85.7% gap F1 among decisions but abstained seven times and made 21 correct decisions in 32 trials. Guided empty context made 26 correct decisions without abstaining. On the shared 20 examples, manual evidence produced eight abstentions and ten correct decisions. Keep the empty-context control in future comparisons. Report counts on the full denominator before ranking methods by conditional F1.

Next, check whether cited passages actually support the reasons and whether clarification prompts help students recover. Preserve the untouched test split until labels and selection criteria are fixed.

## 10 · Keep experiment tracking local and separate · Adopted 2026-12-25

Use MLflow with SQLite and a local artifact directory in ignored `.mlflow/`. Isolate the [tracking lock](tracking.lock) from the inference environment to preserve the model dependency versions. Import saved reports after evaluation so tracking failures cannot interrupt inference. Keep reviewed JSON in Git as the portable record. No remote tracking service is required.

Import one run per variant, keyed by the report hash, manifest hash and variant. Keep supported-subset scores separate from all-development scores. Preserve the original start time as a parameter where available. MLflow timestamps describe import time. A second import created zero duplicates. All 14 runs matched their saved metrics and source artifacts. Revisit local SQLite if multiple contributors need concurrent writes.

## 11 · Pin evaluation inputs by content · Adopted 2026-12-25

The repository's saved FAISS file differs from the rebuilt one used in the published comparisons. Keep both untouched. The [v1 manifest](evaluation/v1.json) pins the dataset, split membership, lecture, rebuilt index and docstore. The manifest records hashes, not backups. Use Git to retain the exact case file and lecture for each version. Regenerating a pickle can change its bytes even when chunk text is equivalent. Check mismatches before comparing runs.

Older critic reports lack a dataset hash. The importer checks their ordered explanations and labels against the corresponding split. The docstore hash is recorded in the structured report only. Do not infer that earlier runs captured identical dependency or docstore state.

## 12 · Audit evidence selection separately · Adopted 2026-12-25

Map the one-based reference in each structured answer back to its Phase 3 page. On the 20 labeled cases, the dense control cited 17 times and matched a labeled page six times. Relevant pages were available 13 times. Hybrid made six matches from 14 citations with a labeled page available 16 times. See the [case-level audit](results/evidence-dev.json).

A matching page can still contain an irrelevant chunk. A mismatch can reflect incomplete labels. Manual evidence can only cite preselected labeled pages. Review the reason and actual passage before interpreting a citation as support. Prioritize cases where a labeled page was available but the critic cited another page.

## 13 · Separate classifier training from evaluation · Pilot, 2026-12-25

Train on [64 synthetic claims](training/pairs.tsv) rather than fitting on the 32 development examples already used to assess the LLM. Keep the 16 test examples reserved. Screen exact duplicates and topic IDs. These checks do not rule out semantic overlap or annotation shortcuts. The blind local model check disagreed on 25 statements. Retain the provisional authored labels with [review notes](training/README.md) and require independent review before making generalization claims.

## 14 · Keep the supervised models offline · Adopted 2026-12-25

Compare word count, TF-IDF and frozen MiniLM logistic regression with last-block MiniLM fine-tuning. Use a fixed 0.5 threshold and three seeds for tuning. The small workload fits local CPU. No Kaggle uploads were needed.

Frozen MiniLM got 20/32 right with four false alarms. TF-IDF also achieved 57.14% gap F1 but raised nine false alarms. Fine-tuning averaged 17/32, with losses still close to 0.69. This is weak evidence of learning under this training protocol. The original dense critic scored 22/32 and the structured control scored 25/32 with three deferrals. The supervised models cannot supply reasons or defer. Keep the app unchanged and prioritize independently labeled explanations before more training.

A second run reproduced all [six model results](results/classifier-dev.json) exactly on the same machine. Each checkpoint reloaded the trained last block and head over the pinned base model. MLflow now holds 20 completed runs including 15 epoch loss observations across three tuned variants.

## 15 · Serve one turn at a time · Adopted for local use, 2026-12-25

Reuse the LangGraph workflow behind [FastAPI](service/api.py). Streamlit keeps conversation history and its Wikipedia lookup. API calls get fresh state and only local retrieval. This avoids mixing student conversations or sending messages to Wikipedia. Model and critic settings apply at startup. Both paths now share one cached FAISS loader per process. Restart after reindexing. Disable graph debug traces and user-input printing.

Use a nonblocking single inference slot per process, a 429 response when occupied and per-operation Ollama timeouts. Automatic retries could duplicate slow generations. Keep failures explicit until we measure how often retries help. Track response counts and duration without student text. Readiness checks model availability, while liveness checks the process. Revisit concurrency after measuring realistic traffic.

## 16 · Handle explicit teaching commands before model routing · Adopted 2026-12-25

The first real API benchmark returned 200 but routed an explicit request to explain expected value into evaluation. Constraining the output labels alone did not correct the error. Route messages beginning with Explain, Teach me or Walk me through directly, including optional Please. Use a constrained model for the remaining messages. This supersedes the model-only dispatch in decision 01. The benchmark rejects wrong routes and empty responses. Add broader routing cases before making accuracy claims.

## 17 · Validate containers locally before deployment · Adopted 2026-12-25

Build an allowlisted Python image and rebuild the FAISS index from mounted course PDFs. Keep the model server on the host. Docker Desktop served both paths through the original critic and the metrics endpoint counted one request on each. Native structured inference completed 12 HTTP calls on Apple M5. See the [raw measurements](results/api-benchmark.json). The five warm samples per path are preliminary. RSS describes the API process only. The Docker teaching example also described a possible outcome as a trial value, so successful HTTP checks do not establish teaching quality.

CI builds the image after model-free tests. Keep deployment local until authentication, traffic limits, host requirements and a deployment target are defined.

## 18 · Open the interactive API docs at the base URL · Adopted 2026-12-25

The healthy container returned 404 at the address users naturally tried first. Redirect GET / to /docs so visitors can try POST /chat directly. Keep Streamlit as the separate conversational interface. A regression test follows the redirect and checks the docs response.

## 19 · Make Petal the main local experience · Adopted 2026-12-25

Supersedes decision 18. Serve the responsive chat at / and keep /docs for developers. Use pink accents for actions and mode selection, dark text for contrast and white surfaces for reading. Bundle type, math rendering and icons locally. Docker serves built files through FastAPI, without a second web server or an external asset host.

Preserve POST /chat as a single-turn contract. POST /conversation accepts up to three user and assistant pairs plus an explicit mode. Mode overrides only affect routing. The current claim drives retrieval and criticism. Browser history keeps up to 30 chats in local storage with per-chat deletion. Treat this as a single-user local feature and revisit retention before a shared deployment. Smoke-test desktop and mobile layouts, a mode change, a follow-up and history restoration after reload.

## 20 · Select one source per chat · Adopted 2026-12-27

Keep the original lecture as the default. Store uploaded PDFs in a separate local Docker volume with generated identifiers. Rebuild document-specific indexes from PDF text and cache the three most recent indexes in memory. Selecting a different source starts a fresh chat and reopening history restores its source. Use black, navy and amber for the interface. The uploaded library is shared across browsers on this local server. It has no OCR, user isolation or automatic deletion.

## 21 · Use a document workspace · Adopted 2026-12-27

Follow SS_DESIGN.png with a full-width header, PDF sidebar and conversation pane. Keep the current document visible above chat and move the library into a drawer on narrow screens. Use a dark background, amber controls and DM Sans for interface text. Keep dedicated math glyphs for equations. The stacked logo replaces the mascot.

## 22 · Index nested course decks · 2026-12-27

Scan nested PDF folders on startup and preserve slide boundaries, filenames and one-based page labels from the loader. Remove the recurring institution header and skip identical cleaned slides within a deck. Use 500-character chunks with 50-character overlap. Keep a collection view and filter retrieval by document hash for lecture-specific study. This is text retrieval. Diagram interpretation and mastery tracking remain separate work. Keep the v1 probability benchmark separate from the active course.

## 23 · Separate course graphs · 2026-12-27

Use the first folder under data/raw_pdfs as the course boundary. Group browser folder uploads by a fresh identifier and persist them alongside their PDFs. Restrict course retrieval by course ID or a dedicated uploaded-course index. The networking map uses authored relationships gated by matches in the slides. Other courses use TF-IDF terms, page co-occurrence and reading order. These are exploratory links, not validated prerequisites or student progress estimates. Show up to six text matches per concept, prioritizing repeated mentions.

## 24 · Use short, adaptive diagnostic rounds · 2026-12-28

Use deterministic multiple-choice scoring to avoid depending on the LLM critic for labels. The networking bank uses authored scenarios and related PDF excerpts. Generic courses use extracted terms with the answer masked. Rank excerpts by overlap with the question and explanation, penalizing cover pages. Treat these as review references pending independent verification.

Limit each round to three different concepts. Follow an outgoing edge after a correct answer or an incoming edge after a miss. Recommend a missed concept with no missed direct predecessor. This tests possible gaps without assuming every prerequisite is weak. Keep attempts transient until learner identity and retention controls are in place. The local endpoint trusts the submitted attempt history and is for practice only.

## 25 · Finish the single-learner loop · 2026-12-30

Use SQLite in the existing documents volume. Record quiz outcomes only, with idempotency by course, session and position. Recompute Bayesian Knowledge Tracing estimates and review dates from events. Keep unauthenticated practice local. Use provisional priors, show raw counts, and distinguish retrieved page links from verified factual citations. See [system design](docs/architecture.md).

The earlier transient quiz design is superseded for browser sessions. Retain the stateless API path when no session ID is supplied. Use an isolated database for automated quiz smoke tests. Separate historical experiment reports from current instructions and retire legacy scripts and generated indexes from the working tree.

## 26 · Evaluate learner wording and improve quiz evidence · 2026-12-30

Compare MiniLM, BM25 and reciprocal rank fusion with paired lecture-style and conversational queries. Keep live retrieval unchanged. MiniLM led overall Hit@4 but missed 12 of 27 paraphrases. Test changes on fresh learner questions before claiming improvement. See the [benchmark](docs/experiments.md#computer-networks).

Rank networking excerpts using multiple whole-word cues and the surrounding explanation. For other courses, prefer a single sentence or bullet with enough context and one answer occurrence. Drop identical prompts with competing answers, accepting fewer questions. Refresh older uploaded quizzes in memory without changing stored files or learning events.

## 27 · Keep direct MiniLM search after testing query expansion · 2026-12-30

Compare five strategies under the same four-chunk budget. Rewriting dropped paraphrase hits from 15 to 10. Interleaving preserved 15 but lost three direct hits. An unconstrained reranking pilot returned prose, so restrict selection to integers 1–8. Reranking gained one fresh hit and lost one paraphrase hit, with lower MRR@4 on all splits. Keep both LLM calls offline. Save terms, candidate pages, selections and timings for [replay](docs/experiments.md#query-rewriting-and-reranking).

Eleven paraphrases lacked any labeled page in the initial eight candidates. Audit relevance labels and broaden candidate retrieval before further ranking experiments. No personal quiz events were used.

## 28 · Freeze the single-learner scope

Keep local tutoring, deterministic quiz scoring and direct MiniLM retrieval. Leave rewriting and reranking in offline evaluation. No student outcome study established learning gains.

## 29 · Make first use independent of the benchmark

Ship a short original networking lesson for folder upload. Keep the initial library empty so the sample never enters a learner's index without their choice. Separate Docker setup, developer instructions and benchmark reproduction. The original course PDFs remain outside Git.
