#this belongs in apps/gui/pcb_view.py - Version: 8
# X-Seti - December 24 2026 - Morosa - The real board: a KiCad layout with every trace, pour and part, live.

"""
PcbWindow shows a machine's real board from its KiCad file: both copper layers, ground and power pours,
every pad and via, every part in its body, and the chips Morosa emulates glowing as they work.
Wheel zooms at the pointer, dragging moves the board. Click a part for its page (a chip's live registers,
or what a resistor, capacitor or logic chip is and what each of its pins joins); click a pad to light
its whole net, every trace and pin of that signal (trace mode: the rest dims, shift-click follows more nets,
Esc lets go, and each pin in the list takes you there). Find takes a reference (U200) or a net name (D3, _AS).
Live signals colours the traces Morosa knows a level for: red high, blue low (apps/board/signals.py).
"""

##Methods list -
##class PcbCanvas: -
# __init__
# fit
# light
# place
# turn
# paintEvent
# pick
# tick
# wheelEvent
# mouse events
##class PcbWindow: -
# __init__
# _find
# _page_part
# _page_net
# _refresh
# _show_about
# _titlebar_actions
# _titlebar_menu
##functions -
# _turn_icon
# _fit_icon

import html
import math
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPen
from PyQt6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSplitter,
                             QVBoxLayout, QWidget)

from apps.board import kicad, packages, parts, pcb_render, signals
from apps.board.chips import chip
from apps.gui.workshop_window import WorkshopWindowMixin


KINDS = {"R": "Resistor", "C": "Capacitor", "D": "Diode", "Q": "Transistor", "U": "Chip", "Y": "Crystal",
         "X": "Oscillator", "RP": "Resistor pack", "RPF": "Resistor pack", "FB": "Ferrite bead", "L": "Inductor",
         "CN": "Connector", "J": "Header or jumper", "BT": "Battery", "EMI": "EMI filter", "F": "Fuse",
         "HY": "Hybrid module", "VC": "Trimmer capacitor"}
ABOUT = {"R": "limits current or holds a signal at a level (a pull-up holds an idle line high).",
         "C": "stores a little charge: the small ones next to each chip smooth its power supply, the larger ones "
              "filter audio and power.",
         "D": "lets current flow one way only (the band marks the cathode).",
         "FB": "a ferrite sleeve that stops high-frequency noise travelling along a line.",
         "RP": "several resistors in one package, one end of each often joined (common pull-ups for a bus).",
         "EMI": "filters a line leaving the machine so it doesn't radiate interference.",
         "Y": "a quartz crystal that sets a clock's frequency exactly.",
         "X": "the master clock: every chip's timing is divided down from it.",
         "U": "a chip.", "CN": "where cables, cards or ports plug in.", "BT": "keeps the clock running while the power is off."}


def export_svg(board: dict, path: str, lit=frozenset(), layers=("B.Cu", "F.Cu"), scale: float = 10.0) -> str:  #vers 1
    """Write the board as an SVG at scale units per mm (10: tenths of a mm)."""
    from PyQt6.QtCore import QRect, QSize
    from PyQt6.QtSvg import QSvgGenerator
    x0, y0, x1, y1 = board["box"]
    w, h = int((x1 - x0) * scale) + 2, int((y1 - y0) * scale) + 2
    gen = QSvgGenerator()
    gen.setFileName(path)
    gen.setSize(QSize(w, h))
    gen.setViewBox(QRect(0, 0, w, h))
    gen.setTitle("Morosa board")
    gen.setDescription("Drawn by Morosa from a KiCad board file")
    p = QPainter(gen)
    pcb_render.paint(p, board, scale, 0, 0, lit, None, layers, True, None)
    p.end()
    return path


class PcbCanvas(QWidget):
    """The board, zoomable, with lit nets and glowing chips."""

    def __init__(self, board: dict, on_part, on_net, machine=None):  #vers 1
        super().__init__()
        self.b, self.m = board, machine
        self.on_part, self.on_net = on_part, on_net
        self.zoom, self.ox, self.oy = 2.0, 10.0, 10.0
        self.lit, self.sel = frozenset(), None
        self.trace, self.origin, self.dim = [], None, True   # trace mode: the nets followed, the pin it began at
        self.on_clear = lambda: None
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.layers = {"B.Cu", "F.Cu"}
        self.cache, self.cache_key, self.boxes = None, None, {}
        self.glow, self.drag, self.moved = {}, None, False
        self.chip_refs = {fp["ref"]: pcb_render.chip_for(fp["value"]) for fp in board["footprints"] if pcb_render.chip_for(fp["value"])}
        self.pads = [(pd["x"], pd["y"], max(pd["w"], pd["h"]) / 2, fp["ref"], pd["num"], pd["net"])
                     for fp in board["footprints"] for pd in fp["pads"]]
        self.net_tracks = {}
        for (a, c, w, lay, net) in board["tracks"]:
            self.net_tracks.setdefault(net, []).append((a, c, w, lay))
        power = {n for n, name in board["nets"].items() if name.upper().lstrip("/") in ("GND", "+5V", "+12V", "-12V", "-5V", "VCC")}
        self.power = power
        self.live, self.levels = True, {}
        self.colours = frozenset()                  # signal classes coloured in the overlay
        self.bottom = False                         # looking at the underside
        self.rot = 0                                # the view turned 0, 90, 180 or 270 degrees clockwise
        self.redraw = QTimer(self)
        self.redraw.setSingleShot(True)
        self.redraw.timeout.connect(self._render)
        self.setMinimumSize(600, 420)
        self.setMouseTracking(True)

    def _span(self):  #vers 1
        """The board's width and height in millimetres as it lies on screen (turned or not)."""
        x0, y0, x1, y1 = self.b["box"]
        w, h = x1 - x0, y1 - y0
        return (h, w) if self.rot in (90, 270) else (w, h)

    def fit(self) -> None:  #vers 2
        w, h = self._span()
        self.zoom = min((self.width() - 20) / w, (self.height() - 20) / h)
        self.ox, self.oy = (self.width() - w * self.zoom) / 2, (self.height() - h * self.zoom) / 2
        self._render()

    def _turn(self, u: float, v: float):  #vers 1
        """Board pixels (unturned, top-left at 0,0) to the view's turn, its top-left still at 0,0."""
        x0, y0, x1, y1 = self.b["box"]
        W, H = (x1 - x0) * self.zoom, (y1 - y0) * self.zoom
        return {0: (u, v), 90: (H - v, u), 180: (W - u, H - v), 270: (v, W - u)}[self.rot]

    def _unturn(self, a: float, b: float):  #vers 1
        x0, y0, x1, y1 = self.b["box"]
        W, H = (x1 - x0) * self.zoom, (y1 - y0) * self.zoom
        return {0: (a, b), 90: (b, H - a), 180: (W - a, H - b), 270: (W - b, a)}[self.rot]

    def place(self, x: float, y: float, at: QPointF) -> None:  #vers 1
        """Move the view so board point (mm) x, y sits at view point at."""
        self.ox, self.oy = 0.0, 0.0
        p = self.to_px(x, y)
        self.ox, self.oy = at.x() - p.x(), at.y() - p.y()

    def turn(self, by: int) -> None:  #vers 1
        """Turn the view by +90 (clockwise) or -90, keeping the middle of the view where it is."""
        mid = QPointF(self.width() / 2, self.height() / 2)
        x, y = self.to_mm(mid)
        x0, y0, x1, y1 = self.b["box"]
        whole = all(self.rect().adjusted(-2, -2, 2, 2).contains(self.to_px(a, c).toPoint())
                    for a, c in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)))   # the whole board was in view
        self.rot = (self.rot + by) % 360
        self.boxes = {}
        if whole:
            self.fit()
            return
        self.place(x, y, mid)
        self._render()

    def resizeEvent(self, e) -> None:  #vers 2
        if self.cache is None:
            self.fit()
        else:
            self.redraw.start(160)
        super().resizeEvent(e)

    def _render(self) -> None:  #vers 2
        """Paint what is in view at the exact zoom (sharp at any size). While zooming or panning the last
        picture is stretched and moved, and redrawn once the view settles."""
        x0, y0, _, _ = self.b["box"]
        dpr = self.devicePixelRatioF() or 1.0
        img = QImage(max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr)), QImage.Format.Format_RGB32)
        img.setDevicePixelRatio(dpr)
        img.fill(QColor(30, 30, 32))
        p = QPainter(img)
        p.setClipRect(QRectF(0, 0, self.width(), self.height()))
        W, H = (self.b["box"][2] - x0) * self.zoom, (self.b["box"][3] - y0) * self.zoom
        p.translate(self.ox, self.oy)               # the view's turn: the board drawn at 0,0, then turned into place
        p.translate(*{0: (0, 0), 90: (H, 0), 180: (W, H), 270: (0, W)}[self.rot])
        p.rotate(self.rot)
        boxes = pcb_render.paint(p, self.b, self.zoom, 0.0, 0.0, self.lit, None, tuple(self.layers), True, self.sel,
                                 self.colours, self.bottom, tuple(self.trace), self.origin, self.dim)
        p.end()
        self.cache, self.cache_scale, self.cache_at = img, self.zoom, (self.ox, self.oy)
        z = self.zoom
        x1 = self.b["box"][2]
        if self.bottom:                             # boxes kept in board millimetres, whichever side is shown
            self.boxes = {r: QRectF(x1 - b.right() / z, b.y() / z + y0, b.width() / z, b.height() / z)
                          for r, b in boxes.items()}
        else:
            self.boxes.update({r: QRectF(b.x() / z + x0, b.y() / z + y0, b.width() / z, b.height() / z)
                               for r, b in boxes.items()})
        self.update()

    def to_mm(self, pos):  #vers 3
        x0, y0, x1, _ = self.b["box"]
        u, v = self._unturn(pos.x() - self.ox, pos.y() - self.oy)
        if self.bottom:
            return x1 - u / self.zoom, v / self.zoom + y0
        return u / self.zoom + x0, v / self.zoom + y0

    def to_px(self, x, y):  #vers 3
        x0, y0, x1, _ = self.b["box"]
        u = ((x1 - x) if self.bottom else (x - x0)) * self.zoom
        a, b = self._turn(u, (y - y0) * self.zoom)
        return QPointF(self.ox + a, self.oy + b)

    def light(self, nets, origin=None, add=False) -> None:  #vers 2
        """Trace nets: the board dims and each net is drawn over everything. add (shift-click) follows one more,
        or lets go of one already followed."""
        nets = [n for n in nets if n]
        if add:
            for n in nets:
                if n in self.trace:
                    self.trace.remove(n)
                else:
                    self.trace.append(n)
        else:
            self.trace = nets
        self.origin = origin if self.trace else None
        self.lit = frozenset(self.trace)
        self._render()

    def centre_on(self, x: float, y: float, zoom: float = 0.0) -> None:  #vers 1
        """Bring a board point (mm) to the middle of the view, zooming in if asked."""
        if zoom:
            self.zoom = max(self.zoom, zoom)
        self.place(x, y, QPointF(self.width() / 2, self.height() / 2))
        self._render()

    def keyPressEvent(self, e) -> None:  #vers 1
        if e.key() == Qt.Key.Key_Escape:            # Esc lets go of the trace
            self.light(())
            self.on_clear()
        elif e.key() in (Qt.Key.Key_BracketLeft, Qt.Key.Key_BracketRight):   # [ and ] turn the view
            self.turn(-90 if e.key() == Qt.Key.Key_BracketLeft else 90)
        else:
            super().keyPressEvent(e)

    def tick(self) -> None:  #vers 2
        if self.m is None:
            return
        if self.live:
            try:
                self.levels = {n: v for n, v in signals.levels(self.b, self.m).items() if n not in self.power}
            except Exception:
                self.levels = {}
        for ref, cid in self.chip_refs.items():
            try:
                v = float(chip(cid).activity(self.m))
            except Exception:
                v = 0.0
            self.glow[ref] = self.glow.get(ref, 0.0) * 0.6 + max(0.0, min(1.0, v)) * 0.4
        self.update()

    def paintEvent(self, e) -> None:  #vers 1
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(30, 30, 32))
        if self.cache is None:
            return
        f = self.zoom / self.cache_scale                # the last picture, moved and stretched to the view
        cx, cy = self.cache_at
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(QRectF(self.ox - cx * f, self.oy - cy * f, self.width() * f, self.height() * f), self.cache)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.live and self.levels:                   # live logic levels: red high, blue low
            x0, y0, _, _ = self.b["box"]
            for net, lv in self.levels.items():
                if net in self.lit:
                    continue
                col = QColor(255, 70, 50, 230) if lv else QColor(50, 120, 255, 230)
                for a, c, w, lay in self.net_tracks.get(net, ()):
                    if lay not in self.layers:
                        continue
                    pen = QPen(col, max(1.4, w * self.zoom))
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    p.setPen(pen)
                    p.drawLine(self.to_px(*a), self.to_px(*c))
            p.setPen(QColor(230, 230, 230))
            p.drawText(QRectF(10, self.height() - 22, 400, 18), Qt.AlignmentFlag.AlignLeft,
                       f"Live signals: red high, blue low ({len(self.levels)} lines)")
        for ref, g in self.glow.items():                # working chips: a warm glow over their bodies
            if g < 0.03 or ref not in self.boxes:
                continue
            r = self.boxes[ref]
            a, b = self.to_px(r.left(), r.top()), self.to_px(r.right(), r.bottom())
            pad = (2 + 6 * g)
            rr = QRectF(a, b).normalized().adjusted(-pad, -pad, pad, pad)
            p.setPen(QPen(QColor(255, 140, 40, int(80 + 170 * g)), 2 + 3 * g))
            p.setBrush(QColor(255, 120, 30, int(25 + 60 * g)))
            p.drawRoundedRect(rr, pad, pad)

    def pick(self, pos):  #vers 1
        """(part reference, pad number, net) under a point: a pad first, else a part body."""
        x, y = self.to_mm(pos)
        best = None
        for px, py, r, ref, num, net in self.pads:
            d = math.hypot(px - x, py - y)
            if d <= max(r, 0.6) and (best is None or d < best[0]):
                best = (d, ref, num, net)
        if best:
            return best[1], best[2], best[3]
        for ref, r in self.boxes.items():
            if r.contains(QPointF(x, y)):
                return ref, None, None
        return None, None, None

    def wheelEvent(self, e) -> None:  #vers 1
        f = 1.25 if e.angleDelta().y() > 0 else 0.8
        mx, my = self.to_mm(e.position())
        self.zoom = max(0.5, min(60.0, self.zoom * f))
        self.place(mx, my, e.position())            # the point under the pointer stays there
        self.update()
        self.redraw.start(160)

    def mousePressEvent(self, e) -> None:  #vers 1
        self.drag, self.moved = (e.position(), self.ox, self.oy), False

    def mouseMoveEvent(self, e) -> None:  #vers 1
        if self.drag and e.buttons():
            d = e.position() - self.drag[0]
            if abs(d.x()) + abs(d.y()) > 3:
                self.moved = True
                self.ox, self.oy = self.drag[1] + d.x(), self.drag[2] + d.y()
                self.update()
                self.redraw.start(160)
            return
        ref, num, net = self.pick(e.position())
        if ref:
            fp = next((f for f in self.b["footprints"] if f["ref"] == ref), None)
            name = self.b["nets"].get(net, "") if net else ""
            self.setToolTip(f"{ref} {fp['value'] if fp else ''}" + (f"  pin {num}: {name}\nclick to trace it, shift-click to trace it as well" if num else ""))
        else:
            self.setToolTip("")

    def mouseReleaseEvent(self, e) -> None:  #vers 1
        if not self.moved and self.drag:
            ref, num, net = self.pick(e.position())
            add = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            if num is not None and net:
                self.on_net(net, ref, num, add)
            elif ref:
                self.sel = ref
                self._render()
                self.on_part(ref)
        self.drag = None

    def mouseDoubleClickEvent(self, e) -> None:  #vers 1
        self.fit()


class PcbWindow(WorkshopWindowMixin, QWidget):
    """The real board on the left, the chosen part's or net's page on the right. On its own it has the
    workshop frame (titlebar, gadgets, App Settings theme); inside the board browser it is a plain page."""

    def __init__(self, machine, path: str, title: str = "", netlist: str = "", parts: str = "", note: str = "",
                 framed: bool = True):  #vers 3
        super().__init__()
        self.framed = framed
        if framed:
            self._workshop_init(f"Board - {title or Path(path).name}")
        else:
            self.standalone_mode = False
        self.m = machine
        self.b = kicad.load(path)
        if netlist or parts:                        # a board whose KiCad file lost its net or part names
            kicad.merge_pads(self.b, netlist, parts)
        self.note = note
        self.setWindowTitle(f"Board - {title or Path(path).name}")
        self.resize(1400, 860)
        self.fps = {f["ref"]: f for f in self.b["footprints"]}
        body = QWidget()
        lo = QHBoxLayout(body)
        lo.setContentsMargins(0, 0, 0, 0)
        split = QSplitter()
        self.canvas = PcbCanvas(self.b, self._page_part, self._page_net, machine)
        split.addWidget(self.canvas)
        side = QWidget()
        sl = QVBoxLayout(side)
        tools = QHBoxLayout()
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find: U200, D3, _AS ...")
        self.find.returnPressed.connect(self._find)
        tools.addWidget(self.find, 1)
        svg = QPushButton("Export SVG")
        svg.setToolTip("Save the whole board as a vector drawing")
        svg.clicked.connect(self._export_svg)
        tools.addWidget(svg)
        clear = QPushButton("Clear")
        clear.setToolTip("Let go of the traced nets (Esc)")
        clear.clicked.connect(lambda: (self.canvas.light(()), self._page_none()))
        tools.addWidget(clear)
        for text, by, tip in (("\u21ba 90", -90, "Turn the view 90 degrees anticlockwise ( [ )"),
                              ("\u21bb 90", 90, "Turn the view 90 degrees clockwise ( ] )")):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, d=by: self.canvas.turn(d))
            tools.addWidget(b)
        self.canvas.on_clear = self._page_none
        sl.addLayout(tools)
        lay = QHBoxLayout()
        for name, label in (("F.Cu", "Top"), ("In1.Cu", "Inner 1"), ("In2.Cu", "Inner 2"), ("B.Cu", "Bottom")):
            if name not in self.b["layers"] and name.startswith("In"):
                continue
            cb = QCheckBox(label)
            cb.setChecked(not name.startswith("In"))  # inner layers are inside the board: off until asked for
            cb.setToolTip("Inner copper layer, hidden inside a real board" if name.startswith("In") else f"{label} copper")
            cb.toggled.connect(lambda on, n=name: self._layer(n, on))
            lay.addWidget(cb)
        flip = QCheckBox("Bottom side")
        flip.setToolTip("Turn the board over: the underside, its parts and its silkscreen")
        flip.toggled.connect(self._flip)
        lay.addWidget(flip)
        live = QCheckBox("Live signals")
        live.setChecked(True)
        live.setToolTip("Colour the lines whose level Morosa knows: red high, blue low")
        live.toggled.connect(lambda on: setattr(self.canvas, "live", on) or self.canvas.update())
        lay.addWidget(live)
        dim = QCheckBox("Dim the rest")
        dim.setChecked(True)
        dim.setToolTip("Trace mode: click a pin and the board darkens round its net, so you see just where it goes.\n"
                       "Shift-click more pins to follow several nets at once, each in its own colour. Esc lets go.")
        dim.toggled.connect(lambda on: setattr(self.canvas, "dim", on) or self.canvas._render())
        lay.addWidget(dim)
        lay.addStretch(1)
        sl.addLayout(lay)
        self._colour_panel(sl)
        self.icon = QLabel()
        self.head = QLabel()
        self.head.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.icon)
        top.addWidget(self.head, 1)
        sl.addLayout(top)
        self.about = QLabel()
        self.about.setWordWrap(True)
        sl.addWidget(self.about)
        self.table = QLabel()
        self.table.setTextFormat(Qt.TextFormat.RichText)
        self.table.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.table.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.table.linkActivated.connect(self._goto)
        self.table.setWordWrap(True)
        scroll = QScrollArea()
        scroll.setWidget(self.table)
        scroll.setWidgetResizable(True)
        sl.addWidget(scroll, 1)
        split.addWidget(side)
        split.setSizes([1000, 400])
        lo.addWidget(split)
        if framed:
            self._workshop_frame(body)
        else:
            outer = QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.addWidget(body)
        self.part = None
        self._page_none()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(100)

    def _titlebar_actions(self, layout) -> None:  #vers 1
        """Titlebar: turn the view, fit the board."""
        layout.addWidget(self._tb_button(lambda s, c: _turn_icon(s, c, -1), "", "Turn the view 90 degrees anticlockwise ( [ )",
                                         lambda: self.canvas.turn(-90)))
        layout.addWidget(self._tb_button(lambda s, c: _turn_icon(s, c, 1), "", "Turn the view 90 degrees clockwise ( ] )",
                                         lambda: self.canvas.turn(90)))
        layout.addWidget(self._tb_button(lambda s, c: _fit_icon(s, c), "", "Fit the board in the view (double-click it)",
                                         self.canvas.fit))

    def _titlebar_menu(self, menu) -> None:  #vers 1
        """The Menu drop-down: the view, the trace, export, credits, App Settings."""
        menu.addAction("Turn left 90\u00b0\t[", lambda: self.canvas.turn(-90))
        menu.addAction("Turn right 90\u00b0\t]", lambda: self.canvas.turn(90))
        menu.addAction("Fit the board", self.canvas.fit)
        menu.addSeparator()
        menu.addAction("Clear the trace\tEsc", lambda: (self.canvas.light(()), self._page_none()))
        menu.addAction("Export SVG ...", self._export_svg)
        menu.addAction("Credits and licences ...", self._show_about)
        menu.addSeparator()
        menu.addAction("App Settings ...", self._launch_theme_settings)
        menu.addSeparator()
        menu.addAction("Close", self.close)

    def _show_about(self) -> None:  #vers 1
        """Where this board's layout comes from, who drew it, and its licence."""
        from PyQt6.QtWidgets import QMessageBox
        try:
            from apps.board import sources
            text = sources.credits_markdown()
        except Exception as e:
            text = f"Board credits could not be read: {e}"
        box = QMessageBox(self)
        box.setWindowTitle("Board credits and licences")
        box.setTextFormat(Qt.TextFormat.MarkdownText)
        box.setText((self.note + "\n\n" if self.note else "") + text)
        box.exec()

    def _colour_panel(self, sl) -> None:  #vers 1
        """Signal colours: an overlay on the real board, one switch per kind of signal."""
        from PyQt6.QtWidgets import QGridLayout, QGroupBox
        box = QGroupBox("Signal colours (overlay)")
        box.setCheckable(True)
        box.setChecked(False)
        box.setToolTip("Colour every trace and pin by what it carries, over the board as it is")
        grid = QGridLayout(box)
        grid.setContentsMargins(6, 2, 6, 2)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(0)
        counts = {}
        for n, c in pcb_render.net_classes(self.b).items():
            counts[c[0]] = counts.get(c[0], 0) + 1
        self.cls_boxes = {}
        for i, (name, colour, _) in enumerate(pcb_render.SIGNAL_CLASSES):
            cb = QCheckBox(f"{name} ({counts.get(name, 0)})")
            cb.setChecked(True)
            cb.setStyleSheet(f"QCheckBox::indicator:checked {{ background: {colour}; border: 1px solid #888; }}")
            cb.toggled.connect(lambda on: self._colours())
            grid.addWidget(cb, i // 2, i % 2)
            self.cls_boxes[name] = cb
        box.toggled.connect(lambda on: self._colours())
        self.colour_box = box
        sl.addWidget(box)

    def _colours(self) -> None:  #vers 1
        on = self.colour_box.isChecked()
        self.canvas.colours = frozenset(n for n, cb in self.cls_boxes.items() if cb.isChecked()) if on else frozenset()
        self.canvas._render()

    def _export_svg(self) -> None:  #vers 1
        """The whole board as an SVG: copper, pours, pads, parts and markings as shapes."""
        from PyQt6.QtCore import QSize
        from PyQt6.QtSvg import QSvgGenerator
        from PyQt6.QtWidgets import QFileDialog
        name = self.windowTitle()[8:].replace(" ", "_").replace("/", "_") or "board"
        path, _ = QFileDialog.getSaveFileName(self, "Export board as SVG", str(Path.home() / f"{name}.svg"), "SVG (*.svg)")
        if path:
            export_svg(self.b, path, self.canvas.lit, tuple(self.canvas.layers))

    def _flip(self, on: bool) -> None:  #vers 2
        c = self.canvas
        mid = QPointF(c.width() / 2, c.height() / 2)
        x, y = c.to_mm(mid)                         # keep the same part of the board under the middle of the view
        c.bottom, c.boxes = on, {}
        c.place(x, y, mid)
        c._render()

    def _layer(self, name: str, on: bool) -> None:  #vers 1
        (self.canvas.layers.add if on else self.canvas.layers.discard)(name)
        self.canvas._render()

    def _page_none(self) -> None:  #vers 1
        self.part = None
        self.icon.clear()
        n_t, n_v, n_p = len(self.b["tracks"]), len(self.b["vias"]), len(self.b["footprints"])
        self.head.setText(f"<b style='font-size:15px'>{html.escape(self.windowTitle()[8:])}</b>")
        layers = len(self.b["layers"]) or 2
        self.about.setText((f"{html.escape(self.note)}<br><br>" if self.note else "") +
                           f"{layers} copper layers, {n_t} track segments, {n_v} vias, {n_p} parts, {len(self.b['nets'])} nets. "
                           "Click a part for its page, or a pad to light its whole signal. Wheel zooms, drag moves, "
                           "double click fits the board.")
        self.table.setText("")

    def _pins(self, fp) -> str:  #vers 2
        rows = []
        lv = self.canvas.levels if self.canvas.live else {}
        for pd in sorted(fp["pads"], key=lambda q: (len(q["num"]), q["num"])):
            net = self.b["nets"].get(pd["net"], "")
            level = lv.get(pd["net"])
            mark = "" if level is None else ("<span style='color:#e03020'><b>H</b></span>" if level else "<span style='color:#2060e0'><b>L</b></span>")
            rows.append(f"<tr><td>{html.escape(pd['num'])}&nbsp;</td><td>{mark}&nbsp;</td><td>{html.escape(net or '(not connected)')}</td></tr>")
        return "<b>Pins</b><table style='font-family:monospace'>" + "".join(rows) + "</table>"

    def _page_part(self, ref: str) -> None:  #vers 1
        fp = self.fps.get(ref)
        if not fp:
            return
        self.part = ref
        cid = pcb_render.chip_for(fp["value"])
        k = parts.kind_of(ref)
        if cid:
            c = chip(cid).CHIP
            if cid == "cia_a" and any(pd["num"] == "33" and self.b["nets"].get(pd["net"], "").lstrip("/") == "D8" for pd in fp["pads"]):
                c = chip("cia_b").CHIP
            self.icon.setPixmap(packages.icon(c["package"], "", 64))
            self.head.setText(f"<b style='font-size:15px'>{html.escape(ref)} · {html.escape(c['name'])}</b> &nbsp; {html.escape(c['role'])}<br>"
                              f"{html.escape(fp['value'])} · {html.escape(c['part'])}")
            self.about.setText(f"{html.escape(c['about'])}<br><br><i>Emulated in {html.escape(c['code'])}</i>")
        else:
            extra = ""
            if k == "R" and parts.bands(fp["value"]):
                names = ["black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white"]
                cols = parts.bands(fp["value"])
                lookup = {(c.red(), c.green(), c.blue()): n for c, n in zip(parts.BAND, names)}
                lookup[(parts.GOLD.red(), parts.GOLD.green(), parts.GOLD.blue())] = "gold"
                lookup[(parts.SILVER.red(), parts.SILVER.green(), parts.SILVER.blue())] = "silver"
                extra = "<br>Bands: " + ", ".join(lookup.get((c.red(), c.green(), c.blue()), "?") for c in cols)
            self.icon.clear()
            self.head.setText(f"<b style='font-size:15px'>{html.escape(ref)}</b> &nbsp; {KINDS.get(k, 'Part')}<br>{html.escape(fp['value'])}")
            self.about.setText(f"A {KINDS.get(k, 'part').lower()}: {ABOUT.get(k, '')}{extra}")
        self._refresh()

    def _page_net(self, net: int, ref: str = "", num: str = "", add: bool = False) -> None:  #vers 2
        """Trace a net from a pin: light it on the board and list every pin it reaches (click one to go there)."""
        self.canvas.light({net}, (ref, num) if ref else None, add)
        if net not in self.canvas.trace:            # shift-clicked off again: show the last net still traced
            if not self.canvas.trace:
                self._page_none()
                return
            net, ref, num = self.canvas.trace[-1], "", ""
        name = self.b["nets"].get(net, "") or f"net {net}"
        self.part = None
        col = pcb_render.TRACE[self.canvas.trace.index(net) % len(pcb_render.TRACE)].name()
        members = [(fp["ref"], pd["num"], fp["value"]) for fp in self.b["footprints"] for pd in fp["pads"] if pd["net"] == net]
        length = sum(math.hypot(t[1][0] - t[0][0], t[1][1] - t[0][1]) for t in self.b["tracks"] if t[4] == net)
        layers = sorted({t[3] for t in self.b["tracks"] if t[4] == net})
        vias = sum(1 for v in self.b["vias"] if v[3] == net)
        self.icon.clear()
        others = len(self.canvas.trace) - 1
        self.head.setText(f"<b style='font-size:15px; color:{col}'>&#9632; {html.escape(name)}</b>"
                          + (f"<br>from {html.escape(ref)} pin {html.escape(num)}" if ref else "")
                          + (f"<br>tracing {others} more net{'s' if others > 1 else ''} as well" if others > 0 else ""))
        plane = any(z[1] == net for z in self.b["zones"])
        where = ", ".join({"F.Cu": "top", "B.Cu": "bottom", "In1.Cu": "inner 1", "In2.Cu": "inner 2"}.get(l, l) for l in layers)
        self.about.setText(f"{len(members)} pins, {length:.0f} mm of track" + (f" on the {where} layer{'s' if len(layers) > 1 else ''}" if layers else "")
                           + (f", {vias} via{'s' if vias != 1 else ''}" if vias else "")
                           + (", and a copper pour (a plane)" if plane else "") + ". Dashed lines run under the board."
                           " Click a pin below to go to it, shift-click a pin on the board to trace another net too.")
        rows = "".join(f"<tr><td><a href='pin:{html.escape(r)}:{html.escape(n)}' style='color:{col}'>{html.escape(r)}</a>&nbsp;</td>"
                       f"<td>pin {html.escape(n)}&nbsp;</td><td>{html.escape(v)}</td></tr>" for r, n, v in sorted(members, key=lambda m: (m[0], m[1].zfill(4))))
        self.table.setText("<b>Joins</b><table style='font-family:monospace'>" + rows + "</table>")

    def _goto(self, link: str) -> None:  #vers 1
        """A pin in the net's list: bring it to the middle of the view."""
        _, ref, num = link.split(":", 2)
        fp = self.fps.get(ref) if hasattr(self, "fps") else next((f for f in self.b["footprints"] if f["ref"] == ref), None)
        pd = next((q for q in (fp or {}).get("pads", ()) if q["num"] == num), None)
        if pd:
            self.canvas.origin = (ref, num)
            self.canvas.centre_on(pd["x"], pd["y"], 6.0)

    def _find(self) -> None:  #vers 1
        q = self.find.text().strip()
        if not q:
            return
        if q.upper() in (r.upper() for r in self.fps):
            ref = next(r for r in self.fps if r.upper() == q.upper())
            fp = self.fps[ref]
            self.canvas.sel = ref
            self.canvas.zoom = max(self.canvas.zoom, 6.0)
            x0, y0, _, _ = self.b["box"]
            self.canvas.ox = self.canvas.width() / 2 - (fp["x"] - x0) * self.canvas.zoom
            self.canvas.oy = self.canvas.height() / 2 - (fp["y"] - y0) * self.canvas.zoom
            self.canvas._render()
            self._page_part(ref)
            return
        hits = [n for n, name in self.b["nets"].items() if name.lstrip("/").upper() == q.lstrip("/").upper()]
        hits = hits or [n for n, name in self.b["nets"].items() if name.upper().endswith("/" + q.upper())]
        if hits:
            self._page_net(hits[0])

    def _refresh(self) -> None:  #vers 1
        self.canvas.tick()
        if not self.part or self.m is None:
            if self.part:
                self.table.setText(self._pins(self.fps[self.part]))
            return
        fp = self.fps[self.part]
        cid = pcb_render.chip_for(fp["value"])
        rows = ""
        if cid:
            if cid == "cia_a" and any(pd["num"] == "33" and self.b["nets"].get(pd["net"], "").lstrip("/") == "D8" for pd in fp["pads"]):
                cid = "cia_b"
            try:
                regs = chip(cid).registers(self.m)
            except Exception as e:
                regs = [("", f"({e})")]
            busy = self.canvas.glow.get(self.part, 0.0)
            bar = "█" * round(busy * 20) + "·" * (20 - round(busy * 20))
            rows = (f"<b>Live</b><table style='font-family:monospace'><tr><td><b>Working</b></td><td><span style='color:#ff8c28'>{bar}</span> {busy * 100:3.0f}%</td></tr>"
                    + "".join(f"<tr><td valign='top'><b>{html.escape(n)}</b>&nbsp;&nbsp;</td><td>{html.escape(v)}</td></tr>" for n, v in regs)
                    + "</table><br>")
        self.table.setText(rows + self._pins(fp))


def _turn_icon(size: int, colour: str, way: int):  #vers 1
    """A curved arrow for turning the view: way -1 anticlockwise, +1 clockwise."""
    from PyQt6.QtGui import QIcon, QPainterPath, QPixmap
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(colour), max(1.5, size / 11))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    m = size * 0.2
    r = QRectF(m, m, size - 2 * m, size - 2 * m)
    p.drawArc(r, 90 * 16, way * -270 * 16)          # three quarters round, from the top
    tip = QPointF(size / 2, m)
    d = size * 0.17
    p.drawLine(tip, tip + QPointF(-way * d, -d))
    p.drawLine(tip, tip + QPointF(-way * d, d))
    p.end()
    return QIcon(pm)


def _fit_icon(size: int, colour: str):  #vers 1
    """Four corners: fit the board in the view."""
    from PyQt6.QtGui import QIcon, QPixmap
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(colour), max(1.5, size / 11)))
    m, k = size * 0.18, size * 0.28
    for x, y, dx, dy in ((m, m, 1, 1), (size - m, m, -1, 1), (m, size - m, 1, -1), (size - m, size - m, -1, -1)):
        p.drawLine(QPointF(x, y), QPointF(x + dx * k, y))
        p.drawLine(QPointF(x, y), QPointF(x, y + dy * k))
    p.end()
    return QIcon(pm)
