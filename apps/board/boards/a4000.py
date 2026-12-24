#this belongs in apps/board/boards/a4000.py - Version: 1
# X-Seti - December 24 2026 - Morosa - The Amiga 4000 board: where its chips sit and which buses join them.

"""
Amiga 4000 motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board.
"""

BOARD = {'name': 'Amiga 4000',
 'presets': ('A4000', 'A4000D', 'A4000T'),
 'size': (340.0, 300.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 50, 60, 90, 'CIA-A'),
           ('cia_b', 'cia_b', 50, 92, 90, 'CIA-B'),
           ('agnus', 'alice', 150, 120, 0, 'Alice'),
           ('disp', 'lisa', 205, 120, 0, 'Lisa'),
           ('paula', 'paula', 260, 75, 90, 'Paula'),
           ('cpu', 'cpu_68040', 275, 225, 0, '68040'),
           ('fat_gary', 'fat_gary', 120, 175, 0, 'Gary', {'check': True}),
           ('ramsey', 'ramsey', 175, 175, 0, 'Ramsey', {'check': True}),
           ('buster', 'buster', 230, 175, 0, 'Super Buster', {'part': 'Super Buster 390539'}),
           ('rom_hi', 'kickstart_rom', 95, 240, 90, 'ROM hi'),
           ('rom_lo', 'kickstart_rom', 95, 262, 90, 'ROM lo'),
           ('ram0', 'chip_ram', 140, 230, 0, 'RAM', {'package': 'SOJ-40', 'part': 'chip RAM', 'check': True}),
           ('ram1', 'chip_ram', 154, 230, 0, 'RAM', {'package': 'SOJ-40', 'part': 'chip RAM', 'check': True}),
           ('ram2', 'chip_ram', 168, 230, 0, 'RAM', {'package': 'SOJ-40', 'part': 'chip RAM', 'check': True}),
           ('ram3', 'chip_ram', 182, 230, 0, 'RAM', {'package': 'SOJ-40', 'part': 'chip RAM', 'check': True})],
 'connectors': [('CPU slot: A3640 card (68040)', 240, 195, 90, 70),
                ('Zorro III and ISA slots (daughterboard)', 0, 280, 220, 20),
                ('Fast RAM SIMMs', 300, 40, 35, 120),
                ('IDE (40-pin)', 20, 140, 45, 8),
                ('Video slot', 120, 20, 140, 8),
                ('Rear ports', 0, 0, 340, 10)],
 'buses': [('CPU bus: address and data',
            '#FF8C00',
            ['cpu', 'cia_a', 'cia_b', 'fat_gary', 'ramsey', 'buster', 'rom_hi', 'rom_lo', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'disp', 'paula', 'ram0', 'ram1', 'ram2', 'ram3']),
           ('Interrupts: requests to Paula, the level to the CPU', '#FF3C3C', ['paula', 'cpu', 'cia_a', 'cia_b'])]}
