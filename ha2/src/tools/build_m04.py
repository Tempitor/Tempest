#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""
build_m04.py - Tempest HA2 build M04: S-meter, band scope and waterfall on the main screen.

  usage: build_m04.py HA2_appV1.00.07.007_1111.bin OUT.bin [--cave addon/tempest_cave.bin]

Compile the add-on first with `addon/make_addon.sh tempest`. Patch sites (stock V1.00.07.007):
  0x080368da  bl 0x080370c0 (RX poll in the radio tick)      -> bl poll_hook
  0x080119d8  .word 0x08073c89 (main screen callback)         -> .word dlg_hook|1
  0x0800a442  bl bk_setfreq in BK_Rx_init                    -> bl hf_hook
  0x08032ada  bl bk_setfreq in 0x08032ace (RX retune)         -> bl hf_hook
  0x08060c2a  bl 0x0806fc64 (standby keys -> hidden-code matcher) -> bl key_hook
  0x08078158  bl 0x08040d24 (RX info card)                   -> nop.w (no card over the meter)
  0x080a9b88, 0x080a9f08  2- and 3-VFO main screen templates  -> panels moved to dialog rows 16..93
  0x080826dc  "V%2d.%02d.%02d.%03d" (Radio Information)        -> "V%2d.%02d.%02d M04"
  0x080ddf90  end of the stock image                         <- the add-on (CFG first)
Every site's original bytes are checked first, so a wrong input fails loudly.
"""
import argparse, hashlib, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_m01 import STOCK_SHA, BASE, CAVE, HERE, bl

BK_SETFREQ = 0x0800A9CC

# main screen templates: emWin GUI_WIDGET_CREATE_INFO, 28 bytes each
# (pfCreate, pName, Id, x0, y0, xSize, ySize, Flags, Para, NumExtraBytes)
LAYOUTS = (                      # address, widgets, stock rows per VFO panel, panels
    (0x080A9B88, 32, 47, 2),
    (0x080A9F08, 46, 31, 3),
)
TOP, BOTTOM = 16, 94             # dialog rows left for the panels: under the meter, above the soft keys


def relayout(d, put):
    """Move the 2- and 3-VFO panels from dialog rows 0..93 into 16..93, scaling each panel's rows
    (47 -> 39 px for two VFOs, 31 -> 26 px for three). Widget 0 (the dialog window) and the soft
    key headers (y >= 94) stay. Heights of the panel backgrounds scale too; text widgets keep
    theirs (they already overlap in stock) but are cut to end above the soft keys."""
    for addr, n, pitch, panels in LAYOUTS:
        new = (BOTTOM - TOP) // panels
        for i in range(1, n):
            a = addr + 28 * i
            x, y, w, h = struct.unpack_from("<hhhh", d, a - BASE + 10)
            if y >= BOTTOM:
                continue
            k = min(y // pitch, panels - 1)
            ny = TOP + k * new + round((y - k * pitch) * new / pitch)
            nh = round(h * new / pitch) if h >= pitch else h
            nh = min(nh, BOTTOM - ny)
            put(a + 10, struct.pack("<hhhh", x, y, w, h), struct.pack("<hhhh", x, ny, w, nh))


def build(stock, cave, sym):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA:
        raise ValueError("not the stock HA2 V1.00.07.007 file (HA2_appV1.00.07.007_1111.bin)")
    assert BASE + len(stock) == CAVE
    if struct.unpack_from("<I", cave, 0)[0] != 0x34304D54 or sym["CFG"] != CAVE:
        raise ValueError("cave.bin is not an M04 add-on linked at %#x" % CAVE)
    d = bytearray(stock)

    def put(addr, old, new):
        o = addr - BASE
        if bytes(d[o:o + len(old)]) != old:
            raise ValueError("unexpected bytes at %#x: %s" % (addr, d[o:o + len(old)].hex()))
        assert len(old) == len(new)
        d[o:o + len(new)] = new

    put(0x080368DA, bl(0x080368DA, 0x080370C0), bl(0x080368DA, sym["poll_hook"]))
    put(0x080119D8, struct.pack("<I", 0x08073C89), struct.pack("<I", sym["dlg_hook"] | 1))
    for site in (0x0800A442, 0x08032ADA):
        put(site, bl(site, BK_SETFREQ), bl(site, sym["hf_hook"]))
    put(0x08060C2A, bl(0x08060C2A, 0x0806FC64), bl(0x08060C2A, sym["key_hook"]))
    put(0x08078158, bl(0x08078158, 0x08040D24), b"\xaf\xf3\x00\x80")          # nop.w
    relayout(d, put)
    put(0x080826DC, b"V%2d.%02d.%02d.%03d\0", b"V%2d.%02d.%02d M04\0".ljust(20, b"\0"))
    d += cave
    d += b"\0" * (-len(d) % 4)
    if BASE + len(d) > 0x08100000:
        raise ValueError("image passes the end of the 1 MB flash")
    return bytes(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stock"); ap.add_argument("out")
    ap.add_argument("--cave", default=os.path.join(HERE, "..", "addon", "tempest_cave.bin"))
    a = ap.parse_args()
    sym = {k: int(v, 16) for k, v in (l.split() for l in open(os.path.splitext(a.cave)[0] + ".sym"))}
    out = build(open(a.stock, "rb").read(), open(a.cave, "rb").read(), sym)
    open(a.out, "wb").write(out)
    print("wrote %s, %d bytes (add-on %d bytes), sha256 %s"
          % (a.out, len(out), len(out) - (CAVE - BASE), hashlib.sha256(out).hexdigest()))


if __name__ == "__main__":
    main()
