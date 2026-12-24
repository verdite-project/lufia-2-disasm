"""The tile sets of the maps as indexed PNG files, 16 tiles in a row, in the colours in which a map shows them.

An index of the PNG is the number of the colour in the game: 16 * palette + value for tiles of 16 colours, 4 * palette + value for those of 4 colours (the
further layer). A tile holds only the value; its palette in the picture is the one that most metatiles give it. So the pixels of one tile must come from one row
of the palette, but it does not matter from which. Index 255 marks the places behind the last tile.

A set of moving tiles is a PNG with one picture of 15 tiles in each row, and a line in tiles/animated.txt with the pictures and how long each stays.
"""
import collections
import os
import re

import mpblocks as B
from mpblocks import MapError
from mptext import At, lines, number, write
from snesdis.codec import png, tiles

COLUMNS, NONE = 16, 255
MOVING = 15                             # tiles 1 to 15 of a set move
PICTURE = 32 * MOVING
MAX_TILES = 1024


def per_tile(form):
    return tiles.TILE_BYTES[form]


def form_of(name):
    return "2" if name.startswith("further") else "4"


def save(path, form, data, colours, rows, columns=COLUMNS):
    """rows: {tile: palette}; colours: 256 colours as (r, g, b)."""
    size, step = per_tile(form), 16 if form == "4" else 4
    n = len(data) // size
    if len(data) % size:
        raise MapError("%d bytes are no whole number of tiles" % len(data))
    high = -(-n // columns)
    pixels = bytearray([NONE]) * (columns * 8 * high * 8)
    for t in range(n):
        tile, base = tiles.decode_tile(form, data, t * size), step * rows.get(t, 2)
        at = (t // columns * columns * 8 + t % columns) * 8
        for y in range(8):
            pixels[at + y * columns * 8:at + y * columns * 8 + 8] = bytes(v + base for v in tile[8 * y:8 * y + 8])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    png.write(path, columns * 8, high * 8, bytes(pixels), colours)


def load(path, form, columns=COLUMNS, top=MAX_TILES):
    try:
        width, height, pixels, _colours, _ = png.read(path)
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    except ValueError as e:
        raise MapError(str(e) if path in str(e) else "%s: %s" % (path, e)) from None
    out, step, last = bytearray(), 16 if form == "4" else 4, None
    with At(path):
        if width != 8 * columns or height % 8 or not height:
            raise MapError("the picture must be %d pixels wide and a multiple of 8 high, not %d x %d" % (8 * columns, width, height))
        for t in range(columns * height // 8):
            at = (t // columns * columns * 8 + t % columns) * 8
            tile = b"".join(pixels[at + y * width:at + y * width + 8] for y in range(8))
            if tile.count(NONE) == 64:
                last = t if last is None else last
                continue
            if last is not None:
                raise MapError("tile %d is empty (colour 255), but tile %d behind it is not" % (last, t))
            row = {v // step for v in tile}
            if len(row) != 1:
                raise MapError("tile %d (column %d, row %d) has colours of %d palettes; a tile has the %d colours of one" % (t, t % columns, t // columns, len(row), step))
            if max(tile) >= 8 * step:
                raise MapError("tile %d uses colour %d; the palettes of a map end with %d" % (t, max(tile), 8 * step - 1))
            out += tiles.encode_tile(form, bytes(v % step for v in tile))
    if len(out) // per_tile(form) > top:
        raise MapError("%s: at most %d tiles" % (path, top))
    return bytes(out)


def used_palettes(sets):
    """{tile: palette}: the palette that most tile words of these sets of metatiles give it."""
    count = collections.defaultdict(collections.Counter)
    for s in sets:
        for four in s.tiles:
            for w in four:
                count[w & 0x3FF][w >> 10 & 7] += 1
    return {t: min(c, key=lambda k: (-c[k], k)) for t, c in count.items()}


# ---- moving tiles -----------------------------------------------------------------------------------------------------------------------------------
ANIMATED_HEAD = """# Moving tiles (docs/map.md): for each set animated_N.png its pictures (rows of the PNG, from 0 on), each with the number of frames that it stays.
"""


def split_animated(b):
    """([(picture, frames)], the tiles)."""
    start, steps, at = B.word(b, 0), [], 2
    while b[at] != 0xFF:
        steps.append((b[at], b[at + 1]))
        at += 2
    if at + 1 != start or (len(b) - start) % PICTURE:
        raise MapError("moving tiles of an unknown form")
    return steps, b[start:]


def join_animated(steps, data):
    body = b"".join(bytes(s) for s in steps) + b"\xFF"
    return (2 + len(body)).to_bytes(2, "little") + body + data


def save_steps(path, all_steps):
    write(path, ANIMATED_HEAD + "".join("animated_%d: %s\n" % (n, " ".join("%d*%d" % s for s in steps)) for n, steps in sorted(all_steps.items())))


def load_steps(path):
    out = {}
    for n, line in lines(path):
        with At(path, n):
            m = re.fullmatch(r"animated_(\d+): *(.*)", line)
            if not m or m[1] in out:
                raise MapError("want one line `animated_N: picture*frames ...` for each set")
            steps = []
            for item in m[2].split():
                p, star, f = item.partition("*")
                if not star:
                    raise MapError("%r: want picture*frames" % item)
                steps.append((number(p, 254, "picture"), number(f, 255, "frames", 1)))
            if not steps:
                raise MapError("no picture")
            out[int(m[1])] = steps
    return out
