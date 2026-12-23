import numpy as np
import pytest

from kroup.audio.mixer import FADE_FRAMES, Mixer


def constant(frames, level):
    return np.full((frames, 2), level, dtype=np.float32)


def ramp(frames):
    """Each sample tells its own position."""
    return np.repeat(np.arange(frames, dtype=np.float32)[:, None] / frames, 2, axis=1)


def make(*tracks, play=True):
    mixer = Mixer()
    mixer.post_tracks(tracks)
    if play:
        mixer.post("play")
    return mixer


def render(mixer, frames):
    out = np.full((frames, 2), 9, dtype=np.float32)
    mixer.render(out)
    return out


def test_silent_until_play():
    mixer = make(constant(1000, 0.5), play=False)
    assert not render(mixer, 100).any()
    assert mixer.position == 0


def test_sums_tracks():
    mixer = make(constant(1000, 0.25), constant(1000, 0.5))
    np.testing.assert_allclose(render(mixer, 100), 0.75)
    assert mixer.position == 100


def test_blocks_are_contiguous():
    song = ramp(5000)
    mixer = make(song)
    blocks = [render(mixer, n) for n in (100, 37, 512, 1000)]
    np.testing.assert_array_equal(np.concatenate(blocks), song[:1649])


def test_unequal_lengths():
    mixer = make(constant(50, 0.25), constant(200, 0.5))
    out = render(mixer, 100)
    np.testing.assert_allclose(out[:50], 0.75)
    np.testing.assert_allclose(out[50:], 0.5)
    assert mixer.length == 200


def test_end_of_song_stops_then_play_restarts():
    mixer = make(constant(150, 0.5))
    render(mixer, 100)
    out = render(mixer, 100)
    np.testing.assert_allclose(out[:50], 0.5)
    assert not out[50:].any()
    assert not mixer.playing and mixer.position == 150
    mixer.post("play")
    np.testing.assert_allclose(render(mixer, 100), 0.5)
    assert mixer.position == 100


@pytest.mark.parametrize("target, expected", [(3000, 3000), (-5, 0), (99999, 5000)])
def test_seek_is_exact_and_bounded(target, expected):
    mixer = make(ramp(5000), play=False)
    mixer.post("seek", target)
    render(mixer, 10)
    assert mixer.position == expected


def test_seek_while_playing():
    song = ramp(20000)
    mixer = make(song)
    render(mixer, 1000)
    mixer.post("seek", 10000)
    out = render(mixer, 1000)
    np.testing.assert_allclose(out[FADE_FRAMES:], song[10000 + FADE_FRAMES:11000])
    np.testing.assert_allclose(out[0], song[1000], atol=1e-6)
    assert np.abs(np.diff(out[:, 0])).max() < 0.01


def test_pause_fades_out_and_keeps_position():
    mixer = make(constant(5000, 0.5))
    render(mixer, 1000)
    mixer.post("pause")
    out = render(mixer, 1000)
    assert np.abs(np.diff(out[:, 0])).max() < 0.01
    assert not out[FADE_FRAMES:].any()
    assert mixer.position == 1000


def test_stop_rewinds():
    mixer = make(constant(5000, 0.5))
    render(mixer, 1000)
    mixer.post("stop")
    render(mixer, 1000)
    assert mixer.position == 0 and not mixer.playing


def test_adding_a_track_keeps_playing():
    mixer = make(constant(5000, 0.25))
    render(mixer, 1000)
    mixer.post_tracks([constant(5000, 0.25), constant(5000, 0.5)])
    out = render(mixer, 1000)
    np.testing.assert_allclose(out[FADE_FRAMES:], 0.75)
    assert mixer.position == 2000


def test_loud_sum_is_limited_then_recovers():
    loud = constant(100000, 0.8)
    loud[2000:] = 0.1
    mixer = make(loud, loud)
    first, second = render(mixer, 1000), render(mixer, 1000)
    assert first.max() <= 1 and second.max() <= 1
    assert mixer.limited == 2
    for _ in range(40):
        out = render(mixer, 1000)
    np.testing.assert_allclose(out, 0.2, rtol=1e-5)


def test_no_tracks():
    mixer = make()
    assert not render(mixer, 100).any()
    assert not mixer.playing


def test_gains_glide_without_moving():
    mixer = make(constant(9000, 0.25), constant(9000, 0.5))
    render(mixer, 1000)
    mixer.post("gains", [1, 0])
    out = render(mixer, 1000)
    np.testing.assert_allclose(out[0], 0.75)
    assert np.abs(np.diff(out[:, 0])).max() < 0.01
    np.testing.assert_allclose(render(mixer, 1000), 0.25)
    mixer.post("gains", [0.5, 1])
    render(mixer, 1000)
    np.testing.assert_allclose(render(mixer, 1000), 0.625)
    assert mixer.position == 5000


def test_track_muted_during_pause_is_never_heard():
    mixer = make(constant(9000, 0.5), play=False)
    render(mixer, 1000)
    mixer.post("gains", [0])
    mixer.post("play")
    assert not render(mixer, 1000).any()


def test_new_tracks_start_with_their_gains():
    mixer = make(constant(9000, 0.5))
    render(mixer, 1000)
    mixer.post_tracks([constant(9000, 0.5), constant(9000, 0.8)], [0.5, 0])
    out = render(mixer, 1000)
    np.testing.assert_allclose(out[0], 0.5, atol=1e-6)
    np.testing.assert_allclose(out[FADE_FRAMES:], 0.25)


def test_seek_with_reduced_gain():
    mixer = make(constant(9000, 0.5))
    mixer.post("gains", [0.5])
    render(mixer, 1000)
    mixer.post("seek", 5000)
    np.testing.assert_allclose(render(mixer, 1000), 0.25, rtol=1e-5)
