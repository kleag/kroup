"""The speed trainer: a loop goes a little faster every few turns."""

from PySide6.QtCore import Property, QObject, Signal, Slot

from kroup.transport import MAX_SPEED, MIN_SPEED

MAX_STEP = 0.5
MAX_TURNS = 99


def to_speed(value, normal):
    """The speed for a percentage or a tempo, given the one of the normal speed."""
    speed = 1.0 if value == round(normal) else round(value / normal, 4)
    return min(max(speed, MIN_SPEED), MAX_SPEED)


def plan(first, last, step, normal):
    """The speeds from the first value to the last one, which is always reached."""
    return tuple(to_speed(value, normal) for value in [*range(first, last, step), last])


class Trainer(QObject):
    """What was chosen is kept as speeds, and shown as whole percentages or tempos."""

    changed = Signal()

    def __init__(self, transport, rhythm, parent=None):
        super().__init__(parent)
        self._transport = transport
        self._rhythm = rhythm
        self._values = {"first": 0.7, "last": 1.0, "step": 0.05}
        self._turns = 2
        self._stop = False
        self._in_tempo = False
        self._last_step = 0  # index of the last speed of the training
        self._tempo = 0.0  # of what is looped, at normal speed
        transport.trainingChanged.connect(self.changed)
        transport.loopChanged.connect(self._update_tempo)
        rhythm.changed.connect(self._update_tempo)

    def _update_tempo(self):
        tempo = self._rhythm.usual_tempo(self._transport.selection)
        if tempo != self._tempo:
            self._tempo = tempo
            self.changed.emit()

    @property
    def _normal(self):
        return self._tempo if self.inTempo else 100

    def _shown(self, name):
        return max(round(self._values[name] * self._normal), 1)

    @Property(bool, notify=changed)
    def tempoKnown(self):
        return self._tempo > 0

    @Property(bool, notify=changed)
    def inTempo(self):
        """Whether the values are in beats per minute, rather than percentages."""
        return self._in_tempo and self._tempo > 0

    @Slot(bool)
    def setInTempo(self, on):
        if not self.running:
            self._in_tempo = on
            self.changed.emit()

    @Property(int, notify=changed)
    def first(self):
        return self._shown("first")

    @Property(int, notify=changed)
    def last(self):
        return self._shown("last")

    @Property(int, notify=changed)
    def step(self):
        return self._shown("step")

    @Property(int, notify=changed)
    def turns(self):
        """How many turns to play at each speed."""
        return self._turns

    @Slot(str, int)
    def add(self, name, change):
        """Change "first", "last", "step" or "turns". The first speed is never above the last one."""
        if self.running:
            return
        if name == "turns":
            self._turns = min(max(self._turns + change, 1), MAX_TURNS)
        else:
            value = max(self._shown(name) + change, 1)
            if name == "step":
                self._values[name] = min(value / self._normal, MAX_STEP)
            else:
                speed = self._values[name] = to_speed(value, self._normal)
                if name == "first":
                    self._values["last"] = max(speed, self._values["last"])
                else:
                    self._values["first"] = min(speed, self._values["first"])
        self.changed.emit()

    @Property(bool, notify=changed)
    def stopAtEnd(self):
        """Whether to stop after the turns at the last speed, or go on."""
        return self._stop

    @Slot(bool)
    def setStopAtEnd(self, on):
        if not self.running:
            self._stop = on
            self.changed.emit()

    @Property(bool, notify=changed)
    def running(self):
        return self._transport.training is not None

    @Slot()
    def toggle(self):
        """Start from the first speed, or go back to the speed there was before."""
        if self.running:
            self._transport.end_training()
            return
        speeds = plan(self.first, self.last, self.step, self._normal)
        self._last_step = len(speeds) - 1
        self._transport.train(speeds, self._turns, self._stop)

    @Property(str, notify=changed)
    def progress(self):
        """What comes next, empty if not running."""
        if not self.running:
            return ""
        step, turns = self._transport.training
        if not turns:
            return self.tr("Final speed")
        ends = step == self._last_step
        if turns == 1:
            return self.tr("Stops after this turn") if ends else self.tr("Faster after this turn")
        return (self.tr("Stops in {} turns") if ends else self.tr("Faster in {} turns")).format(turns)
