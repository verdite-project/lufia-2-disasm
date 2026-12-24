"""The world map and the bottom of the sea as files (docs/map.md, "The world map").

    python tools/formats/world/cli.py extract  [--assets assets/world]
    python tools/formats/world/cli.py build    [--assets assets/world] [--build-dir build/world]
    python tools/formats/world/cli.py verify   [--build-dir build/world]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/world/cli.py errors                                  edits that must be refused, and some that must build
    python tools/formats/world/cli.py render   [--assets ...] [--out build/world/pictures]      both maps as pictures of 4096 x 4096 pixels, to look at
    python tools/formats/world/cli.py stats                                   counts
    python tools/formats/world/cli.py manifest                                write db/assets/world.txt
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
import wdtree as T              # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = profile.current().root


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-world")
    shutil.rmtree(top, ignore_errors=True)
    T.write_tree(T.from_rom(rom), top, look=False)
    blocks, ranges = T.built(T.read(top))
    archive = packing.Archive(rom)
    bad = ["block %d" % i for i, b in blocks.items() if b != archive.block(i)] + [name for at, n, name, _label, b in ranges if b != T.cut(rom, at, n)]
    print("world: %d packed blocks, %d bytes; %d parts of the plain banks, %d bytes: %s"
          % (len(blocks), sum(map(len, blocks.values())), len(ranges), sum(r[1] for r in ranges), "all as in the ROM" if not bad else "DIFFERENT: " + " ".join(bad)))
    return int(bool(bad))


def load(a, rom):
    if not os.path.isdir(a.assets) or not os.listdir(a.assets):
        T.write_tree(T.from_rom(rom), a.assets)
    return T.read(a.assets)


def stats(t):
    for w in T.WORLDS:
        cells = t.maps[w.name][:T.SIDE * T.SIDE]
        ground = collections.Counter(t.squares[w.name][c][1] for c in cells)
        print("%s: %d blocks, %d squares, %d of them on the map; ground of the %d squares of the map: %s"
              % (w.name, len(T.number_blocks(t.maps[w.name])[1]), len(t.squares[w.name]), len(set(cells)), len(cells), ", ".join("$%02X %d" % g for g in sorted(ground.items()))))
        if t.cycles[w.name]:
            print("  colours that turn: " + ", ".join("%d to %d every %d frames" % (16 * i + 1, 16 * i + 1 + (v & 255), v >> 8) for i, v in sorted(t.cycles[w.name][2].items())))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "render", "stats", "manifest"))
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "world"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "world", "pictures"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            T.write_tree(T.from_rom(rom), a.assets)
        elif a.command == "build":
            _blocks, ranges = T.built(load(a, rom))
            folder = os.path.join(a.build_dir, "assets", "world")
            os.makedirs(folder, exist_ok=True)
            for _at, _n, name, _label, b in ranges:
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(b)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "errors":
            import wdtest
            return wdtest.errors(rom)
        elif a.command == "render":
            t = load(a, rom)
            for w in T.WORLDS:
                T.picture(t, w.name, os.path.join(a.out, w.name + ".png"))
            print("2 pictures in %s" % a.out)
        elif a.command == "stats":
            stats(T.from_rom(rom))
        else:
            ranges = T.built(T.from_rom(rom))[1]
            with open(os.path.join(ROOT, "db", "assets", "world.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/world.txt -- the world map, rebuilt by tools/formats/world/cli.py from assets/world/ (docs/map.md).\n"
                        "# Written by `python tools/formats/world/cli.py manifest`. The packed blocks go through the hook packed_blocks.\n"
                        "!build {python} tools/formats/world/cli.py build --build-dir {build}\n\n"
                        + "".join("%02X:%04X  +$%X  {build}/assets/world/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, n, name, label) for at, n, name, label, _b in ranges))
    except (T.MapError, FileNotFoundError) as e:
        raise SystemExit("error: world: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
