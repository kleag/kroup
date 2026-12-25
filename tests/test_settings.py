"""The settings, and going back when pausing."""

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest

from gui_tools import FakeClient, click, load, no_beats, wait_for
from kroup.session import Session
from kroup.settings import Settings

RATE = 8000
SPACE = Qt.Key.Key_Space


@pytest.fixture
def song(gui, make_file):
    """20 s, with parts that overlap."""
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 20)], session)
    for name, start, end in [("verse", 4, 10), ("chorus", 10, 16), ("solo", 12, 14)]:
        session.parts.add(name, "#4f8a8b", "", start, end)
    return client, session, window


def pause_at(client, window, seconds):
    client.position, client.playing = round(seconds * RATE), True
    QTest.keyClick(window, SPACE)
    assert not client.playing
    return client.position / RATE


def test_pausing_stays_there_by_default(song):
    client, session, window = song
    assert pause_at(client, window, 6) == 6


def test_going_back_to_the_start_of_the_part(song):
    client, session, window = song
    session.settings.setReturnOnPause(True)
    for position, expected in [(6, 4), (4, 4), (9.99, 4), (10, 10), (11, 10), (13, 12), (15, 10),
                               (2, 0), (18, 0)]:
        assert pause_at(client, window, position) == expected, position
    client.position, client.playing = 6 * RATE, True
    click(window, "playButton")
    assert client.position == 4 * RATE, "the button does the same"


def test_going_back_inside_a_loop(song):
    client, session, window = song
    session.settings.setReturnOnPause(True)
    session.transport.select(5, 12)
    assert pause_at(client, window, 6) == 4, "not looping"
    session.transport.toggleLooping()
    assert pause_at(client, window, 6) == 5
    assert pause_at(client, window, 11) == 10


def test_a_part_that_starts_between_two_frames(song):
    client, session, window = song
    session.settings.setReturnOnPause(True)
    session.parts.add("x", "#4f8a8b", "", 17.00004, 18)
    start = pause_at(client, window, 17.5)
    assert start == 17
    assert pause_at(client, window, start) == start


def test_the_part_is_the_one_heard_when_asking_to_pause(song):
    client, session, window = song
    session.settings.setReturnOnPause(True)
    session.transport.setStopOn("bar")
    client.position, client.playing = round(9.9 * RATE), True
    QTest.keyClick(window, SPACE)
    assert client.playing and client.back == 4 * RATE
    client.position = 10 * RATE  # the next part
    QTest.keyClick(window, SPACE)
    assert not client.playing and client.back == 4 * RATE


def test_where_it_goes_back_is_shown(song):
    client, session, window = song
    session.settings.setReturnOnPause(True)
    view = window.findChild(QObject, "timeView")
    client.position = 15 * RATE
    wait_for(lambda: session.transport.position == 15)
    for _ in range(8):
        QTest.keyClick(window, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
    assert view.property("start") > 10
    pause_at(client, window, 15)
    wait_for(lambda: view.property("start") <= 10 <= view.property("end"))


def test_the_page(gui):
    client, session, window = gui
    page = window.findChild(QObject, "settingsView")
    QTest.keyClick(window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    wait_for(lambda: page.property("opened"))
    click(window, "returnOnPause")
    assert session.settings.returnOnPause
    click(window, "stayOnPause")
    assert not session.settings.returnOnPause
    click(window, "closeSettings")
    wait_for(lambda: not page.property("visible"))
    click(window, "projectButton")
    QTest.qWait(300)
    click(window, "settingsItem")
    wait_for(lambda: page.property("opened"))
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not page.property("visible"))


def test_settings_are_kept(app, tmp_path):
    file = tmp_path / "config" / "settings.ini"
    for expected in (False, True):
        session = Session(FakeClient(), detect_beats=no_beats, settings_file=file)
        assert session.settings.returnOnPause is expected
        session.settings.setReturnOnPause(True)
        assert not session.message
        session.close()


def test_settings_that_cannot_be_saved(app, tmp_path):
    (tmp_path / "config").write_text("a file, not a folder")
    settings, errors = Settings(tmp_path / "config" / "settings.ini"), []
    settings.error.connect(errors.append)
    settings.setReturnOnPause(True)
    assert settings.returnOnPause and "cannot be saved" in errors[0]
