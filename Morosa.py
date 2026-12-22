#!/usr/bin/env python3
#this belongs in root /Morosa.py - Version: 4
# X-Seti - November 17 2026 - Morosa - Launcher.

"""
Morosa launcher - run with python Morosa.py to open the settings editor.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from apps.methods import config

# Native Wayland by default: the magic mouse needs no pointer warping.
# XWayland only when chosen (Settings > Miscellaneous), for games that need a held, captured mouse.
if config.xwayland() and os.environ.get("XDG_SESSION_TYPE") == "wayland" and os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

from apps.gui.settings import main
from apps.methods import crashlog

crashlog.apply()

raise SystemExit(main())
