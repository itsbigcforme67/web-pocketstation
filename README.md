# Web PocketStation + PocketSync

A PocketStation emulator that runs in a phone or desktop browser, written in plain JavaScript with no dependencies. It installs as an app, works offline, and has touch buttons, sound, the red LED and automatic resume.

**No BIOS and no games are included.** You load your own BIOS dump and memory cards; they are stored in your browser and never uploaded anywhere.

There are three ways to use it:

* **As a website** (this repo publishes one with GitHub Pages; the address is in the repo's *About* box). Open it, tap **Choose BIOS file**, then **Import card or game file…**. Everything stays on that device.
* **From your own Linux PC with PocketSync**, which serves the app to your phone and keeps its memory cards in sync with DuckStation. Most of this README covers that.
* **Docked in a PlayStation emulator** (the PS1 link): the emulated PocketStation sits in the memory card slot of PCSX-ReARMed and answers the game itself, as the real one does. See [Docking and the PS1 link](#docking-and-the-ps1-link).

The same emulator core also exists in C++ for small devices: `esp32/` (M5Stack CoreS3 handheld) and `meshtastic/` (a module for Meshtastic radios). Each folder has its own README.

```
 DuckStation ──writes──▶ memcards/*.mcd ◀──watches── PocketSync (on your PC) ──Wi-Fi/Tailscale──▶ phone browser
                                          ◀──writes back (with backups)──────────────────────────  (PocketStation emulator)
```

* **web/**: the PocketStation emulator and phone UI. It runs the real PocketStation BIOS on an ARM7TDMI emulator written for this project, with touch buttons, sound, the red LED and save states.
* **companion/pocketsync.py**: the "plugin" side. It watches DuckStation's memory cards, keeps a history of every version, serves the app to your phone, and accepts changed cards back.

DuckStation has no plugin system, so PocketSync runs next to it. In practice it acts like a PocketStation in the memory card slot. When a game saves a mini-game or data to the card (e.g. FF8 → Chocobo World), it shows up on your phone within a couple of seconds.

## Quick start

1. Run it once to try it:
   ```bash
   bash run.sh
   ```
   It prints addresses like `http://192.168.1.20:8765`. Open one on your phone, on the same Wi-Fi.
2. On the phone, tap **Choose BIOS file** and pick your PocketStation BIOS (`J110.bin`, recommended). It is stored only on the phone. Alternatively, pass the BIOS to the installer (below) and the phone fetches it from your PC automatically.
3. Tap a game. **Add to Home Screen** from your browser menu makes it full-screen like an app.

### Install as a background service (starts when you log in)

```bash
bash install.sh "/path/to/J110.bin"         # BIOS argument optional
bash install.sh "/path/to/J110.bin" --token mysecret   # require a token (recommended with Tailscale/public Wi-Fi)
```

### Away from home

Install [Tailscale](https://tailscale.com) on the PC and the phone (free), then open `http://<pc-tailscale-ip>:8765`. Use `--token` so only you can get in. Open the link once as `http://…:8765/?token=mysecret` and the phone remembers it.

## Where your games come from

* **DuckStation cards** (`~/.local/share/duckstation/memcards`, plus the Flatpak location) are found automatically, both shared and per-game cards.
* **Other cards** (`.mcd .mcr .gme .mem .vgs …`): drop them into `~/.local/share/pocketsync/cards/` and they appear on the phone.
* **Single game files** (raw `SC…` files like `Tetris.bin`, `.mcs`, `.psx`): use **Import card or game file…** on the phone.

## Using it

| | |
|---|---|
| Tap a game | Boots straight into it. The clock is set from your phone automatically, so the BIOS date screen is skipped. |
| ← back | Saves a snapshot. Next time the game resumes exactly where you left it. |
| ⋯ → PocketStation menu | The real BIOS menus (clock, alarm, file viewer, volume). |
| "Send to PC" | Appears after a game saves to its memory card (e.g. Chocobo World progress). It writes the card back to DuckStation's file. The old version is backed up first. |
| Keyboard | Arrow keys + Z / Space / Enter (for testing on a desktop browser). |

**Conflicts:** if the card changed on the PC *and* the phone since the last sync, you're asked which one to keep. Either way, every version is stored in `~/.local/share/pocketsync/history/<card>/`.

**Tip:** close the game in DuckStation before tapping *Send to PC*. DuckStation keeps the card in memory and can write over it on its next save.

## Tested

With the retail J110 BIOS: Astro Fighter, Curling, Drop Zone, World Time (Pocket MuuMuu), FF8 Chocobo World, Tetris and Tic-Tac-Toe all boot and play. Sound, flash saves, resume from snapshot, and phone→PC write-back with conflict detection all work.

## Docking and the PS1 link

A real PocketStation is a memory card with a small computer in it. In the PlayStation's slot it is "docked": the PlayStation sends it bytes, and the PocketStation's own BIOS answers them. Saving, loading, copying a mini-game onto it and the PocketStation-only commands all work this way.

The emulator does the same. `dock(true)` tells the BIOS it has been plugged in, and the memory card port (called COM in the hardware notes) passes one byte at a time to the BIOS and returns its reply. Nothing about the card protocol is faked: the 16 KB BIOS you supply does the answering. Both cores have this, the JavaScript one in `web/core/pocketstation.js` and the C++ one in `esp32/src/pscore.cpp`.

The `link/` folder uses it to put the PocketStation in memory card slot 1 of the **PCSX-ReARMed** PlayStation emulator:

```
 PCSX-ReARMed (PlayStation) ── slot 1 ── hook ── link/retro.py ── link/pkbridge.mjs ── docked PocketStation
```

**Bring your own files.** You need your own PocketStation BIOS dump and your own PlayStation disc image. No BIOS, game, disc or save is included here, and none should be added.

1. **Check the PocketStation side** (needs Python 3 and Node.js, no PlayStation emulator):
   ```bash
   python3 link/selftest.py path/to/J110.bin
   ```
   It should end with `all passed`.
2. **Build the patched core.** PCSX-ReARMed needs one small change so that a memory card slot can be served by another program. It is in `link/pcsx_rearmed-sio-ext-hook.patch`:
   ```bash
   git clone --recursive https://github.com/libretro/pcsx_rearmed.git
   cd pcsx_rearmed
   git apply path/to/web-pocketstation/link/pcsx_rearmed-sio-ext-hook.patch
   make -f Makefile.libretro -j4
   ```
   This makes `pcsx_rearmed_libretro.so`. The patch was made against PCSX-ReARMed commit `7b0e8f8`; if a newer version refuses it, `git checkout 7b0e8f8` and apply it again.
3. **Run the bridge** with a game:
   ```bash
   python3 link/example.py --core path/to/pcsx_rearmed_libretro.so --disc path/to/game.cue \
       --bios path/to/J110.bin --card path/to/card.mcd --frames 1800 --out link-out
   ```
   No window opens. It runs the game for 30 seconds of game time, then saves the PlayStation screen, the PocketStation screen and the memory card into `link-out/`, and prints how many memory card transfers the PocketStation answered. Leave `--card` out for a blank card.

`link/retro.py` is a small Python front-end meant for scripts and tests (no window, no sound), not for playing. `link/README.md` explains how to drive it from your own script, how the hook and the bridge talk, and the limits (slot 1 only, Linux only so far, no infrared).

## Developer notes

* `web/core/arm7.js`: ARM7TDMI interpreter (ARM + Thumb), no dependencies, runs in browsers and Node.
* `web/core/pocketstation.js`: hardware (memory map, FLASH banking/programming, IRQ/FIQ, timers, RTC, LCD, DAC audio, sleep, docking and the memory card port), plus `bootFile()` (direct launch via the kernel's own SWI 08h/09h) and `saveState()`/`loadState()`.
* `web/core/memcard.js`: memory card parsing, icons, and container formats.
* `tests/`: Node scripts. Put `J110.bin` in `tests/` and your games in `../games`, then run e.g. `node tests/smoke.mjs` or `node tests/boot_game.mjs card.gme 1`. `node tests/com_read.mjs` docks the PocketStation and talks to it like a PlayStation.
* `esp32/src/pscore.cpp`: the same core in C++. `esp32/test/` checks it against the JavaScript core.
* `link/`: the PS1 link (see above). `docs/PUBLIC_RELEASE.md` lists what is published, under which licence, and what is kept out.

The core is plain JS with no DOM dependencies, so it can also run several PocketStations at once (one object each).

## Roadmap ideas

* Multiple PocketStations running at once, with push notifications (e.g. Chocobo World events, PocketStation alarms).
* Infrared link between emulated PocketStations (Chocobo World multiplayer).

## Publishing your own copy

`bash publish.sh` creates a public GitHub repo from this folder, pushes the code to `main`, pushes the `web/` folder to a `gh-pages` branch and switches on GitHub Pages for it (it needs `git` and the GitHub CLI `gh`, logged in).

To publish a change later: `git add -A && git commit -m "what changed" && bash publish.sh`.

By hand: create an empty public repo, `git init -b main && git add -A && git commit -m "Initial public release" && git remote add origin <repo url> && git push -u origin main`, then `git push origin "$(git subtree split --prefix web main)":refs/heads/gh-pages --force`, and set *Settings → Pages → Deploy from a branch* to `gh-pages`, `/ (root)`.

`.gitignore` keeps the BIOS, memory cards, game files, PlayStation disc images, save states and `esp32/data/config.json` (your Wi-Fi password) out of the repo. Do not add them.

## Licence

Web PocketStation is free software under the **GNU General Public License, version 3 or later** (see `LICENSE`). It comes with no warranty. Hardware reference: the "Pocketstation" chapters of psx-spx.

One file is different: `link/pcsx_rearmed-sio-ext-hook.patch` is a change to PCSX-ReARMed, which is under the GNU General Public License, version 2 or later, and the patch is offered under those terms. PCSX-ReARMed itself is not part of this repo.

This is an unofficial fan project. It is not affiliated with, endorsed by or sponsored by Sony Interactive Entertainment. "PocketStation" and "PlayStation" are trademarks of their owner and are used here only to say what the emulator is compatible with.
