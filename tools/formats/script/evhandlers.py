"""Compares commands.txt with the code of the interpreter: every path through the handler of a command (80:CA14) is followed, and the bytes it
takes from the script are counted (calls of 80:C0B7, 80:C0D0 and 80:C0EC). A path that goes on must take as many as the parameters say. The main loop
notes the place of a command before it runs it (7E:09B7), so a path that leaves for the frame waits: the command runs again in the next one, unless the handler has noted
the place behind it. What a handler does for as long as it runs (a page, a fight) is not seen here.
"""
import evlang as L
from snesdis.c816 import OPLEN, OPS

TABLE = 0xCA14
READ = {0xC0B7: 1, 0xC0D0: 2, 0xC0EC: -1}
ENDS = {0x9D00: "next", 0x9DB0: "leaves", 0x9D3E: "text", 0x9DA6: "ends"}
FIRST, LAST = 0x9C72, 0xCA14
PLACE = 0x09B7
MEASURE = 0xC652                                        # reads the text ahead and comes back to its start
OWN = {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F} | L.FORMS   # codes of a text, and forms of their own


class Walk:
    def __init__(self, rom):
        self.rom = rom

    def byte(self, a):
        return self.rom[a & 0x7FFF]

    def word(self, a):
        return self.byte(a) | self.byte(a + 1) << 8

    def paths(self, start):
        """{(bytes taken, how it ends)}"""
        out, seen, work = set(), set(), [(start, 1, 0, 0, (), (), 0)]
        while work:
            state = work.pop()
            if state in seen:
                continue
            seen.add(state)
            pc, m, x, taken, back, flags, noted = state
            if pc in ENDS:
                out.add((taken, "waits" if ENDS[pc] == "leaves" and not noted else ENDS[pc]))
                continue
            if abs(taken) > 12 or len(back) > 6:
                out.add((taken, "loop"))
                continue
            op = self.byte(pc)
            name, mode = OPS[op]
            size = OPLEN[op][m * 2 + x]
            arg = self.word(pc + 1) if size > 2 else self.byte(pc + 1) if size == 2 else 0
            after = pc + size

            def go(to, m=m, x=x, taken=taken, back=back, flags=flags, noted=noted):
                work.append((to, m, x, taken, back, flags, noted))
            if name == "BRK":
                out.add((taken, "stop"))
            elif name in ("RTS", "RTL"):
                if back:
                    go(back[-1], back=back[:-1])
                else:
                    out.add((taken, "return"))
            elif name == "STY" and arg == PLACE:
                go(after, noted=1)
            elif name == "JSR" and mode == "a" and arg == MEASURE:
                go(after)
            elif name == "JSR" and mode == "a" and arg in READ:
                go(after, taken=taken + READ[arg])
            elif name == "JSR" and mode == "a" and FIRST <= arg < LAST:
                go(arg, back=back + (after,))
            elif name == "JMP" and mode == "a":
                go(arg)
            elif name == "JML" or name == "JMP":
                out.add((taken, "away"))
            elif name == "BRL":
                go(after + (arg ^ 0x8000) - 0x8000)
            elif mode == "r":
                go(after + (arg ^ 0x80) - 0x80)
                if name != "BRA":
                    go(after)
            elif name in ("REP", "SEP"):
                v = int(name == "SEP")
                go(after, m=v if arg & 0x20 else m, x=v if arg & 0x10 else x)
            elif name == "PHP":
                go(after, flags=flags + ((m, x),))
            elif name == "PLP":
                go(after, m=flags[-1][0], x=flags[-1][1], flags=flags[:-1]) if flags else go(after)
            else:
                go(after)
        return out


def main(rom):
    walk, bad, count = Walk(rom), [], 0
    for c in L.COMMANDS:
        found = walk.paths(walk.word(TABLE + 2 * c.number))
        count += len(found)
        if c.number in OWN:
            continue
        size = sum(L.SIZE.get(t, 1) for _n, t in c.params)
        for taken, how in sorted(found):
            waits = how == "waits"
            if how in ("next", "text", "leaves") and taken != size:
                bad.append("%02X %s: a path takes %d bytes, the parameters have %d" % (c.number, c.name, taken, size))
            if waits and not c.goes.startswith(("waits", "ends")):
                bad.append("%02X %s: waits, but the table says %s" % (c.number, c.name, c.goes))
            if (how == "text") != ("text" in c.goes):
                bad.append("%02X %s: opens a text or not" % (c.number, c.name))
            if how == "leaves" and c.goes == "next":
                bad.append("%02X %s: leaves for the frame, but the table says next" % (c.number, c.name))
            if how in ("stop", "away") and c.goes != "ends":
                bad.append("%02X %s: does not go on, but the table says %s" % (c.number, c.name, c.goes))
        if c.goes.startswith("waits") and not any(how == "waits" for _n, how in found):
            c.inside = True
    if {c.number for c in L.COMMANDS if getattr(c, "inside", False)} != L.INSIDE:
        bad.append("evlang.INSIDE is not the list of commands that wait inside of the handler")
    print("\n".join(bad + ["handlers: %d commands, %d paths read, %d do not agree with commands.txt; waits inside of the handler or for a frame: %s" % (
        len(L.COMMANDS), count, len(bad), " ".join("%02X" % c.number for c in L.COMMANDS if getattr(c, "inside", False)))]))
    return int(bool(bad))
