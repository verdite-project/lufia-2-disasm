"""The tree assets/maps/ (it holds the game's content and is not tracked), from the ROM and back (docs/map.md):

    map/02.tmx ...          the maps (TMX, for the editor Tiled); further_N, floor_N
    metatiles/01.txt ...    sets of metatiles; further_N
    tiles/01.png ...        tile sets in their colours; further_N, animated_N with animated.txt
    palettes/01.gpl ...     palettes; changes.txt: colours that change
    records/00.txt ...      exits, doors, places and so on of each map
    maps.txt                which of them each map uses
    chests.txt              treasure chests
    look/                   pictures for Tiled, made from the rest. Nothing reads them back
"""
import os

import mpblocks as B
import mpmap
import mpmeta
import mprecord
import mptiles
from mpblocks import MapError
from mptext import At
from snesdis import profile
from snesdis.c816 import to_off


SHORT_MAP = 0xF1                        # the original's map $F1 uses metatiles 761 to 780, and its set has 719


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "maps")


class Tree:
    """Everything decoded. blocks: {(folder, name): Map, Metatiles or bytes of tiles}."""

    def __init__(self):
        self.blocks, self.steps, self.tables, self.pairs = {}, {}, {}, []
        self.palettes, self.changes, self.records, self.chests = [], [], [], b""

    def pair(self, m):
        """{part: number} of the pair of a map; all 0 without one."""
        p = self.tables["pair"][m - B.FIRST_MAP]
        w = self.pairs[p - 1] if p else 0
        return {name: w >> bit & 15 for name, bit, _ in B.PAIR_PARTS}

    def of(self, m, what):
        return self.tables[what][m - B.FIRST_MAP]

    def first_colour(self, palette):
        """Number of the first colour of a palette: 16 for the maps with a further layer that has its own tiles, else 24."""
        for i, p in enumerate(self.tables["palette"]):
            if p == palette and self.pair(i + B.FIRST_MAP)["tiles"]:
                return 16
        return 24

    def colours(self, palette):
        """The 128 colours of the backgrounds as words; those of the windows in front are 0. A palette that ends early goes on in the next one, as in the game."""
        first = self.first_colour(palette)
        data = b"".join(self.palettes[palette - 1:])[:256 - 2 * first]
        return [0] * first + [B.word(data, i) for i in range(0, len(data), 2)] + [0] * (128 - first - len(data) // 2)


def palette_ranges(rom):
    return B.rom_starts(rom, B.PALETTES, B.PALETTE_COUNT, 0x9B, B.PALETTE_END)


def change_ranges(rom):
    return B.rom_starts(rom, B.ANIMATIONS, B.ANIMATION_COUNT, 0xA1, B.ANIMATION_END)


def cut(rom, at, n):
    return bytes(rom[to_off(at):to_off(at) + n])


def from_rom(rom):
    t = Tree()
    for i, b in B.rom_blocks(rom).items():
        folder, name = B.BLOCKS[i]
        if folder == "map":
            b = B.Map.decode(b)
        elif folder == "metatiles":
            b = B.Metatiles.decode(b)
        elif name.startswith("animated"):
            t.steps[int(name[-1])], b = mptiles.split_animated(b)
        t.blocks[folder, name] = b
    t.tables = {name: B.rom_table(rom, at) for name, at, _label, _top in B.TABLES}
    pairs = B.rom_table(rom, B.PAIRS, 2 * B.PAIR_COUNT)
    t.pairs = [B.word(pairs, 2 * i) for i in range(B.PAIR_COUNT)]
    t.palettes = [cut(rom, *r) for r in palette_ranges(rom)]
    t.changes = [mpmeta.decode_change(cut(rom, *r)) for r in change_ranges(rom)]
    t.records = [cut(rom, *r) for r in B.rom_records(rom)]
    t.chests = cut(rom, B.CHESTS, B.CHESTS_END - B.CHESTS)
    return t


def tile_users(t, what, number):
    """(maps, sets of metatiles) that show tile set `number`."""
    if what == "tiles":
        maps = [m for m in range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS) if t.of(m, "tiles") == number]
        return maps, [t.blocks["metatiles", "%02d" % s] for s in sorted({t.of(m, "metatiles") for m in maps})]
    maps = [m for m in range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS) if t.pair(m)["tiles" if what == "further" else what] == number]
    if what == "animated":
        return maps, [t.blocks["metatiles", "%02d" % s] for s in sorted({t.of(m, "metatiles") for m in maps})]
    return maps, [t.blocks["metatiles", "further_%d" % s] for s in sorted({t.pair(m)["metatiles"] for m in maps})]


def rgb(words):
    return [((w & 31) << 3 | (w & 31) >> 2, (w >> 5 & 31) << 3 | (w >> 5 & 31) >> 2, (w >> 10 & 31) << 3 | (w >> 10 & 31) >> 2) for w in words]


def png_colours(t, maps):
    words = t.colours(t.of(maps[0], "palette")) if maps else [0] * 128
    return rgb(words) + [(64, 64, 64)] * 127 + [(255, 0, 255)]


def write(t, top, look=True):
    def path(*names):
        return os.path.join(top, *names)

    for (folder, name), b in t.blocks.items():
        if folder == "map":
            mpmap.save(path("map", name + ".tmx"), b, name)
        elif folder == "metatiles":
            mpmeta.save_set(path("metatiles", name + ".txt"), b)
        elif name.startswith("animated"):
            maps, sets = tile_users(t, "animated", int(name[-1]))
            rows = mptiles.used_palettes(sets)
            count = len(b) // 32
            mptiles.save(path("tiles", name + ".png"), "4", b, png_colours(t, maps), {i: rows.get(i % mptiles.MOVING + 1, 2) for i in range(count)}, mptiles.MOVING)
        else:
            maps, sets = tile_users(t, "tiles", int(name)) if name[0] != "f" else tile_users(t, "further", int(name[-1]))
            mptiles.save(path("tiles", name + ".png"), mptiles.form_of(name), b, png_colours(t, maps), mptiles.used_palettes(sets))
    mptiles.save_steps(path("tiles", "animated.txt"), t.steps)
    mpmeta.save_maps(path("maps.txt"), t.tables, t.pairs)
    for i, p in enumerate(t.palettes, 1):
        mpmeta.save_palette(path("palettes", "%02d.gpl" % i), p, t.first_colour(i), "%d" % i)
    mpmeta.save_changes(path("palettes", "changes.txt"), t.changes)
    from mptext import write as write_text
    for m, r in enumerate(t.records):
        write_text(path("records", "%02X.txt" % m), mprecord.show(mprecord.decode(r), m))
    mprecord.save_chests(path("chests.txt"), *mprecord.decode_chests(t.chests))
    if look:
        import mprender
        mprender.sheets(t, path("look"))


def read(top, rom, cache=None):
    """The tree of the files. The ROM says how long a palette is; nothing else is taken from it. cache: a dict that keeps what files gave, for reading a
    tree again and again."""
    t = Tree()

    def path(*names):
        return os.path.join(top, *names)

    def get(function, file, *args, **options):
        if cache is None or not os.path.exists(file):
            return function(file, *args, **options)
        with open(file, "rb") as f:
            key = (file, f.read())
        if key not in cache:
            cache[key] = function(file, *args, **options)
        return cache[key]

    t.steps = get(mptiles.load_steps, path("tiles", "animated.txt"))
    for (folder, name) in B.NUMBERS:
        if folder == "map":
            b = get(mpmap.load, path("map", name + ".tmx"), name)
        elif folder == "metatiles":
            b = get(mpmeta.load_set, path("metatiles", name + ".txt"))
        elif name.startswith("animated"):
            p, n = path("tiles", name + ".png"), int(name[-1])
            b = get(mptiles.load, p, "4", mptiles.MOVING)
            with At(path("tiles", "animated.txt")):
                if n not in t.steps:
                    raise MapError("the line of %s is missing" % name)
                if max(s[0] for s in t.steps[n]) * mptiles.PICTURE >= len(b):
                    raise MapError("%s has no picture %d" % (name, max(s[0] for s in t.steps[n])))
        else:
            b = get(mptiles.load, path("tiles", name + ".png"), mptiles.form_of(name), top=256 if name[0] == "f" else mptiles.MAX_TILES)
        t.blocks[folder, name] = b
    t.tables, t.pairs = get(mpmeta.load_maps, path("maps.txt"))
    t.palettes = [get(mpmeta.load_palette, path("palettes", "%02d.gpl" % i), n) for i, (_at, n) in enumerate(palette_ranges(rom), 1)]
    t.changes = get(mpmeta.load_changes, path("palettes", "changes.txt"))
    t.records = [get(mprecord.load, path("records", "%02X.txt" % m)) for m in range(B.RECORD_COUNT)]
    t.chests = get(mprecord.load_chests, path("chests.txt"))
    for folder, kind in (("map", ".tmx"), ("metatiles", ".txt"), ("tiles", ".png"), ("palettes", ".gpl"), ("records", ".txt")):
        known = {n for f, n in B.NUMBERS if f == folder} | {"palettes": {"%02d" % i for i in range(1, B.PALETTE_COUNT + 1)}, "records": {"%02X" % m for m in range(B.RECORD_COUNT)}}.get(folder, set())
        for f in os.listdir(path(folder)):
            if f.endswith(kind) and f[:-len(kind)] not in known:
                raise MapError("%s: no map of the game asks for this file" % path(folder, f))
    check(t, top)
    return t


def blocks(t):
    """{number of the packed block: bytes}."""
    out = {}
    for (folder, name), b in t.blocks.items():
        if folder != "tiles":
            b = b.encode()
        elif name.startswith("animated"):
            b = mptiles.join_animated(t.steps[int(name[-1])], b)
        out[B.NUMBERS[folder, name]] = b
    return out


def ranges(t, rom):
    """[(address, length in the ROM, name of the file, label, bytes)] of what lies in the plain banks."""
    out = [(at, B.MAPS, label, label, t.tables[name]) for name, at, label, _top in B.TABLES]
    out.append((B.PAIRS, 2 * B.PAIR_COUNT, "MapPairs", "MapPairs", B.words(t.pairs)))
    out += [(at, n, "Palette_%02d" % i, "Palette_%02d" % i, p) for i, ((at, n), p) in enumerate(zip(palette_ranges(rom), t.palettes), 1)]
    out += [(at, n, "PaletteAnimation_%02d" % i, "PaletteAnimation_%02d" % i, mpmeta.encode_change(c)) for i, ((at, n), c) in enumerate(zip(change_ranges(rom), t.changes), 1)]
    out += [(at, n, "Record_%02X" % m, "Record_%02X" % m, r) for m, ((at, n), r) in enumerate(zip(B.rom_records(rom), t.records))]
    out.append((B.CHESTS, B.CHESTS_END - B.CHESTS, "ChestLists", "ChestLists", t.chests))
    return sorted(out)


def check(t, top):
    """What no single file can tell: every cell has its metatile, every metatile its tiles, and the blocks of a map have room."""
    sizes = {k: len(b.encode()) for k, b in t.blocks.items() if k[0] != "tiles"}
    cells = {k: [c & B.CELL for x in b.layers for c in x.cells] for k, b in t.blocks.items() if k[0] == "map"}
    for m in range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS):
        name, pair = "%02X" % m, t.pair(m)
        used = [("map", name), ("metatiles", "%02d" % t.of(m, "metatiles"))]
        if pair["layer"]:
            used += [("map", "further_%d" % pair["layer"]), ("metatiles", "further_%d" % pair["metatiles"])]
        room = sum(sizes[u] for u in used)
        with At(os.path.join(top, "map", name + ".tmx")):
            if room > B.ROOM_7F:
                raise MapError("the map and its metatiles take %d bytes; the game has room for %d" % (room, B.ROOM_7F))
            for (a, b) in zip(used[::2], used[1::2]):
                have, want = len(t.blocks[b].tiles), max(cells[a])
                if want >= have and m != SHORT_MAP:
                    raise MapError("metatile %d is used%s; %s.txt has %d" % (want, "" if a[1] == name else " by " + a[1], "/".join(b), have))
