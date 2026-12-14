/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: Tempest key rules for every radio (stage 2 of docs/plans/HA2_ONTO_CORE.md; was HA1G/HA1UV D056
 * scope.c and HA2 D038-D041 tempest.c, the same fixes written twice).
 *   - keypad lock: settings +0x21 bit 0 (same on HA1G, HA1UV, HA2); Tempest keys respect it
 *   - long press of CFG.toggle_key (0) cycles the scope on the main screen (every view and scope mode), not while
 *     locked. Release fixes (2026-12-08): the stock key message of that press goes to stock again, so long 0
 *     also opens the stock Squelch page, as before D056 (HA1) / D041 (HA2); long0_eat stays hooked and drops nothing
 *   - Side Key PTT: side keys key TX only from the main screen, and a side key set to the stock Prog PTT is kept
 *     from keying TX off the main screen too (side_block); side_pass lets side-key PTT through the key lock
 *
 * The port defines, before including this file:
 *   S                       add-on state with u8 ptt_key, ptt_blk, ptt_vfo, ptt_mine, ptt_on
 *   CFG                     with enable and toggle_key
 *   u8 *port_settings(void)                 the stock settings block in RAM, or 0
 *   int port_on_main(void)                  long 0 may cycle the scope (the main screen is up, no menu or page)
 *   int port_tx_main(void)                  side keys may key TX here (main screen; 1 with the add-on off)
 *   int port_side_view(u8 slot)             the current view shows a card for side-key slot 1/2 (2/3-VFO view)
 *   u8  port_side_vfo(u8 slot)              the VFO that slot keys
 *   void port_key_load(void)                load the settings the key code reads (span / side-key PTT state)
 *   void scope_cycle(void)                  the scope's next state (bars / waterfall / off)
 *   PORT_PROGPTT                            the stock "Prog PTT" key code the translator sends (HA1 0xd, HA2 0xe)
 *   PORT_DIGIT0_MSG                         the key message code of digit 0 the dispatcher sends to the screen */

static int kp_locked(void){ u8 *st = port_settings(); return st && (st[0x21] & 1); }

/* standby key event (1 down, 2 long press, 3 short release, 4 release after a long press): a long press of
   the toggle key cycles the scope. Returns 1 when it did. */
static int long0_press(u32 key, u32 ev){
  if (!CFG.toggle_key || key != CFG.toggle_key) return 0;
  if (ev != 2 || !CFG.enable || kp_locked() || !port_on_main()) return 0;
  scope_cycle(); return 1;
}
/* the dispatcher's key message of a key press (nonzero = drop). Since the release fixes nothing is dropped: the
   stock Squelch page opens on long 0 as well (the hook stays so the patch sites are unchanged) */
u32 long0_eat(u32 code){ (void)code; return 0; }

static u8 side_slot(u8 key){ return key == 0x14 ? 1 : key == 0x15 ? 2 : 0; }   /* SK1 / SK2 -> card slot = latch bit */
/* would a side-key down start TX? feature on, a card for this slot, not Emergency (4) / Weather Alert (8), main screen */
static int side_would(u8 slot, const u8 *r){
  u8 rs = r ? r[0xc] : 0;
  return CFG.enable && S->ptt_on && port_side_view(slot) && rs != 4 && rs != 8 && port_tx_main();
}
/* a side key set to the stock Prog PTT (function 0x1f; settings +0x1a/+0x1b top key, +0x1c/+0x1d SK1, +0x1e/+0x1f
   SK2, short / long) is kept from keying TX off the main screen. The whole press is dropped (down, long, release),
   so no PTT release goes out for a PTT that never went down. */
static int side_block(u8 key, u32 ev){
  u8 bit = key == 0x13 ? 1 : key == 0x14 ? 2 : key == 0x15 ? 4 : 0;
  if (!bit) return 0;
  if (ev == 1) S->ptt_blk &= (u8)~bit;             /* a new press: a lost release cannot leave the key blocked */
  if (S->ptt_blk & bit){ if (ev == 3 || ev == 4) S->ptt_blk &= (u8)~bit; return 1; }
  if (ev != 1 && ev != 2) return 0;
  if (port_tx_main()) return 0;
  u8 *st = port_settings(); if (!st) return 0;
  u8 off = key == 0x13 ? 0x1a : key == 0x14 ? 0x1c : 0x1e;
  if (st[off + (ev == 2)] != 0x1f) return 0;
  S->ptt_blk |= bit; return 1;
}
/* side-key translator (raw = key event: [1] key 0x13 top / 0x14 SK1 / 0x15 SK2, [4] u32 event; msg+0xc =
   code | event << 8). 0 = stock handling, 1 = swallow, 2 = msg filled with a Prog PTT event */
u32 side_ptt(u8 *raw, u8 *msg){
  st_init(); port_key_load();
  u8 slot = side_slot(raw[1]); u32 ev = rd32(raw + 4);
  if (!(S->ptt_key & slot) && side_block(raw[1], ev)) return 1;   /* a key held as Side Key PTT still ends TX */
  if (!slot) return 0;
  if (ev == 1){
    if (!side_would(slot, *(u8 **)(msg + 4))){ S->ptt_key &= (u8)~slot; return 0; }
    S->ptt_key |= slot; S->ptt_vfo = port_side_vfo(slot); S->ptt_mine = 1;
    *(volatile u16 *)(msg + 0xc) = 0x100 | PORT_PROGPTT; return 2;
  }
  if (!(S->ptt_key & slot)) return 0;
  if (ev == 2) return 1;                           /* held: stay in TX, no long-press function */
  S->ptt_key &= (u8)~slot; S->ptt_mine = 0;        /* latched: no stock function on its release either */
  *(volatile u16 *)(msg + 0xc) = (u16)((ev << 8) | PORT_PROGPTT); return 2;
}
/* the key lock would drop side-key events: is this one side-key PTT anyway? (a down that starts TX: side keys
   transmit while locked like the main PTT; or any event of a key held as PTT, so its release always ends TX) */
u32 side_pass(u8 *raw, u8 *r){
  st_init(); port_key_load();
  u8 slot = side_slot(raw[1]); if (!slot) return 0;
  return rd32(raw + 4) == 1 ? (u32)side_would(slot, r) : (u32)(S->ptt_key & slot);
}
