"""Edges that stick to the beats or to the time marks."""

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtTest import QTest

from gui_tools import click, descendants, load, wait_for
from kroup.audio.beats import Beats

RATE = 8000  # of make_file()
NO_KEY, SHIFT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier


def set_beats(session, times):
    """Beats at these times, 4 per bar."""
    positions = np.rint(np.array(times) * RATE).astype(np.int64)
    session.rhythm._set_beats(Beats(positions, np.arange(0, len(positions), 4)))


@pytest.fixture
def song(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    return client, session, window


def slide(window, name, start, end, key=NO_KEY, press_key=None):
    """Drag between two points of an item, in pixels, holding a key."""
    item = next(item for item in descendants(window.contentItem()) if item.objectName() == name)
    first, last = (item.mapToScene(QPointF(x, 10)) for x in (start, end))
    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    steps = [(QEvent.Type.MouseButtonPress, first, left, left)]
    steps += [(QEvent.Type.MouseMove, first + (last - first) * step / 10, none, left)
              for step in range(1, 11)]
    steps.append((QEvent.Type.MouseButtonRelease, last, left, none))
    for kind, point, button, buttons in steps:
        held = key if press_key is None or kind != QEvent.Type.MouseButtonPress else press_key
        event = QMouseEvent(kind, point, window.mapToGlobal(point), button, buttons, held)
        QGuiApplication.sendEvent(window, event)
        QTest.qWait(1)
    QTest.qWait(20)


def tools(session, window):
    view = window.findChild(QObject, "timeView")
    transport = session.transport
    return view.xAt, view, lambda: (transport.selectionStart, transport.selectionEnd)


def seconds(view, pixels):
    return pixels / view.property("width") * view.property("span")


def test_selection_sticks_to_uneven_beats(song):
    client, session, window = song
    x, view, selected = tools(session, window)
    set_beats(session, [1.0, 2.013, 3.1, 4.037, 5.2, 6.0, 7.111, 8.0])
    session.transport.toggleLooping()
    slide(window, "rulerArea", x(2.013) + 6, x(5.2) - 6)
    assert client.loop == (round(2.013 * RATE), round(5.2 * RATE)), "to the exact frame"
    slide(window, "lastEdge", 6, 6 + x(7.111) - x(5.2) + 5)
    assert selected() == (2.013, 7.111)
    slide(window, "firstEdge", 6, 6 + 20)
    assert selected() == (pytest.approx(2.013 + seconds(view, 20), abs=0.03), 7.111), "too far"
    client.position = 0
    click(window, "rulerArea", (x(4.037) + 5) / view.property("width"))
    assert client.position != round(4.037 * RATE), "a click still seeks where it is"


def test_shift_places_freely(song):
    _, session, window = song
    x, view, selected = tools(session, window)
    set_beats(session, np.arange(0, 20, 2.0))
    slide(window, "rulerArea", x(4) + 5, x(8) + 5, SHIFT)
    free = seconds(view, 5)
    assert selected() == pytest.approx((4 + free, 8 + free), abs=0.02)
    slide(window, "rulerArea", x(12) + 5, x(16) + 5, NO_KEY, press_key=SHIFT)
    assert selected() == (pytest.approx(12 + free, abs=0.02), 16), "only the edge it was held for"


def test_time_marks_and_nothing(song):
    _, session, window = song
    x, view, selected = tools(session, window)
    set_beats(session, np.arange(0.3, 20, 1.1))
    button = window.findChild(QObject, "snapButton")
    assert button.property("text") == "Snap: beats"
    QTest.keyClick(window, Qt.Key.Key_G)
    assert button.property("text") == "Snap: time"
    slide(window, "rulerArea", x(4) + 5, x(8) - 5)
    assert selected() == (4, 8)
    view.zoomAt(x(4), 10)  # now a mark every 0.2 seconds
    slide(window, "rulerArea", x(4.2) + 5, x(4.8) - 5)
    assert selected() == (4.2, 4.8)
    slide(window, "rulerArea", x(4.2) + 15, x(4.8) - 15)
    away = seconds(view, 15)
    assert selected() == pytest.approx((4.2 + away, 4.8 - away), abs=0.003), "still in pixels"
    click(window, "snapButton")
    assert button.property("text") == "Snap: off"
    slide(window, "rulerArea", x(4.2) + 5, x(4.8) - 5)
    away = seconds(view, 5)
    assert selected() == pytest.approx((4.2 + away, 4.8 - away), abs=0.003)
    click(window, "snapButton")
    assert button.property("text") == "Snap: beats"


def test_bars_when_beats_are_not_drawn(song, make_file):
    _, session, window = song
    load(session.openFiles, [make_file("long.wav", 200)], session)
    wait_for(lambda: not session.rhythm.busy)
    x, view, selected = tools(session, window)
    set_beats(session, np.arange(0, 200, 0.5))
    slide(window, "rulerArea", x(40.5), x(81))
    assert selected() == (40, 82) or selected() == (40, 80)
    view.zoomAt(x(40), 10)
    slide(window, "rulerArea", x(40.5) + 2, x(43) + 2)
    assert selected() == (40.5, 43)


def test_ends_of_the_song_can_be_reached(song):
    _, session, window = song
    x, view, selected = tools(session, window)
    set_beats(session, np.linspace(0.1, 19.9, 23))  # both ends have one within reach
    positions = (session.rhythm.beats.positions / RATE).tolist()  # QML wants plain floats
    slide(window, "rulerArea", x(positions[4]), x(20) - 1)
    assert selected() == (positions[4], 20)
    session.transport.clearSelection()
    slide(window, "rulerArea", x(positions[4]), -30)
    assert selected() == (0, positions[4])
    session.transport.clearSelection()
    slide(window, "rulerArea", x(positions[4]), x(19.9) + 1)
    assert selected() == (positions[4], 19.9), "nor do they hide the beats near them"


def test_without_beats(song):
    _, session, window = song
    x, view, selected = tools(session, window)
    slide(window, "rulerArea", x(4) + 5, x(8) + 5)
    free = seconds(view, 5)
    assert selected() == pytest.approx((4 + free, 8 + free), abs=0.02)


def test_parts_stick_too(song):
    _, session, window = song
    x, view, selected = tools(session, window)
    set_beats(session, [0, 2, 4, 6, 8, 10.037, 12, 14, 16, 18])

    def times():
        [part] = session.parts.parts()
        return part.start, part.end

    session.parts.add("a", "#4f8a8b", "", 4.5, 9.3)
    QTest.qWait(20)
    width = x(9.3) - x(4.5)
    slide(window, "part0", width - 2, width - 2 + x(10.037) - x(9.3) - 5)
    assert times() == (4.5, 10.037)
    slide(window, "part0", 2, 2 + x(4) - x(4.5) + 5)
    assert times() == (4, 10.037)
    slide(window, "part0", 50, 50 + x(8) - x(4) + 5)
    assert times() == (8, pytest.approx(14.037)), "keeps its length"
    slide(window, "part0", 50, 50 + x(8) - x(4) + 5, SHIFT)
    assert times() == pytest.approx((12 + seconds(view, 5), 18.037 + seconds(view, 5)), abs=0.02)
