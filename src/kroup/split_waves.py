"""The QML item that draws a song being split: its tracks, then what remains of the recording."""

import math

import numpy as np
from PySide6.QtCore import Property, QRectF, Signal
from PySide6.QtGui import QColor, QImage
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

QUIETEST = 0.05  # do not magnify the noise of an empty track


def _draw(pixels, peaks, first, last, color):
    """Draw the columns from `first` to `last` of a wave that is as wide as `pixels`.

    The loudest peak fills the height.
    """
    height, width = pixels.shape
    if last <= first or not len(peaks) or height < 1:
        return
    edges = np.arange(width) * len(peaks) // width
    # The highest of the peaks that share a column, and nothing where they are not known
    peaks = np.nan_to_num(peaks, nan=-1.0)
    highest = np.maximum.reduceat(peaks, edges)[first:last] / max(peaks.max(), QUIETEST)
    middle = (height - 1) / 2
    half = np.where(highest < 0, -1, np.maximum(highest * middle, 0.5))
    away = np.abs(np.arange(height) - middle)[:, None]
    pixels[:, first:last][away <= half] = color


def draw(waves, width, height, colors, remaining):
    """Return premultiplied ARGB pixels, with a row of the same height for each track."""
    pixels = np.zeros((height, width), np.uint32)
    names = waves.names
    reached = round(waves.separated * width)
    for row, name in enumerate(names):
        top, bottom = row * height // len(names), (row + 1) * height // len(names)
        _draw(pixels[top + 1:bottom - 1], waves.tracks[name], 0, reached, colors[row % len(colors)])
    _draw(pixels, waves.recording, reached, width, remaining)
    return pixels


class SplitWaves(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._waves = None
        self._colors = []
        self._remaining = QColor()

    def paint(self, painter):
        if self._waves is None or not self._colors:
            return
        scale = painter.deviceTransform().m11()  # high-density screens
        width, height = math.ceil(self.width() * scale), math.ceil(self.height() * scale)
        if width < 1 or height < 1:
            return
        pixels = draw(self._waves, width, height, [QColor(color).rgba() for color in self._colors],
                      self._remaining.rgba())
        image = QImage(pixels.data, width, height, 4 * width, QImage.Format.Format_ARGB32_Premultiplied)
        painter.drawImage(QRectF(0, 0, width / scale, height / scale), image)

    def _set(self, name, value):
        setattr(self, name, value)
        self.changed.emit()
        self.update()

    # The same object is given again when it has more peaks: always draw it.
    waves = Property("QVariant", lambda self: self._waves,
                     lambda self, value: self._set("_waves", value), notify=changed)
    colors = Property("QVariantList", lambda self: self._colors,  # opaque
                      lambda self, value: self._set("_colors", value), notify=changed)
    remaining = Property(QColor, lambda self: self._remaining,  # opaque
                         lambda self, value: self._set("_remaining", value), notify=changed)


def register():
    """Make the item available to QML."""
    qmlRegisterType(SplitWaves, "Kroup", 1, 0, "SplitWaves")
