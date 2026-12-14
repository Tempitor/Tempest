/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* HA2 V1.00.07.007 (HA2_appV1.00.07.007_1111.bin) stock entry points, the HA2 side of the FN()
 * table at the top of Tempest HA1G scope.c. Every address was found in the HA2 image; see
 * the HA2 disassembly for how.
 * Thumb bit is added by FN(). App is linked at 0x08004000.
 *
 * Calling conventions match HA1G unless a note says otherwise. */
#ifndef HA2_STOCK_H
#define HA2_STOCK_H

#include "common/port.h"   /* types, FN(), SysTick, emWin rect/message */

/* BK4819 (bit-banged on GPIOD: PD2 = SCN, PD0 = SCK, PD1 = SDATA). Both take a bus lock first
   (flag byte 0x20000154), which HA1G does not have; callers in the Mmi task are fine. */
#define bk_write   FN(0x08064b80,void(*)(u32,u32))   /* HA1G 0x96bc */
#define bk_read    FN(0x08039494,u32(*)(u32))        /* HA1G 0x9716 */
#define bk_setfreq FN(0x0800a9cc,void(*)(u32))       /* HA1G 0x9fda, Hz; writes REG 0x38/0x39 */

/* emWin V6.16 (same library build as HA1G, code matches instruction for instruction) */
#define GUI_SetColor     FN(0x080201e6,u32(*)(u32))                        /* HA1G 0x42b96 */
#define GUI_SetFont      FN(0x08020220,const void*(*)(const void*))        /* HA1G 0x42bd0 */
#define GUI_SetTextMode  FN(0x08020314,int(*)(int))                        /* HA1G 0x42cc4 */
#define GUI_FillRect     FN(0x0801f0fc,void(*)(int,int,int,int))           /* HA1G 0x41ad8 */
#define GUI_DispStrRect  FN(0x0801e694,void(*)(const char*,const void*,int,int)) /* HA1G 0x411b8 */
#define WM_CreateChild   FN(0x08062dd4,u32(*)(int,int,int,int,u32,u32,void*,int)) /* HA1G 0x48f88 */
#define WM_Invalidate    FN(0x0806370c,void(*)(u32))                       /* HA1G 0x498b0 */
#define WM_DefaultProc   FN(0x08062f44,void(*)(void*))                     /* HA1G 0x490f8 */
#define WM_GetDlgItem    FN(0x08063208,u32(*)(u32,int))                    /* HA1G 0x493bc */
#define ALLOC_LockH      FN(0x0801db24,u8*(*)(u32))                        /* HA1G 0x406e0 */
#define ALLOC_UnlockH    FN(0x0801dbd0,void(*)(u8**))                      /* HA1G 0x4078c */

/* App screens */
#define DLG_MainCb       FN(0x08073c88,void(*)(void*))   /* HA1G 0x146e4; same message switch (0x1d, 0x113,
                                                            0x400, 0x408, 0x409, 0x40c) but HA2 keeps its
                                                            state behind the pointer at 0x20000298, not in
                                                            a MAINDLG block like HA1G 0x1fff9518 */

/* Stock routines the hooks wrap */
#define RadioTick  FN(0x0803680c,void(*)(void*,void*))       /* HA1G 0x101a2 */
#define RxPoll     FN(0x080370c0,u32(*)(void*,void*,u32))    /* HA1G 0xfd7e, called every tick on HA2 */
#define StbyKey    FN(0x0806fc64,u32(*)(void*,u32,u32))      /* HA1G 0x3b852 entry; ctx, key, event */

/* Still to find:
   RxPopup (HA1G 0x2b670): the HA2 RX window was reworked in V1.00.07 (it has an S-meter and, since
   .007, a Name/Frequency choice), so there is no one-to-one function; the hook goes on the new window.
   The RAM blocks RXDRV (beyond byte 0), VFOLIST, SELSLOT, TH_PTR, ADCBUF. */

/* RAM found so far */
#define MAIN_LAYOUT (*(volatile u8*)0x20000290)  /* main screen layout, set before the dialog is created
                                                    (0x08011998): 1 = one VFO, 2 = two, 3 = three. Templates
                                                    0x080a9990 / 0x080a9b88 / 0x080a9f08 (18/32/46 widgets) */
#define RXFLAGS ((volatile u8*)0x20002afc)  /* bit 1 picks the same BK path in bk_setfreq as HA1G RXDRV[0] bit 1 */

/* Data */
#define FONT8   ((const void*)0x080d4c70)   /* HA1G 0x68918, the 8 px proportional font */

/* Add-on state: above the stock stack top 0x2002ae88; nothing in the image uses RAM above it.
   0x2002c000 leaves a 4 KB margin in case a later stock release grows its RAM again. */
#define ADDON_RAM 0x2002c000u

#endif
