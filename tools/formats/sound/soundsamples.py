"""Samples <-> WAV.

A sample is edited as a WAV file (16-bit, mono): the values the sound chip decodes, without its interpolation.
What the WAV cannot hold stands beside it in NN.blocks:

    envelope 15 7 7 20      attack, decay, sustain level, sustain rate of the sound chip
    tuning 2.5              factor for the pitch; 1/256 is the smallest step
    loop 252                block of 16 values at which the sample goes on (no line: it ends)
    12.0 11.2 ...           for each block its shift and filter

or only the word `empty`: a number without a sample, which has no WAV.

Where several nibbles decode to the same values and the ROM does not have the one the encoder would take, the 16
nibbles follow behind a colon. Encoding uses the shift and filter of the text as long as they give exactly the
values of the WAV, and otherwise tries all of them and takes the nearest. An unedited sample gives the bytes of the
ROM; there is no way around the encoder.
"""
import os
import struct
import wave

from soundevents import SoundError

BLOCK = 9
VALUES = 16
RATE = 32000            # of the WAV: the sound chip plays a sample so at the pitch $1000


def _signed(n):
    return n - 16 if n > 7 else n


def _predict(filt, p1, p2):
    """p1, p2: the last two values, halved (15 bits)."""
    if filt == 0:
        return 0
    if filt == 1:
        return p1 + (-p1 >> 4)
    if filt == 2:
        return p1 * 2 + (-(p1 * 3) >> 5) - p2 + (p2 >> 4)
    return p1 * 2 + (-(p1 * 13) >> 6) - p2 + (p2 * 3 >> 4)


def _value(n, shift, pred):
    s = (n << shift) >> 1 if shift <= 12 else (-2048 if n < 0 else 0)
    s = max(-32768, min(32767, s + pred)) * 2 & 0xFFFF
    return s - 65536 if s & 0x8000 else s


ORDER = sorted(range(-8, 8), key=lambda n: (abs(n), n < 0))          # among equals: the smallest


def _exact(want, shift, filt, p1, p2, hint=None):
    """The nibbles that decode to exactly these values, or None."""
    out, mask = [], (1 << shift) - 1
    for k, v in enumerate(want):
        pred = _predict(filt, p1 >> 1, p2 >> 1)
        if hint is not None:
            n = hint[k] if _value(hint[k], shift, pred) == v else None
        else:
            # without clipping there is only one nibble, and it can be calculated
            far = ((v >> 1) - pred) * 2
            n = far >> shift
            if not (0 < shift <= 12 and -16000 < pred < 16000 and not far & mask and -8 <= n <= 7):
                n = next((n for n in ORDER if _value(n, shift, pred) == v), None)
        if n is None:
            return None
        out.append(n)
        p2, p1 = p1, v
    return out


def _nearest(want, p1, p2, first):
    """(shift, filter, nibbles, last two values) with the smallest error."""
    best = None
    for filt in (0,) if first else (0, 1, 2, 3):      # nothing comes before the first block
        for shift in range(13):
            a1, a2, err, nibs = p1, p2, 0, []
            for v in want:
                pred = _predict(filt, a1 >> 1, a2 >> 1)
                guess = ((v >> 1) - pred) * 2 >> shift
                n = min((max(-8, min(7, g)) for g in (guess, guess + 1)), key=lambda g: abs(_value(g, shift, pred) - v))
                got = _value(n, shift, pred)
                err += (got - v) ** 2
                nibs.append(n)
                a2, a1 = a1, got
                if best is not None and err >= best[0]:
                    break
            else:
                best = (err, shift, filt, nibs, a1, a2)
    return best[1:]


def decode(data):
    """BRR -> (values, loop bit, which all blocks have or none, [(shift, filter, nibbles or None)])."""
    if len(data) % BLOCK or not data:
        raise SoundError("length %d is no multiple of %d" % (len(data), BLOCK))
    pcm, heads, p1, p2, bits = [], [], 0, 0, []
    for i in range(0, len(data), BLOCK):
        h = data[i]
        if h & 1 != (i + BLOCK == len(data)):
            raise SoundError("block %d: the end bit is not where the sample ends" % (i // BLOCK))
        bits.append(h >> 1 & 1)
        shift, filt = h >> 4, h >> 2 & 3
        nibs = [_signed(b >> s & 15) for b in data[i + 1:i + BLOCK] for s in (4, 0)]
        vals, a1, a2 = [], p1, p2
        for n in nibs:
            v = _value(n, shift, _predict(filt, a1 >> 1, a2 >> 1))
            vals.append(v)
            a2, a1 = a1, v
        heads.append((shift, filt, None if _exact(vals, shift, filt, p1, p2) == nibs else nibs))
        pcm += vals
        p1, p2 = a1, a2
    if any(bits) != all(bits):
        raise SoundError("loop bits in some blocks only")
    return pcm, bits[0], heads


def encode(pcm, looped, heads):
    """-> (BRR, number of blocks that are not exactly the values asked for)."""
    pcm = list(pcm) + [0] * (-len(pcm) % VALUES)
    if not pcm:
        raise SoundError("the sample is empty")
    out, p1, p2, changed = bytearray(), 0, 0, 0
    count = len(pcm) // VALUES
    for b in range(count):
        want = pcm[VALUES * b:VALUES * b + VALUES]
        got = None
        if b < len(heads):
            shift, filt, hint = heads[b]
            got = (hint and _exact(want, shift, filt, p1, p2, hint)) or _exact(want, shift, filt, p1, p2)
        if got:
            p1, p2 = want[-1], want[-2]
        else:
            shift, filt, got, p1, p2 = _nearest(want, p1, p2, b == 0)
            changed += 1
        last = b == count - 1
        out.append(shift << 4 | filt << 2 | (2 if looped else 0) | last)
        out += bytes((got[k] & 15) << 4 | got[k + 1] & 15 for k in range(0, VALUES, 2))
    return bytes(out), changed


# ---------------------------------------------------------------------------------- files
HEAD = 8                                    # length, loop point, envelope, tuning
EMPTY = bytes([HEAD]) + bytes(HEAD - 1)     # the driver takes 8 bytes behind it for the sample; nothing plays it


def write_files(path, record):
    """path without extension; record: head and blocks."""
    size, loop = struct.unpack_from("<HH", record)
    if record == EMPTY:
        text = "empty\n"
    else:
        if size != len(record) - HEAD or not record[4] & 0x80:
            raise SoundError("length or envelope are not as expected")
        pcm, looped, heads = decode(record[HEAD:])
        if loop % BLOCK or looped != (loop < size) or loop > size:
            raise SoundError("loop point at +%d" % loop)
        with wave.open(path + ".wav", "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(struct.pack("<%dh" % len(pcm), *pcm))
        lines = ["envelope %d %d %d %d" % (record[4] & 15, record[4] >> 4 & 7, record[5] >> 5, record[5] & 31),
                 "tuning %s" % (record[6] + record[7] / 256)]
        if looped:
            lines.append("loop %d" % (loop // BLOCK))
        words = ["%d.%d%s" % (s, f, "" if n is None else ":" + "".join("%X" % (v & 15) for v in n)) for s, f, n in heads]
        lines += [" ".join(words[i:i + 16]) for i in range(0, len(words), 16)]
        text = "\n".join(lines) + "\n"
    with open(path + ".blocks", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _read_text(name, text):
    """-> ({word: values}, heads)."""
    counts, values, heads, k, t = {"envelope": 4, "tuning": 1, "loop": 1}, {}, [], 0, text.split()
    while k < len(t):
        v = t[k]
        k += 1
        try:
            if v in counts:
                if v in values or k + counts[v] > len(t):
                    raise ValueError
                values[v] = [(float if v == "tuning" else int)(x) for x in t[k:k + counts[v]]]
                k += counts[v]
                continue
            head, _, nibs = v.partition(":")
            shift, filt = (int(x) for x in head.split("."))
            if not (0 <= shift < 16 and 0 <= filt < 4 and len(nibs) in (0, VALUES)):
                raise ValueError
            heads.append((shift, filt, [_signed(int(c, 16)) for c in nibs] or None))
        except ValueError:
            raise SoundError("%s: at %r: want envelope, tuning, loop or shift.filter[:16 nibbles]" % (name, v)) from None
    limits = (15, 7, 7, 31)
    if "envelope" not in values or not all(0 <= x <= m for x, m in zip(values["envelope"], limits)):
        raise SoundError("%s: want `envelope` with four numbers up to 15, 7, 7 and 31" % name)
    if "tuning" not in values or not 0 <= values["tuning"][0] < 256:
        raise SoundError("%s: want `tuning` with a number from 0 to 255.996" % name)
    return values, heads


def read_files(path):
    """-> (head and blocks, changed blocks)."""
    with open(path + ".blocks", encoding="utf-8") as f:
        text = f.read()
    if text.split() == ["empty"]:
        if os.path.isfile(path + ".wav"):
            raise SoundError("%s.blocks says `empty`, but there is a WAV: it needs `envelope` and `tuning`" % path)
        return EMPTY, 0
    values, heads = _read_text(path + ".blocks", text)
    try:
        with wave.open(path + ".wav", "rb") as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2:
                raise SoundError("%s.wav: want 16-bit mono" % path)
            raw = w.readframes(w.getnframes())
    except OSError:
        raise SoundError("%s.wav is missing" % path) from None
    except (wave.Error, EOFError) as e:
        raise SoundError("%s.wav: %s" % (path, e)) from None
    try:
        data, changed = encode(struct.unpack("<%dh" % (len(raw) // 2), raw), "loop" in values, heads)
    except SoundError as e:
        raise SoundError("%s: %s" % (path, e)) from None
    loop = values["loop"][0] * BLOCK if "loop" in values else len(data)
    if "loop" in values and not 0 <= loop < len(data):
        raise SoundError("%s.blocks: loop %d: the sample has %d blocks" % (path, values["loop"][0], len(data) // BLOCK))
    if len(data) > 0xFFFF:
        raise SoundError("%s.wav is too long" % path)
    a, d, level, rate = values["envelope"]
    tuning = min(0xFFFF, round(values["tuning"][0] * 256))
    return struct.pack("<HH", len(data), loop) + bytes([0x80 | d << 4 | a, level << 5 | rate, tuning >> 8, tuning & 0xFF]) + data, changed
