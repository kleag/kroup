import threading

import numpy as np
import pytest
from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, drag, load, wait_for
from kroup.audio.beat_detector import Cancelled
from kroup.audio.beats import FPS, Activation
from kroup.project import read

RATE = 8000  # of make_file()


def every_half_second(mono, cancelled=None):
    """4 beats per bar, at 120 BPM."""
    logits = np.full((2, len(mono) // 441 + 1), -8.0)
    logits[0, ::FPS // 2] = logits[1, ::2 * FPS] = 5
    return Activation(*logits)


@pytest.fixture
def song(gui, make_file):
    client, session, window = gui
    session.rhythm._detect = every_half_second
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    return client, session, window


def label(window, name="tempoButton"):
    return window.findChild(QObject, name).property("text")


def seconds(rhythm):
    return (rhythm.beats.positions / RATE).tolist()


def test_tempo_follows_the_speed(song):
    client, session, window = song
    assert session.rhythm.beats.bar == 4 and label(window) == "120 BPM"
    session.transport.setSpeed(0.5)
    assert label(window) == "60 BPM"


def test_playback_and_loading_do_not_wait(gui, make_file):
    client, session, window = gui
    rhythm, go, stopped = session.rhythm, threading.Event(), []

    def slow(mono, cancelled):
        while not go.wait(0.01):
            if cancelled():
                stopped.append(len(mono))
                raise Cancelled
        return every_half_second(mono)

    rhythm._detect = slow
    load(session.openFiles, [make_file("a.wav", 5)], session)
    assert rhythm.busy and "…" in label(window)
    QTest.keyClick(window, Qt.Key.Key_Space)
    assert client.playing
    rhythm.double()
    rhythm.tap()
    assert not rhythm.found, "nothing to correct yet"
    load(session.openFiles, [make_file("b.wav", 10)], session)
    wait_for(lambda: len(stopped) == 1)
    go.set()
    wait_for(lambda: not rhythm.busy)
    assert len(rhythm.beats) == 21, "the beats of the last song"


def test_failure_is_shown(gui, make_file):
    client, session, window = gui

    def fail(mono, cancelled):
        raise RuntimeError("no model")

    session.rhythm._detect = fail
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    assert "no model" in session.message and label(window) == "– BPM"
    client.playing = True
    tap(client, session.rhythm, [1, 1.6, 2.2, 2.8])
    session.rhythm._end_taps()
    assert label(window) == "100 BPM", "tapping still works"


def tap(client, rhythm, times):
    for time in times:
        client.position = round(time * RATE)
        rhythm.tap()


def test_corrections(song):
    client, session, window = song
    rhythm = session.rhythm
    click(window, "tempoButton")
    QTest.qWait(300)  # it opens slowly
    wait_for(lambda: label(window, "barLabel") == "4 beats per bar")
    click(window, "doubleButton")
    assert label(window) == "240 BPM" and rhythm.corrected
    click(window, "halveButton")
    click(window, "halveButton")
    assert label(window) == "60 BPM" and label(window, "barLabel") == "2 beats per bar"
    click(window, "resetButton")
    assert label(window) == "120 BPM" and not rhythm.corrected
    click(window, "laterFirstButton")
    assert rhythm.beats.firsts[:2].tolist() == [1, 5]
    click(window, "earlierFirstButton")
    click(window, "laterButton")
    assert seconds(rhythm)[:2] == [0.01, 0.51]
    QTest.keyClick(window, Qt.Key.Key_Space)
    assert client.playing, "the panel leaves the keyboard to the window"
    before = client.position
    drag(window, "rulerArea", 0.1, 0.2)
    assert session.transport.hasSelection and client.position == before
    assert window.findChild(QObject, "beatPanel").property("visible"), "it stays open"
    click(window, "tempoButton")
    wait_for(lambda: not window.findChild(QObject, "beatPanel").property("visible"))


def test_corrections_have_limits(song):
    rhythm = song[1].rhythm
    for _ in range(10):
        rhythm.double()
    assert rhythm.tempo <= 600
    for _ in range(10):
        rhythm.halve()
    assert rhythm.tempo >= 15


def test_added_tracks_keep_corrections(song, make_file):
    client, session, window = song
    load(session.addFiles, [make_file("b.wav", 30)], session)
    wait_for(lambda: not session.rhythm.busy)
    assert seconds(session.rhythm)[-1] >= 29.5, "found again with the new track"
    session.rhythm.double()
    load(session.addFiles, [make_file("c.wav", 5)], session)
    assert not session.rhythm.busy and session.rhythm.tempo == 240
    session.openFiles([make_file("d.wav", 5)])
    assert session.confirming, "the corrections would be lost"
    session.discardChanges()
    wait_for(lambda: not session.loading)
    wait_for(lambda: not session.rhythm.busy)
    assert session.rhythm.tempo == 120


def test_tap(song):
    client, session, window = song
    rhythm = session.rhythm
    client.position = 0
    QTest.keyClick(window, Qt.Key.Key_T)
    assert not rhythm._taps, "nothing is heard while paused"
    client.playing = client.counting = True
    QTest.keyClick(window, Qt.Key.Key_T)
    assert not rhythm._taps, "nor during a count-in"
    client.counting = False
    for time in (4, 5.02, 5.98, 7):
        client.position = round(time * RATE)
        QTest.keyClick(window, Qt.Key.Key_T)
    assert label(window) == "60 BPM" and len(rhythm.beats) > 30, "shown at once, applied later"
    wait_for(lambda: rhythm.corrected)
    assert label(window) == "60 BPM"
    assert seconds(rhythm) == [float(second) for second in range(len(rhythm.beats))]


def test_tapping_slowly(song):
    client, session, window = song
    client.playing = True
    session.transport.setSpeed(0.25)
    session.rhythm.tap()
    assert session.rhythm._tap_timer.interval() == 12000, "3 seconds of the song"


def test_taps_restart_with_the_loop(song):
    client, session, window = song
    client.playing = True
    tap(client, session.rhythm, [8, 8.4, 8.8, 2, 2.6, 3.2])
    assert session.rhythm.tempo == pytest.approx(100)
    session.rhythm._end_taps()
    assert not session.rhythm.corrected, "too few taps"
    tap(client, session.rhythm, [2, 2.6, 3.2, 3.8])
    session.rhythm.set_song(session._tracks, RATE)
    assert not session.rhythm._taps and not session.rhythm._tap_timer.isActive()


def test_the_grid_is_drawn_only_when_needed(song, monkeypatch):
    client, session, window = song
    grid = window.findChild(QObject, "beatGrid")
    assert grid.property("beats") is session.rhythm.beats
    QTest.qWait(100)
    painted = []
    monkeypatch.setattr("kroup.beat_grid.visible_lines", lambda *args: painted.append(1) or ([], []))
    client.playing = True
    for second in range(5):
        client.position = second * RATE
        QTest.qWait(40)
    assert not painted
    session.rhythm.shift(0.01)
    wait_for(lambda: painted)


def test_a_project_keeps_corrected_beats(song, make_file, tmp_path):
    client, session, window = song
    path = QUrl.fromLocalFile(str(tmp_path / "a.kroup"))
    session.saveAs(path)
    assert not session.modified and read(tmp_path / "a.kroup").beats is None
    session.rhythm.double()
    session.rhythm.moveFirsts(1)
    assert session.modified
    session.save()
    expected, firsts = seconds(session.rhythm), session.rhythm.beats.firsts.tolist()
    assert not session.modified

    load(session.openFiles, [make_file("b.wav", 5)], session)
    wait_for(lambda: not session.rhythm.busy)
    assert not session.rhythm.corrected and not session.modified, "not those of the project"
    load(session.openFiles, [path], session)
    assert label(window) == "240 BPM", "without waiting for the detection"
    wait_for(lambda: not session.rhythm.busy)
    assert seconds(session.rhythm) == expected and not session.modified
    assert session.rhythm.beats.firsts.tolist() == firsts
    session.rhythm.reset()
    assert session.modified and label(window) == "120 BPM"


def test_finding_beats_is_not_a_change(song):
    client, session, window = song
    assert session.rhythm.found and not session.modified
    session.rhythm.shift(0.01)
    assert session.modified
    session.rhythm.reset()
    assert not session.modified
