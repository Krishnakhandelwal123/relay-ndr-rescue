FROM python:3.12-slim AS build
WORKDIR /app
RUN pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv UV_HTTP_RETRIES=6 UV_LINK_MODE=copy uv sync --frozen --no-dev --no-install-project

FROM python:3.12-slim
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONPATH=/app/backend PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /app/.venv .venv
COPY backend/ backend/
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","relay.main:create_app","--factory","--host","0.0.0.0","--port","8000","--no-access-log"]
