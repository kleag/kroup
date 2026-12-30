"""The notice of what is done in the background."""

import threading

import pytest
from PySide6.QtCore import QObject, QPointF, Qt
from PySide6.QtTest import QTest

from gui_tools import load, wait_for
from test_lyrics import FakeSource
from test_rhythm import every_half_second

BEATS, PARTS, LYRICS = "Finding the beats…", "Looking for the parts…", "Looking for the lyrics…"


class Held:
    """A work that waits to be allowed to end."""

    def __init__(self, work):
        self._work = work
        self.started, self.allowed = threading.Event(), threading.Event()

    def __call__(self, *args):
        self.started.set()
        assert self.allowed.wait(10)
        return self._work(*args)


@pytest.fixture
def held(gui):
    """The searches of the beats and of the parts, and the source of the lyrics."""
    _, session, _ = gui
    beats, parts = Held(every_half_second), Held(lambda spectrum, bars: [0, 4])
    session.rhythm._detect, session.suggestions._find = beats, parts
    session.lyrics._source = FakeSource()
    yield beats, parts, session.lyrics._source
    beats.allowed.set()
    parts.allowed.set()


def works(window):
    return window.findChild(QObject, "workNotice").property("works").toVariant()


def gone(window):
    return not window.findChild(QObject, "workNotice").property("visible")


def test_each_work_is_told(gui, held, make_file):
    _, session, window = gui
    beats, parts, lyrics = held
    assert gone(window)
    load(session.openFiles, [make_file("Tin River_vocals.wav", 20)], session)
    assert works(window) == [BEATS, LYRICS]
    wait_for(lambda: not gone(window))  # it fades in
    assert window.findChild(QObject, "works").property("text") == f"{BEATS}\n{LYRICS}"
    beats.allowed.set()
    wait_for(lambda: works(window) == [PARTS, LYRICS])
    lyrics.answer()
    assert works(window) == [PARTS]
    parts.allowed.set()
    wait_for(lambda: works(window) == [])
    wait_for(lambda: gone(window))
    assert session.suggestions.rowCount() == 2


def test_hidden_suggestions_are_not_waited_for(gui, held, make_file):
    _, session, window = gui
    beats, parts, _ = held
    session.settings.setDownloadLyrics(False)
    beats.allowed.set()
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: works(window) == [PARTS])
    session.suggestions.setShown(False)
    assert works(window) == []
    session.suggestions.setShown(True)
    assert works(window) == [PARTS]
    parts.allowed.set()
    wait_for(lambda: works(window) == [])


def test_another_song_during_the_search(gui, held, make_file):
    """The search of the parts ends while the beats of the other song are not known."""
    _, session, window = gui
    beats, parts, _ = held
    session.settings.setDownloadLyrics(False)
    beats.allowed.set()
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(parts.started.is_set)
    beats.allowed.clear()
    load(session.openFiles, [make_file("b.wav", 20)], session)
    parts.allowed.set()
    wait_for(lambda: works(window) == [BEATS])
    beats.allowed.set()
    wait_for(lambda: works(window) == [] and session.suggestions.rowCount() == 2)


def test_failures_end_it(gui, held, make_file):
    _, session, window = gui
    beats, parts, lyrics = held

    def fail(*args):
        raise ValueError("broken")
    beats._work = parts._work = fail
    beats.allowed.set()
    parts.allowed.set()
    load(session.openFiles, [make_file("Tin River_vocals.wav", 20)], session)
    lyrics.answer(error="no network")
    wait_for(lambda: works(window) == [] and gone(window))
    assert "broken" in session.message


def test_clicks_go_through(gui, held, make_file):
    client, session, window = gui
    tracks = [make_file(f"Tin River_{name}.wav", 20) for name in ("bass", "drums", "vocals", "keys", "other")]
    load(session.openFiles, tracks, session)  # they fill the window
    notice = window.findChild(QObject, "workNotice")
    point = notice.mapToScene(QPointF(notice.width() / 2, notice.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert client.position > 10 * client.rate
