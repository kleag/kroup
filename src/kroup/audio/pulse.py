"""The beats as the mixer needs them: where to stop, how to count in, the clicks."""

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from .beats import DEFAULT_BAR, NO_BEATS

ON_BEAT = 0.05  # in beats; a bit after a beat still counts as on it
CLICK_SECONDS = 0.04
CLICK_LEVEL = 0.6
CLICK_PITCHES = 1200, 1800  # Hz; the second one starts the bars


class CountIn(NamedTuple):
    """Clicks before the song starts from `at`. Everything is in frames of the song."""

    at: int
    length: int
    clicks: tuple  # (position, whether it starts a bar), from at - length


class Place(NamedTuple):
    """A beat, as musicians count: the bars and their beats start from 1."""

    bar: int  # 0 before the first bar, and in a count-in
    beat: int  # 0 where there is none, before the first beat or after the last one
    beats: int  # in this bar, 0 if the bars are unknown


NOWHERE = Place(0, 0, 0)


@dataclass(frozen=True, eq=False)
class Pulse:
    positions: np.ndarray
    firsts: np.ndarray  # indexes of the first beat of each bar
    periods: np.ndarray  # frames, for each interval between beats
    bar: int  # beats

    @classmethod
    def of(cls, beats):
        return cls(beats.positions, beats.firsts, beats.periods(), beats.bar or DEFAULT_BAR)

    def __bool__(self):
        return len(self.periods) > 0

    def period(self, beat):
        """The duration of a beat, given its index."""
        return self.periods[min(max(beat, 0), len(self.periods) - 1)]

    def following(self, position, unit):
        """The first beat, or first "bar", after a position. None if it is far away."""
        if not self:
            return None
        whole_bars = unit == "bar" and len(self.firsts) > 0
        lines = self.positions[self.firsts] if whole_bars else self.positions
        index = np.searchsorted(lines, position, "right")
        if index == len(lines):
            return None
        period = self.period(np.searchsorted(self.positions, position, "right") - 1)
        far = 2 * period * (self.bar if whole_bars else 1)
        return int(lines[index]) if lines[index] - position <= far else None

    def count_in(self, at, bars):
        """Count this many bars before a position, in time with the beats that follow it."""
        if not self or not bars:
            return None
        beat = min(np.searchsorted(self.positions, at - ON_BEAT * self.period(0)),
                   len(self.positions) - 1)
        period = self.period(beat)
        nearest = np.floor((self.positions[beat] - at) / period + ON_BEAT) + 1
        steps = nearest + np.arange(bars * self.bar)[::-1]
        clicks = np.rint(self.positions[beat] - steps * period).astype(int).tolist()
        before = max(np.searchsorted(self.firsts, beat, "right") - 1, 0)
        first = self.firsts[before] if len(self.firsts) else beat
        accents = ((beat - first - steps) % self.bar == 0).tolist()
        return CountIn(at, at - clicks[0], tuple(zip(clicks, accents)))

    def place(self, position):
        """The beat being heard at a position."""
        if not self or not len(self.firsts):
            return NOWHERE
        beat = int(np.searchsorted(self.positions, position, "right")) - 1
        bar = int(np.searchsorted(self.firsts, beat, "right"))
        if not bar:  # these beats lead to the first bar
            number = (beat - int(self.firsts[0])) % self.bar + 1 if beat >= 0 else 0
            return Place(0, number, self.bar)
        first = int(self.firsts[bar - 1])
        number = beat - first + 1
        if bar < len(self.firsts):
            return Place(bar, number, int(self.firsts[bar]) - first)
        if beat == len(self.positions) - 1 and position >= self.positions[-1] + self.period(beat):
            number = 0
        return Place(bar, number, max(self.bar, len(self.positions) - first))

    def count_in_place(self, position, at, bars):
        """The same during the count-in of this many bars that leads to `at`."""
        count = self.count_in(at, bars)
        if not count or not len(self.firsts):
            return NOWHERE
        clicked = sum(click <= position for click, _ in count.clicks)
        first = [accent for _, accent in count.clicks].index(True)
        return Place(0, (max(clicked - 1, 0) - first) % self.bar + 1, self.bar)

    def between(self, start, end):
        """The beats from start to end, excluded, like the clicks of a count-in."""
        beats = range(*np.searchsorted(self.positions, (start, end)))
        for beat in beats:
            index = np.searchsorted(self.firsts, beat)
            accent = index < len(self.firsts) and self.firsts[index] == beat
            yield int(self.positions[beat]), bool(accent)


NO_PULSE = Pulse.of(NO_BEATS)


def click_sounds(rate):
    """The sounds of a beat and of the first beat of a bar."""
    time = np.arange(round(CLICK_SECONDS * rate)) / rate
    shape = CLICK_LEVEL * np.exp(-time * 120) * np.linspace(1, 0, len(time))
    return [np.repeat((shape * np.sin(2 * np.pi * pitch * time))[:, None], 2, axis=1)
            .astype(np.float32) for pitch in CLICK_PITCHES]
