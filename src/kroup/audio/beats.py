"""The beats of a song: where they are, which ones start a bar, and corrections.

The tempo of a real recording drifts, so this is a list of positions, in frames
of the song. beat_detector.py tells how likely a beat is at each moment.
"""

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

FPS = 50  # moments per second of an activation
NEAR = 3  # moments; closer beats than this are the same one
AROUND = 4  # intervals on each side that make the tempo of one of them
LONGEST_GAP = 8  # beats; the music may have stopped in a longer one
DEFAULT_BAR = 4  # beats, when nothing tells
STIFFNESS = 40  # how much following a tapped tempo costs when it changes


class Activation(NamedTuple):
    """How likely a beat and the first beat of a bar are at each moment, as logits."""

    beat: np.ndarray
    first: np.ndarray


@dataclass(frozen=True, eq=False)
class Beats:
    """Beats, in order. Corrections return new ones."""

    positions: np.ndarray  # frames of the song
    firsts: np.ndarray  # indexes of the first beat of each bar

    def __len__(self):
        return len(self.positions)

    @property
    def bar(self):
        """The usual number of beats in a bar, 0 if unknown."""
        lengths = np.diff(self.firsts)
        return int(np.bincount(lengths).argmax()) if len(lengths) else 0

    def periods(self):
        """The duration of each interval, in frames, evened out over a few beats."""
        intervals = np.diff(self.positions)
        periods = np.zeros(len(intervals))
        for index in range(len(intervals)):
            near = intervals[max(0, index - AROUND):index + AROUND + 1]
            median = np.median(near)
            # Without the pauses, nor the beats that were missed
            periods[index] = near[abs(near - median) <= 0.2 * median].mean()
        return periods

    def doubled(self):
        """Add a beat between each two. Bars start at the same places."""
        if len(self) < 2:
            return self
        positions = np.empty(2 * len(self) - 1, np.int64)
        positions[::2] = self.positions
        positions[1::2] = (self.positions[:-1] + self.positions[1:]) // 2
        return Beats(positions, 2 * self.firsts)

    def halved(self):
        """Keep every other beat, starting from the first beats of bars.

        Two bars with an odd number of beats become a single one.
        """
        if len(self) < 4:
            return self
        firsts = set(self.firsts.tolist())
        start = int(self.firsts[0]) if len(self.firsts) else 0
        kept = list(range(start % 2, start + 1, 2))
        kept_firsts = [len(kept) - 1] if firsts else []
        while kept[-1] + 2 < len(self):
            beat = kept[-1] + 2
            skipped = beat - 1
            if skipped in firsts:  # merge its bar with the last one, or start there
                following = next((first for first in range(skipped + 1, len(self))
                                  if first in firsts), skipped + 1)
                if (following - skipped) % 2 == 0:
                    if len(kept) > 1 and kept_firsts[-1] != len(kept) - 1:
                        kept.pop()  # three beats become an interval rather than one
                    beat = skipped
            kept.append(beat)
            if beat in firsts:
                kept_firsts.append(len(kept) - 1)
        return Beats(self.positions[kept], np.array(kept_firsts, np.int64))

    def with_firsts_moved(self, step):
        """Start every bar a beat later (1) or earlier (-1)."""
        if not len(self.firsts):
            return self
        bar = self.bar or DEFAULT_BAR
        firsts = [self.firsts[0] - bar, *self.firsts, self.firsts[-1] + bar]
        firsts = np.array(firsts) + step
        # Those added are only for the end that is left without a bar
        if step > 0:
            firsts = firsts[:-1]
        else:
            firsts = firsts[1:]
        return Beats(self.positions, firsts[(firsts >= 0) & (firsts < len(self))])

    def shifted(self, frames, end):
        """Move all the beats, dropping those that leave the song."""
        positions = self.positions + frames
        inside = (positions >= 0) & (positions < end)
        dropped = int(np.argmax(inside)) if inside.any() else 0
        firsts = self.firsts[inside[self.firsts]] - dropped
        return Beats(positions[inside], firsts)


NO_BEATS = Beats(np.zeros(0, np.int64), np.zeros(0, np.int64))


def _peaks(logits):
    """Moments that are likelier than not, and than those near them."""
    padded = np.pad(logits, NEAR, constant_values=-np.inf)
    highest = np.lib.stride_tricks.sliding_window_view(padded, 2 * NEAR + 1).max(axis=1)
    peaks = np.flatnonzero((logits == highest) & (logits > 0))
    return peaks[np.diff(peaks, prepend=-NEAR - 1) > NEAR]  # one for equal neighbours


def _refine(logits, peaks):
    """Place peaks between two moments, at the top of a parabola."""
    padded = np.pad(logits.astype(float), 1, mode="edge")
    before, top, after = padded[peaks], padded[peaks + 1], padded[peaks + 2]
    curve = before - 2 * top + after
    offset = np.divide(before - after, 2 * curve, out=np.zeros(len(peaks)), where=curve < 0)
    return np.clip(peaks + np.clip(offset, -0.5, 0.5), 0, len(logits) - 1)


def _fill_gaps(moments):
    """Add the beats missing between others, where the tempo tells their places."""
    intervals = np.diff(moments)
    filled = [moments[:1]]
    for index, interval in enumerate(intervals):
        near = np.r_[intervals[max(0, index - AROUND):index],
                     intervals[index + 1:index + AROUND + 1]]
        period = np.median(near) if len(near) else interval
        count = round(interval / period)
        if not (1 < count <= LONGEST_GAP and abs(interval / count - period) < 0.1 * period):
            count = 1
        filled.append(moments[index] + interval * np.arange(1, count + 1) / count)
    return np.concatenate(filled)


def _nearest(moments, wanted):
    """Indexes of the moments nearest to the wanted ones, without repetition."""
    if not len(moments):
        return np.zeros(0, np.int64)
    after = np.clip(np.searchsorted(moments, wanted), 1, max(len(moments) - 1, 1))
    after = np.minimum(after, len(moments) - 1)
    before = np.maximum(after - 1, 0)
    return np.unique(np.where(wanted - moments[before] <= moments[after] - wanted, before, after))


def find_beats(activation, rate):
    """Return the beats of a song at `rate`, from how likely they are."""
    peaks = _peaks(activation.beat)
    if len(peaks) < 2:
        return NO_BEATS
    moments = _fill_gaps(_refine(activation.beat, peaks))
    beats = Beats(np.rint(moments * rate / FPS).astype(np.int64),
                  _nearest(moments, _peaks(activation.first)))
    bar = beats.bar
    if bar > 1:  # split the bars whose neighbour was missed
        extra = [np.arange(first, following, bar)
                 for first, following in zip(beats.firsts, beats.firsts[1:])
                 if (following - first) % bar == 0]
        beats = Beats(beats.positions, np.unique(np.concatenate([beats.firsts, *extra])))
    return beats


def follow_taps(taps, activation, beats, rate):
    """Return beats at the tempo of these taps, all along the song.

    `taps` are at least two positions in frames. Between and beyond them, beats
    follow the activation as far as the tempo allows. Bars start where they did
    in `beats`.
    """
    taps = np.asarray(taps, float) * FPS / rate
    period = (taps[-1] - taps[0]) / (len(taps) - 1)
    # Clipped because exp() overflows
    score = sum(1 / (1 + np.exp(-np.clip(logits, -50, 50).astype(float))) for logits in activation)
    now = np.arange(len(score))
    for tap in taps:
        score += 2 * np.exp(-0.5 * ((now - tap) / (0.15 * period)) ** 2)
    # The best way to reach each moment, then back from the best end
    steps = np.arange(max(1, int(period / 1.5)), int(period * 1.5) + 2)
    costs = STIFFNESS * np.log(steps / period) ** 2
    origins = np.full(len(score), -1)
    for moment in range(steps[0], len(score)):
        reachable = steps[:np.searchsorted(steps, moment, "right")]
        gains = score[moment - reachable] - costs[:len(reachable)]
        best = gains.argmax()
        if gains[best] > 0:
            score[moment] += gains[best]
            origins[moment] = moment - reachable[best]
    tail = max(0, len(score) - round(period))
    path = [tail + int(score[tail:].argmax())]
    while origins[path[-1]] >= 0:
        path.append(origins[path[-1]])
    moments = np.array(path[::-1])
    positions = np.rint(_refine(activation.beat, moments) * rate / FPS).astype(np.int64)
    if len(beats.firsts):
        firsts = _nearest(positions, beats.positions[beats.firsts])
    else:
        first = _nearest(moments, taps[:1])[0]
        firsts = np.arange(first % DEFAULT_BAR, len(positions), DEFAULT_BAR)
    return Beats(positions, firsts)
