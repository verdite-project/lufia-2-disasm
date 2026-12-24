"""The language of the menu texts: what 80:8878 prints (docs/formats/text.md).

A text is a row of letters ($10 and up) and commands (below $10, table 80:8E7C) that ends with 0. In a file it is a row of strings in quotes;
commands stand in { }. A piece is what lies between two labels. Code and data name the labels by address, so every piece stays where it is:
one that became shorter is filled up, one that became longer than its room is refused.
"""
import re

SCREEN, ROWS = 0x3000, 32                               # places on the map of layer 3 in RAM: 64 bytes a row, 2 a letter
NAMES = {4: "member", 5: "item", 6: "spell"}            # {name of ...}: what the number in the cell is
SIMPLE = {0x00: "end", 0x05: "mark", 0x07: "keep_colour", 0x08: "old_colour", 0x0A: "line", 0x0F: "nothing"}
OPS = {0: "=", 1: ">=", 2: "<"}
NOTHING = 0x0F


class MenuError(Exception):
    pass


def word(b, p):
    return b[p] | b[p + 1] << 8


def size(b, p):
    """Bytes of the command at p."""
    c = b[p]
    if c == 1:
        return 6 if b[p + 1] & 3 == 1 else 5
    if c == 2:
        kind = b[p + 1] & 0x7F
        if kind > 9:
            raise MenuError("command 2 with kind %d" % kind)
        return 5 if kind == 2 else 6 if kind >= 7 else 4
    if c == 3:
        flags = b[p + 1]
        if flags & 7 > 3:
            raise MenuError("condition with flags $%02X" % flags)
        return 4 if flags & 7 == 3 else 12 if flags & 8 else 8
    return {4: 2, 6: 3, 9: 2, 0xB: 3, 0xC: 2, 0xD: 5, 0xE: 3}.get(c, 1)


def pointer_at(b, p):
    """Offset in the command at p of the address of a text it goes to or puts in (same bank), or None."""
    if b[p] == 3:
        return size(b, p) - 2
    return 2 if b[p] == 2 and b[p + 1] & 0x7F == 0 else None


def digits(flags):
    """Bytes of the number that the flags of command 1 tell of: the first set bit from the top."""
    return next((n for n, bit in ((1, 0x80), (2, 0x40), (3, 0x20)) if flags & bit), 0)


def show(b, p, target):
    """The command at p as text. target(address): name of a label."""
    c, w = b[p], lambda i: "$%04X" % word(b, p + i)
    if c in SIMPLE:
        return SIMPLE[c]
    if c == 1:
        f = b[p + 1]
        at = "[%s]+$%02X" % (w(3), b[p + 5]) if f & 3 == 1 else w(3)
        return "number %s bytes %d digit %d" % (at, digits(f), b[p + 2]) + "".join(" " + n for n, bit in FLAGS if f & bit)
    if c == 2:
        k = b[p + 1]
        if k == 0:
            return "text " + target(word(b, p + 2))
        if k == 1:
            return "text [%s]" % w(2)
        if k == 2:
            return "text $%02X:%04X" % (b[p + 4], word(b, p + 2))
        if k == 3:
            return "text far [%s]" % w(2)
        if k in NAMES:
            return "%s %s" % (NAMES[k], w(2))
        return "%s [%s]+%s" % (NAMES[k - 3], w(2), w(4))
    if c == 3:
        f, n = b[p + 1], size(b, p)
        if f == 3:
            return "goto " + target(word(b, p + 2))
        op = "&" if f & 0x17 == 0x10 else OPS[f & 7]
        if f & 8:
            left, right = "[%s]+%s" % (w(2), w(4)), "[%s]+%s" % (w(6), w(8))
        else:
            left, right = w(2), "at " + w(4) if f & 0x60 == 0x20 else ("$%04X" if f & 0x80 or op == "&" else "%d") % word(b, p + 4)
        return "if%s %s %s %s goto %s" % (".w" if f & 0x80 else "", left, op, right, target(word(b, p + n - 2)))
    if c == 4:
        return "tile $%02X" % b[p + 1]
    if c == 6:
        return "from_mark %+d" % ((word(b, p + 1) ^ 0x8000) - 0x8000)
    if c == 9:
        return "style $%02X" % b[p + 1]
    if c == 0xB:
        v = word(b, p + 1) - SCREEN
        return "at %d,%d" % (v % 64 // 2, v // 64) if 0 <= v < 64 * ROWS and not v & 1 else "place $%04X" % (v + SCREEN)
    if c == 0xC:
        return "colour %d" % b[p + 1]
    if c == 0xD:
        return "colour table %s of %s" % (w(1), w(3))
    if c == 0xE:
        return "colour of %s" % w(1)
    raise MenuError("command $%02X" % c)


FLAGS = (("zeros", 2), ("signed", 4), ("bcd", 8), ("left", 0x10))
NUM = r"(\$[0-9A-Fa-f]+|\d+)"
CELL = r"(\$[0-9A-Fa-f]{4})"
BASED = r"\[" + CELL + r"\]\+(\$[0-9A-Fa-f]+)"


def value(s, top=0xFFFF):
    n = int(s[1:], 16) if s.startswith("$") else int(s)
    if n > top:
        raise MenuError("%s is too large" % s)
    return n


def lo_hi(*values):
    return b"".join(bytes((v & 255, v >> 8)) for v in values)


def parse(s, target):
    """Bytes of the command `s` (without the braces). target(name): address of a label."""
    for c, name in SIMPLE.items():
        if s == name:
            return bytes((c,))
    m = re.fullmatch(r"number (?:%s|%s) bytes ([123]) digit ([0-7])((?: (?:zeros|signed|bcd|left))*)" % (CELL, BASED), s)
    if m:
        f = {1: 0x80, 2: 0x40, 3: 0x20}[int(m[4])] | sum(bit for n, bit in FLAGS if n in m[6].split())
        if m[1]:
            return bytes((1, f, int(m[5]))) + lo_hi(value(m[1]))
        if f & 2:
            raise MenuError("{%s}: `zeros` does not go with an address in [ ]" % s)
        return bytes((1, f | 1, int(m[5]))) + lo_hi(value(m[2])) + bytes((value(m[3], 255),))
    m = re.fullmatch(r"text \$([0-9A-Fa-f]{2}):([0-9A-Fa-f]{4})", s)
    if m:
        return b"\2\2" + lo_hi(int(m[2], 16)) + bytes((int(m[1], 16),))
    m = re.fullmatch(r"text (far )?\[%s\]" % CELL, s)
    if m:
        return bytes((2, 3 if m[1] else 1)) + lo_hi(value(m[2]))
    m = re.fullmatch(r"(text|goto) (\w+|\$[0-9A-Fa-f]{4})", s)
    if m:
        return bytes((2, 0) if m[1] == "text" else (3, 3)) + lo_hi(target(m[2]))
    m = re.fullmatch(r"(member|item|spell) (?:%s|%s)" % (CELL, BASED), s)
    if m:
        k = next(k for k, n in NAMES.items() if n == m[1])
        return bytes((2, k)) + lo_hi(value(m[2])) if m[2] else bytes((2, k + 3)) + lo_hi(value(m[3]), value(m[4]))
    m = re.fullmatch(r"if(\.w)? (?:%s|%s) (=|>=|<|&) (?:%s|(at )?%s) goto (\w+|\$[0-9A-Fa-f]{4})" % (CELL, BASED, BASED, NUM), s)
    if m:
        f = (0x80 if m[1] else 0) | (0x10 if m[5] == "&" else next(k for k, n in OPS.items() if n == m[5]))
        if bool(m[2]) != bool(m[9]):
            raise MenuError("{%s}: either both sides are of the form [$0000]+$0000 or none" % s)
        if m[2]:
            f |= 0x20 if m[8] else 0 if f & 0x10 else 0x40
            return bytes((3, f)) + lo_hi(value(m[2]), value(m[9], 0xFFFF if m[1] or m[8] else 255), target(m[10]))
        return bytes((3, f | 8)) + lo_hi(value(m[3]), value(m[4]), value(m[6]), value(m[7]), target(m[10]))
    m = re.fullmatch(r"(tile|style|colour) " + NUM, s)
    if m:
        return bytes(({"tile": 4, "style": 9, "colour": 0xC}[m[1]], value(m[2], 7 if m[1] == "colour" else 255)))
    m = re.fullmatch(r"from_mark ([+-]\d+)", s)
    if m:
        return b"\6" + lo_hi(int(m[1]) & 0xFFFF)
    m = re.fullmatch(r"at (\d+),(\d+)", s)
    if m and int(m[1]) < 32 and int(m[2]) < ROWS:
        return b"\x0B" + lo_hi(SCREEN + 64 * int(m[2]) + 2 * int(m[1]))
    m = re.fullmatch(r"place " + CELL, s)
    if m:
        return b"\x0B" + lo_hi(value(m[1]))
    m = re.fullmatch(r"colour table %s of %s" % (CELL, CELL), s)
    if m:
        return b"\x0D" + lo_hi(value(m[1]), value(m[2]))
    m = re.fullmatch(r"colour of " + CELL, s)
    if m:
        return b"\x0E" + lo_hi(value(m[1]))
    raise MenuError("{%s} is not known (docs/formats/text.md lists the commands)" % s)


def letter(c):
    return chr(c) if 0x20 <= c < 0x7F and chr(c) not in "{}" else "{$%02X}" % c


def letters(s, target=None, lowest=0x10):
    """Bytes of the inside of a string. Without `target` only letters and {$xx} are allowed."""
    out = bytearray()
    for i, part in enumerate(re.split(r"\{([^{}]*)\}", s)):
        if i % 2 == 0:
            bad = [c for c in part if not 0x20 <= ord(c) < 0x7F or c in "{}"]
            if bad:
                raise MenuError("no letter for %s" % (bad[0] if bad[0].isprintable() else "U+%04X" % ord(bad[0])))
            out += part.encode("ascii")
        elif re.fullmatch(r"\$[0-9A-Fa-f]{2}", part) and int(part[1:], 16) >= lowest:
            out.append(int(part[1:], 16))
        elif target:
            out += parse(part, target)
        else:
            raise MenuError("{%s} is not possible here" % part)
    return bytes(out)


class Area:
    """A range of menu texts. entries: addresses inside a text at which code begins to print."""

    def __init__(self, name, start, end, entries=()):
        self.name, self.start, self.end, self.entries = name, start, end, entries

    def spans(self, b):
        p = 0
        while p < len(b):
            n = size(b, p) if b[p] < 0x10 else 1
            yield p, n
            p += n
        if p != len(b):
            raise MenuError("%s: a command runs over the end" % self.name)

    def inside(self, w):
        return self.start & 0xFFFF <= w < self.end & 0xFFFF

    def pointers(self, b):
        """[(offset of the word, address it holds)] of all addresses of texts of this area."""
        return [(p, a) for p, a in self.addresses(b) if self.inside(a & 0xFFFF)]

    def addresses(self, b):
        """The same with those of texts that stand elsewhere."""
        at = [p + pointer_at(b, p) for p, _n in self.spans(b) if b[p] < 0x10 and pointer_at(b, p)]
        return [(p, (self.start & 0xFF0000) | word(b, p)) for p in at]

    def labels(self, b):
        """Offsets at which a piece begins: behind every end, and wherever code or data points."""
        found = {0} | {a - self.start for a in self.entries} | {a - self.start for _p, a in self.pointers(b)}
        starts = {p for p, _n in self.spans(b)}
        found |= {p + 1 for p in starts if b[p] == 0 and p + 1 < len(b)}
        if not found <= starts:
            raise MenuError("%s: a pointer goes into the middle of a command" % self.name)
        return sorted(found)

    def label(self, at):
        a = self.start + at
        return "T%02X_%04X" % (a >> 16, a & 0xFFFF)

    def target(self, w):
        return self.label(w - (self.start & 0xFFFF)) if self.inside(w) else "$%04X" % w

    def extract(self, b):
        marks, rows, line = self.labels(b), [], ""
        edges = dict(zip(marks, marks[1:] + [len(b)]))

        def flush():
            nonlocal line
            if line:
                rows.append('  "%s"' % line)
            line = ""
        for p, _n in self.spans(b):
            if p in edges:
                flush()
                rows += ["", "%s:  room %d" % (self.label(p), edges[p] - p)]
            if b[p] >= 0x10:
                line += letter(b[p])
                continue
            s = show(b, p, self.target)
            if b[p] in (0x0B, 6) and line:
                flush()
            line += "{%s}" % s
            if b[p] in (0, 0x0A) or b[p] == 3:
                flush()
        flush()
        return rows

    def address(self, name):
        if name.startswith("$"):
            return value(name)
        m = re.fullmatch(r"T([0-9A-F]{2})_([0-9A-F]{4})", name)
        if m and int(m[1], 16) == self.start >> 16 and self.inside(int(m[2], 16)):
            return int(m[2], 16)
        raise MenuError("there is no label %s" % name)

    def build(self, rows):
        """rows: [(line number, text)] -> bytes, always as many as the range has."""
        pieces, now = {}, None
        for n, s in rows:
            m = re.fullmatch(r"(T[0-9A-F]{2}_[0-9A-F]{4}):(?:\s+room (\d+))?", s)
            if m:
                now = m[1]
                at = self.address(now) - (self.start & 0xFFFF)
                if at in pieces:
                    raise MenuError("line %d: %s stands twice" % (n, now))
                pieces[at] = (n, now, int(m[2] or 0), bytearray())
                continue
            m = re.fullmatch(r'"(.*)"', s)
            if not m or now is None:
                raise MenuError('line %d: a line is a label "T8E_0000:" or a string in quotes' % n)
            try:
                pieces[at][3].extend(letters(m[1], self.address))
            except MenuError as e:
                raise MenuError("line %d: %s" % (n, e))
        marks = sorted(pieces)
        if not marks or marks[0]:
            raise MenuError("the first label has to be %s" % self.label(0))
        out = bytearray()
        for at, to in zip(marks, marks[1:] + [self.end - self.start]):
            n, name, room, data = pieces[at]
            if room and room != to - at:
                raise MenuError("line %d: %s has the room up to the next label, %d bytes, not %d: labels must not be added or taken away" % (n, name, to - at, room))
            if len(data) > to - at:
                raise MenuError("line %d: %s has %d bytes, %d more than its room" % (n, name, len(data), len(data) + at - to))
            ends = data and data[self.last(data)] == 0
            out += data + bytes((0 if ends else NOTHING,)) * (to - at - len(data))
        return bytes(out)

    def last(self, b):
        return [p for p, _n in self.spans(bytes(b))][-1]
