import numpy as np
import pytest

from kroup.audio.peaks import FINEST, Peaks
from kroup.waveform import draw

RATE = 8000


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(0)
    return (rng.uniform(-1, 1, (100_003, 2)) * rng.uniform(0, 1, (100_003, 1))).astype("float32")


@pytest.mark.parametrize("bins", [1, 3, 4, 17, 64, 500])
@pytest.mark.parametrize("start", [0, 5, 2900])
def test_columns_match_the_samples(data, bins, start):
    step = bins * FINEST
    low, high = Peaks(data, RATE).columns(start * step / RATE, step / RATE, 200)
    # Coarser levels round the edges of a column down to one of their peaks.
    size = FINEST
    while size * 16 <= step:
        size *= 4
    edges = (start + np.arange(201)) * step // size * size
    parts = [data[a:b] for a, b in zip(edges, edges[1:]) if a < len(data)]
    np.testing.assert_array_equal(low, [part.min() for part in parts])
    np.testing.assert_array_equal(high, [part.max() for part in parts])


def test_nothing_is_lost_when_showing_everything(data):
    data = data.copy()
    data[-1, 1], data[50_000, 0] = 3, -4  # the last peaks are incomplete
    peaks = Peaks(data, RATE)
    assert peaks.loudest == 4
    for count in (1, 7, 840, 3000):
        low, high = peaks.columns(0, len(data) / RATE / count, count)
        assert (len(low), low.min(), high.max()) == (count, -4, 3)


def test_columns_finer_than_the_peaks(data):
    low, high = Peaks(data, RATE).columns(0, FINEST / 4 / RATE, 40)
    np.testing.assert_array_equal(low, np.repeat(
        [data[i * FINEST:][:FINEST].min() for i in range(10)], 4))
    assert len(high) == 40


@pytest.mark.parametrize("frames", [1, FINEST, FINEST + 1])
def test_very_short_tracks(frames):
    peaks = Peaks(np.full((frames, 2), 0.5, "float32"), RATE)
    low, high = peaks.columns(0, 1, 10)
    assert low.tolist() == high.tolist() == [0.5]
    assert len(peaks.columns(50, 1, 10)[0]) == 0


def test_drawing():
    data = np.zeros((RATE * 2, 2), "float32")
    data[RATE:, 0], data[RATE:, 1] = 0.1, -0.1
    pixels = draw(Peaks(data, RATE), 0, 4, 40, 21, 0xff0000ff) > 0
    assert pixels.sum(axis=0).tolist() == [1] * 10 + [21] * 10 + [0] * 20, \
        "a line when silent, full height at the loudest, nothing after the end"
    pixels = draw(Peaks(data * 0, RATE), 0, 2, 40, 21, 0xff0000ff) > 0
    assert pixels.sum(axis=0).tolist() == [1] * 40
