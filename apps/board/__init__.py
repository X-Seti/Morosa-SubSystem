#this belongs in apps/board/__init__.py - Version: 1
# X-Seti - December 24 2026 - Morosa - Board view: the machine's chips on a picture of its circuit board.

"""
apps/board - the chips of a machine drawn on its board, lit by what they are doing.

chips/<chip>.py   one file per chip: part number, package, what it does, how busy it is, its registers
boards/<board>.py where each chip sits on a board and which buses join them
packages.py       draws a package (DIP, PLCC, QFP, SOJ) to scale, and the chip's icon from it
"""
