"""Playback state and commands for the interface. Times are song seconds."""

import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from kroup.i18n import translated

REFRESH_MS = 33
MIN_SPEED, MAX_SPEED = 0.25, 1.25
MIN_SELECTION = 0.05  # seconds
STOP_UNITS = "", "beat", "bar"
LIMITED_SECONDS = 1.0  # how long the "too loud" light stays on


class Transport(QObject):
    changed = Signal()
    songChanged = Signal()
    speedChanged = Signal()
    loopChanged = Signal()
    stopOnChanged = Signal()
    trainingChanged = Signal()
    returned = Signal(float)  # paused, and back at the start of a part or of the song
    error = Signal(str)
    outputsFound = Signal(list)  # (identifier, name) of the audio outputs

    def __init__(self, client, parts, settings, parent=None):
        super().__init__(parent)
        self._client = client
        self._parts = parts
        self._settings = settings
        self._back = None  # the frame to be at once paused, until it is
        self._rate = 1
        self._frames = 0
        self._speed = 1.0  # as chosen
        self._training = ()  # speeds to go through instead
        self._progress = None  # see EngineClient.progress
        self._stop_on = ""
        self._selection = None  # (start, end) in frames
        self._looping = False
        self._loop = None  # what the client was told
        self._limited_count = 0
        self._limited_at = None
        self._outputs = []
        self._state = (0.0, False, False, 0, False, False, 0)
        self._timer = QTimer(self, interval=REFRESH_MS)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def set_song(self, frames, rate, keep_selection=False):
        self._frames, self._rate = frames, rate
        if keep_selection and self._selection:  # the song may be shorter
            self._selection = self._long_enough(*(min(frame, frames) for frame in self._selection))
        if not keep_selection:
            self._selection = None
            self.end_training()
        self.songChanged.emit()
        self._update_loop()

    def _update_loop(self):
        """Loop the selection, or the whole song without one."""
        loop = (self._selection or (0, self._frames)) if self._looping else None
        if not self._frames:
            loop = None
        if loop != self._loop:
            self._loop = loop
            self._client.set_loop(loop)
        if not loop:
            self.end_training()
        self.loopChanged.emit()

    def refresh(self):
        for message in self._client.poll():
            self.error.emit(translated(message))
        if self._client.outputs != self._outputs:
            self._outputs = self._client.outputs
            self.outputsFound.emit(self._outputs)
        count, now = self._client.limited, time.monotonic()
        if count > self._limited_count:
            self._limited_at = now
        self._limited_count = count
        limited = (self._limited_at is not None
                   and now - self._limited_at < LIMITED_SECONDS)
        position = min(self._client.position, self._frames) / self._rate
        state = (position, self._client.playing, limited, self._client.underruns,
                 self._client.counting, self._client.stopping,
                 self._client.heard)  # which moves during a count-in, unlike the position
        if state != self._state:
            self._state = state
            self.changed.emit()
        if self._training and self._client.progress != self._progress:
            self._follow_training()
        if self._back is not None and not self._client.playing and self._client.position == self._back:
            back, self._back = self._back, None
            self.returned.emit(back / self._rate)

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

    @Property(bool, notify=changed)
    def counting(self):
        """Whether a count-in is being heard."""
        return self._state[4]

    @Property(bool, notify=changed)
    def stopping(self):
        """Whether playback is about to pause on a beat."""
        return self._state[5]

    @property
    def frames(self):
        return self._frames

    @property
    def rate(self):
        return self._rate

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
        """The speed now, whether it was chosen or comes from the training."""
        return self._training[self._progress[0]] if self._training else self._speed

    @property
    def chosen_speed(self):
        """The speed without the training, which comes back after it."""
        return self._speed

    @Slot(float)
    def setSpeed(self, speed):
        """Change the speed, to a whole percentage. The pitch does not change. This ends the training."""
        self.setExactSpeed(round(speed, 2))

    def setExactSpeed(self, speed):
        speed = min(max(round(speed, 4), MIN_SPEED), MAX_SPEED)
        if speed != self._speed or self._training:
            trained, self._training, self._progress = bool(self._training), (), None
            self._speed = speed
            self._client.set_speed(speed)
            self.speedChanged.emit()
            if trained:
                self.trainingChanged.emit()

    @property
    def training(self):
        """(index of the speed, turns left before the next one, or before the end), or None."""
        return self._progress

    def train(self, speeds, turns, stop):
        """Loop from the start of the part, going through these speeds, each for some turns.

        Then stop, or go on at the last one.
        """
        if not self._frames:
            return
        if not self._looping:
            self.toggleLooping()
        self._training = tuple(speeds)
        self._client.set_training(self._training, turns, stop)
        self._client.seek(self._loop[0])
        self._follow_training()

    def end_training(self):
        if self._training:
            self.setExactSpeed(self._speed)

    def _follow_training(self):
        progress = self._client.progress
        if progress[0] == len(self._training):  # it has stopped
            self.end_training()
            return
        self._progress = progress
        self.speedChanged.emit()
        self.trainingChanged.emit()

    @Property(bool, notify=loopChanged)
    def looping(self):
        return self._looping

    @Property(bool, notify=loopChanged)
    def hasSelection(self):
        return self._selection is not None

    @Property(float, notify=loopChanged)
    def selectionStart(self):
        return self._selection[0] / self._rate if self._selection else 0.0

    @Property(float, notify=loopChanged)
    def selectionEnd(self):
        return self._selection[1] / self._rate if self._selection else 0.0

    @Slot(float, float)
    def select(self, first, last):
        """Select the part between two times, in any order. Nothing if too short."""
        start, end = (min(max(round(seconds * self._rate), 0), self._frames)
                      for seconds in sorted((first, last)))
        self.select_frames(start, end)

    @property
    def selection(self):
        """(start, end) in frames, or None."""
        return self._selection

    def select_frames(self, start, end):
        self._selection = self._long_enough(start, end)
        self._update_loop()

    def _long_enough(self, start, end):
        """This selection, None if it is too short."""
        return (start, end) if end - start >= MIN_SELECTION * self._rate else None

    @Slot()
    def clearSelection(self):
        self._selection = None
        self._update_loop()

    @Slot()
    def toggleLooping(self):
        self._looping = not self._looping
        self._update_loop()

    @Slot()
    def playSelection(self):
        """Play the selection once, even when looping."""
        if self._selection:
            self._client.play_once(*self._selection)

    @Property(str, notify=stopOnChanged)
    def stopOn(self):
        """What to wait for when pausing: "beat", "bar", or nothing."""
        return self._stop_on

    @Slot(str)
    def setStopOn(self, unit):
        if unit in STOP_UNITS and unit != self._stop_on:
            self._stop_on = unit
            self.stopOnChanged.emit()

    @Slot()
    def toggle(self):
        """Play or pause. While waiting for a beat to pause on, pause at once.

        Pausing may go back to the start of the part, depending on the settings.
        """
        if not self._client.playing:
            self._back = None
            self._client.play()
            return
        if not self._client.stopping:  # otherwise the first request holds
            self._back = self._return_frame() if self._settings.returnOnPause else None
        if self._stop_on:
            self._client.pause_on(self._stop_on, self._back)
        else:
            self._client.pause(self._back)

    def _return_frame(self):
        """The start of the part being heard, or of the song, but not before that of the loop."""
        position = self._client.position
        start = self._parts.start_at(position, self._rate)
        if self._loop and self._loop[0] <= position < self._loop[1]:
            start = max(start, self._loop[0])
        return start

    @Slot()
    def stop(self):
        self._client.stop()

    @Slot(float)
    def seek(self, seconds):
        seconds = min(max(seconds, 0.0), self.duration)
        self._client.seek(round(seconds * self._rate))
