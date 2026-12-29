"""Splitting a song with Yaas, which is replaced by fake_yaas.py, and doing without it."""

import os
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QObject, QProcess, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, load, names, wait_for
from kroup import split_waves, yaas
from kroup.splitter import Splitter, Waves


@pytest.fixture
def program(tmp_path):
    """The fake Yaas, as a single program."""
    script = Path(__file__).with_name("fake_yaas.py")
    if sys.platform == "win32":
        pytest.skip("a script is not a program on Windows")
    path = tmp_path / "bin" / "yaas"
    path.parent.mkdir()
    path.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
    path.chmod(0o755)
    return path


@pytest.fixture
def split(gui, program, make_file):
    """Starts splitting a file of this name."""
    client, session, window = gui
    session.settings.setYaas(str(program))

    def start(name):
        session.splitter.start(make_file(name))
        assert session.splitter.state == "running", session.splitter.status
    return start


def test_the_tracks_are_opened(gui, split):
    client, session, window = gui
    split("Été, l'an 1.wav")
    wait_for(lambda: session.tracks.rowCount() == 2)
    wait_for(lambda: not session.loading)
    assert names(session) == ["bass", "vocals"]
    assert session.title == "Été, l'an 1"
    assert session.splitter.state == "" and not session.message


def test_the_open_song_is_left_until_asked(gui, split, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("mine.wav")], session)
    split("song.wav")
    assert not session.loading, "Kroup can be used meanwhile"
    wait_for(lambda: session.splitter.state == "done")
    assert names(session) == ["mine"]
    session.parts.add("verse", "#4f8a8b", "", 0, 0.5)
    click(window, "openSplit")
    assert session.confirming and session.splitter.state == "done", "nothing is lost yet"
    session.cancelPending()
    session.openSplit()
    load(lambda _: session.discardChanges(), None, session)
    assert names(session) == ["bass", "vocals"]
    assert session.splitter.state == ""


def test_the_open_song_is_split(gui, program, make_file):
    client, session, window = gui
    session.settings.setYaas(str(program))
    item = window.findChild(QObject, "splitSongItem")
    assert not session.canSplit
    load(session.openFiles, [make_file("song.wav")], session)
    click(window, "projectButton")
    wait_for(lambda: item.property("visible"))
    QTest.qWait(300)
    click(window, "splitSongItem")
    wait_for(lambda: session.splitter.state == "done")
    assert session.splitter.title == "song" and names(session) == ["song"]
    load(lambda _: session.openSplit(), None, session)
    assert names(session) == ["bass", "vocals"]
    assert not session.canSplit, "it already has tracks"
    session.splitSong()
    assert session.splitter.state == ""


def test_the_open_song_is_split_once_yaas_is_found(gui, program, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("song.wav")], session)
    click(window, "projectButton")
    QTest.qWait(300)
    click(window, "splitSongItem")
    finder = window.findChild(QObject, "yaasFinder")
    wait_for(lambda: finder.property("opened"))
    dialog = window.findChild(QObject, "yaasDialog")
    dialog.setProperty("selectedFile", QUrl.fromLocalFile(str(program)))
    dialog.accepted.emit()
    wait_for(lambda: session.splitter.state == "done")
    assert session.splitter.title == "song"


def test_the_waves_come_progressively(gui, split):
    client, session, window = gui
    split("wait.wav")
    wait_for(lambda: session.splitter.names)
    assert session.splitter.names == ["bass", "vocals"]
    assert session.splitter.waves.separated == pytest.approx(0.4)
    assert session.splitter.progress == 40
    wait_for(lambda: window.findChild(QObject, "splitWaves").height() > 0)
    QTest.qWait(50)
    window.grabWindow()


def test_the_waves_leave_room_for_the_open_song(gui, split, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("mine.wav")], session)
    split("wait.wav")
    wait_for(lambda: session.splitter.names)
    waves = window.findChild(QObject, "splitWaves")
    assert not waves.isVisible()
    window.setHeight(800)
    wait_for(waves.isVisible)


def test_yaas_ends_before_it_is_heard(gui, split):
    client, session, window = gui
    split("song.wav")
    splitter = session.splitter
    server, process = splitter._server, splitter._process
    assert process.waitForFinished(20000)  # tells it at once, before the connection
    assert splitter.state == "running"
    assert not server.isListening(), "Qt would wait for another connection, and freeze"
    wait_for(lambda: splitter.state != "running")
    wait_for(lambda: session.tracks.rowCount() == 2)


def test_cancelling_tells_yaas(gui, split, tmp_path):
    client, session, window = gui
    split("wait.wav")
    wait_for(lambda: session.splitter.names)
    click(window, "dismissSplit")
    assert session.splitter.state == "" and session.splitter.names == []
    wait_for((tmp_path / "wait.log").exists)


def test_closing_stops_yaas(gui, split, tmp_path):
    client, session, window = gui
    split("wait.wav")
    wait_for(lambda: session.splitter.names)
    session.splitter.close()
    assert (tmp_path / "wait.log").exists()
    assert not [process for process in session.splitter.findChildren(QProcess)
                if process.state() != QProcess.ProcessState.NotRunning]


@pytest.mark.parametrize("name, status, detail", [
    ("fail.wav", "could not split", "No audio track"),
    ("crash.wav", "stopped unexpectedly", ""),
    ("garbage.wav", "unexpected answer", ""),
    ("exits.wav", "before answering", "or later")])
def test_failures(gui, split, name, status, detail):
    client, session, window = gui
    split(name)
    wait_for(lambda: session.splitter.state == "failed")
    assert status in session.splitter.status and detail in session.splitter.detail
    assert session.tracks.rowCount() == 0
    click(window, "dismissSplit")
    assert session.splitter.state == ""
    split("song.wav")  # another one can be split
    wait_for(lambda: session.tracks.rowCount() == 2)


@pytest.mark.parametrize("name, state, status", [
    ("song.wav", "done", "ready"),
    ("fail.wav", "failed", "could not split"),
    ("crash.wav", "failed", "stopped unexpectedly")])
def test_the_end_is_known_before_the_connection(gui, split, make_file, name, state, status):
    """As happens on macOS when Yaas is quick."""
    client, session, window = gui
    load(session.openFiles, [make_file("mine.wav")], session)
    split(name)
    [process] = session.splitter.findChildren(QProcess)
    assert process.waitForFinished(10000)  # without the events of the socket
    wait_for(lambda: session.splitter.state != "running")
    assert session.splitter.state == state and status in session.splitter.status


def test_a_yaas_that_is_too_old(gui, split, tmp_path):
    client, session, window = gui
    session.splitter._slow.setInterval(100)
    split("old.wav")
    wait_for(lambda: "or later" in session.splitter.detail)
    assert session.splitter.state == "running", "it may only be slow"
    wait_for(lambda: (tmp_path / "old.log").exists() and (tmp_path / "old.log").read_text())
    [process] = session.splitter.findChildren(QProcess)
    click(window, "dismissSplit")
    wait_for(lambda: process not in session.splitter._old)


def test_without_yaas(gui, make_file):
    """It is optional: only asking to split a song tells that it is missing."""
    client, session, window = gui
    assert not session.splitter.available()
    load(session.openFiles, [make_file("a.wav"), make_file("b.wav")], session)
    assert not session.message and session.splitter.state == ""
    finder = window.findChild(QObject, "yaasFinder")
    assert not finder.property("visible")
    click(window, "projectButton")
    QTest.qWait(300)
    click(window, "splitItem")
    wait_for(lambda: finder.property("opened"))
    click(window, "closeYaasFinder")
    wait_for(lambda: not finder.property("visible"))
    session.splitter.start(make_file("song.wav"))
    assert session.splitter.state == "failed"


def test_locating_yaas(gui, program, make_file):
    client, session, window = gui
    assert not session.splitter.locate(make_file("a.wav"))
    assert not session.splitter.available()
    assert session.splitter.locate(QUrl.fromLocalFile(str(program)))
    assert session.splitter.location() == str(program)
    program.unlink()
    assert not session.splitter.available(), "it was removed"


def test_a_program_that_cannot_start(gui, tmp_path, make_file):
    client, session, window = gui
    broken = tmp_path / "broken"
    broken.write_text("#!/nowhere/python\n")
    broken.chmod(0o755)
    if sys.platform == "win32":
        pytest.skip("not executable")
    splitter = Splitter(session.settings, lambda: broken, session)
    splitter.start(make_file("a.wav"))
    wait_for(lambda: splitter.state == "failed")


def test_the_usual_places(tmp_path):
    folders = {"ProgramFiles(x86)": "C:/x86", "LOCALAPPDATA": "C:/local"}
    windows = yaas.usual_places("win32", folders, tmp_path)
    assert {Path("C:/x86/YAAS/yaas.exe"), Path("C:/local/Programs/YAAS/yaas.exe")} <= set(windows)
    assert Path("/Applications/yaas.app/Contents/MacOS/yaas") in yaas.usual_places("darwin", {}, tmp_path)
    assert tmp_path / ".local/bin/yaas" in yaas.usual_places("linux", {}, tmp_path)


def test_finding_it_in_the_path(program, monkeypatch):
    monkeypatch.setenv("PATH", str(program.parent) + os.pathsep + os.environ["PATH"])
    assert yaas.find_yaas() == program


def test_drawing():
    waves = Waves([1.0] * 100)
    assert waves.separated == 0
    red, blue, grey = 1, 2, 3
    assert (split_waves.draw(waves, 50, 40, [red, blue], grey) == grey).all()
    waves.add(["vocals", "bass"], 100, 0, [[1.0] * 50, [0.0] * 50])
    pixels = split_waves.draw(waves, 50, 40, [red, blue], grey)
    assert (pixels[:, 25:] == grey).all()
    assert set(np.unique(pixels[:20, :25])) == {0, red}, "the bass comes first"
    assert np.count_nonzero(pixels[:20, 0]) <= 2, "silence is a line"
    assert np.count_nonzero(pixels[20:, 0] == blue) == 18
    for width, height in (1, 1), (3, 2), (1000, 5):
        split_waves.draw(waves, width, height, [red], grey)
