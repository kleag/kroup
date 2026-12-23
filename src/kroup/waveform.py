"""The QML item that draws the visible part of a track."""

import math

import numpy as np
from PySide6.QtCore import Property, QRectF, Signal
from PySide6.QtGui import QColor, QImage
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

QUIETEST = 0.001  # -60 dB; do not magnify the noise of an empty track


def draw(peaks, start, span, width, height, color):
    """Draw `span` seconds of a track, the loudest peak filling the height.

    Returns premultiplied ARGB pixels.
    """
    pixels = np.zeros((height, width), np.uint32)
    step = span / width
    # Whole columns, so that peaks keep their shape when scrolling.
    low, high = peaks.columns(round(start / step) * step, step, width)
    middle = (height - 1) / 2
    scale = middle / max(peaks.loudest, QUIETEST)
    top = np.rint(middle - high * scale)
    bottom = np.rint(middle - low * scale)
    rows = np.arange(height)[:, None]
    pixels[:, :len(low)][(rows >= top) & (rows <= bottom)] = color
    return pixels


class Waveform(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._peaks = None
        self._start = 0.0
        self._span = 0.0
        self._color = QColor()

    def paint(self, painter):
        if self._peaks is None or self._span <= 0:
            return
        scale = painter.deviceTransform().m11()  # high-density screens
        width = math.ceil(self.width() * scale)
        height = math.ceil(self.height() * scale)
        if width < 1 or height < 1:
            return
        pixels = draw(self._peaks, self._start, self._span, width, height,
                      self._color.rgba())
        image = QImage(pixels.data, width, height, 4 * width,
                       QImage.Format.Format_ARGB32_Premultiplied)
        painter.drawImage(QRectF(0, 0, width / scale, height / scale), image)

    def _set(self, name, value):
        if value != getattr(self, name):
            setattr(self, name, value)
            self.changed.emit()
            self.update()

    peaks = Property("QVariant", lambda self: self._peaks,
                     lambda self, value: self._set("_peaks", value), notify=changed)
    # The visible part, in seconds
    start = Property(float, lambda self: self._start,
                     lambda self, value: self._set("_start", value), notify=changed)
    span = Property(float, lambda self: self._span,
                    lambda self, value: self._set("_span", value), notify=changed)
    color = Property(QColor, lambda self: self._color,  # opaque
                     lambda self, value: self._set("_color", value), notify=changed)


def register():
    """Make the item available to QML."""
    qmlRegisterType(Waveform, "Kroup", 1, 0, "Waveform")
