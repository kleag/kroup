"""Make the tracks of a song from its recording, by running Yaas without its window.

Yaas connects to a local server and writes a JSON object per line: what it does, the peaks of
the recording, then those of the tracks while it computes them, and where their files are. See
remote.py in Yaas. Disconnecting tells it to stop, which killing it would not always do: its
packaged versions are made of several processes.
"""

import json
import os
import sys
import uuid
from pathlib import Path

import numpy as np
from PySide6.QtCore import Property, QObject, QProcess, QProcessEnvironment, QTimer, QUrl, Signal, Slot
from PySide6.QtNetwork import QLocalServer

from kroup.yaas import OLDEST, WEBSITE, is_program, program_of

SLOW_START_MS = 10000  # Yaas is slow to start the first time; too old, it never answers
CLOSING_MS = 5000
STOPPING_MS = 15000


class Waves:
    """The peaks known so far, between 0 and 1."""

    def __init__(self, recording):
        self.recording = np.asarray(recording, np.float32).reshape(-1)
        self.tracks = {}  # by name; NaN where they are not known yet

    def add(self, names, bins, first, peaks):
        for name, values in zip(names, peaks, strict=True):
            track = self.tracks.setdefault(name, np.full(bins, np.nan, np.float32))
            track[first:first + len(values)] = values

    @property
    def names(self):
        """In the order the tracks will have once opened, which is that of their files."""
        return sorted(self.tracks)

    @property
    def separated(self):
        """How far the peaks of all the tracks are known, from 0 to 1."""
        def known(track):
            unknown = np.isnan(track)
            return np.argmax(unknown) / len(track) if unknown.any() else 1.0
        return float(min(map(known, self.tracks.values()), default=0.0))


def _environment():
    """The environment for Yaas: without what the application of Kroup sets for itself."""
    environment = QProcessEnvironment.systemEnvironment()
    if getattr(sys, "frozen", False):
        for name in environment.keys():
            if name.startswith("_PYI_") or name in ("QT_PLUGIN_PATH", "QML_IMPORT_PATH", "QML2_IMPORT_PATH"):
                environment.remove(name)
    return environment


class Splitter(QObject):
    changed = Signal()
    wavesChanged = Signal()
    done = Signal()

    def __init__(self, settings, find=lambda: None, parent=None):
        """`find` gives the path of Yaas, or None. The settings may have another one."""
        super().__init__(parent)
        self._settings = settings
        self._find = find
        self._state = ""  # or "running", "done" or "failed"
        self._title = self._status = self._detail = ""
        self._progress = -1
        self._waves = None
        self._paths = []
        self._server = self._socket = self._process = None
        self._received = b""
        self._old = []  # processes that were told to stop
        self._slow = QTimer(self, singleShot=True, interval=SLOW_START_MS)
        self._slow.timeout.connect(self._starting_is_slow)

    @Property(str, constant=True)
    def website(self):
        return WEBSITE

    @Property(str, notify=changed)
    def state(self):
        """"running", "done", "failed", or nothing."""
        return self._state

    @Property(str, notify=changed)
    def title(self):
        """The name of the file being split."""
        return self._title

    @Property(str, notify=changed)
    def status(self):
        """What is being done, or why it failed."""
        return self._status

    @Property(str, notify=changed)
    def detail(self):
        """What Yaas says about it, in English."""
        return self._detail

    @Property(int, notify=changed)
    def progress(self):
        """In percent, -1 if unknown."""
        return self._progress

    @Property("QVariant", notify=wavesChanged)
    def waves(self):
        return self._waves

    @Property("QStringList", notify=wavesChanged)
    def names(self):
        """The instruments, once they start to be separated."""
        return self._waves.names if self._waves else []

    @property
    def paths(self):
        """The files of the tracks, once done."""
        return self._paths

    @Slot(result=bool)
    def available(self):
        """Whether Yaas is found."""
        return self._program() is not None

    @Slot(result=str)
    def location(self):
        """Where Yaas is, empty if it is not found."""
        return str(self._program() or "")

    @Slot(QUrl, result=bool)
    def locate(self, url):
        """Tell where Yaas is."""
        path = url.toLocalFile()
        if not path or not is_program(program_of(path)):
            return False
        self._settings.setYaas(path)
        return True

    @Slot(QUrl)
    def start(self, url):
        """Split a file, unless one is already being split."""
        if self._state == "running":
            return
        self._reset()
        path = url.toLocalFile()
        self._title = Path(path).stem if path else url.toString()
        program = self._program()
        if not path:
            self._fail(self.tr("{}: not a local file").format(url.toString()))
            return
        if program is None:
            self._fail(self.tr("Yaas was not found"))
            return
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._connected)
        if not self._server.listen(f"kroup-{uuid.uuid4().hex[:12]}"):
            self._fail(self.tr("Kroup cannot communicate with Yaas ({})").format(self._server.errorString()))
            return
        self._state = "running"
        self._status = self.tr("Starting Yaas")
        process = self._process = QProcess(self)
        process.setProcessEnvironment(_environment())
        # Never read, it would fill up. What matters comes from the socket.
        process.setStandardOutputFile(QProcess.nullDevice())
        process.setStandardErrorFile(QProcess.nullDevice())
        process.finished.connect(lambda *_: self._exited(process))
        process.errorOccurred.connect(lambda error: self._not_started(process, error))
        self._slow.start()
        self.changed.emit()
        process.start(str(program), ["--split", os.path.abspath(path),
                                     "--report-to", self._server.fullServerName()])

    @Slot()
    def dismiss(self):
        """Stop, or forget the last result. The files that were made are kept."""
        self._reset()
        self.changed.emit()

    def close(self):
        """Stop, and wait for Yaas to have stopped."""
        self._reset()
        for process in list(self._old):
            if not process.waitForFinished(CLOSING_MS):
                process.kill()
                process.waitForFinished(CLOSING_MS)
        self._old = []

    def _program(self):
        chosen = self._settings.yaas
        if chosen and is_program(program_of(chosen)):
            return program_of(chosen)
        return self._find()

    def _reset(self):
        self._disconnect()
        self._state = self._title = self._status = self._detail = ""
        self._progress = -1
        self._paths = []
        self._waves = None
        self.wavesChanged.emit()

    def _disconnect(self):
        """Leave Yaas, which stops by itself if it was not done."""
        self._slow.stop()
        socket, self._socket = self._socket, None
        server, self._server = self._server, None
        process, self._process = self._process, None
        self._received = b""
        if socket is not None:
            socket.disconnectFromServer()
            socket.deleteLater()
        if server is not None:
            server.close()
            server.deleteLater()
        if process is None or process.state() == QProcess.ProcessState.NotRunning:
            return
        self._old.append(process)
        if socket is None:  # it did not connect yet, or is too old to
            process.terminate()
        QTimer.singleShot(STOPPING_MS, process, process.kill)

    def _fail(self, status, detail=""):
        self._disconnect()
        self._state, self._status, self._detail = "failed", status, detail
        self.changed.emit()

    def _too_old(self):
        return self.tr("Kroup needs Yaas {} or later").format(OLDEST)

    def _starting_is_slow(self):
        self._detail = self.tr(
            "This can take a minute. If the window of Yaas opens, it is too old: {}.").format(self._too_old())
        self.changed.emit()

    def _connected(self):
        socket = self._server.nextPendingConnection()
        if self._socket is not None:
            socket.close()
            return
        self._slow.stop()
        self._socket = socket
        socket.readyRead.connect(self._read)
        socket.disconnected.connect(lambda: self._disconnected(socket))
        self._status, self._detail = self.tr("Reading the file"), ""
        self.changed.emit()
        self._read()

    def _read(self):
        if self._socket is None:
            return
        self._received += self._socket.readAll().data()
        *lines, self._received = self._received.split(b"\n")
        for line in lines:
            try:
                self._obey(json.loads(line))
            except (ValueError, KeyError, TypeError, IndexError):
                self._fail(self.tr("Yaas gave an unexpected answer"))
            if self._state != "running":
                return

    def _obey(self, event):
        kind = event["event"]
        if kind == "status":
            self._detail = str(event["message"])
        elif kind == "progress":
            self._progress = max(-1, min(int(event["value"]), 100))
        elif kind == "source":
            self._waves = Waves(event["peaks"])
            self._status = self.tr("Separating the instruments")
            self.wavesChanged.emit()
        elif kind == "preview":
            if self._waves is not None:
                self._waves.add(event["stems"], event["bins"], event["bin"], event["peaks"])
                self.wavesChanged.emit()
            return
        elif kind == "stems":
            self._paths = sorted((Path(stem["path"]) for stem in event["stems"]),
                                 key=lambda path: path.name.casefold())
        elif kind == "finished":
            if event["state"] != "done" or not self._paths:
                self._fail(self.tr("Yaas could not split this file"), str(event["message"]))
                return
            self._disconnect()
            self._state, self._status, self._detail = "done", self.tr("The tracks are ready"), ""
            self._progress = 100
            self.changed.emit()
            self.done.emit()
            return
        self.changed.emit()

    def _disconnected(self, socket):
        if socket is self._socket:
            self._read()
        if socket is self._socket:  # still: it did not say that it was finished
            self._fail(self.tr("Yaas stopped unexpectedly"))

    def _not_started(self, process, error):
        if process is self._process and error == QProcess.ProcessError.FailedToStart:
            self._fail(self.tr("Yaas cannot be started ({})").format(process.errorString()))

    def _exited(self, process):
        if process in self._old:
            self._old.remove(process)
            process.deleteLater()
        elif process is self._process and self._socket is None:
            # It may have connected, which is not always known before its end. This calls _connected().
            server = self._server
            server.waitForNewConnection(0)
            server.close()  # otherwise Qt may accept this connection again, and wait forever
            if process is self._process and self._socket is None:
                self._fail(self.tr("Yaas stopped before answering"), self._too_old())
