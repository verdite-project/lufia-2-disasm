# Maps

How a map is stored, loaded and drawn, the files it becomes, and the world map. The code is in the modules `map` (`80:EA5B-80:FFAA`, tables in bank `$CF`) and `worldmap` (`86:919E-86:F3A4`);
the programs of the maps (switches, doors, riddles) have a page of their own, [map-logic.md](map-logic.md), and so have the event scripts, [script.md](script.md).

```
python tools/formats/maps/cli.py extract                ROM -> assets/maps/
python tools/formats/maps/cli.py verify                 both ways, and the comparison with the ROM
python tools/formats/maps/cli.py errors                 edits that must be refused, and some that must build
python tools/formats/maps/cli.py render 04 9E           pictures of maps in build/maps/pictures/ (without a number: all 240)
python tools/formats/maps/cli.py sheets                 the pictures for Tiled anew, after a change of tiles, metatiles or colours
python tools/formats/maps/cli.py stats                  the counts of this page
```

There are 240 maps, `$02` to `$F1`; 0 and 1 stand for the world map and the bottom of the sea.

## What a map is made of

| Table | For each map from `$02` on | The thing itself |
|---|---|---|
| | | cells: packed block `$3F` + map |
| `MapMetatiles` `CF:F730` | its set of metatiles, 1 to 27 | packed block `$130` + number |
| `MapTiles` `CF:F820` | its set of tiles, 1 to 20 | packed block `$14B` + number |
| `MapPairIndex` `CF:F910` | number of a word of `MapPairs` `CF:FA00`; 0: nothing more | bits 0-3 a further layer (block `$162` + n), 4-7 moving tiles (`$15F` + n), 8-11 metatiles for the further layer (`$166` + n), 12-15 tiles for it (`$164` + n) |
| `MapPalette` `CF:FA0A` | its palette, 1 to 87 | `PaletteAddresses` `CF:FAFA`, bank `$9B` |
| `MapPaletteAnimation` `CF:FBA8` | colours that change, 1 to 18; 0: none | addresses at `CF:FC98`, bank `$A1` |
| `CF:FCBC` | address and bank of its record; this table begins with map 0 | banks `$91-$94` |

The code counts the first five from two bytes in front of them, as if maps 0 and 1 were there; that is why it names `CF:F72E`, `CF:F81E`, `CF:F90E`, `CF:F9FE`. The words of `MapPairs` begin with number 1; there are five.
63 maps have a pair: 13 with a further layer, 50 with moving tiles. The numbers of a floor that is put together at run time come from RAM (`7F:E699-7F:E6A2`), if bit 0 of `mapIsBuilt` is set.

### The cells

A block has the number of layers, five bytes for the registers TM, TS, CGWSEL, CGADSUB and COLDATA (0 for TM: the usual values, everything on and nothing added; 17 maps have their own), and then for each layer a word for its way to
move, a byte each for width and height, and a word for each cell, row by row. Every map has two layers of the same size, from 17 x 49 to 96 x 60 cells; a map with a pair may get a third one.

| Layer | Background | What it is | Buffer of its tile map | In VRAM (words) |
|---|---|---|---|---|
| 0 | BG2 | the back | `7E:2800` | `$0400` |
| 1 | BG1 | the main one, on which the party walks | `7E:2000` | `$0000` |
| 2 | BG3 | the further one: clouds, light, mist | `7E:3000` | `$0800` |

The picture is mode 1 with BG3 in front; without a further layer BG3 is for the texts.

| Bits of a cell | |
|---|---|
| 0-9 | the metatile |
| 10 | a wall at the upper side |
| 11 | a wall at the left side |
| 12-13 | plan of the rooms: 0 floor, 1 or 3 wall, 2 passage |
| 14-15 | height |

Bits 10 to 15 are used on the main layer only. The walls lie between two cells: a cell is closed at the bottom by the wall of the one below it, and at the right by that of the one beside it.

**Rooms.** `Map_ReadLayers` keeps bits 12 and 13 of all cells in `roomBits`. When the party goes into a room, `Rooms_ShowParty` (`80:F821`) finds the walls around it from this plan and gives every cell its state: both bits set means hidden,
and the drawing routines then take the first cell of layer 0 instead. Layer 0 gets the same if it moves with the camera.

**How a layer moves** (`layerMode`; the code that uses it is at `8E:BDA9`). The low byte: 0 with the camera, 1 not at all, 2 slower than the camera, 3 by itself, 4 faster. The high byte has two halves, for x and for y. For 2 and 4 a half
of 0 to 3 stands for 1/8, 1/4, 1/2 and the same speed (4: 8, 4, 2 times and the same). For 3 it is the way in a frame: 0 to 4 pixels, or -1 to -4 for 5 to 8. In the game 217 maps have 0, 18 have `$1102`, and five others 1 or 3. Script
command `$CA` changes it.

### Metatiles

A metatile is 16 x 16 pixels. A set begins with `MC`, their number n, the distance of the kinds, 0, and eight letters. Then come four words for each, as in a tile map of the console, for the upper left, lower left, upper right and lower
right tile, and a byte for each, its kind. The two sets for a further layer have no kinds.

| Kind | |
|---|---|
| 0 | nothing |
| `$08` | bit 1 of the attribute map |
| `$09` | bit 7 of the attribute map |
| `$0B`, `$0C`, `$0D` | the places that give back MP and HP, and the place to save |
| `$10` and more | a thing (pot, bush, pillar): piece number kind - `$10` of the map can take its place |

`Map_BuildAttributes` (`80:ED9C`) makes **the attribute map** at `7E:4000`, a byte for each cell. The movement of the party and the persons asks it, not the cells.

| Bit | |
|---|---|
| 0 | somebody stands there, or a chest |
| 1, 7 | metatile of kind `$08`, `$09` |
| 2 | a place of table `effect_1e` of the record |
| 3 | a thing |
| 4, 5 | walls: closed at the top, closed at the left |
| 6 | upper half of a thing two squares high |

It has room for 16,384 cells, and so has `roomBits`: that is the largest map.

### Tiles and colours

- **Tiles** are 4 bpp and go to VRAM `$4000`, at most 1,024; the tiles of the persons begin at `$2000`. Those of a further layer are 2 bpp, 512 of them, at `$1000`.
- **Moving tiles:** tiles 1 to 15 of a map are exchanged from time to time. A block has the distance of its pictures, a list of (picture, frames) up to `$FF`, and pictures of 15 tiles. `83:AF54` sends them.
- **A palette** has the colours 24 to 127, `$D0` bytes. A map whose further layer has its own tiles needs four colours for each palette from 16 on; its palette begins with colour 16. Some palettes lack the last row and go on in
  the next one, since all lie back to back from `9B:BC08` on. The last one, 87, has eight bytes less than it needs: map `$F0` gets whatever stands behind the bank as colours 124 to 127.
- **Colours that change:** `PS`, the number of tracks, their distances; a track is the number of a colour and rows of (frames, new colour) up to a 0, where it begins again. 176 maps have one.
- **Colours on their way:** `colorWork` (`7E:09A9`) asks for them in every frame. Bit 1: red, green and blue of all colours of the map go up or down by a step until `rampSteps` is 0 (`Colors_Ramp` `84:8E07`,
  cells `rampRed` on, `7E:1274`). Bit 2: the palette is multiplied by `paletteLight` / 128 on its way to `paletteLightAim` (`Colors_Dim` `84:8D54`).

## The record of a map

`83:B5D3` copies it to `mapRecord` (`7E:F000`, `$800` bytes; the longest has 1,515). It begins with its length and 21 offsets of tables. A table has rows of one size, its first byte is a number, `$FF` ends it; all empty tables share one
`$FF` at `$2C`. `MapTable_Find` looks a row up by its number. Places are in squares of 16 pixels; an area is left, top, right, bottom, the last two just outside of it.

| Offset | Name in the files | Rows | What it is |
|---|---|---|---|
| `$02` | `doors` | 695 | area of the door; `stand_a`, `stand_b`: areas from which a door that needs a key is opened (`8E:B63B`; 255: none); `kind`, a row of the next table; `way`: 1 has another sound, and one that is not 0 is no place to start over from |
| `$04` | `door_kinds` | 404 | which layers it changes, and where on the map the pictures of the open and of the closed door lie, with their sizes |
| `$06` | `exits` | 1,543 | area; `how`: upper half the facing on arrival (`$F`: as it was), lower half how the party comes; where to; map (`$FF`: none, 0: the world map) |
| `$08` | `table_08` | 0 | empty on every map |
| `$0A` | `passages` | 31 | area; going through one sets the place to start over from, as a door does (`83:B66E`) |
| `$0C` | `zones` | 138 | area; stepping into one runs the event script of that number (`83:B711`) |
| `$0E` | `places` | 473 | place that script commands name by its number |
| `$10` | `persons` | 1,648 | place, the area in which the person walks, flags |
| `$12` | `paths` | 1,614 | place, flags, offset of the steps behind the table. The steps are a language of the persons' engine and stay hexadecimal |
| `$14` | `areas` | 256 | area that script commands name |
| `$16` | `pieces` | 2,460 | a rectangle of cells to copy: its layers, where it lies, size, effect, flags, and the piece that takes its place |
| `$18` | `table_18` | 1 | a place; no reader found |
| `$1A`, `$1C`, `$1E`, `$20`, `$2A` | `effect_1a`, `sword`, `effect_1e`, `ahead`, `effect_2a` | 154, 42, 76, 61, 83 | places at which the map logic starts a program: where something was put down, a thing was lifted, and so on ([map-logic.md](map-logic.md)) |
| `$22`, `$24` | `logic_places`, `logic_areas` | 1,350, 394 | places and areas that the programs of the map logic name |
| `$26` | `chests` | 172 | place and piece of a treasure chest |
| `$28` | `things` | 686 | places of things; what they are says the metatile under them |

The `layers` of a door or a piece: bits 0-3 copy the metatiles of layers 0-3, bits 4-7 their walls, both together everything but the bits of the rooms.

**Treasure chests** (`ChestLists`, `91:B8B5`): a word for each map, the place of its list; a list has three bytes for each chest: its number in the map's table and flags (`$20` it is never filled again, `$40` item + `$100`, `$80` bit + `$100`), its
bit in `openChests` (`7E:093B`), and the item. The word of map 0 is the number that the game says there are, 164; the lists have 171 on 82 maps.

## How it is loaded and drawn

1. `Map_Load` (`80:EAE7`) unpacks the block to `7F:0000`, enters the layers in the descriptors at `7F:D000-7F:D03F` (`Map_ReadLayers`), does the same for a further layer, and unpacks the metatiles behind them (`Map_LoadMetatiles`, `80:EC98`).
   All of it must end below `7F:C000`, where `roomBits` begin.
2. The record is copied, the map logic is loaded and runs once for its first events, things and persons are entered.
3. `Map_LoadGraphics` (`80:EF8E`): registers, tiles, the tiles of things that can move as sprites, moving tiles, tiles of the further layer, palette.
4. `Map_BuildAttributes`, then `Layer_Draw` (`80:F47A`) for each layer: 16 x 16 metatiles from its position (`layerX`, `layerY`) on. The background is shown from `layerX` + 8 on.
5. While the camera moves, `Layer_DrawLeft`, `Layer_DrawRight`, `Layer_DrawTop` and `Layer_DrawBottom` draw one column or row of metatiles where it comes in, and leave it for the NMI (`columnBuffer`, `rowPlace`). At the edges a map goes on at its other side.
6. The outermost 8 pixels at the left and at the right are covered: the picture is 240 pixels wide.

## The files

| In `assets/maps/` | |
|---|---|
| `map/04.tmx` | the cells of map `$04` for the map editor [Tiled](https://www.mapeditor.org). Layers `back` and `main` have metatile + 1 (0 counts as metatile 0). Layers `walls`, `rooms` and `heights` have the upper bits: tiles 1101 closed at the top, 1102 at the left, 1103 both; 1201-1203; 1301-1303. The properties of the map are the five registers, the property `moves` of a layer is the word above |
| `map/further_1.tmx`, `floor_1.tmx` | further layers (one layer, `far`), and the parts that floors are put together from at run time |
| `metatiles/03.txt` | a line for each metatile: four tiles with palette, `h` `v` mirrored, `!` in front of the persons; its kind |
| `tiles/03.png` | 16 tiles in a row, 16 colours for each tile, in the palette that a map gives them. Also `further_N.png`, `animated_N.png` and `animated.txt` |
| `palettes/03.gpl` | palettes as text, which GIMP and Aseprite open; `changes.txt` has the colours that change |
| `records/04.txt` | the record |
| `maps.txt`, `chests.txt` | what each map is made of and the pairs; the treasure chests |
| `look/` | pictures of the metatiles for Tiled. Nothing reads them back; `cli.py sheets` makes them anew |

The files were written after the description of the TMX format and are read back by this codec; they were not opened in Tiled itself.

**Limits for a changed map.** Width and height up to 255, up to 16,384 cells, all layers with the metatiles up to `$C000` bytes (the codec says so). Packed blocks may grow, since the archive is laid out anew ([formats/packing.md](formats/packing.md)).
A record lies in a full bank: for a longer one move a neighbour away. The records are cut into files of about half a bank for that:

```
python tools/build.py --build-dir build/x --mod --assets DIR --expand 0x300000 --move map/records_94.s=D0
```

## The world map

`World_Enter` (`86:919E`) runs it, a loop of its own until the party goes into a place; fights and the menu are called from it. The picture is mode 7: one background of 1,024 x 1,024 pixels, over which the game lays the 64 x 64 squares around the party.

`World_Records` (`86:CE32`) has three rows of 18 bytes: the world map, the bottom of the sea, and the world map in other colours for scenes.

| Field | World | Sea | |
|---|---|---|---|
| tiles | block 651 | 654 | 256 tiles, a byte for each pixel; colours 0 to 127 |
| blocks | block 652 | 655 | `$40` bytes of head, then 128 x 128 numbers of blocks |
| map | 0 | 1 | record with its exits and places |
| colours | `A6:B200` (scenes `A6:B400`) | `A6:BA00` | 128 colours; those of the sprites are at `A6:BF00` (scenes `A6:EB20`) |
| blocks of squares | `9A:8000` | `9B:8000` | four words each: the squares upper left, upper right, lower left, lower right |
| squares | `9E:B000` | `A1:A8F2` | five bytes each: the tiles upper left, lower left, upper right, lower right, and the ground |

- **Ground:** `$00` and `$10` land, `$20` land on which the ship can come down, `$30` water, `$40` closed.
- **Colours that turn:** the word at `$38` of the head leads to a mask and a word for each of its bits: how many colours less 1, and after how many frames they move on by one. Bit n is for the colours from 16 x n + 1 on. The sea has none.
- **Changes** (`World_Changes`, `86:AE97`): while a story flag is set, a block of 2 x 2 squares is replaced by one from two further rows of the block, behind the 128 x 128.
- **Fights:** block 403 has a number for each part of 4 x 4 squares; it chooses the enemies (`world_groups` in [formats/stats.md](formats/stats.md)). On the water the level of the first hero does. The first five squares after a fight are free.
- **Exits** are those of the record of map 0. An exit on which the party has just arrived does nothing until it has left it.
- **The view** is flat on foot and tilted aboard the flying or diving ship: a matrix for each of the 224 lines, computed from angle, height and tilt (`World_BuildMatrixTables`, `86:A894`) and sent by HDMA.
- **The ship** (`7E:09DF-7E:09EE`): what it can do (`shipPower` 0 sail, 1 dive, 2 fly), what it does (`shipState`), whether the party is aboard, direction and square. It sails over ground `$30`.
- **Sprites:** 22, with animations of up to four directions (`Sprite_Animations`, `86:EBA7`). Only the frames that are in the picture are sent to VRAM.

**Tracks** move the view in the opening, in scenes, and when the ship starts and lands: five lists for direction, speed, height, tilt and angle, each with rows of (frames, change in a frame) up to a 0.

**Scenes** are 22 programs (`Scene_Routines`, `86:AF0A`), started by the bytes `5B 04 nn` of an event script: 2 to 7 journeys of the ship, 10 to 16 the island in the sky and what its beams do, 17 to 22 the two lights. 8 and 9 are empty. A
scene has a record: a routine for every frame and a list of (frames, routine). Light is made with circles and beams in the two windows.

Two faults of the original: the animations at `86:EEB9` and `86:EED5` say six steps and have five, and a fight on the world map writes to `$F8A1` in the ROM's half of the bank, which does nothing.

### Its files

```
python tools/formats/world/cli.py extract | verify | errors | stats
python tools/formats/world/cli.py render                the two maps as pictures of 4096 x 4096 pixels
```

`assets/world/surface.tmx` and `sea.tmx` are the maps, 256 x 258 squares; the last two rows are those that `World_Changes` takes blocks from. `surface_squares.txt` has the squares, `surface_tiles.png` the tiles, `surface.txt` the colours that turn,
`groups.txt` the enemies, `colours/` the palettes. The blocks of 2 x 2 squares need no file: the game's data have them in the order of their first use, and so the build finds the original ones again. There may be 4,096; the world map has 3,886, the sea
1,921. Both lists lie in full banks, so that a changed map that needs more blocks than before also needs `--expand 0x300000 --move worldmap/blocks_9a.s=D1`.

## Checks

```
python tools/formats/maps/mpemu.py compare --picture --jobs 6       every map in the emulator against the files (a minute and a half)
python tools/formats/world/wdemu.py compare                         24 places of the world map and 8 of the sea
python tools/formats/maps/mpplay.py                                 a changed game beside the original (a minute)
```

`mpemu.py` sends the party to each of the 240 maps and lets it walk. The video memory and the picture are then compared with what the files say:

| | Agree | Do not |
|---|---|---|
| tiles in VRAM | 179,965 | 0 |
| colours | 25,060 | 4 |
| cells on the screen, as the map has them | 278,540 | 52 |
| cells that the game had changed, against its work RAM | 135,528 | 0 |
| pixels | 12,609,026 | 1,094 |

What does not agree is the original's own doing, and the program knows it: on map `$E9` the camera stands half a square off and the last column of the screen stays unwritten (20 cells and all the pixels); the last four colours of map `$F0` lie
behind the end of its bank; map `$F1` uses metatiles that its set does not have (32 cells). Pixels under sprites and windows are not compared.

`wdemu.py`: 8,192 tiles, 4,064 colours, 131,072 squares and 1,363,584 pixels agree, none does not. The bottom of the sea is always tilted; its pixels are not compared.

`mpplay.py` changes the files, builds with `--mod`, and plays both games: a map with 12 columns more, on which the party walks to column 40 of what were 32; a further exit in its record at the end of that way; a wall that stops the party; a
metatile and a tile with other contents; squares of the world map; a background of a fight. It fails if a change has no effect, or if anything else on the screen differs from the changed files.
