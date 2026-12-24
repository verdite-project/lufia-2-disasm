"""Compares commands.txt with the code: every path through the routine of a command is followed (table 81:8C5C), and counted how far it moves the place in
the script, the direct page cell $C3. A path ends

    on      at the return, so many bytes behind the command byte
    goto    at the return, with a place that the routine has written into $C3
    away    without coming back: the wait and the end drop the return address and leave with a jump or a return of their own
    crash   at a brk, or in a loop that never ends: also when no track or sprite is free any more
"""
import anlang as L
from snesdis.c816 import OPLEN, OPS, to_off

BANK, TABLE, NUMBERS = 0x81, 0x818C5C, 0x100
CELL = 0xC3
PUSH = {"PHA": "m", "PHX": "x", "PHY": "x", "PHB": 1, "PHK": 1, "PHP": 1, "PHD": 2, "PEA": 2, "PEI": 2, "PER": 2}
PULL = {"PLA": "m", "PLX": "x", "PLY": "x", "PLB": 1, "PLP": 1, "PLD": 2}
LIMIT = 50000
CHANGE_X = {"TAX", "TYX", "PLX", "LDX", "DEX", "TSX"}


def paths(rom, start):
    """{(how, bytes)} of all ways through the routine at 81:`start`."""
    out, seen, work = set(), set(), [(start, 1, 0, 0, False, 0, (), None)]
    while work:
        state = work.pop()
        if state in seen:
            continue
        seen.add(state)
        if len(seen) > LIMIT:
            raise ValueError("81:%04X: more than %d states" % (start, LIMIT))
        pc, m, x, n, written, depth, back, far = state
        # n: bytes stepped over; depth: bytes on the stack; back: (return, depth there); far: X, if it holds the place
        at = to_off(BANK << 16 | pc)
        name, mode = OPS[rom[at]]
        size = OPLEN[rom[at]][m * 2 + x]
        arg = int.from_bytes(rom[at + 1:at + min(size, 3)], "little")
        after = pc + size

        def go(to, m=m, x=x, n=n, written=written, depth=depth, back=back, far=far):
            work.append((to, m, x, n, written, depth, back, far))
        if name == "BRK":
            out.add(("crash", None))
        elif name in ("RTS", "RTL"):
            if back:
                go(back[-1][0], depth=back[-1][1], back=back[:-1])
            else:
                out.add(("away", None) if depth else ("goto", None) if written else ("on", n))
        elif name == "JSR" and mode == "a":
            if len(back) > 6:
                raise ValueError("81:%04X: calls too deep" % start)
            go(arg, depth=0, back=back + ((after, depth),))
        elif name == "JMP" and mode == "a":
            go(arg)
        elif name in ("JMP", "JML"):                         # through a cell: a routine that comes back to the place that was pushed
            out.add(("away", None))
        elif name == "BRL":
            go(after + (arg ^ 0x8000) - 0x8000)
        elif mode == "r":
            to = after + (arg ^ 0x80) - 0x80
            if name == "BRA" and to == pc:
                out.add(("crash", None))
                continue
            go(to)
            if name != "BRA":
                go(after)
        elif name in ("REP", "SEP"):
            v = int(name == "SEP")
            go(after, m=v if arg & 0x20 else m, x=v if arg & 0x10 else x)
        elif name in PUSH or name in PULL:
            by = PUSH.get(name) or PULL[name]
            by = by if isinstance(by, int) else 2 - (m if by == "m" else x)
            go(after, depth=depth + (by if name in PUSH else -by))
        elif name == "INC" and mode == "d" and arg == CELL:
            go(after, n=n + 1)
        elif name in ("STA", "STX", "STY") and mode == "d" and arg == CELL:
            go(after, **({"n": far} if name == "STX" and far is not None else {"written": True}))
        elif name == "LDX" and mode == "d" and arg == CELL:
            go(after, far=n)
        elif name == "INX" and far is not None:
            go(after, far=far + 1)
        elif name in CHANGE_X:
            go(after, far=None)
        else:
            go(after)
    return out


def main(rom):
    wrong = ways = 0
    for byte in range(NUMBERS):
        at = int.from_bytes(rom[to_off(TABLE + 2 * byte):to_off(TABLE + 2 * byte) + 2], "little")
        c = L.COMMANDS.get(byte)
        if c is None and at < 0x8000:
            continue
        found = paths(rom, at)
        ways += len(found)
        size = c.size - 1 if c else None
        if c is None:
            ok = {how for how, _n in found} == {"crash"} or not found
        elif c.how == "wait" or c.name == "end":
            ok = {how for how, _n in found} == {"away"}
        elif c.how == "end":
            ok = {how for how, _n in found} <= {"goto", "crash"} and found
        elif c.name == "routine":                               # its routines come back behind the call
            ok = found == {("away", None)}
        else:
            found.discard(("crash", None))
            ok = found and all(v in (("on", size), ("goto", None)) if L.fields(c) or c.name.startswith("next") else v == ("on", size) for v in found)
        if not ok:
            wrong += 1
            print("%02X %s: commands.txt says %s, the code %s" % (byte, c.name if c else "(no line)", size, sorted(found, key=str)))
    print("handlers: %d commands, %d ways out of their code, %d do not agree with commands.txt" % (len(L.COMMANDS), ways, wrong))
    return int(bool(wrong))
