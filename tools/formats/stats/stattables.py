"""The tables of the numbers: where they are, what a record holds, and their text (docs/formats/stats.md).

A text file is a list of records. A record begins with a line at the left edge, `enemy 12`, then come its fields, `name = value`,
and then its scripts. ';' begins a comment. The numbers of two records that are the same record stand side by side.
"""
import re

import statscript as S
from statscript import StatError, number, u16
from snesdis.c816 import to_off

NOTE = " ; "


def strip(line):
    """The line without its comment; a ';' in a text between quotes stays."""
    out, quoted = [], False
    for ch in line:
        if ch == '"':
            quoted = not quoted
        if ch == ";" and not quoted:
            break
        out.append(ch)
    return "".join(out).rstrip()


def parse(lines, name):
    """[(kind, [numbers], {field: (value, where)}, [(where, script line)])]"""
    out = []
    for n, raw in enumerate(lines, 1):
        line, where = strip(raw), "%s:%d" % (name, n)
        if not line:
            continue
        m = re.fullmatch(r"([a-z]\w*)((?:\s+\d+)*)", line)
        if m and not line.endswith(":"):
            out.append((m.group(1), [int(x) for x in m.group(2).split()], {}, [], where))
            continue
        if not out:
            raise StatError("%s: a line before the first record" % where)
        m = re.match(r"\s+([\w.]+)\s*=\s*(.*)", line)
        if m and not out[-1][3]:
            if m.group(1) in out[-1][2]:
                raise StatError("%s: '%s' twice in one record" % (where, m.group(1)))
            out[-1][2][m.group(1)] = (m.group(2).strip(), where)
        elif m:
            raise StatError("%s: a field behind a script" % where)
        else:
            out[-1][3].append((where, line.strip()))
    return out


def quote(data):
    return '"' + "".join(chr(c) if 32 <= c < 127 and c not in (34, 92) else "\\x%02X" % c for c in data) + '"'


def unquote(text):
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        raise StatError("a text stands between quotes")
    out, body = bytearray(), text[1:-1]
    i = 0
    while i < len(body):
        if body[i] == "\\":
            m = re.match(r"\\x([0-9A-Fa-f]{2})", body[i:])
            if not m:
                raise StatError("only \\xNN may follow a backslash")
            out.append(int(m.group(1), 16))
            i += 4
        elif not 32 <= ord(body[i]) < 127:
            raise StatError("no such letter: %s" % body[i])
        else:
            out.append(ord(body[i]))
            i += 1
    return bytes(out)


# ---- fields of a fixed place: (name, form). b byte, w word, W byte that counts twice, t long number of 3 bytes, m mask in hex,
# M mask of a word, sN text of N letters, z text that ends with 0, bN / wN several numbers
def size(form):
    return {"b": 1, "w": 2, "t": 3, "m": 1, "M": 2}[form[0]] * (int(form[1:]) if form[1:] else 1) if form[0] != "s" else int(form[1:])


def show(form, data):
    if form[0] == "s":
        return quote(data)
    one = size(form[0])
    vals = [int.from_bytes(data[i:i + one], "little") for i in range(0, len(data), one)]
    return " ".join("$%0*X" % (2 * one, v) if form[0] in "mM" else str(v) for v in vals)


def read(form, text):
    if form[0] == "s":
        data = unquote(text)
        n = int(form[1:])
        if len(data) > n:
            raise StatError("longer than %d letters" % n)
        return data.ljust(n)
    one, count = size(form[0]), int(form[1:]) if form[1:] else 1
    vals = text.split()
    if len(vals) != count:
        raise StatError("%d numbers, not %d" % (count, len(vals)))
    return b"".join(number(v, 256 ** one - 1).to_bytes(one, "little") for v in vals)


class Fields:
    """Reads the fields of a parsed record once each; what is left over is an error."""

    def __init__(self, record):
        self.kind, self.numbers, self.fields, self.script, self.where = record
        self.used = set()

    def has(self, name):
        return name in self.fields

    def raw(self, name):
        if name not in self.fields:
            raise StatError("%s: no '%s' in this record" % (self.where, name))
        self.used.add(name)
        return self.fields[name]

    def get(self, name, form):
        text, where = self.raw(name)
        try:
            return read(form, text)
        except StatError as e:
            raise StatError("%s: %s" % (where, e)) from None

    def values(self, name, high, low=0):
        """The numbers of a field that may have any count of them."""
        text, where = self.raw(name)
        try:
            return [number(v, high, low) for v in text.split()]
        except StatError as e:
            raise StatError("%s: %s" % (where, e)) from None

    def one(self, name, high, low=0):
        """The one number of a field."""
        text, where = self.raw(name)
        try:
            return number(text, high, low)
        except StatError as e:
            raise StatError("%s: %s" % (where, e)) from None

    def done(self):
        left = [n for n in self.fields if n not in self.used]
        if left:
            raise StatError("%s: no field '%s' here" % (self.fields[left[0]][1], left[0]))


def show_fields(layout, data, at=0):
    out = []
    for name, form in layout:
        n = size(form)
        out.append("  %s = %s" % (name, show(form, data[at:at + n])))
        at += n
    return out


def read_fields(layout, f):
    return b"".join(f.get(name, form) for name, form in layout)


# ---- a table of words, each the distance of a record from the table, and the records
class Table:
    kind = ""
    count = None                 # entries, or None: as many as fit in front of the first record
    low = 0                      # an entry of 0 is none
    length = 0                   # of a record, if all have the same

    def __init__(self, at, end, label, file, notes):
        self.at, self.end, self.label, self.file, self.notes = at, end, label, file, notes

    def data(self, rom):
        return rom[to_off(self.at):to_off(self.at) + self.end - self.at]

    def pointers(self, data):
        n = self.count
        if n is None:
            n, first = 0, len(data)
            while 2 * n < first:
                p = u16(data, 2 * n)
                first, n = min(first, p or first), n + 1
        return [u16(data, 2 * i) for i in range(n)]

    def extract(self, rom, names):
        data = self.data(rom)
        ptr = self.pointers(data)
        starts = sorted({p for p in ptr if p})
        if self.length:                      # records nothing points at
            starts = list(range(starts[0], len(data), self.length))
        if starts[0] != 2 * len(ptr):
            raise StatError("%s: bytes between the table and the first record" % self.file)
        out = []
        for p, q in zip(starts, starts[1:] + [len(data)]):
            nums = [i for i, x in enumerate(ptr) if x == p]
            out += ["", " ".join([self.kind] + [str(i) for i in nums]) + (self.title(nums[0], names) if nums else NOTE + "nothing points at this one")]
            out += self.show(data[p:q], names)
        return out

    def title(self, n, names):
        return "%s%s" % (NOTE, names[self.kind][n]) if self.kind in names and names[self.kind].get(n) else ""

    def build(self, records):
        entries, body = {}, bytearray()
        for r in records:
            f = Fields(r)
            if f.kind != self.kind or not f.numbers and not self.length:
                raise StatError("%s: '%s' and its number begin a record" % (f.where, self.kind))
            data = self.make(f)
            f.done()
            for n in f.numbers:
                if n in entries:
                    raise StatError("%s: %s %d twice" % (f.where, self.kind, n))
                entries[n] = len(body)
            body += data
        count = max(entries) + 1
        if self.count:
            count = self.count
            if max(entries) >= count:
                raise StatError("%s: the numbers end at %d" % (self.file, count - 1))
        missing = [n for n in range(count) if n not in entries]
        if missing and self.low is None:
            raise StatError("%s: no %s %d" % (self.file, self.kind, missing[0]))
        if 2 * count + len(body) > 0x8000:
            raise StatError("%s: more than a bank holds" % self.file)
        return b"".join((2 * count + entries[n] if n in entries else 0).to_bytes(2, "little") for n in range(count)) + bytes(body)


class Scripted(Table):
    """Records with fields and scripts; an entry of a script is a field with a label."""
    low = None

    def note(self, names):
        def of(name, args):
            v = args[0][1] if args else 0
            table = {"useItem": "item", "ifWearing": "item", "cast": "spell", "castFree": "spell", "castSilent": "spell", "call": "enemy",
                     "library": "library", "capsuleSkill": "capsuleskill"}.get(name)
            return names.get(table, {}).get(v, "")
        return of

    def scripts(self, data, start, entries, names):
        labels = {}
        for name, at in entries:
            labels.setdefault(at, name)
        return labels, S.text(data, start, labels, self.note(names))

    def assemble(self, f, start):
        return S.assemble(f.script, start)

    def entry(self, f, labels, name):
        label, where = f.raw(name)
        if label == "none":
            return 0
        if label not in labels:
            raise StatError("%s: no label '%s' in this record" % (where, label))
        return labels[label]


class Enemies(Scripted):
    kind = "enemy"
    HEAD = [("name", "s13"), ("unknown_0D", "b"), ("rowChance", "b"), ("picture", "b"), ("palette", "b"), ("maxHp", "w"), ("maxMp", "w"),
            ("attack", "w"), ("defense", "w"), ("agility", "W"), ("intelligence", "W"), ("guts", "W"), ("magicResistance", "W"),
            ("exp", "w"), ("gold", "w")]
    EXTRA = {3: "drop", 6: "unknown_06", 7: "turn", 8: "struck"}

    def show(self, data, names):
        out, at = [], 0
        for name, form in self.HEAD:
            n = 1 if form == "W" else size(form)
            out.append("  %s = %s" % (name, 2 * data[at] if form == "W" else show(form, data[at:at + n])))
            at += n
        entries = []
        while data[at]:
            kind, value = data[at], u16(data, at + 1)
            at += 3
            if kind == 3:
                line = "  drop = item %d, chance %d" % (value & 0x1FF, value >> 9)
                out.append(line + NOTE + names["item"].get(value & 0x1FF, ""))
            else:
                entries.append((self.EXTRA[kind], value))
        at += 1
        labels, lines = self.scripts(data, at, entries, names)
        return out + ["  %s = %s" % (name, labels[v]) for name, v in entries] + lines

    def make(self, f):
        head = bytearray()
        for name, form in self.HEAD:
            if form == "W":
                v = f.one(name, 510)
                if v & 1:
                    raise StatError("%s: %s is kept as its half and must be even" % (f.raw(name)[1], name))
                head.append(v // 2)
            else:
                head += f.get(name, form)
        order = [n for n in f.fields if n in self.EXTRA.values()]
        start = len(head) + 3 * len(order) + 1
        body, labels = self.assemble(f, start)
        for name in order:
            kind = {v: k for k, v in self.EXTRA.items()}[name]
            if kind == 3:
                text, where = f.raw(name)
                m = re.fullmatch(r"item (\d+), chance (\d+)", text)
                if not m or int(m.group(1)) > 0x1FF or int(m.group(2)) > 0x7F:
                    raise StatError("%s: 'item 0-511, chance 0-127'" % where)
                value = int(m.group(1)) | int(m.group(2)) << 9
            else:
                value = self.entry(f, labels, name)
            head += bytes([kind]) + value.to_bytes(2, "little")
        return bytes(head) + b"\0" + body


class Items(Scripted):
    kind = "item"
    HEAD = [("flags", "m"), ("flags1", "m"), ("cursor", "m"), ("icon", "m"), ("sprite", "b"), ("price", "w"), ("slots", "m"), ("wearers", "m")]
    WORDS = ["menu", "fight", "hit", "struck", "attack", "defense", "strength", "agility", "intelligence", "guts", "magicResistance",
             None, None, "effect", "unknown_0E", "ipSkill"]
    # (words 0 to 3 are scripts)

    def show(self, data, names):
        out = show_fields(self.HEAD, data)
        mask, at, entries, values = int.from_bytes(data[9:13], "little"), 13, [], []
        for i in range(32):
            if mask >> i & 1:
                name = self.WORDS[i] if i < 16 else None
                if name is None:
                    raise StatError("a word %d in a record of an item" % i)
                (entries if i < 4 else values).append((name, u16(data, at)))
                at += 2
        labels, lines = self.scripts(data, at, entries, names)
        out += ["  %s = %s" % (name, labels[v]) for name, v in entries]
        for name, v in values:
            line = "  %s = %d" % (name, v if v < 0x8000 else v - 0x10000)
            out.append(line + NOTE + names["ipskill"].get(v, "") if name == "ipSkill" else line)
        return out + lines

    def make(self, f):
        head = read_fields(self.HEAD, f)
        have = [i for i, n in enumerate(self.WORDS) if n and f.has(n)]
        body, labels = self.assemble(f, 13 + 2 * len(have))
        mask, words = 0, b""
        for i in have:
            mask |= 1 << i
            if i < 4:
                v = self.entry(f, labels, self.WORDS[i])
            else:
                v = f.one(self.WORDS[i], 0xFFFF, -0x8000) & 0xFFFF
            words += v.to_bytes(2, "little")
        return head + mask.to_bytes(4, "little") + words + body


class Spells(Scripted):
    kind = "spell"
    HEAD = [("name", "s8"), ("flags", "m"), ("unknown_09", "b"), ("learners", "m"), ("cursor", "m"), ("mp", "b"), ("unknown_0D", "w"), ("price", "w")]

    def show(self, data, names):
        labels, lines = self.scripts(data, 0x13, [("cast", u16(data, 0x11))], names)
        return show_fields(self.HEAD, data) + ["  script = " + labels[u16(data, 0x11)]] + lines

    def make(self, f):
        head = read_fields(self.HEAD, f)
        body, labels = self.assemble(f, 0x13)
        return head + self.entry(f, labels, "script").to_bytes(2, "little") + body


class Plain(Scripted):
    """Fields, and a script behind them that is always run from there."""
    HEAD = []

    def show(self, data, names):
        n = sum(size(form) for _n, form in self.HEAD)
        return show_fields(self.HEAD, data) + self.scripts(data, n, [("start", n)], names)[1]

    def make(self, f):
        head = read_fields(self.HEAD, f)
        body, labels = self.assemble(f, len(head))
        if labels.get("start", len(head)) != len(head):
            raise StatError("%s: 'start:' is the first line of the script" % f.where)
        return head + body


class Library(Plain):
    kind = "library"


class IpEffects(Plain):
    kind = "ipeffect"
    HEAD = [("unknown_00", "b")]


class CapsuleSkills(Plain):
    kind = "capsuleskill"
    HEAD = [("nameNumber", "b"), ("effect", "b")]


class Capsules(Scripted):
    kind = "capsule"
    HEAD = [("name", "s13"), ("stage", "b"), ("element", "m"), ("skills", "b3"), ("bondSkills", "b3"), ("maxHp", "b"), ("attack", "b"), ("defense", "b"),
            ("strength", "b"), ("agility", "b"), ("intelligence", "b"), ("guts", "b"), ("magicResistance", "b"), ("growth", "b6")]
    WORDS = ["unknown_23", "turn", "struck", "unknown_29"]

    def show(self, data, names):
        n = sum(size(form) for _n, form in self.HEAD)
        words = [(w, u16(data, n + 2 * i)) for i, w in enumerate(self.WORDS)]
        labels, lines = self.scripts(data, n + 8, [(w, v) for w, v in words if v], names)
        return show_fields(self.HEAD, data) + ["  %s = %s" % (w, labels[v] if v else "none") for w, v in words] + lines

    def make(self, f):
        head = read_fields(self.HEAD, f)
        body, labels = self.assemble(f, len(head) + 8)
        return head + b"".join(self.entry(f, labels, w).to_bytes(2, "little") for w in self.WORDS) + body


class Shops(Table):
    kind = "shop"
    count = 256
    LISTS = [(0x02, "tools", 2), (0x04, "goods", 2), (0x08, "weapons", 2), (0x10, "armor", 2), (0x20, "spells", 1)]

    def show(self, data, names):
        out = ["  unknown_00 = %d" % data[0], "  more = $%04X" % (u16(data, 1) & ~0x3E)]
        mask, at = u16(data, 1), 3
        for bit, name, n in self.LISTS:
            if not mask & bit:
                continue
            vals, end = [], 0 if n == 2 else 0xFF
            while True:
                v = int.from_bytes(data[at:at + n], "little")
                at += n
                if v == end:
                    break
                vals.append(v)
            table = names["spell" if n == 1 else "item"]
            out.append("  %s = %s%s%s" % (name, " ".join(map(str, vals)), NOTE, ", ".join(table.get(v, "?") for v in vals)))
        if at != len(data):
            raise StatError("a shop with bytes behind its lists")
        return out

    def make(self, f):
        mask, body = f.one("more", 0xFFFF), b""
        for bit, name, n in self.LISTS:
            if f.has(name):
                mask |= bit
                body += b"".join(v.to_bytes(n, "little") for v in f.values(name, 0x1FF if n == 2 else 0xFE, 1 if n == 2 else 0))
                body += b"\0\0" if n == 2 else b"\xFF"
        return f.get("unknown_00", "b") + mask.to_bytes(2, "little") + body


class Formations(Table):
    kind = "formation"
    low = None
    length = 30
    TAIL = [("unknown_12", "b"), ("exp", "w"), ("gold", "w"), ("onBackground", "b"), ("special", "b"), ("firstStrike", "b"), ("unknown_1A", "b4")]

    def show(self, data, names):
        out = []
        for i in range(6):
            if data[i] != 0xFF:
                out.append("  enemy%d = %d at %d %d%s%s" % (i + 1, data[i], data[6 + 2 * i], data[7 + 2 * i], NOTE, names["enemy"].get(data[i], "")))
            elif data[6 + 2 * i:8 + 2 * i] != b"\0\0":
                raise StatError("a place without an enemy")
        return out + show_fields(self.TAIL, data, 18)

    def make(self, f):
        who, places = b"", b""
        for i in range(6):
            name = "enemy%d" % (i + 1)
            if not f.has(name):
                who, places = who + b"\xFF", places + b"\0\0"
                continue
            text, where = f.raw(name)
            m = re.fullmatch(r"(\d+) at (\d+) (\d+)", text)
            if not m or max(map(int, m.groups())) > 255:
                raise StatError("%s: 'number at x y'" % where)
            who, places = who + bytes([int(m.group(1))]), places + bytes([int(m.group(2)), int(m.group(3))])
        return who + places + read_fields(self.TAIL, f)


class MapGroups(Table):
    """For each map the groups of its zones. Maps without any share the place of the next list."""
    kind = "map"
    low = None

    def extract(self, rom, names):
        data = self.data(rom)
        ptr = self.pointers(data)
        if ptr != sorted(ptr) or ptr[0] != 2 * len(ptr):
            raise StatError("%s: the lists are not in the order of the maps" % self.file)
        out = []
        for i, (p, q) in enumerate(zip(ptr, ptr[1:] + [len(data)])):
            if q > p:
                out += ["", "map %d" % i, "  groups = " + " ".join(map(str, data[p:q]))]
        self.count = len(ptr)
        return out

    def build(self, records):
        lists = {}
        for r in records:
            f = Fields(r)
            if f.kind != self.kind or len(f.numbers) != 1 or f.numbers[0] in lists or f.numbers[0] >= self.COUNT:
                raise StatError("%s: 'map' and a number below %d that no other record has" % (f.where, self.COUNT))
            lists[f.numbers[0]] = bytes(f.values("groups", 0xFF))
            f.done()
        words, body = b"", b""
        for i in range(self.COUNT):
            words += (2 * self.COUNT + len(body)).to_bytes(2, "little")
            body += lists.get(i, b"")
        return words + body

    COUNT = 248


class Rows:
    """A table of records of one length without a table in front."""

    def __init__(self, at, end, label, file, notes, kind, layout, comment=None):
        self.at, self.end, self.label, self.file, self.notes = at, end, label, file, notes
        self.kind, self.layout, self.comment = kind, layout, comment
        self.size = sum(size(form) for _n, form in layout)

    data = Table.data

    def extract(self, rom, names):
        data, out = self.data(rom), []
        if len(data) % self.size:
            raise StatError("%s: %d bytes are no records of %d" % (self.file, len(data), self.size))
        for i in range(0, len(data), self.size):
            one = data[i:i + self.size]
            note = self.comment(one, names) if self.comment else names.get(self.kind, {}).get(i // self.size, "")
            out += ["", "%s %d%s" % (self.kind, i // self.size, NOTE + note if note else "")] + show_fields(self.layout, one)
        return out

    def build(self, records):
        out = {}
        for r in records:
            f = Fields(r)
            if f.kind != self.kind or len(f.numbers) != 1 or f.numbers[0] in out:
                raise StatError("%s: '%s' and a number of its own begin a record" % (f.where, self.kind))
            out[f.numbers[0]] = read_fields(self.layout, f)
            f.done()
        if sorted(out) != list(range(len(out))):
            raise StatError("%s: a number is missing between 0 and %d" % (self.file, max(out)))
        return b"".join(out[i] for i in range(len(out)))


def group_note(data, names):
    who = data[2:] if data[0] == 0xFF and data[1] != 0xFF else data
    return ", ".join(names["enemy"].get(v, "?") for v in who if v != 0xFF)


class IpSkills:
    """84:8F10: words, addresses in the bank, and the records behind them."""
    at, end, label, file = 0x848F10, 0x849B3E, "IpSkill_Table", "ip_skills"
    notes = "The IP skills that items carry. effect = number of its script in ip_effects.txt."
    kind = "ipskill"
    HEAD = [("script", "w"), ("effect", "b"), ("cursor", "m"), ("cursorMask", "m"), ("cost", "b")]
    data = Table.data

    def records(self, rom):
        data = self.data(rom)
        n = (u16(data, 0) - (self.at & 0xFFFF)) // 2
        return data, [u16(data, 2 * i) - (self.at & 0xFFFF) for i in range(n)]

    def extract(self, rom, names):
        data, ptr = self.records(rom)
        if ptr != sorted(ptr):
            raise StatError("the IP skills are not in order")
        out = []
        for i, (p, q) in enumerate(zip(ptr, ptr[1:] + [len(data)])):
            if data[q - 1] or 0 in data[p + 6:q - 1]:
                raise StatError("the name of an IP skill ends with a 0")
            out += ["", "ipskill %d" % i, "  name = " + quote(data[p + 6:q - 1])] + show_fields(self.HEAD, data, p)
        return out

    def build(self, records):
        out = {}
        for r in records:
            f = Fields(r)
            if f.kind != self.kind or len(f.numbers) != 1 or f.numbers[0] in out:
                raise StatError("%s: 'ipskill' and a number of its own begin a record" % f.where)
            name, where = f.raw("name")
            try:
                name = unquote(name)
            except StatError as e:
                raise StatError("%s: %s" % (where, e)) from None
            if len(name) > 37:
                raise StatError("%s: longer than the line of the fight" % where)
            out[f.numbers[0]] = read_fields(self.HEAD, f) + name + b"\0"
            f.done()
        if sorted(out) != list(range(len(out))):
            raise StatError("ip_skills: a number is missing")
        words, body = b"", b""
        for i in range(len(out)):
            words += ((self.at & 0xFFFF) + 2 * len(out) + len(body)).to_bytes(2, "little")
            body += out[i]
        return words + body

    @staticmethod
    def pointers_of(data):
        """[(offset, distance from the table)] of the words in a built or original table."""
        base = IpSkills.at & 0xFFFF
        return [(i, u16(data, i) - base) for i in range(0, u16(data, 0) - base, 2)]
