"""Which range of the ROM comes from which file in assets/stats/, and both ways between them."""
import os

import stattables as T
from statscript import StatError, number
from stattables import Fields, Rows, quote, read_fields, show_fields
from snesdis import profile
from snesdis.c816 import to_off

VALUES = ["maxHp", "maxMp", "strength", "agility", "intelligence", "guts", "magicResistance"]
CAPSULE_VALUES = ["maxHp", "strength", "agility", "intelligence", "guts", "magicResistance"]
EQUIPMENT = ["weapon", "armor", "shield", "helmet", "ring", "jewel", "tool"]
NAME_LENGTH = 6


class Heroes:
    """Hero number, new game: what 85:B2A1 (with a name and equipment) or 85:B395 (with permanent values) gives each of the seven."""
    kind = "hero"

    def __init__(self, at, end, label, file, story):
        self.at, self.end, self.label, self.file, self.story = at, end, label, file, story
        self.notes = "What a new game begins with." if story else "What the second kind of new game begins with: values are added to those of level 1."

    data = T.Table.data
    PARTY = [("count", "b"), ("members", "b4"), ("gold", "w"), ("coins", "w")]
    PERMANENT = ["maxHp", "maxMp", "attack", "defense", "strength", "agility", "intelligence", "guts", "magicResistance"]

    def extract(self, rom, names):
        data, at, out = self.data(rom), 0, []
        if self.story:
            out += ["", "party"] + show_fields(self.PARTY, data)
            at, bag = 9, []
            while T.u16(data, at):
                v = T.u16(data, at)
                bag.append("%d x%d" % (v & 0x1FF, v >> 9))
                at += 2
            at += 2
            out.append("  bag = " + ", ".join(bag))
        for n in range(7):
            out += ["", "hero %d" % n]
            if self.story:
                out += show_fields([("name", "s%d" % NAME_LENGTH)], data, at)
                at += NAME_LENGTH
            out += show_fields([("level", "w"), ("unknown_94", "w")], data, at)
            at += 4
            stop = data.index(0xFF, at)
            out.append("  spells = %s%s%s" % (" ".join(map(str, data[at:stop])), T.NOTE, ", ".join(names["spell"].get(v, "?") for v in data[at:stop])))
            at = stop + 1
            layout = [("exp", "t")] + [(e, "w") for e in (EQUIPMENT if self.story else self.PERMANENT)] + [("ip", "b")]
            for (name, form), line in zip(layout, show_fields(layout, data, at)):
                item = int(line.split("= ")[1])
                out.append(line + (T.NOTE + names["item"].get(item, "?") if name in EQUIPMENT and item else ""))
            at += sum(T.size(form) for _n, form in layout)
        if at != len(data):
            raise StatError("%s: %d bytes are left over" % (self.file, len(data) - at))
        return out

    def build(self, records):
        out, want = b"", 0
        for r in records:
            f = Fields(r)
            if self.story and not want and not out:
                if f.kind != "party":
                    raise StatError("%s: 'party' comes first" % f.where)
                out = read_fields(self.PARTY, f)
                text, where = f.raw("bag")
                for one in filter(None, (x.strip() for x in text.split(","))):
                    item, _, many = one.partition(" x")
                    try:
                        out += (number(item, 0x1FF, 1) | number(many, 99, 1) << 9).to_bytes(2, "little")
                    except StatError as e:
                        raise StatError("%s: 'item xNumber': %s" % (where, e)) from None
                out += b"\0\0"
                f.done()
                continue
            if f.kind != "hero" or f.numbers != [want]:
                raise StatError("%s: 'hero %d' comes next" % (f.where, want))
            want += 1
            if self.story:
                out += f.get("name", "s%d" % NAME_LENGTH)
            out += f.get("level", "w") + f.get("unknown_94", "w")
            text, where = f.raw("spells")
            spells = bytes(number(v, 0xFE) for v in text.split())
            if len(spells) > 36:
                raise StatError("%s: a hero knows 36 spells at most" % where)
            layout = [("exp", "t")] + [(e, "w") for e in (EQUIPMENT if self.story else self.PERMANENT)] + [("ip", "b")]
            out += spells + b"\xFF" + read_fields(layout, f)
            f.done()
        if want != 7:
            raise StatError("%s: seven heroes" % self.file)
        return out


class Growth:
    """97:B62C: for each hero 14 records of 8 bytes, one for eight levels."""
    def __init__(self):
        self.at, self.end, self.label, self.file = 0x97B62C, 0x97B93C, "Hero_Growth", "hero_growth"
        self.notes = "For each hero and eight levels: sixteenths of a point that each level gives, and expFactor for the experience of the next level."

    data = T.Table.data
    LAYOUT = [("growth", "b7"), ("expFactor", "b")]

    def extract(self, rom, names):
        data, out = self.data(rom), ["", "; the numbers of growth: " + " ".join(VALUES)]
        for i in range(0, len(data), 8):
            hero, part = divmod(i // 8, 14)
            out += ["", "levels %d %d%slevels %d to %d" % (hero, part, T.NOTE, 8 * part, 8 * part + 7)] + show_fields(self.LAYOUT, data, i)
        return out

    def build(self, records):
        out = {}
        for r in records:
            f = Fields(r)
            if f.kind != "levels" or len(f.numbers) != 2 or tuple(f.numbers) in out:
                raise StatError("%s: 'levels hero part'" % f.where)
            out[tuple(f.numbers)] = read_fields(self.LAYOUT, f)
            f.done()
        want = [(h, p) for h in range(7) for p in range(14)]
        if sorted(out) != want:
            raise StatError("hero_growth: 14 parts for each of 7 heroes")
        return b"".join(out[k] for k in want)


def area_layout():
    out = []
    for i in range(1, 6):
        out += [("group%d" % i, "b"), ("share%d" % i, "b")]
    return out


GROUP = ("A group: who may come with whom. The first is the leader, the second may take its place one time in two, the others are company. 255 = none.\n"
         "; 255 in front of another number is a fixed set: that number is the mask of the rows, six enemies follow.")
RANGES = [
    IP := T.IpSkills(),
    Heroes(0x85B2A1, 0x85B395, "Hero_NewGame", "new_game", True),
    Heroes(0x85B395, 0x85B452, "Hero_SecondGame", "second_game", False),
    T.IpEffects(0x95F1EF, 0x95FA5B, "IpSkill_Effects", "ip_effects", "What an IP skill does. The script begins behind the first byte."),
    T.Spells(0x95FA5B, 0x95FF16, "Spell_Records", "spells", "The spells."),
    T.Enemies(0x9685C0, 0x96CF69, "Enemy_Records", "enemies", "The enemies. turn = what one does when it is its turn, struck = what is done to an action that hits it."),
    T.Items(0x96CF69, 0x96FADD, None, "items", "The items. A field that is not there is 0. menu, fight, hit, struck = scripts; effect = number of the effect and 1."),
    T.Library(0x96FADD, 0x96FE3C, "Script_Library", "library", "Scripts that others call with `library`."),
    Growth(),
    Rows(0x97B93C, 0x97B99E, "Hero_Base", "hero_base", "Values of level 1.", "base", [(v, "w") for v in VALUES]),
    Rows(0x97B99E, 0x97B9AC, "Hero_FirstExp", "hero_exp", "Experience for level 2: whole points and 256ths.", "exp", [("points", "b"), ("part", "b")]),
    T.MapGroups(0x97B9AC, 0x97BE93, "Map_Groups", "map_groups", "For each map the group (groups.txt) of each zone. Maps that are not here have none."),
    Rows(0x97BE93, 0x97C493, "Enemy_Groups", "groups", GROUP, "group", [("enemies", "b8")], T.group_note),
    Rows(0x97C493, 0x97C53D, "World_Groups", "world_groups", "For each area of the world map five groups (groups.txt) and their shares.", "area", area_layout()),
    T.Formations(0x97C53D, 0x97CA1D, "Enemy_Formations", "formations", "The fights of the story."),
    T.Capsules(0x97DCB8, 0x97EE9F, "Capsule_Records", "capsules", "The capsule monsters: number = 5 * monster + stage - 1. The lists of skills are numbers in capsule_skills.txt.\n"
               "; growth = rows of capsule_growth.txt for: " + " ".join(CAPSULE_VALUES)),
    T.Shops(0x97EE9F, 0x97F63B, "Shop_Records", "shops", "The shops. more: docs/formats/stats.md."),
    T.CapsuleSkills(0x97F63B, 0x97FC40, "Capsule_Skills", "capsule_skills", "The skills of the capsule monsters."),
    Rows(0xA6F420, 0xA6F518, "Capsule_Growth", "capsule_growth", "Sixteenths of a point for each level; the first number for levels 1 to 15, and so on.", "row", [("growth", "b8")]),
    Rows(0x8EE4CB, 0x8EE4D8, "Capsule_ExpFactors", "capsule_exp", "Factor of the experience for the next level, for levels 0 to 6, 7 to 14, and so on.", "part", [("expFactor", "b")]),
]


def assets_dir():
    top = os.environ.get("LUFIA2_ASSETS")
    return os.path.join(top if top else os.path.join(profile.current().root, "assets"), "stats")


def names_of(rom):
    """{kind: {number: name}} for the comments, from the ROM."""
    out = {}
    for t in RANGES:
        if isinstance(t, (T.Enemies, T.Spells, T.Capsules)):
            data = t.data(rom)
            n = T.size(t.HEAD[0][1])
            out[t.kind] = {i: quote(data[p:p + n].rstrip(b" \0"))[1:-1] for i, p in enumerate(t.pointers(data))}
    at = to_off(0x9EC7E8)
    out["item"] = {i: quote(rom[at + 12 * i:at + 12 * i + 12].rstrip(b" \0"))[1:-1] for i in range(467)}
    data, ptr = IP.records(rom)
    out["ipskill"] = {i: quote(data[p + 6:data.index(0, p + 6)])[1:-1] for i, p in enumerate(ptr)}
    for t in RANGES:
        if isinstance(t, T.CapsuleSkills):
            data = t.data(rom)
            base, skills = to_off(0xA5DF00), {}
            for i, p in enumerate(t.pointers(data)):
                a = base + T.u16(rom, base + 2 * data[p])
                skills[i] = quote(rom[a:rom.index(0, a)])[1:-1]
            out["capsuleskill"] = skills
    out["group"] = {}
    return out


def extract(rom, folder):
    os.makedirs(folder, exist_ok=True)
    names = names_of(rom)
    for t in RANGES:
        lines = ["; %s" % t.notes, "; docs/formats/stats.md tells what the fields mean."] + t.extract(rom, names)
        with open(os.path.join(folder, t.file + ".txt"), "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(lines) + "\n")


def build(folder):
    """{file: bytes}"""
    out = {}
    for t in RANGES:
        path = os.path.join(folder, t.file + ".txt")
        try:
            with open(path, encoding="ascii") as f:
                lines = f.read().split("\n")
        except FileNotFoundError:
            raise StatError("%s is missing" % path) from None
        except UnicodeDecodeError:
            raise StatError("%s: only plain letters" % path) from None
        out[t.file] = t.build(T.parse(lines, t.file + ".txt"))
    return out
