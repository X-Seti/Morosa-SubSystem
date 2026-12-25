#this belongs in apps/gui/board_view.py - Version: 4
# X-Seti - December 24 2026 - Morosa - Board view: the running machine's chips on its board, lit by their work.

"""
A window beside the machine: its motherboard with each chip drawn to scale in its package, the buses
between them, and a glow on every chip as hard as it is working. Click a chip for what it does and
its live registers. Ctrl+F11 in the machine window opens it.

Edit layout: drag chips to move them (0.5 mm steps), R or a right click turns the chosen chip a
quarter turn. Save keeps the layout in ~/.config/Morosa/boards/<board>.json, over the board file.
"""

##Methods list -
##class BoardCanvas: -
# __init__
# chip_at
# mousePressEvent
# paintEvent
# tick
##class BoardWindow: -
# __init__
# closeEvent
# select
# _refresh
##functions -
# board_for

import copy
import html
import importlib
import json
import pkgutil
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget

from apps.board import boards, packages
from apps.board.chips import chip
from apps.methods.config import CONFIG
from apps.gui.workshop_window import WorkshopWindowMixin

LAYOUTS = CONFIG.parent / "boards"                # edited layouts, one JSON file per board

PCB = QColor(24, 92, 52)
KEY_H = 26                                          # pixels under the board for its name and the bus key
PCB_EDGE = QColor(14, 60, 32)


def board_for(preset: str):  #vers 2
    """The BOARD dict drawn for a machine preset (with any saved layout over it), or None."""
    for info in pkgutil.iter_modules(boards.__path__):
        mod = importlib.import_module(f"apps.board.boards.{info.name}")
        b = getattr(mod, "BOARD", None)
        if b and preset in b.get("presets", ()):
            b = copy.deepcopy(b)
            b["file"] = info.name
            saved = load_layout(info.name)
            b["chips"] = [(k, c, *saved.get(k, (x, y, r)), lab, rest[0] if rest else {})
                          for k, c, x, y, r, lab, *rest in b["chips"]]
            return b
    return None


def real_board(preset: str):  #vers 1
    """The real (KiCad) board for a machine, as {'path', 'title', 'netlist', 'parts', 'note'}, or None:
    your own from the config ("kicad_boards": {"A500+": "/path/board.kicad_pcb"}), then one shipped with
    Morosa, then one downloaded by the board browser or morosa-run --get-boards."""
    try:
        from apps.methods import config
        own = config._load().get("kicad_boards", {}).get(preset)
    except Exception:
        own = None
    if own and Path(own).is_file():
        return {"path": own, "title": f"{preset} ({Path(own).name})", "note": "Your own board file."}
    b = board_for(preset)
    if b and b.get("kicad"):
        path = Path(boards.__path__[0]).parent / b["kicad"]
        if path.is_file():
            from apps.board import sources
            src = sources.SHIPPED[0]
            return {"path": str(path), "title": f"{b['name']} - real board",
                    "note": f"{src['about']} By {src['by']}, github.com/{src['repo']}. Licence: {sources.licence_text(src)}."}
    from apps.board import sources
    for src in sources.SOURCES:
        if preset in src["presets"] and sources.have(src):
            return {"path": str(sources.local_path(src)), "title": src["title"],
                    "netlist": str(sources.local_path(src, "netlist")) if "netlist" in src else "",
                    "parts": str(sources.local_path(src, "parts")) if "parts" in src else "",
                    "note": f"{src['about']} By {src['by']}, github.com/{src['repo']}. Licence: {sources.licence_text(src)}."}
    return None


def kicad_for(preset: str):  #vers 2
    """(path, title) of the real board for a machine, or (None, '')."""
    r = real_board(preset)
    return (r["path"], r["title"]) if r else (None, "")


def load_layout(name: str) -> dict:  #vers 1
    """{chip key: (x, y, rotation)} saved for a board, or {}."""
    try:
        return {k: tuple(v) for k, v in json.loads((LAYOUTS / f"{name}.json").read_text()).get("chips", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def chip_info(entry) -> dict:  #vers 1
    """A placed chip's details: its chip file's CHIP with the board's own part / package over it."""
    return {**chip(entry[1]).CHIP, **entry[6]}


def save_layout(board: dict) -> str:  #vers 1
    """Keep the board's current chip positions; returns the file written."""
    LAYOUTS.mkdir(parents=True, exist_ok=True)
    path = LAYOUTS / f"{board['file']}.json"
    path.write_text(json.dumps({"board": board["name"], "chips": {k: [x, y, r] for k, _, x, y, r, *_ in board["chips"]}}, indent=1))
    return str(path)


class BoardCanvas(QWidget):
    """The board itself."""

    def __init__(self, machine, board, on_pick):  #vers 1
        super().__init__()
        self.m, self.b, self.on_pick = machine, board, on_pick
        self.glow = {key: 0.0 for key, *_ in board["chips"]}
        self.boxes = {}
        self.sel = None
        self.phase = 0.0
        self.editing = False
        self.drag = None                                # (key, grab offset x, y in mm)
        self.changed = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(560, 380)
        self.setMouseTracking(True)

    def tick(self) -> None:  #vers 2
        for key, cid, *_ in self.b["chips"] if self.m is not None else ():
            try:
                v = float(chip(cid).activity(self.m))
            except Exception:
                v = 0.0
            self.glow[key] = self.glow[key] * 0.6 + max(0.0, min(1.0, v)) * 0.4
        self.phase = (self.phase + 1.5) % 1000
        self.update()

    def _layout(self):  #vers 1
        bw, bh = self.b["size"]
        s = min((self.width() - 20) / bw, (self.height() - 20 - KEY_H) / bh)   # the key goes under the board
        ox, oy = (self.width() - bw * s) / 2, (self.height() - KEY_H - bh * s) / 2
        return s, ox, oy

    def paintEvent(self, e) -> None:  #vers 1
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(30, 30, 32))
        s, ox, oy = self._layout()
        bw, bh = self.b["size"]
        p.setPen(QPen(PCB_EDGE, 3))
        p.setBrush(PCB)
        p.drawRoundedRect(QRectF(ox, oy, bw * s, bh * s), 4 * s, 4 * s)
        at = {key: (ox + x * s, oy + y * s) for key, _, x, y, *_ in self.b["chips"]}
        for name, colour, keys in self.b["buses"]:     # traces: under the chips, moving while in use
            head = keys[0]
            for k in keys[1:]:
                if head not in at or k not in at:
                    continue
                busy = max(self.glow.get(head, 0), self.glow.get(k, 0))
                (x0, y0), (x1, y1) = at[head], at[k]
                path = QPainterPath(QPointF(x0, y0))
                path.lineTo(QPointF(x1, y0))
                path.lineTo(QPointF(x1, y1))
                c = QColor(colour)
                c.setAlpha(110 + int(140 * busy))
                pen = QPen(c, max(1.5, 0.9 * s))
                if busy > 0.05:
                    pen.setStyle(Qt.PenStyle.DashLine)
                    pen.setDashOffset(-self.phase * (0.5 + busy))
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
        p.setPen(QPen(QColor(120, 130, 120), 1))           # connectors, slots and ports
        f = QFont("sans")
        f.setPixelSize(max(8, int(2.4 * s)))
        p.setFont(f)
        for label, x, y, w, h in self.b.get("connectors", ()):
            r = QRectF(ox + x * s, oy + y * s, w * s, h * s)
            p.setBrush(QColor(52, 56, 52))
            p.setPen(QPen(QColor(120, 130, 120), 1))
            p.drawRect(r)
            p.setPen(QColor(170, 185, 170))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, label)
        self.boxes = {}
        for entry in self.b["chips"]:
            key, cid, x, y, rot, label = entry[:6]
            c = chip_info(entry)
            cx, cy = at[key]
            box = packages.draw(p, c["package"], cx, cy, s, rot, label or c["name"],
                                c["part"], self.glow[key], key == self.sel)
            self.boxes[key] = box
        p.setPen(QColor(200, 220, 200))
        f = QFont("sans")
        f.setPixelSize(12)
        p.setFont(f)
        f.setPixelSize(12)
        p.setFont(f)
        y = oy + bh * s + 8                             # under the board: its name, then the key to the buses
        p.drawText(QRectF(ox, y, bw * s, 16), Qt.AlignmentFlag.AlignLeft, f"{self.b['name']}  ·  {self.b.get('note', '')}")
        x = ox + bw * s
        f.setPixelSize(11)
        p.setFont(f)
        for name, colour, _ in reversed(self.b["buses"]):
            label = name.split(":")[0]
            tw = p.fontMetrics().horizontalAdvance(label)
            x -= tw + 34
            p.setPen(QPen(QColor(colour), 3))
            p.drawLine(QPointF(x, y + 8), QPointF(x + 22, y + 8))
            p.setPen(QColor(220, 230, 220))
            p.drawText(QRectF(x + 26, y, tw + 4, 16), Qt.AlignmentFlag.AlignLeft, label)
        p.end()

    def chip_at(self, pos):  #vers 1
        for key, box in self.boxes.items():
            if box.adjusted(-3, -3, 3, 3).contains(QPointF(pos)):
                return key
        return None

    def _mm(self, pos):  #vers 1
        s, ox, oy = self._layout()
        return (pos.x() - ox) / s, (pos.y() - oy) / s

    def _place(self, key, x=None, y=None, turn=0):  #vers 1
        chips = self.b["chips"]
        for i, (k, c, cx, cy, r, lab, opts) in enumerate(chips):
            if k == key:
                bw, bh = self.b["size"]
                nx = cx if x is None else max(0.0, min(bw, round(x * 2) / 2))
                ny = cy if y is None else max(0.0, min(bh, round(y * 2) / 2))
                chips[i] = (k, c, nx, ny, (r + turn) % 360, lab, opts)
                self.changed = True
                self.update()
                return

    def mousePressEvent(self, e) -> None:  #vers 2
        key = self.chip_at(e.position())
        if key:
            self.sel = key
            self.on_pick(key)
            if self.editing and e.button() == Qt.MouseButton.RightButton:
                self._place(key, turn=90)
            elif self.editing:
                mx, my = self._mm(e.position())
                cx, cy = next((x, y) for k, _, x, y, *_ in self.b["chips"] if k == key)
                self.drag = (key, mx - cx, my - cy)
            self.update()

    def mouseReleaseEvent(self, e) -> None:  #vers 1
        self.drag = None

    def keyPressEvent(self, e) -> None:  #vers 1
        if self.editing and self.sel and e.key() == Qt.Key.Key_R:
            self._place(self.sel, turn=90)
        else:
            super().keyPressEvent(e)

    def mouseMoveEvent(self, e) -> None:  #vers 2
        if self.drag:
            key, dx, dy = self.drag
            mx, my = self._mm(e.position())
            self._place(key, mx - dx, my - dy)
            return
        key = self.chip_at(e.position())
        self.setCursor((Qt.CursorShape.OpenHandCursor if self.editing else Qt.CursorShape.PointingHandCursor) if key else Qt.CursorShape.ArrowCursor)
        if key:
            c = chip_info(next(e for e in self.b["chips"] if e[0] == key))
            self.setToolTip(f"{c['name']} - {c['role']} ({c['package']})")


class BoardWindow(WorkshopWindowMixin, QWidget):
    """The board on the left, the chosen chip's page on the right. On its own it has the workshop frame;
    inside the board browser it is a plain page."""

    def __init__(self, machine, preset: str, framed: bool = True):  #vers 2
        super().__init__()
        self.m = machine
        self.b = board_for(preset)
        title = f"Board - {self.b['name'] if self.b else preset}"
        if framed:
            self._workshop_init(title)
        else:
            self.standalone_mode = False
        self.setWindowTitle(title)
        self.resize(1180, 640)
        body = QWidget()
        lo = QHBoxLayout(body)
        lo.setContentsMargins(0, 0, 0, 0)
        if framed:
            self._workshop_frame(body)
        else:
            outer = QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.addWidget(body)
        if self.b is None:
            lo.addWidget(QLabel(f"  No board drawing for the {preset} yet."))
            return
        split = QSplitter()
        self.canvas = BoardCanvas(machine, self.b, self.select)
        split.addWidget(self.canvas)
        side = QWidget()
        sl = QVBoxLayout(side)
        self.icon = QLabel()
        self.head = QLabel()
        self.head.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.icon)
        top.addWidget(self.head, 1)
        sl.addLayout(top)
        tools = QHBoxLayout()
        self.edit = QCheckBox("Edit layout")
        self.edit.setToolTip("Drag chips to move them; R or right click turns the chosen one")
        self.edit.toggled.connect(self._editing)
        self.save = QPushButton("Save layout")
        self.save.setEnabled(False)
        self.save.clicked.connect(self._save)
        self.saved = QLabel()
        tools.addWidget(self.edit)
        tools.addWidget(self.save)
        tools.addWidget(self.saved, 1)
        sl.addLayout(tools)
        self.about = QLabel("Click a chip to see what it does and what it is doing.")
        self.about.setWordWrap(True)
        sl.addWidget(self.about)
        self.regs = QLabel()
        self.regs.setTextFormat(Qt.TextFormat.RichText)
        self.regs.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.regs.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        scroll = QScrollArea()
        scroll.setWidget(self.regs)
        scroll.setWidgetResizable(True)
        sl.addWidget(scroll, 1)
        split.addWidget(side)
        split.setSizes([800, 380])
        lo.addWidget(split)
        self.key = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(100)

    def _editing(self, on: bool) -> None:  #vers 1
        self.canvas.editing = on
        self.saved.setText("Drag to move, R to turn" if on else "")

    def _save(self) -> None:  #vers 1
        try:
            from pathlib import Path
            self.saved.setText("Saved: " + save_layout(self.b).replace(str(Path.home()), "~"))
            self.canvas.changed = False
        except OSError as e:
            self.saved.setText(f"Couldn't save: {e}")

    def select(self, key: str) -> None:  #vers 1
        self.key = key
        c = chip_info(next(e for e in self.b["chips"] if e[0] == key))
        self.icon.setPixmap(packages.icon(c["package"], "", 64))
        self.head.setText(f"<b style='font-size:15px'>{html.escape(c['name'])}</b> &nbsp; {html.escape(c['role'])}<br>"
                          f"{html.escape(c['part'])}{' · ' + html.escape(c['maker']) if c['maker'] else ''}<br>"
                          f"{html.escape(c['package'])}")
        check = "<br><br><b style='color:#c06000'>To check:</b> this chip's part number or package on this board is not yet confirmed." if c.get("check") else ""
        self.about.setText(f"{html.escape(c['about'])}<br><br><i>Emulated in {html.escape(c['code'])}</i>{check}")
        self._refresh()

    def _refresh(self) -> None:  #vers 2
        self.canvas.tick()
        self.save.setEnabled(self.canvas.changed)
        if not self.key:
            return
        cid = dict((k, c) for k, c, *_ in self.b["chips"])[self.key]
        if self.m is None:
            rows = [("", "No machine running: its registers show when one is (morosa-run --board DISK, or Ctrl+F11 in a machine window).")]
        else:
            try:
                rows = chip(cid).registers(self.m)
            except Exception as e:                     # a register that can't be read just now
                rows = [("", f"({e})")]
        busy = self.canvas.glow.get(self.key, 0.0)
        bar = "█" * round(busy * 20) + "·" * (20 - round(busy * 20))
        out = [f"<tr><td><b>Working</b></td><td><span style='color:#ff8c28'>{bar}</span> {busy * 100:3.0f}%</td></tr>"]
        out += [f"<tr><td valign='top'><b>{html.escape(n)}</b>&nbsp;&nbsp;</td><td>{html.escape(v)}</td></tr>" for n, v in rows]
        self.regs.setText("<table style='font-family:monospace'>" + "".join(out) + "</table>")

    def closeEvent(self, e) -> None:  #vers 1
        if hasattr(self, "timer"):
            self.timer.stop()
        super().closeEvent(e)
