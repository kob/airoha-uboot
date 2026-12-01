#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-linux-fit-mf.py -- build standard compact Linux FIT from MF original kernel.

DO NOT use tf原版/kernel.bin here. Source MUST be:
  mf-kernel-orig.bin  = F:/trae/xg040/xg040gmf/kernel (MF/AN7583 original)
  mf-kernel-mtdnl.lzma = SDK-LZMA of mf-kernel-mtdnl.raw (v3 partition patch)

Output: flash-mtdnl/mtdnl-kernel-stdfit-mf-serdes.bin (mtd3, bootm 0x81802100)
"""
import hashlib
import lzma
import os
import struct
import sys

R = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(R, "..", ".."))
FLASH = os.path.join(ROOT, "flash-mtdnl")

MF_ORIG = os.path.join(R, "mf-kernel-orig.bin")
MF_LZ = os.path.join(R, "mf-kernel-mtdnl.lzma")
MF_RAW = os.path.join(R, "mf-kernel-mtdnl.raw")
MF_DTB_SERDES = os.path.join(R, "mf-board-serdes.dtb")

HDR_LEN = 0x2100
FIT_BASE = HDR_LEN
KERNEL_LOAD = 0x80088000
KERNEL_USIZE = 14553600
END_NODE = b"\x00\x00\x00\x02"
FDT_END = b"\x00\x00\x00\x09"
BEGIN_NODE = b"\x00\x00\x00\x01"
PROP = b"\x00\x00\x00\x03"


def pad4(b):
    return b + b"\x00" * ((4 - len(b) % 4) % 4)


class StrTab(object):
    def __init__(self):
        self.buf = bytearray()
        self.idx = {}

    def off(self, name):
        if name not in self.idx:
            self.idx[name] = len(self.buf)
            self.buf += name.encode() + b"\x00"
        return self.idx[name]


def build_fit(lz, fdt):
    st = StrTab()
    s = bytearray()

    def node(name):
        s.extend(BEGIN_NODE)
        s.extend(pad4(name.encode() + b"\x00"))

    def prop(name, val):
        s.extend(PROP)
        s.extend(struct.pack(">II", len(val), st.off(name)))
        s.extend(pad4(val))

    node("")
    prop("timestamp", struct.pack(">I", 0x66E25F6C))
    prop("description", b"XG040 MF Linux kernel (v3 10-part layout)\x00")
    prop("#address-cells", struct.pack(">I", 1))

    node("images")
    node("fdt@1")
    prop("description", b"ECONET Flattened Device Tree\x00")
    prop("data", fdt)
    prop("type", b"flat_dt\x00")
    prop("arch", b"arm64\x00")
    prop("compression", b"none\x00")
    s.extend(END_NODE)

    node("kernel@1")
    prop("description", b"ECONET Linux kernel (MF, LZMA, mtd3)\x00")
    prop("data", lz)
    prop("type", b"kernel\x00")
    prop("arch", b"arm64\x00")
    prop("os", b"linux\x00")
    prop("compression", b"lzma\x00")
    prop("load", struct.pack(">I", KERNEL_LOAD))
    prop("entry", struct.pack(">I", KERNEL_LOAD))
    node("hash@1")
    prop("value", hashlib.sha1(lz).digest())
    prop("algo", b"sha1\x00")
    s.extend(END_NODE)
    s.extend(END_NODE)
    s.extend(END_NODE)

    node("configurations")
    prop("default", b"conf@1\x00")
    node("conf@1")
    prop("description", b"XG040 MF Linux conf\x00")
    prop("kernel", b"kernel@1\x00")
    prop("fdt", b"fdt@1\x00")
    s.extend(END_NODE)
    s.extend(END_NODE)
    s.extend(END_NODE)
    s.extend(FDT_END)

    off_struct = 0x38
    off_strings = off_struct + len(s)
    totalsize = off_strings + len(st.buf)
    header = struct.pack(">10I", 0xD00DFEED, totalsize, off_struct, off_strings, 0x28,
                         17, 16, 0, len(st.buf), len(s))
    fit = header + b"\x00" * 16 + bytes(s) + bytes(st.buf)
    assert len(fit) == totalsize
    return fit, totalsize


def main():
    mf = open(MF_ORIG, "rb").read()
    hdr = bytearray(mf[:HDR_LEN])
    magic = bytes(hdr[0x2000:0x2004])
    assert magic in (b"HDR2", b"HDR3"), "unexpected outer header magic: %r" % magic
    print("MF outer header: %s magic OK" % magic.decode())

    # MF board DTB (airoha,an7583), unlike the wrong TF DTB (econet,en7581)
    fdt = bytearray(open(MF_DTB_SERDES, "rb").read())
    assert fdt[:4] == bytes.fromhex("d00dfeed"), "serdes DTB magic bad"
    assert b"airoha,an7583" in fdt, "DTB is not MF/AN7583!"
    assert b"econet,en7581" not in fdt, "TF DTB leaked into MF build"
    assert b"root=/dev/mtdblock4" in fdt, "bootargs root=mtdblock4 missing"
    assert b"rfb_cfg=000,112,005,005,000,aaa,bbb" in fdt, "serdes bootargs missing"
    assert b"srdsPortCnt=5" in fdt, "srdsPortCnt bootargs missing"
    fdt = bytes(fdt)
    print("fdt@1 MF: %d B md5=%s (airoha,an7583, root=mtdblock4)" %
          (len(fdt), hashlib.md5(fdt).hexdigest()))

    lz = open(MF_LZ, "rb").read()
    assert lz[:5] == bytes.fromhex("5d00008000"), "bad SDK LZMA header"
    usize = struct.unpack_from("<Q", lz, 5)[0]
    assert usize == KERNEL_USIZE, "LZMA usize mismatch: %d" % usize
    raw = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(lz)
    assert raw == open(MF_RAW, "rb").read(), "LZMA does not match patched MF raw"
    print("kernel@1 MF LZMA: %d B md5=%s sha1=%s usize=%d" %
          (len(lz), hashlib.md5(lz).hexdigest(), hashlib.sha1(lz).hexdigest(), usize))

    fit, totalsize = build_fit(lz, fdt)
    print("FIT.totalsize = %d (0x%X)" % (totalsize, totalsize))

    hdr2_size = 0x100 + totalsize
    c0 = (0x2000 + hdr2_size + 0x1FF) & ~0x1FF
    struct.pack_into("<I", hdr, 0x2008, hdr2_size)
    struct.pack_into("<I", hdr, 0x00A0, hdr2_size)
    struct.pack_into("<I", hdr, 0x00C0, c0)
    struct.pack_into("<I", hdr, 0x2050, len(lz))
    struct.pack_into("<I", hdr, 0x2054, 0)
    print("HDR2.size @0x2008=0x%X @0xA0=0x%X @0xC0=0x%X @0x2050=0x%X @0x2054=0" %
          (hdr2_size, hdr2_size, c0, len(lz)))

    img = bytes(hdr) + fit
    assert len(img) == 0x2000 + hdr2_size
    assert len(img) <= 0x480000, "image exceeds mtd3"
    out = os.path.join(FLASH, "mtdnl-kernel-stdfit-mf-serdes.bin")
    open(out, "wb").write(img)
    print("%s: %d B (0x%X) md5=%s sha1=%s" %
          (os.path.basename(out), len(img), len(img),
           hashlib.md5(img).hexdigest(), hashlib.sha1(img).hexdigest()))

    back = open(out, "rb").read()
    assert back == img
    assert back[FIT_BASE:FIT_BASE + 4] == bytes.fromhex("d00dfeed")
    (fm, ft, fo, _fstr, _fmr, _fv, _fl, _fc, _fss, _fst) = struct.unpack_from(">10I", back, FIT_BASE)
    assert fm == 0xD00DFEED
    assert ft == len(back) - FIT_BASE, "FIT totalsize != blob length"
    assert fo == 0x38
    assert b"airoha,an7583" in back[FIT_BASE:FIT_BASE + 0x10000]
    assert b"root=/dev/mtdblock4" in back[FIT_BASE:FIT_BASE + 0x10000]
    assert b"filesystem@1" not in back[FIT_BASE:]
    assert back.count(struct.pack(">I", KERNEL_LOAD)) >= 2
    print("VERIFY_OK MF: FIT exact, airoha,an7583 DTB, no filesystem@1, load/entry=0x%X" %
          KERNEL_LOAD)


if __name__ == "__main__":
    main()
