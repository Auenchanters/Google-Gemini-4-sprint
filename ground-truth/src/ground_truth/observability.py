"""Structured JSON logging aligned with Google Cloud Logging golden signals."""

import json
import logging
import sys
import time

_LOGGER = logging.getLogger("ground_truth")
if not _LOGGER.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _LOGGER.addHandler(_handler)
    _LOGGER.setLevel(logging.INFO)
    _LOGGER.propagate = False

_LEVEL_MAP = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def log_event(severity: str, event: str, **fields: object) -> dict[str, object]:
    """Emit a single-line structured JSON log record compatible with Cloud Logging."""
    sev = severity.upper()
    record: dict[str, object] = {
        "severity": sev,
        "event": event,
        "timestamp_ms": int(time.time() * 1000),
        **fields,
    }
    level = _LEVEL_MAP.get(sev, logging.INFO)
    _LOGGER.log(level, json.dumps(record, default=str, separators=(",", ":")))
    return record
