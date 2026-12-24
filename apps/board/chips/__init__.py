#this belongs in apps/board/chips/__init__.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Chip files: one per chip.

"""
Each chip file has CHIP (a dict) and two functions:
  activity(machine) -> 0..1   how hard the chip is working right now
  registers(machine) -> [(name, text)]   its live state, for the chip's page
CHIP keys: id, name, part, maker, package ("DIP-48", "PLCC-84", "QFP-100", "SOJ-40"), role,
about (plain words for the chip's page), code (the Morosa file that emulates it).
"""

import importlib

_cache = {}


def chip(cid: str):  #vers 1
    """The chip module for an id (its file name in apps/board/chips)."""
    if cid not in _cache:
        _cache[cid] = importlib.import_module(f"apps.board.chips.{cid}")
    return _cache[cid]
