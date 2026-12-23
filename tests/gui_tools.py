"""What the tests of the interface share."""

import time

import numpy as np
from PySide6.QtCore import QObject, QPointF, Qt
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
    item = window.findChild(QObject, name) or next(
        child for child in descendants(window.contentItem()) if child.objectName() == name)
    point = item.mapToScene(QPointF(item.width() * x, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    QTest.qWait(20)
    return item


def descendants(item):
    for child in item.childItems():
        yield child
        yield from descendants(child)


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
