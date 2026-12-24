#this belongs in apps/board/chips/cpu_68040.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Motorola 68040, the A4000/040 CPU on its card.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'cpu_68040',
    "name": '68040',
    "part": 'MC68040RC25',
    "maker": 'Motorola',
    "package": 'PGA-179',
    "role": 'CPU',
    "about": "The A4000/040's processor, on the A3640 card in the CPU slot: caches of 4 KB each, a memory management unit and a floating point unit built in, at 25 MHz.",
    "code": 'apps/core/m68k.py',
}

activity = ac.cpu_activity
registers = ac.cpu_registers
