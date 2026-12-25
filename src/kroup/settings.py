"""The preferences of the user, whatever the song."""

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

RETURN_ON_PAUSE = "playback/return_on_pause"


class Settings(QObject):
    """Without a file to keep them, the settings are forgotten."""

    changed = Signal()
    error = Signal(str)

    def __init__(self, file=None, parent=None):
        super().__init__(parent)
        self._file = QSettings(str(file), QSettings.Format.IniFormat, self) if file else None
        self._return_on_pause = self._read(RETURN_ON_PAUSE, False)

    @Property(bool, notify=changed)
    def returnOnPause(self):
        """Whether pausing goes back to the start of the part, or of the song outside of any."""
        return self._return_on_pause

    @Slot(bool)
    def setReturnOnPause(self, on):
        if on != self._return_on_pause:
            self._return_on_pause = on
            self.changed.emit()
            self._write(RETURN_ON_PAUSE, on)

    def _read(self, key, default):
        return self._file.value(key, default, type=type(default)) if self._file else default

    def _write(self, key, value):
        if not self._file:
            return
        self._file.setValue(key, value)
        self._file.sync()
        if self._file.status() != QSettings.Status.NoError:
            self.error.emit(f"{self._file.fileName()}: the settings cannot be saved")
