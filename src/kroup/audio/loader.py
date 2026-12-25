"""Decode audio files into shared memory, as stereo float32."""

import shutil
import sys
from dataclasses import dataclass, field
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

from .beat_detector import RATE as BEATS_RATE
from .cuts import join, kept_ranges, length
from .messages import QT_TRANSLATE_NOOP, Message
from .peaks import Peaks

CHANNELS = 2
FRAME_BYTES = CHANNELS * 4


class TrackError(Exception):
    """A file cannot be used as a track; its argument is a Message, for the user."""


@dataclass
class Track:
    """A decoded track. Whoever holds it must call release() once done."""

    path: Path
    frames: int  # without what is cut
    rate: int
    source_rate: int
    source_channels: int
    memory: SharedMemory
    name: str  # to show; the file name unless changed
    peaks: Peaks = field(compare=False, repr=False)
    # To find the beats: a copy, which does not keep the shared memory in use
    mono: np.ndarray = field(compare=False, repr=False)

    def __post_init__(self):
        self.recorded = self.frames  # frames in the shared memory, which is never cut
        self.ranges = ((0, self.frames),)  # those of the song
        self._whole = self.peaks, self.mono

    def cut(self, cuts):
        """Leave these cuts out, and only them: earlier ones are undone."""
        self.ranges = kept_ranges(cuts, self.recorded)
        self.frames = length(self.ranges)
        self.peaks, self.mono = self._whole
        if self.frames < self.recorded:
            scale = BEATS_RATE / self.rate
            self.peaks = self.peaks.cut(self.ranges)
            self.mono = join(self.mono, [(round(start * scale), round(end * scale))
                                         for start, end in self.ranges])

    def release(self):
        self.memory.close()
        self.memory.unlink()


def as_array(memory, frames):
    """View shared memory as a (frames, 2) array.

    While the view exists, memory.close() raises BufferError. That is only true
    with frombuffer: np.ndarray(buffer=...) would let the memory go away.
    """
    samples = np.frombuffer(memory.buf, np.float32, frames * CHANNELS)
    return samples.reshape(frames, CHANNELS)


def to_stereo(data):
    """Turn (frames, n) audio into (frames, 2)."""
    if data.shape[1] == CHANNELS:
        return data
    if data.shape[1] > CHANNELS:
        data = data.mean(axis=1, keepdims=True)
    return np.repeat(data, CHANNELS, axis=1)


def _allocate(size):
    # On Linux, writing to a full /dev/shm kills the process: check first.
    if sys.platform == "linux" and shutil.disk_usage("/dev/shm").free < size:
        raise TrackError(Message(QT_TRANSLATE_NOOP("audio", "not enough shared memory")))
    try:
        return SharedMemory(create=True, size=size)
    except OSError as error:
        raise TrackError(Message(
            QT_TRANSLATE_NOOP("audio", "cannot allocate memory: {error}"), error=error)) from error


def _read(path):
    if not path.is_file():
        raise TrackError(Message(QT_TRANSLATE_NOOP("audio", "file not found")))
    try:
        return sf.read(path, dtype="float32", always_2d=True)
    except (sf.SoundFileError, OSError) as error:
        raise TrackError(Message(QT_TRANSLATE_NOOP("audio", "not a readable audio file"))) from error


def _join(left, right):
    """Make stereo audio of two mono channels, padding the shorter one."""
    data = np.zeros((max(len(left), len(right)), CHANNELS), np.float32)
    data[:len(left), 0] = left[:, 0]
    data[:len(right), 1] = right[:, 0]
    return data


def load_track(path, rate=None, right=None):
    """Decode a file, resampling it to `rate` if given and different.

    If `right` is given, the two files are the mono channels of the track.
    """
    path = Path(path)
    data, source_rate = _read(path)
    if right is not None:
        right_data, right_rate = _read(Path(right))
        if right_rate != source_rate or data.shape[1] != 1 or right_data.shape[1] != 1:
            raise TrackError(Message(
                QT_TRANSLATE_NOOP("audio", "does not go with {file}"), file=Path(right).name))
        data = _join(data, right_data)
    if not len(data):
        raise TrackError(Message(QT_TRANSLATE_NOOP("audio", "the file contains no audio")))
    source_channels = data.shape[1]
    data = to_stereo(data)
    rate = rate or source_rate
    if rate != source_rate:
        data = soxr.resample(data, source_rate, rate)
    peaks = Peaks(data, rate)
    mono = soxr.resample(data.mean(axis=1), rate, BEATS_RATE)
    memory = _allocate(len(data) * FRAME_BYTES)
    as_array(memory, len(data))[:] = data
    return Track(path, len(data), rate, source_rate, source_channels, memory,
                 path.stem, peaks, mono)
