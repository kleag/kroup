import time
from multiprocessing import Pipe
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from kroup.audio.beats import Beats
from kroup.audio.client import EngineClient
from kroup.audio.engine import LATENCY, PLAYING, POSITION, STATUS_SIZE, Engine
from kroup.audio.loader import load_track
from kroup.audio.pulse import Pulse

FLAGS = SimpleNamespace(output_underflow=False)


class FakeOutputs:
    """Opens streams without any sound card."""

    def __init__(self, open_stream):
        self.open, self.chosen, self.problem = open_stream, "", None
        self.refreshed, self.found = 0, [("usb", "USB interface")]

    def refresh(self):
        self.refreshed += 1

    def list(self):
        return self.found


class FakeStream:
    latency = 0.1

    def __init__(self, rate, callback):
        self.rate, self.callback, self.active = rate, callback, False

    def start(self):
        self.active = True

    def close(self):
        self.active = False

    def pull(self, frames):
        out = np.empty((frames, 2), dtype=np.float32)
        self.callback(out, frames, None, FLAGS)
        return out


@pytest.fixture
def make_track(tmp_path):
    tracks = []

    def make(level=0.5, frames=5000, rate=44100):
        path = tmp_path / f"{len(tracks)}.wav"
        sf.write(path, np.full((frames, 2), level), rate, subtype="FLOAT")
        tracks.append(load_track(path))
        return tracks[-1]
    yield make
    for track in tracks:
        try:
            track.release()
        except FileNotFoundError:
            pass


@pytest.fixture
def make_engine():
    engines = []

    def make(open_stream):
        ours, theirs = Pipe()
        engines.append(Engine(theirs, [0] * STATUS_SIZE, FakeOutputs(open_stream)))
        return ours, engines[-1]
    yield make
    for engine in engines:
        engine.close()


def describe(*tracks):
    return [(track.memory.name, track.recorded, track.ranges) for track in tracks]


def test_engine_plays_and_swaps_songs(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track(0.25), make_track(0.5)), [1.0, 1.0], 44100, True)
    assert ours.recv() == ("tracks", 1)
    engine.handle("play")
    np.testing.assert_allclose(engine.stream.pull(100), 0.75)
    assert engine.status[POSITION] == 100 and engine.status[PLAYING]

    first = engine.stream
    engine.handle("tracks", 2, describe(make_track(0.1, rate=48000)), [1.0], 48000, True)
    assert not first.active and engine.stream.rate == 48000
    engine.stream.pull(100)
    engine.check()
    assert not engine.retired
    assert engine.status[POSITION] == 0 and not engine.status[PLAYING]


def test_replaced_tracks_stay_mapped_while_in_use(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track(0.25)), [1.0], 44100, True)
    engine.handle("play")
    engine.stream.pull(1000)
    engine.handle("tracks", 2, describe(make_track(0.5)), [1.0], 44100, False)
    engine.check()  # the callback has not seen the new tracks yet
    assert engine.retired
    out = engine.stream.pull(1000)
    np.testing.assert_allclose(out[0], 0.25)
    np.testing.assert_allclose(out[500:], 0.5)
    engine.check()
    assert not engine.retired


def test_tracks_replaced_while_slowed_are_freed(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track(frames=50000)), [1.0], 44100, True)
    engine.handle("speed", 0.5)
    engine.handle("play")
    engine.stream.pull(5000)
    engine.handle("tracks", 2, describe(make_track(frames=50000)), [1.0], 44100, False)
    engine.stream.pull(1000)
    engine.check()
    assert engine.status[PLAYING] and not engine.retired


def test_heard_position_accounts_for_speed():
    client = EngineClient()
    client._status = [0] * STATUS_SIZE
    client._status[POSITION], client._status[PLAYING], client._status[LATENCY] = 10000, 1, 4000
    assert client.position == 6000
    client.set_speed(0.25)
    assert client.position == 9000


def test_training_is_reported(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    client = EngineClient()
    client._status = engine.status
    assert client.progress is None
    engine.handle("tracks", 1, describe(make_track(frames=50000)), [1.0], 44100, True)
    engine.handle("loop", (10000, 20000))
    for speeds in ((0.5, 1.25), (0.8, 1)):
        client.set_training(speeds, 1, True)
        assert client.progress == (0, 1) and client.speed == speeds[0], "not that of the last one"
        engine.handle("train", client._training)
        engine.handle("play")
        engine.stream.pull(1000)
        assert client.progress == (0, 1)
        engine.stream.pull(20000)
        assert client.progress == (1, 1) and client.speed == speeds[1]
        assert 10000 <= client.position < 20000, "from the last turn"
        engine.stream.pull(15000)
        assert client.progress == (2, 0) and client.speed == speeds[1] and not client.playing
    client.set_speed(0.9)
    assert client.progress is None and client.speed == 0.9


def test_heard_position_wraps_with_the_loop(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    client = EngineClient()
    client._status = engine.status
    engine.handle("tracks", 1, describe(make_track(frames=50000)), [1.0], 44100, True)
    engine.handle("loop", (10000, 20000))
    engine.handle("play")
    assert engine.status[LATENCY] == 4410
    engine.stream.pull(1000)
    assert client.position == 11000 - 4410, "not at the end: it has not looped yet"
    engine.stream.pull(10000)
    assert engine.status[POSITION] == 11000 and client.position == 20000 - 3410
    engine.stream.pull(5000)
    assert client.position == 16000 - 4410
    engine.handle("loop", (15000, 17000))  # shorter than the latency
    engine.stream.pull(2000)
    assert engine.status[POSITION] == 16000 and 15000 <= client.position < 17000
    engine.handle("loop", None)
    engine.stream.pull(100)
    assert client.position == 16100 - 4410


def test_play_once_opens_the_output(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track(frames=50000)), [1.0], 44100, True)
    engine.stream.active = False
    engine.handle("once", (1000, 2000))
    assert engine.stream.active
    engine.stream.pull(1500)
    assert engine.status[POSITION] == 2000 and not engine.status[PLAYING]


def test_tracks_replaced_while_looping_slowly_are_freed(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track(frames=50000)), [1.0], 44100, True)
    engine.handle("speed", 0.5)
    engine.handle("loop", (1000, 3000))
    engine.handle("play")
    engine.stream.pull(9000)
    engine.handle("tracks", 2, describe(make_track(frames=50000)), [1.0], 44100, False)
    engine.stream.pull(1000)
    engine.check()
    assert engine.status[PLAYING] and not engine.retired


def test_speed_and_loop_are_sent_to_a_new_engine(make_track, monkeypatch):
    client = EngineClient()
    client.set_speed(0.5)
    client.set_loop((1000, 4000))
    sent = []
    send = client._send
    monkeypatch.setattr(client, "_send", lambda *message: (sent.append(message), send(*message)))
    try:
        client.set_tracks([make_track()], 44100)
        assert ("speed", 0.5) in sent and ("loop", (1000, 4000)) in sent
        client._process.kill()
        client._process.join()
        sent.clear()
        client.play()
        assert ("speed", 0.5) in sent and ("loop", (1000, 4000)) in sent
    finally:
        client.close()


def test_no_output_device(make_engine, make_track):
    def fail(rate, callback):
        raise RuntimeError("no device")
    ours, engine = make_engine(fail)
    engine.handle("tracks", 1, describe(make_track()), [1.0], 44100, True)
    engine.handle("play")
    engine.check()
    events = [ours.recv() for _ in range(3)]
    assert [kind for kind, _ in events] == ["tracks", "error", "error"]
    assert "no device" in events[1][1]
    assert not engine.status[PLAYING]


def test_output_lost_while_playing(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track()), [1.0], 44100, True)
    engine.handle("play")
    engine.stream.pull(100)
    engine.stream.active = False
    engine.check()
    assert not engine.status[PLAYING] and engine.status[POSITION] == 100
    engine.handle("play")
    assert engine.stream.active


def test_the_output_changes_while_playing(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("output", "usb")
    assert engine.stream is None, "nothing to play yet"
    engine.handle("tracks", 1, describe(make_track()), [1.0], 44100, True)
    engine.handle("play")
    engine.stream.pull(100)
    first = engine.stream
    engine.handle("output", "")
    assert engine.outputs.chosen == "" and not first.active and engine.stream.active
    engine.stream.pull(100)
    assert engine.status[PLAYING] and engine.status[POSITION] == 200


def test_the_new_output_does_not_open(make_engine, make_track):
    def fail(rate, callback):
        raise RuntimeError("busy")
    ours, engine = make_engine(FakeStream)
    engine.handle("tracks", 1, describe(make_track()), [1.0], 44100, True)
    engine.handle("play")
    engine.stream.pull(100)
    engine.outputs.open = fail
    engine.handle("output", "usb")
    engine.check()
    assert ours.recv()[0] == "tracks"
    assert "busy" in ours.recv()[1]
    assert not engine.status[PLAYING] and engine.status[POSITION] == 100


def test_listing_the_outputs_does_not_interrupt_the_sound(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.handle("outputs")
    assert ours.recv() == ("outputs", [("usb", "USB interface")])
    assert engine.outputs.refreshed == 1 and engine.stream is None
    engine.handle("tracks", 1, describe(make_track()), [1.0], 44100, True)
    engine.handle("outputs")
    assert engine.outputs.refreshed == 2 and engine.stream.active, "ready to play again"
    engine.handle("play")
    engine.stream.pull(100)
    stream = engine.stream
    engine.handle("outputs")
    assert engine.outputs.refreshed == 2 and engine.stream is stream and stream.active


def test_a_problem_with_the_output_is_told_once(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    engine.outputs.problem = "wrong output"
    engine.handle("tracks", 1, describe(make_track()), [1.0], 44100, True)
    engine.close_stream()
    engine.handle("play")
    assert [ours.recv() for _ in range(2)] == [("tracks", 1), ("error", "wrong output")]
    assert not ours.poll()


def wait_for(condition):
    deadline = time.monotonic() + 15
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.02)


def test_client_survives_a_dead_engine(make_track):
    """Runs the real process; works with or without an audio device."""
    client = EngineClient()
    try:
        client.set_tracks([make_track()], 44100)
        client.set_tracks([make_track()], 44100)
        wait_for(lambda: client.poll() is not None and not client._retired)
        client._process.kill()
        errors = []
        wait_for(lambda: errors.extend(client.poll()) or errors)
        assert "stopped" in errors[-1]
        assert client.position == 0 and not client.playing
        client.seek(1000)
        assert client._alive()
    finally:
        client.close()
    assert client._process is None and not client._tracks


def pulse():
    return Pulse.of(Beats(np.arange(0, 100000, 5000), np.arange(0, 20, 4)))


def test_heard_position_during_a_count_in(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    client = EngineClient()
    client._status = engine.status
    engine.handle("tracks", 1, describe(make_track(frames=100000)), [1.0], 44100, True)
    engine.handle("beats", pulse())
    engine.handle("count_in", (1, True))
    engine.handle("loop", (20000, 40000))
    engine.handle("seek", 30000)
    engine.handle("play")
    engine.stream.pull(1000)
    assert client.position == 30000 and client.counting and client.playing
    engine.stream.pull(20000)
    assert client.counting, "the end of the count-in is still to be heard"
    engine.stream.pull(4000)
    assert client.position == 35000 - 4410 and not client.counting
    engine.stream.pull(6000)  # counting before the second turn
    assert client.position == 40000 - 3410 and not client.counting
    engine.stream.pull(6000)
    assert client.position == 20000 and client.counting


def test_stopping_is_shown(make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    client = EngineClient()
    client._status = engine.status
    engine.handle("tracks", 1, describe(make_track(frames=100000)), [1.0], 44100, True)
    engine.handle("beats", pulse())
    engine.handle("play")
    engine.stream.pull(1000)
    engine.handle("halt", "beat")
    engine.stream.pull(1000)
    assert client.stopping and client.playing
    engine.stream.pull(4000)
    assert not client.stopping and not client.playing and client.position == 5000


@pytest.mark.parametrize("bars", [0, 1])
def test_counting_at_the_start_of_the_song(bars, make_engine, make_track):
    ours, engine = make_engine(FakeStream)
    client = EngineClient()
    client._status = engine.status
    engine.handle("tracks", 1, describe(make_track(frames=100000)), [1.0], 44100, True)
    engine.handle("beats", pulse())
    engine.handle("count_in", (bars, False))
    engine.handle("play")
    engine.stream.pull(512)
    assert client.playing and client.position == 0
    assert client.counting == (bars > 0)
    before = client.heard
    engine.stream.pull(512)
    assert client.heard == before + 512, "it moves, unlike the position"
    assert client.position == 0
