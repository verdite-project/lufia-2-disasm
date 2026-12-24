"""The pictures of persons and effects on a map as PNG, and the tables that name them (docs/formats/sprites.md).

    python tools/formats/sprites/cli.py extract  [--assets assets/sprites]
    python tools/formats/sprites/cli.py build    [--assets assets/sprites] [--build-dir build/sprites]
    python tools/formats/sprites/cli.py verify   [--build-dir build/sprites]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/sprites/cli.py errors   [--build-dir build/sprites]     wrong files must give their messages
    python tools/formats/sprites/cli.py manifest                                 writes db/assets/sprites.txt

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

import spsheets as S                    # noqa: E402
from actortext import TextError         # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.codec import png           # noqa: E402

ROOT = profile.current().root


def assets_dir():
    return os.path.join(os.environ.get("LUFIA2_ASSETS") or os.path.join(ROOT, "assets"), "sprites")


def verify(rom, build_dir):
    folder = os.path.join(build_dir, "verify", "sprites")
    shutil.rmtree(folder, ignore_errors=True)
    S.extract(rom, folder)
    out, _refs = S.build(rom, folder)
    ranges = S.ranges(rom)
    bad = [n for n, a, z, _l in ranges if out[n] != S.take(rom, a, z - a)]
    print("sprites: %d pictures with %d frames, %d looks, %d bytes: %s" % (len(ranges) - 4, sum(s.frames for s in S.own(S.sheets(rom))), S.COUNT, sum(z - a for _n, a, z, _l in ranges),
                                                                         "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def manifest(rom):
    rows = ["# db/assets/sprites.txt -- the pictures of persons and effects, rebuilt by tools/formats/sprites/cli.py from assets/sprites/ (docs/formats/sprites.md).",
            "# Written by `cli.py manifest`.", "!build {python} tools/formats/sprites/cli.py build --build-dir {build}", ""]
    rows += ["%02X:%04X  +$%X  {build}/assets/sprites/%s.bin  label=%s" % (a >> 16, a & 0xFFFF, z - a, n, label) for n, a, z, label in S.ranges(rom)]
    with open(os.path.join(ROOT, "db", "assets", "sprites.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows) + "\n")


# file, what is replaced, by what, a part of the message
FAULTS = (
    ("looks", "look $01 ", "look $02 ", "is there twice"),
    ("looks", "look $01 ", "look $01 $FF ", "is not between"),
    ("looks", "shape 16x32", "shape 16x48", "shape is one of"),
    ("looks", "sheet look_00", "sheet look_99x", "there is no picture"),
    ("looks", "voice 0 ", "", "voice is missing"),
    ("looks", "palette 0", "palette 8", "is not between 0 and 7"),
    ("effects", "picture 3 ", "picture 4 ", "picture 3 comes next"),
    ("monsters", " behaviour 4", " behaviour 64", "is not between 0 and 63"),
    ("palettes", "palette 3\n", "palette 4\n", "`palette N` stands"),
    ("palettes", "\n   0  0  0\n", "\n  32  0  0\n", "is not between 0 and 31"),
)


def spoil(path, how):
    width, height, pixels, colours, _text = png.read(path)
    if how == "size":
        png.write(path, width - 8, height, bytes(v for i, v in enumerate(pixels) if i % width < width - 8), colours)
    elif how == "colour":
        png.write(path, width, height, bytes(pixels[:-1]) + b"\x10", colours + [(9, 9, 9)] * 16)
    elif how == "cut":
        with open(path, "wb") as f:
            f.write(b"no picture")
    else:
        os.remove(path)


PICTURES = (("size", "side by side are wanted"), ("colour", "a picture has the 16 colours"), ("cut", "not a PNG file"), ("gone", "the file is missing"))


def errors(rom, build_dir):
    folder, bad = os.path.join(build_dir, "errors", "sprites"), 0
    shutil.rmtree(folder, ignore_errors=True)
    S.extract(rom, folder)
    first = os.path.join(folder, "sheets", S.sheets(rom)[0].name + ".png")
    for name, old, new, want in [(n, o, w, m) for n, o, w, m in FAULTS] + [(None, how, None, want) for how, want in PICTURES]:
        path = os.path.join(folder, name + ".txt") if name else first
        with open(path, "rb") as f:
            before = f.read()
        if name:
            text = before.decode("utf-8")
            if old not in text:
                print("sprites: %s has no %r to spoil" % (name, old))
                bad += 1
                continue
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text.replace(old, new, 1))
        else:
            spoil(path, old)
        try:
            S.build(rom, folder)
            said = "nothing"
        except TextError as e:
            said = str(e)
        if want not in said:
            print("sprites: %r in %s: want %r, got: %s" % (new or old, os.path.basename(path), want, said))
            bad += 1
        with open(path, "wb") as f:
            f.write(before)
    print("sprites: %d wrong files, %d without the right message" % (len(FAULTS) + len(PICTURES), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "manifest"))
    ap.add_argument("--assets", default=assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "sprites"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command in ("verify", "errors"):
            return {"verify": verify, "errors": errors}[a.command](rom, a.build_dir)
        if a.command == "manifest":
            return manifest(rom)
        if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
            S.extract(rom, a.assets)
        if a.command == "build":
            out = os.path.join(a.build_dir, "assets", "sprites")
            os.makedirs(out, exist_ok=True)
            for name, data in S.build(rom, a.assets)[0].items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
    except TextError as e:
        raise SystemExit("error: %s" % e) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
