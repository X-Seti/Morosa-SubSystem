#this belongs in apps/board/signals.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Live logic levels on a real board's nets, from the running machine.

"""
levels(board, machine) -> {net number: 0 or 1} for the signals Morosa can know while running in fast mode:

  8520 CIAs   by pin: PA0-7 (pins 2-9) and PB0-7 (10-17) as the pins see them (outputs from the port
              register where the direction bit is set, inputs from what drives them), /IRQ (21), /RES (34)
  68000       by pin: A1-A23, D0-D15 and R/W from the CPU's last bus access to the chips (RAM accesses
              run inside the core and are not seen), /IPL0-2 from Paula's level, FC0-2 from the S bit,
              /RESET and /HALT high
  any board   by net name: _IPLn / _CIPLn, _INT2, _INT6, _RST, _HLT, OVL, _LED

Lines that change millions of times a second (the strobes, the clocks) are not shown: in fast mode
there is no single level to show for them. Pin mode will carry those.
"""

##Methods list -
# cia_pins
# cpu_pins
# levels

import re

from apps.board.pcb_render import chip_for

CPU_A = {29 + i: i + 1 for i in range(20)} | {50: 21, 51: 22, 52: 23}        # 68000 DIP-64 pin: address bit
CPU_D = {5 - i: i for i in range(5)} | {64 - i: 5 + i for i in range(11)}     # pins 1-5 D4-D0, 54-64 D15-D5


def cia_pins(c) -> dict:  #vers 1
    """{pin: level} for an 8520."""
    pa = (c.pra & c.ddra) | (c.port_in(0) & ~c.ddra & 0xFF)
    pb = (c.prb & c.ddrb) | (c.port_in(1) & ~c.ddrb & 0xFF)
    out = {2 + i: pa >> i & 1 for i in range(8)}
    out.update({10 + i: pb >> i & 1 for i in range(8)})
    out[21] = 0 if c.irq else 1
    out[34] = 1
    return out


def cpu_pins(m) -> dict:  #vers 1
    """{pin: level} for a 68000 in DIP-64."""
    out = {18: 1, 17: 1}                                                   # /RESET, /HALT
    lv = m.paula.level
    out.update({25: 0 if lv & 1 else 1, 24: 0 if lv & 2 else 1, 23: 0 if lv & 4 else 1})
    last = getattr(m.cpu, "last", None)
    if last:
        a, size, v, wr = last
        for pin, bit in CPU_A.items():
            out[pin] = a >> bit & 1
        if size == 0:                                   # a byte lands on one half of the bus
            v = v << 8 | v
        for pin, bit in CPU_D.items():
            out[pin] = v >> bit & 1
        out[9] = 0 if wr else 1                         # R/W: high reads
    try:
        s = m.cpu.core.reg(17) >> 13 & 1
        out.update({26: s, 27: 0 if s else 1, 28: 1})   # FC2-0: 101 supervisor data, 001 user data
    except Exception:
        pass
    return out


def levels(board: dict, m) -> dict:  #vers 1
    """{net: 0 / 1} for every net Morosa can give a level to now."""
    nets, out = board["nets"], {}
    for fp in board["footprints"]:
        cid = chip_for(fp["value"])
        if cid == "cia_a":
            d8 = any(pd["num"] == "33" and nets.get(pd["net"], "").lstrip("/") == "D8" for pd in fp["pads"])
            pins = cia_pins(m.ciab if d8 else m.ciaa)
        elif cid == "cpu_68000" and len(fp["pads"]) == 64:
            pins = cpu_pins(m)
        else:
            continue
        for pd in fp["pads"]:
            try:
                n = int(pd["num"])
            except ValueError:
                continue
            if n in pins and pd["net"]:
                out[pd["net"]] = pins[n]
    lv = m.paula.level
    for net, name in nets.items():                  # by name, for what the chip pins above don't cover
        if net in out or not name:
            continue
        nm = name.rsplit("/", 1)[-1].upper()
        g = re.fullmatch(r"_C?IPL_?([012])", nm)
        if g:
            out[net] = 0 if lv >> int(g.group(1)) & 1 else 1
        elif nm in ("_INT2", "_INT_2"):
            out[net] = 0 if m.ciaa.irq else 1
        elif nm in ("_INT6", "_INT_6"):
            out[net] = 0 if m.ciab.irq else 1
        elif nm in ("_RST", "_HLT", "_BRST", "_RESET"):
            out[net] = 1
    return out
