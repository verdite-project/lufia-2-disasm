"""What the generic tools ask the codec of the maps (toolkit/snesdis/codec/registry.py), and the packed blocks it has as files. Nothing in its ranges is an
address: the tables hold numbers, and a record counts from its own start."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import mpblocks as B            # noqa: E402
import mptree as T              # noqa: E402
import packing                  # noqa: E402
from snesdis import profile     # noqa: E402

whole = True


def pointer_fields(_rom):
    return []


def edited_fields(_address, _data, _tree):
    return []


def packed_blocks(top):
    """{number: unpacked bytes} of the maps, metatiles and tiles. top: the asset tree; without maps in it, those of the ROM."""
    rom, folder = profile.current().read_rom(), os.path.join(top, "maps")
    if not os.path.isdir(folder) or not os.listdir(folder):
        return B.rom_blocks(rom)
    try:
        return T.blocks(T.read(folder, rom))
    except B.MapError as e:
        raise packing.PackError("maps: %s" % e) from None
