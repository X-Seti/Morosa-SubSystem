#this belongs in apps/methods/debugdump.py - Version: 8
# X-Seti - November 23 2026 - Morosa - Display State Dump.

"""
Morosa Debugdump - writes cpu registers, display registers, sprite state and the active copper list to a text file.
"""

##Methods list -
# _scalars
# _copper_list
# _trace_lines
# chip_picture
# dump_text
# next_name

from pathlib import Path


def next_name(folder: Path) -> str:  #vers 1
    """Next free dumpNN stem in folder."""
    folder.mkdir(exist_ok=True)
    n = 1
    while (folder / f"dump{n:02d}.txt").exists() or (folder / f"dump{n:02d}.png").exists():
        n += 1
    return f"dump{n:02d}"


def _scalars(obj) -> list:  #vers 1
    """name = value for every int, bool or small list attribute."""
    out = []
    for k in sorted(vars(obj)):
        v = getattr(obj, k)
        if isinstance(v, bool):
            out.append(f"  {k} = {v}")
        elif isinstance(v, int):
            out.append(f"  {k} = {v:#x}")
        elif isinstance(v, (list, tuple)) and len(v) <= 16 and all(isinstance(x, int) for x in v):
            out.append(f"  {k} = [{', '.join(f'{x:#x}' for x in v)}]")
    return out


def _copper_list(agnus, start: int, limit: int = 600) -> list:  #vers 1
    """Decode MOVE, WAIT and SKIP words from start until the end marker."""
    out = []
    a = start
    for _ in range(limit):
        w1, w2 = agnus.read16(a), agnus.read16(a + 2)
        if w1 & 1:
            kind = "SKIP" if w2 & 1 else "WAIT"
            out.append(f"  {a:06X}: {kind} v={w1 >> 8:02X} h={w1 & 0xFE:02X} mask={w2:04X}")
        else:
            out.append(f"  {a:06X}: MOVE {w1 & 0x1FE:03X} <- {w2:04X}")
        if w1 == 0xFFFF and w2 == 0xFFFE:
            break
        a += 4
    return out


def chip_picture(m):  #vers 1
    """Bitplanes decoded straight from chip RAM: (width, height, BGRA bytes) or None."""
    import numpy as np
    a, d = m.agnus, m.agnus.denise
    bpu, rows, n = d.nplanes(), a.nfetch, a.fetch_n
    if not (bpu and rows and n):
        return None
    size, buf = 2 * n, np.frombuffer(a.chip, dtype=np.uint8)
    idx = np.zeros((rows, 16 * n), dtype=np.uint8)
    for i in range(bpu):
        step = size + (a.bpl1mod if i % 2 == 0 else a.bpl2mod)
        start = (a.bplpt[i] & a.mask & ~1) - rows * step
        for r in range(rows):
            o = start + r * step
            if 0 <= o and o + size <= len(buf):
                idx[r] |= np.unpackbits(buf[o:o + size]) << i
    table = np.zeros((256, 4), dtype=np.uint8)
    for k, c in enumerate(d.color):
        table[k] = tuple(d.rgb(c))
    return 16 * n, rows, table[idx].tobytes()


def _trace_lines(m, last: int = 100) -> list:  #vers 3
    """Exec alloc and free calls from the CPU trace, newest last."""
    core = m.cpu.core
    if not hasattr(core, "trace_get"):
        return ["  not built"]
    names = ("AllocMem", "FreeMem", "AllocVec", "FreeVec", "AllocAbs")
    out = []
    for seq, i, d0, d1, a0, a1, ret, res in core.trace_get():
        if i == 1:
            hit = a1 and d0 >= 0x40
        elif i == 3:
            hit = a1 != 0
        else:
            hit = d0 >= 0x40
        if hit:
            out.append(f"  {seq} {names[i]} size {d0:X} flags {d1:X} a1 {a1:08X} ret {ret:08X} result {res:08X}")
    return (out[-last:] if last else out) or ["  none recorded"]


def dump_text(m) -> str:  #vers 9
    """Everything needed to see why a line is drawn wrong."""
    a, d, c = m.agnus, m.agnus.denise, m.agnus.copper
    t = [f"frame {a.frames} vpos {a.vpos} lines {a.lines} lof {a.lof}", "cpu"]
    try:
        from apps.core import musashi_ext as x
        r = m.cpu.core.reg
        t.append(f"  pc {m.cpu.pc:08X} sr {r(x.REG_SR):04X} sp {r(x.REG_SP):08X} stopped {m.cpu.stopped} irq {m.cpu.irq_level}")
        t.append("  d " + " ".join(f"{r(x.REG_D0 + i):08X}" for i in range(8)))
        t.append("  a " + " ".join(f"{r(x.REG_A0 + i):08X}" for i in range(8)))
    except Exception as e:
        t.append(f"  unavailable: {e}")
    t.append("paula")
    t += _scalars(m.paula)
    for n, c2 in (("ciaa", m.ciaa), ("ciab", m.ciab)):
        t.append(n)
        t += _scalars(c2)
    t.append("keyboard")
    t += _scalars(m.keyboard)
    t.append(f"  queued = {len(m.keyboard.queue)}")
    t.append("ports")
    t += _scalars(m.ports)
    t.append(f"  devs = {m.ports.devs}")
    t.append("agnus")
    t += _scalars(a)
    t.append("denise")
    t += _scalars(d)
    t.append("copper")
    t += _scalars(c)
    t.append("blitter")
    t += _scalars(a.blitter)
    t.append("blit log: con0 con1 afwm alwm apt bpt cpt dpt amod bmod cmod dmod w h busy pc")
    for b in list(a.blitter.log)[-64:]:
        t.append("  " + " ".join(f"{x:X}" if i < 8 or i == 15 else str(x) for i, x in enumerate(b)))
    lo = min(a.pt0[i] & a.mask for i in range(max(1, d.nplanes())))
    hi = max(a.pt0[i] & a.mask for i in range(max(1, d.nplanes()))) + max(a.rows0, 1) * abs(2 * a._fetch_n() + a.bpl1mod)
    t.append(f"blits writing screen {lo:06X}-{hi:06X} (dpt, rows, row bytes, dmod, pc)")
    for b in list(a.blitter.log):
        dpt, dmod, w, h = b[7], b[11], b[12], b[13]
        if b[0] & 0x100 and dpt < hi and dpt + h * (2 * w + abs(dmod)) > lo:
            t.append(f"  {' '.join(f'{x:X}' for x in b[:8])} amod {b[8]} bmod {b[9]} cmod {b[10]} dmod {dmod} w {w} h {h} pc {b[15]:08X}")
    t.append("blitter pointer writes: reg value pc (reg 54/56 dpt, 4C/4E bpt, 50/52 apt, 48/4A cpt, 58 size)")
    t += [f"  {o:03X} {v:04X} {pc:08X}" for o, v, pc in a.blitter.plog]
    t.append("exec chip memory calls: seq call size flags a1 caller result")
    t += _trace_lines(m)
    t.append("sprite pointers and state")
    t += [f"  spr{n} ptr {a.sprpt[n]:06X} {a.sprstate[n]} pos {d.spr[n]['pos']:04X} ctl {d.spr[n]['ctl']:04X}" for n in range(8)]
    t.append("bitplane pointers")
    t += [f"  plane{n} {a.bplpt[n]:06X}" for n in range(8)]
    t.append("colours")
    t.append("  " + " ".join(f"{x:06X}" for x in d.color[:256]))
    for name, ptr in (("copper list 1", c.lc1), ("copper list 2", c.lc2)):
        t.append(f"{name} at {ptr:06X}")
        t += _copper_list(a, ptr)
    return "\n".join(t) + "\n"
