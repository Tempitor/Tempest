/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: the Dark and Tactical theme tables, the colour helpers th_rgb / th_lerp and th_map (HA1G, HA1UV, HA2).
 * th_map needs S (magic, theme) and SMAGIC from the port.
 * Included by each radio's add-on where the theme code starts; needs common/port.h. */
typedef struct { u8 bg[3], fg[3], hi[3]; u8 cb[5][3], cf[5][3]; } theme_t;
static const theme_t THEMES[2] = {
  { {14,16,20},{215,220,228},{235,240,250},                                   /* Dark */
    {{28,48,92},{30,36,48},{0,84,36},{118,0,0},{100,90,0}},
    {{100,140,225},{0,130,170},{0,150,55},{200,40,40},{190,170,0}} },
  { {22,20,14},{196,186,146},{222,214,176},                                   /* Tactical */
    {{58,68,36},{48,42,28},{34,78,26},{110,34,18},{110,96,30}},
    {{150,138,82},{190,150,40},{84,130,40},{170,60,30},{200,170,60}} },
};
#define TH_SIG 0x050206u
#define TH_SIGM 0x070307u
static u32 th_rgb(const u8 *c, u32 k){ return 0xFF000000u | ((c[0] * k / 255) << 16) | ((c[1] * k / 255) << 8) | (c[2] * k / 255); }
static u32 th_lerp(const u8 *a, const u8 *b, u32 t){   /* a..b, t 0..255 */
  u32 r = 0xFF000000u; for (int i = 0; i < 3; i++) r |= ((a[i] * (255 - t) + b[i] * t) / 255) << (16 - 8 * i); return r; }

/* map a stock colour into the theme (bgp: as a background). Alpha tags from our own drawing: 0xFE = background rule,
   0xFD = final colour. */
__attribute__((noinline)) u32 th_map(u32 c, int bgp){
  u32 a = c >> 24;
  if (S->magic != SMAGIC || !S->theme || S->theme > 2) return a >= 0xFD ? c | 0xFF000000u : c;
  /* D020: the stock code mixes two colour styles: emWin ARGB (alpha 0xFF) and plain 0xRRGGBB with alpha 0 (vendor
     TEXT_SetColor(h, 0xFFFFFF), black 0, the menu lists, the status bar, the frame lines between the cards). emWin
     draws both the same (alpha is ignored outside alpha blending), so alpha 0 is mapped like 0xFF; only alpha
     0x01..0xFC passes unchanged */
  if (a && a < 0xFD) return c;
  c |= 0xFF000000u;
  if (a == 0xFD) return c;
  if (a == 0xFE) bgp = 1;
  if ((c & TH_SIGM) == TH_SIG) return c;        /* already ours */
  const theme_t *t = &THEMES[S->theme - 1];
  u32 r = (c >> 16) & 255, g = (c >> 8) & 255, b = c & 255, mx = r > g ? r : g, mn = r < g ? r : g, o;
  if (b > mx) mx = b;
  if (b < mn) mn = b;
  if (mx - mn < 40 || (mx - mn) * 3 < mx){      /* neutral: white <-> background, black <-> text */
    u32 L = (r * 77 + g * 150 + b * 29) >> 8;
    o = (!bgp && L >= 245) ? th_rgb(t->hi, 255) : th_lerp(t->fg, t->bg, L);
  } else {
    int k;
    if (b == mx) k = g * 8 > b * 5 ? 1 : 0;     /* cyan / blue */
    else if (g == mx) k = r * 8 > g * 5 ? 4 : 2;   /* yellow / green */
    else k = g * 8 > r * 5 ? 4 : 3;             /* yellow / red */
    o = th_rgb(bgp ? t->cb[k] : t->cf[k], (mx + 255) / 2);
  }
  return (o & ~TH_SIGM) | TH_SIG;
}
