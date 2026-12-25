import subprocess
import sys


def test_self_test(tmp_path):
    """The real thing: windows, audio process and beats; works without an audio device."""
    report = tmp_path / "report.txt"
    done = subprocess.run([sys.executable, "-m", "kroup", "--self-test", report], timeout=200)
    text = report.read_text(encoding="utf-8")
    assert done.returncode == 0 and text.endswith("OK\n"), text
