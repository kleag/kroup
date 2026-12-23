import time

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlExpression, qmlContext
from PySide6.QtTest import QTest

from kroup.app import create_window
from kroup.session import Session


class FakeClient:
    """Obeys commands at once, without sound."""

    def __init__(self):
        self.position = self.limited = self.underruns = self.rate = 0
        self.playing = False
        self.tracks = []
        self.errors = []

    def set_tracks(self, tracks, rate, restart=True):
        self.release([track for track in self.tracks if track not in tracks])
        self.tracks, self.rate = list(tracks), rate
        if restart:
            self.stop()

    def play(self):
        self.playing = True

    def pause(self):
        self.playing = False

    def stop(self):
        self.position, self.playing = 0, False

    def seek(self, frame):
        self.position = frame

    def poll(self):
        errors, self.errors = self.errors, []
        return errors

    def release(self, tracks):
        for track in tracks:
            track.release()

    def close(self):
        self.release(self.tracks)
        self.tracks = []


@pytest.fixture(scope="module")
def app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def gui(app):
    """The session and its window; fails on any QML warning."""
    warnings = []
    previous = qInstallMessageHandler(lambda kind, context, text: warnings.append(text))
    client = FakeClient()
    session = Session(client)
    engine = create_window(session)
    assert engine.rootObjects(), warnings
    yield client, session, engine.rootObjects()[0]
    del engine
    session.close()
    app.processEvents()
    qInstallMessageHandler(previous)
    assert not [text for text in warnings if ".qml" in text], warnings


@pytest.fixture
def make_file(tmp_path):
    def make(name, seconds=1, rate=8000):
        path = tmp_path / name
        sf.write(path, np.zeros((seconds * rate, 2)), rate)
        return QUrl.fromLocalFile(str(path))
    return make


def wait_for(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        QTest.qWait(10)


def load(action, urls, session):
    action(urls)
    assert session.loading
    wait_for(lambda: not session.loading)
    QTest.qWait(50)


def test_open_play_seek(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("é [4K]_bass%L.wav", 10), make_file("drums.wav", 5)], session)
    assert session.tracks.rowCount() == 2
    assert session.tracks.data(session.tracks.index(0)) == "é [4K]_bass%L"
    assert session.transport.duration == 10

    QTest.keyClick(window, Qt.Key.Key_Space)
    assert client.playing
    button = window.findChild(QObject, "playButton")
    center = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)
    assert not client.playing

    area = window.findChild(QObject, "seekArea")
    start = area.mapToScene(QPointF(0, 0)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     start + QPoint(round(area.width() / 2), 60))
    assert client.position == pytest.approx(5 * 8000, rel=0.01)
    wait_for(lambda: session.transport.position == pytest.approx(5, rel=0.01))
    QTest.keyClick(window, Qt.Key.Key_Home)
    assert client.position == 0


def test_add_keeps_song_and_rate(gui, make_file):
    client, session, _ = gui
    load(session.openFiles, [make_file("a.wav")], session)
    load(session.addFiles, [make_file("b.wav", 3, rate=16000)], session)
    assert [track.rate for track in client.tracks] == [8000, 8000]
    assert session.transport.duration == pytest.approx(3, abs=0.01)
    load(session.openFiles, [make_file("c.wav", rate=16000)], session)
    assert [track.name for track in client.tracks] == ["c"] and client.rate == 16000


def test_bad_files_are_named_and_others_load(gui, make_file, tmp_path):
    client, session, window = gui
    (tmp_path / "bad.wav").write_text("no")
    bad = QUrl.fromLocalFile(str(tmp_path / "bad.wav"))
    load(session.openFiles, [bad, make_file("good.wav")], session)
    assert "bad.wav" in window.findChild(QObject, "message").property("text")
    assert len(client.tracks) == 1
    load(session.openFiles, [bad], session)
    assert len(client.tracks) == 1, "the current song must stay"


def test_engine_errors_are_shown(gui):
    client, session, _ = gui
    client.errors = ["No sound"]
    wait_for(lambda: session.message == "No sound")
    session.dismissMessage()
    assert session.message == ""


def test_file_dialog_selects_several_files(gui, make_file):
    client, session, window = gui
    dialog = window.findChild(QObject, "fileDialog")
    multiple = QQmlExpression(qmlContext(dialog), dialog, "fileMode === FileDialog.OpenFiles")
    assert multiple.evaluate()[0] is True
    # A QML list of URLs must reach Python as it is.
    urls = ", ".join(f"'{make_file(name).toString()}'" for name in ("a.wav", "b.wav"))
    expression = QQmlExpression(qmlContext(dialog), dialog, f"session.openFiles([{urls}])")
    expression.evaluate()
    assert not expression.hasError(), expression.error().toString()
    wait_for(lambda: len(client.tracks) == 2)
