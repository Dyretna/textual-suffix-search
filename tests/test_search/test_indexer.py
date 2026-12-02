from textual_suffix_search.search import SuffixIndex


def make_index() -> SuffixIndex:
    return SuffixIndex("bananen")


def test_finds_single_hit() -> None:
    assert make_index().search("nan") == [2]  # b-a-NAN-en


def test_finds_multiple_hits_in_text_order() -> None:
    assert make_index().search("an") == [1, 3]  # aNanen, anEn


def test_finds_all_single_char_hits() -> None:
    assert make_index().search("n") == [2, 4, 6]


def test_no_match_returns_empty() -> None:
    assert make_index().search("banana") == []


def test_empty_query_returns_empty() -> None:
    assert make_index().search("") == []


def test_whole_text_is_suffix_zero() -> None:
    assert make_index().search("bananen") == [0]
