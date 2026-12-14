import logging
import re

SECRET_PATTERNS = [
    re.compile(r"(gsk_[A-Za-z0-9_-]{10,})"),
    re.compile(r"(sk-[A-Za-z0-9_-]{10,})"),
    re.compile(r"(tvly-[A-Za-z0-9_-]{10,})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9._-]+)"),
]


class SecretRedactingFilter(logging.Filter):
    """Scrubs known token/API key patterns from application logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for pattern in SECRET_PATTERNS:
            msg = pattern.sub("[REDACTED]", msg)
        record.msg = msg
        record.args = ()
        return True


def configure_logging() -> logging.Logger:
    """Configure structured NotePilot logger with secret redaction."""
    logger = logging.getLogger("notepilot")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger
