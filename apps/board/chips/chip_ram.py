#this belongs in apps/board/chips/chip_ram.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Chip RAM, shared by the CPU and the custom chips.

##Methods list -
# activity
# registers

CHIP = {
    "id": "chip_ram", "name": "Chip RAM", "part": "256K x 16 DRAM", "maker": "",
    "package": "SOJ-40", "role": "Chip memory",
    "about": "The 2 MB of chip RAM, made of four 256K x 16 DRAMs. The CPU and Alice share it: everything "
             "on screen, every sound sample and every disk track passes through here, and Alice decides "
             "who gets each memory slot.",
    "code": "apps/methods/bus.py (chip RAM is a bytearray Alice and the CPU share)",
}


def activity(m) -> float:  #vers 1
    d = m.agnus.dmacon
    return min(1.0, bin(d & 0x1FF).count("1") / 9 + (0.3 if m.blitter.busy else 0)) if d & 0x200 else 0.0


def registers(m) -> list:  #vers 1
    return [("Size", f"{len(m.agnus.chip) // 1024} KB"), ("Address", f"000000 - {len(m.agnus.chip) - 1:06X}")]
