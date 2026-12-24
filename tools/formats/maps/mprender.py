"""Pictures of the maps, drawn from a tree as the game draws them (docs/map.md): the sheets of metatiles for Tiled, and every map as a PNG to look at.

The picture has the backgrounds of mode 1 in their order (front to back: BG3, then BG1 and BG2 with priority, BG1, BG2 without), with the sum of the main and the
sub screen as the map's registers ask for it. Persons are not in it, nor what programs change: closed doors, hidden rooms. All layers begin at the upper left corner.
"""
import os

import mpblocks as B
from snesdis.codec import png, tiles

ORDER = ((2, 1), (0, 1), (1, 1), (0, 0), (1, 0), (2, 0))        # background, priority; front to back
SHEET = 32
MARK = [(0, 0, 0), (255, 60, 60), (60, 160, 255), (255, 220, 0), (60, 220, 90)]


def tile_pixels(form, data, with_moving=None):
    """Values of the tiles, 64 each. with_moving: tiles that are put over tiles 1 to 15 (the first picture of the moving ones)."""
    size = tiles.TILE_BYTES[form]
    out = [tiles.decode_tile(form, data, i) for i in range(0, len(data), size)]
    if with_moving:
        first = [tiles.decode_tile(form, with_moving, 32 * i) for i in range(15)]
        out[1:16] = first
    return out


class Painter:
    """Draws metatiles of one set with one set of tiles. A pixel is the number of its colour (0: clear) or that + 128 with priority."""

    def __init__(self, metatiles, pixels, step):
        self.metatiles, self.pixels, self.step, self.cache = metatiles, pixels, step, {}

    def tile(self, w):
        n = w & 0x3FF
        p = self.pixels[n] if n < len(self.pixels) else bytes(64)
        rows = [p[i:i + 8] for i in range(0, 64, 8)]
        if w & 0x8000:
            rows.reverse()
        if w & 0x4000:
            rows = [r[::-1] for r in rows]
        base = (w >> 10 & 7) * self.step + (128 if w & 0x2000 else 0)
        return [bytes(v and v + base for v in r) for r in rows]

    def cell(self, n):
        """16 rows of 16 pixels."""
        if n not in self.cache:
            t = [self.tile(w) for w in self.metatiles.tiles[n]] if n < len(self.metatiles.tiles) else [[bytes(8)] * 8] * 4
            self.cache[n] = [a + b for a, b in zip(t[0], t[2])] + [a + b for a, b in zip(t[1], t[3])]
        return self.cache[n]


class Scene:
    """What a map draws with: painters and cells for BG1 to BG3."""

    def __init__(self, t, m, maps=None):
        pair = t.pair(m)
        moving = t.blocks["tiles", "animated_%d" % pair["animated"]] if pair["animated"] else None
        near = Painter(t.blocks["metatiles", "%02d" % t.of(m, "metatiles")], tile_pixels("4", t.blocks["tiles", "%02d" % t.of(m, "tiles")], moving), 16)
        self.map = (maps or t.blocks)["map", "%02X" % m]
        self.words = t.colours(t.of(m, "palette"))
        back, main = self.map.layers[:2]
        self.painters, self.layers = {0: near, 1: near}, {0: main, 1: back}
        if pair["layer"]:
            self.painters[2] = Painter(t.blocks["metatiles", "further_%d" % pair["metatiles"]], tile_pixels("2", t.blocks["tiles", "further_%d" % pair["tiles"]]), 4)
            self.layers[2] = t.blocks["map", "further_%d" % pair["layer"]].layers[0]
        r = self.map.registers
        self.main, self.sub, self.window, self.math, self.fixed = r if r[0] else (0x1F, 0, 0, 0, 0xE0)

    def screen(self, mask, found, clear):
        """The front pixels of the backgrounds in mask. found: {background: 256 values}. Returns [(number of the colour, background or 5)]."""
        out = [clear] * 256
        for bg, prio in reversed(ORDER):
            if mask >> bg & 1 and bg in found:
                for i, v in enumerate(found[bg]):
                    if v and v >> 7 == prio:
                        out[i] = (v & 127, bg)
        return out

    def words_of(self, found):
        """256 colours (words) of a square of 16 x 16 pixels from the values of each background there."""
        words, fixed = self.words, fixed_colour(self.fixed)
        main = self.screen(self.main, found, (0, 5))
        if not self.math & 0x3F:
            return [words[c] for c, _bg in main]
        sub = self.screen(self.sub, found, None) if self.window & 2 else [None] * 256
        out = []
        for (c, bg), other in zip(main, sub):
            w = words[c]
            if self.math >> bg & 1:
                clear = other is None
                w = add(w, fixed if clear else words[other[0]], self.math & 0x80, self.math & 0x40 and not (clear and self.window & 2))
            out.append(w)
        return out


def fixed_colour(v):
    return (v & 31 if v & 0x20 else 0) | (v & 31 if v & 0x40 else 0) << 5 | (v & 31 if v & 0x80 else 0) << 10


def add(a, b, minus, half):
    out = 0
    for shift in (0, 5, 10):
        x, y = a >> shift & 31, b >> shift & 31
        v = max(x - y, 0) if minus else x + y
        out |= min(v >> 1 if half else v, 31) << shift
    return out


def rgb(w):
    return bytes(((w & 31) << 3 | (w & 31) >> 2, (w >> 5 & 31) << 3 | (w >> 5 & 31) >> 2, (w >> 10 & 31) << 3 | (w >> 10 & 31) >> 2))


def picture(t, m):
    """(width, height, RGB bytes) of a map."""
    s = Scene(t, m)
    main = s.layers[0]
    cache, out = {}, bytearray()
    for y in range(main.height):
        row = []
        for x in range(main.width):
            key = tuple(layer.cells[y % layer.height * layer.width + x % layer.width] & B.CELL for _bg, layer in sorted(s.layers.items()))
            if key not in cache:
                found = {bg: b"".join(s.painters[bg].cell(n)) for bg, n in zip(sorted(s.layers), key)}
                pixels = b"".join(map(rgb, s.words_of(found)))
                cache[key] = [pixels[i:i + 48] for i in range(0, 768, 48)]
            row.append(cache[key])
        for line in range(16):
            out += b"".join(c[line] for c in row)
    return 16 * main.width, 16 * main.height, bytes(out)


def sheet(painter, words):
    """The metatiles of a set, 32 in a row, with the colours of a map."""
    n = len(painter.metatiles.tiles)
    pixels = []
    for y in range(0, 1024, SHEET):
        cells = [painter.cell(i) if i < n else [bytes(16)] * 16 for i in range(y, y + SHEET)]
        for line in range(16):
            pixels.append(b"".join(c[line] for c in cells))
    return b"".join(pixels).translate(bytes(i & 127 for i in range(256))), [tuple(rgb(w)) for w in words]


def sheets(t, folder):
    """The pictures the TMX files name: a sheet for each map, and the marks."""
    os.makedirs(folder, exist_ok=True)
    seen = {}
    for m in range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS):
        s, pair = Scene(t, m), t.pair(m)
        key = (t.of(m, "metatiles"), t.of(m, "tiles"), t.of(m, "palette"), pair["animated"], pair["tiles"])
        if key not in seen:
            seen[key] = sheet(s.painters[0], s.words)
        write_png(os.path.join(folder, "%02X.png" % m), 512, 512, *seen[key])
        if pair["layer"]:
            write_png(os.path.join(folder, "further_%d.png" % pair["layer"]), 512, 512, *sheet(s.painters[2], s.words))
    for n in range(3):          # the sets that floors are put together with: 83:9F49
        first = next(m for m in range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS) if t.of(m, "metatiles") == t.of(m, "tiles") == (11, 9, 4)[n])
        write_png(os.path.join(folder, "floor_%d.png" % (n + 1)), 512, 512, *sheet(Scene(t, first).painters[0], Scene(t, first).words))
    marks(folder)


def marks(folder):
    def mark(test, colour):
        return [[colour if test(x, y) else 0 for x in range(16)] for y in range(16)]
    top, left = (lambda x, y: y < 3), (lambda x, y: x < 3)
    both = mark(lambda x, y: top(x, y) or left(x, y), 1)
    boxes = [mark(lambda x, y, n=n: n <= x < 15 - n and n <= y < 15 - n and (x + y) % 2 == 0, n + 1) for n in (1, 2, 3)]
    for name, three in (("walls", [mark(top, 1), mark(left, 1), both]), ("rooms", boxes), ("heights", boxes)):
        pixels = b"".join(bytes(sum((t[y] for t in three), [])) for y in range(16))
        write_png(os.path.join(folder, name + ".png"), 48, 16, pixels, MARK)


def write_png(path, width, height, pixels, colours):
    png.write(path, width, height, pixels, colours)


def write_rgb(path, width, height, data):
    """A PNG without a palette: a sum of two screens can have more than 256 colours."""
    import struct
    import zlib

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\0" + data[y:y + 3 * width] for y in range(0, len(data), 3 * width))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
