# The engine

What runs from power-on, what gives control to what, and the services that everything uses. [rom-map.md](rom-map.md) lists what stands where in the ROM, [ram-map.md](ram-map.md) the tables in work RAM.

```
python tools/show.py Vector_Nmi               a routine with those who call it
python tools/game/coverage.py [--banks]       how much of the ROM is code, files, tables, unread, free, not explained
python tools/game/maps.py                     writes the two maps
```

## Power-on to the first picture

`Vector_Reset` (80:8000) runs with the picture off:

1. native mode, stack at `$1FFF`, FastROM; start values of all registers from `Reset_Registers`, video memory and sprite table cleared (`Reset_SetHardware`);
2. `Nmi_Setup` writes the small programs in work RAM: `jsl` and `rts` round the two hooks of the NMI (7E:0067, 7E:006C), `mvn` and `rts` of `moveCode` (7E:057D);
3. `SaveFiles_CheckAll` clears saved games with a wrong sum;
4. `Sound_IsDriverRunning`: if the sound processor does not answer it is a cold start. Then the lower work RAM is cleared and `Sound_Init` loads the driver while the two pictures of the makers are shown.
   After a reset by the buttons the driver only gets the order to be silent;
5. `Logos_Start` unpacks both pictures and leaves the rest to its NMI program: fade in, 120 frames, fade out, twice. The end of it is that `nmiHookBank` becomes 0;
6. save RAM check: what is written to 70:0000 must be seen at 70:2000 too, as with a chip of 8 KB. If not, the game starts anew without end;
7. Start and Select held: the page that erases the saved games (`Menu_Service` 6);
8. `Game_Begin` (83:ACB7) clears all and shows the opening on map 2. With B held the title comes at once.

L, R, Start and Select together start again from 1 at any time after 6 (`softResetOn`, tested in the NMI).

## What gives control to what

There is no table of modes. Each part has a loop of its own and calls or jumps to the next one.

| Part | Loop | Comes from | Goes to |
|---|---|---|---|
| title and its choice | `Title_Run` 86:8000 in `Menu_Service` 0 | `Game_Restart` 83:ACEF | back: `Game_Continue` with a saved game, `Game_StartNew` with a new one |
| map | `Field_Main` 83:8000 | `Field_Enter` 83:B18E, `Game_Continue` | never returns; another map: `Field_Enter` |
| world map | `World_Loop` through `World_Enter` 86:919E | `Field_Enter` for the maps 0 and 1 | returns when the party goes into a place (`World_TestExits`), and `Field_Enter` goes on with that map |
| fight | `Battle_Run` 81:8821 | `Field_RunBattle` 83:845B (map, event script), `World_TestFight` 86:9C71 | returns; `battleResult` 0 won, 1 lost, 2 escaped |
| menu | `Menu_Run` in bank 82 | X on a map or the world map | returns; the picture is made anew |
| shop, files, names, priest | `Shop_Open` 82:D69C, `Menu_Service` 82:E746 | event scripts, the menu, a found thing | returns |
| casino | 84:A689 | `Shop_Open` with a number from `$F0` on | returns to the script |

- **Lost**: on a map `Field_StartBattle` takes the stack back and jumps to `Game_Restart`, so the title comes; the world map does the same. In the Ancient Cave (maps `$F0`, `$F1`) the party is thrown out instead. A fight of the story only sets
  flags, and the script goes on.
- **One turn of `Field_Main`** is one frame: another map or the start of this one if asked for, rooms, event script, doors, persons, effects, layers, map logic, sound. Which part does what is in [map.md](map.md),
  [script.md](script.md), [actor.md](actor.md) and [map-logic.md](map-logic.md); fights are in [battle.md](battle.md), menus and the title in [menu.md](menu.md).
- **Waiting**: a loop waits for the NMI by looking at `frameCount` (`Frame_Wait` 83:900C, `World_WaitFrame` 86:974F, `Battle_WaitFrame`).

## NMI

`Vector_Nmi` (80:862D), once in each frame. No IRQ is ever asked for; COP and BRK start the game anew (`Vector_Cop`).

1. Picture off, HDMA off if it was on.
2. `Nmi_SendAndReadPads`: sprite table (`spritesAsked`) and colours (`colorsAsked`) by DMA channel 6, then the pads. Held buttons go to `padHeldLow`. At each change the buttons that are *not* held
   get their bits in `padFreshLow`: a button counts as new when it is held and has its bit there, and who takes it clears the bit. Held buttons in `repeatMaskLow` get theirs again after 16 frames and then every 4.
3. The program at `nmiHook`, if `nmiHookBank` is not 0.
4. The program at `nmiHook2`. Nothing ever sets it.
5. If `copiesOn`: scroll registers from `bgScroll`, up to four prepared copies, tile maps, HDMA (`Nmi_ScrollAndCopy`).
6. One step of the fade, brightness to the register.
7. Time played, `frameCount`, `frameClock`, the test for the four buttons.

| `nmiHook` | Set by | Does |
|---|---|---|
| `Logos_Nmi` 80:92A4 | `Logos_Start` | the pictures of the makers, all of it |
| `Title_Nmi` 86:81A9 | `Title_Run` | title |
| `Field_Nmi` 83:9FA9 | `Field_Reset` | colours, edges of the layers, patches, pictures of persons, mosaic |
| `World_Nmi` | `World_ClearState` | mode 7 and what is sent for the world map |
| `Battle_Nmi` 85:8DC5 | `Battle_SetupScreen` | list of transfers, HDMA, scroll, windows, light effects |
| `Menu_Nmi` | `Screen_StartMenus`, `Service_Rename` | menus |
| `Slot_Nmi` 84:F12F | both kinds of slot machines | HDMA channel 4, the light of the lines |

## Transfers

Three ways, all in the vertical blank:

- **Asked for by a flag**: `spritesAsked`, `colorsAsked`, `mapsAskedNow` (three tile maps of `$800` bytes: 7E:2000 to `$0000`, 7E:2800 to `$0400`, 7E:3000 to `$0800` of the video memory). Two bits each: the upper one sends once and goes
  away, the lower one sends in every frame.
- **Four copies**: `copiesAsked` and `copyTargets`. Who asks has set up the channels.
- **Lists of their own**: `transfers` of a fight (`Transfer_Find` 85:ECDB finds a free place), `patchQueue` and `frameSource` of a map.

With the picture off, large blocks go straight from the ROM or from the unpacker's buffer. `Packing_Unpack` (80:8E9D) unpacks blocks of the archive in the banks A7 to CF, [formats/packing.md](formats/packing.md).

## HDMA

`hdmaOn` holds the channels that the NMI switches on. Used for the stripes of light of a scene on a map (`LightLayerLines`), mode 7 on the world map and the light in its scenes (`windowTables`), the rows of text in the menus, the bands of the title, the lines of the slot machines, and most of all in fights,
for windows, layers and waves: there `Nmi_SetHdma` (85:8ED2) loads the channels in `$DA` from `hdmaSetups` (7E:1AEF) and switches on those in `$D9`. The tables with fixed values stand at 85:9F17 to 85:A572; several are indirect and read
lines from 7E:4000 on. The menus have a queue of their own, `hdmaAsked` (7E:1565).

## Numbers

| | | |
|---|---|---|
| random byte | `Random_Get` 80:82C7 | the next of 55 numbers (`randomNumbers`); when all are used, `Random_Stir` mixes them by exclusive or: an additive generator with the distances 24 and 55 |
| random below A | `Random_LessThan` 80:8299 | the upper byte of number * A |
| start | `Random_Seed` 80:82E7 | the start value gives all numbers. A cold start always takes `$96`, and saving or loading a game starts them anew with its byte 1; from there on chance depends only on how many numbers were taken |
| 16 x 8 bits | `Math_Multiply` 80:834C | `$4E` * `$50` to `$51`-`$53`, with the multiplier of the console |
| 16 / 16 bits | `Math_Divide` 80:8378 | `$4E` / `$51`: quotient in `$4E`, remainder in A; by 0: `$FFFF` |
| sine | `Degrees_Sine` 80:8450, `Degrees_Cosine` 80:8486 | 180 steps to the circle; `SineTable`, `CosineTable`: 256 steps, signed bytes |

Everything takes from the same 55 numbers, the floors of the Ancient Cave too ([cave.md](cave.md)). Only the shaking of the enemies in a fight has a shift register of its own (`RandomBit_Start` 97:B2FC).

## Text printing

`Print_Text` (80:8878) prints texts of menus, fights and the casino into a tile map, with 16 codes for numbers, names, conditions, places and colours: [formats/text.md](formats/text.md#texts-of-the-menus). Dialogues have an interpreter of their
own, `80:9D00` ([script.md](script.md)).

## Saved games

Four of `$800` bytes at 70:0000 (`saveFiles`).

| Byte | |
|---|---|
| 0 | state of the file; bits 0-3 are the same in all four |
| 1 | start value of the random numbers, below `$70` |
| 2-3 | sum of the words from byte 4 on, begun with `$6502`; each carry is added to the next one |
| 4-7FF | the data. To each byte a random number below `$FF` has been added |

`SaveFile_Save` packs place and party into `saveBuffer` (7E:3800, `Save_PackPlace`, `Save_PackParty` in bank 8E) and writes it; `SaveFile_Load` does the reverse. A file with a wrong sum is cleared at power-on.

## What nothing reads

`python tools/game/coverage.py` counts 10,214 bytes as "unread": what stands behind a name with `Unused_` and is no file of a codec. The pictures and palettes of this list are files, and the rests of a program lie in ranges that it counts as free.
The names are in `db/unreferenced.txt`.

- **Ends of the packed archive**: 90:FD37, 94:F17B, 97:FE66, A6:FB2D. The bytes look like the ends of packed blocks of an earlier archive. No place in them is the start of a block (tried at every byte), and they stand nowhere else in the ROM.
- **Rests of another version of the program** at 83:FD0B and 85:FAB6: code whose calls lead into the middle of instructions.
- **An older list of places** of the world map at 86:F3A4 with its lists of words.
- **Pictures**: 21 small frames (A1:8100), a monster with six frames (CF:E300) behind the end of the archive.
- **Palettes**: 12 ranges, most of them copies ([formats/colours.md](formats/colours.md)).
- **HDMA tables, curves and lists of the fights**: 85:9E25 to 85:A13F, 97:B2A8, 97:B307, 97:B518.
- Bytes behind tables: 770 that continue `World_Reciprocals` (86:D8B7), 256 at CF:EF00, 110 at the end of bank CF, else 1 to 12.

How they were looked for: every address in an instruction, pointer or table of the database; every three bytes in the ROM that would be a long address into the range, and every two bytes that would be one in code of the same data bank;
the lists of the codecs. That does not exclude a reader that reckons its address from parts.

Ten free places in the banks 80 to 86 and 8E (7,045 bytes: 80:FC1A, 8E:A89E and 8E:E7C0, and the ends from 81:FD04, 82:FFB7, 83:FFBA, 84:FD41, 85:FEB2, 86:FC17 and 8E:FD2E on) hold what an erased chip holds: no pattern, `$AA` more often than
anything else. The 842 bytes at A5:DBB6 are 0.

## Faults of the original

- The loop that should clear 7E:0000-DFFF at a reset ends after its first round; only 7E:DFF8-DFFF are cleared (80:81E2).
- The colours are "cleared" with 512 bytes of the program (80:8211), because the DMA does not stand still at its source. The picture is off.
- `SaveFile_Clear` clears the wrong part of `saveBuffer` for the files 1 to 3; as they are marked empty this has no effect.
- `Math_AngleTo` (85:DAC7): at exactly 45 degrees it reads the byte behind its table and is wrong by an eighth of a turn, and it keeps an old value in `$5A` when y is not negative.
- `Chests_CountLeft` exchanges two registers, so the count of the chests left can be that of another place.
- `Camera_PlaceAtStart` takes the place of person 0 as the aim, whoever was asked for.
