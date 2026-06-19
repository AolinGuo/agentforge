FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN addgroup --system agentforge \
    && adduser --system --ingroup agentforge agentforge

COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m pip install --upgrade pip \
    && python -m pip install .

RUN mkdir -p /app/data /app/logs \
    && chown -R agentforge:agentforge /app

USER agentforge

EXPOSE 8000

CMD ["uvicorn", "agentforge.api:app", "--host", "0.0.0.0", "--port", "8000"]

