#this belongs in tests/amiga_progs.py - Version: 1
# X-Seti - December 22 2026 - Morosa - Tiny Amiga programs built for the tests.

"""
Tiny Amiga programs for the tests, written as 68000 machine code and wrapped in a hunk file.
"""

##Methods list -
# hello
# hunk_file
# library_file

import struct


def hunk_file(code: bytes) -> bytes:  #vers 1
    """One code hunk, padded to whole longwords."""
    code += b"\0" * (-len(code) % 4)
    n = len(code) // 4
    return (struct.pack(">IIIII", 0x3F3, 0, 1, 0, 0) + struct.pack(">I", n)
            + struct.pack(">II", 0x3E9, n) + code + struct.pack(">I", 0x3F2))


def hello(text: str = "Hello from the Amiga\n", rc: int = 0) -> bytes:  #vers 1
    """Opens dos.library, prints text with PutStr, returns rc."""
    msg = text.encode("latin-1") + b"\0"
    dosname = b"dos.library\0"
    code = bytearray()
    code += bytes.fromhex("2C780004")                    # movea.l 4.w,a6
    lea_dos = len(code)
    code += bytes.fromhex("43FA0000")                    # lea dosname(pc),a1
    code += bytes.fromhex("7000")                        # moveq #0,d0
    code += bytes.fromhex("4EAEFDD8")                    # jsr -552(a6)  OpenLibrary
    code += bytes.fromhex("2C40")                        # movea.l d0,a6
    lea_msg = len(code)
    code += bytes.fromhex("41FA0000")                    # lea msg(pc),a0
    code += bytes.fromhex("2208")                        # move.l a0,d1
    code += bytes.fromhex("4EAEFC4C")                    # jsr -948(a6)  PutStr
    code += bytes([0x70, rc & 0xFF])                     # moveq #rc,d0
    code += bytes.fromhex("4E75")                        # rts
    at_dos = len(code)
    code += dosname
    at_msg = len(code)
    code += msg
    struct.pack_into(">h", code, lea_dos + 2, at_dos - (lea_dos + 2))
    struct.pack_into(">h", code, lea_msg + 2, at_msg - (lea_msg + 2))
    return hunk_file(bytes(code))


def library_file() -> bytes:  #vers 1
    """A hunk file that only returns: stands in for a .library."""
    return hunk_file(bytes.fromhex("70004E75"))
