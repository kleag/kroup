"""The open song: loads files in the background and hands them to the player."""

from pathlib import Path

from PySide6.QtCore import Property, QObject, QThread, QUrl, Signal, Slot

from kroup.audio.beat_detector import detect
from kroup.audio.loader import TrackError, load_track
from kroup.rhythm import Rhythm
from kroup.songs import common_title, find_others, find_songs, join_halves, other_half, track_name
from kroup.track_model import TrackModel
from kroup.transport import Transport


class LoadThread(QThread):
    progress = Signal(int)

    def __init__(self, paths, rate, parent=None):
        super().__init__(parent)
        self._paths = paths
        self.count = len(paths)
        self.rate = rate
        self.tracks = []
        self.errors = []

    def run(self):
        for done, path in enumerate(self._paths):
            if self.isInterruptionRequested():
                return
            self.progress.emit(done)
            try:
                track = load_track(path, self.rate, other_half(path))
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
    titleChanged = Signal()
    songsChanged = Signal()
    othersChanged = Signal()

    def __init__(self, client, parent=None, detect_beats=detect):
        super().__init__(parent)
        self._client = client
        self._tracks = []
        self._thread = None
        self._adding = False
        self._loading = ""
        self._message = ""
        self._title = ""
        self._songs = []  # to choose from
        self._others = None  # the rest of the song, when a single stem was opened
        self._model = TrackModel(self)
        self._model.gainsChanged.connect(
            lambda: client.set_gains(self._model.gains()))
        self._transport = Transport(client, self)
        self._transport.error.connect(self._show)
        self._rhythm = Rhythm(client, self._transport, detect_beats, self)
        self._rhythm.error.connect(self._show_more)

    @Property(QObject, constant=True)
    def tracks(self):
        return self._model

    @Property(QObject, constant=True)
    def transport(self):
        return self._transport

    @Property(QObject, constant=True)
    def rhythm(self):
        return self._rhythm

    @Property(str, notify=loadingChanged)
    def loading(self):
        """What is being loaded, empty when idle."""
        return self._loading

    @Property(str, notify=messageChanged)
    def message(self):
        """Problems to show, one per line."""
        return self._message

    @Property(str, notify=titleChanged)
    def title(self):
        """The title of the song, empty if the files do not tell."""
        return self._title

    @Property("QVariantList", notify=songsChanged)
    def songs(self):
        """The songs of the opened folder, to choose from."""
        titles = [song.title for song in self._songs]
        return [{"title": song.title,
                 "variant": song.variant if titles.count(song.title) > 1 else "",
                 "instruments": ", ".join(song.instruments)} for song in self._songs]

    @Property(str, notify=othersChanged)
    def others(self):
        """The instruments of the song that are not open, empty if none is known."""
        return ", ".join(self._others.instruments) if self._others else ""

    @Slot("QVariantList")
    def openFiles(self, urls):
        """Replace the song with these files, or list the songs of a folder."""
        if self._thread is not None:
            return
        paths = self._local_paths(urls)
        folders = [path for path in paths if path.is_dir()]
        if folders:
            self._list_songs(folders, ignored=len(folders) < len(paths))
        else:
            self._load(paths, adding=False)

    @Slot("QVariantList")
    def addFiles(self, urls):
        """Add these files to the song."""
        if self._thread is None:
            self._load(self._local_paths(urls), adding=True)

    @Slot(int)
    def openSong(self, index):
        """Open one of the listed songs."""
        if self._thread is None and 0 <= index < len(self._songs):
            paths = self._songs[index].paths
            self._show("")
            self._load(paths, adding=False)

    @Slot()
    def dismissSongs(self):
        self._set_songs([])

    @Slot()
    def addOthers(self):
        """Add the other stems of the song."""
        if self._thread is None and self._others:
            self._show("")
            self._load(self._others.paths, adding=True)

    @Slot()
    def dismissOthers(self):
        self._set_others(None)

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
        self._rhythm.close()
        self._client.close()

    def _local_paths(self, urls):
        """The paths of these URLs. Shows which ones have none."""
        paths, errors = [], []
        for url in map(QUrl, urls):
            if url.isLocalFile():
                paths.append(Path(url.toLocalFile()))
            else:
                errors.append(f"{url.toString()}: not a local file")
        self._show("\n".join(errors))
        return paths

    def _list_songs(self, folders, ignored):
        songs, errors = [], []
        for folder in folders:
            try:
                found = find_songs(folder)
            except OSError as error:
                errors.append(f"{folder}: cannot be read ({error.strerror})")
                continue
            if not found:
                errors.append(f"{folder}: no song found. Its files can still be opened together.")
            songs += found
        if ignored:
            errors.append("The files dropped along with a folder were ignored.")
        if errors:
            self._show_more(*errors)
        self._set_songs(songs)

    def _load(self, paths, adding):
        if not paths:
            return
        paths = join_halves(paths)
        self._set_songs([])
        self._set_others(None)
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
            if not self._adding:
                self._tracks = []
                self._title = common_title(track.path for track in thread.tracks)
                self.titleChanged.emit()
                if thread.count == 1:
                    self._set_others(find_others(thread.tracks[0].path))
            for track in thread.tracks:
                track.name = track_name(track.path, self._title,
                                        [other.name for other in self._tracks])
                self._tracks = [*self._tracks, track]
            self._model.set_tracks(self._tracks)
            self._client.set_tracks(self._tracks, thread.rate,
                                    self._model.gains(),
                                    restart=not self._adding)
            self._transport.set_song(
                max(track.frames for track in self._tracks), thread.rate,
                keep_selection=self._adding)
            self._rhythm.set_song(self._tracks, thread.rate, keep=self._adding)
        if thread.errors:
            self._show_more(*thread.errors)
        self._set_loading("")
        thread.deleteLater()

    def _set_loading(self, text):
        self._loading = text
        self.loadingChanged.emit()

    def _set_songs(self, songs):
        self._songs = songs
        self.songsChanged.emit()

    def _set_others(self, others):
        self._others = others
        self.othersChanged.emit()

    def _show_more(self, *messages):
        self._show("\n".join(filter(None, [self._message, *messages])))

    def _show(self, message):
        self._message = message
        self.messageChanged.emit()
