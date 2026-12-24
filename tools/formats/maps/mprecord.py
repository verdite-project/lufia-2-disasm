"""The record of a map and the lists of treasure chests as text (docs/map.md, "The record of a map").

A record: its length, 21 offsets of tables from its own start, $FF, the tables. A table has rows of one size, the first byte is a number, and $FF ends it.
All tables without rows share the $FF at $2C. The paths have their steps behind the table, found by an offset in the row.
"""
import re

import mpblocks as B
from mpblocks import MapError
from mptext import At, lines, number, write

EMPTY, HEAD = 0x2C, 0x2D
D, X = "d", "x"                         # decimal: places in squares; hexadecimal: everything else
AT, AREA = ("at", 2, D), ("area", 4, D)
TABLES = {                              # offset of the word: name, fields behind the number (name, bytes, how written)
    0x02: ("doors", (AREA, ("stand_a", 4, D), ("stand_b", 4, D), ("kind", 1, X), ("way", 1, X))),
    0x04: ("door_kinds", (("layers", 1, X), ("open", 2, D), ("open_size", 2, D), ("closed", 2, D), ("closed_size", 2, D))),
    0x06: ("exits", (AREA, ("how", 1, X), ("to", 2, D), ("map", 1, X))),
    0x08: ("table_08", (AREA,)),
    0x0A: ("passages", (AREA,)),
    0x0C: ("zones", (AREA,)),
    0x0E: ("places", (AT,)),
    0x10: ("persons", (AT, AREA, ("flags", 1, X))),
    0x12: ("paths", (AT, ("flags", 1, X))),
    0x14: ("areas", (AREA,)),
    0x16: ("pieces", (("layers", 1, X), ("from", 2, D), ("size", 2, D), ("effect", 1, X), ("flags", 2, X), ("becomes", 1, X))),
    0x18: ("table_18", (AT,)),
    0x1A: ("effect_1a", (AT,)),
    0x1C: ("sword", (AT,)),
    0x1E: ("effect_1e", (AT,)),
    0x20: ("ahead", (AT,)),
    0x22: ("logic_places", (AT,)),
    0x24: ("logic_areas", (AREA,)),
    0x26: ("chests", (AT, ("kind", 1, X))),
    0x28: ("things", (AT,)),
    0x2A: ("effect_2a", (AT,)),
}
KEYS = {name: k for k, (name, _f) in TABLES.items()}
PATHS = 0x12
MAX = 0x800                             # what mapRecord has


def show_field(how, b):
    return ",".join("%d" % v for v in b) if how == D else "$" + "".join("%02X" % v for v in reversed(b))


def decode(r):
    """[(key, [row bytes], [steps of the paths])] in the order of the tables."""
    offsets = {k: B.word(r, k) for k in TABLES}
    if r[EMPTY] != 0xFF:
        raise MapError("no $FF at $2C")
    out, at = [], HEAD
    for start, k in sorted((v, k) for k, v in offsets.items() if v != EMPTY):
        if start != at:
            raise MapError("a gap in front of table $%02X" % k)
        size = 1 + sum(f[1] for f in TABLES[k][1]) + (2 if k == PATHS else 0)
        rows, steps = [], []
        while r[at] != 0xFF:
            rows.append(bytes(r[at:at + size]))
            at += size
        at += 1
        if k == PATHS:
            nexts = sorted(v for v in offsets.values() if v > at) + [len(r)]
            places = [B.word(row, 4) for row in rows]
            if places != sorted(places) or (places and places[0] != at):
                raise MapError("the paths do not lie in order")
            steps = [bytes(r[a:b]) for a, b in zip(places, places[1:] + [nexts[0]])]
            rows, at = [row[:4] for row in rows], nexts[0]
        out.append((k, rows, steps))
    if at != len(r) or B.word(r, 0) != len(r):
        raise MapError("%d bytes behind the last table" % (len(r) - at))
    return out


def encode(tables):
    head, body = {k: EMPTY for k in TABLES}, bytearray()
    for k, rows, steps in tables:
        at = HEAD + len(body)
        head[k] = at
        if k == PATHS:
            place = at + 6 * len(rows) + 1
            for row, path in zip(rows, steps):
                body += row + place.to_bytes(2, "little")
                place += len(path)
            body += b"\xFF" + b"".join(steps)
        else:
            body += b"".join(rows) + b"\xFF"
    size = HEAD + len(body)
    if size > MAX:
        raise MapError("the record has %d bytes; there is room for %d" % (size, MAX))
    return B.words([size] + [head[k] for k in sorted(TABLES)]) + b"\xFF" + bytes(body)


def show(tables, m):
    out = ["# Record of map $%02X (docs/map.md): places in squares of 16 pixels; an area is left,top,right,bottom, the last two just outside.\n" % m]
    for k, rows, steps in tables:
        name, fields = TABLES[k]
        out.append("\ntable %s\n" % name)
        for i, row in enumerate(rows):
            at, text = 1, []
            for field, size, how in fields:
                text.append("%s=%s" % (field, show_field(how, row[at:at + size])))
                at += size
            if k == PATHS:
                text.append("steps=" + steps[i].hex(" ").upper())
            out.append("  $%02X  %s\n" % (row[0], " ".join(text)))
    return "".join(out)


def parse_field(name, size, how, text):
    if how == D:
        f = text.split(",")
        if len(f) != size:
            raise MapError("%s= has %d numbers, not %d" % (name, size, len(f)))
        return bytes(number(v, 255, name) for v in f)
    return number(text, 256 ** size - 1, name).to_bytes(size, "little")


def parse_row(k, line):
    fields = {f[0]: f[1:] for f in TABLES[k][1]}
    n, _, rest = line.partition(" ")
    steps = b""
    if k == PATHS:
        m = re.search(r"\bsteps=([0-9A-Fa-f ]*)$", rest)
        try:
            steps = bytes.fromhex(m[1])
        except (TypeError, ValueError):
            raise MapError("a path needs steps= and bytes in hexadecimal at the end of its line") from None
        if not steps:
            raise MapError("a path without steps")
        rest = rest[:m.start()]
    got = {}
    for item in rest.split():
        name, eq, v = item.partition("=")
        if not eq or name not in fields:
            raise MapError("%r is not one of %s" % (item, " ".join("%s=" % f for f in fields)))
        if name in got:
            raise MapError("%s= is there twice" % name)
        got[name] = parse_field(name, fields[name][0], fields[name][1], v)
        if name.endswith("area") and (v := got[name]) and not (v[0] <= v[2] and v[1] <= v[3]):
            raise MapError("area=%s goes backwards" % item[5:])
    for name in fields:
        if name not in got:
            raise MapError("%s= is missing" % name)
    return bytes([number(n, 254, "number of the row")]) + b"".join(got[name] for name in fields), steps


def load(path):
    tables, now = [], None
    for n, line in lines(path):
        with At(path, n):
            if line.startswith("table "):
                name = line[6:].strip()
                if name not in KEYS:
                    raise MapError("there is no table %s; the tables are %s" % (name, " ".join(KEYS)))
                if any(t[0] == KEYS[name] for t in tables):
                    raise MapError("table %s is there twice" % name)
                now = (KEYS[name], [], [])
                tables.append(now)
            elif now is None:
                raise MapError("a row in front of the first table")
            else:
                row, steps = parse_row(now[0], line)
                now[1].append(row)
                now[2].append(steps)
    with At(path):
        return encode(tables)


# ---- treasure chests --------------------------------------------------------------------------------------------------------------------------------
LISTS, CHEST_MAPS, CHEST_BITS = 256, 242, 256
CHESTS_HEAD = """# Treasure chests (docs/map.md). Each has its number in table `chests` of the map's record, its own bit (0 to 255) in the list of open chests, and the item.
# `stays`: a chest that is never filled again. counted: how many chests the game says that there are.
"""


def decode_chests(b):
    lists = []
    at = 2 * LISTS
    for m in range(CHEST_MAPS):
        if m and B.word(b, 2 * m) != at:
            raise MapError("the lists of the chests do not lie in order")
        rows = []
        while b[at] != 0xFF:
            rows.append(tuple(b[at:at + 3]))
            at += 3
        at += 1
        lists.append(rows)
    if at != len(b) or any(v != 0xFF for v in b[2 * CHEST_MAPS:2 * LISTS]) or lists[0]:
        raise MapError("the lists of the chests have an unknown form")
    return B.word(b, 0), lists


def encode_chests(count, lists):
    body = bytearray()
    head = []
    for rows in lists:
        head.append(2 * LISTS + len(body))
        body += b"".join(bytes(r) for r in rows) + b"\xFF"
    head[0] = count
    return B.words(head) + b"\xFF" * (2 * (LISTS - CHEST_MAPS)) + bytes(body)


def save_chests(path, count, lists):
    out = [CHESTS_HEAD, "counted %d\n" % count]
    for m, rows in enumerate(lists):
        for a, b, c in rows:
            out.append("map $%02X  chest=%d bit=%d item=$%03X%s\n" % (m, a & 31, b | (a & 0x80) << 1, c | (a & 0x40) << 2, " stays" if a & 0x20 else ""))
    write(path, "".join(out))


def load_chests(path):
    count, lists, bits = None, [[] for _ in range(CHEST_MAPS)], {}
    for n, line in lines(path):
        with At(path, n):
            f = line.split()
            if f[0] == "counted" and len(f) == 2:
                count = number(f[1], 999, "counted")
                continue
            m = re.fullmatch(r"map (\S+) +chest=(\S+) bit=(\S+) item=(\S+)( stays)?", " ".join(f))
            if not m:
                raise MapError("want: map $XX chest=N bit=N item=$NNN, and `stays` at the end if it is so")
            at, chest = number(m[1], CHEST_MAPS - 1, "map", 1), number(m[2], 30, "chest")
            bit, item = number(m[3], CHEST_BITS - 1, "bit"), number(m[4], 0x1FF, "item")
            if bit in bits:
                raise MapError("bit %d belongs to the chest in line %d already" % (bit, bits[bit]))
            if any(r[0] & 31 == chest for r in lists[at]):
                raise MapError("map %s has chest %d already" % (m[1], chest))
            bits[bit] = n
            lists[at].append((chest | (0x20 if m[5] else 0) | (0x40 if item > 255 else 0) | (0x80 if bit > 255 else 0), bit & 255, item & 255))
    with At(path):
        if count is None:
            raise MapError("the line `counted` is missing")
    return encode_chests(count, lists)
