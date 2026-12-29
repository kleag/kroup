"""The audio outputs: list them, and open the chosen one.

PortAudio plays the sound. On Linux it only knows ALSA, whose devices are the sound cards
themselves, busy while another application plays. So when PipeWire runs, its own outputs are
listed instead, and reached through its ALSA device, which comes from a separate package.
"""

import json
import os
import re
import subprocess
import sys

from .loader import CHANNELS
from .messages import QT_TRANSLATE_NOOP, Message

LATENCY_SECONDS = 0.1  # we only play back, so safety matters more than speed
BRIDGES = "pipewire", "pulse"  # ALSA devices that lead to PipeWire
TARGETS = "PIPEWIRE_NODE", "PULSE_SINK"  # environment variables that tell each of them where to play
CARD = re.compile(r" \(hw:\d+,\d+\)$")  # numbered in the order they were found: it changes


class Outputs:
    """An output is a pair (identifier, name). The identifier stays the same after a restart."""

    def __init__(self):
        self.chosen = ""  # identifier, empty to let the system choose
        self.problem = None  # what to tell about the output opened last
        self._fresh = False

    def refresh(self):
        """See what was plugged in since. No stream may be open."""
        import sounddevice as sd
        if self._fresh:
            sd._terminate()
            sd._initialize()
        self._fresh = True

    def list(self):
        """The outputs there were at the last refresh, or now with PipeWire."""
        sinks = pipewire_outputs()
        if sinks and self._bridge() is not None:
            return sinks
        return [(name, name) for name in self._cards()]

    def open(self, rate, callback):
        """Return a stream on the chosen output, or on that of the system if it is missing."""
        import sounddevice as sd
        self.refresh()
        self.problem = None
        device = None
        for variable in TARGETS:
            os.environ.pop(variable, None)
        sinks = pipewire_outputs()
        bridge = self._bridge()
        if sinks and bridge is None:
            self.problem = Message(QT_TRANSLATE_NOOP(
                "audio", "The sound may come out of the wrong output: install the package {package}, "
                         "then start Kroup again."), package="pipewire-alsa")
        if self.chosen:
            if sinks and bridge is not None:
                if self.chosen in dict(sinks):
                    os.environ.update(dict.fromkeys(TARGETS, self.chosen))
                    device = bridge
            else:
                device = self._cards().get(self.chosen)
            if device is not None:
                self.problem = None
            elif self.problem is None:
                self.problem = Message(QT_TRANSLATE_NOOP(
                    "audio", "The chosen audio output is not connected: another one is used."))
        return sd.OutputStream(samplerate=rate, channels=CHANNELS, dtype="float32", device=device,
                               latency=LATENCY_SECONDS, callback=callback)

    def _devices(self):
        """(index, name) of the outputs of PortAudio, in the system it uses by default."""
        import sounddevice as sd
        host = sd.default.hostapi
        return [(index, device["name"]) for index, device in enumerate(sd.query_devices())
                if device["max_output_channels"] >= CHANNELS and device["hostapi"] == host]

    def _bridge(self):
        names = {name: index for index, name in self._devices()}
        return next((names[name] for name in BRIDGES if name in names), None)

    def _cards(self):
        """{name: index}, without the other ways that ALSA has to reach the same cards."""
        return {CARD.sub("", name): index for index, name in self._devices()
                if sys.platform != "linux" or CARD.search(name)}


def pipewire_outputs():
    """The outputs of PipeWire, empty if it does not run or does not handle the sound."""
    if sys.platform != "linux":
        return []
    try:
        dump = subprocess.run(["pw-dump"], capture_output=True, timeout=3, check=True).stdout
        return read_outputs(json.loads(dump))
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def read_outputs(dump):
    outputs = []
    for item in dump:
        properties = (item.get("info") or {}).get("props") or {}
        if properties.get("media.class") == "Audio/Sink" and "node.name" in properties:
            name = properties["node.name"]
            outputs.append((name, properties.get("node.description") or name))
    return sorted(outputs, key=lambda output: output[1].casefold())
