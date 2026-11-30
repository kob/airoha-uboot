#!/usr/bin/env python3
# Keep the MMC driver linked (ecnt_image/ecnt_flash reference mmc_* symbols),
# only drop the MMC command.
p = 'configs/an7583_nokia_xg-040g-mf_defconfig'
s = open(p).read()
for pat in ('# CONFIG_MMC is not set\n',
            '# CONFIG_MMC_AIROHA is not set\n',
            '# CONFIG_CMD_MMC is not set\n'):
    s = s.replace(pat, '')
open(p, 'w').write(s)
print('done')
