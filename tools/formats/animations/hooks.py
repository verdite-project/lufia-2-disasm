"""What the generic tools ask the codec of the animations (toolkit/snesdis/codec/registry.py). Tables and commands hold addresses in bank $95, so every
one of them is reported and the scripts can move and grow."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import anlang as L                      # noqa: E402

whole = True
SPLIT = 0x200                           # the table of the animations is a range of its own


def pointer_fields(rom):
    return [(L.START + at, L.START + place, "animations: tables and commands") for at, place in L.pointers(L.original(rom))]


def edited_fields(address, data, tree):
    if address not in (L.START, L.START + SPLIT):
        return None
    both = L.from_text(os.path.join(tree, "animations", "animations.txt"))
    base = address - L.START
    return [(at - base, (L.START + SPLIT, place - SPLIT)) for at, place in L.pointers(both) if base <= at < base + len(data)]
