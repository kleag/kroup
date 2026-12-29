"""The preferences of the user, whatever the song."""

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

RETURN_ON_PAUSE = "playback/return_on_pause"
DOWNLOAD_LYRICS = "lyrics/download"
YAAS = "split/yaas"
OUTPUT = "playback/output"
OUTPUT_NAME = "playback/output_name"


class Settings(QObject):
    """Without a file to keep them, the settings are forgotten."""

    changed = Signal()
    error = Signal(str)

    def __init__(self, file=None, parent=None):
        super().__init__(parent)
        self._file = QSettings(str(file), QSettings.Format.IniFormat, self) if file else None
        self._return_on_pause = self._read(RETURN_ON_PAUSE, False)
        self._download_lyrics = self._read(DOWNLOAD_LYRICS, True)
        self._yaas = self._read(YAAS, "")
        self._output = self._read(OUTPUT, "")
        self._output_name = self._read(OUTPUT_NAME, "")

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

    @Property(bool, notify=changed)
    def downloadLyrics(self):
        """Whether to look for the lyrics of the songs when they are opened."""
        return self._download_lyrics

    @Slot(bool)
    def setDownloadLyrics(self, on):
        if on != self._download_lyrics:
            self._download_lyrics = on
            self.changed.emit()
            self._write(DOWNLOAD_LYRICS, on)

    @Property(str, notify=changed)
    def yaas(self):
        """Where the user told that Yaas is, empty to look for it."""
        return self._yaas

    @Slot(str)
    def setYaas(self, path):
        if path != self._yaas:
            self._yaas = path
            self.changed.emit()
            self._write(YAAS, path)

    @property
    def output(self):
        """The identifier of the audio output, empty for that of the system. See sound_output.py."""
        return self._output

    @property
    def output_name(self):
        """What to call it, even when it is not connected."""
        return self._output_name

    def set_output(self, output, name):
        self._output, self._output_name = output, name
        self.changed.emit()
        self._write(OUTPUT, output)
        self._write(OUTPUT_NAME, name)

    def _read(self, key, default):
        return self._file.value(key, default, type=type(default)) if self._file else default

    def _write(self, key, value):
        if not self._file:
            return
        self._file.setValue(key, value)
        self._file.sync()
        if self._file.status() != QSettings.Status.NoError:
            self.error.emit(self.tr("{}: the settings cannot be saved").format(self._file.fileName()))
