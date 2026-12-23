#this belongs in apps/gui/screen_view.py - Version: 4
# X-Seti - December 22 2026 - Morosa - Morosa custom screen view.

"""
Morosa screen view - a program's own Amiga screen (a game, a tool that opens a custom screen)
shown as one resizable Linux window. The screen bitmap is drawn first and the screen's windows
on top; the picture keeps its aspect ratio as the window is resized. F11 or Alt+Enter toggles
full screen, F12 shows the frame rate. Mouse and keys go to the Amiga window under the pointer, in that window's coordinates.
"""

##Methods list -
# ScreenView
# ScreenView._box
# ScreenView._force_close
# ScreenView._send
# ScreenView._target
# ScreenView._to_screen
# ScreenView.closeEvent
# ScreenView.compose
# ScreenView.keyPressEvent
# ScreenView.mouseDoubleClickEvent
# ScreenView.mouseMoveEvent
# ScreenView.mousePressEvent
# ScreenView.mouseReleaseEvent
# ScreenView.paintEvent
# ScreenView.title_text
# ScreenView.toggle_full_screen

import os
import sys
import time

from PyQt6.QtCore import QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QWidget

from apps.gui.fps import FpsMeter

MOUSE_DEBUG = bool(os.environ.get("MOROSA_MOUSE_DEBUG"))     # print where each click lands
IDCMP_MOUSEBUTTONS, IDCMP_MOUSEMOVE, IDCMP_CLOSEWINDOW, IDCMP_VANILLAKEY = 0x8, 0x10, 0x200, 0x200000
SELECTDOWN, SELECTUP, MENUDOWN, MENUUP = 0x68, 0xE8, 0x69, 0xE9
WFLG_BACKDROP = 0x100


class ScreenView(QWidget):
    """One Amiga custom screen with its windows, scaled into a resizable Qt window."""

    def __init__(self, display, scr: int):  #vers 1
        super().__init__()
        self.display, self.scr = display, scr
        self.img, self.stamp = None, None
        self.held = None                                  # window that got the last button press
        self.closing = False                              # set once [X] has stopped the program
        self.fps = FpsMeter()
        self.pix = (1, 1)                                 # pixel shape: lores and non-laced pixels are wide or tall
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(160, 100)

    # ---- picture ----
    def compose(self, force: bool = False) -> None:  #vers 2
        """Rebuild the picture when the screen or any of its windows changed."""
        m = self.display.machine
        b, g, it = m.bus, m.owners["graphics"], m.owners["intuition"]
        s = self.scr
        vp = s + 44
        # windows that draw straight onto the screen (Intuition._share_screen) are already in its bitmap
        wins = [w for w in it.windows if b.r32(w + 46) == s and w not in it.behind]
        bms = [b.r32(s + 84 + 4)] + [b.r32(b.r32(w + 50) + 4) for w in wins]
        pal = tuple(sorted(g._pal(vp).items()))
        st = (tuple(g.stamp(bm) for bm in bms) + tuple((b.r16(w + 4), b.r16(w + 6)) for w in wins)
              + (pal, self.title_text()))
        if st == self.stamp and not force:
            if self.display.show_fps:
                self.update()                             # keep the counter current when nothing changes
            return
        self.stamp = st
        w, h, data = g.image_bytes(bms[0], vp)
        img = QImage(data, w, h, w * 4, QImage.Format.Format_RGB32).copy()
        back = QColor(*g._pal(vp).get(0, (0, 0, 0))).rgb()
        p = QPainter(img)
        for win, bm in zip(wins, bms[1:]):
            ww, wh, wdata = g.image_bytes(bm, vp)
            wimg = QImage(wdata, ww, wh, ww * 4, QImage.Format.Format_RGB32).copy()
            if b.r32(win + 24) & WFLG_BACKDROP:
                # a backdrop window shares the screen's pixels on a real Amiga: let its empty pixels show through
                mask = wimg.createMaskFromColor(back, Qt.MaskMode.MaskOutColor)
                wimg = wimg.convertToFormat(QImage.Format.Format_ARGB32)
                wimg.setAlphaChannel(mask.convertToFormat(QImage.Format.Format_Grayscale8))
            p.drawImage(b.r16(win + 4), b.r16(win + 6), wimg)
        p.end()
        self.img = img
        self.fps.frame()
        self.setWindowTitle(self.title_text())
        self.update()

    def title_text(self) -> str:  #vers 1
        """Program name (and the ADF it came from), then the screen's own title when it has one."""
        m = self.display.machine
        b = m.bus
        name = self.display.app_name or "Amiga screen"
        if self.display.disk_name:
            name += f" ({self.display.disk_name})"
        t = b.r32(self.scr + 22) or b.r32(self.scr + 26)       # Title, then DefaultTitle
        title = m.exec.cstr(t).strip() if t else ""
        return f"{name} - {title}" if title and title != name else name

    def _box(self) -> QRect:  #vers 1
        """Where the picture sits in the widget: as large as fits, aspect ratio kept, centred."""
        if self.img is None:
            return QRect(0, 0, self.width(), self.height())
        iw, ih = self.img.width() * self.pix[0], self.img.height() * self.pix[1]
        k = min(self.width() / iw, self.height() / ih)
        w, h = int(iw * k), int(ih * k)
        return QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h)

    def paintEvent(self, _e) -> None:  #vers 1
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.GlobalColor.black)
        if self.img is not None:
            p.drawImage(self._box(), self.img)
        if self.display.show_fps:
            size = f"  {self.img.width()}x{self.img.height()}" if self.img is not None else ""
            self.fps.draw(p, f"{self.display.checks.rate()} checks/s{size}")

    # ---- input ----
    def _to_screen(self, ev) -> tuple:  #vers 1
        r = self._box()
        if self.img is None or r.width() == 0:
            return 0, 0
        x = (ev.position().x() - r.x()) * self.img.width() / r.width()
        y = (ev.position().y() - r.y()) * self.img.height() / r.height()
        return int(x), int(y)

    def _target(self, sx: int, sy: int) -> int:  #vers 1
        """The front-most Amiga window on this screen under (sx, sy), or 0."""
        m = self.display.machine
        b, it = m.bus, m.owners["intuition"]
        for win in reversed([w for w in it.windows if b.r32(w + 46) == self.scr]):
            x, y, w, h = b.r16(win + 4), b.r16(win + 6), b.r16(win + 8), b.r16(win + 10)
            if x <= sx < x + w and y <= sy < y + h:
                return win
        return 0

    def _send(self, cls: int, code: int, ev, win: int = None) -> None:  #vers 2
        m = self.display.machine
        sx, sy = self._to_screen(ev)
        if MOUSE_DEBUG and cls == IDCMP_MOUSEBUTTONS:
            print(f"[mouse] window {self.width()}x{self.height()} dpr {self.devicePixelRatioF():.2f} "
                  f"click {ev.position().x():.0f},{ev.position().y():.0f} picture {self._box().getRect()} "
                  f"-> screen {sx},{sy}", file=sys.stderr, flush=True)
        win = win or self._target(sx, sy)
        if not win:
            return
        b = m.bus
        x, y = sx - b.r16(win + 4), sy - b.r16(win + 6)
        m.events.put(lambda: m.owners["intuition"].post(win, cls, code, 0, 0, x, y))

    def mousePressEvent(self, ev) -> None:  #vers 1
        sx, sy = self._to_screen(ev)
        self.held = self._target(sx, sy)
        self._send(IDCMP_MOUSEBUTTONS, SELECTDOWN if ev.button() == Qt.MouseButton.LeftButton else MENUDOWN, ev, self.held)

    def mouseReleaseEvent(self, ev) -> None:  #vers 1
        self._send(IDCMP_MOUSEBUTTONS, SELECTUP if ev.button() == Qt.MouseButton.LeftButton else MENUUP, ev, self.held)
        self.held = None

    def mouseMoveEvent(self, ev) -> None:  #vers 1
        self._send(IDCMP_MOUSEMOVE, 0, ev, self.held)

    def mouseDoubleClickEvent(self, ev) -> None:  #vers 1
        self.mousePressEvent(ev)

    def keyPressEvent(self, ev) -> None:  #vers 1
        if ev.key() == Qt.Key.Key_F12:
            self.display.toggle_fps()
            return
        if ev.key() == Qt.Key.Key_F11 or (ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                                          and ev.modifiers() & Qt.KeyboardModifier.AltModifier):
            self.toggle_full_screen()
            return
        t = ev.text()
        m = self.display.machine
        b, it = m.bus, m.owners["intuition"]
        wins = [w for w in it.windows if b.r32(w + 46) == self.scr]
        if t and wins:
            win, code = wins[-1], ord(t[0]) & 0xFF
            m.events.put(lambda: it.post(win, IDCMP_VANILLAKEY, code))

    def toggle_full_screen(self) -> None:  #vers 1
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def closeEvent(self, ev) -> None:  #vers 2
        """[X]: ask the program's windows to close; if it is still running 1.5 seconds later, stop it."""
        m = self.display.machine
        if m is None or self.closing:
            ev.accept()
            return
        b, it = m.bus, m.owners["intuition"]
        wins = [w for w in it.windows if b.r32(w + 46) == self.scr]
        asked = [w for w in wins if b.r32(w + 82) & IDCMP_CLOSEWINDOW]
        for w in asked:
            m.events.put(lambda w=w: it.post(w, IDCMP_CLOSEWINDOW))
        if asked:
            ev.ignore()
            QTimer.singleShot(1500, self._force_close)
            return
        self._force_close()
        ev.accept()

    def _force_close(self) -> None:  #vers 2
        """Stop the program if it hasn't quit, and close this window."""
        m = self.display.machine
        if m is not None and self.scr in m.owners["intuition"].screens:
            m.abort = True
            m.stop_at = time.time() + 2                    # morosa-run gives up waiting after this
        self.closing = True
        self.close()
