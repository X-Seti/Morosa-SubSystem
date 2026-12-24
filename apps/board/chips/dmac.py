#this belongs in apps/board/chips/dmac.py - Version: 1
# X-Seti - December 24 2026 - Morosa - DMAC, the CDTV / A3000 SCSI DMA controller.

from apps.board.chips import amiga_common as ac

CHIP = {
    "id": 'dmac',
    "name": 'DMAC',
    "part": '390563 (CDTV) / 390537 (SDMAC)',
    "maker": 'Commodore',
    "package": 'PLCC-84',
    "role": 'SCSI / CD DMA',
    "about": "Moves data between the SCSI or CD controller and memory by DMA, so the CPU doesn't copy every byte, and raises an interrupt when a transfer ends.",
    "code": 'apps/hardware/cdtv.py, sdmac.py',
}

activity = lambda m: max(ac.load(m, 'HD'), ac.load(m, 'CD'))
registers = ac.no_registers
