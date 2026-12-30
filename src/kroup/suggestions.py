"""Parts the song may have, for the interface. They are not those of the user.

Only their starts are guessed, on the bars, again each time the beats change. What
the user moved or dismissed is remembered by where it was found, and followed from
there. Times are song seconds.
"""

import numpy as np
from PySide6.QtCore import (Property, QAbstractListModel, QByteArray, QModelIndex, Qt, QThread,
                            Signal, Slot)

from kroup.audio.sections import find_sections, listen

ROLES = ("start", "end")
SAME = 0.6  # bars; a start found this close to another one is the same


class SectionThread(QThread):
    def __init__(self, tracks, spectrum, bars, find, parent=None):
        super().__init__(parent)
        self._tracks = [track.mono for track in tracks]
        self.spectrum = spectrum  # None if the tracks were not listened to yet
        self._bars = bars
        self._find = find
        self.found = []
        self.error = ""

    def run(self):
        try:
            if self.spectrum is None:
                mix = np.zeros(max(map(len, self._tracks)), np.float32)
                for track in self._tracks:
                    mix[:len(track)] += track
                self.spectrum = listen(mix)
            self.found = [float(self._bars[bar]) for bar in self._find(self.spectrum, self._bars)]
        except Exception as error:  # the song can still be played
            self.error = self.tr("No part can be suggested ({})").format(error)


class Suggestions(QAbstractListModel):
    shownChanged = Signal()
    busyChanged = Signal()
    error = Signal(str)

    def __init__(self, parts, transport, rhythm, parent=None):
        super().__init__(parent)
        self._parts = parts
        self._transport = transport
        self._rhythm = rhythm
        self._find = find_sections
        self._tracks = []
        self._spectrum = None
        self._shown = True
        self._found = []
        self._dismissed = []
        self._moved = {}  # where they were found: where they are now
        self._rows = []  # (start, end, where it was found)
        self._thread = None
        self._told_busy = False
        self._outdated = False  # whether what the thread looks for has changed
        self._searching = None  # the beats the thread uses
        self._song = object()  # another one when the tracks change
        parts.changed.connect(self._refresh)
        rhythm.changed.connect(self._search)
        rhythm.busyChanged.connect(self._search)

    def set_song(self, tracks, keep=None):
        """Suggest the parts of these tracks, once their beats are known.

        If it is the same song, `keep` tells where a time is now, None if nowhere.
        """
        self._tracks = tracks
        self._spectrum = None
        self._song = object()
        self._outdated = True
        self._found = []
        if keep:
            moved = {keep(origin): keep(place) for origin, place in self._moved.items()}
            self._moved = {origin: place for origin, place in moved.items()
                           if None not in (origin, place)}
            self._dismissed = [time for time in map(keep, self._dismissed) if time is not None]
        else:
            self._moved, self._dismissed = {}, []
        self._refresh()
        self._search()

    def close(self):
        self._tracks = []
        if self._thread is not None:
            self._thread.wait()

    @Property(bool, notify=shownChanged)
    def shown(self):
        return self._shown

    @Property(bool, notify=busyChanged)
    def busy(self):
        """Whether parts to show are being looked for."""
        return self._shown and self._thread is not None

    def _tell_busy(self):
        if self.busy != self._told_busy:
            self._told_busy = self.busy
            self.busyChanged.emit()

    @Slot(bool)
    def setShown(self, shown):
        """Hide all the suggestions, or show them again, with those that were dismissed."""
        if shown == self._shown:
            return
        self._shown = shown
        if shown:
            self._dismissed = []
        self.shownChanged.emit()
        self._refresh()
        self._search()
        self._tell_busy()

    @Slot(int)
    def dismiss(self, row):
        if self._valid(row):
            origin = self._rows[row][2]
            self._moved.pop(origin, None)
            self._dismissed.append(origin)
            self._refresh()

    @Slot(int, float, result=float)
    def nearest(self, row, seconds):
        """The bar nearest to this time where the suggestion can go, without passing another part."""
        if not self._valid(row):
            return seconds
        now, before, _ = self._rows[row]
        others = [start for start, *_ in self._rows] + [part.start for part in self._parts.parts()]
        after = max([other for other in others if other < now], default=-1.0)
        bars = [bar for bar in self._bars().tolist()
                if after < bar < before and self._place(bar) is not None]
        return min(bars, key=lambda bar: abs(bar - seconds), default=now)

    @Slot(int, float)
    def move(self, row, seconds):
        """Move a suggestion to the nearest bar where it can go."""
        if self._valid(row) and len(self._bars()):
            self._moved[self._rows[row][2]] = self.nearest(row, seconds)
            self._refresh()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode())
                for i, name in enumerate(ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        position = role - Qt.ItemDataRole.UserRole
        if index.isValid() and self._valid(index.row()) and 0 <= position < len(ROLES):
            return self._rows[index.row()][position]
        return None

    def _valid(self, row):
        return 0 <= row < len(self._rows)

    def _bars(self):
        beats = self._rhythm.beats
        return beats.positions[beats.firsts] / self._rhythm.rate

    def _bar(self):
        """The usual duration of a bar."""
        bars = self._bars()
        return float(np.median(np.diff(bars))) if len(bars) > 1 else 0.0

    def _search(self):
        """Look for the parts, in the background, unless their beats are not known yet."""
        if not self._shown or not self._tracks or self._rhythm.busy:
            return
        if self._thread is not None:
            if self._rhythm.beats is not self._searching:
                self._outdated = True
            return
        self._outdated = False
        thread = self._thread = SectionThread(self._tracks, self._spectrum, self._bars(),
                                              self._find, self)
        song, self._searching = self._song, self._rhythm.beats
        thread.finished.connect(lambda: self._searched(thread, song))
        thread.start()
        self._tell_busy()

    def _searched(self, thread, song):
        self._thread = None
        thread.deleteLater()
        if song is self._song:
            self._spectrum = thread.spectrum
        if self._outdated:
            self._search()
            self._tell_busy()  # it may have to wait for the beats
            return
        self._found = thread.found
        self._refresh()
        self._tell_busy()
        if thread.error:
            self.error.emit(thread.error)

    def _place(self, start):
        """Where a part starting there would start, None if there is already one."""
        near = self._bar() / 2
        for part in self._parts.parts():
            if part.start - near <= start < part.end - near:
                return None
        # The end of a part may be slightly after the bar
        return max([start, *(part.end for part in self._parts.parts()
                             if part.start <= start < part.end)])

    def _refresh(self):
        """Tell again what to show, from what was found, the parts and the user."""
        rows = self._list() if self._shown else []
        if rows != self._rows:
            self.beginResetModel()
            self._rows = rows
            self.endResetModel()

    def _list(self):
        bars, near = self._bars(), SAME * self._bar()
        if not len(bars):
            return []
        known = [*self._dismissed, *self._moved]
        places = {time: time for time in self._found
                  if all(abs(time - other) > near for other in known)}
        for origin, place in self._moved.items():
            places[origin] = float(bars[abs(bars - place).argmin()])
        starts = {}
        for origin, place in places.items():
            start = self._place(place)
            if start is not None:
                starts.setdefault(start, origin)
        limits = sorted([*starts, *(part.start for part in self._parts.parts()),
                         self._transport.duration])
        rows = []
        for start in sorted(starts):
            end = next((limit for limit in limits if limit > start), start)
            if start < end:
                rows.append((start, end, starts[start]))
        return rows
