import json
import os
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, load, names, no_beats, values, wait_for
from kroup import library as library_module
from kroup.app import create_window
from kroup.library import Library, LibraryError, status
from kroup.project import Project, TrackEntry, write
from kroup.session import Session


@pytest.fixture
def clock(monkeypatch):
    """Each use of a song is one second after the previous one."""
    seconds = iter(range(1000, 2000))
    monkeypatch.setattr(library_module.time, "time", lambda: next(seconds))


def known(path):
    """As the library knows it: on Windows, with a drive."""
    return os.path.abspath(path)


def shown(library, order):
    return [song.name for song in library.sorted(order)]


def grouped(library):
    return [(label, song.name) for label, song in library.grouped()]


def test_sorting(clock):
    library = Library()
    for name in ("Zoé", "été", "Eté 2", "abc", "Fin"):
        library.touch(known(f"/{name}.kroup"))
    library.touch(known("/abc.kroup"))
    assert shown(library, "name") == ["abc", "été", "Eté 2", "Fin", "Zoé"]
    assert shown(library, "used") == ["abc", "Fin", "Eté 2", "été", "Zoé"]
    library.set_labels(known("/Zoé.kroup"), ["  Rock  lent "])
    library.set_labels(known("/abc.kroup"), ["rock LENT", " ", "à jouer", "À Jouer"])
    assert library.labels() == ["à jouer", "Rock lent"], "the same label, as first spelled"
    assert grouped(library) == [("à jouer", "abc"), ("Rock lent", "abc"), ("Rock lent", "Zoé"),
                                ("", "été"), ("", "Eté 2"), ("", "Fin")]
    library.set_labels(known("/abc.kroup"), ["À jouer", "ROCK lent"])
    assert library.labels() == ["À jouer", "Rock lent"], "its only song may change the spelling"
    library.set_labels(known("/abc.kroup"), ["Rock lent"])
    assert library.labels() == ["Rock lent"]
    library.set_labels(known("/abc.kroup"), [])
    assert grouped(library)[0] == ("Rock lent", "Zoé") and ("", "abc") in grouped(library)


def test_labels_are_kept(tmp_path):
    file = tmp_path / "library.json"
    file.write_text('{"version": 1, "songs": [{"path": "/a", "label": "x", "used": 1},'
                    ' {"path": "/b", "label": "", "used": 1}]}')
    library = Library(file)
    library.load()
    assert grouped(library) == [("x", "a"), ("", "b")]
    for labels, version in (["y", "x"], 2), (["y"], 1), ([], 1):  # 1 as long as the older Kroup can read it
        library.set_labels("/a", labels)
        assert json.loads(file.read_text())["version"] == version
        again = Library(file)
        again.load()
        assert [song.labels for song in again.sorted("name")] == [tuple(sorted(labels)), ()]


def test_two_windows(tmp_path):
    file = tmp_path / "data" / "library.json"
    first, second = Library(file), Library(file)
    first.touch(known("/a.kroup"))
    second.touch(known("/b.kroup"))
    first.set_labels(known("/b.kroup"), ["x"])
    second.remove(known("/a.kroup"))
    first.load()
    assert [(song.path, song.labels) for song in first.sorted("name")] == [(known("/b.kroup"), ("x",))]
    assert [path.name for path in file.parent.iterdir()] == ["library.json"]


def test_relocate():
    library = Library()
    for path, labels in (known("/old.kroup"), ["x", "old"]), (known("/new.kroup"), ["new", "x"]):
        library.touch(path)
        library.set_labels(path, labels)
    library.relocate(known("/old.kroup"), known("/new.kroup"))
    [song] = library.sorted("name")
    assert (song.path, song.labels) == (known("/new.kroup"), ("new", "old", "x"))
    library.relocate(known("/gone.kroup"), known("/other.kroup"))
    assert known("/other.kroup") not in library


@pytest.mark.parametrize("content", [
    "{", "[]", '"a"', "{}", '{"version": 1, "songs": [3]}',
    '{"version": 1, "songs": [{"path": "/a", "label": null, "used": 1}]}',
    '{"version": 1, "songs": [{"path": "/a", "label": "", "used": NaN}]}',
    '{"version": 2, "songs": [{"path": "/a", "labels": "rock", "used": 1}]}',
    '{"version": 2, "songs": [{"path": "/a", "labels": ["rock", 3], "used": 1}]}'])
def test_damaged_library_is_kept(tmp_path, content):
    file = tmp_path / "library.json"
    file.write_text(content)
    library = Library(file)
    with pytest.raises(LibraryError, match="damaged"):
        library.load()
    assert file.read_text() == content
    with pytest.raises(LibraryError, match="kept as library.json.damaged1"):
        library.touch(known("/a.kroup"))
    assert (tmp_path / "library.json.damaged1").read_text() == content
    library.load()
    assert known("/a.kroup") in library


def test_library_of_a_newer_version(tmp_path):
    file = tmp_path / "library.json"
    file.write_text('{"version": 3}')
    with pytest.raises(LibraryError, match="newer"):
        Library(file).touch(known("/a.kroup"))
    assert file.read_text() == '{"version": 3}'


def test_failed_write_keeps_the_library(tmp_path, monkeypatch):
    file = tmp_path / "library.json"
    library = Library(file)
    library.touch(known("/a.kroup"))
    before = file.read_text()

    def fail(*_):
        raise OSError(28, "No space left")
    monkeypatch.setattr("os.replace", fail)
    with pytest.raises(LibraryError, match="No space left"):
        library.touch(known("/b.kroup"))
    assert file.read_text() == before and list(tmp_path.iterdir()) == [file]


def test_starts_with_the_recent_projects(tmp_path):
    (tmp_path / "recent.json").write_text(json.dumps(["/b.kroup", "/a.kroup"]))
    library = Library(tmp_path / "library.json")
    library.load()
    assert shown(library, "used") == ["b", "a"]
    library.remove("/a.kroup")
    library.remove("/b.kroup")
    library.load()
    assert shown(library, "used") == [], "only once"


def test_status(tmp_path):
    path = tmp_path / "a.kroup"
    assert status(path) == "missing"
    path.write_text("no")
    assert status(path) == "damaged"
    write(path, Project((TrackEntry(tmp_path / "a.wav"),)))
    assert status(path) == "incomplete"
    (tmp_path / "a.wav").touch()
    assert status(path) == ""


# Through the interface

def url(path):
    return QUrl.fromLocalFile(str(path))


def popup(window, name):
    return window.findChild(QObject, name)


def open_library(window):
    QTest.keyClick(window, Qt.Key.Key_L, Qt.KeyboardModifier.ControlModifier)
    wait_for(lambda: popup(window, "library").property("opened"))
    rows = popup(window, "librarySongs")
    # All of them: the view may make the first one before the others
    wait_for(lambda: len(values(window, "item => /^forget[0-9]+$/.test(item.objectName) && item.width"))
             == rows.property("count"))
    QTest.qWait(20)


def edit_labels(window, row):
    click(window, f"labels{row}")
    wait_for(lambda: popup(window, "labelEditor").property("opened"))


def enter(window, text):
    for key in text:
        QTest.keyClick(window, key)
    QTest.keyClick(window, Qt.Key.Key_Return)
    QTest.qWait(20)


def texts(window):
    return values(window, "item => item.visible && item.text")


@pytest.fixture
def songs(gui, make_file, tmp_path, clock):
    """Three saved songs: c, then b, then a, which is open."""
    client, session, window = gui
    for name in "cba":
        load(session.openFiles, [make_file(f"{name}.wav")], session)
        assert session.saveAs(url(tmp_path / f"{name}.kroup"))
    return client, session, window


def test_only_projects_are_added(gui, make_file, tmp_path):
    _, session, window = gui
    load(session.openFiles, [make_file("a.wav")], session)
    open_library(window)
    assert session.library == [] and any("No song yet" in text for text in texts(window))
    assert session.saveAs(url(tmp_path / "a.kroup"))
    session.listLibrary()
    assert [song["name"] for song in session.library] == ["a"]


def test_open_from_the_library(songs):
    client, session, window = songs
    session.parts.add("solo", "#a86f5b", "", 0, 1)
    open_library(window)
    assert [song["name"] for song in session.library] == ["a", "b", "c"]
    QTest.keyClick(window, Qt.Key.Key_Down)
    QTest.keyClick(window, Qt.Key.Key_Return)
    wait_for(lambda: popup(window, "unsavedPrompt").property("opened"))
    click(window, "discardChanges")
    wait_for(lambda: names(session) == ["b"] and not session.loading)
    wait_for(lambda: not popup(window, "library").property("visible"))
    open_library(window)
    assert [song["name"] for song in session.library] == ["b", "a", "c"], "it was just used"
    click(window, "librarySong2")
    wait_for(lambda: names(session) == ["c"] and not session.loading)
    assert not client.playing


def test_open_from_the_project_menu(songs):
    _, session, window = songs
    click(window, "projectButton")
    wait_for(lambda: popup(window, "projectMenu").property("opened"))
    click(window, "libraryItem")
    wait_for(lambda: popup(window, "library").property("opened"))
    wait_for(lambda: not popup(window, "projectMenu").property("visible"))
    QTest.keyClick(window, Qt.Key.Key_Down)
    QTest.keyClick(window, Qt.Key.Key_Return)
    wait_for(lambda: names(session) == ["b"] and not session.loading)


def test_label_and_group(songs):
    client, session, window = songs
    open_library(window)
    edit_labels(window, 1)
    enter(window, "m s lpf")
    assert popup(window, "labelEditor").property("opened"), "for another label"
    QTest.keyClick(window, Qt.Key.Key_Return)
    assert not client.playing and client.gains == [1] and client.loop is None
    assert [song["labels"] for song in session.library] == [[], ["m s lpf"], []]
    wait_for(lambda: not popup(window, "labelEditor").property("visible"))
    assert popup(window, "librarySongs").property("currentIndex") == 1

    click(window, "sort_label")
    assert [song["name"] for song in session.library] == ["b", "a", "c"]
    assert [song["startsGroup"] for song in session.library] == [True, True, False]
    assert "No label" in texts(window)
    edit_labels(window, 2)
    click(window, "offeredLabel0")
    click(window, "acceptLabel")
    assert [song["name"] for song in session.library] == ["b", "c", "a"]
    wait_for(lambda: not popup(window, "labelEditor").property("visible"))
    click(window, "sort_name")
    assert [song["name"] for song in session.library] == ["a", "b", "c"]
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not popup(window, "library").property("visible"))


def test_several_labels(songs):
    _, session, window = songs
    open_library(window)
    edit_labels(window, 0)
    enter(window, "rock")
    enter(window, "slow")
    enter(window, "Rock")  # spelled better
    for key in "live":
        QTest.keyClick(window, key)
    click(window, "acceptLabel")  # with what is still typed
    assert session.library[0]["labels"] == ["live", "Rock", "slow"]
    assert "live, Rock, slow" in texts(window)
    wait_for(lambda: not popup(window, "labelEditor").property("visible"))

    click(window, "sort_label")
    assert [(song["group"], song["name"]) for song in session.library] == [
        ("live", "a"), ("Rock", "a"), ("slow", "a"), ("", "b"), ("", "c")]
    assert [song["startsGroup"] for song in session.library] == [True, True, True, True, False]
    assert {"live", "Rock", "slow", "No label"} <= set(texts(window))

    edit_labels(window, 1)
    click(window, "offeredLabel0")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not popup(window, "labelEditor").property("visible"))
    assert session.labels == ["live", "Rock", "slow"], "cancelled"

    edit_labels(window, 1)
    click(window, "offeredLabel0")
    click(window, "acceptLabel")
    assert [(song["group"], song["name"]) for song in session.library] == [
        ("Rock", "a"), ("slow", "a"), ("", "b"), ("", "c")]
    assert popup(window, "librarySongs").property("currentIndex") == 0, "still in Rock"
    wait_for(lambda: not popup(window, "labelEditor").property("visible"))

    edit_labels(window, 0)
    click(window, "offeredLabel0")
    click(window, "offeredLabel1")
    click(window, "acceptLabel")
    assert session.labels == [] and [song["name"] for song in session.library] == ["a", "b", "c"]


def test_remove_keeps_the_files(songs, tmp_path):
    _, session, window = songs
    before = sorted(tmp_path.iterdir())
    open_library(window)
    click(window, "forget1")
    assert [song["name"] for song in session.library] == ["a", "c"]
    assert [song["name"] for song in session.recents] == ["a", "c"]
    assert sorted(tmp_path.iterdir()) == before and len(before) == 6
    assert popup(window, "library").property("opened")


def test_moved_songs(songs, tmp_path):
    _, session, window = songs
    session.setLabels(str(tmp_path / "b.kroup"), ["x"])
    (tmp_path / "new").mkdir()
    for name in ("b.kroup", "b.wav", "c.wav"):
        (tmp_path / name).rename(tmp_path / "new" / name)
    open_library(window)
    assert [song["status"] for song in session.library] == ["", "missing", "incomplete"]
    assert any(text.startswith("Moved or deleted") for text in texts(window))

    click(window, "locate1")
    dialog = popup(window, "locateSong")
    assert dialog.property("visible") and dialog.property("path") == str(tmp_path / "b.kroup")
    dialog.reject()
    session.relocateSong(str(tmp_path / "b.kroup"), url(tmp_path / "new" / "b.wav"))
    wait_for(lambda: "not a Kroup project" in popup(window, "libraryProblem").property("text"))
    assert session.library[1]["status"] == "missing"
    session.relocateSong(str(tmp_path / "b.kroup"), url(tmp_path / "new" / "b.kroup"))
    song = session.library[1]
    assert (Path(song["folder"]), song["labels"], song["status"]) == (tmp_path / "new", ["x"], "")
    assert session.libraryProblem == ""

    click(window, "locate2")
    wait_for(lambda: popup(window, "missingFiles").property("opened"))
    session.locate(session.missing[0], url(tmp_path / "new" / "c.wav"))
    wait_for(lambda: names(session) == ["c"] and not session.loading)
    session.save()
    session.listLibrary()
    assert [song["status"] for song in session.library] == ["", "", ""]


def test_library_that_cannot_be_saved(songs, tmp_path):
    client, _, _ = songs
    (tmp_path / "library.json").write_text("{")
    session = Session(client, library_file=tmp_path / "library.json", detect_beats=no_beats)
    assert "damaged" in session.message
    engine = create_window(session)
    window = engine.rootObjects()[0]
    for _ in range(2):
        open_library(window)
        problem = popup(window, "libraryProblem")
        assert problem.isVisible() and problem.property("text").count("damaged") == 1
        assert not any("No song yet" in text for text in texts(window))
        QTest.keyClick(window, Qt.Key.Key_Escape)
        wait_for(lambda: not popup(window, "library").property("visible"))
    assert session.message.count("damaged") == 1
    load(session.openKnown, str(tmp_path / "a.kroup"), session)
    assert names(session) == ["a"] and "kept as library.json.damaged1" in session.message
    session.saveAs(url(tmp_path / "a.kroup"))
    assert session.message == ""
    del engine
