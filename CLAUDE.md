# Lufia II: Rise of the Sinistrals (USA) disassembly

Goal: a byte-identical, fully named, relocatable ca65/ld65 source of Lufia II: Rise of the Sinistrals (USA), SNES, organised by
subsystem as if it had been written that way, with decoded, editable data. The game is hand-written 65816 assembly
with much of its behaviour in scripts of its own, so the deliverable is assembly, readable scripts and data, not C.
For open choices take what best serves a later PC port; editability and readability come first.

Base ROM: `baserom.sfc` in the root (gitignored), 2,621,440 bytes, LoROM, FastROM, 8 KB save RAM at `70:0000`, NTSC (60 frames a second), SHA-1
`a89931c1f29b161b8be717dfab4a4adb54b42b84`. Banks are 32 KB, `$80-$CF`, addresses `8000-FFFF`. File offset = `(bank & $7F) << 15 | (addr & $7FFF)`.

## Hard rules

1. **No game content in git**: no ROM, graphics, text, maps, music, scripts or stat tables, not as hex either. Decoded assets
   live in gitignored `assets/` and `build/`. Committed: code as assembly database, names, tools, format descriptions.
2. **Own analysis.** Do not open other disassemblies, script dumps or editors' sources of this game. Public format documentation
   may be used for facts: record each use in `docs/sources.md` and check the fact against the ROM.
3. **Byte-identical is the gate.** `python tools/build.py --build-dir build/<you>` prints MATCH and `python tools/lint.py` has 0 errors.
   A codec proves itself by decode, encode, compare.
4. **Evidence before names.** Name behaviour, not position, and only what the code shows. What is not understood keeps its
   automatic name. Read every use of an address before naming it. No wording about the work process in tracked files.
5. **Stay in your lane.** Edit only the files your brief gives you; list other changes you need in the report.
6. **Agents do not push.** Changes come as pull requests against `main`. Never send ROM bytes or anything derived from them to an outside service.
7. **Own worktree, own build directory.** Stop only processes you started, by PID.
8. **Emulator runs are headless and silent.**
9. **Every proof runs from tracked files.** A number in a document stands next to the command that prints it.
10. `toolkit/` is the toolkit (github.com/verdite-project/snesdis), a git submodule at a fixed commit: do not edit it here. In a new worktree, and after a pull that moved it: `git submodule update --init`. To try a toolkit change, set `SNESDIS_TOOLKIT` to your checkout. Report toolkit faults with a smallest case.

## Speed

Checks that do not depend on each other run side by side (`tools/check.py` does that). A measuring script should end in about a
minute unless a longer run is needed for a reliable answer. Never drop a check to save time. Several agents share 24 threads:
use at most 4 worker processes each (`CHECK_JOBS=4 make check`).

## Names

`Subsystem_VerbNoun` for routines, `PascalCase` for data and structs, `lowerCamelCase` for RAM and fields, `UPPER_SNAKE` for constants,
`@lowerCase` for local labels, the standard names for hardware registers.

## How it is made

`db/` (text) + ROM -> generated source -> ROM. Edit `db/`, never the output. The manuals are in the toolkit: `toolkit/docs/playbook.md`,
`database.md`, `relocation.md`, `emulator.md` beside it.

    python tools/show.py <address|name>      a routine with callers and callees, or all uses of a RAM address
    python tools/dis/trace.py ; python tools/dis/reloc.py        after a change of the seeds
    python tools/dis/dispatch.py [--untraced]                    jumps not resolved; untraced bytes that look like code
    make check BUILD=build/<you>                                 before every commit
