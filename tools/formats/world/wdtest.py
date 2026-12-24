"""Edits of the files of the world map that must be refused with a message, and some that must build."""
import os

import wdtree as T
from mptest import change, more, pixels, put, run_cases

MAP, SET = "surface.tmx", "surface_squares.txt"


def other_size(w, h, p):
    return w, h - 8, p[:w * (h - 8)]


CASES = [
    ("another square", change(MAP, r'(csv">\n)\d+', r"\g<1>9"), None),
    ("another ground", change(SET, r"^(005: .*)\$\w+", r"\g<1>$40"), None),
    ("one square more", more(SET, "4C8: 01 02 03 04  $00\n"), None),
    ("another pixel", pixels("sea_tiles.png", put(700, 9)), None),
    ("a slower cycle", change("surface.txt", r"^(cycle 1: .*frames )\d+", r"\g<1>20"), None),
    ("a cycle less", change("surface.txt", r"^cycle 1: .*\n", ""), None),
    ("another group", change("groups.txt", r"^( *\d+ +)\d+", r"\g<1>17"), None),
    ("another colour", change("colours/sea.gpl", r"^ *\d+ +\d+ +\d+(?=\D.*\n\Z)", "  8  16  24"), None),
    ("no such square", change(MAP, r'(csv">\n)\d+', r"\g<1>1225"), "column 0, row 0: 1225 is no square"),
    ("a turned square", change(MAP, r'(csv">\n)\d+', r"\g<1>2147483650"), "can not be turned"),
    ("a square missing", change(MAP, r'(csv">\n)\d+,', r"\g<1>"), "has 66047 squares"),
    ("another width", change(MAP, r'(name="squares" )width="256"', r'\g<1>width="255"'), "must stay 256 x 258"),
    ("no map", lambda top: os.remove(os.path.join(top, MAP)), "surface.tmx is missing"),
    ("a broken map", change(MAP, r"</map>", ""), "no TMX file"),
    ("a square out of order", change(SET, r"^006:", "007:"), "where 006 must follow"),
    ("three tiles", change(SET, r"^(006: \w\w \w\w \w\w) \w\w", r"\g<1>"), "want `number: four tiles, ground`"),
    ("a wrong ground", change(SET, r"^(006: .*)\$\w+", r"\g<1>$100"), "ground"),
    ("a colour of the sprites", pixels("sea_tiles.png", put(700, 128)), "colour 128 is used"),
    ("a picture too small", pixels("sea_tiles.png", other_size), "must be 128 x 128"),
    ("a cycle in the sea", more("surface.txt", "cycle 9: colours 7 frames 3\n"), "cycle"),
    ("a cycle twice", more("surface.txt", "cycle 1: colours 7 frames 3\n"), "is there twice"),
    ("a group too many", change("groups.txt", r"^( *\d+ +)\d+", r"\g<1>18"), "group"),
    ("a short row", change("groups.txt", r"^ *\d+ +", ""), "a row has 64 numbers"),
]


def errors(rom):
    return run_cases("world", CASES, lambda top: T.write_tree(T.from_rom(rom), top, look=False), T.read, T.built)
