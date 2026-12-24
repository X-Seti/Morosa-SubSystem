#this belongs in apps/gui/board_browser.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Board browser: every board Morosa can show, without a machine running.

"""
morosa-run --board opens this: the list of boards on the left (each Amiga's template, and the real
KiCad boards: the ones shipped with Morosa and your own from "kicad_boards" in the config), the chosen
board on the right. With no machine running the chips don't glow and registers aren't read; everything
else works: chip pages, pins, nets, finding signals, editing a template's layout.
"""

##Methods list -
##class BoardBrowser: -
# __init__
# _show
##functions -
# entries
# run

import importlib
import pkgutil
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from apps.board import boards

ORDER = ("A1000", "A500", "A500+", "A2000", "A600", "A3000", "A1200", "A4000", "CD32", "CDTV")


def entries() -> list:  #vers 1
    """[(label, kind, preset, path)]: kind 'real' (a KiCad board) or 'template'."""
    out, found = [], {}
    for info in pkgutil.iter_modules(boards.__path__):
        b = getattr(importlib.import_module(f"apps.board.boards.{info.name}"), "BOARD", None)
        if b:
            found[b["presets"][0]] = b
    try:
        from apps.methods import config
        own = config._load().get("kicad_boards", {})
    except Exception:
        own = {}
    for preset in sorted(found, key=lambda k: ORDER.index(k) if k in ORDER else 99):
        b = found[preset]
        path = own.get(preset)
        if path and Path(path).is_file():
            out.append((f"{b['name']} - real board ({Path(path).name})", "real", preset, path))
        elif b.get("kicad"):
            ship = Path(boards.__path__[0]).parent / b["kicad"]
            if ship.is_file():
                out.append((f"{b['name']} - real board", "real", preset, str(ship)))
        out.append((f"{b['name']} - template", "template", preset, ""))
    for preset, path in own.items():                # boards of your own for machines without a template
        if preset not in found and Path(path).is_file():
            out.append((f"{preset} - real board ({Path(path).name})", "real", preset, path))
    return out


class BoardBrowser(QWidget):
    """The list of boards and the one chosen."""

    def __init__(self, machine=None, select: str = ""):  #vers 1
        super().__init__()
        self.m = machine
        self.setWindowTitle("Morosa - Boards")
        self.resize(1500, 900)
        lo = QHBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        split = QSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>Boards</b>"))
        self.list = QListWidget()
        self.items = entries()
        for label, kind, preset, path in self.items:
            it = QListWidgetItem(label)
            it.setToolTip(path or "Chips placed by hand: placement approximate, editable")
            self.list.addItem(it)
        self.list.currentRowChanged.connect(self._show)
        ll.addWidget(self.list, 1)
        hint = QLabel("Real boards: every trace, pour and part from a KiCad file. Templates: the chips and buses "
                      "drawn simply, placement editable. Start a machine with morosa-run --board DISK to see it live.")
        hint.setWordWrap(True)
        ll.addWidget(hint)
        split.addWidget(left)
        self.stack = QStackedWidget()
        split.addWidget(self.stack)
        split.setSizes([300, 1200])
        lo.addWidget(split)
        self.pages = {}
        row = 0
        want = select.upper().replace("AMIGA", "").strip()
        for i, (label, kind, preset, path) in enumerate(self.items):
            if want and (preset.upper() == want or want in label.upper()):
                row = i
                break
        self.list.setCurrentRow(row)

    def _show(self, row: int) -> None:  #vers 1
        if row < 0:
            return
        if row not in self.pages:
            label, kind, preset, path = self.items[row]
            if kind == "real":
                from apps.gui.pcb_view import PcbWindow
                page = PcbWindow(self.m, path, label)
            else:
                from apps.gui.board_view import BoardWindow
                page = BoardWindow(self.m, preset)
            self.pages[row] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(self.pages[row])


def run(select: str = "") -> int:  #vers 1
    """Open the browser on its own (no machine) and wait for it to close."""
    import sys
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    w = BoardBrowser(None, select)
    w.show()
    return app.exec()
