"""make.py -- writes the job lists of this directory from the tables of the ROM and from the rules below.

    python tools/emu/joblists/make.py
    python tools/emu/joblists/make.py facts          maps without content, maps no exit leads to, monsters that no battle has

story.jsonl     the input scripts from power-on
saved.jsonl     inputs/load.inp and inputs/menus.inp with the example save (tools/game/saveslot.py example), for the original only
maps.jsonl      each of the 242 maps, entered at a square where an exit of another map puts the party, then the input profile `visit`; a second time from
                another square where there is one; a third time with story flags by chance
commands.jsonl  each kind of command of the event scripts that a map uses, twice: the game's own script, from this command on, on its own map
bosses.jsonl    each of the 39 battles of the story
groups.jsonl    each of the 192 groups of monsters
monsters.jsonl  each of the 224 monsters alone
spells.jsonl    each spell in a battle, and the ones for the menu
skills.jsonl    each skill of a thing worn (IP), by somebody who can wear it
things.jsonl    each thing that can be used, in a battle or in the menu; each way to strike with a weapon; defence, escape, change of places
shops.jsonl     each shop, inn and church, by the game's own command
tools.jsonl     the tools (arrow, fire arrow, bomb, hammer, hook) in Maxim's hand ($0C1F), used on maps with puzzles
menu.jsonl      each page of the menu, saving, the page of the capsule monsters, the page that a held Start and Select open at power-on
cave.jsonl      the Ancient Cave
casino.jsonl    the games of chance, with coins, played three ways
capsules.jsonl  the page of the capsule monsters, feeding, and a fight with each of the seven

The lists are tracked; docs/emulator-runs.md says how they are run.
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path[:0] = [os.path.join(ROOT, "tools", "game")]
import events                                                   # noqa: E402
import mapdata                                                  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
STATES = "build/cmp/states/base/"
MAPS = events.MAPS
RUNS = {"runs": True}


def offset(a):
    return (a >> 16 & 0x7F) << 15 | a & 0x7FFF


class Rom:
    def __init__(self):
        with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
            self.d = f.read()
        self.ev = events.Events()
        self.entries = mapdata.entries(self.d)

    def word(self, a, i=0):
        p = offset(a) + 2 * i
        return self.d[p] | self.d[p + 1] << 8

    def item(self, n):
        """81:F1C5: a record at 96:CF69 has nine bytes, 32 bits for the words that are there, and these words -> (bytes, {number: word})"""
        p = offset(0x96CF69) + self.word(0x96CF69, n)
        have, words, at = int.from_bytes(self.d[p + 9:p + 13], "little"), {}, p + 13
        for k in range(32):
            if have >> k & 1:
                words[k], at = self.d[at] | self.d[at + 1] << 8, at + 2
        return self.d[p:p + 9], words



THINGS = 0x1AC                                                   # behind them only treasures and keys
SPELLS = 38
GROUPS, BATTLES, MONSTERS = 192, 39, 224


def job(i, action, frames, require, state="party", runs=True, **more):
    d = {"id": i, "state": STATES + state + ".mss"}
    if action:
        d["action"] = action
    d.update({"frames": frames, "set": "forced"}, **more)
    d["require"] = require + [RUNS if runs else {"exec": "80:8000"}]
    return d


def at(rom, m, k=0):
    """Where an exit puts the party; a map without one has places for the scripts, and the Ancient Cave has neither"""
    e = rom.entries.get(m) or [p[1:] for p in mapdata.MapData(rom.d, m).places] or [(16, 16)]
    return list(e[k % len(e)][:2])


def story_jobs():
    for n, frames, req in (("start", 2700, [{"control": True}]), ("explore", 7200, [{"map": "03"}, {"moved": 4}]), ("save", 4000, [{"exec": "80:9184"}])):
        yield {"id": "input_" + n, "inputs": "inputs/%s.inp" % n, "frames": frames, "set": "legit", "require": req}


def saved_jobs():
    for n, frames, req in (("load", 1250, [{"map": "04"}, {"exec": "80:914B"}, {"moved": 1}]), ("menus", 6400, [{"exec": "80:914B"}, {"map": "04"}, {"control": True}])):
        yield {"id": "input_" + n, "inputs": "inputs/%s.inp" % n, "sram": "build/example.srm", "frames": frames, "set": "legit", "require": req}


# maps that the profile leaves at once by the exit it came in by
INSIDE = {0xEF, 0x02, 0x2C, 0x2E, 0x30, 0x39, 0x3B, 0x64, 0x65, 0x70, 0x8D, 0x90, 0x94, 0x95, 0xA0, 0xAF, 0xB3, 0xB8, 0xC0, 0xC8, 0xC9, 0xCD, 0xD0, 0xD1, 0xD3, 0xD5, 0xE1, 0xF1}
# maps where the party does not take two steps in the time: a scene or a battle begins at once, or the square is closed in or at the exit
STILL = {0x02, 0x2C, 0x64, 0x8D, 0x90, 0xA0, 0xAF, 0xC0, 0xC8, 0xC9, 0xCD, 0xD0, 0xD5, 0xF1}


def map_jobs(rom):
    for m in range(MAPS):
        e = rom.entries.get(m, ())
        for k in range(3):
            a = {"warp": "%02X" % m, "at": at(rom, m, {0: 0, 1: len(e) - 1, 2: m}[k])}
            if k == 1 and len(e) < 2:
                continue
            if k == 2:
                r = random.Random(m)
                a["poke"] = {"7E077E": bytes(r.randrange(256) & r.randrange(256) for _ in range(28)).hex().upper()}
            yield job("map_%02X%s" % (m, " bm"[k].strip()), a, 700, [{"map": "%02X" % m}] * (m != 0xBE or k < 2) + [{"moved": 2}] * (k == 0 and m > 1 and m not in STILL),
                      profile="visit", profile_opt={"stay": True} if m in INSIDE and k == 0 else {}, seed=m + 256 * k, input_after=40)


COMMANDS = 0x80CA14


def command_jobs(rom):
    """A command that stands inside of a text (a new line, `choose` ...) cannot begin a script: its job starts with the command that opens the text.
    A text said by a person ($13) needs that person on the map, and many come only in the course of the scene. So such a text is taken only
    if there is no other, and then once."""
    where = {}
    for m in range(MAPS):
        for t, n, a in rom.ev.entries(m):
            places = rom.ev.walk_texts(a, rom.ev.base(m))
            for p, (c, b, first) in places.items():
                said = p != first and places[first][0] == 0x13
                found = where.setdefault((c, b[1]) if c == 0x5B else (c,), {})
                if m not in found or found[m][0] > said:
                    found[m] = said, first
    for c in sorted(where):
        ms = sorted((m, first) for m, (said, first) in where[c].items() if not said)
        ms = ms or sorted((m, first) for m, (said, first) in where[c].items())[:1]
        for k, (m, p) in enumerate(ms[:1] + ms[-1:] if len(ms) > 1 else ms):
            i = "command_%s%s" % ("_".join("%02X" % v for v in c), "b" * k)
            yield job(i, dict({"warp": "%02X" % m, "at": at(rom, m), "command": "%06X" % p}, **({"from": "00"} if m == 0xF0 else {})), 800, [{"map": "%02X" % m}, {"exec": "80:%04X" % rom.word(COMMANDS, c[0])}],
                      profile="keys", seed=c[0] + k, input_after=90, runs=not (m == 2 and c in ((0x57,), (0x5B, 3))))


def battle_jobs(rom):
    for n in range(BATTLES):
        yield job("battle_%02X" % n, {"battle": n}, 1500, [{"formation": n}], profile="fight", seed=n, input_after=90,
                  repoke=[[a, "8403"] for a in ("7E0BBE", "7E0C7C", "7E0D3A", "7E0DF8")])
    weak = {"0": {"level": 5, "hp": 1, "mp": 0, "stat": 5}}
    yield job("lost_story", {"heroes": weak, "battle": 0}, 1500, [{"formation": 0}, {"ram": [["7FF8A2", "FF", "01"]]}], "control", runs=False, profile="fight",
              profile_opt={"attack": True}, input_after=90)
    yield job("lost_encounter", {"heroes": weak, "warp": "6E", "at": at(rom, 0x6E)}, 1200, [{"ram": [["7FF8A2", "FF", "01"]]}, {"exec": "83:ACEF"}], "control",
              profile="visit", profile_opt={"stay": True}, seed=3, input_after=90)


HARD = {23, 121, 147, 211}                                       # the party hits them seldom
FLEE = {116, 120, 124, 127}                                      # the monster of the group runs away before it is hit


def group_jobs(rom):
    for n in range(GROUPS):
        yield job("group_%03d" % n, {"group": n}, 1200, [{"of_group": n}] + [{"hurt": 1}] * (n not in FLEE), profile="fight", profile_opt={"attack": True}, seed=n, input_after=90)


def monster_jobs(rom):
    for n in range(MONSTERS):
        yield job("monster_%03d" % n, {"foes": [n]}, 2400 if n in HARD else 900, [{"fight": n}, {"hurt": 1}], profile="fight", profile_opt={"attack": True}, seed=n, input_after=90)


HERO = {"level": 60, "hp": 900, "mp": 250, "stat": 150, "ip": 255}


def alone(i, keys, hero, does, who=0, bag=None, frames=900, foes=30, **more):
    """One figure (with Maxim before it, who strikes) in a battle, a choice by the buttons"""
    party, first = ([0], "- A - ") if who == 0 else ([0, who], "- A - A A ")
    heroes = {"0": dict(HERO), str(who): dict(HERO, **hero)}
    return job(i, {"heroes": heroes, "party": party, "group": foes, "bag": bag or {"2": 9}}, frames, [does if isinstance(does, dict) else {"does": does}], "control",
               profile="walk", profile_opt={"to": [["press", first + keys, 20]]}, input_after=100, **more)


def spell_jobs(rom):
    for n in range(SPELLS):
        if not rom.d[offset(0x95FA5B) + rom.word(0x95FA5B, n) + 8] & 0x80:           # not for a battle: Warp and Escape
            continue
        yield alone("spell_%02X" % n, "Up>A - A - A A A", {"spells": "%02X" % n}, "spell %02X" % n)
    for n in range(SPELLS):
        yield job("spell_menu_%02X" % n, {"heroes": {"0": dict(HERO, hp=100, spells="%02X" % n)}}, 500, [{"exec": "82:8000"}], "control",
                  profile="keys", profile_opt={"keys": "- X - Right Left Down A - A - A - A - A - B - B B B", "gap": 14}, input_after=10)


SLOT = {0x01: 0, 0x02: 1, 0x04: 2, 0x08: 3, 0x10: 4, 0x20: 5}


def wearable(rom):
    """[(thing, place, first figure that can wear it, words)]"""
    for n in range(THINGS):
        b, w = rom.item(n)
        if b[0] & 2 and b[7] in SLOT and b[8] & 0x7F:
            yield n, SLOT[b[7]], next(h for h in range(7) if b[8] >> h & 1), w


def skill_jobs(rom):
    seen = set()
    for n, slot, who, words in wearable(rom):
        ip = words.get(15)
        if ip and ip not in seen:
            seen.add(ip)
            wear = ["0"] * 6
            wear[slot] = "%X" % n
            yield alone("ip_%02X" % ip, "Down>A - " + "Down " * slot + "A - A - A A", {"wear": wear}, {"spent": 1, "why": "nothing else that is worn has a skill"}, who)


def thing_jobs(rom):
    ways = set()
    for n in range(THINGS):
        b, w = rom.item(n)
        if b[0] & 0x80:
            yield alone("thing_%03X" % n, "Left>A - A - A A A", {}, "thing %02X" % n, bag={"%X" % n: 3})
        if b[0] & 0x50:
            yield job("use_%03X" % n, {"heroes": {"0": dict(HERO, hp=100)}, "bag": {"%X" % n: 3}}, 500, [{"exec": "82:8000"}], "control",
                      profile="keys", profile_opt={"keys": "- X - A - A - A - A - A - B B B B", "gap": 14}, input_after=10)
        if b[7] == 1 and b[8] & 0x7F and w.get(13) not in ways:
            ways.add(w.get(13))
            who = next(h for h in range(7) if b[8] >> h & 1)
            yield alone("strike_%02X" % (w.get(13) or 0), "A - A A", {"wear": ["%X" % n, "0", "0", "0", "0", "0"]}, "attack", who)
    yield alone("defend", "Right>A - A", {}, "defend")
    yield job("escape", {"group": 30}, 900, [{"does": "escape"}], profile="walk", profile_opt={"to": [["press", "- Down>A - A", 20]]}, input_after=100)
    yield job("places", {"group": 30}, 900, [{"fight": True}], profile="walk", profile_opt={"to": [["press", "- Up>A - A - Right A - A - Down A - A A A", 20]]}, input_after=100)


SHOP_KEYS = "- - A - A - Up A - B - B Down A - A - A - B - B Down A - A - A - B B Down Down A A - A - A B B B B B"


def shop_jobs(rom):
    seen = set()
    for m in range(MAPS):
        for t, n, a in rom.ev.entries(m):
            for p, (c, b) in sorted(rom.ev.walk(a, rom.ev.base(m)).items()):
                if c == 0x18 and b[1] not in seen:
                    seen.add(b[1])
                    yield job("shop_%02X" % b[1], {"warp": "%02X" % m, "at": at(rom, m), "command": "%06X" % p}, 1000, [{"map": "%02X" % m}, {"exec": "82:D69C"}],
                              profile="keys", profile_opt={"keys": SHOP_KEYS}, seed=b[1], input_after=120)


PUZZLES = ("0A", "0B", "0C", "28", "12", "18", "1A", "1B", "21", "23", "2A", "33", "3B", "3D", "49", "4A", "52", "5D", "67", "70", "72", "77", "7E", "90", "A3", "B2",
           "C7", "BC", "D5", "E0")
TOOL_THINGS = (0x1A9, 0x1AA, 0x1A8, 0x1AB, 0x1A7)
TOOL_USED = {0x1A9: "83:C29B", 0x1AA: "83:C28A", 0x1A8: "83:C2B6", 0x1AB: "83:C291", 0x1A7: "83:C2A2"}        # 83:C24F goes there by byte 1 of the thing


def tool_jobs(rom):
    for i, m in enumerate(PUZZLES):
        t = TOOL_THINGS[i % 5]
        n = int(m, 16)
        yield job("tool_%s_%03X" % (m, t), {"poke": {"7E0C1F": "%02X01" % (t & 0xFF)}, "bag": {"%X" % t: 1, "2": 9}, "warp": m, "at": at(rom, n, i)}, 1200,
                  [{"map": m}, {"exec": TOOL_USED[t]}],
                  profile="visit", profile_opt={"keys": "Y B Y L R", "stay": True}, seed=i + 40 * (m == "E0"), input_after=40)


PAGES = {"item": "A - A - A - A - B - Right A - A - B - Right A - B B B", "spell": "Down A - A - A - A - B - Down A - B - Right A - B B B",
         "capsule": "Down Down A - A - A - B - B B B", "equip": "Down Down Down A - A - A - Down A - B - Down A - A - R - A - B - B B B",
         "status": "Right A - A - Right - R - Down - A - B - B B B", "change": "Right Down A - A - Right A - A - Down A - A - B B B B",
         "scenario": "Right Down Down Down A - A - Down A - Right - Down - A - B - B B B",
         "config": "Right Down Down A - A - Right - Down A - Right - Down Right - Down Left - Down Right A - B - B B B"}


def menu_jobs(rom):
    for name, keys in PAGES.items():
        for k in range(2):
            yield job("menu_%s%s" % (name, "b" * k), {"poke": {"7E091E": "FFFFFFFF"}} if name == "scenario" else None, 900, [{"exec": "82:8000"}], profile="keys", profile_opt={"keys": "- X - " + keys, "gap": 16 + 8 * k}, seed=k)
    yield job("menu_save", {"event": [3, 0x52]}, 1000, [{"exec": "80:9184"}], profile="keys",
              profile_opt={"keys": "- - A - - - A - - - A - - - A - - - B - - - Down A - - A - - Down A - A - - B B B", "gap": 24}, input_after=60)
    yield {"id": "boot_page", "inputs": "inputs/boot_page.inp", "frames": 1500, "set": "legit", "require": [{"exec": "80:80C9"}]}


def casino_jobs(rom):
    """The games: shop numbers F0-F7 (84:A689). $0B55: coins."""
    at_ = {int(j["id"][5:], 16): j["action"] for j in shop_jobs(rom)}
    for n in range(0xF0, 0xF8):
        for k, keys in enumerate(("- - " + "A - " * 90, "- - " + "A A - Right A - Down A A - " * 25, "- - " + "Up A - Left A A - A Down A - - " * 22)):
            yield job("game_%02X%s" % (n, "abc"[k]), dict(at_[n], poke={"7E0B55": "102700"}), 3000, [{"exec": "84:%04X" % GAMES[n - 0xF0]}], profile="keys", seed=k,
                      profile_opt={"keys": keys, "gap": 10 + 4 * k}, input_after=120)


GAMES = (0xA705, 0xC826, 0xDA9B, 0xF38A, 0xB827, 0xF38A, 0xF38A, 0xDA9B)
CAPSULES = {"7E11BB": "01" * 7, "7E11A3": "0301", "7E0A7F": "07",               # all seven are there, one of them is with the party,
            "7E10ED": "05", "7FF1A3": "05" * 7}                                   # and each has a level: with level 0 the game counts its growth round 65,536 times
CAPSULE_PAGE = "- X - - Down Down A " + "- " * 45


def capsule_jobs(rom):
    food = {"%X" % n: 20 for n in range(1, 0x30)}
    for k, keys in enumerate(("A - " + "A - " * 30, "A - A - Right A A - A - " + "Down A - A - " * 14, "Right Right A - - A Down A Right A - - Start - A - B - - B")):
        yield job("capsule_page_%d" % k, {"poke": CAPSULES, "bag": food}, 1900, [{"exec": "82:8000"}], profile="walk", profile_opt={"to": [["press", CAPSULE_PAGE + keys, 14]]})
    alone_ = {"0": {"level": 5, "hp": 900, "mp": 0, "stat": 5}}                # one weak figure, weak monsters: the capsule monster lives to have its turn
    for n in range(7):
        yield job("capsule_fight_%d" % n, {"heroes": alone_, "poke": CAPSULES, "warp": "28", "at": at(rom, 0x28)}, 5000, [{"fight": True}, {"does": "capsule"}], "control", profile="visit", seed=n + 12 * (n == 2),
                  profile_opt={"stay": True, "to": [["press", CAPSULE_PAGE + "Right A - - " + "Right " * n + "A - - B - - - B - - - B - - - B - -", 20]]}, input_after=60)


def cave_jobs(rom):
    """$7FE696 is the floor; with another map than 00 before it, F0 is laid out anew by chance (83:B254). From the world map one comes into the
    room in front, where the things are taken away (84:878A)."""
    for k, floor in enumerate((1, 2, 7, 15, 24, 33, 42, 51, 60, 69, 78, 87, 96, 98)):
        yield job("cave_%02d" % floor, {"poke": {"7FE696": "%02X" % floor}, "warp": "F0", "at": [8, 20]}, 1500,
                  [{"map": "F0"}, {"ram": [["7FE696", "FF", "%02X" % floor]]}], profile="visit", profile_opt={"stay": True} if k % 2 else {}, seed=k, input_after=60)
    yield job("cave_entry", {"warp": "F0", "at": [8, 20], "from": "00"}, 1600, [{"exec": "84:878A"}, {"ram": [["7FE696", "FF", "01"]]}], profile="walk",
              profile_opt={"to": [["person", 0x51], ["press", "- A - A - A - A - A - A", 20], ["press", "Up Up Up Up - - - - - - Up Up Up Up Up Up", 24]]}, input_after=60)


def write(name, jobs):
    jobs = list(jobs)
    ids = [j["id"] for j in jobs]
    if len(set(ids)) != len(ids):
        raise SystemExit("%s: an id twice" % name)
    with open(os.path.join(HERE, name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")
    print("%-10s %4d jobs %7d frames" % (name, len(jobs), sum(j["frames"] for j in jobs)))


def facts(rom):
    place = lambda m: rom.d[offset(0x878010) + 8 * m:][:6]                                                     # noqa: E731
    empty = [m for m in range(MAPS, 0x100) if place(m) == place(0xFF)]
    print("maps %02X-%02X: all begin with the same three addresses; none of the %d maps before them has these" % (empty[0], empty[-1], sum(place(m) != place(0xFF) for m in range(MAPS))))
    print("no exit leads to map", " ".join("%02X" % m for m in range(MAPS) if not rom.entries.get(m)))
    there = set(rom.d[offset(0x97BE93):][:8 * GROUPS])
    for n in range(BATTLES):
        there |= set(rom.d[offset(0x97C53D) + rom.word(0x97C53D, n):][:6])
    print("monsters in no group and in no battle of the story:", " ".join(str(n) for n in range(MONSTERS) if n not in there))


def main():
    rom = Rom()
    if sys.argv[1:] == ["facts"]:
        return facts(rom)
    for name, jobs in (("story", story_jobs()), ("saved", saved_jobs()), ("maps", map_jobs(rom)), ("commands", command_jobs(rom)), ("bosses", battle_jobs(rom)),
                       ("groups", group_jobs(rom)), ("monsters", monster_jobs(rom)), ("spells", spell_jobs(rom)), ("skills", skill_jobs(rom)), ("things", thing_jobs(rom)), ("shops", shop_jobs(rom)),
                       ("tools", tool_jobs(rom)), ("menu", menu_jobs(rom)), ("cave", cave_jobs(rom)), ("casino", casino_jobs(rom)), ("capsules", capsule_jobs(rom))):
        write(name, jobs)


if __name__ == "__main__":
    main()
