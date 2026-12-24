"""The byte code of the animations in fights: its commands (commands.txt), and the scripts as text and as bytes.

The range begins with two tables of addresses in bank $95: 256 animations (0: none) and 25 sprites that show a digit or a word. The scripts lie behind
them. As text (docs/formats/animations.md):

    animation 3 17              here begins the script of these numbers
    digit 10                    the same for a digit or word
    at_8234:                    a place that a command goes to
      sprite0 at_8300           a command and its arguments
    bytes $14 $22               bytes that no command can be
"""
import os
import re

from actortext import TextError, lines, number
from snesdis.c816 import to_off

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = {"n": 1, "h": 1, "s": 1, "d": 2, "w": 2, "sw": 2, "to": 2, "heroes": 14}
HEROES = 7
START, END = 0x958000, 0x95F1EF
BASE = START & 0xFFFF                   # the address of byte 0 of the range
TABLES = (("animation", 0, 256), ("digit", 0x200, 25))
FIRST = 0x232                           # where the scripts begin
SIGNED = ("s", "sw")


class Command:
    def __init__(self, byte, name, args, how, text):
        self.byte, self.name, self.args, self.how, self.text = byte, name, args, how, text
        self.size = 1 + sum(SIZE[a] for a in args)


def read_commands():
    out = {}
    with open(os.path.join(HERE, "commands.txt"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            byte, name, args, how, text = line.split(None, 4)
            c = Command(int(byte, 16), name, () if args == "-" else tuple(args.split(",")), how, text.strip())
            if c.byte in out or any(c.name == d.name for d in out.values()):
                raise ValueError("commands.txt: %s is there twice" % line.strip())
            out[c.byte] = c
    return out


COMMANDS = read_commands()
NAMES = {c.name: c for c in COMMANDS.values()}


def original(rom):
    return rom[to_off(START):to_off(START) + END - START]


def u16(b, i):
    return b[i] | b[i + 1] << 8


def roots(b):
    """[(word of the table, "animation" or "digit", number, place)] of the numbers that have a script."""
    return [(at + 2 * i, kind, i, u16(b, at + 2 * i) - BASE) for kind, at, count in TABLES for i in range(count) if u16(b, at + 2 * i)]


def read_step(b, p):
    """The command at place p, its arguments and the end of it; None if that is no command."""
    c = COMMANDS.get(b[p]) if p < len(b) else None
    if c is None or p + c.size > len(b):
        return None
    args, q = [], p + 1
    for a in c.args:
        if a == "heroes":
            args += [u16(b, q + 2 * i) - BASE for i in range(HEROES)]
        else:
            v = int.from_bytes(b[q:q + SIZE[a]], "little")
            top = 128 ** SIZE[a] << SIZE[a] - 1
            args.append(v - BASE if a == "to" else v - 2 * top if a in SIGNED and v >= top else v)
        q += SIZE[a]
    return c, args, q


def fields(c):
    """[(distance from the command byte, number of the argument)] of its addresses."""
    if c.args == ("heroes",):
        return [(1 + 2 * i, i) for i in range(HEROES)]
    out, at = [], 1
    for i, a in enumerate(c.args):
        if a == "to":
            out.append((at, i))
        at += SIZE[a]
    return out


def walk(b, start, seen, where):
    todo = [start]
    while todo:
        p = todo.pop()
        while p not in seen:
            step = read_step(b, p) if p >= FIRST else None
            if step is None:
                raise TextError("%s leads to $%X, where no command is" % (where, BASE + p))
            c, args, q = step
            seen[p] = step
            todo += [args[i] for _at, i in fields(c)]
            if c.how == "end":
                break
            p = q


def reached(b):
    """{place: (command, [arguments], end)} of everything that the two tables lead to."""
    seen = {}
    for _at, kind, i, place in roots(b):
        walk(b, place, seen, "%s %d" % (kind, i))
    return seen


def swept(b, seen):
    """What lies between, read as commands from its start on: scripts that nothing starts. {place: step}, and the places of single bytes."""
    out, single, p = {}, set(), FIRST
    while p < len(b):
        if p in seen:
            p = seen[p][2]
            continue
        step = read_step(b, p)
        ok = step and not any(q in seen for q in range(p, step[2])) and all(FIRST <= step[1][i] < len(b) for _at, i in fields(step[0]))
        if ok:
            out[p] = step
            p = step[2]
        else:
            single.add(p)
            p += 1
    # a command whose place is no start of a command is none
    while True:
        starts = seen.keys() | out.keys()
        bad = [p for p, (c, args, _q) in out.items() if any(args[i] not in starts for _at, i in fields(c))]
        if not bad:
            return out, single
        for p in bad:
            single.update(range(p, out.pop(p)[2]))


def show(kind, v):
    if kind in ("to", "heroes"):
        return "at_%04X" % (BASE + v)
    return "$%02X" % v if kind == "h" else "$%04X" % v if kind == "w" else str(v)


def to_text(b):
    seen = reached(b)
    more, _single = swept(b, seen)
    steps = {**more, **seen}
    first, places = {}, {args[i] for c, args, _q in steps.values() for _at, i in fields(c)}
    for _at, kind, i, place in roots(b):
        first.setdefault(place, {}).setdefault(kind, []).append(i)
    out = ["; The animations of the fights. docs/formats/animations.md has the commands."]
    p, idle = FIRST, False
    while p < len(b):
        if p in first:
            out.append("")
            out += ["%s %s" % (kind, " ".join(map(str, numbers))) for kind, numbers in first[p].items()]
        if (p not in seen) != idle:
            idle = p not in seen
            out += ["; nothing starts what follows" if idle else "; in use again"]
        if p in places:
            out.append("at_%04X:" % (BASE + p))
        if p not in steps:
            q = p + 1
            while q < len(b) and q not in steps and q not in first and q not in places:
                q += 1
            out.append("  bytes " + " ".join("$%02X" % v for v in b[p:q]))
            p = q
            continue
        c, args, q = steps[p]
        kinds = c.args if c.args != ("heroes",) else ("to",) * HEROES
        out.append("  " + " ".join([c.name] + [show(a, v) for a, v in zip(kinds, args)]))
        p = q
    return out


def from_text(path):
    """The bytes of the range."""
    items, places, starts, at = [], {}, {}, FIRST
    base = os.path.basename(path)
    counts = {kind: count for kind, _at, count in TABLES}
    for where, words in lines(path):
        head = words[0]
        if head in counts:
            if len(words) < 2:
                raise TextError("%s: %s without a number" % (where, head))
            for w in words[1:]:
                n = number(w, 0, counts[head] - 1, where)
                if (head, n) in starts:
                    raise TextError("%s: %s %d is there twice" % (where, head, n))
                starts[head, n] = at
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
        c = NAMES.get(head)
        if c is None:
            raise TextError("%s: unknown command %r" % (where, head))
        kinds = c.args if c.args != ("heroes",) else ("to",) * HEROES
        if len(words) - 1 != len(kinds):
            raise TextError("%s: %s has %d argument%s, not %d" % (where, head, len(kinds), "" if len(kinds) == 1 else "s", len(words) - 1))
        items.append((where, None, c, list(zip(kinds, words[1:]))))
        at += c.size
    if at > 0x8000:
        raise TextError("%s: %d bytes are more than the bank has" % (base, at))
    out = bytearray()
    for kind, _at, count in TABLES:
        for n in range(count):
            out += (starts[kind, n] + BASE if (kind, n) in starts else 0).to_bytes(2, "little")
    last = None
    for where, raw, c, args in items:
        last = (where, c)
        if c is None:
            out += raw
            continue
        out.append(c.byte)
        for a, w in args:
            if a == "to":
                if w not in places:
                    raise TextError("%s: there is no place %r" % (where, w))
                out += (places[w] + BASE).to_bytes(2, "little")
            else:
                top = 256 ** SIZE[a]
                out += (number(w, -top // 2 if a in SIGNED else 0, top - 1, where) % top).to_bytes(SIZE[a], "little")
    if last and (last[1] is None or last[1].how != "end"):
        raise TextError("%s: the last script does not end" % last[0])
    out = bytes(out)
    try:
        reached(out)
    except TextError as e:
        raise TextError("%s: %s" % (base, e)) from None
    return out


def pointers(b):
    """[(offset of a word, place it names)] of the whole range: the tables, and what every command names."""
    seen = reached(b)
    more, _single = swept(b, seen)
    out = [(at, place) for at, _kind, _i, place in roots(b)]
    for p, (c, args, _q) in {**more, **seen}.items():
        out += [(p + at, args[i]) for at, i in fields(c)]
    return sorted(out)
