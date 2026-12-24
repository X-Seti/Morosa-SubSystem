#this belongs in apps/board/packages.py - Version: 1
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
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap

PLCC_BODY = {20: 9.0, 28: 11.5, 32: 11.5, 44: 16.6, 52: 19.1, 68: 24.2, 84: 29.3}   # mm square
QFP_BODY = {100: (20.0, 14.0, 30, 20), 64: (14.0, 14.0, 16, 16), 52: (10.0, 10.0, 13, 13)}  # long, short, pins per long / short side


def geometry(package: str):  #vers 1
    """(body width, body height, pins, lead) in mm for 'DIP-40', 'PLCC-84', 'QFP-100', 'SOJ-40'.
    pins is a list of (x, y, side) in pin-number order, measured from the body's centre; side is
    'l', 'r', 't' or 'b'. Pin 1 is first. Unrotated, DIPs and SOJs stand upright (pins left and right)."""
    kind, _, n = package.partition("-")
    n = int(n or 0)
    pins = []
    if kind in ("DIP", "SOJ"):
        half, pitch = n // 2, 2.54 if kind == "DIP" else 1.27
        h = half * pitch + (1.5 if kind == "DIP" else 1.2)
        w = (13.7 if n >= 24 else 6.4) if kind == "DIP" else 10.2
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
         name: str = "", part: str = "", glow: float = 0.0, selected: bool = False) -> QRectF:  #vers 1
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
    lw = max(0.6, 0.45 * scale)                         # leads
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(200, 200, 205))
    pin_w = max(1.0, (0.5 if package.startswith(("DIP", "SOJ", "PLCC")) else 0.3) * scale)
    for x, y, side in pins:
        if side in "lr":
            dx = -lead if side == "l" else 0
            p.drawRect(QRectF((x + dx) * scale, y * scale - pin_w / 2, lead * scale, pin_w))
        else:
            dy = -lead if side == "t" else 0
            p.drawRect(QRectF(x * scale - pin_w / 2, (y + dy) * scale, pin_w, lead * scale))
    body = QRectF(-w / 2 * scale, -h / 2 * scale, w * scale, h * scale)
    p.setBrush(QColor(38, 38, 40))
    p.setPen(QPen(QColor(255, 230, 120) if selected else QColor(70, 70, 75), 2 if selected else 1))
    p.drawRoundedRect(body, 0.6 * scale, 0.6 * scale)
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
    if name and scale > 1.2:                            # text stays upright whatever the rotation
        p.save()
        p.setPen(QColor(235, 235, 235))
        f = QFont("monospace")
        f.setPixelSize(max(7, int(2.6 * scale)))
        f.setBold(True)
        p.setFont(f)
        bw, bh = (h, w) if rot % 180 else (w, h)
        box = QRectF(cx - bw / 2 * scale, cy - bh / 2 * scale, bw * scale, bh * scale)
        txt = name if bh * scale < 6 * scale or not part else name + "\n" + part
        if part and bh > 8 and bw >= 12:                # room for the part number too
            f2 = QFont("monospace")
            f2.setPixelSize(max(6, int(1.8 * scale)))
            p.drawText(box.adjusted(0, 0, 0, -bh * scale * 0.18), Qt.AlignmentFlag.AlignCenter, name)
            p.setFont(f2)
            p.setPen(QColor(170, 170, 170))
            p.drawText(box.adjusted(0, bh * scale * 0.3, 0, 0), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, part)
        else:
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, txt.split("\n")[0])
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
