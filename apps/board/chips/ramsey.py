#this belongs in apps/board/chips/ramsey.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Ramsey, the A3000 / A4000 RAM controller.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'ramsey',
    "name": 'Ramsey',
    "part": '390541',
    "maker": 'Commodore',
    "package": 'PQFP-100',
    "role": 'Fast RAM control',
    "about": 'The DRAM controller for the 32-bit motherboard fast RAM: refresh, page mode and burst access, and its revision in a register.',
    "code": 'apps/hardware/gary.py (Ramsey)',
}

activity = lambda m: ac.load(m, 'RAM')
registers = lambda m: [('Version', f"{m.ramsey.version:02X}" if getattr(m, 'ramsey', None) and hasattr(m.ramsey, 'version') else '-')]
