// PocketStation side of the PS1 link: runs the emulator from web/core, docked, and answers
// memory card traffic one byte at a time. Another program (link/retro.py) starts this with
// Node and talks to it over stdin/stdout with small binary requests:
//
//   'B' byte first(0/1)  -> 2 bytes: reply byte, ack(0/1)   one byte of a card transfer
//   'E'                  -> 1 byte                          the PlayStation released /SEL
//   'T' u32 microseconds -> 1 byte                          let time pass
//   'P' buttons          -> 1 byte                          held buttons (bit0 action, 1 right, 2 left, 3 down, 4 up)
//   'D' on(0/1)          -> 1 byte                          dock / undock
//   'F'                  -> 1024 bytes                      the 32x32 LCD, one byte per pixel (1 = dark)
//   'C'                  -> 131072 bytes                    FLASH (the memory card contents)
//   'M'                  -> 2048 bytes                      RAM
//   'S' u16 len, path    -> 1 byte                          save the emulator state and FLASH to a JSON file
//   'L' u16 len, path    -> 1 byte                          load such a file
//
// Numbers are little-endian. Closing stdin ends the process.
//
// usage: node pkbridge.mjs BIOS [CARD]
//   BIOS  your own PocketStation BIOS dump (16 KB)
//   CARD  a memory card image (.mcd .mcr .gme ...); left out = a blank formatted card
//   env PKDATE=2026-11-03T15:00 pins the clock, for repeatable runs
import fs from 'fs';
import { PocketStation } from '../web/core/pocketstation.js';
import { formatCard, normalizeCard } from '../web/core/memcard.js';

const [, , biosPath, cardPath] = process.argv;
if (!biosPath) { console.error('usage: node pkbridge.mjs BIOS [CARD]'); process.exit(2); }
const now = () => (process.env.PKDATE ? new Date(process.env.PKDATE) : new Date());
const bios = new Uint8Array(fs.readFileSync(biosPath));
const card = cardPath ? normalizeCard(new Uint8Array(fs.readFileSync(cardPath))) : formatCard();
const ps = new PocketStation({ bios, flash: card });
ps.bootFile(0, now());   // the BIOS main menu, with the clock set
ps.runFor(1);
ps.dock(true);
ps.runFor(0.5);

const inb = Buffer.alloc(65536);
const read = (n) => {
  let got = 0;
  while (got < n) { const k = fs.readSync(0, inb, got, n - got, null); if (!k) process.exit(0); got += k; }
  return inb;
};
const out = (b) => fs.writeSync(1, b);
const done = () => out(Buffer.from([1]));
for (;;) {
  const op = String.fromCharCode(read(1)[0]);
  if (op === 'B') {
    const [b, first] = read(2);
    const r = ps.comByte(b, !!first);
    out(Buffer.from([r & 0xFF, (r >> 8) & 1]));
  } else if (op === 'E') { ps.comEnd(); done(); }
  else if (op === 'T') { ps.runFor(read(4).readUInt32LE(0) / 1e6); done(); }
  else if (op === 'P') { ps.setButtons(read(1)[0]); done(); }
  else if (op === 'D') { ps.dock(read(1)[0]); done(); }
  else if (op === 'F') out(Buffer.from(Array.from(ps.getFrame(), (v) => (v ? 1 : 0))));
  else if (op === 'C') out(Buffer.from(ps.flash.buffer, ps.flash.byteOffset, 0x20000));
  else if (op === 'M') out(Buffer.from(ps.ram));
  else if (op === 'S' || op === 'L') {
    const n = read(2).readUInt16LE(0);
    const path = Buffer.from(read(n).subarray(0, n)).toString();
    if (op === 'S') fs.writeFileSync(path, JSON.stringify({ ps: ps.saveState(), flash: Buffer.from(ps.flash).toString('base64') }));
    else { const j = JSON.parse(fs.readFileSync(path)); ps.flash.set(Buffer.from(j.flash, 'base64')); ps.loadState(j.ps, now()); }
    done();
  } else { console.error('pkbridge: unknown request', JSON.stringify(op)); process.exit(1); }
}
