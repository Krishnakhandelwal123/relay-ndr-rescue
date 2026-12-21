import json
import logging
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="-")
EVENTS = frozenset(
    {
        "request_complete",
        "request_failed",
        "database_unavailable",
        "worker_ready",
        "tms_call",
        "tms_cycle_failed",
        "worker_waiting",
    }
)


class SafeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = (
            record.msg
            if isinstance(record.msg, str) and record.msg in EVENTS
            else "runtime_event"
        )
        status = getattr(record, "status_code", None)
        return json.dumps(
            {
                "level": record.levelname,
                "event": event,
                "request_id": request_id.get(),
                "status": status if isinstance(status, int) else None,
            }
        )


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(SafeFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "sqlalchemy", "httpx"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
    logging.getLogger("uvicorn.access").disabled = True
