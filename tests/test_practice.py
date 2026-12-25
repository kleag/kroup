"""Playing in rhythm, from the interface."""

import numpy as np
import pytest
from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, load, wait_for
from kroup.audio.beats import NO_BEATS, Activation
from test_rhythm import RATE, every_half_second

CTRL, ALT, SHIFT = (Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.AltModifier,
                    Qt.KeyboardModifier.ShiftModifier)
LEFT, RIGHT = Qt.Key.Key_Left, Qt.Key.Key_Right


@pytest.fixture
def song(gui, make_file):
    """20 s, a beat every half second, a bar every 2 seconds."""
    client, session, window = gui
    session.rhythm._detect = every_half_second
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    return client, session, window


def press(window, key, modifiers=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(window, key, modifiers)


def selection(session):
    chosen = session.transport.selection
    return chosen and (chosen[0] / RATE, chosen[1] / RATE)


def later(session):
    """As if the last move was long ago."""
    session.practice._forget_target()


def test_the_engine_knows_the_beats(song):
    client, session, window = song
    assert client.pulse.positions is session.rhythm.beats.positions
    session.rhythm.double()
    assert client.pulse.positions is session.rhythm.beats.positions


def test_move_by_beat_and_bar(song):
    client, session, window = song
    for key, modifier, expected in [(RIGHT, CTRL, 0.5), (RIGHT, CTRL, 1), (RIGHT, ALT, 2),
                                    (RIGHT, ALT, 4), (LEFT, CTRL, 3.5), (LEFT, ALT, 2),
                                    (LEFT, ALT, 0), (LEFT, ALT, 0)]:
        press(window, key, modifier)
        assert client.position == expected * RATE
        later(session)
    client.position = 19.9 * RATE
    press(window, RIGHT, ALT)
    assert client.position == 20 * RATE, "the end"


def test_move_while_playing(song):
    client, session, window = song
    client.playing = True
    client.position = 4.1 * RATE
    session.practice.move(-1, "beat")
    assert client.position == 3.5 * RATE, "4 has just been heard"
    client.position = 3.4 * RATE  # what is heard is late
    session.practice.move(1, "beat")
    assert client.position == 4 * RATE, "moves add up"
    later(session)
    client.position = 4.4 * RATE
    session.practice.move(-1, "beat")
    assert client.position == 4 * RATE


def test_select_whole_bars(song):
    client, session, window = song
    client.position = 5 * RATE
    press(window, Qt.Key.Key_B)
    assert selection(session) == (4, 6)
    session.transport.select(3.2, 10.8)
    press(window, Qt.Key.Key_B)
    assert selection(session) == (4, 10)
    session.transport.select(4.1, 4.3)
    press(window, Qt.Key.Key_B)
    assert selection(session) == (4, 6), "at least one"
    session.transport.clearSelection()
    client.position = 20 * RATE
    press(window, Qt.Key.Key_B)
    assert selection(session) == (18, 20), "the last bar"


def test_resize_the_selection(song):
    client, session, window = song
    client.position = 4.6 * RATE
    press(window, LEFT, CTRL | SHIFT)
    assert not selection(session)
    for key, modifier, end in [(RIGHT, CTRL, 5), (RIGHT, CTRL, 5.5), (RIGHT, ALT, 6), (RIGHT, ALT, 8),
                               (LEFT, CTRL, 7.5), (LEFT, ALT, 6), (LEFT, ALT, 6),
                               (LEFT, CTRL, 5.5), (LEFT, CTRL, 5), (LEFT, CTRL, 5)]:
        press(window, key, modifier | SHIFT)
        assert selection(session) == (4.5, end)
    session.transport.select(16, 18.5)
    for _ in range(3):
        press(window, RIGHT, ALT | SHIFT)
    assert selection(session) == (16, 20), "not beyond the end"


def test_without_beats(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 20)], session)
    wait_for(lambda: not session.rhythm.busy)
    assert len(session.rhythm.beats) == len(NO_BEATS)
    client.position = 5 * RATE
    for key in (LEFT, RIGHT):
        for modifiers in (CTRL, ALT, CTRL | SHIFT, ALT | SHIFT):
            press(window, key, modifiers)
    press(window, Qt.Key.Key_B)
    session.practice.setTempo(100)
    assert client.position == 5 * RATE and not selection(session)
    assert session.transport.speed == 1


def test_tempo(song):
    client, session, window = song
    click(window, "practiceButton")
    QTest.qWait(300)
    field = window.findChild(QObject, "tempoField")
    assert field.property("text") == "120"
    click(window, "slowerButton")
    assert field.property("text") == "119"
    assert session.transport.speed == pytest.approx(119 / 120, abs=1e-4), "not a whole percentage"
    click(window, "fasterButton")
    assert session.transport.speed == 1
    click(window, "tempoField")
    for key in "90":
        QTest.keyClick(window, key)
    QTest.keyClick(window, Qt.Key.Key_Return)
    assert session.transport.speed == 0.75
    assert window.findChild(QObject, "speedLabel").property("text") == "75%"
    press(window, Qt.Key.Key_Space)
    assert client.playing, "the keyboard is back to the window"
    session.transport.setSpeed(0.5)
    assert field.property("text") == "60"
    session.practice.setTempo(500)
    assert session.transport.speed == 1.25


def test_the_exact_speed_is_saved(song, make_file, tmp_path):
    client, session, window = song
    session.practice.setTempo(100)
    speed = session.transport.speed
    url = QUrl.fromLocalFile(str(tmp_path / "a.kroup"))
    session.saveAs(url)
    session.transport.setSpeed(1)
    session.save()
    session.practice.setTempo(100)
    session.save()
    load(session.openFiles, [make_file("b.wav", 5)], session)
    session.transport.setSpeed(1)
    load(session.openFiles, [url], session)
    assert session.transport.speed == speed != 0.83 and not session.modified


def test_one_bar_is_counted_by_default(gui):
    client, session, window = gui
    assert session.practice.countIn == 1 and client.count_in == (1, False)


def test_the_count_in_can_be_removed_without_beats(gui, make_file):
    client, session, window = gui
    session.rhythm._detect = lambda *_: Activation(*np.full((2, 101), -8.0))
    load(session.openFiles, [make_file("a.wav", 2)], session)
    wait_for(lambda: not session.rhythm.busy)
    assert not session.rhythm.found
    click(window, "practiceButton")
    QTest.qWait(300)
    click(window, "countIn0")
    assert client.count_in == (0, False)


def test_options(song):
    client, session, window = song
    click(window, "practiceButton")
    QTest.qWait(300)
    click(window, "metronomeButton")
    assert client.metronome == (True, 1.0)
    click(window, "clickSlider", 0.05)
    assert client.metronome[0] and client.metronome[1] < 0.1
    press(window, Qt.Key.Key_K)
    assert not client.metronome[0]
    click(window, "countIn2")
    assert client.count_in == (2, False)
    click(window, "countTurnsButton")
    assert client.count_in == (2, True)
    client.position = 5 * RATE
    click(window, "selectBarsButton")
    click(window, "longerbeat")
    click(window, "longerbar")
    assert selection(session) == (4, 8)
    click(window, "shorterbar")
    click(window, "shorterbeat")
    assert selection(session) == (4, 5.5)
    click(window, "tempoButton")
    wait_for(lambda: not window.findChild(QObject, "practicePanel").property("visible"))
    assert window.findChild(QObject, "beatPanel").property("visible"), "one at a time"


def test_pause_on_a_beat(song):
    client, session, window = song
    status = window.findChild(QObject, "status")
    press(window, Qt.Key.Key_Space)
    press(window, Qt.Key.Key_Space)
    assert not client.playing and not client.stopping, "at once by default"
    click(window, "practiceButton")
    QTest.qWait(300)
    click(window, "stopOnbar")
    press(window, Qt.Key.Key_Space)
    press(window, Qt.Key.Key_Space)
    assert client.playing and client.stopping == "bar"
    client.stopping = True
    wait_for(lambda: status.property("text") == "Pausing on the beat")
    press(window, Qt.Key.Key_Space)
    assert not client.playing


def test_count_in_is_shown(song):
    client, session, window = song
    client.playing = client.counting = True
    wait_for(lambda: window.findChild(QObject, "status").property("text") == "Count-in")


@pytest.mark.parametrize("elsewhere", ["seekArea", "rulerArea", "fasterButton", "speedSlider"])
def test_the_tempo_field_gives_the_keyboard_back(song, elsewhere):
    client, session, window = song
    session.transport.setSpeed(0.5)
    click(window, "practiceButton")
    QTest.qWait(300)
    field = click(window, "tempoField")
    assert field.property("activeFocus")
    click(window, elsewhere, 0.1 if elsewhere != "fasterButton" else 0.5)
    press(window, Qt.Key.Key_Space)
    assert client.playing
    assert field.property("text") == str(round(session.rhythm.tempo))
