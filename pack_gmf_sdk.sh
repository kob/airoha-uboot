#!/bin/sh
# Pack the GMF (Airoha SDK) http U-Boot into RAM-test images.
set -eu

ROOT=/mnt/build2/xg040/uboot23
OUT=$ROOT/out-gmf-sdk
BIN=$ROOT/build-gmf/u-boot.bin
LOADADDR=0x81800000
ENTRY=0x81800000
NAME="GMF XG-040G-MF SDK http U-Boot"
VER="2026.11.26"

[ -f "$BIN" ] || { echo "missing $BIN" >&2; exit 1; }
mkdir -p "$OUT"
cd "$OUT"
cp "$BIN" u-boot.bin
cp "$ROOT/build-gmf/u-boot.dtb" u-boot.dtb 2>/dev/null || true
cp "$ROOT/build-gmf/.config" defconfig.used

# legacy uImage
mkimage -A arm64 -O u-boot -T kernel -C none \
	-a "$LOADADDR" -e "$ENTRY" \
	-n "$NAME $VER" \
	-d "$BIN" gmf-sdk-http.uimg >/dev/null
echo "uImage: $(stat -c%s gmf-sdk-http.uimg) bytes"

# FIT
cat > gmf-sdk-http.its <<'EOF'
/dts-v1/;

/ {
	description = "GMF XG-040G-MF SDK http U-Boot (RAM test)";
	#address-cells = <1>;

	images {
		uboot {
			description = "Airoha SDK U-Boot 2023 + uIP httpd";
			data = /incbin/("u-boot.bin");
			type = "standalone";
			arch = "arm64";
			os = "u-boot";
			compression = "none";
			load = <0x81800000>;
			entry = <0x81800000>;
			hash-1 {
				algo = "sha256";
			};
		};
	};

	configurations {
		default = "config-1";
		config-1 {
			description = "GMF SDK http U-Boot";
			uboot = "uboot";
		};
	};
};
EOF
mkimage -f gmf-sdk-http.its gmf-sdk-http.itb >/dev/null
echo "FIT:    $(stat -c%s gmf-sdk-http.itb) bytes"

lzma -k -f u-boot.bin && mv u-boot.bin.lzma u-boot.lzma

echo
echo "=== artifacts ==="
for f in u-boot.bin u-boot.lzma gmf-sdk-http.uimg gmf-sdk-http.itb; do
	[ -f "$f" ] && printf '%-24s %8d  %s\n' "$f" "$(stat -c%s $f)" "$(md5sum $f | cut -d' ' -f1)"
done
echo
mkimage -l gmf-sdk-http.uimg
