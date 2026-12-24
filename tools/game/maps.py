"""The maps of the ROM and of work RAM, written from the database: docs/rom-map.md, docs/ram-map.md.

    python tools/game/maps.py            writes both pages
    python tools/game/maps.py --check    says whether they are as the database is now
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import coverage as C            # noqa: E402

PAGES = os.path.join(C.ROOT, "docs")
SMALL = 16                      # cells below this size are only counted
AREAS = ((0x7E0000, "direct page"), (0x7E0100, "low work RAM"), (0x7E2000, "7E"), (0x7F0000, "7F"), (0x700000, "save RAM"))
NOTE = "Written by `python tools/game/maps.py`; `make check` compares it with the database.\n"


def place(a):
    return "%02X:%04X" % (a >> 16, a & 0xFFFF)


def rom_page(p):
    kind, _owner = C.kinds(p)
    out = ["# Map of the ROM", "", NOTE,
           "2,621,440 bytes in 80 banks of 32 KB. Bank `80` + n stands at n * `$8000` of the file; the game runs it at `80` to `CF` (FastROM), and as banks `00` to `4F` only in the first instructions after a reset or an NMI. [engine.md](engine.md) tells how the parts work together.", "",
           "The bytes of each bank: instructions with their jump tables, data that a codec turns into files, other data with a name, data that nothing reads, free, and not yet explained.", "",
           "| Bank | Code | Codecs | Tables | Unread | Free | Unknown | Modules |", "|---|---|---|---|---|---|---|---|"]
    regions = sorted((r for r in p.db.regions), key=lambda r: r.off)
    total = [0] * len(C.KINDS)
    for b in range(p.n // C.BANK):
        row = [kind.count(k, b * C.BANK, (b + 1) * C.BANK) for k in range(len(C.KINDS))]
        total = [t + n for t, n in zip(total, row)]
        mods = list(dict.fromkeys(r.module for r in regions if r.off < (b + 1) * C.BANK and r.offend > b * C.BANK))
        out.append("| %02X | %s | %s |" % (0x80 | b, " | ".join("{:,}".format(n) if n else "" for n in row), ", ".join(mods)))
    out += ["| all | %s | |" % " | ".join("{:,}".format(n) for n in total), "", "## Ranges", "",
            "One line for each source file that the build writes (`build/x/src/`), in the order of the ROM.", "", "| Range | Module | File | Begins with |", "|---|---|---|---|"]
    k = 0
    while k < len(regions):
        r, last = regions[k], regions[k]
        while r.module == "packed" and k + 1 < len(regions) and regions[k + 1].module == "packed" and regions[k + 1].off == last.offend and r.start & 0xFFFF == 0x8000:
            k += 1
            last = regions[k]
        k += 1
        first = next((p.labels[o].name for o in sorted(o for o in p.labels if r.off <= o < last.offend) if C.named(p.labels[o])), "")
        if first.startswith("Packed_"):
            first = "blocks of the archive"
        name = r.path if r is last else "%s to %s" % (r.path, os.path.basename(last.path))
        out.append("| %s-%s | %s | `%s` | %s |" % (C.address(r.off), C.address(last.offend - 1), r.module, name, first and ("`%s`" % first if " " not in first else first)))
    return "\n".join(out) + "\n"


def ram_page(p):
    once = {(s.addr, s.size, s.name, s.args.get("in")): s for s in p.db.ram}         # two modules may both have the line of a cell they share
    syms = sorted(once.values(), key=lambda s: (s.addr >> 16 == 0x70, s.addr, -s.size, s.name))
    out = ["# Map of work RAM", "", NOTE,
           "The cells and tables with a name, from `db/modules/*/ram.txt`. A place may have several names: menus, fights, maps, the world map and the casino use the same memory one after the other, and \"where\" "
           "says in which code a name holds. Single cells are only counted here; `python tools/show.py 7E:0A8D` tells who uses one.", "",
           "| Area | Names | Bytes with a name |", "|---|---|---|"]
    ends = [a for a, _n in AREAS]

    def area(a):
        return max((x for x in ends if x <= a and (x >> 16 == a >> 16 or x >> 16 == 0x7E == a >> 16)), default=None)
    for start, name in AREAS:
        mine = [s for s in syms if area(s.addr) == start]
        held = set()
        for s in mine:
            held.update(range(s.addr, s.addr + s.size))
        out.append("| %s, from %s | %d | %s |" % (name, place(start), len(mine), "{:,}".format(len(held))))
    out += ["", "## Tables and buffers of %d bytes or more" % SMALL, "", "| Place | Bytes | Name | Module | Where | |", "|---|---|---|---|---|---|"]
    for s in syms:
        if s.size >= SMALL:
            where = s.args.get("in") or s.args.get("range") or (s.scope if s.scope and s.scope != "global" else "")
            out.append("| %s | %s | `%s` | %s | %s | %s |" % (place(s.addr), "$%X" % s.size, s.name, s.module, where, (s.args.get("note") or "").replace("|", "/")))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    check = ap.parse_args().check
    p, old = C.load(), []
    for name, make in (("rom-map.md", rom_page), ("ram-map.md", ram_page)):
        path, text = os.path.join(PAGES, name), make(p)
        if check:
            have = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
            if have != text:
                old.append("docs/" + name)
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
    if check:
        print("%s: OLD, run python tools/game/maps.py" % ", ".join(old) if old else "docs/rom-map.md, docs/ram-map.md: as the database says")
    return int(bool(old))


if __name__ == "__main__":
    sys.exit(main())
