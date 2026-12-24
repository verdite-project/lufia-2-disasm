"""Lufia II for the emulator tools (docs/emulator-runs.md; game.toml [plugins] emulator).

**How an action is started** -- by the game's own machines, at the first frame end where the player has control (`ready`: the
question the game itself asks before it opens the menu, 83:80CD):

- The **event scripts** (interpreter 80:9D00, 128 and more commands by the table at 80:CA14). A script is written to PROGRAM, and the interpreter is
  pointed at it as 83:B727 does it for a script of the map. So flags, party, gold, things, shops and the battles of the story come about as in the game.
- The **exits** of a map: 83:B76E writes the map, the place and how one comes in to $05AE-$05B3 and sets two bits in $05B5; the main loop does the rest.
  The action writes the same cells.

Parts of an action; they are done in this order, each when the player has control again:

    {"poke": {"7E0A8D": "0114"}}     bytes in work RAM (hexadecimal)
    {"heroes": {"0": {"level": 50, "hp": 900, "mp": 200, "stat": 300, "spells": "00 01", "wear": ["39", "A6"]}}}     a figure's record
    {"party": [0, 1, 2, 3]}          command $2B for each who is not there: Maxim 0, Selan 1, Guy 2, Artea 3, Tia 4, Dekar 5, Lexis 6
    {"flags": ["12", "-13"]}         commands $1A, $1B: a story flag set or cleared
    {"gold": 5000}                   command $22
    {"bag": {"1A9": 1}}              this many of a thing (number 1-1D2, hexadecimal), written into the bag
    {"script": "..."}                any commands (hexadecimal; the end is added)
    {"warp": "02", "at": [32, 26], "face": 4}       through an exit to this map (hexadecimal) and place (16 pixels a unit). face: 0 up, 2 right, 4 down, 6 left
    {"then": "..."}                  commands on the new map
    {"event": [3, 82]}               a script of the map that is there now, by table and number (tools/game/events.py entries): 2 story, 3 persons and things, 4 zones
    {"command": "87C48C"}            the scripts from this command in the ROM on (tools/game/events.py uses): shops, saving, fights where the game has them. Commands that
                                     open a page of their own must be started this way: they need a bank of the ROM as data bank, and a script in work RAM has $7E
    {"battle": 5}                    command $53: a battle of the story, by its number
    {"group": 12}                    a battle against a group of monsters (table 97:BE93), as on the world map: command $53 is given, and while the
                                     battle is made ready its kind ($7FF8A3) is changed to the one that takes a group

**Input profiles**: `walk` (see profile_walk). It reads work RAM and presses buttons, nothing else.

**Requirements** beside the generic ones:

    {"map": "25"}                    the map is there with the picture on
    {"control": true}                the player had control after the action ("25": on this map)
    {"moved": 3}                     the party walked that many squares from where it was, on one map
    {"fight": true}                  a battle with monsters is on (a number: against this one)
    {"formation": 5}                 the monsters are those of battle 5 of the story, all of them
    {"hurt": 1}                      the monsters lost that much life, together
    {"flag": "12"}                   the story flag is set ("-12": it is clear)
    {"has": "1A9"}                   the thing is in the bag
    {"runs": true}                   the game did not come to a BRK or start anew
"""
import collections
import json

from snesdis.emu.game import EmuGame, Requirement

W = 0x7E0000
PROGRAM, PROGRAM_MAX = 0x7EEC00, 0x100
MAPS = 0xF2
MAP, MAP_NEXT = 0x05AC, 0x05AE
PLACE_NEXT, KIND_NEXT, HOW_NEXT, CHANGE = 0x05B0, 0x05B2, 0x05B3, 0x05B5
DARK, FADE = 0x0583, 0x0581           # bit 7 of the first: blank; the second is not 0 while the picture gets darker or lighter
NMI_HOOK = 0x006A                     # bank of the program the NMI calls; 0: none
IN_BATTLE = 0x0A13                    # not 0 from the start of a battle to its end
SCRIPT, SCRIPT_STATE = 0x09B7, 0x099B        # address of the next command (3 bytes); bit 7: a script runs
SCRIPT_START = ((0x1254, 0), (0x1255, 0), (0x1256, 0), (0x1259, 0), (0x1D0C1, 0xFF), (0x1D0FF, 0), (SCRIPT_STATE, 0x80))
ENTITIES = 40
SCRIPTS, SPEAKER = 0x099E, 0x09AB      # address of the scripts of the map (3 bytes)
ENTITY_FLAGS, ENTITY_X, ENTITY_Y = 0x0622, 0x06BA, 0x06E2      # a byte for each; the first is the party
FLAGS = 0x077E
PARTY = 0x0A7B                        # 4 numbers, bit 7: nobody
GOLD, BAG, BAG_PLACES = 0x0A8A, 0x0A8D, 96         # 3 bytes; words: thing in bits 0-8, how many in bits 9-15
HEROES, HERO = 0x0BAD, 0xBE
MONSTERS = 0x1345                     # 6 numbers, FF: none
BATTLE_KIND, BATTLE_NUMBER = 0x1F8A3, 0x1F8A4
FORMATIONS = 0x97C53D
PARTS = ("poke", "heroes", "party", "flags", "gold", "bag", "script", "warp", "at", "face", "then", "battle", "group", "event", "command")


def word(w, a):
    return w[a] | w[a + 1] << 8


def le(v, n=2):
    return int(v).to_bytes(n, "little")


def plan(action):
    """The action as a list of stages: ("ram", [(address, bytes)]), ("script", bytes, group or None), ("warp", map, x, y, face), ("event", table, number), ("command", address)."""
    if not action or set(action) - set(PARTS):
        raise ValueError("unknown action %r" % (action,))
    ram, first = [], b""
    for a, h in action.get("poke", {}).items():
        ram.append((int(a, 16), bytes.fromhex(h)))
    for n, v in action.get("heroes", {}).items():
        base = W + HEROES + HERO * int(n)
        level = int(v.get("level", 1))
        ram.append((base + 0x0E, bytes((level,))))
        if "hp" in v:
            ram += [(base + 0x11, le(v["hp"])), (base + 0x51, le(v["hp"]))]
        if "mp" in v:
            ram += [(base + 0x13, le(v["mp"])), (base + 0x53, le(v["mp"]))]
        if "stat" in v:
            ram += [(base + 0x55 + 2 * i, le(min(int(v["stat"]), 199))) for i in range(5)]
        ram.append((base + 0x5F, le(level * 1000, 3) + le(level * 1000 + 900, 3)))
        for i, item in enumerate(v.get("wear", ())):
            ram.append((base + 0x66 + 2 * i, le(int(item, 16))))
        if "spells" in v:
            s = bytes.fromhex(v["spells"])
            ram.append((base + 0x96, s + b"\xFF" * (36 - len(s))))
        first += bytes((0x29, int(n), 0, 0))               # reckons the figure's values anew
    bag = action.get("bag", {})
    if len(bag) > BAG_PLACES:
        raise ValueError("more things than the bag has places")
    for i, (item, n) in enumerate(bag.items()):
        ram.append((W + BAG + 2 * i, le(int(item, 16) | int(n) << 9)))
    for n in action.get("party", ()):
        if not 0 <= n < 7:
            raise ValueError("no figure %r" % (n,))
        if n:
            first += bytes((0x2B, n))
    for f in action.get("flags", ()):
        first += bytes((0x1B if f.startswith("-") else 0x1A, int(f.lstrip("-"), 16)))
    if "gold" in action:
        first += b"\x22" + le(action["gold"])
    first += bytes.fromhex(action.get("script", ""))
    there = bytes.fromhex(action.get("then", ""))
    if "battle" in action:
        there += bytes((0x53, action["battle"]))
    if "group" in action:
        there += b"\x53\x00"
    out = [("ram", ram)] if ram else []
    if first:
        out.append(("script", first + b"\x00", None))
    if "warp" in action:
        n = int(action["warp"], 16)
        if not 0 <= n < MAPS:
            raise ValueError("no map %s" % action["warp"])
        x, y = action["at"]
        out.append(("warp", n, x, y, int(action.get("face", 4))))
    if there:
        out.append(("script", there + b"\x00", action.get("group")))
    if "event" in action:
        t, n = action["event"]
        out.append(("event", int(t), int(n)))
    if "command" in action:
        out.append(("command", int(action["command"], 16)))
    if any(len(s[1]) > PROGRAM_MAX for s in out if s[0] == "script"):
        raise ValueError("the script takes more than %d bytes" % PROGRAM_MAX)
    return out


def monsters(w):
    return [n for n in w[MONSTERS:MONSTERS + 6] if n != 0xFF] if w[IN_BATTLE] else []


# ---- walking, by the pad only
WALLS, WIDTH = 0x4000, 0x05B9         # a byte for each square (bit 0: somebody or something stands there; $10: closed on top; $20: closed on the left), squares in a row
MAP_TABLES = 0xF000                   # the unpacked map; words from +2 on give its tables, from there: +6 exits (9 bytes: number, x1, y1, x2, y2,
#                                       way in, x, y, map (FF: this one)), +$0E places (number, x, y)
STEPS = {"Up": (0, -1), "Down": (0, 1), "Left": (-1, 0), "Right": (1, 0)}


def way(w, goals, shut=()):
    """The buttons for the squares from the party to the nearest of goals {(x, y)}; None when there is no way."""
    width = w[WIDTH] or 1
    start = (w[ENTITY_X], w[ENTITY_Y])
    before, todo = {start: None}, collections.deque([start])
    while todo:
        at = todo.popleft()
        if at in goals and at != start:
            out = []
            while before[at]:
                at, b = before[at]
                out.append(b)
            return out[::-1]
        for b, (dx, dy) in STEPS.items():
            x, y = at[0] + dx, at[1] + dy
            if (x, y) in before or not 0 <= x < width or not 0 <= y < 256 or (x, y) in shut:
                continue
            a = WALLS + y * width + x                                # 83:FBC6: the side between two squares belongs to the right or lower one
            if a >= 0x7000 or w[a] & 1 and (x, y) not in goals or w[WALLS + max(y, at[1]) * width + max(x, at[0])] & (0x10 if dy else 0x20):
                continue
            before[x, y] = (at, b)
            todo.append((x, y))
    return None


def exits(w):
    """[(number, x1, y1, x2, y2, map)] of the map that is there; x2 and y2 are one more than the last."""
    a, out = MAP_TABLES + word(w, MAP_TABLES + 6), []
    while w[a] != 0xFF and len(out) < 64:
        out.append((w[a], *w[a + 1:a + 5], w[a + 8] if w[a + 8] != 0xFF else w[MAP]))
        a += 9
    return out


def people(w):
    """[(number, x, y)] of all figures and things on the map but the party."""
    return [(w[0x05FA + i], w[ENTITY_X + i], w[ENTITY_Y + i]) for i in range(8, ENTITIES) if not w[ENTITY_FLAGS + i] & 4]


def walk_to(m, goals, tries=4):
    """Walks to one of the squares, with the pad; ends when it stands there, when there is no way, or when the player has no control."""
    from snesdis.emu.inputs import BIT
    shut, map_was = set(), m.wram()[MAP]
    for _ in range(400):
        for _ in range(40):                                          # the last step ends
            w = m.wram()
            if GAME.ready(w):
                break
            yield 0
        else:
            return
        if w[MAP] != map_was or tries < 0 or (w[ENTITY_X], w[ENTITY_Y]) in goals:
            return
        doors = {(x, y) for _, x1, y1, x2, y2, _ in exits(w) for x in range(x1, x2) for y in range(y1, y2)}
        path = way(w, goals, shut | doors - goals)
        if not path:
            return
        x, y = w[ENTITY_X], w[ENTITY_Y]
        for n in range(24):
            yield BIT[path[0]]
            w = m.wram()
            if (w[ENTITY_X], w[ENTITY_Y]) != (x, y):
                break
        else:
            dx, dy = STEPS[path[0]]
            shut.add((x + dx, y + dy))
            tries -= 1


def profile_walk(rng, ctx, opt):
    """opt["to"]: squares [x, y] to go to one after the other; a text on the way is gone through with A. ["person", n]: to the side of figure n, looks at it and
    presses A; ["exit", n]: into exit n; ["press", buttons, frames]: buttons in turn ("A A B"), each with
    this pause behind it, whatever the game does. Then nothing (opt["stop"]: the profile ends)."""
    from snesdis.emu.inputs import _hold, _press, parse_buttons
    m = ctx.m
    for goal in opt["to"]:
        if goal[0] == "press":
            for b in goal[1].split():
                yield from _press(parse_buttons(b), 4, int(goal[2]))
            continue
        while not GAME.ready(m.wram()):
            yield from _press(parse_buttons("A"), 3, 9)
        w = m.wram()
        if goal[0] == "exit":
            x1, y1, x2, y2 = next(e[1:5] for e in exits(w) if e[0] == goal[1])
            yield from walk_to(m, {(x, y) for x in range(x1, x2) for y in range(y1, y2)})
            for _ in range(120):
                if not GAME.ready(m.wram()):
                    break
                yield 0
        elif goal[0] == "person":
            yield from talk(m, goal[1])
        else:
            yield from walk_to(m, {tuple(goal)})
    while not opt.get("stop"):
        yield from _hold(0, 60)


def talk(m, number):
    """To the side of a figure, a look at it, A."""
    from snesdis.emu.inputs import _press, parse_buttons
    for _ in range(3):
        here = [(x, y) for n, x, y in people(m.wram()) if n == number]
        if not here:
            return
        x, y = here[0]
        w = m.wram()
        beside = {(x - dx * k, y - dy * k): b for k in (2, 1) for b, (dx, dy) in STEPS.items()}
        if (w[ENTITY_X], w[ENTITY_Y]) not in beside:
            yield from walk_to(m, set(beside))
            w = m.wram()
        b = beside.get((w[ENTITY_X], w[ENTITY_Y]))
        if b is None:
            return
        yield from _press(parse_buttons(b), 2, 14)
        yield from _press(parse_buttons("A"), 4, 20)
        if not GAME.ready(m.wram()):
            return


class InMap(Requirement):
    def prepare(self, v, rom, image):
        return {"map": int(v, 16)}

    def frame(self, it, w):
        return w[MAP] == it["map"] and GAME.lit(w) and not w[IN_BATTLE]


class Control(Requirement):
    def prepare(self, v, rom, image):
        return {"map": None if v is True else int(v, 16)}

    def frame(self, it, w):
        return GAME.ready(w) and it["map"] in (None, w[MAP])


class Moved(Requirement):
    def prepare(self, v, rom, image):
        return {"by": int(v), "at": None}

    def frame(self, it, w):
        if not GAME.ready(w):
            return False
        now = (w[MAP], w[ENTITY_X], w[ENTITY_Y])
        if it["at"] is None or it["at"][0] != now[0]:
            it["at"] = now
        return abs(now[1] - it["at"][1]) + abs(now[2] - it["at"][2]) >= it["by"]


class Fight(Requirement):
    def prepare(self, v, rom, image):
        return {"foe": None if v is True else int(v)}

    def frame(self, it, w):
        m = monsters(w)
        return bool(m) and GAME.lit(w) and it["foe"] in (None, *m)


class Formation(Requirement):
    def prepare(self, v, rom, image):
        at = image(FORMATIONS)
        rec = at + (rom[at + 2 * v] | rom[at + 2 * v + 1] << 8)
        return {"foes": bytes(rom[rec:rec + 6])}

    def frame(self, it, w):
        return bool(w[IN_BATTLE]) and GAME.lit(w) and w[MONSTERS:MONSTERS + 6] == it["foes"]


class FlagSet(Requirement):
    def prepare(self, v, rom, image):
        return {"flag": int(v.lstrip("-"), 16), "want": not v.startswith("-")}

    def frame(self, it, w):
        return bool(w[FLAGS + (it["flag"] >> 3)] >> (it["flag"] & 7) & 1) == it["want"]


class Has(Requirement):
    def prepare(self, v, rom, image):
        return {"thing": int(v, 16)}

    def frame(self, it, w):
        return any(word(w, BAG + 2 * i) & 0x1FF == it["thing"] for i in range(BAG_PLACES))


class Runs(Requirement):
    """The first instruction of Reset did not run (a BRK comes there too)."""

    def prepare(self, v, rom, image):
        return {"reset": image(0x808000)}

    def finish(self, it, cdl):
        return not cdl[it["reset"]] & 1


class Lufia2(EmuGame):
    profiles = {"walk": profile_walk}
    reactive = ("walk",)
    moved = None                      # shift map of the ROM that runs

    boot = (("inputs/start.inp", ("control",)),)
    requirements = {"map": InMap(), "control": Control(), "moved": Moved(), "fight": Fight(), "formation": Formation(), "flag": FlagSet(), "has": Has(),
                    "runs": Runs()}

    def use_rom(self, rom_path, shift_map):
        self.moved = shift_map

    def lit(self, w):
        return not w[DARK] & 0x80 and w[DARK] & 0x0F == 0x0F and not w[FADE]

    def room(self, w):
        return w[MAP]

    def ready(self, w):
        """83:80CD, and that the main loop of the maps runs (not a menu, a battle or the world map, which have loops of their own)."""
        return (self.lit(w) and w[NMI_HOOK] & 0x7F == 0x03 and not w[IN_BATTLE] and w[MAP] >= 2 and not w[0x09A8] & 0x08 and not w[ENTITY_FLAGS] & 0x88
                and not w[0x05B7] & 0x07 and not w[CHANGE] & 0xA2 and not w[0x17AA] and not w[SCRIPT_STATE] and not w[0x1D0A1] and not w[0x1D0FE]
                and not any(v & 0x80 for v in w[0x1D057:0x1D05F]))

    def compile_action(self, action):
        return plan(action)

    def start(self, m, stages):
        self.m, self.stages, self.group, self.since = m, list(stages), None, 0
        self.next_stage(m)

    def next_stage(self, m):
        def put(a, b):
            for i, v in enumerate(b):
                m.write(a + i, v)
        self.since = 0
        while self.stages:
            s = self.stages.pop(0)
            if s[0] == "ram":
                for a, b in s[1]:
                    put(a, b)
                continue
            if s[0] == "script":                                     # as 83:B727 and 83:BB76
                put(PROGRAM, s[1])
                self.run_script(m, PROGRAM)
                self.group = s[2]
            elif s[0] == "event":
                self.run_script(m, self.event(m, s[1], s[2]), s[2] if s[1] == 3 else 0xFF)
            elif s[0] == "command":
                a = self.moved.image(s[1]) if self.moved else (s[1] >> 16 & 0x7F) << 15 | s[1] & 0x7FFF
                self.run_script(m, 0x808000 | (a >> 15) << 16 | a & 0x7FFF)
            else:                                                    # as 83:B76E
                _, n, x, y, face = s
                put(W + MAP_NEXT, bytes((n,)))
                put(W + PLACE_NEXT, bytes((x, y, face << 4, 2)))
                put(W + CHANGE, bytes((m.wram()[CHANGE] | 0x88,)))
            return

    def run_script(self, m, address, speaker=0xFF):
        """The interpreter starts there. The one who speaks: $09AB, $09AC, as 83:BB08 sets them; FF: nobody."""
        for a, b in ((SCRIPT, le(address, 3)), (SPEAKER, bytes((speaker, speaker))), *((a, bytes((v,))) for a, v in SCRIPT_START)):
            for i, v in enumerate(b):
                m.write(W + a + i, v)

    @staticmethod
    def events(m):
        """{(table, number): address} of the map that is there now, by the pointer $099E as 80:C12E follows it."""
        w = m.wram()
        base = word(w, SCRIPTS) | w[SCRIPTS + 2] << 16

        def add(n):
            v = ((base >> 16) << 15) + (base & 0x7FFF) + n
            return (v >> 15) << 16 | 0x8000 | v & 0x7FFF

        def number(n):
            return m.read(add(n)) | m.read(add(n + 1)) << 8
        out = {}
        for t in range(1, 7):
            a = number(2 * t)
            while m.read(add(a)) != 0xFF:
                out.setdefault((t, m.read(add(a))), add(number(a + 1)))
                a += 3
        return out

    def event(self, m, t, n):
        ev = self.events(m)
        if (t, n) not in ev:
            raise RuntimeError("map %02X has no script %02X in table %d" % (m.wram()[MAP], n, t))
        return ev[t, n]

    def advance(self, m, w):
        """Every frame after start(): the next part of the action when the player has control again."""
        self.since += 1
        if self.group is not None:                                   # command $53 has set the kind FF and the number 0
            if not w[IN_BATTLE]:
                m.write(W + BATTLE_KIND, 1)
                m.write(W + BATTLE_NUMBER, self.group)
            elif self.lit(w):                                        # the monsters are there: as command $53 left it
                m.write(W + BATTLE_KIND, 0xFF)
                m.write(W + BATTLE_NUMBER, 0)
                self.group = None
        if self.stages and self.since > 2 and self.ready(w):
            self.next_stage(m)

    def job_frame(self, m, st, job, w, rel):
        if job.get("action") and self.m is m:
            self.advance(m, w)

    def step_action(self, kind, arg):
        """mkstate.py steps: do:ACTION, an action as in a job (JSON)."""
        return json.loads(arg) if kind == "do" else None

    def settled(self, w):
        self.advance(self.m, w)
        return not self.stages and self.group is None and self.ready(w)

    def new_run(self, job):
        self.stages, self.group, self.m = [], None, None
        return {"maps": [], "last": None, "ready": 0, "foes": []}

    def watch(self, st, w, f):
        if w[MAP] != st["last"]:
            st["last"] = w[MAP]
            st["maps"].append("%d:%02X" % (f, w[MAP]))
        st["ready"] += self.ready(w)
        m = monsters(w)
        if m and self.lit(w) and m not in st["foes"]:
            st["foes"].append(m)

    def result(self, st, w):
        return {"maps": st["maps"][:64], "end_map": "%02X" % w[MAP], "ready_frames": st["ready"], "ready_end": self.ready(w), "foes": st["foes"][:16]}


GAME = Lufia2()
