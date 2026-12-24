"""The backgrounds of the fights in the emulator against the files (docs/formats/backdrops.md).

    python tools/formats/backdrops/bdemu.py compare [--build-dir build/maps-emu] [--rom ROM] [--assets assets/backdrops]
        A fight is started before each of the 24 backgrounds. Compared are the tiles (at $3000 of the video memory), the tile map (at $0000), the colours 32 to 63, and
        the pixels of the lines 0 to 127 that no sprite covers (the fight makes 8 at both sides black, and has its windows below). Background 0 moves in waves: its
        pixels are not compared.
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "maps"), os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))]

import bdtree as T              # noqa: E402
import mpemu                    # noqa: E402
import mprender                 # noqa: E402
from mpblocks import word       # noqa: E402
from snesdis import profile     # noqa: E402

FRAMES = 400
ASKED, BACKGROUND, FIGHT = 0x1F8A0, 0x11E1, 0x0A13
TILES_AT, LINES = 0x6000, range(0, 128)
MOVES = 0                               # the one background with waves (BackEffect_StartWaves)


def visit(m, folder, state, number):
    from snesdis.emu import jobs, mesen
    shot = os.path.join(folder, "shots", "backdrop_%02d.png" % number).replace("\\", "/")
    os.makedirs(os.path.dirname(shot), exist_ok=True)
    if os.path.isfile(shot):
        os.remove(shot)
    got = {}

    def every_frame(m, f, w):
        if not w[FIGHT]:
            m.write(ASKED, number, mesen.MEM_WRAM)
        if f == FRAMES - 3:
            m.load_script("shot", "local n = 0\nemu.addEventCallback(function()\n  n = n + 1\n  if n ~= 2 then return end\n  local f = io.open('%s', 'wb')\n"
                          "  f:write(emu.takeScreenshot())\n  f:close()\nend, emu.eventType.endFrame)\n" % shot)
        if f == FRAMES - 2:
            got.update({n: bytes(m.mem(k)) for n, k in (("vram", mesen.MEM_VRAM), ("cgram", mesen.MEM_CGRAM), ("oam", mesen.MEM_OAM), ("wram", mesen.MEM_WRAM))})
    jobs.run_job(m, {"id": "backdrop", "state": state, "action": {"group": 5}, "frames": FRAMES + 4}, on_frame_extra=every_frame)
    return dict(got, shot=shot) if got["wram"][FIGHT] and got["wram"][BACKGROUND] == number else None


def compare(t, number, got):
    out = collections.Counter()
    m, s, p, _effect = t.records[number]
    vram, cgram = got["vram"], got["cgram"]
    for i in range(0, len(t.tiles[s]), 32):
        out["tiles", vram[TILES_AT + i:TILES_AT + i + 32] == t.tiles[s][i:i + 32]] += 1
    for i, w in enumerate(t.maps[m]):
        out["cells", word(vram, 2 * i) == w] += 1
    for i in range(0, T.PALETTE, 2):
        out["colours", cgram[64 + i:66 + i] == t.palettes[p][i:i + 2]] += 1
    _w, _h, pixels, _c = T.picture(t, number)
    real, skip = mpemu.read_rgb(got["shot"]), mpemu.sprites(got["oam"])
    for y in LINES if number != MOVES else ():
        for x in range(8, 248):
            if 256 * y + x not in skip:
                c = pixels[256 * y + x]
                out["pixels", real[3 * (256 * y + x):][:3] == mprender.rgb(word(cgram, 2 * c if c & 15 else 0))] += 1
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("compare",))
    ap.add_argument("--build-dir", default=os.path.join(mpemu.ROOT, "build", "maps-emu"))
    ap.add_argument("--rom", default=profile.current().rom_path)
    ap.add_argument("--assets", help="compare with this tree, not with the ROM")
    a = ap.parse_args()
    folder, rom = os.path.abspath(a.build_dir), os.path.abspath(a.rom)
    os.makedirs(folder, exist_ok=True)
    state = mpemu.states(folder, rom)
    from snesdis.emu import jobs, mesen
    t = T.read(a.assets) if a.assets else T.from_rom(profile.current().read_rom())
    jobs.use_rom(rom)
    m = mesen.Mesen(os.path.join(folder, "home_backdrops"))
    m.load(rom)
    total, away = collections.Counter(), 0
    for number in range(T.COUNT):
        got = visit(m, folder, state, number)
        if got is None:
            away += 1
            print("%d: no fight" % number)
            continue
        count = compare(t, number, got)
        total += count
        wrong = {k: v for (k, ok), v in count.items() if not ok and v}
        if wrong:
            print("%d: %s" % (number, ", ".join("%d %s differ" % (v, k) for k, v in wrong.items())))
    m.close()
    print("%d backgrounds compared" % (T.COUNT - away))
    for kind in ("tiles", "cells", "colours", "pixels"):
        print("%-10s %8d agree, %d do not" % (kind, total[kind, True], total[kind, False]))
    return int(bool(away) or any(v for (_k, ok), v in total.items() if not ok))


if __name__ == "__main__":
    sys.exit(main())
