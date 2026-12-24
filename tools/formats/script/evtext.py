"""The text of the scripts: letters, codes, the dictionary, and the packing (docs/formats/text.md).

expand() makes a readable string of the bytes of a text; Packer.pack() makes the bytes again, by the rule of the original:
from left to right, always the longest entry of the dictionary (the pairs of a sign and a new line count as entries); where none fits, a copy
of 4 to 17 letters that stand up to 4,095 bytes further in front; else one letter.
"""
import re

WORDS = 640
SINGLE = 0x200                                          # words from here on have a code of one byte, $80 and up
PAIRS = {"?\n": 0x0C, "!\n": 0x0D, ",\n": 0x0E, ".\n": 0x0F}
SIGNS = {0x2B: "\u2014", 0x7B: "\u201c", 0x7D: "\u201d", 0x5C: "\u00a5", 0x7C: "\u00a6"}      # letters that look different from ASCII
LETTERS = {**{c: chr(c) for c in range(0x20, 0x7F)}, **SIGNS}
CODES = {v: k for k, v in LETTERS.items()}
FARTHEST, SHORTEST, LONGEST = 4095, 4, 17
STOPS = (0x00, 0x01, 0x08, 0x0B)


class TextError(Exception):
    pass


def letter(c):
    return LETTERS.get(c) or "{code $%02X}" % c


class Dictionary:
    words = []                                          # strings; set by evrom.py before anything is expanded

    @classmethod
    def load(cls, words):
        if len(words) != WORDS:
            raise TextError("the dictionary has %d words, not %d" % (len(words), WORDS))
        for i, w in enumerate(words):
            if any(c not in CODES for c in w):
                raise TextError("dictionary, word %d: a letter that the font does not have" % i)
        cls.words = list(words)


def expand(image, p, end):
    """(string, offset behind it) of the text at p, up to the command that closes it."""
    out = []
    while True:
        if p >= end:
            raise TextError("a text runs over the end of its range at %05X" % p)
        c = image[p]
        if c in STOPS:
            return "".join(out), p
        if c >= 0x80:
            out.append(Dictionary.words[SINGLE + c - 0x80])
        elif c >= 0x10:
            out.append(letter(c))
        elif c == 3:
            out.append("\n")
        elif c == 4:
            v = image[p + 1]
            out.append("{pause %d}" % (v & 0x7F) if v & 0x80 else "{voice $%02X}" % v)
            p += 1
        elif c in (5, 6):
            out.append(Dictionary.words[(c - 5) << 8 | image[p + 1]])
            p += 1
        elif c == 7:
            out.append("{glyph $%02X}" % image[p + 1])
            p += 1
        elif c == 9:
            out.append("{hero}")
        elif c == 10:
            v = image[p + 1] | image[p + 2] << 8
            q = p + 1 - (v & 0xFFF)
            part = image[q:q + (v >> 12) + 2]
            if any(b not in LETTERS for b in part):
                raise TextError("%05X: a copy of something that is no text" % p)
            out.append("".join(letter(b) for b in part))
            p += 2
        elif c in PAIRS.values():
            out.append({v: k for k, v in PAIRS.items()}[c])
        else:
            raise TextError("%05X: code $%02X in a text" % (p, c))
        p += 1


ESCAPE = re.compile(r"\{([^{}]*)\}")


def special(s):
    """Bytes of what stands in { }."""
    w = s.split()
    try:
        n = int(w[1][1:], 16) if w[1].startswith("$") else int(w[1])
    except (IndexError, ValueError):
        n = None
    if s == "hero":
        return b"\x09"
    if n is not None and len(w) == 2:
        if w[0] == "pause" and 0 <= n < 128:
            return bytes((4, 0x80 | n))
        if w[0] == "voice" and 0 <= n < 128:
            return bytes((4, n))
        if w[0] == "glyph" and 0 <= n < 256:
            return bytes((7, n))
        if w[0] == "code" and (0x10 <= n < 0x20 or n == 0x7F):
            return bytes((n,))
    raise TextError("{%s} is not known: {hero}, {pause 0-127}, {voice 0-127}, {glyph 0-255}" % s)


class Packer:
    def __init__(self):
        self.code = {w: (bytes((5 + (i >> 8), i & 255)) if i < SINGLE else bytes((0x80 + i - SINGLE,))) for i, w in reversed(list(enumerate(Dictionary.words))) if len(w) > 1}
        self.code.update({k: bytes((v,)) for k, v in PAIRS.items()})
        self.longest = max(map(len, self.code))

    def pack(self, text, out):
        """Append the bytes of text to out, which begins at the base of the script (copies reach back into it)."""
        parts = ESCAPE.split(text)
        for i, part in enumerate(parts):
            if i % 2:
                out += special(part)
            else:
                self.plain(part, out)

    def plain(self, t, out):
        i = 0
        while i < len(t):
            for n in range(min(self.longest, len(t) - i), 1, -1):
                hit = self.code.get(t[i:i + n])
                if hit:
                    break
            else:
                n, hit = self.copy(t, i, out)
                if not hit:
                    n, c = 1, t[i]
                    if c != "\n" and c not in CODES:
                        raise TextError("the font has no letter %s" % (c if c.isprintable() else "U+%04X" % ord(c)))
                    hit = b"\x03" if c == "\n" else bytes((CODES[c],))
            out += hit
            i += n

    @staticmethod
    def copy(t, i, out):
        best, n = (0, b""), SHORTEST
        low = max(0, len(out) + 1 - FARTHEST)
        while n <= LONGEST and i + n <= len(t):
            part = t[i:i + n]
            if any(c not in CODES for c in part[-4:]):
                break
            q = out.rfind(bytes(CODES[c] for c in part), low)
            if q < 0:
                break
            v = len(out) + 1 - q | n - 2 << 12
            best = (n, bytes((10, v & 255, v >> 8)))
            n += 1
        return best
