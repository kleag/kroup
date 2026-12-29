"""The audio process.

Playback has its own process because a busy interpreter thread would otherwise
delay the audio callback and make the sound drop out.
"""

import gc
import signal
from multiprocessing.shared_memory import SharedMemory

from .cuts import cut_audio
from .loader import as_array
from .messages import QT_TRANSLATE_NOOP, Message
from .mixer import Mixer
from .outputs import Outputs

# Slots of the status array, written here and read by the interface.
# The loop is there once it has started again, so that what is heard may be
# from its previous turn. It is 0, 0 otherwise. Its count-in belongs to it.
# The song is silent before SOUND_START: it is a count-in. NO_COUNT_IN otherwise.
# STEP and TURNS_LEFT are those of the training whose key is TRAINING, 0 if none.
(POSITION, PLAYING, LIMITED, UNDERRUNS, LATENCY, LOOP_START, LOOP_END,
 SOUND_START, STOPPING, STEP, TURNS_LEFT, TRAINING) = range(12)
STATUS_SIZE = 12
NO_COUNT_IN = -2 ** 62  # before any position

POLL_SECONDS = 0.1


class Engine:
    def __init__(self, connection, status, outputs=None):
        self.connection = connection
        self.status = status
        self.outputs = outputs or Outputs()
        self.problem = None  # already told about the output
        self.mixer = Mixer()
        self.stream = None
        self.rate = 0
        self.underruns = 0
        self.memories = []
        self.retired = []

    def run(self):
        """Handle commands until told to quit or the interface goes away."""
        try:
            while True:
                if self.connection.poll(POLL_SECONDS):
                    command, *args = self.connection.recv()
                    if command == "quit":
                        break
                    self.handle(command, *args)
                self.check()
        except (EOFError, OSError):
            pass  # the interface is gone
        self.close()

    def close(self):
        self.close_stream()
        self.mixer = Mixer()  # lets go of the tracks
        for memory in self.memories + self.retired:
            _try_close(memory)

    def handle(self, command, *args):
        if command == "tracks":
            self.set_tracks(*args)
        elif command == "output":
            self.set_output(*args)
        elif command == "outputs":
            self.list_outputs()
        else:
            if command in ("play", "once") and not self.ensure_stream():
                return
            self.mixer.post(command, *args)

    def set_tracks(self, generation, tracks, gains, rate, restart):
        memories = []
        try:
            for name, *_ in tracks:
                memories.append(SharedMemory(name=name))
        except OSError as error:
            for memory in memories:
                memory.close()
            self.connection.send(("error", Message(
                QT_TRANSLATE_NOOP("audio", "Cannot read the tracks: {error}"), error=error)))
            return
        if rate != self.rate:
            self.close_stream()
            self.rate = rate
        if restart:
            self.mixer.post("stop")
        self.mixer.post_tracks(
            [cut_audio(as_array(memory, frames), ranges)
             for memory, (_, frames, ranges) in zip(memories, tracks)], gains, rate)
        self.retired += self.memories
        self.memories = memories
        self.connection.send(("tracks", generation))
        if tracks:
            self.ensure_stream()

    def set_output(self, output):
        self.outputs.chosen = output
        self.problem = None
        if self.stream is not None:
            self.close_stream()
            if not self.ensure_stream():
                self.mixer.post("pause")

    def list_outputs(self):
        """Send the outputs. What was plugged in while playing may only be seen once paused."""
        opened = self.stream is not None
        try:
            if not self.status[PLAYING]:
                self.close_stream()
                self.outputs.refresh()
            outputs = self.outputs.list()
        except Exception:  # PortAudio missing: playing tells it
            outputs = []
        self.connection.send(("outputs", outputs))
        if opened:
            self.ensure_stream()

    def ensure_stream(self):
        if self.stream is not None and self.stream.active:
            return True
        self.close_stream()
        try:
            self.stream = self.outputs.open(self.rate, self.callback)
            self.stream.start()
            self.status[LATENCY] = int(self.stream.latency * self.rate)
        except Exception as error:  # PortAudio missing, no device, bad rate...
            self.close_stream()
            self.connection.send(("error", Message(
                QT_TRANSLATE_NOOP("audio", "Cannot open the audio output: {error}"), error=error)))
            return False
        if self.outputs.problem != self.problem:  # once is enough
            self.problem = self.outputs.problem
            if self.problem:
                self.connection.send(("error", self.problem))
        return True

    def close_stream(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None

    def callback(self, out, frames, time, flags):
        if flags.output_underflow:
            self.underruns += 1
        self.mixer.render(out)
        self.publish()

    def publish(self):
        self.status[LOOP_START], self.status[LOOP_END] = self.mixer.wrapped or (0, 0)
        self.status[SOUND_START] = self.mixer.count.at if self.mixer.count else NO_COUNT_IN
        self.status[STOPPING] = self.mixer.halt is not None
        self.status[POSITION] = self.mixer.position
        self.status[PLAYING] = self.mixer.playing
        self.status[LIMITED] = self.mixer.limited
        self.status[UNDERRUNS] = self.underruns
        self.status[STEP] = self.mixer.step
        self.status[TURNS_LEFT] = self.mixer.turns_left
        self.status[TRAINING] = self.mixer.training.key if self.mixer.training else 0

    def check(self):
        if self.stream is not None and not self.stream.active:
            self.close_stream()
            self.mixer.post("pause")
            self.connection.send(("error", Message(
                QT_TRANSLATE_NOOP("audio", "The audio output stopped."))))
        if self.stream is None:  # no callback to do it
            self.mixer.apply_commands()
            self.publish()
        self.retired = [memory for memory in self.retired
                        if not _try_close(memory)]


def _try_close(memory):
    try:
        memory.close()
    except BufferError:  # the mixer still uses it
        return False
    return True


def run_engine(connection, status):
    """Main function of the audio process."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # the interface handles it
    gc.disable()  # no collection pause in the callback
    Engine(connection, status).run()
