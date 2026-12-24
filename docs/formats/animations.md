# The animations of the fights

Codec `tools/formats/animations/`, ranges `db/assets/animations.txt`, file `assets/animations/animations.txt`: what is seen when somebody strikes, casts a spell or uses an item, and the numbers of the damage.
`Animation_Play` (81:895E) runs them; the pictures are packed blocks (table 85:EF53), the palettes `colours/animations.gpl`.

```
python tools/formats/animations/cli.py extract
python tools/formats/animations/cli.py verify          both ways in a fresh directory, compared with the ROM
python tools/formats/animations/cli.py handlers        how far the code of every command reads, against commands.txt
python tools/formats/animations/cli.py errors          wrong files must give their messages
python tools/game/pictureproof.py play                 changed animations in the running game, beside the original
```

## In the ROM

95:8000 holds 256 words, the address of the script of each animation in bank 95, 0 for none. The number comes from the scripts of items, spells and enemies (`effect n`, `animation n`, [stats.md](stats.md)); `$40` + n is the
gesture of hero n at a spell, `$93` that of a capsule monster. 95:8200 holds 25 words more, for the sprites that show a digit or a word over a fighter (command `numbers`): 10 to 19 are digits.
Behind it lie the scripts. Commands name places by their address in the bank.

A script runs as a **track** or as a **sprite**. A track has no picture: it starts others, loads pictures and colours, moves the layers and the fighters. A sprite is made by a track or by another sprite and takes over
its four values (not with `new_sprite_round`); some go with their track, the others stay where they were made. It is drawn when a command has given it a picture.
There can be 30 tracks and 64 sprites at a time; when none is free the game hangs. The animation is over when no track and no sprite is left.

Each frame, every track and sprite whose wait is over runs its commands up to the next `wait` or `end`. An angle is a byte, `$40` a quarter of a circle.

## The text

```
animation 3 17            here begins the script of these numbers
digit 10                  the same for a digit or word
at_8E2F:                  a place, any name; other lines go to it
  loop1 4
  sprite0 at_8300
  wait
  next1
  end
  bytes $14 $22           bytes that are no command
```

`;` begins a comment. Numbers are decimal, or hexadecimal with `$`; a negative one may also be written as `$FF`. The file may grow up to the end of the bank: what lies behind it moves in a `--mod` build. The tools know every
address in the tables and commands, so the scripts may lie anywhere in the bank.

`; nothing starts what follows` marks scripts that neither the tables nor another script reaches: 1,274 commands, 1,077 of them in one piece at 95:E793.

The argument kinds in the list: `n` a byte, `s` a number with a sign (a byte; a word for `aim`, `place` and the values), `w` a word, `place` a place in the scripts. The four values of a track or sprite are named by 0, 2, 4 and 6.
"waits": the track or sprite goes on behind the command in a later frame. "The end": what stands behind the command is not reached from it. A number that is not in the list stops the game or hangs it.

## Commands

The list is written by `cli.py docs` from `tools/formats/animations/commands.txt`. "Used" counts the places that the animations of the game reach.

<!-- begin: cli.py docs -->
| Byte | Command | Used | | What it does |
|---|---|---|---|---|
| 00 | `end` | 841 | the end | the track or sprite is over |
| 01 | `wait` | 2328 | waits | waits as many frames as `set_delay` or `delay...` has said |
| 02 | `set_delay n` | 92 |  | frames for each wait |
| 03 | `goto place` | 78 | the end | the script goes on there |
| 04 | `call place` | 373 |  | goes on there; `return` comes back. One deep |
| 05 | `return` | 60 | the end | back behind the call |
| 06 | `goto_if_equal place n n` | 0 |  | goes there if the byte at this place of the track or sprite (`AnimThread`) has this value |
| 08 | `new_track place n n` | 4 |  | a track with this script at x, y |
| 09 | `track_each place` | 94 |  | a track for each fighter in the list of results (7E:4F0A), at the fighter's place |
| 0A | `new_sprite place s s n` | 65 |  | a sprite with this script, x, y beside its maker, and an angle |
| 0B | `routine n` | 67 |  | calls one of the 18 routines of the table 81:8E5C: waves and lights by HDMA |
| 0C | `track_at_actor place` | 57 |  | a track at the place of the one who acts |
| 0D | `track_at_owner place` | 9 |  | a track at the place of the fighter this one belongs to, but not when the number of the fighter is that of the actor |
| 0E | `track_dead place` | 2 |  | a track for each enemy and the capsule monster in the list of results that is dead |
| 0F | `goto_by_hero place place place place place place place` | 18 | the end | seven places: goes to the one of this hero, by the number of the hero. Stops the game for an enemy or the capsule monster |
| 10 | `loop1 n` | 772 |  | what follows runs so many times, up to `next1` |
| 11 | `loop2 n` | 94 |  | as `loop1`, a second counter |
| 12 | `loop3 n` | 8 |  | as `loop1`, a third counter |
| 13 | `loop4 n` | 0 |  | as `loop1`, a fourth counter |
| 18 | `next1` | 769 |  | back to the start of the loop, or on when it has run often enough |
| 19 | `next2` | 94 |  | the end of the second loop |
| 1A | `next3` | 8 |  | the end of the third loop |
| 1B | `next4` | 0 |  | the end of the fourth loop |
| 20 | `picture n w w` | 146 |  | an own picture and map for the effect, two numbers of the table 85:EF53 (packed blocks; one that holds 0: none). In front of them the mode of the layers; from 4 on it depends on the side of the target |
| 21 | `set_screen n n` | 16 |  | puts the second number into this byte of the values for the screen (7E:123C) |
| 22 | `map_size n` | 68 |  | size and place of the map of layer 3 |
| 23 | `nothing` | 0 |  | does nothing |
| 27 | `unpack w w` | 90 |  | unpacks a block (number of the table 85:EF53) to this address. The bank is the byte in the cell $007E |
| 28 | `colors_back n w` | 0 |  | the saved colours again, from this row on. The low byte of the word is the first colour in it, the high byte how many |
| 2C | `colors n n n w` | 4 |  | loads colours: row, first colour, how many, and the palette of `colours/animations.gpl` |
| 2D | `clear_map` | 28 |  | empties the map of the effect |
| 2E | `clear_text` | 0 |  | empties the map of the text |
| 30 | `move_map s s` | 137 |  | moves the layer of the effect by x, y |
| 31 | `place_map s s` | 22 |  | puts the layer of the effect at x, y |
| 33 | `move_back s s` | 5 |  | moves the layer of the background by x, y |
| 34 | `place_back s s` | 24 |  | puts the layer of the background at x, y |
| 50 | `copy_rect n n n n n n` | 26 |  | copies a rectangle from the map of the picture (7E:3800) into the map that is shown (7E:3000): column and row there, column and row here, width, height |
| 51 | `set_light n s` | 302 |  | row of colours, light from -$40 (black) over 0 to $40 (white) |
| 52 | `copy_rect_here n n` | 72 |  | copies a rectangle of the map to the place of this track; its size is that of the fighter for whom the track was started |
| 53 | `nothing2` | 0 |  | does nothing |
| 54 | `add_light n s` | 622 |  | row of colours, added to its light, which stays between -$40 and $40 |
| 55 | `show_state` | 3 |  | draws the values of the party anew |
| 56 | `track_if_critical place` | 13 |  | a track with this script if the blow was critical (criticalCount is not 0) |
| 59 | `send_map n` | 3 |  | sends the map at 7E:3800 to this place of the video memory (table 97:B554) |
| 5A | `back_off` | 4 |  | stops the movement of the background and sends the map at 7E:3800 to place 4 |
| 5B | `back_on` | 4 |  | the background again: copies its map to 7E:3800, sends that to place 4 and starts the movement |
| 5C | `upload w w w` | 7 |  | unpacks a block (number of the table 85:EF53) and sends it to this address of the video memory, so many bytes |
| 5D | `upload2 w w w` | 5 |  | the same as `upload` |
| 5E | `iris n` | 19 |  | a round window whose radius is this value of the track; when the value is $FF it ends. Window 2 masks the rest of the picture |
| 5F | `shutter n` | 4 |  | a window over the middle that is as wide as twice this value of the track; from $7C on the whole width |
| 60 | `place_hero s s` | 70 |  | how far the hero stands away from the usual place, x, y. Nothing for an enemy or the capsule monster |
| 61 | `pose n` | 42 |  | the pose of the hero. Nothing for an enemy or the capsule monster |
| 62 | `enemy_mode n` | 4 |  | enemies in the map (1) or as sprites (2), and sends pictures and colours at once |
| 63 | `skip n` | 0 |  | reads the byte and does nothing |
| 64 | `mirror_enemy` | 2 |  | mirrors the picture of the enemy, or turns it back; nothing for the party |
| 65 | `move s s` | 2 |  | moves the fighter by x, y: a hero's sprites, or the place of an enemy. A hero's x is counted from the hero's y, a fault of the original |
| 66 | `show n` | 2 |  | $80 shows the picture of the enemy or of the capsule monster, 0 hides it. Nothing for a hero |
| 67 | `pose_if_well n` | 2 |  | as `pose`, but only if the hero is not dead, poisoned, paralyzed or asleep |
| 68 | `mirror_capsule` | 2 |  | mirrors the picture of the capsule monster, or turns it back; nothing for others |
| 69 | `move_capsule s s` | 2 |  | moves the capsule monster by x, y |
| 6A | `pose_back` | 12 |  | the hero's pose as it was before |
| 6B | `enemy_mode_soon n` | 2 |  | as `enemy_mode`, sent with the next frame |
| 70 | `sound n` | 183 |  | a sound |
| 71 | `numbers` | 2 |  | a sprite for each digit or word of every entry in the list of results |
| 72 | `sound_if_two n` | 2 |  | a sound, but only when the first two tracks are both in use and no enemy is drawn as the background |
| 80 | `turn_from_start n` | 0 |  | the angle becomes the one at the start plus this |
| 81 | `turn s` | 152 |  | added to the angle |
| 82 | `aim s s` | 0 |  | the angle from here to x, y |
| 83 | `forward w` | 0 |  | goes so far along its angle, in pixels |
| 84 | `back w` | 0 |  | goes so far against its angle |
| 85 | `back_turned n w` | 20 |  | goes so far against the angle plus the first number |
| 87 | `shape w` | 547 |  | the picture of the sprite in one word as in the memory of the sprites: tile, colours, layer, size, mirrored or not |
| 88 | `shape_high w` | 0 |  | as `shape`, from the second half of the tiles |
| 89 | `shape_long n n n n` | 0 |  | mirror bits, tile, layer, size |
| 8E | `new_sprite_on_track place s s n` | 27 |  | a sprite that goes with this track: script, x, y, angle |
| 8F | `hide` | 1 |  | the sprite is not drawn |
| 90 | `alone` | 3 |  | the sprite no longer goes with its track |
| 91 | `scatter n n` | 173 |  | which of the four places (x, y from the track, x, y of the track: table 81:A25F), and how far: sets it to a random number around 0 |
| 94 | `around n w` | 0 |  | puts x, y at this angle and distance around the place of the track. The place is added twice |
| 95 | `place s s` | 0 |  | x, y from the track |
| 96 | `new_sprite_round place n w n` | 0 |  | a sprite with this script, put at this angle and distance around the track, and an angle of its own |
| 97 | `orbit n n` | 0 |  | puts x, y at an angle and distance that are values of the sprite |
| 98 | `mirror n` | 19 |  | the mirror bits |
| 99 | `tile n` | 71 |  | the tile |
| 9A | `palette n` | 0 |  | colours and half of the tiles |
| 9B | `tile_from n` | 0 |  | the tile is this value of the sprite |
| 9C | `layer n` | 0 |  | the layer of the sprite |
| 9D | `size n` | 0 |  | 1: a large sprite |
| C0 | `set_value n s` | 437 |  | sets one of the four values |
| C1 | `add_value n s` | 510 |  | adds to one of the four values |
| C2 | `random_value n` | 24 |  | sets one of the four values to an even random number below 256 |
| D0 | `sprite0 place` | 201 |  | a sprite with this script at the place of its maker, angle 0 |
| D1 | `sprite80 place` | 121 |  | as `sprite0`, angle $80 |
| D2 | `sprite_angle place n` | 51 |  | as `sprite0`, with an angle |
| D3 | `sprite_far place` | 14 |  | a sprite 50 to the right and 50 down, angle $20 |
| D4 | `on_track0 place` | 5 |  | a sprite that goes with this track, angle 0 |
| D5 | `on_track80 place` | 8 |  | as `on_track0`, angle $80 |
| D6 | `on_track_right place` | 10 |  | as `on_track0`, 16 to the right |
| D7 | `on_track_up place` | 10 |  | as `on_track0`, 16 up |
| D8 | `on_track_angle place n` | 4 |  | as `on_track0`, with an angle |
| D9 | `on_track_y place s` | 27 |  | as `on_track0`, so far down |
| DA | `tile_plain n` | 14 |  | the tile, on layer 3, small, not mirrored |
| DB | `tile_of_value` | 188 |  | the tile is the third value of the sprite |
| DC | `orbit_values` | 220 |  | puts x, y at the angle of the first and the distance of the second value |
| DD | `colors1 w` | 81 |  | a palette of `colours/animations.gpl` into row 1 (from colour 16) |
| DE | `colors9 w` | 19 |  | the same into row 9 |
| DF | `colors10 w` | 81 |  | the same into row 10 |
| E0 | `delay1` | 456 |  | a wait is one frame |
| E1 | `delay2` | 99 |  | a wait is 2 frames |
| E2 | `delay3` | 107 |  | a wait is 3 frames |
| E3 | `delay4` | 47 |  | a wait is 4 frames |
| E4 | `delay5` | 50 |  | a wait is 5 frames |
| E5 | `delay6` | 15 |  | a wait is 6 frames |
| E6 | `delay8` | 12 |  | a wait is 8 frames |
| E7 | `delay10` | 31 |  | a wait is 10 frames |
| E8 | `delay20` | 15 |  | a wait is 20 frames |
| E9 | `track0 place` | 93 |  | a track with this script at 0, 0 |
| EA | `track_middle place n` | 49 |  | a track with this script at x = 128 and this y |
| EB | `send_map0` | 54 |  | as `send_map 0` |
| EC | `forward_byte n` | 103 |  | as `forward` |
| ED | `back_byte n` | 44 |  | as `back` |
| EE | `forward1` | 42 |  | as `forward 1` |
| EF | `forward2` | 103 |  | as `forward 2` |
| F0 | `forward3` | 49 |  | as `forward 3` |
| F1 | `forward4` | 36 |  | as `forward 4` |
<!-- end -->
