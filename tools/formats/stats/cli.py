"""The numbers of the fights as files (docs/formats/stats.md).

    python tools/formats/stats/cli.py extract  [--assets assets/stats]
    python tools/formats/stats/cli.py build    [--assets assets/stats] [--build-dir build/stats]
    python tools/formats/stats/cli.py verify   [--build-dir build/stats]     both, in a fresh directory, and the comparison with the ROM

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

import statstree as D                   # noqa: E402
from snesdis import profile             # noqa: E402
from statscript import StatError        # noqa: E402


def verify(rom, build_dir):
    folder = os.path.join(build_dir, "verify", "stats")
    shutil.rmtree(folder, ignore_errors=True)
    D.extract(rom, folder)
    out = D.build(folder)
    bad = [t.file for t in D.RANGES if out[t.file] != t.data(rom)]
    print("stats: %d ranges, %d bytes: %s" % (len(D.RANGES), sum(t.end - t.at for t in D.RANGES), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify"))
    ap.add_argument("--assets", default=D.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "stats"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "verify":
            return verify(rom, a.build_dir)
        if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
            D.extract(rom, a.assets)
        if a.command == "build":
            out = os.path.join(a.build_dir, "assets", "stats")
            os.makedirs(out, exist_ok=True)
            for name, data in D.build(a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
    except StatError as e:
        raise SystemExit("error: %s" % e) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
