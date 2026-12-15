/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Tempest HA2 build M12: S-meter, band scope, waterfall with a tunable marker, themes and side-key PTT, on stock HA2
 * V1.00.07.007. Ported from Tempest HA1G scope.c (sweep, waterfall, marker, D003/D006 side-key PTT, D020 themes).
 *
 * Hooks (build_m05.py; build_m05.py also unlocks the third VFO, see there):
 *   0x080368da  bl RxPoll -> bl poll_hook       radio tick: stock poll, then tempest_tick()
 *   0x080119d8  main screen callback -> dlg_hook  creates the windows on WM_INIT_DIALOG
 *   0x0800a442 (BK_Rx_init), 0x08032ada  bl bk_setfreq -> bl hf_hook   records the RX ("home")
 *               frequency each time stock code tunes the receiver. The third RX caller, 0x08033b46,
 *               is the stock Spectrum's retune and is left alone.
 *   0x08060c2a  bl 0x0806fc64 (standby key events into the stock hidden-code matcher) -> bl key_hook
 *               which passes every event on, and cycles the scope on a long press of CFG.toggle_key.
 *   0x08049560  bl 0x08049590 (main screen keys, HA1G 0x14fe2 -> 0x14bec) -> bl wf_key, the HA1G marker keys
 *   0x08078158  bl 0x08040d24 (the RX info card: Name/Freq/RSSI/DTMF, screen y16..109) -> nop,
 *               so the card no longer covers the meter (Tempest HA1G removes its RX card too).
 *   0x0809bcd0  bl 0x08040d24 (the TX info card, "A Band Tx" / "B Band Tx") -> nop (M08)
 *   Templates 0x080a9b88 (2 VFOs) and 0x080a9f08 (3 VFOs): panels fill dialog rows 16..93 (M08: 39 / 26 px).
 *   M11 (build_m11.py): 0x080272c0 bitmap palettes -> th_pal; colour API pointer 0x20003450 -> TH_API (th_install);
 *               side-key PTT glue at 0x08039050 (translator), 0x0802e9de (key dispatcher), 0x0802c768 (PTT handler);
 *               Radio Setting item 21 Theme; M12: Side Key PTT is item 9 of Radio Setting -> SideKey Setting
 *               (as HA1G, where it is item 4 of Key Function).
 *
 * Screen (dialog coordinates; the dialog starts at screen y16):
 *   y0..15   S-meter strip, in every layout
 *   Long press 0 cycles Bars -> Waterfall -> Off (HA1G order):
 *   Bars       one VFO: y82..93, the free rows under the info line, and the span ("+-225k") in the
 *              empty middle soft key. Two or three VFOs: y94..111, over the Menu/Exit row.
 *   Waterfall  y16..111 over the VFO panels and the Menu/Exit row, as HA1G: span and marker line,
 *              bars, 75 history rows
 *   Off        no scope window and no sweep
 *
 * Differences from HA1G, forced by the HA2 firmware:
 *   - HA2 polls RX on every tick. The hop runs right after the stock poll and returns to the home
 *     channel, then waits settle_us, so the next stock poll sees a settled receiver.
 *   - Quiet means: stock RX state ctx[0xe] == 0 (0 idle, 1 TX, 2 carrier, 3/4 audio open), poll
 *     not disabled (ctx[0xb] bit 7, set by the stock Spectrum while it runs, 0x08036ee8), nobody
 *     holding the speaker (SPK_OWNER, the owner mask SPK_Control 0x0803b378 keeps: RX audio, voice
 *     prompts, beeps), for quiet_ticks ticks, and hold_ticks since the last stock retune.
 *     M02 had no speaker test: a channel or frequency change starts a voice prompt while ctx[0xe]
 *     is still 0, and the hops chopped it into a loud buzz.
 *   - Retune is the stock Spectrum's own sequence (0x08033b40): bk_setfreq, the RX path switch
 *     DrvRf_RxOn 0x08016d8c (VHF/UHF at 270 MHz) and the REG 0x30 toggle 0x08032f08.
 *   - dBm and the S9 standard are the stock .007 ones (see meter.c). */
#include "../ha2_stock.h"

typedef struct {
  u32 magic;       /* TMAGIC: 'TD' + the build number, 'TD41' for D041 */
  u32 enable;      /* 0 = add-on off, stock behaviour */
  u32 redraw;      /* repaint at most every N ticks */
  s32 cal_db;      /* added to the stock dBm */
  u32 step_hz;     /* scope bar spacing */
  u32 half;        /* bars each side of the centre (18 -> 37 bars) */
  u32 dwell_us;    /* settle time on each off-channel point before reading RSSI */
  u32 settle_us;   /* settle time back on the home channel after a hop */
  u32 pts;         /* off-channel points per hop (one hop per quiet tick) */
  u32 quiet_ticks; /* quiet ticks needed before sweeping */
  s32 floor_dbm, top_dbm;  /* bar scale */
  u32 mode0;       /* scope at power on: 0 bars, 1 waterfall, 2 off, 3 last on/off (settings byte 0x49 bit 7, as HA1G) */
  u32 tick_hz;     /* FreeRTOS tick rate, used with the SysTick reload to time the dwell */
  s32 lock_margin; /* marker holds on a peak this many dB above the sweep average */
  u32 toggle_key;  /* raw key code whose long press cycles the scope (1 = key 0, as on HA1G), 0 = none */
  u32 hold_ticks;  /* ticks to wait after a stock retune (channel or frequency change) */
  u32 mk_sweeps;   /* sweeps a marker moved by hand stays put before it follows the strongest bar again */
  u32 wf_pts;      /* points per hop while the waterfall is shown (HA1G D009: twice the bars rate) */
  u32 settle_ticks;/* ticks the receiver must stay on a new frequency before the scope follows it (dual watch) */
  u32 tune_max;    /* most stock Up/Down steps one Menu press may take to reach the marker */
  u32 wf_db;       /* dB above the sweep average per waterfall colour level (HA1G 3) */
  u32 tpl2_full, tpl3_full;  /* 2-/3-VFO templates with full-height cards, used while the scope is off (build_m09.py fills them in) */
} cfg_t;

__attribute__((section(".text.start"), used))
/* D040: cal_db +2 (was +17 from M08, matched on idle noise with the USB cable in, which adds noise on the HA2;
   by hand 2026-12-07, no cable, same 146.52 signal: HA1UV S5, HA2 S7.5 = 15 dB hot -> 17 - 15 = 2).
   M08: cal_db +17 (HA2 reads 17 dB below a Tempest HA1UV on the same noise, same formula, see meter_dbm),
   3 / 6 points per hop as HA1G, HA1G bar scale -130..-70, waterfall colours 2 dB a level */
#ifndef TMAGIC
#define TMAGIC 0x31344454u   /* 'TD41'; build.sh passes -DTMAGIC for TEMPEST_REV test builds */
#endif
/* wf_db 3 (was 2): a colour level per 3 dB over the sweep average, as the HA1G / HA1UV (WF_DB 3); at 2 dB
   the receiver's own noise lit level 1-2 all over the HA2 waterfall (2026-12-09: "visibly more noise") */
const cfg_t CFG = { TMAGIC, 1, 5, 2, 12500, 18, 2500, 1000, 3, 3, -130, -70, 3, 1000, 12, 1, 50, 12, 6, 25, 40, 3, 0, 0 };

/* stock routines and RAM used only here */
#define DrvRf_RxOn   FN(0x08016d8c,void(*)(u32,u32))  /* RX path select, as the Spectrum retune calls it */
#define BK_Reg30     FN(0x08032f08,void(*)(void))      /* REG 0x30 = 0, then back */
#define KeyMatch     FN(0x0806fc64,u32(*)(void*,u32,u32))  /* hidden-code matcher: ctx, key, event */
#define WM_DeleteWin FN(0x0806406c,void(*)(u32))       /* deferred delete (HA1G 0x4a14c, match 0.95) */
#define SPK_OWNER (*(volatile u8*)0x20002bd1)


#define NMAX 37
#define WF_ROWS 70          /* D013: history rows 26..95 under the info line and the bars */
typedef struct {
  u32 magic;
  u32 hw;          /* meter strip window, 0 = not on screen */
  u8 *ctx;
  u32 tick;
  s16 dbm, shown;  /* meter (dbm at offset 16, like M01) */
  u8 rx, dirty, hopping, wfnew;
  u32 hs;          /* scope window (bars or waterfall) */
  u32 home;        /* RX frequency stock code tuned last (Hz) */
  u32 center;      /* frequency the bars belong to */
  s32 idx;         /* next point, -half..+half */
  u32 quiet;
  u32 wfhead;      /* newest waterfall row */
  u32 sweeps;
  u8 mk, mkhold, mklast, sdirty;
  s16 bar[NMAX];
  u32 hdlg;        /* main screen dialog */
  u8 mode, tx, rebuild, txl;    /* rebuild: re-create the 2/3-VFO main screen on the next tick (cards change size); txl: card showing the TX tone + 1 (core tone.c, was pad2) */
  u32 hold;        /* ticks left after a stock retune */
  u32 hspan;       /* span label over the empty middle soft key (bars mode, one VFO) */
  u8 layout, mkman, persist_ok, away;
  u32 last;        /* frequency stock code tuned last (may be a watched VFO, not home) */
  u32 cand;        /* last, while it settles */
  u8 cand_t, rxslot, hlcol, pg_val;   /* pg_val: Band Scope page row */
  u32 pg_hwin, pg_parent;             /* settings page window, Radio Setting module to go back to */
  u8 pg_which, theme, ptt_on, ptt_key; /* M11: page 0 Band Scope 1 Theme 2 Side Key PTT; theme 0 Stock 1 Dark 2 Tactical;
                                         side-key PTT on; side keys held as PTT (bit 1 SK1, bit 2 SK2) */
  u8 ptt_vfo, ptt_mine, txvfo, txset;  /* VFO the held side key keys; the next PTT is a side key's; VFO on the air */
  u8 tn_kind, tn_scan, tn_warn, tn_rxtone;  /* D015 tone tag: 0 none / 1 CTCSS / 2 DCS N / 3 DCS I; REG_51 in scan mode by
                                               us; 0 undecided / 1 right tone / 2 not the channel's; channel RX tone type */
  u16 tn_val, tn_rxval, tn_save, tn_on;     /* 0.1 Hz or 9-bit DCS code; channel RX tone value; REG_51 to restore; receiving */
  u32 tn_t0, tn_hold;                       /* RX start (ms); label kept until (ms, 0 = not held) */
  u8 sk_hide, wfill, pd_drop, pd_bt;        /* D018: Soft Key Bar hidden (Tempest byte bit 7); D019: last SetColor was white;
                                               PTT Delay: key whose held-back down was dropped, its late release is dropped too;
                                               the held-back down came from Bluetooth (no key scan check) */
  u32 lastc;                                /* D019: last colour given to SetColor (unmapped) */
  u32 bat_cb;                               /* D023: the battery % text widget's own callback */
  u8 pd_held, pd_key, pd_live, ptt_blk;     /* D024 PTT Delay: a PTT down held back; its key; key let through after the delay;
                                               D038: side keys (1 top, 2 SK1, 4 SK2) whose press was kept from keying TX */
  u32 pd_t0;                                /* D024: when the held down came (ms) */
  u8 pd_msg[12];                            /* D024: the held key message */
  u32 hw_tag;                               /* D030: tone tag window over the receiving card's top row (0 none) */
  u8 tag_slot, tag_sig, tag_pad, tn_slot;   /* D030: card the tag is on; what it shows; drawn on a green card; last RX card */
  u32 tn_gap, tn_hz;                        /* D031: when the squelch closed (ms, 0 = open); frequency this RX is on */
  u8 tn_dcs, tn_none;                        /* D031: a DCS code was decoded in this RX (its 134.4 Hz turn-off tail is not CTCSS); D032: "No tone" found */
  u16 dg_sm;                                /* D032 diagnostics, this RX: times scan mode was (re)entered */
  u16 dg_away, dg_lost;                     /* ticks the receiver sat on another VFO; times REG_51 was found rewritten */
  u16 dg_hits, dg_rdt;                      /* scanner results; ms between the last two scan-mode entries */
  u16 dg_run, dg_r51;                       /* longest unbroken scan (ms); the REG_51 found at the last rewrite */
  u32 tn_ts, tn_aw;                         /* D032: when scan mode was last entered (ms); when the receiver left tn_hz (0 = home) */
  u16 dg_rx, lg_hit;                        /* D033: RX starts since boot (never reset); last logged scanner result (k << 14 | value & 0x3fff) */
  u32 lg_last; u8 lg_st, lg_bad; u16 tn_stock; /* D033: last frequency / RX state put in the event log; D034: last stock REG_51 seen (not scan mode) */
  u32 hand_t;                               /* D053: now_ms() of the last marker move by hand (core wfmark.c hand bar);
                                               was D041 eat0 + pad, unused since D046 (same size and offset) */
  u32 mk_until, seek_t;                     /* D046: peak-lock marker held until (ms, as HA1 D060); last recentre (ms, core wfmark.c) */
  u8 tmk, bat_n; char bat_v[6];             /* D046/D053: waterfall bars drawn (core wfmark.c: 1 centre, 2 hand); battery voltage text drawn by bat_cb (bat_n chars) */
  s16 cal_pk, cal_nf;                       /* meter readings, read with peek: highest home dBm since the
                                               scope last recentred (-200 none); average of the home dBm over ~32 reads, 1/128 dB (0 none) */
  u16 tn_cv; u8 tn_cn, tn_cpad;             /* false DCS (core tone.c): DCS code being confirmed (kind << 12 | code); reads of it */
  u32 tn_c0, tn_cl;                         /* its first and last read (ms) */
} st_t;
_Static_assert(sizeof(st_t) <= 0x200, "state runs into the waterfall");
#define S ((st_t *)ADDON_RAM)
#define WF ((u8 *)(ADDON_RAM + 0x200))       /* WF_ROWS x NMAX bytes, levels 0..7 */
#define SMAGIC 0x544d000eu   /* state grew (tn_cv..tn_cl, false DCS); before: cal_pk, cal_nf; D046: marker hold ms, tuned line, battery voltage text */

#define C_BG    0xFF000000u
#define C_FG    0xFFFFFFFFu
#define C_EMPTY 0xFF303030u
#define C_SM    0xFF00C000u
#define C_SOVER 0xFFE02020u
#define C_BAR   0xFF3070E0u
#define C_CBAR  0xFF00C0F0u
#define C_MK    0xFFFFD000u
#define C_TRI   0xFFE00000u

static void st_init(void){
  if (S->magic == SMAGIC) return;
  u8 *p = (u8 *)S; for (u32 i = 0; i < sizeof(st_t); i++) p[i] = 0;
  for (u32 i = 0; i < WF_ROWS * NMAX; i++) WF[i] = 0;
  for (int i = 0; i < NMAX; i++) S->bar[i] = -200;
  S->dbm = -200; S->shown = -201; S->mklast = 0xff; S->mk = 0xff; S->cal_pk = -200;
  S->mode = CFG.mode0 <= 2 ? (u8)CFG.mode0 : 2; S->rxslot = 0xff;
  S->magic = SMAGIC;
}

#include "../common/util.c"
static void wr32(u8 *p, u32 v){ p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24); }
/* the radio record is a static struct (stock init 0x080a3520 writes it through this literal); the
   RX poll's ctx and the key message's msg+4 both point at it. Settings (EEPROM 0x9c, 0x98 bytes) at +0x2a;
   settings byte 0x49: bits 2-3 current VFO, 4-6 display mode, bit 7 unused by stock -> scope on/off. */
#define RP ((u8 *)0x20003c6a)
#define SELSLOT (*(volatile u8 *)0x200002b2)       /* highlighted panel (HA1G 0x1fff9850) */
#define EE_WRITE FN(0x08024c74, u32(*)(u32, u32, const u8 *, u32))   /* HA1G 0xf218: (addr, 1, buf, len) */
static u8 *settings(void){ return (u8 *)rd32(RP + 0x2a); }
static u32 vfo_hz(const u8 *rp, u32 v){ return rd32(rp + 0x13e + v * 44); }
static u32 cur_vfo(void){ u8 *st = settings(); return st ? (st[0x49] >> 2) & 3 : 0; }
static u32 sel_hz(void){ u32 v = cur_vfo(); return v < 3 ? vfo_hz(RP, v) : 0; }
static u32 chan_hz(const u8 *ctx){ const u8 *ch = (const u8 *)rd32(ctx + 0x1b6); return ch ? rd32(ch + 0x10) : 0; }
static int npts(void);   /* common/sweep.c */
/* M10: Tempest settings byte, settings +0x97 (EEPROM 0x133): the stock firmware never uses it (no access to
   settings +0x97 anywhere; it is the last byte of the 0x98-byte block, read and written with the rest).
   Bits 0-2 span code as HA1G EEPROM 0xFC: 0 +/-112.5 kHz (6.25 kHz steps, also blank), 1 +/-90 (5), 2 +/-180 (10),
   3 +/-225 (12.5), 4 +/-450 (25); 5..7 = CFG.step_hz */
#define TS_OFF 0x97
static const u32 SPAN_STEP[5] = { 6250, 5000, 10000, 12500, 25000 };
static u32 span_code(void){ u8 *st = settings(); return st ? st[TS_OFF] & 7 : 7; }
static u32 step(void){ u32 c = span_code(); return c < 5 ? SPAN_STEP[c] : CFG.step_hz ? CFG.step_hz : 12500; }
/* M11: bits 3-4 side-key PTT (01 on; 00 or blank 11 off, HA1G EEPROM 0xFC), bits 5-6 theme (0 Stock, 1 Dark,
   2 Tactical; 3 = blank = Stock). D018: bit 7 Soft Key Bar, 0 Show, 1 Hide (radios already in use read 0 there) */
static void ts_load(void){
  u8 *st = settings(); if (!st) return;
  u8 b = st[TS_OFF], t = (u8)((b >> 5) & 3);
  S->theme = t > 2 ? 0 : t; S->ptt_on = ((b >> 3) & 3) == 1; S->sk_hide = b >> 7;
}
static void ts_write(u8 mask, u8 val){
  u8 *st = settings(); if (!st) return;
  u8 v = (u8)((st[TS_OFF] & ~mask) | (val & mask));
  if (v != st[TS_OFF]){ st[TS_OFF] = v; EE_WRITE(0x9c + TS_OFF, 1, st + TS_OFF, 1); }
}

/* ---------------- M11: themes (Radio Setting -> 21 Theme: Stock / Dark / Tactical, HA1G D020) -----------------
   Every emWin colour goes through LCD_SetColor 0x080276f4 / LCD_SetBkColor 0x08027684, which call through the
   colour API pointer at RAM 0x20003450 (stock: flash table 0x080d8b78 = SetColor 0x08079abc, SetBkColor 0x08079a04,
   SetDrawMode 0x08079c70; the stock firmware never changes it). th_install() points it at TH_API, whose two
   wrappers recolour each colour for the theme before calling the stock functions, so stock menus, the top bar and
   our own screens all follow the theme with no per-screen patches; with Stock it puts the stock table back. Bitmap
   palettes (icons) go through th_pal (build_m11.py: 0x080272c0, palette -> index loop of 0x0802728c). Rules, as
   HA1G: neutral colours are inverted between the theme's text and background colours (white background -> dark,
   black text -> light; foreground white stays light, it is text on a coloured bar); coloured ones are sorted into
   blue / cyan / green / red / yellow and replaced by the theme's dark (background) or medium (foreground) shade.
   Output carries a signature in bits the RGB565 panel drops (R&7=5, G&3=2, B&7=6), so a colour read back and set
   again is not mapped twice. Our code tags colours in the alpha byte: 0xFE = background rule even via SetColor,
   0xFD = final colour (waterfall palettes). HA2 colours are ARGB with alpha 0xFF (opaque); anything with another
   alpha (transparent) is passed on unchanged. */
#include "../common/theme.c"
/* th_map: common/theme.c */
#define TH_SETCOLOR FN(0x08079abc, void(*)(u32))
#define TH_SETBK    FN(0x08079a04, void(*)(u32))
#define TH_C2I      FN(0x08026d78, u32(*)(u32))
#define TH_STOCK    0x080d8b78u
#define TH_PTR      (*(volatile u32 *)0x20003450)
void th_setcolor(u32 c){
  /* D019: remember a plain white SetColor: when it is used for a fill (lcd_fill), it is a background (status bar,
     menu lists) and gets the background rule; as text it stays light */
  S->wfill = S->magic == SMAGIC && S->theme && ((c >> 24) == 0xFF || !(c >> 24)) && (c & 0xF0F0F0u) == 0xF0F0F0u;
  S->lastc = c;
  TH_SETCOLOR(th_map(c, 0));
}
#define LCD_FillRect FN(0x080270ac, void(*)(int, int, int, int))
void lcd_fill(int x0, int y0, int x1, int y1){     /* D019: every call of LCD_FillRect (build_d020.py) */
  if (S->magic == SMAGIC && S->wfill && S->theme){ u32 c = S->lastc;
    TH_SETCOLOR(th_map(c, 1)); LCD_FillRect(x0, y0, x1, y1); TH_SETCOLOR(th_map(c, 0)); return; }
  LCD_FillRect(x0, y0, x1, y1);
}
void th_setbk(u32 c){ TH_SETBK(th_map(c, 1)); }
/* 0x080272c0: bitmap palette entry -> index. D022: near-white entries take the background rule, so a stock radio
   button / check box (white circle, black dot) becomes a dark circle with a light dot, as the HA1UV draws them
   (D020 made both light, so the selection could not be seen) */
u32 th_pal(u32 c){ return TH_C2I(th_map(c, (c & 0xF0F0F0u) == 0xF0F0F0u)); }
/* D045 (HA1G D059): the status-bar and menu icons are 24-bit bitmaps (alpha byte + RGB565, method tables
   0x080d3ec4 / 0x080d3ed4) with no palette, so th_pal never sees them. Their draw loop (0x080214b4) converts every
   pixel through an Index2Color pointer taken from a literal (0x0806d2c4 / 0x0806d2e4, build_ha2.py); these wrappers
   recolour it with the th_pal rule (near-white -> background). Stock theme: th_map returns the colour unchanged. */
#define TH_I565  FN(0x08027304, u32(*)(u32))
#define TH_IM565 FN(0x08027334, u32(*)(u32))
static u32 th_icon(u32 c){ return th_map(c, (c & 0xF0F0F0u) == 0xF0F0F0u); }
u32 th_bi565(u32 i){ return th_icon(TH_I565(i)); }
u32 th_bim565(u32 i){ return th_icon(TH_IM565(i)); }
const u32 TH_API[3] = { (u32)th_setcolor, (u32)th_setbk, 0x08079c71u };
static void th_install(void){
  u32 want = (CFG.enable && S->theme) ? (u32)TH_API : TH_STOCK, cur = TH_PTR;
  if (cur != want && (cur == (u32)TH_API || cur == TH_STOCK)) TH_PTR = want;
}
/* tags for our own drawing (only when a theme is on, so Stock draws exactly as before) */
static u32 TBG(u32 c){ return S->theme ? (c & 0xFFFFFFu) | 0xFE000000u : c; }   /* background rule */
static u32 TRAW(u32 c){ return S->theme ? (c & 0xFFFFFFu) | 0xFD000000u : c; }  /* final colour */
/* empty bars on a themed page: a mix of the themed background and text colours (HA1G th_mix) */
static u32 th_empty(u32 bg, u32 fg, u32 stock){ return S->theme ? TRAW(mix(th_map(bg, 1), th_map(fg, 0))) : stock; }

/* ---------------- timing and tuning ---------------- */
static void delay_us(u32 us){
  u32 load = (SYST_LOAD & 0xffffff) + 1;
  u32 hz = CFG.tick_hz ? CFG.tick_hz : 1000;
  u32 mhz = load * hz / 1000000u;                 /* CPU clock from the FreeRTOS tick reload */
  if (mhz < 8 || mhz > 400) mhz = 240;
  if (load < 2){ for (volatile u32 i = 0; i < us * 40; i++){} return; }
  u32 need = us * mhz, acc = 0, prev = SYST_VAL, guard = 0;
  while (acc < need && ++guard < 4000000u){
    u32 cur = SYST_VAL;
    acc += (prev >= cur) ? prev - cur : prev + load - cur;
    prev = cur;
  }
}
static void retune(u32 hz){ S->hopping = 1; bk_setfreq(hz); DrvRf_RxOn(hz, 1); BK_Reg30(); S->hopping = 0; }

/* replaces the stock RX calls to bk_setfreq: remember the frequency, then tune as stock did */
void hf_hook(u32 hz){
  st_init();
  if (!S->hopping){
    S->last = hz;
    if (!S->home){ S->home = hz; S->hold = CFG.hold_ticks; }
  }
  bk_setfreq(hz);
}


/* ---- 6 px font (5x7 glyphs on a 6x8 cell) ----
   HA2's smallest font (FONT8, 0x080d4c70) is 8 px a character; HA1G's is about 6, which is what the
   HA1G meter and waterfall labels are drawn in. This one is ours: an emWin proportional font (same
   layout and stock render functions as FONT8) with only the characters the add-on draws.
   D016: + D H I L M N R T U V W X / e n o t (TX strip, tone tag, "No tone"; D015 dropped them). */
typedef struct { u8 xsize, xdist, bpl, pad; const u8 *data; } charinfo_t;
typedef struct { u16 first, last; const charinfo_t *ci; const void *next; } fprop_t;
typedef struct { u32 fn[6]; u8 ysize, ydist, xmag, ymag; const fprop_t *p; u8 base, lh, ch, pad; } font_t;
static const u8 F6_BLANK[8] = { 0 };
static const u8 F6_20[8] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 };   /* ' ' */
static const u8 F6_2B[8] = { 0x00, 0x20, 0x20, 0xF8, 0x20, 0x20, 0x00, 0x00 };   /* '+' */
static const u8 F6_2D[8] = { 0x00, 0x00, 0x00, 0xF8, 0x00, 0x00, 0x00, 0x00 };   /* '-' */
/* D052: the glyphs below are the card font's original squared design (tools/gen_font_card.py), narrow ones centred
   in the 5-px cell; ' ', '+' and '-' are plain bars. verify_ha2.py counts the glyphs that coincide with the stock fonts. */
static const u8 F6_2E[8] = { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x60, 0x00 };   /* '.' */
static const u8 F6_2F[8] = { 0x08, 0x10, 0x10, 0x20, 0x40, 0x40, 0x80, 0x00 };   /* '/' */
static const u8 F6_30[8] = { 0x60, 0x90, 0x90, 0x90, 0x90, 0x90, 0x60, 0x00 };   /* '0' */
static const u8 F6_31[8] = { 0x20, 0x60, 0xA0, 0x20, 0x20, 0x20, 0x70, 0x00 };   /* '1' */
static const u8 F6_32[8] = { 0x60, 0x90, 0x10, 0x20, 0x40, 0x80, 0xF0, 0x00 };   /* '2' */
static const u8 F6_33[8] = { 0xE0, 0x10, 0x10, 0x60, 0x10, 0x10, 0xE0, 0x00 };   /* '3' */
static const u8 F6_34[8] = { 0x20, 0x60, 0xA0, 0xA0, 0xF0, 0x20, 0x20, 0x00 };   /* '4' */
static const u8 F6_35[8] = { 0xF0, 0x80, 0xE0, 0x10, 0x10, 0x90, 0x60, 0x00 };   /* '5' (D053: bar on row 2, told from S) */
static const u8 F6_36[8] = { 0x60, 0x80, 0x80, 0xE0, 0x90, 0x90, 0x60, 0x00 };   /* '6' */
static const u8 F6_37[8] = { 0xF0, 0x10, 0x10, 0x20, 0x20, 0x40, 0x40, 0x00 };   /* '7' */
static const u8 F6_38[8] = { 0x60, 0x90, 0x90, 0x60, 0x90, 0x90, 0x60, 0x00 };   /* '8' */
static const u8 F6_39[8] = { 0x60, 0x90, 0x90, 0x70, 0x10, 0x10, 0x60, 0x00 };   /* '9' */
static const u8 F6_41[8] = { 0x60, 0x90, 0x90, 0xF0, 0x90, 0x90, 0x90, 0x00 };   /* 'A' */
static const u8 F6_42[8] = { 0xE0, 0x90, 0x90, 0xE0, 0x90, 0x90, 0xE0, 0x00 };   /* 'B' */
static const u8 F6_43[8] = { 0x60, 0x90, 0x80, 0x80, 0x80, 0x90, 0x60, 0x00 };   /* 'C' */
static const u8 F6_44[8] = { 0xE0, 0x90, 0x90, 0x90, 0x90, 0x90, 0xE0, 0x00 };   /* 'D' */
static const u8 F6_48[8] = { 0x90, 0x90, 0x90, 0xF0, 0x90, 0x90, 0x90, 0x00 };   /* 'H' */
static const u8 F6_49[8] = { 0x70, 0x20, 0x20, 0x20, 0x20, 0x20, 0x70, 0x00 };   /* 'I' */
static const u8 F6_4C[8] = { 0x80, 0x80, 0x80, 0x80, 0x80, 0x80, 0xF0, 0x00 };   /* 'L' */
static const u8 F6_4D[8] = { 0xD8, 0xA8, 0xA8, 0xA8, 0x88, 0x88, 0x88, 0x00 };   /* 'M' */
static const u8 F6_4E[8] = { 0x88, 0xC8, 0xC8, 0xA8, 0x98, 0x98, 0x88, 0x00 };   /* 'N' */
static const u8 F6_52[8] = { 0xE0, 0x90, 0x90, 0xE0, 0xA0, 0x90, 0x90, 0x00 };   /* 'R' */
static const u8 F6_53[8] = { 0x70, 0x80, 0x80, 0x60, 0x10, 0x10, 0xE0, 0x00 };   /* 'S' (D053: cut corner, free middle bar; D052's read as 5) */
static const u8 F6_54[8] = { 0xF8, 0x20, 0x20, 0x20, 0x20, 0x20, 0x20, 0x00 };   /* 'T' */
static const u8 F6_55[8] = { 0x90, 0x90, 0x90, 0x90, 0x90, 0x90, 0x60, 0x00 };   /* 'U' */
static const u8 F6_56[8] = { 0x88, 0x88, 0x88, 0x88, 0x50, 0x50, 0x20, 0x00 };   /* 'V' */
static const u8 F6_57[8] = { 0x88, 0x88, 0x88, 0xA8, 0xA8, 0xD8, 0x88, 0x00 };   /* 'W' */
static const u8 F6_58[8] = { 0x88, 0x50, 0x50, 0x20, 0x50, 0x50, 0x88, 0x00 };   /* 'X' */
static const u8 F6_65[8] = { 0x00, 0x00, 0xF8, 0x88, 0xF8, 0x80, 0xF8, 0x00 };   /* 'e' */
static const u8 F6_6B[8] = { 0x80, 0x80, 0x90, 0xA0, 0xE0, 0x90, 0x90, 0x00 };   /* 'k' */
static const u8 F6_6E[8] = { 0x00, 0x00, 0xF0, 0x90, 0x90, 0x90, 0x90, 0x00 };   /* 'n' */
static const u8 F6_6F[8] = { 0x00, 0x00, 0xF0, 0x90, 0x90, 0x90, 0xF0, 0x00 };   /* 'o' */
static const u8 F6_74[8] = { 0x20, 0x20, 0x70, 0x20, 0x20, 0x20, 0x30, 0x00 };   /* 't' */
static const u8 F6_28[8] = { 0x20, 0x40, 0x40, 0x40, 0x40, 0x40, 0x20, 0x00 };   /* '(' D030 boot logo */
static const u8 F6_29[8] = { 0x40, 0x20, 0x20, 0x20, 0x20, 0x20, 0x40, 0x00 };   /* ')' D030 boot logo */
static const u8 F6_63[8] = { 0x00, 0x00, 0xF0, 0x80, 0x80, 0x80, 0xF0, 0x00 };   /* 'c' D030 boot logo */
static const u8 F6_73[8] = { 0x00, 0x00, 0xF0, 0x80, 0xF0, 0x10, 0xF0, 0x00 };   /* 's' D030 boot logo */
static const charinfo_t F6_CI[] = {
  { 6, 6, 1, 0, F6_20 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_28 },
  { 6, 6, 1, 0, F6_29 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_2B },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_2D },
  { 6, 6, 1, 0, F6_2E },
  { 6, 6, 1, 0, F6_2F },
  { 6, 6, 1, 0, F6_30 },
  { 6, 6, 1, 0, F6_31 },
  { 6, 6, 1, 0, F6_32 },
  { 6, 6, 1, 0, F6_33 },
  { 6, 6, 1, 0, F6_34 },
  { 6, 6, 1, 0, F6_35 },
  { 6, 6, 1, 0, F6_36 },
  { 6, 6, 1, 0, F6_37 },
  { 6, 6, 1, 0, F6_38 },
  { 6, 6, 1, 0, F6_39 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_41 },
  { 6, 6, 1, 0, F6_42 },
  { 6, 6, 1, 0, F6_43 },
  { 6, 6, 1, 0, F6_44 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_48 },
  { 6, 6, 1, 0, F6_49 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_4C },
  { 6, 6, 1, 0, F6_4D },
  { 6, 6, 1, 0, F6_4E },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_52 },
  { 6, 6, 1, 0, F6_53 },
  { 6, 6, 1, 0, F6_54 },
  { 6, 6, 1, 0, F6_55 },
  { 6, 6, 1, 0, F6_56 },
  { 6, 6, 1, 0, F6_57 },
  { 6, 6, 1, 0, F6_58 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_63 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_65 },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_6B },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_6E },
  { 6, 6, 1, 0, F6_6F },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_BLANK },
  { 6, 6, 1, 0, F6_73 },
  { 6, 6, 1, 0, F6_74 }
};
static const fprop_t F6_PROP = { 0x20, 0x74, F6_CI, 0 };
static const font_t FONT6 = { { 0x0801d4a9u, 0x0801d7b1u, 0x0801d7fdu, 0x0801d803u, 0, 0 }, 8, 8, 1, 1, &F6_PROP, 7, 5, 7, 0 };
#include "font_card.h"                             /* D050: FONTC, the HA1-size card font (tools/gen_font_card.py) */

/* ---------------- S-meter ---------------- */
/* stock .007 conversion (raw/2 - 160, -22 dB VHF / -10 dB UHF). HA1G's is the same (raw/2 - 160 - 25), and the HA2
   BK4819 is set up the same way (AGC table REG 0x10-0x14, REG 0x13 = 0x3be), so the HA2's lower reading comes from
   its RF front end; CFG.cal_db brings it to the HA1UV's (M07 test: S2.5 vs S5.4 on the same noise, about 17 dB).
   D086: set to true dBm from a tinySA Ultra bench run (2026-12-13, coax into the antenna jack, -115..-60 dBm
   at 146.52 / 462.65). On D084 (VHF -22, UHF -18) the HA2 read +4 dB VHF, +1 dB UHF (median of -110..-60, flat
   within ~1 dB). Off-air side-by-side photos (D084 / D085) were off by up to ~14 dB and are not used.
   D088: +2 dB on both bands. D086 read 2 dB low on both (tinySA through a 50 dB pad, -110..-70 dBm, every point
   in the generator's accurate range, flat within 1 dB) */
#define HA2_VHF_DB (-24)
#define HA2_UHF_DB (-16)
s32 meter_dbm(u32 raw, u32 hz){ s32 d = (s32)(raw & 0x1ff) / 2 - 160; d += (hz < 400000000u) ? HA2_VHF_DB : HA2_UHF_DB; return d + CFG.cal_db; }
/* home meter: fast attack, slow decay. The decay rounds down; C division rounds a negative sum toward 0,
   so the meter stopped decaying up to 3 dB above a steady level and the HA2 read high (the HA1 smooths in 0.1 dB).
   Also keeps the readings cal_pk / cal_nf. */
static s16 meter_smooth(s32 m, s32 d){
  if (d > S->cal_pk) S->cal_pk = (s16)d;
  S->cal_nf = (s16)(S->cal_nf ? S->cal_nf + (d * 128 - S->cal_nf) / 32 : d * 128);
  if (m <= -200 || d > m) return (s16)d;
  s32 s = m * 3 + d; return (s16)(s >= 0 ? s / 4 : -((3 - s) / 4));
}
static s32 s9_dbm(u32 hz){ return hz < 30000000u ? -73 : -93; }
int meter_x(s32 d, s32 s9, int w){ s32 v = d - (s9 - 48); if (v < 0) v = 0; if (v > 88) v = 88; return (int)(v * w / 88); }
static int tone_label(char *b);                   /* D015 tone tag */
static int tone_warn(void);
#define C_AMB 0xFFFFAA00u
void meter_label(s32 d, s32 s9, char *o){
  if (d <= -200){ o[0] = '-'; o[1] = '-'; o[2] = 0; return; }
  o[0] = 'S';
  if (d < s9){ s32 v = (d - (s9 - 54)) * 10 / 6; if (v < 0) v = 0; if (v > 89) v = 89;
    o[1] = '0' + v / 10; o[2] = '.'; o[3] = '0' + v % 10; o[4] = 0; }
  else { o[1] = '9'; s32 over = d - s9; if (over < 1){ o[2] = 0; return; } o[2] = '+'; utoa_((u32)over, o + 3); }
}

#include "../common/draw.c"

/* HA1G geometry: bar x2..121 (S1 .. S9+40), ticks y6, scale numbers y8..15, reading right-aligned
   in x122..159, rows 0..10. HA2's FONT8 digits are about 8 px wide, so every label gets HA1G's rect
   (M03's narrower rects clipped "+20" to "+2(") */
#define MB_X 2
#define MB_W 120
/* M09, as the HA1G / HA1UV: the strip takes the card colour (one VFO: the blue card, white text; 2/3 VFOs:
   white, dark text), and the VFO letter sits after the bar, before the reading: the VFO that is receiving
   (dual / triple watch), otherwise the selected one */
static char vfo_letter(void){
  u32 v = cur_vfo();
  if (S->rx && S->last) for (u32 i = 0; i < S->layout && i < 3; i++) if (vfo_hz(RP, i) == S->last){ v = i; break; }
  return (char)('A' + (v < 3 ? v : 0));
}
/* D013: TX strip, as Tempest v1.1.0 on the HA1G. Power level = channel record byte 0x0f bits 3-2
   (0 Low, 1 Middle, 2 High, 3 Ultra High; the stock TX start prints it as "Tx:Power=%d" at 0x08060f70, as the HA1
   strip reads it). Up to HA2 v1.2.0 this read byte 0x1d bits 7-6, which is txPermit (stock 0x0800f0ac
   prints "pchnlCfg->txPermit_Set"), so the strip showed L on most channels; display only, TX power was never
   touched (fixed in HA2 v1.2.1). Battery = raw ADC at
   RP+0x14 (battery task 0x08025054) with the stock calibration (0x080224f0, "MNOP" block at 0x200029fb) and
   the stock scale (0x08024328): V = raw*3.288/4096*302/82 + 0.1 */
/* D016: the record of the radio context the tick gets (S->ctx, as chan_hz), not RP: D015 read RP+0x1b6 and always showed L */
static u32 tx_pw(void){ const u8 *ch = S->ctx ? (const u8 *)rd32(S->ctx + 0x1b6) : 0; return ch ? (ch[0x0f] >> 2) & 3 : 2; }
static u32 batt_mv(void){
  u32 raw = RP[0x14] | (RP[0x15] << 8);
  const u8 *c = (const u8 *)0x200029fb;
  if (c[0] == 'M' && c[1] == 'N' && c[2] == 'O' && c[3] == 'P'){
    u32 cal = c[4] | (c[5] << 8);
    if (cal > 0x9e9){ u32 d = cal - 0x9e9; raw = raw > d ? raw - d : 0; }
    else { raw += 0x9e9 - cal; if (raw > 0x1000) raw = 0x1000; }
  }
  return raw * 2956u / 1000u + 100u;
}
static void draw_tx(u32 bg, u32 fg, u32 em){
  const int by0 = 1, by1 = 5;
  u32 pw = tx_pw();
  fill(em, MB_X, by0, MB_X + MB_W - 1, by1);
  fill(C_SOVER, MB_X, by0, MB_X + (int)(MB_W * (pw + 1) / 4) - 1, by1);
  static const char *const PN[4] = { "L", "M", "H", "UH" };
  GUI_SetFont(&FONT6); GUI_SetTextMode(2); GUI_SetColor(fg);
  for (int i = 0; i < 4; i++){
    int t = MB_X + MB_W * (i + 1) / 4 - 1;
    fill(fg, t, by1 + 1, t, by1 + 1);
    if (i < 3) text(PN[i], t - 8, 8, t + 8, 15, 2); else text(PN[i], t - 14, 8, t + 1, 15, 1);
  }
  char b[10], *p; u32 mv = batt_mv();
  p = utoa_(mv / 1000, b); *p++ = '.'; *p++ = (char)('0' + (mv / 100) % 10); *p++ = (char)('0' + (mv / 10) % 10); *p++ = 'V'; *p = 0;
  text(b, 122, 0, 159, 7, 1);
  fill(C_SOVER, 136, 8, 158, 15); GUI_SetColor(0xFFFFFFFFu); text("TX", 136, 8, 158, 15, 2);
  (void)bg;
}
#define C_RXB 0xFF00A000u
/* cards-rx-tx: the frequency the meter reads (dBm band correction, S9 level): the receiving VFO's while the squelch
   is open (B / C in the 2/3-VFO views), else the selected VFO's channel */
static u32 meter_hz(void){ return S->rx && S->tn_on && S->tn_hz ? S->tn_hz : S->ctx ? chan_hz(S->ctx) : 0; }
static void draw_meter(void){
  const int by0 = 1, by1 = 5;
  u32 hz = meter_hz();
  s32 s9 = s9_dbm(hz), d = S->tx ? -200 : S->dbm;
  int x = d <= -200 ? 0 : meter_x(d, s9, MB_W), x9 = meter_x(s9, s9, MB_W);
  int multi = S->layout >= 2 || S->theme;          /* D019: themed 1-VFO strip dark like 2/3 VFOs (HA1UV) */
  u32 bg = multi ? 0xFFFFFFFFu : 0xFF0000FFu, fg = multi ? 0xFF000000u : 0xFFFFFFFFu;
  u32 em = th_empty(bg, fg, multi ? 0xFFB4C8E6u : 0xFF5A8CF0u);
  fill(TBG(bg), 0, 0, 159, 15);                    /* M11: themed as the card behind it */
  if (S->tx){ draw_tx(bg, fg, em); S->shown = -200; return; }
  fill(em, MB_X, by0, MB_X + MB_W - 1, by1);
  if (x > 0){ fill(C_SM, MB_X, by0, MB_X + (x < x9 ? x : x9) - 1, by1); if (x > x9) fill(C_SOVER, MB_X + x9, by0, MB_X + x - 1, by1); }
  GUI_SetFont(&FONT6); GUI_SetTextMode(2);
  char b[12];
  static const s8 tk[] = { 1, 3, 5, 7, 9 };
  for (int i = 0; i < 5; i++){
    int tx = MB_X + meter_x(s9 - (9 - tk[i]) * 6, s9, MB_W);
    fill(fg, tx, by1 + 1, tx, by1 + 1);
    b[0] = '0' + tk[i]; b[1] = 0; GUI_SetColor(fg); text(b, tx - 4, 8, tx + 4, 15, 2);
  }
  int t20 = MB_X + meter_x(s9 + 20, s9, MB_W), t40 = MB_X + meter_x(s9 + 40, s9, MB_W) - 1;
  fill(fg, t20, by1 + 1, t20, by1 + 1); fill(fg, t40, by1 + 1, t40, by1 + 1);
  /* 6 px font: "+20" (18 px) centred on its tick, "+40" ending at the bar's end, as HA1G draws them */
  GUI_SetColor(fg); text("+20", t20 - 9, 8, t20 + 9, 15, 2); text("+40", t40 - 18, 8, t40 + 1, 15, 1);
  b[0] = vfo_letter(); b[1] = 0; text(b, 123, 0, 129, 8, 0);                    /* VFO letter after the bar */
  meter_label(d, s9, b); text(b, 131, 0, 160, 8, 1);                             /* GUI_TA_RIGHT; D022: the last glyph's blank column off screen, 3 px after the VFO letter */
  /* D032: the single view's tone tag moved from here (over the scale labels) to the card's top row, as on the HA1UV */
  if (S->rx){                                                                     /* D013: green RX badge + VFO */
    int bx = t40 + 3; if (bx < 134) bx = 134;
    fill(C_RXB, bx, 8, 159, 15); GUI_SetColor(0xFFFFFFFFu);
    b[0] = 'R'; b[1] = 'X'; b[2] = vfo_letter(); b[3] = 0; text(b, bx, 8, 159, 15, 2);
  }
  S->shown = (s16)d;
}

/* ---------------- scope and waterfall ---------------- */
static const u32 WF_PAL[3][8] = {
  { 0xFF000000u, 0xFF001E8Cu, 0xFF005ADCu, 0xFF00BEE6u, 0xFF78E678u, 0xFFFAE600u, 0xFFFF8C00u, 0xFFFF1E00u },
  { 0xFF000000u, 0xFF000E3Cu, 0xFF00286Eu, 0xFF005F78u, 0xFF37783Cu, 0xFF8C7D00u, 0xFF965000u, 0xFF961400u },   /* Dark (HA1G D020) */
  { 0xFF080804u, 0xFF1C220Eu, 0xFF2E4616u, 0xFF506E1Eu, 0xFF829628u, 0xFFBEAA32u, 0xFFDC9628u, 0xFFEBD78Cu } }; /* Tactical: olive to amber */

/* bar height 0..h for dBm d */
int scope_h(s32 d, int h){
  s32 lo = CFG.floor_dbm, hi = CFG.top_dbm; if (hi <= lo) hi = lo + 1;
  if (d <= -200) return 0; if (d <= lo) return 1; if (d >= hi) return h;
  int v = (int)((d - lo) * h / (hi - lo)); return v < 1 ? 1 : v;
}

static char *mhz5(u32 f, char *p){      /* D016: 145.5125, 4 decimals like the main screen (D013 had 5) */
  p = utoa_(f / 1000000, p); *p++ = '.'; u32 r = (f / 100) % 10000;
  for (u32 d = 1000; d; d /= 10) *p++ = (char)('0' + (r / d) % 10);
  *p = 0; return p;
}

/* lite: the bars page, HA1G colours (white page, light grey empty bars, dark blue bars, cyan centre, no marker);
   otherwise the waterfall page's (dark, marker in yellow) */
#define C_LBAR   0xFF1E3C8Cu
#define C_LCBAR  0xFF00B2EDu
#define C_LEMPTY 0xFFE8E8E8u
/* D053: common/wfmark.c, the waterfall page's centre bar and hand (marker) bar in the scope strip (shared with
   HA1G/HA1UV D063). A marker moved by hand counts CFG.mk_sweeps sweeps in mkhold (mk_move notes the time in
   hand_t); MK_PEAK is a peak lock */
#define MK_PEAK 0xff
static u32 now_ms(void);
#define MK_BY_HAND() (S->mkhold && S->mkhold != MK_PEAK)
#define MK_HAND_T()  (S->hand_t)
#include "../common/wfmark.c"

static void draw_bars(int y0, int H, int lite){
  int h = npts(), n = 2 * h + 1, bw = 160 / n, x0 = (160 - bw * n) / 2;
  for (int i = 0; i < n; i++){
    int x = x0 + i * bw, bh = scope_h(S->bar[i], H);
    u32 c = lite ? (i == h ? C_LCBAR : C_LBAR) : (i == S->mk) ? C_MK : (i == h ? C_CBAR : C_BAR);
    u32 e = lite ? th_empty(0xFFFFFFFFu, 0xFF000000u, C_LEMPTY) : TRAW(C_EMPTY);
    if (!lite && wf_marked(i, h)){                 /* D053: waterfall strip: centre / hand bar, the column seen through glass */
      e = wf_glass(e); c = wf_glass(c);
      fill(wf_glass(TRAW(C_BG)), x + bw - 1, y0, x + bw - 1, y0 + H - 1);
    }
    fill(e, x, y0, x + bw - 2, y0 + H - 1 - bh);
    if (bh) fill(c, x, y0 + H - bh, x + bw - 2, y0 + H - 1);
  }
}

static void draw_scope(void){
  int h = npts(), n = 2 * h + 1, bw = 160 / n, x0 = (160 - bw * n) / 2;
  char b[16], *p; u32 sp = (u32)h * step() / 100;      /* 0.1 kHz: 18 x 6.25 kHz = 112.5 */
  GUI_SetFont(&FONT6); GUI_SetTextMode(2);
  if (S->mode != 1){
    /* bars page, as HA1G: dialog rows 82..111 over the Menu/Exit row, bars 0..20, then "-112.5k  146.580  +112.5k"
       in black under them */
    /* D018: bars 0..19, text rows 21..28 with a 2 px side and 1 px bottom margin, centre with 4 decimals */
    fill(TBG(0xFFFFFFFFu), 0, 0, 159, 29); draw_bars(0, 20, 1);
    GUI_SetColor(0xFF000000u);
    b[0] = '-'; p = utoa_(sp / 10, b + 1); if (sp % 10){ *p++ = '.'; *p++ = (char)('0' + sp % 10); } *p++ = 'k'; *p = 0;
    text(b, 2, 21, 50, 28, 0); b[0] = '+'; text(b, 109, 21, 157, 28, 1);
    if (S->center){ mhz5(S->center, b); text(b, 50, 21, 109, 28, 2); }
    return;
  }
  /* D013 waterfall page, as Tempest v1.1.0: one 10 px info line (tuned frequency left in cyan, marker
     frequency right in white, 5 decimals), bars at rows 10..25 with the red marker triangle, then 70 history
     rows at 26..95 (newest on top). The whole page is cleared first (M09). */
  wf_marks_begin();                                /* D053: centre / hand bar in the scope strip (core wfmark.c) */
  fill(TRAW(C_BG), 0, 0, 159, 95);                 /* M11: the waterfall page stays dark in every theme */
  fill(TBG(0xFF0000FFu), 0, 0, 159, 9);
  if (S->center){ GUI_SetColor(0xFF78E1FFu); mhz5(S->center, b); text(b, 1, 1, 70, 9, 0); }
  if (S->center && S->mk < n){ GUI_SetColor(C_FG); mhz5(S->center + (u32)(((s32)S->mk - h) * (s32)step()), b); text(b, 89, 1, 158, 9, 1); }
  if (!S->tx && tone_label(b)){ int y = tone_warn(); fill(TRAW(y ? C_AMB : 0xFF00A000u), 53, 0, 106, 9);
    GUI_SetColor(y ? 0xFF000000u : 0xFFFFFFFFu); text(b, 53, 1, 106, 9, 2); }   /* D015 tone tag between the frequencies */
  draw_bars(10, 16, 0);
  if (S->mk < n) for (int t = 0; t < 3; t++){ int mx = x0 + S->mk * bw + bw / 2; fill(C_TRI, mx - 2 + t, 10 + t, mx + 2 - t, 10 + t); }   /* red marker triangle */
  for (int r = 0; r < WF_ROWS; r++){
    int k = (int)S->wfhead - r; if (k < 0) k += WF_ROWS;
    const u8 *row = WF + k * NMAX;
    int y = 26 + r, i = 0;
    while (i < n){
      int j = i; while (j + 1 < n && row[j + 1] == row[i]) j++;
      if (row[i]) fill(TRAW(WF_PAL[S->theme < 3 ? S->theme : 0][row[i] & 7]), x0 + i * bw, y, x0 + j * bw + bw - 1, y);
      i = j + 1;
    }
  }
}

/* common/sweep.c: sweep points, waterfall rows, marker lock, recentring (shared with HA1G/HA1UV) */
#define SW_BAR S->bar
#define SW_CENTER S->center
#define SW_HALF CFG.half
#define SW_STEP() step()
#define SW_READ() meter_dbm(bk_read(0x67), S->home)
#define WF_ACTIVE 1
#define WF_DB (CFG.wf_db ? (s32)CFG.wf_db : 3)
/* D046: a peak lock is timed in RTOS ms like HA1 D060/D061 (was 5 sweeps from the lock, not renewed): renewed every
   sweep its bar is still a strong peak, released 7.5 s after the last such sweep, about 6 s after the key-up ends
   (see scope.c MK_HOLD_MS). mkhold MK_PEAK = peak lock; a marker moved by hand (mk_move) still counts
   CFG.mk_sweeps sweeps in mkhold, as before. */
#define MK_HOLD_MS 7500u
static int mk_holding(void){
  if (!S->mkhold) return 0;
  if (S->mkhold != MK_PEAK){ S->mkhold--; return 1; }
  if ((s32)(now_ms() - S->mk_until) >= 0){ S->mkhold = 0; return 0; }
  return 1;
}
#define MK_HOLDING() mk_holding()
#define MK_HOLD (S->mk_until = now_ms() + MK_HOLD_MS, MK_PEAK)
#define MK_RENEW() do{ if (S->mkhold == MK_PEAK) S->mk_until = now_ms() + MK_HOLD_MS; }while(0)
#define SW_SWEEP_DONE() (S->sweeps++)
#define SW_RECENTRE_EXTRA() (S->mkhold = 0, S->mklast = 0xff, S->mkman = 0, S->cal_pk = -200, S->cal_nf = 0)
#include "../common/sweep.c"

static void hop(void){
  sweep_points((S->mode == 1 && CFG.wf_pts != 0) ? CFG.wf_pts : CFG.pts);
  delay_us(CFG.settle_us);
  S->sdirty = 1;
}

static void cb_win(wmmsg_t *m){
  if (m->MsgId == 0x0f){ if (m->hWin == S->hw) draw_meter(); else if (m->hWin == S->hs) draw_scope(); return; }   /* WM_PAINT */
  if (m->MsgId == 0x0b){ if (m->hWin == S->hw) S->hw = 0; if (m->hWin == S->hs) S->hs = 0; }                    /* WM_DELETE */
  WM_DefaultProc(m);
}

/* scope on/off kept across power-off in settings byte 0x49 bit 7 (HA1G D-series scope_on = 2) */
static void scope_load(void){
  if (S->persist_ok || CFG.mode0 != 3) return;
  u8 *st = settings(); if (!st) return;
  S->mode = (st[0x49] & 0x80) ? 0 : 2; S->persist_ok = 1;
}
static void scope_save(void){
  if (CFG.mode0 != 3) return;
  u8 *st = settings(); if (!st) return;
  u8 v = S->mode == 2 ? (st[0x49] & 0x7f) : (st[0x49] | 0x80);
  if (v == st[0x49]) return;
  st[0x49] = v; EE_WRITE(0x9c + 0x49, 1, st + 0x49, 1);
}

/* (re)create the scope window for the current mode */
static void scope_show(void){
  if (S->hs){ WM_DeleteWin(S->hs); S->hs = 0; }
  if (!S->hdlg || !S->hw) return;                  /* main screen not shown */
  /* bars, every layout (M09, as HA1G): rows 82..111 at the bottom, over the Menu/Exit row (the Menu and Exit keys
     right below are labelled the same). With 2/3 VFOs the cards are the compact 33 / 22 px ones in rows 16..81
     while the scope is on (tpl_hook) */
  if (S->mode == 0) S->hs = WM_CreateChild(0, 82, 160, 30, S->hdlg, 2, (void *)cb_win, 0);    /* WM_CF_SHOW */
  else if (S->mode == 1) S->hs = WM_CreateChild(0, 16, 160, 96, S->hdlg, 2, (void *)cb_win, 0);   /* to the bottom, over Menu/Exit */
  S->quiet = 0; S->sdirty = 1;
}


/* ---- D030: Tempest boot logo (HA1UV design E) ----
   The stock power-on module 0x080491a8 draws the boot picture (160 x 128 RGB565 at flash 0x080f6000, the CPS
   "User picture") with 0x08015a24, called at 0x080492dc; build_d030.py points that call here. Drawn with stock
   emWin calls only: black / navy rows, the spectrum bars, a damped sine, the TEMPEST block wordmark, and the
   build and stock version in the 6 px font (FONT8 is 8 px a character, 200 px for this line). The picture area
   in flash is left alone (a CPS picture upload still works, it is just not shown).
   Boot screen: a picture the user uploaded is shown again as stock does (0x08015a24); the Tempest logo
   when the area is erased (all 0xFF) or still holds the factory picture (the Retevis / Ailunce logo, found by its
   FNV-1a checksum over the 10240 words; dump of the test unit 2026-12-12). The CPS writes the picture at
   0x080f6000 + offset (0x080306dc, 2 KB page read-modify-write), above the whole Tempest image (build_ha2.py checks
   the image end). */
#include "logo_data.h"
#define LCD_Flush FN(0x080253fc, void(*)(void))     /* stock: send the changed framebuffer rows to the LCD */
#define BOOT_PIC  FN(0x08015a24, void(*)(void))     /* stock: draw the 160 x 128 picture at 0x080f6000 */
#define PIC_W ((const u32 *)0x080f6000)             /* 160 * 128 * 2 bytes = 0xa000, up to the 1 MB flash end */
#define PIC_FACTORY 0x51607c33u                     /* FNV-1a 32 of the factory picture (sha256 1c67ab2f...41ee) */
static int pic_user(void){                          /* 1: a picture the user uploaded */
  u32 h = 2166136261u, all = 0xFFFFFFFFu;
  for (int i = 0; i < 0xa000 / 4; i++){ u32 w = PIC_W[i]; all &= w; h = (h ^ w) * 16777619u; }
  return all != 0xFFFFFFFFu && h != PIC_FACTORY;
}
#define LG_TEAL  0x00B8A8u
#define LG_ROYAL 0x2448DCu
#define LG_AQUA  0x60F0DCu
#define LG_GREY  0x788CA0u
#define LG_NAVY  0x000C30u
__attribute__((noinline)) static u32 lg_mix(u32 a, u32 b, int num, int den){
  u32 c = 0;
  for (int s = 0; s < 24; s += 8){ int x = (a >> s) & 255, y = (b >> s) & 255; c |= (u32)((x * den + (y - x) * num) / den) << s; }
  return c;
}
__attribute__((noinline)) static void lg_rect(u32 c, int x0, int y0, int x1, int y1){ GUI_SetColor(0xFF000000u | c); GUI_FillRect(x0, y0, x1, y1); }
void logo_draw(void){
  if (pic_user()){ BOOT_PIC(); return; }                            /* the user's picture, as stock */
  lg_rect(0, 0, 64, 159, 127);                                      /* black lower half */
  for (int y = 0; y < 64; y++) lg_rect(lg_mix(0, LG_NAVY, y, 63), 0, y, 159, y);   /* black -> navy */
  for (int i = 0; i < LG_NBAR; i++){                                 /* spectrum bars */
    int top = LG_BASE - LG_HS[i], d = i - LG_NBAR / 2, den = LG_BASE - top, xa = LG_BX0 + i * LG_BW;
    if (d < 0) d = -d;
    if (den < 1) den = 1;
    for (int y = top; y <= LG_BASE; y++)
      lg_rect(d ? lg_mix(LG_TEAL, LG_ROYAL, (y - top) * 29 + 8 * d * den, 145 * den) : LG_AQUA, xa, y, xa + LG_BW - 2, y);
  }
  int y = LG_SY0;                                                    /* damped sine, 2-bit deltas */
  for (int x = LG_SX0; x <= LG_SX1; x++){
    if (x > LG_SX0){ int k = x - LG_SX0 - 1; y += ((LG_SD[k >> 2] >> ((k & 3) * 2)) & 3) - 1; }
    lg_rect(LG_ROYAL, x, y, x, y);
  }
  for (int i = 0; i < LG_NRECT; i++) lg_rect(0xFFFFFFu, LG_WR[i][0], LG_WR[i][1], LG_WR[i][2], LG_WR[i][3]);   /* TEMPEST */
  const void *of = GUI_SetFont(&FONT6); int om = GUI_SetTextMode(2);
  GUI_SetColor(0xFF000000u | LG_GREY); text(LG_VER, 0, LG_VER_Y, 159, LG_VER_Y + 8, 2);
  GUI_SetTextMode(om); GUI_SetFont(of);
  LCD_Flush();
}

/* ---- RX / TX panel colours (HA1G D003 rx_panels / panel_paint / fill_hook / bg_hook, carried over) ----
   2- and 3-VFO screens: the panel of the VFO that is receiving turns green, the transmitting one red.
   Panel p shows VFO p (the stock fill 0x08049ae8 / 0x08047f60 indexes the VFO record by panel). The
   stock refresh repaints the panels in stock colours (0x080398d8 backgrounds, 0x080399b0 fill), so
   both calls are wrapped and the RX/TX panel is painted again right after. */
#define HDR_SetBk  FN(0x080239c2, void(*)(u32, u32))   /* header background, as 0x080398d8 uses it */
#define TXT_SetCol FN(0x0803eb0e, void(*)(u32, u32))   /* text colour, as 0x08049ae8 uses it (HA1G 0x48746) */
#define PANEL_BG   FN(0x080398d8, void(*)(u32, u32, u32))
#define PANEL_FILL FN(0x080399b0, void(*)(u32, u32, u32, u32, u32, u32))
#define C_PSEL 0xFF0000FFu                         /* stock: selected panel blue, white text */
#define C_RXP  0xFF00A000u
#define C_TXP  0xFFC80000u
static const u16 PANEL_TXT[3][13] = {              /* text widgets of panels A, B, C (templates 0x080a9b88 / 0x080a9f08) */
  { 0x822, 0x824, 0x842, 0x81e, 0x823, 0x845, 0x83c, 0x839, 0x815, 0x818, 0x81b, 0x80f, 0x83f },
  { 0x827, 0x82b, 0x843, 0x81f, 0x828, 0x846, 0x83d, 0x83a, 0x816, 0x819, 0x81c, 0x810, 0x840 },
  { 0x82c, 0x82e, 0x844, 0x820, 0x82d, 0x847, 0x83e, 0x83b, 0x817, 0x81a, 0x81d, 0x811, 0x841 },
};
static void panel_paint(u32 slot, int kind){       /* kind 0 stock colours, 1 green (RX), 2 red (TX) */
  if (!S->hdlg || slot >= S->layout || S->layout < 2) return;
  int sel = slot == SELSLOT;
  u32 bg = kind == 2 ? C_TXP : kind ? C_RXP : sel ? C_PSEL : 0xFFFFFFFFu;
  u32 fg = (kind || sel) ? 0xFFFFFFFFu : 0xFF000000u;
  u32 h = WM_GetDlgItem(S->hdlg, 0x85e + (int)slot); if (h) HDR_SetBk(h, bg);
  for (int g = 0; g < 13; g++){ u32 t = WM_GetDlgItem(S->hdlg, PANEL_TXT[slot][g]); if (t) TXT_SetCol(t, fg); }
}
static void rx_panels(void){
  u32 want = 0xff, col = 0;
  if (S->layout >= 2 && (S->tx || S->rx)){
    u32 v = S->txset ? S->txvfo : cur_vfo();       /* TX: the VFO the PTT keyed (M11: side keys), else the selected one */
    if (S->rx && !S->tx) for (u32 i = 0; i < S->layout && i < 3; i++) if (S->last && vfo_hz(RP, i) == S->last){ v = i; break; }
    if (v < S->layout){ want = v; col = S->tx ? 2 : 1; }
  }
  if (want == S->rxslot && col == S->hlcol) return;
  if (S->rxslot != 0xff && S->rxslot != want) panel_paint(S->rxslot, 0);
  if (want != 0xff) panel_paint(want, (int)col);
  S->rxslot = (u8)want; S->hlcol = (u8)col;
}
void bg_hook(u32 a, u32 b, u32 c){ PANEL_BG(a, b, c); st_init(); if (S->rxslot != 0xff) panel_paint(S->rxslot, S->hlcol ? S->hlcol : 1); }
/* D050: the 3-VFO cards in the HA1G / HA1UV fonts. The stock fill sets each card text's font and alignment on
   every refresh (FONT8, 8 px a character), so they are set again right after it: the small texts in FONTC (the
   HA1's small-font size), top-aligned so the template rect's y is the ink's top row; the channel frequency
   right-aligned (its widget ends where the HA1's frequency ends); the name / big frequency in 0x080d85d8 (the
   HA1's name font, the same glyphs), left in channel mode and centred in frequency mode as the stock does. */
#define TEXT_SetFont  FN(0x0803eab0, void(*)(u32, const void *))
#define TEXT_SetAlign FN(0x0803eae4, void(*)(u32, u32))
#define FONT_NAME ((const void *)0x080d85d8)
static void card_fonts(u32 hd){                   /* hd: the dialog the caller just filled (D052) */
  if (!S->hdlg || hd != S->hdlg) return;           /* D052: never the old dialog during a # view change */
  if (S->layout == 1 || S->layout == 2){           /* D093 (ha2-layout O6): zone name and S in the card font, centred in their row */
    static const u16 ZS[4] = { 0x842, 0x845, 0x843, 0x846 };
    for (u32 i = 0; i < 2u * S->layout; i++){
      u32 h = WM_GetDlgItem(S->hdlg, ZS[i]); if (!h) continue;
      TEXT_SetFont(h, &FONTC); TEXT_SetAlign(h, 0xc);   /* GUI_TA_LEFT | GUI_TA_VCENTER */
    }
    return;
  }
  if (S->layout != 3) return;
  u32 bt = S->mode == 2 ? 4 : 0;                   /* D051: scope off (full-height cards): bottom lines; compact: top */
  for (u32 p = 0; p < 3; p++){
    u32 fq = RP[0x11f + p * 5] != 0;               /* frequency mode (0 = channel mode), as the stock fill tests it */
    for (int g = 1; g < 13; g++){                  /* g 0: CH-n label, parked off screen */
      u32 h = WM_GetDlgItem(S->hdlg, PANEL_TXT[p][g]); if (!h) continue;
      /* D051: name, channel frequency and Tx bottom-aligned (GUI_TA_BOTTOM 4) in the full-height cards */
      if (g == 4){ TEXT_SetFont(h, FONT_NAME); TEXT_SetAlign(h, (fq ? 2 : 0) | bt); continue; }
      TEXT_SetFont(h, &FONTC); TEXT_SetAlign(h, g == 1 ? 1 | bt : g == 12 ? bt : 0);   /* g 1: frequency, right; g 12: Tx */
    }
  }
}
/* cards-rx-tx / cards-txlabel: port side of the TX tone tag (core tone.c txl_set, tag_update / tag_cb below). The card
   that transmits: the one card of the single view, or the red card (rx_panels: the VFO the PTT keyed). The tone: the
   TX tone of the record the radio context uses (ctx+0x1b6, as tx_pw / the stock TX set-up), byte 0x1b bits 7:6 type,
   low 4 bits + byte 0x1c value. TX tone tag: with reverse on (byte 0x1e bits 6:5 non-zero) the stock sends the RX
   tone, byte 0x18/0x19 (stock TX tone 0x08018f0c, as the TX frequency 0x0800f0c0), so the tag shows that one (as the
   HA1 does for TA/FR). */
static int txl_slot(void){
  if (!S->hdlg || !S->hw) return -1;
  if (S->layout == 1) return 0;
  return S->layout >= 2 && S->hlcol == 2 && S->rxslot < S->layout ? (int)S->rxslot : -1;
}
static int port_txl_tone(u32 *t, u32 *v){
  const u8 *ch = S->ctx ? (const u8 *)rd32(S->ctx + 0x1b6) : 0;
  if (!ch) return 0;
  u32 o = (ch[0x1e] & 0x60) ? 0x18 : 0x1b;
  *t = ch[o] >> 6; *v = ((ch[o] & 0xfu) << 8) | ch[o + 1]; return *t != 0;
}
void fill_hook(u32 a, u32 b, u32 c, u32 d, u32 e, u32 f){
  PANEL_FILL(a, b, c, d, e, f); st_init(); card_fonts(a); if (S->rxslot != 0xff) panel_paint(S->rxslot, S->hlcol ? S->hlcol : 1);
}

/* ---- 2/3-VFO cards: full height with the scope off (M09, HA1G D011/D014 tpl3_create) ----
   The stock main screen 0x080118c0 creates the 2- and 3-VFO dialogs from the templates 0x080a9b88 / 0x080a9f08
   (patched by build_m09.py to the compact cards, rows 16..81). build_m09.py also appends copies with full-height
   cards (rows 16..93) and puts their addresses in CFG.tpl2_full / tpl3_full; 0x08011934 and 0x08011950 call this
   instead of GUI_CreateDialogBox, which picks the full copy while the scope is off. */
#define GUI_CreateDialogBox FN(0x0801e0d4, u32(*)(const void *, int, void *, u32, int, int))   /* HA1G 0x40c70 */
#define GUI_EndDialog       FN(0x0801efd4, void(*)(u32, int))                                  /* HA1G 0x419f0 */
#define MainFrame           FN(0x080494fc, u32(*)(u32, u32, u32, u32))   /* HA1G 0x14fd8: (ctx, 0, 3, 0) creates the main screen */
#define MAIN_HDLG (*(volatile u32 *)0x20000294)    /* main dialog, cleared by DLG_MainCb on 0x400 (close) */
#define MAIN_CTX  (*(volatile u32 *)0x20000298)    /* ctx 0x08011974 keeps for the main screen */
/* read from flash at run time: build_m09.py fills them in after linking, so the compiler must not use the 0 initialiser */
static u32 tpl_full(int n){ const volatile u32 *c = &CFG.tpl2_full; return n == 32 ? c[0] : n == 46 ? c[1] : 0; }
/* D018 Soft Key Bar Hide (HA1UV D044, main screen only); D019: every main template goes through here (card joins): with the scope off, a RAM copy of the template is used
   with the Menu/Exit cells (0x861..0x863, dialog rows 94..111) moved 200 px down, off screen (stock code still
   finds and labels them), and everything in rows 16..93 stretched to rows 16..111. */
#define SKRAM ((u8 *)(ADDON_RAM + 0x1800))         /* up to 46 x 28 bytes */
static const void *sk_tpl(const void *tpl, int n){
  if (n < 2 || n > 46) return tpl;
  const u8 *t = (const u8 *)tpl;
  for (int i = 0; i < n * 28; i++) SKRAM[i] = t[i];
  if (S->sk_hide && S->mode == 2) for (int e = 1; e < n; e++){
    u8 *w = SKRAM + e * 28; u16 id = (u16)(w[8] | w[9] << 8); s16 *r = (s16 *)(w + 10);
    if (id >= 0x861 && id <= 0x863){ r[1] = (s16)(r[1] + 200); continue; }
    int y = r[1], b = r[1] + r[3];
    if (y >= 16) y = 16 + (y - 16) * 96 / 78;
    if (b >= 93 && b <= 95) b = 112; else   /* D028: card bottom line on row 127 again, as the HA1UV with Soft Key Bar Hide */ if (b > 16) b = 16 + (b - 16) * 96 / 78;
    if ((w[0] | w[1] << 8 | w[2] << 16 | (u32)w[3] << 24) == 0x080237a1u){ r[1] = (s16)y; r[3] = (s16)(b - y); }   /* card / panel: grow */
    else if (n == 18) r[1] = (s16)(r[1] >= 60 ? r[1] + 12 : r[1] >= 30 ? r[1] + 5 : r[1]);   /* r12: 1 VFO as the HA1 (sk_hide_tpl) */
    else if (n == 32){                             /* r12: 2 VFOs, 48-px cards with the HA1's rows (T2HID: top +2, name +14, bottom +35) */
      int c = (r[1] - 16) / 39, dy = r[1] - 16 - 39 * c;
      r[1] = (s16)(16 + 48 * c + (dy >= 28 ? 35 : dy >= 10 ? 14 : 2));
    }
    else r[1] = (s16)y;                            /* text: move with its card, same height */
  }
  /* D019 (HA1UV D048/D049): each card 1 px taller so the next card's top frame covers its bottom frame (one line
     between cards instead of two), and 1 px wider past both screen edges so the side frames fall off screen */
  for (int e = 1; e < n; e++){
    u8 *w = SKRAM + e * 28; u16 id = (u16)(w[8] | w[9] << 8); s16 *r = (s16 *)(w + 10);
    if (id < 0x85e || id > 0x860) continue;
    if (r[0] == 0 && r[2] == 160){ r[0] = -1; r[2] = 162; }
    /* D021: also onto the soft key bar's top line (dual/triple had two lines, y109 + y110) */
    for (int f = 1; f < n; f++){ u8 *q = SKRAM + f * 28; u16 qd = (u16)(q[8] | q[9] << 8); s16 *k = (s16 *)(q + 10);
      if (qd >= 0x85e && qd <= 0x861 && qd != id && k[1] == r[1] + r[3]){ r[3]++; break; } }
    /* D021 (HA1UV): one VFO, the card's top line at y32 under the meter strip (it was under the strip, at y16) */
    if (n == 18 && id == 0x85e && r[1] == 0 && r[3] > 32){ r[1] = 16; r[3] = (s16)(r[3] - 16); }
  }
  /* D021: the soft key bar's left line off screen (x0); the dividers between the keys stay */
  for (int e = 1; e < n; e++){
    u8 *w = SKRAM + e * 28; u16 id = (u16)(w[8] | w[9] << 8); s16 *r = (s16 *)(w + 10);
    if (id == 0x861 && r[0] == 0){ r[0] = -1; r[2]++; }
  }
  return SKRAM;
}
/* D021 (HA1UV): with a theme on, every other stock dialog (menus, lists, settings pages; build_d021.py points all
   the other GUI_CreateDialogBox calls here) is made from a RAM copy whose full-width widgets reach 1 px past both
   screen edges, so their side frame lines fall off screen: only the horizontal lines stay, as on the HA1UV.
   emWin creates every child inside GUI_CreateDialogBox, so the copy is free again when it returns. */
#define DLGRAM ((u8 *)(ADDON_RAM + 0x2000))        /* up to 64 x 28 bytes */
#define DLG_WINDOW 0x08062b29u
#define DLGBUSY (*(volatile u32 *)(ADDON_RAM + 0x1ffc))
/* D026 (HA1UV): with Soft Key Bar = Hide the menus, lists and settings pages lose their soft key bar too: the
   HEADER (create 0x080237a1) at rows 110..127 across the screen goes 200 px down, off screen (stock code still finds
   and labels it, as sk_tpl on the main screen), the dialog window grows from 110 to 128 rows, and every widget
   that ended on the bar's top line (a list at rows 16..110) runs on to the bottom of the screen. */
#define DLG_HEADER 0x080237a1u
u32 dlgbox_hook(const void *tpl, int n, void *cb, u32 parent, int x0, int y0){
  st_init(); ts_load();
  if (!CFG.enable || (!S->theme && !S->sk_hide) || n < 2 || n > 64 || DLGBUSY == 0x4442) return GUI_CreateDialogBox(tpl, n, cb, parent, x0, y0);
  DLGBUSY = 0x4442;                                 /* a dialog made while this one is created (WM_CREATE) keeps its stock lines */
  const u8 *t = (const u8 *)tpl;
  for (int i = 0; i < n * 28; i++) DLGRAM[i] = t[i];
  if (S->sk_hide){
    s16 *r0 = (s16 *)(DLGRAM + 10); int bar = 0;
    for (int e = 1; e < n; e++){
      u8 *w = DLGRAM + e * 28; s16 *r = (s16 *)(w + 10);
      if ((w[0] | w[1] << 8 | w[2] << 16 | (u32)w[3] << 24) == DLG_HEADER && r[0] == 0 && r[1] == 110 && r[2] == 160 && r[3] == 18){
        r[1] = (s16)(r[1] + 200); bar = 1; }
    }
    if (r0[0] == 0 && r0[1] == 0 && r0[2] == 160 && (r0[3] == 110 || (bar && r0[3] == 128))){
      r0[3] = 128;
      for (int e = 1; e < n; e++){
        u8 *w = DLGRAM + e * 28; s16 *r = (s16 *)(w + 10); int b = r[1] + r[3];
        if (r[1] < 100 && b >= 109 && b <= 112) r[3] = (s16)(128 - r[1]);   /* D028: to row 127, bottom frame line shown, as the HA1UV */
      }
    }
  }
  if (S->theme) for (int e = 1; e < n; e++){
    u8 *w = DLGRAM + e * 28; s16 *r = (s16 *)(w + 10);
    if ((w[0] | w[1] << 8 | w[2] << 16 | (u32)w[3] << 24) == DLG_WINDOW) continue;
    if (r[0] == 0 && r[2] == 160){ r[0] = -1; r[2] = 162; }
  }
  u32 h = GUI_CreateDialogBox(DLGRAM, n, cb, parent, x0, y0);
  DLGBUSY = 0;
  return h;
}
/* D022: every HEADER_AddItem (0x08023584) call. A header that dlgbox_hook / sk_tpl moved to x -1 gets its first
   item 1 px wider, so the dividers stay where stock draws them (menu soft keys x80, main x50) and nothing shows
   at x159 (D021 moved them 1 px left and left a light column at the right end) */
#define HEADER_AddItem FN(0x08023584, void(*)(u32, int, const char *, int))
#define GUI_LockX      FN(0x0801f59c, void(*)(void))
#define GUI_UnlockX    FN(0x08020994, void(*)(void))
#define ARRAY_GetNum   FN(0x0801dd3e, u32(*)(u32))
void hdr_add(u32 h, int w, const char *s, int al){
  st_init();
  if (h && CFG.enable && S->theme){
    GUI_LockX();
    u8 *p = ALLOC_LockH(h);
    if (p && *(s16 *)p == -1 && ARRAY_GetNum(rd32(p + 0x4c)) == 0) w++;
    ALLOC_UnlockH(&p);
    GUI_UnlockX();
  }
  HEADER_AddItem(h, w, s, al);
}
/* D023 (HA1UV): the status bar battery % (vendor text widget 0x82b, text set at 0x0807bd1a / 0x0807bd62) drawn in a
   battery outline: the widget's callback is wrapped (WM_Obj +0x10), and after the stock paint the outline goes round
   it. D024: as the HA1UV draws it: the text colour (TEXT_SetTextColor 0x0803eb0e keeps it at obj +0x38), screen rows
   2 and 12 across the widget, a 2 px left side (rows 3-11), a 1 px right side, no tip */
#define TEXT_SetTextV FN(0x0803eade, void(*)(u32, const char *))
static void bat_volt(int xr, int y);   /* D046, below */
static void bat_cb(wmmsg_t *m){
  u32 cb = S->bat_cb;
  if (cb) ((void(*)(wmmsg_t *))cb)(m);
  if (m->MsgId != 0x0f || !CFG.enable) return;
  { u8 *st = settings(); if (st && st[0x71] != 2) S->bat_n = 0;      /* D047: Battery Display not Voltage (+0x71 2): no own text */
    if (st && st[0x71] != 1 && st[0x71] != 2) return; }               /* Icon (+0x71 0): stock paint only, no box   */
  u8 *p = ALLOC_LockH(m->hWin); rect_t r = *(rect_t *)p; u32 col = rd32(p + 0x38); ALLOC_UnlockH(&p);
  int w = r.x1 - r.x0, h = r.y1 - r.y0, t = 2 - r.y0, b = 12 - r.y0;
  if (t < 0) t = 0;
  if (b > h) b = h;
  if (w < 8 || b - t < 6) return;
  GUI_SetColor(col);
  GUI_FillRect(0, t, w, t); GUI_FillRect(0, b, w, b);
  int xr = w; if (r.x0 + xr > 159) xr = 159 - r.x0;   /* D025: the widget runs to x160, off the screen */
  GUI_FillRect(0, t + 1, S->bat_n ? 0 : 1, b - 1); GUI_FillRect(xr, t + 1, xr, b - 1);
  if (S->bat_n) bat_volt(xr, t + 2);
}
/* D046: Battery Display = Voltage. The stock 8 px "7.6V" is 22 px wide and ran into the 23 px box (laid out for the
   percent, photo 2026-12-08). The stock widget gets no text then, and bat_cb draws the voltage itself in a
   narrow 7 px high face (the 6 px font's digits and V, 5 px wide, a 1 px point, 1 px apart: "7.6V" is 19 px), centred
   inside a box with a 1 px left side, in the widget's text colour (so it follows the theme as the box does).
   Percent text is untouched. */
static const u8 *const BAT_G[11] = {   /* the 6 px font's 0-9 and V, 5 px wide, top 7 rows (D052: no copy) */
  F6_30, F6_31, F6_32, F6_33, F6_34, F6_35, F6_36, F6_37, F6_38, F6_39, F6_56 };
static const u8 *bat_glyph(char c){ return c >= '0' && c <= '9' ? BAT_G[c - '0'] : (c == 'V' || c == 'v') ? BAT_G[10] : 0; }
static void bat_volt(int xr, int y){
  int tw = -1;
  for (int i = 0; i < S->bat_n; i++) tw += (S->bat_v[i] == '.' ? 1 : 5) + 1;
  int x = 1 + (xr - 1 - tw) / 2;
  for (int i = 0; i < S->bat_n; i++){
    char c = S->bat_v[i];
    if (c == '.'){ GUI_FillRect(x, y + 6, x, y + 6); x += 2; continue; }
    const u8 *g = bat_glyph(c);
    if (g) for (int row = 0; row < 7; row++){
      u8 m = g[row];
      for (int k = 0; k < 5; ){ if (!(m & (0x80 >> k))){ k++; continue; } int e = k; while (e + 1 < 5 && (m & (0x80 >> (e + 1)))) e++;
        GUI_FillRect(x + k, y + row, x + e, y + row); k = e + 1; }
    }
    x += 6;
  }
}
/* D047: the two stock call sites set the text: 0x0807bd1a percent ("%d%d%%", settings +0x71 = 1) -> bat_text,
   0x0807bd62 voltage ("%d.%dv", lower-case v, +0x71 = 2) -> bat_vtext. D046 looked for a text ending in "V", which
   the stock never makes, so on the radio the stock 8 px text stayed (the emulator test had fed "7.6V"). */
static void bat_set(u32 h, const char *s, int volt){
  st_init();
  int n = 0; while (n < 6 && s && s[n]) n++;
  volt = volt && CFG.enable && n >= 2 && n <= 5;      /* "7.6v" */
  if (h && CFG.enable){
    GUI_LockX();
    u8 *p = ALLOC_LockH(h);
    if (p){ u32 cb = rd32(p + 0x10); if (cb != (u32)bat_cb){ S->bat_cb = cb; wr32(p + 0x10, (u32)bat_cb); } }
    ALLOC_UnlockH(&p);
    GUI_UnlockX();
  }
  if (volt && h){
    int same = S->bat_n == n; for (int i = 0; i < n; i++){ if (S->bat_v[i] != s[i]) same = 0; S->bat_v[i] = s[i]; }
    S->bat_n = (u8)n;
    TEXT_SetTextV(h, "");
    if (!same) WM_Invalidate(h);
    return;
  }
  S->bat_n = 0;
  TEXT_SetTextV(h, s);
}
void bat_text(u32 h, const char *s){ bat_set(h, s, 0); }    /* percent site 0x0807bd1a */
void bat_vtext(u32 h, const char *s){ bat_set(h, s, 1); }   /* D047: voltage site 0x0807bd62 */
/* D022: the channel list's VFO rows show the stored record name ("VFOC" for the third VFO): shown as "VFO-C"
   like the HA1UV (bl 0x080293e4 at 0x080995b4, the name column of the list filler) */
#define LV_SetItemText FN(0x080293e4, void(*)(u32, int, int, const char *))
void lv_name(u32 h, int col, int row, const char *s){
  static const char *const VN[3] = { "VFO-A", "VFO-B", "VFO-C" };
  if (s && s[0] == 'V' && s[1] == 'F' && s[2] == 'O' && s[3] >= 'A' && s[3] <= 'C' && !s[4]) s = VN[s[3] - 'A'];
  LV_SetItemText(h, col, row, s);
}
u32 tpl_hook(const void *tpl, int n, void *cb, u32 parent, int x0, int y0){
  st_init(); scope_load(); ts_load();
  if (CFG.enable && S->mode == 2){
    u32 f = tpl_full(n); if (f) tpl = (const void *)f;
  }
  if (CFG.enable) tpl = sk_tpl(tpl, n);
  return GUI_CreateDialogBox(tpl, n, cb, parent, x0, y0);
}
/* the stock close (DLG_MainCb 0x400: GUI_EndDialog, main dialog = 0) and re-open (MainFrame event 3), HA1G D008 */
static void main_rebuild(void){
  u32 h = MAIN_HDLG, c = MAIN_CTX;
  if (!h || !c || (MAIN_LAYOUT < 2 && !S->sk_hide) || !S->hdlg || !S->hw) return;   /* D018: 1 VFO too while the bar is hidden */
  GUI_EndDialog(h, 0); MAIN_HDLG = 0;
  MainFrame(c, 0, 3, 0);
}

/* ---------------- D015: live CTCSS/DCS tone tag (HA1G D021/D038/D039) ----------------
   The BK4819 CTCSS/DCS scanner (REG_51 = 0x300, results REG_68 / REG_69+6A, read by the stock 0x08009fbc) is
   only used by the stock tone-scan tool. While the squelch is open on a channel without an RX tone (REG_51 bit
   15 clear), REG_51 goes to scan mode and the result is decoded; the old REG_51 is written back when the
   squelch closes. On a channel with an RX tone the scanner reports a tone near the channel's own; nothing in
   ~0.6 s -> scan mode, nothing in ~1.5 s -> "No tone". The RX tone is in the channel record (RP+0x1b6) byte 0x18
   bits 7:6 (0 none / 1 CTCSS / 2 DCS N / 3 DCS I), low 4 bits + byte 0x19 = 0.1 Hz or 9-bit DCS code (stock RX
   set-up 0x0803179c, same as HA1G). Green = the channel's RX tone (or no RX tone set), yellow = another tone or
   none. Never touched while transmitting: the stock TX set-up writes REG_51 itself. */
#define CX_RESULT FN(0x08009fbc, u32(*)(u32 *, u16 *))  /* 1 CTCSS (0.1 Hz), 2 DCS (23-bit word), 0 none (HA1G 0xb39e) */
#define DCS_INDEX FN(0x08014b14, u32(*)(u32, u32))      /* (word, 2 normal) -> table index or 0xff (HA1G 0x35488) */
#define DCS_WORD  FN(0x080677a8, u32(*)(u32, u32))      /* (9-bit code, inverted) -> 23-bit word (HA1G 0x97a2) */
#define CTCSS_TAB ((const u16 *)0x080afe60)            /* 50 standard tones, 0.1 Hz */
#define DCS_TAB   ((const u16 *)0x080afec4)            /* 105 codes */
#define RTOS_TICKS (*(volatile u32 *)0x20002d3c)        /* xTickCount (xTaskGetTickCount 0x080a8bbc) */
static u32 now_ms(void){ u32 hz = CFG.tick_hz ? CFG.tick_hz : 1000; return RTOS_TICKS * (1000u / (hz > 1000 ? 1000 : hz)); }
/* D033 event log (D032 HW: the selected receiving VFO showed no tag and the counters were reset by RX restarts):
   ring of 96 x 8 bytes at ADDON_RAM+0xC48 (free: waterfall ends at +0xC1E, Radio Setting names start at +0x1000),
   index of the next entry at +0xC40, entry count at +0xC44. Entry: u16 ms (low 16 bits), u8 event, u8 RX state
   (ctx[0xe]), u32 data. Read with one PEEK 0x2002CC40 len 0x308. */
#define LG_HEAD (*(volatile u32 *)(ADDON_RAM + 0xC40))
#define LG_CNT  (*(volatile u32 *)(ADDON_RAM + 0xC44))
#define LG_RING ((u8 *)(ADDON_RAM + 0xC48))
#define LG_N 96
static void lg(u32 ev, u32 d){
  u32 i = LG_HEAD; if (i >= LG_N) i = 0;
  u8 *e = LG_RING + i * 8; u32 t = now_ms();
  e[0] = (u8)t; e[1] = (u8)(t >> 8); e[2] = (u8)ev; e[3] = S->ctx ? S->ctx[0xe] : 0xff; wr32(e + 4, d);
  LG_HEAD = (i + 1) % LG_N; LG_CNT = LG_CNT + 1;
}
/* port side of common/tone.c */
#define TONE_LOG(ev, d) lg(ev, d)
#define TONE_LOG_TICK(ctx, rx) { u8 st_ = (ctx)[0xe]; if (st_ != S->lg_st){ S->lg_st = st_; lg(LG_STATE, st_); } \
    if (S->last != S->lg_last){ S->lg_last = S->last; if ((rx) || S->tn_on) lg(LG_FREQ, S->last); } }   /* D033/D034, not the idle watch hops */
#define TONE_DIAG(...) __VA_ARGS__
#define TONE_DIRTY() (S->dirty = 1, S->sdirty = 1)
#define PORT_TUNED S->last
static const u8 *port_tone_channel(u8 *ctx){ return (const u8 *)rd32(ctx + 0x1b6); }   /* RP+0x1b6, as the stock RX set-up 0x0803179c */
#include "../common/tone.c"

/* ---------------- D030: tone tag on the receiving card (HA1UV D031 tag_one / tag_cb, tone part) ----------------
   2- and 3-VFO views: the tag is a small child of the main dialog over the top row of the card that is receiving
   (rx_panels' slot), placed from the card's power widget 0x81b + slot (any card size: compact, full, Soft Key Bar
   Hide), at x92..145 as on the HA1UV. Made again only when the card changes; repainted when the text changes or
   the card turns green / back. Green card: white tag, green text; else green tag, white text; amber = not the
   channel's tone. Gone while transmitting. The single view keeps the tag in the meter strip (D015). */
static void tag_cb(wmmsg_t *m);
#define C_TAGG 0xFF087931u                       /* D033/D034: HA1UV tag green (8,121,49), RGB565 0x0BC6 (0xAARRGGBB as C_AMB) */
#define C_TAGW 0xFFEFF3FFu                       /* D033/D034: HA1UV tag text (239,243,255), RGB565 0xEF9F */
#define TAG_FONT ((const void *)0x080d69dc)      /* D032: stock 13 px font (= FONT13 below), as the HA1UV's FONT10 tag */
static u8 str_sig(const char *b, int x){ u32 h = 7u + (u32)x; while (*b) h = h * 31u + (u8)*b++; return (u8)((h ^ (h >> 8) ^ (h >> 16)) | 1); }
static void tag_drop(void){ if (S->hw_tag){ u32 h = S->hw_tag; S->hw_tag = 0; WM_DeleteWin(h); } S->tag_slot = 0xff; }
/* the tag's card colour: 1 green (receiving), 2 red (transmitting), 0 stock */
static int tag_green(void){ return S->rxslot == S->tag_slot && S->hlcol <= 2 ? S->hlcol : 0; }
/* cards-txlabel: while a card transmits with a TX tone (S->txl), the tag sits on that card and shows the tone sent
   ("CTC 100.0", "DCS 023N"), same window, place and font as the RX tag */
static int tag_text(char *b){ return S->txl ? tx_tone_label(b) : tone_label(b); }
static void tag_update(void){
  if (S->rx && S->rxslot != 0xff) S->tn_slot = S->rxslot;
  u8 slot = S->txl ? (u8)(S->txl - 1) : S->tn_slot;
  char b[16]; u8 sig = tag_text(b) ? str_sig(b, S->txl ? 3 : tone_warn()) : 0;
  if (S->layout == 1) slot = 0;                    /* D032: the single view too, on its one card (HA1UV) */
  if (!S->hdlg || !S->hw || S->layout < 1 || (S->tx && !S->txl) || !sig || slot >= S->layout || (S->hs && S->mode == 1)) slot = 0xff;   /* not over the waterfall (it has its own tag) */
  if (slot == 0xff){ if (S->hw_tag) tag_drop(); S->tag_sig = 0; return; }
  if (!S->hw_tag || S->tag_slot != slot){
    tag_drop();
    u32 hw = WM_GetDlgItem(S->hdlg, 0x81b + slot); s16 rw[4], rd[4];
    if (!hw || !win_rect(hw, rw) || !win_rect(S->hdlg, rd)) return;
    int y = rw[1] - rd[1], h = rw[3] - rw[1] + 1;
    if (h > 16){ y += h - 16; h = 16; }
    if (h < 8 || y < 0) return;
    int x = 92;                                   /* r12: single view x92..145 as the HA1UV, its "L" now at x146 as the HA1 (D032 had x96, "L" at x151) */
    /* cards-txlabel: 3 VFOs 55 px (x92..146, 1 px before the "L" at x148; the "S" left of it ends at x90), see tag_cb */
    S->hw_tag = WM_CreateChild(x, y, S->layout == 3 ? 55 : 54, h, S->hdlg, 3, (void *)tag_cb, 0);   /* WM_CF_SHOW | WM_CF_HASTRANS */
    S->tag_slot = slot; S->tag_sig = sig; S->tag_pad = (u8)tag_green(); return;
  }
  if (sig != S->tag_sig){ S->tag_sig = sig; S->tag_pad = (u8)tag_green(); WM_Invalidate(S->hw_tag); }
  else if ((u8)tag_green() != S->tag_pad){ S->tag_pad = (u8)tag_green(); WM_Invalidate(S->hw_tag); }
}
static void tag_cb(wmmsg_t *m){
  if (m->MsgId == 0x0f && m->hWin == S->hw_tag){
    char b[16]; if (!tag_text(b)) return;
    s16 r[4]; if (!win_rect(m->hWin, r)) return;
    int w = r[2] - r[0], h = r[3] - r[1];
    int g = tag_green();
    u32 bg = g == 1 ? C_TAGW : C_TAGG, fg = g == 1 ? C_TAGG : C_TAGW;   /* D033: the HA1UV's tag colours (screen (8,121,49) / (239,243,255)) */
    if (S->txl){ bg = g == 2 ? C_TAGW : C_TXP; fg = g == 2 ? C_TXP : C_TAGW; }   /* cards-txlabel: the RX rule in red (red card: white tag, red text) */
    else if (tone_warn()){ bg = C_AMB; fg = 0xFF000000u; }
    fill(TRAW(bg), 0, 0, w, h);
    GUI_SetFont(S->layout < 3 ? TAG_FONT : (const void *)&FONT6); GUI_SetTextMode(2); GUI_SetColor(TRAW(fg));   /* D032: 13 px stock font, 51 px for "CTC 141.3" */
    /* centred both ways. cards-txlabel: 3 VFOs, FONT6 "CTC 100.0" / "CTC 141.3" advance 54 px (ink 53, each glyph's
       blank column on its left) filled the old 54-px tag, so the first C sat on the tag's edge and read as "I". Now the
       tag is 55 px and the text rect starts 1 px in (x1..55): ink x1..53, 1 px of tag colour each side. */
    int t0 = S->layout == 3;
    text(b, t0, 0, w + t0, h, 2 | 0x0c);
    return;
  }
  if (m->MsgId == 0x0b && m->hWin == S->hw_tag) S->hw_tag = 0;   /* WM_DELETE (dialog closed) */
  WM_DefaultProc(m);
}

/* D019: a frequency that is another VFO's (the stock watch parked there) is never home, however long it stays:
   with 3 VFOs the watch dwells longer than settle_ticks and the scope followed B / C (HA1UV keeps the selected VFO) */
static int other_vfo(u32 f){
  u32 s = cur_vfo(), h = sel_hz();
  if (f == h) return 0;
  for (u32 v = 0; v < 3; v++) if (v != s && vfo_hz(RP, v) == f) return 1;
  return 0;
}
static void tempest_tick(u8 *ctx){
  st_init();
  if (!CFG.enable) return;
  S->ctx = ctx; S->tick++;
  ts_load(); th_install();                         /* M11: theme / side-key PTT settings, colour API */
  if (S->rebuild){ S->rebuild = 0; main_rebuild(); }
  if (S->hold) S->hold--;
  /* home = the frequency the receiver sits on for the selected VFO. With two or three VFOs the stock
     watch retunes between them: a retune to another VFO is "away" (no sweep, no hold), and coming
     back costs nothing. A new home (channel or frequency change) re-arms the hold. A frequency that
     isn't any VFO's, kept for settle_ticks, becomes home too (stock state we don't model). */
  if (S->last != S->cand){ S->cand = S->last; S->cand_t = 0; } else if (S->cand_t < 255) S->cand_t++;
  if (S->last && S->last != S->home && (S->last == sel_hz() || (S->cand_t >= CFG.settle_ticks && !other_vfo(S->last)))){
    S->home = S->last; S->hold = CFG.hold_ticks;
  }
  S->away = S->last && S->last != S->home;
  if (!S->hw && !S->hs){ S->quiet = 0; return; }   /* main screen not shown: no BK4819 access at all */
  u8 st = ctx[0xe];
  u8 tx = st == 1, rx = st >= 2;
  int spec = (ctx[0xb] & 0x80) != 0;               /* stock Spectrum running */
  if (tx != S->tx || rx != S->rx){ if (!tx) S->txset = 0; S->tx = tx; S->rx = rx; S->dbm = -200; S->dirty = 1; }
  if (!spec) tone_tick(ctx, tx, rx); else tn_restore();
  /* the meter reads the home channel on every tick. D016: only while the receiver sits on the selected VFO's
     frequency; with 2/3 VFOs the stock watch retunes to the others between ticks and the bar bounced between them */
  /* cards-rx-tx (2/3-VFO view, B or C receiving showed no S-bar): while the squelch is open the reading belongs to
     the VFO that receives (tone.c's tn_hz, where this RX started; A, B or C), and only to it: the stock watch still
     peeks at the other VFOs, those ticks are skipped. Idle: the selected VFO's frequency, as D016. */
  /* D072: every second tick only. HA1 runs its meter on odd ticks (the stock poll on even ones);
     HA2 polls on every tick, so a read per tick decayed and repainted twice as fast as the HA1's and flickered */
  if (S->hw && !tx && !spec && (S->tick & 1) && (rx && S->tn_on ? S->last == S->tn_hz : !S->away)){
    s32 d = meter_dbm(bk_read(0x67), meter_hz());
    S->dbm = meter_smooth(S->dbm, d);             /* fast attack, slow decay */
    if (S->dbm != S->shown) S->dirty = 1;
  }
  rx_panels();
  txl_set(S->tx ? txl_slot() : -1);                /* cards-rx-tx: TX tone on the transmitting card (core tone.c) */
  tag_update();                                    /* D030; cards-txlabel: shows the TX tone tag too */
  if (S->hs){
    /* M08: the stock watch (2/3 VFOs) parking on another VFO pauses the count instead of restarting it, so
       the sweep goes on as soon as the receiver is back home (HA1G dw_quiet 1); M07 needed quiet_ticks again
       after every visit, and the sweep nearly stopped with 3 VFOs */
    int busy = st != 0 || spec || SPK_OWNER || S->hold || !S->home;
    if (busy) S->quiet = 0; else if (!S->away && S->quiet < 255) S->quiet++;
    if (S->home && S->home != S->center) recentre(S->home);
    if (S->mode == 1) wf_tuned_tick();             /* D046: "tuned here" line shown / hidden (core wfmark.c) */
    if (!busy && !S->away && S->quiet > CFG.quiet_ticks) hop();
  }
  u32 rt = CFG.redraw ? CFG.redraw : 1;
  if ((S->tick % rt) == 0){
    if (S->dirty && S->hw && (S->tick % (2 * rt)) == 0){ S->dirty = 0; WM_Invalidate(S->hw); }   /* D072: meter every 2*rt ticks, as HA1 */
    if ((S->sdirty || S->wfnew) && S->hs){ S->sdirty = 0; S->wfnew = 0; WM_Invalidate(S->hs); }
  }
}

u32 poll_hook(void *ctx, void *a1, u32 a2){
  u32 v = RxPoll(ctx, a1, a2);
  tempest_tick((u8 *)ctx);
  return v;
}

/* replaces the call at 0x08060c2a: every standby key event still reaches the stock matcher.
   Events (as HA1G): 1 down, 2 long press, 3 short release, 4 release after a long press. */
static u32 tpl_full(int n);
static void scope_cycle(void);
static int kp_locked(void);                      /* common/keys.c (D040: settings +0x21 bit 0) */
static int long0_press(u32 key, u32 ev);
u32 key_hook(void *ctx, u32 key, u32 ev){
  u32 r = KeyMatch(ctx, key, ev);
  st_init();
  long0_press(key, ev);                            /* common/keys.c: long 0 cycles the scope (D040/D041 rules) */
  return r;
}
/* D041: long 0 also opened the stock Squelch window (D040 HW): after the standby matcher call (0x0802efe0, our
   key_hook) the number-key dispatcher sends key code 0x27 + digit | event << 8 to the screen (0x0802f02a).  Once
   key_hook used the press, that message and its release are dropped (long0 glue: the dispatcher returns 0).
   Same fix as HA1G/HA1UV D056 (core long0_eat). Returns 1 = drop. */
static void scope_cycle(void){
  {
    scope_load();
    u8 old = S->mode;
    S->mode = (u8)((S->mode + 1) % 3);             /* Bars -> Waterfall -> Off -> Bars */
    if (S->layout >= 2 && S->mode == 1) S->mode = 2;   /* D013: waterfall in the single-VFO view only (Bars -> Off) */
    scope_save();
    scope_show();
    /* 2/3 VFOs: the cards are full height with the scope off and compact with it on, so the main screen is
       made again (on the next tick, as HA1G D008 main_rebuild) when the scope turns off or back on */
    if ((S->layout >= 2 || S->sk_hide) && (old == 2) != (S->mode == 2) && tpl_full(32) && tpl_full(46)) S->rebuild = 1;
  }
}

/* ---- D014: "Scope/Waterfall" side-key function (HA1G Key Function Select id 40) ----
   SideKey Setting -> SK1/SK2/TK short/long press opens a function list (open 0x080100c0, list callback
   0x08087838, select handler 0x080459b4). Stock: 17 rows (16 when the item can't use Prog Ptt, 0x20001219 in
   0, 1, 2, 4), names 0x200010bc / 0x20001100, row -> id switch at 0x08045ac2, id -> row switch in the open.
   D014 inserts "Scope/Waterfall" (id 0x28) as row 16, before Prog Ptt (row 17). The side-key translator
   0x0803929c turns an id into a key code; for 0x28 it cycles the scope instead (Bars -> Waterfall -> Off). */
#define FN_ID       0x28
#define FN_NAMES    ((u32 *)(ADDON_RAM + 0x1300))  /* 18 English names */
#define FN_NAMES_CN ((u32 *)(ADDON_RAM + 0x1350))  /* 18 Chinese names */
#define FN_ENT      ((u32 *)(ADDON_RAM + 0x13a0))  /* 18 x 3 words, all 0 (as stock) */
#define FN_ROW   (*(volatile u16 *)0x200010b4)
#define FN_COUNT (*(volatile u8 *)0x200010ba)
#define FN_CUR   (*(volatile u8 *)0x20001218)     /* the item's function id (read by the open, saved by the select) */
/* glue after the open computed the row and count (0x080101fc) */
void fn_open(void){
  const u32 *n = (const u32 *)0x200010bc, *c = (const u32 *)0x20001100;
  for (int i = 0; i < 16; i++){ FN_NAMES[i] = n[i]; FN_NAMES_CN[i] = c[i]; }
  FN_NAMES[16] = FN_NAMES_CN[16] = (u32)"Scope/Waterfall";
  FN_NAMES[17] = n[16]; FN_NAMES_CN[17] = c[16];
  for (int i = 0; i < 54; i++) FN_ENT[i] = 0;
  u32 row = FN_ROW;
  if (FN_CUR == FN_ID) row = 16; else if (row >= 16) row = 17;
  FN_COUNT = (u8)(FN_COUNT + 1);
  if (row >= FN_COUNT) row = 0;
  FN_ROW = (u16)row;
}
/* glue at 0x08045ac2 (Menu in the function list): the row the stock switch should use, or 0xff = handled here */
u32 fn_sel(u32 row){
  if (row == 16){ FN_CUR = FN_ID; return 0xff; }
  return row == 17 ? 16 : row;
}
/* glue at the translator entry 0x0803929c: id 0x28 -> cycle the scope, no key code */
void fn_key(u8 *msg){
  st_init();
  u32 ev = msg[0xd];
  if (CFG.enable && S->hw && (ev == 2 || ev == 3)) scope_cycle();
}

void dlg_hook(wmmsg_t *m){
  DLG_MainCb(m);
  if (m->MsgId != 0x1d || !CFG.enable) return;                   /* WM_INIT_DIALOG */
  st_init();
  S->hw = 0; S->hs = 0; S->hspan = 0; S->hdlg = 0; S->rebuild = 0;
  S->layout = MAIN_LAYOUT;
  if (S->layout < 1 || S->layout > 3) return;
  /* every layout: the meter strip on dialog rows 0..15. build_m04.py moves the two- and three-VFO
     panels down into rows 16..93 (stock puts VFO A's name row at 0..15 there) */
  S->hdlg = m->hWin; S->rxslot = 0xff; S->txl = 0; S->hw_tag = 0; S->tag_slot = 0xff; S->tag_sig = 0;
  scope_load(); ts_load(); th_install();
  if (S->layout >= 2 && S->mode == 1) S->mode = 0;   /* D013: '#' from the waterfall to 2/3 VFOs shows the bars */
  card_fonts(m->hWin);   /* D051: DLG_MainCb filled the new cards (view change with #) before hdlg / layout / mode were set */
  S->hw = WM_CreateChild(0, 0, 160, 16, m->hWin, 2, (void *)cb_win, 0);                         /* WM_CF_SHOW */
  scope_show();
  S->dirty = 1; S->wfnew = 1;
}

/* ---- tunable marker (HA1G D010/D016/D017 wf_key, carried over) ----
   0x08049560 calls this instead of the stock main screen key handler 0x08049590 (HA1G 0x14bec). The
   message is the HA1G one: radio at msg+4, key code at msg+0xc, event at msg+0xd. HA2 key codes, read
   from the stock handler's switch: Menu 4, Up 8, Down 9, knob 10 (event 5 = up), i.e. HA1G's 7/8/9
   moved up by one. HA2 radio record (HA1G offsets in brackets): VFO mode rp[0x11f + v*5] (0xb4 + v*6,
   0 channel, 2 frequency), RX frequency rp + 0x13e + v*44 (0xd5 + v*40), current VFO = CUR_VFO(rp,0xff)[2]
   (0x08022460, HA1G 0x3525a).
   While the waterfall is shown: knob (frequency mode) and Up/Down move the marker, Menu tunes to it by
   stepping the VFO with the stock Up/Down handling until it is within half a step.
   M06: Menu is only taken when the marker was moved by hand and no other key was pressed since
   (S->mkman). M05 used 0x2000046d as HA1G's "frequency being typed" flag 0x1fff9855, but that mapping
   was wrong (0x2000046c is m_EditType, a different field), so Menu after keypad entry ran the tune
   instead of confirming the entry, and the radio restarted. Every other Menu now goes to stock. */
#define STBY_KEY FN(0x08049590, u32(*)(u32))
#define CUR_VFO  FN(0x08022460, u8*(*)(u8*, u32))
#define KEY_MENU 4
#define KEY_UP   8
#define KEY_DOWN 9
#define KEY_KNOB 10
static void mk_move(int d){
  int h = npts(), m = (int)S->mk + d;
  if (S->mk > 2 * h) m = h;
  if (m >= 0 && m <= 2 * h) S->mk = (u8)m;
  S->mkhold = (u8)(CFG.mk_sweeps ? CFG.mk_sweeps : 1); S->mkman = 1; S->sdirty = 1; S->hand_t = now_ms();   /* D053: hand bar */
}
u32 wf_key(u32 msg){
  st_init();
  volatile u16 *k = (volatile u16 *)(msg + 0xc); u32 c = *k & 0xff, ev = *k >> 8;
  if (!CFG.enable || !S->hs || S->mode != 1 || kp_locked() || (c != KEY_MENU && c != KEY_UP && c != KEY_DOWN && c != KEY_KNOB)){
    S->mkman = 0;                                  /* any other key (digits, *, #...): Menu is stock's again */
    return STBY_KEY(msg);
  }
  if (c == KEY_MENU && !S->mkman) return STBY_KEY(msg);           /* Menu confirms a typed frequency, opens the menu */
  u8 *rp = *(u8 **)(msg + 4);
  if (!rp) return STBY_KEY(msg);
  u32 v = CUR_VFO(rp, 0xff)[2]; if (v > 2) return STBY_KEY(msg);
  if (c == KEY_KNOB){
    if (rp[0x11f + v * 5] != 2) return STBY_KEY(msg);              /* channel mode: knob changes channels */
    mk_move(ev == 5 ? 1 : -1); return 0;
  }
  if (ev != 3) return 0;
  if (c != KEY_MENU){ mk_move(c == KEY_UP ? 1 : -1); return 0; }
  int h = npts();
  if (!S->center || S->mk > 2 * h || rp[0x11f + v * 5] != 2) return 0;   /* channel mode: no retune */
  u32 tgt = S->center + (u32)(((s32)S->mk - h) * (s32)step()), st = 0; u16 sv = *k;
  /* M05/M06 stepped the VFO with the stock Up/Down handling until it reached the marker: up to 40
     steps in one key event, and the radio restarted (most likely the watchdog: each stock step does
     a full retune and save). M07 takes at most 3 stock steps: one to learn the step size, then it
     moves the VFO record (RX and TX together, so the offset stays) to one step short of the marker,
     and one more stock step lands on it, so the stock code still does the retune, display and save.
     The record is only written when the channel object rp+0x1b6 is this VFO's record (+4), as the
     stock step 0x08061f3c reads it (RX at +0x10, TX at +0x14). */
  u8 *rec = rp + 0x12a + v * 44;
  for (u32 i = 0; i < 3; i++){
    u32 f = vfo_hz(rp, v); s32 d = (s32)(tgt - f); u32 ad = (u32)(d < 0 ? -d : d);
    if (!d || (st && ad * 2 <= st)) break;
    if (st && ad > st && (u8 *)rd32(rp + 0x1b6) == rec + 4){
      u32 near = d > 0 ? tgt - st : tgt + st; s32 delta = (s32)(near - f);
      wr32(rec + 0x14, near); wr32(rec + 0x18, rd32(rec + 0x18) + (u32)delta);
      f = near; d = (s32)(tgt - f);
    }
    *k = (u16)(0x300 | (d > 0 ? KEY_UP : KEY_DOWN)); STBY_KEY(msg);
    u32 g = vfo_hz(rp, v); if (g == f) break;
    st = g > f ? g - f : f - g;
  }
  *k = sv; S->mkhold = 0; S->mkman = 0;
  return 0;
}

/* ---- M11: side keys as PTT, by VFO view (HA1G D003 / D005 / D006, carried over) ----
   Radio Setting -> SideKey Setting -> 9 "Side Key PTT" On (M12; M11 had it as Radio Setting item 22): in the 2-VFO view SK1 transmits on VFO B (the second card), in the 3-VFO
   view SK1 on B and SK2 on C; the main PTT always transmits on VFO A (the top card). One VFO: side keys and PTT are
   stock. A side key that went down as PTT also sends its release as a PTT release, so changing the view while
   holding it cannot leave the radio in TX. Not in Emergency / Weather Alert (radio[0xc] 4 / 8, the stock rule).
   HA2 side-key translator 0x0803900c (HA1G 0x36760): raw event r4 ([1] key 0x13 top key, 0x14 SK1, 0x15 SK2;
   [4] u32 event 1 down, 2 long press, 3 short release, 4 release after long), msg r5 (+0xc = code | event << 8).
   Side keys send the stock "Prog PTT" key code, 0xe on the HA2 (side-key function 0x1f -> code 0xe in 0x0803929c;
   main PTT is 0xd, HA1G 0xc / 0xd), and the PTT handler 0x0802c694 (HA1G 0x38312) asks ptt_target() which VFO to
   key. Glue (build_m11.py): 0x08039050 in the translator (lock check result), 0x0802e9de in the key dispatcher
   0x0802e9bc (Key Lock Mode 2 / Weather Alert skip the translator), 0x0802c768 in the PTT handler.
   A card shows the VFO of the same index (the stock fill indexes the VFO record by panel). */
#define PTT_COUNT FN(0x080224e4, u32(*)(void))     /* stock: number of VFOs shown (byte 0x20002758) */
/* D038 (2026-12-06): side keys transmit only from the main screen. Not from a menu (the stock closes the main
   dialog, MAIN_HDLG 0, while a menu is up; main PTT there goes back to main without TX) or a Tempest option page, and
   not from the waterfall (it shows the selected VFO only; main PTT keys that VFO, stock single view). */
static int tx_main(void){
  if (!CFG.enable) return 1;
  u32 h = MAIN_HDLG;
  if (S->pg_hwin || !h || h != S->hdlg) return 0;
  return !(S->hs && S->mode == 1);
}
/* port side of common/keys.c */
static u8 *port_settings(void){ return settings(); }
static int port_on_main(void){ return S->hw != 0; }   /* the meter strip is up: main screen (D040: any scope mode) */
#define port_tx_main tx_main
static int port_side_view(u8 slot){ u32 n = MAIN_LAYOUT, c = PTT_COUNT(); return n >= 2 && n <= 3 && slot < n && slot < c; }
static u8 port_side_vfo(u8 slot){ return slot; }
static void port_key_load(void){ ts_load(); }
#define PORT_PROGPTT 0xe
#define PORT_DIGIT0_MSG 0x26
#include "../common/keys.c"
/* D014 (HA1G D025 pd_light): with the screen dark (radio[8] bit 7 clear) the Mmi task 0x0803ef54 uses a key's
   down only to light the screen and drops it (0x0803f2f2); the main PTT (0x12, 0x1d) is exempt because
   0x0803f1f0 lights the screen first ([radio+0xf9] vtable +0x10 (radio, level), level = settings[0x55] >> 4).
   Glue at 0x0803f2f2 asks this first: a side key about to key TX gets the main PTT's treatment, so the first
   press transmits and turns the screen on. 1 = lit, dispatch the key (0x0803f448); 0 = stock path. */
u32 side_dark(u8 *raw, u8 *r){
  st_init(); ts_load();
  if (!r || raw[0] != 1 || rd32(raw + 4) != 1) return 0;
  u8 slot = side_slot(raw[1]); if (!slot || !side_would(slot, r)) return 0;
  u8 *st = settings(); u32 vt = rd32(r + 0xf9); if (!st || !vt) return 0;
  u32 fn = rd32((const u8 *)vt + 0x10); if (!fn) return 0;
  ((void (*)(u8 *, u32))fn)(r, (u32)(st[0x55] >> 4));
  return 1;
}
/* code 0xd main PTT / 0xe Prog PTT, cur = the VFO stock would key -> the VFO to key */
u32 ptt_target(u32 code, u32 cur){
  st_init();
  u32 v = cur;
  if (code == 0xe){
    if (S->ptt_mine) v = S->ptt_vfo;
    else { u32 n = PTT_COUNT(); if (n > 1){ v = cur + 1; if (v >= n) v = 0; } }   /* stock Prog PTT: next VFO */
  } else if (code == 0xd && CFG.enable && S->ptt_on && MAIN_LAYOUT >= 2 && MAIN_LAYOUT <= 3 && PTT_COUNT() >= 2) v = 0;
  S->ptt_mine = 0;
  if (code == 0xd || code == 0xe){ S->txvfo = (u8)v; S->txset = 1; }
  return v;
}

/* ---- D024: PTT Delay (HA1G / HA1UV behaviour: SideKey Setting -> 11 PTT Delay, Off / 100..500 ms) ----
   The Mmi task 0x0803ef54 takes every message from its queue at 0x0803f14e (xQueueReceive(q, buf, 7)); that call
   goes through pd_recv. A PTT down (main PTT 0x12 / 0x1d, or a side key that would key TX as Side Key PTT) is held
   back for the delay: let go in time, the down and its release are both dropped; still held when the delay ends,
   the saved down is handed to the Mmi task and the rest of that press goes through as stock. Long-press events of
   a held-back key are dropped. Other messages pass. D037: stored in settings +0x6f (EEPROM 0x10b), the last
   byte of the CHIRP "rev_16" reserved run +0x64..+0x6f (00 in stock). D024-D035 used +0x4a, the stock power-on zone
   of VFO B (+0x24/+0x26 A, +0x4a/+0x4c B, +0x4e/+0x50 C; written by 0x0803072c, read at boot 0x0802bed0, both
   through add rX, settings, #off); D036 tried +0x80, inside the stock per-VFO table +0x76..+0x8d (0x08030a74).
   0..7 = the row, any other value reads as Off and is never written over (0xff, an erased byte, may be). */
#define xQueueReceive FN(0x080a85b0, u32(*)(u32, u8 *, u32))
#define PD_OFF 0x6f
static const u16 PD_MS[8] = { 0, 100, 150, 200, 250, 300, 400, 500 };
static u32 pd_code(void){ u8 *st = settings(); u8 v = st ? st[PD_OFF] : 0; return v < 8 ? v : 0; }
static void pd_write(u8 row){
  u8 *st = settings(); if (!st || row > 7) return;
  u8 v = st[PD_OFF]; if (v > 7 && v != 0xff) return;
  if (v != row){ st[PD_OFF] = row; EE_WRITE(0x9c + PD_OFF, 1, st + PD_OFF, 1); }
}
static int pd_is_ptt(u8 key){
  if (key == 0x12 || key == 0x1d) return 1;
  u8 slot = side_slot(key);
  return slot && side_would(slot, RP);
}
/* Is the key physically down right now? (HA1 D035, the HA1G's 0x1fff92f8.) The stock key decoder 0x080166d0 keeps
   its last scan of the special keys at 0x20002c41 + slot (1 = 0x13 top, 2 = 0x14 SK1, 3 = 0x15 SK2, 4 = 0x12 PTT;
   the key id while pressed, 0 when released; stored at 0x08016946). Needed because the key scan task holds back
   any main-PTT (0x12) event that comes within 31 scans (~0.53 s) of the one before and posts it only then
   (0x08026c2e..0x08026c9a): a quick flick's release reaches the Mmi queue ~0.5 s after its down, after the delay
   ended, and the held down was handed on and keyed TX until that late release came. 0x1d has no slot: as before. */
#define KEYSCAN ((volatile u8 *)0x20002c41)
/* Bluetooth PTT (earpiece, PTT ring, phone app: `+IM_*_PTT_KEYDOWN/UP`). The stock 0x08066f82 (run from 0x0802cdf4)
   posts key 0x12 when radio +0xa46 == 2 (ring), else 0x1d, through 0x0803cf88: event 1 twice for down, 4 for up.
   The key scan never sees these, so a ring down must not get the scan check. Its three post calls go through bt_post,
   which tags a 0x12 message in bytes 2..3 (stock leaves stack garbage there; the key scan's own messages, from its
   static buffers 0x200098e4 / 0x200098f0, always carry 0). pd_filter takes the tag off (0, as a key scan message)
   before anything else sees the message. 0x1d messages are posted untouched. */
#define MmiPost FN(0x0803cf88, u32(*)(u8 *))
#define BT_TAG0 0x54
#define BT_TAG1 0x42
u32 bt_post(u8 *m){
  if (m[0] == 1 && m[1] == 0x12){ m[2] = BT_TAG0; m[3] = BT_TAG1; }
  return MmiPost(m);
}
static int pd_down(u8 key){
  if (key < 0x12 || key > 0x15) return 1;
  return KEYSCAN[key == 0x12 ? 4 : key - 0x12] == key;
}
/* 1 = give m to the Mmi task, 0 = as a queue timeout (dropped or held back) */
static u32 pd_filter(u8 *m){
  if (m[0] != 1) return 1;
  u8 key = m[1]; u32 ev = rd32(m + 4), bt = 0;
  if (key == 0x12 && m[2] == BT_TAG0 && m[3] == BT_TAG1){ m[2] = m[3] = 0; bt = 1; }   /* a Bluetooth PTT event */
  if (S->pd_drop && key == S->pd_drop && !bt){
    if (ev != 1){ if (ev == 3 || ev == 4) S->pd_drop = 0; return 0; }   /* the late release of a dropped press */
    S->pd_drop = 0;                                   /* a new press (its release was lost): as any down */
  }
  if (S->pd_held && key == S->pd_key){
    if (ev == 1){ S->pd_bt |= bt; return 0; }         /* repeat down while held back (a Bluetooth one: no scan check) */
    if (ev == 2) return 0;                            /* long press while held back */
    S->pd_held = 0; return 0;                         /* let go in time: down and release both dropped */
  }
  if (S->pd_live && key == S->pd_live){
    if (ev == 3 || ev == 4) S->pd_live = 0;           /* the rest of a press that was let through */
    return 1;
  }
  if (ev != 1 || S->pd_held || !CFG.enable) return 1;
  u32 ms = PD_MS[pd_code()];
  if (!ms) return 1;
  ts_load();
  if (!pd_is_ptt(key)) return 1;
  for (int i = 0; i < 12; i++) S->pd_msg[i] = m[i];
  S->pd_key = key; S->pd_bt = (u8)bt; S->pd_t0 = now_ms(); S->pd_held = 1;
  return 0;
}
u32 pd_recv(u32 q, u8 *m, u32 t){
  st_init();
  if (S->pd_held){
    u32 ms = PD_MS[pd_code()];
    if (now_ms() - S->pd_t0 >= ms){
      if (xQueueReceive(q, m, 0) == 1 && (pd_filter(m) || !S->pd_held)) return S->pd_held ? 1 : 0;
      if (!S->pd_held) return 0;
      S->pd_held = 0;
      if (!S->pd_bt && !pd_down(S->pd_key)){ S->pd_drop = S->pd_key; return 0; }   /* let go already (release not seen yet): never TX */
      for (int i = 0; i < 12; i++) m[i] = S->pd_msg[i];
      S->pd_live = S->pd_key;
      return 1;
    }
    t = 1;                                            /* look again next tick */
  }
  if (xQueueReceive(q, m, t) != 1) return 0;
  return pd_filter(m);
}

/* ---- D024: Band C in Band Setting (Menu -> Band Setting, open 0x08011540, page 0x08086cb8, apply: setting 5
   handler 0x08046f40) ----
   settings +0x49: bits 4-6 = the VFOs shown (bit 4 A, 5 B, 6 C; the stock code counts them for the 1/2/3-VFO screen),
   bits 2-3 = the selected VFO (0 A, 1 B, 2 C). Stock has four rows: BandA (A, sel A), BandB (B, sel B),
   A & B (A+B, sel A), B & A (A+B, sel B). D024 has six: BandC (C, sel C) after BandB, A & B & C (all, sel A) last.
   The RADIO widget of the page (template 0x080ab8a0) gets 6 items, 15 px apart (build_d024.py). */
#define RADIO_SetText FN(0x08030f94, void(*)(u32, const char *, u32))
#define BAND_CUR (*(volatile u8 *)0x20000f9c)
#define BAND_VAL (*(volatile u8 *)0x20000f9d)
#define BAND_CNT (*(volatile u8 *)0x20000f9e)
static const char *const BAND_TXT[6] = { "BandA", "BandB", "BandC", "BandA & BandB", "BandB & BandA", "BandA & B & C" };
static const u8 BAND_MASK[6] = { 1, 2, 4, 3, 3, 7 }, BAND_SEL[6] = { 0, 1, 2, 0, 1, 0 };
/* 0x08011548: v = the CUR_VFO(0xff) record (v[0] = bits 4-6, v[2] = bits 2-3) -> page row and row count */
void band_init(const u8 *v){
  u8 m = v[0] & 7, s = v[2] & 3, r;
  for (r = 0; r < 6; r++) if (BAND_MASK[r] == m && (m != 3 || BAND_SEL[r] == (s == 1))) break;
  if (r == 6) r = m == 5 || m == 6 ? 5 : 0;           /* A+C / B+C (not in the list): show on A & B & C */
  BAND_VAL = m; BAND_CNT = 6; BAND_CUR = r;
}
/* 0x08086d68: the four RADIO_SetText calls of the page -> six rows */
void band_fill(u32 h){ for (u32 i = 0; i < 6; i++) RADIO_SetText(h, BAND_TXT[i], i); }
/* 0x08046f88: setting 5 with a page row (radio = the handler's r4, cur -> row) */
void band_apply(u8 *radio, const u8 *cur){
  u8 *st = (u8 *)rd32(radio + 0x2a), r = *cur;
  if (!st) return;
  if (r > 5) r = 0;                                   /* stock: any other row = BandA */
  st[0x49] = (u8)((st[0x49] & 0x83) | BAND_MASK[r] << 4 | BAND_SEL[r] << 2);
}

/* ---- Radio Setting -> 20 "Band Scope", 21 "Theme" (M10 / M11, HA1G D007/D012/D020 pages), and
   Radio Setting -> SideKey Setting -> 9 "Side Key PTT" (M12, HA1G D003: Key Function -> 4 Side Key PTT) ----
   The stock Radio Setting list (callback 0x080820b4, key handler 0x0804b834, module 0x0804b730) has 19 items:
   names at 0x200006bc, 12-byte entries {icon, ?, module} at 0x20000708. build_m12.py points the list fill and
   the key handler at copies here with two more items, and lets every 19 / 18 limit in them go to 21 / 20.
   SideKey Setting (module 0x08026aa0, list callback 0x080875f0, key handler 0x08045778) is built the same way: 8
   items (SK1 / SK2 / TK / DN / UP Long Press, SK1 / SK2 / TK Short Press), English names at 0x20001008, Chinese
   at 0x20001028, entries at 0x20001048, selection u16 0x20001004; build_m12.py moves them to copies with a 9th.
   A page is a module like the stock ones: (ctx, parent, ev, x). ev 1 opens it (parent = Radio Setting's module),
   3 re-opens it; any other call is a key, which Radio Setting passes on while its own list is closed. The page
   is one window of ours on the desktop (title, list, soft keys all painted here), not a stock dialog. */
#define RS_N 21
#define RS_NAMES ((u32 *)(ADDON_RAM + 0x1000))     /* 21 names */
#define RS_ENT   ((u32 *)(ADDON_RAM + 0x1060))     /* 21 x 3 words */
#define KF_N 11
#define KF_NAMES    ((u32 *)(ADDON_RAM + 0x1200))  /* SideKey Setting: 9 English names */
#define KF_NAMES_CN ((u32 *)(ADDON_RAM + 0x1240))  /* 9 Chinese names */
#define KF_ENT      ((u32 *)(ADDON_RAM + 0x1480))  /* 11 x 3 words (D024: moved, 11 items reach FN_NAMES at 0x1300) */
#define LV_SetFont  FN(0x080292cc, void(*)(u32, const void *))   /* the call rs_fill replaces (0x080821ca) */
#define WM_GetDesktop FN(0x080631f0, u32(*)(void))               /* HA1G 0x493a4 */
#define FONT16   ((const void *)0x080d165c)        /* stock title font (Radio Setting header) */
#define FONT13   ((const void *)0x080d69dc)        /* 13 px, 7 px a character */
#define FONT_SK  ((const void *)0x080d58a0)        /* stock soft key font */
typedef u32 (*mod_t)(u32, u32, u32, u32);
u32 bs_module(u32 ctx, u32 parent, u32 ev, u32 x);
u32 th_module(u32 ctx, u32 parent, u32 ev, u32 x);
u32 pp_module(u32 ctx, u32 parent, u32 ev, u32 x);
u32 sk_module(u32 ctx, u32 parent, u32 ev, u32 x);
u32 pd_module(u32 ctx, u32 parent, u32 ev, u32 x);
static void rs_add(int i, const char *name, mod_t m){ RS_NAMES[i] = (u32)name; RS_ENT[i * 3] = 0; RS_ENT[i * 3 + 1] = 0; RS_ENT[i * 3 + 2] = (u32)m | 1; }
void rs_fill(u32 h, const void *font){
  const u32 *n = (const u32 *)0x200006bc, *e = (const u32 *)0x20000708;
  for (int i = 0; i < 19; i++){ RS_NAMES[i] = n[i]; RS_ENT[i * 3] = e[i * 3]; RS_ENT[i * 3 + 1] = e[i * 3 + 1]; RS_ENT[i * 3 + 2] = e[i * 3 + 2]; }
  rs_add(19, "Band Scope", bs_module); rs_add(20, "Theme", th_module);
  LV_SetFont(h, font);
}
/* 0x080876de in the SideKey Setting list fill (the same list font call, just before the rows are added) */
void kf_fill(u32 h, const void *font){
  const u32 *n = (const u32 *)0x20001008, *c = (const u32 *)0x20001028, *e = (const u32 *)0x20001048;
  for (int i = 0; i < 8; i++){ KF_NAMES[i] = n[i]; KF_NAMES_CN[i] = c[i]; KF_ENT[i * 3] = e[i * 3]; KF_ENT[i * 3 + 1] = e[i * 3 + 1]; KF_ENT[i * 3 + 2] = e[i * 3 + 2]; }
  KF_NAMES[8] = KF_NAMES_CN[8] = (u32)"Side Key PTT"; KF_ENT[24] = 0; KF_ENT[25] = 0; KF_ENT[26] = (u32)pp_module | 1;
  KF_NAMES[9] = KF_NAMES_CN[9] = (u32)"Soft Key Bar"; KF_ENT[27] = 0; KF_ENT[28] = 0; KF_ENT[29] = (u32)sk_module | 1;   /* D018 */
  KF_NAMES[10] = KF_NAMES_CN[10] = (u32)"PTT Delay"; KF_ENT[30] = 0; KF_ENT[31] = 0; KF_ENT[32] = (u32)pd_module | 1;    /* D024 */
  LV_SetFont(h, font);
}

#define BS_N 6
static const char *const BS_TXT[BS_N] = { "Off", "+/-90 kHz", "+/-112.5 kHz", "+/-180 kHz", "+/-225 kHz", "+/-450 kHz" };
static const char *const BS_STEP[BS_N] = { "", "5 kHz", "6.25 kHz", "10 kHz", "12.5 kHz", "25 kHz" };   /* D022: as the HA1UV */
static const u8 BS_CODE[BS_N] = { 0, 1, 0, 2, 3, 4 };   /* list row -> span code (row 0 = scope off) */
static const char *const TH_TXT[3] = { "Stock", "Dark", "Tactical" };
static const char *const PP_TXT[2] = { "Off", "On" };
static const char *const SK_TXT[2] = { "Show", "Hide" };
static const char *const PD_TXT[8] = { "Off", "100 ms", "150 ms", "200 ms", "250 ms", "300 ms", "400 ms", "500 ms" };
static const char *const PG_TITLE[5] = { "Band Scope", "Theme", "Side Key PTT", "Soft Key Bar", "PTT Delay" };
static u8 pg_n(void){ return S->pg_which == 1 ? 3 : S->pg_which == 4 ? 8 : S->pg_which >= 2 ? 2 : BS_N; }
static const char *pg_txt(int i){ return S->pg_which == 1 ? TH_TXT[i] : S->pg_which == 2 ? PP_TXT[i] : S->pg_which == 3 ? SK_TXT[i] : S->pg_which == 4 ? PD_TXT[i] : BS_TXT[i]; }
static u8 bs_current(void){
  if (S->mode == 2) return 0;
  u32 c = span_code(); if (c > 4) c = 3;           /* unset: the CFG step (12.5 kHz) */
  for (u8 i = 1; i < BS_N; i++) if (BS_CODE[i] == c) return i;
  return 2;
}
static u8 pg_saved(void){ ts_load(); return S->pg_which == 1 ? S->theme : S->pg_which == 2 ? S->ptt_on : S->pg_which == 3 ? S->sk_hide : S->pg_which == 4 ? (u8)pd_code() : bs_current(); }
static void pg_apply(u8 row){
  if (row >= pg_n()) return;
  if (S->pg_which == 1){ ts_write(0x60, (u8)(row << 5)); S->theme = row; th_install(); return; }
  if (S->pg_which == 2){ ts_write(0x18, row ? 0x08 : 0); S->ptt_on = row != 0; S->ptt_key = 0; S->ptt_mine = 0; return; }
  if (S->pg_which == 3){ ts_write(0x80, row ? 0x80 : 0); S->sk_hide = row != 0; return; }   /* D018: the main screen is made new when it opens */
  if (S->pg_which == 4){ pd_write(row); S->pd_held = 0; S->pd_live = 0; S->pd_drop = 0; return; }   /* D024 */
  scope_load();
  if (row == 0){ S->mode = 2; scope_save(); return; }
  ts_write(7, BS_CODE[row]);
  S->center = 0;                                   /* the next tick starts the scope again on the new grid */
  if (S->mode == 2){ S->mode = 0; scope_save(); }
}
static const u8 TICK[6] = { 0x40, 0x60, 0x31, 0x1b, 0x0e, 0x04 };   /* 7x6 tick, bit 0 = left column */
#define PG_ROW0 19
#define PG_PITCH 15
#define BS_ROW0 31                                 /* D022: Band Scope page, under the Span / Step header row */
#define BS_PITCH 13
static void pg_paint(void){
  /* D025 (HA1UV): title bar rows 1-16 framed by black lines at rows 0 and 17 and column 159 */
  fill(TBG(0xFF0000FFu), 0, 1, 158, 16);           /* title bar (M11: themed as a background) */
  fill(0xFF000000u, 0, 0, 159, 0); fill(0xFF000000u, 0, 17, 159, 17); fill(0xFF000000u, 159, 1, 159, 16);
  /* D026: Band Scope and Theme 1 px left, as the HA1UV centres them (D025 HW: 1 px right of the HA1UV) */
  int tx = S->pg_which <= 1 ? -1 : 0, hide = S->sk_hide, yb = hide ? 127 : 109;
  GUI_SetTextMode(2); GUI_SetFont(FONT16); GUI_SetColor(0xFFFFFFFFu); text(PG_TITLE[S->pg_which < 5 ? S->pg_which : 0], tx, 1, 158 + tx, 16, 2 | 0x0c);
  fill(TBG(0xFFFFFFFFu), 0, 18, 159, hide ? 126 : yb);   /* D026: Soft Key Bar Hide: the list runs to the bottom, no soft keys */
  if (hide) fill(0xFF000000u, 0, 127, 159, 127);    /* D029: bottom frame line on row 127, as the HA1UV and the D028 lists */
  GUI_SetFont(FONT13);
  u8 saved = pg_saved(), n = pg_n(), bs = S->pg_which == 0;
  int row0 = bs ? BS_ROW0 : PG_ROW0, pitch = bs ? BS_PITCH : PG_PITCH;
  if (bs){ GUI_SetColor(0xFF6E6E78u); text("Span", 13, 18, 80, 30, 0); text("Step", 100, 18, 157, 30, 1); }
  int top = 0, vis = (yb + 1 - row0) / pitch;           /* D024: PTT Delay has 8 rows, 6 fit: the list scrolls */
  if (S->pg_val >= vis) top = S->pg_val - vis + 1;
  for (int i = top; i < n && i < top + vis; i++){
    int y = row0 + (i - top) * pitch, cur = i == S->pg_val;
    if (cur) fill(TBG(0xFF0000FFu), 0, y - 1, 159, y + pitch - 2);
    /* D022: the tick as a final colour: a plain white fill counts as a background with a theme on (th_setcolor),
       which drew it dark on the dark cursor row */
    u32 tc = cur ? 0xFFFFFFFFu : 0xFF009600u; if (S->theme) tc = TRAW(th_map(tc, 0));
    if (i == saved) for (int r = 0; r < 6; r++) for (int c = 0; c < 7; c++)
      if (TICK[r] >> c & 1) fill(tc, 3 + c, y + 4 + r, 3 + c, y + 4 + r);
    GUI_SetColor(cur ? 0xFFFFFFFFu : 0xFF000000u); text(pg_txt(i), 13, y, 120, y + 12, 0);
    if (S->pg_which == 0){ GUI_SetColor(cur ? 0xFFFFFFFFu : 0xFF6E6E78u); text(BS_STEP[i], 100, y, 157, y + 12, 1); }
  }
  /* soft keys (D025, HA1UV): rows 111-126 framed by black lines at rows 110 and 127, a divider at x79, x159 */
  if (hide) return;
  fill(TBG(0xFF00B2EDu), 0, 111, 158, 126);
  fill(0xFF000000u, 0, 110, 159, 110); fill(0xFF000000u, 0, 127, 159, 127);
  fill(0xFF000000u, 79, 111, 79, 126); fill(0xFF000000u, 159, 111, 159, 126);
  GUI_SetFont(FONT_SK); GUI_SetColor(0xFF000000u);
  text("Select", 0, 111, 78, 126, 2 | 0x0c); text("Exit", 80, 111, 158, 126, 2 | 0x0c);
}
static void pg_cb(wmmsg_t *m){
  if (m->MsgId == 0x0f){ pg_paint(); return; }
  if (m->MsgId == 0x0b && m->hWin == S->pg_hwin) S->pg_hwin = 0;
  WM_DefaultProc(m);
}
static void pg_close(void){ if (S->pg_hwin){ WM_DeleteWin(S->pg_hwin); S->pg_hwin = 0; } }
static u32 pg_module(u32 ctx, u32 parent, u32 ev, u8 which){
  st_init();
  if (ev == 1 || ev == 3){
    if (ev == 1) S->pg_parent = parent;
    scope_load();
    S->pg_which = which;
    S->pg_val = pg_saved();
    pg_close();
    S->pg_hwin = WM_CreateChild(0, 0, 160, 128, WM_GetDesktop(), 2, (void *)pg_cb, 0);   /* WM_CF_SHOW */
    return 0;
  }
  if (!S->pg_hwin) return (u32)-1;
  u16 k = *(volatile u16 *)(ctx + 0xc); u32 c = k & 0xff, e = k >> 8; u8 n = pg_n();
  switch (c){
  case KEY_MENU: if (e != 3) break;                 /* Select: save, back to Radio Setting */
    pg_close();
    /* D027: a new Soft Key Bar setting goes straight to the main screen: the menu dialogs still open were made
       with the old setting (after Show, SideKey Setting had a blank strip where the bar should be) */
    if (S->pg_which == 3 && S->pg_val != pg_saved()){ pg_apply(S->pg_val); MainFrame(ctx, 0, 3, 0); return 0; }
    pg_apply(S->pg_val);
    if (S->pg_parent) ((mod_t)S->pg_parent)(ctx, 0, 3, 0);
    return 0;
  case 5: if (e != 3) break;                        /* Exit: back to Radio Setting, nothing saved */
    pg_close();
    if (S->pg_parent) ((mod_t)S->pg_parent)(ctx, 0, 3, 0);
    return 0;
  case 6: if (e != 3) break;                        /* straight back to the main screen, as stock */
    pg_close(); MainFrame(ctx, 0, 3, 0); return 0;
  case KEY_UP: if (e == 3){ S->pg_val = S->pg_val ? S->pg_val - 1 : n - 1; WM_Invalidate(S->pg_hwin); } break;
  case KEY_DOWN: if (e == 3){ S->pg_val = S->pg_val + 1 < n ? S->pg_val + 1 : 0; WM_Invalidate(S->pg_hwin); } break;
  case KEY_KNOB:
    if (e == 5) S->pg_val = S->pg_val + 1 < n ? S->pg_val + 1 : 0; else S->pg_val = S->pg_val ? S->pg_val - 1 : n - 1;   /* as stock: event 5 = next row */
    WM_Invalidate(S->pg_hwin); break;
  }
  return (u32)-1;
}
u32 bs_module(u32 ctx, u32 parent, u32 ev, u32 x){ (void)x; return pg_module(ctx, parent, ev, 0); }
u32 th_module(u32 ctx, u32 parent, u32 ev, u32 x){ (void)x; return pg_module(ctx, parent, ev, 1); }
u32 pp_module(u32 ctx, u32 parent, u32 ev, u32 x){ (void)x; return pg_module(ctx, parent, ev, 2); }
u32 sk_module(u32 ctx, u32 parent, u32 ev, u32 x){ (void)x; return pg_module(ctx, parent, ev, 3); }
u32 pd_module(u32 ctx, u32 parent, u32 ev, u32 x){ (void)x; return pg_module(ctx, parent, ev, 4); }
