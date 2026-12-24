"""The letters and the tiles of the windows as pictures (docs/formats/text.md, "Letters as pictures").

    python tools/formats/font/cli.py extract  [--assets assets/font]
    python tools/formats/font/cli.py build    [--assets assets/font] [--build-dir build/font]
    python tools/formats/font/cli.py verify   [--build-dir build/font]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/font/cli.py errors   [--build-dir build/font]     wrong files must give their messages
    python tools/formats/font/cli.py manifest                              writes db/assets/font.txt

font.png     the letters of the dialogues: 96 of 8 x 16 dots, codes $20 to $7F (the first is the blank). One bit a dot; the colours come from
             the colour of the text.
small.png    the letters of menus and fights: 256 tiles of four colours
tall.png     letters of two heights for the maps: 256 tiles of four colours
window.png   the frame of the text window on a map: 48 tiles of four colours
bars.png     tiles of the frames and the bars in fights: 11 of four colours

16 letters or tiles stand in a row.
"""
import argparse
import os
import shutil
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(os.path.dirname(HERE)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(HERE)))

from snesdis import profile                             # noqa: E402
from snesdis.c816 import to_off                         # noqa: E402
from snesdis.codec import png, tiles                    # noqa: E402

ROOT = profile.current().root
COLUMNS = 16
GREYS = [(24, 32, 56), (96, 104, 128), (168, 176, 192), (255, 255, 255)]
# name, address, bits a dot, height, number, label
SHEETS = (("font", 0x9AF970, 1, 16, 96, "Text_Font"), ("small", 0x9F8500, 2, 8, 256, "Font_Small"), ("tall", 0x9FBA80, 2, 8, 256, "Font_Tall"),
          ("window", 0xA5E2FC, 2, 8, 48, "TextWindow_Tiles"), ("bars", 0x96FF3C, 2, 8, 11, "BattleWindow_Tiles"))


class FontError(Exception):
    pass


def size(sheet):
    _name, _at, bits, high, count, _label = sheet
    return bits * high * count


def original(rom, sheet):
    return rom[to_off(sheet[1]):to_off(sheet[1]) + size(sheet)]


def shape(sheet):
    _name, _at, _bits, high, count, _label = sheet
    return 8 * COLUMNS, high * ((count + COLUMNS - 1) // COLUMNS)


def places(sheet):
    """Offset in the picture of the first dot of each row of eight, letter by letter."""
    _name, _at, _bits, high, count, _label = sheet
    return [(n // COLUMNS * high + row) * 8 * COLUMNS + n % COLUMNS * 8 for n in range(count) for row in range(high)]


def extract(top, rom):
    os.makedirs(top, exist_ok=True)
    for sheet in SHEETS:
        name, _at, bits, _high, count, _label = sheet
        data = original(rom, sheet)
        wide, tall = shape(sheet)
        if bits == 1:
            flat = bytes(byte >> 7 - x & 1 for byte in data for x in range(8))
        else:
            flat = b"".join(bytes(tiles.decode_tile("2", data, 16 * n)) for n in range(count))
        dots = bytearray(wide * tall)
        for i, at in enumerate(places(sheet)):
            dots[at:at + 8] = flat[8 * i:8 * i + 8]
        png.write(os.path.join(top, name + ".png"), wide, tall, bytes(dots), GREYS if bits == 2 else [GREYS[0], GREYS[3]])


def read(top, sheet):
    name, _at, bits, _high, count, _label = sheet
    path = os.path.join(top, name + ".png")
    try:
        wide, tall, dots = png.read(path)[:3]
    except zlib.error:
        raise FontError("%s.png is cut off or damaged" % name) from None
    except (OSError, ValueError, IndexError, TypeError) as e:
        raise FontError("%s.png: %s" % (name, str(e).replace(path, "").lstrip(": ") or "not a PNG file")) from None
    if (wide, tall) != shape(sheet):
        raise FontError("%s.png is %d x %d, not %d x %d" % ((name, wide, tall) + shape(sheet)))
    if max(dots) >= 1 << bits:
        raise FontError("%s.png has more than %d colours" % (name, 1 << bits))
    flat = b"".join(bytes(dots[at:at + 8]) for at in places(sheet))
    if sum(flat) != sum(dots):
        raise FontError("%s.png: there are dots behind the last of the %d tiles" % (name, count))
    if bits == 1:
        return bytes(sum(bit << 7 - x for x, bit in enumerate(flat[i:i + 8])) for i in range(0, len(flat), 8))
    return b"".join(bytes(tiles.encode_tile("2", flat[i:i + 64])) for i in range(0, len(flat), 64))


def build(top):
    return {sheet[0]: read(top, sheet) for sheet in SHEETS}


def verify(rom, build_dir):
    top = os.path.join(build_dir, "verify-font")
    shutil.rmtree(top, ignore_errors=True)
    extract(top, rom)
    out = build(top)
    bad = [s[0] for s in SHEETS if out[s[0]] != original(rom, s)]
    print("font: %d pictures, %d bytes: %s" % (len(SHEETS), sum(map(size, SHEETS)), "all as in the ROM" if not bad else "DIFFERENT: " + " ".join(bad)))
    return int(bool(bad))


def errors(rom, build_dir):
    top, bad = os.path.join(build_dir, "errors-font"), 0
    shutil.rmtree(top, ignore_errors=True)
    extract(top, rom)

    def cut(path):
        wide, tall, dots, colours, _text = png.read(path)
        png.write(path, wide, tall - 8, dots[:wide * (tall - 8)], colours)

    def colour(path):
        wide, tall, dots, _colours, _text = png.read(path)
        png.write(path, wide, tall, b"\4" + bytes(dots[1:]), GREYS + [(255, 0, 0)])

    def behind(path):
        wide, tall, dots, colours, _text = png.read(path)
        png.write(path, wide, tall, bytes(dots[:-1]) + b"\1", colours)

    def spoil(path):
        with open(path, "wb") as f:
            f.write(b"no picture")

    def half(path):
        with open(path, "rb") as f:
            data = f.read()
        with open(path, "wb") as f:
            f.write(data[:len(data) // 2])

    cases = (("font", half, "cut off"), ("font", cut, "not 128 x 96"), ("small", colour, "more than 4 colours"), ("font", colour, "more than 2 colours"), ("bars", behind, "behind the last"),
             ("window", os.remove, "window.png"), ("tall", spoil, "tall.png"))
    for name, how, want in cases:
        path = os.path.join(top, name + ".png")
        with open(path, "rb") as f:
            before = f.read()
        how(path)
        try:
            build(top)
            said = "nothing"
        except FontError as e:
            said = str(e)
        if want not in said:
            print("font: %s of %s: want %r, got: %s" % (how.__name__, name, want, said))
            bad += 1
        with open(path, "wb") as f:
            f.write(before)
    print("font: %d wrong files, %d without the right message" % (len(cases), bad))
    return int(bool(bad))


def manifest():
    rows = ["%02X:%04X  +$%X  {build}/assets/font/%s.bin  label=%s\n" % (s[1] >> 16, s[1] & 0xFFFF, size(s), s[0], s[5]) for s in sorted(SHEETS, key=lambda s: s[1])]
    with open(os.path.join(ROOT, "db", "assets", "font.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# db/assets/font.txt -- letters and tiles of the windows, rebuilt by tools/formats/font/cli.py from assets/font/ (docs/formats/text.md).\n"
                "# Written by `cli.py manifest`.\n!build {python} tools/formats/font/cli.py build --build-dir {build}\n\n" + "".join(rows))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "errors", "manifest"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get(profile.current().var("ASSETS")) or os.path.join(ROOT, "assets"), "font"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "font"))
    a = ap.parse_args()
    rom = profile.current().read_rom()
    if a.command in ("verify", "errors"):
        return {"verify": verify, "errors": errors}[a.command](rom, a.build_dir)
    if a.command == "manifest":
        manifest()
        return 0
    if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
        extract(a.assets, rom)
    if a.command == "build":
        folder = os.path.join(a.build_dir, "assets", "font")
        os.makedirs(folder, exist_ok=True)
        try:
            out = build(a.assets)
        except FontError as e:
            raise SystemExit("error: font: %s" % e) from None
        for name, data in out.items():
            with open(os.path.join(folder, name + ".bin"), "wb") as f:
                f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
