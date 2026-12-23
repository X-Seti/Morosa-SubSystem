#this belongs in apps/methods/vault_fill.py - Version: 1
# X-Seti - December 23 2026 - Morosa - Fill empty and missing floppies of disk sets from a games vault.

"""
Morosa vault fill - morosa-run --fill-from-vault FOLDER looks at the floppy sets in FOLDER
("(Disk 2 of 4)" names), finds empty (0 byte) disk files and disks missing from a set, and copies
them from the vault folders: the vault disk of the same set and number whose tags ([cr ...], [t ...])
are closest. Zipped vault disks are unpacked to plain .adf. A file that already holds data is never
touched. The vault name may add a subtitle ("Turrican II - The Final Fight" for "Turrican II").
"""

##Methods list -
# _local_name
# fill
# vault_index

import os
import re
import zipfile

from apps.methods.disk_boot import _disk_info

VAULT_ENDINGS = (".zip", ".adf", ".adz")


def _info(name: str):
    return _disk_info(re.sub(r"(?i)\.(zip|adf|adz)$", "", name) + ".adf")


def vault_index(folders: list, depth: int = 3) -> dict:  #vers 1
    """(set key, disk number) -> [(tags, path)] for every numbered disk in the vault folders."""
    out = {}
    for top in folders:
        top = os.path.abspath(top)
        for root, dirs, files in os.walk(top):
            if root[len(top):].count(os.sep) >= depth:
                dirs[:] = []
            for f in files:
                if f.lower().endswith(VAULT_ENDINGS):
                    i = _info(f)
                    if i:
                        out.setdefault((i[0], i[1]), []).append((i[2], os.path.join(root, f)))
    return out


def _best(vault: dict, key: str, num: int, tags: set, loose: bool):
    c = vault.get((key, num), [])
    if not c and loose:                       # "Turrican II" here, "Turrican II - The Final Fight" in the vault
        words, total = set(key.split("/")[0].split()), key.split("/")[-1]
        c = [t for (k, n), lst in vault.items() if n == num and "/" in k and k.split("/")[-1] == total
             and words <= set(k.split("/")[0].split()) for t in lst]
    if not c:
        return None
    return max(c, key=lambda t: (2 * len(tags & t[0]) - len(tags ^ t[0]), -len(t[1])))[1]


_TOSEC = re.compile(r"(?i)\(disk\s*\d+\s*of\s*(\d+)[^)\]]*[)\]](\s*\([^)]*\))?")


def _local_name(sibling: str, src: str, n: int) -> str:
    """A name for disk n in the style of a disk already in the folder, with the vault disk's own label
    ("(Track Disk 1)"), so the set lookup sees it as part of that set."""
    v = _TOSEC.search(os.path.basename(src))
    label = (v.group(2) or "") if v else ""
    m = _TOSEC.search(sibling)
    name = sibling[:m.start()] + f"(Disk {n} of {m.group(1)}){label}" + sibling[m.end():]
    return os.path.splitext(name)[0] + ".adf"


def _copy(src: str, dest: str) -> str:
    if src.lower().endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            disks = [n for n in z.namelist() if n.lower().endswith((".adf", ".adz"))]
            if len(disks) != 1:
                return f"skipped: the zip holds {len(disks)} disks"
            data = z.read(disks[0])
    else:
        with open(src, "rb") as f:
            data = f.read()
    if not data:
        return "skipped: empty in the vault too"
    with open(dest, "wb") as f:
        f.write(data)
    return f"copied ({len(data) // 1024}K)"


def fill(folder: str, vault_folders: list, apply: bool = True) -> list:  #vers 1
    """Lines saying what was (or, with apply False, would be) filled and what the vault doesn't have."""
    folder = os.path.abspath(folder)
    vault = vault_index(vault_folders)
    local = {}                                # set key -> {number: (tags, name, size)}
    names = sorted(f for f in os.listdir(folder) if f.lower().endswith((".adf", ".adz")))
    for f in names:
        i = _disk_info(f)
        if not i:
            continue
        size = os.path.getsize(os.path.join(folder, f))
        cur = local.setdefault(i[0], {}).get(i[1])
        if cur is None or cur[2] == 0:
            local[i[0]][i[1]] = (i[2], f, size)
    todo = []                                 # (why, title, n, total, src, dest)
    for key, disks in local.items():
        if "/" not in key:                    # only "(Disk n of N)" sets say how many disks they have
            continue
        total = int(key.rsplit("/", 1)[1])
        tags = next(iter(disks.values()))[0]
        for n in range(1, total + 1):
            have = disks.get(n)
            if have and have[2] > 0:
                continue
            src = _best(vault, key, n, have[0] if have else tags, True)
            dest = ""
            if have:
                dest = os.path.join(folder, have[1])
            elif src and _info(os.path.basename(src))[0] == key:
                dest = os.path.join(folder, re.sub(r"(?i)\.zip$", ".adf", os.path.basename(src)))
            elif src:                         # found under a longer title: named like the rest of the set
                sibling = next(v[1] for v in disks.values() if _TOSEC.search(v[1]))
                dest = os.path.join(folder, _local_name(sibling, src, n))
            todo.append(("empty" if have else "missing", key, n, total, src, dest))
    for f in names:                           # every empty file, also where another version of it is fine
        p = os.path.join(folder, f)
        if os.path.getsize(p) == 0 and not any(t[5] == p for t in todo):
            i = _disk_info(f)
            if i:
                total = int(i[0].rsplit("/", 1)[1]) if "/" in i[0] else 0
                todo.append(("empty", i[0], i[1], total, _best(vault, i[0], i[1], i[2], True), p))
    out = []
    for why, key, n, total, src, dest in sorted(todo, key=lambda t: (t[1], t[2])):
        what = f"{why}: disk {n}" + (f" of {total}" if total else "") + f" - {os.path.basename(dest) or key}"
        if not src:
            out.append(what + " - not in the vault")
            continue
        if not apply:
            out.append(what + f" - would copy from {src}")
            continue
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            out.append(what + " - already there, left alone")
            continue
        out.append(what + " - " + _copy(src, dest))
    return out or ["Every disk set in this folder is complete."]
