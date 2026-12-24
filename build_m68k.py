#this belongs in root /build_m68k.py - Version: 1
# X-Seti - December 24 2026 - Morosa-SubSystem - Build the m68k (Rust) CPU core with its JIT.
"""Build: python3 build_m68k.py  (needs Rust: rustup or your distribution's rust / cargo package).

Builds apps/core/m68k_rs with cargo and puts the result next to the Musashi core as
apps/core/m68k_ext.abi3.so (one build works with every Python from 3.11 up). Morosa runs on Musashi
unless asked: morosa-run --cpu-core m68k PROGRAM, or MOROSA_CORE=m68k. Without Rust, Musashi only.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CRATE = os.path.join(HERE, "apps", "core", "m68k_rs")
OUT = os.path.join(HERE, "apps", "core", "m68k_ext.abi3.so")


def main() -> int:  #vers 1
    if not shutil.which("cargo"):
        print("build_m68k: cargo not found - install Rust (rustup, or the rust package), then run this again.",
              file=sys.stderr)
        return 1
    rc = subprocess.call(["cargo", "build", "--release"], cwd=CRATE)
    if rc:
        return rc
    lib = os.path.join(CRATE, "target", "release", "libm68k_ext.so")
    shutil.copyfile(lib, OUT)
    print(f"Built {os.path.relpath(OUT, HERE)}. Run with: morosa-run --cpu-core m68k PROGRAM")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
