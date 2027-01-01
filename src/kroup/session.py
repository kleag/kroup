"""The open song: loads files in the background and hands them to the player."""

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

from PySide6.QtCore import Property, QObject, QThread, QUrl, Signal, Slot

from kroup import project as project_file
from kroup.audio.beat_detector import detect
from kroup.audio.cuts import (cut_more, is_cut, kept_ranges, length, merge, to_recording,
                              to_song)
from kroup.audio.loader import TrackError, load_track
from kroup.i18n import translated
from kroup.library import SORTS, Library, LibraryError, status
from kroup.lyrics import Lyrics
from kroup.part_model import PartModel
from kroup.practice import Practice
from kroup.project import SUFFIX, Project, ProjectError, SavedBeats, is_project
from kroup.rhythm import Rhythm
from kroup.settings import Settings
from kroup.sound_output import SoundOutput
from kroup.songs import common_title, find_others, find_songs, join_halves, other_half, track_name
from kroup.splitter import Splitter
from kroup.suggestions import Suggestions
from kroup.track_model import TrackModel
from kroup.trainer import Trainer
from kroup.transport import Transport

MOST_RECENTS = 8
SHORTEST = 1  # seconds that must remain after a cut


@dataclass
class Opening:
    """A project being opened."""

    path: Path
    project: Project
    located: dict = field(default_factory=dict)  # where missing files are now

    def path_of(self, entry):
        return self.located.get(entry.path, entry.path)

    def missing(self):
        """The missing files, each once."""
        paths = dict.fromkeys(entry.path for entry in self.project.tracks)
        return [path for path in paths if path not in self.located and not path.is_file()]


def _enough_left(tracks, cuts):
    """Whether these cuts leave something to play."""
    return any(length(kept_ranges(cuts, track.recorded)) >= SHORTEST * track.rate for track in tracks)


class LoadThread(QThread):
    progress = Signal(int)

    def __init__(self, paths, rate, parent=None):
        super().__init__(parent)
        self._paths = paths
        self.count = len(paths)
        self.rate = rate
        self.tracks = []
        self.indexes = []  # of the path of each track
        self.errors = []

    def run(self):
        for done, path in enumerate(self._paths):
            if self.isInterruptionRequested():
                return
            self.progress.emit(done)
            try:
                track = load_track(path, self.rate, other_half(path))
            except TrackError as error:
                self.errors.append(self.tr("{}: {}").format(path, translated(error.args[0])))
            except Exception as error:  # e.g. MemoryError: keep the others
                self.errors.append(self.tr("{}: cannot be loaded ({})").format(path, error))
            else:
                self.rate = track.rate
                self.tracks.append(track)
                self.indexes.append(done)


class Session(QObject):
    loadingChanged = Signal()
    messageChanged = Signal()
    titleChanged = Signal()
    songsChanged = Signal()
    othersChanged = Signal()
    projectChanged = Signal()
    modifiedChanged = Signal()
    confirmingChanged = Signal()
    missingChanged = Signal()
    recentsChanged = Signal()
    libraryChanged = Signal()
    closeConfirmed = Signal()
    cutsChanged = Signal()

    def __init__(self, client, parent=None, library_file=None, detect_beats=detect,
                 settings_file=None, lyrics_source=None, find_yaas=lambda: None):
        super().__init__(parent)
        self._client = client
        self._tracks = []
        self._cuts = ()  # see cuts.py
        self._thread = None
        self._adding = False
        self._loading = ""
        self._message = ""
        self._title = ""
        self._songs = []  # to choose from
        self._others = None  # the rest of the song, when a single stem was opened
        self._project_path = None
        self._saved = None  # what the project file holds, None if outdated
        self._unloaded = []  # (position, entry) of the tracks the project keeps anyway
        self._modified = False
        self._pending = None  # what to do once the changes are saved or given up
        self._opening = None  # the project whose files are missing
        self._library = Library(library_file)
        self._library_sort = "used"
        self._library_rows = []  # as last listed
        self._library_problem = ""
        self._settings = Settings(settings_file, self)
        self._settings.error.connect(self._show)
        self._parts = PartModel(self)
        self._parts.changed.connect(self._check_modified)
        self._model = TrackModel(self)
        self._model.gainsChanged.connect(self._check_modified)
        self._model.gainsChanged.connect(
            lambda: client.set_gains(self._model.gains()))
        self._transport = Transport(client, self._parts, self._settings, self)
        self._transport.error.connect(self._show)
        self._sound_output = SoundOutput(client, self._settings, self)
        self._transport.outputsFound.connect(self._sound_output.set_outputs)
        self._transport.speedChanged.connect(self._check_modified)
        self._rhythm = Rhythm(client, self._transport, detect_beats, self)
        self._rhythm.error.connect(self._show_more)
        self._rhythm.changed.connect(self._check_modified)
        self._suggestions = Suggestions(self._parts, self._transport, self._rhythm, self)
        self._suggestions.error.connect(self._show_more)
        self._practice = Practice(client, self._transport, self._rhythm, self)
        self._trainer = Trainer(self._transport, self._rhythm, self)
        self._lyrics = Lyrics(self._transport, lyrics_source, self)
        self._lyrics.changed.connect(self._check_modified)
        self._splitter = Splitter(self._settings, find_yaas, self)
        self._splitter.done.connect(self._split)
        self._use_library(self._library.load)
        self._show(self._library_problem)

    @Property(QObject, constant=True)
    def tracks(self):
        return self._model

    @Property(QObject, constant=True)
    def parts(self):
        return self._parts

    @Property(QObject, constant=True)
    def suggestions(self):
        return self._suggestions

    @Property(QObject, constant=True)
    def transport(self):
        return self._transport

    @Property(QObject, constant=True)
    def settings(self):
        return self._settings

    @Property(QObject, constant=True)
    def soundOutput(self):
        return self._sound_output

    @Property(QObject, constant=True)
    def rhythm(self):
        return self._rhythm

    @Property(QObject, constant=True)
    def practice(self):
        return self._practice

    @Property(QObject, constant=True)
    def trainer(self):
        return self._trainer

    @Property(QObject, constant=True)
    def lyrics(self):
        return self._lyrics

    @Property(QObject, constant=True)
    def splitter(self):
        return self._splitter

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
        """The title of the song, empty if neither the files nor the project tell."""
        return self._title or (self._project_path.stem if self._project_path else "")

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

    @Property(bool, notify=projectChanged)
    def hasProject(self):
        """Whether the song has a project file."""
        return self._project_path is not None

    @Property(QUrl, notify=projectChanged)
    def suggestedProject(self):
        """Where to save the project, unless the user prefers elsewhere."""
        if self._project_path:
            return QUrl.fromLocalFile(str(self._project_path))
        if not self._tracks:
            return QUrl()
        first = self._tracks[0]
        name = (self._title or first.name) + SUFFIX
        return QUrl.fromLocalFile(os.path.join(os.path.abspath(first.path.parent), name))

    @Property(bool, notify=modifiedChanged)
    def modified(self):
        """Whether something would be lost. Without a project, only what the user did counts."""
        return self._modified

    @Property(bool, notify=confirmingChanged)
    def confirming(self):
        """Whether to ask what to do with the changes before going on."""
        return self._pending is not None

    @Property("QStringList", notify=missingChanged)
    def missing(self):
        """The files of the project being opened that cannot be found."""
        return list(map(str, self._opening.missing())) if self._opening else []

    @Property(bool, notify=missingChanged)
    def canSkipMissing(self):
        if not self._opening:
            return False
        missing = self._opening.missing()
        return any(entry.path not in missing for entry in self._opening.project.tracks)

    @Property("QVariantList", notify=recentsChanged)
    def recents(self):
        """The songs of the library used last."""
        return [{"path": song.path, "name": song.name}
                for song in self._library.sorted("used")[:MOST_RECENTS]]

    @Property("QVariantList", notify=libraryChanged)
    def library(self):
        """All the known songs, as they were when last listed. By label, once for each label."""
        return self._library_rows

    @Property("QStringList", notify=libraryChanged)
    def labels(self):
        return self._library.labels()

    @Property(str, notify=libraryChanged)
    def librarySort(self):
        """One of SORTS."""
        return self._library_sort

    @Property(str, notify=libraryChanged)
    def libraryProblem(self):
        """Why the last action on the library failed, empty if it did not."""
        return self._library_problem

    @Slot()
    def listLibrary(self):
        """Read the library again, and check the files of its songs."""
        self._use_library(self._library.load)
        self._list_library()

    @Slot(str)
    def sortLibrary(self, order):
        if order in SORTS:
            self._library_sort = order
            self._list_library()

    @Slot(str, "QStringList")
    def setLabels(self, path, labels):
        """Replace all the labels of a song."""
        self._use_library(self._library.set_labels, path, labels)
        self._list_library()

    @Slot(str)
    def forgetSong(self, path):
        """Remove a song from the library. Its files are left alone."""
        self._use_library(self._library.remove, path)
        self._list_library()

    @Slot(str, QUrl)
    def relocateSong(self, path, url):
        """Tell where the project of a song is now."""
        new_path = url.toLocalFile()  # empty if it is not local
        try:
            if not new_path:
                raise ProjectError(self.tr("{}: not a local file").format(url.toString()))
            project_file.read(new_path)
        except ProjectError as error:
            self._library_problem = str(error)
        else:
            self._use_library(self._library.relocate, path, new_path)
        self._list_library()

    @Slot(result=bool)
    def save(self):
        """Save the project where it was. Then do what was waiting for it."""
        return self._project_path is not None and self._save(self._project_path)

    @Slot(QUrl, result=bool)
    def saveAs(self, url):
        if not url.isLocalFile():
            return self._save_failed(self.tr("{}: not a local file").format(url.toString()))
        path = Path(url.toLocalFile())
        if not is_project(path):
            path = path.with_name(path.name + SUFFIX)
            if path.exists() and path != self._project_path:  # the user was not asked
                return self._save_failed(self.tr("{}: already exists").format(path))
        return self._save(path)

    @Slot()
    def requestClose(self):
        """Emit closeConfirmed, once the user agrees."""
        self._confirm(self.closeConfirmed.emit)

    @Slot()
    def discardChanges(self):
        """Do what was waiting, without saving."""
        self._resume()

    @Slot()
    def cancelPending(self):
        self._pending = None
        self.confirmingChanged.emit()

    @Slot(str)
    def openKnown(self, path):
        if self._thread is None:
            self._show("")
            self._confirm(lambda: self._open_project(Path(path)))

    @Slot(str, QUrl)
    def locate(self, missing, url):
        """Tell where a missing file is. The others may have moved along with it."""
        if not self._opening or not url.isLocalFile():
            return
        missing = Path(missing)
        [path] = join_halves([url.toLocalFile()])
        self._opening.located[missing] = path
        for other in self._opening.missing():
            try:
                moved = os.path.relpath(other, missing.parent)
            except ValueError:  # another drive
                continue
            moved = Path(os.path.normpath(path.parent / moved))
            if moved.is_file():
                self._opening.located[other] = moved
        if self._opening.missing():
            self.missingChanged.emit()
        else:
            self._load_project()

    @Slot()
    def skipMissing(self):
        """Open the project without the missing files. It still remembers them."""
        if self.canSkipMissing:
            self._load_project()

    @Slot()
    def cancelOpening(self):
        self._opening = None
        self.missingChanged.emit()

    @Slot("QVariantList")
    def openFiles(self, urls):
        """Replace the song with these files or this project, or list the songs of a folder."""
        if self._thread is not None:
            return
        paths = self._local_paths(urls)
        folders = [path for path in paths if path.is_dir()]
        if folders:
            self._list_songs(folders, ignored=len(folders) < len(paths))
        elif any(map(is_project, paths)):
            if len(paths) == 1:
                self._confirm(lambda: self._open_project(paths[0]))
            else:
                self._show(self.tr("Open a project on its own, without other files."))
        elif paths:
            self._confirm(lambda: self._load(paths, adding=False))

    @Slot("QVariantList")
    def addFiles(self, urls):
        """Add these files to the song."""
        if self._thread is not None:
            return
        paths = self._local_paths(urls)
        if any(map(is_project, paths)):
            self._show(self.tr("A project cannot be added to a song."))
        else:
            self._load(paths, adding=True)

    @Slot(int)
    def removeTrack(self, row):
        """Remove a track from the song, unless it is the only one. Its file is left alone."""
        if self._thread is not None or len(self._tracks) < 2 or not 0 <= row < len(self._tracks):
            return
        tracks = [*self._tracks[:row], *self._tracks[row + 1:]]
        if self._cuts and not _enough_left(tracks, self._cuts):
            self._show(self.tr("Not enough of the song would be left. Restore what was cut first."))
            return
        self._tracks = tracks
        self._forget_position(row)
        self._name_tracks()
        self._model.remove(row)
        rate = self._transport.rate
        self._client.set_tracks(tracks, rate, self._model.gains(), restart=False)
        self._transport.set_song(max(track.frames for track in tracks), rate, keep_selection=True)
        self._rhythm.set_song(tracks, rate, keep=True)
        self._suggestions.set_song(tracks, lambda seconds: seconds)
        self._lyrics.set_recording(self._recorded(), self._cuts)
        self._check_modified()
        self.titleChanged.emit()
        self.projectChanged.emit()
        self.cutsChanged.emit()

    @Slot(int)
    def openSong(self, index):
        """Open one of the listed songs."""
        if self._thread is None and 0 <= index < len(self._songs):
            paths = self._songs[index].paths
            self._show("")
            self._confirm(lambda: self._load(paths, adding=False))

    @Property(bool, notify=projectChanged)
    def canSplit(self):
        """Whether the song is a single file, which could be split into tracks."""
        return len(self._tracks) == 1

    @Slot()
    def splitSong(self):
        """Split the only file of the song. It stays open meanwhile."""
        if self.canSplit and self._thread is None:
            self._splitter.start(QUrl.fromLocalFile(str(self._tracks[0].path)))

    @Slot()
    def openSplit(self):
        """Open the tracks that Yaas made."""
        paths = self._splitter.paths
        if self._thread is None and paths:
            self._show("")
            self._confirm(lambda: self._open_split(paths))

    @Property(float, notify=cutsChanged)
    def cutDuration(self):
        """How many seconds are cut from the song."""
        if not self._tracks:
            return 0.0
        return (self._recorded() - self._transport.frames) / self._transport.rate

    @Slot(result=float)
    def startHere(self):
        """Cut all that is before the playhead. Return where it is now, -1 if nothing is cut."""
        return self._cut(0, min(self._client.position, self._transport.frames))

    @Slot(result=float)
    def cutSelection(self):
        """Cut the selection. Return where the playhead is now, -1 if nothing is cut."""
        return self._cut(*self._transport.selection or (0, 0))

    @Slot(result=float)
    def restoreCuts(self):
        """Put back all that was cut. Return where the playhead is now, -1 if nothing was."""
        return self._set_cuts(()) if self._cuts and self._thread is None else -1.0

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
        self._splitter.close()
        self._suggestions.close()
        self._lyrics.close()
        self._rhythm.close()
        self._client.close()

    def _split(self):
        """Yaas is done. Open the tracks, unless the user is doing something else."""
        if not self._tracks and self._thread is None and not self._opening:
            self._open_split(self._splitter.paths)

    def _open_split(self, paths):
        self._splitter.dismiss()
        self._load(paths, adding=False)

    def _local_paths(self, urls):
        """The paths of these URLs. Shows which ones have none."""
        paths, errors = [], []
        for url in map(QUrl, urls):
            if url.isLocalFile():
                paths.append(Path(url.toLocalFile()))
            else:
                errors.append(self.tr("{}: not a local file").format(url.toString()))
        self._show("\n".join(errors))
        return paths

    def _list_songs(self, folders, ignored):
        songs, errors = [], []
        for folder in folders:
            try:
                found = find_songs(folder)
            except OSError as error:
                errors.append(self.tr("{}: cannot be read ({})").format(folder, error.strerror))
                continue
            if not found:
                errors.append(self.tr("{}: no song found. Its files can still be opened together.")
                              .format(folder))
            songs += found
        if ignored:
            errors.append(self.tr("The files dropped along with a folder were ignored."))
        if errors:
            self._show_more(*errors)
        self._set_songs(songs)

    def _forget_position(self, row):
        """The track of this row is removed: move the missing ones that come after it."""
        place = row  # among all the tracks of the project
        for position, _ in self._unloaded:
            if position <= place:
                place += 1
        self._unloaded = [(position - (position > place), entry)
                          for position, entry in self._unloaded]

    def _name_tracks(self):
        """Name the song and its tracks again: a removed track may have been of another song."""
        self._title = common_title(track.path for track in self._tracks) or self._title
        names = []
        for track in self._tracks:
            track.name = track_name(track.path, self._title, names)
            names.append(track.name)

    def _recorded(self):
        """How many frames the files last."""
        return max(track.recorded for track in self._tracks)

    def _state(self):
        """The project as it is now."""
        entries = self._model.entries()
        for position, entry in self._unloaded:
            entries.insert(position, entry)
        return Project(tuple(entries), self._parts.parts(), self._transport.chosen_speed,
                       self._rhythm.corrections(),
                       tuple((start / self._transport.rate, end / self._transport.rate)
                             for start, end in self._cuts),
                       self._lyrics.sheet,
                       # Better find them again once no file is missing
                       None if self._unloaded else self._rhythm.detected())

    def _cut(self, start, end):
        if self._thread is not None or end <= start:
            return -1.0
        cuts = cut_more(self._cuts, start, end)
        if not _enough_left(self._tracks, cuts):
            self._show(self.tr("Not enough of the song would be left."))
            return -1.0
        return self._set_cuts(cuts)

    def _set_cuts(self, cuts):
        """Replace the cuts. Playback stops, and the rest stays with the music."""
        before, self._cuts = self._cuts, cuts
        rate = self._transport.rate

        def move(frame, ending=False):
            return to_song(to_recording(frame, before, ending), cuts)

        position = move(min(self._client.position, self._transport.frames))
        parts = []
        for part in self._parts.parts():
            start, end = move(round(part.start * rate)), move(round(part.end * rate), ending=True)
            if start < end:
                parts.append(replace(part, start=start / rate, end=end / rate))
        beats = self._rhythm.corrections()
        if beats:
            frames = [round(time * rate) for time in beats.times]
            kept = [index for index, frame in enumerate(frames)
                    if not is_cut(to_recording(frame, before), cuts)]
            firsts = set(beats.firsts)
            beats = SavedBeats(
                tuple(move(frames[index]) / rate for index in kept),
                tuple(place for place, index in enumerate(kept) if index in firsts))
            if len(kept) < 2:
                beats = None
        for track in self._tracks:
            track.cut(cuts)
        self._model.refresh()
        self._client.set_tracks(self._tracks, rate, self._model.gains(), restart=True)
        self._transport.set_song(max(track.frames for track in self._tracks), rate)
        self._client.seek(position)
        self._parts.set_parts(parts)
        self._rhythm.set_song(self._tracks, rate, saved=beats)

        def keep(seconds):
            frame = round(seconds * rate)
            return None if is_cut(to_recording(frame, before), cuts) else move(frame) / rate

        self._suggestions.set_song(self._tracks, keep)
        self._lyrics.set_recording(self._recorded(), cuts)
        self.cutsChanged.emit()
        self._check_modified()
        return position / rate

    def _check_modified(self):
        if self._project_path:
            state = self._state()
            if self._saved and not self._lyrics.chosen:  # they can be found again
                state = replace(state, lyrics=self._saved.lyrics)
            modified = state != self._saved
        else:
            modified = (self._parts.rowCount() > 0 or self._rhythm.corrected or bool(self._cuts)
                        or self._lyrics.chosen)
        if modified != self._modified:
            self._modified = modified
            self.modifiedChanged.emit()

    def _confirm(self, action):
        """Do this now, or once the user has decided about the changes."""
        if self._modified:
            self._pending = action
            self.confirmingChanged.emit()
        else:
            action()

    def _resume(self):
        action, self._pending = self._pending, None
        if action:
            self.confirmingChanged.emit()
            action()

    def _save(self, path):
        if not self._tracks:
            return False
        state = self._state()
        try:
            project_file.write(path, state)
        except ProjectError as error:
            return self._save_failed(str(error))
        self._show("")
        self._set_project(path, state)
        self._resume()
        return True

    def _save_failed(self, message):
        self._show(message)
        self.cancelPending()
        return False

    def _set_project(self, path, saved):
        """The song is now in this project file, or in none."""
        self._project_path, self._saved = path, saved
        self.projectChanged.emit()
        self.titleChanged.emit()
        self._check_modified()
        if path:
            self._use_library(self._library.touch, path)
            if self._library_problem:
                self._show_more(self._library_problem)

    def _open_project(self, path):
        try:
            project = project_file.read(path)
        except ProjectError as error:
            message = str(error)
            if path in self._library and not os.path.isfile(path):
                message = self.tr("{}. The library can locate it again, or forget it.").format(message)
            self._show(message)
            return
        self._set_songs([])
        self._opening = Opening(path, project)
        if self._opening.missing():
            self.missingChanged.emit()
        else:
            self._load_project()

    def _load_project(self):
        """Load the files that were found."""
        opening = self._opening
        self.cancelOpening()
        missing = opening.missing()
        entries = [entry for entry in opening.project.tracks if entry.path not in missing]
        self._load([opening.path_of(entry) for entry in entries], adding=False,
                   opening=opening, entries=entries)

    def _load(self, paths, adding, opening=None, entries=None):
        if not paths or self._thread is not None:
            return
        if not opening:
            paths = join_halves(paths)
        self._set_songs([])
        self._set_others(None)
        self._adding = adding and bool(self._tracks)
        rate = self._tracks[0].rate if self._adding else None
        self._loading_project = (opening, entries)
        self._thread = LoadThread(paths, rate, self)
        self._thread.progress.connect(
            lambda done: self._set_loading(
                self.tr("Loading track {} of {}").format(done + 1, len(paths))))
        self._thread.finished.connect(self._loaded)
        self._set_loading(self.tr("Loading"))
        self._thread.start()

    def _loaded(self):
        thread, self._thread = self._thread, None
        if thread is None:
            return
        opening, entries = self._loading_project
        cuts = self._cuts if self._adding else ()
        if opening and thread.tracks:  # otherwise there is no rate
            cuts = merge((round(start * thread.rate), round(end * thread.rate))
                         for start, end in opening.project.cuts)
            if cuts and not _enough_left(thread.tracks, cuts):
                thread.errors.append(self.tr("{}: nothing is left of these files once cut")
                                     .format(opening.path))
                for track in thread.tracks:
                    track.release()
                thread.tracks = []
        if thread.tracks:  # otherwise keep the current song
            self._cuts = cuts
            for track in thread.tracks:
                track.cut(cuts)
            if not self._adding:
                self._tracks = []
                self._title = common_title(track.path for track in thread.tracks)
                if thread.count == 1 and not opening:
                    self._set_others(find_others(thread.tracks[0].path))
            for track in thread.tracks:
                track.name = track_name(track.path, self._title,
                                        [other.name for other in self._tracks])
                self._tracks = [*self._tracks, track]
            if opening:
                entries = [entries[index] for index in thread.indexes]
                self._transport.setExactSpeed(opening.project.speed)
            self._model.set_tracks(self._tracks, entries)
            self._client.set_tracks(self._tracks, thread.rate,
                                    self._model.gains(),
                                    restart=not self._adding)
            self._transport.set_song(
                max(track.frames for track in self._tracks), thread.rate,
                keep_selection=self._adding)
            self._rhythm.set_song(self._tracks, thread.rate, keep=self._adding,
                                  saved=opening.project.beats if opening else None,
                                  found=opening.project.found_beats if opening else None)
            if self._adding:
                self._suggestions.set_song(self._tracks, lambda seconds: seconds)
            else:  # parts that were already named need no suggestion, unless asked for
                self._suggestions.set_song(self._tracks)
                self._suggestions.setShown(not (opening and opening.project.parts))
            if self._adding:  # what was missing may be back
                self._lyrics.set_recording(self._recorded(), cuts)
                paths = {entry.path for entry in self._model.entries()}
                self._unloaded = [item for item in self._unloaded if item[1].path not in paths]
            else:
                self._opened(opening, entries)
                if self._settings.downloadLyrics:
                    self._lyrics.look_up()
            self._check_modified()
            self.projectChanged.emit()
            self.cutsChanged.emit()
        if thread.errors:
            self._show_more(*thread.errors)
        self._set_loading("")
        thread.deleteLater()

    def _opened(self, opening, loaded):
        """Finish opening a song, from a project or not."""
        self._unloaded = []
        title = self._title or (opening.path.stem if opening else "")
        if not title and len(self._tracks) == 1:
            title = self._tracks[0].name
        self._lyrics.set_song(title, self._recorded(), self._cuts,
                              opening.project.lyrics if opening else None)
        if not opening:
            self._project_path = None
            self._parts.set_parts([])
            self._set_project(None, None)
            return
        loaded = list(loaded)
        for position, entry in enumerate(opening.project.tracks):
            if loaded and entry is loaded[0]:
                del loaded[0]
            else:
                self._unloaded.append((position, entry))
        self._parts.set_parts(opening.project.parts)
        # Files found elsewhere are worth saving.
        self._set_project(opening.path, None if opening.located else self._state())

    def _use_library(self, action, *args):
        """Read or change the library. A failure is told by libraryProblem, but stops nothing."""
        self._library_problem = ""
        try:
            action(*args)
        except LibraryError as error:
            self._library_problem = str(error)
        self.recentsChanged.emit()

    def _list_library(self):
        by_label = self._library_sort == "label"
        songs = (self._library.grouped() if by_label
                 else [("", song) for song in self._library.sorted(self._library_sort)])
        statuses = {path: status(path) for path in {song.path for _, song in songs}}
        previous = None
        self._library_rows = []
        for group, song in songs:
            self._library_rows.append({
                "path": song.path, "name": song.name, "folder": os.path.dirname(song.path),
                "labels": list(song.labels), "used": song.used, "status": statuses[song.path],
                "group": group, "startsGroup": by_label and group != previous})
            previous = group
        self.libraryChanged.emit()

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
