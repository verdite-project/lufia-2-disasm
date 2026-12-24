"""The maps in the emulator against the pictures drawn from the files (docs/map.md, "Checks").

    python tools/formats/maps/mpemu.py compare [--build-dir build/maps-emu] [--jobs 4] [--picture] [MAP ...]
        The party is sent to each map through an exit, walks a little (it stands still where the walk leads out of the map, into a fight or to a place to save), and then the game's memory is compared with what the files say:
        tiles     every tile of the set and of the further layer in the video memory; of the moving tiles one of the pictures
        colours   the colours of the backgrounds; one that changes must be one of its steps
        cells     the tile words of the screen, 30 x 28 for each layer (the game covers 8 pixels at both sides), in the tile maps of BG1, BG2 and BG3. Cells that a program of the map has changed,
                  or that belong to a hidden room, are counted apart: there the cell in work RAM decides
        picture   the pixels of the screen that no sprite covers and no window
"""
import argparse
import collections
import json
import os
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE)), HERE]

import mpblocks as B            # noqa: E402
import mprecord                 # noqa: E402
import mprender                 # noqa: E402
import mptiles                  # noqa: E402
import mptree as T              # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.codec import png, tiles    # noqa: E402

ROOT = profile.current().root
FRAMES = 420                            # from the exit to the comparison
LAYER_X, LAYER_Y, LAYER_CELLS, LAYER_WIDTH, LAYER_HEIGHT, LAYER_MODE = 0x121E, 0x1226, 0x1D008, 0x1D010, 0x1D018, 0x1D020
CURRENT_MAP, FIGHT, PAGE = 0x05AC, 0x0A13, 0x006A          # PAGE: bank of what the NMI calls, $83 on a map
TILE_MAPS = {0: 0x0400, 1: 0x0000, 2: 0x0800}   # layer of the map: its tile map in the video memory (words)
BACKGROUND = {0: 1, 1: 0, 2: 2}         # layer of the map: background
# Differences that the original itself has, and why
KNOWN = {0xE9: (20, "the camera stands half a square off the grid, and the game leaves the last column of the screen unwritten"),
         0xF0: (4, "its palette, the last one, goes on behind the end of the bank"),
         0xF1: (32, "it uses metatiles that its set does not have")}
SIZES = ((8, 16), (8, 32), (8, 64), (16, 32), (16, 64), (32, 64), (16, 32), (16, 32))


def arrivals(t):
    """{map: [(x, y)]} where exits of other maps lead to."""
    out = collections.defaultdict(list)
    for r in t.records:
        for k, rows, _steps in mprecord.decode(r):
            if k == mprecord.KEYS["exits"]:
                for row in rows:
                    out[row[8]].append((row[6], row[7]))
    return out


def states(folder, rom):
    path = os.path.join(folder, "states", "control.mss")
    if not os.path.isfile(path):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "emu", "mkstate.py"), "--rom", rom, "--states", os.path.dirname(path)], check=True, stdout=subprocess.DEVNULL)
    return path


def visit(m, folder, rom, state, number, at, walk=None, frames=FRAMES, name=None):
    """Send the party to a map; m: the emulator. Returns {"wram", "vram", "cgram", "oam", "shot"} at the end, or None if it is not there, or something else has the screen."""
    from snesdis.emu import jobs, mesen
    shot = os.path.join(folder, "shots", "%s.png" % (name or "%02X" % number)).replace("\\", "/")
    os.makedirs(os.path.dirname(shot), exist_ok=True)
    got = {}

    def every_frame(m, f, w):
        if f == frames - 3:
            m.load_script("shot", "local n = 0\nemu.addEventCallback(function()\n  n = n + 1\n  if n ~= 2 then return end\n  local f = io.open('%s', 'wb')\n"
                          "  f:write(emu.takeScreenshot())\n  f:close()\nend, emu.eventType.endFrame)\n" % shot)
        got[f] = {n: bytes(m.mem(k)) for n, k in (("vram", mesen.MEM_VRAM), ("cgram", mesen.MEM_CGRAM), ("oam", mesen.MEM_OAM), ("wram", mesen.MEM_WRAM))} if f >= frames - 3 else None

    job = {"id": "map", "state": state, "action": {"warp": "%02X" % number, "at": list(at), "face": 4}, "frames": frames + 4}
    if number == 0xF0:
        job["action"]["from"] = "00"                # from any other map than the world map the game lays out a floor of the cave there (83:B254)
    if walk:
        job["inputs"] = walk
    if os.path.isfile(shot):
        os.remove(shot)
    jobs.run_job(m, job, on_frame_extra=every_frame)
    out = got[frames]
    if out is None or B.word(out["wram"], CURRENT_MAP) != number or out["wram"][FIGHT] or out["wram"][PAGE] & 0x7F != 3:
        return None
    out["shot"], out["on_screen"] = shot, dict(got[frames - 2], positions=got[frames - 3]["wram"])      # what the screenshot was made from
    return out


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def place(wram, i):
    """Upper left corner of the screen in layer i, in pixels: the camera stands half a square left of it."""
    return signed(B.word(wram, LAYER_X + 2 * i)) + 8, signed(B.word(wram, LAYER_Y + 2 * i))


def compare(t, number, got):
    """Counter of what agrees and what does not."""
    count, wrong = collections.Counter(), []
    wram, vram, cgram = got["wram"], got["vram"], got["cgram"]
    pair = t.pair(number)
    # tiles
    data = t.blocks["tiles", "%02d" % t.of(number, "tiles")]
    moving = t.blocks["tiles", "animated_%d" % pair["animated"]] if pair["animated"] else b""
    pictures = [moving[i:i + mptiles.PICTURE] for i in range(0, len(moving), mptiles.PICTURE)]
    for i in range(len(data) // 32):
        have = vram[0x8000 + 32 * i:0x8020 + 32 * i]
        same = have == data[32 * i:32 * i + 32] or any(have == p[32 * i - 32:32 * i] for p in pictures if 1 <= i <= mptiles.MOVING)
        count["tiles", same] += 1
        if not same:
            wrong.append("tile %03X" % i)
    if pair["tiles"]:
        data = t.blocks["tiles", "further_%d" % pair["tiles"]]
        for i in range(0, len(data), 16):
            same = vram[0x2000 + i:0x2010 + i] == data[i:i + 16]
            count["tiles", same] += 1
            if not same:
                wrong.append("further tile %03X" % (i // 16))
    # colours
    colours, steps = t.colours(t.of(number, "palette")), {}
    if t.of(number, "colours"):
        steps = {n: {w for _f, w in s} for n, s in t.changes[t.of(number, "colours") - 1]}
    for i in range(t.first_colour(t.of(number, "palette")), 128):
        have = B.word(cgram, 2 * i)
        same = have in steps.get(i, ()) or have == colours[i] & 0x7FFF
        count["colours", same] += 1
        if not same:
            wrong.append("colour %d is %04X, not %04X" % (i, have, colours[i]))
    # cells
    layers = list(t.blocks["map", "%02X" % number].layers)
    sets = [t.blocks["metatiles", "%02d" % t.of(number, "metatiles")]] * 2
    if pair["layer"]:
        layers.append(t.blocks["map", "further_%d" % pair["layer"]].layers[0])
        sets.append(t.blocks["metatiles", "further_%d" % pair["metatiles"]])
    first = B.word(wram, 0x10000 + B.word(wram, LAYER_CELLS)) & B.CELL
    for i, layer in enumerate(layers):
        x0, y0 = place(wram, i)
        cells = 0x10000 + B.word(wram, LAYER_CELLS + 2 * i)
        for y in range(y0 // 8, y0 // 8 + 28):
            for x in range(x0 // 8 + 1, x0 // 8 + 31):
                at = y // 2 % layer.height * layer.width + x // 2 % layer.width
                now, then = B.word(wram, cells + 2 * at), layer.cells[at]
                hidden = now >> B.ROOMS & 3 == 3
                want = first if hidden else now & B.CELL
                kind = "cells from work RAM" if hidden or (now ^ then) & B.CELL else "cells"
                have = B.word(vram, 2 * (TILE_MAPS[i] + y % 32 * 32 + x % 32))
                words = sets[i].tiles
                same = have == (words[want][2 * (x % 2) + y % 2] if want < len(words) else None)
                count[kind, same] += 1
                if not same:
                    wrong.append("layer %d cell %d,%d" % (i, x // 2, y // 2))
    return count, wrong


def sprites(oam):
    """The set of pixels (y * 256 + x) that sprites may cover."""
    out = set()
    for i in range(128):
        x, y = oam[4 * i], oam[4 * i + 1]
        high = oam[512 + i // 4] >> 2 * (i % 4) & 3
        size = SIZES[3][high >> 1]
        x -= 256 if high & 1 else 0
        for py in range(y, y + size + 1):
            if py & 255 < 224:
                out.update((py & 255) * 256 + px for px in range(max(x, 0), min(x + size, 256)))
    return out


def read_rgb(path):
    """The pixels of a screenshot of 256 x 224 as RGB bytes."""
    with open(path, "rb") as f:
        b = f.read()
    at, data = 8, b""
    while at < len(b):
        n, kind = struct.unpack(">I4s", b[at:at + 8])
        if kind == b"IHDR":
            width, height, depth, form = struct.unpack(">IIBB", b[at + 8:at + 18])
        elif kind == b"IDAT":
            data += b[at + 8:at + 8 + n]
        at += 12 + n
    if (width, height, depth) != (256, 224, 8) or form not in (2, 6):
        raise SystemExit("%s: a screenshot of an unknown form (%d x %d, depth %d, type %d)" % (path, width, height, depth, form))
    size = 3 if form == 2 else 4
    out = png._unfilter(zlib.decompress(data), 256 * size, 224, size)
    return bytes(out) if size == 3 else bytes(v for i, v in enumerate(out) if i % 4 != 3)


def windows(now, before):
    """Where the texts and windows of BG3 are, for a map without a further layer: a byte for each pixel, 0: nothing."""
    vram, x0, y0 = now["vram"], B.word(before, 0x0594 + 8), B.word(before, 0x0594 + 10)
    seen, out = {}, bytearray()
    for y in range(y0 + 1, y0 + 225):
        row = bytearray()
        for x in range(33):
            at = x0 // 8 + x
            w = B.word(vram, 2 * (TILE_MAPS[2] + y // 8 % 32 * 32 + at % 32))
            if w & 0x3FF not in seen:
                seen[w & 0x3FF] = tiles.decode_tile("2", vram, 0x2000 + 16 * (w & 0x3FF))
            line = 8 * (7 - y % 8 if w & 0x8000 else y % 8)
            part = seen[w & 0x3FF][line:line + 8]
            row += part[::-1] if w & 0x4000 else part
        out += row[x0 % 8:x0 % 8 + 256]
    marked = [i for i, v in enumerate(out) if v]
    if marked:
        left, right, top, bottom = min(i % 256 for i in marked), max(i % 256 for i in marked), marked[0] // 256, marked[-1] // 256
        out = bytearray(int(top - 8 <= i // 256 <= bottom + 8 and left - 8 <= i % 256 <= right + 8) for i in range(224 * 256))
    return bytes(out)


def screen(t, number, got):
    """(pixels that agree, pixels compared, picture) of the backgrounds on the screen, from the files, with the colours of that moment."""
    s, seen = mprender.Scene(t, number), got["on_screen"]
    s.words = [B.word(seen["cgram"], 2 * i) for i in range(128)]
    if t.pair(number)["animated"]:              # the picture of the moving tiles that is there now
        s.painters[0].pixels[1:16] = [tiles.decode_tile("4", seen["vram"], 0x8000 + 32 * i) for i in range(1, 16)]
    wram, before = seen["wram"], seen["positions"]
    found = {}
    first = B.word(wram, 0x10000 + B.word(wram, LAYER_CELLS)) & B.CELL
    for i, bg in BACKGROUND.items():
        if bg not in s.layers:
            continue
        layer = s.layers[bg]
        x0, y0 = place(before, i)
        y0 += 1                         # the first line of the picture shows the second line of a background
        base = 0x10000 + B.word(wram, LAYER_CELLS + 2 * i)
        rows = []
        for y in range(y0, y0 + 224):
            row = bytearray()
            for x in range(x0 // 16, (x0 + 255) // 16 + 1):
                c = B.word(wram, base + 2 * (y // 16 % layer.height * layer.width + x % layer.width))
                row += s.painters[bg].cell(first if c >> B.ROOMS & 3 == 3 else c & B.CELL)[y % 16]
            rows.append(bytes(row[x0 % 16:x0 % 16 + 256]))
        found[bg] = b"".join(rows)
    text = bytes(224 * 256) if 2 in s.layers else windows(seen, before)
    words = []
    for y in range(0, 224 * 256, 256):
        words += s.words_of({bg: p[y:y + 256] for bg, p in found.items()})
    real = read_rgb(got["shot"])
    skip = sprites(seen["oam"])
    same = n = 0
    for i, w in enumerate(words):
        if i not in skip and not text[i] and 8 <= i % 256 < 248:
            n += 1
            same += real[3 * i:3 * i + 3] == mprender.rgb(w)
    return same, n, words


def _some(job):
    folder, rom, state, numbers, assets, picture, walks, k = job
    from snesdis.emu import jobs, mesen
    t = T.read(assets, profile.current().read_rom()) if assets else T.from_rom(profile.current().read_rom())
    ways = arrivals(t)
    jobs.use_rom(rom)
    m = mesen.Mesen(os.path.join(folder, "home_%d" % k))
    m.load(rom)
    out = []
    for number in numbers:
        x, y = (ways.get(number) or [(8, 8)])[0]
        got = visit(m, folder, rom, state, number, (x, y), walk=walks[number % 4]) or visit(m, folder, rom, state, number, (x, y))
        if got is None:
            out.append((number, None, [], None))
            continue
        count, wrong = compare(t, number, got)
        out.append((number, count, wrong, screen(t, number, got)[:2] if picture else None))
    m.close()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("compare",))
    ap.add_argument("maps", nargs="*")
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "maps-emu"))
    ap.add_argument("--rom", default=profile.current().rom_path)
    ap.add_argument("--assets", help="compare with this tree, not with the ROM")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--picture", action="store_true")
    a = ap.parse_args()
    folder, rom = os.path.abspath(a.build_dir), os.path.abspath(a.rom)
    os.makedirs(folder, exist_ok=True)
    state = states(folder, rom)
    walks = [os.path.join(folder, "walk_%s.inp" % way) for way in ("Down", "Up", "Left", "Right")]
    for w in walks:
        with open(w, "w", encoding="utf-8", newline="\n") as f:
            f.write("wait 260\nhold %s 80\nwait 200\n" % w[:-4].rsplit("_", 1)[1])
    numbers = [int(m, 16) for m in a.maps] or list(range(B.FIRST_MAP, B.FIRST_MAP + B.MAPS))
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(a.jobs) as pool:
        results = sorted((r for part in pool.map(_some, [(folder, rom, state, numbers[k::a.jobs], a.assets, a.picture, walks, k) for k in range(a.jobs)]) for r in part), key=lambda r: r[0])
    total, away, failed = collections.Counter(), [], False
    pixels = [0, 0]
    for number, count, wrong, same in results:
        if count is None:
            away.append("%02X" % number)
            continue
        total += count
        if same:
            pixels = [p + q for p, q in zip(pixels, same)]
        bad = sum(v for (_k, ok), v in count.items() if not ok)
        if bad or same and same[0] != same[1]:
            print("map $%02X: %d differences: %s%s" % (number, bad, ", ".join(wrong[:4]), "" if not same else "; %d of %d pixels" % same))
            if KNOWN.get(number, (0,))[0] == bad:
                print("         known: " + KNOWN[number][1])
            else:
                failed = True
    with open(os.path.join(folder, "compare.json"), "w", encoding="utf-8") as f:
        json.dump({"%02X" % r[0]: None if r[1] is None else {"%s %s" % k: v for k, v in r[1].items()} for r in results}, f, indent=1)
    print("%d maps compared%s" % (len(results) - len(away), "; not reached: " + " ".join(away) if away else ""))
    for kind in ("tiles", "colours", "cells", "cells from work RAM"):
        print("%-20s %7d agree, %d do not" % (kind, total[kind, True], total[kind, False]))
    if a.picture:
        print("%-20s %7d agree, %d do not" % ("pixels", pixels[0], pixels[1] - pixels[0]))
    return int(bool(away) or failed)


if __name__ == "__main__":
    sys.exit(main())
