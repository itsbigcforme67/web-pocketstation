#!/usr/bin/env python3
# Web PocketStation - Copyright (C) 2026 the Web PocketStation authors.
# Free software under the GNU General Public License, version 3 or later; see LICENSE. No warranty.
"""Run a PlayStation game with the emulated PocketStation in memory card slot 1.

No window opens. The game runs for a number of frames, then this saves a picture of the
PlayStation screen, a picture of the PocketStation screen and the memory card as it is now.

    python3 link/example.py --core pcsx_rearmed_libretro.so --disc game.cue \\
        --bios J110.bin --card card.mcd --frames 1800 --out out

You bring the core (built with the patch in this folder), the disc image, the PocketStation
BIOS and, if you want one, a memory card image. None of them are part of this project.
"""
import argparse, os
from retro import Retro, PocketStation

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--core', required=True, help='patched pcsx_rearmed_libretro.so')
ap.add_argument('--disc', required=True, help='PlayStation disc image (.cue)')
ap.add_argument('--bios', required=True, help='PocketStation BIOS dump (16 KB)')
ap.add_argument('--card', help='memory card image to dock (default: a blank card)')
ap.add_argument('--system', help='folder for the core\'s system and save files (default: OUT/system)')
ap.add_argument('--frames', type=int, default=1800, help='frames to run, 60 per second (default 1800)')
ap.add_argument('--press', default='', help='pad buttons to tap along the way, e.g. "start,circle,circle"')
ap.add_argument('--out', default='link-out', help='folder for the results (default link-out)')
a = ap.parse_args()

os.makedirs(a.out, exist_ok=True)
pk = PocketStation(bios=a.bios, card=a.card)
r = Retro(core=a.core, disc=a.disc, system_dir=a.system or os.path.join(a.out, 'system'), pocketstation=pk)
presses = [p for p in a.press.split(',') if p]
step = a.frames // (len(presses) + 1)
for p in presses:
    r.run(step)
    r.tap(p)
r.run(max(0, a.frames - step * len(presses)))

r.shot(os.path.join(a.out, 'ps1.png'))
pk.shot(os.path.join(a.out, 'pocketstation.png'))
with open(os.path.join(a.out, 'card.mcd'), 'wb') as f:
    f.write(pk.card())
print('memory card transfers answered by the PocketStation:', pk.transfers)
print('wrote ps1.png, pocketstation.png and card.mcd in', a.out)
pk.close()
