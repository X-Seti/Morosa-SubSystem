#this belongs in apps/board/boards/cdtv.py - Version: 1
# X-Seti - December 24 2026 - Morosa - The Commodore CDTV board: where its chips sit and which buses join them.

"""
Commodore CDTV motherboard, seen from above with the back edge (the ports) at the top; millimetres from the
top-left corner. Placement is approximate: the chips are in their real neighbourhoods, not at
measured positions (Edit layout in the board view moves them). Chips marked check have a part
number or package still to be confirmed for this board.
"""

BOARD = {'name': 'Commodore CDTV',
 'presets': ('CDTV',),
 'size': (360.0, 280.0),
 'note': 'Placement approximate',
 'chips': [('cia_a', 'cia_a', 60, 70, 90, 'CIA-A'),
           ('cia_b', 'cia_b', 60, 102, 90, 'CIA-B'),
           ('agnus', 'fat_agnus', 160, 110, 0, 'Agnus', {'part': '8372A', 'check': True}),
           ('denise', 'denise_8362', 215, 95, 90, 'Denise'),
           ('paula', 'paula', 215, 140, 90, 'Paula'),
           ('cpu', 'cpu_68000', 160, 180, 90, '68000'),
           ('gary', 'gary', 270, 110, 0, 'Gary', {'check': True}),
           ('dmac', 'dmac', 270, 170, 0, 'DMAC', {'part': '390563', 'check': True}),
           ('rom', 'kickstart_rom', 310, 220, 90, 'Kickstart', {'part': 'Kickstart 1.3', 'check': True}),
           ('rom_ext', 'kickstart_rom', 310, 245, 90, 'CDTV ROM', {'part': 'CDTV extended ROM', 'check': True}),
           ('ram0', 'chip_ram', 90, 230, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram1', 'chip_ram', 104, 230, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram2', 'chip_ram', 118, 230, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True}),
           ('ram3', 'chip_ram', 132, 230, 0, 'RAM', {'package': 'DIP-20', 'part': '256K x 4 DRAM', 'check': True})],
 'connectors': [('CD-ROM drive', 0, 150, 40, 120),
                ('Front panel', 40, 265, 280, 15),
                ('Rear ports', 0, 0, 360, 10),
                ('Card slot', 320, 40, 40, 30)],
 'buses': [('CPU bus: address and data',
            '#FF8C00',
            ['cpu', 'cia_a', 'cia_b', 'gary', 'dmac', 'rom', 'rom_ext', 'agnus']),
           ('Chip bus: chip RAM data and the register address (RGA)',
            '#0078FF',
            ['agnus', 'denise', 'paula', 'ram0', 'ram1', 'ram2', 'ram3']),
           ('Interrupts: requests to Paula, the level to the CPU',
            '#FF3C3C',
            ['paula', 'cpu', 'cia_a', 'cia_b', 'dmac'])]}
