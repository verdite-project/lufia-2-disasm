"""Where the sound data lies in the ROM, and the names of the built files (db/assets/sound.txt)."""
from soundevents import SoundError

DRIVER, DRIVER_END = 0x90C000, 0x90FD37
SAMPLES, SAMPLES_END = 0x988000, 0x99DE6C           # the table, then the samples without gaps, over the bank edge
SAMPLE_COUNT = 57
COMMON = 32                                         # samples 0-31 are always loaded
ENTRY = 3
SAMPLE_FORM = "ptr24 lin=98"                        # an entry of the table: distance from 98:8000 through banks of 32 KB
SONGS = 63                                          # blocks 0-62 of the archive of packed blocks
DRUMS, DRUM_COUNT, DRUM_SAMPLES = 0x809A34, 9, 0x809A34 + 10 + 3 * 9       # notes and a 0; columns of the table of drums
BANK = 0x8000
FILLER = 0xFF


def offset(addr):
    return (addr >> 16 & 0x7F) << 15 | addr & 0x7FFF


def address(off):
    return (off >> 15 | 0x80) << 16 | off & 0x7FFF | 0x8000


def windows(name, start, end):
    """[(name, image offset, end)]: one piece, or `a` and `b` when a bank ends inside."""
    edge = (start // BANK + 1) * BANK
    if end <= edge:
        return [(name, start, end)]
    if end > edge + BANK:
        raise SoundError("%s is longer than a bank" % name)
    return [(name + "a", start, edge), (name + "b", edge, end)]


def sample_starts(rom):
    """Image offsets of the samples, and of the end behind the last one."""
    base = offset(SAMPLES)
    return [base + int.from_bytes(rom[base + ENTRY * i:base + ENTRY * (i + 1)], "little") for i in range(SAMPLE_COUNT)] + [offset(SAMPLES_END)]


def sample_windows(rom):
    starts = sample_starts(rom)
    out = [("sample_table", offset(SAMPLES), starts[0])]
    for i in range(SAMPLE_COUNT):
        out += windows("sample_%02d" % i, starts[i], starts[i + 1])
    return out


def song_windows(archive):
    """The directory entries of the songs, then the songs."""
    out = [("song_table", archive.base, archive.base + ENTRY * SONGS)]
    for i in range(SONGS):
        out += windows("song_%02d" % i, archive.starts[i], archive.starts[i + 1])
    return out


def drums(rom):
    """{note: sample} of the drums."""
    a, b = offset(DRUMS), offset(DRUM_SAMPLES)
    return dict(zip(rom[a:a + DRUM_COUNT], rom[b:b + DRUM_COUNT]))
