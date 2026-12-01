# FH5855F (AN7581, 6.6.23) chainloader v3 — 静态件交付

> 规范板级名：**`fh5855f`**（5855f 线）；MF 线 = `xg040gmf`，MD 线 = `xg040gmd`。
> 三线各自一个板级目录，互不覆盖。

> 2026-11-30 ｜ 状态：**编译 + 静态自检全绿，未真机验证，未刷机**
> 本件含三件套：mtd2 chainloader + mtd3 Linux 6.6.23 标准 FIT + mtd4 rootfs，配套 v3 重排分区。
> 用户要求"连 6.6.23 kernel/verity 一起解决"——本件给出完整 v3 静态交付，verity 绕过机制见 §六。

## 一、这是什么

和 MF/MD 同构的分层引导，但 5855f 是 **AN7581 + 原厂 Linux 6.6.23 + Airoha 私有 HDR2 FIT**，比 MF/MD 多一层 kernel 重建：

1. **原厂 mtd0 bootloader 一个字节都不动**（含 env）。原厂签名链覆盖整个 mtd0，任何改动（哪怕只改 env 的 root 串）都会导致串口无输出/拒启——用户实测 noverity 版即为明证。
2. 原厂 bootcmd `ldkernel;bargsenv;bootm` 自动去 mtd2(0x300000, KernelA) 读 **标准 HDR2+FIT chainloader** 并 bootm。
3. chainloader 是一颗带 uIP 网页刷机的 U-Boot：倒计时期间按 reset 进 web recovery，倒计时结束自动读 mtd3 kernel 引导 6.6.23 系统。
4. mtd3 kernel 用**标准紧凑 FIT**（原厂 KernelB 的 6.6.23 LZMA + 板级 DTB 改 mtdblock4）。

- 芯片：Airoha **AN7581**
- 内核：原厂 **Linux 6.6.23**（从 KernelB 分区提取，SDK LZMA 解压重压，逐字节保真）
- 与 MF/MD 的区别：分区表布局不同（5855f flash 0xEC00000 = 236MB），kernel 需从私有 FIT 提取重建，且原厂有 dm-verity（root=/dev/dm-0）。

## 二、为什么 mtd0 不能改（verity/签名结论）

| 尝试 | 结果 | 结论 |
|---|---|---|
| `5585f_bootloader_noverity_v2.bin`（仅改 env CRC + root 串，CRC32 正确） | 用户实测**串口完全无输出** | secure boot 签名链覆盖整个 mtd0，改任意字节即拒启 |

- 原厂 mtd0 env 实际内容：`bootcmd=ldkernel;bargsenv;bootm`、`root=/dev/dm-0`、
  `loadaddr=0x81800000`、`soc=an7581`、`baudrate=115200`、`bootdelay=1` 等基础项。
- **env 里没有 srds*/rfb_cfg 任何变量**，`bargsenv` 命令会在运行时拼接这些参数。
- 因此本件**完全不碰 mtd0**，chainloader 走 mtd2。

## 三、v3 分区布局（重排，原 apps/framework/factory 不保留）

| mtd | label | 起始 | 大小 | 说明 |
|---:|---|---|---|---|
| 0 | bootloader | 0x0 | 0x280000 | **原厂签名件，严禁刷** |
| 1 | bootflag | 0x280000 | 0x80000 | 原厂标志 |
| 2 | chainloader | 0x300000 | 0x100000 | **刷 chainloader-5855f-v3.bin** |
| 3 | kernel | 0x400000 | 0x600000 | **刷 kernel-5855f-v3.bin** |
| 4 | rootfs | 0xA00000 | 0x2800000 | **刷 rootfs-5855f-v3.bin（40M）** |
| 5 | reserve | 0x3200000 | 0x500000 | 原 apps 区纳入，占位 |
| 6 | bosa | 0x3700000 | 0x40000 | |
| 7 | ri | 0x3740000 | 0x40000 | |
| 8 | rootfs_data | 0x3780000 | 0xB480000 | 原 framework/factory 纳入 |
| — | end | 0xEC00000 | — | 连续无重叠，与原厂总容量一致 |

> ⚠ 原厂 apps(0x5F00000)/frameworka/frameworkb/factory 被重排覆盖，**其中数据不保留**。

## 四、产物与 md5

| 文件 | 大小 | md5 | 说明 |
|---|---:|---|---|
| `chainloader-5855f-v3.bin` | 314,164 B (`0x4CB34`) | `db679d8d9f5d341d6cf613faf43ab5db` | **刷 mtd2**（HDR2+标准FIT） |
| `kernel-5855f-v3.bin` | 5,948,440 B (`0x5AC418`) | `b11228740d1a3de70a6856a0371c9671` | **刷 mtd3**（HDR2+标准FIT，6.6.23，v3 分区表） |
| `rootfs-5855f-v3.bin` | 41,943,040 B (`0x2800000`) | `e2522614dfb5673be8f35310978b34f5` | **刷 mtd4**（原厂 squashfs 原样，未改） |
| `u-boot.bin` | 871,304 B | `5bd383f77a9132ee85a654e27d43ad7a` | 编译出的 web U-Boot（chainloader 的 kernel payload） |

**chainloader FIT 内部**：fdt@1 = 原厂板级 DTB 15,917 B（bootargs 已改 mtdblock4），
kernel@1 = U-Boot SDK-LZMA 288,955 B（sha1 `d129ed7b926bb5db9e601939412204f3e712642b`），
load/entry `0x81E00000`，FIT totalsize `0x4AA34`，无 filesystem@1。

**kernel FIT 内部**：fdt@1 = 板级 DTB 15,773 B（md5 `5a36765588e787e4123ff7d083c42f72`，
**分区表已改为 v3**：两处 partitions 节点均为 chainloader/kernel/rootfs/reserve/bosa/ri/rootfs_data，
原厂 KernelA/RootfsA/apps/framework/factory 标签已全部移除），
kernel@1 = 6.6.23 SDK-LZMA 5,923,396 B（usize=19,886,592，sha1 `edac39c2a23d9332515a136a2c8b5b816dcdc0b9`），
load/entry `0x80088000`，FIT totalsize `0x5AA318`，bootargs=`console=ttyS0,115200 earlycon root=/dev/mtdblock4 ro`。

两个 FIT 的 dumpimage 结构、v3 分区表、bootargs、FIT totalsize 与文件边界均静态校验通过。

> ⚠ **关键修正（同 MF 教训）**：初版 kernel FIT 的 DTB 保留了原厂分区表
> （`KernelA@300000`/`RootfsA@900000`/`KernelB@3100000`…），会导致内核起来后
> `mtdblock4` 指向 KernelB、rootfs 挂错而失败。已用 `scripts/patch5855dts.py`
> 把 DTB 里**两处** partitions 节点改为 v3（与 chainloader 内嵌 DTS 一致），重打包。
> 校验：FIT 内 `chainloader@300000`/`kernel@400000`/`rootfs@a00000` 各 2 处，
> 原厂分区标签计数全为 0，`mtdblock3` 计数为 0。

## 五、6.6.23 kernel 从私有 FIT 提取重建过程

1. 源：`mtd4-KernelB.bin`（HDR2 @0x2000 + Airoha 私有 FIT @0x2100）。
2. dumpimage 解析：kernel LZMA `0x5a6c3c`@`0x4000`，usize=-1（**SDK EOPM 流**，Python lzma 解不开）。
3. 用 SDK `lzma d` 解压到 raw 19,886,592 B，再 `lzma e -d23` 重压为已知 usize 的 SDK-LZMA（5,923,396 B）。内核**逐字节保真**，仅压缩流重做。
4. 用原厂 KernelA 板级 DTB（15,917 B）改 `mtdblock3 → mtdblock4`，配标准紧凑 FIT 输出。
5. 注意：**必须走标准紧凑 FIT**。原厂私有 FIT 的 totalsize/off_struct 不可信，直接 bootm 会 `err=-22`。

## 六、verity 是怎么"一起解决"的

- 原厂 env `root=/dev/dm-0` 依赖 device-mapper verity：squashfs 本体按扇区验签后挂成 dm-0。
- 本件绕开 dm-verity：**chainloader 的 bootcmd 不含 bargsenv**，直接
  `mtd read kernel 0x81800000 0 0x600000 && bootm 0x81802100`；
  kernel FIT 的 DTB 里写死 `root=/dev/mtdblock4 ro`，bootm 用 FDT bootargs 使 cmdline 来自 DTB。
- chainloader `.config` 中 `# CONFIG_USE_BOOTARGS is not set` 且 `CONFIG_ENV_IS_NOWHERE=y`，
  env bootargs 为 NULL → fdt_chosen() 不覆写 → DTB bootargs 生效（与 MF 已验证机制一致）。
- 效果：正常挂载原厂 squashfs（已是 hsqs，未改），不触发 dm-0 验签，且 mtd0 保持原厂不动。

### 关于 MF 的 serdes panic 是否会在 5855f 重演

- MF（AN7583）曾因 cmdline 缺 `srds*/rfb_cfg` 导致 `ECNT_SERDES_CFG_PROBE` NULL panic，
  根因是 MF env 里有这些参数、由 bootargs_init 拼进 cmdline，chainloader 没调该函数。
- **5855f 取证**：原厂 mtd0 env 里**完全没有** srds*/rfb_cfg 变量，原厂 KernelA DTB 的 bootargs
  也不含这些参数。说明 5855f 的 6.6.23 内核不依赖 bootargs 传 serdes（与 MF 内核机制不同）。
- 结论：**MF panic 在 5855f 上取证不成立**，但仍是**真机首验重点**——若真机出现
  `ECNT_SERDES_CFG_PROBE` 类 panic，按 MF §十四办法补 DTB bootargs。

## 七、刷写顺序与验证

1. **先备份** mtd0/mtd1 原厂件（mtd0 绝不可写）。
2. v3 分区表已同时编在**两处**：chainloader 内嵌 U-Boot DTS、kernel FIT 的 DTB（见 §四修正）。
   两边一致，`mtdblock4` 在 U-Boot（网页刷机）与 Linux（挂载 rootfs）中指向同一分区。
3. 网页 recovery（倒计时按 reset）依次刷：mtd2 chainloader → mtd3 kernel → mtd4 rootfs。
   或命令行：`mtd write chainloader-5855f-v3.bin chainloader`、`... kernel`、`... rootfs`。
4. 重启前读 mtd4 开头应为 `68 73 71 73`（hsqs）——避免旧网页表单 bug 污染。
5. 成功后预期串口：`Creating 10 MTD partitions` → `console=ttyS0,115200 earlycon root=/dev/mtdblock4 ro`
   → 挂 6.6.23 squashfs → 进系统。

## 八、风险与边界（未真机验，按指令行事）

- **未真机验证**：以上全部为静态自检。刷机有风险，请先备份原厂 mtd0/mtd1。
- **rootfs 应用脚本**：原厂 `/etc/rc.d/fh_mount_fs` 硬编码 `ubiattach -m 6`（apps）和 `-m 9`（factory）。
  v3 下 mtd6=256K bosa、mtd9=all_flash，这两个 attach 会失败（脚本有 fallback，不致命 panic，
  但 apps/fhconf 数据分区不可用）。**本件原样保留 rootfs 未改**——是否改脚本适配新布局，等指令。
- **rootfs_data**：原厂 6.6.23 用 UBI 挂 apps（mtd6）；v3 把 180M 放到 mtd8 rootfs_data。
  若要让 overlay/apps 正常工作，可能需后续按指令改 rootfs 挂载脚本。
- 本件**不含**整机打包（用户铁律：打包等令）。三件套 bin 已就绪，刷机/打包均待指令。
