"""Control the audio process from the interface."""

import multiprocessing

from . import engine
from .messages import QT_TRANSLATE_NOOP, Message
from .mixer import Training
from .pulse import NO_PULSE


class EngineClient:
    """Starts the audio process, sends it commands and reads its status.

    Owns the tracks given to set_tracks() and frees them when replaced.
    """

    def __init__(self):
        self._context = multiprocessing.get_context("spawn")
        self._status = None
        self._process = None
        self._connection = None
        self._generation = 0
        self._tracks = []
        self._retired = []  # (generation from which it is unused, track)
        self._gains = []
        self._rate = 0
        self._speed = 1.0
        self._training = None  # wins over the speed
        self._training_key = 0
        self._loop = None
        self._pulse = NO_PULSE
        self._metronome = (False, 1.0)
        self._count_in = (0, False)
        self._output = ""
        self.outputs = []  # (identifier, name), as last asked

    # Status

    def _read(self, slot):
        return self._status[slot] if self._status is not None else 0

    @property
    def position(self):
        """Song frame being heard, or about to be after a count-in."""
        return max(0, self._read(engine.SOUND_START), self.heard)

    @property
    def heard(self):
        """The same, but before the start of the sound during a count-in."""
        position = self._read(engine.POSITION)
        if self.playing:
            latency = round(self._read(engine.LATENCY) * self.speed)
            position -= latency
            start, end = self._read(engine.LOOP_START), self._read(engine.LOOP_END)
            if position < start < end:
                position = start + (position - start) % (end - start)
        return position

    @property
    def counting(self):
        """Whether a count-in is being heard."""
        return self.playing and self.heard < self._read(engine.SOUND_START)

    @property
    def count_in(self):
        """(bars, whether to count before each turn of a loop), as last set."""
        return self._count_in

    @property
    def stopping(self):
        """Whether playback goes on until a beat, to pause there."""
        return bool(self._read(engine.STOPPING))

    @property
    def playing(self):
        return bool(self._read(engine.PLAYING))

    @property
    def limited(self):
        return self._read(engine.LIMITED)

    @property
    def underruns(self):
        return self._read(engine.UNDERRUNS)

    @property
    def progress(self):
        """(index of the speed, turns left before the next one) of the training, None without.

        No turn is left at the last speed, unless the training stops after it.
        Once it has stopped, the index is the number of speeds.
        """
        if not self._training:
            return None
        if self._read(engine.TRAINING) != self._training.key:  # not there yet
            return 0, self._training.turns
        return self._read(engine.STEP), self._read(engine.TURNS_LEFT)

    @property
    def speed(self):
        """The speed now, whether it was set or comes from the training."""
        if not self._training:
            return self._speed
        speeds = self._training.speeds
        return speeds[min(self.progress[0], len(speeds) - 1)]

    # Commands

    def set_tracks(self, tracks, rate, gains=None, restart=True):
        """Replace the tracks, or tell that they were cut. Each has a gain, 1 by default."""
        self._generation += 1
        self._retired += [(self._generation, track) for track in self._tracks
                          if track not in tracks]
        self._tracks = list(tracks)
        self._gains = list(gains) if gains is not None else [1.0] * len(tracks)
        self._rate = rate
        if self._alive():
            self._send_tracks(restart)
        else:
            self._start()

    def set_gains(self, gains):
        """Change the gain of every track, in order."""
        self._gains = list(gains)
        if self._alive():  # otherwise sent with the tracks at the next start
            self._send("gains", self._gains)

    def set_speed(self, speed):
        """Change the speed but not the pitch: 0.5 is half speed. This ends the training."""
        self._speed, self._training = speed, None
        if self._alive():  # otherwise sent at the next start
            self._send("speed", speed)

    def set_training(self, speeds, turns, stop):
        """Go through these speeds while looping, each for some turns.

        Then stop, or go on at the last one.
        """
        self._training_key += 1
        self._training = Training(self._training_key, tuple(speeds), turns, stop)
        if self._alive():  # otherwise sent at the next start
            self._send("train", self._training)

    def set_loop(self, loop):
        """Repeat a part of the song, (start, end) in frames, or None.

        Only this part is played: playback moves to its start from elsewhere.
        """
        self._loop = loop
        if self._alive():  # otherwise sent at the next start
            self._send("loop", loop)

    def set_pulse(self, pulse):
        """Give the beats of the song, for the count-in, the metronome and pause_on()."""
        self._pulse = pulse
        if self._alive():  # otherwise sent at the next start
            self._send("beats", pulse)

    def set_metronome(self, on, gain):
        """Click on each beat or not. The gain is also that of the count-in."""
        self._metronome = (on, gain)
        if self._alive():  # otherwise sent at the next start
            self._send("metronome", self._metronome)

    def set_count_in(self, bars, every_turn):
        """Count before playing, 0 bars for none, and before each turn of a loop."""
        self._count_in = (bars, every_turn)
        if self._alive():  # otherwise sent at the next start
            self._send("count_in", self._count_in)

    def set_output(self, output):
        """Choose where to play: the identifier of an output, or "" to let the system choose."""
        self._output = output
        if self._alive():  # otherwise sent at the next start
            self._send("output", output)

    def ask_outputs(self):
        """Look for the outputs. poll() puts them in `outputs` once they are known."""
        if not self._alive():
            self._start()
        self._send("outputs")

    def play_once(self, start, end):
        """Play a part of the song then stop, even when a loop is set."""
        self._command("once", (start, end))

    def play(self):
        self._command("play")

    def pause(self, back=None):
        """Pause, then go to the frame `back` if given."""
        self._command("pause", None, back)

    def pause_on(self, unit, back=None):
        """Pause on the next "beat" or "bar", then go to the frame `back` if given.

        At once if asked again or if it is far.
        """
        self._command("halt", unit, back)

    def stop(self):
        self._command("stop")

    def seek(self, frame):
        self._command("seek", int(frame))

    def poll(self):
        """Return the error messages received since the last call, and update the outputs."""
        errors = []
        if self._process is None:
            return errors
        alive = self._alive()
        try:
            while self._connection.poll():
                kind, value = self._connection.recv()
                if kind == "tracks":
                    self._release(value)
                elif kind == "outputs":
                    self.outputs = value
                else:
                    errors.append(value)
        except (EOFError, OSError):
            alive = False
        if not alive:
            self._discard_process()
            errors.append(Message(
                QT_TRANSLATE_NOOP("audio", "The audio engine stopped. Press play to restart it.")))
        return errors

    def close(self):
        if self._process is not None:
            self._send("quit")
            self._process.join(2)
            self._discard_process()
        self._retired += [(0, track) for track in self._tracks]
        self._tracks = []
        self._release(self._generation)

    # Internals

    def _alive(self):
        return self._process is not None and self._process.is_alive()

    def _start(self):
        if self._process is not None:
            self._discard_process()
        self._status = self._context.RawArray("q", engine.STATUS_SIZE)
        self._connection, remote = self._context.Pipe()
        self._process = self._context.Process(
            target=engine.run_engine, args=(remote, self._status),
            name="kroup-audio", daemon=True)
        self._process.start()
        remote.close()
        self._send("output", self._output)
        self._send("speed", self._speed)
        if self._training:
            self._send("train", self._training)
        self._send("loop", self._loop)
        self._send("beats", self._pulse)
        self._send("metronome", self._metronome)
        self._send("count_in", self._count_in)
        if self._generation:  # otherwise it only looks for the outputs
            self._send_tracks(True)

    def _discard_process(self):
        self._process.kill()
        self._process.join()
        self._connection.close()
        self._process = self._connection = self._status = None

    def _command(self, *message):
        if not self._tracks:
            return
        if not self._alive():
            self._start()
        self._send(*message)

    def _send_tracks(self, restart):
        self._send("tracks", self._generation,
                   [(track.memory.name, track.recorded, track.ranges) for track in self._tracks],
                   self._gains, self._rate, restart)

    def _send(self, *message):
        try:
            self._connection.send(message)
        except OSError:
            pass  # it just died: poll() will report it

    def _release(self, generation):
        for since, track in self._retired:
            if since <= generation:
                track.release()
        self._retired = [item for item in self._retired if item[0] > generation]
