import numpy as np

from narrator.config import Config
from narrator.structure import segment_text, attribute_speakers, Chapter
from narrator.voices import Casting, guess_gender
from narrator.tts.silent import SilentBackend
from narrator.audio.assemble import render_chapter, encode_mp3


def test_gender_guess():
    assert guess_gender("John") == "male"
    assert guess_gender("Mary") == "female"
    assert guess_gender("Mr. Smith") == "male"
    assert guess_gender("Mrs. Smith") == "female"
    assert guess_gender("Zxqurp") == "unknown"


def test_casting_is_deterministic_and_distinct():
    config = Config()
    text = (
        '"Hi," said John.\n\n"Hello," said Mary.\n\n'
        '"Indeed," said John.\n\n"Quite," said Mary.'
    )
    segs = attribute_speakers(segment_text(text))

    c1 = Casting(config).build(segs)
    c2 = Casting(config).build(segs)
    assert c1.table() == c2.table()  # deterministic

    john = c1._assigned["John"]
    mary = c1._assigned["Mary"]
    assert john != mary  # distinct characters get distinct voices
    # gender-matched pools
    assert john in config.male_voice_pool
    assert mary in config.female_voice_pool


def test_single_voice_mode_uses_narrator_everywhere():
    config = Config(multi_voice=False)
    segs = attribute_speakers(segment_text('"Hi," said John.'))
    casting = Casting(config).build(segs)
    for s in segs:
        assert casting.voice_for(s) == config.narrator_voice


def test_render_and_encode_mp3(tmp_path):
    config = Config()
    text = 'The hero spoke. "We ride at dawn," said John. The camp fell silent.'
    chapter = Chapter(index=1, title="Chapter 1", body=text)
    chapter.segments = attribute_speakers(segment_text(text))
    casting = Casting(config).build(chapter.segments)
    backend = SilentBackend(sample_rate=config.sample_rate)

    audio = render_chapter(chapter, backend, casting, config)
    assert isinstance(audio, np.ndarray)
    assert audio.dtype == np.float32
    # lead-in + content + tail => more than a couple seconds
    assert len(audio) > config.sample_rate * 2

    out = encode_mp3(tmp_path / "ch1.mp3", audio, backend.sample_rate)
    assert out.exists() and out.stat().st_size > 0
    assert out.read_bytes()[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xfa", b"ID")
