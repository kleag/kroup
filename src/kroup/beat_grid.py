"""The QML item that draws the beats and bars over the visible part of the song."""

import numpy as np
from PySide6.QtCore import Property, QRectF, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem

CLOSEST = 7  # pixels between lines; hide them rather than cover the waveforms
NUMBER_SPACE = 36  # pixels between bar numbers
BEAT_OPACITY, BAR_OPACITY, NUMBER_OPACITY = 0.12, 0.35, 0.65


def snap_targets(beats, scale):
    """Return the positions an edge can stick to, at `scale` pixels per frame.

    They are the beats, or only the bars when the beats are too close to be drawn.
    """
    beat_space = np.median(np.diff(beats.positions)) * scale
    if beat_space < CLOSEST and len(beats.firsts):
        return beats.positions[beats.firsts]
    return beats.positions


def visible_lines(beats, start, end, width):
    """Return the lines to draw between two frames, `width` pixels apart.

    They are (x, number) pairs, first for the bars then for the other beats. The
    number is 0 when there is no room for it. Bars, or beats, that would be too
    close to each other are left out.
    """
    if end <= start or len(beats) < 2:
        return [], []
    scale = width / (end - start)
    beat_space = np.median(np.diff(beats.positions)) * scale
    bar_space = beat_space * max(beats.bar, 1)

    def inside(positions):
        return range(np.searchsorted(positions, start), np.searchsorted(positions, end, "right"))

    bars, others = [], []
    if bar_space >= CLOSEST:
        every = 1
        while every * bar_space < NUMBER_SPACE:
            every *= 2
        positions = beats.positions[beats.firsts]
        bars = [((positions[bar] - start) * scale, bar + 1 if bar % every == 0 else 0)
                for bar in inside(positions)]
    if beat_space >= CLOSEST:
        firsts = set(beats.firsts.tolist())
        others = [((beats.positions[beat] - start) * scale, 0)
                  for beat in inside(beats.positions) if beat not in firsts]
    return bars, others


class BeatGrid(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._beats = None
        self._rate = 1
        self._start = 0.0
        self._span = 0.0
        self._row = 0.0
        self._color = QColor()

    def paint(self, painter):
        if self._beats is None:
            return
        bars, others = visible_lines(self._beats, self._start * self._rate,
                                     (self._start + self._span) * self._rate, self.width())
        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        for lines, opacity, top in ((others, BEAT_OPACITY, 0.6), (bars, BAR_OPACITY, 0)):
            color = QColor(self._color)
            color.setAlphaF(opacity)
            y = self._row * top
            for x, _ in lines:
                painter.fillRect(QRectF(round(x), y, 1, self.height() - y), color)
        color.setAlphaF(NUMBER_OPACITY)
        painter.setPen(color)
        for x, number in bars:
            if number:
                painter.drawText(QRectF(round(x) + 4, 0, NUMBER_SPACE, self._row),
                                 Qt.AlignmentFlag.AlignVCenter, str(number))

    def _set(self, name, value):
        if value != getattr(self, name):
            setattr(self, name, value)
            self.changed.emit()
            self.update()

    beats = Property("QVariant", lambda self: self._beats,
                     lambda self, value: self._set("_beats", value), notify=changed)
    rate = Property(float, lambda self: self._rate,  # frames per second
                    lambda self, value: self._set("_rate", value), notify=changed)
    # The visible part, in seconds
    start = Property(float, lambda self: self._start,
                     lambda self, value: self._set("_start", value), notify=changed)
    span = Property(float, lambda self: self._span,
                    lambda self, value: self._set("_span", value), notify=changed)
    # The top of the item, where the bars are numbered
    rowHeight = Property(float, lambda self: self._row,
                         lambda self, value: self._set("_row", value), notify=changed)
    color = Property(QColor, lambda self: self._color,
                     lambda self, value: self._set("_color", value), notify=changed)


def register():
    """Make the item available to QML."""
    qmlRegisterType(BeatGrid, "Kroup", 1, 0, "BeatGrid")
