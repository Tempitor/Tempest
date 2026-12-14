#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
# Compile an add-on into <name>_cave.bin (+ <name>_cave.sym) with clang + ld.lld (LLVM 14 or newer).
#   addon/make_addon.sh            meter.c   -> meter_cave.bin    (build M01)
#   addon/make_addon.sh tempest    tempest.c -> tempest_cave.bin  (build M03)
#   ADDON_CFLAGS=-DTMAGIC=0x32344454u for a test build (build.sh sets it from TEMPEST_REV)
set -e
cd "$(dirname "$0")"
# LLVM 18 by path (docs/TOOLS.md: the image hashes are made with 18.1.x): LLVM_BIN, else the usual install folders
for d in "${LLVM_BIN:-}" /usr/lib/llvm-18/bin /opt/homebrew/opt/llvm@18/bin /usr/local/opt/llvm@18/bin; do
  if [ -n "$d" ] && [ -x "$d/clang" ]; then PATH=$d:$PATH; break; fi
done
clang --version 2>/dev/null | grep -q 'version 18\.' || { echo "error: LLVM 18 clang not found (install clang-18 lld-18 llvm-18, or set LLVM_BIN); clang on PATH: $(clang --version 2>&1 | head -1)" >&2; exit 1; }
N=${1:-meter}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
F="--target=armv7em-none-eabi -mcpu=cortex-m4 -mthumb -mfloat-abi=soft -Os -ffreestanding -fno-builtin -nostdlib -Wall -Wextra -Wno-unused-parameter -fno-common -fno-jump-tables"
clang $F ${ADDON_CFLAGS:-} -c $N.c -o $T/$N.o
ld.lld -e CFG -T link.ld $T/$N.o -o $T/${N}_cave.elf
llvm-objcopy -O binary $T/${N}_cave.elf ${N}_cave.bin
llvm-nm $T/${N}_cave.elf | awk '$2=="T"||$2=="t"||$2=="R"||$2=="r"||$2=="D"{print $3, $1}' \
  | grep -E '^(CFG|poll_hook|dlg_hook|hf_hook|key_hook|meter_dbm|meter_x|meter_label|scope_h|recentre|wf_key|fill_hook|bg_hook|tpl_hook|rs_fill|kf_fill|bs_module|th_module|pp_module|th_pal|th_bi565|th_bim565|th_map|TH_API|side_ptt|side_pass|ptt_target|side_dark|fn_open|fn_sel|fn_key|F6_PROP|FONTC|lcd_fill|sk_module|dlgbox_hook|hdr_add|lv_name|bat_text|bat_vtext|pd_recv|bt_post|pd_module|band_init|band_fill|band_apply|logo_draw|long0_eat) ' > ${N}_cave.sym
llvm-nm $T/${N}_cave.elf | awk '$2=="d"||$2=="b"||$2=="D"||$2=="B"' > $T/data.txt
if [ -s $T/data.txt ]; then echo "error: the add-on must not have writable data (state lives at ADDON_RAM)"; cat $T/data.txt; exit 1; fi
cat ${N}_cave.sym; ls -l ${N}_cave.bin
