#this belongs in apps/board/chips/lisa.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Lisa, the AGA display chip.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'lisa',
    "name": 'Lisa',
    "part": '391227-01 (4203)',
    "package": 'PLCC-84',
    "role": 'Display',
    "about": 'The AGA painter. Alice hands Lisa the bitplane data; Lisa turns it into colours, up to 8 planes (256 colours) from a palette of 16.8 million, adds the sprites (the mouse pointer is one) and notices when sprites and playfields collide. She also reads the mouse counters.',
    "code": 'apps/hardware/lisa.py (on top of denise.py)',
    "maker": 'Commodore MOS',
}

activity = ac.denise_activity
registers = ac.denise_registers
