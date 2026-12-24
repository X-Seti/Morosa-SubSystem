#this belongs in apps/board/chips/fpu_68882.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Motorola 68882 maths co-processor.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'fpu_68882',
    "name": '68882',
    "part": 'MC68882RC25',
    "maker": 'Motorola',
    "package": 'PGA-68',
    "role": 'FPU',
    "about": 'The floating point co-processor. The CPU hands it maths instructions (the F-line opcodes) over the co-processor interface, and it works in 80-bit precision.',
    "code": 'apps/core/m68k.py (the FPU inside the CPU core)',
}

activity = ac.none
registers = ac.cpu_registers
