from __future__ import annotations

import logging
from typing import Any

from .models import ProcessingEvent


class PipelineLogger:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._events: list[ProcessingEvent] = []
        self._logger = logger or logging.getLogger("docpipe")

    @property
    def events(self) -> list[ProcessingEvent]:
        return list(self._events)

    def info(self, stage: str, message: str, **context: Any) -> None:
        self._record("info", stage, message, context)

    def warning(self, stage: str, message: str, **context: Any) -> None:
        self._record("warning", stage, message, context)

    def error(self, stage: str, message: str, **context: Any) -> None:
        self._record("error", stage, message, context)

    def _record(self, level: str, stage: str, message: str, context: dict[str, Any]) -> None:
        event = ProcessingEvent(stage=stage, level=level, message=message, context=context)
        self._events.append(event)
        log_fn = getattr(self._logger, level if level != "warning" else "warning")
        log_fn("%s | %s | %s", stage, message, context)
