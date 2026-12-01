# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-install-project --no-dev

ARG PREPARAR_TDI_RENDER=true
COPY dados/tdi/ ./dados/tdi/
RUN mkdir /app/tdi-release && \
    if [ "$PREPARAR_TDI_RENDER" = "true" ]; then \
        uv run --no-project --with-requirements dados/tdi/requirements.txt \
            python dados/tdi/carga_render.py preparar /app/tdi-release/dados.json.gz; \
    fi

COPY . .

RUN uv sync --frozen --no-dev

FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/main.py /app/main.py
COPY --from=builder /app/app /app/app
COPY --from=builder /app/dados/tdi /app/dados/tdi
COPY --from=builder /app/tdi-release /app/tdi-release

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-ec", "if [ \"$RENDER\" = true ]; then python dados/tdi/carga_render.py inicializar tdi-release/dados.json.gz; fi; exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
