import numpy as np
import pytest
import soundfile as sf

from kroup.audio.loader import TrackError, as_array, load_track


def load(path, rate=None):
    track = load_track(path, rate)
    data = as_array(track.memory, track.frames).copy()
    track.release()
    return track, data


def test_stereo(tmp_path):
    path = tmp_path / "Marcia Baïla [4K] (été)_drums%L.wav"
    data = np.random.default_rng(0).uniform(-1, 1, (500, 2)).astype("float32")
    sf.write(path, data, 44100, subtype="FLOAT")
    track, loaded = load(path)
    np.testing.assert_array_equal(loaded, data)
    assert track.name == "Marcia Baïla [4K] (été)_drums%L"
    assert (track.rate, track.source_channels) == (44100, 2)


@pytest.mark.parametrize("channels", [1, 4])
def test_other_channel_counts(tmp_path, channels):
    sf.write(tmp_path / "a.wav", np.full((500, channels), 0.5), 44100, subtype="FLOAT")
    track, loaded = load(tmp_path / "a.wav")
    assert track.source_channels == channels
    np.testing.assert_allclose(loaded, np.full((500, 2), 0.5))


def test_resampling_keeps_time(tmp_path):
    data = np.zeros((48000, 2))
    data[24000] = 0.5
    sf.write(tmp_path / "a.wav", data, 48000, subtype="FLOAT")
    track, loaded = load(tmp_path / "a.wav", 44100)
    assert (track.rate, track.source_rate) == (44100, 48000)
    assert abs(track.frames - 44100) <= 1
    assert abs(int(np.abs(loaded[:, 0]).argmax()) - 22050) <= 1


@pytest.mark.parametrize("suffix", ["flac", "ogg", "mp3"])
def test_formats(tmp_path, suffix):
    path = tmp_path / f"a.{suffix}"
    sf.write(path, np.zeros((44100, 2)), 44100)
    assert load(path)[0].frames >= 44100


def test_errors(tmp_path):
    (tmp_path / "bad.wav").write_text("not audio")
    sf.write(tmp_path / "empty.wav", np.zeros((0, 2)), 44100)
    for name in ("bad.wav", "empty.wav", "missing.wav"):
        with pytest.raises(TrackError):
            load_track(tmp_path / name)


def test_two_mono_files(tmp_path):
    left, right = tmp_path / "a%L.wav", tmp_path / "a%R.wav"
    sf.write(left, np.full(500, 0.5), 44100, subtype="FLOAT")
    sf.write(right, np.full(400, -0.25), 44100, subtype="FLOAT")
    track = load_track(left, right=right)
    data = as_array(track.memory, track.frames).copy()
    track.release()
    assert track.source_channels == 2 and track.frames == 500
    assert (data[:, 0] == 0.5).all()
    assert (data[:400, 1] == -0.25).all() and (data[400:, 1] == 0).all()
    sf.write(right, np.zeros((500, 2)), 44100)
    with pytest.raises(TrackError):
        load_track(left, right=right)
