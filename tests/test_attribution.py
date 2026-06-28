from narrator.structure.segment import segment_text
from narrator.structure.attribution import attribute_speakers


def _speakers(text):
    segs = attribute_speakers(segment_text(text))
    return [s.speaker for s in segs if s.is_dialogue]


def test_trailing_tag_attribution():
    assert _speakers('"Hello there," said John.') == ["John"]


def test_leading_tag_attribution():
    assert _speakers('Mary said, "Good morning."') == ["Mary"]


def test_pronoun_resolution_by_gender():
    text = (
        'John entered. "Where is she?" he asked.\n\n'
        'Mary looked up. "Right here," she replied.'
    )
    assert _speakers(text) == ["John", "Mary"]


def test_title_variants_unified_and_gendered():
    segs = attribute_speakers(segment_text(
        'Captain Reynolds walked the deck. "We sail now," said Reynolds.'
    ))
    dialogue = [s for s in segs if s.is_dialogue]
    assert dialogue[0].speaker == "Reynolds"          # title stripped
    assert dialogue[0].speaker_gender == "male"        # inferred from "Captain"


def test_sentence_initial_pronoun_not_a_character():
    # "She laughed" must not create a character named "She"; it resolves to Mary.
    segs = attribute_speakers(segment_text(
        'Mary smiled at him. "Hello?"\n\nShe laughed. "Anyone home?"'
    ))
    speakers = {s.speaker for s in segs if s.is_dialogue}
    assert "She" not in speakers            # pronoun never becomes a character
    assert "Mary" in speakers               # "She laughed" resolves to Mary


def test_turn_taking_alternation():
    text = (
        'John frowned. "We should go," said John.\n\n'
        'Mary nodded. "I agree," said Mary.\n\n'
        '"Then it is settled."\n\n'
        '"Indeed."'
    )
    speakers = _speakers(text)
    assert speakers[0] == "John"
    assert speakers[1] == "Mary"
    # untagged back-and-forth alternates between the two known speakers
    assert speakers[2] == "John"
    assert speakers[3] == "Mary"
