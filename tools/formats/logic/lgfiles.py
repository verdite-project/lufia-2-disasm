"""The programs of the map logic, 8F:8000-90:C000, as files in assets/logic/ (they hold the game's content and are not tracked):

    maps/XX.txt     the programs of map $XX; a map without a file has none
    room.bin        what stands behind the last program: nothing reads it

At 8F:8000 three bytes for each of the 242 maps: offset below $8000 and bank from there on, $FFFF for a map without programs. Then the blocks of the
maps, one behind the other. A block has 16 words, the offsets of its tables from its start; a table has rows of a number and a word, the offset
of a program, and ends with $FF. The programs of table 5 are lists of areas, which end with $FF too. All words count from the start of the block.
"""
import os
import re

import lgcode as L
from snesdis import profile
from snesdis.c816 import to_off

START, END = to_off(0x8F8000), to_off(0x8FFFFF) + 1 + 0x4000
MAPS, BANK, HEAD, NONE = 242, 0x8000, 32, 0xFFFF
TABLES = {0: "events", 1: "ahead", 2: "lift", 3: "effect_1e", 4: "effect_1a", 5: "lists", 7: "effect_2a"}      # the others are empty in every map, and nothing reads them
NUMBERS = {name: n for n, name in TABLES.items()}
EVENTS = {0: "ready", 2: "loaded", 6: "won", 7: "action", 0x0E: "put", 0x0F: "record", 0x10: "restarted", 0x11: "menu"}
LISTS = 5


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "logic")


class Program:
    """tables: {number: [(number, offset or label, line of the file)]}; lines."""

    def __init__(self):
        self.tables, self.lines = {n: [] for n in TABLES}, []


def word(b, p):
    return b[p] | b[p + 1] << 8


def split(b):
    """({map: its block}, the bytes behind the last) of the range."""
    at = {}
    for m in range(MAPS):
        offset = word(b, 3 * m)
        if offset != NONE:
            at[m] = b[3 * m + 2] * BANK + offset
    order = sorted(at, key=at.get)
    if order != sorted(at) or at[order[0]] != 3 * MAPS:
        raise L.LogicError("the blocks are not in the order of the maps")
    out = {}
    for m, following in zip(order, order[1:] + [None]):
        end = at[following] if following is not None else at[m] + length(b[at[m]:])
        out[m] = b[at[m]:end]
    return out, b[end:]


def length(b):
    """Length of the last block: up to the line behind which nothing is reached any more."""
    tables, p = heads(b)
    far = max(o for rows in tables.values() for _n, o in rows)
    lists = {o for _n, o in tables[LISTS]}
    while True:
        line = L.decode_list(b, p) if p in lists else L.decode_one(b, p)
        far = max([far] + [a.target for a in line.args if isinstance(a, L.To)])
        p = line.end
        if p > far and (line.number == L.AREAS or line.number is not None and L.COMMANDS[line.number].name in L.STOPS):
            return p


def heads(b):
    """The tables, and the place behind them."""
    p, tables = HEAD, {n: [] for n in TABLES}
    for n in range(HEAD // 2):
        if word(b, 2 * n) != p:
            raise L.LogicError("table %d does not lie behind the one before" % n)
        rows = []
        while b[p] != 0xFF:
            rows.append((b[p], word(b, p + 1)))
            p += 3
        p += 1
        if n in TABLES:
            tables[n] = rows
        elif rows:
            raise L.LogicError("table %d is not empty" % n)
    return tables, p


def read_block(b):
    out = Program()
    out.tables, p = heads(b)
    out.lines = L.decode(b, p, len(b), {o for _n, o in out.tables[LISTS]})
    return out


def names_of(prog):
    """{offset: label} of everything that is named: the entries of the tables and the targets of jumps."""
    out = {}
    for n in prog.tables:
        for number, offset in prog.tables[n]:
            name = EVENTS.get(number, "event_%02x" % number) if n == 0 else "list_%02x" % (0x80 + number) if n == LISTS else "%s_%02x" % (TABLES[n], number)
            out.setdefault(offset, name)
    places = {line.at for line in prog.lines}
    jumps = {a.target for line in prog.lines for a in line.args if isinstance(a, L.To)}
    lost = sorted(o for o in set(out) | jumps if o not in places)
    if lost:
        raise L.LogicError("a jump goes to $%04X, where no command starts" % lost[0])
    for i, o in enumerate(sorted(jumps - set(out)), 1):
        out[o] = "l%d" % i
    return out


def show(m, name, prog):
    names = names_of(prog)
    out = ["# Map $%02X%s" % (m, ": " + name if name else ""), "# docs/map-logic.md, docs/logic-commands.md", ""]
    for n in sorted(TABLES):
        if not prog.tables[n]:
            continue
        out.append("table " + TABLES[n])
        for number, x in prog.tables[n]:
            out.append("    %s  %s" % (EVENTS.get(number, "$%02X" % number) if n == 0 else "$%02X" % (number + 0x80 * (n == LISTS)), names[x]))
        out.append("")
    for line in prog.lines:
        if line.at in names:
            if out[-1]:
                out.append("")
            out.append(names[line.at] + ":")
        out.append("    " + L.show_line(line, names))
    return "\n".join(out) + "\n"


def parse(text):
    prog, table, labels = Program(), None, []
    seen = set()
    for where, row in enumerate(text.split("\n"), 1):
        s = row.split("#")[0].strip()
        if not s:
            continue
        w = s.split()
        try:
            if w[0] == "table":
                if len(w) != 2 or w[1] not in NUMBERS:
                    raise L.LogicError("there is no table %s (%s)" % (" ".join(w[1:]) or "without a name", ", ".join(NUMBERS)))
                if w[1] in seen:
                    raise L.LogicError("table %s is there twice" % w[1])
                table = w[1]
                seen.add(table)
            elif re.fullmatch(L.LABEL + ":", s):
                labels.append(s[:-1])
                table = None
            elif table:
                rows = prog.tables[NUMBERS[table]]
                n = next((k for k, v in EVENTS.items() if v == w[0]), None) if table == "events" and w[0] in EVENTS.values() else L.number(w[0])
                n -= 0x80 if table == "lists" else 0
                if not 0 <= n < (0x20 if table == "lists" else 0xFF):
                    raise L.LogicError("%s is no number of table %s" % (w[0], table))
                if n in [r[0] for r in rows]:
                    raise L.LogicError("%s is there twice in table %s" % (w[0], table))
                if len(w) != 2 or not re.fullmatch(L.LABEL, w[1]):
                    raise L.LogicError("a table has lines with a number and a label")
                rows.append((n, w[1], where))
            else:
                line = L.parse_line(s, where)
                line.labels, labels = labels, []
                prog.lines.append(line)
        except L.LogicError as e:
            raise L.LogicError("line %d: %s" % (where, e)) from None
    if labels:
        raise L.LogicError("nothing stands behind the label %s" % labels[0])
    return prog


def build_block(prog):
    code, labels, words = L.assemble(prog.lines)
    tables, lists = [prog.tables.get(n, []) for n in range(HEAD // 2)], {x for line in prog.lines if line.number == L.AREAS for x in line.labels}
    p, out, first = HEAD, bytearray(), HEAD + sum(3 * len(rows) + 1 for rows in tables)

    def place(name, where):
        if name not in labels:
            raise L.LogicError("line %s: there is no label %s" % (where, name))
        return (labels[name] + first).to_bytes(2, "little")
    for rows in tables:
        out += p.to_bytes(2, "little")
        p += 3 * len(rows) + 1
    for n, rows in enumerate(tables):
        for number, name, where in rows:
            out += bytes([number]) + place(name, where)
            if (name in lists) != (n == LISTS):
                raise L.LogicError("line %s: %s is %s" % (where, name, "no line `areas`" if n == LISTS else "a list of areas, no program"))
        out.append(0xFF)
    for at, name, where in words:
        code[at:at + 2] = place(name, where)
    if first + len(code) > BANK:
        raise L.LogicError("%d bytes, more than %d" % (first + len(code), BANK))
    return bytes(out + code)


def map_names():
    """Names of the maps for the first line of each file, from the asset tree of the scripts if it is there."""
    path, out = os.path.join(os.path.dirname(assets_dir()), "script", "names.txt"), {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in f:
                m = re.match(r"\$([0-9A-F]{2}) [~ ]?(.+)", row)
                if m:
                    out[int(m[1], 16)] = m[2].strip()
    return out


def extract(top, rom):
    blocks, room = split(rom[START:END])
    folder = os.path.join(top, "maps")
    os.makedirs(folder, exist_ok=True)
    names = map_names()
    for m, b in blocks.items():
        try:
            text = show(m, names.get(m, ""), read_block(b))
        except L.LogicError as e:
            raise L.LogicError("map $%02X: %s" % (m, e)) from None
        with open(os.path.join(folder, "%02X.txt" % m), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    with open(os.path.join(top, "room.bin"), "wb") as f:
        f.write(room)
    return blocks


def build(top):
    """(the bytes of the range, [notes])"""
    folder = os.path.join(top, "maps")
    if not os.path.isdir(folder):
        raise L.LogicError("%s is missing" % folder)
    head, body, p = bytearray(), bytearray(), 3 * MAPS
    for name in sorted(os.listdir(folder)):
        if not re.fullmatch(r"[0-9A-Fa-f]{2}\.txt", name) or int(name[:2], 16) >= MAPS:
            raise L.LogicError("maps/%s: a file here is called 00.txt to %02X.txt" % (name, MAPS - 1))
    for m in range(MAPS):
        path = os.path.join(folder, "%02X.txt" % m)
        if not os.path.exists(path):
            head += b"\xFF\xFF\xFF"
            continue
        try:
            with open(path, encoding="utf-8") as f:
                block = build_block(parse(f.read()))
        except UnicodeDecodeError as e:
            raise L.LogicError("maps/%02X.txt is not UTF-8: %s" % (m, e)) from None
        except L.LogicError as e:
            raise L.LogicError("maps/%02X.txt: %s" % (m, e)) from None
        head += (p % BANK).to_bytes(2, "little") + bytes([p // BANK])
        body += block
        p += len(block)
    with open(os.path.join(top, "room.bin"), "rb") as f:
        room = f.read()
    size = END - START
    if p > size:
        raise L.LogicError("the programs are %d bytes too long for their place up to 90:C000" % (p - size))
    notes, old = [], size - len(room)
    if p != old:
        notes.append("the programs are %d bytes %s; %d bytes are free" % (abs(p - old), "longer" if p > old else "shorter", size - p))
    fill = room[max(0, p - old):]
    return bytes(head + body + b"\xFF" * (size - p - len(fill)) + fill), notes
