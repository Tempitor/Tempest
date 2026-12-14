/* SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root. */
/* HA2 V1.00.07.007: the stock image ends at 0x080ddf90; the add-on is appended there. */
MEMORY { CAVE (rx) : ORIGIN = 0x080ddf90, LENGTH = 0x10000 }
SECTIONS {
  .text : { *(.text.start) *(.text*) *(.rodata*) } > CAVE
  .data : { *(.data*) *(.bss*) *(COMMON) } > CAVE
  /DISCARD/ : { *(.ARM.*) *(.comment) }
}
