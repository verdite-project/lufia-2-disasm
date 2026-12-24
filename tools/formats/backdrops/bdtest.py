"""Edits of the files of the backgrounds that must be refused with a message, and some that must build."""
import os

import bdtree as T
from mptest import change, more, pixels, put, run_cases

MAP, ALL = "map/04.tmx", "backdrops.txt"


def other_pixel(w, h, p):
    p[700] ^= 1
    return w, h, p


CASES = [
    ("another tile", change(MAP, r'(csv">\n)\d+', r"\g<1>9"), None),
    ("a tile turned over", change(MAP, r'(csv">\n)\d+', r"\g<1>3221225481"), None),
    ("the other palette", change(MAP, r'(csv">\n)\d+', r"\g<1>1009"), None),
    ("another pixel", pixels("tiles/04.png", other_pixel), None),
    ("a pixel of another palette", pixels("tiles/04.png", put(700, 9)), "colours of 2 palettes"),
    ("another palette", change(ALL, r"^(backdrop 4 .*palette=)\d+", r"\g<1>7"), None),
    ("another effect", change(ALL, r"^(backdrop 4 .*effect=)\d+", r"\g<1>2"), None),
    ("another colour", change("palettes/04.gpl", r"^ *\d+ +\d+ +\d+(?=\D.*\n\Z)", "  8  16  24"), None),
    ("no tile", change(MAP, r'(csv">\n)\d+', r"\g<1>0"), "column 0, row 0: 0 is no tile"),
    ("a tile past the end", change(MAP, r'(csv">\n)\d+', r"\g<1>768"), "uses tile 767"),
    ("a tile on its side", change(MAP, r'(csv">\n)\d+', r"\g<1>536870921"), "not by 90 degrees"),
    ("a tile missing", change(MAP, r'(csv">\n)\d+,', r"\g<1>"), "the list has 1023"),
    ("a broken map", change(MAP, r"</map>", ""), "no TMX file"),
    ("no picture", lambda top: os.remove(os.path.join(top, "tiles", "03.png")), "03.png is missing"),
    ("no such set of tiles", change(ALL, r"^(backdrop 4 .*tiles=)\d+", r"\g<1>13"), "tiles"),
    ("a field missing", change(ALL, r" effect=\d+", ""), "want `backdrop N"),
    ("a background missing", change(ALL, r"^backdrop 5 .*\n", ""), "backdrop 5 must follow"),
    ("a background too many", more(ALL, "backdrop 24  map=0 tiles=0 palette=0 effect=0\n"), "24 backgrounds must be there"),
]


def errors(rom):
    return run_cases("backdrops", CASES, lambda top: T.write_tree(T.from_rom(rom), top, look=False), T.read, T.built)
