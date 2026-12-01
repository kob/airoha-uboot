#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-linux-fit-5855f.py -- XG040 5855f (an7581) Linux 6.6.23 standard compact FIT.
素材: 5855f-kernel-sdk.lzma (SDK重压已知usize) + 5855f-board-v3.dtb (bootargs mtdblock4).
输出 flash-mtdnl/kernel-5855f-v3.bin, 放 mtd3 @0x400000, chainloader bootm 0x81802100.
"""
import hashlib, os, struct, lzma

ROOT = "/mnt/build2/xg040"
LZ = os.path.join(ROOT,"tmp/mtdnl/5855f-kernel-sdk.lzma")
DTB = os.path.join(ROOT,"tmp/mtdnl/5855f-board-v3.dtb")
KA = os.path.join(ROOT,"tmp/mtdnl/5855f-KernelA.bin")  # HDR2壳源
OUT = os.path.join(ROOT,"flash-mtdnl")
HDR_LEN=0x2100
KERNEL_LOAD=0x80088000
USIZE=19886592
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
    assert fdt[:4]==bytes.fromhex("d00dfeed") and b"an7581" in fdt
    BA=fdt.find(b"root=/dev/mtdblock3")
    assert BA>=0,"bootargs mtdblock3 not found"
    fdt[BA+len(b"root=/dev/mtdblock")]=ord("4")
    fdt=bytes(fdt)
    print("fdt@1 %d B md5=%s (mtdblock4)"%(len(fdt),hashlib.md5(fdt).hexdigest()))

    lz=open(LZ,"rb").read()
    assert lz[:5]==bytes.fromhex("5d00008000")
    assert struct.unpack_from("<Q",lz,5)[0]==USIZE
    raw=lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(lz)
    assert len(raw)==USIZE
    print("kernel@1 LZMA %d B md5=%s sha1=%s usize=%d"%(len(lz),hashlib.md5(lz).hexdigest(),hashlib.sha1(lz).hexdigest(),USIZE))

    st=StrTab(); s=bytearray()
    def node(n): s.extend(BEGIN_NODE); s.extend(pad4(n.encode()+b"\x00"))
    def prop(n,v): s.extend(PROP); s.extend(struct.pack(">II",len(v),st.off(n))); s.extend(pad4(v))
    node("")
    prop("timestamp",struct.pack(">I",0x66E25F6C))
    prop("description",b"XG040 5855f Linux 6.6.23 (v3 10-part layout)\x00")
    prop("#address-cells",struct.pack(">I",1))
    node("images")
    node("fdt@1")
    prop("description",b"ECONET Flattened Device Tree\x00")
    prop("data",fdt); prop("type",b"flat_dt\x00"); prop("arch",b"arm64\x00"); prop("compression",b"none\x00")
    s.extend(END_NODE)
    node("kernel@1")
    prop("description",b"ECONET Linux 6.6.23 kernel (5855f)\x00")
    prop("data",lz); prop("type",b"kernel\x00"); prop("arch",b"arm64\x00")
    prop("os",b"linux\x00"); prop("compression",b"lzma\x00")
    prop("load",struct.pack(">I",KERNEL_LOAD)); prop("entry",struct.pack(">I",KERNEL_LOAD))
    node("hash@1"); prop("value",hashlib.sha1(lz).digest()); prop("algo",b"sha1\x00")
    s.extend(END_NODE); s.extend(END_NODE); s.extend(END_NODE)
    node("configurations"); prop("default",b"conf@1\x00")
    node("conf@1"); prop("description",b"XG040 5855f Linux conf\x00")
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
    assert len(img)<=0x600000, "kernel exceeds mtd3 6M"
    out=os.path.join(OUT,"kernel-5855f-v3.bin")
    open(out,"wb").write(img)
    print("%s: %d B (0x%X) md5=%s sha1=%s"%(os.path.basename(out),len(img),len(img),hashlib.md5(img).hexdigest(),hashlib.sha1(img).hexdigest()))
    b=open(out,"rb").read()
    assert b[0x2000:0x2004]==b"HDR2"
    assert struct.unpack_from("<I",b,0x2008)[0]==0x100+totalsize
    assert b[0x2100:0x2104]==bytes.fromhex("d00dfeed")
    assert b"root=/dev/mtdblock4" in b[0x21fc:0x21fc+len(fdt)]
    assert b"filesystem@1" not in b[HDR_LEN:]
    print("VERIFY_OK: HDR2/FIT, mtdblock4, no filesystem, size<=mtd3")

if __name__=="__main__": main()
