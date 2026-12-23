#this belongs in apps/hardware/input.py - Version: 5
# X-Seti - November 17 2026 - Morosa - Morosa Keyboard, Mouse and Joystick.

"""
Morosa Input - Amiga keyboard serial protocol on CIA-A, mouse counters and joystick lines,
and the magic mouse: the Amiga pointer follows the desktop pointer, no capture needed.
"""

##Methods list -
# Keyboard
# Keyboard.cra_write
# Keyboard.line
# Keyboard.press
# Keyboard.release
# MagicMouse
# MagicMouse.__init__
# MagicMouse.frame
# MagicMouse.pointer
# MagicMouse.target
# Ports
# Ports._dat
# Ports.cia_out
# Ports.pad_bits
# Ports._press
# Ports.fire_bits
# Ports._polled
# Ports.joy
# Ports.mouse_button
# Ports.mouse_move
# Ports.read
# Ports.write

from collections import deque


class Keyboard:
    """Sends raw key codes to CIA-A SDR and waits for the software handshake (CRA bit 6 pulse)."""

    def __init__(self, ciaa):  #vers 1
        self.cia = ciaa
        self.queue = deque()
        self.waiting = False
        self.seen_out = False

    def press(self, code: int) -> None:  #vers 1
        self.queue.append(code & 0x7F)

    def release(self, code: int) -> None:  #vers 1
        self.queue.append(code & 0x7F | 0x80)

    def cra_write(self, v: int) -> None:  #vers 1
        """A CRA write with bit 6 set counts as the handshake pulse, even when it ends within one line."""
        if v & 0x40:
            self.seen_out = True

    def line(self) -> None:  #vers 2
        out = bool(self.cia.cra & 0x40)
        if self.waiting:
            if out:
                self.seen_out = True
            elif self.seen_out:
                self.waiting = False
            return
        if self.queue and not out:
            c = self.queue.popleft()
            self.cia.sp_in(~(c << 1 | c >> 7) & 0xFF)
            self.waiting, self.seen_out = True, False


class MagicMouse:
    """Steers the Amiga pointer (sprite 0) to where the desktop pointer is.

    Each frame it compares the pointer sprite's position with the target, both in framebuffer
    pixels (hires columns, 2 rows per line), and feeds mouse counts. It measures how far the
    pointer moved for the counts it sent, so Intuition's mouse speed and acceleration are allowed for.
    """

    LIMIT = 40                                      # counts per frame, at most

    def __init__(self, ports):  #vers 1
        self.ports = ports
        self.goal = None                            # (x, y) framebuffer pixels, None = leave the mouse alone
        self.last = None                            # (sprite x, sprite y, counts x, counts y) of the last frame
        self.gain = [2.0, 2.0]                      # framebuffer pixels per count, measured (1 lowres pixel = 2)

    def target(self, x, y) -> None:  #vers 1
        """Where the pointer should go; None stops steering."""
        self.goal = None if x is None else (float(x), float(y))

    @staticmethod
    def pointer(pos: int, ctl: int, aga: bool = False, left_abs: int = 0x40) -> tuple:  #vers 1
        """Top-left of a sprite in framebuffer pixels from its SPRxPOS / SPRxCTL; None when it is off."""
        if not (pos or ctl):
            return None
        hp = (pos & 0xFF) << 3 | (ctl & 1) << 2
        if aga:
            hp |= (ctl >> 4 & 1) << 1 | (ctl >> 3 & 1)
        vstart = pos >> 8 | (ctl >> 2 & 1) << 8 | ((ctl >> 6 & 1) << 9 if aga else 0)
        return (hp - left_abs * 4) >> 1, 2 * vstart

    def frame(self, sprite) -> None:  #vers 1
        """Once per frame, with the pointer sprite's position (or None when no pointer is shown)."""
        if self.goal is None or sprite is None:
            self.last = None
            return
        sx, sy = sprite
        if self.last is not None:                   # learn how far one count moves the pointer
            lx, ly, cx, cy = self.last
            for i, (moved, sent) in enumerate(((sx - lx, cx), (sy - ly, cy))):
                if abs(sent) >= 2 and moved * sent > 0:
                    seen = min(8.0, max(0.25, moved / sent))
                    self.gain[i] += (seen - self.gain[i]) * 0.3
        out = []
        for i, (now, goal) in enumerate(((sx, self.goal[0]), (sy, self.goal[1]))):
            off = goal - now
            n = 0 if abs(off) < 1 else int(round(off / self.gain[i] * 0.7)) or (1 if off > 0 else -1)
            out.append(max(-self.LIMIT, min(self.LIMIT, n)))
        if out[0] or out[1]:
            self.ports.mouse_move(out[0], out[1])
        self.last = (sx, sy, out[0], out[1])


# CD32 pad buttons in the order the pad shifts them out (shifter 8 down to 2)
PAD_BUTTONS = ("blue", "red", "yellow", "green", "ffw", "rwd", "play")


class Ports:
    """Game port 1 mouse (JOY0DAT), game port 2 joystick (JOY1DAT); buttons reach CIA-A PRA and POTGOR.
    A port can also hold a CD32 pad ("cd32"): red and blue act as fire and fire 2, and when the program
    drives pin 5 low it clocks all seven buttons out on pin 9 with the fire line (CIA-A PRA as output)."""

    def __init__(self):  #vers 3
        self.devs = ["mouse", "joy"]
        self.x = self.y = 0
        self.left = self.right = False
        self.up = self.down = self.jl = self.jr = self.fire = self.fire2 = False
        self.pad = dict.fromkeys(PAD_BUTTONS, False)
        self.potgo = 0
        self.shifter = [8, 8]
        self.clock = [0x40, 0x80]                    # last level of each port's fire line

    def mouse_move(self, dx: int, dy: int) -> None:  #vers 1
        self.x = self.x + dx & 0xFF
        self.y = self.y + dy & 0xFF

    def mouse_button(self, left: bool = None, right: bool = None) -> None:  #vers 2
        for name, v in (("left", left), ("right", right)):
            if v is None:
                continue
            if v:
                setattr(self, name, True)
                setattr(self, "_seen_" + name, False)
            elif getattr(self, "_seen_" + name, True):
                setattr(self, name, False)
            else:
                setattr(self, "_rel_" + name, True)

    def joy(self, up=False, down=False, left=False, right=False, fire=False, fire2=False, **pad) -> None:  #vers 3
        """Joystick directions and buttons; a CD32 pad's other buttons by name (yellow=True ...).
        Red is the fire button and blue the second one."""
        self.up, self.down, self.jl, self.jr, self.fire, self.fire2 = up, down, left, right, fire, fire2
        for k in PAD_BUTTONS:
            self.pad[k] = bool(pad.get(k, False))
        self.pad["red"], self.pad["blue"] = fire, fire2

    def cia_out(self, pra: int, ddra: int) -> None:  #vers 1
        """CIA-A port A written: a falling fire line, driven as an output while pin 5 is low, shifts the pad."""
        for i in (0, 1):
            but = 0x40 << i
            p5dir, p5dat = 0x0200 << (i * 4), 0x0100 << (i * 4)
            if not self.potgo & p5dir or not self.potgo & p5dat:
                if ddra & but and (pra & but) != self.clock[i] and not pra & but:
                    self.shifter[i] = max(0, self.shifter[i] - 1)
            self.clock[i] = pra & but

    def pad_bits(self, potgor: int) -> int:  #vers 1
        """POTGOR as a port with a CD32 pad sees it: pin 9 carries the shifted button."""
        for i in (0, 1):
            if self.devs[i] != "cd32":
                continue
            p9dir, p9dat = 0x0800 << (i * 4), 0x0400 << (i * 4)
            p5dir, p5dat = 0x0200 << (i * 4), 0x0100 << (i * 4)
            potgor = potgor & ~p5dat | self.potgo & p5dat
            if not self.potgo & p9dir:
                potgor |= p9dat
            if not self.potgo & p5dir or (self.potgo & p5dat and self.potgo & p5dir):
                self.shifter[i] = 8                  # not shifting: the register stays at blue
                if self.pad["blue"]:
                    potgor &= ~p9dat
                continue
            s = self.shifter[i]
            if s == 0 or (s >= 2 and self.pad[PAD_BUTTONS[8 - s]]):
                potgor &= ~p9dat                     # shifter 1 returns one: the pad's ID bit
        return potgor

    def _dat(self, dev: str) -> int:  #vers 1
        """JOYxDAT value for what is plugged in: mouse, joy or none."""
        if dev == "mouse":
            return self.y << 8 | self.x
        if dev in ("joy", "cd32"):
            r, l, u, d = (1 if x else 0 for x in (self.jr, self.jl, self.up, self.down))
            return l << 9 | (l ^ u) << 8 | r << 1 | (r ^ d)
        return 0

    def _press(self, dev: str, second: bool) -> bool:  #vers 1
        """Button state on a port: first or second button of the plugged device."""
        if dev == "mouse":
            return self.right if second else self.left
        if dev in ("joy", "cd32"):
            return self.fire2 if second else self.fire
        return False

    def fire_bits(self) -> int:  #vers 3
        """CIA-A PRA input bits 6 (port 1) and 7 (port 2), active low."""
        v = 0xC0 & ~(0x40 if self._press(self.devs[0], False) else 0) & ~(0x80 if self._press(self.devs[1], False) else 0)
        self._polled("left")
        return v

    def _polled(self, name: str) -> None:  #vers 1
        """Mark a press as seen by the guest; a release that arrived early is applied now."""
        if getattr(self, name, False):
            setattr(self, "_seen_" + name, True)
            if getattr(self, "_rel_" + name, False):
                setattr(self, "_rel_" + name, False)
                setattr(self, name, False)

    def read(self, off: int):  #vers 5
        if off == 0x00A:
            return self._dat(self.devs[0])
        if off == 0x00C:
            return self._dat(self.devs[1])
        if off == 0x016:
            v = 0xFFFF
            for i, bit in ((0, 0x400), (1, 0x4000)):
                if self.devs[i] != "cd32" and self._press(self.devs[i], True):
                    v &= ~bit
            self._polled("right")
            return self.pad_bits(v) if "cd32" in self.devs else v
        return None

    def write(self, off: int, v: int) -> bool:  #vers 2
        if off == 0x034:                              # POTGO: pin 5 / pin 9 directions and levels
            self.potgo = v
            return False                              # Paula sees it too
        if off == 0x036:
            self.x, self.y = v & 0xFF, v >> 8 & 0xFF
            return True
        return False
