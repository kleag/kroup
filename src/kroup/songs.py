"""Recognize the stems of a song from their file names.

Two patterns are known, both written by Yaas:
    Song title_bass.wav
    Song title_(bass)_BS-Roformer-SW.wav

Ardour splits the stereo files it imports into two mono ones, whose names end
with %L and %R. Such a pair is a single stem, known by its left file.
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

AUDIO_SUFFIXES = {".wav", ".flac", ".ogg", ".mp3", ".aif", ".aiff"}

# Only these names count: "my_recording.wav" is not the stem of a song.
INSTRUMENTS = (
    "vocals", "lead vocals", "backing vocals", "instrumental", "accompaniment",
    "other", "bass", "drums", "kick", "snare", "toms", "cymbals", "percussion",
    "guitar", "acoustic guitar", "electric guitar", "piano", "keys", "organ",
    "synth", "synthesizer", "strings", "woodwinds", "brass", "wind inst")
_INSTRUMENT = f"((?:no )?(?:{'|'.join(INSTRUMENTS)}))"
_PATTERNS = [re.compile(pattern, re.IGNORECASE | re.DOTALL) for pattern in (
    rf"(?P<title>.+)_\({_INSTRUMENT}\)_(?P<model>.+)",
    rf"(?P<title>.+)_{_INSTRUMENT}")]

_HALF = re.compile(r"(.+)%([LR])", re.DOTALL)


@dataclass(frozen=True)
class Stem:
    """What a file name tells."""

    title: str
    instrument: str
    model: str  # which separated the song, empty if unknown


@dataclass(frozen=True)
class Song:
    """The stems of a song that go together."""

    title: str
    variant: str  # tells apart several separations of the same song
    paths: tuple[Path, ...]
    instruments: tuple[str, ...]


def other_half(path):
    """The file with the other channel of a stereo pair, or None."""
    path = Path(path)
    match = _HALF.fullmatch(path.stem)
    if match:
        side = "R" if match[2] == "L" else "L"
        other = path.with_name(f"{match[1]}%{side}{path.suffix}")
        if other.is_file():
            return other
    return None


def join_halves(paths):
    """These paths, with only the left file of each stereo pair."""
    joined = []
    for path in map(Path, paths):
        other = other_half(path)
        if other:
            path = path if path.stem.endswith("%L") else other
            if path in joined:
                continue
        joined.append(path)
    return joined


def parse(path):
    """The Stem a file name describes, or None if it matches no pattern."""
    # macOS may decompose the accents.
    name = unicodedata.normalize("NFC", Path(path).stem)
    half = _HALF.fullmatch(name)
    if half:
        name = half[1]
    for pattern in _PATTERNS:
        match = pattern.fullmatch(name)
        if match:
            fields = match.groupdict()
            return Stem(fields["title"], match[2], fields.get("model", ""))
    return None


def find_songs(folder):
    """The songs directly in a folder, by title. Raises OSError.

    Stems from another model or in another format make another song: playing
    them together would double the instruments.
    """
    groups = {}
    files = [path for path in sorted(Path(folder).iterdir())
             if path.suffix.lower() in AUDIO_SUFFIXES and not path.name.startswith(".")]
    for path in join_halves(files):
        suffix = path.suffix.lower()
        if _HALF.fullmatch(path.stem):
            suffix = "%L%R" + suffix
        stem = parse(path)
        if stem:
            groups.setdefault((stem.title, stem.model + suffix), []).append(
                (path, stem.instrument))
    return [Song(title, variant, *zip(*stems)) for (title, variant), stems
            in sorted(groups.items(), key=lambda item: (item[0][0].casefold(), item[0]))]


def find_others(path):
    """The song a stem belongs to, without that stem, or None if it is alone."""
    [path] = join_halves([path])
    if parse(path) is None:
        return None
    try:
        songs = find_songs(path.parent)
    except OSError:
        return None
    for song in songs:
        others = [stem for stem in zip(song.paths, song.instruments) if stem[0] != path]
        if others and len(others) < len(song.paths):
            return Song(song.title, song.variant, *zip(*others))
    return None


def common_title(paths):
    """The title all the recognized files share, empty if there is none."""
    titles = {stem.title for stem in map(parse, paths) if stem}
    return titles.pop() if len(titles) == 1 else ""


def track_name(path, title, taken=()):
    """The instrument for a stem of this song, otherwise the file name.

    An instrument already in `taken` would not tell the tracks apart.
    """
    stem = parse(path)
    if stem and stem.title == title and stem.instrument not in taken:
        return stem.instrument
    name = Path(path).stem
    return name[:-2] if other_half(path) else name
