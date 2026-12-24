"""The three byte codes of what moves on a map: their commands (commands.txt), and programs as text and as bytes.

A file of programs begins with a table of words, one for each number: the place of its program, counted from the start of the file, or 0. The
programs lie behind it. As text (docs/formats/moves.md):

    count 64                    how many numbers the table has
    behaviour 2 5               here begins the program of these numbers
    at_1A2:                     a place that a command goes to
      step_random               a command and its arguments
      goto at_1A2
    bytes $14 $22               bytes that no program reaches
"""
import os
import re

from actortext import TextError, lines, number
from snesdis.c816 import to_off

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = {"n": 1, "s": 1, "l": 1, "p": 1, "m": 1, "e": 1, "f": 1, "w": 2, "to": 2, "low": 0, "xy": 1}
GROUPS = {"behaviour": (), "motion": (0xD, 0xE, 0xF), "effect": (0x1, 0x2, 0x8, 0xE, 0xF)}      # upper halves with a table of their own


class Command:
    def __init__(self, language, byte, name, args, how, text):
        self.language, self.byte, self.name, self.args, self.how, self.text = language, byte, name, args, how, text
        self.size = 1 + sum(SIZE[a] for a in args)
        self.low = "low" in args


def read_commands():
    out, language = {}, None
    with open(os.path.join(HERE, "commands.txt"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            if line.startswith("["):
                language = out.setdefault(line.strip()[1:-1], {})
                continue
            byte, name, args, how, text = line.split(None, 4)
            c = Command(list(out)[-1], int(byte, 16), name, () if args == "-" else tuple(args.split(",")), how, text.strip())
            if c.byte in language or any(c.name == d.name for d in language.values()):
                raise ValueError("commands.txt: %s is there twice" % line.strip())
            language[c.byte] = c
    return out


COMMANDS = read_commands()


class File:
    """One file of programs: language, its range in the ROM, how many numbers its table has."""

    def __init__(self, name, language, start, end, count, label, note):
        self.name, self.language, self.start, self.end, self.count, self.label, self.note = name, language, start, end, count, label, note
        self.commands = COMMANDS[language]
        self.names = {c.name: c for c in self.commands.values()}

    def data(self, rom):
        return rom[to_off(self.start):to_off(self.start) + self.end - self.start]

    def find(self, byte):
        """The command that this byte begins, or None. The bytes of a command with `low`, and of the upper halves without a table of their
        own, differ in the lower half only."""
        if self.language == "behaviour" or byte >> 4 in GROUPS[self.language]:
            return self.commands.get(byte)
        return self.commands.get(byte & 0xF0)


FILES = (
    File("motions", "motion", 0x918000, 0x918EC7, 160, "MotionPrograms", "The motions of persons: one step, a turn, a jump, a gesture."),
    File("effects", "effect", 0x918EC7, 0x919AFF, 96, "EffectPrograms", "The effects on a map: tools, sparks, smoke, signs over a person."),
    File("behaviours", "behaviour", 0x91A1D4, 0x91A807, 64, "BehaviourPrograms", "What a person does by itself; the record of a map gives each person one of them."),
)


def u16(b, i):
    return b[i] | b[i + 1] << 8


def walk(f, b):
    """{place: (command, [arguments])} of everything that the programs reach, up to a byte that is no command."""
    todo = [v for v in (u16(b, 2 * i) for i in range(f.count)) if v]
    seen = {}
    while todo:
        p = todo.pop()
        while p not in seen:
            c = f.find(b[p]) if p < len(b) else None
            if p >= len(b) or c and p + c.size > len(b):
                raise TextError("%s: a program runs over the end of the file" % f.name)
            if c is None:
                break                   # as behaviour 3 of the original: a byte that is no command
            args, q = [], p + 1
            for a in c.args:
                if a == "low":
                    args.append(b[p] & 15)
                    continue
                v = int.from_bytes(b[q:q + SIZE[a]], "little")
                args.append(v - 256 if a == "s" and v > 127 else v)
                q += SIZE[a]
            if b[p] != c.byte | (args[0] if c.low else 0):
                raise TextError("%s: byte $%02X at $%X has another lower half than %s" % (f.name, b[p], p, c.name))
            seen[p] = (c, args)
            todo += [v for a, v in zip(c.args, args) if a == "to"]
            if c.how == "end":
                break
            p = q
    return seen


def show_arg(kind, v):
    if kind == "to":
        return "at_%03X" % v
    if kind == "xy":
        return "%d %d" % tuple((h ^ 8) - 8 for h in (v >> 4, v & 15))
    if kind in "lw":
        return "$%02X" % v
    return str(v)


def to_text(f, b):
    seen = walk(f, b)
    first, places = {}, set()
    for i in range(f.count):
        if u16(b, 2 * i):
            first.setdefault(u16(b, 2 * i), []).append(i)
    for c, args in seen.values():
        places.update(v for a, v in zip(c.args, args) if a == "to")
    out = ["; " + f.note, "; docs/formats/moves.md has the commands.", "", "count %d" % f.count]
    p = 2 * f.count
    while p < len(b):
        if p in first:
            out += ["", "%s %s" % (f.language, " ".join(map(str, first[p])))]
        if p in places:
            out.append("at_%03X:" % p)
        if p not in seen:
            q = p + 1
            while q < len(b) and q not in seen and q not in first and q not in places:
                q += 1
            out.append("  bytes " + " ".join("$%02X" % v for v in b[p:q]))
            p = q
            continue
        c, args = seen[p]
        inside = [q for q in range(p + 1, p + c.size) if q in seen or q in first or q in places]
        if inside:
            raise TextError("%s: somebody goes to $%X, into the middle of %s" % (f.name, inside[0], c.name))
        out.append("  " + " ".join([c.name] + [show_arg(a, v) for a, v in zip(c.args, args)]))
        p += c.size
    return out


def from_text(f, path):
    """The bytes of a file of programs."""
    items, places, starts, count, at = [], {}, {}, None, 0
    for where, words in lines(path):
        head = words[0]
        if head == "count":
            if count is not None or items or len(words) != 2:
                raise TextError("%s: `count N` stands once, in front of everything" % where)
            count = number(words[1], 1, 256, where)
            at = 2 * count
            continue
        if count is None:
            raise TextError("%s: `count N` comes first" % where)
        if head == f.language:
            if len(words) < 2:
                raise TextError("%s: %s without a number" % (where, head))
            for w in words[1:]:
                n = number(w, 0, count - 1, where)
                if n in starts:
                    raise TextError("%s: %s %d is there twice" % (where, head, n))
                starts[n] = at
            continue
        if head.endswith(":") and len(words) == 1:
            if not re.fullmatch(r"[A-Za-z_]\w*:", head):
                raise TextError("%s: %r is no name for a place" % (where, head[:-1]))
            if head[:-1] in places:
                raise TextError("%s: the place %s is there twice" % (where, head[:-1]))
            places[head[:-1]] = at
            continue
        if head == "bytes":
            items.append((where, bytes(number(w, 0, 255, where) for w in words[1:]), None, None))
            at += len(words) - 1
            continue
        c = f.names.get(head)
        if c is None:
            raise TextError("%s: unknown command %r" % (where, head))
        want = len(c.args) + c.args.count("xy")
        if len(words) - 1 != want:
            raise TextError("%s: %s has %d argument%s, not %d" % (where, head, want, "" if want == 1 else "s", len(words) - 1))
        items.append((where, None, c, words[1:]))
        at += c.size
    if count is None:
        raise TextError("%s: `count N` is missing" % os.path.basename(path))
    if at > 0x10000 - (f.start & 0xFFFF):
        raise TextError("%s: %d bytes are more than the bank has" % (os.path.basename(path), at))
    out = bytearray()
    for n in range(count):
        out += starts.get(n, 0).to_bytes(2, "little")
    last = None
    for where, raw, c, words in items:
        if c is None:
            out += raw
            last = None
            continue
        byte, rest, words = c.byte, bytearray(), list(words)
        for a in c.args:
            w = words.pop(0)
            if a == "to":
                if w not in places:
                    raise TextError("%s: there is no place %r" % (where, w))
                rest += places[w].to_bytes(2, "little")
            elif a == "low":
                byte |= number(w, 0, 15, where)
            elif a == "xy":
                rest.append((number(w, -8, 7, where) & 15) << 4 | number(words.pop(0), -8, 7, where) & 15)
            elif a == "s":
                rest.append(number(w, -128, 127, where) & 255)
            else:
                rest += number(w, 0, 256 ** SIZE[a] - 1, where).to_bytes(SIZE[a], "little")
        out.append(byte)
        out += rest
        last = (where, c)
    if last and last[1].how != "end":
        raise TextError("%s: the last program does not end: %s goes on" % (last[0], last[1].name))
    if count != f.count:
        raise TextError("%s: the game knows %d numbers, not %d" % (os.path.basename(path), f.count, count))
    walk(f, bytes(out))
    return bytes(out)
