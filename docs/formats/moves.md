# The programs of motions, effects and behaviours

Codec `tools/formats/moves/`, ranges `db/assets/moves.txt`, files `assets/moves/`. How the game runs them is in [../actor.md](../actor.md).

| File | Range | Numbers | |
|---|---|---|---|
| `motions.txt` | 91:8000-8EC7 | 160 | one step, a turn, a jump, a gesture |
| `effects.txt` | 91:8EC7-9AFF | 96 | the tools, sparks, smoke, signs over a person |
| `behaviours.txt` | 91:A1D4-A807 | 64 | what a person does by itself |

```
python tools/formats/moves/cli.py extract
python tools/formats/moves/cli.py verify          both ways in a fresh directory, compared with the ROM
python tools/formats/moves/cli.py handlers        every path through the code of every command against commands.txt
python tools/formats/moves/cli.py errors          wrong files must give their messages
```

## In the ROM

Each range begins with a table of words, one for each number: the distance of the program from the start of the range, 0 for none. Then come
the programs, one command after the other: a byte, then its arguments. Places in a program are distances from the start of the range too, so a
range holds no address and can lie anywhere in its bank.

The byte of a behaviour is the number of its handler. For motions and effects the upper half chooses the handler and the lower half is
an argument, except for some upper halves (`Dx`, `Ex`, `Fx` of motions, `1x`, `2x`, `8x`, `Ex`, `Fx` of effects) that have a table of their
own for the lower half.

## The text

```
count 64                  how many numbers the table has; once, in front of everything

behaviour 0 5             a program with its numbers (motion and effect in the other files)
at_080:                   a place, any name; other lines go to it
  wait_long 50 4
  step_random
  goto at_080
  bytes $14 $22           bytes that no program reaches
```

`;` begins a comment. Numbers are decimal, or hexadecimal with `$`. A program that does not end goes on into the next one. The files may grow: what
lies behind them in the bank moves in a `--mod` build.

The argument kinds in the lists: `n` a byte, `s` a byte with a sign, `xy` two numbers from -8 to 7, `w` a word, `place` a place in the program,
`m` a motion, `e` an effect, `l` a look, `p` a picture, `f` a facing (0 down, 2 left, 4 up, 6 right).

The next column tells what comes after the command:

| | |
|---|---|
| ends the turn | the turn of a behaviour or the frame of a motion or effect is over; the next one goes on behind the command |
| goes on | the next command runs at once |
| stays until it is done | as the first, but the command comes again |
| the end | what stands behind it is not reached from here |

## Commands

The lists are written by `cli.py docs` from `tools/formats/moves/commands.txt`. "Used" counts the places in the programs of the game.

<!-- begin: cli.py docs -->
### Behaviours

| Byte | Command | Used | | What it does |
|---|---|---|---|---|
| 00 | `up` | 33 | ends the turn | a step up (motion 0) |
| 01 | `down` | 32 | ends the turn | a step down |
| 02 | `left` | 34 | ends the turn | a step to the left |
| 03 | `right` | 34 | ends the turn | a step to the right |
| 08 | `against n` | 4 | ends the turn | motion $18 + n without a test: a step against something, n = 0 up, 1 down, 2 left, 3 right |
| 09 | `wait_random n n` | 50 | ends the turn | waits a number below the first plus the second; in a dungeon it counts the moves of the party, else frames |
| 0A | `rest` | 0 | the end | does nothing any more |
| 0B | `wait_long n n` | 9 | ends the turn | waits 8 times: the first plus a number below the second |
| 0C | `speed n` | 18 | goes on | pixels of a step in four frames |
| 0D | `fix_heading` | 0 | goes on | the picture keeps its direction |
| 0E | `free_heading` | 0 | goes on | the picture turns with the steps again |
| 0F | `stop` | 0 | the end | ends the walk that a script has asked for; the person stands still, a monster of a dungeon goes back to behaviour 9 |
| 10 | `to_party` | 17 | ends the turn | a step nearer to the party, across and down in turns |
| 11 | `to_chest n place` | 1 | goes on | a step nearer to the first chest that is n squares away or less; goes to the place if there is none |
| 12 | `walk_to n n` | 0 | stays until it is done | walks to x, y |
| 13 | `to_door n place` | 1 | goes on | as to_chest, for a door |
| 15 | `by_pad` | 1 | ends the turn | a step as the pad says |
| 16 | `step_random` | 19 | ends the turn | a step in any direction |
| 17 | `rest2` | 1 | the end | the same as rest |
| 18 | `put n n` | 0 | goes on | is at x, y at once |
| 19 | `follow` | 1 | ends the turn | takes the step from the trail of the party that is as old as the place in the row |
| 1A | `free_moves n` | 9 | goes on | the next n moves come without waiting |
| 1B | `wait n` | 0 | ends the turn | waits |
| 1C | `look l` | 0 | goes on | starts motion $1C, which changes the look |
| 1D | `sound n` | 0 | goes on | plays a sound |
| 1E | `stop2` | 0 | the end | the same as stop |
| 1F | `with_party m` | 0 | stays until it is done | starts the motion each time the hero makes a step |
| 20 | `if n n n place` | 16 | goes on | compares the cell of row (first) of the person with the third number: 0 greater, 1 and 4 not less, 2 equal, 3 not less than one below it, else unequal; row 0 is personAimX, 1 personAimY |
| 21 | `unless_bits n place` | 0 | goes on | meant: goes to the place if none of the bits is set in behaviourBits. No program has it, and its steps are off by one byte |
| 22 | `goto place` | 135 | the end | goes on there |
| 23 | `set_bits n` | 0 | goes on | sets bits in behaviourBits. No program has it; its argument would run as a command |
| 24 | `keep_bits n` | 0 | goes on | the same for and |
| 25 | `set n n` | 39 | goes on | puts a number into the cell of a row |
| 26 | `add n n` | 8 | goes on | adds one |
| 27 | `subtract n n` | 0 | goes on | takes one away |
| 28 | `chance n place` | 8 | goes on | goes on in n of 256 cases, else to the place |
| 29 | `goto_map w` | 0 | the end | goes on in the record of the map, where a path lies |
| 2A | `by_party_facing place place place place` | 0 | the end | goes on by the way the party looks: down, left, up, right |
| 2B | `motion_ahead m` | 1 | ends the turn | the motion with this number plus the direction of the person |
| 2C | `shift s s` | 1 | goes on | is drawn elsewhere |
| 2D | `move s s` | 1 | goes on | moves in pixels |
| 2E | `to_hook` | 1 | stays until it is done | flies to the square where the hook holds; ends when it is there or when the way is closed |
| 2F | `free` | 1 | the end | ends the walk that a script has asked for and begins its own behaviour |
| 30 | `while_hidden` | 42 | stays until it is done | waits as long as the room is not shown |
| 31 | `unless_near n place` | 14 | goes on | goes on if the party is n squares away or less, else to the place |
| 32 | `if_column place` | 1 | goes on | goes to the place if the party is in the same column |
| 33 | `if_row place` | 1 | goes on | the same for the row |
| 34 | `to_party_x` | 5 | goes on | a step across, nearer to the party |
| 35 | `to_party_y` | 4 | goes on | a step up or down, nearer to the party |
| 36 | `if_columns n place` | 2 | goes on | goes to the place if the party is n columns away or less |
| 37 | `if_rows n place` | 2 | goes on | the same for the rows |
| 38 | `from_party` | 5 | goes on | a step away from the party |
| 39 | `from_party_x` | 1 | goes on | a step across away from the party, or any one across in the same column |
| 3A | `from_party_y` | 1 | goes on | the same up or down |
| 3B | `pause` | 2 | ends the turn | lets a turn go by |
| 3C | `turn` | 2 | ends the turn | turns by a quarter (motion $24 to $27) |
| 3D | `if_party_ahead place` | 2 | goes on | goes to the place if the party is on the side to which the person looks |
| 3E | `by_pad_mirrored` | 1 | ends the turn | a step against the pad |
| 3F | `aim_behind n place` | 1 | goes on | aims at the square n steps behind the back of the party; goes to the place if the way there is not free |
| 40 | `appear` | 4 | goes on | motion $60: is there at the square of the aim, and takes it |
| 41 | `aim_near_party n n place` | 1 | goes on | aims at a square near the party, less than (first) and at least (second) steps along free ways; goes to the place if it lies outside of its area |
| 42 | `vanish` | 4 | goes on | motion $5F: is gone, its square is free |
| 43 | `aim_near` | 2 | goes on | aims at a square: 2 to 15 steps up or down from its own place, then as many across, each only as far as the way is free |
| 44 | `find_monster n place` | 1 | goes on | looks for another monster n squares away or less; goes to the place if there is none |
| 45 | `to_monster` | 1 | ends the turn | a step nearer to it |
| 46 | `unless_free f place` | 44 | goes on | goes on if the next square in this direction is free and in its area, else to the place |
| 47 | `walk_to_aim n` | 1 | stays until it is done | walks to the square in personAimX, personAimY and waits n after each step |
| 48 | `party_stands` | 0 | the end | ends the walk of the hero; the others forget the trail |
| 49 | `go_aboard` | 0 | stays until it is done | one of the party goes away; the hero waits for the others and becomes the boat |
| 4A | `back_up` | 0 | ends the turn | a step up with the back in front (motion $81) |
| 4B | `back_down` | 0 | ends the turn | the same down |
| 4C | `back_left` | 0 | ends the turn | to the left |
| 4D | `back_right` | 0 | ends the turn | to the right |
| 4E | `leave_together` | 0 | stays until it is done | one of the party goes away; the hero waits for the others, then the map ends |
| 4F | `motion m` | 0 | ends the turn | any motion. No program has it, and its argument would run as the next command |

### Effects

| Byte | Command | Used | | What it does |
|---|---|---|---|---|
| 00 | `end` | 78 | the end | the effect is gone |
| 10 | `packed n n` | 3 | goes on | takes a packed picture (0 to 3) and its shape |
| 11 | `copy_tiles w w` | 27 | goes on | makes a frame of a packed picture: from, to |
| 12 | `none` | 0 | goes on | does nothing |
| 13 | `centre` | 3 | goes on | its ring has its middle in the middle of the picture |
| 14 | `ring` | 18 | goes on | one step of the ring to which it belongs |
| 19 | `picture_frame n n` | 21 | goes on | picture and frame; shares the tiles with an effect that shows the same |
| 1A | `frame_own n` | 104 | goes on | the frame, if the tiles are its own |
| 1D | `is_hook` | 2 | goes on | is the hook |
| 1E | `on_thread w` | 12 | goes on | its place on the thread, by effectMove in quarters; the word is not read |
| 20 | `slower n` | 0 | goes on | flies back with the kept speed less n |
| 21 | `if_catches place` | 2 | goes on | goes to the place if the hook holds in front; the party begins to fly |
| 22 | `party_heading n` | 5 | goes on | the picture of the party, by its direction |
| 23 | `free_party` | 11 | goes on | nothing holds the party any more |
| 24 | `event5` | 1 | goes on | event 5 of the map for its square |
| 25 | `frame_value` | 3 | goes on | the frame in effectValue |
| 26 | `picture_value` | 3 | goes on | the picture in effectValue2 |
| 27 | `burn` | 1 | goes on | what lies on its square burns, if it can |
| 28 | `by_value place place place` | 1 | the end | goes on by effectValue: 0 cut, 1 burnt, 2 blown up |
| 29 | `hide n` | 6 | goes on | 1 not to be seen, 0 to be seen |
| 2A | `if_strikes place` | 2 | goes on | strikes what lies in front or pushes it; goes to the place then, and if it is stopped |
| 2B | `all_wait n` | 12 | goes on | $80 and more: everything waits for this effect, else not |
| 2C | `add_frame s` | 2 | goes on | another frame |
| 2D | `event9` | 3 | goes on | event 9 of the map for the square of the party |
| 2E | `state n` | 23 | goes on | effectState: bits 0, 1 order, 4, 5 priority, 7 hidden |
| 2F | `to_party` | 7 | goes on | is at the place of the party |
| 30-3F | `frame n` | 109 | goes on | the frame |
| 40-4F | `wait n` | 293 | ends the turn | waits so many frames |
| 50 | `by_facing place place place place` | 11 | the end | goes on by its direction: down, left, up, right |
| 60 | `new e s s` | 44 | goes on | starts another effect beside it |
| 70 | `loop n` | 60 | goes on | begins a loop of n rounds |
| 80 | `next` | 61 | goes on | its end |
| 82 | `keep_speed` | 4 | goes on | keeps the speed |
| 83 | `take_speed` | 2 | goes on | takes it back |
| 84 | `hold_all` | 1 | goes on | the persons do not move |
| 85 | `new_same e s s` | 4 | goes on | as new, with its own picture |
| 86 | `if_target place` | 3 | goes on | goes to the place if the square in front is one of the targets of the map (table effect_1e), on the same height; its program starts |
| 87 | `if_target1 place` | 1 | goes on | the same, asked = 1 |
| 88 | `eventD n` | 2 | goes on | event $D of the map with this number |
| 89 | `no_picture` | 1 | goes on | has none |
| 8A | `new_shifted e s s s s` | 5 | goes on | as new, drawn beside its place |
| 8B | `to_party_step place` | 6 | goes on | nearer to the party by its speed; goes to the place when it is there |
| 8C | `order` | 13 | goes on | in front of or behind the persons by the height of its square, or of the one below when it flies up |
| 8D | `hold_party n` | 4 | goes on | sets bits of partyHold |
| 8E | `picture_given` | 1 | goes on | the picture that was given to it |
| 8F | `frame_given` | 1 | goes on | and the frame, if the tiles are its own |
| A0 | `picture p` | 32 | goes on | takes a picture |
| C0-CF | `pace n` | 9 | goes on | 0 moves only when the party does something, else always |
| D0 | `goto place` | 40 | the end | goes on there |
| E0 | `if_stopped place` | 6 | goes on | goes to the place if it cannot fly on: the edge of the map, a higher floor, something that stops it |
| E2 | `speed s s` | 16 | goes on | x and y in a frame |
| E3 | `fly` | 13 | ends the turn | moves by its speed |
| EA | `is_bomb` | 1 | goes on | is a bomb |
| EB | `turn_back` | 6 | goes on | flies back with the kept speed |
| EC | `loop_rest n` | 1 | goes on | a loop with as many rounds as the last one of n rounds has done |
| ED | `links_goto place` | 8 | goes on | the whole chain goes on there |
| EE | `new_link e s s s s` | 6 | goes on | as new, with a speed; it belongs to the chain |
| EF | `end_links` | 4 | goes on | the chain is gone |
| F0 | `bomb_gone` | 1 | goes on | is no bomb any more; its square and the party are free |
| F1 | `share p` | 5 | goes on | shares the tiles with an effect that has this picture |
| F2 | `shift_random n n` | 21 | goes on | is drawn somewhere near, x and y |
| F3 | `if_wall f place` | 4 | goes on | goes to the place if a wall closes the way in this direction and nothing there can be blown up |
| F4 | `explode` | 2 | goes on | the explosion: programs of the map, another bomb, what it breaks |
| F6 | `shift4 xy` | 117 | goes on | is drawn beside |
| F7 | `shift s s` | 25 | goes on | the same with whole bytes |
| F8 | `pause_on` | 10 | goes on | every move ends the frame |
| F9 | `pause_off` | 1 | goes on | not any more |
| FA | `sound n` | 33 | goes on | plays a sound |
| FB | `move4 xy` | 112 | goes on | moves in pixels |
| FC | `move s s` | 12 | goes on | the same with whole bytes |
| FD | `frame_byte n` | 78 | goes on | the frame; bits 6 and 7 mirror it |
| FE | `if_hits place` | 7 | goes on | goes to the place if a person stands in front, on the same height; one without a script stands still for a while |
| FF | `keep_floor` | 4 | goes on | keeps the height of the floor |

### Motions

| Byte | Command | Used | | What it does |
|---|---|---|---|---|
| 00 | `end` | 85 | the end | the motion is over; of the party the map gets to know that a step has ended |
| 10 | `speed n` | 0 | goes on | pixels in four frames |
| 20 | `heading n` | 130 | goes on | the picture for this number, unless the direction is fixed |
| 30 | `shift_frame s s` | 109 | ends the turn | is drawn elsewhere, x and y |
| 40 | `end4` | 0 | the end | the same as end |
| 50 | `face f` | 109 | goes on | looks in this direction |
| 60 | `become` | 1 | goes on | takes the look in personAimX |
| 70 | `move_frame s s` | 190 | ends the turn | moves in pixels |
| 80 | `free_tile` | 23 | goes on | leaves its square |
| 90-9F | `wait n` | 148 | stays until it is done | waits so many frames |
| A0 | `move s s` | 74 | goes on | moves in pixels |
| B0 | `shift s s` | 18 | goes on | is drawn elsewhere |
| C0 | `effect_here e` | 1 | goes on | starts an effect at its place, with personAimX and personAimY for it |
| D0 | `nothing` | 1 | goes on | does nothing |
| D1 | `hide n` | 10 | goes on | 1 not to be seen, 0 to be seen |
| D2 | `show_piece` | 1 | goes on | looks like the piece personAimX; the map stays |
| D3 | `end_d3` | 0 | the end | the same as end |
| D4 | `effect_middle e` | 1 | goes on | starts an effect in the middle, which is 8 pixels to the left for a person of one square |
| D5 | `thing_to_tile` | 4 | goes on | the thing personAimY lies on the square that ahead or here has found |
| D6 | `to_person` | 5 | goes on | goes to the place of the person in slot personAimX |
| D7 | `let_pass n` | 8 | goes on | 1 takes no squares and is not stopped, 0 as usual |
| E0 | `ahead` | 8 | goes on | finds the square in front |
| E1 | `here` | 10 | goes on | finds its own square |
| E2 | `loop n` | 27 | goes on | begins a loop of n rounds |
| E3 | `next` | 27 | goes on | its end |
| E4 | `throw s s` | 1 | goes on | speed downward and how much it grows, in a quarter of a pixel |
| E5 | `fall` | 1 | goes on | one step of it |
| E6 | `shift_far w w` | 1 | goes on | is drawn elsewhere, 16 bits |
| E7 | `take_piece` | 5 | goes on | looks like the piece personAimX, which goes off the map |
| E8 | `lay_piece` | 5 | goes on | puts the piece into the map |
| E9 | `take_tile` | 13 | goes on | takes its square |
| EA | `free_heading n` | 8 | goes on | 0 the picture keeps its direction, else it turns |
| EB | `effect_at_aim e` | 3 | goes on | starts an effect at the square of the aim |
| EC | `to_aim` | 0 | goes on | is at the square of the aim |
| ED | `blink n` | 0 | goes on | changes between there and not there every n frames; 0 ends it |
| EE | `show_at_aim n` | 6 | goes on | 1 to be seen, at the square of the aim; 0 not, and at no square |
| EF | `face_heading` | 4 | goes on | looks where its picture looks |
| F0 | `walk` | 33 | stays until it is done | a step in its direction, 16 pixels; ends at once if the way is closed |
| F1 | `pose n` | 24 | goes on | another set of pictures: added to the heading |
| F2 | `at_party s s s s` | 1 | stays until it is done | stays at the party: place x, y, offset x, y |
| F3 | `lift` | 12 | goes on | takes the thing in front off the map |
| F4 | `put_down` | 12 | goes on | puts it down again at its square |
| F5 | `vanish` | 18 | the end | is gone for good |
| F6 | `circle n n n` | 120 | ends the turn | a point of a circle round its place: angle, radius across, radius down |
| F7 | `circle_ground n n n` | 60 | ends the turn | the same with the first radius on the ground, from the kept place |
| F8 | `circle_depth n n n` | 60 | ends the turn | the difference of both parts goes down |
| F9 | `keep_place` | 3 | goes on | keeps the place for circle_ground |
| FA | `stop` | 25 | the end | the motion is over; nobody gets to know |
| FB | `goto place` | 21 | the end | goes on there |
| FC | `step_picture n` | 4 | goes on | the lowest bit of the heading |
| FD | `effect e` | 51 | goes on | starts an effect at its place |
| FE | `sound n` | 17 | goes on | plays a sound |
| FF | `fall_in` | 12 | goes on | event 3 of the map if it stands on kind 9, a hole |
<!-- end -->

## Faults of the game in these programs

- Behaviour commands `21`, `23`, `24` and `4F` step over a wrong number of bytes. No program has them.
- Behaviour 3 begins with byte `$14`, which has no command: its handler is a `brk`. The text keeps it as `bytes`.
