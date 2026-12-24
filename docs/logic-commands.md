# Commands of the map logic

`docs/map-logic.md` says what the map logic is and how it runs. This page is made from `tools/formats/logic/commands.txt` with `python tools/formats/logic/cli.py docs`;
`python tools/formats/logic/cli.py handlers` follows every path through the handlers and compares the number of bytes they take with it, and `python tools/formats/logic/cli.py uses NAME ...`
shows where commands stand.

A command is a byte and its parameters, one byte each; a label is a word, the offset from the start of the map's block. Numbers $07, $2C, $2D, $2E, $56, $62, $93, $9B, $AC, $AD do what `end` does.

| Type | In a file | |
|---|---|---|
| n, x | `12`, `$0C` | a number |
| s | `-3` | a number with a sign |
| flag | `$27` | a flag of the map logic, $00 to $9F |
| var | `$A0` to `$BF` | a variable of one byte |
| place | `$2A`, `$E0`, `here` | a row of table `logic_places` of the map's record, its number + $20; or the upper left corner of an area in RAM; or the own place of the thread |
| where | `$2A`, `$61`, `$80`, `$E0`, `here` | a place; an area of table `logic_areas`, its number + $60; a list of areas, its number + $80; an area in RAM |
| area | `$E0` to `$FA` | an area in RAM |
| door | `$05`, `$C5` | a door of the map's record, its number with or without $C0 |
| piece | `$2A` | a piece of the map's record |
| thing | `$00` to `$2F` | a slot of the list of things that lie on the map |
| slot | `$00` to `$27` | a slot of the list of persons |
| person | `$01` | a person of the map; its number in the list of persons is $4F more |
| cell | `left`, `top`, `right`, `bottom` | an edge of an area in RAM |
| args | `$22 arg1` | up to three values for a new thread, with spaces between them; $FF ends them |
| people | `$01 $02` | persons, up to $FF |
| to | `l5` | a label |

A `*` in the table: the value may also be `arg1`, `arg2`, `arg3` ($FC to $FE), an argument of the thread, or `asked` ($FB), the number of the place or area that the thread asked for last
(for a program that has just begun, the number of its entry). `asked` works for flag, door, var and piece; for a place, $FB is `here`. A variable stands for what is in it with where, thing, slot and
a value, and with a place too, except in `put`, `put_above`, `put_plain`, `put_hidden`, `put_var`, `take`, `lay`, `effect`, `find`, `goto_if_hole` and `goto_if_not_hole`.

How it goes on: `next` with the command behind it, `jumps` there or to the label, `waits`: later, `ends` the thread, `cond`: with the command behind it; the answer stays in the thread.

| No. | In a file | Types | Goes on | What it does |
|---|---|---|---|---|
| 00 | `end` |  | ends | The thread ends |
| 01 | `goto_if flag, to` | flag: flag\*, to: to | jumps | Jump if the flag is set |
| 02 | `open door` | door: door\* | next | Open a door, if it is closed; it opens at once while the picture is off, else with its movement |
| 03 | `close door` | door: door\* | next | Close a door, if it is open and the party does not stand in it |
| 04 | `goto_if_thing where, kind, to` | where: where\*, kind: x, to: to | jumps | Jump if a thing of this kind lies at the place or in the area |
| 05 | `watch_thing where, kind` | where: where\*, kind: x | cond | Is a thing of this kind there? |
| 06 | `put at, piece` | at: place\*, piece: piece\* | next | Copy a piece of the map to the place, its upper left corner. Things that lie there are taken away before and come back |
| 08 | `set flag` | flag: flag\* | next | Set the flag |
| 09 | `clear flag` | flag: flag\* | next | Clear the flag |
| 0A | `goto to` | to: to | jumps | Jump |
| 0B | `sound n` | n: x | next | Play a sound effect |
| 0C | `goto_if_not flag, to` | flag: flag\*, to: to | jumps | Jump if the flag is clear |
| 0D | `goto_if_facing facing, to` | facing: n, to: to | jumps | Jump if the party looks this way: 0 down, 2 left, 4 up, 6 right |
| 0E | `put_above at, piece` | at: place\*, piece: piece\* | next | As `put`, but the place is the lower left corner of the piece |
| 0F | `goto_if_hole at, to` | at: place\*, to: to | jumps | Jump if the metatile there has bit 0 of its first kind byte (7F:D296) |
| 10 | `redraw` |  | next | Draw the whole picture anew |
| 11 | `wait frames` | frames: n | waits | Go on after so many frames, 1 to 127. With 0 the thread never goes on |
| 12 | `goto_if_party where, to` | where: where\*, to: to | jumps | Jump if the party stands there |
| 13 | `watch_party where` | where: where\* | cond | Does the party stand there? |
| 14 | `goto_if_free where, to` | where: where\*, to: to | jumps | Jump if the flag with the number of the place is set, or nobody and nothing stands there |
| 15 | `watch_any where` | where: where\* | cond | Does somebody or something stand there? |
| 16 | `goto_if_any where, to` | where: where\*, to: to | jumps | Jump if somebody or something stands there |
| 17 | `watch_block where` | where: where\* | cond | Does a thing lie there? |
| 18 | `goto_if_block where, to` | where: where\*, to: to | jumps | Jump if a thing lies there |
| 19 | `goto_if_false to` | to: to | jumps | Jump if the last answer was no |
| 1A | `exit n` | n: n | next | Leave the map as through exit n of its record |
| 1B | `register n, value` | n: x, value: x | next | Write a value to the register $2100 + n |
| 1C | `shake range, often` | range: x, often: x | next | The picture shakes, up or down or to the sides, by up to half of `range` pixels; `often` of 255 frames change it |
| 1D | `shake_end` |  | next | End of the shaking and the other effects of the picture |
| 1E | `goto_unless_new same, no` | same: to, no: to | jumps | Jump to the first label if the answer is the same as the last time, to the second if it is a new no; go on after a new yes |
| 1F | `put_xy x, y, piece` | x: n\*, y: n\*, piece: piece\* | next | As `put`, with the place in numbers |
| 20 | `goto_unless_beaten who, to` | who: people, to: to | jumps | Jump if one of these persons is not beaten |
| 21 | `take_xy x, y` | x: n, y: n | next | Take the thing away that lies there; without one, take away the thing of the map itself |
| 22 | `take at` | at: place\* | next | As `take_xy`, with a place |
| 23 | `party_move_facing n` | n: x | next | Person 0 does movement n + its direction |
| 24 | `effect_xy x, y, n` | x: n, y: n, n: x\* | next | An effect of the picture at the place in numbers |
| 25 | `effect at, n` | at: place\*, n: x\* | next | An effect of the picture at the place |
| 26 | `thread_if_new args, to` | args: args, to: to | next | If the last answer is a new one: start a thread at the label, with these arguments |
| 27 | `thread args, to` | args: args, to: to | next | Start a thread at the label, with these arguments |
| 28 | `door door` | door: door\* | next | Open the door if the last answer was yes, close it if it was no |
| 29 | `flag` |  | next | The flag with the number of the place that was asked for last becomes the last answer |
| 2A | `lay at, kind` | at: place\*, kind: n | next | Lay a thing of this kind (number of its piece) there |
| 2B | `goto_unless_left to` | to: to | jumps | Jump unless the last answer is a new no |
| 2F | `var var, value` | var: var\*, value: x\* | next | Variable = value |
| 30 | `add var, n` | var: var\*, n: x | next | Variable = variable + n |
| 31 | `sub var, n` | var: var\*, n: x | next | Variable = variable - n |
| 32 | `inc var` | var: var\* | next | Variable + 1 |
| 33 | `dec var` | var: var\* | next | Variable - 1 |
| 34 | `var_n var, n` | var: var\*, n: x | next | Variable = n, and nothing else than a number |
| 35 | `goto_if_eq_n var, n, to` | var: var\*, n: x, to: to | jumps | Jump if the variable is n |
| 36 | `goto_if_ne_n var, n, to` | var: var\*, n: x, to: to | jumps | Jump if the variable is not n |
| 37 | `goto_if_gt_n var, n, to` | var: var\*, n: x, to: to | jumps | Jump if the variable is greater than n |
| 38 | `goto_if_lt_n var, n, to` | var: var\*, n: x, to: to | jumps | Jump if the variable is less than n; with n = 0 always |
| 39 | `goto_if_ge_n var, n, to` | var: var\*, n: x, to: to | jumps | Jump if the variable is n or more; with n = 0 never |
| 3A | `goto_if_le_n var, n, to` | var: var\*, n: x, to: to | jumps | Jump if the variable is n or less |
| 3B | `goto_if_eq var, value, to` | var: var\*, value: x\*, to: to | jumps | Jump if the variable is the value |
| 3C | `goto_if_ne var, value, to` | var: var\*, value: x\*, to: to | jumps | Jump if the variable is not the value |
| 3D | `goto_if_gt var, value, to` | var: var\*, value: x\*, to: to | jumps | Jump if the variable is greater |
| 3E | `goto_if_lt var, value, to` | var: var\*, value: x\*, to: to | jumps | Jump if the variable is less; with 0 always |
| 3F | `goto_if_ge var, value, to` | var: var\*, value: x\*, to: to | jumps | Jump if the variable is the value or more; with 0 never |
| 40 | `goto_if_le var, value, to` | var: var\*, value: x\*, to: to | jumps | Jump if the variable is the value or less |
| 41 | `left area, n` | area: area\*, n: n | next | Left edge of an area in RAM = n |
| 42 | `left_add area, n` | area: area\*, n: n | next | Left edge + n |
| 43 | `left_sub area, n` | area: area\*, n: n | next | Left edge - n |
| 44 | `left_inc area` | area: area\* | next | Left edge + 1 |
| 45 | `left_dec area` | area: area\* | next | Left edge - 1 |
| 46 | `top area, n` | area: area\*, n: n | next | Upper edge = n |
| 47 | `top_add area, n` | area: area\*, n: n | next | Upper edge + n |
| 48 | `top_sub area, n` | area: area\*, n: n | next | Upper edge - n |
| 49 | `top_inc area` | area: area\* | next | Upper edge + 1 |
| 4A | `top_dec area` | area: area\* | next | Upper edge - 1 |
| 4B | `right area, n` | area: area\*, n: n | next | Right edge (the first column that is not in the area) = n |
| 4C | `right_add area, n` | area: area\*, n: n | next | Right edge + n |
| 4D | `right_sub area, n` | area: area\*, n: n | next | Right edge - n |
| 4E | `right_inc area` | area: area\* | next | Right edge + 1 |
| 4F | `right_dec area` | area: area\* | next | Right edge - 1 |
| 50 | `bottom area, n` | area: area\*, n: n | next | Lower edge (the first row that is not in the area) = n |
| 51 | `bottom_add area, n` | area: area\*, n: n | next | Lower edge + n |
| 52 | `bottom_sub area, n` | area: area\*, n: n | next | Lower edge - n |
| 53 | `bottom_inc area` | area: area\* | next | Lower edge + 1 |
| 54 | `bottom_dec area` | area: area\* | next | Lower edge - 1 |
| 55 | `area area, where` | area: area, where: where\* | next | An area in RAM = a place or an area. A place sets the left and the upper edge only; the others get what the command before left behind |
| 57 | `nothing` |  | next | Nothing |
| 58 | `layer_move layer, x, y, speedx, speedy` | layer: n, x: s, y: s, speedx: x, speedy: x | next | A layer moves by x and y pixels, with these speeds |
| 59 | `layer_free` |  | next | Take the layers from the camera, or give them back to it |
| 5A | `push_up thing, speed` | thing: thing\*, speed: x | next | The thing moves one square up, if the way is free |
| 5B | `push_down thing, speed` | thing: thing\*, speed: x | next | The thing moves one square down, if the way is free |
| 5C | `push_left thing, speed` | thing: thing\*, speed: x | next | The thing moves one square to the left, if the way is free |
| 5D | `push_right thing, speed` | thing: thing\*, speed: x | next | The thing moves one square to the right, if the way is free |
| 5E | `find var, at` | var: var, at: place\* | next | Variable = slot of the thing that lies there, $FF without one |
| 5F | `wait_thing thing` | thing: thing\* | waits | Until the thing has ended its movement |
| 60 | `person_gone who` | who: person | next | The person is not seen any more and counts as beaten (bit 5 of 7E:0736) |
| 61 | `person_back who` | who: person | next | The person is there again; if it was beaten, its enemies are chosen anew |
| 63 | `start` |  | ends | Start the program of event 0 (`ready`) anew and end |
| 64 | `slide_up area, piece, speed` | area: where\*, piece: piece\*, speed: x | next | A piece of the map moves as a figure from the area one square up; the left and the upper edge of the area in RAM move with it, the others stay |
| 65 | `slide_down area, piece, speed` | area: where\*, piece: piece\*, speed: x | next | A piece of the map moves as a figure from the area one square down; the left and the upper edge of the area in RAM move with it, the others stay |
| 66 | `slide_left area, piece, speed` | area: where\*, piece: piece\*, speed: x | next | A piece of the map moves as a figure from the area one square to the left; the left and the upper edge of the area in RAM move with it, the others stay |
| 67 | `slide_right area, piece, speed` | area: where\*, piece: piece\*, speed: x | next | A piece of the map moves as a figure from the area one square to the right; the left and the upper edge of the area in RAM move with it, the others stay |
| 68 | `wait_person slot` | slot: slot\* | waits | Until the person in this slot has ended its movement |
| 69 | `area_n area, where` | area: area\*, where: where\* | next | As `area`; the number of the area may be a variable |
| 6A | `party_move n` | n: x | next | Person 0 does movement n |
| 6B | `wait_party` |  | waits | Until the party has ended its movement |
| 6C | `goto_if_not_hole at, to` | at: place\*, to: to | jumps | The opposite of `goto_if_hole` |
| 6D | `goto_if_not_party where, to` | where: where\*, to: to | jumps | Jump if the party does not stand there |
| 6E | `goto_if_not_any where, to` | where: where\*, to: to | jumps | Jump if nobody and nothing stands there |
| 6F | `goto_if_not_block where, to` | where: where\*, to: to | jumps | Jump if no thing lies there |
| 70 | `goto_if_not_thing where, kind, to` | where: where\*, kind: x, to: to | jumps | Jump if no thing of this kind lies there |
| 71 | `goto_if_not_facing facing, to` | facing: n, to: to | jumps | Jump if the party does not look this way |
| 72 | `watch_person where` | where: where\* | cond | Does somebody stand there? |
| 73 | `goto_if_person where, to` | where: where\*, to: to | jumps | Jump if somebody stands there |
| 74 | `goto_if_not_person where, to` | where: where\*, to: to | jumps | Jump if nobody stands there |
| 75 | `watch_hold kind` | kind: x | cond | Does the party hold a thing of this kind? |
| 76 | `goto_if_hold kind, to` | kind: x, to: to | jumps | Jump if the party holds a thing of this kind |
| 77 | `goto_if_not_hold kind, to` | kind: x, to: to | jumps | Jump if the party does not hold a thing of this kind |
| 78 | `effects where, count, n` | where: where\*, count: n, n: x\* | next | So many effects at chance places of the area |
| 79 | `party_height n` | n: x | next | Height at which the first figure of the party is drawn (7F:E316): bits 4 and 5 the priority of its sprites, bit 0 behind all others, bit 1 in front of all |
| 7A | `put_plain at, piece` | at: place\*, piece: piece\* | next | As `put`, without care for the things that lie there |
| 7B | `layers_step` |  | next | One frame of the movement of the layers (8E:BD77) |
| 7C | `fly_up area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `slide_up`; n is the height of the figure (7F:E316) |
| 7D | `fly_down area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `slide_down` |
| 7E | `fly_left area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `slide_left` |
| 7F | `fly_right area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `slide_right` |
| 80 | `figure area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | A piece of the map as a figure that stays where it is |
| 81 | `figure_right area, piece, speed` | area: where\*, piece: piece\*, speed: x | next | A piece of the map as a figure that stays where it is (movement $5C); the left and the upper edge of the area in RAM move to the right, the others stay |
| 82 | `area_of_thing area, thing` | area: area\*, thing: thing\* | next | An area in RAM = the square of the thing; nothing if there is none |
| 83 | `width area, n` | area: area, n: n | next | Right edge = left edge + n |
| 84 | `height area, n` | area: area, n: n | next | Lower edge = upper edge + n |
| 85 | `restart_at at, facing` | at: place\*, facing: n | next | Where the party stands after `restart` |
| 86 | `restart` |  | next | The map begins anew, as with the spell Reset |
| 87 | `watch_same layers, at, other` | layers: x, at: place\*, other: place\* | cond | Have the two places the same metatile in at least one of these layers (bit 0 = the first layer)? |
| 88 | `goto_if_same layers, at, other, to` | layers: x, at: place\*, other: place\*, to: to | jumps | Jump if the two places have the same metatile in one of the layers |
| 89 | `goto_if_not_same layers, at, other, to` | layers: x, at: place\*, other: place\*, to: to | jumps | Jump if they have not the same metatile in any of the layers |
| 8A | `figure_end slot` | slot: slot\* | next | The figure in this slot does movement $5D |
| 8B | `figure_remove slot` | slot: slot\* | next | The figure in this slot is gone |
| 8C | `persons_step` |  | next | One frame of the persons while the party stands still |
| 8D | `copy_area layers, at, from` | layers: x, at: place\*, from: where\* | next | Copy an area of the map to the place, in these layers |
| 8E | `copy_block layers, at, from, width, height` | layers: x, at: place\*, from: place\*, width: n\*, height: n\* | next | The same with a corner and a size |
| 8F | `chest n` | n: n | next | Draw a treasure chest as it is, open or closed; if it is not one of this map, call 85:8415 with 86:8743 |
| 90 | `redraw_area where` | where: where\* | next | Draw an area anew |
| 91 | `put_hidden at, piece` | at: place\*, piece: piece\* | next | As `put`, without drawing |
| 92 | `copy_area_hidden layers, at, from` | layers: x, at: place\*, from: where\* | next | As `copy_area`, without drawing |
| 94 | `watch_piece at, piece` | at: place\*, piece: piece | cond | Does the map look there as the piece does? |
| 95 | `goto_if_piece at, piece, to` | at: place\*, piece: piece, to: to | jumps | Jump if the map looks there as the piece does |
| 96 | `goto_if_not_piece at, piece, to` | at: place\*, piece: piece, to: to | jumps | Jump if the map does not look there as the piece does |
| 97 | `step_down who` | who: person | next | The person walks one square down |
| 98 | `step_left who` | who: person | next | The person walks one square to the left |
| 99 | `step_up who` | who: person | next | The person walks one square up |
| 9A | `step_right who` | who: person | next | The person walks one square to the right |
| 9C | `floor var, at` | var: var\*, at: place\* | next | Variable = height of the place (0-3) |
| 9D | `get_edge var, area, cell` | var: var\*, area: area\*, cell: cell | next | Variable = an edge of an area in RAM: cell $00 left, $40 top, $80 right, $C0 bottom |
| 9E | `set_edge var, area, cell` | var: var\*, area: area\*, cell: cell | next | An edge of an area in RAM = the variable |
| 9F | `same_place at, other` | at: place\*, other: place\* | next | Flag $5F = are the two the same place? |
| A0 | `mark_open door` | door: door\* | next | The door counts as open; nothing is drawn |
| A1 | `mark_closed door` | door: door\* | next | The door counts as closed; nothing is drawn |
| A2 | `redraw_rooms` |  | next | The main loop draws the map anew with the rooms shown that the party can see (8E:B28F) |
| A3 | `carry_up area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `fly_up`; the piece may be a variable |
| A4 | `carry_down area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `fly_down` |
| A5 | `carry_left area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `fly_left` |
| A6 | `carry_right area, piece, speed, n` | area: where\*, piece: piece\*, speed: x, n: x | next | As `fly_right` |
| A7 | `kind at` | at: place\* | next | Variable $BF = kind of the metatile there |
| A8 | `put_var at, piece` | at: place\*, piece: piece\* | next | As `put`; the piece may be a variable. How much of it is put is what an earlier `put` has set |
| A9 | `call args, to` | args: args, to: to | next | Run the program at the label with these arguments and come back |
| AA | `return` |  | jumps | Back behind the `call` |
| AB | `forget_door` |  | next | 7F:D0BF = $FF: the party is in no door |
| AE | `held_move n` | n: x | next | The thing the party holds does movement n |
| AF | `figure_up area, slot, speed` | area: where\*, slot: slot\*, speed: x | next | The figure in this slot moves one square up, and with it the left and the upper edge of the area in RAM |
| B0 | `figure_down area, slot, speed` | area: where\*, slot: slot\*, speed: x | next | The figure in this slot moves one square down |
| B1 | `figure_left area, slot, speed` | area: where\*, slot: slot\*, speed: x | next | The figure in this slot moves one square to the left |
| B2 | `figure_to_right area, slot, speed` | area: where\*, slot: slot\*, speed: x | next | The figure in this slot moves one square to the right |
| B3 | `figure_still area, piece, n` | area: where\*, piece: piece\*, n: x | next | A piece of the map as a figure; n is its height (7F:E316) |
| B4 | `camera_move x, y, speed` | x: s, y: s, speed: x | next | The camera moves by x and y pixels |
| B5 | `camera_end` |  | next | End of the camera's movement |
| B6 | `party_hide` |  | next | The party is not seen |
| B7 | `party_show` |  | next | The party is seen again |
| B8 | `hold_picture` |  | next | The table of the sprites is not sent any more (bit 0 of $72), so that several figures change at once |
| B9 | `free_picture` |  | next | The table of the sprites is sent again (bit 0 of $72), and the persons go on for one frame |
| BA | `chest_place chest, at` | chest: n, at: place\* | next | The place of a treasure chest in the map's record changes |
| BB | `story n` | n: n | next | Start script n of the table `story` of the event scripts |
| BC | `person_at who, at` | who: person, at: place\* | next | The person stands there from now on |
| BD | `effects_state n` | n: x | next | The state (7F:E33E) of all 32 effects = n |
| BE | `camera_party x, y` | x: s, y: s | next | The camera looks at the party's place + x, y squares |
