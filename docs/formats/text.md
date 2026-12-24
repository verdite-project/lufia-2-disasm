# Texts, letters and windows

The game has four ways to write. The dialogues in the scripts are packed and drawn letter by letter into a window (`80:9D00`, modules `script` and `text`);
everything in menus, shops, casino and fights is printed as tiles by a second interpreter (`80:8878`); descriptions are packed in a third way (`85:C4F1`);
the credits have a small one of their own (`8E:B41C`).

```
python tools/formats/text/cli.py extract        ROM -> assets/text/            the texts outside of the scripts
python tools/formats/text/cli.py verify         both ways, and the comparison with the ROM
python tools/formats/text/cli.py errors         what is refused; every command of the menu texts written and read again
python tools/formats/text/texttest.py play      a changed name, description and menu word in the running game
python tools/formats/font/cli.py verify         the fonts and the tiles of windows, assets/font/*.png
```

## Where the texts stand

| ROM | What | Reader | File in `assets/` |
|---|---|---|---|
| `87:8000-8E:A89E` | dialogues, names of the maps | `80:9D00`, `80:C825` | `script/maps/*.txt`, `script/names.txt` |
| `8E:EA00-8E:FD2E` | 640 words of the dialogues, shared with the descriptions | `80:9E45`, `85:C549` | `script/dictionary.txt` |
| `84:F922-84:FD41` | casino | `80:8878` | `text/casino.txt` |
| `85:8000-85:8045` | what a chest, a door, an item that was used and the Ancient Cave show; an empty line | `80:C8D5`, `80:8878` | `text/found.txt` |
| `85:8523-85:8850` | messages for the makers of the game | `80:8878` | `text/debug.txt` |
| `85:EFE1-85:F2D7` | messages of the fights | `80:8878` by `81:DDE7`; `81:D1C1` | `text/battle.txt` |
| `85:F2D7-85:FAB6` | names of 138 attacks of enemies, behind a table of addresses | `85:954D` | `text/attacks.txt` |
| `8E:C37D-8E:CB9F`, `8E:CBE6-8E:D06E`, `8E:D1E9-8E:D558`, `8E:D57C-8E:D8BB` | status, menus, shops, page to save | `80:8878` | `text/menu*.txt` |
| `8E:D06E-8E:D1E9` | 28 places to go to, behind a table of addresses: flag, word, name | `82:9449` | `text/places.txt` |
| `8E:D558-8E:D57C` | first names of the seven capsule monsters, 5 letters each | `82:C2EA` | `text/capsules.txt` |
| `91:9AFF-91:A1D4` | credits | `8E:B41C` | `text/credits.txt` |
| `97:8000-97:B0A1` | 730 descriptions | `85:C4F1` | `text/descriptions.txt` |
| `9E:C7E8-9E:DDCC` | names of 467 items, 12 letters each | `81:F2A9` | `text/items.txt` |
| `9E:DDCC-9E:F37B` | 624 words of the descriptions | `85:C589` | `text/words.txt` |
| `A5:DF00-A5:E2FC` | names of 78 attacks of the capsule monsters | `82:C3B1` | `text/capsule_attacks.txt` |

The names of the enemies, spells, IP skills and capsule monsters stand inside of their records: enemies from `96:85C0`, spells from `95:FA5B`, IP skills from `84:8F10`,
capsule monsters from `97:DCB8`. The names of the heroes stand with the values they begin with, from `85:B2A1` on. The rows of letters at `8E:CB9F` are those of the page
where a name is entered. The large letters of two scenes are in the scripts (`big_text`, `tall_text`).

## The dialogues

| Code | In a script file | |
|---|---|---|
| `$00` | `end` | the window waits for a button, closes, the script ends |
| `$01` | `wait` | waits for a button; commands follow |
| `$03` | new line of the file | next line |
| `$04 n` | `{voice n}`, `{pause n}` | below `$80` the sound of the letters, `$45` + n; from `$80` on a pause of 10 * (n - `$80`) frames; `{pause 25}` is the longest, as the product has 8 bits |
| `$05 n`, `$06 n` | (packing) | word n, 256 + n of the dictionary |
| `$07 n` | `{glyph n}` | glyph `$300` + n |
| `$08` | `say` | |
| `$09` | `{hero}` | the name of the first hero, `7E:0BAD` |
| `$0A w` | (packing) | copy: bits 0-11 the distance, bits 12-15 the number of letters less 2. The letters begin at the place of the `$0A` + 1 - distance |
| `$0B` | `choose` | end of a text with a choice |
| `$0C`-`$0F` | (packing) | `?`, `!`, `,`, `.` and next line |
| `$10` | `{code $10}` | blank |
| `$20`-`$7F` | the letter | ASCII, but for `$2B` —, `$5C` ¥, `$7B` “, `$7C` ¦, `$7D` ” |
| `$80`-`$FF` | (packing) | word 512 + code - `$80` |

The only thing that a text can put in is the name of the first hero; numbers stand in it as letters.

**Packing.** From left to right the longest word of the dictionary that fits, also one with a space in it, and the pairs `$0C` to `$0F`; where none fits, a copy of 4 to 17 letters that stand
up to 4,095 bytes further in front, the nearest one; else the letter. This rule gives the bytes of all 5,452 texts. A copy holds letters only, no codes. A word of the dictionary ends with 0.

**The dictionary**, `Text_Dictionary`: 640 words, the places of the words from the start of the table, then the words.

**The window** (`80:C23D`). `Text_Measure` (`80:C652`) reads the text up to its end first: the window is as wide as the longest line. `80:C305` draws the frame below or above the speaker, by the
side the speaker looks to, with a tail that points there. If `windowPlace` is set, the window stands there instead. `Text_DrawLetter` (`80:C7C2`) draws a letter into the buffer at `7E:D000`; it goes to the
picture memory in the next vertical blank. `textSpeed` (`7E:0B52`) is the number of frames between two letters.

**The font**, `Text_Font`, `9A:F970`: 96 letters, codes `$20` to `$7F`, 8 x 16 dots, one bit for a dot, 16 bytes each. All letters are 8 dots wide. The second plane of a letter is empty or
full, by `textColour`. The fights take their letters for some windows from the same font (`81:EB48`, `81:EB77`).

**The names of the maps** have letters and copies only. Here a copy counts from the start of the file at `87:8000` and not back from its place.

## Texts of the menus

`80:8878` prints the text at `$5F`:`Y` to the place `X` of a map of tiles in bank `$7E`. Bytes from `$10` on are the number of a tile, `$20` to `$7E` being ASCII; from `$CD` on they are pairs of tiles
(`80:8E16`, `80:8E49`). Below `$10` stand commands (`80:8E7C`):

| Code | In a text file | |
|---|---|---|
| `$00` | `{end}` | end of the text |
| `$01` | `{number $0A8A bytes 3 digit 1}` | the number in work RAM at `$0A8A`, 1 to 3 bytes long, as eight digits, printed from digit 1 on (0 is the first). Leading zeros are blanks, unless `zeros` stands behind it; `signed`, `bcd` (the bytes are the digits), `left` (without the blanks in front) |
| | `{number [$002A]+$29 bytes 2 digit 5}` | the cell is `$29` behind the address that stands in `$002A` |
| `$02` | `{text T8E_C8FA}` | another text, then this one goes on. `{text [$1541]}`: its address stands in a cell; `{text $7E:0B77}`, `{text far [$0008]}`: in any bank |
| | `{member $0A7F}`, `{item $09CF}`, `{spell $09CF}` | name of a hero, of an item with the sign of its kind, of a spell, by the number in the cell; also `[$002A]+$0066` |
| `$03` | `{if $1502 = 1 goto T8E_C8FA}` | goes on at another text. `=`, `>=`, `<`, `&` (has one of the bits); `if.w` compares words; the right side is a number, `at $1504` a cell, or both sides are `[$002A]+$0029`. `{goto T8E_C8FA}` |
| `$04` | `{tile $D5}` | a tile, also one below `$10` |
| `$05`, `$06` | `{mark}`, `{from_mark +64}` | remember the place; go to a place that far behind it (64 for a line, 2 for a letter) |
| `$07`, `$08` | `{keep_colour}`, `{old_colour}` | |
| `$09` | `{style $3D}` | the whole upper byte of the tiles |
| `$0A` | `{line}` | next line below the start of this one |
| `$0B` | `{at 17,3}`, `{place $3800}` | go to column, row of the map at `7E:3000`; or to any place |
| `$0C`-`$0E` | `{colour 7}`, `{colour table $1234 of $0567}`, `{colour of $1525}` | palette 0 to 7; from a table by the number in a cell; from a cell |
| `$0F` | `{nothing}` | |

Any other byte is `{$E0}`. Strings that follow each other are one text; a new line in the file means nothing.

**Every label stays where it is**, since code and other texts name these texts by their address. The file says how much room a text has. A shorter one is filled up; a longer one is refused with the number of bytes.
`{end}` and the texts that follow count as well: a text that is not needed can be cut to `{end}`, and a `{goto}` can lead into its room.

## The other files

- **`N: "text"`** in `descriptions.txt`, `words.txt`, `attacks.txt`, `capsule_attacks.txt`, `places.txt`: one line for each text, in the order they stand in the ROM, with all numbers that have it (`5 9 12: "..."`). They can become longer:
  the tables in front are made anew, and what follows moves. The descriptions have 133 bytes of room and keep the size of their range.
- **Numbers of the descriptions**: items from 0, spells from `$200`. The IP skills have `$300` + n in `7E:0A11`, which is entry `$230` + n. The window shows lines of about 28 letters; `{line}` begins a new one.
- **Packing of the descriptions**: `$80` to `$FF` word 0 to 127 of `words.txt`; `$05` to `$09` and a byte n word 128 + 255 * (code - 5) + n; `$10` to `$1F` and a byte n word 255 * (code - `$10`) + n of the dialogues'
  dictionary; `$0A` next line; `$20` to `$7F` a letter. Always the longest word; those of the dialogues with a space in them are left out. When `script/dictionary.txt` is changed the
  descriptions are packed with the new words.
- **`items.txt`**: 12 letters for each name; the sign in front of it comes from the record of the item.
- **`credits.txt`**: `centre "text"`, `left "text"`, `rows n` (empty rows), `picture $0000` (its first tile), `fade`, `end`.
- **`font.png`**: 16 letters in a row, from `$20` on, two colours.

## Letters as pictures

Codec `tools/formats/font/`, files `assets/font/`. 16 letters or tiles stand in a row; the size of a picture is fixed. Index 0 is not drawn; the colours of the PNG are not read, only the indices.

| File | Range | Dots | Sent by |
|---|---|---|---|
| `font.png` | 9A:F970 +$600 | 96 letters of 8 x 16, 2 colours | dialogues: `Text_DrawLetter` 80:C7C2 |
| `small.png` | 9F:8500 +$1000 | 256 tiles of 8 x 8, 4 colours | fights: `Battle_SetupScreen` 81:867F; `Font_MixTile` 81:E8EE puts a letter over a tile of the window frame |
| `tall.png` | 9F:BA80 +$1000 | 256 tiles of 8 x 8, 4 colours | large letters of two scenes: 84:82E7 |
| `window.png` | A5:E2FC +$300 | 48 tiles, 4 colours | frame of the text window on maps: `Tiles_LoadWindows` 83:B007 |
| `bars.png` | 96:FF3C +$B0 | 11 tiles, 4 colours | windows and bars of the fights: `Battle_SetupScreen` 81:86A5 |

The picture of look $48 (9A:FF70) stands behind the last letter and is with the [sprites](sprites.md).
`python tools/game/pictureproof.py play` shows changed tiles of `small.png`, `window.png` and `bars.png` in the game; `tall.png` has not been tried.
