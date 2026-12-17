# Cited: API and UI image (workstream 5G). One image, two services in docker-compose.yml.
#
# Built in two stages so the final image has no compiler or pip cache:
#   1. "builder" installs the locked dependencies into a virtual environment and downloads the
#      two models, so the container never reaches Hugging Face at run time.
#   2. "runtime" copies only that environment, the models and the code, and runs as a non-root
#      user.
# The index (data/) is NOT in the image: it is built from papers that are not ours to
# redistribute, so it is mounted at run time (see docker-compose.yml). Secrets come only from
# environment variables at run time, never from the image.

FROM python:3.14-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf
# A C++ compiler for scikit-network, which has no prebuilt Linux wheel for Python 3.14 (gap S3).
# Only in this stage: the runtime image gets the compiled result, not the compiler.
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt .
# CPU-only PyTorch wheels: the models are small and the demo has no GPU.
RUN pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
# Bake the embedding model and the reranker into the image (no download at start-up).
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('BAAI/bge-small-en-v1.5'); CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

FROM python:3.14-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/venv/bin:$PATH \
    HF_HOME=/opt/hf HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    REQUEST_LOG_PATH=/app/logs/requests.jsonl
RUN useradd --create-home --uid 10001 cited
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/hf /opt/hf
WORKDIR /app
COPY app ./app
COPY frontend ./frontend
COPY prompts ./prompts
RUN mkdir -p /app/logs /app/data && chown -R cited:cited /app/logs /app/data /opt/hf
USER cited
EXPOSE 8000
# Liveness: the API answers /health. (Not readiness of the LLM provider: by design, gap S24.)
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"
# One worker: the rate limiter and the loaded models live in this one process.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
