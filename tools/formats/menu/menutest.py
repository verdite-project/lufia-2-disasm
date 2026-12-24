"""Changed menus (docs/formats/menu.md).

    python tools/formats/menu/menutest.py errors [--build-dir build/menu-errors]     bad input gives a message, good input the bytes it should
"""
import argparse
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import menutree as D                                    # noqa: E402
import packing                                          # noqa: E402
from menutables import StatError                        # noqa: E402
from snesdis import profile                             # noqa: E402

# file, what is replaced (the first place), by what, a part of the message
BAD = [
    ("cursors", r"left = \d+", "left = 256", "256"),
    ("cursors", r"left = \d+", "lift = 1", "left"),
    ("cursors", r"cursor 34", "cursor 35", "missing"),
    ("cursors", r"(cursor 34[\s\S]*)", r"\1\ncursor 35\n  left = 1\n  top = 1\n  columns = 1\n  rows = 1\n  columnWidth = 1\n  rowHeight = 1\n  glides = 0\n", "the code reads 35"),
    ("cursors", r"cursor 1 .*", "cursor 0", "of its own"),
    ("lists", r"list 1", "liste 1", "'list'"),
    ("text_rows", r"bands = \d+:", "bands = 129:", "not between 1 and 128"),
    ("text_rows", r"bands = \d+:", "bands = 12 ", "no band"),
    ("text_rows", r"table = 0", "table = 99", "not between"),
    ("text_rows", r"layout 16", "layout 17", "no layout 16"),
    ("sprites", r"pictures = \d+", "pictures = 999", "no picture '999'"),
    ("sprites", r"(animation 0\n  pictures = \d+).*", r"\1", "`restart` or `stay`"),
    ("sprites", r"pieces = [-\d]+:", "pieces = 200:", "200"),
    ("sprites", r"pieces = ([-\d]+):[-\d]+:", r"pieces = \1:1:", "y = 1"),
    ("sprites", r"pieces = .*", "pieces = 8:8", "no piece"),
    ("sprites", r"animations = 0 ", "animations = ", "no set has animation 0"),
    ("frame", r"top = \S+", "top =", "2 numbers"),
    ("hero_places", r"main = \d+", "main = 24 24", "8 numbers"),
    ("capsule_rules", r"fruits", "fruit", "fruits"),
    ("wishes", r"level 3", "level 33", "no level 3"),
    ("wishes", r"items = \d+", "items = 467", "467"),
    ("key_items", r"items = (\d+)", r"items = \1 \1", "twice"),
    ("key_items", r"items = .*", "items = " + " ".join(str(i) for i in range(1, 66)), "64 bits"),
    ("letters", r'row0 = "..', 'row0 = "', "five letters"),
    ("letters", r'row0 = "[^"]*"', "row0 = ABCDE", "between quotes"),
    ("glow", r"\n[0-9A-F]{4} ", "\n", "8 words, not 7"),
    ("title_map1", r"\n\n[^\n]*\n", "\n", "29 rows, not 30"),
    ("title_map3", r"\n\n[0-9A-F]{4}", "\n\nXYZW", "no number"),
    ("title_bands", r"lines = \d+", "lines = 0", "not between 1 and 127"),
    ("title_sizes", r"(size 1\n  distance = )\d+", r"\g<1>9999", "must rise"),
    ("title_lights", r"light 7", "light 8", "missing"),
    ("title_pictures", r"trail 10", "trail 11", "no trail 10"),
    ("title_pictures", r"tile = \$3820", "tile = $3821", "share their bytes"),
    ("windows", r"window MainPage_Draw\n", "window MainPage_Drow\n", "there is no"),
    ("windows", r"place = \d+", "place = 32", "not between 0 and 31"),
    ("windows", r"(window MainPage_Draw\n  place = )\d+", r"\g<1>20", "right edge"),
    ("windows", r"(window MainPage_Draw\n  place = \d+ )\d+", r"\g<1>30", "lower edge"),
    ("windows", r"(window MainPage_Draw\n  place = [^\n]*\n)[^\n]*", r"\1", "needs its size"),
    ("windows", r"(window MainPage_Draw\n  place = [^\n]*\n)", r"\1  height = 3\n", "no line"),
    ("windows", r"(text Menu_DrawPlayTime\n)", r"\1  size = 3 3\n", "has no size"),
]
# file, what is replaced, by what, {ROM address or number of a packed block: (offset, new bytes)}
GOOD = [
    ("cursors", r"left = 80", "left = 60", {0xA6F518: (0, "3C")}),
    ("text_rows", r"windowScroll = -2", "windowScroll = 6", {0x8EE57E: (0, "0600")}),
    ("letters", r'row0 = ".', 'row0 = "*', {0x8ECB9F: (0, "2A")}),
    ("title_pictures", r"tile = \$3840((?:\n.*)+?tile = )\$3840", r"tile = $3841\1$3841", {0x868A87: (30, "41")}),
    ("title_map2", r"\n\n[0-9A-F]{4} ", "\n\n1234 ", {646: (4, "3412")}),
    ("windows", r"(window MainPage_Draw\n  place = )8 13", r"\g<1>7 12", {0x829B1E: (1, "0E03")}),
]


def errors(build_dir):
    rom = profile.current().read_rom()
    archive = packing.Archive(rom)
    clean, folder = os.path.join(build_dir, "clean"), os.path.join(build_dir, "changed")
    for d in (clean, folder):
        shutil.rmtree(d, ignore_errors=True)
    D.extract(rom, archive, clean)
    shutil.copytree(clean, folder)

    def use(file, pattern, new):
        text = open(os.path.join(clean, file + ".txt"), encoding="ascii").read()
        changed, n = re.subn(pattern, new, text, count=1)
        if not n or changed == text:
            raise SystemExit("the example '%s' changes nothing in %s.txt" % (pattern, file))
        with open(os.path.join(folder, file + ".txt"), "w", encoding="ascii", newline="\n") as f:
            f.write(changed)

    def restore(file):
        shutil.copyfile(os.path.join(clean, file + ".txt"), os.path.join(folder, file + ".txt"))

    def all_of():
        """{address or block: bytes}, and the ROM with the windows"""
        out = {r.at: D.build(folder)[n] for n, r in D.ranges().items()}
        out.update(D.map_blocks(folder, archive))
        image = bytearray(rom)
        D.set_windows(image, D.read(folder, D.WINDOWS), rom)
        return out, image

    old, wrong = all_of()[0], []
    for file, pattern, new, message in BAD:
        use(file, pattern, new)
        try:
            all_of()
            wrong.append("%s, %s: no error" % (file, new.strip()[:40]))
        except StatError as e:
            if message not in str(e) or file not in str(e):
                wrong.append("%s, %s: the message is: %s" % (file, new.strip()[:40], e))
        restore(file)
    for file, pattern, new, want in GOOD:
        use(file, pattern, new)
        out, image = all_of()
        (key, (at, data)), = want.items()
        data = bytes.fromhex(data)
        if key in out:
            expected = {k: (v if k != key else v[:at] + data + v[at + len(data):]) for k, v in old.items()}
            ok = out == expected
        else:
            a = D.to_off(key) + at
            ok = out == old and image[a:a + len(data)] == data and [i for i in range(len(rom)) if image[i] != rom[i] and not a <= i < a + len(data) and not 0x7FDC <= i < 0x7FE0] == []
        if not ok:
            wrong.append("%s, %s: other bytes than it should give" % (file, new))
        restore(file)
    print("\n".join(wrong + ["menu: %d bad and %d good changes: %s" % (len(BAD), len(GOOD), "%d WRONG" % len(wrong) if wrong else "each as it should be")]))
    return int(bool(wrong))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("errors",))
    ap.add_argument("--build-dir", default=os.path.join(profile.current().root, "build", "menu-errors"))
    return errors(ap.parse_args().build_dir)


if __name__ == "__main__":
    sys.exit(main())
