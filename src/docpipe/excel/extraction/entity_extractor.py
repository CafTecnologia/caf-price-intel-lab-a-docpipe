from __future__ import annotations

import re
from typing import Any

from docpipe.core.config import EntityConfig
from docpipe.core.models import (
    DetectedRegion,
    ExtractedEntity,
    ResolutionMetadata,
    SourceTrace,
    StructuredRow,
    ValidationMessage,
)
from docpipe.core.usability import assess_entity_usability
from docpipe.core.utils import compact_text, is_empty, parse_number_like
from docpipe.normalization.rules import NormalizationEngine
from docpipe.validation.validators import ValidationEngine

ITEM_DECIMAL_RE = re.compile(r"^\d+\.\d+(?:\.\d+)*$")
STRICT_NUMERIC_RE = re.compile(r"^[\$\u20ac\u00a3]?\s*[-+]?\d[\d\s\.,]*$")
CELL_COORDINATE_RE = re.compile(r"^([A-Z]+)(\d+)$")


class EntityExtractor:
    def __init__(
        self,
        normalization_engine: NormalizationEngine | None = None,
        validation_engine: ValidationEngine | None = None,
    ) -> None:
        self._normalization_engine = normalization_engine or NormalizationEngine()
        self._validation_engine = validation_engine or ValidationEngine()

    def extract(
        self,
        sheet,
        region: DetectedRegion,
        entity_config: EntityConfig,
        start_index: int,
    ) -> tuple[list[ExtractedEntity], list[StructuredRow]]:
        bindings = {binding.field_name: binding for binding in region.columns}
        entities: list[ExtractedEntity] = []
        structured_rows: list[StructuredRow] = []
        last_entity: ExtractedEntity | None = None
        if region.usability.classification == "not_usable":
            return entities, structured_rows

        for row_number in range(region.header_row + 1, region.end_row + 1):
            row_cells = sheet.rows[row_number - 1]
            if any(cell.hidden for cell in row_cells) and all(cell.hidden or is_empty(cell.value) for cell in row_cells):
                continue

            raw_data: dict[str, Any] = {}
            columns: dict[str, str] = {}
            headers: dict[str, str] = {}
            cells: list[str] = []
            for field_name, field_config in entity_config.fields.items():
                binding = bindings.get(field_name)
                if binding is None:
                    raw_data[field_name] = None
                    continue
                cell = row_cells[binding.column_index - 1]
                if cell.hidden:
                    raw_data[field_name] = None
                    continue
                raw_data[field_name] = cell.value
                columns[field_name] = binding.column_letter
                headers[field_name] = binding.header_text
                cells.append(cell.coordinate)

            if all(is_empty(value) for value in raw_data.values()):
                continue
            if _should_skip_row(raw_data, entity_config):
                continue

            source_trace = SourceTrace(
                sheet_name=sheet.name,
                sheet_index=sheet.index,
                header_row=region.header_row,
                row=row_number,
                columns=columns,
                headers=headers,
                cells=list(cells),
                range=_build_row_range(cells),
            )
            row_role = _classify_row_role(raw_data)

            if row_role == "group_header":
                structured_rows.append(
                    StructuredRow(
                        row_index=row_number,
                        row_role="group_header",
                        source=source_trace,
                        raw_data=dict(raw_data),
                        notes=["Detected as structural title/group row"],
                    )
                )
                continue

            if _should_merge_as_continuation(raw_data, last_entity):
                _merge_continuation_into_last_entity(last_entity, raw_data, row_cells, bindings)
                structured_rows.append(
                    StructuredRow(
                        row_index=row_number,
                        row_role="continuation_row",
                        source=source_trace,
                        raw_data=dict(raw_data),
                        notes=["Merged into previous extracted item"],
                        linked_entity_index=last_entity.entity_index if last_entity else None,
                    )
                )
                continue

            extracted_data: dict[str, Any] = {}
            applied_rules: list[str] = []
            for field_name, field_config in entity_config.fields.items():
                extracted_value, field_rules = self._normalization_engine.normalize_field(
                    field_config=field_config,
                    raw_value=raw_data.get(field_name),
                )
                extracted_data[field_name] = extracted_value
                applied_rules.extend(f"{field_name}:{rule_name}" for rule_name in field_rules)

            validation = self._validation_engine.validate_entity(entity_config, extracted_data)
            usability = assess_entity_usability(entity_config, extracted_data)
            if usability.classification == "not_usable":
                continue
            if usability.classification == "usable_partial":
                validation.warnings.append(
                    ValidationMessage(
                        level="warning",
                        code="missing_economic_value",
                        message="Description found but no identifiable economic value was extracted",
                    )
                )

            range_text = _build_row_range(cells)
            confidence = _estimate_confidence(region, extracted_data, entity_config)
            resolution = ResolutionMetadata(
                mode="ai_assisted" if region.ai_provider else "deterministic",
                confidence=confidence,
                provider=region.ai_provider,
                notes=list(region.ai_notes) + list(region.warnings) + usability.reasons,
            )
            entities.append(
                ExtractedEntity(
                    entity_type=entity_config.entity_type,
                    entity_index=start_index + len(entities),
                    source=SourceTrace(
                        sheet_name=source_trace.sheet_name,
                        sheet_index=source_trace.sheet_index,
                        header_row=source_trace.header_row,
                        row=source_trace.row,
                        columns=dict(source_trace.columns),
                        headers=dict(source_trace.headers),
                        cells=list(source_trace.cells),
                        range=range_text,
                    ),
                    raw_data=raw_data,
                    applied_rules=applied_rules,
                    validation=validation,
                    resolution_metadata=resolution,
                    usability=usability,
                )
            )
            last_entity = entities[-1]
            structured_rows.append(
                StructuredRow(
                    row_index=row_number,
                    row_role="item_row",
                    source=SourceTrace(
                        sheet_name=last_entity.source.sheet_name,
                        sheet_index=last_entity.source.sheet_index,
                        header_row=last_entity.source.header_row,
                        row=last_entity.source.row,
                        columns=dict(last_entity.source.columns),
                        headers=dict(last_entity.source.headers),
                        cells=list(last_entity.source.cells),
                        range=last_entity.source.range,
                    ),
                    raw_data=dict(last_entity.raw_data),
                    linked_entity_index=last_entity.entity_index,
                )
            )

        return entities, structured_rows


def _should_skip_row(raw_data: dict[str, Any], entity_config: EntityConfig) -> bool:
    lowered_values = [compact_text(value).lower() for value in raw_data.values() if not is_empty(value)]
    if len(lowered_values) > 1 and len(set(lowered_values)) == 1:
        return True
    if _looks_like_repeated_header_row(lowered_values):
        return True
    if _looks_like_placeholder_item_row(raw_data):
        return True
    if _looks_like_instructional_form_row(raw_data):
        return True
    if _looks_like_instructional_note_row(raw_data):
        return True
    if _looks_like_reference_label_row(raw_data):
        return True
    if _looks_like_summary_value_row(raw_data):
        return True
    if _looks_like_administrative_footer_row(raw_data):
        return True
    numero_item = compact_text(raw_data.get("numero_item"))
    descripcion = compact_text(raw_data.get("descripcion"))
    cantidad = raw_data.get("cantidad")
    unidad = compact_text(raw_data.get("unidad"))
    economic_values = [
        raw_data.get("precio_unitario"),
        raw_data.get("valor_total"),
        raw_data.get("precio_referencia"),
    ]
    if numero_item and not descripcion and not unidad and all(is_empty(value) for value in [cantidad, *economic_values]):
        return True
    for token in entity_config.row_filters.skip_if_any_field_contains:
        lowered_token = token.lower()
        if any(lowered_token in value for value in lowered_values) and _looks_like_aggregate_total_row(
            raw_data,
            lowered_values,
        ):
            return True
    return False


def _looks_like_placeholder_item_row(raw_data: dict[str, Any]) -> bool:
    numero_item = compact_text(raw_data.get("numero_item"))
    descripcion = compact_text(raw_data.get("descripcion"))
    unidad = compact_text(raw_data.get("unidad"))
    if descripcion == "0":
        descripcion = ""
    if unidad == "0":
        unidad = ""
    economic_values = [
        raw_data.get("precio_unitario"),
        raw_data.get("valor_total"),
        raw_data.get("precio_referencia"),
    ]
    has_non_zero_economic_value = any(_numeric_value(value) not in (None, 0) for value in economic_values)
    if descripcion or unidad or has_non_zero_economic_value:
        return False
    quantity_value = _numeric_value(raw_data.get("cantidad"))
    if not numero_item and quantity_value is None:
        return False
    return True


def _looks_like_instructional_form_row(raw_data: dict[str, Any]) -> bool:
    repeated_candidates = [
        compact_text(raw_data.get(field_name)).lower()
        for field_name in ("numero_item", "descripcion", "cantidad", "unidad")
        if compact_text(raw_data.get(field_name))
    ]
    if not repeated_candidates:
        return False
    primary_label = max(set(repeated_candidates), key=repeated_candidates.count)
    repeated_count = sum(1 for value in repeated_candidates if value == primary_label)
    if repeated_count < 3 or len(primary_label) < 20:
        return False
    instruction_tokens = (
        "a todo costo",
        "indicaciones de diligenciamiento",
        "ingrese el valor unitario",
        "seleccione la tarifa",
        "lista desplegable",
        "el formato calcular",
        "se autocompletará",
        "se autocompletara",
        "verifique que la información",
        "verifique que la informacion",
        "formato oferta económica",
        "formato oferta economica",
        "declaración sobre la información",
        "declaracion sobre la informacion",
        "se debe verificar",
        "notas:",
        "nota:",
    )
    return any(token in primary_label for token in instruction_tokens)


def _looks_like_instructional_note_row(raw_data: dict[str, Any]) -> bool:
    numero_item = compact_text(raw_data.get("numero_item")).lower()
    descripcion = compact_text(raw_data.get("descripcion")).lower()
    label = " ".join((descripcion or numero_item).split())
    if not label:
        return False
    note_tokens = (
        "a todo costo",
        "se debe verificar",
        "notas:",
        "nota:",
    )
    if not any(token in label for token in note_tokens):
        return False
    if _looks_like_numeric_cell(numero_item):
        return False
    if any(
        _numeric_value(value) not in (None, 0)
        for value in (
            raw_data.get("precio_unitario"),
            raw_data.get("valor_total"),
            raw_data.get("precio_referencia"),
        )
    ):
        return False
    return True


def _looks_like_reference_label_row(raw_data: dict[str, Any]) -> bool:
    numero_item = compact_text(raw_data.get("numero_item")).lower()
    descripcion = compact_text(raw_data.get("descripcion")).lower().strip('"')
    unidad = compact_text(raw_data.get("unidad"))
    cantidad = raw_data.get("cantidad")
    economic_values = (
        raw_data.get("precio_unitario"),
        raw_data.get("valor_total"),
        raw_data.get("precio_referencia"),
    )
    if numero_item or unidad or _looks_like_numeric_cell(cantidad):
        return False
    if any(_looks_like_numeric_cell(value) for value in economic_values):
        return False
    return descripcion in {"referencia solicitada", "referencias solicitadas"}


def _looks_like_aggregate_total_row(raw_data: dict[str, Any], lowered_values: list[str]) -> bool:
    numero_item = compact_text(raw_data.get("numero_item"))
    cantidad = raw_data.get("cantidad")
    unidad = compact_text(raw_data.get("unidad"))
    descripcion = compact_text(raw_data.get("descripcion"))
    economic_values = [
        raw_data.get("precio_unitario"),
        raw_data.get("valor_total"),
        raw_data.get("precio_referencia"),
    ]
    has_numeric_quantity = _looks_like_numeric_cell(cantidad)
    has_economic_value = any(_looks_like_numeric_cell(value) for value in economic_values)
    has_numeric_item = _looks_like_numeric_cell(numero_item)
    if has_numeric_item or has_numeric_quantity:
        return False
    if has_economic_value and descripcion and len(descripcion) > 48 and not unidad:
        return False
    meaningful_values = [value for value in lowered_values if value]
    if len(meaningful_values) <= 2:
        return True
    if descripcion and len(descripcion) <= 48 and not unidad:
        return True
    return False


def _looks_like_repeated_header_row(lowered_values: list[str]) -> bool:
    if not lowered_values:
        return False
    header_tokens = (
        "item",
        "ítem",
        "rubro",
        "presupuestal",
        "descripcion",
        "descripción",
        "ficha tecnica",
        "ficha técnica",
        "cant",
        "cantidad",
        "necesidad",
        "cpa",
        "detallada",
        "medida",
        "valor unitario",
        "valor total",
        "sin iva",
        "con iva",
    )
    meaningful = [value for value in lowered_values if value]
    if not meaningful:
        return False
    if len(meaningful) <= 2 and any(value in {"detallada", "medida"} for value in meaningful):
        return True
    return all(any(token in value for token in header_tokens) for value in meaningful)


def _looks_like_summary_value_row(raw_data: dict[str, Any]) -> bool:
    numero_item = compact_text(raw_data.get("numero_item")).lower()
    descripcion = compact_text(raw_data.get("descripcion")).lower()
    label = " ".join((descripcion or numero_item).split())
    if label in {"total", "subtotal", "iva", "total promedio"}:
        return True
    summary_tokens = (
        "valor total",
        "valor del iva",
        "total con iva",
        "total sin iva",
        "gran total",
        "total promedio",
    )
    if not label or not any(token in label for token in summary_tokens):
        return False
    if _looks_like_numeric_cell(numero_item):
        return False
    return True


def _looks_like_administrative_footer_row(raw_data: dict[str, Any]) -> bool:
    numero_item = compact_text(raw_data.get("numero_item")).lower()
    descripcion = compact_text(raw_data.get("descripcion")).lower()
    if descripcion == "0":
        descripcion = ""
    footer_tokens = (
        "razon social",
        "razón social",
        "nit",
        "n.i.t",
        "dirección",
        "direccion",
        "ciudad",
        "departamento",
        "país",
        "pais",
        "representante legal",
        "cedula",
        "cédula",
        "telefono",
        "teléfono",
        "correo electronico",
        "correo electrónico",
        "email",
    )
    primary_label = descripcion or numero_item
    if not primary_label:
        return False
    if not any(token in primary_label for token in footer_tokens):
        return False
    if _looks_like_numeric_cell(numero_item):
        return False
    return True


def _build_row_range(cells: list[str]) -> str:
    if not cells:
        return ""
    ordered_cells = sorted(cells, key=_cell_coordinate_sort_key)
    if len(ordered_cells) == 1:
        return ordered_cells[0]
    return f"{ordered_cells[0]}:{ordered_cells[-1]}"


def _cell_coordinate_sort_key(cell: str) -> tuple[int, int]:
    match = CELL_COORDINATE_RE.match(cell)
    if not match:
        return (0, 0)
    letters, row_text = match.groups()
    column_index = 0
    for char in letters:
        column_index = (column_index * 26) + (ord(char) - 64)
    return (int(row_text), column_index)


def _estimate_confidence(region: DetectedRegion, normalized_data: dict[str, Any], entity_config: EntityConfig) -> float:
    required_fields = [field_name for field_name, field in entity_config.fields.items() if field.required]
    populated_required = sum(1 for field_name in required_fields if not is_empty(normalized_data.get(field_name)))
    completeness = populated_required / len(required_fields) if required_fields else 1.0
    usability = assess_entity_usability(entity_config, normalized_data)
    economic_bonus = 1.0 if usability.has_economic_value else 0.45
    return round((region.confidence * 0.45) + (completeness * 0.25) + (economic_bonus * 0.30), 4)


def _classify_row_role(raw_data: dict[str, Any]) -> str:
    descripcion = compact_text(raw_data.get("descripcion"))
    numero_item = compact_text(raw_data.get("numero_item"))
    unidad = compact_text(raw_data.get("unidad"))
    cantidad = raw_data.get("cantidad")
    economic_values = [
        raw_data.get("precio_unitario"),
        raw_data.get("valor_total"),
        raw_data.get("precio_referencia"),
    ]
    has_economic_value = any(_looks_like_numeric_cell(value) for value in economic_values)
    has_numeric_quantity = _looks_like_numeric_cell(cantidad)
    has_meaningful_unit = bool(unidad) and unidad.lower() != descripcion.lower()

    if descripcion and not has_economic_value and not has_numeric_quantity and not has_meaningful_unit:
        if _is_group_header_item(numero_item) and _looks_like_structural_group_title(descripcion):
            return "group_header"
    return "item_row"


def _is_group_header_item(numero_item: str) -> bool:
    if ITEM_DECIMAL_RE.match(numero_item):
        return False
    if numero_item.isdigit():
        return True
    numeric = parse_number_like(numero_item)
    return isinstance(numeric, int)


def _looks_like_structural_group_title(descripcion: str) -> bool:
    text = compact_text(descripcion)
    if not text:
        return False
    if len(text) > 120:
        return False
    if any(symbol in text for symbol in (".", ";", "•", ":", "(", ")", '"')):
        return False
    words = [word for word in text.split() if word]
    return len(words) <= 12


def _merge_continuation_into_last_entity(
    last_entity: ExtractedEntity | None,
    raw_data: dict[str, Any],
    row_cells: list[Any],
    bindings: dict[str, Any],
) -> None:
    if last_entity is None:
        return
    extra_description = compact_text(raw_data.get("descripcion"))
    if not extra_description:
        return
    current_description = compact_text(last_entity.raw_data.get("descripcion"))
    if not current_description:
        last_entity.raw_data["descripcion"] = extra_description
    elif extra_description.lower() not in current_description.lower():
        last_entity.raw_data["descripcion"] = f"{last_entity.raw_data['descripcion']}\n{extra_description}"

    for field_name, raw_value in raw_data.items():
        if field_name == "descripcion" or is_empty(raw_value):
            continue
        if is_empty(last_entity.raw_data.get(field_name)):
            last_entity.raw_data[field_name] = raw_value

    description_binding = bindings.get("descripcion")
    if description_binding is not None:
        description_cell = row_cells[description_binding.column_index - 1]
        if description_cell.coordinate not in last_entity.source.cells:
            last_entity.source.cells.append(description_cell.coordinate)
            last_entity.source.range = _build_row_range(last_entity.source.cells)
    for field_name, binding in bindings.items():
        if field_name == "descripcion" or is_empty(raw_data.get(field_name)):
            continue
        field_cell = row_cells[binding.column_index - 1]
        if field_cell.coordinate not in last_entity.source.cells:
            last_entity.source.cells.append(field_cell.coordinate)
            last_entity.source.range = _build_row_range(last_entity.source.cells)


def _should_merge_as_continuation(raw_data: dict[str, Any], last_entity: ExtractedEntity | None) -> bool:
    if last_entity is None:
        return False
    descripcion = compact_text(raw_data.get("descripcion"))
    if not descripcion:
        return False
    numero_item = compact_text(raw_data.get("numero_item"))
    previous_item = compact_text(last_entity.raw_data.get("numero_item"))
    if numero_item and numero_item != previous_item:
        return False

    raw_quantity = raw_data.get("cantidad")
    previous_quantity = last_entity.raw_data.get("cantidad")
    if _looks_like_numeric_cell(raw_quantity) and _looks_like_numeric_cell(previous_quantity):
        if parse_number_like(raw_quantity) != parse_number_like(previous_quantity):
            return False

    unidad = compact_text(raw_data.get("unidad"))
    previous_unit = compact_text(last_entity.raw_data.get("unidad"))
    if unidad and unidad.lower() != descripcion.lower() and unidad.lower() != previous_unit.lower():
        return False
    current_has_economic = any(
        _looks_like_numeric_cell(value)
        for value in (raw_data.get("precio_unitario"), raw_data.get("valor_total"), raw_data.get("precio_referencia"))
    )
    previous_has_economic = any(
        _looks_like_numeric_cell(value)
        for value in (
            last_entity.raw_data.get("precio_unitario"),
            last_entity.raw_data.get("valor_total"),
            last_entity.raw_data.get("precio_referencia"),
        )
    )
    current_has_quantity = _looks_like_numeric_cell(raw_data.get("cantidad"))
    previous_has_quantity = _looks_like_numeric_cell(last_entity.raw_data.get("cantidad"))
    if not numero_item and (current_has_economic and not previous_has_economic):
        return True
    if not numero_item and (current_has_quantity and not previous_has_quantity):
        return True
    if (
        not numero_item
        and previous_item
        and not current_has_economic
        and not current_has_quantity
        and not unidad
    ):
        return True
    if current_has_economic:
        return False
    return bool(numero_item and numero_item == previous_item)


def _looks_like_numeric_cell(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return True
    text = compact_text(value)
    if not text:
        return False
    if not STRICT_NUMERIC_RE.match(text):
        return False
    return parse_number_like(text) is not None


def _numeric_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    text = compact_text(value)
    if not text:
        return None
    return parse_number_like(text)
