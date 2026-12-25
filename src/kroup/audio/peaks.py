"""Lowest and highest samples of a track, at several resolutions.

They are computed once, when loading, so that drawing never reads the samples.
"""

import numpy as np

from .cuts import length

FINEST = 32  # frames summarized by a peak of the first level
RATIO = 4  # peaks of a level summarized by a peak of the next one


def _reduce(low, high, size):
    starts = np.arange(0, len(low), size)
    return np.minimum.reduceat(low, starts), np.maximum.reduceat(high, starts)


class Peaks:
    def __init__(self, data, rate):
        """Summarize (frames, 2) audio, both channels together."""
        self._summarize(rate, len(data), *_reduce(np.minimum(data[:, 0], data[:, 1]),
                                                  np.maximum(data[:, 0], data[:, 1]), FINEST))

    def cut(self, ranges):
        """The peaks of these ranges of frames, one after the other.

        They are made of the finest ones, so they are up to one of them away.
        """
        _, low, high = self.levels[0]
        frames = length(ranges)
        wanted = np.arange(0, frames, FINEST)
        first = 0
        for start, end in ranges:
            last = first + end - start
            index = slice(-(-first // FINEST), -(-last // FINEST))
            wanted[index] += start - first
            first = last
        peaks = Peaks.__new__(Peaks)
        peaks._summarize(self.rate, frames, low[wanted // FINEST], high[wanted // FINEST])
        return peaks

    def _summarize(self, rate, frames, low, high):
        self.rate = rate
        self.frames = frames
        self.levels = [(FINEST, low, high)]
        while len(low) > RATIO:
            low, high = _reduce(low, high, RATIO)
            self.levels.append((self.levels[-1][0] * RATIO, low, high))
        self.loudest = float(max(-low.min(initial=0), high.max(initial=0)))

    def columns(self, start, step, count):
        """Return the lowest and highest samples of `count` drawing columns.

        The first one starts at `start` and each lasts `step`, in seconds.
        There are fewer columns when the track ends before the last one.
        """
        frames = step * self.rate
        # Several peaks per column, to place its edges within a fraction of it
        size, low, high = next(
            (level for level in reversed(self.levels) if level[0] * RATIO <= frames),
            self.levels[0])
        edges = start * self.rate + np.arange(count + 1) * frames
        visible = np.count_nonzero(edges[:-1] < self.frames - 1e-3)
        if not visible:
            return low[:0], high[:0]
        edges = np.where(edges < self.frames - 1e-3, (edges + 1e-3) // size, len(low))
        edges = edges.astype(np.int64)
        starts = edges[:visible]
        # When zoomed in further than the finest peaks, columns share a peak:
        # reduceat() then gives that peak to each of them.
        end = max(edges[visible], starts[-1] + 1)
        return (np.minimum.reduceat(low[:end], starts),
                np.maximum.reduceat(high[:end], starts))
