#!/usr/bin/env python3
"""
Create the GMF (Nokia XG-040G-MF) board support for the Airoha SDK U-Boot.

GMF specifics vs an7583_evb-ubi:
  - flash layout: mtdnl 10 raw partitions (no UBI)
  - environment  : SPI-NAND, inside the "romfile" partition at 0x3C00,
                   size 0x800 (2048 B), sector size 0x20000 (128 KiB)
  - web upgrade  : CONFIG_OPEN_IMAGE + CONFIG_UIP_FWUPGRADE, writes
                   kernel + rootfs by MTD name
  - bootcmd      : flash imgread c0000 2048; bootm  (matches vendor)
"""

import os
import re
import sys

ROOT = '/mnt/build2/xg040/uboot23'

DEFCONFIG_SRC = os.path.join(ROOT, 'configs/an7583_evb-ubi_defconfig')
DEFCONFIG_DST = os.path.join(ROOT, 'configs/an7583_nokia_xg-040g-mf_defconfig')

DTS_SRC = os.path.join(ROOT, 'arch/arm/dts/an7583-evb-ubi.dts')
DTS_DST = os.path.join(ROOT, 'arch/arm/dts/an7583-nokia-xg-040g-mf.dts')

# ---------------------------------------------------------------- defconfig --
GMF_DEFCONFIG_OVERRIDES = r'''
# ---- GMF (Nokia XG-040G-MF) overrides ----
CONFIG_DEFAULT_DEVICE_TREE="an7583-nokia-xg-040g-mf"
CONFIG_DEFAULT_FDT_FILE="an7583-nokia-xg-040g-mf"
CONFIG_SYS_PROMPT="XG040G> "
CONFIG_USE_BOOTCOMMAND=y
CONFIG_BOOTCOMMAND="flash imgread c0000 2048; bootm"

# --- environment: SPI-NAND inside the romfile partition ---
# CONFIG_ENV_IS_IN_UBI is not set
CONFIG_ENV_IS_IN_SNAND_FLASH=y
CONFIG_SYS_SNAND_ENV_DEV="romfile"
CONFIG_ENV_OFFSET=0x3C00
CONFIG_ENV_SIZE=0x800
CONFIG_ENV_SECT_SIZE=0x20000
# CONFIG_SYS_REDUNDAND_ENVIRONMENT is not set

# --- web upgrade (uIP httpd) ---
CONFIG_OPEN_IMAGE=y
CONFIG_UIP_FWUPGRADE=y

# --- partition naming used by upgrade_firmware() ---
CONFIG_SYS_TCLINUX_PARTITION_NAME="kernel"
CONFIG_SYS_TCLINUX_SLAVE_PARTITION_NAME="kernel_slave"

# --- no MMC on GMF ---
# CONFIG_MMC is not set
# CONFIG_CMD_MMC is not set
# CONFIG_MMC_AIROHA is not set
'''

# ------------------------------------------------------------------- dts -----
GMF_DTS = r'''// SPDX-License-Identifier: GPL-2.0+
/*
 * Nokia XG-040G-MF (Airoha AN7583) — U-Boot device tree.
 *
 * Flash layout is the mtdnl 10-partition raw table used by the vendor
 * firmware; there is no UBI anywhere on this board.
 */

#include <dt-bindings/interrupt-controller/irq.h>
#include <dt-bindings/interrupt-controller/arm-gic.h>
#include <dt-bindings/gpio/gpio.h>
#include <dt-bindings/input/input.h>
/dts-v1/;

/ {
	compatible = "nokia,xg-040g-mf", "airoha,an7583";
	interrupt-parent = <&gic>;
	#address-cells = <2>;
	#size-cells = <2>;

	chosen {
		bootargs = "root=/dev/mtdblock3 ro console=ttyS0,115200n8 earlycon init=/sbin/init";
		stdout-path = &uart1;
	};

	reserved-memory {
		#address-cells = <2>;
		#size-cells = <2>;
		ranges;

		atf-reserved-memory@80000000 {
			compatible = "econet,ecnt-atf-reserved-memory";
			no-map;
			reg = <0x0 0x80000000 0x0 0x40000>;
		};
	};

	psci {
		compatible = "arm,psci-0.2";
		method = "smc";
	};

	cpus {
		#address-cells = <1>;
		#size-cells = <0>;

		cpu-map {
			cluster0 {
				core0 { cpu = <&cpu0>; };
				core1 { cpu = <&cpu1>; };
			};
		};

		cpu0: cpu@0 {
			device_type = "cpu";
			compatible = "arm,cortex-a53";
			reg = <0x0>;
			enable-method = "psci";
			clock-frequency = <80000000>;
			next-level-cache = <&L2_0>;
		};

		cpu1: cpu@1 {
			device_type = "cpu";
			compatible = "arm,cortex-a53";
			reg = <0x1>;
			enable-method = "psci";
			clock-frequency = <80000000>;
			next-level-cache = <&L2_0>;
		};

		L2_0: l2-cache0 {
			compatible = "cache";
		};
	};

	gic: interrupt-controller@09000000 {
		compatible = "arm,gic-v3";
		interrupt-controller;
		#interrupt-cells = <3>;
		#address-cells = <1>;
		#size-cells = <1>;
		reg = <0x0 0x09000000 0x0 0x20000>,
		      <0x0 0x09080000 0x0 0x80000>;
		interrupts = <GIC_PPI 9 IRQ_TYPE_LEVEL_LOW>;

		its: gic-its@09020000 {
			compatible = "arm,gic-v3-its";
			msi-controller;
			#msi-cell = <1>;
			reg = <0x0 0x09020000 0x0 0x20000>;
		};
	};

	timer {
		compatible = "arm,armv8-timer";
		interrupt-parent = <&gic>;
		interrupts = <GIC_PPI 13 (GIC_CPU_MASK_SIMPLE(4) | IRQ_TYPE_LEVEL_LOW)>,
			     <GIC_PPI 14 (GIC_CPU_MASK_SIMPLE(4) | IRQ_TYPE_LEVEL_LOW)>,
			     <GIC_PPI 11 (GIC_CPU_MASK_SIMPLE(4) | IRQ_TYPE_LEVEL_LOW)>,
			     <GIC_PPI 10 (GIC_CPU_MASK_SIMPLE(4) | IRQ_TYPE_LEVEL_LOW)>;
		clock-frequency = <25000000>;
	};

	pmu {
		compatible = "arm,cortex-a15-pmu";
		interrupts = <GIC_PPI 7 IRQ_TYPE_LEVEL_HIGH>;
	};

	memory@80000000 {
		device_type = "memory";
		reg = <0x0 0x80000000 0x0 0x20000000>;
	};

	apb_timer1: apb_timer1@1fbf0100 {
		compatible = "econet,ecnt-timer";
		reg = <0x0 0x1fbf0100 0x0 0x60>;
		interrupts = <GIC_SPI 20 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 21 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 22 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 25 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 16 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 17 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 29 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 213 IRQ_TYPE_LEVEL_HIGH>;
	};

	rbus@1fa00000 {
		compatible = "econet,ecnt-rbus";
		reg = <0x0 0x1fa00000 0x0 0x1000>;
	};

	sram@1fa40000 {
		compatible = "econet,ecnt-sram";
		reg = <0x0 0x1fa40000 0x0 0x8000>,
		      <0x0 0x08000000 0x0 0x40000>,
		      <0x0 0x1EFC0000 0x0 0x40000>,
		      <0x0 0x1E880000 0x0 0x40000>,
		      <0x0 0x1fbe3000 0x0 0x200>;
	};

	scu@1fb00000 {
		compatible = "econet,ecnt-scu";
		reg = <0x0 0x1fb00000 0x0 0x960>,
		      <0x0 0x1fa20000 0x0 0x360>,
		      <0x0 0x1fa2FF30 0x0 0x10>;
		interrupts = <GIC_SPI 47 IRQ_TYPE_LEVEL_HIGH>;
	};

	uart1: serial@1fbf0000 {
		compatible = "airoha,an7583-uart";
		reg = <0x0 0x1fbf0000 0x0 0x30>;
		interrupts = <GIC_SPI 18 IRQ_TYPE_LEVEL_HIGH>;
		u-boot,dm-pre-reloc;
		status = "okay";
	};

	uart2: serial@1fbf0300 {
		compatible = "econet,ecnt-uart2";
		reg = <0x0 0x1fbf0300 0x0 0x30>,
		      <0x0 0x1fbe1000 0x0 0x7F>,
		      <0x0 0x1fbf0600 0x0 0x30>,
		      <0x0 0x1fbf0700 0x0 0x30>;
		interrupts = <GIC_SPI 32 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 54 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 61 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 62 IRQ_TYPE_LEVEL_HIGH>;
	};

	leds {
		compatible = "gpio-leds";
		power {
			label = "power";
			gpios = <&gpio 17 GPIO_ACTIVE_LOW>;
			default-state = "on";
			linux,default-trigger = "heartbeat";
		};
	};

	gpio: gpio@1fbf0200 {
		compatible = "airoha,an7583-gpio";
		status = "okay";
		gpio_base = <0>;
		reg = <0x0 0x1fbf0204 0x0 0x4>,
		      <0x0 0x1fbf0200 0x0 0x4>,
		      <0x0 0x1fbf0220 0x0 0x4>,
		      <0x0 0x1fbf0214 0x0 0x4>;
		gpio-controller;
		#gpio-cells = <2>;
	};

	gpio1: gpio@1fbf0270 {
		compatible = "airoha,an7583-gpio";
		status = "okay";
		gpio_base = <32>;
		reg = <0x0 0x1fbf0270 0x0 0x4>,
		      <0x0 0x1fbf0260 0x0 0x4>,
		      <0x0 0x1fbf0264 0x0 0x4>,
		      <0x0 0x1fbf0278 0x0 0x4>;
		gpio-controller;
		#gpio-cells = <2>;
	};

	spi0: spi@1100a000 {
		compatible = "airoha,an7583-spi";
		u-boot,dm-pre-reloc;
		reg = <0x0 0x1fa10000 0x0 0x140>,
		      <0x0 0x1fa11000 0x0 0x160>;
		interrupts = <GIC_SPI 51 IRQ_TYPE_LEVEL_HIGH>;
	};

	frame_engine: frame_engine@1fb50000 {
		compatible = "econet,ecnt-frame_engine";
		reg = <0x0 0x1fb50000 0x0 0x2600>,
		      <0x0 0x1fb54000 0x0 0x4000>,
		      <0x0 0x1fb58000 0x0 0x8000>;
		interrupts = <GIC_SPI 37 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 55 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 56 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 57 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 38 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 58 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 59 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 60 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 49 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 64 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 203 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 204 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 205 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 206 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 207 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 208 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 209 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 210 IRQ_TYPE_LEVEL_HIGH>;
	};

	eth: eth@1fb59000 {
		compatible = "airoha,an7583-eth";
		reg = <0x0 0x1fb59000 0x0 0x7000>;
		int_name = "eth_usxgmii";
		int_id = <0>;
	};

	xpon_mac: xpon@1fb64000 {
		compatible = "econet,ecnt-xpon";
		reg = <0x0 0x1fb64000 0x0 0x3e8>,
		      <0x0 0x1fb66000 0x0 0x23c>,
		      <0x0 0x1fb65000 0x0 0xFF8>;
		interrupts = <GIC_SPI 42 IRQ_TYPE_LEVEL_HIGH>,
			     <GIC_SPI 34 IRQ_TYPE_LEVEL_HIGH>;
	};

	common_phy: serdes_common_phy@1fa5a000 {
		compatible = "airoha,serdes_common_phy";
		reg = <0x0 0x1fa5a000 0x0 0xfff>,
		      <0x0 0x1fa5b000 0x0 0xfff>,
		      <0x0 0x1fa5c000 0x0 0xfff>,
		      <0x0 0x1fa7A000 0x0 0xfff>,
		      <0x0 0x1fa7B000 0x0 0xfff>,
		      <0x0 0x1fa8A000 0x0 0xfff>,
		      <0x0 0x1fa8B000 0x0 0xfff>,
		      <0x0 0x1fa84000 0x0 0x685>;
	};

	ipsec: ipsec@1fbfa000 {
		compatible = "econet,ecnt-ipsec";
		reg = <0x0 0x1fbfa000 0x0 0x268>;
		interrupts = <GIC_SPI 79 IRQ_TYPE_LEVEL_HIGH>;
	};

	thermal_phy: thermal_phy@1efbd000 {
		compatible = "econet,ecnt-thermal_phy";
		reg = <0x0 0x1efbd000 0x0 0x0fff>;
		interrupts = <GIC_SPI 23 IRQ_TYPE_LEVEL_HIGH>;
		int_name = "ptp_therm";
	};
};

&spi0 {
	#address-cells = <2>;
	#size-cells = <0>;
	status = "okay";
	support_quad;

	spi_new: spi_nand@0 {
		compatible = "spi-nand";
		#address-cells = <2>;
		#size-cells = <0>;
		reg = <0x0 0x0>;
		spi-max-frequency = <50000000>;
		spi-rx-bus-width = <2>;
		spi-tx-bus-width = <1>;
		partitions {
			compatible = "fixed-partitions";
			#address-cells = <2>;
			#size-cells = <2>;

			/* mtdnl 10-partition raw layout (vendor firmware) */
			partition@0 {
				label = "bootloader";
				reg = <0x0 0x0 0x0 0x80000>;
			};
			partition@80000 {
				label = "romfile";
				reg = <0x0 0x80000 0x0 0x40000>;
			};
			partition@c0000 {
				label = "kernel";
				reg = <0x0 0xc0000 0x0 0x480000>;
			};
			partition@540000 {
				label = "rootfs";
				reg = <0x0 0x540000 0x0 0x2400000>;
			};
			partition@2940000 {
				label = "kernel_slave";
				reg = <0x0 0x2940000 0x0 0x40000>;
			};
			partition@29c0000 {
				label = "rootfs_slave";
				reg = <0x0 0x29c0000 0x0 0x40000>;
			};
			partition@2a40000 {
				label = "bosa";
				reg = <0x0 0x2a40000 0x0 0x40000>;
			};
			partition@2a80000 {
				label = "ri";
				reg = <0x0 0x2a80000 0x0 0x40000>;
			};
			partition@2ac0000 {
				label = "data";
				reg = <0x0 0x2ac0000 0x0 0xc0e0000>;
			};
			partition@eba0000 {
				label = "all_flash";
				reg = <0x0 0x0 0x0 0xeba0000>;
			};
		};
	};
};

/ {
	spi@1100a000 {
		/delete-node/ legacy_nand_driver@1;
	};
};
'''


def build_defconfig():
    s = open(DEFCONFIG_SRC).read()
    lines = []
    for ln in s.splitlines():
        # drop settings we override
        if re.match(r'\s*CONFIG_(ENV_IS_IN_UBI|ENV_UBI_PART|ENV_UBI_VOLUME'
                    r'|ENV_UBI_VOLUME_REDUND|SYS_REDUNDAND_ENVIRONMENT'
                    r'|DEFAULT_DEVICE_TREE|DEFAULT_FDT_FILE|SYS_PROMPT'
                    r'|BOOTCOMMAND|USE_BOOTCOMMAND|SYS_TCLINUX_PARTITION_NAME'
                    r'|SYS_TCLINUX_SLAVE_PARTITION_NAME)\b', ln):
            continue
        lines.append(ln)
    out = '\n'.join(lines).rstrip('\n') + '\n' + GMF_DEFCONFIG_OVERRIDES
    open(DEFCONFIG_DST, 'w').write(out)
    print('defconfig ->', DEFCONFIG_DST)


def build_dts():
    open(DTS_DST, 'w').write(GMF_DTS)
    print('dts ->', DTS_DST)


def main():
    build_defconfig()
    build_dts()
    return 0


if __name__ == '__main__':
    sys.exit(main())
