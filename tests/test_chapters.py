from narrator.structure.chapters import split_chapters, _match_heading


def test_match_heading_variants():
    assert _match_heading("Chapter 1") == "Chapter 1"
    assert _match_heading("CHAPTER One") == "Chapter One"
    assert _match_heading("Chapter XIV") == "Chapter Xiv"
    assert _match_heading("PROLOGUE") == "Prologue"
    assert _match_heading("Chapter 3: A Beginning").startswith("Chapter 3:")
    assert _match_heading("He went to the chapter house") is None
    assert _match_heading("This is a long ordinary sentence that mentions part two") is None


def test_split_into_chapters():
    text = (
        "Chapter 1\n\n" + "The story begins here. " * 20 + "\n\n"
        "Chapter 2\n\n" + "And it continues onward. " * 20
    )
    chapters = split_chapters(text, min_chapter_chars=50)
    assert len(chapters) == 2
    assert chapters[0].title == "Chapter 1"
    assert chapters[1].title == "Chapter 2"
    assert "story begins" in chapters[0].body
    assert chapters[0].index == 1 and chapters[1].index == 2


def test_no_headings_returns_single_chapter():
    chapters = split_chapters("Just some prose with no headings at all.")
    assert len(chapters) == 1
    assert chapters[0].title == "Full Text"


def test_short_spurious_chapter_folded():
    text = "Chapter 1\n\n" + "Real content. " * 30 + "\n\nChapter 2\n\nx"
    chapters = split_chapters(text, min_chapter_chars=100)
    assert len(chapters) == 1  # the tiny Chapter 2 is folded in


def test_slug_is_filesystem_safe():
    chapters = split_chapters("Chapter 3: The End!\n\n" + "content " * 50, min_chapter_chars=10)
    slug = chapters[0].slug()
    assert "/" not in slug and "!" not in slug
    assert slug.startswith("01_")
