#!/usr/bin/env python3
"""Generates every visual asset of Quarkfall as portable Clementina asset files.

All art is original and drawn procedurally here: palettes, the UI font and
panel tiles, the block tilesets of the three zones, the title logo, the
starfield, the sprite tiles, and the title/HUD/ending overlays.

Run from the project folder:  python3 tools/gen_art.py
It rewrites assets/palettes, assets/palette-configs, assets/tilesets,
assets/backgrounds and assets/overlays, and writes PNG previews to
tools/preview/ (not part of the build).
"""
import json, os, random, math

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'assets')

def rgb(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)

# ---------------------------------------------------------------------------
# Palettes: 16 banks x 8 colors.  See docs in README.md for the roles.
# ---------------------------------------------------------------------------
PAL = {}
PAL[0] = ('Text', [(0, 0, 0), (0, 0, 0), (255, 255, 255), (255, 232, 120), (255, 160, 48), (240, 64, 64), (150, 150, 180), (20, 24, 60)])
PAL[1] = ('Panel', [(0, 0, 0), (14, 16, 44), (30, 36, 88), (52, 72, 150), (100, 140, 220), (190, 210, 250), (255, 255, 255), (4, 4, 12)])
PAL[2] = ('Accent', [(0, 0, 0), (0, 0, 0), (100, 224, 255), (60, 120, 236), (80, 230, 110), (24, 96, 48), (250, 70, 70), (110, 20, 30)])
# Block colors: 0 field dark, 1 outline, 2 shadow, 3 base, 4 light, 5 highlight, 6 white, 7 deep.
def block_pal(name, base):
    r, g, b = base
    def mix(c, t, k):
        return tuple(int(c[i] + (t[i] - c[i]) * k) for i in range(3))
    return (name, [(8, 8, 24), mix(base, (0, 0, 0), 0.72), mix(base, (0, 0, 0), 0.40), base,
                   mix(base, (255, 255, 255), 0.35), mix(base, (255, 255, 255), 0.65), (255, 255, 255),
                   mix(base, (0, 0, 0), 0.55)])
PAL[3] = block_pal('Red', (230, 46, 60))
PAL[4] = block_pal('Orange', (246, 130, 30))
PAL[5] = block_pal('Yellow', (236, 206, 40))
PAL[6] = block_pal('Green', (60, 200, 80))
PAL[7] = block_pal('Cyan', (40, 196, 220))
PAL[8] = block_pal('Blue', (60, 96, 236))
PAL[9] = block_pal('Purple', (176, 70, 224))
# Zone fields: 0 deep, 1 dim, 2 mid, 3 bright, 4..6 pattern tones, 7 flash.
PAL[10] = ('Nebula', [(6, 6, 22), (34, 30, 74), (80, 80, 150), (210, 210, 255), (40, 14, 60), (18, 26, 66), (22, 20, 48), (255, 255, 255)])
PAL[11] = ('Ship', [(0, 0, 0), (14, 14, 30), (70, 80, 112), (132, 146, 182), (214, 222, 242), (70, 226, 255), (255, 92, 40), (255, 224, 70)])
PAL[12] = ('Fx', [(0, 0, 0), (130, 24, 24), (236, 56, 40), (255, 146, 34), (255, 234, 90), (255, 255, 255), (90, 232, 255), (70, 110, 255)])
PAL[13] = ('Crystal', [(4, 18, 26), (14, 52, 66), (40, 110, 130), (170, 240, 255), (10, 34, 46), (20, 70, 86), (8, 26, 36), (255, 255, 255)])
PAL[14] = ('Core', [(22, 6, 8), (70, 22, 20), (150, 60, 30), (255, 190, 90), (44, 12, 12), (96, 34, 22), (34, 10, 10), (255, 255, 255)])
PAL[15] = ('Space', [(4, 4, 18), (30, 28, 70), (90, 90, 170), (230, 230, 255), (44, 16, 70), (20, 34, 86), (70, 26, 100), (120, 170, 255)])

def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(obj, f, separators=(',', ':'))
        f.write('\n')

def write_palettes():
    for f in os.listdir(os.path.join(A, 'palettes')) if os.path.isdir(os.path.join(A, 'palettes')) else []:
        os.remove(os.path.join(A, 'palettes', f))
    banks = []
    for i in range(16):
        name, cols = PAL[i]
        pid = 'palette:%s' % name.lower()
        write(os.path.join(A, 'palettes', '%s.palette.json' % name.lower()),
              {'format': 'clementina-palette', 'version': 1, 'id': pid, 'name': name,
               'colors': [rgb(*c) for c in cols]})
        banks.append(pid)
    write(os.path.join(A, 'palette-configs', 'main.palette-config.json'),
          {'format': 'clementina-palette-config', 'version': 1, 'id': 'palette-config:main',
           'name': 'Main', 'banks': banks})

# ---------------------------------------------------------------------------
# Tilesets
# ---------------------------------------------------------------------------
def blank():
    return [[0] * 8 for _ in range(8)]

def from_rows(rows, mapping=None):
    t = blank()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in '. ':
                v = 0
            elif mapping and ch in mapping:
                v = mapping[ch]
            else:
                v = int(ch)
            t[y][x] = v
    return t

class Tileset:
    def __init__(self, tid, name):
        self.id = tid
        self.name = name
        self.tiles = [blank() for _ in range(256)]
        self.pal = [0] * 256

    def put(self, index, tile, pal=0):
        self.tiles[index] = [row[:] for row in tile]
        self.pal[index] = pal

    def chr(self):
        out = [0] * 6144
        for i, t in enumerate(self.tiles):
            for y in range(8):
                for p in range(3):
                    b = 0
                    for x in range(8):
                        if (t[y][x] >> p) & 1:
                            b |= 1 << x
                    out[p * 2048 + i * 8 + y] = b
        return out

    def save(self, fname):
        write(os.path.join(A, 'tilesets', fname),
              {'format': 'clementina-tileset', 'version': 1, 'id': self.id, 'name': self.name,
               'bpp': 3, 'chr': self.chr(),
               'authoring': {'tilePaletteBanks': self.pal, 'compositions': []}})

# ---- UI font (original 5x7 design) -----------------------------------------
FONT = {
 ' ': ["     "] * 7,
 'A': [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
 'B': ["#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "],
 'C': [" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### "],
 'D': ["#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "],
 'E': ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
 'F': ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "],
 'G': [" ### ", "#   #", "#    ", "# ###", "#   #", "#   #", " ####"],
 'H': ["#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
 'I': [" ### ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "],
 'J': ["  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "],
 'K': ["#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"],
 'L': ["#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"],
 'M': ["#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"],
 'N': ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
 'O': [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
 'P': ["#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "],
 'Q': [" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"],
 'R': ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
 'S': [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
 'T': ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
 'U': ["#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
 'V': ["#   #", "#   #", "#   #", "#   #", " # # ", " # # ", "  #  "],
 'W': ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
 'X': ["#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"],
 'Y': ["#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "],
 'Z': ["#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"],
 '0': [" ### ", "#  ##", "# # #", "# # #", "# # #", "##  #", " ### "],
 '1': ["  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "],
 '2': [" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"],
 '3': ["#### ", "    #", "    #", " ### ", "    #", "    #", "#### "],
 '4': ["   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "],
 '5': ["#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "],
 '6': [" ### ", "#    ", "#    ", "#### ", "#   #", "#   #", " ### "],
 '7': ["#####", "    #", "   # ", "  #  ", "  #  ", "  #  ", "  #  "],
 '8': [" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "],
 '9': [" ### ", "#   #", "#   #", " ####", "    #", "    #", " ### "],
 '.': ["     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "],
 ',': ["     ", "     ", "     ", "     ", " ##  ", "  #  ", " #   "],
 ':': ["     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", "     "],
 '!': ["  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "],
 '?': [" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "],
 '-': ["     ", "     ", "     ", "#####", "     ", "     ", "     "],
 '+': ["     ", "  #  ", "  #  ", "#####", "  #  ", "  #  ", "     "],
 '/': ["    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "],
 "'": ["  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "],
 '(': ["   # ", "  #  ", " #   ", " #   ", " #   ", "  #  ", "   # "],
 ')': [" #   ", "  #  ", "   # ", "   # ", "   # ", "  #  ", " #   "],
 '<': ["    #", "   # ", "  #  ", " #   ", "  #  ", "   # ", "    #"],
 '>': ["#    ", " #   ", "  #  ", "   # ", "  #  ", " #   ", "#    "],
 '=': ["     ", "     ", "#####", "     ", "#####", "     ", "     "],
 '*': ["     ", "# # #", " ### ", "#####", " ### ", "# # #", "     "],
 '@': [" ### ", "#   #", "# ###", "# # #", "# ###", "#    ", " ####"],
 '#': [" # # ", " # # ", "#####", " # # ", "#####", " # # ", " # # "],
 '%': ["##  #", "##  #", "   # ", "  #  ", " #   ", "#  ##", "#  ##"],
}

def glyph_tile(ch):
    g = FONT[ch]
    t = blank()
    # drop shadow first
    for y, row in enumerate(g):
        for x, c in enumerate(row):
            if c == '#' and y + 1 < 8 and x + 2 < 8:
                t[y + 1][x + 2] = 1
    for y, row in enumerate(g):
        for x, c in enumerate(row):
            if c == '#':
                t[y][x + 1] = 2 if y < 4 else 3
    return t

def make_ui():
    ts = Tileset('tileset:ui', 'UI')
    # 0 transparent. 1 solid panel dark.
    ts.put(1, [[1] * 8 for _ in range(8)], 1)
    # Bevelled frame pieces (palette 1): 2 TL, 3 T, 4 TR, 5 L, 6 R, 7 BL, 8 B, 9 BR
    def frame(edges):
        t = [[1] * 8 for _ in range(8)]
        top, left, bottom, right = edges
        for i in range(8):
            if top:
                t[0][i] = 5; t[1][i] = 4; t[2][i] = 3; t[3][i] = 7
            if bottom:
                t[7][i] = 7; t[6][i] = 2; t[5][i] = 3; t[4][i] = 4
            if left:
                t[i][0] = 5 if not bottom or i < 4 else 2
                t[i][1] = 4 if not (bottom and i >= 4) else 3
                t[i][2] = 3
                t[i][3] = 7
            if right:
                t[i][7] = 7; t[i][6] = 2; t[i][5] = 3; t[i][4] = 4
        return t
    ts.put(2, frame((1, 1, 0, 0)), 1)
    ts.put(3, frame((1, 0, 0, 0)), 1)
    ts.put(4, frame((1, 0, 0, 1)), 1)
    ts.put(5, frame((0, 1, 0, 0)), 1)
    ts.put(6, frame((0, 0, 0, 1)), 1)
    ts.put(7, frame((0, 1, 1, 0)), 1)
    ts.put(8, frame((0, 0, 1, 0)), 1)
    ts.put(9, frame((0, 0, 1, 1)), 1)
    # 10 field pillar (vertical metal column), 11 floor, 12 floor with danger stripes
    pillar = []
    for y in range(8):
        pillar.append([7, 2, 4, 5, 4, 3, 2, 7])
    for x in range(1, 7):
        pillar[3][x] = 2 if x % 2 else 3
    ts.put(10, pillar, 1)
    floor = [[7] * 8, [5] * 8, [4] * 8, [3] * 8, [3, 3, 2, 3, 3, 3, 2, 3], [2] * 8, [2] * 8, [7] * 8]
    ts.put(11, floor, 1)
    # 12 danger marker (accent red chevron, transparent background) used beside the ship row
    ts.put(12, from_rows(["66......", "766.....", ".766....", "..766...", ".766....", "766.....", "66......", "........"]), 2)
    ts.put(13, from_rows(["......66", ".....667", "....667.", "...667..", "....667.", ".....667", "......66", "........"]), 2)
    # 16/17 progress bar empty/full (accent)
    ts.put(16, from_rows(["11111111", "1......1", "1......1", "1......1", "1......1", "11111111", "........", "........"], {'1': 3}), 2)
    ts.put(17, from_rows(["11111111", "14444441", "14444441", "15555551", "15555551", "11111111", "........", "........"], {'1': 3, '4': 4, '5': 5}), 2)
    # 18 ship life icon (accent: cyan/blue/white-ish)
    ts.put(18, from_rows(["...2....", "...2....", "..222...", "..232...", ".22322..", "2222222.", "2.3.3.2.", "........"]), 2)
    # 19 solid black box for text backdrops (text palette 1)
    ts.put(19, [[1] * 8 for _ in range(8)], 0)
    # 20 box with top border etc (panel) - simple outline box pieces for message windows
    ts.put(20, frame((1, 1, 1, 1)), 1)
    # 21-23 decorative quark dots for the HUD title line
    ts.put(21, from_rows(["..3333..", ".344443.", "34455443", "34455443", "34444443", "33444433", ".333333.", "..3333.."], {'3': 2, '4': 3, '5': 6}), 2)
    # font at ASCII codes
    for ch in FONT:
        ts.put(ord(ch), glyph_tile(ch), 0)
    ts.save('ui.tileset.json')
    return ts

# ---- Logo tiles: each tile is 2x2 "logo pixels", each a 4x4 bevelled mini block.
LOGO = {
 'Q': [" ##### ", "##   ##", "##   ##", "##   ##", "##   ##", "## # ##", "##  ## ", " ### ##"],
 'U': ["##   ##", "##   ##", "##   ##", "##   ##", "##   ##", "##   ##", "##   ##", " ##### "],
 'A': ["  ###  ", " ## ## ", "##   ##", "##   ##", "#######", "##   ##", "##   ##", "##   ##"],
 'R': ["###### ", "##   ##", "##   ##", "###### ", "## ##  ", "##  ## ", "##   ##", "##   ##"],
 'K': ["##   ##", "##  ## ", "## ##  ", "####   ", "####   ", "## ##  ", "##  ## ", "##   ##"],
 'F': ["#######", "##     ", "##     ", "###### ", "##     ", "##     ", "##     ", "##     "],
 'L': ["##     ", "##     ", "##     ", "##     ", "##     ", "##     ", "##     ", "#######"],
}
def mini_block():
    return [[5, 5, 5, 4], [5, 3, 3, 2], [4, 3, 3, 1], [4, 2, 1, 1]]

def make_logo():
    ts = Tileset('tileset:logo', 'Logo')
    mb = mini_block()
    for combo in range(16):
        t = blank()
        for q in range(4):
            if combo & (1 << q):
                ox, oy = (q & 1) * 4, (q >> 1) * 4
                for y in range(4):
                    for x in range(4):
                        t[oy + y][ox + x] = mb[y][x]
        ts.put(combo, t, 3)
    # 16..31: same with a "glint" variant (white top-left pixels) for palette shimmer
    for combo in range(16):
        t = [row[:] for row in ts.tiles[combo]]
        for q in range(4):
            if combo & (1 << q):
                ox, oy = (q & 1) * 4, (q >> 1) * 4
                t[oy][ox] = 6
        ts.put(16 + combo, t, 3)
    # Big decorative quark (4x4 tiles = 32x32) at tiles 32..47: a glowing orb
    for ty in range(4):
        for tx in range(4):
            t = blank()
            for y in range(8):
                for x in range(8):
                    px, py = tx * 8 + x - 15.5, ty * 8 + y - 15.5
                    d = math.hypot(px, py)
                    if d < 14:
                        hl = math.hypot(px + 5, py + 5)
                        if hl < 3:
                            v = 6
                        elif hl < 6:
                            v = 5
                        elif d < 9:
                            v = 4
                        elif d < 12:
                            v = 3
                        else:
                            v = 2
                        if d > 13:
                            v = 1
                        t[y][x] = v
            ts.put(32 + ty * 4 + tx, t, 7)
    ts.save('logo.tileset.json')
    return ts

def logo_cells(text, palettes):
    """Returns rows (4) x cols (4*len) of (tile, palette)."""
    rows = [[None] * (4 * len(text)) for _ in range(4)]
    for li, ch in enumerate(text):
        g = LOGO[ch]
        bits = [[0] * 8 for _ in range(8)]
        for y in range(8):
            for x in range(7):
                if g[y][x] == '#':
                    bits[y][x] = 1
        for ty in range(4):
            for tx in range(4):
                combo = 0
                for q in range(4):
                    x = tx * 2 + (q & 1)
                    y = ty * 2 + (q >> 1)
                    if bits[y][x]:
                        combo |= 1 << q
                rows[ty][li * 4 + tx] = (combo, palettes[li % len(palettes)])
    return rows

# ---- Zone tilesets ----------------------------------------------------------
# Tile layout of every zone tileset:
#   0-3   empty field cells (background pattern variants)
#   4     solid panel fill (palette 1 color 1) for the side columns
#   16-31 block, + neighbor mask (N=1, E=2, S=4, W=8 same-color neighbors)
#   32-35 clearing flash frames
def block_tile(style, mask):
    N, E, S, W = mask & 1, mask & 2, mask & 4, mask & 8
    t = [[3] * 8 for _ in range(8)]
    if style == 'gem':
        # soft vertical gradient inside
        for y in range(8):
            for x in range(8):
                t[y][x] = 4 if (x + y) < 3 else 3
        for y in range(8):
            for x in range(8):
                if (x + y) % 7 == 0 and 2 < x + y < 12 and ((x * 3 + y) % 5 == 1):
                    t[y][x] = 4
    elif style == 'crystal':
        for y in range(8):
            for x in range(8):
                if x + y < 7:
                    t[y][x] = 4
                elif x + y > 8:
                    t[y][x] = 2
                else:
                    t[y][x] = 3
        for (x, y) in [(3, 3), (4, 4), (3, 4), (4, 3)]:
            t[y][x] = 5
        t[2][2] = 5
    elif style == 'core':
        for y in range(8):
            for x in range(8):
                t[y][x] = 3
        for i in range(8):
            t[i][3] = 2 if i % 2 == 0 else 3
        t[2][5] = 5; t[3][5] = 2; t[5][1] = 5; t[6][1] = 2
        for x in range(8):
            t[7][x] = 7 if not S else t[7][x]
    # outer bevels
    if not N:
        for x in range(8):
            t[0][x] = 5; t[1][x] = 4 if style != 'crystal' else max(4, t[1][x])
    if not W:
        for y in range(8):
            t[y][0] = 5 if y < 2 or not N else 4
            if style != 'crystal':
                t[y][1] = 4 if t[y][1] == 3 else t[y][1]
    if not S:
        for x in range(8):
            t[7][x] = 1; t[6][x] = 2
    if not E:
        for y in range(8):
            t[y][7] = 1; t[y][6] = 2 if y < 7 else 1
    if not N and not W:
        t[0][0] = 4; t[1][1] = 6
    if not N and not E:
        t[0][7] = 1
    if not S and not W:
        t[7][0] = 1
    return t

def flash_tiles():
    a = [[6] * 8 for _ in range(8)]
    for i in range(8):
        a[0][i] = a[7][i] = a[i][0] = a[i][7] = 5
    b = [[5] * 8 for _ in range(8)]
    for i in range(8):
        b[3][i] = b[4][i] = 6
        b[i][3] = b[i][4] = 6
    c = blank()
    for (x, y) in [(3, 3), (4, 4), (3, 4), (4, 3), (1, 1), (6, 6), (1, 6), (6, 1), (3, 0), (0, 4), (7, 3), (4, 7)]:
        c[y][x] = 6
    d = blank()
    for (x, y) in [(0, 0), (7, 7), (0, 7), (7, 0), (3, 1), (5, 4), (2, 6)]:
        d[y][x] = 5
    return [a, b, c, d]

def make_zone(index, name, style, fieldpal):
    ts = Tileset('tileset:zone%d' % index, 'Zone%d' % index)
    rnd = random.Random(100 + index)
    for v in range(4):
        t = blank()
        if style == 'gem':
            # deep space with sparse stars
            if v == 1:
                t[rnd.randrange(8)][rnd.randrange(8)] = 1
            if v == 2:
                x, y = rnd.randrange(1, 7), rnd.randrange(1, 7)
                t[y][x] = 2
            if v == 3:
                x, y = 3, 3
                t[y][x] = 3; t[y - 1][x] = 1; t[y + 1][x] = 1; t[y][x - 1] = 1; t[y][x + 1] = 1
        elif style == 'crystal':
            # faint diamond lattice
            for y in range(8):
                for x in range(8):
                    if (x + y) % 8 == 0 or (x - y) % 8 == 0:
                        t[y][x] = 6 if v < 2 else 4
            if v == 3:
                t[4][4] = 2
            if v == 1:
                t[2][5] = 1
        else:
            # circuit grid
            for i in range(8):
                t[0][i] = 6
                t[i][0] = 6
            if v == 1:
                for i in range(1, 5):
                    t[4][i] = 5
                t[4][4] = 2
            if v == 2:
                for i in range(1, 6):
                    t[i][5] = 5
                t[5][5] = 2
            if v == 3:
                t[0][0] = 2
        ts.put(v, t, fieldpal)
    ts.put(4, [[1] * 8 for _ in range(8)], 1)
    for m in range(16):
        ts.put(16 + m, block_tile(style, m), 3)
    for i, f in enumerate(flash_tiles()):
        ts.put(32 + i, f, 3)
    ts.save('zone%d.tileset.json' % index)
    return ts

# ---- Title space tileset + starfield background ------------------------------
def dither_tile(level, star):
    t = blank()
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for y in range(8):
        for x in range(8):
            th = bayer[y % 4][x % 4]
            if level == 1 and th < 3:
                t[y][x] = 5
            elif level == 2:
                t[y][x] = 4 if th < 6 else (5 if th < 9 else 0)
            elif level == 3:
                t[y][x] = 6 if th < 5 else 4
    if star == 1:
        t[2][5] = 1
    elif star == 2:
        t[5][2] = 2
    elif star == 3:
        t[3][3] = 3; t[2][3] = 2; t[4][3] = 2; t[3][2] = 2; t[3][4] = 2
    elif star == 4:
        t[1][1] = 7; t[6][5] = 1
    elif star == 5:
        t[4][6] = 3; t[3][6] = 1; t[5][6] = 1
    return t

def make_space():
    ts = Tileset('tileset:space', 'Space')
    for level in range(4):
        for star in range(6):
            ts.put(level * 8 + star, dither_tile(level, star), 15)
    ts.save('space.tileset.json')
    # 40 x 50 starfield map with a diagonal nebula band
    rnd = random.Random(7)
    cells = []
    W, H = 40, 50
    for y in range(H):
        for x in range(W):
            d = math.sin((x * 0.16) + (y * 0.21)) * 0.6 + math.sin(x * 0.07 - y * 0.13 + 1.3) * 0.7
            d += rnd.random() * 0.35
            level = 0
            if d > 0.75:
                level = 1
            if d > 1.05:
                level = 2
            if d > 1.3:
                level = 3
            r = rnd.random()
            star = 0
            if r < 0.10:
                star = 1
            elif r < 0.15:
                star = 2
            elif r < 0.18:
                star = 3
            elif r < 0.21:
                star = 4
            elif r < 0.23:
                star = 5
            cells.append({'tile': level * 8 + star, 'paletteBank': 15, 'flipX': False, 'flipY': False,
                          'priority': False, 'chrAlt': False})
    write(os.path.join(A, 'backgrounds', 'stars.background.json'),
          {'format': 'clementina-background', 'version': 1, 'id': 'background:stars', 'name': 'Stars',
           'width': W, 'height': H, 'tilesetId': 'tileset:space', 'altTilesetId': 'tileset:space',
           'cells': cells})
    return ts

# ---- Sprites ----------------------------------------------------------------
SHIP = [
 "...........11...........",
 "..........1451..........",
 "..........1551..........",
 ".........145541.........",
 ".........143341.........",
 "........14333341........",
 "...11...14333341...11...",
 "..1441.1433443341.1441..",
 "..1431.1433443341.1341..",
 ".14331143334433341133341",
 ".14332143333333341233341",
 "1433333333322333333333341",
 "1432222222222222222222341",
 "14211111.1166611.1111241",
 ".11.....1.1677.1.....11.",
 "..........1..1..........",
]

def grid_tiles(art, w, h):
    tiles = []
    for ty in range(h):
        for tx in range(w):
            t = blank()
            for y in range(8):
                for x in range(8):
                    yy, xx = ty * 8 + y, tx * 8 + x
                    if yy < len(art) and xx < len(art[yy]):
                        ch = art[yy][xx]
                        t[y][x] = 0 if ch == '.' else int(ch)
            tiles.append(t)
    return tiles

def make_sprites():
    ts = Tileset('tileset:sprites', 'Sprites')
    ship = [row[:24].ljust(24, '.') for row in SHIP]
    for i, t in enumerate(grid_tiles(ship, 3, 2)):
        ts.put(i, t, 11)
    # 6,7: thruster flames (below the ship centre)
    ts.put(6, from_rows(["..7667..", "..7667..", "...66...", "...76...", "...6....", "........", "........", "........"]), 11)
    ts.put(7, from_rows(["..6776..", "..6776..", "..7667..", "...66...", "...76...", "...6....", "....6...", "........"]), 11)
    # 8,9: bullets (fx palette)
    ts.put(8, from_rows(["...66...", "..6556..", "..6556..", "..6556..", "..7667..", "...77...", "...7....", "........"]), 12)
    ts.put(9, from_rows(["...56...", "..6556..", "..6556..", "..6556..", "..7667..", "..7.7...", "....7...", "........"]), 12)
    # 10: aim marker (fx) corners
    ts.put(10, from_rows(["66....66", "6......6", "........", "........", "........", "........", "6......6", "66....66"]), 12)
    # 11: menu cursor arrow
    ts.put(11, from_rows(["44......", "4544....", "45554...", "455554..", "45554...", "4544....", "44......", "........"]), 12)
    # 12-15: sparkles
    ts.put(12, from_rows(["........", "...5....", "...5....", ".55555..", "...5....", "...5....", "........", "........"]), 12)
    ts.put(13, from_rows(["........", "........", "...4....", "..454...", "...4....", "........", "........", "........"]), 12)
    ts.put(14, from_rows(["5.....5.", ".5...5..", "..5.5...", "...5....", "..5.5...", ".5...5..", "5.....5.", "........"]), 12)
    ts.put(15, from_rows(["........", "........", "........", "...6....", "........", "........", "........", "........"]), 12)
    # 16-31: explosion, 4 frames of 2x2 tiles (fx palette)
    rnd = random.Random(3)
    for f in range(4):
        img = [[0] * 16 for _ in range(16)]
        r = [4, 7, 8, 7][f]
        for y in range(16):
            for x in range(16):
                d = math.hypot(x - 7.5, y - 7.5) + rnd.random() * 2.2
                if f < 3:
                    if d < r * 0.45:
                        img[y][x] = 5 if f < 2 else 4
                    elif d < r * 0.75:
                        img[y][x] = 4 if f < 2 else 3
                    elif d < r:
                        img[y][x] = 3 if f < 2 else 2
                    elif d < r + 1.2 and f > 0:
                        img[y][x] = 2 if f < 2 else 1
                else:
                    if r - 2.5 < d < r and rnd.random() < 0.45:
                        img[y][x] = rnd.choice([1, 2, 3])
        rows = [''.join(str(v) if v else '.' for v in row) for row in img]
        for i, t in enumerate(grid_tiles(rows, 2, 2)):
            ts.put(16 + f * 4 + i, t, 12)
    # 32: quark orb (block palette roles 1..6, recolored by palette)
    ts.put(32, from_rows(["..1111..", ".133331.", "13665331", "13655331", "13333321", "13333221", ".122221.", "..1111.."]), 3)
    # 33: small quark orb
    ts.put(33, from_rows(["........", "..1111..", ".136531.", ".135331.", ".133221.", "..1111..", "........", "........"]), 3)
    # 34: block-shaped particle (for clear debris)
    ts.put(34, from_rows(["........", "..5554..", "..5332..", "..4321..", "..4211..", "........", "........", "........"]), 3)
    ts.save('sprites.tileset.json')
    return ts

# ---- Overlays ---------------------------------------------------------------
def cell(tile=0, pal=0, alt=False, fx=False, fy=False):
    return {'tile': tile, 'paletteBank': pal, 'flipX': fx, 'flipY': fy, 'priority': False, 'chrAlt': alt}

def blank_overlay():
    return [[cell() for _ in range(40)] for _ in range(25)]

def text(ov, col, row, s, pal=0):
    for i, ch in enumerate(s):
        ov[row][col + i] = cell(ord(ch), pal)

def box(ov, c0, r0, c1, r1, fill=True):
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            top, bot, lef, rig = r == r0, r == r1, c == c0, c == c1
            if top and lef: t = 2
            elif top and rig: t = 4
            elif bot and lef: t = 7
            elif bot and rig: t = 9
            elif top: t = 3
            elif bot: t = 8
            elif lef: t = 5
            elif rig: t = 6
            else:
                if not fill:
                    continue
                t = 0
            ov[r][c] = cell(t, 1)

def save_overlay(name, ov):
    write(os.path.join(A, 'overlays', '%s.overlay.json' % name.lower()),
          {'format': 'clementina-overlay', 'version': 1, 'id': 'overlay:%s' % name.lower(), 'name': name,
           'tilesetId': 'tileset:ui', 'altTilesetId': 'tileset:logo',
           'cells': [c for row in ov for c in row], 'placeholders': []})

LOGO_PALS = [3, 4, 5, 6, 7, 8, 9, 3, 4]

def make_overlays():
    # --- HUD (game screen) ---
    ov = blank_overlay()
    # left decorative column 0-1 and pillar at 2, right pillar at 19
    for r in range(25):
        ov[r][0] = cell(1, 1)
        ov[r][1] = cell(10, 1)
        ov[r][2] = cell(10, 1)
        ov[r][19] = cell(10, 1)
    for c in range(0, 20):
        ov[24][c] = cell(11, 1)
    ov[22][2] = cell(12, 2)
    ov[22][19] = cell(13, 2)
    box(ov, 20, 0, 39, 24, fill=False)
    text(ov, 23, 2, 'SCORE', 2)
    text(ov, 23, 5, 'HI-SCORE', 2)
    text(ov, 23, 8, 'STAGE', 2)
    text(ov, 23, 12, 'SHIPS', 2)
    text(ov, 23, 15, 'FORMATION', 2)
    text(ov, 23, 18, 'LAST RECT', 2)
    text(ov, 22, 21, 'Z FIRE  X RUSH', 0)
    text(ov, 22, 22, 'ENTER PAUSE', 0)
    save_overlay('Hud', ov)

    # --- Title ---
    ov = blank_overlay()
    rows = logo_cells('QUARKFALL', LOGO_PALS)
    for ty in range(4):
        for tx in range(36):
            t, p = rows[ty][tx]
            if t:
                ov[2 + ty][2 + tx] = cell(t, p, alt=True)
    text(ov, 7, 7, '- A QUANTUM BLOCK PUZZLE -', 2)
    text(ov, 15, 12, 'START GAME', 0)
    text(ov, 15, 14, 'STAGE', 0)
    text(ov, 11, 18, 'HI-SCORE', 2)
    text(ov, 5, 21, 'ARROWS MOVE  Z FIRE  X RUSH', 0)
    text(ov, 6, 23, 'FOR CLEMENTINA 6502  2026', 2)
    save_overlay('Title', ov)

    # --- Ending ---
    ov = blank_overlay()
    for ty in range(4):
        for tx in range(36):
            t, p = rows[ty][tx]
            if t:
                ov[1 + ty][2 + tx] = cell(t + 16, p, alt=True)
    text(ov, 11, 7, 'CONGRATULATIONS!', 0)
    text(ov, 4, 10, 'THE QUARK CORE IS STABLE AGAIN.', 0)
    text(ov, 4, 12, 'EVERY FORMATION HAS BEEN SQUARED', 0)
    text(ov, 4, 13, 'AWAY AND THE STARS SHINE ON.', 0)
    text(ov, 13, 16, 'FINAL SCORE', 2)
    text(ov, 9, 21, 'PRESS ENTER TO RETURN', 2)
    save_overlay('Ending', ov)

# ---- Preview PNGs ------------------------------------------------------------
def preview(ts, fname, palmap=None):
    try:
        from PIL import Image
    except ImportError:
        return
    img = Image.new('RGB', (16 * 9 * 2, 16 * 9 * 2), (40, 0, 40))
    for i in range(256):
        p = ts.pal[i] if palmap is None else palmap
        cols = PAL[p][1]
        for y in range(8):
            for x in range(8):
                v = ts.tiles[i][y][x]
                c = cols[v] if v or p in (10, 13, 14, 15) or ts.name.startswith('Zone') else (255, 0, 255)
                for dy in range(2):
                    for dx in range(2):
                        img.putpixel(((i % 16) * 9 * 2 + x * 2 + dx, (i // 16) * 9 * 2 + y * 2 + dy), c)
    os.makedirs(os.path.join(ROOT, 'tools', 'preview'), exist_ok=True)
    img.save(os.path.join(ROOT, 'tools', 'preview', fname))

def main():
    write_palettes()
    for d in ['tilesets', 'overlays', 'backgrounds']:
        p = os.path.join(A, d)
        if os.path.isdir(p):
            for f in os.listdir(p):
                os.remove(os.path.join(p, f))
    ui = make_ui(); preview(ui, 'ui.png')
    lg = make_logo(); preview(lg, 'logo.png')
    preview(make_zone(1, 'NEBULA', 'gem', 10), 'zone1.png')
    preview(make_zone(2, 'CRYSTAL', 'crystal', 13), 'zone2.png')
    preview(make_zone(3, 'CORE', 'core', 14), 'zone3.png')
    preview(make_space(), 'space.png')
    preview(make_sprites(), 'sprites.png')
    make_overlays()
    print('art written')

if __name__ == '__main__':
    main()
