#this belongs in apps/board/boards/a1200.py - Version: 2
# X-Seti - December 24 2026 - Morosa - The A1200 board: where its chips sit and which buses join them.

"""
A1200 motherboard, seen from above with the back edge (the ports) at the top. Millimetres from the
top-left corner. The placement is approximate for now: the chips are in their real neighbourhoods,
not at measured positions. Budgie (the CPU to chip bus bridge) and the smaller logic are not drawn yet.
"""

BOARD = {'name': 'Amiga 1200',
 'presets': ('A1200',),
 'size': (330.0, 215.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 140, 32, 0, 'CIA-A', {'package': 'PLCC-44'}),
           ('cia_b', 'cia_b', 175, 32, 0, 'CIA-B', {'package': 'PLCC-44'}),
           ('paula', 'paula', 245, 40, 90, 'Paula', {'check': True}),
           ('lisa', 'lisa', 105, 72, 0, 'Lisa'),
           ('alice', 'alice', 160, 100, 0, 'Alice'),
           ('ram0', 'chip_ram', 50, 95, 0, 'RAM', {'part': '256K x 16 DRAM', 'check': True}),
           ('ram1', 'chip_ram', 68, 95, 0, 'RAM', {'part': '256K x 16 DRAM', 'check': True}),
           ('ram2', 'chip_ram', 50, 130, 0, 'RAM', {'part': '256K x 16 DRAM', 'check': True}),
           ('ram3', 'chip_ram', 68, 130, 0, 'RAM', {'part': '256K x 16 DRAM', 'check': True}),
           ('cpu', 'cpu_68ec020', 245, 105, 0, 'CPU'),
           ('rom_hi', 'kickstart_rom', 215, 165, 0, 'ROM hi', {'part': '27C400 (Kickstart 3.x)'}),
           ('rom_lo', 'kickstart_rom', 240, 165, 0, 'ROM lo', {'part': '27C400 (Kickstart 3.x)'}),
           ('gayle', 'gayle', 115, 160, 0, 'Gayle')],
 'buses': [('CPU bus: address and data', '#FF8C00', ['cpu', 'rom_hi', 'rom_lo', 'gayle', 'cia_a', 'cia_b', 'alice']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['alice', 'lisa', 'paula', 'ram0', 'ram1', 'ram2', 'ram3']),
           ('Interrupts: requests to Paula, the level to the CPU',
            '#FF3C3C',
            ['paula', 'cpu', 'cia_a', 'cia_b', 'gayle'])],
 'connectors': [('Trapdoor (150-pin CPU slot)', 290, 150, 35, 60),
                ('PCMCIA slot', 0, 40, 8, 90),
                ('IDE (44-pin)', 20, 190, 50, 8),
                ('Clock port', 180, 195, 30, 8),
                ('RGB', 100, 0, 40, 8),
                ('Serial', 150, 0, 30, 8),
                ('Parallel', 190, 0, 40, 8),
                ('Floppy', 240, 0, 30, 8),
                ('Audio', 280, 0, 25, 8),
                ('Keyboard', 140, 207, 30, 8)]}
