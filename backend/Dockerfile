FROM python:3.11.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    MODEL_DIR=/models TFHUB_CACHE_DIR=/models/tfhub HF_HOME=/models/huggingface \
    DATABASE_PATH=/data/sevili.db TF_CPP_MIN_LOG_LEVEL=2 \
    OMP_NUM_THREADS=2 TF_NUM_INTEROP_THREADS=2 TF_NUM_INTRAOP_THREADS=2
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements-inference.lock ./
RUN pip install --no-cache-dir -r requirements-inference.lock
COPY app ./app
COPY prepare_models.py ./
ARG WHISPER_MODEL=base
ENV WHISPER_MODEL=${WHISPER_MODEL}
# Credentials are never required. The public model downloads happen at build time.
RUN mkdir -p /models /data && python prepare_models.py \
    && useradd --uid 10001 --create-home sevili \
    && chown -R sevili:sevili /app /models /data
USER sevili
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=5 \
    CMD curl --fail http://127.0.0.1:8000/api/health || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--ws-max-size", "1048576"]
