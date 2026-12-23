#this belongs in apps/gui/fps.py - Version: 1
# X-Seti - December 23 2026 - Morosa - Frames-per-second counter for Morosa's windows.

"""
Morosa FPS counter - counts the new Amiga frames a window actually shows each second (a still screen
shows 0) and how often Morosa checks for changes, drawn in the window's top-left corner. F12 in any Morosa window turns it on and off for all of them;
morosa-run --fps or MOROSA_FPS=1 starts with it on.
"""

##Methods list -
# FpsMeter
# FpsMeter.draw
# FpsMeter.frame
# FpsMeter.rate

import time

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QFont


class FpsMeter:
    """New frames in the last second."""

    def __init__(self):  #vers 1
        self.times = []

    def frame(self) -> None:  #vers 1
        now = time.monotonic()
        self.times.append(now)
        self.times = [t for t in self.times if now - t <= 1.0]

    def rate(self) -> int:  #vers 1
        now = time.monotonic()
        self.times = [t for t in self.times if now - t <= 1.0]
        return len(self.times)

    def draw(self, painter, extra: str = "") -> None:  #vers 1
        """'NN fps' on a dark box in the top-left corner."""
        text = f"{self.rate()} fps" + (f" \u00b7 {extra}" if extra else "")
        f = QFont("monospace")
        f.setPointSize(9)
        f.setBold(True)
        painter.setFont(f)
        w = painter.fontMetrics().horizontalAdvance(text) + 10
        h = painter.fontMetrics().height() + 4
        painter.fillRect(QRect(4, 4, w, h), QColor(0, 0, 0, 170))
        painter.setPen(QColor(120, 255, 120))
        painter.drawText(QRect(4, 4, w, h), Qt.AlignmentFlag.AlignCenter, text)
