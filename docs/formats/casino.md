# The files of the casino

Codec `tools/formats/casino/`, ranges `db/assets/casino.txt`, files `assets/casino/`. How the games use them is in [../casino.md](../casino.md).

```
python tools/formats/casino/cli.py extract
python tools/formats/casino/cli.py verify           both ways in a fresh directory, compared with the ROM
python tools/formats/casino/cli.py errors           wrong files must give their messages, changed ones must build
python tools/formats/casino/cli.py render           the screens as pictures in build/casino-codec/pictures/
python tools/formats/casino/cli.py stats            counts
python tools/formats/casino/cli.py wins --rom build/x/lufia2.sfc --assets DIR/casino        put changed wins into a game built with --mod
```

## Pictures and screens

| File | Block | In the video memory | |
|---|---|---|---|
| `tiles/windows.png` | 661 | `$3000`, tiles 256 on | windows, piles of coins, pointers, digits; for cards and bingo |
| `tiles/cards.png` | 662 | `$2000`, tiles 0 on | cards, for the map and for sprites |
| `tiles/cards_table.png` | 663 | `$4000`, tiles 512 on | the table |
| `tiles/bingo.png` | 664 | `$2000` | balls, digits |
| `tiles/bingo_table.png` | 665 | `$4000`, tiles 512 on | board and drum |
| `tiles/slot_reels.png` | 666 | `$2000` | sprites of the skill slot |
| `tiles/slot.png` | 667 | `$4000`, tiles 0 on | its screens and help pages |
| `tiles/autoslot_reels.png` | 668 | `$2000` | sprites of the other slot machine |
| `tiles/autoslot.png` | 669 | `$4000`, tiles 0 on | its screens |

| File | Block | |
|---|---|---|
| `screens/cards_table.tmx` | 670 | table of blackjack and poker |
| `screens/bingo_back.tmx`, `bingo_table.tmx` | 671, 672 | layer 2 and layer 1 |
| `screens/slot_front.tmx`, `slot_back.tmx` | 673, 674 | skill slot, layer 1 and 2 |
| `screens/slot_help_1.tmx`, `slot_help_2.tmx`, `slot_help_front.tmx` | 675, 676, 677 | its help pages on layer 2, and layer 1 over both |
| `screens/autoslot_back.tmx`, `autoslot_front.tmx` | 678, 679 | the other slot machine |

- A picture is an indexed PNG, 16 tiles in a row. The index is 16 * palette + colour; a tile has the 16 colours of one palette, and it does not matter which: it is
  shown in the one that most cells of the screens give it. Index 255 stands behind the last tile. A block can have as many tiles as fill its last row.
- A screen is a map of 32 x 29 tiles for the editor Tiled: 1 + tile + 1024 * palette, tiles may be turned over. `look/` holds the pictures that Tiled shows; nothing reads
  them back. In the ROM a screen is the plain list of the words of the tile map.
- `palettes/*.gpl`: 128 colours each, from `Casino_Colors` (`A6:EC20`). Files with `_reels` are for sprites, all others for the layers; those of `cards` and `bingo` for both.

## Tables

`;` begins a note. The numbers of rows are fixed, the code has them in it.

| File | Tables |
|---|---|
| `cards.txt` | piles of coins, tiles of the cards, ways on which cards fly, places of hands, windows and results |
| `bingo.txt` | order of the cells in a block that turns, ways of its tiles, places of the blocks, cells in each, tiles of the numbers |
| `slots.txt` | reels, sprites of the symbols, lamps, odds, codes of the help pages, light on the reels |
| `wins.txt` | wins of both slot machines and lengths of the bonuses |

- A place in a map is `column/row`, a tile is `0A4:3`: number and palette, with `h`, `v` turned over, `!` in front.
- A reel comes round after 21 symbols. Counted from 0, symbols 3 to 7 of its 29 are 24 to 28 again, and 0 to 2 are never seen. Symbol 24 is a seven in all reels: the code gives
  it a picture of its own (`Slot_DrawReel`). The codec checks both.
- `roseFG` and `tulipFG` count as rose and tulip, and in the bonus games they are the only symbols that count.
- A code is 1 to 14 buttons and ends with `B`; the five have 51 buttons together.

**The wins are numbers in the code**, not tables: `AutoSlot_CountWin`, `Slot_CountLines`, `Slot_StartBig` and `Slot_StartSmall` load them, and a codec cannot own a part of an
instruction. In the source they are constants (`db/modules/casino/consts.txt`). `cli.py wins` writes changed ones into a game built with `--mod`, and refuses when bank 84 has
moved. The wins of blackjack and bingo are doublings, which no number gives.

Texts of the casino: codec `text`, `assets/text/casino.txt`.
