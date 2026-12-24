"""Plays a fight and holds the numbers the game reckons against the formulas of docs/battle.md.

    python tools/game/fightlog.py check                      the fights of CHECKS on the original: every number, and how many of each kind
    python tools/game/fightlog.py mod [--build-dir build/fightmod]                an enemy with three times the attack and life and an item that heals three times
                                                             as much and MP too (a command more in its script, one less in that of the next
                                                             item: the bank is full), built with --mod: the same fight on both ROMs
    python tools/game/fightlog.py show '{"group": 12}' [--rom ROM] [--orders JSON] [--frames N]       one fight, a line for each blow

The fight is started by the plug-in (tools/game/emu.py: `group`, `battle`, `heroes`, ...), the pad presses A. A script in the emulator
writes down what the code has in its hands at five places of Action_Apply and at the growth of a level; the same numbers are
then reckoned here from the formulas alone, with the random numbers the game drew. --orders gives the party its orders each round:
{"0": [kind, argument, target]}, kind 1 attack, 2 spell, 3 thing, 4 defend, 8 IP skill, target as the game has it (80 + a bit for each enemy, hexadecimal).
"""
import argparse
import collections
import concurrent.futures as cf
import json
import math
import os
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

LUA = r"""
local out = assert(io.open(OUT_PATH, "w"))
local mem = emu.memType.snesMemory
local function b(a) return emu.read(a, mem) end
local function w(a) return b(a) + 256 * b(a + 1) end
local function on(pc, fn)
  emu.addMemoryCallback(function() fn(emu.getState()) end, emu.callbackType.exec, pc, pc, emu.cpuType.snes, mem)
end
local function say(...) out:write(string.format(...), "\n") end
-- the record of a fighter by its bit mask
local function record(mask)
  local list, n = mask >= 0x80 and 0x7E0A6E or 0x7E0A64, 0
  while mask % 2 == 0 do mask = mask // 2; n = n + 1 end
  return 0x7E0000 + w(list + 2 * n)
end
-- before the numbers are drawn: X = record of the target
on(0x85D1CC, function(s)
  local x = 0x7E0000 + s["cpu.x"]
  local from = record(b(0x7FF44E))
  say("hit attack=%d defence=%d magicResist=%d extra=%d actor=%d target=%d kind=%d arg=%d flags=%d elements=%d chance=%d factor=%d hp=%d hpRange=%d mp=%d mpRange=%d resist=%d cover=%d nowHp=%d maxHp=%d nowMp=%d guts=%d ip=%d",
    (w(from + 0x29) + w(from + 0x37)) % 65536, (w(x + 0x2B) + w(x + 0x39)) % 65536, (w(x + 0x35) + w(x + 0x43)) % 65536, w(0x7FF4CA), b(0x7FF44E), b(0x7FF450), b(0x7FF454), w(0x7FF456), w(0x7FF45A), w(0x7FF45C), w(0x7FF45E), w(0x7FF460), w(0x7FF462), b(0x7FF464),
    w(0x7FF468), b(0x7FF46A), w(0x7FF4CC), b(0x7FF452), w(x + 0x11), w(x + 0x25), w(x + 0x13), b(x + 0x33), b(x + 0xBC))
end)
on(0x85D20B, function() say("drawn hpRange=%d mpRange=%d factor=%d resist=%d", b(0x7FF464), b(0x7FF46A), w(0x7FF460), w(0x7FF4CC)) end)
on(0x85D2C5, function(s) say("hp %d", s["cpu.a"]) end)
on(0x85D31B, function(s) say("mp %d", s["cpu.a"]) end)
on(0x85D5CD, function(s) say("ip %d", s["cpu.a"] % 256) end)
-- the end of Action_Apply for a target that lives, and for one that is dead
local function after(s)
  local x = 0x7E0000 + s["cpu.x"]
  say("after hp=%d mp=%d status=%d", w(x + 0x11), w(x + 0x13), b(x + 0x0F))
end
on(0x85D688, after)
-- a new level: hero, level, exp of the next one, the seven base values and what they have gained
on(0x81F7E9, function()
  local x, v = 0x7E0000 + w(0x7E00C1), {}
  for i = 0, 6 do v[#v + 1] = w(x + 0x51 + 2 * i) end
  for i = 0, 6 do v[#v + 1] = b(0x7E0A38 + i) end
  say("level %d %d %d %s", w(0x7E09FA), b(x + 0x0E), w(x + 0x62) + 65536 * b(x + 0x64), table.concat(v, " "))
end)
-- the reward: each enemy that is counted, then the sums and the exp of the party before and after
on(0x81FBDB, function() say("reward %d", b(0x7E09FA)) end)
local function sums(word)
  local v = {}
  for n = 0, 3 do
    local r = w(0x7E0A64 + 2 * n)
    v[#v + 1] = r == 0 and -1 or b(0x7E000F + r) % 8 >= 4 and -1 or w(0x7E005F + r) + 65536 * b(0x7E0061 + r)
  end
  say("%s %d %d %d %d %s", word, b(0x7E0B51) % 4, w(0x7E1605) + 65536 * b(0x7E1607), w(0x7E1608) + 65536 * b(0x7E160A), w(0x7E0A8A) + 65536 * b(0x7E0A8C), table.concat(v, " "))
end
on(0x81D9E1, function() sums("before") end)
on(0x81DD70, function() sums("sums") end)
-- poison: life and loss
on(0x81C6B9, function(s) say("poison %d %d", w(0x7E0011 + s["cpu.x"]), s["cpu.a"]) end)
-- the speed in the list of turns
on(0x85DD19, function() say("speed %d %d", w(0x7E0056), w(0x7E0054)) end)
on(0x85DD5D, function(s) say("goes %d", s["cpu.a"]) end)
on(0x81890A, function()
  for _, o in ipairs(ORDERS) do
    local at = w(0x859EEC + 2 * o[1])
    if b(0x7F0000 + at) ~= 0 then
      emu.write(0x7F0002 + at, o[4], mem)
      emu.write(0x7F0006 + at, o[2], mem)
      emu.write(0x7F0008 + at, o[3] % 256, mem)
      emu.write(0x7F0009 + at, o[3] // 256, mem)
    end
  end
end)
emu.addEventCallback(function() out:flush() end, emu.eventType.endFrame)
"""

STRONG = {str(n): {"level": 20, "hp": 900, "mp": 200, "stat": 60} for n in range(4)}
WEAK = {str(n): {"level": 5, "hp": 400, "mp": 60, "stat": 30, "wear": ["3F", "AD"]} for n in range(4)}
CHECKS = [
    ("weapons", {"poke": {"7E0BBC": "01"}, "heroes": WEAK, "party": [0, 1, 2, 3], "group": 40}, {}),
    ("spells", {"heroes": STRONG, "party": [0, 1, 2, 3], "group": 90}, {"0": [2, 4, 0xBF], "1": [2, 10, 0xBF], "2": [2, 26, 0x0F], "3": [2, 1, 0x81]}),
    ("things", {"heroes": STRONG, "party": [0, 1, 2, 3], "group": 120, "bag": {"3": 90, "190": 90}}, {"0": [3, 3, 1], "1": [3, 0x190, 0xBF], "2": [4, 0, 4]}),
    ("late", {"heroes": STRONG, "party": [0, 1, 2, 3], "group": 170}, {"0": [2, 7, 0xBF], "2": [4, 0, 4]}),
    ("first", {"heroes": {"0": {"level": 1, "hp": 900, "stat": 40}}, "group": 3}, {}),
    ("levels", {"poke": {"7E0BBC": "01", "7E0BBE": "8403", "7E0BD2": "8403", "7E0BD6": "D007", "7E0C21": "8403", "7E0C25": "D007"}, "group": 60}, {}),
    ("story", {"heroes": STRONG, "party": [0, 1, 2, 3], "battle": 6}, {"1": [2, 18, 0x81], "2": [2, 25, 1]}),
]


def play(action, orders, rom, out, frames):
    from snesdis.emu import jobs, mesen
    os.makedirs(out, exist_ok=True)
    log = os.path.join(out, "fight.log")
    m = mesen.Mesen(os.path.join(out, "home"))
    try:
        m.load(os.path.abspath(rom))
        jobs.use_rom(os.path.abspath(rom))
        table = ",".join("{%d,%d,%d,%d}" % (int(n), *o) for n, o in orders.items())
        source = "local OUT_PATH = %s\nlocal ORDERS = {%s}\n%s" % (json.dumps(log.replace("\\", "/")), table, LUA)
        job = {"id": "fight", "inputs": "inputs/start.inp", "action": action, "frames": frames, "profile": "fight"}
        from snesdis.emu import explore

        def press(_rng, _ctx, _opt):
            from snesdis.emu.inputs import _press, parse_buttons
            while True:
                yield from _press(parse_buttons("A"), 3, 9)
        explore.PROFILES["fight"] = press
        sid = []

        def begin(m_, _f, _w):
            if not sid:                                   # the job loads the ROM anew, and with it the scripts are gone
                sid.append(m_.load_script("fightlog", source))
        res = jobs.run_job(m, job, timeout=900, on_frame_extra=begin)
        text = m.script_log(sid[0])
        if "rror" in text:
            raise RuntimeError(text)
        ram = bytes(m.wram())
    finally:
        m.close()
    with open(log) as f:
        return f.read().split("\n"), res, ram


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def blow(h, d):
    """The number of life or magic points from what the action holds (docs/battle.md, "Damage")."""
    value = signed(h["hp"])
    base = abs(value) * d["factor"] // 16
    full = base + base * d["hpRange"] // 256
    if value >= 0:
        return full
    left = max(0, full - d["resist"] // 2) // 2
    return -(left - left * h["cover"] // 256)


def magic_points(h, d):
    value = signed(h["mp"])
    if value >= 0:
        return value + value * d["mpRange"] // 256
    base = -value - 1                                     # the code turns the bits over and does not add the 1
    return -max(0, base + base * d["mpRange"] // 256 - d["resist"] // 2)


def anger(damage, before, guts, sine):
    """IP for a blow of an enemy."""
    ratio = before and damage * 256 // before
    angle = (ratio * 64 + 128) // 256
    part = 2 * (256 - sine(angle + 64))
    g = min(255, min(guts, 199) * 128 // 100)
    return min(255, part * g // 256 + 12)


def read(lines):
    """[{hit fields, "drawn":, "hp":, ...}]"""
    out = []
    for line in lines:
        word, _, rest = line.partition(" ")
        if word == "hit":
            out.append({"hit": {k: int(v) for k, _, v in (x.partition("=") for x in rest.split())}})
        elif out and word in ("drawn", "after"):
            out[-1][word] = {k: int(v) for k, _, v in (x.partition("=") for x in rest.split())}
        elif out and word in ("hp", "mp", "ip"):
            out[-1][word + "Game"] = int(rest)
        elif word in ("level", "reward", "before", "sums", "poison", "speed"):
            out.append({word: [int(x) for x in rest.split()]})
        elif word == "goes":
            out[-1][word] = int(rest)
    return out


def at(bank, address):
    return (bank & 0x7F) * 0x8000 + (address & 0x7FFF)


def growth(rom, hero, level):
    """The seven base values without chance, and the exp of the next level (81:F87F, 81:F9E9)."""
    table = at(0x97, 0xB62C) + 0x70 * hero
    base, first = at(0x97, 0xB93C) + 14 * hero, at(0x97, 0xB99E) + 2 * hero
    values = []
    for i in range(7):
        total = sum(rom[table + 8 * (n // 8) + i] for n in range(1, level))
        values.append(rom[base + 2 * i] + 256 * rom[base + 2 * i + 1] + total // 16)
    step, total = 256 * rom[first] + rom[first + 1], 0
    for n in range(1, level + 1):
        if n > 1:
            step += step * (rom[table + 8 * (n // 8) + 7] + 1) // 256
        total += step
    return values, total // 256 - 10 if level < 98 else 9999999


def reward(rom, monster):
    r = at(0x96, 0x85C0)
    r += rom[r + 2 * monster] + 256 * rom[r + 2 * monster + 1]
    return [rom[r + n] + 256 * rom[r + n + 1] for n in (29, 31)]


def compare(blows, rom):
    """Counter of the numbers that agree, and lines about those that do not."""
    quarter = at(0x97, 0xB226)                            # a quarter of the sine, words of 1/256 (97:B226, read by 85:DE31)

    def sine(a):
        i = a if a <= 0x40 else 0x80 - a                  # no blow asks for more than half a turn
        return rom[quarter + 2 * i] | rom[quarter + 2 * i + 1] << 8
    good, bad = collections.Counter(), []

    def same(what, mine, game, b):
        if mine == game:
            good[what] += 1
        else:
            bad.append("%s: reckoned %s, the game has %s: %s" % (what, mine, game, b))

    def within(what, low, value, high, b):
        same(what, value if low <= value <= high else "%s to %s" % (low, high), value, b)
    exp = gold = 0
    before = None
    for b in blows:
        if "reward" in b:
            e, g = reward(rom, b["reward"][0])
            exp, gold = exp + e, gold + g
        elif "before" in b:
            before = b["before"]
            same("sum of exp and gold", (exp, gold), tuple(before[1:3]), b)
        elif "sums" in b and before:
            v = b["sums"]
            times = 4 if v[0] else 1
            same("sum of exp and gold", (times * exp, times * gold), tuple(v[1:3]), b)
            same("reward", [before[3] + v[2]] + [x if x < 0 else x + v[1] for x in before[4:]], v[3:], b)
        elif "level" in b:
            hero, level, nxt = b["level"][:3]
            values, gains = b["level"][3:10], b["level"][10:]
            mine, exp_next = growth(rom, hero, level)
            same("exp of the next level", exp_next, nxt, b)
            for i, v in enumerate(values):
                old = v - gains[i]
                within("base value", max(old, mine[i]), v, max(old, mine[i] + (4 if i != 5 and mine[i] else 0)), b)
        elif "poison" in b:
            life, loss = b["poison"]
            part = -(-life // 20)
            within("poison", max(1, part // 2), loss, max(1, (3 * part - 2) // 2), b)
        elif "speed" in b and "goes" in b:
            v, share = b["speed"]
            part = v * share // 256 + 1
            part += part >= 2
            within("speed", max(0, v - part), b["goes"], v + part - 2, b)
        h, d = b.get("hit"), b.get("drawn")
        if not h or not d or "hpGame" not in b or "mpGame" not in b:
            continue
        hp, mp = blow(h, d), magic_points(h, d)
        full = h["magicResist" if h["flags"] & 8 else "defence"]
        if signed(h["hp"]) < 0:                           # scripts `struck` may change both; those that do not are counted
            good["resistance"] += h["resist"] == full
        if h["kind"] == 1 and signed(h["hp"]) < 0:
            power, value = h["attack"] + h["extra"], -signed(h["hp"])
            if value in (2 * power, power // 2, (power + 1) // 2):
                good["attack halved or doubled"] += 1
            elif value != power:
                bad.append("attack: %d of %d: %s" % (value, power, b))
            else:
                good["attack"] += 1
        if h["hp"]:
            what = "healing" if hp > 0 else "critical" if d["factor"] != 16 else "magic" if h["flags"] & 8 else "weapon"
            same(what, hp, signed(b["hpGame"]), b)
        if h["mp"]:
            same("magic points", mp, signed(b["mpGame"]), b)
        if "after" in b and h["hp"]:
            same("life left", max(0, min(h["nowHp"] + hp, h["maxHp"])), b["after"]["hp"], b)
        if "ipGame" in b and hp < 0:
            dealt = min(-hp, h["nowHp"])
            same("IP", min(255, h["ip"] + anger(dealt, h["nowHp"], h["guts"], sine)), b["ipGame"], b)
    return good, bad


def one(job):
    name, action, orders, rom, out, frames = job
    lines, res, _ram = play(action, orders, rom, os.path.join(out, name), frames)
    with open(rom, "rb") as f:
        good, bad = compare(read(lines), f.read())
    return name, good, bad, res.get("foes"), res.get("wall")


ENEMY, ITEM, TIMES = 35, 3, 3


def edit(tree):
    """The two edits as text, in a copy of the asset tree."""
    import re

    def change(name, head, *steps):
        path = os.path.join(tree, "stats", name)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        begin = re.search(r"(?m)^%s\b" % head, text).start()
        end = text.find("\n" + head.split()[0] + " ", begin)
        part = text[begin:end]
        for pattern, new in steps:
            part, n = re.subn(pattern, new, part)
            if not n:
                raise SystemExit("%s: nothing to change in %s" % (pattern, head))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text[:begin] + part + text[end:])

    def more(m):
        return m[1] + str(int(m[2]) * TIMES)
    change("enemies.txt", "enemy %d" % ENEMY, (r"(?m)^(  attack = )(\d+)", more), (r"(?m)^(  maxHp = )(\d+)", more))
    change("items.txt", "item %d" % ITEM, (r"(?m)^(  change +hp, )(\d+)", more), (r"(?m)^(fight:\r?\n)", r"\1  change          mp, 25, 1\n"))
    change("items.txt", "item %d" % (ITEM + 1), (r"(?m)(^menu:\r?\n(?:  message.*\n)?)  change .*\n", r"\1"))      # the bank is full: as many bytes less there


def shown(blows):
    """What the fight says about the enemy and the item, as {what: sorted values}."""
    out = collections.defaultdict(set)
    for b in blows:
        h = b.get("hit")
        if not h or "hpGame" not in b:
            continue
        if h["actor"] >= 0x80 and h["kind"] == 1:
            out["attack of the enemy"].add(h["attack"])
            out["its damage"].add(-signed(b["hpGame"]))
        if h["target"] >= 0x80:
            out["life of the enemy"].add(h["maxHp"])
        if h["kind"] == 3 and h["arg"] == ITEM:
            out["life the item gives"].add(signed(b["hpGame"]))
            out["MP the item gives"].add(signed(b["mpGame"]))
        if h["kind"] == 3 and h["arg"] == ITEM + 1:
            out["life the next item gives"].add(signed(b["hpGame"]))
    return {k: sorted(v) for k, v in out.items()}


def mod(rom, build_dir, out, frames):
    import shutil
    import subprocess
    from snesdis import profile
    root = profile.current().root
    tree = os.path.join(build_dir, "tree")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(root, "assets"), tree)
    edit(tree)
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "build.py"), "--build-dir", build_dir, "--mod", "--assets", tree], capture_output=True, text=True)
    print((r.stdout or r.stderr).strip().split("\n")[-1])
    if r.returncode:
        print(r.stdout[-2000:])
        return 1
    action = {"heroes": {k: dict(v, hp=900, mp=100) for k, v in WEAK.items()}, "party": [0, 1, 2, 3], "group": 40, "bag": {"%X" % ITEM: 90, "%X" % (ITEM + 1): 90}}
    action["poke"] = {"7E%04X" % (0x0BAD + 0xBE * n + 0x74): "8403" for n in range(4)}     # room for the healing
    orders = {"0": [3, ITEM, 1], "1": [3, ITEM, 2], "2": [3, ITEM + 1, 4]}
    new = os.path.join(build_dir, "lufia2.sfc")
    wrong = 0
    with cf.ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:
        both = [pool.submit(play, action, orders, x, os.path.join(out, n), frames) for x, n in ((rom, "original"), (new, "changed"))]
        for name, x, job in zip(("original", "changed"), (rom, new), both):
            blows = read(job.result()[0])
            with open(x, "rb") as f:
                good, bad = compare(blows, f.read())
            print("%s: %s" % (name, "; ".join("%s %s" % (k, " ".join(map(str, v))) for k, v in sorted(shown(blows).items()))))
            print("   %d numbers as reckoned, %d not" % (sum(good.values()), len(bad)))
            wrong += len(bad) + (not good)
    return int(bool(wrong))


def main():
    from snesdis import profile
    root = profile.current().root
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("check", "show", "mod"))
    ap.add_argument("action", nargs="?")
    ap.add_argument("--rom", default=os.path.join(root, "baserom.sfc"))
    ap.add_argument("--orders", default="{}")
    ap.add_argument("--frames", type=int, default=9000)
    ap.add_argument("--out", default=os.path.join(root, "build", "emu", "fightlog"))
    ap.add_argument("--build-dir", default=os.path.join(root, "build", "fightmod"))
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.command == "show":
        lines, res, _ram = play(json.loads(a.action), json.loads(a.orders), a.rom, os.path.join(a.out, "show"), a.frames)
        for b in read(lines):
            print(json.dumps(b))
        print(json.dumps(res))
        return 0
    if a.command == "mod":
        return mod(a.rom, a.build_dir, a.out, a.frames)
    total, wrong = collections.Counter(), 0
    with cf.ProcessPoolExecutor(a.workers, max_tasks_per_child=1) as pool:
        for name, good, bad, foes, wall in pool.map(one, [(*c, a.rom, a.out, a.frames) for c in CHECKS]):
            print("%-8s %s s, enemies %s: %s" % (name, wall, foes, ", ".join("%d %s" % (n, k) for k, n in sorted(good.items())) or "nothing"))
            for x in bad[:4]:
                print("   " + x)
            total += good
            wrong += len(bad)
    print("%d numbers as reckoned (%s), %d not" % (sum(total.values()), ", ".join("%d %s" % (n, k) for k, n in sorted(total.items())), wrong))
    return int(bool(wrong) or not total)


if __name__ == "__main__":
    sys.exit(main())
