# The moved ROMs

What a moved ROM is, how it is checked and what a check is worth: `toolkit/docs/relocation.md`. This page has the state for this game.

```
python tools/build.py --build-dir build/x --moved rot=rotate shuf=shuffle=1 lab=shuffle=1,labels r256=rotate=256
python tools/emu/compare.py --a baserom.sfc --b build/x-lab/lufia2.sfc --inputs inputs/power_on.inp --channels video,apu,spc
python tools/game/saveslot.py example build/example.srm            # once; for load.inp, menus.inp and tour.inp: --sram build/example.srm
python tools/game/rooms.py build/x-lab                             # every room
python tools/emu/movedcheck.py build/y --list tools/emu/joblists/shops.jsonl --layout lab=shuffle=1,labels       # any list; it plays the original too
python tools/emu/firstdiff.py build/y/jobs-... --states build/y/states --b lab=build/y/lab/lufia2.sfc             # why a job differs
python tools/emu/audit.py --inputs inputs/power_on.inp --moved build/x-lab
```

| Layout | Bytes that moved |
|---|---|
| `rot` | 783,394 |
| `shuf` | 1,917,003 |
| `lab` | 1,928,127 |
| `r256` | 704,148 |

`build.py` prints them. **The moved ROMs play like the original on everything tried, but for the differences explained below.**

| Played | Frames | Layouts | Result |
|---|---|---|---|
| `power_on.inp`, `menus_first_day.inp`, `save.inp`, `explore.inp`, `boot_page.inp` | 4,084, 6,436, 3,900, 6,991, 1,720 | all four | picture, commands to the sound CPU and its memory equal |
| `load.inp`, `tour.inp` (walks and fights with random keys) | 1,222, 13,174 | all four | the same |
| `menus.inp` | 6,258 | all four | picture equal up to frame 5,903; then Left is pressed on the line MUSIC, see below. On `rot` the game can **hang** there |
| about every tenth job of each list, 175 jobs, and all of `capsules.jsonl` | 240,000 together | `rot`, `shuf`, `lab` | the picture is equal in all but 4 on each: names of maps (2), the page CONFIG (1), a job that cannot run as written (1). Half are identical in every channel, the others differ in timing |
| all lists but `saved.jsonl`: 1,958 jobs, with the packed blocks left in place (944,000 bytes moved) | 1,767,100 | `lab` | 1,021 identical in every channel; in 891 more the picture is equal in every frame; 46 differ in the picture, by names of maps (29), the page CONFIG (2), jobs that could not run as they were (12, the capsule monsters among them, which have a level now) and timing (3) |
| `rooms.py`, 242 rooms | 1,772 each | `lab` | 126 `same`, 99 `timing`, 17 `DIFFERS`, all below |

`lab` is the strictest layout: it cuts at every label, not only where a routine or a typed table begins.

## Differences that are no fault of the build

| Where | What |
|---|---|
| start of the program and commands `$57`, `$5B` that come back to it, channel `ppu` only | 80:81A0 sends 512 bytes of the program itself to the palette, and these are others when the program has moved. The screen is black, and the palette is written before it is lit: `ppu` differs in the frames 2-33 (2-8 with a saved game) and in no later one of the inputs |
| page CONFIG of the menu, Left on the line MUSIC ([menu.md](menu.md)) | a fault of the original. 82:BF4F takes the fourth entry of a table of three (82:BF52), so the next instruction, `lda $14B3` at 82:BF58, is read as the address 82:B3AD. In the original that is by chance a routine, one that sorts the spells, and the list of items opens. In a moved ROM something else lies there: on `shuf`, `lab` and `r256` 77 frames differ and the list opens as well; on `rot` the game stops |
| the names of the maps `$D2-$D7`, `$D9`, `$EF` | they are packed wrongly in the ROM ([script.md](script.md)). One of the letters that come out is `$F2`; the font ends at `$88`, so 80:C7F8 takes its picture from behind the end of the bank, in work RAM. Where the font has moved it lies elsewhere |
| room `$F0`, channel `ppu` only | the last 8 bytes of its palette (9B:FF38, 208 bytes) lie behind the end of the bank, in work RAM (80:F338); no picture shows them |
| the sound CPU, one byte | samples are sent in pairs of bytes (80:9971). One of odd length takes the byte behind it along, and that is another one when another block lies there. The next sample is written over it (`command_31`, `command_54`) |
| the byte behind a map record | a record begins with its length, and `mvn` (83:B618) copies one byte more than that: the first one of the next record. It lies behind the tables in `mapRecord`, and nothing reads it. `audit.py` names it: `RAM 83:057D` |
| jobs `command_0B`, `command_0Eb` | they begin with a command that cannot stand first: `choose` without its `choice`, and a sign of a text, behind which the letters are taken for commands |
| rooms `$00`, `$26`, `$9E`, `$A7`, `$B6`, `$D9`, `$E8` in `rooms.py` | the place in the saved game is outside of the map. In the original too the pass over the tiles at 80:FB44 then runs on into the table of the figures (7F:E52F becomes `$B1` from `$91`), and the game takes scripts from bank `$B1` |
| `timing`; the start of `group_084`, `monster_023`, `monster_093` | the main processor takes some clocks more or less for the same instructions, as an indexed read over a page costs one more. A loop that waits then goes round once more or less, and the memory of the sound CPU is looked at another moment. A fight can begin a frame earlier: its first 19-27 pictures are then those of the next frame |
| rooms `$44` (all but `r256`), `$37` and `$DD` (`lab`) | the same: up to the difference both ROMs run the same instructions but for interrupts and waiting loops (`diverge.py`), and then the vertical blank comes before a read of the frame counter `$40` and not behind it (85:EC96), or the sound CPU is asked a round later |

`rotate=256` alone is no proof of timing: it moves fewer pieces. The letters of the names were equal there because the font had stayed in place.

## What the layouts do not move

| Place | Why |
|---|---|
| B9, BA, BC, BD, BE, C0, C1 | the packed blocks lie one behind the other through 41 banks. Those of a bank change places, but a block that goes on in the next bank stays; in these banks nothing else is left to move |
| 87:8000-8E:AFFF, 8F:8000-90:BFFF | the scripts and texts of the maps, in one piece through the banks; the code adds `$8000` to a distance as a number, so each begins at the start of a bank |
| 95:8000-F1EE | the scripts of the battle animations hold addresses of each other inside the commands, and these are not typed. Commands with an address: `$03` jump, `$04` call, `$06` jump on a condition, `$08 $09 $0A $0C $0D $0E` start of another script, `$0F` jump by a table, `$10-$13 $18-$1B` loops |

## What is not proved

- An address in code that did not run. `python tools/dis/shiftcheck.py coverage build/x-rot build/x-shuf build/x-lab` lists the typed addresses that
  no layout changed; numbers that look like addresses are in `shift-report.txt` of each layout under `raw`.
- The rooms were entered with a changed save at one place and played with random keys for 500 frames each. The story was not played through; the lists enter its battles, maps and commands one by one.
