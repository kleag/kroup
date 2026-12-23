import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from gui_tools import FakeClient, no_beats  # noqa: E402
from kroup.app import create_window  # noqa: E402
from kroup.session import Session  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def gui(app):
    """The session and its window; fails on any QML warning."""
    warnings = []
    previous = qInstallMessageHandler(lambda kind, context, text: warnings.append(text))
    client = FakeClient()
    session = Session(client, detect_beats=no_beats)
    engine = create_window(session)
    assert engine.rootObjects(), warnings
    yield client, session, engine.rootObjects()[0]
    del engine
    session.close()
    app.processEvents()
    qInstallMessageHandler(previous)
    assert not [text for text in warnings if ".qml" in text], warnings


@pytest.fixture
def make_file(tmp_path):
    def make(name, seconds=1, rate=8000):
        path = tmp_path / name
        sf.write(path, np.zeros((seconds * rate, 2)), rate)
        return QUrl.fromLocalFile(str(path))
    return make
