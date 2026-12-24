#!/usr/bin/env python3
"""What every byte of the ROM is, as far as the database knows.

    python tools/game/coverage.py              a line for each bank, then the ranges nobody has explained
    python tools/game/coverage.py --banks      only the table
    python tools/game/coverage.py --list 9F A1 every piece of these banks
    python tools/game/coverage.py --max N      exit status 1 if more than N bytes are unexplained

    code      instructions found by the trace, and the tables of code addresses and typed pointers between them
    codec     ranges that a codec turns into files and back (db/assets/)
    tables    data behind a label with a name (db/modules/*/labels.txt)
    unread    the same behind a name that begins with Unused_: known to be read by nothing
    free      `filler` lines, and runs of one byte at the end of a source file
    unknown   everything else: data behind an automatic label, or behind none

A byte is counted once, in the first of these that fits. An automatic label inside a named table does not end it when every instruction that
names it has an expression of its own (db/modules/*/operands.txt: Table+1), or when data.txt gives the table a type and a length."""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import snesdis  # noqa: E402,F401  (finds the toolkit)

BANK = 0x8000
KINDS = "code codec tables unread free unknown".split()
CODE, CODEC, TABLE, UNREAD, FREE, UNKNOWN = range(6)


def load():
    from snesdis import db
    from snesdis.model import analysis
    from snesdis.trace import run
    os.chdir(ROOT)
    d = db.DB()
    return analysis.Program(run.load_image(d), d)


def address(o):
    return "%02X:%04X" % (0x80 | o // BANK, 0x8000 | o % BANK)


def named(label):
    """A name that somebody gave: automatic ones end in their address."""
    return bool(label) and not label.name.startswith(("data_", "sub_", "loc_", "tbl_", "@"))


def inside(p):
    """Offsets of automatic labels that belong to the table in front of them."""
    from snesdis.c816 import to_off
    out = set()
    for o, label in p.labels.items():
        if not named(label) and p.kind[o] == 0:
            refs = [site for site, _kind in p.refs.get(o, ())]
            sites = [p.insn_start(site) if p.kind[site] in (1, 2) else None for site in refs]
            if sites and all(s is not None and (0x80 | s // BANK) << 16 | 0x8000 | s % BANK in p.db.operands for s in sites):
                out.add(o)
    for d in p.db.data:
        if d.type in ("bytes", "words", "longs", "struct"):
            a = to_off(d.start)
            out.update(o for o in range(a + 1, a + d.end - d.start) if o in p.labels and not named(p.labels[o]))
    return out


def kinds(p):
    """The kind of each byte, and for data the offset of the label it stands behind."""
    from snesdis.c816 import to_off
    within = inside(p)
    out = bytearray([UNKNOWN]) * p.n
    owner = [None] * p.n
    covered = bytearray(p.n)
    for o, e, _asset in p.assets:
        covered[o:e] = b"\1" * (e - o)
    for reg in p.regions:
        at = None
        for o in range(reg.off, reg.offend):
            if p.kind[o] or covered[o]:
                at = None                       # a label in front of code or a codec range says nothing about the bytes behind it
                continue
            label = p.labels.get(o)
            if label and not label.name.startswith("@") and o not in within:
                at = o
            owner[o] = at
            if at is not None and named(p.labels[at]):
                out[o] = UNREAD if p.labels[at].name.startswith("Unused_") else TABLE
    for reg in p.regions:                       # the free end of a file
        at = reg.offend
        value = p.img[reg.offend - 1]
        while value in (0, 0xFF) and at > reg.off and p.img[at - 1] == value and p.kind[at - 1] == 0:
            at -= 1
        if reg.offend - at >= 16 and not any(o in p.labels and named(p.labels[o]) for o in range(at, reg.offend)):
            out[at:reg.offend] = bytes([FREE]) * (reg.offend - at)
    for start, end, *_ in p.db.fillers:
        o = to_off(start)
        out[o:o + end - start] = bytes([FREE]) * (end - start)
    for o, table in p.table_at.items():
        if getattr(table, "to_code", True):
            out[o:o + table.end - table.start] = bytes([CODE]) * (table.end - table.start)
    for o, (size, *_) in p.ptr_fields.items():
        if out[o] == UNKNOWN:
            out[o:o + size] = bytes([CODE]) * size
    for o, e, _asset in p.assets:
        out[o:e] = bytes([CODEC]) * (e - o)
    for o in range(p.n):
        if p.kind[o] in (1, 2):
            out[o] = CODE
    return out, owner


def pieces(p, kind, owner, first, last):
    """(start, end, kind, label) of the runs of one kind behind one label."""
    asset = {o: (e, a) for o, e, a in p.assets}
    o = first
    while o < last:
        if o in asset:
            yield o, min(asset[o][0], last), CODEC, p.labels.get(o)
            o = asset[o][0]
            continue
        e = o + 1
        while e < last and kind[e] == kind[o] and owner[e] == owner[o] and e not in asset:
            e += 1
        yield o, e, kind[o], p.labels.get(owner[o]) if owner[o] is not None else None
        o = e


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banks", action="store_true")
    ap.add_argument("--list", nargs="+", metavar="BANK")
    ap.add_argument("--max", type=int)
    args = ap.parse_args(argv)
    p = load()
    kind, owner = kinds(p)
    if args.list:
        for bank in args.list:
            b = int(bank, 16) & 0x7F
            for o, e, k, label in pieces(p, kind, owner, b * BANK, (b + 1) * BANK):
                print("%s +$%-5X %-8s %s" % (address(o), e - o, KINDS[k], label.name if label else ""))
        return 0
    print("bank " + "".join("%9s" % k for k in KINDS))
    total = [0] * len(KINDS)
    for b in range(p.n // BANK):
        row = [kind.count(k, b * BANK, (b + 1) * BANK) for k in range(len(KINDS))]
        total = [t + n for t, n in zip(total, row)]
        print("%02X   " % (0x80 | b) + "".join("%9d" % n for n in row))
    print("all  " + "".join("%9d" % n for n in total))
    if not args.banks:
        print("\nnot explained: %d bytes" % total[UNKNOWN])
        for o, e, k, label in pieces(p, kind, owner, 0, p.n):
            if k == UNKNOWN:
                print("  %s +$%-5X %s" % (address(o), e - o, label.name if label else "no label"))
    if args.max is not None and total[UNKNOWN] > args.max:
        print("MORE THAN %d BYTES NOT EXPLAINED" % args.max)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
