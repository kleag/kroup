"""The open song: loads files in the background and hands them to the player."""

from PySide6.QtCore import Property, QObject, QThread, QUrl, Signal, Slot

from kroup.audio.loader import TrackError, load_track
from kroup.track_model import TrackModel
from kroup.transport import Transport


class LoadThread(QThread):
    progress = Signal(int)

    def __init__(self, paths, rate, parent=None):
        super().__init__(parent)
        self._paths = paths
        self.rate = rate
        self.tracks = []
        self.errors = []

    def run(self):
        for done, path in enumerate(self._paths):
            if self.isInterruptionRequested():
                return
            self.progress.emit(done)
            try:
                track = load_track(path, self.rate)
            except TrackError as error:
                self.errors.append(f"{path}: {error}")
            except Exception as error:  # e.g. MemoryError: keep the others
                self.errors.append(f"{path}: cannot be loaded ({error})")
            else:
                self.rate = track.rate
                self.tracks.append(track)


class Session(QObject):
    loadingChanged = Signal()
    messageChanged = Signal()

    def __init__(self, client, parent=None):
        super().__init__(parent)
        self._client = client
        self._tracks = []
        self._thread = None
        self._adding = False
        self._loading = ""
        self._message = ""
        self._model = TrackModel(self)
        self._model.gainsChanged.connect(
            lambda: client.set_gains(self._model.gains()))
        self._transport = Transport(client, self)
        self._transport.error.connect(self._show)

    @Property(QObject, constant=True)
    def tracks(self):
        return self._model

    @Property(QObject, constant=True)
    def transport(self):
        return self._transport

    @Property(str, notify=loadingChanged)
    def loading(self):
        """What is being loaded, empty when idle."""
        return self._loading

    @Property(str, notify=messageChanged)
    def message(self):
        """Problems to show, one per line."""
        return self._message

    @Slot("QVariantList")
    def openFiles(self, urls):
        """Replace the song with these files."""
        self._load(urls, adding=False)

    @Slot("QVariantList")
    def addFiles(self, urls):
        """Add these files to the song."""
        self._load(urls, adding=True)

    @Slot()
    def dismissMessage(self):
        self._show("")

    def close(self):
        if self._thread is not None:
            self._thread.requestInterruption()
            self._thread.wait()
            for track in self._thread.tracks:
                track.release()
            self._thread.tracks = []
        self._client.close()

    def _load(self, urls, adding):
        if self._thread is not None:
            return
        paths, errors = [], []
        for url in map(QUrl, urls):
            if url.isLocalFile():
                paths.append(url.toLocalFile())
            else:
                errors.append(f"{url.toString()}: not a local file")
        self._show("\n".join(errors))
        if not paths:
            return
        self._adding = adding and bool(self._tracks)
        rate = self._tracks[0].rate if self._adding else None
        self._thread = LoadThread(paths, rate, self)
        self._thread.progress.connect(
            lambda done: self._set_loading(f"Loading track {done + 1} of {len(paths)}"))
        self._thread.finished.connect(self._loaded)
        self._set_loading("Loading")
        self._thread.start()

    def _loaded(self):
        thread, self._thread = self._thread, None
        if thread is None:
            return
        if thread.tracks:  # otherwise keep the current song
            self._tracks = (self._tracks if self._adding else []) + thread.tracks
            self._model.set_tracks(self._tracks)
            self._client.set_tracks(self._tracks, thread.rate,
                                    self._model.gains(),
                                    restart=not self._adding)
            self._transport.set_song(
                max(track.frames for track in self._tracks), thread.rate,
                keep_selection=self._adding)
        if thread.errors:
            self._show("\n".join(filter(None, [self._message, *thread.errors])))
        self._set_loading("")
        thread.deleteLater()

    def _set_loading(self, text):
        self._loading = text
        self.loadingChanged.emit()

    def _show(self, message):
        self._message = message
        self.messageChanged.emit()
