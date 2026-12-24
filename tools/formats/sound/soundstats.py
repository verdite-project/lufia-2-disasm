"""Counts of what the ROM holds (`cli.py stats`), for docs/formats/sound.md."""
import collections

import packing
import soundbuild as B
import sounddriver as driver
import soundeffects as effects
import soundevents as events
import soundlayout as L
import soundsamples as samples
import soundsong as song


def _count(words, into):
    for w in words:
        name = w.partition("=")[0]
        into["note" if ":" in w else "short note" if events.NOTE.fullmatch(w) else w if name in ("echo", "noise", "ring", "invert", "echo_invert") else name] += 1


def _words(text):
    return [w for _where, line in events.lines_of(text, "") for w in line.split()]


def show(rom):
    archive = packing.Archive(rom)
    blocks = [archive.block(i) for i in range(L.SONGS)]
    texts = [song.decode(d) for d in blocks]
    count, patterns, tracks, listed = collections.Counter(), 0, 0, 0
    for t in texts:
        part = None
        for _where, line in events.lines_of(t, ""):
            if line.startswith("track "):
                tracks, part = tracks + 1, "track"
            elif line.endswith(":"):
                patterns, part = patterns + 1, "pattern"
            elif part == "track":
                listed += len(line.split())
            elif part:
                _count(line.split(), count)
    sizes = [len(d) - 2 for d in blocks]
    room = song.SONG_END - song.SONG_AT
    print("songs: %d, of them without a track %d; tracks %d, patterns %d, played from %d places in the lists" % (
        L.SONGS, sum("track" not in t for t in texts), tracks, patterns, listed))
    print("song sizes: %d to %d bytes, sound memory has room for %d; unpacked %d, packed %d" % (
        min(sizes), max(sizes), room, sum(sizes) + 2 * len(sizes), archive.starts[L.SONGS] - archive.starts[0]))
    tight = sum(len(packing.pack_tight(d)) for d in blocks)
    print("room for longer songs when all are packed as short as possible: %d bytes" % (archive.starts[L.SONGS] - archive.starts[0] - tight))
    print("events of songs: " + ", ".join("%s %d" % x for x in count.most_common()))
    chunks, _start, _end = driver.read_blocks(rom, L.offset(L.DRIVER))
    at, data = chunks[1]
    print("program: sound memory $%04X-$%04X and $%04X-$%04X, %d bytes free until the song" % (
        chunks[0][0], chunks[0][0] + len(chunks[0][1]) - 1, at, at + len(data) - 1, driver.SONG - at - len(data)))
    # the effects end where the code of the song begins
    size = 0x3560 - at
    text = effects.decode(data[:size])
    lines = [line for _where, line in events.lines_of(text, "")]
    count = collections.Counter()
    _count([w for x in lines if x.split()[0] not in ("effect", "voice", "left_over") for w in x.split()], count)
    voices = [sum(1 for x in part.split("\n") if x.startswith("voice")) for part in text.split("effect ")[1:]]
    print("effects: %d, tracks %d, bytes %d, of them left over %d; with 1 to 8 voices: %s" % (
        effects.EFFECTS, sum(voices), size, sum(len(x.split()) - 1 for x in lines if x.startswith("left_over")),
        " ".join(str(voices.count(n)) for n in range(1, 9))))
    print("events of effects: " + ", ".join("%s %d" % x for x in count.most_common()))
    starts = L.sample_starts(rom)
    records = [rom[starts[i]:starts[i + 1]] for i in range(L.SAMPLE_COUNT)]
    real = [r for r in records if r != samples.EMPTY]
    print("samples: %d numbers, %d with a sound, %d of them with a loop; %d bytes" % (
        len(records), len(real), sum(r[9 - 1] & 2 > 0 for r in real), starts[-1] - starts[0]))
    common = sum(r[0] | r[1] << 8 for r in records[:L.COMMON])
    ends = [B.memory_end(d, records, L.drums(rom)) for d in blocks]
    least = min(range(L.SONGS), key=lambda i: ends[i][1] - ends[i][0])
    print("sound memory: the common samples end at $%04X; free between samples and echo buffer: %d bytes or more (song %d), %d with song 0" % (
        song.SONG_END + common, ends[least][1] - ends[least][0], least, ends[0][1] - ends[0][0]))
