#this belongs in apps/core/devices.py - Version: 3
# X-Seti - November 17 2026 - Morosa - Morosa Devices.

"""
Morosa devices - exec device calls and timer.device; other devices fail to open.
"""

##Methods list -
# Devices
# Devices._pending
# Devices._reply
# Devices._start
# Devices.poll_timers
# Devices.f_AbortIO
# Devices.f_BeginIO
# Devices.f_CheckIO
# Devices.f_CloseDevice
# Devices.f_CreateIORequest
# Devices.f_DeleteIORequest
# Devices.f_DoIO
# Devices.f_OpenDevice
# Devices.f_SendIO
# Devices.f_WaitIO
# Timer
# Timer.f_AddTime
# Timer.f_CmpTime
# Timer.f_GetSysTime
# Timer.f_ReadEClock
# Timer.f_SubTime
# Timer._now

import time

AMIGA_EPOCH = 252460800
IOERR_OPENFAIL = 0xFFFFFFFF
TR_ADDREQUEST, TR_GETSYSTIME, TR_SETSYSTIME = 9, 10, 11
CMD_FLUSH = 8
IOF_QUICK, NT_MESSAGE, NT_REPLYMSG, IOERR_ABORTED = 1, 5, 7, 0xFE


class Devices:
    """Mixed into Exec: IORequest handling; timer.device is the only device."""

    def f_CreateIORequest(self):  #vers 1
        cpu = self.cpu
        size = max(cpu.d[0], 48)
        io = self.alloc(size)
        self.bus.w8(io + 8, 5)
        self.bus.w16(io + 18, size)
        self.bus.w32(io + 14, cpu.a[0])
        cpu.d[0] = io

    def f_DeleteIORequest(self):  #vers 1
        io = self.cpu.a[0]
        if io:
            self.free(io, self.bus.r16(io + 18))

    def f_OpenDevice(self):  #vers 1
        cpu = self.cpu
        name = self.cstr(cpu.a[0]).lower()
        io = cpu.a[1]
        if name == "timer.device":
            base = self.m.libs.get("timer") or self.m.add_library("timer", 47)
            if base - 30 not in self.cpu.hooks:          # the device's own BeginIO / AbortIO vectors
                self.bus.w16(base - 30, 0x4E75)
                self.bus.w16(base - 36, 0x4E75)
                self.cpu.hooks[base - 30] = self.m._hook("timer", "BeginIO", self)
                self.cpu.hooks[base - 36] = self.m._hook("timer", "AbortIO", self)
            self.bus.w32(io + 20, base)
            self.bus.w32(io + 24, cpu.d[0])
            self.bus.w8(io + 31, 0)
            cpu.d[0] = 0
        else:
            self.bus.w32(io + 20, 0)
            self.bus.w8(io + 31, 0xFF)
            cpu.d[0] = IOERR_OPENFAIL

    def f_CloseDevice(self):  #vers 1
        self.bus.w32(self.cpu.a[1] + 20, 0)

    def _io(self, io: int) -> None:  #vers 1
        b = self.bus
        cmd = b.r16(io + 28)
        b.w8(io + 31, 0)
        if cmd == TR_ADDREQUEST:
            end = time.time() + b.r32(io + 32) + b.r32(io + 36) / 1e6
            while time.time() < end:
                if self.m.abort:
                    break
                time.sleep(min(0.05, max(0, end - time.time())))
        elif cmd == TR_GETSYSTIME:
            t = time.time()
            b.w32(io + 32, int(t) - AMIGA_EPOCH)
            b.w32(io + 36, int(t % 1 * 1e6))
        elif cmd not in (TR_SETSYSTIME, CMD_FLUSH, 1, 2):
            b.w8(io + 31, 0xFD)
        b.w8(io + 8, 7)

    # ---- requests that finish later (timer delays): replied to their port when due ----
    def _start(self, io: int) -> None:  #vers 1
        """Begin a request without waiting: a timer delay is queued, anything else finishes now."""
        b = self.bus
        if b.r16(io + 28) == TR_ADDREQUEST:
            due = time.time() + b.r32(io + 32) + b.r32(io + 36) / 1e6
            b.w8(io + 31, 0)
            b.w8(io + 30, b.r8(io + 30) & ~IOF_QUICK)
            b.w8(io + 8, NT_MESSAGE)                     # in progress
            self.timer_queue = [(d, r) for d, r in getattr(self, "timer_queue", []) if r != io] + [(due, io)]
            return
        self._io(io)
        self._reply(io)

    def _reply(self, io: int) -> None:  #vers 1
        """Put a finished request on its reply port (signalling the task) and mark it replied."""
        b = self.bus
        port = b.r32(io + 14)
        if port:
            cpu = self.cpu
            saved = (cpu.a[0], cpu.a[1])
            cpu.a[0], cpu.a[1] = port, io
            self.f_PutMsg()
            cpu.a[0], cpu.a[1] = saved
        b.w8(io + 8, NT_REPLYMSG)

    def poll_timers(self) -> None:  #vers 1
        """Reply every queued timer request whose time has come (called between CPU slices and while waiting)."""
        q = getattr(self, "timer_queue", None)
        if not q:
            return
        now = time.time()
        due = [io for d, io in q if d <= now]
        if due:
            self.timer_queue = [(d, io) for d, io in q if d > now]
            for io in due:
                self._reply(io)

    def _pending(self, io: int) -> bool:
        return any(r == io for _d, r in getattr(self, "timer_queue", []))

    def f_DoIO(self):  #vers 1
        io = self.cpu.a[1]
        self._io(io)
        self.cpu.d[0] = self.bus.r8(io + 31)

    def f_SendIO(self):  #vers 2
        self._start(self.cpu.a[1])

    def f_BeginIO(self):  #vers 1
        """Device BeginIO: IOF_QUICK requests that can finish now do so without a reply."""
        b, io = self.bus, self.cpu.a[1]
        if b.r8(io + 30) & IOF_QUICK and b.r16(io + 28) != TR_ADDREQUEST:
            self._io(io)
            b.w8(io + 8, NT_REPLYMSG)
            return
        self._start(io)

    def f_WaitIO(self):  #vers 2
        """Wait for a request to finish, take it off its reply port; D0 = io_Error."""
        b, io = self.bus, self.cpu.a[1]
        while self._pending(io):
            if self.m.abort:
                from apps.core.machine import Guru
                raise Guru("stopped")
            due = min(d for d, r in self.timer_queue if r == io)
            time.sleep(max(0.0, min(0.02, due - time.time())))
            self.poll_timers()
        if b.r8(io + 8) == NT_REPLYMSG and b.r32(io) and b.r32(io + 4):
            port = b.r32(io + 14)
            node, ok = (b.r32(port + 20) if port else 0), False
            while node and b.r32(node):                  # only unlink it if it really is on the port
                if node == io:
                    ok = True
                    break
                node = b.r32(node)
            if ok:
                cpu = self.cpu
                saved = cpu.a[1]
                cpu.a[1] = io
                self.f_Remove()
                cpu.a[1] = saved
        self.cpu.d[0] = b.r8(io + 31)

    def f_CheckIO(self):  #vers 2
        """0 while the request is still running, else the request."""
        self.poll_timers()
        io = self.cpu.a[1]
        self.cpu.d[0] = 0 if self._pending(io) else io

    def f_AbortIO(self):  #vers 2
        """Cancel a queued request: it is replied with IOERR_ABORTED."""
        io = self.cpu.a[1]
        if self._pending(io):
            self.timer_queue = [(d, r) for d, r in self.timer_queue if r != io]
            self.bus.w8(io + 31, IOERR_ABORTED)
            self._reply(io)
        self.cpu.d[0] = 0


ECLOCK = 709379                                    # PAL E-clock, ticks a second

class Timer:
    """timer.device library functions."""

    def __init__(self, machine):  #vers 2
        self.cpu = machine.cpu
        self.bus = machine.bus
        self.machine = machine                       # its exec keeps the E-clock's correction

    def _now(self) -> float:  #vers 1
        return time.time()

    def _cpu_now(self) -> float:  #vers 3
        """The E-clock's time: the computer's clock less the time the window and the rest of the desktop
        took between CPU slices (the machine thread waiting for Python's lock), so a program timing its
        own work sees only the time it ran, as on a real Amiga."""
        x = self.machine.exec
        core = getattr(self.cpu, "core", None)
        if getattr(x, "in_slice", False) and not getattr(x, "waited", False):
            if hasattr(core, "cycles_run") and getattr(x, "rate_now", None):
                # inside a CPU slice: its start plus the cycles run so far, as the slice's end will count them
                v = x.vstart + core.cycles_run() / x.rate_now + x.hook_cpu
            else:                                       # a core built before cycles_run: its CPU time so far
                v = x.vstart + max(0.0, time.thread_time() - x.slice_cpu0 - x.hook_cpu)
        else:
            v = time.time() - getattr(x, "stolen", 0.0)
        last = getattr(x, "vlast", 0.0)
        v = max(v, last + 1e-7)                         # always moves on, however short the work
        x.vlast = v
        return v

    def _tv(self, a: int) -> int:  #vers 1
        return self.bus.r32(a) * 1000000 + self.bus.r32(a + 4)

    def _put(self, a: int, us: int) -> None:  #vers 1
        self.bus.w32(a, (us // 1000000) & 0xFFFFFFFF)
        self.bus.w32(a + 4, us % 1000000)

    def f_AddTime(self):  #vers 1
        a, b = self.cpu.a[0], self.cpu.a[1]
        self._put(a, self._tv(a) + self._tv(b))

    def f_SubTime(self):  #vers 1
        a, b = self.cpu.a[0], self.cpu.a[1]
        self._put(a, self._tv(a) - self._tv(b))

    def f_CmpTime(self):  #vers 1
        a, b = self._tv(self.cpu.a[0]), self._tv(self.cpu.a[1])
        self.cpu.d[0] = 0 if a == b else 1 if a < b else 0xFFFFFFFF

    def f_GetSysTime(self):  #vers 1
        t = self._now()
        self.bus.w32(self.cpu.a[0], int(t) - AMIGA_EPOCH)
        self.bus.w32(self.cpu.a[0] + 4, int(t % 1 * 1e6))

    def f_ReadEClock(self):  #vers 3
        """64-bit E-clock count in the EClockVal at A0; D0 = ticks a second (PAL 709379)."""
        t = int(self._cpu_now() * ECLOCK)
        a = self.cpu.a[0]
        self.bus.w32(a, (t >> 32) & 0xFFFFFFFF)
        self.bus.w32(a + 4, t & 0xFFFFFFFF)
        self.cpu.d[0] = ECLOCK
