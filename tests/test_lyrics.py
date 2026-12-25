"""The lyrics, from the database to the interface. Those of these tests are made up."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtTest import QTest

from gui_tools import FakeClient, click, load, no_beats, values, wait_for
from kroup.lrc import FoundLyrics, choose, parse_lrc, query
from kroup.lrclib import LrcLib, read_answer
from kroup.project import LyricSheet, Project, ProjectError, TrackEntry, read, write
from kroup.session import Session

RATE = 8000
LRC = "[00:02.00]Paper boats\n[00:05.50]On a tin river\n[00:08.00]\n[00:12.00]Going home"


# The LRC format

def lines_of(text):
    return [(line.time, line.text) for line in parse_lrc(text)]


def test_lrc():
    assert lines_of(LRC) == [(2, "Paper boats"), (5.5, "On a tin river"), (8, ""), (12, "Going home")]
    assert lines_of("[ar:Someone]\nno time\n[01:02]a\r\n[1:03.5] b \n[00:04:25]c\n[100:00.123]d") == \
        [(4.25, "c"), (62, "a"), (63.5, "b"), (6000.123, "d")]
    assert lines_of("[00:10.00][00:01.00]la <00:01.50>la\n[00:01.00]echo") == \
        [(1, "la la"), (1, "echo"), (10, "la la")]
    assert lines_of("[offset:+500]\n[00:01.00]early") == [(0.5, "early")]
    assert lines_of("[offset: -500]\n[00:01.00]late") == [(1.5, "late")]


# Which lyrics are those of the song

def found(title, artist, duration, text=LRC):
    return FoundLyrics(title, artist, duration, parse_lrc(text))


@pytest.mark.parametrize("title, words", [
    ("Tin_River", "Tin River"),
    ("03 - Tin River (Live 2007) [Official Video]", "Tin River"),
    ("99 Rivers", "99 Rivers"),
    ("Été N' Co - I'm Tin", "Été Co I'm Tin"),
    ("The And", "The And"),
    ("(Untitled)", "(Untitled)"),
    ("がらくた_-_Й", "がらくた Й"),
    ("E\u0301te\u0301", "Été"),
])
def test_what_to_look_for(title, words):
    assert query(title) == words.split()


def test_the_right_recording():
    songs = [found("Tin River", "The Boats", 250), found("Tin River", "The Boats", 201.5),
             found("Tin River (Remastered)", "Boats", 200.4), found("Tin River Blues", "The Boats", 200),
             found("Tin River", "Others", 200)]
    for title in "The Boats - Tin River", "Tin_River_-_Boats", "Tin River (Live) - The Boats":
        assert choose(songs, title, [200]) == 2, title
        assert choose(songs, title, [300, 200]) == 2, title
        assert choose(songs, title, [220]) is None, title
    assert choose(songs, "Tin River", [200]) is None, "of which artist?"
    assert choose(songs[:3], "Tin River", [200]) == 2
    assert choose(songs, "Tin", [200]) is None
    uploaded = [found("The Boats - Tin River", "someone42", 200), found("Tin River", "The Boats", 201)]
    assert choose(uploaded, "The Boats - Tin River", [200]) == 0, "the artist is known"
    assert choose([found("Tin River", "Été N' Co", 200)], "ete & co - Tin River", [200]) == 0
    assert choose([], "Tin River", [200]) is None


# LRCLIB

RECORD = {"trackName": "Tin River", "artistName": "The Boats", "duration": 20.0, "syncedLyrics": LRC}


def test_answers():
    bad = [RECORD | change for change in (
        {"syncedLyrics": None}, {"syncedLyrics": "no time"}, {"syncedLyrics": "[00:01.00]"},
        {"duration": None}, {"duration": float("nan")}, {"artistName": 3})]
    assert read_answer(json.dumps([*bad, "x", RECORD])) == [found("Tin River", "The Boats", 20)]
    for answer in b"<html>", b"{}", b"\xff":
        with pytest.raises(ValueError):
            read_answer(answer)


@pytest.fixture
def server():
    """Gives the answers of `replies`, and keeps the requests."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            server.requests.append((self.path, self.headers["User-Agent"]))
            status, body = server.replies.pop(0)
            if status == "wait":
                server.released.wait(10)
                status = 200
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.requests, server.replies, server.released = [], [], threading.Event()
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield server
    server.released.set()
    server.shutdown()
    thread.join()
    server.server_close()


def test_searching(app, server):
    source, answers = LrcLib(f"http://127.0.0.1:{server.server_port}/api"), []
    for reply, error in [((200, json.dumps([RECORD]).encode()), ""), ((503, b""), "cannot be reached"),
                         ((200, b"oops"), "unexpected")]:
        server.replies.append(reply)
        source.search(["été", "a&b+c"], lambda *answer: answers.append(answer))
        wait_for(lambda: answers)
        lyrics, problem = answers.pop()
        assert error in problem and bool(problem) == bool(error) and bool(lyrics) != bool(error)
    path, agent = server.requests[0]
    assert path == "/api?q=%C3%A9t%C3%A9%20a%26b%2Bc"
    assert agent.startswith("Kroup/") and "@" not in agent


def test_a_cancelled_search_says_nothing(app, server):
    source, answers = LrcLib(f"http://127.0.0.1:{server.server_port}/api"), []
    server.replies += [("wait", b"[]"), (200, b"[]")]
    source.search(["old"], lambda *_: answers.append("old"))
    wait_for(lambda: server.requests)
    source.search(["new"], lambda *_: answers.append("new"))
    wait_for(lambda: answers)
    server.released.set()
    QTest.qWait(50)
    assert answers == ["new"]


# Projects

def test_projects_keep_them(tmp_path):
    track = (TrackEntry(tmp_path / "a.wav"),)
    for sheet in None, LyricSheet(), LyricSheet("Tin ♪", "Boats", parse_lrc(LRC)):
        write(tmp_path / "a.kroup", Project(track, lyrics=sheet))
        assert read(tmp_path / "a.kroup").lyrics == sheet
        assert json.loads((tmp_path / "a.kroup").read_text())["version"] == 1


@pytest.mark.parametrize("lyrics, reason", [
    (None, "structure"), ({}, "lines"), ({"lines": [{"time": 1}]}, "text"),
    ({"lines": [{"time": "1", "text": ""}]}, "time"), ({"lines": [{"time": 1, "text": ""}]}, "empty"),
    ({"lines": [{"time": 2, "text": "a"}, {"time": 1, "text": "b"}]}, "wrong lyrics"),
    ({"lines": [], "title": 3}, "title")])
def test_damaged_projects(tmp_path, lyrics, reason):
    path = tmp_path / "a.kroup"
    path.write_text(json.dumps({"version": 1, "tracks": [{"path": "a.wav"}], "lyrics": lyrics}))
    with pytest.raises(ProjectError, match=reason):
        read(path)


# The open song

class FakeSource:
    def __init__(self):
        self.asked, self.done = [], None

    def search(self, words, done):
        self.asked.append(" ".join(words))
        self.done = done

    def cancel(self):
        self.done = None

    def answer(self, *lyrics, error=""):
        done, self.done = self.done, None
        done(list(lyrics), error)


@pytest.fixture
def source(gui):
    _, session, _ = gui
    session.lyrics._source = FakeSource()
    return session.lyrics._source


@pytest.fixture
def song(gui, source, make_file):
    """20 s, with lyrics that were found."""
    client, session, window = gui
    load(session.openFiles, [make_file("Boats - Tin River_vocals.wav", 20)], session)
    source.answer(found("Tin River", "Boats", 21))
    return client, session, window


def shown(session):
    return [(line["start"], line["end"], line["text"]) for line in session.lyrics.lines]


WHOLE = [(2, 5.5, "Paper boats"), (5.5, 8, "On a tin river"), (12, 20, "Going home")]


def test_found_when_opening(song, source):
    client, session, window = song
    assert source.asked == ["Boats Tin River"]
    assert shown(session) == WHOLE
    assert not session.modified, "they can be found again"
    texts = [window.findChild(QObject, name) for name in ("sungLine", "nextLine")]
    for position, expected in [(0, ("", "Paper boats")), (2, ("Paper boats", "On a tin river")),
                               (6, ("On a tin river", "Going home")), (9, ("", "Going home")),
                               (13, ("Going home", ""))]:
        client.position = position * RATE
        wait_for(lambda: session.transport.position == position)
        assert tuple(text.property("text") for text in texts) == expected, position


def test_a_line_does_not_stay_for_ever(gui, source, make_file):
    _, session, _ = gui
    load(session.openFiles, [make_file("Tin River_vocals.wav", 60)], session)
    source.answer(found("Tin River", "Boats", 60))
    assert shown(session)[-1] == (12, 22, "Going home")


@pytest.mark.parametrize("answer, hint", [
    ([], "No lyrics"), ([found("Tin River", "Boats", 90)], "press Y to choose")])
def test_not_found(gui, source, make_file, answer, hint):
    _, session, window = gui
    load(session.openFiles, [make_file("Tin River_vocals.wav")], session)
    text = window.findChild(QObject, "lyricsHint")
    assert "Looking" in text.property("text")
    source.answer(*answer)
    assert hint in text.property("text")
    assert not session.lyrics.known and not session.message and not session.modified


def test_without_network(gui, source, make_file):
    _, session, window = gui
    load(session.openFiles, [make_file("Tin River_vocals.wav")], session)
    source.answer(error="no network")
    assert window.findChild(QObject, "lyricsHint").property("text") == "no network"
    assert not session.message, "this is not worth a warning"


def test_not_looked_for(gui, source, make_file):
    _, session, _ = gui
    load(session.openFiles, [make_file("a.wav"), make_file("b.wav")], session)
    assert not source.asked, "no title"
    load(session.addFiles, [make_file("Tin River_bass.wav")], session)
    assert not source.asked
    session.settings.setDownloadLyrics(False)
    load(session.openFiles, [make_file("Tin River_vocals.wav")], session)
    assert not source.asked
    session.lyrics.search("tin river")
    assert source.asked, "the user can still ask"


def test_another_song_forgets_them(song, source, make_file):
    _, session, _ = song
    session.lyrics.search("other")
    load(session.openFiles, [make_file("Glass Hill_vocals.wav")], session)
    assert not session.lyrics.known and not session.lyrics.results
    assert source.asked[-1] == "Glass Hill"


def test_added_tracks_keep_them(song, source, make_file):
    _, session, _ = song
    session.lyrics.shift(1)
    load(session.addFiles, [make_file("Boats - Tin River_bass.wav", 25)], session)
    assert shown(session)[-1] == (13, 23, "Going home"), "the song is longer"
    assert len(source.asked) == 1


def test_they_follow_the_cuts(song):
    client, session, _ = song
    client.position = 3 * RATE
    session.startHere()
    assert shown(session) == [(0, 2.5, "Paper boats"), (2.5, 5, "On a tin river"), (9, 17, "Going home")]
    session.transport.select(2, 6)
    session.cutSelection()
    assert shown(session) == [(0, 2, "Paper boats"), (5, 13, "Going home")]
    session.restoreCuts()
    assert shown(session) == WHOLE, "nothing was lost"


def test_the_silence_before_the_song_was_cut(song, source):
    client, session, _ = song
    client.position = 5 * RATE
    session.startHere()
    session.lyrics.search("tin river")
    source.answer(found("Tin River", "Boats", 15), found("Tin River", "Boats", 20))
    session.lyrics.choose(0)
    assert shown(session)[0] == (2, 5.5, "Paper boats"), "from the start of the music"
    session.lyrics.choose(1)
    assert shown(session)[0] == (0, 0.5, "Paper boats"), "from the start of the files"


def test_moving_them(song):
    client, session, window = song
    click(window, "lyricsButton")
    panel = window.findChild(QObject, "lyricPanel")
    wait_for(lambda: panel.property("opened"))
    assert window.findChild(QObject, "lyricsName").property("text") == "Boats – Tin River"
    click(window, "shift1")
    click(window, "shift-0.1")
    assert shown(session)[0] == (2.9, 6.4, "Paper boats")
    assert session.modified
    client.position = 4 * RATE
    wait_for(lambda: session.transport.position == 4)
    click(window, "firstLineButton")
    assert shown(session)[:2] == [(4, 7.5, "Paper boats"), (7.5, 10, "On a tin river")]
    session.lyrics.shift(-5)
    assert shown(session)[0] == (0, 2.5, "Paper boats")
    session.lyrics.shift(5)
    assert shown(session)[0] == (4, 7.5, "Paper boats"), "nothing was lost"
    QTest.keyClick(window, Qt.Key.Key_Space)
    assert client.playing, "the panel does not take the keyboard"
    click(window, "removeLyricsButton")
    wait_for(lambda: not panel.property("visible"))
    assert session.lyrics.removed and not session.lyrics.lines
    assert not window.findChild(QObject, "lyricBar").property("visible")


def test_choosing_them(song, source):
    _, session, window = song
    session.lyrics.remove()
    QTest.keyClick(window, Qt.Key.Key_Y)
    popup = window.findChild(QObject, "lyricSearch")
    wait_for(lambda: popup.property("opened"))
    field = window.findChild(QObject, "lyricField")
    assert field.property("text") == "Boats - Tin River"
    field.setProperty("text", "Glass Hill")
    QTest.keyClick(window, Qt.Key.Key_Return)
    assert source.asked[-1] == "Glass Hill"
    source.answer(found("Glass Hill", "A", 30), found("Glass Hill", "B", 20, "[00:03.00]Shards"))
    QTest.qWait(50)
    assert not session.lyrics.known, "the user chooses"
    click(window, "result1")
    assert shown(session) == [(3, 13, "Shards")] and session.modified
    wait_for(lambda: not popup.property("visible"))


def test_clicking_a_line_goes_there(song):
    client, _, window = song
    QTest.qWait(50)
    click(window, "lyric1")
    assert client.position == 5.5 * RATE
    assert values(window, 'item => item.objectName === "lyric3"') == []


def test_in_a_project(song, source, tmp_path, make_file):
    _, session, _ = song
    path = tmp_path / "a.kroup"
    url = QUrl.fromLocalFile(str(path))
    assert session.saveAs(url)
    assert len(read(path).lyrics.lines) == 4 and not session.modified
    session.lyrics.shift(1)
    assert session.modified and session.save() and not session.modified
    load(session.openFiles, [url], session)
    assert shown(session)[0] == (3, 6.5, "Paper boats")
    assert len(source.asked) == 1 and not session.modified
    session.lyrics.remove()
    assert session.save()
    load(session.openFiles, [url], session)
    assert len(source.asked) == 1 and session.lyrics.removed and not session.modified


def test_a_project_from_before(gui, source, tmp_path, make_file):
    _, session, _ = gui
    make_file("Tin River_vocals.wav", 20)
    path = tmp_path / "a.kroup"
    write(path, Project((TrackEntry(tmp_path / "Tin River_vocals.wav"),)))
    load(session.openFiles, [QUrl.fromLocalFile(str(path))], session)
    source.answer(found("Tin River", "Boats", 20))
    assert shown(session) == WHOLE and not session.modified
    session.parts.add("x", "#4f8a8b", "", 0, 1)
    assert session.modified and session.save()
    assert read(path).lyrics.artist == "Boats"


def test_the_setting(gui, tmp_path):
    _, session, window = gui
    window.findChild(QObject, "settingsView").setProperty("visible", True)
    QTest.qWait(300)
    click(window, "noDownload")
    assert not session.settings.downloadLyrics
    click(window, "downloadLyrics")
    assert session.settings.downloadLyrics
    file = tmp_path / "settings.ini"
    for expected in (True, False):
        other = Session(FakeClient(), detect_beats=no_beats, settings_file=file)
        assert other.settings.downloadLyrics is expected
        other.settings.setDownloadLyrics(False)
        other.close()
