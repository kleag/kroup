"""Pausing on a beat, count-in and metronome, at normal speed and through the stretcher."""

import numpy as np
import pytest

from kroup.audio.beats import Beats
from kroup.audio.mixer import FADE_FRAMES, SILENT_BAR, Mixer
from kroup.audio.pulse import NO_PULSE, Pulse, click_sounds

RATE = 44100
PERIOD = 5000
BLOCKS = [1000, 37, 512, 2048, 1, 300]
SPEEDS = [1, 0.25, 0.5, 0.77, 1.25]


def pulse(start=2000, count=40, bar=4, first=0):
    return Pulse.of(Beats(start + PERIOD * np.arange(count), np.arange(first, count, bar)))


def noise(frames):
    return np.random.default_rng(1).uniform(-0.5, 0.5, (frames, 2)).astype(np.float32)


def tone(frames):
    wave = 0.5 * np.sin(2 * np.pi * 441 * np.arange(frames) / RATE)
    return np.repeat(wave[:, None], 2, axis=1).astype(np.float32)


def make(song, *commands, speed=1.0, beats=None):
    mixer = Mixer()
    mixer.post_tracks([song], rate=RATE)
    mixer.post("speed", speed)
    mixer.post("beats", pulse() if beats is None else beats)
    for command in commands:
        mixer.post(*command)
    return mixer


def render(mixer, *sizes):
    blocks = []
    for size in sizes:
        blocks.append(np.empty((size, 2), dtype=np.float32))
        mixer.render(blocks[-1])
    return np.concatenate(blocks)


def silence(frames=200000):
    return np.zeros((frames, 2), np.float32)


def onsets(out):
    """Where the clicks start, and whether they are those of a bar."""
    beat, first = click_sounds(RATE)
    heard = np.flatnonzero(out[:, 0])
    starts = heard[np.diff(heard, prepend=-PERIOD) > 300] - 1  # the first sample is 0
    return [(int(start), np.array_equal(out[start:start + 500], first[:500])) for start in starts]


# The metronome

def test_clicks_are_exact():
    out = render(make(silence(), ("metronome", (True, 1.0)), ("play",)), *BLOCKS * 12)
    expected = [(2000 + PERIOD * beat, beat % 4 == 0) for beat in range(9)]
    assert onsets(out) == expected
    np.testing.assert_array_equal(out[2000:2500], click_sounds(RATE)[1][:500])


def test_blocks_do_not_change_the_clicks():
    outs = [render(make(noise(100000), ("metronome", (True, 0.5)), ("play",)), *sizes)
            for sizes in ([40000], [10] * 4000, [1000] * 40)]
    np.testing.assert_allclose(outs[0], outs[1], atol=1e-6)
    np.testing.assert_allclose(outs[0], outs[2], atol=1e-6)


@pytest.mark.parametrize("speed", SPEEDS)
def test_clicks_follow_the_speed(speed):
    mixer = make(silence(), ("metronome", (True, 1.0)), ("play",), speed=speed)
    starts = [start for start, _ in onsets(render(mixer, *[1000] * 100))]
    count = len(starts)
    assert count == np.ceil((100000 * speed - 2000) / PERIOD)
    np.testing.assert_allclose(starts, (2000 + PERIOD * np.arange(count)) / speed, atol=2)


@pytest.mark.parametrize("speed", [0.5, 1.25])
def test_clicks_come_with_the_sound(speed):
    song = silence()
    song[2000 + PERIOD * np.arange(39)] = 0.9
    alone = render(make(song, ("play",), speed=speed), *[1000] * 100)
    clicks = render(make(silence(), ("metronome", (True, 1.0)), ("play",), speed=speed),
                    *[1000] * 100)
    for start, _ in onsets(clicks)[1:-1]:
        near = alone[start - 1500:start + 1500, 0] ** 2
        centre = (near * np.arange(-1500, 1500)).sum() / near.sum()
        assert abs(centre) < 300  # 7 ms


def test_clicks_are_neither_lost_nor_repeated_when_the_speed_changes():
    mixer = make(silence(), ("metronome", (True, 1.0)), ("play",))
    out = []
    for speed in [0.5, 0.51, 1, 0.8, 1.25, 1, 0.3, 1] * 6:
        mixer.post("speed", speed)
        out.append(render(mixer, *[333] * 9))
    assert len(onsets(np.concatenate(out))) == np.ceil((mixer.position - 2000) / PERIOD)


def test_the_beat_just_before_a_loop_is_not_heard():
    mixer = make(silence(), ("metronome", (True, 1.0)), ("loop", (22100, 42000)), ("play",))
    beats = [4900, 9900, 14900]
    assert [start for start, _ in onsets(render(mixer, *[1000] * 39))] == (
        beats + [19900 + beat for beat in beats])


@pytest.mark.parametrize("speed", SPEEDS)
def test_clicks_in_a_loop(speed):
    """The beat of the start is heard once per turn, and nothing adds up."""
    mixer = make(silence(), ("metronome", (True, 1.0)), ("loop", (22000, 42000)), ("play",),
                 speed=speed)
    found = onsets(render(mixer, *[1000] * round(218 / speed)))
    np.testing.assert_allclose([start for start, _ in found],
                               PERIOD * np.arange(44) / speed, atol=2)
    assert [first for _, first in found] == [beat % 4 == 0 for beat in range(44)]


def test_a_click_does_not_turn_the_song_down():
    loud = np.full((50000, 2), 0.99, np.float32)
    mixer = make(loud, ("metronome", (True, 1.0)), ("play",))
    out = render(mixer, *[1000] * 20)
    assert not mixer.limited and out.max() <= 1
    np.testing.assert_array_equal(out[5000:6900], loud[5000:6900])


def test_the_metronome_does_not_disturb_the_song():
    song = noise(90000)
    mixer = make(song, ("play",), speed=0.5)
    alone = render(mixer, *[1000] * 40)
    mixer = make(song, ("play",), speed=0.5)
    out = [render(mixer, *[1000] * 10)]
    for command in [("metronome", (True, 0.0)), ("beats", pulse(100)), ("metronome", (False, 1.0))]:
        mixer.post(*command)
        out.append(render(mixer, *[1000] * 10))
    np.testing.assert_array_equal(np.concatenate(out), alone)


# Pausing on a beat

@pytest.mark.parametrize("unit, end", [("beat", 7000), ("bar", 22000)])
@pytest.mark.parametrize("speed", SPEEDS)
def test_pause_on_a_beat(unit, end, speed):
    mixer = make(tone(90000), ("play",), speed=speed)
    before = render(mixer, *[100] * round(30 / speed))
    mixer.post("halt", unit)
    out = np.concatenate([before, render(mixer, *[1000] * round(30 / speed))])
    assert not mixer.playing and mixer.position == end
    rest = 4000 if speed != 1 else 0  # the stretcher lets the sound die away
    assert np.abs(out[round(end / speed) + rest:]).max(initial=0) < 0.01
    assert np.abs(out[round(end / speed) - 1500:round(end / speed) - 500]).max() > 0.3
    assert np.abs(np.diff(out[1000:], axis=0)).max() < 0.06, "no click"


def test_playback_starts_again_on_the_beat():
    song = noise(90000)
    mixer = make(song, ("play",), ("halt", "beat"))
    out = render(mixer, 3000)
    np.testing.assert_array_equal(out[:2000 - FADE_FRAMES], song[:2000 - FADE_FRAMES])
    assert not out[2000:].any()
    mixer.post("play")
    out = render(mixer, 1000)
    np.testing.assert_array_equal(out[FADE_FRAMES:], song[2000 + FADE_FRAMES:3000])


def test_pausing_at_once_is_always_possible():
    mixer = make(noise(90000), ("play",))
    render(mixer, 2500)
    mixer.post("halt", "bar")
    render(mixer, 100)
    assert mixer.playing
    mixer.post("halt", "bar")
    render(mixer, 100)
    assert not mixer.playing and mixer.position == 2600
    mixer.post("play")
    render(mixer, 1000)
    assert mixer.playing and mixer.halt is None


@pytest.mark.parametrize("beats", [NO_PULSE, pulse(start=60000), pulse(count=3)])
def test_no_beat_to_wait_for(beats):
    mixer = make(noise(90000), ("seek", 30000), ("play",), beats=beats)
    render(mixer, 100)
    mixer.post("halt", "beat")
    render(mixer, 100)
    assert not mixer.playing and mixer.position == 30100


def test_pause_on_a_beat_in_a_loop():
    mixer = make(noise(90000), ("loop", (8000, 21000)), ("play",))
    render(mixer, 100)
    mixer.post("halt", "beat")
    render(mixer, 9000)
    assert not mixer.playing and mixer.position == 12000
    mixer.post("play")
    render(mixer, 100)
    mixer.post("halt", "bar")
    render(mixer, 13000)
    assert not mixer.playing and mixer.position == 8000, "the loop ends first"


def test_pausing_on_a_beat_keeps_the_part_to_play_once():
    mixer = make(noise(90000), ("once", (10000, 20000)))
    render(mixer, 100)
    mixer.post("halt", "beat")
    render(mixer, 5000)
    assert mixer.position == 12000
    mixer.post("play")
    render(mixer, 10000)
    assert not mixer.playing and mixer.position == 20000


# Going back when pausing

def test_go_back_at_once():
    song = tone(90000)
    mixer = make(song, ("seek", 30000), ("play",))
    before = render(mixer, 1000)
    mixer.post("pause", None, 10000)
    out = np.concatenate([before, render(mixer, 1000)])
    assert not mixer.playing and mixer.position == 10000
    assert np.abs(np.diff(out[500:], axis=0)).max() < 0.06, "no click"
    mixer.post("play")
    np.testing.assert_array_equal(render(mixer, 1000)[FADE_FRAMES:], song[10000 + FADE_FRAMES:11000])


@pytest.mark.parametrize("speed", SPEEDS)
def test_go_back_once_on_the_beat(speed):
    mixer = make(tone(90000), ("play",), speed=speed)
    render(mixer, 3000)
    mixer.post("halt", "bar", 500)
    render(mixer, 1000)
    assert mixer.playing and mixer.position > 2500 * min(speed, 1), "not yet"
    render(mixer, *[1000] * round(30 / speed))
    assert not mixer.playing and mixer.position == 500


def test_go_back_from_the_end_of_a_loop():
    mixer = make(noise(90000), ("loop", (8000, 21000)), ("play",))
    render(mixer, 100)
    mixer.post("halt", "bar", 9000)
    render(mixer, 14000)
    assert not mixer.playing and mixer.position == 9000


def test_go_back_when_asked_again_to_pause():
    mixer = make(noise(90000), ("play",))
    render(mixer, 2500)
    mixer.post("halt", "bar", 500)
    render(mixer, 100)
    mixer.post("halt", "bar", 700)
    render(mixer, 100)
    assert not mixer.playing and mixer.position == 500, "the first request holds"


@pytest.mark.parametrize("command", [("pause", None, 500), ("halt", "beat", 500)])
def test_go_back_during_a_count_in(command):
    mixer = make(noise(90000), ("count_in", (1, False)), ("seek", 22000), ("play",))
    render(mixer, 1000)
    assert mixer.counting
    mixer.post(*command)
    render(mixer, 100)
    assert not mixer.playing and mixer.position == 500


def test_moving_wins_over_going_back():
    mixer = make(noise(90000), ("play",), ("halt", "bar", 500))
    render(mixer, 100)
    mixer.post("seek", 40000)
    render(mixer, 100)
    assert not mixer.playing and mixer.position == 40000
    mixer.post("play")
    mixer.post("halt", "beat")
    render(mixer, 5000)
    assert mixer.position == 42000, "forgotten"


def test_going_back_gives_up_the_part_to_play_once():
    mixer = make(noise(90000), ("once", (10000, 20000)))
    render(mixer, 100)
    mixer.post("pause", None, 5000)
    render(mixer, 100)
    assert mixer.once is None and mixer.position == 5000


# The count-in

@pytest.mark.parametrize("speed", SPEEDS)
@pytest.mark.parametrize("start", [2000, 22000, 27000])
def test_count_in(start, speed):
    commands = ("count_in", (1, False)), ("seek", start), ("play",)
    sizes = [100] * round(250 / speed)
    mixer = make(silence(), *commands, speed=speed)
    clicks = onsets(render(mixer, *sizes))
    np.testing.assert_allclose([at for at, _ in clicks], PERIOD * np.arange(4) / speed, atol=2)
    beat = (start - 2000) // PERIOD
    assert [first for _, first in clicks] == [(beat + click) % 4 == 0 for click in range(4)]
    assert mixer.position == pytest.approx(start + 5000, abs=100) and not mixer.counting

    mixer = make(tone(200000), ("metronome", (False, 0.0)), *commands, speed=speed)
    out = np.abs(render(mixer, *sizes))
    end = round(4 * PERIOD / speed)
    smear = 5000 if speed < 0.5 else 2500  # of the stretcher
    assert out[:end - smear].max() < 0.05 and out[end + smear:].max() > 0.45


def test_the_first_sound_after_the_count_in_is_untouched():
    song = noise(90000)
    mixer = make(song, ("count_in", (1, False)), ("seek", 22000), ("play",))
    out = render(mixer, *BLOCKS * 10)
    np.testing.assert_array_equal(out[20000:], song[22000:22000 + len(out) - 20000])
    assert not out[19000:20000 - FADE_FRAMES].any()


def test_count_in_from_between_two_beats():
    mixer = make(silence(), ("count_in", (1, False)), ("metronome", (True, 1.0)),
                 ("seek", 24000), ("play",))
    out = render(mixer, 40000)
    starts = [start for start, _ in onsets(out)]
    assert starts == [PERIOD * click for click in range(8)], "in time with the song"
    assert mixer.position == 24000 + 40000 - (4 * PERIOD - 3000)


def test_count_in_where_there_is_no_beat():
    for start in (0, 1000, 195000):
        found = pulse(start=50000).count_in(start, 1)
        assert len(found.clicks) == 4 and 3 * PERIOD < found.length <= 4 * PERIOD
        assert all((50000 - at) % PERIOD == 0 for at, _ in found.clicks)


@pytest.mark.parametrize("bars", [1, 2])
def test_silent_count_in_without_beats(bars):
    song = noise(90000)
    mixer = make(song, ("count_in", (bars, True)), ("seek", 22000), ("play",), beats=NO_PULSE)
    silent = bars * SILENT_BAR * RATE
    out = render(mixer, silent, 1000)
    assert not out[:silent - FADE_FRAMES].any()
    np.testing.assert_array_equal(out[silent:], song[22000:23000])


def test_silent_count_in_lasts_as_long_at_any_speed():
    mixer = make(noise(90000), ("count_in", (1, False)), ("seek", 22000), ("play",),
                 beats=NO_PULSE, speed=0.5)
    render(mixer, *[1000] * (SILENT_BAR * RATE // 1000 - 1))
    assert mixer.counting
    render(mixer, 2000)
    assert not mixer.counting and mixer.position == pytest.approx(22000, abs=1000)


def test_pause_during_a_silent_count_in():
    mixer = make(noise(90000), ("count_in", (1, False)), ("seek", 22000), ("play",), beats=NO_PULSE)
    render(mixer, 1000)
    mixer.post("beats", pulse())  # found meanwhile
    render(mixer, 1000)
    assert mixer.counting
    mixer.post("pause")
    render(mixer, 1000)
    assert mixer.position == 22000 and not mixer.playing


@pytest.mark.parametrize("speed", SPEEDS)
def test_count_in_before_each_turn(speed):
    song = silence()
    song[32000 + 1000] = 0.9  # after a beat, to tell it from the clicks
    mixer = make(song, ("count_in", (1, True)), ("loop", (22000, 42000)), ("play",), speed=speed)
    turn = 8 * PERIOD
    out = render(mixer, *[1000] * round(12 * turn / speed / 1000))
    for index in range(12):
        starts = np.rint((index * turn + PERIOD * np.arange(4)) / speed).astype(int)
        for start in starts:
            assert not out[start - 50:start - 2].any() or start == 0
            assert np.abs(out[start:start + 100]).max() > 0.3, (index, start)
        middle = round((index * turn + 4 * PERIOD + 11000) / speed)
        near = out[middle - 3000:middle + 3000, 0] ** 2
        centre = (near * np.arange(-3000, 3000)).sum() / near.sum()
        assert abs(centre) < 300
    assert mixer.wrapped == (2000, 42000)


def test_every_turn_with_a_count_in_is_exact():
    song = noise(90000)
    mixer = make(song, ("count_in", (1, True)), ("metronome", (False, 0.0)),
                 ("loop", (22000, 42000)), ("play",))
    out = render(mixer, *BLOCKS * 40)
    turns = out[:len(out) // 40000 * 40000].reshape(-1, 40000, 2)
    assert len(turns) == 3
    for turn in turns:
        np.testing.assert_array_equal(turn[20000:40000 - FADE_FRAMES],
                                      song[22000:42000 - FADE_FRAMES])
        assert not turn[:20000 - FADE_FRAMES].any()


@pytest.mark.parametrize("speed", [1, 0.5])
def test_commands_during_the_count_in(speed):
    mixer = make(tone(190000), ("count_in", (1, False)), ("seek", 22000), ("play",), speed=speed)
    render(mixer, 1000)
    assert mixer.counting
    mixer.post("pause")
    assert not render(mixer, 1000, 1000)[1800:].any()
    assert mixer.position == 22000, "nothing was played"
    mixer.post("play")
    render(mixer, 1000)
    mixer.post("halt", "bar")
    render(mixer, 1000)
    assert not mixer.playing and mixer.position == 22000, "nothing to finish"
    mixer.post("play")
    render(mixer, 1000)
    mixer.post("seek", 42000)
    render(mixer, 1000)
    assert mixer.counting and mixer.count.at == 42000, "counts again"
    mixer.post("speed", 0.8)
    render(mixer, 1000)
    assert mixer.counting and 22000 < mixer.position < 25000
    mixer.post("loop", (62000, 82000))
    render(mixer, 1000)
    assert mixer.counting and mixer.count.at == 62000
    mixer.post("stop")
    render(mixer, 1000)
    assert mixer.position == 0 and not mixer.playing


def test_seeking_while_playing_does_not_count():
    mixer = make(noise(90000), ("count_in", (1, False)), ("seek", 22000), ("play",))
    render(mixer, 21000)
    mixer.post("seek", 42000)
    render(mixer, 1000)
    assert mixer.position == 43000
