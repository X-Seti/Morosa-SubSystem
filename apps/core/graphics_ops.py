#this belongs in apps/core/graphics_ops.py - Version: 1
# X-Seti - December 23 2026 - Morosa - graphics.library blits, pixels, areas, colour maps, regions.

"""
Morosa graphics operations - the second half of graphics.library, taken on by Graphics as a mixin:
blitter copies with minterms (BltBitMap, ClipBlit, BltTemplate, BltMaskBitMapRastPort), ScrollRaster,
chunky pixel arrays, area fills and ellipses, flood fill, colour maps and pens, text extents,
RastPort attributes and clip regions. Bitplane rows are handled as Python integers, one row of one
plane at a time, so a blit is a few integer operations per row rather than one call per pixel.
"""

##Methods list -
# GraphicsOps
# GraphicsOps._blit
# GraphicsOps._minterm
# GraphicsOps._plane_ptrs
# GraphicsOps._row
# GraphicsOps._set_row
# GraphicsOps._template
# GraphicsOps._draw_template
# GraphicsOps._string_template
# GraphicsOps._put_rows
# GraphicsOps._write_chunky
# GraphicsOps._areas
# GraphicsOps._nearest
# GraphicsOps._cut
# GraphicsOps._rect
# GraphicsOps._read_chunky
# GraphicsOps._polygon
# GraphicsOps._ellipse_points
# GraphicsOps._region
# GraphicsOps._region_store
# GraphicsOps.attach_colormap
# GraphicsOps.cm_palette
# GraphicsOps.f_AndRectRegion
# GraphicsOps.f_AndRegionRegion
# GraphicsOps.f_AreaDraw
# GraphicsOps.f_AreaEllipse
# GraphicsOps.f_AreaEnd
# GraphicsOps.f_AreaMove
# GraphicsOps.f_AskSoftStyle
# GraphicsOps.f_BltBitMap
# GraphicsOps.f_BltBitMapRastPort
# GraphicsOps.f_BltMaskBitMapRastPort
# GraphicsOps.f_BltPattern
# GraphicsOps.f_BltTemplate
# GraphicsOps.f_ClearEOL
# GraphicsOps.f_ClearRectRegion
# GraphicsOps.f_ClearRegion
# GraphicsOps.f_ClearScreen
# GraphicsOps.f_ClipBlit
# GraphicsOps.f_DisposeRegion
# GraphicsOps.f_DrawEllipse
# GraphicsOps.f_FindColor
# GraphicsOps.f_Flood
# GraphicsOps.f_FreeColorMap
# GraphicsOps.f_GetBPen
# GraphicsOps.f_GetColorMap
# GraphicsOps.f_GetDrMd
# GraphicsOps.f_GetOutlinePen
# GraphicsOps.f_GetRGB32
# GraphicsOps.f_GetRPAttrsA
# GraphicsOps.f_InitArea
# GraphicsOps.f_InitTmpRas
# GraphicsOps.f_NewRegion
# GraphicsOps.f_ObtainBestPenA
# GraphicsOps.f_ObtainPen
# GraphicsOps.f_OrRectRegion
# GraphicsOps.f_OrRegionRegion
# GraphicsOps.f_PolyDraw
# GraphicsOps.f_ReadPixelArray8
# GraphicsOps.f_ReadPixelLine8
# GraphicsOps.f_ReleasePen
# GraphicsOps.f_ScrollRaster
# GraphicsOps.f_ScrollRasterBF
# GraphicsOps.f_SetMaxPen
# GraphicsOps.f_SetOutlinePen
# GraphicsOps.f_SetRGB32CM
# GraphicsOps.f_SetRGB4CM
# GraphicsOps.f_SetRPAttrsA
# GraphicsOps.f_SetSoftStyle
# GraphicsOps.f_TextExtent
# GraphicsOps.f_TextFit
# GraphicsOps.f_WriteChunkyPixels
# GraphicsOps.f_WritePixelArray8
# GraphicsOps.f_WritePixelLine8
# GraphicsOps.f_XorRectRegion
# GraphicsOps.f_XorRegionRegion

JAM1, JAM2, COMPLEMENT, INVERSVID = 0, 1, 2, 4

try:
    from apps.core import video_ext as _video                  # C drawing, built with build_musashi.py
    if not hasattr(_video, "plane_template"):
        _video = None
except ImportError:
    _video = None
AREAOUTLINE = 0x8
COLORMAP_SIZE = 52
# RastPort tags (graphics/rpattr.h)
RPTAG_FONT, RPTAG_APEN, RPTAG_BPEN, RPTAG_DRMD = 0x80000000, 0x80000002, 0x80000003, 0x80000004
RPTAG_OUTLINEPEN, RPTAG_WRITEMASK, RPTAG_MAXPEN, RPTAG_DRAWBOUNDS = 0x80000005, 0x80000006, 0x80000007, 0x80000008


def _s(v: int) -> int:
    """Signed 16-bit from a register."""
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class GraphicsOps:
    """Mixin for Graphics: needs self.bus, self.cpu, self.ex, _bm, _rp, _put, _get, _line, _fill, _pal."""

    # ---- bitplane rows as integers ----
    def _plane_ptrs(self, bm: int) -> list:  #vers 1
        """Plane addresses; 0 and 0xFFFFFFFF mean an all-zero or all-one plane, as BltBitMap allows."""
        b = self.bus
        depth = b.r8(bm + 5)
        return [b.r32(bm + 8 + 4 * i) for i in range(min(depth, 8))]

    def _row(self, plane: int, bpr: int, y: int, x: int, w: int) -> int:  #vers 1
        """w bits from (x, y) of a plane, leftmost pixel in the highest bit."""
        if plane == 0:
            return 0
        if plane == 0xFFFFFFFF:
            return (1 << w) - 1
        start = plane + y * bpr + (x >> 3)
        n = ((x & 7) + w + 7) >> 3
        v = int.from_bytes(self.bus.ram[start:start + n], "big")
        return v >> (n * 8 - (x & 7) - w) & ((1 << w) - 1)

    def _set_row(self, plane: int, bpr: int, y: int, x: int, w: int, bits: int) -> None:  #vers 1
        if plane in (0, 0xFFFFFFFF):
            return
        start = plane + y * bpr + (x >> 3)
        n = ((x & 7) + w + 7) >> 3
        shift = n * 8 - (x & 7) - w
        ram = self.bus.ram
        v = int.from_bytes(ram[start:start + n], "big")
        keep = ~(((1 << w) - 1) << shift)
        v = (v & keep) | ((bits & ((1 << w) - 1)) << shift)
        ram[start:start + n] = v.to_bytes(n, "big")

    @staticmethod
    def _minterm(m: int, a: int, b: int, c: int, full: int) -> int:  #vers 1
        """Blitter minterm on whole rows: D = sum of the terms m selects from A, B, C."""
        d = 0
        na, nb, nc = ~a & full, ~b & full, ~c & full
        for k in range(8):
            if m >> k & 1:
                d |= (a if k & 4 else na) & (b if k & 2 else nb) & (c if k & 1 else nc)
        return d & full

    def _blit(self, sbm, sx, sy, dbm, dx, dy, w, h, minterm, mask, amask=None) -> int:  #vers 1
        """Copy a w x h block plane by plane with a minterm (A = amask rows or all ones, B = source, C = dest).
        The source is read in full first, so overlapping copies inside one bitmap come out right."""
        b = self.bus
        if not sbm or not dbm or w <= 0 or h <= 0:
            return 0
        sbpr, srows = b.r16(sbm), b.r16(sbm + 2)
        dbpr, drows = b.r16(dbm), b.r16(dbm + 2)
        # clip both rectangles to their bitmaps
        for _ in range(2):
            if sx < 0:
                dx, w, sx = dx - sx, w + sx, 0
            if sy < 0:
                dy, h, sy = dy - sy, h + sy, 0
            if dx < 0:
                sx, w, dx = sx - dx, w + dx, 0
            if dy < 0:
                sy, h, dy = sy - dy, h + dy, 0
        w = min(w, sbpr * 8 - sx, dbpr * 8 - dx)
        h = min(h, srows - sy, drows - dy)
        if w <= 0 or h <= 0:
            return 0
        sp, dp = self._plane_ptrs(sbm), self._plane_ptrs(dbm)
        full = (1 << w) - 1
        planes = 0
        for i, dplane in enumerate(dp):
            if not mask >> i & 1:
                continue
            splane = sp[i] if i < len(sp) else 0
            src = [self._row(splane, sbpr, sy + r, sx, w) for r in range(h)]
            for r in range(h):
                a = amask[r] if amask is not None else full
                c = self._row(dplane, dbpr, dy + r, dx, w)
                d = self._minterm(minterm, a, src[r], c, full)
                if amask is not None:
                    d = (d & a) | (c & ~a & full)
                self._set_row(dplane, dbpr, dy + r, dx, w, d)
            planes += 1
        return planes

    # ---- blits ----
    def f_BltBitMap(self):  #vers 1
        c = self.cpu
        c.d[0] = self._blit(c.a[0], _s(c.d[0]), _s(c.d[1]), c.a[1], _s(c.d[2]), _s(c.d[3]),
                            _s(c.d[4]), _s(c.d[5]), c.d[6] & 0xFF, c.d[7] & 0xFF)

    def f_BltBitMapRastPort(self):  #vers 1
        c, b = self.cpu, self.bus
        rp = c.a[1]
        self._blit(c.a[0], _s(c.d[0]), _s(c.d[1]), b.r32(rp + 4), _s(c.d[2]), _s(c.d[3]),
                   _s(c.d[4]), _s(c.d[5]), c.d[6] & 0xFF, b.r8(rp + 24))

    def f_ClipBlit(self):  #vers 1
        c, b = self.cpu, self.bus
        srp, drp = c.a[0], c.a[1]
        self._blit(b.r32(srp + 4), _s(c.d[0]), _s(c.d[1]), b.r32(drp + 4), _s(c.d[2]), _s(c.d[3]),
                   _s(c.d[4]), _s(c.d[5]), c.d[6] & 0xFF, b.r8(drp + 24))

    def f_BltMaskBitMapRastPort(self):  #vers 1
        """Copy through a one-plane mask (A2) laid out like the source bitmap's rows."""
        c, b = self.cpu, self.bus
        sbm, rp, mplane = c.a[0], c.a[1], c.a[2]
        sx, sy, w, h = _s(c.d[0]), _s(c.d[1]), _s(c.d[4]), _s(c.d[5])
        sbpr = b.r16(sbm)
        amask = [self._row(mplane, sbpr, sy + r, max(sx, 0), max(w, 1)) for r in range(max(h, 0))]
        self._blit(sbm, sx, sy, b.r32(rp + 4), _s(c.d[2]), _s(c.d[3]), w, h, c.d[6] & 0xFF, b.r8(rp + 24), amask)

    def f_BltTemplate(self):  #vers 1
        """Draw a one-plane template (A0, bit offset D0, modulo D1) like text: set bits in APen,
        clear bits in BPen with JAM2, COMPLEMENT inverts, INVERSVID swaps."""
        c, b = self.cpu, self.bus
        src, sbit, smod, rp = c.a[0], c.d[0] & 0xFFFF, c.d[1] & 0xFFFF, c.a[1]
        dx, dy, w, h = _s(c.d[2]), _s(c.d[3]), _s(c.d[4]), _s(c.d[5])
        self._template(rp, lambda r: self._row(src, smod, r, sbit, w), dx, dy, w, h)

    def f_BltPattern(self):  #vers 1
        """Fill a rectangle through an optional mask (A0, modulo D4), using the RastPort's pens."""
        c, b = self.cpu, self.bus
        mask, rp = c.a[0], c.a[1]
        x0, y0, x1, y1, mod = _s(c.d[0]), _s(c.d[1]), _s(c.d[2]), _s(c.d[3]), c.d[4] & 0xFFFF
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if w <= 0 or h <= 0:
            return
        rows = (lambda r: self._row(mask, mod, r, 0, w)) if mask else (lambda r: (1 << w) - 1)
        self._template(rp, rows, x0, y0, w, h)

    def _template(self, rp: int, rows, dx: int, dy: int, w: int, h: int) -> None:  #vers 2
        """Template rows (a function of the row number) drawn with the RastPort's pens and mode."""
        bm, fg, bg, mode, mask = self._rp(rp)
        if mode & INVERSVID:
            fg, bg = bg, fg
        self._draw_template(bm, mask, [rows(r) for r in range(max(h, 0))], dx, dy, w, h, fg, bg, mode & 3)

    def _draw_template(self, bm, mask, tpl, dx, dy, w, h, fg, bg, mode) -> None:  #vers 1
        """Draw one-bit rows (ints, leftmost pixel highest) into a bitmap: JAM1 sets bits in fg, JAM2 also
        clears to bg, COMPLEMENT inverts. In C (video_ext.plane_template) when built, else row by row."""
        b = self.bus
        if not bm or w <= 0 or h <= 0:
            return
        bpr, nrows = b.r16(bm), b.r16(bm + 2)
        planes = self._plane_ptrs(bm)
        if _video is not None:
            tbpr = (w + 7) >> 3
            pad = tbpr * 8 - w
            data = b"".join(((t & ((1 << w) - 1)) << pad).to_bytes(tbpr, "big") for t in tpl)
            _video.plane_template(b.ram, planes, bpr, nrows, data, tbpr, dx, dy, w, h, fg, bg, mode, mask)
            return
        for r in range(h):
            y = dy + r
            if not 0 <= y < nrows:
                continue
            tt, x, ww = tpl[r], dx, w
            if x < 0:                                    # left edge: drop the first -x pixels
                ww += x
                if ww <= 0:
                    continue
                tt &= (1 << ww) - 1
                x = 0
            cut = ww - min(ww, bpr * 8 - x)              # right edge: drop pixels past the bitmap
            ww -= cut
            if ww <= 0:
                continue
            tt >>= cut
            full = (1 << ww) - 1
            for i, pl in enumerate(planes):
                if not mask >> i & 1:
                    continue
                cur = self._row(pl, bpr, y, x, ww)
                if mode == COMPLEMENT:
                    new = cur ^ tt
                elif mode == JAM2:
                    new = (tt if fg >> i & 1 else 0) | ((~tt & full) if bg >> i & 1 else 0)
                else:
                    new = (cur & ~tt & full) | (tt if fg >> i & 1 else 0)
                self._set_row(pl, bpr, y, x, ww, new)

    def _string_template(self, f: int, s: int, n: int):  #vers 1
        """(rows, width, advance) of n characters at s in TextFont f, from its glyph data."""
        b = self.bus
        h, data, mod = b.r16(f + 20), b.r32(f + 34), b.r16(f + 38)
        items, x = [], 0
        for i in range(n):
            off, w, kern, space = self._char(f, b.r8(s + i))
            items.append((x + kern, off, w))
            x += kern + space
        width = max([x] + [p + w for p, _o, w in items])
        rows = []
        for r in range(h):
            fr = int.from_bytes(b.ram[data + r * mod:data + (r + 1) * mod], "big")
            total = mod * 8
            v = 0
            for p, off, w in items:
                if w > 0 and p >= 0 and off + w <= total:
                    v |= ((fr >> (total - off - w)) & ((1 << w) - 1)) << (width - p - w)
            rows.append(v)
        return rows, width, x

    def _put_rows(self, bm: int, plane: int, x: int, y: int, w: int, rows: list) -> None:  #vers 1
        """Write whole rows (ints, w bits) into one plane of a bitmap at (x, y), clipped to it."""
        b = self.bus
        bpr, nrows = b.r16(bm), b.r16(bm + 2)
        for r, bits in enumerate(rows):
            yy = y + r
            if not 0 <= yy < nrows:
                continue
            xx, ww, v = x, w, bits
            if xx < 0:
                ww += xx
                if ww <= 0:
                    continue
                v &= (1 << ww) - 1
                xx = 0
            cut = ww - min(ww, bpr * 8 - xx)
            ww -= cut
            if ww > 0:
                self._set_row(plane, bpr, yy, xx, ww, v >> cut)

    def f_ScrollRaster(self):  #vers 1
        """Move the rectangle's contents by (-dx, -dy) and fill what opens up with the BPen."""
        c, b = self.cpu, self.bus
        rp = c.a[1]
        dx, dy = _s(c.d[0]), _s(c.d[1])
        x0, y0, x1, y1 = _s(c.d[2]), _s(c.d[3]), _s(c.d[4]), _s(c.d[5])
        bm = b.r32(rp + 4)
        if not bm or x1 < x0 or y1 < y0:
            return
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if abs(dx) < w and abs(dy) < h:
            self._blit(bm, x0 + max(dx, 0), y0 + max(dy, 0), bm, x0 + max(-dx, 0), y0 + max(-dy, 0),
                       w - abs(dx), h - abs(dy), 0xC0, b.r8(rp + 24))
        bg = b.r8(rp + 26)
        if dx > 0:
            self._fill(rp, x1 - min(dx, w) + 1, y0, x1, y1, bg, JAM2)
        elif dx < 0:
            self._fill(rp, x0, y0, x0 + min(-dx, w) - 1, y1, bg, JAM2)
        if dy > 0:
            self._fill(rp, x0, y1 - min(dy, h) + 1, x1, y1, bg, JAM2)
        elif dy < 0:
            self._fill(rp, x0, y0, x1, y0 + min(-dy, h) - 1, bg, JAM2)

    f_ScrollRasterBF = f_ScrollRaster

    # ---- chunky pixels ----
    def _write_chunky(self, rp: int, x: int, y: int, pens: bytes) -> None:  #vers 1
        """One row of pen numbers into the RastPort's bitmap at (x, y), through its write mask."""
        b = self.bus
        bm, _fg, _bg, _mode, mask = self._rp(rp)
        if not bm or not pens:
            return
        bpr, rows = b.r16(bm), b.r16(bm + 2)
        if not 0 <= y < rows:
            return
        if x < 0:
            pens, x = pens[-x:], 0
        pens = pens[:max(0, bpr * 8 - x)]
        w = len(pens)
        if not w:
            return
        for i, pl in enumerate(self._plane_ptrs(bm)):
            if not mask >> i & 1:
                continue
            bits = 0
            for p in pens:
                bits = bits << 1 | (p >> i & 1)
            self._set_row(pl, bpr, y, x, w, bits)

    def _read_chunky(self, rp: int, x: int, y: int, w: int) -> bytes:  #vers 1
        b = self.bus
        bm = b.r32(rp + 4)
        if not bm or w <= 0:
            return b""
        bpr, rows = b.r16(bm), b.r16(bm + 2)
        out = bytearray(w)
        if not 0 <= y < rows:
            return bytes(out)
        for i, pl in enumerate(self._plane_ptrs(bm)):
            lo, hi = max(x, 0), min(x + w, bpr * 8)
            if hi <= lo:
                continue
            bits = self._row(pl, bpr, y, lo, hi - lo)
            for k in range(hi - lo):
                if bits >> (hi - lo - 1 - k) & 1:
                    out[lo - x + k] |= 1 << i
        return bytes(out)

    def f_WritePixelArray8(self):  #vers 1
        c, b = self.cpu, self.bus
        rp, arr = c.a[0], c.a[2]
        x0, y0, x1, y1 = _s(c.d[0]), _s(c.d[1]), _s(c.d[2]), _s(c.d[3])
        w = x1 - x0 + 1
        mod = ((w + 15) >> 4) << 4
        for r in range(max(0, y1 - y0 + 1)):
            self._write_chunky(rp, x0, y0 + r, bytes(b.ram[arr + r * mod:arr + r * mod + w]))
        c.d[0] = max(0, w) * max(0, y1 - y0 + 1)

    def f_WritePixelLine8(self):  #vers 1
        c, b = self.cpu, self.bus
        w = c.d[2] & 0xFFFF
        self._write_chunky(c.a[0], _s(c.d[0]), _s(c.d[1]), bytes(b.ram[c.a[2]:c.a[2] + w]))
        c.d[0] = w

    def f_WriteChunkyPixels(self):  #vers 1
        c, b = self.cpu, self.bus
        rp, arr, mod = c.a[0], c.a[2], c.d[4]
        x0, y0, x1, y1 = _s(c.d[0]), _s(c.d[1]), _s(c.d[2]), _s(c.d[3])
        w = x1 - x0 + 1
        for r in range(max(0, y1 - y0 + 1)):
            self._write_chunky(rp, x0, y0 + r, bytes(b.ram[arr + r * mod:arr + r * mod + w]))

    def f_ReadPixelArray8(self):  #vers 1
        c, b = self.cpu, self.bus
        rp, arr = c.a[0], c.a[2]
        x0, y0, x1, y1 = _s(c.d[0]), _s(c.d[1]), _s(c.d[2]), _s(c.d[3])
        w = x1 - x0 + 1
        mod = ((w + 15) >> 4) << 4
        for r in range(max(0, y1 - y0 + 1)):
            row = self._read_chunky(rp, x0, y0 + r, w)
            b.ram[arr + r * mod:arr + r * mod + len(row)] = row
        c.d[0] = max(0, w) * max(0, y1 - y0 + 1)

    def f_ReadPixelLine8(self):  #vers 1
        c, b = self.cpu, self.bus
        w = c.d[2] & 0xFFFF
        row = self._read_chunky(c.a[0], _s(c.d[0]), _s(c.d[1]), w)
        b.ram[c.a[2]:c.a[2] + len(row)] = row
        c.d[0] = w

    # ---- areas, ellipses, polygons, flood fill ----
    def f_InitArea(self):  #vers 1
        self.cpu.d[0] = 0

    def f_InitTmpRas(self):  #vers 1
        c, b = self.cpu, self.bus
        b.w32(c.a[0], c.a[1])
        b.w32(c.a[0] + 4, c.d[0])
        c.d[0] = c.a[0]

    def _areas(self, rp: int) -> list:
        if not hasattr(self, "areas"):
            self.areas = {}
        return self.areas.setdefault(rp, [])

    def f_AreaMove(self):  #vers 1
        c = self.cpu
        self._areas(c.a[1]).append([(_s(c.d[0]), _s(c.d[1]))])
        c.d[0] = 0

    def f_AreaDraw(self):  #vers 1
        c = self.cpu
        polys = self._areas(c.a[1])
        if not polys:
            polys.append([])
        polys[-1].append((_s(c.d[0]), _s(c.d[1])))
        c.d[0] = 0

    def _ellipse_points(self, xc: int, yc: int, a: int, b_: int) -> list:  #vers 1
        import math
        n = max(16, int((a + b_) * 1.5))
        return [(round(xc + a * math.cos(2 * math.pi * k / n)), round(yc + b_ * math.sin(2 * math.pi * k / n)))
                for k in range(n)]

    def f_AreaEllipse(self):  #vers 1
        c = self.cpu
        self._areas(c.a[1]).append(self._ellipse_points(_s(c.d[0]), _s(c.d[1]), _s(c.d[2]), _s(c.d[3])))
        c.d[0] = 0

    def _polygon(self, rp: int, polys: list) -> None:  #vers 1
        """Even-odd fill of the polygons with APen; AREAOUTLINE draws their edges in the outline pen."""
        b = self.bus
        bm, fg, bg, mode, mask = self._rp(rp)
        if not bm:
            return
        edges = []
        for poly in polys:
            for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
                if y0 != y1:
                    edges.append((x0, y0, x1, y1))
        if edges:
            ylo = max(0, min(min(e[1], e[3]) for e in edges))
            yhi = min(b.r16(bm + 2) - 1, max(max(e[1], e[3]) for e in edges))
            pen = bg if mode & INVERSVID else fg
            for y in range(ylo, yhi + 1):
                xs = sorted(x0 + (y - y0) * (x1 - x0) / (y1 - y0) for x0, y0, x1, y1 in edges
                            if min(y0, y1) <= y < max(y0, y1))
                for xa, xb in zip(xs[::2], xs[1::2]):
                    self._fill(rp, round(xa), y, round(xb), y, pen, mode & 3)
        if b.r16(rp + 32) & AREAOUTLINE:
            save = b.r8(rp + 25)
            b.w8(rp + 25, b.r8(rp + 27))
            for poly in polys:
                for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
                    self._line(rp, x0, y0, x1, y1)
            b.w8(rp + 25, save)

    def f_AreaEnd(self):  #vers 1
        c = self.cpu
        rp = c.a[1]
        polys = [p for p in self._areas(rp) if len(p) > 1]
        self.areas[rp] = []
        self._polygon(rp, polys)
        c.d[0] = 0

    def f_DrawEllipse(self):  #vers 1
        c = self.cpu
        pts = self._ellipse_points(_s(c.d[0]), _s(c.d[1]), _s(c.d[2]), _s(c.d[3]))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            self._line(c.a[1], x0, y0, x1, y1)

    def f_PolyDraw(self):  #vers 1
        """Lines from the current pen position through D0 points at A0; the pen ends on the last."""
        c, b = self.cpu, self.bus
        rp, n, xy = c.a[1], c.d[0] & 0xFFFF, c.a[0]
        x, y = _s(b.r16(rp + 36)), _s(b.r16(rp + 38))
        for i in range(n):
            nx, ny = _s(b.r16(xy + 4 * i)), _s(b.r16(xy + 4 * i + 2))
            self._line(rp, x, y, nx, ny)
            x, y = nx, ny
        b.w16(rp + 36, x & 0xFFFF)
        b.w16(rp + 38, y & 0xFFFF)

    def f_Flood(self):  #vers 1
        """Mode 1: fill the run of the colour at (x, y); mode 0: fill up to the outline pen. APen fills."""
        c, b = self.cpu, self.bus
        rp, mode = c.a[1], c.d[2] & 0xFF
        x, y = _s(c.d[0]), _s(c.d[1])
        bm, fg, bg, dm, mask = self._rp(rp)
        if not bm:
            return
        w, h = b.r16(bm) * 8, b.r16(bm + 2)
        if not (0 <= x < w and 0 <= y < h):
            return
        start = self._get(bm, x, y)
        outline = b.r8(rp + 27)
        inside = (lambda p: p == start) if mode else (lambda p: p != outline)
        if mode and start == fg:
            return
        seen, todo = set(), [(x, y)]
        while todo:
            px, py = todo.pop()
            if (px, py) in seen or not (0 <= px < w and 0 <= py < h) or not inside(self._get(bm, px, py)):
                continue
            seen.add((px, py))
            todo += [(px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)]
        for px, py in seen:
            self._put(bm, px, py, fg, mask, JAM2)

    # ---- pens, styles, text sizes ----
    def f_GetBPen(self):  #vers 1
        self.cpu.d[0] = self.bus.r8(self.cpu.a[0] + 26)

    def f_GetDrMd(self):  #vers 1
        self.cpu.d[0] = self.bus.r8(self.cpu.a[0] + 28)

    def f_GetOutlinePen(self):  #vers 1
        self.cpu.d[0] = self.bus.r8(self.cpu.a[0] + 27)

    def f_SetOutlinePen(self):  #vers 1
        c, b = self.cpu, self.bus
        rp = c.a[0]
        old = b.r8(rp + 27)
        b.w8(rp + 27, c.d[0] & 0xFF)
        b.w16(rp + 32, b.r16(rp + 32) | AREAOUTLINE)
        c.d[0] = old

    def f_SetMaxPen(self):  #vers 1
        pass

    def f_SetSoftStyle(self):  #vers 1
        """Algorithmic styles aren't drawn yet; D0 = the style now in effect (plain)."""
        self.cpu.d[0] = 0

    def f_AskSoftStyle(self):  #vers 1
        self.cpu.d[0] = 0

    def f_TextExtent(self):  #vers 1
        c, b = self.cpu, self.bus
        rp, s, n, te = c.a[1], c.a[0], c.d[0] & 0xFFFF, c.a[2]
        f = b.r32(rp + 52) or self._font(8)
        w, h, base = self._text_width(f, s, n), b.r16(f + 20), b.r16(f + 26)
        b.w16(te, w)
        b.w16(te + 2, h)
        b.w16(te + 4, 0)
        b.w16(te + 6, (-base) & 0xFFFF)
        b.w16(te + 8, max(0, w - 1))
        b.w16(te + 10, h - base - 1)

    def f_TextFit(self):  #vers 1
        """How many characters fit in D2 pixels (going forwards, or backwards for D1 = -1)."""
        c, b = self.cpu, self.bus
        rp, s, n, te, width = c.a[1], c.a[0], c.d[0] & 0xFFFF, c.a[2], c.d[2] & 0xFFFF
        back = (c.d[1] & 0xFFFF) == 0xFFFF
        f = b.r32(rp + 52) or self._font(8)
        fit, used = 0, 0
        for i in range(n):
            ch = s - i if back else s + i
            cw = self._text_width(f, ch, 1)
            if used + cw > width:
                break
            used += cw
            fit += 1
        if te:
            h, base = b.r16(f + 20), b.r16(f + 26)
            b.w16(te, used)
            b.w16(te + 2, h)
            b.w16(te + 4, 0)
            b.w16(te + 6, (-base) & 0xFFFF)
            b.w16(te + 8, max(0, used - 1))
            b.w16(te + 10, h - base - 1)
        c.d[0] = fit

    def f_ClearEOL(self):  #vers 1
        """Clear from the pen position to the right edge, one text line high, in the BPen."""
        c, b = self.cpu, self.bus
        rp = c.a[1]
        bm = b.r32(rp + 4)
        if not bm:
            return
        f = b.r32(rp + 52) or self._font(8)
        x, y = _s(b.r16(rp + 36)), _s(b.r16(rp + 38))
        top = y - b.r16(f + 26)
        self._fill(rp, x, top, b.r16(bm) * 8 - 1, top + b.r16(f + 20) - 1, b.r8(rp + 26), JAM2)

    def f_ClearScreen(self):  #vers 1
        """ClearEOL, then clear everything below the text line."""
        c, b = self.cpu, self.bus
        rp = c.a[1]
        bm = b.r32(rp + 4)
        if not bm:
            return
        self.f_ClearEOL()
        f = b.r32(rp + 52) or self._font(8)
        below = _s(b.r16(rp + 38)) - b.r16(f + 26) + b.r16(f + 20)
        self._fill(rp, 0, below, b.r16(bm) * 8 - 1, b.r16(bm + 2) - 1, b.r8(rp + 26), JAM2)

    def f_SetRPAttrsA(self):  #vers 1
        c, b = self.cpu, self.bus
        rp, t = c.a[0], c.a[1]
        while t:
            tag, data = b.r32(t), b.r32(t + 4)
            if tag == 0:
                break
            if tag == 3:                                 # TAG_MORE
                t = data
                continue
            if tag == RPTAG_FONT:
                self._set_font(rp, data)
            elif tag in (RPTAG_APEN, RPTAG_BPEN, RPTAG_OUTLINEPEN, RPTAG_DRMD, RPTAG_WRITEMASK):
                off = {RPTAG_APEN: 25, RPTAG_BPEN: 26, RPTAG_OUTLINEPEN: 27, RPTAG_DRMD: 28, RPTAG_WRITEMASK: 24}[tag]
                b.w8(rp + off, data & 0xFF)
            t += 8

    def f_GetRPAttrsA(self):  #vers 1
        c, b = self.cpu, self.bus
        rp, t = c.a[0], c.a[1]
        bm = b.r32(rp + 4)
        while t:
            tag, where = b.r32(t), b.r32(t + 4)
            if tag == 0:
                break
            if tag == 3:
                t = where
                continue
            val = {RPTAG_FONT: b.r32(rp + 52), RPTAG_APEN: b.r8(rp + 25), RPTAG_BPEN: b.r8(rp + 26),
                   RPTAG_OUTLINEPEN: b.r8(rp + 27), RPTAG_DRMD: b.r8(rp + 28), RPTAG_WRITEMASK: b.r8(rp + 24),
                   RPTAG_MAXPEN: (1 << b.r8(bm + 5)) - 1 if bm else 1}.get(tag)
            if val is not None and where:
                b.w32(where, val)
            t += 8

    # ---- colour maps and pens ----
    def attach_colormap(self, vp: int, entries: int) -> int:  #vers 1
        """Give a ViewPort a ColorMap (ViewPort.ColorMap) that shares its palette; returns it."""
        b = self.bus
        if not hasattr(self, "cm_vp"):
            self.cm_vp = {}
        cm = b.r32(vp + 4)
        if not cm:
            cm = self.ex.alloc(COLORMAP_SIZE)
            b.w16(cm + 2, entries)
            b.w32(cm + 32, vp)                           # cm_vp
            b.w32(vp + 4, cm)
        self.cm_vp[cm] = vp
        return cm

    def cm_palette(self, cm: int) -> dict:  #vers 1
        """The palette behind a ColorMap: its ViewPort's, or its own for a free-standing map."""
        vp = getattr(self, "cm_vp", {}).get(cm)
        return self._pal(vp if vp else cm)

    def f_GetColorMap(self):  #vers 1
        c, b = self.cpu, self.bus
        cm = self.ex.alloc(COLORMAP_SIZE)
        b.w16(cm + 2, c.d[0] & 0xFFFF)
        c.d[0] = cm

    def f_FreeColorMap(self):  #vers 1
        pass

    def f_SetRGB4CM(self):  #vers 1
        c = self.cpu
        self.cm_palette(c.a[0])[c.d[0] & 0xFF] = ((c.d[1] & 15) * 17, (c.d[2] & 15) * 17, (c.d[3] & 15) * 17)

    def f_SetRGB32CM(self):  #vers 1
        c = self.cpu
        self.cm_palette(c.a[0])[c.d[0] & 0xFF] = (c.d[1] >> 24, c.d[2] >> 24, c.d[3] >> 24)

    def f_GetRGB32(self):  #vers 1
        """32-bit (left-justified) R, G, B for D1 colours from D0 into the table at A1."""
        c, b = self.cpu, self.bus
        pal = self.cm_palette(c.a[0])
        for i in range(c.d[1] & 0xFFFF):
            r, g, bl = pal.get((c.d[0] + i) & 0xFF, (0, 0, 0))
            for k, v in enumerate((r, g, bl)):
                b.w32(c.a[1] + 12 * i + 4 * k, v * 0x01010101)

    def _nearest(self, pal: dict, r: int, g: int, bl: int, top: int) -> int:
        best, bd = 0, None
        for i in range(top + 1):
            pr, pg, pb = pal.get(i, (0, 0, 0))
            d = (pr - r) ** 2 + (pg - g) ** 2 + (pb - bl) ** 2
            if bd is None or d < bd:
                best, bd = i, d
        return best

    def f_ObtainBestPenA(self):  #vers 1
        c = self.cpu
        pal = self.cm_palette(c.a[0])
        top = max(pal) if pal else 1
        c.d[0] = self._nearest(pal, c.d[1] >> 24, c.d[2] >> 24, c.d[3] >> 24, top)

    def f_FindColor(self):  #vers 1
        c = self.cpu
        pal = self.cm_palette(c.a[3])
        top = c.d[4] & 0xFF if (c.d[4] & 0xFFFFFFFF) != 0xFFFFFFFF else (max(pal) if pal else 1)
        c.d[0] = self._nearest(pal, c.d[1] >> 24, c.d[2] >> 24, c.d[3] >> 24, top)

    def f_ObtainPen(self):  #vers 1
        """Take pen D0 (or a free one for -1) and set its colour; D0 = the pen or -1."""
        c = self.cpu
        pal = self.cm_palette(c.a[0])
        if not hasattr(self, "pens_used"):
            self.pens_used = {}
        used = self.pens_used.setdefault(c.a[0], set())
        want = c.d[0]
        if want == 0xFFFFFFFF:                           # any free pen, from the top down (low pens are the system's)
            entries = self.bus.r16(c.a[0] + 2) or 256
            want = next((i for i in range(min(entries, 256) - 1, 3, -1) if i not in used), 0xFFFFFFFF)
            if want == 0xFFFFFFFF:
                c.d[0] = want
                return
        used.add(want & 0xFF)
        pal[want & 0xFF] = (c.d[1] >> 24, c.d[2] >> 24, c.d[3] >> 24)
        c.d[0] = want & 0xFF

    def f_ReleasePen(self):  #vers 1
        c = self.cpu
        getattr(self, "pens_used", {}).get(c.a[0], set()).discard(c.d[0] & 0xFF)

    # ---- regions: kept as lists of rectangles; the Region's bounds are written back ----
    def _region(self, reg: int) -> list:
        if not hasattr(self, "regions"):
            self.regions = {}
        return self.regions.setdefault(reg, [])

    def _region_store(self, reg: int, rects: list) -> None:  #vers 1
        b = self.bus
        rects = [r for r in rects if r[0] <= r[2] and r[1] <= r[3]]
        self._region(reg)
        self.regions[reg] = rects
        if rects:
            box = (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects),
                   max(r[3] for r in rects))
        else:
            box = (0, 0, 0, 0)
        for k, v in enumerate(box):
            b.w16(reg + 2 * k, v & 0xFFFF)

    @staticmethod
    def _cut(r, c) -> list:
        """Parts of rectangle r outside rectangle c (both inclusive x0, y0, x1, y1)."""
        x0, y0, x1, y1 = r
        if c[0] > x1 or c[2] < x0 or c[1] > y1 or c[3] < y0:
            return [r]
        out = []
        if c[1] > y0:
            out.append((x0, y0, x1, c[1] - 1))
        if c[3] < y1:
            out.append((x0, c[3] + 1, x1, y1))
        my0, my1 = max(y0, c[1]), min(y1, c[3])
        if c[0] > x0:
            out.append((x0, my0, c[0] - 1, my1))
        if c[2] < x1:
            out.append((c[2] + 1, my0, x1, my1))
        return out

    def _rect(self, a: int) -> tuple:
        b = self.bus
        return tuple(_s(b.r16(a + 2 * k)) for k in range(4))

    def f_NewRegion(self):  #vers 1
        reg = self.ex.alloc(12)
        self._region_store(reg, [])
        self.cpu.d[0] = reg

    def f_DisposeRegion(self):  #vers 1
        getattr(self, "regions", {}).pop(self.cpu.a[0], None)

    def f_ClearRegion(self):  #vers 1
        self._region(self.cpu.a[0])
        self._region_store(self.cpu.a[0], [])

    def f_OrRectRegion(self):  #vers 1
        c = self.cpu
        r = self._rect(c.a[1])
        rects = [p for q in self._region(c.a[0]) for p in self._cut(q, r)] + [r]
        self._region_store(c.a[0], rects)
        c.d[0] = 1

    def f_AndRectRegion(self):  #vers 1
        c = self.cpu
        r = self._rect(c.a[1])
        rects = [(max(q[0], r[0]), max(q[1], r[1]), min(q[2], r[2]), min(q[3], r[3])) for q in self._region(c.a[0])]
        self._region_store(c.a[0], rects)

    def f_ClearRectRegion(self):  #vers 1
        c = self.cpu
        r = self._rect(c.a[1])
        self._region_store(c.a[0], [p for q in self._region(c.a[0]) for p in self._cut(q, r)])
        c.d[0] = 1

    def f_XorRectRegion(self):  #vers 1
        c = self.cpu
        r = self._rect(c.a[1])
        old = self._region(c.a[0])
        keep = [p for q in old for p in self._cut(q, r)]
        add = [r]
        for q in old:
            add = [p for a in add for p in self._cut(a, q)]
        self._region_store(c.a[0], keep + add)
        c.d[0] = 1

    def f_OrRegionRegion(self):  #vers 1
        c = self.cpu
        src, dst = c.a[0], c.a[1]
        rects = list(self._region(dst))
        for r in self._region(src):
            rects = [p for q in rects for p in self._cut(q, r)] + [r]
        self._region_store(dst, rects)
        c.d[0] = 1

    def f_AndRegionRegion(self):  #vers 1
        c = self.cpu
        src, dst = c.a[0], c.a[1]
        rects = [(max(q[0], r[0]), max(q[1], r[1]), min(q[2], r[2]), min(q[3], r[3]))
                 for q in self._region(dst) for r in self._region(src)]
        self._region_store(dst, rects)
        c.d[0] = 1

    def f_XorRegionRegion(self):  #vers 1
        c = self.cpu
        src, dst = c.a[0], c.a[1]
        a, b_ = list(self._region(dst)), list(self._region(src))
        only_a = a
        for r in b_:
            only_a = [p for q in only_a for p in self._cut(q, r)]
        only_b = b_
        for r in a:
            only_b = [p for q in only_b for p in self._cut(q, r)]
        self._region_store(dst, only_a + only_b)
        c.d[0] = 1
