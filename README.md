# Quarkfall

An original falling-formation block shooter for Clementina, in the spirit of
the NES-era "shoot blocks into rectangles" puzzle genre. All code, art, levels
and music in this project are original.

Formations of coloured blocks descend into the well. Your ship slides along
the bottom and fires blocks straight up; a shot sticks under the first block it
meets. Whenever a group of touching blocks becomes a solid rectangle of 2x2 or
more, it flashes and collapses. Clear every formation in the stage before any
block reaches your ship.

## Controls

| Key (gamepad)           | Action                                   |
| ----------------------- | ---------------------------------------- |
| Left / Right (d-pad)    | Move one column                          |
| Z or Space (A)          | Fire (hold to auto-fire)                 |
| X or Up (B / Up)        | Rush: speed the formation up for points  |
| Enter (Start)           | Start / pause                            |

On the title screen, Up/Down picks *Start game* or *Stage*, Left/Right picks
the starting stage (1-12).

## Rules and scoring

- A rectangle scores 10 points per block, doubled from 16 blocks and tripled
  from 30. The HUD shows the size and points of the last one.
- Rushing scores 5 points per row.
- Clearing a stage gives 1000 x stage number and an extra ship (up to 9).
- A block touching the ship's row destroys the ship and restarts the stage.
  The red chevrons blink and an alarm sounds when blocks get close.
- 12 stages in three zones: Nebula Zone (1-4), Crystal Zone (5-8) and Quark
  Core (9-12). Each zone has its own block tileset, background and music.
  Clearing stage 12 shows the ending.

## Building and running

```sh
clementina build
clementina run          # or copy build/sd to the card and RUN "BOOT.BAS"
```

The project is assembly only. The generated `BOOT.BAS` is the BASIC loader:
it sets the CPU to 4 MHz, loads the stage data into CPU bank 1 and `BRUN`s
`QUARK.PRG`, which loads every asset from `ASSETS/` through the Clementina
library and takes over the machine.

## Project layout

- `src/main.s`: the whole game (title, game, HUD, ending, sound).
- `src/game.inc`: tuning constants (speeds, timings, sprite records).
- `src/levels.s`: the 12 stage formations, generated, linked in CPU bank 1.
- `src/sintab.inc`: sine table for the title animation, generated.
- `link.cfg`: code at `$1800`, stages in bank 1 at `$8000`.
- `assets/`: portable Clementina assets (palettes, tilesets, overlays,
  background, instruments, songs, sounds).
- `tools/gen_art.py`: draws every palette, tileset, overlay and the starfield
  procedurally. `python3 tools/gen_art.py` rewrites them; PNG previews go to
  `tools/preview/`.
- `tools/gen_levels.py`: builds the formations and checks that every piece
  can be completed into a rectangle. `python3 tools/gen_levels.py`.
- `tools/music/gen.py`: the songs, instruments and sound effects written in a
  bar notation. `python3 tools/music/gen.py` rewrites `assets/{instruments,
  songs,sounds}`.

## Video and memory use

| CHR bank | Contents                        |
| -------: | ------------------------------- |
| 0        | UI font and panel (overlay)     |
| 1        | Block logo (overlay alternate)  |
| 2, 5, 6  | Zone 1, 2, 3 blocks (background) |
| 3        | Title starfield (background)    |
| 4        | Sprites                         |

The well is background columns 3-18 in viewport mode 2 (40 x 50 cells). The
formation scrolls down by moving `SCROLL_Y`, and new rows are written into the
plane row that is about to appear, so the background never has to be redrawn.
Blocks are auto-tiled: each cell picks one of 16 tiles from its same-colour
neighbours, so pieces read as solid shapes. The overlay holds the frame, HUD
and messages; sprites are the ship, shots, aim marker, explosion and sparkles.

MIA RAM slots (from `clementina.yaml`): palette `$14000`, overlays
`$14100-$158FF`, starfield `$15900`, the seven songs from `$17000` (12 KB
each), the seven sound effects from `$2C000`. Songs play on all four voices;
sound effects borrow voice 3.

For testing, the assembly define `DEBUG_ENDING` makes *Start* jump straight to
the ending screen.

## License

GPLv3. See [LICENSE](LICENSE).
