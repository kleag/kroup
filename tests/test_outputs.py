"""The audio outputs, and the choice of one."""

import os
import sys
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtTest import QTest

from gui_tools import FakeClient, click, no_beats, wait_for
from kroup.audio import outputs as module
from kroup.audio.client import EngineClient
from kroup.audio.outputs import TARGETS, Outputs, read_outputs
from kroup.session import Session

SINKS = [("alsa_output.usb", "USB interface"), ("alsa_output.hdmi", "HDMI")]
CARDS = ["HDMI: MAI PCM (hw:0,0)", "USB interface: Audio (hw:2,0)", "sysdefault"]


@pytest.fixture
def system(monkeypatch):
    """A Linux system whose devices and PipeWire outputs can be changed."""
    state = SimpleNamespace(names=CARDS + ["pipewire", "default"], sinks=list(SINKS), restarts=0, device=None)

    def devices():
        found = [{"name": name, "max_output_channels": 2, "hostapi": 0} for name in state.names]
        return found + [{"name": "Microphone (hw:3,0)", "max_output_channels": 0, "hostapi": 0},
                        {"name": "other (hw:4,0)", "max_output_channels": 2, "hostapi": 1}]

    def stream(device, **others):
        state.device, state.target = device, os.environ.get(TARGETS[0])
        return state

    def restart():
        state.restarts += 1
    for variable in TARGETS:  # so that they are put back
        monkeypatch.setenv(variable, "before")
    monkeypatch.setattr(module, "pipewire_outputs", lambda: state.sinks)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(
        query_devices=devices, default=SimpleNamespace(hostapi=0), OutputStream=stream,
        _terminate=lambda: None, _initialize=restart))
    return state


def test_with_pipewire(system):
    outputs = Outputs()
    assert outputs.list() == SINKS
    outputs.open(44100, None)
    assert (system.device, system.target, outputs.problem) == (None, None, None)
    outputs.chosen = "alsa_output.hdmi"
    outputs.open(44100, None)
    assert (system.device, system.target, outputs.problem) == (3, "alsa_output.hdmi", None)
    outputs.chosen = ""
    outputs.open(44100, None)
    assert (system.device, system.target) == (None, None), "back to that of the system"
    assert system.restarts == 2, "to see what was plugged in"


def test_pipewire_without_its_alsa_device(system):
    system.names = CARDS
    outputs = Outputs()
    outputs.open(44100, None)
    assert system.device is None and "pipewire-alsa" in outputs.problem
    assert [name for _, name in outputs.list()] == ["HDMI: MAI PCM", "USB interface: Audio"]
    outputs.chosen = "USB interface: Audio"
    outputs.open(44100, None)
    assert (system.device, system.target, outputs.problem) == (1, None, None)


def test_without_pipewire(system):
    system.names, system.sinks = CARDS, []
    outputs = Outputs()
    outputs.open(44100, None)
    assert system.device is None and outputs.problem is None
    outputs.chosen = "USB interface: Audio"
    system.names = ["USB interface: Audio (hw:0,0)"]  # another number after a restart
    outputs.open(44100, None)
    assert system.device == 0


@pytest.mark.parametrize("sinks", [SINKS[1:], []])
def test_the_chosen_output_is_missing(system, sinks):
    system.sinks = sinks
    outputs = Outputs()
    outputs.chosen = "alsa_output.usb"
    outputs.open(44100, None)
    assert system.device is None and system.target is None
    assert "not connected" in outputs.problem


def test_the_names_are_kept_on_other_systems(system, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    system.names, system.sinks = ["Speakers", "Headphones"], []
    assert [name for _, name in Outputs().list()] == ["Speakers", "Headphones"]


def test_reading_the_outputs_of_pipewire():
    def node(kind, **properties):
        return {"info": {"props": {"media.class": kind, **properties}}}
    assert read_outputs([
        {"type": "PipeWire:Interface:Core"}, {"info": None}, {"info": {"props": None}},
        node("Audio/Sink", **{"node.name": "b", "node.description": "Speakers"}),
        node("Audio/Source", **{"node.name": "c", "node.description": "Microphone"}),
        node("Audio/Sink", **{"node.name": "a"})]) == [("a", "a"), ("b", "Speakers")]


def test_the_audio_process_lists_them_without_a_song():
    client = EngineClient()
    client.outputs = None
    try:
        client.ask_outputs()

        def answered():
            assert client.poll() == []
            return client.outputs is not None
        wait_for(answered)
    finally:
        client.close()


def test_choosing_one(gui):
    client, session, window = gui
    page, menu = (window.findChild(QObject, name) for name in ("settingsView", "outputMenu"))
    QTest.keyClick(window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    wait_for(lambda: page.property("opened"))
    button = window.findChild(QObject, "chooseOutput")
    assert button.property("text").startswith("Automatic")
    client.outputs = SINKS
    wait_for(lambda: len(session.soundOutput.outputs) == 2)

    def places():
        return [window.findChild(QObject, name).y()
                for name in ("automaticOutput", "outputItem0", "outputItem1")]

    for item, key, name in [("outputItem1", "alsa_output.hdmi", "HDMI"),
                            ("automaticOutput", "", "Automatic")]:
        click(window, "chooseOutput")
        wait_for(lambda: menu.property("opened"))
        wait_for(lambda: places() == sorted(set(places())))  # the entries have just been shown
        click(window, item)
        wait_for(lambda: not menu.property("visible"))
        assert client.output == session.soundOutput.chosen == key
        assert button.property("text").startswith(name)


def test_the_settings_can_be_scrolled_in_the_smallest_window(gui):
    client, session, window = gui
    window.setHeight(window.minimumHeight())
    page, scroll = (window.findChild(QObject, name) for name in ("settingsView", "settingsScroll"))
    QTest.keyClick(window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    wait_for(lambda: page.property("opened"))
    assert page.property("height") <= window.height()
    scroll.setProperty("contentY", scroll.property("contentHeight") - scroll.property("height"))
    click(window, "closeSettings")
    wait_for(lambda: not page.property("visible"))


def test_the_choice_is_kept_even_if_it_is_not_connected(app, tmp_path):
    file = tmp_path / "settings.ini"
    session = Session(FakeClient(), detect_beats=no_beats, settings_file=file)
    session.soundOutput.set_outputs(SINKS)
    session.soundOutput.choose("alsa_output.usb")
    session.close()
    client = FakeClient()
    session = Session(client, detect_beats=no_beats, settings_file=file)
    assert client.output == "alsa_output.usb" and session.soundOutput.name == "USB interface"
    session.soundOutput.set_outputs(SINKS[1:])
    assert [(output["name"], output["connected"]) for output in session.soundOutput.outputs] == [
        ("HDMI", True), ("USB interface", False)]
    session.close()
