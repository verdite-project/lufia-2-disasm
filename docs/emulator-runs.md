# Runs of the game under the emulator

What there is to run, how it is run, and what the runs have proved. The tools are described in the toolkit (`docs/emulator.md` there); the
plug-in for this game is `tools/game/emu.py`, and its first lines say how each action works. Everything below works from the tracked files and the ROM.

## Work RAM that the runs rely on

Addresses are in bank 7E unless they say 7F. "Word" is 16 bits.

| place | meaning | evidence |
|---|---|---|
| `$05AC` | number of the map, 00-F1 (00, 01 world maps; F0 Ancient Cave, F1 its end) | command $16 and the exits write the next one to `$05AE`, the loader copies it; 242 records at 87:8010 |
| `$05B0`-`$05B3`, `$05B5` | next place x, y (squares of 16 pixels), how the party comes in; bits 7 and 3 of the last: change now | 83:B747, 83:B76E; the action `warp` writes them |
| `$05B4` | map one came from | 83:B254: the Ancient Cave is laid out anew when it is not 00 |
| `$06BA`, `$06E2`, `$0692` + n | x, y and direction (0 down, 2 left, 4 up, 6 right) of entity n; entity 0 is the party, 40 in all | 83:BB08; the profile `walk` steers by them |
| `$05D2`, `$05FA`, `$0622` + n | sprite, number and flags of entity n | 83:BB08 |
| 7E:4000 on | one byte for each square: bit 0 somebody stands there, $10 closed on top, $20 closed on the left | 83:FBC6; ways found with it are walked in the jobs |
| `$099B` | bit 7: an event script runs; `$09B7` (3 bytes) its next command, `$099E` (3 bytes) the scripts of the map | interpreter 80:9D00 |
| `$0583`, `$0581` | brightness as in INIDISP; not 0 while it fades | NMI 80:862D |
| `$006A` | bank of the program that the NMI calls: $83 on a map, 0 none | 80:864C |
| "has control" | the test 83:80CD, that the game makes before it opens the menu | function `ready` in the plug-in |
| `$0A13` | not 0 in a battle | 81:8821 |
| `$0A7A`, `$0A7B`-`$0A7E` | how many in the party, who (FF nobody): 0 Maxim, 1 Selan, 2 Guy, 3 Artea, 4 Tia, 5 Dekar, 6 Lexis | commands $2B, $2C |
| `$0A8A` | gold, 3 bytes | command $22, shops |
| `$0A8D` | bag: 96 words, thing in bits 0-8, how many in bits 9-15 | shops, menu |
| `$077E` on | story flags, one bit each; `$079E` on counters | commands $1A, $1B |
| `$0BAD` + $BE n | figure n: +$0E level, +$0F state (bit 2: down), +$11 HP, +$13 MP, +$25 and +$27 their greatest, +$5F experience, +$66 six things worn (words), +$96 36 spells, +$BC IP | menu, save code 85:C954; the jobs write and read them |
| `$0A6E`, `$0A80` | addresses of the records of up to 6 monsters and 4 figures in a battle; the same form | 81:8821 on |
| `$1345` | the monsters of the battle, 6 numbers, FF none | 81:81E6 |
| 7F:F8A2-7F:F8A4 | result of the battle (1: lost), kind (0 prepared record at 7F:F756, 1 group, FF story), number | 81:81E6, 83:843E |
| 7F:F44E, 7F:F454, 7F:F456 | whose turn ($80 up: a monster), what is done, its number | requirement `does`, checked against the screen |
| `$0A7F` | 7 when a capsule monster is with the party; `$11A3` which of the seven, `$11A4` its form, `$11BB` + n: number n is owned | 82:C261, 82:E7AA; `capsules.jsonl` |
| `$0B55` | coins of the casino | the games show them, 84:A689 |
| 7F:E696 | floor of the Ancient Cave | 83:B254; the sign on the screen |

Tables: maps 87:8010 (8 bytes each), exits, places and people of a map by CF:FCBC (`tools/game/mapdata.py`), things 96:CF69, spells 95:FA5B, skills 84:8F10,
monsters 96:85C0 (224), groups 97:BE93 (192 of 8 bytes: the game takes up to three kinds of them by chance), battles of the story 97:C53D (39), commands of
the event scripts 80:CA14.

`python tools/game/events.py check` reads every event script to its end: 242 maps, 1322 scripts, 69,360 commands of 162 kinds.
`python tools/game/mapdata.py check` reads the records of the maps: 1543 exits, 473 places, 1648 people.

`python tools/emu/joblists/make.py facts` prints the next three:

- Maps F2-FF have no content: the 14 records begin with the same three addresses, which none of the 242 records before them has. There are no jobs for them.
- No exit leads to the maps 02 (opening and end) and F1 (end of the Ancient Cave); a script or the program does.
- The monsters 153, 206-210 and 222 are in no group and in no battle of the story. In a job they fight like the others. The Ancient Cave chooses its
  monsters by itself (`CaveEnemySteps`, 94:D95C), but has none of these seven either.

## Input scripts

| file | frames | what happens |
|---|---|---|
| `power_on.inp` | | title; the check of the build uses it |
| `start.inp` | 2,612 | power-on, a new game, the name, opening, first moment of control in map 04; saves the state `control` |
| `explore.inp` | 6,991 | the same, then: a shop, the town, the church, an old man, the world map, the cave with the first puzzles (map 05); talks and doors |
| `to_save.inp`, `save.inp` | 3,900 | the way to the church and the game saved in slot 1 |
| `load.inp` | 1,222 | from power-on, with a save RAM: slot 1 is loaded |
| `menus.inp` | 6,258 | `load.inp`, then every page of the menu |
| `boot_page.inp` | 1,720 | Start and Select held from power-on: the page that erases the saved games |

`python tools/emu/inputs.py frames FILE` prints the length. They use the pad only.

## Save RAM

8 KB at 70:0000, four slots of $800 bytes; `tools/game/saveslot.py` describes, shows and changes them.

    python tools/game/saveslot.py example build/example.srm      the game itself saves a party of four with many things
    python tools/game/saveslot.py show build/example.srm
    python tools/game/saveslot.py prove build/example.srm        2048 of 2048 bytes the same; 2134 of 2134 cells as read from the file

`prove` writes the slot of the game anew from what it has read, and compares; then it lets the game load the file and compares the work RAM. The example is made on
the spot and not tracked. The harness puts a file given with `--sram` in place and leaves the one the run wrote in its folder
(`home/Saves/baserom.srm`); `jobcmp.py` and `compare.py` do not compare the save RAM.

Two peculiarities of the original: 8E:BA0D copies nine bytes from 7F:D095, and the last of them (7F:D09D) is lost, as the next piece is written over it. Each slot is hidden with
random numbers from a start value that lies in it, so two saves of the same game look different.

## Jobs

`python tools/emu/joblists/make.py` writes the lists; its first lines say what each is.

    python tools/emu/mkstate.py --rom baserom.sfc --states build/cmp/states/base
    python tools/emu/jobcmp.py run tools/emu/joblists/LIST.jsonl build/cmp/LIST --states build/cmp/states --workers 6

This plays the original alone; `--b NAME=ROM` adds other ROMs to compare with. Every job has a requirement that shows it did what it is for; the last lines of the
run count them. A requirement that is not met is a line with FAILED. `saved.jsonl` needs `build/example.srm`.

| list | jobs | frames | what |
|---|---|---|---|
| `story.jsonl` | 3 | 13,900 | three input scripts from power-on: a new game, the walk, saving |
| `saved.jsonl` | 2 | 7,650 | `load.inp` and `menus.inp` with the example save |
| `maps.jsonl` | 702 | 491,400 | 242 maps; 218 of them from a second square; each once more with story flags by chance |
| `commands.jsonl` | 311 | 248,800 | each kind of command that a map uses, twice where there are two places |
| `bosses.jsonl` | 41 | 61,200 | 39 battles of the story; a defeat in the story, a defeat by an encounter |
| `groups.jsonl` | 192 | 230,400 | 192 groups |
| `monsters.jsonl` | 224 | 207,600 | 224 monsters, each alone |
| `spells.jsonl` | 74 | 51,400 | 36 spells in a battle; all 38 with the menu |
| `skills.jsonl` | 158 | 142,200 | each skill of a thing worn (IP) |
| `things.jsonl` | 82 | 59,800 | things used, strikes of the weapons, defence, escape |
| `shops.jsonl` | 65 | 65,000 | all shops, inns and churches that a script opens |
| `tools.jsonl` | 30 | 36,000 | arrow, fire arrow, bomb, hammer, hook in Maxim's hand (`$0C1F`), used on 30 maps with puzzles |
| `menu.jsonl` | 18 | 16,900 | every page of the menu twice, saving, the page that erases |
| `cave.jsonl` | 15 | 22,600 | the Ancient Cave: its entrance with the things taken away, and floors 1-98 (14 of them) |
| `casino.jsonl` | 24 | 72,000 | the games F0-F7 (84:A689), each played three ways |
| `capsules.jsonl` | 10 | 40,700 | page of the capsule monsters, feeding; a fight with each of the seven |

All 1,951 jobs (1,767,550 frames) do what they say. One full run takes about 35 minutes with 6 workers on a machine that has other work too.

`python tools/game/casinoplay.py check` plays the games of the casino by rounds and reckons them again ([casino.md](casino.md)).

Some requirements prove less than others: `shops.jsonl`, `casino.jsonl`, `menu.jsonl` and the spells of the menu ask only that the page or the game was opened, not that something was
bought, won or changed; `tools.jsonl` asks that the tool was used, not that a puzzle was solved; 14 maps (`STILL` in `make.py`) ask only that the map was there.

What the jobs met:

- After a defeat in battle 0 of the story the game starts anew (`lost_story`). When the encounter of a map is lost, 83:ACEF opens the page with the saved games (`lost_encounter`).
- The spells 24 and 25 (Warp, Escape) cannot be chosen in a battle: bit 7 of their first byte behind the name is 0. The other 36 can.
- Some commands stand inside of a text: `new_line`, `choose` and others. A script cannot begin with them. Their jobs begin with the command that opens the text.
- A text said by a person needs that person on the map. Where another text has the same command, the job takes that one.
- The groups 116, 120, 124 and 127 have one monster that runs away at once; their jobs ask only that it was there.

## Which code runs

    python tools/emu/joblists/coderun.py build/cmp/LIST ...          share of the bytes in the code map; --missing: what ran and is not in the map; --routines FILE: what never ran
    python tools/emu/joblists/unmapped.py                             the same from traced runs (batch.py), with the instruction that led there

All lists together run 156,554 of the 201,933 bytes in the code map (77.5 %), the most of `map` (98.0 %) and `text` (94.7 %), the least of `worldmap` (55.2 %) and
`item` (59.9 %). Nothing ran that the code map does not have. Of 1,004 routines, 33,372 bytes, nothing ran. The longest are the makers' menu (`Debug_Menu`, 85:8045),
85:E923 (behind `Unused_DissolveCount`, 85:E8E8), the opening on the world map (`World_RunOpening`, 86:92DF; the lists press Start before it begins), `OrderList_Describe` (85:9906), the makers' viewer
of enemies (`BattleViewer_Run`, 84:9B3E) and `Bag_Sort` (82:A9B5). `coderun.py` counts every label at the outer level as a routine.

## Proof that a changed file is seen

`python tools/game/pictureproof.py play` builds a ROM with other colours, letters, pictures and animations and compares what the game shows with what the files say, 17 lines. `control` does the same without the changes; there each of
the 17 comparisons has to fail. About half a minute each.
