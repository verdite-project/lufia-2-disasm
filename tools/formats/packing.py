"""The packing of Lufia II and the archive of packed blocks (docs/formats/packing.md).

    python tools/formats/packing.py verify [--jobs N] [--tight]   unpack and pack every block, compare with the ROM
    python tools/formats/packing.py list [NUMBER ...]             number, address, packed and unpacked size, class
    python tools/formats/packing.py unpack NUMBER FILE            write one unpacked block

`unpack` and `pack` are the packing itself, `Archive` the directory with the blocks behind it.
"""
import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# the archive: a directory of 24-bit distances from its own start, then the blocks without gaps, over all bank edges
ARCHIVE = 0xA78000
BLOCKS = 680
ENTRY = 3
# The form of a directory entry, as in a ptrfield line: banks of 32 KB counted from $A7. $27 is the same bank without the bit
# for fast ROM; with $A7 the toolkit takes the lower half of the banks from $C0 on, which only a HiROM has.
FORM = "ptr24 lin=27"

WINDOW = 0x1FFF                 # greatest distance of a copy
NEAR = 0x7FF                    # greatest distance of a copy in two bytes
LONGEST = 66                    # longest copy
LONGEST_NEAR = 17               # longest copy in two bytes
SHORTEST = 3


# What the blocks are; the evidence is in docs/formats/packing.md.
CLASSES = (
    ("song", "0-62"),
    ("whole screen", "63"),
    ("map", "65-304 355-356 361-363"),
    ("metatiles", "305-331 359-360"),
    ("animated tiles", "352-354"),
    ("tiles, 2 bpp", "64 649-650"),
    ("tiles, 4 bpp", "332-351 357-358 364-376 397-401 576-590 592-595 598 601-603 606-607 611 613 615 617 622 624 626 630 632 634 "
                     "636 641-645 653 656-668"),
    ("tile map", "377-396 591 596-597 605 608-610 612 614 616 618-621 623 625 627-629 631 633 635 637-640 646-648 670-679"),
    ("palette", "402"),
    ("picture of a capsule monster", "404-438"),
    ("picture of an enemy", "439-572"),
    ("Mode 7 tiles", "651 654"),
    ("Mode 7 map", "652 655"),
    ("other", "403 573-575 599-600 604 669"),
)


class PackError(Exception):
    pass


def numbers(ranges):
    """"3 5-7" -> [3, 5, 6, 7]"""
    out = []
    for part in ranges.split():
        first, _, last = part.partition("-")
        out += range(int(first), int(last or first) + 1)
    return out


CLASS = {i: name for name, ranges in CLASSES for i in numbers(ranges)}


def unpack(data, at=0):
    """The block at data[at] -> (unpacked bytes, packed length)."""
    size = data[at] | data[at + 1] << 8
    if not size:
        raise PackError("a block of no bytes")
    p = at + 2
    out = bytearray()
    while True:
        flags = data[p]
        p += 1
        for bit in range(7, -1, -1):
            while data[p] < 0x80:           # a byte below $80 stands for itself and takes no flag
                out.append(data[p])
                p += 1
                if len(out) == size:
                    return bytes(out), p - at
            if flags >> bit & 1:
                v = data[p] << 8 | data[p + 1]
                p += 2
                if v & 15:
                    n, back = (v & 15) + 2, 0x1000 - (v >> 4)
                else:
                    n, back = (data[p] & 63) + 3, 0x4000 - ((v >> 4) << 2 | data[p] >> 6)
                    p += 1
                if back > len(out):
                    raise PackError("a copy from before the start of the block, at byte %d" % len(out))
                for _ in range(n):
                    out.append(out[-back])
            else:
                out.append(data[p])
                p += 1
            if len(out) == size:
                return bytes(out), p - at
            if len(out) > size:             # the game tests for equality only and would run on
                raise PackError("a copy runs past the end of the block")


def longest(buf, p, limit, window=WINDOW):
    """The longest copy for buf[p:], at most `limit` bytes, and the nearest one of that length -> (length, distance)."""
    low = max(0, p - window)
    n = SHORTEST
    if limit < n:
        return 0, 0
    q = buf.rfind(buf[p:p + n], low, p + n - 1)
    if q < 0:
        return 0, 0
    while True:
        while n < limit and buf[q + n] == buf[p + n]:
            n += 1
        if n == limit:
            return n, p - q
        farther = buf.rfind(buf[p:p + n + 1], low, q + n)       # one that is longer can only be farther away
        if farther < 0:
            return n, p - q
        q = farther
        n += 1


class Writer:
    """Puts literals and copies together with their flags."""

    def __init__(self, size):
        if not 0 < size <= 0xFFFF:
            raise PackError("a block has 1 to 65535 bytes, not %d" % size)
        self.out = bytearray((size & 0xFF, size >> 8, 0))
        self.flags_at, self.bit = 2, 0x80

    def flags(self):
        if not self.bit:                    # eight flags used up: the next ones, although only literals may follow
            self.flags_at, self.bit = len(self.out), 0x80
            self.out.append(0)

    def literal(self, value):
        self.flags()
        self.out.append(value)
        if value >= 0x80:
            self.bit >>= 1

    def copy(self, n, back):
        self.flags()
        self.out[self.flags_at] |= self.bit
        self.bit >>= 1
        if n <= LONGEST_NEAR and back <= NEAR:
            v = (0x1000 - back) << 4 | n - 2
            self.out += bytes((v >> 8, v & 0xFF))
        else:
            v = 0x4000 - back
            self.out += bytes((v >> 6, v >> 2 << 4 & 0xF0, (v & 3) << 6 | n - 3))


def pack(data):
    """Pack as the game's own packer did: at every place the longest copy, of several the nearest, no looking ahead.

    That packer compared past the end of the file, into zeros, and cut the length afterwards: this decides which of
    several copies the last one is."""
    size = len(data)
    w = Writer(size)
    buf = bytes(data) + bytes(LONGEST)
    p = 0
    while p < size:
        n, back = longest(buf, p, LONGEST) if size - p >= SHORTEST else (0, 0)
        n = min(n, size - p)
        if n:
            w.copy(n, back)
            p += n
        else:
            w.literal(buf[p])
            p += 1
    return bytes(w.out)


def pack_tight(data):
    """The shortest packed form, for changed games that need room: about 3 % less than pack() gives."""
    size = len(data)
    w = Writer(size)
    buf = bytes(data)
    cost = [0] * (size + 1)                 # bits from here to the end
    step = [(1, 0)] * size                  # length and distance; 0: a literal
    for p in range(size - 1, -1, -1):
        best, choice = cost[p + 1] + (9 if buf[p] >= 0x80 else 8), (1, 0)
        n, back = longest(buf, p, min(LONGEST, size - p))
        if n:
            near, near_back = (n, back) if back <= NEAR else longest(buf, p, min(LONGEST_NEAR, size - p), NEAR)
            for bits, most, distance in ((17, min(near, LONGEST_NEAR), near_back), (25, n, back)):
                if most:
                    rest = cost[p + SHORTEST:p + most + 1]
                    least = min(rest)
                    if least + bits < best:
                        best, choice = least + bits, (SHORTEST + rest.index(least), distance)
        cost[p], step[p] = best, choice
    p = 0
    while p < size:
        n, back = step[p]
        if back:
            w.copy(n, back)
        else:
            w.literal(buf[p])
        p += n
    return bytes(w.out)


class Archive:
    """The packed blocks of a ROM image."""

    def __init__(self, rom):
        from snesdis.c816 import to_off
        self.rom = rom
        self.base = to_off(ARCHIVE)
        entry = lambda i: int.from_bytes(rom[self.base + ENTRY * i:self.base + ENTRY * i + ENTRY], "little")
        # one entry more than there are blocks: the end of the last one
        self.starts = [self.base + entry(i) for i in range(BLOCKS + 1)]

    def packed(self, i):
        return self.rom[self.starts[i]:self.starts[i + 1]]

    def block(self, i):
        data, length = unpack(self.rom, self.starts[i])
        if self.starts[i] + length != self.starts[i + 1]:
            raise PackError("block %d has %d bytes, the directory gives it %d" % (i, length, self.starts[i + 1] - self.starts[i]))
        return data


def _archive():
    from snesdis import profile
    return Archive(profile.current().read_rom())


def _verify_some(job):
    numbers, tight = job
    a = _archive()
    bad = []
    size = saved = 0
    for i in numbers:
        try:
            data = a.block(i)
            size += len(data)
            if pack(data) != a.packed(i):
                bad.append((i, "packs to other bytes"))
            if tight:
                short = pack_tight(data)
                saved += len(a.packed(i)) - len(short)
                if unpack(short) != (data, len(short)) or len(short) > len(a.packed(i)):
                    bad.append((i, "pack_tight is wrong"))
        except PackError as e:
            bad.append((i, str(e)))
    return bad, size, saved


def verify(jobs, tight):
    start = time.time()
    a = _archive()
    # big blocks first, dealt out one by one, so the processes end together
    order = sorted(range(BLOCKS), key=lambda i: a.starts[i] - a.starts[i + 1])
    with ProcessPoolExecutor(jobs) as pool:
        results = list(pool.map(_verify_some, [(order[k::jobs * 4], tight) for k in range(jobs * 4)]))
    bad = sorted(b for r, _n, _s in results for b in r)
    for i, why in bad:
        print("block %d: %s" % (i, why))
    print("packing: %d of %d blocks repack to the bytes of the ROM (%d bytes packed, %d unpacked, %.1f s)" % (
        BLOCKS - len(bad), BLOCKS, a.starts[-1] - a.starts[0], sum(n for _r, n, _s in results), time.time() - start))
    if tight:
        print("pack_tight: %d bytes less, and all blocks unpack to the same" % sum(s for _r, _n, s in results))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("verify")
    s.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1))
    s.add_argument("--tight", action="store_true", help="also try the packer for changed games")
    s = sub.add_parser("list")
    s.add_argument("numbers", nargs="*", type=lambda t: int(t, 0))
    s = sub.add_parser("unpack")
    s.add_argument("number", type=lambda t: int(t, 0))
    s.add_argument("file")
    args = ap.parse_args(argv)
    if args.cmd == "verify":
        return verify(args.jobs, args.tight)
    a = _archive()
    if args.cmd == "unpack":
        with open(args.file, "wb") as f:
            f.write(a.block(args.number))
        return 0
    from snesdis.c816 import canon, fa
    for i in args.numbers or range(BLOCKS):
        print("%3d  $%03X  %s  %6d  %6d  %s" % (i, i, fa(canon(a.starts[i])), a.starts[i + 1] - a.starts[i], len(a.block(i)), CLASS[i]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
