#this belongs in apps/core/chips.py - Version: 1
# X-Seti - December22 2026 - Morosa - Morosa OS layer chips: what programs that read the hardware see.

"""
Morosa Chips - the OS layer has no chipset, but many programs read it: they wait for the video beam,
time the CPU with the CIA timers, or check which chips the Amiga has. This answers those reads from
the clock, as a PAL AGA Amiga would, so the programs carry on. Nothing is drawn and no sound plays;
programs that drive the chips themselves belong in the emulated machine.
"""

##Methods list -
# Chips
# Chips.__init__
# Chips._beam
# Chips._cia
# Chips.attach
# Chips.read
# Chips.write

import time

WINDOW = (0xBF0000, 0xE00000)       # CIA-A / CIA-B, slow RAM area, clock, custom chips
LINES, CLOCKS, RATE = 313, 227, 50  # PAL: lines a frame, colour clocks a line, frames a second
ECLOCK = 709379                     # PAL E clock, the CIA timer rate
VERTB = 0x0020


class Chips:
    """Reads of the hardware window, worked out from the time since start."""

    def __init__(self, model: str = "AGA"):  #vers 1
        self.t0 = time.perf_counter()
        self.aga = model == "AGA"
        self.intreq = 0
        self.intena = 0
        self.frame_seen = 0

    def attach(self, bus) -> None:  #vers 2
        """Plain RAM stops at the window; RAM above it is reached through a hook."""
        lo, hi = WINDOW
        bus.fast = lo
        bus.open_bus, bus.open_value = True, 0          # empty addresses read 0 and ignore writes, like a real board
        bus.hook_range(lo, hi, self.read, self.write)

        def ram_read(a, size):
            n = (1, 2, 4)[size]
            return int.from_bytes(bus.ram[a:a + n], "big")

        def ram_write(a, size, v):
            n = (1, 2, 4)[size]
            bus.ram[a:a + n] = (v & (1 << 8 * n) - 1).to_bytes(n, "big")
        if bus.size > hi:
            bus.hook_range(hi, bus.size, ram_read, ram_write)

    def _beam(self) -> tuple:  #vers 1
        """(frame number, line, colour clock) now."""
        frames = (time.perf_counter() - self.t0) * RATE
        whole = int(frames)
        line = (frames - whole) * LINES
        return whole, int(line), int((line - int(line)) * CLOCKS)

    def _cia(self, a: int) -> int:  #vers 1
        """CIA registers: time of day, timers counting down, mouse buttons up."""
        reg = (a >> 8) & 0xF
        t = time.perf_counter() - self.t0
        cia_a = a & 1                                   # CIA-A on odd bytes ($BFExx1), CIA-B on even ($BFDx00)
        if reg == 0:                                    # PRA: CIA-A buttons and disk lines, all idle
            return 0xFC if cia_a else 0xFF
        if reg in (4, 5, 6, 7):                         # timers A / B, low / high byte
            left = 0xFFFF - int(t * ECLOCK) % 0x10000
            return left & 0xFF if reg in (4, 6) else left >> 8
        if reg in (8, 9, 10):                           # time of day: frames on CIA-A, lines on CIA-B
            count = int(t * RATE) if cia_a else int(t * RATE * LINES)
            return (count >> 8 * (reg - 8)) & 0xFF
        return 0

    def read(self, a: int, size: int) -> int:  #vers 1
        if a < 0xC00000:
            v = self._cia(a)
            return v if size == 0 else (v << 8 | v) if size == 1 else (v * 0x01010101)
        if not 0xDFF000 <= a < 0xE00000:
            return 0
        reg = a & 0x1FE
        frame, line, clock = self._beam()
        if frame != self.frame_seen:                    # a new frame: vertical blank happened
            self.frame_seen = frame
            self.intreq |= VERTB
        words = {
            0x002: 0x03F0,                              # DMACONR: bitplanes, copper, blitter, sprites on
            0x004: ((0x23 if self.aga else 0x20) << 8) | (line >> 8 & 1),   # VPOSR: Alice / Agnus id, V8
            0x006: (line & 0xFF) << 8 | clock,          # VHPOSR
            0x016: 0xFF00,                              # POTGOR: right / middle buttons up
            0x01C: self.intena,                         # INTENAR
            0x01E: self.intreq,                         # INTREQR
            0x07C: 0x00F8 if self.aga else 0x00FC,      # DENISEID: Lisa / ECS Denise
        }
        v = words.get(reg, 0)
        if size == 0:
            return v >> 8 if not a & 1 else v & 0xFF
        if size == 2:
            return v << 16 | words.get(reg + 2, 0)
        return v

    def write(self, a: int, size: int, v: int) -> None:  #vers 1
        reg = a & 0x1FE
        if size == 2:                                   # a long write is two word registers
            self.write(a, 1, v >> 16)
            self.write(a + 2, 1, v & 0xFFFF)
            return
        if reg == 0x09C:                                # INTREQ: set or clear bits
            self.intreq = self.intreq | (v & 0x7FFF) if v & 0x8000 else self.intreq & ~v
        elif reg == 0x09A:                              # INTENA
            self.intena = self.intena | (v & 0x7FFF) if v & 0x8000 else self.intena & ~v
