# Sound

Numbers in this document come from `python tools/formats/sound/cli.py stats` unless another command stands beside them.
Code of the main CPU: module `sound` (`db/modules/sound/`). Program of the sound CPU: `assets/sound/program/*.s`, made from
the ROM with the names of `tools/formats/sound/driver.map`.

## Where it lies

| ROM | What | File in `assets/sound/` |
|---|---|---|
| 80:9383-9C71 | calls of the game, commands to the sound CPU, table of drums | (code) |
| 90:C000-FD36 | program of the sound CPU with the effects | `program/*.s`, `effects.txt` |
| 98:8000-99:DE6B | table of 57 samples, the samples | `samples/NN.wav`, `samples/NN.blocks` |
| A7:8000-80BC, A7:87FB-A8:D86E | songs: blocks 0-62 of the archive of packed blocks | `songs/NN.txt` |

The samples and the archive run over bank edges: their tables count bytes from 98:8000 and A7:8000 on, through banks of 32 KB.
The program must lie in one bank.

## Sound memory

| Address | What |
|---|---|
| 0200-02FF | directory of the samples, 64 slots |
| 0300-0602 | program, first block |
| 0603-09D1 | variables; not sent |
| 09D2-43F9 | effects, then the rest of the program |
| 4400-57FF | song |
| 5800-CF50 | samples 0-31, the common ones, in the slots of their numbers |
| CF51- | samples of the song, in the slots from 32 on |
| -FFFF | echo buffer, 2 KB for each step of the echo delay |

A song with `own_memory` puts its samples at 5800; the common ones come back when the next song without it is loaded
(`commonSamplesLost`). `python tools/formats/sound/portlog.py baserom.sfc inputs/power_on.inp --memory 4000` compares the
program in sound memory of a running game with the ROM.

## Protocol

A command is a number in ports 2 and 3 alike with parameters in ports 0 and 1. The sound CPU answers `$CD`, `$EF` in ports 2
and 3; results are in ports 0 and 1. The main CPU then writes 0, 0 and waits for 0, 0 (`Sound_SendCommand`,
`Sound_WaitForAnswer`). The names of the numbers are in `db/modules/sound/consts.txt`.

| Command | Ports 0, 1 | What it does |
|---|---|---|
| `$01` UPLOAD | address | takes bytes, two at a time in ports 0 and 1; port 2 counts by 2; `$FF` in port 3 ends it |
| `$02` PLAY_SONG, `$07` PLAY_SONG_FADE_IN | | the song in memory from its start; at full level or from silence |
| `$03` STOP_SONG, `$05` STOP_EFFECTS | | |
| `$04` PLAY_EFFECT, `$19` STOP_EFFECT | effect | an effect takes its voices from the song and ends other effects on them |
| `$06` FADE_OUT | | the song gets softer and stops |
| `$08` READ_POSITION | gets | patterns that track 0 has begun, less one; the voices that sound |
| `$09` MASTER_VOLUME, `$0B` SONG_VOLUME, `$0C` EFFECT_VOLUME | 0-127 | |
| `$0A` FADE_TIME | 1/64 s | of a whole fade; with 1 it never ends |
| `$0D` MONO, `$18` READ_MONO | 0, 1 | |
| `$0E` RESET_DSP | | registers of the sound chip as at the start |
| `$0F` READ_STATE | gets | bits: 0 song plays, 1 effect plays, 2 fades out, 3 fades in |
| `$10` KEY_MASK | bits | tracks of the song that may begin notes |
| `$11` SAMPLE_ADDRESS, `$12` READ_ADDRESS, `$13` SAMPLE_SLOT | address, slot | place for the next sample |
| `$14` LOAD_SAMPLE | | 8 bytes of head, then the blocks as in `$01` |
| `$1D` DECLARE_SAMPLE, `$16` STREAM_ADDRESS, `$17` STREAM_CHUNK, `$1C` STREAM_WORD | | a sample in parts while the game runs; the game does not use it |
| `$15` DOUBLE_SPEED | | twice as many ticks, or no longer |
| `$1A` TRACK_VOLUME, `$1B` EFFECT_TRACK_VOLUME | volume, track | `$1A` gives no answer |
| `$1E` READ_KEYED | gets | the voices that sound |
| `$1F` ECHO_FILTER, `$20` ECHO_FEEDBACK, `$21` ECHO_VOLUME | value | |

`Sound_PlaySong` (A = song) stops the sound, unpacks the song to 7E:2020, sends its samples, then its tracks, and starts it.
`Sound_PlayEffect` takes the effect in A. 7E:099D holds the song that a script has chosen, `$FF` for none.

## Songs

A block of the archive is, unpacked, a word with the length and the song:

| Offset | What | In the text |
|---|---|---|
| 0 | `S2C`; nothing reads the third letter | |
| 3 | length of a tick in 1/8000 s | `tick` |
| 4 | name, 12 letters; nothing reads it | `song` |
| 10 | 8 bytes: voice of each track, bit 7 for drums, `$FF` for no track | `track N`, `drums` |
| 18 | not 0: samples in place of the common ones | `own_memory` |
| 19 | echo delay in 16 ms | `echo_delay` |
| 20 | 8 words: list of each track, from the start of the song, `$FFFF` for no track | |
| 30 | 32 bytes: samples for the slots from 32 on, then notes of drums with bit 7; `$FF` ends it | `samples ... drums ...` |
| 50 | the lists, then the patterns | |

A list names patterns by their offset, high byte first. A byte with bit 7 in front adds that many half tones (`p4+10`). `$FF`
behind a pattern ends the list and the track: it is silent from then on, and the song is over when all its tracks have ended. A track goes
round by `loop` and `again=forever`, which may stand in different patterns. The driver looks for `$FF` only there: a list without a pattern
(`as_next`) is read on into the list of the next track, with 127 half tones more. Two songs have such tracks.

Songs 12, 14, 48 and 49 have no track. `Sound_LoadSong` takes numbers below 100 and refuses a block without the mark `S2`.

```
song NAME
tick 100
echo_delay 4
samples 33 50

track 0: p1 p2 p2+12
track 7 drums: p3

p1:
    volume=100 pan=64 instrument=s0 c4:24,20,100 e4 g4
```

A pattern begins with its name (`p` and letters or digits) and a colon, and ends where the next one begins. `//` starts a comment.

### Events

Songs and effects have the same events. In a song a tick has the length that its head gives, in an effect 1/64 s.

| Bytes | Text | What it does |
|---|---|---|
| note, ticks, sound, velocity | `c4:24,20,100` | plays a note: ticks until the next event (1-256), ticks until it is released, velocity 0-127. With 0 for the sound no note begins, the one before goes on. When the same note is still held, it is not begun again: a tie |
| `$80`-`$EF` | `e4` | note `$00`-`$6F` with the other three values of the event before |
| `$F0` wait, value | `modulation=60` | part of vibrato and tremolo, 0 = off |
| `$F1` | `volume=100` | volume of the track, 0-127 |
| `$F2` | `pan=64` | 0 = left, 64 = middle |
| `$F4` | `tempo=90` | `tick` of the song from here on |
| `$F6` | `bend=128` | pitch times value/128; 0 is twice the pitch |
| `$F7` | `instrument=5`, `instrument=s0` | slot of the sample; `s0` is slot 32, the first one of the song |
| `$F3` wait | `wait=24` | |
| `$FB`, `$FC` n | `loop`, `again=4`, `again=forever` | plays the part between them n times; two levels |
| `$FD`, `$FE` | (end of a pattern), `end` | next pattern of the list; end of the track |
| `$FF` number value | see below | |

`$F0`-`$F7` have a byte that says how many ticks to wait before the next event: `volume=100,6`. Without a comma it is 0.
Behind `$FF` come `echo_delay` (0, for the next song), `echo_feedback` (1), `echo_filter` (2, one of four), `echo=on`/`off` (3, 4),
`attack`, `decay`, `sustain_level`, `sustain_rate` (8-11: envelope of the sound chip until the next `instrument`), `unused_gain` (12),
`echo_volume`, `echo_volume_right`, `echo_volume_left` (13-15), `noise_clock`, `noise=on`/`off` (16-18), `ring=on`/`off` (19, 20: pitch
modulation by the voice before), `tremolo_depth`, `vibrato_depth`, `tremolo_rate`, `vibrato_rate` (21-24; rate in 1/8 Hz),
`invert=left`/`right`/`none` (25-27) and `echo_invert=...` (28-30). `nothing=5` to `7` do nothing.

`$F5`, `$F8`-`$FA` and `$FF $1F` leave the number of the track on the stack and damage another track. No song or effect has
them, and the text has no form for them.

**Drums.** On a track with `drums` nine notes stand for a sample with its own pitch and pan. The main CPU has the table at 80:9A34
(`Sound_DrumNotes`), the driver a copy (`Drum_Notes` in `program/song.s`). Another note leaves the track waiting for 256 ticks.

## Effects

`effects.txt` has the 143 effects. In sound memory a table of offsets comes first; an effect is the number of its voices, these
voices, the offset of the track of each, and the tracks. All tracks end with `$FE`. `left_over` lines hold bytes behind a track that
nothing reads (578 in all); without them the effects have more room.

```
effect 7
voice 6:
    volume=90 instrument=5 d4:6,5,100 f4 a4
```

## Samples

A record is the length, the offset of the loop (the length when there is none), two bytes for the envelope, a factor for the pitch
(whole part, then 1/256) and the blocks of the sound chip, 9 bytes for 16 values. Eleven numbers have a head of length 8 and no blocks:
`empty`. `NN.wav` holds the values, 16 bits, one channel; it says 32,000 Hz, the speed at pitch `$1000`. `NN.blocks` holds the rest:

```
envelope 15 7 7 20      attack, decay, sustain level, sustain rate
tuning 2.5              factor for the pitch
loop 12                 block where the sample goes on; no line: it ends
11.0 10.2 ...           shift and filter of each block
```

A block of which the values are not changed keeps its shift, filter and bytes. For another one the build looks for the nearest
values and says how many blocks that were. 16 digits behind a colon are the nibbles of a block, where several give the same values.

## Editing

```
python tools/formats/sound/cli.py extract --assets build/my/tree/sound
python tools/build.py --build-dir build/my --mod --assets build/my/tree
```

All tables and addresses are calculated. What does not fit is refused with the number of bytes:

| Limit | Room |
|---|---|
| a song, unpacked | 5,120 bytes; the longest has 5,068 |
| all songs, packed | they share the archive of packed blocks, which is packed shorter when an edit makes it longer ([packing.md](packing.md)) |
| samples of a song | up to its echo buffer; 175 bytes are free with song 15, 1,562 with song 0. A shorter echo delay gives 2 KB for each step |
| all samples in the ROM | 98:8000-99:DE6B, full: a longer one needs a shorter one |
| program and effects | 6 bytes until the song in sound memory, none in the ROM; the `left_over` lines give 578 |

A longer song moves the songs behind it, over the bank edge too. Such a game can also be built with `--shift rotate`; other
shifts would cut the songs apart and are refused.

## Checks

    python tools/formats/sound/cli.py verify                 decodes and encodes everything and compares it with the ROM
    python tools/build.py --build-dir build/sound --strict-assets
    python tools/formats/sound/selftest.py errors            edits that must be refused, and some that must not
    python tools/formats/sound/selftest.py play              a longer song, built and played in the emulator
    python tools/formats/sound/portlog.py baserom.sfc inputs/power_on.inp --notes      commands and notes of a run

`selftest.py play` gives song 13 a pattern of 64 notes in front of its first track. In the run power_on voice 0 then plays these
notes until the game chooses the next song, and the songs 43 and 2, which have moved, play as before.
