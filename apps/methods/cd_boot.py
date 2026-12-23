#this belongs in apps/methods/cd_boot.py - Version: 3
# X-Seti - December 23 2026 - Morosa - Boot CD32 and CDTV discs from the desktop.

"""
Morosa CD boot - morosa-run Game.iso / .cue / .ccd / .img boots the disc on a CD32 or CDTV.
Discs packed in .7z, .zip or .rar are unpacked once into ~/.cache/morosa/discs/ and reused.
CD32 or CDTV: "CDTV" in the disc's name or folder means CDTV, anything else CD32 (it plays most
CDTV discs too); --profile picks a saved profile instead. With no saved CD32 / CDTV profile,
one is made from the ROMs found next to the ROMs the saved profiles use.
"""

##Methods list -
# _clean
# _ext_version
# disc_image
# find_roms
# is_disc
# kind_for
# make_profile
# needs_fast
# pick_cd_profile
# unpack

import os
import shutil
import subprocess
import zipfile

IMAGE_ENDINGS = (".cue", ".ccd", ".iso", ".img", ".bin")
ARCHIVE_ENDINGS = (".7z", ".zip", ".rar")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "morosa", "discs")


def is_disc(path: str) -> bool:  #vers 1
    """A CD image, or an archive with one in it (archives are looked inside only when unpacked)."""
    p = path.lower()
    if p.endswith((".cue", ".ccd", ".iso")):
        return True
    if p.endswith((".img", ".bin")):
        from apps.hardware import cdimage
        return cdimage.is_cd_image(path) or os.path.exists(os.path.splitext(path)[0] + ".cue") \
            or os.path.exists(os.path.splitext(path)[0] + ".ccd")
    return False


def unpack(archive: str) -> str:  #vers 1
    """Unpack an archive into the cache (once); returns the folder."""
    stem = os.path.splitext(os.path.basename(archive))[0]
    dest = os.path.join(CACHE, stem)
    mark = os.path.join(dest, ".morosa-unpacked")
    if os.path.exists(mark) and os.path.getmtime(mark) >= os.path.getmtime(archive):
        return dest
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    low = archive.lower()
    if low.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest)
    else:
        tools = [["7z", "x", "-y", "-o" + dest, archive], ["7za", "x", "-y", "-o" + dest, archive],
                 ["bsdtar", "-xf", archive, "-C", dest]]
        if low.endswith(".rar"):
            tools.insert(0, ["unrar", "x", "-o+", archive, dest + "/"])
        for cmd in tools:
            if shutil.which(cmd[0]) and subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                                         stderr=subprocess.DEVNULL).returncode == 0:
                break
        else:
            try:
                import py7zr
                with py7zr.SevenZipFile(archive) as z:
                    z.extractall(dest)
            except ImportError:
                shutil.rmtree(dest, ignore_errors=True)
                raise ValueError(f"Can't unpack {os.path.basename(archive)}: install 7-Zip (p7zip / 7zip), "
                                 "libarchive (bsdtar) or unrar")
    open(mark, "w").close()
    return dest


def disc_image(path: str) -> str:  #vers 1
    """The image to put in the drive: path itself, or the best one inside a folder or an archive.
    .cue first (it knows the audio tracks), then .ccd's .img, then .iso, then a lone .img / .bin."""
    if path.lower().endswith(ARCHIVE_ENDINGS):
        path = unpack(path)
    if not os.path.isdir(path):
        if path.lower().endswith(".ccd"):                 # CloneCD: the data is in the .img beside it
            img = os.path.splitext(path)[0] + ".img"
            if os.path.exists(img):
                return img
        return path
    found = {}
    for root, _dirs, files in os.walk(path):
        for f in sorted(files):
            ext = os.path.splitext(f)[1].lower()
            if ext in IMAGE_ENDINGS:
                found.setdefault(ext, os.path.join(root, f))
    for ext in IMAGE_ENDINGS:
        if ext in found:
            return disc_image(found[ext])
    raise ValueError(f"No CD image (.cue, .ccd, .iso, .img or .bin) in {os.path.basename(path)}")


def needs_fast(image: str) -> bool:  #vers 1
    """True for discs that are floppy games put on CD: WHDLoad on the disc, or one Amiga program over
    1.5 MB. They need Fast RAM; retail CD32 discs must run without it (many put graphics in any memory,
    which only works when all memory is chip)."""
    from apps.hardware import cdimage
    try:
        cd = cdimage.CDImage(image)
    except (OSError, ValueError):
        return False
    try:
        pvd = cd.read(16)
        if not pvd or pvd[1:6] != b"CD001":
            return False
        todo = [(int.from_bytes(pvd[158:162], "little"), int.from_bytes(pvd[166:170], "little"), 0)]
        seen = 0
        while todo and seen < 64:
            lba, size, depth = todo.pop()
            seen += 1
            data = b"".join(cd.read(lba + i) or b"" for i in range((size + 2047) // 2048))
            o = 0
            while o < len(data):
                n = data[o]
                if n == 0:
                    o = (o // 2048 + 1) * 2048
                    continue
                rec = data[o:o + n]
                o += n
                name = rec[33:33 + rec[32]].split(b";")[0].decode("latin-1").lower()
                at, length, isdir = int.from_bytes(rec[2:6], "little"), int.from_bytes(rec[10:14], "little"), rec[25] & 2
                if name in ("\x00", "\x01"):
                    continue
                if isdir:
                    if depth < 2:
                        todo.append((at, length, depth + 1))
                elif name.startswith("whdload"):
                    return True
                elif length > 1536 * 1024 and (cd.read(at) or b"")[:4] == b"\x00\x00\x03\xf3":
                    return True
        return False
    finally:
        cd.close()


def kind_for(path: str) -> str:  #vers 1
    """CD32 or CDTV from the disc's name and folder."""
    name = os.path.abspath(path).lower()
    tail = os.path.basename(name)
    if "cd32" in tail:
        return "CD32"
    if "cdtv" in tail or "cdtv" in os.path.basename(os.path.dirname(name)):
        return "CDTV"
    return "CD32"


def _ks_version(data: bytes):
    """(version, revision) of a Kickstart image (its first 16 bytes are enough), None if it isn't one."""
    if data[:2] not in (b"\x11\x11", b"\x11\x14"):
        return None
    return int.from_bytes(data[12:14], "big"), int.from_bytes(data[14:16], "big")


def _clean(low: str) -> int:
    """Lower for patched, hacked or overdumped ROM files: they are a last choice."""
    return -sum(t in low for t in ("[h", "[o", "[b", "[m", "[t", "relokick", "hyperion", "beta"))


def _ext_version(low: str) -> float:
    """The extended ROM's version from its name (v2.3, v2.07, rev 40.60 ...), 0 when there is none."""
    import re
    for m in re.finditer(r"(?:v|rev\s*)(\d+\.\d+)", low):
        return float(m.group(1))
    return 0.0


def find_roms(kind: str, folders: list) -> tuple:  #vers 3
    """(kickstart, extended) ROM files for a CD32 or CDTV from the folders; '' for what's missing.
    CD32: Kickstart 40.60 and the 512K CD32 extended ROM, or the 1 MB combined ROM (then extended '').
    CDTV: Kickstart 1.3 (34.5) and a 256K CDTV extended ROM, 1.x or 2.x (the CDTV-CR's 3.x and
    later AmigaOS ROMs are not for a CDTV); clean dumps before patched ones, the newest version first."""
    ks = []                                              # (score, path)
    ext = []
    combined = ""
    tag = kind.lower()
    for d in folders:
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            low = f.lower()
            if not low.endswith((".rom", ".bin")) or not os.path.isfile(p):
                continue
            size = os.path.getsize(p)
            if kind == "CD32" and size == 0x100000 and "cd32" in low and _clean(low) == 0 and not combined:
                combined = p
                continue
            with open(p, "rb") as fh:
                v = _ks_version(fh.read(16))
            if tag in low and "ext" in low:
                ver = _ext_version(low)
                ok = size == 0x80000 if kind == "CD32" else (size == 0x40000 and 1.0 <= ver < 3.0
                                                             and "cdtv-cr" not in low)
                if ok:
                    ext.append(((_clean(low), ver, "[!]" in low), p))
                continue
            if size in (0x40000, 0x80000) and v == ((40, 60) if kind == "CD32" else (34, 5)):
                ks.append(((_clean(low), "[!]" in low, tag in low, "a500" in low), p))
    ks_best = max(ks)[1] if ks else ""
    ext_best = max(ext)[1] if ext else ""
    if kind == "CD32" and combined and not (ks_best and ext_best):
        return combined, ""
    return ks_best, ext_best


def _rom_folders() -> list:
    from apps.methods import config
    folders = []
    for p in config.profiles().values():
        for key in ("rom", "ext_rom"):
            d = os.path.dirname(p.get(key, "") or "")
            if d and d not in folders:
                folders.append(d)
    for d in config._load().get("rom_dirs", []) + [os.path.join(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))), "roms")]:
        if d not in folders:
            folders.append(d)
    return folders


def make_profile(kind: str) -> dict:  #vers 3
    """A CD32 / CDTV profile from the ROMs found; ValueError saying what's missing."""
    from apps.methods import config
    ks, ext = find_roms(kind, _rom_folders())
    need = "Kickstart 3.1 (40.60, the CD32 one) and the CD32 extended ROM" if kind == "CD32" \
        else "Kickstart 1.3 (34.5) and a CDTV extended ROM"
    if not ks:
        raise ValueError(f"No {kind} ROMs found. A {kind} needs {need}. Put them in the folder with your other "
                         f"Kickstart ROMs, or make a {kind} profile in Morosa (python3 Morosa.py).")
    if kind == "CDTV" and not ext:
        raise ValueError(f"Found Kickstart 1.3 but no CDTV extended ROM. A CDTV needs {need}.")
    if kind == "CD32" and not ext and os.path.getsize(ks) != 0x100000:
        raise ValueError(f"Found Kickstart 40.60 but no CD32 extended ROM. A CD32 needs {need}.")
    p = dict(config.PROFILE_DEFAULT)
    p.update({"preset": kind, "rom": ks, "ext_rom": ext})
    if kind == "CD32":
        p["port1"] = "cd32"       # a CD32 pad in port 2
    return p


def pick_cd_profile(kind: str, name: str = "") -> tuple:  #vers 1
    """(name, profile): --profile NAME, else a saved profile of that kind with its ROM, else one made
    from the ROMs found."""
    from apps.methods import config
    profiles = config.profiles()
    if name:
        if name not in profiles:
            raise ValueError(f"No machine profile called '{name}'. Profiles: {', '.join(profiles) or 'none yet'}.")
        return name, profiles[name]
    for n, p in profiles.items():
        if p.get("preset") == kind and p.get("rom") and os.path.isfile(p["rom"]):
            return n, p
    return f"{kind} (ROMs found)", make_profile(kind)
