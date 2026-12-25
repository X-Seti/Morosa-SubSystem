#this belongs in apps/board/pcb_render.py - Version: 6
# X-Seti - December 24 2026 - Morosa - Paint a KiCad board as it looks: mask, copper, pours, pads, vias, silk, chips.

"""
paint(p, board, scale, ...) draws a board read by apps/board/kicad.py the way a real one looks under
green solder mask: copper shows a lighter green, pads and vias are bare tinned metal, the silkscreen
is white, and the chips Morosa knows sit on their footprints in their own packages (packages.py).
Traces of chosen nets can be lit (a signal being traced, or busy).
"""

##Methods list -
# chip_for
# paint

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF

from apps.board import packages, parts
from apps.board.chips import chip

MASK = QColor(26, 96, 52)                 # solder mask over bare board
COPPER_UNDER = {"F.Cu": QColor(40, 120, 62), "B.Cu": QColor(26, 98, 52),   # copper seen through the mask
                "In1.Cu": QColor(196, 120, 50), "In2.Cu": QColor(150, 90, 200)}   # inner layers, when shown: copper and violet
PAD = QColor(196, 196, 188)               # tinned (HASL) pads
SILK = QColor(235, 238, 230)
LIT = QColor(255, 150, 40)
TRACE = (QColor(255, 150, 40), QColor(60, 220, 255), QColor(255, 80, 200), QColor(140, 255, 80),
         QColor(255, 235, 60), QColor(170, 120, 255))   # traced nets, one colour each, in the order they were picked

# footprint value (upper case, contains) -> chip file
CHIP_BY_VALUE = (("68000", "cpu_68000"), ("68EC020", "cpu_68ec020"), ("68030", "cpu_68030"), ("68040", "cpu_68040"),
                 ("68882", "fpu_68882"), ("68881", "fpu_68882"), ("PAULA", "paula"), ("8364", "paula"), ("ALICE", "alice"),
                 ("8374", "alice"), ("AGNUS", "fat_agnus"), ("LISA", "lisa"), ("SUPER_DENISE", "super_denise"),
                 ("8373", "super_denise"), ("DENISE", "denise_8362"), ("8362", "denise_8362"), ("8372", "fat_agnus"),
                 ("8375", "fat_agnus"), ("8371", "fat_agnus"), ("8370", "fat_agnus"), ("GARY", "gary"), ("GAYLE", "gayle"),
                 ("BUSTER", "buster"), ("RAMSEY", "ramsey"), ("AKIKO", "akiko"), ("DMAC", "dmac"), ("8520", "cia_a"),
                 ("KICKSTART", "kickstart_rom"), ("27C400", "kickstart_rom"), ("27C220", "kickstart_rom"),
                 ("62402", "kickstart_rom"), ("23C2100", "kickstart_rom"), ("WD33C93", "wd33c93"))


# What a signal carries, by its name: the colours of the Visual-Retro-Emulator pin palette.
SIGNAL_CLASSES = (
    ("Power", "#FF3232", r"^\+|^-(5|12)V|VCC|VDD|^[0-9.]+V(_|$)|^\+?5V|AUD_?PWR|\+AV|-AV|VBAT|^VB$"),
    ("Ground", "#1E1E1E", r"GND|GROUND|VSS|^0V$"),
    ("Reset and interrupts", "#FF6400", r"RST|RESET|_?INT[0-9_]|IPL|IRQ|HLT|HALT|BERR|BEER|_NMI"),
    ("Function codes", "#FF00FF", r"^FC_?[0-2]$"),
    ("Clocks", "#00C800", r"CLK|CCK|^_?7M|7MHZ|28M|14M|CDAC|^E$|ECLK|^C[1-4]$|^_?C[1-4]_|OSC|TBASE|XCLK|^CLOCK"),
    ("Address", "#FF8C00", r"^_?E?A_?[0-9]+$|^RGA_?[0-9]+|^C?MA_?[0-9]+|^DRA_?[0-9]+|ADR_?[0-9]+|^ADDR"),
    ("Data", "#0078FF", r"^_?E?D_?[0-9]+$|^DRD_?[0-9]+|^RD_?[0-9]+$|^P?PD_?[0-9]|DATA|^ID_?[0-9]+$|IDE_D_?[0-9]+"),
    ("Control", "#A020F0", r"^_?AS$|UDS|LDS|R_?W|DTACK|^_?BG|^_?BR$|BGACK|VPA|VMA|^_?CS|_?OE$|_?WE$|RAS|CAS|^_?SEL|"
                           r"ROMEN|_?RD$|_?WR$|CIA|OVR|OVL|_?DBR|_?REGEN|_?RAMEN|_?CDR|_?CDW"),
    ("Video", "#FFFF00", r"RED|GREEN|BLUE|SYNC|VIDEO|COMP|^_?[RGB][0-9]$|VID|PIXEL|^_?ZD$|LACE"),
    ("Audio", "#00FFFF", r"AUD|LEFT|RIGHT|FLT|RAW|^L_|^R_|SOUND"),
    ("Serial", "#FFA500", r"TXD|RXD|_?RTS$|_?CTS$|_?DSR$|_?DTR$|^_?CD$|_?RI$|SERIAL"),
)


def signal_class(name: str):  #vers 1
    """The class (name, colour) a net's name says it carries, or None."""
    import re
    nm = (name or "").rsplit("/", 1)[-1].upper()
    if not nm or nm.startswith("NET-"):
        return None
    for cls in SIGNAL_CLASSES:
        if re.search(cls[2], nm):
            return cls[0], cls[1]
    return None


def net_classes(b: dict) -> dict:  #vers 1
    """{net: (class, colour)} for a board, worked out once."""
    if "_classes" not in b:
        b["_classes"] = {n: c for n, c in ((n, signal_class(name)) for n, name in b["nets"].items()) if c}
    return b["_classes"]


def main_pads(fp: dict) -> dict:  #vers 1
    """A footprint with only the pads its part's legs use: a surface-mount chip whose footprint also has a
    couple of through-hole pads (mounting, test points) keeps its SMD pads."""
    smd = [q for q in fp["pads"] if q["kind"] == "smd"]
    if smd and len(smd) >= 0.8 * len(fp["pads"]) and len(smd) < len(fp["pads"]):
        return dict(fp, pads=smd)
    return fp


def outline_path(b: dict, T) -> QPainterPath:  #vers 1
    """The board's edge as one closed shape: its Edge.Cuts pieces joined end to end (the box if they don't join)."""
    segs = [(a, c) for a, c in b["outline"]]
    key = lambda q: (round(q[0], 1), round(q[1], 1))
    path = QPainterPath()
    while segs:
        a, c = segs.pop(0)
        loop = [a, c]
        while True:
            end = key(loop[-1])
            nxt = next((i for i, (u, v) in enumerate(segs) if key(u) == end or key(v) == end), None)
            if nxt is None:
                break
            u, v = segs.pop(nxt)
            loop.append(v if key(u) == end else u)
            if key(loop[-1]) == key(loop[0]):
                break
        if len(loop) > 3 and key(loop[-1]) == key(loop[0]):
            path.addPolygon(QPolygonF([T(*q) for q in loop]))
    if path.isEmpty():
        x0, y0, x1, y1 = b["box"]
        path.addRect(QRectF(T(x0, y0), T(x1, y1)))
    path.setFillRule(Qt.FillRule.WindingFill)
    return path


def chip_for(value: str):  #vers 1
    """The chip file for a footprint's value, or None."""
    v = value.upper()
    for key, cid in CHIP_BY_VALUE:
        if key in v:
            return cid
    return None


def _package_for(fp) -> str:
    """A package name from a footprint's pads: DIP-n (with its row spacing) for two rows of through-hole
    pads, PLCC-n for four."""
    th = [p for p in fp["pads"] if p["kind"] == "thru_hole"]
    n = len(fp["pads"])
    xs = sorted({round(p["x"], 1) for p in fp["pads"]})
    ys = sorted({round(p["y"], 1) for p in fp["pads"]})
    if th and len(th) == n and (len(xs) == 2 or len(ys) == 2):
        rows = (xs[-1] - xs[0]) if len(xs) == 2 else (ys[-1] - ys[0])
        return f"DIP-{n}@{rows:.2f}"
    if n in (44, 52, 68, 84) and len(xs) > 4 and len(ys) > 4:
        return f"PLCC-{n}"
    return f"DIP-{n}"


def _socket(p: QPainter, fp: dict, T, scale: float) -> None:  #vers 1
    """A through-hole PLCC socket: a plastic frame over its pin rows, a contact slot at each pin."""
    xs, ys = [q["x"] for q in fp["pads"]], [q["y"] for q in fp["pads"]]
    outer = QRectF(T(min(xs) - 1.9, min(ys) - 1.9), T(max(xs) + 1.9, max(ys) + 1.9))
    p.save()
    p.setPen(QPen(QColor(12, 12, 14), 1))
    p.setBrush(QColor(52, 50, 48))
    p.drawRoundedRect(outer, 1.2 * scale, 1.2 * scale)
    p.setPen(Qt.PenStyle.NoPen)
    for q in fp["pads"]:                                # contacts: dark slots with a glint of tin
        c = T(q["x"], q["y"])
        p.setBrush(QColor(22, 22, 24))
        p.drawRect(QRectF(c.x() - 0.55 * scale, c.y() - 0.55 * scale, 1.1 * scale, 1.1 * scale))
        p.setBrush(QColor(180, 170, 130))
        p.drawRect(QRectF(c.x() - 0.2 * scale, c.y() - 0.2 * scale, 0.4 * scale, 0.4 * scale))
    corner = QRectF(outer.left(), outer.top(), 2.6 * scale, 2.6 * scale)  # the keyed corner
    p.setBrush(QColor(70, 68, 64))
    p.drawPolygon(QPolygonF([corner.topLeft(), corner.topRight(), corner.bottomLeft()]))
    p.restore()


def _legs(p: QPainter, fp: dict, body: QRectF, T, scale: float) -> None:  #vers 1
    """Surface-mount legs: from the body's nearest edge out to the middle of each of its pads."""
    p.save()
    for q in fp["pads"]:
        c = T(q["x"], q["y"])
        x = min(max(c.x(), body.left()), body.right())
        y = min(max(c.y(), body.top()), body.bottom())
        dl, dr, dt, db = c.x() - body.left(), body.right() - c.x(), c.y() - body.top(), body.bottom() - c.y()
        side = min((abs(dl), "l"), (abs(dr), "r"), (abs(dt), "t"), (abs(db), "b"))[1] if body.contains(c) else None
        if side is None:
            start = QPointF(x, y)
        else:
            start = {"l": QPointF(body.left(), c.y()), "r": QPointF(body.right(), c.y()),
                     "t": QPointF(c.x(), body.top()), "b": QPointF(c.x(), body.bottom())}[side]
        w = max(1.0, min(q["w"], q["h"]) * 0.6 * scale)
        pen = QPen(QColor(178, 180, 184), w)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawLine(start, c)
    p.restore()


def paint(p: QPainter, b: dict, scale: float, ox: float, oy: float, lit=frozenset(), glow=None,
          show=("B.Cu", "F.Cu"), chips_on=True, sel=None, colours=frozenset(), bottom=False,
          trace=(), origin=None, dim=True) -> dict:  #vers 4
    """Paint the board with its top-left box corner at (ox, oy), scale pixels per mm. lit: net numbers to
    light. glow: {reference: 0..1}. Returns {reference: QRectF} of the chips drawn, for clicks."""
    x0, y0, x1, y1 = b["box"]
    if bottom:                                      # the board turned over: left and right swap, the back faces you
        T = lambda x, y: QPointF(ox + (x1 - x) * scale, oy + (y - y0) * scale)
    else:
        T = lambda x, y: QPointF(ox + (x - x0) * scale, oy + (y - y0) * scale)
    side = "B.Cu" if bottom else "F.Cu"
    near = "B." if bottom else "F."
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    outline = QPainterPath()
    if b["outline"]:
        for (a, c) in b["outline"]:
            outline.moveTo(T(*a))
            outline.lineTo(T(*c))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(MASK)
    edge = outline_path(b, T)
    p.drawPath(edge)                                # the board, cut to its own edge
    for layer in (("F.Cu", "In1.Cu", "In2.Cu", "B.Cu") if bottom else ("B.Cu", "In2.Cu", "In1.Cu", "F.Cu")):   # far layers first
        if layer not in show:
            continue
        col = COPPER_UNDER[layer]
        inner = layer.startswith("In")
        if lit:                                     # a signal is being traced: everything else steps back
            col = QColor(col.red() // 2 + 9, col.green() // 2 + 41, col.blue() // 2 + 22)
        p.setPen(Qt.PenStyle.NoPen)
        for lay, net, pts in b["zones"]:
            if lay != layer:
                continue
            c = LIT if net in lit else col
            p.setBrush(QColor(c.red(), c.green(), c.blue(), 70 if inner else 255 if layer == side else 40))
            p.drawPolygon(QPolygonF([T(*q) for q in pts]))
        for (a, c), net, w in ((t[0:2], t[4], t[2]) for t in b["tracks"] if t[3] == layer and t[4] not in lit):
            pen = QPen(col.lighter(112), max(0.6, w * scale))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(T(*a), T(*c))
        for a, m, c, w, lay, net in b["arcs"]:
            if lay != layer:
                continue
            pen = QPen(LIT if net in lit else col.lighter(112), max(0.6, w * scale))
            p.setPen(pen)
            path = QPainterPath(T(*a))
            path.quadTo(T(2 * m[0] - (a[0] + c[0]) / 2, 2 * m[1] - (a[1] + c[1]) / 2), T(*c))
            p.drawPath(path)
    for t in b["tracks"]:                           # the traced signal, on top and easy to see at any zoom
        if t[4] in lit and (t[3] in show or t[3].startswith("In")):   # a traced signal shows on every layer
            pen = QPen(LIT if t[3] == "F.Cu" else LIT.darker(125), max(2.4, t[2] * scale))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(T(*t[0]), T(*t[1]))
    classes = net_classes(b) if colours else {}
    if classes:                                     # signal colours: over the copper, under the parts
        for t in b["tracks"]:
            c = classes.get(t[4])
            if c and c[0] in colours and t[3] in show:
                col = QColor(c[1])
                col.setAlpha(150 if c[0] != "Ground" else 200)
                pen = QPen(col, max(1.2, t[2] * scale))
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                p.drawLine(T(*t[0]), T(*t[1]))
        for lay, net, pts in b["zones"]:            # planes: a light tint, so the board still shows through
            c = classes.get(net)
            if c and c[0] in colours and lay in show and c[0] != "Ground":   # ground pours cover most of a board: left as they are
                col = QColor(c[1])
                col.setAlpha(45)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawPolygon(QPolygonF([T(*q) for q in pts]))
    p.setPen(Qt.PenStyle.NoPen)
    for fp in b["footprints"]:                       # pads: bare metal
        for pd in fp["pads"]:
            if pd["kind"] == "np_thru_hole":
                continue
            if pd["kind"] == "smd" and not any(l.startswith((near, "*.")) for l in pd["layers"]):
                continue                            # a surface-mount pad on the other side: not seen from here
            c = T(pd["x"], pd["y"])
            w, h = pd["w"] * scale, pd["h"] * scale
            p.setBrush(LIT if pd["net"] in lit else PAD)
            p.save()
            p.translate(c)
            p.rotate(-pd["rot"])
            if pd["shape"] == "circle" or (pd["shape"] == "oval" and abs(w - h) < 0.01):
                p.drawEllipse(QPointF(0, 0), w / 2, h / 2)
            elif pd["shape"] in ("oval", "roundrect"):
                r = min(w, h) / 2 if pd["shape"] == "oval" else min(w, h) * 0.25
                p.drawRoundedRect(QRectF(-w / 2, -h / 2, w, h), r, r)
            else:
                p.drawRect(QRectF(-w / 2, -h / 2, w, h))
            if pd["drill"]:
                p.setBrush(QColor(20, 20, 20))
                p.drawEllipse(QPointF(0, 0), pd["drill"] * scale / 2, pd["drill"] * scale / 2)
            p.restore()
    if classes:                                     # pins: a coloured ring round each pad of a coloured signal
        for fp in b["footprints"]:
            for pd in fp["pads"]:
                c = classes.get(pd["net"])
                if not c or c[0] not in colours:
                    continue
                if pd["kind"] == "smd" and not any(l.startswith((near, "*.")) for l in pd["layers"]):
                    continue
                col = QColor(c[1])
                p.setPen(QPen(col if c[0] != "Ground" else QColor(10, 10, 10), max(1.0, 0.22 * scale)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                m = 0.18 * scale                    # a thin outline just round the pad, in its own shape
                w, h = pd["w"] * scale + 2 * m, pd["h"] * scale + 2 * m
                p.save()
                p.translate(T(pd["x"], pd["y"]))
                p.rotate(-pd["rot"])
                if pd["shape"] == "circle" or (pd["shape"] == "oval" and abs(w - h) < 0.01):
                    p.drawEllipse(QPointF(0, 0), w / 2, h / 2)
                elif pd["shape"] in ("oval", "roundrect"):
                    p.drawRoundedRect(QRectF(-w / 2, -h / 2, w, h), min(w, h) / 2, min(w, h) / 2)
                else:
                    p.drawRect(QRectF(-w / 2, -h / 2, w, h))
                p.restore()
        p.setPen(Qt.PenStyle.NoPen)
    for (at, size, drill, net) in b["vias"]:
        c = T(*at)
        p.setBrush(LIT if net in lit else PAD.darker(115))
        p.drawEllipse(c, size * scale / 2, size * scale / 2)
        p.setBrush(QColor(20, 20, 20))
        p.drawEllipse(c, drill * scale / 2, drill * scale / 2)
    p.setPen(QPen(SILK, max(0.6, 0.15 * scale)))
    for fp in b["footprints"]:
        if fp["side"] != side:
            continue
        for a, c, lay in fp["silk"]:
            if lay == near + "SilkS":
                p.drawLine(T(*a), T(*c))
    p.setPen(QPen(QColor(10, 40, 20), 2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(outline)
    boxes = {}
    for fp in b["footprints"]:                       # every other part: logic, resistors, capacitors ...
        if fp["side"] != side or (chips_on and chip_for(fp["value"])):
            continue
        fp = dict(main_pads(fp), _box=b["box"],     # the part knows where the board's edges are (jacks face out)
                  _nets=" ".join(b["nets"].get(q["net"], "") for q in fp["pads"]).upper())   # and what its pins carry
        r = parts.paint_part(p, fp, T, scale, (glow or {}).get(fp["ref"], 0.0), fp["ref"] == sel)
        if r is not None:
            boxes[fp["ref"]] = r
    if chips_on:                                    # the chips Morosa knows, in their packages
        for fp in b["footprints"]:
            cid = chip_for(fp["value"])
            if not cid or fp["side"] != side:
                continue
            fp = main_pads(fp)
            if cid == "cia_a":                      # which CIA: CIA-B sits on the high data byte (D8-D15)
                d0 = next((pd for pd in fp["pads"] if pd["num"] == "33"), None)
                if d0 and b["nets"].get(d0["net"], "").lstrip("/").upper() in ("D8", "D08"):
                    cid = "cia_b"
            info = chip(cid).CHIP
            pkg = _package_for(fp)
            if not pkg.startswith(("DIP", "PLCC")):
                pkg = info["package"]
            xs = [pd["x"] for pd in fp["pads"]]
            ys = [pd["y"] for pd in fp["pads"]]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            pin1 = next((pd for pd in fp["pads"] if pd["num"] == "1"), None)
            rot = 0
            if pkg.startswith("DIP") and pin1:      # pin 1 decides which way the chip faces
                spread_x = max(xs) - min(xs)
                spread_y = max(ys) - min(ys)
                if spread_x > spread_y:             # lying down (turned over, the ends swap)
                    rot = (270 if pin1["y"] > cy else 90) if not bottom else (90 if pin1["y"] > cy else 270)
                else:
                    rot = 180 if pin1["y"] > cy else 0
            elif pin1:
                ang = math.degrees(math.atan2(pin1["y"] - cy, (cx - pin1["x"]) if bottom else (pin1["x"] - cx)))
                rot = (round((ang + 90) / 90) * 90) % 360
            c = T(cx, cy)
            smd = all(pd["kind"] == "smd" for pd in fp["pads"])
            if not smd and not pkg.startswith(("DIP", "PGA")):
                _socket(p, fp, T, scale)                # a through-hole socket: the chip sits in its frame
            if smd:                                     # surface mount: body inside its pads, every leg to its pad
                boxes[fp["ref"]] = parts.smd_chip(p, fp, T, scale, info["name"], fp["ref"],
                                                  (glow or {}).get(fp["ref"], 0.0), fp["ref"] == sel)
            else:
                boxes[fp["ref"]] = packages.draw(p, pkg, c.x(), c.y(), scale, rot, info["name"], fp["ref"],
                                                 (glow or {}).get(fp["ref"], 0.0), fp["ref"] == sel, own_pads=False)
    if trace:
        trace_overlay(p, b, T, scale, trace, show, origin, near, dim, edge)
    return boxes


def trace_overlay(p, b, T, scale, trace, show, origin, near, dim, edge) -> None:  #vers 1
    """Trace mode: the rest of the board steps back under a dark wash, and each traced net is drawn over
    everything, parts included: its tracks on every copper layer (bottom ones dashed), its vias, and a ring
    on every pin it reaches, labelled with the part and pin. The pin it was traced from gets a double ring."""
    if dim:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 150))
        p.drawPath(edge)
    colour = {net: TRACE[i % len(TRACE)] for i, net in enumerate(trace)}
    far = "B.Cu" if near == "F." else "F.Cu"
    for halo in (True, False):                      # a dark edge first, so the line reads over any colour
        for (a, c, w, lay, net) in b["tracks"]:
            if net not in colour or not (lay in show or lay.startswith("In")):
                continue
            col = QColor(10, 10, 12, 200) if halo else colour[net]
            pen = QPen(col, max(2.2, w * scale) + (2.5 if halo else 0))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            if not halo and lay != near + "Cu":     # under the board, or inside it: dashed
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(T(*a), T(*c))
        for a, m, c, w, lay, net in b["arcs"]:
            if net not in colour or not (lay in show or lay.startswith("In")):
                continue
            p.setPen(QPen(QColor(10, 10, 12, 200) if halo else colour[net], max(2.2, w * scale) + (2.5 if halo else 0)))
            path = QPainterPath(T(*a))
            path.quadTo(T(2 * m[0] - (a[0] + c[0]) / 2, 2 * m[1] - (a[1] + c[1]) / 2), T(*c))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
    for lay, net, pts in b["zones"]:                # a plane carrying the net: its outline
        if net in colour and lay in show:
            p.setPen(QPen(colour[net], max(1.5, 0.3 * scale), Qt.PenStyle.DotLine))
            p.setBrush(QColor(colour[net].red(), colour[net].green(), colour[net].blue(), 30))
            p.drawPolygon(QPolygonF([T(*q) for q in pts]))
    for (at, size, drill, net) in b["vias"]:        # vias: where the signal changes layer
        if net in colour:
            c = T(*at)
            p.setPen(QPen(QColor(10, 10, 12), 1.5))
            p.setBrush(colour[net])
            p.drawEllipse(c, max(3.0, size * scale / 2), max(3.0, size * scale / 2))
            p.setBrush(QColor(20, 20, 20))
            p.drawEllipse(c, max(1.2, drill * scale / 2), max(1.2, drill * scale / 2))
    f = QFont("sans-serif")
    f.setPixelSize(max(9, min(16, int(1.3 * scale))))
    for fp in b["footprints"]:                       # every pin on the net: a ring, and who it is
        for pd in fp["pads"]:
            col = colour.get(pd["net"])
            if col is None:
                continue
            c = T(pd["x"], pd["y"])
            r = max(4.0, max(pd["w"], pd["h"]) * scale * 0.7)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(10, 10, 12), 4))
            p.drawEllipse(c, r, r)
            p.setPen(QPen(col, 2.2))
            p.drawEllipse(c, r, r)
            if origin and (fp["ref"], pd["num"]) == tuple(origin):
                p.setPen(QPen(QColor(255, 255, 255), 2))
                p.drawEllipse(c, r + 4, r + 4)
            if scale >= 2.5:
                text = f"{fp['ref']}.{pd['num']}"
                w = QFontMetricsF(f).horizontalAdvance(text) + 6
                box = QRectF(c.x() + r + 2, c.y() - f.pixelSize() * 0.75, w, f.pixelSize() * 1.5)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(10, 10, 12, 210))
                p.drawRoundedRect(box, 3, 3)
                packages.vector_text(p, box, text, f, col)
