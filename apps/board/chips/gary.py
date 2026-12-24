#this belongs in apps/board/chips/gary.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Gary 5719, the A500 / A2000 glue chip.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'gary',
    "name": 'Gary',
    "part": '5719',
    "maker": 'Commodore',
    "package": 'DIP-48',
    "role": 'Address decoding',
    "about": 'Gate array glue: decodes addresses for the ROM, CIAs, chip registers and slow RAM, runs the floppy drive lines and the ROM overlay at reset, and times bus cycles.',
    "code": 'apps/hardware/gary.py',
}

activity = ac.none
registers = ac.no_registers
