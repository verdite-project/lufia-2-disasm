"""What the generic tools ask the codec of the numbers (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import statstree as D               # noqa: E402

whole = True


def pointer_fields(rom):
    """The table of the IP skills holds the only addresses: everything else counts from its own start."""
    ip = D.IP
    return [(ip.at + i, ip.at + far, "stats: table of the IP skills") for i, far in ip.pointers_of(ip.data(rom))]


def edited_fields(address, data, _tree):
    if address == D.IP.at:
        return [(i, (address, far)) for i, far in D.IP.pointers_of(data)]
    return [] if any(address == t.at for t in D.RANGES) else None
