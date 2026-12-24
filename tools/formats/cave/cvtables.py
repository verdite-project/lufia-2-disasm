"""The tables of the Ancient Cave as text: what its chests hold, which monsters a floor has, how the floors look, which pattern a cell of a room gets."""
import os

import statstree
from actortext import TextError, lines, number, pairs, write
from snesdis.c816 import to_off

TREASURES, COMMON, KEPT, RARE = 0x91FFCA, 0x91FFDC, 0x94EEA0, 0x94F13D
CHESTS = (("treasure", TREASURES, 9, "The treasures that lie only in the cave: 5 of 256 floors have one of them, each comes once."),
          ("common", COMMON, 9, "58 of 256 chests: one of these, those in the middle more often; and every spell that the party knows already."),
          ("kept", KEPT, 41, "5 of 256 chests, drawn with another picture: they may leave the cave. The party may also take them into it."),
          ("rare", RARE, 31, "36 of 256 chests: one of these."))
PAIRS, PAIR_COUNT = 0x94D95C, 101
LOOKS, MONSTERS = 0x94DDF6, 192
TENS, TEN_COUNT, TILESETS = 0x839F4F, 10, 3
COLUMNS = (("metatiles", 0x839F49), ("patterns", 0x839F59), ("tiles", 0x839F5F), ("song", 0x839F65))
NEAR, PATTERNS, PATTERN_COUNT, ROW = 0x93D59B, 0x93D69B, 59, 96
ITEMS = 0x1D2


def ranges():
    """[(name, first address, end)]"""
    out = [(name, at, at + 2 * n) for name, at, n, _note in CHESTS]
    out += [("monsters", PAIRS, PAIRS + 2 * PAIR_COUNT), ("looks", LOOKS, LOOKS + MONSTERS), ("tens", TENS, TENS + TEN_COUNT)]
    out += [("tileset_" + name, at, at + 2 * TILESETS) for name, at in COLUMNS]
    return sorted(out + [("near", NEAR, NEAR + 256), ("patterns", PATTERNS, PATTERNS + 4 * PATTERN_COUNT)], key=lambda r: r[1])


def take(rom, a, n):
    return rom[to_off(a):to_off(a) + n]


def words(b):
    return [b[i] | b[i + 1] << 8 for i in range(0, len(b), 2)]


def extract(rom, folder):
    names = statstree.names_of(rom)
    item, enemy = names["item"], names["enemy"]
    out = ["; What the chests of the Ancient Cave hold, beside the things for sale up to the price of the floor. docs/cave.md"]
    for name, at, n, note in CHESTS:
        out += ["", "; " + note] + ["%s $%03X  ; %s" % (name, v, item.get(v, "?")) for v in words(take(rom, at, 2 * n))]
    write(os.path.join(folder, "chests.txt"), out)
    b = take(rom, PAIRS, 2 * PAIR_COUNT)
    out = ["; Monsters: floor n takes one of the six of pair n, n + 1 and n + 2 for each of its enemies. docs/cave.md", ""]
    out += ["pair %d $%02X $%02X  ; %s, %s" % (i + 1, b[2 * i], b[2 * i + 1], enemy.get(b[2 * i], "?"), enemy.get(b[2 * i + 1], "?")) for i in range(PAIR_COUNT)]
    out += ["", "; Look of each monster on a map (assets/sprites/looks.txt); the scripts of other maps use this table too."]
    out += ["monster $%02X look $%02X  ; %s" % (i, v, enemy.get(i, "?")) for i, v in enumerate(take(rom, LOOKS, MONSTERS))]
    write(os.path.join(folder, "monsters.txt"), out)
    out = ["; How the floors look: tileset by the tens of the floor, and for each tileset numbers of blocks of the archive and of a song. docs/cave.md", ""]
    out += ["floors %d %d tileset %d" % (10 * i + 1, 10 * i + 10, v) for i, v in enumerate(take(rom, TENS, TEN_COUNT))] + [""]
    columns = [(name, words(take(rom, at, 2 * TILESETS))) for name, at in COLUMNS]
    out += ["tileset %d %s" % (i, " ".join("%s $%03X" % (name, w[i]) for name, w in columns)) for i in range(TILESETS)]
    write(os.path.join(folder, "tilesets.txt"), out)
    out = ["; Where a pattern lies in the map of the patterns (48 x 42 squares), and its size. docs/cave.md", ""]
    for i in range(PATTERN_COUNT):
        r = take(rom, PATTERNS + 4 * i, 4)
        at = r[0] | r[1] << 8
        out.append("pattern %d x %d y %d width %d height %d" % (i, at % ROW // 2, at // ROW, r[2], r[3]))
    out += ["", "; Pattern of a cell by the cells round it that belong to its room. Bits: 0 left above, 1 left, 2 left below, 3 above, 4 below, 5 right above,", "; 6 right, 7 right below. Each line has 16 of them."]
    near = take(rom, NEAR, 256)
    out += ["near $%02X  %s" % (i, " ".join("%2d" % v for v in near[i:i + 16])) for i in range(0, 256, 16)]
    write(os.path.join(folder, "patterns.txt"), out)


def build(folder):
    out = {}

    def path(name):
        return os.path.join(folder, name + ".txt")
    known = {name: n for name, _at, n, _note in CHESTS}
    found = {name: bytearray() for name in known}
    for where, w in lines(path("chests")):
        if w[0] not in known or len(w) != 2:
            raise TextError("%s: one of %s and the number of a thing" % (where, " ".join(known)))
        found[w[0]] += number(w[1], 1, ITEMS, where, "thing").to_bytes(2, "little")
    for name, n in known.items():
        if len(found[name]) != 2 * n:
            raise TextError("chests.txt: %d lines with %s, not %d" % (len(found[name]) // 2, name, n))
        out[name] = bytes(found[name])

    rows, looks = bytearray(), bytearray()
    for where, w in lines(path("monsters")):
        if w[0] == "pair" and len(w) == 4:
            if number(w[1], 1, 255, where) != len(rows) // 2 + 1:
                raise TextError("%s: pair %d comes next" % (where, len(rows) // 2 + 1))
            rows += bytes(number(v, 0, MONSTERS - 1, where, "monster") for v in w[2:])
        elif w[0] == "monster":
            f = pairs(w, where, ("monster", "look"))
            if number(f["monster"], 0, 255, where) != len(looks):
                raise TextError("%s: monster $%02X comes next" % (where, len(looks)))
            looks.append(number(f["look"], 0, 250, where, "look"))
        else:
            raise TextError("%s: `pair N MONSTER MONSTER` or `monster N look N`" % where)
    if len(rows) != 2 * PAIR_COUNT or len(looks) != MONSTERS:
        raise TextError("monsters.txt: %d pairs and %d monsters, not %d and %d" % (len(rows) // 2, len(looks), PAIR_COUNT, MONSTERS))
    out["monsters"], out["looks"] = bytes(rows), bytes(looks)

    tens, sets = bytearray(), []
    for where, w in lines(path("tilesets")):
        if w[0] == "floors":
            if len(w) != 5 or w[3] != "tileset" or number(w[1], 1, 999, where) != 10 * len(tens) + 1 or number(w[2], 1, 999, where) != 10 * len(tens) + 10:
                raise TextError("%s: `floors %d %d tileset N` comes next" % (where, 10 * len(tens) + 1, 10 * len(tens) + 10))
            tens.append(number(w[4], 0, TILESETS - 1, where, "tileset"))
        else:
            f = pairs(w, where, ("tileset",) + tuple(n for n, _at in COLUMNS))
            if number(f["tileset"], 0, 255, where) != len(sets):
                raise TextError("%s: tileset %d comes next" % (where, len(sets)))
            sets.append([number(f[n], 0, 0x2A7, where, n) for n, _at in COLUMNS])
    if len(tens) != TEN_COUNT or len(sets) != TILESETS:
        raise TextError("tilesets.txt: %d lines with floors and %d tilesets, not %d and %d" % (len(tens), len(sets), TEN_COUNT, TILESETS))
    out["tens"] = bytes(tens)
    for i, (name, _at) in enumerate(COLUMNS):
        out["tileset_" + name] = b"".join(s[i].to_bytes(2, "little") for s in sets)

    rows, near = bytearray(), bytearray()
    for where, w in lines(path("patterns")):
        if w[0] == "near":
            if len(w) != 18 or number(w[1], 0, 255, where) != len(near):
                raise TextError("%s: `near $%02X` and 16 numbers come next" % (where, len(near)))
            near += bytes(number(v, 0, PATTERN_COUNT - 1, where, "pattern") for v in w[2:])
            continue
        f = {k: number(v, 0, 255, where, k) for k, v in pairs(w, where, ("pattern", "x", "y", "width", "height")).items()}
        if f["pattern"] != len(rows) // 4:
            raise TextError("%s: pattern %d comes next" % (where, len(rows) // 4))
        if f["x"] + f["width"] > 48 or f["y"] + f["height"] > 42 or not f["width"] or not f["height"]:
            raise TextError("%s: the pattern lies outside of the 48 x 42 squares" % where)
        rows += (f["y"] * ROW + 2 * f["x"]).to_bytes(2, "little") + bytes((f["width"], f["height"]))
    if len(rows) != 4 * PATTERN_COUNT or len(near) != 256:
        raise TextError("patterns.txt: %d patterns and %d cells, not %d and 256" % (len(rows) // 4, len(near), PATTERN_COUNT))
    out["patterns"], out["near"] = bytes(rows), bytes(near)
    return out
