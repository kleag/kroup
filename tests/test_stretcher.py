"""Slowed and accelerated playback, through the mixer."""

import numpy as np
import pytest

from kroup.audio.mixer import Mixer

RATE = 44100
TONE = 441.0


def tone(frames, level=0.5, frequency=TONE):
    wave = level * np.sin(2 * np.pi * frequency * np.arange(frames) / RATE)
    return np.repeat(wave[:, None], 2, axis=1).astype(np.float32)


def clicks(at, frames=100000):
    song = np.zeros((frames, 2), dtype=np.float32)
    song[at] = 0.9
    return song


def make(*tracks, speed=0.5):
    mixer = Mixer()
    mixer.post_tracks(tracks, rate=RATE)
    mixer.post("speed", speed)
    mixer.post("play")
    return mixer


def render(mixer, *sizes):
    blocks = []
    for size in sizes:
        blocks.append(np.empty((size, 2), dtype=np.float32))
        mixer.render(blocks[-1])
    return np.concatenate(blocks)


def biggest_step(out):
    """Largest jump between frames, counting the silence before `out`."""
    out = np.concatenate([np.zeros((1, 2)), out])
    return np.abs(np.diff(out, axis=0)).max()


STEP = biggest_step(tone(1000))


@pytest.mark.parametrize("speed", [0.25, 0.5, 0.77, 0.99, 1.01, 1.25])
def test_tone_keeps_pitch_and_level(speed):
    out = render(make(tone(100000), speed=speed), *[1000] * 60)
    spectrum = np.abs(np.fft.rfft(out[10000:54100, 0] * np.hanning(44100)))
    assert spectrum.argmax() == TONE  # one bin per Hz
    assert out[10000:].std() == pytest.approx(0.5 / np.sqrt(2), rel=0.02)
    assert biggest_step(out) < 1.15 * STEP


def test_block_sizes_do_not_matter():
    song = tone(50000) + clicks([3000, 9000], 50000) / 2
    whole = render(make(song), 30000)  # fades last one block at most: start with 300
    np.testing.assert_array_equal(render(make(song), 300, *[37, 100, 2000, 833] * 10), whole)


@pytest.mark.parametrize("speed", [0.25, 0.5, 0.8, 1.25])
@pytest.mark.parametrize("start", [0, 20000])
def test_sounds_come_when_they_should(speed, start):
    mixer = make(clicks([start + 4000]), speed=speed)
    mixer.post("seek", start)
    out = render(mixer, *[500] * 40)
    energy = out[:, 0] ** 2
    centre = (energy * np.arange(len(out))).sum() / energy.sum()
    assert centre == pytest.approx(4000 / speed, abs=300)  # 7 ms
    assert mixer.position == pytest.approx(start + 20000 * speed, abs=1)


def test_position_follows_speed_changes():
    mixer = make(tone(200000))
    render(mixer, 10000)
    previous = 0.5
    for speed in (0.25, 0.9, 1.25, 1.0, 0.6):
        start = mixer.position
        mixer.post("speed", speed)
        render(mixer, *[1000] * 10)
        # What is already in the overlapping windows keeps the previous speed.
        late = 4096 * abs(speed - previous)
        assert mixer.position == pytest.approx(start + speed * 10000, abs=late + 1)
        previous = speed


def test_changes_do_not_click():
    mixer = make(tone(400000))
    out = [render(mixer, 5000)]
    for command in [("speed", 0.51), ("speed", 0.3), ("speed", 1.0), ("speed", 1.25),
                    ("speed", 1.0), ("speed", 0.99), ("speed", 0.5),
                    ("seek", 90000), ("seek", 30011), ("seek", 0), ("pause",), ("play",),
                    ("gains", [0.2]), ("gains", [1])]:
        mixer.post(*command)
        out.append(render(mixer, 700, 5000))
    mixer.post_tracks([tone(400000), tone(400000, 0.2, 1000)], rate=RATE)
    out.append(render(mixer, 5000))
    mixer.post("stop")
    out.append(render(mixer, 1000))
    assert biggest_step(np.concatenate(out)) < 2 * STEP
    assert not out[-1][300:].any()


def test_full_speed_is_untouched():
    song = tone(50000)
    mixer = make(song, speed=0.5)
    render(mixer, 5000)
    mixer.post("speed", 1.0)
    render(mixer, 1000)
    position = mixer.position
    np.testing.assert_array_equal(render(mixer, 1000), song[position:position + 1000])


def test_track_muted_during_pause_is_never_heard():
    mixer = make(tone(90000))
    render(mixer, 5000)
    mixer.post("pause")
    render(mixer, 1000)
    mixer.post("gains", [0])
    mixer.post("play")
    assert not render(mixer, 5000).any()


@pytest.mark.parametrize("speed", [0.5, 1.25])
def test_song_is_played_to_its_end_then_restarts(speed):
    song = clicks([200, 19900], 20000)
    mixer = make(song, speed=speed)
    out = render(mixer, *[1000] * 50)
    assert np.abs(out[round(19000 / speed):round(21000 / speed)]).max() > 0.1
    assert not mixer.playing and mixer.position == 20000
    assert not out[-1000:].any()
    mixer.post("play")
    assert render(mixer, 1000).any() and mixer.position == 1000 * speed


def test_silence_then_sound():
    song = np.concatenate([np.zeros((30000, 2), np.float32), tone(30000)])
    out = render(make(song), *[1000] * 100)
    assert np.isfinite(out).all() and not out[:50000].any()
    assert out[70000:100000].std() == pytest.approx(0.5 / np.sqrt(2), rel=0.03)
