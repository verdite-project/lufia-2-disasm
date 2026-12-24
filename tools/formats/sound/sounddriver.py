"""The program of the sound CPU: ROM -> source, source and effects -> ROM.

The main CPU sends a list of blocks (length, address, bytes; length 0 ends it, and its address is where the program
starts): the code before the variables, then the effects with the code behind them. The source is made from the ROM and
driver.map when the assets are extracted, and is then an asset like the others. The effects in it come from effects.txt.
"""
import os
import shutil
import tempfile

import soundeffects as effects
import soundlayout as L
from snesdis.spc700 import asm, gensrc
from soundevents import SoundError

HERE = os.path.dirname(os.path.abspath(__file__))
AUTOMATIC = ("sub_", "loc_", "data_")
SONG = 0x4400                       # sound memory behind the program: the song
VARIABLES, EFFECTS = "orderLow", "Effect_Table"         # the first of each; the variables are not sent
DATA = "effects_data.s"


def read_blocks(rom, at):
    """-> ([(address, bytes)], start address, offset behind the list)."""
    out = []
    while True:
        n, dest = rom[at] | rom[at + 1] << 8, rom[at + 2] | rom[at + 3] << 8
        at += 4
        if n == 0:
            return out, dest, at
        out.append((dest, rom[at:at + n]))
        at += n


def _effect_source(data):
    return "".join("        .byte %s\n" % ", ".join("$%02X" % b for b in data[i:i + 16]) for i in range(0, len(data), 16))


def extract(rom, outdir):
    """Writes the source -> text of the effects."""
    blocks, _start, end = read_blocks(rom, L.offset(L.DRIVER))
    if len(blocks) != 2 or end != L.offset(L.DRIVER_END):
        raise SoundError("the program of the sound CPU has another form than expected")
    (a, first), (b, second) = blocks
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    shutil.copy(os.path.join(HERE, "spc700.inc"), outdir)
    labels, locs = gensrc.write(first + bytes(b - a - len(first)) + second, gensrc.Map(os.path.join(HERE, "driver.map")), outdir)
    auto = [n for n in list(labels.values()) + list(locs.values()) if n.lstrip("@").startswith(AUTOMATIC)]
    if auto:
        raise SoundError("driver.map lacks names for %s" % ", ".join(auto))
    path = os.path.join(outdir, "effects.s")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    syms = _assemble(outdir)[2]
    data = second[syms[EFFECTS] - b:syms["Song_Start"] - b]
    head = text.index(EFFECTS + ":")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:head] + EFFECTS + ':\n        .include "%s"       ; made from effects.txt by the build\n' % DATA)
    return effects.decode(data)


def _assemble(srcdir):
    try:
        return asm.assemble(os.path.join(srcdir, "driver.s"))
    except asm.AsmError as e:
        raise SoundError("sound CPU: %s" % e) from None


def build(srcdir, effect_text):
    """-> the list of blocks, as long as its place in the ROM."""
    data = effects.encode(effect_text)
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "program")
        shutil.copytree(srcdir, work)
        with open(os.path.join(work, DATA), "w", encoding="utf-8", newline="\n") as f:
            f.write(_effect_source(data))
        image, org, syms, _lst = _assemble(work)
    a, b, end = syms[VARIABLES], syms[EFFECTS], org + len(image)
    if end > SONG:
        raise SoundError("program and effects end at $%04X in sound memory, %d bytes behind the start of the song" % (end, end - SONG))
    if not org < a <= b:
        raise SoundError("sound CPU: want the variables between code and effects")
    out = b"".join(len(d).to_bytes(2, "little") + at.to_bytes(2, "little") + d for at, d in (
        (org, image[:a - org]), (b, image[b - org:]), (syms["Driver_Start"], b"")))
    room = L.DRIVER_END - L.DRIVER
    if len(out) > room:
        raise SoundError("program and effects take %d bytes, %d more than their place in the ROM; without the `left_over` lines "
                         "in effects.txt they are shorter" % (len(out), len(out) - room))
    return out + bytes([L.FILLER]) * (room - len(out))
