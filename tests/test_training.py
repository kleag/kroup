"""A loop that goes faster every few turns."""

import numpy as np
import pytest

from kroup.audio.mixer import FADE_FRAMES, Mixer, Training
from kroup.audio.pulse import NO_PULSE
from test_in_rhythm import PERIOD, RATE, noise, onsets, pulse, render, silence, tone

LOOP = (22000, 42000)  # a bar
LENGTH = LOOP[1] - LOOP[0]


def make(song, speeds, turns=1, stop=False, loop=LOOP, beats=None, count=(0, False), click=False):
    mixer = Mixer()
    mixer.post_tracks([song], rate=RATE)
    mixer.post("beats", pulse() if beats is None else beats)
    mixer.post("count_in", count)
    mixer.post("metronome", (click, 1.0))
    mixer.post("loop", loop)
    mixer.post("train", Training(1, tuple(speeds), turns, stop))
    mixer.post("play")
    return mixer


def biggest_step(out):
    return np.abs(np.diff(out, axis=0)).max()


def durations(speeds, turns, length=LENGTH):
    return [length / speed for speed in speeds for _ in range(turns)]


@pytest.mark.parametrize("turns", [1, 3])
@pytest.mark.parametrize("block", [64, 1000, 4096, 30000])
@pytest.mark.parametrize("speeds", [(0.5, 0.75, 1), (0.8, 0.9), (1, 1.1, 1.25), (1, 0.6, 1)])
def test_the_speed_changes_exactly_with_the_turn(speeds, block, turns):
    mixer = make(silence(), speeds, turns, click=True)
    expected = np.cumsum([0, *durations(speeds, turns)])
    out = render(mixer, *[block] * int(expected[-1] / block + 1))
    bars = [start for start, accent in onsets(out) if accent]
    np.testing.assert_allclose(bars[:len(expected)], expected[:len(bars)], atol=len(expected))
    assert len(bars) >= len(expected) - 1
    beats = np.diff([start for start, _ in onsets(out)])
    slowest = [PERIOD / speed for speed in speeds for _ in range(4 * turns)]
    np.testing.assert_allclose(beats[:len(slowest)], slowest[:len(beats)], atol=2)


def test_the_sound_comes_on_time_after_each_step():
    song = silence()
    song[LOOP[0] + 5000] = 0.9
    speeds = (0.5, 0.6, 0.8, 1, 1.25)
    out = render(make(song, speeds), *[1000] * 140)
    energy, start = out[:, 0] ** 2, 0
    for speed in speeds:
        middle = round(start + 5000 / speed)
        near = energy[middle - 3000:middle + 3000]
        centre = (near * np.arange(-3000, 3000)).sum() / near.sum()
        assert abs(centre) < 300, speed  # 7 ms
        start += LENGTH / speed


@pytest.mark.parametrize("offset", [0, 1, 5, 100, 255, 256, 999])
@pytest.mark.parametrize("speeds", [(0.9, 1, 0.9, 1), (0.5, 0.55, 0.6, 0.65)])
def test_steps_do_not_click(speeds, offset):
    """Wherever the turn ends in a block."""
    mixer = make(tone(60000), speeds, loop=(20011, 25044))
    out = render(mixer, 1000 + offset, *[1000] * 40)
    assert mixer.step == 3
    assert biggest_step(out[1000:]) < 2 * biggest_step(tone(1000))


def test_the_count_in_has_the_speed_of_its_turn():
    speeds = (0.5, 0.8, 1)
    mixer = make(silence(), speeds, count=(1, True))
    starts = [start for start, _ in onsets(render(mixer, *[1000] * 160))]
    # Only the count-ins click: 4 beats, then the loop
    expected = np.cumsum([0, *durations(speeds, 1, 2 * LENGTH)])
    for turn, speed in enumerate(speeds):
        np.testing.assert_allclose(starts[4 * turn:4 * turn + 4],
                                   expected[turn] + np.arange(4) * PERIOD / speed, atol=4)


def test_turns_left():
    mixer = make(silence(), (0.8, 1), 3)
    seen = []
    for _ in range(200):
        render(mixer, 1000)
        if not seen or seen[-1] != (mixer.step, mixer.turns_left):
            seen.append((mixer.step, mixer.turns_left))
    assert seen == [(0, 3), (0, 2), (0, 1), (1, 0)]
    assert mixer.playing and mixer.speed == 1, "goes on"


@pytest.mark.parametrize("speed", [0.8, 1])
def test_a_block_longer_than_several_turns(speed):
    mixer = make(noise(60000), (speed, 0.9, 1.1), 2, loop=(20000, 22205))
    render(mixer, 20000)
    assert mixer.step == 2 and mixer.speed == 1.1


@pytest.mark.parametrize("speeds, turns", [((0.8, 1), 1), ((0.8, 1), 2), ((0.8, 0.9), 2), ((1,), 1)])
def test_stops_after_the_last_turn(speeds, turns):
    mixer = make(tone(90000), speeds, turns, stop=True)
    end = round(sum(durations(speeds, turns)))
    out = render(mixer, *[1000] * (end // 1000 + 8))
    assert np.abs(out[end - 3000:end - 2000]).max() > 0.4
    assert not out[end + 5000:].any()
    assert biggest_step(out[300:]) < 2 * biggest_step(tone(1000))
    assert not mixer.playing and mixer.position == LOOP[0]
    assert mixer.step == len(speeds) and mixer.turns_left == 0


def test_seeking_in_the_last_turn_stays_in_the_loop():
    mixer = make(noise(90000), (1,), stop=True)
    render(mixer, 1000)
    mixer.post("seek", 80000)
    render(mixer, 1000)
    assert mixer.position == LOOP[0] + 1000


def test_seeking_to_the_end_in_the_last_turn_goes_back_to_the_start():
    mixer = make(noise(90000), (1,), stop=True)
    render(mixer, 1000)
    mixer.post("seek", LOOP[1])
    render(mixer, 1000)
    assert mixer.playing and mixer.position == LOOP[0] + 1000 and mixer.turns_left == 1


def test_the_last_turn_is_played_after_playing_once():
    mixer = make(noise(90000), (1,), stop=True)
    render(mixer, 1000)
    mixer.post("once", LOOP)
    render(mixer, *[1000] * 21)
    assert not mixer.playing and mixer.turns_left == 1
    mixer.post("play")
    render(mixer, 1000)
    assert mixer.playing and mixer.position == LOOP[0] + 1000 and mixer.turns_left == 1


@pytest.mark.parametrize("speeds, turns, stop", [((0.9, 1), 1, False), ((1,), 2, True)])
def test_a_step_at_the_start_of_the_song_is_not_louder(speeds, turns, stop):
    mixer = make(np.full((30000, 2), 0.9, np.float32), speeds, turns, stop, loop=(0, 10000))
    out = render(mixer, *[1000] * 15)
    assert mixer.limited == 0 and out.max() < 0.95


def test_pausing_goes_on_later_but_stopping_starts_again():
    mixer = make(noise(90000), (0.8, 1), 2)
    render(mixer, *[1000] * 30)
    assert mixer.turns_left == 1
    mixer.post("pause")
    render(mixer, 1000)
    mixer.post("play")
    render(mixer, 1000)
    assert mixer.turns_left == 1
    render(mixer, *[1000] * 30)
    assert mixer.step == 1
    mixer.post("stop")
    render(mixer, 1000)
    assert mixer.step == 0 and mixer.turns_left == 2 and mixer.speed == 0.8


def test_setting_the_speed_ends_the_training():
    mixer = make(noise(90000), (0.8, 1))
    mixer.post("speed", 0.6)
    render(mixer, *[1000] * 50)
    assert mixer.training is None and mixer.speed == 0.6


def test_playing_once_does_not_count():
    mixer = make(noise(90000), (0.8, 1), 2, beats=NO_PULSE)
    mixer.post("once", LOOP)
    render(mixer, *[1000] * 40)
    assert not mixer.playing and mixer.turns_left == 2


def test_gains_glide_across_a_step():
    mixer = make(np.full((90000, 2), 0.5, np.float32), (1, 1.0001), loop=(20000, 21000))
    render(mixer, 900)
    mixer.post("gains", [0.5])
    assert biggest_step(render(mixer, 1000, 1000)) < 0.01


def test_a_fade_lasts_as_long_in_small_blocks():
    outs = []
    for size in (1, 100, 1000):
        mixer = make(tone(90000), (1,))
        render(mixer, 1000)
        mixer.post("pause")
        outs.append(render(mixer, *[size] * (1000 // size)))
    np.testing.assert_array_equal(outs[0], outs[2])
    np.testing.assert_array_equal(outs[1], outs[2])
    assert outs[0][FADE_FRAMES // 2].any() and not outs[0][FADE_FRAMES:].any()
