#this belongs in apps/board/chips/wd33c93.py - Version: 1
# X-Seti - December 24 2026 - Morosa - WD33C93A SCSI controller.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'wd33c93',
    "name": 'WD33C93A',
    "part": 'WD33C93A',
    "maker": 'Western Digital',
    "package": 'PLCC-44',
    "role": 'SCSI',
    "about": 'The SCSI bus controller: selects a drive, sends it commands and handles the transfer phases; the DMAC moves the data.',
    "code": 'apps/hardware/wd33c93.py',
}

activity = lambda m: ac.load(m, 'HD')
registers = ac.no_registers
