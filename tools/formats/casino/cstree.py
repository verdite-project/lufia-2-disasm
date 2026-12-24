"""The pictures, screens and colours of the casino as files in assets/casino/ (docs/formats/casino.md; the files hold the game's content and are not tracked).

    palettes/cards.gpl ...      128 colours, 0 to 127 of the picture
    tiles/cards.png ...         16 tiles in a row, in the colours in which the game shows them
    screens/bingo_table.tmx ... 32 x 29 tiles of 8 pixels, for the editor Tiled: tile + 1 + 1024 * palette; tiles may be turned over
    look/                       pictures for Tiled; nothing reads them back

The tables are in cstables.py.
"""
import collections
import os
import re
import zlib
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "maps"), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import cstables                                                 # noqa: E402
import mptiles                                                  # noqa: E402
import packing as P                                             # noqa: E402
from mpblocks import MapError, word, words                      # noqa: E402
from mpmeta import load_palette, save_palette                   # noqa: E402
from mptext import At, write                                    # noqa: E402
from snesdis import profile                                     # noqa: E402
from snesdis.c816 import to_off                                 # noqa: E402
from snesdis.codec import png, tiles                            # noqa: E402

COLOURS, COLOUR_BYTES = 0xA6EC20, 256
PALETTES = ("windows", "cards", "bingo", "slot_reels", "slot", "slot_help", "autoslot_reels", "autoslot")
# name, block, its first tile in the numbers of the screens, colours, palette of a tile that no screen and no table shows
Sheet = collections.namedtuple("Sheet", "name block first colours palette rest", defaults=(b"",))
SHEETS = (
    Sheet("windows", 661, 256, "windows", 4),
    Sheet("cards", 662, 0, "cards", 1),
    Sheet("cards_table", 663, 512, "cards", 1),
    Sheet("bingo", 664, 0, "bingo", 1),
    Sheet("bingo_table", 665, 512, "bingo", 7),
    Sheet("slot_reels", 666, 0, "slot_reels", 4),
    Sheet("slot", 667, 0, "slot", 0),
    Sheet("autoslot_reels", 668, 0, "autoslot_reels", 4),
    Sheet("autoslot", 669, 0, "autoslot", 0, b"\0" * 16 + b"\x1A"),       # the bytes behind its last tile are never drawn
)
# most tiles: the full rows that the original has. The blocks are unpacked to 7E:4000, over cells of the casino that get their values later
ROOM = {"windows": 128, "cards": 256, "cards_table": 256, "bingo": 256, "bingo_table": 240, "slot_reels": 256, "slot": 608, "autoslot_reels": 256, "autoslot": 384}
# name, block, the sets of tiles that are in the video memory with it, colours
Screen = collections.namedtuple("Screen", "name block sheets colours")
SCREENS = (
    Screen("cards_table", 670, ("cards", "windows", "cards_table"), "cards"),
    Screen("bingo_back", 671, ("bingo", "windows", "bingo_table"), "bingo"),
    Screen("bingo_table", 672, ("bingo", "windows", "bingo_table"), "bingo"),
    Screen("slot_front", 673, ("slot",), "slot"),
    Screen("slot_back", 674, ("slot",), "slot"),
    Screen("slot_help_1", 675, ("slot",), "slot_help"),
    Screen("slot_help_2", 676, ("slot",), "slot_help"),
    Screen("slot_help_front", 677, ("slot",), "slot_help"),
    Screen("autoslot_back", 678, ("autoslot",), "autoslot"),
    Screen("autoslot_front", 679, ("autoslot",), "autoslot"),
)
# tables with tile words of sprites: (sheet, name of the table)
SPRITES = (("slot_reels", "Slot_SymbolTiles"), ("autoslot_reels", "AutoSlot_SymbolTiles"))
WIDTH, HEIGHT, TILES = 32, 29, 1024
ACROSS, DOWN, DIAGONAL = 0x80000000, 0x40000000, 0x20000000
BLOCKS = [s.block for s in SHEETS] + [s.block for s in SCREENS]


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "casino")


class Tree:
    """palettes, sheets, screens: {name: bytes, bytes, words}; tables: {name: bytes}."""

    def __init__(self):
        self.palettes, self.sheets, self.screens, self.tables = {}, {}, {}, {}


def cut(rom, at, n):
    return bytes(rom[to_off(at):to_off(at) + n])


def from_rom(rom):
    t, archive = Tree(), P.Archive(rom)
    t.palettes = {n: cut(rom, COLOURS + COLOUR_BYTES * i, COLOUR_BYTES) for i, n in enumerate(PALETTES)}
    for s in SHEETS:
        b = archive.block(s.block)
        t.sheets[s.name] = b[:len(b) - len(s.rest)]
    for s in SCREENS:
        b = archive.block(s.block)
        t.screens[s.name] = [word(b, i) for i in range(0, len(b), 2)]
    t.tables = {x.name: cut(rom, x.at, x.size) for x in cstables.TABLES}
    return t


def built(t):
    """({number: unpacked block}, [(address, bytes, file, label, data)] of the plain banks)."""
    blocks = {s.block: t.sheets[s.name] + s.rest for s in SHEETS}
    blocks.update({s.block: words(t.screens[s.name]) for s in SCREENS})
    ranges = [(x.at, x.size, x.name, x.name, t.tables[x.name]) for x in cstables.TABLES]
    ranges.append((COLOURS, COLOUR_BYTES * len(PALETTES), "Casino_Colors", "Casino_Colors", b"".join(t.palettes[n] for n in PALETTES)))
    return blocks, ranges


def colours(t, name):
    p = t.palettes[name]
    return [tuple((word(p, i) >> s & 31) << 3 | (word(p, i) >> s & 31) >> 2 for s in (0, 5, 10)) for i in range(0, COLOUR_BYTES, 2)] + [(64, 64, 64)] * 127 + [(255, 0, 255)]


def shown_with(t, sheet):
    """{tile of the sheet: palette}: the one that most cells of the screens, or the table of the symbols, give it."""
    count = collections.defaultdict(collections.Counter)
    for s in SCREENS:
        if sheet.name in s.sheets and s.colours == sheet.colours:
            for w in t.screens[s.name]:
                count[(w & 0x3FF) - sheet.first][w >> 10 & 7] += 1
    out = {n: min(c, key=lambda k: (-c[k], k)) for n, c in count.items()}
    for name, table in SPRITES:
        if name == sheet.name:
            for i in range(0, len(t.tables[table]), 2):
                w = word(t.tables[table], i)
                for k in (0, 1, 16, 17):
                    out[(w & 0x1FF) + k] = w >> 9 & 7
    return collections.defaultdict(lambda: sheet.palette, out)


# ---- files ------------------------------------------------------------------------------------------------------------------------------------------
def memory(t, screen):
    """The tiles 0 to 1023 as the video memory has them for this screen."""
    out = bytearray(32 * TILES)
    for s in SHEETS:
        if s.name in screen.sheets:
            out[32 * s.first:32 * s.first + len(t.sheets[s.name])] = t.sheets[s.name]
    return bytes(out[:32 * TILES])


def palettes_of(cells):
    return sorted({w >> 10 & 7 for w in cells})


def show_screen(screen, cells):
    def gid(w):
        return 1 + (w >> 10 & 7) * TILES + (w & 0x3FF) + (ACROSS if w & 0x4000 else 0) + (DOWN if w & 0x8000 else 0)
    rows = ",\n".join(",".join(str(gid(w)) for w in cells[y:y + WIDTH]) for y in range(0, len(cells), WIDTH))
    sets = "".join(' <tileset firstgid="%d" name="palette %d" tilewidth="8" tileheight="8" tilecount="%d" columns="16">\n  <image source="../look/%s_%d.png" width="128" height="512"/>\n'
                   " </tileset>\n" % (1 + p * TILES, p, TILES, screen.name, p) for p in range(8))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<map version="1.10" orientation="orthogonal" renderorder="right-down" width="%d" height="%d" tilewidth="8" tileheight="8" '
            'infinite="0">\n%s <layer id="1" name="tiles" width="%d" height="%d">\n  <data encoding="csv">\n%s\n</data>\n </layer>\n</map>\n' % (WIDTH, HEIGHT, sets, WIDTH, HEIGHT, rows))


def load_screen(path, have):
    """have: the tiles that the video memory holds with this screen."""
    try:
        with open(path, "rb") as f:
            root = ET.fromstring(f.read())
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    except ET.ParseError as e:
        raise MapError("%s: no TMX file: %s" % (path, e)) from None
    out = []
    with At(path):
        firsts = [x.get("firstgid") for x in root.findall("tileset")]
        if firsts != [str(1 + p * TILES) for p in range(8)]:
            raise MapError("the eight tilesets must stay as they are, with the first numbers 1, %d, ..." % (1 + TILES))
        for x in [root] + root.findall("layer"):
            if (x.get("width"), x.get("height")) != (str(WIDTH), str(HEIGHT)):
                raise MapError("the screen must stay %d x %d tiles, not %s x %s" % (WIDTH, HEIGHT, x.get("width"), x.get("height")))
        data = root.findall("layer/data")
        if len(data) != 1 or data[0].get("encoding") != "csv":
            raise MapError("want one layer, stored as CSV")
        try:
            cells = [int(v) for v in re.sub(r"\s", "", data[0].text or "").split(",")]
        except ValueError:
            raise MapError("something in the list is no number") from None
        if len(cells) != WIDTH * HEIGHT:
            raise MapError("the screen must stay %d x %d tiles; the list has %d" % (WIDTH, HEIGHT, len(cells)))
        for i, v in enumerate(cells):
            n, at = (v & 0x1FFFFFFF) - 1, "column %d, row %d" % (i % WIDTH, i // WIDTH)
            if v & DIAGONAL or v >> 32:
                raise MapError("%s: a tile can be turned over, but not by 90 degrees" % at)
            if not 0 <= n < 8 * TILES:
                raise MapError("%s: %d is no tile (1 to %d)" % (at, v, 8 * TILES))
            if n % TILES not in have:
                raise MapError("%s: no set of tiles has tile %d" % (at, n % TILES))
            out.append(n % TILES | n // TILES << 10 | (0x4000 if v & ACROSS else 0) | (0x8000 if v & DOWN else 0))
    return out


def load_tiles(path, top):
    try:
        return mptiles.load(path, "4", top=top)
    except zlib.error:
        raise MapError("%s is cut off or damaged" % path) from None


def write_tree(t, top, look=True):
    def path(*names):
        return os.path.join(top, *names)
    for n, p in t.palettes.items():
        save_palette(path("palettes", n + ".gpl"), p, 0, n)
    for s in SHEETS:
        mptiles.save(path("tiles", s.name + ".png"), "4", t.sheets[s.name], colours(t, s.colours), shown_with(t, s))
    for s in SCREENS:
        write(path("screens", s.name + ".tmx"), show_screen(s, t.screens[s.name]))
        if look:
            for p in range(8):
                mptiles.save(path("look", "%s_%d.png" % (s.name, p)), "4", memory(t, s), colours(t, s.colours), collections.defaultdict(lambda p=p: p))
    cstables.write_tables(t.tables, top)


def read(top):
    t = Tree()

    def path(*names):
        return os.path.join(top, *names)
    t.palettes = {n: load_palette(path("palettes", n + ".gpl"), COLOUR_BYTES) for n in PALETTES}
    t.sheets = {s.name: load_tiles(path("tiles", s.name + ".png"), ROOM[s.name]) for s in SHEETS}
    for s in SCREENS:
        have = {0}
        for sheet in SHEETS:
            if sheet.name in s.sheets:
                have.update(range(sheet.first, sheet.first + len(t.sheets[sheet.name]) // 32))
        t.screens[s.name] = load_screen(path("screens", s.name + ".tmx"), have)
    t.tables = cstables.read_tables(top)
    return t


def pixels(t, screens):
    """(256, 232, pixels, colours) of screens over each other, the first in front."""
    out = bytearray(8 * WIDTH * 8 * HEIGHT)
    for s in reversed(screens):
        data = memory(t, s)
        tile = [tiles.decode_tile("4", data, at) for at in range(0, len(data), 32)]
        for k, w in enumerate(t.screens[s.name]):
            px, base = tile[w & 0x3FF], (w >> 10 & 7) * 16
            for y in range(8):
                line = px[8 * (7 - y if w & 0x8000 else y):][:8]
                at = (k // WIDTH * 8 + y) * 8 * WIDTH + k % WIDTH * 8
                for x, v in enumerate(line[::-1] if w & 0x4000 else line):
                    if v:
                        out[at + x] = v + base
    return 8 * WIDTH, 8 * HEIGHT, bytes(out), colours(t, screens[0].colours)


PICTURES = (("cards", ("cards_table",)), ("bingo", ("bingo_table", "bingo_back")), ("slot", ("slot_front", "slot_back")), ("slot_help_1", ("slot_help_front", "slot_help_1")),
            ("slot_help_2", ("slot_help_front", "slot_help_2")), ("autoslot", ("autoslot_front", "autoslot_back")))


def render(t, out):
    os.makedirs(out, exist_ok=True)
    by_name = {s.name: s for s in SCREENS}
    for name, parts in PICTURES:
        png.write(os.path.join(out, name + ".png"), *pixels(t, [by_name[p] for p in parts]))
    return len(PICTURES)
