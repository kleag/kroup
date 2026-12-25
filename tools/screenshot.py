"""Make docs/images/kroup.png: the window, with a song made up for it.

    .venv/bin/python tools/screenshot.py [LANGUAGE]

With a language, such as "fr", make kroup.fr.png, for the documentation in this language.
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).parents[1] / "tests"))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from gui_tools import FakeClient, wait_for  # noqa: E402
from kroup import i18n  # noqa: E402
from kroup.app import create_window  # noqa: E402
from kroup.lrc import FoundLyrics, parse_lrc  # noqa: E402
from kroup.session import Session  # noqa: E402

IMAGES = Path(__file__).parents[1] / "docs/images"
RATE = 22050
BEAT = 0.5  # seconds
BARS = 16
PARTS = (("Intro", "#4f8a8b", 0, 4), ("Verse", "#a86f5b", 4, 8),  # bars
         ("Chorus", "#7d86b2", 8, 12), ("Verse 2", "#a86f5b", 12, 16))
NAMES = {"fr": {"Verse": "Couplet", "Chorus": "Refrain", "Verse 2": "Couplet 2"}}  # of the parts

LYRICS = """[00:08.00]Paper boats on a tin river
[00:10.00]Carry the morning away
[00:12.00]Nobody asks where they are going
[00:14.00]Nobody asks them to stay
[00:16.00]Oh, turn the wheel
[00:18.00]Turn it slow
[00:20.00]Every river has a song
[00:22.00]That only paper boats know
[00:24.00]Lanterns are lit on the water
[00:26.00]One for each name that we knew
[00:28.00]Paper is thin but it carries
[00:30.00]Me to you"""


class MadeUpLyrics:
    """Instead of the database."""

    def search(self, words, done):
        done([FoundLyrics("Practice song", "Kroup", BARS * 4 * BEAT, parse_lrc(LYRICS))], "")

    def cancel(self):
        pass


def hits(times, length, decay, sound):
    """Repeat a sound that fades out."""
    out = np.zeros(int(BARS * 4 * BEAT * RATE))
    time = np.arange(int(length * RATE)) / RATE
    for start in times:
        first = int(start * RATE)
        note = (sound(time, start) * np.exp(-time / decay))[:len(out) - first]
        out[first:first + len(note)] += note
    return out


def song():
    random = np.random.default_rng(1)
    beats = np.arange(BARS * 4) * BEAT
    chord = [220, 175, 131, 196]

    def pitch(start):
        return chord[int(start / (4 * BEAT)) % 4]

    kick = hits(beats[::2], 0.3, 0.08, lambda t, _: np.sin(2 * np.pi * 60 * t))
    snare = hits(beats[1::2], 0.2, 0.05, lambda t, _: random.uniform(-0.6, 0.6, len(t)))
    hat = hits(np.arange(BARS * 8) * BEAT / 2, 0.05, 0.02,
               lambda t, _: random.uniform(-0.3, 0.3, len(t)))
    bass = hits(beats[16:], 0.45, 0.3, lambda t, s: np.sin(np.pi * pitch(s) * t))
    guitar = hits(beats[::4], 2, 0.9, lambda t, s: sum(
        np.sin(2 * np.pi * pitch(s) * ratio * t) for ratio in (1, 1.25, 1.5)) / 3)
    voice = hits(np.concatenate([beats[16:30:2], beats[32:46], beats[48:62:2]]), 0.9, 0.5,
                 lambda t, s: np.sin(2 * np.pi * 2 * pitch(s) * t) * np.minimum(1, t * 8))
    return {"vocals": voice, "guitar": guitar, "bass": bass, "drums": kick + snare + hat}


def main():
    language = sys.argv[1] if len(sys.argv) > 1 else i18n.SOURCE
    image = IMAGES / ("kroup.png" if language == i18n.SOURCE else f"kroup.{language}.png")
    app = QGuiApplication([])
    i18n.install(app, language)
    QQuickStyle.setStyle("Basic")
    client = FakeClient()
    session = Session(client, lyrics_source=MadeUpLyrics())
    engine = create_window(session)
    window = engine.rootObjects()[0]
    with tempfile.TemporaryDirectory() as folder:
        files = []
        for name, sound in song().items():
            files.append(Path(folder) / f"Practice song_{name}.wav")
            sf.write(files[-1], sound * 0.8, RATE)
        session.openFiles([QUrl.fromLocalFile(str(file)) for file in files])
        wait_for(lambda: not session.loading and session.rhythm.found)
        for name, color, first, last in PARTS:
            name = NAMES.get(language, {}).get(name, name)
            session.parts.add(name, color, "", first * 4 * BEAT, last * 4 * BEAT)
        session.transport.select(8 * 4 * BEAT, 12 * 4 * BEAT)
        client.position = int(9.5 * 4 * BEAT * RATE)
        QTest.qWait(1000)
        IMAGES.mkdir(parents=True, exist_ok=True)
        assert window.grabWindow().save(str(image))
    del engine
    session.close()
    app.processEvents()


if __name__ == "__main__":
    main()
