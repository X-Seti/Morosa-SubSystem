#this belongs in apps/methods/amiga_filetype.py - Version: 9
# X-Seti - December 22 2026 - Morosa - Amiga program file type for the Linux desktop.

"""
Morosa Amiga file type - recognises Amiga programs (hunk files, which start 00 00 03 F3) and
registers them with the desktop: a MIME type, a .desktop handler that opens them with morosa-run,
and the default-application link, plus Dolphin's right-click Amiga menu for programs and ADF disks. Everything goes in the user's own folders; nothing needs sudo.
binfmt_misc (running Amiga programs straight from a terminal) needs root, so only the command is shown.
"""

##Methods list -
# binfmt_help
# install
# is_amiga_program
# kind
# restart_dolphin
# uninstall

import os
import shutil
import subprocess
import time

HUNK_HEADER = b"\x00\x00\x03\xf3"
MIME_TYPE = "application/x-amiga-executable"
WIDGET_ID = "org.xseti.morosa"
LIBRARY_ENDINGS = (".library", ".device", ".resource", ".datatype", ".gadget", ".image", ".class", ".font")

MIME_XML = """<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-amiga-executable">
    <comment>Amiga program</comment>
    <generic-icon name="application-x-executable"/>
    <magic priority="60">
      <match type="big32" offset="0" value="0x000003f3"/>
    </magic>
  </mime-type>
  <mime-type type="application/x-amiga-disk-image">
    <comment>Amiga disk image</comment>
    <generic-icon name="media-floppy"/>
    <glob pattern="*.adf" weight="80"/>
    <glob pattern="*.adz" weight="80"/>
  </mime-type>
</mime-info>
"""

DESKTOP = """[Desktop Entry]
Type=Application
Name=Morosa Amiga program
GenericName=Amiga program runner
Comment=Run Amiga programs on the Linux desktop with Morosa
Exec={exe} %f
Icon={icon}
Terminal=false
NoDisplay=true
MimeType=application/x-amiga-executable;
Categories=System;Emulator;
"""


def _data_home() -> str:
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


DISK_DESKTOP = """[Desktop Entry]
Type=Application
Name=Morosa Amiga disk
GenericName=Amiga disk runner
Comment=Boot Amiga disks with Morosa
Exec={exe} %f
Icon={icon}
Terminal=false
NoDisplay=true
MimeType=application/x-amiga-disk-image;application/x-amiga-disk-format;
Categories=System;Emulator;
"""

# Dolphin right-click: an "Amiga" submenu (Plasma 6 reads ~/.local/share/kio/servicemenus/, files must be executable)
MENU_DISK = """[Desktop Entry]
Type=Service
X-KDE-ServiceTypes=KonqPopupMenu/Plugin
MimeType=application/x-amiga-disk-image;application/x-amiga-disk-format;
Actions=launch;launchwith;_SEPARATOR_;insert;insert1;swap;eject;_SEPARATOR_;unpack;install;_SEPARATOR_;setmachine;
X-KDE-Submenu=Amiga
X-KDE-Priority=TopLevel
Icon={icon}

[Desktop Action launch]
Name=Launch
Icon=media-playback-start
Exec={exe} %f

[Desktop Action launchwith]
Name=Launch with...
Icon=computer
Exec={exe} --choose-profile %f

[Desktop Action insert]
Name=Insert in the running Amiga (DF0:)
Icon=media-floppy
Exec={exe} --insert %f

[Desktop Action insert1]
Name=Insert in the running Amiga (DF1:)
Icon=media-floppy
Exec={exe} --unit 1 --insert %f

[Desktop Action swap]
Name=Swap to the next disk
Icon=view-refresh
Exec={exe} --swap

[Desktop Action eject]
Name=Eject DF0:
Icon=media-eject
Exec={exe} --eject

[Desktop Action unpack]
Name=Unpack here
Icon=archive-extract
Exec={exe} --extract %f

[Desktop Action install]
Name=Install to the Amiga hard drive
Icon=drive-harddisk
Exec={exe} --install-disk %f

[Desktop Action setmachine]
Name=Set machine for disks...
Icon=configure
Exec={exe} --set-disk-profile
"""

MENU_PROGRAM = """[Desktop Entry]
Type=Service
X-KDE-ServiceTypes=KonqPopupMenu/Plugin
MimeType=application/x-amiga-executable;
Actions=run;runfps;terminal;
X-KDE-Submenu=Amiga
X-KDE-Priority=TopLevel
Icon={icon}

[Desktop Action run]
Name=Run
Icon=media-playback-start
Exec={exe} %f

[Desktop Action runfps]
Name=Run with FPS counter
Icon=speedometer
Exec={exe} --fps %f

[Desktop Action terminal]
Name=Run in a terminal
Icon=utilities-terminal
Exec={exe} --terminal %f
"""

# CD32 / CDTV discs, and archives that may hold a disc or Amiga disks
MENU_DISC = """[Desktop Entry]
Type=Service
X-KDE-ServiceTypes=KonqPopupMenu/Plugin
MimeType=application/x-cd-image;application/x-cue;application/x-raw-disk-image;application/x-iso9660-image;application/x-7z-compressed;application/zip;application/vnd.rar;application/x-rar;
Actions=launch;cd32;cdtv;_SEPARATOR_;gamesettings;foldersettings;
X-KDE-Submenu=Amiga
X-KDE-Priority=TopLevel
Icon={icon}

[Desktop Action launch]
Name=Launch
Icon=media-playback-start
Exec={exe} %f

[Desktop Action cd32]
Name=Launch on a CD32
Icon=media-optical
Exec={exe} --cd32 %f

[Desktop Action cdtv]
Name=Launch on a CDTV
Icon=media-optical
Exec={exe} --cdtv %f

[Desktop Action gamesettings]
Name=Settings for this game...
Icon=configure
Exec={exe} --disc-settings %f

[Desktop Action foldersettings]
Name=Settings for this folder...
Icon=folder-tar
Exec={exe} --folder-settings %f
"""

MENU_FILES = {"morosa-amiga-disk.desktop": MENU_DISK, "morosa-amiga-program.desktop": MENU_PROGRAM,
              "morosa-amiga-disc.desktop": MENU_DISC}


def kind(path: str) -> str:  #vers 1
    """'program', 'library' (a hunk file meant to be opened, not run), or '' when it isn't an Amiga hunk file."""
    try:
        with open(path, "rb") as f:
            head = f.read(4)
    except OSError:
        return ""
    if head != HUNK_HEADER:
        return ""
    return "library" if path.lower().endswith(LIBRARY_ENDINGS) else "program"


def is_amiga_program(path: str) -> bool:  #vers 1
    return kind(path) == "program"


def install(exe: str, icon: str = "", run=subprocess.run) -> list:  #vers 6
    """Register the file type for this user; returns lines describing what was done."""
    data = _data_home()
    done = []
    mime_dir = os.path.join(data, "mime", "packages")
    os.makedirs(mime_dir, exist_ok=True)
    with open(os.path.join(mime_dir, "morosa-amiga.xml"), "w") as f:
        f.write(MIME_XML)
    done.append(f"MIME types {MIME_TYPE}, application/x-amiga-disk-image (*.adf, *.adz) -> {mime_dir}/morosa-amiga.xml")
    app_dir = os.path.join(data, "applications")
    os.makedirs(app_dir, exist_ok=True)
    with open(os.path.join(app_dir, "morosa-run.desktop"), "w") as f:
        f.write(DESKTOP.format(exe=exe, icon=icon or "application-x-executable"))
    done.append(f"Handler -> {app_dir}/morosa-run.desktop")
    with open(os.path.join(app_dir, "morosa-disk.desktop"), "w") as f:
        f.write(DISK_DESKTOP.format(exe=exe, icon=icon or "media-floppy"))
    done.append(f"Disk handler (Open with) -> {app_dir}/morosa-disk.desktop")
    menu_dir = os.path.join(data, "kio", "servicemenus")
    os.makedirs(menu_dir, exist_ok=True)
    for name, text in MENU_FILES.items():
        mp = os.path.join(menu_dir, name)
        with open(mp, "w") as f:
            f.write(text.format(exe=exe, icon=icon or "application-x-executable"))
        os.chmod(mp, 0o755)
    done.append(f"Dolphin right-click 'Amiga' menu -> {menu_dir}")
    widget = os.path.join(os.path.dirname(os.path.realpath(exe)), "desktop", "plasma", WIDGET_ID)
    if os.path.isdir(widget):                      # the Plasma widget: Add Widgets -> "Morosa Amiga"
        dest = os.path.join(data, "plasma", "plasmoids", WIDGET_ID)
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(widget, dest)
        done.append(f"Plasma widget 'Morosa Amiga' -> {dest}")
    bin_dir = os.path.expanduser("~/.local/bin")
    os.makedirs(bin_dir, exist_ok=True)
    link = os.path.join(bin_dir, "morosa-run")
    if os.path.islink(link) or not os.path.exists(link):
        if os.path.islink(link):
            os.remove(link)
        os.symlink(exe, link)
        done.append(f"Command -> {link}")
    for cmd in (["update-mime-database", os.path.join(data, "mime")],
                ["update-desktop-database", app_dir],
                ["xdg-mime", "default", "morosa-run.desktop", MIME_TYPE]):
        if shutil.which(cmd[0]):
            run(cmd, check=False)
            done.append("Ran " + " ".join(cmd))
        else:
            done.append(f"Skipped {cmd[0]} (not installed)")
    done += restart_dolphin(run)
    return done


def restart_dolphin(run=subprocess.run, sleep=time.sleep) -> list:  #vers 1
    """Dolphin keeps the menus it found when it started: refresh KDE's cache and quit every Dolphin
    (politely, then pkill, then pkill -9) so the Amiga menu loads when it is opened again."""
    def quiet(cmd):
        try:
            return run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except TypeError:                       # a stand-in run without those arguments (tests)
            return run(cmd, check=False)

    done = []
    if shutil.which("kbuildsycoca6"):
        quiet(["kbuildsycoca6"])
        done.append("Refreshed the KDE menu cache")
    if not shutil.which("pgrep") or getattr(quiet(["pgrep", "-x", "dolphin"]), "returncode", 1) != 0:
        return done
    if shutil.which("kquitapp6"):
        quiet(["kquitapp6", "dolphin"])
    for sig in ("-TERM", "-KILL"):
        sleep(1)
        if getattr(quiet(["pgrep", "-x", "dolphin"]), "returncode", 1) != 0:
            break
        quiet(["pkill", sig, "-x", "dolphin"])
    done.append("Closed Dolphin - open it again to see the Amiga menu")
    return done


def uninstall(run=subprocess.run) -> list:  #vers 4
    data = _data_home()
    done = []
    for p in (os.path.join(data, "mime", "packages", "morosa-amiga.xml"),
              os.path.join(data, "applications", "morosa-run.desktop"),
              os.path.join(data, "applications", "morosa-disk.desktop"),
              *[os.path.join(data, "kio", "servicemenus", n) for n in MENU_FILES],
              os.path.expanduser("~/.local/bin/morosa-run")):
        if os.path.lexists(p):
            os.remove(p)
            done.append(f"Removed {p}")
    widget = os.path.join(data, "plasma", "plasmoids", WIDGET_ID)
    if os.path.isdir(widget):
        shutil.rmtree(widget, ignore_errors=True)
        done.append(f"Removed {widget}")
    for cmd in (["update-mime-database", os.path.join(data, "mime")],
                ["update-desktop-database", os.path.join(data, "applications")]):
        if shutil.which(cmd[0]):
            run(cmd, check=False)
    done += restart_dolphin(run)
    return done


def binfmt_help(exe: str) -> str:  #vers 1
    """The root-only step that lets a terminal run Amiga programs directly (./SysInfo)."""
    return ("To run Amiga programs straight from a terminal, register them with binfmt_misc (needs root):\n"
            f"  echo ':amiga-hunk:M::\\x00\\x00\\x03\\xf3::{exe}:' | sudo tee /proc/sys/fs/binfmt_misc/register\n"
            "To make it permanent, put the part inside the quotes in /etc/binfmt.d/amiga-hunk.conf.\n"
            "Amiga programs then also need their execute bit: chmod +x PROGRAM")
