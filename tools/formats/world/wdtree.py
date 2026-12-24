"""The world map and the bottom of the sea as files in assets/world/ (docs/map.md, "The world map"; the files hold the game's content and are not tracked).

    surface.tmx, sea.tmx                    256 x 258 squares of 16 pixels, for the editor Tiled. The last two rows are no part of the world: from there the game takes
                                            the squares that it puts in when something changes (World_Changes, 86:AE97)
    surface_squares.txt, sea_squares.txt    four tiles and the ground for each square
    surface_tiles.png, sea_tiles.png        256 tiles of mode 7
    surface.txt, sea.txt                    the colours that turn, and bytes that nothing reads
    groups.txt                              64 x 64 numbers: the group of enemies for each part of 4 x 4 squares
    colours/*.gpl                           the palettes
    look/                                   pictures for Tiled; nothing reads them back

In the ROM a map has 128 x 128 blocks of 2 x 2 squares. The blocks are numbered in the order in which they first come, row by row, behind block 0 with four
times square 0. So the build finds the blocks of the original again, and makes those of a changed map.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "maps")):
    if _p not in sys.path:
        sys.path.append(_p)

import packing as P                                             # noqa: E402
from mpblocks import MapError, word, words                      # noqa: E402
from mpmeta import load_palette, save_palette                   # noqa: E402
from mptext import At, lines, number, write                     # noqa: E402
from snesdis import profile                                     # noqa: E402
from snesdis.c816 import to_off                                 # noqa: E402
from snesdis.codec import png, tiles                            # noqa: E402

SIDE, ROWS, HALF = 256, 258, 128
BLOCK, SQUARE = 8, 5
MAP_AT, MORE_AT, CYCLES = 0x40, 0x8040, 0x38
MORE = 2 * HALF
MAX_BLOCKS, MAX_SQUARES = 4096, 1500
ROOM = 0xE000 - 0x4000                  # 7F:4000 to the groups at 7F:E000
SHEET = 32
GROUPS_BLOCK, GROUPS = 403, 18


class World:
    """One of the two maps: where its parts lie."""

    def __init__(self, name, tiles_block, map_block, blocks, block_count, squares, square_count, labels):
        self.name, self.tiles_block, self.map_block = name, tiles_block, map_block
        self.blocks, self.block_count, self.squares, self.square_count, self.labels = blocks, block_count, squares, square_count, labels


WORLDS = (World("surface", 651, 652, 0x9A8000, 3886, 0x9EB000, 1224, ("World_Blocks", "World_Squares")),
          World("sea", 654, 655, 0x9B8000, 1921, 0xA1A8F2, 368, ("World_SeaBlocks", "World_SeaSquares")))
COLOURS = (("surface", 0xA6B200, "World_Colors", 0), ("flight", 0xA6B400, "World_FlyingColors", 0), ("opening", 0xA6B800, "World_OpeningColors", 0),
           ("sea", 0xA6BA00, "World_SeaColors", 0), ("title", 0xA6EA20, "World_TitleColors", 128),
           ("scene_sprites", 0xA6EB20, "World_SceneColors", 128))      # name, address, label, first colour
PALETTE = 256


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "world")


class Tree:
    """maps: {name: [square] * 256 * 258}; squares: {name: [(tiles, ground)]}; tiles; head, cycles, rest: {name: ...}; colours; groups."""

    def __init__(self):
        self.maps, self.squares, self.tiles, self.head, self.cycles, self.rest, self.colours, self.groups = {}, {}, {}, {}, {}, {}, {}, b""


def cut(rom, at, n):
    return bytes(rom[to_off(at):to_off(at) + n])


# ---- the packed block of a map ----------------------------------------------------------------------------------------------------------------------
def split_rest(b):
    """(mask and words of the colour cycles or None, the bytes behind the two further rows). The cycles lie in these bytes."""
    at = word(b, CYCLES) + 0x18
    rest = b[MORE_AT + MORE:]
    if at < MORE_AT + MORE:
        if word(b, at):
            raise MapError("colour cycles in an unknown place")
        return None, rest
    mask, inside = word(b, at), at - MORE_AT - MORE
    count = mask.bit_length()
    values = [word(b, at + 2 + 2 * i) for i in range(count)]
    if any(v and not mask >> i & 1 for i, v in enumerate(values)):
        raise MapError("a colour cycle that is switched off")
    return (inside, count, {i: values[i] for i in range(count) if mask >> i & 1}), rest


def from_rom(rom):
    t, archive = Tree(), P.Archive(rom)
    for w in WORLDS:
        b = archive.block(w.map_block)
        blocks = cut(rom, w.blocks, BLOCK * w.block_count)
        numbers = [word(b, MAP_AT + 2 * i) for i in range(HALF * (HALF + 1))]
        cells = [0] * (SIDE * ROWS)
        for i, n in enumerate(numbers):
            x, y = 2 * (i % HALF), 2 * (i // HALF)
            four = [word(blocks, BLOCK * n + 2 * k) for k in range(4)]
            cells[y * SIDE + x], cells[y * SIDE + x + 1], cells[(y + 1) * SIDE + x], cells[(y + 1) * SIDE + x + 1] = four
        t.maps[w.name] = cells
        s = cut(rom, w.squares, SQUARE * w.square_count)
        t.squares[w.name] = [(tuple(s[i:i + 4]), s[i + 4]) for i in range(0, len(s), SQUARE)]
        t.tiles[w.name] = archive.block(w.tiles_block)
        t.head[w.name] = bytes(b[:MAP_AT])
        t.cycles[w.name], t.rest[w.name] = split_rest(b)
    t.colours = {name: cut(rom, at, PALETTE) for name, at, _label, _first in COLOURS}
    t.groups = archive.block(GROUPS_BLOCK)
    return t


def number_blocks(cells):
    """([number of the block for each of the 128 x 129 places], [the four squares of each block])."""
    known, order, out = {(0, 0, 0, 0): 0}, [(0, 0, 0, 0)], []
    for y in range(0, ROWS, 2):
        for x in range(0, SIDE, 2):
            i = y * SIDE + x
            four = (cells[i], cells[i + 1], cells[i + SIDE], cells[i + SIDE + 1])
            if four not in known:
                known[four] = len(order)
                order.append(four)
            out.append(known[four])
    return out, order


def built(t):
    """({number of the packed block: bytes}, [(address, length in the ROM, file, label, bytes)])."""
    blocks, ranges = {GROUPS_BLOCK: t.groups}, []
    for w in WORLDS:
        numbers, order = number_blocks(t.maps[w.name])
        if len(order) > MAX_BLOCKS:
            raise MapError("%s: the map has %d different blocks of 2 x 2 squares; there is room for %d" % (w.name, len(order), MAX_BLOCKS))
        rest = bytearray(t.rest[w.name])
        if t.cycles[w.name]:
            at, count, cycles = t.cycles[w.name]
            rest[at:at + 2 + 2 * count] = words([sum(1 << i for i in cycles)] + [cycles.get(i, 0) for i in range(count)])
        blocks[w.map_block] = t.head[w.name] + words(numbers) + bytes(rest)
        blocks[w.tiles_block] = t.tiles[w.name]
        ranges.append((w.blocks, BLOCK * w.block_count, w.labels[0], w.labels[0], b"".join(words(b) for b in order)))
        ranges.append((w.squares, SQUARE * w.square_count, w.labels[1], w.labels[1], b"".join(bytes(s) + bytes([g]) for s, g in t.squares[w.name])))
    ranges += [(at, PALETTE, label, label, t.colours[name]) for name, at, label, _first in COLOURS]
    return blocks, sorted(ranges)


# ---- files ------------------------------------------------------------------------------------------------------------------------------------------
SQUARES_HEAD = """# Squares of the world map (docs/map.md): number: upper left, lower left, upper right, lower right tile (00 to FF), and the ground.
"""
GROUPS_HEAD = """# Enemies of the world map (docs/map.md): a number for each part of 4 x 4 squares, 0 to 17; it chooses a row of world_groups in assets/stats.
"""
MORE_HEAD = """# %s (docs/map.md). cycle N: colours 16 * N + 1 and on turn: how many, and how many frames a step takes.
"""


def show_map(name, cells, count):
    rows = ",\n".join(",".join(str(c + 1) for c in cells[i:i + SIDE]) for i in range(0, len(cells), SIDE))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<map version="1.10" orientation="orthogonal" renderorder="right-down" width="%d" height="%d" tilewidth="16" '
            'tileheight="16" infinite="0">\n <tileset firstgid="1" name="squares" tilewidth="16" tileheight="16" tilecount="%d" columns="%d">\n'
            '  <image source="look/%s.png" width="%d" height="%d"/>\n </tileset>\n <layer id="1" name="squares" width="%d" height="%d">\n'
            '  <data encoding="csv">\n%s\n</data>\n </layer>\n</map>\n'
            % (SIDE, ROWS, -(-count // SHEET) * SHEET, SHEET, name, 16 * SHEET, 16 * -(-count // SHEET), SIDE, ROWS, rows))


def load_map(path, count):
    try:
        with open(path, "rb") as f:
            root = ET.fromstring(f.read())
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    except ET.ParseError as e:
        raise MapError("%s: no TMX file: %s" % (path, e)) from None
    with At(path):
        layers = root.findall("layer")
        if len(layers) != 1 or layers[0].find("data") is None or layers[0].find("data").get("encoding") != "csv":
            raise MapError("want one layer, stored as CSV")
        if (layers[0].get("width"), layers[0].get("height")) != (str(SIDE), str(ROWS)):
            raise MapError("the map must stay %d x %d squares, not %s x %s" % (SIDE, ROWS, layers[0].get("width"), layers[0].get("height")))
        try:
            cells = [int(v) for v in layers[0].find("data").text.replace("\n", "").split(",")]
        except ValueError:
            raise MapError("something in the list is no number") from None
        if len(cells) != SIDE * ROWS:
            raise MapError("the list has %d squares, not %d x %d" % (len(cells), SIDE, ROWS))
        for i, v in enumerate(cells):
            if not 0 <= v <= count:
                raise MapError("column %d, row %d: %d is no square (1 to %d; squares can not be turned)" % (i % SIDE, i // SIDE, v, count))
    return [max(v - 1, 0) for v in cells]


def load_squares(path):
    out = []
    for n, line in lines(path):
        with At(path, n):
            m = re.fullmatch(r"([0-9A-Fa-f]+): *([0-9A-Fa-f]{2}) +([0-9A-Fa-f]{2}) +([0-9A-Fa-f]{2}) +([0-9A-Fa-f]{2}) +(\S+)", line)
            if not m:
                raise MapError("want `number: four tiles, ground`, such as `012: 00 01 02 03  $30`")
            if int(m[1], 16) != len(out):
                raise MapError("square %s stands where %03X must follow" % (m[1], len(out)))
            out.append((tuple(int(m[k], 16) for k in range(2, 6)), number(m[6], 255, "ground")))
    with At(path):
        if not 1 <= len(out) <= MAX_SQUARES:
            raise MapError("1 to %d squares, not %d" % (MAX_SQUARES, len(out)))
    return out


def show_more(name, head, cycles, rest):
    out = [MORE_HEAD % name, "head %s\n" % head.hex(" ")]
    if cycles:
        at, count, which = cycles
        out.append("cycles_at %d %d\n" % (at, count))
        out += ["cycle %d: colours %d frames %d\n" % (i, (v & 255) + 1, v >> 8) for i, v in sorted(which.items())]
        rest = rest[:at] + bytes(2 + 2 * count) + rest[at + 2 + 2 * count:]
    out += ["rest %s\n" % rest[i:i + 32].hex(" ") for i in range(0, len(rest), 32)]
    return "".join(out)


def load_more(path):
    head, rest, at, count, cycles = None, bytearray(), None, 0, {}
    for n, line in lines(path):
        with At(path, n):
            what, _, text = line.partition(" ")
            if what in ("head", "rest"):
                b = bytes.fromhex(text)
                if what == "rest":
                    rest += b
                else:
                    head = b
            elif what == "cycles_at" and len(text.split()) == 2:
                at, count = (number(v, 1000, what) for v in text.split())
            else:
                m = re.fullmatch(r"cycle (\d+): colours (\d+) frames (\d+)", line)
                if not m:
                    raise MapError("want head, rest, or `cycle N: colours N frames N`")
                if at is None:
                    raise MapError("this map has no place for colour cycles")
                i = number(m[1], count - 1, "cycle")
                if i in cycles:
                    raise MapError("cycle %d is there twice" % i)
                cycles[i] = number(m[2], 15, "colours", 2) - 1 | number(m[3], 255, "frames", 1) << 8
    with At(path):
        if head is None or len(head) != MAP_AT:
            raise MapError("the line `head` with %d bytes is missing" % MAP_AT)
        if at is not None and at + 2 + 2 * count > len(rest):
            raise MapError("the cycles lie outside of `rest`")
    return head, None if at is None else (at, count, cycles), bytes(rest)


def save_groups(path, b):
    write(path, GROUPS_HEAD + "".join(" ".join("%2d" % v for v in b[i:i + 64]) + "\n" for i in range(0, len(b), 64)))


def load_groups(path):
    out = bytearray()
    for n, line in lines(path):
        with At(path, n):
            row = [number(v, GROUPS - 1, "group") for v in line.split()]
            if len(row) != 64:
                raise MapError("a row has 64 numbers, not %d" % len(row))
            out += bytes(row)
    with At(path):
        if len(out) != 64 * 64:
            raise MapError("64 rows, not %d" % (len(out) // 64))
    return bytes(out)


def rgb(data):
    return [tuple((w >> s & 31) << 3 | (w >> s & 31) >> 2 for s in (0, 5, 10)) for w in (word(data, i) for i in range(0, len(data), 2))]


def write_tree(t, top, look=True):
    def path(*names):
        return os.path.join(top, *names)
    os.makedirs(top, exist_ok=True)
    for w in WORLDS:
        n = w.name
        write(path(n + ".tmx"), show_map(n, t.maps[n], len(t.squares[n])))
        write(path(n + "_squares.txt"), SQUARES_HEAD + "".join("%03X: %02X %02X %02X %02X  $%02X\n" % ((i,) + s + (g,)) for i, (s, g) in enumerate(t.squares[n])))
        write(path(n + ".txt"), show_more(n, t.head[n], t.cycles[n], t.rest[n]))
        width, height, pixels = tiles.to_sheet("m7", t.tiles[n], 16)
        png.write(path(n + "_tiles.png"), width, height, pixels, rgb(t.colours[n]))
    save_groups(path("groups.txt"), t.groups)
    for name, _at, _label, first in COLOURS:
        save_palette(path("colours", name + ".gpl"), t.colours[name], first, name)
    if look:
        for w in WORLDS:
            sheet(t, w.name, path("look", w.name + ".png"))


def read(top):
    t = Tree()

    def path(*names):
        return os.path.join(top, *names)
    for w in WORLDS:
        n = w.name
        t.squares[n] = load_squares(path(n + "_squares.txt"))
        t.maps[n] = load_map(path(n + ".tmx"), len(t.squares[n]))
        t.head[n], t.cycles[n], t.rest[n] = load_more(path(n + ".txt"))
        file = path(n + "_tiles.png")
        try:
            width, height, pixels, _colours, _ = png.read(file)
        except FileNotFoundError:
            raise MapError("%s is missing" % file) from None
        except ValueError as e:
            raise MapError(str(e) if file in str(e) else "%s: %s" % (file, e)) from None
        with At(file):
            if (width, height) != (128, 128):
                raise MapError("the picture must be 128 x 128 pixels, not %d x %d" % (width, height))
            if max(pixels) > 127:
                raise MapError("colour %d is used; those of the map end with 127" % max(pixels))
            t.tiles[n] = tiles.from_sheet("m7", width, height, pixels, 256)
    t.groups = load_groups(path("groups.txt"))
    t.colours = {name: load_palette(path("colours", name + ".gpl"), PALETTE) for name, _at, _label, _first in COLOURS}
    return t


# ---- pictures ---------------------------------------------------------------------------------------------------------------------------------------
def square_rows(t, name):
    """For each square its 16 rows of 16 pixels."""
    b = t.tiles[name]
    rows = [[b[64 * i + 8 * y:64 * i + 8 * y + 8] for y in range(8)] for i in range(256)]
    return [[a + c for a, c in zip(rows[s[0]], rows[s[2]])] + [a + c for a, c in zip(rows[s[1]], rows[s[3]])] for s, _g in t.squares[name]]


def sheet(t, name, path):
    squares, empty = square_rows(t, name), [bytes(16)] * 16
    count = -(-len(squares) // SHEET) * SHEET
    squares += [empty] * (count - len(squares))
    pixels = b"".join(b"".join(s[y] for s in squares[i:i + SHEET]) for i in range(0, count, SHEET) for y in range(16))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    png.write(path, 16 * SHEET, count // SHEET * 16, pixels, rgb(t.colours[name]))


def picture(t, name, path):
    """The whole map, 4096 x 4096 pixels."""
    squares, cells = square_rows(t, name), t.maps[name]
    pixels = b"".join(b"".join(squares[c][y] for c in cells[i:i + SIDE]) for i in range(0, SIDE * SIDE, SIDE) for y in range(16))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    png.write(path, 16 * SIDE, 16 * SIDE, pixels, rgb(t.colours[name]))
