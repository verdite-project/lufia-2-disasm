"""What the generic tools ask the codec of the packed blocks (toolkit/snesdis/codec/registry.py)."""
import bisect
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packedtree as T          # noqa: E402
import packing as P             # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import canon  # noqa: E402

whole = True


def pointer_fields(rom):
    a = P.Archive(rom)
    return [(canon(a.base + P.ENTRY * i), canon(start), "packed: directory", P.FORM) for i, start in enumerate(a.starts)]


def shift():
    """The --shift of the build that runs, or None."""
    for i, arg in enumerate(sys.argv):
        if arg.startswith("--shift"):
            return arg.partition("=")[2] or "".join(sys.argv[i + 1:i + 2])
    return None


def edited_fields(address, data, tree):
    a = P.Archive(profile.current().read_rom())
    if address != canon(a.base):
        return []                               # a packed block holds no pointer that anybody could follow
    if data != a.rom[a.base:a.starts[0]] and shift() and not shift().startswith("rotate"):
        raise SystemExit("packed: the edit moves blocks to other places in the archive, which must then stay in one piece; "
                         "--shift %s would cut it. Use --shift rotate" % shift())
    windows = T.windows(a)
    starts = [w[1] for w in windows]
    out = []
    for at in range(0, len(data), P.ENTRY):
        target = a.base + int.from_bytes(data[at:at + P.ENTRY], "little")
        begin = starts[bisect.bisect_right(starts, target) - 1]
        out.append((at, (canon(begin), target - begin), P.FORM))
    return out
