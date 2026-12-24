"""Palettes that lie in the ROM as they are, each file with its place (docs/formats/colours.md)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "maps")):
    if _p not in sys.path:
        sys.path.append(_p)

from mpblocks import MapError                       # noqa: E402
from mpmeta import load_palette, save_palette       # noqa: E402
from snesdis import profile                         # noqa: E402
from snesdis.c816 import to_off                     # noqa: E402

# name, address, bytes, first colour where it is used (0: at several places, or unknown), label
FILES = (
    ("animations", 0x968000, 0x5C0, 0, "Battle_AnimationColors"),
    ("heroes", 0x97CCF8, 0x40, 0, "Hero_Colors"),
    ("battle_marks", 0x97CD38, 0x20, 128, "Battle_MarkColors"),
    ("capsules", 0x97D258, 0x460, 0, "Capsule_Colors"),
    ("battle_windows", 0x97FDE6, 0x20, 0, "Battle_WindowColors"),
    ("battle_orders", 0x97FE06, 0x20, 0, "Battle_OrderColors"),
    ("battle_letters", 0x97FE46, 0x20, 16, "Battle_LetterColors"),
    ("menu_windows", 0x9F8040, 0xC0, 32, "Menu_WindowColors"),
    ("menu_sprites", 0x9F8100, 0x80, 128, "Menu_SpriteColors"),
    ("menu", 0x9F8200, 0x40, 0, "Menu_Colors"),
    ("menu_glow", 0x9F8360, 0x20, 0, "Menu_GlowColors"),
    ("menu_stars", 0x9F8380, 0x20, 224, "Menu_StarColors"),
    ("menu_found", 0x9F8420, 0x20, 16, "Menu_FoundColors"),
    ("title", 0xA6B000, 0x100, 0, "Title_Colors"),
    ("title_sprites", 0xA6B100, 0x100, 128, "Title_SpriteColors"),
    ("world_shadow", 0xA6C000, 0x20, 240, "World_LastSpriteColors"),
    ("field_windows", 0xA6FB0D, 0x20, 0, "Field_WindowColors"),
    # nothing reads these; most of them are copies of others
    ("unused_96FE3C", 0x96FE3C, 0x100, 0, "Unused_Colors1"),
    ("unused_97FC40", 0x97FC40, 0x100, 0, "Unused_Colors2"),
    ("unused_9F8000", 0x9F8000, 0x40, 0, "Unused_Colors3"),
    ("unused_9F8180", 0x9F8180, 0x80, 0, "Unused_Colors4"),
    ("unused_9F8240", 0x9F8240, 0x120, 0, "Unused_Colors5"),
    ("unused_9F83A0", 0x9F83A0, 0x80, 0, "Unused_Colors6"),
    ("unused_9F8440", 0x9F8440, 0xC0, 0, "Unused_Colors7"),
    ("unused_A1FFA2", 0xA1FFA2, 0x40, 0, "Unused_Colors8"),
    ("unused_A6B300", 0xA6B300, 0x100, 0, "Unused_Colors9"),
    ("unused_A6B500", 0xA6B500, 0x300, 0, "Unused_Colors10"),
    ("unused_A6B900", 0xA6B900, 0x100, 0, "Unused_Colors11"),
    ("unused_A6BB00", 0xA6BB00, 0x100, 0, "Unused_Colors12"),
)


def original(rom, item):
    return rom[to_off(item[1]):to_off(item[1]) + item[2]]


def write_tree(rom, top):
    for item in FILES:
        name, _at, _size, first, _label = item
        save_palette(os.path.join(top, name + ".gpl"), original(rom, item), first, name)


def read(top):
    return {name: load_palette(os.path.join(top, name + ".gpl"), size) for name, _at, size, _first, _label in FILES}


def assets_dir():
    return os.path.join(os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets"), "colours")


__all__ = ["FILES", "MapError", "assets_dir", "original", "read", "write_tree"]
