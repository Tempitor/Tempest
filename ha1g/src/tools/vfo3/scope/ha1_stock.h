/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* HA1G V1.01.14.002 stock entry points and RAM used by the add-on (scope.c): the HA1 side of common/port.h.
 * HA1UV gets its copy from the HA1UV port tool (addresses shifted). */
#ifndef HA1_STOCK_H
#define HA1_STOCK_H
#include "../../../common/port.h"

/* ---------------- stock firmware entry points ------------------------------ */
#define bk_write   FN(0x96bc,void(*)(u32,u32))
#define bk_read    FN(0x9716,u32(*)(u32))
#define bk_setfreq FN(0x9fda,void(*)(u32))
#define GUI_SetColor     FN(0x42b96,u32(*)(u32))
#define GUI_SetFont      FN(0x42bd0,const void*(*)(const void*))
#define GUI_SetTextMode  FN(0x42cc4,int(*)(int))
#define GUI_FillRect     FN(0x41ad8,void(*)(int,int,int,int))
#define GUI_DispStrRect  FN(0x411b8,void(*)(const char*,const void*,int,int))
#define WM_CreateChild   FN(0x48f88,u32(*)(int,int,int,int,u32,u32,void*,int))
#define WM_Invalidate    FN(0x498b0,void(*)(u32))
#define WM_DefaultProc   FN(0x490f8,void(*)(void*))
#define RxPopup          FN(0x2b670,void(*)(u32,u32,u32,u32,u32))
#define DLG_MainCb       FN(0x146e4,void(*)(void*))
#define WM_GetDlgItem    FN(0x493bc,u32(*)(u32,int))
#define ALLOC_LockH      FN(0x406e0,u8*(*)(u32))
#define ALLOC_UnlockH    FN(0x4078c,void(*)(u8**))
#define FONT8   ((const void*)0x68918)

#define RXDRV   ((volatile u8*)0x1fff9260)   /* [0]b0 squelch open, [0xa] debounce, [0x10] REG30 shadow */
#define MAINDLG ((volatile u8*)0x1fff9518)   /* [0] layout 1/2/3, [8] -> ctx (+4 -> radio) */
#define SYSCLK  (*(volatile u32*)0x1fff925c)

#endif
