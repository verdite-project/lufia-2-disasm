"""The animations of the fights as text (docs/formats/animations.md).

    python tools/formats/animations/cli.py extract  [--assets assets/animations]
    python tools/formats/animations/cli.py build    [--assets assets/animations] [--build-dir build/animations]
    python tools/formats/animations/cli.py verify   [--build-dir build/animations]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/animations/cli.py handlers                                    how far the code of every command reads, against commands.txt
    python tools/formats/animations/cli.py docs     [--check]      writes the list of the commands into docs/formats/animations.md
    python tools/formats/animations/cli.py errors   [--build-dir build/animations]     wrong files must give their messages

`build` extracts a missing or empty tree first and never changes one that is there.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import anlang as L                      # noqa: E402
from actortext import TextError, write  # noqa: E402
from hooks import SPLIT                 # noqa: E402
from snesdis import profile             # noqa: E402

ROOT = profile.current().root
PAGE = os.path.join(ROOT, "docs", "formats", "animations.md")
HOW = {"on": "", "wait": "waits", "end": "the end"}
KINDS = {"to": "place", "h": "n", "d": "w", "sw": "s", "heroes": "place " * (L.HEROES - 1) + "place"}


def text_file(folder):
    return os.path.join(folder, "animations.txt")


def fresh(rom, build_dir, name):
    folder = os.path.join(build_dir, name, "animations")
    shutil.rmtree(folder, ignore_errors=True)
    write(text_file(folder), L.to_text(L.original(rom)))
    return folder


def verify(rom, build_dir):
    data = L.original(rom)
    same = L.from_text(text_file(fresh(rom, build_dir, "verify"))) == data
    seen = L.reached(data)
    more, single = L.swept(data, seen)
    print("animations: %d commands, %d more that nothing starts, %d bytes that are none, %d addresses, %d bytes: %s" % (
        len(seen), len(more), len(single), len(L.pointers(data)), len(data), "all as in the ROM" if same else "DIFFERENT"))
    return int(not same)


def table(rom):
    used = {}
    for c, _args, _q in L.reached(L.original(rom)).values():
        used[c.byte] = used.get(c.byte, 0) + 1
    out = ["| Byte | Command | Used | | What it does |", "|---|---|---|---|---|"]
    for c in L.COMMANDS.values():
        out.append("| %02X | `%s` | %d | %s | %s |" % (c.byte, " ".join([c.name] + [KINDS.get(a, a) for a in c.args]), used.get(c.byte, 0), HOW[c.how], c.text))
    return out


def docs(rom, check):
    begin, end = "<!-- begin: cli.py docs -->", "<!-- end -->"
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    a, b = text.index(begin) + len(begin), text.index(end)
    new = text[:a] + "\n" + "\n".join(table(rom)) + "\n" + text[b:]
    if check:
        print("docs/formats/animations.md: %s" % ("as commands.txt and the ROM say" if new == text else "OLD: run python tools/formats/animations/cli.py docs"))
        return int(new != text)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0


# what is replaced, by what, a part of the message
FAULTS = (
    ("\nanimation 5\n", "\nanimation 4\n", "is there twice"),
    ("\nanimation 5\n", "\nanimation 256\n", "is not between 0 and 255"),
    ("\ndigit 10\n", "\ndigit 25\n", "is not between 0 and 24"),
    ("\n  wait\n", "\n  wait 3\n", "has 0 arguments, not 1"),
    ("\n  wait\n", "\n  wiat\n", "unknown command 'wiat'"),
    ("\n  sound ", "\n  sound 99", "is not between 0 and 255"),
    ("\n  add_light ", "\n  add_light x", "is no number"),
    ("\n  call at_", "\n  call nowhere_", "there is no place"),
    ("\nat_", "\n5at_", "is no name for a place"),
    ("\n  end\n", "\n  bytes $24\n  end\n", "where no command is"),
    (None, "\n  wait\n", "does not end"),
)


def errors(rom, build_dir):
    path, bad = text_file(fresh(rom, build_dir, "errors")), 0
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for old, new, want in FAULTS:
        if old is not None and old not in text:
            print("animations: the file has no %r to spoil" % old)
            bad += 1
            continue
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + new if old is None else text.replace(old, new, 1))
        try:
            L.from_text(path)
            said = "nothing"
        except TextError as e:
            said = str(e)
        if want not in said:
            print("animations: %r for %r: want %r, got: %s" % (new, old, want, said))
            bad += 1
    print("animations: %d wrong files, %d without the right message" % (len(FAULTS), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "handlers", "docs", "errors"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get(profile.current().var("ASSETS")) or os.path.join(ROOT, "assets"), "animations"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "animations"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rom = profile.current().read_rom()
    try:
        if a.command == "verify":
            return verify(rom, a.build_dir)
        if a.command == "docs":
            return docs(rom, a.check)
        if a.command == "errors":
            return errors(rom, a.build_dir)
        if a.command == "handlers":
            import anhandlers
            return anhandlers.main(rom)
        if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
            write(text_file(a.assets), L.to_text(L.original(rom)))
        if a.command == "build":
            out = os.path.join(a.build_dir, "assets", "animations")
            os.makedirs(out, exist_ok=True)
            data = L.from_text(text_file(a.assets))
            for name, part in (("table", data[:SPLIT]), ("scripts", data[SPLIT:])):
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(part)
    except TextError as e:
        raise SystemExit("error: %s" % e) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
