"""The menus as files: the tables of menutables.py, the maps of the title and the windows (docs/formats/menu.md)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutables as M                      # noqa: E402
from menutables import One, Rows, StatError, T, canon, to_off, u16, w16, whole      # noqa: E402
from snesdis import profile                 # noqa: E402
from snesdis.build import modbuild          # noqa: E402

CURSORS = ("the main page", "the page with the state", "the heroes", "choices of the equipment", "places of the equipment", "list of the equipment", "choices of the items", "lists",
           "settings", "places of a warp", "choices of the spells", "choices of the capsule monster", "choices of the food", "forms", "not used", "clearing the save RAM", "choices of a shop",
           "list of a shop", "number of a trade", "who gets the bought thing", "not used", "not used", "kinds of a new game", "files", "question of a file", "letters, left", "letters, right",
           "choices of the priest", "question of the priest", "not used", "not used", "not used", "choices for a found thing", "heroes, for a found thing", "the found thing")
b, w, m, M2 = "b%d", "w%d", "m%d", "M%d"
MARKS = "Places are x and y in points, or words of a map: row * 64 + column * 2."

RANGES = [
    Rows(0xA6F518, 0xA6F60D, "Cursor_Records", "cursors", "Where a cursor stands and how far it goes. left, top: its first place in points; columnWidth, rowHeight: the way to the next one; "
         "glides = 1: a list.", "cursor", [(n, "b") for n in ("left", "top", "columns", "rows", "columnWidth", "rowHeight", "glides")], CURSORS, len(CURSORS)),
    Rows(0x868D93, 0x868DBB, "List_Layouts", "lists", "The lists that glide in their window.", "list",
         [(n, "b") for n in ("rows", "firstLine", "rowLine", "lastScroll", "tableStart", "tableEnd", "mapRow", "columns")], ("items, spells", "a found thing", "equipment", "food", "shop"), 5),
    M.TextRows(0x8EE28B, 0x8EE447, "TextRows_Main", "text_rows", "How far the rows of the text are apart. A band: a number of lines of the screen and the scroll of the text in them."),
    M.Sprites(0x8ED9A9, 0x8EE28B, "Sprite_Kinds", "sprites", "The sprites of the menus. A picture: how many frames it stays, 1 for pieces of the large size, and its pieces: x, y, the word for the hardware."),
    M.Frame(0x82827E, 0x8282E2, "Window_Shapes", "frame", "The tiles of the frame of a window as words of the map."),
    One(0x8ED8E3, 0x8ED911, "HeroPlaces_Main", "hero_places", "Where the heroes stand, x and y in points; of a file: from the place of the file.", "places",
        [("main", b % 8), ("shop", b % 8), ("found", b % 8), ("file", b % 8), ("picturePage", b % 14)]),
    One(0x8EE447, 0x8EE458, "Hdma_InfoSprites", "bands", "HDMA tables of channel 5: a number of lines and two registers, 0 at the end.", "bands", [("infoSprites", m % 7), ("capsuleScreens", m % 10)]),
    One(0x8EE458, 0x8EE4CB, "Capsule_MarkPlaces", "capsule_rules", "The numbers of the capsule monsters by kind, class of the food or form.", "rules",
        [("markPlaces", b % 14), ("foodPrices", w % 16), ("wishStart", b % 4), ("growthForm1", b % 4), ("growthForm2", b % 4), ("growthForm3", b % 4), ("growthForm4", b % 4),
         ("masterItems", w % 7), ("fruits", w % 7), ("masterForms", w % 7), ("startLevels", b % 7)]),
    One(0x8EE4D8, 0x8EE52E, "Popup_Heights", "popup", "How the digits of a number jump: how far up (128 and more: 256 less) in each frame; 170 ends it.", "jump", [("heights", b % 86)]),
    One(0x8EE55E, 0x8EE57E, "Bag_SortFlags", "sorting", "The order of the bag: flags of an item for lists 0 to 3, bits of the places of the equipment for lists 5 to 10; 0 at the end. "
        "heroMarks: " + MARKS, "order", [("flags", M2 % 5), ("slots", M2 % 7), ("heroMarks", M2 % 4)]),
    M.Letters(0x8ECB9F, 0x8ECBE6, "Name_Letters", "letters", "The letters for a name."),
    M.Wishes(0x95FF16, 0x95FFEE, "Capsule_WishLists", "wishes", "What a capsule monster can wish on each level, by the numbers of items.txt (codec stats)."),
    M.KeyItems(0x97FDA0, 0x97FDE6, "Item_KeyItems", "key_items", "The key items; their order is that of the bits in the saved game."),
    M.Map(0xA6FA8D, 0xA6FB0D, "CapsuleChange_GlowMap", "glow", "The light behind a capsule monster that changes, as words of the map.", 8),
    Rows(0x8ED911, 0x8ED9A9, "Title_Lights", "title_lights", "The lights of the title. Angles in 1/256 of 2 degrees, radius and its change in 1/256 of a point.", "light",
         [("centre", w % 2), ("angle", "w"), ("depthAngle", "w"), ("frames", "w"), ("radius", w % 2), ("radiusStep", M2 % 2), ("flags", "m")], count=8),
    M.TitleBands(0x868A17, 0x868A41, "Title_Bands1", "title_bands", "The bands of the three layers of the title: lines, and speed in 1/256 of a point."),
    M.TitleSizes(0x868A5B, 0x868A87, "Title_SizeLimits", "title_sizes", "Size of a light by its distance, and the speed of its angles."),
    M.TitlePictures(0x868A87, 0x868B1C, "Title_TrailPictures", "title_pictures", "Pictures of a point of a trail and of a light, by size."),
]
MAPS = {646: ("title_map2", "Map of layer 2 of the title"), 647: ("title_map1", "Map of layer 1 of the title"), 648: ("title_map3", "Map of layer 3 of the title, 64 columns that go by")}
WINDOWS = "windows"


def assets_dir():
    top = os.environ.get("LUFIA2_ASSETS")
    return os.path.join(top if top else os.path.join(profile.current().root, "assets"), "menu")


def write(folder, name, notes, lines):
    with open(os.path.join(folder, name + ".txt"), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(["; " + notes, "; docs/formats/menu.md"] + lines) + "\n")


def read(folder, name):
    path = os.path.join(folder, name + ".txt")
    try:
        with open(path, encoding="ascii") as f:
            return f.read().split("\n")
    except FileNotFoundError:
        raise StatError("%s is missing" % path) from None
    except UnicodeDecodeError:
        raise StatError("%s: only plain letters" % path) from None


# ---- maps of the title in packed blocks: width, height, words
def map_text(data):
    width, height = u16(data, 0), u16(data, 2)
    if len(data) != 4 + 2 * width * height:
        raise StatError("a map of the title has %d bytes, not %d x %d words" % (len(data), width, height))
    return ["; %d columns, %d rows; a word: tile, + $400 for each palette, + $2000 in front, + $4000 and + $8000 mirrored" % (width, height)] + M.grid(data[4:], width)


def map_blocks(folder, archive):
    """{number of the packed block: its bytes}; the sizes stay as they are, because the code copies the maps to fixed places."""
    out = {}
    for n, (name, _notes) in MAPS.items():
        old = archive.block(n)
        lines = read(folder, name) if folder else map_text(old)
        out[n] = old[:4] + M.ungrid(lines, name + ".txt", u16(old, 0), u16(old, 2))
    return out


# ---- windows: numbers in the code
class Site:
    def __init__(self, line):
        self.kind, self.routine, number, self.place, self.size = line.split()
        self.number = int(number)
        self.name = "%s.%s" % (self.routine, self.number) if self.number > 1 else self.routine

    def operands(self):
        """[(address of the instruction, its opcode)] for place and size"""
        return [(int(a.replace(":", ""), 16), op) if a != "-" else None for a, op in ((self.place, 0xA2 if self.kind == "text" else 0xA9), (self.size, 0xA2))]


def sites():
    with open(os.path.join(HERE, "windowsites.txt"), encoding="ascii") as f:
        return [Site(line) for line in f if line.strip() and line[0] != "#"]


def operand(rom, site, which):
    """(offset, value) of place (0) or size (1), or None"""
    a = site.operands()[which]
    if a is None:
        return None
    at = to_off(a[0])
    if rom[at] != a[1]:
        raise StatError("%06X holds no %s" % (a[0], "lda #place" if a[1] == 0xA9 else "ldx #number"))
    return at + 1, u16(rom, at + 1)


def windows_text(rom):
    out = []
    for s in sites():
        out += ["", "%s %s" % (s.kind, s.name)]
        place, size = operand(rom, s, 0), operand(rom, s, 1)
        if place:
            out.append("  place = %d %d" % (place[1] % 64 // 2, place[1] // 64 - (0x3000 // 64 if s.kind == "text" else 0)))
        if size and s.kind == "line":
            out.append("  width = %d" % size[1])
        elif size:
            out.append("  size = %d %d" % (size[1] >> 8, size[1] & 0xFF))
    return out


def windows_read(lines, rom):
    """[(site, offset in the ROM, old, new)] of all operands."""
    known, at, given = {(s.kind, s.name): s for s in sites()}, None, {}
    for n, raw in enumerate(lines, 1):
        line, where = T.strip(raw), "windows.txt:%d" % n
        if not line:
            continue
        if line[0] != " ":
            key = tuple(line.split())
            if key not in known:
                raise StatError("%s: there is no '%s'" % (where, line))
            if key in given:
                raise StatError("%s: '%s' twice" % (where, line))
            at = given.setdefault(key, {})
            continue
        name, eq, text = line.partition("=")
        name = name.strip()
        if at is None or not eq or name not in ("place", "size", "width") or name in at:
            raise StatError("%s: '%s' is no line `place = column row`, `size = columns rows` or `width = columns`" % (where, line.strip()))
        at[name] = (text.split(), where)
    out = []
    for key, s in known.items():
        if key not in given:
            raise StatError("windows.txt: no '%s %s'" % key)
        have, box = given[key], {}
        for which, name in ((0, "place"), (1, "width" if s.kind == "line" else "size")):
            old = operand(rom, s, which)
            if (old is None) != (name not in have):
                raise StatError("windows.txt: '%s %s' %s" % (key + ("has no %s" % name if old is None else "needs its %s" % name,)))
            if old is None:
                continue
            text, where = have.pop(name)
            if len(text) != (1 if name == "width" else 2):
                raise StatError("%s: %s takes %s" % (where, name, "one number" if name == "width" else "two numbers"))
            if name == "width":
                new = whole(text[0], 1, 32, where)
                box["w"] = new
            elif name == "place":
                box["x"], box["y"] = whole(text[0], 0, 31, where), whole(text[1], 0, 31, where)
                new = box["y"] * 64 + box["x"] * 2 + (0x3000 if s.kind == "text" else 0)
            else:
                low = 1 if s.kind != "window" else 3
                box["w"], box["h"] = whole(text[0], max(low, 1) if s.kind != "window" else 4, 32, where), whole(text[1], low, 32, where)
                new = box["w"] << 8 | box["h"]
            out.append((s, old[0], old[1], new))
        if have:
            raise StatError("%s: '%s %s' has no such line" % (next(iter(have.values()))[1], *key))
        if "x" in box and "w" in box and box["x"] + box["w"] > 32:
            raise StatError("windows.txt: '%s %s' goes over the right edge: %d + %d columns of 32" % (*key, box["x"], box["w"]))
        if s.kind == "window" and "y" in box and "h" in box and box["y"] + box["h"] > 32:
            raise StatError("windows.txt: '%s %s' goes over the lower edge: %d + %d rows of 32" % (*key, box["y"], box["h"]))
    return out


def set_windows(image, lines, rom):
    """Writes the windows into a built ROM whose code stands where it did. -> how many numbers are others"""
    changed = 0
    for s, at, old, new in windows_read(lines, rom):
        if image[at - 1] != rom[at - 1]:
            raise StatError("the code at %s %s has moved in this ROM: windows can only be set in a build without --shift" % (s.kind, s.name))
        now = image[at:at + 2]
        if bytes(now) not in (w16(old), w16(new)):
            raise StatError("%s %s: the ROM has another number than the original" % (s.kind, s.name))
        image[at:at + 2] = w16(new)
        changed += new != old
    modbuild.fix_checksum(image)
    return changed


# ---- all
def extract(rom, archive, folder):
    os.makedirs(folder, exist_ok=True)
    for r in RANGES:
        write(folder, r.file, r.notes, r.extract(rom))
    for n, (name, notes) in MAPS.items():
        write(folder, name, notes, map_text(archive.block(n)))
    write(folder, WINDOWS, "Places and sizes in the code: column and row in the map, columns and rows. Set by `cli.py windows`.", windows_text(rom))


def build(folder):
    """{file: bytes}"""
    out = {}
    for r in RANGES:
        built = r.build(read(folder, r.file))
        out.update(built if isinstance(built, dict) else {r.file: built})
    return out


def ranges():
    """{file: range} of everything that db/assets/menu.txt lists."""
    return {name: part for r in RANGES for name, part in r.bins().items()}


__all__ = ["canon"]
