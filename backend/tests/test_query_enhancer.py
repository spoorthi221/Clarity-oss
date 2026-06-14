from services.query_enhancer import QueryEnhancer


def test_normalize_removes_punctuation_and_extra_spaces():
    enhancer = QueryEnhancer()
    assert enhancer.normalize("  Tax, Return!!! 2025  ") == "tax return 2025"


def test_expand_includes_synonyms_and_typo_tolerance():
    enhancer = QueryEnhancer()
    expanded = enhancer.expand("tx")
    # typo tolerance should map tx close to "tax" key and include known synonyms
    assert "tax" in expanded
    assert "deduction" in expanded


def test_expand_phrase_synonyms_for_mutual_fund():
    enhancer = QueryEnhancer()
    expanded = enhancer.expand("my mutual fund statement")
    assert "sip" in expanded
    assert "folio" in expanded
