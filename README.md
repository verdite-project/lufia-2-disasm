# Lufia II: Rise of the Sinistrals (SNES, USA): disassembly

A disassembly of *Lufia II: Rise of the Sinistrals* for the Super NES, North American release, as ca65 assembly source. Assembled and
linked from your own copy of the ROM it gives a file that is byte-identical to that ROM. Work in progress: see
[Where it stands](#where-it-stands).

- **You need your own ROM.** This repository contains no ROM and no game data. What is not code is extracted from your ROM
  into the gitignored `assets/` and `build/`.
- **It is assembly, not C.** The game was written in 65816 assembly by hand, so there is no C to recover.
- **It is not a patch, a translation or a port.**
- **Licence:** [MIT](LICENSE) for the project's own work (tools, database, documentation, names and comments). It grants
  no rights to the game.

## Requirements

- `Lufia II - Rise of the Sinistrals (USA)`, headerless, 2,621,440 bytes, SHA-1 `a89931c1f29b161b8be717dfab4a4adb54b42b84`. Other releases are not supported.
- Python 3.11 or newer and a C compiler (`gcc` or `clang`), which builds the assembler once. `make` is optional.
- Only for runs under the emulator: Windows, the .NET 8 desktop runtime, `numpy`, and Mesen, which `python tools/emu/setup.py` fetches.

## Build

The tools are a git submodule, so clone with `--recursive`. GitHub's "Download ZIP" leaves `toolkit/` empty and does not build.

```
git clone --recursive https://github.com/verdite-project/lufia-2-disasm
cd lufia-2-disasm
cp /path/to/your/rom.sfc baserom.sfc
python tools/setup.py                          # once: fetches and builds the pinned assembler and linker
python tools/build.py --build-dir build/x      # must print MATCH
python tools/check.py --build-dir build/x      # everything that has to stay true; the same as make check BUILD=build/x
```

The first build also fills `assets/`. The ROM is `build/x/lufia2.sfc`, its source `build/x/src/`. If you cloned without `--recursive`,
`git submodule update --init` fetches the tools.

## Change something

```
cp -r assets build/my-files                                           # a copy with its hidden files; change only the copy
python tools/build.py --build-dir build/mine --mod --assets build/my-files   # prints MOD BUILD OK and the name of the new ROM
```

Between the two commands edit a file in `build/my-files/`. For example:

- `build/my-files/script/maps/04.txt`: what is said and done on the first map of the game. Change a word between quotation marks. The language: [docs/script.md](docs/script.md).
- `build/my-files/maps/map/04.tmx`: the same map for the editor [Tiled](https://www.mapeditor.org). How maps are stored: [docs/map.md](docs/map.md).

The changed game is `build/mine/lufia2.sfc`. What does not fit or is written wrongly stops the build with the file and the line or the place in it.
What each file holds: [docs/formats/](docs/formats/README.md).

Only data can be changed this way. `build/x/src/` is written anew by every build, from the ROM and from `db/` (names, comments, types), so a change made there is lost.

## How it is made

| Place | Holds |
|---|---|
| `db/` | everything known about the game, as text: module map, names, comments, types |
| `build/` | generated source (`build/x/src`) and ROMs; never committed |
| `assets/` | the decoded data; never committed |
| `docs/` | how the game works |
| `tools/` | the commands, and what is made for this game alone |
| `toolkit/` | the toolkit [snesdis](https://github.com/verdite-project/snesdis), a git submodule at a fixed commit; not edited here (`python tools/kit.py verify`) |

The source is generated from the ROM and `db/`: change `db/`, not the output. `python tools/show.py <address or name>` shows a routine with its
callers, or every use of a RAM address.

## Where it stands

| | | Printed by |
|---|---|---|
| ROM | byte-identical | `python tools/build.py --build-dir build/x --strict-assets` |
| Code found | 201,933 bytes | `python tools/dis/trace.py` |
| Data | 1,558 ranges rebuilt from decoded files: enemies, items, spells, heroes, capsule monsters and shops, the event scripts of 242 maps with their dialogue, all other texts, the font, 240 maps for the editor Tiled with metatiles, tiles, palettes, exits, doors and chests, the world map, the backgrounds of the fights, the movement of persons, the tables of the Ancient Cave, the windows and lists of the menus, the title, the casino, the animations of the fights as text, 249 files of pictures and 29 palettes, 680 packed blocks (enemies and tiles as PNG, some not yet decoded further), songs, effects and samples | the first command |
| Bytes | all are code, files, tables or free space, but for 10,214 for which no reader was found | `python tools/game/coverage.py` |
| Names | every routine and every table; loops and exits inside of routines keep the label the tool gave them | `python tools/show.py --modules` |
| Moved ROM | plays like the original on everything tried, but for the differences explained in [docs/relocation.md](docs/relocation.md) | `make moved` |

| Read | For |
|---|---|
| [docs/engine.md](docs/engine.md) | from power-on to the first picture, what gives control to what, NMI, transfers, random numbers, saved games |
| [docs/rom-map.md](docs/rom-map.md), [docs/ram-map.md](docs/ram-map.md) | what stands where in the ROM and in work RAM |
| [docs/survey.md](docs/survey.md), [docs/relocation.md](docs/relocation.md) | what each bank holds and who reads it; ROMs with every piece in another place, and what differs on them |
| [docs/emulator-runs.md](docs/emulator-runs.md) | input scripts, save files, and 1,951 test jobs for maps, fights, shops and menus |
| [docs/menu.md](docs/menu.md) | the menus, shops and the title |
| [docs/battle.md](docs/battle.md) | how a fight runs, with its formulas |
| [docs/actor.md](docs/actor.md) | persons, monsters, the party and its tools on a map |
| [docs/cave.md](docs/cave.md) | how a floor of the Ancient Cave is made |
| [docs/casino.md](docs/casino.md) | the games of the casino: rules, odds, wins, random numbers |
| [docs/script.md](docs/script.md), [docs/script-commands.md](docs/script-commands.md) | the language of the event scripts |
| [docs/map-logic.md](docs/map-logic.md), [docs/logic-commands.md](docs/logic-commands.md) | the language of the switches, doors and riddles of the maps |
| [docs/map.md](docs/map.md) | maps and the world map: how they are stored, loaded and drawn |
| [docs/formats/](docs/formats/README.md) | the data formats: packed blocks, sound, texts |
