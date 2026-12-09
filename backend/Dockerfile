FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt \
    && groupadd --gid 10001 verity \
    && useradd --uid 10001 --gid verity --no-create-home verity \
    && mkdir -p /app/uploads /app/model-cache \
    && chown -R verity:verity /app/uploads /app/model-cache
ENV FASTEMBED_CACHE_PATH=/app/model-cache HF_HOME=/app/model-cache/huggingface
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini .
COPY evaluate.py .
COPY test_data/verity_knowledge_base.pdf ./test_data/verity_knowledge_base.pdf
USER verity
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
