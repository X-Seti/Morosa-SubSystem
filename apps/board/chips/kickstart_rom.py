#this belongs in apps/board/chips/kickstart_rom.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Kickstart ROM.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'kickstart_rom',
    "name": 'Kickstart',
    "part": '27C400',
    "maker": 'Commodore',
    "package": 'DIP-40',
    "role": 'ROM',
    "about": 'Kickstart, the core of AmigaOS: exec, graphics, intuition, the disk and file system code and the boot screen. Older machines hold it in one 16-bit ROM; the 32-bit machines read two side by side.',
    "code": 'apps/hardware/amiga.py (mapped at F80000)',
}

activity = ac.rom_activity
registers = ac.rom_registers
