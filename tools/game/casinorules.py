"""The games of the casino by their rules (docs/casino.md), without the emulator.

A game takes an iterator over the lines that casinoplay.py has from a visit: `R place limit result` a random number, `P place buttons` a button, `K place dumps`
values of the game, `H` hands and `B` balls that the tool gave, `S n` numbers that only move the picture, `N dump` the generator at the start, `E coins` the end. rnd() and pad() give what the rules ask for and refuse anything else; check() compares.
What a game decides, deals, wins and pays is reckoned here; from the lines come the random numbers, the buttons, the first deck and the coins that the player brings.
Tables that belong to the game (reels, odds, steps) are read from the ROM.
"""
import collections

MOST = 9999999


class Mismatch(Exception):
    pass


def signed(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class Generator:
    """The 55 numbers of 80:8299."""

    def __init__(self, dump):
        b = bytes.fromhex(dump)
        self.numbers, self.place = list(b[:55]), b[56]

    def next(self, limit):
        self.place += 1
        if self.place >= 55:
            for i in range(24):
                self.numbers[i] ^= self.numbers[i + 31]
            for i in range(24, 55):
                self.numbers[i] ^= self.numbers[i - 24]
            self.place = 0
        return limit * self.numbers[self.place] >> 8


class Game:
    def __init__(self, text, rom):
        self.lines, self.at, self.rom = [x.split() for x in text.split("\n") if x], 0, rom
        self.count, self.drawn, self.compared = collections.Counter(), 0, 0
        if self.lines[0][0] != "N":
            raise Mismatch("the log does not begin with the generator")
        self.random = Generator(self.lines[0][1])
        self.at = 1

    def bank84(self, a, n):
        return self.rom[0x20000 + a - 0x8000:][:n]

    def words84(self, a, n):
        b = self.bank84(a, 2 * n)
        return [b[2 * i] | b[2 * i + 1] << 8 for i in range(n)]

    def look(self):
        """The next line; `S n`: numbers that only move the picture were drawn, which the generator must skip."""
        while self.at < len(self.lines):
            x = self.lines[self.at]
            if x[0] != "S":
                return x
            for _i in range(int(x[1])):
                self.random.next(0)
            self.drawn += int(x[1])
            self.at += 1
        raise EOFError

    def held(self, x):
        want = self.random.next(int(x[2], 16))
        self.drawn += 1
        if want != int(x[3], 16):
            raise Mismatch("line %d: the generator gives %d, the game had %s" % (self.at + 1, want, " ".join(x)))

    def take(self, kind, place, what):
        x = self.look()
        if x[0] != kind or place is not None and int(x[1], 16) not in (place if isinstance(place, tuple) else (place,)):
            raise Mismatch("line %d: the rules ask for %s, the game has %s" % (self.at + 1, what, " ".join(x)[:60]))
        self.at += 1
        return x

    def rnd(self, limit, place=None):
        x = self.take("R", place, "a random number below %s" % limit)
        if limit is not None and int(x[2], 16) != limit & 0xFF:
            raise Mismatch("line %d: the rules draw below %d, the game below %d" % (self.at, limit & 0xFF, int(x[2], 16)))
        self.held(x)
        return int(x[3], 16)

    def pad(self, *places):
        return int(self.take("P", places, "a button at %s" % " ".join("%04X" % p for p in places))[2], 16)

    def values(self, place):
        return [bytes.fromhex(v) for v in self.take("K", place, "the values at %04X" % place)[2:]]

    def next_is(self, kind, place=None):
        try:
            x = self.look()
        except EOFError:
            return False
        return x[0] == kind and (place is None or int(x[1], 16) == place)

    def same(self, what, want, got):
        self.compared += 1
        if want != got:
            raise Mismatch("line %d: %s: the rules say %s, the game has %s" % (self.at, what, want, got))

    def leave(self):
        self.same("coins at the end", self.coins, int.from_bytes(bytes.fromhex(self.take("E", None, "the end")[1]), "little"))

    def pay(self, amount):
        """Casino_PayWin and Bingo_PayWin: units of 10000, 1000 ... 1 by a signed comparison."""
        amount &= 0xFFFF
        unit = 10000
        while True:
            left = amount - unit & 0xFFFF
            if left & 0x8000:
                if unit == 1:
                    return
                unit //= 10
            else:
                amount = left
                self.coins = min(MOST, self.coins + unit)

    def play(self):
        """Rounds until the lines end."""
        try:
            self.start()
            while self.round():
                pass
        except EOFError:
            pass
        return self


def words(b):
    return [b[i] | b[i + 1] << 8 for i in range(0, len(b), 2)]


def number(b):
    return int.from_bytes(b, "little")


# ---- slot machines ----------------------------------------------------------------------------------------------------------------------------------
SEVENS, BARS, CHERRY = 1, 2, 7
SYMBOL, TOP_SPEED = 0x1C00, 0x0B00
PAD = 0xDC55


class Reels(Game):
    def __init__(self, text, rom, strips=0xF215):
        super().__init__(text, rom)
        self.strips = [list(self.bank84(strips + 29 * i, 29)) for i in range(3)]
        self.steps = self.words84(0xF1F5, 16)
        self.speeds, self.offsets, self.results, self.mask = [0] * 3, [0] * 3, [0] * 3, 7

    def frame(self):
        for i in range(3):
            if self.speeds[i]:
                t = self.offsets[i] + self.speeds[i]
                if t >= SYMBOL:
                    self.places[i] = self.before(i)
                    t -= SYMBOL
                self.offsets[i] = t

    def before(self, i):
        return self.places[i] - 1 if self.places[i] > 5 else 25

    def button(self):
        """Slot_ReadPad: a random number for nothing, a frame, the pad."""
        self.rnd(None, PAD)
        self.frame()
        return self.pad(0xDC5C)

    def start_reels(self):
        clock, step, first = [8, 8, 8], [4, 2, 0], 0
        self.speeds[0] = 0x100
        while True:
            for i in range(first, 3):
                clock[i] -= 1
                if clock[i]:
                    continue
                frames = self.steps[step[i]]
                if frames:
                    clock[i], self.speeds[i] = frames, self.steps[step[i] + 1]
                    step[i] += 2
                else:
                    self.speeds[i] = TOP_SPEED
                    first += 1
                    if first == 3:
                        return
            self.frame()

    def shown(self, places, mask=None):
        """[(equal symbols less 1, symbol)] of the five lines, and the symbols: [middle, upper, lower] of each reel. A reel that turns shows 0."""
        m = self.mask if mask is None else mask
        s = [[self.strips[i][p + k] + 1 & m for k in (1, 0, 2)] if p else [0, 0, 0] for i, p in enumerate(places)]
        out = []
        for a, b, c in [(s[0][k], s[1][k], s[2][k]) for k in range(3)] + [(s[0][1], s[1][0], s[2][2]), (s[0][2], s[1][0], s[2][1])]:
            pairs = [x for x, y in ((a, b), (a, c)) if x == y] or [x for x, y in ((b, c),) if x == y]
            out.append((len(pairs), pairs[0] if pairs else 0))
        return out, s


class AutoSlot(Reels):
    """The machine that stops by itself; coin: coins for a line."""
    start_place = 0xF460

    def __init__(self, text, rom, coin, wins=(1000, 300, 10)):
        super().__init__(text, rom, 0xF824 + (0 if coin & 1 else 87))
        self.coin, self.wins = coin, wins

    def start(self):
        self.places = [self.rnd(21, 0xEC55) + 5, self.rnd(21, 0xEC63) + 5, self.rnd(21, 0xEC71) + 5]
        self.rnd(5, 0xED42)                              # the aim of the other machine: drawn here too, and not used
        self.coins = number(self.values(0xF460)[0])
        self.at -= 1

    def round(self):
        coins, places = self.values(0xF460)
        self.same("coins", self.coins, number(coins))
        self.same("places of the reels", self.places, words(places))
        if self.coins < self.coin:
            return self.leave()
        lines = 0
        while lines < 5:
            b = self.button()
            if b == 2 and not lines:
                return self.leave()
            if b == 1 and lines:
                break
            if b & 0x100 and self.coins >= self.coin:
                self.coins -= self.coin
                lines += 1
        self.start_reels()
        for _i in range(self.rnd(10, 0xF488) + 10):
            self.frame()
        for i in range(3):
            while True:
                n = self.rnd(5, 0xF4D7) + 5
                self.speeds[i] -= 0x100
                for _k in range(n):
                    self.frame()
                if self.speeds[i] == 0x100:
                    break
            while self.speeds[i] + self.offsets[i] < SYMBOL:
                self.frame()
            self.places[i] = self.results[i] = self.before(i)
            self.speeds[i] = self.offsets[i] = 0
        units = self.win(lines)
        got = self.values(0xF550)
        self.same("places at which the reels stand", self.results, words(got[2]))
        self.same("units", units, number(got[0]))
        self.coins = min(MOST, self.coins + units * self.coin)
        self.count["rounds"] += 1
        self.count["won"] += units > 0
        self.count["units"] += units
        return True

    def win(self, lines):
        equal, s = self.shown(self.results)
        # the left symbols of the lines: middle, upper, lower, upper, lower
        units = sum(2 for k in (0, 1, 2, 1, 2)[:lines] if s[0][k] == CHERRY)
        for n, symbol in equal[:lines]:
            if n == 1 and symbol == CHERRY:
                units += 2
            elif n > 1:
                units += self.wins[symbol - 1] if symbol < 3 else self.wins[2] << symbol - 3
                self.count["three of %d" % symbol] += 1
        return units


class SkillSlot(Reels):
    """The machine that the player stops."""
    start_place = 0xDB69
    CHERRY_WIN, PLAIN, BIG, SMALL, GAME, BIG_GAMES = 2, 8, 15, 15, 15, 30

    def __init__(self, text, rom, code=0):
        super().__init__(text, rom)
        self.big_odds, self.small_odds, self.code = self.words84(0xF2F0, 6), self.words84(0xF2FC, 6), code

    def start(self):
        self.places = [self.rnd(21, 0xEC55) + 5, self.rnd(21, 0xEC63) + 5, self.rnd(21, 0xEC71) + 5]
        self.aim, self.flags = {0: (2, 0x100), 1: (1, 0x200)}.get(self.rnd(5, 0xED42), (0, 0))
        self.bonus = self.mood = self.before_mood = self.clock = self.big_left = self.games_left = self.bonuses_left = self.credits = 0
        self.first = True

    def state(self):
        return [self.aim, self.flags, self.bonus, self.mood, self.before_mood, self.clock]

    def round(self):
        coins, places, state, credits = self.values(0xDB69)
        if self.first:
            self.coins, self.first = number(coins), False
            self.clock = words(state)[5]                 # not cleared by the game: used only after it was set
        self.same("coins", self.coins, number(coins))
        self.same("places of the reels", self.places, words(places))
        self.same("aim, flags, bonus, mood, last bonus, clock", self.state(), words(state)[:6])
        self.same("credits", self.credits, number(credits))
        if self.coins < 10 and not self.credits:
            return self.close()
        self.turn = 0
        lines = self.bets()
        if not lines:
            return self.close()
        self.bought = lines
        self.draw_aim()
        self.start_reels()
        self.stopped, self.results = 0, [0] * 3
        if not (self.bonus & 6 and self.play_bonus()):
            for slip in (self.slip_first, self.slip_second, self.slip_third):
                self.wait_stop()
                self.stop(*slip())
        self.frame()
        units = self.win()
        got = self.values(0xE348)
        self.same("places at which the reels stand", self.results, words(got[2]))
        self.same("units", units, number(got[0]))
        for _i in range(units):
            if self.credits < 50:
                self.credits += 1
            else:
                self.coins = min(MOST, self.coins + 10)
        self.count["rounds"] += 1
        self.count["won"] += units > 0
        self.count["units"] += units
        return True

    def close(self):
        self.coins = min(MOST, self.coins + 10 * self.credits)
        self.leave()

    def pay_line(self):
        if self.credits:
            self.credits -= 1
        elif self.coins >= 10:
            self.coins -= 10
        else:
            return False
        return True

    def bets(self):
        steps = 0
        while True:
            b = self.button()
            if not steps and b == 7:
                while self.pad(0xEEA1) != 2:
                    pass
                if self.code:
                    self.flags, self.mood = 0, self.code
            elif not steps and b == 2:
                return 0
            elif steps and b == 1:
                return steps
            elif b & 0x100 and (self.pay_line() or not steps):
                self.frame()
                steps += 1
                if steps == 3 or self.bonus and not self.bonus & 9:
                    return steps

    def nothing(self, limit):
        return self.rnd(limit) == 0

    def draw_aim(self):
        if self.bonus & 6:
            return
        self.aim, self.flags = 0, self.flags & 0xFF00
        if self.flags:
            self.aim = 2 if self.flags == 0x100 else 1
            return
        if not self.bonus:
            if self.new_mood():
                return
            if self.nothing(self.big_odds[self.mood]) and self.nothing(4 - self.bought) and (self.mood != 5 or self.nothing(2)):
                if self.mood == 5:
                    self.mood = 0
                self.flags, self.aim = 0x200, 1
                if self.mood == 1 and self.rnd(3) or self.mood in (2, 4) and self.rnd(5) >= 2:
                    self.mood = 0
                return
            if self.nothing(self.small_odds[self.mood]) and self.nothing(4 - self.bought) and (self.mood != 5 or self.nothing(2)):
                if self.mood == 5:
                    self.mood = 0
                self.flags, self.aim = 0x100, 2
                if self.mood == 3 and self.rnd(3) or self.mood == 2 and not self.rnd(10):
                    self.mood = 0
                return
        if not self.bonus & 1:
            if self.rnd(150) == 4 and self.nothing(4 - self.bought):
                self.small_wins()
            else:
                if self.rnd(8) != 4 or not self.nothing(4 - self.bought):
                    return
                self.flags |= 1
                if self.rnd(4) == 2 and self.rnd(250) == 100:
                    self.small_wins()
        if self.bonus & 1:
            self.flags |= 2
        self.aim = 3 + self.rnd(2)
        if self.rnd(50) == 4:
            self.aim = 7
        elif self.rnd(50) == 4:
            self.aim = 5 + self.rnd(2)

    def small_wins(self):
        self.clock = 10 if self.rnd(4) else 30
        self.bonus = 1
        self.count["times of small wins"] += 1

    def new_mood(self):
        """After a bonus. True: the big bonus is aimed at once."""
        if self.mood or not self.before_mood:
            return False
        last, self.before_mood = self.before_mood, 0
        if last == 1:
            if self.rnd(5):
                return False
            n = self.rnd(7)
            if not n:
                self.mood, self.flags, self.aim = 4, 0x200, 1
                return True
            self.mood = 3 if n < 3 else 2 if n < 5 else 1
        else:
            n = self.rnd(6)
            if not n:
                self.mood = 5
            elif n >= 3:
                self.mood = (2, 3, 1)[self.rnd(3)]
        return False

    # -- the reels stop
    def wait_stop(self):
        while True:
            self.frame()
            b = self.button()
            if b in (1, 3, 4, 6):
                i = {1: 2, 4: 1, 3: 0}.get(b)
                self.reel = i if i is not None and self.speeds[i] else next(k for k in range(3) if self.speeds[k])
                return

    def stop(self, slip, more=0):
        slip += self.rnd(more, 0xE5C3)
        i = self.reel
        while True:
            while self.offsets[i] + self.speeds[i] < SYMBOL:
                self.frame()
            slip -= 1
            if slip < 0:
                break
            self.frame()
        self.places[i] = self.results[i] = self.before(i)
        self.speeds[i] = self.offsets[i] = 0
        self.stopped += 1

    def lines_at(self, slip, mask=None):
        """The lines if the reel stopped so many symbols on. The code counts down without coming round, so it reads in front of place 5 too."""
        places = list(self.results)
        places[self.reel] = self.before(self.reel) - slip
        return self.shown(places, mask)[0]

    def strip(self, k):
        return self.strips[self.reel][k]

    def skip_cherry(self, slip):
        low = self.before(self.reel) + 2
        for k in range(3):
            if self.strip(low - k) + 1 == CHERRY:
                return k + 1
        return slip

    def slip_first(self):
        if not self.flags:
            return self.skip_cherry(0), 0
        at = self.before(self.reel) + (1 if self.bought == 1 else 2)
        bonus = self.mask & 8
        if self.flags & 0xFF00 and self.strip(at) + 1 == CHERRY:
            return 1, 0
        for _k in range(1 if self.bought == 1 else 3):
            if self.strip(at) + 1 & self.mask == self.aim:
                return 0, 0
            at -= 1
        slip, more = 0, 4
        for _k in range(10 if bonus else 5):
            slip += 1
            if self.strip(at) + 1 & self.mask == self.aim:
                return slip, 0 if bonus else more
            at -= 1
            more = max(0, more - 1)
        return self.skip_cherry(slip), 0

    def find_slip(self, equal):
        """(slip, found)"""
        for slip in range(10 if self.mask & 8 else 5):
            if (equal, self.aim) in self.lines_at(slip)[:2 * self.bought - 1]:
                return slip, True
        return 0, False

    def slip_second(self):
        if self.flags:
            slip, found = self.find_slip(1)
            if found or not self.flags & 0xFF00:
                return slip, 0
        return self.skip_cherry(0), 0

    def slip_third(self):
        if self.flags:
            slip, found = self.find_slip(2)
            if not self.flags & 0xFF00:
                return slip + sum(1 for x in self.lines_at(slip) if x == (2, SEVENS)), 0
            if found:
                return slip, 0
        for slip in range(5):
            if not any(n == 2 for n, _s in self.lines_at(slip)):
                return self.skip_cherry(slip), 0
        return 5, 0

    # -- the bonuses
    def play_bonus(self):
        """True: the reels were stopped here."""
        if self.bonus & 8:
            return self.big_game()
        self.games_left -= 1
        self.clock -= 1
        if not self.clock:
            self.bonuses_left -= 1
            if self.bonuses_left:
                self.bonus |= 8
                self.clock = self.rnd(6, 0xDCBC) + 4
            else:
                self.bonus = 0
            self.mask = self.turn = 7
        for _k in range(3):
            self.wait_stop()
            at, slip = self.before(self.reel) + 1, 0
            if self.mask != 7 and not self.rnd(12, 0xDCF4):
                slip = int(bool(self.strip(at) & 8))
            else:
                while slip < 12 and not self.strip(at - slip) & 8:
                    slip += 1
            self.stop(slip)
        return True

    def big_game(self):
        self.big_left -= 1
        if not self.big_left:
            self.roll()
            self.bonus = self.clock = self.turn = 0
            return False
        self.clock -= 1
        if not self.clock:
            self.turn = self.aim = self.mask = 8
            self.bonus &= ~8
            self.flags, self.clock, self.games_left = 1, 6, 6
            return False
        self.wait_stop()
        slip = self.rnd(4, 0xDD96)
        for equal in (1, 2):
            self.stop(slip)
            self.wait_stop()
            slip = 0
            for k in range(7):
                if any(n == equal and s >= 3 for n, s in self.lines_at(k)[:2 * self.bought - 1]):
                    slip = k
                    break
        # the last reel must not bring a bonus symbol of either kind
        if (2, 8) in self.lines_at(slip, 8)[:2 * self.bought - 1]:
            slip += 1
        if any(n == 2 and s < 3 for n, s in self.lines_at(slip, 7)[:2 * self.bought - 1]):
            slip += 1
        self.mask = 7
        self.stop(slip)
        return True

    def roll(self):
        for _k in range(4):
            self.frame()

    # -- the win
    def win(self):
        equal, s = self.shown(self.results)
        if self.turn or self.bonus and not self.bonus & 9:
            if self.turn == 8:
                self.mask = 7
                units = self.count_lines(*self.shown(self.results))
                self.mask = 8
                return units
            if self.turn == 7 or equal[0][0] == 2:
                self.count["small bonus games won"] += 1
                return self.GAME
            self.clock += 1
            self.games_left += 1
            return 0
        return self.count_lines(equal, s)

    def count_lines(self, equal, s):
        units = 0
        for k in range(1 if self.bought == 1 else 3):
            if s[0][k] == CHERRY:
                units = self.CHERRY_WIN + (2 if k else 0)
                break
        for n, symbol in equal[:2 * self.bought - 1]:
            if n == 1 and symbol == CHERRY:
                units += 2
                break
            if n == 2 and symbol == SEVENS:
                self.before_mood, self.bonus = 2, 12
                self.clock = self.rnd(6, 0xE535) + 4
                self.bonuses_left, self.big_left = 3, self.BIG_GAMES
                self.count["big bonuses"] += 1
                return self.BIG
            if n == 2 and symbol == BARS:
                self.before_mood = self.bonuses_left = self.flags = 1
                self.bonus, self.clock, self.games_left, self.mask = 2, 6, 6, 8
                self.count["small bonuses"] += 1
                return self.SMALL
            if n == 2:
                units += self.PLAIN
                break
        if self.bonus == 1:
            self.clock -= 1
            if not self.clock:
                self.bonus = 0
        return units


# ---- what the games at the table have in common -----------------------------------------------------------------------------------------------------
class Table(Game):
    idle = ()                       # places that only wait for any button

    def look(self):
        while True:
            x = super().look()
            if x[0] != "P" or int(x[1], 16) not in self.idle:
                return x
            self.at += 1

    def step(self, bet, b, least):
        """The bet after a button, or None: this button changes nothing (Table_ChooseNumber 84:C350, Bingo_ChooseBet 84:D1EF)."""
        high = b >> 8
        if b == 6:
            return least
        if b == 5:
            return 99
        if high & 1:
            return min(99, bet + 10)
        if high & 2:
            return max(least, bet - 10)
        if high & 4:
            return min(99, bet + 1)
        if high & 8:
            return max(least, bet - 1)
        return None

    def choose_bet(self, place):
        """Coins go to and fro while the bet is chosen; no more than one has."""
        whole = self.coins
        while True:
            self.bet = max(1, self.bet)
            if self.coins < 0x10000:
                self.bet = min(self.bet, whole)
            self.coins = whole - self.bet
            while True:
                b = self.pad(place)
                if b == 1:
                    return
                new = self.step(self.bet, b, 1)
                if new is not None:
                    self.bet = new
                    break

    def choose_column(self, columns):
        """Pick_Run 84:A112: the column, and whether B was pressed."""
        at = 0
        while True:
            b = self.pad(0xA124)
            if b in (1, 2):
                return at, b == 2
            if not b >> 8 & 3:
                at = (at + (1 if b >> 8 & 4 else -1 if b >> 8 & 8 else 0)) % columns


class Cards(Table):
    def shuffle(self):
        for _i in range(513):
            x, y = self.rnd(52, 0xB4E1), self.rnd(52, 0xB4EB)
            self.deck[x], self.deck[y] = self.deck[y], self.deck[x]
        self.next_card, self.hands = 0, [[], [], [], []]

    def deal(self, who):
        self.hands[who].append(self.deck[self.next_card])
        self.next_card += 1

    def start(self):
        self.deck = [suit << 8 | rank for suit in range(4) for rank in range(1, 14)]
        self.bet, self.coins = 1, None

    def begin(self, coins, deck):
        if self.coins is None:
            self.coins = number(coins)
        self.same("coins", self.coins, number(coins))
        self.same("the deck", self.deck, words(deck))

    def other_hands(self):
        """`H hands counts`: the tool has put other hands on the table, to see the rare ones."""
        if self.next_is("H"):
            x = self.take("H", None, "")
            cards, counts = words(bytes.fromhex(x[1])), words(bytes.fromhex(x[2]))
            self.hands = [cards[5 * k:5 * k + n] for k, n in enumerate(counts)]

    def hands_as_words(self):
        return [c for h in self.hands for c in h + [0] * (5 - len(h))]


# ---- blackjack --------------------------------------------------------------------------------------------------------------------------------------
class Blackjack(Cards):
    """Hands: 0 the player, 1 and 2 the other guests, 3 the dealer."""
    start_place = 0xA71B
    idle = (0xAA12, 0xAA8E, 0xC797)
    HANDS = ("nothing", "21 with two cards", "five cards", "three alike", "21 in a row of a suit", "three sevens", "ace and jack of the first suit")

    @staticmethod
    def score(hand):
        total, before = 0, None                          # before: what the code leaves of the card in front: 0 an ace that counted 11
        for v in sorted((min(10, c & 0xFF) for c in hand), reverse=True):
            if v != 1:
                total, before = total + v, v
            elif total < 11:
                total, before = total + 11, 0
            else:
                if before == 0 and total == 21:
                    total -= 10
                total, before = total + 1, 1
        return total

    @classmethod
    def rank(cls, hand):
        total, h = cls.score(hand), sorted(hand, reverse=True)
        if total > 21:
            return 0
        if len(h) == 2:
            return 0 if total != 21 else 6 if h[0] + h[1] == 12 else 1
        if len(h) == 5:
            return 2
        if len(h) != 3:
            return 0
        if len({c & 0xFF for c in h}) == 1:
            return 5 if total == 21 else 3
        return 4 if total == 21 and len({c >> 8 for c in h}) == 1 and h[0] - 1 == h[1] else 0

    def next_value(self):
        return min(10, self.deck[self.next_card] & 0xFF)

    def round(self):
        coins, deck, bet = self.values(0xA71B)
        self.begin(coins, deck)
        self.same("the bet", self.bet, number(bet))
        self.shuffle()
        column, _b = self.choose_column(3)
        self.same("the open card", column, number(self.values(0xB060)[0]))
        free = [i for i in range(3) if i != column]
        first = free.pop(self.rnd(2, 0xB097))
        self.hands = [[self.deck[i]] for i in (column, first, free[0], 3)]
        self.next_card = 4
        self.choose_bet(0xC350)
        self.rnd(99, 0xAEE3)                             # the bets of the other guests: only shown
        self.rnd(99, 0xAEF5)
        for who in range(4):
            self.deal(who)
        if self.score(self.hands[3]) != 21:
            while True:
                b = self.pad(0xA77E)
                if b == 1:
                    self.deal(0)
                    if len(self.hands[0]) == 5 or self.score(self.hands[0]) > 21:
                        break
                elif b == 2:
                    break
            for who in (1, 2):
                self.guest(who)
            self.dealer()
        self.other_hands()
        scores = [self.score(h) for h in self.hands]
        ranks = [self.rank(self.hands[k]) for k in (3, 0, 1, 2)]
        wins = [int(r > ranks[0]) for r in ranks[1:]]
        if not ranks[0]:
            least = scores[3] if scores[3] <= 21 else 0
            wins = [w + (scores[i] <= 21 and least < scores[i]) for i, w in enumerate(wins)]
        paid = 0
        if wins[0]:
            paid = self.bet << ranks[1] + 1
            self.pay(paid)
        got = self.values(0xAA23)
        self.same("the hands", self.hands_as_words(), words(got[1]))
        self.same("how many cards", [len(h) for h in self.hands], words(got[2]))
        self.same("scores", scores, words(got[3]))
        self.same("ranks, the dealer first", [ranks[0]] + ranks[1:], words(got[4]))
        self.same("who wins", wins, words(got[5]))
        self.same("coins after the round", self.coins, number(got[0]))
        self.count["rounds"] += 1
        self.count["won"] += wins[0] > 0
        if wins[0]:
            self.count["won with " + self.HANDS[ranks[1]]] += 1
        column, b = self.choose_column(2)
        if column or b or not self.coins:
            return self.leave()
        return True

    def guest(self, who):
        while self.score(self.hands[who]) < 21:
            if self.score(self.hands[who]) + self.next_value() > 21 and self.rnd(100, 0xA7F7) < 70:
                return
            self.deal(who)
            if len(self.hands[who]) == 5:
                return

    def dealer(self):
        """Stands from 17 on, but for one time in a hundred; a card that is too much is put away, and the next one is looked at."""
        while True:
            total = self.score(self.hands[3])
            if total >= 17 and self.rnd(100, 0xA82A):
                return
            while total + self.next_value() > 21:
                self.next_card += 1
                self.count["cards the dealer put away"] += 1
                if self.next_card >= 30:
                    return
            self.deal(3)
            if len(self.hands[3]) == 5:
                return


# ---- poker ------------------------------------------------------------------------------------------------------------------------------------------
class Poker(Cards):
    idle = (0xC67F, 0xC797)
    start_place = 0xB862
    NERVE = (None, 50, 40, 30)
    HANDS = ("nothing", "a pair", "two pairs", "three alike", "a straight", "a flush", "a full house", "four alike", "a straight flush", "a royal flush")

    def start(self):
        super().start()
        self.stock = 0

    # -- what the hands are worth, as the code reckons it: seen by `asks`, who does not know the first card of the others
    def judge(self, asks):
        self.grade, self.cards, self.size = [0] * 4, [0] * 4, [0] * 4
        for who in range(4):
            self.judge_one(who, asks)

    def judge_one(self, who, asks):
        h = self.hands[who] + [0] * (5 - len(self.hands[who]))
        if who == 0 and not self.alive[0]:
            h = [0] * 5
        n = len(self.hands[who])
        if asks and asks != who:
            h, n = h[1:] + [0], n - 1
            c = [h[3], h[2], h[1], h[0], 0]
        else:
            c = h[::-1]
        self.size[who] = n
        for y in range(4):
            for x in range(y + 1, 5):
                if c[y] & 0xFF < c[x] & 0xFF:
                    c[y], c[x] = c[x], c[y]
        self.cards[who] = 0
        if not self.alive[who]:
            self.grade[who] = 0
            return
        kind = many = last = 0
        low = [v & 0xFF for v in c]
        for v in low[:n]:
            k = low[:n].count(v)
            if k > 1 and v != last:
                last = v
                self.cards[who] += 14 if v == 1 else v
                kind += 1
                many += k
        if kind:
            grade = 6 if many == 5 else 2 if kind == 2 else {2: 1, 3: 3}.get(many, 7)
        elif n < 2:
            grade = 0
        else:
            straight = self.is_straight(c, low, n)
            if straight:
                self.cards[0] = c[0] & 0xFF             # the place of the player, whoever is judged
            flush = len({v >> 8 for v in c[:n]}) == 1
            if flush and not self.cards[0]:
                self.cards[0] = c[0] & 0xFF
            grade = (8 + (self.cards[who] & 0xFF == 14) if flush else 4) if straight else 5 if flush else 0
        sure = grade and (n == 5 or grade == 1 or n >= 3 and grade <= 3 or n >= 4 and grade in (2, 7))
        self.grade[who] = grade | (0x100 if sure else 0)

    @staticmethod
    def is_straight(c, low, n):
        """Could it be one, with the cards that are still to come?"""
        gaps, steps, want = 5 - n, 0, low[0]
        for y in range(1, n):
            want -= 1
            while low[y] != want and gaps:
                gaps -= 1
                want -= 1
            steps += low[y] == want
        if low[0] == 13 and steps + 2 == n and low[n - 1] == 1:
            steps += 1
            c[0] = c[0] & 0xFF00 | 14
        return steps + 1 == n

    def order(self, asks):
        self.judge(asks)
        g, c, o = self.grade, self.cards, [0, 1, 2, 3]
        for y in range(3):
            for x in range(y + 1, 4):
                if g[y] < g[x] or g[y] == g[x] and c[y] < c[x]:
                    for t in (g, c, o):
                        t[y], t[x] = t[x], t[y]
        return o

    # -- the other guests
    def guest(self, who):
        """(what he does: 0 gives up, 1 stays, 2 raises, by how much)"""
        nerve, at = self.NERVE[who], self.order(who).index(who)
        mine = self.grade[at]
        if at:
            best = self.grade[0]
            if best & 0xFF00 and self.rnd((best & 0xFF) * 32, 0xBDF9) + 4 * self.rounds_left >= nerve:
                return 0, 0
            if self.moved:
                return int(self.dares(nerve, at, mine & 0xFF, mine, 0xBE32) >= self.raised or self.rnd(100, 0xBE60) + 16 * (5 - self.rounds_left) < nerve), 0
            if not mine:
                return 2, 1 - self.raised
        if self.raised == 99:
            return 1, 0
        r = self.rnd(nerve, 0xBE83)
        if self.rounds_left >= 2 and mine & 0xFF >= 4:
            r += 1
        else:
            r = 2 * (r + (mine & 0xFF) * self.rounds_left)
        if not mine & 0xFF00:
            r = (r >> 2 & 0xFF) + 1
        return 2, min(99, r + self.raised) - self.raised

    def dares(self, nerve, at, grade, mine, place):
        return 2 * (nerve - 2 * (2 * at + grade)) + self.rnd(nerve, place) + (nerve if mine else 0)

    def answers(self, who):
        """Does he stay, after others have raised?"""
        nerve, at = self.NERVE[who], self.order(who).index(who)
        mine = self.grade[at]
        if not at:
            return True
        grade = mine & 0xFF
        if not mine:
            grade = self.rnd(100, 0xBF88)
            if grade < nerve:
                return True
        return self.dares(nerve, at, grade, mine, 0xBFAB) >= self.raised

    def give_up(self, who):
        self.alive[who] = 0
        self.gone += 1

    # -- the player
    def player(self):
        cost = self.raised * 10
        if self.coins < cost:
            self.give_up(0)
            return
        self.coins -= cost
        more = held = 0
        while True:
            if more >= held and self.coins < 0x10000 and self.coins < 10 * (more - held):
                more = self.coins // 10 if self.coins else held
            more = min(more, 99 - self.raised)
            self.coins += 10 * (held - more)
            held = more
            b = self.pad(0xC350)
            while self.step(more, b, 0) is None and b not in (1, 2):
                b = self.pad(0xC350)
            if b in (1, 2):
                break
            more = self.step(more, b, 0)
        if b == 2:
            self.give_up(0)
            self.count["given up"] += 1
            return
        self.raised += more
        self.stakes[0] = self.raised + self.bet

    def round(self):
        coins, deck, stock = self.values(0xB862)
        self.begin(coins, deck)
        self.same("the stock", self.stock, number(stock))
        self.shuffle()
        if self.coins < 10:
            return self.leave()
        self.coins -= 10
        self.alive, self.stakes, self.gone, self.bet, self.rounds_left = [1] * 4, [1] * 4, 0, 1, 3
        for _k in range(2):
            for who in range(4):
                self.deal(who)
        while self.rounds_left:
            self.moved = self.raised = 0
            said = [None] * 4
            for who in (1, 2, 3):
                if self.alive[who]:
                    does, more = self.guest(who)
                    if does:
                        self.moved += 1
                        self.raised += more
                        said[who] = self.raised
                        self.stakes[who] = self.raised + self.bet
                    else:
                        self.give_up(who)
            if self.alive[0]:
                self.player()
            for who in (1, 2, 3):
                if self.alive[who] and said[who] != self.raised:
                    if self.answers(who):
                        self.stakes[who] = self.raised + self.bet
                    else:
                        self.give_up(who)
            self.bet += self.raised
            if self.gone == 3:
                break
            for who in range(4):
                if self.alive[who]:
                    self.deal(who)
            self.rounds_left -= 1
        self.other_hands()
        got = self.values(0xB922)
        self.same("the hands", self.hands_as_words(), words(got[0]))
        self.same("who is still in", self.alive, words(got[1]))
        self.same("the stakes", self.stakes, words(got[2]))
        self.same("how many gave up", self.gone, number(got[3]))
        decided, grade = 1, None
        if self.gone == 3:
            self.alive = [2 * a for a in self.alive]
        else:
            first = self.order(0)
            if not self.grade[0] or self.grade[0] == self.grade[1] and self.cards[0] == self.cards[1]:
                decided = 0
            else:
                grade = self.grade[0] & 0xFF
                self.alive = [2 * (who == first[0]) for who in range(4)]
        pot = sum(self.stakes)
        got = self.values(0xB93A)
        self.same("somebody won", decided, number(got[0]))
        self.same("who won", self.alive, words(got[1]))
        self.same("the pot", pot, number(got[2]))
        self.count["rounds"] += 1
        if not decided:
            self.stock = min(60000, self.stock + pot)
            self.count["drawn"] += 1
            return True
        if self.alive[0]:
            self.pay(min(9999, self.stock + pot) * 10)
            self.count["won"] += 1
            self.count["won with " + self.HANDS[grade] if grade else "won because all gave up"] += 1
        self.stock = 0
        column, b = self.choose_column(2)
        return self.leave() if column or b else True


# ---- bingo ------------------------------------------------------------------------------------------------------------------------------------------
class Bingo(Table):
    idle = (0xCA21, 0xCA85, 0xD4E8, 0xCBC3)
    DRUM = (0xD5F8, 0xD601, 0xD61B, 0xD623, 0xD773, 0xD77D, 0xD786, 0xD7A0, 0xD7A8)          # who draws for the balls in the drum
    start_place = 0xC8CC
    OPEN, HIT, BONUS = 8, 0x14, 0x18
    FULL, NEAR = 0x64, 0x58
    LINES = [[5 * r + c for c in range(5)] for r in range(5)] + [[5 * r + c for r in range(5)] for c in range(5)] + [[6 * i for i in range(5)], [4 + 4 * i for i in range(5)]]

    def start(self):
        self.board, self.order, self.bet, self.coins = list(range(25)), list(range(50)), 1, None
        self.blocks = [self.words84(0xD8ED, 8), self.words84(0xD8F9, 8)]
        self.block_places = self.words84(0xD909, 4)
        cells = self.words84(0xDA39, 24)
        self.block_of = {cells[i] // 2: i // 6 for i in range(24)}

    def mix(self):
        for _i in range(25):
            x, y = self.rnd(25, 0xD86B), self.rnd(25, 0xD875)
            self.board[x], self.board[y] = self.board[y], self.board[x]

    def round(self):
        coins, bet, board, order = self.values(0xC8CC)
        if self.coins is None:
            self.coins = number(coins)
        self.same("coins", self.coins, number(coins))
        self.same("the bet", self.bet, number(bet))
        self.same("the numbers on the board", self.board, [w & 0xFF for w in words(board)])
        self.same("the order of the balls", self.order, words(order))
        self.mix()
        for _i in range(81):
            x, y = self.rnd(25, 0xD8A0), self.rnd(25, 0xD8AA)
            self.order[x], self.order[y] = self.order[y], self.order[x]
        bonus = 2 * self.rnd(30, 0xD8D6), 2 * self.rnd(60, 0xD8E2)
        while True:
            self.mix()
            if self.next_is("P") and self.pad(0xC919) == 1:
                break
        for _i in range(5):
            self.mix()
        if self.next_is("B"):                            # the tool has put other balls into the drum, to see the rare wins
            x = self.take("B", None, "")
            self.order, bonus = words(bytes.fromhex(x[1])), tuple(words(bytes.fromhex(x[2])))
        self.choose_bet(0xD2FE)
        self.state = {n: self.OPEN for n in range(25)}
        for k in range(13, 0, -1):
            self.pad(0xC95E)                             # read in front of each ball and not used: the log parts the balls by it
            self.ball(k, bonus, True)
        self.pad(0xC95E)
        got = self.values(0xC9F9)
        lines = self.lines_now()
        self.same("the board", [self.state[n] << 8 | n for n in self.board], words(got[0]))
        full = [s for s in lines if s >= self.FULL]
        near = sum(self.NEAR <= s < self.FULL for s in lines)
        self.same("sums of the lines, how many are full and near", (lines, len(full), near), (words(got[1])[:12], words(got[1])[12], words(got[1])[13]))
        self.count["rounds"] += 1
        chance = 0
        if full and near and self.yes(0xCB26):
            self.ball(14, bonus, False)
            lines, before = self.lines_now(), len(full)
            full = [s for s in lines if s >= self.FULL]
            chance = 5 if len(full) > before else 0
            self.count["chances won" if chance else "chances lost"] += 1
            if not chance:
                full = []
        if full:
            factor = sum(2 * (s > self.FULL) + 2 * (s >= self.FULL + 8) for s in lines)
            if chance:
                factor = 5 * max(1, factor)
            paid = self.bet * 2 ** len(full) * max(1, factor)
            got = self.values(0xD4BF)
            self.same("the win, the factor and the lines", (paid & 0xFFFF, factor, len(full)), tuple(map(number, got)))
            self.pay(paid)
            self.count["won"] += 1
            self.count["%d lines" % len(full)] += 1
            self.count["with bonus squares"] += factor > 5 or bool(factor and not chance)
        if not self.yes(0xCB26) or not self.coins:
            return self.leave()
        return True

    def yes(self, place):
        yes = True
        while True:
            b = self.pad(place)
            if b in (1, 2):
                return yes and b == 1
            if b >> 8 & 12:
                yes = not yes

    def lines_now(self):
        return [sum(self.state[self.board[i]] for i in line) for line in self.LINES]

    def ball(self, k, bonus, turns):
        n = self.order[k]
        block = self.block_of.get(self.board.index(n))
        self.state[n] = 0x10 if n in bonus else 0x0C
        while turns and self.next_is("P") and self.look()[1] in ("C9A8", "C9D0"):
            b = self.pad(0xC9A8, 0xC9D0)
            if block is not None and b >> 8 & 15:
                self.turn(block, b >> 8 & 5)
        self.state[n] = self.BONUS if n in bonus else self.HIT

    def turn(self, block, forward):
        table, base = self.blocks[block & 1], self.block_places[block]
        held = [self.board[(base + table[i]) // 2] for i in range(1, 7)]
        for i, n in enumerate(held):
            self.board[(base + table[i + (2 if forward else 0)]) // 2] = n
