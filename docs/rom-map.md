# Map of the ROM

Written by `python tools/game/maps.py`; `make check` compares it with the database.

2,621,440 bytes in 80 banks of 32 KB. Bank `80` + n stands at n * `$8000` of the file; the game runs it at `80` to `CF` (FastROM), and as banks `00` to `4F` only in the first instructions after a reset or an NMI. [engine.md](engine.md) tells how the parts work together.

The bytes of each bank: instructions with their jump tables, data that a codec turns into files, other data with a name, data that nothing reads, free, and not yet explained.

| Bank | Code | Codecs | Tables | Unread | Free | Unknown | Modules |
|---|---|---|---|---|---|---|---|
| 80 | 30,239 |  | 1,616 |  | 912 | 1 | system, packing, sound, script, text, logic, map |
| 81 | 31,870 |  | 112 | 18 | 768 |  | battle, stats, item, packing |
| 82 | 32,313 | 100 | 274 | 8 | 73 |  | menu |
| 83 | 31,363 | 154 | 474 | 20 | 757 |  | field, cave, actor, player |
| 84 | 25,713 | 5,894 | 458 |  | 703 |  | script, actor, field, player, cave, stats, battle, casino |
| 85 | 24,857 | 4,088 | 1,993 | 479 | 1,351 |  | text, field, battle, stats, item |
| 86 | 23,150 | 301 | 5,075 | 2,933 | 1,001 | 308 | title, menu, worldmap |
| 87 |  | 32,768 |  |  |  |  | script |
| 88 |  | 32,768 |  |  |  |  | script |
| 89 |  | 32,768 |  |  |  |  | script |
| 8A |  | 32,768 |  |  |  |  | script |
| 8B |  | 32,768 |  |  |  |  | script |
| 8C |  | 32,768 |  |  |  |  | script |
| 8D |  | 32,768 |  |  |  |  | script |
| 8E | 5,332 | 26,605 | 255 |  | 576 |  | script, field, text, cave, stats, menu |
| 8F |  | 32,768 |  |  |  |  | logic |
| 90 |  | 32,055 |  | 713 |  |  | logic, sound, packed |
| 91 |  | 32,750 |  |  | 18 |  | actor, text, map |
| 92 |  | 32,768 |  |  |  |  | map |
| 93 |  | 32,767 |  | 1 |  |  | map |
| 94 |  | 28,172 | 879 | 3,717 |  |  | map |
| 95 |  | 32,750 | 11 | 7 |  |  | battle, stats, menu |
| 96 |  | 32,748 | 20 |  |  |  | battle, stats, item |
| 97 |  | 30,309 | 1,746 | 713 |  |  | text, battle, stats, menu |
| 98 |  | 32,768 |  |  |  |  | sound |
| 99 |  | 32,748 |  |  | 20 |  | sound, actor |
| 9A |  | 32,752 |  |  | 16 |  | worldmap, text, actor |
| 9B |  | 32,768 |  |  |  |  | worldmap, map |
| 9C |  | 32,768 |  |  |  |  | actor |
| 9D |  | 32,768 |  |  |  |  | actor |
| 9E |  | 32,763 |  |  | 5 |  | actor, worldmap, text |
| 9F |  | 32,768 |  |  |  |  | menu, text, actor |
| A0 |  | 32,768 |  |  |  |  | actor |
| A1 |  | 32,738 |  |  | 30 |  | actor, map, worldmap |
| A2 |  | 32,768 |  |  |  |  | actor |
| A3 |  | 32,768 |  |  |  |  | actor |
| A4 |  | 32,768 |  |  |  |  | actor |
| A5 |  | 30,716 | 1,206 | 4 | 842 |  | actor, battle, text |
| A6 |  | 31,533 |  | 1,235 |  |  | actor, title, worldmap, casino, stats, menu, field |
| A7 |  | 32,768 |  |  |  |  | packed |
| A8 |  | 32,768 |  |  |  |  | packed |
| A9 |  | 32,768 |  |  |  |  | packed |
| AA |  | 32,768 |  |  |  |  | packed |
| AB |  | 32,768 |  |  |  |  | packed |
| AC |  | 32,768 |  |  |  |  | packed |
| AD |  | 32,768 |  |  |  |  | packed |
| AE |  | 32,768 |  |  |  |  | packed |
| AF |  | 32,768 |  |  |  |  | packed |
| B0 |  | 32,768 |  |  |  |  | packed |
| B1 |  | 32,768 |  |  |  |  | packed |
| B2 |  | 32,768 |  |  |  |  | packed |
| B3 |  | 32,768 |  |  |  |  | packed |
| B4 |  | 32,768 |  |  |  |  | packed |
| B5 |  | 32,768 |  |  |  |  | packed |
| B6 |  | 32,768 |  |  |  |  | packed |
| B7 |  | 32,768 |  |  |  |  | packed |
| B8 |  | 32,768 |  |  |  |  | packed |
| B9 |  | 32,768 |  |  |  |  | packed |
| BA |  | 32,768 |  |  |  |  | packed |
| BB |  | 32,768 |  |  |  |  | packed |
| BC |  | 32,768 |  |  |  |  | packed |
| BD |  | 32,768 |  |  |  |  | packed |
| BE |  | 32,768 |  |  |  |  | packed |
| BF |  | 32,768 |  |  |  |  | packed |
| C0 |  | 32,768 |  |  |  |  | packed |
| C1 |  | 32,768 |  |  |  |  | packed |
| C2 |  | 32,768 |  |  |  |  | packed |
| C3 |  | 32,768 |  |  |  |  | packed |
| C4 |  | 32,768 |  |  |  |  | packed |
| C5 |  | 32,768 |  |  |  |  | packed |
| C6 |  | 32,768 |  |  |  |  | packed |
| C7 |  | 32,768 |  |  |  |  | packed |
| C8 |  | 32,768 |  |  |  |  | packed |
| C9 |  | 32,768 |  |  |  |  | packed |
| CA |  | 32,768 |  |  |  |  | packed |
| CB |  | 32,768 |  |  |  |  | packed |
| CC |  | 32,768 |  |  |  |  | packed |
| CD |  | 32,768 |  |  |  |  | packed |
| CE |  | 32,768 |  |  |  |  | packed |
| CF |  | 31,464 | 938 | 366 |  |  | packed, actor, map |
| all | 204,837 | 2,383,951 | 15,057 | 10,214 | 7,072 | 309 | |

## Ranges

One line for each source file that the build writes (`build/x/src/`), in the order of the ROM.

| Range | Module | File | Begins with |
|---|---|---|---|
| 80:8000-80:8298 | system | `system/start.s` | `Vector_Reset` |
| 80:8299-80:862C | system | `system/math.s` | `Random_LessThan` |
| 80:862D-80:8865 | system | `system/nmi.s` | `Vector_Nmi` |
| 80:8866-80:8E9C | system | `system/print.s` | `Unused_PrintColumns` |
| 80:8E9D-80:9036 | packing | `packing/unpack.s` | `Packing_Unpack` |
| 80:9037-80:91DE | system | `system/savefile.s` | `SaveFiles_CheckAll` |
| 80:91DF-80:9382 | system | `system/logos.s` | `Logos_Start` |
| 80:9383-80:9C71 | sound | `sound/sound.s` | `Sound_Init` |
| 80:9C72-80:BCE3 | script | `script/commands.s` | `Script_RunFrame` |
| 80:BCE4-80:BD6B | text | `text/letter.s` | `Text_ShowLetter` |
| 80:BD6C-80:C1DE | script | `script/commands_2.s` | `ScriptCmd_World1` |
| 80:C1DF-80:CA13 | text | `text/window.s` | `Text_SetSpeakerVoice` |
| 80:CA14-80:CBAD | script | `script/command_table.s` | `ScriptCommandTable` |
| 80:CBAE-80:EA5A | logic | `logic/logic.s` | `Logic_Run` |
| 80:EA5B-80:F479 | map | `map/load.s` | `Map_PlaceThings` |
| 80:F47A-80:FFA9 | map | `map/draw.s` | `Layer_Draw` |
| 80:FFAA-80:FFFF | system | `system/header.s` | `Vector_Cop` |
| 81:8000-81:895D | battle | `battle/flow.s` | `Battle_Setup` |
| 81:895E-81:A799 | battle | `battle/animation.s` | `Animation_Play` |
| 81:A79A-81:B307 | battle | `battle/action.s` | `Battle_TakeTurn` |
| 81:B308-81:C23F | battle | `battle/screen.s` | `Colors_Gray` |
| 81:C240-81:C738 | battle | `battle/turns.s` | `Battle_EndRound` |
| 81:C739-81:D9E0 | battle | `battle/orders.s` | `Battle_AskOrders` |
| 81:D9E1-81:DEA8 | battle | `battle/results.s` | `Results_Show` |
| 81:DEA9-81:EC34 | battle | `battle/windows.s` | `PartyWindow_DrawAll` |
| 81:EC35-81:EF92 | stats | `stats/newgame.s` | `Game_ClearAndStart` |
| 81:EF93-81:F193 | item | `item/item.s` | `Item_Use` |
| 81:F194-81:F2E6 | packing | `packing/record.s` | `ItemRecord_GetFirstByte` |
| 81:F2E7-81:F480 | item | `item/spell.s` | `Spell_UseInMenu` |
| 81:F481-81:FAC8 | stats | `stats/hero.s` | `Fighter_PreviewStats` |
| 81:FAC9-81:FD03 | stats | `stats/enemy.s` | `ItemScript_Run` |
| 81:FD04-81:FFFF | stats | `stats/free_81.s` |  |
| 82:8000-82:841D | menu | `menu/window.s` | `Math_MultiplyWords` |
| 82:841E-82:8703 | menu | `menu/list.s` | `List_ColourItem` |
| 82:8704-82:8C42 | menu | `menu/cursor.s` | `Menu_Show` |
| 82:8C43-82:9072 | menu | `menu/scroll.s` | `ScrollBar_Place` |
| 82:9073-82:994D | menu | `menu/draw.s` | `BigText_Draw` |
| 82:994E-82:A431 | menu | `menu/pages.s` | `Party_UpdateAll` |
| 82:A432-82:B2FD | menu | `menu/main.s` | `Menu_Run` |
| 82:B2FE-82:B7B1 | menu | `menu/party.s` | `StatusPage_Run` |
| 82:B7B2-82:BF12 | menu | `menu/equipment.s` | `EquipPage_Run` |
| 82:BF13-82:BFC4 | menu | `menu/settings.s` | `SettingsPage_Run` |
| 82:BFC5-82:C576 | menu | `menu/capsule.s` | `CapsulePage_Run` |
| 82:C577-82:D07A | menu | `menu/feeding.s` | `Wish_Choose` |
| 82:D07B-82:D377 | menu | `menu/growth.s` | `CapsulePage_DrawTexts` |
| 82:D378-82:D69B | menu | `menu/change.s` | `Glow_Turn` |
| 82:D69C-82:E745 | menu | `menu/shop.s` | `Shop_Open` |
| 82:E746-82:F65F | menu | `menu/service.s` | `Menu_Service` |
| 82:F660-82:FD80 | menu | `menu/bag.s` | `Game_Keep` |
| 82:FD81-82:FFFF | menu | `menu/info.s` | `Info_Show` |
| 83:8000-83:8681 | field | `field/main.s` | `Field_Main` |
| 83:8682-83:8B3F | field | `field/doors.s` | `Doors_Run` |
| 83:8B40-83:9012 | field | `field/layers.s` | `Piece_Load` |
| 83:9013-83:9FA8 | cave | `cave/floor.s` | `Floor_Build` |
| 83:9FA9-83:A219 | field | `field/nmi.s` | `Field_Nmi` |
| 83:A21A-83:A685 | actor | `actor/draw.s` | `Sprites_Build` |
| 83:A686-83:ACB6 | actor | `actor/persons.s` | `Persons_Clear` |
| 83:ACB7-83:B66D | field | `field/start.s` | `Game_Begin` |
| 83:B66E-83:BA05 | field | `field/exits.s` | `Passages_Check` |
| 83:BA06-83:C24E | player | `player/player.s` | `Party_FindFaced` |
| 83:C24F-83:C7F7 | player | `player/tool.s` | `Tool_Use` |
| 83:C7F8-83:D507 | actor | `actor/behaviour.s` | `Person_Behave` |
| 83:D508-83:DF86 | actor | `actor/motion.s` | `Person_Move` |
| 83:DF87-83:F40F | actor | `actor/effect.s` | `Effect_Start` |
| 83:F410-83:F983 | field | `field/thing.s` | `Thing_GetShape` |
| 83:F984-83:FFFF | field | `field/square.s` | `Tile_GetHeightFar` |
| 84:8000-84:8192 | script | `script/effects.s` | `Picture_RunEffects` |
| 84:8193-84:8203 | actor | `actor/frames.s` | `Sprites_SendFrames` |
| 84:8204-84:82E6 | actor | `actor/party.s` | `Party_PlaceOnMap` |
| 84:82E7-84:8369 | field | `field/layertools.s` | `Layer_SendLetterTiles` |
| 84:836A-84:8789 | player | `player/toolring.s` | `ToolRing_Run` |
| 84:878A-84:8BC6 | cave | `cave/visit.s` | `Cave_Enter` |
| 84:8BC7-84:8D53 | field | `field/battlewave.s` | `Field_WaveIntoBattle` |
| 84:8D54-84:8F0F | field | `field/colors.s` | `Colors_Dim` |
| 84:8F10-84:9B3D | stats | `stats/ipskills.s` | `IpSkill_Table` |
| 84:9B3E-84:9F19 | battle | `battle/viewer.s` | `BattleViewer_Run` |
| 84:9F1A-84:A704 | casino | `casino/common.s` | `Casino_ReadPad` |
| 84:A705-84:B22A | casino | `casino/blackjack.s` | `Blackjack_Play` |
| 84:B22B-84:B826 | casino | `casino/cards.s` | `Cards_Turn` |
| 84:B827-84:C825 | casino | `casino/poker.s` | `Poker_Play` |
| 84:C826-84:DA9A | casino | `casino/bingo.s` | `Bingo_Play` |
| 84:DA9B-84:F389 | casino | `casino/slot.s` | `Slot_Play` |
| 84:F38A-84:F921 | casino | `casino/autoslot.s` | `AutoSlot_Play` |
| 84:F922-84:FFFF | casino | `casino/texts.s` | `Text_Casino` |
| 85:8000-85:8044 | text | `text/strings.s` | `Text_Found` |
| 85:8045-85:884F | field | `field/debug.s` | `Debug_Menu` |
| 85:8850-85:9AA9 | battle | `battle/fighters.s` | `StatusMark_Next` |
| 85:9AAA-85:9E04 | battle | `battle/transfers.s` | `Scratch_Keep` |
| 85:9E05-85:A700 | battle | `battle/tables.s` | `Effect_Routines` |
| 85:A701-85:B2A0 | battle | `battle/effects.s` | `BackEffect_StartWaves` |
| 85:B2A1-85:B451 | stats | `stats/start.s` | `Hero_NewGame` |
| 85:B452-85:C4F0 | battle | `battle/script.s` | `Script_Run` |
| 85:C4F1-85:C60D | item | `item/description.s` | `Description_Expand` |
| 85:C60E-85:CCCD | stats | `stats/save.s` | `Save_UnpackParty` |
| 85:CCCE-85:DAC6 | battle | `battle/damage.s` | `Action_Clear` |
| 85:DAC7-85:DE8D | battle | `battle/math.s` | `Math_AngleTo` |
| 85:DE8E-85:EC80 | battle | `battle/enemies.s` | `EnemyPlace_Clear` |
| 85:EC81-85:F2D6 | battle | `battle/round.s` | `Battle_WaitFrame` |
| 85:F2D7-85:FFFF | text | `text/attacks.s` | `Text_Attacks` |
| 86:8000-86:8B1B | title | `title/title.s` | `Title_Run` |
| 86:8B1C-86:919D | menu | `menu/screen.s` | `Menu_FadeIn` |
| 86:919E-86:F3A3 | worldmap | `worldmap/worldmap.s` | `World_Enter` |
| 86:F3A4-86:FFFF | worldmap | `worldmap/unused.s` | `Unused_Places` |
| 87:8000-87:FFFF | script | `script/maps_87.s` | `Script_Maps` |
| 88:8000-88:FFFF | script | `script/maps_88.s` | `Script_Maps88` |
| 89:8000-89:FFFF | script | `script/maps_89.s` | `Script_Maps89` |
| 8A:8000-8A:FFFF | script | `script/maps_8a.s` | `Script_Maps8A` |
| 8B:8000-8B:FFFF | script | `script/maps_8b.s` | `Script_Maps8B` |
| 8C:8000-8C:FFFF | script | `script/maps_8c.s` | `Script_Maps8C` |
| 8D:8000-8D:FFFF | script | `script/maps_8d.s` | `Script_Maps8D` |
| 8E:8000-8E:AFFF | script | `script/maps_8e.s` | `Script_Maps8E` |
| 8E:B000-8E:B2ED | field | `field/menu.s` | `Field_OpenMenu` |
| 8E:B2EE-8E:B5FA | text | `text/credits_run.s` | `Credits_Run` |
| 8E:B5FB-8E:B846 | field | `field/keys.s` | `FoundText_Make` |
| 8E:B847-8E:B992 | cave | `cave/record.s` | `Floor_MakeRecord` |
| 8E:B993-8E:BA80 | stats | `stats/save_place.s` | `Save_UnpackPlace` |
| 8E:BA81-8E:BD76 | field | `field/state.s` | `Field_ResetState` |
| 8E:BD77-8E:C05E | field | `field/camera.s` | `Layers_Move` |
| 8E:C05F-8E:C37C | field | `field/chests.s` | `Chest_Open` |
| 8E:C37D-8E:CB9E | menu | `menu/texts.s` | `Text_Menu` |
| 8E:CB9F-8E:E9FF | menu | `menu/data.s` | `Name_Letters` |
| 8E:EA00-8E:FFFF | text | `text/dictionary.s` | `Text_Dictionary` |
| 8F:8000-8F:FFFF | logic | `logic/programs_8f.s` | `LogicMaps` |
| 90:8000-90:BFFF | logic | `logic/programs_90.s` | `LogicMaps90` |
| 90:C000-90:FD36 | sound | `sound/driver.s` | `Sound_DriverBlocks` |
| 90:FD37-90:FFFF | packed | `packed/rest_90.s` | `Unused_Packed1` |
| 91:8000-91:9AFE | actor | `actor/programs.s` | `MotionPrograms` |
| 91:9AFF-91:A1D3 | text | `text/credits.s` | `Text_Credits` |
| 91:A1D4-91:A806 | actor | `actor/behaviours.s` | `BehaviourPrograms` |
| 91:A807-91:BDA7 | map | `map/records_91.s` | `Record_2C` |
| 91:BDA8-91:FFFF | map | `map/records_91b.s` | `Record_05` |
| 92:8000-92:BEF0 | map | `map/records_92.s` | `Record_00` |
| 92:BEF1-92:FFFF | map | `map/records_92b.s` | `Record_B4` |
| 93:8000-93:BFBC | map | `map/records_93.s` | `Record_0B` |
| 93:BFBD-93:FFFF | map | `map/records_93b.s` | `Record_03` |
| 94:8000-94:BF86 | map | `map/records_94.s` | `Record_21` |
| 94:BF87-94:FFFF | map | `map/records_94b.s` | `Record_3E` |
| 95:8000-95:F1EE | battle | `battle/animations.s` | `Anim_Scripts` |
| 95:F1EF-95:FF15 | stats | `stats/spells.s` | `IpSkill_Effects` |
| 95:FF16-95:FFED | menu | `menu/wishes.s` | `Capsule_WishLists` |
| 95:FFEE-95:FFFF | battle | `battle/result_fighters.s` | `Result_Fighters` |
| 96:8000-96:85BF | battle | `battle/colors_enemies.s` | `Battle_AnimationColors` |
| 96:85C0-96:CF68 | stats | `stats/enemies.s` | `Enemy_Records` |
| 96:CF69-96:FADC | item | `item/records.s` | `ItemRecords` |
| 96:FADD-96:FE3B | stats | `stats/library.s` | `Script_Library` |
| 96:FE3C-96:FFFF | battle | `battle/tables_96.s` | `Unused_Colors1` |
| 97:8000-97:B125 | text | `text/descriptions.s` | `Text_Descriptions` |
| 97:B126-97:B62B | battle | `battle/tables_97.s` | `Math_Arctangent` |
| 97:B62C-97:CA1C | stats | `stats/heroes.s` | `Hero_Growth` |
| 97:CA1D-97:DCB7 | battle | `battle/colors.s` | `HeroSprite_Start` |
| 97:DCB8-97:FC3F | stats | `stats/capsules.s` | `Capsule_Records` |
| 97:FC40-97:FD9F | battle | `battle/backgrounds.s` | `Unused_Colors2` |
| 97:FDA0-97:FDE5 | menu | `menu/key_items.s` | `Item_KeyItems` |
| 97:FDE6-97:FFFF | battle | `battle/colors_windows.s` | `Battle_WindowColors` |
| 98:8000-98:FFFF | sound | `sound/samples_98.s` | `Sound_SampleTable` |
| 99:8000-99:DE6B | sound | `sound/samples_99.s` | `Sample_33Rest` |
| 99:DE6C-99:FFFF | actor | `actor/sheets_99.s` | `HeroPicture_1` |
| 9A:8000-9A:F96F | worldmap | `worldmap/blocks_9a.s` | `World_Blocks` |
| 9A:F970-9A:FF6F | text | `text/font.s` | `Text_Font` |
| 9A:FF70-9A:FFFF | actor | `actor/sheets_9a.s` | `Sheet_look_48` |
| 9B:8000-9B:BC07 | worldmap | `worldmap/blocks_9b.s` | `World_SeaBlocks` |
| 9B:BC08-9B:FFFF | map | `map/palettes.s` | `Palette_01` |
| 9C:8000-9C:FFFF | actor | `actor/sheets_9c.s` | `Sheet_look_71` |
| 9D:8000-9D:FFFF | actor | `actor/sheets_9d.s` | `Sheet_look_04` |
| 9E:8000-9E:AFFF | actor | `actor/sheets_9e.s` | `HeroPicture_3` |
| 9E:B000-9E:C7E7 | worldmap | `worldmap/squares_9e.s` | `World_Squares` |
| 9E:C7E8-9E:F37A | text | `text/words.s` | `ItemNames` |
| 9E:F37B-9E:FFFF | actor | `actor/sheets_9e_b.s` | `Sheet_look_B6` |
| 9F:8000-9F:84FF | menu | `menu/colors.s` | `Unused_Colors3` |
| 9F:8500-9F:94FF | text | `text/font_small.s` | `Font_Small` |
| 9F:9500-9F:BA7F | actor | `actor/sheets_9f.s` | `HeroPicture_2` |
| 9F:BA80-9F:CA7F | text | `text/font_tall.s` | `Font_Tall` |
| 9F:CA80-9F:FFFF | actor | `actor/sheets_9f_b.s` | `Sheet_effect_23` |
| A0:8000-A0:FFFF | actor | `actor/sheets_a0.s` | `Sheet_look_BF` |
| A1:8000-A1:8B7F | actor | `actor/sheets_a1.s` | `Sheet_effect_03` |
| A1:8B80-A1:96F1 | map | `map/palette_animations.s` | `PaletteAnimation_01` |
| A1:96F2-A1:A8F1 | actor | `actor/sheets_a1_b.s` | `Sheet_effect_02` |
| A1:A8F2-A1:B021 | worldmap | `worldmap/squares_a1.s` | `World_SeaSquares` |
| A1:B022-A1:FFFF | actor | `actor/sheets_a1_c.s` | `Sheet_look_03` |
| A2:8000-A2:FFFF | actor | `actor/sheets_a2.s` | `Sheet_look_A6` |
| A3:8000-A3:FFFF | actor | `actor/sheets_a3.s` | `Sheet_look_3C` |
| A4:8000-A4:FFFF | actor | `actor/sheets_a4.s` | `Sheet_look_12` |
| A5:8000-A5:D6FF | actor | `actor/sheets_a5.s` | `Sheet_look_76` |
| A5:D700-A5:DEFF | battle | `battle/pointer_places.s` | `OrderList_PointerRows` |
| A5:DF00-A5:E2FB | text | `text/capsule_attacks.s` | `Text_CapsuleAttacks` |
| A5:E2FC-A5:E5FB | text | `text/window_tiles.s` | `TextWindow_Tiles` |
| A5:E5FC-A5:FFFF | actor | `actor/sheets_a5_b.s` | `Sheet_look_80` |
| A6:8000-A6:AFFF | actor | `actor/sheets_a6.s` | `Sheet_look_88` |
| A6:B000-A6:B1FF | title | `title/colors.s` | `Title_Colors` |
| A6:B200-A6:BAFF | worldmap | `worldmap/colors.s` | `World_Colors` |
| A6:BB00-A6:BBFF | worldmap | `worldmap/colors_unused.s` | `Unused_Colors12` |
| A6:BC00-A6:BFFF | actor | `actor/sheets_a6_b.s` | `Sheet_effect_21` |
| A6:C000-A6:C01F | worldmap | `worldmap/colors_ship.s` | `World_LastSpriteColors` |
| A6:C020-A6:EA1F | actor | `actor/sheets_a6_c.s` | `Sheet_look_27` |
| A6:EA20-A6:EC1F | worldmap | `worldmap/colors_scene.s` | `World_TitleColors` |
| A6:EC20-A6:F41F | casino | `casino/colors.s` | `Casino_Colors` |
| A6:F420-A6:F517 | stats | `stats/capsule_growth.s` | `Capsule_Growth` |
| A6:F518-A6:F60C | menu | `menu/cursors.s` | `Cursor_Records` |
| A6:F60D-A6:FA8C | actor | `actor/sheets_a6_d.s` | `Sheet_look_5F` |
| A6:FA8D-A6:FB0C | menu | `menu/glow.s` | `CapsuleChange_GlowMap` |
| A6:FB0D-A6:FFFF | field | `field/window_colors.s` | `Field_WindowColors` |
| A7:8000-CF:E2FF | packed | `packed/bank_a7.s to bank_cf.s` | blocks of the archive |
| CF:E300-CF:EFFF | actor | `actor/sheets_cf.s` | `Unused_Picture2` |
| CF:F000-CF:F72F | actor | `actor/looks.s` | `LookTable` |
| CF:F730-CF:FFFF | map | `map/tables.s` | `MapMetatiles` |
