from dataclasses import replace

from docpipe.core.models import ExtractedEntity, ResolutionMetadata, SourceTrace
from docpipe.core.usability import assess_entity_usability
from docpipe.validation.validators import ValidationEngine


def test_validation_marks_required_and_numeric_errors(sample_config):
    entity_config = sample_config.entities[0]
    engine = ValidationEngine()

    outcome = engine.validate_entity(
        entity_config=entity_config,
        normalized_data={
            "descripcion": "",
            "cantidad": "abc",
            "unidad": "UND",
            "precio_unitario": 20,
        },
    )

    error_codes = {error.code for error in outcome.errors}
    assert "required_field_missing" in error_codes
    assert "invalid_numeric" in error_codes


def test_duplicate_annotation_adds_warning(sample_config):
    entity_config = sample_config.entities[0]
    engine = ValidationEngine()
    base_entity = ExtractedEntity(
        entity_type="item",
        entity_index=1,
        source=SourceTrace(
            sheet_name="Hoja1",
            sheet_index=0,
            header_row=4,
            row=5,
            columns={"descripcion": "A"},
            headers={"descripcion": "Descripción técnica"},
            cells=["A5"],
            range="A5",
        ),
        raw_data={"descripcion": "Mouse", "cantidad": "2", "unidad": "UND"},
        applied_rules=[],
        validation=engine.validate_entity(
            entity_config,
            {"descripcion": "MOUSE", "cantidad": 2, "unidad": "UND", "precio_unitario": 10},
        ),
        resolution_metadata=ResolutionMetadata(),
        usability=assess_entity_usability(
            entity_config,
            {"descripcion": "MOUSE", "cantidad": 2, "unidad": "UND", "precio_unitario": 10},
        ),
    )
    entities = [base_entity, replace(base_entity, entity_index=2)]

    engine.annotate_duplicates(entities, {"item": entity_config})

    assert any(warning.code == "possible_duplicate" for warning in entities[0].validation.warnings)
    assert any(warning.code == "possible_duplicate" for warning in entities[1].validation.warnings)
