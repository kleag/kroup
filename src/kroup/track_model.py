"""The tracks of the song, as shown by the interface."""

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt

ROLES = ("name", "path", "duration", "details")


class TrackModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tracks = []

    def set_tracks(self, tracks):
        self.beginResetModel()
        self._tracks = list(tracks)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._tracks)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode())
                for i, name in enumerate(ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._tracks):
            return None
        track = self._tracks[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return track.name
        position = role - Qt.ItemDataRole.UserRole
        if not 0 <= position < len(ROLES):
            return None
        channels = {1: "mono", 2: "stereo"}.get(
            track.source_channels, f"{track.source_channels} channels")
        return {
            "name": track.name,
            "path": str(track.path),
            "duration": track.frames / track.rate,
            "details": f"{channels}, {track.source_rate / 1000:g} kHz",
        }[ROLES[position]]
