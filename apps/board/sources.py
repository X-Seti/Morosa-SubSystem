#this belongs in apps/board/sources.py - Version: 2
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
# credits_markdown
# board_dir
# local_path
# have
# fetch
# fetch_all

import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/{repo}/HEAD/{path}"

LICENCES = {"CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
            "CC BY-NC-SA 4.0": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
            "GPL-3.0": "https://www.gnu.org/licenses/gpl-3.0.html"}

# The board that ships inside Morosa (its licence lets anyone pass it on)
SHIPPED = [
    {"key": "amiga2000", "presets": ("A2000",), "title": "Amiga 2000 rev 6.2",
     "repo": "rhaamo/kicad-amiga2000", "file": "apps/board/kicad_boards/amiga2000.kicad_pcb.gz",
     "licence": "CC0 1.0", "licence_file": "apps/board/kicad_boards/LICENSE-amiga2000.txt", "by": "rhaamo",
     "about": "The A2000 rev 6.0 mainboard with the known 6.2 fixes, redrawn in KiCad: schematics and board. "
              "Its README lists where it differs from the original (an extra J3 header for OVR and INT2, "
              "footprints for the bodge parts, a keyboard footprint that also takes a MIDI socket)."},
]

SOURCES = [
    {"key": "raemixx500", "presets": ("A500+", "A500"), "title": "Amiga 500+ rev 8A.1 (Rämixx500)",
     "repo": "SukkoPera/Raemixx500", "pcb": "Raemixx500.kicad_pcb", "licence_file": "README.md",
     "licence": "CC BY-NC-SA 4.0", "by": "SukkoPera (Open Retro Works); tested by Edoardo Auteri",
     "about": "KiCad remake of the A500+ rev 8A.1 mainboard (the board of late A500s too), routed close to the "
              "original layout: schematics drawn from scratch, then the board routed after the original."},
    {"key": "reamiga3000", "presets": ("A3000",), "title": "Amiga 3000 (ReAmiga 3000)",
     "repo": "iansbremner/ReAmiga-3000---KiCAD", "pcb": "A3000.kicad_pcb",
     "licence": "", "by": "iansbremner",
     "about": "KiCad redraw of the Amiga 3000 mainboard, four copper layers."},
    {"key": "a4000revb", "presets": ("A4000", "A4000D"), "title": "Amiga 4000 rev B (replica)",
     "repo": "Acill/A4000RevB", "pcb": "Kicad/A4k-Replica-Acill.kicad_pcb",
     "netlist": "Netlist/a4k-1x.asc", "parts": "ASCII/A4000-Replica-Schematics-Acill.txt", "licence_file": "LICENSE",
     "licence": "GPL-3.0", "by": "Paul Rezendes (Acill), funded by the Amiga community",
     "about": "The A4000 rev B replica, translated from the original PADS database: four copper layers. The "
              "KiCad file has no net names; Morosa takes them from the PADS netlist and the part names from "
              "the schematic export published with it."},
    {"key": "a600reborn", "presets": ("A600",), "title": "Amiga 600 (A600Reborn, new layout)",
     "repo": "istedman/A600Reborn", "pcb": "A600_Svideo_Working/KiCAD/Amiga600.kicad_pcb",
     "licence": "", "by": "istedman",
     "about": "The A600 schematics recaptured in KiCad and a new board laid out from them (S-video in place of "
              "the RF modulator). Same circuit, not Commodore's layout."},
]


def licence_text(src: dict) -> str:  #vers 1
    """The licence as a reader should see it."""
    lic = src.get("licence") or ""
    if not lic:
        return "none stated by the author: all rights stay with the author; Morosa only downloads it for you to view"
    return f"{lic} ({LICENCES[lic]})" if lic in LICENCES else lic


def credits_markdown() -> str:  #vers 1
    """BOARDS.md and the board browser's credits page: every real board, its author, source and licence."""
    out = ["# Real Amiga boards in Morosa", "",
           "Morosa draws real Amiga mainboards from KiCad files that their authors redrew and published. "
           "They are their work. Morosa ships a board only when its licence lets anyone pass it on; the "
           "others it downloads from their authors' own repositories to your machine "
           "(~/.local/share/Morosa/boards) when you ask, with each author's licence and a SOURCE.txt beside "
           "the file. Morosa's own code is MIT; none of these boards are covered by Morosa's licence.", "",
           "| Machine | Board | By | Licence | In Morosa |", "|---|---|---|---|---|"]
    for src in SHIPPED + SOURCES:
        how = "ships with Morosa" if src in SHIPPED else "downloaded when you ask"
        lic = src.get("licence") or "none stated"
        out.append(f"| {', '.join(src['presets'])} | [{src['title']}](https://github.com/{src['repo']}) | "
                   f"{src['by']} | {lic} | {how} |")
    out.append("")
    for src in SHIPPED + SOURCES:
        out += [f"## {src['title']}", "", src["about"], "",
                f"- By: {src['by']}", f"- Source: https://github.com/{src['repo']}",
                f"- Licence: {licence_text(src)}"]
        if src.get("netlist"):
            out.append("- Net and part names: from the PADS netlist and schematic export in the same repository")
        out.append("")
    out += ["## Not available as open board files", "",
            "No openly licensed KiCad redraw was found for the Amiga 1000, 1200, CD32 or CDTV, so Morosa shows "
            "their templates (chips placed by hand). amigapcb.org holds the original board data of several "
            "Amigas but does not publish it under an open licence, so Morosa doesn't use it. If you have a "
            "KiCad file of one of these boards, add it in ~/.config/Morosa/morosa.json as "
            "\"kicad_boards\": {\"A1200\": \"/path/to/board.kicad_pcb\"}.", "",
            "## Other credits", "",
            "- Chip packages and markings are drawn by Morosa (apps/board/packages.py, parts.py); the look follows "
            "Keith's Visual-Retro-Emulator chip renders.",
            "- KiCad is GPL-3.0; its file format is read by Morosa's own reader (apps/board/kicad.py).", ""]
    return "\n".join(out)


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
    for what in ("pcb", "netlist", "parts", "licence_file"):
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
    write_source(src)
    return local_path(src)


def write_source(src: dict) -> None:  #vers 1
    """SOURCE.txt beside a downloaded board: who made it, where from, under what terms."""
    out = board_dir() / src["key"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "SOURCE.txt").write_text(f"{src['title']}\nFrom https://github.com/{src['repo']}\nBy {src['by']}\n"
                                   f"Licence: {licence_text(src)}\n\n{src['about']}\n\n"
                                   "Downloaded by Morosa for viewing on this machine. It is the author's work and "
                                   "stays under the author's terms; Morosa's licence doesn't cover it.\n")


def fetch_all(progress=print) -> list:  #vers 1
    """Download every source not already here; returns [(title, path or error)]."""
    done = []
    for src in SOURCES:
        try:
            if have(src):                            # already here: bring its credits and licence up to date
                if "licence_file" in src and not local_path(src, "licence_file").is_file():
                    fetch(src, progress)
                write_source(src)
                done.append((src["title"], str(local_path(src))))
            else:
                done.append((src["title"], str(fetch(src, progress))))
        except Exception as e:                       # no network, moved file: say so, carry on
            done.append((src["title"], f"failed: {e}"))
    return done
