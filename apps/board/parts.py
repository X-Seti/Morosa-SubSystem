#this belongs in apps/board/parts.py - Version: 5
# X-Seti - December 24 2026 - Morosa - The board's other parts: logic chips, resistors, capacitors, diodes,
# crystals, transistors, connectors, ferrites, resistor packs and the battery, drawn on their footprints.

"""
paint_part(p, fp, T, scale) draws one footprint read by kicad.py as the part it is, chosen by its
reference letters (R, C, D, Q, U, Y, X, RP, FB, CN, J, BT ...) and its value: resistors get their
colour bands worked out from the value, capacitors are ceramic discs, blue boxes or electrolytic cans
by value, diodes show their cathode band on pin 1, logic chips are DIPs marked with their part number.
"""

##Methods list -
# kind_of
# bands
# paint_part

import math
import re

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPolygonF, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen, QRadialGradient

from apps.board import packages

SLEEVES = (QColor(28, 28, 32), QColor(28, 28, 32), QColor(26, 46, 108), QColor(22, 86, 70))   # electrolytic sleeves
BAND = [QColor(20, 20, 20), QColor(120, 70, 30), QColor(210, 30, 30), QColor(240, 130, 20), QColor(240, 220, 30),
        QColor(40, 160, 60), QColor(40, 80, 220), QColor(140, 60, 190), QColor(130, 130, 130), QColor(245, 245, 245)]
GOLD = QColor(200, 160, 50)
SILVER = QColor(200, 200, 205)


def kind_of(ref: str) -> str:  #vers 1
    """The reference's letters: 'R', 'C', 'RP', 'U' ..."""
    m = re.match(r"[A-Za-z]+", ref)
    return m.group(0).upper() if m else ""


def part_kind(fp: dict) -> str:  #vers 1
    """What a part is, from its reference letters, value and footprint, knowing Commodore's names:
    EC an EMI capacitor, ER an EMI resistor, E an EMI filter capacitor, RA..RH resistors, TC / VC trimmer
    capacitors, VR a trimmer pot; and values like CAPC1206 / RESC1206 / FBC1206 when the letters don't say."""
    k, v, lib, n = kind_of(fp["ref"]), fp["value"].upper(), fp.get("lib", ""), len(fp["pads"])
    if v.startswith(("MTHOLE", "MOUNTING")) or (n == 1 and k == "D"):
        return "H"                                  # a mounting hole, whatever it is called
    if v.startswith("DIO-") or v.startswith("DIODE"):
        return "D"
    if k == "E" and n == 2:                         # Commodore's E: an EMI part, a ferrite, a resistor or a capacitor
        if v in ("FB", "FERRITE") or v.startswith("FB"):
            return "FB"
        if re.fullmatch(r"[\d.]+\s*[KMR]?\d*(\s*OHM)?", v):
            return "R"
    if len(k) == 2 and k[0] == "C" and n == 2 and k not in ("CN", "CR"):
        return "C"                                  # CA, CB, ...: capacitors in groups
    if len(k) == 2 and k[0] == "R" and n == 2 and k not in ("RP", "RN", "RV"):
        return "R"                                  # RA, RB, RX, RI, ...: resistors in groups
    if v.startswith("CAPC") or "C_AXIAL" in lib.upper() or "C_DISC" in lib.upper():
        return "C"
    if v.startswith("RESC"):
        return "R"
    if v.startswith(("FBC", "FERR")):
        return "FB"
    if k in ("EC", "CE") or (k == "E" and (lib.startswith("Capacitor") or "C_" in lib or re.match(r"\s*[\d.]+\s*[PNUµ]", v))):
        return "C"
    if k == "ER" or (len(k) == 2 and k[0] == "R" and k[1] in "ABCDEFGH" and n == 2):
        return "R"
    if k in ("TC", "VC", "CV"):
        return "VC"
    if k in ("VR", "RV", "POT"):
        return "VR"
    return k


def bands(value: str):  #vers 1
    """Colour bands for a resistor value like '4.7k', '330', '1M': two digits, a multiplier, gold."""
    m = re.match(r"\s*([\d.]+)\s*([kKmMrR]?)", value)
    if not m:
        return None
    try:
        ohms = float(m.group(1)) * {"k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6}.get(m.group(2), 1)
    except ValueError:
        return None
    if ohms < 1:
        return None
    exp = int(math.floor(math.log10(ohms))) - 1
    digits = round(ohms / 10 ** exp)
    if digits >= 100:
        digits //= 10
        exp += 1
    d1, d2 = divmod(digits, 10)
    mult = BAND[exp] if 0 <= exp <= 9 else (GOLD if exp == -1 else SILVER)
    return [BAND[d1], BAND[d2], mult, GOLD]


def smd_code(value: str) -> str:  #vers 1
    """The three-digit code printed on a chip resistor: 472 for 4.7k, 101 for 100, 4R7 for 4.7."""
    m = re.match(r"\s*([\d.]+)\s*([kKmMrR]?)", value)
    if not m:
        return ""
    try:
        ohms = float(m.group(1)) * {"k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6}.get(m.group(2), 1)
    except ValueError:
        return ""
    if ohms < 10:
        return f"{ohms:.1f}".replace(".", "R").rstrip("0").rstrip("R") or "0"
    exp = int(math.floor(math.log10(ohms))) - 1
    return f"{round(ohms / 10 ** exp):02d}{exp}"


def smd_body(fp) -> tuple:  #vers 1
    """(x0, y0, x1, y1) in mm of a surface-mount chip's body: inside the inner ends of its pads."""
    pads = fp["pads"]
    xs, ys = [q["x"] for q in pads], [q["y"] for q in pads]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    def depth(q, horiz):                            # how far a pad reaches across the row it sits in
        w, h = (q["w"], q["h"]) if int(round(q["rot"])) % 180 == 0 else (q["h"], q["w"])
        return w if horiz else h
    rows_x = len({round(q["x"], 1) for q in pads})
    rows_y = len({round(q["y"], 1) for q in pads})
    if rows_x == 2:                                  # pads in a left and a right column
        d = max(depth(q, True) for q in pads)
        return x0 + d * 0.55, y0 - 0.6, x1 - d * 0.55, y1 + 0.6
    if rows_y == 2:                                  # pads in a top and a bottom row
        d = max(depth(q, False) for q in pads)
        return x0 - 0.6, y0 + d * 0.55, x1 + 0.6, y1 - d * 0.55
    d = max(min(q["w"], q["h"]) for q in pads) * 1.6  # four sides
    return x0 + d, y0 + d, x1 - d, y1 - d


def smd_chip(p, fp, T, scale, name, ref, glow=0.0, selected=False):  #vers 1
    """A surface-mount chip (SOIC, SOJ, TSOP, QFP, PLCC) drawn from its own pads."""
    x0, y0, x1, y1 = smd_body(fp)
    body = QRectF(T(x0, y0), T(x1, y1)).normalized()
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for q in fp["pads"]:                             # legs: from the body edge out to each pad
        c = T(q["x"], q["y"])
        dl, dr, dt, db = abs(c.x() - body.left()), abs(c.x() - body.right()), abs(c.y() - body.top()), abs(c.y() - body.bottom())
        side = min((dl, "l"), (dr, "r"), (dt, "t"), (db, "b"))[1]
        start = {"l": QPointF(body.left(), c.y()), "r": QPointF(body.right(), c.y()),
                 "t": QPointF(c.x(), body.top()), "b": QPointF(c.x(), body.bottom())}[side]
        pen = QPen(QColor(178, 180, 184), max(1.0, min(q["w"], q["h"]) * 0.55 * scale))
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawLine(start, c)
    if glow > 0.02:
        pad = (1 + 2 * glow) * scale
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 120, 40, int(40 + 150 * min(1.0, glow))))
        p.drawRoundedRect(body.adjusted(-pad, -pad, pad, pad), pad, pad)
    g = QLinearGradient(body.topLeft(), body.bottomRight())
    g.setColorAt(0.0, QColor(58, 58, 62))
    g.setColorAt(0.45, QColor(36, 36, 39))
    g.setColorAt(1.0, QColor(26, 26, 28))
    p.setBrush(g)
    p.setPen(QPen(QColor(255, 230, 120) if selected else QColor(16, 16, 18), 2 if selected else 1))
    p.drawRoundedRect(body, 0.4 * scale, 0.4 * scale)
    pin1 = next((q for q in fp["pads"] if q["num"] == "1"), None)
    if pin1:                                         # the pin-1 dimple, in the corner nearest pin 1
        c1 = T(pin1["x"], pin1["y"])
        ix = min(max(c1.x(), body.left() + 1.2 * scale), body.right() - 1.2 * scale)
        iy = min(max(c1.y(), body.top() + 1.2 * scale), body.bottom() - 1.2 * scale)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(90, 90, 95))
        p.drawEllipse(QPointF(ix, iy), 0.5 * scale, 0.5 * scale)
    p.restore()
    tall = body.height() > body.width() * 1.6
    p.save()
    if tall:                                         # long narrow chips print along their length
        p.translate(body.center())
        p.rotate(-90)
        tb = QRectF(-body.height() / 2, -body.width() / 2, body.height(), body.width())
    else:
        tb = body
    f = QFont("monospace")
    f.setBold(True)
    size = min(tb.height() * 0.38, 2.6 * scale)
    f.setPixelSize(max(4, int(size)))
    while size > 4 and QFontMetricsF(f).horizontalAdvance(name) > tb.width() * 0.86:
        size *= 0.9
        f.setPixelSize(max(4, int(size)))
    packages.vector_text(p, tb.adjusted(0, -tb.height() * 0.12, 0, -tb.height() * 0.12) if tb.height() > 6 * scale else tb, name, f, QColor(205, 205, 200))
    if tb.height() > 6 * scale:
        f2 = QFont("monospace")
        f2.setPixelSize(max(4, int(size * 0.7)))
        packages.vector_text(p, tb.adjusted(0, tb.height() * 0.3, 0, 0), ref, f2, QColor(170, 170, 170))
    p.restore()
    return body


def _ends(fp):
    """Centre, angle (degrees) and spacing of a two-ended part, from its first and last pads."""
    pads = sorted(fp["pads"], key=lambda q: q["num"])
    a, b = pads[0], pads[-1]
    cx, cy = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
    return cx, cy, math.degrees(math.atan2(b["y"] - a["y"], b["x"] - a["x"])), math.hypot(b["x"] - a["x"], b["y"] - a["y"]), a


def _text(p, rect, text, px, colour=QColor(210, 210, 205)):
    f = QFont("monospace")
    f.setPixelSize(max(4, int(px)))
    while px > 4 and QFontMetricsF(f).horizontalAdvance(text) > rect.width() * 0.9:   # shrink to fit
        px *= 0.9
        f.setPixelSize(max(4, int(px)))
    packages.vector_text(p, rect, text, f, colour)  # outlines: sharp at any zoom


def _uf(value: str) -> float:
    """Microfarads from '100uF', '100u', '4u7', '10n', '150p', '0.1uF 50V' (0 when it isn't a capacitance)."""
    m = re.match(r"\s*([\d.]+)\s*([pnuµ])([\d]*)", value) or re.match(r"\s*([\d.]+)\s*()()F", value)
    if not m:
        return 0.0
    num = float(m.group(1) + ("." + m.group(3) if m.group(3) else ""))
    return num * {"p": 1e-6, "n": 1e-3, "u": 1.0, "µ": 1.0}.get(m.group(2), 1.0)


def paint_part(p: QPainter, fp: dict, T, scale: float, glow: float = 0.0, selected: bool = False):  #vers 1
    """Draw one footprint as its part. T(x, y) gives pixels. Returns its box (QRectF) or None."""
    k, v, pads = part_kind(fp), fp["value"], fp["pads"]
    if any(w in v.upper() for w in ("SIMM", "SOCKET", "SLOT", "HEADER")):
        k = "CN"                                    # sockets and slots are connectors, whatever their reference
    if v.startswith("PACKAGE_") or not v:           # a board that lost its part names: show the reference
        v = fp["ref"]
    if not pads or k in ("H", "MH", "TP", "FID", "MT"):
        return None
    n = len(pads)
    xs, ys = [q["x"] for q in pads], [q["y"] for q in pads]
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = None
    if n == 3 and all(q["kind"] == "smd" for q in pads) and k in ("D", "Q", "U", "VR", "T"):
        p.restore()                                 # SOT-23: a small black body, three legs to its pads
        return smd_chip(p, fp, T, scale, v.split(" ")[0][:8] if k != "D" else "", fp["ref"], glow, selected)
    if k == "D" and n == 3 and not all(q["kind"] == "smd" for q in pads):
        fp = dict(fp, pads=sorted(pads, key=lambda q: q["num"])[:2])   # a diode footprint with a spare hole
        pads, n = fp["pads"], 2
        xs, ys = [q["x"] for q in pads], [q["y"] for q in pads]
    smd_can = re.search(r"C_SMD_D([\d.]+)|CP_Elec_([\d.]+)x", fp.get("lib", ""))
    if n == 2 and all(q["kind"] == "smd" for q in pads) and k == "C" and smd_can:
        cx, cy, ang, dist, pin1 = _ends(fp)         # surface-mount electrolytic: a can on a black square base,
        c = T(cx, cy)                               # its two flat legs out to the pads, the minus half marked
        p.translate(c)
        p.rotate(ang)
        d = float(smd_can.group(1) or smd_can.group(2)) * scale
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(SILVER)
        lw = min(pads[0]["w"], pads[0]["h"]) * 0.5 * scale
        p.drawRect(QRectF(-dist * scale / 2 - lw, -lw / 2, dist * scale + 2 * lw, lw))   # the legs
        base = QPolygonF([QPointF(-d / 2 + d * 0.18, -d / 2), QPointF(d / 2, -d / 2), QPointF(d / 2, d / 2),
                          QPointF(-d / 2 + d * 0.18, d / 2), QPointF(-d / 2, d / 2 - d * 0.18), QPointF(-d / 2, -d / 2 + d * 0.18)])
        p.setPen(QPen(QColor(8, 8, 10), 1))
        p.setBrush(QColor(30, 30, 32))              # the base, chamfered on the + side
        p.drawPolygon(base)
        r = d * 0.46
        g = QRadialGradient(QPointF(-r * 0.35, -r * 0.35), r * 1.6)
        g.setColorAt(0, QColor(240, 240, 244))
        g.setColorAt(1, QColor(150, 152, 160))
        p.setPen(QPen(QColor(110, 112, 120), 1))
        p.setBrush(g)
        p.drawEllipse(QPointF(0, 0), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(30, 30, 34))              # the black print on the minus half of the top
        p.drawChord(QRectF(-r, -r, 2 * r, 2 * r), -60 * 16, 120 * 16)
        p.setPen(QPen(QColor(120, 122, 130), max(0.8, 0.2 * scale)))
        p.drawLine(QPointF(-r * 0.4, 0), QPointF(r * 0.4, 0))
        p.drawLine(QPointF(0, -r * 0.4), QPointF(0, r * 0.4))
        p.restore()
        return QRectF(c.x() - d, c.y() - d, 2 * d, 2 * d)
    if n == 2 and all(q["kind"] == "smd" for q in pads) and k in ("R", "C", "D", "FB", "L", "F"):
        cx, cy, ang, dist, pin1 = _ends(fp)         # surface-mount chip part: a body bridging its two pads
        c = T(cx, cy)
        p.translate(c)
        p.rotate(ang)
        pw = min(pads[0]["w"], pads[0]["h"])
        bl = (dist + pw * 0.4) * scale
        bw = max(pads[0]["w"], pads[0]["h"]) * 0.85 * scale
        body = QRectF(-bl / 2, -bw / 2, bl, bw)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(SILVER)                              # tinned end caps on the pads
        cap = pw * 0.45 * scale
        p.drawRect(QRectF(-bl / 2, -bw / 2, cap, bw))
        p.drawRect(QRectF(bl / 2 - cap, -bw / 2, cap, bw))
        inner = body.adjusted(cap, 0, -cap, 0)
        if k == "R":
            p.setBrush(QColor(28, 28, 30))
            p.drawRect(inner)
            code = smd_code(v)
            if code:
                p.rotate(-ang if abs(ang) > 90 else 0)
                _text(p, inner if abs(ang) <= 90 else QRectF(-inner.width() / 2, -inner.height() / 2, inner.width(), inner.height()),
                      code, inner.height() * 0.6, QColor(235, 235, 235))
        elif k == "C":
            p.setBrush(QColor(176, 140, 92))
            p.drawRect(inner)
        elif k == "D":                              # SOD / SMA diode: black body, a pale cathode band
            p.setBrush(QColor(30, 30, 32))
            p.drawRect(inner)
            p.setBrush(QColor(200, 200, 205))
            p.drawRect(QRectF(inner.left() + inner.width() * 0.06, -bw / 2, inner.width() * 0.16, bw))
        else:
            p.setBrush(QColor(60, 62, 66))
            p.drawRect(inner)
        p.restore()
        return QRectF(T(min(xs), min(ys)), T(max(xs), max(ys))).adjusted(-3, -3, 3, 3)
    if n == 2 and k in ("R", "FB", "D", "C", "Y", "L", "F", "BT"):
        cx, cy, ang, dist, pin1 = _ends(fp)
        c = T(cx, cy)
        p.translate(c)
        p.rotate(ang)
        L = dist * scale
        if k == "R":                                # axial resistor: beige body, colour bands
            bl, bw = L * 0.62, max(3.0, 2.3 * scale)
            body = QRectF(-bl / 2, -bw / 2, bl, bw)
            p.setPen(QPen(SILVER, max(0.8, 0.5 * scale)))
            p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))
            p.setPen(Qt.PenStyle.NoPen)
            g = QLinearGradient(0, -bw / 2, 0, bw / 2)
            g.setColorAt(0, QColor(232, 205, 160))
            g.setColorAt(0.5, QColor(212, 182, 135))
            g.setColorAt(1, QColor(170, 140, 100))
            p.setBrush(g)
            p.drawRoundedRect(body, bw / 2, bw / 2)
            for i, col in enumerate(bands(v) or []):
                x = -bl / 2 + bl * (0.18 + i * 0.17 + (0.1 if i == 3 else 0))
                p.setBrush(col)
                p.drawRect(QRectF(x, -bw / 2, bl * 0.08, bw))
            box = body
        elif k == "D":                              # glass signal diode or black rectifier, band at the cathode
            glass = "4148" in v or "914" in v
            bl, bw = L * 0.55, max(2.5, (1.9 if glass else 2.7) * scale)
            p.setPen(QPen(SILVER, max(0.8, 0.5 * scale)))
            p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(210, 110, 40, 230) if glass else QColor(30, 30, 32))
            body = QRectF(-bl / 2, -bw / 2, bl, bw)
            p.drawRoundedRect(body, bw / 3, bw / 3)
            p.setBrush(QColor(20, 20, 20) if glass else QColor(205, 205, 210))
            p.drawRect(QRectF(-bl / 2 + bl * 0.08, -bw / 2, bl * 0.12, bw))    # pin 1 is the cathode (K)
            box = body
        elif k == "FB" or k == "L":                 # ferrite bead: a grey sleeve on the wire
            bl, bw = L * 0.45, max(2.5, 2.4 * scale)
            p.setPen(QPen(SILVER, max(0.8, 0.5 * scale)))
            p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(70, 72, 76))
            box = QRectF(-bl / 2, -bw / 2, bl, bw)
            p.drawRoundedRect(box, bw / 4, bw / 4)
        elif k == "C":
            uf = _uf(v)
            polar = uf >= 1.0 or "V" in v or "CP_" in fp.get("lib", "")
            if polar and dist > 7.0 and "Radial" not in fp.get("lib", ""):   # axial electrolytic, along its leads
                bl, bw = L * 0.7, max(4.0, min(dist * 0.45, 8.0) * scale)
                p.setPen(QPen(SILVER, max(0.8, 0.5 * scale)))
                p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))
                g = QLinearGradient(0, -bw / 2, 0, bw / 2)
                g.setColorAt(0, QColor(70, 100, 180))
                g.setColorAt(0.5, QColor(40, 60, 140))
                g.setColorAt(1, QColor(20, 30, 80))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                box = QRectF(-bl / 2, -bw / 2, bl, bw)
                p.drawRoundedRect(box, bw / 4, bw / 4)
                p.setBrush(QColor(200, 200, 215, 200))
                p.drawRect(QRectF(-bl / 2 + bl * 0.08, -bw / 2, bl * 0.1, bw))
            elif polar and "Tantal" in fp.get("lib", ""):   # dipped tantalum: a yellow drop on two legs, + at pin 1
                dia = re.search(r"_D([\d.]+)mm", fp.get("lib", ""))
                bl = min((float(dia.group(1)) if dia else 5.0) * scale, L * 0.78)   # the legs show at each end
                bw = max(3.0, 3.4 * scale)
                p.setPen(QPen(SILVER, max(0.8, 0.5 * scale)))
                p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))   # the legs, from each hole into the drop
                g = QRadialGradient(QPointF(-bl * 0.15, -bw * 0.25), bl * 0.7)
                g.setColorAt(0, QColor(255, 232, 120))
                g.setColorAt(0.6, QColor(232, 190, 40))
                g.setColorAt(1, QColor(170, 125, 10))
                p.setPen(QPen(QColor(130, 95, 10), 1))
                p.setBrush(g)
                box = QRectF(-bl / 2, -bw / 2, bl, bw)
                p.drawRoundedRect(box, bw / 2, bw / 2)
                if bw > 9:
                    _text(p, QRectF(-bl / 2, -bw / 2, bl * 0.3, bw), "+", bw * 0.6, QColor(60, 40, 0))
                    _text(p, QRectF(-bl * 0.2, -bw / 2, bl * 0.65, bw), v.split(" ")[0], bw * 0.4, QColor(60, 40, 0))
            elif polar:                             # radial electrolytic can, seen from above: sleeve, vent, minus stripe
                dia = re.search(r"_D([\d.]+)mm", fp.get("lib", ""))   # the footprint says how big the can is
                r = (float(dia.group(1)) / 2 if dia else min(max(dist * 1.0, 2.5), 6.5)) * scale
                sleeve = SLEEVES[sum(map(ord, fp["ref"])) % len(SLEEVES)]   # black, navy or green, like real boards
                p.setPen(QPen(QColor(12, 12, 14), 1))
                p.setBrush(sleeve)
                p.drawEllipse(QPointF(0, 0), r, r)
                p.setPen(Qt.PenStyle.NoPen)         # the minus stripe down the sleeve, on the side of pin 2
                p.setBrush(QColor(170, 170, 178) if sleeve.lightness() < 60 else QColor(220, 220, 225))
                p.drawPie(QRectF(-r, -r, 2 * r, 2 * r), 150 * 16, 60 * 16)
                top = r * 0.80                      # the aluminium top with its pressure vent
                g = QRadialGradient(QPointF(-top * 0.35, -top * 0.35), top * 1.5)
                g.setColorAt(0, QColor(236, 236, 240))
                g.setColorAt(1, QColor(150, 152, 160))
                p.setBrush(g)
                p.drawEllipse(QPointF(0, 0), top, top)
                p.setPen(QPen(QColor(110, 112, 120), max(0.8, 0.22 * scale)))
                p.drawLine(QPointF(-top * 0.55, 0), QPointF(top * 0.55, 0))
                p.drawLine(QPointF(0, -top * 0.55), QPointF(0, top * 0.55))
                box = QRectF(-r, -r, 2 * r, 2 * r)
            elif uf >= 0.05:                        # 0.1 uF and up: blue box
                bl, bw = max(L * 1.1, 4.5 * scale), max(2.5, 2.6 * scale)
                if bl < L:
                    p.setPen(QPen(SILVER, max(0.8, 0.5 * scale)))
                    p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(40, 90, 190))
                box = QRectF(-bl / 2, -bw / 2, bl, bw)
                p.drawRoundedRect(box, bw / 3, bw / 3)
            else:                                   # small ceramic disc
                bl = min(L + 0.8 * scale, 5.0 * scale)   # a disc standing on its legs: seen edge-on from above
                bw = max(2.0, 1.4 * scale)
                p.setPen(QPen(SILVER, max(0.8, 0.45 * scale)))   # the legs, out to the holes
                p.drawLine(QPointF(-L / 2, 0), QPointF(L / 2, 0))
                p.setPen(Qt.PenStyle.NoPen)
                g = QLinearGradient(0, -bw / 2, 0, bw / 2)
                g.setColorAt(0, QColor(222, 140, 60))
                g.setColorAt(1, QColor(170, 92, 30))
                p.setBrush(g)
                box = QRectF(-bl / 2, -bw / 2, bl, bw)
                p.drawRoundedRect(box, bw / 2, bw / 2)
        elif k == "Y":                              # watch crystal: a small silver can
            bl, bw = L * 1.2, max(2.0, 2.0 * scale)
            g = QLinearGradient(0, -bw / 2, 0, bw / 2)
            g.setColorAt(0, QColor(230, 230, 235))
            g.setColorAt(1, QColor(150, 150, 158))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            box = QRectF(-bl / 2, -bw / 2, bl, bw)
            p.drawRoundedRect(box, bw / 2, bw / 2)
        elif k == "BT":                             # barrel battery
            bl, bw = L * 1.1, max(4.0, 7.0 * scale)
            p.setPen(QPen(QColor(10, 30, 80), 1))
            p.setBrush(QColor(30, 70, 170))
            box = QRectF(-bl / 2, -bw / 2, bl, bw)
            p.drawRoundedRect(box, bw / 2, bw / 2)
            if abs(ang) > 90:                       # keep the print the right way up
                p.rotate(180)
            _text(p, box, "Ni-Cd 3.6V", bw * 0.35, QColor(230, 230, 230))
        else:                                       # fuse and the like: a small cream block
            bl, bw = L * 0.6, max(2.0, 2.2 * scale)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(200, 190, 160))
            box = QRectF(-bl / 2, -bw / 2, bl, bw)
            p.drawRect(box)
        p.restore()
        return QRectF(T(min(xs), min(ys)), T(max(xs), max(ys))).adjusted(-3, -3, 3, 3)
    if k in ("VC", "VR"):                           # trimmer: a small round body with an adjusting slot
        cx, cy = sum(xs) / n, sum(ys) / n
        c = T(cx, cy)
        r = max(2.6, min(4.0, max(max(xs) - min(xs), max(ys) - min(ys)) * 0.55)) * scale
        p.setPen(QPen(QColor(20, 20, 20), 1))
        p.setBrush(QColor(40, 80, 170) if k == "VR" else QColor(236, 236, 228))
        if k == "VR":
            p.drawRoundedRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), r * 0.15, r * 0.15)
        p.setBrush(QColor(200, 160, 60) if k == "VR" else QColor(214, 70, 50))
        p.drawEllipse(c, r * 0.62, r * 0.62)
        p.setPen(QPen(QColor(30, 30, 30), max(1.0, r * 0.14)))
        p.drawLine(QPointF(c.x() - r * 0.45, c.y()), QPointF(c.x() + r * 0.45, c.y()))
        p.restore()
        return QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
    if (k == "Y" and n == 3) or (k == "BT" and n in (3, 4)):   # watch crystal on three pins, a battery on 3 or 4
        cx, cy = sum(xs) / n, sum(ys) / n
        c = T(cx, cy)
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        horiz = max(xs) - min(xs) >= max(ys) - min(ys)
        L, W = (span + 2.5) * scale, (2.2 if k == "Y" else 6.0) * scale
        r = QRectF(c.x() - L / 2, c.y() - W / 2, L, W) if horiz else QRectF(c.x() - W / 2, c.y() - L / 2, W, L)
        g = QLinearGradient(r.topLeft(), r.bottomLeft() if horiz else r.topRight())
        g.setColorAt(0, QColor(230, 230, 235) if k == "Y" else QColor(70, 110, 200))
        g.setColorAt(1, QColor(150, 150, 158) if k == "Y" else QColor(25, 50, 120))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, min(L, W) / 2, min(L, W) / 2)
        if k == "BT":
            _text(p, r, "Varta 3.6V", min(L, W) * 0.35, QColor(235, 235, 235))
        p.restore()
        return r
    lib = fp.get("lib", "").upper()
    if "TO-220" in lib or "TO220" in lib:           # TO-220: black body, its metal tab and screw hole behind
        cx, cy = sum(xs) / n, sum(ys) / n
        a = math.degrees(math.atan2(ys[-1] - ys[0], xs[-1] - xs[0]))
        p.translate(T(cx, cy))
        p.rotate(a)
        w, d = 10.2 * scale, 4.6 * scale
        g = QLinearGradient(0, -d * 2.4, 0, -d)
        g.setColorAt(0, QColor(230, 230, 235))
        g.setColorAt(1, QColor(160, 162, 170))
        p.setPen(QPen(QColor(110, 110, 115), 1))
        p.setBrush(g)
        p.drawRect(QRectF(-w / 2, -d * 2.6, w, d * 1.7))   # the tab
        p.setBrush(QColor(30, 30, 32))
        p.drawEllipse(QPointF(0, -d * 1.9), 1.8 * scale, 1.8 * scale)
        p.setBrush(QColor(30, 30, 33))
        p.drawRect(QRectF(-w / 2, -d * 0.95, w, d))      # the body over the legs
        _text(p, QRectF(-w / 2, -d * 0.95, w, d), v.split(" ")[0][:9], d * 0.32, QColor(215, 215, 210))
        p.restore()
        return QRectF(T(min(xs), min(ys)), T(max(xs), max(ys))).adjusted(-6 * scale, -6 * scale, 6 * scale, 6 * scale)
    emi_lib = re.search(r"(^|[:_ ])EMI", lib) is not None   # an EMI footprint (not "RAEMIXX500:...")
    if (k in ("E", "EMI", "FL") or emi_lib) and n in (3, 4) and not all(q["kind"] == "smd" for q in pads):
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)   # three-terminal EMI filter: a flat ceramic body on its legs
        horiz = x1 - x0 >= y1 - y0
        r = QRectF(T(x0 - 0.9, y0 - 1.0), T(x1 + 0.9, y1 + 1.0)) if horiz else QRectF(T(x0 - 1.0, y0 - 0.9), T(x1 + 1.0, y1 + 0.9))
        g = QLinearGradient(r.topLeft(), r.bottomLeft() if horiz else r.topRight())
        g.setColorAt(0, QColor(150, 102, 56))
        g.setColorAt(1, QColor(98, 62, 30))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, min(r.width(), r.height()) * 0.35, min(r.width(), r.height()) * 0.35)
        if max(r.width(), r.height()) > 30:
            _text(p, r, v.split(" ")[0][:6], min(r.width(), r.height()) * 0.55, QColor(235, 220, 190))
        p.restore()
        return r
    if k == "Q" or (k == "U" and n == 3):           # TO-92: a black D seen from above
        cx, cy = sum(xs) / n, sum(ys) / n
        c = T(cx, cy)
        a = math.degrees(math.atan2(ys[-1] - ys[0], xs[-1] - xs[0]))
        p.translate(c)
        p.rotate(a)
        r = 2.4 * scale
        p.setPen(Qt.PenStyle.NoPen)
        g = QLinearGradient(0, -r, 0, r * 0.3)
        g.setColorAt(0, QColor(48, 48, 52))
        g.setColorAt(1, QColor(22, 22, 24))
        p.setBrush(g)
        p.drawChord(QRectF(-r, -r * 0.9, 2 * r, 2 * r), 0, 180 * 16)   # the round back
        p.setBrush(QColor(36, 36, 40))
        p.drawRect(QRectF(-r, r * 0.05, 2 * r, r * 0.3))                # the flat face, where the type is printed
        if r > 9:
            _text(p, QRectF(-r, -r * 0.55, 2 * r, r * 0.6), v.split(" ")[0][:7], r * 0.32, QColor(200, 200, 196))
        p.restore()
        return QRectF(T(min(xs), min(ys)), T(max(xs), max(ys))).adjusted(-r, -r, r, r)
    if k in ("RP", "RPF", "RN"):                    # SIP resistor pack: a black moulded slab standing on its legs,
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)   # the part code printed along its face, a dot at pin 1
        horiz = x1 - x0 >= y1 - y0
        length = (x1 - x0 if horiz else y1 - y0) + 2.0
        c = T((x0 + x1) / 2, (y0 + y1) / 2)
        first = next((q for q in fp["pads"] if str(q.get("num", q.get("name", ""))) == "1"), fp["pads"][0])
        start = (first["x"] < (x0 + x1) / 2) if horiz else (first["y"] < (y0 + y1) / 2)
        L, W = length * scale, 2.5 * scale          # 2.5 mm thick, 2 mm past the end pins
        p.translate(c)
        p.rotate(0 if horiz else 90)
        if (T(1, 0).x() < T(0, 0).x()) if horiz else False:
            start = not start
        p.setPen(QPen(QColor(205, 205, 210), max(1.0, 0.45 * scale)))   # the legs, showing below the body
        pitch = (length - 2.0) / max(1, n - 1)
        for i in range(n):
            x = (-(length - 2.0) / 2 + i * pitch) * scale
            p.drawLine(QPointF(x, W * 0.5), QPointF(x, W * 0.5 + 0.6 * scale))
        body = QRectF(-L / 2, -W / 2, L, W)
        g = QLinearGradient(0, -W / 2, 0, W / 2)
        g.setColorAt(0, QColor(70, 70, 76))
        g.setColorAt(0.35, QColor(34, 34, 38))
        g.setColorAt(1, QColor(18, 18, 20))
        p.setPen(QPen(QColor(10, 10, 12), 1))
        p.setBrush(g)
        p.drawRoundedRect(body, 0.5 * scale, 0.5 * scale)
        dot = QPointF((-L / 2 + 1.0 * scale) if start else (L / 2 - 1.0 * scale), 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(225, 225, 220))
        p.drawEllipse(dot, 0.35 * scale, 0.35 * scale)
        if W > 7:                                   # Bourns style: 46nnX-1tt-vvv (pins, bussed 101 or isolated 102, value)
            code = smd_code(v.split(" ")[0])
            text = f"46{n:02d}X-{'102' if 'isolated' in v else '101'}-{code}" if code else v.split(" ")[0]
            _text(p, QRectF(-L / 2 + 1.8 * scale, -W / 2, L - 3.6 * scale, W), text, W * 0.5, QColor(215, 215, 210))
        p.restore()
        return QRectF(c.x() - L / 2, c.y() - L / 2, L, L)
    if n == 4 and (k == "X" or any(w in v.upper() for w in ("MHZ", "OSC", "OSCILLATOR", "CX0", "CXO", "CO1100"))) and k not in ("CN", "J"):   # oscillator: a metal can
        r = QRectF(T(min(xs) - 1.5, min(ys) - 1.5), T(max(xs) + 1.5, max(ys) + 1.5))
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(235, 235, 240))
        g.setColorAt(1, QColor(140, 140, 148))
        p.setPen(QPen(QColor(110, 110, 115), 1))
        p.setBrush(g)
        p.drawRoundedRect(r, 3, 3)
        _text(p, r, v.split(" ")[0], max(6, r.height() * 0.18), QColor(40, 40, 40))
        p.restore()
        return r
    if k in ("CN", "J", "X") and n == 3 and ("RCA" in v.upper() or "RCA" in lib or "PJRAN" in lib
                                            or any(w in v.upper() for w in ("AUDIO", "COMPOSITE", "LEFT", "RIGHT"))):
        cx, cy = sum(xs) / n, sum(ys) / n           # RCA (phono) jack seen from above: its coloured housing,
        name = v.upper()                            # the metal barrel pointing out over the board's edge
        if not any(w in name for w in ("LEFT", "RIGHT", "COMPOSITE")):   # a plain "RCA": its signal decides
            nets = fp.get("_nets", "")
            commodore = {"CN3": " RIGHT", "CN4": " LEFT", "CN10": " COMPOSITE"}   # Commodore's references on the A500 / A600
            name += commodore[fp["ref"]] if fp["ref"] in commodore else " LEFT" if any(w in nets for w in ("LEFT", "LAUD", "AUDL", "AUD_L", "L_OUT", "LOUT")) else \
                    " RIGHT" if any(w in nets for w in ("RIGHT", "RAUD", "AUDR", "AUD_R", "R_OUT", "ROUT")) else " COMPOSITE"
        colour = QColor(196, 32, 32) if "RIGHT" in name else QColor(236, 236, 230) if "LEFT" in name else QColor(240, 196, 30)
        bx0, by0, bx1, by1 = fp.get("_box", (cx - 50, cy - 50, cx + 50, cy + 50))
        edge = min((cy - by0, "up"), (by1 - cy, "down"), (cx - bx0, "left"), (bx1 - cx, "right"))[1]
        ang = {"up": -90, "down": 90, "left": 180, "right": 0}[edge]
        c = T(cx, cy)
        if T(1, 0).x() < T(0, 0).x():               # the board turned over: left and right swap
            ang = 180 - ang
        p.translate(c)
        p.rotate(ang)
        hw, hl = 10.5 * scale, 12.0 * scale         # housing: 10.5 wide, 12 deep
        body = QRectF(-hl * 0.55, -hw / 2, hl, hw)
        g = QLinearGradient(0, -hw / 2, 0, hw / 2)
        g.setColorAt(0, colour.lighter(115))
        g.setColorAt(1, colour.darker(135))
        p.setPen(QPen(colour.darker(170), 1))
        p.setBrush(g)
        p.drawRoundedRect(body, 1.0 * scale, 1.0 * scale)
        barrel = QRectF(body.right(), -4.2 * scale, 8.5 * scale, 8.4 * scale)   # the plated barrel
        g2 = QLinearGradient(0, barrel.top(), 0, barrel.bottom())
        g2.setColorAt(0, QColor(150, 150, 156))
        g2.setColorAt(0.45, QColor(238, 238, 242))
        g2.setColorAt(1, QColor(120, 120, 126))
        p.setBrush(g2)
        p.setPen(QPen(QColor(90, 90, 96), 1))
        p.drawRoundedRect(barrel, 1.2 * scale, 1.2 * scale)
        p.setPen(QPen(QColor(110, 110, 116), max(1.0, 0.3 * scale)))
        for i in range(1, 4):                       # the split ring of the barrel
            x = barrel.left() + barrel.width() * i / 4
            p.drawLine(QPointF(x, barrel.top() + 1), QPointF(x, barrel.bottom() - 1))
        if hw > 36:
            p.rotate(-ang if abs(ang) == 180 else 0)
            _text(p, body if abs(ang) != 180 else QRectF(-body.right(), -hw / 2, hl, hw), v[:10], hw * 0.16,
                  QColor(40, 40, 40) if "LEFT" in name or "RIGHT" not in name else QColor(245, 245, 245))
        p.restore()
        return QRectF(c.x() - 2 * hl, c.y() - 2 * hl, 4 * hl, 4 * hl)
    if k in ("CN", "J", "P", "JP", "SW"):            # connectors and headers: black plastic over the pins
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        r = QRectF(T(x0 - 1.4, y0 - 1.4), T(x1 + 1.4, y1 + 1.4))
        dsub = v.upper().startswith("DB")
        if n == 2 and "Jumper" in v:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(30, 30, 30))
            p.drawRect(r)
            if "Bridged" in v:
                p.setBrush(QColor(30, 60, 160))
                p.drawRect(r.adjusted(1, 1, -1, -1))
        else:
            p.setPen(QPen(QColor(10, 10, 10), 1))
            p.setBrush(QColor(150, 150, 158) if dsub else QColor(34, 34, 36, 235))
            p.drawRect(r)
            for q in pads:                          # the pin tips show through
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(200, 180, 90))
                p.drawRect(QRectF(T(q["x"], q["y"]) - QPointF(0.4 * scale, 0.4 * scale), T(q["x"], q["y"]) + QPointF(0.4 * scale, 0.4 * scale)))
            if r.height() > 8 and r.width() > 20:
                _text(p, r, v, min(r.height() * 0.45, 3.2 * scale), QColor(60, 60, 60) if dsub else QColor(200, 200, 200))
        p.restore()
        return r
    if (k == "U" or n >= 6) and all(q["kind"] == "smd" for q in pads) and n >= 6:
        p.restore()                                 # a surface-mount chip: body inside its pad rows, legs to the pads
        return smd_chip(p, fp, T, scale, v.split(" ")[0][:12], fp["ref"], glow, selected)
    if n >= 3 and (len({round(x, 1) for x in xs}) == 1 or len({round(y, 1) for y in ys}) == 1) and k not in ("CN", "J", "P", "JP"):
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)   # one row of pins: a SIP module (the Vidiot hybrid)
        horiz = x1 - x0 >= y1 - y0
        depth = 4.5 if k == "HY" else 2.6
        r = QRectF(T(x0 - 1.3, y0 - depth), T(x1 + 1.3, y1 + 1.0)) if horiz else QRectF(T(x0 - depth, y0 - 1.3), T(x1 + 1.0, y1 + 1.3))
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(56, 56, 60))
        g.setColorAt(1, QColor(28, 28, 30))
        p.setPen(QPen(QColor(16, 16, 18), 1))
        p.setBrush(g)
        p.drawRoundedRect(r, 2, 2)
        _text(p, r, v.split(" ")[0], min(r.height(), r.width()) * 0.5, QColor(205, 205, 200))
        p.restore()
        return r
    if k == "U" or n >= 6:                          # any other chip: a DIP (or PLCC) marked with its part number
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        xs2, ys2 = sorted({round(x, 1) for x in xs}), sorted({round(y, 1) for y in ys})
        pin1 = next((q for q in pads if q["num"] == "1"), pads[0])
        if len(xs2) == 2 or len(ys2) == 2:
            lying = (max(xs) - min(xs)) > (max(ys) - min(ys))
            rot = (270 if pin1["y"] > cy else 90) if lying else (180 if pin1["y"] > cy else 0)
            rows = (ys2[-1] - ys2[0]) if lying else (xs2[-1] - xs2[0])
            pkg = f"DIP-{n}@{rows:.2f}"                # 0.3", 0.6" or 0.9" rows, as the board has them
        else:
            pkg, rot = f"PLCC-{n}", 0
        c = T(cx, cy)
        p.restore()
        return packages.draw(p, pkg, c.x(), c.y(), scale, rot, v.split(" ")[0][:10], fp["ref"], glow, selected, own_pads=False)
    p.restore()
    return None
