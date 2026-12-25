"""Lyrics with the time of each line: the LRC format, and choosing those of a song."""

import math
import re
import unicodedata
from dataclasses import dataclass

from kroup.project import LyricLine

SAME_DURATION = 3  # seconds between two copies of the same recording

_TAGS = re.compile(r"((?:\[[^\[\]]*\]\s*)+)(.*)")
_TIME = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")
_OFFSET = re.compile(r"\s*\[offset:\s*([+-]?\d+)\s*\]\s*", re.IGNORECASE)
_WORD_TIME = re.compile(r"<\d+:\d+(?:[.:]\d+)?>")

_BRACKETS = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_NUMBER = re.compile(r"\s*\d{1,2}\s*[-.]\s*(?=\D)")  # of the track in its album
# These do not tell songs apart, or are written in many ways: Guns N' Roses.
_NOISE = {"a", "an", "and", "n", "the", "feat", "ft", "official", "video", "audio", "lyrics", "lyric",
          "remaster", "remastered", "remasterise", "hd", "hq"}


@dataclass(frozen=True)
class FoundLyrics:
    """The lyrics of one recording of a song."""

    title: str
    artist: str
    duration: float  # of the recording, in seconds
    lines: tuple[LyricLine, ...]


def parse_lrc(text):
    """The lines of LRC lyrics, in order. An empty one ends the one before."""
    lines, offset = [], 0
    for row in text.splitlines():
        match = _OFFSET.fullmatch(row)
        if match:
            offset = int(match[1]) / 1000  # positive for earlier lyrics
            continue
        match = _TAGS.match(row.strip())
        if match:
            words = " ".join(_WORD_TIME.sub("", match[2]).split())
            lines += [(int(minutes) * 60 + float(seconds.replace(":", ".")), words)
                      for minutes, seconds in _TIME.findall(match[1])]
    # Sorted by time only: lines sung together stay in their order.
    return tuple(LyricLine(round(time - offset, 3), words)
                 for time, words in sorted(lines, key=lambda line: line[0]))


def words_of(text):
    """The words of a title or a name, in a form that can be compared."""
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char) and char not in "'’`")
    return re.findall(r"[^\W_]+", text)


def query(title):
    """The words to look for, from the title of a song that may also have its artist.

    They are as written: without its marks, a word is another one in Japanese or Russian.
    """
    title = unicodedata.normalize("NFC", title)  # macOS may decompose the accents
    bare = _BRACKETS.sub(" ", _NUMBER.sub("", title, count=1))
    for text in bare, title:
        words = [word for word in re.split(r"[\s_]+", text) if not _NOISE.issuperset(words_of(word))]
        if words:
            return words
    return [word for word in title.split() if words_of(word)]


def choose(found, title, durations):
    """The index of the lyrics that are surely those of this song, or None.

    The words of their title must be in `title`, and all those of `title` in their
    title and artist. The recording must last one of these `durations`, as another
    one would not be sung at the same times. When `title` has no artist and several
    ones match, nothing tells which is right.
    """
    wanted, known = set(words_of(" ".join(query(title)))), set(words_of(title)) | _NOISE
    matching = []
    for index, lyrics in enumerate(found):
        names = set(words_of(lyrics.title)), set(words_of(lyrics.artist))
        gap = min((abs(lyrics.duration - duration) for duration in durations), default=math.inf)
        if gap <= SAME_DURATION and names[0] <= known and wanted <= names[0] | names[1]:
            matching.append((gap, index, *names))
    if not matching:
        return None
    _, best, _, artist = min(matching, key=lambda match: match[:2])
    has_artist = wanted - set.intersection(*(title for _, _, title, _ in matching))
    if not has_artist and any(artist != other and not artist & other - _NOISE
                              for _, _, _, other in matching):
        return None
    return best
