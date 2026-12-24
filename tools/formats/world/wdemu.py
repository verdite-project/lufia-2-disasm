"""The world map in the emulator against the files (docs/map.md, "Checks").

    python tools/formats/world/wdemu.py compare [--build-dir build/maps-emu] [--rom ROM] [--assets assets/world]
        The party is put at 24 places of the world map and at 8 of the bottom of the sea. Compared are
        tiles     the 256 tiles in the video memory
        colours   1 to 127 (the game makes colour 0 black); those that turn may be in any order
        squares   the 64 x 64 squares around the place in the tile map of mode 7
        pixels    those of the screen that no sprite covers, with the colours of that moment; only on the world map, since the bottom of the sea is always tilted
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "maps"), os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))]

import mpemu                    # noqa: E402
import mprender                 # noqa: E402
import wdtree as T              # noqa: E402
from mpblocks import word       # noqa: E402
from snesdis import profile     # noqa: E402

FRAMES = 300
NMI_BANK = 0x86
WORLD_NUMBER, WORLD_X, WORLD_Y, VIEW = 0x09EA, 0x11E8, 0x11EA, 0x11DE
PLACES = [(x, y) for y in (20, 60, 100, 140, 180, 220) for x in (30, 95, 160, 225)]
SEA_PLACES = [(x, y) for y in (60, 180) for x in (30, 95, 160, 225)]


def visit(m, folder, state, at, sea, name):
    """What the emulator has after the party went to a square; None if the world map is not there."""
    from snesdis.emu import jobs, mesen
    shot = os.path.join(folder, "shots", "%s.png" % name).replace("\\", "/")
    os.makedirs(os.path.dirname(shot), exist_ok=True)
    if os.path.isfile(shot):
        os.remove(shot)
    got = {}

    def every_frame(m, f, _w):
        if f == FRAMES - 3:
            m.load_script("shot", "local n = 0\nemu.addEventCallback(function()\n  n = n + 1\n  if n ~= 2 then return end\n  local f = io.open('%s', 'wb')\n"
                          "  f:write(emu.takeScreenshot())\n  f:close()\nend, emu.eventType.endFrame)\n" % shot)
        if f >= FRAMES - 3:
            got[f] = {n: bytes(m.mem(k)) for n, k in (("vram", mesen.MEM_VRAM), ("cgram", mesen.MEM_CGRAM), ("oam", mesen.MEM_OAM), ("wram", mesen.MEM_WRAM))}
    action = {"poke": {"7E09E0": "010100%02X%02X" % at if sea else "FF00"}, "warp": "00", "at": list(at), "face": 4}
    jobs.run_job(m, {"id": "world", "state": state, "action": action, "frames": FRAMES + 4}, on_frame_extra=every_frame)
    w = got[FRAMES]["wram"]
    if w[mpemu.PAGE] != NMI_BANK or w[WORLD_NUMBER] != int(sea):
        return None
    return dict(got[FRAMES], shot=shot, on_screen=got[FRAMES - 2])


def compare(t, name, got):
    """Counter {(kind, agrees): number}."""
    out = collections.Counter()
    vram, wram, cells, squares = got["vram"], got["wram"], t.maps[name], t.squares[name]
    for i in range(256):
        out["tiles", vram[128 * i + 1:128 * i + 129:2] == t.tiles[name][64 * i:64 * i + 64]] += 1
    have, want = [word(got["cgram"], 2 * i) for i in range(128)], [word(t.colours[name], 2 * i) for i in range(128)]
    turning = set()
    for i, v in (t.cycles[name] or (0, 0, {}))[2].items():
        part = range(16 * i + 1, 16 * i + 2 + (v & 255))
        turning.update(part)
        out["colours", sorted(have[c] for c in part) == sorted(want[c] for c in part)] += len(part)
    for c in range(1, 128):
        if c not in turning:
            out["colours", have[c] == want[c]] += 1
    cx, cy = word(wram, WORLD_X) // 16, word(wram, WORLD_Y) // 16
    for y in range(cy - 32, cy + 32):
        for x in range(cx - 32, cx + 32):
            at = 2 * ((y & 63) * 256 + (x & 63) * 2)
            four = (vram[at], vram[at + 256], vram[at + 2], vram[at + 258])
            out["squares", four == squares[cells[(y & 255) * T.SIDE + (x & 255)]][0]] += 1
    return out


def screen(t, name, got):
    """(pixels that agree, pixels compared)."""
    seen = got["on_screen"]
    wram, words = seen["wram"], [word(seen["cgram"], 2 * i) for i in range(256)]
    real, skip, rows = mpemu.read_rgb(got["shot"]), mpemu.sprites(seen["oam"]), T.square_rows(t, name)
    x0, y0 = word(wram, WORLD_X) - 128, word(wram, WORLD_Y) - 112 + 1
    same = n = 0
    for y in range(224):
        for x in range(256):
            i = 256 * y + x
            if i in skip:
                continue
            px, py = x0 + x & 0xFFF, y0 + y & 0xFFF
            n += 1
            same += real[3 * i:3 * i + 3] == mprender.rgb(words[rows[t.maps[name][py // 16 * T.SIDE + px // 16]][py % 16][px % 16]])
    return same, n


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
    m = mesen.Mesen(os.path.join(folder, "home_world"))
    m.load(rom)
    total, away = collections.Counter(), 0
    for sea, places in ((False, PLACES), (True, SEA_PLACES)):
        for at in places:
            name = "sea" if sea else "surface"
            got = visit(m, folder, state, at, sea, "%s_%d_%d" % ((name,) + at))
            if got is None:
                away += 1
                print("%s %d,%d: the world map is not on the screen" % ((name,) + at))
                continue
            count = compare(t, name, got)
            same, n = screen(t, name, got) if not got["wram"][VIEW] else (0, 0)
            count["pixels", True], count["pixels", False] = same, n - same
            total += count
            wrong = {k: v for (k, ok), v in count.items() if not ok and v}
            if wrong:
                print("%s %d,%d: %s" % ((name,) + at + (", ".join("%d %s differ" % (v, k) for k, v in wrong.items()),)))
    m.close()
    print("%d places compared" % (len(PLACES) + len(SEA_PLACES) - away))
    for kind in ("tiles", "colours", "squares", "pixels"):
        print("%-10s %8d agree, %d do not" % (kind, total[kind, True], total[kind, False]))
    return int(bool(away) or any(v for (_k, ok), v in total.items() if not ok))


if __name__ == "__main__":
    sys.exit(main())
