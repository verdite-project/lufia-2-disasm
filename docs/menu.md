# The menus and the title

Code: module `menu` (bank 82, 86:8B1C-919E, texts and tables at 8E:C37D-EA00) and module `title` (86:8000-8B1C). The tables as files: [formats/menu.md](formats/menu.md); the
texts: [formats/text.md](formats/text.md); items, spells, shops and capsule monsters: [formats/stats.md](formats/stats.md). The menus in a fight and the casino have code of their own.

| File | What is in it |
|---|---|
| `menu/window.s` | the switch, copies to VRAM, background, windows |
| `menu/list.s`, `cursor.s`, `scroll.s` | rows of items and spells; cursor, buttons, scroll bar; maps, HDMA and the gliding list in the NMI |
| `menu/draw.s`, `pages.s` | opening the menus, what the pages have in common; windows, cursors and texts of each page |
| `menu/main.s`, `party.s`, `equipment.s`, `settings.s` | main page, items, key items, warp; state, spells, order; equipment; settings |
| `menu/capsule.s`, `feeding.s`, `growth.s`, `change.s` | page of the capsule monster; food; levels; change of the form |
| `menu/shop.s`, `service.s`, `bag.s`, `info.s` | shops; files, priest, names, save RAM; bag and heroes; what a thing does |
| `menu/screen.s`, `data.s`, `texts.s` | registers, tiles, colours, sprites; tables; texts |
| `menu/colors.s`, `cursors.s`, `glow.s`, `key_items.s`, `wishes.s` | tables in other banks |

```
python tools/show.py --modules
python tools/game/menuplay.py pages         opens every page below; the routine in the table has to run while it is open
```

## The way through a page

There is no table of states: a page is a routine that opens its screen, asks for a button, does something and asks again, until B. What it calls is again a page or a list.

```
Menu_Open (82:9A4E)      screen, tiles, colours, the hook of the NMI
  Menu_Run (82:A432)     the main page: Menu_WaitKey, then by the button
    Menu_OpenPage (82:A4BE), table Menu_Pages: the page at the cursor
      ItemPage_Run ...   its choices, its list, a hero, the window with a description
```

**The switch** (`Menu_Switch`, 82:8028): `jsr Menu_Switch` with the case in A, and behind it in the ROM the addresses of the cases as words. The routine takes the return address from the stack,
reads word A behind it and jumps there. So the `rts` of a case leaves the routine that holds the switch, and no code comes behind the table. There is no check of the number: a case that the table does not have takes
the bytes behind it for an address. Twenty places use it (`grep -c "jsr Menu_Switch" build/<name>/src/menu/*.s`).

**Buttons.** The NMI (80:8703) reads the pad and repeats held buttons: masks at 7E:0562 (A, X, L, R) and 7E:0563 (B, Y, Select, Start, arrows) say which; the first repeat comes after 16 frames, then one every 4. The menus use $30 (L, R)
and $0F (arrows). `Pad_ReadNew` (82:8B4B) takes the new ones. `Menu_WaitKey` (82:8B08) draws frames until one does something and gives a number:

| A | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | $0A, $0B |
|---|---|---|---|---|---|---|---|---|---|---|
| | moved | A | B | X | Y | L | R | Start | Select | the list has to go up, down |

**Cursors.** 35 records in `Cursor_Records`, loaded by `Cursor_Open` (82:891E) into the cells of one of the sprites from 5 on, so that several may be on the screen at once (choices, list, hero). `Cursor_Step` (82:8720) moves it: at an edge it comes in
again on the other side, except in a list. `cursorPlace` (7E:14B3) = row × columns + column. `Cursor_SetLook` (82:895B) lets it point, blink or lie. `CursorPlaces_Keep` and `CursorPlaces_BringBack` (8E:E710, 8E:E751) keep the places between two visits if the settings
ask for it.

**Windows.** `Window_Draw` (82:810E): A = row × 64 + column × 2, X = columns × 256 + rows. It writes frame and inside into the map in work RAM only. Text comes from `80:8878`: Y and $5F the text, X the place; most texts tell their place themselves.
The three layers are windows (map 7E:2000, VRAM $0000), background (7E:2800, $0400) and text (7E:3000, $0800).

**Rows of the text** lie 16 points apart in the map and closer on the screen: `Menu_SetTextRows` (82:93F6) puts one of 17 HDMA tables at 7E:80C0, and channel 4 scrolls the text layer band by band. A list glides by changing its part of that table
(`ScrollList_StepHdma`, 82:8E12), 3 points a frame.

**To VRAM.** Everything goes in the NMI. A page only asks:

| Cell | Asks for |
|---|---|
| `mapsAskedNow`, 7E:0074 | whole maps: bit 7 windows, 5 background, 3 text |
| `mapsAsked`, 7E:1568 | the same for the title, whose maps are at VRAM $1000, $1400 and $1800 (`Vram_SendMaps`, 82:8D44). In both cells the bit below each of the three sends its map in every frame |
| 7E:0072, `colorsAsked` 7E:0073 | sprites, colours |
| 7E:0075-0078 with 7E:0079-0080 | DMA with a source of its own (`Vram_Copy`, 82:8044, waits until it is done) |
| `hdmaAsked`, 7E:1565 | HDMA: copy a table, switch the channels on, add layers |
| `scrollAsked`, 7E:1566; `popupsMove`, 7E:1567 | the list glides; numbers jump |

The last two rows are looked at by `Menu_Nmi` (82:939C), which hangs in the hook of the NMI (7E:0068, its bank at 7E:006A; none if that is 0) from `Screen_StartMenus` to `Screen_StopTransfers`.

## The pages

| Page | Routine | Opened by |
|---|---|---|
| main page | `Menu_Run` 82:A432 | X on the map or the world map |
| items | `ItemPage_Run` 82:A658, list `ItemList_Run` 82:A711, order `Bag_Sort` 82:A9B5 | main page, 0 |
| state | `StatusPage_Run` 82:B2FE | 1 |
| spells | `SpellPage_Run` 82:B370, then `ItemPage_Run` | 2 |
| order of the party | `PartyPage_Run` 82:B67C | 3 |
| capsule monster | `CapsulePage_Run` 82:BFC5; food `FeedPage_Run` 82:C0AC; form `FormPage_Run` 82:C170 | 4, only with a monster |
| settings | `SettingsPage_Run` 82:BF13 | 5 |
| equipment | `EquipPage_Run` 82:B7B2 | 6 |
| scenario, the key items | `KeyItemPage_Run` 82:A88E | 7 |
| places for a warp | `PlacesPage_Run` 82:AF8E | an item or spell for it |
| what a thing does | `Info_Show` 82:FD81 | X in a list |
| a found thing, the bag is full | `FoundItem_Run` 82:B104 | service 4 |
| shop | `Shop_Open` 82:D69C, choices `ShopPage_Run` 82:DA8F, list `ShopList_Run` 82:DB15 | script command 18 |
| files | `FilePage_Run` 82:E941 | service 0 |
| a name | `NamePage_Run` 82:EBF2 | service 1 and 3, a new game |
| priest: save, cure, take a curse away | `PriestPage_Run` 82:E95D | service 2 |
| save | `SavePage_Run` 82:EAF4 | service 5, the priest |
| clear the save RAM | `ErasePage_Run` 82:EE28 | service 6 |
| report of the game | `ReportPage_Run` 8E:E5EF | service 7 |
| title | `Title_Run` 86:8000 | script command `scene`, number other than 2 |

An inn has no page: the night is script command 17 ([script-commands.md](script-commands.md)). The church is the priest's page.

## In and out

**From the map** (8E:B000): the picture goes dark, the hook of the NMI is cleared (7E:006A = 0), the masks of the repeat are set, `Menu_Open` is called, and behind it the map is loaded anew. `menuResult` (7E:09C9) tells what has to happen then:
1 a warp to `warpTarget`, 2 out of the dungeon, 3 the room begins anew. From the world map: 86:9ADB. 7E:09A7 can forbid the warp (bit 4) and the way out (bit 3) for a map.

**From scripts** and from the engine: a shop by command 18 (numbers from $F0 are the casino's); everything else by `Menu_Service` (82:E746) with a number at 7E:0030 and an argument at 7E:0031:

| Number | What | Called from |
|---|---|---|
| 0 | files | the start of the game, 83:ACEF |
| 1 | a name for the hero 7E:0031 | the main page and the page of the capsule monster |
| 2 | priest | command 19 |
| 3 | a capsule monster joins | command 81 |
| 4 | puts a thing into the bag; the page only if there is no room. Argument not 0: it must not be left | commands 20 and 21, chests (8E:C2F0), the Ancient Cave |
| 5 | save | 83:8386 |
| 6 | clear the save RAM | reset with Select and Start held (80:80C9) |
| 7 | the report; with argument 0 it is never left | command BB |
| 8 | the values of the party anew, no page | the Ancient Cave |

The caller makes the screen dark before and loads the map again behind (`Script_ReloadMap`).

**From a fight** nothing of this is opened: a fight has its own lists (module `battle`). It calls the growth of the capsule monster: `Capsule_LearnAfterFight` (82:CD1F) and `Capsule_LevelUp` (82:CD83) from the results (81:DC4F, 81:DCBE).

**For the makers of the game**: `Debug_Menu` (85:8045, module `field`), flags and variables of the events, tiles of the sprites, and X with L held on the main page (`Debug_MenuKeys`, 82:A4F0). They need `debugMode` (7E:057C), which reset clears; the only code that sets it, 8E:B0E0,
is called by nothing.

## Title

`Title_Run` unpacks tiles (packed blocks 643 to 645) and maps (646 to 648). Layer 3 is 64 columns wide and gets a new column each 8 points (`Title_FeedColumn`). Each layer is cut into bands with speeds of their own, HDMA scrolls them. Three lights go round
centres on ellipses; a second angle is their distance, by which their size and speed change; each leaves a trail of 24 points. The long course shows three lights one by one, then three together, then one that ends it; the short one has one light. A, B or Start ends it.

## Capsule monsters

**Food** (`Capsule_Feed`, 82:C683). The monster eats if it has the form it has reached, and that is not the fourth or the fifth. Its `growth` goes to 32, then the form changes, growth is 0 and the level of the wishes goes to `wishStart` of the form.

- Item 53: growth + 8.
- The fruit of its kind: growth + 1, and the level of the wishes back to the start.
- A thing with a price of 200 or more: its class is the first of `foodPrices` that is not below the price. If the class is not below the wish level, growth goes up by `growthForm`(form)[class / 4], three times that if the thing was wished for, and the class is the new
  level. If the class is below, the level goes down by one, unless the lower one would give nothing in this form.
- Anything cheaper is eaten and lowers the level in the same way.
- Things that must be kept (flag $20) are refused. When the monster does not eat, the item that leads its kind to the fifth form, and the fruit that leads back, still work (`Capsule_UseChangeItem`, 82:CC58).

**Values** (`Capsule_SetValues`, 82:D283) come from sums of growth by level, `Capsule_SumGrowth` (82:D31C); **exp for the next level** (`Capsule_SetNextExp`, 82:CE52) and the formula: [battle.md](battle.md). After a won fight a monster learns with chance 1/8 one of its three
skills, taken by chance, if the kind and form have it.

The Ancient Cave takes all monsters back to level 1 and form 1 (`Capsule_ResetForCave`, 82:C2FD). `Capsule_ClearProgress` (82:C37B) clears 20 bytes for growth and skills where 22 are used, so the seventh kind keeps its learned skills there: a fault of
the original, read from the code only.

```
python tools/game/menuplay.py capsules      7 kinds in 5 forms at 16 levels, 48 won fights, 13 meals, each against the rule: 0 differ
```

## Faults of the original

- **Settings, Left on the fourth line** (sound) **can spoil the last hero of the party.** The switch for Left has three cases (82:BF52), and the fourth word is code. The number of `SpellList_Sort` (82:B3AD) comes out. That routine
  puts the 36 bytes at `heroPtr` in order, taking them for spells: those that can be cast in the menu to the front, `$FF` to the end. But while the settings are open `heroPtr` is not at the spells of a hero, it is at the start of the
  record of the last one in the party, where the main page left it. So name, level, state, HP and MP are sorted. A byte that is the number of such a spell goes to the front, and all before it move on by one: with level 25 to 30 or
  36 to 38 the level becomes 0 and the name begins with a strange letter; an "e" in the name goes to its front. HP or MP with such a byte push the level into the state. Often there is no such byte and nothing changes; numbers from 40 on
  are no spells, and for them other bytes of the ROM or of work RAM decide. The changed values stay and go into a saved game. Behind it the list of the bag is drawn over the page and the main page is in charge again: B closes the menu.
  In a ROM whose code has moved the word is another one. `python tools/game/menuplay.py settings` shows it with a last hero of level 30.
- Layout 5 of the text rows has no end of its table. Nothing uses it.

## Moved code

```
python tools/build.py --build-dir build/x --shift shuffle=1,areas=BANK_82+BANK_85+BANK_86+BANK_8E
python tools/game/menuplay.py moved --rom build/x/lufia2.sfc
```

Buttons by chance on every page of the main menu, in two shops, at the priest and in the title: video memory, sprites and colours are the same as in the original after every second button.
