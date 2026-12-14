/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Tempest HA2 build M01: the S-meter strip from Tempest HA1G, on stock HA2 V1.00.07.007.
 *
 * Hooks (build_m01.py):
 *   0x080368da  bl RxPoll -> bl poll_hook   radio tick: stock poll, then meter_tick()
 *   0x080119d8  main screen callback 0x08073c89 -> dlg_hook   creates the strip on WM_INIT_DIALOG
 *               (one-VFO layout only, see dlg_hook)
 *
 * Differences from HA1G scope.c, all forced by the HA2 firmware:
 *   - HA2 polls RX on every tick (HA1G every other tick), so the meter reads after the stock poll.
 *   - dBm uses the stock HA2 .007 conversion (0x0803a474): raw/2 - 160, then -22 dB below 400 MHz
 *     and -10 dB from 400 MHz, so the strip and the stock RX read-out show the same dBm.
 *   - The scale follows the same standard stock .007 adopted: S9 = -93 dBm (-73 dBm below 30 MHz),
 *     6 dB per S unit, bar from S1 to S9+40.
 *   - The radio is "receiving" when ctx[0xe] >= 2, the test the stock meter makes.
 * emWin on the HA2 is built with GUI_OS (every call takes GUI_Lock 0x0801f59c), so calling
 * WM_Invalidate from the radio tick is safe whichever task runs it. */
#include "../ha2_stock.h"

typedef struct {
  u32 magic;       /* 'TM01' */
  u32 enable;      /* 0 = add-on off, stock behaviour */
  s32 y, h;        /* strip position on the main screen (h 16: bar + scale) */
  u32 redraw;      /* repaint at most every N ticks */
  s32 cal_db;      /* added to the stock dBm */
} cfg_t;

__attribute__((section(".text.start"), used))
const cfg_t CFG = { 0x31304d54u, 1, 0, 16, 5, 0 };


typedef struct {
  u32 magic;
  u32 hw;          /* strip window, 0 = not on screen */
  u8 *ctx;         /* radio context from the last tick */
  u32 tick;
  s16 dbm;         /* smoothed dBm, -200 = no reading */
  s16 shown;       /* value last painted */
  u8 rx, dirty, hf, pad;
} st_t;
#define S ((st_t *)ADDON_RAM)
#define SMAGIC 0x544d0001u

#define C_BG    0xFF000000u
#define C_FG    0xFFFFFFFFu
#define C_EMPTY 0xFF404040u
#define C_SM    0xFF00C000u
#define C_SOVER 0xFFE02020u

static void st_init(void){
  if (S->magic == SMAGIC) return;
  u8 *p = (u8 *)S; for (u32 i = 0; i < sizeof(st_t); i++) p[i] = 0;
  S->dbm = -200; S->shown = -201; S->magic = SMAGIC;
}

static u32 rd32(const u8 *p){ return p[0] | (p[1] << 8) | (p[2] << 16) | ((u32)p[3] << 24); }

/* current channel frequency in Hz, as the stock meter reads it: *(ctx+0x1b6) -> +0x10 */
static u32 chan_hz(const u8 *ctx){
  const u8 *ch = (const u8 *)rd32(ctx + 0x1b6);
  return ch ? rd32(ch + 0x10) : 0;
}

s32 meter_dbm(u32 raw, u32 hz){
  s32 d = (s32)(raw & 0x1ff) / 2 - 160;
  d += (hz < 400000000u) ? -22 : -10;
  return d + CFG.cal_db;
}

/* S9 for the frequency: -73 dBm below 30 MHz, -93 dBm above */
static s32 s9_dbm(u32 hz){ return hz < 30000000u ? -73 : -93; }

/* bar x for d, S1 (S9-48) .. S9+40 over w pixels */
int meter_x(s32 d, s32 s9, int w){
  s32 v = d - (s9 - 48); if (v < 0) v = 0; if (v > 88) v = 88; return (int)(v * w / 88);
}

static char *utoa_(u32 v, char *p){ char t[12]; int n = 0; do { t[n++] = '0' + v % 10; v /= 10; } while (v); while (n) *p++ = t[--n]; *p = 0; return p; }

/* "S5.3" below S9 (one decimal, 6 dB per unit), "S9+12" above, "--" without a reading */
void meter_label(s32 d, s32 s9, char *o){
  if (d <= -200){ o[0] = '-'; o[1] = '-'; o[2] = 0; return; }
  o[0] = 'S';
  if (d < s9){ s32 v = (d - (s9 - 54)) * 10 / 6; if (v < 0) v = 0; if (v > 89) v = 89;
    o[1] = '0' + v / 10; o[2] = '.'; o[3] = '0' + v % 10; o[4] = 0; }
  else { o[1] = '9'; s32 over = d - s9; if (over < 1){ o[2] = 0; return; } o[2] = '+'; utoa_((u32)over, o + 3); }
}

static void fill(u32 c, int x0, int y0, int x1, int y1){ if (x1 < x0 || y1 < y0) return; GUI_SetColor(c); GUI_FillRect(x0, y0, x1, y1); }
static void text(const char *s, int x0, int y0, int x1, int y1, int al){ rect_t r = { x0, y0, x1, y1 }; GUI_DispStrRect(s, &r, al, 0); }

static void draw(void){
  const int w = 160, bw = w - 40, bx = 2, by0 = 1, by1 = 5;
  u32 hz = S->ctx ? chan_hz(S->ctx) : 0;
  s32 s9 = s9_dbm(hz), d = S->rx ? S->dbm : -200;
  int x = d <= -200 ? 0 : meter_x(d, s9, bw), x9 = meter_x(s9, s9, bw);
  fill(C_BG, 0, 0, w - 1, CFG.h - 1);
  fill(C_EMPTY, bx, by0, bx + bw - 1, by1);
  if (x > 0){
    fill(C_SM, bx, by0, bx + (x < x9 ? x : x9) - 1, by1);
    if (x > x9) fill(C_SOVER, bx + x9, by0, bx + x - 1, by1);
  }
  GUI_SetFont(FONT8); GUI_SetTextMode(2);
  char b[12];
  static const s8 tk[] = { 1, 3, 5, 7, 9 };
  for (int i = 0; i < 5; i++){
    int tx = bx + meter_x(s9 - (9 - tk[i]) * 6, s9, bw);
    fill(C_FG, tx, by1 + 1, tx, by1 + 1);
    b[0] = '0' + tk[i]; b[1] = 0; GUI_SetColor(C_FG); text(b, tx - 4, 8, tx + 4, 15, 2);
  }
  int t20 = bx + meter_x(s9 + 20, s9, bw), t40 = bx + meter_x(s9 + 40, s9, bw) - 1;
  fill(C_FG, t20, by1 + 1, t20, by1 + 1); fill(C_FG, t40, by1 + 1, t40, by1 + 1);
  GUI_SetColor(C_SOVER); text("+20", t20 - 8, 8, t20 + 8, 15, 2);
  meter_label(d, s9, b); GUI_SetColor(C_FG); text(b, w - 38, 0, w - 1, 15, 1);
  S->shown = (s16)d;
}

static void cb_win(wmmsg_t *m){
  if (m->MsgId == 0x0f){ if (m->hWin == S->hw) draw(); return; }      /* WM_PAINT */
  if (m->MsgId == 0x0b && m->hWin == S->hw) S->hw = 0;                 /* WM_DELETE */
  WM_DefaultProc(m);
}

static void meter_tick(u8 *ctx){
  st_init();
  if (!CFG.enable) return;
  S->ctx = ctx; S->tick++;
  if (!S->hw) return;                       /* main screen not shown: no BK4819 access at all */
  u8 rx = ctx[0xe] >= 2;
  if (rx != S->rx){ S->rx = rx; S->dbm = -200; S->dirty = 1; }
  if (rx){
    s32 d = meter_dbm(bk_read(0x67), chan_hz(ctx));
    if (S->dbm <= -200 || d > S->dbm) S->dbm = (s16)d;          /* fast attack */
    else S->dbm = (s16)((S->dbm * 3 + d) / 4);                  /* slow decay */
    if (S->dbm != S->shown) S->dirty = 1;
  }
  u32 rt = CFG.redraw ? CFG.redraw : 1;
  if (S->dirty && (S->tick % rt) == 0){ S->dirty = 0; WM_Invalidate(S->hw); }
}

/* replaces the call at 0x080368da: same arguments and result as the stock RX poll */
u32 poll_hook(void *ctx, void *a1, u32 a2){
  u32 v = RxPoll(ctx, a1, a2);
  meter_tick((u8 *)ctx);
  return v;
}

/* replaces the main screen callback pointer at 0x080119d8 */
void dlg_hook(wmmsg_t *m){
  DLG_MainCb(m);
  if (m->MsgId != 0x1d || !CFG.enable) return;                  /* WM_INIT_DIALOG */
  /* one-VFO layout only: there dialog rows 0..15 hold nothing but the header background
     (template 0x080a9990). In the two- and three-VFO layouts the first VFO's name row is there. */
  if (MAIN_LAYOUT != 1){ st_init(); S->hw = 0; return; }
  st_init();
  S->hw = WM_CreateChild(0, CFG.y, 160, CFG.h, m->hWin, 2, (void *)cb_win, 0);   /* WM_CF_SHOW */
  S->dirty = 1;
}
