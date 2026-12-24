"""Edits of the files of the map logic that must be refused with a message, and some that must build."""
import os
import re
import shutil
import tempfile

import lgcode as L
import lgfiles as F

MAP = "maps/22.txt"


def change(pattern, new, name=MAP):
    def edit(top):
        path = os.path.join(top, name)
        with open(path, encoding="utf-8") as f:
            text, n = re.subn(pattern, new, f.read(), count=1, flags=re.M)
        if not n:
            raise SystemExit("the test does not find %s in %s" % (pattern, name))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return edit


def behind(text):
    return change(r"\Z", "\nmore:\n" + text)


CASES = [
    ("a new program", behind("    wait 10\n    goto_if_facing up, more\n    thread arg1 $02, more\n    get_edge $A0, $E0, top\n    return\n"), None),
    ("a map without programs", lambda top: os.remove(os.path.join(top, "maps", "22.txt")), None),
    ("a map that had none", lambda top: shutil.copy(os.path.join(top, "maps", "22.txt"), os.path.join(top, "maps", "02.txt")), None),
    ("unknown command", behind("    waitt 10\n"), "waitt is no command"),
    ("too few values", behind("    set\n"), "set takes 1 values"),
    ("value too large", behind("    wait 256\n"), "0 to \\$FF|0 to 255"),
    ("a jump without a target", behind("    goto nowhere\n"), "no label nowhere"),
    ("a label twice", behind("    end\nmore:\n    end\n"), "more is there twice"),
    ("a label at the end", behind(""), "nothing stands behind"),
    ("a table without a target", change(r"^    ready  \w+", "    ready  nowhere"), "no label nowhere"),
    ("a number twice in a table", change(r"^    ready  (\w+)", r"    ready  \1\n    $00  \1"), "twice"),
    ("an unknown table", change(r"^table events", "table event"), "no table event"),
    ("a list as a program", change(r"^    ready  \w+", "    ready  list_80"), "list of areas"),
    ("a program as a list", change(r"^    \$80  list_80", "    $80  ready"), "no line `areas`"),
    ("a list with a place", change(r"^    areas .*", "    areas $20"), "\\$60 to \\$7F"),
    ("four arguments", behind("    thread $01 $02 $03 $04, more\n"), "three arguments"),
    ("an area that is none", behind("    area $60, $61\n"), "area goes from \\$E0"),
    ("a file with a wrong name", lambda top: shutil.copy(os.path.join(top, "maps", "22.txt"), os.path.join(top, "maps", "map.txt")), "called 00.txt"),
    ("a map too long", behind("    wait 1\n" * 17000), "more than 32768"),
    ("all together too long", behind("    wait 1\n" * 300), "too long for their place"),
]


def errors(rom):
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        base = os.path.join(tmp, "base")
        F.extract(base, rom)
        for name, edit, want in CASES:
            top = os.path.join(tmp, "copy")
            shutil.rmtree(top, ignore_errors=True)
            shutil.copytree(base, top)
            edit(top)
            try:
                F.build(top)
                got = None
            except L.LogicError as e:
                got = str(e)
            ok = got is None if want is None else got is not None and re.search(want, got) is not None
            bad += not ok
            print("%-6s %-28s %s" % ("ok" if ok else "WRONG", name, got or "built"))
    print("map logic self-test: %d case(s), %d failure(s)" % (len(CASES), bad))
    return int(bool(bad))
