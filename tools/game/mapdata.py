"""The record of a map: its exits, places and people, as far as the job lists need them.

    python tools/game/mapdata.py show 04           the tables of one map
    python tools/game/mapdata.py entries           for each map the squares where exits of other maps and commands of scripts put the party
    python tools/game/mapdata.py check             reads all records

CF:FCBC has a 3-byte address for each of the 242 maps. 83:B5F7 copies the record to 7E:F000, its first word is its size - 1. The words from +2 on give the tables, from the start of
the record; each table ends with FF. The ones read here:

    +$06  exits, 9 bytes: number, the squares x1, y1 to x2, y2 (the last ones not), way in, x, y, map there (FF: the same)
    +$0E  places, 3 bytes: number, x, y
    +$10  people and things, 8 bytes: number, x, y, the squares x1, y1 to x2, y2 they walk in, 0
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POINTERS, MAPS = 0xCFFCBC, 0xF2
SAME = 0xFF


def offset(a):
    return (a >> 16 & 0x7F) << 15 | a & 0x7FFF


class MapData:
    def __init__(self, rom, n):
        p = offset(POINTERS) + 3 * n
        at = offset(int.from_bytes(rom[p:p + 3], "little"))
        self.n, self.data = n, rom[at:at + (rom[at] | rom[at + 1] << 8) + 1]

    def table(self, at, size):
        a, out = self.data[at] | self.data[at + 1] << 8, []
        while self.data[a] != 0xFF:
            out.append(tuple(self.data[a:a + size]))
            a += size
        return out

    exits = property(lambda s: s.table(0x06, 9))
    places = property(lambda s: s.table(0x0E, 3))
    people = property(lambda s: s.table(0x10, 8))


def entries(rom):
    """{map: [(x, y, map it is entered from)]}, each square once"""
    out = {}
    for n in range(MAPS):
        for e in MapData(rom, n).exits:
            to = n if e[8] == SAME else e[8]
            seen = out.setdefault(to, [])
            if (e[6], e[7]) not in [s[:2] for s in seen]:
                seen.append((e[6], e[7], n))
    return out


def main():
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        rom = f.read()
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "show" and len(sys.argv) == 3:
        m = MapData(rom, int(sys.argv[2], 16))
        for name in ("exits", "places", "people"):
            print(name)
            for r in getattr(m, name):
                print("   " + " ".join("%02X" % v for v in r))
    elif what == "entries":
        ent = entries(rom)
        for n in range(MAPS):
            print("%02X  %s" % (n, "  ".join("%02X,%02X<%02X" % e for e in ent.get(n, [])) or "-"))
    elif what == "check":
        ms = [MapData(rom, n) for n in range(MAPS)]
        print("%d maps, %d bytes; %d exits, %d places, %d people" % (len(ms), sum(len(m.data) for m in ms), *(sum(len(getattr(m, k)) for m in ms) for k in
                                                                                                             ("exits", "places", "people"))))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
