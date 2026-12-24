#this belongs in apps/methods/disk_boot.py - Version: 6
# X-Seti - December 23 2026 - Morosa - Boot an ADF in the full machine from the desktop.

"""
Morosa disk boot - morosa-run Game.adf boots the disk in Morosa's full machine (real chipset and a
Kickstart ROM), using one of the saved machine profiles with the disk in DF0. The other disks of a
multi-disk set (Game_Disk2.adf, Game (Disk 2 of 3).adf ...) in the same folder go in the disk swapper.
Profile choice: --profile NAME, else the one set with --set-disk-profile, else the first AGA profile with
a ROM, else the first profile with a ROM.
"""

##Methods list -
# _disk_info
# _first_disk
# boot
# disk_set
# pick_profile
# set_disk_profile

import os
import re

DISK_ENDINGS = (".adf", ".adz")


# "(Disk 1 of 4)" (TOSEC), "Disk 1", "Disk01", "_DISK2", or a number just before the ending ("BestWB1", "TURRI2_1")
_TOSEC = re.compile(r"(?i)\(disk\s*(\d+)\s*of\s*(\d+)[^)\]]*[)\]]")
_WORD = re.compile(r"(?i)dis[ck][ _-]*0*(\d+)")
_TAIL = re.compile(r"(?i)(?<![v.\d])(\d{1,2})(?=\.ad[fz]$)")


def _disk_info(name: str):
    """(set key, disk number, tags) for a disk file name, or None when it has no disk number.
    The key leaves out the disk number, the disk's own label ("(A)", "(Intro)", "(Game)" after the number)
    and the [tags], so the disks of one set match even when their tags differ or move about."""
    m = _TOSEC.search(name)
    total = ""
    if m:
        num, total = int(m.group(1)), m.group(2)
        rest = name[m.end():]
        rest = re.sub(r"^\s*\([^)]*\)", "", rest)         # the disk's own label
        base = name[:m.start()] + " " + rest
    else:
        m = _WORD.search(name) or _TAIL.search(name)
        if not m:
            return None
        num = int(m.group(1))
        base = name[:m.start()] + " " + name[m.end():]
    tags = set(t.lower() for t in re.findall(r"\[([^\]]*)\]", base))
    key = re.sub(r"\[[^\]]*\]", "", base)
    key = re.sub(r"\.ad[fz]$", "", key.strip(), flags=re.I)
    key = re.sub(r"[^a-z0-9]+", " ", key.lower()).strip() + ("/" + total if total else "")
    return key, num, tags


def disk_set(path: str) -> list:  #vers 3
    """The disks of the set the given disk belongs to, in disk order (Disk 1 first). When a folder holds
    several versions of a disk (cracks, trainers, [a] alternates) the one whose tags are closest to the
    given disk's is used. A disk with no disk number is a set of one."""
    path = os.path.abspath(path)
    folder, name = os.path.split(path)
    mine = _disk_info(name)
    if mine is None:
        return [path]
    key, num, tags = mine
    best = {num: (10 ** 6, name)}
    for f in os.listdir(folder):
        if f == name or not f.lower().endswith(DISK_ENDINGS):
            continue
        info = _disk_info(f)
        if info is None or info[0] != key or info[1] == num:
            continue
        try:
            if os.path.getsize(os.path.join(folder, f)) == 0:   # an empty file is no use as a disk
                continue
        except OSError:
            continue
        score = 2 * len(tags & info[2]) - len(tags ^ info[2])
        if info[1] not in best or (score, -len(f), f) > (best[info[1]][0], -len(best[info[1]][1]), best[info[1]][1]):
            best[info[1]] = (score, f)
    return [os.path.join(folder, best[n][1]) for n in sorted(best)]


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


def _first_disk(folder: str) -> str:
    """Disk 1 of the floppies in an unpacked archive, '' when there are none."""
    found = []
    for root, _dirs, files in os.walk(folder):
        found += [os.path.join(root, f) for f in files if f.lower().endswith(DISK_ENDINGS)]
    if not found:
        return ""
    found.sort(key=lambda p: ((_disk_info(os.path.basename(p)) or ("", 1, set()))[1], p))
    return found[0]


def boot(path: str, profile_name: str = "", fps: bool = False, machine: str = "") -> int:  #vers 7
    """Boot a floppy (with its set in the swapper), a CD32 / CDTV disc, or an archive holding either,
    in a machine window; returns when the window is closed."""
    import sys
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from apps.methods import config, cd_boot
    app = QApplication.instance() or QApplication(sys.argv[:1])
    shown = os.path.basename(path)
    path = original = os.path.abspath(path)
    rule = {"fast": "auto", "from": []}
    try:
        cd = ""
        if path.lower().endswith(cd_boot.ARCHIVE_ENDINGS):
            folder = cd_boot.unpack(path)
            try:
                cd = cd_boot.disc_image(folder)
            except ValueError:
                path = _first_disk(folder)
                if not path:
                    raise ValueError(f"{shown} holds no Amiga disk (.adf / .adz) or CD image.")
        elif cd_boot.is_disc(path):
            cd = cd_boot.disc_image(path)
        if cd:
            from apps.methods import disc_rules
            rule = disc_rules.lookup(original)          # settings for this title / folder
            kind = machine or rule["machine"] or cd_boot.kind_for(original)
            name, prof = cd_boot.pick_cd_profile(kind, profile_name or rule["profile"])
        else:
            name, prof = pick_profile(profile_name)
    except ValueError as e:
        print("morosa-run: " + str(e), file=sys.stderr)
        if not sys.stdout.isatty():
            QMessageBox.warning(None, "Morosa", str(e))
        return 2
    p = {**config.PROFILE_DEFAULT, **prof}
    if cd:
        disks = []
        if p["preset"] == "CD32" and p.get("port1") == "joy":
            p["port1"] = "cd32"                            # a CD32 has its pad in port 2
        if rule["from"]:
            print("morosa-run: settings from " + ", ".join(rule["from"]), file=sys.stderr)
        fast = rule.get("fast", "auto")
        if fast == "off":
            p.update({"fast_mb": 0, "cart": "None" if p.get("cart") in ("SX-1", "SX-32") else p.get("cart")})
        elif p["preset"] == "CD32" and p.get("cart") not in ("SX-1", "SX-32", "TF328/TF330/TF360") \
                and (fast == "on" or cd_boot.needs_fast(cd)):   # floppy games put on CD need Fast RAM
            p.update({"cart": "SX-32", "fast_mb": max(8, p.get("fast_mb", 0))})
            print("morosa-run: the CD32 gets an SX-32 with 8 MB Fast RAM" +
                  ("" if fast == "on" else " (this disc holds floppy games)"), file=sys.stderr)
        elif fast == "on" and p["preset"] != "CD32":
            p["fast_mb"] = max(8, p.get("fast_mb", 0))
        p["hd"] = [cd] + [""] * (len(p["hd"]) - 1)        # the CD32 / CDTV drive
        p["df"] = [""] * 4
    else:
        disks = disk_set(path)
        p["df"] = [path] + list(p["df"][1:])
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
    title = shown
    if len(disks) > 1:
        title += f" (+{len(disks) - 1} more in the swapper)"
    w.setWindowTitle(f"{title} - Morosa {p['preset']} ({name})")
    w.show()
    w.start()
    if os.environ.get("MOROSA_BOARD"):                     # morosa-run --board DISK: its board beside it
        w.show_board()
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
    print(f"Booting {shown} on '{name}' ({p['preset']})" + (f"; {len(disks)} disk(s) in the swapper"
          " (Shift+F12 next disk, Ctrl+Shift+F12 previous)." if disks else "."), file=sys.stderr)
    return app.exec()
