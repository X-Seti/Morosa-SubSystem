#this belongs in apps/board/chips/alice.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Alice, the AGA Agnus: DMA, copper, blitter, beam.

##Methods list -
# activity
# registers

DMA_BITS = (("BPL", 0x100), ("COP", 0x80), ("BLT", 0x40), ("SPR", 0x20), ("DSK", 0x10), ("AUD", 0xF))

CHIP = {
    "id": "alice", "name": "Alice", "part": "391010-01 (8374)", "maker": "Commodore MOS",
    "package": "PLCC-84", "role": "DMA, copper, blitter",
    "about": "The traffic controller. Alice owns chip RAM: she fetches the picture for Lisa, the sound for "
             "Paula and the disk data, runs the copper (a tiny processor that changes registers in time "
             "with the beam) and the blitter (which copies and combines blocks of graphics). She also counts "
             "the beam position, line by line, that the whole machine keeps time by.",
    "code": "apps/hardware/agnus.py, blitter.py, copper.py",
}


def activity(m) -> float:  #vers 1
    d = m.agnus.dmacon
    if not d & 0x200:
        return 0.0
    on = sum(1 for _, bit in DMA_BITS if d & bit)
    return min(1.0, on / 6 * 0.7 + (0.3 if m.blitter.busy else 0.0))


def registers(m) -> list:  #vers 1
    a, d = m.agnus, m.agnus.dmacon
    out = [("Beam", f"line {a.vpos}, position {a.hpos}"), ("Frames", str(a.frames)),
           ("DMACON", f"{d:04X}  " + (" ".join(n for n, bit in DMA_BITS if d & bit) if d & 0x200 else "(DMA off)")),
           ("Blitter", "busy" if m.blitter.busy else "idle"),
           ("BLTCON0/1", f"{m.blitter.con0:04X} {m.blitter.con1:04X}"),
           ("Copper", f"list at {m.copper.lc1:06X}, now {m.copper.pc:06X}" + (", waiting" if m.copper.waiting else "")),
           ("Display window", f"DDFSTRT {a.ddfstrt:04X}  DDFSTOP {a.ddfstop:04X}")]
    return out
