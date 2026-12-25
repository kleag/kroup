"""Guess where the parts of a song start, from how its bars sound.

A part tends to start where the bars that follow are like each other but unlike
those before, and to last 4, 8 or 16 bars. The bars are those of beats.py.
"""

import numpy as np

from .beat_detector import spectrogram
from .beats import FPS

SLICES = 4  # of each bar, whatever its beats, to tell its rhythm
DETAILS = 24  # numbers that are enough to describe a bar
SIDES = ((4, 0.35), (8, 0.35), (16, 0.3))  # bars compared on each side, and their weights
CHANGE = 0.2  # weight of what changes from one bar to the next
FEWEST = 8  # bars in a song that is worth dividing
LONGEST = 48  # bars in a part
ENOUGH = 0.3  # how unusual a change must be, in standard deviations
FLAT = 1e-3  # when all the bars are the same, e.g. silent


def listen(mono):
    """Return the spectrum find_sections() takes, of mono audio at the rate of the beat detector.

    The logarithm that suits the beats hides the parts: it makes faint sounds matter
    as much as loud ones.
    """
    return np.sqrt(np.expm1(spectrogram(mono)) / 1000)


def find_sections(spectrum, bars):
    """Return which bars start a part, as indexes, the first one included.

    `spectrum` comes from listen(). `bars` are the
    seconds where bars start. There is nothing to return when nothing changes.
    """
    if len(bars) <= FEWEST:
        return []
    sounds = _describe(spectrum, np.asarray(bars))
    if sounds is None:
        return []
    return _divide(_novelty(sounds))


def _describe(spectrum, bars):
    """How each bar differs from the usual one, as unit vectors. None if they do not."""
    edges = np.append(bars, len(spectrum) / FPS)  # the last bar goes on to the end
    # but its slices are as long as those of the others
    lengths = np.minimum(np.diff(edges), 2 * np.median(np.diff(bars)))
    rows = []
    for start, length in zip(bars, lengths):
        moments = np.rint((start + length * np.arange(SLICES + 1) / SLICES) * FPS).astype(int)
        moments = np.clip(moments, 0, len(spectrum) - 1)
        rows.append(np.concatenate([spectrum[first:max(last, first + 1)].mean(axis=0)
                                    for first, last in zip(moments, moments[1:])]))
    rows = np.array(rows, float)
    rows -= rows.mean(axis=0)
    if abs(rows).max() < FLAT:
        return None
    left, sizes, _ = np.linalg.svd(rows, full_matrices=False)
    rows = left[:, :DETAILS] * sizes[:DETAILS]
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-9)


def _standard(values):
    return (values - values.mean()) / max(values.std(), 1e-9)


def _novelty(sounds):
    """How much each bar looks like the start of something, in standard deviations."""
    count = len(sounds)
    alike = sounds @ sounds.T
    total = np.zeros(count)
    for side, weight in SIDES:
        found = np.zeros(count)
        for bar in range(1, count):
            near = np.arange(max(0, bar - side), min(count, bar + side))
            taper = np.exp(-0.5 * ((near - bar + 0.5) / (side / 2)) ** 2)
            before = near < bar
            weights = np.outer(taper, taper)
            same = before[:, None] == before
            values = alike[near[0]:near[-1] + 1, near[0]:near[-1] + 1]
            found[bar] = (np.average(values[same], weights=weights[same])
                          - np.average(values[~same], weights=weights[~same]))
        total += weight * _standard(found)
    change = np.append(0, 1 - np.sum(sounds[1:] * sounds[:-1], axis=1))
    return _standard(total + CHANGE * _standard(change))


def _oddity(length):
    """What a part of this many bars costs."""
    cost = 0 if length % 8 == 0 else 0.4 if length % 4 == 0 else 0.9 if length % 2 == 0 else 1.6
    if length < 8:
        cost += 0.8 * np.log2(8 / length)
    elif length > 16:
        cost += 0.5 * np.log2(length / 16)
    return cost


def _divide(novelty):
    """The best starts: where the novelty is, for parts of usual lengths."""
    count = len(novelty)
    costs = [0, *map(_oddity, range(1, LONGEST + 1))]
    best = np.full(count + 1, -np.inf)
    best[0] = 0
    origins = np.zeros(count + 1, int)
    for end in range(1, count + 1):
        gain = novelty[end] - ENOUGH if end < count else 0
        for start in range(max(0, end - LONGEST), end):
            # The first and last parts are often irregular
            cost = costs[end - start] * (0.4 if start == 0 or end == count else 1)
            if best[start] - cost + gain > best[end]:
                best[end] = best[start] - cost + gain
                origins[end] = start
    starts = [int(origins[count])]
    while starts[-1]:
        starts.append(int(origins[starts[-1]]))
    return starts[::-1]
