"""The menus as files (docs/formats/menu.md).

    python tools/formats/menu/cli.py extract  [--assets assets/menu]
    python tools/formats/menu/cli.py build    [--assets assets/menu] [--build-dir build/menu-data]
    python tools/formats/menu/cli.py verify   [--build-dir build/menu-data]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/menu/cli.py windows  [--assets assets/menu] --build-dir BUILD
                                              after `build.py --mod --build-dir BUILD`: places and sizes of windows.txt into BUILD/lufia2.sfc

`build` extracts a missing or empty tree first and never changes one that is there.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutree as D                    # noqa: E402
import packing                          # noqa: E402
from menutables import StatError        # noqa: E402
from snesdis import profile             # noqa: E402


def verify(rom, build_dir):
    folder = os.path.join(build_dir, "verify", "menu")
    shutil.rmtree(folder, ignore_errors=True)
    archive = packing.Archive(rom)
    D.extract(rom, archive, folder)
    out, ranges = D.build(folder), D.ranges()
    bad = [n for n, r in ranges.items() if out[n] != r.data(rom)]
    blocks = D.map_blocks(folder, archive)
    bad += ["block %d" % n for n, data in blocks.items() if data != archive.block(n)]
    numbers = D.windows_read(D.read(folder, D.WINDOWS), rom)
    bad += ["windows.txt: %s %s" % (s.kind, s.name) for s, _at, old, new in numbers if old != new]
    print("menu: %d ranges, %d bytes; %d maps in packed blocks; %d numbers of %d windows and boxes in the code: %s" % (
        len(ranges), sum(r.end - r.at for r in ranges.values()), len(blocks), len(numbers), len(D.sites()), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "windows"))
    ap.add_argument("--assets", default=D.assets_dir())
    ap.add_argument("--build-dir")
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "windows":
            if not a.build_dir:
                raise SystemExit("error: windows needs the --build-dir of a build with --mod")
            path = os.path.join(a.build_dir, profile.current().name + ".sfc")
            with open(path, "rb") as f:
                image = bytearray(f.read())
            n = D.set_windows(image, D.read(a.assets, D.WINDOWS), rom)
            with open(path, "wb") as f:
                f.write(image)
            print("%s: %d numbers of windows are others than in the original" % (path, n))
            return 0
        build_dir = a.build_dir or os.path.join(profile.current().root, "build", "menu-data")
        if a.command == "verify":
            return verify(rom, build_dir)
        if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
            D.extract(rom, packing.Archive(rom), a.assets)
        if a.command == "build":
            out = os.path.join(build_dir, "assets", "menu")
            os.makedirs(out, exist_ok=True)
            for name, data in D.build(a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
    except OSError as e:
        raise SystemExit("error: %s" % e) from None
    except StatError as e:
        raise SystemExit("error: %s" % e) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
