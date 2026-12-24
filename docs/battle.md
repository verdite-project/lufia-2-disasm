# The fights

Code: module `battle` (banks 81, 84 and 85), `item` and `stats` for what the menus use as well. The numbers and the scripts of the enemies are in [formats/stats.md](formats/stats.md),
the records in `db/modules/battle/structs.txt`, the cells in `db/modules/*/ram.txt`.

```
python tools/show.py --modules
python tools/game/fightlog.py check      plays fights and holds every number the game reckons against the formulas below
python tools/game/fightlog.py mod        the same with a changed enemy and a changed item
```

## Flow

`Battle_Run` (81:8821) is a whole fight. The map and the world map write before it: `battleKind` (7F:F8A3: 0 enemies of the map, $FF a fight of the story, else a group), `battleNumber`
(7F:F8A4), `backgroundAsked` (7F:F8A0), `touchSide` (7F:F8A1: $7F the party strikes first, $80 the enemies, $3F and $BF the same with a chance of 1/2). It answers in `battleResult`
(7F:F8A2): 0 won, 1 lost, 2 escaped.

1. **Set up** (81:8000). The list of the party (`battleParty`, 7E:0A64), the enemies and their places (81:81E6), their records (81:FC0B), the screen (81:851E): background by 97:FD40, pictures of at most
   three kinds of enemies (85:DF44, 85:EB91). A formation may name another party of its own.
2. **Rounds** (81:886F), until bit 7 of `roundSides`:
   - `Battle_StartRound` (85:ECF0): empty orders and list of turns, the round is counted, nobody defends any more, each of the enemies' timers loses 1.
   - The party gives its orders (81:C739), unless the enemies strike first or nobody can (85:9236: dead, asleep, confused). They are records of 12 bytes from 7F:F55E.
   - Who acts: heroes with their agility as it is, the confused (85:9275), the capsule monster and the enemies (81:C294, 81:C254) with their agility a little up or down. The list is 7E:1B8C, the
     fastest first; of two as fast the one who came into it first.
   - `Battle_RunRound` (81:890A): each one's turn (81:A79A), then poison, the mirrors, recovery.
3. **Turn.** An enemy or the capsule monster runs its script `turn`, which fills in the **action** (7F:F44E); a hero has the order. `Action_Perform` (81:A832) goes by the kind:

| Kind | | |
|---|---|---|
| 1 | attack | script `hit` of the weapon, then that of the ring (81:A8A8) |
| 2, $12 | spell, the second without its name | takes the MP, runs its script (81:A977) |
| 3, $13 | item, the same | taken out of the bag; its script `fight`, or `menu` if there is none (81:AA2E) |
| 4 | defend | 81:AAD0 |
| 5, $A | a script has filled in all | 81:AB07 |
| 6 | escape | 81:AB94 |
| 7 | call another enemy | 81:AC72, 85:E412 |
| 8 | IP skill | 81:AB0C |
| 9, $19 | spell without MP | 81:AF89 |
| $B | skill of the capsule monster | 81:AD3B |
| $C, $E | only the name | 81:AD8D, 81:AEE1 |
| $D | in no script | 81:AE0F |
| $F | one who is confused: an attack on either side | 81:AF37 |

   Then `Action_Resolve` (81:B057): reckoned and applied (85:CE21, results in 7F:F60C), shown (81:B08A).
4. **End.** `Battle_CheckEnd` (85:93B7): the party has lost when nobody of it lives, also when the enemies are dead as well. After a victory `Results_Show` (81:D9E1). After an escape from
   enemies of the map those who live are written back to `mapGroups` (85:EEA1).

**Escape** by the first choice of the orders is an order as well: its speed is min + rand(d) + rand(d), with d = half of the span between the lowest and the highest agility in the party (81:C826).
Nothing can fail when its turn comes, unless the fight forbids it (`noEscape`).

## Who comes

A group has a leader and seven others (81:839F).

- With a chance of 1/2 the first of the seven and the leader change places, unless the first is $FF.
- The seven are mixed. The first three kinds in the new order are those of this fight, the leader always one of them.
- How many: 1 + rand(n) + rand(n - 1), with n by the size of the party (85:9EA1). One of the leader; the others by chance among the three, as long as the row is not wider than 24 tiles.
- Each stands in front if rand(100) is not below its `rowChance`.

A group that begins with $FF is a fixed set. Which group: on a map the one of the zone (97:B9AC; in the Ancient Cave from 7F:F966), on the world map one of five with their shares by the area (86:9CF3).

## The values of a fighter

`Fighter_AddUp` (81:F4ED), after every change:

- `maxHp`, `maxMp`, `magicResist`, `intelligence`, `agility`, `strength` = base + extra + worn (`maxHp` and `maxMp` cannot come from equipment)
- `guts` the same, at most 199
- `attack` = strength + what the equipment gives, or `fixedAttack` if that is not 0
- `defence` = (agility + strength) / 2 + what the equipment gives, or `fixedDefence`

Enemies have attack and defence as fixed values. What changes during a fight stands apart, from +$37 on, and is added wherever the value is used.

## Damage

`Action_Apply` (85:CE21), for each target `Action_Hit` (85:D0CD). Divisions round down. rand(n) is a number from 0 to n - 1.

1. **Thrown back?** Status $80 throws an action with flag 4 back on the actor, status $40 one with flag 5. What is thrown back is not thrown back again (flag 0).
2. **Chance to wake**: a target that is hurt loses sleep and confusion with 20 of 100 (100 if one of its own side did it) (85:D116).
3. **Defence**: `magicResist` with flag 3, else `defence`, each with its change.
4. **Scripts `struck`** of the enemy or capsule monster, or of all that a hero wears: ring, jewel, armor, shield, helmet, weapon (85:DA11). Everything about elements, weak points and a blow that misses is in them:
   they double, halve or clear the damage, turn it into healing, or say `nullify`. Of the scripts in the library, number 40 lets an attack with a weapon miss by the agility of both.
5. **Critical**: rand(100) below `criticalChance`: the damage times `criticalFactor` / 16, and the defence counts as 0.
6. **Life** (85:D20B). With v = the value of the action, m = the factor in sixteenths (16 if not critical):

```
b = |v| * m / 16
d = b + b * rand(range) / 256
healing:  d, at most what is missing
damage:   d = max(0, d - defence / 2) / 2
          d = d - d * cover / 256
```

| | v | range |
|---|---|---|
| attack with a weapon (85:BCED) | attack + change + `extraAttack` | $40 |
| `strike` (85:B93D) | the number in the script | $20 |
| `magic` (85:B96E) | the number + intelligence + change | $20 |
| spells and items | `change` and `addIntelligence` | in the script |

   **Cover** (85:D025): 64 if the actor stands behind, 64 more if the target does (not with flag 6); $60 more if the target defends (not with flag 7). Of the party the third and the fourth stand behind;
   of the enemies those that are not in front, while one in front lives.
7. **MP** (85:D2C5): as life, but damage is not halved, has no cover, and is counted from |v| - 1.
8. **The other values** (85:D31B). `maxHp` and `maxMp`: the number and its range. `attack` to `magicResist`, only during the fight, as a percentage p of the value s that already has a change c:
   p below $80: (s * p / 100 - c) / 2 more, at least 0. From $80 on 256 - p percent less: with t = s + max(0, c), it falls by ((s + c) - (t - t * (256 - p) / 100)) / 2, at least 0. So the same spell does less each time.
9. **Statuses**: for each the chance to cure, then the chance to inflict, rand(100) below it. Death: 0 HP, all other statuses gone, and IP 0.

**Several targets.** With flag 8 the value is split before all this (85:CE6F): healing divided by the number of targets; damage times the factor
number n of the table 85:9E9B, in 1/256: 1 / sqrt(n + 1), and 1 / 256 for six (see the faults).
**Draining** (flag 1): what the targets have lost is what the actor gets (85:CF68).

| Flag of the action | |
|---|---|
| 0 | cannot be thrown back or made nothing |
| 1 | drains |
| 3 | against magic resistance |
| 4, 5 | the mirror for magic, for blows |
| 6, 7 | rows, defending do not count |
| 8 | split among the targets |

Attacks have $20, magic $01DC. **Elements** (a word) are only for the scripts `struck`; $02 fire, $04 water, $400 ice, $800 thunder, $10 light stand in spells.

**IP** (85:D508): a hero who is hurt by an enemy and lives. With damage a (at most the HP before), HP before h, guts g:

```
q = (a * 256 / h * 64 + 128) / 256           0 to 64, a quarter of a turn
IP += 12 + 2 * (256 - 256 * cos q) * (g * 128 / 100) / 256         at most 255
```

## Statuses

| Bit | | in a fight |
|---|---|---|
| $01 | poison | the end of each round: with v = HP / 20 rounded up, (2 * rand(v) + v) / 2 HP less, at least 1 (81:C652). It can kill |
| $02 | seal | no spells |
| $04 | death | |
| $08 | paralysis | no turn |
| $10 | confusion | no orders, strikes either side |
| $20 | sleep | no turn |
| $40, $80 | mirrors for blows, for magic | three rounds (85:9099) |

Sleep, confusion and paralysis each end with a chance of 1/7 at the end of a round (85:8F67). After a fight poison and death stay (85:EDBB).

**Speed** of enemies and the capsule monster (85:DD19): with v = agility, p = v * 13 / 256 + 2 (1 for v below 20): v - p + rand(p) + rand(p).

## Reward

An enemy that dies gives its exp and gold (81:FBDB), and, if there is no item yet, for each `drop` of its record: rand(100) below the chance, and 1 of 4 (81:FB1A). A formation may add to both. If bit 0 or 1 of
`rewardFlags` (7E:0B51) is set, exp and gold are four times as much. Everybody in the party who lives gets all the exp, so does the capsule monster; at most 9999999.

**Levels of heroes** (81:F7CA, up to 99):

```
sum   = the growth of all levels up to this one, a row of the table for 8 levels       (81:F87F)
value = start value + sum / 16 + rand(5)                                                guts without chance; never less than before
```

What chance has added at one level is not added to that of the next: only the better roll stays.
**Exp of the next level** (81:F9E9): a step in 1/256 begins with `hero_exp` and grows with each level by step * (e + 1) / 256, e the last number of the row of the growth table; the exp is the sum of all steps, less 10. From level 98 on 9999999.

**Capsule monster** (82:D283, 82:D31C): value = start value of the stage + sum / 16, the sum of the growth of the levels from 2 on, by the row of the monster's table and a row for 16 levels. A level counts whole for a
stage above its part of the table, half in the same, a quarter below. No chance. Exp (82:CE52): the first step is 20 and grows by (f + 1) / 256, f for 8 levels; less 10. After a victory it learns with
a chance of 1/8 one of three skills of its stage (82:CD1F).

## Pictures

**Enemies** are drawn as sprites, or in the map of layer 3 while an effect needs the sprites (`enemyMode`, 7E:15AB); one kind may be drawn as the background (`onBackground`).

**Animations** (81:895E): scripts of bank 95 from 95:8000, and a byte code of its own. A script is a *track*; tracks start other tracks and *sprites*, each with a clock, a delay, four values, four loop counters, a place
and an angle (`AnimThread`). $0B calls one of 18 effects of the table 81:8E5C: waves of layer 3 by HDMA. In the table below b is a byte, w a word. Every number that is not there hangs the game.

| Number | Command | Operands | |
|---|---|---|---|
| 00 | `End` |  | The track or sprite is over. |
| 01 | `Wait` |  | Waits as many frames as SetDelay has said. |
| 02 | `SetDelay` | b | frames for each wait. |
| 03 | `Goto` | w | the script goes on there. |
| 04 | `Call` | w | goes on there; Return comes back. One deep. |
| 05 | `Return` |  | Back behind the call. |
| 06 | `GotoIfEqual` | w, b, b | goes to w if the byte at this place of the track or sprite has this value. |
| 08 | `NewTrack` | w, b, b | a track with this script at x, y. |
| 09 | `TrackEach` | w | a track for each fighter in the list of results (7E:4F0A), at the fighter's place. |
| 0A | `NewSprite` | w, b, b, b | a sprite with this script, x, y beside its maker, and an angle. |
| 0B | `Routine` | b | calls one of the 18 routines of the table 81:8E5C, all of them waves and lights by HDMA. |
| 0C | `TrackAtActor` | w | a track at the place of the one who acts. |
| 0D | `TrackAtOwner` | w | a track at the place of the fighter this one belongs to, but not when the number of the fighter is that of the actor. |
| 0E | `TrackDead` | w | a track for each enemy and the capsule monster in the list of results that is dead. |
| 0F | `GotoByHero` |  | a table of words: goes to the one for this hero, by the hero's number. BRK for an enemy or the capsule monster. |
| 10 | `Loop1` | b | what follows runs b times, up to Next1. |
| 11 | `Loop2` | b | as Loop1, a second counter. |
| 12 | `Loop3` | b | as Loop1, a third counter. |
| 13 | `Loop4` | b | as Loop1, a fourth counter. |
| 18 | `Next1` |  | Back to the start of the loop, or on when it has run often enough. |
| 19 | `Next2` |  | The end of the second loop. |
| 1A | `Next3` |  | The end of the third loop. |
| 1B | `Next4` |  | The end of the fourth loop. |
| 20 | `Picture` | b, w, w | an own picture and map for the effect, both packed blocks by the table 85:EF53 ($FFFF there: none). b: the mode of the layers; from 4 on it depends on the side of the target. |
| 21 | `SetScreen` | b, b | puts the second value into this byte of the values for the screen (7E:123C). |
| 22 | `MapSize` | b | size and place of the map of layer 3. |
| 23 | `Nothing` |  | Does nothing. |
| 24 25 26 | `Crash1` |  | BRK. |
| 27 | `Unpack` | w, w | unpacks a block by the table 85:EF53 to this address. The bank is the byte in the cell $007E. |
| 28 | `ColorsBack` | b, w | the saved colors again, from row b on, w words. |
| 29 2A 2B | `Crash2` |  | BRK. |
| 2C | `Colors` | b, b, b, w | loads colors: row, first color, how many, and from where in bank $96. |
| 2D | `ClearMap` |  | Empties the map of the effect. |
| 2E | `ClearText` |  | Empties the map of the text. |
| 30 | `MoveMap` | b, b | moves the layer of the effect by x, y. |
| 31 | `PlaceMap` | b, b | puts the layer of the effect at x, y. |
| 32 | `Crash3` |  | BRK. |
| 33 | `MoveBack` | b, b | moves the layer of the background by x, y. |
| 34 | `PlaceBack` | b, b | puts the layer of the background at x, y. |
| 35 40 41 42 43 44 45 46 47 48 49 4A 4B 4C 4D 4E 4F | `Crash4` |  | BRK. |
| 50 | `CopyRect` | b, b, b, b, b, b | copies a rectangle from the map of the picture (7E:3800) into the map that is shown (7E:3000): column and row there, column and row here, width, height. |
| 51 | `SetLight` | b, b | row of colors, light from -$40 (black) over 0 to $40 (white). |
| 52 | `CopyRectHere` | b, b | copies a rectangle of the map to the place of this track; its size is in the values of the track. |
| 53 | `Nothing2` |  | Does nothing. |
| 54 | `AddLight` | b, b | row of colors, added to its light, which stays between -$40 and $40. |
| 55 | `ShowState` |  | Draws the values of the party anew. |
| 56 | `TrackIfCritical` | w | a track with this script if the blow was critical (criticalCount is not 0). |
| 58 | `Crash5` |  | BRK. |
| 59 | `SendMap` | b | sends the map at 7E:3800 to this place of the video memory (table 97:B554). |
| 5A | `BackOff` |  | Stops the movement of the background and sends the map at 7E:3800 to place 4. |
| 5B | `BackOn` |  | The background again: copies its map to 7E:3800, sends that to place 4 and starts the movement. |
| 5C | `Upload` | w, w, w | unpacks a block by the table 85:EF53 and sends it to this address of the video memory, so many bytes. |
| 5D | `Upload2` |  | The same as Upload. |
| 5E | `Iris` | b | a round window whose radius is this value of the track; $FF ends it. The rest of the picture is masked by window 2. |
| 5F | `Shutter` | b | a window over the middle that is as wide as twice this value of the track; from $7C on the whole width. |
| 60 | `PlaceHero` | b, b | how far the hero stands away from the usual place, x, y. Nothing for an enemy or the capsule monster. |
| 61 | `Pose` | b | the pose of the hero. Nothing for an enemy or the capsule monster. |
| 62 | `EnemyMode` | b | enemies in the map (1) or as sprites (2), and sends pictures and colors at once. |
| 63 | `Skip` | b | reads the byte and does nothing. |
| 64 | `MirrorEnemy` |  | Mirrors the picture of the enemy, or turns it back; nothing for the party. |
| 65 | `Move` | b, b | moves the fighter by x, y: a hero's sprites, or the place of an enemy. |
| 66 | `Show` | b | $80 shows the picture of the enemy or of the capsule monster, 0 hides it. Nothing for a hero. |
| 67 | `PoseIfWell` | b | as Pose, but only if the hero is not dead, poisoned, paralyzed or asleep. |
| 68 | `MirrorCapsule` |  | Mirrors the picture of the capsule monster, or turns it back; nothing for others. |
| 69 | `MoveCapsule` | b, b | moves the capsule monster by x, y. |
| 6A | `PoseBack` |  | The hero's pose as it was before. |
| 6B | `EnemyModeSoon` | b | as EnemyMode, sent with the next frame. |
| 70 | `Sound` | b | a sound. |
| 71 | `Numbers` |  | A sprite for each digit or word of every entry in the list of results. |
| 72 | `SoundIfTwo` | b | a sound, but only when the first two tracks are both in use and no enemy is drawn as the background. |
| 80 | `TurnFromStart` | b | the angle becomes the one at the start plus this. |
| 81 | `Turn` | b | added to the angle. |
| 82 | `Aim` | w, w | the angle from here to x, y. |
| 83 | `Forward` | w | goes so far along its angle, in 1/256. |
| 84 | `Back` | w | goes so far against its angle. |
| 85 | `BackTurned` | b, w | goes against the angle plus b. |
| 86 | `Crash6` |  | BRK. |
| 87 | `Shape` | w | the picture of the sprite in one word as in the memory of the sprites: tile, colors, layer, size, mirrored or not. |
| 88 | `ShapeHigh` | w | as Shape, from the second half of the tiles. |
| 89 | `ShapeLong` | b, b, b, b | mirror bits, tile, layer, size. |
| 8A | `Crash7` |  | BRK. |
| 8B | `Crash8` |  | BRK. |
| 8C 8D | `Hang2` |  | Runs forever. |
| 8E | `NewSpriteOnTrack` | w, b, b, b | a sprite that goes with this track: script, x, y, angle. |
| 8F | `Hide` |  | The sprite is not drawn. |
| 90 | `Alone` |  | The sprite no longer goes with its track. |
| 91 | `Scatter` | b, b | which of the four places (x, y from the track, x, y of the track: table 81:A25F), and how far: sets it to a random number around 0. |
| 92 93 | `Crash9` |  | BRK. |
| 94 | `Around` | b, w | puts x, y at this angle and distance around the place of the track. |
| 95 | `Place` | w, w | x, y from the track. |
| 96 | `NewSpriteRound` | w, b, w, b | a sprite with this script, put at this angle and distance around the track, and an angle of its own. |
| 97 | `Orbit` | b, b | puts x, y at an angle and distance that are values of the sprite. |
| 98 | `Mirror` | b | the mirror bits. |
| 99 | `Tile` | b | the tile. |
| 9A | `Palette` | b | colors and half of the tiles. |
| 9B | `TileFrom` | b | the tile is this value of the sprite. |
| 9C | `Layer` | b | the layer of the sprite. |
| 9D | `Size` | b | 1: a large sprite. |
| C0 | `SetValue` | b, w | sets one of the four values. |
| C1 | `AddValue` | b, w | adds to one of the four values. |
| C2 | `RandomValue` | b | sets one of the four values to an even random number below 256. |
| D0 | `Sprite0` | w | a sprite with this script at the place of its maker, angle 0. |
| D1 | `Sprite80` | w | as Sprite0, angle $80. |
| D2 | `SpriteAngle` | w, b | as Sprite0, with an angle. |
| D3 | `SpriteFar` | w | a sprite 50 to the right and 50 down, angle $20. |
| D4 | `OnTrack0` | w | a sprite that goes with this track, angle 0. |
| D5 | `OnTrack80` | w | as OnTrack0, angle $80. |
| D6 | `OnTrackRight` | w | as OnTrack0, 16 to the right. |
| D7 | `OnTrackUp` | w | as OnTrack0, 16 up. |
| D8 | `OnTrackAngle` | w, b | as OnTrack0, with an angle. |
| D9 | `OnTrackY` | w, b | as OnTrack0, so far down. |
| DA | `TilePlain` | b | the tile, on layer 3, small, not mirrored. |
| DB | `TileOfValue` |  | The tile is the third value of the sprite. |
| DC | `OrbitValues` |  | Puts x, y at the angle of the first and the distance of the second value. |
| DD | `Colors1` | w | 16 colors of bank $96 into row 1 (from color 16). |
| DE | `Colors9` | w | 16 colors of bank $96 into row 9. |
| DF | `Colors10` | w | 16 colors of bank $96 into row 10. |
| E0 | `Delay1` |  | A wait is one frame. |
| E1 | `Delay2` |  | A wait is 2 frames. |
| E2 | `Delay3` |  | A wait is 3 frames. |
| E3 | `Delay4` |  | A wait is 4 frames. |
| E4 | `Delay5` |  | A wait is 5 frames. |
| E5 | `Delay6` |  | A wait is 6 frames. |
| E6 | `Delay8` |  | A wait is 8 frames. |
| E7 | `Delay10` |  | A wait is 10 frames. |
| E8 | `Delay20` |  | A wait is 20 frames. |
| E9 | `Track0` | w | a track with this script at 0, 0. |
| EA | `TrackMiddle` | w, b | a track with this script at x = 128 and this y. |
| EB | `SendMap0` |  | As SendMap with 0. |
| EC | `ForwardByte` | b | as Forward. |
| ED | `BackByte` | b | as Back. |
| EE | `Forward1` |  | As Forward with 1. |
| EF | `Forward2` |  | As Forward with 2. |
| F0 | `Forward3` |  | As Forward with 3. |
| F1 | `Forward4` |  | As Forward with 4. |

## What has been measured

`python tools/game/fightlog.py check` plays seven fights on the original and compares each number at the place where the game writes it. Compared there: damage of weapons, strikes and spells with rows and defending,
defence and magic resistance, healing by items, MP, the life that is left, IP, poison, the speed of enemies and the capsule monster, exp and gold with their sums, the values of heroes at new levels and the exp of the next level.
`fightlog.py mod` does so for a changed enemy and item.

Read from the code only, and not compared with a fight: what the scripts `struck` make of elements and of a blow that misses, the changes of the other values in percent, the table for several targets but for six (seen: no damage),
draining and the chance of a drop.

`python tools/game/menuplay.py capsules` does the same for capsule monsters: the values and the next exp for each kind and form at 16 levels, victories with the skills learned, and meals that change the form.

`inputs/fights.jsonl` holds six fights for moved ROMs:

```
python tools/emu/movedcheck.py build/x --list inputs/fights.jsonl --layout a="shuffle=1,areas=BANK_81" --layout b="shuffle=1,areas=BANK_85"
```

## Faults of the original

- `Enemy_MakeRecord` (81:FC0B) takes `rowChance` for the level.
- An enemy that is called stands in front when rand(100) is **below** its `rowChance`; at the start it is the other way (85:E412, 81:839F).
- The factors for damage that is split are 1 / sqrt(2) to 1 / sqrt(6), and begin at place 1 of their table, but are read by the number of targets (85:CE6F). So two targets get what was meant for three, and for
  six the byte behind the table is read, a 1: a spell on six enemies does nothing. Seen in the emulator, in a fight set up with six.
- Lists by a value (`lowest`, `highest`) are sorted as many times over as the number of the value says, not as the list is long; for `mp`, `maxHp` and `maxMp` that is too few (85:C45E).
- `target side` in the script of an enemy names the party, because it takes off the bit that says enemies (85:BC39).
- MP damage is counted from one point less (85:D2C5).
- `Hero_TakeHp` and `Hero_TakeMp` return with rts on one way and with rtl on the other; nothing calls them.
- The command `Unpack` of the animations takes the bank from the cell $7E:007E.

