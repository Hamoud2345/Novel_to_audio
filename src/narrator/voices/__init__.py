"""Voice casting: map narrator and characters to concrete TTS voices."""

from .gender import guess_gender
from .casting import Casting

__all__ = ["guess_gender", "Casting"]
