#!/bin/sh
# RAM-boot artifacts for the GMF SDK U-Boot.
#
# Constraints discovered on the real board (2026-11-26):
#   - the vendor U-Boot has NO `go` command; only bootm can transfer control
#   - bootm has three paths: XIP / Loading / Uncompressing, chosen by comparing
#     the image's load address against where the payload currently sits
#   - load == current payload address -> XIP (no copy) -> must point at real code
#   - load != current payload address -> Loading (copy) -> must not overlap
#
# So:
#   go40 : load=entry=0x81800040 (payload already there, XIP lands on code)
#   raw  : load=entry=0x81840000 (far away, plain copy, no overlap)
#   raw2 : load=entry=0x81A00000 (even further, in case 0x81840000 is reserved)
set -eu

ROOT=/mnt/build2/xg040/uboot23
OUT=$ROOT/out-gmf-sdk
BIN=$ROOT/build-gmf/u-boot.bin
NAME="GMF XG-040G-MF SDK http U-Boot"
VER="2026.11.26"

[ -f "$BIN" ] || { echo "missing $BIN" >&2; exit 1; }
cd "$OUT"

cp "$BIN" gmf-sdk-go.bin

mk() {
	addr=$1; tag=$2
	mkimage -A arm64 -O u-boot -T kernel -C none \
		-a "$addr" -e "$addr" \
		-n "$NAME $VER ($tag)" \
		-d "$BIN" "gmf-sdk-$tag.uimg" >/dev/null
}

# payload sits at 0x81800040 after tftpboot; point straight at it (XIP path)
mk 0x81800040 go40
# copy path, target far from both header and payload
mk 0x81840000 raw
mk 0x81A00000 raw2

echo "=== artifacts ==="
for f in gmf-sdk-go.bin gmf-sdk-go40.uimg gmf-sdk-raw.uimg gmf-sdk-raw2.uimg; do
	[ -f "$f" ] || continue
	printf '%-22s %8d  %s\n' "$f" "$(stat -c%s $f)" "$(md5sum $f | cut -d' ' -f1)"
done
echo
for f in gmf-sdk-go40.uimg gmf-sdk-raw.uimg gmf-sdk-raw2.uimg; do
	echo "--- $f ---"
	mkimage -l "$f" | grep -E 'Load Address|Entry Point'
done
