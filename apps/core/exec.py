#this belongs in apps/core/exec.py - Version: 3
# X-Seti - November 17 2026 - Morosa - Morosa exec.library and utility.library.

"""
Morosa exec.library - memory, lists, libraries, messages and tasks for natively run Amiga programs.
"""

##Methods list -
# Exec
# Exec._add_lib
# Exec.init_struct
# Exec.make_functions
# Exec.make_library
# Exec.f_AddDevice
# Exec.f_AddLibrary
# Exec.f_AddMemHandler
# Exec.f_Alert
# Exec.f_AllocAbs
# Exec.f_AllocTrap
# Exec.f_CachePostDMA
# Exec.f_CachePreDMA
# Exec.f_Cause
# Exec.f_ColdReboot
# Exec.f_Debug
# Exec.f_FreeTrap
# Exec.f_InitResident
# Exec.f_InitStruct
# Exec.f_MakeFunctions
# Exec.f_MakeLibrary
# Exec.f_NewMinList
# Exec.f_ObtainQuickVector
# Exec.f_Procure
# Exec.f_RemDevice
# Exec.f_RemLibrary
# Exec.f_RemMemHandler
# Exec.f_SetExcept
# Exec.f_SetIntVector
# Exec.f_SetSR
# Exec.f_SetTaskPri
# Exec.f_StackSwap
# Exec.f_SumKickData
# Exec.f_Vacate
# Exec.free_in
# Exec.make_mem_list
# Exec.mem_stats
# Exec.regions
# Exec.update_mem_list
# Unimplemented
# Exec.alloc
# Exec.call
# Exec.cstr
# Exec.f_AddHead
# Exec.f_Allocate
# Exec.f_AddPort
# Exec.f_AddIntServer
# Exec._init_semaphore
# Exec._obtain
# Exec._release
# Exec.f_AddResource
# Exec.f_AddSemaphore
# Exec.f_AddTail
# Exec.f_AllocMem
# Exec.f_AllocPooled
# Exec.f_AllocSignal
# Exec.f_AllocVec
# Exec.f_AttemptSemaphore
# Exec.f_AvailMem
# Exec.f_CacheClearU
# Exec.f_CacheControl
# Exec.f_CloseLibrary
# Exec.f_CopyMem
# Exec.f_CreateMsgPort
# Exec.f_CreatePool
# Exec.f_DeleteMsgPort
# Exec.f_DeletePool
# Exec.f_Enqueue
# Exec.f_FindName
# Exec.f_FindPort
# Exec.f_FindTask
# Exec.f_SetFunction
# Exec.f_execPrivate17
# Exec.f_Forbid
# Exec.f_FreeMem
# Exec.f_FreePooled
# Exec.f_FreeSignal
# Exec.f_FreeVec
# Exec.f_GetCC
# Exec.f_GetMsg
# Exec.f_InitSemaphore
# Exec.f_Insert
# Exec.f_ObtainSemaphore
# Exec.f_OldOpenLibrary
# Exec.f_OpenLibrary
# Exec.f_Permit
# Exec.f_PutMsg
# Exec.f_RawDoFmt
# Exec.f_ReleaseSemaphore
# Exec.f_RemHead
# Exec.f_RemIntServer
# Exec.f_RemPort
# Exec.f_RemTail
# Exec.f_Remove
# Exec.f_ReplyMsg
# Exec.f_SetSignal
# Exec.f_Signal
# Exec.f_ObtainSemaphoreList
# Exec.f_FindResident
# Exec.make_residents
# Exec.f_OpenResource
# Exec.f_ReleaseSemaphoreList
# Exec.f_RemSemaphore
# Exec.f_FindSemaphore
# Exec.f_RemResource
# Exec.f_SuperState
# Exec.f_Supervisor
# Exec.f_TypeOfMem
# Exec.f_UserState
# Exec.f_Wait
# Exec.f_WaitPort
# Exec.format
# Exec.free
# Exec.new_list
# Exec.put_cstr

import re

from apps.core.chips import WINDOW
from apps.core.devices import Devices

MEMF_CLEAR = 1 << 16
MEMF_PUBLIC, MEMF_CHIP, MEMF_FAST = 1, 2, 4
CHIP_TOP = 0x200000                                 # 2 MB of chip RAM, as on an AGA machine


class Unimplemented(Exception):
    """A library function the Morosa libraries do not provide yet."""


class Exec(Devices):
    """exec.library functions; f_<Name> reads registers from the CPU."""

    def __init__(self, machine):  #vers 2
        self.m = machine
        self.cpu = machine.cpu
        self.bus = machine.bus
        top = machine.bus.size - 0x1000
        lo, hi = WINDOW                               # the chips window is not memory
        self.free_list = [(0x2000, min(lo, top))] + ([(hi, top)] if top > hi else [])
        self.sizes = {}
        self.sigalloc = 0xFFFF
        self.nest = 0
        self.pools = {}
        self.ports = {}
        self.int_servers = {}                         # interrupt number -> [Interrupt nodes]

    # ---- helpers ----
    def alloc(self, size: int, clear: bool = True, align: int = 8) -> int:  #vers 1
        size = (size + 7) & ~7
        for i, (s, e) in enumerate(self.free_list):
            a = (s + align - 1) & ~(align - 1)
            if a + size <= e:
                rest = []
                if a > s:
                    rest.append((s, a))
                if a + size < e:
                    rest.append((a + size, e))
                self.free_list[i:i + 1] = rest
                if clear:
                    self.bus.ram[a:a + size] = bytes(size)
                return a
        return 0

    def free(self, addr: int, size: int) -> None:  #vers 2
        """Give a block back; parts outside the RAM regions (a NULL pointer, the vector table, the chips) are ignored."""
        size = (size + 7) & ~7
        if not addr or size <= 0:
            return
        fl = self.free_list
        for _n, _attr, lower, upper in self.regions():
            s, e = max(addr, lower), min(addr + size, upper)
            if s < e:
                fl.append((s, e))
        if not fl:
            return
        fl.sort()
        out = [fl[0]]
        for s, e in fl[1:]:
            if s <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], e))
            else:
                out.append((s, e))
        self.free_list = out

    def cstr(self, a: int, limit: int = 4096) -> str:  #vers 1
        out = bytearray()
        while len(out) < limit:
            b = self.bus.r8(a + len(out))
            if b == 0:
                break
            out.append(b)
        return out.decode("latin-1")

    def put_cstr(self, a: int, s: str) -> None:  #vers 1
        for i, ch in enumerate(s.encode("latin-1", "replace")):
            self.bus.w8(a + i, ch)
        self.bus.w8(a + len(s), 0)

    def new_list(self, a: int) -> None:  #vers 1
        w = self.bus.w32
        w(a, a + 4)
        w(a + 4, 0)
        w(a + 8, a)

    def call(self, addr: int, d: dict = None, a: dict = None) -> int:  #vers 2
        """Run Amiga code at addr as a subroutine; returns D0."""
        cpu = self.cpu
        save = (cpu.pc, list(cpu.d), list(cpu.a))
        for k, v in (d or {}).items():
            cpu.d[k] = v & 0xFFFFFFFF
        for k, v in (a or {}).items():
            cpu.a[k] = v & 0xFFFFFFFF
        cpu.push32(self.m.sentinel)
        cpu.pc = addr
        while cpu.pc != self.m.sentinel:
            cpu.step()
            if cpu.stopped:
                return 0
        r = cpu.d[0]
        self.last_a3 = cpu.a[3]
        cpu.pc, cpu.d, cpu.a = save[0], save[1], save[2]
        cpu.d[0] = r
        return r

    # ---- memory ----
    def f_AllocMem(self):  #vers 1
        cpu = self.cpu
        cpu.d[0] = self.alloc(cpu.d[0], bool(cpu.d[1] & MEMF_CLEAR))

    def f_FreeMem(self):  #vers 1
        self.free(self.cpu.a[1], self.cpu.d[0])

    def f_AllocVec(self):  #vers 1
        cpu = self.cpu
        a = self.alloc(cpu.d[0] + 8, bool(cpu.d[1] & MEMF_CLEAR))
        if a:
            self.bus.w32(a, cpu.d[0] + 8)
            a += 8
        cpu.d[0] = a

    def f_FreeVec(self):  #vers 1
        a = self.cpu.a[1]
        if a:
            self.free(a - 8, self.bus.r32(a - 8))

    def regions(self) -> list:  #vers 1
        """Memory regions as (name, attributes, lower, upper): chip RAM below 2 MB, fast RAM above it."""
        from apps.core.chips import WINDOW
        top = self.m.bus.size - 0x1000
        lo, hi = WINDOW
        out = [("chip memory", MEMF_CHIP | MEMF_PUBLIC, 0x2000, min(CHIP_TOP, top))]
        if top > CHIP_TOP:
            out.append(("expansion memory", MEMF_FAST | MEMF_PUBLIC, CHIP_TOP, min(lo, top)))
        if top > hi:
            out.append(("expansion memory", MEMF_FAST | MEMF_PUBLIC, hi, top))
        return out

    def free_in(self, lower: int, upper: int) -> list:  #vers 1
        """Free block sizes inside [lower, upper)."""
        return [min(e, upper) - max(s, lower) for s, e in self.free_list if s < upper and e > lower]

    def mem_stats(self) -> dict:  #vers 1
        """{"chip": (free, total), "fast": (free, total)} in bytes, for the AvailMem call and desktop widgets."""
        out = {"chip": [0, 0], "fast": [0, 0]}
        for _n, attr, lower, upper in self.regions():
            k = "chip" if attr & MEMF_CHIP else "fast"
            out[k][0] += sum(self.free_in(lower, upper))
            out[k][1] += upper - lower
        return {k: tuple(v) for k, v in out.items()}

    def make_mem_list(self, base: int) -> None:  #vers 1
        """ExecBase MemList: one MemHeader per region, as Kickstart builds them."""
        b = self.bus
        self.new_list(base + 322)
        self.mem_headers = []
        for name, attr, lower, upper in self.regions():
            mh = self.alloc(32)
            nm = self.alloc(len(name) + 4)
            self.put_cstr(nm, name)
            b.w8(mh + 8, 10)                                # NT_MEMORY
            b.w8(mh + 9, 0xF6 if attr & MEMF_CHIP else 0)   # chip is searched last (priority -10)
            b.w32(mh + 10, nm)
            b.w16(mh + 14, attr)
            b.w32(mh + 20, lower)
            b.w32(mh + 24, upper)
            self.cpu.a[0], self.cpu.a[1] = base + 322, mh
            self.f_AddTail()
            self.mem_headers.append((mh, lower, upper))
        self.update_mem_list()

    def update_mem_list(self) -> None:  #vers 1
        """Refresh each MemHeader's mh_Free from the allocator."""
        for mh, lower, upper in getattr(self, "mem_headers", ()):
            self.bus.w32(mh + 28, sum(self.free_in(lower, upper)))

    def f_AvailMem(self):  #vers 2
        """Free memory of the requested kind (MEMF_CHIP, MEMF_FAST or any); MEMF_LARGEST gives the biggest block."""
        cpu = self.cpu
        want = cpu.d[1]
        sizes = []
        for _n, attr, lower, upper in self.regions():
            if want & (MEMF_CHIP | MEMF_FAST) and not want & attr & (MEMF_CHIP | MEMF_FAST):
                continue
            sizes += self.free_in(lower, upper)
        if want & 0x80000:                                  # MEMF_TOTAL
            sizes = [upper - lower for _n, attr, lower, upper in self.regions()
                     if not want & (MEMF_CHIP | MEMF_FAST) or want & attr & (MEMF_CHIP | MEMF_FAST)]
        cpu.d[0] = max(sizes, default=0) if want & 0x20000 else sum(sizes)
        self.update_mem_list()

    def f_TypeOfMem(self):  #vers 2
        a = self.cpu.a[1]
        self.cpu.d[0] = next((attr for _n, attr, lower, upper in self.regions() if lower <= a < upper), 0)

    def f_CopyMem(self):  #vers 1
        cpu = self.cpu
        s, d, n = cpu.a[0], cpu.a[1], cpu.d[0]
        data = bytes(self.bus.r8(s + i) for i in range(n))
        for i, b in enumerate(data):
            self.bus.w8(d + i, b)

    f_CopyMemQuick = f_CopyMem

    def f_CacheClearU(self):  #vers 1
        pass

    f_CacheClearE = f_CacheClearU

    def f_CacheControl(self):  #vers 1
        self.cpu.d[0] = 0

    def f_GetCC(self):  #vers 1
        self.cpu.d[0] = self.cpu.sr & 0xFFFF

    def f_Supervisor(self):  #vers 1
        """Run the routine at A5 in supervisor mode; it ends with RTE, which returns to the caller."""
        cpu = self.cpu
        ret = cpu.pop32()                                # the caller's return address
        if not cpu.s and not cpu.sp.get("i"):
            cpu.sp["i"] = self.alloc(0x2000) + 0x2000    # a supervisor stack, made on first use
        old = cpu.sr
        cpu.set_sr((old | 0x2000) & ~0xC000)
        cpu._frame0(old, ret, 32)                        # the frame a TRAP #0 would push
        cpu.push32(cpu.a[5])                             # the hook's return pops this into PC

    def make_residents(self, names: list) -> None:  #vers 1
        """A Resident (ROM tag) for each built-in library, in ExecBase's ResModules array, as Kickstart has."""
        b = self.bus
        self.residents = {}
        for name in names:
            full = name + ".library"
            rt = self.alloc(26)
            nm = self.alloc(len(full) + 4)
            ids = self.alloc(len(full) + 24)
            self.put_cstr(nm, full)
            self.put_cstr(ids, f"{name} 47.1 (22.12.2026)\r\n")
            b.w16(rt, 0x4AFC)                            # rt_MatchWord
            b.w32(rt + 2, rt)                            # rt_MatchTag
            b.w32(rt + 6, rt + 26)                       # rt_EndSkip
            b.w8(rt + 10, 0x80)                          # RTF_AUTOINIT
            b.w8(rt + 11, 47)                            # rt_Version
            b.w8(rt + 12, 9)                             # NT_LIBRARY
            b.w8(rt + 13, 0)
            b.w32(rt + 14, nm)
            b.w32(rt + 18, ids)
            b.w32(rt + 22, 0)
            self.residents[full] = rt
        arr = self.alloc(4 * len(self.residents) + 4)
        for i, rt in enumerate(self.residents.values()):
            b.w32(arr + 4 * i, rt)
        b.w32(arr + 4 * len(self.residents), 0)
        b.w32(self.m.base + 300, arr)                    # ResModules

    def f_FindResident(self):  #vers 1
        """Resident (ROM tag) by name in A1, or 0."""
        cpu = self.cpu
        name = self.cstr(cpu.a[1]) if cpu.a[1] else ""
        cpu.d[0] = getattr(self, "residents", {}).get(name, 0)

    # ---- memory handlers, caches, CPU ----
    def f_AddMemHandler(self):  #vers 1
        """Low-memory handlers: kept; Morosa never runs short of memory, so they aren't called."""
        self.mem_handlers = getattr(self, "mem_handlers", []) + [self.cpu.a[1]]

    def f_RemMemHandler(self):  #vers 1
        hs = getattr(self, "mem_handlers", [])
        if self.cpu.a[1] in hs:
            hs.remove(self.cpu.a[1])

    def f_CachePreDMA(self):  #vers 1
        """Address back unchanged; the length (A1 points to it) is all contiguous here."""
        self.cpu.d[0] = self.cpu.a[0]

    def f_CachePostDMA(self):  #vers 1
        pass

    def f_SetSR(self):  #vers 1
        """New SR = (old & ~mask) | (new & mask); D0 = old SR."""
        cpu = self.cpu
        old = cpu.sr
        new, mask = cpu.d[0] & 0xFFFF, cpu.d[1] & 0xFFFF
        cpu.set_sr((old & ~mask) | (new & mask))
        cpu.d[0] = old

    def f_SumKickData(self):  #vers 1
        self.cpu.d[0] = 0

    def f_Debug(self):  #vers 1
        pass

    def f_Alert(self):  #vers 1
        """A dead-end alert (bit 31 of D7) stops the program; a recovery alert is ignored."""
        code = self.cpu.d[7]
        if code & 0x80000000:
            from apps.core.machine import Guru
            raise Guru(f"Alert {code:08X}")

    def f_ColdReboot(self):  #vers 1
        from apps.core.machine import Guru
        raise Guru("the program asked for a reboot")

    def f_Procure(self):  #vers 1
        self.cpu.d[0] = 1

    def f_Vacate(self):  #vers 1
        pass

    # ---- tasks ----
    def f_SetTaskPri(self):  #vers 1
        cpu, b = self.cpu, self.bus
        task = cpu.a[1]
        old = b.r8(task + 9)
        b.w8(task + 9, cpu.d[0] & 0xFF)
        cpu.d[0] = old - 256 if old & 0x80 else old

    def f_SetExcept(self):  #vers 1
        cpu, b = self.cpu, self.bus
        t = b.r32(self.m.base + 276) or self.m.process
        old = b.r32(t + 30)
        b.w32(t + 30, (old & ~cpu.d[1]) | (cpu.d[0] & cpu.d[1]))
        cpu.d[0] = old

    def f_AllocTrap(self):  #vers 1
        """Trap numbers 0-15; D0 = the one given (or the first free for -1), or -1."""
        cpu = self.cpu
        used = getattr(self, "traps", set())
        want = cpu.d[0] & 0xFF
        n = next((i for i in range(16) if i not in used), -1) if want == 0xFF else (want if want not in used else -1)
        if n >= 0:
            used.add(n)
        self.traps = used
        cpu.d[0] = n & 0xFFFFFFFF

    def f_FreeTrap(self):  #vers 1
        getattr(self, "traps", set()).discard(self.cpu.d[0] & 0xFF)

    def f_StackSwap(self):  #vers 1
        """Swap to the stack in the StackSwapStruct at A0 (and back); the return address moves with it."""
        cpu, b = self.cpu, self.bus
        sss = cpu.a[0]
        t = b.r32(self.m.base + 276) or self.m.process
        ret = cpu.pop32()
        lower, upper, sp = b.r32(sss), b.r32(sss + 4), b.r32(sss + 8)
        b.w32(sss, b.r32(t + 58))
        b.w32(sss + 4, b.r32(t + 62))
        b.w32(sss + 8, cpu.a[7])
        b.w32(t + 58, lower)
        b.w32(t + 62, upper)
        cpu.a[7] = sp
        cpu.push32(ret)

    # ---- interrupts ----
    def f_SetIntVector(self):  #vers 1
        vecs = getattr(self, "int_vectors", {})
        n = self.cpu.d[0] & 0xF
        old = vecs.get(n, 0)
        vecs[n] = self.cpu.a[1]
        self.int_vectors = vecs
        self.cpu.d[0] = old

    def f_Cause(self):  #vers 1
        """Run a software interrupt's code now (A1 = is_Data, A5 = is_Code)."""
        b = self.bus
        node = self.cpu.a[1]
        code = b.r32(node + 18)
        if code:
            self.call(code, a={1: b.r32(node + 14), 5: code, 6: self.m.base})

    def f_ObtainQuickVector(self):  #vers 1
        self.cpu.d[0] = 0                                # no quick interrupt vectors

    # ---- lists, structures, libraries ----
    def f_NewMinList(self):  #vers 1
        self.new_list(self.cpu.a[0])

    def f_AllocAbs(self):  #vers 1
        """Allocate D0 bytes at the address in A1; D0 = the address or 0 if that memory is in use."""
        cpu = self.cpu
        start, size = cpu.a[1] & ~7, (cpu.d[0] + (cpu.a[1] & 7) + 7) & ~7
        end = start + size
        for i, (s, e) in enumerate(self.free_list):
            if s <= start and end <= e:
                parts = [(s, start)] if s < start else []
                parts += [(end, e)] if end < e else []
                self.free_list[i:i + 1] = parts
                cpu.d[0] = cpu.a[1]
                return
        cpu.d[0] = 0

    def init_struct(self, table: int, mem: int, size: int) -> None:  #vers 1
        """exec InitStruct: clear size bytes at mem, then run the command bytes at table."""
        b = self.bus
        for i in range(0, size & ~1):
            b.w8(mem + i, 0)
        p, dest = table, mem
        while True:
            cmd = b.r8(p)
            if cmd == 0:
                break
            p += 1
            kind, width, count = cmd >> 6, (cmd >> 4) & 3, (cmd & 15) + 1
            if kind == 2:
                dest = mem + b.r8(p)
                p += 1
            elif kind == 3:
                dest = mem + (b.r8(p) << 16 | b.r8(p + 1) << 8 | b.r8(p + 2))
                p += 3
            n = {0: 4, 1: 2, 2: 1}.get(width, 1)
            if n > 1 and p & 1:
                p += 1                                   # words and longs in the table sit on even addresses
            rd = {4: b.r32, 2: b.r16, 1: b.r8}[n]
            wr = {4: b.w32, 2: b.w16, 1: b.w8}[n]
            if kind == 1:                                # one value repeated
                v = rd(p)
                p += n
                for _ in range(count):
                    wr(dest, v)
                    dest += n
            else:
                for _ in range(count):
                    wr(dest, rd(p))
                    p += n
                    dest += n
            if p & 1:
                p += 1

    def f_InitStruct(self):  #vers 1
        cpu = self.cpu
        self.init_struct(cpu.a[1], cpu.a[2], cpu.d[0] & 0xFFFF)

    def make_functions(self, target: int, funcs: int, base: int) -> int:  #vers 1
        """JMP table below target from an array of word offsets (base given) or longs, ended by -1."""
        b = self.bus
        n = 0
        while True:
            if base:
                off = b.r16(funcs + 2 * n)
                if off == 0xFFFF:
                    break
                addr = (base + (off - 0x10000 if off & 0x8000 else off)) & 0xFFFFFFFF
            else:
                addr = b.r32(funcs + 4 * n)
                if addr == 0xFFFFFFFF:
                    break
            slot = target - 6 * (n + 1)
            b.w16(slot, 0x4EF9)
            b.w32(slot + 2, addr)
            n += 1
        return n * 6

    def f_MakeFunctions(self):  #vers 1
        cpu = self.cpu
        cpu.d[0] = self.make_functions(cpu.a[0], cpu.a[1], cpu.a[2])

    def make_library(self, vectors: int, structure: int, init: int, size: int, seglist: int) -> int:  #vers 1
        """exec MakeLibrary; returns the library base (or what its init routine returns)."""
        b = self.bus
        n = 0
        if b.r16(vectors) == 0xFFFF:
            while b.r16(vectors + 2 + 2 * n) != 0xFFFF:
                n += 1
            funcs, rel = vectors + 2, vectors
        else:
            while b.r32(vectors + 4 * n) != 0xFFFFFFFF:
                n += 1
            funcs, rel = vectors, 0
        neg = (n * 6 + 3) & ~3
        blk = self.alloc(neg + size)
        base = blk + neg
        self.make_functions(base, funcs, rel)
        b.w16(base + 16, neg)
        b.w16(base + 18, size)
        if structure:
            self.init_struct(structure, base, 0)
        if init:
            return self.call(init, d={0: base}, a={0: seglist, 6: self.m.base})
        return base

    def f_MakeLibrary(self):  #vers 1
        cpu = self.cpu
        cpu.d[0] = self.make_library(cpu.a[0], cpu.a[1], cpu.a[2], cpu.d[0], cpu.d[1])

    def f_InitResident(self):  #vers 1
        """Initialise a ROM tag: AUTOINIT tables build and add a library or device; else call its init."""
        cpu, b = self.cpu, self.bus
        rt, seg = cpu.a[1], cpu.d[1]
        init = b.r32(rt + 22)
        cpu.d[0] = 0
        if not init:
            return
        if b.r8(rt + 10) & 0x80:
            size, vec, struct_, fn = b.r32(init), b.r32(init + 4), b.r32(init + 8), b.r32(init + 12)
            base = self.make_library(vec, struct_, fn, size, seg)
            if base:
                kind = b.r8(rt + 12)
                if kind in (9, 3):                       # NT_LIBRARY, NT_DEVICE
                    self._add_lib(base, 350 if kind == 3 else 378)
            cpu.d[0] = base
        else:
            cpu.d[0] = self.call(init, d={0: 0}, a={0: seg, 6: self.m.base})

    def _add_lib(self, base: int, list_off: int) -> None:  #vers 1
        """Put a library (378) or device (350) on its ExecBase list and make it openable by name."""
        cpu = self.cpu
        save = (cpu.a[0], cpu.a[1])
        cpu.a[0], cpu.a[1] = self.m.base + list_off, base
        self.f_AddTail()
        cpu.a[0], cpu.a[1] = save
        nm = self.bus.r32(base + 10)
        if nm and list_off == 378:
            name = self.cstr(nm).lower()
            self.m.libs[name[:-8] if name.endswith(".library") else name] = base

    def f_AddLibrary(self):  #vers 1
        self._add_lib(self.cpu.a[1], 378)

    def f_AddDevice(self):  #vers 1
        self._add_lib(self.cpu.a[1], 350)

    def f_RemLibrary(self):  #vers 1
        base = self.cpu.a[1]
        self.f_Remove()
        for k, v in list(self.m.libs.items()):
            if v == base:
                del self.m.libs[k]
        self.cpu.d[0] = 0

    def f_RemDevice(self):  #vers 1
        self.f_Remove()
        self.cpu.d[0] = 0

    def f_OpenResource(self):  #vers 1
        """Find a resource in ExecBase's ResourceList; none are made yet, so unknown ones give 0, as on a bare Amiga."""
        name = self.cstr(self.cpu.a[1]) if self.cpu.a[1] else ""
        self.cpu.d[0] = self.resources.get(name.lower(), 0) if hasattr(self, "resources") else 0

    def f_AddResource(self):  #vers 1
        node = self.cpu.a[1]
        name = self.cstr(self.bus.r32(node + 10)) if self.bus.r32(node + 10) else ""
        if not hasattr(self, "resources"):
            self.resources = {}
        self.resources[name.lower()] = node

    def f_RemResource(self):  #vers 1
        for k, v in list(getattr(self, "resources", {}).items()):
            if v == self.cpu.a[1]:
                del self.resources[k]

    def f_Allocate(self):  #vers 1
        """Take size bytes from a MemHeader's chunk list (first fit, 8-byte rounded); D0 = block or 0."""
        b, cpu = self.bus, self.cpu
        mh, size = cpu.a[0], (cpu.d[0] + 7) & ~7
        cpu.d[0] = 0
        if not size or b.r32(mh + 28) < size:
            return
        prev, chunk = mh + 16, b.r32(mh + 16)
        while chunk:
            nxt, n = b.r32(chunk), b.r32(chunk + 4)
            if n >= size:
                if n == size:
                    b.w32(prev, nxt)
                else:
                    rest = chunk + size
                    b.w32(rest, nxt)
                    b.w32(rest + 4, n - size)
                    b.w32(prev, rest)
                b.w32(mh + 28, b.r32(mh + 28) - size)
                cpu.d[0] = chunk
                return
            prev, chunk = chunk, nxt

    def f_Deallocate(self):  #vers 1
        """Give a block back to a MemHeader, merging with neighbouring free chunks."""
        b, cpu = self.bus, self.cpu
        mh, block, size = cpu.a[0], cpu.a[1] & ~7, (cpu.d[0] + (cpu.a[1] & 7) + 7) & ~7
        if not block or not size:
            return
        prev, chunk = mh + 16, b.r32(mh + 16)
        while chunk and chunk < block:
            prev, chunk = chunk, b.r32(chunk)
        b.w32(block, chunk)
        b.w32(block + 4, size)
        if chunk and block + size == chunk:                   # merge with the next chunk
            b.w32(block, b.r32(chunk))
            b.w32(block + 4, size + b.r32(chunk + 4))
        b.w32(prev, block)
        if prev != mh + 16 and prev + b.r32(prev + 4) == block:   # merge with the previous chunk
            b.w32(prev + 4, b.r32(prev + 4) + b.r32(block + 4))
            b.w32(prev, b.r32(block))
        b.w32(mh + 28, b.r32(mh + 28) + size)

    def f_SuperState(self):  #vers 1
        self.cpu.d[0] = self.cpu.a[7]

    def f_UserState(self):  #vers 1
        pass

    def f_Forbid(self):  #vers 1
        self.nest += 1

    def f_Permit(self):  #vers 1
        self.nest -= 1

    f_Disable = f_Forbid
    f_Enable = f_Permit

    def f_ReleaseSemaphore(self):  #vers 2
        self._release(self.cpu.a[0])

    f_ReleaseSemaphoreShared = f_ReleaseSemaphore

    # ---- lists ----
    def f_AddHead(self):  #vers 1
        l, n = self.cpu.a[0], self.cpu.a[1]
        b = self.bus
        h = b.r32(l)
        b.w32(n, h)
        b.w32(n + 4, l)
        b.w32(h + 4, n)
        b.w32(l, n)

    def f_AddTail(self):  #vers 1
        l, n = self.cpu.a[0], self.cpu.a[1]
        b = self.bus
        t = b.r32(l + 8)
        b.w32(n, l + 4)
        b.w32(n + 4, t)
        b.w32(t, n)
        b.w32(l + 8, n)

    def f_Remove(self):  #vers 1
        n = self.cpu.a[1]
        b = self.bus
        s, p = b.r32(n), b.r32(n + 4)
        b.w32(p, s)
        b.w32(s + 4, p)

    def f_RemHead(self):  #vers 1
        l = self.cpu.a[0]
        b = self.bus
        n = b.r32(l)
        nx = b.r32(n)
        if nx == 0:
            self.cpu.d[0] = 0
            return
        b.w32(l, nx)
        b.w32(nx + 4, l)
        self.cpu.d[0] = n

    def f_RemTail(self):  #vers 1
        l = self.cpu.a[0]
        b = self.bus
        n = b.r32(l + 8)
        p = b.r32(n + 4)
        if p == 0:
            self.cpu.d[0] = 0
            return
        b.w32(l + 8, p)
        b.w32(p, l + 4)
        self.cpu.d[0] = n

    def f_Insert(self):  #vers 1
        l, n, p = self.cpu.a[0], self.cpu.a[1], self.cpu.a[2]
        b = self.bus
        if p == 0:
            return self.f_AddHead()
        nx = b.r32(p)
        b.w32(n, nx)
        b.w32(n + 4, p)
        b.w32(p, n)
        b.w32(nx + 4, n)

    def f_Enqueue(self):  #vers 1
        l, n = self.cpu.a[0], self.cpu.a[1]
        b = self.bus
        pri = lambda x: b.r8(x + 9) - 256 if b.r8(x + 9) > 127 else b.r8(x + 9)
        cur = b.r32(l)
        while b.r32(cur) and pri(cur) >= pri(n):
            cur = b.r32(cur)
        p = b.r32(cur + 4)
        b.w32(n, cur)
        b.w32(n + 4, p)
        b.w32(p, n)
        b.w32(cur + 4, n)

    def f_AddIntServer(self):  #vers 1
        """Add an interrupt server; vertical blank (5) servers run once a frame (Machine._interrupts)."""
        servers = self.int_servers.setdefault(self.cpu.d[0] & 0xF, [])
        if self.cpu.a[1] not in servers:
            servers.append(self.cpu.a[1])

    def f_RemIntServer(self):  #vers 1
        servers = self.int_servers.get(self.cpu.d[0] & 0xF, [])
        if self.cpu.a[1] in servers:
            servers.remove(self.cpu.a[1])

    def f_FindName(self):  #vers 1
        cpu = self.cpu
        start, name = cpu.a[0], self.cstr(cpu.a[1])
        b = self.bus
        n = b.r32(start)
        while b.r32(n):
            nm = b.r32(n + 10)
            if nm and self.cstr(nm) == name:
                cpu.d[0] = n
                return
            n = b.r32(n)
        cpu.d[0] = 0

    # ---- libraries ----
    def f_OpenLibrary(self):  #vers 1
        cpu = self.cpu
        name = self.cstr(cpu.a[1]).lower()
        base = self.m.open_library(name, cpu.d[0])
        cpu.d[0] = base

    def f_OldOpenLibrary(self):  #vers 1
        self.cpu.d[0] = self.m.open_library(self.cstr(self.cpu.a[1]).lower(), 0)

    def f_CloseLibrary(self):  #vers 1
        pass

    # ---- tasks, signals, messages ----
    def f_execPrivate17(self):  #vers 1
        self.cpu.d[0] = 0

    def f_SetFunction(self):  #vers 1
        cpu, b = self.cpu, self.bus
        lib, off, new = cpu.a[1], cpu.a[0], cpu.d[0]
        off = off - (1 << 32) if off >> 31 else off
        slot = lib + off
        hook = cpu.hooks.pop(slot, None)
        if hook is not None:
            old = self.alloc(8)
            cpu.hooks[old] = hook
        else:
            old = b.r32(slot + 2)
        b.w16(slot, 0x4EF9)
        b.w32(slot + 2, new)
        cpu.d[0] = old

    def f_FindTask(self):  #vers 1
        cpu = self.cpu
        cpu.d[0] = self.m.process if cpu.a[1] == 0 else self.m.find_task(self.cstr(cpu.a[1]))

    def f_SetSignal(self):  #vers 1
        cpu = self.cpu
        t = self.m.process
        old = self.bus.r32(t + 26)
        new = (old & ~cpu.d[1]) | (cpu.d[0] & cpu.d[1])
        self.bus.w32(t + 26, new)
        cpu.d[0] = old

    def f_AllocSignal(self):  #vers 1
        cpu = self.cpu
        t = self.m.process
        alloc = self.bus.r32(t + 18)
        n = cpu.d[0]
        sn = n if n < 0x80000000 and n < 32 else next((i for i in range(16, 32) if not alloc >> i & 1), -1)
        if sn >= 0 and not alloc >> sn & 1:
            self.bus.w32(t + 18, alloc | 1 << sn)
            cpu.d[0] = sn
        else:
            cpu.d[0] = 0xFFFFFFFF

    def f_FreeSignal(self):  #vers 1
        t = self.m.process
        n = self.cpu.d[0]
        if n < 32:
            self.bus.w32(t + 18, self.bus.r32(t + 18) & ~(1 << n))

    def f_Signal(self):  #vers 1
        t = self.cpu.a[1]
        self.bus.w32(t + 26, self.bus.r32(t + 26) | self.cpu.d[0])

    def f_Wait(self):  #vers 1
        cpu = self.cpu
        t = self.m.process
        want = cpu.d[0]
        got = self.bus.r32(t + 26) & want
        if not got:
            got = self.m.wait_signals(want)
            if not got:
                raise Unimplemented("Wait would block forever: no signal source")
        self.bus.w32(t + 26, self.bus.r32(t + 26) & ~got)
        cpu.d[0] = got

    def f_CreateMsgPort(self):  #vers 2
        cpu = self.cpu
        p = self.alloc(34)
        saved = cpu.d[0]
        cpu.d[0] = 0xFFFFFFFF
        self.f_AllocSignal()
        sb = cpu.d[0] & 0xFF
        cpu.d[0] = saved
        self.bus.w8(p + 8, 4)
        self.bus.w8(p + 15, sb)
        self.bus.w32(p + 16, self.m.process)
        self.new_list(p + 20)
        self.bus.w8(p + 28, 5)
        cpu.d[0] = p

    def f_DeleteMsgPort(self):  #vers 1
        self.free(self.cpu.a[0], 34)

    def f_PutMsg(self):  #vers 2
        cpu = self.cpu
        port, msg = cpu.a[0], cpu.a[1]
        cpu.a[0], cpu.a[1] = port + 20, msg
        self.f_AddTail()
        cpu.a[0] = port
        task = self.bus.r32(port + 16)
        if task and self.bus.r8(port + 14) & 3 == 0:
            self.bus.w32(task + 26, self.bus.r32(task + 26) | 1 << (self.bus.r8(port + 15) & 31))

    def f_GetMsg(self):  #vers 1
        cpu = self.cpu
        port = cpu.a[0]
        cpu.a[0] = port + 20
        self.f_RemHead()

    def f_ReplyMsg(self):  #vers 1
        cpu = self.cpu
        msg = cpu.a[1]
        rp = self.bus.r32(msg + 14)
        if rp:
            cpu.a[0], cpu.a[1] = rp + 20, msg
            self.bus.w8(msg + 8, 7)
            self.f_AddTail()

    def f_WaitPort(self):  #vers 3
        cpu = self.cpu
        port = cpu.a[0]
        b = self.bus
        while b.r32(port + 20) == port + 24:
            got = self.m.wait_signals(1 << (b.r8(port + 15) & 31))
            if not got:
                raise Unimplemented("WaitPort on an empty port: no message source")
            t = self.m.process                           # like Wait: the signal that woke us is used up
            b.w32(t + 26, b.r32(t + 26) & ~got)
        cpu.d[0] = b.r32(port + 20)

    # ---- formatting ----
    def f_RawDoFmt(self):  #vers 2
        cpu = self.cpu
        put, data = cpu.a[2], cpu.a[3]
        out, args = self.format(cpu.a[0], cpu.a[1])
        if put == 0:
            cpu.d[0] = data
            return
        if put == 1:
            raise Unimplemented("RawDoFmt with a2 = 1 (internal buffer)")
        for ch in out:
            self.call(put, {0: ch}, {3: data})
            data = self.last_a3
        cpu.d[0] = args

    def format(self, fmt: int, args: int):  #vers 2
        """RawDoFmt formatting: (bytes including the final NUL, end of args)."""
        out = bytearray()
        i = 0
        b = self.bus

        def nxt(size):
            nonlocal args
            if size == 2:
                v = b.r16(args)
                args += 2
                return v if v < 0x8000 else v - 0x10000
            v = b.r32(args)
            args += 4
            return v

        while True:
            ch = b.r8(fmt + i)
            i += 1
            if ch != 0x25:
                out.append(ch)
                if ch == 0:
                    break
                continue
            spec = ""
            while True:
                c = chr(b.r8(fmt + i))
                i += 1
                spec += c
                if c in "dDuUxXsScCb%":
                    break
            m = re.match(r"(-?)(0?)(\d*)(?:\.(\d*))?(l?)([dDuUxXsScCb%])$", spec)   # "%12.s": a dot alone = no limit
            if not m:
                out.extend(spec.encode())
                continue
            left, zero, w, prec, ell, k = m.groups()
            if k == "%":
                out.append(0x25)
                continue
            if k in "sS":
                p = nxt(4)
                txt = self.cstr(p) if p else "(null)"
                if prec:
                    txt = txt[:int(prec)]
            elif k == "b":
                p = nxt(4) << 2
                n = b.r8(p)
                txt = bytes(b.r8(p + 1 + j) for j in range(n)).decode("latin-1")
            elif k in "cC":
                v = nxt(4 if ell else 2)
                txt = chr(v & 0xFF)
            elif k in "dD":
                v = nxt(4 if ell else 2)
                if ell and v >= 0x80000000:
                    v -= 1 << 32
                txt = str(v)
            elif k in "uU":
                v = nxt(4 if ell else 2)
                txt = str(v & (0xFFFFFFFF if ell else 0xFFFF))
            else:
                v = nxt(4 if ell else 2)
                txt = format(v & (0xFFFFFFFF if ell else 0xFFFF), "x" if k == "x" else "X")
            if w:
                n = int(w)
                txt = txt.ljust(n) if left else txt.rjust(n, "0" if zero else " ")
            out.extend(txt.encode("latin-1", "replace"))
        return out, args

    # ---- pools, semaphores, ports ----
    def f_CreatePool(self):  #vers 1
        a = self.alloc(16)
        self.pools[a] = []
        self.cpu.d[0] = a

    def f_DeletePool(self):  #vers 1
        for addr, size in self.pools.pop(self.cpu.a[0], []):
            self.free(addr, size)
        self.free(self.cpu.a[0], 16)

    def f_AllocPooled(self):  #vers 1
        cpu = self.cpu
        a = self.alloc(cpu.d[0], True)
        if a:
            self.pools[cpu.a[0]].append((a, cpu.d[0]))
        cpu.d[0] = a

    def f_FreePooled(self):  #vers 1
        cpu = self.cpu
        pool = self.pools.get(cpu.a[0], [])
        for i, (a, n) in enumerate(pool):
            if a == cpu.a[1]:
                self.free(a, n)
                del pool[i]
                break

    # ---- semaphores: one task runs at a time here, so obtaining always succeeds; counts and owner are kept ----
    def _init_semaphore(self, sem: int) -> None:  #vers 1
        """SignalSemaphore: NestCount 14, WaitQueue 16, MultipleLink 28, Owner 40, QueueCount 44 (-1 = free)."""
        b = self.bus
        for i in range(14, 46, 2):
            b.w16(sem + i, 0)
        b.w8(sem + 8, 15)                                # NT_SIGNALSEM
        b.w32(sem + 16, sem + 20)                        # empty MinList: head -> &tail, tailpred -> &head
        b.w32(sem + 24, sem + 16)
        b.w16(sem + 44, 0xFFFF)

    def _obtain(self, sem: int) -> None:  #vers 1
        b = self.bus
        b.w16(sem + 14, (b.r16(sem + 14) + 1) & 0xFFFF)
        b.w16(sem + 44, (b.r16(sem + 44) + 1) & 0xFFFF)
        b.w32(sem + 40, b.r32(self.m.base + 276) or self.m.process)

    def _release(self, sem: int) -> None:  #vers 1
        b = self.bus
        if b.r16(sem + 44) == 0xFFFF:
            return                                       # not held: nothing to release
        n = (b.r16(sem + 14) - 1) & 0xFFFF
        b.w16(sem + 14, n)
        b.w16(sem + 44, (b.r16(sem + 44) - 1) & 0xFFFF)
        if n == 0:
            b.w32(sem + 40, 0)

    def f_InitSemaphore(self):  #vers 2
        self._init_semaphore(self.cpu.a[0])

    def f_ObtainSemaphore(self):  #vers 2
        self._obtain(self.cpu.a[0])

    f_ObtainSemaphoreShared = f_ObtainSemaphore

    def f_AttemptSemaphore(self):  #vers 2
        self._obtain(self.cpu.a[0])
        self.cpu.d[0] = 1

    f_AttemptSemaphoreShared = f_AttemptSemaphore

    def f_ObtainSemaphoreList(self):  #vers 1
        """Obtain every semaphore on the list at A0."""
        b = self.bus
        n = b.r32(self.cpu.a[0])
        while n and b.r32(n):
            self._obtain(n)
            n = b.r32(n)

    def f_ReleaseSemaphoreList(self):  #vers 1
        b = self.bus
        n = b.r32(self.cpu.a[0])
        while n and b.r32(n):
            self._release(n)
            n = b.r32(n)

    def f_AddSemaphore(self):  #vers 1
        """Initialise a named semaphore and put it on ExecBase's SemaphoreList."""
        cpu = self.cpu
        sem = cpu.a[1]
        self._init_semaphore(sem)
        cpu.a[0], cpu.a[1] = self.m.base + 532, sem
        self.f_AddTail()

    def f_RemSemaphore(self):  #vers 1
        self.f_Remove()

    def f_FindSemaphore(self):  #vers 1
        """Public semaphore by name (A1) on ExecBase's SemaphoreList; D0 = it or 0."""
        cpu, b = self.cpu, self.bus
        want = self.cstr(cpu.a[1]) if cpu.a[1] else ""
        n = b.r32(self.m.base + 532)
        cpu.d[0] = 0
        while n and b.r32(n):
            nm = b.r32(n + 10)
            if nm and self.cstr(nm) == want:
                cpu.d[0] = n
                return
            n = b.r32(n)

    def f_AddPort(self):  #vers 1
        cpu = self.cpu
        self.ports[self.cstr(self.bus.r32(cpu.a[1] + 10))] = cpu.a[1] if self.bus.r32(cpu.a[1] + 10) else 0

    def f_RemPort(self):  #vers 1
        for k, v in list(self.ports.items()):
            if v == self.cpu.a[1]:
                del self.ports[k]

    def f_FindPort(self):  #vers 1
        self.cpu.d[0] = self.ports.get(self.cstr(self.cpu.a[1]), 0)
