"""espeak backend test — skipped automatically when espeak-ng is absent."""
import shutil

import numpy as np
import pytest

from narrator.config import Config
from narrator.tts import get_backend

pytestmark = pytest.mark.skipif(
    not (shutil.which("espeak-ng") or shutil.which("espeak")),
    reason="espeak-ng binary not installed",
)


def test_espeak_produces_audible_distinct_audio():
    backend = get_backend("espeak", Config())
    narr = backend.synth("The harbour was quiet that morning.", "narrator")
    male = backend.synth("We sail at noon.", "m1")

    assert narr.dtype == np.float32 and narr.size > 0
    assert float(np.sqrt(np.mean(narr**2))) > 0.001   # genuinely non-silent
    # different voices/text yield different waveforms
    assert narr.shape != male.shape or not np.array_equal(narr, male)


def test_espeak_empty_text_is_silent():
    backend = get_backend("espeak", Config())
    assert backend.synth("   ", "narrator").size == 0
