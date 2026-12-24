# Event scripts

Everything that happens on a map outside of the fights is told by scripts: who stands where, what they say, doors, chests, scenes, songs. Bank `$80`
has the interpreter (`80:9C72-CBAE`, modules `script` and `text`), banks `$87` to `$8E` have the scripts with the dialogues inside. The commands:
[script-commands.md](script-commands.md). The texts, letters and windows: [formats/text.md](formats/text.md).

```
python tools/formats/script/cli.py extract               ROM -> assets/script/
python tools/formats/script/cli.py verify                both ways, and the comparison with the ROM
python tools/formats/script/cli.py stats                 how many maps, commands, texts; which commands are never used
python tools/formats/script/cli.py uses shop give_item   where commands stand
python tools/formats/script/cli.py handlers              the table of the commands against the code of their handlers
python tools/formats/script/scripttest.py errors         wrong files and the messages for them
python tools/formats/script/scripttest.py play           a longer dialogue and a new command in the first scene, played beside the original
python tools/formats/script/scripttest.py edge           the end of a bank at four places inside of a scene, played beside the original
python tools/build.py --build-dir build/x --mod --assets DIR          a ROM from changed files
```

There are 242 maps. Their tables have 1,345 rows: 1,322 scripts and 23 lists of locked doors. With the 242 enter scripts that makes 28,736 commands and 5,452 texts. 157 of the 205 commands are used.

## The files

| In `assets/script/` | |
|---|---|
| `maps/XX.txt` | the scripts of map `$XX`: the tables, the scripts, and behind `section enter` the enter script |
| `names.txt` | the names of the maps |
| `travellers.txt` | the 64 persons that go from map to map: number, figure, map, place |
| `dictionary.txt` | the 640 words that texts are packed with |
| `*_room.bin` | what stands behind the scripts and behind the dictionary. Nothing reads it; longer scripts take its place |

A script file looks like this:

```
table person
    $50  person_50

person_50:
    goto_if $12, again
    say_by $50
    "First line,"
    "second line."
    wait
    set $12
    end

again:
    say
    "The next time."
    end
```

A command stands with its values on a line. Behind a command that opens a text (`say`, `say_by`, `choice`, the names of the heroes ...) follow strings, one for
each line of the window, up to `wait`, `choose` or `end`; behind `wait` and `choose` commands follow again.
A label belongs to its file; a line that begins with `#` is a comment. `{hero}`, `{pause 20}`, `{voice 3}` and `{glyph $05}` can stand inside a string. The text is packed
by the rule of the original, so an unchanged file gives the bytes of the ROM.

## The interpreter

`Script_RunFrame` (`80:9C72`) is called once in a frame. If bit 7 of `scriptState` (`7E:099B`) is set, `Script_Main` goes on at `scriptPos`
(`7E:09B7`, three bytes). There is one script at a time, without a stack: no command calls another script. The only things that come back are a word of the
dictionary (`wordReturn`, `7E:1252`) and a copy inside a text (`copyReturn`, `7E:1257`).

- **The loop**, `80:9D00`: `Y` is the place, `DB` its bank. The place goes into `scriptPos`, then the byte is taken as a number of
  `ScriptCommandTable` (`80:CA14`, 205 words). A handler reads its values with `Script_NextByte` and `Script_NextWord` and jumps back to the loop.
- **Waiting**: a handler that jumps to `80:9DB0` leaves for the frame. In the next frame the same command runs again, with the same values, until it
  finds what it waits for. A command that only takes a frame stores the place behind itself first.
- **In a text** (bit 0 of `scriptState`) bytes from `$10` on are letters or words of the dictionary, and `$00` to `$0F` mean what a text needs. `end`, `wait` and
  `choose` close the text; behind the last two, commands follow again.
- **`end`** lets all persons move again and sets `scriptState` to 0.

**The picture** can shake, get dark, white or coloured while the script goes on: the commands set bits of `effectFlags` (`7E:1261`), and `Picture_RunEffects` (`84:8000`), which `Script_RunFrame` calls,
makes one step in every frame and clears a bit when its effect is over. Bit 0 darker, 1 brighter, 2 shaking, 4 back from white, 5 to white, 7 the fixed colour; bit 0 of the second byte the colours of the thunder.
Darker and brighter go by `fadeAmount` every `fadeFrames` frames, white by 32 steps.

| Cell | | |
|---|---|---|
| `7E:099B` | `scriptState` | bit 0 in a text, 1 waits for a button, 3 waits for the button that closes the last window, 4 name of the hero, 5 waits for time, 7 runs |
| `7E:099C` | `textState` | bit 0 window open, 1 lines to choose from, 2 the text is a choice, 3 pause, 4 line not sent yet, 5 window with a time, 6 enter script, 7 the next text needs no button |
| `7E:099E` | `eventBase`, `eventBank` | where the scripts of the map begin; every label counts from here |
| `7E:09B7` | `scriptPos` | the command that runs, or runs again |
| `7E:077E` | `flags` | 256 flags of the story, bit n % 8 of byte n / 8 |
| `7E:079E` | `eventVariables` | variables of one byte |
| `7E:05FA` | `personNumber` ... | 40 slots of persons: number, flags, look, heading, facing, x, y |
| `7E:0A8A` | `gold` | three bytes |

Persons have numbers: 0 to 6 the heroes, 7 the capsule monster, `$10` to `$4F` the travelling persons, from `$50` on those of the map. Flag `$FF` is the answer of
`if_coins`, `if_door` and `if_dragon_eggs`; a `test flag $FF` stands behind them.

## Which script runs when

The scripts of a map begin with the letters `PH` and six words, the places of six tables. A table has rows of three bytes, number and place of the script, up to `$FF`.

| Table | Numbers | Runs |
|---|---|---|
| `ready` | 0 | every time the map is there (`80:BE4D`), up to the first command that leaves for the frame |
| | 1, 2 | the same at two other moments (`80:BE75`, `80:BE61`) |
| | 3 | no script but the list of the locked doors, door and item that opens it (`8E:B63B`) |
| `story` | the number that `go_story` gives | when the party comes to the map in that way |
| `person` | number of the person | when the party speaks to it, and for some at a touch |
| `zone` | number of an area | when the party steps into the area |
| `table5`, `table6` | | empty on all maps; nothing reads them |

The **enter script** runs once while the map is loaded, before its picture is there (`80:BEAF`). It places the persons. After its first command that waits it is given up,
so nothing in it can wait or say anything; the codec refuses that.

Doors, water, switches, blocks and enemies of the dungeons that follow the party's steps are not told here: `80:CBAE` runs another byte code in every
frame (table `80:E5A4`, data by `8F:8000` + 3 * map).

## The file in the ROM

`87:8000` to `8E:A89E` is one file. Offsets count from `87:8000` and go over the ends of the banks.

| Offset | |
|---|---|
| 0 | `MH`, 3, word: offset of the travelling persons |
| `$10` | 256 records of 8 bytes: scripts of the map (offset & `$7FFF`, bank - `$87`), enter script (the same), name (offset) |
| `$810` | the names, each up to a 0; a copy in them counts from the start of the file |
| `$114E` | the enter scripts, one behind the other |
| `$2E4E` | the travelling persons, 64 of 4 bytes |
| `$2F4E` | the scripts of the maps, one behind the other |

Records from 242 on name the end of the file and an empty script.

### Longer and shorter scripts

Everything behind a change moves inside of the file; no address outside of it changes. The scripts can grow by the room up to `8E:B000`, where code begins
(1,890 bytes), and by what shorter texts give free. The build says how many bytes are missing.

The interpreter goes on in the next bank when a script reaches the end of one, but it has limits, which the original never breaks. The
codec moves a map up by some bytes when it would break one of them, and names the map when there is no place for it:

| Limit | Why |
|---|---|
| the 14 bytes at the start of a map do not lie over an edge | `80:C12E` adds the bank twice |
| no jump from behind an edge to a place in front of it | `80:A3C6` writes the bank down but reads on in the other one |
| `walk` and `wait_path` do not end with the last byte of a bank | they step back one byte less than they took (`80:A80F`, `80:AFE7`) |
| a map has at most 32 KB | it could lie over two edges |

## Faults of the original

- `80:C9C0` gives a copy in a name 12 bits for its place. The names of the maps `$D2` to `$D7`, `$D9` and `$EF` were packed with copies from further behind and show
  other letters. In `names.txt` they have a `~`; without it the name is packed right.
- `give` and `act` do not look whether the person was found, and take the last slot.
- `80:C825` pushes the flags and takes them back into `DB`. The callers set `DB` anew.
- Commands `$02`, `$11`, `$5C` and `$5D` are a `brk`.
