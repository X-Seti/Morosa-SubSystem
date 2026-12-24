#this belongs in apps/board/boards/a1000.py - Version: 1
# X-Seti - December 24 2026 - Morosa - The Amiga 1000 board: where its chips sit and which buses join them.

"""
Amiga 1000 motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board.
"""

BOARD = {'name': 'Amiga 1000',
 'presets': ('A1000',),
 'size': (390.0, 260.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 80, 60, 90, 'CIA-A'),
           ('cia_b', 'cia_b', 80, 95, 90, 'CIA-B'),
           ('agnus', 'agnus_8367', 180, 70, 90, 'Agnus'),
           ('denise', 'denise_8362', 260, 70, 90, 'Denise'),
           ('paula', 'paula', 180, 120, 90, 'Paula'),
           ('cpu', 'cpu_68000', 230, 175, 90, '68000'),
           ('rom',
            'kickstart_rom',
            330,
            175,
            90,
            'Boot ROM',
            {'part': 'bootstrap ROM', 'package': 'DIP-28', 'check': True}),
           ('ram0', 'chip_ram', 60, 160, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram1', 'chip_ram', 74, 160, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram2', 'chip_ram', 88, 160, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram3', 'chip_ram', 102, 160, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram4', 'chip_ram', 60, 190, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram5', 'chip_ram', 74, 190, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram6', 'chip_ram', 88, 190, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True}),
           ('ram7', 'chip_ram', 102, 190, 0, 'RAM', {'package': 'DIP-16', 'part': '64K x 4 DRAM', 'check': True})],
 'connectors': [('WCS daughterboard (256 KB Kickstart RAM)', 280, 220, 100, 30),
                ('Expansion (86-pin edge)', 382, 60, 8, 90),
                ('RGB', 120, 0, 40, 8),
                ('Serial', 170, 0, 35, 8),
                ('Parallel', 215, 0, 45, 8),
                ('Floppy', 270, 0, 35, 8),
                ('Audio', 315, 0, 25, 8),
                ('Joystick / mouse ports', 20, 250, 60, 10),
                ('Front RAM expansion', 110, 245, 90, 15)],
 'buses': [('CPU bus: address and data', '#FF8C00', ['cpu', 'cia_a', 'cia_b', 'rom', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'denise', 'paula', 'ram0', 'ram1', 'ram2', 'ram3', 'ram4', 'ram5', 'ram6', 'ram7']),
           ('Interrupts: requests to Paula, the level to the CPU', '#FF3C3C', ['paula', 'cpu', 'cia_a', 'cia_b'])]}
