# Real Amiga boards in Morosa

Morosa draws real Amiga mainboards from KiCad files that their authors redrew and published. They are their work. Morosa ships a board only when its licence lets anyone pass it on; the others it downloads from their authors' own repositories to your machine (~/.local/share/Morosa/boards) when you ask, with each author's licence and a SOURCE.txt beside the file. Morosa's own code is MIT; none of these boards are covered by Morosa's licence.

| Machine | Board | By | Licence | In Morosa |
|---|---|---|---|---|
| A2000 | [Amiga 2000 rev 6.2](https://github.com/rhaamo/kicad-amiga2000) | rhaamo | CC0 1.0 | ships with Morosa |
| A500+, A500 | [Amiga 500+ rev 8A.1 (Rämixx500)](https://github.com/SukkoPera/Raemixx500) | SukkoPera (Open Retro Works); tested by Edoardo Auteri | CC BY-NC-SA 4.0 | downloaded when you ask |
| A3000 | [Amiga 3000 (ReAmiga 3000)](https://github.com/iansbremner/ReAmiga-3000---KiCAD) | iansbremner | none stated | downloaded when you ask |
| A4000, A4000D | [Amiga 4000 rev B (replica)](https://github.com/Acill/A4000RevB) | Paul Rezendes (Acill), funded by the Amiga community | GPL-3.0 | downloaded when you ask |
| A600 | [Amiga 600 (A600Reborn, new layout)](https://github.com/istedman/A600Reborn) | istedman | none stated | downloaded when you ask |

## Amiga 2000 rev 6.2

The A2000 rev 6.0 mainboard with the known 6.2 fixes, redrawn in KiCad: schematics and board. Its README lists where it differs from the original (an extra J3 header for OVR and INT2, footprints for the bodge parts, a keyboard footprint that also takes a MIDI socket).

- By: rhaamo
- Source: https://github.com/rhaamo/kicad-amiga2000
- Licence: CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/)

## Amiga 500+ rev 8A.1 (Rämixx500)

KiCad remake of the A500+ rev 8A.1 mainboard (the board of late A500s too), routed close to the original layout: schematics drawn from scratch, then the board routed after the original.

- By: SukkoPera (Open Retro Works); tested by Edoardo Auteri
- Source: https://github.com/SukkoPera/Raemixx500
- Licence: CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/)

## Amiga 3000 (ReAmiga 3000)

KiCad redraw of the Amiga 3000 mainboard, four copper layers.

- By: iansbremner
- Source: https://github.com/iansbremner/ReAmiga-3000---KiCAD
- Licence: none stated by the author: all rights stay with the author; Morosa only downloads it for you to view

## Amiga 4000 rev B (replica)

The A4000 rev B replica, translated from the original PADS database: four copper layers. The KiCad file has no net names; Morosa takes them from the PADS netlist and the part names from the schematic export published with it.

- By: Paul Rezendes (Acill), funded by the Amiga community
- Source: https://github.com/Acill/A4000RevB
- Licence: GPL-3.0 (https://www.gnu.org/licenses/gpl-3.0.html)
- Net and part names: from the PADS netlist and schematic export in the same repository

## Amiga 600 (A600Reborn, new layout)

The A600 schematics recaptured in KiCad and a new board laid out from them (S-video in place of the RF modulator). Same circuit, not Commodore's layout.

- By: istedman
- Source: https://github.com/istedman/A600Reborn
- Licence: none stated by the author: all rights stay with the author; Morosa only downloads it for you to view

## Not available as open board files

No openly licensed KiCad redraw was found for the Amiga 1000, 1200, CD32 or CDTV, so Morosa shows their templates (chips placed by hand). amigapcb.org holds the original board data of several Amigas but does not publish it under an open licence, so Morosa doesn't use it. If you have a KiCad file of one of these boards, add it in ~/.config/Morosa/morosa.json as "kicad_boards": {"A1200": "/path/to/board.kicad_pcb"}.

## Other credits

- Chip packages and markings are drawn by Morosa (apps/board/packages.py, parts.py); the look follows Keith's Visual-Retro-Emulator chip renders.
- KiCad is GPL-3.0; its file format is read by Morosa's own reader (apps/board/kicad.py).

