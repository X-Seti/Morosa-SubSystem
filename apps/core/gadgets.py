#this belongs in apps/core/gadgets.py - Version: 1
# X-Seti - December 22 2026 - Morosa - Morosa intuition gadgets, borders, texts and images.

"""
Morosa intuition gadgets - gadget lists on windows, Border / IntuiText / Image drawing,
and turning mouse clicks on a gadget into GADGETDOWN and GADGETUP messages.
Intuition takes these methods on as a mixin.
"""

##Methods list -
# Gadgets
# Gadgets._draw_gadget
# Gadgets._draw_prop
# Gadgets._gadget_box
# Gadgets._gcall
# Gadgets._gadget_hit
# Gadgets._gadgets
# Gadgets._link_gadgets
# Gadgets._prop_geometry
# Gadgets._redraw
# Gadgets._remove
# Gadgets.click
# Gadgets.drag_prop
# Gadgets.draw_border
# Gadgets.draw_image
# Gadgets.print_itext
# Gadgets.f_AddGadget
# Gadgets.f_AddGList
# Gadgets.f_DrawBorder
# Gadgets.f_DrawImage
# Gadgets.f_IntuiTextLength
# Gadgets.f_ModifyProp
# Gadgets.f_NewModifyProp
# Gadgets.f_OffGadget
# Gadgets.f_OnGadget
# Gadgets.f_PrintIText
# Gadgets.f_RefreshGadgets
# Gadgets.f_RefreshGList
# Gadgets.f_RemoveGadget
# Gadgets.f_RemoveGList

# struct Gadget offsets
G_NEXT, G_LEFT, G_TOP, G_W, G_H, G_FLAGS, G_ACT, G_TYPE = 0, 4, 6, 8, 10, 12, 14, 16
G_RENDER, G_SELECT, G_TEXT, G_ID = 18, 22, 26, 38
W_FIRSTGADGET = 62
# Gadget flags
GFLG_HIGHBITS, GFLG_GADGHNONE, GFLG_GADGHIMAGE = 3, 3, 2
GFLG_GADGIMAGE, GFLG_RELBOTTOM, GFLG_RELRIGHT = 0x4, 0x8, 0x10
GFLG_RELWIDTH, GFLG_RELHEIGHT, GFLG_SELECTED, GFLG_DISABLED = 0x20, 0x40, 0x80, 0x100
# Activation
GACT_RELVERIFY, GACT_IMMEDIATE, GACT_TOGGLESELECT = 0x1, 0x2, 0x100
GTYP_SYSGADGET, GTYP_PROPGADGET, G_SPECIAL = 0x8000, 3, 34
# PropInfo flags
AUTOKNOB, FREEHORIZ, FREEVERT, KNOBHIT = 0x1, 0x2, 0x4, 0x100
IDCMP_GADGETDOWN, IDCMP_GADGETUP, IDCMP_MOUSEBUTTONS = 0x20, 0x40, 0x8
SELECTDOWN, SELECTUP = 0x68, 0xE8
COMPLEMENT = 2


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v


class Gadgets:
    """Gadget handling for Intuition; uses self.bus, self.cpu, self.ex, self.m and self.windows."""

    pressed = None                                    # (window, gadget) under a held select button

    # ---- helpers ----
    def _gcall(self, name: str, d: dict = None, a: dict = None) -> int:  #vers 1
        """Call a graphics.library function with registers set, keeping the caller's registers."""
        cpu = self.cpu
        saved = (list(cpu.d), list(cpu.a))
        for k, v in (d or {}).items():
            cpu.d[k] = v & 0xFFFFFFFF
        for k, v in (a or {}).items():
            cpu.a[k] = v & 0xFFFFFFFF
        getattr(self.m.owners["graphics"], "f_" + name)()
        r = cpu.d[0]
        cpu.d[:], cpu.a[:] = saved
        return r

    def _gadgets(self, win: int, first: int = None, count: int = -1):  #vers 1
        """Gadget addresses on a window, from first (default: the window's first) for count gadgets."""
        g = self.bus.r32(win + W_FIRSTGADGET) if first is None else first
        seen = set()
        while g and count != 0 and g not in seen:
            seen.add(g)
            yield g
            g = self.bus.r32(g + G_NEXT)
            count -= 1

    def _gadget_box(self, win: int, g: int) -> tuple:  #vers 1
        """(x, y, w, h) of a gadget inside the window, after the relative-position flags."""
        b = self.bus
        ww, wh = b.r16(win + 8), b.r16(win + 10)
        fl = b.r16(g + G_FLAGS)
        x, y, w, h = _s16(b.r16(g + G_LEFT)), _s16(b.r16(g + G_TOP)), _s16(b.r16(g + G_W)), _s16(b.r16(g + G_H))
        if fl & GFLG_RELRIGHT:
            x += ww - 1
        if fl & GFLG_RELBOTTOM:
            y += wh - 1
        if fl & GFLG_RELWIDTH:
            w += ww
        if fl & GFLG_RELHEIGHT:
            h += wh
        return x, y, w, h

    def _gadget_hit(self, win: int, x: int, y: int) -> int:  #vers 1
        """The enabled, non-system gadget under (x, y), or 0."""
        b = self.bus
        for g in self._gadgets(win):
            if b.r16(g + G_TYPE) & GTYP_SYSGADGET or b.r16(g + G_FLAGS) & GFLG_DISABLED:
                continue
            gx, gy, gw, gh = self._gadget_box(win, g)
            if gx <= x < gx + gw and gy <= y < gy + gh:
                return g
        return 0

    def _link_gadgets(self, win: int, first: int, pos: int, count: int) -> int:  #vers 1
        """Insert count gadgets starting at first into the window list at pos (-1 = end); returns the position."""
        b = self.bus
        last, n = first, 1
        while n != count and b.r32(last + G_NEXT):
            last = b.r32(last + G_NEXT)
            n += 1
        prev, at = win + W_FIRSTGADGET, 0
        while b.r32(prev) and at != (pos & 0xFFFF if pos != 0xFFFF else -1):
            prev = b.r32(prev) + G_NEXT
            at += 1
        b.w32(last + G_NEXT, b.r32(prev))
        b.w32(prev, first)
        return at

    # ---- drawing ----
    def draw_border(self, rp: int, border: int, x: int, y: int) -> None:  #vers 1
        b, gfx = self.bus, self.m.owners["graphics"]
        seen = set()
        while border and border not in seen:
            seen.add(border)
            bx, by = x + _s16(b.r16(border)), y + _s16(b.r16(border + 2))
            self._gcall("SetAPen", a={1: rp}, d={0: b.r8(border + 4)})
            self._gcall("SetDrMd", a={1: rp}, d={0: b.r8(border + 6)})
            xy, count = b.r32(border + 8), b.r8(border + 7)
            pts = [(bx + _s16(b.r16(xy + 4 * i)), by + _s16(b.r16(xy + 4 * i + 2))) for i in range(count)]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                gfx._line(rp, x0, y0, x1, y1)
            border = b.r32(border + 12)

    def print_itext(self, rp: int, it: int, x: int, y: int) -> None:  #vers 1
        b = self.bus
        seen = set()
        while it and it not in seen:
            seen.add(it)
            text = b.r32(it + 12)
            if text:
                self._gcall("SetAPen", a={1: rp}, d={0: b.r8(it)})
                self._gcall("SetBPen", a={1: rp}, d={0: b.r8(it + 1)})
                self._gcall("SetDrMd", a={1: rp}, d={0: b.r8(it + 2)})
                font = b.r32(rp + 52)
                base = b.r16(font + 26) if font else 6
                self._gcall("Move", a={1: rp}, d={0: x + _s16(b.r16(it + 4)), 1: y + _s16(b.r16(it + 6)) + base})
                self._gcall("Text", a={1: rp, 0: text}, d={0: len(self.ex.cstr(text))})
            it = b.r32(it + 16)

    def draw_image(self, rp: int, img: int, x: int, y: int) -> None:  #vers 2
        """Image planes go onto the bitplanes PlanePick names, whole rows at a time; the other planes get
        PlaneOnOff's bits."""
        b, gfx = self.bus, self.m.owners["graphics"]
        bm = b.r32(rp + 4)
        seen = set()
        while img and img not in seen and bm:
            seen.add(img)
            depth = _s16(b.r16(img + 8))
            if depth < 0:                                 # a BOOPSI image object, not plain planes
                break
            ix, iy = x + _s16(b.r16(img)), y + _s16(b.r16(img + 2))
            w, h, data = b.r16(img + 4), b.r16(img + 6), b.r32(img + 10)
            pick, onoff = b.r8(img + 14), b.r8(img + 15)
            words = (w + 15) >> 4
            stride = words * 2
            src = 0
            for p, plane in enumerate(gfx._plane_ptrs(bm)):
                if plane in (0, 0xFFFFFFFF) or w <= 0:
                    continue
                if pick >> p & 1 and src < depth and data:
                    base = data + src * stride * h
                    rows = [int.from_bytes(b.ram[base + r * stride:base + (r + 1) * stride], "big") >> (stride * 8 - w)
                            for r in range(h)]
                    src += 1
                elif not pick >> p & 1:
                    rows = [((1 << w) - 1) if onoff >> p & 1 else 0] * h
                else:
                    continue
                gfx._put_rows(bm, plane, ix, iy, w, rows)
            img = b.r32(img + 16)

    def _draw_gadget(self, win: int, g: int) -> None:  #vers 2
        b = self.bus
        rp = b.r32(win + 50)
        if not rp:
            return
        x, y, w, h = self._gadget_box(win, g)
        if b.r16(g + G_TYPE) & 0x7 == GTYP_PROPGADGET and b.r32(g + G_SPECIAL):
            self._draw_prop(win, g, rp, x, y, w, h)
            return
        fl = b.r16(g + G_FLAGS)
        selected = fl & GFLG_SELECTED
        render = b.r32(g + G_SELECT) if selected and fl & GFLG_HIGHBITS == GFLG_GADGHIMAGE and b.r32(g + G_SELECT) else b.r32(g + G_RENDER)
        if render:
            if fl & GFLG_GADGIMAGE:
                self.draw_image(rp, render, x, y)
            else:
                self.draw_border(rp, render, x, y)
        if b.r32(g + G_TEXT):
            self.print_itext(rp, b.r32(g + G_TEXT), x, y)
        if selected and fl & GFLG_HIGHBITS == 0 and w > 0 and h > 0:      # GADGHCOMP: invert the box
            gfx = self.m.owners["graphics"]
            bm = b.r32(rp + 4)
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    gfx._put(bm, xx, yy, 0, 0xFF, COMPLEMENT)

    def _prop_geometry(self, win: int, g: int):  #vers 1
        """(container box, knob box) of a proportional gadget, from its PropInfo."""
        b = self.bus
        pi = b.r32(g + G_SPECIAL)
        x, y, w, h = self._gadget_box(win, g)
        fl = b.r16(pi)
        hpot, vpot, hbody, vbody = b.r16(pi + 2), b.r16(pi + 4), b.r16(pi + 6), b.r16(pi + 8)
        cx, cy, cw, ch = x + 2, y + 2, max(w - 4, 1), max(h - 4, 1)
        kw = max(cw * hbody // 0xFFFF, 4) if fl & FREEHORIZ else cw
        kh = max(ch * vbody // 0xFFFF, 3) if fl & FREEVERT else ch
        kx = cx + (cw - kw) * hpot // 0xFFFF if fl & FREEHORIZ else cx
        ky = cy + (ch - kh) * vpot // 0xFFFF if fl & FREEVERT else cy
        return (x, y, w, h), (cx, cy, cw, ch), (kx, ky, kw, kh)

    def _draw_prop(self, win: int, g: int, rp: int, x: int, y: int, w: int, h: int) -> None:  #vers 1
        """Container with a border, then the knob (filled when AUTOKNOB, else the gadget's image)."""
        b, gfx = self.bus, self.m.owners["graphics"]
        bm = b.r32(rp + 4)
        _, (cx, cy, cw, ch), (kx, ky, kw, kh) = self._prop_geometry(win, g)
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                edge = yy in (y, y + h - 1) or xx in (x, x + w - 1)
                gfx._put(bm, xx, yy, 1 if edge else 0)
        pi = b.r32(g + G_SPECIAL)
        if b.r16(pi) & AUTOKNOB or not b.r32(g + G_RENDER):
            for yy in range(ky, ky + kh):
                for xx in range(kx, kx + kw):
                    gfx._put(bm, xx, yy, 2 if yy in (ky, ky + kh - 1) or xx in (kx, kx + kw - 1) else 3)
        elif b.r16(g + G_FLAGS) & GFLG_GADGIMAGE:
            img = b.r32(g + G_RENDER)
            b.w16(img, kx - x)
            b.w16(img + 2, ky - y)
            self.draw_image(rp, img, x, y)

    def drag_prop(self, win: int, x: int, y: int) -> None:  #vers 1
        """Move the held proportional gadget's knob to centre on (x, y)."""
        b = self.bus
        g = self.pressed[1]
        pi = b.r32(g + G_SPECIAL)
        _, (cx, cy, cw, ch), (kx, ky, kw, kh) = self._prop_geometry(win, g)
        fl = b.r16(pi)
        if fl & FREEHORIZ and cw > kw:
            b.w16(pi + 2, max(0, min(0xFFFF, (x - kw // 2 - cx) * 0xFFFF // (cw - kw))))
        if fl & FREEVERT and ch > kh:
            b.w16(pi + 4, max(0, min(0xFFFF, (y - kh // 2 - cy) * 0xFFFF // (ch - kh))))
        b.w16(pi, fl | KNOBHIT)
        self._draw_gadget(win, g)

    def f_ModifyProp(self):  #vers 1
        """Set a proportional gadget's flags, pots and bodies, then redraw it."""
        cpu, b = self.cpu, self.bus
        g, win = cpu.a[0], cpu.a[1]
        pi = b.r32(g + G_SPECIAL)
        if pi:
            b.w16(pi, (b.r16(pi) & KNOBHIT) | (cpu.d[0] & 0xFFFF & ~KNOBHIT))
            for off, reg in ((2, 1), (4, 2), (6, 3), (8, 4)):
                b.w16(pi + off, cpu.d[reg] & 0xFFFF)
            if win in self.windows:
                self._draw_gadget(win, g)

    def f_NewModifyProp(self):  #vers 1
        self.f_ModifyProp()

    # ---- input ----
    def click(self, win: int, code: int, x: int, y: int) -> bool:  #vers 2
        """Handle a select press or release on a gadget; True when a gadget took it."""
        b = self.bus
        if code == SELECTDOWN:
            g = self._gadget_hit(win, x, y)
            if not g:
                return False
            self.pressed = (win, g)
            if b.r16(g + G_TYPE) & 0x7 == GTYP_PROPGADGET and b.r32(g + G_SPECIAL):
                self.drag_prop(win, x, y)
                if b.r16(g + G_ACT) & GACT_IMMEDIATE:
                    self.post(win, IDCMP_GADGETDOWN, 0, 0, g, x, y)
                return True
            fl = b.r16(g + G_FLAGS)
            if b.r16(g + G_ACT) & GACT_TOGGLESELECT:
                b.w16(g + G_FLAGS, fl ^ GFLG_SELECTED)
            else:
                b.w16(g + G_FLAGS, fl | GFLG_SELECTED)
            self._redraw(win, g, fl)
            if b.r16(g + G_ACT) & GACT_IMMEDIATE:
                self.post(win, IDCMP_GADGETDOWN, 0, 0, g, x, y)
            return True
        if code == SELECTUP and self.pressed and self.pressed[0] == win:
            g = self.pressed[1]
            if b.r16(g + G_TYPE) & 0x7 == GTYP_PROPGADGET and b.r32(g + G_SPECIAL):
                self.drag_prop(win, x, y)
                self.pressed = None
                if b.r16(g + G_ACT) & GACT_RELVERIFY:
                    self.post(win, IDCMP_GADGETUP, 0, 0, g, x, y)
                return True
            self.pressed = None
            fl = b.r16(g + G_FLAGS)
            if not b.r16(g + G_ACT) & GACT_TOGGLESELECT:
                b.w16(g + G_FLAGS, fl & ~GFLG_SELECTED)
                self._redraw(win, g, fl)
            if b.r16(g + G_ACT) & GACT_RELVERIFY and self._gadget_hit(win, x, y) == g:
                self.post(win, IDCMP_GADGETUP, 0, 0, g, x, y)
            return True
        return False

    def _redraw(self, win: int, g: int, old_flags: int) -> None:  #vers 1
        """Redraw a gadget after its selected state changed; a complemented box is undone by inverting again."""
        b = self.bus
        if old_flags & GFLG_HIGHBITS == 0:
            new = b.r16(g + G_FLAGS)
            if (old_flags ^ new) & GFLG_SELECTED:
                x, y, w, h = self._gadget_box(win, g)
                rp = b.r32(win + 50)
                gfx, bm = self.m.owners["graphics"], b.r32(rp + 4)
                for yy in range(y, y + h):
                    for xx in range(x, x + w):
                        gfx._put(bm, xx, yy, 0, 0xFF, COMPLEMENT)
            return
        if old_flags & GFLG_HIGHBITS == GFLG_GADGHIMAGE:
            self._draw_gadget(win, g)

    # ---- library calls ----
    def f_AddGadget(self):  #vers 1
        cpu = self.cpu
        cpu.d[0] = self._link_gadgets(cpu.a[0], cpu.a[1], cpu.d[0], 1)

    def f_AddGList(self):  #vers 1
        cpu = self.cpu
        n = cpu.d[1] & 0xFFFF
        cpu.d[0] = self._link_gadgets(cpu.a[0], cpu.a[1], cpu.d[0], -1 if n == 0xFFFF else n)

    def f_RemoveGadget(self):  #vers 1
        cpu = self.cpu
        self._remove(cpu.a[0], cpu.a[1], 1)

    def f_RemoveGList(self):  #vers 1
        cpu = self.cpu
        n = cpu.d[0] & 0xFFFF
        self._remove(cpu.a[0], cpu.a[1], -1 if n == 0xFFFF else n)

    def _remove(self, win: int, first: int, count: int) -> None:  #vers 1
        """Unlink count gadgets from first; D0 = old position or -1."""
        b, cpu = self.bus, self.cpu
        prev, at = win + W_FIRSTGADGET, 0
        while b.r32(prev) and b.r32(prev) != first:
            prev = b.r32(prev) + G_NEXT
            at += 1
        if b.r32(prev) != first:
            cpu.d[0] = 0xFFFFFFFF
            return
        last, n = first, 1
        while n != count and b.r32(last + G_NEXT):
            last = b.r32(last + G_NEXT)
            n += 1
        b.w32(prev, b.r32(last + G_NEXT))
        b.w32(last + G_NEXT, 0)
        if self.pressed and self.pressed[1] in set(self._gadgets(win, first)):
            self.pressed = None
        cpu.d[0] = at

    def f_RefreshGadgets(self):  #vers 1
        cpu = self.cpu
        for g in list(self._gadgets(cpu.a[1], cpu.a[0])):
            self._draw_gadget(cpu.a[1], g)

    def f_RefreshGList(self):  #vers 1
        cpu = self.cpu
        n = cpu.d[0] & 0xFFFF
        win, first = cpu.a[1], cpu.a[0]
        for g in list(self._gadgets(win, first, -1 if n == 0xFFFF else n)):
            self._draw_gadget(win, g)

    def f_OnGadget(self):  #vers 1
        cpu, b = self.cpu, self.bus
        b.w16(cpu.a[0] + G_FLAGS, b.r16(cpu.a[0] + G_FLAGS) & ~GFLG_DISABLED)
        self._draw_gadget(cpu.a[1], cpu.a[0])

    def f_OffGadget(self):  #vers 1
        cpu, b = self.cpu, self.bus
        b.w16(cpu.a[0] + G_FLAGS, b.r16(cpu.a[0] + G_FLAGS) | GFLG_DISABLED)

    def f_DrawBorder(self):  #vers 1
        cpu = self.cpu
        self.draw_border(cpu.a[0], cpu.a[1], _s16(cpu.d[0] & 0xFFFF), _s16(cpu.d[1] & 0xFFFF))

    def f_PrintIText(self):  #vers 1
        cpu = self.cpu
        self.print_itext(cpu.a[0], cpu.a[1], _s16(cpu.d[0] & 0xFFFF), _s16(cpu.d[1] & 0xFFFF))

    def f_DrawImage(self):  #vers 1
        cpu = self.cpu
        self.draw_image(cpu.a[0], cpu.a[1], _s16(cpu.d[0] & 0xFFFF), _s16(cpu.d[1] & 0xFFFF))

    def f_IntuiTextLength(self):  #vers 1
        """Width in pixels of the first IntuiText (8 pixels a character with the built-in font)."""
        cpu, b = self.cpu, self.bus
        t = b.r32(cpu.a[0] + 12)
        cpu.d[0] = 8 * len(self.ex.cstr(t)) if t else 0
