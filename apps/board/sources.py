#this belongs in apps/board/sources.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Real Amiga boards published by others: where they are, under what
# terms, and fetching them to your own machine.

"""
Each SOURCE is a KiCad redraw of an Amiga board that its author publishes openly. Morosa itself ships
only the ones it may pass on (the CC0 Amiga 2000); the others are downloaded from their own
repositories, into ~/.local/share/Morosa/boards/<key>/, when you ask (Board browser, or
morosa-run --get-boards). Nothing is uploaded or changed.

Boards without net names in their KiCad file get them from the PADS netlist published beside it, and
part names from its schematic export (the A4000), so every pad has its signal.
"""

##Methods list -
# board_dir
# local_path
# have
# fetch
# fetch_all

import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/{repo}/HEAD/{path}"

SOURCES = [
    {"key": "raemixx500", "presets": ("A500+", "A500"), "title": "Amiga 500+ rev 8A.1 (Rämixx500)",
     "repo": "SukkoPera/Raemixx500", "pcb": "Raemixx500.kicad_pcb",
     "licence": "CC BY-NC-SA 4.0 (non-commercial)", "by": "SukkoPera",
     "about": "KiCad remake of the A500+ rev 8A.1 mainboard (the board of late A500s too), routed close to the "
              "original layout: schematics drawn from scratch, then the board routed after the original."},
    {"key": "reamiga3000", "presets": ("A3000",), "title": "Amiga 3000 (ReAmiga 3000)",
     "repo": "iansbremner/ReAmiga-3000---KiCAD", "pcb": "A3000.kicad_pcb",
     "licence": "not stated by the author (view only)", "by": "iansbremner",
     "about": "KiCad redraw of the Amiga 3000 mainboard, four copper layers."},
    {"key": "a4000revb", "presets": ("A4000", "A4000D"), "title": "Amiga 4000 rev B (replica)",
     "repo": "Acill/A4000RevB", "pcb": "Kicad/A4k-Replica-Acill.kicad_pcb",
     "netlist": "Netlist/a4k-1x.asc", "parts": "ASCII/A4000-Replica-Schematics-Acill.txt",
     "licence": "GPL-3.0", "by": "Paul Rezendes (Acill) and the Amiga community",
     "about": "The A4000 rev B replica, translated from the original PADS database: four copper layers. The "
              "KiCad file has no net names; Morosa takes them from the PADS netlist and the part names from "
              "the schematic export published with it."},
    {"key": "a600reborn", "presets": ("A600",), "title": "Amiga 600 (A600Reborn, new layout)",
     "repo": "istedman/A600Reborn", "pcb": "A600_Svideo_Working/KiCAD/Amiga600.kicad_pcb",
     "licence": "not stated by the author (view only)", "by": "istedman",
     "about": "The A600 schematics recaptured in KiCad and a new board laid out from them (S-video in place of "
              "the RF modulator). Same circuit, not Commodore's layout."},
]


def board_dir() -> Path:  #vers 1
    return Path.home() / ".local" / "share" / "Morosa" / "boards"


def local_path(src: dict, what: str = "pcb") -> Path:  #vers 1
    """Where a source's file is (or will be) kept."""
    return board_dir() / src["key"] / Path(src[what]).name


def have(src: dict) -> bool:  #vers 1
    return local_path(src).is_file()


def fetch(src: dict, progress=None) -> Path:  #vers 1
    """Download a source's board (and its netlist and parts list, if it has them). Returns the board path."""
    out = board_dir() / src["key"]
    out.mkdir(parents=True, exist_ok=True)
    for what in ("pcb", "netlist", "parts"):
        if what not in src:
            continue
        url = RAW.format(repo=src["repo"], path=urllib.request.quote(src[what]))
        dest = local_path(src, what)
        if progress:
            progress(f"Downloading {src['title']}: {Path(src[what]).name}")
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            while True:
                block = r.read(1 << 16)
                if not block:
                    break
                f.write(block)
        tmp.replace(dest)
    (out / "SOURCE.txt").write_text(f"{src['title']}\nFrom https://github.com/{src['repo']}\nBy {src['by']}\n"
                                   f"Licence: {src['licence']}\n\n{src['about']}\n")
    return local_path(src)


def fetch_all(progress=print) -> list:  #vers 1
    """Download every source not already here; returns [(title, path or error)]."""
    done = []
    for src in SOURCES:
        try:
            done.append((src["title"], str(local_path(src) if have(src) else fetch(src, progress))))
        except Exception as e:                       # no network, moved file: say so, carry on
            done.append((src["title"], f"failed: {e}"))
    return done
