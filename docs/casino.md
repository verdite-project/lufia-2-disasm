# The casino

Code: module `casino` (84:9F1A-85:0000). Pictures, screens, reels, odds and wins as files: [formats/casino.md](formats/casino.md); the texts are in `assets/text/casino.txt`.

| File | What is in it |
|---|---|
| `casino/common.s` | opening a game, buttons, windows, coins, the choice from a few things |
| `casino/blackjack.s`, `cards.s`, `poker.s` | the two games with cards, and what they share |
| `casino/bingo.s` | bingo |
| `casino/slot.s`, `autoslot.s` | the slot machine that the player stops, and the one that stops by itself |

```
python tools/game/casinoplay.py check      plays every game in the emulator and reckons each round again by the rules below
python tools/game/casinoplay.py mod        changed wins, reels, tiles and a changed screen, built with --mod and played
python tools/game/casinoplay.py odds       what the slot machines give back, by their reels
```

The rules stand as a program in `tools/game/casinorules.py`. It gets the 55 random numbers of the start, the first deck and the buttons that were pressed, and has to come to the same cards,
boards, places of the reels, wins and coins. For every random number it also checks who draws it, below which limit, and that the generator gives it.

| `casinoplay.py check` | Rounds | Won | Seen among them |
|---|---|---|---|
| blackjack | 60 | 7 | won by the sum |
| poker | 42 | 6 | by a pair, two pairs, or because all others gave up; 11 drawn, 11 given up |
| blackjack and poker with given hands | 30, 30 | 27, 18 | every rank of blackjack; in poker all but two pairs |
| bingo | 28 | 6 | one and two lines, bonus squares, the 14th ball lost |
| bingo with given balls | 20 | 18 | up to three lines, the 14th ball won |
| skill slot | 240 | 146 | 6 big and 1 small bonus, 63 won games in them |
| auto slot, 1, 10, 100 coins | 60 each | 24, 39, 40 | three bars, orbs, ships, chests |
| few coins, all four kinds | 11 | 0 | the game sends the player away |

All of them come out as reckoned: 4,274 values and 768,596 random numbers in 30 visits. "Given" means that the tool writes hands or balls into work RAM just before they count, since good ones are
rare. Not seen: three sevens and three ghosts in the auto slot of the original (`mod` pays sevens), and wins that are too large to be paid.

`casinoplay.py mod` builds a game with 25 instead of 10 for three orbs, other reels, a tile in opposite colours and parts of two rows of the screen changed for each other, and plays 40 rounds in it and in
the original. Each agrees with its own files and not with those of the other: all 11 answers are as they must be. The screen is compared in the video memory, 8 cells for the tile and 32 for the rows.

## In and out

The people of map `$87` ask whether one wants to play. `if_coins 1` must be true, then the script opens a "shop" with a number from `$F0` on, and `Shop_Open` jumps to `Casino_Open` (84:A689):

| Number | Game | Routine |
|---|---|---|
| `$F0` | blackjack | `Blackjack_Play` 84:A705 |
| `$F1` | bingo | `Bingo_Play` 84:C826 |
| `$F2`, `$F7` | the skill slot | `Slot_Play` 84:DA9B |
| `$F3`, `$F5`, `$F6` | the auto slot for 1, 10 and 100 coins a line | `AutoSlot_Play` 84:F38A |
| `$F4` | poker | `Poker_Play` 84:B827 |

`$F3` stands on map `$16`. `$F7` comes instead of `$F2` when story flag `$C2` is set (a script of map `$86` does so), and the script clears it; the machine plays the same with both numbers. A game has the screen for itself and builds
all of it anew; at the end the caller loads the map again. One leaves by "No" after a round, by B at a slot machine before the first coin, or because the coins are used up. Nothing but the coins is
kept from a visit: deck, moods and the stock of the poker table begin anew.

## Coins and prizes

`coins` (7E:0B55, 3 bytes) goes to 9,999,999. The shops `$28` (map `$87`) and `$3E` (map `$16`) sell coins for gold in packs of 1, 10, 50 and 100 (`Shop_CoinPacks`) and the prizes for coins: 200 for
each unit of the price in the record of the thing (`Coins_GetPrice` 82:98C7). What they have is in `assets/stats/shops.txt` under these two numbers (40 and 62), the prices are in `items.txt`.

**Winning** (`Casino_PayWin` 84:C7A6, bingo 84:D456 the same way): the win is paid in steps of 10,000, 1,000, 100, 10 and 1, each with a sound. *A fault:* it is compared as a number with a sign, so
a win of 42,768 to 65,535 pays nothing at all, and more than 65,535 loses its upper part before. A slot machine pays each unit by itself and has no such limit.

## Random numbers

All games draw from the generator of the whole game, 80:8299: 55 bytes at 7E:0521, taken in order, n * r / 256 for a number below n; when all are used up they are mixed (see [cave.md](cave.md)). Two
of them matter for a player:

- The slot machines draw one number for each frame in which they ask for a bet, and one for every two frames while the reels turn, below whatever is in the register. The numbers that count thus
  depend on when a button is pressed.
- The balls in the drum of bingo draw all the time, and the board is mixed anew in every frame until A is pressed.

The card games draw nothing while they wait: with the same start and the same choices the cards come the same.

## Blackjack

Three guests and the dealer, one deck of 52. The deck is shuffled before every round by 513 exchanges of two random cards, from the order that the last round left.

1. Three cards lie open. The player takes one of them, the second guest one of the other two by chance, the third the last one. The dealer gets the next card.
2. The bet, 1 to 99. Up and down change it by 10, right and left by 1, L sets 99, R 1. The bets of the other two are drawn below 99 and only shown.
3. Everybody gets a second card. If the dealer has 21 now the round is over.
4. The player takes cards with A and stays with B, up to five cards.
5. The other guests look at the next card: if it fits they take it, else they still do in 30 of 100 cases. At 21 or five cards they stop.
6. The dealer looks at it too. Below 17 it takes a card, from 17 on it stops, but for one case in 100. **A card that would be too much is put away and the next one looked at**, until one fits or
   30 cards of the deck are used up. So the dealer never gets more than 21; it can only stay below 17 when no card is left.

An ace counts 11 if the sum is below 11 without it, else 1. *A fault:* an ace that counts 11 is taken back to 1 only by the second ace, and only if the sum is 21 at
that moment: 9 and three aces are 22 instead of 12.

A hand has a rank (`Blackjack_RankHand` 84:AB61), and the higher rank wins; only if the dealer has rank 0 the sums decide. Equal is lost.

| Rank | Hand | Paid |
|---|---|---|
| 0 | any other, up to 21 | bet x 2 |
| 1 | 21 with two cards | bet x 4 |
| 2 | five cards | bet x 8 |
| 3 | three alike, not 21 | bet x 16 |
| 4 | 21 with three cards of one suit, the two highest in a row | bet x 32 |
| 5 | three sevens | bet x 64 |
| 6 | ace and jack of the first suit | bet x 128 |

The bet was taken before, so what is won is one bet less.

## Poker

Five card stud for four, with a deck as above. A round costs 10 coins; stakes are counted in tens of coins.

1. Two cards for everybody, the first one covered. Everybody has put in 1.
2. Three times: the other three speak in turn, then the player, then those who have not yet put in the last amount; then a card for each who is still in.
3. The best hand gets the stakes of all four and the stock of the table, up to 9,999, times 10. **If two best hands are equal, or nobody has a pair, the stakes go into the stock** (up to 60,000), and the
   next round begins at once.

The player adds 0 to 99 with the pad and says A; B gives up. *A fault:* the coins that were set on the way to B are lost, and so are those for what the others had raised. No more than 99 are raised
between two cards.

**Hands** (`Poker_ReadHand` 84:C42A, `Poker_NumberRank` 84:BB2F): 1 a pair, 2 two pairs, 3 three alike, 4 a straight, 5 a flush, 6 a full house, 7 four alike, 8 a straight flush, 9 a royal one. Equal ones are
compared by the sum of the ranks of their pairs. With fewer than five cards a straight or a flush counts when it is still possible, but it is not `sure`; pairs are. *A fault:* the highest card of a
straight or a flush is always written to the place of the player. A guest's straight therefore has the card 0, loses against any other straight and never is a royal one.

**How the others play** (`Poker_Decide` 84:BDC2). Each knows its own hand and the open cards of the others, and puts all four in order. Their nerve N is 50, 40 and 30. r(n) is a random number below n, h the
grade of the hand, p the place in the order (0 the best), c the cards that are still to come (3, 2, 1), s what has been raised.

- Somebody else is best with a sure hand: gives up if r(32 h of that hand) + 4 c >= N.
- The best one raises, and so does one with any hand when nobody before it has stayed in; one without a hand then puts in 1. It raises by 2 (r(N) + h c), or by r(N) + 1 with a straight or more while two or more
  cards are to come. If its hand is not sure, by a quarter of that and 1.
- Else it stays if 2 (N - 4 p - 2 h) + r(N), and N more if it has a hand, is not below s, or if r(100) + 16 (5 - c) < N; if not, it gives up.
- When others raised after it (`Poker_Answer` 84:BF67), the best one stays, and those with a hand by the first half of the rule before. One without a hand stays if r(100) < N; else the same rule is asked
  with that random number as h, which nearly always means that it gives up.

## Bingo

A board of 5 x 5 with the numbers 0 to 24, of which 13 are drawn.

1. The board is mixed until A is pressed, then five times more. The order of the balls is drawn before that, by 81 exchanges from the last order.
2. The bet, 1 to 99, as in blackjack.
3. Each ball marks its number. Two numbers may be bonus numbers: two times r(30) and two times r(60), so they are even, and often there is no such ball.
4. **Turning:** while a ball jumps, the block in which its number lies can be turned with the pad, any number of times: up and right one way, down and left the other. There are four blocks of 2 x 3 or 3 x 2
   squares; the square in the middle belongs to none.
5. Rows, columns and the two diagonals count. If lines are full and another has four of five, one may ask for a 14th ball: when it fills another line the win is multiplied, else all is lost.

The win is bet x 2 for each full line (1 line x 2, 2 lines x 4, ...), times a factor: 2 for each line with one bonus ball in it and 4 for each with two, added up, or 1 if there is none. After the 14th ball
it is 5 times that.

## The skill slot

Three reels of 21 symbols, stopped with Y (left), X (middle) and A (right), or R for the first that still turns. 1 to 3 credits of 10 coins: the middle row, three rows, three rows and both diagonals. Wins become
credits up to 50, then coins; what is left is paid at the end.

| On a line | Credits |
|---|---|
| cherry on the left reel in the middle row / in another row | 2 / 4 |
| two cherries | 2 |
| three flowers or cherries | 8, once in a game |
| three sevens: big bonus | 15 |
| three bars: small bonus | 15 |

**The machine decides, not the player.** Before the reels start `Slot_DrawAim` (84:DEDC) draws what this game may give, and each reel slips on after the button until it fits, by about five symbols:

- A reel that stops first slips to the wanted symbol, the second to a place with two of them on a line, the third to three on a line. If there is no such place, or nothing is wanted, the reel slips so that
  no line has three equal symbols, and away from cherries. The first reel gets up to three more symbols by chance.
- A wanted seven or bar stays wanted until it has come; the player only has to press when it is near. When the machine is opened the seven is wanted already in one of five cases, the bar in one.
- Else: sevens and bars are drawn by the **mood** (`Slot_BigOdds`, `Slot_SmallOdds`; `odds` prints both), and only with three lines at these odds: with two lines half as often, with one a third.
  Then a small win is drawn, 1 in 8, or a time of 10 or 30 games in which every game may win, 1 in 150.
- The mood is 0 at first. After a big bonus it is drawn: 1 in 6 mood 5, 2 in 6 nothing, else 1, 2 or 3; after a small one 1 in 5: 1 to 4, where 4 wants the sevens at once. When sevens or bars are drawn the mood may
  end: with sevens mood 1 in two of three cases, moods 2 and 4 in three of five; with bars mood 2 in one of ten, mood 3 in two of three. In mood 5 only every second one that is drawn counts, and it ends the mood.

**Codes.** Select opens two pages of help. Four rows of buttons pressed there, with B at the end, set mood 1 to 4; the fifth shows ten times the mood and the wanted symbol in the counter
(`Slot_Codes`, in `assets/casino/slots.txt`).

**Small bonus:** six games for one credit in which only the two symbols with a sign (`roseFG`, `tulipFG`) count and the reels slip to them: 15 credits for each game that has three in the middle
row. In one of twelve cases a reel that would stop on one goes a symbol too far, but not in the last game. A game without three does not count, so all six are won in the end. **Big bonus:** 30 games. After 4 to 9 of them a small bonus comes, three in all. Between them the reels slip to two and three flowers
and past sevens and bars.

## The auto slot

One to five lines (three rows, two diagonals) for 1, 10 or 100 coins each. The reels run for 10 to 19 frames, then stop from left to right: each loses speed in ten steps of 5 to 9 frames. No button and no
mood changes that.

| On a line | Coins of a line |
|---|---|
| the left symbol is a cherry | 2 |
| two cherries | 2 |
| three sevens / bars | 1000 / 300 |
| three orbs, ships, chests, ghosts | 10, 20, 40, 80 |

All lines are added up. If each place of the reels is equally likely the machine gives more than it takes, as `odds` reckons: 170.8 % on the machine for 1 coin, 124.1 % on the other two, which have reels of
their own. Three cherries would give 160 and cannot come: the right reel has none.
