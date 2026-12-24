#this belongs in apps/board/chips/cia_a.py - Version: 2
# X-Seti - December 24 2026 - Morosa - CIA-A, an 8520 complex interface adapter.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'cia_a',
    "name": 'CIA-A',
    "part": '8520',
    "package": 'DIP-40',
    "role": 'Timers and ports',
    "about": "One of two 8520s. Each has two 16-bit timers, a 24-bit event counter and two 8-bit ports. CIA-A counts frames; its port A reads the fire buttons and the disk status and drives the power LED and the ROM overlay, port B is the printer port's data, and the keyboard talks through its serial register. Its interrupts reach the CPU through Paula as level 2 (PORTS).",
    "code": 'apps/hardware/cia.py',
    "maker": 'Commodore MOS',
}

activity = ac.cia_activity('a')
registers = ac.cia_registers('a')
