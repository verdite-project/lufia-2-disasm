"""What the generic tools ask the codec of the texts (toolkit/snesdis/codec/registry.py).

Addresses stand in the menu texts (texts put in, and where a condition goes on), in the table of the attacks and in that of the places. The
other tables count from their own start.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import textmenu as M                                    # noqa: E402
import texttables as T                                  # noqa: E402
import texttree as D                                    # noqa: E402

whole = True


def fields(part, b):
    """[(offset, address the word holds)]"""
    if isinstance(part, M.Area):
        return part.pointers(b)
    if isinstance(part, T.Table) and part.base == part.start & 0xFFFF:
        return [(2 * i, part.start + at) for i, at in enumerate(part.split(b)[0])]
    return []


def pointer_fields(rom):
    return [(p.start + at, to, "text: %s" % n) for n, _l, p, _h in D.PARTS for at, to in fields(p, D.data(p, rom))]


def edited_fields(address, data, _tree):
    for _n, _l, p, _h in D.PARTS:
        if p.start == address:
            return [(at, (p.start, to - p.start)) for at, to in fields(p, data)]
    return None
