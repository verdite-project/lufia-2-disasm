"""The maps, their metatiles, tiles, palettes, records and chests as files (docs/map.md).

    python tools/formats/maps/cli.py extract  [--assets assets/maps]
    python tools/formats/maps/cli.py build    [--assets assets/maps] [--build-dir build/maps]
    python tools/formats/maps/cli.py verify   [--build-dir build/maps]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/maps/cli.py errors                                 edits that must be refused, and some that must build
    python tools/formats/maps/cli.py render   [--assets ...] [--out build/maps/pictures] [MAP ...]      a picture of each map (hexadecimal numbers), to look at
    python tools/formats/maps/cli.py sheets   [--assets ...]                the pictures for Tiled in look/ anew, after a change of tiles, metatiles or colours
    python tools/formats/maps/cli.py stats                                  counts
    python tools/formats/maps/cli.py manifest                               write db/assets/maps.txt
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

import mpblocks as B            # noqa: E402
import mprecord                 # noqa: E402
import mptree as T              # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = profile.current().root


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-maps")
    shutil.rmtree(top, ignore_errors=True)
    T.write(T.from_rom(rom), top, look=False)
    t = T.read(top, rom)
    blocks, want = T.blocks(t), B.rom_blocks(rom)
    parts = T.ranges(t, rom)
    bad = [("%s/%s" % B.BLOCKS[i]) for i in want if blocks.get(i) != want[i]] + [name for at, n, name, _label, b in parts if b != T.cut(rom, at, n)]
    print("maps: %d packed blocks, %d bytes; %d parts of the plain banks, %d bytes: %s"
          % (len(want), sum(map(len, want.values())), len(parts), sum(p[1] for p in parts), "all as in the ROM" if not bad else "DIFFERENT: " + " ".join(bad)))
    return int(bool(bad))


def load(a, rom):
    if not os.path.isdir(a.assets) or not os.listdir(a.assets):
        T.write(T.from_rom(rom), a.assets)
    return T.read(a.assets, rom)


def _render(job):
    import mprender
    assets, out, numbers = job
    t = T.read(assets, profile.current().read_rom())
    for m in numbers:
        mprender.write_rgb(os.path.join(out, "%02X.png" % m), *mprender.picture(t, m))
    return len(numbers)


def render(a):
    from concurrent.futures import ProcessPoolExecutor
    numbers = [int(m, 16) for m in a.maps] or list(range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS))
    if min(numbers) < B.FIRST_MAP or max(numbers) >= B.FIRST_MAP + B.MAPS:
        raise B.MapError("the maps are 02 to %02X" % (B.FIRST_MAP + B.MAPS - 1))
    jobs = min(4, len(numbers))
    with ProcessPoolExecutor(jobs) as pool:
        n = sum(pool.map(_render, [(a.assets, a.out, numbers[i::jobs]) for i in range(jobs)]))
    print("%d pictures in %s" % (n, a.out))


def stats(t):
    maps = [t.blocks["map", "%02X" % m] for m in range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS)]
    print("%d maps, %d cells on the main layer, sizes %s to %s" % (len(maps), sum(len(x.layers[1].cells) for x in maps),
                                                                  "%d x %d" % min((x.layers[1].width, x.layers[1].height) for x in maps), "%d x %d" % max((x.layers[1].width, x.layers[1].height) for x in maps)))
    print("smallest width %d, height %d; most cells %d" % (min(x.layers[1].width for x in maps), min(x.layers[1].height for x in maps), max(len(x.layers[1].cells) for x in maps)))
    print("ways the back layer moves: " + ", ".join("$%04X %d" % v for v in sorted(collections.Counter(x.layers[0].mode for x in maps).items())))
    print("registers of their own: %d maps; with a pair: %d (further layer %d, moving tiles %d); colour changes: %d" % (
        sum(x.registers[0] != 0 for x in maps), sum(v != 0 for v in t.tables["pair"]), sum(t.pair(m)["layer"] != 0 for m in range(2, 242)),
        sum(t.pair(m)["animated"] != 0 for m in range(2, 242)), sum(v != 0 for v in t.tables["colours"])))
    print("%d metatiles in %d sets, %d tiles in %d sets" % (sum(len(b.tiles) for k, b in t.blocks.items() if k[0] == "metatiles"), sum(k[0] == "metatiles" for k in t.blocks),
                                                          sum(len(b) // (16 if k[1][0] == "f" else 32) for k, b in t.blocks.items() if k[0] == "tiles"), sum(k[0] == "tiles" for k in t.blocks)))
    rows, used = collections.Counter(), collections.Counter()
    for r in t.records:
        for k, lines, _steps in mprecord.decode(r):
            rows[k] += len(lines)
            used[k] += bool(lines)
    print("rows of the records (maps with them): " + ", ".join("%s %d (%d)" % (mprecord.TABLES[k][0], rows[k], used[k]) for k in mprecord.TABLES))
    count, lists = mprecord.decode_chests(t.chests)
    print("chests: %d on %d maps, %d counted; longest record %d bytes" % (sum(map(len, lists)), sum(map(bool, lists)), count, max(map(len, t.records))))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "render", "sheets", "stats", "manifest"))
    ap.add_argument("maps", nargs="*")
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "maps"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "maps", "pictures"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            T.write(T.from_rom(rom), a.assets)
        elif a.command == "build":
            t = load(a, rom)
            folder = os.path.join(a.build_dir, "assets", "maps")
            os.makedirs(folder, exist_ok=True)
            for _at, _n, name, _label, b in T.ranges(t, rom):
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(b)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "errors":
            import mptest
            return mptest.errors(rom)
        elif a.command == "render":
            load(a, rom)
            render(a)
        elif a.command == "sheets":
            import mprender
            mprender.sheets(load(a, rom), os.path.join(a.assets, "look"))
        elif a.command == "stats":
            stats(T.from_rom(rom))
        else:
            parts = T.ranges(T.from_rom(rom), rom)
            with open(os.path.join(ROOT, "db", "assets", "maps.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/maps.txt -- tables, palettes and records of the maps, rebuilt by tools/formats/maps/cli.py from assets/maps/ (docs/map.md).\n"
                        "# Written by `python tools/formats/maps/cli.py manifest`. The packed blocks of the maps go through the hook packed_blocks.\n"
                        "!build {python} tools/formats/maps/cli.py build --build-dir {build}\n\n"
                        + "".join("%02X:%04X  +$%X  {build}/assets/maps/%s.bin  label=%s\n" % (at >> 16, at & 0xFFFF, n, name, label) for at, n, name, label, _b in parts))
    except (B.MapError, FileNotFoundError) as e:
        raise SystemExit("error: maps: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
