"""Small helpers for the text files of the maps: numbers and lines."""
import os
import re

from mpblocks import MapError


def number(text, top, what, low=0):
    """A decimal number or a hexadecimal one with $, from low to top."""
    if not re.fullmatch(r"\$[0-9A-Fa-f]+|\d+", text):
        raise MapError("%s: %r is no number" % (what, text))
    v = int(text[1:], 16) if text[0] == "$" else int(text)
    if not low <= v <= top:
        raise MapError("%s: %s is not in %d to %d" % (what, text, low, top))
    return v


def lines(path):
    """(number, text) of the lines that say something. A # with a space behind it, or alone, begins a comment (a colour is #RRGGBB)."""
    try:
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = re.sub(r"(^|\s)#(\s.*)?$", "", line.rstrip("\n")).strip()
                if line:
                    yield n, line
    except FileNotFoundError:
        raise MapError("%s is missing" % path) from None


class At:
    """with At(path, line): an error inside gets the place in front."""

    def __init__(self, path, line=None):
        self.path, self.line = path, line

    def __enter__(self):
        return self

    def __exit__(self, kind, e, _tb):
        if kind and issubclass(kind, (MapError, ValueError)) and not getattr(e, "placed", False):
            new = MapError("%s%s: %s" % (self.path, "" if self.line is None else ", line %d" % self.line, e))
            new.placed = True
            raise new from None


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def colour(text, what="colour"):
    """The word of a colour #RRGGBB, with a ! behind it for bit 15."""
    m = re.fullmatch(r"#([0-9A-Fa-f]{6})(!?)", text)
    if not m:
        raise MapError("%s: %r is no colour like #F8F8F8" % (what, text))
    r, g, b = (int(m[1][i:i + 2], 16) >> 3 for i in (0, 2, 4))
    return r | g << 5 | b << 10 | (0x8000 if m[2] else 0)


def show_colour(w):
    return "#%02X%02X%02X%s" % ((w & 31) << 3, (w >> 5 & 31) << 3, (w >> 10 & 31) << 3, "!" if w & 0x8000 else "")
