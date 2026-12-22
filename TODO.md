# Morosa TODO

## Desktop integration (Dec 22 2026 plan)
1. Native Wayland and magic mouse - done Dec 22 (test on a real Workbench). Games that need a held mouse: XWayland option, or an SDL3 window with pointer lock later.
2. RTG with real Picasso96: test the Picasso IV / GD5446 board with a Picasso96 driver and fix what fails; or a uaegfx-style board (P96's uaegfx.card, host draws). RTG screen in its own window like the Morosa-1200's second HDMI. Magic mouse on RTG: follow the GD5446 hardware cursor.
3. Workbench shares the desktop: walk Intuition's window list in guest memory (IntuitionBase > FirstScreen > FirstWindow, LeftEdge / TopEdge / Width / Height), show each Amiga window as its own desktop window, input back through the magic mouse. Wayland does not let programs place windows: XWayland or a KWin script for exact positions. Amiga borders, or KWin with App Settings' Amiga gadgets.
4. OS layer: extend the per-window display (apps/gui/display.py): icons, hidden screens, same window handling as 3.

- Split the Motarolla CPU into M68000.py M68010.py, M68020.py so on as this links in with the Virtual Emulation project where you seen the Virtual components on a Virtual PCB
- 
- Kickstart 1.3 idles at STOP after chip setup; find missing interrupt or device.
- NCR 53C710 datasheet for SCRIPTS engine; WD33C93 timing is unchecked.
- Buster, Amber, Fat Gary timeouts, Gayle PCMCIA.
- CD32/CDTV: CD audio, subcode, real boot discs untested; CDTV logo letters look doubled.
- AGA sprite widths, BPLCON4 sprite banks.
- ADF write-back to disk.
- PowerPC 603e core (Cyberstorm PPC).
- OS layer: gadtools, BOOPSI, asl, commodities, expansion, ExAll.

- KS 1.3 hand-disk label text is upside down; confirm against real hardware screenshot.
- Folder disks are not written back. CD audio playback, CD-ROM boot untested on real drivers.
- ROM files named A1200 3.0 and A4000 3.0 are swapped; A3000 3.1 file is the A500 3.1 ROM.
- A4000T KS 3.1 boots but the SCSI scan takes about 9000 frames; 53C710 SCRIPTS still unimplemented, so no SCSI disks.
- A3000: no Kickstart 1.4 bootstrap ROM available; SuperKickstart boot not implemented.
- CDTV: SimCity CD gameplay after title untested; check later screens.
- CDTV: memory card contents are not saved to a file between runs.
- Appicon needed - Links to App_Settings_System.py themes.
- Native core: no bus errors on unmapped access; 68060 runs as 68040; Gary timeout and MMU faults untested.
- Extended ADF: no writes; Turrican II title shows thin raster glitches.
