# The numbers of the fights: enemies, items, spells, heroes, capsule monsters, shops

Codec `tools/formats/stats/`, ranges `db/assets/stats.txt`, files `assets/stats/*.txt`. What the numbers do is in [../battle.md](../battle.md).

| File | Range | Record |
|---|---|---|
| `enemies.txt` | 96:85C0-CF69 | an enemy: values, drop, scripts |
| `items.txt` | 96:CF69-FADD | an item: values, scripts |
| `library.txt` | 96:FADD-FE3C | scripts that the others call |
| `spells.txt` | 95:FA5B-FF16 | a spell and its script |
| `ip_skills.txt` | 84:8F10-9B3E | the IP skill of an item: name, cost, number of its script |
| `ip_effects.txt` | 95:F1EF-FA5B | the scripts of the IP skills |
| `groups.txt` | 97:BE93-C493 | 192 groups of enemies, 8 bytes each |
| `map_groups.txt` | 97:B9AC-BE93 | the group for each zone of each map |
| `world_groups.txt` | 97:C493-C53D | five groups and their shares for each of 17 areas of the world map |
| `formations.txt` | 97:C53D-CA1D | the fights of the story |
| `new_game.txt`, `second_game.txt` | 85:B2A1, 85:B395 | what a new game begins with |
| `hero_growth.txt`, `hero_base.txt`, `hero_exp.txt` | 97:B62C, 97:B93C, 97:B99E | how the heroes grow |
| `capsules.txt` | 97:DCB8-EE9F | 7 capsule monsters in 5 stages |
| `capsule_skills.txt` | 97:F63B-FC40 | what they can do |
| `capsule_growth.txt`, `capsule_exp.txt` | A6:F420, 8E:E4CB | how they grow |
| `shops.txt` | 97:EE9F-F63B | what a shop sells |

```
python tools/formats/stats/cli.py extract
python tools/formats/stats/cli.py verify          both ways in a fresh directory, compared with the ROM
```

## The text

A record begins at the left edge with its kind and its number, then come `name = value` and, behind them, the scripts. `;` begins a comment;
the names behind it are written by `extract` and not read. Numbers are decimal, or hexadecimal with `$`. Several numbers in the first line:
the same record under several numbers. `unknown_XX` is a value whose reader is not known or which has none; XX is its place in the record.

Most tables are words, each the distance of a record from the start of the table, with the records behind them. The codec writes the
distances, so records may get longer or shorter. `ip_skills` holds addresses instead; the codec reports them (`pointer_fields`, `edited_fields`).
All tables of one bank together can not be longer than the bank: a table that grows moves what is behind it in a `--mod` build.

## Records

**Enemy** (reader 81:FC0B). A name of 13 letters, +$0D no reader, +$0E `rowChance`, +$0F `picture` (from 1; words at 97:CA64), +$10 `palette`,
words `maxHp` `maxMp` `attack` `defense`, bytes `agility` `intelligence` `guts` `magicResistance` (kept as halves: the text has the double, which must be
even), words `exp` `gold`. Then from +$21 triples of a number and a word, ended by 0: 3 = `drop` (item in bits 0-8, chance in bits 9-15), 7 = `turn` and
8 = `struck`, the places of two scripts in the record. (6 is read as well and is in no record.) `rowChance` is also taken for the level.

**Item** (81:F1C5). Bytes `flags` `flags1` `cursor` `icon` `sprite`, word `price`, bytes `slots` `wearers`, a mask of 4 bytes, and a word for each bit that
is set: 0-3 the scripts `menu`, `fight`, `hit`, `struck`; 4-10 what is added to a wearer: `attack` `defense` `strength` `agility` `intelligence` `guts`
`magicResistance`; 13 `effect`, the picture in a fight; 14 without a reader; 15 `ipSkill`.

| `flags` | |
|---|---|
| $80 | can be used in a fight |
| $40 | can be used in the menu |
| $20 | cannot be thrown away or sold |
| $02 | can be worn |
| $01 | can be used on the page of a found thing when the bag is full (82:ABCA); all 23 that have it have $40 too |

`slots`: a bit for each place (weapon, armor, shield, helmet, ring, jewel). `wearers`: a bit for each hero.

**Spell** (81:F414). A name of 8 letters, `flags` ($80 in a fight, $40 in the menu), +9 without a reader, `learners` (a bit for each hero), `cursor`, `mp`, a word
without a reader, `price`, and the place of the script.

**IP skill** (81:F45E). `script` = number in `ip_effects`, `effect` = the picture, `cursor`, `cursorMask`, `cost`, and the name, ended by 0.

**Group.** Eight bytes. First byte not $FF: the leader and seven others that may come with it ([../battle.md](../battle.md), "Who comes"); $FF in the
second byte: the leader is always the first. First byte $FF: a fixed set, the second byte is the mask of those in front, then six enemies.

**Formation** (81:81E6). Six enemies ($FF: none), six places x, y, a byte without a reader, words `exp` and `gold` that are given besides those of the enemies,
`onBackground` (the enemy is drawn as a background), `special` (another party: 81:8000), `firstStrike` (who acts in the first round), four bytes without a reader.
One record has no number: nothing points at it.

**Capsule monster** (82:D283, 82:C261). Record number = 5 × kind + form - 1, with kind 0 to 6 and form 1 to 5 (82:C38B). A name, `stage`, `element`, three `skills` and three `bondSkills`, eight values at level 1, six rows of the
growth table for `maxHp` and `strength` to `magicResistance`, and four words, of which the second (`turn`) and the third (`struck`) are scripts.
**Its skill:** number of the name, picture, script.

**Shop** (82, by number in a table of 256). +0 without a reader for its value, a word of bits: $02 `tools`, $04 `goods`, $08 `weapons`, $10 `armor`, $20 `spells`, each a list behind it (words up to 0; spells
bytes up to $FF). The text shows the lists; the other bits are `more`: $01 and $80 count what was sold to it (7F:F080).

**Start of a game** (81:EC35). The party, gold, coins, the bag, and for each hero what is worn, the spells and the values.

## Scripts

Enemies, items, spells, IP skills and capsule monsters share one byte code; its interpreter is 85:B452 with the table 85:B483. A script fills in the
**action** that is about to happen (7F:F44E): what kind, against whom, how much, with what chances. `act` carries it out; the end of the script leaves it to
the caller. In the ROM a jump is a distance from the start of the record.

When which script runs:

| Script | When |
|---|---|
| `turn` of an enemy, a capsule monster | its turn: it must choose the action (81:A79A) |
| `fight` of an item, script of a spell, an IP skill, a capsule skill | the action is prepared |
| `hit` of a worn item | the wearer attacks with the weapon |
| `struck` of an enemy, a capsule monster and of each worn item | the target is hit, before the damage is reckoned: weak points, protection, answers |
| `menu` of an item | it is used in the menu |

**Values.** `v0`-`v15` belong to the script and are 0 when an action begins, `result` is what a command answered (0 = it went well). The other names are words of the
action. `own0`-`own7` are kept by the fighter through the fight. Everything is a signed word. Where a value is asked for, a number (0-32767) or
one of these names may stand; which of the two is bit 15 of the word.

| Name | Word of the action |
|---|---|
| `actor`, `targets` | who acts, against whom: bit 7 the enemies, bits 0-5 which |
| `protection` | what is taken off by row and defence, in 1/256 |
| `kind`, `argument`, `special` | what is done (table in battle.md), number of the item or spell, number of its own name |
| `flags`, `elements` | battle.md, "Damage" |
| `criticalChance`, `criticalFactor` | in 100; in sixteenths |
| `hp`, `hpRange`, `hpPercent`, the same for `mp`, `maxHp`, `maxMp`, `attack` ... `magicResistance` | what is added (below 0: damage), how much chance may add (in 256), or a change in percent (read from `attack` on) |
| `inflict.X`, `cure.X` | the chance in 100 for each status |
| `extraAttack`, `resistance`, `marks` | added to the attack; the defence that was used; bit 1: the blow is thrown back |

**Commands.** `v` a variable, `V` a number or a variable, `n` a number, `L` a label.

| Command | |
|---|---|
| `end`, `cancel` | the script ends; `cancel`: and the action does not take place |
| `act` | carries the action out and begins an empty one with the same actor and targets |
| `clear` | begins the action anew |
| `goto L`, `ifFailed L` | jumps; the second when `result` is not 0 |
| `chance n, L` | jumps when a random number below 255 is below n |
| `ifEqual v, V, L`, `ifNotEqual`, `ifGreater`, `ifLess`, `ifAtLeast`, `ifAtMost` | compares with sign |
| `ifKnown n, L`, `getKnown v` | the skills (n from 1) that the capsule monster has learned in this stage |
| `setTimer t, n`, `getTimer v, t`, `ifTimerOver t, L` | six clocks for each of the party and the capsule monster; each round takes 1 off (85:ECF0). Of the target; in a script `struck` of an enemy or the capsule monster of the actor. An enemy there stops the game |
| `library n`, `return` | a script of `library.txt`, one deep |
| `set v, V`, `add`, `subtract`, `multiply`, `divide`, `divideUnsigned`, `and`, `or`, `xor` | v becomes v (command) V; the divisor is a byte |
| `absolute v`, `negate v`, `sign v`, `random v` | `random`: a number from 0 to v - 1 |
| `quotient v, w` | v becomes the low byte of w / v; in no script |
| `getRound v`, `countSide v`, `countDead v` | the round, from 0; the fighters on the side of the actor at the start; the dead of the party |
| `getTarget v, A`, `getOwn v, A`, `getActor v, A`, `putTarget v, A` | a value A of the target (the mean of several), of the one whose script it is, of the actor |
| `weapon` | an attack with the attack value of the actor; keeps `hp` if it is set |
| `strike e, V, x`, `magic e, V, x` | an attack of the elements e with the strength V, `magic`: and the intelligence of the actor. x is not used |
| `hurt V` | as `strike`, without kind and elements |
| `addIntelligence` | adds the intelligence to `hp`, away from 0 |
| `element e` | sets the elements |
| `critical n, m` | sets chance and factor |
| `change A, V, r`, `percent A, p` | sets what is added to a value and its range, or the percentage |
| `inflict s, n`, `cure s, n` | the chance of a status |
| `attack`, `defend`, `escape`, `useItem n`, `cast n`, `call n`, `capsuleSkill n`, `announce`, `kind0D` | chooses the action. `cast` answers 2 without the MP or when sealed; `call` answers 2 when there is no room |
| `castFree n`, `castSilent n` | a spell that costs nothing; the second without its name on the screen |
| `target t` | `same`; `self`; `oneOpponent`, `oneOwn`, `oneHero`: one of the living by chance; `allLiving`: of the side of the targets; `side`: the four places of the party, the dead as well, and the capsule monster if it lives; `lowest A, n, m`, `highest A, n, m`: those of the side of the targets in the order of A, from place n (0: the first) on, m of them (in no script, and wrong for enemies: ../battle.md, "Faults") |
| `sameTargets` | only those that the caller chose |
| `special n` | shows the name n of `text` table 85:9532 |
| `message n`, `messageIfFailed n` | the message after the action |
| `text V`, `endText`, `waitText`, `textTime V`, `wait n` | a line of text by its number, and how long |
| `animation n`, `effect n` | an animation at once; the one that the action will show |
| `results n`, `resultsDrained` | shows the numbers of one kind |
| `throwBack`, `mark52` | the blow hits the actor instead, unless flag 0 of the action is set; the second mark has no reader |
| `ifWearing n, f` | when the actor wears the ring n, `hp` and the percentages of `attack` and `agility` become f / 64 of what they were, the last two at most 100 |
| `clearParty`, `clearEnemies` | the changes of values during the fight are taken back |
| `noVictory` | the fight does not count among those won |
| `lastBreath` | the action goes on although the actor is dead |
| `dropDead` | takes the dead out of the targets |
| `crash..` | the code of the command is a BRK; in no script |

`python tools/formats/stats/cli.py build` names the line of an error: an unknown command, a label that is not in the record, a number that is too large.
