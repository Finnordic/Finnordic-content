"""Procedural, original music generator: one unique track per reel.

Usage: python3 gen_music.py <seed-string> <duration-seconds> <out.wav> [genre]
Deterministic per seed. Genres: house, trap, lofi, amapiano, synthpop, phonk, reggaeton, ukg
"""
import hashlib
import sys
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
GENRES = ["house", "trap", "lofi", "amapiano", "synthpop", "phonk", "reggaeton", "ukg"]
TEMPO = {"house": (120, 126), "trap": (138, 150), "lofi": (78, 90), "amapiano": (110, 114),
         "synthpop": (100, 118), "phonk": (128, 140), "reggaeton": (90, 98), "ukg": (130, 134)}
MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]
PROGS_MIN = [[0, 5, 2, 6], [0, 3, 5, 4], [0, 6, 5, 6], [0, 5, 3, 4], [0, 3, 6, 2], [0, 2, 5, 6], [5, 6, 0, 0], [0, 4, 5, 3]]
PROGS_MAJ = [[0, 4, 5, 3], [5, 3, 0, 4], [0, 5, 3, 4], [1, 4, 0, 5], [3, 4, 2, 5], [0, 3, 4, 3], [3, 0, 4, 5], [0, 2, 3, 4]]


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lp(x, fc, order=2):
    fc = min(max(fc, 20), SR / 2 - 100)
    return sosfilt(butter(order, fc, "low", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return sosfilt(butter(order, min(fc, SR / 2 - 100), "high", fs=SR, output="sos"), x)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, min(hi, SR / 2 - 100)], "band", fs=SR, output="sos"), x)


def env(n, a=0.005, d=0.1, s=0.0, r=0.05, hold=None):
    """Simple ADSR over n samples; hold = sustain length in seconds."""
    t = np.arange(n) / SR
    e = np.ones(n)
    ai = t < a
    e[ai] = t[ai] / max(a, 1e-6)
    di = (t >= a)
    e[di] = s + (1 - s) * np.exp(-(t[di] - a) / max(d, 1e-6))
    if hold is not None:
        ri = t > hold
        e[ri] *= np.exp(-(t[ri] - hold) / max(r, 1e-6))
    return e


def saw(f, t, phase=0.0):
    return 2 * ((f * t + phase) % 1.0) - 1


def square(f, t, pw=0.5):
    return np.where((f * t) % 1.0 < pw, 1.0, -1.0)


# ---------------- instruments ----------------
def kick(rng, punch):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 45 + 110 * np.exp(-t * (30 + 20 * punch))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 7)
    x += 0.1 * np.exp(-t * 400) * rng.standard_normal(n)
    return np.tanh(1.6 * x)


def k808(freq, length, drive):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = freq * (1 + 1.5 * np.exp(-t * 40))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env(n, 0.002, 10, 1.0, 0.08, hold=length - 0.1)
    return np.tanh(drive * x) / np.tanh(drive)


def snare(rng, tone=190, length=0.22):
    n = int(length * SR)
    t = np.arange(n) / SR
    nz = bp(rng.standard_normal(n), 1500, 9000) * np.exp(-t * 22)
    body = np.sin(2 * np.pi * tone * t) * np.exp(-t * 30)
    return 0.8 * nz + 0.6 * body


def clap(rng):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    e = np.zeros(n)
    for off in (0, 0.011, 0.022):
        tt = t - off
        e += np.where(tt >= 0, np.exp(-np.clip(tt, 0, None) * 60), 0)
    e += np.exp(-t * 14) * 0.4
    return bp(rng.standard_normal(n), 900, 5000) * e


def hat(rng, open_=False):
    n = int((0.3 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    return hp(rng.standard_normal(n), 7000) * np.exp(-t * (12 if open_ else 90))


def shaker(rng):
    n = int(0.08 * SR)
    t = np.arange(n) / SR
    e = np.minimum(t / 0.015, 1) * np.exp(-t * 45)
    return bp(rng.standard_normal(n), 4000, 12000) * e


def rim(rng):
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1700 * t) + 0.5 * bp(rng.standard_normal(n), 2000, 6000)) * np.exp(-t * 120)


def cowbell(freq, length):
    n = int(length * SR)
    t = np.arange(n) / SR
    x = square(freq, t) + square(freq * 1.48, t)
    return bp(x, freq * 0.8, freq * 4) * np.exp(-t * 9)


def logdrum(freq, length):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = freq * (1 + 0.6 * np.exp(-t * 60))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.35 * np.sin(2 * ph)
    return np.tanh(2.2 * x * np.exp(-t * 6))


def ep(freq, length, bright):
    n = int(length * SR)
    t = np.arange(n) / SR
    idx = bright * np.exp(-t * 5)
    x = np.sin(2 * np.pi * freq * t + idx * np.sin(2 * np.pi * freq * t))
    x += 0.2 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 8)
    return x * env(n, 0.004, 1.2, 0.25, 0.12, hold=max(length - 0.12, 0.01))


def pluck(freq, length, cutoff, rng):
    n = int(length * SR)
    t = np.arange(n) / SR
    x = saw(freq, t) + 0.5 * saw(freq * 1.005, t, rng.random())
    x = lp(x, cutoff)
    return x * np.exp(-t * (7 + freq / 300))


def bell(freq, length):
    n = int(length * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t + 2.0 * np.exp(-t * 4) * np.sin(2 * np.pi * freq * 3.5 * t))
    return x * np.exp(-t * 4) * np.minimum(t / 0.003, 1)


def supersaw(freq, length, rng, voices=5, det=0.012):
    n = int(length * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for v in range(voices):
        d = (v - (voices - 1) / 2) / max((voices - 1) / 2, 1) * det
        x += saw(freq * (1 + d), t, rng.random())
    return x / voices


def sqlead(freq, length, pw):
    n = int(length * SR)
    t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(t / 0.2, 1)
    ph = np.cumsum(freq * vib) / SR
    x = np.where(ph % 1.0 < pw, 1.0, -1.0)
    return lp(x, 3500) * env(n, 0.005, 0.3, 0.6, 0.06, hold=max(length - 0.06, 0.01))


def bassnote(freq, length, kind, rng):
    n = int(length * SR)
    t = np.arange(n) / SR
    if kind == "sine":
        x = np.sin(2 * np.pi * freq * t) + 0.15 * np.sin(4 * np.pi * freq * t)
    elif kind == "reese":
        x = lp(saw(freq, t) + saw(freq * 1.01, t, 0.3), 700)
    elif kind == "pluckbass":
        x = lp(saw(freq, t), 300 + 1800 * np.exp(-3)) * np.exp(-t * 6) * 1.6
    else:  # square-ish
        x = lp(square(freq, t), 900)
    return x * env(n, 0.004, 0.4, 0.8, 0.04, hold=max(length - 0.04, 0.01))


# ---------------- helpers ----------------
def place(buf, x, pos, gain=1.0):
    i = int(pos * SR)
    if i >= len(buf) or i < 0:
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += gain * x[: j - i]


def reverb(x, rng, decay=1.6, mix=0.25):
    n = int(decay * SR)
    t = np.arange(n) / SR
    irl = rng.standard_normal(n) * np.exp(-t * 6.9 / decay)
    irr = rng.standard_normal(n) * np.exp(-t * 6.9 / decay)
    irl, irr = lp(irl, 6000), lp(irr, 6000)
    irl /= np.sqrt(np.sum(irl ** 2)); irr /= np.sqrt(np.sum(irr ** 2))
    wl = fftconvolve(x, irl)[: len(x)]
    wr = fftconvolve(x, irr)[: len(x)]
    return np.stack([x + mix * wl, x + mix * wr])


def pan(x, p):
    p = (p + 1) / 2
    return np.stack([x * np.cos(p * np.pi / 2), x * np.sin(p * np.pi / 2)])


def chord_notes(scale, root, deg, octave_base, extended):
    notes = []
    for k in ([0, 2, 4, 6] if extended else [0, 2, 4]):
        d = deg + k
        notes.append(octave_base + root + scale[d % 7] + 12 * (d // 7))
    return notes


# ---------------- arranger ----------------
def make_track(seed, dur, genre=None):
    h = int(hashlib.sha256(seed.encode()).hexdigest(), 16)
    rng = np.random.default_rng(h % (2 ** 63))
    genre = genre or GENRES[h % len(GENRES)]
    lo, hi = TEMPO[genre]
    bpm = rng.uniform(lo, hi)
    beat = 60 / bpm
    bar = 4 * beat
    s16 = beat / 4
    root = int(rng.integers(0, 12))
    minor = rng.random() < (0.8 if genre in ("trap", "phonk", "ukg", "amapiano") else 0.5)
    scale = MINOR if minor else MAJOR
    prog = list((PROGS_MIN if minor else PROGS_MAJ)[rng.integers(0, 8)])
    if rng.random() < 0.3:
        prog = prog[1:] + prog[:1]
    extended = genre in ("lofi", "amapiano", "ukg", "house") or rng.random() < 0.3
    chord_bars = 1 if rng.random() < 0.7 else 2
    swing = 0.0
    if genre == "lofi":
        swing = rng.uniform(0.12, 0.22)
    elif genre in ("ukg", "amapiano"):
        swing = rng.uniform(0.08, 0.16)

    n = int((dur + 0.5) * SR)
    drums = np.zeros(n)
    bass = np.zeros(n)
    harm = np.zeros(n)
    lead = np.zeros(n)
    nbars = int(np.ceil(dur / bar)) + 1
    intro_bars = 0
    # sidechain envelope
    duck = np.ones(n)

    def tpos(b, step):
        p = b * bar + step * s16
        if step % 2 == 1:
            p += swing * s16
        return p

    K = kick(rng, rng.random())
    SN = snare(rng, rng.uniform(170, 230))
    CL = clap(rng)
    HC = hat(rng)
    HO = hat(rng, True)
    SH = shaker(rng)
    RM = rim(rng)

    # drum patterns (16 steps)
    if genre in ("house", "ukg"):
        kick_p = [0, 4, 8, 12] if genre == "house" else [0, 7, 10]
        snare_p = [4, 12]
        hat_p = [2, 6, 10, 14]
        closed = [i for i in range(16) if rng.random() < 0.5]
    elif genre == "trap":
        kick_p = sorted(set([0] + [int(x) for x in rng.choice([3, 6, 7, 10, 11, 14], 2, replace=False)]))
        snare_p = [8]
        hat_p = []
        closed = list(range(0, 16, 2))
    elif genre == "phonk":
        kick_p = [0, 6, 10]
        snare_p = [4, 12]
        hat_p = []
        closed = list(range(0, 16, 2))
    elif genre == "lofi":
        kick_p = [0, 7, 10] if rng.random() < 0.5 else [0, 3, 10]
        snare_p = [4, 12]
        hat_p = []
        closed = list(range(0, 16, 2))
    elif genre == "amapiano":
        kick_p = [0, 4, 8, 12]
        snare_p = []
        hat_p = [2, 6, 10, 14]
        closed = []
    elif genre == "reggaeton":
        kick_p = [0, 4, 8, 12]
        snare_p = [3, 6, 11, 14]
        hat_p = []
        closed = list(range(0, 16, 2))
    else:  # synthpop
        kick_p = [0, 8] + ([6] if rng.random() < 0.5 else [10])
        snare_p = [4, 12]
        hat_p = [2, 6, 10, 14] if rng.random() < 0.5 else []
        closed = list(range(0, 16, 2))

    bass_kind = {"house": "square", "ukg": "reese", "trap": "808", "phonk": "808", "lofi": "sine",
                 "amapiano": "log", "reggaeton": "808", "synthpop": "pluckbass"}[genre]
    harm_kind = {"house": "stab", "ukg": "ep", "trap": "bell", "phonk": "cowbell", "lofi": "ep",
                 "amapiano": "ep", "reggaeton": "pluck", "synthpop": "pad"}[genre]
    lead_kind = rng.choice(["pluck", "bell", "sq"]) if genre not in ("phonk",) else "cowbell"
    if genre == "lofi":
        lead_kind = rng.choice(["bell", "ep"])

    # melody motif over 2 bars (32 steps)
    density = rng.uniform(0.3, 0.55)
    rhythm = [i for i in range(32) if (i % 4 == 0 and rng.random() < 0.8) or rng.random() < density * 0.5]
    if len(rhythm) < 5:
        rhythm = sorted(set(rhythm + [0, 6, 12, 16, 22]))
    penta = [0, 2, 4, 7, 9] if not minor else [0, 3, 5, 7, 10]
    contour = np.cumsum(rng.integers(-2, 3, len(rhythm)))
    contour -= int(np.round(contour.mean()))
    motif = [(st, int(c)) for st, c in zip(rhythm, contour)]
    lead_oct = 72 if genre not in ("trap", "phonk") else 72
    answer_shift = int(rng.choice([0, 1, -1, 2]))

    bass_oct = 36 if bass_kind in ("808", "log") else 36
    trap_slide = genre in ("trap", "phonk", "reggaeton")

    for b in range(nbars):
        deg = prog[(b // chord_bars) % len(prog)]
        cn = chord_notes(scale, root, deg, 60 if harm_kind != "bell" else 72, extended)
        full = b >= intro_bars
        is_fill = (b % 4 == 3)
        # ---- drums
        if full:
            for st in kick_p:
                p = tpos(b, st)
                place(drums, K, p, 1.0)
                if genre not in ("trap", "phonk", "reggaeton", "lofi"):
                    i0 = int(p * SR)
                    L = int(beat * 0.9 * SR)
                    if i0 < n:
                        seg = 1 - 0.7 * np.exp(-np.arange(min(L, n - i0)) / SR * 9)
                        duck[i0:i0 + len(seg)] = np.minimum(duck[i0:i0 + len(seg)], seg)
            for st in snare_p:
                src = CL if genre in ("house", "trap", "phonk", "ukg") else SN
                if genre == "reggaeton":
                    src = SN * 0.8
                place(drums, src, tpos(b, st), 0.8)
            if genre == "amapiano":
                for st in (3, 7, 11, 15):
                    place(drums, SH, tpos(b, st), 0.35)
                for st in (6, 14):
                    place(drums, RM, tpos(b, st), 0.4)
            for st in hat_p:
                place(drums, HO, tpos(b, st), 0.25)
            for st in closed:
                place(drums, HC, tpos(b, st), 0.3 * (1 if st % 4 == 0 else 0.7))
            if genre in ("trap", "phonk") and rng.random() < 0.7:
                # hat roll
                start = int(rng.choice([12, 14, 6]))
                div = int(rng.choice([2, 3, 4]))
                for k in range(div * 2):
                    place(drums, HC, b * bar + start * s16 + k * (2 * s16) / (div * 2), 0.22)
            if is_fill and genre not in ("lofi",):
                for k in range(4):
                    place(drums, SN, b * bar + (12 + k) * s16, 0.3 + 0.12 * k)
        elif genre != "lofi":
            for st in range(0, 16, 4):
                place(drums, HC, tpos(b, st), 0.18)
        if genre == "lofi" and full:
            pass
        # ---- bass
        broot = bass_oct + root + scale[deg % 7]
        if full:
            if bass_kind == "808":
                for i, st in enumerate(kick_p):
                    nxt = kick_p[i + 1] if i + 1 < len(kick_p) else 16
                    L = (nxt - st) * s16
                    f = mtof(broot)
                    place(bass, k808(f, L, rng.uniform(1.5, 3.5) if genre != "reggaeton" else 1.4), tpos(b, st), 0.9)
                if trap_slide and rng.random() < 0.3:
                    place(bass, k808(mtof(broot + 12), 2 * s16, 2.0), tpos(b, 14), 0.6)
            elif bass_kind == "log":
                for st in sorted(set([3, 6, 10, 13] + ([14] if rng.random() < 0.5 else []))):
                    place(bass, logdrum(mtof(broot + (12 if rng.random() < 0.2 else 0)), 3 * s16), tpos(b, st), 0.8)
            else:
                pat = {"square": [2, 6, 10, 14], "reese": [0, 3, 6, 10, 13], "sine": [0, 10],
                       "pluckbass": [0, 2, 4, 6, 8, 10, 12, 14]}[bass_kind]
                for st in pat:
                    L = (2 if bass_kind in ("square", "pluckbass") else 3) * s16 if bass_kind != "sine" else 6 * s16
                    oct_ = 12 if (bass_kind == "pluckbass" and st % 4 == 2) else 0
                    place(bass, bassnote(mtof(broot + oct_), L, bass_kind, rng), tpos(b, st), 0.7)
        # ---- harmony
        if harm_kind in ("ep",):
            stabs = [0, 6, 10] if genre != "lofi" else [0]
            for st in stabs:
                L = bar if genre == "lofi" else 3 * s16
                for k, m in enumerate(cn):
                    place(harm, ep(mtof(m), L, 1.5), tpos(b, st) + 0.012 * k * (genre == "lofi"), 0.22)
        elif harm_kind == "stab":
            for st in ([2, 6, 10, 14] if rng.random() < 0.5 else [0, 3, 6, 10]):
                for m in cn:
                    x = supersaw(mtof(m), 2 * s16, rng, 3, 0.008)
                    x = lp(x, 2500) * env(len(x), 0.003, 0.12, 0.0)
                    place(harm, x, tpos(b, st), 0.28)
        elif harm_kind == "pad":
            for m in cn:
                x = supersaw(mtof(m), bar, rng)
                x = lp(x, 1800) * env(len(x), 0.08, 2, 0.8, 0.1, hold=bar - 0.1)
                place(harm, x, b * bar, 0.16)
        elif harm_kind == "pluck":
            for st in (0, 3, 6, 10, 12):
                for m in cn:
                    place(harm, pluck(mtof(m), 2 * s16, 2500, rng), tpos(b, st), 0.18)
        elif harm_kind == "bell":
            arp = cn + [cn[0] + 12]
            for k, st in enumerate(range(0, 16, 2)):
                place(harm, bell(mtof(arp[k % len(arp)]), 3 * s16), tpos(b, st), 0.2)
        elif harm_kind == "cowbell":
            pass  # phonk cowbell plays lead
        # ---- lead (motif)
        half = b % 2
        for st, c in motif:
            if not (half * 16 <= st < half * 16 + 16):
                continue
            local = st - half * 16
            deg_off = c + (answer_shift if (b // 2) % 2 == 1 and st >= 24 else 0)
            idx = deg_off
            m = lead_oct + root + penta[idx % 5] + 12 * (idx // 5)
            m = int(np.clip(m, 62, 90))
            L = 2 * s16
            g = 0.22 if full else 0.15
            if lead_kind == "pluck":
                x = pluck(mtof(m), L * 1.5, 4000, rng)
            elif lead_kind == "bell":
                x = bell(mtof(m), L * 2)
            elif lead_kind == "ep":
                x = ep(mtof(m), L * 2, 2.0)
            elif lead_kind == "cowbell":
                x = cowbell(mtof(m - 12) * 1.0, L * 1.5); g = 0.3
            else:
                x = sqlead(mtof(m), L, rng.uniform(0.25, 0.5)); g *= 0.6
            place(lead, x, tpos(b, local), g)

    # ---- mix
    harm *= duck
    lead *= (0.5 + 0.5 * duck)
    t = np.arange(n) / SR
    if intro_bars:
        # filter sweep in the intro
        cut_end = int(intro_bars * bar * SR)
        harm[:cut_end] = lp(harm[:cut_end], 900)
    def norm(x, target):
        r = np.sqrt(np.mean(x ** 2))
        return x * (target / r) if r > 1e-6 else x
    bass = lp(bass, 3000)
    # fixed stem balance so the melody stays audible in every genre
    drums = norm(drums, 1.0)
    bass = norm(bass, 0.85)
    harm = norm(harm, 0.55 if genre != "phonk" else 0.0001)
    lead = norm(lead, 0.75 if genre != "phonk" else 0.9)
    # hook lands immediately: impact at t=0
    imp = np.zeros(n); place(imp, kick(rng, 1.0), 0.0, 1.0); place(imp, hat(rng, True), 0.0, 0.8)
    drums += imp
    mix = (pan(drums, 0.0) + pan(bass, 0.0) +
           reverb(harm, rng, 1.8, 0.3) * 0.5 + 0.5 * pan(harm, -0.2) +
           reverb(lead, rng, 1.4, 0.35) * 0.55 + 0.45 * pan(lead, 0.25))
    if genre == "lofi":
        crackle = np.zeros(n)
        pops = rng.integers(0, n, int(dur * 8))
        crackle[pops] = rng.uniform(-0.3, 0.3, len(pops))
        crackle += 0.01 * lp(rng.standard_normal(n), 3000)
        mix += pan(hp(crackle, 1000), 0.0)
        mix = np.stack([lp(mix[0], 9000), lp(mix[1], 9000)])
    mix = hp(mix, 25)
    mix = np.tanh(1.3 * mix / (np.max(np.abs(mix)) + 1e-9))
    mix = mix[:, : int(dur * SR)]
    fade = int(0.8 * SR)
    mix[:, -fade:] *= np.linspace(1, 0, fade) ** 1.5
    mix[:, :int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))
    mix /= np.max(np.abs(mix)) + 1e-9
    mix *= 0.89
    return mix, dict(genre=genre, bpm=round(bpm, 1), key=root, minor=minor)


def write_wav(path, mix):
    pcm = (np.clip(mix.T, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    seed, dur, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    g = sys.argv[4] if len(sys.argv) > 4 else None
    mix, info = make_track(seed, dur, g)
    write_wav(out, mix)
    print(info)
