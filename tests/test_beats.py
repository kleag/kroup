import numpy as np
import pytest

from kroup.audio.beat_detector import RATE, Cancelled, detect
from kroup.audio.beats import FPS, NO_BEATS, Activation, Beats, find_beats, follow_taps
from kroup.beat_grid import visible_lines


def activation(beats, firsts, length):
    """What the model says for beats at these moments."""
    logits = np.full((2, length), -8.0)
    for row, moments in zip(logits, (beats, firsts)):
        row[list(moments)] = 5
    return Activation(*logits)


def make(count, *firsts, period=100):
    return Beats(np.arange(count) * period, np.array(firsts, np.int64))


def lists(beats):
    return beats.positions.tolist(), beats.firsts.tolist()


def test_find_beats():
    found = find_beats(activation(range(10, 500, 25), range(60, 500, 100), 500), 8000)
    assert found.positions.tolist() == [moment * 160 for moment in range(10, 500, 25)]
    assert found.firsts.tolist() == [2, 6, 10, 14, 18] and found.bar == 4


def test_beats_are_placed_between_moments():
    logits = np.full(200, -8.0)
    for beat in range(20, 200, 40):
        logits[beat - 1:beat + 2] = 1, 4, 3  # later than the middle one
    found = find_beats(Activation(logits, logits), FPS * 100)
    assert found.positions.tolist() == [beat * 100 + 25 for beat in range(20, 200, 40)]


def test_missed_beats_are_added_but_pauses_stay_empty():
    beats = [*range(0, 200, 20), *range(260, 400, 20), *range(1000, 1200, 20)]
    found = find_beats(activation(beats, [0, 80, 160, 320], 1200), FPS)
    assert found.positions.tolist() == [*range(0, 400, 20), *range(1000, 1200, 20)]
    assert found.firsts.tolist() == [0, 4, 8, 12, 16], "and the bar that was missed"


@pytest.mark.parametrize("beats", [[], [5]])
def test_no_beats(beats):
    found = find_beats(activation(beats, beats, 50), FPS)
    assert len(found) == found.bar == 0
    for same in (found.doubled(), found.halved(), found.with_firsts_moved(1), found.shifted(5, 50)):
        assert len(same) == 0
    assert len(found.periods()) == 0


def test_tempo_follows_drift_but_not_pauses():
    intervals = np.r_[np.linspace(100, 120, 40), 900, np.full(10, 120)]
    periods = Beats(np.r_[0, np.cumsum(intervals)].astype(np.int64), np.zeros(0, np.int64)).periods()
    np.testing.assert_allclose(periods, np.r_[np.linspace(100, 120, 40), np.full(11, 120)], atol=2)


def test_double_then_halve():
    beats = make(9, 1, 5)
    doubled = beats.doubled()
    assert lists(doubled) == (list(range(0, 801, 50)), [2, 10]) and doubled.bar == 8
    assert lists(doubled.halved()) == lists(beats)


def test_halving_keeps_the_first_beats():
    assert lists(make(12, 1, 5, 9).halved()) == ([100, 300, 500, 700, 900, 1100], [0, 2, 4])
    waltz = make(12, 0, 3, 6, 9).halved()
    assert lists(waltz) == ([0, 200, 400, 600, 800, 1000], [0, 3])
    odd_bar = make(17, 0, 4, 9, 13).halved()
    assert set(np.array([0, 400, 900, 1300])) <= set(odd_bar.positions.tolist())
    assert odd_bar.positions[odd_bar.firsts].tolist() == [0, 400, 900, 1300]
    assert np.diff(odd_bar.positions).min() == 200


def test_move_the_first_beats():
    beats = make(10, 0, 4, 8)
    assert beats.with_firsts_moved(1).firsts.tolist() == [1, 5, 9]
    assert beats.with_firsts_moved(-1).firsts.tolist() == [3, 7]
    turned = beats
    for _ in range(4):
        turned = turned.with_firsts_moved(1)
    assert turned.firsts.tolist() == [0, 4, 8]
    assert make(14, 0, 4, 6, 10).with_firsts_moved(1).firsts.tolist() == [1, 5, 7, 11]


def test_shift():
    assert lists(make(5, 0, 4).shifted(20, 1000)) == ([20, 120, 220, 320, 420], [0, 4])
    assert lists(make(5, 0, 4).shifted(-20, 1000)) == ([80, 180, 280, 380], [3])
    assert lists(make(5, 0, 4).shifted(20, 400)) == ([20, 120, 220, 320], [0])
    assert lists(make(5, 0, 4).shifted(-900, 1000)) == ([], [])


def test_taps_choose_among_the_beats():
    """Six beats per bar were found, and two are tapped, not quite in time."""
    found = activation(range(5, 1500, 10), range(5, 1500, 60), 1500)
    beats = find_beats(found, FPS)
    followed = follow_taps([606, 634, 666, 694, 726], found, beats, FPS)
    assert followed.positions.tolist() == list(range(5, 1500, 30))
    assert followed.bar == 2 and followed.positions[followed.firsts].tolist() == list(range(5, 1500, 60))


def test_taps_follow_the_drift():
    moments = np.rint(np.cumsum(np.linspace(25, 30, 60))).astype(int)
    found = activation(moments, moments[::4], moments[-1] + 10)
    followed = follow_taps(moments[20:26], found, find_beats(found, FPS), FPS)
    np.testing.assert_allclose(followed.positions, moments, atol=1)


def test_taps_alone():
    nothing = activation([], [], 1000)
    followed = follow_taps([500, 525, 550, 575], nothing, NO_BEATS, FPS)
    assert {500, 525, 550, 575} <= set(followed.positions.tolist())
    assert set(np.diff(followed.positions)) == {25} and followed.positions[0] < 25
    assert 500 in followed.positions[followed.firsts] and followed.bar == 4


def test_lines():
    beats = make(41, *range(1, 41, 4))
    bars, others = visible_lines(beats, 0, 1000, 1000)
    assert bars == [(100, 1), (500, 2), (900, 3)]
    assert [x for x, _ in others] == [0, 200, 300, 400, 600, 700, 800, 1000]
    bars, others = visible_lines(beats, 450, 950, 1000)
    assert bars == [(100, 2), (900, 3)] and len(others) == 3
    bars, others = visible_lines(beats, 0, 4000, 200)  # 5 pixels per beat
    assert [number for _, number in bars] == [1, 0, 3, 0, 5, 0, 7, 0, 9, 0] and not others
    assert visible_lines(beats, 0, 4000, 50) == ([], [])
    assert visible_lines(NO_BEATS, 0, 1000, 1000) == ([], [])


def drums(bpm, seconds, beats_per_bar=4):
    """A kick on every beat, louder with a bass note on the first, and a hi-hat."""
    rng = np.random.default_rng(0)
    audio = np.zeros(int(seconds * RATE), np.float32)
    now = np.arange(RATE // 4) / RATE
    kick = np.sin(2 * np.pi * (50 * now + 4 * (1 - np.exp(-30 * now)))) * np.exp(-12 * now)
    snare = rng.normal(0, 0.4, len(now)) * np.exp(-20 * now)
    hat = rng.normal(0, 0.1, len(now)) * np.exp(-80 * now)
    bass = np.sin(2 * np.pi * 82 * now) * np.exp(-3 * now)
    times = np.arange(0.5, seconds - 1, 30 / bpm)
    for index, time in enumerate(times):
        beat, half = divmod(index, 2)
        place = beat % beats_per_bar
        sound = hat if half else hat + (snare if place % 2 else kick) + (bass if not place else 0)
        start = round(time * RATE)
        audio[start:start + len(now)] += 0.5 * sound
    return audio, times[::2]


@pytest.mark.parametrize("bpm", [97, 128])
def test_the_model_finds_beats_and_bars(bpm):
    audio, expected = drums(bpm, 40)  # longer than a chunk
    beats = find_beats(detect(audio), RATE)
    distances = np.array([(beats.positions / RATE - beat)[abs(beats.positions / RATE - beat).argmin()]
                          for beat in expected])
    assert np.mean(abs(distances) < 0.03) > 0.95
    # About half the time between two outputs of the model; 0.016 at 97 without DELAY
    assert abs(np.median(distances)) < 0.012, "no constant delay"
    played = (beats.positions >= 0.4 * RATE) & (beats.positions < (expected[-1] + 0.1) * RATE)
    assert np.count_nonzero(played) == len(expected)
    assert beats.bar == 4
    assert np.median(beats.periods()) / RATE == pytest.approx(60 / bpm, rel=0.005)


@pytest.mark.parametrize("length", [1, 400, RATE, 31 * RATE])
def test_the_model_finds_nothing_in_silence(length):
    result = detect(np.zeros(length, np.float32))
    assert len(result.beat) == len(result.first) >= length // 441 + 1
    assert len(find_beats(result, 48000)) == 0


def test_detection_can_be_cancelled():
    with pytest.raises(Cancelled):
        detect(np.zeros(RATE, np.float32), lambda: True)
