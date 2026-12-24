#this belongs in apps/board/chips/paula.py - Version: 2
# X-Seti - December 24 2026 - Morosa - Paula 8364: sound, disk, serial, interrupts.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'paula',
    "name": 'Paula',
    "part": '8364',
    "package": 'DIP-48',
    "role": 'Sound, disk, interrupts',
    "about": "The ears and the doorbell. Paula plays the four 8-bit sound channels (two left, two right), reads and writes the floppy disk's raw data, runs the serial port and the paddles, and collects every interrupt request in the machine and passes the highest one to the CPU.",
    "code": 'apps/hardware/paula.py, disk.py',
    "maker": 'Commodore MOS',
}

activity = ac.paula_activity
registers = ac.paula_registers
