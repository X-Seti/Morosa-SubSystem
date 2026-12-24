#this belongs in apps/board/chips/super_denise.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Super Denise 8373, the ECS display chip.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'super_denise',
    "name": 'Super Denise',
    "part": '8373',
    "package": 'DIP-48',
    "role": 'Display',
    "about": 'The ECS Denise: adds productivity and super-hires modes, border blanking and an ID register programs can read.',
    "code": 'apps/hardware/denise.py (ECS)',
    "maker": 'Commodore MOS',
}

activity = ac.denise_activity
registers = ac.denise_registers
