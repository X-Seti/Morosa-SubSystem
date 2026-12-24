#this belongs in apps/board/chips/cia_a.py - Version: 1
# X-Seti - December 24 2026 - Morosa - CIA-A, an 8520 complex interface adapter.

##Methods list -
# activity
# registers

CHIP = {
    "id": "cia_a", "name": "CIA-A", "part": "8520", "maker": "Commodore MOS",
    "package": "PLCC-44", "role": "Timers and ports",
    "about": "One of two 8520s. Each has two 16-bit timers, a 24-bit event counter (counting frames) "
             "and two 8-bit ports. Port A reads the joystick fire buttons and the disk status and drives the power LED and the ROM overlay; port B is the printer port's data; the keyboard talks through its serial register. Its interrupts reach the CPU through Paula as level 2 (PORTS).",
    "code": "apps/hardware/cia.py",
}


def activity(m) -> float:  #vers 1
    c = m.ciaa
    return (0.5 if c.cra & 1 else 0.0) + (0.5 if c.crb & 1 else 0.0)


def registers(m) -> list:  #vers 1
    c = m.ciaa
    run = lambda cr: "running" if cr & 1 else "stopped"
    return [("Timer A", f"{c.cnt_a:04X} (latch {c.latch_a:04X}), {run(c.cra)}"),
            ("Timer B", f"{c.cnt_b:04X} (latch {c.latch_b:04X}), {run(c.crb)}"),
            ("Event counter", f"{c.tod:06X}"),
            ("Port A", f"{c.pra:02X} (directions {c.ddra:02X})"),
            ("Port B", f"{c.prb:02X} (directions {c.ddrb:02X})"),
            ("Interrupts", f"waiting {c.icr_data & 0x1F:02X}, enabled {c.icr_mask:02X}")]
