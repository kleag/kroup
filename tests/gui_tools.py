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
        self.metronome, self.count_in = (False, 1.0), (0, False)
        self.pulse = None
        self.loop = self.once = None
        self.tracks = []
        self.gains = []
        self.errors = []

    def set_tracks(self, tracks, rate, gains, restart=True):
        self.release([track for track in self.tracks if track not in tracks])
        self.tracks, self.rate, self.gains = list(tracks), rate, gains
        if restart:
            self.stop()

    def set_gains(self, gains):
        self.gains = gains

    def set_speed(self, speed):
        self.speed = speed

    def set_loop(self, loop):
        self.loop = loop

    def set_pulse(self, pulse):
        self.pulse = pulse

    def set_metronome(self, on, gain):
        self.metronome = on, gain

    def set_count_in(self, bars, every_turn):
        self.count_in = bars, every_turn

    def pause_on(self, unit):
        self.playing, self.stopping = not self.stopping, unit

    def play_once(self, start, end):
        self.position, self.playing, self.once = start, True, (start, end)

    def play(self):
        self.playing = True

    def pause(self):
        self.playing = False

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
    item = window.findChild(QObject, name) or find_item(window, name)
    point = item.mapToScene(QPointF(item.width() * x, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    QTest.qWait(20)
    return item


def evaluate(window, script):
    """Run a script that can use items(): all the items, popups included.

    Going through the items in Python crashes sometimes: PySide makes an object for
    each of them, even those that Qt is about to delete.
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
        const items = () => [].concat(...roots.map(below))
        return %s
    })()""" % script
    expression = QQmlExpression(QQmlEngine.contextForObject(window), window, script)
    result = expression.evaluate()
    assert not expression.hasError(), expression.error().toString()
    return result[0] if isinstance(result, tuple) else result


def find_item(window, name):
    """Find an item, even made by a Repeater or a view, which findChild does not see."""
    item = evaluate(window, f'items().find(item => item.objectName === "{name}") ?? null')
    assert item, f"no item named {name}"
    return item


def values(window, script):
    """What a function, in JavaScript, returns for the items for which it is not false."""
    return json.loads(evaluate(window, f"JSON.stringify(items().map({script}).filter(Boolean))"))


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
