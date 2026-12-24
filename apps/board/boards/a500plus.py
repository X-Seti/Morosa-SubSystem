#this belongs in apps/board/boards/a500plus.py - Version: 1
# X-Seti - December 24 2026 - Morosa - The Amiga 500+ board: where its chips sit and which buses join them.

"""
Amiga 500+ motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board.
"""

BOARD = {'name': 'Amiga 500+',
 'presets': ('A500+',),
 'size': (380.0, 205.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 70, 45, 90, 'CIA-A'),
           ('cia_b', 'cia_b', 70, 75, 90, 'CIA-B'),
           ('paula', 'paula', 170, 45, 90, 'Paula'),
           ('denise', 'super_denise', 245, 45, 90, 'Super Denise'),
           ('agnus', 'fat_agnus', 215, 105, 0, 'Agnus', {'part': '8375'}),
           ('cpu', 'cpu_68000', 150, 140, 90, '68000'),
           ('gary', 'gary', 285, 105, 0, 'Gary'),
           ('rom', 'kickstart_rom', 285, 160, 90, 'ROM', {'part': 'Kickstart 2.04'}),
           ('ram0', 'chip_ram', 315, 40, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram1', 'chip_ram', 329, 40, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram2', 'chip_ram', 343, 40, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram3', 'chip_ram', 357, 40, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram4', 'chip_ram', 315, 70, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram5', 'chip_ram', 329, 70, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram6', 'chip_ram', 343, 70, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram7', 'chip_ram', 357, 70, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True})],
 'connectors': [('Expansion (86-pin edge)', 0, 60, 8, 90),
                ('Trapdoor slot', 120, 175, 110, 10),
                ('Joystick / mouse ports', 370, 120, 10, 60),
                ('RGB', 140, 0, 40, 8),
                ('Serial', 190, 0, 35, 8),
                ('Parallel', 235, 0, 45, 8),
                ('Floppy', 290, 0, 35, 8),
                ('Audio', 335, 0, 25, 8),
                ('Keyboard', 300, 195, 40, 10)],
 'buses': [('CPU bus: address and data', '#FF8C00', ['cpu', 'cia_a', 'cia_b', 'gary', 'rom', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'denise', 'paula', 'ram0', 'ram1', 'ram2', 'ram3', 'ram4', 'ram5', 'ram6', 'ram7']),
           ('Interrupts: requests to Paula, the level to the CPU', '#FF3C3C', ['paula', 'cpu', 'cia_a', 'cia_b'])]}
