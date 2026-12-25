"""Sum all tracks from a single position, so that they cannot drift apart."""

from collections import deque
from functools import partial
from math import ceil
from typing import NamedTuple

import numpy as np

from .pulse import NO_PULSE, CountIn, click_sounds
from .stretcher import Stretcher

FADE_FRAMES = 256  # smooths out play, pause, seek, etc. (about 5 ms)
SILENT_BAR = 2  # seconds; to count in without beats
RELEASE = 1 / 22050  # limiter recovery per frame: full scale in about 0.5 s


class Path(NamedTuple):
    """How to go through the song.

    A count-in is silence before the position it leads to: during it, the
    position is before that one, and may be negative. So it follows the speed.
    """

    count: CountIn | None  # before this turn
    stop: int | None  # where to stop, wins over the loop
    loop: tuple | None  # (start, end)
    turn_count: CountIn | None  # before each of the next turns of the loop

    @property
    def turn(self):
        """The loop and its count-in, (start, end)."""
        start, end = self.loop
        return start - (self.turn_count.length if self.turn_count else 0), end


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
        self.halt = None  # the beat to pause on
        self._back = None  # where to go once paused there, None to stay
        self.count = None  # the count-in before the sound of this turn
        self.wrapped = None  # the loop, with its count-in, once it has started again
        self._pulse = NO_PULSE
        self._count_bars, self._count_turns = 0, False
        self._turn_count = None
        self._metronome, self._click_gain = False, 1.0
        self._click_sounds = ()  # come with the tracks
        self._clicks = []  # what remains of those being heard
        self._stretcher = None  # comes with the tracks
        self._rate = 0  # too
        self.limited = 0  # number of blocks turned down for being too loud
        self._gain = 1.0
        self._commands = deque()
        self._scratch = np.zeros((FADE_FRAMES, 2), dtype=np.float32)

    def post(self, command, value=None, back=None):
        """Queue a command:

        "gains", "play", "pause", "stop", "seek", "speed", "loop", "once",
        "halt": pause on the next "beat" or "bar", or at once if already asked,
        "beats": a Pulse,
        "metronome": (on, gain), the gain being also that of the count-in,
        "count_in": (bars, whether to count before each turn of a loop).

        "pause" and "halt" then go to the position `back`, if given.
        """
        self._commands.append((command, value, back))

    def post_tracks(self, tracks, gains=None, rate=44100):
        """Queue new tracks together with their gains, 1 by default."""
        tracks = tuple(tracks)
        gains = tuple(gains) if gains is not None else (1.0,) * len(tracks)
        self.post("tracks", (tracks, gains, Stretcher(rate), click_sounds(rate), rate))

    @property
    def counting(self):
        """Whether this is a count-in, before the song."""
        return self.count is not None and self.position < self.count.at

    @property
    def _path(self):
        stop = self.halt
        if stop is None and self.once:
            stop = self.once[1]
        return Path(self.count, stop, self.loop, self._turn_count)

    def apply_commands(self):
        while self._commands:
            command, value, back = self._commands.popleft()
            if command == "tracks":
                self.tracks, self.gains, self._stretcher, self._click_sounds, self._rate = value
                self._applied = self.gains
                self._clicks = []
                self.length = max(map(len, self.tracks), default=0)
                self.position = min(self.position, self.length)
                self.playing = self.playing and self.position < self.length
            elif command == "gains":
                self.gains = tuple(value)
            elif command == "play":
                self._play()
            elif command == "pause":
                self._pause(back)
            elif command == "halt":
                self._halt(value, back)
            elif command == "stop":
                self._pause()
                self.position = 0
                self.once = None
            elif command == "seek":
                counting = self.counting
                if self.halt is not None:
                    self._pause()
                self.once = None
                self._go(min(max(int(value), 0), self.length), counting and self.playing)
            elif command == "speed":
                self.speed = value
            elif command == "loop":
                self.loop = value
                if value:
                    self.once = None
                self._count_loop()
            elif command == "once":
                self.once = value
                self.halt = None
                self.playing = value[0] < self.length
                self._go(value[0], self.playing)
            elif command == "beats":
                self._pulse = value
                self._count_loop()
            elif command == "metronome":
                self._metronome, self._click_gain = value
            elif command == "count_in":
                self._count_bars, self._count_turns = value
                self._count_loop()
        if self.playing:
            self._enter_loop()

    def _go(self, position, count):
        """Move there, or to the count-in that leads there, silent without beats."""
        self.count = self._pulse.count_in(position, self._count_bars) if count else None
        if count and self._count_bars and not self._pulse:
            length = round(self._count_bars * SILENT_BAR * self._rate * self.speed)
            self.count = CountIn(position, length, ())
        self.position = position - (self.count.length if self.count else 0)

    def _enter_loop(self):
        if self.loop and self._path.stop is None:
            start, end = self.loop
            if not start <= (self.count.at if self.counting else self.position) < end:
                self._go(start, self.counting)

    def _count_loop(self):
        self._turn_count = None
        if self.loop and self._count_turns:
            self._turn_count = self._pulse.count_in(self.loop[0], self._count_bars)

    def _play(self):
        self.halt = None
        if self.playing or not self.length:
            return
        if self.once and self.position >= self.once[1]:
            self.once = None
        if self.position >= self.length:
            self.position = 0
        self._enter_loop()
        self.playing = True
        self._go(self.position, True)

    def _pause(self, back=None):
        if self.counting:
            self.position = self.count.at
        self.playing = False
        self.halt = self.count = None
        self._go_back(back)

    def _go_back(self, back):
        if back is not None:
            self.position = min(back, self.length)
            self.once = None

    def _halt(self, unit, back):
        if not self.playing:
            return
        if self.halt is not None:
            self._pause(self._back)
            return
        beat = self._pulse.following(self.position, unit)
        if self.counting or beat is None:
            self._pause(back)
            return
        end = self.once[1] if self.once else self.loop[1] if self.loop else self.length
        self.halt, self._back = min(beat, end), back

    def render(self, out):
        """Fill `out`, a (frames, 2) float32 array, and move forward."""
        before = (self.tracks, self.position, self.playing, self.speed != 1, self._path)
        gains, speed, stretcher = self._applied, self.speed, self._stretcher
        self.apply_commands()
        stretched, path = self.speed != 1, self._path
        out.fill(0)
        jump = (self.tracks is not before[0]
                or (self.position, self.playing, stretched, path) != before[1:])
        if jump:
            self.wrapped = None
            tail = self._tail(before, gains, speed, stretcher, len(out))
        start, end = self.position, self.position + len(out)
        if self.playing and stretched:
            source = partial(_add, self.tracks, self.gains, self.gains, path)
            if jump:
                self._stretcher.start(source, self.speed, self.position)
            start = self._stretcher.position
            self._stretcher.render(source, self.speed, out)
            end = self._stretcher.position
        elif self.playing:
            # Glide to new gains, except when starting: a track muted during
            # the pause must not be heard at all.
            first = self._applied if before[2] else self.gains
            _add(self.tracks, first, self.gains, path, self.position, out)
        self._applied = self.gains
        if jump:
            self._crossfade(tail, out)
        if self.playing:
            self._start_clicks(path, start, end, len(out))
            self._advance(end)
        self._limit(out)
        self._add_clicks(out)

    def _advance(self, position):
        """Go on from this position, which does not wrap with the loop."""
        # Up, so that a click already given is not repeated if the speed changes
        position = ceil(position - 1e-6)
        path = self._path
        if path.loop and path.stop is None:
            if position >= path.loop[1]:
                self.wrapped = path.turn
                self.count = path.turn_count
            self.position = _wrap(position, path.turn)
            return
        # Let the last sound die away
        rest = self._stretcher.window // 2 if self.speed != 1 else 0
        end = self.length if path.stop is None else min(path.stop, self.length)
        self.position = min(position, end)
        self.playing = position < end + rest
        if not self.playing:
            back = self._back if self.halt is not None else None
            self.halt = self.count = None
            if back is not None:
                self._go_back(back)
            elif self.once and end >= min(self.once[1], self.length):
                self.once = None
            elif self.loop and not self.once and end == self.loop[1]:
                self.position = self.loop[0]

    def _start_clicks(self, path, start, end, frames):
        """Prepare the clicks of a block that goes from start to end."""
        for position, accent in _find_clicks(path, start, end, self.length,
                                             self._pulse if self._metronome else None):
            offset = min(int((position - start) * frames / (end - start)), frames - 1)
            self._clicks.append((offset, self._click_sounds[accent]))

    def _add_clicks(self, out):
        """Add the clicks after the limiter: they must not turn the song down."""
        if not self._clicks:
            return
        remaining = []
        for offset, sound in self._clicks:
            now = sound[:len(out) - offset]
            out[offset:offset + len(now)] += now * np.float32(self._click_gain)
            if len(now) < len(sound):
                remaining.append((0, sound[len(now):]))
        self._clicks = remaining
        np.clip(out, -1, 1, out=out)

    def _tail(self, before, gains, speed, stretcher, frames):
        """The sound that would have come without the last commands."""
        tracks, position, was_playing, stretched, path = before
        tail = self._scratch[:min(FADE_FRAMES, frames)]
        tail.fill(0)
        if was_playing:
            source = partial(_add, tracks, gains, gains, path)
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


def _wrap(position, turn):
    """Position after going through the turns of a loop as often as needed."""
    start, end = turn
    return position if position < end else start + (position - start) % (end - start)


def _find_clicks(path, start, end, length, pulse):
    """The clicks from start to end, positions that do not wrap with the loop.

    Those of the song itself are only wanted if its pulse is given.
    """
    looping = path.loop and path.stop is None
    last = path.loop[1] if looping else length if path.stop is None else min(path.stop, length)
    shift, count = 0, path.count
    if looping:
        turn_start, turn_end = path.turn
        turn = turn_end - turn_start
        if start >= last:
            shift, count = (start - turn_start) // turn * turn, path.turn_count
    while True:
        first, stop = start - shift, min(end - shift, last)
        if count:
            for position, accent in count.clicks:
                if first <= position < stop:
                    yield position + shift, accent
            first = max(first, count.at)
        if pulse and first < stop:
            for position, accent in pulse.between(first, stop):
                yield position + shift, accent
        if not looping or last + shift >= end:
            return
        shift, count = shift + turn, path.turn_count


def _read(track, position, frames, path):
    """The track from `position`, at most `frames` long.

    A loop goes on for ever, so `position` may be after its end. Its last frames
    fade into those before its start, or into the silence of a count-in: its
    length is exact, its first sound is untouched, and the result depends only
    on the position, whatever the blocks.
    """
    count, stop, loop, turn_count = path
    if stop is None and not loop and (not count or position >= count.at):
        return track[position:position + frames]
    if stop is not None:
        end, fade = stop, FADE_FRAMES
    elif loop:
        start, end = loop
        if position >= end:
            position, count = _wrap(position, path.turn), turn_count
        fade = min(FADE_FRAMES, end - start)
    else:
        end, fade = max(len(track), count.at), 0
    if position + frames <= end - fade and (not count or position >= count.at):
        return track[position:position + frames]
    sound = np.zeros((frames, 2), dtype=np.float32)
    done = 0
    while done < frames and position < end:
        part = sound[done:done + end - position]
        _copy(track, position, part)
        if count and position < count.at:
            silent = part[:count.at - position]
            silent *= np.clip(_ramp(position - count.at + FADE_FRAMES, len(silent), FADE_FRAMES),
                              0, 1)
        if fade:
            first = max(position, end - fade)
            fading = part[first - position:]
            ramp = _ramp(first - end + fade, len(fading), fade)
            fading *= 1 - ramp
            if stop is None and not turn_count:
                lead = np.zeros_like(fading)
                _copy(track, first - end + start, lead)
                fading += lead * ramp
        if stop is not None or not loop:
            break
        done += len(part)
        position, count = path.turn[0], turn_count
    return sound


def _ramp(first, frames, length):
    return np.arange(first, first + frames, dtype=np.float32)[:, None] / length


def _copy(track, position, out):
    """Copy the track to `out`, leaving what is outside of it."""
    skipped = max(-position, 0)
    part = track[position + skipped:max(position + len(out), 0)]
    out[skipped:skipped + len(part)] = part


def _add(tracks, starts, ends, path, position, out):
    """Add each track to `out`, its gain going from start to end."""
    for track, start, end in zip(tracks, starts, ends):
        if start == end == 0:
            continue
        part = _read(track, position, len(out), path)
        if start != end:
            ramp = np.linspace(start, end, len(out), dtype=np.float32)
            part = part * ramp[:len(part), None]
        elif end != 1:
            part = part * np.float32(end)
        out[:len(part)] += part
