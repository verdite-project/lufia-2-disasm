"""The packed blocks that a map is made of, taken apart and put together (docs/map.md).

A map: number of layers; five bytes for TM, TS, CGWSEL, CGADSUB and COLDATA; then for each layer a word for the way it moves, its width, its height and
its cells, a word each: metatile in bits 0-9, walls in 10-11, room in 12-13, height in 14-15.

A set of metatiles: `MC`, their number, the offset of the kinds, two bytes 0, a file name of eight bytes; four tile words for each metatile
(upper left, lower left, upper right, lower right); a byte for each, its kind; the two sets for a further layer end without them.
"""
from snesdis import profile
from snesdis.c816 import to_off
import packing as P

FIRST_MAP, MAPS = 2, 240                # maps 0 and 1 are the world
MAP_BLOCK, FURTHER_MAP, FLOOR_MAP = 0x3F, 0x162, 361
META_BLOCK, FURTHER_META = 0x130, 0x166
TILE_BLOCK, ANIMATED_TILES, FURTHER_TILES = 0x14B, 0x15F, 0x164
CELL, WALLS, ROOMS, HEIGHTS = 0x3FF, 10, 12, 14
REGISTERS = ("TM", "TS", "CGWSEL", "CGADSUB", "COLDATA")
META_HEAD = 16
ROOM_7F, MAX_CELLS = 0xC000, 0x4000      # what the blocks of a map may take of bank $7F; bytes of attributeMap


class MapError(Exception):
    pass


def word(b, p):
    return b[p] | b[p + 1] << 8


def words(values):
    return b"".join(v.to_bytes(2, "little") for v in values)


class Layer:
    def __init__(self, mode, width, height, cells):
        self.mode, self.width, self.height, self.cells = mode, width, height, cells


class Map:
    def __init__(self, registers, layers):
        self.registers, self.layers = registers, layers

    @classmethod
    def decode(cls, b):
        at, layers = 6, []
        for _ in range(b[0]):
            width, height = b[at + 2], b[at + 3]
            end = at + 4 + 2 * width * height
            layers.append(Layer(word(b, at), width, height, [word(b, p) for p in range(at + 4, end, 2)]))
            at = end
        if at != len(b):
            raise MapError("%d bytes behind the last layer" % (len(b) - at))
        return cls(bytes(b[1:6]), layers)

    def encode(self):
        out = bytearray([len(self.layers)]) + self.registers
        for layer in self.layers:
            out += words([layer.mode]) + bytes((layer.width, layer.height)) + words(layer.cells)
        return bytes(out)


class Metatiles:
    """tiles: four words for each, in the order of the block; kinds: a byte for each, or None."""

    def __init__(self, name, tiles, kinds):
        self.name, self.tiles, self.kinds = name, tiles, kinds

    @classmethod
    def decode(cls, b):
        n, kinds = word(b, 2), word(b, 4)
        end = META_HEAD + 8 * n
        if b[:2] != b"MC" or word(b, 6) or kinds != end or len(b) not in (end, end + n):
            raise MapError("a set of metatiles with an unknown head")
        return cls(bytes(b[8:16]), [tuple(word(b, META_HEAD + 8 * i + 2 * k) for k in range(4)) for i in range(n)], bytes(b[end:]) if len(b) > end else None)

    def encode(self):
        end = META_HEAD + 8 * len(self.tiles)
        return (b"MC" + words((len(self.tiles), end, 0)) + self.name + b"".join(words(t) for t in self.tiles)
                + (self.kinds or b""))


# ---- names of the blocks: the file of each in assets/maps/ ------------------------------------------------------------------------------------------
def block_names():
    """{number of the block: (folder, name)}."""
    out = {MAP_BLOCK + m: ("map", "%02X" % m) for m in range(FIRST_MAP, FIRST_MAP + MAPS)}
    out.update({FURTHER_MAP + n: ("map", "further_%d" % n) for n in (1, 2)})
    out.update({FLOOR_MAP + n: ("map", "floor_%d" % (n + 1)) for n in range(3)})
    out.update({META_BLOCK + n: ("metatiles", "%02d" % n) for n in range(1, 28)})
    out.update({FURTHER_META + n: ("metatiles", "further_%d" % n) for n in (1, 2)})
    out.update({TILE_BLOCK + n: ("tiles", "%02d" % n) for n in range(1, 21)})
    out.update({ANIMATED_TILES + n: ("tiles", "animated_%d" % n) for n in (1, 2, 3)})
    out.update({FURTHER_TILES + n: ("tiles", "further_%d" % n) for n in (1, 2)})
    return out


BLOCKS = block_names()
NUMBERS = {v: k for k, v in BLOCKS.items()}


def rom_blocks(rom=None):
    archive = P.Archive(rom or profile.current().read_rom())
    return {i: archive.block(i) for i in BLOCKS}


# ---- plain tables -----------------------------------------------------------------------------------------------------------------------------------
TABLES = (("metatiles", 0xCFF730, "MapMetatiles", 27), ("tiles", 0xCFF820, "MapTiles", 20), ("pair", 0xCFF910, "MapPairIndex", 5),
          ("palette", 0xCFFA0A, "MapPalette", 87), ("colours", 0xCFFBA8, "MapPaletteAnimation", 18))       # name, address, label, largest number
PAIRS, PAIR_COUNT = 0xCFFA00, 5
PAIR_PARTS = (("layer", 0, 2), ("animated", 4, 3), ("metatiles", 8, 2), ("tiles", 12, 2))       # name, lowest bit, largest number
PALETTES, PALETTE_COUNT, PALETTE_END = 0xCFFAFA, 87, 0x9C0000
ANIMATIONS, ANIMATION_COUNT, ANIMATION_END = 0xCFFC98, 18, 0xA196F2
RECORDS, RECORD_COUNT = 0xCFFCBC, 242
CHESTS, CHESTS_END = 0x91B8B5, 0x91BDA8


def rom_table(rom, at, n=MAPS):
    return bytes(rom[to_off(at):to_off(at) + n])


def rom_starts(rom, table, count, bank, end):
    """[(address, length)] of things that lie one behind the other, by a table of words."""
    starts = [bank << 16 | word(rom, to_off(table) + 2 * i) for i in range(count)] + [end]
    return [(a, b - a) for a, b in zip(starts, starts[1:])]


def rom_records(rom):
    """[(address, length)] of the records of the maps."""
    out = []
    for m in range(RECORD_COUNT):
        at = int.from_bytes(rom[to_off(RECORDS) + 3 * m:to_off(RECORDS) + 3 * m + 3], "little")
        out.append((at, word(rom, to_off(at))))
    return out
