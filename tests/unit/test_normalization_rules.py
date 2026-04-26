from docpipe.normalization.rules import NormalizationEngine


def test_normalization_engine_preserves_original_values_in_this_stage(sample_config):
    entity = sample_config.entities[0]
    engine = NormalizationEngine()

    cantidad, cantidad_rules = engine.normalize_field(entity.fields["cantidad"], " 1.250,50 ")
    unidad, unidad_rules = engine.normalize_field(entity.fields["unidad"], "un")
    descripcion, descripcion_rules = engine.normalize_field(entity.fields["descripcion"], " Disco   duro SSD 1TB ")

    assert cantidad == " 1.250,50 "
    assert unidad == "un"
    assert descripcion == " Disco   duro SSD 1TB "
    assert cantidad_rules == []
    assert unidad_rules == []
    assert descripcion_rules == []
