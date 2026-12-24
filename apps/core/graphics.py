#this belongs in apps/core/graphics.py - Version: 7
# X-Seti - November 17 2026 - Morosa - Morosa graphics.library.

"""
Morosa graphics.library - planar bitmaps, rastport drawing and colour tables in emulated memory.
"""

##Methods list -
# Graphics
# Graphics._bm
# Graphics.fill_base
# Graphics._get
# Graphics._font
# Graphics._font_data
# Graphics._line
# Graphics._set_font
# Graphics._put
# Graphics._rp
# Graphics.f_AllocBitMap
# Graphics.f_AllocRaster
# Graphics.f_BltClear
# Graphics.f_Draw
# Graphics.f_EraseRect
# Graphics.f_FreeBitMap
# Graphics.f_FreeRaster
# Graphics.f_GetAPen
# Graphics.f_GetBitMapAttr
# Graphics.f_GetRGB4
# Graphics.f_InitBitMap
# Graphics.f_DisownBlitter
# Graphics.f_FindDisplayInfo
# Graphics.f_GetDisplayInfoData
# Graphics.f_GetVPModeID
# Graphics.f_InitRastPort
# Graphics.f_LoadRGB32
# Graphics.f_LoadRGB4
# Graphics.f_ModeNotAvailable
# Graphics.f_Move
# Graphics.f_ReadPixel
# Graphics.f_RectFill
# Graphics.f_NextDisplayInfo
# Graphics.f_OwnBlitter
# Graphics.f_SetAPen
# Graphics.f_SetABPenDrMd
# Graphics.f_SetBPen
# Graphics.f_SetDrMd
# Graphics.f_SetRGB32
# Graphics.f_SetRGB4
# Graphics.f_SetRast
# Graphics.f_SetWriteMask
# Graphics.f_VBeamPos
# Graphics.f_WaitBOVP
# Graphics.f_WaitBlit
# Graphics.f_WaitTOF
# Graphics.f_Text
# Graphics.f_TextLength
# Graphics._char
# Graphics._font_text
# Graphics._text_width
# Graphics.f_WritePixel
# Graphics.f_OpenFont
# Graphics.f_CloseFont
# Graphics.f_SetFont
# Graphics.palette_rgb
# Graphics.image_bytes
# Graphics.snapshot
# Graphics.stamp

JAM1, JAM2, COMPLEMENT, INVERSVID = 0, 1, 2, 4
BMF_CLEAR = 2
RP_SIZE = 100


import zlib

from apps.core.graphics_ops import GraphicsOps

try:
    from apps.core import video_ext as _video                  # built with build_musashi.py
except ImportError:
    _video = None


class Graphics(GraphicsOps):
    """graphics.library functions; f_<Name> reads registers from the CPU."""

    def __init__(self, machine):  #vers 1
        self.m = machine
        self.cpu = machine.cpu
        self.bus = machine.bus
        self.ex = machine.exec
        self.palettes = {}
        self.fonts = {}
        self.glyphs = {}

    def fill_base(self, base: int) -> None:  #vers 1
        """GfxBase fields programs read: an AGA PAL display with its usual sizes."""
        b = self.bus
        b.w32(base + 42, 0xBFE001)                      # cia
        b.w32(base + 46, 0xDFF000)                      # blitter (custom chips)
        b.w16(base + 206, 0x0004)                       # DisplayFlags: PAL
        b.w16(base + 212, 311)                          # MaxDisplayRow
        b.w16(base + 214, 452)                          # MaxDisplayColumn
        b.w16(base + 216, 256)                          # NormalDisplayRows
        b.w16(base + 218, 640)                          # NormalDisplayColumns
        b.w16(base + 220, 44)                           # NormalDPMX
        b.w16(base + 222, 44)                           # NormalDPMY
        b.w16(base + 232, 64)                           # MicrosPerLine
        b.w8(base + 236, 0x0F)                          # ChipRevBits0: AGA (Alice, Lisa)
        self.base = base

    # ---- helpers ----
    def _bm(self, bm: int):  #vers 1
        """(bytes per row, rows, depth, plane addresses)."""
        b = self.bus
        depth = b.r8(bm + 5)
        return b.r16(bm), b.r16(bm + 2), depth, [b.r32(bm + 8 + 4 * i) for i in range(min(depth, 8))]

    def _rp(self, rp: int):  #vers 1
        b = self.bus
        return b.r32(rp + 4), b.r8(rp + 25), b.r8(rp + 26), b.r8(rp + 28), b.r8(rp + 24)

    def _put(self, bm: int, x: int, y: int, pen: int, mask: int = 0xFF, mode: int = JAM1) -> None:  #vers 1
        bpr, rows, depth, planes = self._bm(bm)
        if x < 0 or y < 0 or x >= bpr * 8 or y >= rows:
            return
        off, bit = y * bpr + (x >> 3), 0x80 >> (x & 7)
        b = self.bus
        for i, pl in enumerate(planes):
            if not pl or not mask >> i & 1:
                continue
            v = b.r8(pl + off)
            if mode == COMPLEMENT:
                v ^= bit
            elif pen >> i & 1:
                v |= bit
            else:
                v &= ~bit
            b.w8(pl + off, v)

    def _get(self, bm: int, x: int, y: int) -> int:  #vers 1
        bpr, rows, depth, planes = self._bm(bm)
        if x < 0 or y < 0 or x >= bpr * 8 or y >= rows:
            return 0xFFFFFFFF
        off, bit = y * bpr + (x >> 3), 0x80 >> (x & 7)
        return sum(1 << i for i, pl in enumerate(planes) if pl and self.bus.r8(pl + off) & bit)

    def _line(self, rp: int, x0: int, y0: int, x1: int, y1: int) -> None:  #vers 1
        bm, fg, bg, mode, mask = self._rp(rp)
        if not bm:
            return
        pat = self.bus.r16(rp + 34)
        n = 0
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            if pat >> (15 - (n & 15)) & 1:
                self._put(bm, x0, y0, bg if mode & INVERSVID else fg, mask, mode & 3)
            elif mode & 3 == JAM2:
                self._put(bm, x0, y0, fg if mode & INVERSVID else bg, mask)
            n += 1
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    # ---- rastport and pens ----
    def f_InitRastPort(self):  #vers 1
        rp = self.cpu.a[1]
        for i in range(0, RP_SIZE, 4):
            self.bus.w32(rp + i, 0)
        b = self.bus
        b.w8(rp + 24, 0xFF)
        b.w8(rp + 25, 1)
        b.w8(rp + 28, JAM2)
        b.w16(rp + 34, 0xFFFF)
        b.w8(rp + 31, 0)
        self._set_font(rp, self._font(8))

    def f_SetAPen(self):  #vers 1
        self.bus.w8(self.cpu.a[1] + 25, self.cpu.d[0])

    def f_SetBPen(self):  #vers 1
        self.bus.w8(self.cpu.a[1] + 26, self.cpu.d[0])

    def f_SetDrMd(self):  #vers 1
        self.bus.w8(self.cpu.a[1] + 28, self.cpu.d[0])

    def f_SetABPenDrMd(self):  #vers 1
        cpu = self.cpu
        rp = cpu.a[1]
        self.bus.w8(rp + 25, cpu.d[0])
        self.bus.w8(rp + 26, cpu.d[1])
        self.bus.w8(rp + 28, cpu.d[2])

    def f_GetAPen(self):  #vers 1
        self.cpu.d[0] = self.bus.r8(self.cpu.a[0] + 25)

    def f_SetWriteMask(self):  #vers 1
        self.bus.w8(self.cpu.a[0] + 24, self.cpu.d[0])
        self.cpu.d[0] = 0xFFFFFFFF

    def f_Move(self):  #vers 1
        cpu = self.cpu
        s = lambda v: v - 65536 if v & 0x8000 else v & 0xFFFF
        self.bus.w16(cpu.a[1] + 36, s(cpu.d[0]) & 0xFFFF)
        self.bus.w16(cpu.a[1] + 38, s(cpu.d[1]) & 0xFFFF)

    def f_Draw(self):  #vers 1
        cpu, b = self.cpu, self.bus
        s = lambda v: v - 65536 if v & 0x8000 else v & 0xFFFF
        rp = cpu.a[1]
        x0, y0 = s(b.r16(rp + 36)), s(b.r16(rp + 38))
        x1, y1 = s(cpu.d[0]), s(cpu.d[1])
        self._line(rp, x0, y0, x1, y1)
        b.w16(rp + 36, x1 & 0xFFFF)
        b.w16(rp + 38, y1 & 0xFFFF)

    def f_WritePixel(self):  #vers 1
        cpu = self.cpu
        bm, fg, bg, mode, mask = self._rp(cpu.a[1])
        s = lambda v: v - (1 << 32) if v >> 31 else v
        x, y = s(cpu.d[0]), s(cpu.d[1])
        cpu.d[0] = 0xFFFFFFFF if x < 0 or y < 0 else 0
        if bm:
            self._put(bm, x, y, fg, mask, mode & 3)

    def f_ReadPixel(self):  #vers 1
        cpu = self.cpu
        bm = self.bus.r32(cpu.a[1] + 4)
        s = lambda v: v - (1 << 32) if v >> 31 else v
        cpu.d[0] = self._get(bm, s(cpu.d[0]), s(cpu.d[1])) if bm else 0xFFFFFFFF

    def _fill(self, rp: int, x0: int, y0: int, x1: int, y1: int, pen: int, mode: int) -> None:  #vers 2
        """Fill a rectangle in one pen (JAM1 / JAM2 set it, COMPLEMENT inverts), as one template draw."""
        bm, fg, bg, _, mask = self._rp(rp)
        if not bm or x1 < x0 or y1 < y0:
            return
        w, h = x1 - x0 + 1, y1 - y0 + 1
        self._draw_template(bm, mask, [(1 << w) - 1] * h, x0, y0, w, h, pen, pen, COMPLEMENT if mode == COMPLEMENT else JAM1)

    def f_RectFill(self):  #vers 1
        cpu = self.cpu
        s = lambda v: v - 65536 if v & 0x8000 else v & 0xFFFF
        rp = cpu.a[1]
        _, fg, bg, mode, _ = self._rp(rp)
        self._fill(rp, s(cpu.d[0]), s(cpu.d[1]), s(cpu.d[2]), s(cpu.d[3]), bg if mode & INVERSVID else fg, mode & 3)

    def f_EraseRect(self):  #vers 1
        cpu = self.cpu
        s = lambda v: v - 65536 if v & 0x8000 else v & 0xFFFF
        rp = cpu.a[1]
        self._fill(rp, s(cpu.d[0]), s(cpu.d[1]), s(cpu.d[2]), s(cpu.d[3]), self.bus.r8(rp + 26), JAM1)

    def f_SetRast(self):  #vers 1
        cpu = self.cpu
        rp = cpu.a[1]
        bm = self.bus.r32(rp + 4)
        if not bm:
            return
        bpr, rows, depth, planes = self._bm(bm)
        for i, pl in enumerate(planes):
            if pl:
                fill = 0xFF if cpu.d[0] >> i & 1 else 0
                for o in range(bpr * rows):
                    self.bus.w8(pl + o, fill)

    # ---- text ----
    def _font(self, size: int) -> int:  #vers 2
        """TextFont structure for a pixel height; created once."""
        if size not in self.fonts:
            from apps.core.font import GlyphSet
            gs = GlyphSet(size)
            self.glyphs[size] = gs
            f = self.ex.alloc(64)
            nm = self.ex.alloc(16)
            self.ex.put_cstr(nm, "topaz.font")
            b = self.bus
            b.w32(f + 10, nm)
            b.w16(f + 20, size)
            b.w16(f + 24, gs.width)
            b.w16(f + 26, gs.baseline)
            b.w8(f + 22, 0)
            b.w8(f + 23, 1)
            b.w8(f + 32, 32)
            b.w8(f + 33, 255)
            self._font_data(f, gs)
            self.fonts[size] = f
        return self.fonts[size]

    def _font_data(self, f: int, gs) -> None:  #vers 1
        """Real Amiga glyph data for a built-in font (tf_CharData, tf_Modulo, tf_CharLoc), so programs
        that read the font and draw text themselves get proper letters."""
        b, w, h = self.bus, gs.width, gs.height
        chars = list(range(32, 256)) + [ord("?")]               # last entry: the "no such character" glyph
        modulo = ((len(chars) * w + 15) >> 4) << 1
        data = self.ex.alloc(modulo * h)
        loc = self.ex.alloc(len(chars) * 4)
        planes = [bytearray(modulo) for _ in range(h)]
        for i, c in enumerate(chars):
            b.w16(loc + i * 4, i * w)
            b.w16(loc + i * 4 + 2, w)
            for ry, bits in enumerate(gs.rows(c)[:h]):
                for k in range(w):
                    if bits >> (w - 1 - k) & 1:
                        bit = i * w + k
                        planes[ry][bit >> 3] |= 0x80 >> (bit & 7)
        for ry, row in enumerate(planes):
            b.ram[data + ry * modulo:data + (ry + 1) * modulo] = row
        b.w32(f + 34, data)
        b.w16(f + 38, modulo)
        b.w32(f + 40, loc)

    def _set_font(self, rp: int, f: int) -> None:  #vers 1
        b = self.bus
        b.w32(rp + 52, f)
        b.w16(rp + 58, b.r16(f + 20))
        b.w16(rp + 60, b.r16(f + 24))
        b.w16(rp + 62, b.r16(f + 26))

    def f_OpenFont(self):  #vers 1
        ta = self.cpu.a[0]
        self.cpu.d[0] = self._font(self.bus.r16(ta + 4) or 8)

    def f_CloseFont(self):  #vers 1
        pass

    def f_SetFont(self):  #vers 1
        self._set_font(self.cpu.a[1], self.cpu.a[0])

    def _char(self, f: int, c: int):  #vers 1
        """(bit offset, bit width, kern, space) of a character in a font that carries its own glyph data."""
        b = self.bus
        lo, hi = b.r8(f + 32), b.r8(f + 33)
        idx = c - lo if lo <= c <= hi else hi - lo + 1        # the font's "no such character" glyph
        loc = b.r32(f + 40)
        off, width = (b.r16(loc + idx * 4), b.r16(loc + idx * 4 + 2)) if loc else (0, 0)
        kern_t, space_t = b.r32(f + 48), b.r32(f + 44)
        kern = self._s16(b.r16(kern_t + idx * 2)) if kern_t else 0
        proportional = b.r8(f + 23) & 0x20
        space = self._s16(b.r16(space_t + idx * 2)) if space_t and proportional else b.r16(f + 24)
        return off, width, kern, space

    @staticmethod
    def _s16(v: int) -> int:
        return v - 0x10000 if v & 0x8000 else v

    def _text_width(self, f: int, s: int, n: int) -> int:  #vers 1
        b = self.bus
        if not b.r32(f + 34):
            return b.r16(f + 24) * n
        return sum(k + sp for _o, _w, k, sp in (self._char(f, b.r8(s + i)) for i in range(n)))

    def f_TextLength(self):  #vers 2
        cpu = self.cpu
        f = self.bus.r32(cpu.a[1] + 52) or self._font(8)
        cpu.d[0] = self._text_width(f, cpu.a[0], cpu.d[0] & 0xFFFF)

    def f_Text(self):  #vers 3
        cpu, b = self.cpu, self.bus
        rp, s, n = cpu.a[1], cpu.a[0], cpu.d[0]
        if not b.r32(rp + 52):
            self._set_font(rp, self._font(8))
        f = b.r32(rp + 52)
        bm, fg, bg, mode, mask = self._rp(rp)
        sg = lambda v: v - 65536 if v & 0x8000 else v
        x, y = sg(b.r16(rp + 36)), sg(b.r16(rp + 38))
        base = b.r16(f + 26)
        if b.r32(f + 34):                                       # the program's own font: draw its glyph data
            self._font_text(rp, f, s, n, bm, fg, bg, mode, mask, x, y - base)
            return
        size = b.r16(f + 20)
        gs = self.glyphs.get(size) or (self._font(size) and self.glyphs[size])
        for i in range(n):
            rows = gs.rows(b.r8(s + i))
            for ry, bits in enumerate(rows):
                for cx in range(gs.width):
                    on = bits >> (gs.width - 1 - cx) & 1
                    px, py = x + i * gs.width + cx, y - base + ry
                    if on:
                        self._put(bm, px, py, bg if mode & INVERSVID else fg, mask, mode & 3)
                    elif mode & 3 == JAM2:
                        self._put(bm, px, py, fg if mode & INVERSVID else bg, mask)
        b.w16(rp + 36, (x + n * gs.width) & 0xFFFF)

    def _font_text(self, rp, f, s, n, bm, fg, bg, mode, mask, x, top) -> None:  #vers 2
        """Draw n characters with a TextFont's own glyph data, the whole string as one template."""
        rows, width, advance = self._string_template(f, s, n)
        if mode & INVERSVID:
            fg, bg = bg, fg
        self._draw_template(bm, mask, rows, x, top, width, len(rows), fg, bg, mode & 3)
        self.bus.w16(rp + 36, (x + advance) & 0xFFFF)

    # ---- bitmaps ----
    def f_InitBitMap(self):  #vers 1
        cpu, b = self.cpu, self.bus
        bm = cpu.a[0]
        for i in range(0, 40, 4):
            b.w32(bm + i, 0)
        b.w16(bm, ((cpu.d[1] + 15) >> 4) << 1)
        b.w16(bm + 2, cpu.d[2] & 0xFFFF)
        b.w8(bm + 5, cpu.d[0])

    def f_AllocRaster(self):  #vers 1
        cpu = self.cpu
        size = (((cpu.d[0] + 15) >> 4) << 1) * cpu.d[1]
        cpu.d[0] = self.ex.alloc(size + 8)

    def f_FreeRaster(self):  #vers 1
        cpu = self.cpu
        self.ex.free(cpu.a[0], (((cpu.d[0] + 15) >> 4) << 1) * cpu.d[1] + 8)

    def f_AllocBitMap(self):  #vers 1
        cpu, b = self.cpu, self.bus
        w, h, depth, flags = cpu.d[0], cpu.d[1], cpu.d[2], cpu.d[3]
        bm = self.ex.alloc(40)
        bpr = ((w + 15) >> 4) << 1
        b.w16(bm, bpr)
        b.w16(bm + 2, h)
        b.w8(bm + 5, depth)
        for i in range(min(depth, 8)):
            b.w32(bm + 8 + 4 * i, self.ex.alloc(bpr * h + 8))
        cpu.d[0] = bm

    def f_FreeBitMap(self):  #vers 1
        bm = self.cpu.a[0]
        bpr, rows, depth, planes = self._bm(bm)
        for pl in planes:
            self.ex.free(pl, bpr * rows + 8)
        self.ex.free(bm, 40)

    def f_GetBitMapAttr(self):  #vers 1
        cpu = self.cpu
        bpr, rows, depth, _ = self._bm(cpu.a[0])
        cpu.d[0] = {0: bpr * 8, 1: rows, 2: depth, 3: 0}.get(cpu.d[1], 0)

    def f_BltClear(self):  #vers 1
        cpu = self.cpu
        n = (cpu.d[0] & 0xFFFF) * 2 if not cpu.d[1] & 2 else ((cpu.d[0] >> 16) * (cpu.d[0] & 0xFFFF) * 2)
        if not cpu.d[1] & 2:
            n = cpu.d[0]
        for i in range(n):
            self.bus.w8(cpu.a[1] + i, 0)

    def f_WaitTOF(self):  #vers 1
        pass

    def f_WaitBlit(self):  #vers 1
        """Blits finish at once here, so there is nothing to wait for."""

    def f_OwnBlitter(self):  #vers 1
        """The blitter is never busy here."""

    def f_DisownBlitter(self):  #vers 1
        pass

    def f_WaitBOVP(self):  #vers 1
        pass

    def f_GetVPModeID(self):  #vers 1
        """Display mode of a ViewPort: PAL, hires when wider than 320, laced when taller than 256."""
        b = self.bus
        vp = self.cpu.a[0]
        w, h = b.r16(vp + 24), b.r16(vp + 26)
        self.cpu.d[0] = 0x21000 | (0x8000 if w > 320 else 0) | (0x4 if h > 256 else 0)

    # ---- display database ----
    def f_FindDisplayInfo(self):  #vers 1
        """Handle for a display mode; the mode ID itself (plus one, so it is never 0) is the handle."""
        self.cpu.d[0] = (self.cpu.d[0] + 1) & 0xFFFFFFFF

    def f_NextDisplayInfo(self):  #vers 1
        """Walk the PAL low-res, hires and super-hires modes, laced and not."""
        modes = [0x21000, 0x21004, 0x29000, 0x29004, 0x29020, 0x29024]
        cur = self.cpu.d[0]
        nxt = modes[0] if cur == 0xFFFFFFFF else next((m for m in modes if m > cur), 0xFFFFFFFF)
        self.cpu.d[0] = nxt

    def f_ModeNotAvailable(self):  #vers 1
        self.cpu.d[0] = 0

    def f_GetDisplayInfoData(self):  #vers 1
        """Fill DisplayInfo, DimensionInfo, MonitorInfo or NameInfo for a mode; D0 = bytes written."""
        cpu, b = self.cpu, self.bus
        handle, buf, size, tag, mode = cpu.a[0], cpu.a[1], cpu.d[0], cpu.d[1], cpu.d[2]
        if mode == 0xFFFFFFFF:
            mode = (handle - 1) & 0xFFFFFFFF
        hires, superhi, lace = mode & 0x8000, mode & 0x20, mode & 0x4
        w = 1280 if superhi else 640 if hires else 320
        h = 512 if lace else 256
        out = bytearray(max(size, 0) if size < 0x10000 else 0x100)
        def put16(o, v):
            if o + 2 <= len(out):
                out[o:o + 2] = (v & 0xFFFF).to_bytes(2, "big")
        def put32(o, v):
            if o + 4 <= len(out):
                out[o:o + 4] = (v & 0xFFFFFFFF).to_bytes(4, "big")
        put32(0, tag)
        put32(4, mode)
        put32(8, 0)
        kind = tag & 0xFFFFF000
        if kind == 0x80000000:                          # DTAG_DISP
            length = 56
            put16(16, 0)
            put32(18, 0x1 | 0x40 | 0x100 | (0x200 if lace else 0))     # IS_LACE etc: draggable, genlock-ish defaults
            put16(22, 44 if hires else 88)
            put16(24, 22 if lace else 44)
            put16(26, 35 if superhi else 70 if hires else 140)
            put16(28, 8)
            put16(30, 4096 * 4096 & 0xFFFF or 256)
            put16(32, 140)
            put16(34, 22)
            if len(out) > 42:
                out[40] = out[41] = out[42] = 8
        elif kind == 0x80001000:                        # DTAG_DIMS
            length = 88
            put16(16, 8)
            put16(18, 16)
            put16(20, 1)
            put16(22, 16368)
            put16(24, 16384)
            for o in (26, 34, 42, 50, 58):
                put16(o, 0); put16(o + 2, 0); put16(o + 4, w - 1); put16(o + 6, h - 1)
        elif kind == 0x80002000:                        # DTAG_MNTR
            length = 96
            put16(20, 129); put16(22, 44)
            put16(24, 44); put16(26, 44)
            put16(36, 312); put16(38, 227); put16(40, 25)
            put16(42, 2)
        elif kind == 0x80003000:                        # DTAG_NAME
            length = 56
            name = ("PAL:" + ("Super-High Res" if superhi else "High Res" if hires else "Low Res")
                    + (" Laced" if lace else "")).encode()
            out[16:16 + len(name) + 1] = name + b"\0"
            out = out[:max(size, 0)] if size < len(out) else out
        else:
            cpu.d[0] = 0
            return
        length = min(length, size, len(out))
        put32(12, length)
        for i in range(length):
            b.w8(buf + i, out[i] if i < len(out) else 0)
        cpu.d[0] = length

    def f_VBeamPos(self):  #vers 1
        """Current beam line, from the virtual chipset."""
        self.cpu.d[0] = self.m.chips._beam()[1]

    # ---- colours ----
    def _pal(self, vp: int) -> dict:  #vers 1
        return self.palettes.setdefault(vp, {})

    def f_SetRGB4(self):  #vers 2
        cpu = self.cpu
        self._pal(cpu.a[0])[cpu.d[0] & 0xFF] = (cpu.d[1] & 15) * 17, (cpu.d[2] & 15) * 17, (cpu.d[3] & 15) * 17

    def f_LoadRGB4(self):  #vers 2
        cpu = self.cpu
        for i in range(min(cpu.d[0] & 0xFFFF, 256)):    # the count is a word: D0's upper half isn't part of it
            v = self.bus.r16(cpu.a[1] + 2 * i)
            self._pal(cpu.a[0])[i] = (v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17

    def f_GetRGB4(self):  #vers 1
        cpu = self.cpu
        r, g, bl = self.palette_rgb(cpu.a[0]).get(cpu.d[0], (0, 0, 0))
        cpu.d[0] = (r // 17) << 8 | (g // 17) << 4 | bl // 17

    def f_SetRGB32(self):  #vers 2
        cpu = self.cpu
        self._pal(cpu.a[0])[cpu.d[0] & 0xFF] = cpu.d[1] >> 24, cpu.d[2] >> 24, cpu.d[3] >> 24

    def f_LoadRGB32(self):  #vers 2
        cpu, b = self.cpu, self.bus
        t = cpu.a[1]
        while True:
            hd = b.r32(t)
            if hd == 0:
                break
            n, first = hd >> 16, hd & 0xFFFF
            for i in range(n):
                if first + i < 256:                       # AGA has 256 colours
                    self._pal(cpu.a[0])[first + i] = tuple(b.r32(t + 4 + 12 * i + 4 * c) >> 24 for c in range(3))
            t += 4 + 12 * n

    def palette_rgb(self, vp: int) -> dict:  #vers 2
        """Palette of a ViewPort, or of a ColorMap (GetRGB4 is given a ColorMap)."""
        return self.cm_palette(vp) if vp in getattr(self, "cm_vp", {}) else self._pal(vp)

    def image_bytes(self, bm: int, vp: int = 0):  #vers 2
        """(width, height, BGRA bytes) of a bitmap with the viewport palette; fast path per byte."""
        bpr, rows, depth, planes = self._bm(bm)
        pal = self._pal(vp)
        n = 1 << depth
        lut = []
        for p in range(256):
            c = pal.get(p) or ((0, 0, 0), (255, 255, 255))[p] if p < 2 else pal.get(p) or ((p * 255 // max(1, n - 1)) & 255,) * 3
            lut.append(bytes((c[2], c[1], c[0], 255)))
        if _video is not None and hasattr(_video, "planar_bgra"):       # C: the whole bitmap in one call
            return bpr * 8, rows, _video.planar_bgra(self.bus.ram, planes, bpr, rows, b"".join(lut))
        bits = [[v >> (7 - k) & 1 for k in range(8)] for v in range(256)]
        ram, out = self.bus.ram, bytearray()
        for y in range(rows):
            for xb in range(bpr):
                cols = [bits[ram[pl + y * bpr + xb]] if pl else bits[0] for pl in planes]
                for k in range(8):
                    pen = 0
                    for i, c in enumerate(cols):
                        pen |= c[k] << i
                    out += lut[pen]
        return bpr * 8, rows, bytes(out)

    def stamp(self, bm: int) -> int:  #vers 2
        """Cheap change marker over all planes: a CRC of the plane memory, read in place (no copies)."""
        bpr, rows, depth, planes = self._bm(bm)
        view = memoryview(self.bus.ram)
        c = 0
        for pl in planes:
            if pl:
                c = zlib.crc32(view[pl:pl + bpr * rows], c)
        return c

    def snapshot(self, bm: int, vp: int = 0):  #vers 1
        """(width, height, rows of RGB tuples) for a bitmap with the viewport palette."""
        bpr, rows, depth, planes = self._bm(bm)
        pal = self._pal(vp)
        default = [(0, 0, 0), (255, 255, 255)]
        out = []
        for y in range(rows):
            row = []
            for x in range(bpr * 8):
                p = self._get(bm, x, y)
                row.append(pal.get(p, default[p] if p < 2 else (p * 255 // max(1, (1 << depth) - 1),) * 3))
            out.append(row)
        return bpr * 8, rows, out
