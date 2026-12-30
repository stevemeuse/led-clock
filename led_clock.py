#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 stevemeuse
"""A red seven-segment LED clock on a black background. Shows local system time."""
import signal
import sys
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSettings, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPolygonF
from PyQt6.QtWidgets import QApplication, QMenu, QWidget

BACKGROUND = QColor("#000000")
LIT = QColor("#ff1a0d")
UNLIT = QColor("#1c0200")  # faint "off" segments, like a real display

# All geometry is in abstract units and scaled to fit the window.
DIGIT_W, DIGIT_H, THICK = 10.0, 18.0, 2.0
DIGIT_GAP, COLON_W, MARGIN = 2.4, 3.0, 3.0
PM_GAP, PM_DOT, PM_SPACE = 2.0, 1.4, 2.5  # PM dot: gap before it, size, extra room
SLANT = 0.08
SEGMENT_GAP = 0.15

SEGMENTS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
    " ": "",
}

STEP = 1.15
MIN_WIDTH = 120
EDGE = 8  # pixels at the border that resize the window when it has no title bar


def _bar(x1, y1, x2, y2):
    """A horizontal or vertical segment with pointed ends."""
    h, g = THICK / 2, SEGMENT_GAP
    if y1 == y2:
        pts = [(x1 + g, y1), (x1 + g + h, y1 - h), (x2 - g - h, y1 - h),
               (x2 - g, y1), (x2 - g - h, y1 + h), (x1 + g + h, y1 + h)]
    else:
        pts = [(x1, y1 + g), (x1 + h, y1 + g + h), (x1 + h, y2 - g - h),
               (x1, y2 - g), (x1 - h, y2 - g - h), (x1 - h, y1 + g + h)]
    return QPolygonF([QPointF(x, y) for x, y in pts])


_L, _R = THICK / 2, DIGIT_W - THICK / 2
_T, _M, _B = THICK / 2, DIGIT_H / 2, DIGIT_H - THICK / 2
SHAPES = {
    "a": _bar(_L, _T, _R, _T), "g": _bar(_L, _M, _R, _M), "d": _bar(_L, _B, _R, _B),
    "f": _bar(_L, _T, _L, _M), "b": _bar(_R, _T, _R, _M),
    "e": _bar(_L, _M, _L, _B), "c": _bar(_R, _M, _R, _B),
}


class LedClock(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LED Clock")
        self.settings = QSettings("led-clock", "led-clock")
        self.show_seconds = self.settings.value("seconds", True, type=bool)
        self.use_24h = self.settings.value("24h", True, type=bool)
        self.title_bar = self.settings.value("title_bar", True, type=bool)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, not self.title_bar)
        self.setMinimumSize(MIN_WIDTH, 40)
        self.setMouseTracking(True)  # for the resize cursor near the edges
        self.press_pos = None

        self.menu = QMenu(self)
        self._action("Larger", self.larger, ["+", "=", "Up"])
        self._action("Smaller", self.smaller, ["-", "Down"])
        self._action("Fullscreen", self.toggle_fullscreen, ["F", "F11"])
        self.menu.addSeparator()
        self._action("Show seconds", self.set_seconds, ["S"], self.show_seconds)
        self._action("24-hour time", self.set_24h, ["T"], self.use_24h)
        self._action("Title bar", self.set_title_bar, ["B"], self.title_bar)
        self.menu.addSeparator()
        self._action("Quit", self.close, ["Q", "Ctrl+Q"])

        self.resize(self.settings.value("size", self.size_for_width(640), type=QSize))

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.tick()

    def _action(self, text, slot, keys, checked=None):
        action = QAction(text, self)
        action.setShortcuts([QKeySequence(k) for k in keys])
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
            action.toggled.connect(slot)
        else:
            action.triggered.connect(lambda _=False: slot())
        self.addAction(action)
        self.menu.addAction(action)

    # --- time ---
    def tick(self):
        self.update()
        # Re-align to the next second each time so the display never drifts.
        self.timer.start(1001 - datetime.now().microsecond // 1000)

    def time_text(self, now):
        hour = now.hour if self.use_24h else (now.hour % 12 or 12)
        text = f"{hour:02d}" if self.use_24h else f"{hour:2d}"
        text += f":{now.minute:02d}"
        return text + (f":{now.second:02d}" if self.show_seconds else "")

    # --- sizing ---
    def content_size(self):
        pairs = 3 if self.show_seconds else 2
        # digits, gaps between every neighbouring glyph, and colons
        glyphs = pairs * 2 + pairs - 1
        width = pairs * 2 * DIGIT_W + (pairs - 1) * COLON_W + (glyphs - 1) * DIGIT_GAP
        if not self.use_24h:
            width += PM_SPACE
        return width + DIGIT_H * SLANT, DIGIT_H

    def size_for_width(self, width):
        w, h = self.content_size()
        return QSize(round(width), round(width * (h + 2 * MARGIN) / (w + 2 * MARGIN)))

    def scale_window(self, factor):
        if self.isFullScreen() or self.isMaximized():
            return
        size = self.size_for_width(max(MIN_WIDTH, self.width() * factor))
        limit = self.screen().availableSize()
        if factor > 1 and (size.width() > limit.width() or size.height() > limit.height()):
            size = self.size_for_width(limit.width())
            if size.height() > limit.height():
                size = self.size_for_width(size.width() * limit.height() / size.height())
        self.resize(size)

    def larger(self):
        self.scale_window(STEP)

    def smaller(self):
        self.scale_window(1 / STEP)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            # Let the window manager finish leaving fullscreen first.
            QTimer.singleShot(200, self.apply_title_bar)
        else:
            self.settings.setValue("size", self.size())
            self.showFullScreen()

    # --- options ---
    def set_seconds(self, on):
        self.change_layout("show_seconds", "seconds", on)

    def set_24h(self, on):
        self.change_layout("use_24h", "24h", on)

    def change_layout(self, attribute, key, on):
        # Keep the digits the same size: grow or shrink the window instead.
        before = self.content_size()[0] + 2 * MARGIN
        setattr(self, attribute, on)
        self.settings.setValue(key, on)
        self.scale_window((self.content_size()[0] + 2 * MARGIN) / before)
        self.update()

    def set_title_bar(self, on):
        self.title_bar = on
        self.settings.setValue("title_bar", on)
        # In fullscreen there is no title bar anyway; apply it on the way out.
        if not self.isFullScreen():
            self.apply_title_bar()

    def apply_title_bar(self):
        hint = Qt.WindowType.FramelessWindowHint
        if bool(self.windowFlags() & hint) != self.title_bar:
            return  # already as requested
        spot, size, maximized = self.geometry().topLeft(), self.size(), self.isMaximized()
        self.unsetCursor()
        # Recreate the native window: just changing the flag leaves Qt with
        # stale title bar dimensions on X11.
        self.hide()
        self.setWindowFlag(hint, not self.title_bar)
        self.destroy()
        self.create()
        if maximized:
            self.showMaximized()
        else:
            self.resize(size)
            self.move(spot)
            self.show()
            # Once the window manager has added or removed the frame, nudge the
            # window so the digits are exactly where they were.
            QTimer.singleShot(150, lambda: self.move(
                self.pos() + spot - self.geometry().topLeft()))
        self.activateWindow()

    # --- moving and resizing without a title bar ---
    def edges_at(self, pos):
        edges = Qt.Edge(0)
        if self.title_bar or self.isFullScreen() or self.isMaximized():
            return edges
        if pos.x() < EDGE:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - EDGE:
            edges |= Qt.Edge.RightEdge
        if pos.y() < EDGE:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - EDGE:
            edges |= Qt.Edge.BottomEdge
        return edges

    def update_cursor(self, edges):
        E, C = Qt.Edge, Qt.CursorShape
        if not edges:
            self.unsetCursor()
        elif edges in (E.LeftEdge | E.TopEdge, E.RightEdge | E.BottomEdge):
            self.setCursor(C.SizeFDiagCursor)
        elif edges in (E.RightEdge | E.TopEdge, E.LeftEdge | E.BottomEdge):
            self.setCursor(C.SizeBDiagCursor)
        elif edges in (E.LeftEdge, E.RightEdge):
            self.setCursor(C.SizeHorCursor)
        else:
            self.setCursor(C.SizeVerCursor)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        edges = self.edges_at(event.position())
        if edges:
            self.windowHandle().startSystemResize(edges)
        elif not self.isFullScreen():
            self.press_pos = event.position()

    def mouseMoveEvent(self, event):
        if not event.buttons():
            self.update_cursor(self.edges_at(event.position()))
        elif self.press_pos is not None:
            # Wait for a real drag so that double-click still works.
            moved = (event.position() - self.press_pos).manhattanLength()
            if moved >= QApplication.startDragDistance():
                self.press_pos = None
                self.windowHandle().startSystemMove()

    def mouseReleaseEvent(self, event):
        self.press_pos = None

    # --- events ---
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.toggle_fullscreen()
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            self.scale_window(STEP ** (delta / 120))

    def mouseDoubleClickEvent(self, event):
        self.toggle_fullscreen()

    def contextMenuEvent(self, event):
        self.menu.popup(event.globalPos())

    def closeEvent(self, event):
        if not (self.isFullScreen() or self.isMaximized()):
            self.settings.setValue("size", self.size())
        super().closeEvent(event)

    def paintEvent(self, event):
        now = datetime.now()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), BACKGROUND)
        p.setPen(Qt.PenStyle.NoPen)

        w, h = self.content_size()
        scale = min(self.width() / (w + 2 * MARGIN), self.height() / (h + 2 * MARGIN))
        p.translate((self.width() - w * scale) / 2, (self.height() - h * scale) / 2)
        p.scale(scale, scale)
        p.translate(DIGIT_H * SLANT, 0)
        p.shear(-SLANT, 0)

        for char in self.time_text(now):
            if char == ":":
                p.setBrush(LIT)
                for y in (DIGIT_H * 0.32, DIGIT_H * 0.68):
                    p.drawEllipse(QPointF(COLON_W / 2, y), THICK / 2, THICK / 2)
                p.translate(COLON_W + DIGIT_GAP, 0)
            else:
                for name, shape in SHAPES.items():
                    p.setBrush(LIT if name in SEGMENTS[char] else UNLIT)
                    p.drawPolygon(shape)
                p.translate(DIGIT_W + DIGIT_GAP, 0)

        if not self.use_24h:  # PM indicator dot, lower right of the last digit
            p.setBrush(LIT if now.hour >= 12 else UNLIT)
            p.drawEllipse(QRectF(PM_GAP - DIGIT_GAP, DIGIT_H - PM_DOT, PM_DOT, PM_DOT))


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # let Ctrl+C quit from a terminal
    app = QApplication(sys.argv)
    app.setApplicationName("LED Clock")
    app.setDesktopFileName("led-clock")
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().with_name("led-clock.png"))))
    clock = LedClock()
    clock.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
