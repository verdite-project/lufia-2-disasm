"""The texts outside of the scripts as files (docs/formats/text.md).

    python tools/formats/text/cli.py extract  [--assets assets/text]
    python tools/formats/text/cli.py build    [--assets assets/text] [--build-dir build/text]
    python tools/formats/text/cli.py verify   [--build-dir build/text]         both, in a fresh directory, and the comparison with the ROM
    python tools/formats/text/cli.py errors                                    wrong and changed files: what is refused, what moves
    python tools/formats/text/cli.py manifest                                  write db/assets/text.txt
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import texttree as D                                    # noqa: E402
import textmenu as M                                    # noqa: E402
from snesdis import profile                             # noqa: E402
from snesdis.c816 import fa                             # noqa: E402

ROOT = profile.current().root
MANIFEST = os.path.join(ROOT, "db", "assets", "text.txt")


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-text")
    shutil.rmtree(top, ignore_errors=True)
    D.extract(top, rom)
    out = D.build(top, rom)
    bad = [n for n, _l, part, _h in D.PARTS if out[n] != D.data(part, rom)]
    print("text: %d ranges, %d bytes: %s" % (len(out), sum(map(len, out.values())), "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
    return int(bool(bad))


def manifest():
    rows = ["# db/assets/text.txt -- texts of the menus and of the fights, names, descriptions, credits, rebuilt by tools/formats/text/cli.py from assets/text/.",
            "# Written by `python tools/formats/text/cli.py manifest`. What they are: docs/formats/text.md.",
            "!build {python} tools/formats/text/cli.py build --build-dir {build}", ""]
    rows += ["%s  +$%X  {build}/assets/text/%s.bin" % (fa(p.start), p.end - p.start, n) + ("  label=" + label if label else "") for n, label, p, _h in D.PARTS]
    return "\n".join(rows) + "\n"


def errors(rom):
    """Cases made of the smallest texts: (what, object, lines, what the message holds or the bytes)."""
    area = M.Area("case", 0x8E8000, 0x8E800C)
    rows = ['T8E_8000:', '"AB{goto T8E_8008}{end}"', "T8E_8008:", '"CD{line}{end}"']
    small = D.T.Table("case", 0, 0, 0)
    cases = [
        ("as it is", area, rows, b"AB\3\3\x08\x80\0\0CD\n\0"),
        ("shorter", area, rows[:3] + ['"C{end}"'], b"AB\3\3\x08\x80\0\0C\0\0\0"),
        ("shorter, runs on", area, rows[:1] + ['"A{line}"'] + rows[2:], b"A\n" + b"\x0F" * 6 + b"CD\n\0"),
        ("too long", area, rows[:3] + ['"CDE{line}{end}"'], "1 more than its room"),
        ("no such label", area, rows[:1] + ['"{goto T8E_9000}"'] + rows[2:], "no label"),
        ("no such command", area, rows[:1] + ['"{gold}"'] + rows[2:], "not known"),
        ("no such colour", area, rows[:1] + ['"{colour 8}"'] + rows[2:], "8 is too large"),
        ("no such letter", area, rows[:1] + ['"\u00e4"'] + rows[2:], "no letter"),
        ("label twice", area, rows + rows[:2], "stands twice"),
        ("label taken away", area, ["T8E_8000: room 8", '"AB{end}"'], "labels must not be"),
        ("table", small, ['0 2: "A"', '1: "BC"'], b"\6\0\x08\0\6\0A\0BC\0"),
        ("number left out", small, ['0: "A"', '2: "BC"'], "number 1 is missing"),
        ("number twice", small, ['0: "A"', '0: "BC"'], "stands twice"),
        ("no quotes", small, ["0: A"], "quotes"),
        ("name too long", D.T.Fixed("case", 0, 4, 4), ['0: "ABCDE"'], "room for 4 letters"),
        ("name too much", D.T.Fixed("case", 0, 4, 4), ['0: "A"', '1: "B"'], "1 names, not 2"),
    ]
    bad = 0
    for what, part, text, want in cases:
        try:
            got = part.build(list(enumerate(text, 1)))
        except M.MenuError as e:
            got = str(e)
        ok = got == want if isinstance(want, bytes) else isinstance(got, str) and want in got
        bad += not ok
        if not ok:
            print("%s: %r, not %r" % (what, got, want))
    for name, _l, part, _h in D.PARTS:                  # every command of the ROM means the same when it is written again
        if isinstance(part, M.Area):
            b = D.data(part, rom)
            for p, n in part.spans(b):
                if b[p] < 0x10 and M.parse(M.show(b, p, part.target), part.address) != b[p:p + n]:
                    bad += 1
                    print("%s: %s is not %s" % (name, M.show(b, p, part.target), b[p:p + n].hex()))
    print("text: %d cases, %d failures" % (len(cases), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "manifest"))
    ap.add_argument("--assets", default=D.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "text"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            D.extract(a.assets, rom)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                D.extract(a.assets, rom)
            folder = os.path.join(a.build_dir, "assets", "text")
            os.makedirs(folder, exist_ok=True)
            for name, data in D.build(a.assets, rom).items():
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "errors":
            return errors(rom)
        else:
            with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                f.write(manifest())
    except (M.MenuError, D.evtext.TextError) as e:
        raise SystemExit("error: text: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
