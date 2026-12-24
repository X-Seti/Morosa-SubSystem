#this belongs in apps/board/chips/cpu_68030.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Motorola 68030, the A3000 CPU.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'cpu_68030',
    "name": '68030',
    "part": 'MC68030RC25',
    "maker": 'Motorola',
    "package": 'PGA-128',
    "role": 'CPU',
    "about": "The A3000's processor: full 32-bit addresses and data, instruction and data caches, and a memory management unit, at 16 or 25 MHz.",
    "code": 'apps/core/m68k.py',
}

activity = ac.cpu_activity
registers = ac.cpu_registers
