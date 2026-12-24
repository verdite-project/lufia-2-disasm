"""The event scripts and their texts as files (docs/script.md, docs/script-commands.md, docs/formats/text.md).

    python tools/formats/script/cli.py extract  [--assets assets/script]
    python tools/formats/script/cli.py build    [--assets assets/script] [--build-dir build/script]
    python tools/formats/script/cli.py verify   [--build-dir build/script]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/script/cli.py docs     [--check]                      docs/script-commands.md from commands.txt; --check: compare only
    python tools/formats/script/cli.py handlers                                compare commands.txt with the code of the handlers
    python tools/formats/script/cli.py stats                                   counts
    python tools/formats/script/cli.py uses NAME ...                           where commands stand
    python tools/formats/script/cli.py manifest                                write db/assets/script.txt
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

import evfiles as F             # noqa: E402
import evlang as L              # noqa: E402
import evrom as R               # noqa: E402
import evtext as X              # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import canon, fa      # noqa: E402

ROOT = profile.current().root
MANIFEST = os.path.join(ROOT, "db", "assets", "script.txt")


def save(out, folder):
    os.makedirs(folder, exist_ok=True)
    for name, data in out.items():
        with open(os.path.join(folder, name + ".bin"), "wb") as f:
            f.write(data)


def verify(build_dir):
    rom = profile.current().read_rom()
    top = os.path.join(build_dir, "verify-script")
    shutil.rmtree(top, ignore_errors=True)
    F.extract(top, rom)
    out, notes = F.build(top)
    bad = [n for n, a, b, _l in R.windows() if out[n] != rom[a:b]]
    print("script: %d ranges, %d bytes: %s" % (len(out), sum(map(len, out.values())), "all as in the ROM" if not bad and not notes else "DIFFERENT: " + ", ".join(bad + notes)))
    return int(bool(bad or notes))


def manifest():
    rows = ["# db/assets/script.txt -- event scripts, names of the maps and the dictionary of the texts, rebuilt by tools/formats/script/cli.py from assets/script/.",
            "# Written by `python tools/formats/script/cli.py manifest`. What they are: docs/script.md, docs/formats/text.md.",
            "!build {python} tools/formats/script/cli.py build --build-dir {build}", ""]
    rows += ["%s  +$%X  {build}/assets/script/%s.bin  label=%s" % (fa(canon(a)), b - a, n, l) for n, a, b, l in R.windows()]
    return "\n".join(rows) + "\n"


def everything(rom):
    image = R.Image(rom)
    for m in range(R.MAPS):
        mp = image.map(m)
        yield m, mp


def stats(rom):
    count, texts, letters, scripts, maps = collections.Counter(), 0, 0, 0, 0
    for _m, mp in everything(rom):
        maps += 1
        scripts += sum(len(v) for v in mp.tables.values())
        for line in mp.lines + mp.enter:
            if line.kind == "command":
                count[line.number] += 1
            elif line.kind == "text":
                texts += 1
                letters += len(line.args[0])
    print("%d maps, %d entries of tables, %d enter scripts, %d commands of %d kinds, %d texts with %d letters" % (maps, scripts, maps, sum(count.values()), len(count), texts, letters))
    print("never used: " + " ".join("%02X" % c.number for c in L.COMMANDS if c.number not in count and not 2 <= c.number <= 0x0F))


def uses(rom, names):
    want = {L.BY_NAME[n].number for n in names}
    for m, mp in everything(rom):
        for part, lines, labels in (("", mp.lines, mp.names), ("enter ", mp.enter, mp.enter_names)):
            label, short = "", {at: n[0] for at, n in labels.items()}
            for line in lines:
                label = short.get(line.at, label)
                if line.kind == "command" and line.number in want:
                    print("map $%02X  %s  %s%-12s %s" % (m, fa(canon(R.START + line.at)), part, label, L.show_line(line, short)[0]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "docs", "handlers", "stats", "uses", "manifest"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--assets", default=F.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "script"))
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
            save(out, os.path.join(a.build_dir, "assets", "script"))
            for n in notes:
                print("script: " + n)
        elif a.command == "verify":
            return verify(a.build_dir)
        elif a.command == "docs":
            import evdocs
            return evdocs.main(a.check)
        elif a.command == "handlers":
            import evhandlers
            return evhandlers.main(rom)
        elif a.command == "stats":
            stats(rom)
        elif a.command == "uses":
            uses(rom, a.names)
        else:
            with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                f.write(manifest())
    except (L.ScriptError, X.TextError) as e:
        raise SystemExit("error: script: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
