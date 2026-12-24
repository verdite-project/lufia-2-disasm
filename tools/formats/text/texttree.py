"""The files of the texts outside of the scripts: which range of the ROM each one holds, with what is known of its reader (docs/formats/text.md).

    menu.txt, casino.txt, battle.txt, debug.txt     what 80:8878 prints
    items.txt, descriptions.txt, words.txt          item names, descriptions of items and spells, the words these share
    attacks.txt, capsule_attacks.txt, capsules.txt  names of attacks and of the capsule monsters
    places.txt, credits.txt                         places to go to, the credits
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), HERE, os.path.join(os.path.dirname(HERE), "script")):
    if _p not in sys.path:
        sys.path.append(_p)

import evrom                                            # noqa: E402
import evtext                                           # noqa: E402
import textmenu as M                                    # noqa: E402
import texttables as T                                  # noqa: E402
from snesdis import profile                             # noqa: E402

ITEMS = 467
MENU = "Menu texts. Every piece stays at its address and may use its room; the commands in { } are listed in docs/formats/text.md."
WORDS = T.Table("words", 0x9EDDCC, 0x9EF37B)
DESCRIPTIONS = T.Descriptions("descriptions", 0x978000, 0x97B126)
# (file, label of the range if labels.txt has none, object, first line of the file)
PARTS = [
    ("casino", "Text_Casino", M.Area("casino", 0x84F922, 0x84FD41), MENU),
    ("found", None, M.Area("found", 0x858000, 0x858045), MENU),
    ("debug", "Text_Debug", M.Area("debug", 0x858523, 0x858850), MENU),
    ("battle", "Text_Battle", M.Area("battle", 0x85EFE1, 0x85F2D7), MENU),
    ("attacks", "Text_Attacks", T.Attacks("attacks", 0x85F2D7, 0x85FAB6, 0xF2D7), 'Names of attacks of enemies: number, name. $00 in front: another byte in front of the name than $E0.'),
    ("menu", "Text_Menu", M.Area("menu", 0x8EC37D, 0x8ECB9F, (0x8EC3CC, 0x8ECA0C)), MENU),
    ("menu_shop", "Text_MenuShop", M.Area("menu_shop", 0x8ECBE6, 0x8ED06E, (0x8ECE07,)), MENU),
    ("places", "Text_Places", T.Places("places", 0x8ED06E, 0x8ED1E9, 0xD06E), "Places to choose from: number of the flag that opens the place, the word that says where it is, name."),
    ("menu_main", "Text_MenuMain", M.Area("menu_main", 0x8ED1E9, 0x8ED558, (0x8ED3E9,)), MENU),
    ("capsules", "Text_Capsules", T.Fixed("capsules", 0x8ED558, 0x8ED57C, 5, 1), "The names that the seven capsule monsters begin with: 5 letters."),
    ("menu_save", "Text_MenuSave", M.Area("menu_save", 0x8ED57C, 0x8ED8BB), MENU),
    ("credits", "Text_Credits", T.Credits("credits", 0x919AFF, 0x91A1D4), "The credits, from top to bottom: a text in the centre or at the left, empty rows, a picture (first tile), fade, end."),
    ("descriptions", "Text_Descriptions", DESCRIPTIONS, "Descriptions: number, text. Items from 0; behind them spells and the rest (docs/formats/text.md)."),
    ("items", None, T.Fixed("items", 0x9EC7E8, 0x9EC7E8 + 12 * ITEMS, 12), "Names of the items: 12 letters."),
    ("words", "Text_Words", WORDS, "Words that the descriptions are packed with, the first 128 in one byte, the others in two. Packed again by itself."),
    ("capsule_attacks", "Text_CapsuleAttacks", T.Table("capsule_attacks", 0xA5DF00, 0xA5E2FC), "Names of the attacks of the capsule monsters."),
]


def offset(a):
    return (a >> 16 & 0x7F) << 15 | a & 0x7FFF


def assets_dir():
    return os.path.join(os.environ.get("LUFIA2_ASSETS") or os.path.join(profile.current().root, "assets"), "text")


def data(part, rom):
    return rom[offset(part.start):offset(part.start) + part.end - part.start]


def letters(words):
    """Words of the scripts' dictionary in the letters of these files."""
    return ["".join(M.letter(evtext.CODES[c]) for c in w) for w in words]


def set_words(own, shared):
    DESCRIPTIONS.own, DESCRIPTIONS.shared = own, letters(shared)
    DESCRIPTIONS.__dict__.pop("code", None)


def words_of(rows):
    """The words by their numbers; what is wrong with the file is said when it is built."""
    out = {}
    for n, s in rows:
        numbers, _colon, text = s.partition(": ")
        out.update((int(i), T.quoted(text, n)) for i in numbers.split() if i.isdigit())
    return [out.get(i, "") for i in range(max(out, default=-1) + 1)]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def read(path):
    """[(line number, line)] without empty lines and comments."""
    try:
        with open(path, encoding="utf-8") as f:
            rows = [(n, s.strip()) for n, s in enumerate(f.read().split("\n"), 1)]
    except FileNotFoundError:
        raise M.MenuError("%s is missing: `python tools/formats/text/cli.py extract` writes it" % path)
    return [(n, s) for n, s in rows if s and not s.startswith("#")]


def extract(top, rom):
    set_words(words_of(list(enumerate(WORDS.extract(data(WORDS, rom)), 1))), evrom.read_dictionary(rom)[0])
    for name, _label, part, head in PARTS:
        write(os.path.join(top, name + ".txt"), "# %s\n" % head + "\n".join(part.extract(data(part, rom))) + "\n")


def build(top, rom):
    """{file: bytes}. The words that the scripts share are those of the edited dictionary next to this tree, if there is one."""
    dictionary = os.path.join(os.path.dirname(os.path.abspath(top)), "script", "dictionary.txt")
    if os.path.isfile(dictionary):
        shared = [T.quoted(s, n) for n, s in read(dictionary)]
    else:
        shared = evrom.read_dictionary(rom)[0]
    set_words(words_of(read(os.path.join(top, "words.txt"))), shared)
    out = {}
    for name, _label, part, _head in PARTS:
        try:
            out[name] = part.build(read(os.path.join(top, name + ".txt")))
        except M.MenuError as e:
            raise M.MenuError("%s.txt, %s" % (name, e))
    return out
