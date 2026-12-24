"""The backgrounds of the fights as files in assets/backdrops/ (docs/formats/backdrops.md; the files hold the game's content and are not tracked).

    backdrops.txt       for each of the 24 backgrounds the numbers of its map, tiles, palette and effect
    map/00.tmx ...      32 x 32 tiles of 8 pixels, for the editor Tiled: tile + 1 with palette 2, tile + 1001 with palette 3; tiles may be turned
    tiles/00.png ...    16 tiles in a row, in the colours of the first background that has them
    palettes/00.gpl ... 32 colours, 32 to 63 of the game
    look/               pictures for Tiled; nothing reads them back

In the ROM a tile map is stored as differences: each word is the one before it less the stored word.
"""
import collections
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "maps")):
    if _p not in sys.path:
        sys.path.append(_p)

import mptiles                                                  # noqa: E402
import packing as P                                             # noqa: E402
from mpblocks import MapError, word, words                      # noqa: E402
from mpmeta import load_palette, save_palette                   # noqa: E402
from mptext import At, lines, number, write                     # noqa: E402
from snesdis import profile                                     # noqa: E402
from snesdis.c816 import to_off                                 # noqa: E402
from snesdis.codec import png, tiles                            # noqa: E402

TILE_BLOCK, TILE_SETS, MAP_BLOCK, MAP_COUNT = 364, 13, 377, 20
RECORDS, COUNT = 0x97FD40, 24
PALETTES, PALETTE_COUNT, PALETTE = 0x97CD58, 20, 64
PARTS = (("map", MAP_COUNT - 1), ("tiles", TILE_SETS - 1), ("palette", PALETTE_COUNT - 1), ("effect", 255))
SIDE, FIRST_TILE, FIRST_COLOUR = 32, 256, 32
FIRSTS = {1: 2, 1001: 3}                # first number of a tileset: palette
ACROSS, DOWN, DIAGONAL = 0x80000000, 0x40000000, 0x20000000


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "backdrops")


class Tree:
    """maps: [1024 tile words]; tiles: [bytes]; palettes: [bytes]; records: [(map, tiles, palette, effect)]."""

    def __init__(self):
        self.maps, self.tiles, self.palettes, self.records = [], [], [], []


def undo(b):
    out = [word(b, 0)]
    for i in range(2, len(b), 2):
        out.append(out[-1] - word(b, i) & 0xFFFF)
    return out


def differences(values):
    return words([values[0]] + [a - b & 0xFFFF for a, b in zip(values, values[1:])])


def cut(rom, at, n):
    return bytes(rom[to_off(at):to_off(at) + n])


def from_rom(rom):
    t, archive = Tree(), P.Archive(rom)
    t.maps = [undo(archive.block(MAP_BLOCK + i)) for i in range(MAP_COUNT)]
    t.tiles = [archive.block(TILE_BLOCK + i) for i in range(TILE_SETS)]
    t.palettes = [cut(rom, PALETTES + PALETTE * i, PALETTE) for i in range(PALETTE_COUNT)]
    t.records = [tuple(cut(rom, RECORDS + 4 * i, 4)) for i in range(COUNT)]
    return t


def built(t):
    blocks = {MAP_BLOCK + i: differences(m) for i, m in enumerate(t.maps)}
    blocks.update({TILE_BLOCK + i: b for i, b in enumerate(t.tiles)})
    return blocks, [(PALETTES, PALETTE * PALETTE_COUNT, "Background_Palettes", "Background_Palettes", b"".join(t.palettes)), (RECORDS, 4 * COUNT, "Background_Records", "Background_Records", b"".join(map(bytes, t.records)))]


def colours(t, palette):
    p = t.palettes[palette]
    dark = [(0, 0, 0)] * FIRST_COLOUR
    return dark + [tuple((word(p, i) >> s & 31) << 3 | (word(p, i) >> s & 31) >> 2 for s in (0, 5, 10)) for i in range(0, PALETTE, 2)] + [(64, 64, 64)] * 191 + [(255, 0, 255)]


# ---- files ------------------------------------------------------------------------------------------------------------------------------------------
HEAD = """# Backgrounds of the fights (docs/formats/backdrops.md): numbers of the files in map/, tiles/ and palettes/, and the effect.
"""


def show_map(cells, i, count):
    def gid(w):
        first = {p: f for f, p in FIRSTS.items()}[w >> 10 & 7]
        return first + (w & 0x3FF) - FIRST_TILE + (ACROSS if w & 0x4000 else 0) + (DOWN if w & 0x8000 else 0)
    rows = ",\n".join(",".join(str(gid(w)) for w in cells[y:y + SIDE]) for y in range(0, len(cells), SIDE))
    sets = "".join(' <tileset firstgid="%d" name="palette %d" tilewidth="8" tileheight="8" tilecount="%d" columns="16">\n  <image source="../look/%02d_%d.png" width="128" height="%d"/>\n'
                   " </tileset>\n" % (first, p, -(-count // 16) * 16, i, p, -(-count // 16) * 8) for first, p in FIRSTS.items())
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<map version="1.10" orientation="orthogonal" renderorder="right-down" width="%d" height="%d" tilewidth="8" tileheight="8" '
            'infinite="0">\n%s <layer id="1" name="tiles" width="%d" height="%d">\n  <data encoding="csv">\n%s\n</data>\n </layer>\n</map>\n' % (SIDE, SIDE, sets, SIDE, SIDE, rows))


def load_map(path):
    try:
        with open(path, "rb") as f:
            root = ET.fromstring(f.read())
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    except ET.ParseError as e:
        raise MapError("%s: no TMX file: %s" % (path, e)) from None
    out = []
    with At(path):
        data = root.findall("layer/data")
        if len(data) != 1 or data[0].get("encoding") != "csv":
            raise MapError("want one layer, stored as CSV")
        try:
            cells = [int(v) for v in data[0].text.replace("\n", "").split(",")]
        except ValueError:
            raise MapError("something in the list is no number") from None
        if len(cells) != SIDE * SIDE:
            raise MapError("the map must stay %d x %d tiles; the list has %d" % (SIDE, SIDE, len(cells)))
        for i, v in enumerate(cells):
            n, at = v & 0xFFFFFFF, "column %d, row %d" % (i % SIDE, i // SIDE)
            first = max((f for f in FIRSTS if f <= n), default=None)
            if v & DIAGONAL or v >> 32:
                raise MapError("%s: a tile can be turned over, but not by 90 degrees" % at)
            if first is None or n - first >= 1024 - FIRST_TILE:
                raise MapError("%s: %d is no tile (1 and on with palette 2, 1001 and on with palette 3)" % (at, n))
            out.append(n - first + FIRST_TILE | FIRSTS[first] << 10 | (0x4000 if v & ACROSS else 0) | (0x8000 if v & DOWN else 0))
    return out


def write_tree(t, top, look=True):
    def path(*names):
        return os.path.join(top, *names)
    write(path("backdrops.txt"), HEAD + "".join("backdrop %d  %s\n" % (i, " ".join("%s=%d" % (p[0], v) for p, v in zip(PARTS, r))) for i, r in enumerate(t.records)))
    for i, p in enumerate(t.palettes):
        save_palette(path("palettes", "%02d.gpl" % i), p, FIRST_COLOUR, "%d" % i)
    for i, b in enumerate(t.tiles):
        users = [r for r in t.records if r[1] == i]
        count = collections.defaultdict(collections.Counter)
        for r in users:
            for w in t.maps[r[0]]:
                count[(w & 0x3FF) - FIRST_TILE][w >> 10 & 7] += 1
        rows = {n: min(c, key=lambda k: (-c[k], k)) for n, c in count.items()}
        mptiles.save(path("tiles", "%02d.png" % i), "4", b, colours(t, users[0][2] if users else 0), rows)
    for i, m in enumerate(t.maps):
        r = next((r for r in t.records if r[0] == i), (i, 0, 0, 0))
        write(path("map", "%02d.tmx" % i), show_map(m, i, len(t.tiles[r[1]]) // 32))
        if look:
            for p in FIRSTS.values():
                mptiles.save(path("look", "%02d_%d.png" % (i, p)), "4", t.tiles[r[1]], colours(t, r[2]), collections.defaultdict(lambda p=p: p, {n: p for n in range(1024)}))


def read(top):
    t = Tree()

    def path(*names):
        return os.path.join(top, *names)
    t.palettes = [load_palette(path("palettes", "%02d.gpl" % i), PALETTE) for i in range(PALETTE_COUNT)]
    t.tiles = [mptiles.load(path("tiles", "%02d.png" % i), "4", top=256) for i in range(TILE_SETS)]
    t.maps = [load_map(path("map", "%02d.tmx" % i)) for i in range(MAP_COUNT)]
    for n, line in lines(path("backdrops.txt")):
        with At(path("backdrops.txt"), n):
            m = re.fullmatch(r"backdrop (\d+) +" + " +".join(r"%s=(\S+)" % p[0] for p in PARTS), line)
            if not m:
                raise MapError("want `backdrop N  %s`" % " ".join("%s=N" % p[0] for p in PARTS))
            if number(m[1], 255, "backdrop") != len(t.records):
                raise MapError("backdrop %d must follow" % len(t.records))
            r = tuple(number(m[k + 2], p[1], p[0]) for k, p in enumerate(PARTS))
            have, want = len(t.tiles[r[1]]) // 32, max(w & 0x3FF for w in t.maps[r[0]]) - FIRST_TILE
            if want >= have:
                raise MapError("map %d uses tile %d; tiles/%02d.png has %d" % (r[0], want, r[1], have))
            t.records.append(r)
    with At(path("backdrops.txt")):
        if len(t.records) != COUNT:
            raise MapError("%d backgrounds must be there, not %d" % (COUNT, len(t.records)))
    return t


def picture(t, i):
    """(256, 256, pixels, colours) of a background."""
    m, s, p, _effect = t.records[i]
    tile = [tiles.decode_tile("4", t.tiles[s], at) for at in range(0, len(t.tiles[s]), 32)]
    rows = [bytearray() for _ in range(8 * SIDE)]
    for k, w in enumerate(t.maps[m]):
        px, base = tile[(w & 0x3FF) - FIRST_TILE], (w >> 10 & 7) * 16
        for y in range(8):
            line = px[8 * (7 - y if w & 0x8000 else y):][:8]
            rows[k // SIDE * 8 + y] += bytes(v + base for v in (line[::-1] if w & 0x4000 else line))
    return 8 * SIDE, 8 * SIDE, b"".join(rows), colours(t, p)


def render(t, out):
    os.makedirs(out, exist_ok=True)
    for i in range(COUNT):
        png.write(os.path.join(out, "%02d.png" % i), *picture(t, i))
