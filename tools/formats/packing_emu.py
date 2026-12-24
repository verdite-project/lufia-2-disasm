"""Compare the unpacker of packing.py with the game's own, in the emulator.

    python tools/formats/packing_emu.py play [--inputs inputs/power_on.inp]
        play the original and look at work RAM each time the game has unpacked a block
    python tools/formats/packing_emu.py all
        every block, once to bank $7E and once to $7F: a copy of the ROM in which the first routine that Reset calls is
        replaced by a loop over all numbers; the unpacker and the blocks are the original's
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]

from snesdis import profile             # noqa: E402
from snesdis.c816 import to_off         # noqa: E402
import packing                          # noqa: E402

ROOT = profile.current().root
AFTER_ENTRY = 0x808EA1                  # the number is in $54, the destination in $60-$62
EXITS = (0x808F21, 0x808FC5)            # the block is complete, for bank $7E and bank $7F
FIRST_CALL = 0x809037                   # what Reset calls first

# number, destination, bytes written; then the bytes
LUA = """
local out = assert(io.open(OUT_PATH, "wb"))
local mem = emu.memType.snesWorkRam
local number, dest, direct
emu.addMemoryCallback(function()
  direct = emu.getState()["cpu.d"]
  number = emu.read16(direct + 0x54, mem)
  dest = emu.read16(direct + 0x60, mem) + (emu.read(direct + 0x62, mem) & 1) * 0x10000
end, emu.callbackType.exec, %d)
for _, at in ipairs({%d, %d}) do
  emu.addMemoryCallback(function()
    if not number then return end
    local size = (emu.read16(direct + 0x63, mem) - dest) & 0xFFFF
    local t = {}
    for i = 0, size - 1 do t[#t + 1] = string.char(emu.read(dest + i, mem)) end
    out:write(string.pack("<I4I4I4", number, dest, size), table.concat(t))
    number = nil
  end, emu.callbackType.exec, at)
end
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
""" % ((AFTER_ENTRY,) + EXITS)


def loop_program():
    """Unpack block after block to 7E:2000, then again to 7F:0000, then set $50 and wait."""
    code = bytearray()
    code += b"\x78\xC2\x30\xF4\x00\x00\x2B\x64\x50"                     # sei ; rep #$30 ; pea 0 ; pld ; stz $50
    for bank, low in ((0x7E, 0x2000), (0x7F, 0x0000)):
        code += b"\x64\x54"                                             # stz $54
        top = len(code)
        code += b"\xA9" + low.to_bytes(2, "little") + b"\x85\x60"       # lda #low ; sta $60
        code += b"\xE2\x20\xA9" + bytes([bank]) + b"\x85\x62"           # sep #$20 ; lda #bank ; sta $62
        code += b"\x22\x9D\x8E\x80\xC2\x20\xE6\x54\xA5\x54"             # jsl unpack ; rep #$20 ; inc $54 ; lda $54
        code += b"\xC9" + packing.BLOCKS.to_bytes(2, "little") + b"\x90"        # cmp #BLOCKS ; bcc top
        code += bytes([(top - len(code) - 1) & 0xFF])
    return bytes(code + b"\xE6\x50\x80\xFE")                            # inc $50 ; bra *


def run(rom, home, inputs, frames):
    from snesdis.emu import inputs as inp, mesen
    shutil.rmtree(home, ignore_errors=True)
    os.makedirs(home)
    path = os.path.join(home, "blocks.bin").replace("\\", "/")
    m = mesen.Mesen(home)
    m.load(rom)
    sid = m.load_script("unpacked", "OUT_PATH = %r\n" % path + LUA)
    if inputs:
        source = inp.InputSource.from_file(inputs)
        frames = frames or source.total_frames()
        ctx = type("Ctx", (), {})()
        ctx.m, ctx.frame, ctx.rom = m, 0, rom

        def on_frame(m, frame):
            ctx.frame = frame
            m.set_input(inp.mask_to_names(source.next(ctx)[0] or 0))
        on_frame(m, 0)
    else:
        def on_frame(m, frame):
            return bool(m.wram()[0x50])
    n = m.run(on_frame, frames, timeout=600)
    log = m.script_log(sid)
    m.remove_script(sid)
    m.close()
    faults = [line for line in log.splitlines() if line.strip() and not line.startswith(("Loading script", "Registered", "Script loaded"))]
    if faults:
        print("\n".join(faults))
    with open(path, "rb") as f:
        return f.read(), n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("play", "all"))
    ap.add_argument("--inputs", default="inputs/power_on.inp")
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--out", default="build/emu/packing")
    ap.add_argument("--list", action="store_true", help="print each block the game unpacked, in order")
    args = ap.parse_args(argv)
    home = os.path.join(ROOT, args.out, args.mode)
    image = profile.current().read_rom()
    archive = packing.Archive(image)
    if args.mode == "all":
        rom = bytearray(image)
        at, code = to_off(FIRST_CALL), loop_program()
        rom[at:at + len(code)] = code
        os.makedirs(home + "-rom", exist_ok=True)
        path = os.path.join(home + "-rom", "loop.sfc")
        with open(path, "wb") as f:
            f.write(rom)
        data, frames = run(path, home, None, args.frames or 20000)
    else:
        data, frames = run(profile.current().rom_path, home, os.path.join(ROOT, args.inputs), args.frames)
    seen, bad, calls, p = {}, 0, 0, 0
    while p < len(data):
        number, dest, size = (int.from_bytes(data[p + k:p + k + 4], "little") for k in (0, 4, 8))
        got = data[p + 12:p + 12 + size]
        p += 12 + size
        calls += 1
        seen.setdefault(number, set()).add(dest >> 16)
        good = number < packing.BLOCKS and got == archive.block(number)
        bad += not good
        if args.list or not good:
            print("%s block %d ($%03X) to %02X:%04X, %d bytes" % ("ok  " if good else "BAD ", number, number, 0x7E + (dest >> 16), dest & 0xFFFF, size))
    print("packing_emu %s: %d frames, %d calls, %d different blocks; %d call(s) left other bytes in RAM than packing.py gives" % (
        args.mode, frames, calls, len(seen), bad))
    wanted = args.mode == "play" or (len(seen) == packing.BLOCKS and all(len(b) == 2 for b in seen.values()))
    return 0 if calls and not bad and wanted else 1


if __name__ == "__main__":
    sys.exit(main())
