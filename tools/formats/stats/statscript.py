"""The byte code of the fights as text, and the text as byte code (docs/formats/stats.md, "Scripts").

The interpreter is Script_Run (bank 85, table Script_Commands). A script belongs to a record; the targets of its jumps are
distances from the start of the record, so a record is assembled as one piece and may lie anywhere.
"""
import re


class StatError(Exception):
    pass


def u16(b, i):
    if i + 2 > len(b):
        raise StatError("a word behind the end of the data")
    return b[i] | b[i + 1] << 8


# name of a command, what follows it: b byte, w word, v variable, V value (word: number or variable), L place to go to, a attribute,
# c slot of the action, s status, t choice of targets
COMMANDS = {
    0x00: ("end", ""), 0x01: ("act", ""), 0x02: ("crash02", ""), 0x03: ("goto", "L"), 0x04: ("ifFailed", "L"),
    0x05: ("chance", "bL"), 0x06: ("ifEqual", "vVL"), 0x07: ("ifNotEqual", "vVL"), 0x08: ("ifGreater", "vVL"),
    0x09: ("ifLess", "vVL"), 0x0A: ("ifAtLeast", "vVL"), 0x0B: ("ifAtMost", "vVL"), 0x0C: ("set", "vV"), 0x0D: ("add", "vV"),
    0x0E: ("subtract", "vV"), 0x0F: ("multiply", "vV"), 0x10: ("divide", "vV"), 0x11: ("random", "v"), 0x12: ("quotient", "vv"),
    0x13: ("getTarget", "va"), 0x14: ("putTarget", "va"), 0x15: ("getOwn", "va"), 0x16: ("and", "vV"), 0x17: ("or", "vV"),
    0x18: ("xor", "vV"), 0x19: ("absolute", "v"), 0x1A: ("negate", "v"), 0x1B: ("sign", "v"), 0x1C: ("getRound", "v"),
    0x1D: ("clear", ""), 0x1E: ("special", "b"), 0x1F: ("element", "w"), 0x20: ("critical", "bb"), 0x21: ("strike", "wVb"),
    0x22: ("magic", "wVb"), 0x23: ("hurt", "V"), 0x24: ("change", "cVb"), 0x25: ("percent", "cb"), 0x26: ("cure", "sb"),
    0x27: ("inflict", "sb"), 0x28: ("attack", ""), 0x29: ("defend", ""), 0x2A: ("escape", ""), 0x2B: ("useItem", "w"),
    0x2C: ("cast", "b"), 0x2D: ("call", "b"), 0x2E: ("kind0D", ""), 0x2F: ("countDead", "v"), 0x30: ("countSide", "v"),
    0x31: ("crash31", ""), 0x32: ("target", "t"), 0x33: ("crash33", ""), 0x34: ("crash34", ""), 0x35: ("message", "b"),
    0x36: ("messageIfFailed", "b"), 0x37: ("weapon", ""), 0x38: ("crash38", ""), 0x39: ("crash39", ""), 0x3A: ("crash3A", ""),
    0x3B: ("crash3B", ""), 0x3C: ("addIntelligence", ""), 0x3D: ("animation", "b"), 0x3E: ("capsuleSkill", "b"),
    0x3F: ("ifKnown", "bL"), 0x40: ("getKnown", "v"), 0x41: ("announce", ""), 0x42: ("library", "w"), 0x43: ("return", ""),
    0x44: ("setTimer", "bb"), 0x45: ("getTimer", "vb"), 0x46: ("ifTimerOver", "bL"), 0x47: ("text", "V"), 0x48: ("endText", ""),
    0x49: ("waitText", ""), 0x4A: ("wait", "b"), 0x4B: ("resultsDrained", ""), 0x4C: ("results", "b"), 0x4D: ("dropDead", ""),
    0x4E: ("getActor", "va"), 0x4F: ("cancel", ""), 0x50: ("sameTargets", ""), 0x51: ("throwBack", ""), 0x52: ("mark52", ""),
    0x53: ("castFree", "b"), 0x54: ("castSilent", "b"), 0x55: ("divideUnsigned", "vV"), 0x56: ("textTime", "V"),
    0x57: ("ifWearing", "wb"), 0x58: ("clearParty", ""), 0x59: ("clearEnemies", ""), 0x5A: ("effect", "b"), 0x5B: ("noVictory", ""),
    0x5C: ("lastBreath", ""),
}
CODES = {name: (code, form) for code, (name, form) in COMMANDS.items()}
# behind these the script does not go on
FINAL = {"end", "goto", "return", "cancel", "crash02", "crash31", "crash33", "crash34", "crash38", "crash39", "crash3A", "crash3B"}

STATUS = ["poison", "seal", "death", "paralysis", "confusion", "sleep", "mirrorWeapon", "mirrorMagic"]
SLOTS = ["hp", "mp", "maxHp", "maxMp", "attack", "defense", "strength", "agility", "intelligence", "guts", "magicResistance"]
ATTRIBUTES = dict(enumerate(SLOTS + ["ip", "level"] + [n + "Bonus" for n in SLOTS[4:]] + ["status"]))
ATTRIBUTES.update({0x80: "missingHp", 0x81: "missingHpShare", 0x82: "missingMp", 0x83: "missingMpShare"})
TARGETS = ["same", "oneOpponent", "lowest", "highest", "side", "allLiving", "self", "oneOwn", "oneHero", "crash9"]


def _variables():
    """{number: name}. 0-F of the script, 10 its result, 20-62 words of the action, 80 on those of the fighter."""
    out = {n: "v%d" % n for n in range(16)}
    out[0x10] = "result"
    out.update({n: "work%02X" % n for n in range(0x11, 0x20)})
    first = ["actor", "targets", "protection", "kind", "argument", "special", "flags", "elements", "criticalChance", "criticalFactor"]
    out.update({0x20 + i: n for i, n in enumerate(first)})
    for i, n in enumerate(SLOTS):
        out[0x2A + 3 * i], out[0x2B + 3 * i], out[0x2C + 3 * i] = n, n + "Range", n + "Percent"
    # the word at +$4A is maxHp's third of the last slot and the word behind it: the chances begin at +$5C
    for i, n in enumerate(STATUS):
        out[0x4E + 2 * i], out[0x4F + 2 * i] = "inflict." + n, "cure." + n
    out.update({0x5E: "extraAttack", 0x5F: "resistance", 0x60: "work60", 0x61: "marks"})
    out.update({0x80 + n: "own%d" % n for n in range(8)})
    return out


VARIABLES = _variables()
_BACK = {}
for _names in ({k: v for k, v in VARIABLES.items()},):
    for _k, _v in _names.items():
        if _v in _BACK:
            raise AssertionError("two variables named " + _v)
        _BACK[_v] = _k


def _var_text(n):
    return VARIABLES.get(n, "var%02X" % n)


def number(text, high=0xFFFF, low=0):
    t = text.strip()
    try:
        n = -number(t[1:], -low) if t.startswith("-") and low < 0 else int(t[1:], 16) if t.startswith("$") else int(t, 10)
    except ValueError:
        raise StatError("not a number: '%s'" % text) from None
    if not low <= n <= high:
        raise StatError("%s is not in %d to %d" % (text, low, high))
    return n


def _var_number(text):
    if text in _BACK:
        return _BACK[text]
    m = re.fullmatch(r"var([0-9A-F]{2})", text)
    if not m:
        raise StatError("no variable '%s'" % text)
    return int(m.group(1), 16)


def _pick(table, text):
    names = table if isinstance(table, dict) else dict(enumerate(table))
    for k, v in names.items():
        if v == text:
            return k
    return number(text, 0xFF)


def step(data, i):
    """The command at i: (name, [(form, value)], index behind it)."""
    if i >= len(data):
        raise StatError("the script runs over the end of its record")
    if data[i] not in COMMANDS:
        raise StatError("no command $%02X" % data[i])
    name, form = COMMANDS[data[i]]
    args, i = [], i + 1
    for f in form:
        if f in "wVL":
            args.append((f, u16(data, i)))
            i += 2
            continue
        if i >= len(data):
            raise StatError("the script runs over the end of its record")
        args.append((f, data[i]))
        i += 1
        if f == "t" and args[-1][1] in (2, 3):
            if i + 3 > len(data):
                raise StatError("the script runs over the end of its record")
            args += [("a", data[i]), ("b", data[i + 1]), ("b", data[i + 2])]
            i += 3
    return name, args, i


def reach(data, entries):
    """{index: (name, args, next)} of every command the entries lead to."""
    seen, todo = {}, list(entries)
    while todo:
        i = todo.pop()
        while i not in seen:
            seen[i] = step(data, i)
            name, args, after = seen[i]
            todo += [v for f, v in args if f == "L"]
            if name in FINAL:
                break
            i = after
    return seen


def _arg_text(form, value, labels):
    if form == "L":
        return labels[value]
    if form == "v":
        return _var_text(value)
    if form == "V":
        return _var_text(value & 0xFF) if value & 0x8000 else str(value)
    if form == "a":
        return ATTRIBUTES.get(value, "$%02X" % value)
    if form in "cst":
        names = {"c": SLOTS, "s": STATUS, "t": TARGETS}[form]
        return names[value] if value < len(names) else "$%02X" % value
    return str(value)


def text(data, start, entries, notes=None):
    """Lines of the scripts in data[start:]; entries: {index: label}. notes(name, args) -> comment or ''."""
    seen = reach(data, entries)
    lines, i, dead = {}, start, set()
    while i < len(data):                      # what nothing leads to is written as well, as commands if it can be read as such
        if i not in seen:
            j = i
            while j < len(data) and j not in seen:
                try:
                    cmd = step(data, j)
                except StatError:
                    cmd = None
                if cmd is None or cmd[2] > len(data) or any(k in seen for k in range(j + 1, cmd[2])):
                    lines[j] = ("bytes", [("b", data[j])], j + 1)
                else:
                    lines[j] = cmd
                dead.add(j)
                j = lines[j][2]
            i = j
        else:
            lines[i] = seen[i]
            i = seen[i][2]
    labels = dict(entries)
    targets = sorted({v for _n, a, _x in lines.values() for f, v in a if f == "L"} - set(labels))
    for n, t in enumerate(targets):
        labels[t] = "l%d" % (n + 1)
    lost = [t for t in labels if t not in lines]
    if lost:
        raise StatError("a jump into the middle of a command, to %d" % lost[0])
    out, was = [], False
    for i in sorted(lines):
        name, args, _after = lines[i]
        if i in dead and not was:
            out.append("  ; nothing leads to the following")
        was = i in dead
        if i in labels:
            out.append(labels[i] + ":")
        line = "  %-15s %s" % (name, ", ".join(_arg_text(f, v, labels) for f, v in args))
        note = notes(name, args) if notes else ""
        out.append((line.ljust(40) + " ; " + note if note else line).rstrip())
    return out


def assemble(lines, start):
    """[(where, line)] -> (bytes, {label: index}); start = index of the first byte in the record."""
    out, labels, fixes = bytearray(), {}, []
    for where, line in lines:
        try:
            if line.endswith(":"):
                name = line[:-1].strip()
                if name in labels:
                    raise StatError("label '%s' twice in one record" % name)
                labels[name] = start + len(out)
                continue
            word, _, rest = line.partition(" ")
            args = [a.strip() for a in rest.split(",")] if rest.strip() else []
            if word == "bytes":
                out += bytes(number(a, 0xFF) for a in args)
                continue
            if word not in CODES:
                raise StatError("no command '%s'" % word)
            code, form = CODES[word]
            out.append(code)
            if form == "t":
                mode = _pick(TARGETS, args[0]) if args else 0
                form = "tabb" if mode in (2, 3) else "t"
            if len(args) != len(form):
                raise StatError("%s takes %d values, not %d" % (word, len(form), len(args)))
            for f, a in zip(form, args):
                if f == "L":
                    fixes.append((len(out), a, where))
                    out += b"\0\0"
                elif f == "V" and not re.match(r"[-$\d]", a):
                    out += (0x8000 | _var_number(a)).to_bytes(2, "little")
                elif f == "V":
                    out += number(a, 0x7FFF).to_bytes(2, "little")
                elif f == "w":
                    out += number(a).to_bytes(2, "little")
                elif f == "v":
                    out.append(_var_number(a))
                elif f == "b":
                    out.append(number(a, 0xFF))
                else:
                    out.append(_pick({"a": ATTRIBUTES, "c": SLOTS, "s": STATUS, "t": TARGETS}[f], a))
        except StatError as e:
            raise StatError("%s: %s" % (where, e)) from None
    for at, label, where in fixes:
        if label not in labels:
            raise StatError("%s: no label '%s' in this record" % (where, label))
        out[at:at + 2] = labels[label].to_bytes(2, "little")
    return bytes(out), labels
