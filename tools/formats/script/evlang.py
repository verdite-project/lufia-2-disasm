"""The language of the event scripts: bytes <-> lines of a script file. docs/script.md describes the interpreter, docs/script-commands.md the
commands; their names and parameters stand in commands.txt.

    decode(rom image, start, end, base, data)    -> [Line], every byte of the range once
    show(lines, labels)                          -> the text of a file
    parse(text lines)                            -> [Line] again
    assemble(lines, texts)                       -> bytes, places of the labels, places of the words that hold a label
"""
import os
import re

import evtext as X

HERE = os.path.dirname(os.path.abspath(__file__))
HEROES = ("maxim", "selan", "guy", "artea", "tia", "dekar", "lexis")        # numbers 0 to 6 of a person and of a speaker
DIRS = {1: "up", 2: "down", 3: "left", 4: "right"}                          # 80:A7B7: facing 4, 0, 2, 6
PAN = {"up": 1, "down": 2, "left": 3, "right": 4}                           # 80:B5BE
COMPARE = ("==", "!=", ">=", "<=", ">", "<")                                # 80:A20C
SIZE = {"w": 2, "a": 2, "to": 2, "colour": 2}
RANGE = {"s": (-128, 127), "w": (0, 0xFFFF), "a": (0, 0xFFFF), "colour": (0, 0x7FFF), "itemh": (256, 511)}
HEX = {"x", "a", "place", "area", "path", "map", "flag", "var", "song", "item", "itemh", "colour", "who"}
FORMS = {0x10, 0x12, 0x14, 0x41, 0x5B, 0x6D, 0x6E}
OPENS = {0x08, 0x10, 0x13, 0x61, 0x62, 0x63, 0x64, 0x65, 0x66, 0x67, 0x9E}  # text follows
CLOSES = {0x00: "end", 0x01: "wait", 0x0B: "choose"}                        # commands of a text that end it, with a line of their own
IN_TEXT = {0x08} | set(CLOSES)
INSIDE = {0x17, 0x18, 0x19, 0x20, 0x21, 0x43, 0x4B, 0x53, 0x54, 0x55, 0x6F, 0x81, 0xAD}         # wait inside of the handler: the script stays where it is
BACK_SHORT = {0x33, 0x89}                                                   # wait, but step back one byte less than they took
SCENES = {0: "white", 1: "special", 2: "light", 3: "reset", 4: "world", 5: "staff", 6: "stop", 7: "picture", 8: "dark"}      # 80:BA55; 3 and 6 have no byte


class ScriptError(Exception):
    pass


class Command:
    def __init__(self, number, name, params, goes, text):
        self.number, self.name, self.goes, self.text = number, name, goes, text
        self.form = params == "form"
        self.params = [] if self.form else [tuple(p.split(":")) for p in params.split()]


def commands():
    out = []
    with open(os.path.join(HERE, "commands.txt"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                n, name, params, goes, text = (s.strip() for s in line.split("|"))
                out.append(Command(int(n, 16), name, params, goes, text))
    if [c.number for c in out] != list(range(len(out))) or len({c.name for c in out}) != len(out):
        raise ScriptError("commands.txt: a number or a name is missing or there twice")
    return out


COMMANDS = commands()
BY_NAME = {c.name: c for c in COMMANDS}


class Line:
    """One line of a script. kind: command (number, args), text (string), locks ([(door, item)])."""

    def __init__(self, kind, number=None, args=(), at=None, where=None):
        self.kind, self.number, self.args, self.at, self.where = kind, number, list(args), at, where
        self.labels = []


class To:
    """A place of the script: an offset while decoding, a name in a file."""

    def __init__(self, target):
        self.target = target


# ---- bytes -> lines ----

def decode(image, start, end, base, data=(), window=None):
    """Lines of image[start:end]. base: what the words of the jumps count from. data: places where a list of locks stands."""
    out, p, text = [], start, False

    def byte():
        nonlocal p
        if p >= end:
            raise ScriptError("a command runs over the end of its range at %05X" % at)
        p += 1
        return image[p - 1]

    def word():
        return byte() | byte() << 8

    while p < end:
        at = p
        if p in data:
            rows = []
            while image[p]:
                rows.append((byte() - 1, word()))
            p += 1
            out.append(Line("locks", args=rows, at=at))
            text = False
            continue
        c = image[p]
        if text and c not in IN_TEXT:
            string, p = X.expand(image, p, end)
            out.append(Line("text", args=[string], at=at))
            continue
        p += 1
        if c >= len(COMMANDS):
            raise ScriptError("%05X: there is no command $%02X" % (at, c))
        if c in FORMS:
            args = FORM_READ[c](byte, word, image, at)
        else:
            args = []
            for _name, t in COMMANDS[c].params:
                v = word() if SIZE.get(t) == 2 else byte()
                args.append(To(base + v) if t == "to" else v - 256 if t == "s" and v > 127 else v + 256 if t == "itemh" else v)
        out.append(Line("command", c, args, at))
        for a in args:
            if isinstance(a, To) and c in FORMS:
                a.target += base
        if c == 0x14:
            for cond in args:
                for a in cond:
                    if isinstance(a, To):
                        a.target += base
        text = c in OPENS if not text else c == 0x08
    return out


def read_choice(byte, word, _image, _at):
    return [To(word()) for _ in range(byte())]


def read_visits(byte, word, _image, _at):
    return [byte()] + [To(word()) for _ in range(byte())]


def read_test(byte, word, _image, at):
    out = []
    while True:
        k = byte()
        if k == 0xFF:
            return out
        join, kind, how = k & 0xC0, k & 0xF8, k & 7
        if join == 0xC0:
            name = {0xC0: "item", 0xC8: "hp", 0xD0: "mp", 0xD8: "always", 0xE0: "spell", 0xE8: "level", 0xF0: "came", 0xF8: "dead"}[kind]
            first = word() if kind == 0xC0 else byte()
            second = word() if kind <= 0xD8 else byte()
            out.append((name, how, first, second))
        elif k & 0x30 == 0x10 and not k & 0xC8:
            out.append(("var", how, byte(), byte()))
        elif k & 0x30 == 0x20 and not k & 0xCF:
            out.append(("goto", To(word())))
        elif k & 0x30 == 0x30 and not k & 0xCF:
            out.append(("else", To(word())))
        elif not k & 0x3E:
            out.append(("flag", join >> 6, k & 1, byte()))
        else:
            raise ScriptError("%05X: condition $%02X" % (at, k))


def read_camera(byte, _word, _image, at):
    a, b = byte(), byte()
    if b == 0xFF:
        if a:
            raise ScriptError("%05X: camera_move with $%02X $FF" % (at, a))
        return ["arrive"]
    kind, speed = a >> 4, a & 15
    if kind == 6:
        return ["tile", b, byte(), speed]
    if kind == 7:
        return ["place", b, speed]
    if b == 0:
        return ["party", speed, kind]
    names = {v: k for k, v in PAN.items()}
    if kind not in names:
        raise ScriptError("%05X: camera_move with $%02X" % (at, a))
    return [names[kind], b, speed]


def read_scene(byte, _word, _image, _at):
    n = byte()
    if n not in SCENES:
        raise ScriptError("scene %d" % n)
    return [SCENES[n]] + ([] if n in (3, 6) else [byte()])


def read_letters(byte, word, _image, _at):
    where, s = word(), bytearray()
    while True:
        c = byte()
        if not c:
            return [where, s.decode("ascii")]
        s.append(c)


FORM_READ = {0x10: read_choice, 0x12: read_visits, 0x14: read_test, 0x41: read_camera, 0x5B: read_scene, 0x6D: read_letters, 0x6E: read_letters}


# ---- lines -> bytes ----

class Bytes:
    """Bytes with the labels still open."""

    def __init__(self):
        self.data, self.words = bytearray(), []

    def byte(self, v, lo=0, hi=255):
        if not lo <= v <= hi:
            raise ScriptError("%d is not in %d to %d" % (v, lo, hi))
        self.data.append(v & 255)

    def word(self, v):
        if isinstance(v, To):
            self.words.append((len(self.data), v.target))
            v = 0
        if not 0 <= v <= 0xFFFF:
            raise ScriptError("%d does not fit into two bytes" % v)
        self.data += bytes((v & 255, v >> 8))


def encode_line(line):
    """Bytes of a command or of a list of locks."""
    out = Bytes()
    if line.kind == "locks":
        for door, item in line.args:
            out.byte(door + 1, 1)
            out.word(item)
        out.byte(0)
        return out
    c, args = line.number, line.args
    out.byte(c)
    if c in FORMS:
        FORM_WRITE[c](out, args)
        return out
    for (_name, t), v in zip(COMMANDS[c].params, args):
        if SIZE.get(t) == 2:
            if t == "colour" and not 0 <= v <= 0x7FFF:
                raise ScriptError("a colour goes up to $7FFF")
            out.word(v)
        else:
            lo, hi = RANGE.get(t, (0, 255))
            out.byte(v, lo, hi)
    return out


def write_choice(out, args):
    out.byte(len(args), 1, 8)
    for a in args:
        out.word(a)


def write_visits(out, args):
    out.byte(args[0])
    out.byte(len(args) - 1, 1)
    for a in args[1:]:
        out.word(a)


def write_test(out, args):
    for name, *rest in args:
        if name in ("goto", "else"):
            out.byte(0x20 if name == "goto" else 0x30)
            out.word(rest[0])
        elif name == "flag":
            out.byte(rest[0] << 6 | rest[1])
            out.byte(rest[2])
        elif name == "var":
            out.byte(0x10 | rest[0])
            out.byte(rest[1])
            out.byte(rest[2])
        else:
            kind = {"item": 0xC0, "hp": 0xC8, "mp": 0xD0, "always": 0xD8, "spell": 0xE0, "level": 0xE8, "came": 0xF0, "dead": 0xF8}[name]
            out.byte(kind | rest[0], 0, 0xFE)
            (out.word if name == "item" else out.byte)(rest[1])
            (out.word if kind <= 0xD8 else out.byte)(rest[2])
    out.byte(0xFF)


def write_camera(out, args):
    what = args[0]
    if what == "arrive":
        out.byte(0)
        out.byte(0xFF)
    elif what == "tile":
        out.byte(0x60 | small(args[3], 15))
        out.byte(args[1], 0, 0xFE)
        out.byte(args[2])
    elif what == "place":
        out.byte(0x70 | small(args[2], 15))
        out.byte(args[1], 0, 0xFE)
    elif what == "party":
        out.byte((args[2] if len(args) > 2 else 0) << 4 | small(args[1], 15))
        out.byte(0)
    else:
        out.byte(PAN[what] << 4 | small(args[2], 7))
        out.byte(args[1], 1, 0xFE)


def small(v, most):
    if not 0 <= v <= most:
        raise ScriptError("speed %d is not in 0 to %d" % (v, most))
    return v


def write_scene(out, args):
    n = {v: k for k, v in SCENES.items()}[args[0]]
    out.byte(n)
    if (len(args) > 1) == (n in (3, 6)):
        raise ScriptError("scene %s takes %s number" % (args[0], "no" if n in (3, 6) else "a"))
    if len(args) > 1:
        out.byte(args[1])


def write_letters(out, args):
    out.word(args[0])
    for c in args[1].encode("ascii"):
        out.byte(c, 32, 126)
    out.byte(0)


FORM_WRITE = {0x10: write_choice, 0x12: write_visits, 0x14: write_test, 0x41: write_camera, 0x5B: write_scene, 0x6D: write_letters, 0x6E: write_letters}


def check_enter(lines):
    """The script of a map's entry runs once (80:BEAF): what waits for a later frame or opens a text would end it there."""
    for line in lines:
        if line.kind == "text":
            raise ScriptError("section enter: a script that runs when the map is entered cannot show a text")
        if line.kind == "command":
            c = COMMANDS[line.number]
            if "text" in c.goes or c.goes == "next frame" or c.goes == "waits" and line.number not in INSIDE:
                raise ScriptError("section enter: `%s` waits or opens a text; a script that runs when the map is entered would end there" % c.name)


def assemble(lines, packer, front=b""):
    """(bytes, {label: offset}, [(offset, label)], [offset of a command of BACK_SHORT]) of the lines. front: the bytes between the base and the first
    line, which a text may copy from."""
    out, labels, words, short, text = bytearray(front), {}, [], [], False
    for line in lines:
        try:
            for name in line.labels:
                if name in labels:
                    raise ScriptError("label %s is there twice" % name)
                if text:
                    raise ScriptError("label %s stands inside of a text" % name)
                labels[name] = len(out)
            if line.kind == "text":
                if not text:
                    raise ScriptError("a text needs a command in front of it that opens it, such as `say`")
                packer.pack(line.args[0], out)
                continue
            if text and (line.kind != "command" or line.number not in IN_TEXT):
                raise ScriptError("the text in front is not closed: `wait`, `end` or `choose` is missing")
            b = encode_line(line)
        except (ScriptError, X.TextError) as e:
            raise ScriptError("%s%s" % ("line %d: " % line.where if line.where else "", e)) from None
        words += [(len(out) + at, target) for at, target in b.words]
        if line.kind == "command" and line.number in BACK_SHORT:
            short.append(len(out) - len(front))
        out += b.data
        if line.kind == "command":
            text = line.number in OPENS if not text else line.number == 0x08
        else:
            text = False
    if text:
        raise ScriptError("the last text is not closed: `wait`, `end` or `choose` is missing")
    return bytes(out[len(front):]), {k: v - len(front) for k, v in labels.items()}, [(at - len(front), t) for at, t in words], short


# ---- lines <-> text ----

def number(v, t):
    if t in ("who", "hero") and v < len(HEROES):
        return HEROES[v]
    if t == "who" and v == 0xFF:
        return "all"
    if t == "dir":
        return DIRS.get(v, "$%02X" % v)
    if t in HEX:
        return "$%0*X" % (3 if t in ("item", "itemh") else 4 if SIZE.get(t) == 2 else 2, v)
    return str(v)


def value(s, t=""):
    if t in ("who", "hero") and s in HEROES:
        return HEROES.index(s)
    if t == "who" and s == "all":
        return 0xFF
    if t == "dir" and s in DIRS.values():
        return next(n for n, name in DIRS.items() if name == s)
    m = re.fullmatch(r"\$([0-9A-Fa-f]+)|(-?\d+)", s)
    if not m:
        raise ScriptError("%s is no number" % (s or "nothing"))
    return int(m[1], 16) if m[1] else int(m[2])


def target(s):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s):
        raise ScriptError("%s is no label" % (s or "nothing"))
    return To(s)


def show_line(line, names):
    """Lines of the file for one Line; names: {offset: label}."""
    if line.kind == "text":
        return ['"%s"' % s for s in line.args[0].split("\n")]
    if line.kind == "locks":
        return ["lock %d, $%03X" % row for row in line.args] + ["end_locks"]
    c, a = COMMANDS[line.number], line.args

    def to(x):
        return names[x.target]
    n = c.number
    if not c.form:
        args = [to(v) if t == "to" else number(v, t) for (_x, t), v in zip(c.params, a)]
    elif n == 0x10:
        args = [to(x) for x in a]
    elif n == 0x12:
        args = ["$%02X" % a[0]] + [to(x) for x in a[1:]]
    elif n == 0x14:
        args = [show_condition(x, to) for x in a]
    elif n == 0x5B:
        args = [" ".join(str(x) for x in a)]
    elif n == 0x41:
        args = [a[0]] + [("$%02X" % x if a[0] == "place" and not i else str(x)) for i, x in enumerate(a[1:])]
        if a[0] == "party" and not a[2]:
            args.pop()
    else:
        args = ["$%04X" % a[0], '"%s"' % a[1]]
    return [(c.name + " " + ", ".join(args)).strip()]


def show_condition(x, to):
    name, *r = x
    if name in ("goto", "else"):
        return "%s %s" % (name, to(r[0]))
    if name == "flag":
        return ("", "or ", "and ", "")[r[0]] + ("no " if r[1] else "") + "flag $%02X" % r[2]
    if name == "spell":
        return "%s knows $%02X" % (number(r[1], "hero"), r[2]) + (" /%d" % r[0] if r[0] else "")
    if name == "dead":
        return "dead $%02X" % r[1] + (" /%d/%d" % (r[0], r[2]) if r[0] or r[2] else "")
    if name == "came":
        return "came %s %d" % (COMPARE[r[0]], r[2]) + (" /%d" % r[1] if r[1] else "")
    first = {"item": "$%03X" % r[1], "var": "$%02X" % r[1]}.get(name) or number(r[1], "hero")
    return "%s %s %s %d" % (name, first, COMPARE[r[0]], r[2])


def parse_condition(s):
    m = re.fullmatch(r"(goto|else) +(\S+)", s)
    if m:
        return m[1], target(m[2])
    m = re.fullmatch(r"(or +|and +)?(no +)?flag +(\S+)", s)
    if m:
        return "flag", {"": 0, "or": 1, "and": 2}[(m[1] or "").strip()], int(bool(m[2])), value(m[3])
    m = re.fullmatch(r"(\S+) +knows +(\S+)( /(\d))?", s)
    if m:
        return "spell", int(m[4] or 0), value(m[1], "hero"), value(m[2])
    m = re.fullmatch(r"dead +(\S+)( /(\d)/(\d+))?", s)
    if m:
        return "dead", int(m[3] or 0), value(m[1], "who"), int(m[4] or 0)
    m = re.fullmatch(r"came +(\S+) +(\S+)( /(\d+))?", s)
    if m and m[1] in COMPARE:
        return "came", COMPARE.index(m[1]), int(m[4] or 0), value(m[2])
    m = re.fullmatch(r"(item|var|hp|mp|level|always) +(\S+) +(\S+) +(\S+)", s)
    if m and m[3] in COMPARE:
        return m[1], COMPARE.index(m[3]), value(m[2], "" if m[1] in ("item", "var") else "hero"), value(m[4])
    raise ScriptError("condition not understood: %s" % s)


def show(lines, names):
    """Text of the lines; names: {offset: [labels]}."""
    first, out = {at: n[0] for at, n in names.items()}, []
    for line in lines:
        for name in names.get(line.at, ()):
            if out and not out[-1].endswith(":"):
                out.append("")
            out.append(name + ":")
        out += ["    " + s for s in show_line(line, first)]
    return out


def targets(lines):
    out = set()
    for line in lines:
        for a in line.args:
            for x in a if isinstance(a, tuple) else (a,):
                if isinstance(x, To):
                    out.add(x.target)
    return out


def split_args(s):
    return [a.strip() for a in s.split(",")] if s.strip() else []


def parse_command(s):
    name, _, rest = s.partition(" ")
    if name not in BY_NAME:
        raise ScriptError("%s is no command (docs/script-commands.md)" % name)
    c = BY_NAME[name]
    if c.number in (0x6D, 0x6E):
        m = re.fullmatch(r'\s*(\S+)\s*,\s*"([^"]*)"\s*', rest)
        if not m:
            raise ScriptError('%s: a place and letters in "" are needed' % name)
        return Line("command", c.number, [value(m[1]), m[2]])
    a = split_args(rest)
    if c.number == 0x10:
        args = [target(x) for x in a]
    elif c.number == 0x12:
        args = [value(a[0] if a else "")] + [target(x) for x in a[1:]]
    elif c.number == 0x14:
        args = [parse_condition(x) for x in a]
    elif c.number == 0x5B:
        w = rest.split()
        if not w or w[0] not in SCENES.values():
            raise ScriptError("scene: one of %s" % ", ".join(SCENES.values()))
        args = [w[0]] + [value(x) for x in w[1:]]
    elif c.number == 0x41:
        want = {"arrive": (1,), "tile": (4,), "place": (3,), "party": (2, 3), "up": (3,), "down": (3,), "left": (3,), "right": (3,)}
        if not a or a[0] not in want or len(a) not in want[a[0]]:
            raise ScriptError("camera_move: `arrive`, `tile, x, y, speed`, `place, number, speed`, `party, speed` or `up|down|left|right, tiles, speed`")
        args = [a[0]] + [value(x) for x in a[1:]]
    else:
        if len(a) != len(c.params):
            raise ScriptError("%s takes %d values (%s), not %d" % (name, len(c.params), ", ".join(p for p, _t in c.params) or "none", len(a)))
        args = [target(x) if t == "to" else value(x, t) for x, (_p, t) in zip(a, c.params)]
        for v, (p, t) in zip(args, c.params):
            if t != "to":
                lo, hi = RANGE.get(t, (0, 255))
                if not lo <= v <= hi:
                    raise ScriptError("%s: %s goes from %d to %d" % (name, p, lo, hi))
    return Line("command", c.number, args)


def parse(rows):
    """[Line] of [(line number, text)]."""
    out, labels, strings, locks = [], [], [], None

    def flush():
        nonlocal strings
        if strings:
            line = Line("text", args=["\n".join(s for _n, s in strings)], where=strings[0][0])
            strings = []
            out.append(line)

    for n, row in rows:
        s = row.strip()
        if not s or s.startswith("#"):
            continue
        try:
            if s.startswith('"'):
                if not s.endswith('"') or len(s) < 2:
                    raise ScriptError('the text line has no " at its end')
                if labels:
                    raise ScriptError("a label cannot stand in front of a text; put it in front of the command that opens it")
                strings.append((n, s[1:-1]))
                continue
            flush()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*:", s):
                labels.append(s[:-1])
                continue
            if s.startswith("lock "):
                a = split_args(s[5:])
                if len(a) != 2:
                    raise ScriptError("lock takes a door and an item")
                if locks is None:
                    locks = Line("locks", where=n)
                    locks.labels, labels = labels, []
                locks.args.append((value(a[0]), value(a[1])))
                continue
            if s == "end_locks":
                if locks is None:
                    locks = Line("locks", where=n)
                    locks.labels, labels = labels, []
                out.append(locks)
                locks = None
                continue
            if locks is not None:
                raise ScriptError("end_locks is missing")
            line = parse_command(s)
        except (ScriptError, X.TextError) as e:
            raise ScriptError("line %d: %s" % (n, e)) from None
        line.where, line.labels, labels = n, labels, []
        out.append(line)
    flush()
    if locks is not None:
        raise ScriptError("end_locks is missing at the end")
    if labels:
        raise ScriptError("nothing stands behind the label %s" % labels[0])
    return out
