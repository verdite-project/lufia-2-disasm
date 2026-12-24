"""The packed blocks as files (docs/formats/packing.md).

    python tools/formats/packed/cli.py extract  [--assets assets/packed]
    python tools/formats/packed/cli.py build    [--assets assets/packed] [--build-dir build/packed]
    python tools/formats/packed/cli.py verify   [--build-dir build/packed]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/packed/cli.py manifest                                write db/assets/packed.txt
    python tools/formats/packed/cli.py units                                   print the `unit` lines of db/modules/packing/trace.txt
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packedtree as T          # noqa: E402
import packing as P             # noqa: E402
from snesdis import profile     # noqa: E402


def verify(build_dir):
    top, out = os.path.join(build_dir, "verify"), os.path.join(build_dir, "verify-bin")
    for d in (top, out):
        shutil.rmtree(d, ignore_errors=True)
    T.extract(top)
    notes = T.build(top, out)
    a = P.Archive(profile.current().read_rom())
    bad = [n for n, s, e in T.windows(a) if open(os.path.join(out, n + ".bin"), "rb").read() != a.rom[s:e]]
    print("packed: %d ranges, %d bytes: %s" % (len(T.windows(a)), a.starts[-1] - a.base,
                                               "all as in the ROM" if not bad and not notes else "DIFFERENT: " + ", ".join(bad + notes)))
    return int(bool(bad or notes))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest", "units"))
    ap.add_argument("--assets", default=T.assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "packed"))
    a = ap.parse_args()
    try:
        if a.command == "extract":
            T.extract(a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                T.extract(a.assets)
            for note in T.build(a.assets, os.path.join(a.build_dir, "assets", "packed")):
                print("packed: " + note)
        elif a.command == "verify":
            return verify(a.build_dir)
        elif a.command == "manifest":
            os.makedirs(os.path.dirname(T.MANIFEST), exist_ok=True)
            with open(T.MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                f.write(T.manifest(P.Archive(profile.current().read_rom())))
        else:
            print("\n".join(T.units(P.Archive(profile.current().read_rom()))))
    except (T.TreeError, T.pictures.PictureError, P.PackError) as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
