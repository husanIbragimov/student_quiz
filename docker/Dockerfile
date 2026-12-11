FROM python:3.13-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /app
RUN useradd --uid 1000 --create-home app

# Dependencies are a separate layer: changing the code does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

# Local: dev tools included, the code is mounted by compose.
FROM base AS local
RUN uv sync --locked
COPY . .
USER app

# Production
FROM base AS production
COPY . .
RUN mkdir -p media private && chown app media private
USER app
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
