"""Compares commands.txt with the code: every path through the handler of a command is followed, and what it does with the place in the program is
reckoned on the way: the registers, the direct page cell $2A, the stack and the kept place of the person or effect hold "the command + n", "the
word at the command + n" or something else. A path ends

    on    back in the loop that reads the next command, with that place
    keep  at the return, with the place that the array holds then

so for each command one sees how long it is, which of its words are places to go to, whether it goes on, ends the turn or comes again.
"""
import mvlang as L
from snesdis.c816 import OPLEN, OPS, to_off

BANK = 0x83
CELL = 0x2A                             # programPlace
# language: tables (first byte, step, address), the loops that read a command {address: register}, the array of the kept places
MACHINES = {
    "behaviour": (((0x00, 1, 0xD467, 80),), {0xC85A: None, 0xC85C: "Y"}, 0x7FE506),
    "motion": (((0x00, 16, 0xDF17, 13), (0xF0, 1, 0xDF37, 16), (0xE0, 1, 0xDF57, 16), (0xD0, 1, 0xDF77, 8)), {0xD5C3: "X"}, 0x7FE3EE),
    "effect": (((0x00, 16, 0xF2C8, 16), (0xF0, 1, 0xF2E8, 16), (0xE0, 1, 0xF308, 16), (0x20, 1, 0xF328, 16), (0x10, 1, 0xF348, 16), (0x80, 1, 0xF368, 16)), {0xE10F: "Y"}, 0x7FDEEE),
}
BASES = {"behaviour": 0xA1D4, "motion": 0x8000, "effect": 0x8EC7}
SELF = ("place", 0)                     # the command itself
MOVES = {"TAX": "AX", "TAY": "AY", "TXA": "XA", "TYA": "YA", "TXY": "XY", "TYX": "YX"}
STEPS = {"INX": ("X", 1), "INY": ("Y", 1), "DEX": ("X", -1), "DEY": ("Y", -1), "INC": ("A", 1), "DEC": ("A", -1)}
PUSH, PULL = {"PHA": "A", "PHX": "X", "PHY": "Y"}, {"PLA": "A", "PLX": "X", "PLY": "Y"}
KEEP_CARRY = {"PHA", "PHX", "PHY", "PHB", "PLA", "PLX", "PLY", "PLB", "LDA", "LDX", "LDY", "STA", "STX", "STY", "STZ", "INX", "INY", "DEX", "DEY", "INC", "DEC", "TAX", "TAY", "TXA", "TYA", "TDC", "RTS", "RTL",
              "BRA", "BRL", "BNE", "BEQ", "BPL", "BMI", "JSR", "JSL", "AND", "ORA", "EOR", "BIT", "XBA"}
CELLS = (0x54, 0x56, 0x58, 0x5D, 0x60)
LIMIT = 200000
# What the walk cannot see, or where the code itself is at odds; each is told in commands.txt
KNOWN = {
    ("behaviour", "unless_bits"): "a fault of the game: goes on one byte too far in front, and takes a wrong word as the place",
    ("behaviour", "set_bits"): "a fault of the game: does not step over its argument",
    ("behaviour", "keep_bits"): "the same",
    ("behaviour", "motion"): "the same",
    ("motion", "next"): "the start of the loop comes from personWork2",
    ("effect", "next"): "the start of the loop comes from effectLoopPlace",
    ("effect", "ring"): "ends the effect when bit 3 of ringFlags is set and the radius is 0",
    ("effect", "links_goto"): "writes the place for each effect of the chain, among them its own",
}


class Unclear(Exception):
    pass


def add(value, n):
    """A place that much further. "near": a place that lies some steps behind it, by a direction or a value."""
    return (value[0], value[1] + n) if value and value[0] in ("place", "near") and abs(value[1] + n) < 40 else None


class Walk:
    def __init__(self, rom, language):
        self.rom, self.language = rom, language
        self.tables, self.loops, self.kept = MACHINES[language]
        self.base = BASES[language]

    def byte(self, bank, a):
        return self.rom[to_off(bank << 16 | a)]

    def word(self, bank, a):
        return self.byte(bank, a) | self.byte(bank, a + 1) << 8

    def handlers(self):
        """{command byte: address of its handler}"""
        out = {}
        for first, step, at, count in self.tables:
            for i in range(count):
                b = first + i * step
                if step == 1 or b >> 4 not in L.GROUPS[self.language]:
                    out[b] = self.word(BANK, at + 2 * i)
        return out

    def outcomes(self, start, byte=0):
        """{("on" or "keep", value)} of all paths. The upper halves of the effects with a table of their own have stepped over the byte."""
        behind = self.language == "effect" and byte >> 4 in L.GROUPS["effect"]
        first = {"A": None, "X": None, "Y": None if self.language == "motion" else ("place", 1) if behind else SELF, "cell": SELF if self.language != "effect" else None, "kept": SELF}
        out, seen = set(), set()
        # pc, m, x, registers, stack (values), returns, saved widths
        work = [(start, 1, 0, tuple(sorted(first.items(), key=lambda kv: kv[0])), (), ())]
        while work:
            state = work.pop()
            if state in seen:
                continue
            seen.add(state)
            if len(seen) > LIMIT:
                raise Unclear("more than %d states" % LIMIT)
            pc, m, x, regs, stack, back = state
            r = dict(regs)
            if pc in self.loops and not back:
                register = self.loops[pc]
                out.add(("on", r[register] if register else r["cell"]))
                continue
            name, mode = OPS[self.byte(BANK, pc)]
            carry = r.pop("carry", None)                        # known only right behind CLC and SEC, and through what does not change it
            size = OPLEN[self.byte(BANK, pc)][m * 2 + x]
            arg = self.word(BANK, pc + 1) if size > 2 else self.byte(BANK, pc + 1) if size == 2 else 0
            far = arg | self.byte(BANK, pc + 3) << 16 if size == 4 else arg
            after = pc + size

            def go(to, m=m, x=x, stack=stack, back=back):
                work.append((to, m, x, tuple(sorted(r.items())), stack, back))
            if name in ("CLC", "SEC"):
                r["carry"] = name
            elif carry and name in KEEP_CARRY:
                r["carry"] = carry
            index = {"ax": "X", "alx": "X", "ay": "Y"}.get(mode)
            if name == "BRK":
                out.add(("brk", None))
            elif name in ("RTS", "RTL"):
                if back:
                    go(back[-1], back=back[:-1])
                else:
                    out.add(("keep", r["kept"]))
            elif name in ("JSR", "JSL") and mode in ("a", "al"):
                bank = far >> 16 if name == "JSL" else BANK
                if bank == BANK and len(back) < 6 and arg not in back:
                    go(far & 0xFFFF, back=back + (after,))
                else:                                               # code of another subsystem: it gives back what it has kept, so far as its header says
                    r["A"] = None
                    go(after)
            elif name == "JSR":                                     # through a table of four directions
                r.update(A=None, X=None)
                go(after)
            elif name == "JMP" and mode == "a":
                go(arg)
            elif name == "JMP" and mode == "axi" and back:              # one of four steps, which ends the routine
                r.update(A=None, X=None)
                go(back[-1], back=back[:-1])
            elif name == "JMP" or name == "JML":
                out.add(("away", None))
            elif name == "BRL":
                go(after + (arg ^ 0x8000) - 0x8000)
            elif mode == "r":
                if (name, carry) not in (("BCC", "SEC"), ("BCS", "CLC")):
                    go(after + (arg ^ 0x80) - 0x80)
                if name != "BRA" and (name, carry) not in (("BCC", "CLC"), ("BCS", "SEC")):
                    go(after)
            elif name in ("REP", "SEP"):
                v = int(name == "SEP")
                go(after, m=v if arg & 0x20 else m, x=v if arg & 0x10 else x)
            elif name in PUSH:
                go(after, stack=stack + (r[PUSH[name]],))
            elif name == "PHP":
                go(after, stack=stack + (("widths", (m, x)),))
            elif name in ("PHB", "PHK", "PHD"):
                go(after, stack=stack + (None,))
            elif name in PULL:
                r[PULL[name]] = stack[-1] if stack else None
                go(after, stack=stack[:-1])
            elif name == "PLP":
                v = stack[-1][1] if stack and stack[-1] and stack[-1][0] == "widths" else (m, x)
                go(after, m=v[0], x=v[1], stack=stack[:-1])
            elif name in ("PLB", "PLD"):
                go(after, stack=stack[:-1])
            else:
                if name in MOVES:
                    a, b = MOVES[name]
                    r[b] = r[a]
                elif name in STEPS and mode in ("imp", "acc"):
                    a, n = STEPS[name]
                    r[a] = add(r[a], n)
                elif name in ("LDA", "LDX", "LDY"):
                    to, value = name[2], None
                    if mode == "im":
                        value = ("number", arg)
                    elif mode == "d" and arg == CELL:
                        value = r["cell"]
                    elif index and size == 3 and r[index] and r[index][0] in ("place", "near") and arg < 0x10 and not (m if to == "A" else x):
                        value = ("word", r[index][1] + arg if r[index][0] == "place" else (r[index][1] + arg, "some"))
                    elif mode == "alx" and far == self.kept:
                        value = r["kept"]
                    elif mode == "diy" and r.get("d%02X" % arg) and not m:      # one of the places, by a direction or a value
                        value = ("word", (r["d%02X" % arg][1], "some"))
                    elif mode == "d" and "d%02X" % arg in r:
                        value = r["d%02X" % arg]
                    r[to] = value
                elif name in ("STA", "STX", "STY"):
                    value = r[name[2]]
                    if mode == "d" and arg == CELL:
                        r["cell"] = value
                    elif mode == "d":
                        r.pop("d%02X" % arg, None)
                        if value and arg in CELLS:
                            r["d%02X" % arg] = value
                    elif far == self.kept and not m:
                        r["kept"] = value
                elif name == "ADC":
                    v, n = r["A"], arg if mode == "im" else None
                    if v and v[0] == "word" and n == self.base:
                        r["A"] = ("target", v[1])
                    elif mode == "d" and r.get("d%02X" % arg) and v and v[0] == "number":
                        r["A"] = add(r["d%02X" % arg], v[1])
                    elif n is not None and not m:
                        r["A"] = add(v, n)
                    elif mode == "d" and v and v[0] == "place" and not m:
                        r["A"] = ("near", v[1])
                    else:
                        r["A"] = None
                elif name == "TDC":
                    r["A"] = ("number", 0)
                elif name in ("SBC", "AND", "ORA", "EOR", "XBA", "TSC") or name in ("ASL", "LSR", "ROL", "ROR") and mode == "acc":
                    r["A"] = None
                go(after)
        return out


def places(c):
    """{offset: kind} of the arguments that are words."""
    out, at = {}, 1
    for a in c.args:
        if L.SIZE[a] == 2:
            out[at] = a
        at += L.SIZE[a]
    return out


def judge(c, found):
    """What does not agree between a line of commands.txt and the paths of its handler."""
    bad, length, goto = [], ("place", c.size), {at for at, a in places(c).items() if a == "to"}
    on = {v for how, v in found if how == "on"}
    keep = {v for how, v in found if how == "keep"}
    for v in on | keep:
        if v is None and c.how == "end":
            continue                    # another program begins
        if v is None:
            bad.append("a path loses the place")
        elif v[0] == "place" and v[1] not in (0, c.size):
            bad.append("a path takes %d bytes, not %d" % (v[1], c.size))
        elif v[0] == "target" and v[1] not in goto and v[1] != (min(goto, default=0), "some"):
            bad.append("goes to the word at %d, which is none of its places" % v[1])
    seen = {v[1] for v in on | keep if v and v[0] == "target"}
    if goto - seen and (min(goto), "some") not in seen:
        bad.append("never goes to the word at %s" % sorted(goto - seen, key=str))
    real = {"on" if length in on else None, "turn" if length in keep else None, "stay" if SELF in keep else None}
    want = {"on": "on", "turn": "turn", "stay": "stay"}.get(c.how)
    if want and want not in real:
        bad.append("does not %s" % {"on": "go on", "turn": "end the turn behind itself", "stay": "come again"}[want])
    if c.how == "end" and (length in on or length in keep):
        bad.append("goes on behind itself")
    if c.how == "on" and SELF in keep:
        bad.append("can come again")
    return bad


def main(rom):
    total = paths = wrong = known = 0
    for language, commands in L.COMMANDS.items():
        walk = Walk(rom, language)
        handlers = walk.handlers()
        for byte, c in sorted(commands.items()):
            found = walk.outcomes(handlers.pop(byte), byte)
            total, paths = total + 1, paths + len(found)
            bad = judge(c, found)
            if (language, c.name) in KNOWN:
                known += 1
                if not bad:
                    bad = ["agrees, but KNOWN says it does not"]
                else:
                    continue
            for b in bad:
                wrong += 1
                print("%s %02X %s: %s" % (language, byte, c.name, b))
        rest = [b for b, at in handlers.items() if ("brk", None) not in walk.outcomes(at, b)]
        for b in rest:
            wrong += 1
            print("%s %02X: has a handler, but commands.txt has no line for it" % (language, b))
    if known != len(KNOWN):
        wrong += 1
        print("KNOWN names a command that is not there")
    print("handlers: %d commands, %d ways out of their code, %d do not agree with commands.txt (%d known, see KNOWN)" % (total, paths, wrong, known))
    return int(bool(wrong))
