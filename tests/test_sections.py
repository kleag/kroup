import numpy as np
import pytest

from kroup.audio.beat_detector import RATE
from kroup.audio.beats import FPS
from kroup.audio.sections import find_sections, listen

BAR = 2  # seconds


def song(*parts):
    """A spectrum and its bars, from (kind, bars) pairs: each kind has its own sound."""
    random = np.random.default_rng(1)
    kinds = {kind: random.uniform(0, 1, 32) for kind in sorted({kind for kind, _ in parts})}
    moments = [kinds[kind] for kind, bars in parts for _ in range(bars * BAR * FPS)]
    spectrum = np.array(moments) + random.uniform(0, 0.05, (len(moments), 32))
    return spectrum, np.arange(sum(bars for _, bars in parts)) * float(BAR)


def test_parts_start_where_the_sound_changes():
    assert find_sections(*song(("a", 4), ("b", 16), ("c", 8), ("b", 16), ("c", 8))) == [
        0, 4, 20, 28, 44]


def test_the_first_bar_may_come_late():
    spectrum, bars = song(("a", 8), ("b", 8), ("a", 8))
    late = np.concatenate([np.zeros((3 * FPS, 32)), spectrum])
    assert find_sections(late, bars + 3) == [0, 8, 16]


@pytest.mark.parametrize("bars", [0, 1, 2, 8])
def test_a_few_bars_are_not_divided(bars):
    spectrum, _ = song(("a", 4), ("b", 4))
    assert find_sections(spectrum, np.arange(bars) * float(BAR)) == []


def test_nothing_changes_in_silence():
    spectrum = listen(np.zeros(60 * RATE, np.float32))
    assert find_sections(spectrum, np.arange(30) * 2.0) == []


def test_volume_does_not_matter():
    time = np.arange(48 * RATE) / RATE
    middle = (time >= 16) & (time < 32)
    sound = np.sin(time * np.where(middle, 6000, 1500))
    bars = np.arange(24) * 2.0
    for volume in (0.5, 0.05):
        assert find_sections(listen((volume * sound).astype(np.float32)), bars) == [0, 8, 16]
