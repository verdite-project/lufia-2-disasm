"""Edits of the files of the casino that must be refused with a message, and some that must build."""
import os

import cstree as T
from mptest import change, more, pixels, put, run_cases

SCREEN, CARDS, SLOTS, WINS = "screens/slot_front.tmx", "cards.txt", "slots.txt", "wins.txt"


def other_pixel(w, h, p):
    p[700] ^= 1
    return w, h, p


def lower(w, h, p):
    return w, h + 8, p + p[:8 * w]


def half(top):
    path = os.path.join(top, "tiles", "slot.png")
    with open(path, "rb") as f:
        data = f.read()
    with open(path, "wb") as f:
        f.write(data[:len(data) // 2])


CASES = [
    ("another tile", change(SCREEN, r'(csv">\n)\d+', r"\g<1>9"), None),
    ("a tile turned over", change(SCREEN, r'(csv">\n)\d+', r"\g<1>3221225481"), None),
    ("another pixel", pixels("tiles/cards.png", other_pixel), None),
    ("more tiles", pixels("tiles/slot.png", lambda w, h, p: (w, h, p.replace(b"\xFF", b"\x01"))), None),
    ("another colour", change("palettes/cards.gpl", r"^ *\d+ +\d+ +\d+(?=\D.*\n\Z)", "  8  16  24"), None),
    ("another symbol on a reel", change(SLOTS, r"^(AutoSlot_ReelStrips 0  (?:\w+ ){8})\w+", r"\1seven"), None),
    ("a reel that jumps", change(SLOTS, r"^(AutoSlot_ReelStrips 0  (?:\w+ ){4})\w+", r"\1seven"), "symbol 4 is seven, but symbol 25 is bar"),
    ("another symbol 24", change(SLOTS, r"^(AutoSlot_ReelStrips 0  (?:\w+ ){3})\w+((?: \w+){20}) \w+", r"\1bar\2 bar"), "symbols 3 and 24 must be a seven"),
    ("other odds", change(SLOTS, r"^(Slot_BigOdds 0  )\d+", r"\g<1>5"), None),
    ("another code", change(SLOTS, r"^(Slot_Codes 0  )\w+", r"\1Up"), None),
    ("another way of a card", change(CARDS, r"^(Cards_DealWays 3 .*frames )\d+", r"\g<1>9"), None),
    ("another place", change("bingo.txt", r"^(Bingo_BlockPlaces 0  )\S+", r"\g<1>4/4"), None),
    ("too many tiles", pixels("tiles/cards.png", lower), "at most 256 tiles"),
    ("a pixel of another palette", pixels("tiles/cards.png", put(700, 99)), "colours of 2 palettes"),
    ("no tile", change(SCREEN, r'(csv">\n)\d+', r"\g<1>0"), "column 0, row 0: 0 is no tile"),
    ("a tile that is not there", change("screens/cards_table.tmx", r'(csv">\n)\d+', r"\g<1>1000"), "no set of tiles has tile 999"),
    ("a tile on its side", change(SCREEN, r'(csv">\n)\d+', r"\g<1>536870921"), "not by 90 degrees"),
    ("a tile missing", change(SCREEN, r'(csv">\n)\d+,', r"\g<1>"), "the list has 927"),
    ("another width", change(SCREEN, r'width="32" height="29" tilewidth', 'width="29" height="32" tilewidth'), "not 29 x 32"),
    ("a broken screen", change(SCREEN, r"</map>", ""), "no TMX file"),
    ("another tileset", change(SCREEN, r'firstgid="1025"', 'firstgid="1000"'), "eight tilesets must stay"),
    ("no picture", lambda top: os.remove(os.path.join(top, "tiles", "slot.png")), "slot.png is missing"),
    ("half a picture", half, "slot.png: the PNG file is cut off or damaged"),
    ("a colour missing", change("palettes/slot.gpl", r"^ *\d+ +\d+ +\d+\t9,.*\n", ""), "must keep its 128 colours, not 127"),
    ("an unknown symbol", change(SLOTS, r"^(Slot_ReelStrips 0  )\w+", r"\1plum"), "'plum' is none of seven"),
    ("a reel too short", change(SLOTS, r"^(Slot_ReelStrips 0  )\w+ ", r"\1"), "28 values, not 29"),
    ("odds of 0", change(SLOTS, r"^(Slot_SmallOdds 0  )\d+", r"\g<1>0"), "0 is not between 1 and 255"),
    ("a button too many", change(SLOTS, r"^(Slot_Codes 0  )", r"\1Up "), "with 51 buttons together, not 5 with 52"),
    ("a code without B", change(SLOTS, r"^(Slot_Codes 0  .*)B$", r"\1A"), "last button must be B"),
    ("no such button", change(SLOTS, r"^(Slot_Codes 0  )\w+", r"\1Start"), "'Start' is none of A B"),
    ("a light too bright", change(SLOTS, r"^(Slot_LineColours middle  )\d+", r"\g<1>32"), "32 is not between 0 and 31"),
    ("a row missing", change(CARDS, r"^Cards_DealWays 5 .*\n", ""), "Cards_DealWays 5 comes next"),
    ("a row too many", more(CARDS, "Cards_ResultPlaces 4  x 1 y 1\n"), "has only 4 rows"),
    ("a value missing", change(CARDS, r"^(Cards_DealWays 5 .*) frames \d+", r"\1"), "frames is missing"),
    ("a step too wide", change(CARDS, r"^(Cards_DealWays 5 .*dx )-?\d+", r"\g<1>200"), "200 is not between -128 and 127"),
    ("no place", change("bingo.txt", r"^(Bingo_BlockPlaces 0  )\S+", r"\g<1>44"), "'44' is no place column/row"),
    ("a cell off the board", change("bingo.txt", r"^(Bingo_BlockCells 0  )\d+", r"\g<1>25"), "25 is not between 0 and 24"),
    ("no such table", more(SLOTS, "Slot_Odds 0  1\n"), "there is no table Slot_Odds"),
    ("a win too high", change(WINS, r"^(AUTOSLOT_WIN_SEVENS )\d+", r"\g<1>9999"), "9999 is not between 1 and 4000"),
    ("a win missing", change(WINS, r"^SLOT_WIN_BARS .*\n", ""), "SLOT_WIN_BARS is missing"),
]


def errors(rom):
    return run_cases("casino", CASES, lambda top: T.write_tree(T.from_rom(rom), top, look=False), T.read, T.built)
