#this belongs in apps/board/chips/cia_b.py - Version: 2
# X-Seti - December 24 2026 - Morosa - CIA-B, an 8520 complex interface adapter.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'cia_b',
    "name": 'CIA-B',
    "part": '8520',
    "package": 'DIP-40',
    "role": 'Timers and ports',
    "about": "The second 8520. It counts lines; its port A carries the serial and printer ports' control lines and port B drives the disk drives (motor, step, side, select). Its interrupts reach the CPU through Paula as level 6 (EXTER).",
    "code": 'apps/hardware/cia.py',
    "maker": 'Commodore MOS',
}

activity = ac.cia_activity('b')
registers = ac.cia_registers('b')
