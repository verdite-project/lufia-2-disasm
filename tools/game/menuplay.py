"""Plays the menus and holds what they do against docs/menu.md.

    python tools/game/menuplay.py pages [--rom ROM]     every page, opened from the map, from event scripts and from the title: the routines it names ran while it was open
    python tools/game/menuplay.py mod                   cursors, a list, a hero, two windows and a word of the title's map changed in the files, built with --mod: windows, cursors
                                                        and list act as the files say, in the changed ROM and in the original, and neither as the files of the other say
    python tools/game/menuplay.py capsules              the capsule monsters: values and exp of every kind, form and 16 levels, 48 victories and 13 meals against the rules alone
    python tools/game/menuplay.py settings              a fault of the original: Left on the fourth line of the settings sorts the record of the last hero, and level 30 becomes 0
    python tools/game/menuplay.py moved --rom ROM       a ROM whose menus have moved (build.py --shift ...,areas=BANK_82+BANK_85+BANK_86+BANK_8E): the same buttons by chance on each
                                                        page, in it and in the original; the video memory must be the same all the way
    all of them: [--build-dir build/menuplay]           pictures of every page and the ROM of `mod` go there

A run begins with inputs/start.inp from power-on or with the title; then the pad does the rest. Work RAM is written where a page needs heroes, things or monsters.
"""
import argparse
import concurrent.futures as cf
import os
import random
import re
import shutil
import subprocess
import sys
import zlib

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import snesdis          # noqa: E402,F401

WORKERS = 4
ITEM, STATUS, SPELL, CHANGE, CAPSULE, CONFIG, EQUIP, SCENARIO = range(8)     # places of the first page


def off(a):
    return (a >> 16 & 0x7F) << 15 | a & 0x7FFF


def original():
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        return f.read()


def labels():
    """{name: address} of the code and data of the menus, from db/."""
    out = {}
    for module in ("menu", "title"):
        with open(os.path.join(ROOT, "db", "modules", module, "labels.txt"), encoding="utf-8") as f:
            for line in f:
                p = line.split("#")[0].split()
                if len(p) == 3 and p[1] != "local":
                    out[p[2]] = int(p[0].replace(":", ""), 16)
    return out


class Play:
    """One run. `script(play)` is a generator: it yields buttons for each frame ("" none) and looks at play.w, the work RAM at the end of the last one."""

    def __init__(self, rom, home, script, action=None, inputs="inputs/start.inp", sram=None):
        self.rom, self.home, self.script, self.action, self.inputs, self.sram = rom, home, script, action, inputs, sram
        self.snaps, self.out = {}, []

    def run(self, limit=60000):
        from snesdis.emu import inputs as inp
        from snesdis.emu import jobs, mesen
        from snesdis.emu.game import GAME
        shutil.rmtree(self.home, ignore_errors=True)
        os.makedirs(self.home)
        self.m = m = mesen.Mesen(self.home)
        try:
            m.load(os.path.abspath(self.rom), sram=self.sram)
            jobs.use_rom(os.path.abspath(self.rom))
            if self.inputs:
                source = inp.InputSource.from_file(os.path.join(ROOT, self.inputs))
                done = []

                def begin(m_, _f):
                    mask, _ = source.next(None)
                    if mask is None:
                        done.append(1)
                        return True
                    m_.set_input(inp.mask_to_names(mask))
                    return False
                m.run(begin, limit, timeout=600)
            m.reset_cdl()
            GAME.new_run({})
            if self.action:
                GAME.start(m, GAME.compile_action(self.action))
            gen, end = self.script(self), []

            def frame(m_, f):
                self.w, self.frame = m_.wram(), f
                if GAME.m is m_:
                    GAME.advance(m_, self.w)
                c = m_.cpu()
                if c.K == 0 and c.PC >= GAME.wild_from:
                    raise RuntimeError("the program ran wild")
                try:
                    keys = next(gen)
                except StopIteration:
                    end.append(1)
                    return True
                m_.set_input(inp.mask_to_names(inp.parse_buttons(keys)))
                return False
            m.run(frame, limit, timeout=900)
            if not end:
                raise RuntimeError("the script did not end in %d frames" % limit)
        finally:
            m.close()
        return self

    # what a script can do
    def wait(self, n):
        for _i in range(n):
            yield ""

    def press(self, keys, gap=24):
        """keys: buttons one after the other"""
        for k in keys.split():
            if k.isdigit():
                yield from self.wait(int(k))
                continue
            for _i in range(3):
                yield k
            yield from self.wait(gap)

    def until(self, test, what, limit=1500):
        for _i in range(limit):
            if test(self.w):
                return
            yield ""
        raise RuntimeError("%s: did not come in %d frames" % (what, limit))

    def to(self, place):
        """Moves the cursor of a page to this place (cursorPlace, 7E:14B3); the page keeps its place from the last time."""
        for _i in range(16):
            here = word(self.w, 0x14B3)
            if here == place:
                return
            columns = self.w[0x14F1 + self.w[0x14A9] - 5]
            yield from self.press("Right" if here % columns != place % columns else "Up" if here > place else "Down", 12)
        raise RuntimeError("the cursor does not come to place %d" % place)

    def menu(self, page=None):
        """X on the map; with a number A on this place of the first page (Menu_Pages)"""
        yield from self.until(ready, "the map")
        yield from self.press("X", 30)
        yield from self.until(lambda w: w[0x6A] == 0x82 and lit(w), "the menu")
        if page is not None:
            yield from self.to(page)
            yield from self.press("A", 90)

    def leave(self):
        """B until the map is there"""
        for _i in range(12):
            yield from self.press("B", 45)
            if ready(self.w):
                return
        raise RuntimeError("the menu is not left")

    def snap(self, name):
        """Keeps the work RAM and a picture."""
        self.snaps[name] = self.w
        path = os.path.join(self.home, name + ".png").replace("\\", "/")
        sid = self.m.load_script("shot", 'local done=false\nemu.addEventCallback(function()\n if done then return end\n done=true\n local f=io.open("%s","wb")\n'
                                 " f:write(emu.takeScreenshot())\n f:close()\nend, emu.eventType.endFrame)\n" % path)
        yield from self.wait(3)
        self.m.remove_script(sid)


def ready(w):
    from snesdis.emu.game import GAME
    return GAME.ready(w)


def lit(w):
    return w[0x583] == 0x0F and not w[0x581]


def word(w, a):
    return w[a] | w[a + 1] << 8


SCRIPT_POS = 0x7E09B7


def script(p, line):
    """Runs the first command with these bytes (hexadecimal) that a script of the game has. It must be one in the ROM: the commands that open a page leave
    the bank of the script in DB, and from work RAM the page would not reach the registers. Behind it the script ends: a byte 00 of the same bank."""
    import events
    from snesdis.emu.game import GAME
    ev, want = events.Events(), bytes.fromhex(line)
    places = (at for m in range(events.MAPS) for _t, _n, a in ev.entries(m) for at, (_c, b) in _walk(ev, a, ev.base(m)) if b == want)
    at = next(places, None)
    if at is None:
        raise RuntimeError("no script has the command " + line)
    GAME.start(p.m, GAME.compile_action({"command": "%06X" % at}))
    yield from p.until(lambda w: w[0x6A] in (0x82, 0x86) and lit(w), "the page of the command " + line)
    end = next(a for a in range(at & 0xFF0000 | 0x8000, at | 0xFFFF) if ev.byte(a) == 0)
    if GAME.moved:
        o = GAME.moved.image(end)
        end = 0x808000 | o >> 15 << 16 | o & 0x7FFF
    for i in range(3):
        p.m.write(SCRIPT_POS + i, end >> 8 * i & 0xFF)
    yield from p.wait(20)


def _walk(ev, start, base):
    try:
        return sorted(ev.walk(start, base).items())
    except ValueError:                                                   # a table names a few scripts that are none
        return []


# --------------------------------------------------------------------------------------------------- capsule monsters
FIGHTER = 0x10DF
KIND, FORM, REACHED, SKILLS = 0x11A3, 0x11A4, 0x11BB, 0x11CA
LEVELS, EXPS = 0x1F1A3, 0x1F1AA                  # 7F:F1A3, 7F:F1AA: for each kind
LAST_EXP = 9999999
VALUES = ("maxHp", "strength", "agility", "intelligence", "guts", "magicResist")
START = (0x15, 0x18, 0x19, 0x1A, 0x1B, 0x1C)      # in the record: value at level 1
ROWS = (0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22)       # row of the growth table
BASE = (0x51, 0x55, 0x57, 0x59, 0x5B, 0x5D)       # in the fighter
PLAYED_LEVELS = (1, 2, 5, 16, 17, 31, 32, 33, 47, 48, 64, 80, 96, 97, 98, 99)


def record(rom, kind, form):
    table = off(0x97DCB8)
    n = 2 * (5 * kind + form - 1)
    at = table + word(rom, table + n)
    return rom[at:at + 0x2B]


def values(rom, kind, form, level):
    """What docs/battle.md says: the start value and a sixteenth of the sum of the growth of each level."""
    rec, out = record(rom, kind, form), {}
    for name, start, row in zip(VALUES, START, ROWS):
        total = 0
        for n in range(1, level):
            g = rom[off(0xA6F420) + 8 * rec[row] + n // 16]
            total += g if n // 16 < form else g // 2 if n // 16 == form else g // 4
        out[name] = rec[start] + total // 16
    out["attack"], out["defence"] = rec[0x16], rec[0x17]
    return out


def next_exp(rom, level):
    """The sum of the steps up to this level, less 10; a step is kept in 1/256."""
    if level >= 98:
        return LAST_EXP
    step, total = 20 * 256, 0
    for n in range(1, level + 1):
        total = min(total + step // 256, LAST_EXP)
        step += (step * (rom[off(0x8EE4CB) + (n + 1) // 8] + 1)) // 256
    return total - 10


def fighter(w):
    out = {n: word(w, FIGHTER + b) for n, b in zip(VALUES, BASE)}
    out["attack"], out["defence"] = word(w, FIGHTER + 0x86), word(w, FIGHTER + 0x88)
    return out


def le24(w, a):
    return w[a] | w[a + 1] << 8 | w[a + 2] << 16


def joined(p):
    """The first capsule monster joins, by the game's own command; then every monster is there with every form."""
    yield from p.wait(5)
    yield from script(p, "8100")
    yield from p.press("Start 90")
    yield from p.until(ready, "the map")
    first = [(p.w[KIND], p.w[FORM], p.w[LEVELS])]
    for a, v in ((REACHED, 4), (LEVELS, 5)):
        for i in range(7):
            p.m.write(0x7E0000 + a + i, v)
    for i in range(21):
        p.m.write(0x7E0000 + EXPS + i, 0)            # else what lay there: the game sets it for each one when it joins
    yield ""
    return first


def forms_script(p):
    """The page with the forms: every kind, every form, every level of the list."""
    yield from joined(p)
    yield from p.menu(CAPSULE)
    yield from p.press("Right A 90")
    yield from p.snap("forms")
    for level in PLAYED_LEVELS:
        for reached in (4, 0x0C):                    # bit 3: the fifth form, and no other any more
            for kind in range(7):
                p.m.write(0x7E0000 + LEVELS + kind, level)
                p.m.write(0x7E0000 + REACHED + kind, reached)
            for _kind in range(7):
                yield from p.press("Right", 9)
                for _form in range(4 if reached == 4 else 1):
                    p.out.append((p.w[KIND], p.w[FORM], p.w[FIGHTER + 0x0E], fighter(p.w), le24(p.w, FIGHTER + 0x62)))
                    yield from p.press("Up", 9)


def test_growth(build):
    rom = original()
    p = Play(os.path.join(ROOT, "baserom.sfc"), os.path.join(build, "growth"), forms_script).run()
    bad, seen = 0, set()
    for kind, form, level, got, exp in p.out:
        seen.add((kind, form, level))
        want, wexp = values(rom, kind, form, level), next_exp(rom, level)
        if got != want or exp != wexp:
            bad += 1
            if bad < 6:
                print("  kind %d, form %d, level %d: %s, next level at %d; reckoned %s, %d" % (kind, form, level, got, exp, want, wexp))
    must = 7 * 5 * len(PLAYED_LEVELS)
    print("growth: %d kinds, forms and levels, 8 values and the exp of the next level each: %d differ from the formula" % (len(seen), bad))
    return bool(bad) or len(seen) != must


DRAWS = r"""
emu.addMemoryCallback(function() emu.log("eighth " .. emu.getState()["cpu.a"] % 256) end, emu.callbackType.exec, 0x82CD25, 0x82CD25, emu.cpuType.snes, emu.memType.snesMemory)
emu.addMemoryCallback(function() emu.log("third " .. emu.getState()["cpu.a"] % 256) end, emu.callbackType.exec, 0x82CD2F, 0x82CD2F, emu.cpuType.snes, emu.memType.snesMemory)
"""
FIGHTS = 16
HEROES = {str(n): {"level": 60, "hp": 900, "mp": 200, "stat": 150} for n in range(4)}


def fights_script(kind, form):
    """Fights against weak enemies, one after the other. The exp before each is just short of the next level."""
    def script(p):
        from snesdis.emu.game import GAME
        from emu import PROGRAM
        yield from joined(p)
        rom = original()
        draws = p.m.load_script("draws", DRAWS)
        for n in range(FIGHTS):
            level = 3 + 5 * n
            for a, v in ((KIND, kind), (FORM, form), (REACHED + kind, form), (LEVELS + kind, level)):
                p.m.write(0x7E0000 + a, v)
            for i, v in enumerate((next_exp(rom, level) - 1).to_bytes(3, "little")):
                p.m.write(0x7E0000 + EXPS + 3 * kind + i, v)
            for i in range(2):
                p.m.write(0x7E0000 + SKILLS + 2 * kind + i, 0 if n % 3 else 0xFF)
            p.m.write(0x7E0559, (13 * n + 5 * kind + 2) % 55)            # another place in the table of random numbers
            yield from p.menu(CAPSULE)                              # the page reckons the monster anew when it is left
            yield from p.leave()
            before = p.w
            GAME.start(p.m, GAME.compile_action({"heroes": HEROES, "party": [] if n else [0, 1, 2, 3], "group": 3}))
            yield from p.until(lambda w: w[0xA13] and lit(w), "the fight", 3000)
            for i in range(6):
                r = word(p.w, 0xA6E + 2 * i)
                if r:
                    p.m.write(0x7E0000 + r + 0x11, 1)
                    p.m.write(0x7E0000 + r + 0x12, 0)
            for _i in range(3000):
                if not p.w[0xA13] and not p.w[0x99B]:
                    break
                p.m.write(PROGRAM + 2, 0)                                 # the end of the little script lies where a big picture of a monster comes
                yield "A" if _i % 9 < 3 else ""
            else:
                raise RuntimeError("the fight does not end")
            yield from p.wait(200)
            GAME.start(p.m, GAME.compile_action({"script": "A4"}))      # the picture comes back: the script's part after a fight
            yield from p.wait(5)
            yield from p.until(ready, "the map after the fight")
            text = p.m.script_log(draws)
            p.m.remove_script(draws)
            draws = p.m.load_script("draws", DRAWS)
            p.out.append((level, before, p.w, dict((k, int(v)) for k, v in re.findall(r"(eighth|third) (\d+)", text))))
    return script


def test_fights(build, kind, form):
    """Exp, levels and values after a victory (82:CD83), and what is learned (82:CD1F) from the numbers that chance gave."""
    rom = original()
    p = Play(os.path.join(ROOT, "baserom.sfc"), os.path.join(build, "fights%d" % kind), fights_script(kind, form)).run()
    bad = ups = learned = 0
    bonds = record(rom, kind, form)[0x12:0x15]
    for level, before, after, draw in p.out:
        exp, new = le24(before, FIGHTER + 0x5F) + le24(after, 0x1605), level
        while new < 99 and exp >= next_exp(rom, new):
            new += 1
        known = want = word(before, SKILLS + 2 * kind)
        if draw["eighth"] == 0:
            bit = 1 << draw["third"] + 3 * (form - 1)
            if bonds[draw["third"]]:
                want |= bit
        got = (after[FIGHTER + 0x0E], le24(after, FIGHTER + 0x5F), le24(after, FIGHTER + 0x62), fighter(after), word(after, SKILLS + 2 * kind))
        right = (new, exp, next_exp(rom, new), values(rom, kind, form, new), want)
        ups += new - level
        learned += want != known
        if got != right or new == level:
            bad += 1
            print("  level %d, %s: %s; reckoned %s" % (level, draw, got, right))
    print("victories: kind %d, form %d: %d fights, %d levels more, %d skills learned, %d differ from the formula" % (kind, form, len(p.out), ups, learned, bad))
    return bad, learned


FOODS = {4: 500, 62: 800, 7: 2000, 3: 100, 53: None, 46: None}     # item: price; 53 and the fruit of the first kind go by themselves
MEALS = (4, 62, 4, 3, 7, 62, 46, 53, 53, 53, 53, 4, 7)
FEED_PRICES, WISH_START, GROWTH_BY_CLASS, SPECIAL, FRUITS = 0x8EE466, 0x8EE486, 0x8EE48A, 53, 0x8EE4A8
GROWTH, WISH_LEVELS, WISHES, FULL = 0x11C2, 0x11A6, 0x11AD, 32


def feed(rom, state, food, wish):
    """(form, growth, level of the wishes) after a meal, by docs/menu.md"""
    form, growth, level = state
    classes = [word(rom, off(FEED_PRICES) + 2 * i) for i in range(16)]
    by_class = rom[off(GROWTH_BY_CLASS):off(GROWTH_BY_CLASS) + 16]
    if food == SPECIAL:
        growth += 8
    elif food == word(rom, off(FRUITS)):
        growth, level = growth + 1, rom[off(WISH_START) + form - 1]
    else:
        price = FOODS[food]
        kind = next(i for i, top in enumerate(classes) if top >= price)
        if price >= 200 and kind >= level:
            growth += by_class[4 * (form - 1) + kind // 4] * (3 if food == wish else 1)
            level = kind
        elif level and by_class[4 * (form - 1) + (level - 1) // 4]:
            level -= 1
    if growth >= FULL:
        form, growth = form + 1, 0
        level = rom[off(WISH_START) + form - 1]
    return form, growth, level


def meals_script(p):
    from snesdis.emu.game import GAME
    yield from joined(p)
    GAME.start(p.m, GAME.compile_action({"bag": {"%X" % n: 20 for n in FOODS}}))
    for a, v in ((REACHED, 1), (KIND, 0), (FORM, 1), (GROWTH, 0), (WISH_LEVELS, 0)):
        p.m.write(0x7E0000 + a, v)
    yield from p.wait(5)
    yield from p.menu(CAPSULE)
    yield from p.press("A 120")                                           # the list; the first A marks a thing, the second on the same one gives it
    for food in MEALS:
        yield from p.to(next(i for i in range(96) if word(p.w, 0xA8D + 2 * i) & 0x1FF == food))
        before = p.w
        yield from p.press("A 30 A 420")
        if p.w[GROWTH] < before[GROWTH]:                                 # the change of the form takes its time
            yield from p.until(lambda w: w[FORM] != before[FORM], "the next form", 4000)
            yield from p.wait(600)
        p.out.append((food, before, p.w))
    yield from p.snap("meals")


def test_meals(build):
    rom, bad, forms = original(), 0, set()

    def state(w):
        return w[REACHED], w[GROWTH], w[WISH_LEVELS]
    p = Play(os.path.join(ROOT, "baserom.sfc"), os.path.join(build, "meals"), meals_script).run()
    for food, before, after in p.out:
        want = feed(rom, state(before), food, word(before, WISHES))
        forms.add(after[REACHED])
        if state(after) != want or after[FORM] != want[0]:
            bad += 1
            print("  item %d: form, growth, level %s -> %s; reckoned %s" % (food, state(before), state(after), want))
    print("food: %d meals, forms %s: %d differ from the rule" % (len(p.out), sorted(forms), bad))
    return bool(bad) or len(forms) < 2


# --------------------------------------------------------------------------------------------------- pages
SPELLS = "0A08060402001C191F20"
RICH = {"heroes": {str(n): {"level": 30, "hp": 500, "mp": 300, "stat": 60, "spells": SPELLS} for n in range(4)}, "party": [0, 1, 2, 3], "gold": 60000,
        "bag": {"1": 5, "2": 7, "3": 9, "4": 2, "5": 1, "6": 3, "7": 4, "8": 4, "9": 4, "A": 4, "B": 5, "C": 4, "D": 5, "E": 4, "F": 5, "10": 4, "39": 1, "3A": 1, "A4": 2, "1AA": 1}}


class Pages:
    """Marks a page as seen when each routine it names ran while it was open."""

    def __init__(self, play):
        self.p, self.names, self.seen = play, labels(), {}

    def begin(self):
        self.p.m.reset_cdl()

    def end(self, page, *names):
        from snesdis.emu.game import GAME
        code = self.p.m.cdl()
        image = GAME.moved.image if GAME.moved else off
        self.seen[page] = [n for n in names if not code[image(self.names[n])] & 1]
        yield from self.p.snap(re.sub(r"\W+", "_", page))

    def leave(self):
        yield from self.p.leave()


def pages_main(p):
    yield from joined(p)
    from snesdis.emu.game import GAME
    GAME.start(p.m, GAME.compile_action(RICH))
    yield from p.wait(120)
    s = p.out = Pages(p)
    s.begin()
    yield from p.menu(ITEM)
    yield from p.press("A 40 X 60")
    yield from s.end("items: what it is", "Info_Show")
    yield from p.press("B 60 A 40 A 60 A 60")                                # USE, the first thing twice, a hero
    yield from s.end("items", "ItemPage_Run", "ItemList_Run", "Menu_ChooseHero")
    yield from p.press("B 40 B 40 Right A 60")
    yield from s.end("items: sort", "Bag_Sort")
    yield from s.leave()
    s.begin()
    yield from p.menu(SPELL)
    yield from p.press("A 60 A 60")
    yield from s.end("spells", "SpellPage_Run")
    yield from p.press("B 40 B 40 Right A 60")
    yield from s.end("spells: sort", "SpellList_Sort")
    yield from s.leave()
    s.begin()
    yield from p.menu(CAPSULE)
    yield from p.press("A 90 A 120")
    yield from s.end("capsule: feed", "CapsulePage_Run", "FeedPage_Run")
    yield from s.leave()
    s.begin()
    yield from p.menu(CAPSULE)
    yield from p.press("Right A 90 Right 40")
    yield from s.end("capsule: change", "FormPage_Run", "Capsule_SetValues", "Capsule_SetNextExp")
    yield from s.leave()
    s.begin()
    yield from p.menu(CAPSULE)
    yield from p.press("Right A 120")
    yield from s.end("capsule: name", "NamePage_Run", "Service_Rename")
    yield from p.press("Start 90")
    yield from s.leave()
    s.begin()
    yield from p.menu(EQUIP)
    yield from p.press("A 60 A 60 A 60")
    yield from s.end("equipment", "EquipPage_Run", "EquipPage_RunSlots", "EquipPage_RunList")
    yield from s.leave()
    s.begin()
    yield from p.menu(STATUS)
    yield from p.press("A 60 Right 60")
    yield from s.end("state", "StatusPage_Run")
    yield from s.leave()
    s.begin()
    yield from p.menu(CHANGE)
    yield from p.press("A 40 Right A 60")
    yield from s.end("order", "PartyPage_Run")
    yield from s.leave()
    s.begin()
    yield from p.menu(CONFIG)
    yield from p.press("Right 40 Down Right 40")
    yield from s.end("settings", "SettingsPage_Run")
    yield from s.leave()
    s.begin()
    yield from p.menu(SCENARIO)
    yield from p.press("A 60")
    yield from s.end("scenario", "KeyItemPage_Run")
    yield from s.leave()


def pages_script(p):
    """The pages that event scripts open"""
    from snesdis.emu.game import GAME
    yield from p.wait(5)
    s = p.out = Pages(p)
    GAME.start(p.m, GAME.compile_action(RICH))
    yield from p.wait(120)
    for number, kind, extra in ((1, "goods", ""), (2, "spells", "")):
        s.begin()
        yield from script(p, "18%02X" % number)
        yield from p.press("A 60 A 60 A 60")
        yield from s.end("shop: " + kind, "Shop_Open", "ShopPage_Run", "ShopList_Run")
        yield from s.leave()
    s.begin()
    yield from script(p, "19")
    yield from s.end("priest", "Service_Priest", "PriestPage_Run")
    yield from p.press("A 120")
    yield from s.end("priest: save", "SavePage_Run")
    yield from s.leave()
    s.begin()
    yield from script(p, "8103")
    yield from s.end("a capsule monster joins", "Service_CapsuleJoins", "NamePage_Run")
    yield from p.press("Start 90")
    yield from p.until(ready, "the map")


def pages_start(p):
    """From power-on: the title, a new game or the files, and the name"""
    s = p.out = Pages(p)
    s.begin()
    yield from p.wait(620)
    yield from s.end("title", "Title_Run")
    yield from p.press("Start 190")
    yield from s.end("files", "Service_Files", "FilePage_Run")
    yield from p.press("A 120")
    yield from s.end("files: chosen")
    yield from p.press("A 200")
    yield from s.end("files: yes")


def pages_erase(p):
    """Select and Start held at power-on"""
    s = p.out = Pages(p)
    s.begin()
    for _i in range(900):
        yield "Select+Start" if p.w[0x6A] != 0x82 else ""
        if p.w[0x6A] == 0x82 and lit(p.w):
            break
    yield from p.wait(20)
    yield from s.end("clear the save RAM", "Service_OtherPages", "ErasePage_Run")


def pages_things(p):
    """The list of places, and a thing found with a full bag; the page is left by nothing but a decision, so the run ends there"""
    from snesdis.emu.game import GAME
    yield from p.wait(5)
    s = p.out = Pages(p)
    GAME.start(p.m, GAME.compile_action(dict(RICH, bag={"%X" % n: 9 for n in range(1, 97)})))
    yield from p.wait(120)
    for i in range(32):
        p.m.write(0x7E097B + i, 0xFF)                                    # every place is known
    p.m.write(0x7E0A8D, 0x2A)                                            # the thing that brings the party to one
    p.m.write(0x7E09A7, p.w[0x9A7] & 0xE7)                               # and may do so on this map
    s.begin()
    yield from p.menu(ITEM)
    yield from p.press("A 40 A 60")
    yield from s.end("places", "PlacesPage_Run")
    yield from p.press("B 40")
    yield from s.leave()
    p.m.write(0x7E0A8D, 1)
    s.begin()
    yield from script(p, "206C01")
    yield from s.end("found, the bag is full", "Service_FoundItem", "FoundItem_Run")


def pages_report(p):
    """The report at the end of the game; no button leaves it"""
    s = p.out = Pages(p)
    yield from p.wait(5)
    s.begin()
    yield from script(p, "BB")
    yield from p.press("A 60")
    yield from s.end("report", "Service_OtherPages", "ReportPage_Run")




# --------------------------------------------------------------------------------------------------- a change
# file, what stands in the original, what it is to be; a place in the file by its own words, so that a change of the format shows up here
EDITS = [
    ("cursors.txt", "cursor 0 ; the main page\n  left = 80\n  top = 120\n  columns = 2\n  rows = 4\n  columnWidth = 80\n  rowHeight = 12\n",
     "cursor 0 ; the main page\n  left = 40\n  top = 104\n  columns = 2\n  rows = 4\n  columnWidth = 120\n  rowHeight = 20\n"),
    ("cursors.txt", "cursor 7 ; lists\n  left = 24\n  top = 144\n  columns = 1\n  rows = 6\n", "cursor 7 ; lists\n  left = 24\n  top = 144\n  columns = 1\n  rows = 4\n"),
    ("lists.txt", "list 0 ; items, spells\n  rows = 6\n", "list 0 ; items, spells\n  rows = 4\n"),
    ("hero_places.txt", "  main = 24 32 ", "  main = 40 24 "),
    ("windows.txt", "window MainPage_Draw\n  place = 8 13\n  size = 23 8\n", "window MainPage_Draw\n  place = 3 11\n  size = 28 11\n"),
    ("windows.txt", "window MainPage_Draw.2\n  place = 14 21\n  size = 17 5\n", "window MainPage_Draw.2\n  place = 1 22\n  size = 12 4\n"),
]
# what the pages must show: place and size of the two windows, first place of the cursor and the way to the next, first hero, rows of the list (of its cursor, and of a page with R)
WANT = {"original": (((8, 13, 23, 8), (14, 21, 17, 5)), (80, 120, 80, 12), (24, 32), (6, 6)),
        "changed": (((3, 11, 28, 11), (1, 22, 12, 4)), (40, 104, 120, 20), (40, 24), (4, 4))}
SPRITE_X, SPRITE_Y, CURSOR, LIST_TOP = 0x1388, 0x13E8, 5, 0x14B5
TITLE_MAP = 0x2800                                 # 7E:2800: the map of layer 2 as it goes to VRAM
TITLE_WORD = (10, 5)                               # row and column of the word that is changed


def windows_in(vram, frame):
    """Every window in the map of layer 1, as (column, row, columns, rows), from the four corners of its frame."""
    def at(c, r):
        o = 2 * (32 * r + c)
        return vram[o] | vram[o + 1] << 8
    ul, ur, ll, lr = frame["upperLeft"][0], frame["upperRight"][1], frame["lowerLeft"][2], frame["lowerRight"][3]
    out = []
    for r in range(28):
        for c in range(32):
            if at(c, r) == ul:
                right = next((x for x in range(c + 1, 32) if at(x, r) == ur), None)
                low = next((y for y in range(r + 1, 32) if at(c, y) == ll), None)
                if right is not None and low is not None and at(right, low) == lr:
                    out.append((c, r, right - c + 1, low - r + 1))
    return tuple(out)


def mod_script(p):
    from snesdis.emu.game import GAME
    from snesdis.emu.mesen import MEM_OAM, MEM_VRAM

    def cursor():
        return p.w[SPRITE_X + CURSOR], p.w[SPRITE_Y + CURSOR]
    out = p.out = {}
    yield from p.wait(5)
    GAME.start(p.m, GAME.compile_action(dict(RICH)))
    yield from p.wait(120)
    yield from p.menu()
    yield from p.snap("main")
    out["vram"], out["oam"] = p.m.mem(MEM_VRAM), p.m.mem(MEM_OAM)
    out["first"] = cursor()
    yield from p.to(1)
    out["right"] = cursor()
    yield from p.to(3)
    out["down"] = cursor()
    out["hero"] = p.w[SPRITE_X], p.w[SPRITE_Y]
    yield from p.to(0)
    yield from p.press("A 90 A 40")
    yield from p.press("Down " * 5, 20)
    yield from p.wait(40)
    out["steps"] = word(p.w, LIST_TOP)
    yield from p.press("R", 60)
    out["page"] = word(p.w, LIST_TOP)
    yield from p.snap("list")


def title_script(p):
    yield from p.wait(620)
    p.out = p.w[TITLE_MAP:TITLE_MAP + 0x800]
    yield from p.snap("title")


def _mod_run(rom, home, title):
    if title:
        return Play(rom, home, title_script, None, None).run().out
    return Play(rom, home, mod_script).run().out


def tool(log, *args):
    with open(log, "w", encoding="utf-8") as f:
        if subprocess.run([sys.executable, *args], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode:
            raise SystemExit("%s fails; see %s" % (args[0], log))


def edited_tree(tree):
    if os.path.exists(tree):
        if not os.path.isdir(os.path.join(tree, "menu")):
            raise SystemExit("%s exists and is no asset tree" % tree)
        shutil.rmtree(tree)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    for name, old, new in EDITS:
        path = os.path.join(tree, "menu", name)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        if text.count(old) != 1:
            raise SystemExit("%s: the lines to change are there %d times" % (path, text.count(old)))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace(old, new))
    path = os.path.join(tree, "menu", "title_map2.txt")
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    rows = [i for i, line in enumerate(lines) if line and not line.startswith(";")]
    r, c = TITLE_WORD
    words = lines[rows[r]].split()
    words[c] = "%04X" % (int(words[c], 16) ^ 0x4000)                     # mirrored
    lines[rows[r]] = " ".join(words)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def frame_words():
    with open(os.path.join(ROOT, "assets", "menu", "frame.txt"), encoding="utf-8") as f:
        return {m[1]: [int(v, 16) for v in re.findall(r"\$([0-9A-F]{4})", m[2])] for m in re.finditer(r"^  (\w+) = (.*)$", f.read(), re.M)}


def seen_wrong(o, want, frame):
    """What a run shows, against one line of WANT: [what is otherwise]"""
    windows, (left, top, width, height), hero, rows = want
    bad = []

    def hold(what, got, must):
        if got != must:
            bad.append("%s %s, wanted %s" % (what, got, must))
    hold("windows", windows_in(o["vram"], frame), tuple(sorted(windows, key=lambda x: (x[1], x[0]))))
    # the picture of the cursor lies a little beside the place in the record; the way between two places does not depend on that
    hold("first place of the cursor", o["first"], (left, top))
    hold("one to the right", o["right"], (left + width, top))
    hold("one down", o["down"], (left + width, top + height))
    hold("first hero", o["hero"], hero)
    hold("lines the list has moved after five steps down", o["steps"], 5 - rows[0] + 1)
    hold("lines it moves with R", o["page"] - o["steps"], rows[1])
    return bad


def test_mod(build):
    os.makedirs(build, exist_ok=True)
    tree, new = os.path.join(build, "assets-changed"), os.path.join(build, "lufia2.sfc")
    edited_tree(tree)
    tool(os.path.join(build, "build.log"), "tools/build.py", "--build-dir", build, "--mod", "--assets", tree)
    tool(os.path.join(build, "windows.log"), "tools/formats/menu/cli.py", "windows", "--assets", os.path.join(tree, "menu"), "--build-dir", build)
    roms = {"original": os.path.join(ROOT, "baserom.sfc"), "changed": new}
    with cf.ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:
        runs = {(n, t): pool.submit(_mod_run, rom, os.path.join(build, n + ("-title" if t else "")), t) for n, rom in roms.items() for t in (0, 1)}
        out = {k: v.result() for k, v in runs.items()}
    frame, bad = frame_words(), 0
    for run in roms:
        for want in roms:
            wrong = seen_wrong(out[run, 0], WANT[want], frame)
            if run == want:
                bad += bool(wrong)
                print("mod: %s: %s" % (run, "; ".join(wrong) or "windows, cursor, hero and list as the files say"))
            elif len(wrong) != 7:                                        # each of the seven must tell the two ROMs apart
                bad += 1
                print("mod: the comparison does not tell %s from %s: only %s" % (run, want, wrong))
    a, b = out["original", 1], out["changed", 1]
    differ = [i // 2 for i in range(0, len(a), 2) if a[i:i + 2] != b[i:i + 2]]
    at = differ[0] if len(differ) == 1 else -1
    right = len(differ) == 1 and (word(a, 2 * at) ^ word(b, 2 * at)) == 0x4000 and divmod(at, 32) == TITLE_WORD
    print("mod: map of the title: %d words differ%s" % (len(differ), ", the one that was mirrored" if right else ": WRONG"))
    return bad + (not right)


# --------------------------------------------------------------------------------------------------- a fault of the original
def settings_script(p):
    names = labels()

    def sorts():
        return bool(p.m.cdl()[off(names["SpellList_Sort"])] & 1)
    from snesdis.emu.game import GAME
    yield from p.wait(5)
    GAME.start(p.m, GAME.compile_action(RICH))                          # four heroes of level 30, a spell for the menu if it is taken for one
    yield from p.wait(120)
    yield from p.menu(CONFIG)
    p.out, p.levels = {}, [p.w[word(p.w, 0x0A80 + 2 * i) + 0x0E] for i in range(4)]
    for row in range(4):
        yield from p.to(row)
        for keys in ("Left", "Right"):
            p.m.reset_cdl()
            yield from p.press(keys, 60)
            p.out[row, keys] = sorts()
            if p.out[row, keys]:
                yield from p.snap("settings")
                p.levels += [p.w[word(p.w, 0x0A80 + 2 * i) + 0x0E] for i in range(4)]
                return


def test_settings(build):
    p = Play(os.path.join(ROOT, "baserom.sfc"), os.path.join(build, "settings"), settings_script).run()
    where = [k for k, v in p.out.items() if v]
    print("settings: SpellList_Sort runs with %s" % (", ".join("%s on line %d" % (keys, row + 1) for row, keys in where) or "no button"))
    print("settings: levels of the party before %s, behind it %s" % (p.levels[:4], p.levels[4:]))
    return where != [(3, "Left")] or p.levels != [30, 30, 30, 30, 30, 30, 30, 0]


# --------------------------------------------------------------------------------------------------- the same buttons on a moved ROM
def random_script(where, seed):
    """Buttons by chance on a page; what the picture is made of, as a checksum after every second button. (Left on the fourth line of CONFIG leads the
    original itself astray, see `settings`: a seed that comes there shows something else in a moved ROM.)"""
    def go(p):
        from snesdis.emu.mesen import MEM_CGRAM, MEM_OAM, MEM_VRAM
        from snesdis.emu.game import GAME
        rng, p.out = random.Random(seed + (0 if (where, seed) in (("menu", 4), ("1803", 3)) else 20)), []
        if where == "title":
            yield from p.wait(620)
            yield from p.press("Start 190")
        else:
            yield from p.wait(5)
            GAME.start(p.m, GAME.compile_action(dict(RICH, bag=dict(RICH["bag"], **{"%X" % n: 3 for n in range(0x60, 0x98)}))))
            yield from p.wait(120)
            if where == "menu":
                yield from p.menu(seed % 8)
            else:
                yield from script(p, where)
        for i in range(360):
            for k in p.press(rng.choice(("A", "A", "A", "Up", "Down", "Down", "Left", "Right", "Right", "L", "R", "X") * 2 + ("B",)), 9):
                if p.w[NMI_BANK] != 0x82 and where != "title":            # the page is left
                    return
                yield k
            if i % 2:
                p.out.append(zlib.crc32(p.m.mem(MEM_VRAM) + p.m.mem(MEM_OAM) + p.m.mem(MEM_CGRAM)))
    return go


NMI_BANK = 0x6A
RANDOM = [("title", 1)] + [("menu", n) for n in range(8)] + [("1802", 2), ("1803", 3), ("19", 1)]


def _random_run(rom, home, where, seed):
    p = Play(rom, home, random_script(where, seed), inputs=None if where == "title" else "inputs/start.inp")
    p.run()
    return p.out


def test_moved(build, rom):
    names = {"title": "title and files", "menu": "menu, place", "19": "priest, seed", "206C01": "found thing, seed"}
    bad = 0
    with cf.ProcessPoolExecutor(WORKERS + 1, max_tasks_per_child=1) as pool:
        runs = [(w, n, [pool.submit(_random_run, r, os.path.join(build, "%s-%s-%d" % (k, w, n)), w, n)
                        for k, r in (("original", os.path.join(ROOT, "baserom.sfc")), ("moved", rom))]) for w, n in RANDOM]
        for where, n, fs in runs:
            try:
                a, b = [f.result() for f in fs]
                at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
                text = "%d pictures the same" % len(a) if a == b else "differs at picture %s of %d" % (at, len(a))
            except RuntimeError as e:
                a, b, text = 0, 1, str(e)
            if a == b and len(a) < 20:
                a, text = None, "the page was left after %d pictures: choose another seed" % len(b)
            bad += a != b
            print("moved: %-18s %d: %s" % (names.get(where, "shop, seed"), n, text), flush=True)
    return bad


PAGES = {"map": (pages_main, True), "script": (pages_script, True), "things": (pages_things, True), "report": (pages_report, True), "start": (pages_start, False),
         "erase": (pages_erase, False)}


def test_pages(build, name, rom):
    script_, started = PAGES[name]
    p = Play(rom, os.path.join(build, "pages-" + name), script_, inputs="inputs/start.inp" if started else None)
    fault = None
    try:
        p.run()
    except RuntimeError as e:
        fault = e
    for page, missing in getattr(p.out, "seen", {}).items():
        print("pages: %-24s %s" % (page, "did not run: " + ", ".join(missing) if missing else "its routines ran"))
    if fault:
        print("pages: %s: %s" % (name, fault))
    return bool(fault) or any(getattr(p.out, "seen", {}).values())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("pages", "mod", "capsules", "settings", "moved"))
    ap.add_argument("--build-dir", default="build/menuplay")
    ap.add_argument("--rom", default="baserom.sfc")
    a = ap.parse_args()
    build = os.path.join(ROOT, a.build_dir)
    os.makedirs(build, exist_ok=True)
    if a.command == "mod":
        return int(bool(test_mod(build)))
    if a.command == "moved":
        return int(bool(test_moved(build, os.path.join(ROOT, a.rom))))
    if a.command == "settings":
        return int(test_settings(build))
    with cf.ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:                         # one emulator for each process
        if a.command == "pages":
            return int(any([f.result() for f in [pool.submit(test_pages, build, n, os.path.join(ROOT, a.rom)) for n in PAGES]]))
        others = [pool.submit(test_growth, build), pool.submit(test_meals, build)]
        fights = [pool.submit(test_fights, build, k, f) for k, f in ((0, 3), (1, 4), (3, 2))]
        bad = any([f.result() for f in others])
        out = [f.result() for f in fights]
    learned = sum(n for _bad, n in out)
    print("skills learned: %d" % learned)
    return int(bad or any(b for b, _n in out) or not learned)


if __name__ == "__main__":
    sys.exit(main())
