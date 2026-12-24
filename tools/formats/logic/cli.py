"""The map logic as files (docs/map-logic.md, docs/logic-commands.md).

    python tools/formats/logic/cli.py extract  [--assets assets/logic]
    python tools/formats/logic/cli.py build    [--assets assets/logic] [--build-dir build/logic]
    python tools/formats/logic/cli.py verify   [--build-dir build/logic]      both, in a fresh directory, and the comparison with the ROM
    python tools/formats/logic/cli.py errors                                  edits that must be refused, and some that must build
    python tools/formats/logic/cli.py docs     [--check]                      docs/logic-commands.md from commands.txt; --check: compare only
    python tools/formats/logic/cli.py handlers                                compare commands.txt with the code of the handlers
    python tools/formats/logic/cli.py stats                                   counts
    python tools/formats/logic/cli.py uses NAME ...                           where commands stand
    python tools/formats/logic/cli.py manifest                                write db/assets/logic.txt
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import lgcode as L              # noqa: E402
import lgfiles as F             # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = profile.current().root
WINDOWS = (("logic_8f", 0, 0x8000, "8F:8000", "LogicMaps"), ("logic_90", 0x8000, 0xC000, "90:8000", "LogicMaps90"))


def verify(build_dir):
    rom = profile.current().read_rom()
    top = os.path.join(build_dir, "verify-logic")
    shutil.rmtree(top, ignore_errors=True)
    blocks = F.extract(top, rom)
    out, notes = F.build(top)
    same = out == rom[F.START:F.END] and not notes
    print("logic: %d maps, %d bytes: %s" % (len(blocks), len(out), "all as in the ROM" if same else "DIFFERENT " + ", ".join(notes)))
    return int(not same)


def programs(rom):
    for m, b in F.split(rom[F.START:F.END])[0].items():
        yield m, F.read_block(b)


def stats(rom):
    count, maps, entries, odd = collections.Counter(), 0, 0, 0
    for _m, prog in programs(rom):
        maps += 1
        entries += sum(map(len, prog.tables.values()))
        for line in prog.lines:
            if line.number is None:
                odd += 1
            elif line.number != L.AREAS:
                count[line.number] += 1
    print("%d maps with programs, %d entries of tables, %d commands of %d kinds, %d bytes that are none" % (maps, entries, sum(count.values()), len(count), odd))
    print("never used: " + " ".join(L.COMMANDS[n].name for n in sorted(L.COMMANDS) if n not in count))


def uses(rom, names):
    want = {L.BY_NAME[n].number for n in names}
    for m, prog in programs(rom):
        label, places = "", F.names_of(prog)
        for line in prog.lines:
            label = places.get(line.at, label)
            if line.number in want:
                print("map $%02X  %-14s %s" % (m, label, L.show_line(line, places)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "docs", "handlers", "stats", "uses", "manifest"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--assets", default=F.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "logic"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "extract":
            F.extract(a.assets, rom)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                F.extract(a.assets, rom)
            out, notes = F.build(a.assets)
            folder = os.path.join(a.build_dir, "assets", "logic")
            os.makedirs(folder, exist_ok=True)
            for name, start, end, _at, _label in WINDOWS:
                with open(os.path.join(folder, name + ".bin"), "wb") as f:
                    f.write(out[start:end])
            for n in notes:
                print("logic: " + n)
        elif a.command == "verify":
            return verify(a.build_dir)
        elif a.command == "errors":
            import lgtest
            return lgtest.errors(rom)
        elif a.command == "docs":
            import lgdocs
            return lgdocs.main(a.check)
        elif a.command == "handlers":
            import lghandlers
            return lghandlers.main(rom)
        elif a.command == "stats":
            stats(rom)
        elif a.command == "uses":
            uses(rom, a.names)
        else:
            with open(os.path.join(ROOT, "db", "assets", "logic.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("# db/assets/logic.txt -- the programs of the map logic, rebuilt by tools/formats/logic/cli.py from assets/logic/ (docs/map-logic.md).\n"
                        "# Written by `python tools/formats/logic/cli.py manifest`.\n!build {python} tools/formats/logic/cli.py build --build-dir {build}\n\n"
                        + "".join("%s  +$%X  {build}/assets/logic/%s.bin  label=%s\n" % (at, end - start, name, label) for name, start, end, at, label in WINDOWS))
    except (L.LogicError, FileNotFoundError) as e:
        raise SystemExit("error: logic: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
