"""Events of a track, in songs and effects alike: bytes <-> text (docs/formats/sound.md, "Events").

    c4:24,20,100    note, ticks until the next event (1-256), ticks it sounds, velocity 0-127
    e4              the same as the event before, another note
    volume=90       a value; volume=90,6 waits 6 ticks before the next event
    wait=12  loop  again=4  again=forever  echo=on ...

A command of the driver that no text form covers, or a byte that would be lost, is an error: nothing is copied.
"""
import re


class SoundError(Exception):
    pass


NOTES = ("c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b")
SHORT_NOTES = 0x70              # the short form goes to $EF
SONG_SLOT = 0x20                # first slot for the samples of a song
SLOTS = 0x40
NEXT, END = 0xFD, 0xFE          # end of a pattern; end of the track
WAIT, LOOP, AGAIN, MORE = 0xF3, 0xFB, 0xFC, 0xFF
# events with a wait and a value
TIMED = {0xF0: "modulation", 0xF1: "volume", 0xF2: "pan", 0xF4: "tempo", 0xF6: "bend", 0xF7: "instrument"}
# $FF, number, value
VALUES = {0x00: "echo_delay", 0x01: "echo_feedback", 0x02: "echo_filter", 0x08: "attack", 0x09: "decay", 0x0A: "sustain_level",
          0x0B: "sustain_rate", 0x0C: "unused_gain", 0x0D: "echo_volume", 0x0E: "echo_volume_right", 0x0F: "echo_volume_left",
          0x10: "noise_clock", 0x15: "tremolo_depth", 0x16: "vibrato_depth", 0x17: "tremolo_rate", 0x18: "vibrato_rate"}
SIGNED = ("echo_feedback",)
LIMITS = {"volume": 127, "pan": 127, "echo_filter": 3, "echo_delay": 15, "attack": 15, "decay": 7, "sustain_level": 7, "sustain_rate": 31,
          "noise_clock": 31, "echo_volume": 127, "echo_volume_right": 127, "echo_volume_left": 127, "vibrato_depth": 127, "tremolo_depth": 127}
# the same without a value: its byte is 0 in the ROM
SWITCHES = {0x03: "echo=on", 0x04: "echo=off", 0x05: "nothing=5", 0x06: "nothing=6", 0x07: "nothing=7", 0x11: "noise=on", 0x12: "noise=off",
            0x13: "ring=on", 0x14: "ring=off", 0x19: "invert=left", 0x1A: "invert=right", 0x1B: "invert=none",
            0x1C: "echo_invert=left", 0x1D: "echo_invert=right", 0x1E: "echo_invert=none"}
TIMED_CODE = {n: c for c, n in TIMED.items()}
VALUE_CODE = {n: c for c, n in VALUES.items()}
SWITCH_CODE = {n: c for c, n in SWITCHES.items()}
NOTE = re.compile(r"([a-g]#?)(\d+)(?::(\d+),(\d+),(\d+))?")
LONGEST = 256                   # ticks; the byte is 0 then


def length(data, at):
    """Bytes of the event at data[at]."""
    c = data[at]
    return 4 if c < 0x80 else 1 if c < 0xF0 or c in (LOOP, NEXT, END) else 2 if c in (WAIT, AGAIN) else 3


def note_name(n):
    return "%s%d" % (NOTES[n % 12], n // 12)


def note_number(text):
    m = NOTE.fullmatch(text)
    if not m or m[3] or m[1] not in NOTES or NOTES.index(m[1]) + 12 * int(m[2]) > 127:
        raise SoundError("%r is no note from c0 to g10" % text)
    return NOTES.index(m[1]) + 12 * int(m[2])


def write_event(data, at):
    """Text of the event at data[at], which is not NEXT or END."""
    c = data[at]
    if c < 0x80:
        return "%s:%d,%d,%d" % (note_name(c), data[at + 1] or LONGEST, data[at + 2], data[at + 3])
    if c < 0xF0:
        return note_name(c & 0x7F)
    if c == LOOP:
        return "loop"
    if c == AGAIN:
        return "again=%s" % (data[at + 1] or "forever")
    if c == WAIT:
        return "wait=%d" % data[at + 1]
    if c == MORE:
        n, v = data[at + 1], data[at + 2]
        if n in SWITCHES and v == 0:
            return SWITCHES[n]
        if n in VALUES:
            text = "%s=%d" % (VALUES[n], v - 256 if VALUES[n] in SIGNED and v > 127 else v)
            if LIMITS.get(VALUES[n], 255) >= v or VALUES[n] in SIGNED:
                return text
        raise SoundError("event $FF $%02X $%02X" % (n, v))
    if c not in TIMED:
        raise SoundError("event $%02X, which damages another track" % c)
    wait, v = data[at + 1], data[at + 2]
    if v > LIMITS.get(TIMED[c], 255):
        raise SoundError("%s %d" % (TIMED[c], v))
    value = str(v)
    if TIMED[c] == "instrument" and v >= SONG_SLOT:
        value = "s%d" % (v - SONG_SLOT) if v < SLOTS else "$%02X" % v           # one effect has a slot that does not exist
    return "%s=%s%s" % (TIMED[c], value, ",%d" % wait if wait else "")


def _number(text, low, high, what):
    try:
        n = int(text[1:], 16) if text.startswith("$") else int(text)
    except ValueError:
        raise SoundError("%s: %r is no number" % (what, text)) from None
    if not low <= n <= high:
        raise SoundError("%s: %d is not between %d and %d" % (what, n, low, high))
    return n


def read_event(word):
    """Bytes of an event."""
    m = NOTE.fullmatch(word)
    if m:
        n = note_number(m[1] + m[2])
        if m[3] is None:
            if n >= SHORT_NOTES:
                raise SoundError("%s is too high for the short form: write %s:ticks,sound,velocity" % (word, word))
            return bytes([0x80 | n])
        return bytes([n, _number(m[3], 1, LONGEST, word) & 0xFF, _number(m[4], 0, 255, word), _number(m[5], 0, 127, word)])
    if word == "loop":
        return bytes([LOOP])
    if word in SWITCH_CODE:
        return bytes([MORE, SWITCH_CODE[word], 0])
    name, eq, value = word.partition("=")
    if eq and name == "wait":
        return bytes([WAIT, _number(value, 1, 255, name)])
    if eq and name == "again":
        return bytes([AGAIN, 0 if value == "forever" else _number(value, 1, 255, name)])
    if eq and name in VALUE_CODE:
        if name in SIGNED:
            return bytes([MORE, VALUE_CODE[name], _number(value, -128, 127, name) & 255])
        return bytes([MORE, VALUE_CODE[name], _number(value, 0, LIMITS.get(name, 255), name)])
    if eq and name in TIMED_CODE:
        value, comma, wait = value.partition(",")
        if name == "instrument" and value.startswith("s"):
            v = SONG_SLOT + _number(value[1:], 0, 31, name)
        elif name == "instrument" and value.startswith("$"):
            v = _number(value, 0, 255, name)
        else:
            v = _number(value, 1 if name == "tempo" else 0, SONG_SLOT - 1 if name == "instrument" else LIMITS.get(name, 255), name)
        return bytes([TIMED_CODE[name], _number(wait, 1, 255, name) if comma else 0, v])
    raise SoundError("%r is no event" % word)


def write_events(data, at, last):
    """-> (words, offset behind the events). `last`: the ending that needs no word, NEXT or END; the other one is `next` or `end`."""
    words = []
    while True:
        c = data[at]
        if c in (NEXT, END):
            if c != last:
                words.append("end" if c == END else "next")
            return words, at + 1
        words.append(write_event(data, at))
        at += length(data, at)


def read_events(words, last):
    out = bytearray()
    for i, w in enumerate(words):
        if w in ("end", "next"):
            if i != len(words) - 1:
                raise SoundError("something behind `%s`" % w)
            return bytes(out) + bytes([END if w == "end" else NEXT])
        out += read_event(w)
    return bytes(out) + bytes([last])


def fold(words, width=116, indent="    "):
    lines, row = [], indent
    for w in words:
        if len(row) + len(w) + 1 > width and row.strip():
            lines.append(row.rstrip())
            row = indent
        row += w + " "
    return lines + ([row.rstrip()] if row.strip() else [])


def lines_of(text, name):
    """[(place in the file for a message, line)] without comments and empty lines."""
    out = []
    for no, line in enumerate(text.split("\n"), 1):
        line = line.partition("//")[0].strip()
        if line:
            out.append(("%s:%d" % (name, no), line))
    return out
