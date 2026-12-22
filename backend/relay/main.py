import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from relay.api.health import router
from relay.config import Settings, load_settings
from relay.persistence.db import Database
from relay.security.logging import configure_logging, request_id

log = logging.getLogger("relay")


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        db = Database(config)
        app.state.database = db
        try:
            yield
        finally:
            await db.close()

    app = FastAPI(
        title="Relay",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        debug=False,
    )
    from relay.api.desk import router as desk

    app.include_router(router)
    app.include_router(desk)
    app.state.config = config
    if config.enable_eval:
        from relay.api.evaluation import router as evaluator

        app.include_router(evaluator)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse({"error": "request_rejected"}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"error": "invalid_request"}, status_code=422)

    @app.middleware("http")
    async def correlate(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        token = request_id.set(uuid4().hex)
        try:
            try:
                response = await call_next(request)
            except Exception:
                log.error("request_failed")
                response = JSONResponse({"error": "internal_error"}, status_code=500)
            response.headers["X-Request-ID"] = request_id.get()
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            log.info("request_complete", extra={"status_code": response.status_code})
            return response
        finally:
            request_id.reset(token)

    return app
