import pytest
from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import click, find_place, load, names, values, wait_for
from kroup.project import read
from test_rhythm import every_half_second

RATE = 8000


def url(path):
    return QUrl.fromLocalFile(str(path))


def buttons(window):
    """How many tracks can be removed."""
    return len(values(window, 'item => /^remove[0-9]+$/.test(item.objectName) && item.visible'))


@pytest.fixture
def song(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file(f"Tin River_{name}.wav", 10) for name in ("bass", "drums", "piano")],
         session)
    return client, session, window


def test_the_rest_goes_on(song):
    client, session, window = song
    session.tracks.setGain(0, 0.5)
    session.tracks.toggleMuted(2)
    session.transport.select(2, 6)
    session.transport.toggleLooping()
    view = window.findChild(QObject, "timeView")
    view.setProperty("zoomedSpan", 5)
    view.setProperty("fitted", False)
    client.position, client.playing = 3 * RATE, True
    kept = [client.tracks[0], client.tracks[2]]
    click(window, "remove1")
    assert names(session) == ["bass", "piano"]
    assert client.tracks == kept and client.gains == [0.5, 0]
    assert client.playing and client.position == 3 * RATE and client.loop == (2 * RATE, 6 * RATE)
    assert not view.property("fitted") and view.property("span") == 5
    assert not session.modified, "nothing to lose without a project, as when adding"


def test_removing_a_solo_lets_the_others_be_heard(song):
    client, session, window = song
    click(window, "solo1")
    assert client.gains == [0, 1, 0]
    click(window, "remove1")
    assert client.gains == [1, 1]
    assert find_place(window, "waveform1").property("opacity") == 1


def test_a_track_stays_selected(song):
    client, session, window = song
    lanes = window.findChild(QObject, "lanes")
    lanes.setProperty("currentIndex", 2)
    click(window, "remove2")
    wait_for(lambda: lanes.property("currentIndex") == 1)  # the view follows at its next update
    QTest.keyClick(window, Qt.Key.Key_M)
    assert client.gains == [1, 0]
    click(window, "remove0")
    wait_for(lambda: lanes.property("currentIndex") == 0)
    QTest.keyClick(window, Qt.Key.Key_M)
    assert client.gains == [1]


def test_the_last_track_stays(song):
    client, session, window = song
    assert buttons(window) == 3
    click(window, "remove0")
    click(window, "remove0")
    assert names(session) == ["piano"] and buttons(window) == 0
    for row in (0, 1, -1):
        session.removeTrack(row)
    assert names(session) == ["piano"]


def test_not_while_loading(song, make_file):
    client, session, window = song
    session.addFiles([make_file("x.wav")])
    assert buttons(window) == 0
    session.removeTrack(0)
    wait_for(lambda: not session.loading)
    assert names(session) == ["bass", "drums", "piano", "x"]


def test_a_shorter_song(gui, make_file):
    client, session, window = gui
    session.rhythm._detect = every_half_second
    load(session.openFiles, [make_file("a.wav", 20), make_file("b.wav", 60)], session)
    wait_for(lambda: not session.rhythm.busy)
    session.rhythm.double()
    session.parts.add("end", "#123456", "", 40, 50)
    session.transport.select(15, 30)
    session.transport.toggleLooping()
    click(window, "remove1")
    assert session.transport.duration == 20
    assert client.loop == (15 * RATE, 20 * RATE)
    assert session.rhythm.corrected and session.parts.rowCount() == 1, "they may be of use again"
    wait_for(lambda: session.suggestions._thread is None)
    assert not session.message

    load(session.addFiles, [make_file("b.wav", 60)], session)
    session.transport.select(30, 40)
    click(window, "remove1")
    assert not session.transport.hasSelection and client.loop == (0, 20 * RATE)


def test_the_beats_are_found_again(gui, make_file):
    client, session, window = gui
    session.rhythm._detect = every_half_second
    load(session.openFiles, [make_file("a.wav", 20), make_file("b.wav", 60)], session)
    wait_for(lambda: not session.rhythm.busy)
    session.removeTrack(1)
    wait_for(lambda: not session.rhythm.busy)
    assert session.rhythm.beats.positions[-1] <= 20 * RATE


def test_something_must_remain_of_a_cut_song(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("a.wav", 5), make_file("b.wav", 20)], session)
    client.position = 6 * RATE
    session.startHere()
    click(window, "remove1")
    assert names(session) == ["a", "b"] and "Not enough" in session.message
    session.restoreCuts()
    click(window, "remove1")
    assert names(session) == ["a"] and session.transport.duration == 5


def test_a_first_track_of_another_song(gui, make_file):
    client, session, window = gui
    load(session.openFiles, [make_file("Boats_bass.wav")], session)
    load(session.addFiles, [make_file("Tin River_vocals.wav"), make_file("Tin River_bass.wav")], session)
    assert session.title == "Boats" and names(session) == ["bass", "Tin River_vocals", "Tin River_bass"]
    click(window, "remove0")
    assert session.title == "Tin River" and names(session) == ["vocals", "bass"]
    assert session.suggestedProject.fileName() == "Tin River.kroup"


def test_the_project_forgets_it(song, make_file, tmp_path):
    client, session, window = song
    session.saveAs(url(tmp_path / "p.kroup"))
    load(session.addFiles, [make_file("x.wav")], session)
    assert session.modified
    click(window, "remove3")
    assert not session.modified, "as it was saved"
    click(window, "remove1")
    assert session.modified and session.save()
    assert [track.path.name for track in read(tmp_path / "p.kroup").tracks] == [
        "Tin River_bass.wav", "Tin River_piano.wav"]
    assert (tmp_path / "Tin River_drums.wav").is_file()


@pytest.mark.parametrize("row, left", [(0, "acde"), (1, "abce")])
def test_missing_files_keep_their_places(gui, make_file, tmp_path, row, left):
    client, session, window = gui
    load(session.openFiles, [make_file(f"{name}.wav") for name in "abcde"], session)
    session.saveAs(url(tmp_path / "p.kroup"))
    for name in "ace":
        (tmp_path / f"{name}.wav").unlink()
    session.openFiles([url(tmp_path / "p.kroup")])
    wait_for(lambda: session.canSkipMissing)
    session.skipMissing()
    wait_for(lambda: not session.loading)
    QTest.qWait(50)
    assert names(session) == ["b", "d"]
    session.removeTrack(row)
    session.save()
    assert "".join(track.path.stem for track in read(tmp_path / "p.kroup").tracks) == left
