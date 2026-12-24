# The menus and the title: cursors, lists, sprites, windows

Codec `tools/formats/menu/`, ranges `db/assets/menu.txt`, files `assets/menu/*.txt`. What the menus do with them is in [../menu.md](../menu.md).
The texts of the menus, with their places on the screen, belong to the codec `text` (`text/menu.txt`, `text/menu_shop.txt`: [text.md](text.md)); what a shop sells,
the items and the capsule monsters to `stats` ([stats.md](stats.md)); the pictures of the tiles to `packed` ([packing.md](packing.md)).

| File | Range | What it holds |
|---|---|---|
| `cursors.txt` | A6:F518-F60D | 35 cursors: first place, columns and rows, the way to the next place |
| `lists.txt` | 86:8D93-8DBB | 5 lists that glide in their window |
| `text_rows.txt` | 8E:E28B-E447, E57E-E5C2 | how far the rows of the text are apart, 17 layouts |
| `sprites.txt` | 8E:D9A9-E28B | sets of animations, animations, pictures |
| `hero_places.txt` | 8E:D8E3-D911 | where the heroes stand on the main page, in shops, for a found thing, in the files, in the report |
| `frame.txt` | 82:827E-82E2 | the tiles of the frame of a window |
| `windows.txt` | operands in bank 82 | places and sizes of windows, cleared areas, lines, coloured areas and pictures |
| `letters.txt` | 8E:CB9F-CBE6 | the letters for a name |
| `sorting.txt` | 8E:E55E-E57E | the order in which the bag is put; places of the marks of the heroes |
| `key_items.txt` | 97:FDA0-FDE6 | the key items by the bits in the saved game |
| `capsule_rules.txt`, `wishes.txt` | 8E:E458-E4CB, 95:FF16-FFEE | food, growth and forms of the capsule monsters, what they wish |
| `popup.txt`, `bands.txt`, `glow.txt` | 8E:E4D8-E52E, 8E:E447-E458, A6:FA8D-FB0D | jumping numbers, HDMA tables of two pages, the light behind a monster that changes |
| `title_lights.txt`, `title_bands.txt`, `title_sizes.txt`, `title_pictures.txt` | 8E:D911-D9A9, 86:8726-8740, 86:8A17-8B1C | the lights of the title and its three layers |
| `title_map1.txt`, `title_map2.txt`, `title_map3.txt` | packed blocks 647, 646, 648 | the maps of the title |

```
python tools/formats/menu/cli.py extract
python tools/formats/menu/cli.py verify           both ways in a fresh directory, compared with the ROM
python tools/formats/menu/menutest.py errors      bad input gives a message, good input the bytes it should
python tools/game/menuplay.py mod                 changed files in a built ROM, played: windows, cursors, list, hero and title as the files say
```

A record begins at the left edge with its kind and its number, then come its lines `name = value`. `;` begins a comment. Numbers are decimal, or hexadecimal with `$`.
"Points" are those of the screen, 256 by 224; a tile has 8 by 8.

## Cursors and lists

**Cursor** (7 bytes; loaded by `Cursor_Open`, 82:891E, which gets the place in the table). `left`, `top`: the first place of the pointer in points. `columns`, `rows`: how many places.
`columnWidth`, `rowHeight`: the way to the next one. `glides`: 1 for a cursor that stands still at the upper and lower edge while the list moves; else it comes in again on the other side.

**List** (8 bytes; `ListLayout_Load`, 86:8D47). `rows`: how many are seen. `firstLine`, `rowLine`: the first line of the screen, and the line of the first row. `lastScroll`: the scroll of the last row.
`tableStart`, `tableEnd`: the bytes of the HDMA table that glide. `mapRow`: the row of the map with the first line of text. `columns`: things in a row.

The number of rows of a list stands in two files: `rows` of its cursor (number 7) says how far the pointer goes before the list moves, `rows` of the list how far a page with L or R goes
and which rows glide. Change both.

## Rows of the text

The rows of text lie 16 points apart in the map. HDMA channel 4 scrolls the text layer in bands so that they come as close together as a page wants. `layout`: the scroll of the windows'
layer and the number of a table. `table`: `bands = lines:scroll ...`, 1 to 128 lines each. Layout 5 is not used; its table has no end in the ROM and stays as it is.

## Sprites

`set`: the numbers of its animations. Heroes are 0 to 3, small heroes and marks 4, cursors 5 and 6, the capsule monster 7, stars and hearts 8. `animation`: the numbers of its pictures, then `restart`
or `stay`. `picture`: `time` in frames, `large = 1` for pieces of the larger size, `pieces = x:y:word`; the word is that of the hardware (tile, palette, priority, mirrored).

## Windows

Places and sizes of the windows are numbers in the code, `lda #place` / `ldx #size` before a call, so no range of data can hold them. `windowsites.txt` in the codec says where they are;
`windows.txt` has them by the name of the routine and, from the second on, the number of the call:

```
window MainPage_Draw.2
  place = 14 21          column and row in the map of 32 by 32
  size = 17 5            columns and rows, with the frame
```

`window`: a window with frame; at least 4 by 3. `clear`, `cleartext`: an area that a page empties before. `colour`: an area whose text gets another colour. `line`, `text`, `picture`: a line, the play time, the
picture of a monster. They are set in the built ROM by a step of their own:

```
cp -r assets DIR ; edit DIR/menu/windows.txt
python tools/build.py --build-dir build/x --mod --assets DIR
python tools/formats/menu/cli.py windows --assets DIR/menu --build-dir build/x
```

The step needs a ROM whose code stands where it did (no `--shift`). It says how many numbers changed and corrects the checksum. **`build.py` alone does not see `windows.txt`.**

- The text inside does not move with its window: its places are control codes in `text/menu.txt`.
- A page that draws over another one only clears the area that the original window had. A main page whose window begins above row 13 leaves its top on the page of the items: enlarge `clear ListPage_Open` as well.
- A window may not go over the right or lower edge of the map; the build says so.

## Capsule monsters

`capsule_rules.txt`: `foodPrices`, 16 limits that make a class of the price of a food; `growthForm1` to `growthForm4`, for each form the growth by class / 4; `wishStart`, the wish level with which form 1 to 4 begins;
`fruits`, the fruit for each kind; `masterItems`, for each kind the item that leads to the fifth form, and `masterForms`, the form from which it does; `startLevels`, the level with which a kind joins. `wishes.txt`: for each level of wish the numbers of the items (`stats/items.txt`); an empty list is allowed.
How they work together: [../menu.md](../menu.md).

## Title

A light goes round `centre` on an ellipse: `angle` and `depthAngle` in 1/256 of 2 degrees, `radius` and `radiusStep` (each frame) in 1/256 of a point, `frames` until the next one, `flags` as in the struct `TitleLight`.
`title_sizes.txt`: from which `distance` on a light has which size, and how fast it goes there. `title_bands.txt`: bands of each layer, `lines` and `speed` in 1/256 of a point.
`title_pictures.txt`: records that follow each other and are alike share their bytes, and the file keeps its size, so change those that share together.

The maps are words in hexadecimal, the first line of the file tells rows and columns. Their size stays, because the code copies them to fixed places (`Title_LoadMaps`, 86:817A).
The codec gives them to the codec `packed` through its hook `packed_blocks`; `assets/packed/` must not have files 646 to 648 as well.
