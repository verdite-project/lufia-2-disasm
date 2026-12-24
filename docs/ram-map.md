# Map of work RAM

Written by `python tools/game/maps.py`; `make check` compares it with the database.

The cells and tables with a name, from `db/modules/*/ram.txt`. A place may have several names: menus, fights, maps, the world map and the casino use the same memory one after the other, and "where" says in which code a name holds. Single cells are only counted here; `python tools/show.py 7E:0A8D` tells who uses one.

| Area | Names | Bytes with a name |
|---|---|---|
| direct page, from 7E:0000 | 159 | 172 |
| low work RAM, from 7E:0100 | 696 | 7,454 |
| 7E, from 7E:2000 | 220 | 46,293 |
| 7F, from 7F:0000 | 261 | 63,500 |
| save RAM, from 70:0000 | 1 | 8,192 |

## Tables and buffers of 16 bytes or more

| Place | Bytes | Name | Module | Where | |
|---|---|---|---|---|---|
| 7E:0100 | $200 | `spriteTable` | field |  | 128 sprites of the hardware, 4 bytes each |
| 7E:0300 | $20 | `spriteTableHigh` | field |  |  |
| 7E:0320 | $200 | `colors` | field |  | copy of the palettes; the sprites have the second half |
| 7E:04A0 | $20 | `spriteColors1` | menu | title |  |
| 7E:04C0 | $20 | `spriteColors2` | menu | title |  |
| 7E:04E0 | $20 | `spriteColors3` | menu | title |  |
| 7E:0500 | $20 | `spriteColors4` | menu | title |  |
| 7E:0521 | $37 | `randomNumbers` | cave |  | taken one after the other and mixed when all are used up |
| 7E:0594 | $10 | `bgScroll` | field |  | x and y for BG1 to BG4, for the NMI |
| 7E:0594 | $10 | `scrollValues` | menu | menu,title | words for the registers BG1HOFS to BG4VOFS |
| 7E:05C2 | $10 | `frameSource` | actor |  | pictures for the NMI, up to 8: address, bank, target, bytes; address 0: done |
| 7E:05D2 | $28 | `personLook` | script |  |  |
| 7E:05FA | $28 | `personNumber` | script |  | by slot; $FF: free. 0-6 heroes, 7 capsule monster, $10-$4F travelling persons, $50 and up the map's |
| 7E:0622 | $28 | `personFlags` | script |  | bit 0 stopped, 1, 2 not to be seen, 3 walks, 7 on a path |
| 7E:064A | $20 | `effectMode` | actor |  | bits 0, 1 mirrored, 2 not to be seen, 3 it waits as the enemies do, 4 a pause after each move, 5 its picture is asked for, 6 it may move, 7 there is one |
| 7E:066A | $28 | `personHeading` | script |  |  |
| 7E:0692 | $28 | `personFacing` | script |  | 0 down, 2 left, 4 up, 6 right |
| 7E:06BA | $28 | `personX` | script |  | in tiles |
| 7E:06E2 | $28 | `personY` | script |  |  |
| 7E:070A | $28 | `personBehaviour` | script |  |  |
| 7E:0736 | $28 | `personState` | field |  | bit 2: hit by a shot, 4: the party has just escaped from it, 5: beaten |
| 7E:077E | $20 | `flags` | script |  | 256 flags of the story, bit n % 8 of byte n / 8 |
| 7E:079E | $10 | `eventVariables` | script |  | 14 of them are used |
| 7E:081E | $40 | `travellerNumber` | actor |  | persons that go from map to map; $FF: none. The last place of the four arrays is the waiting boat: y, map, x, look |
| 7E:085E | $40 | `travellerMap` | actor |  |  |
| 7E:089E | $40 | `travellerPlace` | actor |  | row of the table of the persons; $FF: none |
| 7E:08DE | $40 | `travellerLook` | actor |  |  |
| 7E:092B | $10 | `eggChests` | field |  | eight chests with a dragon egg: words, chestBit and chestBitHigh |
| 7E:093B | $20 | `openChests` | field |  | one bit for each treasure chest of the game |
| 7E:097B | $20 | `mapsSeen` | field |  | one bit for each map |
| 7E:0A8D | $C0 | `bag` | battle |  | 96 words: the item in bits 0-8, how many in bits 9-15 |
| 7E:0B84 | $49 | `itemFields` | packing | 81:F194-81:F2E7 |  |
| 7E:0BAD | $532 | `heroes` | battle |  |  |
| 7E:10DF | $BE | `capsuleFighter` | battle |  |  |
| 7E:119D | $3B | `capsuleBlock` | menu | menu | the capsule monsters of the saved game |
| 7E:11D8 | $30 | `spriteShown` | menu | menu |  |
| 7E:11D9 | $10 | `frameBank` | actor | 83:8000-84:0000,84:8193-84:8204 |  |
| 7E:11E9 | $10 | `frameTarget` | actor | 83:8000-84:0000,84:8193-84:8204 |  |
| 7E:11F9 | $10 | `frameSize` | actor | 83:8000-84:0000,84:8193-84:8204 |  |
| 7E:1208 | $30 | `spritePicture` | menu | menu | number of the animation |
| 7E:120F | $20 | `letterDots` | battle | battle | a letter of the line, in two halves when it is moved by 4 dots |
| 7E:1238 | $30 | `spriteBank` | menu | menu |  |
| 7E:123C | $10 | `screenValues` | battle | battle | for W12SEL to WOBJLOG, TM to CGWSEL, CGADSUB and COLDATA |
| 7E:124F | $2C | `listedY` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1268 | $30 | `spriteKindLow` | menu | menu | its set of animations |
| 7E:1269 | $2F | `message` | battle | battle |  |
| 7E:127B | $2A | `listedCells` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1291 | $28 | `personForm` | actor |  | bits 0-2 free moves that are left, 3 and 4 kind of its frames, 5-7 voice |
| 7E:1298 | $30 | `spriteKindHigh` | menu | menu |  |
| 7E:12A5 | $40 | `spriteFrames` | worldmap | 86:919E-86:F3A4 | frames whose tiles are in VRAM: 8 of 32 x 32, 16 of 16 x 16, 8 of 16 x 32 |
| 7E:12B3 | $30 | `colorsFrom` | battle | battle | 3 bytes for each row: address and bank of its colors |
| 7E:12B9 | $78 | `personSheet` | actor |  | address of the pictures, three bytes |
| 7E:12C8 | $30 | `spriteListLow` | menu | menu | its animation: a list of pictures |
| 7E:12E3 | $10 | `bobPrograms` | battle | battle | numbers for the NMI; $FF: none |
| 7E:12E5 | $40 | `spriteFrameUses` | worldmap | 86:919E-86:F3A4 |  |
| 7E:12F8 | $30 | `spriteListHigh` | menu | menu |  |
| 7E:1325 | $40 | `spriteFrameTiles` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1328 | $30 | `spriteFrameLow` | menu | menu | the picture that is shown |
| 7E:1331 | $50 | `personVram` | actor |  | words |
| 7E:1358 | $30 | `spriteFrameHigh` | menu | menu |  |
| 7E:1363 | $32 | `listPlaces` | battle | battle | 7 bytes for each of the party: top and pointer of the three lists, the last target |
| 7E:1367 | $40 | `newFrame` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1381 | $50 | `personSendSize` | actor |  | words |
| 7E:1388 | $30 | `spriteX` | menu | menu |  |
| 7E:1399 | $41 | `heroSprites` | battle | battle |  |
| 7E:13A7 | $40 | `newFrameTarget` | worldmap | 86:919E-86:F3A4 | first how many sprites show it, then the address in VRAM |
| 7E:13B8 | $30 | `spriteXHigh` | menu | menu |  |
| 7E:13D1 | $50 | `personFrames` | actor |  | words, one of FrameTables |
| 7E:13DA | $5A | `enemySprites` | battle | battle |  |
| 7E:13E7 | $40 | `newFrameFirst` | worldmap | 86:919E-86:F3A4 | first and last of the sprites that show it, linked by sameFrame |
| 7E:13E8 | $30 | `spriteY` | menu | menu |  |
| 7E:1418 | $30 | `spriteYHigh` | menu | menu |  |
| 7E:1427 | $40 | `newFrameLast` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1434 | $41 | `markSprites` | battle | battle |  |
| 7E:1448 | $30 | `spriteStep` | menu | menu | place in the animation |
| 7E:1469 | $27E | `worldSprites` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1471 | $28 | `drawnHeading` | actor |  | for which the picture was sent; $FF: send it |
| 7E:1478 | $30 | `spriteTime` | menu | menu | frames that are left |
| 7E:1479 | $14 | `marks` | battle | battle | 4 bytes for each of the party and the capsule monster: shown, statuses, clock, picture |
| 7E:1499 | $4D | `fighterClocks` | battle | battle | 7 bytes for each of the party, the capsule monster and the enemies; the last counts the rounds of a mirror |
| 7E:1499 | $20 | `ringItems` | actor |  | words, the tools that the party has |
| 7E:14B9 | $20 | `ringTools` | actor |  | the same, from the tool in the hand on |
| 7E:14D9 | $20 | `ringTilt` | actor |  |  |
| 7E:14E6 | $42 | `partyTimers` | battle | battle | 6 for each of the party and the capsule monster; those of the enemies behind them are counted down and not used |
| 7E:14F9 | $20 | `ringTurn` | actor |  |  |
| 7E:1519 | $20 | `ringPointX` | actor |  | radius times cosine of the angle |
| 7E:1539 | $20 | `ringPointY` | actor |  | and sine |
| 7E:1559 | $20 | `effectRing` | actor |  | number of the ring to which an effect belongs; $FF: none |
| 7E:1579 | $20 | `ringRadius` | actor |  | twice the pixels |
| 7E:1587 | $10 | `bandFraction` | title | title | scroll of each band in 1/256 |
| 7E:1597 | $10 | `bandScroll` | title | title |  |
| 7E:1599 | $20 | `ringAngle` | actor |  |  |
| 7E:15A7 | $10 | `bandScrollHigh` | title | title |  |
| 7E:15B9 | $20 | `ringFlags` | actor |  | bit 0 reckon the place, 1 the point too, 2 the effect ends when the radius rests, 3 it may shrink to 0 |
| 7E:15C7 | $24 | `spriteLists` | battle | battle | heroes, capsule monster, signs, enemies, pointer, three of an animation, one that is not used |
| 7E:15D9 | $20 | `ringRadiusSpeed` | actor |  | upper half: signed step, lower half: frames between two |
| 7E:15F9 | $20 | `ringRadiusClock` | actor |  |  |
| 7E:1619 | $20 | `ringRadiusAim` | actor |  | bit 7: there is one |
| 7E:161B | $474 | `enemies` | battle | battle |  |
| 7E:1639 | $20 | `ringTiltSpeed` | actor |  |  |
| 7E:1659 | $20 | `ringTiltClock` | actor |  |  |
| 7E:1679 | $20 | `ringTiltAim` | actor |  |  |
| 7E:1699 | $20 | `ringTurnSpeed` | actor |  |  |
| 7E:16B9 | $20 | `ringTurnClock` | actor |  |  |
| 7E:16D9 | $20 | `ringTurnAim` | actor |  |  |
| 7E:16E8 | $14 | `cycles` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1718 | $383 | `matrixTableAB` | worldmap | 86:919E-86:F3A4 | HDMA for M7A and M7B |
| 7E:1A8F | $60 | `transfers` | battle | battle |  |
| 7E:1A9B | $383 | `matrixTableCD` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1AEF | $28 | `hdmaSetups` | battle | battle |  |
| 7E:1B17 | $40 | `effects` | battle | battle |  |
| 7E:1B8C | $24 | `turnList` | battle | battle | 12 times bit mask and speed; $FF for one who has died |
| 7E:1E2F | $21 | `fogLines` | worldmap | 86:919E-86:F3A4 |  |
| 7E:1E50 | $18 | `circles` | worldmap | 86:AEB1-86:CC3C |  |
| 7E:1E58 | $58 | `titleLetters` | worldmap | 86:E8CE-86:EA43 | four bytes for each: place now, place at rest |
| 7E:1E68 | $5A | `rings` | worldmap | 86:AEB1-86:CC3C |  |
| 7E:1EC2 | $60 | `sparks` | worldmap | 86:E71E-86:E8CE |  |
| 7E:2000 | $800 | `tableMap` | casino | casino | map of layer 1 |
| 7E:2000 | $800 | `windowMap` | menu | menu,title |  |
| 7E:2000 | $20 | `sentDrums` | sound | 80:941A-80:9528 | samples that a drum note of this song has sent already |
| 7E:2022 | $50 | `songHeader` | sound | 80:941A-80:9528 |  |
| 7E:2800 | $800 | `backgroundMap` | menu | menu,title |  |
| 7E:2800 | $800 | `tableBackground` | casino | casino | map of layer 2 |
| 7E:3000 | $800 | `tableTextMap` | casino | casino | map of layer 3 |
| 7E:3000 | $800 | `textMap` | menu | menu,title |  |
| 7E:3800 | $800 | `saveBuffer` | system | 80:9037-80:91DF,8E:B993-8E:BA81 | a saved game as it is, without the random numbers |
| 7E:3800 | $800 | `tableUnusedMap` | casino | casino |  |
| 7E:3800 | $800 | `wideMap` | menu | title |  |
| 7E:4000 | $4000 | `attributeMap` | field |  | one byte for each cell of the main layer (Map_BuildAttributes) |
| 7E:4000 | $2000 | `casinoBuffer` | casino | casino | a block of the archive is unpacked here; in the slot machines later the lines of the fixed colour |
| 7E:4000 | $200 | `scrollLines` | battle | battle | for HDMA, a word for each line: scroll of a layer, or a window |
| 7E:4200 | $200 | `windowLines` | battle | battle | for HDMA, two bytes for each line: left and right edge of a window, or a scroll |
| 7E:4400 | $200 | `waveLines` | battle | battle | scroll of the waves of the background |
| 7E:4600 | $200 | `circleLines` | battle | battle | half the width of the circle for each line |
| 7E:4800 | $20 | `capsuleColors` | battle | battle |  |
| 7E:4820 | $A0 | `enemyPictureColors` | battle | battle | 32 bytes for each kind |
| 7E:48C0 | $50 | `heroSpriteList` | battle | battle | 5 bytes for each sprite, as the next |
| 7E:4910 | $2D | `capsuleSpriteList` | battle | battle |  |
| 7E:493D | $19 | `markSpriteList` | battle | battle |  |
| 7E:4956 | $168 | `enemySpriteList` | battle | battle |  |
| 7E:4ABE | $78 | `pointerSpriteList` | battle | battle |  |
| 7E:4B36 | $14 | `emptySpriteList` | battle | battle | nothing writes it |
| 7E:4B4A | $3C0 | `animSpriteLists` | battle | battle | three with 64 sprites each, for the layers |
| 7E:4F0B | $84 | `shownResults` | battle | battle |  |
| 7E:4F8F | $528 | `animTracks` | battle | battle | 30 times the first $2C bytes of AnimThread |
| 7E:54B7 | $B40 | `animSprites` | battle | battle |  |
| 7E:6000 | $1800 | `creditsTiles` | text | 8E:B2EE-8E:B5FB | letters and pictures, 2 bpp made to 4 bpp |
| 7E:605E | $800 | `keptCells` | casino | casino | what the open windows cover |
| 7E:6860 | $3C | `pickRecords` | casino | casino |  |
| 7E:68D8 | $100 | `pickTemplate` | casino | casino | the choice that is opened next |
| 7E:7000 | $3C | `ballPlaces` | casino | 84:C826-84:DA9B | 25 words: x, y in the drum |
| 7E:7006 | $AE | `reelStrips` | casino | 84:DA9B-84:F922 | three strips of 29 words |
| 7E:7006 | $30 | `cardTiles` | casino | 84:A705-84:C826 | 4 x 6 words, the card that is drawn next |
| 7E:7036 | $68 | `cardDeck` | casino | 84:A705-84:C826 | 52 words: rank 1 to 13, suit 0 to 3 in the high byte |
| 7E:703C | $3C | `ballSpeeds` | casino | 84:C826-84:DA9B | 25 words: pixels to the side in a frame |
| 7E:7078 | $3C | `ballFalls` | casino | 84:C826-84:DA9B | 25 words: twice the pixels down in a frame |
| 7E:709E | $28 | `cardHands` | casino | 84:A705-84:C826 | four hands of five words; the player first, in blackjack the dealer last |
| 7E:70B4 | $50 | `symbolTiles` | casino | 84:DA9B-84:F922 | ten symbols of four sprites |
| 7E:70B8 | $32 | `bingoBoard` | casino | 84:C826-84:DA9B | 25 words: number 0 to 24; high byte: $08 open, $14 hit, $18 hit by a bonus ball |
| 7E:70EA | $32 | `numberCells` | casino | 84:C826-84:DA9B | for each number twice its cell |
| 7E:7104 | $20 | `lampPlaces` | casino | 84:DA9B-84:F922 | eight lamps: tiles, place in the map; five for the lines, three for the reels |
| 7E:711C | $32 | `cellBlocks` | casino | 84:C826-84:DA9B | for each cell the block that can be turned, 1 to 4; 0: none |
| 7E:714E | $64 | `ballOrder` | casino | 84:C826-84:DA9B | words: the balls of a game, drawn from place 13 down to 1; 14 the ball of chance |
| 7E:7150 | $12 | `shownSymbols` | casino | 84:DA9B-84:F922 | words: middle, upper, lower row of each reel; symbol + 1 |
| 7E:71B2 | $18 | `lineSums` | casino | 84:C826-84:DA9B | words: rows, columns, both diagonals; the high bytes of the cells |
| 7E:71C2 | $1C | `codeButtons` | casino | 84:DA9B-84:F922 | the last buttons pressed on the help pages |
| 7E:8000 | $C0 | `bagCopy` | menu | Bag_Copy,Bag_CopyBack |  |
| 7E:80C0 | $100 | `bandsTable1` | menu | title |  |
| 7E:80C0 | $100 | `textRowsTable` | menu | menu | HDMA table for the scroll of the text |
| 7E:81C0 | $100 | `bandsTable2` | menu | title |  |
| 7E:81C0 | $100 | `screenTable` | menu | menu | HDMA table of channel 5 |
| 7E:82C0 | $100 | `bandsTable3` | menu | title |  |
| 7E:83C0 | $800 | `windowMapKept` | menu | menu |  |
| 7E:8BC0 | $800 | `textMapKept` | menu | menu |  |
| 7E:93C0 | $10D8 | `gameKept` | menu | Game_Keep,Game_BringBack | 7E:0100 to 11D7 |
| 7E:93C0 | $1000 | `mapUnpacked1` | title | title | packed block 646 |
| 7E:93C0 | $24 | `spellsKept` | menu | SpellList_Sort |  |
| 7E:93C0 | $10 | `shopListPtrs` | menu | Shop_AddList,Shop_SelectList | address of each list of the shop |
| 7E:93C4 | $3C | `placeNumbers` | menu | PlacesPage_Run,Places_List |  |
| 7E:93D0 | $10 | `shopListLengths` | menu | Shop_CountGoods,Shop_CountSpells,Shop_ListSold,Shop_SelectList |  |
| 7E:93E0 | $400 | `ownedCounts` | menu | BuyWindow_Open,List_DrawGoods |  |
| 7E:93E4 | $24 | `spellsKept2` | menu | SpellList_Sort |  |
| 7E:9400 | $3C | `placeTargets` | menu | PlacesPage_Run,Places_List |  |
| 7E:943C | $3E | `placeNames` | menu | List_DrawPlaces,Places_List |  |
| 7E:96C8 | $C2 | `sortList4` | menu | Bag_Sort |  |
| 7E:97E0 | $400 | `soldList` | menu | Shop_ListSold |  |
| 7E:9CD8 | $18 | `sortLengths` | menu | menu | length of each list of Bag_SortLists |
| 7E:9CF0 | $30 | `changeLine` | menu | CapsuleChange_DrawMasks |  |
| 7E:9CF0 | $30 | `wearableColours` | menu | menu |  |
| 7E:9D20 | $C00 | `changeMasks` | menu | CapsuleChange_DrawMasks | 64 lines of 48 bytes |
| 7E:A000 | $1000 | `screenBuffer` | casino | casino | the screens of the slot machines are unpacked here |
| 7E:A3C0 | $1000 | `mapUnpacked2` | title | title | packed block 647 |
| 7E:A498 | $15B | `soldThingsKept` | menu | Game_Keep,Game_BringBack |  |
| 7E:A5F3 | $48 | `fileSummaries` | menu | menu |  |
| 7E:A920 | $10 | `stars` | menu | menu |  |
| 7E:B3C0 | $1000 | `mapUnpacked3` | title | title | packed block 648 |
| 7E:C3C0 | $3C | `newColumn` | title | title |  |
| 7E:C400 | $48 | `lights` | title | title |  |
| 7E:C448 | $3CF | `lightSprites` | title | title | three lights, then three trails of 24 points |
| 7E:D000 | $200 | `foundChests` | field | DragonEggs_Hide,DragonEggs_PickChest | words as in eggChests; bit 15: taken |
| 7E:E000 | $100 | `foundText` | field | 8E:B5FB-8E:B7CD,8E:C1DE-8E:C338 |  |
| 7E:E100 | $80 | `spriteTiles` | actor |  | who has each square of video memory for sprites: slot + $80; 0: free |
| 7E:E200 | $90 | `drawKeys` | actor |  | words, y in the picture; the greatest first |
| 7E:E202 | $8E | `broughtThings` | cave | 84:878A-84:8BC7 | words |
| 7E:E300 | $90 | `drawSlots` | actor |  |  |
| 7E:F000 | $800 | `mapRecord` | field |  | copy of the record of the map: a word, 21 offsets of tables, the tables (docs/map.md) |
| 7E:F800 | $22 | `floorChestRows` | cave | 8E:B847-8E:B993 | table `chests` of the record: number, x, y, 1 red or 2 blue |
| 7F:0000 | $4000 | `worldTileMap` | worldmap | 86:919E-86:F3A4 | 128 x 128 tiles, the copy of the tile map in VRAM |
| 7F:4040 | $8000 | `worldBlocks` | worldmap | 86:919E-86:F3A4 | 128 x 128 words: blocks of 2 x 2 squares |
| 7F:B000 | $800 | `keptState` | cave | 84:878A-84:8BC7 | the state from before the visit |
| 7F:BF00 | $100 | `takenIn` | cave |  | words: which of the KeptThings the party took into the cave; 0 at the end |
| 7F:C000 | $1000 | `roomBits` | field |  | bits 12 and 13 of the cells of the main layer as the map has them |
| 7F:D100 | $14 | `logicFlags` | field |  | flags $00 to $9F; the first 32 stay from map to map, until the party is on the world map |
| 7F:D100 | $14 | `mapFlags` | menu | Debug_Change,Debug_ShowPage |  |
| 7F:D114 | $20 | `logicVariables` | field |  | variables $A0 to $BF; LogicCmd_Kind, LogicCmd_SlideUp and others leave their answer in $BF |
| 7F:D114 | $20 | `mapVariables` | menu | Debug_Change,Debug_ShowPage |  |
| 7F:D134 | $18 | `threadPlace` | logic |  | place of the next command, three bytes for each thread |
| 7F:D164 | $18 | `threadArguments` | logic |  | arguments 1, 2, 3, eight bytes for each |
| 7F:D1A3 | $40 | `areaLeft` | field |  | areas $E0 to $FA; right and bottom are the first column and row that do not belong to it |
| 7F:D1E3 | $40 | `areaTop` | field |  |  |
| 7F:D223 | $40 | `areaRight` | field |  |  |
| 7F:D263 | $40 | `areaBottom` | field |  |  |
| 7F:D2A6 | $E0 | `kindTraits` | field |  | by the kind of a metatile or a thing, from $10: bit 0 can be cut, 1 something happens in an explosion, 2 can be lifted, 3 can be pushed, 4 can be struck, 5 burns |
| 7F:D386 | $E0 | `kindTraits2` | field |  | bit 1 it stops what flies, 2 the hook holds on it |
| 7F:D400 | $800 | `windowTables` | worldmap | 86:919E-86:F3A4 | four HDMA tables, two for each window |
| 7F:D466 | $80 | `logicCalls` | logic |  | ten bytes for each call: depth * 16 + thread, 0: free; place behind it (3), four arguments, tested, answer |
| 7F:D4FA | $1E | `patchQueueSource` | field |  | address in the map of the layer |
| 7F:D51A | $1E | `patchQueueTarget` | field |  | address in video memory |
| 7F:D53A | $1E | `patchQueueRows` | field |  |  |
| 7F:D5DC | $C0 | `thingCells` | field |  | the cells that a thing covers, two words for each |
| 7F:D69C | $30 | `thingX` | field |  | things that lie on the map, up to 48; $FF: none |
| 7F:D6CC | $30 | `thingY` | field |  |  |
| 7F:D6FC | $30 | `thingKind` | field |  | number of its piece + $10 |
| 7F:D72C | $30 | `thingFigure` | field |  | slot of the person that moves in its place |
| 7F:D75C | $30 | `thingFlags` | field |  | bit 7: there is one, bit 0: lifted while the map under it changes |
| 7F:D78C | $80 | `pieceTile` | field |  | first sprite tile of a piece that can move |
| 7F:D80C | $80 | `pieceShape` | field |  | 2 * (width - 1) + height - 1 |
| 7F:D88C | $80 | `piecePalette` | field |  |  |
| 7F:D90C | $60 | `effectFrameSource` | actor |  | address of the frame, three bytes |
| 7F:D9CC | $20 | `effectFacing` | actor |  |  |
| 7F:DA2C | $20 | `effectValue` | actor |  | height of the floor; or the frame, or what happens to a thing |
| 7F:DA4C | $20 | `effectValue2` | actor |  | number of a picture |
| 7F:DA6C | $40 | `effectMove` | actor |  | x and y in a frame, signed bytes; of a ring: x of the centre, a word |
| 7F:DAAC | $40 | `effectMoveKept` | actor |  | what Effect_KeepSpeed keeps; of a ring: y of the centre |
| 7F:DAEC | $20 | `effectClock` | actor |  | frames until the picture changes while it waits |
| 7F:DB0C | $20 | `effectBits` | actor |  | bit 4 blinks, 5 its picture is its own, 6 everything waits for it, 7 a bomb |
| 7F:DB2C | $20 | `effectFrame` | actor |  |  |
| 7F:DB4C | $50 | `personWork` | actor |  | words for the motions: a square to go to, the number of rounds, a place in pixels |
| 7F:DB9C | $50 | `personWork2` | actor |  | the start of a loop, a place in pixels |
| 7F:DBEC | $50 | `personWork3` | actor |  | speed of a fall, offset x |
| 7F:DC00 | $200 | `dimmedColors` | worldmap | 86:919E-86:F3A4 | colours for the CGRAM that were made darker or lighter |
| 7F:DC3C | $50 | `personWork4` | actor |  | its growth, offset y |
| 7F:DC8C | $90 | `personShiftX` | actor |  | words: how far beside its place it is drawn; the 32 effects follow |
| 7F:DD1C | $90 | `personShiftY` | actor |  |  |
| 7F:DDAE | $90 | `personPixelX` | actor |  | words; the 32 effects follow on the 40 persons |
| 7F:DDAE | $80 | `circleWidths` | worldmap | 86:C358-86:C4E0 |  |
| 7F:DE00 | $100 | `lineColors1` | worldmap | 86:9537-86:95CA |  |
| 7F:DE3E | $90 | `personPixelY` | actor |  |  |
| 7F:DEEE | $60 | `effectPlace` | actor |  | next command of the effect, three bytes |
| 7F:DF00 | $100 | `columnTiles` | worldmap | 86:ACFE-86:AD82,86:CEF6-86:D1A1 |  |
| 7F:DFAE | $20 | `effectWait` | actor |  | frames |
| 7F:DFCE | $60 | `effectLoopPlace` | actor |  |  |
| 7F:E000 | $1000 | `worldParts` | worldmap | 86:919E-86:F3A4 | number of World_Groups for each part of 4 x 4 squares |
| 7F:E08E | $20 | `effectLoopCount` | actor |  |  |
| 7F:E0AE | $40 | `effectVram` | actor |  | words |
| 7F:E0EE | $60 | `effectSheet` | actor |  | address of the pictures, three bytes |
| 7F:E1AE | $20 | `effectPicture` | actor |  | number of EffectPictures, or bit 7 and that of a packed picture; $FF: none |
| 7F:E1CE | $28 | `personColors` | actor |  | palette, twice its number |
| 7F:E1F6 | $20 | `effectColors` | actor |  | number of the palette |
| 7F:E216 | $28 | `personWidth` | actor |  | 2: two squares wide |
| 7F:E23E | $20 | `effectShape` | actor |  | as SpriteShapes; $FF: nothing to draw |
| 7F:E25E | $28 | `personTile` | actor |  |  |
| 7F:E286 | $20 | `effectTile` | actor |  |  |
| 7F:E2A6 | $28 | `personTileHigh` | actor |  |  |
| 7F:E2CE | $20 | `effectTileHigh` | actor |  |  |
| 7F:E2EE | $28 | `personPose` | actor |  | added to the heading to choose the frame |
| 7F:E316 | $28 | `figureHeight` | actor |  |  |
| 7F:E33E | $20 | `effectState` | actor |  |  |
| 7F:E35E | $28 | `personBlink` | actor |  | clock and length, half a byte each |
| 7F:E386 | $20 | `effectBlink` | actor |  |  |
| 7F:E3A6 | $20 | `effectShares` | actor |  | effect whose tiles it shows; $FF: its own |
| 7F:E3C6 | $28 | `personWait` | actor |  | frames, in a dungeon moves of the party |
| 7F:E3EE | $78 | `motionPlace` | actor |  | next command of the motion, three bytes |
| 7F:E466 | $28 | `personMotion` | actor |  | number of the motion |
| 7F:E48E | $28 | `motionClock` | actor |  |  |
| 7F:E4B6 | $28 | `motionPixels` | actor |  | how far the step has gone |
| 7F:E4DE | $28 | `personSpeed` | actor |  |  |
| 7F:E506 | $78 | `behaviourPlace` | actor |  | next command of the behaviour, three bytes |
| 7F:E57E | $28 | `behaviourBits` | actor |  |  |
| 7F:E5A6 | $28 | `personAimX` | actor |  | of a figure: its piece |
| 7F:E5CE | $28 | `personAimY` | actor |  |  |
| 7F:E5F6 | $28 | `roamLeft` | actor |  | area in which the person walks by itself; right and bottom do not belong to it |
| 7F:E61E | $28 | `roamTop` | actor |  |  |
| 7F:E646 | $28 | `roamRight` | actor |  |  |
| 7F:E66E | $28 | `roamBottom` | actor |  |  |
| 7F:E6B1 | $20 | `floorEnemyX` | cave |  |  |
| 7F:E6D1 | $20 | `floorEnemyY` | cave |  |  |
| 7F:E6F1 | $40 | `passageCells` | cave |  | upper cell of each way between two rooms; 0 taken away, $FF the end |
| 7F:E746 | $10 | `chestContents` | cave |  | words: bits 0-8 the thing, 14 it may be kept, 15 a spell, 9 a treasure of Iris |
| 7F:EA00 | $100 | `roomGrid` | cave |  | 16 rows of 16 cells: number of the room, bits 6 and 7 marks |
| 7F:EB00 | $100 | `patternGrid` | cave |  | number of the pattern of each cell; $1C: rock |
| 7F:EC00 | $80 | `paletteTrackPlace` | field |  |  |
| 7F:ED00 | $80 | `paletteTrackTime` | field |  |  |
| 7F:F080 | $E9 | `soldThings` | menu | menu | how many of each item can be bought back, 4 bits each |
| 7F:F180 | $23 | `capsuleNames` | menu | menu | five letters for each kind |
| 7F:F1AA | $15 | `capsuleExps` | menu | menu | three bytes for each kind |
| 7F:F40E | $40 | `scriptVariables` | battle | battle | words; the scripts name them by their number |
| 7F:F44E | $88 | `action` | battle | battle |  |
| 7F:F4D6 | $88 | `actionCopy` | battle | battle |  |
| 7F:F55E | $84 | `orders` | battle | battle |  |
| 7F:F60C | $14A | `hitResults` | battle | battle |  |
| 7F:F756 | $14A | `mapGroups` | battle | battle | 10 bytes for each zone of the map: six enemies, who is in front |
| 7F:F8A6 | $C0 | `bagKept` | battle | battle |  |
| 7F:F966 | $20 | `caveGroups` | battle | battle |  |
| 7F:F986 | $120 | `scriptStack` | battle | battle |  |
| 7F:FABA | $D8 | `cursorPlaces` | menu | menu | 12 slots of 18 bytes: column and row of six cursors, barRow, listTop, markedPlace |
| 70:0000 | $2000 | `saveFiles` | system |  | four saved games of $800 bytes: 0 state, 1 start value of the random numbers, 2 sum (word), 4 on the data |
