#this belongs in apps/board/packages.py - Version: 7
# X-Seti - December 24 2026 - Morosa - Chip packages drawn to scale, and chip icons drawn from them.

"""
Packages in millimetres: the body and where each pin leaves it. draw() paints one on a board view;
icon() makes the chip's icon from the same drawing, so every chip's icon is its own package.
"""

##Methods list -
# geometry
# draw
# icon

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainterPath, QPainter, QPen, QPixmap, QRadialGradient

PLCC_BODY = {20: 9.0, 28: 11.5, 32: 11.5, 44: 16.6, 52: 19.1, 68: 24.2, 84: 29.3}   # mm square
QFP_BODY = {100: (20.0, 14.0, 30, 20), 64: (14.0, 14.0, 16, 16), 52: (10.0, 10.0, 13, 13), 160: (28.0, 28.0, 40, 40)}
PGA_GRID = {68: 11, 128: 13, 179: 18}                     # pins on a 2.54 mm grid, rings from the outside in  # long, short, pins per long / short side


def vector_text(p: QPainter, rect: QRectF, text: str, font: QFont, colour: QColor) -> None:  #vers 1
    """Text as outlines (a QPainterPath), centred in rect: sharp at any zoom, and kept as shapes in SVG."""
    if not text:
        return
    path = QPainterPath()
    fm = QFontMetricsF(font)
    lines = text.split("\n")
    h = fm.height()
    top = rect.center().y() - h * len(lines) / 2 + fm.ascent()
    for i, line in enumerate(lines):
        w = fm.horizontalAdvance(line)
        path.addText(QPointF(rect.center().x() - w / 2, top + i * h), font, line)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(colour)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.drawPath(path)
    p.restore()


def geometry(package: str):  #vers 1
    """(body width, body height, pins, lead) in mm for 'DIP-40', 'PLCC-84', 'QFP-100', 'SOJ-40'.
    pins is a list of (x, y, side) in pin-number order, measured from the body's centre; side is
    'l', 'r', 't' or 'b'. Pin 1 is first. Unrotated, DIPs and SOJs stand upright (pins left and right)."""
    package, _, rows = package.partition("@")      # "DIP-24@7.62": the board's own row spacing, in mm
    kind, _, n = package.partition("-")
    n = int(n or 0)
    kind = "QFP" if kind == "PQFP" else kind
    pins = []
    if kind == "PGA":                                   # pins under the body: side 'p'
        g = PGA_GRID.get(n, int(n ** 0.5) + 2)
        side = (g - 1) * 2.54 + 3.0
        ring = 0
        while len(pins) < n and ring < g // 2:
            lo, hi = ring, g - 1 - ring
            cells = [(c, lo) for c in range(lo, hi)] + [(hi, r) for r in range(lo, hi)] + \
                    [(c, hi) for c in range(hi, lo, -1)] + [(lo, r) for r in range(hi, lo, -1)]
            for c, r in cells:
                if len(pins) < n:
                    pins.append(((c - (g - 1) / 2) * 2.54, (r - (g - 1) / 2) * 2.54, "p"))
            ring += 1
        return side, side, pins, 0.0
    if kind in ("DIP", "SOJ"):
        half, pitch = n // 2, 2.54 if kind == "DIP" else 1.27
        h = half * pitch + (1.5 if kind == "DIP" else 1.2)
        w = (20.3 if n >= 64 else 13.7 if n >= 24 else 6.4) if kind == "DIP" else 10.2   # 900, 600, 300 mil rows
        if rows and kind == "DIP":                  # the board says how far apart the rows are
            sp = float(rows)
            w = 6.4 if sp < 10 else 13.7 if sp < 18 else 20.3
        top = -(half - 1) * pitch / 2
        pins = [(-w / 2, top + i * pitch, "l") for i in range(half)]                 # down the left
        pins += [(w / 2, top + (half - 1 - i) * pitch, "r") for i in range(half)]    # up the right
        return w, h, pins, (1.6 if kind == "DIP" else 0.6)
    if kind == "PLCC":
        side, per, pitch = PLCC_BODY.get(n, 24.2), n // 4, 1.27
        off = lambda i: (i - (per - 1) / 2) * pitch
        # pin 1 is the middle of the top side; numbering runs anticlockwise seen from above
        first = per // 2
        order = []
        for i in range(per):                                                          # top, centre leftwards
            order.append((off(per - 1 - i), -side / 2, "t"))
        for i in range(per):
            order.append((-side / 2, off(i), "l"))
        for i in range(per):
            order.append((off(i), side / 2, "b"))
        for i in range(per):
            order.append((side / 2, off(per - 1 - i), "r"))
        pins = order[per - first - 1:] + order[:per - first - 1]
        return side, side, pins, 0.5
    if kind == "QFP":
        long_, short, nl, ns = QFP_BODY.get(n, (20.0, 14.0, n // 4, n // 4))
        pl, ps = long_ / (nl + 1), short / (ns + 1)
        for i in range(nl):
            pins.append((-long_ / 2 + pl * (i + 1), short / 2, "b"))
        for i in range(ns):
            pins.append((long_ / 2, short / 2 - ps * (i + 1), "r"))
        for i in range(nl):
            pins.append((long_ / 2 - pl * (i + 1), -short / 2, "t"))
        for i in range(ns):
            pins.append((-long_ / 2, -short / 2 + ps * (i + 1), "l"))
        return long_, short, pins, 1.6
    return 10.0, 10.0, [], 0.0


def draw(p: QPainter, package: str, cx: float, cy: float, scale: float, rot: int = 0,
         name: str = "", part: str = "", glow: float = 0.0, selected: bool = False, own_pads: bool = True, leads: bool = True) -> QRectF:  #vers 3
    """Paint a package centred on (cx, cy) in pixels, scale pixels per mm, rot in 90s. Returns its box."""
    w, h, pins, lead = geometry(package)
    p.save()
    p.translate(cx, cy)
    p.rotate(rot)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if glow > 0.02:                                     # working: a warm halo, stronger the busier
        g = QColor(255, 120, 40, int(40 + 150 * min(1.0, glow)))
        pad = (1.5 + 3 * glow) * scale
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(-w / 2 * scale - pad, -h / 2 * scale - pad, w * scale + 2 * pad, h * scale + 2 * pad), pad, pad)
    pin_w = max(1.0, (0.5 if package.startswith(("DIP", "SOJ", "PLCC")) else 0.3) * scale)
    body = QRectF(-w / 2 * scale, -h / 2 * scale, w * scale, h * scale)
    if own_pads:                                        # silkscreen outline (a real board prints its own)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(235, 240, 230, 150), max(0.8, 0.18 * scale)))
        m_ = (lead + 0.8) * scale
        p.drawRect(body.adjusted(-m_, -m_, m_, m_) if not package.startswith("PGA") else body.adjusted(-0.8 * scale, -0.8 * scale, 0.8 * scale, 0.8 * scale))
    p.setPen(Qt.PenStyle.NoPen)
    if package.startswith("DIP") and own_pads:          # through-hole pads under the legs (a real board has its own)
        p.setBrush(QColor(200, 170, 90))
        r = max(0.9, 0.8 * scale)
        for x, y, side in pins:
            ox = (x - lead / 2) if side == "l" else (x + lead / 2)
            p.drawEllipse(QPointF(ox * scale, y * scale), r, r)
    for x, y, side in pins if leads else ():           # leads: tinned silver (a real board draws them to its pads)
        if side == "p":
            continue
        if side in "lr":
            dx = -lead if side == "l" else 0
            rect = QRectF((x + dx) * scale, y * scale - pin_w / 2, lead * scale, pin_w)
        else:
            dy = -lead if side == "t" else 0
            rect = QRectF(x * scale - pin_w / 2, (y + dy) * scale, pin_w, lead * scale)
        p.setBrush(QColor(175, 178, 182))
        p.drawRect(rect)
        if pin_w >= 2.5:
            p.setBrush(QColor(225, 228, 232))
            p.drawRect(rect.adjusted(pin_w * 0.3, pin_w * 0.3, -pin_w * 0.3, -pin_w * 0.3) if side in "tb" else rect.adjusted(0, pin_w * 0.3, 0, -pin_w * 0.3))
    grad = QLinearGradient(body.topLeft(), body.bottomRight())   # moulded epoxy: a soft sheen across the top
    grad.setColorAt(0.0, QColor(58, 58, 62))
    grad.setColorAt(0.45, QColor(36, 36, 39))
    grad.setColorAt(1.0, QColor(26, 26, 28))
    p.setBrush(grad)
    p.setPen(QPen(QColor(255, 230, 120) if selected else QColor(16, 16, 18), 2 if selected else 1))
    p.drawRoundedRect(body, 0.6 * scale, 0.6 * scale)
    if package.startswith(("DIP", "SOJ")) and h > 12 and scale > 1.5:   # the mould's ejector marks near the ends
        for yy in (-h / 2 + 4.5, h / 2 - 4.5):
            g2 = QRadialGradient(QPointF(0, yy * scale), 1.6 * scale)
            g2.setColorAt(0, QColor(22, 22, 24))
            g2.setColorAt(1, QColor(44, 44, 48))
            p.setBrush(g2)
            p.drawEllipse(QPointF(0, yy * scale), 1.5 * scale, 1.5 * scale)
    if package.startswith("PGA"):                       # a PGA shows its pin grid faintly through the top
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(110, 100, 60))
        r = max(0.6, 0.35 * scale)
        for x, y, _ in pins:
            p.drawEllipse(QPointF(x * scale, y * scale), r, r)
        p.setBrush(QColor(38, 38, 40, 225))
        inner = body.adjusted(body.width() * 0.22, body.height() * 0.22, -body.width() * 0.22, -body.height() * 0.22)
        p.drawRoundedRect(inner, 0.6 * scale, 0.6 * scale)
    p.setPen(Qt.PenStyle.NoPen)                         # pin 1: a dimple (a notch on DIPs)
    p.setBrush(QColor(90, 90, 95))
    if pins:
        x, y, side = pins[0]
        r = 0.8 * scale
        if package.startswith("DIP"):
            p.drawEllipse(QPointF(0, -h / 2 * scale), r * 1.3, r * 1.3)
        else:
            ix = x * 0.75 if side in "tb" else x * 0.82
            iy = y * 0.82 if side in "tb" else y * 0.75
            p.drawEllipse(QPointF(ix * scale, iy * scale), r, r)
    p.restore()
    if name and scale > 1.2:                            # markings: printed pale grey, like the real parts
        p.save()
        bw, bh = (h, w) if rot % 180 else (w, h)
        tall = bh > bw * 1.6 and bw < 12                # a narrow chip prints along its length
        if tall:
            p.translate(cx, cy)
            p.rotate(-90)
            bw, bh = bh, bw
            cx0, cy0 = 0.0, 0.0
        else:
            cx0, cy0 = cx, cy
        box = QRectF(cx0 - bw / 2 * scale, cy0 - bh / 2 * scale, bw * scale, bh * scale)
        f = QFont("monospace")
        f.setBold(True)
        size = 2.6 * scale
        f.setPixelSize(max(5, int(size)))
        while size > 5 and QFontMetricsF(f).horizontalAdvance(name) > box.width() * 0.86:
            size *= 0.9                                 # shrink until the part number fits the body
            f.setPixelSize(max(5, int(size)))
        p.setFont(f)
        p.setPen(QColor(205, 205, 200))
        if part and bh > 8 and bw >= 12:                # room for the reference too
            f2 = QFont("monospace")
            f2.setPixelSize(max(5, int(min(1.8 * scale, size * 0.75))))
            vector_text(p, box.adjusted(0, 0, 0, -bh * scale * 0.18), name, f, QColor(205, 205, 200))
            p.setFont(f2)
            p.setPen(QColor(170, 170, 170))
            vector_text(p, box.adjusted(0, bh * scale * 0.3, 0, 0), part, f2, QColor(170, 170, 170))
        else:
            vector_text(p, box, name, f, QColor(205, 205, 200))
        p.restore()
    bw, bh = (h, w) if rot % 180 else (w, h)
    return QRectF(cx - bw / 2 * scale, cy - bh / 2 * scale, bw * scale, bh * scale)


def icon(package: str, name: str = "", size: int = 48) -> QPixmap:  #vers 1
    """The chip's icon: its own package, drawn small."""
    w, h, _, lead = geometry(package)
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    rot = 45 if h > w * 1.4 else 0                      # long packages lie across the icon's diagonal
    span = max(w, h) * (0.72 if rot else 1.0) + 2 * lead
    scale = (size - 4) / span
    draw(p, package, size / 2, size / 2, scale, rot)
    if name:
        p.setPen(QColor(240, 240, 240))
        f = QFont("sans")
        f.setPixelSize(max(7, size // 5))
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, name[:6])
    p.end()
    return pm
