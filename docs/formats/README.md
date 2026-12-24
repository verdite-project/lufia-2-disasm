# Formats of the game's data

Each kind of data has a **codec**: a directory in `tools/formats/` that turns it into files a person can edit, and turns these files
back into the bytes of the ROM. The build uses the files; without a change it gives the original.

| Codec | Files in `assets/` | Page |
|---|---|---|
| `packed` | the packed blocks that no other codec has: pictures and tiles as PNG, everything else unpacked | [packing.md](packing.md) |
| `script` | the event scripts of every map with their dialogues, names of the maps, the words the dialogues are packed with | [../script.md](../script.md) |
| `text` | texts of menus and fights, names, descriptions, credits | [text.md](text.md) |
| `font` | the fonts and the tiles of text windows as PNG | [text.md](text.md) |
| `maps` | the maps for the editor Tiled, metatiles, tiles, palettes, records with exits, doors and persons, treasure chests | [../map.md](../map.md) |
| `world` | the world map and the bottom of the sea | [../map.md](../map.md) |
| `backdrops` | the backgrounds of the fights | [backdrops.md](backdrops.md) |
| `logic` | the programs of the map logic: switches, doors, pillars, traps | [../map-logic.md](../map-logic.md) |
| `menu` | cursors, lists, sprites, window frame and window places of the menus, food and wishes, key items, letters of the names, the title | [menu.md](menu.md) |
| `stats` | enemies, groups, items, spells, IP skills, capsule monsters, growth, shops, and the scripts of the fights | [stats.md](stats.md) |
| `moves` | the programs of motions, effects and behaviours: what moves on a map | [moves.md](moves.md) |
| `sprites` | pictures of persons, monsters, effects, heroes in fights and menus as PNG, looks, palettes | [sprites.md](sprites.md) |
| `animations` | the animations of the fights as text | [animations.md](animations.md) |
| `colours` | the palettes that lie in the ROM as they are: animations, heroes, capsule monsters, windows, menus, title | [colours.md](colours.md) |
| `cave` | chests, monsters, tilesets and patterns of the Ancient Cave | [cave.md](cave.md) |
| `casino` | pictures, screens, colours of the casino, reels, odds and codes of the slot machines, places of the cards and of the bingo board | [casino.md](casino.md) |

```
python tools/formats/<codec>/cli.py extract     ROM -> assets/<codec>/
python tools/formats/<codec>/cli.py build       assets/<codec>/ -> build/<codec>/assets/<codec>/*.bin
python tools/formats/<codec>/cli.py verify      both, in a fresh directory, and the comparison with the ROM
python tools/build.py --build-dir build/x --strict-assets             the ROM from the files alone; an error if one is missing
python tools/build.py --build-dir build/x --mod --assets DIR          the ROM from changed files
```

For changes copy `assets/` with its hidden files (`cp -r assets DIR`): they record what was extracted, and by that the build knows what
was edited.

## A new codec

`tools/formats/plugin.py` finds every directory in `tools/formats/` that has a `cli.py`; there is no list to change.

| File | |
|---|---|
| `tools/formats/<codec>/cli.py` | `extract` and `build` as above, with `--assets` and `--build-dir` |
| `tools/formats/<codec>/hooks.py` | optional: any of the functions below |
| `db/assets/<codec>.txt` | the ranges of the ROM it covers, each with the file that is built for it |

| In `hooks.py` | |
|---|---|
| `pointer_fields(rom)` | every address inside the ranges, so that data may move |
| `edited_fields(address, data, tree)` | the same for a range whose files were changed |
| `text_labels(rom, tree)`, `label_file(rom)` | the places inside the ranges that others point to |
| `packed_blocks(top)` | blocks of the archive that this codec has as files: number and unpacked bytes. `top` may be a tree without them; then those of the ROM |
| `install()` | called once when the tools start |
| `padding` | byte that may follow a file which is shorter than its range |
| `whole` | `True`: each range is one object |

- The default of `--assets` must follow the environment variable `LUFIA2_ASSETS`, the directory above that of the codec. `build.py --assets`
  and `--mod` set it; a codec that ignores it builds from the unchanged files.
- Modules of a codec need names that no other codec has: the hooks of all codecs are loaded into one process.
- A codec for what is inside a packed block (songs, maps) works on the files of `packed`, not on the ROM: a block is not at an address
  anybody can look up, and only `packed` can lay the archive out.
- The files in `assets/` hold the game's content and are not tracked. `db/` and `docs/` hold none.
