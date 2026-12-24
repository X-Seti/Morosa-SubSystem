#this belongs in apps/board/chips/denise_8362.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Denise 8362, the OCS display chip.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'denise_8362',
    "name": 'Denise',
    "part": '8362',
    "package": 'DIP-48',
    "role": 'Display',
    "about": 'The painter of the OCS machines. Agnus hands Denise the bitplanes; she turns up to 6 of them into 32 colours (64 with extra half-bright, 4096 in HAM) from a 4096 colour palette, adds the eight sprites and checks collisions. She also reads the mouse counters.',
    "code": 'apps/hardware/denise.py',
    "maker": 'Commodore MOS',
}

activity = ac.denise_activity
registers = ac.denise_registers
