# Pictures of persons, monsters, effects and heroes

Codec `tools/formats/sprites/`, ranges `db/assets/sprites.txt`, files `assets/sprites/`. How a sprite is put together is in
[../actor.md](../actor.md).

| File | Range | |
|---|---|---|
| `looks.txt` | CF:F000-F6B5 | a **look** is what a person looks like: picture, shape, use of the frames, voice, palette |
| `monsters.txt` | CF:F6B5-F730 | behaviour of a monster by its look, $80 to $FA |
| `effects.txt` | 83:F388-F400 | the 30 pictures of the effects |
| `palettes.txt` | A6:BF00-C000 | the eight palettes of the sprites, the same on every map |
| `sheets/*.png` | in many banks | the pictures: 249 files with 1171 frames |

```
python tools/formats/sprites/cli.py extract
python tools/formats/sprites/cli.py verify        both ways in a fresh directory, compared with the ROM
python tools/formats/sprites/cli.py errors        wrong files must give their messages
```

## Looks

251 words at CF:F000, one for each look, each the place of a record of five bytes in bank $CF. Several looks may share a record.

| Byte | |
|---|---|
| 0 | bits 0-2 shape: 0 16x16, 1 16x32, 2 32x16, 3 32x32; bits 3-4 how the frames are used: 0 `still`, 1 `two`, 2 `six`; bits 5-7 voice of its texts |
| 1 | palette, 0 to 7 |
| 2-4 | address of the picture |

`still` shows one frame. `two` has two frames that change while the person stands or walks. `six` has two frames each for down, left and
up; the frames to the right are those to the left, mirrored. Poses add a multiple of six, so a figure with many gestures reads on behind its six frames;
in the ROM these frames are the next picture.

A record of an effect (83:F388) has four bytes: the address of the picture, then the shape in the upper and the palette in the lower half of a byte.

## Pictures

A PNG holds the frames of a picture side by side, with the 16 colours of its real palette; colour 0 is not drawn. The width may change by whole
frames. The colours of the PNG are not read: `palettes.txt` has them.

In the ROM a frame is made of squares of 16 x 16 pixels, left to right, then down. First come the upper halves of all squares, then the lower halves,
each half two tiles of 32 bytes in the 4-bit form of the console. This is the order in which they are sent: the first part of a frame to one row of
tiles in the video memory, the second to the row below.

Files of other pictures in the same form:

| File | Range | |
|---|---|---|
| `hero_0` to `hero_6` | table `Hero_Pictures` 8E:E5C2 | the heroes in fights and menus, 10 to 14 frames of 32 x 32; palettes `colours/heroes.gpl` |
| `menu_signs` | 97:D6B8 +$600 | signs of the choice in a fight: five of 16 x 16 for one place, then seven for places of two |
| `world_ships`, `world_town`, `world_island` | 9C:A400, 9C:AC00, A1:A0F2 | sprites of the world map |
| `unused_1` | A1:8100 | 21 small frames behind the picture of effect 3; nothing reads them |
| `unused_2` | CF:E300 | six frames of a monster behind the end of the archive; nothing reads them. Behind it (CF:EF00) stands the upper half of a seventh |

`python tools/game/pictureproof.py play` shows changed frames of `hero_0` and `menu_signs` in the game.
