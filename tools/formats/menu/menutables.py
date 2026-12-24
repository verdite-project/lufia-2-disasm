"""The tables of the menus and the title: where they are, what a record holds, and their text (docs/formats/menu.md).

The text files have the form of those of codec `stats`: a record begins at the left edge with its kind and number, then come `name = value`.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(HERE), "stats"),):
    if _p not in sys.path:
        sys.path.append(_p)

import stattables as T                      # noqa: E402
from snesdis.c816 import canon, to_off      # noqa: E402
from statscript import StatError, number    # noqa: E402

NOTE = T.NOTE


def u16(data, at):
    return data[at] | data[at + 1] << 8


def w16(v):
    return (v & 0xFFFF).to_bytes(2, "little")


def signed(v, bits):
    return v - (1 << bits) if v >> (bits - 1) else v


def whole(text, low, high, where, base=10):
    """A number with a sign between two limits."""
    try:
        v = int(text[1:], 16) if text.startswith("$") else int(text, base)
    except ValueError:
        raise StatError("%s: '%s' is no number" % (where, text)) from None
    if not low <= v <= high:
        raise StatError("%s: %s is not between %d and %d" % (where, text, low, high))
    return v


def records(lines, name, kinds):
    """The records of a text file as Fields, by kind: {kind: {number: Fields}}. Every number from 0 on must be there."""
    out = {k: {} for k in kinds}
    for r in T.parse(lines, name):
        f = T.Fields(r)
        if f.kind not in out:
            raise StatError("%s: '%s' is no kind of record here; there are: %s" % (f.where, f.kind, ", ".join(kinds)))
        if f.script:
            raise StatError("%s: '%s' is no line `name = value`" % f.script[0])
        if len(f.numbers) != 1 or f.numbers[0] in out[f.kind]:
            raise StatError("%s: '%s' and a number of its own begin a record" % (f.where, f.kind))
        out[f.kind][f.numbers[0]] = f
    for k, have in out.items():
        for n in range(len(have)):
            if n not in have:
                raise StatError("%s: no %s %d, but one with a higher number" % (name, k, n))
    return out


class Range:
    """A range of the ROM that is built from a text file of its own."""
    pointers = False                # does it hold addresses

    def __init__(self, at, end, label, file, notes):
        self.at, self.end, self.label, self.file, self.notes = at, end, label, file, notes

    def data(self, rom):
        return rom[to_off(self.at):to_off(self.at) + self.end - self.at]

    def bins(self):
        """{name of the built file: range}"""
        return {self.file: self}

    def lay(self, built):
        return {self.file: built}

    def pointers_of(self, _data):
        """[(offset, target)] of the addresses in the data; targets as offsets in the same range"""
        return []


class Rows(Range):
    """Records of one length. count: how many there must be, None: as many as one likes."""

    def __init__(self, at, end, label, file, notes, kind, layout, names=(), count=None):
        super().__init__(at, end, label, file, notes)
        self.rows, self.names, self.count = T.Rows(at, end, label, file, notes, kind, layout), names, count

    def extract(self, rom):
        return self.rows.extract(rom, {self.rows.kind: dict(enumerate(self.names))})

    def build(self, lines):
        recs = T.parse(lines, self.file + ".txt")
        for r in recs:
            if r[3]:
                raise StatError("%s: '%s' is no line `name = value`" % r[3][0])
        out = self.rows.build(recs)
        if self.count and len(out) != self.count * self.rows.size:
            raise StatError("%s.txt: %d records, but the code reads %d" % (self.file, len(out) // self.rows.size, self.count))
        return out


class One(Rows):
    """A range that is one record: tables side by side."""

    def __init__(self, at, end, label, file, notes, kind, layout):
        super().__init__(at, end, label, file, notes, kind, layout, count=1)


# ---- layouts of the text rows
class TextRows(Range):
    """HDMA tables for the scroll of the text layer, and for each layout the scroll of the windows and its table."""
    INDEX, LAYOUTS = 0x8EE57E, 17
    pointers = True

    def bins(self):
        return {self.file: self, self.file + "_index": Range(self.INDEX, self.INDEX + 4 * self.LAYOUTS, "Menu_WindowScroll", self.file + "_index", "")}

    def extract(self, rom):
        data, out = self.data(rom), []
        index = rom[to_off(self.INDEX):to_off(self.INDEX) + 4 * self.LAYOUTS]
        starts = [u16(index, 2 * (self.LAYOUTS + i)) - (self.at & 0xFFFF) for i in range(self.LAYOUTS)]
        order = sorted(set(starts))
        for i, s in enumerate(starts):
            out += ["", "layout %d%s%s" % (i, NOTE, LAYOUT_NAMES[i]), "  windowScroll = %d" % signed(u16(index, 2 * i), 16), "  table = %d" % order.index(s)]
        for n, s in enumerate(order):
            rows, end = [], (order + [len(data)])[n + 1]
            while s < end and data[s]:
                rows.append("%d:%d" % (data[s], signed(u16(data, s + 1), 16)))
                s += 3
            if s == end:
                rows.append("open")             # table 5, which no page uses, has no end
            elif s + 1 != end:
                raise StatError("text rows: bytes behind table %d" % n)
            out += ["", "table %d" % n, "  bands = " + " ".join(rows)]
        return out

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("layout", "table"))
        if len(recs["layout"]) != self.LAYOUTS:
            raise StatError("%s.txt: %d layouts, but the code reads %d" % (self.file, len(recs["layout"]), self.LAYOUTS))
        body, starts = bytearray(), []
        for n in range(len(recs["table"])):
            f = recs["table"][n]
            text, where = f.raw("bands")
            f.done()
            starts.append(len(body))
            bands = text.split()
            is_open = bands[-1:] == ["open"]
            for band in bands[:-1] if is_open else bands:
                count, colon, scroll = band.partition(":")
                if not colon:
                    raise StatError("%s: '%s' is no band `lines:scroll`" % (where, band))
                body += bytes([whole(count, 1, 128, where)]) + w16(whole(scroll, -1024, 1023, where))
            if not is_open:
                body.append(0)
            if len(body) - starts[-1] > 0x100:
                raise StatError("%s: more bands than the 256 bytes of its table in the RAM hold" % where)
        scroll, table = b"", b""
        for n in range(self.LAYOUTS):
            f = recs["layout"][n]
            scroll += w16(whole(*with_limits(f, "windowScroll", -1024, 1023)))
            t = whole(*with_limits(f, "table", 0, len(starts) - 1))
            table += w16((self.at & 0xFFFF) + starts[t])
            f.done()
        return {self.file: bytes(body), self.file + "_index": scroll + table}

    def lay(self, built):
        return built


def with_limits(f, name, low, high):
    text, where = f.raw(name)
    return text, low, high, where


LAYOUT_NAMES = ("main page", "status, settings, files, letters", "equipment", "lists of items, spells and key items", "capsule monster", "not used", "food", "one file", "priest",
                "priest, the heroes", "shop", "shop, a trade", "Info_Show over a list", "Info_Show over the food", "Info_Show on the page for a found thing", "Info_Show with its own window",
                "a found thing")


# ---- sprites
class Sprites(Range):
    """Sets of animations: a set is a list of animations, an animation a list of pictures, a picture its pieces."""
    KINDS = 9
    pointers = True

    def parts(self, data):
        """(sets [[offset of an animation]], animations {offset: [offset of a picture]}, pictures [(offset, time, large, pieces)])"""
        base = self.at & 0xFFFF
        at = lambda i: u16(data, i) - base
        starts = [at(2 * k) for k in range(self.KINDS)]
        sets = []
        for s in starts:
            one, end = [], len(data)
            while s + 2 * len(one) < end:
                one.append(at(s + 2 * len(one)))
                end = min(end, one[-1])
            sets.append(one)
        begins = sorted({a for one in sets for a in one})
        ends = sorted(set(begins) | set(starts))
        anims, low = {}, len(data)
        for a in begins:                        # the last one ends where the first picture begins
            end, one = next((e for e in ends if e > a), None), []
            while a + 2 * len(one) < (low if end is None else end):
                one.append(at(a + 2 * len(one)))
                low = min(low, one[-1])
            anims[a] = one
        pictures, p = [], low
        while p < len(data):
            if data[p] >= 0xFE:
                pictures.append((p, data[p], None, None))
                p += 1
                continue
            q, pieces = p + 2, []
            while data[q] != 0xFF:
                pieces.append((-signed(data[q + 1], 8), -signed(data[q], 8), u16(data, q + 2)))
                q += 4
            pictures.append((p, data[p], data[p + 1], pieces))
            p = q + 1
        return sets, anims, pictures

    def extract(self, rom):
        sets, anims, pictures = self.parts(self.data(rom))
        number_a = {a: i for i, a in enumerate(sorted(anims))}
        number_p = {p[0]: i for i, p in enumerate(p for p in pictures if p[2] is not None)}
        ends = {p[0]: {0xFF: "restart", 0xFE: "stay"}[p[1]] for p in pictures if p[2] is None}
        out = []
        for i, one in enumerate(sets):
            out += ["", "set %d%s%s" % (i, NOTE, SPRITE_NAMES[i]), "  animations = " + " ".join(str(number_a[a]) for a in one)]
        for a in sorted(anims):
            out += ["", "animation %d" % number_a[a], "  pictures = " + " ".join(ends[p] if p in ends else str(number_p[p]) for p in anims[a])]
        for p, time, large, pieces in pictures:
            if large is not None:
                out += ["", "picture %d" % number_p[p], "  time = %d" % time, "  large = %d" % large, "  pieces = " + " ".join("%d:%d:$%04X" % x for x in pieces)]
        return out

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("set", "animation", "picture"))
        if len(recs["set"]) != self.KINDS:
            raise StatError("%s.txt: %d sets, but the code knows %d" % (self.file, len(recs["set"]), self.KINDS))
        body, picture = bytearray(), {}
        for n in range(len(recs["picture"])):
            f = recs["picture"][n]
            picture[str(n)] = len(body)
            body += bytes([whole(*with_limits(f, "time", 1, 0xFD)), whole(*with_limits(f, "large", 0, 1))])
            text, where = f.raw("pieces")
            for piece in text.split():
                part = piece.split(":")
                if len(part) != 3:
                    raise StatError("%s: '%s' is no piece `x:y:word`" % (where, piece))
                x, y = (whole(v, -127, 128, where) for v in part[:2])
                if -y & 0xFF == 0xFF:
                    raise StatError("%s: a piece can not stand at y = 1: that byte ends the picture" % where)
                body += bytes([-y & 0xFF, -x & 0xFF]) + w16(whole(part[2], 0, 0xFFFF, where))
            if not text.split():
                raise StatError("%s: a picture needs a piece" % where)
            body.append(0xFF)
            f.done()
        picture["restart"], picture["stay"] = len(body), len(body) + 1
        body += b"\xFF\xFE"
        lists = {}
        for n, f in recs["animation"].items():
            text, where = f.raw("pictures")
            f.done()
            lists[n] = text.split()
            for p in lists[n]:
                if p not in picture:
                    raise StatError("%s: there is no picture '%s'" % (where, p))
            if "restart" not in lists[n] and "stay" not in lists[n]:
                raise StatError("%s: an animation needs `restart` or `stay` at its end" % where)
            if lists[n][0] in ("restart", "stay"):
                raise StatError("%s: an animation needs a picture" % where)
            if len(lists[n]) > 128:
                raise StatError("%s: an animation has 128 pictures at most" % where)
        order, at, starts, anim = [], 2 * self.KINDS, [], {}
        for k in range(self.KINDS):
            f = recs["set"][k]
            text, where = f.raw("animations")
            f.done()
            one = [whole(a, 0, len(lists) - 1, where) for a in text.split()]
            if not one:
                raise StatError("%s: a set needs an animation" % where)
            starts.append(at)
            order.append(("set", one))
            at += 2 * len(one)
            for a in sorted(set(one)):
                if a not in anim:
                    anim[a] = at
                    order.append(("animation", lists[a]))
                    at += 2 * len(lists[a])
        left = sorted(set(lists) - set(anim))
        if left:
            raise StatError("%s.txt: no set has animation %d" % (self.file, left[0]))
        base = self.at & 0xFFFF
        out = b"".join(w16(base + s) for s in starts)
        for what, one in order:
            out += b"".join(w16(base + (anim[x] if what == "set" else at + picture[x])) for x in one)
        out += bytes(body)
        if len(self.parts(out)[2]) != len(recs["picture"]) + 2:
            raise StatError("%s.txt: picture 0 must be in an animation: with it the pictures begin" % self.file)
        return out

    def pointers_of(self, data):
        sets, anims, _p = self.parts(data)
        starts = [u16(data, 2 * k) - (self.at & 0xFFFF) for k in range(self.KINDS)]
        out = [(2 * k, s) for k, s in enumerate(starts)]
        for s, one in zip(starts, sets):
            out += [(s + 2 * i, a) for i, a in enumerate(one)]
        for a, one in anims.items():
            out += [(a + 2 * i, p) for i, p in enumerate(one)]
        return sorted(set(out))


SPRITE_NAMES = ("hero", "hero", "hero", "hero", "small hero and marks", "cursor", "cursor", "capsule monster", "stars, hearts and light")


# ---- frame of the windows, with the addresses of its parts in front
class Frame(Range):
    PARTS = (("top", 4, 2), ("bottom", 4, 2), ("upperLeft", 8, 2), ("upperRight", 8, 2), ("lowerLeft", 8, 2), ("lowerRight", 8, 2), ("left", 4, 1), ("right", 4, 1),
             ("lowLeft", 12, 2), ("lowRight", 12, 2), ("lineLeft", 2, 1), ("lineMiddle", 4, 2), ("lineRight", 2, 1))
    TABLE = 20
    pointers = True

    def extract(self, rom):
        data, at, out = self.data(rom), self.TABLE, ["", "frame 0"]
        for i in range(10):
            if u16(data, 2 * i) != (self.at & 0xFFFF) + self.TABLE + sum(n for _p, n, _c in self.PARTS[:i]):
                raise StatError("the parts of the frame do not follow each other")
        for name, n, _c in self.PARTS:
            out.append("  %s = %s" % (name, " ".join("$%04X" % u16(data, at + i) for i in range(0, n, 2))))
            at += n
        return out

    def build(self, lines):
        f = records(lines, self.file + ".txt", ("frame",))["frame"].get(0)
        if not f:
            raise StatError("%s.txt: no 'frame 0'" % self.file)
        out, at = b"", (self.at & 0xFFFF) + self.TABLE
        for _name, n, _c in self.PARTS[:10]:
            out += w16(at)
            at += n
        for name, n, _c in self.PARTS:
            out += f.get(name, "M%d" % (n // 2))
        f.done()
        return out

    def pointers_of(self, data):
        return [(2 * i, u16(data, 2 * i) - (self.at & 0xFFFF)) for i in range(10)]


# ---- lists of numbers
class Wishes(Range):
    """For each level two words, the first word of its list behind the table and how many, then the lists."""
    LEVELS = 16

    def extract(self, rom):
        data, out, at = self.data(rom), [], 4 * self.LEVELS
        for i in range(self.LEVELS):
            start, count = u16(data, 4 * i), u16(data, 4 * i + 2)
            if start != at:
                raise StatError("the lists of the wishes do not follow each other")
            out += ["", "level %d" % i, "  items = " + " ".join(str(u16(data, at + 2 * k)) for k in range(count))]
            at += 2 * count
        if at != len(data):
            raise StatError("bytes behind the lists of the wishes")
        return out

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("level",))["level"]
        if len(recs) != self.LEVELS:
            raise StatError("%s.txt: %d levels, but the code reads %d" % (self.file, len(recs), self.LEVELS))
        table, body = b"", b""
        for n in range(self.LEVELS):
            text, where = recs[n].raw("items")
            recs[n].done()
            items = [whole(x, 1, ITEMS - 1, where) for x in text.split()]
            if len(items) > 255:
                raise StatError("%s: 255 items at most" % where)
            table += w16(4 * self.LEVELS + len(body)) + w16(len(items))
            body += b"".join(w16(x) for x in items)
        return table + body


ITEMS = 467


class KeyItems(Range):
    def extract(self, rom):
        data = self.data(rom)
        items = [u16(data, i) for i in range(0, len(data), 2)]
        if items[-1] != 0xFFFF or 0xFFFF in items[:-1]:
            raise StatError("the key items do not end at the end of their range")
        return ["", "key 0", "  items = " + " ".join(map(str, items[:-1]))]

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("key",))["key"]
        if len(recs) != 1:
            raise StatError("%s.txt: one record, 'key 0'" % self.file)
        text, where = recs[0].raw("items")
        recs[0].done()
        items = [whole(x, 1, ITEMS - 1, where) for x in text.split()]
        if len(items) > 64:
            raise StatError("%s: %d items, but the saved game has 64 bits for them" % (where, len(items)))
        if len(set(items)) != len(items):
            raise StatError("%s: an item twice" % where)
        return b"".join(w16(x) for x in items) + b"\xFF\xFF"


class Letters(Range):
    """The letters of the page for a name: two fields of seven rows of five."""

    def extract(self, rom):
        data, out = self.data(rom), []
        if data[70:] != b"\0":
            raise StatError("the letters do not end with a 0")
        for i in range(2):
            out += ["", "field %d%s%s" % (i, NOTE, ("left", "right")[i])] + ["  row%d = %s" % (r, T.quote(data[35 * i + 5 * r:35 * i + 5 * r + 5])) for r in range(7)]
        return out

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("field",))["field"]
        if len(recs) != 2:
            raise StatError("%s.txt: there are two fields" % self.file)
        out = b""
        for i in range(2):
            for r in range(7):
                text, where = recs[i].raw("row%d" % r)
                try:
                    row = T.unquote(text)
                except StatError as e:
                    raise StatError("%s: %s" % (where, e)) from None
                if len(row) != 5:
                    raise StatError("%s: a row has five letters, not %d" % (where, len(row)))
                if min(row) < 0x20:
                    raise StatError("%s: \\x%02X is no letter" % (where, min(row)))
                out += row
            recs[i].done()
        return out + b"\0"


# ---- title
class TitleBands(Range):
    """13 bands: how many lines, in the HDMA table of their layer, and their speed."""
    SPEEDS, COUNTS = 0x868726, (4, 6, 3)
    pointers = False

    def bins(self):
        return {self.file: self, "title_speeds": Range(self.SPEEDS, self.SPEEDS + 2 * sum(self.COUNTS), "Title_BandSpeeds", "title_speeds", "")}

    def extract(self, rom):
        data, at, out, n = self.data(rom), 0, [], 0
        for layer, count in enumerate(self.COUNTS):
            for _i in range(count):
                if data[at + 1:at + 3] != b"\0\0":
                    raise StatError("a band of the title with a scroll")
                out += ["", "band %d%slayer %d" % (n, NOTE, layer + 1), "  lines = %d" % data[at], "  speed = %d" % signed(u16(rom, to_off(self.SPEEDS) + 2 * n), 16)]
                at, n = at + 3, n + 1
            if data[at]:
                raise StatError("a layer of the title with more bands")
            at += 1
        return out

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("band",))["band"]
        if len(recs) != sum(self.COUNTS):
            raise StatError("%s.txt: %d bands, but the code moves %d" % (self.file, len(recs), sum(self.COUNTS)))
        out, speeds, n = b"", b"", 0
        for count in self.COUNTS:
            for _i in range(count):
                out += bytes([whole(*with_limits(recs[n], "lines", 1, 127)), 0, 0])
                speeds += w16(whole(*with_limits(recs[n], "speed", -0x8000, 0x7FFF)))
                recs[n].done()
                n += 1
            out += b"\0"
        return {self.file: out, "title_speeds": speeds}

    def lay(self, built):
        return built


class TitleSizes(Range):
    """For sizes 0 to 10 from which distance on a light has it, and how fast it goes round then."""

    def extract(self, rom):
        data, out = self.data(rom), []
        for i in range(11):
            out += ["", "size %d" % i, "  distance = %d" % u16(data, 2 * i), "  speed = %d" % u16(data, 22 + 2 * i)]
        return out

    def build(self, lines):
        recs = records(lines, self.file + ".txt", ("size",))["size"]
        if len(recs) != 11:
            raise StatError("%s.txt: there are 11 sizes" % self.file)
        cols = [[whole(*with_limits(recs[i], name, 0, 0x7FFF)) for i in range(11)] for name in ("distance", "speed")]
        for i in range(11):
            recs[i].done()
        if cols[0][0]:
            raise StatError("%s.txt: size 0 begins at distance 0" % self.file)
        if cols[0] != sorted(cols[0]):
            raise StatError("%s.txt: the distances must rise" % self.file)
        return b"".join(w16(v) for c in cols for v in c)


class TitlePictures(Range):
    """Pictures of the lights and of the points of their trails, each one piece, by size."""
    KINDS = (("trail", 11, 5), ("light", 13, 6))
    pointers = True

    def tables(self, data):
        """[(kind, table, count, size, [offsets of its pictures])]"""
        out, at = [], 0
        for kind, count, size in self.KINDS:
            ptr = [u16(data, at + 2 * i) - (self.at & 0xFFFF) for i in range(count)]
            out.append((kind, at, count, size, ptr))
            at = max(ptr) + size
        if at != len(data):
            raise StatError("bytes behind the pictures of the title")
        return out

    def extract(self, rom):
        data, out = self.data(rom), []
        for kind, _at, _count, _size, ptr in self.tables(data):
            for i, p in enumerate(ptr):
                out += ["", "%s %d" % (kind, i), "  large = %d" % data[p], "  place = %d %d" % (-signed(data[p + 2], 8), -signed(data[p + 1], 8)), "  tile = $%04X" % u16(data, p + 3)]
        return out

    def build(self, lines):
        recs, out = records(lines, self.file + ".txt", [k[0] for k in self.KINDS]), b""
        for kind, count, size in self.KINDS:
            if len(recs[kind]) != count:
                raise StatError("%s.txt: %d records '%s', but the code reads %d" % (self.file, len(recs[kind]), kind, count))
            last, start, body, table = None, 0, b"", b""
            for i in range(count):
                f = recs[kind][i]
                text, where = f.raw("place")
                part = text.split()
                if len(part) != 2:
                    raise StatError("%s: a place is two numbers, x and y" % where)
                x, y = (whole(v, -127, 128, where) for v in part)
                one = bytes([whole(*with_limits(f, "large", 0, 1)), -y & 0xFF, -x & 0xFF]) + w16(whole(*with_limits(f, "tile", 0, 0xFFFF)))
                f.done()
                if one != last:                     # neighbours that are alike share a picture
                    last, start = one, len(body)
                    body += one + b"\xFF" * (size - 5)
                table += w16((self.at & 0xFFFF) + len(out) + 2 * count + start)
            out += table + body
        if len(out) != self.end - self.at:
            raise StatError("%s.txt: %d bytes, but the range keeps its %d; records that follow each other and are alike share their bytes, so change those together" % (
                self.file, len(out), self.end - self.at))
        return out

    def pointers_of(self, data):
        return [(at + 2 * i, p) for _k, at, _c, _s, ptr in self.tables(data) for i, p in enumerate(ptr)]


class Map(Range):
    """A rectangle of map words without a header."""

    def __init__(self, at, end, label, file, notes, width):
        super().__init__(at, end, label, file, notes)
        self.width = width

    def extract(self, rom):
        return grid(self.data(rom), self.width)

    def build(self, lines):
        return ungrid(lines, self.file + ".txt", self.width, (self.end - self.at) // 2 // self.width)


def grid(data, width):
    return [""] + [" ".join("%04X" % u16(data, i + 2 * k) for k in range(width)) for i in range(0, len(data), 2 * width)]


def ungrid(lines, name, width, height):
    out, rows = b"", 0
    for n, raw in enumerate(lines, 1):
        words = T.strip(raw).split()
        if not words:
            continue
        where = "%s:%d" % (name, n)
        if len(words) != width:
            raise StatError("%s: a row has %d words, not %d" % (where, width, len(words)))
        for w in words:
            if len(w) != 4:
                raise StatError("%s: '%s' is no word of four hexadecimal digits" % (where, w))
            out += w16(whole("$" + w, 0, 0xFFFF, where))
        rows += 1
    if rows != height:
        raise StatError("%s: %d rows, not %d" % (name, rows, height))
    return out


__all__ = ["canon", "number"]
