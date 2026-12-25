"""The suggested parts, through the interface."""

import threading

import numpy as np
import pytest
from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, find_place, load, values, wait_for
from kroup.project import read
from test_rhythm import every_half_second

LEFT, NO_KEY = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
RATE = 8000


def every_four_bars(spectrum, bars):
    return list(range(0, len(bars), 4))


def rows(session):
    model = session.suggestions
    return [tuple(round(model.data(model.index(row), Qt.ItemDataRole.UserRole + role), 3)
                  for role in range(2)) for row in range(model.rowCount())]


def starts(session):
    return [start for start, _ in rows(session)]


def settle(session):
    wait_for(lambda: not session.rhythm.busy and session.suggestions._thread is None)
    QTest.qWait(20)


@pytest.fixture
def song(gui, make_file):
    """40 seconds, with bars of 2 seconds and a suggestion every 8 seconds."""
    client, session, window = gui
    session.rhythm._detect = every_half_second
    session.suggestions._find = every_four_bars
    load(session.openFiles, [make_file("a.wav", 40)], session)
    settle(session)
    return client, session, window


def drag(window, name, seconds):
    item = find_place(window, name)
    start = item.mapToScene(QPointF(10, 10)).toPoint()
    view = window.findChild(QObject, "timeView")
    distance = round(seconds * view.property("width") / view.property("span"))
    QTest.mousePress(window, LEFT, NO_KEY, start)
    for step in range(1, 11):
        QTest.mouseMove(window, start + QPoint(round(distance * step / 10), 0))
        QTest.qWait(1)
    QTest.mouseRelease(window, LEFT, NO_KEY, start + QPoint(distance, 0))
    QTest.qWait(20)


def test_suggestions_are_not_parts(song):
    client, session, window = song
    assert rows(session) == [(0, 8), (8, 16), (16, 24), (24, 32), (32, 40)]
    assert len(values(window, "item => /^suggestion[0-9]/.test(item.objectName)")) == 5
    assert session.parts.rowCount() == 0 and not session.modified
    assert session.parts.start_at(10 * RATE, RATE) == 0, "pausing does not go back to them"
    assert not window.findChild(QObject, "partsHint").property("visible")
    click(window, "suggestion1", 0.3)
    assert (session.transport.selectionStart, session.transport.selectionEnd) == (8, 16)
    assert not session.modified


def test_name_a_suggestion(song):
    client, session, window = song
    editor = window.findChild(QObject, "partEditor")
    click(window, "nameSuggestion1")
    wait_for(lambda: editor.property("opened"))
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not editor.property("visible"))
    assert len(rows(session)) == 5, "it stays until it is named"
    click(window, "nameSuggestion1")
    wait_for(lambda: editor.property("opened"))
    QTest.keyClick(window, "v")
    QTest.keyClick(window, Qt.Key.Key_Return)
    [part] = session.parts.parts()
    assert (part.name, part.start, part.end) == ("v", 8, 16)
    assert starts(session) == [0, 16, 24, 32] and session.modified


def test_dismiss(song):
    client, session, window = song
    click(window, "dismissSuggestion1")
    assert rows(session)[:2] == [(0, 16), (16, 24)], "the one before goes on"
    assert not session.modified
    session.rhythm.moveFirsts(1)
    settle(session)
    assert starts(session) == [0.5, 16.5, 24.5, 32.5], "still dismissed with the bars corrected"
    place = find_place(window, "suggestion2")
    QTest.mouseClick(window, Qt.MouseButton.RightButton, NO_KEY,
                     place.mapToScene(QPointF(20, 10)).toPoint())
    wait_for(lambda: window.findChild(QObject, "suggestionMenu").property("opened"))
    click(window, "dismissItem")
    assert starts(session) == [0.5, 16.5, 32.5]
    QTest.qWait(300)
    QTest.keyClick(window, Qt.Key.Key_P, Qt.KeyboardModifier.ShiftModifier)
    assert rows(session) == []
    QTest.keyClick(window, Qt.Key.Key_P, Qt.KeyboardModifier.ShiftModifier)
    settle(session)
    assert len(rows(session)) == 5, "all of them are shown again"


def test_move(song):
    client, session, window = song
    drag(window, "suggestion1", 3.8)
    assert rows(session)[:3] == [(0, 12), (12, 16), (16, 24)], "to the nearest bar"
    drag(window, "suggestion1", 20)
    assert starts(session) == [0, 14, 16, 24, 32], "not beyond the next one"
    assert not session.modified and not window.findChild(QObject, "partStrip").property("held")
    session.rhythm.shift(0.01)
    settle(session)
    assert starts(session) == [0.01, 14.01, 16.01, 24.01, 32.01], "it follows the bars"


def test_parts_are_left_alone(song):
    client, session, window = song
    session.parts.add("solo", "#4f8a8b", "", 13, 24.2)
    assert rows(session)[2] == (24.2, 32), "its end is hardly after the bar: go on from there"
    session.parts.move(0, 13, 25.5)
    before = session.parts.parts()
    assert rows(session) == [(0, 8), (8, 13), (32, 40)], "none in the part, nor over it"
    drag(window, "suggestion1", 15)
    assert starts(session)[1] < 13
    session.rhythm.moveFirsts(1)
    settle(session)
    assert session.parts.parts() == before
    session.parts.remove(0)
    assert 16.5 in starts(session)


def test_a_project_with_parts_gets_none_unless_asked(song, tmp_path, make_file):
    client, session, window = song
    session.parts.add("solo", "#4f8a8b", "", 8, 16)
    path = tmp_path / "a.kroup"
    session.saveAs(QUrl.fromLocalFile(str(path)))
    assert len(read(path).parts) == 1
    load(session.openFiles, [make_file("b.wav", 20)], session)
    settle(session)
    assert starts(session) == [0, 8, 16], "another song"
    load(session.openFiles, [QUrl.fromLocalFile(str(path))], session)
    settle(session)
    assert rows(session) == []
    session.suggestions.setShown(True)
    settle(session)
    assert starts(session) == [0, 16, 24, 32] and not session.modified


def test_cuts_move_the_suggestions(song):
    client, session, window = song
    session.suggestions.dismiss(2)
    session.suggestions.move(1, 10)
    assert starts(session) == [0, 10, 24, 32]
    session.transport.select(0, 4)
    session.rhythm._detect = lambda mono, cancelled: every_half_second(mono)
    session.cutSelection()
    settle(session)
    # found at 0, 8, 16, 24 and 32 again; 12 was dismissed, and 4 moved to 6
    assert 6 in starts(session) and 12 not in starts(session)


def test_nothing_is_suggested_without_changes(gui, make_file):
    client, session, window = gui
    session.rhythm._detect = every_half_second
    load(session.openFiles, [make_file("a.wav", 40)], session)
    settle(session)
    assert rows(session) == [] and not session.message, "it is silent"


def test_failure_is_shown(gui, make_file):
    client, session, window = gui

    def fail(spectrum, bars):
        raise RuntimeError("out of ideas")

    session.rhythm._detect = every_half_second
    session.suggestions._find = fail
    load(session.openFiles, [make_file("a.wav", 20)], session)
    settle(session)
    assert "out of ideas" in session.message and rows(session) == []


def test_each_change_is_searched_once(gui, make_file):
    client, session, window = gui
    searched = []
    session.rhythm._detect = every_half_second
    session.suggestions._find = lambda spectrum, bars: searched.append(bars[0]) or []
    load(session.openFiles, [make_file("a.wav", 20)], session)
    settle(session)
    assert searched == [0]
    session.rhythm.moveFirsts(1)
    settle(session)
    assert searched == [0, 0.5]


def test_results_for_another_song_are_dropped(gui, make_file):
    client, session, window = gui
    go, asked = threading.Event(), []

    def slow(spectrum, bars):
        asked.append(len(bars))
        go.wait(10)
        return every_four_bars(spectrum, bars)

    session.rhythm._detect = every_half_second
    session.suggestions._find = slow
    load(session.openFiles, [make_file("a.wav", 40)], session)
    wait_for(lambda: asked)
    load(session.openFiles, [make_file("b.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    assert rows(session) == [], "the interface did not wait"
    go.set()
    settle(session)
    assert starts(session) == [0, 8, 16]
    assert np.shape(session.suggestions._spectrum)[0] == pytest.approx(1001, abs=2)
