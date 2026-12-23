# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-install-project --no-dev

COPY . .

RUN uv sync --frozen --no-dev

FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/main.py /app/main.py
COPY --from=builder /app/app /app/app
COPY --from=builder /app/docs/gastos-educacao/municipios_regioes_ibge.csv /app/docs/gastos-educacao/resumo_elegibilidade_municipal.csv /app/docs/gastos-educacao/
COPY --from=builder /app/dados/gastos_educacao/consultas_estagios.py /app/dados/gastos_educacao/
COPY --from=builder /app/dados/gastos_educacao/sql/consulta_dad16.sql /app/dados/gastos_educacao/sql/filtros_dad16.sql /app/dados/gastos_educacao/sql/
COPY --from=builder /app/dados/tdi/carregar.py /app/dados/tdi/carga_render.py /app/dados/tdi/modelo.sql /app/dados/tdi/
COPY --from=builder /app/dados/tdi/carga-verificada.json.gz /app/tdi-release/dados.json.gz

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["sh", "-ec", "if [ \"$RENDER\" = true ]; then python dados/tdi/carga_render.py inicializar tdi-release/dados.json.gz; fi; exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
