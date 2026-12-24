#this belongs in apps/board/chips/cpu_68ec020.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Motorola 68EC020, the A1200 and CD32 CPU.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'cpu_68ec020',
    "name": '68EC020',
    "part": 'MC68EC020FG16',
    "maker": 'Motorola',
    "package": 'QFP-100',
    "role": 'CPU',
    "about": 'The processor of the A1200 and CD32. A 68020 with 24 address lines (16 MB) and no memory management unit, on a 32-bit data bus, at 14 MHz. It adds a 256-byte instruction cache to the 68000.',
    "code": 'apps/core/m68k.py (core: Musashi in C, or the m68k Rust core with its JIT)',
}

activity = ac.cpu_activity
registers = ac.cpu_registers
