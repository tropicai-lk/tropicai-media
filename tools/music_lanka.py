"""Original calm music bed (piano, flute and violin since 29 Dec; Sudam found the sitar odd). Earlier: South Asian classical style, major scale only (Bilawal: Sa Re Ga Ma Pa Dha Ni).
Instruments, all synthesised here (safe to post anywhere): tanpura drone, sitar (with slides), violin (slow bowed
long notes), bansuri style flute and soft tabla (keherwa theka). Calm tempo, sparse melody, quiet mix.
usage: music_lanka.py out.wav seconds [seed] [mood: calm|bright]"""
import sys, wave
import numpy as np
SR = 44100
MAJOR = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16]  # Sa Re Ga Ma Pa Dha Ni Sa' Re' Ga'

def T(d): return np.arange(int(SR * d)) / SR

def tanpura(sa, d):
    t = T(d); s = np.zeros(len(t), np.float32)
    for k, fr in enumerate((sa * 1.5 / 2, sa, sa, sa / 2)):  # Pa Sa Sa Sa(low)
        j = 0
        while True:
            st = int((j * 4.0 + k * 1.0) * SR)
            if st >= len(t): break
            tt = t[: len(t) - st]
            tone = sum((0.85 ** h) * np.sin(2 * np.pi * fr * h * tt * (1 + 0.0004 * h)) for h in range(1, 10)) * np.exp(-0.6 * tt)
            s[st:] += 0.05 * tone.astype(np.float32); j += 1
    return s

def sitar(f, d, slide_from=None):
    t = T(d); fr = np.full(len(t), f)
    if slide_from:  # meend: slide into the note
        k = np.clip(t / 0.18, 0, 1); fr = slide_from + (f - slide_from) * (1 - (1 - k) ** 2)
    ph = 2 * np.pi * np.cumsum(fr) / SR; s = np.zeros(len(t))
    for h in range(1, 14):
        s += (1 / h ** 0.7) * np.sin(h * ph * (1 + 0.0012 * h)) * np.exp(-(1.6 + 0.55 * h) * t)
    s = np.tanh(1.4 * s) * 0.7  # jawari buzz
    att = np.clip(t / 0.004, 0, 1)
    return (s * att * 0.32).astype(np.float32)

def violin(f, d):
    t = T(d); vib = 1 + 0.005 * np.sin(2 * np.pi * 5.4 * t) * np.clip((t - 0.25) / 0.4, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    s = sum(((-1) ** (h + 1)) / h * np.sin(h * ph) * (0.9 ** h) for h in range(1, 9))
    env = np.clip(t / 0.45, 0, 1) * np.clip((d - t) / 0.6, 0, 1)
    return (s * env * 0.11).astype(np.float32)

def flute(f, d, rng):
    t = T(d); vib = 1 + 0.006 * np.sin(2 * np.pi * 5.0 * t) * np.clip((t - 0.2) / 0.4, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    env = np.clip(t / 0.22, 0, 1) * np.clip((d - t) / 0.45, 0, 1)
    breath = rng.standard_normal(len(t)) * 0.01
    return (env * (np.sin(ph) + 0.12 * np.sin(2 * ph) + 0.04 * np.sin(3 * ph) + breath) * 0.16).astype(np.float32)

def tabla(stroke, rng):
    t = T(0.6)
    if stroke == "ge":   # bayan: low, pitch rises slightly
        return (0.45 * np.sin(2 * np.pi * (85 + 25 * (1 - np.exp(-6 * t))) * t) * np.exp(-5 * t)).astype(np.float32)
    if stroke == "na":   # dayan ring
        return (0.16 * (np.sin(2 * np.pi * 660 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t) + 0.3 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-9 * t)).astype(np.float32)
    if stroke == "ti":   # closed, short
        return (0.10 * np.sin(2 * np.pi * 760 * t) * np.exp(-40 * t) + rng.standard_normal(len(t)) * 0.02 * np.exp(-80 * t)).astype(np.float32)
    return (tabla("ge", rng) + tabla("na", rng)).astype(np.float32)  # dha

def piano(f, d, v=1.0):
    """Soft felt piano: slightly stretched partials, faster decay for higher partials, gentle hammer."""
    t = T(d); s = np.zeros(len(t))
    for h in range(1, 9):
        fh = f * h * np.sqrt(1 + 0.0004 * h * h)
        s += (1 / h ** 1.3) * np.sin(2 * np.pi * fh * t) * np.exp(-(0.9 + 0.7 * h) * t * (f / 260) ** 0.3)
    att = np.clip(t / 0.006, 0, 1); rel = np.clip((d - t) / 0.3, 0, 1)
    return (s * att * rel * 0.18 * v).astype(np.float32)

def make(dur, seed=3, mood="calm"):
    """Piano, flute and violin. Major key, slow I V vi IV style progressions, a sparse flute melody on top,
    violin holding long notes. Calm, subtle, quiet."""
    rng = np.random.default_rng(seed); n = int(SR * dur); mix = np.zeros(n + SR * 5, np.float32)
    key = 261.63 if mood == "calm" else 293.66
    note = lambda semi: key * 2 ** (semi / 12)
    def add(t, sig, v=1.0):
        i = int(t * SR); j = min(len(mix), i + len(sig))
        if i < j: mix[i:j] += v * sig[: j - i]
    progs = [[0, 7, 9, 5], [0, 5, 7, 0], [9, 5, 0, 7], [0, 9, 5, 7]]
    prog = progs[seed % len(progs)]
    triad = {0: [0, 4, 7], 5: [5, 9, 12], 7: [7, 11, 14], 9: [9, 12, 16]}
    bar = 2.8 if mood == "calm" else 2.3
    # flute melody: chord tones and passing notes of the major scale, mostly stepwise
    scale = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16]
    t = 0.4; b = 0; mel_prev = 4
    while t < dur - 0.8:
        root = prog[b % len(prog)]; ch = triad[root]
        # piano: low root, then a slow broken chord
        add(t, piano(note(root - 12), bar + 1.0), 0.9)
        for i, c in enumerate(ch):
            add(t + 0.35 + i * bar / 4, piano(note(c), bar), 0.55)
        # violin: one long note on the chord's third, an octave down, very soft
        add(t, violin(note(ch[1] - 12), bar * 1.02), 0.6)
        # flute: from the second bar, two or three notes a bar
        if b >= 1 and t < dur - 1.8:
            targets = [c % 12 for c in ch]
            k = 2 if b % 2 else 3
            for j in range(k):
                cand = [i for i, sdeg in enumerate(scale) if abs(i - mel_prev) <= 2]
                pick = min(cand, key=lambda i: (0 if scale[i] % 12 in targets else 1, abs(i - mel_prev), rng.random()))
                if j == k - 1: pick = min([i for i in range(len(scale)) if scale[i] % 12 in targets], key=lambda i: abs(i - mel_prev))
                mel_prev = pick
                ln = bar / k
                add(t + j * ln, flute(note(scale[pick]) * 2, ln * 1.1, rng), 0.75)
        t += bar; b += 1
    m = mix[:n]
    a_ = np.exp(-2 * np.pi * 6000 / SR)
    y = np.zeros_like(m); acc = 0.0
    for i in range(len(m)): acc = (1 - a_) * m[i] + a_ * acc; y[i] = acc
    m = y
    fade = np.ones(n, np.float32); fi = int(0.6 * SR); fo = int(1.6 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    m = m * fade
    return (m / max(1e-6, np.abs(m).max()) * 0.5).astype(np.float32)

def save(path, a):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    out, dur = sys.argv[1], float(sys.argv[2]); seed = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    save(out, make(dur, seed, sys.argv[4] if len(sys.argv) > 4 else "calm"))
