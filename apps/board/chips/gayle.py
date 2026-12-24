#this belongs in apps/board/chips/gayle.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Gayle: address decoding, IDE and PCMCIA.

##Methods list -
# activity
# registers

CHIP = {
    "id": "gayle", "name": "Gayle", "part": "391424-01", "maker": "Commodore",
    "package": "PLCC-84", "role": "IDE, PCMCIA, glue",
    "about": "The receptionist. Gayle decodes addresses (which chip answers which address), runs the IDE "
             "hard disk port and the PCMCIA card slot, and reports their interrupts.",
    "code": "apps/hardware/gary.py (Gayle), ide.py",
}


def activity(m) -> float:  #vers 1
    return m.load_now.get("HD", 0.0) if hasattr(m, "load_now") else 0.0


def registers(m) -> list:  #vers 1
    g = m.gayle
    if g is None:
        return [("Gayle", "not in this machine")]
    return [("ID", f"{g.gid:02X}"), ("Interrupt bits", f"{g.irqreg:02X}" if hasattr(g, "irqreg") else "-"),
            ("Enabled", f"{g.inten:02X}" if hasattr(g, "inten") else "-")]
