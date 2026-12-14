/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: live CTCSS/DCS decode while receiving, and the tone label (stage 2; the HA2 D031-D035 decoder,
 * which replaced HA1G/HA1UV D021/D038/D039 on every radio).
 *
 * The BK4819 CTCSS/DCS scanner (REG_51 = 0x300, results REG_68 / REG_69+6A) is only used by the stock tone-scan tool.
 * While the squelch is open on a channel without an RX tone (REG_51 bit 15 clear), REG_51 goes to scan mode and the
 * result is decoded; the old REG_51 is written back when the squelch closes. On a channel with an RX tone the
 * scanner reports a tone near the channel's own; nothing in ~0.6 s -> scan mode, nothing in ~1.5 s -> "No tone".
 * REG_68 (CTCSS) and REG_69/6A (DCS) are decoded separately, so an invalid DCS word (the 0xaaaaaa a CTCSS signal
 * gives) no longer hides the CTCSS (HA2 D034). A squelch drop under TN_GAP ms on the same frequency is the same RX
 * (dual watch, HA2 D031). Green = the channel's RX tone (or none set), yellow = another tone or none.
 * Never touched while transmitting: the stock TX set-up writes REG_51 itself.
 *
 * The port defines, before including this file:
 *   S        state with u8 tn_kind, tn_scan, tn_warn, tn_rxtone, tn_dcs, tn_none; u16 tn_val, tn_rxval, tn_save,
 *            tn_stock, tn_on, tn_cv; u32 tn_t0, tn_hold, tn_gap, tn_hz, tn_ts, tn_aw, tn_c0, tn_cl; u8 tn_cn
 *   CTCSS_TAB, DCS_TAB, DCS_INDEX, DCS_WORD   the stock tone tables and DCS helpers
 *   u32 now_ms(void)                          milliseconds (RTOS tick count)
 *   const u8 *port_tone_channel(u8 *ctx)      the receiving channel record (byte 0x18 bits 7:6 RX tone type,
 *                                             low 4 bits + byte 0x19 = 0.1 Hz or 9-bit DCS code; same on every radio)
 *   PORT_TUNED                                the frequency stock code tuned last (Hz)
 *   TONE_DIRTY()                              ask for a repaint of the label / tag
 *   TONE_LOG(ev, d), TONE_LOG_TICK(ctx, rx), TONE_DIAG(stmts)   event log and counters, or empty (HA1)
 *   the tone tables and helpers are called from tone_tick(ctx, tx, rx) once per radio tick */
enum { LG_RXSTART = 1, LG_AWAY, LG_AWAYNEW, LG_LOST, LG_SCAN, LG_HIT, LG_GAP, LG_GAPBACK, LG_RXEND, LG_NONE, LG_FREQ, LG_STATE, LG_RESTORE, LG_TX };
static u32 dcs_canon(u32 w, u32 *kind){ u32 i = DCS_INDEX(w, 2); *kind = 2; if (i >= 105){ *kind = 3; i = DCS_INDEX(w ^ 0x7fffffu, 2); } return i; }
static int tone_same(void){
  u32 t = S->tn_rxtone, v = S->tn_rxval;
  if (t == 1){ if (S->tn_kind != 1) return 0; if (v < 50) v = CTCSS_TAB[v]; s32 e = (s32)S->tn_val - (s32)v; if (e < 0) e = -e; return e * 100 <= (s32)v; }
  if (S->tn_kind < 2) return 0;
  u32 kind, i = dcs_canon(DCS_WORD(v, t == 3), &kind);
  return i < 105 && kind == S->tn_kind && DCS_TAB[i] == S->tn_val;
}
static void tn_restore(void){
  if (S->tn_scan){ S->tn_scan = 0; if ((bk_read(0x51) & 0xffff) == 0x300){ bk_write(0x51, S->tn_save); TONE_LOG(13, S->tn_save); } }
}
static void tn_scanmode(u32 r51){
  u32 now = now_ms();
  S->tn_save = (u16)r51; bk_write(0x51, 0x300); S->tn_scan = 1; TONE_LOG(5, r51);
  TONE_DIAG(if (S->dg_sm){ u32 dt = now - S->tn_ts; S->dg_rdt = dt > 0xffff ? 0xffff : (u16)dt; } if (S->dg_sm < 0xffff) S->dg_sm++;)
  S->tn_ts = now;
}
/* D032: the scanner has run unbroken long enough that "nothing found" means no tone (D031 HW: with 2/3 VFOs the
   selected receiving VFO showed "No tone" while the scanner kept being restarted) */
#define TN_SCAN_MIN 1200
static int tn_scanned(void){ return now_ms() - (S->tn_scan ? S->tn_ts : S->tn_t0) >= TN_SCAN_MIN; }
/* D035 (D034 HW: no "No tone"): on the HA2 REG_51 has bit 15 set while a no-tone channel receives, so scan mode is never
   entered and the detector reports anyway; without scan mode the time counts from the RX start */
#define TN_GAP 600                                       /* D031: ms a squelch drop may last and still be the same RX */
/* False DCS (HA2 D078 on air: a carrier with no tone showed "DCS 131N"): without a DCS signal the DCS
   detector gives noise words (0x800000 / 0x7fffff and the like, D034 log), and the stock lookup takes any of the 23
   rotations of a Golay-valid word in either polarity, so about 1 random word in 1700 reads as a code; one such read
   used to set the label for the whole RX. A code now counts only after TN_DCS_N reads of the same code (kind and
   value) over at least TN_DCS_MS, with no gap over TN_DCS_GAP between them; another code starts a new run. A real
   DCS signal reads the same code every time (every rotation is valid), so it shows ~0.3 s later than before. */
#define TN_DCS_N   3
#define TN_DCS_MS  300
#define TN_DCS_GAP 250
void tone_tick(u8 *ctx, int tx, int rx){
  u32 now = now_ms();
  TONE_LOG_TICK(ctx, rx);                          /* port: RX state / frequency changes into its event log (HA2 D033/D034) */
  if (tx){ if (S->tn_on) TONE_LOG(LG_TX, 0); S->tn_scan = 0; S->tn_on = 0; S->tn_gap = 0; return; }        /* the stock TX set-up owns REG_51 now */
  if (!S->tn_scan){ u32 r = bk_read(0x51) & 0xffff; if (r != 0x300) S->tn_stock = (u16)r; }   /* D034: the stock REG_51, to put back a left-over scan mode */
  /* D031 (D030 HW: CTCSS "No tone" / late / gone mid-RX with 2-3 VFOs): the stock dual watch drops the RX state for a
     moment while it checks the other VFOs, and each drop restored REG_51 and restarted the decode, which CTCSS (slower
     than DCS) rarely finished. A gap under TN_GAP ms on the same frequency is now part of the same RX. */
  if (rx && S->tn_on && S->tn_gap && PORT_TUNED != S->tn_hz){ TONE_LOG(LG_AWAYNEW, PORT_TUNED); S->tn_on = 0; S->tn_gap = 0; tn_restore(); }   /* another VFO: new RX */
  if (rx){ if (S->tn_gap) TONE_LOG(LG_GAPBACK, now - S->tn_gap); S->tn_gap = 0; }
  /* D032: still open, but the stock watch parked the receiver on another VFO (it does this while the selected VFO
     receives, D031 HW): leave REG_51 to the stock until it is back; a stay past TN_GAP is a new RX there */
  if (rx && S->tn_on && PORT_TUNED != S->tn_hz){
    if (!S->tn_aw){ S->tn_aw = now ? now : 1; TONE_LOG(LG_AWAY, PORT_TUNED); }
    if (now - S->tn_aw < TN_GAP){ TONE_DIAG(if (S->dg_away < 0xffff) S->dg_away++;) tn_restore(); return; }   /* D034: write the stock REG_51 back (D032 only dropped the flag) */
    TONE_LOG(LG_AWAYNEW, PORT_TUNED); tn_restore(); S->tn_on = 0; S->tn_aw = 0;
  } else S->tn_aw = 0;
  if (!rx){
    if (S->tn_on && !S->tn_gap){ S->tn_gap = now ? now : 1; TONE_LOG(LG_GAP, PORT_TUNED); return; }
    if (S->tn_on && now - S->tn_gap < TN_GAP){ if (PORT_TUNED != S->tn_hz) tn_restore(); return; }   /* watch on another VFO: its REG_51 back */
    tn_restore(); S->tn_gap = 0;
    if (S->tn_on){ TONE_LOG(LG_RXEND, (u32)S->tn_kind << 16 | S->tn_val); S->tn_on = 0; S->tn_hold = now + 3000; if (!S->tn_hold) S->tn_hold = 1; }   /* keep the label ~3 s */
    else if (S->tn_hold && (s32)(now - S->tn_hold) >= 0){ S->tn_hold = 0; S->tn_kind = 0; S->tn_warn = 0; TONE_DIRTY(); }
    return;
  }
  if (!S->tn_on){
    const u8 *ch = port_tone_channel(ctx);
    S->tn_on = 1; S->tn_t0 = now; S->tn_kind = 0; S->tn_hold = 0; S->tn_warn = 0; TONE_DIRTY();
    S->tn_hz = PORT_TUNED; S->tn_dcs = 0; S->tn_aw = 0; S->tn_cv = 0; S->tn_cn = 0;
    TONE_LOG(LG_RXSTART, PORT_TUNED); S->tn_none = 0;
    TONE_DIAG(if (S->dg_rx < 0xffff) S->dg_rx++; S->lg_hit = 0; S->lg_bad = 0;
              S->dg_sm = 0; S->dg_away = 0; S->dg_lost = 0; S->dg_hits = 0; S->dg_rdt = 0; S->dg_run = 0;)
    S->tn_rxtone = ch ? ch[0x18] >> 6 : 0; S->tn_rxval = ch ? (u16)(((ch[0x18] & 0xf) << 8) | ch[0x19]) : 0;
  }
  u32 el = now - S->tn_t0;
  if (!S->tn_rxtone) S->tn_warn = 1;
  u32 r51 = bk_read(0x51) & 0xffff;
  if (r51 != 0x300) S->tn_stock = (u16)r51;
  else if (!S->tn_scan){                         /* D034 (D033 HW: no scan-mode entry, REG_51 already 0x300): a scan mode left over */
    S->tn_save = S->tn_stock ? S->tn_stock : 0; S->tn_scan = 1; S->tn_ts = now; TONE_LOG(LG_SCAN, 0x10000 | S->tn_save);
    bk_write(0x51, S->tn_save); bk_write(0x51, 0x300);   /* restart the scanner: its old result is from another frequency */
  }
  if (S->tn_scan){
    if (r51 != 0x300){ TONE_LOG(LG_LOST, r51); S->tn_scan = 0; TONE_DIAG(S->dg_r51 = (u16)r51; if (S->dg_lost < 0xffff) S->dg_lost++;) }   /* D032: the stock wrote REG_51 over the scanner */
    else { TONE_DIAG(u32 run = now - S->tn_ts; if (run > S->dg_run) S->dg_run = run > 0xffff ? 0xffff : (u16)run;) }
  }
  if (!(r51 & 0x8000) && r51 != 0x300){ tn_scanmode(r51); return; }
  /* D034: decode REG_69/6A (DCS) and REG_68 (CTCSS) separately. The stock CX_RESULT returns DCS whenever REG_69 bit 15
     is clear, and with a CTCSS signal the DCS detector often locks on an alternating 0xaaaaaa word that is no DCS code,
     which hid the CTCSS for the whole RX (D033 HW: every failing RX had only that word). */
  u32 dcs = 0; u16 ctc = 0; u32 k = 0;
  { u32 r69 = bk_read(0x69) & 0xffff, r68 = bk_read(0x68) & 0xffff, kd;
    if (!(r69 & 0x8000)){ u32 w = ((r69 & 0xfff) << 12) | (bk_read(0x6a) & 0xfff); if (dcs_canon(w, &kd) < 105){ dcs = w; k = 2; } TONE_DIAG(else if (!S->lg_bad){ S->lg_bad = 1; TONE_LOG(LG_HIT, 3u << 28 | w); }) }   /* D035: the first invalid DCS word of an RX only */
    if (!k && !(r68 & 0x8000)){ ctc = (u16)((s32)(r68 & 0x1fff) * 0x12eb / 10000); k = 1; } }
  TONE_DIAG(if (k && S->dg_hits < 0xffff) S->dg_hits++;
            if (k){ u16 h = (u16)(k << 14 | ((k == 1 ? ctc : dcs) & 0x3fff)); if (h != S->lg_hit){ S->lg_hit = h; TONE_LOG(LG_HIT, k << 28 | (k == 1 ? ctc : (dcs & 0xffffff))); } })
  u8 ok = S->tn_kind; u16 ov = S->tn_val;
  if (k == 1 && ctc >= 600 && ctc <= 2600 && !S->tn_dcs){   /* D031: after DCS, a "CTCSS" is its 134.4 Hz turn-off tail */
    u16 v = ctc; s32 best = 0x7fff;                      /* nearest standard tone within 1 %, else as measured */
    for (int i = 0; i < 50; i++){ s32 e = (s32)ctc - CTCSS_TAB[i]; if (e < 0) e = -e; if (e * 100 <= (s32)CTCSS_TAB[i] && e < best){ best = e; v = CTCSS_TAB[i]; } }
    S->tn_kind = 1; S->tn_val = v;
  } else if (k == 2){
    u32 kind, i = dcs_canon(dcs, &kind);
    if (i < 105){
      u16 c = (u16)(kind << 12 | DCS_TAB[i]);          /* false DCS: the same code     TN_DCS_N times over TN_DCS_MS */
      if (c != S->tn_cv || !S->tn_cn || now - S->tn_cl > TN_DCS_GAP){ S->tn_cv = c; S->tn_cn = 0; S->tn_c0 = now; }
      S->tn_cl = now; if (S->tn_cn < 0xff) S->tn_cn++;
      if (S->tn_cn >= TN_DCS_N && now - S->tn_c0 >= TN_DCS_MS){ S->tn_kind = (u8)kind; S->tn_val = DCS_TAB[i]; S->tn_dcs = 1; }
    }
  }
  if (!S->tn_kind && !S->tn_none && el > 1500 && tn_scanned()){ S->tn_none = 1; TONE_LOG(LG_NONE, el); TONE_DIRTY(); }   /* D032: kept for the rest of this RX */
  if (S->tn_rxtone){
    if (S->tn_kind){ u8 w = tone_same() ? 1 : 2; if (w != S->tn_warn){ S->tn_warn = w; TONE_DIRTY(); } }
    else if (!S->tn_scan){ if (el >= 600 && (r51 & 0x8000)) tn_scanmode(r51); }
    else if (S->tn_none && S->tn_warn != 2){ S->tn_warn = 2; TONE_DIRTY(); }
  }
  if (ok != S->tn_kind || ov != S->tn_val){ TONE_DIRTY(); }
}
/* "CTC 141.3" / "DCS 023N" / "DCS 023I": kind 1 CTCSS (val 0.1 Hz), 2 DCS N, 3 DCS I (val the 9-bit code) */
static void tone_text(char *p, u32 kind, u32 v){
  if (kind == 1){ p[0] = 'C'; p[1] = 'T'; p[2] = 'C'; p[3] = ' '; p = utoa_(v / 10, p + 4); *p++ = '.'; *p++ = (char)('0' + v % 10); *p = 0; return; }
  p[0] = 'D'; p[1] = 'C'; p[2] = 'S'; p[3] = ' '; p[4] = (char)('0' + ((v >> 6) & 7));
  p[5] = (char)('0' + ((v >> 3) & 7)); p[6] = (char)('0' + (v & 7)); p[7] = kind == 2 ? 'N' : 'I'; p[8] = 0;
}
/* "CTC 141.3", "DCS 023N", "No tone" (after ~1.5 s of RX with nothing found), else 0 */
int tone_label(char *b){
  if (S->tn_rxtone && !S->tn_warn) return 0;            /* RX-tone channel, verdict not in yet */
  if (S->tn_kind){ tone_text(b, S->tn_kind, S->tn_val); return 1; }
  if (S->tn_on && S->tn_none){ char *p = b; p[0] = 'N'; p[1] = 'o'; p[2] = ' '; p[3] = 't'; p[4] = 'o'; p[5] = 'n'; p[6] = 'e'; p[7] = 0; return 1; }
  return 0;
}
static int tone_warn(void){ return S->tn_warn == 2; }

/* cards-txlabel (was cards-rx-tx's bare "100.0" / "D023N" in the stock CTC/DCS label): while a card transmits, the
   tone tag the RX uses sits on it (same window, place and font per layout, drawn by the port's tag code) and shows the
   tone being sent in the RX words: "CTC 100.0", "DCS 023N" / "DCS 023I". The stock CTC/DCS label is not touched (the
   tag covers it). No TX tone: no tag, the card as the stock draws it.
   The port defines, before including this file:
     S->txl                             u8: 1 + the card that shows the TX tone, 0 none (zero-initialised state)
     int port_txl_tone(u32 *t, u32 *v)  the tone the radio transmits now (type 1 CTCSS / 2 DCS N / 3 DCS I, value as
                                        in the channel record: 0.1 Hz or a table index under 50, or the 9-bit DCS code)
   and its tag code shows tx_tone_label() on card S->txl - 1 while S->txl is set. */
int tx_tone_label(char *b){
  u32 t = 0, v = 0;
  if (!port_txl_tone(&t, &v)) return 0;
  if (t == 1){ if (v < 50) v = CTCSS_TAB[v]; if (v < 100 || v > 3000) return 0; }
  else if (t < 2 || t > 3) return 0;
  tone_text(b, t, v & (t == 1 ? 0xfffu : 0x1ffu));
  return 1;
}
/* slot: the card transmitting now (0..2), or -1 */
void txl_set(int slot){                             /* not static: the HA1 emulator check calls it (verify_tone.py) */
  char b[16];
  if (slot < 0 || slot > 2 || !tx_tone_label(b)) slot = -1;
  u8 want = (u8)(slot + 1);
  if (want != S->txl){ S->txl = want; TONE_DIRTY(); }
}
