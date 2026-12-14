#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""
build_m01.py - Tempest HA2 build M01: the Tempest S-meter strip on the main screen.

  usage: build_m01.py HA2_appV1.00.07.007_1111.bin OUT.bin [--cave addon/meter_cave.bin]

Compile the add-on first with addon/make_addon.sh. Patch sites (stock V1.00.07.007):
  0x080368da  bl 0x080370c0 (RX poll in the radio tick)      -> bl poll_hook
  0x080119d8  .word 0x08073c89 (main screen callback)         -> .word dlg_hook|1
  0x080826dc  "V%2d.%02d.%02d.%03d" (Radio Information)        -> "V%2d.%02d.%02d M01"
  0x080ddf90  end of the stock image                         <- the add-on (CFG first)
Every site's original bytes are checked first, so a wrong input fails loudly.
"""
import argparse, hashlib, os, struct, sys

STOCK_SHA = "e65e6bf6d64996c0ccf40a90457a1c5eead7fc8adf53ba74009927896ac073c8"
BASE = 0x08004000
CAVE = 0x080DDF90
HERE = os.path.dirname(os.path.abspath(__file__))


def bl(src, dst):
    """Thumb-2 BL from src to dst (both even addresses)."""
    off = dst - (src + 4)
    assert -(1 << 24) <= off < (1 << 24) and off % 2 == 0
    s = (off >> 24) & 1; i1 = (off >> 23) & 1; i2 = (off >> 22) & 1
    imm10 = (off >> 12) & 0x3ff; imm11 = (off >> 1) & 0x7ff
    j1 = (~i1 ^ s) & 1; j2 = (~i2 ^ s) & 1
    return struct.pack("<HH", 0xF000 | (s << 10) | imm10, 0xD000 | (j1 << 13) | (j2 << 11) | imm11)


def build(stock, cave, sym):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA:
        raise ValueError("not the stock HA2 V1.00.07.007 file (HA2_appV1.00.07.007_1111.bin)")
    assert BASE + len(stock) == CAVE
    if struct.unpack_from("<I", cave, 0)[0] != 0x31304D54 or sym["CFG"] != CAVE:
        raise ValueError("cave.bin is not an M01 add-on linked at %#x" % CAVE)
    d = bytearray(stock)

    def put(addr, old, new):
        o = addr - BASE
        if bytes(d[o:o + len(old)]) != old:
            raise ValueError("unexpected bytes at %#x: %s" % (addr, d[o:o + len(old)].hex()))
        assert len(old) == len(new)
        d[o:o + len(new)] = new

    put(0x080368DA, bl(0x080368DA, 0x080370C0), bl(0x080368DA, sym["poll_hook"]))
    put(0x080119D8, struct.pack("<I", 0x08073C89), struct.pack("<I", sym["dlg_hook"] | 1))
    put(0x080826DC, b"V%2d.%02d.%02d.%03d\0", b"V%2d.%02d.%02d M01\0".ljust(20, b"\0"))
    d += cave
    d += b"\0" * (-len(d) % 4)
    if BASE + len(d) > 0x08100000:
        raise ValueError("image passes the end of the 1 MB flash")
    return bytes(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stock"); ap.add_argument("out")
    ap.add_argument("--cave", default=os.path.join(HERE, "..", "addon", "meter_cave.bin"))
    a = ap.parse_args()
    sym = {k: int(v, 16) for k, v in (l.split() for l in open(os.path.splitext(a.cave)[0] + ".sym"))}
    out = build(open(a.stock, "rb").read(), open(a.cave, "rb").read(), sym)
    open(a.out, "wb").write(out)
    print("wrote %s, %d bytes (add-on %d bytes), sha256 %s"
          % (a.out, len(out), len(out) - (CAVE - BASE), hashlib.sha256(out).hexdigest()))


if __name__ == "__main__":
    main()
