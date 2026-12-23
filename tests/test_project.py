import json
from pathlib import Path

import pytest

from kroup.project import CorrectedBeats, Part, Project, ProjectError, TrackEntry, read, write
from kroup.recent import LONGEST, RecentProjects


def test_round_trip_in_a_moved_folder(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    (old / "é stems").mkdir(parents=True)
    parts = (Part("Solo ♪", "#7d86b2", "two\nlines", 1.25, 3.1),)
    write(old / "a.kroup", Project((TrackEntry(old / "é stems" / "b.wav", True, False, 0.0),
                                    TrackEntry(tmp_path / "c.wav", False, True, 1.7)), parts, 0.5))
    text = (old / "a.kroup").read_text(encoding="utf-8")
    assert '"é stems/b.wav"' in text and '"../c.wav"' in text and "♪" in text
    assert json.loads(text)["version"] == 1
    assert [file.name for file in old.iterdir() if file.is_file()] == ["a.kroup"]
    old.rename(new)
    project = read(new / "a.kroup")
    assert project == Project((TrackEntry(new / "é stems" / "b.wav", True, False, 0.0),
                               TrackEntry(tmp_path / "c.wav", False, True, 1.7)), parts, 0.5)


def test_corrected_beats(tmp_path):
    project = Project((TrackEntry(tmp_path / "a.wav"),),
                      beats=CorrectedBeats((0.5, 1.012345, 1.5), (0, 2)))
    write(tmp_path / "a.kroup", project)
    assert read(tmp_path / "a.kroup") == project


def test_minimal_project(tmp_path):
    (tmp_path / "a.kroup").write_text('{"version": 1, "tracks": [{"path": "a.wav"}]}')
    assert read(tmp_path / "a.kroup") == Project((TrackEntry(tmp_path / "a.wav"),))


PART = {"name": "a", "color": "#123456", "start": 0, "end": 1}


@pytest.mark.parametrize("content, reason", [
    (b"\xff\x00", "not a Kroup project"),
    ("[" * 200000, "not a Kroup project"),
    ("[]", "damaged"),
    ("{}", "version"),
    ({"version": 2}, "newer version"),
    ({"version": True}, "version"),
    ({"tracks": []}, "no track"),
    ({"tracks": ["a.wav"]}, "structure"),
    ({"tracks": [{"path": 3}]}, "path"),
    ({"tracks": [{"path": "a", "muted": 1}]}, "muted"),
    ({"tracks": [{"path": "a", "gain": float("nan")}]}, "gain"),
    ({"speed": 10 ** 400}, "speed"),
    ({"speed": "1"}, "speed"),
    ({"parts": [PART | {"end": 0}]}, "times"),
    ({"parts": [PART | {"start": -1}]}, "times"),
    ({"parts": [PART | {"color": "red"}]}, "color"),
    ({"parts": [PART | {"name": None}]}, "name"),
    ({"beats": None}, "structure"),
    ({"beats": {"times": [1]}}, "firsts"),
    ({"beats": {"times": ["1"], "firsts": []}}, "beat"),
    ({"beats": {"times": [2, 1], "firsts": []}}, "wrong beats"),
    ({"beats": {"times": [-1, 1], "firsts": []}}, "wrong beats"),
    ({"beats": {"times": [1, 2], "firsts": [0, 2]}}, "wrong beats"),
])
def test_bad_projects(tmp_path, content, reason):
    if isinstance(content, dict):
        content = json.dumps({"version": 1, "tracks": [{"path": "a.wav"}]} | content)
    if isinstance(content, str):
        content = content.encode()
    (tmp_path / "a.kroup").write_bytes(content)
    with pytest.raises(ProjectError, match=reason):
        read(tmp_path / "a.kroup")


def test_failed_write_keeps_the_file(tmp_path, monkeypatch):
    path = tmp_path / "a.kroup"
    project = Project((TrackEntry(tmp_path / "a.wav"),))
    write(path, project)

    def fail(*_):
        raise OSError(28, "No space left")
    monkeypatch.setattr("os.replace", fail)
    with pytest.raises(ProjectError, match="No space left"):
        write(path, Project((TrackEntry(tmp_path / "b.wav"),)))
    assert read(path) == project and list(tmp_path.iterdir()) == [path]
    with pytest.raises(ProjectError, match="not valid text"):
        write(path, Project((TrackEntry(Path("/\udcff.wav")),)))


def test_recent_projects(tmp_path):
    file = tmp_path / "data" / "recent.json"
    recent = RecentProjects(file)
    for number in range(LONGEST + 2):
        recent.add(f"/{number}.kroup")
    recent.add("/5.kroup")
    other = RecentProjects(file)
    assert len(other.paths) == LONGEST
    assert [Path(path).stem for path in other.paths[:2]] == ["5", str(LONGEST + 1)]
    other.remove("/5.kroup")
    recent.add("/x.kroup")
    assert Path(recent.paths[1]).stem == str(LONGEST + 1), "sees the other window's change"
    file.write_text("{")
    assert RecentProjects(file).paths == []
