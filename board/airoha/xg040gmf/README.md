# XG040 GMF (AN7583) chainloader v3 — board package

规范板级名：**`xg040gmf`**（MF 线）；MD 线 = `xg040gmd`，5855f 线 = `fh5855f`。
三线各自一个板级目录，互不覆盖；构建机上的公共网页源每次只放当前要编译的那条线。

## 架构

原厂 mtd0 签名 bootloader **一个字节都不改**；原厂 bootcmd 加载 mtd2 的
HDR2+FIT chainloader。chainloader 是带 uIP 网页刷机的 U-Boot，倒计时结束后
读 mtd3 的 Linux FIT 引导系统。

## 分区表（v3，与 5855f / MD 不通用）

| mtd | label | offset | size | content |
|---:|---|---|---|---|
| 0 | bootloader | `0x0000000` | 0x80000 | stock BL2+FIP, do not write |
| 2 | chainloader | `0x00C0000` | 0x100000 | HDR2+FIT web U-Boot |
| 3 | kernel | `0x01C0000` | 0x480000 | Linux FIT |
| 4 | rootfs | `0x0640000` | 0x2400000 | bare squashfs |
| 5 | reserve | `0x2A40000` | 0x500000 | UBI config |
| 6 | bosa | `0x2F40000` | 0x40000 | vendor data |
| 7 | ri | `0x2F80000` | 0x40000 | vendor calibration |
| 8 | rootfs_data | `0x2FC0000` | 0xB400000 | UBI overlay / data |

## Files

- `../../configs/an7583_nokia_xg-040g-mf_defconfig` - board config.
- `../../arch/arm/dts/an7583-nokia-xg-040g-mf.dts` - U-Boot embedded DTB.
- `index.html` - web flasher page, **same UI style as MD v4**: green selected
  card, upgrade result shown inline below the progress bar (blue/bold on
  success, red/bold on failure). Cards describe the MF v3 layout only.
- `build-linux-fit-mf-serdes.py` - rebuilds the kernel FIT with the factory
  `srds*` / `rfb_cfg` bootargs; without them AN7583 panics in
  `ECNT_SERDES_CFG_PROBE` (`strlen(NULL)`).

## Build

```sh
make O=build-gmf an7583_nokia_xg-040g-mf_defconfig
# copy board/airoha/xg040gmf/index.html to uip/apps/webserver/httpd-fs/index.html first
cd uip/apps/webserver && perl makefsdata && cd ../..
make O=build-gmf CROSS_COMPILE=aarch64-linux-gnu- -j6
python3 tmp/mtdnl/build-linux-fit-mf-serdes.py
```

`makefsdata` does not reliably track `index.html` changes — always regenerate
it manually. Keep backup HTML files outside `uip/apps/webserver/httpd-fs/`.

## Status

Static build + self-check passed. Kernel serdes panic fixed and confirmed gone
on real hardware; rootfs mount after the flasher rewrite remains to be
re-verified. No whole-image packaging or flashing by the assistant.
