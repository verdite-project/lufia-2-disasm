"""What the main CPU orders from the sound CPU, and what that plays, from a run in the emulator without window or sound.

    python tools/formats/sound/portlog.py ROM INPUTS.inp [--frames N] [--notes [VOICE]] [--count] [--no-frames]
    python tools/formats/sound/portlog.py ROM INPUTS.inp --memory FRAME      compares sound memory with the program in the ROM

One line for each command of Sound_SendCommand: frame, command, ports 0 and 1. A song or an effect has a line of its own in
front: its number and the address behind the call. `--notes` adds a line for each key-on: voice of the sound chip, slot of
the sample, pitch register, volumes. `--count` prints only sums; `--no-frames` leaves the frames out, to compare two games
that do not need the same time.

A moved ROM works too, by the shift-map.tsv beside it. Its addresses are printed as they are there.
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(os.path.dirname(HERE)), os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import sounddriver as driver        # noqa: E402
import soundlayout as L             # noqa: E402
from snesdis import profile         # noqa: E402

ROOT = profile.current().root
SEND, SEND_END = 0x8099FD, 0x809A0A                 # Sound_SendCommand
ENTRIES = {0x8093FE: "Sound_PlaySong", 0x80969F: "Sound_PlaySongFadeIn", 0x80953B: "Sound_PlayEffect"}

LUA = """
local out = assert(io.open("%s", "w"))
local frame, dsp, regs, port = 0, 0, {}, {0, 0, 0, 0}
for i = 0, 127 do regs[i] = 0 end
local function read(a) return emu.read(a, emu.memType.snesMemory) end
emu.addMemoryCallback(function(address, value)
  local lo = address & 0xFFFF
  if lo < 0x2140 or lo > 0x2143 or (address & 0x400000) ~= 0 then return end
  port[lo - 0x213F] = value
  if lo ~= 0x2143 then return end
  local s = emu.getState()
  local pc = (s["cpu.k"] << 16) | s["cpu.pc"]
  if pc < %d or pc >= %d then return end
  out:write(string.format("C %%d %%d %%d %%d\\n", frame, value, port[1], port[2]))
end, emu.callbackType.write, 0x000000, 0xBFFFFF)
for _, entry in ipairs({%s}) do
  emu.addMemoryCallback(function(address)
    local s = emu.getState()
    local p = s["cpu.sp"]
    out:write(string.format("E %%d %%d %%d %%d\\n", frame, address, s["cpu.a"] & 0xFF, read(p + 1) | read(p + 2) << 8 | read(p + 3) << 16))
  end, emu.callbackType.exec, entry, entry)
end
emu.addMemoryCallback(function(address, value)
  if address == 0xF2 then dsp = value & 0x7F return end
  if dsp > 127 then return end
  regs[dsp] = value
  if dsp ~= 0x4C or value == 0 then return end
  for v = 0, 7 do
    if value & (1 << v) ~= 0 then
      local r = v * 16
      out:write(string.format("K %%d %%d %%d %%d %%d %%d\\n", frame, v, regs[r + 4], regs[r + 2] | regs[r + 3] << 8, regs[r], regs[r + 1]))
    end
  end
end, emu.callbackType.write, 0xF2, 0xF3, emu.cpuType.spc, emu.memType.spcMemory)
emu.addEventCallback(function()
  frame = frame + 1
  if frame ~= %d then return end
  local t = {}
  for i = 0, 0xFFFF do t[#t + 1] = string.format("%%02X", emu.read(i, emu.memType.spcMemory)) end
  out:write("M " .. table.concat(t) .. "\\n")
end, emu.eventType.endFrame)
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
"""


def moved(rom):
    """Function: address of an instruction in the original -> its address in this ROM."""
    path = os.path.join(os.path.dirname(os.path.abspath(rom)), "shift-map.tsv")
    pieces = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.startswith("#") and line.strip():
                    pieces.append([int(x.replace(":", ""), 16) for x in line.split()[:3]])

    def forth(address):
        for a, b, new in pieces:
            if a <= address < b:
                return new + address - a
        return address
    return forth


def record(rom, inputs, frames, log, home, memory=0):
    """Plays the ROM and writes the log."""
    from snesdis.emu import inputs as inp
    from snesdis.emu import mesen
    src = inp.InputSource.from_file(inputs)
    forth = moved(rom)

    def pad():
        return inp.mask_to_names(src.next(None)[0] or 0)
    if os.path.isfile(log):
        os.remove(log)               # a script that does not start must not leave the log of the last run
    m = mesen.Mesen(home)
    m.load(os.path.abspath(rom))
    m.load_script("ports", LUA % (log.replace("\\", "/"), forth(SEND), forth(SEND_END - 1) + 1, ", ".join(str(forth(a)) for a in ENTRIES), memory))

    def on_frame(m_, _f):
        m_.set_input(pad())
        return False
    m.set_input(pad())
    m.run(on_frame, frames or src.total_frames(), timeout=600)
    m.close()


def commands():
    """{number: name} from the constants of the database, the one place that has them."""
    out = {}
    with open(os.path.join(ROOT, "db", "modules", "sound", "consts.txt"), encoding="utf-8") as f:
        for line in f:
            t = line.split()
            if len(t) >= 2 and t[0].startswith("SND_"):
                out[int(t[1].lstrip("$"), 16)] = t[0]
    return out


def compare_memory(rom, dump):
    """Sound memory against the blocks of the ROM -> number of different bytes."""
    with open(rom, "rb") as f:
        blocks, _start, _end = driver.read_blocks(f.read(), L.offset(moved(rom)(L.DRIVER)))
    bad = 0
    for at, data in blocks:
        wrong = [i for i, b in enumerate(data) if dump[at + i] != b]
        print("sound memory $%04X-$%04X: %d of %d bytes as in the ROM%s" % (at, at + len(data) - 1, len(data) - len(wrong), len(data),
                                                                          ", the first other one at $%04X" % (at + wrong[0]) if wrong else ""))
        bad += len(wrong)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom")
    ap.add_argument("inputs")
    ap.add_argument("--frames", type=int)
    ap.add_argument("--notes", nargs="?", const="all", metavar="VOICE")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--no-frames", action="store_true")
    ap.add_argument("--memory", type=int, default=0, metavar="FRAME")
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "emu", "portlog"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    log = os.path.join(a.out, "ports.txt")
    record(a.rom, a.inputs, max(a.frames or 0, a.memory + 1) if a.memory else a.frames, log, os.path.join(a.out, "home"), a.memory)
    names, back = commands(), {moved(a.rom)(k): v for k, v in ENTRIES.items()}
    count, dump = collections.Counter(), b""
    with open(log, encoding="utf-8") as f:
        for line in f:
            kind, *t = line.split()
            if kind == "M":
                dump = bytes.fromhex(t[0])
                continue
            t = [int(x) for x in t]
            stamp = "" if a.no_frames else "%6d  " % t[0]
            if kind == "K":
                count["notes"] += 1
                if not a.count and a.notes in ("all", str(t[1])):
                    print("%s        voice %d  slot %d  pitch $%04X  volume $%02X $%02X" % (stamp, t[1], t[2], t[3], t[4], t[5]))
                continue
            if kind == "E":
                what = "%s %d" % (back.get(t[1], "$%06X" % t[1]), t[2])
                count[what] += 1
                ret = t[3] + 1
                text = "%s  from %02X:%04X" % (what, ret >> 16, ret & 0xFFFF)
            else:
                what = names.get(t[1], "$%02X" % t[1])
                count[what] += 1
                text = "        %s $%02X $%02X" % (what, t[2], t[3])
            if not a.count:
                print(stamp + text)
    if a.count:
        for k, v in sorted(count.items()):
            print("%6d  %s" % (v, k))
    if a.memory:
        return int(not dump or bool(compare_memory(a.rom, dump)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
