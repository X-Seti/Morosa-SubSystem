#this belongs in apps/core/cpu_native.py - Version: 4
# X-Seti - December 23 2026 - Morosa - OS layer CPU on the Musashi C core.

"""
Native CPU for the OS layer - the same surface as apps/core/cpu.py (d, a, pc, sr, sp, hooks, step,
push / pop, set_sr) on the compiled Musashi core, so programs run at C speed while the libraries stay
in Python. Every hook address holds ILLEGAL (4AFC); the core calls back into Python there and the
hook runs exactly as with the Python core. RAM is shared with the bus; the chipset window goes
through the bus hooks.
"""

##Methods list -
# NativeCPU
# NativeCPU._illegal
# NativeCPU._read
# NativeCPU._write
# NativeCPU._bank
# NativeCPU._frame0
# NativeCPU.halt_here
# NativeCPU.pop16
# NativeCPU.pop32
# NativeCPU.push16
# NativeCPU.push32
# NativeCPU.reset
# NativeCPU.set_sr
# NativeCPU.step
# Regs
# StackBanks
# HookTable
# available
# core_module

import os

from apps.methods.bus import BusError

try:
    from apps.core import musashi_ext
except ImportError:                                        # not built: python3 build_musashi.py build_ext --inplace
    musashi_ext = None
try:
    from apps.core import m68k_ext                         # the m68k Rust core with its JIT: python3 build_m68k.py
except ImportError:
    m68k_ext = None

# Which C core runs 68k code: "musashi" (the compatible default) or "m68k" (the Rust core, its JIT is
# several times faster). MOROSA_CORE or morosa-run --cpu-core chooses; profiles say "cpu_core".
CORES = ("musashi", "m68k")


def core_module(name: str = ""):  #vers 1
    """The extension module for a core name ('' = MOROSA_CORE, else musashi); None if it isn't built."""
    name = (name or os.environ.get("MOROSA_CORE", "") or "musashi").lower()
    return m68k_ext if name in ("m68k", "jit") else musashi_ext

ILLEGAL = 0x4AFC
SIZES = (0xFF, 0xFFFF, 0xFFFFFFFF)
# Musashi register numbers (m68k.h, m68k_register_t)
R_D0, R_A0, R_PC, R_SR, R_SP, R_USP, R_ISP, R_MSP = 0, 8, 16, 17, 18, 19, 20, 21
SLICE = 20000                                              # cycles a step() runs before Python looks again
SLICE_M68K = 400000                                        # the m68k core: longer, its compiled loops pay off over them


def available(name: str = "") -> bool:  #vers 2
    """True when the chosen core is built (Musashi: with the ILLEGAL callback, glue.c version 7 or later)."""
    mod = core_module(name)
    return mod is not None and hasattr(mod.Core, "set_illg")


class Regs:
    """D0-D7 or A0-A7 as a live list: cpu.d[0] = 5, list(cpu.d), cpu.d[:] = saved."""

    def __init__(self, core, base: int):  #vers 1
        self.core, self.base = core, base

    def __getitem__(self, i):  #vers 1
        if isinstance(i, slice):
            return [self.core.reg(self.base + k) for k in range(8)[i]]
        return self.core.reg(self.base + (i if i >= 0 else 8 + i))

    def __setitem__(self, i, v):  #vers 1
        if isinstance(i, slice):
            for k, x in zip(range(8)[i], v):
                self.core.set_reg(self.base + k, x & 0xFFFFFFFF)
            return
        self.core.set_reg(self.base + (i if i >= 0 else 8 + i), v & 0xFFFFFFFF)

    def __len__(self):
        return 8

    def __iter__(self):
        return iter(self[:])

    def __repr__(self):
        return repr(self[:])


class StackBanks:
    """cpu.sp["u" / "i" / "m"]: the user, interrupt and master stack pointers."""

    KEYS = {"u": R_USP, "i": R_ISP, "m": R_MSP}

    def __init__(self, core):  #vers 1
        self.core = core

    def __getitem__(self, k):
        return self.core.reg(self.KEYS[k])

    def __setitem__(self, k, v):
        self.core.set_reg(self.KEYS[k], v & 0xFFFFFFFF)

    def get(self, k, default=None):
        return self[k] if k in self.KEYS else default


class HookTable(dict):
    """cpu.hooks: setting one puts ILLEGAL at the address so the C core stops there."""

    def __init__(self, bus):  #vers 1
        super().__init__()
        self.bus = bus

    def __setitem__(self, addr, fn):
        super().__setitem__(addr, fn)
        self.bus.w16(addr, ILLEGAL)


class NativeCPU:
    """OS layer CPU on Musashi; see the module notes."""

    def __init__(self, bus, model: int = 68020, window: tuple = None, fpu: bool = True, core: str = ""):  #vers 2
        self.bus, self.model = bus, model
        mod = core_module(core)
        if mod is None:
            mod = musashi_ext                              # the m68k core isn't built: Musashi
        self.core_name = "m68k" if mod is m68k_ext and mod is not None else "musashi"
        self.slice = SLICE_M68K if self.core_name == "m68k" else SLICE
        self.m10, self.m20, self.m40 = model >= 68010, model >= 68020, model >= 68040
        view = memoryview(bus.ram)
        lo, hi = window or (len(bus.ram), len(bus.ram))
        self.core = mod.Core(model, view[:lo], self._read, self._write)
        if hi < len(bus.ram):
            self.core.add_ram(hi, view[hi:])               # RAM above the chipset window
        self.fpu = bool(fpu and self.m20)
        self.core.set_fpu((2 if self.m40 else 1) if self.fpu else 0)
        self.core.set_illg(self._illegal)
        self._d, self._a = Regs(self.core, R_D0), Regs(self.core, R_A0)
        self.sp = StackBanks(self.core)
        self.hooks = HookTable(bus)
        self.cr = {}
        self.irq_level = 0
        self.steps = 0
        self._stopped = False

    # ---- memory outside the shared RAM (the chipset window) ----
    def _read(self, a: int, size: int) -> int:  #vers 1
        try:
            return self.bus._hook(a, False)(a, size) & SIZES[size]
        except BusError:
            return self.bus.open_value & SIZES[size]

    def _write(self, a: int, size: int, v: int) -> None:  #vers 1
        try:
            self.bus._hook(a, True)(a, size, v)
        except BusError:
            pass

    # ---- hooks ----
    def _illegal(self, pc: int) -> bool:  #vers 1
        """Called by the C core at an ILLEGAL; runs the Python hook there, as cpu.py's step() does."""
        fn = self.hooks.get(pc)
        if fn is None:
            return False                                   # a real ILLEGAL: the program gets the exception
        self.core.set_reg(R_PC, pc)
        fn(self)
        return True

    def halt_here(self, cpu=None) -> None:  #vers 1
        """Hook for a stop address (the return marker): stay on it and hand control back to Python."""
        self.core.end_timeslice()

    # ---- registers ----
    @property
    def d(self) -> Regs:
        return self._d

    @d.setter
    def d(self, values) -> None:
        """cpu.d = saved_list copies into the core (exec.call restores registers this way)."""
        self._d[:] = list(values)

    @property
    def a(self) -> Regs:
        return self._a

    @a.setter
    def a(self, values) -> None:
        self._a[:] = list(values)

    @property
    def pc(self) -> int:
        return self.core.reg(R_PC)

    @pc.setter
    def pc(self, v: int) -> None:
        self.core.set_reg(R_PC, v & 0xFFFFFFFF)

    @property
    def sr(self) -> int:
        return self.core.reg(R_SR)

    @sr.setter
    def sr(self, v: int) -> None:
        self.set_sr(v)

    @staticmethod
    def _bank(sr: int) -> str:
        """Which stack pointer A7 is with this SR: user, interrupt or master."""
        return "u" if not sr & 0x2000 else ("m" if sr & 0x1000 else "i")

    def set_sr(self, v: int) -> None:  #vers 2
        """Writes SR and swaps A7 when S or M change, as the CPU does (Musashi's register write doesn't)."""
        old, new = self._bank(self.sr), self._bank(v)
        if old == new or not self.m20 and {old, new} == {"i", "m"}:
            self.core.set_reg(R_SR, v & 0xFFFF)
            return
        here = self.a[7]
        target = self.sp[new]                              # read while that bank is still the saved one
        self.core.set_reg(R_SR, v & 0xFFFF)
        self.sp[old] = here                                # now the old bank is the saved one
        self.a[7] = target

    @property
    def s(self) -> int:
        return self.sr >> 13 & 1

    @property
    def stopped(self) -> bool:
        return self._stopped or self.core.stopped

    @stopped.setter
    def stopped(self, v: bool) -> None:
        self._stopped = bool(v)
        if v:
            self.core.end_timeslice()

    @property
    def touches(self) -> int:
        return self.core.touches

    # ---- stack ----
    def push16(self, v):  #vers 1
        self.a[7] = (self.a[7] - 2) & 0xFFFFFFFF
        self.bus.w16(self.a[7], v)

    def push32(self, v):  #vers 1
        self.a[7] = (self.a[7] - 4) & 0xFFFFFFFF
        self.bus.w32(self.a[7], v)

    def pop16(self):  #vers 1
        v = self.bus.r16(self.a[7])
        self.a[7] = (self.a[7] + 2) & 0xFFFFFFFF
        return v

    def pop32(self):  #vers 1
        v = self.bus.r32(self.a[7])
        self.a[7] = (self.a[7] + 4) & 0xFFFFFFFF
        return v

    def _frame0(self, old, ret, vec):  #vers 1
        if self.m10:
            self.push16(vec * 4)
        self.push32(ret)
        self.push16(old)

    # ---- running ----
    def reset(self, pc: int, sp: int) -> None:  #vers 1
        self.core.reset(pc, sp)
        self._stopped = False

    def step(self) -> int:  #vers 3
        """Run a slice of instructions (it ends early at a stop address or when a hook stops the CPU);
        returns the 68000 cycles it ran."""
        self.steps += 1
        return self.core.execute(self.slice)
