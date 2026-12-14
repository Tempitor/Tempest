/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: the waterfall page's marker bars (HA1G/HA1UV D063, HA2 D053; 2026-12-09).
 * Both are drawn in the scope strip at the top of the waterfall page (the live bars), never in the history below:
 *  - centre bar: the tuned (centre) column, marking the centre point. The scope always follows the tuned frequency
 *    (sweep.c recentre). Hidden while the radio seeks: for WF_SEEK_MS after the last recentre (a scan / seek steps
 *    the tuned frequency and each step recentres the scope; when it stops the bar comes back).
 *  - hand bar: the red triangle's column, only while the marker was moved by hand (knob, or Up/Down) and for at
 *    most WF_HAND_MS after the last move; never while the marker follows the strongest bar (seeks) or holds a peak
 *    lock, never while the radio seeks. It goes when the hand hold ends or WF_HAND_MS after the last step.
 * Look: "glass": every pixel of the column (empty part, bar, the 1 px gap) is mixed WF_GLASS_A/255 toward the grey
 * WF_GLASS, so it reads as a see-through bar on a white strip (HA1 Stock: darker) and on a dark one (Dark, Tactical,
 * HA2: lighter), and the bar height still shows through it.
 *
 * The port defines, before including this file:
 *   S with u32 seek_t; u8 mk, tmk, wfnew    (sweep.c recentre sets seek_t)
 *   u32 now_ms(void);  TRAW(c) a final colour (no theme mapping);  th_map (core theme.c)
 *   MK_BY_HAND()  the marker is held because it was moved by hand;  MK_HAND_T()  now_ms() of the last hand move */
#define WF_SEEK_MS 1500u
#define WF_HAND_MS 5000u      /* as HA1 MK_HAND_MS, the hand hold */
#define WF_GLASS   0xA0u      /* grey the column is mixed toward */
#define WF_GLASS_A 104u       /* of 255 */

static int wf_seeking(void){ return (s32)(now_ms() - S->seek_t) < (s32)WF_SEEK_MS; }
/* bit 0 centre bar, bit 1 hand bar */
static u8 wf_marks(void){
  if (wf_seeking()) return 0;
  return (u8)(1 | ((MK_BY_HAND() && (s32)(now_ms() - MK_HAND_T()) < (s32)WF_HAND_MS) ? 2 : 0));
}

/* tick: repaint the page when a bar should appear or go (the history may not move while receiving) */
static void wf_tuned_tick(void){ if (S->tmk != wf_marks()) S->wfnew = 1; }

/* once per waterfall paint, before the scope strip: decide which bars this paint shows */
static void wf_marks_begin(void){ S->tmk = wf_marks(); }

/* scope strip column i (centre h): is it under a bar this paint? */
static int wf_marked(int i, int h){ return ((S->tmk & 1) && i == h) || ((S->tmk & 2) && i == S->mk); }

/* colour c as given to fill() (theme tags allowed), seen through the glass: a final colour */
__attribute__((noinline)) static u32 wf_glass(u32 c){
  c = th_map(c, 0);
  u32 r = 0xFF000000u;
  for (int s = 0; s <= 16; s += 8){ s32 v = (s32)((c >> s) & 255); r |= (u32)(v + ((s32)WF_GLASS - v) * (s32)WF_GLASS_A / 255) << s; }
  return TRAW(r);
}
