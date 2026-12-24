"""The tree of asset files <-> the ranges of db/assets/sound.txt."""
import os
import re
import sys

import packing
import sounddriver as driver
import soundlayout as L
import soundsamples as samples
import soundsong as song
from soundevents import SoundError

SOUND_END = 0x10000
ECHO_STEP = 0x800                   # bytes of sound memory for one step of the echo delay


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        raise SoundError("%s is missing" % path) from None


# ---------------------------------------------------------------------------------- ROM -> files
def extract_songs(archive, top):
    for i in range(L.SONGS):
        try:
            text = song.decode(archive.block(i), "song %d" % i)
        except SoundError as e:
            raise SoundError("song %d: %s" % (i, e)) from None
        _write(os.path.join(top, "songs", "%02d.txt" % i), text)


def extract(rom, top):
    _write(os.path.join(top, "effects.txt"), driver.extract(rom, os.path.join(top, "program")))
    os.makedirs(os.path.join(top, "samples"), exist_ok=True)
    starts = L.sample_starts(rom)
    for i in range(L.SAMPLE_COUNT):
        try:
            samples.write_files(os.path.join(top, "samples", "%02d" % i), rom[starts[i]:starts[i + 1]])
        except SoundError as e:
            raise SoundError("sample %d: %s" % (i, e)) from None
    extract_songs(packing.Archive(rom), top)


# ---------------------------------------------------------------------------------- files -> ROM
def _only(folder, pattern, count):
    """Refuses files that would silently do nothing."""
    for f in sorted(os.listdir(folder)):
        m = re.fullmatch(pattern, f)
        if not m or int(m[1]) >= count:
            raise SoundError("%s: only the numbers 00 to %d are read" % (os.path.join(folder, f), count - 1))


def read_songs(top):
    """The unpacked blocks 0-62 of the archive."""
    folder = os.path.join(top, "songs")
    if not os.path.isdir(folder):
        raise SoundError("%s is missing" % folder)
    _only(folder, r"(\d\d)\.txt", L.SONGS)
    return [song.encode(_read(os.path.join(folder, "%02d.txt" % i)), "songs/%02d.txt" % i) for i in range(L.SONGS)]


def read_samples(top):
    folder = os.path.join(top, "samples")
    if not os.path.isdir(folder):
        raise SoundError("%s is missing" % folder)
    _only(folder, r"(\d\d)\.(?:wav|blocks)", L.SAMPLE_COUNT)
    out = []
    for i in range(L.SAMPLE_COUNT):
        path = os.path.join(folder, "%02d" % i)
        if not os.path.isfile(path + ".blocks"):
            raise SoundError("%s.blocks is missing" % path)
        record, changed = samples.read_files(path)
        if changed:
            print("sound: sample %02d: %d of %d blocks are the nearest the format can do" % (i, changed, len(record) // samples.BLOCK), file=sys.stderr)
        out.append(record)
    return out


def memory_end(data, records, drums):
    """(end of the samples of a song in sound memory, start of its echo buffer), as Sound_LoadSong places them."""
    size = [r[0] | r[1] << 8 for r in records]
    s = data[2:]
    listed = s[song.SAMPLES:song.SAMPLES + song.SAMPLE_COUNT]
    listed = listed[:listed.index(0xFF)] if 0xFF in listed else listed
    at = song.SONG_END + (0 if s[song.OWN_MEMORY] else sum(size[:L.COMMON]))
    sent = set()
    for n in listed:
        if n & 0x80:
            if n & 0x7F not in drums:
                raise SoundError("there is no drum %s" % song.note_name(n & 0x7F))
            n = drums[n & 0x7F]
            if n in sent:
                continue
            sent.add(n)
        if n >= len(size):
            raise SoundError("there is no sample %d" % n)
        at += size[n]
    return at, SOUND_END - ECHO_STEP * s[song.ECHO_DELAY]


def check_memory(songs, records, drums):
    for i, data in enumerate(songs):
        try:
            end, echo = memory_end(data, records, drums)
        except SoundError as e:
            raise SoundError("songs/%02d.txt: %s" % (i, e)) from None
        if end > echo:
            raise SoundError("songs/%02d.txt: its samples end at $%04X in sound memory, %d bytes behind the start of the echo buffer ($%04X)"
                             % (i, end, end - echo, echo))


def _cut(image, base, windows):
    return {name: bytes(image[a - base:b - base]) for name, a, b in windows}


def build_samples(rom, records):
    windows = L.sample_windows(rom)
    base, end = windows[0][1], windows[-1][2]
    at, table = L.ENTRY * len(records), b""
    for r in records:
        table += at.to_bytes(L.ENTRY, "little")
        at += len(r)
    if at > end - base:
        raise SoundError("the samples take %d bytes, %d more than their place in the ROM" % (at, at - (end - base)))
    return _cut((table + b"".join(records)).ljust(end - base, bytes([L.FILLER])), base, windows)


def build_songs(archive, songs):
    """Each song at its old place, or behind the one before it when that reaches farther; when they do not fit, packed as
    short as possible."""
    windows = L.song_windows(archive)
    first, end = archive.starts[0], archive.starts[L.SONGS]
    for pack in (packing.pack, packing.pack_tight):
        packed, starts, at = [pack(d) for d in songs], [], first
        for i, p in enumerate(packed):
            at = max(at, archive.starts[i]) if pack is packing.pack else at
            starts.append(at)
            at += len(p)
        if at <= end:
            break
    else:
        raise SoundError("the packed songs take %d bytes more than their place in the ROM (%d), although all are packed as short as possible"
                         % (at - end, end - first))
    image = bytearray([L.FILLER]) * (end - archive.base)
    for i, (a, p) in enumerate(zip(starts, packed)):
        image[L.ENTRY * i:L.ENTRY * (i + 1)] = (a - archive.base).to_bytes(L.ENTRY, "little")
        image[a - archive.base:a - archive.base + len(p)] = p
    return _cut(image, archive.base, windows)


def build(rom, top, wanted):
    """-> {name of a built file: bytes}. Songs are packed only when the manifest has them."""
    songs, records = read_songs(top), read_samples(top)
    check_memory(songs, records, L.drums(rom))
    out = {"driver": driver.build(os.path.join(top, "program"), _read(os.path.join(top, "effects.txt")))}
    out.update(build_samples(rom, records))
    if "song_table" in wanted:
        out.update(build_songs(packing.Archive(rom), songs))
    return out
