from app.llm.safety import (
    is_excerpt_from_text,
    safe_float,
    safe_int,
    validate_review_refs,
)


def test_validate_review_refs_filters_invalid():
    items = [{"review_id": "r1"}, {"review_id": "r99"}]
    out = validate_review_refs(items, {"r1"})
    assert len(out) == 1
    assert out[0]["review_id"] == "r1"


def test_validate_review_refs_cleans_list_field():
    items = [{"review_ids": ["r1", "r99", "r2"]}]
    out = validate_review_refs(items, {"r1", "r2"}, id_fields=("review_ids",))
    assert out[0]["review_ids"] == ["r1", "r2"]


def test_excerpt_from_text():
    assert is_excerpt_from_text("crashes every time", "the app crashes every time on launch")
    assert not is_excerpt_from_text("never said this", "the app crashes")


def test_excerpt_ignores_whitespace():
    assert is_excerpt_from_text("crash  es", "it crash es often")


def test_safe_int():
    assert safe_int("5") == 5
    assert safe_int("abc", 0) == 0


def test_safe_float():
    assert safe_float("0.7") == 0.7
    assert safe_float("x", 0.5) == 0.5
