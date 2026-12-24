"""Checks of the sound codec beyond the round trip.

    python tools/formats/sound/selftest.py errors            edits that must be refused, and some that must not
    python tools/formats/sound/selftest.py longer DIR        copies the asset tree to DIR and makes a song longer
    python tools/formats/sound/selftest.py play [--build-dir build/sound-edit]      builds that tree with --mod and plays it

`longer`: song 13, the first one that a run hears, gets a pattern of 64 notes in front of its track 0. All songs behind it
move. `play` lets both games run the input script power_on: voice 0 has to play the new notes in the original's pitches
for them, and the songs that come later, 43 and 2, have to sound as before. The asset tree itself is never changed.
"""
import argparse
import contextlib
import io
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                          # noqa: E402
import soundbuild as B                  # noqa: E402
import soundmanifest as M               # noqa: E402
from snesdis import profile             # noqa: E402
from soundevents import SoundError      # noqa: E402

ROOT = profile.current().root
LONGER = "songs/13.txt"
STEPS = ("c4", "e4", "g4", "c5", "g4", "e4", "c4", "g3")
HALF_TONES = (0, 4, 7, 12, 7, 4, 0, -5)
MANY = (1, 3, 5, 7, 8, 9, 11, 13, 17, 18, 20, 21, 23, 31, 32, 33, 41, 43, 44, 46, 55, 57)      # songs with room in sound memory for many notes more
LATER = (43, 2)                         # songs that the run plays behind it
WITHIN = 0.01                           # of the pitch: the tables of the driver have whole numbers


def change(name, pattern, new, count=1):
    """An edit of a text file: the first match of the pattern is replaced."""
    def edit(tree):
        path = os.path.join(tree, *name.split("/"))
        with open(path, encoding="utf-8") as f:
            s, n = re.subn(pattern, lambda m: m.expand(new), f.read(), count=count, flags=re.M)
        if not n:
            raise AssertionError("%s: nothing matches %s" % (name, pattern))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    return edit


def new_pattern(events, song=LONGER):
    """An edit that puts a pattern with these events in front of track 0."""
    def edit(tree):
        change(song, r"^track 0( drums)?:", r"track 0:\n    pnew")(tree)
        change(song, r"\Z", "\npnew:\n    " + events + "\n")(tree)
    return edit


def phrase():
    """64 notes, no two alike, so that packing cannot make them short."""
    notes = ["%s:8,%d,%d" % (STEPS[i % 8], 6 + i % 2, 127 - i) for i in range(64)]
    return "\n    ".join(["pan=64 volume=127 instrument=s0"] + [" ".join(notes[i:i + 8]) for i in range(0, 64, 8)])


def longer(out):
    if os.path.exists(out):
        raise SystemExit("selftest: %s is there already" % out)
    assets = os.path.dirname(M.assets_dir())
    if not os.path.isdir(M.assets_dir()):
        B.extract(profile.current().read_rom(), M.assets_dir())
    shutil.copytree(assets, out)
    new_pattern(phrase())(os.path.join(out, "sound"))


# ---------------------------------------------------------------------------------- in the emulator
def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def parts(rom, out):
    """{song: the key-ons while it plays [(voice, slot, pitch, volumes)]} of a run."""
    log = run("tools/formats/sound/portlog.py", rom, "inputs/power_on.inp", "--notes", "--out", out)
    found, now = {}, None
    for line in log.splitlines():
        song = re.search(r"Sound_PlaySong (\d+)", line)
        note = re.search(r"voice (\d)  slot (\d+)  pitch \$(\w+)  volume (.*)", line)
        if song:
            now = found.setdefault(int(song[1]), [])
        elif note and now is not None:
            now.append((int(note[1]), int(note[2]), int(note[3], 16), note[4]))
    return found


def play(build):
    tree = os.path.join(ROOT, build, "tree")
    shutil.rmtree(tree, ignore_errors=True)
    longer(tree)
    log = run("tools/build.py", "--build-dir", build, "--mod", "--assets", tree)
    print("\n".join(x for x in log.splitlines() if x.startswith("MOD BUILD")))
    before = parts("baserom.sfc", os.path.join(build, "emu-a"))
    after = parts(os.path.join(build, profile.current().name + ".sfc"), os.path.join(build, "emu-b"))
    old, new = [[n for n in p[13] if n[0] == 0] for p in (before, after)]
    for title, notes in (("original", old), ("changed ", new)):
        print("%s: song 13, voice 0: %s" % (title, " ".join("$%04X" % n[2] for n in notes[:9]) or "no key-on"))
    base = new[0][2] if new else 0
    heard = 0
    while heard < min(64, len(new)) and new[heard][1] == 0x20 and abs(new[heard][2] / (base * 2 ** (HALF_TONES[heard % 8] / 12)) - 1) < WITHIN:
        heard += 1
    print("the new notes: %d heard, one after the other in the right pitch" % heard)
    good = heard >= 16 and [n[2] for n in old[:16]] != [n[2] for n in new[:16]]
    for song in LATER:
        # effects take voice 7, at places that depend on the time: compare each voice for itself, without that one
        count = same = 0
        for v in range(7):
            a, b = [[n for n in p.get(song, []) if n[0] == v] for p in (before, after)]
            count += min(len(a), len(b))
            same += next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        print("song %d: voices 0-6 play %d notes in both games, %d of them as before" % (song, count, same))
        good = good and same == count >= 20
    print("PROVED" if good else "NOT PROVED")
    return int(not good)


# ---------------------------------------------------------------------------------- refused edits
def sound(n, values):
    def edit(tree):
        with wave.open(os.path.join(tree, "samples", "%02d.wav" % n), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(32000)
            w.writeframes(struct.pack("<%dh" % len(values), *values))
    return edit


def both(*edits):
    def edit(tree):
        for e in edits:
            e(tree)
    return edit


def noise(count):
    """Events that hardly pack."""
    out, x = [], 1
    for _ in range(count):
        x = x * 1103515245 + 12345 & 0x7FFFFFFF
        out.append("%s%d:%d,%d,%d" % (STEPS[x >> 8 & 7][0], 2 + (x >> 12 & 3), 1 + (x >> 14 & 127), 1 + (x >> 20 & 127), x >> 24 & 127))
    return " ".join(out)


def archive_with(tree):
    """Lays out the archive of packed blocks with the songs of this tree, as the build does it."""
    sys.path.append(os.path.join(os.path.dirname(HERE), "packed"))
    import packedtree
    archive = packing.Archive(profile.current().read_rom())
    blocks = [archive.block(i) for i in range(packing.BLOCKS)]
    songs = B.read_songs(tree)
    blocks[:len(songs)] = songs
    try:
        packedtree.Layout(archive, blocks).image()
    except packedtree.TreeError as e:
        raise packing.PackError(str(e)) from None


def errors():
    tree = M.assets_dir()
    rom = profile.current().read_rom()
    if not os.path.isdir(tree):
        B.extract(rom, tree)
    with wave.open(os.path.join(tree, "samples", "14.wav")) as w:
        size = w.getnframes()
    sine = [int(9000 * math.sin(i / 9)) for i in range(size)]
    drop_left_over = change("effects.txt", r"^left_over.*\n", "", 0)
    cases = [
        ("a changed note", new_pattern("c5:12,10,100"), None),
        ("a comment", change(LONGER, r"^track 0", "// text\ntrack 0"), None),
        ("a comment in the program", change("program/main.s", r"\A", "; text\n"), None),
        ("a sample of other values", sound(14, sine), None),
        ("a longer effect in place of bytes nobody reads", both(drop_left_over, change("effects.txt", r"^(effect 5\nvoice \d:)", r"\1 c4:9,8,90")), None),
        ("songs that make the archive longer", both(*[new_pattern(noise(22), "songs/%02d.txt" % i) for i in (30, 31, 32)]), None),
        ("a longer sample when another one is shorter", both(sound(14, sine + sine), sound(30, sine * 4)), None),
        ("unknown event", new_pattern("tempoo=4"), "is no event"),
        ("value too large", new_pattern("volume=337"), "is not between"),
        ("note out of range", new_pattern("c12:4,4,4"), "is no note"),
        ("short form of a high note", new_pattern("g9:4,4,4 g9"), "too high for the short form"),
        ("events behind the end", new_pattern("end c4"), "something behind"),
        ("unknown pattern", change(LONGER, r"^track 0( drums)?:", "track 0: p999"), "want names of patterns"),
        ("pattern twice", change(LONGER, r"^p2:", "p1:"), "a second pattern p1"),
        ("track twice", change(LONGER, r"^track 1( drums)?:", "track 0:"), "each once"),
        ("unknown sample", change(LONGER, r"^samples \d+", "samples 99"), "there is no sample 99"),
        ("song too long for sound memory", new_pattern(noise(1300)), "more than sound memory has for one"),
        ("samples that run into the echo buffer", change("songs/25.txt", r"^samples.*", "samples " + "30 " * 6), "echo buffer"),
        ("songs too long for the archive", both(*[new_pattern(noise(600), "songs/%02d.txt" % i) for i in MANY]), "more than their place in the ROM has"),
        ("sample longer than the room in the ROM", sound(14, sine + [0] * 16), "more than their place in the ROM"),
        ("loop behind the end", change("samples/14.blocks", r"^loop \d+", "loop 999"), "the sample has"),
        ("effect missing", change("effects.txt", r"^effect 142", "effect 141"), "each once"),
        ("effect longer than the room", change("effects.txt", r"^(effect 5\nvoice \d:)", r"\1 " + "c4:9,8,90 " * 4), "behind the start of the song"),
        ("program longer than the room", change("program/main.s", r"^(Driver_Start:)", r"\1\n        nop\n"), "more than their place in the ROM"),
        ("mistake in the program", change("program/main.s", r"^        clrp", "        clrx"), "sound CPU"),
        ("file that nobody reads", lambda t: shutil.copy(os.path.join(t, "songs", "01.txt"), os.path.join(t, "songs", "63.txt")), "only the numbers"),
    ]
    bad = 0
    names = M.names()
    for name, edit, want in cases:
        with tempfile.TemporaryDirectory() as tmp:
            copy = os.path.join(tmp, "sound")
            shutil.copytree(tree, copy)
            edit(copy)
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    B.build(rom, copy, names)
                    if name.startswith("songs "):
                        archive_with(copy)
                got = None
            except (SoundError, packing.PackError) as e:
                got = str(e).replace(copy, "")
        ok = got is None if want is None else got is not None and re.search(want, got) is not None
        bad += not ok
        print("%-6s %-46s %s" % ("ok" if ok else "WRONG", name, got or "built"))
    print("sound codec self-test: %d case(s), %d failure(s)" % (len(cases), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("errors", "longer", "play"))
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--build-dir", default="build/sound-edit")
    a = ap.parse_args()
    if a.command == "errors":
        return errors()
    if a.command == "play":
        return play(a.build_dir)
    if not a.dir:
        ap.error("longer needs a directory")
    longer(a.dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
