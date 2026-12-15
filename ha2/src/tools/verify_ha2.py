#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""
verify_ha2.py - run the HA2 add-on (current line, D041 on; was verify_d031..d041.py) (S-meter, band scope, waterfall, tunable marker, RX/TX panels, Radio Setting
pages, themes, side-key PTT) in the Unicorn CPU emulator, and check the 3-VFO unlock patches and the PTT glue.

  usage: [TEMPEST_REV=D0NN] verify_ha2.py HA2_appV1.00.07.007_1111.bin BUILD.bin     (pip install unicorn)

Stock functions the add-on calls are Python stubs. The simulated BK4819 hears one carrier
3 bars above the home channel; SysTick is simulated so the dwell time can be measured.
"""
import os, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_READ, UcError
from unicorn.arm_const import *

B = 0x08004000; CAVE = 0x080DDF90; ADDON = 0x2002C000; RET = 0x080FFF00
CTX = 0x20010000; CHAN = 0x20011000; MSG = 0x20012000; SP0 = 0x20030000
SPK_OWNER = 0x20002BD1; LAYOUT = 0x20000290
HOME = 145_500_000; STEP = 12_500; SIG = HOME + 3 * STEP
LOAD = 239_999                                     # 240 MHz, 1 kHz FreeRTOS tick
NMAX = 37; WF_ROWS = 70; WF = ADDON + 0x200; HOLD = 50
HERE = os.path.dirname(os.path.abspath(__file__))
SYM = {k: int(v, 16) for k, v in (l.split() for l in open(os.path.join(HERE, "..", "addon", "tempest_cave.sym")))}

stock = open(sys.argv[1], "rb").read(); img = open(sys.argv[2], "rb").read()
REV_ = os.environ.get("TEMPEST_REV", "D041")   # release builds (P001) carry TEMPEST_SEMVER, shown instead of the rev
LABEL = os.environ.get("TEMPEST_SEMVER", "") if REV_[0] == "P" else REV_
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print("  %s %s" % ("OK  " if cond else "FAIL", name))

print("--- 1. patch sites ---")
runs = []
for a in sorted(B + i for i in range(len(stock)) if stock[i] != img[i]):
    if runs and a - runs[-1][1] <= 4: runs[-1][1] = a
    else: runs.append([a, a])
print("  changed:", ", ".join("%#x+%d" % (a, b - a + 1) for a, b in runs))
want = [(0x0800A442, 0x0800A446), (0x080119D8, 0x080119DC), (0x08032ADA, 0x08032ADE), (0x080368DA, 0x080368DE),
        (0x08060C2A, 0x08060C2E), (0x08078158, 0x0807815C), (0x0809BCD0, 0x0809BCD4), (0x08011934, 0x08011938), (0x08011950, 0x08011954),
        (0x080821CA, 0x080821CE), (0x080822B8, 0x080822C0), (0x0804BA68, 0x0804BA6C), (0x080821F6, 0x080821F8),
        (0x0804B8B8, 0x0804B8BA), (0x0804B8F6, 0x0804B8F8), (0x0804B924, 0x0804B926), (0x0804B948, 0x0804B94A),
        (0x0804B996, 0x0804B99A), (0x0804B9A4, 0x0804B9A6), (0x080826DC, 0x080826F0),
        (0x08049560, 0x08049564), (0x080492DC, 0x080492E0), (0x080A35C2, 0x080A35C4), (0x08073E22, 0x08073E2A), (0x08025932, 0x08025934), (0x080470F8, 0x080470FA), (0x08047188, 0x080471A8),
        (0x08039A0C, 0x08039A10), (0x08039928, 0x0803992C),
        (0x08039992, 0x08039996), (0x080399A2, 0x080399A6), (0x08073E78, 0x08073E7C),
        (0x080272C0, 0x080272C4), (0x08039050, 0x08039054), (0x0802E9DE, 0x0802E9E2), (0x0802C768, 0x0802C76C),
        (0x080876DE, 0x080876E2), (0x08087824, 0x08087830), (0x080459A8, 0x080459AC), (0x08087748, 0x0808774A),
        (0x080457F8, 0x080457FA), (0x08045836, 0x08045838), (0x08045864, 0x08045866), (0x08045888, 0x0804588A),
        (0x080458D6, 0x080458DA), (0x080458E4, 0x080458E6),
        (0x0803F2F2, 0x0803F2F8), (0x08011918, 0x0801191C), (0x801d42e, 0x801d432), (0x801d546, 0x801d54a), (0x801e0a0, 0x801e0a4), (0x801f13c, 0x801f140), (0x801f21c, 0x801f220), (0x8021482, 0x8021486), (0x802177c, 0x8021780), (0x8026f58, 0x8026f5c), (0x80273ce, 0x80273d2), (0x8027c74, 0x8027c78), (0x8068a86, 0x8068a8a), (0x806a442, 0x806a446), (0x806d270, 0x806d274), (0x806d470, 0x806d474), (0x806d63c, 0x806d640), (0x806ddf4, 0x806ddf8), (0x806de3c, 0x806de40), (0x806e4a4, 0x806e4a8), (0x0804AA44, 0x0804AA46), (0x0802ACAA, 0x0802ACAC), (0x0802ACC0, 0x0802ACC2), (0x08048302, 0x08048304), (0x08048468, 0x0804846A), (0x0804858C, 0x0804858E), (0x080488EA, 0x080488EC), (0x08049084, 0x08049086), (0x08049498, 0x0804949A),
        (0x0804839C, 0x080483A6), (0x08049138, 0x08049142), (0x080494EC, 0x080494F6),
        (0x080101FC, 0x08010200), (0x08045AC2, 0x08045ACA), (0x0803929C, 0x080392A0), (0x08087A84, 0x08087A90)]   # D014
# D021: every other `bl GUI_CreateDialogBox` (0x0801E0D4) -> dlgbox_hook
DLGBOX = []
for _o in range(0, len(stock) - 4, 2):
    _h, _l = struct.unpack_from("<HH", stock, _o)
    if (_h & 0xF800) == 0xF000 and (_l & 0xD000) == 0xD000:
        _s_ = (_h >> 10) & 1; _off = (_s_ << 24) | ((~((_l >> 13) ^ _s_) & 1) << 23) | ((~((_l >> 11) ^ _s_) & 1) << 22) | ((_h & 0x3ff) << 12) | ((_l & 0x7ff) << 1)
        if _s_: _off -= 1 << 25
        if B + _o + 4 + _off == 0x0801E0D4 and B + _o not in (0x08011918, 0x08011934, 0x08011950): DLGBOX.append(B + _o)
want += [(a, a + 4) for a in DLGBOX]
# D022: every `bl HEADER_AddItem` (0x08023584) -> hdr_add, and the channel list name column -> lv_name
HDR = []
for _o in range(0, len(stock) - 4, 2):
    _h, _l = struct.unpack_from("<HH", stock, _o)
    if (_h & 0xF800) == 0xF000 and (_l & 0xD000) == 0xD000:
        _s_ = (_h >> 10) & 1; _off = (_s_ << 24) | ((~((_l >> 13) ^ _s_) & 1) << 23) | ((~((_l >> 11) ^ _s_) & 1) << 22) | ((_h & 0x3ff) << 12) | ((_l & 0x7ff) << 1)
        if _s_: _off -= 1 << 25
        if B + _o + 4 + _off == 0x08023584: HDR.append(B + _o)
want += [(a, a + 4) for a in HDR] + [(0x080995B4, 0x080995B8), (0x0807BD1A, 0x0807BD1E), (0x0807BD62, 0x0807BD66)]
want += [(0x0803F14E, 0x0803F152), (0x08011548, 0x08011586), (0x08086D68, 0x08086D90), (0x08086D58, 0x08086D5A),
         (0x08046F88, 0x08046F92), (0x080AB8AC, 0x080AB8B6),   # D024
         (0x0809A8C0, 0x0809A8C4),   # D026: Zone list name NUL at 14
         (0x08037204, 0x08037205), (0x08037214, 0x08037215), (0x0803722E, 0x0803722F), (0x08037242, 0x08037243),
         (0x0800AD18, 0x0800AD22),   # D078: receive tail-code wait, one pass, no delay
         (0x0802F02A, 0x0802F02E),   # D041: digit message store -> long0 glue
         (0x0806D2C4, 0x0806D2C8), (0x0806D2E4, 0x0806D2E8),   # D045: 24-bit icon Index2Color literals
         (0x08066FB4, 0x08066FB8), (0x08066FBA, 0x08066FBE), (0x08066FE4, 0x08066FE8)]   # ha2-bt-ptt: Bluetooth PTT posts
TPL = [(0x080A9B88, 32 * 28), (0x080A9F08, 46 * 28)]
want += [(0x0804838C, 0x08048396)]   # r12: "CH " / "CH%d" -> "CH-" / "CH-%d" (name display mode label as the HA1)
TPL1 = [(0x080A9990, 18 * 28)]       # r12: 1-VFO widget rects as the HA1's
def site(a): return any(lo <= a < hi for lo, hi in want) or any(t <= a < t + n and (a - t) % 28 in range(10, 18) for t, n in TPL + TPL1)
changed = [B + i for i in range(len(stock)) if stock[i] != img[i]]
check("only the 80 patch sites (D030: + boot logo call), the 183 D021 dialog calls (%d) and the 2-/3-VFO widget positions changed" % len(DLGBOX),
      all(site(a) for a in changed) and all(any(lo <= a < hi for a in changed) for lo, hi in want))
check("D078: RX tail-code wait 0x0800aca0 called with N = 1 (stock 25/40/35/40), its vTaskDelay(2) pass gone",
      all(stock[a - B:a - B + 4] == bytes((0x4F, 0xF0, n, 0x0B)) and img[a - B:a - B + 4] == bytes((0x4F, 0xF0, 1, 0x0B))
          for a, n in ((0x08037202, 0x19), (0x08037212, 0x28), (0x0803722C, 0x23), (0x08037240, 0x28)))
      and img[0x0800AD18 - B:0x0800AD22 - B] == b"\x00\xbf" * 5)
check("RX info card call replaced by nop.w",img[0x08078158 - B:0x0807815C - B] == b"\xaf\xf3\x00\x80")
check("TX info card call (A/B Band Tx) replaced by nop.w", img[0x0809BCD0 - B:0x0809BCD4 - B] == b"\xaf\xf3\x00\x80"
      and stock[0x0809BCCE - B:0x0809BCD0 - B] == b"\x01\x20")
import struct as _s
def tpl(t, i): return _s.unpack_from("<hhhh", img, t - B + 28 * i + 10)
ok2 = all(tpl(t, i)[0] == 160 or (16 <= tpl(t, i)[1] and tpl(t, i)[1] + tpl(t, i)[3] <= 94) for t, n in TPL for i in range(1, n // 28 - 3))
def hdrs(src, tpls):
    return [_s.unpack_from("<hhhh", src, t - B + 28 * i + 10) for t, n in tpls for i in range(1, n // 28 - 3)
            if _s.unpack_from("<H", src, t - B + 28 * i + 8)[0] in (0x85e, 0x85f, 0x860)]
hdr = hdrs(img, TPL)
ok2 = all(tpl(t, i)[0] == 160 or (16 <= tpl(t, i)[1] and tpl(t, i)[1] + tpl(t, i)[3] <= 82) for t, n in TPL for i in range(1, n // 28 - 3))
check("flash templates: compact 2-/3-VFO cards in rows 16..81 (2 x 33, 3 x 22 px) for the scope at 82..111, soft keys unchanged",
      ok2 and [h[1] for h in hdr] == [16, 49, 16, 38, 60] and [h[3] for h in hdr] == [33, 33, 22, 22, 22]
      and all(tpl(t, n // 28 - j)[1] == 94 for t, n in TPL for j in (1, 2, 3)))
F2, F3 = _s.unpack_from("<II", img, CAVE - B + 88)
FT = [(F2, 32 * 28), (F3, 46 * 28)]
fh = hdrs(img, FT)
same = all(img[f - B + k] == stock[t - B + k] for (f, n), (t, _) in zip(FT, TPL) for k in range(n) if k % 28 not in range(10, 18))
fin = all(_s.unpack_from("<hhhh", img, f - B + 28 * i + 10)[0] == 160 or
          16 <= _s.unpack_from("<hhhh", img, f - B + 28 * i + 10)[1] and sum(_s.unpack_from("<hhhh", img, f - B + 28 * i + 10)[1::2]) <= 94
          for f, n in FT for i in range(1, n // 28 - 3))
check("full-height copies (CFG.tpl2_full %#x, tpl3_full %#x): stock widgets, cards in rows 16..93 (2 x 39, 3 x 26 px)" % (F2, F3),
      F2 > CAVE and F3 == F2 + 32 * 28 and same and fin and [h[1] for h in fh] == [16, 55, 16, 42, 68] and [h[3] for h in fh] == [39, 39, 26, 26, 26])
check("2-/3-VFO dialog creation 0x08011934 / 0x08011950 goes through tpl_hook",
      all(img[a - B:a - B + 4] == __import__("build_m01").bl(a, SYM["tpl_hook"]) for a in (0x08011934, 0x08011950)))
cave = open(os.path.join(HERE, "..", "addon", "tempest_cave.bin"), "rb").read()
check("the add-on is appended at %#x, unchanged but for CFG.tpl2_full / tpl3_full" % CAVE,
      img[len(stock):len(stock) + 88] == cave[:88] and img[len(stock) + 96:len(stock) + len(cave)] == cave[96:] and cave[88:96] == bytes(8))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
def dis(a, n): return [("%s %s" % (x.mnemonic, x.op_str)).strip() for x in list(cs.disasm(img[a - B:a - B + 4 * n + 8], a))[:n]]
check("VFO count initialised to 3 (radio+0x10b)", dis(0x080A35C2, 2) == ["movs r0, #3", "strb.w r0, [r1, #0x10b]"])
check("0x408 refresh lets layouts 1..3 through", dis(0x08073E22, 4) == ["subs r0, #1", "cmp r0, #2", "bhi #0x8073e5a", "nop"])
check("display cycle: two panels -> three, no partner swap", dis(0x08025932, 1) == ["b #0x8025950"])
fill = int(dis(0x08039A0C, 1)[0].split("#")[1], 16); bg = int(dis(0x08039928, 1)[0].split("#")[1], 16)
fd = dis(fill, 23)
check("panel fill cave: layout 2 -> stock, 3 -> panels 0..2 with 0x08049ae8 and 0x08047f60, else exit",
      fill >= CAVE + len(cave) and fd[:6] == ["cmp r4, #2", "bne #%#x" % (fill + 8), "b.w #0x8039a10", "cmp r4, #3", "beq #%#x" % (fill + 16), "b.w #0x8039a50"]
      and "bl #0x8049ae8" in fd and "bl #0x8047f60" in fd and fd[-4:] == ["adds r5, #1", "cmp r5, #3", "blo #%#x" % (fill + 18), "b.w #0x8039a50"])
bd = dis(bg, 6); lit = struct.unpack_from("<I", img, ((bg + 4) & ~3) + int(bd[0].split("#")[1].rstrip("]"), 16) - B)[0]
check("panel colour cave tests the layout byte 0x20000290 == 3", lit == 0x20000290 and bd[1:] == ["ldrb r0, [r0]", "cmp r0, #3", "beq #%#x" % (bg + 12), "b.w #0x8039950", "b.w #0x803992c"])

mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
mu.mem_map(0x08000000, 0x100000); mu.mem_write(B, img)
mu.mem_map(0x20000000, 0x38000); mu.mem_map(0xE000E000, 0x1000)
mu.mem_write(0xE000E014, struct.pack("<I", LOAD))
log = []; st = {"tuned": HOME, "cb": 0, "cyc": 0, "next": 0x1000, "wins": {}}

def systick(uc, access, addr, size, value, ud):    # VAL counts down 1000 CPU cycles per read
    st["cyc"] += 1000
    uc.mem_write(0xE000E018, struct.pack("<I", LOAD - st["cyc"] % (LOAD + 1)))
mu.hook_add(UC_HOOK_MEM_READ, systick, begin=0xE000E018, end=0xE000E01B)

def R(n): return mu.reg_read(n)
def stub(name, fn=None):
    def h(uc, addr, size, ud):
        args = [R(UC_ARM_REG_R0), R(UC_ARM_REG_R1), R(UC_ARM_REG_R2), R(UC_ARM_REG_R3)]
        stack = struct.unpack("<4I", bytes(uc.mem_read(R(UC_ARM_REG_SP), 16)))
        log.append((name, args, stack, st["cyc"]))
        v = fn(args, stack) if fn else 0
        uc.reg_write(UC_ARM_REG_R0, (v or 0) & 0xFFFFFFFF); uc.reg_write(UC_ARM_REG_PC, R(UC_ARM_REG_LR))
    return h
CAL = 2                                            # CFG.cal_db (D040; was 17)
UHF_DB = 16                                        # meter_dbm UHF term, negated (D088 tinySA; stock 10)
VHF_DB = 24                                        # meter_dbm VHF term, negated (D088 tinySA; stock 22)
BKREG = {}
def bkw(a, s): BKREG[a[0]] = a[1] & 0xFFFF
def rssi(a, s):                                    # raw: noise ~ -125 dBm, the carrier ~ -85 dBm (after cal_db)
    if a[0] in (0x68, 0x69, 0x6A) and st.get("cxreg"):   # D034: the add-on reads the tone registers itself
        k = st.get("cx", ("c", 1413)); w = k[1] if k[0] == "d" else 0
        if a[0] == 0x68: return round(k[1] * 10000 / 0x12EB) if k[0] == "c" else (st.get("ctc2") and round(st["ctc2"] * 10000 / 0x12EB) or 0x8000)
        if a[0] == 0x69: return (w >> 12) & 0xFFF if k[0] == "d" else 0x8000
        return w & 0xFFF
    if a[0] != 0x67: return BKREG.get(a[0], 0)
    band = VHF_DB if st.get("tuned", HOME) < 400_000_000 else UHF_DB   # meter_dbm's band term, negated
    return (-85 - CAL + 160 + band) * 2 if st["tuned"] == SIG and not st.get("nocarrier") else (-125 - CAL + 160 + band) * 2
def setfreq(a, s): st["tuned"] = a[0]
def create(a, s):
    st["next"] += 1; st["cb"] = s[2]; st["wins"][st["next"]] = tuple(a) + (s[0],); st.setdefault("cbs", {})[st["next"]] = s[2]; return st["next"]
def text(a, s):                                     # l[2]: the text rect (x0, y0, x1, y1) when the call passes one
    rc = struct.unpack("<4h", bytes(mu.mem_read(a[1], 8))) if 0x20000000 <= a[1] < 0x20040000 else None
    log.append(("text", bytes(mu.mem_read(a[0], 48)).split(b"\0")[0].decode(), rc, 0))
STUBS = {
    0x080370C0: ("RxPoll", lambda a, s: 0x5a), 0x08039494: ("bk_read", rssi), 0x08064B80: ("bk_write", bkw),
    0x0800A9CC: ("bk_setfreq", setfreq), 0x08016D8C: ("DrvRf_RxOn", None), 0x08032F08: ("BK_Reg30", None),
    0x0806FC64: ("KeyMatch", lambda a, s: 0x77), 0x0806406C: ("WM_DeleteWin", None),
    0x08073C88: ("DLG_MainCb", None), 0x08062DD4: ("WM_CreateChild", create), 0x0806370C: ("WM_Invalidate", None),
    0x08062F44: ("WM_DefaultProc", None), 0x080201E6: ("GUI_SetColor", None), 0x08020220: ("GUI_SetFont", None),
    0x08020314: ("GUI_SetTextMode", None), 0x0801F0FC: ("GUI_FillRect", None), 0x0801E694: ("GUI_DispStrRect", text),
}
RP = 0x20003C6A; V = 1; SET = 0x20015000              # the stock radio record (static), current VFO B
mu.mem_write(RP + 0x2A, struct.pack("<I", SET)); mu.mem_write(SET + 0x49, bytes([0x80 | V << 2])); mu.mem_write(SET + 0x97, b"\x03")   # span code 3: +/-225 kHz   # scope on, VFO B
def ee(a, s): log.append(("ee", (a[0], a[1], a[2], a[3], mu.mem_read(a[2], 1)[0]), None, 0)); return 0
def dlgitem(a, s): return 0 if st.get("noitem") and 0x81b <= a[1] <= 0x81d else 0x10000 + a[1]
STUBS[0x08024C74] = ("EE_WRITE", ee); STUBS[0x08063208] = ("WM_GetDlgItem", dlgitem)
STUBS[0x080239C2] = ("HDR_SetBk", None); STUBS[0x0803EB0E] = ("TXT_SetCol", None)
STUBS[0x0803EAB0] = ("TEXT_SetFont", None); STUBS[0x0803EAE4] = ("TEXT_SetAlign", None)   # D050 card_fonts
STUBS[0x080398D8] = ("PANEL_BG", None); STUBS[0x080399B0] = ("PANEL_FILL", None)
def stby(a, s):
    k = mu.mem_read(a[0] + 0xC, 2); c, ev = k[0], k[1]
    log.append(("key", (c, ev), None, 0))
    if c in (8, 9) and ev == 3 and mu.mem_read(RP + 0x11F + V * 5, 1)[0] == 2:     # stock Up/Down: one step
        f = struct.unpack("<I", bytes(mu.mem_read(RP + 0x13E + V * 44, 4)))[0]
        mu.mem_write(RP + 0x13E + V * 44, struct.pack("<I", f + (STEP if c == 8 else -STEP)))
        t = struct.unpack("<I", bytes(mu.mem_read(RP + 0x142 + V * 44, 4)))[0]                      # TX follows
        mu.mem_write(RP + 0x142 + V * 44, struct.pack("<I", (t + (STEP if c == 8 else -STEP)) & 0xFFFFFFFF))
    return 0x66
def curvfo(a, s): return RP + 0x300
STUBS[0x08049590] = ("STBY_KEY", stby); STUBS[0x08022460] = ("CUR_VFO", curvfo)
STUBS[0x0801E0D4] = ("GUI_CreateDialogBox", lambda a, s: 0x4444); STUBS[0x0801EFD4] = ("GUI_EndDialog", None)
STUBS[0x080494FC] = ("MainFrame", None)
STUBS[0x080292CC] = ("LV_SetFont", None); STUBS[0x080631F0] = ("WM_GetDesktop", lambda a, s: 0xDE5C)
STUBS[0x0804B730] = ("RS_module", None)
for a, (n, f) in STUBS.items(): mu.hook_add(UC_HOOK_CODE, stub(n, f), begin=a, end=a)

def call(fn, *args):
    for i, v in enumerate(args[:4]): mu.reg_write(UC_ARM_REG_R0 + i, v & 0xFFFFFFFF)
    mu.reg_write(UC_ARM_REG_SP, SP0); mu.reg_write(UC_ARM_REG_LR, RET | 1)
    try: mu.emu_start(fn | 1, RET, count=5_000_000)
    except UcError as e: print("  emulator error at %#x: %s" % (R(UC_ARM_REG_PC), e)); return None
    return R(UC_ARM_REG_R0)
def names(): return [l[0] for l in log]
def u16s(a, n): return list(struct.unpack("<%dh" % n, bytes(mu.mem_read(a, 2 * n))))
def setctx(state, flags=0):
    mu.mem_write(CTX, bytes(0x400)); mu.mem_write(CTX + 0xB, bytes([flags])); mu.mem_write(CTX + 0xE, bytes([state]))
    mu.mem_write(CTX + 0x1B6, struct.pack("<I", CHAN)); mu.mem_write(CHAN + 0x10, struct.pack("<I", HOME))
def tick(): return call(SYM["poll_hook"], CTX, 0, 0)
def ticks(n):
    for _ in range(n): tick()
# st_t offsets (tempest.c): dbm 16, hs 24, home 28, center 32, wfhead 44, sweeps 48, mk 52, bar 56, mode 136, rebuild 138, hold 140
def S32(o): return struct.unpack("<I", bytes(mu.mem_read(ADDON + o, 4)))[0]
def S16(o): return struct.unpack("<h", bytes(mu.mem_read(ADDON + o, 2)))[0]
def S8(o): return mu.mem_read(ADDON + o, 1)[0]
def S32_(a): return struct.unpack("<I", bytes(mu.mem_read(a, 4)))[0]
def creates(): return [l[1] for l in log if l[0] == "WM_CreateChild"]

print("--- 2. home frequency ---")
log.clear(); call(SYM["hf_hook"], HOME)
check("hf_hook tunes with the same frequency, records it as home and starts the hold",
      [l[1][0] for l in log if l[0] == "bk_setfreq"] == [HOME] and S32(28) == HOME and S32(140) == HOLD)

print("--- 3. main screen ---")
setctx(0); log.clear(); tick()
check("no windows yet: the tick leaves the BK4819 alone", not any(n in names() for n in ("bk_read", "bk_setfreq")))
for lay in (2, 3):
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); log.clear()
    call(SYM["dlg_hook"], MSG)
    check("%d-VFO layout: meter strip at y0, bars page at the bottom y82 160x30 over Menu/Exit (scope on, settings bit 7)" % lay,
          creates() == [[0, 0, 160, 16], [0, 82, 160, 30]])
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); log.clear()
call(SYM["dlg_hook"], MSG)
check("one-VFO layout: meter strip y0 160x16, bars page y82 160x30 over Menu/Exit, no span label window",
      creates() == [[0, 0, 160, 16], [0, 82, 160, 30]])
HW = st["next"] - 1

print("--- 4. no sweep during the hold after a stock retune ---")
setctx(0); log.clear(); ticks(HOLD - 2)
check("no hop for %d ticks after a channel or frequency change" % (HOLD - 2), "bk_setfreq" not in names())
check("the S-meter reads the noise floor while idle (%d dBm)" % S16(16), S16(16) == -125)
if "meter_dbm" in SYM:                             # D088: band terms (true dBm, tinySA: UHF -16, VHF -24, + cal_db)
    mv, mu_ = [call(SYM["meter_dbm"], 200, hz) for hz in (146_520_000, 462_650_000)]
    mv, mu_ = [v - (1 << 32) if v >= 1 << 31 else v for v in (mv, mu_)]
    check("meter_dbm raw 200: VHF %d dBm (-82), UHF %d dBm (-74)" % (mv, mu_), mv == -82 and mu_ == -74)

print("--- 5. sweep while quiet ---")
ticks(6)
good_home = True; freqs = []; dwell = []
for _ in range(60):
    log.clear(); tick()
    sf = [l for l in log if l[0] == "bk_setfreq"]
    if sf and sf[-1][1][0] != HOME: good_home = False
    freqs += [l[1][0] for l in sf]
    rd = [l for l in log if l[0] == "bk_read" and l[1][0] == 0x67][S32(12) & 1:]   # D072: the meter reads first, on odd ticks only (st_t tick at 12)
    for s, r in zip(sf, rd): dwell.append(r[3] - s[3])
    if [l for l in log if l[0] == "DrvRf_RxOn" and l[1][1] != 1]: good_home = False
check("every hop ends back on the home channel (with the RX path and REG 0x30 redone)", good_home and freqs)
off = sorted(set(f - HOME for f in freqs))
check("sweep covers -18..+18 bars of 12.5 kHz (%+d..%+d kHz)" % (off[0] // 1000, off[-1] // 1000),
      off[0] == -18 * STEP and off[-1] == 18 * STEP and all(o % STEP == 0 for o in off))
us = min(dwell) / 240 if dwell else 0
check("dwell before each RSSI read is at least 2.5 ms (%.1f ms)" % (us / 1000), us >= 2500)
bars = u16s(ADDON + 56, NMAX)
check("the carrier shows on bar +3 (%d dBm), noise elsewhere (%d dBm)" % (bars[21], bars[0]),
      bars[21] == -85 and all(b == -125 for i, b in enumerate(bars) if i != 21))
row = bytes(mu.mem_read(WF + S32(44) * NMAX, NMAX))
check("waterfall rows recorded (%d sweeps), carrier coloured, noise black" % S32(48),
      S32(48) >= 2 and row[21] == 7 and row.count(0) == NMAX - 1)
check("marker on the carrier", S8(52) == 21)

print("--- 6. no sweep while busy ---")
for state, flags, spk, what in ((2, 0, 0, "carrier"), (3, 0, 0, "audio open"), (1, 0, 0, "TX"),
                                (0, 0x80, 0, "stock Spectrum running"), (0, 0, 0x04, "speaker in use (voice prompt, beep)")):
    setctx(state, flags); mu.mem_write(SPK_OWNER, bytes([spk])); log.clear(); ticks(8)
    check("%s: no retune" % what, "bk_setfreq" not in names())
mu.mem_write(SPK_OWNER, b"\0")
setctx(1); log.clear(); tick()
check("TX: the S-meter does not read the BK4819", "bk_read" not in names())

print("--- 7. painting the bars ---")
setctx(0); ticks(10)
def paint(h):
    mu.mem_write(MSG, struct.pack("<iIII", 0x0F, h, 0, 0)); log.clear(); call(st["cbs"].get(h, st["cb"]), MSG)
    fills = []; col = 0
    for l in log:
        if l[0] == "GUI_SetColor": col = l[1][0]
        if l[0] == "GUI_FillRect": fills.append(l[1] + [col])
    return fills, [l[1] for l in log if l[0] == "text"]
HS = S32(24); fills, _ = paint(HS)
x21 = 6 + 21 * 4
fills, texts = paint(HS)
check("bars page inside 160x30 (%d fills), white page" % len(fills), fills and fills[0][:4] == [0, 0, 159, 29] and fills[0][4] == 0xFFFFFFFF
      and all(0 <= f[0] <= f[2] < 160 and 0 <= f[1] <= f[3] < 30 for f in fills))
check("HA1G colours: every bar has a light grey background, noise bars dark blue and visible (1 px)", sum(1 for f in fills if f[4] == 0xFFE8E8E8) == NMAX
      and sum(1 for f in fills if f[4] == 0xFF1E3C8C and f[3] - f[1] == 0) >= 30 and all(f[3] <= 20 for f in fills[1:]))
check("carrier bar drawn tall in the bar colour (no marker on the bars page)", any(f[0] == x21 and f[1] <= 10 and f[4] == 0xFF1E3C8C for f in fills))
check("labels under the bars: %s" % texts, texts == ["-225k", "+225k", "145.5000"])   # D018: 4 decimals
fills, texts = paint(HW)
check("meter strip inside 160x16, HA1G scale 1 3 5 7 9 +20 +40 in the 6 px font, VFO letter %s, reading %s" % (texts[-2], texts[-1]),
      all(0 <= f[0] <= f[2] < 160 and 0 <= f[1] <= f[3] < 16 for f in fills) and texts[-1].startswith("S")
      and texts[:7] == ["1", "3", "5", "7", "9", "+20", "+40"] and texts[-2] == "B" and max(f[2] for f in fills[1:]) <= 121)
check("one VFO: strip on the blue card colour, light blue empty bar", fills[0][:5] == [0, 0, 159, 15, 0xFF0000FF] and fills[1][4] == 0xFF5A8CF0)

print("--- 8. long press 0 cycles the scope ---")
log.clear(); r = call(SYM["key_hook"], 0x555, 1, 3)
check("short press: passed to the stock matcher, nothing else", names() == ["KeyMatch"] and log[0][1][:3] == [0x555, 1, 3] and r == 0x77)
log.clear(); call(SYM["key_hook"], 0x555, 2, 2)
check("long press of another key: passed on only", names() == ["KeyMatch"])
log.clear(); call(SYM["key_hook"], 0x555, 1, 2)
check("long press 0: bars window deleted, waterfall page y16 160x96 (over Menu/Exit) created",
      names()[0] == "KeyMatch" and names().count("WM_DeleteWin") == 1
      and creates() == [[0, 16, 160, 96]] and S8(136) == 1)
setctx(0); ticks(40)
fills, texts = paint(S32(24))
check("waterfall page cleared in full first (black 160x96, nothing of the old screen shows through)", fills[0][:5] == [0, 0, 159, 95, 0xFF000000])
check("waterfall page inside 160x96 (%d fills), marker frequency %s" % (len(fills), texts[-1] if texts else None),
      all(0 <= f[0] <= f[2] < 160 and 0 <= f[1] <= f[3] < 96 for f in fills) and texts and texts[-1] == "145.5375")
check("D013 info line: rows 0..9, tuned frequency left (%s), 4 decimals (D016); history starts at row 26" % (texts[0] if texts else None),
      texts and texts[0].startswith("145.") and len(texts[0].split(".")[1]) == 4 and fills[1][:4] == [0, 0, 159, 9]
      and min(f[1] for f in fills[2:] if f[4] in (0xFFFF1E00, 0xFFFAE600)) >= 10)
ticks(600); f2, _ = paint(S32(24))
check("after %d sweeps the history reaches the bottom row (y95)" % S32(48), S32(48) >= WF_ROWS and max(f[3] for f in f2) == 95)
check("waterfall history drawn under the bars, carrier in red",
      sum(1 for f in fills if f[0] == x21 and f[1] >= 26 and f[4] == 0xFFFF1E00) >= 2)
log.clear(); call(SYM["key_hook"], 0x555, 1, 2)
check("long press 0 again: scope off, no window", creates() == [] and S32(24) == 0 and S8(136) == 2)
ees = [l[1] for l in log if l[0] == "ee"]
check("scope off saved: settings byte 0x49 bit 7 cleared, written to EEPROM 0xe5", ees == [(0x9c + 0x49, 1, SET + 0x49, 1, V << 2)])
log.clear(); setctx(0); ticks(10)
check("scope off: no sweep, the meter still reads", "bk_setfreq" not in names() and "bk_read" in names())
log.clear(); call(SYM["key_hook"], 0x555, 1, 2)
check("long press 0 a third time: back to bars", creates() == [[0, 82, 160, 30]] and S8(136) == 0)
check("one VFO: no main screen rebuild", S8(138) == 0)
check("scope on saved again (bit 7 set)", [l[1] for l in log if l[0] == "ee"] == [(0x9c + 0x49, 1, SET + 0x49, 1, 0x80 | V << 2)])

print("--- 9. retune by two bars ---")
before = bytes(mu.mem_read(WF, WF_ROWS * NMAX))
mu.mem_write(RP + 0x13E + V * 44, struct.pack("<I", HOME + 2 * STEP))   # the selected VFO now has the new frequency
call(SYM["hf_hook"], HOME + 2 * STEP); setctx(0); tick()
after = bytes(mu.mem_read(WF, WF_ROWS * NMAX))
shifted = all(after[r * NMAX + i] == before[r * NMAX + i + 2] for r in range(WF_ROWS) for i in range(NMAX - 2))
check("scope recentres and the waterfall history moves two bars left", S32(32) == HOME + 2 * STEP and shifted)

print("--- 10. tunable marker ---")
def vfo(mode, hz): mu.mem_write(RP + 0x11F + V * 5, bytes([mode])); mu.mem_write(RP + 0x13E + V * 44, struct.pack("<I", hz))
def key(c, ev):
    mu.mem_write(MSG, struct.pack("<iI", 0, RP) + bytes(4) + bytes([c, ev]) + bytes(6)); log.clear()
    return call(SYM["wf_key"], MSG)
def F(): return struct.unpack("<I", bytes(mu.mem_read(RP + 0x13E + V * 44, 4)))[0]
mu.mem_write(RP + 0x300, bytes([0, 2, V, 0, 2]))
center = S32(32); vfo(2, center)
r = key(8, 3)
check("bars mode: Up goes to the stock handler", [l[1] for l in log if l[0] == "key"] == [(8, 3)] and r == 0x66)
call(SYM["key_hook"], 0x555, 1, 2); setctx(0); ticks(40)
check("waterfall shown again (long press 0)", S8(136) == 1 and S32(24))
mk0 = S8(52)
key(8, 3); key(8, 3); key(9, 3); key(8, 3)
check("Up x3, Down x1: marker +2 bars (%d -> %d), stock handler not called" % (mk0, S8(52)), S8(52) == mk0 + 2 and "key" not in names())
key(8, 1); key(8, 2)
check("press and long-press events are swallowed, marker unchanged", S8(52) == mk0 + 2 and "key" not in names())
key(10, 5); key(10, 5); key(10, 4)
check("knob in frequency mode: event 5 up, other events down (marker %d)" % S8(52), S8(52) == mk0 + 3 and "key" not in names())
setctx(0); ticks(30)
check("marker held by hand while sweeps run (%d sweeps)" % S32(48), S8(52) == mk0 + 3)
vfo(0, center); key(10, 5)
check("knob in channel mode: stock handler (changes channel)", [l[1] for l in log if l[0] == "key"] == [(10, 5)] and S8(52) == mk0 + 3)
key(4, 3)
check("Menu in channel mode: no retune", "key" not in names() and F() == center)
vfo(2, center); key(0x11, 3); key(0x12, 3); key(4, 3)
check("digits then Menu (keypad entry): every key, Menu too, goes to the stock handler",
      [l[1] for l in log if l[0] == "key"] == [(4, 3)] and S8(52) == mk0 + 3)
key(4, 3)
check("Menu without a marker move: stock (opens the menu), no retune", [l[1] for l in log if l[0] == "key"] == [(4, 3)] and F() == center)
key(8, 3); key(9, 3)
tgt = center + (mk0 + 3 - 18) * STEP
REC = RP + 0x12A + V * 44
mu.mem_write(RP + 0x1B6, struct.pack("<I", REC + 4)); mu.mem_write(REC + 0x18, struct.pack("<I", center + 600_000))   # TX +600k
key(4, 3); steps = [l[1] for l in log if l[0] == "key"]
tx = struct.unpack("<I", bytes(mu.mem_read(REC + 0x18, 4)))[0]
check("Menu tunes the VFO to the marker (%.4f MHz) with %d stock Up/Down steps (at most 3), TX offset kept" % (F() / 1e6, len(steps)),
      F() == tgt and 1 <= len(steps) <= 3 and all(s == ((8 if tgt > center else 9), 3) for s in steps)
      and tx - F() == 600_000 and bytes(mu.mem_read(MSG + 0xC, 2)) == bytes([4, 3]))
key(5, 3)
check("other keys go to the stock handler", [l[1] for l in log if l[0] == "key"] == [(5, 3)])

print("--- 11. dual / triple watch ---")
key(0x11, 3)
vfo(2, S32(28)); setctx(0); ticks(HOLD + 5)
OTHER = 446_006_250
log.clear(); call(SYM["hf_hook"], OTHER); ticks(5)
check("stock watch tunes another VFO: no hop, home and hold unchanged",
      "bk_setfreq" not in [n for n in names()][1:] and S32(28) == F() and S32(140) == 0)
log.clear(); call(SYM["hf_hook"], F()); ticks(8)
check("back on the selected VFO: sweeping again at once, no new hold", S32(140) == 0 and
      any(l[0] == "bk_setfreq" and l[1][0] != F() for l in log))
log.clear(); ticks(10)
n_wf = sum(1 for l in log if l[0] == "bk_read" and l[1][0] == 0x67) - 5    # D072: the meter's REG 0x67 read, every second tick
check("waterfall: 6 points per hop, as HA1G (%d reads in 10 ticks)" % n_wf, n_wf == 60)
log.clear(); call(SYM["hf_hook"], OTHER); tick(); call(SYM["hf_hook"], F()); tick()
check("one tick away on another VFO, then home: the next tick sweeps (no new quiet wait)",
      sum(1 for l in log if l[0] == "bk_read") >= 1 + 6)

print("--- 12. RX / TX panel colours ---")
mu.mem_write(LAYOUT, b"\x03"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
HDLG, MCTX = 0x77000, 0x20013000
mu.mem_write(0x20000294, struct.pack("<II", HDLG, MCTX))
log.clear(); call(SYM["key_hook"], 0x555, 1, 2)
check("3 VFOs, waterfall -> off: main screen rebuild due (cards grow)", S8(136) == 2 and S8(138) == 1)
log.clear(); setctx(0); tick()
check("rebuild on the next tick: stock close (GUI_EndDialog of the main dialog, handle cleared) and MainFrame(ctx, 0, 3, 0)",
      [(l[0], l[1][:2]) for l in log if l[0] in ("GUI_EndDialog", "MainFrame")] == [("GUI_EndDialog", [HDLG, 0]), ("MainFrame", [MCTX, 0])]
      and [l[1][2:4] for l in log if l[0] == "MainFrame"] == [[3, 0]] and S8(138) == 0 and S32_(0x20000294) == 0)
log.clear(); r = call(SYM["tpl_hook"], 0x080A9F08, 46, 0x08073C89, 0x55, 0, 16)
SKR = ADDON + 0x1800
def tpl_rows(a, n): return [struct.unpack_from("<Hhhhh", bytes(mu.mem_read(a + 28 * i + 8, 10))) for i in range(n)]
def joined(src, n):
    """D019: the RAM copy is src with every full-width card 1 px past both edges and 1 px over the next card"""
    got = tpl_rows(SKR, n); want = [struct.unpack_from("<Hhhhh", img, src - B + 28 * i + 8) for i in range(n)]
    cards = [w for w in want if 0x85e <= w[0] <= 0x861]     # D021: onto the soft key bar's top line too
    for g, w in zip(got, want):
        if w[0] == 0x861 and w[1] == 0:                       # D021: soft key bar's left line off screen
            if g != (w[0], -1, w[2], w[3] + 1, w[4]): return False
            continue
        if not (0x85e <= w[0] <= 0x860):
            if g != w: return False
            continue
        nxt = any(c[0] != w[0] and c[2] == w[2] + w[4] for c in cards)
        e = (w[0], -1 if w[1] == 0 and w[3] == 160 else w[1], w[2], 162 if w[1] == 0 and w[3] == 160 else w[3], w[4] + (1 if nxt else 0))
        if n == 18 and w[0] == 0x85e and e[2] == 0 and e[4] > 32: e = (e[0], e[1], 16, e[3], e[4] - 16)   # D021: line at y32
        if g != e: return False
    return True
def made(n): return [l[1][:2] for l in log if l[0] == "GUI_CreateDialogBox"] == [[SKR, n]]
check("scope off: the 3-VFO dialog is made from the full-height copy (D019: RAM copy with 1 px card joins)", made(46) and joined(F3, 46) and r == 0x4444)
log.clear(); call(SYM["tpl_hook"], 0x080A9B88, 32, 0x08073C89, 0x55, 0, 16)
check("scope off: the 2-VFO dialog too", made(32) and joined(F2, 32))
# D018: Soft Key Bar Hide (settings +0x97 bit 7) with the scope off: RAM copy, soft keys off screen, cards stretched
old97 = mu.mem_read(SET + 0x97, 1); mu.mem_write(SET + 0x97, bytes([old97[0] | 0x80]))
for tpl, n, src in ((0x080A9990, 18, 0x080A9990), (0x080A9B88, 32, F2), (0x080A9F08, 46, F3)):
    log.clear(); call(SYM["tpl_hook"], tpl, n, 0x08073C89, 0x55, 0, 16)
    rows = tpl_rows(SKR, n); src_rows = [struct.unpack_from("<Hhhhh", img, src - B + 28 * i + 8) for i in range(n)]
    sk = [r for r in rows if 0x861 <= r[0] <= 0x863]
    panels = [r for r in rows if r[0] in (0x85e, 0x85f, 0x860)]
    check("Soft Key Bar Hide, %d widgets: RAM copy used, Menu/Exit cells at y294, last card ends at row 112 (D028), nothing else below 112" % n,
          [l[1][:2] for l in log if l[0] == "GUI_CreateDialogBox"] == [[SKR, n]] and len(sk) == 3 and all(r[2] == 294 for r in sk)
          and max(r[2] + r[4] for r in panels) == 112 and all(r[2] + r[4] <= 112 for r in rows[1:] if r not in sk)
          and all(r[0] == q[0] for r, q in zip(rows, src_rows)))
mu.mem_write(SET + 0x97, bytes(old97))
log.clear(); call(SYM["tpl_hook"], 0x080A9990, 18, 0x08073C89, 0x55, 0, 16)
check("Soft Key Bar Show: 1-VFO template only gets the card joins", made(18) and joined(0x080A9990, 18))
mu.mem_write(0x20000294, struct.pack("<I", HDLG)); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
log.clear(); call(SYM["key_hook"], 0x555, 1, 2)
check("3 VFOs, off -> bars: bars page y82 160x30 and a rebuild due (cards shrink)", creates() == [[0, 82, 160, 30]] and S8(136) == 0 and S8(138) == 1)
log.clear(); call(SYM["tpl_hook"], 0x080A9F08, 46, 0x08073C89, 0x55, 0, 16)
check("scope on: the flash (compact) template, with the card joins", made(46) and joined(0x080A9F08, 46))
setctx(0); ticks(10); fills, texts = paint(S32(24))
check("3 VFOs, bars page inside 160x30, carrier tall", fills and all(0 <= f[0] <= f[2] < 160 and 0 <= f[1] <= f[3] < 30 for f in fills)
      and any(f[4] == 0xFF1E3C8C and f[3] == 19 and f[1] <= 10 for f in fills))   # D018: bars rows 0..19
fills, texts = paint(st["next"] - 1 if False else [h for h in st["wins"] if st["wins"][h][:4] == (0, 0, 160, 16)][-1])
check("2/3 VFOs: strip white with dark text, light empty bar", fills[0][:5] == [0, 0, 159, 15, 0xFFFFFFFF] and fills[1][4] == 0xFFB4C8E6)
for i, f in enumerate((145_000_000, 146_000_000, 147_000_000)): mu.mem_write(RP + 0x13E + i * 44, struct.pack("<I", f))
call(SYM["hf_hook"], 147_000_000)
setctx(2); log.clear(); tick()
bk = [l[1][:2] for l in log if l[0] == "HDR_SetBk"]; tc = [l[1][:2] for l in log if l[0] == "TXT_SetCol"]
check("receiving on VFO C: panel C header green, its 13 texts white", bk == [[0x10860, 0xFF00A000]] and len(tc) == 13 and all(c[1] == 0xFFFFFFFF for c in tc))
log.clear(); call(SYM["fill_hook"], 1, 2, 3, 4, 5, 6)
check("after the stock fill: panel C painted green again", [l[0] for l in log][:1] == ["PANEL_FILL"] and [l[1][:2] for l in log if l[0] == "HDR_SetBk"] == [[0x10860, 0xFF00A000]])
setctx(1); log.clear(); tick()
bk = [l[1][:2] for l in log if l[0] == "HDR_SetBk"]
check("transmitting: panel C back to stock, the selected VFO's panel (B) red", bk == [[0x10860, 0xFFFFFFFF], [0x1085f, 0xFFC80000]])
setctx(0); log.clear(); tick()
check("idle: panel B back to stock", [l[1][:2] for l in log if l[0] == "HDR_SetBk"] == [[0x1085f, 0xFFFFFFFF]])
log.clear(); call(SYM["bg_hook"], 1, 2, 3)
check("idle: the background wrapper only calls stock", [l[0] for l in log] == ["PANEL_BG"])

print("--- 13. Radio Setting -> 20 Band Scope ---")
check("list fill: count 21, last index 20, stock tables moved to the add-on's copies",
      dis(0x080821F6, 1) == ["cmp r5, #0x15"] and dis(0x0804B9A4, 1) == ["movs r0, #0x14"] and dis(0x0804B996, 1) == ["cmp.w sb, #0x15"]
      and all(dis(a, 1)[0].endswith("#0x15") for a in (0x0804B8B8, 0x0804B8F6, 0x0804B924, 0x0804B948))
      and struct.unpack_from("<3I", img, 0x080822B8 - B) == (0x2002D000, 0x2002D060, 0x200006B8)
      and struct.unpack_from("<I", img, 0x0804BA68 - B)[0] == 0x2002D060)
for i in range(19):
    mu.mem_write(0x200006BC + 4 * i, struct.pack("<I", 0x08001000 + i)); mu.mem_write(0x20000708 + 12 * i, struct.pack("<3I", 0, i, 0x08002001 + 2 * i))
log.clear(); call(SYM["rs_fill"], 0x891, 0x080D165C)
names_ = struct.unpack("<21I", bytes(mu.mem_read(0x2002D000, 84))); ent = struct.unpack("<63I", bytes(mu.mem_read(0x2002D060, 252)))
nm = [bytes(mu.mem_read(names_[i], 14)).split(b"\0")[0] for i in (19, 20)]
check("rs_fill: 19 stock items copied, items 20, 21 %s -> bs/th_module (Side Key PTT is no longer here), then the stock list font call" % [n.decode() for n in nm],
      names_[:19] == tuple(0x08001000 + i for i in range(19)) and all(ent[3 * i + 2] == 0x08002001 + 2 * i for i in range(19))
      and nm == [b"Band Scope", b"Theme"] and ent[57:59] == (0, 0) and ent[60:62] == (0, 0)
      and [ent[59], ent[62]] == [SYM["bs_module"] | 1, SYM["th_module"] | 1]
      and [l[1][:2] for l in log if l[0] == "LV_SetFont"] == [[0x891, 0x080D165C]])
mu.mem_write(SET + 0x97, b"\x03"); setctx(0)
CTXK = 0x20014000
def pg(ev, c=0, e=0):
    mu.mem_write(CTXK, bytes(12) + bytes([c, e])); log.clear()
    return call(SYM["bs_module"], CTXK, 0x0804B731, ev, 0)
pg(1)
check("open: a full screen page on the desktop", creates() == [[0, 0, 160, 128]] and st["wins"][st["next"]][4] == 0xDE5C)
PGW = st["next"]
fills, texts = paint(PGW)
check("page shows the title, 6 spans and Select / Exit (%s)" % texts[:3],
      texts[0] == "Band Scope" and texts[1:3] == ["Span", "Step"]
      and texts[3:15:2] == ["Off", "+/-90 kHz", "+/-112.5 kHz", "+/-180 kHz", "+/-225 kHz", "+/-450 kHz"]
      and texts[4:15:2] == ["", "5 kHz", "6.25 kHz", "10 kHz", "12.5 kHz", "25 kHz"]
      and texts[-2:] == ["Select", "Exit"])
cur = [f for f in fills if f[4] == 0xFF0000FF and f[1] > 16]
check("cursor on the saved span (+/-225 kHz, row 4)", len(cur) == 1 and cur[0][1] == 31 + 4 * 13 - 1)
pg(4, 9, 3); pg(4, 10, 5)
fills, _ = paint(PGW); cur = [f for f in fills if f[4] == 0xFF0000FF and f[1] > 16]
check("Down, then knob event 5: cursor two rows down, wrapping to row 0", len(cur) == 1 and cur[0][1] == 30)
pg(4, 5, 3)
check("Exit: page closed, Radio Setting re-opened, nothing saved",
      "WM_DeleteWin" in names() and [l[1] for l in log if l[0] == "RS_module"] == [[CTXK, 0, 3, 0]] and mu.mem_read(SET + 0x97, 1)[0] == 3 and not [l for l in log if l[0] == "ee"])
pg(1); pg(4, 8, 3); pg(4, 8, 3); log.clear(); pg(4, 4, 3)
ees = [l[1] for l in log if l[0] == "ee"]
check("Up x2, Select: +/-112.5 kHz saved (settings +0x97 = 0, EEPROM 0x133), Radio Setting re-opened",
      mu.mem_read(SET + 0x97, 1)[0] == 0 and ees == [(0x133, 1, SET + 0x97, 1, 0)] and [l[1] for l in log if l[0] == "RS_module"] == [[CTXK, 0, 3, 0]])
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
call(SYM["hf_hook"], HOME); setctx(0); ticks(HOLD + 10)
log.clear(); ticks(20)
offs = sorted(set(l[1][0] - HOME for l in log if l[0] == "bk_setfreq" and l[1][0] != HOME))
check("the sweep now uses 6.25 kHz steps (%+d..%+d Hz)" % (offs[0], offs[-1]) if offs else "the sweep runs", offs and all(o % 6250 == 0 for o in offs) and any(o % 12500 for o in offs))
fills, texts = paint(S32(24))
check("bars page labels -112.5k / +112.5k (%s)" % texts, texts[:2] == ["-112.5k", "+112.5k"])
pg(1); pg(4, 8, 3); pg(4, 8, 3); log.clear(); pg(4, 4, 3)
check("row 0 'Off': scope off saved (settings 0x49 bit 7 cleared)", S8(136) == 2 and (mu.mem_read(SET + 0x49, 1)[0] & 0x80) == 0)
pg(1); pg(4, 9, 3); pg(4, 9, 3); log.clear(); pg(4, 4, 3)
check("a span again: scope back on (bars)", S8(136) == 0 and (mu.mem_read(SET + 0x49, 1)[0] & 0x80) and mu.mem_read(SET + 0x97, 1)[0] == 0)
pg(1); log.clear(); pg(4, 6, 3)
check("key 6: page closed, straight to the main screen", [l[1][:3] for l in log if l[0] == "MainFrame"] == [[CTXK, 0, 3]])
check("keys with the page closed go back as not handled", pg(4, 9, 3) == 0xFFFFFFFF)

print("--- 14. Radio Setting -> 21 Theme ---")
def pgm(m, ev, c=0, e=0):
    mu.mem_write(CTXK, bytes(12) + bytes([c, e])); log.clear()
    return call(SYM[m], CTXK, 0x0804B731, ev, 0)
TH_PTR = 0x20003450; TH_STOCK = 0x080D8B78
mu.mem_write(TH_PTR, struct.pack("<I", TH_STOCK)); mu.mem_write(SET + 0x97, b"\x03"); setctx(0); tick()
check("Stock (settings +0x97 bits 5-6 = 0): the colour API pointer stays on the stock table", S32_(TH_PTR) == TH_STOCK)
TH_API = SYM["TH_API"]
check("TH_API = th_setcolor, th_setbk, stock SetDrawMode 0x08079c71",
      struct.unpack_from("<3I", img, TH_API - B)[2] == 0x08079C71 and all(x & 1 and CAVE < x < CAVE + len(cave) for x in struct.unpack_from("<2I", img, TH_API - B)))
pgm("th_module", 1); PGW = st["next"]; fills, texts = paint(PGW)
cur = [f for f in fills if f[4] == 0xFF0000FF and f[1] > 16]
check("Theme page: title, Stock / Dark / Tactical, Select / Exit, cursor on Stock (%s)" % texts,
      texts[0] == "Theme" and texts[1:4] == ["Stock", "Dark", "Tactical"] and texts[-2:] == ["Select", "Exit"] and len(cur) == 1 and cur[0][1] == 18)
pgm("th_module", 4, 9, 3); log.clear(); pgm("th_module", 4, 4, 3)
ees = [l[1] for l in log if l[0] == "ee"]
check("Down, Select: Dark saved in bits 5-6 (+0x97 = 0x23, span bits kept), API pointer -> TH_API, Radio Setting re-opened",
      mu.mem_read(SET + 0x97, 1)[0] == 0x23 and ees == [(0x133, 1, SET + 0x97, 1, 0x23)] and S32_(TH_PTR) == TH_API
      and [l[1] for l in log if l[0] == "RS_module"] == [[CTXK, 0, 3, 0]])
def tmap(c, bgp=0): return call(SYM["th_map"], c, bgp)
w, k, blue, red = tmap(0xFFFFFFFF, 1), tmap(0xFF000000), tmap(0xFF0000FF, 1), tmap(0xFFC80000, 1)
lum = lambda c: ((c >> 16) & 255) + ((c >> 8) & 255) + (c & 255)
check("Dark: white background -> dark (%#x), black text -> light (%#x), white text stays light (%#x)" % (w, k, tmap(0xFFFFFFFF)),
      lum(w) < 120 and lum(k) > 500 and lum(tmap(0xFFFFFFFF)) > 600)
check("Dark: blue / red backgrounds keep their hue, darker (%#x, %#x)" % (blue, red),
      (blue & 255) > ((blue >> 16) & 255) and ((red >> 16) & 255) > (red & 255) and lum(blue) < 255 * 3 // 2)
check("signature: a mapped colour is not mapped again; tags 0xFD final, 0xFE background rule; alpha 0x01..0xFC untouched",
      tmap(w) == w and tmap(k, 1) == k and tmap(0xFD123456) == 0xFF123456 and tmap(0xFEFFFFFF) == w and tmap(0x80FFFFFF) == 0x80FFFFFF)
check("D020: alpha-0 stock colours (0xFFFFFF, black 0) are themed like alpha 0xFF ones",
      tmap(0x00FFFFFF, 1) == tmap(0xFFFFFFFF, 1) and tmap(0x00000000) == tmap(0xFF000000) and tmap(0x00000000, 1) == tmap(0xFF000000, 1)
      and tmap(0x00FFFFFF, 1) >> 24 == 0xFF and tmap(0x00FFFFFF, 1) & 0xFFFFFF != 0xFFFFFF)
seen = []
STUBS2 = {0x08079ABC: "SETCOLOR", 0x08079A04: "SETBK", 0x08026D78: "C2I"}
for a, n in STUBS2.items(): mu.hook_add(UC_HOOK_CODE, stub(n, lambda a_, s_: a_[0]), begin=a, end=a)
log.clear(); call(struct.unpack_from("<I", img, TH_API - B)[0], 0xFFFFFFFF); call(struct.unpack_from("<I", img, TH_API - B + 4)[0], 0xFFFFFFFF)
r = call(SYM["th_pal"], 0xFF000000)
check("th_setcolor / th_setbk / th_pal pass the mapped colour to the stock SetColor 0x08079abc / SetBkColor 0x08079a04 / Color2Index 0x08026d78",
      [(l[0], l[1][0]) for l in log if l[0] in STUBS2.values()] == [("SETCOLOR", tmap(0xFFFFFFFF)), ("SETBK", w), ("C2I", k)] and r == k)
check("bitmap palette loop 0x080272c0 calls th_pal", dis(0x080272C0, 1) == ["bl #%#x" % SYM["th_pal"]])
check("D045: icon draw literals 0x0806d2c4 / 0x0806d2e4 point at th_bi565 / th_bim565 (were 0x08027305 / 0x08027335)",
      [struct.unpack_from("<I", img, a - B)[0] for a in (0x0806D2C4, 0x0806D2E4)] == [SYM["th_bi565"] | 1, SYM["th_bim565"] | 1])
fills, _ = paint([h for h in st["wins"] if st["wins"][h][:4] == (0, 0, 160, 16)][-1])
check("Dark: our strip fills are tagged for the background rule (alpha 0xFE), empty bar a final colour (0xFD)",
      fills[0][4] >> 24 == 0xFE and fills[1][4] >> 24 == 0xFD)
fills, _ = paint(S32(24)) if S32(24) else ([], [])
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
setctx(0); ticks(20); fills, _ = paint(S32(24))
check("Dark: waterfall page background and history are final colours (stay dark), Dark palette",
      S8(136) == 1 and fills[0][4] == 0xFD000000 and all(f[4] >> 24 == 0xFD for f in fills if f[1] >= 26))
pgm("th_module", 1); pgm("th_module", 4, 8, 3); pgm("th_module", 4, 4, 3)
check("Up, Select: back to Stock, stock colour table restored", mu.mem_read(SET + 0x97, 1)[0] == 0x03 and S32_(TH_PTR) == TH_STOCK)
check("Stock: th_map passes colours through", tmap(0xFFFFFFFF, 1) == 0xFFFFFFFF and tmap(0xFF123456) == 0xFF123456)

# D021: other stock dialogs (menus) through dlgbox_hook: themed -> RAM copy with full-width widgets at x -1, w 162
MENU_TPL = 0x080AE6F0
old97 = mu.mem_read(SET + 0x97, 1)
mu.mem_write(SET + 0x97, b"\x00"); log.clear(); call(SYM["dlgbox_hook"], MENU_TPL, 4, 0x08073C89, 0x55, 0, 0)
check("D021 Stock: a menu dialog is made from the stock template", [l[1][:2] for l in log if l[0] == "GUI_CreateDialogBox"] == [[MENU_TPL, 4]])
mu.mem_write(SET + 0x97, b"\x20"); log.clear(); call(SYM["dlgbox_hook"], MENU_TPL, 4, 0x08073C89, 0x55, 0, 0)
DLG = ADDON + 0x2000
rows = [struct.unpack_from("<Hhhhh", bytes(mu.mem_read(DLG + 28 * i + 8, 10))) for i in range(4)]
check("D021 Dark: menu dialog from the RAM copy; title, list, soft keys at x -1 w 162, window and y/h unchanged (%s)" % rows,
      [l[1][:2] for l in log if l[0] == "GUI_CreateDialogBox"] == [[DLG, 4]]
      and rows == [(0x800, 0, 0, 160, 128), (0x85d, -1, 0, 162, 16), (0x891, -1, 16, 162, 95), (0x861, -1, 110, 162, 18)])
mu.mem_write(SET + 0x97, bytes(old97))
print("--- 15. Radio Setting -> SideKey Setting -> 9 Side Key PTT ---")
check("SideKey Setting: list fill calls kf_fill, reads the add-on's copies, 11 rows",
      dis(0x080876DE, 1) == ["bl #%#x" % SYM["kf_fill"]] and dis(0x08087748, 1) == ["cmp r5, #0xb"]
      and struct.unpack_from("<3I", img, 0x08087824 - B) == (0x2002D240, 0x2002D480, 0x2002D200))
check("SideKey Setting key handler 0x08045778: entries from KF_ENT, wrap / digit limits 9, last item 8",
      struct.unpack_from("<I", img, 0x080459A8 - B)[0] == 0x2002D480
      and [dis(a, 1)[0] for a in (0x080457F8, 0x08045836, 0x08045864, 0x08045888, 0x080458D6, 0x080458E4)]
      == ["movs r0, #0xb", "cmp r0, #0xb", "cmp r0, #0xb", "movs r0, #0xb", "cmp.w r8, #0xb", "movs r0, #0xa"])
for i in range(8):
    mu.mem_write(0x20001008 + 4 * i, struct.pack("<I", 0x08003000 + i)); mu.mem_write(0x20001028 + 4 * i, struct.pack("<I", 0x08003100 + i))
    mu.mem_write(0x20001048 + 12 * i, struct.pack("<3I", 0, i, 0x08004001 + 2 * i))
log.clear(); call(SYM["kf_fill"], 0x891, 0x080D165C)
kn = struct.unpack("<9I", bytes(mu.mem_read(0x2002D200, 36))); kc = struct.unpack("<9I", bytes(mu.mem_read(0x2002D240, 36)))
ke = struct.unpack("<33I", bytes(mu.mem_read(0x2002D480, 132)))
kn11 = struct.unpack("<11I", bytes(mu.mem_read(0x2002D200, 44)))
check("kf_fill: item 10 Soft Key Bar -> sk_module, item 11 PTT Delay -> pd_module (D024)",
      bytes(mu.mem_read(kn11[10], 10)).split(b"\0")[0] == b"PTT Delay" and ke[30:32] == (0, 0) and ke[32] == SYM["pd_module"] | 1
      and ke[29] == SYM["sk_module"] | 1)
nm9 = bytes(mu.mem_read(kn[8], 14)).split(b"\0")[0]
check("kf_fill: 8 stock items copied (both languages), item 9 '%s' -> pp_module, then the stock list font call" % nm9.decode(),
      kn[:8] == tuple(0x08003000 + i for i in range(8)) and kc[:8] == tuple(0x08003100 + i for i in range(8)) and kc[8] == kn[8]
      and all(ke[3 * i + 2] == 0x08004001 + 2 * i for i in range(8)) and nm9 == b"Side Key PTT" and ke[24:26] == (0, 0)
      and ke[26] == SYM["pp_module"] | 1 and [l[1][:2] for l in log if l[0] == "LV_SetFont"] == [[0x891, 0x080D165C]])
pgm("pp_module", 1); PGW = st["next"]; fills, texts = paint(PGW)
check("Side Key PTT page: Off / On, cursor on Off (%s)" % texts, texts[0] == "Side Key PTT" and texts[1:3] == ["Off", "On"])
pgm("pp_module", 4, 9, 3); log.clear(); pgm("pp_module", 4, 4, 3)
check("Down, Select: On saved in bits 3-4 = 01 (+0x97 = 0x0b)", mu.mem_read(SET + 0x97, 1)[0] == 0x0B and [l[1][4] for l in log if l[0] == "ee"] == [0x0B])
RAW = 0x20016000
COUNT = 0x20002758
O_HDLG, O_PGW, O_HS, O_MODE, O_BLK, O_PKEY = 0x84, 0xa4, 0x18, 0x88, 0xd7, 0xaf   # st_t offsets (D038)
D38 = {"main": True}
def on_main():
    if D38["main"]:
        mu.mem_write(0x20000294, struct.pack("<I", 0x99)); mu.mem_write(ADDON + O_HDLG, struct.pack("<I", 0x99))
        mu.mem_write(ADDON + O_PGW, bytes(4)); mu.mem_write(ADDON + O_HS, bytes(4))
def raw(k, ev): on_main(); mu.mem_write(RAW, bytes([0, k, 0, 0]) + struct.pack("<I", ev))
def side(k, ev, lay=2, n=None, mode=0):
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(COUNT, bytes([lay if n is None else n])); mu.mem_write(RP + 0xC, bytes([mode]))
    raw(k, ev); mu.mem_write(MSG, struct.pack("<iI", 0, RP) + bytes(4) + bytes([0, 0])); log.clear()
    r = call(SYM["side_ptt"], RAW, MSG); return r, struct.unpack("<H", bytes(mu.mem_read(MSG + 0xC, 2)))[0]
def ptt(code, cur): return call(SYM["ptt_target"], code, cur)
STUBS[0x080224E4] = None
mu.hook_add(UC_HOOK_CODE, stub("PTT_COUNT", lambda a, s: mu.mem_read(COUNT, 1)[0]), begin=0x080224E4, end=0x080224E4)
check("one VFO: side keys are stock", side(0x14, 1, 1, 1) == (0, 0) and side(0x15, 1, 1, 1) == (0, 0))
check("top key (0x13) is never PTT", side(0x13, 1, 3)[0] == 0)
r = side(0x14, 1, 2)
check("2 VFOs, SK1 down: Prog PTT press (code 0xe, event 1)", r == (2, 0x10E))
check("... the PTT handler keys VFO B (ptt_target(0xe, A) = 1)", ptt(0xE, 0) == 1)
check("SK1 long press while held: swallowed", side(0x14, 2, 2)[0] == 1)
check("SK1 release: Prog PTT release (0x30e)", side(0x14, 3, 2) == (2, 0x30E))
check("SK1 release again (not held): stock", side(0x14, 3, 2)[0] == 0)
check("2 VFOs, SK2 down: stock (no third card)", side(0x15, 1, 2)[0] == 0)
r = side(0x15, 1, 3)
check("3 VFOs, SK2 down: Prog PTT, keys VFO C", r == (2, 0x10E) and ptt(0xE, 0) == 2)
check("view changed to one VFO while SK2 is held: its release still ends TX (0x40e)", side(0x15, 4, 1, 1) == (2, 0x40E))
mu.mem_write(LAYOUT, b"\x03"); mu.mem_write(COUNT, b"\x03")
check("main PTT (0xd) keys VFO A in the 2/3-VFO views", ptt(0xD, 2) == 0)
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(COUNT, b"\x01")
check("... one VFO: main PTT on the selected VFO", ptt(0xD, 0) == 0 and ptt(0xD, 1) == 1)
mu.mem_write(LAYOUT, b"\x02"); mu.mem_write(COUNT, b"\x02")
check("stock Prog PTT (top key function) still keys the next VFO", ptt(0xE, 1) == 0 and ptt(0xE, 0) == 1)
check("other TX codes keep the selected VFO", ptt(0xF, 1) == 1)
check("Emergency (radio[0xc] 4) / Weather Alert (8): side keys stock", side(0x14, 1, 2, mode=4)[0] == 0 and side(0x14, 1, 2, mode=8)[0] == 0)
raw(0x14, 1); mu.mem_write(RP + 0xC, b"\0")
check("key lock: side_pass lets an SK1 down through when it would transmit", call(SYM["side_pass"], RAW, RP) == 1)
raw(0x14, 3)
check("... and not a release of a key that is not held", call(SYM["side_pass"], RAW, RP) == 0)
side(0x14, 1, 2); raw(0x14, 3)
check("... but the release of a held key, so TX always ends", call(SYM["side_pass"], RAW, RP) != 0)
side(0x14, 3, 2)
# D038: side keys never transmit off the main screen (menu up: MAIN_HDLG 0; Tempest page; waterfall)
print("--- 15b. D038: side keys off the main screen ---")
def ctx(kind):
    D38["main"] = kind == "main"; mu.mem_write(ADDON + O_BLK, b"\0")
    mu.mem_write(0x20000294, struct.pack("<I", 0x99)); mu.mem_write(ADDON + O_HDLG, struct.pack("<I", 0x99))
    mu.mem_write(ADDON + O_PGW, bytes(4)); mu.mem_write(ADDON + O_HS, bytes(4)); mu.mem_write(ADDON + O_MODE, b"\0")
    if kind == "menu": mu.mem_write(0x20000294, bytes(4))
    if kind == "page": mu.mem_write(ADDON + O_PGW, struct.pack("<I", 0x77))
    if kind == "wf": mu.mem_write(ADDON + O_HS, struct.pack("<I", 0x66)); mu.mem_write(ADDON + O_MODE, b"\1")
    if kind == "bars": mu.mem_write(ADDON + O_HS, struct.pack("<I", 0x66))
def skf(top=(0, 0), sk1=(0, 0), sk2=(0, 0)): mu.mem_write(SET + 0x1A, bytes(top + sk1 + sk2))
skf()
for kind in ("menu", "page", "wf"):
    ctx(kind)
    check("%s: Side Key PTT SK1 / SK2 down in 3 VFOs: not PTT (stock, function not Prog PTT)" % kind,
          side(0x14, 1, 3)[0] == 0 and side(0x15, 1, 3)[0] == 0)
    skf(sk1=(0x1F, 0)); r1 = side(0x14, 1, 3)[0]; r2 = side(0x14, 2, 3)[0]; r3 = side(0x14, 3, 3)[0]; r4 = side(0x14, 1, 3)[0]
    check("%s: SK1 short = stock Prog PTT: down, long, release swallowed; blocked again on the next press" % kind,
          (r1, r2, r3, r4) == (1, 1, 1, 1))
    side(0x14, 3, 3)
    skf(sk2=(0, 0x1F)); r1 = side(0x15, 1, 3)[0]; r2 = side(0x15, 2, 3)[0]; r4 = side(0x15, 4, 3)[0]; r5 = side(0x15, 4, 3)[0]
    check("%s: SK2 long = Prog PTT: down stock, long + its release swallowed, then free" % kind, (r1, r2, r4, r5) == (0, 1, 1, 0))
    skf(top=(0x1F, 0x1F)); r1 = side(0x13, 1, 3)[0]; r3 = side(0x13, 3, 3)[0]
    check("%s: top key Prog PTT swallowed" % kind, (r1, r3) == (1, 1))
    skf(sk1=(0x05, 0x06))
    check("%s: SK1 with a non-PTT function: stock" % kind, side(0x14, 1, 3)[0] == 0 and side(0x14, 3, 3)[0] == 0)
    skf()
for kind in ("main", "bars"):
    ctx(kind); skf(sk1=(0x1F, 0))
    check("%s: stock Prog PTT on SK1 in one VFO passes to stock" % kind, side(0x14, 1, 1, 1)[0] == 0 and side(0x14, 3, 1, 1)[0] == 0)
    check("%s: Side Key PTT SK2 in 3 VFOs still keys (0x10e), release 0x30e" % kind, side(0x15, 1, 3) == (2, 0x10E) and side(0x15, 3, 3) == (2, 0x30E))
    skf()
ctx("main"); side(0x15, 1, 3); ctx("menu"); D38["main"] = False
check("SK2 held as Side Key PTT when the screen leaves main: its release still ends TX", side(0x15, 3, 3) == (2, 0x30E))
ctx("page"); mu.mem_write(LAYOUT, b"\x03"); mu.mem_write(COUNT, b"\x03"); raw(0x14, 1); mu.mem_write(RP + 0xC, b"\0")
check("key lock on a page: side_pass does not pass an SK1 down", call(SYM["side_pass"], RAW, RP) == 0)
ctx("main"); skf()
# glue: run it with the stock continuation addresses as stops
stops = {0x08039290: "translator return (mov r0, r8)", 0x08039070: "translator stock dispatch", 0x08039054: "translator locked path (after the covered ldr r0, [r5, #4])",
         0x0802E9E8: "dispatcher: call translator", 0x0802E9F6: "dispatcher: skip translator", 0x0802C79E: "PTT: TX on r6"}
land = {}
def stop(uc, addr, size, ud): land["at"] = addr; uc.emu_stop()
for a in stops: mu.hook_add(UC_HOOK_CODE, stop, begin=a, end=a)
def glue(at, regs):
    land.clear()
    for r_, v in regs.items(): mu.reg_write(r_, v)
    mu.reg_write(UC_ARM_REG_SP, SP0); mu.emu_start(at | 1, RET, count=200000)
    return land.get("at"), R(UC_ARM_REG_R8), R(UC_ARM_REG_R6)
def g_tr(k, ev, lockres, lay=2):
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(COUNT, bytes([lay])); raw(k, ev)
    mu.mem_write(MSG, struct.pack("<iI", 0, RP) + bytes(8))
    return glue(0x08039050, {UC_ARM_REG_R0: lockres, UC_ARM_REG_R4: RAW, UC_ARM_REG_R5: MSG, UC_ARM_REG_R8: 0x55})
a_, r8, _ = g_tr(0x14, 1, 1)
check("translator glue, not locked, SK1 down: returns 1 (msg filled, r8 = 1)", a_ == 0x08039290 and r8 == 1)
a_, r8, _ = g_tr(0x14, 2, 1)
check("... SK1 long press while held: returns 0 (swallowed)", a_ == 0x08039290 and r8 == 0)
a_, r8, _ = g_tr(0x14, 3, 0)
check("locked, SK1 release of a held key: still a PTT release", a_ == 0x08039290 and r8 == 1)
a_, r8, _ = g_tr(0x16, 1, 1)
check("not locked, another key: stock dispatch at 0x08039070", a_ == 0x08039070 and r8 == 0x55)
a_, r8, _ = g_tr(0x16, 1, 0)
check("D039 locked, another key: stock lock path at 0x08039054 with r0 = [r5 + 4] (radio), not the middle of the b.w", a_ == 0x08039054 and R(UC_ARM_REG_R0) == RP)
a_, r8, _ = g_tr(0x14, 1, 0, lay=1)
check("locked, one VFO, SK1: stock lock path, r0 = radio", a_ == 0x08039054 and R(UC_ARM_REG_R0) == RP)
def g_kd(mode, k, ev, rs=0, lay=2):
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(COUNT, bytes([lay])); raw(k, ev); mu.mem_write(RP + 0xC, bytes([rs]))
    return glue(0x0802E9DE, {UC_ARM_REG_R0: mode, UC_ARM_REG_R5: RAW, UC_ARM_REG_R6: RP})[0]
check("dispatcher glue: lock mode 0 / 1 -> translator", g_kd(0, 0x16, 1) == 0x0802E9E8 and g_kd(1, 0x16, 1) == 0x0802E9E8)
check("... lock mode 2: another key skipped, SK1 PTT down passed", g_kd(2, 0x16, 1) == 0x0802E9F6 and g_kd(2, 0x14, 1) == 0x0802E9E8)
check("... Weather Alert (radio[0xc] 8): skipped, side keys too (stock rule)", g_kd(0, 0x14, 1, rs=8) == 0x0802E9F6)
def g_ptt(code, cur, lay=2):
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(COUNT, bytes([lay]))
    return glue(0x0802C768, {UC_ARM_REG_R5: code, UC_ARM_REG_R6: cur})
a_, _, r6 = g_ptt(0xD, 1)
check("PTT glue: main PTT in 2 VFOs -> TX on VFO A at 0x0802c79e", a_ == 0x0802C79E and r6 == 0)
a_, _, r6 = g_ptt(0xE, 1)
check("... stock Prog PTT -> next VFO", a_ == 0x0802C79E and r6 == 0)
# D014: side-key PTT with the screen dark (glue 0x0803f2f2 in the Mmi task)
for a, n in ((0x0803F2F8, "dark: stock light-up path"), (0x0803F32C, "lit: stock path"), (0x0803F448, "dispatch")):
    stops[a] = n; mu.hook_add(UC_HOOK_CODE, stop, begin=a, end=a)
VT, LIGHT = 0x20017000, 0x08000F01
mu.mem_write(RP + 0xF9, struct.pack("<I", VT)); mu.mem_write(VT + 0x10, struct.pack("<I", LIGHT))
mu.hook_add(UC_HOOK_CODE, stub("LIGHT"), begin=LIGHT & ~1, end=LIGHT & ~1)
mu.mem_write(SET + 0x55, b"\x50")
def g_dark(k, ev, lit, lay=2):
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(COUNT, bytes([lay])); mu.mem_write(RP + 0xC, b"\0")
    mu.mem_write(RP + 8, bytes([0x80 if lit else 0])); mu.mem_write(SP0 + 8, bytes([1, k, 0, 0]) + struct.pack("<I", ev))
    log.clear(); return glue(0x0803F2F2, {UC_ARM_REG_R4: RP})[0]
check("Mmi task glue at 0x0803f2f2 is b.w + nop", dis(0x0803F2F2, 2)[1] == "nop")
check("screen lit: stock path", g_dark(0x14, 1, 1) == 0x0803F32C and not [l for l in log if l[0] == "LIGHT"])
check("screen dark, SK1 down as PTT (2 VFOs, Side Key PTT on): screen lit (level settings[0x55] >> 4) and the key dispatched",
      g_dark(0x14, 1, 0) == 0x0803F448 and [l[1][:2] for l in log if l[0] == "LIGHT"] == [[RP, 5]])
check("screen dark, SK1 in 1 VFO: stock (light only)", g_dark(0x14, 1, 0, lay=1) == 0x0803F2F8 and not [l for l in log if l[0] == "LIGHT"])
check("screen dark, another key: stock", g_dark(0x16, 1, 0) == 0x0803F2F8)
check("screen dark, SK1 release: stock", g_dark(0x14, 3, 0) == 0x0803F2F8)
# D014: Scope/Waterfall side-key function
for a, n in ((0x08010200, "open: continue"), (0x08045ACA, "select: stock switch"), (0x08045B8E, "select: save"), (0x080392A0, "translator: stock")):
    stops[a] = n; mu.hook_add(UC_HOOK_CODE, stop, begin=a, end=a)
EN = [0x08000E00 + 0x10 * i for i in range(17)]; CN = [0x08000F00 + 4 * i for i in range(17)]
mu.mem_write(0x200010BC, struct.pack("<17I", *EN)); mu.mem_write(0x20001100, struct.pack("<17I", *CN))
def g_open(cur, row, count):
    mu.mem_write(0x20001218, bytes([cur])); mu.mem_write(0x200010B4, struct.pack("<H", row)); mu.mem_write(0x200010BA, bytes([count]))
    a_ = glue(0x080101FC, {})[0]
    return a_, struct.unpack("<H", bytes(mu.mem_read(0x200010B4, 2)))[0], mu.mem_read(0x200010BA, 1)[0], R(UC_ARM_REG_R0)
a_, row, cnt, r0 = g_open(0x0F, 3, 17)
FNN = struct.unpack("<18I", bytes(mu.mem_read(0x2002D300, 72)))
check("function list open: Monitor stays row 3, 18 rows, r0 = row for the stock code (%#x)" % a_, (a_, row, cnt, r0) == (0x08010200, 3, 18, 3))
check("... names: 16 stock, then Scope/Waterfall, then Prog Ptt", list(FNN[:16]) == EN[:16] and FNN[17] == EN[16]
      and bytes(mu.mem_read(FNN[16], 16)).split(b"\0")[0] == b"Scope/Waterfall")
check("... id 0x28 opens on row 16", g_open(0x28, 0, 17)[1:3] == (16, 18))
check("... Prog Ptt (row 16) opens on row 17", g_open(0x1F, 16, 17)[1] == 17)
check("... an item without Prog Ptt: 17 rows, Scope/Waterfall last", g_open(0x28, 0, 16)[1:3] == (16, 17))
def g_sel(row):
    mu.mem_write(0x200010B4, struct.pack("<H", row)); mu.mem_write(0x20001218, b"\x77")
    a_ = glue(0x08045AC2, {}); return a_[0], R(UC_ARM_REG_R0), mu.mem_read(0x20001218, 1)[0]
check("select row 16: id 0x28 saved through the stock save", g_sel(16)[0::2] == (0x08045B8E, 0x28))
check("select row 17 (Prog Ptt): stock switch with row 16", g_sel(17)[:2] == (0x08045ACA, 16))
check("select row 3: stock switch with row 3", g_sel(3)[:2] == (0x08045ACA, 3))
check("list callback reads our names and rows", [struct.unpack("<I", img[a - B:a - B + 4])[0] for a in (0x08087A84, 0x08087A88, 0x08087A8C)]
      == [0x2002D350, 0x2002D3A0, 0x2002D300])
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
m0 = S8(136); mu.mem_write(MSG, bytes(0xC) + bytes([0, 3]))
a_ = glue(0x0803929C, {UC_ARM_REG_R0: 0x28, UC_ARM_REG_R1: MSG, UC_ARM_REG_LR: RET | 1})[0]
check("translator id 0x28, short press: scope cycles (%d -> %d), no stock key code" % (m0, S8(136)), S8(136) == (m0 + 1) % 3 and a_ is None)
check("translator other id: stock (push and continue at 0x080392a0)", glue(0x0803929C, {UC_ARM_REG_R0: 0x0F, UC_ARM_REG_R1: MSG})[0] == 0x080392A0)
# D014: main screen frequencies with 4 decimals
check("4 decimals: all six main screen formatters divide by 100", all(dis(a, 1) == ["movs r0, #0x64"] for a in (0x08048302, 0x08049084, 0x08049498, 0x08048468, 0x0804858C, 0x080488EA)))
check("... and print %03d.%04d", all(img[a - B:a - B + 10] == b"%03d.%04d\0" for a in (0x0804839C, 0x08049138, 0x080494EC)))
pgm("pp_module", 1); pgm("pp_module", 4, 8, 3); pgm("pp_module", 4, 4, 3)
check("Side Key PTT Off: saved (+0x97 = 0x03), SK1 is stock again", mu.mem_read(SET + 0x97, 1)[0] == 0x03 and side(0x14, 1, 2)[0] == 0)
mu.mem_write(LAYOUT, b"\x02"); mu.mem_write(COUNT, b"\x02")
check("... and main PTT keys the selected VFO", ptt(0xD, 1) == 1)

print("--- 16. D013: TX strip, RX badge, waterfall single-VFO only ---")
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
def strip(): return paint([h for h in st["wins"] if st["wins"][h][:4] == (0, 0, 160, 16)][-1])
TREC = 0x20016000
mu.mem_write(TREC, bytes(0x40)); mu.mem_write(RP + 0x1B6, struct.pack("<I", TREC))
mu.mem_write(RP + 0x14, struct.pack("<H", 2600)); mu.mem_write(0x200029FB, b"XXXX\0\0")
for lvl, w in ((0, 30), (1, 60), (2, 90), (3, 120)):
    # power = +0x0f bits 3-2 (bandwidth bits 1-0 and the high bits set around it); +0x1d (txPermit, what HA2 builds up
    # to v1.2.0 wrongly read) set to the opposite level, and the RP record to Low, so a wrong byte or record fails
    setctx(1); mu.mem_write(CHAN + 0x0F, bytes([0xF3 | lvl << 2])); mu.mem_write(CHAN + 0x1D, bytes([(3 - lvl) << 6]))
    mu.mem_write(TREC + 0x0F, b"\0"); tick(); fills, texts = strip()
    red = [f for f in fills if f[4] == 0xFFE02020 and f[1] == 1]
    check("TX, power level %d: red bar %d px, labels %s, battery %s, TX badge" % (lvl, w, texts[:4], texts[4] if len(texts) > 4 else None),
          red and red[0][2] - red[0][0] + 1 == w and texts[:4] == ["L", "M", "H", "UH"] and texts[-1] == "TX"
          and texts[4] == "7.78V" and any(f[:5] == [136, 8, 158, 15, 0xFFE02020] for f in fills)
          and all(0 <= f[0] <= f[2] < 160 and 0 <= f[1] <= f[3] < 16 for f in fills))
mu.mem_write(0x200029FB, b"MNOP" + struct.pack("<H", 0x9E9 + 100))
setctx(0); tick(); setctx(1); tick(); fills, texts = strip()
check("battery calibration (cal 0x9e9+100 lowers raw by 100): %s" % texts[4], texts[4] == "7.49V")
mu.mem_write(0x200029FB, b"XXXX")
setctx(2); tick(); fills, texts = strip()
check("RX: green badge with the VFO letter (%s), S-meter back" % texts[-1], texts[-1] == "RXB" and texts[0] == "1"
      and any(f[4] == 0xFF00A000 and f[1] == 8 and f[3] == 15 for f in fills))
setctx(0); tick(); fills, texts = strip()
check("quiet: no badge", not any(t.startswith("RX") or t == "TX" for t in texts))
mu.mem_write(LAYOUT, b"\x02"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
seen = []
for _ in range(4):
    call(SYM["key_hook"], 0x555, 1, 2); seen.append(S8(136))
check("2 VFOs: long press 0 cycles Bars -> Off only (%s)" % seen, 1 not in seen and set(seen) == {0, 2})
mu.mem_write(LAYOUT, b"\x01"); call(SYM["dlg_hook"], MSG)
while S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
mu.mem_write(LAYOUT, b"\x03"); log.clear(); call(SYM["dlg_hook"], MSG)
check("'#' from the waterfall to 3 VFOs: bars page instead", S8(136) == 0 and [0, 82, 160, 30] in creates())

print("--- 17. D015: CTCSS / DCS tone tag ---")
# D032: the single-view tag is now a card window (section 27); here the label comes from the add-on state, as tone_label
st["noitem"] = True
def U16(o): return struct.unpack("<H", bytes(mu.mem_read(ADDON + o, 2)))[0]
def lab():
    kind, val, warn, rxt, on, none = S8(0xb4), U16(0xb8), S8(0xb6), S8(0xb7), U16(0xbe), S8(0xf9)
    if rxt and not warn: t = None
    elif kind == 1: t = "CTC %d.%d" % (val // 10, val % 10)
    elif kind >= 2: t = "DCS %o%s" % (val, "N" if kind == 2 else "I"); t = "DCS %03o%s" % (val, "N" if kind == 2 else "I")
    elif on and none: t = "No tone"
    else: t = None
    return ([t] if t else []), warn == 2
def strip_has_tag():
    _, texts = strip(); return any(t.startswith(("CTC", "DCS", "No t")) for t in texts)
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
TK = 0x20002D3C
def ms(t): mu.mem_write(TK, struct.pack("<I", t))
def chan_tone(b18, b19): mu.mem_write(CHAN + 0x18, bytes([b18, b19]))
def rx_tick(t):
    ms(t); mu.mem_write(CTX + 0xE, b"\2"); tick()
setctx(0); ms(1000); tick()
chan_tone(0, 0); BKREG.clear(); BKREG[0x51] = 0x0000; BKREG[0x69] = 0x8000; BKREG[0x68] = 0x8000
setctx(2); rx_tick(1100)
check("RX, no tone on the channel: REG_51 put in scan mode (0x300)", BKREG.get(0x51) == 0x300)
BKREG[0x68] = round(1413 * 10000 / 0x12EB)
rx_tick(1200); texts, amb = lab()
check("CTCSS 141.3 heard: green 'CTC 141.3' (%s), not on the meter strip any more (D032)" % texts,
      texts == ["CTC 141.3"] and not amb and not strip_has_tag())
w = call(0x080677A8, 0o23, 0)
BKREG[0x69] = (w >> 12) & 0xFFF; BKREG[0x6A] = w & 0xFFF
rx_tick(1300); texts, _ = lab()
check("DCS 023N, one read: not shown yet (false DCS: 3 reads over 300 ms) (%s)" % texts, not any("DCS" in t for t in texts))
rx_tick(1450); rx_tick(1600); texts, _ = lab()
check("DCS 023N heard (3 reads over 300 ms): 'DCS 023N' (%s)" % [t for t in texts if "DCS" in t], "DCS 023N" in texts)
wi = call(0x080677A8, 0o23, 1)
BKREG[0x69] = (wi >> 12) & 0xFFF; BKREG[0x6A] = wi & 0xFFF
rx_tick(1700); rx_tick(1850); rx_tick(2000); texts, _ = lab()
check("DCS 023I heard: shown as its twin 047N (%s)" % [t for t in texts if "DCS" in t], "DCS 047N" in texts)
setctx(0); ms(2100); tick(); ms(2800); tick()     # D032: after the 600 ms dual-watch allowance
check("squelch closed: REG_51 written back (0x0000)", BKREG.get(0x51) == 0)
texts, _ = lab(); check("... tag kept for a while", "DCS 047N" in texts)
ms(5900); tick(); texts, _ = lab(); check("... and gone ~3 s later", not any(t.startswith(("DCS", "CTC", "No")) for t in texts))
chan_tone(0x40 | (1000 >> 8), 1000 & 0xFF); BKREG[0x51] = 0x8000 | 0x1234; BKREG[0x69] = 0x8000; BKREG[0x68] = 0x8000
setctx(2); rx_tick(6000); texts, _ = lab()
check("CTCSS 100.0 channel: REG_51 left alone, no tag yet", BKREG[0x51] == 0x9234 and not any(t.startswith(("CTC", "No")) for t in texts))
BKREG[0x68] = round(1413 * 10000 / 0x12EB); rx_tick(6100); texts, amb = lab()
check("... 141.3 heard: yellow tag", "CTC 141.3" in texts and amb)
BKREG[0x68] = round(1000 * 10000 / 0x12EB); rx_tick(6200); texts, amb = lab()
check("... 100.0 heard: green tag", "CTC 100.0" in texts and not amb)
setctx(0); ms(6300); tick(); ms(10000); tick()
BKREG[0x68] = 0x8000; setctx(2); rx_tick(11000); rx_tick(11700)
check("... nothing decoded for 0.7 s: scan mode", BKREG[0x51] == 0x300)
rx_tick(12600); rx_tick(12950); texts, amb = lab()
check("... nothing after 1.95 s (0.6 s + scanner 1.2 s unbroken, D032): yellow 'No tone' (%s)" % texts, "No tone" in texts and amb)
setctx(0); ms(12700); tick(); ms(13400); tick()
check("... REG_51 restored on squelch close", BKREG[0x51] == 0x9234)
setctx(1); ms(13600); BKREG[0x51] = 0x5555; tick()
check("transmitting: REG_51 not touched", BKREG[0x51] == 0x5555)

st["noitem"] = False
BKREG[0x51] = 0; chan_tone(0, 0); BKREG[0x69] = 0x8000; BKREG[0x68] = round(1413 * 10000 / 0x12EB)
while S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
setctx(2); rx_tick(20000); rx_tick(20100); fills, texts = paint(S32(24))
check("waterfall: green tone tag between the two frequencies (%s)" % texts[:3], "CTC 141.3" in texts
      and any(f[:5] == [53, 0, 106, 9, 0xFF00A000] for f in fills))
print("--- 18. D016: hardware-test fixes ---")
fp = SYM["F6_PROP"]; first, last, ci = struct.unpack("<HHI", img[fp - B:fp - B + 8])
blank = struct.unpack("<I", img[ci - B + 4:ci - B + 8])[0]   # ' ' is drawn from its own blank glyph; F6_BLANK is entry 1+?
def glyph(c):
    o = ci - B + (ord(c) - first) * 8
    return first <= ord(c) <= last and struct.unpack("<I", img[o + 4:o + 8])[0]
fb = [glyph(c) for c in "#$%&'"]                    # never defined: these point at F6_BLANK
need = "TX UH L M H 7.78V RXB DCS 047N CTC 141.3 No tone S9+40 -225k +20"
missing = sorted(set(c for c in need if c != " " and glyph(c) in (0, fb[0])))
check("6 px font has every character the strip, badges and tags draw (missing: %s)" % missing, not missing)
mu.mem_write(LAYOUT, b"\x02"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
setctx(0); ticks(5); d0 = S16(16)
call(SYM["hf_hook"], SIG); setctx(0); mu.mem_write(CTX + 0x1B6, struct.pack("<I", CHAN)); st["tuned"] = SIG
ticks(3); d1 = S16(16)
check("2 VFOs, the watch parked on another VFO with a strong signal: the meter keeps the selected VFO (%d -> %d)" % (d0, d1), d1 <= d0 + 2)

check("D017 channel list: 3 VFO rows, channel edit splits VFO / channel rows at 3",
      dis(0x0804AA44, 1) == ["movs r0, #3"] and dis(0x0802ACAA, 1) == ["cmp r4, #3"] and dis(0x0802ACC0, 1) == ["subs r0, r4, #3"])

print("--- 19. D022: HA1UV review fixes ---")
HP = 0x20016000
def lockh(a, s): return st["lockh"](a) if "lockh" in st else HP     # D030: section 27 swaps in window rects
def lvtext(a, s): log.append(("LVTXT", (a[1], a[2], bytes(mu.mem_read(a[3], 8)).split(b"\0")[0].decode()), None, 0))
def hadd(a, s): log.append(("HADD", (a[0], a[1]), None, 0))
for a, n, f in ((0x0801F59C, "GUI_Lock", None), (0x08020994, "GUI_Unlock", None), (0x0801DB24, "LockH", lockh),
                (0x0801DBD0, "UnlockH", None), (0x0801DD3E, "ARR_N", lambda a, s: st["harr"]),
                (0x08023584, "HEADER_AddItem", hadd), (0x080293E4, "LV_SetItemText", lvtext), (0x08026D78, "C2I", lambda a, s: a[0])):
    mu.hook_add(UC_HOOK_CODE, stub(n, f), begin=a, end=a)
STR = 0x20016100
def name(sv):
    mu.mem_write(STR, sv + b"\0"); log.clear(); call(SYM["lv_name"], 0x77, 1, 2, STR); return [l[1] for l in log if l[0] == "LVTXT"]
check("channel list: VFOC -> VFO-C, VFOA -> VFO-A, other names unchanged",
      name(b"VFOC") == [(1, 2, "VFO-C")] and name(b"VFOA") == [(1, 2, "VFO-A")] and name(b"VFOCX") == [(1, 2, "VFOCX")] and name(b"CH-1") == [(1, 2, "CH-1")])
def hdr(x, n, theme):
    mu.mem_write(SET + 0x97, bytes([theme])); call(SYM["dlgbox_hook"], MENU_TPL, 4, 0x08073C89, 0x55, 0, 0)
    mu.mem_write(HP, struct.pack("<h", x)); st["harr"] = n; log.clear(); call(SYM["hdr_add"], 0x99, 80, 0, 14)
    return [l[1][1] for l in log if l[0] == "HADD"]
check("header item: Dark, header at x -1, first item -> 1 px wider; later items, x 0 or Stock theme unchanged",
      hdr(-1, 0, 0x20) == [81] and hdr(-1, 1, 0x20) == [80] and hdr(0, 0, 0x20) == [80] and hdr(-1, 0, 0) == [80])
mu.mem_write(SET + 0x97, b"\x20"); call(SYM["dlgbox_hook"], MENU_TPL, 4, 0x08073C89, 0x55, 0, 0)
def L(c): return ((c >> 16 & 255) * 77 + (c >> 8 & 255) * 150 + (c & 255) * 29) >> 8
w, k = call(SYM["th_pal"], 0xFFFFFFFF), call(SYM["th_pal"], 0xFF000000)
check("Dark bitmap palette: white -> dark (%06x), black -> light (%06x): radio dot visible" % (w & 0xFFFFFF, k & 0xFFFFFF), L(w) < 60 and L(k) > 150)
PX = (0x0000, 0xFFFF, 0x001F, 0xF800, 0x07E0, 0xFD20, 0x041F, 0xC618, 0x8410)
for wn, st_ in (("th_bi565", 0x08027304), ("th_bim565", 0x08027334)):
    sc = [call(st_, p) for p in PX]
    check("D045 Dark: %s = th_map of the stock pixel colour, near-white as background" % wn,
          [call(SYM[wn], p) for p in PX] == [tmap(c, int((c & 0xF0F0F0) == 0xF0F0F0)) for c in sc])
w, k = call(SYM["th_bi565"], 0xFFFF), call(SYM["th_bi565"], 0x0000)
check("D045 Dark icon: white box -> dark (%06x), black -> light (%06x)" % (w & 0xFFFFFF, k & 0xFFFFFF), L(w) < 60 and L(k) > 150)
mu.mem_write(SET + 0x97, b"\x03"); call(SYM["dlgbox_hook"], MENU_TPL, 4, 0x08073C89, 0x55, 0, 0)
check("D045 Stock: th_bi565 / th_bim565 give the stock pixel colours unchanged",
      all(call(SYM[wn], p) == call(st_, p) for wn, st_ in (("th_bi565", 0x08027304), ("th_bim565", 0x08027334)) for p in PX))
mu.mem_write(SET + 0x97, b"\x03")

print("--- 20. D023: battery % outline ---")
for a_, n_ in ((0x0803EADE, "TXT_SET"), (0x0803F000, "TXT_CB")):
    mu.hook_add(UC_HOOK_CODE, stub(n_), begin=a_, end=a_)
mu.mem_write(HP, struct.pack("<hhhh", 100, 0, 125, 15) + bytes(8) + struct.pack("<I", 0x0803F001))
log.clear(); call(SYM["bat_text"], 0x55, 0x20016100)
cbw = struct.unpack_from("<I", bytes(mu.mem_read(HP + 0x10, 4)))[0]
check("battery %%: text set through the stock call, widget callback wrapped (%#x)" % cbw,
      "TXT_SET" in names() and CAVE < cbw < CAVE + len(cave) and cbw & 1)
log.clear(); call(SYM["bat_text"], 0x55, 0x20016100)
check("... set again: callback not wrapped twice", struct.unpack_from("<I", bytes(mu.mem_read(HP + 0x10, 4)))[0] == cbw)
MSGP = 0x20016300; mu.mem_write(MSGP, struct.pack("<iIII", 0x0F, 0x55, 0, 0))
mu.mem_write(SET + 0x71, b"\x01")                  # Battery Display = Percent (Icon draws no box)
log.clear(); call(cbw & ~1, MSGP)
fr = [l[1] for l in log if l[0] == "GUI_FillRect"]
check("paint (D024, as the HA1UV): stock paint first, then rows 2 and 12, 2 px left side, 1 px right side, no tip (%s)" % fr,
      names().index("TXT_CB") < names().index("GUI_FillRect") and fr == [[0, 2, 25, 2], [0, 12, 25, 12], [0, 3, 1, 11], [25, 3, 25, 11]])
mu.mem_write(MSGP, struct.pack("<iIII", 0x05, 0x55, 0, 0)); log.clear(); call(cbw & ~1, MSGP)
check("other messages: stock callback only", names() == ["TXT_CB"])

print("--- 21. D024: Band Setting with Band C ---")
check("open 0x08011548: mov r0, r6; bl band_init; b 0x08011586", dis(0x08011548, 3) == ["mov r0, r6", "bl #%#x" % SYM["band_init"], "b #0x8011586"])
check("page fill 0x08086d68: mov r0, r6; bl band_fill; b 0x08086d90, RADIO spacing 15",
      dis(0x08086D68, 3) == ["mov r0, r6", "bl #%#x" % SYM["band_fill"], "b #0x8086d90"] and dis(0x08086D58, 1) == ["movs r1, #0xf"])
check("setting 5 with a row 0x08046f88: band_apply(r4 radio, r5 row) then the stock end 0x0804706a",
      dis(0x08046F88, 4) == ["mov r0, r4", "mov r1, r5", "bl #%#x" % SYM["band_apply"], "b #0x804706a"])
_t = struct.unpack_from("<hhhhHi", img, 0x080AB8A0 + 10 - B)
check("RADIO template 0x080ab8a0: 6 items 15 px apart at y 18..107, above the soft keys at 110 (%s)" % (_t,),
      _t == (0x0A, 0x12, 0x8C, 0x5A, 0, 0x0F06) and 0x12 + 6 * 15 <= 110)
VR = 0x20016400
def binit(m, sel):
    mu.mem_write(VR, bytes([m, 0, sel, 0, 0, 0])); call(SYM["band_init"], VR)
    return tuple(mu.mem_read(0x20000F9C, 3))
res = {(m, sel): binit(m, sel) for m, sel in ((1, 0), (2, 1), (4, 2), (3, 0), (3, 1), (7, 0), (7, 2), (5, 0), (6, 1))}
check("band_init: A 0, B 1, C 2, A+B sel A 3, A+B sel B 4, all 5, A+C / B+C -> 5; value = mask, 6 rows (%s)" % res,
      [res[k][0] for k in ((1, 0), (2, 1), (4, 2), (3, 0), (3, 1), (7, 0), (7, 2), (5, 0), (6, 1))] == [0, 1, 2, 3, 4, 5, 5, 5, 5]
      and all(v[2] == 6 and v[1] == k[0] for k, v in res.items()))
txt = []
def rset(a, s_): txt.append((a[0], bytes(mu.mem_read(a[1], 16)).split(b"\0")[0].decode(), a[2]))
mu.hook_add(UC_HOOK_CODE, stub("RADIO_SetText", rset), begin=0x08030F94, end=0x08030F94)
call(SYM["band_fill"], 0x80A)
check("band_fill: six rows (%s)" % [x[1] for x in txt],
      txt == [(0x80A, n, i) for i, n in enumerate(["BandA", "BandB", "BandC", "BandA & BandB", "BandB & BandA", "BandA & B & C"])])
old49 = mu.mem_read(SET + 0x49, 1)
def bapply(row, b49=0x83):
    mu.mem_write(SET + 0x49, bytes([b49])); mu.mem_write(VR, bytes([row])); call(SYM["band_apply"], RP, VR); return mu.mem_read(SET + 0x49, 1)[0]
got = [bapply(r) for r in range(7)]
check("band_apply: rows -> +0x49 bits 4-6 / 2-3, bits 0-1 and 7 kept (%s)" % [hex(x) for x in got],
      got == [0x83 | 0x10, 0x83 | 0x24, 0x83 | 0x48, 0x83 | 0x30, 0x83 | 0x34, 0x83 | 0x70, 0x83 | 0x10] and bapply(5, 0x7c) == 0x70)
mu.mem_write(SET + 0x49, bytes(old49))

print("--- 22. D024: PTT Delay ---")
check("Mmi queue receive 0x0803f14e -> pd_recv", dis(0x0803F14E, 1) == ["bl #%#x" % SYM["pd_recv"]])
Q = []
def qrecv(a, s_):
    if not Q: return 0
    mu.mem_write(a[1], Q.pop(0)); return 1
mu.hook_add(UC_HOOK_CODE, stub("xQueueReceive", qrecv), begin=0x080A85B0, end=0x080A85B0)
MB = 0x20016500
def kmsg(k, ev, typ=1): return bytes([typ, k, 0, 0]) + struct.pack("<II", ev, 0)
def rx(t, *msgs):
    mu.mem_write(TK, struct.pack("<I", t)); Q[:] = list(msgs); mu.mem_write(MB, bytes(12))
    r = call(SYM["pd_recv"], 0x1234, MB, 7); return r, bytes(mu.mem_read(MB, 12))
mu.mem_write(SET + 0x6F, b"\x00")
check("Off: a main PTT down goes straight through", rx(1000, kmsg(0x12, 1)) == (1, kmsg(0x12, 1)) and rx(1010, kmsg(0x12, 3))[0] == 1)
mu.mem_write(SET + 0x6F, b"\x03")                    # 200 ms
r1 = rx(2000, kmsg(0x12, 1)); r2 = rx(2100); r3 = rx(2150, kmsg(0x12, 3)); r4 = rx(2400)
check("200 ms, let go after 150 ms: down held, release dropped, nothing sent later", (r1[0], r2[0], r3[0], r4[0]) == (0, 0, 0, 0))
r1 = rx(3000, kmsg(0x1D, 1)); r2 = rx(3100, kmsg(0x1D, 2)); r3 = rx(3150, kmsg(0x0D, 3)); r4 = rx(3200); r5 = rx(3300, kmsg(0x1D, 4))
check("200 ms, held: long press dropped, other keys pass, the saved down at 200 ms, then its release passes",
      (r1[0], r2[0]) == (0, 0) and r3 == (1, kmsg(0x0D, 3)) and r4 == (1, kmsg(0x1D, 1)) and r5 == (1, kmsg(0x1D, 4)))
r1 = rx(4000, kmsg(0x12, 1)); r2 = rx(4250, kmsg(0x12, 3)); r3 = rx(4300)
check("release waiting in the queue when the delay ends: both dropped", (r1[0], r2[0], r3[0]) == (0, 0, 0))
KS = 0x20002C41                                      # stock key scan: last state per slot (4 = main PTT 0x12)
mu.mem_write(KS, bytes(5))
r1 = rx(4500, kmsg(0x12, 1)); r2 = rx(4710); r3 = rx(5030, kmsg(0x12, 3))
check("ha2-ptt-delay: flick, release held back by the key scan task (~0.53 s): scan shows PTT up at 200 ms -> "
      "down never handed on, its late release dropped", (r1[0], r2[0], r3[0]) == (0, 0, 0))
mu.mem_write(KS + 4, b"\x12")
r1 = rx(5040, kmsg(0x12, 1)); r2 = rx(5250); r3 = rx(5600, kmsg(0x12, 3))
check("ha2-ptt-delay: held past the delay (scan shows PTT down): the saved down at 200 ms, its release passes",
      r1[0] == 0 and r2 == (1, kmsg(0x12, 1)) and r3 == (1, kmsg(0x12, 3)))
mu.mem_write(KS + 4, b"\x00")
r1 = rx(5700, kmsg(0x12, 1)); r2 = rx(5910); mu.mem_write(KS + 4, b"\x12")
r3 = rx(5950, kmsg(0x12, 1)); r4 = rx(6160); r5 = rx(6400, kmsg(0x12, 3))
check("ha2-ptt-delay: flick, then a new press whose late event is a down (release lost): the new press gets the delay",
      (r1[0], r2[0], r3[0]) == (0, 0, 0) and r4 == (1, kmsg(0x12, 1)) and r5 == (1, kmsg(0x12, 3)))
mu.mem_write(KS + 4, b"\x00")
r1 = rx(6500, kmsg(0x1D, 1)); r2 = rx(6710); r3 = rx(6800, kmsg(0x1D, 3))
check("ha2-ptt-delay: 0x1d has no scan slot: handed on after the delay as before", r1[0] == 0 and r2 == (1, kmsg(0x1D, 1)) and r3[0] == 1)
r1 = rx(7000, kmsg(0x12, 1)); r2 = rx(7210); r3 = rx(7250, kmsg(0x05, 1)); r4 = rx(7260, kmsg(0x12, 2)); r5 = rx(7270, kmsg(0x05, 3))
r6 = rx(7530, kmsg(0x12, 4))
check("ha2-ptt-delay: while a dropped press waits for its release, other keys pass, its long press and release are dropped",
      (r1[0], r2[0]) == (0, 0) and r3 == (1, kmsg(0x05, 1)) and r4[0] == 0 and r5 == (1, kmsg(0x05, 3)) and r6[0] == 0)
old97 = mu.mem_read(SET + 0x97, 1)[0]
mu.mem_write(SET + 0x97, b"\x0b"); mu.mem_write(LAYOUT, b"\x02"); mu.mem_write(COUNT, b"\x02"); mu.mem_write(RP + 0xC, b"\x00"); on_main()
for k, slot in ((0x14, 2), (0x15, 3)):                # SK2 keys the 3rd card: 3-VFO view
    mu.mem_write(LAYOUT, bytes([slot])); mu.mem_write(COUNT, bytes([slot])); mu.mem_write(KS, bytes(5))
    a1 = rx(8000 + slot * 1000, kmsg(k, 1)); a2 = rx(8210 + slot * 1000); a3 = rx(8300 + slot * 1000, kmsg(k, 3))
    mu.mem_write(KS + slot, bytes([k]))
    b1 = rx(8400 + slot * 1000, kmsg(k, 1)); b2 = rx(8610 + slot * 1000); b3 = rx(8700 + slot * 1000, kmsg(k, 3))
    check("ha2-ptt-delay: Side Key PTT %#x (scan slot %d): not down at the delay's end -> dropped with its release; "
          "down -> handed on at 200 ms" % (k, slot),
          (a1[0], a2[0], a3[0]) == (0, 0, 0) and b1[0] == 0 and b2 == (1, kmsg(k, 1)) and b3 == (1, kmsg(k, 3)))
mu.mem_write(KS, bytes(5)); mu.mem_write(SET + 0x97, bytes([old97]))
# ha2-bt-ptt: Bluetooth PTT (earpiece / PTT ring / phone app). The stock poster 0x08066f82 runs here as it is, with
# the BT state call 0x0800cb20 (1 down, 2 up) stubbed and the Mmi post 0x0803cf88 caught, so each message comes from
# the real stock code through the patched post calls; then it goes through pd_recv as the Mmi task would get it.
check("ha2-bt-ptt: 0x08066f82's three post calls -> bt_post",
      [dis(a, 1)[0] for a in (0x08066FB4, 0x08066FBA, 0x08066FE4)] == ["bl #%#x" % SYM["bt_post"]] * 3)
BTX = 0x20016600; BTR = 0x20016700; BTS = {"st": 0}; POSTED = []
mu.mem_write(BTX + 4, struct.pack("<I", BTR))
def btpost(a, s_): POSTED.append(bytes(mu.mem_read(a[0], 12))); return 1
hb = [mu.hook_add(UC_HOOK_CODE, stub("MmiPost", btpost), begin=0x0803CF88, end=0x0803CF88),
      mu.hook_add(UC_HOOK_CODE, stub("BtPttState", lambda a, s_: BTS["st"]), begin=0x0800CB20, end=0x0800CB20)]
def bt(src, state):                                  # src: radio +0xa46 (1 earpiece, 2 ring, 3 app); 1 down, 2 up
    mu.mem_write(BTR + 0xA46, bytes([src])); BTS["st"] = state; POSTED.clear()
    call(0x08066F82, BTX, 0xBEEF1234, 0, 0)          # r1 = stack garbage in m[2..3] (stock leaves it there)
    return list(POSTED)
d = bt(2, 1); u = bt(2, 2)
check("ha2-bt-ptt: ring down -> two 0x12 ev 1 posts tagged 'TB' in bytes 2..3, up -> one ev 4 (%s)" % [m.hex() for m in d + u],
      [m[:8] for m in d] == [bytes([1, 0x12, 0x54, 0x42]) + struct.pack("<I", 1)] * 2
      and [m[:8] for m in u] == [bytes([1, 0x12, 0x54, 0x42]) + struct.pack("<I", 4)])
d = bt(1, 1); u = bt(3, 2)
check("ha2-bt-ptt: earpiece / app (0x1d) posted untouched (stock bytes 2..3 kept)",
      [m[:8] for m in d] == [bytes([1, 0x1D, 0xEF, 0xBE]) + struct.pack("<I", 1)] * 2
      and [m[:8] for m in u] == [bytes([1, 0x1D, 0xEF, 0xBE]) + struct.pack("<I", 4)])
def k8(r): return (r[0], r[1][:8] if r[0] else None)
def kk(k, ev): return (1, bytes([1, k]) + (b"\xef\xbe" if k == 0x1D else b"\0\0") + struct.pack("<I", ev))   # 0x1d: stock bytes
def rq(t, *more): return rx(t, *(Q + list(more)))    # rx() with what is still queued
NAMES = {1: "earpiece", 2: "ring", 3: "app"}
mu.mem_write(KS, bytes(5))                           # the key scan never sees a Bluetooth press
for src in (1, 2, 3):
    k = 0x12 if src == 2 else 0x1D; T = 20000 + src * 2000
    mu.mem_write(SET + 0x6F, b"\x00")                # PTT Delay Off: as stock / D056, at once
    a = [k8(rx(T, *bt(src, 1))), k8(rq(T + 1)), k8(rq(T + 300, *bt(src, 2)))]
    check("ha2-bt-ptt: %s (%#x), PTT Delay Off: down, down, up handed on at once (%s)" % (NAMES[src], k, a),
          a == [kk(k, 1), kk(k, 1), kk(k, 4)] and not Q)
    mu.mem_write(SET + 0x6F, b"\x03")                # 200 ms
    r1 = rx(T + 400, *bt(src, 1)); r2 = rq(T + 450); r3 = rq(T + 611); r4 = rq(T + 1100, *bt(src, 2))
    check("ha2-bt-ptt: %s, 200 ms, held 0.7 s: nothing before 200 ms, the down at 200 ms (scan never saw it), "
          "its release passes" % NAMES[src],
          (r1[0], r2[0]) == (0, 0) and k8(r3) == kk(k, 1) and k8(r4) == kk(k, 4) and not Q)
    r1 = rx(T + 1300, *bt(src, 1)); r2 = rq(T + 1350); r3 = rq(T + 1450, *bt(src, 2)); r4 = rq(T + 1520); r5 = rq(T + 1700)
    check("ha2-bt-ptt: %s, 200 ms, let go after 150 ms: no TX (down and release dropped)" % NAMES[src],
          (r1[0], r2[0], r3[0], r4[0], r5[0]) == (0, 0, 0, 0, 0) and not Q)
T = 30000
r1 = rx(T, kmsg(0x12, 1)); r2 = rx(T + 210)          # main PTT flick: dropped, waits for its late release
r3 = rx(T + 300, *bt(2, 1)); r4 = rq(T + 400); r5 = rq(T + 511)
r6 = rq(T + 530, kmsg(0x12, 3)); r7 = rq(T + 900, *bt(2, 2))
check("ha2-bt-ptt: ring pressed while a flicked main PTT's late release is due: ring keys at 200 ms, "
      "the flick's late release is still dropped, the ring's release passes",
      (r1[0], r2[0], r3[0], r4[0]) == (0, 0, 0, 0) and k8(r5) == kk(0x12, 1) and r6[0] == 0 and k8(r7) == kk(0x12, 4))
r1 = rx(T + 1000, *bt(2, 1)); r2 = rq(T + 1100, kmsg(0x12, 4)); r3 = rq(T + 1250); r4 = rq(T + 1600, *bt(2, 2))
check("ha2-bt-ptt: ring held back, a 0x12 release from elsewhere (serial 0x0803a08a) comes: ring press dropped (no TX), "
      "as D056", (r1[0], r2[0], r3[0]) == (0, 0, 0) and k8(r4) == kk(0x12, 4))
mu.mem_write(KS + 4, b"\x00")
r1 = rx(T + 2000, kmsg(0x12, 1)); r2 = rq(T + 2050, *bt(2, 1)); r3 = rq(T + 2210); r4 = rq(T + 2600, *bt(2, 2))
r5 = rq(T + 2620, kmsg(0x12, 3))
check("ha2-bt-ptt: main PTT flick held back, ring pressed inside its delay: the ring down is handed on at 200 ms "
      "(not lost to the flick's scan check), any 0x12 release then passes",
      (r1[0], r2[0]) == (0, 0) and k8(r3) == kk(0x12, 1) and k8(r4) == kk(0x12, 4) and r5[0] == 1)
for h in hb: mu.hook_del(h)
mu.mem_write(SET + 0x6F, b"\x03")                    # 200 ms again: the side-key check below must see a delay set
mu.mem_write(SET + 0x97, b"\x03")                    # Side Key PTT off
check("side key with Side Key PTT off: no delay", rx(5000, kmsg(0x14, 1))[0] == 1 and rx(5010, kmsg(0x14, 3))[0] == 1)
check("other message types pass", rx(5100, kmsg(0x12, 1, 8))[0] == 1)
mu.mem_write(SET + 0x6F, b"\x00")
pgm("pd_module", 1); PGW = st["next"]; fills, texts = paint(PGW)
check("PTT Delay page: title, first 6 of 8 rows, cursor on Off (%s)" % texts,
      texts[0] == "PTT Delay" and texts[1:7] == ["Off", "100 ms", "150 ms", "200 ms", "250 ms", "300 ms"] and "400 ms" not in texts)
for _ in range(7): pgm("pd_module", 4, 9, 3)
fills, texts = paint(PGW)
check("... Down x7: the list scrolls to 500 ms (%s)" % texts, texts[1:7] == ["150 ms", "200 ms", "250 ms", "300 ms", "400 ms", "500 ms"])
pgm("pd_module", 4, 4, 3); ees = [l[1] for l in log if l[0] == "ee"]
check("Select: 500 ms saved, settings +0x6f = 7, EEPROM 0x10b (%s)" % ees, mu.mem_read(SET + 0x6F, 1)[0] == 7 and ees == [(0x10B, 1, SET + 0x6F, 1, 7)])
mu.mem_write(SET + 0x4A, b"\x03\x00"); mu.mem_write(SET + 0x6F, b"\x00")
check("D036: PTT Delay Off with VFO B power-on zone 3 at +0x4a (was read as 200 ms)", rx(6000, kmsg(0x12, 1)) == (1, kmsg(0x12, 1)) and rx(6010, kmsg(0x12, 3))[0] == 1)
mu.mem_write(SET + 0x4A, b"\xff\xff"); log.clear(); pgm("pd_module", 1); pgm("pd_module", 4, 9, 3); pgm("pd_module", 4, 4, 3)
mu.mem_write(SET + 0x76, b"\x43\x00" * 6 + b"\x17\x00" * 6)
check("D036: choosing 100 ms leaves the VFO B power-on zone ff ff at +0x4a", bytes(mu.mem_read(SET + 0x4A, 2)) == b"\xff\xff" and mu.mem_read(SET + 0x6F, 1)[0] == 1)
check("D037: stock table +0x76..+0x8d left alone", bytes(mu.mem_read(SET + 0x76, 24)) == b"\x43\x00" * 6 + b"\x17\x00" * 6)
mu.mem_write(SET + 0x6F, b"\x55"); pgm("pd_module", 1); pgm("pd_module", 4, 9, 3); pgm("pd_module", 4, 4, 3)
check("a byte that is not ours (0x55) reads as Off and is not written", mu.mem_read(SET + 0x6F, 1)[0] == 0x55 and "ee" not in names())
mu.mem_write(SET + 0x6F, b"\x00")

print("--- 23. D025: battery right side on screen, HA1UV frame lines on the option pages ---")
mu.mem_write(HP, struct.pack("<hhhh", 135, 0, 160, 15) + bytes(8) + struct.pack("<I", cbw))
mu.mem_write(MSGP, struct.pack("<iIII", 0x0F, 0x55, 0, 0)); log.clear(); call(cbw & ~1, MSGP)
fr = [l[1] for l in log if l[0] == "GUI_FillRect"]
check("widget x135..160: right side at local 24 = screen x159 (%s)" % fr, fr[-1] == [24, 3, 24, 11] and fr[0] == [0, 2, 25, 2])
mu.mem_write(HP, struct.pack("<hhhh", 100, 0, 125, 15) + bytes(8) + struct.pack("<I", cbw))
pgm("pd_module", 1); PGW = st["next"]; fills, texts = paint(PGW)
rects = [tuple(f[:5]) for f in fills]
want_k = [(0, 0, 159, 0), (0, 17, 159, 17), (159, 1, 159, 16), (0, 110, 159, 110), (0, 127, 159, 127), (79, 111, 79, 126), (159, 111, 159, 126)]
blk = [r[:4] for r in rects if r[4] == 0xFF000000]
check("PTT Delay page: black frame lines (title rows 0 / 17 and x159, soft keys rows 110 / 127, x79 divider, x159) (%s)" % blk,
      all(w in blk for w in want_k))
check("... title bar fill rows 1-16, soft key fill rows 111-126, list area from row 18",
      (0, 1, 158, 16, 0xFF0000FF) in rects and (0, 111, 158, 126, 0xFF00B2ED) in rects and (0, 18, 159, 109, 0xFFFFFFFF) in rects)

print("--- 24. D026: full zone name, Soft Key Bar Hide on menus and option pages, titles 1 px left ---")
check("Zone list filler: NUL at index 14 (strb.w r0, [sp, #0xe]), not 8",
      img[0x0809A8C0 - B:0x0809A8C4 - B] == bytes.fromhex("8df80e00") and stock[0x0809A8C0 - B:0x0809A8C4 - B] == bytes.fromhex("8df80800"))
DLGR = ADDON + 0x2000
def dlg(tpl, n):
    log.clear(); call(SYM["dlgbox_hook"], tpl, n, 0x08001235, 0)
    a = [l[1] for l in log if l[0] == "GUI_CreateDialogBox"]
    return a[0][0] if a else None, [struct.unpack_from("<Ihhhh", bytes(mu.mem_read((a[0][0] if a else tpl) + 28 * e, 28)), 0) [:1] + struct.unpack_from("<hhhh", bytes(mu.mem_read((a[0][0] if a else tpl) + 28 * e + 10, 8))) for e in range(n)]
old97 = mu.mem_read(SET + 0x97, 1)[0]
mu.mem_write(SET + 0x97, b"\x00")
p, w = dlg(0x080AA7E4, 4)
check("Show, Stock theme: the stock template is used as it is (%#x)" % (p or 0), p == 0x080AA7E4)
mu.mem_write(SET + 0x97, b"\x80")
p, w = dlg(0x080AA7E4, 4)
check("Hide: list page (window 128, list 16..110, soft keys at 110) from the RAM copy, soft keys at y310, list to row 127 (%s)" % (w,),
      p == DLGR and w[0][1:] == (0, 0, 160, 128) and w[2][1:] == (0, 16, 160, 112) and w[3][1:] == (0, 310, 160, 18) and w[1][1:] == (0, 0, 160, 16))
p, w = dlg(0x080AA9DC, 3)
check("Hide: 110-row page (title + list) grows to 128 rows, list to row 127 (%s)" % (w,),
      p == DLGR and w[0][1:] == (0, 0, 160, 128) and w[2][1:] == (0, 16, 160, 112))
p, w = dlg(0x080AAC98, 11)
check("Hide: page with other widgets: only the bar moves, nothing else resized (%s)" % (w,),
      w[10][1:] == (0, 310, 160, 18) and w[0][1:] == (0, 0, 160, 128) and w[2][1:] == (2, 33, 78, 57) and w[4][1:] == (25, 91, 20, 16))
mu.mem_write(SET + 0x97, b"\xa0")                  # Hide + Dark: side lines off screen as D021 too
p, w = dlg(0x080AA7E4, 4)
check("Hide + Dark: list 1 px past both edges, soft keys off screen (%s)" % (w,), w[2][1:] == (-1, 16, 162, 112) and w[3][2] == 310)
mu.mem_write(SET + 0x97, b"\x80"); setctx(0)
pgm("sk_module", 1); PGW = st["next"]; fills, texts = paint(PGW)
rects = [tuple(f[:5]) for f in fills]
check("Soft Key Bar page with Hide: no Select / Exit, list area to row 126, black line on row 127 (D029), nothing below (%s)" % texts,
      "Select" not in texts and "Exit" not in texts and (0, 18, 159, 126, 0xFFFFFFFF) in rects and (0, 127, 159, 127, 0xFF000000) in rects and all(r[3] <= 127 for r in rects)
      and not any(r[1] >= 110 and r[4] == 0xFF00B2ED for r in rects))
pgm("sk_module", 4, 5, 3)
mu.mem_write(SET + 0x97, b"\x00"); setctx(0)
pgm("pd_module", 1); PGW = st["next"]; fills, texts = paint(PGW)
check("PTT Delay page with Show: Select / Exit back, list rows end at 109", texts[-2:] == ["Select", "Exit"] and (0, 18, 159, 109, 0xFFFFFFFF) in [tuple(f[:5]) for f in fills])
pgm("pd_module", 4, 5, 3)
tl = [l[1] for l in log if l[0] == "text"]
mu.mem_write(SET + 0x97, bytes([old97]))

print("--- 25. D027: a new Soft Key Bar setting goes to the main screen ---")
mu.mem_write(SET + 0x97, b"\x80"); setctx(0)
pgm("sk_module", 1); pgm("sk_module", 4, 8, 3); pgm("sk_module", 4, 4, 3)
check("Hide -> Show + Select: saved (bit 7 clear), main screen opened, SideKey Setting not re-opened (%s)" % names(),
      mu.mem_read(SET + 0x97, 1)[0] & 0x80 == 0 and "MainFrame" in names() and "RS_module" not in names())
pgm("sk_module", 1); pgm("sk_module", 4, 4, 3)
check("Select on the value already saved: back to the list as before, no main screen (%s)" % names(), "MainFrame" not in names())
mu.mem_write(SET + 0x97, bytes([old97]))


print("--- 26. D030: Tempest boot logo ---")
STUBS2 = {0x080253FC: ("LCD_Flush", None)}
for a, (n, f) in STUBS2.items(): mu.hook_add(UC_HOOK_CODE, stub(n, f), begin=a, end=a)
lg = dis(0x080492DC, 1)
check("boot picture call 0x080492dc now calls logo_draw (%s)" % lg, lg == ["bl #%#x" % SYM["logo_draw"]])
# Boot screen: a CPS picture at 0x080f6000 (160 x 128 RGB565) is drawn by the stock 0x08015a24 as before
# D030; the Tempest logo only when the area is erased. The image must end below the picture area.
PIC = 0x080F6000
check("image ends at %#x, below the boot picture area %#x" % (B + len(img), PIC), B + len(img) <= PIC)
mu.hook_add(UC_HOOK_CODE, stub("BootPic"), begin=0x0802605A, end=0x0802605A)   # stock bitmap draw (data, 128, 160, ...)
for name_, at in (("only its last word", 0xA000 - 4), ("only its first word", 0)):
    mu.mem_write(PIC, b"\xff" * 0xA000); mu.mem_write(PIC + at, b"\x00\xf8\x00\xf8")
    log.clear(); call(SYM["logo_draw"])
    check("picture area with %s written: stock 0x08015a24 draws %s, no Tempest logo" % (name_, [(l[0], [hex(v) for v in l[1][:3]]) for l in log]),
          names() == ["BootPic"] and log[0][1][:3] == [PIC, 0x80, 0xA0])
TEST_PIC = bytearray(0xA000)                         # emulator render: a test picture (bands + a frame) as the user's
for y in range(128):
    for x in range(160):
        c = (0x001F if x < 53 else 0x07E0 if x < 107 else 0xF800) if 8 <= y < 120 and 4 <= x < 156 else 0xFFFF
        struct.pack_into(">H", TEST_PIC, 2 * (y * 160 + x), c)   # the factory dump is big-endian RGB565
mu.mem_write(PIC, bytes(TEST_PIC)); log.clear(); call(SYM["logo_draw"])
check("test picture: stock picture drawn (%s)" % names(), names() == ["BootPic"])
# the factory picture (Retevis / Ailunce logo, dump of the test unit 2026-12-12, kept beside the stock files, never in
# git): the Tempest logo; the same picture with one pixel changed counts as the user's
FAC = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "HA2_factory_bootpic_080f6000.bin")
src_c = open(os.path.join(HERE, "..", "addon", "tempest.c")).read()
if os.path.exists(FAC):
    fac = open(FAC, "rb").read(); h = 2166136261
    for w in struct.unpack("<%dI" % (len(fac) // 4), fac): h = ((h ^ w) * 16777619) & 0xFFFFFFFF
    check("factory picture %s: FNV-1a %#x = tempest.c PIC_FACTORY" % (os.path.basename(FAC), h),
          len(fac) == 0xA000 and "#define PIC_FACTORY %#xu" % h in src_c)
    mu.mem_write(PIC, fac); log.clear(); call(SYM["logo_draw"])
    check("factory picture in the area: Tempest logo, stock picture not drawn", "BootPic" not in names() and "LCD_Flush" in names())
    mu.mem_write(PIC + 0x5000, bytes([fac[0x5000] ^ 0x21])); log.clear(); call(SYM["logo_draw"])
    check("factory picture with one pixel changed: stock picture drawn (%s)" % names(), names() == ["BootPic"])
    mu.mem_write(PIC, bytes(TEST_PIC))
else:
    print("  (no %s: factory picture checks skipped)" % FAC)
try:
    from PIL import Image
    im = Image.new("RGB", (160, 128)); px = im.load()
    for i in range(160 * 128):
        v = struct.unpack_from(">H", bytes(mu.mem_read(PIC + 2 * i, 2)))[0]
        px[i % 160, i // 160] = ((v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31)
    out = os.environ.get("PIC_PNG", "/tmp/ha2_boot_picture.png"); im.resize((480, 384), Image.NEAREST).save(out)
    print("  picture preview (flash data the stock draw is given):", out)
except ImportError:
    pass
mu.mem_write(PIC, b"\xff" * 0xA000)                 # erased: no picture ever uploaded -> the Tempest logo
log.clear(); call(SYM["logo_draw"])
check("erased picture area: Tempest logo, stock picture not drawn", "BootPic" not in names())
fills = []; col = 0
for l in log:
    if l[0] == "GUI_SetColor": col = l[1][0]
    if l[0] == "GUI_FillRect": fills.append([v - (1 << 32) if v & 0x80000000 else v for v in l[1]] + [col])
texts = [l[1] for l in log if l[0] == "text"]
check("logo: %d rects, all on the 160x128 screen, opaque colours" % len(fills),
      len(fills) > 100 and all(0 <= f[0] <= f[2] < 160 and 0 <= f[1] <= f[3] < 128 and f[4] >> 24 == 0xFF for f in fills))
check("logo: version line %s, then LCD_Flush, font and text mode put back" % texts,
      texts == [LABEL + (" (stock V1.00.07.007)" if REV_[0] == "D" else " (V1.00.07.007)")] and names()[-1] == "LCD_Flush" and names().count("GUI_SetFont") == 2)
# Radio Information version text (0x080826DC, printed with sprintf(fmt, 1, 0, 7, 7)): release builds show the release
# name with no % in it (so the stock numbers are ignored), test builds "V%2d.%02d.%02d Dnnn"
vt = bytes(img[0x080826DC - B:0x080826DC - B + 20])
want = ("Tempest " + LABEL).encode() if REV_[0] == "P" else b"V%2d.%02d.%02d " + REV_.encode()
check("Radio Information version text %r" % vt.rstrip(b"\0"), vt == want.ljust(20, b"\0"))
try:
    from PIL import Image
    import re
    im = Image.new("RGB", (160, 128)); px = im.load()
    for f in fills:
        c = ((f[4] >> 16) & 255, (f[4] >> 8) & 255, f[4] & 255)
        for y in range(f[1], f[3] + 1):
            for x in range(f[0], f[2] + 1): px[x, y] = c
    src = open(os.path.join(HERE, "..", "addon", "tempest.c")).read()
    G6 = {int(h, 16): [int(b, 16) for b in v.split(",")] for h, v in re.findall(r"static const u8 F6_([0-9A-F]{2})\[8\] = \{ ([^}]*) \}", src)}
    t = texts[0]; x0 = 80 - len(t) * 3
    for i, ch in enumerate(t):
        for r, b in enumerate(G6.get(ord(ch), [0] * 8)):
            for c in range(6):
                if b & (0x80 >> c): px[x0 + i * 6 + c, 116 + r] = (0x78, 0x8C, 0xA0)
    out = os.environ.get("LOGO_PNG", "/tmp/ha2_d031_logo.png"); im.resize((480, 384), Image.NEAREST).save(out)
    print("  logo preview:", out)
except ImportError:
    pass

print("--- 27. D030: tone tag on the receiving card ---")
LOCK = 0x20021000
RECTS = {0x99: (0, 16, 159, 127)}
def lockh27(a):
    r = RECTS.get(a[0])
    if r is None and a[0] in st["wins"]:
        w = st["wins"][a[0]]; r = (w[0], w[1] + 16, w[0] + w[2] - 1, w[1] + 16 + w[3] - 1)
    if r is None: return 0
    mu.mem_write(LOCK, struct.pack("<4h", *r)); return LOCK
def ctcss(a, s):
    k = st.get("cx", ("c", 1413))
    if k[0] == "c": mu.mem_write(a[1], struct.pack("<H", k[1])); return 1
    if k[0] == "d": mu.mem_write(a[0], struct.pack("<I", k[1])); return 2
    return 0
st["lockh"] = lockh27
st["cxreg"] = True
mu.hook_add(UC_HOOK_CODE, stub("CX_RESULT", ctcss), begin=0x08009FBC, end=0x08009FBC)
for lay, ids in ((2, {0x81b: 18, 0x81c: 57}), (3, {0x81b: 17, 0x81c: 43, 0x81d: 69})):   # full-height cards (scope off), dialog rows
    for wid, y in ids.items(): RECTS[0x10000 + wid] = (148, 16 + y, 157, 16 + y + 9)
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
    setctx(3); mu.mem_write(CHAN + 0x18, b"\0\0"); BKREG[0x51] = 0x0000
    log.clear(); ticks(4)
    tx_, tw_ = (92, 55) if lay == 3 else (92, 54)                  # cards-txlabel: 3 VFOs 55 px (FONT6 margin)
    tags = [w for w in creates() if w[0] == tx_]
    yb = ids[0x81b + V] if lay == 2 else ids[0x81c]
    check("%d VFOs, VFO B receiving CTCSS 141.3: tag window x%d w%d over card B's top row (dialog y%d, 10 rows) (%s)" % (lay, tx_, tw_, yb, tags),
          tags == [[tx_, yb, tw_, 10]])
    th = [h for h, w in st["wins"].items() if w[0] == tx_][-1]
    fills, texts = paint(th)
    check("... tag paints 'CTC 141.3' centred, white on green card colours (%s, %s)" % (texts, [hex(f[4]) for f in fills]),
          texts == ["CTC 141.3"] and fills and fills[0][4] in (0xFFEFF3FF, 0xFF087931))
    fills, texts = paint(HW_ := S32(4))
    check("... meter strip has no tone tag with %d VFOs (%s)" % (lay, texts), "CTC 141.3" not in texts)
    setctx(1); log.clear(); ticks(1)
    check("... TX: tag window deleted", "WM_DeleteWin" in names())
    for h in [h for h, w in list(st["wins"].items()) if w[0] in (91, 92)]: del st["wins"][h]
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
RECTS[0x10000 + 0x81b] = (148, 32, 157, 47)        # D032: single-view power widget, dialog rows 16..31
setctx(3); log.clear(); ticks(4)
tags = [w for w in creates() if w[0] == 92]
check("D032 single view: tag window x92 w54 (r12, as the HA1UV) on the card's top row (dialog y16, 16 rows) (%s)" % tags, tags == [[92, 16, 54, 16]])
th = [h for h, w in st["wins"].items() if w[0] == 92][-1]
fills, texts = paint(th)
fonts = [l[1][0] for l in log if l[0] == "GUI_SetFont"]
check("... tag paints 'CTC 141.3' (%s, %s), stock 13 px font 0x080d69dc used (%s)" % (texts, [hex(f[4]) for f in fills], [hex(f) for f in fonts[-2:]]),
      texts == ["CTC 141.3"] and fills and fills[0][4] == 0xFF087931 and 0x080D69DC in fonts)
fills, texts = paint(S32(4))
check("... meter strip has no tone tag any more (%s)" % texts, "CTC 141.3" not in texts)
mu.mem_write(ADDON + 136, b"\x01"); _hs = S32(24); mu.mem_write(ADDON + 24, struct.pack("<I", _hs or 0x777))   # waterfall up
log.clear(); ticks(1)
check("... waterfall page up: the card tag is removed (it has its own)", "WM_DeleteWin" in names() or not [h for h, w in st["wins"].items() if w[0] == 92])
mu.mem_write(ADDON + 24, struct.pack("<I", _hs)); mu.mem_write(ADDON + 136, b"\x00")
setctx(0); ticks(2)


print("--- 28. D032: tone decode across dual-watch drops, no CTCSS after DCS ---")
TK = 0x20002D3C
def at(ms): mu.mem_write(TK, struct.pack("<I", ms))
def tagtext():
    ws = [h for h, w in st["wins"].items() if w[0] == 92]
    if not ws: return None
    return paint(ws[-1])[1]
RECTS[0x10000 + 0x81c] = (148, 16 + 57, 157, 16 + 66)
mu.mem_write(LAYOUT, b"\x02"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
st["cx"] = ("c", 1000); BKREG[0x51] = 0
t = 100000; at(t); setctx(0); tick(); t += 4000; at(t)
setctx(3); tick(); t += 50; at(t); tick(); t += 50; at(t); tick()
before = tagtext()
log.clear()
for k in range(5):                                # dual watch: squelch drops ~250 ms, same frequency
    setctx(0); t += 50; at(t); tick()
setctx(3); st["cx"] = ("n", 0); t += 50; at(t); tick(); t += 1600; at(t); tick()
after = tagtext()
r51w = [l[1][1] for l in log if l[0] == "bk_write" and l[1][0] == 0x51]
check("CTCSS 100.0 survives a 250 ms squelch drop: no REG_51 restore, tag kept, no 'No tone' (%s -> %s, REG_51 writes %s)" % (before, after, r51w),
      before == ["CTC 100.0"] and after == ["CTC 100.0"] and not r51w)
setctx(0); t += 50; at(t); tick(); t += 700; at(t); tick()
check("a drop over 600 ms ends the RX: REG_51 written back", any(l[0] == "bk_write" and l[1][0] == 0x51 for l in log))
t += 5000; at(t); ticks(2)
st["cx"] = ("d", 0); setctx(3); BKREG[0x51] = 0; t += 50; at(t); tick()
w = call(0x080677A8, 0o023, 0)                      # stock DCS_WORD(code 023, normal)
st["cx"] = ("d", w)
for _ in range(7): t += 50; at(t); tick()          # false DCS: 3 reads over 300 ms before it shows
d1 = tagtext()
st["cx"] = ("c", 1344); t += 50; at(t); tick(); t += 50; at(t); tick()
d2 = tagtext()
check("DCS 023N then its 134.4 Hz turn-off tail: the tag stays 'DCS 023N' (%s -> %s, word %#x)" % (d1, d2, w or 0),
      d1 == ["DCS 023N"] and d2 == ["DCS 023N"])
setctx(0); t += 5000; at(t); ticks(3); st["cx"] = ("c", 1413)

print("--- 29. D032: scanner rewritten by the stock / watch parked on another VFO (selected VFO, D031 HW) ---")
def SU16(o): return struct.unpack("<H", bytes(mu.mem_read(ADDON + o, 2)))[0]
mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME))
st["cx"] = ("n", 0); BKREG[0x51] = 0
t += 5000; at(t); setctx(3); log.clear(); tick()
seen = []
for k in range(60):                               # 3 s, the stock rewrites REG_51 every 500 ms
    t += 50; at(t)
    if k % 10 == 9: BKREG[0x51] = 0x0000
    tick(); seen.append(tagtext())
sm, lost, rdt = SU16(0xfa), SU16(0xfe), SU16(0x102)
check("REG_51 rewritten every 500 ms: scan mode re-entered each time, no 'No tone' (sm %d, lost %d, gap %d ms, tags %s)" % (sm, lost, rdt, sorted(set(map(str, seen)))),
      sm >= 6 and lost >= 5 and 450 <= rdt <= 550 and not any(x and "No tone" in x for x in seen))
for k in range(28): t += 50; at(t); tick()
check("... scanner left alone 1.4 s: 'No tone' (%s, longest run %d ms)" % (tagtext(), SU16(0x104)), tagtext() == ["No tone"] and SU16(0x104) >= 1200)
setctx(0); t += 5000; at(t); ticks(3)
# watch parks on another VFO while the selected one is open
BKREG[0x51] = 0; mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME)); t += 50; at(t); setctx(3); tick(); t += 50; at(t); tick()
log.clear()
mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME + 25000)); BKREG[0x51] = 0x1234
for k in range(6): t += 50; at(t); tick()
w1 = [l[1] for l in log if l[0] == "bk_write" and l[1][0] == 0x51]
check("receiver parked on another VFO 300 ms: REG_51 left to the stock (writes %s, away ticks %d)" % (w1, SU16(0xfc)), not w1 and SU16(0xfc) == 6)
mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME)); BKREG[0x51] = 0x0000; log.clear(); t += 50; at(t); tick()
w2 = [l[1] for l in log if l[0] == "bk_write" and l[1][0] == 0x51]
check("... back home: scan mode again, the home REG_51 saved (writes %s, tn_save %#x)" % (w2, SU16(0xbc)), w2 and w2[-1][1] == 0x300 and SU16(0xbc) == 0)
t0 = S32(0xc0)
mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME + 25000)); BKREG[0x51] = 0x1234
for k in range(14): t += 50; at(t); tick()
check("... parked there over 600 ms: a new RX on that VFO (tn_hz %d, RX start moved %s)" % (S32(0xf4), S32(0xc0) != t0), S32(0xf4) == HOME + 25000 and S32(0xc0) != t0)
mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME)); setctx(0); t += 5000; at(t); ticks(3); st["cx"] = ("c", 1413)
print("--- 31. D034: CTCSS behind an invalid DCS word, left-over scan mode ---")
st["cx"] = ("d", 0xAAAAAA); st["ctc2"] = 1000
BKREG[0x51] = 0x60F9; mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME))
t += 5000; at(t); setctx(0); tick(); t += 50; at(t); setctx(3); tick(); t += 50; at(t); tick(); t += 50; at(t); tick()
check("DCS flag up with word 0xaaaaaa + CTCSS 100.0 in REG_68: tag 'CTC 100.0' (%s)" % tagtext(), tagtext() == ["CTC 100.0"])
setctx(0); t += 50; at(t); tick(); t += 700; at(t); tick()
check("... RX end: REG_51 back to the stock 0x60f9 (%#x)" % BKREG[0x51], BKREG[0x51] == 0x60F9)
st["ctc2"] = 0; st["cx"] = ("c", 1000)
t += 5000; at(t); ticks(2)
BKREG[0x51] = 0x300; log.clear()                 # a scan mode left over from before
t += 50; at(t); setctx(3); tick()
w = [l[1][1] for l in log if l[0] == "bk_write" and l[1][0] == 0x51]
check("left-over scan mode at RX start: taken over, scanner restarted via the stock value (writes %s)" % [hex(x) for x in w], w[-2:] == [0x60F9, 0x300])
t += 50; at(t); tick(); setctx(0); t += 50; at(t); tick(); t += 700; at(t); tick()
check("... and REG_51 = 0x60f9 again after the RX (%#x)" % BKREG[0x51], BKREG[0x51] == 0x60F9)
setctx(0); t += 5000; at(t); ticks(3); st["cx"] = ("c", 1413)

print("--- 32. D035: 'No tone' without scan mode (REG_51 bit 15 set while receiving) ---")
st["cx"] = ("n", 0); st["ctc2"] = 0
t += 5000; at(t); ticks(2)
BKREG[0x51] = 0xE0F9; mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME))
t += 50; at(t); setctx(3); tick()
seen = []
for k in range(36): t += 50; at(t); tick(); seen.append(tagtext())
first = next((i for i, x in enumerate(seen) if x == ["No tone"]), None)
w = [l for l in log if l[0] == "bk_write" and l[1][0] == 0x51]
check("no tone heard, REG_51 0xe0f9 (no scan mode): 'No tone' from ~1.5 s (first at %s ms), REG_51 untouched" % (None if first is None else (first + 1) * 50),
      first is not None and 1450 <= (first + 1) * 50 <= 1600 and BKREG[0x51] == 0xE0F9)
setctx(0); t += 50; at(t); tick(); t += 5000; at(t); ticks(3); st["cx"] = ("c", 1413); BKREG[0x51] = 0

print("--- 30. D033: tone event log ---")
cnt = S32(0xC40 + 4); head = S32(0xC40)
ring = bytes(mu.mem_read(ADDON + 0xC48, 96 * 8))
evs = [ring[((head - 1 - i) % 96) * 8 + 2] for i in range(min(cnt, 96))]
check("event log: %d entries, head %d, kinds seen %s" % (cnt, head, sorted(set(evs))), cnt > 20 and head < 96 and {1, 4, 5, 6, 9, 11, 12} <= set(evs))
print("--- 32b. false DCS: a no-tone carrier must not show a DCS code (HA2 D078 on air: 'DCS 131N') ---")
w131 = call(0x080677A8, 0o131, 0); w023 = call(0x080677A8, 0o023, 0); w754 = call(0x080677A8, 0o754, 0)
def fd_rx(words, step=50):
    global t
    st["cx"] = ("n", 0); st["ctc2"] = 0; t += 5000; at(t); ticks(2)
    BKREG[0x51] = 0xE0F9; mu.mem_write(ADDON + 0x98, struct.pack("<I", HOME))
    t += 50; at(t); setctx(3); tick(); seen = []
    for x in words:
        st["cx"] = ("d", x) if x is not None else ("n", 0); t += step; at(t); tick(); seen.append(tagtext())
    setctx(0); t += 50; at(t); tick(); t += 5000; at(t); ticks(3)
    return seen
noise = [0x800000, 0x7FFFFF] * 18
s1 = fd_rx(noise[:10] + [w131] + noise[:25])
check("noise words + one 131N read: never 'DCS', 'No tone' at the end (%s)" % sorted({str(x) for x in s1}),
      not any(x and x[0].startswith("DCS") for x in s1) and s1[-1] == ["No tone"])
s2 = fd_rx(noise[:10] + [w131, w131] + noise[:24])
check("two 131N reads 50 ms apart: no 'DCS' (%s)" % sorted({str(x) for x in s2}), not any(x and x[0].startswith("DCS") for x in s2))
s3 = fd_rx([w023, w754] * 18)
check("two codes taking turns: no 'DCS' (%s)" % sorted({str(x) for x in s3}), not any(x and x[0].startswith("DCS") for x in s3))
s4 = fd_rx(([w131] + noise[:5]) * 6)
check("131N every 300 ms between noise words (gap over 250 ms): no 'DCS' (%s)" % sorted({str(x) for x in s4}),
      not any(x and x[0].startswith("DCS") for x in s4))
s5 = fd_rx([w131] * 20)
first = next((i for i, x in enumerate(s5) if x == ["DCS 131N"]), None)
check("real DCS 131N: shown after ~300 ms (first at %s ms) and kept" % (None if first is None else (first + 1) * 50),
      first is not None and 300 <= (first + 1) * 50 <= 400 and s5[-1] == ["DCS 131N"])
s6 = fd_rx(([w131] * 2 + [0x800000]) * 7)
first = next((i for i, x in enumerate(s6) if x == ["DCS 131N"]), None)
check("real DCS 131N with a bad read every third tick: still shown (first at %s ms)" % (None if first is None else (first + 1) * 50),
      first is not None and (first + 1) * 50 <= 500)
st["cx"] = ("c", 1413); BKREG[0x51] = 0

print("--- 33. D040: keypad lock ---")
def lockset(v): b = mu.mem_read(SET + 0x21, 1)[0]; mu.mem_write(SET + 0x21, bytes([(b & ~1) | v]))
lockset(0); m0 = S8(136)
lockset(1); log.clear(); call(SYM["key_hook"], 0x555, 1, 2)
check("locked: long 0 still reaches the stock matcher but does not cycle the scope", names()[:1] == ["KeyMatch"] and S8(136) == m0)
lockset(0); call(SYM["key_hook"], 0x555, 1, 2)
check("unlocked: long 0 cycles the scope again", S8(136) != m0)
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
setctx(0); ticks(20)
lockset(1); r = key(8, 3)
check("locked on the waterfall: Up goes to the stock handler (no marker move)", [l[1] for l in log if l[0] == "key"] == [(8, 3)])
lockset(0)
print("--- 34. D046 (was D041): long 0 cycles the scope and opens the stock Squelch window again ---")
def eat(code): call(SYM["long0_eat"], code); return mu.reg_read(UC_ARM_REG_R0)
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
m0 = S8(136)
call(SYM["key_hook"], 0x555, 1, 1); call(SYM["key_hook"], 0x555, 1, 2)
check("long 0 cycles the scope, and its stock long and release messages (0x227 / 0x427) go to stock (Squelch page)",
      S8(136) != m0 and eat(0x227) == 0 and eat(0x427) == 0)
call(SYM["key_hook"], 0x555, 1, 1)
check("a short press of 0 goes to stock", eat(0x127) == 0 and eat(0x327) == 0)
lockset(1); call(SYM["key_hook"], 0x555, 1, 1); call(SYM["key_hook"], 0x555, 1, 2)
check("locked: long 0 is not used, so its message is not dropped either", eat(0x227) == 0); lockset(0)
check("other digits are never dropped", eat(0x228) == 0 and eat(0x22d) == 0)
gl = img[0x0802F02A - B:0x0802F02A - B + 4]
check("0x0802f02a: the digit message store goes through the long0 glue (bl)", gl != bytes.fromhex("a0810120") and (gl[1] & 0xf8) == 0xf0)
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)

print("--- 35. D046: \"tuned here\" line on the waterfall (core wfmark.c), peak-lock hold in ms, battery voltage box ---")
# st_t offsets (D046): mk_until 288, seek_t 292, tmk 296, bat_n 297, bat_v 298; xTickCount 0x20002d3c (1 kHz)
RTK = 0x20002D3C
def rtos(): return S32_(RTK)
def adv(ms): mu.mem_write(RTK, struct.pack("<I", (rtos() + ms) & 0xFFFFFFFF))
def light(c, k=96):
    return 0xFF000000 | sum(((((c >> s) & 255) + (255 - ((c >> s) & 255)) * k // 255) << s) for s in (0, 8, 16))
TX0 = 6 + 18 * 4                                   # centre (tuned) bar: x 78..81
# D053 (core wfmark.c, as HA1 D063): no line in the history any more; a centre bar and a hand bar in the scope strip
# (rows 10..25): the column (3 px bar + 1 px gap) seen through grey glass, each pixel mixed 104/255 toward 0xA0.
# hand_t (st_t +284, was eat0) = now_ms() of the last marker move by hand.
def glc(c): return 0xFF000000 | sum((((c >> s) & 255) + int((0xA0 - ((c >> s) & 255)) * 104 / 255)) << s for s in (0, 8, 16))
def strip_cols(th):                                # every colour the strip shows, as drawn (final), then through glass
    if not th: return {glc(c) for c in (0xFF000000, 0xFF303030, 0xFF3070E0, 0xFF00C0F0, 0xFFFFD000)}
    return {glc(c) for c in (0xFF000000, 0xFF303030)} | {glc(tmap(c, 0) | 0xFF000000) for c in (0xFF3070E0, 0xFF00C0F0, 0xFFFFD000)}
def pix(fl, x0, x1, y0, y1):                       # last colour painted on each pixel of the box
    p = {}
    for f in fl:
        for x in range(max(f[0], x0), min(f[2], x1) + 1):
            for y in range(max(f[1], y0), min(f[3], y1) + 1): p[(x, y)] = f[4] | 0xFF000000
    return p
def glassed(fl, x, th=0, y0=10):                   # strip column x..x+3 all glass (marker column: below the triangle)
    p = pix(fl, x, x + 3, y0, 25); return len(p) == 4 * (26 - y0) and set(p.values()) <= strip_cols(th)
def plain(fl, x, th=0, y0=10):
    p = pix(fl, x, x + 3, y0, 25); return len(p) == 4 * (26 - y0) and not set(p.values()) & strip_cols(th)
def hist_plain(fl, th=0):                          # rows 26..95: no glass anywhere
    return not [f for f in fl if f[3] >= 26 and (f[4] | 0xFF000000) in strip_cols(th)]
def tuned_fills(fl): return [f for f in fl if f[3] >= 26 and (f[4] | 0xFF000000) in strip_cols(0)]
def pattern():                                     # history: noise, a carrier off the tuned bar, a carrier on it
    for r in range(WF_ROWS):
        row = bytearray(NMAX)
        for i in range(NMAX): row[i] = 1 if (i * 7 + r * 3) % 11 == 0 else 0
        row[24] = 7 if r < 40 else 0
        if 8 <= r < 30: row[18] = 6; row[17] = row[19] = 3
        mu.mem_write(WF + ((S32(44) + WF_ROWS - r) % WF_ROWS) * NMAX, bytes(row))
mu.mem_write(LAYOUT, b"\x01"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
setctx(0); ticks(5); pattern(); adv(2000); tick()
fills, _ = paint(S32(24))
MK = S8(52); XM = 6 + MK * 4
check("D053 idle (marker on its own, mkhold %d): centre bar in the scope strip (x78..81, rows 10..25, glass), tmk 1" % S8(53),
      S8(136) == 1 and S8(53) in (0, 0xFF) and glassed(fills, TX0, y0=10 if MK != 18 else 13) and S8(296) == 1)
check("D053 idle: the marker column (bar %d) has no hand bar" % MK, MK == 18 or plain(fills, XM, y0=13))
check("D053: the history (rows 26..95) is plain: no glass in it, the centre column drawn like any other", hist_plain(fills))
vfo(2, S32(32)); key(10, 5); key(10, 5)            # two knob steps up, in frequency mode
MK = S8(52); XM = 6 + MK * 4; fills, _ = paint(S32(24))
check("D053 knob moving (2 steps up, marker bar %d, hand hold %d sweeps, hand_t = now): hand bar on the marker column, centre bar stays, tmk 3" % (MK, S8(53)),
      S32(284) == rtos() and glassed(fills, XM, y0=13) and glassed(fills, TX0) and S8(296) == 3 and hist_plain(fills))
log.clear(); adv(300); tick()
check("D053 ... the tick asks for no repaint while nothing changes (tmk stays 3)", S8(296) == 3)
adv(4800); ticks(2); fills, _ = paint(S32(24))
check("D053 5.1 s after the last knob step: hand bar gone (marker hold %d), centre bar stays, tmk 1" % S8(53), plain(fills, XM, y0=13) and glassed(fills, TX0) and S8(296) == 1)
key(10, 4); MK = S8(52); XM = 6 + MK * 4
mu.mem_write(ADDON + 53, b"\0"); fills, _ = paint(S32(24))
check("D053 hand hold ended (marker seeks again, mkhold 0) right after a step: no hand bar", plain(fills, XM, y0=13) and S8(296) == 1)
mu.mem_write(ADDON + 53, b"\xff"); mu.mem_write(ADDON + 288, struct.pack("<I", rtos() + 7500)); fills, _ = paint(S32(24))
check("D053 peak lock (mkhold 0xff, the marker found a carrier by itself): no hand bar", plain(fills, XM, y0=13) and S8(296) == 1)
mu.mem_write(ADDON + 53, b"\0")
for _ in range(3):
    if S8(136) != 0: call(SYM["key_hook"], 0x555, 1, 2)
setctx(0); ticks(3); fills, _ = paint(S32(24))
check("band scope (bars) page: no glass bars", S8(136) == 0 and not [f for f in fills if (f[4] | 0xFF000000) in strip_cols(0)])
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
setctx(0); ticks(3); adv(2000); tick()
key(10, 5)                                          # a hand hold, then the radio seeks (the tuned frequency moves)
mu.mem_write(RP + 0x13E + V * 44, struct.pack("<I", HOME + 3 * STEP)); call(SYM["hf_hook"], HOME + 3 * STEP); setctx(0); tick()
pattern(); fills, _ = paint(S32(24)); MK = S8(52); XM = 6 + MK * 4
check("seeking: the tuned frequency moved (recentre, seek_t = now): no centre bar, no hand bar, tmk 0",
      S32(32) == HOME + 3 * STEP and S32(292) == rtos() and plain(fills, TX0, y0=13) and (MK == 18 or plain(fills, XM, y0=13)) and S8(296) == 0)
adv(1400); tick(); fills, _ = paint(S32(24))
check("... 1.4 s later, still no centre bar", plain(fills, TX0, y0=13))
adv(200); ticks(5); fills, _ = paint(S32(24))
check("... and the centre bar is back", glassed(fills, TX0, y0=13) and S8(296) & 1)
mu.mem_write(RP + 0x13E + V * 44, struct.pack("<I", HOME)); call(SYM["hf_hook"], HOME); setctx(0); tick(); adv(2000); tick()
RENDER = {}
def fin(c): return c | 0xFF000000 if c >> 24 == 0xFD else tmap(c, 1 if c >> 24 == 0xFE else 0) & 0xFFFFFFFF
for tname, tb in (("Stock", 0x03), ("Dark", 0x23), ("Tactical", 0x43)):
    mu.mem_write(SET + 0x97, bytes([tb])); setctx(0); tick(); pattern()
    th = 0 if tb == 0x03 else 1
    # D053 states (marker on bar 25, x106..109): idle (marker seeks), knob (hand hold, step 0.3 s ago), seek (recentre
    # 0.4 s ago, hand hold still on), after (hand hold on, last step 5.1 s ago)
    T0 = rtos()
    for sname, seek_ago, hold, hand_ago in (("idle", 100000, 0, 0), ("knob", 100000, 12, 300), ("seek", 400, 12, 300), ("after", 100000, 12, 5100)):
        mu.mem_write(ADDON + 292, struct.pack("<I", (T0 - seek_ago) & 0xFFFFFFFF)); mu.mem_write(ADDON + 52, bytes([25, hold]))
        mu.mem_write(ADDON + 284, struct.pack("<I", (T0 - hand_ago) & 0xFFFFFFFF))
        fills, texts = paint(S32(24))
        want = {"idle": (1, 0), "knob": (1, 1), "seek": (0, 0), "after": (1, 0)}[sname]
        good = (glassed(fills, TX0, th) if want[0] else plain(fills, TX0, th)) and \
               (glassed(fills, 106, th, 13) if want[1] else plain(fills, 106, th, 13)) and hist_plain(fills, th)
        check("%s, %s: centre bar %s, hand bar %s, history plain" % (tname, sname, "on" if want[0] else "off", "on" if want[1] else "off"), good)   # was `ok`: overwrote the global, hiding earlier FAILs
        RENDER.setdefault(tname, {})[sname] = [f[:4] + [fin(f[4])] for f in fills]
        if sname == "idle": RENDER[tname].update({"wf": RENDER[tname]["idle"], "texts": texts, "bat": [fin(0xFFFFFFFF), fin(0xFE0000FF)]})
    mu.mem_write(ADDON + 52, bytes([18, 0])); mu.mem_write(ADDON + 292, struct.pack("<I", (T0 - 100000) & 0xFFFFFFFF))
mu.mem_write(SET + 0x97, b"\x03"); setctx(0); tick()
# peak lock in ms (was 5 sweeps): mkhold 0xff = peak lock, renewed while the peak stays, released 7.5 s after the last renewal
mu.mem_write(ADDON + 53, b"\0"); mu.mem_write(ADDON + 149, b"\0")
mu.mem_write(ADDON + 53, b"\xff"); mu.mem_write(ADDON + 288, struct.pack("<I", rtos() + 7500)); mu.mem_write(ADDON + 52, b"\x05")
setctx(0); ticks(60)
check("... held (mk stays on bar 5) while time does not pass, however many sweeps run (%d)" % S32(48), S8(52) == 5 and S8(53) == 0xFF)
adv(7600); ticks(60)
check("... 7.6 s later the hold has ended: the marker follows the strongest bar again (bar %d)" % S8(52), S8(52) != 5)
mu.mem_write(ADDON + 53, b"\x03"); mu.mem_write(ADDON + 149, b"\x01"); mu.mem_write(ADDON + 52, b"\x05"); ticks(200)
check("by hand (mk_move): still counted in sweeps: after 200 ticks the marker is off bar 5, back on the carrier (bar %d)" % S8(52), S8(52) == 21)
# battery voltage text, the radio's own path (D047): the stock code at 0x0807bd36.. formats the voltage with the stock
# sprintf 0x0807e608 and the format at 0x0807bdd0 ("%d.%dv", lower-case v; D046 waited for "V", so on the radio the
# stock text stayed) and then calls TEXT_SetText at 0x0807bd62, patched to bat_vtext. The percent site 0x0807bd1a
# ("%d%d%%") goes to bat_text.
FMT_V, FMT_P = 0x0807BDD0, 0x0807BDC4
mu.mem_write(SET + 0x71, b"\x02")                  # Battery Display = Voltage
check("stock formats: voltage %r at 0x0807bdd0, percent %r at 0x0807bdc4" % (img[FMT_V - B:FMT_V - B + 6], img[FMT_P - B:FMT_P - B + 6]),
      img[FMT_V - B:FMT_V - B + 7] == b"%d.%dv\0" and img[FMT_P - B:FMT_P - B + 7] == b"%d%d%%\0")
check("0x0807bd56: the voltage site loads that format (adr r1) and 0x0807bd62 calls bat_vtext; 0x0807bd1a calls bat_text",
      dis(0x0807BD56, 1) == ["adr r1, #0x78"] and dis(0x0807BD62, 1) == ["bl #%#x" % SYM["bat_vtext"]]
      and dis(0x0807BD1A, 1) == ["bl #%#x" % SYM["bat_text"]])
st.pop("lockh", None); VS = 0x20016180; mu.mem_write(VS, bytes(16)); mu.mem_write(HP, struct.pack("<hhhh", 137, 0, 160, 15) + bytes(8) + struct.pack("<I", cbw))
call(0x0807E608, VS, FMT_V, 7, 6)                  # the stock sprintf, as the stock battery code calls it
vstr = bytes(mu.mem_read(VS, 8)).split(b"\0")[0]
log.clear(); call(SYM["bat_vtext"], 0x55, VS)
ts = [bytes(mu.mem_read(l[1][1], 8)).split(b"\0")[0] for l in log if l[0] == "TXT_SET"]
check("voltage: stock sprintf makes %r; stock text widget set to \"\" (%s), our copy %r, widget invalidated" % (vstr, ts, bytes(mu.mem_read(ADDON + 298, S8(297)))),
      vstr == b"7.6v" and ts == [b""] and S8(297) == 4 and bytes(mu.mem_read(ADDON + 298, 4)) == vstr and "WM_Invalidate" in names())
log.clear(); call(SYM["bat_vtext"], 0x55, VS)
check("... the same text again: no extra invalidate", "WM_Invalidate" not in names())
mu.mem_write(MSGP, struct.pack("<iIII", 0x0F, 0x55, 0, 0)); log.clear(); call(cbw & ~1, MSGP)
fr = [l[1] for l in log if l[0] == "GUI_FillRect"]
gl = fr[4:]; xr = 159 - 137
check("voltage paint: rows 2 and 12, a 1 px left side, right side at x%d, then %d glyph runs inside the box (x 1..%d, rows 3..11)" % (xr, len(gl), xr - 1),
      fr[:4] == [[0, 2, 23, 2], [0, 12, 23, 12], [0, 3, 0, 11], [xr, 3, xr, 11]] and gl
      and all(2 <= g[0] <= g[2] <= xr - 2 and 4 <= g[1] <= g[3] <= 10 for g in gl))
xs = sorted({x for g in gl for x in range(g[0], g[2] + 1)})
check("... \"7.6V\" is 19 px wide (x%d..x%d), 1 px clear of both sides" % (xs[0], xs[-1]), xs[0] == 2 and xs[-1] == 20)
RENDER["bat_volt"] = fr
mu.mem_write(SET + 0x71, b"\x00"); mu.mem_write(MSGP, struct.pack("<iIII", 0x0F, 0x55, 0, 0)); log.clear(); call(cbw & ~1, MSGP)
fr2 = [l[1] for l in log if l[0] == "GUI_FillRect"]
check("Battery Display switched to Icon (+0x71 0) after Voltage: stock paint only, no box, no voltage text (%d fills)" % len(fr2),
      len(fr2) == 0 and names() == ["TXT_CB"] and S8(297) == 0)
RENDER["bat_icon"] = fr2
mu.mem_write(SET + 0x71, b"\x01")
mu.mem_write(VS, bytes(16)); call(0x0807E608, VS, FMT_P, 8, 5); log.clear(); call(SYM["bat_text"], 0x55, VS)
ts = [bytes(mu.mem_read(l[1][1], 8)).split(b"\0")[0] for l in log if l[0] == "TXT_SET"]
mu.mem_write(MSGP, struct.pack("<iIII", 0x0F, 0x55, 0, 0)); log.clear(); call(cbw & ~1, MSGP)
fr = [l[1] for l in log if l[0] == "GUI_FillRect"]
check("percent: the stock text as before (%s), box as before (2 px left side), nothing drawn by us" % ts,
      ts == [b"85%"] and S8(297) == 0 and fr == [[0, 2, 23, 2], [0, 12, 23, 12], [0, 3, 1, 11], [xr, 3, xr, 11]])
print("--- 36. Peak-lock hold with a carrier on the waterfall, squelch closed vs open (HA2 radio FAIL 2026-12-08) ---")
# The radio test keyed 446.25 (2 x 0.85 s, 3.7 s apart) next to the HA2 on 446.30; the adjacent carrier (S9+33)
# opened the HA2's squelch. The scope never hops while the receiver is busy (st != 0, as HA1 scope.c), so it only
# sees a carrier that leaves the squelch closed. Time runs TMS ms per radio tick (HA1 measured 27 ticks/s awake).
TMS = 37
for _ in range(3):
    if S8(136) != 1: call(SYM["key_hook"], 0x555, 1, 2)
def mrun(segs, sq_open):
    """segs: [(carrier on?, ms), ...] then 12 s quiet. Returns (lock ms from the start or None, release ms after the
    carrier's end or None, sweeps per second while quiet)"""
    mu.mem_write(ADDON + 52, b"\x00\x00\xff"); mu.mem_write(ADDON + 149, b"\0")   # mk, mkhold, mklast; mkman
    st["nocarrier"] = True; setctx(0)
    s0 = S32(48)
    for _ in range(81): tick(); adv(TMS)
    sps = (S32(48) - s0) * 1000 / (81 * TMS)
    t = 0; lock = end = rel = None
    for on, ms in segs + [(False, 12000)]:
        st["nocarrier"] = not on; mu.mem_write(CTX + 0xE, bytes([2 if on and sq_open else 0]))
        for _ in range((ms + TMS - 1) // TMS):
            tick(); adv(TMS); t += TMS
            held = S8(53) == 0xFF and S8(52) == 21
            if held and lock is None: lock = t
            if on: end = t
            if lock is not None and rel is None and not held and not on: rel = t - end
    st["nocarrier"] = False; setctx(0)
    return lock, rel, sps
KEYUPS = [(True, 850), (False, 2880), (True, 850)]   # the radio test: key-up starts 3.73 s apart
for name, segs, sq, want in (("2 x 0.85 s key-ups, squelch closed (HA1G test)", KEYUPS, False, "lock"),
                             ("one 5 s transmission, squelch closed", [(True, 5000)], False, "lock"),
                             ("2 x 0.85 s key-ups, squelch open (the HA2 radio test)", KEYUPS, True, "none"),
                             ("one 5 s transmission, squelch open", [(True, 5000)], True, "none")):
    lk, rl, sps = mrun(segs, sq)
    if want == "lock":
        check("%s: locks %s ms after the start, released %s ms after the carrier ends (6.5-7.5 s), %.1f sweeps/s"
              % (name, lk, rl, sps), lk is not None and rl is not None and 6500 <= rl <= 7600)
    else:
        check("%s: no sweep while the receiver is busy, so no lock (lock %s)" % (name, lk), lk is None)
print("--- 37. D050/D051: 3-VFO cards as the HA1G / HA1UV ones (fonts, positions, rows), every layout, after # too ---")
# HA1 reference (ink measured on HA1G / HA1UV screenshots of the triple view): zone "All" x2..14,
# channel "C35" x26..42, "+" x66..70, "CTC" x118..134, "L" x148..152 on the top row; name in the big font from x2/3
# ("PICNIC POINT" x3..89); channel frequency in the small font right-aligned to x137 ("462.7000" x94..137), bottom-
# aligned with the name; "W" x148..152 below "L". HA1UV frequency mode: VFO number top left, big frequency from x20.
# Here: card_fonts() (run by fill_hook) must give every card text the HA1 fonts and alignments, and the texts drawn
# with those fonts from the template rects must land on the HA1's columns, in rows that do not touch each other.
FONTS = {"C": SYM["FONTC"], "N": 0x080D85D8}
def fglyph(f, ch):
    """(xsize, xdist, bpl, data address, ysize) of ch in the emWin proportional font at f (chain of ranges)"""
    ys = img[f - B + 24]; p = struct.unpack_from("<I", img, f + 28 - B)[0]
    while p:
        first, last, ci, nxt = struct.unpack_from("<HHII", img, p - B)
        if first <= ord(ch) <= last:
            o = ci - B + (ord(ch) - first) * 8
            return img[o], img[o + 1], img[o + 2], struct.unpack_from("<I", img, o + 4)[0], ys
        p = nxt
    return None
def twf(f, s): return sum(fglyph(f, c)[1] for c in s)
def render(f, s, rect, align):
    """screen pixels with ink: text s in font f, emWin TEXT alignment (bits 0-1: 0 left, 1 right, 2 centre; 4: bottom,
    the font's cell ends on the widget's last row; else top), clipped to the widget"""
    x, y, w, h = rect; tw_ = twf(f, s); ha = align & 3
    x0 = x + w - tw_ if ha == 1 else x + (w - tw_) // 2 if ha == 2 else x
    y0 = y + h - img[f - B + 24] if align & 4 else y
    px = set()
    for c in s:
        xs, xd, bpl, da, ys = fglyph(f, c)
        for r in range(ys):
            for k in range(xs):
                if da and img[da - B + r * bpl + k // 8] >> (7 - k % 8) & 1:
                    X, Y = x0 + k, y0 + r
                    if x <= X < x + w and y <= Y < y + h: px.add((X, Y))
        x0 += xd
    return px
def xs_(px): return (min(a for a, _ in px), max(a for a, _ in px)) if px else None
def ys_(px): return (min(b for _, b in px), max(b for _, b in px)) if px else None
check("card font FONTC: '462.7000' 45 px, 'C35' 18, 'All' 14, 'DCSI' 22 (the HA1 small font's widths); name font "
      "0x080d85d8: 'PICNIC POINT' 88, '146.5200' 53 (the HA1 name font's)",
      (twf(FONTS["C"], "462.7000"), twf(FONTS["C"], "C35"), twf(FONTS["C"], "All"), twf(FONTS["C"], "DCSI"),
       twf(FONTS["N"], "PICNIC POINT"), twf(FONTS["N"], "146.5200")) == (45, 18, 14, 22, 88, 53))
check("FONTC: every printable ASCII character has a glyph (zone and channel names are the user's text)",
      all(fglyph(FONTS["C"], chr(c)) for c in range(32, 127)) and all(fglyph(FONTS["C"], c)[3] for c in "AZaz09+-."))
# D052: FONTC must be our own design: count its glyphs whose ink (position-free) equals a glyph of the firmware's own
# small fonts: the HA2 stock 8 px fonts (the proportional 0x080d4c70 and the 6x8 mono font whose FONT_MONO is at
# 0x080d463c, in the stock file given) and the HA1G small font 0x68918 when the HA1G stock file is next to the HA2 one.
# The D050/D051 FONTC gave 79 (HA1G) and 68 (HA2 mono) here. A few simple shapes may coincide ('+', '-', 'I' ...).
def ink(pts):
    if not pts: return None
    x0, y0 = min(a for a, _ in pts), min(b for _, b in pts)
    return frozenset((a - x0, b - y0) for a, b in pts)
def mono_shapes(data, base, fm):
    pd, _, _, first, last, xs = struct.unpack_from("<IIIHHB", data, fm - base); out = {}
    for c in range(first, last + 1):
        rows = data[pd - base + (c - first) * 8:pd - base + (c - first) * 8 + 8]
        s = ink([(k, r) for r in range(8) for k in range(xs) if rows[r] >> (7 - k) & 1])
        if s: out.setdefault(s, chr(c))
    return out
def ink_shape(data, base, font, ch, prop=None):    # font: an emWin font_t; or prop: a range chain, 8 rows
    ys = 8 if prop else data[font - base + 24]; p = prop or struct.unpack_from("<I", data, font + 28 - base)[0]
    while p:
        first, last, ci, nxt = struct.unpack_from("<HHII", data, p - base)
        if first <= ord(ch) <= last:
            o = ci - base + (ord(ch) - first) * 8; xs, bpl = data[o], data[o + 2]
            da = struct.unpack_from("<I", data, o + 4)[0]
            return ink([(k, r) for r in range(ys) for k in range(xs)
                        if da and data[da - base + r * bpl + k // 8] >> (7 - k % 8) & 1])
        p = nxt
    return None
def prop_shapes(data, base, font):
    out = {}
    for c in range(33, 127):
        s = ink_shape(data, base, font, chr(c))
        if s: out.setdefault(s, chr(c))
    return out
OWN = {chr(c): ink_shape(img, B, FONTS["C"], chr(c)) for c in range(33, 127)}
REFS = [("HA2 6x8 mono font", mono_shapes(stock, B, 0x080D463C)), ("HA2 8 px font", prop_shapes(stock, B, 0x080D4C70))]
ha1g = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "HA1G_V1.01.14.002_20260422.bin")
if os.path.exists(ha1g): REFS.append(("HA1G small font", prop_shapes(open(ha1g, "rb").read(), 0x4000, 0x68918)))
# FONT6 (the meter / scope / boot-logo 6 px font in tempest.c, D016..D039: 34 of its 39 matched the HA2 mono font)
# gets the same check; its ' ', '+', '-' are plain bars.
OWN6 = {c: s for c, s in ((chr(c), ink_shape(img, B, 0, chr(c), SYM["F6_PROP"])) for c in range(33, 127)) if s}
for fn, own, lim in (("FONTC", OWN, 12), ("FONT6", OWN6, 8)):
    same = {rn: sorted(c for c, s in own.items() if s in shapes) for rn, shapes in REFS}
    allsame = sorted(set(sum(same.values(), [])))
    check("%s is our own design: %d of %d glyphs coincide with a firmware font (%s; at most %d allowed)%s"
          % (fn, len(allsame), len(own), "; ".join("%s %d: %s" % (k, len(v), "".join(v)) for k, v in same.items()), lim,
             "" if len(REFS) == 3 else "; HA1G stock file not found, HA1G font not compared"),
          len(allsame) <= lim and all(len(s) > 60 for _, s in REFS))
# card_fonts(): after the stock fill, per card: 12 texts (not the parked CH-n label), the name in the name font
# (left in channel mode, centred in frequency mode), the channel frequency right-aligned, the rest left, all top
PANEL_TXT_IDS = ((0x822, 0x824, 0x842, 0x81e, 0x823, 0x845, 0x83c, 0x839, 0x815, 0x818, 0x81b, 0x80f, 0x83f),
                 (0x827, 0x82b, 0x843, 0x81f, 0x828, 0x846, 0x83d, 0x83a, 0x816, 0x819, 0x81c, 0x810, 0x840),
                 (0x82c, 0x82e, 0x844, 0x820, 0x82d, 0x847, 0x83e, 0x83b, 0x817, 0x81a, 0x81d, 0x811, 0x841))   # tempest.c PANEL_TXT
STUBS2 = {0x0803EAB0: "TEXT_SetFont", 0x0803EAE4: "TEXT_SetAlign"}   # stubbed with the others (STUBS)
mu.mem_write(LAYOUT, b"\x03"); mu.mem_write(0x20000294, struct.pack("<I", HDLG)); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
for i, m in enumerate((0, 2, 0)): mu.mem_write(RP + 0x11F + i * 5, bytes([m]))
DH = 0x99                                          # the dialog dlg_hook just took (MSG hWin)
# D052 (A): fill_hook's first argument is the dialog the stock just filled (0x080399a2 passes r0 on, 0x08073e78 passes
# m->hWin). During a # view change that can be the old, maybe deleted dialog: card_fonts() must leave it alone.
log.clear(); call(SYM["fill_hook"], 0x55, 2, 3, 4, 5, 6)
check("fill_hook with another dialog than the main one (old dialog during #): no font or alignment calls",
      names()[:1] == ["PANEL_FILL"] and not any(l[0] in ("TEXT_SetFont", "TEXT_SetAlign") for l in log))
log.clear(); call(SYM["fill_hook"], DH, 2, 3, 4, 5, 6)
sf = [(l[1][0] - 0x10000, l[1][1]) for l in log if l[0] == "TEXT_SetFont"]
sa = [(l[1][0] - 0x10000, l[1][1]) for l in log if l[0] == "TEXT_SetAlign"]
def wants(bt):        # D051: bt = 4 (bottom) for name, frequency, Tx with the scope off (full-height cards), else 0
    wf, wa = [], []
    for p_, m in enumerate((0, 2, 0)):
        for g in range(1, 13):
            wid = PANEL_TXT_IDS[p_][g]
            wf.append((wid, FONTS["N"] if g == 4 else FONTS["C"]))
            wa.append((wid, ((2 if m else 0) | bt) if g == 4 else (1 | bt) if g == 1 else bt if g == 12 else 0))
    return wf, wa
want_f, want_a = wants(4 if S8(136) == 2 else 0)
check("fill_hook (3 VFOs, scope %s): every card text gets the HA1 font and alignment after the stock fill (36 + 36 "
      "calls; card B in frequency mode: big frequency centred)" % ("off" if S8(136) == 2 else "on"),
      names()[:1] == ["PANEL_FILL"] and sf == want_f and sa == want_a)
for i in range(3): mu.mem_write(RP + 0x11F + i * 5, b"\x00")
mu.mem_write(LAYOUT, b"\x02"); call(SYM["dlg_hook"], MSG); log.clear(); call(SYM["fill_hook"], DH, 2, 3, 4, 5, 6)
def zs_want(lay):    # D093 (ha2-layout O6): zone name and S of each card in the card font, left + vcentred; nothing else
    ids = [0x842, 0x845, 0x843, 0x846][:2 * lay]
    return ([(w, FONTS["C"]) for w in ids], [(w, 0xC) for w in ids])
zf = [(l[1][0] - 0x10000, l[1][1]) for l in log if l[0] == "TEXT_SetFont"]
za = [(l[1][0] - 0x10000, l[1][1]) for l in log if l[0] == "TEXT_SetAlign"]
check("fill_hook (2 VFOs): only the zone and S of both cards get the card font (D093), the rest keeps the stock fonts",
      (zf, za) == zs_want(2))
# D051 (radio D050: after # into the triple view the cards kept the 8 px fonts): the view change creates a new main
# dialog; the stock WM_INIT_DIALOG (DLG_MainCb) fills its cards before dlg_hook knows the new dialog and layout, so
# dlg_hook sets the fonts itself once it does. # cycle: 1 -> 2 -> 3 VFOs, each a new dialog.
for i, m in enumerate((0, 2, 0)): mu.mem_write(RP + 0x11F + i * 5, bytes([m]))
oldmode = S8(136)                                  # S->mode: 0 bars, 2 off (scope_load reads the setting once)
for scope, mode, bt in (("on", 0, 4 * 0), ("off", 2, 4)):
    mu.mem_write(ADDON + 136, bytes([mode])); seen = []
    for lay in (1, 2, 3):
        mu.mem_write(LAYOUT, bytes([lay])); log.clear(); call(SYM["dlg_hook"], MSG)
        seen.append(([(l[1][0] - 0x10000, l[1][1]) for l in log if l[0] == "TEXT_SetFont"],
                     [(l[1][0] - 0x10000, l[1][1]) for l in log if l[0] == "TEXT_SetAlign"]))
    check("view change with # (1 -> 2 -> 3 VFOs, new dialog each), scope %s: the new triple-view cards get the HA1 "
          "fonts and alignments in WM_INIT_DIALOG (36 + 36 calls), the single and dual views only zone + S (D093)" % scope,
          seen[0] == zs_want(1) and seen[1] == zs_want(2) and seen[2] == wants(bt))
mu.mem_write(ADDON + 136, bytes([oldmode]))
for i in range(3): mu.mem_write(RP + 0x11F + i * 5, b"\x00")
mu.mem_write(LAYOUT, b"\x02"); call(SYM["dlg_hook"], MSG)
# the texts of one card at their widest, with the font / alignment card_fonts() gives them
CARD = [("zone", 0x842, "C", 0, "All"), ("channel", 0x81e, "C", 0, "C29"), ("sign", 0x83c, "C", 0, "+"),
        ("V", 0x839, "C", 0, "V"), ("S", 0x845, "C", 0, "S"), ("TA/FR", 0x815, "C", 0, "TA"),
        ("tone", 0x818, "C", 0, "DCSI"), ("power", 0x81b, "C", 0, "L"),
        ("name", (0x823, 0x828, 0x82d), "N", 0, "PICNIC POINT"), ("frequency", (0x824, 0x82b, 0x82e), "C", 1, "462.7000"),
        ("W/N", 0x80f, "C", 0, "W")]
def card_px(rows, p, texts=None, bt=0):
    r = {w[0]: w[1:] for w in rows}; out = {}
    for nm_, ids, f, al, s in CARD:
        s = (texts or {}).get(nm_, s)
        wid = ids[p] if isinstance(ids, tuple) else ids + p
        out[nm_] = render(FONTS[f], s, r[wid], al | (bt if nm_ in ("name", "frequency") else 0))
    return out
# (name, template rows, bottom flag card_fonts() uses there): the flash templates, and the RAM copies tpl_hook makes
# with the scope on (compact) and off (full height; Soft Key Bar Hide stretches it to 32-px cards, y x 96/78)
variants = [("compact (scope on)", [struct.unpack_from("<Hhhhh", img, 0x080A9F08 - B + 28 * i + 8) for i in range(46)], 0),
            ("full height (scope off)", [struct.unpack_from("<Hhhhh", img, F3 - B + 28 * i + 8) for i in range(46)], 4)]
old97 = mu.mem_read(SET + 0x97, 1); oldmode = S8(136)
for mode, bt in ((0, 0), (2, 4)):
    for nm, bit in (("Soft Key Bar Show", 0), ("Soft Key Bar Hide", 0x80)):
        mu.mem_write(ADDON + 136, bytes([mode])); mu.mem_write(SET + 0x97, bytes([old97[0] & 0x7F | bit])); log.clear()
        call(SYM["tpl_hook"], 0x080A9F08, 46, 0x08073C89, 0x55, 0, 16)
        variants.append(("RAM copy, scope %s, %s" % ("off" if mode else "on", nm), tpl_rows(SKR, 46), bt))
mu.mem_write(SET + 0x97, bytes(old97)); mu.mem_write(ADDON + 136, bytes([oldmode]))
HA1X = {"zone": (2, 14), "channel": (26, 42), "sign": (66, 70), "tone": (118, 134), "power": (148, 152),
        "name": (2, 89), "frequency": (94, 137), "W/N": (148, 152)}
for nm, rows, bt in variants:
    bad = []
    cards = {w[0]: w[1:] for w in rows}
    for p in range(3):
        cy, ch = cards[0x85e + p][1], cards[0x85e + p][3]
        px = card_px(rows, p, None, bt)
        ref = card_px(rows, p, {"channel": "C35", "tone": "CTC"}, bt)    # the HA1G shot's texts for the x check
        for k, (a, b) in HA1X.items():
            got = xs_(ref[k] if k in ("channel", "tone") else px[k])
            if not got or abs(got[0] - a) > 1 or abs(got[1] - b) > 1: bad.append("card %d %s at x%s, HA1 x%d..%d" % (p, k, got, a, b))
        top = [ys_(px[k]) for k in ("zone", "channel", "power")]             # capitals / digits: rows 0..6
        sg, tn = ys_(px["sign"]), ys_(ref["tone"])
        if len(set(top)) != 1 or top[0][0] < cy + 1 or not (top[0][0] < sg[0] and sg[1] <= top[0][1]) \
                or tn != (top[0][0] + 1, top[0][1] + 1):        # D051: sign rows 2..6 of the row, tone 1 px lower (HA1G)
            bad.append("card %d: top row not one line inside the card %s, sign %s, tone %s" % (p, top, sg, tn))
        nm_y = ys_(render(FONTS["N"], "PICNIC", {w[0]: w[1:] for w in rows}[(0x823, 0x828, 0x82d)[p]], bt))
        if nm == "RAM copy, scope off, Soft Key Bar Hide":   # D051: the HA1G's rows (bar hidden, 32-px cards), line + n
            rel = {k: (v[0] - cy, v[1] - cy) for k, v in (("top", top[0]), ("sign", sg), ("tone", ys_(ref["tone"])),
                   ("name", nm_y), ("frequency", ys_(px["frequency"])), ("W/N", ys_(px["W/N"])))}
            want = {"top": (2, 8), "sign": (4, 8), "tone": (3, 9), "name": (12, 21), "frequency": (15, 21), "W/N": (22, 28)}
            if rel != want: bad.append("card %d rows %s, HA1G %s" % (p, rel, want))
        if ys_(px["frequency"])[1] != nm_y[1]: bad.append("card %d: frequency not bottom-aligned with the name" % p)
        if not (top[0][1] < nm_y[0]): bad.append("card %d: name touches the top row" % p)
        wy, ly = ys_(px["W/N"]), ys_(px["power"])
        if not (wy[0] > ly[1] and wy[1] <= cy + ch - 2): bad.append("card %d: W/N %s not below L %s inside the card" % (p, wy, ly))
        allpx = [(k, v) for k, v in px.items()]
        for i, (ka, va) in enumerate(allpx):
            if any(X < 0 or X > 159 or Y <= cy or Y >= cy + ch for X, Y in va if not (ka == "name")):
                bad.append("card %d: %s outside the card" % (p, ka))
            grow = {(X + dx, Y + dy) for X, Y in va for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
            for kb, vb in allpx[i + 1:]:
                if grow & vb: bad.append("card %d: %s touches %s" % (p, ka, kb))
    check("3 VFOs, %s: every card text on the HA1 columns (+-1 px), top row one line, frequency bottom-aligned with "
          "the name, W/N below L, nothing touching or outside the card %s" % (nm, bad or ""), not bad)
check("the bar-hidden full cards (Soft Key Bar Hide, scope off) were checked against the HA1G rows",
      any(v[0] == "RAM copy, scope off, Soft Key Bar Hide" for v in variants))
fms = []
for nm, rows, bt in variants:
    r0 = {w[0]: w[1:] for w in rows}
    fms.append((xs_(render(FONTS["C"], "2", r0[0x843], 0))[0], xs_(render(FONTS["N"], "446.2500", r0[0x828], 2 | bt))))
check("frequency mode (HA1UV card 2: number x2, \"446.2500\" x20..71): number x%s, big frequency x%s, every layout"
      % (sorted(set(f[0] for f in fms)), sorted(set(f[1] for f in fms))), all(f == (2, (20, 71)) for f in fms))
# D052 (B): Tx (0x83f) shares the frequency row. The stock fill (0x08047f60) writes "Tx" only when the VFO record's
# byte +2 is 1 and clears that byte in channel mode first, so Tx never shows with the channel frequency; in frequency
# mode the frequency widget holds "AM" or a blank. Check the stock code, then that Tx touches nothing in frequency mode.
check("stock: channel mode clears the record's Tx byte (0x08048054) before \"Tx\" is chosen from it (0x08048fc6..d0); "
      "frequency mode puts \"AM\" or \" \" in the frequency widget (0x080488a4..b6)",
      dis(0x08048032, 1) == ["add.w r1, r5, r5, lsl #2"] and dis(0x0804803C, 3) == ["ldrb r0, [r0, #4]", "cmp r0, #0", "bne #0x8048140"]
      and dis(0x08048042, 1) == ["movs r1, #0"] and dis(0x08048054, 1) == ["strb r1, [r0, #2]"]
      and dis(0x08048FC6, 3) == ["ldrb r0, [r0, #2]", "cmp r0, #1", "bne #0x8048fd6"] and stock[0x0804903C - B:0x0804903F - B] == b"Tx\0"
      and dis(0x080488A4, 1) == ["ldrb r0, [r0, #3]"] and stock[0x08048C4C - B:0x08048C4F - B] == b"AM\0"
      and stock[0x08048C50 - B:0x08048C52 - B] == b" \0")
badtx = []
for nm, rows, bt in variants:
    r0 = {w[0]: w[1:] for w in rows}
    for p in range(3):
        cy, ch = r0[0x85e + p][1], r0[0x85e + p][3]
        fm = {"number": render(FONTS["C"], "2", r0[0x842 + p], 0),
              "big frequency": render(FONTS["N"], "446.2500", r0[(0x823, 0x828, 0x82d)[p]], 2 | bt),
              "AM": render(FONTS["C"], "AM", r0[(0x824, 0x82b, 0x82e)[p]], 1 | bt),
              "Tx": render(FONTS["C"], "Tx", r0[0x83f + p], bt)}
        for k, wid, s in (("sign", 0x83c, "+"), ("V", 0x839, "V"), ("S", 0x845, "S"), ("TA/FR", 0x815, "TA"),
                          ("tone", 0x818, "DCSI"), ("power", 0x81b, "L"), ("W/N", 0x80f, "W")):
            fm[k] = render(FONTS["C"], s, r0[wid + p], 0)
        tx = fm["Tx"]
        if len(tx) < 10 or any(Y <= cy or Y >= cy + ch for _, Y in tx): badtx.append("%s card %d: Tx %s" % (nm, p, xs_(tx)))
        grow = {(X + dx, Y + dy) for X, Y in tx for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        badtx += ["%s card %d: Tx touches %s" % (nm, p, k) for k, v in fm.items() if k != "Tx" and grow & v]
check("3 VFOs, frequency mode with Tx shown (\"AM\" in the frequency widget): Tx whole inside the card, touching "
      "nothing, every layout %s" % (badtx or ""), not badtx)
print("--- 38. cards-rx-tx: S-bar while B / C receive (2/3 VFOs); cards-txlabel: TX tone tag on the transmitting card ---")
TXT = []
def settext(uc, addr, size, ud):                  # runs after section 20's TXT_SET stub (it logged the handle, then cleared r0)
    h = [l for l in log if l[0] == "TXT_SET"][-1][1][0]
    TXT.append((h, bytes(uc.mem_read(R(UC_ARM_REG_R1), 16)).split(b"\0")[0].decode()))
mu.hook_add(UC_HOOK_CODE, settext, begin=0x0803EADE, end=0x0803EADE)
old49 = mu.mem_read(SET + 0x49, 1); oldvf = bytes(mu.mem_read(RP + 0x13E, 3 * 44))
mu.mem_write(SET + 0x49, bytes([old49[0] & 0x80]))                     # VFO A selected
C3 = 146_000_000
def strip(): return [h for h in st["wins"] if st["wins"][h][:4] == (0, 0, 160, 16)][-1]
for lay in (2, 3):
    rxv = "B" if lay == 2 else "C"                                      # the carrier (SIG) on B (2 VFOs) / C (3 VFOs)
    for i, f in enumerate((HOME, SIG, C3) if lay == 2 else (HOME, C3, SIG)): mu.mem_write(RP + 0x13E + i * 44, struct.pack("<I", f))
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
    setctx(0); call(SYM["hf_hook"], HOME); ticks(4)
    call(SYM["hf_hook"], SIG)                                          # the stock watch parks on B / C
    setctx(2); ticks(3); d_rx = S16(16)
    _, tx_ = paint(strip())
    check("%d VFOs, A selected, VFO %s receiving a -85 dBm carrier: the meter reads it (%d dBm, was -200 before: "
          "D016 read only on A), RX badge \"RX%s\"" % (lay, rxv, d_rx, rxv), -95 <= d_rx <= -75 and ("RX" + rxv) in tx_)
    call(SYM["hf_hook"], HOME); tick(); d_pk = S16(16); call(SYM["hf_hook"], SIG); tick()
    check("%d VFOs: the watch peeking at A (noise) during B/C's RX is not read (%d -> %d dBm)" % (lay, d_rx, d_pk), d_pk == d_rx)
    setctx(0); ticks(2)
    check("%d VFOs, squelch closed, watch on %s: idle readings stay the selected VFO's only (D016; %d)" % (lay, rxv, S16(16)), S16(16) == -200)
    call(SYM["hf_hook"], HOME); ticks(2)
setctx(2); ticks(3)
check("A receiving (selected VFO): the meter as before (%d dBm, noise)" % S16(16), -135 <= S16(16) <= -115)
setctx(0); ticks(2)
# cards-txlabel: TX tone tag. Records: the context's channel (CHAN, as tx_pw) +0x1b/+0x1c. While A transmits with a TX
# tone, the RX tone tag window (section 27: x92 w54 on the card's top row; single view x92 since r12) sits on card A and paints
# "CTC 100.0" / "DCS 023N" in the RX tag's font (13 px stock font in views 1/2, FONT6 in view 3); colours: the RX rule
# in red (red card: white tag, red text; single view: red tag, white text). The stock CTC/DCS label is never written.
def txrec(b1b, b1c): mu.mem_write(CHAN + 0x1B, bytes([b1b, b1c]))
for v in range(3): mu.mem_write(RP + 0x12A + v * 44, bytes(0x2C)); mu.mem_write(RP + 0x12A + v * 44 + 0x1C, b"\x40")   # RX tone CTCSS: "CTC"
CT = struct.unpack("<50H", img[0x080AFE60 - B:0x080AFE60 - B + 100]); DT = struct.unpack("<105H", img[0x080AFEC4 - B:0x080AFEC4 - B + 210])
C_TAGW, C_TXP = 0xFFEFF3FF, 0xFFC80000
F6S = struct.pack("<6I4BI", 0x0801D4A9, 0x0801D7B1, 0x0801D7FD, 0x0801D803, 0, 0, 8, 8, 1, 1, SYM["F6_PROP"])
assert img.count(F6S) == 1; FONT6 = img.find(F6S) + B   # tempest.c FONT6 (static: found by its F6_PROP pointer)
RECTS[0x10000 + 0x81c] = (148, 16 + 57, 157, 16 + 66)
_lockh = st.get("lockh"); st["lockh"] = lockh27                          # section 27's window rects
def tagwin(x):
    ws = [h for h, w in st["wins"].items() if w[0] == x]
    return ws[-1] if ws else None
def txtag(x):
    h = tagwin(x)
    if h is None: return None, None, None, None
    fills, texts = paint(h)
    cols = [l[1][0] for l in log if l[0] == "GUI_SetColor"]; fonts = [l[1][0] for l in log if l[0] == "GUI_SetFont"]
    return texts, (fills[0][4] if fills else None), (cols[-1] if cols else None), (fonts[-1] if fonts else None)
DUMP = {}
FT13 = 0x080D69DC
def tagdump(x, card):
    texts, bg, fg, ft = txtag(x); h = tagwin(x); w = st["wins"][h]
    tr = [l[2] for l in log if l[0] == "text"]
    return {"text": texts[0] if texts else "", "bg": bg, "fg": fg, "font": ft, "rect": list(w[:4]), "card": card, "trect": list(tr[-1]) if tr and tr[-1] else None}
for lay, x, tw_, fnt in ((3, 92, 55, FONT6), (2, 92, 54, FT13), (1, 92, 54, FT13)):
    if lay == 1: RECTS[0x10000 + 0x81b] = (148, 32, 157, 47)
    elif lay == 2: RECTS[0x10000 + 0x81b] = (148, 16 + 18, 157, 16 + 27)
    else: RECTS[0x10000 + 0x81b] = (148, 16 + 17, 157, 16 + 26)
    mu.mem_write(LAYOUT, bytes([lay])); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
    for h in [h for h, w in list(st["wins"].items()) if w[0] in (92, 96)]: del st["wins"][h]
    setctx(0); call(SYM["hf_hook"], HOME); ticks(2)
    r = RECTS[0x10000 + 0x81b]; ya, ha = r[1] - 16, min(16, r[3] - r[1] + 1)
    # the RX tag on the same card (A receives CTCSS 141.3, no RX tone on the channel), for the render
    st["cx"] = ("c", 1413); mu.mem_write(CHAN + 0x18, b"\0\0"); BKREG[0x51] = 0; setctx(3); log.clear(); ticks(4)
    rxd = tagdump(x, 0xFF00A000 if lay >= 2 else 0xFFFFFFFF) if tagwin(x) else None
    check("%d VFO(s), A receiving CTCSS 141.3: the RX tag x%d w%d paints \"CTC 141.3\" (%s)" % (lay, x, tw_, rxd and (rxd["rect"], rxd["text"])),
          rxd is not None and rxd["rect"][0] == x and rxd["rect"][2] == tw_ and rxd["text"] == "CTC 141.3")
    DUMP[("RX", lay)] = rxd
    for b1b, b1c, want in ((0x43, 0xE8, "CTC 100.0"), (0x40, 12, "CTC %d.%d" % (CT[12] // 10, CT[12] % 10)), (0x80, 0x13, "DCS 023N"), (0xC1, 0xEC, "DCS 754I")):
        setctx(0)                                                       # any RX tone tag gone first (600 ms gap, 3 s hold)
        for _ in range(3): at(S32_(TK) + 4000); tick()
        txrec(b1b, b1c); setctx(1); TXT.clear(); log.clear(); tick(); cr = creates(); t1 = list(TXT)
        texts, bg, fg, ft = txtag(x)
        if b1b == 0x43: DUMP[("TX", lay)] = tagdump(x, C_TXP if lay >= 2 else 0xFFFFFFFF)
        red = lay >= 2
        okc = (bg, fg) == ((C_TAGW, C_TXP) if red else (C_TXP, C_TAGW))
        TXT.clear(); call(SYM["fill_hook"], 0x99, 2, 3, 4, 5, 6); log.clear(); tick(); cr2 = creates(); t2 = list(TXT)
        setctx(0); TXT.clear(); log.clear(); tick(); dl = "WM_DeleteWin" in names(); t3 = list(TXT)
        check("%d VFO(s), A transmits with TX tone %02x %02x: tag x%d y%d w%d h%d on card A (%s) paints \"%s\" (%s) in the RX tag font %#x (%s), "
              "%s (bg %s fg %s); stock label not written (%s %s %s), no new tag after the stock fill (%s); after TX the tag is deleted (%s)"
              % (lay, b1b, b1c, x, ya, tw_, ha, cr, want, texts, fnt, hex(ft or 0), "white tag, red text on the red card" if red else "red tag, white text",
                 hex(bg or 0), hex(fg or 0), t1, t2, t3, cr2, dl),
              cr == [[x, ya, tw_, ha]] and texts == [want] and ft == fnt and okc and t1 == [] and t2 == [] and t3 == [] and cr2 == [] and dl and S8(139) == 0)
    txrec(0, 0); setctx(1); TXT.clear(); log.clear(); tick(); cr = creates(); setctx(0); tick()
    check("%d VFO(s), no TX tone: no tag, the label is not touched (%s %s)" % (lay, cr, TXT), cr == [] and TXT == [] and S8(139) == 0)
mu.mem_write(LAYOUT, b"\x03"); mu.mem_write(MSG, struct.pack("<iIII", 0x1D, 0x99, 0, 0)); call(SYM["dlg_hook"], MSG)
RECTS[0x10000 + 0x81d] = (148, 16 + 69, 157, 16 + 78)
mu.mem_write(SET + 0x49, bytes([(old49[0] & 0x80) | 2 << 2])); setctx(0); tick()
txrec(0x43, 0xE8); setctx(1); TXT.clear(); log.clear(); tick(); cr = creates(); texts, _, _, _ = txtag(92); setctx(0); tick()
check("3 VFOs, C selected and transmitting: the tag on card C (x92 y69 w55 h10: %s) \"CTC 100.0\" (%s), label untouched (%s)" % (cr, texts, TXT),
      cr == [[92, 69, 55, 10]] and texts == ["CTC 100.0"] and TXT == [])
# TX tone tag: split tones (RX 165.5, TX 114.8): the tag shows the TX tone; with reverse on (+0x1e bits 6:5, the stock
# TX tone 0x08018f0c then sends +0x18) the RX tone; reverse with no RX tone: no tag. DCS TX with an RX CTCSS: the DCS.
old1e = bytes(mu.mem_read(CHAN + 0x1E, 1)); old18 = bytes(mu.mem_read(CHAN + 0x18, 2))
def txcase(b18, b1b, rev):
    mu.mem_write(CHAN + 0x18, bytes(b18)); txrec(*b1b); mu.mem_write(CHAN + 0x1E, bytes([(old1e[0] & 0x9F) | rev << 5]))
    setctx(0)
    for _ in range(3): at(S32_(TK) + 4000); tick()
    setctx(1); TXT.clear(); log.clear(); tick(); cr = creates(); texts, _, _, _ = txtag(92); setctx(0); tick()
    return cr, texts
for b18, b1b, rev, want in (((0x46, 0x77), (0x44, 0x7C), 0, "CTC 114.8"), ((0x46, 0x77), (0x44, 0x7C), 1, "CTC 165.5"),
                            ((0x46, 0x77), (0x44, 0x7C), 2, "CTC 165.5"), ((0x46, 0x77), (0x80, 0x13), 0, "DCS 023N"),
                            ((0xC1, 0xEC), (0x44, 0x7C), 1, "DCS 754I"), ((0, 0), (0x44, 0x7C), 1, None)):
    cr, texts = txcase(b18, b1b, rev)
    check("TX tone tag, RX %02x%02x TX %02x%02x reverse %d: %s (%s %s), label untouched (%s)" % (b18 + b1b + (rev, want or "no tag", cr, texts, TXT)),
          (cr == [] and not texts) if want is None else (cr == [[92, 69, 55, 10]] and texts == [want] and TXT == []))
mu.mem_write(CHAN + 0x1E, old1e); mu.mem_write(CHAN + 0x18, old18); txrec(0x43, 0xE8)
# margins: every RX / TX tag text, centred as emWin does ((w - advance) / 2), keeps >= 1 px of tag colour on each side
alltx = ["CTC %d.%d" % (c // 10, c % 10) for c in CT] + ["DCS %03o%s" % (d, k) for d in DT for k in "NI"] + ["No tone"]
trs = {lay: DUMP[(k, lay)]["trect"] for k in ("RX", "TX") for lay in (1, 2, 3)}
check("text rect inside the tag: 3 VFOs (55 px) starts 1 px in (1..55), views 1/2 (54 px) 0..53 (%s)" % trs,
      all(DUMP[(k, 3)]["trect"][::2] == [1, 55] and DUMP[(k, 2)]["trect"][::2] == [0, 53] and DUMP[(k, 1)]["trect"][::2] == [0, 53] for k in ("RX", "TX")))
def marg(f, s, t0, w=54):                                                 # ink margins inside the tag (0..w-1), text rect t0..w-1+t0
    px = {(a, b) for a, b in render(f, s, (t0, 0, w, 40), 2) if a < w}
    return (min(a for a, _ in px), w - 1 - max(a for a, _ in px)) if px else (w, w)
badm = ["view %d %s: %s" % (lay, s, marg(f, s, t0, w)) for lay, f, t0, w in ((3, FONT6, 1, 55), (2, FT13, 0, 54), (1, FT13, 0, 54)) for s in alltx if min(marg(f, s, t0, w)) < 1]
check("every RX / TX tag text has >= 1 px of tag colour on both sides (FONT6 \"CTC 100.0\" 3 VFOs: %s, was %s at the tag edge; 13 px: %s) %s"
      % (marg(FONT6, "CTC 100.0", 1, 55), marg(FONT6, "CTC 100.0", 0), marg(FT13, "CTC 100.0", 0), badm[:4] or ""), not badm)
# the 3-VFO tag x92..146 clears the card's "S" (0x845+card, x86) and "L" (0x81b+card, x148) in every template, 1 px gap
badg = []
for nm, rows, _ in variants:
    r0 = {w[0]: w[1:] for w in rows}
    for p in range(3):
        if 0x845 + p in r0:
            sx = xs_(render(FONTS["C"], "S", r0[0x845 + p], 0))
            if sx and sx[1] >= 91: badg.append("%s card %d S ink to x%d" % (nm, p, sx[1]))
        if 0x81b + p in r0:
            lx = xs_(render(FONTS["C"], "L", r0[0x81b + p], 0))
            if lx and lx[0] <= 147: badg.append("%s card %d L ink from x%d" % (nm, p, lx[0]))
check("3 VFOs: the tag x92..146 keeps 1 px from the \"S\" and the \"L\" in every card template %s" % (badg or ""), not badg)
if os.environ.get("TEMPEST_TXDUMP"):                                      # PNG: RX and TX tag on card A's top row per view (x4)
    from PIL import Image, ImageDraw
    rgb = lambda c: ((c >> 16) & 255, (c >> 8) & 255, c & 255)
    sheet = Image.new("RGB", (2 * 160 * 4 + 16, 3 * 104), (40, 40, 40))
    for col, kind in enumerate(("RX", "TX")):
        for i, lay in enumerate((1, 2, 3)):
            d = DUMP[(kind, lay)]; x, y, w, h = d["rect"]; im = Image.new("RGB", (160, 22), rgb(d["card"]))
            dr = ImageDraw.Draw(im); oy = 3; dr.rectangle((x, oy, x + w - 1, oy + h - 1), fill=rgb(d["bg"]))
            fy = (h - img[d["font"] - B + 24]) // 2                     # emWin vertical centring (font YSize), may be < 0
            tr = d["trect"]                                              # the firmware's own text rect (window coords)
            for X, Y in render(d["font"], d["text"], (x + tr[0], oy + fy, tr[2] - tr[0] + 1, 40), 2):
                if oy <= Y < oy + h and x <= X < x + w: im.putpixel((X, Y), rgb(d["fg"]))
            sheet.paste(im.resize((640, 88), Image.NEAREST), (col * 656, i * 104 + 8))
    sheet.save(os.environ["TEMPEST_TXDUMP"])
mu.mem_write(SET + 0x49, bytes(old49)); mu.mem_write(RP + 0x13E, oldvf)
if os.environ.get("TEMPEST_RENDER"):
    import json; json.dump(RENDER, open(os.environ["TEMPEST_RENDER"], "w"))
print("ALL OK" if ok else "FAILED"); sys.exit(0 if ok else 1)
