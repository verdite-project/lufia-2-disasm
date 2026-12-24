"""Saved games in a battery file (8 KB): show them, change them, make an example, and prove their layout on the running game.

    python tools/game/saveslot.py show FILE.srm                       every slot with a right checksum
    python tools/game/saveslot.py set FILE.srm SLOT field=value ...   changes fields and both checksums; SLOT 1-4
    python tools/game/saveslot.py example FILE.srm                    the game itself saves a party of four with many things (inputs/load.inp loads it)
    python tools/game/saveslot.py prove [FILE.srm]                    the layout, on the running game

fields for set: gold, bag=1A9:1,27:5 (thing:how many), members=0,1,2, flag=12 (sets it; -12 clears it), and for a figure N (0 Maxim ... 6 Lexis)
N.level N.hp N.mp N.exp N.spells=00,01 N.worn=39,A6 (six at most; 0: nothing). Numbers of things, spells and flags are hexadecimal.

**A slot** has $800 bytes, slot n begins at 70:0000 + $800 * n:

    +0  high half: F when the slot is empty; low half: that of 70:0000, which belongs to the whole file (bits 0-1: slot used last)
    +1  the start value of the random numbers the rest is hidden with
    +2  checksum over the words from +4 on as they lie there: $6502 and all of them (80:90FC)
    +4  to the end: each byte with a random number added (80:9184, 80:914B; the generator is 80:8299, its start 80:82E7)

**Behind that** (work RAM from 7E:3800 on, 8E:BA0D and 85:C954): PIECES and hero_bits() below. The packed part from +$3C8 on has a checksum of its own at +$7FD
(85:DE6C). Not saved is what the game reckons: greatest HP and MP and the values of a figure come from the level and seven numbers 0-7 each figure got.

prove     1. The game's own file: its checksums are right by the rules above, and written anew with the same start value it comes out the same, byte for byte.
          2. The game loads the file; when the slot is read, every cell of work RAM has the value this program reads from the file.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "toolkit")]

SLOT, SLOTS = 0x800, 4
PACKED, PACKED_SIZE, PACKED_SUM = 0x3C8, 0x435, 0x7FD
HEROES, HERO = 0x0BAD, 0xBE
CAPSULES = 0x119D
# (place in the slot, bytes, address in work RAM (7F: + $10000), the last byte first)
PIECES = [(0x010, 1, 0x05AC, 0), (0x011, 1, 0x05AA, 0), (0x012, 0x22C, 0x077E, 0), (0x23E, 0x164, 0x05D2, 0),
          (0x3A2, 8, 0x1D095, 0),           # 8E:BA0D copies nine; the ninth place is taken by the next piece
          (0x3AA, 9, 0x09DF, 0), (0x3B3, 4, 0x1D100, 0), (0x3B7, 3, 0x05BD, 0), (0x3BA, 1, 0x1F8A0, 0),
          (0x3C8, 5, 0x0BAD, 1), (0x3CD, 5, 0x0A7B, 1), (0x3D2, 0xEA, 0x0A8A, 1), (0x4BC, 0x100, 0x1F080, 1)]
HERO_AT, HERO_PACKED = 0x5BC, 61
CAPSULES_AT = HERO_AT + 7 * HERO_PACKED
PIECES += [(CAPSULES_AT + 23, 0x3F, 0x1F180, 1), (CAPSULES_AT + 23 + 0x3F, 0x1C, 0x1F1BF, 1)]
GROWTH = 0x20000                            # stands for "address" of the numbers 0-7 by which a figure's values differ from those of its level: + 8 * figure + value


def hero_bits(n):
    """[(place in the slot, lowest bit there, bits, address, lowest bit there)] of figure n (85:CA22, 85:C754)"""
    p, r, out = HERO_AT + n * HERO_PACKED, HEROES + n * HERO, []

    def whole(a):
        nonlocal p
        out.append((p, 0, 8, r + a, 0))
        p += 1
    for a in (0x11, 0x13, 0x5F, 0x60, 0x61, *range(0x66, 0x86, 2), 0x94, 0x95):
        whole(a)
    for a in range(0x96, 0xBA, 4):          # four spells of 6 bits in three bytes
        out += [(p + i, 6, 2, r + a, 4 - 2 * i) for i in range(3)] + [(p + i, 0, 6, r + a + 1 + i, 0) for i in range(3)]
        p += 3
    for a in (0xBA, 0xBB, 0xBC):
        whole(a)
    out.append((p, 1, 7, r + 0x0E, 0))
    out += [(p + 1 + bit, 7 - i, 1, GROWTH + 8 * n + i, bit) for i in range(7) for bit in range(3)]
    out += [(p + 4, 7 - i, 1, r + 0x67 + 2 * i, 0) for i in range(7)]
    out += [(p + 5, 6 - 2 * i, 2, r + a, 0) for i, a in enumerate((0x12, 0x14, 0x26, 0x28))]
    out += [(p + 6, 6 - 2 * i, 2, r + a, 0) for i, a in enumerate((0x75, 0x77, 0x7D, 0x7F))]
    out += [(p + 7, 6 - 2 * i, 2, r + a, 0) for i, a in enumerate((0x81, 0x83, 0x85))]
    out += [(p + 7, 0, 1, r + 0x0F, 0), (p + 7, 1, 1, r + 0x0F, 2)]
    return out


def capsule_bits():
    """The same for the capsule monsters (85:CB7B, 85:C8CF)"""
    p, r = CAPSULES_AT, CAPSULES
    out = [(p, 0, 8, r + 6, 0), (p + 1, 0, 8, r + 7, 0)]
    for i in range(7):
        out += [(p + 2 + i, 0, 3, r + 0x1E + i, 1), (p + 2 + i, 3, 5, r + 0x25 + i, 0)]
        out += [(p + 9 + 2 * i, 0, 8, r + 0x2D + 2 * i, 0), (p + 10 + 2 * i, 1, 7, r + 0x2E + 2 * i, 0), (p + 10 + 2 * i, 0, 1, r + 0x24 - i, 0)]
    return out


def bits():
    out = [(at + i, 0, 8, ram + (size - 1 - i if back else i), 0) for at, size, ram, back in PIECES for i in range(size)]
    for n in range(7):
        out += hero_bits(n)
    return out + capsule_bits()


BITS = bits()
SPELLS = {HEROES + HERO * n + 0x96 + i for n in range(7) for i in range(36)}


def cells(plain):
    """{address in work RAM: byte} of all that a slot holds"""
    out = {}
    for at, low, width, ram, to in BITS:
        out[ram] = out.get(ram, 0) | (plain[at] >> low & (1 << width) - 1) << to
    for a in SPELLS:
        if out[a] == 0x3F:                  # no spell
            out[a] = 0xFF
    return out


def pack(plain, have):
    """Writes the cells into the slot and makes the checksum of the packed part."""
    for at, low, width, ram, to in BITS:
        mask = (1 << width) - 1
        plain[at] = plain[at] & ~(mask << low) & 0xFF | (have[ram] >> to & mask) << low
    plain[PACKED_SUM:PACKED_SUM + 2] = packed_sum(plain).to_bytes(2, "little")


def packed_sum(plain):
    """85:DE6C: from the last byte to the first, in turn into the low and the high half, the carry goes on"""
    a, b, c = 0, 0, 1
    for v in reversed(plain[PACKED:PACKED + PACKED_SIZE]):
        s = a + v + c
        a, b, c = b, s & 0xFF, s >> 8
    return a << 8 | b + c & 0xFF


def slot_sum(slot):
    """80:90FC"""
    return 0x6502 + sum(slot[i] | slot[i + 1] << 8 for i in range(4, SLOT, 2)) & 0xFFFF


def randoms(seed, n):
    """The first n results of 80:8299 with A = $FF after 80:82E7 has begun with this value"""
    a, x, v, prev = [0] * 55, 0, seed, 1
    for _ in range(55):
        x = (x + 21) % 55
        a[x], v, prev = prev, prev, v - prev & 0xFF

    def stir():
        for k in range(55):
            a[k] ^= a[k + 31] if k < 24 else a[k - 24]
    for _ in range(3):
        stir()
    out, at = [], 54
    for _ in range(n):
        at += 1
        if at == 55:
            stir()
            at = 0
        out.append(0xFF * a[at] >> 8)
    return out


def reveal(slot):
    """The slot as the game has it in work RAM from 7E:3800 on"""
    return bytearray(slot[:4]) + bytearray(v - r & 0xFF for v, r in zip(slot[4:], randoms(slot[1], SLOT - 4)))


def hide(plain):
    slot = bytearray(plain[:4]) + bytearray(v + r & 0xFF for v, r in zip(plain[4:], randoms(plain[1], SLOT - 4)))
    slot[2:4] = slot_sum(slot).to_bytes(2, "little")
    return slot


def valid(slot):
    return slot[0] & 0xF0 != 0xF0 and slot[2] | slot[3] << 8 == slot_sum(slot)


def read(path):
    with open(path, "rb") as f:
        data = bytearray(f.read())
    if len(data) != SLOT * SLOTS:
        raise SystemExit("error: %s is not a battery file of %d bytes" % (path, SLOT * SLOTS))
    return data


def value(have, a, n):
    return sum(have[a + i] << 8 * i for i in range(n))


def put(have, a, n, v):
    if not 0 <= v < 1 << 8 * n:
        raise SystemExit("error: %d does not fit" % v)
    for i in range(n):
        have[a + i] = v >> 8 * i & 0xFF


def show(path):
    data = read(path)
    print("slot used last: %d" % ((data[0] & 3) + 1))
    for n in range(SLOTS):
        slot = data[n * SLOT:(n + 1) * SLOT]
        if not valid(slot):
            print("slot %d: %s" % (n + 1, "empty" if slot[0] & 0xF0 == 0xF0 else "not valid"))
            continue
        plain = reveal(slot)
        have = cells(plain)
        whole = value(plain, PACKED_SUM, 2) == packed_sum(plain)
        print("slot %d: map %02X at %02X,%02X; %d gold; checksum of the figures %s" % (n + 1, have[0x05AC], have[0x06BA], have[0x06E2], value(have, 0x0A8A, 3),
                                                                                    "right" if whole else "WRONG"))
        print("  members %s" % " ".join("%d" % have[a] for a in range(0x0A7B, 0x0A7F) if not have[a] & 0x80))
        things = [value(have, 0x0A8D + 2 * i, 2) for i in range(96)]
        print("  bag     %s" % " ".join("%X:%d" % (t & 0x1FF, t >> 9) for t in things if t))
        print("  flags   %s" % " ".join("%02X" % f for f in range(0x100) if have[0x077E + (f >> 3)] >> (f & 7) & 1))
        for h in range(7):
            r = HEROES + HERO * h
            print("  %d: level %d, HP %d, MP %d, experience %d, spells %s, worn %s" % (
                h, have[r + 0x0E], value(have, r + 0x11, 2), value(have, r + 0x13, 2), value(have, r + 0x5F, 3),
                ",".join("%02X" % have[r + 0x96 + i] for i in range(36) if have[r + 0x96 + i] != 0xFF) or "-",
                ",".join("%X" % value(have, r + 0x66 + 2 * i, 2) for i in range(6))))
    return 0


def change(path, n, pairs):
    if not 1 <= n <= SLOTS:
        raise SystemExit("error: there are %d slots" % SLOTS)
    data = read(path)
    slot = data[(n - 1) * SLOT:n * SLOT]
    if not valid(slot):
        raise SystemExit("error: slot %d holds no game" % n)
    plain = reveal(slot)
    have = cells(plain)
    for p in pairs:
        name, _is, text = p.partition("=")
        who, dot, what = name.partition(".")
        if name == "gold":
            put(have, 0x0A8A, 3, int(text))
        elif name == "flag":
            f = int(text.lstrip("-"), 16)
            a, bit = 0x077E + (f >> 3), 1 << (f & 7)
            have[a] = have[a] & ~bit | (0 if text.startswith("-") else bit)
        elif name == "members":
            m = [int(v) for v in text.split(",")]
            if not 1 <= len(m) <= 4 or any(not 0 <= v < 7 for v in m):
                raise SystemExit("error: one to four of the figures 0-6")
            for i in range(4):
                have[0x0A7B + i] = m[i] if i < len(m) else 0xFF
        elif name == "bag":
            things = [t.split(":") for t in text.split(",")]
            if len(things) > 96:
                raise SystemExit("error: the bag has 96 places")
            for i in range(96):
                put(have, 0x0A8D + 2 * i, 2, int(things[i][0], 16) | int(things[i][1]) << 9 if i < len(things) else 0)
        elif dot and who.isdigit() and int(who) < 7 and what in ("level", "hp", "mp", "exp", "spells", "worn"):
            r = HEROES + HERO * int(who)
            if what == "spells":
                s = [int(v, 16) for v in text.split(",") if v]
                if len(s) > 36 or any(v > 0x3E for v in s):
                    raise SystemExit("error: at most 36 spells, 00-3E")
                for i in range(36):
                    have[r + 0x96 + i] = s[i] if i < len(s) else 0xFF
            elif what == "worn":
                for i, v in enumerate(text.split(",")[:6]):
                    put(have, r + 0x66 + 2 * i, 2, int(v, 16))
            else:
                at, size = {"level": (0x0E, 1), "hp": (0x11, 2), "mp": (0x13, 2), "exp": (0x5F, 3)}[what]
                put(have, r + at, size, int(text))
        else:
            raise SystemExit("error: no field %r" % name)
    pack(plain, have)
    data[(n - 1) * SLOT:n * SLOT] = hide(plain)
    with open(path, "wb") as f:
        f.write(data)
    return 0


def boot(m, script):
    """Plays an input script to its end, or to the state it saves (then it stands there)."""
    from snesdis.emu import inputs
    source = inputs.InputSource.from_file(os.path.join(ROOT, *script.split("/")))
    m.run(lambda m, f: m.set_input(inputs.mask_to_names(source.next(None)[0] or 0)), source.total_frames())


EXAMPLE = {"heroes": {str(n): {"level": 40, "hp": 400, "mp": 150, "stat": 150, "spells": s, "wear": w} for n, s, w in (
    (0, "18 1B 1F 21", ["18", "4C", "5F", "8C", "A6", "BB"]), (1, "00 03 06 09 0C 0F 12 15 18 1B 1E 21", ["17", "4B", "5E", "8D", "A7", "BC"]),
    (2, "", ["2B", "4C", "61", "8C", "A6", "BB"]), (3, "01 04 07 0A 0D 10 13 16 19 1C 1F 22", ["3A", "4B", "5E", "8D", "A7", "BC"]))},
    "party": [0, 1, 2, 3], "gold": 60000,
    "bag": {**{"%X" % i: 9 for i in range(1, 0x18)}, **{"%X" % i: 1 for i in range(0x1A, 0x1C2, 12)}}}


def example(path):
    """Own values for the figures and the bag, then the game's own page for saving (inputs/save.inp opens it with the pad)."""
    from snesdis.emu import mesen
    from snesdis.emu.game import GAME
    m = mesen.Mesen(os.path.join(ROOT, "build", "saveslot", "home"))
    m.load(os.path.join(ROOT, "baserom.sfc"))
    boot(m, "inputs/start.inp")
    GAME.new_run({})
    GAME.start(m, GAME.compile_action(EXAMPLE))
    done = m.run(lambda m, f: GAME.settled(m.wram()), 1200)
    boot(m, "inputs/to_save.inp")
    data = bytes(m.mem(mesen.MEM_SRAM))
    m.close()
    if not valid(data[:SLOT]):
        raise SystemExit("the game did not save (after %d frames)" % done)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print("%s: slot 1 saved by the game" % path)
    return 0


def prove(path):
    from snesdis.emu import mesen
    data = read(path)
    slot = data[:SLOT]
    if not valid(slot):
        raise SystemExit("slot 1 of %s holds no game" % path)
    plain = reveal(slot)
    have = cells(plain)
    again = bytearray(plain)
    pack(again, have)
    bad = [i for i in range(SLOT) if hide(again)[i] != slot[i]]
    print("1. written anew: %d of %d bytes the same" % (SLOT - len(bad), SLOT))
    m = mesen.Mesen(os.path.join(ROOT, "build", "saveslot", "home"))
    m.load(os.path.join(ROOT, "baserom.sfc"), sram=path)
    from snesdis.emu import inputs
    source, best = inputs.InputSource.from_file(os.path.join(ROOT, "inputs", "load.inp")), []
    real = {a: v for a, v in have.items() if a < GROWTH}

    def frame(m, f):                        # the frame in which the most cells agree: when the game has read the slot and nothing has gone on yet
        w = m.wram()
        wrong = [(a, v, w[a]) for a, v in sorted(real.items()) if w[a] != v]
        if not best or len(wrong) < len(best[0][1]):
            best[:] = [(f, wrong)]
        if not wrong:
            return True
        m.set_input(inputs.mask_to_names(source.next(None)[0] or 0))
    m.run(frame, source.total_frames())
    m.close()
    f, wrong = best[0]
    print("2. loaded: in frame %d %d of %d cells as read from the file" % (f, len(real) - len(wrong), len(real)))
    for a, v, r in wrong[:40]:
        print("   %05X: file %02X, RAM %02X" % (a, v, r))
    return 1 if bad or wrong else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("show", "set", "example", "prove"))
    ap.add_argument("file", nargs="?", default="build/example.srm")
    ap.add_argument("slot", nargs="?", type=int)
    ap.add_argument("fields", nargs="*")
    a = ap.parse_args(argv)
    if a.what == "set":
        if a.slot is None or not a.fields:
            ap.error("set needs a slot and fields")
        return change(a.file, a.slot, a.fields)
    return {"show": show, "example": example, "prove": prove}[a.what](a.file)


if __name__ == "__main__":
    sys.exit(main())
