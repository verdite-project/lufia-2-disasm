# The packing and the archive

Banks `$A7-$CF` are one archive of 680 packed blocks: songs, maps, tiles, pictures, tile maps. The game has one unpacker, `Packing_Unpack`
(`80:8E9D`), and gives it the number of a block. The records of the items (last section) are thinned out in another way.

```
python tools/formats/packing.py verify            unpack and pack all blocks, compare with the ROM
python tools/formats/packing.py list [NUMBER]     number, address, packed and unpacked size, class
python tools/formats/packing.py unpack NUMBER FILE
python tools/formats/packing_emu.py all           the game's own unpacker on all blocks, compared with this one
python tools/formats/packing_emu.py play          the same for the blocks that a recorded play loads
```

## The archive

- `A7:8000` (`Packed_Directory`): 681 entries of three bytes, the distance of each block from `A7:8000`. The last entry is the end of the
  last block, `CF:E2FE`. A distance counts banks of 32 KB: bank = `$A7` + distance / `$8000`, address = `$8000` + the rest.
- Blocks follow each other without a gap, also over the end of a bank: 40 blocks lie in two banks. Every byte can be the last of its bank.
- 1,334,019 bytes packed, 3,650,184 unpacked. A block has 32 to 33,659 bytes unpacked.
- Blocks 12, 14, 48 and 49 are the same.
- Nothing found refers to the bytes `CF:E2FE-CF:EFFF` behind the archive.

## The packing

A block begins with a word, the number of unpacked bytes. Then:

| Bytes | |
|---|---|
| flags | eight flags, bit 7 first, for the next eight items that begin with a byte from `$80` on. When they are used up the next flag byte follows, also when only bytes below `$80` are left |
| `0xxxxxxx` | the byte itself; takes no flag |
| `1xxxxxxx`, flag 0 | the byte itself |
| `1ddddddd ddddnnnn`, flag 1, `nnnn` not 0 | copy `nnnn` + 2 bytes (3-17) from `$1000 - d` bytes back (1-`$800`) |
| `1ddddddd dddd0000 ddnnnnnn`, flag 1 | copy `nnnnnn` + 3 bytes (3-66) from `$4000 - d` bytes back (1-`$2000`) |

A copy goes upwards byte by byte, so it may reach into what it writes. In the long form the two bits `dd` of the third byte are the lowest
of the distance. The block ends when the number of bytes is reached exactly; a copy that runs past it would never end.

### How the original packs

`pack()` gives the bytes of the ROM for all 680 blocks by these rules:

- At every place take the longest copy, of several the nearest. No looking ahead.
- A copy has 3 to 66 bytes and reaches back at most `$1FFF`, one less than the format allows. The short form serves up to 17 bytes and up to
  `$7FF`, again one less than it could.
- Behind the end of the data the packer compared with zeros and cut the length afterwards. This decides which of several copies the last is.

`pack_tight()` finds the shortest form. Over all blocks it needs 38,120 bytes less (`verify --tight`). Only changed games use it.

## What the blocks are

`packing.py list` prints the class of each block; `CLASSES` in `tools/formats/packing.py` has the ranges. The numbers come from the code
that loads the blocks:

| Blocks | What | Loaded by |
|---|---|---|
| 0-62 | songs, with the mark `S2` at offset 2; their files are those of the sound, `assets/sound/songs/` ([sound.md](sound.md)) | `80:941A`, number = song, to `7E:2020` and from there to the sound CPU |
| 63 | the first screens after power on: distances, tile maps, colours, tiles | `80:91DF` to `7E:4000` |
| 64 | 2 bpp letters of the credits | `8E:B2EE` to `7E:4000` |
| 65-304 | map data | `80:EAE7`, `$3F` + map number (2-241), to `7F:0000` |
| 305-331 | metatiles | `80:EC98`, `$130` + `CF:F72E[map]`, to `7F`, behind the map |
| 332-351 | 4 bpp tiles of maps | `80:EF8E`, `$14B` + `CF:F81E[map]`, to VRAM `$4000` |
| 352-354 | animated tiles of maps | `80:EF8E`, `$15F` + bits 4-7 of the first byte of a pair, to `7E:C000` |
| 355-356 | a further layer, as map data | `80:EAE7`, `$162` + bits 0-3 of the first byte |
| 357-358 | 2 bpp tiles for it | `80:EF8E`, `$164` + bits 4-7 of the second byte, to VRAM `$1000` |
| 359-360 | metatiles for it | `80:EC98`, `$166` + bits 0-3 of the second byte |
| 361-363 | map data that a floor is put together from | `83:9666`; `83:9F59` has the three numbers, `83:9F49` and `83:9F5F` those of the metatiles and tiles for it |
| 364-376 | 4 bpp tiles of the backgrounds of fights | `81:B9C7`, `$16C` + second byte of the entry in `97:FD40`, to `7E:C000` |
| 377-396 | tile maps for them, 32 x 32 | `81:B9C7`, `$179` + first byte, to `7E:2000` |
| 397, 398 | 4 bpp letters, digits and frames of the fight | `81:E872`, `81:E877` to `7E:A000` |
| 399 | 4 bpp icons of the commands of the fight | `81:C739` to `7E:DF00` |
| 400 | 4 bpp balloons and signs over the fighters | `81:851E` to `7E:8800` |
| 403 | 64 x 64 bytes: a number for each part of the world map; it chooses the enemies | `86:CCFC` to `7F:E000` |
| 404-438 | capsule monsters from behind | `81:BC55`, `$194` + `$154D`, to `7E:DF00`; `82:CFB0`, to `7E:4000` |
| 439-572 | enemies | `85:EB91`, `$1B7` + `$1303,x`, to `7E:DF00` |
| 575 | 256 bytes, probably a part of a tile map | `81:E792` to `7E:3000` |
| 401, 576-640 | effects of the fight: 4 bpp tiles and 32 x 32 tile maps | commands `81:958F`, `81:9664`, `81:99D0`, `81:9A12` of the fight's scripts, through the 64 words at `85:EF53` |
| 586, 588, 592, 595 | the same tiles outside of a fight | `83:E487`, four words at `83:F400`; `82:D55B`, 586 |
| 641-650 | title and menus: 641, 642 and 643-645 4 bpp tiles, 646-648 tile maps, 649 and 650 2 bpp tiles | `86:8EB0`, `86:8EF1`, `86:8F1B`, `86:8F45`, `86:80DB`, `86:817A` |
| 651, 654 | world map: 256 Mode 7 tiles, a byte for each pixel | `86:CCFC` through the entries of 18 bytes at `86:CE32`, to `7F:0000` |
| 652, 655 | world map: a head, and 128 x 128 numbers of blocks | the same, to `7F:4000` |
| 653 | 4 bpp tiles of the name of the game | `86:CE68` |
| 656-660 | 4 bpp tiles of effects | `86:B6AC`, `86:BBE6`, `86:B19A`, `86:BFA2`, `86:C08C`, to `7E:E000`, the last to `7E:F000` |
| 661-669 | casino: 4 bpp tiles, two blocks for a game; codec `casino` ([casino.md](casino.md)) | `Casino_SendBlock`, number from the caller |
| 670-679 | casino: screens, 32 x 29 words; the same codec | `Cards_LoadTable`, `Bingo_LoadScreens`, `Slot_LoadScreens`, `Slot_UnpackScreen`, `AutoSlot_LoadScreens` |

Maps, metatiles and their tiles (65-363), the world map (403, 651, 652, 654, 655) and the backgrounds of the fights (364-396) come from the files of other codecs: [map.md](../map.md), [backdrops.md](backdrops.md).

The tables at `CF:F72E`, `F81E`, `F90E` and `F9FE` begin two bytes later, with map 2 and with pair 1; the code counts from these addresses.
The pairs: `CF:F90E[map]` is the number of a pair in the words at `CF:F9FE`; 0 in a half of a byte means that the map has nothing of this kind.
With bit 0 of `$05B6` set the floor is put together at run time, and the numbers come from `7F:E699` (map), `7F:E69B` (metatiles) and
`7F:E69D` (tiles).

**Not loaded by any code found:** 402 (32 bytes, a palette by its size), 573, 574, 599 (all bytes `$FF`), 628 and 629. For songs, enemies and
effects this table shows which numbers the code can load, not which ones the game's data asks for.

### Formats inside

- **Map data** (65-304, 355, 356, 361-363; more in [map.md](../map.md)): number of layers; the values for the registers TM, TS, CGWSEL, CGADSUB and COLDATA (TM = 0: the
  usual ones); then for each layer a word, its width, its height and width x height words, row by row.
- **Metatiles** (305-331, 359, 360): `MC`, their number n, the distance of the last part, two bytes 0, eight bytes with a file name; n times
  four words for the tiles; in the last part a byte for each. The two for a further layer have no last part.
- **Tile maps of the backgrounds** (377-396) are stored as differences: a word is the one before it less the stored word.
- **Tile maps 646-648** begin with the words width and height.
- **An enemy** (439-572): number of palettes (1-4), the palettes with 16 colours each, then 4 bpp tiles in cells of 16 x 16 pixels, row by row.
  The size is not in the block: `97:CA64` has two bytes for each picture, width and height in tiles (bits 0-4), rounded up to cells.
- **A capsule monster** (404-438): the same cells, 3 x 3. The palettes are at `97:D258`, 32 bytes each.

Which blocks are 4 bpp tiles was seen from pictures of them where the code only copies the bytes.

## The files

`assets/packed/NNN.png` for a picture, else `assets/packed/NNN.bin` with the unpacked bytes.

- **Enemies:** the palette of the PNG is the block's (a colour for the game has the upper five bits of each part). It must keep 16, 32, 48 or 64
  colours. A pixel uses one of the first 16; the further palettes are for the same pixels.
- **Capsule monsters:** the palette in the PNG is for the eye only.
- **Tiles:** 16 in a row, in grey, because a tile map says which palette a tile gets.
- A PNG must keep its size. To give a block another number of tiles, remove the PNG and put a `.bin` in its place.
- PNG files must stay indexed.

## Changed blocks in a build

The archive has no free space, and a block that grows would push all blocks behind it over the edges of their banks. The linker can not do
that, since a bank is an area of its own. So the codec lays out the archive:

- `db/assets/packed.txt` cuts the archive into windows of fixed size, one for each block of the original and two where a bank ends in it.
- With a changed block all blocks are placed again, and the windows are filled with what lies there now. The directory is written new, and
  the codec tells the build where each entry points (a window and a distance in it), so that it is also right in a moved ROM.
- For the room, the blocks behind the change are packed as short as possible until what was added is made up for. Those behind it stay where
  they were. If this is not enough, all blocks are packed short. If that is not enough, the build stops and says how many bytes are missing.
- `--shift rotate` works with a changed archive. `--shift shuffle` would part the windows and is refused; with the original archive it works.

## The records of the items

`ItemRecord_Unpack` (`81:F1C5`) reads the record of an item, number in `$0A06` (467 items, numbered from 0):

- `96:CF69` (`ItemRecords`): a word for each item, the distance of its record from `96:CF69`.
- Nine bytes that every record has, to `$0B84`.
- Four bytes of mask, bit 0 of the first byte for the first word. For each set bit a word follows. Word n goes to `$0B8D + 2n`; a word whose
  bit is clear is 0. The records use bits 0-10 and 13-15.
- `9E:C7E8` (`ItemNames`): names, 12 letters each, to `$0B77`.
