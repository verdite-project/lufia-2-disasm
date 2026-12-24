"""The palettes that lie in the ROM as they are, as files for GIMP and other programs (docs/formats/colours.md).

    python tools/formats/colours/cli.py extract  [--assets assets/colours]
    python tools/formats/colours/cli.py build    [--assets assets/colours] [--build-dir build/colours]
    python tools/formats/colours/cli.py verify   [--build-dir build/colours]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/colours/cli.py errors   [--build-dir build/colours]     wrong files must give their messages
    python tools/formats/colours/cli.py manifest                                 writes db/assets/colours.txt
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

from snesdis import profile     # noqa: E402
import coltree as T             # noqa: E402

ROOT = profile.current().root


def fresh(rom, build_dir, name):
    top = os.path.join(build_dir, name)
    shutil.rmtree(top, ignore_errors=True)
    T.write_tree(rom, top)
    return top


def verify(rom, build_dir):
    out = T.read(fresh(rom, build_dir, "verify-colours"))
    bad = [item[0] for item in T.FILES if out[item[0]] != T.original(rom, item)]
    print("colours: %d files, %d bytes: %s" % (len(T.FILES), sum(map(len, out.values())), "all as in the ROM" if not bad else "DIFFERENT: " + " ".join(bad)))
    return int(bool(bad))


CASES = (("a line less", lambda t: t.rsplit("\n", 2)[0] + "\n", "must keep its"), ("a line more", lambda t: t + "  0   0   0\n", "must keep its"),
         ("a word", lambda t: t.replace("  0   0   0", "red green blue", 1), "want three numbers"), ("256", lambda t: t.replace("  0   0   0", "256   0   0", 1), "want three numbers"),
         ("another form", lambda t: "JASC-PAL\n" + t, "GIMP"))


def errors(rom, build_dir):
    top, bad = fresh(rom, build_dir, "errors-colours"), 0
    path = os.path.join(top, "title.gpl")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for name, change, want in CASES:
        if change(text) == text:
            print("colours: %s changes nothing" % name)
            bad += 1
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(change(text))
        try:
            T.read(top)
            said = "nothing"
        except T.MapError as e:
            said = str(e)
        if want not in said or "title.gpl" not in said:
            print("colours: %s: want %r, got: %s" % (name, want, said))
            bad += 1
    print("colours: %d wrong files, %d without the right message" % (len(CASES), bad))
    return int(bool(bad))


def manifest():
    rows = ["%02X:%04X  +$%X  {build}/assets/colours/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, size, name, label) for name, at, size, _first, label in sorted(T.FILES, key=lambda i: i[1])]
    with open(os.path.join(ROOT, "db", "assets", "colours.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# db/assets/colours.txt -- palettes that lie in the ROM as they are, rebuilt by tools/formats/colours/cli.py from assets/colours/ (docs/formats/colours.md).\n"
                "# Written by `cli.py manifest`.\n!build {python} tools/formats/colours/cli.py build --build-dir {build}\n\n" + "".join(rows))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "manifest"))
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "colours"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    if a.command in ("verify", "errors"):
        return {"verify": verify, "errors": errors}[a.command](rom, a.build_dir)
    if a.command == "manifest":
        manifest()
        return 0
    if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
        T.write_tree(rom, a.assets)
    if a.command == "build":
        try:
            out = T.read(a.assets)
        except T.MapError as e:
            raise SystemExit("error: colours: %s" % e) from None
        folder = os.path.join(a.build_dir, "assets", "colours")
        os.makedirs(folder, exist_ok=True)
        for name, data in out.items():
            with open(os.path.join(folder, name + ".bin"), "wb") as f:
                f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
