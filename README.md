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

`morosa-run --install` makes Amiga programs open with Morosa from the file manager and adds Dolphin's right-click
Amiga submenu for programs and disks (no sudo needed);
`morosa-run --uninstall` removes it. `morosa-run --binfmt` shows how to run them straight from a terminal.

Tests: `python3 -m unittest discover -s tests` (set `MOROSA_SLOW_TESTS=1` to also run SysInfo from SysInfo.adf).
