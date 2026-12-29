"""Original Sri Lankan classical style music bed (29 Dec): tanpura style drone, plucked string melody on a
pentatonic raga scale (Bhupali / Mohanam: Sa Re Ga Pa Dha), a soft bamboo flute answer and a light hand drum.
All synthesised here, so it is safe to post anywhere.
usage: music_lanka.py out.wav seconds [seed] [mood: calm|bright]"""
import sys, wave
import numpy as np
SR = 44100

def ks_pluck(f, d, bright=0.5, rng=None):
    """Karplus Strong plucked string (sitar like when bright)."""
    n = int(SR * d); p = max(2, int(SR / f))
    buf = list((rng.random(p) * 2 - 1).astype(np.float32)); out = np.zeros(n, np.float32); idx = 0
    for i in range(n):
        a = buf[idx]; b = buf[(idx + 1) % p]
        out[i] = a; buf[idx] = 0.996 * (bright * a + (1 - bright) * b); idx = (idx + 1) % p
    env = np.exp(-1.6 * np.arange(n) / SR)
    return out * env

def tanpura(f, d, rng):
    t = np.arange(int(SR * d)) / SR; s = np.zeros_like(t, dtype=np.float32)
    for k, (fr, v) in enumerate(((f * 0.75, 0.5), (f, 0.6), (f, 0.6), (f * 0.5, 0.7))):  # Pa Sa Sa Sa(low)
        for j in range(int(d / 3.2) + 1):
            st = int((j * 3.2 + k * 0.8) * SR)
            if st >= len(t): break
            tt = t[: len(t) - st]
            # buzzing jivari: many harmonics, slow decay
            tone = sum((0.9 ** h) * np.sin(2 * np.pi * fr * h * tt + h) for h in range(1, 9)) * np.exp(-0.9 * tt)
            s[st:] += v * 0.08 * tone.astype(np.float32)
    return s

def flute(f, d, rng):
    t = np.arange(int(SR * d)) / SR
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / 0.4, 0, 1)
    ph = 2 * np.cumsum(np.pi * f * vib) / SR
    env = np.clip(t / 0.18, 0, 1) * np.clip((d - t) / 0.35, 0, 1)
    breath = rng.standard_normal(len(t)).astype(np.float32) * 0.012
    return (env * (np.sin(ph) + 0.18 * np.sin(2 * ph) + breath) * 0.22).astype(np.float32)

def drum(kind, rng):
    d = 0.35; t = np.arange(int(SR * d)) / SR
    if kind == "low":  # bass stroke, pitch bend down
        return (0.5 * np.sin(2 * np.pi * (95 + 60 * np.exp(-25 * t)) * t) * np.exp(-9 * t)).astype(np.float32)
    return (0.22 * (np.sin(2 * np.pi * 420 * t) * np.exp(-30 * t) + rng.standard_normal(len(t)) * np.exp(-60 * t) * 0.3)).astype(np.float32)

def make(dur, seed=3, mood="calm"):
    rng = np.random.default_rng(seed); n = int(SR * dur); mix = np.zeros(n + SR * 3, np.float32)
    sa = 220.0 if mood == "calm" else 246.94
    scale = [0, 2, 4, 7, 9, 12, 14, 16]  # Sa Re Ga Pa Dha Sa' Re' Ga'
    hz = lambda deg: sa * 2 ** (scale[deg] / 12)
    def add(t, sig, v=1.0):
        i = int(t * SR); j = min(len(mix), i + len(sig)); mix[i:j] += v * sig[: j - i]
    add(0, tanpura(sa / 2, dur + 1, rng), 1.0)
    # melody: phrases that rise and settle back to Sa, plucked
    phrases = [[0, 1, 2, 4, 3, 2], [2, 3, 4, 5, 4, 3], [4, 5, 6, 5, 4, 2], [3, 2, 1, 0, 1, 0]]
    beat = 0.42 if mood == "calm" else 0.34; t = 0.6; k = 0
    while t < dur - 1.0:
        ph = phrases[k % len(phrases)]
        for i, deg in enumerate(ph):
            if t > dur - 1.0: break
            l = beat * (2 if i == len(ph) - 1 else 1)
            add(t, ks_pluck(hz(deg), min(1.6, l * 3), 0.5, rng), 0.55)
            t += l
        if k % 2 == 1 and t < dur - 2.2:  # flute answers every second phrase
            add(t - beat, flute(hz(ph[-1]) * 2, beat * 3.2, rng), 0.8)
        t += beat * 0.5; k += 1
    # light hand drum: low on 1, soft on the off beats
    tb = 0.6
    while tb < dur - 0.6:
        add(tb, drum("low", rng), 0.5); add(tb + beat * 1.5, drum("hi", rng), 0.45); add(tb + beat * 2.5, drum("hi", rng), 0.3)
        tb += beat * 4
    m = mix[:n]
    # gentle low pass (two one pole passes, about 3.5 kHz) to keep it warm, not hissy
    a_ = np.exp(-2 * np.pi * 3500 / SR)
    for _ in range(2):
        y = np.zeros_like(m); acc = 0.0
        for i in range(len(m)): acc = (1 - a_) * m[i] + a_ * acc; y[i] = acc
        m = y
    fade = np.ones(n, np.float32); fi = int(0.4 * SR); fo = int(1.2 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    m = m * fade; m = m / max(1e-6, np.abs(m).max()) * 0.8
    return m

if __name__ == "__main__":
    out, dur = sys.argv[1], float(sys.argv[2]); seed = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    mood = sys.argv[4] if len(sys.argv) > 4 else "calm"
    a = make(dur, seed, mood)
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
