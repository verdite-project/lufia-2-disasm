# Palettes

Codec `tools/formats/colours/`, ranges `db/assets/colours.txt`, files `assets/colours/`: the palettes that lie in the ROM as they are and that no other
codec has. Those of the maps, the backgrounds of the fights, the persons, the enemies and the casino are with the pictures they belong to.

```
python tools/formats/colours/cli.py extract
python tools/formats/colours/cli.py verify        both ways in a fresh directory, compared with the ROM
python tools/formats/colours/cli.py errors        wrong files must give their messages
python tools/game/pictureproof.py play            changed palettes in the running game, beside the original
```

A file `.gpl` is a palette for GIMP, Inkscape, Aseprite and others: a line for each colour, red, green and blue from 0 to 255 and the number of the
colour where the game puts it. The console has 32 steps for each: 0, 8, 16 ... and values between are rounded down to them. A palette is 16 colours; the first of each is not drawn. A
file keeps its number of lines.

| File | Range | Used for | Reader |
|---|---|---|---|
| `animations` | 96:8000 +$5C0 | 46 palettes of the animations of a fight; the commands `colors`, `colors1`, `colors9` and `colors10` name one | `Anim_LoadColors` 81:912C |
| `heroes` | 97:CCF8 +$40 | two palettes for the heroes in fights and menus | `Colors_LoadHeroes` 85:8AAF, `Palette_LoadHeroes` 86:911F |
| `battle_marks` | 97:CD38 +$20 | signs above the fighters, the signs of the choice | `Battle_SetupScreen` 81:851E |
| `capsules` | 97:D258 +$460 | 35 palettes: seven capsule monsters, five stages each | `CapsulePicture_Load` 81:BC55, `Palette_LoadCapsule` 82:CF72 |
| `battle_windows`, `battle_orders`, `battle_letters` | 97:FDE6, FE06, FE46, +$20 each | windows of a fight | `Battle_SetupScreen`, `Orders_ChooseAction`, `Battle_AskOrders` |
| `menu`, `menu_windows`, `menu_found`, `menu_sprites` | 9F:8200 +$40, 9F:8040 +$C0, 9F:8420 +$20, 9F:8100 +$80 | menus: main page, windows, the page of a found item, sprites | `Palette_Load...` 86:90C0 to 86:911F |
| `menu_glow`, `menu_stars` | 9F:8360, 9F:8380, +$20 each | change of a capsule monster | `CapsuleChange_OpenGlow` 82:C85A, `Stars_Open` 82:D4EE |
| `title`, `title_sprites` | A6:B000, B100, +$100 each | title screen, background and sprites | `Title_LoadColours` 86:8157 |
| `world_shadow` | A6:C000 +$20 | the last palette of the sprites on the world map | `World_LoadColors` 86:CD91 |
| `field_windows` | A6:FB0D +$20 | text windows on maps | `Field_Reset` 83:B062 |
| `unused_...` | 12 ranges, 2,912 bytes | nothing reads these. Most are copies of others | |

`96:FE3C` and `97:FC40` hold the same 128 colours.

`pictureproof.py` has seen changed colours of `animations`, `heroes`, `battle_marks`, `battle_windows`, `battle_letters`, `menu`, `menu_windows`, `menu_sprites`, `title`, `title_sprites` and `field_windows` in the game;
its `control` shows that each of the comparisons fails without a change. `capsules`, `battle_orders`, `menu_glow`, `menu_stars`, `menu_found` and `world_shadow` have not been tried.
