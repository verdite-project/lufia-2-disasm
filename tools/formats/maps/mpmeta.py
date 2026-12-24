"""The sets of metatiles, the numbers of each map and the palettes as text files."""
import re

import mpblocks as B
from mpblocks import MapError
from mptext import At, colour, lines, number, show_colour, write

ORDER = (0, 2, 1, 3)                    # the block goes down first; the file reads like the picture
HEAD = """# Metatiles (docs/map.md): number: upper left, upper right, lower left, lower right tile; kind (when it is not 0).
# A tile is its number and its palette, with h mirrored left to right, v upside down, ! in front of the persons.
"""


def show_tile(w):
    return "%03X:%d%s" % (w & 0x3FF, w >> 10 & 7, "".join(c for c, bit in (("h", 0x4000), ("v", 0x8000), ("!", 0x2000)) if w & bit))


def parse_tile(text):
    m = re.fullmatch(r"([0-9A-Fa-f]{1,3}):([0-7])(h?)(v?)(!?)", text)
    if not m or int(m[1], 16) > 0x3FF:
        raise MapError("%r is no tile like 0A4:3 or 0A4:3hv!" % text)
    return int(m[1], 16) | int(m[2]) << 10 | (0x4000 if m[3] else 0) | (0x8000 if m[4] else 0) | (0x2000 if m[5] else 0)


def save_set(path, s):
    name = s.name.rstrip(b"\0").decode("ascii")
    out = [HEAD, "name %s\n" % name]
    if s.kinds is None:
        out.append("no kinds\n")
    for i, t in enumerate(s.tiles):
        kind = "  $%02X" % s.kinds[i] if s.kinds and s.kinds[i] else ""
        out.append("%03X: %s%s\n" % (i, " ".join("%-9s" % show_tile(t[k]) for k in ORDER).rstrip(), kind))
    write(path, "".join(out))


def load_set(path):
    name, tiles, kinds, with_kinds = None, [], bytearray(), True
    for n, line in lines(path):
        with At(path, n):
            if line.startswith("name "):
                name = line[5:].strip().encode("ascii", "replace")
                if len(name) > 8:
                    raise MapError("the name has at most 8 letters")
                continue
            if line == "no kinds":
                with_kinds = False
                continue
            m = re.fullmatch(r"([0-9A-Fa-f]+): *(.*)", line)
            if not m:
                raise MapError("want: number: four tiles, kind")
            if int(m[1], 16) != len(tiles):
                raise MapError("metatile %s stands where %03X must follow" % (m[1], len(tiles)))
            f = m[2].split()
            if len(f) not in (4, 5):
                raise MapError("a metatile has four tiles and at most one kind, not %d values" % len(f))
            t = [parse_tile(x) for x in f[:4]]
            tiles.append(tuple(t[k] for k in ORDER))
            kinds.append(number(f[4], 255, "kind") if len(f) == 5 else 0)
            if len(f) == 5 and not with_kinds:
                raise MapError("a set without kinds")
    with At(path):
        if name is None:
            raise MapError("the line `name` is missing")
        if not 1 <= len(tiles) <= 1024:
            raise MapError("a set has 1 to 1024 metatiles, not %d" % len(tiles))
    return B.Metatiles(name.ljust(8, b"\0"), tiles, bytes(kinds) if with_kinds else None)


# ---- maps.txt ---------------------------------------------------------------------------------------------------------------------------------------
MAPS_HEAD = """# What each map is made of (docs/map.md): the numbers of the files in metatiles/, tiles/ and palettes/, the pair (below; 0: none) and
# the colour changes in palettes/changes.txt (0: none).
"""
PAIRS_HEAD = """
# The pairs: a further layer map/further_N, moving tiles tiles/animated_N, metatiles and tiles for the further layer. 0: none.
"""


def save_maps(path, tables, pairs):
    out = [MAPS_HEAD]
    for i in range(B.MAPS):
        out.append("map $%02X  %s\n" % (i + B.FIRST_MAP, " ".join("%s=%d" % (t[0], tables[t[0]][i]) for t in B.TABLES)))
    out.append(PAIRS_HEAD)
    for i, w in enumerate(pairs, 1):
        out.append("pair %d  %s\n" % (i, " ".join("%s=%d" % (name, w >> bit & 15) for name, bit, _ in B.PAIR_PARTS)))
    write(path, "".join(out))


def _values(text, parts):
    got = {}
    for item in text:
        name, eq, v = item.partition("=")
        if not eq or name not in parts:
            raise MapError("%r is not one of %s" % (item, ", ".join("%s=" % p for p in parts)))
        if name in got:
            raise MapError("%s= is there twice" % name)
        got[name] = number(v, parts[name], name)
    missing = [p for p in parts if p not in got]
    if missing:
        raise MapError("%s= is missing" % missing[0])
    return got


def load_maps(path):
    maps, pairs = {}, {}
    for n, line in lines(path):
        with At(path, n):
            f = line.split()
            if f[0] == "map" and len(f) > 1:
                m, v = number(f[1], B.FIRST_MAP + B.MAPS - 1, "map", B.FIRST_MAP), _values(f[2:], {t[0]: t[3] for t in B.TABLES})
                if not v["metatiles"] or not v["tiles"] or not v["palette"]:
                    raise MapError("metatiles, tiles and palette begin with 1")
                store = maps
            elif f[0] == "pair" and len(f) > 1:
                m, v = number(f[1], B.PAIR_COUNT, "pair", 1), _values(f[2:], {name: top for name, _, top in B.PAIR_PARTS})
                if v["layer"] and not (v["metatiles"] and v["tiles"]):
                    raise MapError("a further layer needs metatiles and tiles")
                store = pairs
            else:
                raise MapError("want a line `map` or `pair`")
            if m in store:
                raise MapError("%s %s is there twice" % (f[0], f[1]))
            store[m] = v
    with At(path):
        for what, store, want in (("map", maps, range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS)), ("pair", pairs, range(1, B.PAIR_COUNT + 1))):
            for m in want:
                if m not in store:
                    raise MapError("%s $%02X is missing" % (what, m))
    tables = {t[0]: bytes(maps[m][t[0]] for m in sorted(maps)) for t in B.TABLES}
    return tables, [sum(pairs[p][name] << bit for name, bit, _ in B.PAIR_PARTS) for p in sorted(pairs)]


# ---- palettes ---------------------------------------------------------------------------------------------------------------------------------------
def save_palette(path, data, first, name):
    """GIMP's text form, which other programs open too; each line has the number of the colour in the game."""
    out = ["GIMP Palette\nName: %s\nColumns: 8\n#\n" % name]
    for i in range(0, len(data), 2):
        w, n = B.word(data, i), first + i // 2
        out.append("%3d %3d %3d\t%d, palette %d%s\n" % ((w & 31) << 3, (w >> 5 & 31) << 3, (w >> 10 & 31) << 3, n, n >> 4, " bit15" if w & 0x8000 else ""))
    write(path, "".join(out))


def load_palette(path, size):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read().splitlines()
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None
    out = bytearray()
    if not text or text[0].strip() != "GIMP Palette":
        with At(path):
            raise MapError("no palette in GIMP's text form (its first line is GIMP Palette)")
    for n, line in enumerate(text[1:], 2):
        if not line.strip() or line[0] == "#" or line.startswith(("Name:", "Columns:")):
            continue
        with At(path, n):
            m = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)(.*)", line)
            if not m or max(int(m[k]) for k in (1, 2, 3)) > 255:
                raise MapError("want three numbers from 0 to 255: %r" % line)
            r, g, b = (int(m[k]) >> 3 for k in (1, 2, 3))
            out += (r | g << 5 | b << 10 | (0x8000 if m[4].endswith("bit15") else 0)).to_bytes(2, "little")
    if len(out) != size:
        with At(path):
            raise MapError("the palette must keep its %d colours, not %d" % (size // 2, len(out) // 2))
    return bytes(out)


CHANGES_HEAD = """# Colours that change while a map is shown (docs/map.md). change N: then a line for each colour: its number, and what it becomes, each with the
# number of frames (1 to 255) that it stays. It begins anew at the end.
"""


def decode_change(data):
    """[(number of the colour, [(frames, word)])]."""
    if data[:2] != b"PS":
        raise MapError("no colour change")
    out, at = [], 3 + 2 * data[2]
    for i in range(data[2]):
        if B.word(data, 3 + 2 * i) != at:
            raise MapError("a gap in a colour change")
        n, steps = data[at], []
        at += 1
        while data[at]:
            steps.append((data[at], B.word(data, at + 1)))
            at += 3
        at += 1
        out.append((n, steps))
    if at != len(data):
        raise MapError("%d bytes behind a colour change" % (len(data) - at))
    return out


def encode_change(tracks):
    head, body = bytearray(b"PS") + bytes([len(tracks)]), bytearray()
    for n, steps in tracks:
        head += (3 + 2 * len(tracks) + len(body)).to_bytes(2, "little")
        body.append(n)
        for frames, w in steps:
            body += bytes([frames]) + w.to_bytes(2, "little")
        body.append(0)
    return bytes(head + body)


def save_changes(path, changes):
    out = [CHANGES_HEAD]
    for i, tracks in enumerate(changes, 1):
        out.append("\nchange %d\n" % i)
        for n, steps in tracks:
            out.append("  %d: %s\n" % (n, "  ".join("%s*%d" % (show_colour(w), f) for f, w in steps)))
    write(path, "".join(out))


def load_changes(path):
    out = []
    for n, line in lines(path):
        with At(path, n):
            if line.startswith("change "):
                if number(line[7:], 255, "change") != len(out) + 1:
                    raise MapError("change %d must follow" % (len(out) + 1))
                out.append([])
                continue
            m = re.fullmatch(r"(\S+): *(.*)", line)
            if not m or not out:
                raise MapError("want `change N` or a line like `40: #F80000*8  #0000F8*8`")
            steps = []
            for item in m[2].split():
                c, star, frames = item.partition("*")
                if not star:
                    raise MapError("%r: the number of frames is missing (#F80000*8)" % item)
                steps.append((number(frames, 255, "frames", 1), colour(c)))
            if not steps:
                raise MapError("a colour without a step")
            out[-1].append((number(m[1], 255, "colour"), steps))
            if len(out[-1]) > 63:
                raise MapError("at most 63 colours change at once")
    with At(path):
        if len(out) != B.ANIMATION_COUNT:
            raise MapError("%d changes must be there, not %d" % (B.ANIMATION_COUNT, len(out)))
    return out
