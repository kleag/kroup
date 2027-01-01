"""Project files: the tracks of a song, how they are played, its parts and beats.

They are JSON, meant to be readable. Times are in seconds, of the
song as it was cut, except those of the cuts and the lyrics. The paths of the
tracks are relative to the project file, except on another Windows drive.
"""

import json
import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from kroup.i18n import translate

SUFFIX = ".kroup"
VERSION = 2  # 1 has no cuts, and is still written without them

_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


class ProjectError(Exception):
    """A project cannot be read or written; the message is meant for the user."""


@dataclass(frozen=True)
class TrackEntry:
    path: Path  # absolute
    muted: bool = False
    soloed: bool = False
    gain: float = 1.0


@dataclass(frozen=True)
class Part:
    """A named part of the song."""

    name: str
    color: str  # #rrggbb
    notes: str
    start: float
    end: float


@dataclass(frozen=True)
class SavedBeats:
    """The beats of the song, either found or corrected by the user."""

    times: tuple[float, ...]
    firsts: tuple[int, ...]  # indexes of the first beat of each bar


@dataclass(frozen=True)
class LyricLine:
    time: float  # in the files, whatever is cut
    text: str  # empty when nothing is sung any more


@dataclass(frozen=True)
class LyricSheet:
    """The lyrics of the song. Without lines, the user wants none.

    When there are lines, at least one has a text.
    """

    title: str = ""
    artist: str = ""
    lines: tuple[LyricLine, ...] = ()


@dataclass(frozen=True)
class Project:
    tracks: tuple[TrackEntry, ...]
    parts: tuple[Part, ...] = ()
    speed: float = 1.0
    beats: SavedBeats | None = None  # None if the user did not correct them
    cuts: tuple[tuple[float, float], ...] = ()  # (start, end), in the files
    lyrics: LyricSheet | None = None  # None if unknown
    # Those found by Kroup, None if unknown. They can be found again: not a change.
    found_beats: SavedBeats | None = field(default=None, compare=False)


def is_project(path):
    return Path(path).suffix.lower() == SUFFIX


def write(path, project):
    """Write a project file, replacing it only once complete."""
    folder = os.path.dirname(os.path.abspath(path))
    content = {
        "version": 2 if project.cuts else 1,
        "speed": project.speed,
        "tracks": [{"path": _relative(track.path, folder), "muted": track.muted,
                    "soloed": track.soloed, "gain": track.gain}
                   for track in project.tracks],
        "parts": [{"name": part.name, "start": part.start, "end": part.end,
                   "color": part.color, "notes": part.notes} for part in project.parts],
    }
    if project.beats:
        content["beats"] = {"times": project.beats.times, "firsts": project.beats.firsts}
    if project.found_beats:  # older versions ignore them, and find them again
        content["found_beats"] = {"times": project.found_beats.times,
                                  "firsts": project.found_beats.firsts}
    if project.cuts:
        content["cuts"] = [{"start": start, "end": end} for start, end in project.cuts]
    if project.lyrics:
        content["lyrics"] = {
            "title": project.lyrics.title, "artist": project.lyrics.artist,
            "lines": [{"time": line.time, "text": line.text} for line in project.lyrics.lines]}
    target = Path(os.path.realpath(path))  # keeps a symbolic link
    temporary = target.with_name(f".{target.name}.tmp")
    try:
        data = json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        try:
            temporary.write_bytes(data.encode())
            os.replace(temporary, target)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise
    except OSError as error:
        raise ProjectError(
            translate("Project", "{}: cannot be saved ({})").format(path, error.strerror)) from error
    except UnicodeError as error:
        raise ProjectError(
            translate("Project", "{}: cannot be saved (a file name is not valid text)")
            .format(path)) from error


def read(path):
    """Read a project file. The tracks may be missing."""
    try:
        content = json.loads(Path(path).read_bytes())
    except FileNotFoundError as error:
        raise ProjectError(
            translate("Project", "{}: file not found").format(path)) from error
    except OSError as error:
        raise ProjectError(
            translate("Project", "{}: cannot be read ({})").format(path, error.strerror)) from error
    except (ValueError, RecursionError) as error:
        raise ProjectError(
            translate("Project", "{}: not a Kroup project").format(path)) from error
    try:
        version = _get(content, "version", int)
        if version > VERSION:
            raise ProjectError(
                translate("Project", "{}: made by a newer version of Kroup").format(path))
        folder = os.path.dirname(os.path.abspath(path))
        tracks = tuple(_track(item, folder) for item in _get(content, "tracks", list))
        if not tracks:
            raise ValueError("no track")
        return Project(tracks, tuple(map(_part, _get(content, "parts", list, []))),
                       _number(content, "speed", 1.0),
                       _beats(content["beats"]) if "beats" in content else None,
                       _cuts(_get(content, "cuts", list, [])),
                       _lyrics(content["lyrics"]) if "lyrics" in content else None,
                       _beats(content["found_beats"]) if "found_beats" in content else None)
    except ValueError as error:
        raise ProjectError(
            translate("Project", "{}: damaged project ({})").format(path, error)) from error


def _relative(path, folder):
    try:
        path = Path(os.path.relpath(path, folder))
    except ValueError:  # another drive
        pass
    return Path(path).as_posix()


def _get(item, key, kind, default=None):
    """A value of this type. Raises ValueError."""
    if not isinstance(item, dict):
        raise ValueError("unexpected structure")
    value = item.get(key, default)
    # For Python, True is also an int.
    if not isinstance(value, kind) or isinstance(value, bool) and kind is not bool:
        raise ValueError(f"wrong or missing {key}")
    return value


def _number(item, key, default=None):
    try:
        value = float(_get(item, key, (int, float), default))
    except OverflowError:
        value = math.inf
    if not math.isfinite(value):
        raise ValueError(f"wrong {key}")
    return value


def _track(item, folder):
    path = _get(item, "path", str)
    if not path:
        raise ValueError("empty path")
    return TrackEntry(Path(os.path.normpath(os.path.join(folder, path))),
                      _get(item, "muted", bool, False), _get(item, "soloed", bool, False),
                      _number(item, "gain", 1.0))


def _beats(item):
    times = tuple(_number({"beat": time}, "beat") for time in _get(item, "times", list))
    firsts = tuple(_get({"first beat": index}, "first beat", int)
                   for index in _get(item, "firsts", list))
    for values, end in (times, math.inf), (firsts, len(times)):
        rising = all(a < b for a, b in zip(values, values[1:]))
        if values and not (rising and 0 <= values[0] and values[-1] < end):
            raise ValueError("wrong beats")
    return SavedBeats(times, firsts)


def _cuts(items):
    cuts = tuple((_number(item, "start"), _number(item, "end")) for item in items)
    times = [time for cut in cuts for time in cut]
    if times and not (times[0] >= 0 and all(start < end for start, end in cuts)
                      and all(a <= b for a, b in zip(times, times[1:]))):
        raise ValueError("wrong cuts")
    return cuts


def _lyrics(item):
    lines = tuple(LyricLine(_number(line, "time"), _get(line, "text", str))
                  for line in _get(item, "lines", list))
    if any(a.time > b.time for a, b in zip(lines, lines[1:])):
        raise ValueError("wrong lyrics")
    if lines and not any(line.text for line in lines):
        raise ValueError("empty lyrics")
    return LyricSheet(_get(item, "title", str, ""), _get(item, "artist", str, ""), lines)


def _part(item):
    part = Part(_get(item, "name", str), _get(item, "color", str),
                _get(item, "notes", str, ""), _number(item, "start"), _number(item, "end"))
    if not 0 <= part.start < part.end:
        raise ValueError(f"wrong times for {part.name}")
    if not _COLOR.fullmatch(part.color):
        raise ValueError(f"wrong color for {part.name}")
    return part
