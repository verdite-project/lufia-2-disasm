"""Changed persons and a changed cave, built with --mod and looked at in the emulator (docs/actor.md, docs/cave.md).

    python tools/game/actorproof.py [--build-dir build/actorproof] [--jobs 2]

Two ROMs are built from changed copies of assets/, and each question is put to the original ROM as well, which must fail it:

    persons     behaviour 0 walks to the right and back instead of anywhere; person $53 of map $03 gets the look $0A; the picture of look $0C
                is turned upside down
    cave        the chests hold other things, the floors 1 to 10 are of another tileset
"""
import argparse
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "formats"), os.path.join(os.path.dirname(HERE), "formats", "sprites")]

import cavefloor                        # noqa: E402
import spsheets as sprites              # noqa: E402
from snesdis import profile             # noqa: E402
from snesdis.codec import png           # noqa: E402

ROOT = profile.current().root
ORIGINAL = profile.current().rom_path
STATE = os.path.join(ROOT, "build", "cmp", "states", "base", "party.mss")
MAP, FRAMES, OBJECTS = "03", 900, 0x4000                        # the pictures of the sprites begin here in the video memory
NUMBER, LOOK, X, Y, TILE, TILE_HIGH = 0x05FA, 0x05D2, 0x06BA, 0x06E2, 0x1E25E, 0x1E2A6
WALKER, NEW_LOOK, TURNED = 0x53, 0x0A, 0x0C
CAVE_FLOORS = 12


def edit(path, old, new, count=1):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if text.count(old) < 1:
        raise SystemExit("error: %s has no %r" % (path, old))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace(old, new, count))


def edit_persons(folder):
    # the programs of the persons keep their size: the ranges behind them are addressed from the same start
    edit(os.path.join(folder, "moves", "behaviours.txt"), "  wait_long 50 4\n  step_random\n", "  right\n  left\n  wait 20\n")
    edit(os.path.join(folder, "script", "maps", MAP + ".txt"), "new_person $%02X, $19" % WALKER, "new_person $%02X, $%02X" % (WALKER, NEW_LOOK))
    path = os.path.join(folder, "sprites", "sheets", "look_%02X.png" % TURNED)
    width, height, pixels, palette, _text = png.read(path)
    rows = [pixels[i:i + width] for i in range(0, len(pixels), width)]
    png.write(path, width, height, b"".join(rows[::-1]), palette)


def edit_cave(folder):
    path = os.path.join(folder, "cave", "chests.txt")
    with open(path, encoding="utf-8") as f:
        rows = f.read().split("\n")
    first = {}
    for i, row in enumerate(rows):
        w = row.split()
        if w and w[0] in ("common", "rare", "kept"):            # each list holds one thing only, its first one
            rows[i] = first.setdefault(w[0], " ".join(w[:2]))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows))
    path = os.path.join(folder, "cave", "tilesets.txt")
    edit(path, "floors 1 10 tileset 0", "floors 1 10 tileset 2")


def make(job):
    name, build_dir = job
    folder = os.path.join(build_dir, name + "-assets")
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), folder)
    {"persons": edit_persons, "cave": edit_cave}[name](folder)
    out = os.path.join(build_dir, name)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build.py"), "--build-dir", out, "--mod", "--assets", folder], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("error: the build of %s failed\n%s" % (name, (r.stdout + r.stderr)[-2000:]))
    return os.path.join(out, "lufia2.sfc")


def watch(job):
    """({person: [its squares, one after the other]}, video memory and work RAM of the last frame) of a map with nobody at the pad."""
    rom, home = job
    from snesdis.emu import jobs, mesen
    jobs.use_rom(rom)
    m = mesen.Mesen(home)
    m.load(rom)
    ways, last = {}, []

    def look(m, frame, w):
        if frame < 300:
            return
        for i in range(8, 40):
            if w[NUMBER + i] != 0xFF:
                way, here = ways.setdefault(w[NUMBER + i], []), (w[X + i], w[Y + i])
                if not way or way[-1] != here:
                    way.append(here)
        if frame == FRAMES - 1:
            last[:] = [bytes(m.mem(mesen.MEM_VRAM)), bytes(w)]
    jobs.run_job(m, {"id": "persons", "state": STATE, "action": {"warp": MAP, "at": [20, 20], "face": 4}, "frames": FRAMES}, on_frame_extra=look)
    m.close()
    return ways, last[0], last[1]


def shows(folder, vram, wram, person, look):
    """Are the tiles of this person a frame of the picture of this look in the files?"""
    i = next(i for i in range(8, 40) if wram[NUMBER + i] == person)
    s = next(s for s in sprites.sheets(profile.current().read_rom()) if s.name == "look_%02X" % look)
    data = sprites.undraw(s, os.path.join(folder, "sprites", "sheets", s.name + ".png"))
    at = OBJECTS + 32 * (wram[TILE + i] | (wram[TILE_HIGH + i] & 1) << 8)
    half = s.step // 2
    frame = vram[at:at + half] + vram[at + 0x200:at + 0x200 + half]
    return frame in [data[k:k + s.step] for k in range(0, len(data), s.step)]


def ask_persons(result, folder):
    """[(question, answer)]"""
    ways, vram, wram = result
    steps = {p: [(b[0] - a[0], b[1] - a[1]) for a, b in zip(w, w[1:])] for p, w in ways.items()}
    moved = [p for p, s in steps.items() if s]
    mine = steps[WALKER]
    return [
        ("nobody of the %d who walk goes up or down" % len(moved), len(moved) >= 5 and all(dy == 0 for p in moved for _dx, dy in steps[p])),
        ("person $%02X goes to and fro, %d steps" % (WALKER, len(mine)), len(mine) >= 5 and all(a[0] == -b[0] and a[0] in (1, -1) for a, b in zip(mine, mine[1:]))),
        ("person $%02X has the picture of look $%02X" % (WALKER, NEW_LOOK), shows(folder, vram, wram, WALKER, NEW_LOOK)),
        ("person $50 has the changed picture", shows(folder, vram, wram, 0x50, TURNED)),
    ]


def ask_cave(job):
    """The floors that a ROM builds, held against the tables of the changed one."""
    rom, changed, folder = job
    from snesdis.emu import jobs
    os.makedirs(folder, exist_ok=True)
    jobs.use_rom(rom)
    r = random.Random(7)
    list_ = [(i, 1 + 8 * i, r.randrange(1 << 30)) for i in range(CAVE_FLOORS)]
    built = cavefloor.play((folder, rom, (cavefloor.BUILD, cavefloor.DONE), STATE, list_, 0))
    with open(changed, "rb") as f:
        tables = cavefloor.Tables(f.read())
    total = {}
    for _i, _number, path in built:
        for what, ok, n in cavefloor.compare(tables, path)[1]:
            have = total.setdefault(what, [0, 0])
            have[0] += ok
            have[1] += n
    n = "%d floors: " % len(built)
    return [(n + "%s %d of %d" % (what, *total[what]), len(built) == CAVE_FLOORS and total[what][0] == total[what][1]) for what in ("things in chests", "squares")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "actorproof"))
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    top = os.path.abspath(a.build_dir)
    os.makedirs(top, exist_ok=True)
    if not os.path.isfile(STATE):
        raise SystemExit("error: %s is missing: python tools/emu/mkstate.py" % STATE)
    with ProcessPoolExecutor(a.jobs, max_tasks_per_child=1) as pool:      # a process can start the emulator only once
        persons, cave = pool.map(make, [("persons", top), ("cave", top)])
        ways = list(pool.map(watch, [(persons, os.path.join(top, "home_p1")), (ORIGINAL, os.path.join(top, "home_p0"))]))
        floors = list(pool.map(ask_cave, [(cave, cave, os.path.join(top, "cave1")), (ORIGINAL, cave, os.path.join(top, "cave0"))]))
    folder, bad = os.path.join(top, "persons-assets"), 0
    for title, new, old in (("persons", ask_persons(ways[0], folder), ask_persons(ways[1], folder)), ("cave", floors[0], floors[1])):
        print(title)
        for (what, yes), (before, was) in zip(new, old):
            good = yes and not was
            bad += not good
            print("  %-4s changed ROM: %s: %s; original: %s: %s" % ("ok" if good else "BAD", what, "yes" if yes else "no", before, "yes" if was else "no"))
    print("%d questions without the wanted answers" % bad if bad else "every change is seen, and the original has none of them")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
