"""Plain text for the tables of the codecs moves, sprites and cave: lines of words, `;` begins a note.

    for where, words in lines(path): ...        where is "file:line" for messages
"""
import os
import re


class TextError(ValueError):
    """A fault in a file that a person wrote."""


def lines(path):
    if not os.path.isfile(path):
        raise TextError("%s: the file is missing" % path)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        words = line.split(";", 1)[0].replace(",", " ").split()
        if words:
            out.append(("%s:%d" % (os.path.basename(path), i), words))
    return out


def number(word, low, high, where, what="number"):
    """A decimal or $hexadecimal number between low and high."""
    if not re.fullmatch(r"-?\d+|\$[0-9A-Fa-f]+", word):
        raise TextError("%s: %r is no %s" % (where, word, what))
    v = int(word[1:], 16) if word[0] == "$" else int(word)
    if not low <= v <= high:
        raise TextError("%s: %s %s is not between %d and %d" % (where, what, word, low, high))
    return v


def pairs(words, where, names):
    """`name value name value ...` as a dictionary; each of the names once."""
    if len(words) % 2:
        raise TextError("%s: a name without a value: %s" % (where, words[-1]))
    out = {}
    for k, v in zip(words[::2], words[1::2]):
        if k not in names:
            raise TextError("%s: unknown name %r (known: %s)" % (where, k, " ".join(names)))
        if k in out:
            raise TextError("%s: %s is given twice" % (where, k))
        out[k] = v
    missing = [n for n in names if n not in out]
    if missing:
        raise TextError("%s: %s is missing" % (where, " ".join(missing)))
    return out


def write(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows) + "\n")
