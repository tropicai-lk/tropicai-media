"""Original calm music bed in a South Asian classical style, major scale only (Bilawal: Sa Re Ga Ma Pa Dha Ni).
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

def make(dur, seed=3, mood="calm"):
    rng = np.random.default_rng(seed); n = int(SR * dur); mix = np.zeros(n + SR * 4, np.float32)
    sa = 261.63 if mood == "calm" else 293.66
    hz = lambda deg: sa * 2 ** (MAJOR[deg] / 12)
    def add(t, sig, v=1.0):
        i = int(t * SR); j = min(len(mix), i + len(sig))
        if i < j: mix[i:j] += v * sig[: j - i]
    add(0, tanpura(sa / 2, dur + 2), 1.0)
    beat = 0.62 if mood == "calm" else 0.5
    # gentle stepwise phrases in the major scale, each resting on a stable note
    banks = [[[0, 1, 2, 3, 2, 1, 2], [2, 3, 4, 5, 4, 3, 2], [4, 5, 4, 3, 2, 1, 0]],
             [[4, 3, 2, 3, 4, 5, 4], [5, 6, 7, 6, 5, 4, 4], [3, 2, 1, 2, 1, 0, 0]],
             [[2, 1, 0, 1, 2, 4, 4], [4, 5, 6, 5, 4, 2, 2], [3, 2, 1, 0, 1, 0, 0]]]
    phrases = banks[seed % len(banks)]
    t = 0.9; k = 0; prev = None
    while t < dur - 1.6:
        ph = phrases[k % len(phrases)]; inst = "sitar" if k % 2 == 0 else "flute"
        add(t, violin(hz(ph[0]) / 2, beat * len(ph) * 0.95), 1.0)  # long bowed note under the phrase
        for i, deg in enumerate(ph):
            if t > dur - 1.4: break
            l = beat * (2 if i == len(ph) - 1 else 1)
            if inst == "sitar":
                slide = hz(prev) if (prev is not None and i in (0, 3) and prev != deg) else None
                add(t, sitar(hz(deg), min(2.2, l * 3), slide), 1.0)
            else:
                add(t, flute(hz(deg) * 2, l * 1.05, rng), 1.0)
            prev = deg; t += l
        t += beat; k += 1
    # soft keherwa theka: dha ge na ti | na ka dhi na  (very quiet, from the second bar)
    theka = ["dha", "ge", "na", "ti", "na", "ti", "dha", "na"]; tb = 0.9 + beat * 8
    while tb < dur - 1.0:
        for i, s in enumerate(theka):
            add(tb + i * beat / 2, tabla(s, rng), 0.55 if i in (0, 6) else 0.4)
        tb += beat * 4
    m = mix[:n]
    a_ = np.exp(-2 * np.pi * 5000 / SR)  # warm low pass
    y = np.zeros_like(m); acc = 0.0
    for i in range(len(m)): acc = (1 - a_) * m[i] + a_ * acc; y[i] = acc
    m = y
    fade = np.ones(n, np.float32); fi = int(0.8 * SR); fo = int(1.6 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    m = m * fade
    return (m / max(1e-6, np.abs(m).max()) * 0.5).astype(np.float32)  # quiet: peaks at half scale

def save(path, a):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    out, dur = sys.argv[1], float(sys.argv[2]); seed = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    save(out, make(dur, seed, sys.argv[4] if len(sys.argv) > 4 else "calm"))
