"""Check that Kroup works where it is installed: kroup --self-test REPORT

This is for the packages, which may lack a library or a file that the tests, run from the
sources, would find. The report is a file because a Windows application has no console.
"""

import platform
import tempfile
import time
import traceback
from pathlib import Path

import numpy as np
import soundfile as sf
from PySide6.QtCore import QCoreApplication, QTranslator, QUrl, qInstallMessageHandler, qVersion
from PySide6.QtNetwork import QSslSocket

from kroup import __version__, i18n
from kroup.audio.client import EngineClient
from kroup.session import Session

RATE = 44100
SECONDS = 12
BEAT = 0.5  # seconds
TIMEOUT = 60  # seconds
# How the errors of PortAudio itself start, but not those of a missing library.
NO_DEVICE = "Cannot open the audio output: Error "


def self_test(report_file, app, create_window, folders):
    """Return the exit status: 0 if everything works, even without an audio output."""
    with open(report_file, "w", encoding="utf-8", buffering=1) as report:
        def say(text):
            print(text, file=report)

        say(f"Kroup {__version__}, Python {platform.python_version()}, Qt {qVersion()}, "
            f"{platform.platform()} {platform.machine()}, {app.platformName()}")
        for name, folder in folders.items():
            say(f"{name}: {folder}")
        warnings = []
        previous = qInstallMessageHandler(lambda kind, context, text: warnings.append(text))
        try:
            _check(say, create_window)
            wrong = [text for text in warnings if ".qml" in text]
            assert not wrong, wrong
        except Exception:
            say(traceback.format_exc())
            say("FAILED")
            return 1
        finally:
            qInstallMessageHandler(previous)
            for text in warnings:
                say(f"Qt: {text}")
        say("OK")
        return 0


def _check(say, create_window):
    assert QSslSocket.supportsSsl(), "no TLS: the lyrics cannot be downloaded"
    # Not installed: the rest of the report is in English.
    known = [language for language in i18n.languages() if language != i18n.SOURCE]
    assert known, "no translation"
    for language in known:
        assert QTranslator().load(f"kroup_{language}", str(i18n.FOLDER)), language
    say(f"translations: {', '.join(known)}")
    client, messages = EngineClient(), []
    session = Session(client)
    session.messageChanged.connect(lambda: messages.append(session.message))
    try:
        engine = create_window(session)
        assert engine.rootObjects(), "no window"
        say("window: shown")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clicks.flac"
            sf.write(path, _clicks(), RATE)
            session.openFiles([QUrl.fromLocalFile(str(path))])
            _wait(lambda: not session.loading, "loading")
        assert session.transport.duration == SECONDS, messages
        _check_audio(say, client, session, messages)
        _wait(lambda: not session.rhythm.busy, "finding the beats")
        assert session.rhythm.found, ("no beats", messages)
        say(f"beats: {session.rhythm.tempo:.1f} per minute")
        del engine  # before the objects it shows
    finally:
        session.close()


def _check_audio(say, client, session, messages):
    session.transport.seek(2)
    _wait(lambda: client.position == 2 * RATE, "the audio process")
    say("audio process: ready")
    session.transport.toggle()
    _wait(lambda: session.transport.position > 2.5 or any(messages), "the sound")
    errors = [line for message in messages for line in message.splitlines()]
    assert all(line.startswith(NO_DEVICE) for line in errors), errors
    say(f"sound: {errors[0] if errors else 'played'}")


def _clicks():
    """A song that is only a drum, on each beat."""
    times = np.arange(SECONDS * RATE) / RATE % BEAT
    return 0.8 * np.sin(2 * np.pi * 60 * times) * np.exp(-times / 0.08)


def _wait(condition, what):
    deadline = time.monotonic() + TIMEOUT
    while not condition():
        if time.monotonic() > deadline:
            raise TimeoutError(what)
        QCoreApplication.processEvents()
        time.sleep(0.01)
