import re, sys
src = sys.argv[1]; dst = sys.argv[2]
txt = open(src, "r", encoding="utf-8").read()

# v3 partition list: (name, offset, size) — 9 real MTD, mtd4=rootfs, no all_flash (kernel side)
parts = [
    ("bootloader",   "0x00",      "0x280000"),
    ("bootflag",     "0x280000",  "0x80000"),
    ("chainloader",  "0x300000",  "0x100000"),
    ("kernel",       "0x400000",  "0x600000"),
    ("rootfs",       "0xa00000",  "0x2800000"),
    ("reserve",      "0x3200000", "0x500000"),
    ("bosa",         "0x3700000", "0x40000"),
    ("ri",           "0x3740000", "0x40000"),
    ("rootfs_data",  "0x3780000", "0xb480000"),
]

def make_children(indent):
    out = []
    for name, off, size in parts:
        n = "%s@%s" % (name, off[2:])
        out.append(
            "%s%s {\n" % (indent, n) +
            "%s\tlabel = \"%s\";\n" % (indent, name) +
            "%s\treg = <%s %s>;\n" % (indent, off, size) +
            "%s};\n" % indent
        )
    return "".join(out)

# find each "partitions {" block and replace its children (keep header 4 lines)
def find_block(text, start):
    b = text.find("{", start)
    depth = 0; i = b
    while i < len(text):
        if text[i] == "{": depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                e = i + 1
                if e < len(text) and text[e] == ";":
                    e += 1
                return start, e
        i += 1
    raise ValueError("unbalanced")

matches = [m.start() for m in re.finditer(r"\bpartitions\s*\{", txt)]
print("found %d partitions nodes" % len(matches))
for st in reversed(matches):
    s, e = find_block(txt, st)
    block = txt[s:e]
    # header = lines up to and including #size-cells line
    lines = block.split("\n")
    hdr_end = 0
    for k, ln in enumerate(lines):
        if "#size-cells" in ln:
            hdr_end = k + 1
            break
    header = "\n".join(lines[:hdr_end]) + "\n"
    # determine child indent from first child line after header
    first_child = lines[hdr_end] if hdr_end < len(lines) else ""
    m = re.match(r"^(\s*)", first_child)
    indent = m.group(1) if m and len(m.group(1)) >= 2 else "\t\t"
    # closing indent = indent minus one tab
    close_indent = indent[:-1] if indent.endswith("\t") else indent
    newblock = header + make_children(indent) + close_indent + "};"
    txt = txt[:s] + newblock + txt[e:]

open(dst, "w", encoding="utf-8").write(txt)
print("wrote", dst, "len", len(txt))
