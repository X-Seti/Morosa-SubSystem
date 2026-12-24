#this belongs in apps/board/boards/a1200.py - Version: 1
# X-Seti - December 24 2026 - Morosa - The A1200 board: where its chips sit and which buses join them.

"""
A1200 motherboard, seen from above with the back edge (the ports) at the top. Millimetres from the
top-left corner. The placement is approximate for now: the chips are in their real neighbourhoods,
not at measured positions. Budgie (the CPU to chip bus bridge) and the smaller logic are not drawn yet.
"""

BOARD = {
    "name": "Amiga 1200",
    "presets": ("A1200",),
    "size": (330.0, 215.0),
    "note": "Placement approximate",
    "chips": [
        # key, chip file, centre x, y, rotation, label under it
        ("cia_a", "cia_a", 140, 32, 0, "CIA-A"),
        ("cia_b", "cia_b", 175, 32, 0, "CIA-B"),
        ("paula", "paula", 245, 40, 90, "Paula"),
        ("lisa", "lisa", 105, 72, 0, "Lisa"),
        ("alice", "alice", 160, 100, 0, "Alice"),
        ("ram0", "chip_ram", 50, 95, 0, "RAM"),
        ("ram1", "chip_ram", 68, 95, 0, "RAM"),
        ("ram2", "chip_ram", 50, 130, 0, "RAM"),
        ("ram3", "chip_ram", 68, 130, 0, "RAM"),
        ("cpu", "cpu_68ec020", 245, 105, 0, "CPU"),
        ("rom_hi", "kickstart_rom", 215, 165, 0, "ROM hi"),
        ("rom_lo", "kickstart_rom", 240, 165, 0, "ROM lo"),
        ("gayle", "gayle", 115, 160, 0, "Gayle"),
    ],
    # buses: name, colour, the chip keys it joins (drawn from the first to each of the others)
    "buses": [
        ("CPU bus: address and data", "#FF8C00", ["cpu", "rom_hi", "rom_lo", "gayle", "cia_a", "cia_b", "alice"]),
        ("Chip bus: chip RAM data and the register address (RGA)", "#0078FF", ["alice", "lisa", "paula", "ram0", "ram1", "ram2", "ram3"]),
        ("Interrupts: requests to Paula, the level to the CPU", "#FF3C3C", ["paula", "cpu", "cia_a", "cia_b", "gayle"]),
    ],
}
