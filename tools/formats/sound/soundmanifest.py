"""db/assets/sound.txt: which ranges of the ROM the sound codec builds."""
import os
import re

import packing
import soundlayout as L
from snesdis import profile
from snesdis.c816 import canon, fa

PATH = os.path.join(profile.current().root, "db", "assets", "sound.txt")
LABELS = {"driver": "Sound_DriverBlocks", "sample_table": "Sound_SampleTable", "song_table": "Song_Directory"}


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "sound")


def windows(rom):
    """[(name of the built file, image offset, end)] of everything the codec can build."""
    return [("driver", L.offset(L.DRIVER), L.offset(L.DRIVER_END))] + L.sample_windows(rom) + L.song_windows(packing.Archive(rom))


def names():
    """Names of the files that the manifest wants."""
    with open(PATH, encoding="utf-8") as f:
        return re.findall(r"/assets/sound/(\w+)\.bin", f.read())


def label(name):
    if name in LABELS:
        return LABELS[name]
    kind, no = name.split("_")
    return kind.capitalize() + "_" + no[:2] + ("Rest" if no[2:] == "b" else "")


def write(rom):
    lines = ["# db/assets/sound.txt -- the sound, rebuilt by tools/formats/sound/cli.py from assets/sound/.",
             "# Written by `python tools/formats/sound/cli.py manifest`. What the ranges are: docs/formats/sound.md.",
             "# A sample or song in two parts, a and b, lies over a bank edge.",
             "!build {python} tools/formats/sound/cli.py build --build-dir {build}", ""]
    for name, a, b in windows(rom):
        lines.append("%s  +$%X  {build}/assets/sound/%s.bin  label=%s" % (fa(canon(a)), b - a, name, label(name)))
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def units(rom):
    """The `unit` lines that keep the two parts together."""
    w = {n: (a, b) for n, a, b in windows(rom)}
    return ["unit %s-%s" % (fa(canon(a)), fa(canon(w[n[:-1] + "b"][1]))) for n, (a, _b) in w.items() if n[-1] == "a" and n[-2].isdigit()]
