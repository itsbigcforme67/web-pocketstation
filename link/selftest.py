#!/usr/bin/env python3
# Web PocketStation - Copyright (C) 2026 the Web PocketStation authors.
# Free software under the GNU General Public License, version 3 or later; see LICENSE. No warranty.
"""Check the PocketStation side of the link without a PlayStation emulator.

Starts pkbridge.mjs with a blank card and talks to it the way a PlayStation does: read a
sector, ask for the card ID, write a sector and read it back. Needs Node.js and your own BIOS.

    python3 link/selftest.py path/to/J110.bin
"""
import sys
from retro import PocketStation

if len(sys.argv) != 2:
    sys.exit(__doc__)
pk = PocketStation(bios=sys.argv[1], date='2026-11-03T15:00')
failed = 0


def check(name, ok, detail=''):
    global failed
    failed += not ok
    print(('ok   ' if ok else 'FAIL ') + name + (': ' + detail if detail and not ok else ''))


def read_sector(n):
    """Memory card command 52h. Returns (flag, data, checksum ok, end byte)."""
    r = [b for b, ack in pk.transfer([0x81, 0x52, 0, 0, n >> 8, n & 255] + [0] * 134)]
    if len(r) != 140:
        return (r[1] if len(r) > 1 else None), b'', False, None
    data = bytes(r[10:138])
    x = (n >> 8) ^ (n & 255)
    for b in data:
        x ^= b
    return r[1], data, x == r[138], r[139]


flag, data, sum_ok, end = read_sector(0)
check('read sector 0: 140 bytes, ends with 47h', end == 0x47, 'end byte %r' % end)
check('read sector 0: starts with "MC"', data[:2] == b'MC', data[:8].hex())
check('read sector 0: checksum', sum_ok)
check('flag says "new card" (08h) before any write', flag == 0x08, 'flag %r' % flag)

r = [b for b, ack in pk.transfer([0x81, 0x53] + [0] * 10)]
check('card ID (53h) reply', r[2:] == [0x5A, 0x5D, 0x5C, 0x5D, 0x04, 0x00, 0x00, 0x80], bytes(r).hex())

pattern = bytes((i * 7 + 3) & 255 for i in range(128))
x = 0x00 ^ 0x3F
for b in pattern:
    x ^= b
r = [b for b, ack in pk.transfer([0x81, 0x57, 0, 0, 0x00, 0x3F] + list(pattern) + [x, 0, 0, 0])]
check('write sector 3Fh: ends with 5Ch 5Dh 47h', r[-3:] == [0x5C, 0x5D, 0x47], bytes(r[-3:]).hex())

flag, data, sum_ok, end = read_sector(0x3F)
check('read sector 3Fh back: same data', data == pattern and sum_ok and end == 0x47)
check('flag cleared (00h) after the write', flag == 0x00, 'flag %r' % flag)
check('card image holds the new sector', pk.card()[0x3F * 128:0x40 * 128] == pattern)
frame = pk.frame()
check('LCD: 1024 pixels, something drawn', len(frame) == 1024 and 0 < sum(frame) < 1024)
pk.close()
print('all passed' if not failed else '%d check(s) failed' % failed)
sys.exit(1 if failed else 0)
