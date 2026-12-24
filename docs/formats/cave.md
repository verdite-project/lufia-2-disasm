# The tables of the Ancient Cave

Codec `tools/formats/cave/`, ranges `db/assets/cave.txt`, files `assets/cave/`. How a floor is made of them is in [../cave.md](../cave.md).

| File | Range | |
|---|---|---|
| `chests.txt` | 91:FFCA `treasure`, 91:FFDC `common`, 94:EEA0 `kept`, 94:F13D `rare` | what the chests hold: words, numbers of things |
| `monsters.txt` | 94:D95C `pair`, 94:DDF6 `monster` | which monsters a floor has: 101 pairs; the look of each of the 192 monsters |
| `tilesets.txt` | 83:9F4F `floors`, 83:9F49, 9F59, 9F5F, 9F65 `tileset` | tileset by the tens of the floor; what a tileset is made of |
| `patterns.txt` | 93:D69B `pattern`, 93:D59B `near` | rectangles of the map of the patterns; pattern of a cell by its neighbours |

```
python tools/formats/cave/cli.py extract
python tools/formats/cave/cli.py verify           both ways in a fresh directory, compared with the ROM
python tools/formats/cave/cli.py errors           wrong files must give their messages
```

`;` begins a comment, numbers are decimal or hexadecimal with `$`. The names behind `;` come from the ROM and are not read. All tables keep their
number of lines: the code that draws from them has the numbers in it.

- `pair N A B`: floor n takes its enemies from the pairs n, n + 1 and n + 2.
- `tileset N metatiles.. patterns.. tiles.. song..`: the first three are blocks of the archive (`assets/packed/`).
- `pattern N x.. y.. width.. height..`: in squares, in the map of the patterns, which is 48 squares wide and 42 high. The ROM has the
  distance of the first cell in bytes: 96 y + 2 x.
- `near $XX`: 16 patterns; the number of the line plus the column is a byte with a bit for each of the eight cells around.

Changed tables are seen in the game by `python tools/game/actorproof.py`.
