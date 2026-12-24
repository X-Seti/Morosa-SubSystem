#this belongs in apps/board/chips/agnus_8367.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Agnus 8361/8367, the first Agnus (A1000).

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'agnus_8367',
    "name": 'Agnus',
    "part": '8367 (PAL) / 8361 (NTSC)',
    "package": 'DIP-48',
    "role": 'DMA, copper, blitter',
    "about": 'The original Agnus of the A1000: chip RAM DMA for the display, sound and disk, the copper and the blitter, and the beam counter. It reaches 512 KB of chip RAM.',
    "code": 'apps/hardware/agnus.py, blitter.py, copper.py',
    "maker": 'Commodore MOS',
}

activity = ac.agnus_activity
registers = ac.agnus_registers
