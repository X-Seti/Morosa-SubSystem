#this belongs in apps/board/chips/chip_ram.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Chip RAM, shared by the CPU and the custom chips.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'chip_ram',
    "name": 'Chip RAM',
    "part": 'DRAM',
    "maker": '',
    "package": 'SOJ-40',
    "role": 'Chip memory',
    "about": 'Chip RAM, which the CPU and Agnus share: everything on screen, every sound sample and every disk track passes through it, and Agnus decides who gets each memory slot.',
    "code": 'apps/methods/bus.py (chip RAM is the buffer Agnus and the CPU share)',
}

activity = ac.ram_activity
registers = ac.ram_registers
