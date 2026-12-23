#this belongs in tests/test_amiga_layer.py - Version: 1
# X-Seti - December 22 2026 - Morosa - Tests for the Amiga layer (morosa-run and the OS layer).

"""
Tests for running Amiga programs on the Linux desktop: the file type, morosa-run's options,
and the OS layer pieces SysInfo needed (memory list, gadgets, interrupt servers, open bus).
Run with: python3 -m unittest discover -s tests
Set MOROSA_SLOW_TESTS=1 to also run SysInfo from SysInfo.adf.
"""

import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import amiga_progs
from apps.methods import amiga_filetype as ft


def _morosa_run():
    loader = importlib.machinery.SourceFileLoader("morosa_run", os.path.join(ROOT, "morosa-run"))
    spec = importlib.util.spec_from_loader("morosa_run", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _machine(out=None, core=""):
    from apps.core import machine as mm
    from apps.methods import config, shell as sh
    s = sh.Shell(config.ensure_amisys(), out=lambda x: None)
    return mm.Machine(s, 68020, out=out or (lambda b: None), inp=lambda: b"", core=core)


class FileType(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def _file(self, name, data):
        p = os.path.join(self.dir, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_kinds(self):
        self.assertEqual(ft.kind(self._file("Hello", amiga_progs.hello())), "program")
        self.assertEqual(ft.kind(self._file("x.library", amiga_progs.library_file())), "library")
        self.assertEqual(ft.kind(self._file("notes.txt", b"hello")), "")
        self.assertEqual(ft.kind(os.path.join(self.dir, "missing")), "")

    def test_install_and_uninstall(self):
        home = tempfile.mkdtemp()
        old = dict(os.environ)
        try:
            os.environ["HOME"] = home
            os.environ["XDG_DATA_HOME"] = os.path.join(home, "data")
            calls = []
            done = ft.install("/opt/morosa/morosa-run", run=lambda cmd, check: calls.append(cmd))
            xml = os.path.join(home, "data", "mime", "packages", "morosa-amiga.xml")
            desktop = os.path.join(home, "data", "applications", "morosa-run.desktop")
            self.assertTrue(os.path.exists(xml))
            self.assertIn("0x000003f3", open(xml).read())
            text = open(desktop).read()
            self.assertIn("Exec=/opt/morosa/morosa-run %f", text)
            self.assertIn("MimeType=application/x-amiga-executable;", text)
            self.assertTrue(os.path.islink(os.path.join(home, ".local", "bin", "morosa-run")))
            menu = os.path.join(home, "data", "kio", "servicemenus", "morosa-amiga-disk.desktop")
            self.assertIn("X-KDE-Submenu=Amiga", open(menu).read())
            self.assertTrue(os.access(menu, os.X_OK))
            self.assertTrue(done)
            ft.uninstall(run=lambda cmd, check: None)
            self.assertFalse(os.path.exists(xml) or os.path.exists(desktop))
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_binfmt_help_has_magic(self):
        self.assertIn("\\x00\\x00\\x03\\xf3", ft.binfmt_help("/x/morosa-run"))


class Disks(unittest.TestCase):
    def test_disk_set(self):
        from apps.methods import disk_boot
        d = tempfile.mkdtemp()
        for n in ("Game_Disk1.adf", "Game_Disk2.adf", "Game_Disk3.adf", "Other.adf"):
            with open(os.path.join(d, n), "wb") as f:
                f.write(b"\0" * 901120)
        open(os.path.join(d, "Game_Disk4.adf"), "wb").close()   # empty: not part of the set
        got = [os.path.basename(p) for p in disk_boot.disk_set(os.path.join(d, "Game_Disk2.adf"))]
        self.assertEqual(got, ["Game_Disk1.adf", "Game_Disk2.adf", "Game_Disk3.adf"])
        self.assertEqual([os.path.basename(p) for p in disk_boot.disk_set(os.path.join(d, "Other.adf"))], ["Other.adf"])

    def test_options(self):
        mr = _morosa_run()
        o = mr.parse(["--profile", "A1200", "Game.adf"])
        self.assertEqual((o["profile"], o["program"]), ("A1200", "Game.adf"))
        self.assertEqual(mr.parse(["--extract", "Game.adf"])["action"], "extract")


class Options(unittest.TestCase):
    def test_parse(self):
        mr = _morosa_run()
        o = mr.parse(["--cpu", "68030", "SysInfo", "-v", "ALL"])
        self.assertEqual((o["cpu"], o["program"], o["args"]), (68030, "SysInfo", ["-v", "ALL"]))
        self.assertEqual(mr.parse(["--install"])["action"], "install")
        self.assertEqual(mr.parse(["--", "-odd-name"])["program"], "-odd-name")
        with self.assertRaises(SystemExit):
            mr.parse(["--bogus"])

    def test_refuses_library(self):
        mr = _morosa_run()
        mr.error_box = lambda title, text: None           # no modal box in tests
        d = tempfile.mkdtemp()
        p = os.path.join(d, "foo.library")
        with open(p, "wb") as f:
            f.write(amiga_progs.library_file())
        self.assertEqual(mr.main([p]), 2)


class OsLayer(unittest.TestCase):
    def test_hello_prints_and_returns(self):
        got = bytearray()
        m = _machine(out=got.extend)
        d = tempfile.mkdtemp()
        p = os.path.join(d, "Hello")
        with open(p, "wb") as f:
            f.write(amiga_progs.hello("hi there\n", rc=7))
        self.assertEqual(m.run(p), 7)
        self.assertEqual(bytes(got), b"hi there\n")

    def test_memory_list_and_avail(self):
        m = _machine()
        ex, b = m.exec, m.bus
        head = b.r32(m.base + 322)
        names = []
        while b.r32(head):
            names.append(ex.cstr(b.r32(head + 10)))
            head = b.r32(head)
        self.assertEqual(names[0], "chip memory")
        stats = ex.mem_stats()
        self.assertEqual(stats["chip"][1], 0x200000 - 0x2000)
        m.cpu.d[1] = 2                                   # MEMF_CHIP
        ex.f_AvailMem()
        self.assertEqual(m.cpu.d[0], stats["chip"][0])
        m.cpu.a[1] = 0x1000
        ex.f_TypeOfMem()
        self.assertEqual(m.cpu.d[0], 0)                  # below the heap: not memory to hand out
        m.cpu.a[1] = 0x100000
        ex.f_TypeOfMem()
        self.assertEqual(m.cpu.d[0], 3)                  # chip, public

    def test_free_null_keeps_execbase(self):
        m = _machine()
        before = m.bus.r32(4)
        m.exec.free(0, 64)
        a = m.exec.alloc(64)
        self.assertGreaterEqual(a, 0x2000)
        self.assertEqual(m.bus.r32(4), before)

    def test_open_bus_reads_zero(self):
        m = _machine()
        self.assertEqual(m.bus.r32(0x1000000 + 0x10000000), 0)

    def test_intuitionbase_points_at_screen(self):
        m = _machine()
        it = m.owners["intuition"]
        base = m.libs["intuition"]
        self.assertEqual(m.bus.r32(base + 60), it.wb)    # FirstScreen
        self.assertEqual(m.bus.r32(base + 56), it.wb)    # ActiveScreen

    def test_gadget_click_sends_gadgetup(self):
        m = _machine()
        it, b = m.owners["intuition"], m.bus
        win = it._window(10, 10, 200, 100, "Test", it._wb_screen(), 0x40 | 0x8, 0)
        g = m.exec.alloc(44)
        for off, v in ((4, 20), (6, 30), (8, 60), (10, 12)):
            b.w16(g + off, v)
        b.w16(g + 14, 0x1)                               # GACT_RELVERIFY
        b.w16(g + 16, 0x1)                               # GTYP_BOOLGADGET
        b.w16(g + 38, 42)                                # GadgetID
        m.cpu.a[0], m.cpu.a[1], m.cpu.d[0], m.cpu.d[1] = win, g, 0xFFFF, 1
        it.f_AddGList()
        it.post(win, 0x8, 0x68, 0, 0, 30, 35)            # select down on the gadget
        it.post(win, 0x8, 0xE8, 0, 0, 30, 35)            # select up on it
        port = b.r32(win + 86)
        msg = b.r32(port + 20)
        classes = []
        while b.r32(msg):
            classes.append((b.r32(msg + 20), b.r32(msg + 28)))
            msg = b.r32(msg)
        self.assertIn((0x40, g), classes)
        self.assertNotIn(0x8, [c for c, _ in classes])   # the gadget took the click

    def test_prop_gadget_drag(self):
        m = _machine()
        it, b = m.owners["intuition"], m.bus
        win = it._window(0, 0, 200, 100, "Test", it._wb_screen(), 0x40, 0)
        g, pi = m.exec.alloc(44), m.exec.alloc(22)
        for off, v in ((4, 180), (6, 15), (8, 12), (10, 80)):
            b.w16(g + off, v)
        b.w16(g + 14, 0x1)
        b.w16(g + 16, 3)                                 # GTYP_PROPGADGET
        b.w32(g + 34, pi)
        b.w16(pi, 0x1 | 0x4)                             # AUTOKNOB | FREEVERT
        b.w16(pi + 8, 0x4000)                            # knob a quarter of the bar
        m.cpu.a[0], m.cpu.a[1], m.cpu.d[0], m.cpu.d[1] = win, g, 0xFFFF, 1
        it.f_AddGList()
        it.post(win, 0x8, 0x68, 0, 0, 185, 90)
        it.post(win, 0x8, 0xE8, 0, 0, 185, 90)
        self.assertGreater(b.r16(pi + 4), 0xE000)        # dragged to the bottom

    def test_vblank_server_runs(self):
        m = _machine()
        ex, b = m.exec, m.bus
        code = ex.alloc(16)
        counter = ex.alloc(4)
        b.w16(code, 0x52B9)                              # addq.l #1,counter
        b.w32(code + 2, counter)
        b.w16(code + 6, 0x7000)                          # moveq #0,d0
        b.w16(code + 8, 0x4E75)                          # rts
        node = ex.alloc(22)
        b.w32(node + 18, code)
        m.cpu.d[0], m.cpu.a[1] = 5, node
        ex.f_AddIntServer()
        for _ in range(3):
            m.chips.t0 -= 0.05                           # pretend a few frames went by
            m._interrupts()
        self.assertGreaterEqual(b.r32(counter), 3)
        m.cpu.d[0], m.cpu.a[1] = 5, node
        ex.f_RemIntServer()
        self.assertEqual(ex.int_servers[5], [])

    def test_window_on_own_screen_draws_onto_it(self):
        m = _machine()
        it, b, g = m.owners["intuition"], m.bus, m.owners["graphics"]
        scr = it._screen(320, 200, 3, "Game")
        sbm = b.r32(scr + 88)
        plane0 = b.r32(sbm + 8)
        b.w8(plane0 + 10 * 40 + 2, 0xFF)                 # something on the screen under the window
        win = it._window(16, 10, 64, 20, "", scr, 0, 0x800)
        self.assertEqual(b.r8(plane0 + 10 * 40 + 2), 0)  # cleared under the new window
        rp = b.r32(win + 50)
        g._put(b.r32(rp + 4), 0, 0, 1)                   # the window's top-left pixel...
        self.assertEqual(b.r8(plane0 + 10 * 40 + 2), 0x80)   # ...is the screen's pixel at (16, 10)
        m.cpu.a[0] = win
        it.f_CloseWindow()
        self.assertEqual(b.r8(plane0 + 10 * 40 + 2), 0xFF)   # what was under it is back

    def test_newwindow_gadgets_attached(self):
        m = _machine()
        it, b = m.owners["intuition"], m.bus
        g = m.exec.alloc(44)
        for off, v in ((4, 5), (6, 5), (8, 20), (10, 10)):
            b.w16(g + off, v)
        nw = m.exec.alloc(48)
        for off, v in ((0, 0), (2, 0), (4, 100), (6, 50)):
            b.w16(nw + off, v)
        b.w32(nw + 10, 0x40)
        b.w32(nw + 18, g)
        m.cpu.a[0] = nw
        it.f_OpenWindow()
        self.assertEqual(b.r32(m.cpu.d[0] + 62), g)

    def test_allocate_deallocate(self):
        m = _machine()
        ex, b = m.exec, m.bus
        mh, mem = ex.alloc(32), ex.alloc(256)
        b.w32(mh + 16, mem)
        b.w32(mem, 0)
        b.w32(mem + 4, 256)
        b.w32(mh + 28, 256)
        m.cpu.a[0], m.cpu.d[0] = mh, 100
        ex.f_Allocate()
        a1 = m.cpu.d[0]
        self.assertEqual((a1, b.r32(mh + 28)), (mem, 256 - 104))
        m.cpu.a[0], m.cpu.a[1], m.cpu.d[0] = mh, a1, 100
        ex.f_Deallocate()
        self.assertEqual((b.r32(mh + 16), b.r32(mem + 4), b.r32(mh + 28)), (mem, 256, 256))

    def test_library_from_program_folder(self):
        m = _machine()
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "libs"))
        with open(os.path.join(d, "libs", "foo.library"), "wb") as f:
            f.write(b"x")
        m.dos.shell.vols["progdir"] = d
        self.assertEqual(m.library_path("foo"), os.path.join(d, "libs", "foo.library"))


class GraphicsOps(unittest.TestCase):
    def _rp(self, m, w=64, h=16, depth=2):
        it = m.owners["intuition"]
        scr = it._screen(w, h, depth, "T")
        return m.bus.r32(scr + 88), scr + 84

    def test_chunky_round_trip_and_blit(self):
        m = _machine()
        b, g, c = m.bus, m.owners["graphics"], m.cpu
        bm, rp = self._rp(m)
        pens = bytes([0, 1, 2, 3] * 4)
        arr = m.exec.alloc(16)
        b.ram[arr:arr + 16] = pens
        c.a[0], c.a[2], c.d[0], c.d[1], c.d[2] = rp, arr, 3, 2, 16
        g.f_WritePixelLine8()
        c.a[0], c.d[0], c.d[1], c.d[2] = bm, 3, 2, bm                         # BltBitMap: copy the row to (20, 5)
        c.a[1], c.d[2], c.d[3], c.d[4], c.d[5], c.d[6], c.d[7] = bm, 20, 5, 16, 1, 0xC0, 0xFF
        c.a[0] = bm
        g.f_BltBitMap()
        out = m.exec.alloc(16)
        c.a[0], c.a[2], c.d[0], c.d[1], c.d[2] = rp, out, 20, 5, 16
        g.f_ReadPixelLine8()
        self.assertEqual(bytes(b.ram[out:out + 16]), pens)

    def test_template_draws_apen(self):
        m = _machine()
        b, g, c = m.bus, m.owners["graphics"], m.cpu
        bm, rp = self._rp(m)
        b.w8(rp + 25, 3)                                 # APen 3, JAM1
        tpl = m.exec.alloc(4)
        b.w16(tpl, 0xA000)                               # pixels 0 and 2 set
        c.a[0], c.d[0], c.d[1], c.a[1], c.d[2], c.d[3], c.d[4], c.d[5] = tpl, 0, 2, rp, 10, 4, 4, 1
        g.f_BltTemplate()
        self.assertEqual([g._get(bm, x, 4) for x in range(10, 14)], [3, 0, 3, 0])

    def test_regions(self):
        m = _machine()
        b, g, c = m.bus, m.owners["graphics"], m.cpu
        g.f_NewRegion()
        reg = c.d[0]
        r = m.exec.alloc(8)
        for k, v in enumerate((0, 0, 9, 9)):
            b.w16(r + 2 * k, v)
        c.a[0], c.a[1] = reg, r
        g.f_OrRectRegion()
        for k, v in enumerate((5, 5, 20, 20)):
            b.w16(r + 2 * k, v)
        c.a[0], c.a[1] = reg, r
        g.f_ClearRectRegion()
        area = sum((x1 - x0 + 1) * (y1 - y0 + 1) for x0, y0, x1, y1 in g.regions[reg])
        self.assertEqual(area, 100 - 25)
        self.assertEqual([b.r16(reg + 2 * k) for k in range(4)], [0, 0, 9, 9])


class ExecCalls(unittest.TestCase):
    def test_initstruct_and_makelibrary(self):
        m = _machine()
        ex, b, c = m.exec, m.bus, m.cpu
        table = ex.alloc(16)
        b.ram[table:table + 8] = bytes([0xA0, 8, 9, 0, 0xA8, 0x0A, 0, 0])  # byte 9 at 8; long at 10
        b.w32(table + 6, 0x12345678)
        b.ram[table + 6:table + 10] = (0x12345678).to_bytes(4, "big")
        b.ram[table + 4:table + 6] = bytes([0x80 | 0x00, 10])                # long at offset 10
        b.w8(table + 10, 0)
        mem = ex.alloc(32)
        ex.init_struct(table, mem, 32)
        self.assertEqual(b.r8(mem + 8), 9)
        self.assertEqual(b.r32(mem + 10), 0x12345678)
        vec = ex.alloc(12)
        for i, v in enumerate((0x1000, 0x2000, 0xFFFFFFFF)):
            b.w32(vec + 4 * i, v)
        base = ex.make_library(vec, 0, 0, 40, 0)
        self.assertEqual((b.r16(base - 6), b.r32(base - 4), b.r32(base - 10)), (0x4EF9, 0x1000, 0x2000))
        self.assertEqual(b.r16(base + 16), 12)

    def test_semaphores_and_residents(self):
        m = _machine()
        ex, b, c = m.exec, m.bus, m.cpu
        sem, nm = ex.alloc(46), ex.alloc(16)
        ex.put_cstr(nm, "my.sem")
        b.w32(sem + 10, nm)
        c.a[1] = sem
        ex.f_AddSemaphore()
        name = ex.alloc(16)
        ex.put_cstr(name, "my.sem")
        c.a[1] = name
        ex.f_FindSemaphore()
        self.assertEqual(c.d[0], sem)
        c.a[0] = sem
        ex.f_ObtainSemaphore()
        self.assertEqual(b.r16(sem + 14), 1)
        ex.f_ReleaseSemaphore()
        self.assertEqual((b.r16(sem + 14), b.r16(sem + 44)), (0, 0xFFFF))
        ex.put_cstr(name, "graphics.library")
        c.a[1] = name
        ex.f_FindResident()
        self.assertEqual(b.r16(c.d[0]), 0x4AFC)
        self.assertEqual(b.r32(m.base + 300) != 0, True)


class DosBits(unittest.TestCase):
    def test_tokenised_pattern(self):
        m = _machine()
        c, ex = m.cpu, m.exec
        pat, txt = ex.alloc(16), ex.alloc(32)
        m.bus.ram[pat:pat + 8] = b"\x80HELLO\x80\0"
        ex.put_cstr(txt, "\nHELLO WORLD\n")
        c.d[1], c.d[2] = pat, txt
        m.dos.f_MatchPatternNoCase()
        self.assertEqual(c.d[0], 0xFFFFFFFF)

    def test_format_bare_precision(self):
        m = _machine()
        ex = m.exec
        fmt, args, s = ex.alloc(16), ex.alloc(8), ex.alloc(8)
        ex.put_cstr(fmt, "[%6.s|%4.lu]")
        ex.put_cstr(s, "ab")
        m.bus.w32(args, s)
        m.bus.w32(args + 4, 7)
        out, _ = ex.format(fmt, args)
        self.assertEqual(bytes(out).rstrip(b"\0"), b"[    ab|   7]")

    def test_current_dir(self):
        m = _machine()
        d = tempfile.mkdtemp()
        m.dos.shell.vols["here"] = d
        m.dos.set_current("here:")
        self.assertEqual(m.dos.host("x.txt"), os.path.join(d, "x.txt"))
        self.assertEqual(m.bus.r32(m.process + 152), m.dos.cur)


class TimerRequests(unittest.TestCase):
    def test_sendio_delay_is_asynchronous(self):
        m = _machine()
        ex, b, c = m.exec, m.bus, m.cpu
        port = ex.alloc(34)
        ex.new_list(port + 20)
        b.w8(port + 15, 5)                               # signal bit 5
        b.w32(port + 16, m.process)
        io = ex.alloc(40)
        b.w32(io + 14, port)
        name = ex.alloc(16)
        ex.put_cstr(name, "timer.device")
        c.a[0], c.a[1], c.d[0], c.d[1] = name, io, 1, 0
        ex.f_OpenDevice()
        b.w16(io + 28, 9)                                # TR_ADDREQUEST, 0.2 seconds
        b.w32(io + 32, 0)
        b.w32(io + 36, 200000)
        t0 = time.time()
        c.a[1] = io
        ex.f_SendIO()
        self.assertLess(time.time() - t0, 0.05)         # returns at once
        c.a[1] = io
        ex.f_CheckIO()
        self.assertEqual(c.d[0], 0)                      # still running
        c.a[1] = io
        ex.f_WaitIO()
        self.assertGreaterEqual(time.time() - t0, 0.19)
        c.a[1] = io
        ex.f_CheckIO()
        self.assertEqual(c.d[0], io)
        self.assertTrue(b.r32(m.process + 26) & (1 << 5))   # the port's signal was set

    def test_eclock(self):
        m = _machine()
        tv = m.exec.alloc(8)
        m.cpu.a[0] = tv
        m.owners["timer"].f_ReadEClock()
        self.assertEqual(m.cpu.d[0], 709379)
        self.assertEqual(m.bus.r32(m.base + 568), 709379)


class Messages(unittest.TestCase):
    def test_waitport_uses_up_the_signal(self):
        """After one message, WaitPort must block for the next instead of spinning on the old signal."""
        m = _machine()
        it, b, c, ex = m.owners["intuition"], m.bus, m.cpu, m.exec
        win = it._window(0, 0, 100, 50, "T", it._wb_screen(), 0x8, 0)
        port = b.r32(win + 86)
        it.post(win, 0x8, 0x68, 0, 0, 1, 1)
        c.a[0] = port
        ex.f_WaitPort()                                  # message waiting: returns at once
        c.a[0] = port
        ex.f_GetMsg()
        m.events.put(lambda: it.post(win, 0x8, 0xE8, 0, 0, 2, 2))
        m.live = True
        c.a[0] = port
        ex.f_WaitPort()                                  # must run the queued event to get the next message
        self.assertEqual(b.r16(b.r32(port + 20) + 24), 0xE8)
        sig = 1 << b.r8(port + 15)
        self.assertEqual(b.r32(m.process + 26) & sig, 0)


class RomFonts(unittest.TestCase):
    def test_find_topaz_in_rom(self):
        import struct
        from apps.core import rom_fonts
        rom = bytearray(0x80000)
        base = 0xF80000
        name, font, data, loc = 0x100, 0x200, 0x400, 0x1000
        rom[name:name + 11] = b"topaz.font\0"
        struct.pack_into(">I", rom, font + 10, base + name)
        struct.pack_into(">HHH", rom, font + 20, 8, 0, 0)
        struct.pack_into(">HH", rom, font + 24, 8, 6)
        rom[font + 32], rom[font + 33] = 32, 255
        struct.pack_into(">IHI", rom, font + 34, base + data, 225, base + loc)
        for i in range(225):
            struct.pack_into(">HH", rom, loc + i * 4, i * 8, 8)
        rom[data + 33] = 0x81                            # row 0 of "A" (index 33): pixels at both ends
        fonts = rom_fonts.find_fonts(bytes(rom))
        self.assertIn(8, fonts)
        self.assertEqual(fonts[8].rows(ord("A"))[0], 0x81)
        self.assertEqual(fonts[8].baseline, 6)


class Cores(unittest.TestCase):
    """The same program on the C core (Musashi) and the Python core gives the same result."""

    def _hello(self, core):
        got = bytearray()
        m = _machine(out=got.extend, core=core)
        d = tempfile.mkdtemp()
        p = os.path.join(d, "Hello")
        with open(p, "wb") as f:
            f.write(amiga_progs.hello("both cores\n", rc=3))
        return m.run(p), bytes(got), m

    def test_python_core(self):
        rc, out, m = self._hello("python")
        self.assertFalse(m.native)
        self.assertEqual((rc, out), (3, b"both cores\n"))

    @unittest.skipUnless(__import__("apps.core.cpu_native", fromlist=["x"]).available(), "C core not built")
    def test_native_core(self):
        rc, out, m = self._hello("native")
        self.assertTrue(m.native)
        self.assertEqual((rc, out), (3, b"both cores\n"))

    @unittest.skipUnless(__import__("apps.core.cpu_native", fromlist=["x"]).available(), "C core not built")
    def test_native_stack_swap(self):
        m = _machine(core="native")
        c = m.cpu
        m.boot(0x2000)
        user = c.a[7]
        c.set_sr(0x2000)
        self.assertEqual(c.a[7], m.ssp)                  # supervisor mode uses its own stack
        c.set_sr(0)
        self.assertEqual(c.a[7], user)
        c.d = [1, 2, 3, 4, 5, 6, 7, 8]                   # exec.call restores registers like this
        self.assertEqual(list(c.d), [1, 2, 3, 4, 5, 6, 7, 8])


@unittest.skipUnless(os.environ.get("MOROSA_SLOW_TESTS"), "set MOROSA_SLOW_TESTS=1 to run SysInfo")
class SysInfoRuns(unittest.TestCase):
    def test_sysinfo_opens_its_screen(self):
        from PyQt6.QtWidgets import QApplication
        from apps.gui.display import Display
        from apps.methods import amiga_disk
        app = QApplication.instance() or QApplication([])
        out = tempfile.mkdtemp()
        amiga_disk.extract(os.path.join(ROOT, "SysInfo.adf"), out)
        prog = os.path.join(out, "SysInfo", "SysInfo")
        m = _machine()
        d = Display()
        d.attach(m)
        res = {}

        def work():
            try:
                res["rc"] = m.run(prog)
            except Exception as e:
                res["err"] = repr(e)

        t = threading.Thread(target=work, daemon=True)
        t.start()
        for _ in range(40):
            time.sleep(1)
            app.processEvents()
        m.abort = True
        self.assertNotIn("err", res, res)
        self.assertEqual(len(d.screen_views), 1)


class DiskSwap(unittest.TestCase):
    """The disk control socket: insert, swap, eject on a stand-in machine with four drives."""

    def test_commands(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtCore import QCoreApplication
        from apps.methods import disk_control as dc
        from apps.hardware.floppy import Floppy
        app = QCoreApplication.instance() or QCoreApplication([])
        tmp = tempfile.mkdtemp()
        os.environ["XDG_RUNTIME_DIR"] = tmp
        disks = []
        for n in (1, 2):
            p = os.path.join(tmp, f"Game_Disk{n}.adf")
            with open(p, "wb") as f:
                f.write(bytes([n]) * 901120)
            disks.append(p)

        class M:
            drives = [Floppy() for _ in range(4)]

            def insert_disk(self, data, unit=0, protected=True, path=""):
                self.drives[unit].insert(data, protected)
                self.drives[unit].path = path
        m = M()
        m.insert_disk(dc.read_disk(disks[0]), 0, True, disks[0])
        notes = []
        server = dc.DiskServer(m, disks, [False] * 4, "Game", notes.append)
        replies = []

        def ask(cmd):
            t = threading.Thread(target=lambda: replies.append(dc.send(cmd, server.path)))
            t.start()
            end = time.monotonic() + 3
            while t.is_alive() and time.monotonic() < end:
                app.processEvents()
                time.sleep(0.01)
            end = time.monotonic() + 0.7                       # let a delayed insert happen
            while time.monotonic() < end:
                app.processEvents()
                time.sleep(0.01)
            return replies[-1]
        try:
            self.assertEqual(dc.machines(), [server.path])
            self.assertEqual(ask({"cmd": "swap"})["note"], "DF0: Game_Disk2.adf")
            self.assertEqual(m.drives[0].image[0], 2)
            self.assertEqual(ask({"cmd": "swap"})["note"], "DF0: Game_Disk1.adf")
            self.assertEqual(ask({"cmd": "eject"})["note"], "DF0: ejected")
            self.assertIsNone(m.drives[0].image)
            ask({"cmd": "insert", "path": disks[1], "unit": 1})
            self.assertEqual(m.drives[1].image[0], 2)
            st = ask({"cmd": "status"})
            self.assertEqual(st["drives"][:2], ["", disks[1]])
            self.assertFalse(ask({"cmd": "eject", "unit": 7})["ok"])
            self.assertEqual(len(notes), 4)
        finally:
            server.close()
        self.assertEqual(dc.machines(), [])


class VaultFill(unittest.TestCase):
    def test_fill(self):
        import zipfile
        from apps.methods import vault_fill
        here, vault = tempfile.mkdtemp(), tempfile.mkdtemp()
        disk = lambda n: bytes([n]) * 901120
        with open(os.path.join(here, "Game (1991)(Pub)[cr X](Disk 1 of 3).adf"), "wb") as f:
            f.write(disk(1))
        open(os.path.join(here, "Game (1991)(Pub)(Disk 2 of 3)[cr X].adf"), "wb").close()      # empty
        for n, tag in ((2, "[cr X]"), (2, "[cr Y]"), (3, "[cr X]")):
            with zipfile.ZipFile(os.path.join(vault, f"Game - The Sub (1991)(Pub)(Disk {n} of 3){tag}.zip"), "w") as z:
                z.writestr("disk.adf", disk(n if tag == "[cr X]" else 9))
        dry = vault_fill.fill(here, [vault], apply=False)
        self.assertTrue(all("would copy" in l for l in dry), dry)
        out = vault_fill.fill(here, [vault])
        self.assertEqual(len(out), 2, out)
        with open(os.path.join(here, "Game (1991)(Pub)(Disk 2 of 3)[cr X].adf"), "rb") as f:
            self.assertEqual(f.read(1), b"\x02")               # the [cr X] disk 2, not [cr Y]
        from apps.methods.disk_boot import disk_set               # disk 3 joins the set under a matching name
        got = disk_set(os.path.join(here, "Game (1991)(Pub)[cr X](Disk 1 of 3).adf"))
        self.assertEqual(len(got), 3, got)
        self.assertEqual(vault_fill.fill(here, [vault]), ["Every disk set in this folder is complete."])


class DiscRules(unittest.TestCase):
    def test_folder_and_title(self):
        from apps.methods import disc_rules as r
        top = tempfile.mkdtemp()
        sub = os.path.join(top, "CDTV", "More")
        os.makedirs(sub)
        game = os.path.join(sub, "Top Gear 2 (1994)(Gremlin)[!].7z")
        self.assertEqual(r.title_of(game), "top gear 2")
        r.save(os.path.join(top, "CDTV"), {"machine": "CDTV", "fast": "on"})
        r.save(sub, {"fast": "off"}, "top gear 2")
        got = r.lookup(game)
        self.assertEqual((got["machine"], got["fast"]), ("CDTV", "off"))          # title beats folder
        other = r.lookup(os.path.join(sub, "Other.iso"))
        self.assertEqual((other["machine"], other["fast"]), ("CDTV", "on"))
        r.save(sub, {}, "top gear 2")                                              # back to automatic
        self.assertFalse(os.path.exists(os.path.join(sub, r.META)))


if __name__ == "__main__":
    unittest.main()
