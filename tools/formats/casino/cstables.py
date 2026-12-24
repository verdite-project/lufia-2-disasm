"""The tables of the casino as text: reels, odds, codes, places and ways of the cards, the blocks of the bingo board, and the wins that are numbers in the code.

Each line is `<table> <number of the row>  <name> <value> ...` or, for a table of single values, `<table> <row>  <value> <value> ...`. A `;` begins a note.
Tables with addresses in them (windows of the ranks, choices) are not here: they are source.
"""
import collections
import os

from actortext import TextError, lines, number, pairs, write
from mpblocks import MapError
from mpmeta import parse_tile, show_tile


# ---- values -----------------------------------------------------------------------------------------------------------------------------------------
class Number:
    """A number of one or two bytes, from low to high, stored as factor * number + add."""

    def __init__(self, size, low, high, factor=1, add=0):
        self.size, self.low, self.high, self.factor, self.add = size, low, high, factor, add

    def show(self, b):
        v = int.from_bytes(b, "little", signed=self.low < 0) - self.add
        if v % self.factor:
            raise TextError("%d is no multiple of %d" % (v, self.factor))
        return str(v // self.factor)

    def parse(self, word, where):
        return (number(word, self.low, self.high, where) * self.factor + self.add).to_bytes(self.size, "little", signed=self.low < 0)


class Tile:
    """The word of a tile in a map or, in sprites, of the first of four tiles: 0A4:3, with h, v turned over, ! in front."""
    size = 2

    def show(self, b):
        return show_tile(int.from_bytes(b, "little"))

    def parse(self, word, where):
        try:
            return parse_tile(word).to_bytes(2, "little")
        except MapError as e:
            raise TextError("%s: %s" % (where, e)) from None


class Place:
    """A place in a map of 32 columns, stored in bytes: column/row."""
    size = 2

    def show(self, b):
        v = int.from_bytes(b, "little") // 2
        return "%d/%d" % (v % 32, v // 32)

    def parse(self, word, where):
        x, slash, y = word.partition("/")
        if not slash:
            raise TextError("%s: %r is no place column/row" % (where, word))
        return (2 * (number(x, 0, 31, where, "column") + 32 * number(y, 0, 31, where, "row"))).to_bytes(2, "little")


class Name:
    """One of these names: {name: number}."""

    def __init__(self, size, names):
        self.size, self.names = size, names
        self.back = {v: k for k, v in names.items()}

    def show(self, b):
        return self.back[int.from_bytes(b, "little")]

    def parse(self, word, where):
        if word not in self.names:
            raise TextError("%s: %r is none of %s" % (where, word, " ".join(self.names)))
        return self.names[word].to_bytes(self.size, "little")


BYTE, WORD, STEP, PIXEL = Number(1, 0, 255), Number(2, 0, 65535), Number(1, -128, 127), Number(1, 0, 255)
FLOWERS = ("seven", "bar", "rose", "tulip", "violet", "lily", "cherry")
FLOWER = Name(1, dict({n: i for i, n in enumerate(FLOWERS)}, roseFG=10, tulipFG=11))
MARK = Name(1, {n: i for i, n in enumerate(("seven", "bar", "orb", "ship", "chest", "ghost", "cherry"))})
BUTTONS = {"A": 1, "B": 2, "Y": 3, "X": 4, "L": 5, "R": 6, "Select": 7, "Up": 0x100, "Down": 0x200, "Right": 0x400, "Left": 0x800}
CELL = Number(2, 0, 24, 2)


# ---- tables -----------------------------------------------------------------------------------------------------------------------------------------
class Rows:
    """rows records of these fields [(name, kind)], or with one kind each of width values. names: what each row is, for the note."""

    def __init__(self, at, name, file, note, rows, fields, width=1, names=()):
        self.at, self.name, self.file, self.note, self.rows, self.names = at, name, file, note, rows, names
        self.fields = fields if isinstance(fields, list) else None
        self.kind, self.width = fields, width
        self.step = sum(k.size for _n, k in fields) if self.fields else fields.size * width
        self.size = rows * self.step

    def show(self, b):
        out = []
        for i in range(self.rows):
            r, at, words = b[i * self.step:(i + 1) * self.step], 0, []
            for name, kind in self.fields or [(None, self.kind)] * self.width:
                words += ([name] if name else []) + [kind.show(r[at:at + kind.size])]
                at += kind.size
            out.append("%s %d  %s%s" % (self.name, i, " ".join(words), "  ; " + self.names[i] if i < len(self.names) and self.names[i] else ""))
        return out

    def parse(self, got):
        """got: [(where, words behind the name)]."""
        out = bytearray()
        for i, (where, w) in enumerate(got):
            if number(w[0], 0, 65535, where, "row") != i or i == self.rows:
                raise TextError("%s: %s" % (where, "%s has only %d rows" % (self.name, self.rows) if i == self.rows else "%s %d comes next" % (self.name, i)))
            if self.fields:
                f = pairs(w[1:], where, [n for n, _k in self.fields])
                out += b"".join(k.parse(f[n], where) for n, k in self.fields)
            else:
                if len(w) - 1 != self.width:
                    raise TextError("%s: %d values, not %d" % (where, len(w) - 1, self.width))
                out += b"".join(self.kind.parse(v, where) for v in w[1:])
        if len(got) != self.rows:
            raise TextError("%s.txt: %s has %d rows, not %d" % (self.file, self.name, len(got), self.rows))
        return bytes(out)


class Reels(Rows):
    """The strips of the reels, with what the code takes for granted."""

    def parse(self, got):
        out = super().parse(got)
        for where, w in got:
            for i in range(3, 8):
                if w[1 + i] != w[22 + i]:
                    raise TextError("%s: symbol %d is %s, but symbol %d is %s; the reel comes round there, so they must be the same" % (where, i, w[1 + i], i + 21, w[22 + i]))
            if w[25] != "seven":
                raise TextError("%s: symbols 3 and 24 must be a seven, the code gives 24 a picture of its own" % where)
        return out


class Codes:
    """Lists of buttons, each with 0 behind it, and $FFFF at the end."""

    def __init__(self, at, name, file, note, rows, size):
        self.at, self.name, self.file, self.note, self.rows, self.size = at, name, file, note, rows, size
        self.back = {v: k for k, v in BUTTONS.items()}

    def show(self, b):
        out = [[]]
        for i in range(0, self.size - 2, 2):
            v = b[i] | b[i + 1] << 8
            out.append([]) if not v else out[-1].append(self.back[v])
        return ["%s %d  %s" % (self.name, i, " ".join(r)) for i, r in enumerate(out[:-1])]

    def parse(self, got):
        out = bytearray()
        for i, (where, w) in enumerate(got):
            if number(w[0], 0, 65535, where, "row") != i:
                raise TextError("%s: %s %d comes next" % (where, self.name, i))
            if not 2 <= len(w) <= 15:
                raise TextError("%s: a code has 1 to 14 buttons, not %d" % (where, len(w) - 1))
            if w[-1] != "B":
                raise TextError("%s: the last button must be B, which closes the page and starts the comparison" % where)
            for v in w[1:]:
                if v not in BUTTONS:
                    raise TextError("%s: %r is none of %s" % (where, v, " ".join(BUTTONS)))
                out += BUTTONS[v].to_bytes(2, "little")
            out += b"\0\0"
        out += b"\xFF\xFF"
        if len(got) != self.rows or len(out) != self.size:
            raise TextError("%s.txt: %s must have %d codes with %d buttons together, not %d with %d" % (
                self.file, self.name, self.rows, self.size // 2 - self.rows - 1, len(got), len(out) // 2 - len(got) - 1))
        return bytes(out)


class Light:
    """The table for HDMA to the fixed colour: 52 lines without light, 40 lines, 32 lines with one light, 40 lines; the light is 0 to 31."""
    SPANS = (("above", 1), ("upper", 40), ("middle", 1), ("lower", 40))
    HEAD = (b"\x34", b"\xA8", b"\x20", b"\xA8")

    def __init__(self, at, name, file, note):
        self.at, self.name, self.file, self.note, self.size = at, name, file, note, 88

    def show(self, b):
        out, at = [], 0
        for (span, n), head in zip(self.SPANS, self.HEAD):
            if b[at:at + 1] != head:
                raise TextError("%s has an unknown form" % self.name)
            out.append("%s %s  %s" % (self.name, span, " ".join("%d" % (v & 31) if v else "off" for v in b[at + 1:at + 1 + n])))
            at += 1 + n
        return out

    def parse(self, got):
        out = bytearray()
        if [w[0] for _where, w in got] != [s for s, _n in self.SPANS]:
            raise TextError("%s.txt: %s needs the lines %s" % (self.file, self.name, " ".join(s for s, _n in self.SPANS)))
        for (where, w), (span, n), head in zip(got, self.SPANS, self.HEAD):
            if len(w) - 1 != n:
                raise TextError("%s: %d values, not %d" % (where, len(w) - 1, n))
            out += head + bytes(0 if v == "off" else 0xE0 | number(v, 0, 31, where, "light") for v in w[1:])
        return bytes(out) + b"\0" * (self.size - len(out))


def way(last):
    return [("x", PIXEL), ("y", PIXEL), ("dx", STEP), ("dy", STEP), last]


FRAMES, SHIFTS = ("frames", BYTE), [("place", Number(2, -1024, 1023)), ("way", Number(2, -1024, 1023))]
HANDS = ("the player", "first opponent", "second opponent", "third opponent; in blackjack the dealer")
MACHINES = ("1 coin", "10 and 100 coins")
CARD = ("first row", "second row", "third row", "fourth row", "fifth row", "last row")
TABLES = [
    Rows(0x84A611, "Casino_PileTiles", "cards", "The piles of 0 to 9 coins that show a digit of a stake: two tiles wide, three high.", 10, Tile(), 6),
    Rows(0x84B603, "Cards_BackTiles", "cards", "The back of a card: six rows of four tiles.", 6, Tile(), 4, CARD),
    Rows(0x84B633, "Cards_FaceTiles", "cards", "An open card; rank and suit are put on it.", 6, Tile(), 4, CARD),
    Rows(0x84B663, "Cards_TurnTiles", "cards", "A card that is half turned.", 6, Tile(), 4, CARD),
    Rows(0x84B693, "Cards_EdgeTiles", "cards", "A card seen from its edge.", 6, Tile(), 4, CARD),
    Rows(0x84B6C3, "Cards_SuitTiles", "cards", "First of the four tiles of each suit.", 1, Tile(), 4),
    Rows(0x84B6CB, "Cards_RankTiles", "cards", "First of the four tiles of each rank, ace to king.", 1, Tile(), 13),
    Rows(0x84B6ED, "Blackjack_OpenCardWays", "cards", "How the three open cards fly: start in pixels, pixels for each frame, frames.", 3, way(FRAMES)),
    Rows(0x84B6FC, "Blackjack_DealerWay", "cards", "How the first card of the dealer flies.", 1, way(FRAMES)),
    Rows(0x84B701, "Cards_DealWays", "cards", "How the dealt cards fly.", 20, way(("frames", Number(2, 1, 255))), names=["card %d, %s" % (i // 4 + 1, HANDS[i % 4]) for i in range(20)]),
    Rows(0x84B779, "Blackjack_PickWays", "cards", "How an open card flies to the player, from each of the three places.", 3, [("dx", STEP), ("dy", STEP), ("frames", Number(2, 1, 255, 1, -1))]),
    Rows(0x84B785, "Blackjack_PickWays1", "cards", "The same to the first opponent.", 3, [("dx", STEP), ("dy", STEP), ("frames", Number(2, 1, 255, 1, -1))]),
    Rows(0x84B791, "Blackjack_PickWays2", "cards", "The same to the second opponent.", 3, [("dx", STEP), ("dy", STEP), ("frames", Number(2, 1, 255, 1, -1))]),
    Rows(0x84B79D, "Cards_HandPlaces", "cards", "Where the hands of the opponents lie: column/row of the first card.", 1, Place(), 3),
    Rows(0x84B7D5, "Cards_WindowPlaces", "cards", "Where the window of each player opens, in tiles.", 4, [("x", Number(1, 0, 31)), ("y", Number(1, 0, 31))], names=HANDS),
    Rows(0x84B7DD, "Cards_ResultPlaces", "cards", "Where WIN and LOSE stand, in pixels.", 4, [("x", PIXEL), ("y", PIXEL)], names=HANDS),
    Rows(0x84D8ED, "Bingo_RingWide", "bingo", "The six cells of a block of two rows in the order in which they turn, as steps from its first cell. The first two follow again at the start of Bingo_RingHigh.", 1, CELL, 6),
    Rows(0x84D8F9, "Bingo_RingHigh", "bingo", "The same for a block of three rows, with the first two again.", 1, CELL, 8),
    Rows(0x84D909, "Bingo_BlockCells", "bingo", "First cell of each of the four blocks that can be turned; the board has the cells 0 to 24.", 1, CELL, 4),
    Rows(0x84D911, "Bingo_TurnWide", "bingo", "How the tiles of a block of three columns go round: bytes in the map from its corner, and the way of each step.", 18, SHIFTS),
    Rows(0x84D959, "Bingo_TurnWideBack", "bingo", "The same the other way round.", 18, SHIFTS),
    Rows(0x84D9A1, "Bingo_TurnHigh", "bingo", "The same for a block of two columns.", 18, SHIFTS),
    Rows(0x84D9E9, "Bingo_TurnHighBack", "bingo", "The same the other way round.", 18, SHIFTS),
    Rows(0x84DA31, "Bingo_BlockPlaces", "bingo", "Where the four blocks stand: column/row.", 1, Place(), 4),
    Rows(0x84DA39, "Bingo_BlockMembers", "bingo", "The six cells of each block.", 4, CELL, 6),
    Rows(0x84DA69, "Bingo_NumberTiles", "bingo", "First of the four tiles of each number.", 5, Tile(), 5),
    Light(0x84F19D, "Slot_LineColours", "slots", "The light that makes the reels round, for each line of the screen."),
    Rows(0x84F1F5, "Slot_StartSteps", "slots", "How a reel starts: frames with this speed, in 256ths of a pixel line; 0 0 is the end.", 8, [("frames", WORD), ("speed", WORD)]),
    Reels(0x84F215, "Slot_ReelStrips", "slots", "The reels of the machine that the player stops. They come round after 21 symbols: symbols 3 to 7 (from 0 on) are 24 to 28 again; 0 to 2 are never seen.", 3, FLOWER, 29, ("left", "middle", "right")),
    Rows(0x84F26C, "Slot_SymbolTiles", "slots", "The four sprites of each symbol.", 10, Tile(), 4, FLOWERS + ("roseFG", "tulipFG", "symbol 24 of each reel")),
    Rows(0x84F2BC, "Slot_LampPlaces", "slots", "The lamps: width in tiles and column/row.", 8, [("width", Number(2, 1, 32)), ("place", Place())], names=["line %d" % i for i in range(1, 6)] + ["left reel", "middle reel", "right reel"]),
    Rows(0x84F2DC, "Slot_CounterTiles", "slots", "Tiles of the digits of the counters.", 1, Tile(), 10),
    Rows(0x84F2F0, "Slot_BigOdds", "slots", "For each mood 0 to 5: one game in how many aims at three sevens.", 1, Number(2, 1, 255), 6),
    Rows(0x84F2FC, "Slot_SmallOdds", "slots", "The same for three bars.", 1, Number(2, 1, 255), 6),
    Codes(0x84F308, "Slot_Codes", "slots", "The codes of the help pages. The first four set a mood (Slot_CodeEffects), the fifth shows what the machine aims at.", 5, 114),
    Rows(0x84F37A, "Slot_CodeEffects", "slots", "What the first four codes set.", 4, [("flags", WORD), ("mood", Number(2, 0, 5))]),
    Reels(0x84F824, "AutoSlot_ReelStrips", "slots", "The reels of the machine that stops by itself. They come round in the same way.", 6, MARK, 29,
         ["%s, %s" % (m, r) for m in MACHINES for r in ("left", "middle", "right")]),
    Rows(0x84F8D2, "AutoSlot_SymbolTiles", "slots", "The four sprites of each symbol; 7 and 8 are never shown.", 10, Tile(), 4, tuple(MARK.names) + ("", "", "symbol 24 of each reel")),
]
HEADS = {"cards": "Blackjack and poker", "bingo": "Bingo", "slots": "The slot machines"}


def write_tables(tables, top):
    out = {f: ["; %s (docs/formats/casino.md)" % h] for f, h in HEADS.items()}
    for x in TABLES:
        out[x.file] += ["", "; " + x.note] + x.show(tables[x.name])
    for f, text in out.items():
        write(os.path.join(top, f + ".txt"), text)
    rows = ["; Wins that are numbers in the code (docs/formats/casino.md). A changed one goes into a game built with --mod by `cli.py wins`."]
    write(os.path.join(top, "wins.txt"), rows + ["%s %d  ; %s" % (w.name, w.value, w.note) for w in WINS])


def read_tables(top):
    try:
        out = {}
        for f in HEADS:
            path, got = os.path.join(top, f + ".txt"), {x.name: [] for x in TABLES if x.file == f}
            for where, w in lines(path):
                if w[0] not in got:
                    raise TextError("%s: there is no table %s; this file has %s" % (where, w[0], " ".join(got)))
                if len(w) < 2:
                    raise TextError("%s: %s needs a row" % (where, w[0]))
                got[w[0]].append((where, w[1:]))
            out.update({x.name: x.parse(got[x.name]) for x in TABLES if x.file == f})
        read_wins(top)
        return out
    except TextError as e:
        raise MapError(str(e)) from None


# ---- numbers in the code ----------------------------------------------------------------------------------------------------------------------------
Win = collections.namedtuple("Win", "at name value high note")
WINS = (
    Win(0x84F5F5, "AUTOSLOT_WIN_SEVENS", 1000, 4000, "the machine that stops by itself: three sevens on a line, times the coins for a line"),
    Win(0x84F620, "AUTOSLOT_WIN_BARS", 300, 4000, "three bars"),
    Win(0x84F632, "AUTOSLOT_WIN_PLAIN", 10, 200, "three orbs; ship, chest, ghost and cherry twice as much each"),
    Win(0x84E4A7, "SLOT_WIN_CHERRY", 2, 1000, "the machine that the player stops, units of ten coins: a cherry in the middle row of the left reel; in another row 2 more"),
    Win(0x84E4FB, "SLOT_WIN_PLAIN", 8, 1000, "three equal flowers or cherries, added to what the cherry gives"),
    Win(0x84E525, "SLOT_WIN_SEVENS", 15, 1000, "three sevens"),
    Win(0x84E56F, "SLOT_WIN_BARS", 15, 1000, "three bars"),
    Win(0x84E461, "SLOT_WIN_BONUS", 15, 1000, "a won game of the small bonus"),
    Win(0x84E54C, "SLOT_BIG_GAMES", 30, 99, "games of the big bonus"),
    Win(0x84E546, "SLOT_BIG_BONUSES", 3, 99, "small bonuses in it"),
    Win(0x84E584, "SLOT_SMALL_GAMES", 6, 99, "games of a small bonus"),
)
OPCODES = (0xA9, 0x69)              # lda #, adc #


def read_wins(top):
    """{name: value} of wins.txt."""
    known, out = {w.name: w for w in WINS}, {}
    for where, w in lines(os.path.join(top, "wins.txt")):
        if w[0] not in known or len(w) != 2:
            raise TextError("%s: want one of %s and a number" % (where, " ".join(known)))
        if w[0] in out:
            raise TextError("%s: %s is given twice" % (where, w[0]))
        out[w[0]] = number(w[1], 1, known[w[0]].high, where, w[0])
    missing = [n for n in known if n not in out]
    if missing:
        raise TextError("wins.txt: %s is missing" % " ".join(missing))
    return out


def put_wins(rom, built, offset, values):
    """Writes the values into the image `built` of a changed game. offset(address): place in the image. -> [(name, old, new)]."""
    out = []
    for w in WINS:
        a = offset(w.at)
        near = slice(a - 6, a + 1)
        if built[near] != rom[near] or built[a] not in OPCODES or built[a + 3:a + 6] != rom[a + 3:a + 6]:
            raise MapError("the code of %s is not at its old place in this game; wins can only be changed where bank 84 has not moved" % w.name)
        old = built[a + 1] | built[a + 2] << 8
        if old != values[w.name]:
            built[a + 1:a + 3] = values[w.name].to_bytes(2, "little")
            out.append((w.name, old, values[w.name]))
    return out
