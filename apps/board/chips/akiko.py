#this belongs in apps/board/chips/akiko.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Akiko, the CD32 custom chip.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'akiko',
    "name": 'Akiko',
    "part": '391563-01',
    "maker": 'Commodore',
    "package": 'QFP-160',
    "role": 'CD-ROM, chunky to planar',
    "about": "The CD32's extra chip: it runs the CD-ROM drive, holds the NVRAM, reads the game pad, and converts chunky pixels (one byte a pixel) into bitplanes for the display.",
    "code": 'apps/hardware/akiko.py, akiko_cd.py',
}

activity = lambda m: ac.load(m, 'CD')
registers = ac.no_registers
