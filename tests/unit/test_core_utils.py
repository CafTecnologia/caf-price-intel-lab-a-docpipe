from docpipe.core.utils import parse_number_like, safe_json_value


def test_parse_number_like_supports_thousands_with_only_dots():
    assert parse_number_like("$ 1.563.025") == 1563025
    assert parse_number_like("1.200.000") == 1200000
    assert parse_number_like("1.333.000") == 1333000


def test_safe_json_value_preserves_nested_structures():
    payload = {
        "signals": ["ambiguous_market_header"],
        "declared_totals": [{"page_number": 35, "amount": 48726108}],
        "nested": {"source_pages": [22, 23]},
    }

    value = safe_json_value(payload)

    assert value["signals"] == ["ambiguous_market_header"]
    assert value["declared_totals"][0]["amount"] == 48726108
    assert value["nested"]["source_pages"] == [22, 23]
