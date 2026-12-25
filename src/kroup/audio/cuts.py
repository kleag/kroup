"""The parts of a recording that are left out of the song. The files keep them.

Cuts are (start, end) pairs in frames of the recording, in order and apart from
each other. Everything else in Kroup counts in frames of the song, what remains.
"""

from bisect import bisect_right

import numpy as np

FADE_FRAMES = 256  # smooths out the joins (about 5 ms)


def merge(cuts):
    """Put cuts in order, joining those that touch each other."""
    merged = []
    for start, end in sorted(cuts):
        if merged and start <= merged[-1][1]:
            merged[-1] = merged[-1][0], max(end, merged[-1][1])
        else:
            merged.append((start, end))
    return tuple(merged)


def to_recording(position, cuts, ending=False):
    """Where a position of the song is in the recording.

    Where something was cut, it is after the cut, or before it for the `ending`
    of something.
    """
    for start, end in cuts:
        if position < start or ending and position == start:
            break
        position += end - start
    return position


def to_song(position, cuts):
    """Where a position of the recording is in the song. What was cut is where it was."""
    return position - sum(min(position, end) - start for start, end in cuts if start < position)


def cut_more(cuts, start, end):
    """Also cut from start to end, in frames of the song as already cut."""
    return merge([*cuts, (to_recording(start, cuts), to_recording(end, cuts, ending=True))])


def is_cut(position, cuts):
    """Whether a position of the recording is left out."""
    return any(start <= position < end for start, end in cuts)


def kept_ranges(cuts, frames):
    """What remains of a recording of this length, as (start, end) pairs."""
    kept, position = [], 0
    for start, end in [*cuts, (frames, frames)]:
        if position < min(start, frames):
            kept.append((position, min(start, frames)))
        position = max(position, end)
    return tuple(kept)


def length(ranges):
    return sum(end - start for start, end in ranges)


def join(data, ranges):
    """Copy these ranges of an array one after the other."""
    return np.concatenate([data[:0], *(data[start:end] for start, end in ranges)])


class CutAudio:
    """What remains of (frames, 2) audio, without copying it.

    It has a length and gives slices, which is all the mixer needs. The last
    frames before a cut fade into those before its end, like a loop does, so
    that the first sound that follows is untouched. The slices must not be
    written to: they may be the recording itself.
    """

    def __init__(self, data, ranges):
        self._data = data
        self._ranges = ranges
        self._starts = []  # of each range, in the song
        self._length = 0
        for start, end in ranges:
            self._starts.append(self._length)
            self._length += end - start

    def __len__(self):
        return self._length

    def __getitem__(self, frames):
        first, last, _ = frames.indices(self._length)
        if last <= first:
            return self._data[:0]
        index = bisect_right(self._starts, first) - 1
        pieces = []
        while first < last:
            end = min(last, self._starts[index] + self._size(index))
            pieces.append(self._piece(index, first - self._starts[index], end - self._starts[index]))
            first, index = end, index + 1
        return pieces[0] if len(pieces) == 1 else np.concatenate(pieces)

    def _size(self, index):
        start, end = self._ranges[index]
        return end - start

    def _piece(self, index, first, last):
        """Frames of a range, counted from its start."""
        start, end = self._ranges[index]
        size = end - start
        fade = min(FADE_FRAMES, size)
        sound = self._data[start + first:start + last]
        if index == 0 and start > 0 and first < fade:  # the song starts there
            sound = sound.copy()
            rising = sound[:fade - first]
            rising *= _ramp(first, len(rising), fade)
        if end < len(self._data) and last > size - fade:
            if sound.base is not None:
                sound = sound.copy()
            begin = max(first, size - fade)
            fading = sound[begin - first:]
            ramp = _ramp(begin - size + fade, len(fading), fade)
            fading *= 1 - ramp
            if index + 1 < len(self._ranges):
                lead = self._ranges[index + 1][0] - size + begin
                fading += self._data[lead:lead + len(fading)] * ramp
        return sound


def _ramp(first, frames, length):
    return np.arange(first, first + frames, dtype=np.float32)[:, None] / length


def cut_audio(data, ranges):
    """What the mixer plays of this audio: itself if nothing is cut."""
    return data if ranges == ((0, len(data)),) else CutAudio(data, ranges)
