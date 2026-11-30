#!/usr/bin/env python3
"""
The Airoha SDK 2023 tree has no ECONET legacy `flash` command; it uses the
standard `mtd` command instead. GMF's vendor bootcmd (`flash imgread ...`)
therefore cannot work here.

Replace it with the equivalent mtd read + bootm, keeping the same load
address and the same 2048-sector (1 MiB) window the vendor uses.

Vendor:  bootcmd=flash imgread c0000 2048;bootm
  -> flash imgread <offset> <count-in-2048B-sectors> reads 2048*2048 = 4 MiB
     from 0xC0000 into loadaddr (0x81800000) and bootm's it.

mtd equivalent:
  mtd read kernel $loadaddr 0 0x480000 && bootm $loadaddr
  (the whole kernel partition, which is what the vendor window covers)
"""

import sys

DEFCONFIG = 'configs/an7583_nokia_xg-040g-mf_defconfig'

OLD_BOOTCMD_LINE = 'CONFIG_BOOTCOMMAND="flash imgread c0000 2048; bootm"'
NEW_BOOTCMD_LINE = 'CONFIG_BOOTCOMMAND="mtd read kernel 0x81800000 0 0x480000 && bootm 0x81800000"'

def main():
    s = open(DEFCONFIG).read()
    if NEW_BOOTCMD_LINE in s:
        print('already fixed')
        return 0
    if OLD_BOOTCMD_LINE not in s:
        print('ANCHOR NOT FOUND')
        return 1
    s = s.replace(OLD_BOOTCMD_LINE, NEW_BOOTCMD_LINE, 1)
    open(DEFCONFIG, 'w').write(s)
    print('bootcmd ->', NEW_BOOTCMD_LINE)
    return 0

if __name__ == '__main__':
    sys.exit(main())
