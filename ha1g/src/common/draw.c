/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* Shared core: fill a rectangle in a colour, draw text in a rectangle (emWin, via the port's GUI_* names). */
static void fill(u32 c, int x0, int y0, int x1, int y1){ if (x1 < x0 || y1 < y0) return; GUI_SetColor(c); GUI_FillRect(x0, y0, x1, y1); }
static void text(const char *s, int x0, int y0, int x1, int y1, int al){ rect_t r = { x0, y0, x1, y1 }; GUI_DispStrRect(s, &r, al, 0); }
