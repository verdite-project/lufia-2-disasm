#!/usr/bin/env python3
"""What each bank of the ROM holds as far as the database knows: python tools/game/banks.py [BANK ...]

    code      instructions found by the trace (db/modules/*/code.txt)
    pointers  tables of code addresses and typed pointers
    codec     ranges a codec rebuilds (db/assets/)
    free      `filler` lines and runs of one byte at the end of a file
    rest      data that is still a slice of the ROM

With banks named, also the pieces of each: the labels that code or tables refer to, with their distance to the next one."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import snesdis  # noqa: E402,F401  (finds the toolkit)

BANK = 0x8000


def load():
    from snesdis import db
    from snesdis.model import analysis
    from snesdis.trace import run
    os.chdir(ROOT)
    d = db.DB()
    return analysis.Program(run.load_image(d), d)


def kinds(p):
    """One letter for each byte of the ROM."""
    from snesdis.c816 import to_off
    out = bytearray(b"r" * p.n)
    for start, end, *_ in p.db.fillers:
        o = to_off(start)
        out[o:o + end - start] = b"f" * (end - start)
    for reg in p.regions:                       # the free end of a file
        at = reg.offend
        while at > reg.off and p.img[at - 1] == p.img[reg.offend - 1] and p.kind[at - 1] == 0 and p.img[reg.offend - 1] in (0, 0xFF):
            at -= 1
        if reg.offend - at >= 16:
            out[at:reg.offend] = b"f" * (reg.offend - at)
    for o, (size, *_) in p.ptr_fields.items():
        out[o:o + size] = b"p" * size
    for o, e, _asset in p.assets:
        out[o:e] = b"a" * (e - o)
    for o in range(p.n):
        if p.kind[o] == 1:
            out[o] = ord("c")
        elif p.kind[o] == 2:                    # the bytes of an instruction behind the first
            out[o] = ord("c")
    for o, tb in p.table_at.items():
        out[o:o + tb.end - tb.start] = b"p" * (tb.end - tb.start)
    return out


def main(argv):
    p = load()
    k = kinds(p)
    print("bank    code pointers   codec    free    rest")
    total = [0] * 5
    chosen = {int(a, 16) & 0x7F for a in argv}
    for b in range(p.n // BANK):
        row = [k[b * BANK:(b + 1) * BANK].count(c) for c in b"cpafr"]
        total = [t + n for t, n in zip(total, row)]
        if not chosen or b in chosen:
            print("%02X   %7d %8d %7d %7d %7d" % (0x80 | b, *row))
    print("all  %7d %8d %7d %7d %7d" % tuple(total))
    for b in sorted(chosen):
        print("\nbank %02X" % (0x80 | b))
        at = sorted(o for o, lb in p.labels.items() if b * BANK <= o < (b + 1) * BANK and p.kind[o] != 1)
        for o, e in zip(at, at[1:] + [(b + 1) * BANK]):
            if k[o] not in b"fc":
                n = next((i for i in range(o, e) if p.kind[i]), e) - o
                print("  %02X:%04X  %6d  %s  %s" % (0x80 | b, 0x8000 | o & 0x7FFF, n, {"p": "pointers", "a": "codec", "r": "rest"}[chr(k[o])], p.labels[o].name))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
