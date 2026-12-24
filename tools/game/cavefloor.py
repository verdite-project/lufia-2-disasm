"""Floors of the Ancient Cave, reckoned as 83:9013 does it, and compared with floors that the game has built (docs/cave.md).

    python tools/game/cavefloor.py compare [--floors 40] [--jobs 4] [--build-dir build/cave] [--rom X.sfc]
        lets the emulator build that many floors, each with other random numbers, and reckons each of them from the random numbers the game had
    python tools/game/cavefloor.py show FLOOR [--seed N]
        one floor as text: rooms, ways, stairs, chests, enemies

The game's numbers come from 80:82C7: 55 bytes at 7E:0521, of which it takes one after the other and mixes them all when they are used up. The
floor needs them, its number, three cells of what the cave remembers, the story flags and the spells of the party, and nothing else.
"""
import argparse
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "formats")]

import packing                          # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402

ROOT = profile.current().root
RANDOM, RANDOM_AT, RANDOM_SIZE = 0x0521, 0x0559, 55
FLOOR, KEY_GIVEN, IRIS_GIVEN = 0x1E696, 0x1E75B, 0x1E75E
STORY_FLAGS, PARTY, HEROES, HERO, SPELLS, SPELL_COUNT = 0x077E, 0x0A7B, 0x0BAD, 0xBE, 0x96, 36
WIDTH, HEIGHT = 96, 84                  # squares of a floor
ROOMS, PATTERNS, CELLS, UPPER = 0xEA00, 0xEB00, 0x000A, 0x3F0E         # in bank 7F
ENEMY_X, ENEMY_Y, WAYS, ENEMIES = 0xE6B1, 0xE6D1, 0xE6F1, 0xE731
CHESTS, CHEST_X, CHEST_Y, CONTENTS = 0xE734, 0xE736, 0xE73E, 0xE746
ENEMY_KIND = 0xF966
BUILD, DONE = 0x839013, 0x83999C        # the start of the work; the floor stands, the map is made ready
LAST_FLOOR = 98                         # floor 99 is a map of its own


class Random:
    """80:82C7. state: the 55 bytes, at: the last one taken."""

    def __init__(self, state, at):
        self.state, self.at, self.taken = list(state), at, 0

    def next(self):
        self.taken += 1
        self.at = (self.at + 1) & 0xFF
        if self.at >= RANDOM_SIZE:
            for i in range(RANDOM_SIZE):
                self.state[i] ^= self.state[i + 31 if i < 24 else i - 24]
            self.at = 0
        return self.state[self.at]

    def below(self, n):
        """83:9E1B: 0 to n - 1. The multiplier takes n with a sign."""
        return (self.next() * (n - 256 if n > 127 else n) >> 8) & 0xFF

    def middle(self, n):
        """83:9DE4: the mean of two of them."""
        a = self.below(n)
        return (self.below(n) + a & 0xFF) >> 1


class Tables:
    """What the ROM has for the cave."""

    def __init__(self, rom):
        self.rom = rom
        self.items = [self.word(0x96CF69 + 2 * i) + 0x96CF69 for i in range(0x3A4 // 2)]
        self.blocks = packing.Archive(rom)

    def byte(self, a):
        return self.rom[to_off(a)]

    def word(self, a):
        return self.byte(a) | self.byte(a + 1) << 8


def cell_corner(c):
    """83:9B48: upper left square of a cell of the 16 x 16 cells: 6 squares each, the first row of cells lies above the map."""
    return 6 * (c & 15), 6 * ((c >> 4) - 1) & 0xFF


class Floor:
    """The work of 83:9013, step by step. bank: the cells of bank $7F that it writes."""

    def __init__(self, tables, number, numbers, key_given=0, iris_given=0, flags=b"\0" * 32, spells=()):
        self.t, self.number, self.r = tables, number, numbers
        self.key_given, self.iris_given, self.flags, self.spells = key_given, iris_given, flags, set(spells)
        self.bank = bytearray(0x10000)
        self.enemy_width = {}
        self.tileset = tables.byte(0x839F4F + (number - 1) // 10)
        self.fill_chests()
        self.make_rooms()
        self.make_ways()
        self.place_things()
        self.choose_patterns()
        self.lay_patterns()
        self.colour_rooms()
        self.vary()
        self.mark_things()

    def word(self, a):
        return self.bank[a & 0xFFFF] | self.bank[a + 1 & 0xFFFF] << 8

    def put(self, a, v):
        self.bank[a & 0xFFFF], self.bank[a + 1 & 0xFFFF] = v & 0xFF, v >> 8 & 0xFF

    # ---- chests: 83:9058-91DF
    def fill_chests(self):
        t, r, n = self.t, self.r, self.number
        limit = 0xFFFF if n >= 60 else 1000 * (n + 1)
        lists = [[], []]                                        # those that count as made of iron, and the others: bit 0 of byte 7
        for i, a in enumerate(t.items):
            if t.byte(a) & 0x22 != 0x02 or t.byte(a + 1) & 0x20 or t.word(a + 5) >= limit:
                continue
            lists[0 if t.byte(a + 7) & 1 else 1].append(i)
        self.lists = lists
        y = 0
        chest = 0
        self.iris = 0
        if r.next() < 5:
            k = r.below(9)
            taken = self.iris_given >> k & 1
            if not taken:
                self.iris_given |= 1 << k
                flag = 0xC8 + k
                if not self.flags[flag >> 3] >> (flag & 7) & 1:
                    self.put(CONTENTS, t.word(0x91FFCA + 2 * k) | 0x200)
                    self.iris, chest = 0x80, 1
        if not chest and not self.key_given & 0x80:
            self.key_given = 0
            if n >= 21 and r.below(60) < n:
                self.put(CONTENTS, 0x22D)
                self.key_given, chest = 1, 1
        for y in range(2 * chest, 16, 2):
            self.put(CONTENTS + y, self.chest_content(r.next()))

    def chest_content(self, v):
        t, r = self.t, self.r
        if v >= 0x81:
            which = self.lists[0 if v >= 0xAE else 1]
            return which[r.below(len(which) & 0x7F)]
        if v >= 0x63:
            spell = r.below(35)
            if spell not in self.spells:
                return 0x8000 | spell
        elif v >= 0x5E:
            return t.word(0x94EEA0 + 2 * r.below(41)) | 0x4000
        elif v < 0x24:
            return t.word(0x94F13D + 2 * r.below(31))
        return t.word(0x91FFDC + 2 * r.middle(9))

    # ---- rooms: 83:91E7-9273
    def make_rooms(self):
        r, b = self.r, self.bank
        for i in range(0x100):
            b[PATTERNS + i] = 0x1C
        column, row, room = 1, 4, 0
        while True:
            y = row + r.below(3) - 1
            w = r.middle(4) + 1
            fits = w + column < 9
            if fits:
                h = r.middle(4) + 1
                fits = h + y < 15
            if fits:
                if w + h < 3:
                    w += 1
                room += 1
                if room >= 8:
                    break
                for cy in range(y, y + h):
                    for cx in range(column, column + w):
                        a = ROOMS + (cy << 4 & 0xFF | cx)
                        b[a] = b[a] or room
            column += w
            if column >= 9:
                column = 1
                row += r.middle(4) + 2
                if row >= 15:
                    break
        for room in range(8, 0, -1):
            self.keep_one_part(room)

    def at(self, x):
        return self.bank[ROOMS + x & 0xFFFF]

    def set(self, x, v):
        self.bank[ROOMS + x & 0xFFFF] = v & 0xFF

    def keep_one_part(self, room):
        """83:9BDD: of the cells of a room only those stay that hang together with the last one."""
        x = next((x for x in range(0xFF, 0x0F, -1) if self.at(x) == room), None)
        if x is None:
            return
        first, todo, count = x, [x], 0
        while todo:
            x = todo[-1]
            v = self.at(x)
            if v & 0x80:
                todo.pop()
                continue
            todo.pop()
            for d in (-16, 16, 1, -1):
                n = self.at(x + d)
                if n and not n & 0x80 and n == v:
                    todo.append(x + d & 0xFF)
            count += 1
            self.set(x, v | 0x80)
        if count == 1:                                          # a room of one cell goes over to a neighbour
            self.set(first, self.at(first + 1) or self.at(first - 1) or self.at(first - 16) or self.at(first + 16))
            return
        for x in range(0xFF, 0x0F, -1):
            v = self.at(x)
            if not v & 0x80:
                if v != room:
                    continue
                v = self.at(x - 1) or self.at(x - 16)            # what was cut off falls to the room on its left or above it, or away
            self.set(x, v & 0x7F)

    def clear_marks(self):
        for x in range(0x100):
            self.set(x, self.at(x) & 0x3F)

    def count_cells(self):
        self.cells = sum(1 for x in range(0x100) if self.at(x)) & 0xFF

    def random_cell(self):
        """83:9D11: a cell of a room that has no mark, or None."""
        left = self.r.below(self.cells) + 1
        for _try in (0, 1):
            for x in range(0xF0, -1, -1):
                v = self.at(x)
                if v and not v & 0x80:
                    left -= 1
                    if not left & 0xFF:
                        return x
        return None

    def walk(self, start):
        """83:9B62: marks everything that can be reached and notes the cells on whose lower or upper edge one room meets another."""
        self.ways, todo = [], [start]
        while todo:
            x = todo.pop()
            v = self.at(x)
            if v & 0x80:
                continue
            for d in (-16, 16):
                n = self.at(x + d)
                if n and not n & 0x80:
                    if n != v:
                        self.ways.append(x - 16 & 0xFF if d < 0 else x)
                    todo.append(x + d & 0xFF)
            for d in (1, -1):
                n = self.at(x + d)
                if n == v and not n & 0x80:
                    todo.append(x + d & 0xFF)
            self.set(x, self.at(x) | 0x80)

    # ---- ways: 83:9273-9405
    def make_ways(self):
        r = self.r
        self.count_cells()
        start = self.random_cell() or 0
        self.walk(start)
        for x in range(0xFF, 0x0F, -1):
            self.join(x)
        self.clear_marks()
        self.walk(start)
        for x in range(0xFF, 0x0F, -1):
            v = self.at(x)
            self.set(x, v & 0x3F if v & 0x80 else 0)
        ways = self.ways
        for i, c in enumerate(ways):                            # of several ways between the same two rooms one stays
            if not c:
                continue
            pair = self.at(c), self.at(c + 16)
            same = [c] + [d for d in ways[i + 1:] if (self.at(d), self.at(d + 16)) == pair]
            if len(same) == 1:
                continue
            same[r.below(len(same))] = 0xFF
            for k, d in enumerate(ways):
                if d in same:
                    ways[k] = 0

    def join(self, x):
        """83:9284: a cell that nobody can reach is joined to a room that one can reach, by a bridge or as a part of it."""
        v = self.at(x)
        if not v or v & 0xC0:
            return
        if not self.at(x + 1):
            if self.at(x - 15) or self.at(x + 17):
                self.set(x + 1, v | 0x40)
            return
        if not self.at(x - 1):
            if self.at(x - 17) or self.at(x + 15):
                self.set(x - 1, v | 0x40)
            return
        for d, stop in ((16, x & 0xF0 >= 0xE0), (-16, x & 0xF0 < 0x30)):
            if self.at(x + d):
                continue
            if stop:
                return
            for side in (1, -1):
                n = self.at(x + side)
                if n & 0x80:
                    corner = self.at(x + d + side)
                    if not corner:
                        self.set(x + d + side, n | 0x40)
                        self.set(x + d, n | 0x40)
                    elif corner & 0x80:
                        self.set(x + d, corner)
                    return
            return

    # ---- where things are: 83:9405-959D
    def place_things(self):
        r, b = self.r, self.bank
        for i, c in enumerate(self.ways):
            b[WAYS + i] = c
        b[WAYS + len(self.ways)] = 0xFF
        self.count_cells()
        x, y = cell_corner(self.random_cell() or 0)
        self.arrival = x + 2, y + 3
        for c in self.ways:
            if c == 0xFF:
                break
            if c:
                self.set(c, self.at(c) | 0x80)
                self.set(c + 16, self.at(c + 16) | 0x80)
        c = self.random_cell()
        if c is None:
            self.clear_marks()
            c = self.random_cell() or 0
        x, y = cell_corner(c)
        self.stairs = x + 2, y + 3
        self.heal = None
        if r.next() < 0x10:
            c = self.random_cell()
            if c is not None:
                x, y = cell_corner(c)
                self.heal = x + 3, y + 3
        self.clear_marks()
        self.enemies = self.chests = 0
        self.lair = None
        if r.next() < 0x10:
            for c in range(0x10, 0xC0):
                if self.square_of_four(c) and r.next() < 0x80:
                    self.lair = c
                    x, y = cell_corner(c)
                    for _i in range(13):
                        ex = r.below(8) + x + 1
                        ey = r.below(8) + y + 3
                        if not self.is_taken(ex, ey):
                            self.add_enemy(ex, ey)
                    for _i in range(8):
                        self.add_chest(c)
                    break
            self.clear_marks()
        for _i in range(r.below(4) + 4):
            dx, dy = r.below(2), r.below(2)
            c = self.random_cell()
            if c is None:
                continue
            x, y = cell_corner(c)
            x, y = x + dx + 1, y + dy + 3
            if not self.is_taken(x, y):
                self.add_enemy(x, y)
        for c in range(0x10, 0xF0):
            if not self.square_of_four(c) or self.at(c) & 0x80:
                continue
            for d in (0, 1, 16, 17):
                self.set(c + d, self.at(c) | 0x80)
            if self.add_chest(c) and self.chests >= 8:
                break
        self.clear_marks()

    def square_of_four(self, c):
        v = self.at(c)
        return v and v == self.at(c + 1) == self.at(c + 16) == self.at(c + 17)

    def is_taken(self, x, y):
        """83:99D3: near the arrival, or an enemy is there."""
        ax, ay = self.arrival
        if ax - 2 < x <= ax + 2 and ay - 1 < y <= ay + 2:
            return True
        for i in range(max(self.enemies, 1)):
            ex, ey = self.bank[ENEMY_X + i], self.bank[ENEMY_Y + i]
            wide = self.enemy_width.get(i, 0)                   # as the game does it: one more than the shape, not than the place
            if ey == y and (ex == x or wide & 1 and wide + 1 == x):
                return True
        return False

    def add_enemy(self, x, y):
        if self.enemies >= 20:
            return
        t, b, i = self.t, self.bank, self.enemies
        kind = t.byte(0x94D95C + (self.r.below(6) + 2 * (self.number - 1) & 0xFF))
        b[ENEMY_X + i], b[ENEMY_Y + i], b[ENEMY_KIND + i] = x, y, kind
        look = t.byte(0x94DDF6 + kind)
        self.enemy_width[i] = t.byte(0xCF0000 | t.word(0xCFF000 + 2 * look)) & 3
        self.enemies += 1
        b[ENEMIES] = self.enemies

    def add_chest(self, c):
        """83:9ABC: at a random square of four cells. False: no room for it."""
        if self.chests >= 8:
            return False
        dx = self.r.below(7) + 2
        dy = self.r.below(6) + 4
        x, y = cell_corner(c)
        x, y = x + dx, y + dy
        if self.is_taken(x, y) or (x, y) == self.stairs:
            return False
        b = self.bank
        places = {(b[CHEST_X + i], b[CHEST_Y + i]) for i in range(self.chests)}
        if places & {(x, y), (x - 1, y), (x + 2, y), (x, y - 1), (x, y + 2)}:          # it looks two squares to the right and down, not one
            return False
        b[CHEST_X + self.chests], b[CHEST_Y + self.chests] = x, y
        self.chests += 1
        b[CHESTS] = self.chests
        return True

    # ---- the map: 83:959D-999C
    def choose_patterns(self):
        """83:95A7: the pattern of a cell by which of the eight cells round it are of its room. (The code behind it that should take away corners
        without their sides does nothing: it clears the bits of a 0.)"""
        for x in range(0x10, 0xF0):
            v = self.at(x)
            if not v:
                continue
            near = 0
            for d in (17, 1, -15, 16, -16, 15, -1, -17):
                near = near << 1 | (self.at(x + d) == v)
            self.bank[PATTERNS + x] = self.t.byte(0x93D59B + near)
        for i in range(6):                                      # patterns of the arrival, the chests and so on, where nobody comes
            self.bank[PATTERNS + 0x10 + 16 * i] = 0x33 + i

    def cell(self, x, y):
        return CELLS + 2 * (WIDTH * y + x)

    def lay_patterns(self):
        t, b = self.t, self.bank
        self.source = bytes(t.blocks.block(t.word(0x839F59 + 2 * self.tileset)))
        b[0:10] = bytes(t.byte(0x839F3F + i) for i in range(10))
        b[0x3F0A:0x3F0E] = bytes(t.byte(0x839F45 + i) for i in range(4))
        for c in range(0x10, 0xF0):
            if b[PATTERNS + c] != 0x1C:
                self.lay(b[PATTERNS + c], *cell_corner(c))
        for c in self.ways:
            if c == 0xFF:
                break
            if c:
                x, y = cell_corner(c)
                self.lay(0x39, x + 1, y + 4)

    def lay(self, pattern, x, y):
        """83:9D88: copies a pattern in both layers, but not its empty cells."""
        at = 0x93D69B + 4 * pattern
        source, width, height = self.t.word(at), self.t.byte(at + 2), self.t.byte(at + 3)
        for row in range(height):
            for i in range(width):
                p, q = source + 96 * row + 2 * i, self.cell(x + i, y + row)
                for there, here in ((0x0A, 0), (0xFCE, UPPER - CELLS)):
                    v = self.source[there + p] | self.source[there + p + 1] << 8
                    if v:
                        self.put(q + here, v)

    def rows(self, table, size):
        """The rows of a table in the record of the tileset: {number: bytes}."""
        record = self.record()
        a, out = record + self.t.word(record + table), {}
        while self.t.byte(a) != 0xFF:
            out.setdefault(self.t.byte(a), bytes(self.t.byte(a + i) for i in range(size)))
            a += size
        return out

    def record(self):
        return self.t.word(0x839F73 + 3 * self.tileset) | self.t.byte(0x839F75 + 3 * self.tileset) << 16

    def source_cell(self, x, y):
        return 2 * (48 * y + x)

    def source_word(self, a):
        a -= 0x4000
        return self.source[a] | self.source[a + 1] << 8 if a + 1 < len(self.source) else 0

    def colour_rooms(self):
        """83:96F5: four cells of the floor have another look in each of four sorts of rooms, by the lowest two bits of the number of the room."""
        rows = self.rows(0x0A, 5)
        plain = [self.source_cell(rows[i][1], rows[i][2]) for i in range(4) if i in rows]
        looks = [[self.source_word(0x400A + a + 2 * sort) for sort in range(4)] for a in plain]
        first = [k[0] for k in looks]                           # what the patterns have
        for c in range(0x10, 0xF0):
            sort = self.at(c) & 3
            if not sort:
                continue
            x, y = cell_corner(c)
            for cy in range(y, y + 6):
                for cx in range(x, x + 6):
                    a = self.cell(cx, cy)
                    w = self.word(a)
                    if w & 0x3FF in first:
                        self.put(a, w & 0xFC00 | looks[first.index(w & 0x3FF)][sort])

    def vary(self):
        """83:97E8: some cells are changed for one of their variants, which may be two squares high."""
        r, table = self.r, self.rows(0x04, 10)
        kinds = []
        for i in range(3, 8):
            row = table.get(i)
            if row is None:
                kinds.append((0xFFFF, 0, 0, []))
                continue
            a = self.source_cell(row[2], row[3])
            count, high = row[8], row[9] - 1 & 0xFF
            looks = [[self.source_word(base + a + 2 * k) for base in (0x400A, 0x406A, 0x4FCE, 0x502E)] for k in range(count)]
            kinds.append((looks[0][0], count, high, looks))
        up = UPPER - CELLS
        for c in range(0x10, 0xF0):
            if not self.at(c):
                continue
            x, y = cell_corner(c)
            for cy in range(y, y + 6):
                rest = 0                                        # the upper half of A, which the random number does not touch
                for cx in range(x, x + 6):
                    v = r.next() | rest
                    if v >= 0x30:
                        continue
                    a = self.cell(cx, cy)
                    v = self.word(a + up) & 0x3FF
                    rest = v & 0xFF00
                    if v:
                        continue
                    kind = next((k for k in kinds if k[0] == self.word(a) & 0x3FF), None)
                    if kind is None:
                        continue
                    _first, count, high, looks = kind
                    look = looks[r.below(count)]
                    self.put(a, self.word(a) & 0xFC00 | look[0])
                    self.put(a + up, self.word(a + up) & 0xFC00 | look[2])
                    if high:
                        below = a + 2 * WIDTH
                        self.put(below, self.word(below) & 0xFC00 | look[1])
                        self.put(below + up, self.word(below + up) & 0xFC00 | look[3])
                        rest = self.word(below + up) & 0xFF00

    def mark_things(self):
        def upper(x, y, v):
            a = self.cell(x, y) + UPPER - CELLS
            self.put(a, self.word(a) & 0xFC00 | v & 0x3FF)
        upper(*self.arrival, 0)
        if self.heal:
            upper(*self.heal, self.word(0x4390))
        upper(*self.stairs, self.word(0x4458))
        for i in range(self.chests):
            upper(self.bank[CHEST_X + i], self.bank[CHEST_Y + i], self.word(0x4754 if self.word(CONTENTS + 2 * i) & 0x4000 else 0x474E))


def of_memory(tables, wram):
    """The floor that the game is going to build with this work RAM."""
    spells = set()
    for h in wram[PARTY:PARTY + 4]:
        if h != 0xFF:
            a = HEROES + HERO * h + SPELLS
            spells.update(wram[a:a + SPELL_COUNT])
    return Floor(tables, wram[FLOOR], Random(wram[RANDOM:RANDOM + RANDOM_SIZE], wram[RANDOM_AT]), wram[KEY_GIVEN], wram[IRIS_GIVEN] | wram[IRIS_GIVEN + 1] << 8,
                 wram[STORY_FLAGS:STORY_FLAGS + 32], spells)


# ---- the game

LUA = """
local mem = emu.memType.snesWorkRam
local function keep(path)
  local t = {}
  for i = 0, 0x1FFFF do t[#t + 1] = string.char(emu.read(i, mem)) end
  local f = assert(io.open(path, "wb"))
  f:write(table.concat(t))
  f:close()
end
emu.addMemoryCallback(function() keep(PATH .. ".in") end, emu.callbackType.exec, %d)
emu.addMemoryCallback(function() keep(PATH .. ".out") end, emu.callbackType.exec, %d)
"""


def play(job):
    """Lets the game build floors; one emulator for each part of the list. Returns the numbers of those that were built."""
    folder, rom, addresses, state, list_, k = job
    from snesdis.emu import jobs, mesen
    m = mesen.Mesen(os.path.join(folder, "home_%d" % k))
    m.load(rom)
    done = []
    for i, floor, seed in list_:
        path = os.path.join(folder, "floor_%03d" % i).replace("\\", "/")
        for end in (".in", ".out"):
            if os.path.exists(path + end):
                os.remove(path + end)
        sid = m.load_script("floor", "PATH = %r\n" % path + LUA % addresses)
        r = random.Random(seed)
        numbers = bytes(r.randrange(256) for _ in range(RANDOM_SIZE))
        poke = {"%06X" % (0x7E0000 + FLOOR): "%02X" % floor, "%06X" % (0x7E0000 + RANDOM): numbers.hex()}
        jobs.run_job(m, {"id": "floor", "state": state, "action": {"poke": poke, "warp": "F0", "at": [8, 20]}, "frames": 200},
                     on_frame_extra=lambda _m, _f, _w: os.path.exists(path + ".out") and None)
        m.remove_script(sid)
        if os.path.exists(path + ".in") and os.path.exists(path + ".out"):
            done.append((i, floor, path))
    m.close()
    return done


def compare(tables, path):
    """[(what, how many agree, how many there are)]"""
    with open(path + ".in", "rb") as f:
        before = f.read()
    with open(path + ".out", "rb") as f:
        after = f.read()[0x10000:]
    floor, out = of_memory(tables, before), []
    mine = floor.bank

    def same(what, a, n, size=1):
        out.append((what, sum(mine[a + i:a + i + size] == after[a + i:a + i + size] for i in range(0, n * size, size)), n))
    same("squares", CELLS, WIDTH * HEIGHT, 2)
    same("squares of the upper layer", UPPER, WIDTH * HEIGHT, 2)
    same("cells of rooms", ROOMS, 256)
    same("ways", WAYS, len(floor.ways) + 1)
    places = [(CHESTS, floor.chests), (CHEST_X, None), (CHEST_Y, None)]
    same("chests", places[0][0], 1)
    same("places of chests", CHEST_X, floor.chests)
    same("places of chests", CHEST_Y, floor.chests)
    same("things in chests", CONTENTS, 8, 2)
    same("enemies", ENEMIES, 1)
    same("places of enemies", ENEMY_X, floor.enemies)
    same("places of enemies", ENEMY_Y, floor.enemies)
    same("kinds of enemies", ENEMY_KIND, floor.enemies)
    points = floor.arrival + floor.stairs + (floor.heal or (0xFF, 0xFF))
    out.append(("arrival, stairs, healing", sum(after[0xE6A9 + i] == v for i, v in enumerate(points)), 6))
    end = floor.r
    out.append(("random numbers taken", int(after_random(path) == (end.state, end.at)), 1))
    return floor, out


def after_random(path):
    with open(path + ".out", "rb") as f:
        w = f.read(0x10000)
    return list(w[RANDOM:RANDOM + RANDOM_SIZE]), w[RANDOM_AT]


def show(floor):
    b, rows = floor.bank, []
    for r in range(1, 15):
        rows.append(" ".join("%2s" % (floor.at(16 * r + c) or ".") for c in range(16)))
    rows += ["", "arrival %d,%d  stairs %d,%d%s%s" % (floor.arrival + floor.stairs + ("  healing %d,%d" % floor.heal if floor.heal else "", "  lair" if floor.lair else ""))]
    for i in range(floor.chests):
        v = floor.word(CONTENTS + 2 * i)
        rows.append("chest %d at %d,%d: %s $%03X%s" % (i, b[CHEST_X + i], b[CHEST_Y + i], "spell" if v & 0x8000 else "item", v & 0x1FF, " (may leave the cave)" if v & 0x4000 else ""))
    rows += ["enemy %d at %d,%d: monster $%02X" % (i, b[ENEMY_X + i], b[ENEMY_Y + i], b[ENEMY_KIND + i]) for i in range(floor.enemies)]
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("compare", "show"))
    ap.add_argument("floor", nargs="?", type=int)
    ap.add_argument("--floors", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--rom", default=profile.current().rom_path)
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "cave"))
    a = ap.parse_args()
    if a.command == "show":
        if not a.floor or not 1 <= a.floor <= LAST_FLOOR:
            raise SystemExit("error: a floor from 1 to %d" % LAST_FLOOR)
        with open(a.rom, "rb") as f:
            tables = Tables(f.read())
        r = random.Random(a.seed)
        print("\n".join(show(Floor(tables, a.floor, Random([r.randrange(256) for _ in range(RANDOM_SIZE)], 0)))))
        return 0
    from concurrent.futures import ProcessPoolExecutor
    from snesdis.emu import jobs as emujobs
    folder, rom = os.path.abspath(a.build_dir), os.path.abspath(a.rom)
    os.makedirs(folder, exist_ok=True)
    state = os.path.join(ROOT, "build", "cmp", "states", "base", "party.mss")
    if not os.path.isfile(state):
        raise SystemExit("error: %s is missing: python tools/emu/mkstate.py --rom %s --states %s" % (state, a.rom, os.path.dirname(state)))
    emujobs.use_rom(rom)
    r = random.Random(a.seed)
    list_ = [(i, 1 + i * (LAST_FLOOR - 1) // max(a.floors - 1, 1), r.randrange(1 << 30)) for i in range(a.floors)]
    with ProcessPoolExecutor(a.jobs) as pool:
        built = sorted(x for part in pool.map(play, [(folder, rom, (BUILD, DONE), state, list_[k::a.jobs], k) for k in range(a.jobs)]) for x in part)
    with open(rom, "rb") as f:
        tables = Tables(f.read())
    total, bad = {}, 0
    for i, number, path in built:
        floor, result = compare(tables, path)
        wrong = ["%s %d of %d" % (what, ok, n) for what, ok, n in result if ok != n]
        bad += bool(wrong)
        print("floor %2d: %3d squares of ground, %2d rooms, %d chests, %2d enemies%s%s: %s" % (
            number, sum(1 for x in range(0, 2 * WIDTH * HEIGHT, 2) if floor.word(CELLS + x)), len({floor.at(x) for x in range(256)} - {0}), floor.chests, floor.enemies,
            ", lair" if floor.lair else "", ", healing" if floor.heal else "", "DIFFERENT: " + "; ".join(wrong) if wrong else "all agree"))
        for what, ok, n in result:
            have = total.setdefault(what, [0, 0])
            have[0] += ok
            have[1] += n
    print("%d floors built by the game, %d reckoned alike" % (len(built), len(built) - bad))
    for what, (ok, n) in total.items():
        print("  %-28s %7d of %7d agree" % (what, ok, n))
    return int(bool(bad) or len(built) < a.floors)


if __name__ == "__main__":
    sys.exit(main())
