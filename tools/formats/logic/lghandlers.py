"""Compares commands.txt with the code of the interpreter: every path through the handler of a command (LogicCommandTable, 80:E5A4) is followed, and the
bytes it takes from the program are counted (80:E8B9 takes one, 80:E8D0 gives one back). A path that goes on to 80:CC35 must have taken as many as the
parameters say, or two when it jumps to the first of two labels; one that leaves with RTS has taken as many (the thread goes on behind the
command) or one less than none (it runs the command again).
"""
import lgcode as L
from snesdis.c816 import OPLEN, OPS

TABLE, NEXT, READ, BACK = 0xE5A4, 0xCC35, 0xE8B9, 0xE8D0
OVER = {0xE566, 0xE722}                                 # keep the place of the thread and read other bytes
FIRST, LAST = 0xCBAE, 0xEA5B
NUMBERS = 0xBF
BY_LIST = {0x20, 0x26, 0x27, 0xA9}                      # take a list up to $FF: their number of bytes is not fixed
BY_TABLE = range(0x41, 0x55)                            # one handler, which goes through a second table (80:DA53)


class Walk:
    def __init__(self, rom):
        self.rom = rom

    def word(self, a):
        return self.rom[a & 0x7FFF] | self.rom[a + 1 & 0x7FFF] << 8

    def paths(self, start):
        """{(bytes taken, how it ends)}"""
        out, seen, work = set(), set(), [(start, 1, 0, 0, (), ())]
        while work:
            state = work.pop()
            if state in seen:
                continue
            seen.add(state)
            pc, m, x, taken, back, flags = state
            if pc == NEXT and not back:
                out.add((taken, "next"))
                continue
            if abs(taken) > 12 or len(back) > 8:
                out.add((taken, "loop"))
                continue
            name, mode = OPS[self.rom[pc & 0x7FFF]]
            size = OPLEN[self.rom[pc & 0x7FFF]][m * 2 + x]
            arg, after = self.word(pc + 1) if size > 2 else self.rom[pc + 1 & 0x7FFF], pc + size

            def go(to, m=m, x=x, taken=taken, back=back, flags=flags):
                work.append((to, m, x, taken, back, flags))
            if name == "BRK":
                out.add((taken, "stop"))
            elif name in ("RTS", "RTL"):
                if back:
                    go(back[-1], back=back[:-1])
                else:
                    out.add((taken, "leaves"))
            elif name in ("JSR", "JSL") and mode in ("a", "al") and (name == "JSR" or self.rom[pc + 3 & 0x7FFF] == 0x80) and FIRST <= arg < LAST and arg not in OVER:
                if arg in (READ, BACK):
                    go(after, taken=taken + (1 if arg == READ else -1))
                else:
                    go(arg, back=back + (after,))
            elif name == "JMP" and mode == "a":
                go(arg)
            elif name in ("JMP", "JML"):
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
            elif name == "PLP" and flags:
                go(after, m=flags[-1][0], x=flags[-1][1], flags=flags[:-1])
            else:
                go(after)
        return out


def main(rom):
    walk, bad, count, end = Walk(rom), [], 0, None
    for n in range(NUMBERS):
        at = walk.word(TABLE + 2 * n)
        if n == 0:
            end = at
        c = L.COMMANDS.get(n)
        if c is None:
            if at != end:
                bad.append("%02X has a handler of its own, but no line in commands.txt" % n)
            continue
        found = walk.paths(at)
        count += len(found)
        if n in BY_LIST or n in BY_TABLE:
            continue
        labels = [t for _n, t, _more in c.params].count("to")
        size = len(c.params) + labels
        for taken, how in sorted(found):
            right = taken == size or labels == 2 and taken == 2 if how == "next" else taken in (size, -1) and c.goes in ("waits", "ends") if how == "leaves" else False
            if not right:
                bad.append("%02X %s: a path takes %d bytes and ends with `%s`, the parameters have %d" % (n, c.name, taken, how, size))
        if labels and c.goes != "jumps" and c.name != "thread_if_new" or not labels and c.goes == "jumps" and c.name != "return":
            bad.append("%02X %s: commands.txt says %s" % (n, c.name, c.goes))
    for n in BY_TABLE:
        wide = walk.paths(walk.word(0xDA53 + 2 * ((n - 0x41) % 5)))
        if wide != {(len(L.COMMANDS[n].params) - 1, "leaves")}:
            bad.append("%02X %s: %s" % (n, L.COMMANDS[n].name, wide))
    print("\n".join(bad + ["handlers: %d commands of %d numbers, %d paths read, %d do not agree with commands.txt" % (len(L.COMMANDS), NUMBERS, count, len(bad))]))
    return int(bool(bad))
