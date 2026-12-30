"""Parts and projects, through the interface."""

import pytest
from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest

from gui_tools import click, find_place, load, names, values, wait_for
from kroup.project import read

LEFT, NO_KEY = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def url(path):
    return QUrl.fromLocalFile(str(path))


def shows(window, name):
    return window.findChild(QObject, name).property("opened")


def times(session):
    return [(part.start, part.end) for part in session.parts.parts()]


def drag_part(window, name, x, distance):
    """Drag from a point of a part, in pixels, from its end when negative."""
    part = find_place(window, name)
    start = part.mapToScene(QPointF(x if x >= 0 else part.width() + x, 10)).toPoint()
    QTest.mousePress(window, LEFT, NO_KEY, start)
    for step in range(1, 11):
        QTest.mouseMove(window, start + QPoint(round(distance * step / 10), 0))
        QTest.qWait(1)
    QTest.mouseRelease(window, LEFT, NO_KEY, start + QPoint(distance, 0))
    QTest.qWait(20)


@pytest.fixture
def song(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a_bass.wav", 10), make_file("a_drums.wav", 10)], session)
    return client, session, window


def test_create_edit_and_delete(song):
    client, session, window = song
    QTest.keyClick(window, Qt.Key.Key_P)
    assert not shows(window, "partEditor"), "nothing is selected"
    session.transport.select(2, 4)
    QTest.keyClick(window, Qt.Key.Key_P)
    wait_for(lambda: shows(window, "partEditor"))
    QTest.keyClick(window, Qt.Key.Key_Return)
    assert shows(window, "partEditor"), "it needs a name"
    QTest.mouseClick(window, LEFT, NO_KEY, QPoint(5, 400))
    QTest.qWait(50)
    assert shows(window, "partEditor"), "a click outside does not close it"
    for key in "m s lpf":
        QTest.keyClick(window, key)
    click(window, "swatch2")
    click(window, "partNotes")
    QTest.keyClick(window, "x")
    QTest.keyClick(window, Qt.Key.Key_Return)
    QTest.keyClick(window, "y")
    assert not client.playing and client.gains == [1, 1] and client.loop is None
    QTest.keyClick(window, Qt.Key.Key_Return, CTRL)
    [part] = session.parts.parts()
    assert (part.name, part.color, part.notes) == ("m s lpf", "#7d86b2", "x\ny")
    assert (part.start, part.end) == (2, 4)
    wait_for(lambda: not window.findChild(QObject, "partEditor").property("visible"))

    session.transport.clearSelection()
    click(window, "part0")
    assert (session.transport.selectionStart, session.transport.selectionEnd) == (2, 4)
    QTest.keyClick(window, Qt.Key.Key_L)
    assert client.loop == (16000, 32000)

    part = find_place(window, "part0")
    point = part.mapToScene(QPointF(part.width() / 2, 10)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.RightButton, NO_KEY, point)
    wait_for(lambda: shows(window, "partEditor"))
    QTest.keyClick(window, "z")  # replaces the name, which is selected
    QTest.keyClick(window, Qt.Key.Key_Return)
    assert [part.name for part in session.parts.parts()] == ["z"]
    wait_for(lambda: not window.findChild(QObject, "partEditor").property("visible"))
    QTest.mouseDClick(window, LEFT, NO_KEY, point)
    wait_for(lambda: shows(window, "partEditor"))
    click(window, "deletePart")
    assert session.parts.rowCount() == 0


def test_move_and_resize(song):
    client, session, window = song
    second = window.findChild(QObject, "partStrip").width() / 10
    session.parts.add("verse", "#4f8a8b", "", 1, 8)
    session.parts.add("solo", "#a86f5b", "", 3, 5)  # inside the verse
    session.transport.select(3, 5)
    QTest.qWait(20)
    drag_part(window, "part1", 50, round(second))
    assert times(session) == [(1, 8), pytest.approx((4, 6), abs=0.02)]
    selection = session.transport.selectionStart, session.transport.selectionEnd
    assert selection == pytest.approx((4, 6), abs=0.02), "it stays selected"
    drag_part(window, "part1", 2, -round(second))  # over the edge of the selection
    assert times(session)[1] == pytest.approx((3, 6), abs=0.02)
    drag_part(window, "part1", -2, -round(5 * second))
    start, end = times(session)[1]
    assert end - start == pytest.approx(0.1), "the end cannot cross the start"
    drag_part(window, "part0", 50, round(5 * second))
    assert (3, 10) in times(session), "stays in the song, with its length"
    assert client.position == 0

    before = times(session)
    session.transport.select(3, 10)
    session.transport.select(3, 7)
    assert times(session) == before, "changing the selection does not change the parts"


def test_save_and_open(song, make_file, tmp_path):
    client, session, window = song
    session.tracks.toggleMuted(0)
    session.tracks.setGain(1, 0.5)
    session.transport.setSpeed(0.75)
    assert not session.modified, "nothing to lose without parts"
    session.parts.add("solo", "#a86f5b", "slowly", 3, 5)
    assert session.modified and window.title() == "*a"
    assert session.suggestedProject == url(tmp_path / "a.kroup")
    assert session.saveAs(url(tmp_path / "p"))
    assert not session.modified and window.title() == "a"
    assert (tmp_path / "p.kroup").exists()
    session.tracks.toggleSoloed(1)
    assert session.modified
    QTest.keyClick(window, Qt.Key.Key_S, CTRL)
    assert not session.modified and read(tmp_path / "p.kroup").tracks[1].soloed
    session.tracks.toggleSoloed(1)
    session.tracks.toggleSoloed(1)
    assert not session.modified, "back to what is saved"

    load(session.openFiles, [make_file("x.wav", 2)], session)
    session.transport.setSpeed(1)
    assert session.parts.rowCount() == 0 and not session.hasProject and not session.modified
    load(session.openKnown, str(tmp_path / "p.kroup"), session)
    assert names(session) == ["bass", "drums"] and session.others == ""
    assert client.gains == [0, 0.5] and client.speed == 0.75
    assert times(session) == [(3, 5)] and not session.modified
    load(session.addFiles, [make_file("b.wav", 2)], session)
    assert session.modified and times(session) == [(3, 5)]


def test_parts_survive_another_sample_rate(song, make_file, tmp_path):
    client, session, _ = song
    session.parts.add("solo", "#a86f5b", "", 3, 5)
    session.saveAs(url(tmp_path / "p.kroup"))
    make_file("a_bass.wav", 10, rate=16000)
    load(session.openFiles, [url(tmp_path / "p.kroup")], session)
    session.transport.toggleLooping()
    session.transport.select(*times(session)[0])
    assert client.loop == (48000, 80000)


def test_projects_that_cannot_be_opened(song, make_file, tmp_path):
    _, session, _ = song
    (tmp_path / "bad.kroup").write_text("no")
    session.openFiles([url(tmp_path / "bad.kroup")])
    assert "not a Kroup project" in session.message and names(session) == ["bass", "drums"]
    session.openFiles([url(tmp_path / "bad.kroup"), make_file("x.wav")])
    assert "on its own" in session.message
    session.addFiles([url(tmp_path / "bad.kroup")])
    assert "cannot be added" in session.message and not session.loading
    session.saveAs(url(tmp_path / "p.kroup"))
    (tmp_path / "p.kroup").unlink()
    assert len(session.recents) == 1
    session.openKnown(str(tmp_path / "p.kroup"))
    assert "file not found" in session.message and "library" in session.message
    assert len(session.recents) == 1, "it may be located again"


def test_locate_missing_files(song, tmp_path):
    client, session, window = song
    session.tracks.setGain(1, 0.5)
    session.saveAs(url(tmp_path / "p.kroup"))
    (tmp_path / "new").mkdir()
    for name in ("a_bass.wav", "a_drums.wav"):
        (tmp_path / name).rename(tmp_path / "new" / name)
    session.openFiles([url(tmp_path / "p.kroup")])
    wait_for(lambda: shows(window, "missingFiles"))
    assert len(session.missing) == 2 and not session.canSkipMissing
    session.locate(session.missing[1], url(tmp_path / "new" / "a_drums.wav"))
    assert session.loading and session.missing == [], "the other one was next to it"
    wait_for(lambda: not session.loading)
    assert client.gains == [1, 0.5] and session.modified
    session.save()
    assert read(tmp_path / "p.kroup").tracks[0].path == tmp_path / "new" / "a_bass.wav"


def test_open_without_missing_files(song, make_file, tmp_path):
    client, session, window = song
    session.tracks.setGain(0, 0.25)
    session.tracks.setGain(1, 0.5)
    session.saveAs(url(tmp_path / "p.kroup"))
    saved = read(tmp_path / "p.kroup")
    (tmp_path / "a_bass.wav").unlink()

    session.openFiles([url(tmp_path / "p.kroup")])
    wait_for(lambda: shows(window, "missingFiles"))
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: session.missing == [])
    assert names(session) == ["bass", "drums"], "the song stays"

    session.openFiles([url(tmp_path / "p.kroup")])
    wait_for(lambda: shows(window, "missingFiles"))
    click(window, "skipMissing")
    wait_for(lambda: names(session) == ["drums"] and not session.loading)
    assert client.gains == [0.5] and not session.modified
    session.save()
    assert read(tmp_path / "p.kroup") == saved, "it remembers the missing file"

    (tmp_path / "a_bass.wav").write_text("no")
    load(session.openFiles, [url(tmp_path / "p.kroup")], session)
    assert "a_bass.wav" in session.message and client.gains == [0.5]
    session.save()
    assert read(tmp_path / "p.kroup") == saved, "an unreadable one too"

    load(session.addFiles, [make_file("a_bass.wav", 10)], session)
    session.save()
    paths = [track.path.name for track in read(tmp_path / "p.kroup").tracks]
    assert paths == ["a_drums.wav", "a_bass.wav"], "once added again, it is there only once"


def test_unsaved_changes_when_opening(song, make_file, tmp_path):
    _, session, window = song
    other = make_file("x.wav")
    session.parts.add("solo", "#a86f5b", "", 3, 5)
    session.openFiles([other])
    wait_for(lambda: shows(window, "unsavedPrompt"))
    assert not session.loading
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not window.findChild(QObject, "unsavedPrompt").property("visible"))
    assert not session.confirming and names(session) == ["bass", "drums"]

    session.openFiles([other])
    assert not session.saveAs(url(tmp_path / "no" / "p.kroup"))
    assert "cannot be saved" in session.message and session.modified
    assert not session.confirming and not session.loading, "a failure stops everything"
    (tmp_path / "taken.kroup").write_text("precious")
    assert not session.saveAs(url(tmp_path / "taken"))
    assert (tmp_path / "taken.kroup").read_text() == "precious"

    session.saveAs(url(tmp_path / "p.kroup"))
    session.parts.remove(0)
    session.openFiles([other])
    wait_for(lambda: shows(window, "unsavedPrompt"))
    click(window, "saveChanges")
    wait_for(lambda: names(session) == ["x"] and not session.loading)
    assert read(tmp_path / "p.kroup").parts == ()

    session.parts.add("solo", "#a86f5b", "", 0, 1)
    session.openFiles([url(tmp_path)])  # only lists the songs
    assert not session.confirming
    session.openSong(0)
    wait_for(lambda: shows(window, "unsavedPrompt"))
    click(window, "discardChanges")
    wait_for(lambda: names(session) == ["bass", "drums"] and not session.loading)
    assert session.parts.rowCount() == 0 and not session.modified


def test_unsaved_changes_when_closing(song):
    _, session, window = song
    session.parts.add("solo", "#a86f5b", "", 3, 5)
    window.close()
    assert window.isVisible()
    wait_for(lambda: shows(window, "unsavedPrompt"))
    click(window, "cancelPending")
    assert window.isVisible() and session.modified
    window.close()
    wait_for(lambda: shows(window, "unsavedPrompt"))
    click(window, "discardChanges")
    assert not window.isVisible()


def test_saving_the_first_time_asks_where_then_closes(song, tmp_path):
    _, session, window = song
    session.parts.add("solo", "#a86f5b", "", 3, 5)
    window.close()
    wait_for(lambda: shows(window, "unsavedPrompt"))
    click(window, "saveChanges")
    dialog = window.findChild(QObject, "saveDialog")
    assert dialog.property("visible") and window.isVisible()
    dialog.reject()
    QTest.qWait(50)
    assert window.isVisible() and not session.confirming
    window.close()
    session.saveAs(url(tmp_path / "p.kroup"))
    assert not window.isVisible()


def test_each_song_is_saved_with_a_new_dialog(song, make_file, tmp_path):
    """The dialog of the Linux desktops, not the one of the tests, proposes its previous answer again."""
    _, session, window = song

    def ask():
        QTest.keyClick(window, Qt.Key.Key_S, CTRL | Qt.KeyboardModifier.ShiftModifier)
        QTest.qWait(50)
        [dialog] = window.findChildren(QObject, "saveDialog")
        assert dialog.property("visible")
        return dialog

    first = ask()
    assert first.property("selectedFile") == url(tmp_path / "a.kroup")
    gone = []
    first.destroyed.connect(lambda: gone.append(True))
    ask()
    assert not gone, "it is already open"
    first.reject()
    session.saveAs(url(tmp_path / "p.kroup"))
    load(session.openFiles, [make_file("b.wav")], session)
    second = ask()
    assert gone and second.property("selectedFile") == url(tmp_path / "b.kroup")
    second.reject()


class Browser(QObject):
    """Receives the pages to open, instead of the browser."""

    def __init__(self):
        super().__init__()
        self.pages = []

    @Slot(QUrl)
    def show(self, page):
        self.pages.append(page.toString())


def test_give_feedback(gui):
    _, _, window = gui
    browser = Browser()
    QDesktopServices.setUrlHandler("https", browser, "show")
    try:
        click(window, "projectButton")
        menu = window.findChild(QObject, "projectMenu")
        wait_for(lambda: menu.property("opened"))
        click(window, "feedbackItem")
        wait_for(lambda: browser.pages)
    finally:
        QDesktopServices.unsetUrlHandler("https")
    assert browser.pages == ["https://github.com/kleag/kroup/discussions"]


def test_project_menu(song, tmp_path):
    client, session, window = song
    session.saveAs(url(tmp_path / "p.kroup"))
    session.tracks.toggleMuted(0)
    click(window, "projectButton")
    menu = window.findChild(QObject, "projectMenu")
    wait_for(lambda: menu.property("opened"))
    shown = values(window, """item => item.visible && item.objectName.startsWith("recentItem")
                              && item.objectName""")
    assert shown == ["recentItem0"]
    click(window, "saveItem")
    assert not session.modified
    wait_for(lambda: not menu.property("visible"))
    session.tracks.toggleMuted(1)
    session.save()
    click(window, "projectButton")
    wait_for(lambda: menu.property("opened"))
    loadings = []  # it may be over before the click returns
    session.loadingChanged.connect(lambda: loadings.append(session.loading))
    click(window, "recentItem0")
    wait_for(lambda: loadings and not session.loading)
    assert client.gains == [0, 0]
