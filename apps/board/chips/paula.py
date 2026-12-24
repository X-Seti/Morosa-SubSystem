#this belongs in apps/board/chips/paula.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Paula: sound, disk, serial, interrupts.

##Methods list -
# activity
# registers

CHIP = {
    "id": "paula", "name": "Paula", "part": "391077-01 (8364)", "maker": "Commodore MOS",
    "package": "DIP-48", "role": "Sound, disk, interrupts",
    "about": "The ears and the doorbell. Paula plays the four 8-bit sound channels (two left, two right), "
             "reads and writes the floppy disk's raw data, runs the serial port and the paddles, and "
             "collects every interrupt request in the machine and passes the highest one to the CPU.",
    "code": "apps/hardware/paula.py, disk.py",
}


def activity(m) -> float:  #vers 1
    d = m.agnus.dmacon
    aud = bin(d & 0xF).count("1") / 4 if d & 0x200 else 0.0
    disk = m.load_now.get("FD", 0.0) if hasattr(m, "load_now") else 0.0
    return min(1.0, max(aud, disk))


def registers(m) -> list:  #vers 1
    p, d = m.paula, m.agnus.dmacon
    names = ("TBE", "DSKBLK", "SOFT", "PORTS", "COPER", "VERTB", "BLIT", "AUD0", "AUD1", "AUD2", "AUD3", "RBF", "DSKSYN", "EXTER")
    bits = lambda v: " ".join(n for i, n in enumerate(names) if v & (1 << i)) or "-"
    return [("INTENA", f"{p.intena:04X}  " + ("" if p.intena & 0x4000 else "(master off) ") + bits(p.intena)),
            ("INTREQ", f"{p.intreq:04X}  " + bits(p.intreq)),
            ("To the CPU", f"level {p.level}"),
            ("Sound DMA", " ".join(f"ch{i}" for i in range(4) if d & 0x200 and d & (1 << i)) or "off"),
            ("ADKCON", f"{p.adkcon:04X}"),
            ("Power LED", "bright" if getattr(p, "led", 0) else "dim")]
