#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-chainloader-fit-md.py — XG040 MD (an7581) chainloader HDR2+FIT 打包
从 MD 原版 mtd2.bin 取 HDR2 壳 + 板级 DTB, 打包我们编译的 MD web U-Boot。
放 mtd2 @0xC0000, 由原厂 bootloader bootcmd=flash imgread c0000 2048;bootm 加载。
"""
import hashlib, os, struct, lzma

R = os.path.dirname(os.path.abspath(__file__))                 # tmp/mtdnl
ROOT = os.path.abspath(os.path.join(R, "..", ".."))            # /mnt/build2/xg040
MD2 = os.path.join(R, "md-mtd2-orig.bin")  # MD orig mtd2 (uploaded)
UB = os.path.join(ROOT, "uboot23/build-md/u-boot.bin")         # 我们编的 MD U-Boot
OUT = os.path.join(ROOT, "flash-mtdnl")
LZMA_SDK = "/mnt/build2/immortalwrt21.02/staging_dir/host/bin/lzma"

HDR_LEN = 0x2100
KERNEL_LOAD = 0x81E00000
END_NODE=b"\x00\x00\x00\x02"; FDT_END=b"\x00\x00\x00\x09"
BEGIN_NODE=b"\x00\x00\x00\x01"; PROP=b"\x00\x00\x00\x03"

def pad4(b): return b + b"\x00" * ((4-len(b)%4)%4)
class StrTab:
    def __init__(self): self.buf=bytearray(); self.idx={}
    def off(self,name):
        if name not in self.idx:
            self.idx[name]=len(self.buf); self.buf+=name.encode()+b"\x00"
        return self.idx[name]

def main():
    md2 = open(MD2,"rb").read()
    hdr = bytearray(md2[:HDR_LEN])
    assert hdr[0x2000:0x2004]==b"HDR2", "HDR2 magic"
    print("MD HDR2 壳: %d B OK"%len(hdr))

    # fdt@1: MD 原厂 DTB (mtd2 @0x21fc), bootargs mtdblock3 -> mtdblock4
    (m,ts,ofs,ostr,orsv,ver,lver,cpu,szs,szst)=struct.unpack_from(">10I",md2,0x21FC)
    assert m==0xD00DFEED
    fdt1=bytearray(md2[0x21FC:0x21FC+ts])
    BA=fdt1.find(b"root=/dev/mtdblock3")
    assert BA>=0, "DTB 未找到 mtdblock3"
    fdt1[BA+len(b"root=/dev/mtdblock")]=ord("4")
    fdt1=bytes(fdt1)
    print("fdt@1: %d B md5=%s (an7581, bootargs=mtdblock4)"%(len(fdt1),hashlib.md5(fdt1).hexdigest()))

    # kernel@1.data = MD U-Boot SDK-LZMA
    import subprocess, tempfile
    lzpath=os.path.join(R,"md-u-boot-sdk.lzma")
    subprocess.run([LZMA_SDK,"e",UB,lzpath,"-d23"],check=True)
    lz=open(lzpath,"rb").read()
    assert lz[0:5]==bytes.fromhex("5d00008000")
    usize=struct.unpack_from("<Q",lz,5)[0]
    ubraw=open(UB,"rb").read()
    assert usize==len(ubraw), "usize(%d)!=u-boot(%d)"%(usize,len(ubraw))
    back=lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(lz)
    assert back==ubraw
    print("kernel@1 U-Boot SDK-LZMA: %d B md5=%s usize=%d"%(len(lz),hashlib.md5(lz).hexdigest(),usize))

    # FIT 结构块
    st=StrTab(); s=bytearray()
    def node(n): s.extend(BEGIN_NODE); s.extend(pad4(n.encode()+b"\x00"))
    def prop(n,v): s.extend(PROP); s.extend(struct.pack(">II",len(v),st.off(n))); s.extend(pad4(v))
    node("")
    prop("timestamp",struct.pack(">I",0x66E25F6C))
    prop("description",b"XG040 MD chainloader v4 (an7581 web U-Boot)\x00")
    prop("#address-cells",struct.pack(">I",1))
    node("images")
    node("fdt@1")
    prop("description",b"ECONET Flattened Device Tree\x00")
    prop("data",fdt1); prop("type",b"flat_dt\x00"); prop("arch",b"arm64\x00"); prop("compression",b"none\x00")
    s.extend(END_NODE)
    node("kernel@1")
    prop("description",b"XG040 MD chainloader U-Boot (mtd2 @0xC0000)\x00")
    prop("data",lz); prop("type",b"kernel\x00"); prop("arch",b"arm64\x00")
    prop("os",b"linux\x00"); prop("compression",b"lzma\x00")
    prop("load",struct.pack(">I",KERNEL_LOAD)); prop("entry",struct.pack(">I",KERNEL_LOAD))
    node("hash@1"); prop("value",hashlib.sha1(lz).digest()); prop("algo",b"sha1\x00")
    s.extend(END_NODE); s.extend(END_NODE); s.extend(END_NODE)
    node("configurations")
    prop("default",b"conf@1\x00")
    node("conf@1"); prop("description",b"XG040 MD chainloader conf\x00")
    prop("kernel",b"kernel@1\x00"); prop("fdt",b"fdt@1\x00")
    s.extend(END_NODE); s.extend(END_NODE); s.extend(END_NODE); s.extend(FDT_END)

    off_struct=0x38; off_strings=off_struct+len(s); totalsize=off_strings+len(st.buf)
    header=struct.pack(">10I",0xD00DFEED,totalsize,off_struct,off_strings,0x28,17,16,0,len(st.buf),len(s))
    fit=header+b"\x00"*16+bytes(s)+bytes(st.buf)
    assert len(fit)==totalsize
    print("FIT.totalsize=%d (0x%X)"%(totalsize,totalsize))

    hdr2_size=0x100+totalsize
    c0=(0x2000+hdr2_size+0x1FF)&~0x1FF
    struct.pack_into("<I",hdr,0x2008,hdr2_size)
    struct.pack_into("<I",hdr,0xA0,hdr2_size)
    struct.pack_into("<I",hdr,0xC0,c0)
    struct.pack_into("<I",hdr,0x2050,len(lz))
    struct.pack_into("<I",hdr,0x2054,0)
    img=bytes(hdr)+fit
    assert len(img)==0x2000+hdr2_size
    assert len(img)<=0x100000, "chainloader 超过 mtd2 0x100000!"
    out=os.path.join(OUT,"chainloader-md-v4.bin")
    open(out,"wb").write(img)
    print("chainloader-md-v4.bin: %d B (0x%X) md5=%s"%(len(img),len(img),hashlib.md5(img).hexdigest()))

    # verify
    b=open(out,"rb").read()
    assert b[0x2000:0x2004]==b"HDR2"
    assert struct.unpack_from("<I",b,0x2008)[0]==0x100+totalsize
    assert b[0x2050:0x2054]==struct.pack("<I",len(lz))
    assert b[0x2054:0x2058]==struct.pack("<I",0)
    assert b[0x2100:0x2104]==bytes.fromhex("d00dfeed")
    assert b"root=/dev/mtdblock4" in b[0x21fc:0x21fc+ts]
    print("VERIFY_OK: HDR2/FIT magic, @2008=0x100+FIT, @2050=kernel len, bootargs=mtdblock4, size<=mtd2")

if __name__=="__main__":
    main()
