"""Playing in rhythm, for the interface: moves, selections, click and tempo."""

import time

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot

ON_LINE = 0.01  # seconds; a position this close to a beat is on it
JUST_PASSED = 0.25  # seconds; going back while playing skips a beat this recent
HURRY = 0.4  # seconds; moves closer than this add up, whatever is heard meanwhile
MAX_COUNT_IN = 2  # bars


class Practice(QObject):
    changed = Signal()

    def __init__(self, client, transport, rhythm, parent=None):
        super().__init__(parent)
        self._client = client
        self._transport = transport
        self._rhythm = rhythm
        self._metronome = False
        self._click_gain = 1.0
        self._count_in = 1  # time to put the hands on the guitar
        self._count_turns = False
        client.set_count_in(self._count_in, self._count_turns)
        self._target = None  # (frame, when) of the last move
        transport.songChanged.connect(self._forget_target)

    # The click and the count-in

    @Property(bool, notify=changed)
    def metronome(self):
        return self._metronome

    @Property(float, notify=changed)
    def clickGain(self):
        """The volume of the metronome and of the count-in."""
        return self._click_gain

    @Property(int, notify=changed)
    def countIn(self):
        """How many bars to count before playing."""
        return self._count_in

    @Property(bool, notify=changed)
    def countTurns(self):
        """Whether to count before each turn of a loop too."""
        return self._count_turns

    @Slot()
    def toggleMetronome(self):
        self._metronome = not self._metronome
        self._set_metronome()

    @Slot(float)
    def setClickGain(self, gain):
        self._click_gain = gain
        self._set_metronome()

    def _set_metronome(self):
        self._client.set_metronome(self._metronome, self._click_gain)
        self.changed.emit()

    @Slot(int)
    def setCountIn(self, bars):
        self._count_in = min(max(bars, 0), MAX_COUNT_IN)
        self._set_count_in()

    @Slot()
    def toggleCountTurns(self):
        self._count_turns = not self._count_turns
        self._set_count_in()

    def _set_count_in(self):
        self._client.set_count_in(self._count_in, self._count_turns)
        self.changed.emit()

    # The speed

    @Slot(int)
    def setTempo(self, tempo):
        """Change the speed to hear this tempo, in beats per minute, at the playhead."""
        speed = self._transport.speed
        original = self._rhythm.tempo / speed
        if original and tempo > 0:
            self._transport.setExactSpeed(
                1.0 if tempo == round(original) else tempo / original)

    # Moves

    def _forget_target(self):
        self._target = None

    def _lines(self, unit):
        """The beats or the starts of bars, with the end of the last one, in frames."""
        beats, frames = self._rhythm.beats, self._transport.frames
        if len(beats) < 2:
            return np.zeros(0, np.int64)
        period = self._rhythm.pulse.period(len(beats))
        if unit == "bar" and len(beats.firsts):
            last = beats.firsts[-1] + self._rhythm.pulse.bar
            lines = beats.positions[beats.firsts]
        else:
            last = len(beats)
            lines = beats.positions
        beyond = last - len(beats) + 1
        end = beats.positions[-1] + beyond * period if beyond > 0 else beats.positions[last]
        end = min(round(end), frames)
        lines = lines[lines < frames]
        return np.append(lines, end) if len(lines) and end > lines[-1] else lines

    @Slot(int, str, result=float)
    def move(self, step, unit):
        """Go to the next (1) or previous (-1) "beat" or "bar".

        Return where, in seconds, or -1 without beats.
        """
        lines = self._lines(unit)
        if not len(lines):
            return -1.0
        rate, now = self._transport.rate, time.monotonic()
        position, margin = self._client.position, ON_LINE * rate
        if self._target and now - self._target[1] < HURRY:
            position = self._target[0]
        elif step < 0 and self._client.playing:
            index = np.searchsorted(self._rhythm.beats.positions, position, "right") - 1
            margin = max(margin, min(JUST_PASSED * self._transport.speed * rate,
                                     self._rhythm.pulse.period(index) / 2))
        if step > 0:
            index = np.searchsorted(lines, position + margin, "right")
            target = int(lines[index]) if index < len(lines) else self._transport.frames
        else:
            index = np.searchsorted(lines, position - margin) - 1
            target = int(lines[index]) if index >= 0 else 0
        self._target = (target, now)
        self._client.seek(target)
        return target / rate

    # The selection

    @Slot()
    def selectBars(self):
        """Select the bar at the playhead, or move the edges of the selection to bars."""
        lines = self._lines("bar")
        if len(lines) < 2:
            return
        selection = self._transport.selection
        if selection:
            first, last = (int(np.abs(lines - edge).argmin()) for edge in selection)
        else:
            margin = ON_LINE * self._transport.rate
            first = int(np.searchsorted(lines, self._client.position + margin, "right")) - 1
            last = 0
        first = min(max(first, 0), len(lines) - 2)
        last = max(last, first + 1)
        self._transport.select_frames(int(lines[first]), int(lines[last]))

    @Slot(int, str)
    def resizeSelection(self, step, unit):
        """Move the end of the selection by a "beat" or a "bar", at least a beat after its start.

        Without a selection, start one at the playhead.
        """
        lines = self._lines(unit)
        if not len(lines):
            return
        margin = ON_LINE * self._transport.rate
        if self._transport.selection:
            start, end = self._transport.selection
        elif step > 0:
            first = np.searchsorted(lines, self._client.position + margin, "right") - 1
            start = end = int(lines[max(first, 0)])
        else:
            return
        if step > 0:
            index = np.searchsorted(lines, end + margin, "right")
        else:
            index = np.searchsorted(lines, end - margin) - 1
        if 0 <= index < len(lines) and lines[index] > start + margin:
            self._transport.select_frames(start, int(lines[index]))
