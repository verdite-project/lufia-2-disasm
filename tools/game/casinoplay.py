"""Plays the games of the casino and holds what they do against docs/casino.md.

    python tools/game/casinoplay.py check [--rounds N] [--game NAME] [--rom ROM] [--build-dir build/casinoplay]
                                                        every game: rounds played in the emulator, and the same rounds reckoned by the rules alone
    python tools/game/casinoplay.py mod   [--build-dir build/casinoplay]      changed wins, reels, tiles and a changed screen, built with --mod and played
    python tools/game/casinoplay.py odds                                      what the slot machines give back, by their reels

The game is started by the script of the map (tools/game/emu.py); a script in the emulator presses the buttons, by chance, where the game asks for them, and writes down
each random number that the game draws, each button that it takes, and at some places the coins, cards and reels. casinorules.py then plays the same rounds from the start
values: it must ask for the same random numbers in the same order and come to the same cards, reels, wins and coins.
"""
import argparse
import collections
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(TOOLS)
for _p in (TOOLS, os.path.join(TOOLS, "game"), os.path.join(TOOLS, "formats"), os.path.join(TOOLS, "formats", "casino")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import casinorules as rules     # noqa: E402
import snesdis                  # noqa: E402,F401
import cstree                   # noqa: E402
import cstables                 # noqa: E402

LUA = r"""
local out = assert(io.open(OUT_PATH, "w"))
local mem = emu.memType.snesMemory
local function b(a) return emu.read(a, mem) end
local function on(pc, fn)
  emu.addMemoryCallback(function() fn(emu.getState()) end, emu.callbackType.exec, pc, pc, emu.cpuType.snes, mem)
end
local function dump(a, n)
  local t = {}
  for i = 0, n - 1 do t[#t + 1] = string.format("%02X", b(a + i)) end
  return table.concat(t)
end
-- where the routine was called: jsr leaves the address of its last byte on the stack
local function caller(s, far)
  local at = 0x7E0000 + s["cpu.sp"]
  return (b(at + 1) + 256 * b(at + 2) - (far and 3 or 2)) % 65536
end
local open, context = false, ""
local site, bets, codes = 0, 0, 0
math.randomseed(SEED)
local function chance(n) return math.random(n) == 1 end
local function one(list) return list[math.random(#list)] end
-- buttons: bit in the high byte, bit in the low byte
local BUTTON = {B = {0x80, 0}, Y = {0x40, 0}, Select = {0x20, 0}, Start = {0x10, 0}, Up = {8, 0}, Down = {4, 0}, Left = {2, 0}, Right = {1, 0}, A = {0, 0x80}, X = {0, 0x40}, L = {0, 0x20}, R = {0, 0x10}}
-- what is pressed where: by the place that reads the pad
local function choose()
  if site == 0xDC5C then
    if context == "stop" then return chance(12) and one({"A", "X", "Y", "R"}) or "" end
    if CODE ~= "" and codes == 0 then codes = 1; return "Select" end
    if LINES == 0 then return chance(4) and one({"Up", "Up", "A"}) or "" end
    if bets < LINES then return "Up" end
    return "A"
  elseif site == 0xEEA1 then
    codes = codes + 1
    local n = 1
    for word in string.gmatch(CODE, "%S+") do
      n = n + 1
      if n == codes then return word end
    end
    return "B"
  elseif context == "again" then return "A"
  elseif context == "card" then return chance(4) and one({"Left", "Right", "A"}) or ""
  elseif context == "chance" then return one({"A", "A", "B"})
  elseif site == 0xA77E then return one({"A", "A", "B"})
  elseif site == 0xC350 then return chance(3) and one({"A", "A", "Up", "Down", "Left", "Right", "L", "R", POKER}) or ""
  elseif site == 0xD2FE then return chance(3) and one({"A", "Up", "Down", "Left", "Right", "L", "R"}) or ""
  elseif site == 0xC9D0 and BALLS > 0 then return "A"
  elseif site == 0xC9D0 then return chance(20) and one({"Up", "Down", "Left", "Right", "A"}) or ""
  elseif site == 0xC919 then return chance(12) and "A" or ""
  end
  return "A"
end
on(0x849F1A, function(s)
  if not open then return end
  site = caller(s, false)
  local keys = choose()
  if keys ~= "" then
    local k = BUTTON[keys]
    emu.write(0x7E004B, k[1], mem); emu.write(0x7E0047, k[1], mem)
    emu.write(0x7E004A, k[2], mem); emu.write(0x7E0046, k[2], mem)
  else
    emu.write(0x7E004B, 0, mem); emu.write(0x7E004A, 0, mem)
  end
end)
on(0x849FFE, function(s)
  if open and (s["cpu.a"] ~= 0 or site == 0xDC5C) then out:write(string.format("P %04X %04X\n", site, s["cpu.a"])) end
end)
-- the balls in the drum draw thousands of numbers for their way: only their count is written, in front of the next line
local from, limit, drum, drawn = 0, 0, false, 0
for _, pc in ipairs(DRUM) do
  emu.addMemoryCallback(function() drum = true end, emu.callbackType.exec, 0x840000 + pc, 0x840000 + pc, emu.cpuType.snes, mem)
end
local file = out
out = {write = function(_, ...) if drawn > 0 then file:write("S ", drawn, "\n"); drawn = 0 end; file:write(...) end, flush = function() file:flush() end}
emu.addMemoryCallback(function()
  if drum then drawn = drawn + 1; return end
  local s = emu.getState()
  from, limit = caller(s, true), s["cpu.a"] % 256
end, emu.callbackType.exec, 0x808299, 0x808299, emu.cpuType.snes, mem)
emu.addMemoryCallback(function()
  if drum then drum = false; return end
  if open then out:write(string.format("R %04X %02X %02X\n", from, limit, emu.getState()["cpu.a"] % 256)) end
end, emu.callbackType.exec, 0x8082C2, 0x8082C2, emu.cpuType.snes, mem)
on(0x84A689, function(s) open = true; out:write("N ", dump(0x7E0521, 57), "\n") end)
on(0x84E194, function() context = "bet"; bets = 0 end)
on(0x84F648, function() context = "bet"; bets = 0 end)
on(0x84E2A8, function() bets = bets + 1 end)
on(0x84F74E, function() bets = bets + 1 end)
on(0x84DE6E, function() context = "stop" end)
on(0x84AB23, function() context = "again" end)
on(0x84B027, function() context = "card" end)
on(0x84B060, function() context = "" end)
on(0x84AB5E, function() context = "" end)
on(0x84CAF1, function(s) context = caller(s, false) < 0xCA90 and "chance" or "again" end)
on(0x84CB5A, function() context = "" end)
-- other hands on the table before they are compared: each guest gets one of a kind that seldom comes by itself
local function card(rank, suit) return 256 * (suit or math.random(0, 3)) + rank end
local function hand(kind)
  local s, a, c = math.random(0, 3), math.random(2, 9), math.random(10, 13)
  if BLACK then
    if kind == 1 then return {card(1, 0), card(11, 0)}
    elseif kind == 2 then return {card(1, 1), card(c)}
    elseif kind == 3 then return {card(7, 0), card(7, 1), card(7, 2)}
    elseif kind == 4 then return {card(a % 7 + 1, 0), card(a % 7 + 1, 1), card(a % 7 + 1, 3)}
    elseif kind == 5 then return {card(6, s), card(8, s), card(7, s)}
    elseif kind == 6 then return {card(2), card(1), card(3), card(4), card(math.random(1, 9))}
    elseif kind == 7 then return {card(9), card(1), card(1), card(1)}
    elseif kind == 8 then return {card(8), card(7), card(6)} end
    return {card(a), card(c)}
  end
  if kind == 1 then return {card(a), card(c), card(a), card(1), card(c == 13 and 12 or 13)}
  elseif kind == 2 then return {card(a), card(c), card(1), card(a), card(c)}
  elseif kind == 3 then return {card(a), card(1), card(a), card(c), card(a)}
  elseif kind == 4 then return {card(a, 0), card(a + 2, 1), card(a + 1), card(a + 4), card(a + 3)}
  elseif kind == 5 then return {card(a, s), card(c, s), card(1, s), card(a == 2 and 5 or a - 1, s), card(c == 13 and 11 or c + 1, s)}
  elseif kind == 6 then return {card(a), card(c), card(c), card(a), card(c)}
  elseif kind == 7 then return {card(a), card(a), card(c), card(a), card(a)}
  elseif kind == 8 then return {card(a, s), card(a + 2, s), card(a + 1, s), card(a + 4, s), card(a + 3, s)}
  elseif kind == 9 then return {card(1, s), card(12, s), card(11, s), card(10, s), card(13, s)}
  elseif kind == 10 then return {card(1, 0), card(12, 1), card(11), card(10), card(13)} end
  return {card(2), card(12), card(a == 2 and 3 or a), card(10), card(1)}
end
local turn = 0
if HANDS > 0 then
  on(BLACK and 0x84A88A or 0x84B922, function()
    if not open then return end
    turn = turn + 1
    for k = 0, 3 do
      local here, count = 0x7E709E + 10 * k, 0x7E70C6 + 2 * k
      if BLACK or b(count) == 5 and b(0x7E7107 + 2 * k) > 0 then
        local h = hand(k == 0 and turn % (BLACK and 9 or 11) + 1 or math.random(k == 3 and BLACK and 7 or 1, 11))
        for i = 0, 4 do
          local v = h[i + 1] or 0
          emu.write(here + 2 * i, v % 256, mem); emu.write(here + 2 * i + 1, v // 256, mem)
        end
        emu.write(count, #h, mem)
      end
    end
    out:write("H ", dump(0x7E709E, 40), " ", dump(0x7E70C6, 8), "\n")
  end)
end
-- other balls, once the board lies still: they fill one to three lines, with a last ball that may fill the next, and bonus numbers among them
if BALLS > 0 then
  on(0x84D1EF, function()
    if not open then return end
    turn = turn + 1
    local order, taken, rest = {}, {}, {}
    local function take(cell) if #order < 13 and not taken[cell] then taken[cell] = true; order[#order + 1] = cell end end
    local r, q, c = math.random(0, 4), math.random(1, 4), math.random(0, 4)
    q = (r + q) % 5
    if turn % 4 == 3 then for i = 0, 4 do take(10 + i); take(5 * i + 2); take(6 * i) end end
    for i = 0, 4 do take(5 * r + i) end
    if turn % 4 == 1 then for i = 0, 4 do take(5 * i + c) end end
    if turn % 4 == 2 then for i = 0, 4 do take(5 * q + i) end end
    local gap
    for i = 0, 4 do if i ~= c or turn % 4 ~= 0 then take(5 * q + i) else gap = 5 * q + i end end
    while #order < 13 do local cell = math.random(0, 24); if cell ~= gap then take(cell) end end
    for cell = 0, 24 do if not taken[cell] and cell ~= gap then rest[#rest + 1] = cell end end
    if gap then table.insert(rest, chance(3) and 3 or 1, gap) end
    local function number(cell) return b(0x7E70B8 + 2 * cell) end
    local function put(k, cell) emu.write(0x7E714E + 2 * k, number(cell), mem) end
    for k = 1, 13 do put(k, order[k]) end
    for k = 14, 24 do put(k, rest[k - 13]) end
    put(0, rest[12])
    local even = {}
    for _, cell in ipairs(order) do if number(cell) % 2 == 0 then even[#even + 1] = number(cell) end end
    emu.write(0x7E71FE, one(even), mem); emu.write(0x7E71FF, 0, mem)
    emu.write(0x7E7200, one(even), mem); emu.write(0x7E7201, 0, mem)
    out:write("B ", dump(0x7E714E, 100), " ", dump(0x7E71FE, 4), "\n")
  end)
end
for _, c in ipairs(CHECKS) do
  on(0x840000 + c[1], function(s)
    if not open then return end
    local t = {string.format("K %04X", c[1])}
    for i = 2, #c, 2 do t[#t + 1] = dump(0x7E0000 + c[i], c[i + 1]) end
    out:write(table.concat(t, " "), "\n")
  end)
end
on(0x84A6F4, function() out:write("E ", dump(0x7E0B55, 3), "\n"); open = false; out:flush() end)
emu.addEventCallback(function() out:flush() end, emu.eventType.endFrame)
"""

COINS, DIRECT = (0x0B55, 3), (0x0000, 2)
SLOT = (0x7000, 6), (0x716C, 18)
# where the values are written down: address in bank 84, then what
CHECKS = {
    0xDB69: (COINS, *SLOT, (0x71AE, 2)), 0xE348: (DIRECT, (0x7146, 0x26), (0x7140, 6)),
    0xF460: (COINS, (0x7000, 6)), 0xF550: (DIRECT, (0x7146, 0x26), (0x7140, 6)),
    0xA71B: (COINS, (0x7036, 104), (0x69DC, 2)), 0xB060: ((0x689C, 2),), 0xAA23: (COINS, (0x709E, 40), (0x70C6, 8), (0x70CE, 8), (0x70E7, 8), (0x7107, 6), (0x69DC, 2)),
    0xB862: (COINS, (0x7036, 104), (0x714B, 2)), 0xB922: ((0x709E, 40), (0x7107, 8), (0x710F, 8), (0x713F, 2)), 0xB93A: (DIRECT, (0x7107, 8), (0x69DC, 2)),
    0xC8CC: (COINS, (0x69DC, 2), (0x70B8, 50), (0x714E, 100)), 0xC9F9: ((0x70B8, 50), (0x71B2, 28)), 0xD4BF: (DIRECT, (0x69E2, 2), (0x71CA, 2)),
}
F0, F1, F4, F5, F6, F2, F7 = ({"warp": "87", "at": [27, 7], "command": c} for c in ("8BCE93", "8BD046", "8BD321", "8BD113", "8BD296", "8BD7A4", "8BD7A1"))
F3 = {"warp": "16", "at": [4, 9], "command": "88A7F2"}


def play(rom, home, action, coins, rounds, seed, start, options, frames):
    """(log, video memory at the end) of one visit: until so many rounds were played, `start` being the place where a round begins, or the game was left."""
    from snesdis.emu import inputs, mesen
    from snesdis.emu.game import GAME
    from snesdis.emu import jobs
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home)
    log = os.path.join(home, "casino.log")
    values = dict({"SEED": seed, "CODE": "", "LINES": 0, "POKER": "A", "HANDS": 0, "BALLS": 0, "BLACK": False, "OUT_PATH": log.replace("\\", "/")}, **options)
    source = "".join("local %s = %s\n" % (k, json.dumps(v)) for k, v in values.items())
    source += "local DRUM = {%s}\n" % ",".join(map(str, rules.Bingo.DRUM))
    source += "local CHECKS = {%s}\n" % ",".join("{%s}" % ",".join(map(str, (at, *(x for p in parts for x in p)))) for at, parts in CHECKS.items())
    m = mesen.Mesen(os.path.join(home, "home"))
    try:
        m.load(os.path.abspath(rom))
        jobs.use_rom(os.path.abspath(rom))
        source_inputs, done = inputs.InputSource.from_file(os.path.join(ROOT, "inputs", "start.inp")), []

        def begin(m_, _f):
            mask, _ = source_inputs.next(None)
            if mask is None:
                done.append(1)
                return True
            m_.set_input(inputs.mask_to_names(mask))
            return False
        m.run(begin, 60000, timeout=600)
        GAME.new_run({})
        GAME.start(m, GAME.compile_action(dict(action, poke={"7E0B55": coins.to_bytes(3, "little").hex()})))
        sid = m.load_script("casinoplay", source + LUA)
        seen, size, end = [0], [0], []

        def frame(m_, f):
            w = m_.wram()
            GAME.advance(m_, w)
            m_.set_input([])
            if f % 60 == 0 and os.path.getsize(log) != size[0]:
                size[0] = os.path.getsize(log)
                with open(log) as g:
                    text = g.read()
                seen[0] = text.count("K %04X" % start)
                if seen[0] > rounds or "\nE " in text:
                    end.append(1)
                    return True
            return False
        used = m.run(frame, frames, timeout=900)
        text = m.script_log(sid)
        if "rror" in text:
            raise RuntimeError(text)
        if not end:
            raise RuntimeError("%d rounds in %d frames, not %d" % (seen[0] - 1, used, rounds))
        video = m.mem(mesen.MEM_VRAM)
    finally:
        m.close()
    with open(log) as g:
        return g.read(), video


# ---- the visits -------------------------------------------------------------------------------------------------------------------------------------
Visit = collections.namedtuple("Visit", "name title action coins rounds seed options game settings")


def codes(rom):
    """The codes of the help pages, from the ROM: each a line of buttons without the B at its end."""
    table = next(t for t in cstables.TABLES if t.name == "Slot_Codes")
    return [" ".join(line.split()[2:-1]) for line in table.show(cstree.cut(rom, table.at, table.size))]


def visits(rom):
    c = codes(rom)
    out = [Visit("blackjack-%d" % k, "blackjack", F0, 10000, 20, k, {}, "Blackjack", {}) for k in (1, 2, 3)]
    out += [Visit("poker-%d" % k, "poker", F4, 10000, 15, k, {"POKER": "B" if k == 3 else "A"}, "Poker", {}) for k in (1, 2, 3)]
    out += [Visit("blackjack-hands", "blackjack, given hands", F0, 10000, 30, 4, {"HANDS": 1, "BLACK": True}, "Blackjack", {}),
            Visit("poker-hands", "poker, given hands", F4, 10000, 30, 5, {"HANDS": 1}, "Poker", {})]
    out += [Visit("bingo-balls-%d" % k, "bingo, given balls", F1, 10000, 10, 10 + k, {"BALLS": 1}, "Bingo", {}) for k in (1, 2)]
    # few coins: the bet stops at what one has, a raise puts one out of the round, and at the end the game sends one away
    out += [Visit("few-blackjack", "few coins", F0, 120, 20, 6, {}, "Blackjack", {}), Visit("few-poker", "few coins", F4, 150, 20, 7, {}, "Poker", {}),
            Visit("few-skill", "few coins", F2, 65, 40, 8, {"LINES": 3}, "SkillSlot", {}), Visit("few-auto", "few coins", F5, 63, 40, 9, {"LINES": 2}, "AutoSlot", {"coin": 10})]
    out += [Visit("bingo-%d" % k, "bingo", F1, 10000, 7, k, {}, "Bingo", {}) for k in (1, 2, 3, 4)]
    out += [Visit("skill-%d" % k, "skill slot", F7 if k == 5 else F2, 10000, 40, k, {"LINES": 3 * (k > 0), "CODE": c[k - 1] if 0 < k < 5 else ""}, "SkillSlot", {"code": k if k < 5 else 0})
            for k in range(6)]
    out += [Visit("auto-%d-%d" % (coin, k), "auto slot, %d" % coin, action, 1000 * coin, 30, k + coin, {"LINES": 5 * (k == 2)}, "AutoSlot", {"coin": coin})
            for coin, action in ((1, F3), (10, F5), (100, F6)) for k in (1, 2)]
    return out


def visit(v, path, out):
    return play(path, os.path.join(out, v.name), v.action, v.coins, v.rounds, v.seed, getattr(rules, v.game).start_place, v.options, 1500 * v.rounds + 20000)


def reckon(v, log, rom, **more):
    """(what was counted, None or what differs first)"""
    game = getattr(rules, v.game)(log, rom, **dict(v.settings, **more))
    try:
        game.play()
    except rules.Mismatch as e:
        return game, str(e)
    if not game.count["rounds"]:
        return game, "no round was played"
    return game, None


def slowest_first(jobs):
    return sorted(jobs, key=lambda v: -v.rounds * {"Bingo": 9, "Poker": 2, "Blackjack": 1.5}.get(v.game, 1))


def check(path, out, only, workers, rounds):
    os.makedirs(out, exist_ok=True)
    with open(path, "rb") as f:
        rom = f.read()
    todo = [v._replace(rounds=rounds or v.rounds) for v in visits(rom) if not only or v.name.startswith(only)]
    if not todo:
        raise SystemExit("error: no visit begins with %r: %s" % (only, " ".join(v.name for v in visits(rom))))
    total, wrong, compared, drawn = collections.defaultdict(collections.Counter), 0, collections.Counter(), collections.Counter()
    with cf.ProcessPoolExecutor(workers, max_tasks_per_child=1) as pool:
        jobs = [(v, pool.submit(visit, v, path, out)) for v in slowest_first(todo)]
        for v, job in jobs:
            game, bad = reckon(v, job.result()[0], rom)
            total[v.title].update(game.count)
            compared[v.title] += game.compared
            drawn[v.title] += game.drawn
            if bad:
                wrong += 1
                print("%s, after %d rounds: %s" % (v.name, game.count["rounds"], bad))
    for title in dict.fromkeys(v.title for v in todo):
        c = total[title]
        print("%-24s %3d rounds, %3d won; %d values and %d random numbers as reckoned" % (title, c.pop("rounds"), c.pop("won"), compared[title], drawn[title]))
        for k, n in sorted(c.items()):
            if n:
                print("     %5d %s" % (n, k))
    print("%d visits, %d differ from the rules" % (len(todo), wrong))
    return int(bool(wrong))


def odds(path):
    """What the machines give back: every place of the reels of the auto slot counted once, and the odds of the aims of the skill slot."""
    with open(path, "rb") as f:
        rom = f.read()
    names = ("", "seven", "bar", "orb", "ship", "chest", "ghost", "cherry")
    for coin, who in ((1, "1 coin"), (10, "10 and 100 coins")):
        game = rules.AutoSlot("N " + "00" * 57, rom, coin)
        for lines in (1, 3, 5):
            units, won, kinds = 0, 0, collections.Counter()
            for a in range(5, 26):
                for b in range(5, 26):
                    for c in range(5, 26):
                        game.results = [a, b, c]
                        n = game.win(lines)
                        units, won = units + n, won + (n > 0)
                        if lines == 1:
                            kinds.update(symbol for equal, symbol in game.shown(game.results)[0][:1] if equal == 2)
            print("auto slot, %-16s %d lines: %5d of 9261 places win, %.1f %% of the coins come back" % (who, lines, won, 100 * units / 9261 / lines))
            if lines == 1:
                print("     three on the line: " + ", ".join("%s %d" % (names[k], kinds[k]) for k in range(1, 8)))
    game = rules.SkillSlot("N " + "00" * 57, rom)
    for mood in range(6):
        print("skill slot, mood %d: sevens 1 in %d, bars 1 in %d, with three lines" % (mood, game.big_odds[mood], game.small_odds[mood]))
    return 0


# ---- changed files ----------------------------------------------------------------------------------------------------------------------------------
PLAIN, CHANGED_WIN = "AUTOSLOT_WIN_PLAIN", 25
FRONT, SHEET = "autoslot_front", "autoslot"
TILES_AT, SYMBOLS = 0x8000, 29                  # bytes in the video memory


def change(top):
    """More orbs, bars and sevens on the reels, another win for three of them, a tile in its opposite colours, and parts of two rows of the screen changed for each other."""
    t = cstree.read(top)
    strips = bytearray(t.tables["AutoSlot_ReelStrips"])
    seven, bar, orb = strips[3:6]
    for reel in range(3):
        for i in range(8, 24):
            strips[SYMBOLS * (reel + 3) + i] = (orb, bar, orb, seven)[i % 4]
    t.tables["AutoSlot_ReelStrips"] = bytes(strips)
    cells = t.screens[FRONT]
    much = collections.Counter(w & 0x3FF for w in cells)
    sheet = bytearray(t.sheets[SHEET])
    tile = next(n for n, _k in much.most_common() if len(set(sheet[32 * n:32 * n + 32])) > 4)
    sheet[32 * tile:32 * tile + 32] = bytes(255 - b for b in sheet[32 * tile:32 * tile + 32])
    t.sheets[SHEET] = bytes(sheet)
    a, b, n = 32 * 2 + 8, 32 * 25 + 8, 16       # the game draws nothing here; at the ends of the rows it changes the palette
    cells[a:a + n], cells[b:b + n] = cells[b:b + n], cells[a:a + n]
    cstree.write_tree(t, top, look=False)
    path = os.path.join(top, "wins.txt")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace(PLAIN + " 10 ", "%s %d " % (PLAIN, CHANGED_WIN)))


def run(*words):
    r = subprocess.run([sys.executable, *words], capture_output=True, text=True, cwd=ROOT)
    print((r.stdout or r.stderr).strip().split("\n")[-1])
    if r.returncode:
        raise SystemExit(r.stdout[-2000:] + r.stderr[-2000:])


def screen_at(video, cells):
    """Where the video memory holds the map of a screen: the place that agrees with most of its cells."""
    def equal(at):
        return sum(video[at + 2 * i] | video[at + 2 * i + 1] << 8 == w for i, w in enumerate(cells))
    return max(range(0, 0x10000, 0x800), key=equal)


def shown(video, t):
    """{cell: its 64 pixels with palette} as the video memory has them, and as the files t have them."""
    at = screen_at(video, t.screens[FRONT])

    def cell(w, sheet):
        n = w & 0x3FF
        return w >> 10, sheet[32 * n:32 * n + 32]
    seen = [cell(video[at + 2 * i] | video[at + 2 * i + 1] << 8, video[TILES_AT:]) for i in range(len(t.screens[FRONT]))]
    return seen, [cell(w, t.sheets[SHEET]) for w in t.screens[FRONT]]


def mod(path, out):
    tree, new = os.path.join(out, "tree"), os.path.join(out, "changed", "lufia2.sfc")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    change(os.path.join(tree, "casino"))
    run(os.path.join("tools", "build.py"), "--build-dir", os.path.dirname(new), "--mod", "--assets", tree)
    run(os.path.join("tools", "formats", "casino", "cli.py"), "wins", "--rom", new, "--assets", os.path.join(tree, "casino"))
    v = Visit("mod", "", F5, 10000, 40, 1, {"LINES": 5}, "AutoSlot", {"coin": 10})
    with cf.ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:
        both = [pool.submit(visit, v._replace(name=n), x, out) for n, x in (("mod-original", path), ("mod-changed", new))]
        (old_log, old_video), (new_log, new_video) = (j.result() for j in both)
    roms = [open(x, "rb").read() for x in (path, new)]
    old_wins, new_wins = (1000, 300, 10), (1000, 300, CHANGED_WIN)
    wrong = 0

    def ask(what, good, note=""):
        nonlocal wrong
        wrong += not good
        print("%-4s %s%s" % ("ok" if good else "BAD", what, note and "  (%s)" % note))
    for what, log, rom, wins, fits in (
            ("the original plays by the old reels and wins", old_log, roms[0], old_wins, True), ("the changed game plays by the new reels and wins", new_log, roms[1], new_wins, True),
            ("the changed game does not play by the old reels", new_log, roms[0], new_wins, False), ("the changed game does not pay the old wins", new_log, roms[1], old_wins, False),
            ("the original does not pay the new wins", old_log, roms[0], new_wins, False)):
        game, bad = reckon(v, log, rom, wins=wins)
        ask(what, (bad is None) == fits, bad or "%d rounds, %d won, %d units" % tuple(game.count[k] for k in ("rounds", "won", "units")))
    before, after = cstree.read(os.path.join(ROOT, "assets", "casino")), cstree.read(os.path.join(tree, "casino"))
    (seen_old, files_old), (seen_new, files_new) = shown(old_video, before), shown(new_video, after)
    cells = [i for i, (a, b) in enumerate(zip(files_old, files_new)) if a != b]
    turned = [i for i in cells if before.screens[FRONT][i] == after.screens[FRONT][i]]
    for what, some in (("the changed tile", turned), ("the changed rows of the screen", [i for i in cells if i not in turned])):
        ask("%s: the original shows the old files" % what, some and all(seen_old[i] == files_old[i] for i in some), "%d cells" % len(some))
        ask("%s: the changed game shows the new files" % what, some and all(seen_new[i] == files_new[i] for i in some), "%d cells" % len(some))
        ask("%s: the original does not show the new files" % what, not any(seen_old[i] == files_new[i] for i in some))
    return int(bool(wrong))


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("command", choices=("check", "mod", "odds"))
    a.add_argument("--game", default="", help="only the visits that begin with this: blackjack, poker, bingo, skill, auto")
    a.add_argument("--rounds", type=int, default=0, help="rounds of each visit, instead of what the list says")
    a.add_argument("--jobs", type=int, default=6)
    a.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    a.add_argument("--build-dir", default=os.path.join(ROOT, "build", "casinoplay"))
    a = a.parse_args()
    began, out = time.time(), os.path.abspath(a.build_dir)
    if a.command == "odds":
        return odds(a.rom)
    result = mod(a.rom, out) if a.command == "mod" else check(a.rom, out, a.game, a.jobs, a.rounds)
    print("%d s" % (time.time() - began))
    return result


if __name__ == "__main__":
    sys.exit(main())
