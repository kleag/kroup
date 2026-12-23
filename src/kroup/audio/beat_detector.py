"""Find the beats of a song with the small model of Beat This!

See https://github.com/CPJKU/beat_this and tools/export_beat_model.py. The model
reads a spectrogram and tells, 50 times per second, how likely a beat and the
first beat of a bar are, as logits.
"""

import os
from pathlib import Path

import numpy as np

from .beats import FPS, Activation

MODEL = Path(__file__).parent / "beat_this.onnx"
RATE = 22050  # of the audio it takes
HOP = RATE // FPS
WINDOW = 1024
BANDS = 128
LOWEST, HIGHEST = 30, 11000  # Hz
CHUNK = 1500  # frames the model takes at once
BORDER = 6  # frames at each end of a chunk where it is not reliable
UNLIKELY = -1000.0
DELAY = RATE // 100  # it finds beats about 10 ms after the drums are hit


class Cancelled(Exception):
    """The result is not wanted any more."""


def _mel(hertz):
    """The mel scale of Slaney: linear up to 1000 Hz, then logarithmic."""
    hertz = np.asarray(hertz, float)
    return np.where(hertz < 1000, hertz * 3 / 200,
                    15 + 27 * np.log(np.maximum(hertz, 1000) / 1000) / np.log(6.4))


def _hertz(mel):
    return np.where(mel < 15, mel * 200 / 3, 1000 * np.exp((mel - 15) * np.log(6.4) / 27))


def _filters():
    """The share of each frequency in each band, as overlapping triangles."""
    frequencies = np.linspace(0, RATE / 2, WINDOW // 2 + 1)[:, None]
    edges = _hertz(np.linspace(_mel(LOWEST), _mel(HIGHEST), BANDS + 2))
    widths = np.diff(edges)
    rising = (frequencies - edges[:-2]) / widths[:-1]
    falling = (edges[2:] - frequencies) / widths[1:]
    return np.maximum(0, np.minimum(rising, falling)).astype(np.float32)


def spectrogram(mono):
    """Return the (frames, BANDS) spectrogram the model was trained with."""
    if len(mono) <= WINDOW // 2:  # too short to be mirrored
        mono = np.pad(mono, (0, WINDOW // 2 + 1 - len(mono)))
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(mono, WINDOW // 2, mode="reflect"), WINDOW)[::HOP]
    hann = np.hanning(WINDOW + 1)[:-1].astype(np.float32) / np.sqrt(WINDOW)
    filters = _filters()
    bands = [np.abs(np.fft.rfft(windows[i:i + CHUNK] * hann)).astype(np.float32) @ filters
             for i in range(0, len(windows), CHUNK)]
    return np.log1p(1000 * np.concatenate(bands))


def _open_model():
    import onnxruntime  # slow to import, and only needed here
    options = onnxruntime.SessionOptions()
    # Leave processors to the audio and the interface, even between operations.
    options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.log_severity_level = 3
    return onnxruntime.InferenceSession(str(MODEL), options,
                                        providers=["CPUExecutionProvider"])


def detect(mono, cancelled=lambda: False):
    """Return how likely beats are along mono audio at RATE.

    Raises Cancelled soon after cancelled() becomes true.
    """
    spectrum = spectrogram(np.pad(mono, (0, DELAY))[DELAY:])
    if cancelled():
        raise Cancelled
    model = _open_model()
    logits = np.full((2, len(spectrum)), UNLIKELY, np.float32)
    padded = np.pad(spectrum, ((BORDER, CHUNK), (0, 0)))
    useful = CHUNK - 2 * BORDER
    for done in range(0, len(spectrum), useful):
        if cancelled():
            raise Cancelled
        # The last chunk ends with the song when possible, to know what comes before.
        start = max(0, min(done, len(spectrum) - useful))
        found, = model.run(None, {"spectrogram": padded[start:start + CHUNK]})
        end = min(start + useful, len(spectrum))
        logits[:, done:end] = found[:, BORDER + done - start:BORDER + end - start]
    return Activation(*logits)
