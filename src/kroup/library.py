"""The songs known to Kroup: where their projects are, their labels and last use.

They are kept in a JSON file, read again before each change because another
window may have changed it. A song is known by the path of its project.
"""

import json
import math
import os
import time
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path

from kroup import project as project_file
from kroup.i18n import translate
from kroup.project import ProjectError

VERSION = 2  # 1 has a single label by song, and is still written when that is enough
SORTS = ("name", "label", "used")


class LibraryError(Exception):
    """The library cannot be read or saved. The message is for the user."""


class _Damaged(LibraryError):
    pass


@dataclass(frozen=True)
class Song:
    path: str
    labels: tuple[str, ...] = ()  # sorted
    used: float = 0.0  # in seconds since the epoch

    @property
    def name(self):
        return Path(self.path).stem


class Library:
    """Without a file to keep them, the songs are forgotten."""

    def __init__(self, file=None):
        self._file = Path(file) if file else None
        self._songs = {}  # by path

    def load(self):
        """Read the file, if there is one. Raises LibraryError."""
        if self._file is None:
            return
        try:
            content = json.loads(self._file.read_bytes())
            if content["version"] > VERSION:
                raise LibraryError(
                    translate("Library", "{}: made by a newer version of Kroup").format(self._file))
            self._songs = {song.path: song for song in map(_song, content["songs"])}
        except FileNotFoundError:
            if not self._songs:
                self._import_recent()
        except OSError as error:
            raise LibraryError(
                translate("Library", "{}: cannot be read ({})").format(self._file, error.strerror)) from error
        except (ValueError, TypeError, KeyError, RecursionError) as error:
            raise _Damaged(
                translate("Library", "{}: damaged library").format(self._file)) from error

    def sorted(self, order):
        """The songs by "name" or by "used" (latest first)."""
        if order == "used":
            return sorted(self._songs.values(), key=lambda song: (-song.used, _by_name(song)))
        return sorted(self._songs.values(), key=_by_name)

    def grouped(self):
        """Pairs of a label and a song, for each label of each song. Last, "" and those without any."""
        pairs = [(label, song) for song in self._songs.values() for label in song.labels or ("",)]
        return sorted(pairs, key=lambda pair: (not pair[0], _by_label(pair[0]), _by_name(pair[1])))

    def labels(self):
        return sorted({label for song in self._songs.values() for label in song.labels}, key=_by_label)

    def __contains__(self, path):
        return os.path.abspath(path) in self._songs

    # These raise LibraryError when the change cannot be saved.

    def touch(self, path):
        """This song is being used. Adds it if it is new."""
        path = os.path.abspath(path)

        def change(songs):
            songs[path] = replace(songs.get(path, Song(path)), used=time.time())
        self._change(change)

    def remove(self, path):
        """Forget a song. Its files are left alone."""
        self._change(lambda songs: songs.pop(path, None))

    def set_labels(self, path, labels):
        """Replace the labels of a song, as other songs spell them: "rock" joins "Rock"."""
        def change(songs):
            if path in songs:
                spellings = {label.casefold(): label for song in songs.values()
                             if song.path != path for label in song.labels}
                clean = [" ".join(label.split()) for label in labels]
                songs[path] = replace(songs[path], labels=_distinct(
                    spellings.get(label.casefold(), label) for label in clean if label))
        self._change(change)

    def relocate(self, path, new_path):
        """The project of a song is now elsewhere. A song already there is joined, with the labels of both."""
        new_path = os.path.abspath(new_path)

        def change(songs):
            song = songs.pop(path, None)
            if song:
                there = songs.get(new_path, Song(new_path))
                songs[new_path] = Song(new_path, _distinct(song.labels + there.labels),
                                       max(song.used, there.used))
        self._change(change)

    def _change(self, change):
        damaged = ""
        try:
            self.load()
        except _Damaged as error:
            damaged = translate("Library", "{}. It was kept as {}.").format(error, self._set_aside())
        change(self._songs)
        self._write()
        if damaged:
            raise LibraryError(damaged)

    def _import_recent(self):
        """Start with the recent projects that Kroup listed before it had a library."""
        recent = self._file.with_name("recent.json")
        try:
            used = recent.stat().st_mtime
            songs = [Song(path, used=used - rank)  # the latest first
                     for rank, path in enumerate(json.loads(recent.read_bytes()))
                     if isinstance(path, str) and path]
        except (OSError, ValueError, TypeError):
            return
        self._songs = {song.path: song for song in songs}

    def _set_aside(self):
        """Rename the damaged file: its labels may still be recovered by hand."""
        number = 1
        while (kept := self._file.with_name(f"{self._file.name}.damaged{number}")).exists():
            number += 1
        try:
            self._file.rename(kept)
        except OSError as error:
            raise LibraryError(
                translate("Library", "{}: damaged, cannot be renamed ({})")
                .format(self._file, error.strerror)) from error
        return kept.name

    def _write(self):
        if self._file is None:
            return
        songs = self._songs.values()
        if any(len(song.labels) > 1 for song in songs):
            content = {"version": 2,
                       "songs": [{"path": song.path, "labels": song.labels, "used": song.used}
                                 for song in songs]}
        else:
            content = {"version": 1,
                       "songs": [{"path": song.path, "label": "".join(song.labels), "used": song.used}
                                 for song in songs]}
        temporary = self._file.with_name(f".{self._file.name}.{os.getpid()}.tmp")
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            try:
                temporary.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
                os.replace(temporary, self._file)
            except OSError:
                temporary.unlink(missing_ok=True)
                raise
        except OSError as error:
            raise LibraryError(
                translate("Library", "{}: cannot be saved ({})")
                .format(self._file, error.strerror)) from error


def status(path):
    """What is wrong with a song: "missing", "damaged", "incomplete" (some audio) or nothing."""
    if not os.path.isfile(path):
        return "missing"
    try:
        project = project_file.read(path)
    except ProjectError:
        return "damaged"
    return "" if all(os.path.isfile(track.path) for track in project.tracks) else "incomplete"


def _song(item):
    path, used = item["path"], float(item["used"])
    labels = item["labels"] if "labels" in item else [item["label"]]
    if not (isinstance(path, str) and path and math.isfinite(used)
            and isinstance(labels, list) and all(isinstance(label, str) for label in labels)):
        raise ValueError("wrong song")
    return Song(path, _distinct(filter(None, labels)), used)


def _distinct(labels):
    """Sorted, and only the first spelling of each."""
    spellings = {}
    for label in labels:
        spellings.setdefault(label.casefold(), label)
    return tuple(sorted(spellings.values(), key=_by_label))


def _by_name(song):
    return _plain(song.name), song.path


def _by_label(label):
    return _plain(label), label


def _plain(text):
    """For sorting: without case or accents."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()
