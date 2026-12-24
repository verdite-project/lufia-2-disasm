# The Ancient Cave

99 floors that the game makes at run time, one after the other, as map `$F0`. In the ROM this map is the hall at the mouth of the cave, 23 x 24 squares with seven persons, and that is what one gets who comes
from elsewhere or was beaten. Whoever goes down its stairs comes to `$F0` again, now by an exit (`comesByExit`, 7E:05B4, is not 0; 83:B254), and `Floor_Build` (83:9013, `db/modules/cave`) puts a floor in its place in work RAM.
Floor 99 is a map of its own, `$F1`. The tables are files: [formats/cave.md](formats/cave.md).

```
python tools/game/cavefloor.py show 40 --seed 5         one floor as text, reckoned from the ROM and 55 random numbers
python tools/game/cavefloor.py compare --floors 98      each floor from 1 to 98 built by the game in the emulator and reckoned again
python tools/game/actorproof.py                         changed tables, seen in the emulator
```

`compare` gives the game other random numbers for every floor, keeps the work RAM where `Floor_Build` begins and where the floor stands (83:999C), and reckons the second from the first:

| Compared | Agree |
|---|---|
| floors | 98 of 98 |
| squares, lower layer | 790272 of 790272 |
| squares, upper layer | 790272 of 790272 |
| chests: places, contents | 764 of 764, 784 of 784 |
| enemies: places, kinds | 1068 of 1068, 534 of 534 |
| state of the random numbers afterwards | 98 of 98 |

## Going in and coming out

**In** (`Cave_Enter` 84:878A). The numbers of the visits and of the defeats are in 7E:0B6A and 7E:0B6C. The game keeps heroes, bag, gold and other state in 7F:B000, so nothing is lost. What
the party has of the 41 things in `KeptThings` (94:EEA0), in the bag or on the heroes, is taken out of the kept state and stays with them (list at 7F:BF00). Then the heroes begin anew at
level 1 with the values of `Hero_SecondGame`, an empty bag but for ten potions, and no spells. `caveFloor`, `caveKeyGiven`, `irisGiven` are 0.

**Out** (`Cave_Leave` 84:890B). The kept state comes back. If the party was not beaten, everything from `KeptThings` that it has now is added to the bag, and the story flags $C8 to $D0 are set for the treasures of
Iris that it carries. Beaten (`Cave_Lose` 84:8B9C, `caveLost` = $FF) it gets back only what it had taken in.

## The next floor

`Cave_NextFloor` (83:9E31), when the party comes to map `$F0` by an exit:

1. The deepest floor is kept in `caveDeepest` (7E:0B75).
2. 1 to 32 random numbers are thrown away, by `frameCount`. This is the only thing that depends on when the player goes down the stairs.
3. `FloorTilesets` gives the tileset by (floor - 1) / 10; metatiles, patterns, tiles, song and palette animation follow from it, the palette also from bits 1 and 2 of the floor.
4. `Floor_Build`, then `caveFloor` is one higher. Floor 99 is loaded as map `$F1` instead, and `caveFloor` stays.

**Random numbers** (80:82C7): 55 bytes at 7E:0521, taken one by one. When all are used up they are mixed: the first 24 with those 31 further, then the others with those 24 before (exclusive or).
`Random_Below n` (83:9E1B) is n * r / 256; `Random_Middle n` (83:9DE4) the mean of two of them.

## How a floor is made

A floor is 96 x 84 squares. It is first drawn on a grid of 16 columns and 14 rows of **cells** (`roomGrid`, 7F:EA00; its first and last row stay empty), a cell being 6 x 6 squares.

**1. Chests** (83:9058), before there is a place for them. All eight get a content:

- With 5 in 256 one of the nine treasures of Iris is drawn. If it did not lie on a floor in this visit and the party does not have it (story flag), it is in chest 0.
- Else, from floor 21 on and if the party has none yet, chest 0 has item $2D, with which it can leave, if a number below 60 is less than the floor.
- Each other chest draws a number:

| Number | of 256 | Content |
|---|---|---|
| $AE-$FF | 82 | something for sale with bit 0 of byte 7 of its record |
| $81-$AD | 45 | something for sale without it |
| $63-$80 | 30 | one of 35 spells; if somebody knows it, as $24-$5D |
| $5E-$62 | 5 | a chest with another picture: one of the 41 `KeptThings` |
| $24-$5D | 58 | one of nine common things, those in the middle more often |
| $00-$23 | 36 | one of 31 rare things |

"For sale" means bit 1 of the first byte of the record is set, bit 5 of the first and of the second byte not, and a price below 1000 * (floor + 1); from floor 60 on any price.

**2. Rooms** (83:91E7). Row by row, from left to right, blocks of 1 to 4 cells in both directions, the middle sizes more often, at most seven, each with its own number; none smaller than two cells. A
block fills only cells that are free. Of a room that was cut in two only one part stays; the rest goes to a neighbour or away (`Room_KeepOnePart` 83:9BDD). If the part it finds first
is one cell, this cell joins its neighbour and the other part stays.

**3. Ways** (83:9273). From a cell drawn at random `Rooms_Walk` (83:9B62) goes everywhere it can: inside a room in all directions, into another room only up or down. Each border it crosses is a way. A
cell it cannot reach is joined to a room beside it by a bridge of one or two cells (83:9284); then the walk is made again, and what is still not reached is filled up. Of several ways between two rooms
one is drawn and the others go. **Every room can be reached from every other one**: only what the walk has marked is kept.

**4. Places** (83:9405). Cells are drawn among those without a mark:

- the arrival, at square 2, 3 of a cell;
- then the two cells at each way are marked, and the stairs come into another cell (if all are marked, anywhere);
- with 16 in 256 a square that heals;
- with 16 in 256 a **lair**: 13 enemies are tried at squares of the first block of 2 x 2 cells of one room that a number below 128 takes, and all chests as far as they fit;
- 4 to 7 enemies, each at one of four squares of its cell; none within the arrival's neighbourhood, none on another;
- in every block of 2 x 2 cells of one room a chest, up to eight; none near another, nor on the stairs.

An enemy is drawn from six bytes in `CaveEnemySteps` (94:D95C) from place 2 * (floor - 1) on, so the choice moves on by two monsters with each floor. `EnemyLooks` (94:DDF6) gives its look,
and with that its behaviour. The number of the enemy in the fight is the one that was drawn.

**5. The map** (83:959D). Eight bits say which neighbours of a cell belong to its room; `PatternByNeighbours` (93:D59B) turns them into the number of a pattern, `PatternRows` (93:D69B) into a rectangle
of 6 x 6 squares in the block of patterns. It is copied in both layers without its empty cells, and every way gets pattern $39. Then four metatiles of the floor are changed by the
lowest two bits of the number of the room (table $0A of the tileset's record), so that rooms differ; and with 48 in 256 a square with nothing on its upper layer gets a variant of its metatile (table $04), if that has one. At last the stairs, the
square that heals and the chests are put on the upper layer, those with one of the `KeptThings` with a metatile of their own.

From here on (83:999C) it is a map like others: 8E:B847 writes exits, ways, persons and chests into the copy of the map's record, and the persons begin as in any dungeon
([actor.md](actor.md)).

## What stays between floors

| Address | Name | |
|---|---|---|
| 7F:E696 | caveFloor | the floor that comes next; 0 outside |
| 7F:E75B | caveKeyGiven | $FF as soon as the party has taken item $2D, then none lies there any more; else set anew for each floor |
| 7F:E75E | irisGiven | a bit for each treasure of Iris that lay on a floor, taken or not |
| 7E:0521 | | the random numbers |
| 7E:0B75 | caveDeepest | also after the visit |

Nothing else of a floor is kept: there is no way up. The heroes, their bag and the spells they have found go on.

## Faults of the game

They change floors, and `cavefloor.py` has them all:

- A chest looks for others two squares to the right and below, but one to the left and above (83:9A6B): two chests may touch.
- For a tall enemy the square beside it is not looked at, but a column with the number of its shape (83:9A09).
- The code that should take corners out of the eight bits of a cell clears the bits of a 0 (83:95FC and the three places behind it).
- While variants are drawn the upper half of A keeps what was there, so after some squares the rest of a row of a cell gets none (83:97E8).
