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
FADE_IN = np.linspace(0, 1, FADE_FRAMES, dtype=np.float32)[:, None]


class Training(NamedTuple):
    """Speeds to go through while looping, each for some turns.

    The last one goes on for ever, or for as many turns before stopping.
    """

    key: int  # tells it from the others
    speeds: tuple
    turns: int
    stop: bool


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


class Playback(NamedTuple):
    """What the sound that comes depends on."""

    tracks: tuple
    gains: tuple
    stretcher: Stretcher
    position: int
    playing: bool
    speed: float
    path: Path

    @property
    def state(self):
        """What cannot change without a fade."""
        return self.position, self.playing, self.speed != 1, self.path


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
        self._tail = None  # the sound to fade from
        self._faded, self._fade_in = FADE_FRAMES, False  # how much of it was heard
        self.training = None  # a Training, which sets the speed
        self.step = 0  # index of its speed, or how many there are once it has stopped
        self._turns = 0  # already played at this speed

    def post(self, command, value=None, back=None):
        """Queue a command:

        "gains", "play", "pause", "stop", "seek", "speed", "loop", "once",
        "train": a Training, until the speed is set,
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
        if stop is None and self.loop and self._last_turn:
            stop = self.loop[1]
        return Path(self.count, stop, self.loop, self._turn_count)

    @property
    def _last_turn(self):
        """Whether to stop at the end of this turn."""
        training = self.training
        return (training is not None and training.stop and self.turns_left == 1
                and self.step == len(training.speeds) - 1)

    def apply_commands(self):
        ending = self.position if self.playing and self._last_turn else None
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
                if self.training:
                    self._train(self.training)
            elif command == "seek":
                counting = self.counting
                if self.halt is not None:
                    self._pause()
                self.once = None
                self._go(min(max(int(value), 0), self.length), counting and self.playing)
            elif command == "speed":
                self.speed, self.training = value, None
            elif command == "train":
                self._train(value)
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
        # Stay at the end of the last turn while its last sound dies away
        if self.playing and not (self._last_turn and self.loop
                                 and self.position == self.loop[1] == ending):
            self._enter_loop()

    def _go(self, position, count):
        """Move there, or to the count-in that leads there, silent without beats."""
        self.count = self._pulse.count_in(position, self._count_bars) if count else None
        if count and self._count_bars and not self._pulse:
            length = round(self._count_bars * SILENT_BAR * self._rate * self.speed)
            self.count = CountIn(position, length, ())
        self.position = position - (self.count.length if self.count else 0)

    def _enter_loop(self):
        if self.loop and self.halt is None and not self.once:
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

    @property
    def _playback(self):
        return Playback(self.tracks, self._applied, self._stretcher, self.position,
                        self.playing, self.speed, self._path)

    def render(self, out):
        """Fill `out`, a (frames, 2) float32 array, and move forward."""
        before = self._playback
        self.apply_commands()
        out.fill(0)
        # Glide to new gains, except when starting: a track muted during
        # the pause must not be heard at all.
        first = self._applied if before.playing else self.gains
        after = self._playback
        if after.tracks is not before.tracks or after.state != before.state:
            self.wrapped = None
            self._change_from(before)
        done = 0
        while done < len(out):
            left = len(out) - done
            until_turn = self._frames_to_turn()
            frames = left if until_turn is None else min(until_turn, left)
            self._applied = _between(first, self.gains, done / len(out))
            self._play_part(out, done, frames,
                            _between(first, self.gains, (done + frames) / len(out)))
            done += frames
            if frames == until_turn:
                self._end_turn()
        self._limit(out)
        self._add_clicks(out)

    def _play_part(self, out, done, frames, gains):
        """Render some frames of a block, from `done`. The gains glide to those given."""
        part, path = out[done:done + frames], self._path
        start, end = self.position, self.position + frames
        if self.playing and self.speed != 1:
            start = self._stretcher.position
            self._stretcher.render(partial(_add, self.tracks, self.gains, self.gains, path),
                                   self.speed, part)
            end = self._stretcher.position
        elif self.playing:
            _add(self.tracks, self._applied, gains, path, self.position, part)
        self._applied = gains
        self._crossfade(part)
        if self.playing:
            self._start_clicks(path, start, end, done, frames)
            self._advance(end)

    def _frames_to_turn(self):
        """How long until the loop starts again, None if that changes nothing."""
        path = self._path
        if not (self.playing and self.training and path.loop and path.stop is None):
            return None
        distance = path.turn[1] - self.position
        if self.speed != 1:
            exact = self._stretcher.position  # the other one is rounded up, and wraps
            distance += ceil(exact - 1e-6) - exact
            return max(self._stretcher.frames_to(distance, self.speed), 1)
        return distance

    def _end_turn(self):
        """The loop has just started again: change the speed if it is time to."""
        training = self.training
        if self.turns_left == 0:
            return
        before = self._playback
        self._turns += 1
        if self._turns == training.turns:
            self.step, self._turns = self.step + 1, 0
            self.speed = training.speeds[self.step]
        if self.speed != before.speed or self._path != before.path:
            self._change_from(before)
            self._fade_in = True  # even at the start of the song: it was playing

    @property
    def turns_left(self):
        """Turns before the next speed, or before the end. 0 if there is none."""
        training = self.training
        if not training or self.step >= len(training.speeds) - (not training.stop):
            return 0
        return training.turns - self._turns

    def _train(self, training):
        """Start this training, or start it again."""
        self.training, self.step, self._turns = training, 0, 0
        self.speed = training.speeds[0]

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
            if self.halt is None and not self.once and self.loop and self._last_turn:
                self.step += 1
            back = self._back if self.halt is not None else None
            self.halt = self.count = None
            if back is not None:
                self._go_back(back)
            elif self.once and end >= min(self.once[1], self.length):
                self.once = None
            elif self.loop and not self.once and end == self.loop[1]:
                self.position = self.loop[0]

    def _start_clicks(self, path, start, end, done, frames):
        """Prepare the clicks of a part of a block, from `done`, that goes from start to end."""
        for position, accent in _find_clicks(path, start, end, self.length,
                                             self._pulse if self._metronome else None):
            offset = min(int((position - start) * frames / (end - start)), frames - 1)
            self._clicks.append((done + offset, self._click_sounds[accent]))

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

    def _change_from(self, before):
        """Fade from the sound that would have come next to that of the new state."""
        tail = np.zeros((FADE_FRAMES, 2), dtype=np.float32)
        if before.playing:
            source = partial(_add, before.tracks, before.gains, before.gains, before.path)
            if before.speed != 1:
                before.stretcher.render(source, before.speed, tail)
            else:
                source(before.position, tail)
        self._crossfade(tail)  # the last change may be recent
        self._tail, self._faded = tail, 0
        # Normal speed starts exactly at the first frame of the song. At other
        # speeds, a bit of the sound that follows is already there.
        self._fade_in = self.position > 0 or self.speed != 1
        if self.playing and self.speed != 1:
            self._stretcher.start(partial(_add, self.tracks, self.gains, self.gains, self._path),
                                  self.speed, self.position)

    def _crossfade(self, out):
        """Go on with the last fade, which may last several blocks."""
        frames = min(FADE_FRAMES - self._faded, len(out))
        if not frames:
            return
        part = slice(self._faded, self._faded + frames)
        ramp = FADE_IN[part]
        if self._fade_in:
            out[:frames] *= ramp
        out[:frames] += self._tail[part] * (1 - ramp)
        self._faded += frames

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


def _between(first, last, part):
    """The gains reached after a part of the way."""
    if part in (0, 1) or first == last:
        return last if part else first
    return tuple(start + (end - start) * part for start, end in zip(first, last))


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
        if shift:
            first = max(first, turn_start)  # not the beats before the loop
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
