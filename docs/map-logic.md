# The map logic

Doors that open when somebody stands on a switch, pillars that are pushed, bridges, traps, the riddles of the dungeons: each map can have programs for them, in a small language of its own.
It has nothing to do with the event scripts ([script.md](script.md)), which tell the story. Bank `$80` has the interpreter (`80:CBAE-EA5B`, module `logic`), `8F:8000-90:BE64` the programs. The commands:
[logic-commands.md](logic-commands.md). The map itself, its cells, pieces and tables: [map.md](map.md).

```
python tools/formats/logic/cli.py extract               ROM -> assets/logic/
python tools/formats/logic/cli.py verify                both ways, and the comparison with the ROM
python tools/formats/logic/cli.py stats                 how many maps and commands; which commands are never used
python tools/formats/logic/cli.py uses slide_up         where commands stand
python tools/formats/logic/cli.py handlers              the table of the commands against the code of their handlers
python tools/formats/logic/cli.py errors                wrong files and the messages for them
```

146 of the 242 maps have programs: 825 entries of tables, 13,162 commands. 145 of the 181 commands are used (`stats`).

## The files

`assets/logic/maps/XX.txt` has the programs of map `$XX`; a map without a file has none. `room.bin` is what stands behind the last program: 412 bytes that nothing reads, the room for longer ones.

```
table events
    ready  ready
    loaded  loaded

table lists
    $80  list_80

loaded:
    goto_if_not $1D, l1
    put $23, $07

l1:
    end

list_80:
    areas $60 $61 $62

ready:
    watch_any $20
    goto_unless_new l3, l2
    open $01

l2:
    flag

l3:
    wait 1
    goto ready
```

A command stands with its values on a line, a label in front of it. A line that begins with `#` is a comment. In the block of a map 16 words come first, the offsets of the tables; a table has rows of a number
and a word, the offset of the program, up to `$FF`. The programs lie behind them. All words count from the start of the block, so a block may lie anywhere, over the edge of the bank too.

| Table | Word | The number is | A program starts |
|---|---|---|---|
| `events` | 0 | an event, below | |
| `ahead` | 1 | a row of table `ahead` of the map's record | when the party presses the button in front of the place (`Logic_StartAhead`, called at 83:BE90) |
| `sword` | 2 | a row of `sword` | when the party strikes with the sword in front of the place (83:C375), together with event 7 |
| `effect_1e` | 3 | a row of `effect_1e` | when an effect of a tool comes there (83:F1BC) |
| `effect_1a` | 4 | a row of `effect_1a` | when something explodes there (83:EF22), together with event 8 |
| `lists` | 5 | $80 + number of a list | never: these are lists of areas, for places from `$80` to `$9F` |
| `effect_2a` | 7 | a row of `effect_2a` | when an effect of a tool strikes there (83:EC4F) |

The other nine tables are empty in every map, and no routine names them.

| Event | Name | When |
|---|---|---|
| 0 | `ready` | the party gets the control: at the end of the arrival on the map, after a fight, after the start over (83:B4E7, 83:8587), after `start`, and when the party has lifted, put down or pushed something or used a tool (83:81C6) |
| 1 | | the party jumps down from an edge (83:BDFC) |
| 2 | `loaded` | the things of the map have been put in their places; the picture is still off (`Map_PlaceThings`) |
| 3 | | a person comes to a square with a metatile of kind 9 (83:D76E) |
| 4, 5, 8, 9, $C, $D | | commands of the effects that tools make (83:F08E, 83:EAA3, 83:EF22, 83:E25E, 83:EC03, 83:EDA8). $D leaves a byte of the effect in variable `$BF` |
| 6 | `won` | a fight was won (83:8450) |
| 7 | `sword` | the party strikes with the sword (83:C375) |
| $A | | the party has come into another room (8E:B28F) |
| $B | | the party uses a tool of kind 3 (83:C2A2) |
| $E | `put` | a thing was put down (83:F7DF) |
| $F | `record` | the record of the map has been copied to work RAM (83:B5D3) |
| $10 | `restarted` | the map starts over (83:850F) |
| $11 | `menu` | back from the menu (8E:B000) |

## How it runs

`Logic_Run` (`80:CBAE`) is called once in a frame. There are eight threads. `threadState` (`7F:D18C`) has bit 7 while a thread runs, and in the other bits the frames that it waits. A thread runs until it waits or ends, so
everything between two `wait` happens in one frame. `Logic_Start` (`80:E722`) puts the program of an event into the first free thread; if all are taken it replaces thread 0.

- **Flags**, 160: `$00` to `$9F` in `logicFlags` (`7F:D100`). The first 32 stay while the party goes from map to map in a dungeon, until it is on the world map; the others are cleared with every map.
  They are not the flags of the event scripts (`7E:077E`).
- **Variables**, 32 bytes: `$A0` to `$BF` in `logicVariables` (`7F:D114`). `$BF` gets the answers of some commands: the slot of a new figure, the kind of a metatile.
- **Areas in RAM**, 27: `$E0` to `$FA`, four bytes each in `areaLeft`, `areaTop`, `areaRight`, `areaBottom` (`7F:D1A3`, 64 bytes apart). Right and bottom are the first column and row that do not belong to the area.
- **Arguments**: `thread` and `call` give a program up to three values, `arg1` to `arg3` (`$FC` to `$FE`). `$FB` is `here`, the place of the event, where a place is asked for, and `asked`, the number that the
  thread asked for last, elsewhere.
- **`call`** keeps the place, the arguments and the last answer in `logicCalls` (`7F:D466`), records of ten bytes. It looks for a free one and never checks that there is one; the thirteenth would reach into `callDepth`.

### Questions

`watch_...` asks something and leaves the answer in the thread, together with a second bit: whether it is another answer than before. "Before" is the flag that has the **same number as the place**. So flag `$20` belongs to place
`$20`, and a program that watches a place looks like this:

```
l1:
    watch_any $20               somebody or something on the switch?
    goto_unless_new l3, l2      the same as last time: l3; just left: l2
    open $01                    just stepped on
    goto l4
l2:
    close $01
l4:
    flag                        flag $20 = the answer, for the next time
l3:
    wait 1
    goto l1
```

`goto_if_...` asks and jumps at once, without a flag. `goto_if_free` jumps also when the flag of the place is set.

### Pieces

`put` copies a **piece**: a rectangle of cells that lies somewhere else on the same map, mostly outside of the part that the party can reach (table `pieces` of the record). That is how a door gets another look or a bridge appears. `put` first takes the things
away that lie there and puts them back behind it; `put_plain` does not. `slide_...`, `fly_...` and `carry_...` make a figure out of a piece, a sprite that moves one square; the cells of the map do not change by it. They want an area
in RAM: its left and upper edge move with the figure, the right and the lower one stay. With a plain place they would write beside the areas.

### What to look out for

- A place that the record does not have becomes its first place (`Logic_FindPlace`), and an area that it does not have leaves the bounds of the one before. Neither stops the program.
- `goto_if_lt_n` and `goto_if_lt` with 0 always jump, `goto_if_ge_n` and `goto_if_ge` never: they compare with the value less 1.
- A thread that waits for a figure (`wait_person`, `wait_thing`, `wait_party`) runs its command again in every frame.
- The block of map `$BC` ends with a conditional jump. If that did not jump, the thread would go on in the block of the next map.

## Cells in RAM

| Address | Name | |
|---|---|---|
| `7F:D100` | `logicFlags` | 20 bytes |
| `7F:D114` | `logicVariables` | 32 bytes, `$A0` first |
| `7F:D134` | `threadPlace` | 3 bytes for each thread: the next command |
| `7F:D14C` | `threadAnswer` | bit 7 the answer, bit 0 it is a new one |
| `7F:D15C` | `threadTested` | the number that was asked for; the arguments follow, 8 bytes apart |
| `7F:D17C`, `7F:D184` | `threadX`, `threadY` | `here` |
| `7F:D18C` | `threadState` | |
| `7F:D194`, `7F:D196` | `logicBase`, `logicBank` | the block of the map; bank `$FF`: none |
