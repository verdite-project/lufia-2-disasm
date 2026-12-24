# Backgrounds of the fights

```
python tools/formats/backdrops/cli.py extract           ROM -> assets/backdrops/
python tools/formats/backdrops/cli.py verify            both ways, and the comparison with the ROM
python tools/formats/backdrops/cli.py errors            edits that must be refused, and some that must build
python tools/formats/backdrops/cli.py render            the 24 pictures in build/backdrops/pictures/
python tools/formats/backdrops/bdemu.py compare         a fight before each of them in the emulator
```

There are 24, made of 20 tile maps, 13 sets of tiles and 20 palettes. `Background_Load` (`81:B9C7`) takes the number in `background`; number 24 is an empty one.

| Data | |
|---|---|
| `Background_Records` `97:FD40` | four bytes each: tile map (block 377 + n), tiles (block 364 + n), palette, effect |
| `Background_Palettes` `97:CD58` | 32 colours each, 32 to 63 of the picture |
| blocks 377-396 | 32 x 32 words of a tile map, stored as differences: a word is the one before it less the stored word |
| blocks 364-376 | up to 256 tiles, 4 bpp. They begin at `$3000` of the video memory as tile 256 |

The effect is meant for `Background_StartEffect` (1 waves, 2 another movement), but nothing calls that routine: only background 0 moves, because `Background_Load` starts its waves itself.

## The files

| In `assets/backdrops/` | |
|---|---|
| `backdrops.txt` | the four numbers of each background |
| `map/04.tmx` | the tile map for the editor Tiled: tile + 1 in the first palette, tile + 1001 in the second. Tiles may be mirrored |
| `tiles/04.png` | 16 tiles in a row |
| `palettes/04.gpl` | the colours |
| `look/` | pictures for Tiled; nothing reads them back |

## Compared with the emulator

`bdemu.py` starts a fight before each background: 5,088 tiles, 24,576 cells, 768 colours and 657,984 pixels agree, none does not. The pixels are those of the upper 128 lines without sprites; background 0 moves and is left out there.
