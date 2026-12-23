"""Loops, at normal speed and through the stretcher."""

import numpy as np
import pytest

from kroup.audio.mixer import FADE_FRAMES, Mixer

RATE = 44100
BLOCKS = [1000, 37, 512, 2048, 1, 300]


def tone(frames, level=0.5, frequency=441.0):
    wave = level * np.sin(2 * np.pi * frequency * np.arange(frames) / RATE)
    return np.repeat(wave[:, None], 2, axis=1).astype(np.float32)


def noise(frames):
    return np.random.default_rng(1).uniform(-0.5, 0.5, (frames, 2)).astype(np.float32)


def make(*tracks, speed=1.0, loop=None):
    mixer = Mixer()
    mixer.post_tracks(tracks, rate=RATE)
    mixer.post("speed", speed)
    mixer.post("loop", loop)
    mixer.post("play")
    return mixer


def render(mixer, *sizes):
    blocks = []
    for size in sizes:
        blocks.append(np.empty((size, 2), dtype=np.float32))
        mixer.render(blocks[-1])
    return np.concatenate(blocks)


def biggest_step(out):
    return np.abs(np.diff(out, axis=0)).max()


STEP = biggest_step(tone(1000))


@pytest.mark.parametrize("start, length", [(0, 5000), (7000, 5000), (7000, 700), (45000, 5000)])
def test_every_turn_is_exact(start, length):
    song = noise(50000)
    out = render(make(song, loop=(start, start + length)), *BLOCKS * 10)
    turns = out[:len(out) // length * length].reshape(-1, length, 2)
    assert len(turns) > 5
    skip = FADE_FRAMES if start else 0  # playing from there fades in, once
    np.testing.assert_array_equal(turns[0, skip:], turns[1, skip:])
    for turn in turns[1:]:
        np.testing.assert_array_equal(turn, turns[1])
    np.testing.assert_array_equal(turns[1, :-FADE_FRAMES],
                                  song[start:start + length - FADE_FRAMES])


@pytest.mark.parametrize("length", [1, 100, FADE_FRAMES, 1234])
def test_blocks_longer_than_the_loop(length):
    song = noise(20000)
    loop = (9000, 9000 + length)
    whole = render(make(song, loop=loop), 9000)
    np.testing.assert_array_equal(whole[FADE_FRAMES:-length], whole[FADE_FRAMES + length:])
    pieces = render(make(song, loop=loop), 300, *[37, 100, 833] * 8)
    np.testing.assert_array_equal(pieces, whole[:len(pieces)])


@pytest.mark.parametrize("speed", [1, 0.25, 0.5, 0.8, 1.25])
@pytest.mark.parametrize("length", [1033, 5033])  # in the middle of a period
def test_wrapping_does_not_click(speed, length):
    out = render(make(tone(60000), speed=speed, loop=(20011, 20011 + length)), *BLOCKS * 20)
    assert biggest_step(out[1000:]) < 1.6 * STEP


@pytest.mark.parametrize("speed", [1, 0.25, 0.5, 0.77, 1.25])
def test_sounds_come_back_on_time(speed):
    length = 11025
    song = np.zeros((60000, 2), dtype=np.float32)
    song[24000] = 0.9
    mixer = make(song, speed=speed, loop=(20000, 20000 + length))
    out = render(mixer, *[1000] * round(12 * length / speed / 1000))
    energy = out[:, 0] ** 2
    for turn in range(11):
        middle = (4000 + turn * length) / speed
        first = round(middle - 3000)
        near = energy[first:first + 6000]
        centre = first + (near * np.arange(len(near))).sum() / near.sum()
        assert centre == pytest.approx(middle, abs=300), turn  # 7 ms, not adding up
    assert mixer.position == pytest.approx(20000 + len(out) * speed % length, abs=1)


@pytest.mark.parametrize("speed", [0.25, 0.5, 0.8, 1.25])
def test_slowed_loop_keeps_pitch_and_level(speed):
    # Whole periods: the loop is a perfect tone. Shorter than a window, and not.
    for length in (2000, 20000):
        mixer = make(tone(90000), speed=speed, loop=(30000, 30000 + length))
        out = render(mixer, *[1000] * 60)[10000:]
        spectrum = np.abs(np.fft.rfft(out[:44100, 0] * np.hanning(44100)))
        assert spectrum.argmax() == 441
        assert out.std() == pytest.approx(0.5 / np.sqrt(2), rel=0.02)
        assert biggest_step(out) < 1.15 * STEP


def test_speed_changes_keep_looping():
    mixer = make(tone(90000), loop=(30000, 38000))
    out = [render(mixer, 5000)]
    for speed in (0.5, 0.25, 0.51, 1.0, 1.25, 1.0, 0.8):
        mixer.post("speed", speed)
        for _ in range(30):
            out.append(render(mixer, 900))
            assert mixer.playing and 30000 <= mixer.position < 38000
    assert biggest_step(np.concatenate(out)[1000:]) < 2 * STEP


@pytest.mark.parametrize("speed", [1, 0.5])
def test_changes_while_looping_do_not_click(speed):
    mixer = make(tone(400000), speed=speed, loop=(100000, 104033))
    out = [render(mixer, 5000)]
    for command in [("loop", (100000, 108000)), ("loop", (90000, 91033)), ("gains", [0.2]),
                    ("gains", [1]), ("seek", 90500), ("loop", None), ("loop", (90000, 95000)),
                    ("once", (50000, 51033)), ("play",), ("pause",), ("play",), ("stop",)]:
        mixer.post(*command)
        out.append(render(mixer, 700, 4833))
    assert biggest_step(np.concatenate(out)[1000:]) < 2 * STEP


def test_loop_changed_in_its_last_frames_does_not_click():
    mixer = make(tone(90000), loop=(30000, 35033))
    out = [render(mixer, 4900)]
    mixer.post("loop", None)
    out.append(render(mixer, 1000))
    assert mixer.position == 35900, "goes on after the end"
    assert biggest_step(np.concatenate(out)[300:]) < 1.6 * STEP


def test_gains_glide_through_the_wrap():
    mixer = make(np.full((9000, 2), 0.5, np.float32), loop=(2000, 3000))
    render(mixer, 900)
    mixer.post("gains", [0])
    out = render(mixer, 1000)
    assert biggest_step(out) < 0.001 and (np.diff(out[:, 0]) <= 1e-6).all()


def test_only_the_loop_is_played():
    mixer = make(noise(9000), loop=(4000, 5000))
    render(mixer, 100)
    assert mixer.position == 4100, "starts with the loop"
    mixer.post("seek", 4500)
    render(mixer, 100)
    assert mixer.position == 4600
    mixer.post("seek", 8000)
    render(mixer, 100)
    assert mixer.position == 4100
    mixer.post("loop", (1000, 2000))
    render(mixer, 100)
    assert mixer.position == 1100
    mixer.post("pause")
    mixer.post("seek", 8000)
    render(mixer, 100)
    assert mixer.position == 8000, "the position is free during a pause"


def test_whole_song_loops():
    song = noise(5000)
    mixer = make(song, loop=(0, 5000))
    out = render(mixer, 12000)
    np.testing.assert_array_equal(out[5000:9000], song[:4000])
    assert mixer.playing and mixer.position == 2000


@pytest.mark.parametrize("loop", [None, (3000, 9000)])
def test_once_stops_at_the_end(loop):
    song = noise(20000)
    mixer = make(song, loop=loop)
    render(mixer, 1000)
    mixer.post("once", (4000, 6000))
    out = render(mixer, 1000, 1500)
    np.testing.assert_array_equal(out[FADE_FRAMES:2000 - FADE_FRAMES],
                                  song[4000 + FADE_FRAMES:6000 - FADE_FRAMES])
    assert not out[2000:].any()
    assert not mixer.playing and mixer.position == 6000
    mixer.post("play")
    render(mixer, 1000)
    assert mixer.position == 7000


def test_once_can_be_paused():
    mixer = make(noise(20000))
    mixer.post("once", (4000, 6000))
    render(mixer, 1000)
    mixer.post("pause")
    render(mixer, 1000)
    mixer.post("play")
    render(mixer, 3000)
    assert not mixer.playing and mixer.position == 6000


@pytest.mark.parametrize("speed", [0.5, 1.25])
def test_once_with_another_speed(speed):
    mixer = make(tone(90000), speed=speed, loop=(0, 80000))
    mixer.post("once", (40000, 60000))
    out = render(mixer, *[1000] * 50)
    end = round(20000 / speed)
    assert np.abs(out[end - 3000:end - 2000]).max() > 0.4
    assert not out[end + 5000:].any()
    assert biggest_step(out[300:]) < 1.6 * STEP
    assert not mixer.playing and mixer.position == 60000
