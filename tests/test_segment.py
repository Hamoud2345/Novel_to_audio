from narrator.structure.segment import segment_text, split_sentences


def test_split_sentences_respects_abbreviations():
    s = split_sentences("Mr. Holmes went home. He slept well.")
    assert s == ["Mr. Holmes went home.", "He slept well."]


def test_segment_separates_dialogue_and_narration():
    text = 'Holmes turned. "The game is afoot," he said.'
    segs = segment_text(text)
    kinds = [s.kind for s in segs]
    assert "narration" in kinds and "dialogue" in kinds
    dialogue = [s for s in segs if s.is_dialogue][0]
    assert dialogue.text == "The game is afoot,"
    # quote marks are not spoken
    assert '"' not in dialogue.text


def test_curly_quotes_supported():
    text = "She smiled. “Hello there,” she whispered."
    segs = segment_text(text)
    dialogue = [s for s in segs if s.is_dialogue]
    assert dialogue and dialogue[0].text == "Hello there,"


def test_paragraph_end_marked():
    text = "First para sentence one. Sentence two.\n\nSecond paragraph here."
    segs = segment_text(text)
    ends = [i for i, s in enumerate(segs) if s.paragraph_end]
    assert len(ends) == 2  # one per paragraph
