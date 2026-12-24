"""The archive of packed blocks as files, and the archive from the files.

A block is a file in assets/packed/: NNN.png if it is a picture (pictures.py), else NNN.bin with its unpacked bytes. A picture
may also be given as NNN.bin, for example with another number of tiles; then its PNG must go. Blocks that another codec
has as files of its own (hook packed_blocks: the songs) have no file here. Layout packs all of them and lays the archive out again. Its place in the ROM is
fixed: it begins behind the directory and ends where the original ends, over all bank edges between.
db/assets/packed.txt cuts this place into windows, one for each block of the original and two where a bank ends inside
the block. A window is only a part of the place: when an edit makes a block longer, the blocks behind it begin somewhere
else, in the middle of a window, and the directory says where.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import packing as P             # noqa: E402
import pictures                 # noqa: E402
from snesdis import profile     # noqa: E402
from snesdis.c816 import canon, fa      # noqa: E402

MANIFEST = os.path.join(profile.current().root, "db", "assets", "packed.txt")
BANK = 0x8000
FILLER = 0xFF                   # behind a block that became shorter; the unpacker never reads it
JOBS = min(6, os.cpu_count() or 1)


class TreeError(Exception):
    pass


def windows(archive):
    """[(name of the built file, image offset, end)]: the directory, then every block, cut at the bank edges."""
    out = [("directory", archive.base, archive.starts[0])]
    for i in range(P.BLOCKS):
        a, b = archive.starts[i], archive.starts[i + 1]
        edge = (a // BANK + 1) * BANK
        if b <= edge:
            out.append(("%03d" % i, a, b))
        else:
            out += [("%03da" % i, a, edge), ("%03db" % i, edge, b)]
    return out


def _pack(job):
    data, tight = job
    return (P.pack_tight if tight else P.pack)(data)


class Layout:
    """The archive of these unpacked blocks. starts[i]: image offset of block i, and behind the last one the end."""

    def __init__(self, archive, blocks):
        self.archive, self.blocks = archive, blocks
        self.first, self.end = archive.starts[0], archive.starts[-1]
        self.notes = []
        with ProcessPoolExecutor(JOBS) as self.pool:
            self.packed = list(self.pool.map(_pack, [(d, False) for d in blocks], chunksize=8))
            self.tight = {}
            self.place()
            if self.starts[-1] > self.end:
                self.make_room()
        self.starts[-1] = self.end
        moved = [i for i in range(P.BLOCKS) if self.starts[i] != archive.starts[i]]
        if moved:
            self.notes.append("%d blocks between %d and %d begin at another address" % (len(moved), moved[0], moved[-1]))

    def place(self, gaps=True):
        """Each block at its old start, or right behind the one before it when that reaches farther."""
        self.starts, at = [], self.first
        for old, p in zip(self.archive.starts, self.packed):
            at = max(at, old) if gaps else at
            self.starts.append(at)
            at += len(p)
        self.starts.append(at)

    def tighten(self, numbers):
        """Pack these blocks as short as possible."""
        numbers = [i for i in numbers if i not in self.tight]
        self.tight.update(zip(numbers, self.pool.map(_pack, [(self.blocks[i], True) for i in numbers])))

    def make_room(self):
        """There is no free space behind the archive. The original's packer leaves some in every block: what does not
        fit into its old place is packed shorter, and so are those behind it, until what was added is made up for.
        The blocks behind that stay where they were."""
        at, used = self.first, 0
        for i, old in enumerate(self.archive.starts[:-1]):
            at = max(at, old)
            if at + len(self.packed[i]) > self.archive.starts[i + 1]:
                if i not in self.tight:
                    self.tighten(range(i, min(P.BLOCKS, i + 4 * JOBS)))
                self.packed[i] = self.tight[i]
                used += 1
            at += len(self.packed[i])
        self.place()
        if self.starts[-1] > self.end:          # not enough behind the edit: every block, one behind the other
            self.tighten(range(P.BLOCKS))
            self.packed = [self.tight[i] for i in range(P.BLOCKS)]
            used = P.BLOCKS
            self.place(gaps=False)
        if self.starts[-1] > self.end:
            raise TreeError("the packed blocks need %d bytes more than their place in the ROM has (%d), although all of them are packed "
                            "as short as possible" % (self.starts[-1] - self.end, self.end - self.first))
        self.notes.append("%d blocks are packed shorter than the original's packer does it, to make room" % used)

    def image(self):
        """The bytes from the directory to the end of the last block."""
        a = self.archive
        out = bytearray([FILLER]) * (self.end - a.base)
        for i, start in enumerate(self.starts):
            out[P.ENTRY * i:P.ENTRY * i + P.ENTRY] = (start - a.base).to_bytes(P.ENTRY, "little")
        for start, p in zip(self.starts, self.packed):
            out[start - a.base:start - a.base + len(p)] = p
        return bytes(out)


def assets_dir():
    top = os.environ.get(profile.current().var("ASSETS")) or os.path.join(profile.current().root, "assets")
    return os.path.join(top, "packed")


def path_of(top, i, kind=None):
    return os.path.join(top, "%03d.%s" % (i, kind or ("png" if pictures.kind(i) else "bin")))


def given(top):
    """{number: block} of the blocks that other codecs have as files of their own (hook packed_blocks)."""
    import plugin                   # it loads this file while it starts
    out = {}
    for codec in plugin.CODEC_NAMES:
        blocks = plugin.hook(codec, "packed_blocks")
        if blocks:
            out.update(blocks(os.path.dirname(os.path.abspath(top))))
    return out


def _extract_some(job):
    top, numbers = job
    a = P.Archive(profile.current().read_rom())
    for i in numbers:
        data, path = a.block(i), path_of(top, i)
        if pictures.kind(i):
            pictures.write(path, i, data, a.rom)
            raw = path_of(top, i, "bin")        # of a tree from before the block had a picture
            if os.path.isfile(raw) and open(raw, "rb").read() == data:
                os.remove(raw)
        else:
            with open(path, "wb") as f:
                f.write(data)


def _read_some(job):
    top, numbers = job
    a = P.Archive(profile.current().read_rom())
    blocks = {}
    for i in numbers:
        path, raw = path_of(top, i), path_of(top, i, "bin")
        if path != raw and os.path.isfile(path) and os.path.isfile(raw):
            raise TreeError("%s and %s are the same block: remove one of them" % (path, raw))
        if path != raw and os.path.isfile(path):
            blocks[i] = pictures.read(path, i, a.block(i), a.rom)
            continue
        try:
            with open(raw, "rb") as f:
                blocks[i] = f.read()
        except OSError:
            raise TreeError("%s is missing" % path)
        if not 0 < len(blocks[i]) <= 0xFFFF:
            raise TreeError("%s: a block has 1 to 65535 bytes, not %d" % (raw, len(blocks[i])))
    return blocks


def _deal(function, top, others):
    numbers = [i for i in range(P.BLOCKS) if i not in others]
    with ProcessPoolExecutor(JOBS) as pool:
        return list(pool.map(function, [(top, numbers[k::JOBS]) for k in range(JOBS)]))


def extract(top):
    os.makedirs(top, exist_ok=True)
    _deal(_extract_some, top, given(os.path.join(top, "none", "none")))      # only the numbers: the other codecs may be writing their files just now


def unchanged(path, i, archive):
    """A file from before another codec had this block, with the bytes of the original."""
    if path.endswith(".png"):
        return pictures.kind(i) and pictures.read(path, i, archive.block(i), archive.rom) == archive.block(i)
    with open(path, "rb") as f:
        return f.read() == archive.block(i)


def read(top):
    blocks, archive = given(top), P.Archive(profile.current().read_rom())
    for i in blocks:
        for kind in ("png", "bin"):
            if os.path.exists(path_of(top, i, kind)) and not unchanged(path_of(top, i, kind), i, archive):
                raise TreeError("%s: this block comes from the files of another codec; remove it" % path_of(top, i, kind))
    blocks.update((i, b) for part in _deal(_read_some, top, blocks) for i, b in part.items())
    return [blocks[i] for i in range(P.BLOCKS)]


def build(top, out):
    """-> the notes of the layout."""
    archive = P.Archive(profile.current().read_rom())
    layout = Layout(archive, read(top))
    image = layout.image()
    os.makedirs(out, exist_ok=True)
    for name, a, b in windows(archive):
        with open(os.path.join(out, name + ".bin"), "wb") as f:
            f.write(image[a - archive.base:b - archive.base])
    return layout.notes


def manifest(archive):
    lines = ["# db/assets/packed.txt -- the archive of packed blocks, rebuilt by tools/formats/packed/cli.py from assets/packed/.",
             "# Written by `python tools/formats/packed/cli.py manifest`. What the blocks are: docs/formats/packing.md.",
             "# A block in two parts, a and b, lies over a bank edge.",
             "!build {python} tools/formats/packed/cli.py build --build-dir {build}", ""]
    for name, a, b in windows(archive):
        label = "Packed_Directory" if name == "directory" else "Packed_Block" + name[:3] + ("Rest" if name[3:] == "b" else "")
        lines.append("%s  +$%X  {build}/assets/packed/%s.bin  label=%s" % (fa(canon(a)), b - a, name, label))
    return "\n".join(lines) + "\n"


def units(archive):
    """The `unit` lines that keep the two parts of a block together."""
    names = {n: (a, b) for n, a, b in windows(archive)}
    return ["unit %s-%s" % (fa(canon(a)), fa(canon(names[n[:3] + "b"][1]))) for n, (a, _b) in names.items() if n[3:] == "a"]
