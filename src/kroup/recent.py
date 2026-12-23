"""The projects opened last, remembered between runs."""

import json
import os
from pathlib import Path

LONGEST = 8


class RecentProjects:
    """Paths, the latest first. Without a file to keep them, they are forgotten."""

    def __init__(self, file=None):
        self._file = Path(file) if file else None
        self.paths = []
        self._read()

    def add(self, path):
        self._read()  # another window may have changed it
        path = os.path.abspath(path)
        self.paths = [path, *(other for other in self.paths if other != path)][:LONGEST]
        self._write()

    def remove(self, path):
        self._read()
        self.paths = [other for other in self.paths if other != os.path.abspath(path)]
        self._write()

    def _read(self):
        if self._file is None:
            return
        try:
            paths = json.loads(self._file.read_bytes())
        except (OSError, ValueError):
            return
        if isinstance(paths, list):
            self.paths = [path for path in paths if isinstance(path, str)][:LONGEST]

    def _write(self):
        if self._file is None:
            return
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            self._file.write_text(json.dumps(self.paths, indent=2), encoding="utf-8")
        except OSError:
            pass  # a convenience, not worth a message
