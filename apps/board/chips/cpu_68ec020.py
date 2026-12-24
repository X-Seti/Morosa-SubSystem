#this belongs in apps/board/chips/cpu_68ec020.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Motorola 68EC020, the A1200's CPU.

##Methods list -
# activity
# registers

CHIP = {
    "id": "cpu_68ec020", "name": "68EC020", "part": "MC68EC020FG16", "maker": "Motorola",
    "package": "QFP-100", "role": "CPU",
    "about": "The processor. It runs Kickstart and every program. The EC version has 24 address lines, "
             "so it sees 16 MB, and no memory management unit. In the A1200 it runs at 14 MHz.",
    "code": "apps/core/m68k.py (core: Musashi in C, or the m68k Rust core with its JIT)",
}


def activity(m) -> float:  #vers 1
    return m.load_now.get("CPU", 0.0) if hasattr(m, "load_now") else 0.0


def registers(m) -> list:  #vers 1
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
