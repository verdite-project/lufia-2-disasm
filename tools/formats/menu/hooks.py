"""What the generic tools ask the codec of the menus (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import menutree as D                # noqa: E402
import packing                      # noqa: E402
from menutables import StatError, u16       # noqa: E402
from snesdis import profile         # noqa: E402

whole = True


def text_rows():
    r = next(r for r in D.RANGES if r.file == "text_rows")
    return r.at, r.INDEX, r.LAYOUTS


def pointer_fields(rom):
    out = [(r.at + i, r.at + p, "menu: " + r.file) for r in D.RANGES if r.file != "text_rows" for i, p in r.pointers_of(r.data(rom))]
    base, index, n = text_rows()
    return out + [(index + 2 * i, base & 0xFF0000 | u16(rom, D.to_off(index) + 2 * i), "menu: layouts of the text rows") for i in range(n, 2 * n)]


def edited_fields(address, data, _tree):
    base, index, n = text_rows()
    if address == index:
        return [(2 * i, (base, u16(data, 2 * i) - (base & 0xFFFF))) for i in range(n, 2 * n)]
    for r in D.RANGES:
        if r.at == address:
            return [(i, (address, p)) for i, p in r.pointers_of(data)]
    return [] if any(address == r.at for r in D.ranges().values()) else None


def packed_blocks(top):
    """The maps of the title, which lie in packed blocks. top: the asset tree; without the files of this codec, those of the ROM."""
    folder = os.path.join(top, "menu")
    try:
        return D.map_blocks(folder if os.path.isdir(folder) else None, packing.Archive(profile.current().read_rom()))
    except StatError as e:
        raise packing.PackError("menu: %s" % e) from None
