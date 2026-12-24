# What lies where

The ROM has 80 banks of 32 KB, `$80-$CF`, each in the upper half of its bank. The program runs in the FastROM view (`$80` and up).

| Question | Command |
|---|---|
| How many bytes of a bank are code, pointers, rebuilt files, free, not decoded? | `python tools/game/banks.py` |
| The pieces of a bank, with their sizes | `python tools/game/banks.py 91` |
| Who reads a place? | `python tools/show.py 91:B8B5` |
| How much code is found, and is anything left that looks like code? | `python tools/dis/trace.py --check`, `python tools/dis/dispatch.py --untraced` |

The last column of the tables below names code that reads the data or, for data behind a table of addresses, that table; the command for it is
`show.py`. What the values mean stands on the pages the lines link to.

## Code: 80-86 and 8E

Bytes, from `python tools/game/banks.py`:

| Bank | Code | Pointers | Rebuilt by a codec | Free | Other data |
|---|---|---|---|---|---|
| 80 | 29,321 | 1,206 | 0 | 912 | 1,329 |
| 81 | 31,200 | 670 | 0 | 768 | 130 |
| 82 | 32,121 | 192 | 100 | 73 | 282 |
| 83 | 30,795 | 634 | 154 | 757 | 428 |
| 84 | 25,713 | 17 | 5,894 | 703 | 441 |
| 85 | 24,609 | 266 | 4,088 | 1,351 | 2,454 |
| 86 | 22,852 | 1,301 | 301 | 1,001 | 7,313 |
| 8E | 5,322 | 31 | 26,605 | 576 | 234 |
| whole ROM | 201,933 | 5,253 | 2,383,951 | 7,072 | 23,231 |

`dispatch.py` lists one jump with unknown targets: `82:D120`, where `tdc` leaves 0 on the stack as a number. The bytes
that `dispatch.py --untraced` still lists were read and are data. Every instruction that ran in the inputs of
[relocation.md](relocation.md) was in the code map (`audit.py`).

How the code finds its way where no plain call or jump leads:

| Place | What |
|---|---|
| 82:8028 | switch: A is a number, the table of words lies behind the `jsr`; the entry returns for the routine that contains the `jsr`. 20 tables |
| 81:8A95, 81:8B08 | commands of the battle animations: 81:8C5C, 256 words (99 of them the same endless loop at 81:8C5A). The script is at `[$C3]` in bank 95 |
| 81:92BE | command `$0B` of those: a second byte, 18 far addresses at 81:8E5C |
| 83:C864, 83:E119, 83:ED54-ED60 | commands of the scripts of the figures: 83:D467, 83:F2C8-F347 |
| 80:8878 | texts of the menus: 16 commands, 80:8E7C; Y the address, `$5F` the bank |
| 86:AEF6 | scenes: table 86:AF0A, a record for each: a routine for every frame, a byte, then (frames, routine) up to 0 (86:C1D2) |
| 86:B907 | routine of the next frame, `$122E` |
| `$0067-$006A` | `jsl` and `rts`, written by 80:80E1: what the NMI calls while `$6A` is not 0. `$006C-$006F` is the same for a second one, which nothing found sets |
| `$057D-$0580` | `mvn` and `rts`; the banks are filled in before each call |

The ends of these banks were never written: they hold the bits of an erased chip (`filler` lines in `db/seeds.txt`). In front of that
stands a rest of another version of the program at `83:FD0B` and `85:FAB6`: it decodes as code, but its calls go into the middle of
instructions of this ROM. A few routines are reached by nothing (`db/seeds.txt`, "Code that nothing reaches").

Data between and behind the code of these banks:

| Range | What | Read by |
|---|---|---|
| 80:84ED-862C | sine table, the cosine `$40` bytes later | 83:E39E, 84:8C91 |
| 82:827E | corners and edges of windows | 82:81E6 |
| 83:F388 | 30 far addresses of tiles, four bytes each | 83:ECA7 |
| 84:8F10-9B3D | 168 addresses, and the IP skills of the items behind them ([stats](formats/stats.md)) | 81:F463, 82:FF15 |
| 83:9F3F-9FA8 | the Ancient Cave: what differs between its three kinds of floor, with addresses of sheets (bank A1) and of palettes (bank 9B) | 83:9EA2 |
| 84:B603-B826, D8ED-DA9A, F19D-F389 | tables of three of the games for coins | 84:B2C3, 84:D11E, 84:F178 |
| 84:F922-FD40 | texts of the casino ([text](formats/text.md)) | 84:AEEC, 84:C580 |
| 85:8000-8850 | texts ([text](formats/text.md)) and the numbers and pointers between them | 80:8878, called from 80:D623, 85:919C |
| 85:9E05 | 16 addresses of routines, one less each, for an `rts` | 85:8F30 |
| 85:9E7F-A5FF | tables for HDMA and of the battle | 81:E2A2, 80:A4F5 |
| 85:EFE1-F2D6 | messages of the fights | 81:DDE7 |
| 85:F2D7-FAB8 | names of 138 attacks behind their addresses; 37 bytes are copied whatever the length | 85:954D |
| 86:D3B7-DBB8, DBB9 | 1/n, and a table of tangents | 86:AC40, 86:CA40 |
| 86:DC59-E0B8 | 20 lists of five addresses of steps for scenes | 86:9470, called from 86:9FBA |
| 86:EBA7-F1C2 | pictures of a figure of the scenes: records, steps, tiles | 86:E0C2, 86:E18F |
| 8E:C37D-D8BA | texts of the menus, places to go to, names of the capsule monsters | 80:8878, 82:9457, 82:C2EA |
| 8E:D8BB-E5D6 | places, tiles and animations of the menus | 82:9691, 82:93FD, 86:8521 |
| 8E:EA00-FD2D | dictionary of the dialogues and the descriptions, words counted from its start | 80:9E70, 80:C70F, 85:C549 |

## Data

| Bank | What | Read by |
|---|---|---|
| 87-8D, 8E up to A89D | the maps: at 87:8010 eight bytes for each, two distances from 87:8000 and two bytes; then names and scripts, one behind the other through all eight banks ([script](script.md)) | 83:B5B0, 80:BEAF, 80:C89E |
| 8F, 90 up to BFFF | one block for each room, a distance of three bytes from 8F:8000 | 80:E86A |
| 90:C000-FD36 | program of the sound CPU ([sound](formats/sound.md)) | 80:9383 |
| 91:8000-9AFE | two sets of scripts of figures, words counted from 91:8000 and 91:8EC7 | 83:D3FF, 83:E001 |
| 91:9AFF-A1D3 | the credits ([text](formats/text.md)) | 8E:B448 |
| 91:A1D4-A806 | 64 scripts of figures | 83:D420 |
| 91:A807 to 94:F13D, between the tables of the next line | one block for each of the 242 rooms, the largest first; it is copied to 7E:F000. Their addresses are at CF:FCBC | 83:B601, 86:9F44 |
| A1:8B80-A0F1 | 18 blocks; a byte for each room (CF:FBA6) names one, the addresses are at CF:FC98 | 80:EFD3 |
| 91:B8B5 | words for each room, counted from there | 80:E85D, 8E:B817 |
| 93:D59B-D786, 94:C998, D95C-DE00, EEA0-EEF1, F13D-FFFF | small tables between those blocks; EEA0, F13D and 91:FFDC are what the chests of the Ancient Cave can hold | 83:962C, 8E:B7F3, 83:9A42, 83:91CD, 83:915F, 83:91B8 |
| 95:8000-F1EE | scripts of the battle animations: 256 addresses, 0 for a number without one, 25 more for digits and words, then the commands ([animations](formats/animations.md)) | 81:899A, 81:9F47 |
| 95:F1EF-FA5A | scripts of the IP skills ([stats](formats/stats.md)) | 81:F46D |
| 95:FA5B-FF15 | spells and their scripts | 81:F450 |
| 95:FF16-FFFF | records of four bytes; 19 bytes | 82:C55A, 81:C47D |
| 96:8000-85BF | palettes, 32 bytes each | 81:9137 |
| 96:85C0-CF68 | the enemies | 81:FB27 |
| 96:CF69-FADC | the items ([packing](formats/packing.md), [stats](formats/stats.md)) | 81:F291 |
| 96:FADD-FFFF | scripts that those of the enemies and items call; 20 bytes for the enemies of a fight | 85:BDA2, 81:93B8 |
| 97:8000-B125 | 730 descriptions, packed with two dictionaries | 85:C508 |
| 97:B126-B62B, CA1D-DCB7 | tables of the fights and menus, among them palettes; 97:CA64 the picture of each enemy | 85:DB44, 81:FB98 |
| 97:B62C-CA1C | heroes, and the groups of enemies: of each map, of the world map, of the story ([stats](formats/stats.md)) | 81:F8B2, 81:837D, 81:82C6 |
| 97:DCB8-FC3F | capsule monsters, shops, skills of the capsule monsters | 82:C3A2, 82:E72E, 81:F478 |
| 97:FD40-FFFF | small tables | 81:B9D5, 82:FB59, 81:930E |
| 98, 99 up to DE6B | 57 samples ([sound](formats/sound.md)) | 80:9383 |
| 99:DE6C-FA6B, 9C:B400-E7FF, 9D:E000-F7FF, 9E:8000-AFFF, 9F:9500-A8FF | pictures of the seven heroes for menus and fights; the addresses are at 8E:E5C2 | 81:BB9E, 86:8F90 |
| 9A:8000-F96F, 9B:8000-BC07, 9E:B000-C7E7, A1:A8F2, A6:B200-BFFF | pictures of three scenes with a fight (86:CE38), palettes | 86:CDA5, 86:CE09 |
| 9A:F970-FF6F | letters of 8 x 16 dots ([text](formats/text.md)) | 80:C7F8, 81:EB48 |
| 9B:BC08-FFFF | 87 palettes of the places behind a fight, the last for the Ancient Cave, `$B0-$E0` bytes; the number is a byte for each room (CF:FA08), the addresses are at CF:FAFA | 80:F2D2 |
| 9C:8000-B3FF, A0:BC00-C7FF, A1:A0F2-A8F1, A5:9200-96FF, A6:E120-E31F | tiles of the figures of the scenes (86:F089) | 86:E186 |
| 9C:E800-FFFF, 9D:8000-DFFF | the party: four sheets of `$600` bytes for each of five figures, and the pictures are numbered through all four | 83:AB04, 86:9036 |
| 9E:C7E8-DDCB | names of 467 items | 81:F2C2 |
| 9E:DDCC-F37A | dictionary of the descriptions | 85:C589 |
| 9F:8000-84FF | palettes of the menus, more than half of them read by nothing ([colours](formats/colours.md)) | 86:90E9 |
| 9F:8500-94FF | font, 16 bytes for each character | 81:E8FB, 83:B015 |
| 99:FA6C, 9A:FF70, 9E:F37B, 9F:A900 to A6 | tiles of all other figures, `$80-$C00` bytes a sheet; the records are at CF:F1F6 | 83:AAE5, 83:ECA7 |
| A5:D700-DEFF, A6:BF00-C01F, A6:FA8D-FFFF | tiles, palettes and tables for fights and menus | 81:D3DE, 82:C875 |
| A5:DF00-E2FB, A6:F420-F60C | names of 78 attacks of the capsule monsters; how these grow | 82:C3B8, 82:D348 |
| A7-CF:E2FD | archive of 680 packed blocks ([packing](formats/packing.md)) | 80:8E9D |
| CF:E2FE-EFFF | nothing found refers to it | |
| CF:F000-F6B4 | 251 words, one for each look, to 243 records of five bytes: size and kind, palette, far address of the tiles | 83:A9F5 |
| CF:F6B5-FFFF | tables with a byte or a word for each room, the addresses of the blocks of the rooms, and what the places behind a fight need | 80:EB4B, 80:F217, 80:EFC8, 83:B601 |

## What the game gets wrong

Found while the moved ROMs were compared; none of it is changed here.

| Place | What |
|---|---|
| 80:81A0 | At the start DMA channel 2 fills the palette from a source that counts on: 512 bytes of the program from 80:8211. The screen is black, and the palette is written again before it is shown |
| 80:C33C | With `$125D` not 0 the branch goes to 80:C431 with an 8-bit accumulator, where the code is written for 16 bits. The next instruction becomes another one, `sbc $059E8D,x`; its result is not used |
| 82:BF4F | Page CONFIG, Left on the line MUSIC: the table at 82:BF52 has three entries and the fourth is asked for. The instruction behind it, read as an address, gives 82:B3AD, which sorts spells; here it sorts the start of the record of the last hero (level 30 becomes 0, [menu.md](menu.md)), and the list of the bag is drawn. In a changed ROM where another thing lies at 82:B3AD the game can stop |
| 86:EEB9, 86:EED5 | Two animations count one step more than they hold |
| 80:F338 | 208 or 224 bytes are copied from a palette of any length, so a short one takes the start of the next. The last begins at 9B:FF38: its last 8 bytes come from behind the end of the bank, work RAM. No picture shows them |
