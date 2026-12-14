/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Tempest port interface: what shared code in common/ may assume about a radio.
 *
 * Every Tempest radio so far (HA1G, HA1UV, HA2) is a Cortex-M4 with a BK4819 receiver, the same emWin V6.16
 * library and a 160 x 128 screen. The add-on is compiled freestanding (-nostdlib, soft float, no writable data;
 * state lives in a fixed RAM block the port owns) and is patched into the stock image after its end.
 *
 * This header holds only what is the same on every radio. Each port's stock header includes it and then
 * defines the radio's names (HA1G/HA1UV: ha1g/src/tools/vfo3/scope/ha1_stock.h, HA2: ha2/src/ha2_stock.h).
 *
 * Names every port defines (same name, same C signature; the address is the port's):
 *   BK4819     bk_write(reg, val), bk_read(reg), bk_setfreq(hz)
 *   emWin      GUI_SetColor, GUI_SetFont, GUI_SetTextMode, GUI_FillRect, GUI_DispStrRect,
 *              WM_CreateChild, WM_Invalidate, WM_DefaultProc, WM_GetDlgItem, ALLOC_LockH, ALLOC_UnlockH
 *   screens    DLG_MainCb (main screen dialog callback)
 *   data       FONT8 (the stock 8 px proportional font)
 * Port-only (no shared meaning yet): RAM blocks, hook entry points, settings bytes, screen rows.
 *
 * Rule: no flash or RAM address of any radio in common/. the HA1UV port tool rewrites every 5-digit hex
 * constant in the HA1 flash range it shifts anywhere in the HA1G source, so shared code must not contain
 * such constants either, not even in comments. */
#ifndef TEMPEST_PORT_H
#define TEMPEST_PORT_H

typedef unsigned int u32; typedef int s32; typedef unsigned short u16;
typedef short s16; typedef unsigned char u8; typedef signed char s8;

/* a stock routine at address a, called as type t (Thumb bit added) */
#define FN(a,t) ((t)((a)|1))

/* Cortex-M SysTick (the only MCU peripheral Tempest touches; used to time the scope dwell) */
#define SYST_LOAD (*(volatile u32*)0xE000E014)
#define SYST_VAL  (*(volatile u32*)0xE000E018)

/* emWin types */
typedef struct { s16 x0, y0, x1, y1; } rect_t;                        /* GUI_RECT */
typedef struct { s32 MsgId; u32 hWin; u32 hSrc; void *p; } wmmsg_t;   /* WM_MESSAGE (start) */

#endif
