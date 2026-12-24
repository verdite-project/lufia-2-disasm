"""Changed maps in a changed game (docs/map.md, "Checks").

    python tools/formats/maps/mpplay.py [--build-dir build/maps-play] [--assets assets]
        A copy of the asset tree is edited, built with --mod, and played beside the original:
        wider      map $9E gets 12 columns at the right, and a way through its right wall; the party must walk to where the original has no map
        exit       a further exit at the end of that way, a row more in the record of the map; it must lead to its map
        wall       a wall in the way to the left; the party must stop there, and must not in the original
        metatile   the ground under that way gets the tile words of another metatile
        tile       one tile of the set gets other pixels
        world      8 x 8 squares of the world map become another square
        backdrop   the first background of the fights gets the map, tiles and palette of the fifth
        The screens of the changed game must agree with the changed files, and must not agree with the files of the original in just what was changed.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FORMATS = os.path.dirname(HERE)
sys.path[:0] = [FORMATS, os.path.dirname(FORMATS), HERE, os.path.join(FORMATS, "world"), os.path.join(FORMATS, "backdrops")]

import bdemu                    # noqa: E402
import bdtree                   # noqa: E402
import mpblocks as B            # noqa: E402
import mpemu                    # noqa: E402
import mptree as T              # noqa: E402
import wdemu                    # noqa: E402
import wdtree                   # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = mpemu.ROOT
MAP, START, MORE = 0x9E, (28, 9), 12            # the map, a place where an exit leads to, columns more
WALL_X, TARGET = 27, 0x9D                       # the wall is at the left side of this square
PARTY_X = 0x06BA
VRAM_TILES = 0x8000
WORLD_AT, WORLD_SIDE = (95, 60), 8              # changed squares of the world map


def edit(t):
    """Changes the tree. Returns what the checks need: the number of the metatile and of the tile."""
    m = t.blocks["map", "%02X" % MAP]
    x0, y0 = START
    for layer in m.layers:
        w, ground = layer.width, layer.cells[y0 * layer.width + x0] & ~(3 << 10)
        rows = [layer.cells[i:i + w] + [layer.cells[i + w - 1]] * MORE for i in range(0, len(layer.cells), w)]
        for y in (y0, y0 + 1):
            for x in range(x0 + 1, w + MORE - 1):
                rows[y][x] = ground
        if layer is m.layers[1]:
            rows[y0 + 1][x0 + 1:] = [c | 1 << 10 for c in rows[y0 + 1][x0 + 1:]]          # closed on top: the way is one square high
        layer.width, layer.cells = w + MORE, [c for r in rows for c in r]
    main = m.layers[1]
    main.cells[y0 * main.width + WALL_X] |= 1 << 11
    metatile = main.cells[y0 * main.width + x0] & B.CELL
    kinds = t.blocks["metatiles", "%02d" % t.of(MAP, "metatiles")]
    others = [i for i in range(1, len(kinds.tiles)) if kinds.tiles[i] != kinds.tiles[metatile] and len(set(kinds.tiles[i])) == 4]
    kinds.tiles[metatile] = kinds.tiles[others[0]]
    name = "tiles", "%02d" % t.of(MAP, "tiles")
    tile = kinds.tiles[metatile][0] & 0x3FF
    pixels = bytearray(t.blocks[name])
    pixels[32 * tile:32 * tile + 32] = bytes(b ^ 0xFF for b in pixels[32 * tile:32 * tile + 32])
    t.blocks[name] = bytes(pixels)
    return metatile, tile


def edit_world(folder):
    """Returns the changed world."""
    t = wdtree.read(folder)
    cells = t.maps["surface"]
    first = cells[WORLD_AT[1] * wdtree.SIDE + WORLD_AT[0]]
    other = next(i for i in range(1, len(t.squares["surface"])) if i != first and len(set(t.squares["surface"][i][0])) == 4)
    for y in range(WORLD_SIDE):
        for x in range(WORLD_SIDE):
            cells[(WORLD_AT[1] + y) * wdtree.SIDE + WORLD_AT[0] + x] = other
    wdtree.write_tree(t, folder, look=False)
    return t


def edit_backdrops(folder):
    t = bdtree.read(folder)
    t.records[0] = t.records[4][:3] + t.records[0][3:]
    bdtree.write_tree(t, folder, look=False)
    return t


def add_exit(path, width):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    head, rest = text.split("table exits\n")
    rows, rest = rest.split("\n\n", 1)
    rows += "\n  $%02X  area=%d,%d,%d,%d how=$F3 to=16,28 map=$%02X" % (len(rows.splitlines()), width + MORE - 3, START[1], width + MORE - 2, START[1] + 1, TARGET)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + "table exits\n" + rows + "\n\n" + rest)


def walk(folder, way, frames):
    path = os.path.join(folder, "walk_%s_%d.inp" % (way, frames))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("wait 260\nhold %s %d\nwait 600\n" % (way, frames))
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "maps-play"))
    ap.add_argument("--assets", default=os.path.join(ROOT, "assets"))
    a = ap.parse_args()
    folder = os.path.abspath(a.build_dir)
    tree, rom = os.path.join(folder, "tree"), profile.current().read_rom()
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(a.assets, tree)
    old, new = T.read(os.path.join(tree, "maps"), rom), T.read(os.path.join(tree, "maps"), rom)
    width = old.blocks["map", "%02X" % MAP].layers[0].width
    metatile, tile = edit(new)
    T.write(new, os.path.join(tree, "maps"), look=False)
    add_exit(os.path.join(tree, "maps", "records", "%02X.txt" % MAP), width)
    old_world, old_drops = wdtree.read(os.path.join(tree, "world")), bdtree.read(os.path.join(tree, "backdrops"))
    world, drops = edit_world(os.path.join(tree, "world")), edit_backdrops(os.path.join(tree, "backdrops"))
    log = os.path.join(folder, "build.log")
    with open(log, "w", encoding="utf-8") as f:
        code = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build.py"), "--build-dir", os.path.join(folder, "rom"), "--mod", "--assets", tree,
                               "--expand", "0x300000", "--move", "map/records_94.s=D0", "--move", "worldmap/blocks_9a.s=D1"], stdout=f, stderr=f, cwd=ROOT).returncode
    if code:
        raise SystemExit("the changed game does not build: see %s" % log)
    games = {"original": os.path.abspath(profile.current().rom_path), "changed": os.path.join(folder, "rom", os.path.basename(mod_rom(os.path.join(folder, "rom"))))}

    from snesdis.emu import jobs, mesen
    seen, m = {}, mesen.Mesen(os.path.join(folder, "home"))
    for name, path in games.items():
        own = os.path.join(folder, name)
        state = mpemu.states(own, path)
        jobs.use_rom(path)
        m.load(path)
        for key, way, hold, frames in (("right", "Right", 95, 460), ("exit", "Right", 230, 800), ("left", "Left", 130, 460)):
            seen[name, key] = visit(m, own, path, state, walk(folder, way, hold), frames, key)
        if name == "changed":
            at_world, at_fight = wdemu.visit(m, own, state, WORLD_AT, False, "world"), bdemu.visit(m, own, state, 0)
    m.close()

    def x(name, key):
        return seen[name, key]["wram"][PARTY_X]

    def on(name, key):
        return B.word(seen[name, key]["wram"], mpemu.CURRENT_MAP)
    results = []

    def check(name, ok, text):
        results.append(ok)
        print("%-6s %-10s %s" % ("ok" if ok else "WRONG", name, text))
    check("wider", x("changed", "right") >= width > x("original", "right"), "walking to the right ends in column %d, in the original in column %d of 0 to %d" % (x("changed", "right"), x("original", "right"), width - 1))
    check("exit", on("changed", "exit") == TARGET and on("original", "exit") == MAP, "walking on leads to map $%02X, in the original the party stays on $%02X" % (on("changed", "exit"), on("original", "exit")))
    check("wall", x("changed", "left") == WALL_X > x("original", "left"), "walking to the left ends in column %d, in the original in column %d" % (x("changed", "left"), x("original", "left")))
    got = seen["changed", "right"]
    at = VRAM_TILES + 32 * tile
    pixels, before = new.blocks["tiles", "%02d" % new.of(MAP, "tiles")], old.blocks["tiles", "%02d" % old.of(MAP, "tiles")]
    moving = range(1, 16)               # these come from the pictures of the moving tiles
    other = [n for n in range(len(before) // 32) if n not in moving and got["vram"][VRAM_TILES + 32 * n:][:32] != before[32 * n:][:32]]
    check("tile", got["vram"][at:at + 32] == pixels[32 * tile:][:32] and other == [tile], "tiles in the video memory that are not as in the original: %s; changed: %d" % (other, tile))
    count, _wrong = mpemu.compare(new, MAP, got)
    same, n, _words = mpemu.screen(new, MAP, got)
    bad = sum(v for (_k, ok), v in count.items() if not ok)
    check("files", not bad and same == n, "the screen of the changed game and the changed files: %d parts agree, %d do not; %d of %d pixels" % (sum(count.values()) - bad, bad, same, n))
    new_set = new.blocks["metatiles", "%02d" % new.of(MAP, "metatiles")]
    new.blocks["metatiles", "%02d" % new.of(MAP, "metatiles")] = old.blocks["metatiles", "%02d" % old.of(MAP, "metatiles")]
    count, _wrong = mpemu.compare(new, MAP, got)
    bad = sum(v for (k, ok), v in count.items() if not ok and k.startswith("cells"))
    check("metatile", bad > 0, "with the original's words for metatile %d (%s), %d cells of the screen are wrong" % (metatile, new_set.name.decode("ascii", "replace").strip(), bad))
    for name, seen_now, compare, after, first, kinds in (("world", at_world, lambda t, g: wdemu.compare(t, "surface", g), world, old_world, ("squares",)),
                                                         ("backdrop", at_fight, lambda t, g: bdemu.compare(t, 0, g), drops, old_drops, ("tiles", "cells", "colours"))):
        bad = sum(v for (_k, ok), v in compare(after, seen_now).items() if not ok) if seen_now else -1
        less = compare(first, seen_now) if seen_now else {}
        check(name, not bad and all(less.get((k, False), 0) for k in kinds), "%d differences to the changed files; to those of the original: %s"
              % (bad, ", ".join("%d %s" % (less.get((k, False), 0), k) for k in kinds)))
    return int(not all(results))


def visit(m, own, rom, state, inputs, frames, key):
    """As mpemu.visit, but the party may be on another map at the end."""
    from snesdis.emu import jobs, mesen
    got = mpemu.visit(m, own, rom, state, MAP, START, walk=inputs, frames=frames, name=key)
    if got is None:
        last = {}

        def every_frame(m, f, _w):
            if f == frames:
                last["wram"] = bytes(m.mem(mesen.MEM_WRAM))
        jobs.run_job(m, {"id": key, "state": state, "action": {"warp": "%02X" % MAP, "at": list(START), "face": 4}, "frames": frames + 4, "inputs": inputs}, on_frame_extra=every_frame)
        got = last
    return got


def mod_rom(folder):
    found = [f for f in os.listdir(folder) if f.endswith(".sfc")]
    if len(found) != 1:
        raise SystemExit("%s: want one ROM, not %s" % (folder, found))
    return found[0]


if __name__ == "__main__":
    sys.exit(main())
