"""The commands of the map logic: bytes <-> lines of a file. docs/map-logic.md describes the interpreter, commands.txt the commands."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LISTS = {"args", "people"}
AREAS = "areas"                  # a line that is no command: a list of areas
SPECIAL = {"flag", "var", "place", "where", "door", "piece", "thing", "slot"}      # types that may name `here` or an argument
HEX = {"x", "flag", "var", "area", "place", "where", "door", "piece", "thing", "slot", "person", "cell", "args", "people"}
ARGUMENTS = {0xFC: "arg1", 0xFD: "arg2", 0xFE: "arg3"}
CELLS = {0x00: "left", 0x40: "top", 0x80: "right", 0xC0: "bottom"}
FACINGS = {0: "down", 2: "left", 4: "up", 6: "right"}
STOPS = {"end", "start", "goto", "return"}            # nothing goes on behind them
LABEL = r"[A-Za-z_][A-Za-z0-9_]*"


class LogicError(Exception):
    pass


class Command:
    def __init__(self, number, name, params, goes, text):
        self.number, self.name, self.goes, self.text = number, name, goes, text
        self.params = [(n, t.rstrip("*"), t.endswith("*")) for n, t in (p.split(":") for p in params.split())]


def commands():
    out = []
    with open(os.path.join(HERE, "commands.txt"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                n, name, params, goes, text = (s.strip() for s in line.split("|"))
                out.append(Command(int(n, 16), name, params, goes, text))
    if len({c.number for c in out}) != len(out) or len({c.name for c in out}) != len(out):
        raise LogicError("commands.txt: a number or a name is there twice")
    return out


COMMANDS = {c.number: c for c in commands()}
BY_NAME = {c.name: c for c in COMMANDS.values()}


class Line:
    """One command, or a list of areas: number, values, place. A value is a number, a To, or a list of numbers; `byte` is a number that is no command."""

    def __init__(self, number, args, at=None, where=None):
        self.number, self.args, self.at, self.where = number, args, at, where
        self.labels = []


class To:
    """A place of the program: an offset while decoding, a name in a file."""

    def __init__(self, target):
        self.target = target


def decode_one(b, at, end=None):
    """The command at a place. A number without a command of its own is a line `byte`."""
    p, end = at, len(b) if end is None else end

    def byte():
        nonlocal p
        if p >= end:
            raise LogicError("a command runs over the end of the program at $%04X" % at)
        p += 1
        return b[p - 1]
    c, args = byte(), []
    if c not in COMMANDS:
        c, args = None, [c]
    for _name, t, _more in COMMANDS[c].params if c is not None else ():
        if t == "to":
            args.append(To(byte() | byte() << 8))
        elif t in LISTS:
            v = [byte()]
            while v[-1] != 0xFF:
                v.append(byte())
            args.append(v[:-1])
        else:
            v = byte()
            args.append(v - 256 if t == "s" and v > 127 else v)
    out = Line(c, args, at)
    out.end = p
    return out


def decode_list(b, at):
    end = b.index(0xFF, at)
    out = Line(AREAS, [[a + 0x60 for a in b[at:end]]], at)
    out.end = end + 1
    return out


def decode(b, start, end, lists=()):
    """Lines of the bytes start to end, one after the other. lists: places of lists of areas."""
    out, p = [], start
    while p < end:
        out.append(decode_list(b, p) if p in lists else decode_one(b, p, end))
        p = out[-1].end
    return out


def assemble(lines):
    """(bytes, {label: offset}, [(offset, label)])"""
    out, labels, words = bytearray(), {}, []
    for line in lines:
        for name in line.labels:
            if name in labels:
                raise LogicError("line %s: label %s is there twice" % (line.where, name))
            labels[name] = len(out)
        if line.number == AREAS:
            out += bytes(a - 0x60 for a in line.args[0]) + b"\xFF"
            continue
        if line.number is not None:
            out.append(line.number)
        for a in line.args:
            if isinstance(a, To):
                words.append((len(out), a.target, line.where))
                out += b"\0\0"
            elif isinstance(a, list):
                out += bytes(a) + b"\xFF"
            else:
                out.append(a & 255)
    return out, labels, words


def show_value(v, t, more=False):
    if t in ("args", "people"):
        return " ".join(ARGUMENTS.get(x, "$%02X" % x) if t == "args" else "$%02X" % x for x in v)
    if t in ("place", "where") and v == 0xFB:
        return "here"
    if v >= 0xFB and v != 0xFF and (t in SPECIAL or more):
        return ARGUMENTS.get(v, "asked")
    if t == "cell":
        return "%s$%02X" % (CELLS[v & 0xC0], 0xE0 + (v & 0x3F)) if v & 0x3F else CELLS[v]
    return "$%02X" % v if t in HEX else str(v)


def show_line(line, names):
    if line.number is None:
        return "byte $%02X" % line.args[0]
    if line.number == AREAS:
        return " ".join(["areas"] + ["$%02X" % a for a in line.args[0]])
    c, out = COMMANDS[line.number], []
    for (name, t, more), v in zip(c.params, line.args):
        if t == "to":
            out.append(names[v.target])
        elif name == "facing" and v in FACINGS:
            out.append(FACINGS[v])
        else:
            out.append(show_value(v, t, more))
    return (c.name + " " + ", ".join(out)).strip()


def number(s):
    m = re.fullmatch(r"\$([0-9A-Fa-f]{1,4})|(-?\d+)", s)
    if not m:
        raise LogicError("%s is no number" % (s or "nothing"))
    return int(m[1], 16) if m[1] else int(m[2])


def value(s, name, t, more):
    words = {v: k for k, v in ARGUMENTS.items()}
    if t in LISTS:
        out = [words[x] if x in words and t == "args" else number(x) for x in s.split()]
        if any(not 0 <= v < 0xFF for v in out):
            raise LogicError("%s: numbers from 0 to 254" % name)
        if t == "args" and len(out) > 3:
            raise LogicError("%s: a thread has three arguments" % name)
        return out
    if t in ("place", "where") and s == "here" or (t in SPECIAL or more) and s == "asked":
        return 0xFB
    if s in words and (t in SPECIAL or more):
        return words[s]
    if name == "facing" and s in FACINGS.values():
        return next(k for k, v in FACINGS.items() if v == s)
    if t == "cell":
        m = re.fullmatch(r"(left|top|right|bottom)(\$[0-9A-Fa-f]{2})?", s)
        if m:
            return next(k for k, v in CELLS.items() if v == m[1]) + (number(m[2]) - 0xE0 & 0x3F if m[2] else 0)
    v = number(s)
    lo, hi = {"s": (-128, 127), "area": (0xE0, 0xFA)}.get(t, (0, 255))
    if t == "area" and more:
        lo = 0xA0
    if not lo <= v <= hi:
        raise LogicError("%s goes from %s to %s, %s is not in it" % (name, *(("$%02X" % x if t in HEX else x) for x in (lo, hi)), s))
    return v


def parse_line(s, where):
    name, _, rest = s.partition(" ")
    if name == "byte":
        v = number(rest.strip())
        if not 0 <= v <= 255:
            raise LogicError("byte goes from 0 to 255")
        return Line(None, [v], where=where)
    if name == "areas":
        v = [number(x) for x in rest.split()]
        if any(not 0x60 <= a < 0x80 for a in v):
            raise LogicError("areas: areas of the map's record, $60 to $7F")
        return Line(AREAS, [v], where=where)
    if name not in BY_NAME:
        raise LogicError("%s is no command (docs/logic-commands.md)" % name)
    c = BY_NAME[name]
    parts = [p.strip() for p in rest.split(",")] if rest.strip() else []
    if len(parts) != len(c.params):
        raise LogicError("%s takes %d values (%s), not %d" % (name, len(c.params), ", ".join(p[0] for p in c.params) or "none", len(parts)))
    args = []
    for s, (pname, t, more) in zip(parts, c.params):
        if t == "to":
            if not re.fullmatch(LABEL, s):
                raise LogicError("%s: %s is no label" % (name, s or "nothing"))
            args.append(To(s))
        else:
            try:
                args.append(value(s, pname, t, more))
            except LogicError as e:
                raise LogicError("%s: %s" % (name, e)) from None
    return Line(c.number, args, where=where)
