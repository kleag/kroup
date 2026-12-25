"""The songs known to Kroup: where their projects are, their label and last use.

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

VERSION = 1
SORTS = ("name", "label", "used")


class LibraryError(Exception):
    """The library cannot be read or saved. The message is for the user."""


class _Damaged(LibraryError):
    pass


@dataclass(frozen=True)
class Song:
    path: str
    label: str = ""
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
        """The songs by "name", by "label" (those without one last) or by "used" (latest first)."""
        def by_name(song):
            return _plain(song.name), song.path

        if order == "used":
            return sorted(self._songs.values(), key=lambda song: (-song.used, by_name(song)))
        if order == "label":
            return sorted(self._songs.values(),
                          key=lambda song: (not song.label, _plain(song.label), song.label, by_name(song)))
        return sorted(self._songs.values(), key=by_name)

    def labels(self):
        return sorted({song.label for song in self._songs.values() if song.label},
                      key=lambda label: (_plain(label), label))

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

    def set_label(self, path, label):
        """Label a song, as other songs spell it: "rock" joins "Rock"."""
        label = " ".join(label.split())

        def change(songs):
            if path in songs:
                spellings = {song.label.casefold(): song.label
                             for song in songs.values() if song.label and song.path != path}
                songs[path] = replace(songs[path], label=spellings.get(label.casefold(), label))
        self._change(change)

    def relocate(self, path, new_path):
        """The project of a song is now elsewhere. Joins the song already there, if any."""
        new_path = os.path.abspath(new_path)

        def change(songs):
            song = songs.pop(path, None)
            if song:
                there = songs.get(new_path, Song(new_path))
                songs[new_path] = Song(new_path, song.label or there.label, max(song.used, there.used))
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
        content = {"version": VERSION,
                   "songs": [{"path": song.path, "label": song.label, "used": song.used}
                             for song in self._songs.values()]}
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
    path, label, used = item["path"], item["label"], float(item["used"])
    if not (isinstance(path, str) and path and isinstance(label, str) and math.isfinite(used)):
        raise ValueError("wrong song")
    return Song(path, label, used)


def _plain(text):
    """For sorting: without case or accents."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()
