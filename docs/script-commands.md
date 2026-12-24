# Commands of the event scripts

Made by `python tools/formats/script/cli.py docs` from `tools/formats/script/commands.txt`. The language and the interpreter are described in
[script.md](script.md), texts in [formats/text.md](formats/text.md). `python tools/formats/script/cli.py handlers` compares this table with the code of the handlers.

A script calls each command by its name, followed by its values: `walk $03, tia`. "Bytes" are those behind the number of the command.

| "Goes on" | |
|---|---|
| next | the command behind it runs at once, in the same frame |
| next frame | the script goes on in the next frame |
| waits | the script stands until something has happened |
| jumps | it can go on at another place |
| ends | nothing behind it is read |
| text | a text follows, up to `wait`, `end` or `choose` |

| Type of a value | Bytes | |
|---|---|---|
| n, x, s | 1 | a number: decimal, hexadecimal, or with a sign |
| w, a | 2 | a number: decimal, hexadecimal |
| to | 2 | a label of this file |
| who | 1 | a person: `maxim`, `selan`, `guy`, `artea`, `tia`, `dekar`, `lexis` (0 to 6), `all` ($FF, for `behave`), or its number |
| hero | 1 | the same names, for a record of a hero |
| place, area, path | 1 | a number of the map's table of places (3 bytes: number, x, y), areas (5 bytes: number, x1, y1, x2, y2) or paths |
| map, song | 1 | number of a map or of a song |
| dir | 1 | `up`, `down`, `left`, `right` (1 to 4) |
| flag | 1 | a flag, 7E:077E, bit n of 256 |
| var | 1 | a variable of one byte, 7E:079E + n |
| item, itemh | 1 | an item, $000 to $0FF, or $100 to $1FF |
| colour | 2 | red + 32 * green + 1024 * blue |

| No. | In a script file | Bytes | Goes on | What it does |
|---|---|---|---|---|
| 00 | `end` |  | ends | End of the script. In a text: the window stays until a button is pressed and closes, then the script ends. It also is the end of a word of the dictionary, where the text goes on behind the word |
| 01 | `wait` |  | waits | In a text: wait for a button; then commands follow again, and the speaker set for the next text takes over. The window stays open |
| 02 | `trap` |  | ends | Stops the machine (`brk`); no script uses it |
| 03 | newline (new line of the file) |  | next | In a text: next line |
| 04 | delay ({pause n}, {voice n}) | n:x | waits | In a text. n below $80: voice $45 + n from here on; otherwise wait 10 * (n - $80) + 1 frames; the product has 8 bits, so $99 waits longest |
| 05 | word_a (made by the packer) | n:n | next | In a text: word n of the dictionary |
| 06 | word_b (made by the packer) | n:n | next | In a text: word 256 + n of the dictionary |
| 07 | glyph ({glyph n}) | n:x | next frame | In a text: the glyph with the code $300 + n |
| 08 | `say` |  | next, text | Text without a change of the speaker |
| 09 | hero_name ({hero}) |  | next | In a text: the name of the first hero, 7E:0BAD |
| 0A | copy (made by the packer) | n:a | next | In a text: letters that stand up to 4,095 bytes further in front; n: distance, and the number of letters less 2 in the upper four bits |
| 0B | `choose` |  | waits | Behind the text of a `choice`: wait until a line is chosen, and jump to its label. With the cancel button the window closes and the script goes on here |
| 0C | question_newline (made by the packer) |  | next | In a text: `?` and next line |
| 0D | exclamation_newline (made by the packer) |  | next | In a text: `!` and next line |
| 0E | comma_newline (made by the packer) |  | next | In a text: `,` and next line |
| 0F | period_newline (made by the packer) |  | next | In a text: `.` and next line |
| 10 | `choice label, label, ...` | n, n words | next, text | Text with a choice: as many labels as there are lines to choose from. The text follows, `choose` ends it |
| 11 | `trap_11` |  | ends | Stops the machine (`brk`); no script uses it |
| 12 | `by_visits variable, label, label, ...` | variable, n, n words | jumps | Jump by a variable that counts: the first time to the first label, then to the second, ..., and to the last one from then on |
| 13 | `say_by who` | who:n | next, text | Text said by speaker `who`, whose voice it gets |
| 14 | `test condition, condition, ...` | conditions, $FF | next | A list of conditions with jumps; see "Conditions" |
| 15 | `goto_if flag, to` | flag:flag to:to | jumps | Jump if the flag is set |
| 16 | `go_story map, story, place` | map:map story:x place:place | ends | Leave for another map, where script `story` of the table `story` runs; the party stands at `place` |
| 17 | `inn price` | price:n | waits | Night at an inn: song 4, the picture goes dark, the party is healed, `price` gold is taken |
| 18 | `shop shop` | shop:x | ends | Open shop `shop` (82:D69C). The map is made anew when it is closed, and with it the script ends |
| 19 | `priest` |  | ends | The page of the priest: save, cure, take a curse away. The map is made anew behind it, and with it the script ends |
| 1A | `set flag` | flag:flag | next | Set the flag |
| 1B | `clear flag` | flag:flag | next | Clear the flag |
| 1C | `goto to` | to:to | jumps | Jump |
| 1D | `var_set var, n` | var:var n:n | next | Variable = n |
| 1E | `var_add var, n` | var:var n:n | next | Variable = variable + n |
| 1F | `var_sub var, n` | var:var n:n | next | Variable = variable - n |
| 20 | `give_item item, count` | item:item count:n | waits | The party gets `count` pieces of an item 0 to 255, each with the window that names it |
| 21 | `give_item_high item, count` | item:itemh count:n | waits | The same for items 256 to 511 |
| 22 | `give_gold gold` | gold:w | next | The party gets gold (at most 9,999,999 in all) |
| 23 | `learn_spell hero, spell` | hero:hero spell:x | next | The hero learns a spell |
| 24 | `take_item item, count` | item:item count:n | next | The party loses `count` pieces of an item 0 to 255 |
| 25 | `take_item_high item, count` | item:itemh count:n | next | The same for items 256 to 511 |
| 26 | `take_gold gold` | gold:w | next | The party loses gold |
| 27 | `skip_27 n` | n:a | next | Does nothing |
| 28 | `heal` |  | next | HP, MP and states of the party are made good |
| 29 | `raise_stat hero, stat, part` | hero:hero stat:n part:n | next | Raise a value of a hero by `part` / 256 of a base value (offsets in the hero's record: 80:A596 base, 80:A5A4 value) |
| 2A | `skip_2a n, n, n` | n:x n:x n:x | next | Does nothing |
| 2B | `join who` | who:who | next | The hero joins the party |
| 2C | `leave who` | who:who | next | The hero leaves the party |
| 2D | `show who` | who:who | next | Show a person; for the travelling persons $10 to $4F it is kept |
| 2E | `hide who` | who:who | next | Hide a person; for the travelling persons $10 to $4F it is kept |
| 2F | `put_xy who, x, y` | who:who x:n y:n | next | Put a person at a tile of the map; it stops |
| 30 | `put who, place` | who:who place:place | next | Put a person at a place of the map; it stops |
| 31 | `face who, dir` | who:who dir:dir | next | The person looks in a direction |
| 32 | `behave who, n` | who:who n:x | next | Give the person behaviour `n` (7E:070A) and let it move. `all`: everybody who was stopped goes on, `n` counts for nothing |
| 33 | `walk path, who` | path:path who:who | waits | The person walks a path of the map. Waits for its end, unless bit 4 of the path's flags is set |
| 34 | `look who, look` | who:who look:x | next | Give the person another figure |
| 35 | `travel who, map, place` | who:who map:map place:place | next | From now on the travelling person ($10 to $4F) is on `map` at `place`; on this map it vanishes |
| 36 | `wait_walk who` | who:who | waits | Wait until the person walks no more |
| 37 | `wait_frames n` | n:n | waits | Wait n frames |
| 38 | `wait_seconds n` | n:n | waits | Wait n times 60 frames |
| 39 | `nothing` |  | next | Does nothing |
| 3A | `camera_xy x, y` | x:n y:n | next | Show the part of the map around a tile at once |
| 3B | `camera place` | place:place | next | Show the part of the map around a place at once |
| 3C | `gather` |  | waits | The party walks to its first figure and becomes one |
| 3D | `spread n` | n:x | next | The figures of the party are made anew, all at the place of the first; `n` counts for nothing |
| 3E | `screen_off` |  | next | Picture off |
| 3F | `screen_on` |  | next | Picture on |
| 40 | `draw_map` |  | next | Draw the whole map again |
| 41 | `camera_move how, ...` | 2 or 3 | waits | Move the camera; see "Camera" |
| 42 | `end_42` |  | ends | The same as `end` |
| 43 | `change_area to, from` | to:area from:area | waits | Copy the area `from` of the map to the first corner of `to`, with a new picture, and make the map's data of where one can walk anew |
| 44 | `colour_add n, colour` | n:x colour:colour | next | Add a value to colour `n` of the palette |
| 45 | `colour_sub n, colour` | n:x colour:colour | next | Subtract a value from colour `n` of the palette |
| 46 | `colour_set n, colour` | n:x colour:colour | next | Set colour `n` of the palette |
| 47 | `frame_style n` | n:x | next | Kind of the frame of the text windows (7E:1255); with $10 letters make no sound |
| 48 | `window_at column, row` | column:n row:n | next | Place of the next text window; voice off |
| 49 | `auto_page n` | n:n | next | A text goes on by itself after this time (7E:1265); 0: with a button |
| 4A | `window_colour n` | n:x | next | Colour of the text (7E:09AD) |
| 4B | `song song` | song:song | waits | Play a song, unless it plays already |
| 4C | `sound n` | n:x | next | Play a sound effect, unless `mute` is on |
| 4D | `wait_song n` | n:n | waits | Wait until the song is at position n |
| 4E | `wait_sound` |  | waits | Wait until no sound effect plays |
| 4F | `skip_4f n` | n:x | next | Does nothing |
| 50 | `voice_off` |  | next | Letters without sound |
| 51 | `voice_speaker` |  | next | Letters with the voice of the speaker |
| 52 | `voice n` | n:x | next | Letters with sound effect n |
| 53 | `battle n` | n:x | waits | Fight n of the story (table 97:C53D); the script goes on when it is won |
| 54 | `open_door n` | n:n | waits | Change n of the map (its table of doors, 83:F559): open |
| 55 | `close_door n` | n:n | waits | Change n of the map: back to closed |
| 56 | `effects_off` |  | next | End all effects of the picture |
| 57 | `wait_effects` |  | waits | Wait until no effect of the picture runs |
| 58 | `fade_out n` | n:x | next | The picture goes dark. Lower half of n: frames for a step, upper half: how much a step is, of 15 |
| 59 | `fade_in n` | n:x | next | The picture comes back from dark, with the same n |
| 5A | `shake n, range, often` | n:x range:n often:n | next | The picture shakes, up or down or to the sides, by up to half of `range` pixels; `often` of 255 frames change it. `n` counts for nothing |
| 5B | `scene name number` | 1 or 2 | waits | Scenes with a program of their own; see "Scenes" |
| 5C | `trap_5c` |  | ends | Stops the machine (`brk`); no script uses it |
| 5D | `trap_5d` |  | ends | Stops the machine (`brk`); no script uses it |
| 5E | `exit n` | n:n | ends | Leave the map through its exit n |
| 5F | `skip_5f n` | n:x | next | Does nothing |
| 60 | `ppu register, value` | register:x value:x | next | Write a register of the picture unit, $2100 + register |
| 61 | `maxim` |  | next, text | Text said by speaker 0 |
| 62 | `selan` |  | next, text | Text said by speaker 1 |
| 63 | `guy` |  | next, text | Text said by speaker 2 |
| 64 | `artea` |  | next, text | Text said by speaker 3 |
| 65 | `dekar` |  | next, text | Text said by speaker 5 |
| 66 | `tia` |  | next, text | Text said by speaker 4 |
| 67 | `lexis` |  | next, text | Text said by speaker 6 |
| 68 | `new_person who, look` | who:who look:x | next | Make a person of the map; it stands at the place of its number less $4F. Not when a saved game goes on: then the persons are there |
| 69 | `text_style n` | n:x | next | 7E:09A7. Bit 1: texts without window over the whole picture, with the palette A6:BFE0 |
| 6A | `goto_unless flag, to` | flag:flag to:to | jumps | Jump if the flag is clear |
| 6B | `draw_walls` |  | next | Make the data of where one can walk anew (80:ED9C) |
| 6C | `shift who, x, y` | who:who x:s y:s | next | Draw a person x pixels to the right of its place and y pixels below it, also while it moves. Pictures of two rows stand 16 pixels higher, so that 0, 0 is the usual place |
| 6D | `big_text place, "letters"` | place (word), letters, 0 | next | Large letters on a cleared picture; see "Large letters" |
| 6E | `tall_text place, "letters"` | place (word), letters, 0 | next frame | Letters of two tiles; see "Large letters" |
| 6F | `song_fade_in song` | song:song | waits | Play a song that grows louder |
| 70 | `song_fade_out` |  | next | The song grows silent within 60 frames |
| 71 | `wait_song_fade` |  | waits | Wait these 60 frames |
| 72 | `song_stop` |  | next | Stop the song |
| 73 | `effect n, place` | n:x place:place | next | Start sprite effect n at a place |
| 74 | `battle_ground n` | n:x | next | Background of the next fight (7F:F8A0) |
| 75 | `camera_party` |  | next | Aim the camera at the party |
| 76 | `wait_fade` |  | waits | Wait until the picture is as bright or as dark as it shall be and no mosaic runs |
| 77 | `stop who` | who:who | next | The person stops |
| 78 | `stop_all` |  | next | All persons but the party stop |
| 79 | `wait_all` |  | waits | Wait until nobody who is to be seen walks |
| 7A | `walk_dir who, n` | who:who n:x | next | Direction in which the person goes (7E:066A) |
| 7B | `new_enemy who, look` | who:who look:x | next | Make an enemy of the map, person $50 and up. When a saved game goes on, those that are there keep their place and get a new group, and the others stay away; when the map starts over, they are made anew |
| 7C | `world_1 n` | n:x | next | World map: 7E:09DF, what the party can do with the ship |
| 7D | `world_2 n` | n:x | next | World map: 7E:09EE |
| 7E | `world_3 n` | n:x | next | World map: 7E:09E0, how the party travels |
| 7F | `world_4 n` | n:x | next | World map: 7E:09E1 |
| 80 | `world_5 n` | n:x | next | World map: 7E:09E2 |
| 81 | `capsule n` | n:n | waits | Capsule monster n (0 to 6) joins, with its page. Behind it the script is no longer marked as running: the next command that waits ends it, unless a text comes first |
| 82 | `show_room` |  | next | Show the room in which the party stands, hide the others (80:F821) and draw the map |
| 83 | `exit_instead n` | n:n | ends | Take the exit n before the map is shown: for the scripts of `ready`. The map to which it leads is entered at once instead of this one (bit 5 of 7E:05B3) |
| 84 | `stand_still` |  | waits | Never goes on; another script takes over |
| 85 | `return_to place, facing` | place:place facing:x | next | Where the party stands on the next map, and in which direction it looks (0 down, 2 left, 4 up, 6 right) |
| 86 | `act_facing who, n` | who:who n:x | next | The person makes movement n, or that of its direction behind it (83:C1A5). The direction is that in which the party looks, not the person |
| 87 | `copy_area to, from` | to:area from:area | next | Copy the area `from` of the map to the first corner of `to`; the picture follows, where one can walk stays |
| 88 | `draw_walls_88` |  | next | The same as `draw_walls` |
| 89 | `wait_path who` | who:who | waits | Wait until the path of the person is at its end, then it stops |
| 8A | `shake_off` |  | next | End of `shake` |
| 8B | `nudge who, x, y` | who:who x:s y:s | next | Move the person's picture by pixels |
| 8C | `aim who, a, b` | who:who a:x b:x | next | Two values for the movement of a person (7F:E5CE, 7F:E5A6) |
| 8D | `ring id, place, n, size, tilt, turn` | id:x place:place n:x size:x tilt:x turn:x | next | Ring of n sprites ($3C) around a place, under the number `id`; `size` is twice the radius, `turn` how far it turns in each frame |
| 8E | `ring_radius id, end, speed` | id:x end:x speed:x | next | The ring changes its radius to `end` / 2. Upper half of `speed`: step with a sign, lower half: frames between two steps |
| 8F | `ring_tilt id, end, speed` | id:x end:x speed:x | next | The ring tilts until its tilt is `end`; `speed` as in `ring_radius` |
| 90 | `ring_turn id, end, speed` | id:x end:x speed:x | next | The ring turns faster or slower until its turn for each frame is `end`; `speed` as in `ring_radius` |
| 91 | `if_coins n` | n:w | next | Flag $FF is set when the party has n or more coins of the casino |
| 92 | `if_door n` | n:x | next | Flag $FF is set when door n of the map is open (83:8AC9) |
| 93 | `tint colours, amount, frames` | colours:x amount:s frames:n | next | The picture goes to a colour step by step; bits 0-2 of `colours`: red, green, blue. A negative amount comes back from it |
| 94 | `light_sub colour, amount, frames` | colour:x amount:n frames:n | next | Subtract a fixed colour from the picture (register CGADSUB = $93), in `frames` frames. Bits 5 to 7 of `colour`: red, green, blue. It grows from 0 to `amount` if that is more than the lower 5 bits of `colour`; else it falls from 31 to `amount` |
| 95 | `light_add colour, amount, frames` | colour:x amount:n frames:n | next | As `light_sub`, but add the colour and halve the sum ($53) |
| 96 | `light_sub_half colour, amount, frames` | colour:x amount:n frames:n | next | As `light_sub`, and halve the result ($D3) |
| 97 | `light_off` |  | next | End of these three |
| 98 | `leap_to who, place` | who:who place:place | next | The person leaps to a place (movement $62) |
| 99 | `act_61 who` | who:who | next | Movement $61 |
| 9A | `ring_end id` | id:x | next | End of the ring |
| 9B | `tint_from start, step, n` | start:colour step:colour n:x | next | Colour effect that begins at `start` and grows by `step` in each of 20 frames; `n` counts for nothing |
| 9C | `effect_area area, count, n` | area:area count:n n:x | next | Start sprite effect n at `count` random points of an area |
| 9D | `act_63 who` | who:who | next | Movement $63 |
| 9E | `say_at row` | row:n | next, text | Text in a window in the middle of a row |
| 9F | `ring_close id, end, speed` | id:x end:x speed:x | next | As `ring_radius`; the ring ends when it is there |
| A0 | `ring_person id, who, n, size, tilt, turn` | id:x who:who n:x size:x tilt:x turn:x | next | As `ring`, around a person |
| A1 | `wait_ring_value id, n` | id:x n:n | waits | Wait until value n of the ring changes no more: 0 radius, 1 tilt, 2 turn |
| A2 | `wait_ring id` | id:x | waits | Wait until there is no ring with this number |
| A3 | `act who, n` | who:who n:x | next | The person makes movement n |
| A4 | `fade_in_mosaic` |  | next | The picture comes back from dark (7E:0581 = $88) and out of a mosaic |
| A5 | `restart` |  | ends | Back to the title (83:ACEF) |
| A6 | `cave_enemies` |  | ends | Ancient Cave: put the enemies of this floor on the map. Does nothing on other maps, and then the script goes on |
| A7 | `follow n` | n:n | next | 0: the party does not follow the first figure, otherwise it does |
| A8 | `cave n` | n:n | next | 0: enter the Ancient Cave, the bag and the levels are put away; 1: come out of it, they come back |
| A9 | `arrive n, value` | n:x value:x | next | n below 2: point of the world map (7E:09E6); otherwise the place after a story change (7E:05C0, 7E:05C1) |
| AA | `clear_switches` |  | next | Clear the 32 switches of the map's machines (7F:D100) |
| AB | `if_dragon_eggs n` | n:n | next | Flag $FF is set when the party has n or more of item 43 |
| AC | `safe_place place, dir` | place:place dir:x | next | Place to which `reset` brings the party back (7E:05BD) |
| AD | `hide_eggs` |  | waits | Eight of the opened chests hold a dragon egg again (item 43), and the eggs leave the bag |
| AE | `mute n` | n:x | next | Sounds of scripts and letters off; $FF: on again |
| AF | `blink who, n` | who:who n:x | next | The person blinks; both halves of n: frames of a half |
| B0 | `blink_off who` | who:who | next | End of `blink` |
| B1 | `look_at who, other` | who:who other:who | next | The person looks at another one |
| B2 | `look_each who, other` | who:who other:who | next | Two persons look at each other |
| B3 | `party_look_at who` | who:who | next | All of the party look at a person |
| B4 | `change_layers to, from, layers` | to:area from:area layers:x | next frame | Copy the area `from` to the first corner of `to`; `layers`: backgrounds that are drawn anew |
| B5 | `forget_capsule` |  | next | The capsule monster stands on no map any more |
| B6 | `priority who, n` | who:who n:x | next | 7F:E316 of the person: in front of or behind the map |
| B7 | `revive_enemy who` | who:who | next | The enemy is there again, and moves (behaviour byte 2) |
| B8 | `stay_open` |  | next | The text that follows needs no button: the script ends at once and the window closes by itself after $F0 frames. If such a window is still open, this command ends the script instead |
| B9 | `fill_ip hero` | hero:hero | next | The IP of a hero who is not dead are full |
| BA | `take_off hero` | hero:hero | next | The hero takes off everything |
| BB | `show_report` |  | next | Show the page with the report of the game. Behind it the script is no longer marked as running, as with `capsule` |
| BC | `mode7_off` |  | ends | 83:8C8A, then the script ends |
| BD | `new_object who, piece` | who:who piece:x | next | Make an object, person $48 and up, that looks like a piece of the map |
| BE | `stop_be who` | who:who | next | The same as `stop` |
| BF | `act_with n, who, other` | n:x who:who other:who | next | Movement n of `other`, which uses `who` |
| C0 | `nudge_place who, x, y` | who:who x:s y:s | next | As `nudge`, and the person belongs to the tile below it from then on |
| C1 | `party_bytes a, b` | a:x b:x | next | 7F:D4F3 and 7F:D4F4, which behaviour programs read (83:E445) |
| C2 | `ring_4f id, place, n, size, tilt, turn` | id:x place:place n:x size:x tilt:x turn:x | next | As `ring` with sprites of effect $4F |
| C3 | `ring_4f_person id, who, n, size, tilt, turn` | id:x who:who n:x size:x tilt:x turn:x | next | As `ring_person` with sprites of effect $4F |
| C4 | `camera_to x, y` | x:n y:n | next | Aim the camera at a tile, speed 2 |
| C5 | `some_effects_off` |  | next | End bit 7 of 7E:1261 and bit 0 of 7E:1262 |
| C6 | `effect_person n, who` | n:x who:who | next | Start sprite effect n at a person |
| C7 | `draw_picture` |  | next frame | Draw both backgrounds and the sprites again |
| C8 | `ring_of id, place, effect, n, size, tilt, turn` | id:x place:place effect:x n:x size:x tilt:x turn:x | next | As `ring` with sprites of any effect |
| C9 | `ring_of_person id, who, effect, n, size, tilt, turn` | id:x who:who effect:x n:x size:x tilt:x turn:x | next | As `ring_person` with sprites of any effect |
| CA | `layer_bytes layer2, mode, speed` | layer2:n mode:x speed:x | next | How a layer moves with the camera: 7F:D020 and 7F:D021 of the layer. `layer2` is twice its number |
| CB | `text_speed n` | n:n | next | Frames between two letters (7E:0B52) |
| CC | `keep_level` |  | next | Keep the level at the last fight (7F:D4F7) as the mark 7E:0B62, unless it has one |

## Conditions

`test` works through a list. It keeps one result; `goto label` in the list jumps when the result is true, `else label` when it is false. Behind a jump that is not taken
the list goes on with the same result.

| In a script file | Bytes | True when |
|---|---|---|
| `flag $12` | $00, flag | the flag is set |
| `no flag $12` | $01, flag | the flag is clear |
| `and flag $12`, `and no flag $12` | $80, $81 | ... and the result so far is true |
| `or flag $12`, `or no flag $12` | $40, $41 | ... or the result so far is true |
| `var $12 >= 3` | $10 + k, variable, n | the comparison holds. k: 0 `==`, 1 `!=`, 2 `>=`, 3 `<=`, 4 `>`, 5 `<` |
| `goto label` | $20, word | jump if true |
| `else label` | $30, word | jump if false |
| `item $012 >= 1` | $C0 + k, item (word), n (word) | so many pieces of the item are in the bag |
| `hp maxim < 50`, `mp maxim < 50` | $C8 + k, $D0 + k, hero, n (word) | HP or MP of the hero |
| `always 0 != 0` | $D8 + k, byte, n (word) | compares a number that has nothing to do with the byte (80:A17F) |
| `maxim knows $03` | $E0, hero, spell | the hero has the spell |
| `level maxim >= 10` | $E8 + k, hero, n | level |
| `came == 2` | $F0 + k, byte, n | upper half of 7E:05B2, the direction in which the party came, on maps 0 and 1; $FF on all others |
| `dead $51` | $F8, person, byte | the enemy was beaten |

`and` and `or` exist for flags only; every other comparison forgets the result so far. Only `dead` keeps it when the enemy was not beaten.

## Camera

| In a script file | Bytes | |
|---|---|---|
| `camera_move arrive` | $00, $FF | wait until the camera is where it shall go |
| `camera_move tile, x, y, speed` | $60 + speed, x, y | go until the tile to the right of x, y is in the upper left corner |
| `camera_move place, n, speed` | $70 + speed, n | the same with a place of the map |
| `camera_move party, speed` | speed, 0 | go back to the party and follow it; waits until it is there |
| `camera_move up, tiles, speed` | $10 + speed, tiles | the same for `down` $20, `left` $30, `right` $40 |

## Scenes

| In a script file | Byte | |
|---|---|---|
| `scene white n` | 0 | the picture grows white (n not 0) or comes back from it (0) (80:BB70) |
| `scene special n` | 1 | 86:92DF for n = 2, 86:8000 for any other; scenes over the whole picture |
| `scene light n` | 2 | stripes of light by HDMA on (n not 0) or off (80:BAF1) |
| `scene reset` | 3 | the console starts again |
| `scene world n` | 4 | scene n on the world map (86:AEB1), then the map comes back |
| `scene staff n` | 5 | the staff (8E:B2EE) |
| `scene stop` | 6 | stands still for good |
| `scene picture n` | 7 | tiles 9F:BA80 to the picture memory (`Layer_SendLetterTiles` 84:82E7) |
| `scene dark n` | 8 | picture off, the text background emptied (80:BAA2) |

## Large letters

`big_text` empties the text background and writes letters of one tile, `tall_text` writes letters of two tiles, one over the other, without emptying it. `place` counts in bytes of the
background's map: 64 for a row, 2 for a letter. Only the letters of the tables 80:B15E and 80:B1F7 have tiles.
