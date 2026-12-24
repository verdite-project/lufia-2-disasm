"""Changed palettes, letters, pictures and animations in the running game (docs/formats/colours.md, text.md, sprites.md, animations.md).

    python tools/game/pictureproof.py play    [--build-dir build/pictureproof]     builds a changed game and plays it beside the original
    python tools/game/pictureproof.py control [--build-dir build/pictureproof]     the same with the original in the place of the changed one: every line must fail

What is changed: every palette of COLOURS gets its red, green and blue exchanged, every picture the opposite order of its colours; every animation begins with a command more
(a second one stands behind each `picture`) that makes the colours 32 to 47 (half of the background of the fight) black, and the scripts that nothing starts are taken out to make room.

Two runs on each game: from power-on through the title, the opening and the first map into the menu, and a fight. Every few frames the whole memory of palettes and pictures is
taken down. A palette or picture counts as shown when a row of 15 colours or a tile of it is found there. The original must show some as they are in its
files, and the changed game some as they are in the changed files that the original never shows.
Needs the emulator (tools/emu/setup.py).
"""
import argparse
import concurrent.futures as cf
import importlib.util
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, p) for p in ("tools", "tools/formats/colours", "tools/formats/sprites")]

from snesdis import profile                 # noqa: E402
from snesdis.c816 import to_off             # noqa: E402
from snesdis.codec import png               # noqa: E402

COLOURS = ("title", "title_sprites", "field_windows", "menu", "menu_windows", "menu_sprites", "heroes", "battle_marks", "battle_windows", "battle_letters", "animations")
PICTURES = (("font", "small", 4, 16), ("font", "window", 4, 16), ("font", "bars", 4, 16), ("sprites", "sheets/hero_0", 16, 32), ("sprites", "sheets/menu_signs", 16, 32))
IDLE = "; nothing starts what follows\n  picture"         # the largest piece of the scripts that nothing starts goes to the end of the file
DARK = "  set_light 2 -64\n"
MENU = "wait 90\npress X 4 160\npress A 4 120\npress B 4 90\n"
FIGHT = {"id": "proof", "frames": 1500, "profile": "fight", "profile_opt": {"attack": True}, "seed": 1, "action": {"heroes": {"0": {"level": 20, "hp": 900, "mp": 200, "stat": 60}}, "group": 12}}
EVERY = 5
ANIMATIONS = 0x1BEC                    # animCount: tracks and sprites of an animation that runs


def edit(path, change):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    new = change(text)
    if new == text:
        raise SystemExit("%s: nothing to change" % path)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)


def invert(path, colours):
    wide, tall, dots, palette, text = png.read(path)
    png.write(path, wide, tall, bytes(colours - v if v else 0 for v in dots), palette, text)


def animations(text):
    cut = text.rindex(IDLE)
    text = re.sub(r"(?m)^((?:animation .*\n)+)((?:at_\w+:\n)*)(?!  picture)", lambda m: m[0] + DARK, text[:cut])
    return re.sub(r"(?m)^  picture .*\n", lambda m: m[0] + DARK, text)               # it takes the light away again


def make(tree):
    if os.path.exists(tree):
        if not os.path.isdir(os.path.join(tree, "colours")):
            raise SystemExit("%s exists and is no asset tree" % tree)
        shutil.rmtree(tree)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    for name in COLOURS:
        edit(os.path.join(tree, "colours", name + ".gpl"), lambda t: re.sub(r"(?m)^( *\d+)( +\d+)( +\d+)(?=\t)", lambda m: m[2] + m[3] + " " + m[1], t))
    for codec, name, colours, _tile in PICTURES:
        invert(os.path.join(tree, codec, name + ".png"), colours)
    edit(os.path.join(tree, "animations", "animations.txt"), animations)


def chunks(kind, data, size):
    """The rows of 15 colours, or the tiles, that are not empty or of one value."""
    parts = [data[i:i + size] for i in range(0, len(data) - size + 1, size)]
    return {p[2:] if kind == "colours" else p for p in parts if len(set(p[2:])) > (4 if size == 32 else 1)}


def expected(build):
    """[(name, kind, size, old, new)]"""
    import coltree
    import spsheets
    spec = importlib.util.spec_from_file_location("fontcli", os.path.join(ROOT, "tools", "formats", "font", "cli.py"))
    font = importlib.util.module_from_spec(spec)            # every codec has a cli.py
    spec.loader.exec_module(font)
    rom, out = profile.current().read_rom(), []

    def built(codec, name):
        with open(os.path.join(build, "assets", codec, name + ".bin"), "rb") as f:
            return f.read()
    for item in coltree.FILES:
        if item[0] in COLOURS:
            out.append((item[0], "colours", 32, coltree.original(rom, item), built("colours", item[0])))
    for sheet in font.SHEETS:
        if any(n == sheet[0] for _c, n, _k, _t in PICTURES):
            out.append((sheet[0], "tiles", 16, font.original(rom, sheet), built("font", sheet[0])))
    for name, at, count, _p in spsheets.OTHERS + spsheets.SMALL:
        if any(n == "sheets/" + name for _c, n, _k, _t in PICTURES):
            size = count * (512 if name.startswith("hero") else 128)
            out.append((name, "tiles", 32, rom[to_off(at):to_off(at) + size], built("sprites", name)))
    return [(name, kind, size, chunks(kind, old, size), chunks(kind, new, size)) for name, kind, size, old, new in out]


def run(folder, rom, which):
    """What the memory of the pictures held: {"colours", "tiles16", "tiles32"}, and in how many of the frames with an
    animation the colours 32 to 47 were black while 48 to 63 were not."""
    from snesdis.emu import jobs, mesen
    seen, dark, frames = {"colours": set(), 16: set(), 32: set()}, 0, 0
    folder = os.path.join(folder, which)
    os.makedirs(os.path.join(folder, "home"), exist_ok=True)
    if which == "walk":
        with open(os.path.join(ROOT, "inputs", "start.inp"), encoding="utf-8") as f:
            text = f.read()
        path = os.path.join(folder, "walk.inp").replace("\\", "/")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + MENU)
        job = {"id": "walk", "inputs": path, "frames": 3200}
    else:
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "emu", "mkstate.py"), "--rom", rom, "--states", os.path.join(folder, "states")], check=True, stdout=subprocess.DEVNULL)
        job = dict(FIGHT, state=os.path.join(folder, "states", "control.mss"))

    def frame(m, f, w):
        nonlocal dark, frames
        if f % EVERY:
            return
        colours, vram = bytes(m.mem(mesen.MEM_CGRAM)), bytes(m.mem(mesen.MEM_VRAM))
        seen["colours"].update(colours[i + 2:i + 32] for i in range(0, 512, 32))
        for size in (16, 32):
            seen[size].update(vram[i:i + size] for i in range(0, len(vram), size))
        if w[0x0A13] and w[ANIMATIONS]:
            frames += 1
            dark += not any(colours[66:96]) and any(colours[98:128])
    jobs.use_rom(rom)
    m = mesen.Mesen(os.path.join(folder, "home"))
    m.load(rom)
    jobs.run_job(m, job, on_frame_extra=frame)
    m.close()
    return seen, dark, frames


def compare(items, base, other):
    bad = 0
    for name, kind, size, old, new in items:
        old, new = old - new, new - old
        key = "colours" if kind == "colours" else size
        a, b = (set().union(*(r[w][0][key] for w in ("walk", "fight"))) for r in (base, other))
        ok = bool(old & a) and bool((new - a) & b)
        bad += not ok
        print("%-5s %-15s %4d of %4d %-7s shown in the original, %4d changed ones in the other game" % ("ok" if ok else "WRONG", name, len(old & a), len(old), kind, len((new - a) & b)))
    (_s, dark0, frames0), (_s, dark, frames) = base["fight"], other["fight"]
    ok = frames0 and frames and not dark0 and dark
    print("%-5s animations.txt   half of the background is black in %d of %d frames with an animation, in the original in %d of %d" % ("ok" if ok else "WRONG", dark, frames, dark0, frames0))
    return bad + (not ok), len(items) + 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("play", "control"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "pictureproof"))
    a = ap.parse_args()
    build = os.path.abspath(a.build_dir)
    os.makedirs(build, exist_ok=True)
    tree, base = os.path.join(build, "assets-changed"), os.path.abspath(profile.current().rom_path)
    make(tree)
    with open(os.path.join(build, "build.log"), "w", encoding="utf-8") as f:
        if subprocess.run([sys.executable, "tools/build.py", "--build-dir", build, "--mod", "--assets", tree], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode:
            raise SystemExit("the build failed: %s" % f.name)
    roms = {"original": base, "other": base if a.command == "control" else os.path.join(build, "lufia2.sfc")}
    with cf.ProcessPoolExecutor(4) as pool:
        todo = {(g, w): pool.submit(run, os.path.join(build, g), rom, w) for g, rom in roms.items() for w in ("walk", "fight")}
        got = {g: {w: todo[g, w].result() for w in ("walk", "fight")} for g in roms}
    bad, count = compare(expected(build), got["original"], got["other"])
    if a.command == "control":
        print("control: %d of %d lines fail, as they must" % (bad, count))
        return int(bad != count)
    print("play: %d of %d lines wrong" % (bad, count))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
