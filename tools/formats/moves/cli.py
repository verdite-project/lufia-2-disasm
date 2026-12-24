"""The programs of motions, effects and behaviours as text (docs/formats/moves.md).

    python tools/formats/moves/cli.py extract  [--assets assets/moves]
    python tools/formats/moves/cli.py build    [--assets assets/moves] [--build-dir build/moves]
    python tools/formats/moves/cli.py verify   [--build-dir build/moves]     both, in a fresh directory, and the comparison with the ROM
    python tools/formats/moves/cli.py docs     [--check]      writes the lists of commands into docs/formats/moves.md
    python tools/formats/moves/cli.py handlers                every path through the code of every command against commands.txt
    python tools/formats/moves/cli.py errors   [--build-dir build/moves]     wrong files must give their messages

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

import mvlang as L                      # noqa: E402
from actortext import TextError, write  # noqa: E402
from snesdis import profile             # noqa: E402

ROOT = profile.current().root
PAGE = os.path.join(ROOT, "docs", "formats", "moves.md")
TITLES = {"behaviour": "Behaviours", "motion": "Motions", "effect": "Effects"}
HOW = {"turn": "ends the turn", "on": "goes on", "stay": "stays until it is done", "end": "the end"}
KINDS = {"xy": "xy", "to": "place"}


def assets_dir():
    return os.path.join(os.environ.get("LUFIA2_ASSETS") or os.path.join(ROOT, "assets"), "moves")


def extract(rom, folder):
    for f in L.FILES:
        write(os.path.join(folder, f.name + ".txt"), L.to_text(f, f.data(rom)))


def build(folder):
    return {f.name: L.from_text(f, os.path.join(folder, f.name + ".txt")) for f in L.FILES}


def verify(rom, build_dir):
    folder = os.path.join(build_dir, "verify", "moves")
    shutil.rmtree(folder, ignore_errors=True)
    extract(rom, folder)
    out = build(folder)
    bad = [f.name for f in L.FILES if out[f.name] != f.data(rom)]
    seen = [L.walk(f, f.data(rom)) for f in L.FILES]
    print("moves: %d files, %d commands, %d bytes: %s" % (len(L.FILES), sum(map(len, seen)), sum(f.end - f.start for f in L.FILES), "DIFFERENT: " + ", ".join(bad) if bad else "all as in the ROM"))
    return int(bool(bad))


def tables(rom):
    out = []
    for f in L.FILES[::-1]:
        used = {}
        for c, _args in L.walk(f, f.data(rom)).values():
            used[c.byte] = used.get(c.byte, 0) + 1
        out += ["", "### " + TITLES[f.language], "", "| Byte | Command | Used | | What it does |", "|---|---|---|---|---|"]
        for c in f.commands.values():
            byte = "%02X-%02X" % (c.byte, c.byte | 15) if c.low else "%02X" % c.byte
            args = " ".join(KINDS.get(a, "n" if a == "low" else a) for a in c.args)
            out.append("| %s | `%s` | %d | %s | %s |" % (byte, (c.name + " " + args).strip(), used.get(c.byte, 0), HOW[c.how], c.text))
    return out


def docs(rom, check):
    begin, end = "<!-- begin: cli.py docs -->", "<!-- end -->"
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    a, b = text.index(begin) + len(begin), text.index(end)
    new = text[:a] + "\n" + "\n".join(tables(rom)[1:]) + "\n" + text[b:]
    if check:
        print("docs/formats/moves.md: %s" % ("as commands.txt and the ROM say" if new == text else "OLD: run python tools/formats/moves/cli.py docs"))
        return int(new != text)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0


# file, what is replaced, by what, a part of the message
FAULTS = (
    ("motions", "count 160", "count 161", "knows 160 numbers"),
    ("motions", "count 160\n", "", "comes first"),
    ("motions", "\nmotion 5\n", "\nmotion 4\n", "is there twice"),
    ("motions", "\n  wait ", "\n  wait 9", "is not between 0 and 15"),
    ("motions", "\n  walk\n", "\n  walk 3\n", "has 0 arguments, not 1"),
    ("motions", "\n  walk\n", "\n  wlak\n", "unknown command 'wlak'"),
    ("behaviours", "\n  goto at_", "\n  goto nowhere_", "there is no place"),
    ("behaviours", "\nat_", "\n5at_", "is no name for a place"),
    ("behaviours", "\n  speed ", "\n  speed x", "is no number"),
    ("effects", "\n  shift4 ", "\n  shift4 9", "is not between -8 and 7"),
    ("effects", None, "\n  wait 3\n", "does not end"),
)


def errors(rom, build_dir):
    folder, bad = os.path.join(build_dir, "errors", "moves"), 0
    shutil.rmtree(folder, ignore_errors=True)
    extract(rom, folder)
    files = {f.name: f for f in L.FILES}
    for name, old, new, want in FAULTS:
        path = os.path.join(folder, name + ".txt")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if old is not None and old not in text:
            print("moves: %s has no %r to spoil" % (name, old))
            bad += 1
            continue
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + new if old is None else text.replace(old, new, 1))
        try:
            L.from_text(files[name], path)
            said = "nothing"
        except TextError as e:
            said = str(e)
        if want not in said:
            print("moves: %r for %r: want %r, got: %s" % (new, old, want, said))
            bad += 1
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("moves: %d wrong files, %d without the right message" % (len(FAULTS), bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "docs", "handlers", "errors"))
    ap.add_argument("--assets", default=assets_dir())
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "moves"))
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
            import mvhandlers
            return mvhandlers.main(rom)
        if a.command == "extract" or not os.path.isdir(a.assets) or not os.listdir(a.assets):
            extract(rom, a.assets)
        if a.command == "build":
            out = os.path.join(a.build_dir, "assets", "moves")
            os.makedirs(out, exist_ok=True)
            for name, data in build(a.assets).items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
    except TextError as e:
        raise SystemExit("error: %s" % e) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
