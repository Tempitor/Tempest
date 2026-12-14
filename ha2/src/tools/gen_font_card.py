#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""gen_font_card.py - the small card font of the HA2 2/3-VFO cards (D050, glyphs redrawn in D052), written to
addon/font_card.h.
  usage: gen_font_card.py            (writes addon/font_card.h next to this tools/ folder; the header is committed)
The HA1G / HA1UV cards draw zone, channel, offset sign, tone label, power, W/N and the channel frequency in a
small proportional font: 7-row capitals and digits on an 8-row cell, 6 px per digit, narrow '.', 'i', 'l' and so on.
The HA2 stock has no font that size (its smallest is 8 px per character), so the add-on carries this one.
Only the sizes follow the HA1 font: the advance width per character (so a text is as long as on the HA1:
"462.7000" is 45 px) and the 8-row cell (rows 0..6 capitals and digits, row 7 descenders). The glyphs are an
original design, drawn here (D052): a squared style (square corners, flat tops and bottoms, a slashed zero, an
open-bowl 5, B with a narrower upper bowl), not taken from any firmware font. D053: S and 5 told apart (the D052
squared S read as 5 on the radio: "S7.1" as "57.1", "DCS" as "DC5"): S has a cut top-left corner and a middle bar
clear of both sides; 5 has its bar one row higher (row 2), joined to the upright, and a longer bowl.
D094 (2026-12-14; the HA1's 3-VFO small font looks smoother: rounder C in CTC, better 4s): digits and capitals redrawn as a condensed rounded face, 4 px wide in the 6-px cell (M N V W X Y T
5 px): rounded corners (C, O, 0, S, G, 6, 8, 9 open their corner pixels), a closed 4 with a diagonal, a flag 1, so
the digits are lighter and the C round as on the HA1, but the shapes are not the classic 5x7 ones the firmware fonts
use (a 5-wide classic rounded set coincided in 54 glyphs; this one in 7, all simple: + - I T _ i x). Lowercase as
D052. verify_ha2.py counts the glyphs that coincide with the stock fonts and fails above a few simple shapes. Full
printable ASCII: names are user text."""
import os

# advance (x distance) per character 0x20..0x7e: the HA1 small font's widths (sizes only)
ADV = "32466663446636366666666666335656666666666466666666666666666464666665665662454655554545666564346"
assert len(ADV) == 95

# glyphs: 8 rows each (missing rows are blank), '#' = ink; width at most advance - 1 (one column of space)
G = {
    ' ': "",
    '!': "# # # # . . #",
    '"': "#.# #.#",
    '#': ".#.#. ##### .#.#. .#.#. .#.#. ##### .#.#.",
    '$': "..#.. ##### #.#.. ##### ..#.# ##### ..#..",
    '%': "#...# ....# ...#. ..#.. .#... #.... #...#",
    '&': "###.. #.#.. ###.. #.#.# #..#. #..#. ####.",
    "'": "#. #.",
    '(': "..# .#. .#. .#. .#. .#. ..#",
    ')': "#.. .#. .#. .#. .#. .#. #..",
    '*': "..... #.#.# .###. ##### .###. #.#.# .....",
    '+': "..... ..... ..#.. ..#.. ##### ..#.. ..#..",
    ',': ".. .. .. .. .. .# .# #.",
    '-': "..... ..... ..... ..... ##### ..... .....",
    '.': ".. .. .. .. .. .. ##",
    '/': "....# ...#. ...#. ..#.. .#... .#... #....",
    '0': ".##. #..# #..# #..# #..# #..# .##.",
    '1': "..#. .##. #.#. ..#. ..#. ..#. .###",
    '2': ".##. #..# ...# ..#. .#.. #... ####",
    '3': "###. ...# ...# .##. ...# ...# ###.",
    '4': "..#. .##. #.#. #.#. #### ..#. ..#.",
    '5': "#### #... ###. ...# ...# #..# .##.",
    '6': ".##. #... #... ###. #..# #..# .##.",
    '7': "#### ...# ...# ..#. ..#. .#.. .#..",
    '8': ".##. #..# #..# .##. #..# #..# .##.",
    '9': ".##. #..# #..# .### ...# ...# .##.",
    ':': ".. .. ## .. .. ## ..",
    ';': ".. .. .# .. .. .# #.",
    '<': ".... ..## .##. ##.. .##. ..##",
    '=': "..... ..... ##### ..... ..... #####",
    '>': ".... ##.. .##. ..## .##. ##..",
    '?': ".##. #..# ...# ..#. .#.. .... .#..",
    '@': "##### #...# #.### #.#.# #.### #.... #####",
    'A': ".##. #..# #..# #### #..# #..# #..#",
    'B': "###. #..# #..# ###. #..# #..# ###.",
    'C': ".##. #..# #... #... #... #..# .##.",
    'D': "###. #..# #..# #..# #..# #..# ###.",
    'E': "#### #... #... ###. #... #... ####",
    'F': "#### #... #... ###. #... #... #...",
    'G': ".##. #..# #... #.## #..# #..# .###",
    'H': "#..# #..# #..# #### #..# #..# #..#",
    'I': "### .#. .#. .#. .#. .#. ###",
    'J': "..## ...# ...# ...# ...# #..# .##.",
    'K': "#..# #..# #.#. ##.. #.#. #..# #..#",
    'L': "#... #... #... #... #... #... ####",
    'M': "##.## #.#.# #.#.# #.#.# #...# #...# #...#",
    'N': "#...# ##..# ##..# #.#.# #..## #..## #...#",
    'O': ".##. #..# #..# #..# #..# #..# .##.",
    'P': "###. #..# #..# ###. #... #... #...",
    'Q': ".##. #..# #..# #..# #..# #.#. .#.#",
    'R': "###. #..# #..# ###. #.#. #..# #..#",
    'S': ".### #... #... .##. ...# ...# ###.",
    'T': "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    'U': "#..# #..# #..# #..# #..# #..# .##.",
    'V': "#...# #...# #...# #...# .#.#. .#.#. ..#..",
    'W': "#...# #...# #...# #.#.# #.#.# ##.## #...#",
    'X': "#...# .#.#. .#.#. ..#.. .#.#. .#.#. #...#",
    'Y': "#...# #...# .#.#. .#.#. ..#.. ..#.. ..#..",
    'Z': "#### ...# ..#. ..#. .#.. #... ####",
    '[': "##. #.. #.. #.. #.. #.. ##.",
    '\\': "#.... .#... .#... ..#.. ...#. ...#. ....#",
    ']': ".## ..# ..# ..# ..# ..# .##",
    '^': ".###. #...#",
    '_': "..... ..... ..... ..... ..... ..... ..... #####",
    '`': "#.... .#...",
    'a': "..... ..... ####. ....# ##### #...# #####",
    'b': "#.... #.... ##### #...# #...# #...# #####",
    'c': ".... .... #### #... #... #... ####",
    'd': "....# ....# ##### #...# #...# #...# #####",
    'e': "..... ..... ##### #...# ##### #.... #####",
    'f': ".### .#.. .#.. #### .#.. .#.. .#..",
    'g': "..... ..... ##### #...# #...# ##### ....# #####",
    'h': "#.... #.... ##### #...# #...# #...# #...#",
    'i': "# . # # # # #",
    'j': "..# ... ..# ..# ..# ..# ..# ###",
    'k': "#... #... #..# #.#. ###. #..# #..#",
    'l': "##. .#. .#. .#. .#. .#. .##",
    'm': "..... ..... ##### #.#.# #.#.# #.#.# #.#.#",
    'n': ".... .... #### #..# #..# #..# #..#",
    'o': ".... .... #### #..# #..# #..# ####",
    'p': ".... .... #### #..# #..# #### #... #...",
    'q': ".... .... #### #..# #..# #### ...# ...#",
    'r': "... ... ### #.. #.. #.. #..",
    's': ".... .... #### #... #### ...# ####",
    't': ".#. .#. ### .#. .#. .#. .##",
    'u': ".... .... #..# #..# #..# #..# ####",
    'v': "..... ..... #...# #...# .#.#. .#.#. ..#..",
    'w': "..... ..... #...# #...# #.#.# #.#.# #####",
    'x': "..... ..... #...# .#.#. ..#.. .#.#. #...#",
    'y': ".... .... #..# #..# #..# #### ...# ####",
    'z': "..... ..... ##### ...## .###. ##... #####",
    '{': ".## .#. .#. ##. .#. .#. .##",
    '|': "# # # . # # #",
    '}': "##. .#. .#. .## .#. .#. ##.",
    '~': "..... ..... .##.# #.##.",
}


def rows(c):
    r = G[c].split() if G[c] else []
    assert len(r) <= 8, c
    w = int(ADV[ord(c) - 32]) - 1
    assert all(len(x) <= w for x in r), (c, w, r)
    b = [0] * 8
    for y, line in enumerate(r):
        for x, ch in enumerate(line):
            if ch == '#':
                b[y] |= 0x80 >> x
    return b


def main():
    assert sorted(G) == [chr(c) for c in range(32, 127)], set(chr(c) for c in range(32, 127)) ^ set(G)
    out = ["/* SPDX-License-Identifier: GPL-3.0-or-later",
           "   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */",
           "/* generated by tools/gen_font_card.py (D050, glyphs D052): the HA2 card font, an original squared 5x7",
           "   design on an 8-row cell with the HA1 small font's advance widths (sizes only); full printable ASCII.",
           "   Include after the font_t / fprop_t / charinfo_t typedefs. */"]
    names = []
    for c in range(32, 127):
        b = rows(chr(c))
        if any(b):
            out.append("static const u8 FC_%02X[8] = { %s };" % (c, ", ".join("0x%02X" % v for v in b)))
            names.append("FC_%02X" % c)
        else:
            names.append("F6_BLANK")
    out.append("static const charinfo_t FC_CI[95] = {")
    for c in range(32, 127):
        a = int(ADV[c - 32])
        out.append("  { %d, %d, 1, 0, %s },%s" % (a, a, names[c - 32], "   /* %r */" % chr(c)))
    out.append("};")
    out.append("static const fprop_t FC_PROP = { 0x20, 0x7e, FC_CI, 0 };")
    out.append("/* the stock FONT8 render functions, as FONT6 */")
    out.append("const font_t FONTC = { { 0x0801d4a9u, 0x0801d7b1u, 0x0801d7fdu, 0x0801d803u, 0, 0 }, 8, 8, 1, 1, "
               "&FC_PROP, 7, 5, 7, 0 };")
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addon", "font_card.h")
    open(p, "w").write("\n".join(out) + "\n")
    print("wrote", os.path.normpath(p))


if __name__ == "__main__":
    main()
