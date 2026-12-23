#this belongs in apps/core/expansion.py - Version: 1
# X-Seti - December 23 2026 - Morosa - expansion.library for the OS layer.

"""
Morosa expansion.library - the list of expansion boards (ConfigDevs) programs look up with
FindConfigDev, plus the calls drivers use to add or bind boards. The OS layer has no Zorro boards
of its own, so the list starts empty; add_board() puts one on it (for example a RAM board or an RTG card).
"""

##Methods list -
# Expansion
# Expansion.add_board
# Expansion.f_AddConfigDev
# Expansion.f_AddDosNode
# Expansion.f_AllocConfigDev
# Expansion.f_FindConfigDev
# Expansion.f_FreeConfigDev
# Expansion.f_GetCurrentBinding
# Expansion.f_MakeDosNode
# Expansion.f_ObtainConfigBinding
# Expansion.f_ReadExpansionByte
# Expansion.f_ReleaseConfigBinding
# Expansion.f_RemConfigDev
# Expansion.f_SetCurrentBinding

CONFIGDEV_SIZE = 68
# struct ConfigDev offsets
CD_MANUFACTURER, CD_PRODUCT, CD_TYPE, CD_BOARDADDR, CD_BOARDSIZE = 20, 17, 16, 32, 36


class Expansion:
    """expansion.library: boards in self.boards (ConfigDev addresses), in the order they were added."""

    def __init__(self, machine):  #vers 1
        self.m = machine
        self.boards = []

    @property
    def cpu(self):
        return self.m.cpu

    @property
    def bus(self):
        return self.m.bus

    def add_board(self, manufacturer: int, product: int, addr: int, size: int, zorro: int = 2) -> int:  #vers 1
        """Put a board on the list as if autoconfig had found it; returns its ConfigDev."""
        b = self.bus
        cd = self.m.exec.alloc(CONFIGDEV_SIZE, True)
        b.w8(cd + 8, 0)
        b.w8(cd + CD_TYPE, 0xC0 if zorro == 2 else 0x80)
        b.w8(cd + CD_PRODUCT, product)
        b.w16(cd + CD_MANUFACTURER, manufacturer)
        b.w32(cd + CD_BOARDADDR, addr)
        b.w32(cd + CD_BOARDSIZE, size)
        self.boards.append(cd)
        return cd

    def f_FindConfigDev(self):  #vers 1
        """Next board after A0 (0 = from the start) matching manufacturer D0 and product D1 (-1 = any)."""
        cpu, b = self.cpu, self.bus
        old, man, prod = cpu.a[0], cpu.d[0], cpu.d[1]
        any_man, any_prod = man in (0xFFFFFFFF, 0xFFFF), prod in (0xFFFFFFFF, 0xFFFF, 0xFF)
        start = self.boards.index(old) + 1 if old in self.boards else 0
        cpu.d[0] = 0
        for cd in self.boards[start:]:
            if (any_man or b.r16(cd + CD_MANUFACTURER) == man & 0xFFFF) and \
                    (any_prod or b.r8(cd + CD_PRODUCT) == prod & 0xFF):
                cpu.d[0] = cd
                return

    def f_AllocConfigDev(self):  #vers 1
        self.cpu.d[0] = self.m.exec.alloc(CONFIGDEV_SIZE, True)

    def f_FreeConfigDev(self):  #vers 1
        if self.cpu.a[0] not in self.boards:
            self.m.exec.free(self.cpu.a[0], CONFIGDEV_SIZE)

    def f_AddConfigDev(self):  #vers 1
        if self.cpu.a[0] and self.cpu.a[0] not in self.boards:
            self.boards.append(self.cpu.a[0])

    def f_RemConfigDev(self):  #vers 1
        if self.cpu.a[0] in self.boards:
            self.boards.remove(self.cpu.a[0])

    def f_ObtainConfigBinding(self):  #vers 1
        pass

    def f_ReleaseConfigBinding(self):  #vers 1
        pass

    def f_GetCurrentBinding(self):  #vers 1
        """No board is being bound to a driver: nothing copied."""
        self.cpu.d[0] = 0

    def f_SetCurrentBinding(self):  #vers 1
        pass

    def f_ReadExpansionByte(self):  #vers 1
        self.cpu.d[0] = 0xFFFFFFFF                      # no board answers there

    def f_MakeDosNode(self):  #vers 1
        """Mounting hardware drives isn't done by the OS layer (its volumes are Linux folders)."""
        self.cpu.d[0] = 0

    def f_AddDosNode(self):  #vers 1
        self.cpu.d[0] = 0
