# XG040 GMD (AN7581) chainloader v4

规范板级名：**`xg040gmd`**（MD 线）；MF 线 = `xg040gmf`，5855f 线 = `fh5855f`。
三线各自一个板级目录，互不覆盖。

Layered boot for XG-040G-MD. The stock signed bootloader in mtd0 is **never
modified**; its stock bootcmd (`flash imgread c0000 2048;bootm`) loads our
HDR2+FIT chainloader from mtd2. The chainloader is a U-Boot with a uIP web
flasher; it boots the kernel in mtd3 after the countdown.

## Partition layout (6 MTD partitions)

| mtd | label | offset | size | content |
|---:|---|---|---|---|
| 0 | bootloader | `0x0000000` | 0x80000 | stock U-Boot, do not touch |
| 1 | romfile | `0x0080000` | 0x40000 | factory flag |
| 2 | chainloader | `0x00C0000` | 0x100000 | HDR2+FIT web U-Boot |
| 3 | kernel | `0x01C0000` | 0x600000 | HDR2+FIT Linux 6.6.23 |
| 4 | rootfs | `0x07C0000` | 0x2800000 | bare squashfs |
| 5 | data | `0x2FC0000` | 0xBBE0000 | single UBI container, 4 volumes |

## Files

- `../../configs/an7581_xg040_md_defconfig` - board config; bootcmd reads 0x600000 from mtd3.
- `../../arch/arm/dts/an7581-xg040-md.dts` - U-Boot embedded DTB, same 6-partition table.
- `index.html` - web flasher page: 6 partition cards, green highlight on the selected card.
- `build-chainloader-fit-md.py` - wraps the compiled U-Boot into the HDR2+FIT mtd2 image.
- `build-linux-fit-md.py` - rebuilds a standards-compliant kernel FIT (fixes U-Boot `err=-42`
  caused by a private FIT missing the mandatory root `description` property).

The web flasher allowlist in `arch/arm/mach-airoha/ecnt_image.c` includes `data`
in this commit so mtd5 can be written from the web UI.

## Build

```sh
# 1. board config (once)
make O=build-md an7581_xg040_md_defconfig

# 2. web page -> httpd-fsdata.c, then compile
#    makefsdata does NOT track index.html changes reliably.
cd uip/apps/webserver && perl makefsdata && cd ../..
make O=build-md CROSS_COMPILE=aarch64-linux-gnu- -j6

# 3. HDR2+FIT mtd2 image
python3 tmp/mtdnl/build-chainloader-fit-md.py
```

`CROSS_COMPILE` is required; without it the host gcc is used and fails with
`bad value 'armv8-a+crc' for -march=`. Keep backup files outside
`uip/apps/webserver/httpd-fs/` or `makefsdata` will embed them in the page.

## V4 changes

1. Web flasher can write `data` (mtd5) - previously rejected with
   `partition 'data' is not writable by web flasher`.
2. Selected partition card uses a green background (`#B9F6C8`).
3. Version stamp bumped to v4 in the FIT root description and output filename.
4. Upgrade result is shown inline below the progress bar (blue/bold for success,
   red/bold for failure) instead of replacing the page with success.html/fail.html.

## Status

Build and static checks pass. Not tested on hardware, not packaged into a
complete firmware image, and no flashing was performed by this repository.
