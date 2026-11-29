# PS1 link: the PocketStation in a PlayStation emulator's memory card slot

On real hardware a PocketStation is a memory card with a computer in it. When it is in the slot, the PlayStation talks to that computer byte by byte, and the PocketStation's own BIOS answers. That is how games read and write saves on it, download mini-games to it, and use the PocketStation-only commands (set the clock, run a program, exchange data with a mini-game that is running).

This folder connects the two emulators the same way:

```
 PCSX-ReARMed (PlayStation)                         Web PocketStation (this project)
 game ── memory card slot 1 ── hook ── retro.py ── pkbridge.mjs ── docked emulator running the real BIOS
                               one byte out, one byte and /ACK back
```

Nothing here fakes the card protocol. Every byte the game sends goes to the emulated PocketStation's memory card port, and the reply comes from the PocketStation BIOS (or from the mini-game that is running on it).

**No BIOS, no games, no disc images and no memory cards are included.** You need your own PocketStation BIOS dump and your own PlayStation disc image.

## What is in this folder

| File | What it is |
|---|---|
| `pcsx_rearmed-sio-ext-hook.patch` | A small change to PCSX-ReARMed (about 30 lines in one file) that lets a memory card slot be served by another program. |
| `pkbridge.mjs` | The PocketStation side. Runs the emulator from `web/core`, docked, and answers requests on stdin/stdout. |
| `retro.py` | The PlayStation side. A small libretro front-end in Python with no window and no sound, for scripts and tests. It loads the patched core, starts `pkbridge.mjs` and joins the two. |
| `example.py` | Runs a disc for a while with the PocketStation docked, then saves both screens and the memory card. |
| `selftest.py` | Checks the PocketStation side on its own, with no PlayStation emulator. |

## You need

* Linux (the only system this was tried on), Python 3 and Node.js (tried with version 24).
* A C compiler and `make`, to build PCSX-ReARMed.
* Your own PocketStation BIOS dump (16 KB, for example `J110.bin`).
* Your own PlayStation disc image for a game that uses the PocketStation.
* Optional: your own PlayStation BIOS. Without one the core uses its built-in replacement, which is enough for many games.

## 1. Check the PocketStation side

From the top folder of this project:

```bash
python3 link/selftest.py path/to/J110.bin
```

It should print ten lines that start with `ok` and then `all passed`. This reads, identifies and writes a blank card through the same requests the PlayStation side uses.

## 2. Build the patched PCSX-ReARMed core

```bash
git clone --recursive https://github.com/libretro/pcsx_rearmed.git
cd pcsx_rearmed
git apply path/to/web-pocketstation/link/pcsx_rearmed-sio-ext-hook.patch
make -f Makefile.libretro -j4
```

The result is `pcsx_rearmed_libretro.so` in that folder. The patch was made against commit `7b0e8f8` (29 October 2026). If a newer PCSX-ReARMed refuses the patch, run `git checkout 7b0e8f8` first and apply it again.

The patched core behaves like the normal one until a program sets the hook, so it can replace your usual core. RetroArch and other front-ends do not know about the hook; only `retro.py` uses it.

## 3. Run a game with the PocketStation docked

```bash
python3 link/example.py \
    --core path/to/pcsx_rearmed_libretro.so \
    --disc path/to/game.cue \
    --bios path/to/J110.bin \
    --card path/to/card.mcd \
    --frames 1800 --out link-out
```

Leave `--card` out to start with a blank card. No window opens. After 1800 frames (30 seconds of game time) it writes three files into `link-out/`:

* `ps1.png`: the PlayStation screen
* `pocketstation.png`: the PocketStation screen
* `card.mcd`: the memory card as the PocketStation holds it now

It also prints how many memory card transfers the PocketStation answered. If that number is 0, the game did not look at slot 1 in that time; run more frames, or press buttons with `--press start,circle`.

To put your own PlayStation BIOS in, copy it into `link-out/system/` (or the folder you give with `--system`).

## Using it from your own script

```python
import sys; sys.path.insert(0, 'link')
from retro import Retro, PocketStation

pk = PocketStation(bios='J110.bin', card='card.mcd')
r = Retro(core='pcsx_rearmed_libretro.so', disc='game.cue', system_dir='system', pocketstation=pk)
r.run(600)              # frames; the PocketStation's clock advances with them
r.tap('circle')         # pad: cross circle square triangle start select up down left right l1 r1 l2 r2
r.shot('ps1.png')
pk.buttons(1)           # hold the PocketStation's action button
r.run(10); pk.buttons(0)
pk.shot('pocketstation.png')
r.save('point.state')   # PlayStation state, plus point.state.pk for the PocketStation
open('card-after.mcd', 'wb').write(pk.card())
```

`pk.log = []` records every byte of every transfer, which is the quickest way to see what a game says to the PocketStation.

## How the pieces talk

**The hook (in the patch).** The patched core exports a table `retro_sio_ext_hook[2]`, one entry per memory card slot. While an entry is set, each byte of a memory card transfer on that slot is passed to it:

```c
int hook(int port, int byte, int first);
```

`first` is 1 for the 81h byte that starts a transfer, 0 for the bytes after it, and -1 when the PlayStation lets go of the slot. The hook returns the byte the device sends back, plus 100h if the device pulled /ACK (it wants another byte). Game pads are not affected.

**The bridge (`pkbridge.mjs`).** One request per line of the table at the top of that file: a transfer byte, end of transfer, let time pass, buttons, dock or undock, read the screen, read the card, save and load state. The same requests could be sent by any other program; `retro.py` is only one user.

**Timing.** The two emulators run in step, not in real time. The PlayStation waits for each reply byte, and after every PlayStation frame the PocketStation runs for one sixtieth of a second. That has been enough for the games it was used with, but it is not a cycle-accurate model of the serial line.

## Limits

* Slot 1 only. Slot 2 has a hook entry too, but nothing here sets it and it has not been tried.
* The infrared port is not connected to anything.
* The PocketStation side is the JavaScript core. The C++ core in `esp32/` has the same docking and memory card port calls (`dock`, `comByte`, `comEnd`, and `comSelect`/`comPut`/`comDeselect` for real-time use), but no bridge is written for it here.
* Only PCSX-ReARMed is patched. Other PlayStation emulators would need their own small hook.

## Licence

`pkbridge.mjs`, `retro.py`, `example.py` and `selftest.py` are part of Web PocketStation: GNU General Public License, version 3 or later (see `LICENSE` in the top folder).

`pcsx_rearmed-sio-ext-hook.patch` changes a PCSX-ReARMed file that is under the GNU General Public License, version 2 or later, and the patch is offered under those same terms so that PCSX-ReARMed can take it. No PCSX-ReARMed source is copied into this project apart from the few unchanged lines a patch needs around each change. If you pass on a core you built with the patch, the GPL asks you to offer its source, patch included.
