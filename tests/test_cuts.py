"""Cutting parts of the song, from the sound to the interface."""

import numpy as np
import pytest
from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, load, wait_for
from kroup.audio.cuts import (FADE_FRAMES, cut_audio, cut_more, join, kept_ranges, merge,
                              to_recording, to_song)
from kroup.audio.mixer import Mixer
from kroup.audio.peaks import FINEST, Peaks
from kroup.project import Part, read
from test_engine import FakeStream, make_engine, make_track  # noqa: F401
from test_loop import BLOCKS, biggest_step, make, noise, render, tone
from test_rhythm import RATE, every_half_second

CUTS = ((0, 1000), (5000, 6000), (9000, 9500))
CTRL, NO_KEY = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.NoModifier


# Positions

def test_positions():
    assert [to_song(at, CUTS) for at in (0, 500, 1000, 5000, 5500, 6000, 9500)] == \
        [0, 0, 0, 4000, 4000, 4000, 7000]
    assert [to_recording(at, CUTS) for at in (0, 3999, 4000, 7000)] == [1000, 4999, 6000, 9500]
    assert to_recording(4000, CUTS, ending=True) == 5000
    assert merge([(5, 9), (1, 3), (3, 4), (6, 7)]) == ((1, 4), (5, 9))


def test_cuts_add_up():
    cuts = cut_more((), 0, 1000)
    cuts = cut_more(cuts, 4000, 5000)
    assert cuts == ((0, 1000), (5000, 6000))
    assert cut_more(cuts, 3000, 4500) == ((0, 1000), (4000, 6500)), "around an earlier one"
    assert cut_more(cuts, 0, 4000) == ((0, 6000),)
    assert kept_ranges(CUTS, 9200) == ((1000, 5000), (6000, 9000))
    assert kept_ranges(CUTS, 5500) == ((1000, 5000),)
    assert kept_ranges(CUTS, 800) == ()


# The sound

def cut(song, cuts=CUTS):
    return cut_audio(song, kept_ranges(cuts, len(song)))


def test_only_the_ends_of_the_cuts_fade():
    song = noise(20000)
    before = song.copy()
    audio = cut(song)
    whole = audio[0:len(audio)]
    exact = join(song, kept_ranges(CUTS, len(song)))
    assert len(audio) == len(whole) == 17500
    changed = np.flatnonzero((whole != exact).any(axis=1))
    faded = np.r_[:FADE_FRAMES, 4000 - FADE_FRAMES:4000, 7000 - FADE_FRAMES:7000]
    assert set(changed) <= set(faded) and len(changed) > 700
    for first in range(0, 17500, 333):
        for size in (1, 37, 333, 6000):
            np.testing.assert_array_equal(audio[first:first + size], whole[first:first + size])
    assert not len(audio[18000:19000]) and not len(audio[500:400])
    np.testing.assert_array_equal(song, before)
    assert cut(song, ()) is song


def test_a_very_short_piece_between_two_cuts():
    audio = cut(tone(20000), ((0, 5000), (5010, 9000), (9100, 12000)))
    assert len(audio) == 8110 and np.abs(audio[0:8110]).max() <= 0.51


@pytest.mark.parametrize("speed", [1, 0.5, 1.25])
@pytest.mark.parametrize("loop", [None, (20000, 24000)])
def test_playing_across_a_cut_does_not_click(speed, loop):
    audio = cut(tone(90000), ((0, 1033), (23000, 41077)))
    out = render(make(audio, speed=speed, loop=loop), *BLOCKS * 14)
    assert out.any() and biggest_step(out) < 1.6 * biggest_step(tone(1000))


@pytest.mark.parametrize("speed", [1, 0.5])
def test_blocks_do_not_change_the_sound(speed):
    song = noise(30000) * np.float32(0.4)  # the limiter depends on the blocks
    whole = render(make(cut(song), speed=speed), 20000)
    pieces = render(make(cut(song), speed=speed), *[333] * 60)
    np.testing.assert_allclose(pieces, whole[:len(pieces)], atol=1e-6)


def test_tracks_of_different_lengths_stay_in_sync():
    song = noise(20000)
    mixer = Mixer()
    mixer.post_tracks([cut(song), cut(-song[:7000]), cut(song[:800])], rate=44100)
    mixer.post("play")
    out = render(mixer, *[1000] * 20)
    assert not out[:5000 - FADE_FRAMES].any(), "they cancel each other"
    np.testing.assert_array_equal(out[5000:7000 - FADE_FRAMES], song[7000:9000 - FADE_FRAMES])
    assert mixer.position == 17500 and not mixer.playing


def test_peaks_of_what_remains():
    data = noise(20000)
    ranges = kept_ranges(((0, 1001), (5000, 6013)), len(data))
    peaks, exact = Peaks(data, RATE).cut(ranges), Peaks(join(data, ranges), RATE)
    assert peaks.frames == exact.frames and len(peaks.levels) == len(exact.levels)
    silent = np.zeros((20000, 2), np.float32)
    silent[[1500, 8000]] = 0.5
    _, _, high = Peaks(silent, RATE).cut(ranges).levels[0]
    np.testing.assert_allclose(np.flatnonzero(high), [499 / FINEST, 5986 / FINEST], atol=1)
    nothing = Peaks(data, RATE).cut(())
    assert nothing.loudest == 0 and not len(nothing.columns(0, 1, 10)[0])


def test_the_engine_cuts(make_engine, make_track):  # noqa: F811
    ours, engine = make_engine(FakeStream)
    track = make_track(0.5, 50000)
    track.cut(((0, 10000),))
    engine.handle("tracks", 1, [(track.memory.name, track.recorded, track.ranges)], [1.0], 44100, True)
    engine.handle("seek", 39000)
    engine.handle("play")
    out = engine.stream.pull(2000)
    assert out[500, 0] == 0.5 and out[999, 0] == 0.5 and not out[1000:].any()
    track.cut(())
    engine.handle("tracks", 2, [(track.memory.name, track.recorded, track.ranges)], [1.0], 44100, True)
    engine.stream.pull(100)
    engine.check()
    assert engine.mixer.length == 50000 and not engine.retired


def test_the_real_client_sends_the_cuts(make_track):  # noqa: F811
    from kroup.audio.client import EngineClient
    client, sent = EngineClient(), []
    client._alive = lambda: True
    client._send = lambda *message: sent.append(message)
    track = make_track(0.5, 5000)
    client.set_tracks([track], 44100)
    track.cut(((0, 1000),))
    client.set_tracks([track], 44100)
    assert sent[-1][2] == [(track.memory.name, 5000, ((1000, 5000),))]
    assert not client._retired, "the same tracks are still in use"


# The interface

@pytest.fixture
def song(gui, make_file):
    """20 s, a beat every half second, a bar every 2 seconds."""
    client, session, window = gui
    session.rhythm._detect = every_half_second
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    return client, session, window


def settle(session):
    wait_for(lambda: not session.rhythm.busy)


def parts(session):
    return [(part.name, part.start, part.end) for part in session.parts.parts()]


def menu(window, item):
    click(window, "cutButton")
    wait_for(lambda: window.findChild(QObject, "cutMenu").property("opened"))
    click(window, item)
    wait_for(lambda: not window.findChild(QObject, "cutMenu").property("visible"))


def test_start_at_the_playhead(song):
    client, session, window = song
    for name, start, end in [("talk", 1, 3), ("intro", 3, 8), ("verse", 8, 12)]:
        session.parts.add(name, "#123456", "", start, end)
    client.position, client.playing = 5 * RATE, True
    session.transport.refresh()
    QTest.keyClick(window, Qt.Key.Key_Home, CTRL)
    assert client.position == 0 and not client.playing
    assert session.transport.duration == 15 and client.tracks[0].ranges == ((40000, 160000),)
    assert parts(session) == [("intro", 0, 3), ("verse", 3, 7)]
    settle(session)
    assert len(session.rhythm.beats) == 31, "found again"
    menu(window, "restoreItem")
    assert session.transport.duration == 20 and client.position == 5 * RATE
    assert parts(session) == [("intro", 5, 8), ("verse", 8, 12)]
    assert session.cutDuration == 0


def test_cut_the_selection(song):
    client, session, window = song
    session.transport.select(0, 4)
    menu(window, "cutItem")
    assert session.transport.duration == 16 and not session.transport.hasSelection
    session.parts.add("a", "#123456", "", 5, 7)
    session.parts.add("b", "#123456", "", 7, 8)
    client.position = 10 * RATE
    session.transport.select(6, 8)
    QTest.keyClick(window, Qt.Key.Key_Delete)
    assert session.transport.duration == 14 and session.cutDuration == 6
    assert client.position == 8 * RATE and parts(session) == [("a", 5, 6)]
    assert client.tracks[0].ranges == ((32000, 80000), (96000, 160000))
    QTest.keyClick(window, Qt.Key.Key_Delete)
    assert session.transport.duration == 14, "nothing is selected"


def test_something_must_remain(song):
    client, session, window = song
    session.transport.select(0, 19.5)
    QTest.keyClick(window, Qt.Key.Key_Delete)
    assert session.transport.duration == 20 and "Not enough" in session.message
    client.position = 0
    assert session.startHere() == -1 and session.restoreCuts() == -1


def test_corrected_beats_stay_with_the_music(song):
    client, session, window = song
    session.rhythm.shift(0.1)
    client.position = 5 * RATE
    session.startHere()
    assert session.rhythm.corrected
    times = session.rhythm.beats.positions / RATE
    assert times[:3].tolist() == [0.1, 0.6, 1.1]
    assert times[session.rhythm.beats.firsts[0]] == 1.1, "it was at 6.1"
    settle(session)
    assert session.rhythm.corrected


def test_the_project_keeps_the_cuts(song, make_file, tmp_path):
    client, session, window = song
    assert not session.modified
    client.position = 5 * RATE
    session.startHere()
    assert session.modified, "even without a project"
    session.parts.add("a", "#123456", "", 1, 2)
    session.tracks.setGain(0, 0.5)
    url = QUrl.fromLocalFile(str(tmp_path / "a.kroup"))
    assert session.saveAs(url) and not session.modified
    assert read(tmp_path / "a.kroup").cuts == ((0, 5),)
    load(session.openFiles, [make_file("b.wav", 3)], session)
    assert session.transport.duration == 3 and session.cutDuration == 0
    load(session.openFiles, [url], session)
    assert session.transport.duration == 15 and session.cutDuration == 5
    assert parts(session) == [("a", 1, 2)] and not session.modified
    load(session.addFiles, [make_file("c.wav", 30)], session)
    assert session.transport.duration == 25, "an added track is cut too"
    settle(session)
    session.restoreCuts()
    assert session.modified and session.transport.duration == 30
    assert session.parts.parts() == (Part("a", "#123456", "", 6, 7),)
    assert client.gains == [0.5, 1.0]


def test_files_that_became_too_short(song, make_file, tmp_path):
    client, session, window = song
    client.position = 5 * RATE
    session.startHere()
    session.saveAs(QUrl.fromLocalFile(str(tmp_path / "a.kroup")))
    load(session.openFiles, [make_file("b.wav", 3)], session)
    make_file("a.wav", 4)
    load(session.openFiles, [QUrl.fromLocalFile(str(tmp_path / "a.kroup"))], session)
    assert "nothing is left" in session.message
    assert session.transport.duration == 3, "the current song stays"
    assert read(tmp_path / "a.kroup").cuts, "and so does the project"


def test_files_that_cannot_be_read_any_more(song, make_file, tmp_path):
    client, session, window = song
    client.position = 5 * RATE
    session.startHere()
    session.saveAs(QUrl.fromLocalFile(str(tmp_path / "a.kroup")))
    load(session.openFiles, [make_file("b.wav", 3)], session)
    (tmp_path / "a.wav").write_text("not audio")
    load(session.openFiles, [QUrl.fromLocalFile(str(tmp_path / "a.kroup"))], session)
    assert "not a readable audio file" in session.message
    assert session.transport.duration == 3, "the current song stays"


def test_typing_a_tempo_cuts_nothing(song):
    client, session, window = song
    session.transport.select(4, 8)
    client.position = 5 * RATE
    session.transport.refresh()
    click(window, "practiceButton")
    QTest.qWait(300)
    field = click(window, "tempoField")
    assert field.property("activeFocus")
    QTest.keyClick(window, Qt.Key.Key_Delete)
    QTest.keyClick(window, Qt.Key.Key_Delete)  # with nothing left to delete
    QTest.keyClick(window, Qt.Key.Key_Home, CTRL)
    assert session.transport.duration == 20
