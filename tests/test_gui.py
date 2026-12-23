import time

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlExpression, qmlContext
from PySide6.QtTest import QTest

from kroup.app import create_window
from kroup.audio.loader import as_array
from kroup.session import Session


class FakeClient:
    """Obeys commands at once, without sound."""

    def __init__(self):
        self.position = self.limited = self.underruns = self.rate = 0
        self.playing = False
        self.tracks = []
        self.gains = []
        self.errors = []

    def set_tracks(self, tracks, rate, gains, restart=True):
        self.release([track for track in self.tracks if track not in tracks])
        self.tracks, self.rate, self.gains = list(tracks), rate, gains
        if restart:
            self.stop()

    def set_gains(self, gains):
        self.gains = gains

    def set_speed(self, speed):
        self.speed = speed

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
    load(session.openFiles, [make_file("é [4K]_tabla%L.wav", 10), make_file("drums.wav", 5)], session)
    assert session.tracks.rowCount() == 2
    assert session.tracks.data(session.tracks.index(0)) == "é [4K]_tabla%L"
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


def click(window, name, x=0.5):
    item = window.findChild(QObject, name) or next(
        child for child in descendants(window.contentItem()) if child.objectName() == name)
    point = item.mapToScene(QPointF(item.width() * x, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    QTest.qWait(20)
    return item


def descendants(item):
    for child in item.childItems():
        yield child
        yield from descendants(child)


def test_mute_solo_volume(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file(f"{name}.wav") for name in "abc"], session)
    assert client.gains == [1, 1, 1]
    click(window, "mute0")
    assert client.gains == [0, 1, 1]
    click(window, "solo0")
    assert client.gains == [0, 0, 0], "mute wins over solo"
    click(window, "solo2")
    click(window, "mute0")
    assert client.gains == [1, 0, 1]
    click(window, "solo0")
    click(window, "solo2")

    slider = click(window, "volume1", 0.5)
    assert client.gains[1] == pytest.approx(0.25, abs=0.03)
    assert slider.property("value") == pytest.approx(0.5, abs=0.03)
    unity = 5 + slider.property("unity") * (slider.width() - 10)  # the handle is 10 wide
    click(window, "volume1", unity / slider.width())
    assert client.gains[1] == 1, "snaps to 0 dB"
    click(window, "volume1", 0.01)
    assert client.gains[1] == pytest.approx(0, abs=0.001)
    level = click(window, "level1")
    assert client.gains == [1, 1, 1] and level.property("text") == "0.0"
    assert slider.property("value") == pytest.approx(slider.property("unity"))


def test_speed(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 10)], session)
    label = window.findChild(QObject, "speedLabel")
    assert label.property("text") == "100%"
    slider = click(window, "speedSlider", 0.17)
    assert client.speed == round(client.speed, 2) == pytest.approx(0.39, abs=0.02)
    assert label.property("text") == f"{client.speed:.0%}"
    mark = 5 + (slider.width() - 10) / 4  # the handle is 10 wide
    click(window, "speedSlider", (mark + 3) / slider.width())
    assert client.speed == 0.5, "sticks to the mark"
    click(window, "speedSlider", 0.01)
    assert client.speed == 0.25
    load(session.openFiles, [make_file("b.wav", 5)], session)
    assert session.transport.speed == 0.25 and session.transport.duration == 5
    click(window, "speedSlider", 0.99)
    assert client.speed == 1.25 and label.property("text") == "125%"
    mark = 5 + (slider.width() - 10) * 3 / 4
    click(window, "speedSlider", (mark + 3) / slider.width())
    assert client.speed == 1, "sticks to normal speed"


def test_volume_handle_sticks_to_unity(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav")], session)
    session.tracks.setGain(0, 0.25)
    slider = click(window, "volume0", 0.2)
    unity = slider.property("unity")
    mark = 5 + unity * (slider.width() - 10)  # the handle is 10 wide
    button, no_key = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

    def at(x):
        return slider.mapToScene(QPointF(x, slider.height() / 2)).toPoint()

    def stuck():
        return client.gains == [1] and slider.property("value") == pytest.approx(unity)

    QTest.mousePress(window, button, no_key, at(mark - 40))
    seen = []
    for offset in range(-39, 13):
        QTest.mouseMove(window, at(mark + offset))
        QTest.qWait(1)
        seen.append((offset, stuck()))
    assert all(state == (abs(offset) <= 5) for offset, state in seen
               if abs(abs(offset) - 5) > 1), seen
    assert client.gains[0] > 1
    QTest.mouseMove(window, at(mark + 3))
    QTest.mouseRelease(window, button, no_key, at(mark + 3))
    QTest.qWait(20)
    assert stuck(), "it stays there when released"


def test_track_shortcuts(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav"), make_file("b.wav")], session)
    assert window.findChild(QObject, "lanes").property("currentIndex") == 0
    QTest.keyClick(window, Qt.Key.Key_Down)
    QTest.keyClick(window, Qt.Key.Key_M)
    assert client.gains == [1, 0]
    QTest.keyClick(window, Qt.Key.Key_M)
    QTest.keyClick(window, Qt.Key.Key_S)
    assert client.gains == [0, 1]
    for _ in range(6):
        QTest.keyClick(window, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)
    assert client.gains[1] == pytest.approx(0.501, abs=0.001)
    click(window, "level0")
    assert window.findChild(QObject, "lanes").property("currentIndex") == 0, "a click selects"
    QTest.keyClick(window, Qt.Key.Key_Down)

    load(session.addFiles, [make_file("c.wav")], session)
    assert client.gains == [0, pytest.approx(0.501, abs=0.001), 0], "controls are kept"
    assert window.findChild(QObject, "lanes").property("currentIndex") == 1
    load(session.openFiles, [make_file("d.wav")], session)
    assert client.gains == [1]
    assert window.findChild(QObject, "lanes").property("currentIndex") == 0


def test_volume_steps_reach_silence_and_come_back(gui, make_file):
    client, session, _ = gui
    load(session.openFiles, [make_file("a.wav")], session)
    for _ in range(50):
        session.tracks.stepGain(0, -1)
    assert client.gains == [0]
    session.tracks.stepGain(0, 1)
    assert client.gains == [pytest.approx(0.01)]
    for _ in range(60):
        session.tracks.stepGain(0, 1)
    assert client.gains == [2]
    session.tracks.setGain(0, 0.001)  # the slider goes lower than the steps
    session.tracks.stepGain(0, 1)
    assert client.gains == [pytest.approx(0.01)]
    session.tracks.setGain(0, 0.001)
    session.tracks.stepGain(0, -1)
    assert client.gains == [0]
    session.tracks.stepGain(5, 1)
    session.tracks.toggleMuted(-1)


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


def names(session):
    return [session.tracks.data(session.tracks.index(row))
            for row in range(session.tracks.rowCount())]


def test_one_stem_offers_the_others(gui, make_file):
    client, session, window = gui
    title = "É_100%25 [4K] #1"
    bass, *_ = [make_file(f"{title}_({name})_BS-Roformer-SW.wav")
                for name in ("bass", "drums", "vocals")]
    make_file("Else_(drums)_BS-Roformer-SW.wav")
    load(session.openFiles, [bass], session)
    assert names(session) == ["bass"] and window.title() == title
    assert "drums, vocals" in window.findChild(QObject, "others").property("text")
    session.tracks.setGain(0, 0.5)
    click(window, "addOthers")
    wait_for(lambda: not session.loading)
    assert names(session) == ["bass", "drums", "vocals"] and window.title() == title
    assert client.gains == [0.5, 1, 1]
    assert session.others == ""

    load(session.openFiles, [bass], session)
    click(window, "dismissOthers")
    assert session.others == "" and names(session) == ["bass"]


def test_no_offer_for_several_files_or_no_pattern(gui, make_file):
    _, session, window = gui
    files = [make_file(name) for name in ("a_bass.wav", "a_drums.wav", "a_other.wav", "x.wav")]
    load(session.openFiles, files[:2], session)
    assert session.others == "" and names(session) == ["bass", "drums"]
    load(session.openFiles, files[3:], session)
    assert session.others == "" and names(session) == ["x"] and window.title() == "Kroup"
    load(session.addFiles, files[:1], session)
    assert session.others == "" and names(session) == ["x", "a_bass"]


def test_failure_keeps_the_title(gui, make_file, tmp_path):
    _, session, window = gui
    load(session.openFiles, [make_file("a_bass.wav")], session)
    (tmp_path / "b_bass.wav").write_text("no")
    load(session.openFiles, [QUrl.fromLocalFile(str(tmp_path / "b_bass.wav"))], session)
    assert window.title() == "a" and names(session) == ["bass"]


def test_folder_lists_songs(gui, make_file, tmp_path):
    client, session, window = gui
    for name in ("a_bass", "a_drums", "b%_bass", "b%_drums", "c_bass"):
        make_file(f"{name}.wav")
    folder = QUrl.fromLocalFile(str(tmp_path))
    load(session.openFiles, [make_file("x.wav"), make_file("y.wav")], session)
    popup = window.findChild(QObject, "songList")
    songs = window.findChild(QObject, "songs")

    session.openFiles([folder])
    wait_for(lambda: popup.property("opened"))
    assert [song["title"] for song in session.songs] == ["a", "b%", "c"]
    for key in (Qt.Key.Key_Space, Qt.Key.Key_M):
        QTest.keyClick(window, key)
    assert not client.playing and client.gains == [1, 1], "the list blocks the shortcuts"
    QTest.keyClick(window, Qt.Key.Key_Down)
    assert songs.property("currentIndex") == 1
    assert window.findChild(QObject, "lanes").property("currentIndex") == 0
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not popup.property("visible"))
    assert session.songs == [] and names(session) == ["x", "y"]

    session.openFiles([folder])
    wait_for(lambda: popup.property("opened"))
    assert songs.property("currentIndex") == 0
    QTest.keyClick(window, Qt.Key.Key_Down)
    QTest.keyClick(window, Qt.Key.Key_Return)
    wait_for(lambda: names(session) == ["bass", "drums"] and not session.loading)
    assert window.title() == "b%" and session.others == ""
    wait_for(lambda: not popup.property("visible"))
    QTest.keyClick(window, Qt.Key.Key_Space)
    assert client.playing, "the shortcuts work again"

    session.openFiles([folder])
    wait_for(lambda: popup.property("opened"))
    row = next(item for item in descendants(songs) if item.objectName() == "song2")
    center = row.mapToScene(QPointF(row.width() / 2, row.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)
    wait_for(lambda: window.title() == "c" and not session.loading)


def test_folder_without_songs(gui, make_file, tmp_path):
    _, session, window = gui
    make_file("x.wav")
    session.openFiles([QUrl.fromLocalFile(str(tmp_path))])
    assert "no song found" in session.message and not session.loading
    assert not window.findChild(QObject, "songList").property("visible")


def test_ardour_halves_are_one_track(gui, tmp_path):
    client, session, window = gui
    for name in ("a_b_bass", "a_b_drums"):
        for side, value in (("L", 0.5), ("R", -0.5)):
            sf.write(tmp_path / f"{name}%{side}.wav", np.full(800, value), 8000)
    load(session.openFiles, [QUrl.fromLocalFile(str(tmp_path / "a_b_bass%R.wav"))], session)
    assert names(session) == ["bass"] and session.others == "drums"
    session.openFiles([QUrl.fromLocalFile(str(tmp_path))])
    load(lambda _: session.openSong(0), None, session)
    assert names(session) == ["bass", "drums"] and window.title() == "a_b"
    for track in client.tracks:
        assert as_array(track.memory, track.frames)[10].tolist() == [0.5, -0.5]
