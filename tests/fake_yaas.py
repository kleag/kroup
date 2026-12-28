"""Stands for Yaas: what it does depends on the name of the file to split."""

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from PySide6.QtCore import QCoreApplication
from PySide6.QtNetwork import QLocalSocket

file, server = Path(sys.argv[sys.argv.index("--split") + 1]), sys.argv[sys.argv.index("--report-to") + 1]
log = file.with_suffix(".log")
if "exits" in file.name:
    sys.exit(2)
if "old" in file.name:  # it ignores what it does not know, and opens its window
    log.write_text(str(os.getpid()))
    time.sleep(60)

app = QCoreApplication(sys.argv)
socket = QLocalSocket()
socket.connectToServer(server)
assert socket.waitForConnected(5000), socket.errorString()


def send(event, **fields):
    socket.write(json.dumps({"event": event, **fields}).encode() + b"\n")
    while socket.bytesToWrite():
        socket.waitForBytesWritten(1000)


send("hello", version="1.2.0")
if "garbage" in file.name:
    socket.write(b"what?\n")
    socket.waitForBytesWritten(1000)
send("status", message="Converting")
send("source", title=file.stem, peaks=[0.5] * 10, duration=1.0)
send("progress", value=40)
send("preview", stems=["vocals", "bass"], bins=10, bin=0, peaks=[[0.1] * 4, [0.9] * 4])
if "crash" in file.name:
    os._exit(3)
if "fail" in file.name:
    send("finished", state="failed", message="No audio track")
    sys.exit(1)
if "wait" in file.name:
    while socket.state() == QLocalSocket.LocalSocketState.ConnectedState:
        socket.waitForReadyRead(100)
        time.sleep(0.01)
    log.write_text("cancelled")
    sys.exit(1)
send("preview", stems=["vocals", "bass"], bins=10, bin=4, peaks=[[0.1] * 6, [0.9] * 6])
stems = []
for name in ("vocals", "bass"):
    path = file.with_name(f"{file.stem}_({name})_Model.wav")
    sf.write(path, np.zeros((8000, 2)), 8000)
    stems.append({"name": name, "path": str(path)})
send("stems", stems=stems)
send("finished", state="done", message="")
