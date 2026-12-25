"""The named parts of the song, as shown by the interface. Times are song seconds."""

from dataclasses import replace

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt, Signal, Slot

from kroup.project import Part

ROLES = ("name", "color", "notes", "start", "end")


class PartModel(QAbstractListModel):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._parts = []

    def set_parts(self, parts):
        self.beginResetModel()
        self._parts = list(parts)
        self.endResetModel()
        self.changed.emit()

    def parts(self):
        """The parts in the order of the song."""
        return tuple(sorted(self._parts, key=lambda part: (part.start, part.end, part.name)))

    def start_at(self, frame, rate):
        """The first frame of the part at this one, or 0 outside of any part.

        Where parts overlap, it is the one that started last.
        """
        return max((round(part.start * rate) for part in self._parts
                    if round(part.start * rate) <= frame < round(part.end * rate)), default=0)

    @Slot(str, str, str, float, float)
    def add(self, name, color, notes, start, end):
        if 0 <= start < end:
            row = len(self._parts)
            self.beginInsertRows(QModelIndex(), row, row)
            self._parts.append(Part(name, color, notes, start, end))
            self.endInsertRows()
            self.changed.emit()

    @Slot(int, str, str, str)
    def edit(self, row, name, color, notes):
        self._replace(row, name=name, color=color, notes=notes)

    @Slot(int, float, float)
    def move(self, row, start, end):
        if 0 <= start < end:
            self._replace(row, start=start, end=end)

    @Slot(int)
    def remove(self, row):
        if self._valid(row):
            self.beginRemoveRows(QModelIndex(), row, row)
            del self._parts[row]
            self.endRemoveRows()
            self.changed.emit()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._parts)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode())
                for i, name in enumerate(ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not self._valid(index.row()):
            return None
        part = self._parts[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return part.name
        position = role - Qt.ItemDataRole.UserRole
        return getattr(part, ROLES[position]) if 0 <= position < len(ROLES) else None

    def _valid(self, row):
        return 0 <= row < len(self._parts)

    def _replace(self, row, **values):
        if self._valid(row):
            self._parts[row] = replace(self._parts[row], **values)
            self.dataChanged.emit(self.index(row), self.index(row))
            self.changed.emit()
