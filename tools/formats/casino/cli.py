"""The pictures, screens, colours and tables of the casino as files (docs/formats/casino.md).

    python tools/formats/casino/cli.py extract  [--assets assets/casino]
    python tools/formats/casino/cli.py build    [--assets assets/casino] [--build-dir build/casino-codec]
    python tools/formats/casino/cli.py verify   [--build-dir build/casino-codec]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/casino/cli.py errors                                   edits that must be refused, and some that must build
    python tools/formats/casino/cli.py render   [--assets ...] [--out build/casino-codec/pictures]      the screens as pictures, to look at
    python tools/formats/casino/cli.py stats                                    counts
    python tools/formats/casino/cli.py wins     --rom build/x/lufia2.sfc [--assets ...]    put the wins of wins.txt into a game built with --mod
    python tools/formats/casino/cli.py manifest                                 write db/assets/casino.txt
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                  # noqa: E402
import cstree as T              # noqa: E402
import cstables                 # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.build import modbuild      # noqa: E402
from snesdis.c816 import to_off         # noqa: E402

ROOT = profile.current().root


def verify(build_dir, rom):
    top = os.path.join(build_dir, "verify-casino")
    shutil.rmtree(top, ignore_errors=True)
    T.write_tree(T.from_rom(rom), top, look=False)
    blocks, ranges = T.built(T.read(top))
    archive = packing.Archive(rom)
    bad = ["block %d" % i for i, b in blocks.items() if b != archive.block(i)] + [name for at, n, name, _label, b in ranges if b != T.cut(rom, at, n)]
    bad += ["%s is %d" % x[:2] for x in cstables.put_wins(rom, bytearray(rom), to_off, cstables.read_wins(top))]
    print("casino: %d packed blocks, %d bytes; %d parts of the plain banks, %d bytes; %d numbers of the code: %s"
          % (len(blocks), sum(map(len, blocks.values())), len(ranges), sum(r[1] for r in ranges), len(cstables.WINS), "all as in the ROM" if not bad else "DIFFERENT: " + " ".join(bad)))
    return int(bool(bad))


def load(a, rom):
    if not os.path.isdir(a.assets) or not os.listdir(a.assets):
        T.write_tree(T.from_rom(rom), a.assets)
    return T.read(a.assets)


def wins(a, rom):
    if not a.rom:
        raise T.MapError("wins needs --rom, a game built with --mod")
    with open(a.rom, "rb") as f:
        built = bytearray(f.read())
    try:
        values = cstables.read_wins(a.assets)
    except cstables.TextError as e:
        raise T.MapError(str(e)) from None
    done = cstables.put_wins(rom, built, to_off, values)
    if bytes(built) == rom or os.path.abspath(a.rom) == os.path.abspath(os.path.join(ROOT, profile.current().rom_file)):
        raise T.MapError("%s is the original game; build with --mod first" % a.rom)
    modbuild.fix_checksum(built)
    with open(a.rom, "wb") as f:
        f.write(built)
    print("casino: %s" % (", ".join("%s %d instead of %d" % (n, new, old) for n, old, new in done) or "the wins are as they were"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "render", "stats", "wins", "manifest"))
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "casino-codec"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "casino-codec", "pictures"))
    ap.add_argument("--rom")
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            T.write_tree(T.from_rom(rom), a.assets)
        elif a.command == "build":
            _blocks, ranges = T.built(load(a, rom))
            folder = os.path.join(a.build_dir, "assets", "casino")
            os.makedirs(folder, exist_ok=True)
            for _at, _n, name, _label, b in ranges:
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(b)
        elif a.command == "verify":
            return verify(a.build_dir, rom)
        elif a.command == "errors":
            import cstest
            return cstest.errors(rom)
        elif a.command == "render":
            print("%d pictures in %s" % (T.render(load(a, rom), a.out), a.out))
        elif a.command == "stats":
            t = T.from_rom(rom)
            print("%d sets of tiles with %d tiles, %d screens, %d sets of 128 colours, %d tables with %d bytes, %d numbers of the code" % (
                len(t.sheets), sum(map(len, t.sheets.values())) // 32, len(t.screens), len(t.palettes), len(t.tables), sum(map(len, t.tables.values())), len(cstables.WINS)))
        elif a.command == "wins":
            wins(a, rom)
        else:
            ranges = sorted(T.built(T.from_rom(rom))[1])
            with open(os.path.join(ROOT, "db", "assets", "casino.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/casino.txt -- the tables and colours of the casino, rebuilt by tools/formats/casino/cli.py from assets/casino/ (docs/formats/casino.md).\n"
                        "# Written by `python tools/formats/casino/cli.py manifest`. The packed blocks go through the hook packed_blocks.\n"
                        "!build {python} tools/formats/casino/cli.py build --build-dir {build}\n\n"
                        + "".join("%02X:%04X  +$%X  {build}/assets/casino/%s.bin%s\n" % (at >> 16, at & 0xFFFF, n, name, "  label=" + label if at >> 16 != 0x84 else "") for at, n, name, label, _b in ranges))
    except (T.MapError, FileNotFoundError) as e:
        raise SystemExit("error: casino: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
