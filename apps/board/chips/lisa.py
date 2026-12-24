#this belongs in apps/board/chips/lisa.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Lisa, the AGA Denise: the display.

##Methods list -
# activity
# registers

CHIP = {
    "id": "lisa", "name": "Lisa", "part": "391227-01 (4203)", "maker": "Commodore MOS",
    "package": "PLCC-84", "role": "Display",
    "about": "The painter. Alice hands Lisa the bitplane data; Lisa turns it into colours, up to 8 planes "
             "(256 colours) from a palette of 16.8 million, adds the sprites (the mouse pointer is one) and "
             "notices when sprites and playfields collide. She also reads the mouse counters.",
    "code": "apps/hardware/lisa.py (on top of denise.py)",
}


def activity(m) -> float:  #vers 1
    b = m.denise.bplcon0
    planes = (b >> 12 & 7) | (8 if b & 0x10 else 0)
    return min(1.0, planes / 8) if m.agnus.dmacon & 0x300 == 0x300 else 0.0


def registers(m) -> list:  #vers 1
    dn, b = m.denise, m.denise.bplcon0
    planes = (b >> 12 & 7) | (8 if b & 0x10 else 0)
    mode = ("super-hires" if b & 0x40 else "hires" if b & 0x8000 else "lores") + (", HAM" if b & 0x800 else "") + (", dual playfield" if b & 0x400 else "")
    out = [("Planes", f"{planes} ({min(256, 1 << planes)} colours), {mode}"),
           ("BPLCON0-3", " ".join(f"{getattr(dn, 'bplcon%d' % i, 0):04X}" for i in range(4))),
           ("FMODE", f"{getattr(dn, 'fmode', 0):04X}"),
           ("Colour 0", f"{dn.color[0] & 0xFFFFFF:06X}" if dn.color else "-")]
    return out
