"""Sum all tracks from a single position, so that they cannot drift apart."""

from collections import deque

import numpy as np

FADE_FRAMES = 256  # smooths out play, pause and seek (about 5 ms)
RELEASE = 1 / 22050  # limiter recovery per frame: full scale in about 0.5 s


class Mixer:
    """The transport and the mix.

    Any thread may post() commands. Only the thread that renders applies them,
    so the state needs no lock. Positions are frames of the song.
    """

    def __init__(self):
        self.tracks = ()
        self.gains = ()  # wanted gain of each track
        self._applied = ()  # gains at the end of the last block
        self.length = 0
        self.position = 0
        self.playing = False
        self.limited = 0  # number of blocks turned down for being too loud
        self._gain = 1.0
        self._commands = deque()
        self._scratch = np.zeros((FADE_FRAMES, 2), dtype=np.float32)

    def post(self, command, value=None):
        """Queue "gains", "play", "pause", "stop" or "seek"."""
        self._commands.append((command, value))

    def post_tracks(self, tracks, gains=None):
        """Queue new tracks together with their gains, 1 by default."""
        tracks = tuple(tracks)
        gains = tuple(gains) if gains is not None else (1.0,) * len(tracks)
        self.post("tracks", (tracks, gains))

    def apply_commands(self):
        while self._commands:
            command, value = self._commands.popleft()
            if command == "tracks":
                self.tracks, self.gains = value
                self._applied = self.gains
                self.length = max(map(len, self.tracks), default=0)
                self.position = min(self.position, self.length)
                self.playing = self.playing and self.position < self.length
            elif command == "gains":
                self.gains = tuple(value)
            elif command == "play":
                if self.position >= self.length:
                    self.position = 0
                self.playing = self.length > 0
            elif command == "pause":
                self.playing = False
            elif command == "stop":
                self.playing = False
                self.position = 0
            elif command == "seek":
                self.position = min(max(int(value), 0), self.length)

    def render(self, out):
        """Fill `out`, a (frames, 2) float32 array, and move forward."""
        before = (self.tracks, self.position, self.playing)
        gains_before = self._applied
        self.apply_commands()
        out.fill(0)
        if self.playing:
            # Glide to new gains, except when starting: a track muted during
            # the pause must not be heard at all.
            start = self._applied if before[2] else self.gains
            _add(self.tracks, start, self.gains, self.position, out)
        self._applied = self.gains
        if (self.tracks is not before[0]
                or (self.position, self.playing) != before[1:]):
            self._crossfade(before, gains_before, out)
        if self.playing:
            self.position += len(out)
            if self.position >= self.length:
                self.position = self.length
                self.playing = False
        self._limit(out)

    def _crossfade(self, before, gains, out):
        tracks, position, was_playing = before
        frames = min(FADE_FRAMES, len(out))
        ramp = np.linspace(0, 1, frames, dtype=np.float32)[:, None]
        if self.playing and self.position > 0:
            out[:frames] *= ramp
        if was_playing:
            tail = self._scratch[:frames]
            tail.fill(0)
            _add(tracks, gains, gains, position, tail)
            tail *= 1 - ramp
            out[:frames] += tail

    def _limit(self, out):
        peak = max(out.max(), -out.min())
        gain = min(1.0, self._gain + len(out) * RELEASE)
        if peak > 1:
            self.limited += 1
            gain = min(gain, 1 / float(peak))
        if gain < 1 or self._gain < 1:
            out *= np.linspace(self._gain, gain, len(out),
                               dtype=np.float32)[:, None]
            np.clip(out, -1, 1, out=out)
        self._gain = gain


def _add(tracks, starts, ends, position, out):
    """Add each track to `out`, its gain going from start to end."""
    for track, start, end in zip(tracks, starts, ends):
        if start == end == 0:
            continue
        part = track[position:position + len(out)]
        if start != end:
            ramp = np.linspace(start, end, len(out), dtype=np.float32)
            part = part * ramp[:len(part), None]
        elif end != 1:
            part = part * np.float32(end)
        out[:len(part)] += part
