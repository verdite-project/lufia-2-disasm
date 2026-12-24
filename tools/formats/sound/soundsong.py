"""A song: the unpacked block <-> text (docs/formats/sound.md, "Songs").

    song FIELD
    tick 89                 1/8000 s
    echo_delay 4
    samples 44 43           slots s0, s1 ...; then, behind `drums`, the drums whose samples it needs in own_memory
    own_memory              the samples lie where the common ones are
    track 0: p1 p2 p2+12
    track 6 drums: p7
    p1:
        volume=100 c4:24,20,100 e4 g4

A track is a list of patterns, with a number of half tones added. `as_next` instead of a list is one without a pattern:
the driver then reads on into the list of the next track and adds 127. Patterns are laid out in the order of the file.
"""
import re

from soundevents import NEXT, SoundError, fold, lines_of, note_name, note_number, read_events, write_events

TRACKS = 8
HEAD = 0x50                     # length of the head; the offsets count from its start
NAME, NAME_SIZE = 4, 12
VOICES, OWN_MEMORY, ECHO_DELAY, STARTS, SAMPLES = 0x10, 0x18, 0x19, 0x20, 0x30
SAMPLE_COUNT = 32
SONG_AT, SONG_END = 0x4400, 0x5800          # sound memory; the samples begin behind it
MAGIC = b"S2C"
WORD = re.compile(r"(p\w+?)(?:\+(\d+))?")


def decode(data, title=""):
    """The unpacked block -> text."""
    if len(data) < 2 + HEAD or data[0] | data[1] << 8 != len(data) - 2 or data[2:5] != MAGIC:
        raise SoundError("no song: length or mark are wrong")
    s = data[2:]
    if any(s[0x1A:0x20]) or s[OWN_MEMORY] not in (0, 0xFF):
        raise SoundError("bytes in the head that have no text form")
    name = s[NAME:NAME + NAME_SIZE].decode("ascii").rstrip()
    lines = ["// " + title] if title else []
    lines += ["song " + name, "tick %d" % s[3], "echo_delay %d" % s[ECHO_DELAY]]
    samples = list(s[SAMPLES:SAMPLES + SAMPLE_COUNT])
    used = samples[:samples.index(0xFF)] if 0xFF in samples else samples
    if any(b != 0xFF for b in samples[len(used):]):
        raise SoundError("samples behind the end of the list")
    plain = next((i for i, b in enumerate(used) if b & 0x80), len(used))
    if any(not b & 0x80 for b in used[plain:]):
        raise SoundError("a sample behind the drums")
    lines.append(" ".join(["samples"] + [str(b) for b in used[:plain]] + (["drums"] + [note_name(b & 0x7F) for b in used[plain:]] if used[plain:] else [])))
    if s[OWN_MEMORY]:
        lines.append("own_memory")
    lists, at, order = [], HEAD, []
    for t in range(TRACKS):
        start = s[STARTS + 2 * t] | s[STARTS + 2 * t + 1] << 8
        if s[VOICES + t] == 0xFF:
            if start != 0xFFFF:
                raise SoundError("track %d is not used and has an address" % t)
            continue
        if s[VOICES + t] & 0x7F != t or start != at:
            raise SoundError("track %d is not where it should be" % t)
        items = []
        while s[at] != 0xFF:            # the driver tests for the end behind a pattern only
            add = None
            if s[at] & 0x80:
                add = s[at] & 0x7F
                at += 1
            if s[at] & 0x80 or add == 0:
                raise SoundError("track %d: a transposition without a text form" % t)
            p = s[at] << 8 | s[at + 1]
            at += 2
            items.append((p, add))
        at += 1
        lists.append((t, s[VOICES + t] & 0x80, items))
    if lists and not lists[-1][2]:
        raise SoundError("the last track has no pattern")
    body = []
    while at < len(s):
        order.append(at)
        try:
            words, at = write_events(s, at, NEXT)
        except SoundError as e:
            raise SoundError("pattern at +$%X: %s" % (order[-1], e)) from None
        body.append(words)
    names = {p: "p%d" % (i + 1) for i, p in enumerate(order)}
    played = {p for _t, _d, items in lists for p, _add in items}
    if played - set(names):
        raise SoundError("pattern +$%X is in the middle of another" % min(played - set(names)))
    for t, drums, items in lists:
        words = [names[p] + ("+%d" % add if add else "") for p, add in items] or ["as_next"]
        lines += ["", "track %d%s:" % (t, " drums" if drums else "")] + fold(words)
    for p, words in zip(order, body):
        lines += ["", names[p] + ":" + ("" if p in played else "        // no track plays it")] + fold(words)
    return "\n".join(lines) + "\n"


def _value(words, where, low, high):
    if len(words) != 2 or not words[1].isdigit() or not low <= int(words[1]) <= high:
        raise SoundError("%s: want `%s` and a number from %d to %d" % (where, words[0], low, high))
    return int(words[1])


def _samples(words, where):
    plain, _, drums = " ".join(words).partition("drums")
    try:
        out = [int(w) for w in plain.split()]
    except ValueError:
        raise SoundError("%s: want sample numbers, then `drums` and notes" % where) from None
    if any(not 0 <= n < 0x80 for n in out):
        raise SoundError("%s: want sample numbers" % where)
    out += [0x80 | note_number(w) for w in drums.split()]
    if len(out) > SAMPLE_COUNT:
        raise SoundError("%s: %d samples, at most %d" % (where, len(out), SAMPLE_COUNT))
    return bytes(out)


def encode(text, name="song"):
    """Text -> the unpacked block."""
    title, tick, delay, samples, own = None, None, 0, b"", 0
    tracks, patterns, part = {}, {}, None           # part: the list of words that lines are added to
    for where, line in lines_of(text, name):
        words = line.split()
        head = re.fullmatch(r"track (\d)( drums)?:(.*)", line)
        start = re.fullmatch(r"(p\w+):(.*)", line)
        if head:
            t = int(head[1])
            if t >= TRACKS or t in tracks:
                raise SoundError("%s: tracks have the numbers 0 to %d, each once" % (where, TRACKS - 1))
            part = []
            tracks[t] = bool(head[2]), part
            part += [(where, w) for w in head[3].split()]
        elif start:
            if start[1] in patterns:
                raise SoundError("%s: a second pattern %s" % (where, start[1]))
            part = patterns[start[1]] = [(where, w) for w in start[2].split()]
        elif part is not None:
            part += [(where, w) for w in words]
        elif words[0] == "song":
            title = line[4:].strip()
            if not re.fullmatch(r"[ -~]{0,%d}" % NAME_SIZE, title):
                raise SoundError("%s: a name has at most %d plain letters" % (where, NAME_SIZE))
        elif words[0] == "tick":
            tick = _value(words, where, 1, 255)
        elif words[0] == "echo_delay":
            delay = _value(words, where, 0, 15)
        elif words[0] == "samples":
            samples = _samples(words[1:], where)
        elif words == ["own_memory"]:
            own = 0xFF
        else:
            raise SoundError("%s: want song, tick, echo_delay, samples, own_memory, a track or a pattern, not %r" % (where, words[0]))
    if title is None or tick is None:
        raise SoundError("%s: want `song` and `tick`" % name)
    # sizes first, then addresses
    lists = {}
    for t, (_drums, words) in tracks.items():
        lists[t] = items = []
        if [w for _p, w in words] == ["as_next"]:
            if t == max(tracks):
                raise SoundError("%s: no track follows track %d for `as_next`" % (name, t))
            continue
        if not words:
            raise SoundError("%s: track %d has no pattern" % (name, t))
        for where, w in words:
            m = WORD.fullmatch(w)
            if not m or m[1] not in patterns or not 0 <= int(m[2] or 0) < 0x7F:
                raise SoundError("%s: want names of patterns (p...) of this file, with +1 to +126 or without, not %r" % (where, w))
            items.append((m[1], int(m[2] or 0)))
    at, starts = HEAD, {}
    for t in sorted(lists):
        starts[t] = at
        at += sum(3 if add else 2 for _p, add in lists[t]) + 1
    places, body = {}, bytearray()
    for p, words in patterns.items():
        places[p] = at + len(body)
        try:
            body += read_events([w for _where, w in words], NEXT)
        except SoundError as e:
            raise SoundError("%s, %s: %s" % (words[0][0].rpartition(":")[0] if words else name, p, e)) from None
    size = at + len(body)
    if size > SONG_END - SONG_AT:
        raise SoundError("%s: the song has %d bytes, %d more than sound memory has for one" % (name, size, size - (SONG_END - SONG_AT)))
    head = bytearray(MAGIC + bytes([tick]) + title.ljust(NAME_SIZE).encode("ascii"))
    head += bytes((t | (0x80 if tracks[t][0] else 0)) if t in tracks else 0xFF for t in range(TRACKS))
    head += bytes([own, delay, 0, 0, 0, 0, 0, 0])
    for t in range(TRACKS):
        head += starts.get(t, 0xFFFF).to_bytes(2, "little")
    head += samples.ljust(SAMPLE_COUNT, b"\xFF")
    for t in sorted(lists):
        for p, add in lists[t]:
            head += (bytes([0x80 | add]) if add else b"") + places[p].to_bytes(2, "big")
        head.append(0xFF)
    out = bytes(head) + bytes(body)
    return len(out).to_bytes(2, "little") + out
