#this belongs in apps/board/boards/cd32.py - Version: 1
# X-Seti - December 24 2026 - Morosa - The Amiga CD32 board: where its chips sit and which buses join them.

"""
Amiga CD32 motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board.
"""

BOARD = {'name': 'Amiga CD32',
 'presets': ('CD32',),
 'size': (260.0, 200.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 40, 50, 0, 'CIA-A', {'package': 'PLCC-44', 'check': True}),
           ('cia_b', 'cia_b', 40, 80, 0, 'CIA-B', {'package': 'PLCC-44', 'check': True}),
           ('agnus', 'alice', 110, 80, 0, 'Alice'),
           ('disp', 'lisa', 160, 80, 0, 'Lisa'),
           ('paula', 'paula', 110, 40, 90, 'Paula', {'check': True}),
           ('akiko', 'akiko', 160, 135, 0, 'Akiko', {'check': True}),
           ('cpu', 'cpu_68ec020', 215, 80, 0, '68EC020'),
           ('rom',
            'kickstart_rom',
            210,
            150,
            90,
            'ROM',
            {'part': 'Kickstart 3.1 + CD32 ROM (1 MB)', 'package': 'DIP-42', 'check': True}),
           ('ram0', 'chip_ram', 90, 140, 0, 'RAM', {'package': 'SOJ-40', 'part': 'chip RAM', 'check': True}),
           ('ram1', 'chip_ram', 115, 140, 0, 'RAM', {'package': 'SOJ-40', 'part': 'chip RAM', 'check': True})],
 'connectors': [('CD-ROM drive', 0, 160, 80, 40),
                ('Expansion port', 250, 40, 10, 110),
                ('Game ports', 0, 0, 60, 8),
                ('AV out', 80, 0, 80, 8)],
 'buses': [('CPU bus: address and data', '#FF8C00', ['cpu', 'cia_a', 'cia_b', 'akiko', 'rom', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'disp', 'paula', 'ram0', 'ram1']),
           ('Interrupts: requests to Paula, the level to the CPU',
            '#FF3C3C',
            ['paula', 'cpu', 'cia_a', 'cia_b', 'akiko'])]}
