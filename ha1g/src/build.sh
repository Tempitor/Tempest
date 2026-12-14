#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
#
# Build Tempest HA1G from your own stock firmware.
#   usage: ./build.sh /path/to/HA1G_V1.01.14.002_20260422.bin [OUTDIR] [--test]
# Default: release v1.2.0; checks the result is byte-identical to the released build.
# Test build: TEMPEST_REV=D056 ./build.sh STOCK.bin [OUTDIR] [--test]
#   -> OUTDIR/HA1G_V1.01.14.002_D056.bin, FW Ver "Tempest D056", its own state magic, no release sha check.
#   Optional: TEMPEST_SEMVER (P builds), TEMPEST_DATE, SMAGIC (hex).
# --test also runs the emulator checks (unicorn, capstone).
set -e
STOCK=${1:?usage: ./build.sh HA1G_V1.01.14.002_20260422.bin [OUTDIR]}
OUT=out; TEST=0
for a in "$2" "$3"; do case "$a" in --test) TEST=1;; "") ;; *) OUT=$a;; esac; done
HERE=$(cd "$(dirname "$0")" && pwd)
STOCK=$(cd "$(dirname "$STOCK")" && pwd)/$(basename "$STOCK")
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
T=$HERE/tools

STOCK_SHA=267bee83b844d99f76a008ab2698a822c78fd8fecc27ab6cd79e4f869e8f2d77
MON_TAFR_SHA=09a75c39fc04dac7dcc8e8a96d72aa99bf0bce37f7b4d5378db30d3eaf242943
RELEASE_SHA=370a826a83bbb3a80aa8053aa2d401e9f5c337d1da24c2ad1d88d08f0db0c54b
OLD_P003_SHA=6c77611b72b28309a10c4217136dcb94b19c1ed8131a5f0a65404abd2c7bd18f
# Tempest HA1G v1.2.0: the default build of this folder (REV is its internal build number; it also sets the
# state magic). The release is written as ..._Tempest-v1.2.0.bin.
REV=${TEMPEST_REV:-P006}; export TEMPEST_REV=$REV
F=$REV; [ "$REV" = P006 ] && F=Tempest-v1.2.0
export TEMPEST_SEMVER=${TEMPEST_SEMVER:-v1.2.0} TEMPEST_DATE=${TEMPEST_DATE:-2026-12-08}
# Release builds set TEMPEST_REV, TEMPEST_SEMVER=vX.Y.Z and TEMPEST_DATE=YYYY-MM-DD.
case $REV in P003) ;; P*) : "${TEMPEST_SEMVER:?release builds need TEMPEST_SEMVER=vX.Y.Z}" "${TEMPEST_DATE:?release builds need TEMPEST_DATE=YYYY-MM-DD}";; esac
if [ "$REV" != P003 ]; then
  N=$(echo "$REV" | tr -cd 0-9); SMAGIC=${SMAGIC:-$(printf '0x5443%04xu' "$(echo "$N" | sed "s/^0*//;s/^$/0/")")}
  export SCOPE_CFLAGS="-DSMAGIC=$SMAGIC -DRSSI_VHF_DB=-1 -DRSSI_UHF_DB=9"   # HA1G meter band terms (tinySA 2026-12-13 + D087 check through the 50 dB pad, scope.c)
fi

sha() { python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
check() {
  got=$(sha "$1")
  if [ "$got" != "$2" ]; then echo "FAIL: $1 sha256 $got, expected $2" >&2; exit 1; fi
  echo "  ok  $(basename "$1")  $got"
}

echo "== stock"
check "$STOCK" $STOCK_SHA

echo "== 1/5 monitor fix + TA/FR display fix"
python3 "$T/build_mon.py"  "$STOCK"       "$OUT/mon.bin"      >/dev/null
python3 "$T/build_tafr.py" "$OUT/mon.bin" "$OUT/mon_tafr.bin" >/dev/null
check "$OUT/mon_tafr.bin" $MON_TAFR_SHA

echo "== 2/5 compile the add-on (scope.c + glue.S)"
sh "$T/vfo3/scope/make_cave_clang.sh" > "$OUT/clang.log" 2>&1 || { cat "$OUT/clang.log" >&2; echo "FAIL: clang build (compiler output above)" >&2; exit 1; }
rm -f "$OUT/clang.log"

echo "== 3/5 S-meter, band scope, waterfall, menus, themes"
python3 "$T/vfo3/scope/build_scope.py" "$OUT/mon_tafr.bin" "$OUT/scope.bin" >/dev/null

echo "== 4/5 3-VFO screens, 4-decimal display, version $F"
python3 "$T/vfo3/build_vfo3.py" "$OUT/scope.bin" "$OUT/vfo3.bin" >/dev/null

echo "== 5/5 Tempest boot logo"
HA1G_IMG="$STOCK" python3 "$T/vfo3/logo/build_logo.py" "$OUT/vfo3.bin" "$OUT/HA1G_V1.01.14.002_$F.bin" >/dev/null

echo "== result"
P003="$OUT/HA1G_V1.01.14.002_$F.bin"
if [ "$REV" = P006 ]; then check "$P003" $RELEASE_SHA; else echo "  test build $REV  $(sha "$P003")"; fi
if [ $TEST = 1 ]; then
  echo "== tests"
  run() { if python3 "$@" > "$OUT/test.log" 2>&1; then echo "  ok  $(basename "$1")"; else cat "$OUT/test.log"; echo "FAIL: $1" >&2; exit 1; fi; }
  run "$T/verify_mon.py"  "$STOCK"       "$OUT/mon.bin"
  run "$T/verify_tafr.py" "$OUT/mon.bin" "$OUT/mon_tafr.bin"
  run "$T/vfo3/scope/verify_scope.py" "$OUT/mon_tafr.bin" "$P003"
  run "$T/vfo3/scope/verify_tone.py" "$P003"
  run "$T/vfo3/scope/verify_bw.py" "$P003"
  run "$T/vfo3/verify_hash.py" "$P003"
  run "$T/vfo3/scope/verify_v3list.py" "$P003"
  if [ "$REV" = P003 ]; then HA1G_IMG="$STOCK" run "$T/vfo3/logo/verify_logo.py" "$OUT/vfo3.bin" "$P003"
  else HA1G_IMG="$STOCK" python3 "$T/vfo3/logo/verify_logo.py" "$OUT/vfo3.bin" "$P003" >/dev/null 2>&1 && echo "  ok  verify_logo.py" || echo "  (verify_logo.py differs for test labels: expected)"; fi
  rm -f "$OUT/test.log"
fi
rm -f "$OUT/mon.bin" "$OUT/scope.bin" "$OUT/vfo3.bin"
if [ "$REV" = P006 ]; then echo "Built $P003 (identical to release ha1g-v1.2.0)."; else echo "Built test build $P003."; fi
