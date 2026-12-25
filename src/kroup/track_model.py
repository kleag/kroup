"""The tracks of the song and their controls, as shown by the interface."""

import math
import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, Signal, Slot

from kroup.audio.loader import Track
from kroup.project import TrackEntry

ROLES = ("name", "path", "duration", "details", "muted", "soloed", "gain", "audible",
         "peaks")

MAX_GAIN = 2.0  # +6 dB
LOWEST_STEP_DB = -40  # stepping below this silences the track


@dataclass
class Strip:
    """A track and its controls."""

    track: Track
    muted: bool = False
    soloed: bool = False
    gain: float = 1.0


class TrackModel(QAbstractListModel):
    gainsChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._strips = []

    def set_tracks(self, tracks, entries=None):
        """Show these tracks. Those already there keep their controls.

        New tracks may come with their controls, as the entries of a project.
        """
        current = [strip.track for strip in self._strips]
        kept = len(current)
        if kept and current == tracks[:kept]:
            if len(tracks) > kept:
                self.beginInsertRows(QModelIndex(), kept, len(tracks) - 1)
                self._strips += map(Strip, tracks[kept:])
                self.endInsertRows()
        else:
            self.beginResetModel()
            if entries is None:
                self._strips = [Strip(track) for track in tracks]
            else:
                self._strips = [
                    Strip(track, entry.muted, entry.soloed, min(max(entry.gain, 0.0), MAX_GAIN))
                    for track, entry in zip(tracks, entries)]
            self.endResetModel()

    def remove(self, row):
        """Remove a track. The gains of the others may change, which gainsChanged does not tell."""
        self.beginRemoveRows(QModelIndex(), row, row)
        del self._strips[row]
        self.endRemoveRows()
        self.refresh()

    def refresh(self):
        """Show the tracks again once they are cut, renamed or fewer."""
        if self._strips:
            self.dataChanged.emit(self.index(0), self.index(len(self._strips) - 1))

    def entries(self):
        """The tracks and their controls, to save them."""
        return [TrackEntry(Path(os.path.abspath(strip.track.path)),
                           strip.muted, strip.soloed, strip.gain) for strip in self._strips]

    def gains(self):
        """The gain to play each track with, given mute and solo."""
        return [strip.gain if self._audible(strip) else 0.0
                for strip in self._strips]

    @Slot(int)
    def toggleMuted(self, row):
        if self._valid(row):
            self._strips[row].muted = not self._strips[row].muted
            self._changed()

    @Slot(int)
    def toggleSoloed(self, row):
        if self._valid(row):
            self._strips[row].soloed = not self._strips[row].soloed
            self._changed()

    @Slot(int, float)
    def setGain(self, row, gain):
        if self._valid(row):
            self._strips[row].gain = min(max(gain, 0.0), MAX_GAIN)
            self._changed()

    @Slot(int, float)
    def stepGain(self, row, decibels):
        """Turn a track up or down."""
        if not self._valid(row):
            return
        gain = self._strips[row].gain
        if gain > 0:
            level = round(20 * math.log10(gain) + decibels, 1)
        else:
            level = -math.inf
        if decibels > 0:
            level = max(level, LOWEST_STEP_DB)
        self.setGain(row, 10 ** (level / 20) if level >= LOWEST_STEP_DB else 0.0)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._strips)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode())
                for i, name in enumerate(ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not self._valid(index.row()):
            return None
        strip = self._strips[index.row()]
        track = strip.track
        if role == Qt.ItemDataRole.DisplayRole:
            return track.name
        position = role - Qt.ItemDataRole.UserRole
        if not 0 <= position < len(ROLES):
            return None
        channels = {1: self.tr("mono"), 2: self.tr("stereo")}.get(
            track.source_channels, self.tr("{} channels").format(track.source_channels))
        rate = f"{track.source_rate / 1000:g}".replace(".", self.tr(".", "decimal point"))
        return {
            "name": track.name,
            "path": str(track.path),
            "duration": track.frames / track.rate,
            "details": f"{channels}, {rate} kHz",
            "muted": strip.muted,
            "soloed": strip.soloed,
            "gain": strip.gain,
            "audible": self._audible(strip),
            "peaks": track.peaks,
        }[ROLES[position]]

    def _valid(self, row):
        return 0 <= row < len(self._strips)

    def _audible(self, strip):
        soloing = any(other.soloed for other in self._strips)
        return not strip.muted and (strip.soloed or not soloing)

    def _changed(self):
        # A solo changes whether the other tracks are heard.
        self.dataChanged.emit(self.index(0), self.index(len(self._strips) - 1))
        self.gainsChanged.emit()
