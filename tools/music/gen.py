#!/usr/bin/env python3
"""QUARKFALL music + SFX generator (original compositions).

Writes Clementina portable audio assets into
the project's assets/{instruments,songs,sounds}.

Notation
  melody tokens:  c5:4  c#5:2  bb4:1  r:2 (rest)  ~e5:2 (legato/tie from previous)
                  pitch = 12*octave + semitone, so c4=48, a4=57 (=440 Hz), c5=60
  chords:         "Am", "F", "G7", "Dm7", "Fmaj7", "Bdim", "Asus4", "Eb"
  drums:          16-char strings per bar; each hit lasts until the next hit.
"""
import json, os, re, sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'assets')
SPB, BAR = 4, 16  # 16th-note steps, 4/4
# WAVEFORM bits.
SINE, TRI, SAW, PULSE, NOISE = 0x08, 0x10, 0x20, 0x40, 0x80

# ---------------------------------------------------------------- instruments
INSTR = {
    # name: (wave, pulse, attack, decay, sustain, release, volume)
    'Lead':      (PULSE,  64, 0, 5,  9, 3, 150),   # 25% pulse lead
    'Square':    (PULSE, 128, 0, 4,  8, 3, 140),   # 50% square lead
    'LeadThin':  (PULSE,  32, 0, 4,  9, 2, 160),   # 12.5% pulse, nasal/tense
    'Arp':       (PULSE,  32, 0, 3,  3, 2, 100),   # plucky arpeggio
    'SawArp':    (SAW, 128, 0, 3,  4, 2,  85),   # saw arpeggio
    'SawPad':    (SAW, 128, 1, 6,  8, 4,  80),   # sustained saw counter-line
    'Stab':      (PULSE,  48, 0, 2,  0, 1, 120),   # funky offbeat chord stab
    'Bell':      (PULSE, 128, 0, 7,  5, 6, 120),   # fanfare harmony
    'Lament':    (PULSE, 128, 1, 6,  8, 6, 140),   # game-over lead
    'Bass':      (TRI, 128, 0, 6, 12, 2, 255),   # triangle bass
    'BassPulse': (PULSE,  96, 0, 4,  5, 1, 120),   # funky pulse bass
    'Kick':      (SINE, 128, 0, 4,  0, 1, 255),   # low sine thump
    'Tom':       (TRI, 128, 0, 4,  0, 2, 230),
    'Snare':     (NOISE, 128, 0, 3,  0, 2, 160),
    'Hat':       (NOISE, 128, 0, 1,  0, 1,  90),
    'OpenHat':   (NOISE, 128, 0, 4,  0, 3,  80),
    'Crash':     (NOISE, 128, 0, 8,  0, 8, 110),
}
def iid(name): return 'instrument:' + re.sub(r'(?<!^)(?=[A-Z])', '-', name).lower()
def ifile(name): return re.sub(r'(?<!^)(?=[A-Z])', '-', name).lower()

DRUM = {  # char -> (instrument, pitch)
    'k': ('Kick', 28), 't': ('Tom', 40), 's': ('Snare', 38), 'h': ('Hat', 47),
    'o': ('OpenHat', 46), 'c': ('Crash', 44),
}

# ---------------------------------------------------------------- notation
SEMI = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}
def pitch(tok):
    m = re.fullmatch(r'([a-g])([#b]?)(\d)', tok)
    if not m: raise ValueError(tok)
    p = SEMI[m[1]] + {'': 0, '#': 1, 'b': -1}[m[2]] + 12 * int(m[3])
    assert 0 <= p <= 95, tok
    return p

def mel(s, inst, check_bar=True):
    """Parse melody tokens -> list of (relstep, len, pitch|None, inst, legato)."""
    out, t = [], 0
    for tok in s.split():
        leg = tok.startswith('~'); tok = tok.lstrip('~')
        n, l = tok.split(':'); l = int(l)
        out.append((t, l, None if n == 'r' else pitch(n), inst, leg))
        t += l
    if check_bar and t % BAR: raise ValueError(f'phrase {t} steps not bar multiple: {s}')
    return out, t

def bars(lst, inst):
    """List of per-bar melody strings, each must be exactly one bar."""
    out, t = [], 0
    for b in lst:
        ev, n = mel(b, inst)
        if n != BAR: raise ValueError(f'bar has {n} steps: {b}')
        out += [(t + s, l, p, i, g) for s, l, p, i, g in ev]
        t += n
    return out, t

QUAL = {'': [0, 4, 7], 'm': [0, 3, 7], '7': [0, 4, 7, 10], 'm7': [0, 3, 7, 10],
        'maj7': [0, 4, 7, 11], 'dim': [0, 3, 6], 'sus4': [0, 5, 7], '5': [0, 7]}
def chord(name):
    m = re.fullmatch(r'([A-G])([#b]?)(.*)', name)
    return (SEMI[m[1].lower()] + {'': 0, '#': 1, 'b': -1}[m[2]]) % 12, QUAL[m[3]]

def tones(name, low):
    """Chord tones ascending from the root placed in [low, low+11]."""
    r, iv = chord(name)
    root = low + (r - low) % 12
    return lambda i: root + iv[i % len(iv)] + 12 * (i // len(iv))

def arp(chords, pattern, step, inst, low=55):
    """One chord per bar; pattern = chord-tone indexes, cycled, each `step` long."""
    out = []
    for b, c in enumerate(chords):
        tn = tones(c, low)
        pat = pattern[b % len(pattern)] if isinstance(pattern[0], list) else pattern
        for k in range(BAR // step):
            out.append((b * BAR + k * step, step, tn(pat[k % len(pat)]), inst, False))
    return out, len(chords) * BAR

def held(chords, idxs, inst, low=55, split=(16,)):
    """Sustained chord tones per bar (counter-line): idxs[k] for each split segment."""
    out = []
    for b, c in enumerate(chords):
        tn, t = tones(c, low), 0
        for k, l in enumerate(split):
            out.append((b * BAR + t, l, tn(idxs[k % len(idxs)]), inst, False)); t += l
    return out, len(chords) * BAR

def bass(chords, pattern, inst='Bass', low=28):
    """pattern: list of (step, semitones-from-root, len) or per-bar list of such."""
    out = []
    for b, c in enumerate(chords):
        r, _ = chord(c.split('/')[0])
        root = low + (r - low) % 12
        pat = pattern[b % len(pattern)] if isinstance(pattern[0], list) else pattern
        for s, iv, l in pat:
            out.append((b * BAR + s, l, root + iv, inst, False))
    return out, len(chords) * BAR

def drums(lst):
    out = []
    for b, pat in enumerate(lst):
        assert len(pat) == BAR, pat
        hits = [i for i, ch in enumerate(pat) if ch != '.']
        for j, i in enumerate(hits):
            end = hits[j + 1] if j + 1 < len(hits) else BAR
            inst, p = DRUM[pat[i]]
            out.append((b * BAR + i, end - i, p, inst, False))
    return out, len(lst) * BAR

class Track:
    def __init__(self): self.ev, self.t = [], 0
    def add(self, seq):
        ev, n = seq
        self.ev += [(self.t + s, l, p, i, g) for s, l, p, i, g in ev]
        self.t += n
        return self

def song(key, name, bpm, tracks, pans, loop=None, length=None):
    length = length or max(t.t for t in tracks)
    voices = []
    for t, pan in zip(tracks, pans):
        notes, cursor = [], 0
        for s, l, p, i, g in sorted(t.ev):
            assert s >= cursor, (name, s, cursor)
            assert s + l <= length, (name, s, l, length)
            cursor = s + l
            if p is None: continue
            n = {'step': s, 'length': l, 'pitch': p, 'instrumentId': iid(i)}
            if g: n['legato'] = True
            notes.append(n)
        assert notes, name
        voices.append({'pan': pan, 'notes': notes})
    d = {'format': 'clementina-song', 'version': 1, 'id': 'song:' + key, 'name': name,
         'bpm': bpm, 'stepsPerBeat': SPB, 'beatsPerBar': 4, 'length': length}
    if loop is not None: d['loopStart'] = loop
    d['voices'] = voices
    SONGS[key] = d

SONGS = {}
rep = lambda x, n: x * n

# ============================================================== TITLE (C major)
def title():
    intro_ch = ['C', 'Ab', 'Bb', 'G']
    A_ch = ['C', 'Em', 'F', 'G', 'Am', 'F', 'D', 'G']
    B_ch = ['F', 'G', 'Em', 'Am', 'Dm', 'G', 'Ab', 'Bb']
    intro = ['c5:2 c5:1 c5:1 g5:4 e5:2 g5:2 c6:4',
             'c6:4 eb6:4 c6:2 ab5:2 eb5:4',
             'd6:4 f6:4 d6:2 bb5:2 f5:4',
             'd6:4 b5:4 g5:4 d5:2 b4:2']
    A = ['g4:2 c5:2 e5:2 g5:6 e5:2 g5:2',
         'b5:4 a5:2 g5:2 e5:4 d5:2 e5:2',
         'f5:3 e5:1 f5:2 a5:2 c6:4 a5:4',
         'g5:6 f5:2 e5:2 d5:2 b4:4',
         'a4:2 c5:2 e5:2 a5:6 g5:2 a5:2',
         'c6:4 a5:2 f5:2 a5:4 c6:2 d6:2',
         'd6:3 c6:1 a5:2 f#5:2 d5:4 f#5:4',
         'g5:8 f5:2 e5:2 d5:2 b4:2']
    A2end = 'g5:6 a5:2 g5:2 f5:2 e5:2 d5:2'
    B = ['a5:4 c6:4 a5:2 g5:2 f5:4',
         'g5:4 b5:4 d6:4 b5:4',
         'e5:2 g5:2 b5:4 a5:2 g5:2 e5:4',
         'a5:12 r:2 e5:2',
         'f5:4 a5:4 d6:4 c6:2 a5:2',
         'b5:4 d6:2 b5:2 g5:4 f5:2 g5:2',
         'ab5:4 c6:2 eb6:6 c6:2 ab5:2',
         'bb5:4 d6:2 bb5:2 f5:2 bb5:2 d6:2 f6:2']
    A3 = ['c6:6 b5:2 c6:2 g5:2 e5:2 g5:2'] + A[1:]
    lead = Track().add(bars(intro, 'Lead')).add(bars(A, 'Lead')) \
        .add(bars(A[:7] + [A2end], 'Lead')).add(bars(B, 'Lead')).add(bars(A3, 'Lead'))

    harm_intro = ['e4:2 e4:1 e4:1 c5:4 g4:2 c5:2 e5:4',
                  'ab5:4 c6:4 ab5:2 eb5:2 c5:4',
                  'bb5:4 d6:4 bb5:2 f5:2 d5:4',
                  'b5:4 g5:4 d5:4 b4:2 g4:2']
    harm = Track().add(bars(harm_intro, 'Bell')) \
        .add(arp(A_ch, [0, 2, 3, 2, 1, 2, 3, 2], 2, 'Arp')) \
        .add(arp(A_ch, [0, 1, 2, 3, 4, 3, 2, 1], 1, 'Arp')) \
        .add(held(B_ch, [1, 2], 'SawPad', low=53, split=(8, 8))) \
        .add(arp(A_ch, [0, 1, 2, 3, 4, 3, 2, 1], 1, 'Arp'))

    oct8 = [(i * 2, 0 if i % 2 == 0 else 12, 2) for i in range(8)]
    rootfifth = [(0, 0, 2), (2, 12, 2), (4, 7, 2), (6, 12, 2), (8, 0, 2), (10, 12, 2), (12, 7, 2), (14, 12, 2)]
    intro_bass = [(0, 0, 2), (2, 0, 1), (3, 0, 1), (4, 0, 4), (8, 0, 2), (10, 0, 2), (12, 0, 4)]
    bassT = Track().add(bass(intro_ch[:3], intro_bass)).add(bass(['G'], [(0, 0, 4), (4, 0, 4), (8, 0, 4), (12, 2, 2), (14, 4, 2)])) \
        .add(bass(A_ch, oct8)).add(bass(A_ch, rootfifth)) \
        .add(bass(B_ch, [(0, 0, 6), (6, 0, 2), (8, 12, 4), (12, 7, 4)])) \
        .add(bass(A_ch, oct8))

    rock = 'k.h.s.h.k.k.s.hh'
    rock2 = 'k.hhs.h.k.khs.hh'
    fill = 'k.h.s.h.k.s.ssss'
    half = 'k.h.h.h.s.h.hkh.'
    roll = 's.s.s.s.ssssssss'
    dr = ['c.ssk...s.s.k...', 'k...s...k.k.s...', 'k...s...k.k.s...', roll] \
        + ['c' + rock[1:]] + [rock] * 6 + [fill] \
        + ['c' + rock2[1:]] + [rock2] * 6 + [roll] \
        + ['c' + half[1:]] + [half] * 6 + [roll] \
        + ['c' + rock[1:]] + [rock] * 6 + [fill]
    drm = Track().add(drums(dr))
    song('title', 'Title', 144, [lead, harm, bassT, drm], [-12, 24, 0, -24], loop=4 * BAR)

# ============================================================== STAGE 1 (A minor, driving)
def stage1():
    A_ch = ['Am', 'F', 'G', 'Em', 'Am', 'F', 'G', 'E']
    B_ch = ['F', 'G', 'C', 'Am', 'Dm', 'G', 'E', 'E']
    C_ch = ['Am', 'Am', 'F', 'F', 'G', 'G', 'E', 'E']
    A = ['a4:2 a4:1 a4:1 e5:2 a4:2 c5:2 e5:2 d5:2 c5:2',
         'f5:3 e5:1 c5:2 a4:2 f5:4 e5:2 c5:2',
         'd5:2 d5:1 d5:1 g5:2 d5:2 b4:2 d5:2 g5:2 f5:2',
         'e5:6 g5:2 b5:4 e5:4',
         'a4:2 a4:1 a4:1 e5:2 a4:2 c5:2 e5:2 d5:2 c5:2',
         'c6:3 b5:1 a5:2 f5:2 a5:4 c6:2 a5:2',
         'b5:3 a5:1 g5:2 d5:2 b5:2 g5:2 d6:4',
         'e6:4 d6:2 b5:2 g#5:4 e5:4']
    A2end = 'e5:2 g#5:2 b5:2 e6:2 d6:2 b5:2 g#5:2 b5:2'
    B = ['a5:4 g5:2 f5:2 c5:4 f5:4',
         'g5:4 f5:2 d5:2 b4:4 d5:4',
         'e5:2 g5:2 c6:4 b5:2 c6:2 g5:4',
         'a5:8 e5:4 c5:4',
         'd5:2 f5:2 a5:4 g5:2 f5:2 d5:4',
         'b4:2 d5:2 g5:4 f5:2 d5:2 b4:4',
         'e5:2 g#5:2 b5:2 e6:2 b5:2 g#5:2 e5:2 g#5:2',
         'b5:8 a5:2 g#5:2 f#5:2 g#5:2']
    C = ['a5:6 b5:2 c6:4 b5:2 a5:2',
         'e5:12 r:4',
         'f5:6 g5:2 a5:4 g5:2 f5:2',
         'c5:12 r:4',
         'g5:6 a5:2 b5:4 a5:2 g5:2',
         'd5:8 g5:4 b5:4',
         'e6:6 d6:2 b5:4 g#5:4',
         'e5:4 g#5:2 b5:2 d6:2 b5:2 g#5:2 e5:2']
    lead = Track().add(bars(A, 'Square')).add(bars(A[:7] + [A2end], 'Square')) \
        .add(bars(B, 'Square')).add(bars(C, 'LeadThin'))
    harm = Track().add(arp(A_ch, [0, 1, 2, 1], 2, 'SawArp', low=52)) \
        .add(arp(A_ch, [0, 1, 2, 3, 2, 1], 1, 'Arp', low=57)) \
        .add(held(B_ch, [2, 1, 0, 1], 'SawPad', low=55, split=(4, 4, 4, 4))) \
        .add(arp(C_ch, [[0, 1, 2, 3], [3, 2, 1, 0]], 1, 'Arp', low=57))
    drive = [(i * 2, 12 if i in (3, 7) else 0, 2) for i in range(8)]
    gallop = [(0, 0, 2), (2, 0, 1), (3, 0, 1), (4, 12, 2), (6, 0, 1), (7, 0, 1),
              (8, 0, 2), (10, 0, 1), (11, 0, 1), (12, 7, 2), (14, 12, 2)]
    bassT = Track().add(bass(A_ch, drive)).add(bass(A_ch, gallop)) \
        .add(bass(B_ch, drive)).add(bass(C_ch, [(0, 0, 4), (4, 0, 2), (6, 12, 2), (8, 0, 4), (12, 7, 4)]))
    beat = 'k.h.s.hkk.h.s.h.'
    beat2 = 'k.hhs.hkk.hhs.hh'
    fill = 'k.h.s.hks.ssssss'
    build = 'k.h.k.h.k.h.k.h.'
    dr = ['c' + beat[1:]] + [beat] * 6 + [fill] + ['c' + beat2[1:]] + [beat2] * 6 + [fill] \
        + ['c' + beat[1:]] + [beat] * 6 + ['s.s.s.s.ssssssss'] \
        + ['c...k...s...k...', 'k...k...s...k...'] * 2 + [build, build, 'k.s.k.s.ssssssss', 'ssssssssk.s.ssss']
    drm = Track().add(drums(dr))
    song('stage1', 'Stage1', 152, [lead, harm, bassT, drm], [12, -28, 0, 24], loop=0)

# ============================================================== STAGE 2 (D dorian funk)
def stage2():
    A_ch = ['Dm7', 'G7', 'Dm7', 'G7', 'Fmaj7', 'Em7', 'A7', 'A7']
    B_ch = ['Bbmaj7', 'C', 'Am7', 'Dm7', 'Bb', 'C', 'A7', 'A7']
    A = ['r:2 d5:1 f5:1 r:1 a5:2 g5:1 f5:2 d5:2 r:2 c5:2',
         'r:2 b4:1 d5:1 r:1 f5:2 e5:1 d5:4 r:2 b4:2',
         'a5:1 r:1 a5:1 c6:3 a5:2 g5:1 f5:1 r:2 d5:2 f5:2',
         'g5:3 f5:1 r:2 d5:2 r:2 b4:1 c5:1 d5:4',
         'e5:2 f5:1 a5:3 c6:2 e6:3 c6:1 r:2 a5:2',
         'g5:2 r:1 g5:1 b5:2 d6:3 b5:1 g5:2 e5:4',
         'a5:3 g5:1 r:2 d5:2 g5:1 a5:1 r:2 c#6:4',
         'c#6:2 r:2 e5:1 g5:1 a5:2 r:2 g5:1 e5:1 c#5:2 e5:2']
    B = ['d6:4 r:1 c6:1 bb5:2 a5:2 f5:2 r:2 d5:2',
         'e5:3 g5:3 c6:2 r:2 bb5:1 a5:1 g5:4',
         'a5:2 r:1 e5:1 g5:2 a5:2 r:2 c6:2 b5:1 a5:1 r:2',
         'f5:6 e5:1 d5:1 r:4 a4:2 c5:2',
         'd5:2 f5:2 bb5:3 a5:1 r:2 f5:2 d6:4',
         'c6:3 bb5:1 r:2 g5:2 e5:3 g5:1 r:2 c6:2',
         'c#6:3 b5:1 a5:2 g5:2 e5:2 c#5:2 e5:2 g5:2',
         'a5:8 r:4 a4:1 c5:1 d5:2']
    lead = Track().add(bars(A, 'Lead')).add(bars(A, 'Lead')).add(bars(B, 'Lead')).add(bars(A, 'Lead'))

    def stabs(chs, positions, idx):
        out = []
        for b, c in enumerate(chs):
            tn = tones(c, 60)
            for j, p in enumerate(positions):
                end = positions[j + 1] if j + 1 < len(positions) else BAR
                out.append((b * BAR + p, end - p, tn(idx[j % len(idx)]), 'Stab', False))
        return out, len(chs) * BAR
    pos1, pos2 = [2, 6, 7, 10, 14], [0, 3, 6, 10, 11, 14]
    harm = Track().add(stabs(A_ch, pos1, [1, 3, 2, 1, 3])) \
        .add(stabs(A_ch, pos2, [2, 1, 3, 1, 2, 3])) \
        .add(held(B_ch, [1, 2, 3, 2], 'SawPad', low=55, split=(6, 2, 4, 4))) \
        .add(stabs(A_ch, pos1, [1, 3, 2, 1, 3]))
    funk = [(0, 0, 3), (3, 0, 1), (6, 12, 2), (8, 10, 1), (10, 7, 2), (13, 0, 1), (14, 12, 2)]
    funk2 = [(0, 0, 2), (2, 12, 1), (3, 0, 2), (6, 0, 1), (7, 12, 2), (10, 7, 1), (11, 10, 2), (14, 12, 1), (15, 0, 1)]
    walk = [(0, 0, 3), (3, 0, 1), (4, 12, 2), (6, 7, 2), (8, 0, 3), (11, 0, 1), (12, 10, 2), (14, 12, 2)]
    funkM = [(st, 9 if iv == 10 else iv, l) for st, iv, l in funk]
    pA = [funk, funk2, funk, funk2, funkM, funk2, funk, funk2]
    bassT = Track().add(bass(A_ch, pA, 'BassPulse', low=26)) \
        .add(bass(A_ch, pA, 'BassPulse', low=26)) \
        .add(bass(B_ch, [[(st, 9 if iv == 10 else iv, l) for st, iv, l in walk]] + [walk] * 3 + [[(st, 9 if iv == 10 else iv, l) for st, iv, l in walk]] + [walk] * 3, 'BassPulse', low=26)) \
        .add(bass(A_ch, pA, 'BassPulse', low=26))
    g1 = 'k..hs.hkh.k.s.hh'
    g2 = 'k.hhs.hkh.khs.ho'
    fill = 'k..hs.hks.ssk.ss'
    bB = 'k.h.s.hkh.k.s.o.'
    dr = ['c' + g1[1:]] + [g1, g2, g1, g1, g2, g1, fill] + [g1, g2] * 3 + [g1, fill] \
        + ['c' + bB[1:]] + [bB] * 6 + ['ssssk.ssk.s.ssss'] \
        + ['c' + g1[1:]] + [g1, g2, g1, g1, g2, g1, fill]
    drm = Track().add(drums(dr))
    song('stage2', 'Stage2', 128, [lead, harm, bassT, drm], [-16, 28, 0, -20], loop=0)

# ============================================================== STAGE 3 (E minor, tense)
def stage3():
    A_ch = ['Em', 'F', 'G', 'F', 'Em', 'F', 'D', 'B']
    B_ch = ['C', 'D', 'Bm', 'Em', 'C', 'D', 'B', 'B7']
    A = ['e5:2 b4:1 e5:1 f#5:2 g5:2 f#5:1 e5:1 b4:2 e5:4',
         'f5:2 c5:1 f5:1 g5:2 a5:2 g5:1 f5:1 c5:2 f5:4',
         'g5:2 d5:1 g5:1 a5:2 b5:2 a5:1 g5:1 d5:2 g5:4',
         'a5:4 g5:2 f5:2 c5:4 a4:4',
         'b5:2 b5:1 b5:1 c6:2 b5:2 a5:2 g5:2 f#5:2 g5:2',
         'c6:2 c6:1 c6:1 d6:2 c6:2 a5:2 f5:2 g5:2 a5:2',
         'f#5:3 a5:3 d6:2 c6:2 a5:2 f#5:2 d5:2',
         'd#5:4 f#5:4 b5:4 a5:2 f#5:2']
    B = ['g5:6 e5:2 c6:6 b5:2',
         'a5:6 f#5:2 d6:6 c6:2',
         'b5:4 a5:2 f#5:2 d5:4 f#5:4',
         'e5:8 g5:4 b5:4',
         'c6:6 b5:2 g5:4 e5:4',
         'd6:6 c6:2 a5:4 f#5:4',
         'd#6:4 b5:2 f#5:2 d#5:4 f#5:4',
         'a5:2 b5:2 a5:2 f#5:2 d#5:2 f#5:2 a5:2 b5:2']
    lead = Track().add(bars(A, 'LeadThin')).add(bars(A, 'Square')).add(bars(B, 'LeadThin')).add(bars(A, 'LeadThin'))
    harm = Track().add(arp(A_ch, [0, 1, 2, 1], 1, 'SawArp', low=52)) \
        .add(arp(A_ch, [0, 2, 3, 2, 1, 2, 4, 2], 1, 'Arp', low=55)) \
        .add(held(B_ch, [0, 1, 2, 1], 'SawPad', low=52, split=(4, 4, 4, 4))) \
        .add(arp(A_ch, [0, 1, 2, 3], 1, 'SawArp', low=52))
    gallop = [(0, 0, 2), (2, 0, 1), (3, 0, 1), (4, 0, 2), (6, 0, 1), (7, 0, 1),
              (8, 0, 2), (10, 0, 1), (11, 0, 1), (12, 12, 2), (14, 0, 1), (15, 12, 1)]
    pump = [(i * 2, 0 if i % 4 != 3 else 12, 2) for i in range(8)]
    bassT = Track().add(bass(A_ch, gallop)).add(bass(A_ch, gallop)).add(bass(B_ch, pump)).add(bass(A_ch, gallop))
    t1 = 'k.hks.hhk.hks.hh'
    t2 = 'khhhs.hhkkhhs.hs'
    fill = 'k.hks.hhs.ssssss'
    tom = 'k.h.s.h.t.ttt.tt'
    dr = ['c' + t1[1:]] + [t1] * 6 + [fill] + ['c' + t2[1:]] + [t2] * 6 + [tom] \
        + ['c...s...k.k.s...', 'k...s...k.k.s...'] * 3 + ['k.h.s.h.k.h.s.h.', 'ssssssssssssssss'] \
        + ['c' + t1[1:]] + [t1] * 6 + [fill]
    drm = Track().add(drums(dr))
    song('stage3', 'Stage3', 168, [lead, harm, bassT, drm], [10, -30, 0, 26], loop=0)

# ============================================================== CLEAR (fanfare, no loop)
def clear():
    L = 28
    lead = Track().add(mel('c5:2 e5:2 g5:2 c6:4 ab5:2 bb5:2 c6:12 r:2', 'Lead', False)[0:1] + (L,))
    harm = Track().add(mel('e4:2 g4:2 c5:2 g5:4 eb5:2 f5:2 e5:12 r:2', 'Bell', False)[0:1] + (L,))
    bs = Track().add(mel('c3:2 c3:2 c3:2 c3:4 ab2:2 bb2:2 c3:12 r:2', 'Bass', False)[0:1] + (L,))
    drm = Track().add(drums(['ssssssssc.k.k.k.']))
    drm.add(([(0, 12, 44, 'Crash', False)], 12))
    song('clear', 'Clear', 150, [lead, harm, bs, drm], [-12, 20, 0, -20], loop=None, length=L)

# ============================================================== GAME OVER (no loop)
def gameover():
    L = 32
    lead = Track().add(mel('eb5:4 d5:4 db5:4 c5:4 b4:4 g4:4 c5:8', 'Lament'))
    harm = Track().add(mel('c5:4 bb4:4 ab4:4 ab4:4 f4:4 d4:4 eb4:8', 'SawPad'))
    bs = Track().add(mel('c3:4 bb2:4 ab2:4 f2:4 g2:8 c2:8', 'Bass'))
    drm = Track().add(drums(['k.......t.......', 'k.......c.......']))
    song('gameover', 'GameOver', 110, [lead, harm, bs, drm], [-10, 18, 0, -18], loop=None, length=L)

# ============================================================== ENDING (F major, triumphant)
def ending():
    A_ch = ['F', 'C', 'Dm', 'Bb', 'F', 'C', 'Bb', 'C']
    B_ch = ['Bb', 'C', 'Am', 'Dm', 'Gm', 'C', 'Db', 'Eb']
    A = ['c5:2 f5:2 a5:2 c6:6 a5:2 c6:2',
         'e6:4 d6:2 c6:2 g5:4 e5:2 g5:2',
         'f5:2 a5:2 d6:4 c6:2 a5:2 f5:4',
         'd6:6 c6:2 bb5:4 f5:4',
         'a5:2 a5:1 a5:1 c6:4 a5:2 f5:2 c6:4',
         'e6:2 e6:1 e6:1 g6:4 e6:2 c6:2 g5:4',
         'f6:4 d6:2 bb5:2 d6:4 f5:4',
         'e6:8 d6:2 c6:2 bb5:2 g5:2']
    B = ['d6:6 f6:2 d6:4 bb5:4',
         'c6:6 e6:2 c6:4 g5:4',
         'a5:4 c6:4 e6:4 c6:4',
         'd6:8 a5:4 f5:4',
         'g5:4 bb5:4 d6:4 bb5:4',
         'c6:4 e6:4 g6:8',
         'f6:4 db6:4 ab5:4 db6:4',
         'g5:4 bb5:4 eb6:4 g6:4']
    A3 = ['a5:6 g5:2 f5:2 a5:2 c6:4'] + A[1:]
    lead = Track().add(bars(A, 'Lead')).add(bars(A, 'Square')).add(bars(B, 'Lead')).add(bars(A3, 'Lead'))
    harm = Track().add(arp(A_ch, [0, 1, 2, 3, 2, 1, 2, 3], 2, 'Arp', low=53)) \
        .add(held(A_ch, [1, 2], 'SawPad', low=53, split=(8, 8))) \
        .add(arp(B_ch, [0, 1, 2, 3, 4, 3, 2, 1], 1, 'Arp', low=53)) \
        .add(arp(A_ch, [0, 1, 2, 3, 4, 3, 2, 1], 1, 'Arp', low=53))
    oct8 = [(i * 2, 0 if i % 2 == 0 else 12, 2) for i in range(8)]
    march = [(0, 0, 4), (4, 7, 2), (6, 0, 2), (8, 12, 4), (12, 7, 2), (14, 0, 2)]
    bassT = Track().add(bass(A_ch, oct8)).add(bass(A_ch, march)).add(bass(B_ch, oct8)).add(bass(A_ch, oct8))
    rock = 'k.h.s.h.k.k.s.hh'
    marchd = 'k.s.s.ssk.s.s.ss'
    fill = 'k.h.s.h.k.s.ssss'
    dr = ['c' + rock[1:]] + [rock] * 6 + [fill] + ['c' + marchd[1:]] + [marchd] * 6 + [fill] \
        + ['c' + rock[1:], rock, rock, rock, 'c' + rock[1:], rock, 'k...s...k...s.s.', 'ssssssssssssssss'] \
        + ['c' + rock[1:]] + [rock] * 6 + [fill]
    drm = Track().add(drums(dr))
    song('ending', 'Ending', 140, [lead, harm, bassT, drm], [-14, 26, 0, -22], loop=0)

# ============================================================== SOUND EFFECTS
def hz(f): return max(0, min(65535, round(f * 16)))
SOUNDS = {}
def sound(key, name, frames, pan=0, a=0, d=0, s=15, r=1):
    # Noise takes 16 new values a cycle; its f is how many it takes a second.
    SOUNDS[key] = {'format': 'clementina-sound', 'version': 2, 'id': 'sound:' + key, 'name': name,
                   'attack': a, 'decay': d, 'sustain': s, 'release': r, 'pan': pan,
                   'frames': [{'freq': round(hz(f) / 16) if w & NOISE else hz(f), 'volume': int(v), 'pulse': int(p),
                               'wave': w, 'gate': g}
                              for f, v, p, w, g in frames]}

def sfx():
    # Shoot: quick rising pulse zap, narrowing width (8 frames)
    sound('shoot', 'Shoot', [(400 * 1.28 ** i, 220 - 18 * i, 128 - 12 * i, PULSE, i < 7) for i in range(8)])
    # Stick: noise click then falling triangle thunk (6 frames)
    sound('stick', 'Stick', [(1200, 200, 128, NOISE, True)] +
          [(180 - 18 * i, 230 - 30 * i, 128, TRI, i < 4) for i in range(5)], r=2)
    # Clear: sparkly rising arpeggio, 2 frames per note (24 frames)
    notes = [72, 76, 79, 84, 76, 79, 84, 88, 79, 84, 88, 91]
    f = lambda n: 440 * 2 ** ((n - 57) / 12)
    sound('clear', 'Clear', [(f(n) * (1.0 if k == 0 else 1.006), 210 - 6 * i, 32 if k == 0 else 64, PULSE, i < 23)
                             for i, n in enumerate(notes) for k in range(2)], r=3)
    # Explode: falling noise burst with volume decay (40 frames)
    sound('explode', 'Explode', [(3600 * 0.93 ** i, 255 * (1 - i / 40) ** 1.5, 128, NOISE, i < 39) for i in range(40)], r=5)
    # Start: ascending chime G5 C6 E6 G6, then held G6 fading (18 frames)
    ch = [67, 72, 76, 79]
    fr = [(f(n), 200, 64, PULSE, True) for n in ch for _ in range(3)]
    fr += [(f(79), 200 - 30 * i, 64, PULSE, i < 5) for i in range(6)]
    sound('start', 'Start', fr, r=3)
    # Move: tiny blip (3 frames)
    sound('move', 'Move', [(1200, 150, 64, PULSE, True), (1800, 120, 64, PULSE, True), (1800, 60, 64, PULSE, False)])
    # Warn: two-tone alarm beep 880/1175 Hz (24 frames)
    sound('warn', 'Warn', [((880 if (i // 6) % 2 == 0 else 1175), 180, 128, PULSE, i % 6 != 5) for i in range(24)])

# ============================================================== write
def write():
    for d in ('instruments', 'songs', 'sounds'):
        os.makedirs(f'{OUT}/{d}', exist_ok=True)
    for n, (w, p, a, d, s, r, v) in INSTR.items():
        obj = {'format': 'clementina-instrument', 'version': 2, 'id': iid(n), 'name': n,
               'wave': w, 'pulse': p, 'attack': a, 'decay': d, 'sustain': s, 'release': r, 'volume': v}
        json.dump(obj, open(f'{OUT}/instruments/{ifile(n)}.instrument.json', 'w'), indent=2)
    for k, sd in SONGS.items():
        json.dump(sd, open(f'{OUT}/songs/{k}.song.json', 'w'), indent=1)
    for k, sd in SOUNDS.items():
        json.dump(sd, open(f'{OUT}/sounds/{k}.sound.json', 'w'), indent=1)

if __name__ == '__main__':
    for fn in (title, stage1, stage2, stage3, clear, gameover, ending, sfx): fn()
    write()
    for k, s in SONGS.items():
        secs = s['length'] * 60 / (s['bpm'] * SPB)
        print(f"{s['id']:14} bpm={s['bpm']} len={s['length']} loop={s.get('loopStart')} {secs:.1f}s "
              f"notes={[len(v['notes']) for v in s['voices']]}")
