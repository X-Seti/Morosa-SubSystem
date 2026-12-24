#this belongs in apps/board/chips/kickstart_rom.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Kickstart ROM, one of two 16-bit halves.

##Methods list -
# activity
# registers

CHIP = {
    "id": "kickstart_rom", "name": "Kickstart", "part": "27C400", "maker": "Commodore",
    "package": "DIP-40", "role": "ROM",
    "about": "Kickstart, the Amiga's operating system core, in two 16-bit ROMs (Commodore parts 391523-01 and 391524-01 for 3.1) read side by side as one "
             "32-bit ROM: exec, graphics, intuition, the disk and file system code and the boot screen.",
    "code": "apps/hardware/amiga.py (mapped at F80000)",
}


def activity(m) -> float:  #vers 1
    pc = m.cpu.pc
    return 0.8 if 0xF80000 <= pc < 0x1000000 and not m.cpu.stopped else 0.0


def registers(m) -> list:  #vers 1
    pc = m.cpu.pc
    return [("Address", "F80000 - FFFFFF (512 KB)"),
            ("CPU now", ("running in ROM" if 0xF80000 <= pc < 0x1000000 else "running in RAM") + f" at {pc:06X}")]
