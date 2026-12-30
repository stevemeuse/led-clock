#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 stevemeuse
"""A desktop clock in red LED, VFD or nixie tube style. Shows local system time."""
import array
import contextlib
import math
import signal
import sys
import wave
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import (QPoint, QPointF, QProcess, QRect, QRectF, QSettings, QSize, QStandardPaths, Qt,
                          QTemporaryDir, QTimer)
from PyQt6.QtGui import QAction, QActionGroup, QColor, QIcon, QImage, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QMenu, QWidget

try:
    import winsound  # Windows only
except ImportError:
    winsound = None

BACKGROUND = QColor("#000000")
LIT = QColor("#ff1a0d")
UNLIT = QColor("#1c0200")  # faint "off" segments, like a real display
VFD_LIT = QColor("#5cffe0")
VFD_UNLIT = QColor("#031513")
VFD_GLOW = QColor("#00c8b4")
NIXIE_LIT = QColor("#ff7a1c")
NIXIE_CORE = QColor("#ffd08a")
NIXIE_UNLIT = QColor("#1f130d")
NIXIE_GLOW = QColor("#ff4a00")
GLOW_LEVELS = {"off": 0.0, "low": 0.3, "medium": 0.55, "high": 1.0}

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
CORNER_RADIUS = 7  # pixels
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


def _vfd_shapes():
    """Thinner, flat-ended segments with mitred corners, as printed in VFD tubes."""
    w, h, t, g = DIGIT_W, DIGIT_H, 1.6, 0.2
    m, half = h / 2, t / 2
    top = [(g, 0), (w - g, 0), (w - t - g, t), (t + g, t)]
    upper_left = [(0, g), (t, t + g), (t, m - half - g), (0, m - g)]
    middle = [(g, m), (t + g, m - half), (w - t - g, m - half),
              (w - g, m), (w - t - g, m + half), (t + g, m + half)]

    def shape(pts, flip_x=False, flip_y=False):
        return QPolygonF([QPointF(w - x if flip_x else x, h - y if flip_y else y)
                          for x, y in pts])

    return {
        "a": shape(top), "d": shape(top, flip_y=True), "g": shape(middle),
        "f": shape(upper_left), "b": shape(upper_left, flip_x=True),
        "e": shape(upper_left, flip_y=True), "c": shape(upper_left, True, True),
    }


VFD_SHAPES = _vfd_shapes()

# Classic 5x7 character patterns for the dot matrix style, one string per row.
DOT_FONT = {
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00010 01100",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}
DOT_GAP = 0.4
DOT_W = (DIGIT_W + DOT_GAP) / 5 - DOT_GAP
DOT_H = (DIGIT_H + DOT_GAP) / 7 - DOT_GAP

# Nixie numerals: each is one bent wire, given as a start point followed by
# lines (x, y) and cubic curves (x1, y1, x2, y2, x, y) in a 6 x 14 box.
NIXIE_W, NIXIE_H, NIXIE_WIRE = 6.0, 14.0, 0.75
NIXIE_FONT = {
    "0": [(3, 0), (5.2, 0, 6, 3, 6, 7), (6, 11, 5.2, 14, 3, 14),
          (0.8, 14, 0, 11, 0, 7), (0, 3, 0.8, 0, 3, 0)],
    "1": [(3, 0), (3, 14)],
    "2": [(0.2, 3.4), (0.2, 1.3, 1.3, 0, 3, 0), (4.8, 0, 5.9, 1.4, 5.9, 3.6),
          (5.9, 6.8, 0.9, 9.6, 0, 14), (6, 14)],
    "3": [(0.3, 0), (5.7, 0), (2.7, 5.6), (4.8, 5.6, 6, 7.3, 6, 9.7),
          (6, 12.4, 4.8, 14, 2.9, 14), (1.3, 14, 0.2, 12.9, 0, 11)],
    "4": [(4.5, 14), (4.5, 0), (0, 10), (6, 10)],
    "5": [(5.5, 0), (1, 0), (0.5, 6.2), (1.2, 5.4, 2, 5, 3, 5), (4.9, 5, 6, 6.8, 6, 9.4),
          (6, 12.3, 4.8, 14, 2.9, 14), (1.3, 14, 0.2, 12.9, 0, 11.2)],
    "6": [(4.8, 0), (2.2, 2.6, 0, 6, 0, 9.6), (0, 12.4, 1.2, 14, 3, 14),
          (4.8, 14, 6, 12.3, 6, 9.6), (6, 7, 4.8, 5.4, 3, 5.4), (1.5, 5.4, 0.4, 6.8, 0.1, 8.6)],
    "7": [(0, 0), (6, 0), (4, 4, 2.4, 8.5, 2.2, 14)],
    "8": [(3, 6.4), (1.4, 6.4, 0.5, 5.2, 0.5, 3.2), (0.5, 1.2, 1.4, 0, 3, 0),
          (4.6, 0, 5.5, 1.2, 5.5, 3.2), (5.5, 5.2, 4.6, 6.4, 3, 6.4),
          (1.2, 6.4, 0, 7.8, 0, 10.2), (0, 12.6, 1.2, 14, 3, 14),
          (4.8, 14, 6, 12.6, 6, 10.2), (6, 7.8, 4.8, 6.4, 3, 6.4)],
}
# A 9 is a 6 turned upside down.
NIXIE_FONT["9"] = [tuple((NIXIE_H if i % 2 else NIXIE_W) - v for i, v in enumerate(step))
                   for step in NIXIE_FONT["6"]]


def _nixie_shape(steps):
    path = QPainterPath(QPointF(*steps[0]))
    for step in steps[1:]:
        if len(step) == 2:
            path.lineTo(*step)
        else:
            path.cubicTo(*step)
    return path.translated((DIGIT_W - NIXIE_W) / 2, (DIGIT_H - NIXIE_H) / 2 + 0.4)


NIXIE_SHAPES = {char: _nixie_shape(steps) for char, steps in NIXIE_FONT.items()}

STYLES = {
    "led": "Red LED",
    "vfd": "VFD segments",
    "vfd-dots": "VFD dot matrix",
    "vfd-round": "VFD dot matrix, round",
    "nixie": "Nixie tubes",
}
DOT_STYLES = ("vfd-dots", "vfd-round")
UPRIGHT_STYLES = DOT_STYLES + ("nixie",)

# The hourly signal follows the Canadian time station CHU, on the air until
# 2026: a 10 ms tick of 1000 Hz tone on each of seconds 51 to 59, then a tone
# one second long that starts exactly on the hour.
SIGNAL_START = 51  # seconds past the 59th minute
SIGNAL_TONE, SIGNAL_RATE, SIGNAL_VOLUME = 1000, 48000, 0.4
# Programs that can play the signal. Windows uses winsound instead.
SOUND_PLAYERS = ("afplay",) if sys.platform == "darwin" else ("pw-play", "paplay", "aplay")


def write_time_signal(path):
    ticks = 60 - SIGNAL_START
    # A little silence at the end keeps players from clipping the long tone.
    samples = array.array("h", bytes(2 * round((ticks + 1.3) * SIGNAL_RATE)))
    for second in range(ticks + 1):
        length = 1.0 if second == ticks else 0.01
        for i in range(round(length * SIGNAL_RATE)):
            samples[second * SIGNAL_RATE + i] = round(
                32767 * SIGNAL_VOLUME * math.sin(2 * math.pi * SIGNAL_TONE * i / SIGNAL_RATE))
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SIGNAL_RATE)
        out.writeframes(samples.tobytes())


class LedClock(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LED Clock")
        self.settings = QSettings("led-clock", "led-clock")
        self.show_seconds = self.settings.value("seconds", True, type=bool)
        self.use_24h = self.settings.value("24h", True, type=bool)
        self.style_name = self.settings.value("style", "led")
        if self.style_name not in STYLES:
            self.style_name = "led"
        self.glow = self.settings.value("glow", "low")
        if self.glow not in GLOW_LEVELS:
            self.glow = "low"
        self.title_bar = self.settings.value("title_bar", True, type=bool)
        self.on_top = self.settings.value("on_top", False, type=bool)
        self.hourly_signal = self.settings.value("hourly_signal", False, type=bool)
        self.sound_player = next(filter(None, map(QStandardPaths.findExecutable, SOUND_PLAYERS)), None)
        self.sound_dir = None
        self.sound = QProcess(self)
        self.setWindowFlags(self.wanted_flags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)  # for round corners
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
        self._action("Always on top", self.set_on_top, ["A"], self.on_top)
        self._style_menu()
        self.menu.addSeparator()
        hourly = self._action("Hourly time signal", self.set_hourly_signal, ["H"], self.hourly_signal)
        test = self._action("Play time signal now", self.play_signal, [])
        if not (winsound or self.sound_player):
            for action in (hourly, test):
                action.setEnabled(False)
                action.setText(action.text() + " (needs " + ", ".join(SOUND_PLAYERS) + ")")
        self.menu.addSeparator()
        self._action("Quit", self.close, ["Q", "Ctrl+Q"])

        self.resize(self.settings.value("size", self.size_for_width(640), type=QSize))
        self.restore_position()

        # Save shortly after the window stops moving, so that the position
        # survives a logout or shutdown as well as a normal quit.
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(500)
        self.save_timer.timeout.connect(self.save_geometry)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.tick()

    def _action(self, text, slot, keys, checked=None, menu=None):
        action = QAction(text, self)
        action.setShortcuts([QKeySequence(k) for k in keys])
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
            action.toggled.connect(slot)
        else:
            action.triggered.connect(lambda _=False: slot())
        self.addAction(action)
        (menu or self.menu).addAction(action)
        return action

    def _style_menu(self):
        self.style_actions = self._choice_menu(
            "Style", STYLES, self.style_name, self.set_style, "Next style", self.next_style, "V")
        self.glow_actions = self._choice_menu(
            "Glow (VFD and nixie)", {name: name.capitalize() for name in GLOW_LEVELS}, self.glow,
            self.set_glow, "Next glow level", self.next_glow, "G")

    def _choice_menu(self, title, choices, current, pick, next_text, next_slot, key):
        """A submenu of radio items plus a "next" item with a shortcut."""
        menu = self.menu.addMenu(title)
        group = QActionGroup(self)
        actions = {}
        for name, label in choices.items():
            action = group.addAction(label)
            action.setCheckable(True)
            action.setChecked(name == current)
            action.triggered.connect(lambda _=False, n=name: pick(n))
            menu.addAction(action)
            actions[name] = action
        menu.addSeparator()
        self._action(next_text, next_slot, [key], menu=menu)
        return actions

    # --- time ---
    def tick(self):
        now = datetime.now()
        if self.hourly_signal and (now.minute, now.second) == (59, SIGNAL_START):
            self.play_signal()
        self.update()
        # Re-align to the next second each time so the display never drifts.
        self.timer.start(1001 - datetime.now().microsecond // 1000)

    def time_text(self, now):
        hour = now.hour if self.use_24h else (now.hour % 12 or 12)
        text = f"{hour:02d}" if self.use_24h else f"{hour:2d}"
        text += f":{now.minute:02d}"
        return text + (f":{now.second:02d}" if self.show_seconds else "")

    # --- hourly time signal ---
    def set_hourly_signal(self, on):
        self.hourly_signal = on
        self.settings.setValue("hourly_signal", on)
        if not on:
            self.stop_signal()

    def play_signal(self):
        if not (winsound or self.sound_player):
            return
        self.stop_signal()
        if self.sound_dir is None:
            self.sound_dir = QTemporaryDir()  # deleted when the clock quits
            write_time_signal(self.sound_dir.filePath("signal.wav"))
        path = self.sound_dir.filePath("signal.wav")
        if winsound:
            with contextlib.suppress(RuntimeError):  # no sound device
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        else:
            self.sound.start(self.sound_player, [path])

    def stop_signal(self):
        if winsound:
            with contextlib.suppress(RuntimeError):
                winsound.PlaySound(None, 0)
        elif self.sound.state() != QProcess.ProcessState.NotRunning:
            self.sound.kill()
            self.sound.waitForFinished(500)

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

    def save_geometry(self):
        if self.isVisible() and not (self.isFullScreen() or self.isMaximized()):
            self.settings.setValue("size", self.size())
            self.settings.setValue("position", self.pos())

    def restore_position(self):
        position = self.settings.value("position")
        if not isinstance(position, QPoint):
            return
        # Ignore a position that is now off screen, such as on a monitor that
        # has been unplugged, and let the desktop place the window instead.
        center = QRect(position, self.size()).center()
        if any(screen.geometry().contains(center) for screen in QApplication.screens()):
            self.move(position)

    def larger(self):
        self.scale_window(STEP)

    def smaller(self):
        self.scale_window(1 / STEP)

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            # Let the window manager finish leaving fullscreen first.
            QTimer.singleShot(200, self.apply_window_flags)
        else:
            self.save_geometry()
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

    def set_style(self, name):
        self.style_name = name
        self.style_actions[name].setChecked(True)
        self.settings.setValue("style", name)
        self.update()

    def next_style(self):
        names = list(STYLES)
        self.set_style(names[(names.index(self.style_name) + 1) % len(names)])

    def set_glow(self, name):
        self.glow = name
        self.glow_actions[name].setChecked(True)
        self.settings.setValue("glow", name)
        self.update()

    def next_glow(self):
        names = list(GLOW_LEVELS)
        self.set_glow(names[(names.index(self.glow) + 1) % len(names)])

    def set_title_bar(self, on):
        self.title_bar = on
        self.settings.setValue("title_bar", on)
        self.apply_window_flags()

    def set_on_top(self, on):
        self.on_top = on
        self.settings.setValue("on_top", on)
        self.apply_window_flags()

    def wanted_flags(self):
        flags = Qt.WindowType.Window
        if not self.title_bar:
            flags |= Qt.WindowType.FramelessWindowHint
        if self.on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        return flags

    def apply_window_flags(self):
        # Neither option matters in fullscreen; they are applied on the way out.
        changeable = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        if self.isFullScreen() or self.windowFlags() & changeable == self.wanted_flags() & changeable:
            return
        spot, size, maximized = self.geometry().topLeft(), self.size(), self.isMaximized()
        self.unsetCursor()
        # Recreate the native window: just changing the flag leaves Qt with
        # stale title bar dimensions on X11.
        self.hide()
        self.setWindowFlags(self.wanted_flags())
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
        self.save_timer.stop()
        self.save_geometry()
        self.stop_signal()
        super().closeEvent(event)

    def moveEvent(self, event):
        self.save_timer.start()

    def resizeEvent(self, event):
        self.save_timer.start()

    def paintEvent(self, event):
        now = datetime.now()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(self.window_shape(), BACKGROUND)
        p.setPen(Qt.PenStyle.NoPen)

        w, h = self.content_size()
        scale = min(self.width() / (w + 2 * MARGIN), self.height() / (h + 2 * MARGIN))
        p.translate((self.width() - w * scale) / 2, (self.height() - h * scale) / 2)
        p.scale(scale, scale)
        if self.style_name in UPRIGHT_STYLES:
            p.translate(DIGIT_H * SLANT / 2, 0)
        else:
            p.translate(DIGIT_H * SLANT, 0)
            p.shear(-SLANT, 0)

        if self.style_name == "nixie":
            self.paint_nixie(p, now, scale)
            return
        lit, unlit = self.glyph_paths(now)
        vfd = self.style_name != "led"
        self.fill_shapes(p, unlit, VFD_UNLIT if vfd else UNLIT)
        if vfd:
            self.paint_vfd(p, lit, scale)
        else:
            self.fill_shapes(p, lit, LIT)

    @staticmethod
    def fill_shapes(p, path, color):
        """Like fillPath, but one shape at a time: much faster on large screens."""
        p.save()
        polygons = path.toSubpathPolygons(p.worldTransform())
        p.resetTransform()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for polygon in polygons:
            p.drawPolygon(polygon)
        p.restore()

    def window_shape(self):
        """The window outline: rounded, but only when nothing else frames it."""
        rect, path = QRectF(self.rect()), QPainterPath()
        if self.title_bar or self.isFullScreen() or self.isMaximized():
            path.addRect(rect)
        else:
            radius = min(CORNER_RADIUS, self.height() / 4)
            path.addRoundedRect(rect, radius, radius)
        return path

    def glyph_paths(self, now):
        """The lit and unlit parts of the whole display, in abstract units."""
        if self.style_name in DOT_STYLES:
            return self.dot_paths(now)
        vfd = self.style_name == "vfd"
        lit, unlit = QPainterPath(), QPainterPath()
        shapes = VFD_SHAPES if vfd else SHAPES
        x = 0.0
        for char in self.time_text(now):
            if char == ":":
                for y in (DIGIT_H * 0.32, DIGIT_H * 0.68):
                    dot = QRectF(x + (COLON_W - THICK) / 2, y - THICK / 2, THICK, THICK)
                    if vfd:
                        lit.addRect(dot.adjusted(0.2, 0.2, -0.2, -0.2))
                    else:
                        lit.addEllipse(dot)
                x += COLON_W + DIGIT_GAP
            else:
                for name, shape in shapes.items():
                    path = lit if name in SEGMENTS[char] else unlit
                    path.addPolygon(shape.translated(x, 0))
                    path.closeSubpath()
                x += DIGIT_W + DIGIT_GAP

        if not self.use_24h:  # PM indicator dot, lower right of the last digit
            path = lit if now.hour >= 12 else unlit
            path.addEllipse(QRectF(x + PM_GAP - DIGIT_GAP, DIGIT_H - PM_DOT, PM_DOT, PM_DOT))
        return lit, unlit

    def dot_paths(self, now):
        lit, unlit = QPainterPath(), QPainterPath()

        round_dots = self.style_name == "vfd-round"
        # Round dots are true circles, evenly spaced both ways, so the
        # characters are a little shorter and centred vertically.
        height = DOT_W if round_dots else DOT_H
        top = (DIGIT_H - 7 * height - 6 * DOT_GAP) / 2

        def dot(on, x, row):
            path = lit if on else unlit
            rect = QRectF(x, top + row * (height + DOT_GAP), DOT_W, height)
            if round_dots:
                path.addEllipse(rect.adjusted(-0.08, -0.08, 0.08, 0.08))
            else:
                path.addRect(rect)

        x = 0.0
        for char in self.time_text(now):
            if char == ":":
                for row in (2, 4):
                    dot(True, x + (COLON_W - DOT_W) / 2, row)
                x += COLON_W + DIGIT_GAP
            else:
                for row, bits in enumerate(DOT_FONT[char].split()):
                    for col, bit in enumerate(bits):
                        dot(bit == "1", x + col * (DOT_W + DOT_GAP), row)
                x += DIGIT_W + DIGIT_GAP

        if not self.use_24h:  # PM indicator
            dot(now.hour >= 12, x + PM_GAP - DIGIT_GAP, 6)
        return lit, unlit

    def paint_glow(self, p, lit, scale):
        # Soft glow: wide, faint outlines stacked under the segments.
        # It is soft anyway, so large clocks draw it at reduced resolution and
        # scale it up, which is many times faster.
        shrink = max(1.0, scale / 8)
        image = QImage(max(1, round(self.width() / shrink)), max(1, round(self.height() / shrink)),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        g = QPainter(image)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.scale(image.width() / self.width(), image.height() / self.height())
        g.setTransform(p.worldTransform(), True)
        glow = QColor(NIXIE_GLOW if self.style_name == "nixie" else VFD_GLOW)
        layers = [(4.2, 10), (3.2, 14), (2.3, 20), (1.5, 30), (0.8, 50)]
        if self.style_name in DOT_STYLES:  # keep the gaps between dots dark enough to see
            layers = [(4.2, 10), (3.0, 14), (1.8, 20), (0.8, 25)]
        elif self.style_name == "nixie":  # thin wires in a wide halo of glowing gas
            layers = [(6.5, 14), (4.8, 18), (3.4, 26), (2.2, 45), (1.4, 80)]
        for width, alpha in layers:
            glow.setAlpha(round(alpha * GLOW_LEVELS[self.glow]))
            g.strokePath(lit, QPen(glow, width, Qt.PenStyle.SolidLine,
                                   Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        g.end()
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(self.rect()), image)
        p.restore()

    def paint_vfd(self, p, lit, scale):
        if GLOW_LEVELS[self.glow]:
            self.paint_glow(p, lit, scale)
        self.fill_shapes(p, lit, VFD_LIT)

        # The fine control grid in front of the segments. Skipped when the
        # clock is too small for the lines to be drawn cleanly.
        pitch = 0.5
        if self.style_name not in DOT_STYLES and pitch * scale >= 4:
            p.save()
            p.setClipPath(lit)
            p.setPen(QPen(QColor(0, 40, 40, 80), 0.12))
            for i in range(1, round(DIGIT_H / pitch)):
                p.drawLine(QPointF(-5, i * pitch), QPointF(self.content_size()[0] + 5, i * pitch))
            p.restore()

    def paint_nixie(self, p, now, scale):
        lit, unlit, tubes = [], [], []

        def lamp(on, x, y):  # a small neon lamp
            path = QPainterPath(QPointF(x, y - 0.2))
            path.lineTo(x, y + 0.2)
            (lit if on else unlit).append(path)

        x = 0.0
        for char in self.time_text(now):
            if char == ":":
                for y in (DIGIT_H * 0.36, DIGIT_H * 0.68):
                    lamp(True, x + COLON_W / 2, y)
                x += COLON_W + DIGIT_GAP
            else:
                tubes.append(QRectF(x - 0.8, -2, DIGIT_W + 1.6, DIGIT_H + 4))
                # Every numeral is in the tube, stacked behind the lit one.
                for name, shape in NIXIE_SHAPES.items():
                    (lit if name == char else unlit).append(shape.translated(x, 0))
                x += DIGIT_W + DIGIT_GAP
        if not self.use_24h:  # PM indicator
            lamp(now.hour >= 12, x + PM_GAP - DIGIT_GAP + PM_DOT / 2, DIGIT_H - PM_DOT / 2)

        def wire(paths, color, width):
            pen = QPen(color, width, Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            for path in paths:  # one at a time: much faster on large screens
                p.strokePath(path, pen)

        glass = QPainterPath()
        for tube in tubes:  # domed at the top, nearly square at the base
            r, base = tube.width() / 2, 1.2
            glass.moveTo(tube.left(), tube.top() + r)
            glass.arcTo(QRectF(tube.left(), tube.top(), 2 * r, 2 * r), 180, -180)
            glass.lineTo(tube.right(), tube.bottom() - base)
            glass.quadTo(tube.right(), tube.bottom(), tube.right() - base, tube.bottom())
            glass.lineTo(tube.left() + base, tube.bottom())
            glass.quadTo(tube.left(), tube.bottom(), tube.left(), tube.bottom() - base)
            glass.closeSubpath()
        p.fillPath(glass, QColor("#0b0706"))

        wire(unlit, NIXIE_UNLIT, NIXIE_WIRE * 0.35)
        if GLOW_LEVELS[self.glow]:
            wires = QPainterPath()
            for path in lit:
                wires.addPath(path)
            self.paint_glow(p, wires, scale)
        wire(lit, NIXIE_LIT, NIXIE_WIRE)
        wire(lit, NIXIE_CORE, NIXIE_WIRE * 0.45)

        # The anode mesh in front of the numerals. Skipped when the clock is
        # too small for the wires to be drawn cleanly.
        pitch = 1.0
        if pitch * scale >= 8:
            p.save()
            p.setClipPath(glass)
            p.setPen(QPen(QColor(0, 0, 0, 90), 0.09))
            rise = DIGIT_H + 4
            for tube in tubes:
                for i in range(round((tube.width() + rise) / pitch)):
                    left = tube.left() - rise + i * pitch
                    p.drawLine(QPointF(left, tube.bottom()), QPointF(left + rise, tube.top()))
                    p.drawLine(QPointF(left, tube.top()), QPointF(left + rise, tube.bottom()))
            p.restore()

        # Reflections: the edge of the glass and a soft streak down the left.
        p.strokePath(glass, QPen(QColor(255, 225, 205, 45), 0.14))
        p.setPen(Qt.PenStyle.NoPen)
        for tube in tubes:
            streak = QRectF(tube.left() + 0.8, tube.top() + 5, 0.55, tube.height() - 8)
            shine = QLinearGradient(streak.topLeft(), streak.bottomLeft())
            shine.setColorAt(0, QColor(255, 240, 230, 60))
            shine.setColorAt(1, QColor(255, 240, 230, 8))
            p.setBrush(shine)
            p.drawRoundedRect(streak, 0.27, 0.27)


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # let Ctrl+C quit from a terminal
    app = QApplication(sys.argv)
    app.setApplicationName("LED Clock")
    app.setDesktopFileName("led-clock")
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().with_name("led-clock.png"))))
    clock = LedClock()
    if sys.argv[1:2] == ["--screenshot"] and len(sys.argv) == 3:  # used to test the packages
        sys.exit(0 if clock.grab().save(sys.argv[2]) else 1)
    clock.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
