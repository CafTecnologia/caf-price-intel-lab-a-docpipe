from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class OdooProcessingRecord:
    model: str
    values: dict[str, Any]


@dataclass(frozen=True, slots=True)
class OdooAttachmentReference:
    attachment_model: str
    attachment_id: int | None = None
