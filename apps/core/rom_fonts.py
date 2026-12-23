#this belongs in apps/core/rom_fonts.py - Version: 1
# X-Seti - December 23 2026 - Morosa - topaz from the user's own Kickstart ROM.

"""
ROM fonts - finds the topaz.font TextFont structures inside a Kickstart ROM the user owns and gives
their glyphs to Morosa's built-in fonts, so text looks exactly like an Amiga's. Nothing is copied
into Morosa; without a ROM the built-in fonts fall back to apps/core/font8x8.py.
ROMs tried: the ones the machine profiles use, then the Kickstart ROM folder (config.roms_dir()).
"""

##Methods list -
# RomFont
# RomFont.rows
# candidate_roms
# find_fonts
# rom_font

import os
import struct

_CACHE = {}


class RomFont:
    """One topaz size: rows(ch) gives row bit masks, leftmost pixel in the highest bit of width."""

    def __init__(self, height: int, width: int, baseline: int, lo: int, hi: int, data: bytes, modulo: int,
                 loc: list):  #vers 1
        self.height, self.width, self.baseline = height, width, baseline
        self.lo, self.hi, self.data, self.modulo, self.loc = lo, hi, data, modulo, loc

    def rows(self, ch: int) -> list:  #vers 1
        i = ch - self.lo if self.lo <= ch <= self.hi else self.hi - self.lo + 1
        if i >= len(self.loc):
            i = len(self.loc) - 1
        off, w = self.loc[i]
        out = []
        for r in range(self.height):
            row = self.data[r * self.modulo:(r + 1) * self.modulo]
            v = 0
            for k in range(self.width):
                bit = off + k
                on = k < w and bit >> 3 < len(row) and row[bit >> 3] & (0x80 >> (bit & 7))
                v = v << 1 | (1 if on else 0)
            out.append(v)
        return out


def find_fonts(rom: bytes) -> dict:  #vers 1
    """{height: RomFont} for every topaz.font in a Kickstart ROM image (256K or 512K)."""
    if len(rom) not in (0x40000, 0x80000):
        return {}
    base = 0xF80000 if len(rom) == 0x80000 else 0xFC0000
    end = 0x1000000
    r16 = lambda o: struct.unpack_from(">H", rom, o)[0]
    r32 = lambda o: struct.unpack_from(">I", rom, o)[0]
    inrom = lambda a: base <= a < end
    fonts = {}
    start = 0
    while True:
        at = rom.find(b"topaz.font\0", start)
        if at < 0:
            break
        start = at + 1
        name = base + at
        for o in range(0, len(rom) - 52, 2):
            if r32(o + 10) != name:
                continue
            h, w, bl, lo, hi = r16(o + 20), r16(o + 24), r16(o + 26), rom[o + 32], rom[o + 33]
            data, mod, loc = r32(o + 34), r16(o + 38), r32(o + 40)
            if not (6 <= h <= 16 and 4 <= w <= 16 and bl < h and lo <= hi and inrom(data) and inrom(loc) and mod):
                continue
            n = hi - lo + 2
            lo_t = loc - base
            if lo_t + n * 4 > len(rom) or data - base + mod * h > len(rom):
                continue
            locs = [(r16(lo_t + i * 4), r16(lo_t + i * 4 + 2)) for i in range(n)]
            glyphs = rom[data - base:data - base + mod * h]
            fonts.setdefault(h, RomFont(h, w, bl, lo, hi, glyphs, mod, locs))
    return fonts


def candidate_roms() -> list:  #vers 1
    """Kickstart ROM files to look in: the profiles' ROMs first, then the ROM folder (newest Kickstarts first)."""
    out = []
    try:
        from apps.methods import config
        for p in config.profiles().values():
            r = p.get("rom", "") if isinstance(p, dict) else ""
            if r and os.path.isfile(r) and r not in out:
                out.append(r)
        folder = config.roms_dir()
    except Exception:
        folder = ""
    if folder and os.path.isdir(folder):
        files = []
        for root, _dirs, names in os.walk(folder):
            for n in names:
                p = os.path.join(root, n)
                try:
                    if os.path.getsize(p) in (0x40000, 0x80000) and p not in out:
                        files.append(p)
                except OSError:
                    pass
        out += sorted(files, key=lambda p: ("3." not in p and "47." not in p, p))
    extra = os.environ.get("MOROSA_ROM", "")
    if extra:
        out.insert(0, extra)
    return out


def rom_font(height: int):  #vers 1
    """RomFont for topaz at this height from the first ROM that has one, or None."""
    if "fonts" not in _CACHE:
        _CACHE["fonts"] = {}
        for path in candidate_roms()[:20]:
            try:
                with open(path, "rb") as f:
                    fonts = find_fonts(f.read())
            except OSError:
                continue
            for h, font in fonts.items():
                _CACHE["fonts"].setdefault(h, font)
            if 8 in _CACHE["fonts"]:
                break
    return _CACHE["fonts"].get(height)
