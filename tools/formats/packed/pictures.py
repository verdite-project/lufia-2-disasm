"""The packed blocks that are pictures, as indexed PNG files (docs/formats/packing.md).

    enemy       one byte: number of palettes; the palettes, 16 colours each; the tiles, in cells of 16 x 16 pixels, row by row.
                All of it is in the PNG: its palette is the palettes one behind the other, its size the number of cells.
    capsule     48 x 48 pixels in the same cells. The palette lies elsewhere in the ROM; the one in the PNG is for the eye only.
    tiles       tiles, 16 in a row, in grey: which palette a tile gets is decided by the tile map that shows it.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.append(os.path.dirname(HERE))

import packing as P                             # noqa: E402
from snesdis.c816 import to_off                 # noqa: E402
from snesdis.codec import palette, png, tiles   # noqa: E402

FIRST_ENEMY, FIRST_CAPSULE = 439, 404
SIZES = to_off(0x97CA64)                        # two bytes for each picture of an enemy: columns and rows of tiles, bits 0-4
CAPSULE_PALETTES = to_off(0x97D258)             # 32 bytes for each picture of a capsule monster
CAPSULE_CELLS = (3, 3)
TILE, CELL, PALETTE = 32, 128, 32
FORMATS = {"tiles, 4 bpp": "4", "tiles, 2 bpp": "2"}


class PictureError(Exception):
    pass


def kind(i):
    """"enemy", "capsule", "tiles", or None for a block that is no picture."""
    name = P.CLASS[i]
    if name in FORMATS:
        return "tiles"
    return {"picture of an enemy": "enemy", "picture of a capsule monster": "capsule"}.get(name)


def enemy_cells(rom, i):
    at = SIZES + 2 * (i - FIRST_ENEMY)
    return ((rom[at] & 31) + 1) // 2, ((rom[at + 1] & 31) + 1) // 2


def write(path, i, data, rom):
    what = kind(i)
    if what == "enemy":
        start = 1 + PALETTE * data[0]
        columns, rows = enemy_cells(rom, i)
        if len(data) != start + CELL * columns * rows:
            raise PictureError("block %d does not have the size of its picture" % i)
        tiles.write_png(path, "4", data[start:], 2 * columns, palette.rgb888(data[1:start]), 2)
    elif what == "capsule":
        at = CAPSULE_PALETTES + PALETTE * (i - FIRST_CAPSULE)
        tiles.write_png(path, "4", data, 2 * CAPSULE_CELLS[0], palette.rgb888(rom[at:at + PALETTE]), 2)
    else:
        tiles.write_png(path, FORMATS[P.CLASS[i]], data)


def read(path, i, original, rom):
    """The block from its PNG. `original`: the block of the ROM, which gives the number of tiles of a sheet."""
    what = kind(i)
    try:
        width, height, pixels, colours, _ = png.read(path)
        if what == "tiles":
            form = FORMATS[P.CLASS[i]]
            count = len(original) // tiles.TILE_BYTES[form]
            shape = (8 * min(16, count), 8 * -(-count // 16))
            if (width, height) != shape:
                raise ValueError("the sheet must stay %d x %d pixels" % shape)
            return tiles.from_sheet(form, width, height, pixels, count)
        cells = CAPSULE_CELLS if what == "capsule" else enemy_cells(rom, i)
        if (width, height) != (16 * cells[0], 16 * cells[1]):
            raise ValueError("the picture must stay %d x %d pixels" % (16 * cells[0], 16 * cells[1]))
        data = tiles.from_sheet("4", width, height, pixels, 4 * cells[0] * cells[1], 2)
        if what == "capsule":
            return data
        if len(colours) not in (16, 32, 48, 64):
            raise ValueError("the palette must have 16, 32, 48 or 64 colours, not %d" % len(colours))
        words = b"".join((r >> 3 | g >> 3 << 5 | b >> 3 << 10).to_bytes(2, "little") for r, g, b in colours)
        return bytes((len(colours) // 16,)) + words + data
    except ValueError as e:
        raise PictureError("%s: %s" % (path, e))
