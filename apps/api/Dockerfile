FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace/apps/api

WORKDIR /workspace

COPY apps/api /workspace/apps/api
COPY packages/evals /workspace/packages/evals
COPY infra/migrations /workspace/infra/migrations

RUN python -m pip install --no-cache-dir --upgrade 'pip>=26.1.2' \
    && python -m pip install --no-cache-dir -e '/workspace/apps/api[dev]'

EXPOSE 8000

CMD ["uvicorn", "recallgraph_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
