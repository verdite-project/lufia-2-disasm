"""Writes docs/script-commands.md from commands.txt."""
import os
import re

import evlang as L
from snesdis import profile

PAGE = os.path.join(profile.current().root, "docs", "script-commands.md")
FORMS = {
    0x10: ("choice label, label, ...", "n, n words"),
    0x12: ("by_visits variable, label, label, ...", "variable, n, n words"),
    0x14: ("test condition, condition, ...", "conditions, $FF"),
    0x41: ("camera_move how, ...", "2 or 3"),
    0x5B: ("scene name number", "1 or 2"),
    0x6D: ('big_text place, "letters"', "place (word), letters, 0"),
    0x6E: ('tall_text place, "letters"', "place (word), letters, 0"),
}
IN_TEXT = {3: "new line of the file", 4: "{pause n}, {voice n}", 5: "made by the packer", 6: "made by the packer", 7: "{glyph n}", 9: "{hero}", 0x0A: "made by the packer",
           0x0C: "made by the packer", 0x0D: "made by the packer", 0x0E: "made by the packer", 0x0F: "made by the packer"}

HEAD = """# Commands of the event scripts

Made by `python tools/formats/script/cli.py docs` from `tools/formats/script/commands.txt`. The language and the interpreter are described in
[script.md](script.md), texts in [formats/text.md](formats/text.md). `python tools/formats/script/cli.py handlers` compares this table with the code of the handlers.

A script calls each command by its name, followed by its values: `walk $03, tia`. "Bytes" are those behind the number of the command.

| "Goes on" | |
|---|---|
| next | the command behind it runs at once, in the same frame |
| next frame | the script goes on in the next frame |
| waits | the script stands until something has happened |
| jumps | it can go on at another place |
| ends | nothing behind it is read |
| text | a text follows, up to `wait`, `end` or `choose` |

| Type of a value | Bytes | |
|---|---|---|
| n, x, s | 1 | a number: decimal, hexadecimal, or with a sign |
| w, a | 2 | a number: decimal, hexadecimal |
| to | 2 | a label of this file |
| who | 1 | a person: `maxim`, `selan`, `guy`, `artea`, `tia`, `dekar`, `lexis` (0 to 6), `all` ($FF, for `behave`), or its number |
| hero | 1 | the same names, for a record of a hero |
| place, area, path | 1 | a number of the map's table of places (3 bytes: number, x, y), areas (5 bytes: number, x1, y1, x2, y2) or paths |
| map, song | 1 | number of a map or of a song |
| dir | 1 | `up`, `down`, `left`, `right` (1 to 4) |
| flag | 1 | a flag, 7E:077E, bit n of 256 |
| var | 1 | a variable of one byte, 7E:079E + n |
| item, itemh | 1 | an item, $000 to $0FF, or $100 to $1FF |
| colour | 2 | red + 32 * green + 1024 * blue |

| No. | In a script file | Bytes | Goes on | What it does |
|---|---|---|---|---|"""

TAIL = """
## Conditions

`test` works through a list. It keeps one result; `goto label` in the list jumps when the result is true, `else label` when it is false. Behind a jump that is not taken
the list goes on with the same result.

| In a script file | Bytes | True when |
|---|---|---|
| `flag $12` | $00, flag | the flag is set |
| `no flag $12` | $01, flag | the flag is clear |
| `and flag $12`, `and no flag $12` | $80, $81 | ... and the result so far is true |
| `or flag $12`, `or no flag $12` | $40, $41 | ... or the result so far is true |
| `var $12 >= 3` | $10 + k, variable, n | the comparison holds. k: 0 `==`, 1 `!=`, 2 `>=`, 3 `<=`, 4 `>`, 5 `<` |
| `goto label` | $20, word | jump if true |
| `else label` | $30, word | jump if false |
| `item $012 >= 1` | $C0 + k, item (word), n (word) | so many pieces of the item are in the bag |
| `hp maxim < 50`, `mp maxim < 50` | $C8 + k, $D0 + k, hero, n (word) | HP or MP of the hero |
| `always 0 != 0` | $D8 + k, byte, n (word) | compares a number that has nothing to do with the byte (80:A17F) |
| `maxim knows $03` | $E0, hero, spell | the hero has the spell |
| `level maxim >= 10` | $E8 + k, hero, n | level |
| `came == 2` | $F0 + k, byte, n | upper half of 7E:05B2, the direction in which the party came, on maps 0 and 1; $FF on all others |
| `dead $51` | $F8, person, byte | the enemy was beaten |

`and` and `or` exist for flags only; every other comparison forgets the result so far. Only `dead` keeps it when the enemy was not beaten.

## Camera

| In a script file | Bytes | |
|---|---|---|
| `camera_move arrive` | $00, $FF | wait until the camera is where it shall go |
| `camera_move tile, x, y, speed` | $60 + speed, x, y | go until the tile to the right of x, y is in the upper left corner |
| `camera_move place, n, speed` | $70 + speed, n | the same with a place of the map |
| `camera_move party, speed` | speed, 0 | go back to the party and follow it; waits until it is there |
| `camera_move up, tiles, speed` | $10 + speed, tiles | the same for `down` $20, `left` $30, `right` $40 |

## Scenes

| In a script file | Byte | |
|---|---|---|
| `scene white n` | 0 | the picture grows white (n not 0) or comes back from it (0) (80:BB70) |
| `scene special n` | 1 | 86:92DF for n = 2, 86:8000 for any other; scenes over the whole picture |
| `scene light n` | 2 | stripes of light by HDMA on (n not 0) or off (80:BAF1) |
| `scene reset` | 3 | the console starts again |
| `scene world n` | 4 | scene n on the world map (86:AEB1), then the map comes back |
| `scene staff n` | 5 | the staff (8E:B2EE) |
| `scene stop` | 6 | stands still for good |
| `scene picture n` | 7 | tiles 9F:BA80 to the picture memory (`Layer_SendLetterTiles` 84:82E7) |
| `scene dark n` | 8 | picture off, the text background emptied (80:BAA2) |

## Large letters

`big_text` empties the text background and writes letters of one tile, `tall_text` writes letters of two tiles, one over the other, without emptying it. `place` counts in bytes of the
background's map: 64 for a row, 2 for a letter. Only the letters of the tables 80:B15E and 80:B1F7 have tiles.
"""


def esc(s):
    return s.replace("|", "\\|")


def page():
    out = [HEAD]
    for c in L.COMMANDS:
        if c.number in IN_TEXT:
            written = IN_TEXT[c.number]
        elif c.form:
            written = "`%s`" % FORMS[c.number][0]
        else:
            written = "`%s`" % (c.name + " " + ", ".join(p for p, _t in c.params)).strip()
        size = FORMS[c.number][1] if c.form else " ".join("%s:%s" % p for p in c.params)
        out.append("| %02X | %s | %s | %s | %s |" % (c.number, written if written.startswith("`") or c.number not in IN_TEXT else "%s (%s)" % (c.name, written), size, c.goes, esc(c.text)))
    return re.sub(r" +\n", "\n", "\n".join(out) + "\n" + TAIL)


def main(check):
    new = page()
    if check:
        try:
            with open(PAGE, encoding="utf-8") as f:
                old = f.read()
        except FileNotFoundError:
            old = ""
        print("docs/script-commands.md is " + ("up to date" if old == new else "old: run python tools/formats/script/cli.py docs"))
        return int(old != new)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0
