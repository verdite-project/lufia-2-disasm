# The moved ROMs

What a moved ROM is, how it is checked and what a check is worth: `toolkit/docs/relocation.md`. This page has the state for this game.

```
python tools/build.py --build-dir build/x --moved rot=rotate shuf=shuffle=1 lab=shuffle=1,labels r256=rotate=256
python tools/emu/compare.py --a baserom.sfc --b build/x-lab/lufia2.sfc --inputs inputs/power_on.inp --channels video,apu,spc
python tools/game/saveslot.py example build/example.srm            # once; for load.inp, menus.inp and tour.inp: --sram build/example.srm
python tools/game/rooms.py build/x-lab                             # every room
python tools/emu/movedcheck.py build/y --list inputs/fights.jsonl --layout rot=rotate --layout shuf=shuffle=1 --layout lab=shuffle=1,labels
python tools/emu/audit.py --inputs inputs/power_on.inp --moved build/x-lab
```

| Layout | Bytes that moved |
|---|---|
| `rot` | 458,666 |
| `shuf` | 546,548 |
| `lab` | 944,118 |
| `r256` | 270,592 |

`build.py` prints them. **The moved ROMs play like the original on every input tried, but for the differences explained below.**

| Played | Frames | Layouts | Result |
|---|---|---|---|
| `power_on.inp`, `menus_first_day.inp`, `save.inp` | 4,084, 6,436, 3,900 | all four | picture, commands to the sound CPU and its memory equal |
| `load.inp`, `tour.inp` (walks and fights with random keys) | 1,222, 13,174 | all four | the same |
| `menus.inp` | 6,258 | all four | equal up to frame 5,903; then A is pressed on the line MUSIC, see below. On `rot` the game **hangs** there |
| `fights.jsonl`, six fights | 6,000 each | `rot`, `shuf`, `lab` | picture and commands equal in every frame, every value the sound CPU read as well; its memory at the end of 2-15 frames is another (`timing`). `movedcheck.py` says `NOT OK` for that, because no results are recorded for these jobs |
| `rooms.py`, 242 rooms | 1,772 each | `lab` | 138 `same`, 86 `timing`, 18 `DIFFERS`, all below |

`lab` is the strictest layout: it cuts at every label, not only where a routine or a typed table begins.

## Differences that are no fault of the build

| Where | What |
|---|---|
| start of the program, channel `ppu` only | 80:81A0 sends 512 bytes of the program itself to the palette, and these are others when the program has moved. The screen is black, and the palette is written before it is lit: `ppu` differs in the frames 2-33 (2-8 with a saved game) and in no later one of the inputs |
| page CONFIG of the menu, A on the line MUSIC | a fault of the original. 82:BF4F takes the fourth entry of a table of three (82:BF52), so the next instruction, `lda $14B3` at 82:BF58, is read as the address 82:B3AD. In the original that is by chance a routine, one that sorts the spells, and the list of items opens. In a moved ROM something else lies there: on `shuf`, `lab` and `r256` 77 frames differ and the list opens as well; on `rot` the game stops |
| the names of the maps `$D2-$D7`, `$D9`, `$EF` | they are packed wrongly in the ROM ([script.md](script.md)). One of the letters that come out is `$F2`; the font ends at `$88`, so 80:C7F8 takes its picture from behind the end of the bank, in work RAM. Where the font has moved it lies elsewhere |
| room `$F0`, channel `ppu` only | the last 8 bytes of its palette (9B:FF38, 208 bytes) lie behind the end of the bank, in work RAM (80:F338); no picture shows them |
| rooms `$00`, `$26`, `$9E`, `$A7`, `$B6`, `$D9`, `$E8` in `rooms.py` | the place in the saved game is outside of the map. In the original too the pass over the tiles at 80:FB44 then runs on into the table of the figures (7F:E52F becomes `$B1` from `$91`), and the game takes scripts from bank `$B1` |
| `timing` | the main processor takes some clocks more or less for the same instructions, as an indexed read over a page costs one more. A loop that waits then goes round once more or less, and the memory of the sound CPU is looked at another moment |
| rooms `$44` (all but `r256`), `$37` and `$DD` (`lab`) | the same: up to the difference both ROMs run the same instructions but for interrupts and waiting loops (`diverge.py`), and then the vertical blank comes before a read of the frame counter `$40` and not behind it (85:EC96), or the sound CPU is asked a round later |

`rotate=256` alone is no proof of timing: it moves fewer pieces. The letters of the names were equal there because the font had stayed in place.

## What the layouts do not move

| Place | Why |
|---|---|
| A7:8000-CF:E2FD | the packed blocks lie in one piece through 41 banks |
| 87:8000-8E:A89D, 8F:8000-90:BFFF | the same for the maps; the code adds `$8000` to a distance as a number, so each begins at the start of a bank |
| 95:8000-F1EE | the scripts of the battle animations hold addresses of each other inside the commands, and these are not typed. Commands with an address: `$03` jump, `$04` call, `$06` jump on a condition, `$08 $09 $0A $0C $0D $0E` start of another script, `$0F` jump by a table, `$10-$13 $18-$1B` loops |
| `--shift pad=16` | says `NOTHING MOVED`: the free ends of the banks hold a pattern, not one repeated byte |

## What is not proved

- An address in code that did not run. `python tools/dis/shiftcheck.py coverage build/x-rot build/x-shuf build/x-lab` lists the typed addresses that
  no layout changed; numbers that look like addresses are in `shift-report.txt` of each layout under `raw`.
- The rooms were entered with a changed save at one place and played with random keys for 500 frames each. The story, the shops and most fights did not run.
