#this belongs in apps/board/chips/fat_gary.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Fat Gary, the A3000 / A4000 bus controller.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'fat_gary',
    "name": 'Fat Gary',
    "part": '390540',
    "maker": 'Commodore',
    "package": 'PLCC-84',
    "role": 'Bus control',
    "about": 'The A3000 / A4000 glue: address decoding, bus timeouts (a missing device gives a bus error rather than a hang) and the control registers for them.',
    "code": 'apps/hardware/gary.py (Gary)',
}

activity = ac.none
registers = lambda m: [('Timeout', 'on' if getattr(m.gary, 'timeout', 0) else 'off')]
