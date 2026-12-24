#this belongs in apps/board/boards/a600.py - Version: 2
# X-Seti - December 24 2026 - Morosa - The Amiga 600 board: where its chips sit and which buses join them.

"""
Amiga 600 motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board. Packages of Paula, Denise (PLCC-52), Gayle
(PLCC-84), the 68000 (PLCC-68) and the two 256K x 16 SOJ chip RAMs confirmed from the A600Reborn KiCad
recapture of the A600 schematics.
"""

BOARD = {'name': 'Amiga 600',
 'presets': ('A600',),
 'size': (250.0, 170.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 50, 40, 0, 'CIA-A', {'package': 'PLCC-44'}),
           ('cia_b', 'cia_b', 80, 40, 0, 'CIA-B', {'package': 'PLCC-44'}),
           ('paula', 'paula', 125, 40, 0, 'Paula', {'package': 'PLCC-52'}),
           ('denise', 'super_denise', 165, 40, 0, 'Super Denise', {'package': 'PLCC-52'}),
           ('agnus', 'fat_agnus', 110, 90, 0, 'Agnus', {'part': '8375'}),
           ('cpu', 'cpu_68000', 175, 95, 0, '68000', {'package': 'PLCC-68', 'part': 'MC68000FN8'}),
           ('gayle', 'gayle', 60, 105, 0, 'Gayle', {'package': 'PLCC-84'}),
           ('rom', 'kickstart_rom', 210, 120, 0, 'ROM', {'part': 'Kickstart 2.05'}),
           ('ram0', 'chip_ram', 105, 135, 0, 'RAM', {'package': 'SOJ-40', 'part': '256K x 16 DRAM'}),
           ('ram1', 'chip_ram', 135, 135, 0, 'RAM', {'package': 'SOJ-40', 'part': '256K x 16 DRAM'})],
 'connectors': [('PCMCIA slot', 0, 60, 8, 80),
                ('IDE (44-pin)', 20, 140, 50, 8),
                ('Trapdoor slot', 80, 155, 80, 8),
                ('RGB', 100, 0, 40, 8),
                ('Serial', 145, 0, 30, 8),
                ('Parallel', 180, 0, 40, 8),
                ('Floppy', 225, 0, 25, 8)],
 'buses': [('CPU bus: address and data', '#FF8C00', ['cpu', 'cia_a', 'cia_b', 'gayle', 'rom', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'denise', 'paula', 'ram0', 'ram1']),
           ('Interrupts: requests to Paula, the level to the CPU',
            '#FF3C3C',
            ['paula', 'cpu', 'cia_a', 'cia_b', 'gayle'])]}
