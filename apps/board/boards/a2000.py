#this belongs in apps/board/boards/a2000.py - Version: 2
# X-Seti - December 24 2026 - Morosa - The Amiga 2000 board: where its chips sit and which buses join them.

"""
Amiga 2000 motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board.
"""

BOARD = {'name': 'Amiga 2000',
 'kicad': 'kicad_boards/amiga2000.kicad_pcb.gz',
 'presets': ('A2000',),
 'size': (400.0, 330.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 60, 230, 90, 'CIA-A'),
           ('cia_b', 'cia_b', 60, 260, 90, 'CIA-B'),
           ('agnus', 'fat_agnus', 170, 240, 0, 'Agnus', {'part': '8371 / 8372A'}),
           ('denise', 'denise_8362', 230, 230, 90, 'Denise'),
           ('paula', 'paula', 230, 270, 90, 'Paula'),
           ('cpu', 'cpu_68000', 320, 200, 0, '68000'),
           ('gary', 'gary', 120, 290, 90, 'Gary'),
           ('buster', 'buster', 300, 290, 90, 'Buster', {'part': '5721', 'package': 'DIP-48', 'check': True}),
           ('rom', 'kickstart_rom', 360, 280, 0, 'ROM'),
           ('ram0', 'chip_ram', 100, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram1', 'chip_ram', 114, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram2', 'chip_ram', 128, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram3', 'chip_ram', 142, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram4', 'chip_ram', 156, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram5', 'chip_ram', 170, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram6', 'chip_ram', 184, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram7', 'chip_ram', 198, 190, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True})],
 'connectors': [('Zorro II 1', 40, 40, 300, 10),
                ('Zorro II 2', 40, 60, 300, 10),
                ('Zorro II 3', 40, 80, 300, 10),
                ('Zorro II 4', 40, 100, 300, 10),
                ('Zorro II 5', 40, 120, 300, 10),
                ('ISA slots', 40, 140, 200, 30),
                ('CPU slot', 345, 140, 50, 10),
                ('Video slot', 250, 150, 90, 10),
                ('Rear ports', 0, 320, 400, 10)],
 'buses': [('CPU bus: address and data', '#FF8C00', ['cpu', 'cia_a', 'cia_b', 'gary', 'buster', 'rom', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'denise', 'paula', 'ram0', 'ram1', 'ram2', 'ram3', 'ram4', 'ram5', 'ram6', 'ram7']),
           ('Interrupts: requests to Paula, the level to the CPU', '#FF3C3C', ['paula', 'cpu', 'cia_a', 'cia_b'])]}
