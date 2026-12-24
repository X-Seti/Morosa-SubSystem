#this belongs in apps/board/chips/gayle.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Gayle: IDE, PCMCIA and glue (A600, A1200).

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'gayle',
    "name": 'Gayle',
    "part": '391424-01',
    "maker": 'Commodore',
    "package": 'PLCC-84',
    "role": 'IDE, PCMCIA, glue',
    "about": 'The receptionist of the A600 and A1200. Gayle decodes addresses (which chip answers which address), runs the IDE hard disk port and the PCMCIA card slot, and reports their interrupts.',
    "code": 'apps/hardware/gary.py (Gayle), ide.py',
}

activity = lambda m: ac.load(m, 'HD')
registers = lambda m: [('Gayle', 'not in this machine')] if m.gayle is None else [('ID', f'{m.gayle.gid:02X}'), ('Interrupt bits', f'{getattr(m.gayle, "irqreg", 0):02X}'), ('Enabled', f'{getattr(m.gayle, "inten", 0):02X}')]
