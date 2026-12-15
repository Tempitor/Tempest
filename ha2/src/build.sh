#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
#
# Build Tempest HA2 from your own stock firmware.
#   usage: ./build.sh /path/to/HA2_appV1.00.07.007_1111.bin [OUTDIR] [--test]
# Default: the release (see the lines below), checked against its sha256. Test build with your own label:
#   TEMPEST_REV=D100 ./build.sh ... -> OUTDIR/HA2_D100_V1.00.07.007.bin, version text "V 1.00.07 D100", no sha check.
# --test also runs the emulator checks (tools/verify_ha2.py, unicorn + capstone).
set -e
STOCK=${1:?usage: build.sh HA2_appV1.00.07.007_1111.bin [OUTDIR] [--test]}
OUT=out; TEST=0
for a in "$2" "$3"; do case "$a" in --test) TEST=1;; "") ;; *) OUT=$a;; esac; done
HERE=$(cd "$(dirname "$0")" && pwd); S=$HERE
STOCK=$(cd "$(dirname "$STOCK")" && pwd)/$(basename "$STOCK")
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
# Tempest HA2 v1.2.1: the default build of this folder (REV is its internal build number; it also sets the
# state magic). The release is written as HA2_appV1.00.07.007_Tempest-v1.2.1.bin.
REV=${TEMPEST_REV:-P007}; export TEMPEST_REV=$REV
TEMPEST_SEMVER=${TEMPEST_SEMVER:-v1.2.1}
RELEASE_SHA=bccc14b7fcc68cc8932f91eea74aa430c0aa947e31658d7c03babfa4d9ca71a9
# Release build (TEMPEST_REV, TEMPEST_SEMVER=vX.Y.Z) -> HA2_appV1.00.07.007_Tempest-vX.Y.Z.bin, Radio Information "Tempest v1.2.0",
# boot logo "v1.2.0 (V1.00.07.007)" (with "stock " it would not fit the 160 px screen), state magic 'TP01'. Test builds (Dnnn) are unchanged.
LABEL=$REV
case $REV in P*) LABEL=${TEMPEST_SEMVER:?P builds need TEMPEST_SEMVER=vX.Y.Z}; export TEMPEST_SEMVER;; *) unset TEMPEST_SEMVER;; esac
MAGIC=$(python3 -c 'import sys; r = sys.argv[1]; print("0x%08xu" % int.from_bytes(b"T" + r[:1].encode() + r[2:].encode(), "little"))' "$REV")
sha() { python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }

echo "== logo, add-on ($LABEL)"
(cd "$S" && python3 tools/gen_logo.py "$LABEL" >/dev/null)
ADDON_CFLAGS="-DTMAGIC=$MAGIC" sh "$S/addon/make_addon.sh" tempest > "$OUT/clang.log" 2>&1 \
  || { cat "$OUT/clang.log" >&2; echo "FAIL: clang build (compiler output above)" >&2; exit 1; }
rm -f "$OUT/clang.log"
echo "== patch stock"
case $REV in P*) B="$OUT/HA2_appV1.00.07.007_Tempest-$LABEL.bin";; *) B="$OUT/HA2_${REV}_V1.00.07.007.bin";; esac
(cd "$S" && python3 tools/build_ha2.py "$STOCK" "$B" >/dev/null)
got=$(sha "$B")
echo "  built $(basename "$B")  $got"
if [ $TEST = 1 ]; then
  echo "== tests"
  (cd "$S" && python3 tools/verify_ha2.py "$STOCK" "$B" > "$OUT/test.log" 2>&1) && tail -1 "$OUT/test.log" \
    || { tail -30 "$OUT/test.log"; echo "FAIL: verify_ha2.py" >&2; exit 1; }
fi
if [ "$REV" = P007 ]; then
  [ "$got" = "$RELEASE_SHA" ] || { echo "FAIL: $(basename "$B") sha256 $got, expected $RELEASE_SHA" >&2; exit 1; }
  echo "Built $B (identical to release ha2-v1.2.1)."
fi
