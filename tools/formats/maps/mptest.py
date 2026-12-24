"""Edits of the files of the maps that must be refused with a message, and some that must build."""
import os
import re
import shutil
import tempfile

import mpblocks as B
import mptree as T
from snesdis.codec import png


def change(name, pattern, new, count=1):
    def edit(top):
        path = os.path.join(top, name)
        with open(path, encoding="utf-8") as f:
            text, n = re.subn(pattern, new, f.read(), count=count, flags=re.M)
        if not n:
            raise SystemExit("the test does not find %s in %s" % (pattern, name))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return edit


def more(name, text):
    return change(name, r"\Z", text)


def pixels(name, edit):
    def run(top):
        path = os.path.join(top, name)
        w, h, p, colours, _ = png.read(path)
        w, h, p = edit(w, h, bytearray(p))
        png.write(path, w, h, bytes(p), colours)
    return run


def wider(top):
    """Map $04 gets a column at the right."""
    path = os.path.join(top, "map", "04.tmx")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    w = int(re.search(r'width="(\d+)"', text)[1])
    text = re.sub(r'width="%d" height' % w, 'width="%d" height' % (w + 1), text)
    text = re.sub(r"(?s)(<data[^>]*>\n)(.*?)(\n</data>)", lambda m: m[1] + ",\n".join(r.rstrip(",") + ",0" for r in m[2].split("\n")) + m[3], text)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def put(at, v):
    def edit(w, h, p):
        p[at] = v
        return w, h, p
    return edit


MAP, SET, REC = "map/04.tmx", "metatiles/04.txt", "records/05.txt"
CASES = [
    ("a wider map", wider, None),
    ("another metatile", change(MAP, r'(name="main"(?s:.*?)csv">\n)\d+', r"\g<1>5"), None),
    ("a cell for ever empty", change(MAP, r'(name="main"(?s:.*?)csv">\n)\d+,\d+', r"\g<1>5,0"), None),
    ("a metatile more", change("metatiles/01.txt", r"\Z", "0A8: 001:2 002:2h 003:2 004:2v!  $08\n"), None),
    ("a tile more", pixels("tiles/01.png", lambda w, h, p: (w, h + 8, p + bytes([33]) * 64 + bytes([255]) * (w * 8 - 64)) if 255 not in p else (w, h, p.replace(b"\xFF", b"\x21"))), None),
    ("a row in a table", more("records/02.txt", "\ntable sword\n  $00  at=3,4\n"), None),
    ("a chest more", more("chests.txt", "map $03  chest=0 bit=200 item=$001\n"), None),
    ("another map file", change("maps.txt", r"^(map \$05  metatiles=\d+ .*)colours=\d+", r"\1colours=3"), None),
    ("a colour", change("palettes/03.gpl", r"^ *\d+ +\d+ +\d+\t30,", "248   0   0\t30,"), None),
    ("no TMX", change(MAP, r"</map>", ""), "no TMX file"),
    ("a turned tile", change(MAP, r'(name="main"(?s:.*?)csv">\n)\d+', r"\g<1>2147483653"), "layer main, column 0, row 0: 2147483653 is no metatile"),
    ("a missing cell", change(MAP, r'(name="main"(?s:.*?)csv">\n)\d+,', r"\1"), "cells, not"),
    ("another size of a layer", change(MAP, r'(<layer id="1" name="back" width=")\d+', r"\g<1>9"), "layer back is 9 x"),
    ("an unknown layer", change(MAP, r'name="walls" width', 'name="wall" width'), "there is no layer wall;"),
    ("a wall that is none", change(MAP, r'(name="walls" width(?s:.*?)csv">\n)\d+', r"\g<1>7"), "layer walls, column 0, row 0: 7 is not in 1101 to 1103"),
    ("other tileset numbers", change(MAP, r'firstgid="1101"', 'firstgid="1025"'), "tileset walls must begin with 1101"),
    ("not CSV", change(MAP, r'encoding="csv"', 'encoding="base64"'), "stored as CSV"),
    ("a metatile the set has not", change("map/02.tmx", r'(name="main"(?s:.*?)csv">\n)\d+', r"\g<1>900"), "metatile 899 is used; metatiles/01.txt has 168"),
    ("too many cells", change(MAP, r'width="\d+" height="\d+" tilewidth', 'width="200" height="200" tilewidth'), "at most 16384"),
    ("a register missing", change(MAP, r'  <property name="TM".*\n', ""), "property TM of the map"),
    ("a wrong tile", change(SET, r"^003: \S+", "003: 0A4:9"), "line 7: '0A4:9' is no tile"),
    ("metatiles out of order", change(SET, r"^003:", "004:"), "metatile 004 stands where 003 must follow"),
    ("three tiles", change(SET, r"^(003: \S+ +\S+ +)\S+ +", r"\1"), "four tiles"),
    ("a kind too large", change(SET, r"^003: .*", "003: 001:2 001:2 001:2 001:2 $1FF"), "kind: \\$1FF is not in"),
    ("two palettes in a tile", pixels("tiles/01.png", lambda w, h, p: (w, h, put(0, 33)(w, h, put(1, 49)(w, h, p)[2])[2])), "tile 0 .*has colours of 2 palettes|tile 0 .*of [234] palettes"),
    ("a sheet of another width", pixels("tiles/01.png", lambda w, h, p: (w // 2, h * 2, p)), "128 pixels wide"),
    ("a hole in a sheet", pixels("tiles/01.png", lambda w, h, p: (w, h, b"".join(bytes([255]) * 8 + p[y * w + 8:y * w + w] if y < 8 else p[y * w:y * w + w] for y in range(h)))), "tile 0 is empty"),
    ("a picture that is not there", change("tiles/animated.txt", r"^animated_1: 0\*", "animated_1: 9*"), "has no picture 9"),
    ("a palette too short", change("palettes/03.gpl", r"^ *\d+ +\d+ +\d+\t30,.*\n", ""), "must keep its 104 colours, not 103"),
    ("a colour change without frames", change("palettes/changes.txt", r"\*5", "", 1), "number of frames is missing"),
    ("an unknown palette", change("maps.txt", r"^(map \$05 .*palette=)\d+", r"\g<1>88"), "palette: 88 is not in 0 to 87"),
    ("a map missing", change("maps.txt", r"^map \$05 .*\n", ""), "map \\$05 is missing"),
    ("a further layer without tiles", change("maps.txt", r"^(pair 5 .*tiles=)\d", r"\g<1>0"), "needs metatiles and tiles"),
    ("an unknown table", change(REC, r"^table doors", "table door"), "there is no table door;"),
    ("an area backwards", change(REC, r"^(  \$00  area=)\d+", r"\g<1>99"), "goes backwards"),
    ("a field missing", change(REC, r" kind=\S+", ""), "kind= is missing"),
    ("a path without steps", change("records/02.txt", r" steps=.*", ""), "needs steps="),
    ("a record too long", more("records/2C.txt", "\n".join(["\ntable table_18"] + ["  $01  at=1,1"] * 200)), "there is room for 2048"),
    ("a bit twice", more("chests.txt", "map $03  chest=0 bit=0 item=$001\n"), "belongs to the chest"),
    ("a chest twice", more("chests.txt", "map $06  chest=0 bit=201 item=$001\n"), "has chest 0 already"),
    ("a file too many", lambda top: shutil.copy(os.path.join(top, MAP), os.path.join(top, "map", "F2.tmx")), "no map of the game asks for"),
    ("a file missing", lambda top: os.remove(os.path.join(top, "tiles", "05.png")), "05.png is missing"),
]


def files(top):
    """{name: time of the last change} of all files."""
    return {os.path.relpath(os.path.join(d, f), top): os.stat(os.path.join(d, f)).st_mtime_ns for d, _dirs, names in os.walk(top) for f in names}


def run_cases(title, cases, save, read, built):
    """Each case edits a copy of what save(top) writes. want None: built(read(top)) must give something else than before; else the words of the message."""
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        base, top = os.path.join(tmp, "base"), os.path.join(tmp, "copy")
        save(base)
        shutil.copytree(base, top)
        first, times = built(read(top)), files(top)
        for name, edit, want in cases:
            edit(top)
            try:
                got = None if built(read(top)) != first else "the same bytes as before"
            except B.MapError as e:
                got = str(e)
            ok = got is None if want is None else got is not None and re.search(want, got) is not None
            bad += not ok
            print("%-6s %-30s %s" % ("ok" if ok else "WRONG", name, (got or "built").replace(top + os.sep, "")))
            now = files(top)
            for f in now.keys() - times.keys():
                os.remove(os.path.join(top, f))
            for f in times:
                if now.get(f) != times[f]:
                    shutil.copy2(os.path.join(base, f), os.path.join(top, f))
    print("%s self-test: %d case(s), %d failure(s)" % (title, len(cases), bad))
    return int(bool(bad))


def errors(rom):
    cache = {}
    return run_cases("maps", CASES, lambda top: T.write(T.from_rom(rom), top, look=False), lambda top: T.read(top, rom, cache),
                     lambda t: (T.blocks(t), [p[4] for p in T.ranges(t, rom)]))
