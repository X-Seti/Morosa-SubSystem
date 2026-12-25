#this belongs in apps/board/kicad.py - Version: 4
# X-Seti - December 24 2026 - Morosa - Read a KiCad board (.kicad_pcb): every trace, via, pad, pour and part.

"""
Reads KiCad 6 to 9 board files into plain Python: nets by number and name, track segments and arcs per
copper layer, vias, footprints (reference, value, position, rotation, side) with their pads in board
coordinates, filled copper zones (ground and power planes) and the board outline. Millimetres,
y downwards, as KiCad keeps them. Nothing here draws; apps/gui/board_view.py does.
"""

##Methods list -
# parse_sexp
# load
# merge_pads
# _rot

import math
import re

_TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def parse_sexp(text: str):  #vers 1
    """S-expression text to nested lists of strings (quotes removed)."""
    stack, cur = [], []
    for m in _TOKEN.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        elif t[0] == '"':
            cur.append(t[1:-1].replace('\\"', '"'))
        else:
            cur.append(t)
    return cur[0] if cur else []


def _rot(x: float, y: float, deg: float):  #vers 1
    """Rotate a footprint-local point the way KiCad does (anticlockwise on screen, y down)."""
    a = math.radians(-deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def _get(node, key):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def _all(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def _xy(node):
    return float(node[1]), float(node[2])


def load(path: str) -> dict:  #vers 1
    """The board: {'nets', 'tracks', 'arcs', 'vias', 'footprints', 'zones', 'outline', 'layers', 'box'}."""
    if str(path).endswith(".gz"):
        import gzip
        text = gzip.open(path, "rt", encoding="utf-8", errors="replace").read()
    else:
        text = open(path, encoding="utf-8", errors="replace").read()
    root = parse_sexp(text)
    b = {"nets": {}, "tracks": [], "arcs": [], "vias": [], "footprints": [], "zones": [], "outline": [], "layers": []}
    layers = _get(root, "layers")
    if layers:
        b["layers"] = [l[1] for l in layers[1:] if isinstance(l, list) and len(l) > 2 and l[2] in ("signal", "power", "mixed")]
    for n in _all(root, "net"):
        b["nets"][int(n[1])] = n[2] if len(n) > 2 else ""

    def net_of(node):
        n = _get(node, "net")
        if not n:
            return 0
        try:
            return int(n[1])
        except ValueError:                          # KiCad 9 can name the net instead
            return next((k for k, v in b["nets"].items() if v == n[1]), 0)

    for s in _all(root, "segment"):
        b["tracks"].append((_xy(_get(s, "start")), _xy(_get(s, "end")), float(_get(s, "width")[1]),
                            _get(s, "layer")[1], net_of(s)))
    for s in _all(root, "arc"):
        b["arcs"].append((_xy(_get(s, "start")), _xy(_get(s, "mid")), _xy(_get(s, "end")), float(_get(s, "width")[1]),
                          _get(s, "layer")[1], net_of(s)))
    for v in _all(root, "via"):
        drill = _get(v, "drill")
        b["vias"].append((_xy(_get(v, "at")), float(_get(v, "size")[1]), float(drill[1]) if drill else 0.3, net_of(v)))
    for z in _all(root, "zone"):
        layer = _get(z, "layer")
        for fp in _all(z, "filled_polygon"):
            lay = _get(fp, "layer")
            pts = [(float(p[1]), float(p[2])) for p in (_get(fp, "pts") or [])[1:] if isinstance(p, list) and p[0] == "xy"]
            if pts:
                b["zones"].append(((lay or layer or ["", "F.Cu"])[1], net_of(z), pts))
    for g in root:                                  # board outline: lines, arcs and rectangles on Edge.Cuts
        if isinstance(g, list) and g and g[0] in ("gr_line", "gr_rect", "gr_arc") and (_get(g, "layer") or [0, ""])[1] == "Edge.Cuts":
            s, e = _xy(_get(g, "start")), _xy(_get(g, "end"))
            if g[0] == "gr_rect":
                b["outline"] += [(s, (e[0], s[1])), ((e[0], s[1]), e), (e, (s[0], e[1])), ((s[0], e[1]), s)]
            else:
                b["outline"].append((s, e))
    for f in _all(root, "footprint") + _all(root, "module"):
        at = _get(f, "at")
        fx, fy = _xy(at)
        frot = float(at[3]) if len(at) > 3 else 0.0
        side = _get(f, "layer")[1]
        ref = val = ""
        for t in _all(f, "fp_text"):
            if t[1] == "reference":
                ref = t[2]
            elif t[1] == "value":
                val = t[2]
        for prop in _all(f, "property"):            # KiCad 8 and later
            if prop[1] == "Reference":
                ref = prop[2]
            elif prop[1] == "Value":
                val = prop[2]
        pads, silk = [], []
        for p in _all(f, "pad"):
            pat = _get(p, "at")
            px, py = _xy(pat)
            prot = float(pat[3]) if len(pat) > 3 else frot
            dx, dy = _rot(px, py, frot)
            size = _get(p, "size")
            drill = _get(p, "drill")
            lay = _get(p, "layers")
            pads.append({"num": p[1], "kind": p[2], "shape": p[3], "x": fx + dx, "y": fy + dy,
                         "w": float(size[1]), "h": float(size[2]), "rot": prot,
                         "drill": float(drill[1]) if drill and len(drill) > 1 and drill[1] != "oval" else (float(drill[2]) if drill and len(drill) > 2 else 0.0),
                         "layers": lay[1:] if lay else [], "net": net_of(p)})
        for ln in _all(f, "fp_line"):
            lay = (_get(ln, "layer") or [0, ""])[1]
            if lay.endswith("SilkS"):
                (x0, y0), (x1, y1) = _xy(_get(ln, "start")), _xy(_get(ln, "end"))
                a, c = _rot(x0, y0, frot), _rot(x1, y1, frot)
                silk.append(((fx + a[0], fy + a[1]), (fx + c[0], fy + c[1]), lay))
        b["footprints"].append({"lib": f[1] if len(f) > 1 and isinstance(f[1], str) else "", "ref": ref, "value": val, "x": fx, "y": fy, "rot": frot, "side": side, "pads": pads, "silk": silk})
    _size_lost_pads(b)
    xs = [p[0] for seg in b["outline"] for p in seg] or [t[0][0] for t in b["tracks"]]
    ys = [p[1] for seg in b["outline"] for p in seg] or [t[0][1] for t in b["tracks"]]
    b["box"] = (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 100, 100)
    return b


def _size_lost_pads(b: dict) -> None:  #vers 1
    """Pads a conversion left without a size (the A4000's PADS import has 750 of them) get one from their
    spacing: chip resistors and capacitors the usual land (about 1/3 by 0.55 of the pad spacing, so a 1206 is
    1.0 x 1.6 mm), other parts round or square pads 0.6 of the pin pitch."""
    for fp in b["footprints"]:
        lost = [q for q in fp["pads"] if max(q["w"], q["h"]) < 0.05]
        if not lost:
            continue
        pads = fp["pads"]
        if len(pads) == 2:
            a, c = pads
            d = math.hypot(c["x"] - a["x"], c["y"] - a["y"]) or 1.0
            ang = math.degrees(math.atan2(c["y"] - a["y"], c["x"] - a["x"]))
            for q in lost:
                q.update(w=d * 0.34, h=d * 0.56, rot=-ang, shape="rect" if q["kind"] == "smd" else "circle")
                if q["kind"] != "smd":
                    q.update(w=min(d * 0.45, 1.8), h=min(d * 0.45, 1.8), drill=min(d * 0.25, 1.0))
            continue
        for q in lost:
            near = min((math.hypot(o["x"] - q["x"], o["y"] - q["y"]) for o in pads if o is not q), default=2.54)
            size = max(0.3, min(near * 0.6, 1.9))
            if q["kind"] == "smd":
                q.update(w=size, h=size * 1.6, shape="rect")
            else:
                q.update(w=size, h=size, shape="circle", drill=q["drill"] or size * 0.55)


def merge_pads(b: dict, netlist: str = "", parts: str = "") -> dict:  #vers 1
    """Give a board read from KiCad the net names of a PADS netlist (*SIG* NAME then REF.PIN ...) and the
    part names of a PADS schematic export (REF TYPE X Y ...), for boards whose KiCad file lost them."""
    import re
    if netlist:
        names, by_pin, cur = {}, {}, None
        for line in open(netlist, encoding="latin-1", errors="replace"):
            if line.startswith("*SIG*"):
                cur = line.split(None, 1)[1].strip() if len(line.split()) > 1 else None
                if cur and cur not in names:
                    names[cur] = len(b["nets"]) + len(names) + 1
            elif line.startswith("*") and not line.startswith("*SIG"):
                cur = None if line.strip() not in ("*NET*",) else cur
            elif cur:
                for tok in line.split():
                    if "." in tok:
                        by_pin[tuple(tok.rsplit(".", 1))] = names[cur]
        for name, n in names.items():
            b["nets"][n] = name
        for fp in b["footprints"]:
            for pd in fp["pads"]:
                n = by_pin.get((fp["ref"], pd["num"]))
                if n and not pd["net"]:
                    pd["net"] = n
        # tracks and vias take the net of a pad they touch, then of tracks they meet, layer by layer:
        # copper changes layer only through a via or a through-hole pad
        copper = b["layers"] or ["F.Cu", "B.Cu"]
        at = {}
        for fp in b["footprints"]:
            for pd in fp["pads"]:
                if pd["net"]:
                    lays = copper if pd["kind"] == "thru_hole" or "*.Cu" in pd["layers"] else [l for l in pd["layers"] if l.endswith(".Cu")]
                    for l in lays:
                        at[(round(pd["x"], 2), round(pd["y"], 2), l)] = pd["net"]
        tracks = [list(t) for t in b["tracks"]]
        vias = [list(v) for v in b["vias"]]
        for _ in range(80):                         # spread along connected copper until nothing changes
            changed = False
            for t in tracks:
                if not t[4]:
                    for end in (t[0], t[1]):
                        n = at.get((round(end[0], 2), round(end[1], 2), t[3]))
                        if n:
                            t[4] = n
                            changed = True
                            break
                if t[4]:
                    for end in (t[0], t[1]):
                        k = (round(end[0], 2), round(end[1], 2), t[3])
                        if k not in at:
                            at[k] = t[4]
                            changed = True
            for v in vias:
                x, y = round(v[0][0], 2), round(v[0][1], 2)
                if not v[3]:
                    n = next((at[(x, y, l)] for l in copper if (x, y, l) in at), 0)
                    if n:
                        v[3] = n
                        changed = True
                if v[3]:
                    for l in copper:
                        if (x, y, l) not in at:
                            at[(x, y, l)] = v[3]
                            changed = True
            if not changed:
                break
        b["tracks"] = [tuple(t) for t in tracks]
        b["vias"] = [tuple(v) for v in vias]
    if parts:
        types = {}
        for line in open(parts, encoding="latin-1", errors="replace"):
            f = line.split()
            if len(f) >= 4 and re.fullmatch(r"[A-Z]+[0-9]+[A-Z]?", f[0]) and re.fullmatch(r"-?[0-9]+", f[2]) and re.fullmatch(r"-?[0-9]+", f[3]):
                types.setdefault(f[0], f[1])
        for fp in b["footprints"]:
            if fp["ref"] in types and (not fp["value"] or fp["value"].startswith("PACKAGE_")):
                fp["value"] = types[fp["ref"]]
    return b
