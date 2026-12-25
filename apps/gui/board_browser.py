#this belongs in apps/gui/board_browser.py - Version: 4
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
from apps.gui.workshop_window import WorkshopWindowMixin

ORDER = ("A1000", "A500", "A500+", "A2000", "A600", "A3000", "A1200", "A4000", "CD32", "CDTV")


def entries() -> list:  #vers 2
    """[(label, kind, preset, key)]: kind 'real' (a KiCad board here), 'fetch' (one to download, key its
    source) or 'template'."""
    from apps.board import sources
    from apps.gui.board_view import real_board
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
        names = [preset] + [p for p in b["presets"][1:]]
        real = real_board(preset)
        if real:
            out.append((real["title"] if "real board" in real["title"] else f"{b['name']} - real board ({real['title']})", "real", preset, ""))
        else:
            for src in sources.SOURCES:
                if any(n in src["presets"] for n in names):
                    out.append((f"{b['name']} - real board, download ({src['title']})", "fetch", preset, src["key"]))
                    break
        out.append((f"{b['name']} - template", "template", preset, ""))
    for preset, path in own.items():                # boards of your own for machines without a template
        if preset not in found and Path(path).is_file():
            out.append((f"{preset} - real board ({Path(path).name})", "real", preset, ""))
    out.append(("Credits and licences", "credits", "", ""))
    return out


class BoardBrowser(WorkshopWindowMixin, QWidget):
    """The list of boards and the one chosen, in the workshop frame."""

    def __init__(self, machine=None, select: str = ""):  #vers 2
        super().__init__()
        self.m = machine
        self._workshop_init("Morosa - Boards")
        self.resize(1500, 900)
        body = QWidget()
        lo = QHBoxLayout(body)
        lo.setContentsMargins(0, 0, 0, 0)
        split = QSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(QLabel("<b>Boards</b>"))
        self.list = QListWidget()
        self.items = entries()
        for label, kind, preset, key in self.items:
            it = QListWidgetItem(label)
            it.setToolTip({"real": "Every trace, pour and part from a KiCad file",
                           "fetch": "Published by its author; Morosa downloads it to your machine when you ask",
                           "template": "Chips placed by hand: placement approximate, editable",
                           "credits": "Who made each real board, and under what licence"}[kind])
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
        self._workshop_frame(body)
        self.pages = {}
        row = 0
        want = select.upper().replace("AMIGA", "").strip()
        for i, (label, kind, preset, key) in enumerate(self.items):
            if want and (preset.upper() == want or want in label.upper()):
                row = i
                break
        self.list.setCurrentRow(row)

    def _show(self, row: int) -> None:  #vers 1
        if row < 0:
            return
        if row not in self.pages:
            label, kind, preset, key = self.items[row]
            if kind == "real":
                from apps.gui.board_view import real_board
                from apps.gui.pcb_view import PcbWindow
                r = real_board(preset)
                page = PcbWindow(self.m, r["path"], r["title"], r.get("netlist", ""), r.get("parts", ""), r.get("note", ""), framed=False)
            elif kind == "fetch":
                page = self._fetch_page(row, key)
            elif kind == "credits":
                page = _credits_page()
            else:
                from apps.gui.board_view import BoardWindow
                page = BoardWindow(self.m, preset, framed=False)
            self.pages[row] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(self.pages[row])

    def _fetch_page(self, row: int, key: str):  #vers 1
        from apps.board import sources
        src = next(s for s in sources.SOURCES if s["key"] == key)

        def go(btn, status):
            from PyQt6.QtWidgets import QApplication
            btn.setEnabled(False)
            try:
                sources.fetch(src, lambda t: (status.setText(t), QApplication.processEvents()))
            except Exception as e:
                status.setText(f"Couldn't download: {e}")
                btn.setEnabled(True)
                return
            label, kind, preset, _ = self.items[row]       # it is a real board now: show it in place
            self.items[row] = (src["title"] + " - real board", "real", preset, "")
            self.list.item(row).setText(self.items[row][0])
            old = self.pages.pop(row)
            self.stack.removeWidget(old)
            self._show(row)
        return _fetch_widget(src, go)


def _credits_page() -> QWidget:  #vers 1
    """Every real board's author, source and licence (the same text as BOARDS.md)."""
    from PyQt6.QtWidgets import QScrollArea, QTextBrowser
    from apps.board import sources
    view = QTextBrowser()
    view.setOpenExternalLinks(True)
    view.setMarkdown(sources.credits_markdown())
    return view


def _fetch_widget(src: dict, go) -> QWidget:  #vers 1
    from PyQt6.QtWidgets import QPushButton
    w = QWidget()
    lo = QVBoxLayout(w)
    lo.setContentsMargins(40, 40, 40, 40)
    from apps.board import sources
    head = QLabel(f"<h2>{src['title']}</h2><p>{src['about']}</p><p>By {src['by']} &nbsp;·&nbsp; "
                  f"github.com/{src['repo']}<br>Licence: {sources.licence_text(src)}</p>"
                  "<p>Morosa doesn't carry this board itself; it downloads the board file from its author's "
                  "repository to your machine (~/.local/share/Morosa/boards), once.</p>")
    head.setWordWrap(True)
    lo.addWidget(head)
    status = QLabel("")
    btn = QPushButton("Download and show this board")
    btn.clicked.connect(lambda: go(btn, status))
    lo.addWidget(btn)
    lo.addWidget(status)
    lo.addStretch(1)
    return w


def run(select: str = "") -> int:  #vers 1
    """Open the browser on its own (no machine) and wait for it to close."""
    import sys
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    w = BoardBrowser(None, select)
    w.show()
    return app.exec()
