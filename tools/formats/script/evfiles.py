"""The files in assets/script/ (they hold the game's content and are not tracked):

    maps/XX.txt         the scripts of map $XX
    names.txt           the names of the maps
    dictionary.txt      the 640 words of the text packing, one in a line
    travellers.txt      where the 64 travelling persons ($10 to $4F) are when a new game begins
    *_room.bin          what stands behind the scripts and behind the dictionary: noise that nothing reads
"""
import os

import evlang as L
import evrom as R
import evtext as X
from snesdis import profile


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "script")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        raise L.ScriptError("%s is missing" % path) from None
    except UnicodeDecodeError as e:
        raise L.ScriptError("%s is not UTF-8: %s" % (path, e)) from None


def show_map(mp, name):
    out = ["# Map $%02X%s" % (mp.number, ": " + name if name else ""), "# docs/script.md, docs/script-commands.md", ""]
    for t in R.TABLES:
        if mp.tables[t]:
            out.append("table " + t)
            out += ["    $%02X  %s" % row for row in mp.tables[t]]
            out.append("")
    out += L.show(mp.lines, mp.names)
    out += ["", "section enter", ""] + L.show(mp.enter, mp.enter_names)
    return "\n".join(out) + "\n"


def parse_map(text):
    """(tables, lines, lines of the enter script)"""
    tables, table, parts, part = {t: [] for t in R.TABLES}, None, [[], []], 0
    for n, row in enumerate(text.split("\n"), 1):
        s = row.strip()
        if not s or s.startswith("#"):
            continue
        w = s.split()
        if w[0] == "table" and len(w) == 2:
            table = w[1]
            if table not in tables:
                raise L.ScriptError("line %d: there is no table %s (%s)" % (n, table, ", ".join(R.TABLES)))
        elif w[0] == "section":
            if w[1:] != ["enter"]:
                raise L.ScriptError("line %d: the only section is `enter`" % n)
            part, table = 1, None
        elif table and not s.endswith(":"):
            try:
                if len(w) != 2:
                    raise L.ScriptError("a table has lines with a number and a label")
                tables[table].append((L.value(w[0]), w[1]))
            except L.ScriptError as e:
                raise L.ScriptError("line %d: %s" % (n, e)) from None
        else:
            table = None
            parts[part].append((n, row))
    return tables, L.parse(parts[0]), L.parse(parts[1])


NAMES_HEAD = """# Names of the maps: number, name. ~ in front: packed as the original does it, which shows other letters, because a copy
# from $1000 on does not fit into the 12 bits of its place (80:C9C0). Without the ~ the name is packed right.
"""


TRAVELLERS_HEAD = "# Persons that go from map to map, as they are when a new game begins: person, figure, map, place. `none`: free. 64 lines.\n"


def extract(top, rom):
    image = R.Image(rom)
    for m in range(R.MAPS):
        write(os.path.join(top, "maps", "%02X.txt" % m), show_map(image.map(m), image.names.names[m]))
    write(os.path.join(top, "names.txt"), NAMES_HEAD + "".join(("$%02X %s%s" % (i, "~" if i in image.names.wrong else " ", s)).rstrip() + "\n" for i, s in enumerate(image.names.names)))
    write(os.path.join(top, "dictionary.txt"), "".join('"%s"\n' % w for w in X.Dictionary.words))
    write(os.path.join(top, "travellers.txt"), TRAVELLERS_HEAD + "".join("$%02X $%02X $%02X $%02X\n" % row if row[0] != 0xFF else "none\n" for row in image.travellers))
    for name, data in (("script", image.b[image.end:]), ("dictionary", rom[image.dictionary_end:R.DICTIONARY_END])):
        with open(os.path.join(top, name + "_room.bin"), "wb") as f:
            f.write(data)
    return image


def read_names(top):
    names, wrong = {}, set()
    for n, row in enumerate(read(os.path.join(top, "names.txt")).split("\n"), 1):
        if row.strip() and not row.startswith("#"):
            try:
                i = L.value(row.split()[0])
            except L.ScriptError as e:
                raise L.ScriptError("names.txt, line %d: %s" % (n, e)) from None
            rest = row[len(row.split()[0]):].strip()
            if rest.startswith("~"):
                wrong.add(i)
                rest = rest[1:].strip()
            if i in names or not 0 <= i < R.SLOTS:
                raise L.ScriptError("names.txt, line %d: number $%02X is there twice or too high" % (n, i))
            names[i] = rest
    if len(names) != R.SLOTS:
        raise L.ScriptError("names.txt: %d names are missing" % (R.SLOTS - len(names)))
    return R.Names([names[i] for i in range(R.SLOTS)], wrong)


def read_travellers(top):
    out = []
    for n, row in enumerate(read(os.path.join(top, "travellers.txt")).split("\n"), 1):
        w = row.split()
        if w and not row.startswith("#"):
            try:
                v = (0xFF,) * 4 if w == ["none"] else tuple(L.value(x) for x in w)
                if len(v) != 4 or not all(0 <= x <= 255 for x in v):
                    raise L.ScriptError("four numbers from 0 to 255, or `none`")
            except L.ScriptError as e:
                raise L.ScriptError("travellers.txt, line %d: %s" % (n, e)) from None
            out.append(v)
    if len(out) != R.TRAVELLERS:
        raise L.ScriptError("travellers.txt: %d lines, not %d" % (len(out), R.TRAVELLERS))
    return out


def build(top):
    """({name of a built file: bytes}, [notes]) of the files in top."""
    words = [row.strip() for row in read(os.path.join(top, "dictionary.txt")).split("\n") if row.strip()]
    if any(len(w) < 3 or w[0] != '"' or w[-1] != '"' for w in words):
        raise L.ScriptError('dictionary.txt: a word in "" in each line')
    try:
        dictionary = R.build_dictionary([w[1:-1] for w in words])
    except X.TextError as e:
        raise L.ScriptError(str(e)) from None
    packer, enters, maps = X.Packer(), [], []
    for m in range(R.MAPS):
        path = os.path.join(top, "maps", "%02X.txt" % m)
        try:
            tables, lines, enter = parse_map(read(path))
            if not enter or "enter" not in enter[0].labels:
                raise L.ScriptError("the first label behind `section enter` must be enter:")
            L.check_enter(enter)
            b, labels, at, _short = L.assemble(enter, packer)
            enters.append((b, at, labels))
            maps.append(R.assemble_map(tables, lines, packer, m))
        except L.ScriptError as e:
            raise L.ScriptError("maps/%02X.txt: %s" % (m, e)) from None
    whole = R.layout(read_names(top), enters, read_travellers(top), maps)
    noise = {}
    for name in ("script", "dictionary"):
        with open(os.path.join(top, name + "_room.bin"), "rb") as f:
            noise[name] = f.read()
    size = R.DICTIONARY_END - R.DICTIONARY
    if len(dictionary) > size:
        raise L.ScriptError("the dictionary is %d bytes too long for its place up to the end of bank $8E" % (len(dictionary) - size))
    notes, limit = [], R.ROOM_END - R.START
    old = limit - len(noise["script"])
    if len(whole) != old:
        notes.append("the scripts are %d bytes %s; %d bytes are free" % (abs(len(whole) - old), "longer" if len(whole) > old else "shorter", limit - len(whole)))
    whole = R.fill(whole, limit, noise["script"])
    out = {n: whole[a - R.START:b - R.START] for n, a, b, _l in R.windows() if n != "dictionary"}
    out["dictionary"] = R.fill(dictionary, size, noise["dictionary"])
    return out, notes
