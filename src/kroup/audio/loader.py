"""Decode audio files into shared memory, as stereo float32."""

import shutil
import sys
from dataclasses import dataclass, field
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

from .peaks import Peaks

CHANNELS = 2
FRAME_BYTES = CHANNELS * 4


class TrackError(Exception):
    """A file cannot be used as a track; the message is meant for the user."""


@dataclass
class Track:
    """A decoded track. Whoever holds it must call release() once done."""

    path: Path
    frames: int
    rate: int
    source_rate: int
    source_channels: int
    memory: SharedMemory
    peaks: Peaks = field(compare=False, repr=False)

    @property
    def name(self):
        return self.path.stem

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
        raise TrackError("not enough shared memory")
    try:
        return SharedMemory(create=True, size=size)
    except OSError as error:
        raise TrackError(f"cannot allocate memory: {error}") from error


def load_track(path, rate=None):
    """Decode a file, resampling it to `rate` if given and different."""
    path = Path(path)
    if not path.is_file():
        raise TrackError("file not found")
    try:
        data, source_rate = sf.read(path, dtype="float32", always_2d=True)
    except (sf.SoundFileError, OSError) as error:
        raise TrackError("not a readable audio file") from error
    if not len(data):
        raise TrackError("the file contains no audio")
    source_channels = data.shape[1]
    data = to_stereo(data)
    rate = rate or source_rate
    if rate != source_rate:
        data = soxr.resample(data, source_rate, rate)
    peaks = Peaks(data, rate)
    memory = _allocate(len(data) * FRAME_BYTES)
    as_array(memory, len(data))[:] = data
    return Track(path, len(data), rate, source_rate, source_channels, memory, peaks)
