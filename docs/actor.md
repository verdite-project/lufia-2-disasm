# What moves on a map

Code: bank $83 (`db/modules/actor`, `player`, `field`). Persons, monsters, things in the hands of the party and the party itself are **persons**, in 40 slots; what flies,
glows or explodes is an **effect**, in 32 more. The files for all of it: [formats/moves.md](formats/moves.md) (what they do),
[formats/sprites.md](formats/sprites.md) (how they look).

## One frame

`Field_Main` (83:8000) does for each frame: go to another map or start the map over if that was asked; the event script; doors and chests; `Persons_Run` (83:BB93);
`Effects_Run` (83:E03E); layers; `Sprites_Build` (83:A21A); `Field_RunEvents` (83:81C6), which has the map logic and what the place of the party brings. The NMI sends the
table of the sprites and up to eight pictures (`Frames_Send` 83:A070).

`Persons_Run` takes every slot in turn. A person has two programs, one above the other:

| | Decides | Runs | Commands |
|---|---|---|---|
| behaviour | what to do next | when no motion runs (`Person_Behave` 83:C7F8) | 75, `BehaveCommands` 83:D467 |
| motion | how one step looks | in every frame (`Person_Move` 83:D508) | 53, `MotionCommands` 83:DF17 |

A behaviour starts a motion by its number: 0 to 3 are the steps up, down, left, right. The slot of the hero has behaviour 3: it is no program, the pad is asked.
An effect has one program of its own (73 commands, `EffectCommands` 83:F2C8). All commands of the three are listed in [formats/moves.md](formats/moves.md); the lists were
checked against the handlers by `python tools/formats/moves/cli.py handlers`, which walks every path through the code of every command and compares how many bytes it takes
and how it ends.

## The record of a person

One row of 40 cells for each value, except where the size says otherwise. Effects have the same values in rows of 32, which follow on those of the persons where the
code needs both.

| Address | Name | |
|---|---|---|
| 7E:05FA | personNumber | $FF free; 0-6 heroes, 7 capsule monster, $10-$4F persons that travel from map to map, $50 and up those of the map; $FD the boat that waits |
| 7E:05D2 | personLook | what it looks like (`LookTable`), from $80 on a monster |
| 7E:0622 | personFlags | bit 0 stopped; 1 takes no square and is not stopped by anything; 2 not to be seen; 3 a script moves it, as bit 1 besides; 5 one of the party or a thing that it holds: no area; 6 it may move (dungeon); 7 a motion runs |
| 7E:0736 | personState | bit 5 beaten; 2 hit by a shot, 4 the party has just escaped from it: it stands still and starts no fight |
| 7E:066A, 0692 | personHeading, personFacing | the direction of the picture and of the person: 0 down, 2 left, 4 up, 6 right; bit 0 of the heading is the second picture of a step |
| 7E:06BA, 06E2 | personX, personY | its square |
| 7E:070A | personBehaviour | number of the behaviour |
| 7E:1291 | personForm | bits 0-2 free moves that are left, 3-4 kind of its frames, 5-7 voice |
| 7F:DDAE, DE3E | personPixelX, Y | words: its place in pixels |
| 7F:DC8C, DD1C | personShiftX, Y | words: how far beside this it is drawn; -16 in y for a tall one, so that its feet stand on the square |
| 7F:E216 | personWidth | the shape: 0 16x16, 1 16x32, 2 32x16, 3 32x32; with bit 1 it takes two squares |
| 7F:E25E, E2A6 | personTile, personTileHigh | first tile of its picture |
| 7F:E2EE | personPose | added to the heading to choose the frame |
| 7F:E316 | figureHeight | bit 0 behind all, 1 in front of all, 4-5 priority against the layers, 7 hidden |
| 7F:E3C6 | personWait | frames; in a dungeon moves of the party |
| 7F:E3EE, E506 | motionPlace, behaviourPlace | the next command, three bytes |
| 7F:E466, E48E, E4B6 | personMotion, motionClock, motionPixels | the motion that runs, and how far it is |
| 7F:E4DE | personSpeed | pixels in four frames |
| 7F:E5A6, E5CE | personAimX, personAimY | a square to go to; of a hero its place in the row, of a thing its piece |
| 7F:E5F6-E695 | roamLeft, Top, Right, Bottom | the area in which it walks by itself; right and bottom do not belong to it |

The other rows are in `db/modules/actor/ram.txt`.

## How a person comes to a map

The scripts of a map make its persons: `new_person who, look` and `new_enemy who, look` ([script-commands.md](script-commands.md)) put number and look into a free slot.
`Persons_Start` (83:A82E) does the rest. It finds the row of the person in table `$10` of the record of the map, eight bytes: number (its own less $4F), x, y, left, top,
right, bottom of its area, behaviour. Then:

- In a dungeon (bit 0 of `textStyle`) a person with a look from $0A to $7F gets behaviour 9, which stands and waits.
- Otherwise the behaviour of the row, unless it is 0.
- With 0, a look from $80 on gets the one of `LookBehaviours` (CF:F6B5), everybody else 0: wait, one step anywhere, and again.

`behave who, n` in a script gives another one at any time. A walk for a script (`walk`, `walk_dir`) ends with `Person_EndWalk` (83:C947), and the own behaviour begins anew.

## Steps

`Motion_Start` (83:D350) begins a motion. A person that moves by itself starts a step only if the next square is inside its area and has a metatile of kind 0, 1 or 7. Then
the step itself, `walk` (`Motion_Walk` 83:DC45), asks `Person_CanStep` (83:D87D). The way is closed by

- a wall on the edge between the two squares,
- somebody else: bit 0 of the cell in `attributeMap` (7E:4000) says that a square is taken,
- a thing that lies there,
- a metatile of kind 8 or 9.

Persons with bit 1 or 3 of `personFlags` go through all of this. With a closed way the motion goes on behind `walk` in the next frame, without a step. An open one changes the square at once: the old one is free, the new one is taken
(`Person_TakeNextTile` 83:D9C6), and the picture follows in the next frames with `personSpeed`. In the middle of the step, after four pixels, the second picture of the walk comes.

Kinds of metatiles that this code knows: 1 edge that one can jump down from, 2 and 3 stairs and water (no tool), 7, $0A and $0E no bomb,
8 and 9 closed, 9 also a hole that a thing falls into, $0B and $0C heal, $0D saves.

## The party

`Party_Control` (83:BBF3) reads the pad when no script, window or effect holds the party. In a town: A or L talks and opens chests, else it walks. In a dungeon
(`Party_ControlDungeon` 83:BC28):

| Button | |
|---|---|
| A, L | puts down what it holds; else a program of the map for the place ahead, a chest, a person, a thing to lift (`Party_Act` 83:BE90) |
| A, L held | holds on to a heavy thing; a step against it pushes it (`Party_Push` 83:C01C) |
| B | strikes with the sword (`Sword_Strike` 83:C375) |
| Y | uses the tool (`Tool_Use` 83:C24F) |
| Select | the ring of tools (`ToolRing_Open` 83:C460) |
| R held | only turns |

`Person_FindAt` and `Party_FindFaced` (83:BA06) look for a person to talk to: on the next square, on the same height, and over a counter one or two squares further.

**Followers.** Each step of the hero goes into `partyTrail` (7E:09A1), five places, the newest first (83:DA28). The others have behaviour 10, one command: `follow`
(83:D14D) takes the entry at their own place in the row and starts that motion with the speed of the hero. So they walk the same way one to four squares
behind, and never look for a way. Bit 0 of `partyFlags` turns this off. In a dungeon only the hero is on the map. `Party_PlaceOnMap` (84:8204) puts all of them on one square: when a map is
entered, and when somebody comes to the party or leaves it.

**Down an edge.** The hero stands on an edge (kind 1) and walks against its closed side for the second time: a jump, if the place where it ends has another
height than this one (and not 3) and no metatile of kind 8 or 9 (`Party_JumpDown` 83:BDFC). It ends three squares further down, or to a side one square aside and two down. Not upwards.

## Monsters

In a dungeon time goes on only with the party. When the hero has made a step (one on the spot against a closed way too) or a jump, pushed something, struck, lifted, put down or used a tool other than a bomb, `Persons_LetAct` (83:C7C7) sets bit 6 of
`personFlags` of everybody else. `Person_Behave` does nothing for a person without that bit, and takes it away. So

- each monster makes one turn of its behaviour for each act of the party; waiting counts these acts too;
- `free_moves n` gives a monster up to seven turns more that need no act: it goes several squares while the party goes one;
- without a turn it steps on the spot, every 32 frames.

What a kind of monster does is its behaviour: the commands ask for the distance to the party (`unless_near`, `if_columns`), its line (`if_column`), whether it
looks at the monster (`if_party_ahead`), and go nearer (`to_party`), away (`from_party`), beside it (`aim_near_party`, `walk_to_aim`), as the pad says or against it (`by_pad`, `by_pad_mirrored`).
`Direction_ToTile` (83:C9C5) goes across and down in turns when both are open; there is no search for a way round a wall.

Effects with bit 3 of `effectMode`, as the bomb before it burns out, wait for the same bit.

## From a map into a fight

`Field_RunEvents` calls `Enemies_CheckTouch` (83:B8BF) on maps where the enemies move by steps. It looks at every slot from 8 on: seen, no motion running, not just escaped from, not hit by a shot, not the boat, on one of
the four squares beside the party, no wall between. In a map with scripts the person's script starts if it has one. Else:

1. `touchSide` (7F:F8A1) says who strikes first. A monster whose picture has no directions gives $FF. Else a number for how the monster looks (`TouchSideEnemy`: at the party $80,
   to a side $C0, away 0) and one for how the party looks (`TouchSideParty`: at the monster $7F, to a side $3F, away 0) are added. So $7F is the party behind the monster's back,
   $80 the monster behind the party's. What the fight makes of it is in [battle.md](battle.md).
2. `battleNumber` = number of the person less $50, `battleKind` = 0: the zone tables of the map give the group ([battle.md](battle.md)).
3. `Field_StartBattle` (83:83EB) waits for the NMI, plays the music, lets the picture wave (`Field_WaveIntoBattle` 84:8BC7: 32 frames in which columns and lines are moved by a growing sine, with mosaic, while it
   gets dark) and calls the fight.
4. Won: the person gets bit 5 of `personState` and goes (8E:BB17). Escaped: bit 4 of `personState`, and it waits for two acts of the party (8E:BAE7). Lost: the title, in the Ancient Cave the way out.
5. The map is made anew, `Enemies_CheckTouch` asks at once for the next one, and event 6 of the map logic starts.

## The tools

The tool in the hand is an item (`Fighter::tool` of the first hero). The lower half of the second byte of the item's record chooses in `Tool_Use` (83:C24F). None works on stairs or in water, nor in a boat.

| Kind | Tool | Effect | Reach | What it does |
|---|---|---|---|---|
| 1 | arrow | $21 | 10 squares | stops at a higher floor, at what stops things that fly, or at a person; a person without a script stands still for nine acts of the party; a target of the map (table $1E) starts its program |
| 3 | hook | 5 | 6 squares | the same; where bit 2 of `kindTraits2` is set it holds, and the party flies to it (behaviour command `to_hook`). Before it, event $0B of the logic |
| 4 | bomb | 4 | the square of the party and its neighbours | goes off after six acts of the party, first in its own square and then beside it, where no wall is between. Every thing there that an explosion changes is changed, and another bomb goes off too |
| 6 | fire arrow | $23 | 10 squares | as the arrow, and burns what can be burnt on its way |
| 7 | hammer | $28 | 4 squares | strikes what lies ahead, or pushes a heavy thing by one square |

The sword is no tool: effect 2, or $1D when it meets the air or something hard. It cuts the thing ahead if bit 0 of its traits says so.

What a thing on the map lets happen is in two bytes for its kind, `kindTraits` (7F:D2A6) and `kindTraits2`: bit 0 it can be cut, 1 blown up, 2 lifted, 3 pushed, 4 struck, 5 burnt; second byte
bit 1 it stops what flies, bit 2 the hook holds on it. `Thing_Break` (83:F4B4) carries it out with 0 cut, 1 burnt, 2 blown up, 3 struck: an effect starts and the thing
becomes the piece that its record names, or goes. The change is made in the map in work RAM and lasts until the map is loaded again.

The hook, the hammer and the shots hold everything else (`all_wait`), and the party cannot walk until the effect gives it free (`partyHold`, 7F:D0A1). A chain of effects draws the thread.

The code tells the map logic of all this: `Logic_Start` gets the number of an event, and the programs of the map for it begin (`docs/map-logic.md` has the list):
0 something was lifted, put down or pushed, or a tool was used; 1 a jump down; 4 a shot or the hook was stopped; 6 after a fight; 7 the sword; 8 an explosion; $0B the hook is used;
$0C a thing was struck; $10 the map starts over.

### The ring of tools

Select opens a ring of sprites, one for each tool that the party has; the map gets dim meanwhile (`Colors_Dim` 84:8D54). `ToolRing_Run` (84:836A) runs once in a frame by `toolRingState` (7E:11D8):

| Bit | |
|---|---|
| 0 | the ring opens; with a button at once |
| 1 | left and right turn it, A takes the tool in front, B closes. Up and down go to "Reset" and back, if the party knows it: A asks once more, and then the room begins anew |
| 2 | it closes, 60 frames after a tool was taken |
| 3 | its sprites are removed |

The tools in it are in `ringTools`; `ToolRing_GetTool` (84:86C0) gives the one in front.

## Pictures

A look gives picture, shape, palette and one of three tables of frames (`FrameTables` 83:AC14): one frame for everything; two in turn; or two each for down, left and up, with
right as left mirrored. `personHeading` + `personPose` is the index.

A person has its place in the video memory for as long as it lives (`SpriteTiles_Take` 83:AB7C), as large as one frame. When its heading has changed, `Person_SendPicture`
(83:AAE5) asks the NMI to copy the new frame there. Eight pictures go in one frame, and persons stop asking at five, so with many of them some turn a frame later. Persons with the same
picture still have a place each.

`Sprites_Build` collects everybody who is inside the picture and sorts by the lower edge: the place in y is the key, largest first, and the sprite that comes first is in front. Bit 0 of `figureHeight` makes the key
smaller than all others (behind), bit 1 larger (in front). The first 16 sprites are left for others, so 112 are there.

## Seen in the emulator

`python tools/game/actorproof.py` builds two changed ROMs and puts the same questions to them and to the original, which must fail each one:

- behaviour 0 made to walk right and left in turns: on map $03 nobody who walks goes up or down any more;
- person $53 with another look: the tiles in the video memory are a frame of the other picture;
- a picture turned upside down in its PNG: the same comparison with the changed file;
- two changed tables of the Ancient Cave ([cave.md](cave.md)).

## Faults of the game, and what nobody uses

- 83:DDAC calls `Signed_Extend` with a 16-bit A.
- 83:F6E9 calls `Person_SetFrames` with Y = `$0520`, left by the copy of the colours, and not with 2 * slot: the size of the picture goes to 7E:18A1, and `personSendSize` keeps the old one.
- Behaviour commands `21`, `23`, `24` and `4F` go on at a wrong byte; no program has them.
- 83:AC04, 83:AC0C and 83:FD0B-FFFF are read by nobody.
- 85:8045-8850 is a menu of the makers for flags, variables and saved games; it needs `debugMode` (7E:057C). The routine that would turn that on (8E:B0D4) is not called by anybody.
