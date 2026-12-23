"""Sum all tracks from a single position, so that they cannot drift apart."""

from collections import deque
from functools import partial

import numpy as np

from .stretcher import Stretcher

FADE_FRAMES = 256  # smooths out play, pause, seek, etc. (about 5 ms)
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
        self.speed = 1.0  # otherwise the stretcher makes the sound
        self.loop = None  # (start, end) of the part to repeat
        self.once = None  # (start, end) of the part to play once, wins over loop
        self.wrapped = None  # the loop, once it has started again
        self._stretcher = None  # comes with the tracks
        self.limited = 0  # number of blocks turned down for being too loud
        self._gain = 1.0
        self._commands = deque()
        self._scratch = np.zeros((FADE_FRAMES, 2), dtype=np.float32)

    def post(self, command, value=None):
        """Queue "gains", "play", "pause", "stop", "seek", "speed", "loop" or "once"."""
        self._commands.append((command, value))

    def post_tracks(self, tracks, gains=None, rate=44100):
        """Queue new tracks together with their gains, 1 by default."""
        tracks = tuple(tracks)
        gains = tuple(gains) if gains is not None else (1.0,) * len(tracks)
        self.post("tracks", (tracks, gains, Stretcher(rate)))

    def apply_commands(self):
        while self._commands:
            command, value = self._commands.popleft()
            if command == "tracks":
                self.tracks, self.gains, self._stretcher = value
                self._applied = self.gains
                self.length = max(map(len, self.tracks), default=0)
                self.position = min(self.position, self.length)
                self.playing = self.playing and self.position < self.length
            elif command == "gains":
                self.gains = tuple(value)
            elif command == "play":
                if self.once and self.position >= self.once[1]:
                    self.once = None
                if self.position >= self.length:
                    self.position = 0
                self.playing = self.length > 0
            elif command == "pause":
                self.playing = False
            elif command == "stop":
                self.playing = False
                self.position = 0
                self.once = None
            elif command == "seek":
                self.position = min(max(int(value), 0), self.length)
                self.once = None
            elif command == "speed":
                self.speed = value
            elif command == "loop":
                self.loop = value
                if value:
                    self.once = None
            elif command == "once":
                self.once = value
                self.position = value[0]
                self.playing = self.position < self.length
        if self.playing and self.loop and not self.once:
            start, end = self.loop
            if not start <= self.position < end:
                self.position = start

    def render(self, out):
        """Fill `out`, a (frames, 2) float32 array, and move forward."""
        before = (self.tracks, self.position, self.playing, self.speed != 1,
                  self.loop, self.once)
        gains, speed, stretcher = self._applied, self.speed, self._stretcher
        self.apply_commands()
        stretched = self.speed != 1
        out.fill(0)
        jump = (self.tracks is not before[0]
                or (self.position, self.playing, stretched,
                    self.loop, self.once) != before[1:])
        if jump:
            self.wrapped = None
            tail = self._tail(before, gains, speed, stretcher, len(out))
        if self.playing and stretched:
            source = partial(_add, self.tracks, self.gains, self.gains,
                             self.loop, self.once)
            if jump:
                self._stretcher.start(source, self.speed, self.position)
            self._stretcher.render(source, self.speed, out)
        elif self.playing:
            # Glide to new gains, except when starting: a track muted during
            # the pause must not be heard at all.
            start = self._applied if before[2] else self.gains
            _add(self.tracks, start, self.gains, self.loop, self.once,
                 self.position, out)
        self._applied = self.gains
        if jump:
            self._crossfade(tail, out)
        if self.playing:
            self._advance(len(out))
        self._limit(out)

    def _advance(self, frames):
        if self.speed != 1:
            position = self._stretcher.position
            rest = self._stretcher.window // 2  # let the last sound die away
        else:
            position = self.position + frames
            rest = 0
        if self.loop and not self.once:
            # The stretcher does not wrap: its sound goes on through the loop.
            self.position = _wrap(round(position), self.loop)
            if position >= self.loop[1]:
                self.wrapped = self.loop
            return
        end = min(self.once[1], self.length) if self.once else self.length
        self.position = min(round(position), end)
        self.playing = position < end + rest
        if not self.playing:
            self.once = None

    def _tail(self, before, gains, speed, stretcher, frames):
        """The sound that would have come without the last commands."""
        tracks, position, was_playing, stretched, loop, once = before
        tail = self._scratch[:min(FADE_FRAMES, frames)]
        tail.fill(0)
        if was_playing:
            source = partial(_add, tracks, gains, gains, loop, once)
            if stretched:
                stretcher.render(source, speed, tail)
            else:
                source(position, tail)
        return tail

    def _crossfade(self, tail, out):
        frames = len(tail)
        ramp = np.linspace(0, 1, frames, dtype=np.float32)[:, None]
        # Normal speed starts exactly at the first frame of the song. At other
        # speeds, a bit of the sound that follows is already there.
        if self.playing and (self.position > 0 or self.speed != 1):
            out[:frames] *= ramp
        out[:frames] += tail * (1 - ramp)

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


def _wrap(position, loop):
    """Position in the song after going through the loop as often as needed."""
    start, end = loop
    return position if position < end else start + (position - start) % (end - start)


def _read(track, position, frames, loop, once):
    """The track from `position`, at most `frames` long.

    A loop goes on for ever, so `position` may be after its end. Its last frames
    fade into those before its start: its length is exact, its first sound is
    untouched, and the result depends only on the position, whatever the blocks.
    """
    if once:
        start, end = once
    elif loop:
        start, end = loop
        position = _wrap(position, loop)
    else:
        return track[position:position + frames]
    length = end - start
    fade = min(FADE_FRAMES, length)
    if position + frames <= end - fade:
        return track[position:position + frames]
    sound = np.zeros((frames, 2), dtype=np.float32)
    done = 0
    while done < frames and position < end:
        part = sound[done:done + end - position]
        _copy(track, position, part)
        first = max(position, end - fade)
        fading = part[first - position:]
        ramp = np.arange(first - end + fade, first - end + fade + len(fading),
                         dtype=np.float32)[:, None] / fade
        fading *= 1 - ramp
        if once:
            break
        lead = np.zeros_like(fading)
        _copy(track, first - length, lead)
        fading += lead * ramp
        done += len(part)
        position = start
    return sound


def _copy(track, position, out):
    """Copy the track to `out`, leaving what is outside of it."""
    skipped = max(-position, 0)
    part = track[position + skipped:max(position + len(out), 0)]
    out[skipped:skipped + len(part)] = part


def _add(tracks, starts, ends, loop, once, position, out):
    """Add each track to `out`, its gain going from start to end."""
    for track, start, end in zip(tracks, starts, ends):
        if start == end == 0:
            continue
        part = _read(track, position, len(out), loop, once)
        if start != end:
            ramp = np.linspace(start, end, len(out), dtype=np.float32)
            part = part * ramp[:len(part), None]
        elif end != 1:
            part = part * np.float32(end)
        out[:len(part)] += part
