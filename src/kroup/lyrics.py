"""The lyrics of the open song for the interface: finds them, and tells what is sung.

Their times are those of the recording, so that they stay with the music whatever
is cut. The interface is given those of the song.
"""

from bisect import bisect_right
from dataclasses import replace

from PySide6.QtCore import Property, QObject, Signal, Slot

from kroup.audio.cuts import to_recording, to_song
from kroup.lrc import choose, query
from kroup.project import LyricSheet

LONGEST = 10  # seconds a line is shown, when nothing tells that it ended


class Lyrics(QObject):
    changed = Signal()
    currentChanged = Signal()
    searchChanged = Signal()

    def __init__(self, transport, source=None, parent=None):
        """Without a source, lyrics are only those of the projects."""
        super().__init__(parent)
        self._transport = transport
        self._source = source
        self._title = ""
        self._cuts = ()
        self._recorded = 0  # frames
        self._sheet = None  # None if unknown, without lines if the user wants none
        self._chosen = False
        self._lines = []  # those of the song, for the interface
        self._starts = []
        self._current, self._next = -1, -1
        self._results = []
        self._state = ""
        self._problem = ""
        transport.changed.connect(self._follow)

    def set_song(self, title, recorded, cuts, sheet=None):
        """Another song, once the transport knows it. `sheet` is what its project has."""
        self._cancel()
        self._title, self._recorded, self._cuts = title, recorded, cuts
        self._results = []
        self._set_state("")
        self._set_sheet(sheet, chosen=False)

    def set_recording(self, recorded, cuts):
        """The same song, with other cuts or tracks."""
        self._recorded, self._cuts = recorded, cuts
        self._place()

    def look_up(self):
        """Look for the lyrics of the song, and take them if they are surely the right ones."""
        if self._sheet is None and query(self._title):
            self._search(self._title, self._take_best)

    def close(self):
        self._cancel()

    @property
    def sheet(self):
        """What to save in a project."""
        return self._sheet

    @property
    def chosen(self):
        """Whether the user chose, moved or removed them."""
        return self._chosen

    @Property("QVariantList", notify=changed)
    def lines(self):
        """The lines sung in what remains of the song."""
        return self._lines

    @Property(str, notify=changed)
    def name(self):
        """Whose lyrics these are."""
        return " – ".join(filter(None, [self._sheet.artist, self._sheet.title])) if self.known else ""

    @Property(bool, notify=changed)
    def known(self):
        return self._sheet is not None and bool(self._sheet.lines)

    @Property(bool, notify=changed)
    def removed(self):
        """Whether the user wants no lyrics for this song."""
        return self._sheet is not None and not self.known

    @Property(int, notify=currentChanged)
    def current(self):
        """The index of the line being sung, or -1."""
        return self._current

    @Property(int, notify=currentChanged)
    def next(self):
        """The index of the line to be sung next, or -1."""
        return self._next

    @Property(str, notify=searchChanged)
    def state(self):
        """How the last search went: "searching", "found", "unsure", "nothing", "failed" or ""."""
        return self._state

    @Property(str, notify=searchChanged)
    def problem(self):
        """Why the search failed."""
        return self._problem

    @Property("QVariantList", notify=searchChanged)
    def results(self):
        return [{"title": lyrics.title, "artist": lyrics.artist, "duration": lyrics.duration,
                 "start": next(line.text for line in lyrics.lines if line.text)}
                for lyrics in self._results]

    @Property(str, notify=changed)
    def title(self):
        """What to look for."""
        return self._title

    @Slot(str)
    def search(self, text):
        """Look for lyrics to choose from."""
        if query(text):
            self._search(text, lambda: self._set_state("found" if self._results else "nothing"))

    @Slot(int)
    def choose(self, index):
        """Take one of the results."""
        if 0 <= index < len(self._results):
            self._take(index, chosen=True)

    @Slot(float)
    def shift(self, seconds):
        """Move all the lines, later if positive."""
        if self.known:
            lines = tuple(replace(line, time=round(line.time + seconds, 3))
                          for line in self._sheet.lines)
            self._set_sheet(replace(self._sheet, lines=lines), chosen=True)

    @Slot()
    def startHere(self):
        """Move all the lines, so that the first one is sung at the playhead."""
        if self.known:
            rate = self._transport.rate
            here = to_recording(round(self._transport.position * rate), self._cuts) / rate
            self.shift(here - next(line.time for line in self._sheet.lines if line.text))

    @Slot()
    def remove(self):
        """No lyrics for this song, even when it is opened again."""
        self._cancel()
        self._set_state("")
        self._set_sheet(LyricSheet(), chosen=True)

    def _search(self, text, done):
        if self._source is None:
            return
        self._results = []
        self._set_state("searching")

        def answered(found, error):
            self._results = found
            if error:
                self._set_state("failed", error)
            else:
                done()
        self._source.search(query(text), answered)

    def _cancel(self):
        if self._source is not None:
            self._source.cancel()

    def _durations(self):
        """How long the song and its recording last: either may be the usual one."""
        return self._transport.duration, self._recorded / self._transport.rate

    def _take_best(self):
        best = choose(self._results, self._title, self._durations())
        if best is not None:
            self._set_state("found")
            self._take(best, chosen=False)
        else:
            self._set_state("unsure" if self._results else "nothing")

    def _take(self, index, chosen):
        lyrics = self._results[index]
        song, recording = (abs(lyrics.duration - duration) for duration in self._durations())
        # When what comes before the music was cut, the lyrics count from the music.
        start = to_recording(0, self._cuts) / self._transport.rate if song < recording else 0
        lines = tuple(replace(line, time=round(line.time + start, 3)) for line in lyrics.lines)
        self._set_sheet(LyricSheet(lyrics.title, lyrics.artist, lines), chosen)

    def _set_state(self, state, problem=""):
        self._state, self._problem = state, problem
        self.searchChanged.emit()

    def _set_sheet(self, sheet, chosen):
        self._sheet, self._chosen = sheet, chosen
        self._place()

    def _place(self):
        """Find where the lines are in the song."""
        rate = self._transport.rate
        lines = self._sheet.lines if self._sheet else ()
        self._lines = []
        for index, line in enumerate(lines):
            end = line.time + LONGEST
            for later in lines[index + 1:]:
                if later.time > line.time:  # otherwise they are sung together
                    end = min(end, later.time)
                    break
            start, end = (min(max(to_song(round(time * rate), self._cuts), 0), self._transport.frames)
                          for time in (line.time, end))
            if line.text and start < end:
                self._lines.append({"start": start / rate, "end": end / rate, "text": line.text})
        self._starts = [line["start"] for line in self._lines]
        self.changed.emit()
        self._follow()

    def _follow(self):
        """Tell which line is sung now."""
        position = self._transport.position + 1e-6
        after = bisect_right(self._starts, position)
        current = after - 1 if after and position < self._lines[after - 1]["end"] else -1
        upcoming = after if after < len(self._lines) else -1
        if (current, upcoming) != (self._current, self._next):
            self._current, self._next = current, upcoming
            self.currentChanged.emit()
