#!/usr/bin/env python3
"""Starts the game in every room, on the original and on a moved ROM, and says where the two do not play alike.

    python tools/game/saveslot.py example build/example.srm            once: a saved game
    python tools/game/rooms.py build/x-lab [ROOM ...] [--jobs 3] [--inputs inputs/room.inp]

ROOM is a number or a range in hexadecimal (05, 10-1F); without one all 242. For each room the saved game gets another number of the room
(7E:05AC) and keeps its place in it. So in some rooms the party stands outside the map, and the game reads scripts from whatever lies there,
in the original too: such a difference says nothing about the moved ROM. It has to be told by a look at the picture (`tools/emu/run.py --sram build/emu/room-.../NN.srm --shot-every 100`).

    same      picture, commands to the sound CPU and its memory are equal in every frame
    timing    only the memory of the sound CPU at the end of a frame is another in some frames, and every value it read from its ports is the same
    DIFFERS   anything else, with the first frame of each channel

The exit code is 1 when a room differs."""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import saveslot  # noqa: E402

ROOT = saveslot.ROOT
ROOMS, ROOM = 0xF2, 0x05AC


def save_in(room, source, target):
    data = saveslot.read(source)
    plain = saveslot.reveal(data[:saveslot.SLOT])
    cells = saveslot.cells(plain)
    cells[ROOM] = room
    saveslot.pack(plain, cells)
    data[:saveslot.SLOT] = saveslot.hide(plain)
    with open(target, "wb") as f:
        f.write(data)


def compare(a, room, srm, channels):
    """{channel: first frame that differs}; None: the comparison itself failed"""
    done = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "emu", "compare.py"), "--a", a.rom, "--b", a.moved, "--inputs", a.inputs,
                           "--sram", srm, "--channels", channels, "--name", "%s-%02X" % (a.name, room)], capture_output=True, text=True, cwd=ROOT)
    if "RESULT" not in done.stdout:
        return None, done.stdout + done.stderr
    return {m[1]: m[2] for m in re.finditer(r"(?m)^ *(\w+) +FIRST DIFFERENCE (?:at frame|in block) (\d+)", done.stdout)}, ""


def play(a, room):
    srm = os.path.join(a.out, "%02X.srm" % room)
    save_in(room, a.save, srm)
    found, error = compare(a, room, srm, "video,apu,spc")
    if found and set(found) == {"spc"}:
        found, error = compare(a, room, srm, "video,apu,spc,spcio")
        if found is not None and set(found) <= {"spc"}:
            return room, "timing", "sound memory from frame %s" % found.get("spc", "-")
    if found is None:
        return room, "FAILED", error.strip()[-300:]
    return room, "DIFFERS" if found else "same", ", ".join("%s %s" % f for f in found.items())


def numbers(words):
    out = []
    for w in words:
        lo, _, hi = w.partition("-")
        out += range(int(lo, 16), int(hi or lo, 16) + 1)
    if [r for r in out if r >= ROOMS]:
        raise SystemExit("rooms are 00-%02X" % (ROOMS - 1))
    return out or list(range(ROOMS))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("moved", help="directory of the moved build")
    ap.add_argument("rooms", nargs="*", metavar="ROOM")
    ap.add_argument("--jobs", type=int, default=3, help="rooms at a time; each takes two processes")
    ap.add_argument("--inputs", default=os.path.join(ROOT, "inputs", "room.inp"))
    ap.add_argument("--save", default=os.path.join(ROOT, "build", "example.srm"))
    a = ap.parse_args(argv)
    if not os.path.exists(a.save):
        raise SystemExit("no saved game: python tools/game/saveslot.py example %s" % a.save)
    from snesdis import profile
    a.name = "room-" + os.path.basename(os.path.normpath(a.moved))
    a.rom, a.moved = os.path.join(ROOT, "baserom.sfc"), os.path.abspath(os.path.join(a.moved, profile.current().name + ".sfc"))
    a.out = os.path.join(ROOT, "build", "emu", a.name)
    os.makedirs(a.out, exist_ok=True)
    count = {}
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for room, verdict, more in pool.map(lambda r: play(a, r), numbers(a.rooms)):
            count[verdict] = count.get(verdict, 0) + 1
            if verdict != "same":
                print("%02X  %-8s %s" % (room, verdict, more), flush=True)
    print("rooms: " + ", ".join("%d %s" % (n, v) for v, n in sorted(count.items())))
    return 1 if set(count) - {"same", "timing"} else 0


if __name__ == "__main__":
    sys.exit(main())
