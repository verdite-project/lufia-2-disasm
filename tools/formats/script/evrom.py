"""Where the scripts, the names of the maps and the dictionary lie, and how they are laid out again (docs/script.md, docs/formats/text.md).

87:8000 is the start of one file over eight banks: MH, 3, the offset of the travelling persons (word), 256 records of 8 bytes at $10, 256 names (the 0 behind the last
one is the enter script of the numbers behind the last map), the 242 scripts that run when a map is entered, the 64 travelling persons, and the 242 script blocks of the maps.
A record: offset of the map's block (word below $8000, bank), offset of its enter script (the same), offset of its name (word); all count from 87:8000.
A travelling person: number, figure, map, place, as they stand when a new game begins (83:ADDF); number $FF: none.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import evlang as L              # noqa: E402
import evtext as X              # noqa: E402

BANK = 0x8000
START = 0x07 * BANK             # 87:8000
ROOM_END = 0x0E * BANK + 0x3000 # 8E:B000, where code begins; from the end of the scripts to here stands noise that nothing reads
RECORD, RECORDS, SLOTS, MAPS = 8, 0x10, 256, 0xF2
NAMES = RECORDS + RECORD * SLOTS
TABLES = ("ready", "story", "person", "zone", "table5", "table6")
LOCKS = (0, 3)                  # table `ready`, number 3: no script but a list of locked doors (8E:B63B)
HEADER = 14
TRAVELLERS = 64
MAGIC = b"MH\3"
DICTIONARY, DICTIONARY_END = 0x0E * BANK + 0x6A00, 0x0F * BANK      # 8E:EA00; behind the words also noise, up to the end of the bank


def word(b, o):
    return b[o] | b[o + 1] << 8


def split(o):
    """An offset as word below $8000 and bank."""
    return bytes((o & 255, o >> 8 & 0x7F, o >> 15))


def join(b, o):
    return b[o + 2] << 15 | word(b, o)


def read_dictionary(rom):
    out, end = [], 0
    for i in range(X.WORDS):
        p = DICTIONARY + word(rom, DICTIONARY + 2 * i)
        e = rom.index(b"\0", p)
        out.append("".join(X.letter(c) for c in rom[p:e]))
        end = max(end, e + 1)
    return out, end


def build_dictionary(words):
    X.Dictionary.load(words)
    at, heads, bodies = 2 * len(words), bytearray(), bytearray()
    for w in words:
        heads += bytes((at & 255, at >> 8))
        b = bytes(X.CODES[c] for c in w) + b"\0"
        bodies += b
        at += len(b)
    return bytes(heads + bodies)


class Map:
    """tables: {name: [(number, label)]}; lines: the scripts; enter: the script when the map is entered."""

    def __init__(self, number, tables, lines, names, enter, enter_names):
        self.number, self.tables, self.lines, self.names, self.enter, self.enter_names = number, tables, lines, names, enter, enter_names


class Names:
    """The 256 names, and how the original packed them: 80:C9C0 takes 12 bits for the place of a copy. The packer of the original did not
    know that, so a copy from offset $1000 on shows other letters. wrong: numbers of the names that are packed like that."""

    def __init__(self, names, wrong):
        self.names, self.wrong = names, wrong

    @classmethod
    def read(cls, b, starts):
        names, wrong = [], set()
        for i, p in enumerate(starts):
            s = ""
            while b[p]:
                if b[p] == 10:
                    v, n = word(b, p + 1) & 0xFFF, (b[p + 2] >> 4) + 2
                    if v < NAMES or any(c not in X.LETTERS for c in b[v:v + n]):
                        v += 0x1000
                        wrong.add(i)
                    s += "".join(X.letter(c) for c in b[v:v + n])
                    p += 3
                else:
                    s += X.letter(b[p])
                    p += 1
            names.append(s)
        return cls(names, wrong)

    def build(self, out):
        """Append the names to out; their offsets."""
        starts = []
        for i, s in enumerate(self.names):
            starts.append(len(out))
            try:
                t = bytes(X.CODES[c] for c in s)
            except KeyError as e:
                raise L.ScriptError("name of map $%02X: the font has no letter %s" % (i, e)) from None
            top = len(out) if i in self.wrong else min(len(out), 0x1000)
            p, first = 0, len(out)
            seen = bytes(out[:top])
            while p < len(t):
                best, n = None, 4
                while n <= 17 and p + n <= len(t):
                    q = seen.rfind(t[p:p + n], NAMES)
                    if q < 0 or q >= 0x1000 and i not in self.wrong:
                        break
                    best = (n, q)
                    n += 1
                if best:
                    n, q = best
                    v = q & 0xFFF | n - 2 << 12
                    out += bytes((10, v & 255, v >> 8))
                    p += n
                else:
                    out.append(t[p])
                    p += 1
            out.append(0)
            if len(out) - first > 256:
                raise L.ScriptError("name of map $%02X is too long" % i)
        return starts


class Image:
    """The file as it is in a ROM."""

    def __init__(self, rom):
        self.rom = rom
        X.Dictionary.words, self.dictionary_end = read_dictionary(rom)
        b = self.b = rom[START:ROOM_END]
        rec = [RECORDS + RECORD * i for i in range(SLOTS)]
        self.bases = [join(b, r) for r in rec]
        self.enters = [join(b, r + 3) for r in rec]
        self.name_starts = [word(b, r + 6) for r in rec]
        self.end = self.bases[MAPS]
        if b[:3] != MAGIC or any(b[5:RECORDS]) or any(b[x:x + 2] != b"PH" for x in self.bases[:MAPS]):
            raise L.ScriptError("the scripts are not at 87:8000")
        self.travel = word(b, 3)
        self.travellers = [tuple(b[self.travel + 4 * i:self.travel + 4 * i + 4]) for i in range(TRAVELLERS)]
        self.names = Names.read(b, self.name_starts)

    def map(self, m):
        b, base = self.b, self.bases[m]
        end = self.bases[m + 1]
        tables, first, data, names = {}, base + HEADER, set(), {}
        for i, name in enumerate(TABLES):
            p = base + word(b, base + 2 + 2 * i)
            rows = tables[name] = []
            while b[p] != 0xFF:
                at = base + word(b, p + 1)
                rows.append((b[p], at))
                if (i, b[p]) == LOCKS:
                    data.add(at)
                p += 3
            first = max(first, p + 1)
        lines = L.decode(b, first, end, base, data)
        for name in TABLES:
            for n, at in tables[name]:
                label = "locks" if at in data else "%s_%02X" % (name, n)
                if label not in names.setdefault(at, []):
                    names[at].append(label)
        self.label(names, lines, "at")
        tables = {t: [(n, names[at][0] if at in data or "%s_%02X" % (t, n) not in names[at] else "%s_%02X" % (t, n)) for n, at in rows] for t, rows in tables.items()}
        start = self.enters[m]
        stop = self.enters[m + 1] if m + 1 < MAPS else self.travel
        enter = L.decode(b, start, stop, 0)
        enter_names = {start: ["enter"]}
        self.label(enter_names, enter, "enter")
        return Map(m, tables, lines, names, enter, enter_names)

    @staticmethod
    def label(names, lines, word_):
        places = {line.at for line in lines}
        for i, at in enumerate(sorted(L.targets(lines) - set(names)), 1):
            names[at] = ["%s_%d" % (word_, i)]
        lost = [at for at in names if at not in places]
        if lost:
            raise L.ScriptError("a jump leads into the middle of a command: %s" % ", ".join("%05X" % x for x in lost))


def assemble_map(tables, lines, packer, m):
    """The script block of a map: bytes, [(offset behind a jump, its target)], offsets of the commands of BACK_SHORT."""
    size = HEADER + sum(3 * len(tables[t]) + 1 for t in TABLES)
    body, labels, words, short = L.assemble(lines, packer, b"\0" * size)
    out = bytearray(size) + body

    def word_of(name, what):
        if name not in labels:
            raise L.ScriptError("%s: there is no label %s" % (what, name))
        v = labels[name] + size
        if v > 0xFFFF:
            raise L.ScriptError("map $%02X: the scripts are longer than 64 KB" % m)
        return bytes((v & 255, v >> 8))
    for at, name in words:
        out[size + at:size + at + 2] = word_of(name, "jump")
    out[0:2] = b"PH"
    p = HEADER
    for i, t in enumerate(TABLES):
        out[2 + 2 * i:4 + 2 * i] = bytes((p & 255, p >> 8))
        if len({n for n, _l in tables[t]}) != len(tables[t]):
            raise L.ScriptError("table %s has a number twice" % t)
        for n, name in tables[t]:
            if not 0 <= n < 0xFF:
                raise L.ScriptError("table %s: number %d is not in 0 to 254" % (t, n))
            out[p:p + 3] = bytes((n,)) + word_of(name, "table " + t)
            p += 3
        out[p] = 0xFF
        p += 1
    jumps = [(size + at + 2, labels[name] + size) for at, name in words]
    return bytes(out), jumps, [size + at for at in short]


def fault(m, at, block):
    """Why the script block of map m cannot stand at offset at, or None. The interpreter goes over a bank edge (80:C0B7, 80:C102), with these limits."""
    data, jumps, short = block
    edge = BANK - at % BANK
    if edge < HEADER:
        return "its header would lie over the edge"                     # 80:C12E steps over it twice
    for source, target in jumps:
        if source >= edge > target:
            return "a jump would lead from behind the edge to a place in front of it"       # 80:A3C6 notes the bank, but reads on in the one behind
    if edge - 1 in short:
        return "a command `walk` or `wait_path` would be its last byte"       # 80:A80F and 80:AFE7 step back one byte less than they took
    return None


def place(m, at, block, limit):
    """The first offset from at on where the block works."""
    first, why = at, None
    while at < limit:
        why = fault(m, at, block)
        if not why:
            return at
        at += 1
    raise L.ScriptError("map $%02X: there is no place for its scripts from offset $%05X on: at the edge of the bank %s. Make the scripts of this map or of one in front "
                        "of it shorter" % (m, first, why or "there is no room"))


def layout(names, enters, travellers, maps):
    """The whole file. enters, maps: (bytes, offsets of the words that hold a place in the file, labels) and the blocks of assemble_map()."""
    out = bytearray(RECORDS + RECORD * SLOTS)
    starts = names.build(out)
    shared = len(out) - 1               # the 0 behind the last name is an `end`
    enter_starts = []
    for b, words, labels in enters:
        at = len(out)
        enter_starts.append(at)
        b = bytearray(b)
        for w, name in words:
            if name not in labels:
                raise L.ScriptError("enter script of map $%02X: there is no label %s" % (len(enter_starts) - 1, name))
            v = at + labels[name]
            b[w:w + 2] = bytes((v & 255, v >> 8))
        out += b
    out[:5] = MAGIC + bytes((len(out) & 255, len(out) >> 8))
    for row in travellers:
        out += bytes(row)
    if len(out) > BANK:
        raise L.ScriptError("names, enter scripts and travelling persons together are longer than bank $87")
    bases, limit = [], ROOM_END - START
    for m, b in enumerate(maps):
        at = len(out)
        if len(b[0]) > BANK:
            raise L.ScriptError("map $%02X: its scripts have %d bytes; more than %d could cross two bank edges" % (m, len(b[0]), BANK))
        out += bytes(place(m, at, b, limit) - at)
        bases.append(len(out))
        out += b[0]
    end = len(out)
    if end > limit:
        raise L.ScriptError("the scripts need %d bytes more than there are up to 8E:B000; make texts shorter" % (end - limit))
    for i in range(SLOTS):
        r = RECORDS + RECORD * i
        out[r:r + 3] = split(bases[i] if i < MAPS else end)
        out[r + 3:r + 6] = split(enter_starts[i] if i < MAPS else shared)
        out[r + 6:r + 8] = bytes((starts[i] & 255, starts[i] >> 8))
    return bytes(out)


def fill(data, size, noise):
    """data made as long as its place: with the end of the noise that stood there, and zeros in front of it when there is less."""
    room = size - len(data)
    return data + bytes(max(0, room - len(noise))) + noise[max(0, len(noise) - room):]


def windows():
    """[(name of the built file, image offset, end, label)]"""
    out = []
    a = START
    while a < ROOM_END:
        b = min((a // BANK + 1) * BANK, ROOM_END)
        n = 0x80 + a // BANK
        out.append(("maps_%02x" % n, a, b, "Script_Maps" if a == START else "Script_Maps%02X" % n))
        a = b
    out.append(("dictionary", DICTIONARY, DICTIONARY_END, "Text_Dictionary"))
    return out
