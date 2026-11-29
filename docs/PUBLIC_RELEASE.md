# Public release notes: docking and the PS1 link

Prepared 29 November 2026 on the branch `public-link-prep`. This page records what is meant to be public, where it lives, under which licence, what is kept out, and what is still to be decided. Nothing on that branch has been pushed.

## What goes where

| Part | Where | State |
|---|---|---|
| Docking and the memory card port, JavaScript core | `web/core/pocketstation.js` (`dock`, `comByte`, `comEnd`), test `tests/com_read.mjs` | Already public on `main` |
| Docking and the memory card port, C++ core | `esp32/src/pscore.cpp`, `pscore.h` (`dock`, `comByte`, `comEnd`, `comSelect`, `comPut`, `comDeselect`), test `esp32/test/comtest.cpp` | Committed, not pushed yet |
| PCSX-ReARMed hook | `link/pcsx_rearmed-sio-ext-hook.patch` | New on this branch |
| Bridge, PocketStation side | `link/pkbridge.mjs` | New on this branch |
| Bridge, PlayStation side, with an example and a self-test | `link/retro.py`, `link/example.py`, `link/selftest.py` | New on this branch |
| Instructions | `README.md` (section "Docking and the PS1 link"), `link/README.md` | New on this branch |

## Why the link lives in this repo

* The bridge imports the emulator core straight from `web/core`. In a separate repo it would need a copy of the core or a pinned checkout of this one, and the two would drift.
* The PCSX-ReARMed side is one patch of about 30 lines to one file. That is too small to justify a fork that has to be kept up to date, and a patch file makes it plain what was changed.
* The patch's licence (GPL version 2 or later) allows it to be shipped inside a GPL version 3 or later project.

A fork of PCSX-ReARMed would become worth having if the hook is offered to PCSX-ReARMed itself, since that is done from a fork. That is a later, separate step (see the open questions).

## Licences

| Files | Licence |
|---|---|
| Everything except the patch | GNU General Public License, version 3 or later (`LICENSE`) |
| `link/pcsx_rearmed-sio-ext-hook.patch` | GNU General Public License, version 2 or later, the terms of the file it changes (`libpcsxcore/sio.c` in PCSX-ReARMed) |

PCSX-ReARMed is not copied into this repo. The patch carries only the few unchanged lines a patch needs around each change. Someone who passes on a core built with the patch has to offer its source, patch included, as the GPL asks.

`link/retro.py` loads the core at run time through the libretro interface, the same way any libretro front-end does.

## What is kept out, and why

| Left out | Why |
|---|---|
| PocketStation BIOS, PlayStation BIOS, games, disc images, memory cards, save states | Copyrighted by others. `.gitignore` blocks the usual file types and `publish.sh` refuses to run if one is tracked. Save states are blocked too, because they hold a copy of the game's memory. |
| Memory watchpoint change to PCSX-ReARMed (`libpcsxcore/psxmem.c`) | A reverse-engineering aid, not part of the link. It also needs the slower interpreter. |
| Video memory read-out change to PCSX-ReARMed (`frontend/libretro.c`, `plugins/gpulib/gpu.c`) | Same: a reverse-engineering aid. |
| Read and write tracing requests in the bridge, and the matching calls in the Python front-end | Reverse-engineering aids. The public bridge keeps only what the link needs: transfer bytes, time, buttons, dock, screen, card, RAM, save and load. |
| Paths and settings of the private projects the bridge came from | The public copies take the core, disc, BIOS and card as arguments and assume no folder layout. |
| The private projects themselves (translations of commercial games) | Not part of this project. |
| `esp32/data/config.json`, `esp32/data/bios.bin`, `esp32/data/cards/`, `tests/J110.bin` | Personal settings and copyrighted files. All ignored, none ever committed. |
| `meshtastic/CONTEXT.md` | Working notes with commands for one particular PC. Untracked; see the open questions. |

## Checks made on 29 November 2026

* `git apply --check` of the patch against a clean `libpcsxcore/sio.c` from PCSX-ReARMed commit `7b0e8f8`: applies, and the result is identical to the working copy the link was developed with. The core was not rebuilt for this check.
* `link/selftest.py`: all ten checks pass (read, card ID, write, read back, screen).
* `link/example.py` with an existing build of the patched core and a retail disc: the game started and the PocketStation answered its memory card transfers. With an unpatched core it stops with a clear message.
* `tests/` scripts, `esp32/test/` (C++ core against the JavaScript core) and the two `meshtastic/tests/` suites were run; results are in the hand-over report for this branch.
* The tree and the whole git history were searched for BIOS and game files, saves, personal paths, names, e-mail addresses and secrets.

## Open questions for the owner

1. **Same repo or a fork?** This branch keeps the patch here. Should the hook also be offered to PCSX-ReARMed (which needs a public fork and a pull request)?
2. **Licence of the scripts in `link/`.** They are GPL version 3 or later like the rest. PCSX-ReARMed's licence file is GPL version 2. Loading a core through libretro is normal practice for front-ends under other licences, but if you want no room for doubt, the four scripts in `link/` could be offered under GPL version 2 or later instead.
3. **Newer PCSX-ReARMed.** The patch was only checked against commit `7b0e8f8`. It should be tried against the current PCSX-ReARMed before the release is announced.
4. **`meshtastic/PocketStation/pscore.*`** are copies of `esp32/src/pscore.*` and have not received the docking and memory card port changes (the Meshtastic tests still pass with the older copies). Bring them in line, or leave them until the Meshtastic module needs docking?
5. **`meshtastic/CONTEXT.md`**: publish it (after removing the PC-specific commands), or keep it private?
6. **Uncommitted `esp32/platformio.ini`** adds the Unit C6L build that `esp32/README.md` already describes, and keeps `main_c6l.cpp` out of the CoreS3 build. The committed file builds both `main.cpp` and `main_c6l.cpp` for the CoreS3, which each define `setup()` and `loop()`, so the public CoreS3 build most likely fails until this change is committed (not built to confirm). It was left alone on this branch.
7. **Website.** The published site (`gh-pages`) is still the first release. The next `publish.sh` run also updates it with the docking changes in `web/core`.
8. **Other systems.** The link was only tried on Linux.
