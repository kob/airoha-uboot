#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-linux-fit-md.py -- XG040 MD (an7581) Linux 6.6.23 standard compact FIT.
素材: /tmp/kct-kernel-data.bin (从 kernel-chain.bin 提取的原始 SDK-LZMA, sha1 3409a850)
      /tmp/kct-fdt.dtb (从 kernel-chain.bin 提取, 已是新6分区表 + bootargs mtdblock4)
      /tmp/kernel-chain-test.bin (HDR2 壳源)
修复: 用户 kernel-chain.bin 的 FIT 缺 mandatory description 属性 -> bootm err=-42 (ENOMSG).
输出 flash-mtdnl/kernel-md-v3.bin, 放 mtd3 @0x1c0000, chainloader bootm 0x81802100.
"""
import hashlib, os, struct, lzma
ROOT="/mnt/build2/xg040"
LZ=os.path.join(ROOT,"tmp/mtdnl/kct-kernel-data.bin")
DTB=os.path.join(ROOT,"tmp/mtdnl/kct-fdt.dtb") if os.path.exists(os.path.join(ROOT,"tmp/mtdnl/kct-fdt.dtb")) else "/tmp/kct-fdt.dtb"
KA=os.path.join(ROOT,"tmp/mtdnl/kernel-chain-test.bin")
OUT=os.path.join(ROOT,"flash-mtdnl")
HDR_LEN=0x2100
KERNEL_LOAD=0x80088000
END_NODE=b"\x00\x00\x00\x02"; FDT_END=b"\x00\x00\x00\x09"
BEGIN_NODE=b"\x00\x00\x00\x01"; PROP=b"\x00\x00\x00\x03"
def pad4(b): return b+b"\x00"*((4-len(b)%4)%4)
class StrTab:
    def __init__(self): self.buf=bytearray(); self.idx={}
    def off(self,n):
        if n not in self.idx: self.idx[n]=len(self.buf); self.buf+=n.encode()+b"\x00"
        return self.idx[n]
def main():
    ka=open(KA,"rb").read(); hdr=bytearray(ka[:HDR_LEN])
    assert hdr[0x2000:0x2004]==b"HDR2"
    print("HDR2 shell OK")

    fdt=bytearray(open(DTB,"rb").read())
    assert fdt[:4]==bytes.fromhex("d00dfeed")
    assert b"root=/dev/mtdblock4" in bytes(fdt), "DTB bootargs not mtdblock4"
    assert b"chainloader@c0000" in bytes(fdt) and b"rootfs@7c0000" in bytes(fdt), "DTB not new 6-part table"
    fdt=bytes(fdt)
    print("fdt@1 %d B md5=%s (new6part, mtdblock4)"%(len(fdt),hashlib.md5(fdt).hexdigest()))

    lz=open(LZ,"rb").read()
    assert lz[:5]==bytes.fromhex("5d00008000")
    usize=struct.unpack_from("<Q",lz,5)[0]
    raw=lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(lz)
    assert len(raw)==usize
    print("kernel@1 LZMA %d B md5=%s sha1=%s usize=%d"%(len(lz),hashlib.md5(lz).hexdigest(),hashlib.sha1(lz).hexdigest(),usize))

    st=StrTab(); s=bytearray()
    def node(n): s.extend(BEGIN_NODE); s.extend(pad4(n.encode()+b"\x00"))
    def prop(n,v): s.extend(PROP); s.extend(struct.pack(">II",len(v),st.off(n))); s.extend(pad4(v))
    node("")
    prop("timestamp",struct.pack(">I",0x66E25F6C))
    prop("description",b"XG040 MD 6.6.23\x00")
    prop("#address-cells",struct.pack(">I",1))
    node("images")
    node("fdt@1")
    prop("description",b"ECONET Flattened Device Tree\x00")
    prop("data",fdt); prop("type",b"flat_dt\x00"); prop("arch",b"arm64\x00"); prop("compression",b"none\x00")
    s.extend(END_NODE)
    node("kernel@1")
    prop("description",b"Linux 6.6.23\x00")
    prop("data",lz); prop("type",b"kernel\x00"); prop("arch",b"arm64\x00")
    prop("os",b"linux\x00"); prop("compression",b"lzma\x00")
    prop("load",struct.pack(">I",KERNEL_LOAD)); prop("entry",struct.pack(">I",KERNEL_LOAD))
    node("hash@1"); prop("value",hashlib.sha1(lz).digest()); prop("algo",b"sha1\x00")
    s.extend(END_NODE); s.extend(END_NODE); s.extend(END_NODE)
    node("configurations"); prop("default",b"conf@1\x00")
    node("conf@1"); prop("description",b"MD conf\x00")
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
    assert len(img)<=0x600000, "kernel exceeds mtd3 6M: %d"%len(img)
    out=os.path.join(OUT,"kernel-md-v3.bin")
    open(out,"wb").write(img)
    print("%s: %d B (0x%X) md5=%s sha1=%s"%(os.path.basename(out),len(img),len(img),hashlib.md5(img).hexdigest(),hashlib.sha1(img).hexdigest()))
    b=open(out,"rb").read()
    assert b[0x2000:0x2004]==b"HDR2"
    assert struct.unpack_from("<I",b,0x2008)[0]==0x100+totalsize
    assert b[0x2100:0x2104]==bytes.fromhex("d00dfeed")
    assert b"description" in b[HDR_LEN:], "description mandatory missing"
    assert b"root=/dev/mtdblock4" in b[HDR_LEN:]
    assert b"filesystem@1" not in b[HDR_LEN:]
    print("VERIFY_OK: HDR2/FIT, description present, mtdblock4, no filesystem, size<=mtd3")
if __name__=="__main__": main()
