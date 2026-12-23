import unicodedata

import pytest

from kroup.songs import common_title, find_others, find_songs, join_halves, parse, track_name


@pytest.mark.parametrize("title", [
    "Song title", "my_long_song", "Marcia Baïla [4K] (été)", "100% pure_%L %20",
    "Song_(live)", "a * b?"])
def test_both_patterns(title):
    stem = parse(f"/x/{title}_bass.wav")
    assert (stem.title, stem.instrument, stem.model) == (title, "bass", "")
    stem = parse(f"/x/{title}_(No Drums)_htdemucs_6s.wav")
    assert (stem.title, stem.instrument, stem.model) == (title, "No Drums", "htdemucs_6s")


def test_ambiguous_names():
    stem = parse("Song_(Bass)_kuielab_a_bass.wav")
    assert (stem.title, stem.instrument, stem.model) == ("Song", "Bass", "kuielab_a_bass")
    assert parse("Song_(drums)_model_(v2)_x.wav").model == "model_(v2)_x"
    assert parse(unicodedata.normalize("NFD", "été_bass.wav")).title == "été"


@pytest.mark.parametrize("name", [
    "bass.wav", "_bass.wav", "my_recording.wav", "Song bass.wav", "Song_tabla%L.wav", "bass%L.wav",
    "Song_(live)_2019.wav", "Song_contrabass.wav", "Song_(bass).wav"])
def test_no_pattern(name):
    assert parse(name) is None


@pytest.fixture
def folder(tmp_path):
    for name in ("b [4K]_bass.wav", "b [4K]_drums.wav", "A_(bass)_X.wav", "A_(drums)_X.WAV",
                 "A_(bass)_Y.wav", "A_bass.mp3", "b [4K]_drums.txt", "._A_(bass)_X.wav",
                 "loose.wav"):
        (tmp_path / name).touch()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "C_bass.wav").touch()
    return tmp_path


def test_find_songs(folder):
    assert [(song.title, song.variant, song.instruments) for song in find_songs(folder)] == [
        ("A", ".mp3", ("bass",)),
        ("A", "X.wav", ("bass", "drums")),
        ("A", "Y.wav", ("bass",)),
        ("b [4K]", ".wav", ("bass", "drums"))]


def test_find_others(folder):
    assert find_others(folder / "A_(bass)_X.wav").paths == (folder / "A_(drums)_X.WAV",)
    for name in ("A_(bass)_Y.wav", "loose.wav", "missing_bass.wav"):
        assert find_others(folder / name) is None
    assert find_others(folder / "missing" / "A_bass.wav") is None


def test_names():
    assert common_title(["A_bass.wav", "A_(drums)_X.wav", "click.wav"]) == "A"
    assert common_title(["A_bass.wav", "B_bass.wav"]) == common_title(["click.wav"]) == ""
    assert track_name("A_bass.wav", "A") == "bass"
    assert track_name("A_bass.wav", "A", ["bass"]) == "A_bass"
    assert track_name("B_bass.wav", "A") == "B_bass"
    assert track_name("click.wav", "") == "click"


def test_ardour_halves(tmp_path):
    for name in ("A_B_bass%L", "A_B_bass%R", "A_B_drums%L", "A_B_drums%R", "A_B_bass",
                 "C_(bass)_X%L", "C_(bass)_X%R", "x%L", "x%R", "alone%R"):
        (tmp_path / f"{name}.wav").touch()
    assert [(song.title, song.variant, song.instruments) for song in find_songs(tmp_path)] == [
        ("A_B", "%L%R.wav", ("bass", "drums")),
        ("A_B", ".wav", ("bass",)),
        ("C", "X%L%R.wav", ("bass",))]
    assert find_others(tmp_path / "A_B_bass%R.wav").paths == (tmp_path / "A_B_drums%L.wav",)
    names = ("x%R.wav", "alone%R.wav", "x%L.wav", "A_B_bass.wav")
    joined = join_halves(tmp_path / name for name in names)
    assert [path.name for path in joined] == ["x%L.wav", "alone%R.wav", "A_B_bass.wav"]
    assert track_name(tmp_path / "x%L.wav", "") == "x"
    assert track_name(tmp_path / "alone%R.wav", "") == "alone%R"
