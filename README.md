# Petal · Study from your own PDFs

Petal is a local tutor for one learner. Ask questions about lecture notes, open the pages behind an explanation, and take short quizzes. Petal remembers your answers and suggests what to review next.

**Try it with the included [three-page networking lesson](examples/Networking/Network-basics.pdf).** You don't need private course materials, an API key, Python or Node.js for the Docker setup.

## 1. Start Petal

Install [Git](https://git-scm.com/downloads), [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Compose, and [Ollama](https://ollama.com/download). Start Docker Desktop and Ollama on the same computer. The first run needs internet access to download the image dependencies, Llama 3.2 and MiniLM.

Run these commands in a terminal, including Windows PowerShell. If you downloaded the repository as a ZIP, open a terminal in the extracted folder and skip the first two lines.

```sh
git clone https://github.com/vaibhavsingh777/Agenticai.git
cd Agenticai
ollama pull llama3.2
docker compose up --build -d
docker compose logs -f tutor
```

Wait for **Application startup complete**. Press Ctrl+C to leave the log view. The container keeps running. An empty library and `Indexed 0 chunks` are expected on a fresh install.

- Open [readiness](http://127.0.0.1:8000/ready). Look for `"model":"llama3.2"`. If it reports an unavailable model, see [troubleshooting](#troubleshooting).
- Open [Petal](http://127.0.0.1:8000/). The web interface and API share port 8000.

Docker Desktop connects to Ollama through `host.docker.internal`. If you're using standalone Docker Engine on Linux, use the [native Python setup](docs/development.md#run-without-docker) to run both processes on the host.

## 2. Try a lesson

1. Click **Upload course folder**. In the cloned repository, select the **Networking** folder inside `examples`. Choose the folder itself, even though it contains just one PDF.
2. Select **Networking** and **Teach me**. Ask **“Why might two TCP writes produce just one read?”**
3. Expand **Retrieved pages** and check page 2. TCP delivers a stream of bytes, so the boundaries between writes can disappear. The retrieved pages let you check the explanation yourself.
4. Open **Diagnostic quiz** and answer a question. Open **Learning progress** to see your result and suggested review. Each submitted answer is saved immediately.

## 3. Use your own material

| Goal | What to do |
| --- | --- |
| Ask questions about one file | Choose **Upload PDF**. This enables chat only. |
| Study with quizzes and progress | Choose **Upload course folder**. Use one folder per course, with up to 100 unlocked text PDFs of up to 20 MiB each. |
| Index local files at startup | Put files under `data/raw_pdfs/My_Course/` in the repository and run `docker compose restart tutor`. Repeat after changing files. |

Use PDFs with selectable text. Scans need OCR first. Equations and diagrams can lose detail during extraction. A quiz needs at least two usable questions. Networking courses with enough matching concepts use authored questions. Other courses use extracted terms and fill-in-the-blank questions. Prerequisites and mastery scores are estimates.

## Stop and resume

Run `docker compose down` from the repository root to stop Petal. Start Ollama and run `docker compose up -d` to return. After pulling code changes, run `docker compose up --build -d`.

**Keep your data.** Uploaded PDFs, course graphs and quiz progress live in the Docker documents volume. Adding `-v` to the down command deletes those volumes. Chats stay in the browser. All browsers using the same server share a learner profile. Keep this unauthenticated application on loopback and upload only trusted files.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Docker cannot connect to its daemon | Start Docker Desktop and wait for `docker info` to succeed. |
| The page won't open | Run `docker compose ps` and `docker compose logs --tail 60 tutor`. Wait for downloads and indexing to finish. If port 8000 is in use, free it and rerun the startup command. |
| `/health` works but `/ready` returns 503 | Run `ollama list` on the host. Start Ollama if unavailable and run `ollama pull llama3.2` if the model is missing. Check that Docker Desktop can reach the host. |
| No quiz is available | Select the course rather than an individual lecture. Try the sample folder to distinguish an extraction issue from a setup problem. |
| Tutor busy (429) | Wait for the active request to finish. The local server handles one inference at a time. |

## Documentation

- [System design](docs/architecture.md) covers retrieval, LangGraph, quiz scoring and storage.
- [Development](docs/development.md) covers native setup, configuration, tests and frontend builds.
- [Evaluation](docs/experiments.md) compares retrieval strategies and explains which experiments require the original course files. The demo PDF is separate from the benchmark.
- [Engineering decisions](decisions.md) records trade-offs and historical changes.

With Petal running, open the [interactive API](http://127.0.0.1:8000/docs) or [metrics](http://127.0.0.1:8000/metrics).
