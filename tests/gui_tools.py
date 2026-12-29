"""What the tests of the interface share."""

import json
import time

import numpy as np
from PySide6.QtCore import QObject, QPointF, Qt
from PySide6.QtQml import QQmlEngine, QQmlExpression
from PySide6.QtTest import QTest

from kroup.audio.beats import Activation


class FakeClient:
    """Obeys commands at once, without sound."""

    def __init__(self):
        self.position = self.limited = self.underruns = self.rate = 0
        self.playing = self.counting = self.stopping = False
        self.count_position = None  # what is heard during a count-in
        self.metronome, self.count_in = (False, 1.0), (0, False)
        self.pulse = None
        self.speed = 1.0
        self.training = self.progress = None
        self.loop = self.once = None
        self.tracks = []
        self.gains = []
        self.errors = []
        self.output, self.outputs = "", []

    @property
    def heard(self):
        return self.position if self.count_position is None else self.count_position

    def set_tracks(self, tracks, rate, gains, restart=True):
        self.release([track for track in self.tracks if track not in tracks])
        self.tracks, self.rate, self.gains = list(tracks), rate, gains
        if restart:
            self.stop()

    def set_gains(self, gains):
        self.gains = gains

    def set_speed(self, speed):
        self.speed = speed
        self.training = self.progress = None

    def set_training(self, speeds, turns, stop):
        self.training, self.progress = (speeds, turns, stop), (0, turns)

    def set_loop(self, loop):
        self.loop = loop

    def set_pulse(self, pulse):
        self.pulse = pulse

    def set_metronome(self, on, gain):
        self.metronome = on, gain

    def set_count_in(self, bars, every_turn):
        self.count_in = bars, every_turn

    def pause_on(self, unit, back=None):
        self.playing, self.stopping, self.back = not self.stopping, unit, back

    def set_output(self, output):
        self.output = output

    def ask_outputs(self):
        pass

    def play_once(self, start, end):
        self.position, self.playing, self.once = start, True, (start, end)

    def play(self):
        self.playing = True

    def pause(self, back=None):
        self.playing = False
        if back is not None:
            self.position = back

    def stop(self):
        self.position, self.playing = 0, False

    def seek(self, frame):
        self.position = frame

    def poll(self):
        errors, self.errors = self.errors, []
        return errors

    def release(self, tracks):
        for track in tracks:
            track.release()

    def close(self):
        self.release(self.tracks)
        self.tracks = []


def no_beats(mono, cancelled):
    nothing = np.full(len(mono) // 441 + 1, -10.0)
    return Activation(nothing, nothing)


def wait_for(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QTest.qWait(10)


def load(action, urls, session):
    action(urls)
    assert session.loading
    wait_for(lambda: not session.loading)
    QTest.qWait(50)


def click(window, name, x=0.5):
    """Click on an item, at a fraction of its width."""
    def present():
        return window.findChild(QObject, name) or values(window, f'item => item.objectName === "{name}"')
    wait_for(present)  # a view may still be making it
    item = window.findChild(QObject, name) or find_place(window, name)
    point = item.mapToScene(QPointF(item.width() * x, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    QTest.qWait(20)
    return item


def values(window, script):
    """What a function, in JavaScript, returns for the items for which it is not false.

    It is given all the items, popups included, even those made by a Repeater or a
    view, which findChild does not see. They stay in QML: after many windows, PySide
    crashes when it makes Python objects for some of them.
    """
    script = """(function () {
        const probe = Qt.createQmlObject(
            "import QtQuick; import QtQuick.Controls.Basic;" +
            "Item { property Item popups: Overlay.overlay }",
            contentItem)
        const roots = [contentItem, probe.popups]
        probe.destroy()
        function below(item) {
            return [item].concat(...Array.from(item.children, child => below(child)))
        }
        return JSON.stringify([].concat(...roots.map(below)).map(%s).filter(Boolean))
    })()""" % script
    expression = QQmlExpression(QQmlEngine.contextForObject(window), window, script)
    result = expression.evaluate()
    assert not expression.hasError(), expression.error().toString()
    return json.loads(result[0] if isinstance(result, tuple) else result)


class Place:
    """Where an item was found, with the same methods as the item."""

    def __init__(self, window, name, x, left, top, width, height):
        self._window, self._name = window, name
        self.x, self.width, self.height = lambda: x, lambda: width, lambda: height
        self._corner = QPointF(left, top)

    def mapToScene(self, point):
        return self._corner + point

    def property(self, name):
        (value,), = values(self._window, f'item => item.objectName === "{self._name}" && [item.{name}]')
        return value


def find_place(window, name):
    found = values(window, """item => {
        if (item.objectName !== "%s")
            return null
        const corner = item.mapToItem(null, 0, 0)
        return [item.x, corner.x, corner.y, item.width, item.height]
    }""" % name)
    assert found, f"no item named {name}"
    return Place(window, name, *found[0])


def drag(window, name, start, end):
    """Drag inside an item, from and to fractions of its width."""
    item = window.findChild(QObject, name)
    button, no_key = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    # All computed first, because the item may follow the mouse.
    points = [item.mapToScene(QPointF(item.width() * (start + (end - start) * step / 10),
                                      item.height() / 2)).toPoint() for step in range(11)]
    QTest.mousePress(window, button, no_key, points[0])
    for point in points[1:]:
        QTest.mouseMove(window, point)
        QTest.qWait(1)
    QTest.mouseRelease(window, button, no_key, points[-1])
    QTest.qWait(20)


def names(session):
    return [session.tracks.data(session.tracks.index(row))
            for row in range(session.tracks.rowCount())]
