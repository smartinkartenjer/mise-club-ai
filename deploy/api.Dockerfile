# One image per API version. Build from the version's api/ folder:
#   docker build -f deploy/api.Dockerfile --build-context ops=v2/ops --build-arg PKG=mise_v2 v2/api
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ARG PKG
ENV PKG=${PKG} \
    UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed \
    PATH=/app/.venv/bin:$PATH
WORKDIR /app

# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
RUN uv sync --frozen --no-dev

# v2 searches past chats with a small local embedding model; bake it in so the server never downloads it.
RUN mkdir -p /opt/fastembed && if [ "$PKG" = "mise_v2" ]; then \
      python -c "from mise_v2 import ai; ai.embed_query('warm up')"; fi

# The staff Evals page shows the nightly code review log (v2/ops/code-review-log.md, build context `ops`);
# the API reads it from /ops, next to where it lives in the repo.
COPY --from=ops code-review-log.md /ops/code-review-log.md

RUN useradd --create-home --uid 1000 app && chown -R app /app /opt/fastembed
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn ${PKG}.api:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
