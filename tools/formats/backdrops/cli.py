"""The backgrounds of the fights as files (docs/formats/backdrops.md).

    python tools/formats/backdrops/cli.py extract  [--assets assets/backdrops]
    python tools/formats/backdrops/cli.py build    [--assets assets/backdrops] [--build-dir build/backdrops]
    python tools/formats/backdrops/cli.py verify   [--build-dir build/backdrops]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/backdrops/cli.py errors                                  edits that must be refused, and some that must build
    python tools/formats/backdrops/cli.py render   [--assets ...] [--out build/backdrops/pictures]      every background as a picture, to look at
    python tools/formats/backdrops/cli.py stats                                   counts
    python tools/formats/backdrops/cli.py manifest                                write db/assets/backdrops.txt
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                  # noqa: E402
import bdtree as T              # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = profile.current().root


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-backdrops")
    shutil.rmtree(top, ignore_errors=True)
    T.write_tree(T.from_rom(rom), top, look=False)
    blocks, ranges = T.built(T.read(top))
    archive = packing.Archive(rom)
    bad = ["block %d" % i for i, b in blocks.items() if b != archive.block(i)] + [name for at, n, name, _label, b in ranges if b != T.cut(rom, at, n)]
    print("backdrops: %d packed blocks, %d bytes; %d parts of the plain banks, %d bytes: %s"
          % (len(blocks), sum(map(len, blocks.values())), len(ranges), sum(r[1] for r in ranges), "all as in the ROM" if not bad else "DIFFERENT: " + " ".join(bad)))
    return int(bool(bad))


def load(a, rom):
    if not os.path.isdir(a.assets) or not os.listdir(a.assets):
        T.write_tree(T.from_rom(rom), a.assets)
    return T.read(a.assets)


def stats(t):
    print("%d backgrounds of %d maps, %d sets of tiles with %d tiles, %d palettes" % (len(t.records), len(t.maps), len(t.tiles), sum(len(b) for b in t.tiles) // 32, len(t.palettes)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "render", "stats", "manifest"))
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "backdrops"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "backdrops", "pictures"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            T.write_tree(T.from_rom(rom), a.assets)
        elif a.command == "build":
            _blocks, ranges = T.built(load(a, rom))
            folder = os.path.join(a.build_dir, "assets", "backdrops")
            os.makedirs(folder, exist_ok=True)
            for _at, _n, name, _label, b in ranges:
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(b)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "errors":
            import bdtest
            return bdtest.errors(rom)
        elif a.command == "render":
            t = load(a, rom)
            T.render(t, a.out)
            print("%d pictures in %s" % (T.COUNT, a.out))
        elif a.command == "stats":
            stats(T.from_rom(rom))
        else:
            ranges = T.built(T.from_rom(rom))[1]
            with open(os.path.join(ROOT, "db", "assets", "backdrops.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/backdrops.txt -- the backgrounds of the fights, rebuilt by tools/formats/backdrops/cli.py from assets/backdrops/ (docs/formats/backdrops.md).\n"
                        "# Written by `python tools/formats/backdrops/cli.py manifest`. The packed blocks go through the hook packed_blocks.\n"
                        "!build {python} tools/formats/backdrops/cli.py build --build-dir {build}\n\n"
                        + "".join("%02X:%04X  +$%X  {build}/assets/backdrops/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, n, name, label) for at, n, name, label, _b in ranges))
    except (T.MapError, FileNotFoundError) as e:
        raise SystemExit("error: backdrops: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
