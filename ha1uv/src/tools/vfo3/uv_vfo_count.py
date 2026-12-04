#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""HA1UV only: turn the 3-VFO view on for an HA1UV radio (stage 6 of build.sh).

usage: uv_vfo_count.py IN_UV.bin OUT_UV.bin

Why: radio+0x9c is the VFO count, and the whole 3-VFO view (including Band C) is gated on it being 3.
build_vfo3.py sets it to 3 at 0x35ade, but that store sits inside the init block that only runs when
the radio's stored model name (read into radio+0x2e0 by 0x3d446) is "HA1G". On an HA1UV radio the
block is skipped, so the count stays at the 2 stored unconditionally at 0x35a5a and the 3-VFO view
never turns on. The 0x35ade patch is harmless but does nothing on a UV.

Fix: hook the unconditional store at 0x35a5a (strb.w r8,[r4,#0x9c]) to a 3-instruction cave
that stores 3 instead and returns. r8 still holds 2 (set at 0x35a56), because the stock code reuses
r8 later (at 0x35bbe, the EU region default), just as build_vfo3.py keeps it. r0 is free: the next
stock instruction (0x35a5e ldrb r0,[r4,#0xa]) overwrites it.
Old-style version strings (V%d.%d.%d.%03d + Dnnn/Pnnn suffix) gain 'U'. Since D055 (P003U rebuilt for
v1.1.0) the FW Ver slot holds the release name ("Tempest v1.1.0"), which is left unchanged.
"""
import sys, hashlib, struct
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
import capstone

B = 0x4000
src, dst = sys.argv[1:3]
d = bytearray(open(src, 'rb').read())
ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
def asm(s, a): return bytes(ks.asm(s, a)[0])
def patch(a, old, new):
    o = a - B
    assert d[o:o + len(old)] == old, (hex(a), d[o:o + len(old)].hex())
    assert len(old) == len(new); d[o:o + len(new)] = new

# must be a UV build that already has the (G-path) VFO-count patch ported to 0x35ade
assert d.count(bytes.fromhex('404502d340f2ff30')) == 1, 'not an HA1UV build'
assert d[0x35ade - B:0x35ae4 - B] == bytes.fromhex('032084f89c00'), 'no 3-VFO patch at UV 0x35ade (not a D00x build?)'
assert d[0x35a56 - B:0x35a5e - B] == bytes.fromhex('4ff0020884f89c80'), 'unexpected code at UV 0x35a56'

d += b'\0' * (-len(d) % 4)
CAVE = B + len(d)
cave = asm(f'movs r0, #3; strb.w r0, [r4, #0x9c]; b.w {0x35a5e:#x}', CAVE)
cave += b'\0' * (-len(cave) % 4)
d += cave
patch(0x35a5a, bytes.fromhex('84f89c80'), asm(f'b.w {CAVE:#x}', 0x35a5a))

md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
got = [(i.mnemonic, i.op_str) for i in md.disasm(bytes(cave), CAVE)][:3]
assert got == [('movs', 'r0, #3'), ('strb.w', 'r0, [r4, #0x9c]'), ('b.w', '#0x35a5e')], got
hook = next(md.disasm(bytes(d[0x35a5a - B:0x35a5e - B]), 0x35a5a))
assert hook.mnemonic == 'b.w' and int(hook.op_str[1:], 16) == CAVE, hook.op_str

n = 0; FMT = b'V%d.%d.%d.%03d'
i = d.find(FMT)
while i >= 0:
    s = bytes(d[i:i + 20]); z = s.find(b'\0'); suf = s[s.index(b'%03d') + 4:z]
    if suf[:1] in (b'D', b'P'):
        assert len(suf) <= 4, s
        d[i:i + 20] = (s[:z] + b'U').ljust(20, b'\0'); n += 1
    i = d.find(FMT, i + 20)
assert n >= 1 or d.find(b'FW Ver:\0Tempest ') >= 0   # D055: FW Ver shows the release name, no suffix
assert B + len(d) < 0x80000
open(dst, 'wb').write(d)
print(f'cave@{CAVE:#x} version strings={n} size={len(d)}')
print(hashlib.sha256(d).hexdigest())
