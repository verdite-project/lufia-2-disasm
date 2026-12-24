"""What the generic tools ask the codec of the sprites (toolkit/snesdis/codec/registry.py): the looks and the effects hold far addresses of pictures,
the table of the looks near addresses of their records."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import spsheets as S                # noqa: E402

whole = True


def pointer_fields(rom):
    out = [(S.TABLE + 2 * i, S.TABLE & 0xFF0000 | w, "sprites: record of a look") for i, w in enumerate(S.words(S.take(rom, S.TABLE, 2 * S.COUNT)))]
    out += [(at, S.far(S.take(rom, at, 3), 0), "sprites: picture of a look", "ptr24") for at in range(S.FIRST + 2, S.FIRST + S.SIZE * S.RECORDS, S.SIZE)]
    return out + [(at, S.far(S.take(rom, at, 3), 0), "sprites: picture of an effect", "ptr24") for at in range(S.EFFECTS, S.EFFECTS + 4 * S.EFFECT_COUNT, 4)]


def _picture(a):
    return a if a in S.ELSEWHERE else (a, 0)


def edited_fields(address, data, _tree):
    if address == S.TABLE:
        table = S.words(data[:2 * S.COUNT])
        return [(2 * i, (S.TABLE, w - (S.TABLE & 0xFFFF))) for i, w in enumerate(table)] + [(at, _picture(S.far(data, at)), "ptr24") for at in range(2 * S.COUNT + 2, len(data), S.SIZE)]
    if address == S.EFFECTS:
        return [(at, _picture(S.far(data, at)), "ptr24") for at in range(0, len(data), 4)]
    return []
