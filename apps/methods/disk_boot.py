#this belongs in apps/methods/disk_boot.py - Version: 3
# X-Seti - December 23 2026 - Morosa - Boot an ADF in the full machine from the desktop.

"""
Morosa disk boot - morosa-run Game.adf boots the disk in Morosa's full machine (real chipset and a
Kickstart ROM), using one of the saved machine profiles with the disk in DF0. The other disks of a
multi-disk set (Game_Disk2.adf, Game (Disk 2 of 3).adf ...) in the same folder go in the disk swapper.
Profile choice: --profile NAME, else the one set with --set-disk-profile, else the first AGA profile with
a ROM, else the first profile with a ROM.
"""

##Methods list -
# boot
# disk_set
# pick_profile
# set_disk_profile

import os
import re

DISK_ENDINGS = (".adf", ".adz")


def disk_set(path: str) -> list:  #vers 1
    """The disk and its siblings from the same set, in disk order (the given disk first)."""
    folder, name = os.path.split(os.path.abspath(path))
    m = re.search(r"(?i)(disk[ _-]?)(\d+)", name)
    if not m:
        return [os.path.abspath(path)]
    pattern = re.compile("^" + re.escape(name[:m.start(2)]) + r"\d+" + re.escape(name[m.end(2):]) + "$", re.I)
    found = sorted((f for f in os.listdir(folder) if pattern.match(f)),
                   key=lambda f: int(re.search(r"(?i)disk[ _-]?(\d+)", f).group(1)))
    out = [os.path.join(folder, f) for f in found]
    first = os.path.abspath(path)
    return [first] + [p for p in out if p != first]


def pick_profile(name: str = "") -> tuple:  #vers 1
    """(name, profile) to boot disks with; raises ValueError with what to do when there is none."""
    from apps.methods import config
    profiles = config.profiles()
    if name:
        if name not in profiles:
            raise ValueError(f"No machine profile called '{name}'. Profiles: {', '.join(profiles) or 'none yet'}.")
        return name, profiles[name]
    chosen = config._load().get("disk_profile", "")
    if chosen in profiles:
        return chosen, profiles[chosen]
    with_rom = [(n, p) for n, p in profiles.items() if p.get("rom") and os.path.isfile(p["rom"])]
    aga = [(n, p) for n, p in with_rom if p.get("preset") in ("A1200", "A4000", "A4000D", "A4000T", "CD32")]
    if aga or with_rom:
        return (aga or with_rom)[0]
    raise ValueError("No machine profile with a Kickstart ROM yet. Open Morosa (python3 Morosa.py), "
                     "make a profile (an A1200 with a 3.x Kickstart suits most games) and save it.")


def set_disk_profile(name: str) -> None:  #vers 1
    from apps.methods import config
    import json
    d = config._load()
    d["disk_profile"] = name
    config.CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG.write_text(json.dumps(d, indent=1), encoding="utf-8")


def boot(path: str, profile_name: str = "", fps: bool = False) -> int:  #vers 3
    """Boot the disk in a machine window; returns when the window is closed."""
    import sys
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from apps.methods import config
    app = QApplication.instance() or QApplication(sys.argv[:1])
    try:
        name, prof = pick_profile(profile_name)
    except ValueError as e:
        print("morosa-run: " + str(e), file=sys.stderr)
        if not sys.stdout.isatty():
            QMessageBox.warning(None, "Morosa", str(e))
        return 2
    disks = disk_set(path)
    p = {**config.PROFILE_DEFAULT, **prof}
    p["df"] = [disks[0]] + list(p["df"][1:])
    p["swapper"] = disks
    try:
        m = config.build_machine(p)
    except (OSError, ValueError, NotImplementedError) as e:
        print(f"morosa-run: can't start the '{name}' machine: {e}", file=sys.stderr)
        if not sys.stdout.isatty():
            QMessageBox.warning(None, "Morosa", f"Can't start the '{name}' machine:\n{e}")
        return 2
    from apps.gui.screen import MachineScreen
    view = {"vkeyboard": False, "pause_unfocus": p.get("pause_unfocus", False), "rctrl": p.get("rctrl", False),
            "line": p.get("disp_line", 0), "skip": p.get("disp_skip", 0) + 1, "filter": p.get("disp_filter", 0),
            "aspect": p.get("disp_aspect", 0), "scale": (0, 2, 3, 4)[p.get("disp_scale", 0)], "mouse": "magic"}
    w = MachineScreen(m, p.get("audio", True), p.get("status", True), p["joykeys"], p.get("trim", False),
                      p.get("snd_out", "qt"), view)
    title = os.path.basename(disks[0])
    if len(disks) > 1:
        title += f" (+{len(disks) - 1} more in the swapper)"
    w.setWindowTitle(f"{title} - Morosa {p['preset']} ({name})")
    w.show()
    w.start()
    # Disk changes from outside (Dolphin's Amiga menu, morosa-run --swap, the widget)
    from apps.methods.disk_control import DiskServer
    from PyQt6.QtCore import QTimer
    import time

    def note(text):
        w.note, w.note_until = text, time.monotonic() + 3
    if fps:
        w.show_fps = True

    def set_fps(on):
        w.show_fps = (not w.show_fps) if on is None else bool(on)
        w.update()
        return w.show_fps

    def reset():
        m.boot()
        note("Reset")
    controls = {"pause": w.pause, "reset": reset, "close": lambda: QTimer.singleShot(0, w.close), "fps": set_fps,
                "state": lambda: {"paused": w.paused, "fps_on": w.show_fps, "fps": w.fps}}
    try:
        server = DiskServer(m, disks, p["df_write"], title, note, w, controls)
        w.disk_server = server                               # Shift+F12 / Ctrl+Shift+F12 in the window
        app.aboutToQuit.connect(server.close)
    except OSError as e:
        print(f"morosa-run: disk swapping from outside is off ({e})", file=sys.stderr)
    print(f"Booting {os.path.basename(disks[0])} on '{name}' ({p['preset']}); {len(disks)} disk(s) in the swapper"
          " (Shift+F12 next disk, Ctrl+Shift+F12 previous).",
          file=sys.stderr)
    return app.exec()
