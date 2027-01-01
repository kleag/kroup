"""The beats of the open song for the interface: finds, corrects and taps them."""

import time

import numpy as np
from PySide6.QtCore import Property, QObject, QThread, QTimer, Signal, Slot

from kroup.audio.beat_detector import Cancelled
from kroup.audio.beats import FPS, NO_BEATS, Activation, Beats, find_beats, follow_taps
from kroup.audio.pulse import NO_PULSE, NOWHERE, Pulse
from kroup.beat_grid import snap_targets
from kroup.project import SavedBeats

MIN_PERIOD, MAX_PERIOD = 0.1, 4.0  # seconds; no correction goes beyond
MIN_TAPS = 4
MIN_TAP_PERIOD = 0.15  # song seconds
MAX_TAP_PERIOD = 3.0
TAPPED_AFTER = 2.5  # how many beats without a tap end the tapping


class DetectThread(QThread):
    def __init__(self, tracks, detect, parent=None):
        super().__init__(parent)
        self.tracks = tracks
        self._sounds = [track.mono for track in tracks]
        self._detect = detect
        self.activation = None
        self.error = ""

    def run(self):
        try:
            mix = np.zeros(max(map(len, self._sounds)), np.float32)
            for sound in self._sounds:
                mix[:len(sound)] += sound
            self.activation = self._detect(mix, self.isInterruptionRequested)
        except Cancelled:
            pass
        except Exception as error:  # the song can still be played
            self.error = self.tr("The beats cannot be found ({})").format(error)


class Rhythm(QObject):
    changed = Signal()
    busyChanged = Signal()
    tempoChanged = Signal()
    placeChanged = Signal()
    error = Signal(str)

    def __init__(self, client, transport, detect, parent=None):
        super().__init__(parent)
        self._client = client
        self._transport = transport
        self._detect = detect
        self._rate = 1
        self._frames = 0
        self._beats = self._detected = NO_BEATS
        self._pulse = NO_PULSE
        self._periods = np.zeros(0)  # in seconds
        self._activation = None
        self._tracks = []
        self._detected_in = None  # the tracks whose beats are those detected
        self._restored = False  # whether those detected come from a project
        self._tempo = 0.0
        self._place = NOWHERE
        self._thread = None  # the one whose result is wanted
        self._threads = []  # all those running
        self._taps = []
        self._waiting_taps = []  # to follow once the thread has listened to the song
        self._tapped_at = 0.0
        self._tap_timer = QTimer(self, singleShot=True)
        self._tap_timer.timeout.connect(self._end_taps)
        transport.changed.connect(self._update_tempo)
        transport.changed.connect(self._update_place)
        transport.speedChanged.connect(self._update_tempo)

    def set_song(self, tracks, rate, keep=False, saved=None, found=None):
        """Find the beats of these tracks. Corrected ones are kept if `keep`.

        `saved` are the corrected beats of a project, and `found` those that were
        found in these tracks. Without the latter, they are still looked for, to
        undo the corrections or follow taps.
        """
        self._forget_taps()
        self._waiting_taps = []
        self._tracks = tracks
        self._rate = rate
        self._frames = max(track.frames for track in tracks)
        if keep and self.corrected:
            return
        if not keep:
            self._activation = None
            self._restored = found is not None
            self._detected_in = tracks if self._restored else None
            self._detected = self._from_project(found) if self._restored else NO_BEATS
            self._set_beats(self._from_project(saved) if saved else self._detected)
        self._cancel()
        if not keep and self._restored:
            self.busyChanged.emit()
        else:
            self._listen()

    def _listen(self):
        """Look for the beats in the background."""
        thread = self._thread = DetectThread(self._tracks, self._detect, self)
        self._threads.append(thread)
        thread.finished.connect(lambda: self._found(thread))
        thread.start()
        self.busyChanged.emit()

    def _from_project(self, saved):
        return Beats(np.rint(np.array(saved.times, float) * self._rate).astype(np.int64),
                     np.array(saved.firsts, np.int64))

    def corrections(self):
        """The beats to save in a project, None if they were not corrected."""
        return self._to_project(self._beats) if self.corrected else None

    def detected(self):
        """The beats found in the tracks, to save in a project. None if unknown."""
        known = self._detected_in is self._tracks
        return self._to_project(self._detected) if known else None

    def _to_project(self, beats):
        times = np.round(beats.positions / self._rate, 6)
        return SavedBeats(tuple(times.tolist()), tuple(beats.firsts.tolist()))

    def close(self):
        self._forget_taps()
        self._waiting_taps = []
        self._cancel()
        for thread in self._threads:
            thread.wait()

    def _cancel(self):
        if self._thread is not None:
            self._thread.requestInterruption()
            self._thread = None

    def _found(self, thread):
        self._threads.remove(thread)
        thread.deleteLater()
        if thread is not self._thread:
            return
        self._thread = None
        taps, self._waiting_taps = self._waiting_taps, []
        if thread.activation is not None:
            self._activation = thread.activation
        if taps:  # the beats themselves were already known
            self._follow(taps)
        elif thread.activation is not None:
            corrected = self.corrected
            self._restored = False
            self._detected_in = thread.tracks
            self._detected = find_beats(thread.activation, self._rate)
            self._set_beats(self._beats if corrected else self._detected)
        self.busyChanged.emit()
        if thread.error:
            self.error.emit(thread.error)

    def _set_beats(self, beats):
        self._beats = beats
        self._pulse = Pulse.of(beats)
        self._periods = self._pulse.periods / self._rate
        self._client.set_pulse(self._pulse)
        self.changed.emit()
        self._update_tempo()
        self._update_place()

    def _update_tempo(self):
        if len(self._taps) > 1:
            period = (self._taps[-1] - self._taps[0]) / (len(self._taps) - 1) / self._rate
        elif len(self._periods):
            frame = self._transport.position * self._rate
            index = np.searchsorted(self._beats.positions, frame + 0.5, "right") - 1
            period = self._periods[min(max(index, 0), len(self._periods) - 1)]
        else:
            period = 0
        tempo = float(60 / period * self._transport.speed) if period else 0.0
        if tempo != self._tempo:
            self._tempo = tempo
            self.tempoChanged.emit()

    def _update_place(self):
        client = self._client
        if client.counting:
            place = self._pulse.count_in_place(client.heard, client.position, client.count_in[0])
        else:
            place = self._pulse.place(client.position)
        if place != self._place:
            self._place = place
            self.placeChanged.emit()

    def usual_tempo(self, part):
        """The tempo of a part, (start, end) in frames, or of the song without one.

        In beats per minute at normal speed, 0 if unknown.
        """
        if not len(self._periods):
            return 0.0
        start, end = part or (0, self._frames)
        first, last = np.searchsorted(self._beats.positions, (start, end))
        first = min(first, len(self._periods) - 1)
        return float(60 / np.median(self._periods[first:max(last, first + 1)]))

    @property
    def pulse(self):
        """The beats as the mixer knows them."""
        return self._pulse

    @Property("QVariant", notify=changed)
    def beats(self):
        return self._beats

    @Property(float, notify=changed)
    def rate(self):
        """Frames per second of the song."""
        return self._rate

    @Property(int, notify=changed)
    def bar(self):
        """The usual number of beats in a bar, 0 if unknown."""
        return self._beats.bar

    @Property(bool, notify=changed)
    def found(self):
        return len(self._beats) > 1

    @Slot(float, float, result=float)
    def nearest(self, seconds, pixels):
        """The nearest beat, or bar when there are few `pixels` per second."""
        if not self.found:
            return seconds
        targets = snap_targets(self._beats, pixels / self._rate)
        return float(targets[abs(targets - seconds * self._rate).argmin()] / self._rate)

    @Property(bool, notify=changed)
    def corrected(self):
        return self._beats is not self._detected

    @Property(bool, notify=busyChanged)
    def busy(self):
        """Whether the beats are being looked for."""
        return self._thread is not None

    @Property(float, notify=tempoChanged)
    def tempo(self):
        """Beats per minute heard at the playhead, 0 if unknown."""
        return self._tempo

    @Property(int, notify=placeChanged)
    def barNumber(self):
        """The bar at the playhead, from 1. 0 before the first one, and in a count-in."""
        return self._place.bar

    @Property(int, notify=placeChanged)
    def beatNumber(self):
        """The beat of this bar being heard, from 1, count-in included. 0 if none is."""
        return self._place.beat

    @Property(int, notify=placeChanged)
    def barBeats(self):
        """How many beats this bar has, 0 if the bars are unknown."""
        return self._place.beats

    def _correct(self, beats):
        if self._thread is None and beats is not self._beats:
            self._forget_taps()
            self._set_beats(beats)

    @Slot()
    def double(self):
        if len(self._periods) and np.median(self._periods) >= 2 * MIN_PERIOD:
            self._correct(self._beats.doubled())

    @Slot()
    def halve(self):
        if len(self._periods) and np.median(self._periods) <= MAX_PERIOD / 2:
            self._correct(self._beats.halved())

    @Slot(int)
    def moveFirsts(self, step):
        """Start every bar a beat later (1) or earlier (-1)."""
        self._correct(self._beats.with_firsts_moved(step))

    @Slot(float)
    def shift(self, seconds):
        """Move all the beats."""
        if len(self._beats):
            self._correct(self._beats.shifted(round(seconds * self._rate), self._frames))

    @Slot()
    def reset(self):
        """Undo all the corrections."""
        self._correct(self._detected)

    @Slot()
    def tap(self):
        """Take what is heard now for a beat. Nothing is heard of the song in a count-in.

        Once tapping stops, all the beats follow the tempo of the last taps.
        """
        if self._thread is not None or not self._client.playing or self._client.counting:
            return
        now, position = time.monotonic(), self._client.position
        if self._taps:
            period = (position - self._taps[-1]) / self._rate
            if not MIN_TAP_PERIOD <= period <= MAX_TAP_PERIOD:  # e.g. the loop started again
                self._taps = []
        self._taps.append(position)
        if len(self._taps) > 1:
            wait = TAPPED_AFTER * (now - self._tapped_at)
        else:
            wait = MAX_TAP_PERIOD / self._transport.speed
        self._tapped_at = now
        self._tap_timer.start(round(1000 * max(wait, 1)))
        self._update_tempo()

    def _end_taps(self):
        taps = self._taps
        self._forget_taps()
        if len(taps) < MIN_TAPS:
            return
        if self._activation is None and self._restored:  # not listened to yet
            self._waiting_taps = taps
            self._listen()
        else:
            self._follow(taps)

    def _follow(self, taps):
        activation = self._activation
        if activation is None:  # detection failed
            nothing = np.full(int(self._frames / self._rate * FPS) + 1, -50.0)
            activation = Activation(nothing, nothing)
        self._correct(follow_taps(taps, activation, self._beats, self._rate))

    def _forget_taps(self):
        self._tap_timer.stop()
        self._taps = []
        self._update_tempo()
