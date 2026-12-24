"""The other texts: names, descriptions, attacks, places and the credits (docs/formats/text.md). Each class turns one range into lines and back."""
import re

import textmenu as M
from textmenu import MenuError as TextFault, word


def quoted(s, n):
    m = re.fullmatch(r'"(.*)"', s)
    if not m:
        raise TextFault("line %d: a text stands in quotes" % n)
    return m[1]


class Table:
    """A table of words, one for each number, and behind it the texts, each with a 0. Every word counts from `base`."""
    head = 0                                            # bytes in front of the letters of each text
    last = b""                                          # behind the table of words
    room = 0                                            # zeros behind the texts that belong to the range: it keeps its size while they last

    def __init__(self, name, start, end, base=0, count=None):
        self.name, self.start, self.end, self.base, self.count = name, start, end, base, count

    def split(self, b):
        """([offset of the text of each number], offset of the first text)."""
        n = self.count or (word(b, 0) - self.base) // 2
        return [word(b, 2 * i) - self.base for i in range(n)], 2 * n + len(self.last)

    def text(self, b, p):
        """(line, offset behind it)"""
        q = b.index(0, p + self.head)
        return '"%s"' % "".join(map(M.letter, b[p + self.head:q])), q + 1

    def pack(self, s, n):
        return M.letters(quoted(s, n)) + b"\0"

    def extract(self, b):
        """A line for each text, in the order in which they stand: numbers that have it, text."""
        at, p = self.split(b)
        numbers, rows = {}, []
        for i, q in enumerate(at):
            numbers.setdefault(q, []).append(str(i))
        for q in sorted(numbers):
            if q != p:
                raise TextFault("%s %s: the text stands at %d, not at %d" % (self.name, numbers[q][0], q, p))
            s, p = self.text(b, q)
            rows.append("%s: %s" % (" ".join(numbers[q]), s))
        if len(b) - p != self.room or any(b[p:]):
            raise TextFault("%s: %d bytes behind the last text" % (self.name, len(b) - p))
        return rows

    def build(self, rows):
        at, body = {}, bytearray()
        for line, s in rows:
            m = re.fullmatch(r"(\d+(?: \d+)*): (.*)", s)
            if not m:
                raise TextFault('line %d: a line is 0: "text" or 0 5 7: "text" for numbers with the same text' % line)
            for i in map(int, m[1].split()):
                if i in at:
                    raise TextFault("line %d: number %d stands twice" % (line, i))
                at[i] = len(body)
            try:
                body += self.pack(m[2], line)
            except TextFault as e:
                raise TextFault(str(e) if str(e).startswith("line") else "line %d: %s" % (line, e))
        n = len(at)
        missing = [i for i in range(n) if i not in at]
        if missing:
            raise TextFault("number %d is missing" % missing[0])
        if self.count and n != self.count:
            raise TextFault("%s has %d entries, not %d" % (self.name, self.count, n))
        head = 2 * n + len(self.last)
        if head + len(body) > 0x8000 - (self.start & 0x7FFF):
            raise TextFault("%s is %d bytes too long for its bank" % (self.name, head + len(body) + (self.start & 0x7FFF) - 0x8000))
        out = M.lo_hi(*(self.base + head + at[i] for i in range(n))) + self.last + bytes(body)
        if not self.room:
            return out
        size = self.end - self.start
        if len(out) > size:
            raise TextFault("%s: %d bytes more than there is room for" % (self.name, len(out) - size))
        return out.ljust(size, b"\0")


class Attacks(Table):
    """Texts with a byte in front that goes to 7E:1262 (85:9553)."""
    head = 1

    def text(self, b, p):
        s, q = super().text(b, p)
        return ("" if b[p] == 0xE0 else "$%02X " % b[p]) + s, q

    def pack(self, s, n):
        m = re.fullmatch(r'(?:\$([0-9A-Fa-f]{2}) )?(".*")', s)
        if not m:
            raise TextFault("line %d: a text in quotes is due" % n)
        return bytes((int(m[1] or "E0", 16),)) + super().pack(m[2], n)


class Places(Table):
    """Where the party can be sent: number of the flag that opens it, a word, the name."""
    head, last = 3, b"\xFF\xFF"

    def split(self, b):
        n = b.index(b"\xFF\xFF") // 2
        return [word(b, 2 * i) - self.base for i in range(n)], 2 * n + 2

    def text(self, b, p):
        s, q = super().text(b, p)
        return "flag $%02X  place $%04X  %s" % (b[p], word(b, p + 1), s), q

    def pack(self, s, n):
        m = re.fullmatch(r'flag \$([0-9A-Fa-f]{2})\s+place \$([0-9A-Fa-f]{4})\s+(".*")', s)
        if not m:
            raise TextFault('line %d: flag $00  place $0000  "NAME" is due' % n)
        return bytes((int(m[1], 16),)) + M.lo_hi(int(m[2], 16)) + super().pack(m[3], n)


class Fixed:
    """Names of a fixed length."""

    def __init__(self, name, start, end, length, tail=0):
        self.name, self.start, self.end, self.length, self.tail = name, start, end, length, tail

    def extract(self, b):
        n = (len(b) - self.tail) // self.length
        return ['%d: "%s"' % (i, "".join(map(M.letter, b[i * self.length:(i + 1) * self.length].rstrip(b" ")))) for i in range(n)]

    def build(self, rows):
        out = bytearray()
        for i, (n, s) in enumerate(rows):
            m = re.fullmatch(r'(\d+): (".*")', s)
            if not m or int(m[1]) != i:
                raise TextFault('line %d: %d: "name" is due' % (n, i))
            b = M.letters(quoted(m[2], n))
            if len(b) > self.length:
                raise TextFault("line %d: a name has room for %d letters, not %d" % (n, self.length, len(b)))
            out += b.ljust(self.length)
        out += bytes(self.tail)
        if len(out) != self.end - self.start:
            raise TextFault("%s has %d names, not %d" % (self.name, (self.end - self.start - self.tail) // self.length, len(rows)))
        return bytes(out)


class Descriptions(Table):
    """Texts with words from two lists: 85:C4F1. `own` and `shared` are the words, set before use."""
    own, shared = [], []
    room = 0x85

    def text(self, b, p):
        out = []
        while b[p]:
            c, two = b[p], b[p + 1]
            if c >= 0x80:
                s = self.own[c - 0x80]
            elif c >= 0x20 or c == 0x0A:
                s = "{line}" if c == 0x0A else M.letter(c)
            elif 5 <= c < 0x0A:
                s, p = self.own[128 + (c - 5) * 255 + two], p + 1
            elif c >= 0x10:
                s, p = self.shared[(c - 0x10) * 255 + two], p + 1
            else:
                raise TextFault("%s: code $%02X" % (self.name, c))
            out.append(s)
            p += 1
        return '"%s"' % "".join(out), p + 1

    def codes(self):
        if not hasattr(self, "code"):
            self.code = {}
            for i, s in reversed(list(enumerate(self.shared))):         # not the ones with a space: the original leaves them out
                self.code[s] = bytes((0x10 + i // 255, i % 255))
            for i, s in reversed(list(enumerate(self.own))):
                self.code[s] = bytes((0x80 + i,)) if i < 128 else bytes((5 + (i - 128) // 255, (i - 128) % 255))
            self.code = {s: c for s, c in self.code.items() if len(s) > 1 and (" " not in s or c[0] not in range(0x10, 0x20))}
            self.longest = max(map(len, self.code), default=1)
        return self.code

    def pack(self, s, n):
        code, out, s = self.codes(), bytearray(), quoted(s, n)
        for i, part in enumerate(re.split(r"\{([^{}]*)\}", s)):
            if i % 2:
                out += b"\n" if part == "line" else M.letters("{%s}" % part, lowest=0x20)
                continue
            p = 0
            while p < len(part):
                k = next((k for k in range(min(self.longest, len(part) - p), 1, -1) if part[p:p + k] in code), 0)
                out += code[part[p:p + k]] if k else M.letters(part[p])
                p += k or 1
        return bytes(out) + b"\0"


class Credits:
    """One text after the other, with commands between them (8E:B41C)."""
    WORDS = {1: "centre", 2: "rows", 3: "picture", 4: "fade", 5: "left"}

    def __init__(self, name, start, end):
        self.name, self.start, self.end = name, start, end

    def extract(self, b):
        rows, p = [], 0
        while b[p]:
            c = b[p]
            if c in (1, 5):
                q = b.index(0, p)
                rows.append('%s "%s"' % (self.WORDS[c], "".join(map(M.letter, b[p + 1:q]))))
                p = q + 1
            elif c == 3:
                rows.append("picture $%04X" % word(b, p + 1))
                p += 3
            elif c == 4:
                rows.append("fade")
                p += 1
            elif c == 2:
                rows.append("rows %d" % b[p + 1])
                p += 2
            else:
                raise TextFault("credits: command $%02X" % c)
        rows.append("end")
        if p + 1 != len(b):
            raise TextFault("credits: %d bytes behind the end" % (len(b) - p - 1))
        return rows

    def build(self, rows):
        out = bytearray()
        for n, s in rows:
            m = re.fullmatch(r'(centre|left) (".*")|picture \$([0-9A-Fa-f]{4})|rows (\d+)|(fade)|(end)', s)
            if not m:
                raise TextFault('line %d: centre "text", left "text", picture $0000, rows 0-255, fade or end is due' % n)
            if m[1]:
                out += bytes((1 if m[1] == "centre" else 5,)) + M.letters(quoted(m[2], n)) + b"\0"
            elif m[3]:
                out += b"\3" + M.lo_hi(int(m[3], 16))
            elif m[4]:
                if int(m[4]) > 255:
                    raise TextFault("line %d: rows takes up to 255" % n)
                out += bytes((2, int(m[4])))
            else:
                out.append(4 if m[5] else 0)
        if not out or out[-1] or not re.fullmatch("end", rows[-1][1]):
            raise TextFault("the credits end with `end`")
        return bytes(out)
