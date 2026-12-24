"""The font of the dialogue as a picture (docs/formats/text.md).

    python tools/formats/font/cli.py extract  [--assets assets/font]
    python tools/formats/font/cli.py build    [--assets assets/font] [--build-dir build/font]
    python tools/formats/font/cli.py verify   [--build-dir build/font]     both, in a fresh directory, and the comparison with the ROM

font.png: 105 letters of 8 x 16 dots, 16 in a row, from code $20 on (the first is the blank). One bit a dot; the colours in the game come from
the colour of the text. The seven places behind the last letter stay empty.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(os.path.dirname(HERE)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.dirname(HERE)))

from snesdis import profile                             # noqa: E402
from snesdis.codec import png                           # noqa: E402

ROOT = profile.current().root
START, LETTERS, COLUMNS = 0x1A * 0x8000 + 0x7970, 105, 16           # 9A:F970, up to the end of the bank
WIDE, HIGH = 8 * COLUMNS, 16 * ((LETTERS + COLUMNS - 1) // COLUMNS)


def place(i):
    """Offset in the picture of the first dot of row i of the font."""
    letter, row = divmod(i, 16)
    return (letter // COLUMNS * 16 + row) * WIDE + letter % COLUMNS * 8


def extract(top, data):
    dots = bytearray(WIDE * HIGH)
    for i, byte in enumerate(data):
        dots[place(i):place(i) + 8] = [byte >> 7 - x & 1 for x in range(8)]
    os.makedirs(top, exist_ok=True)
    png.write(os.path.join(top, "font.png"), WIDE, HIGH, bytes(dots), [(24, 32, 56), (255, 255, 255)])


def build(top):
    path = os.path.join(top, "font.png")
    try:
        wide, high, dots = png.read(path)[:3]
    except (OSError, ValueError) as e:
        raise SystemExit("error: font: %s" % e)
    if (wide, high) != (WIDE, HIGH):
        raise SystemExit("error: font: font.png is %d x %d, not %d x %d" % (wide, high, WIDE, HIGH))
    if max(dots) > 1:
        raise SystemExit("error: font: font.png has more than two colours")
    rows = [dots[place(i):place(i) + 8] for i in range(16 * LETTERS)]
    if sum(map(sum, rows)) != sum(dots):
        raise SystemExit("error: font: there are dots behind letter $%02X, the last one" % (0x1F + LETTERS))
    return bytes(sum(bit << 7 - x for x, bit in enumerate(r)) for r in rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get(profile.current().var("ASSETS")) or os.path.join(ROOT, "assets"), "font"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "font"))
    a = ap.parse_args()
    data = profile.current().read_rom()[START:START + 16 * LETTERS]
    if a.command == "extract":
        extract(a.assets, data)
    elif a.command == "build":
        if not os.path.isfile(os.path.join(a.assets, "font.png")):
            extract(a.assets, data)
        folder = os.path.join(a.build_dir, "assets", "font")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "font.bin"), "wb") as f:
            f.write(build(a.assets))
    else:
        top = os.path.join(a.build_dir, "verify-font")
        shutil.rmtree(top, ignore_errors=True)
        extract(top, data)
        same = build(top) == data
        print("font: %d letters, %d bytes: %s" % (LETTERS, len(data), "all as in the ROM" if same else "DIFFERENT"))
        return int(not same)
    return 0


if __name__ == "__main__":
    sys.exit(main())
