"""Playback state and commands for the interface. Times are song seconds."""

import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

REFRESH_MS = 33
MIN_SPEED, MAX_SPEED = 0.25, 1.25
LIMITED_SECONDS = 1.0  # how long the "too loud" light stays on


class Transport(QObject):
    changed = Signal()
    songChanged = Signal()
    speedChanged = Signal()
    error = Signal(str)

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self._client = client
        self._rate = 1
        self._frames = 0
        self._speed = 1.0
        self._limited_count = 0
        self._limited_at = None
        self._state = (0.0, False, False, 0)
        self._timer = QTimer(self, interval=REFRESH_MS)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def set_song(self, frames, rate):
        self._frames, self._rate = frames, rate
        self.songChanged.emit()

    def refresh(self):
        for message in self._client.poll():
            self.error.emit(message)
        count, now = self._client.limited, time.monotonic()
        if count > self._limited_count:
            self._limited_at = now
        self._limited_count = count
        limited = (self._limited_at is not None
                   and now - self._limited_at < LIMITED_SECONDS)
        position = min(self._client.position, self._frames) / self._rate
        state = (position, self._client.playing, limited, self._client.underruns)
        if state != self._state:
            self._state = state
            self.changed.emit()

    @Property(float, notify=changed)
    def position(self):
        return self._state[0]

    @Property(bool, notify=changed)
    def playing(self):
        return self._state[1]

    @Property(bool, notify=changed)
    def limited(self):
        return self._state[2]

    @Property(int, notify=changed)
    def underruns(self):
        return self._state[3]

    @Property(float, notify=songChanged)
    def duration(self):
        return self._frames / self._rate

    @Property(float, constant=True)
    def minimumSpeed(self):
        return MIN_SPEED

    @Property(float, constant=True)
    def maximumSpeed(self):
        return MAX_SPEED

    @Property(float, notify=speedChanged)
    def speed(self):
        return self._speed

    @Slot(float)
    def setSpeed(self, speed):
        """Change the speed, to a whole percentage. The pitch does not change."""
        speed = min(max(round(speed, 2), MIN_SPEED), MAX_SPEED)
        if speed != self._speed:
            self._speed = speed
            self._client.set_speed(speed)
            self.speedChanged.emit()

    @Slot()
    def toggle(self):
        if self._client.playing:
            self._client.pause()
        else:
            self._client.play()

    @Slot()
    def stop(self):
        self._client.stop()

    @Slot(float)
    def seek(self, seconds):
        seconds = min(max(seconds, 0.0), self.duration)
        self._client.seek(round(seconds * self._rate))
