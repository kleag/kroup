"""Build and run the interface."""

import argparse
import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from kroup import __version__, beat_grid, i18n, split_waves, waveform
from kroup.audio.client import EngineClient
from kroup.lrclib import LrcLib
from kroup.session import Session
from kroup.yaas import find_yaas

QML = Path(__file__).parent / "qml" / "Main.qml"


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="kroup", description="Play along with the separate tracks of a song.")
    parser.add_argument("files", nargs="*",
                        help="audio files to open together, a project, or a folder of songs")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--self-test", metavar="REPORT", help=argparse.SUPPRESS)  # see self_test.py
    return parser.parse_args(argv[1:])


def create_window(session):
    """Load the QML window. The returned engine owns it."""
    waveform.register()
    beat_grid.register()
    split_waves.register()
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"session": session})
    engine.load(QUrl.fromLocalFile(str(QML)))
    return engine


def run(argv):
    args = parse_args(argv)
    if sys.platform == "linux":
        # Qt's PyPI packages lack the desktops' own plugins. The portal gives
        # the system file dialog on KDE, GNOME, etc.
        os.environ.setdefault("QT_QPA_PLATFORMTHEME", "xdgdesktopportal")
    signal.signal(signal.SIGINT, lambda *_: QGuiApplication.quit())
    app = QGuiApplication(argv[:1])
    app.setApplicationName("kroup")
    app.setApplicationDisplayName("Kroup")
    app.setApplicationVersion(__version__)
    QQuickStyle.setStyle("Basic")
    data = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    config = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
    if args.self_test:
        from kroup.self_test import self_test
        return self_test(args.self_test, app, create_window, {"data": data, "settings": config})
    i18n.install(app)
    session = Session(EngineClient(), library_file=os.path.join(data, "library.json"),
                      settings_file=os.path.join(config, "settings.ini"),
                      lyrics_source=LrcLib(parent=app), find_yaas=find_yaas)
    try:
        engine = create_window(session)
        if not engine.rootObjects():
            return 1
        if args.files:
            session.openFiles([QUrl.fromLocalFile(os.path.abspath(file))
                               for file in args.files])
        status = app.exec()
        del engine  # before the objects it shows
        return status
    finally:
        session.close()
