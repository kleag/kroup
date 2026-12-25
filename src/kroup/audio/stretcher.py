"""Change the speed of a sound without changing its pitch: a phase vocoder.

It adds overlapping windows of the song, closer together (slower) or further
apart (faster) in the song than in the output. Before each one is added, its phases are turned to continue the
sound already there. The turn is measured at each spectral peak and applied to
all the bins around it, which keeps attacks and timbre (phase locking).
"""

from math import ceil

import numpy as np

WINDOW_SECONDS = 0.093  # shorter blurs low notes, longer blurs attacks
OVERLAP = 4
SILENCE = 1e-20


class Stretcher:
    """Reads the song through `source(position, out)`, which adds to `out`.

    The source is given at each call and never kept, so that the tracks can be
    freed. The speed may change at any time.
    """

    def __init__(self, rate):
        self.window = 2 ** round(np.log2(max(rate * WINDOW_SECONDS, 64)))
        self.hop = self.window // OVERLAP
        shape = np.hanning(self.window + 1)[:-1, None].astype(np.float32)
        self._analysis = shape
        self._synthesis = shape / np.float32(OVERLAP * 3 / 8)  # sum of squares
        self.start(None, 1, 0)

    def start(self, source, speed, position):
        """Get ready to output the sound from `position`."""
        self._output = np.zeros((self.window, 2), dtype=np.float32)
        self._spectrum = None  # of the last window added
        self._used = self.hop  # frames of the first hop already given
        self._next = position - self.hop * speed  # centre of the next window
        # Centres of the last windows. The first hop of the output goes from
        # the first centre to the second.
        self._centres = [position] * (OVERLAP // 2 + 1)
        if source is not None:
            for _ in range(OVERLAP - 1):  # windows that start before `position`
                self._add_window(source, speed)

    @property
    def position(self):
        """Song position of the next output frame."""
        first, second = self._centres[:2]
        return first + (second - first) * self._used / self.hop

    def frames_to(self, distance, speed):
        """How many frames to output to move by this distance in the song, at least."""
        target = self.position + distance
        centres = [*self._centres, self._next]  # already decided, maybe at another speed
        frames = np.arange(len(centres)) * self.hop - self._used
        if target < centres[-1]:
            count = np.interp(target, centres, frames)
        else:
            count = frames[-1] + (target - centres[-1]) / speed
        return ceil(count - 1e-6)

    def render(self, source, speed, out):
        """Add the next frames to `out`."""
        done = 0
        while done < len(out):
            if self._used == self.hop:
                self._add_window(source, speed)
                self._used = 0
            count = min(self.hop - self._used, len(out) - done)
            out[done:done + count] += self._output[self._used:self._used + count]
            self._used += count
            done += count

    def _add_window(self, source, speed):
        centre = round(self._next)
        spectrum = self._read(source, centre)
        if self._spectrum is not None:
            # What the last window would be at normal speed.
            previous = self._read(source, centre - self.hop)
            spectrum *= _turn(spectrum, previous, self._spectrum)
        self._spectrum = spectrum
        self._output[:-self.hop] = self._output[self.hop:]
        self._output[-self.hop:] = 0
        self._output += np.fft.irfft(spectrum, self.window, axis=0) * self._synthesis
        self._centres = self._centres[1:] + [self._next]
        self._next += self.hop * speed

    def _read(self, source, centre):
        sound = np.zeros((self.window, 2), dtype=np.float32)
        start = centre - self.window // 2
        source(max(start, 0), sound[max(-start, 0):])
        return np.fft.rfft(sound * self._analysis, axis=0)


def _turn(spectrum, previous, output):
    """Rotation of each bin that makes `spectrum` follow `output`.

    `previous` is the song one hop before `spectrum`. Both channels turn
    together, which keeps the stereo image.
    """
    energy = (spectrum.real ** 2 + spectrum.imag ** 2).sum(axis=1)
    middle = energy[2:-2]
    peaks = 2 + np.flatnonzero(
        (middle > energy[1:-3]) & (middle >= energy[3:-1])
        & (middle > energy[:-4]) & (middle >= energy[4:]))
    if not len(peaks):
        return 1
    turn = (output[peaks] * previous[peaks].conj()).sum(axis=1)
    size = np.abs(turn)
    heard = size > SILENCE
    turn = np.where(heard, turn / np.where(heard, size, 1), 1)
    limits = (peaks[1:] + peaks[:-1] + 1) // 2
    widths = np.diff(limits, prepend=0, append=len(energy))
    return np.repeat(turn, widths)[:, None]
