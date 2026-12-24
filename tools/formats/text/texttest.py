"""Changed texts in the running game (docs/formats/text.md).

    python tools/formats/text/texttest.py play [--build-dir build/text-edit]

Gives an item another name, makes its description longer, changes a word of the main menu, builds the ROM, loads a saved game with that item and opens
its description. The cell where the game writes the description out (7F:F000) and the pictures tell whether it worked; the original runs beside it.
Needs an asset tree (build once) and the emulator (tools/emu/setup.py).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import texttree as D                                    # noqa: E402
from snesdis import profile                             # noqa: E402

ROOT = profile.current().root
ITEM = 4                                                # the fourth line of the bag in the example game
NAME = "Lemonade"
ADDED = "{line}This line is new,{line}and this one."
INPUTS = "wait 620\npress Start 4 190\npress A 4 120\npress A 4 200\npress X 4 80\npress A 4 80\npress A 4 60\n" + "press Down 4 30\n" * 3 + "press X 4 90\n"
FRAMES = sum(int(n) for line in INPUTS.splitlines() for n in line.split() if n.isdigit())
EXPANDED = 0x1F000                                      # 7F:F000 in a dump of work RAM


def tool(log, *cmd):
    with open(log, "w", encoding="utf-8") as f:
        if subprocess.run([sys.executable, *cmd], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode:
            raise SystemExit("failed: %s; see %s" % (" ".join(cmd), log))


def change(path, pattern, new):
    with open(path, encoding="utf-8") as f:
        text, n = re.subn(pattern, new, f.read(), count=1, flags=re.M)
    if n != 1:
        raise SystemExit("%s has no line %s" % (path, pattern))
    D.write(path, text)


def expanded(folder):
    with open(os.path.join(folder, "wram_f%06d.bin" % (FRAMES - 10)), "rb") as f:
        text = f.read()[EXPANDED:EXPANDED + 0x200]
    return text[:text.index(0)].decode("ascii", "replace").replace("\n", "{line}")


def play(build):
    os.makedirs(build, exist_ok=True)
    tree, inputs, save = (os.path.join(build, n) for n in ("assets-changed", "item.inp", "example.srm"))
    if os.path.exists(tree):
        if not os.path.isdir(os.path.join(tree, "text")):
            raise SystemExit("%s exists and is no asset tree" % tree)
        shutil.rmtree(tree)
    shutil.copytree(os.path.dirname(D.assets_dir()), tree)
    change(os.path.join(tree, "text", "items.txt"), r'^%d: ".*"$' % ITEM, '%d: "%s"' % (ITEM, NAME))
    change(os.path.join(tree, "text", "descriptions.txt"), r'^((?:\d+ )*%d(?: \d+)*: ".*)"$' % ITEM, r'\1%s"' % ADDED)
    change(os.path.join(tree, "text", "menu_main.txt"), r'\}EQUIP"', '}GEAR"')
    D.write(inputs, INPUTS)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda a: tool(*a), (
            (os.path.join(build, "build.log"), "tools/build.py", "--build-dir", build, "--mod", "--assets", tree),
            (os.path.join(build, "example.log"), "tools/game/saveslot.py", "example", save))))
        list(pool.map(lambda a: tool(os.path.join(build, a[1] + ".log"), "tools/emu/run.py", "--rom", a[0], "--sram", save, "--inputs", inputs, "--out", os.path.join(build, a[1]),
                                     "--quiet", "--shot-every", "30", "--dump-wram-at", str(FRAMES - 10)),
                      ((os.path.join(build, "lufia2.sfc"), "changed"), (profile.current().rom_path, "original"))))
    old, new = (expanded(os.path.join(build, n)) for n in ("original", "changed"))
    ok = old and new == old + ADDED
    print("play: the description has %d letters, %d in the original: %s; pictures: %s" % (len(new), len(old), "as it was changed" if ok else "WRONG", os.path.join(build, "changed", "shots")))
    return int(not ok)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("play",))
    ap.add_argument("--build-dir", default="build/text-edit")
    return play(ap.parse_args().build_dir)


if __name__ == "__main__":
    sys.exit(main())
