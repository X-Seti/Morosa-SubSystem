#this belongs in apps/board/chips/amiga_common.py - Version: 1
# X-Seti - December 24 2026 - Morosa - What the Amiga chip files share: activity and registers read from the running machine.

"""
Each chip file names its CHIP and points activity / registers at one of these, so an Agnus,
Fat Agnus and Alice read the machine the same way, and so on. Every function takes the machine.
"""

##Methods list -
# cpu_activity
# cpu_registers
# agnus_activity
# agnus_registers
# denise_activity
# denise_registers
# paula_activity
# paula_registers
# cia_activity
# cia_registers
# load
# rom_activity
# rom_registers
# ram_activity
# ram_registers
# none
# no_registers

DMA_BITS = (("BPL", 0x100), ("COP", 0x80), ("BLT", 0x40), ("SPR", 0x20), ("DSK", 0x10), ("AUD", 0xF))
INT_NAMES = ("TBE", "DSKBLK", "SOFT", "PORTS", "COPER", "VERTB", "BLIT", "AUD0", "AUD1", "AUD2", "AUD3", "RBF", "DSKSYN", "EXTER")


def load(m, name: str) -> float:  #vers 1
    """The status lights' load for a part (FD, HD, CD, RAM, CPU, HostFS)."""
    return getattr(m, "load_now", {}).get(name, 0.0)


def none(m):  #vers 1
    return 0.0


def no_registers(m) -> list:  #vers 1
    return [("Registers", "none the CPU can read; this chip works behind the others")]


def cpu_activity(m) -> float:  #vers 1
    return load(m, "CPU")


def cpu_registers(m) -> list:  #vers 1
    c, out = m.cpu.core, []
    out.append(("Core", m.cpu.core_name))
    out.append(("PC", f"{c.reg(16):08X}"))
    out.append(("SR", f"{c.reg(17):04X}"))
    out.append(("State", "stopped (waiting for an interrupt)" if c.stopped else "running"))
    out.append(("IRQ level", str(m.paula.level)))
    for row in range(2):
        out.append((("D0-D3", "D4-D7")[row], " ".join(f"{c.reg(row * 4 + i):08X}" for i in range(4))))
    for row in range(2):
        out.append((("A0-A3", "A4-A7")[row], " ".join(f"{c.reg(8 + row * 4 + i):08X}" for i in range(4))))
    return out


def agnus_activity(m) -> float:  #vers 1
    d = m.agnus.dmacon
    if not d & 0x200:
        return 0.0
    on = sum(1 for _, bit in DMA_BITS if d & bit)
    return min(1.0, on / 6 * 0.7 + (0.3 if m.blitter.busy else 0.0))


def agnus_registers(m) -> list:  #vers 1
    a, d = m.agnus, m.agnus.dmacon
    return [("Beam", f"line {a.vpos}, position {a.hpos}"), ("Frames", str(a.frames)),
            ("DMACON", f"{d:04X}  " + (" ".join(n for n, bit in DMA_BITS if d & bit) if d & 0x200 else "(DMA off)")),
            ("Blitter", "busy" if m.blitter.busy else "idle"),
            ("BLTCON0/1", f"{m.blitter.con0:04X} {m.blitter.con1:04X}"),
            ("Copper", f"list at {m.copper.lc1:06X}, now {m.copper.pc:06X}" + (", waiting" if m.copper.waiting else "")),
            ("Display fetch", f"DDFSTRT {a.ddfstrt:04X}  DDFSTOP {a.ddfstop:04X}")]


def denise_activity(m) -> float:  #vers 1
    b = m.denise.bplcon0
    planes = (b >> 12 & 7) | (8 if b & 0x10 else 0)
    return min(1.0, planes / (8 if hasattr(m.denise, "fmode") else 6)) if m.agnus.dmacon & 0x300 == 0x300 else 0.0


def denise_registers(m) -> list:  #vers 1
    dn, b = m.denise, m.denise.bplcon0
    planes = (b >> 12 & 7) | (8 if b & 0x10 else 0)
    mode = ("super-hires" if b & 0x40 else "hires" if b & 0x8000 else "lores") + (", HAM" if b & 0x800 else "") + (", dual playfield" if b & 0x400 else "")
    out = [("Planes", f"{planes} ({min(256, 1 << planes)} colours), {mode}"),
           ("BPLCON0-3", " ".join(f"{getattr(dn, 'bplcon%d' % i, 0):04X}" for i in range(4)))]
    if hasattr(dn, "fmode"):
        out.append(("FMODE", f"{dn.fmode:04X}"))
    if dn.color:
        out.append(("Colour 0", f"{dn.color[0] & 0xFFFFFF:06X}"))
    return out


def paula_activity(m) -> float:  #vers 1
    d = m.agnus.dmacon
    aud = bin(d & 0xF).count("1") / 4 if d & 0x200 else 0.0
    return min(1.0, max(aud, load(m, "FD")))


def paula_registers(m) -> list:  #vers 1
    p, d = m.paula, m.agnus.dmacon
    bits = lambda v: " ".join(n for i, n in enumerate(INT_NAMES) if v & (1 << i)) or "-"
    return [("INTENA", f"{p.intena:04X}  " + ("" if p.intena & 0x4000 else "(master off) ") + bits(p.intena)),
            ("INTREQ", f"{p.intreq:04X}  " + bits(p.intreq)),
            ("To the CPU", f"level {p.level}"),
            ("Sound DMA", " ".join(f"ch{i}" for i in range(4) if d & 0x200 and d & (1 << i)) or "off"),
            ("ADKCON", f"{p.adkcon:04X}"),
            ("Power LED", "bright" if getattr(p, "led", 0) else "dim")]


def cia_activity(which: str):  #vers 1
    def act(m) -> float:
        c = getattr(m, "cia" + which)
        return (0.5 if c.cra & 1 else 0.0) + (0.5 if c.crb & 1 else 0.0)
    return act


def cia_registers(which: str):  #vers 1
    def regs(m) -> list:
        c = getattr(m, "cia" + which)
        run = lambda cr: "running" if cr & 1 else "stopped"
        return [("Timer A", f"{c.cnt_a:04X} (latch {c.latch_a:04X}), {run(c.cra)}"),
                ("Timer B", f"{c.cnt_b:04X} (latch {c.latch_b:04X}), {run(c.crb)}"),
                ("Event counter", f"{c.tod:06X}"),
                ("Port A", f"{c.pra:02X} (directions {c.ddra:02X})"),
                ("Port B", f"{c.prb:02X} (directions {c.ddrb:02X})"),
                ("Interrupts", f"waiting {c.icr_data & 0x1F:02X}, enabled {c.icr_mask:02X}")]
    return regs


def rom_activity(m) -> float:  #vers 1
    pc = m.cpu.pc
    return 0.8 if 0xF80000 <= pc < 0x1000000 and not m.cpu.stopped else 0.0


def rom_registers(m) -> list:  #vers 1
    pc = m.cpu.pc
    return [("Address", "F80000 - FFFFFF"),
            ("CPU now", ("running in ROM" if 0xF80000 <= pc < 0x1000000 else "running in RAM") + f" at {pc:06X}")]


def ram_activity(m) -> float:  #vers 1
    d = m.agnus.dmacon
    return min(1.0, bin(d & 0x1FF).count("1") / 9 + (0.3 if m.blitter.busy else 0)) if d & 0x200 else 0.0


def ram_registers(m) -> list:  #vers 1
    return [("Chip RAM in all", f"{len(m.agnus.chip) // 1024} KB"), ("Address", f"000000 - {len(m.agnus.chip) - 1:06X}")]
