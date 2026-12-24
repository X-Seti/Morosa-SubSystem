#this belongs in apps/board/chips/fat_agnus.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Fat Agnus, 8370 to 8375, in a PLCC-84.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'fat_agnus',
    "name": 'Fat Agnus',
    "part": '8372A',
    "package": 'PLCC-84',
    "role": 'DMA, copper, blitter',
    "about": 'Agnus moved into a bigger square package with the DRAM control built in. The 8370/8371 (OCS) reach 512 KB of chip RAM; the ECS 8372A reaches 1 MB and the 8375 2 MB, with programmable display timing.',
    "code": 'apps/hardware/agnus.py, blitter.py, copper.py',
    "maker": 'Commodore MOS',
}

activity = ac.agnus_activity
registers = ac.agnus_registers
