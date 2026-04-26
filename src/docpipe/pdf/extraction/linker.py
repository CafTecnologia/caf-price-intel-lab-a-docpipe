from __future__ import annotations

from collections import defaultdict

from docpipe.core.models import ExtractedEntity, StructuredRow
from docpipe.core.utils import compact_text, normalize_text


def update_pdf_source_metadata(
    *,
    entities: list[ExtractedEntity],
    structured_rows: list[StructuredRow],
    row_metadata: dict[int, dict[str, object]],
) -> None:
    for entity in entities:
        metadata = row_metadata.get(entity.source.row, {})
        entity.source.metadata.update(metadata)
    for row in structured_rows:
        metadata = row_metadata.get(row.source.row, {})
        row.source.metadata.update(metadata)


def merge_complementary_entities(entities: list[ExtractedEntity]) -> list[ExtractedEntity]:
    grouped: dict[str, list[ExtractedEntity]] = defaultdict(list)
    for entity in entities:
        key = _entity_merge_key(entity)
        grouped[key].append(entity)

    merged_entities: list[ExtractedEntity] = []
    for items in grouped.values():
        anchor = items[0]
        for candidate in items[1:]:
            _fill_missing_fields(anchor, candidate)
            anchor.validation.warnings.extend(candidate.validation.warnings)
        merged_entities.append(anchor)
    return merged_entities


def _entity_merge_key(entity: ExtractedEntity) -> str:
    item = compact_text(entity.raw_data.get("numero_item"))
    section = normalize_text(entity.source.metadata.get("section_title", ""))
    if item:
        return f"item::{section}::{item}"
    description = normalize_text(entity.raw_data.get("descripcion"))
    return f"desc::{section}::{description}"


def _fill_missing_fields(target: ExtractedEntity, source: ExtractedEntity) -> None:
    for field_name, value in source.raw_data.items():
        if field_name not in target.raw_data or target.raw_data.get(field_name) in {None, ""}:
            target.raw_data[field_name] = value
    if source.source.range and source.source.range not in target.source.range:
        target.source.range = f"{target.source.range} | {source.source.range}" if target.source.range else source.source.range
