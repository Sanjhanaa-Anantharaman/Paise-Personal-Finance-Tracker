import json
import logging
from datetime import UTC, datetime

logger = logging.getLogger("finance_tracker")
logger.setLevel(logging.INFO)


class _JsonFormatter(logging.Formatter):
    SAFE_FIELDS = (
        "event",
        "user_id",
        "account_id",
        "error_code",
        "exception_type",
        "method",
        "route",
        "rows_total",
        "rows_added",
        "rows_skipped",
    )

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=UTC,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        payload.update(
            (field, getattr(record, field))
            for field in self.SAFE_FIELDS
            if hasattr(record, field)
        )
        return json.dumps(payload)


def configure_logging() -> None:
    root_logger = logging.getLogger()
    if not root_logger.handlers and not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = True
