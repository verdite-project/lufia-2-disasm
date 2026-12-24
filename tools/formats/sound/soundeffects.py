"""The effects: the table in the driver's image and what follows it <-> effects.txt.

    effect 12
    voice 5: volume=90 c4:12,10,100 e4
    voice 6: ...
    left_over 01 02 03 04

Tracks of effects have the events of songs (soundevents.py), without patterns. `left_over` are bytes behind a track
that nothing reads; the line can go, which makes room.
"""
import re

from soundevents import END, SoundError, fold, lines_of, read_events, write_events

EFFECTS = 143
VOICES = 8


def _word(d, a):
    return d[a] | d[a + 1] << 8


def _left_over(data):
    return "left_over " + " ".join("%02X" % b for b in data)


def decode(data):
    """data: from the table to the end of the last effect."""
    starts = [_word(data, 2 * i) for i in range(EFFECTS)] + [len(data)]
    if starts[0] != 2 * EFFECTS or starts != sorted(starts):
        raise SoundError("the effects do not lie behind their table in order")
    lines = []
    for i in range(EFFECTS):
        a, end = starts[i], starts[i + 1]
        n = data[a]
        voices = data[a + 1:a + 1 + n]
        at = a + 1 + 3 * n
        lines += ["effect %d" % i]
        for k, v in enumerate(voices):
            start = a + _word(data, a + 1 + n + 2 * k)
            if start > at and k:
                lines.append(_left_over(data[at:start]))
                at = start
            if start != at or v >= VOICES:
                raise SoundError("effect %d: track %d is not where it should be" % (i, k))
            try:
                words, at = write_events(data, at, END)
            except SoundError as e:
                raise SoundError("effect %d: %s" % (i, e)) from None
            lines += ["voice %d:" % v] + fold(words)
        if at > end:
            raise SoundError("effect %d runs into the next one" % i)
        if at < end:
            lines.append(_left_over(data[at:end]))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def encode(text, name="effects.txt"):
    effects, tracks, part, no = {}, None, None, None
    for where, line in lines_of(text, name):
        head = re.fullmatch(r"effect (\d+)", line)
        voice = re.fullmatch(r"voice (\d+):(.*)", line)
        if head:
            no = int(head[1])
            if no >= EFFECTS or no in effects:
                raise SoundError("%s: want the effects 0 to %d, each once" % (where, EFFECTS - 1))
            tracks, part = [], None
            effects[no] = tracks
        elif no is None:
            raise SoundError("%s: want `effect NUMBER` first" % where)
        elif voice:
            if int(voice[1]) >= VOICES or int(voice[1]) in [v for v, _w, _r, _p in tracks]:
                raise SoundError("%s: an effect has the voices 0 to %d, each at most once" % (where, VOICES - 1))
            part = voice[2].split()
            tracks.append((int(voice[1]), part, bytearray(), where))
        elif line.startswith("left_over") and tracks:
            try:
                tracks[-1][2].extend( bytes.fromhex(line[9:]))
            except ValueError:
                raise SoundError("%s: want bytes with two digits each" % where) from None
            part = None
        elif part is None:
            raise SoundError("%s: want `voice NUMBER:` before events" % where)
        else:
            part += line.split()
    missing = [i for i in range(EFFECTS) if i not in effects]
    if missing:
        raise SoundError("%s: effect %d is missing" % (name, missing[0]))
    table, body = bytearray(), bytearray()
    for i in range(EFFECTS):
        tracks = effects[i]
        table += (2 * EFFECTS + len(body)).to_bytes(2, "little")
        data = []
        for _v, words, rest, where in tracks:
            try:
                data.append(read_events(words, END) + rest)
            except SoundError as e:
                raise SoundError("%s, effect %d: %s" % (where, i, e)) from None
        at = 1 + 3 * len(tracks)
        body += bytes([len(tracks)] + [t[0] for t in tracks])
        for d in data:
            body += at.to_bytes(2, "little")
            at += len(d)
        body += b"".join(data)
        if 2 * EFFECTS + len(body) > 0xFFFF:
            raise SoundError("%s: more than 64 KB" % name)
    return bytes(table + body)
