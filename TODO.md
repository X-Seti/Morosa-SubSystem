# Morosa TODO

## Desktop integration (Dec 22 2026 plan)
1. Native Wayland and magic mouse - done Dec 22 (test on a real Workbench). Games that need a held mouse: XWayland option, or an SDL3 window with pointer lock later.
2. RTG with real Picasso96: test the Picasso IV / GD5446 board with a Picasso96 driver and fix what fails; or a uaegfx-style board (P96's uaegfx.card, host draws). RTG screen in its own window like the Morosa-1200's second HDMI. Magic mouse on RTG: follow the GD5446 hardware cursor.
3. Workbench shares the desktop: walk Intuition's window list in guest memory (IntuitionBase > FirstScreen > FirstWindow, LeftEdge / TopEdge / Width / Height), show each Amiga window as its own desktop window, input back through the magic mouse. Wayland does not let programs place windows: XWayland or a KWin script for exact positions. Amiga borders, or KWin with App Settings' Amiga gadgets.
4. OS layer: extend the per-window display (apps/gui/display.py): icons, hidden screens, same window handling as 3.

## Amiga layer - Amiga programs on the Linux desktop, like Wine (Dec 22 2026)
Rule: any program that opens its own screen, or a game, comes up in a resizable window, with a full-screen toggle.
1. morosa-run and the Amiga program file type - done Dec 22. Tested with SysInfo 4.4 (own screen, gadgets, memory window).
   - No-terminal programs that read input get end-of-file; add an input line to the console window.
   - Screen views: menus (right button), screen title bar, screen depth gadgets not drawn yet.
   - Windows on a program's own screen share its bitmap from a byte boundary; MoveWindow / SizeWindow there
     don't move the drawing yet, and drawing past a window's right edge isn't clipped.
   - C core: done Dec 23. Check the full machine still boots with glue.c 7 (no callback there).
   - Test material on the EXODos drive (Amiga/): Harddrives/Workbench and Shellsys (real AmigaOS installs:
     C: commands, Libs:, disk Fonts: to load with OpenDiskFont), Tools and Saved Arcs (Dopus5, IconLib,
     OctaMED), Roms (check the full machine with the rebuilt C core), WB-Archive (Workbench disks).
     Games and disks also in lha_lhz/Commodore Amiga, Amiga CD32 and Commodore CDTV (links to ~/Desktop/Speccy/, git-ignored).
   - Still missing: layers.library, BOOPSI / classes, requesters, menus, gels and sprites, custom Views
     (LoadView), algorithmic font styles, dos notify / ExAll and more (see the missing-call list in tests).
   - xSysInfo runs (Dec 23).
   - C: commands from Workbench mostly run. Still wrong: LhA (SAS/C start-up; its data at a4+0x4E4 is cleared
     before the closing StackSwap, ends on a bad stack), Protect bits and file notes aren't stored on Linux files
     (use xattrs), Info shows made-up sizes, Version with no arguments (needs version.library / Workbench version). Identify tools: need identify.library installed in LIBS:.
   - morosa-run on an ADF: open the disk and run its program, title shows the ADF name (MOROSA_DISK for now).
2. Dolphin and Plasma - Amiga folders look like Amiga drawers:
   - Hide .info files: write a .hidden file in Amiga folders (Dolphin honours it; Ctrl+H shows them).
   - .info as the icon: thumbnail plugin draws a file or drawer with the picture from its .info.
   - MIME types and viewers: AmigaGuide (.guide, @database) with working links, Amiga text docs,
     Installer scripts (run through Morosa's Installer), Amiga programs (done).
   - Right-click Amiga submenu: done Dec 23 (programs: Run, Run with FPS counter, Run in a terminal;
     disks: Boot disk, Boot disk with..., Extract disk here, Set default machine for disks).
   - Plasma menu: morosa-run --add-to-menu PROGRAM / right-click "Add to Plasma menu" makes a .desktop
     entry in an "Amiga" menu folder, icon converted from the program's .info.
3. AppIcons and the tray: programs that add AppIcons / AppMenuItems show them in the system tray.
4. Desktop widget for the Amiga layer: Plasma 6 widget first, then a MATE panel applet and a GNOME Shell
   extension, a tray icon for anything else.
   DONE Dec 23 (Plasma 6, desktop/plasma/org.xseti.morosa, installed by morosa-run --install): every running
   machine (booted disks) with pause / reset / close, Show FPS, chip and fast memory, DF0-DF3 with previous /
   next / eject / insert, Launch a disk when none runs. It reads morosa-run --status-json every 2 s.
   Still to do: Amiga-layer programs (morosa-run PROGRAM) in the list, shared drives, HDFs, controllers,
   virtual drivers, MATE / GNOME versions (they can use the same morosa-run --status-json). Shows chip and fast memory free / total (Exec.mem_stats),
   the virtual chipset, running Amiga programs, shared drives (Linux folders mounted as Amiga volumes,
   free space, reads and writes). Buttons: start, reset, pause, close.
   Disk images: mount and eject ADF floppies (DF0-DF3) and HDF hard drives from the widget, by drag and drop
   or a file picker, with write protect; Linux folders as Amiga volumes the same way. Remembers the last disks.
   Virtual drivers and accessories, set up by the widget so the person never has to: trackdisk.device for ADFs,
   a hardfile / scsi.device driver for HDFs, uaegfx.card for RTG screens, AHI for sound, bsdsocket.library for
   networking, printer and serial to Linux (CUPS, a pseudo-terminal), clipboard shared with the desktop.
   Each shows on / off and what's using it.
   Controllers: lists USB and Bluetooth pads, which Amiga port each is on, and lets you swap or remap them.
   Show FPS switch: turns the F12 frame counter on in every Morosa window (same flag as morosa-run --fps).
   Disk swapping in a running machine: DONE Dec 23 for Dolphin and morosa-run (apps/methods/disk_control.py,
   socket $XDG_RUNTIME_DIR/morosa/machine-PID.sock: insert, eject, swap, status). The widget's drive list: done.
   Shift+F12 / Ctrl+Shift+F12 in the game window: done.
5. Programs and games that open their own screen: done for intuition screens (apps/gui/screen_view.py,
   F11 / Alt+Enter full screen). Next: programs that take over the hardware (games) through the full chipset.
   Hardware takeover plan (Dec 23, from Turrican 2 AGA's AmigaDOS version: Forbid, LoadView(NULL), then chips):
   - LoadView(NULL) / OwnBlitter / a write to COP1LC or DMACON switches the program into takeover mode.
   - Attach apps/hardware's Agnus (copper, blitter), Lisa, Paula, CIAs to the bus window 0xDFF000 / 0xBFxxxx,
     with the first 2 MB of the bus as chip RAM (same layout as the full machine).
   - Interrupts: Paula's levels go to the C core's irq line; the program's own vectors at 0x64-0x7C are used.
   - Agnus's frames shown in a resizable screen window (F11 full screen); keyboard and joystick through CIA-A / ports.
   - Leaving: LoadView(old view) / Permit hands the display back to Intuition.
5b. Modern controllers, USB and Bluetooth (today the joystick is keyboard keys only, Settings > Game ports):
   - Read pads through SDL3's gamepad API (one mapping database for Xbox, PlayStation, Switch, 8BitDo and the rest),
     evdev as the fallback; hot-plug, so a pad switched on mid-game just appears.
   - Amiga side: two-button joystick, CD32 pad (7 buttons, shifted out on the fire line), analogue sticks as
     Amiga analogue / proportional joysticks, a pad as the mouse (stick or touchpad), the 4-player parallel adapter.
   - Per-game profiles: button layout, autofire, d-pad or stick, which port; picked by program name in morosa-run
     and by disk in the full machine.
   - Rumble and the pad's light show which port it's on.
6. Kickstart fallback: programs the OS layer can't run go to a real Kickstart machine, with their windows cut out.
7. RTG: Picasso IV with Picasso96 2.0 (free for PicassoIV users, has uaegfx.card); a uaegfx-style board for desktop-sized modes.

- Split the Motarolla CPU into M68000.py M68010.py, M68020.py so on as this links in with the Virtual Emulation project where you seen the Virtual components on a Virtual PCB
- 
- Kickstart 1.3 idles at STOP after chip setup; find missing interrupt or device.
- NCR 53C710 datasheet for SCRIPTS engine; WD33C93 timing is unchecked.
- Buster, Amber, Fat Gary timeouts, Gayle PCMCIA.
- CD32/CDTV: CD audio, subcode untested; CDTV logo letters look doubled. Real discs: CDTV Turrican II reaches its intro (Dec 23);
  CD32 boots real discs again (Dec 23: Syndicate, Chaos Engine, Now That's What I Call Games). Chaos Engine's title
  menu shows broken graphics over the right side (maybe caught mid-fade, check). Turrican2_AGA_CD32.iso (home-made,
  AmigaGame.exe) and turricancollectioncd32.iso (WHDLoad) run with Fast RAM (title screen, menu).
  Top Gear 2 CD32 (TOSEC [!]) stops with its own "NOT ENOUGH MEMORY TO RUN TOPGEAR 2" on a stock CD32: its loader
  fills chip RAM to ~100K free after LoadWB (2044K free before Workbench). A real CD32 runs it, so something here
  holds chip RAM a real one has free (Workbench screen mode? boot animation memory not freed? cdfs buffers?).
  With Fast RAM it runs but its graphics are garbled (it puts them in any memory). Index 00 pregaps in multi-file cues aren't counted (audio track LBAs).
- IPF floppies (SPS / CAPS preservation images, keep the copy protection): need SPS's capsimg library, as Amiberry
  and WinUAE use. Test set: EXODos vault Games-Vault/Amiga 500 - 2000/Amiga (ipf).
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

## Next: CPU speed (Dec 23 measurements, SysInfo 4.4 on Keith's Ryzen laptop)
- Dec 24: SysInfo's palette bug (262,152 colours) was costing two thirds of the CPU: fixed, Morosa doubled.
  m68k Rust core added (--cpu-core m68k): same Dhrystones as Musashi, tight loops 88x, FPU 1/3 speed.
  Next: compare on Keith's laptop; the full machine on m68k (needs cycle counts: run_for_cycles, or
  instruction counts with chip timing); the m68k JIT and procedure calls (Dhrystone not compiled);
  Musashi letting go of Python's lock while it runs (helps when the window is busy).
- Amiberry (68040, no JIT) 131,176 Dhrystones / 136.9 MIPS; FS-UAE (A4000 68030) 75,841 / 79.2;
  Morosa (68020+68882, Musashi C core) 28,390 / 29.6. Morosa is 2.7x behind FS-UAE, 4.6x behind Amiberry.
  WinUAE for Linux (68060, JIT on): 2,548,498 / 2,660 MIPS - the JIT ceiling, ~90x Morosa, ~19x Amiberry's interpreter.
- Not the Python work between slices: 20,000 / 200,000 / 1,000,000-cycle slices measured the same.
  The time is Musashi decoding and running each instruction. UAE's generated core (one C function per
  opcode) is the difference. Options: Moira (vAmiga's C++ core), or a UAE-style generated core;
  a JIT later.
- xSysInfo SPEED: the E-clock now counts the machine thread's CPU time while a program runs. Its strict
  75 ms chunks can be rejected on a busy computer (it rejects Amiberry's interpreter too).
- SysInfo shows ICache OFF: set CACR at start the way Kickstart does (cosmetic, Musashi has no cache).
- CD32: Top Gear 2 says not enough memory on a stock CD32 (see the CD32 notes above).
