from search import load_provisions, find_by_id, word_search


def test_loads_all_15_provisions():
    provisions = load_provisions()
    assert len(provisions) == 15


def test_every_provision_has_required_fields():
    for p in load_provisions():
        for field in ["id", "type", "provision_date", "text", "snapshot_date", "source_url"]:
            assert field in p, f"{p.get('id')} is missing {field}"


def test_ids_are_unique():
    ids = [p["id"] for p in load_provisions()]
    assert len(ids) == len(set(ids))


def test_find_by_exact_id():
    result = find_by_id(load_provisions(), "PRIN 2A.5.3R")
    assert result["id"] == "PRIN 2A.5.3R"


def test_find_by_id_ignores_case():
    result = find_by_id(load_provisions(), "prin 2a.5.3r")
    assert result["id"] == "PRIN 2A.5.3R"


def test_unknown_id_returns_nothing():
    assert find_by_id(load_provisions(), "PRIN 2A.5.99R") is None


def test_word_search_finds_clear_and_fair():
    results = word_search(load_provisions(), "clear fair")
    top_id = results[0][1]["id"]
    assert top_id == "PRIN 2A.5.3R"


def test_word_search_returns_nothing_for_nonsense():
    assert word_search(load_provisions(), "pizza") == []


def test_find_by_id_with_punctuation():
    result = find_by_id(load_provisions(), "Explain PRIN 2A.5.12G.")
    assert result["id"] == "PRIN 2A.5.12G"
