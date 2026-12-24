#this belongs in apps/board/chips/alice.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Alice, the AGA Agnus.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'alice',
    "name": 'Alice',
    "part": '391010-01 (8374)',
    "package": 'PLCC-84',
    "role": 'DMA, copper, blitter',
    "about": 'The AGA Agnus and traffic controller. Alice owns chip RAM: she fetches the picture for Lisa, the sound for Paula and the disk data, runs the copper (a tiny processor that changes registers in time with the beam) and the blitter (which copies and combines blocks of graphics), and counts the beam position the whole machine keeps time by. She reaches 2 MB, 32 or 64 bits at a time.',
    "code": 'apps/hardware/agnus.py, blitter.py, copper.py',
    "maker": 'Commodore MOS',
}

activity = ac.agnus_activity
registers = ac.agnus_registers
