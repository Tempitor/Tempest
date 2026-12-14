/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: the band scope sweep (stage 3): the points one hop measures, a finished sweep becoming one waterfall
 * row coloured against the sweep's average (HA1G D022), the marker on the strongest bar with its lock on a real peak
 * (HA1G D015), and recentring on a new home frequency (whole-bar moves keep the waterfall, shifted sideways).
 * When to hop (quiet receiver, ticks, dual watch) stays in the port: the radios poll RX differently.
 *
 * The port defines, before including this file:
 *   NMAX, WF_ROWS, WF (u8 ring of WF_ROWS x NMAX)   bars and waterfall history
 *   S with u32 home, wfhead; s32 idx; u8 mk, mkhold, mklast, wfnew
 *   SW_BAR, SW_CENTER   the bar array (s16[NMAX], dBm) and the frequency the bars belong to
 *   SW_HALF             bars each side of the centre (CFG)
 *   u32 SW_STEP()       bar spacing (Hz);  s32 SW_READ()  dBm at the tuned point;  void retune(u32 hz)
 *   WF_ACTIVE           keep a waterfall history now;  WF_DB  dB per colour level above the average
 *   MK_HOLDING()        the marker is held (HA2 counts the hold down here, in sweeps; HA1 in its tick)
 *   MK_HOLD             hold value when the marker locks on a peak
 *   MK_RENEW()          optional: called each sweep the held marker's bar is still a strong peak (HA1: the hold then
 *                       runs ~5 s from when the peak goes, not from when it locked)
 *   SW_SWEEP_DONE()     a sweep finished;  SW_RECENTRE_EXTRA()  port state reset on a new centre
 *   u32 now_ms(void), S->seek_t   recentre notes the time (the "tuned here" line, core wfmark.c) */

static int npts(void){ u32 h = SW_HALF; if (h > (NMAX - 1) / 2) h = (NMAX - 1) / 2; if (h < 1) h = 1; return (int)h; }

/* a finished sweep becomes one waterfall row; the marker follows the strongest bar unless held */
__attribute__((minsize,noinline)) static void wf_push(void){
  if (!(WF_ACTIVE)) return;
  int n = 2 * npts() + 1, b = n / 2; s32 sum = 0; int cnt = 0;
  for (int i = 0; i < n; i++){ s32 d = SW_BAR[i]; if (d > SW_BAR[b]) b = i; if (d > -190){ sum += d; cnt++; } }
  s32 av = cnt ? sum / cnt : -200;
  if (++S->wfhead >= WF_ROWS) S->wfhead = 0;
  u8 *row = WF + S->wfhead * NMAX;
  s32 w = WF_DB;                                   /* level 1 above w dB over the average, one level per w dB */
  for (int i = 0; i < NMAX; i++){ s32 d = SW_BAR[i] - av; s32 q = (i >= n || d <= w) ? 0 : (d - 1) / w; row[i] = (u8)(q > 7 ? 7 : q); }
  SW_SWEEP_DONE(); S->wfnew = 1;
  if (MK_HOLDING()){
#ifdef MK_RENEW
    if (cnt && SW_BAR[S->mk] - av >= (s32)CFG.lock_margin) MK_RENEW();   /* the held peak is still there */
#endif
    return;
  }
  S->mk = (u8)b;                                   /* marker on the strongest bar */
  /* lock only on a peak lock_margin dB above the sweep's average that was already the standout on the previous
     sweep, so a one-sweep spike cannot grab the dwell */
  int strong = cnt && (SW_BAR[b] - av >= (s32)CFG.lock_margin);
  if (strong && S->mklast != 0xff && (int)S->mklast >= b - 1 && (int)S->mklast <= b + 1) S->mkhold = MK_HOLD;
  S->mklast = strong ? (u8)b : 0xff;
}

/* the scope follows the home frequency; whole-bar moves keep the waterfall, shifted sideways */
__attribute__((minsize)) void recentre(u32 f){
  s32 st = (s32)SW_STEP(), df = (s32)(f - SW_CENTER), k = 99;
  if (SW_CENTER && df % st == 0) k = df / st;
  SW_CENTER = f; S->idx = -npts(); SW_RECENTRE_EXTRA();
  S->seek_t = now_ms();                            /* the tuned frequency moved (core wfmark.c hides its line) */
  for (int i = 0; i < NMAX; i++) SW_BAR[i] = -200;
  for (int r = 0; r < WF_ROWS; r++){ u8 *row = WF + r * NMAX;
    if (k >= 0){ for (int i = 0; i < NMAX; i++) row[i] = i + k < NMAX ? row[i + k] : 0; }
    else for (int i = NMAX - 1; i >= 0; i--) row[i] = i + k >= 0 ? row[i + k] : 0;
  }
  S->wfnew = 1;
}

/* measure n points of the sweep (the centre point too, so all bars are measured alike), then straight back home */
static void sweep_points(u32 n){
  int h = npts();
  if (S->idx < -h || S->idx > h) S->idx = -h;
  if (n < 1) n = 1; if (n > 8) n = 8;
  for (u32 k = 0; k < n; k++){
    retune(S->home + (u32)(S->idx * (s32)SW_STEP()));
    delay_us(CFG.dwell_us);
    SW_BAR[h + S->idx] = (s16)SW_READ();
    if (++S->idx > h){ S->idx = -h; wf_push(); }
  }
  retune(S->home);
}
