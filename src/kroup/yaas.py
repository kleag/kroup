"""Find Yaas, which separates the instruments of a song: https://github.com/kleag/yaas.

It is optional: with the libraries it needs, it is many times larger than Kroup, which must work
without it. Nothing here imports it.
"""

import os
import shutil
import sys
from pathlib import Path

WEBSITE = "https://kleag.github.io/yaas/installation/"
OLDEST = "1.2"  # the first version that Kroup can ask to split a file


def program_of(path):
    """The program to run for what the user chose: on macOS, an application is a folder."""
    path = Path(path)
    return path / "Contents/MacOS/yaas" if path.suffix == ".app" else path


def is_program(path):
    return path.is_file() and os.access(path, os.X_OK)


def usual_places(platform=sys.platform, environment=os.environ, home=None):
    """Where the installers of Yaas, uv and pip put it."""
    home = home or Path.home()
    name = "yaas.exe" if platform == "win32" else "yaas"
    places = [Path(sys.executable).with_name(name), home / ".local/bin" / name]
    if platform == "win32":
        folders = [environment.get(key) for key in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432")]
        if environment.get("LOCALAPPDATA"):
            folders.append(os.path.join(environment["LOCALAPPDATA"], "Programs"))
        places += [Path(folder, "YAAS", name) for folder in folders if folder]
    elif platform == "darwin":
        places += [program_of(folder / "yaas.app")
                   for folder in (Path("/Applications"), home / "Applications")]
    return places


def find_yaas():
    """The path of Yaas, or None."""
    found = shutil.which("yaas")
    return Path(found) if found else next(filter(is_program, usual_places()), None)
