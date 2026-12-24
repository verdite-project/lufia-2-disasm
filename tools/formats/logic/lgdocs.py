"""docs/logic-commands.md from commands.txt."""
import os
import re

import lgcode as L
from snesdis import profile

PAGE = os.path.join(profile.current().root, "docs", "logic-commands.md")
HEAD = """# Commands of the map logic

`docs/map-logic.md` says what the map logic is and how it runs. This page is made from `tools/formats/logic/commands.txt` with `python tools/formats/logic/cli.py docs`;
`python tools/formats/logic/cli.py handlers` follows every path through the handlers and compares the number of bytes they take with it, and `python tools/formats/logic/cli.py uses NAME ...`
shows where commands stand.

A command is a byte and its parameters, one byte each; a label is a word, the offset from the start of the map's block. Numbers $07, $2C, $2D, $2E, $56, $62, $93, $9B, $AC, $AD do what `end` does.

| Type | In a file | |
|---|---|---|
| n, x | `12`, `$0C` | a number |
| s | `-3` | a number with a sign |
| flag | `$27` | a flag of the map logic, $00 to $9F |
| var | `$A0` to `$BF` | a variable of one byte |
| place | `$2A`, `$E0`, `here` | a row of table `logic_places` of the map's record, its number + $20; or the upper left corner of an area in RAM; or the own place of the thread |
| where | `$2A`, `$61`, `$80`, `$E0`, `here` | a place; an area of table `logic_areas`, its number + $60; a list of areas, its number + $80; an area in RAM |
| area | `$E0` to `$FA` | an area in RAM |
| door | `$05`, `$C5` | a door of the map's record, its number with or without $C0 |
| piece | `$2A` | a piece of the map's record |
| thing | `$00` to `$2F` | a slot of the list of things that lie on the map |
| slot | `$00` to `$27` | a slot of the list of persons |
| person | `$01` | a person of the map; its number in the list of persons is $4F more |
| cell | `left`, `top`, `right`, `bottom` | an edge of an area in RAM |
| args | `$22 arg1` | up to three values for a new thread, with spaces between them; $FF ends them |
| people | `$01 $02` | persons, up to $FF |
| to | `l5` | a label |

A `*` in the table: the value may also be `arg1`, `arg2`, `arg3` ($FC to $FE), an argument of the thread, or `asked` ($FB), the number of the place or area that the thread asked for last
(for a program that has just begun, the number of its entry). `asked` works for flag, door, var and piece; for a place, $FB is `here`. A variable stands for what is in it with where, thing, slot and
a value, and with a place too, except in `put`, `put_above`, `put_plain`, `put_hidden`, `put_var`, `take`, `lay`, `effect`, `find`, `goto_if_hole` and `goto_if_not_hole`.

How it goes on: `next` with the command behind it, `jumps` there or to the label, `waits`: later, `ends` the thread, `cond`: with the command behind it; the answer stays in the thread.

| No. | In a file | Types | Goes on | What it does |
|---|---|---|---|---|"""


def page():
    out = [HEAD]
    for n in sorted(L.COMMANDS):
        c = L.COMMANDS[n]
        types = ", ".join("%s: %s%s" % (p, t, "\\*" if more else "") for p, t, more in c.params)
        out.append("| %02X | `%s` | %s | %s | %s |" % (n, (c.name + " " + ", ".join(p for p, _t, _m in c.params)).strip(), types, c.goes, c.text.replace("|", "\\|")))
    return re.sub(r" +\n", "\n", "\n".join(out) + "\n")


def main(check):
    new = page()
    if check:
        try:
            with open(PAGE, encoding="utf-8") as f:
                old = f.read()
        except FileNotFoundError:
            old = ""
        print("docs/logic-commands.md is " + ("up to date" if old == new else "old: run python tools/formats/logic/cli.py docs"))
        return int(old != new)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0
