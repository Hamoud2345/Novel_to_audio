import json

from narrator import pipeline
from narrator.config import Config


SAMPLE_PAGES = [
    "MY NOVEL\n\nChapter 1\n\nThe rain fell hard. \"We must leave now,\" said "
    "John. Mary shook her head. \"Not yet,\" she whispered.\n\n1",
    "MY NOVEL\n\nThey waited in silence until dawn. The road was long and the "
    "morning cold.\n\n2",
    "MY NOVEL\n\nChapter 2\n\nA new day began. \"Where are we?\" asked Mary. "
    "John pointed north. \"Home,\" he said.\n\n3",
]


def test_full_pipeline_silent(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "extract_pages", lambda _: SAMPLE_PAGES)

    config = Config(
        input_pdf=tmp_path / "fake.pdf",
        out_dir=tmp_path / "out",
        backend="silent",
        min_chapter_chars=20,
    )
    manifest = pipeline.narrate(config, progress=lambda _msg: None)

    # Two chapters detected and rendered.
    assert len(manifest["chapters"]) == 2
    for ch in manifest["chapters"]:
        mp3 = (tmp_path / "out" / ch["file"])
        assert mp3.exists() and mp3.stat().st_size > 0
        assert ch["duration_sec"] > 0

    # Running header "MY NOVEL" was stripped (not turned into a chapter).
    titles = [c["title"] for c in manifest["chapters"]]
    assert titles == ["Chapter 1", "Chapter 2"]

    # Cast picked up the narrator plus both characters with distinct voices.
    cast = manifest["cast"]
    assert "Narrator" in cast and "John" in cast and "Mary" in cast
    assert cast["John"] != cast["Mary"]

    # Manifest + cast files written.
    assert (tmp_path / "out" / "manifest.json").exists()
    assert (tmp_path / "out" / "cast.txt").exists()
    reloaded = json.loads((tmp_path / "out" / "manifest.json").read_text())
    assert reloaded["backend"] == "silent"


def test_cast_preview(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "extract_pages", lambda _: SAMPLE_PAGES)
    config = Config(input_pdf=tmp_path / "fake.pdf", min_chapter_chars=20)
    info = pipeline.cast_preview(config)
    assert info["cast"]["John"] != info["cast"]["Mary"]
    assert "John" in info["samples"] and info["samples"]["John"]
