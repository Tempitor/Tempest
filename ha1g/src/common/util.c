/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: small helpers (little-endian word read, decimal text, colour mix, window rectangle). */
static u32 rd32(const u8 *p){ return p[0] | (p[1] << 8) | (p[2] << 16) | ((u32)p[3] << 24); }
static char *utoa_(u32 v, char *p){ char t[12]; int n = 0; do { t[n++] = '0' + v % 10; v /= 10; } while (v); while (n) *p++ = t[--n]; *p = 0; return p; }
static u32 mix(u32 a, u32 b){ /* 3/4 a + 1/4 b */
  u32 r = 0xFF000000u; for (int s = 0; s < 24; s += 8){ u32 x = ((a >> s) & 255) * 3 + ((b >> s) & 255); r |= ((x / 4) & 255) << s; } return r; }
static int win_rect(u32 h, s16 *r){ u8 *p = ALLOC_LockH(h); if (!p) return 0; for (int i = 0; i < 4; i++) r[i] = ((s16 *)p)[i]; ALLOC_UnlockH(&p); return 1; }
