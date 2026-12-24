"""The looks of persons and effects: which picture, which shape, which palette, and the pictures themselves; with them all other pictures that
lie in the ROM in the same form.

A picture is a row of frames of 4-bit tiles, not packed. The tiles of a frame come as the video memory takes them: the upper halves of all its
squares of 16 pixels, then the lower halves; the squares go from left to right, then down (docs/formats/sprites.md).
"""
import os

from actortext import TextError, lines, number, pairs, write
from snesdis.c816 import to_off
from snesdis.codec import png, tiles

SHAPES = {"16x16": (0, 1, 1), "16x32": (1, 1, 2), "32x16": (2, 2, 1), "32x32": (3, 2, 2)}      # number, squares across and down
SHAPE_NAMES = {v[0]: k for k, v in SHAPES.items()}
KINDS = ("still", "two", "six")         # how the frames are used: FrameTables
FRAMES = (1, 2, 6)
SQUARE = 0x80
TABLE, COUNT, FIRST, RECORDS, SIZE = 0xCFF000, 251, 0xCFF1F6, 243, 5
MONSTERS, MONSTERS_END, FIRST_MONSTER = 0xCFF6B5, 0xCFF730, 0x80
EFFECTS, EFFECT_COUNT = 0x83F388, 30
PALETTES = 0xA6BF00
# Pictures that only effects have: number of an effect picture and how many frames lie there
EFFECT_FRAMES = {1: 6, 2: 5, 3: 2, 4: 6, 5: 6, 6: 8, 7: 16, 8: 3, 9: 5, 10: 1, 11: 5, 13: 3, 14: 1, 15: 3, 16: 6, 17: 3, 18: 4, 19: 6, 20: 1, 21: 3, 23: 8, 24: 6, 28: 5}
# Pictures of looks that go on behind the frames their kind names: an effect shows them, or things lie there one after the other
MORE = {0x99FA6C: 10, 0x9FAB00: 2, 0x9FAC00: 4, 0x9FAE00: 3, 0x9FAF80: 9, 0x9FB400: 11, 0x9FB980: 2}
# Pictures of squares of 32 pixels that no look and no effect names: name, address, frames, address of a palette to show them with.
# The heroes in fights and menus (table Hero_Pictures), frames of the world map's sprites (table SpriteFrames), and a monster that nothing shows
OTHERS = (("hero_0", 0x9DE000, 12, 0x97CCF8), ("hero_1", 0x99DE6C, 14, 0x97CCF8), ("hero_2", 0x9F9500, 10, 0x97CD18), ("hero_3", 0x9E8000, 12, 0x97CCF8),
          ("hero_4", 0x9E9800, 12, 0x97CCF8), ("hero_5", 0x9CB400, 13, 0x97CCF8), ("hero_6", 0x9CCE00, 13, 0x97CCF8),
          ("world_ships", 0x9CA400, 4, 0xA6BF00), ("world_town", 0x9CAC00, 4, 0xA6BF00), ("world_island", 0xA1A0F2, 4, 0xA6BF00),
          ("unused_2", 0xCFE300, 6, 0xA6BF00))
# Squares of 16 pixels: the signs of the choice in a fight, and small frames behind the picture of effect 3 that nothing reads
SMALL = (("menu_signs", 0x97D6B8, 12, 0x97CD38), ("unused_1", 0xA18100, 21, 0xA6BF00))


def far(b, i):
    return b[i] | b[i + 1] << 8 | b[i + 2] << 16


def take(rom, a, n):
    return rom[to_off(a):to_off(a) + n]


class Sheet:
    def __init__(self, name, at, shape, frames, palette):
        self.name, self.at, self.shape, self.frames, self.palette = name, at, shape, frames, palette
        _n, self.across, self.down = SHAPES[SHAPE_NAMES[shape]]
        self.step = SQUARE * self.across * self.down

    @property
    def end(self):
        return self.at + self.frames * self.step


def sheets(rom):
    """The pictures of the ROM, in its order."""
    out = {}
    table = take(rom, TABLE, 2 * COUNT)
    for look in range(COUNT):
        r = take(rom, 0xCF0000 | table[2 * look] | table[2 * look + 1] << 8, SIZE)
        at = far(r, 2)
        frames = max(FRAMES[r[0] >> 3 & 3], MORE.get(at, 0))
        if at not in out:
            out[at] = Sheet("look_%02X" % look, at, r[0] & 7, frames, r[1])
        out[at].frames = max(out[at].frames, frames)
    effects = take(rom, EFFECTS, 4 * EFFECT_COUNT)
    for i in range(EFFECT_COUNT):
        at, form = far(effects, 4 * i), effects[4 * i + 3]
        if at not in out:
            out[at] = Sheet("effect_%02d" % i, at, form >> 4, EFFECT_FRAMES[i], form & 15)
    for some, shape in ((OTHERS, 3), (SMALL, 0)):
        for name, at, frames, palette in some:
            out[at] = Sheet(name, at, shape, frames, palette)
    out = sorted(out.values(), key=lambda s: s.at)
    for s, t in zip(out, out[1:]):                              # the frames of a figure may go on in the next picture
        if s.end > t.at:
            s.frames = (t.at - s.at) // s.step
    return out


def words(b):
    return [b[i] | b[i + 1] << 8 for i in range(0, len(b), 2)]


def colour(w):
    return tuple((v << 3 | v >> 2) for v in (w & 31, w >> 5 & 31, w >> 10 & 31))


def palettes(rom):
    w = words(take(rom, PALETTES, 256))
    return [w[i:i + 16] for i in range(0, 128, 16)]


def palette_of(rom, s, colours):
    """The 16 colours a picture is shown with. s.palette: a number of the eight, or an address."""
    return colours[s.palette] if s.palette < 8 else words(take(rom, s.palette, 32))


def order(s):
    """[(x, y)] of the tiles of a frame, in eighths, as they lie in the ROM."""
    squares = [(2 * x, 2 * y) for y in range(s.down) for x in range(s.across)]
    return [(x + k, y + half) for half in (0, 1) for x, y in squares for k in (0, 1)]


def draw(s, data):
    """(width, height, pixels) of a picture: its frames side by side."""
    width, height = 16 * s.across * s.frames, 16 * s.down
    out = bytearray(width * height)
    for n in range(s.frames):
        for i, (tx, ty) in enumerate(order(s)):
            pix = tiles.decode_tile("4", data, n * s.step + 32 * i)
            for y in range(8):
                at = (8 * ty + y) * width + 16 * s.across * n + 8 * tx
                out[at:at + 8] = pix[8 * y:8 * y + 8]
    return width, height, bytes(out)


def undraw(s, path):
    """The bytes of a picture from its file. It may have more or fewer frames than the original."""
    name = os.path.basename(path)
    if not os.path.isfile(path):
        raise TextError("%s: the file is missing" % name)
    try:
        width, height, pixels, _palette, _text = png.read(path)
    except (ValueError, IndexError, TypeError, OSError) as e:
        raise TextError("%s: %s" % (name, str(e).replace(path, "").lstrip(": ") or "not a PNG file")) from None
    if height != 16 * s.down or width % (16 * s.across) or not width:
        raise TextError("%s: %d x %d pixels; frames of %d x %d side by side are wanted" % (name, width, height, 16 * s.across, 16 * s.down))
    if max(pixels) > 15:
        i = next(i for i, v in enumerate(pixels) if v > 15)
        raise TextError("%s: colour %d at %d, %d; a picture has the 16 colours 0 to 15" % (name, pixels[i], i % width, i // width))
    out = bytearray()
    for n in range(width // (16 * s.across)):
        for tx, ty in order(s):
            pix = bytearray()
            for y in range(8):
                at = (8 * ty + y) * width + 16 * s.across * n + 8 * tx
                pix += pixels[at:at + 8]
            out += tiles.encode_tile("4", bytes(pix))
    return bytes(out)


# ---- the tables as text

LOOK_NAMES = ("sheet", "shape", "frames", "voice", "palette")


def show_looks(rom, by_at):
    table = take(rom, TABLE, 2 * COUNT)
    who = {}
    for look, w in enumerate(words(table)):
        who.setdefault(w, []).append(look)
    out = ["; Looks: the numbers of the looks with this record, then the picture, its shape, how its frames are used, the voice, the palette.", "; docs/formats/sprites.md", ""]
    for i in range(RECORDS):
        at = (FIRST & 0xFFFF) + SIZE * i
        r = take(rom, 0xCF0000 | at, SIZE)
        out.append("look %-16s sheet %s shape %s frames %-5s voice %d palette %d" % (
            " ".join("$%02X" % n for n in who[at]), by_at[far(r, 2)].name, SHAPE_NAMES[r[0] & 7], KINDS[r[0] >> 3 & 3], r[0] >> 5, r[1]))
    return out


def read_looks(path, by_name):
    """(bytes, [(offset, sheet)]) of the table and the records of the looks."""
    table, records, refs = {}, bytearray(), []
    for where, w in lines(path):
        if w[0] != "look" or "sheet" not in w:
            raise TextError("%s: `look NUMBERS sheet ... shape ... frames ... voice ... palette ...`" % where)
        at = w.index("sheet")
        if at == 1:
            raise TextError("%s: a record without a look" % where)
        place = (FIRST - TABLE) + len(records)
        for n in w[1:at]:
            n = number(n, 0, COUNT - 1, where, "look")
            if n in table:
                raise TextError("%s: look $%02X is there twice" % (where, n))
            table[n] = place
        f = pairs(w[at:], where, LOOK_NAMES)
        if f["sheet"] not in by_name:
            raise TextError("%s: there is no picture %r" % (where, f["sheet"]))
        if f["shape"] not in SHAPES or f["frames"] not in KINDS:
            raise TextError("%s: shape is one of %s, frames one of %s" % (where, " ".join(SHAPES), " ".join(KINDS)))
        records += bytes((SHAPES[f["shape"]][0] | KINDS.index(f["frames"]) << 3 | number(f["voice"], 0, 7, where) << 5, number(f["palette"], 0, 7, where, "palette")))
        refs.append((place + 2, by_name[f["sheet"]]))
        records += by_name[f["sheet"]].at.to_bytes(3, "little")
    missing = [n for n in range(COUNT) if n not in table]
    if missing:
        raise TextError("%s: look $%02X is missing" % (os.path.basename(path), missing[0]))
    head = b"".join(((TABLE & 0xFFFF) + table[n]).to_bytes(2, "little") for n in range(COUNT))
    if TABLE + len(head) + len(records) > 0xD00000:
        raise TextError("%s: too many records for the bank" % os.path.basename(path))
    return head + bytes(records), refs


def show_monsters(rom):
    out = ["; What a monster does on a map of a dungeon: behaviour (assets/moves/behaviours.txt) by its look. docs/actor.md", ""]
    return out + ["look $%02X behaviour %d" % (FIRST_MONSTER + i, v) for i, v in enumerate(take(rom, MONSTERS, MONSTERS_END - MONSTERS))]


def read_monsters(path):
    out = bytearray()
    for where, w in lines(path):
        f = pairs(w, where, ("look", "behaviour"))
        if number(f["look"], 0, 255, where, "look") != FIRST_MONSTER + len(out):
            raise TextError("%s: look $%02X comes next" % (where, FIRST_MONSTER + len(out)))
        out.append(number(f["behaviour"], 0, 63, where, "behaviour"))
    if len(out) != MONSTERS_END - MONSTERS:
        raise TextError("%s: %d looks, not %d" % (os.path.basename(path), len(out), MONSTERS_END - MONSTERS))
    return bytes(out)


def show_effects(rom, by_at):
    b = take(rom, EFFECTS, 4 * EFFECT_COUNT)
    out = ["; Pictures of the effects: number, picture, shape, palette. docs/formats/sprites.md", ""]
    return out + ["picture %d sheet %s shape %s palette %d" % (i, by_at[far(b, 4 * i)].name, SHAPE_NAMES[b[4 * i + 3] >> 4], b[4 * i + 3] & 15) for i in range(EFFECT_COUNT)]


def read_effects(path, by_name):
    out, refs = bytearray(), []
    for where, w in lines(path):
        f = pairs(w, where, ("picture", "sheet", "shape", "palette"))
        if number(f["picture"], 0, 255, where) != len(refs):
            raise TextError("%s: picture %d comes next" % (where, len(refs)))
        if f["sheet"] not in by_name:
            raise TextError("%s: there is no picture %r" % (where, f["sheet"]))
        if f["shape"] not in SHAPES:
            raise TextError("%s: shape is one of %s" % (where, " ".join(SHAPES)))
        refs.append((len(out), by_name[f["sheet"]]))
        out += by_name[f["sheet"]].at.to_bytes(3, "little") + bytes((SHAPES[f["shape"]][0] << 4 | number(f["palette"], 0, 7, where, "palette"),))
    if len(refs) != EFFECT_COUNT:
        raise TextError("%s: %d pictures, not %d" % (os.path.basename(path), len(refs), EFFECT_COUNT))
    return bytes(out), refs


def show_palettes(rom):
    out = ["; The eight palettes of the sprites on every map: red green blue, 0 to 31, of the colours 0 to 15. Colour 0 is not drawn."]
    for n, p in enumerate(palettes(rom)):
        out += ["", "palette %d" % n] + ["  %2d %2d %2d" % (w & 31, w >> 5 & 31, w >> 10 & 31) for w in p]
    return out


def read_palettes(path):
    out, name = bytearray(), os.path.basename(path)
    for where, w in lines(path):
        if w[0] == "palette":
            if len(out) % 32 or len(w) != 2 or number(w[1], 0, 7, where) != len(out) // 32:
                raise TextError("%s: `palette N` stands in front of its 16 colours, 0 to 7 in order" % where)
            continue
        if len(w) != 3:
            raise TextError("%s: three numbers, red green blue" % where)
        r, g, b = (number(v, 0, 31, where) for v in w)
        out += (r | g << 5 | b << 10).to_bytes(2, "little")
    if len(out) != 256:
        raise TextError("%s: %d colours, not 128" % (name, len(out) // 2))
    return bytes(out)


# ---- the tree

def extract(rom, folder):
    all_ = sheets(rom)
    by_at, colours = {s.at: s for s in all_}, palettes(rom)
    write(os.path.join(folder, "looks.txt"), show_looks(rom, by_at))
    write(os.path.join(folder, "monsters.txt"), show_monsters(rom))
    write(os.path.join(folder, "effects.txt"), show_effects(rom, by_at))
    write(os.path.join(folder, "palettes.txt"), show_palettes(rom))
    os.makedirs(os.path.join(folder, "sheets"), exist_ok=True)
    for s in all_:
        width, height, pixels = draw(s, take(rom, s.at, s.frames * s.step))
        png.write(os.path.join(folder, "sheets", s.name + ".png"), width, height, pixels, [colour(w) for w in palette_of(rom, s, colours)])


def build(rom, folder):
    """({name: bytes}, {address of a table: [(offset, picture)]}). rom: only for the names and shapes of the pictures."""
    all_ = sheets(rom)
    by_name = {s.name: s for s in all_}
    looks, look_refs = read_looks(os.path.join(folder, "looks.txt"), by_name)
    effects, effect_refs = read_effects(os.path.join(folder, "effects.txt"), by_name)
    out = {"looks": looks, "effects": effects, "monsters": read_monsters(os.path.join(folder, "monsters.txt")), "palettes": read_palettes(os.path.join(folder, "palettes.txt"))}
    for s in all_:
        out[s.name] = undraw(s, os.path.join(folder, "sheets", s.name + ".png"))
    return out, {TABLE: look_refs, EFFECTS: effect_refs}


LABELS = {"hero": "HeroPicture_%s", "world": "WorldPicture_%s", "menu": "Menu_%s", "unused": "Unused_Picture%s"}


def label(name):
    kind, rest = name.split("_", 1)
    return LABELS[kind] % rest.capitalize() if kind in LABELS else "Sheet_" + name


def ranges(rom):
    """[(name, first address, end, label)]"""
    fixed = [("looks", TABLE, MONSTERS, "LookTable"), ("monsters", MONSTERS, MONSTERS_END, "LookBehaviours"), ("effects", EFFECTS, EFFECTS + 4 * EFFECT_COUNT, "EffectPictures"), ("palettes", PALETTES, PALETTES + 256, "SpritePalettes")]
    return sorted(fixed + [(s.name, s.at, s.end, label(s.name)) for s in sheets(rom)], key=lambda r: r[1])
