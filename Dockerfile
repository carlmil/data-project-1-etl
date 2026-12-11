FROM python:3.13-slim

LABEL org.opencontainers.image.title="etl-pipeline"
LABEL org.opencontainers.image.description="ETL pipeline: clean Palmer Penguins data and summarize body mass by species and island"
LABEL org.opencontainers.image.source="https://github.com/carlmil/data-project-1-etl"
LABEL org.opencontainers.image.licenses="MIT"

COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv

RUN useradd --create-home app

WORKDIR /app

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-install-project --no-cache

COPY src/ ./src/
COPY tests/ ./tests/
COPY data/ ./data/
COPY expected_output/ ./expected_output/

RUN mkdir -p /app/output && chown app:app /app/output

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1

USER app

ENTRYPOINT ["python", "-m", "etl_pipeline"]

CMD ["--input", "data/penguins.csv", "--output", "output"]
