#this belongs in apps/board/chips/buster.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Buster, the Zorro bus controller.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'buster',
    "name": 'Buster',
    "part": '5721 / Super Buster 390539',
    "maker": 'Commodore',
    "package": 'PLCC-84',
    "role": 'Zorro bus',
    "about": 'Runs the Zorro expansion slots: arbitration between cards that want the bus, and (as Super Buster) the Zorro III cycles.',
    "code": 'apps/hardware/zorro.py',
}

activity = ac.none
registers = ac.no_registers
