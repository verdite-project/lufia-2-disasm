"""The tables of the Ancient Cave as text (docs/cave.md, docs/formats/cave.md).

    python tools/formats/cave/cli.py extract  [--assets assets/cave]
    python tools/formats/cave/cli.py build    [--assets assets/cave] [--build-dir build/cave]
    python tools/formats/cave/cli.py verify   [--build-dir build/cave]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/cave/cli.py errors   [--build-dir build/cave]     wrong files must give their messages

`build` extracts a missing or empty tree first and never changes one that is there.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE, os.path.join(os.path.dirname(HERE), "stats")):
    if _p not in sys.path:
        sys.path.append(_p)

import cvtables as C                    # noqa: E402
from actortext import TextError         # noqa: E402
from snesdis import profile             # noqa: E402

ROOT = profile.current().root


def assets_dir():
    return os.path.join(os.environ.get("LUFIA2_ASSETS") or os.path.join(ROOT, "assets"), "cave")


def verify(rom, build_dir):
    folder = os.path.join(build_dir, "verify", "cave")
    shutil.rmtree(folder, ignore_errors=True)
    C.extract(rom, folder)
    out = C.build(folder)
    bad = [n for n, a, z in C.ranges() if out[n] != C.take(rom, a, z - a)]
    print("cave: %d tables, %d bytes: %s" % (len(C.ranges()), sum(z - a for _n, a, z in C.ranges()), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


# file, what is replaced, by what, a part of the message
FAULTS = (
    ("chests", "\ncommon ", "\nrare ", "8 lines with common, not 9"),
    ("chests", "\nkept $", "\nkept $7", "is not between 1 and 466"),
    ("chests", "\nrare ", "\nraer ", "one of treasure common kept rare"),
    ("monsters", "pair 7 ", "pair 8 ", "pair 7 comes next"),
    ("monsters", "pair 9 $", "pair 9 $F", "is not between 0 and 191"),
    ("monsters", "monster $05 ", "monster $06 ", "monster $05 comes next"),
    ("tilesets", "floors 21 30", "floors 21 40", "`floors 21 30 tileset N` comes next"),
    ("tilesets", " song $", " sing $", "unknown name 'sing'"),
    ("patterns", " y 6 ", " y 60 ", "outside of the 48 x 42 squares"),
    ("patterns", "near $20 ", "near $20 1 ", "`near $20` and 16 numbers"),
)


def errors(rom, build_dir):
    folder, bad = os.path.join(build_dir, "errors", "cave"), 0
    shutil.rmtree(folder, ignore_errors=True)
    C.extract(rom, folder)
    for name, old, new, want in FAULTS:
        path = os.path.join(folder, name + ".txt")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if old not in text:
            print("cave: %s has no %r to spoil" % (name, old))
            bad += 1
            continue
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, new, 1))
        try:
            C.build(folder)
            said = "nothing"
        except TextError as e:
            said = str(e)
        if want not in said:
            print("cave: %r for %r: want %r, got: %s" % (new, old, want, said))
            bad += 1
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("cave: %d wrong files, %d without the right message" % (len(FAULTS), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors"))
    ap.add_argument("--assets", default=assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "cave"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command in ("verify", "errors"):
            return {"verify": verify, "errors": errors}[a.command](rom, a.build_dir)
        if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
            C.extract(rom, a.assets)
        if a.command == "build":
            out = os.path.join(a.build_dir, "assets", "cave")
            os.makedirs(out, exist_ok=True)
            for name, data in C.build(a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
    except TextError as e:
        raise SystemExit("error: %s" % e) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
