"""The event scripts of the maps, read as far as the jobs of tools/emu/joblists need them.

    python tools/game/events.py entries                 every script of every map: table, number, address, commands
    python tools/game/events.py uses 53 [18 ...]        where commands (hexadecimal) stand, and which script leads there
    python tools/game/events.py check                   counts; every script must read without a command that does not exist

The record of a map (8 bytes at 87:8010 + 8 * map) begins with the address of its scripts less 87:8000, bank and address by themselves. Behind the letters PH six words give,
counted from the same place, tables of (number, word) that end with FF: the scripts of table t. Interpreter: 80:9D00, commands: 80:CA14.
A script reads as commands until one of them opens a text; there bytes from $10 on are letters until the command $01 or $00.
"""
import collections
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAPS = 0xF2
RECORDS = 0x878010
KEYS = (1, 3)                       # this one is no script but the list of the doors that need a key (8E:B63B)
TABLES = (1, 2, 3, 4, 5, 6)         # 1 when the map is made ready, 2 story (command $16 names one), 3 persons and things, 4 zones, 5 and 6 see main()
# bytes behind each command, counted in its handler (calls of 80:C0B7 and 80:C0D0); the ones with a form of their own are in Events.step
N0 = "00 01 02 03 08 09 0B 0C 0D 0E 0F 11 19 28 39 3C 3E 3F 40 42 4E 50 51 56 57 5C 5D 61 62 63 64 65 66 67 6B 70 71 72 75 76 78 79 82 84 88 8A 97 A4 A5 A6 AA AD B5 B8 BB BC C5 C7 CC"
N1 = ("04 05 06 07 13 17 18 1A 1B 2B 2C 2D 2E 36 37 38 3B 3D 49 4A 4B 4C 4D 4F 52 53 54 55 58 59 5E 5F 69 6F 74 77 7C 7D 7E 7F 80 81 83 89 92 99 9A 9D 9E A2 A7 A8 AB AE B0 B3 B7 B9 BA BE CB "
      "47")
N2 = "0A 1C 1D 1E 1F 20 21 22 23 24 25 26 27 30 31 32 33 34 3A 43 48 60 68 73 7A 7B 85 86 87 91 98 A1 A3 A9 AC AF B1 B2 B6 BD C1 C4 C6"
N3 = "15 16 29 2A 2F 35 44 45 46 5A 6A 6C 8B 8C 8E 8F 90 93 94 95 96 9C 9F B4 BF C0 CA"
LENGTH = {int(c, 16): n for n, s in ((0, N0), (1, N1), (2, N2), (3, N3), (5, "9B"), (6, "8D A0 C2 C3"), (7, "C8 C9")) for c in s.split()}
LAST = 0xCC
OPEN_TEXT = {0x08, 0x10, 0x13, 0x61, 0x62, 0x63, 0x64, 0x65, 0x66, 0x67, 0x9E}
ENDS = {0x00, 0x42, 0x5E, 0x84, 0xA5, 0xA6, 0xBC}      # nothing is read behind them: end, another map, title


class Events:
    def __init__(self, rom=None):
        with open(rom or os.path.join(ROOT, "baserom.sfc"), "rb") as f:
            self.rom = f.read()

    @staticmethod
    def off(a):
        return (a >> 16 & 0x7F) << 15 | a & 0x7FFF

    @staticmethod
    def add(base, n):
        """base + n, over the ends of the 32 KB banks."""
        v = ((base >> 16) << 15) + (base & 0x7FFF) + n
        return (v >> 15) << 16 | 0x8000 | v & 0x7FFF

    def byte(self, a):
        return self.rom[self.off(a)]

    def word(self, a):
        return self.byte(a) | self.byte(self.add(a, 1)) << 8

    def base(self, m):
        o = self.off(RECORDS) + 8 * m
        return 0x878000 + int.from_bytes(self.rom[o:o + 3], "little")

    def entries(self, m):
        """[(table, number, address)] of map m."""
        b, out = self.base(m), []
        if self.word(b) != 0x4850:                          # "PH"; every map has it
            return []
        for t in TABLES:
            a = self.add(b, self.word(self.add(b, 2 * t)))
            while self.byte(a) != 0xFF:
                n, s = self.byte(a), self.word(self.add(a, 1))
                if (t, n) != KEYS:
                    out.append((t, n, self.add(b, s)))
                a = self.add(a, 3)
        return out

    def step(self, a, text, base):
        """(command or None for a letter, its bytes, [(next address, text)])"""
        c = self.byte(a)

        def rel(n):
            return self.add(base, n)
        if text and c >= 0x10:
            return None, bytes((c,)), [(self.add(a, 1), True)]
        if c > LAST:
            raise ValueError("%06X: no command %02X" % (a, c))
        go, p = [], self.add(a, 1)
        if c in (0x10, 0x12):
            if c == 0x12:
                p = self.add(p, 1)
            n = self.byte(p)
            p = self.add(p, 1)
            go = [(rel(self.word(self.add(p, 2 * i))), False) for i in range(n)]
            p = self.add(p, 2 * n)
        elif c == 0x14:
            while True:
                k = self.byte(p)
                p = self.add(p, 1)
                if k == 0xFF:
                    break
                if k & 0xC0 == 0xC0:
                    p = self.add(p, {0xC0: 4, 0xC8: 3, 0xD0: 3, 0xD8: 3}.get(k & 0xF8, 2))
                elif k & 0x30 in (0x20, 0x30):
                    go.append((rel(self.word(p)), False))
                    p = self.add(p, 2)
                else:
                    p = self.add(p, 2 if k & 0x30 else 1)
        elif c == 0x41:
            p = self.add(p, 3 if self.byte(self.add(p, 1)) != 0xFF and self.byte(p) & 0xF0 == 0x60 else 2)
        elif c == 0x5B:
            p = self.add(p, 1 if self.byte(p) in (3, 6) else 2)
        elif c in (0x6D, 0x6E):
            p = self.add(p, 2)
            while self.byte(p):
                p = self.add(p, 1)
            p = self.add(p, 1)
        else:
            if c in (0x15, 0x6A):
                go = [(rel(self.word(self.add(a, 2))), text)]
            elif c == 0x1C:
                go = [(rel(self.word(p)), text)]
            p = self.add(p, LENGTH[c])
        n = (self.linear(p) - self.linear(a))
        if c not in ENDS and c not in (0x1C, 0x0B):
            go.append((p, c in OPEN_TEXT or text and c != 0x01))
        return c, bytes(self.byte(self.add(a, i)) for i in range(n)), go

    @staticmethod
    def linear(a):
        return (a >> 16) << 15 | a & 0x7FFF

    def walk(self, start, base):
        """{address: (command, bytes)} of all that a script can reach."""
        return {a: (c, b) for a, (c, b, _first) in self.walk_texts(start, base).items()}

    def walk_texts(self, start, base):
        """The same with a third value: the address from which the command can be run by itself. Inside of a text that is the command that opens the text."""
        todo, seen, out = [(start, False, None)], set(), {}
        while todo:
            a, text, first = todo.pop()
            if (a, text) in seen:
                continue
            seen.add((a, text))
            c, b, go = self.step(a, text, base)
            if not text:
                first = a
            if c is not None:
                out[a] = (c, b, first)
            todo += [(*g, first) for g in go]
        return out


def main(argv):
    ev = Events()
    what = argv[0] if argv else "check"
    want = [int(x, 16) for x in argv[1:]]
    count, bad, scripts = collections.Counter(), 0, 0
    for m in range(MAPS):
        for t, n, a in ev.entries(m):
            scripts += 1
            try:
                cs = ev.walk(a, ev.base(m))
            except ValueError as e:
                bad += 1
                print("map %02X table %d number %02X at %06X: %s" % (m, t, n, a, e))
                continue
            count.update(c for c, _ in cs.values())
            if what == "entries":
                print("map %02X  table %d  %02X  %06X  %s" % (m, t, n, a, " ".join("%02X" % c for c, _ in cs.values())))
            elif what == "uses":
                for at, (c, b) in sorted(cs.items()):
                    if c in want:
                        print("map %02X  table %d  %02X  %06X  %s" % (m, t, n, at, b.hex(" ")))
    if what == "check":
        print("%d maps, %d scripts, %d commands of %d kinds; %d scripts do not read" % (MAPS, scripts, sum(count.values()), len(count), bad))
        print("never used: " + " ".join("%02X" % c for c in range(LAST + 1) if c not in count))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
