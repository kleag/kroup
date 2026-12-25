"""Look for lyrics on LRCLIB, a free database: https://lrclib.net/docs."""

import json
import math

from PySide6.QtCore import QObject, QUrl, QUrlQuery
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from kroup import __version__
from kroup.lrc import FoundLyrics, parse_lrc

SEARCH = "https://lrclib.net/api/search"
TIMEOUT_MS = 20000


def read_answer(data):
    """The lyrics that have times in an answer. Raises ValueError."""
    records = json.loads(data)
    if not isinstance(records, list):
        raise ValueError("not a list")
    found = []
    for record in records:
        if not isinstance(record, dict):
            continue
        title, artist, text = (record.get(key) for key in ("trackName", "artistName", "syncedLyrics"))
        duration = record.get("duration")
        if not all(isinstance(value, str) for value in (title, artist, text)):
            continue
        if not isinstance(duration, (int, float)) or not math.isfinite(duration):
            continue
        lines = parse_lrc(text)
        if any(line.text for line in lines):
            found.append(FoundLyrics(title, artist, duration, lines))
    return found


class LrcLib(QObject):
    def __init__(self, address=SEARCH, parent=None):
        super().__init__(parent)
        self._address = address
        self._network = QNetworkAccessManager(self)
        self._network.setTransferTimeout(TIMEOUT_MS)
        self._reply = None

    def search(self, words, done):
        """Call done(found, error) later, unless cancelled. `error` is empty if it worked."""
        self.cancel()
        address, parameters = QUrl(self._address), QUrlQuery()
        parameters.addQueryItem("q", QUrl.toPercentEncoding(" ".join(words)).data().decode())
        address.setQuery(parameters)
        request = QNetworkRequest(address)
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, f"Kroup/{__version__}")
        reply = self._reply = self._network.get(request)
        reply.finished.connect(lambda: self._finished(reply, done))

    def cancel(self):
        reply, self._reply = self._reply, None
        if reply is not None:
            reply.abort()  # which finishes it

    def _finished(self, reply, done):
        reply.deleteLater()
        if reply is not self._reply:
            return
        self._reply = None
        if reply.error() != QNetworkReply.NetworkError.NoError:
            done([], self.tr("LRCLIB cannot be reached ({})").format(reply.errorString()))
            return
        try:
            found = read_answer(reply.readAll().data())
        except (ValueError, RecursionError):
            done([], self.tr("LRCLIB gave an unexpected answer"))
        else:
            done(found, "")
