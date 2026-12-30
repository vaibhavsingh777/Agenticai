# Development

For normal use, follow the [Docker quickstart](../README.md). Commands below assume a POSIX shell in the repository root.

## Run without Docker

Install Python 3.11 and start Ollama on the host. Create an isolated environment and build a local index. An empty input directory is valid.

```sh
ollama pull llama3.2
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p data/raw_pdfs
python -m scripts.index_data
python -m uvicorn service.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Petal](http://127.0.0.1:8000/) and follow the [sample lesson](../README.md#2-try-a-lesson). Stop with Ctrl+C. After changing mounted PDFs, rerun indexing and restart the server. Only load FAISS indexes you built from trusted sources because loading uses pickle. Native uploads and SQLite history live in `data/uploads/`, separate from Docker volumes.

## Configuration

Compose reads an optional `.env` in the repository root. This example opts into structured feedback when checking answers.

```dotenv
TUTOR_MODEL=llama3.2
TUTOR_CRITIC=structured
```

The default critic is `original`. Pull any alternative model with Ollama before selecting it. Run `docker compose up -d` after changing settings and verify [readiness](http://127.0.0.1:8000/ready). For native runs, export these variables in your shell before starting Uvicorn.

## Tests and frontend

For a lightweight Python 3.11 environment, install the API dependencies only. These checks do not need Ollama, model downloads or private PDFs.

```sh
python3.11 -m venv .venv-test
source .venv-test/bin/activate
python -m pip install -r requirements-api.txt
python -m unittest discover -s tests
python -m scripts.check_structured
```

The frontend bundle is committed under `service/static/`. After editing `frontend/main.js` or `frontend/style.css`, rebuild with Node.js and npm.

```sh
npm --prefix frontend ci
npm --prefix frontend run build
docker compose up --build -d
```

See [CI](../.github/workflows/tests.yml) for the container import check and [experiments](experiments.md) for offline evaluation.
