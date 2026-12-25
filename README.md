# Morosa

Amiga compatibility subsystem for Python. Two parts:

- **OS layer** (`apps/core`, `apps/methods`): runs m68k Amiga programs on a built-in 68000-68060 CPU emulator with reimplemented libraries. No ROM needed.
- **Hardware** (`apps/hardware`): custom chips and machine presets (A1000 to A4000T, CD32, CDTV). Boots Kickstart ROMs you supply.

Run the settings editor: `python -m apps`. Needs PyQt6.

## Amiga programs on the Linux desktop

`morosa-run PROGRAM [ARGUMENTS]` runs one Amiga program through the OS layer, with no Workbench screen.
Its windows open as Linux windows. A program that opens its own screen gets one resizable window
(F11 or Alt+Enter for full screen). Text goes to the terminal, or to a console window when there is none.

`morosa-run Game.adf` boots a disk in the full machine on one of your saved profiles.
While it runs, `morosa-run --swap` puts the next disk of the set in DF0: (`--prev` the one before),
`--insert Other.adf` and `--eject` change the disk, `--disks` shows the drives (`--unit 1` for DF1:).
Dolphin's Amiga menu on a disk has the same entries, and in the game window Shift+F12 is the next disk
(Ctrl+Shift+F12 the previous one).

The **Morosa Amiga** Plasma widget (installed by `morosa-run --install`; right-click the panel or desktop,
Add Widgets) shows each running machine: pause, reset, close, the FPS counter, chip and fast memory, and the
drives with previous / next disk, eject and insert. With nothing running it offers to launch a disk.

CD32 and CDTV discs (`.iso`, `.cue`, `.ccd`, or packed in `.7z` / `.zip` / `.rar`) launch the same way.
To fix what a game or a whole folder boots on (machine, profile, Fast RAM), use **Settings for this game...**
or **Settings for this folder...** in Dolphin's Amiga menu; they are kept in the folder (`.morosa.json`).

`morosa-run --install` makes Amiga programs open with Morosa from the file manager and adds Dolphin's right-click
Amiga submenu for programs and disks (no sudo needed);
`morosa-run --uninstall` removes it. `morosa-run --binfmt` shows how to run them straight from a terminal.

Tests: `python3 -m unittest discover -s tests` (set `MOROSA_SLOW_TESTS=1` to also run SysInfo from SysInfo.adf).

For the faster m68k CPU core (with a JIT), also install Rust and run `python3 build_m68k.py`; then
`morosa-run --cpu-core m68k PROGRAM` uses it. Musashi stays the default.

## Board view

See the machine's chips on its board while it runs: Ctrl+F11 in a machine window, or

    morosa-run --board              # browse every board without starting a machine
    morosa-run --board A500         # open one board
    morosa-run --board game.adf     # boot a disk with its board beside it

Every Amiga has a template (its chips in their packages, slots, ports and buses; drag to rearrange). Real
boards come from KiCad files: the Amiga 2000 rev 6.2 ships with Morosa (rhaamo/kicad-amiga2000, CC0), every
trace, pour and part, with live logic levels on the lines Morosa knows. Real boards others publish
(A500 / A500+ Rämixx500, A600 A600Reborn, A3000 ReAmiga 3000, A4000 rev B replica) are downloaded from their
authors' repositories when you ask: the Download button in the board browser, or `morosa-run --get-boards`.
Add your own with `"kicad_boards": {"A500+": "/path/to/board.kicad_pcb"}` in ~/.config/Morosa/morosa.json.
Every real board's author, source and licence is in [BOARDS.md](BOARDS.md) (and under Credits and licences in
the board browser).

**Trace mode:** click any pin on a real board to see where it goes. The board dims, the net is drawn over everything with a ring and a part.pin label on each pin it reaches (dashed where it runs underneath), and the side panel lists them; click one to jump there. Shift-click pins to follow several nets at once, Esc to let go.

**Turning the board:** the turn buttons in the titlebar, or `[` and `]`, turn the view 90 degrees either way. The board windows use the same frame and App Settings theme as the IMG Factory workshops (Theme button in the titlebar).

