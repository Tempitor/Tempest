#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""
build_ha2.py - Tempest HA2 build (the current line; one script for every build from D041 on).

Test builds: TEMPEST_REV=D042 build_ha2.py ... (state magic 'TD42', version text "V1.00.07 D042"); the default
TEMPEST_REV=D041 rebuilds D041 byte for byte. Compile the add-on with the same TEMPEST_REV (build.sh does both).
Release builds: TEMPEST_REV=P001 TEMPEST_SEMVER=v1.2.0 (state magic 'TP01', Radio Information shows the release name
"Tempest v1.2.0" as the HA1G/HA1UV do, boot logo "v1.2.0 (V1.00.07.007)"). D builds are unchanged.

D041: D040 with long 0 no longer also opening the stock Squelch window: once the scope used the long press, the number-key dispatcher drops its key message (0x0802f02a strh/movs -> bl long0 glue -> long0_eat; same fix as HA1G/HA1UV D056). D040: D039 with long 0 (scope toggle) and the waterfall keys ignored while the keypad is locked, and the S-meter correction cal_db +2 (was +17, set on cable noise in M08; the HA2 read 15 dB above the HA1UV on the same signal). D039: D038 with the key-lock path fixed: the lock glue went back to 0x08039053, inside its own b.w at 0x08039050, so any key the lock refuses ran half an instruction and the radio restarted (every build since M11); it now runs the covered ldr r0, [r5, #4] and goes on at 0x08039055. D038: D037 with side keys kept from transmitting off the main screen (menus, Tempest option pages, the waterfall), for Side Key PTT and a side key set to the stock Prog PTT alike. D037: D035 with PTT Delay moved from settings +0x4a (the stock power-on zone of VFO B) to +0x6f (EEPROM 0x10b, reserved and 00 in stock), so the two no longer overwrite each other (D036 used +0x80, a stock table byte, and was not flashed). D035: D034 with "No tone" after 1.5 s of RX without a valid tone when scan mode is never entered (the HA2 detector runs without it), and only the first invalid DCS word of an RX logged. D034: D033 with the tone decode reading REG_68 (CTCSS) and REG_69/6A (DCS) itself, so an invalid DCS word (the 0xaaaaaa a CTCSS signal gives) no longer hides the CTCSS; a scan mode left over in REG_51 is taken over and put back at RX end; the watch-away path writes the stock REG_51 back; HA1UV tag colours in the right byte order; idle watch hops not logged. D033: D032 plus a tone-tag event log in add-on RAM (0x2002CC40, 96 entries: RX state, tuned frequency, RX start/end, watch away, REG_51 rewrites, scan mode, scanner results), an RX-start counter, and the HA1UV tag colours. D032: D031 plus the HA1UV-style tone tag on the single-view card top row (x96..149, stock 13 px font; the meter strip tag is gone), a CTCSS scanner that notices when the stock rewrites REG_51 or the watch parks on another VFO (no "No tone" unless the scanner ran 1.2 s unbroken; diagnostics in the add-on state), and 2-VFO from single B or C always showing A+B (module 5 case 2: our VFO count 3 sent stock to B+C or A+C). D031: D030 with the D030 hardware fixes (tone tag: a squelch drop under 600 ms on the same frequency is the same RX, so dual watch no longer restarts the CTCSS decode; no CTCSS after a DCS code in the same RX (its 134.4 Hz turn-off tail); meter strip tag box from x0). D030: D029 plus the CTCSS/DCS tone tag on the receiving card in the 2- and 3-VFO views (as the HA1UV; the meter strip keeps it in the single view only) and the Tempest boot logo with the build and stock version (0x080492dc bl 0x08015a24, the stock boot picture -> bl logo_draw; run tools/gen_logo.py REV before compiling the add-on). D029: D028 with the row-127 bottom line on the Tempest option pages too with Soft Key Bar Hide. D028: D027 with the 1 px bottom line back on row 127 with Soft Key Bar Hide (as the HA1UV). D027: no bottom line with Soft Key Bar Hide and the main screen after a new Soft Key Bar setting. D026: D025 plus the full zone name in the Zone list (stock cut it at 8 characters), the soft key bar hidden on the menus, lists and Tempest option pages with Soft Key Bar = Hide (as the HA1UV), and the Band Scope / Theme titles 1 px left. D025: D024 plus the battery outline right side on screen (x159) and HA1UV frame
  lines on the Tempest option pages (title bar and soft keys). D024: D023 plus Band C in Band Setting (6 rows: BandA, BandB, BandC,
  A & B, B & A, A & B & C), PTT Delay (SideKey Setting 11: Off / 100..500 ms, settings +0x4a, Mmi queue receive
  0x0803f14e -> pd_recv) and the battery outline drawn as the HA1UV (text colour, 2 px left side, no tip).
  D023: D022 plus the battery % in a battery outline (status bar, as the HA1UV). D022: D021 plus HA1UV review fixes (light radio-button dots and ticks, 3 px
  after the meter VFO letter, "VFO-C" in the channel list, Band Scope Span / Step header and kHz steps, header
  dividers back at their stock x after the 1 px shift). D021: D020 plus HA1UV lines (no side lines on menus and lists,
  one line above the soft keys, single-view line at y32). D020: D019 plus the Dark theme on alpha-0 stock colours (status bar, menu lists,
  card frame lines). D019: D018 plus HA1UV look fixes (scope stays on the selected VFO with 3 VFOs,
themed white fills -> background, dark 1-VFO meter strip, 1 px card joins without side frames). D018 was D017 plus Soft Key Bar Show/Hide (SideKey Setting 10), the bars span line
with 4 decimals and a margin, and a left margin for the 2-VFO channel name. D017 was D016 plus the VFO-C row in the channel list. D016 was D015 hardware-test fixes (meter follows the selected VFO, TX power level, 6 px font letters, 4 decimals on every panel and the waterfall). D015 was D014 plus the CTCSS/DCS tone tag (meter strip and waterfall info line). D014 was D013 plus Side Key PTT with the screen dark (glue 0x0803f2f2). D013 (Tempest v1.1.0 port, part 1) was M12 plus the TX strip (power level bar, battery voltage,
TX badge), the RX badge, the waterfall info line with 70 history rows, and the waterfall in the single-VFO view only.
M12 was M11 with Side Key PTT moved from Radio Setting (item 22) to Radio Setting ->
SideKey Setting (item 9), as HA1G has it under Key Function; Radio Setting has 21 items again.
M11 is M10 plus themes and side-key PTT (Radio Setting -> 21 "Theme": Stock / Dark /
Tactical, 22 "Side Key PTT": Off / On, both kept in settings +0x97 bits 5-6 / 3-4, as HA1G D020 / D003).
M10 is M09 plus Radio Setting -> 20 "Band Scope" (scope off or span
+/-90 .. +/-450 kHz, kept in settings +0x97). M09 is M08 (S-meter offsets, waterfall over Menu/Exit, no TX card, faster
sweep) with the screen fixes from the M08 test: the bars page HA1G style at the bottom over Menu/Exit in every
layout, 2-/3-VFO cards compact while the scope is on and full height while it is off, the S-meter strip in the
card colour with the VFO letter, and the waterfall page cleared in full.

  usage: [TEMPEST_REV=D0NN] build_ha2.py HA2_appV1.00.07.007_1111.bin OUT.bin [--cave addon/tempest_cave.bin]

Compile the add-on first with `addon/make_addon.sh tempest`. Every M04 patch (see build_m04.py), plus:
  0x08049560  bl 0x08049590 (main screen keys)                -> bl wf_key (marker keys, HA1G 0x14fe2)
The 3-VFO unlock, carried over from Tempest HA1G tools/vfo3/build_vfo3.py (HA1G sites in brackets):
  0x080a35c2  movs r0,#2 before strb [radio+0x10b] (VFO count)  -> movs r0,#3      [0x35ace, radio+0x9c]
              All 3-VFO code (Band C, the 3-panel template, VFO C's record) is gated on count == 3.
  0x08039a0c  panel fill 0x080399b0: cmp r4,#2; bne exit      -> b.w a cave that also fills panels
              0..2 for layout 3, with the stock per-panel routines 0x08049ae8 / 0x08047f60  [0x191fc]
  0x08039928  panel colours 0x080398d8: cmp r5,#3; bne exit (r5 is the VFO id, never 3)
              -> b.w a cave testing the real layout byte 0x20000290 == 3         [0x19290]
  0x08073e22  0x408 refresh in DLG_MainCb passes layouts 1 and 2 only -> 1..3     [0x1482e]
  0x08025932  display cycle: with 3 VFOs the first press from two panels swaps the partner VFO,
              cbnz -> b, so it goes single -> dual -> triple -> single            [0x16c78]
M06 adds:
  0x08039992  bl 0x080398d8 (panel backgrounds) -> bl bg_hook     [HA1G 0x192fe]
  0x080399a2, 0x08073e78  bl 0x080399b0 (panel fill) -> bl fill_hook   [HA1G 0x14860, 0x1930e]
              so the receiving panel is painted green (red on TX) again after each stock refresh
M10 adds (Radio Setting list, callback 0x080820b4, key handler 0x0804b834; HA1G 0x1585a / 0x159d0):
  0x080821ca  bl 0x080292cc (list font, just before the rows are added) -> bl rs_fill, which copies the 19 stock
              names / entries (0x200006bc / 0x20000708) to RS_NAMES / RS_ENT with a 20th, "Band Scope" -> bs_module
  0x080822b8, 0x080822bc, 0x0804ba68  literals 0x200006bc / 0x20000708 -> RS_NAMES / RS_ENT
  0x080821f6, 0x0804b8b8, 0x0804b8f6, 0x0804b924, 0x0804b948, 0x0804b996  item count 19 -> 20
  0x0804b9a4  last item 18 -> 19
M09 adds:
  0x08011934, 0x08011950  bl GUI_CreateDialogBox (2-/3-VFO main screen, 0x080118c0) -> bl tpl_hook
              Templates 0x080a9b88 / 0x080a9f08 get the compact cards (rows 16..81, 33 / 22 px, as M07), for the
              scope at rows 82..111. Copies with full-height cards (rows 16..93, 39 / 26 px, as M08) are appended
              after the add-on, and CFG.tpl2_full / tpl3_full (CFG +88 / +92) point at them; tpl_hook uses them
              while the scope is off.
M08 adds:
  0x0809bcd0  bl 0x08040d24 (TX info card, fn 0x0809bb98 "A Band Tx" / "B Band Tx", HA1G 0x39aa8) -> nop.w
  2- and 3-VFO templates: panels fill dialog rows 16..93 (39 / 26 px), as the HA1G cards fill the space
              down to Menu/Exit. The 3-VFO panels use the HA1G compact layout (build_vfo3.py 2c): one top
              row, the name under it on the left, the frequency on the right, the CH-n label hidden.
M11 adds (HA1G D020 themes, D003/D006 side-key PTT; HA1G sites in brackets):
  Radio Setting item count 19 -> 22 at the M10 sites (last item 18 -> 21): 20 Band Scope, 21 Theme, 22 Side Key PTT
  0x080272c0  bl 0x08026d78 (LCD_Color2Index in the bitmap palette loop of 0x0802728c) -> bl th_pal   [0x45c40]
  0x0806d2c4, 0x0806d2e4  (D045) Index2Color literals of the 24-bit icon draw methods 0x0806d2a8 / 0x0806d2c8
              (status bar, menus) 0x08027305 / 0x08027335 -> th_bi565 / th_bim565   [0x4e1b4, 0x4e1d4]
              (the colour API pointer 0x20003450 is redirected at run time by th_install(), tempest.c)
  0x08039050  side-key translator 0x0803900c, after the lock check: cbnz r0, 0x08039070; ldr r0, [r5, #4]
              -> b.w lock_glue: side_ptt first (also while locked, side_pass), then stock     [0x36794]
  0x0802e9de  key dispatcher 0x0802e9bc: cmp r0, #2; beq (Key Lock Mode 2 skips the translator)
              -> b.w kd_glue, which also skips on Weather Alert as stock but lets side-key PTT through   [0x368f6]
  0x0802c768  PTT handler 0x0802c694: cmp r5, #0xe; bne (Prog PTT: next VFO) -> b.w ptt_glue: the VFO to key is
              ptt_target(code, selected VFO); continues at 0x0802c79e (strb r6, [r4, #0xd5e])   [0x383ce]
M12 changes (HA1G D003 Key Function list: 0x1c518 fill, 0x1c5e0 key handler, item count 3 -> 4):
  Radio Setting item count 19 -> 21 (not 22)
  0x080876de  bl 0x080292cc (SideKey Setting list font, just before the rows) -> bl kf_fill, which copies the 8 stock
              names (English 0x20001008, Chinese 0x20001028) and entries (0x20001048) with a 9th, "Side Key PTT"
  0x08087824, 0x08087828, 0x0808782c, 0x080459a8  literals 0x20001028 / 0x20001048 / 0x20001008 / 0x20001048
              -> KF_NAMES_CN / KF_ENT / KF_NAMES / KF_ENT
  0x08087748 (list fill), 0x080457f8, 0x08045836, 0x08045864, 0x08045888, 0x080458d6 (key handler 0x08045778)
              item count 8 -> 9; 0x080458e4 last item 7 -> 8
Every site's original bytes are checked first, so a wrong input fails loudly.
"""
import argparse, hashlib, os, struct, sys
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_m01 import STOCK_SHA, BASE, CAVE, HERE, bl
from build_m04 import BK_SETFREQ
PICTURE = 0x080F6000   # stock CPS boot picture, 160 x 128 RGB565 up to the 1 MB flash end (0x08015a24, 0x080306dc)

REV = os.environ.get("TEMPEST_REV", "D041")   # D041 = the default, byte-identical to the old build_d041.py
assert len(REV) == 4 and REV[0] in "DP" and REV[1:].isdigit(), "TEMPEST_REV must look like D041 (or P001)"
# 'TD41' = 0x31344454, same as the add-on's TMAGIC; release builds 'TP01'
MAGIC = int.from_bytes(b"T" + REV[:1].encode() + REV[2:].encode(), "little")
# Release name (P builds only): Radio Information shows "Tempest v1.2.0" like the HA1s; test builds "V 1.00.07 Dnnn"
SEMVER = os.environ.get("TEMPEST_SEMVER", "") if REV[0] == "P" else ""
assert bool(SEMVER) == (REV[0] == "P") and (not SEMVER or SEMVER.startswith("v")), "P builds need TEMPEST_SEMVER=vX.Y.Z"
VERTEXT = b"Tempest " + SEMVER.encode() if SEMVER else b"V%2d.%02d.%02d " + REV.encode()
assert len(VERTEXT) < 20 and (not SEMVER or b"%" not in VERTEXT)   # no % in it: sprintf ignores the stock numbers
RS_NAMES, RS_ENT = 0x2002D000, 0x2002D060
RS_N = 21                          # Radio Setting items: 19 stock + Band Scope, Theme
KF_NAMES, KF_NAMES_CN, KF_ENT = 0x2002D200, 0x2002D240, 0x2002D480   # SideKey Setting copies (D024: 11 items, entries moved)
FN_NAMES, FN_NAMES_CN, FN_ENT = 0x2002D300, 0x2002D350, 0x2002D3A0  # D014: side-key function list copies (18 rows)
ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
def asm(src, addr): return bytes(ks.asm(src, addr)[0])


L2, L3 = 0x080A9B88, 0x080A9F08
def _bl_sites(img, target, skip):
    """every `bl target` in the stock image (Thumb-2 BL encoding), minus skip"""
    out = []
    for o in range(0, len(img) - 4, 2):
        h, l = struct.unpack_from("<HH", img, o)
        if (h & 0xF800) == 0xF000 and (l & 0xD000) == 0xD000 and BASE + o not in skip:
            a = BASE + o
            if bl(a, target) == img[o:o + 4]:
                out.append(a)
    return tuple(out)
LCD_FILL_SITES = (0x0801D42E, 0x0801D546, 0x0801E0A0, 0x0801F13C, 0x0801F21C, 0x08021482, 0x0802177C, 0x08026F58,
                  0x080273CE, 0x08027C74, 0x08068A86, 0x0806A442, 0x0806D270, 0x0806D470, 0x0806D63C, 0x0806DDF4,
                  0x0806DE3C, 0x0806E4A4)
HIDE = (160, 0, 1, 1)                # off screen (HA1G D008: size 0 means "size of the parent" in emWin)
# v1.2.0 (2026-12-14): every indicator of the 1- and 2-VFO views at the HA1's place (x, row, widget
# size as the HA1G / HA1UV templates; the HA2 keeps its own fonts). CTC/DCS (0x818) on the top row next to TA/FR as
# the HA1 (stock HA2: on the frequency row, "462.7000CTC"); TA/FR, V and the offset sign at the HA1's x (stock HA2
# 40-50 px further right). The zone keeps the HA2's
# own text (zone name, "All", "Quick") in the HA2 card font (FONTC, tempest.c card_fonts) at x0 w34 (names up to
# ~6 characters whole, "Zone-1" 33 px), the channel at x35 w31 (HA1 x26; "C100" ends 1 px before the offset sign),
# S (scan skip, 0x845, HA2 only) in the card font at x86, between V and TA/FR as on the 3-VFO cards.
def l2row(P, top, name, nh, bot):    # one 2-VFO card at P, rows as the HA1 (TPL2 / T2BIG)
    return {0x842: (0, P + top, 34, 10), 0x81e: (35, P + top, 31, 10), 0x845: (86, P + top, 6, 10),
            0x83c: (66, P + top, 30, 10), 0x839: (78, P + top, 30, 10), 0x815: (94, P + top, 30, 10),
            0x818: (118, P + top, 30, 10), 0x81b: (148, P + top, 10, 10),
            0x823: (0, P + name, 160, nh),                                 # name / big frequency, as the HA1
            0x822: (2, P + bot, 48, 10), 0x824: (56, P + bot, 80, 10),
            0x80f: (148, P + bot, 10, 10), 0x83f: (128, P + bot, 16, 10)}
L2B = {0x842: 0x843, 0x81e: 0x81f, 0x845: 0x846, 0x83c: 0x83d, 0x839: 0x83a, 0x815: 0x816, 0x818: 0x819,
       0x81b: 0x81c, 0x823: 0x828, 0x822: 0x827, 0x824: 0x82b, 0x80f: 0x810, 0x83f: 0x840}
def l2card(p, d):
    return {(k if p == 0 else L2B[k]): v for k, v in d.items()}
def l2c(p):                          # 2 VFOs, scope on: 33-px panels from row 16 (M07); rows as the HA1's compact cards
    P = 16 + 33 * p
    return {(0x85e, 0x85f)[p]: (0, P, 160, 33), **l2card(p, l2row(P, 1, 9, 18, 23))}   # bottom row +23: HA2 cards are 33 px (HA1 34/35), so it stays inside
# 1 VFO: the HA1G / HA1UV single-VFO template rects (status row y16, name y38, frequency row y66)
L1 = 0x080A9990
L1R = {0x842: (0, 16, 34, 16), 0x81e: (35, 16, 31, 16), 0x845: (86, 16, 6, 16), 0x83c: (66, 16, 10, 16),
       0x839: (78, 16, 16, 16), 0x815: (92, 16, 20, 16), 0x818: (112, 16, 30, 16), 0x81b: (146, 16, 20, 16),
       0x823: (5, 38, 155, 20), 0x822: (2, 66, 48, 16), 0x824: (56, 66, 80, 16), 0x80f: (146, 66, 20, 16),
       0x83f: (128, 66, 16, 16)}
def relayout1(d, put):
    seen = set()
    for i in range(1, 18):
        a = L1 + 28 * i
        wid = struct.unpack_from("<H", d, a - BASE + 8)[0]
        if wid in L1R:
            put(a + 10, bytes(d[a - BASE + 10:a - BASE + 18]), struct.pack("<hhhh", *L1R[wid])); seen.add(wid)
    assert seen == set(L1R), sorted(hex(x) for x in set(L1R) - seen)
# D050: the 3-VFO cards as the HA1G / HA1UV ones (measured on their screenshots): x of every text as on
# the HA1 (zone 2, channel 26, sign 66, V 78, TA/FR 94, tone 118, power 148; name from 2, the channel frequency
# right-aligned to x137, W/N 148 below the power letter). tempest.c card_fonts() draws the small texts in FONTC
# (the HA1 small-font size) top-aligned, so y here is the ink's top row; the name font has its capitals in rows
# 3..12. S (scan skip, HA2 only) goes between V and TA/FR; Tx on the frequency row (D052: x96).
# D051 (radio D050): full-height cards (scope off): the name, frequency and Tx are bottom-aligned (card_fonts() with
# the scope off) in widgets with the same top: the Soft Key Bar Hide copy scales every y by 96/78 (tpl_hook) but keeps
# the heights, so equal tops keep the name and the frequency on one bottom line, on the HA1G's rows. Compact cards
# (scope on) keep D050's top-aligned rows (radio-checked). Name widget 90 wide (x2..91) as the HA1's: a frequency-
# mode big frequency is centred from x20. The tone label 1 px lower, as on the HA1 (its stock draws it bottom-aligned).
# D052: the stock fill draws "Tx" (0x83f) only when the VFO record's byte +2 is 1 (the card shows the TX side), and it
# clears that byte in channel mode first (0x08048054), so Tx only shows in frequency mode, where the frequency widget
# holds "AM" or a blank (0x080488a6), right-aligned to x137. Tx at x96 on that row: clear of "AM" and of the big
# frequency (name widget, to x91); the HA1's x128 would touch "AM".
def l3x(P, top, name, nh, fq, fh, wn):
    return {0x842: (2, P + top, 23, 8), 0x81e: (26, P + top, 38, 8), 0x83c: (66, P + top, 6, 8),
            0x839: (78, P + top, 6, 8), 0x845: (86, P + top, 6, 8), 0x815: (94, P + top, 12, 8),
            0x818: (118, P + top + 1, 29, 8), 0x81b: (148, P + top, 10, 8),   # cards-rx-tx: x118..146 for the TX tone ("D023N" ink 29 px)
            0x822: HIDE,                                                   # CH-n / VFO-n label
            0x823: (2, P + name, 90, nh),                                  # name / big frequency
            0x824: (84, P + fq, 55, fh),                                   # channel frequency, right edge x138
            0x83f: (96, P + fq, 12, fh), 0x80f: (148, P + wn, 10, 8)}     # Tx: see D052 above
def l3panel(p, d):
    IDX = {0x842: 0x842, 0x81e: 0x81e, 0x83c: 0x83c, 0x839: 0x839, 0x845: 0x845, 0x815: 0x815, 0x818: 0x818,
           0x81b: 0x81b, 0x822: (0x822, 0x827, 0x82c), 0x823: (0x823, 0x828, 0x82d), 0x824: (0x824, 0x82b, 0x82e),
           0x83f: 0x83f, 0x80f: 0x80f}
    return {(v[p] if isinstance(v, tuple) else v + p): d[k] for k, v in IDX.items()}
def l3c(p):                          # 3 VFOs, scope on: 22-px cards from row 16
    P = 16 + 22 * p                  # top row ink P+2..8, name capitals P+10..19, frequency P+13..19, W/N P+14..20
    return {(0x85e, 0x85f, 0x860)[p]: (0, P, 160, 22), **l3panel(p, l3x(P, 2, 7, 15, 13, 8, 14))}   # top-aligned
def l2(p):                           # 2 VFOs, scope off: 39-px panels from row 16 to the soft keys
    P = 16 + 39 * p                  # r12: rows as the HA1's scope-off cards (T2BIG: top +1, name +10, bottom +28)
    return {(0x85e, 0x85f)[p]: (0, P, 160, 39), **l2card(p, l2row(P, 1, 10, 18, 28))}
def l3(p):                           # 3 VFOs, scope off: 26-px cards from row 16 to the soft keys
    P = 16 + 26 * p                  # name capitals P+11..20, frequency P+14..20, W/N P+18..24; with Soft Key Bar Hide
    # (32-px cards, y x 96/78): top row +2, sign +4, tone +3, name +12..21, frequency +15..21, W/N +22..28: the HA1G's
    return {(0x85e, 0x85f, 0x860)[p]: (0, P, 160, 26), **l3panel(p, l3x(P, 2, 7, 17, 7, 15, 18))}   # bottom-aligned
def relayout6(d, put, f2=l2c, f3=l3c, base=None):
    """rewrite the panel widget rects of the 2- and 3-VFO templates in d (at L2 / L3, or at base[0] / base[1])"""
    for k, (tpl, n, f, panels) in enumerate(((L2, 32, f2, 2), (L3, 46, f3, 3))):
        if base: tpl = base[k]
        want = {}
        for p in range(panels): want.update(f(p))
        seen = set()
        for i in range(1, n):
            a = tpl + 28 * i
            wid = struct.unpack_from("<H", d, a - BASE + 8)[0]
            if wid in want:
                put(a + 10, bytes(d[a - BASE + 10:a - BASE + 18]), struct.pack("<hhhh", *want[wid])); seen.add(wid)
        assert seen == set(want), sorted(hex(x) for x in set(want) - seen)


def dis_ok(d, a, src): return bytes(d[a - BASE:a - BASE + len(asm(src, a))]) == asm(src, a)

def build(stock, cave, sym):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA:
        raise ValueError("not the stock HA2 V1.00.07.007 file (HA2_appV1.00.07.007_1111.bin)")
    assert BASE + len(stock) == CAVE
    if struct.unpack_from("<I", cave, 0)[0] != MAGIC or sym["CFG"] != CAVE:
        raise ValueError("cave.bin is not a %s add-on linked at %#x (compile it with the same TEMPEST_REV)" % (REV, CAVE))
    d = bytearray(stock)
    DLGBOX_SITES = _bl_sites(stock, 0x0801E0D4, (0x08011918, 0x08011934, 0x08011950))
    assert len(DLGBOX_SITES) == 183, len(DLGBOX_SITES)
    HDR_SITES = _bl_sites(stock, 0x08023584, ())
    assert len(HDR_SITES) == 439, len(HDR_SITES)

    def put(addr, old, new):
        o = addr - BASE
        if bytes(d[o:o + len(old)]) != old:
            raise ValueError("unexpected bytes at %#x: %s" % (addr, d[o:o + len(old)].hex()))
        assert len(old) == len(new), (hex(addr), len(old), len(new))
        d[o:o + len(new)] = new

    # M04
    put(0x080368DA, bl(0x080368DA, 0x080370C0), bl(0x080368DA, sym["poll_hook"]))
    put(0x080119D8, struct.pack("<I", 0x08073C89), struct.pack("<I", sym["dlg_hook"] | 1))
    for site in (0x0800A442, 0x08032ADA):
        put(site, bl(site, BK_SETFREQ), bl(site, sym["hf_hook"]))
    put(0x08060C2A, bl(0x08060C2A, 0x0806FC64), bl(0x08060C2A, sym["key_hook"]))
    put(0x08078158, bl(0x08078158, 0x08040D24), b"\xaf\xf3\x00\x80")          # nop.w
    put(0x0809BCD0, bl(0x0809BCD0, 0x08040D24), b"\xaf\xf3\x00\x80")          # M08: TX card, nop.w
    put(0x08011918, bl(0x08011918, 0x0801E0D4), bl(0x08011918, sym["tpl_hook"]))
    # D019: every LCD_FillRect call goes through lcd_fill (a themed white fill is a background)
    for site in LCD_FILL_SITES:
        put(site, bl(site, 0x080270AC), bl(site, sym["lcd_fill"]))   # D018: 1-VFO screen, Soft Key Bar Hide
    for site in (0x08011934, 0x08011950):                                       # M09: card size follows the scope
        put(site, bl(site, 0x0801E0D4), bl(site, sym["tpl_hook"]))
    # D021: every other GUI_CreateDialogBox call goes through dlgbox_hook (themed: no side frame lines)
    for site in DLGBOX_SITES:
        put(site, bl(site, 0x0801E0D4), bl(site, sym["dlgbox_hook"]))
    # D022: every HEADER_AddItem call goes through hdr_add (first item 1 px wider on a header moved to x -1)
    for site in HDR_SITES:
        put(site, bl(site, 0x08023584), bl(site, sym["hdr_add"]))
    # D022: channel list VFO row names: "VFOC" -> "VFO-C"
    put(0x080995B4, bl(0x080995B4, 0x080293E4), bl(0x080995B4, sym["lv_name"]))
    # D023: status bar battery % text -> bat_text (battery outline)
    # D047: the voltage site ("%d.%dv") goes to bat_vtext, which draws the voltage itself inside the box
    for site, fn in ((0x0807BD1A, "bat_text"), (0x0807BD62, "bat_vtext")):
        put(site, bl(site, 0x0803EADE), bl(site, sym[fn]))
    # M10: Radio Setting -> 20 Band Scope; M11: 21 Theme, 22 Side Key PTT
    put(0x080821CA, bl(0x080821CA, 0x080292CC), bl(0x080821CA, sym["rs_fill"]))
    put(0x080822B8, struct.pack("<I", 0x200006BC), struct.pack("<I", RS_NAMES))
    for a in (0x080822BC, 0x0804BA68):
        put(a, struct.pack("<I", 0x20000708), struct.pack("<I", RS_ENT))
    put(0x080821F6, asm("cmp r5, #0x13", 0x080821F6), asm("cmp r5, #%#x" % RS_N, 0x080821F6))
    for a, ins in ((0x0804B8B8, "movs r0, #%#x"), (0x0804B8F6, "cmp r0, #%#x"), (0x0804B924, "cmp r0, #%#x"),
                   (0x0804B948, "movs r0, #%#x"), (0x0804B996, "cmp.w sb, #%#x")):
        put(a, asm(ins % 0x13, a), asm(ins % RS_N, a))
    put(0x0804B9A4, asm("movs r0, #0x12", 0x0804B9A4), asm("movs r0, #%#x" % (RS_N - 1), 0x0804B9A4))
    # M12: SideKey Setting -> 9 Side Key PTT
    put(0x080876DE, bl(0x080876DE, 0x080292CC), bl(0x080876DE, sym["kf_fill"]))
    for a, old, new in ((0x08087824, 0x20001028, KF_NAMES_CN), (0x08087828, 0x20001048, KF_ENT),
                        (0x0808782C, 0x20001008, KF_NAMES), (0x080459A8, 0x20001048, KF_ENT)):
        put(a, struct.pack("<I", old), struct.pack("<I", new))
    for a, ins in ((0x08087748, "cmp r5, #%d"), (0x080457F8, "movs r0, #%d"), (0x08045836, "cmp r0, #%d"),
                   (0x08045864, "cmp r0, #%d"), (0x08045888, "movs r0, #%d"), (0x080458D6, "cmp.w r8, #%d")):
        put(a, asm(ins % 8, a), asm(ins % 11, a))                              # D024: 11 items (PTT Delay)
    put(0x080458E4, asm("movs r0, #7", 0x080458E4), asm("movs r0, #10", 0x080458E4))
    # D024: PTT Delay: every Mmi queue receive goes through pd_recv
    put(0x0803F14E, bl(0x0803F14E, 0x080A85B0), bl(0x0803F14E, sym["pd_recv"]))
    # ha2-bt-ptt: the Bluetooth PTT poster 0x08066f82 (ring 0x12 / earpiece, app 0x1d) posts through bt_post (tags 0x12)
    for a in (0x08066FB4, 0x08066FBA, 0x08066FE4):
        put(a, bl(a, 0x0803CF88), bl(a, sym["bt_post"]))
    # D024: Band Setting with Band C (6 rows)
    def span(a, b, src):                                # replace a..b with src, padded with nops
        old = bytes(d[a - BASE:b - BASE]); new = asm(src, a); assert len(new) <= len(old) and len(new) % 2 == 0
        put(a, old, new + b"\x00\xbf" * ((len(old) - len(new)) // 2))
    assert bytes(d[0x08011546 - BASE:0x08011548 - BASE]) == asm("mov r6, r0", 0x08011546)
    span(0x08011548, 0x08011586, "mov r0, r6; bl %#x; b 0x08011586" % sym["band_init"])
    assert dis_ok(d, 0x08086D68, "movs r2, #0")
    span(0x08086D68, 0x08086D90, "mov r0, r6; bl %#x; b 0x08086d90" % sym["band_fill"])
    put(0x08086D58, asm("movs r1, #0x16", 0x08086D58), asm("movs r1, #0xf", 0x08086D58))   # RADIO spacing 22 -> 15
    put(0x08046F88, bytes(d[0x08046F88 - BASE:0x08046F92 - BASE]),
        asm("mov r0, r4; mov r1, r5; bl %#x; b 0x0804706a" % sym["band_apply"], 0x08046F88))
    put(0x080AB8A0 + 10, struct.pack("<hhhh", 0x0A, 0x18, 0x8C, 0x5E), struct.pack("<hhhh", 0x0A, 0x12, 0x8C, 0x5A))
    put(0x080AB8A0 + 20, struct.pack("<I", 0x1404), struct.pack("<I", 0x0F06))      # RADIO Para: 6 items, 15 px
    # M11: bitmap palettes follow the theme
    put(0x080272C0, bl(0x080272C0, 0x08026D78), bl(0x080272C0, sym["th_pal"]))
    # D045: 24-bit icons (alpha + RGB565, status bar and menus): the Index2Color literal of each draw method
    put(0x0806D2C4, struct.pack("<I", 0x08027305), struct.pack("<I", sym["th_bi565"] | 1))
    put(0x0806D2E4, struct.pack("<I", 0x08027335), struct.pack("<I", sym["th_bim565"] | 1))
    relayout6(d, put)
    relayout1(d, put)                                                           # r12: 1-VFO rects as the HA1
    # r12: the CH label of the name display mode as the HA1 ("CH-29"; stock HA2 "CH29"); the no-channel "CH " too
    put(0x0804838C, b"CH \0CH%d\0\0\0\0", b"CH-\0CH-%d\0\0\0")
    put(0x080826DC, b"V%2d.%02d.%02d.%03d\0", (VERTEXT + b"\0").ljust(20, b"\0"))
    # M05: marker keys
    put(0x08049560, bl(0x08049560, 0x08049590), bl(0x08049560, sym["wf_key"]))
    put(0x080492DC, bl(0x080492DC, 0x08015A24), bl(0x080492DC, sym["logo_draw"]))   # D030: Tempest boot logo
    # M06: RX/TX panel colours
    put(0x08039992, bl(0x08039992, 0x080398D8), bl(0x08039992, sym["bg_hook"]))
    for site in (0x080399A2, 0x08073E78):
        put(site, bl(site, 0x080399B0), bl(site, sym["fill_hook"]))
    # M05: third VFO
    put(0x080A35C2, asm("movs r0, #2", 0x080A35C2), asm("movs r0, #3", 0x080A35C2))
    put(0x08073E22, asm("cmp r0, #1; beq 0x08073e2c; cmp r0, #2; bne 0x08073e5a", 0x08073E22),
        asm("subs r0, #1; cmp r0, #2; bhi 0x08073e5a; nop", 0x08073E22))
    put(0x08025932, asm("cbnz r0, 0x08025950", 0x08025932), asm("b 0x08025950", 0x08025932))
    # D032: single -> 2 VFOs (module 5 case 2, var 0). Stock picks the partner by VFO count (radio+0x10b): from B it
    # shows A+B only with 2 VFOs, else B+C; from C it shows A+C. With our count of 3 that gave B+C / A+C while the
    # 2-VFO cards are A and B (D031 HW: highlight on card 1, card A never receives). As the HA1UV (D029): always A+B;
    # from C the selection goes to A.
    put(0x080470F8, asm("bne 0x0804711c", 0x080470F8), asm("nop", 0x080470F8))
    old = bytes(d[0x08047188 - BASE:0x080471A8 - BASE])
    assert old.hex() == "54f82a0f90f84900000940f00100216891f8491060f3061154f82a0980f84910"   # stock: mask |= A (from C), b 0x080471e6
    new = asm("""ldr.w r0, [r4, #0x2a]; ldrb.w r1, [r0, #0x49]; bic r1, r1, #0x7c; orr r1, r1, #0x30;
        strb.w r1, [r0, #0x49]; b 0x080471e6""", 0x08047188)
    put(0x08047188, old, new + b"\x00\xbf" * ((len(old) - len(new)) // 2))
    d += cave
    d += b"\0" * (-len(d) % 4)
    fill = BASE + len(d)
    d += asm("""
        cmp r4, #2
        bne n2
        b.w 0x08039a10
    n2: cmp r4, #3
        beq is3
        b.w 0x08039a50
    is3: movs r5, #0
    lp: str r5, [sp]
        mov r3, r5
        mov r2, r4
        mov r1, r6
        mov r0, r7
        bl 0x08049ae8
        str r5, [sp]
        mov r3, r5
        mov r2, r4
        mov r1, r6
        mov r0, r7
        bl 0x08047f60
        adds r5, #1
        cmp r5, #3
        blo lp
        b.w 0x08039a50
    """, fill)
    d += b"\0" * (-len(d) % 4)
    bg = BASE + len(d)
    d += asm("""
        ldr r0, =0x20000290
        ldrb r0, [r0]
        cmp r0, #3
        beq c3
        b.w 0x08039950
    c3: b.w 0x0803992c
    """, bg)
    d += b"\0" * (-len(d) % 4)
    # M09: full-height copies of the two templates (stock widgets, M08 panel rects), for tpl_hook
    full = []
    for tpl, n in ((L2, 32), (L3, 46)):
        full.append(BASE + len(d)); d += stock[tpl - BASE:tpl - BASE + 28 * n]
    def putb(addr, old, new):
        o = addr - BASE; assert bytes(d[o:o + len(old)]) == old and len(old) == len(new); d[o:o + len(new)] = new
    relayout6(d, putb, l2, l3, base=full)
    o = CAVE - BASE + 88
    assert d[o:o + 8] == bytes(8), "CFG.tpl2_full / tpl3_full not at CFG+88"
    d[o:o + 8] = struct.pack("<II", *full)
    # M11: side-key PTT glue (HA1G glue.S side_glue / lock_glue / kd_glue / ptt_glue)
    lock = BASE + len(d)
    d += asm("""
        cbz r0, locked
    go: mov r0, r4
        mov r1, r5
        bl %(side_ptt)#x
        cbz r0, stock
        sub.w r8, r0, #1
        ldr ip, =0x08039291
        bx ip
    stock: ldr ip, =0x08039071
        bx ip
    locked: ldr r1, [r5, #4]
        mov r0, r4
        bl %(side_pass)#x
        cmp r0, #0
        bne go
        ldr r0, [r5, #4]
        ldr ip, =0x08039055
        bx ip
    """ % sym, lock)
    d += b"\0" * (-len(d) % 4)
    kd = BASE + len(d)
    d += asm("""
        cmp r0, #2
        beq skip
        ldrb r0, [r6, #0xc]
        cmp r0, #8
        beq skip
    call: ldr ip, =0x0802e9e9
        bx ip
    skip: mov r0, r5
        mov r1, r6
        bl %(side_pass)#x
        cmp r0, #0
        bne call
        ldr ip, =0x0802e9f7
        bx ip
    """ % sym, kd)
    d += b"\0" * (-len(d) % 4)
    ptt = BASE + len(d)
    d += asm("""
        mov r0, r5
        mov r1, r6
        bl %(ptt_target)#x
        mov r6, r0
        ldr ip, =0x0802c79f
        bx ip
    """ % sym, ptt)
    d += b"\0" * (-len(d) % 4)
    dark = BASE + len(d)                                                        # D014: side-key PTT with the screen dark
    d += asm("""
        ldrb r0, [r4, #8]
        lsrs r0, r0, #7
        bne lit
        add r0, sp, #8
        mov r1, r4
        bl %(side_dark)#x
        cbnz r0, go
        ldr ip, =0x0803f2f9
        bx ip
    lit:
        ldr ip, =0x0803f32d
        bx ip
    go:
        ldr ip, =0x0803f449
        bx ip
    """ % sym, dark)
    d += b"\0" * (-len(d) % 4)
    # D041: number-key dispatcher 0x0802e9bc, digit case: "strh r0, [r4, #0xc]; movs r0, #1" at 0x0802f02a (store the
    # key message, mark it to be sent) -> bl long0 glue: store it, then r0 = 1 - long0_eat(code) (0 = send nothing)
    long0 = BASE + len(d)
    d += asm("""
        strh r0, [r4, #0xc]
        push {r1, r2, r3, lr}
        bl %(long0_eat)#x
        pop {r1, r2, r3, lr}
        eor r0, r0, #1
        bx lr
    """ % sym, long0)
    d += b"\0" * (-len(d) % 4)
    put(0x0802F02A, bytes.fromhex("a0810120"), asm("bl %#x" % long0, 0x0802F02A))
    # D014: main screen frequencies with 4 decimals (HA1G D018/D019). The main screen refresh (0x080398cc,
    # 0x08039982 / 0x080399e4, 0x08039a06..) fills the VFO panels with three formatters, each "%03d.%05d" of
    # (MHz, sub-MHz Hz / 10): the divisor goes /10 -> /100 and the format "%05d" -> "%04d"
    # D016: three more copies in 0x08047f60 share the 0x0804839c string (subw r1, pc) and still divided by 10, so
    # panels B and C showed 5 digits with "%04d" (the HA1G D018 bug)
    for a in (0x08048302, 0x08049084, 0x08049498, 0x08048468, 0x0804858C, 0x080488EA):
        put(a, asm("movs r0, #0xa", a), asm("movs r0, #0x64", a))
    for a in (0x0804839C, 0x08049138, 0x080494EC):
        put(a, b"%03d.%05d\0", b"%03d.%04d\0")
    # D014: Scope/Waterfall side-key function (id 0x28, row 16 of the function list)
    fo = BASE + len(d)
    d += asm("""
        bl %(fn_open)#x
        ldr r0, =0x200010b4
        ldrh r0, [r0]
        ldr ip, =0x08010201
        bx ip
    """ % sym, fo)
    d += b"\0" * (-len(d) % 4)
    fs = BASE + len(d)
    d += asm("""
        ldr r0, =0x200010b4
        ldrh r0, [r0]
        bl %(fn_sel)#x
        cmp r0, #0x11
        bhs save
        ldr ip, =0x08045acb
        bx ip
    save:
        ldr ip, =0x08045b8f
        bx ip
    """ % sym, fs)
    d += b"\0" * (-len(d) % 4)
    fk = BASE + len(d)
    d += asm("""
        cmp r0, #0x28
        bne stock
        mov r0, r1
        b.w %(fn_key)#x
    stock:
        push.w {r4, r5, r6, r7, r8, lr}
        ldr ip, =0x080392a1
        bx ip
    """ % sym, fk)
    d += b"\0" * (-len(d) % 4)
    put(0x080101FC, asm("ldr r0, [pc, #0x38]; ldrh r0, [r0]", 0x080101FC), asm("b.w %#x" % fo, 0x080101FC))
    put(0x08045AC2, asm("ldr r0, [pc, #0x198]; ldrh r0, [r0]; cmp r0, #0x11; bhs #0x8045b8e", 0x08045AC2),
        asm("b.w %#x; nop; nop" % fs, 0x08045AC2))
    put(0x0803929C, asm("push.w {r4, r5, r6, r7, r8, lr}", 0x0803929C), asm("b.w %#x" % fk, 0x0803929C))
    for a, old, new in ((0x08087A84, 0x20001100, FN_NAMES_CN), (0x08087A88, 0x20001144, FN_ENT),
                        (0x08087A8C, 0x200010BC, FN_NAMES)):
        put(a, struct.pack("<I", old), struct.pack("<I", new))
    # D017: channel list with three VFO rows (HA1G D040). The list open 0x0804aa18 sets the VFO row count
    # (0x2000080a) to 2; the filler, names and current row all use that count. The channel edit module 0x0802ac74
    # (Menu on a row) has the VFO/channel split hard-coded: row < 2 = VFO record row, else channel row - 2.
    put(0x0804AA44, asm("movs r0, #2", 0x0804AA44), asm("movs r0, #3", 0x0804AA44))
    put(0x0802ACAA, asm("cmp r4, #2", 0x0802ACAA), asm("cmp r4, #3", 0x0802ACAA))
    put(0x0802ACC0, asm("subs r0, r4, #2", 0x0802ACC0), asm("subs r0, r4, #3", 0x0802ACC0))
    put(0x0803F2F2, asm("ldrb r0, [r4, #8]; lsrs r0, r0, #7; cbnz r0, 0x0803f32c", 0x0803F2F2),
        asm("b.w %#x; nop" % dark, 0x0803F2F2))
    put(0x08039050, asm("cbnz r0, 0x08039070; ldr r0, [r5, #4]", 0x08039050), asm("b.w %#x" % lock, 0x08039050))
    put(0x0802E9DE, asm("cmp r0, #2; beq 0x0802e9f6", 0x0802E9DE), asm("b.w %#x" % kd, 0x0802E9DE))
    put(0x0802C768, asm("cmp r5, #0xe; bne 0x0802c792", 0x0802C768), asm("b.w %#x" % ptt, 0x0802C768))
    put(0x08039A0C, asm("cmp r4, #2; bne 0x08039a50", 0x08039A0C), asm("b.w %#x" % fill, 0x08039A0C))
    put(0x08039928, asm("cmp r5, #3; bne 0x08039950", 0x08039928), asm("b.w %#x" % bg, 0x08039928))
    # D026: Zone list filler 0x0809a86c reads 14 bytes of the zone name (0x080361b0) into a zeroed 16-byte buffer,
    # then writes a NUL at index 8, so "Quick Zone" showed as "Quick Zo". The NUL goes to index 14 (the end of the
    # name read), so the whole name shows.
    put(0x0809A8C0, asm("strb.w r0, [sp, #8]", 0x0809A8C0), asm("strb.w r0, [sp, #0xe]", 0x0809A8C0))
    # D078: shorter receive squelch tail. With Tail Elimination on (settings +0x5b
    # bit 0) RxPoll 0x080370c0 calls the tail-code wait 0x0800aca0 with N = 25 / 40 / 35 / 40 (mov.w fp, #N at the
    # four sites below); each of the N passes reads REG_0C, then vTaskDelay(2) + 0x080a7e20. The RX task sits in that
    # wait while the noise after the carrier plays, so the software squelch (4 failing polls) closes late. N = 1 and
    # no wait: one REG_0C read per call (an incoming tail code is still seen); the TX tail code (BK_TailSend 0x0800ab9c)
    # is unchanged.
    for a, n in ((0x08037202, 0x19), (0x08037212, 0x28), (0x0803722C, 0x23), (0x08037240, 0x28)):
        put(a, bytes((0x4F, 0xF0, n, 0x0B)), bytes((0x4F, 0xF0, 1, 0x0B)))
    put(0x0800AD18, bytes.fromhex("02209cf0c9fc9df07ff8"), asm("nop; " * 5, 0x0800AD18))
    if BASE + len(d) > 0x08100000:
        raise ValueError("image passes the end of the 1 MB flash")
    return bytes(d), fill, bg, full, (lock, kd, ptt, dark)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stock"); ap.add_argument("out")
    ap.add_argument("--cave", default=os.path.join(HERE, "..", "addon", "tempest_cave.bin"))
    a = ap.parse_args()
    sym = {k: int(v, 16) for k, v in (l.split() for l in open(os.path.splitext(a.cave)[0] + ".sym"))}
    out, fill, bg, full, glue = build(open(a.stock, "rb").read(), open(a.cave, "rb").read(), sym)
    if BASE + len(out) > PICTURE:   # the CPS boot picture (0x080306dc writes 0x080f6000 + offset) must not hit our code
        sys.exit("image ends at %#x, inside the boot picture area %#x..0x08100000" % (BASE + len(out), PICTURE))
    open(a.out, "wb").write(out)
    print("wrote %s, %d bytes (add-on %d bytes, panel fill cave %#x, colour cave %#x, full templates %#x %#x, "
          "PTT glue %#x %#x %#x, dark glue %#x), sha256 %s"
          % (a.out, len(out), len(out) - (CAVE - BASE), fill, bg, full[0], full[1], *glue, hashlib.sha256(out).hexdigest()))


if __name__ == "__main__":
    main()
