"""What the generic tools ask the codec of the world map (toolkit/snesdis/codec/registry.py), and the packed blocks it has as files. Its ranges hold no address."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                  # noqa: E402
import wdtree as T              # noqa: E402
from snesdis import profile     # noqa: E402

whole = True


def pointer_fields(_rom):
    return []


def edited_fields(_address, _data, _tree):
    return []


def packed_blocks(top):
    """{number: unpacked bytes}. top: the asset tree; without a world in it, the blocks of the ROM."""
    folder = os.path.join(top, "world")
    if not os.path.isdir(folder) or not os.listdir(folder):
        return T.built(T.from_rom(profile.current().read_rom()))[0]
    try:
        return T.built(T.read(folder))[0]
    except T.MapError as e:
        raise packing.PackError("world: %s" % e) from None
