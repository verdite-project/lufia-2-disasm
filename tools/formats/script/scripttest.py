"""Checks of the script codec beyond the round trip.

    python tools/formats/script/scripttest.py errors                 edits that must be refused, and some that must not; the rules at the edge of a bank
    python tools/formats/script/scripttest.py longer DIR             copies the asset tree to DIR; the first dialogue of the first scene grows, and a command is added
    python tools/formats/script/scripttest.py mod [--build-dir D]    that edit and one in the logic of map $05, built with --mod; without the emulator
    python tools/formats/script/scripttest.py play [--build-dir D]   builds that tree with --mod and plays both games: text and gold of the first scene, and the scenes behind it
    python tools/formats/script/scripttest.py edge [--build-dir D]   puts the edge of a bank into the middle of the first scene, at several places, and compares every picture

`edge`: maps that the run does not reach become empty, and a text that nobody reads in map $00 pushes map $04 so far that the edge falls where the
test wants it. The scene has to look as in the original in every frame. The asset tree itself is never changed.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import evfiles as F             # noqa: E402
import evlang as L              # noqa: E402
import evrom as R               # noqa: E402
from snesdis import profile     # noqa: E402

ROOT = profile.current().root
SCENE = "maps/04.txt"
FIRST = r'^(story_01:\n(?:    [^"\n]*\n)*?    ".*"\n)    wait\n'        # up to the first text of the scene in the shop
GOLD, REWARD = "7E0A8A", 500
UNREACHED = range(0x60, 0x90)


def change(name, pattern, new, count=1):
    def edit(tree):
        path = os.path.join(tree, *name.split("/"))
        with open(path, encoding="utf-8") as f:
            s, n = re.subn(pattern, lambda m: m.expand(new), f.read(), count=count, flags=re.M)
        if not n:
            raise SystemExit("%s: nothing fits %s" % (name, pattern))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    return edit


def noise(count):
    """Text lines that hardly pack."""
    out, x = [], 1
    for _ in range(count):
        line = ""
        for _ in range(24):
            x = x * 1103515245 + 12345 & 0x7FFFFFFF
            line += "bcdfghjkmnpqrstvwxzBCDFGHJKLMNPQRSTVWXZ23456789"[(x >> 12) % 47]
        out.append('    "%s"\n' % line)
    return "".join(out)


def add(text):
    return change("maps/00.txt", r"\nsection enter\n", "\nunused:\n" + text + "\nsection enter\n")


def edits():
    """[(name, edit, what the message must hold or None when it has to build)]"""
    enter = r"^enter:\n"
    return [
        ("a longer text and a command", change(SCENE, FIRST, r'\1    "more"\n    wait\n    give_gold 7\n'), None),
        ("a new script behind the others", add("    maxim\n" + '    "abc"\n' + "    wait\n    end\n"), None),
        ("a jump in an enter script", change("maps/00.txt", enter, "enter:\n    goto on\non:\n"), None),
        ("unknown command", change(SCENE, r"^    fade_in .*", "    fade_inn 3"), "fade_inn"),
        ("too few values", change(SCENE, r"^    fade_in .*", "    fade_in"), "fade_in"),
        ("value too large", change(SCENE, r"^    fade_in .*", "    fade_in 256"), "0 to 255"),
        ("a letter the font does not have", change(SCENE, FIRST, "\\1    \"\u20ac\"\n    wait\n"), "letter"),
        ("a jump without a target", change("maps/00.txt", enter, "enter:\n    goto nowhere\n"), "no label nowhere"),
        ("a table without a target", change(SCENE, r"^    \$01  story_01", "    $01  story_99"), "no label story_99"),
        ("a number twice in a table", change(SCENE, r"^    \$02  story_02", "    $01  story_02"), "twice"),
        ("a label twice", change(SCENE, r"^story_02:", "story_01:"), "story_01"),
        ("an enter script that waits", change("maps/00.txt", enter, "enter:\n    wait_song 3\n"), "waits"),
        ("an enter script with a text", change("maps/00.txt", enter, 'enter:\n    maxim\n    "abc"\n    wait\n'), "text"),
        ("one map too long", add("    maxim\n" + noise(1700) + "    wait\n    end\n"), "more than 32768"),
        ("all maps together too long", add("    maxim\n" + noise(120) + "    wait\n    end\n"), "there is no place|bytes more than"),
        ("a name with a wrong letter", change("names.txt", r"^\$04 .*", "$04  a\u20acb"), "no letter"),
        ("a word missing in the dictionary", change("dictionary.txt", r'\A".*"\n', ""), "640"),
        ("a line missing in travellers.txt", change("travellers.txt", r"^none\n", ""), "63 lines"),
    ]


def try_edit(i):
    """-> the message of the codec for edit i on a copy of the asset tree, None when it builds."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "script")
        shutil.copytree(F.assets_dir(), copy)
        edits()[i][1](copy)
        try:
            F.build(copy)
            return None
        except L.ScriptError as e:
            return str(e).replace(copy, "")


def errors():
    if not os.path.isdir(F.assets_dir()):
        F.extract(F.assets_dir(), profile.current().read_rom())
    bad, cases = 0, edits()
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        results = list(pool.map(try_edit, range(len(cases))))
    for (name, _edit, want), got in zip(cases, results):
        ok = got is None if want is None else got is not None and re.search(want, got) is not None
        bad += not ok
        print("%-6s %-38s %s" % ("ok" if ok else "WRONG", name, (got or "built").encode("ascii", "backslashreplace").decode()))
    edge = R.BANK
    blocks = [
        ("a block over the edge", (bytes(100), [(20, 60)], []), edge - 50, edge - 50),
        ("a header over the edge", (bytes(100), [], []), edge - 13, edge),
        ("a jump back over the edge", (bytes(100), [(60, 20)], []), edge - 50, edge - 20),
        ("a step back over the edge", (bytes(100), [], [49]), edge - 50, edge - 49),
        ("a header just in front of the edge", (bytes(100), [], []), edge - 14, edge - 14),
    ]
    for name, block, at, want in blocks:
        got = R.place(0, at, block, 3 * edge)
        bad += got != want
        print("%-6s %-38s offset $%05X -> $%05X" % ("ok" if got == want else "WRONG", name, at, got))
    print("script codec self-test: %d case(s), %d failure(s)" % (len(cases) + len(blocks), bad))
    return int(bool(bad))


def copy_tree(to):
    source = os.path.dirname(F.assets_dir())
    if not os.path.isdir(source):
        raise SystemExit("there is no asset tree: build once")
    if os.path.exists(to):
        if not os.path.isdir(os.path.join(to, "script")):
            raise SystemExit("%s exists and is no asset tree" % to)
        shutil.rmtree(to)
    shutil.copytree(source, to)


def longer(to):
    copy_tree(to)
    change(SCENE, FIRST, '\\1    "This is a second line,"\n    "and a third one, which"\n    "the game never had."\n    wait\n    give_gold %d\n'
           '    say_by $10\n    "%d gold for {hero}!"\n    wait\n' % (REWARD, REWARD))(os.path.join(to, "script"))


def tool(log, *cmd):
    with open(log, "w", encoding="utf-8") as f:
        if subprocess.run([sys.executable, *cmd], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode:
            raise SystemExit("failed: %s; see %s" % (" ".join(cmd), log))


def mod(build):
    """Do scripts and map logic that have grown or changed still go through the whole build?"""
    tree = build + "-edited"
    longer(tree)
    logic = os.path.join(tree, "logic", "maps", "05.txt")
    with open(logic, encoding="utf-8") as f:
        text, n = re.subn(r"^( +wait) 8\b", r"\1 9", f.read(), count=1, flags=re.M)
    if not n:
        raise SystemExit("logic/maps/05.txt has no `wait 8`")
    with open(logic, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    tool(build + "-edited.log", "tools/build.py", "--build-dir", build, "--mod", "--assets", tree)
    with open(os.path.join(build, "lufia2.sfc"), "rb") as f:
        new = f.read()
    old = profile.current().read_rom()
    ok = len(new) == len(old) and new != old
    print("mod: %s" % ("a changed ROM was built from the edited script and logic" if ok else "WRONG: the ROM is the original or has another size"))
    return int(not ok)


def rows(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        head = f.readline().lstrip("#").split()
        return [dict(zip(head, line.split("\t" if "\t" in line else None))) for line in f.read().splitlines()]


def run(rom, inputs, out):
    tool(out + ".log", "tools/emu/run.py", "--rom", rom, "--inputs", inputs, "--out", out, "--watch", GOLD + ":3,7E05AC:1", "--quiet", "--shot-every", "20")


def play(build):
    os.makedirs(build, exist_ok=True)
    inputs = os.path.join(build, "long.inp")
    with open(os.path.join(ROOT, "inputs", "start.inp"), encoding="utf-8") as f:
        text = f.read()
    with open(inputs, "w", encoding="utf-8", newline="\n") as f:
        f.write(re.sub(r"^mash A \d+", "mash A 2400", text, flags=re.M))
    tree = os.path.join(build, "assets-changed")
    longer(tree)
    tool(os.path.join(build, "build.log"), "tools/build.py", "--build-dir", build, "--mod", "--assets", tree)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda a: run(a[0], inputs, os.path.join(build, a[1])), ((os.path.join(build, "lufia2.sfc"), "changed"), (profile.current().rom_path, "original"))))
    gold = {}
    for name in ("original", "changed"):
        last, steps = 0, []
        for r in rows(os.path.join(build, name), "watch.tsv"):
            v = int(r[GOLD], 16)
            if v != last:
                steps.append((int(r["frame"]), v - last))
                last = v
        gold[name] = steps
        print("%-8s  gold: %s" % (name, ", ".join("%+d in frame %d" % (v, f) for f, v in steps)))
    ok = [v for _f, v in gold["changed"]] == [REWARD] + [v for _f, v in gold["original"]] and len(gold["original"]) > 0
    print("play: %s; pictures: %s" % ("the added command ran, and the scene behind it went on to its end" if ok else "WRONG", os.path.join(build, "changed", "shots")))
    return int(not ok)


def edge(build):
    image = R.Image(profile.current().read_rom())
    start, lines = image.bases[4], image.map(4).lines
    put = next(line for line in lines if line.kind == "command" and L.COMMANDS[line.number].name == "put")
    texts = [i for i, line in enumerate(lines) if line.kind == "text"]
    places = (("in the values of a command", put.at + 1), ("in the first text", (lines[texts[0]].at + lines[texts[0] + 1].at) // 2),
              ("behind the first text", lines[texts[0] + 1].at), ("in the fourth text", lines[texts[3]].at + 3), ("without a change", None))
    os.makedirs(build, exist_ok=True)
    inputs = os.path.join(ROOT, "inputs", "start.inp")

    def one(n):
        name, at = places[n]
        out = os.path.join(build, "run%d" % n)
        if at is None:
            run(profile.current().rom_path, inputs, out)
            return out, None
        top = os.path.join(build, "edge%d" % n)
        tree = os.path.join(top, "edited-assets")       # <build-dir>/assets is where the build writes
        copy_tree(tree)
        for m in UNREACHED:
            F.write(os.path.join(tree, "script", "maps", "%02X.txt" % m), "section enter\nenter:\n    end\n")
        add("    end\n")(os.path.join(tree, "script"))
        first = F.build(os.path.join(tree, "script"))[0]["maps_87"]
        fill = R.BANK - (at - start) - R.join(first, R.RECORDS + R.RECORD * 4)          # the block of map $04 moves by so much, and `end` is one byte
        change("maps/00.txt", r"^unused:\n", "unused:\n" + "    end\n" * fill)(os.path.join(tree, "script"))
        tool(os.path.join(build, "build%d.log" % n), "tools/build.py", "--build-dir", top, "--mod", "--assets", tree)
        rom = os.path.join(top, "lufia2.sfc")
        with open(rom, "rb") as f:
            base = R.join(f.read(), R.START + R.RECORDS + R.RECORD * 4)
        run(rom, inputs, out)
        return out, base
    with ThreadPoolExecutor(5) as pool:
        done = list(pool.map(one, range(len(places))))
    want = [r["video"] for r in rows(done[-1][0], "frames.tsv")]
    bad = 0
    for (name, at), (out, base) in zip(places[:-1], done):
        got = [r["video"] for r in rows(out, "frames.tsv")]
        first = next((i + 1 for i, (a, b) in enumerate(zip(got, want)) if a != b), None)
        ok = base + at - start == R.BANK and first is None and len(got) == len(want)
        bad += not ok
        print("%-6s edge %-28s map $04 at offset $%05X: %s" % ("ok" if ok else "WRONG", name, base, "all %d pictures as in the original" % len(got) if first is None
                                                             else "other picture from frame %d on" % first))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("errors", "longer", "mod", "play", "edge"))
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--build-dir", default="build/script-edit")
    a = ap.parse_args()
    if a.command == "errors":
        return errors()
    if a.command == "mod":
        return mod(a.build_dir)
    if a.command == "play":
        return play(a.build_dir)
    if a.command == "edge":
        return edge(a.build_dir)
    if not a.dir:
        ap.error("longer needs a directory")
    longer(a.dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
