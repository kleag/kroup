"""The bar and the beat being heard."""

import numpy as np
import pytest
from PySide6.QtCore import QObject
from PySide6.QtTest import QTest

from gui_tools import values
from kroup.audio.beats import Beats
from kroup.audio.pulse import NO_PULSE, NOWHERE, Pulse
from kroup.lrc import parse_lrc
from kroup.project import LyricSheet
from test_practice import song  # noqa: F401
from test_rhythm import RATE


def pulse(count, firsts):
    """A beat every 100 frames, from 1000."""
    return Pulse.of(Beats(1000 + 100 * np.arange(count), np.array(firsts, np.int64)))


def test_place():
    found = pulse(14, [2, 5, 8, 10])  # 3 beats per bar, one bar of 2
    for position, expected in [(0, (0, 0, 3)), (999, (0, 0, 3)),
                               (1000, (0, 2, 3)), (1100, (0, 3, 3)),  # they lead to the first bar
                               (1199, (0, 3, 3)), (1200, (1, 1, 3)), (1450, (1, 3, 3)),
                               (1500, (2, 1, 3)), (1800, (3, 1, 2)), (1900, (3, 2, 2)),
                               (2000, (4, 1, 4)), (2399, (4, 4, 4)), (2400, (4, 0, 4))]:
        assert found.place(position) == expected, position


def test_unfinished_last_bar():
    assert pulse(10, [0, 4, 8]).place(1950) == (3, 2, 4)


def test_no_place_without_bars():
    assert NO_PULSE.place(0) == pulse(8, []).place(1200) == NOWHERE
    assert NO_PULSE.count_in_place(0, 100, 1) == pulse(8, []).count_in_place(0, 1200, 1) == NOWHERE


@pytest.mark.parametrize("bars", [1, 2])
@pytest.mark.parametrize("at, expected", [(1400, [1, 2, 3, 4]), (1600, [3, 4, 1, 2]),
                                          (1650, [4, 1, 2, 3])])
def test_count_in_place(at, expected, bars):
    found = pulse(20, range(0, 20, 4))
    count = found.count_in(at, bars)
    places = [found.count_in_place(click + 50, at, bars) for click, _ in count.clicks]
    assert places == [(0, beat, 4) for beat in expected * bars]
    assert found.count_in_place(count.clicks[0][0] - 10, at, bars).beat == expected[0], "not yet heard"


def shown(window):
    """The bar number, the beats and the highlighted ones."""
    number = window.findChild(QObject, "barNumber").property("text")
    beats = values(window, "item => /^beat[0-9]+$/.test(item.objectName) && [item.index + 1, item.current]")
    return number, [beat for beat, _ in beats], [beat for beat, current in beats if current]


def go(client, frame):
    client.position = frame
    QTest.qWait(80)


def test_marker_follows_the_song(song):  # noqa: F811
    client, session, window = song
    go(client, 0)
    assert window.findChild(QObject, "beatMarker").property("visible")
    assert shown(window) == ("1", [1, 2, 3, 4], [1])
    go(client, int(5.6 * RATE))
    assert shown(window) == ("3", [1, 2, 3, 4], [4])
    session.rhythm.moveFirsts(1)
    assert shown(window) == ("3", [1, 2, 3, 4], [3])
    session.rhythm.reset()
    session.rhythm.double()
    assert shown(window) == ("3", list(range(1, 9)), [7])


def test_marker_during_the_count_in(song):  # noqa: F811
    client, session, window = song
    client.position, client.playing, client.counting = 4 * RATE, True, True
    for beat in range(4):
        client.count_position = int((2.1 + beat / 2) * RATE)
        QTest.qWait(80)
        assert shown(window) == ("–", [1, 2, 3, 4], [beat + 1])
    client.counting, client.count_position = False, None
    QTest.qWait(80)
    assert shown(window) == ("3", [1, 2, 3, 4], [1])


def test_marker_of_long_bars(song):  # noqa: F811
    client, session, window = song
    beats = session.rhythm.beats
    session.rhythm._set_beats(Beats(beats.positions, np.arange(0, len(beats), 16)))
    go(client, int(3.1 * RATE))
    assert shown(window) == ("1", list(range(1, 17)), [7])
    marker = window.findChild(QObject, "beatMarker")
    assert marker.x() > 100 and marker.x() + marker.width() < window.width() - 100, "in the middle"
    session.lyrics._set_sheet(LyricSheet("", "", parse_lrc("[00:01.00]Some words")), True)
    QTest.qWait(50)
    assert shown(window) == ("1", [], []), "less room beside the lyrics"
    assert window.findChild(QObject, "crowdedBeats").property("text") == "7 / 16"
    session.rhythm._set_beats(Beats(beats.positions, np.arange(0, len(beats), 8)))
    QTest.qWait(50)
    assert shown(window) == ("1", list(range(1, 9)), [7])
    assert marker.x() + marker.width() <= 260, "left of the lyrics"


def test_marker_does_not_move_in_a_shorter_bar(song):  # noqa: F811
    client, session, window = song
    session.rhythm._set_beats(Beats(session.rhythm.beats.positions, np.array([0, 4, 6, 10, 14])))
    go(client, 0)
    marker = window.findChild(QObject, "beatMarker")
    left = marker.x()
    go(client, int(2.6 * RATE))
    assert shown(window) == ("2", [1, 2], [2]) and marker.x() == left


def test_marker_needs_bars(song):  # noqa: F811
    client, session, window = song
    session.rhythm._set_beats(Beats(session.rhythm.beats.positions, np.zeros(0, np.int64)))
    assert not window.findChild(QObject, "beatMarker").property("visible")
