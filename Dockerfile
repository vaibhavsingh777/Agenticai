FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/home/tutor/cache
WORKDIR /app
COPY requirements-api.txt requirements.lock ./
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && useradd -m tutor
RUN pip install --no-cache-dir -r requirements-api.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.16.0 \
    && pip install --no-cache-dir -c requirements.lock langchain langchain-community langchain-ollama langchain-huggingface langgraph faiss-cpu pypdf sentence-transformers wikipedia
COPY agents/ agents/
COPY graph/ graph/
COPY retriever/ retriever/
COPY scripts/ scripts/
COPY service/ service/
RUN mkdir -p data/db data/uploads /home/tutor/cache && chown -R tutor:tutor data /home/tutor/cache
USER tutor
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["sh","-c","python -m scripts.index_data && exec python -m uvicorn service.api:app --host 0.0.0.0 --no-access-log"]
