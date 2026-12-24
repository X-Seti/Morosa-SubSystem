#this belongs in apps/board/chips/cpu_68000.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Motorola 68000, the CPU of the OCS and ECS Amigas.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'cpu_68000',
    "name": '68000',
    "part": 'MC68000P8',
    "maker": 'Motorola',
    "package": 'DIP-64',
    "role": 'CPU',
    "about": 'The processor of the A1000, A500, A2000, A500+, A600 and CDTV: 32-bit registers on a 16-bit data bus and 24 address lines (16 MB), at about 7 MHz. Its bus cycle (address strobe, data strobes, DTACK) is the simplest of the family and the best one to learn the bus on.',
    "code": 'apps/core/m68k.py (core: Musashi in C, or the m68k Rust core)',
}

activity = ac.cpu_activity
registers = ac.cpu_registers
