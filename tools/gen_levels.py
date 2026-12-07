#!/usr/bin/env python3
"""Generates Quarkfall's 12 stage formations as src/levels.s (CPU bank 1).

A formation is a list of 16-cell rows. Row 0 enters the field first (it is the
lowest row of the formation). A cell holds 0 (empty) or a color 1-7.

Every piece "hangs" from a full top row: each column of the piece is a run of
blocks starting at the piece's top row. That is exactly the set of shapes a
player can complete into a rectangle by shooting blocks up from below, so every
piece is solvable. Pieces never touch each other (one empty cell around them),
and no piece is already a rectangle of 2x2 or more.

Run from the project folder:  python3 tools/gen_levels.py
"""
import os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = 16

# (rows, speed in 1/256 px per frame, zone, min width, max width, max height, gap rows, seed)
STAGES = [
    (40, 30, 0, 2, 3, 2, 3, 11),
    (52, 34, 0, 2, 4, 2, 3, 12),
    (60, 38, 0, 2, 4, 3, 2, 13),
    (70, 42, 0, 2, 5, 3, 2, 14),
    (70, 44, 1, 2, 5, 3, 2, 21),
    (80, 48, 1, 2, 6, 4, 2, 22),
    (90, 52, 1, 3, 6, 4, 2, 23),
    (100, 56, 1, 3, 7, 4, 1, 24),
    (100, 58, 2, 3, 7, 4, 2, 31),
    (110, 62, 2, 3, 8, 5, 1, 32),
    (120, 66, 2, 3, 8, 5, 1, 33),
    (140, 70, 2, 3, 9, 5, 1, 34),
]

def make_piece(rnd, wmin, wmax, hmax):
    w = rnd.randint(wmin, wmax)
    kind = rnd.random()
    if kind < 0.25:
        heights = [1] * w                                   # bar
    elif kind < 0.45:
        h = rnd.randint(2, hmax) if hmax >= 2 else 1        # staircase
        heights = [max(1, round(h - (h - 1) * i / max(1, w - 1))) for i in range(w)]
        if rnd.random() < 0.5:
            heights.reverse()
    elif kind < 0.65:
        h = rnd.randint(2, hmax) if hmax >= 2 else 1        # comb / inverted U
        heights = [h if i in (0, w - 1) else rnd.randint(1, max(1, h - 1)) for i in range(w)]
    elif kind < 0.8:
        h = rnd.randint(2, hmax) if hmax >= 2 else 1        # T / pillar
        mid = rnd.randrange(w)
        heights = [h if i == mid else 1 for i in range(w)]
    else:
        heights = [rnd.randint(1, hmax) for _ in range(w)]  # random skyline
    H = max(heights)
    if H >= 2 and all(h == H for h in heights):
        heights[rnd.randrange(w)] -= 1
    if w == 1:
        heights = [1, 1]
    return heights

def build_stage(rows, wmin, wmax, hmax, gap, seed):
    rnd = random.Random(seed)
    grid = []          # grid[k][c], k = 0 lowest row
    k = 2              # a little empty space before the first band
    while True:
        # one band of pieces, laid left to right
        band = []
        c = rnd.randint(0, 2)
        while c < W:
            heights = make_piece(rnd, wmin, wmax, hmax)
            w = len(heights)
            if c + w > W:
                if W - c >= 2 and wmin <= W - c:
                    heights = make_piece(rnd, W - c, W - c, hmax)
                    w = len(heights)
                else:
                    break
            band.append((c, heights, rnd.randint(1, 7)))
            c += w + rnd.randint(1, 3)
        H = max(max(h) for _, h, _ in band)
        if k + H + gap > rows:
            break
        while len(grid) < k + H + 1:
            grid.append([0] * W)
        for c0, heights, color in band:
            Hp = max(heights)
            lift = rnd.randint(0, H - Hp)       # vary the bottom line inside the band
            top = k + lift + Hp - 1              # the piece's full top row (highest k)
            for i, h in enumerate(heights):
                for d in range(h):
                    grid[top - d][c0 + i] = color
        k += H + rnd.randint(gap, gap + 1)
    while len(grid) < rows:
        grid.append([0] * W)
    return grid[:rows]

def check(grid):
    # recompute components and verify the hanging rule and no pre-made rectangles
    R = len(grid)
    seen = set()
    for k in range(R):
        for c in range(W):
            if grid[k][c] and (k, c) not in seen:
                comp = []
                stack = [(k, c)]
                seen.add((k, c))
                while stack:
                    a, b = stack.pop()
                    comp.append((a, b))
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        na, nb = a + da, b + db
                        if 0 <= na < R and 0 <= nb < W and grid[na][nb] and (na, nb) not in seen:
                            seen.add((na, nb))
                            stack.append((na, nb))
                ks = [a for a, _ in comp]
                cs = [b for _, b in comp]
                top = max(ks)
                for col in set(cs):
                    run = sorted(a for a, b in comp if b == col)
                    assert run[-1] == top, 'column does not reach the top row'
                    assert run == list(range(run[0], top + 1)), 'column has a hole'
                w = max(cs) - min(cs) + 1
                h = top - min(ks) + 1
                assert not (len(comp) == w * h and w >= 2 and h >= 2), 'already a rectangle'
                assert w >= 2
    return True

def main():
    out = []
    out.append('; Generated by tools/gen_levels.py. Do not edit; change the generator.')
    out.append('.export level_table')
    out.append('; LEVEL_COUNT in src/game.inc must be %d' % len(STAGES))
    out.append('.segment "LEVELS"')
    out.append('; per stage: row data address, row count, speed (1/256 px per frame), zone')
    out.append('level_table:')
    for i, s in enumerate(STAGES):
        out.append('  .word level%d_rows' % (i + 1))
        out.append('  .byte %d, %d, %d' % (s[0], s[1], s[2]))
    total = 0
    for i, (rows, speed, zone, wmin, wmax, hmax, gap, seed) in enumerate(STAGES):
        grid = build_stage(rows, wmin, wmax, hmax, gap, seed)
        check(grid)
        blocks = sum(1 for r in grid for v in r if v)
        out.append('; stage %d: %d rows, %d blocks' % (i + 1, rows, blocks))
        out.append('level%d_rows:' % (i + 1))
        for r in grid:
            b = []
            for c in range(0, W, 2):
                b.append(r[c] | (r[c + 1] << 4))
            out.append('  .byte ' + ', '.join('$%02X' % x for x in b))
        total += rows * 8
        if os.environ.get('SHOW'):
            print('stage', i + 1)
            for r in reversed(grid):
                print(''.join('.' if v == 0 else str(v) for v in r))
    with open(os.path.join(ROOT, 'src', 'levels.s'), 'w') as f:
        f.write('\n'.join(out) + '\n')
    print('levels written, %d bytes of rows' % total)

if __name__ == '__main__':
    main()
