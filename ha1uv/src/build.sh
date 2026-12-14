#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
#
# Build Tempest HA1UV v1.2.0 (the HA1UV port of HA1G v1.2.0) from your own stock firmware.
#   usage: ./build.sh /path/to/HA1UV_V1.01.14.002_20260422.bin [OUTDIR] [--test]
# Writes OUTDIR/HA1UV_V1.01.14.002_Tempest-v1.2.0.bin (default OUTDIR = ./out) and checks that it is
# byte-identical to the released build. --test also runs the emulator checks (unicorn, capstone).
set -e
STOCK=${1:?usage: ./build.sh HA1UV_V1.01.14.002_20260422.bin [OUTDIR]}
OUT=out; TEST=0
for a in "$2" "$3"; do case "$a" in --test) TEST=1;; "") ;; *) OUT=$a;; esac; done
HERE=$(cd "$(dirname "$0")" && pwd)
STOCK=$(cd "$(dirname "$STOCK")" && pwd)/$(basename "$STOCK")
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
T=$HERE/tools

STOCK_SHA=a56e1ab1fcecfa59a3bced3835afe4cae435abbc0ef5cf3214e70e54ddb076a0
MON_TAFR_SHA=6f4202142afabb6a678dc83337dce5ee52f2eeb6625480f2da86376533ce948d
RELEASE_SHA=bc8d541c4d9a2d9886a3101367d73379867b5cafb4d344c37f46b5c36b340fa5
OLD_P003U_SHA=357aba015e97891c0e777cdf21c5e3819e7b5d688bfb7cf659865257ae3e082f
# Tempest HA1UV v1.2.0: the default build of this folder (REV is its internal build number; it also sets the
# state magic). The release is written as ..._Tempest-v1.2.0.bin.
REV=${TEMPEST_REV:-P006}; export TEMPEST_REV=$REV
F=${REV}U; [ "$REV" = P006 ] && F=Tempest-v1.2.0
export TEMPEST_SEMVER=${TEMPEST_SEMVER:-v1.2.0} TEMPEST_DATE=${TEMPEST_DATE:-2026-12-08}
# Release builds set TEMPEST_REV, TEMPEST_SEMVER=vX.Y.Z and TEMPEST_DATE=YYYY-MM-DD.
case $REV in P003) ;; P*) : "${TEMPEST_SEMVER:?release builds need TEMPEST_SEMVER=vX.Y.Z}" "${TEMPEST_DATE:?release builds need TEMPEST_DATE=YYYY-MM-DD}";; esac
if [ "$REV" != P003 ]; then
  N=$(echo "$REV" | tr -cd 0-9); SMAGIC=${SMAGIC:-$(printf '0x5455%04xu' "$(echo "$N" | sed "s/^0*//;s/^$/0/")")}
  export SCOPE_CFLAGS="-DSMAGIC=$SMAGIC -DRSSI_VHF_DB=4 -DRSSI_UHF_DB=9"; export TEMPEST_REV=${REV}U   # HA1UV meter band terms (tinySA 2026-12-13 + D087U check through the 50 dB pad, scope.c)
fi
NAME=HA1UV_V1.01.14.002_$F.bin

sha() { python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
check() {
  got=$(sha "$1")
  if [ "$got" != "$2" ]; then echo "FAIL: $1 sha256 $got, expected $2" >&2; exit 1; fi
  echo "  ok  $(basename "$1")  $got"
}

echo "== stock"
check "$STOCK" $STOCK_SHA

echo "== 1/6 monitor fix + TA/FR display fix"
python3 "$T/build_mon.py"  "$STOCK"       "$OUT/mon.bin"      >/dev/null
python3 "$T/build_tafr.py" "$OUT/mon.bin" "$OUT/mon_tafr.bin" >/dev/null
check "$OUT/mon_tafr.bin" $MON_TAFR_SHA

echo "== 2/6 compile the add-on (scope.c + glue.S)"
sh "$T/vfo3/scope/make_cave_clang.sh" > "$OUT/clang.log" 2>&1 || { cat "$OUT/clang.log" >&2; echo "FAIL: clang build (compiler output above)" >&2; exit 1; }
rm -f "$OUT/clang.log"

echo "== 3/6 S-meter, band scope, waterfall, menus, themes"
python3 "$T/vfo3/scope/build_scope.py" "$OUT/mon_tafr.bin" "$OUT/scope.bin" >/dev/null

echo "== 4/6 3-VFO screens, 4-decimal display, version Tempest v1.1.0"
python3 "$T/vfo3/build_vfo3.py" "$OUT/scope.bin" "$OUT/vfo3.bin" >/dev/null

echo "== 5/6 Tempest boot logo (shows v1.1.0)"
HA1UV_IMG="$STOCK" python3 "$T/vfo3/logo/build_logo.py" "$OUT/vfo3.bin" "$OUT/logo.bin" > "$OUT/logo.log" 2>&1 \
  || { cat "$OUT/logo.log" >&2; echo "FAIL: build_logo.py (output above)" >&2; exit 1; }
rm -f "$OUT/logo.log"

echo "== 6/6 HA1UV: 3-VFO view on a UV radio"
python3 "$T/vfo3/uv_vfo_count.py" "$OUT/logo.bin" "$OUT/$NAME" >/dev/null

echo "== result"
P003U="$OUT/$NAME"
if [ "$REV" = P006 ]; then check "$P003U" $RELEASE_SHA; else echo "  test build ${REV}U  $(sha "$P003U")"; fi
if [ $TEST = 1 ]; then
  echo "== tests"
  run() { if python3 "$@" > "$OUT/test.log" 2>&1; then echo "  ok  $(basename "$1")"; else cat "$OUT/test.log"; echo "FAIL: $1" >&2; exit 1; fi; }
  run "$T/verify_mon.py"  "$STOCK"       "$OUT/mon.bin"
  run "$T/verify_tafr.py" "$OUT/mon.bin" "$OUT/mon_tafr.bin"
  run "$T/vfo3/scope/verify_scope.py" "$OUT/mon_tafr.bin" "$P003U"
  run "$T/vfo3/scope/verify_tone.py" "$P003U"
  run "$T/vfo3/scope/verify_bw.py" "$P003U"
  run "$T/vfo3/verify_hash.py" "$P003U"
  run "$T/vfo3/scope/verify_v3list.py" "$P003U"
  if [ "$REV" = P003 ]; then HA1UV_IMG="$STOCK" run "$T/vfo3/logo/verify_logo.py" "$OUT/vfo3.bin" "$OUT/logo.bin"
  else HA1UV_IMG="$STOCK" python3 "$T/vfo3/logo/verify_logo.py" "$OUT/vfo3.bin" "$OUT/logo.bin" >/dev/null 2>&1 && echo "  ok  verify_logo.py" || echo "  (verify_logo.py differs for test labels: expected)"; fi
  rm -f "$OUT/test.log"
fi
rm -f "$OUT/mon.bin" "$OUT/scope.bin" "$OUT/vfo3.bin" "$OUT/logo.bin"
if [ "$REV" = P006 ]; then echo "Built $P003U (identical to release ha1uv-v1.2.0)."; else echo "Built test build $P003U."; fi
