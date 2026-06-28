from narrator.extract.clean import (
    dehyphenate,
    clean_pages,
    _is_page_number,
    _find_running_lines,
)


def test_dehyphenate_joins_split_words():
    assert dehyphenate("informa-\ntion") == "information\n"
    # genuine line-internal text is preserved
    assert "well-being" in dehyphenate("well-being is\nimportant")


def test_is_page_number():
    assert _is_page_number("12")
    assert _is_page_number("Page 7")
    assert _is_page_number("- 33 -")
    assert _is_page_number("iv")
    assert not _is_page_number("Chapter 1")
    assert not _is_page_number("He said 12 times")


def test_running_header_detection_and_strip():
    pages = [f"THE GREAT NOVEL\n\nBody text of page {i}.\n\n{i}" for i in range(1, 9)]
    running = _find_running_lines(pages)
    assert any("great novel" in r for r in running)

    cleaned = clean_pages(pages)
    assert "THE GREAT NOVEL" not in cleaned
    assert "Body text of page 1." in cleaned


def test_clean_collapses_whitespace():
    out = clean_pages(["Line one.   Lots   of    space.\n\n\n\nNext."])
    assert "Lots of space." in out
    assert "\n\n\n" not in out
