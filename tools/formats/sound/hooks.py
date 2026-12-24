"""What the generic tools ask the codec of the sound (toolkit/snesdis/codec/registry.py)."""
import bisect
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing                      # noqa: E402
import soundbuild as B              # noqa: E402
import soundlayout as L             # noqa: E402
import soundmanifest as M           # noqa: E402
import soundsong as song            # noqa: E402
from snesdis import profile         # noqa: E402
from snesdis.c816 import canon      # noqa: E402
from soundevents import SoundError  # noqa: E402

whole = True


def tables(rom):
    """[(what, form of an entry, windows: the table, then the objects)] of what db/assets/sound.txt has."""
    out, names = [], M.names()
    if "sample_table" in names:
        out.append(("samples", L.SAMPLE_FORM, L.sample_windows(rom)))
    if "song_table" in names:
        out.append(("songs", packing.FORM, L.song_windows(packing.Archive(rom))))
    return out


def pointer_fields(rom):
    out = []
    for what, form, windows in tables(rom):
        _name, base, end = windows[0]
        for at in range(base, end, L.ENTRY):
            out.append((canon(at), canon(base + int.from_bytes(rom[at:at + L.ENTRY], "little")), "sound: table of the " + what, form))
    return out


def shift():
    """The --shift of the build that runs, or None."""
    for i, arg in enumerate(sys.argv):
        if arg.startswith("--shift"):
            return arg.partition("=")[2] or "".join(sys.argv[i + 1:i + 2])
    return None


def edited_fields(address, data, _tree):
    rom = profile.current().read_rom()
    for what, form, windows in tables(rom):
        _name, base, end = windows[0]
        if address != canon(base):
            continue
        if data != rom[base:end] and shift() and not shift().startswith("rotate"):
            raise SystemExit("sound: the edit moves %s to other places in their range, which must then stay in one piece; "
                             "--shift %s would cut it. Use --shift rotate" % (what, shift()))
        starts = [w[1] for w in windows]
        out = []
        for at in range(0, len(data), L.ENTRY):
            target = base + int.from_bytes(data[at:at + L.ENTRY], "little")
            begin = starts[bisect.bisect_right(starts, target) - 1]
            out.append((at, (canon(begin), target - begin), form))
        return out
    return []


def packed_blocks(top):
    """Blocks of the archive of packed blocks that come from files of this codec: {number: unpacked bytes}. top: the asset
    tree; without songs in it, those of the ROM. For a codec that builds the whole archive; the song lines of
    db/assets/sound.txt then go."""
    folder = os.path.join(top, "sound")
    try:
        if os.path.isdir(os.path.join(folder, "songs")):
            return dict(enumerate(B.read_songs(folder)))
        archive = packing.Archive(profile.current().read_rom())
        return {i: song.encode(song.decode(archive.block(i))) for i in range(L.SONGS)}
    except SoundError as e:
        raise packing.PackError("sound: %s" % e) from None
