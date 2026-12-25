"""The speed trainer, from the interface."""

import pytest
from PySide6.QtCore import QObject, QPointF, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, find_place, load, wait_for
from kroup.trainer import plan
from test_practice import song  # noqa: F401
from test_rhythm import RATE


@pytest.fixture
def panel(song):  # noqa: F811
    client, session, window = song
    session.transport.select(4, 8)
    click(window, "speedLabel")
    QTest.qWait(300)
    return client, session, window


def text(window, name):
    return find_place(window, name).property("text")


def status(window):
    return window.findChild(QObject, "status").property("text")


def test_plan():
    assert plan(70, 100, 10, 100) == (0.7, 0.8, 0.9, 1)
    assert plan(70, 95, 10, 100) == (0.7, 0.8, 0.9, 0.95), "the last speed is reached"
    assert plan(80, 80, 5, 100) == (0.8,)
    assert plan(100, 121, 10, 120.7) == (0.8285, 0.9114, 0.9942, 1), "exactly normal"
    assert plan(10, 300, 200, 100) == (0.25, 1.25, 1.25)


def test_train_in_percent(panel):
    client, session, window = panel
    click(window, "firstMore")
    click(window, "lastLess")
    click(window, "stepMore")
    click(window, "turnsMore")
    assert [text(window, name + "Value") for name in ("first", "last", "step", "turns")] == [
        "71%", "99%", "6%", "3 turns"]
    click(window, "trainerButton")
    assert client.training == ((0.71, 0.77, 0.83, 0.89, 0.95, 0.99), 3, False)
    assert client.loop == (4 * RATE, 8 * RATE) and client.position == 4 * RATE
    assert text(window, "speedLabel") == "71%" and status(window) == "Faster in 3 turns"
    client.progress = 1, 1
    wait_for(lambda: status(window) == "Faster after this turn")
    assert text(window, "speedLabel") == "77%" and session.rhythm.tempo == pytest.approx(92.4)
    client.progress = 5, 0
    wait_for(lambda: status(window) == "Final speed")
    click(window, "firstMore")
    assert text(window, "firstValue") == "71%", "locked"
    click(window, "trainerButton")
    assert client.training is None and client.speed == session.transport.speed == 1
    assert status(window) == ""


def test_train_in_tempo(panel):
    client, session, window = panel
    click(window, "inTempo")
    assert [text(window, name + "Value") for name in ("first", "last", "step")] == [
        "84 BPM", "120 BPM", "6 BPM"]
    for _ in range(4):
        click(window, "firstMore")
        click(window, "stepMore")
    click(window, "trainerButton")
    assert client.training == (tuple(round(tempo / 120, 4) for tempo in (88, 98, 108, 118, 120)),
                               2, False)


def test_stop_at_the_end(panel):
    client, session, window = panel
    session.transport.setSpeed(0.6)
    click(window, "stopAtEnd")
    click(window, "trainerButton")
    assert client.training[2]
    client.progress = 6, 2
    wait_for(lambda: status(window) == "Stops in 2 turns")
    client.progress = 6, 1
    wait_for(lambda: status(window) == "Stops after this turn")
    client.progress = 7, 0
    wait_for(lambda: not session.trainer.running)
    assert client.speed == session.transport.speed == 0.6


def test_the_first_speed_is_never_above_the_last(panel):
    client, session, window = panel
    session.trainer.add("first", 45)
    assert (session.trainer.first, session.trainer.last) == (115, 115)
    session.trainer.add("last", -200)
    assert (session.trainer.first, session.trainer.last) == (25, 25), "the slowest"
    session.trainer.add("step", -50)
    session.trainer.add("turns", -50)
    assert (session.trainer.step, session.trainer.turns) == (1, 1)


@pytest.mark.parametrize("action, speed", [
    (lambda session: session.transport.setSpeed(0.5), 0.5),
    (lambda session: session.transport.setSpeed(1), 1),
    (lambda session: session.transport.toggleLooping(), 1),
    (lambda session: session.cutSelection(), 1)])
def test_what_ends_the_training(panel, action, speed):
    client, session, window = panel
    session.trainer.toggle()
    action(session)
    assert not session.trainer.running and client.training is None
    assert client.speed == session.transport.speed == speed


def test_another_selection_or_track_does_not_end_the_training(panel, make_file):
    client, session, window = panel
    session.trainer.toggle()
    session.transport.select(4, 9)
    session.transport.clearSelection()
    load(session.addFiles, [make_file("b.wav", 20)], session)
    assert session.trainer.running and client.training
    load(session.openFiles, [make_file("c.wav", 20)], session)
    assert not session.trainer.running and client.speed == 1


def test_training_does_not_change_the_project(panel, tmp_path):
    client, session, window = panel
    session.transport.setSpeed(0.9)
    url = QUrl.fromLocalFile(str(tmp_path / "a.kroup"))
    session.saveAs(url)
    session.trainer.toggle()
    client.progress = 1, 1
    wait_for(lambda: session.transport.speed == 0.75)
    assert not session.modified
    session.save()
    load(session.openFiles, [url], session)
    assert session.transport.speed == 0.9 and not session.trainer.running


def test_tempo_needs_the_beats(gui, make_file):
    client, session, window = gui
    session.trainer.toggle()
    assert not session.trainer.running, "nothing to play"
    load(session.openFiles, [make_file("a.wav", 20)], session)
    session.trainer.setInTempo(True)
    assert not session.trainer.inTempo and session.trainer.first == 70


def test_the_panel_fits_in_the_smallest_window(panel):
    client, session, window = panel
    window.setHeight(window.minimumHeight())

    def bottom():
        last = find_place(window, "stopAtEnd")
        return last.mapToScene(QPointF(0, last.height())).y()
    wait_for(lambda: window.height() == window.minimumHeight() and bottom() < window.height())
    session.trainer.toggle()
    status = window.findChild(QObject, "status")
    wait_for(lambda: status.property("text") and not status.property("truncated"))
