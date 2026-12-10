"""Animated product reels built from real product photos (no people).
Templates: wrap (Santa tears red wrapping, product revealed), slot (Christmas slot machine lands on 3 products),
sled (gift box races down a snowy slope to a toy village), skate (soda bottle in a knitted hat skates, ends in a
snow globe), giftwrap (ribbons wrap the box and a bow pops on), dome (glass dome lifts off the chocolates).
Every reel: hook text from frame one, product name pill, price badge, Tropicai end card.
Usage: python3 tools/make_fx.py spec.json out.mp4 [preview times]"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import (W, H, FPS, DARK, CREAM, GOLD2, MONT, LOGO, ROOT, F, clamp, prog, out_cubic,
                        out_back, in_out, cover, paste_scaled, text_sprite, layout_hook, pill, sticker, strip_emoji)
from make_ice import cutout, star

RED, RED2, GREEN = (178, 24, 34), (214, 44, 52), (24, 92, 52)

# ---------- shared pieces ----------
def endcard():
    logo = Image.open(LOGO).convert("RGBA")
    ec = Image.new("RGBA", (720, 340), (0, 0, 0, 0)); d = ImageDraw.Draw(ec)
    d.rounded_rectangle([0, 0, 719, 339], 46, fill=CREAM + (245,))
    lh = 210; lg = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
    ec.alpha_composite(lg, ((720 - lg.width) // 2, 22))
    uf = F(MONT, 50, 800); uw = d.textlength("tropicai.net", font=uf)
    d.text(((720 - uw) / 2, 340 - 84), "tropicai.net", font=uf, fill=DARK)
    return ec

def photo(p): return Image.open(p if os.path.isabs(p) else os.path.join(ROOT, p)).convert("RGBA")

def rounded(im, r=40):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], r, fill=255)
    out = im.copy(); out.putalpha(ImageChops.multiply(out.getchannel("A"), m)); return out

def shadowed(im, blur=24, off=(0, 26), alpha=150):
    pad = blur * 3; out = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); a = im.getchannel("A").point(lambda v: v * alpha // 255)
    blk = Image.new("RGBA", im.size, (0, 0, 0, 255)); blk.putalpha(a); sh.alpha_composite(blk, (pad + off[0], pad + off[1]))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); out.alpha_composite(im, (pad, pad)); return out

def perspective_coeffs(src, dst):
    m = []
    for (x, y), (u, v) in zip(dst, src):
        m.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); m.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    A = np.array(m, float); b = np.array([c for p in src for c in p], float)
    return np.linalg.solve(A, b)

def box3d(top_photo, w=760, top_h=430, depth=150, inset=70, side=RED):
    """A gift box seen from the front and above: the photo on the lid, red front face."""
    tp = cover(top_photo.convert("RGB"), 900, 900 * top_photo.height // top_photo.width).convert("RGBA")
    out = Image.new("RGBA", (w, top_h + depth + 4), (0, 0, 0, 0))
    quad = [(inset, 0), (w - inset, 0), (w, top_h), (0, top_h)]
    co = perspective_coeffs([(0, 0), (tp.width, 0), (tp.width, tp.height), (0, tp.height)], quad)
    warped = tp.transform(out.size, Image.PERSPECTIVE, co, Image.BICUBIC)
    m = Image.new("L", out.size, 0); ImageDraw.Draw(m).polygon(quad, fill=255); warped.putalpha(m)
    d = ImageDraw.Draw(out)
    for y in range(depth):  # front face with a soft gradient
        k = y / depth; c = tuple(int(v * (0.95 - 0.35 * k)) for v in side)
        d.line([(0, top_h + y), (w, top_h + y)], fill=c + (255,))
    out.alpha_composite(warped)
    d.line(quad + [quad[0]], fill=(255, 255, 255, 120), width=3)
    return out, quad

class Audio:
    def __init__(self, dur, seed=1):
        self.sr = 44100; self.n = int(dur * self.sr); self.a = np.zeros(self.n, np.float32); self.rng = np.random.default_rng(seed); self.dur = dur
    def add(self, t, sig):
        i = int(t * self.sr); j = min(self.n, i + len(sig))
        if j > i >= 0: self.a[i:j] += sig[: j - i]
    def tt(self, d): return np.arange(int(d * self.sr)) / self.sr
    def bell(self, t, f, d=1.4, v=0.12):
        x = self.tt(d); self.add(t, v * np.exp(-3.2 * x) * (np.sin(2 * np.pi * f * x) + .5 * np.sin(2 * np.pi * f * 2.76 * x) + .25 * np.sin(2 * np.pi * f * 5.4 * x)))
    def noise(self, t, d, v=0.2, decay=8, hp=True):
        x = self.tt(d); s = self.rng.standard_normal(len(x)).astype(np.float32)
        if hp: s = np.concatenate([[0], np.diff(s)])
        self.add(t, v * s * np.exp(-decay * x))
    def whoosh(self, t, d=0.35, v=0.12):
        x = self.tt(d); s = self.rng.standard_normal(len(x)).astype(np.float32); self.add(t, v * s * np.sin(np.pi * x / d))
    def click(self, t, v=0.25):
        x = self.tt(0.04); self.add(t, v * np.sin(2 * np.pi * 1800 * x) * np.exp(-90 * x))
    def thud(self, t, v=0.35):
        x = self.tt(0.3); self.add(t, v * np.sin(2 * np.pi * 80 * x) * np.exp(-14 * x))
    def impact(self, t=0.0, v=0.55):
        """Soft cinematic bass hit for the hook (premium, not a meme air horn)."""
        x = self.tt(0.9); sub = np.sin(2 * np.pi * (55 + 40 * np.exp(-8 * x)) * x) * np.exp(-4 * x)
        air = self.rng.standard_normal(len(x)).astype(np.float32) * np.exp(-18 * x) * 0.15
        self.add(t, v * (sub + air))
    def pop(self, t, v=0.18):
        x = self.tt(0.08); self.add(t, v * np.sin(2 * np.pi * (900 - 4000 * x) * x) * np.exp(-50 * x))
    def bed(self, start=0.2, melody=None):
        for t in np.arange(start, self.dur - 0.4, 0.5):
            x = self.tt(0.12); self.add(t, 0.05 * self.rng.standard_normal(len(x)).astype(np.float32) * np.exp(-30 * x) * np.sin(2 * np.pi * 6000 * x))
        notes = melody or [(0, 784), (0.3, 988), (0.6, 1175), (0.9, 1568), (1.6, 1319), (1.9, 1175), (2.2, 988), (2.8, 1175), (3.2, 1568)]
        for k in range(2):
            for t, f in notes: self.bell(start + k * 4.0 + t, f, 1.3, 0.07)
    def save(self, path):
        if getattr(self, "hook_hit", True) and not getattr(self, "_hit_done", False):
            self.impact(0.0); self._hit_done = True
        fade = np.ones(self.n, np.float32); fl = int(0.6 * self.sr); fade[-fl:] = np.linspace(1, 0, fl)
        a = np.clip(self.a * fade / max(1e-6, np.abs(self.a).max()) * 0.9, -1, 1)
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.sr); w.writeframes((a * 32767).astype(np.int16).tobytes())

class Overlay:
    """Hook text, name pill, price badge and end card, the same in every reel."""
    def __init__(self, spec, accent, pill_t, end_t, top=150, hook_end=2.6):
        self.words, _ = layout_hook(strip_emoji(spec["hook"]), size=96, top=top, accent=accent)
        self.name = pill(spec["product"].upper(), F(MONT, 46, 800), DARK + (255,), CREAM)
        self.stick = sticker(spec["price"], accent) if spec.get("price") else None
        self.ec = endcard(); self.pill_t, self.end_t, self.hook_end = pill_t, end_t, hook_end
        self.pill_y = spec.get("pill_y", 1745); self.stick_xy = tuple(spec.get("sticker_xy", (W - 160, 700)))
    def draw(self, f, t):
        ha = 1 - prog(t, self.hook_end - 0.3, self.hook_end)
        if ha > 0:
            for i, (sp, x, y) in enumerate(self.words): paste_scaled(f, sp, x, y, out_back(prog(t, 0.04 * i, 0.04 * i + 0.3)), ha)
        if t >= self.pill_t:
            gone = prog(t, self.end_t - 0.1, self.end_t + 0.1)
            paste_scaled(f, self.name, W / 2, self.pill_y, out_back(prog(t, self.pill_t, self.pill_t + 0.35)), 1 - gone)
            if self.stick: paste_scaled(f, self.stick, *self.stick_xy, out_back(prog(t, self.pill_t + 0.25, self.pill_t + 0.6)), angle=-12)
        if t >= self.end_t:
            k = out_cubic(prog(t, self.end_t, self.end_t + 0.4)); paste_scaled(f, self.ec, W / 2, 1700 + 60 * (1 - k), 1.0, k)

class Snow:
    def __init__(self, n=160, seed=3, big=False):
        r = random.Random(seed); self.p = [(r.uniform(0, W), r.uniform(0, H), r.uniform(3, 9 if big else 6), r.uniform(60, 180), r.uniform(0, 6.28)) for _ in range(n)]
    def draw(self, f, t, alpha=1.0, swirl=0.0, cx=W / 2, cy=H / 2):
        if alpha <= 0: return
        d = ImageDraw.Draw(f)
        for x, y, s, sp, ph in self.p:
            yy = (y + sp * t) % H; xx = (x + 30 * math.sin(t * 1.2 + ph)) % W
            if swirl:
                a = math.atan2(yy - cy, xx - cx) + swirl * t * 0.6; r = math.hypot(xx - cx, yy - cy)
                xx, yy = cx + r * math.cos(a), cy + r * math.sin(a)
            d.ellipse([xx - s, yy - s, xx + s, yy + s], fill=(255, 255, 255, int(220 * alpha)))

def encode(render_frame, dur, out, audio, preview=None):
    if preview:
        for t in preview: render_frame(t).convert("RGB").save(f"{out}.{t:.2f}.jpg", quality=88)
        return
    tmp = out + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for fi in range(int(dur * FPS)): p.stdin.write(render_frame(fi / FPS).convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    wav = out + ".wav"; audio.save(wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    os.remove(tmp); os.remove(wav)

def jag_poly(cx, cy, rx, ry, seed, n=34, jag=0.18):
    r = random.Random(seed); return [(cx + rx * (1 + r.uniform(-jag, jag)) * math.cos(i / n * 2 * math.pi), cy + ry * (1 + r.uniform(-jag, jag)) * math.sin(i / n * 2 * math.pi)) for i in range(n)]

def garland(f, t, y=0):
    d = ImageDraw.Draw(f); r = random.Random(8)
    for x in range(-40, W + 40, 22): d.ellipse([x, y + 40 + 25 * math.sin(x / 90), x + 90, y + 150 + 25 * math.sin(x / 90)], fill=(18 + r.randint(0, 25), 70 + r.randint(0, 40), 38, 255))
    for x in range(-20, W, 54):
        yy = y + 105 + 25 * math.sin(x / 90); on = 0.6 + 0.4 * math.sin(t * 5 + x)
        d.ellipse([x - 9, yy - 9, x + 9, yy + 9], fill=(255, int(200 * on + 40), 90, 255))
    for x, c in ((140, (200, 30, 40)), (420, (225, 180, 70)), (700, (200, 30, 40)), (960, (225, 180, 70))):
        yy = y + 150 + 25 * math.sin(x / 90); d.line([x, yy - 30, x, yy], fill=(230, 200, 120, 255), width=3)
        d.ellipse([x - 34, yy, x + 34, yy + 68], fill=c + (255,)); d.ellipse([x - 18, yy + 10, x - 4, yy + 24], fill=(255, 255, 255, 140))

# ---------- template: wrap ----------
def tpl_wrap(spec, accent):
    DUR = 9.0; prod = cutout(photo(spec["photo"]) and os.path.join(ROOT, spec["photo"]), spec.get("bottle", False))
    PH = 900; ps = prod.resize((int(prod.width * PH / prod.height), PH), Image.LANCZOS); ps = shadowed(ps, 30, (0, 30), 170)
    paper = Image.new("RGBA", (W, H), RED + (255,)); d = ImageDraw.Draw(paper); r = random.Random(2)
    for i in range(-H, W, 140): d.line([(i, 0), (i + H, H)], fill=(196, 34, 44, 255), width=50)
    for _ in range(70):
        x, y, s = r.uniform(0, W), r.uniform(0, H), r.uniform(14, 26)
        for k in range(3):
            a = k * math.pi / 3; d.line([x - s * math.cos(a), y - s * math.sin(a), x + s * math.cos(a), y + s * math.sin(a)], fill=(255, 255, 255, 120), width=4)
    sheen = Image.new("L", (W, H), 0); ImageDraw.Draw(sheen).polygon([(0, 300), (W, -200), (W, 300), (0, 800)], fill=60)
    paper.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, 255)), (0, 0)) if False else None
    paper = Image.composite(Image.new("RGBA", (W, H), (240, 90, 100, 255)), paper, sheen.filter(ImageFilter.GaussianBlur(120)))
    inside = Image.new("RGBA", (W, H), (255, 170, 80, 255)); di = ImageDraw.Draw(inside)
    for k in range(40, 0, -1): di.ellipse([W / 2 - 22 * k, 1050 - 22 * k, W / 2 + 22 * k, 1050 + 22 * k], fill=(255, int(150 + 2.5 * k), int(60 + 3 * k), 255))
    di.rectangle([0, 1380, W, H], fill=(246, 250, 255, 255))
    inside = inside.filter(ImageFilter.GaussianBlur(30))
    snow = Snow(140, 4); ov = Overlay(spec, accent, 4.2, 7.0, top=260)
    TEAR = (1.3, 2.6)
    def frame(t):
        f = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        k = in_out(prog(t, *TEAR)); rx, ry = 40 + 440 * k, 60 + 640 * k
        f.alpha_composite(inside)
        if t >= TEAR[0] + 0.5:
            rise = out_back(prog(t, TEAR[0] + 0.5, TEAR[1] + 0.4), 1.5)
            paste_scaled(f, ps, W / 2, 1150 - 120 * rise, 0.7 + 0.3 * rise)
            sd = ImageDraw.Draw(f)
            for i in range(10):
                a = max(0, math.sin(t * 4 + i * 1.7)) * 255
                if a > 20: star(sd, W / 2 + 330 * math.cos(i * 2.1 + t * .3), 1000 + 420 * math.sin(i * 1.3 + t * .2), 18 + 8 * math.sin(t * 6 + i), a)
            snow.draw(f, t, prog(t, TEAR[1], TEAR[1] + 0.5))
        if True:
            poly = jag_poly(W / 2, 1050, rx, ry, (int(t * 6) % 3 + 10) if k < 1 else 10)
            m = Image.new("L", (W, H), 255); ImageDraw.Draw(m).polygon(poly, fill=0)
            if k == 0 and t < TEAR[0]: m = Image.new("L", (W, H), 255)
            pp = paper.copy(); pp.putalpha(m); f.alpha_composite(pp)
            if t >= TEAR[0]:
                e = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(e).line(poly + [poly[0]], fill=(255, 244, 236, 255), width=int(10 + 40 * k))
                f.alpha_composite(e.filter(ImageFilter.GaussianBlur(1.5)))
        garland(f, t)
        ov.draw(f, t); return f
    au = Audio(DUR)
    for i, t in enumerate(np.arange(TEAR[0], TEAR[1], 0.18)): au.noise(t, 0.25, 0.25, 10)
    au.bell(TEAR[1] - 0.1, 1568, 2.0, 0.2); au.bell(TEAR[1] + 0.1, 2093, 2.0, 0.15); au.whoosh(4.15); au.bed(2.8)
    return frame, DUR, au

# ---------- template: slot ----------
def tpl_slot(spec, accent):
    DUR = 9.0; items = [cover(photo(p).convert("RGB"), 240, 300).convert("RGBA") for p in spec["photos"]]
    MX, MY, MW, MH = 120, 650, 840, 960; win = [(MX + 60 + i * 250, MY + 300) for i in range(3)]
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(base)
    d.rounded_rectangle([MX + 8, MY + 26, MX + MW + 8, MY + MH + 26], 90, fill=(0, 0, 0, 90))
    d.rounded_rectangle([MX, MY, MX + MW, MY + MH], 90, fill=RED + (255,))
    d.rounded_rectangle([MX + 30, MY + 30, MX + MW - 30, MY + MH - 30], 70, fill=(236, 244, 250, 255))
    d.rounded_rectangle([MX + 30, MY + 250, MX + MW - 30, MY + 650], 30, fill=RED2 + (255,))
    for x, y in win: d.rounded_rectangle([x - 6, y - 6, x + 246, y + 306], 20, fill=(255, 255, 255, 255))
    d.rounded_rectangle([MX + 180, MY + 700, MX + MW - 180, MY + 840], 30, fill=(250, 250, 250, 255), outline=RED + (255,), width=6)
    sf = F(MONT, 84, 900); swd = d.textlength("SPIN", font=sf); d.text((MX + MW / 2 - swd / 2, MY + 718), "SPIN", font=sf, fill=RED)
    lg = Image.open(LOGO).convert("RGBA"); lg = lg.resize((int(lg.width * 180 / lg.height), 180), Image.LANCZOS); base.alpha_composite(lg, (int(MX + MW / 2 - lg.width / 2), MY + 50))
    d.rectangle([MX + MW, MY + 355, MX + MW + 40, MY + 445], fill=(190, 190, 200, 255))
    base = base.filter(ImageFilter.GaussianBlur(0.5))
    bow = Image.new("RGBA", (520, 300), (0, 0, 0, 0)); bd = ImageDraw.Draw(bow)
    bd.polygon([(260, 150), (40, 30), (20, 220)], fill=RED2 + (255,)); bd.polygon([(260, 150), (480, 30), (500, 220)], fill=RED2 + (255,))
    bd.polygon([(240, 170), (150, 300), (210, 300), (255, 190)], fill=RED + (255,)); bd.polygon([(280, 170), (370, 300), (310, 300), (265, 190)], fill=RED + (255,))
    bd.ellipse([210, 110, 310, 200], fill=RED + (255,)); bd.ellipse([230, 125, 260, 150], fill=(255, 255, 255, 90))
    bulbs = [(MX + 30 + i * (MW - 60) / 13, MY + 270) for i in range(14)] + [(MX + 30 + i * (MW - 60) / 13, MY + 630) for i in range(14)]
    snow = Snow(120, 6); ov = Overlay(spec, accent, 4.8, 7.0, top=150, hook_end=2.4)
    PULL, STOPS = 1.0, [2.9, 3.4, 3.9]
    conf = [(random.Random(i).uniform(0, W), random.Random(i + 99).uniform(-400, 0), random.Random(i + 7).choice([RED2, GOLD2, (255, 255, 255), GREEN])) for i in range(120)]
    def reel(i, t):
        n = len(items); target = i % n; L = 300
        if t < PULL + 0.2: off = 0
        else:
            stop = STOPS[i]; spins = 8 + 2 * i
            if t < stop: off = (t - PULL - 0.2) * 3600
            else:
                total_at_stop = (stop - PULL - 0.2) * 3600; end = (math.ceil(total_at_stop / (L * n)) * n + target) * L
                off = total_at_stop + (end - total_at_stop) * out_back(prog(t, stop, stop + 0.35), 1.2)
        layer = Image.new("RGBA", (240, 300), (255, 255, 255, 255))
        start = int(off // L); y0 = -(off - start * L)
        for k in range(3):
            it = items[(start + k) % n]
            blur = 0 if (t >= STOPS[i] + 0.2 or t < PULL + 0.2) else 6
            layer.alpha_composite(it.filter(ImageFilter.GaussianBlur(blur)) if blur else it, (0, int(y0 + k * L)))
        return layer
    def frame(t):
        f = Image.new("RGBA", (W, H), (196, 222, 240, 255))
        gd = ImageDraw.Draw(f)
        for y in range(0, H, 8): gd.rectangle([0, y, W, y + 8], fill=(int(214 - 30 * y / H), int(232 - 25 * y / H), int(246 - 10 * y / H), 255))
        snow.draw(f, t, 0.8)
        gd.ellipse([-200, MY + MH - 60, W + 200, H + 600], fill=(250, 252, 255, 255))
        f.alpha_composite(base)
        for i, (x, y) in enumerate(win): f.alpha_composite(reel(i, t), (int(x), int(y)))
        jack = t >= STOPS[-1] + 0.3; d = ImageDraw.Draw(f)
        for j, (x, y) in enumerate(bulbs):
            on = (math.sin(t * 6 + j) > 0) if not jack else ((int(t * 10) + j) % 2 == 0)
            c = (255, 236, 150, 255) if on else (190, 120, 90, 255)
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=c)
        # lever
        k = math.sin(math.pi * prog(t, PULL, PULL + 0.6)); ang = math.radians(-70 + 140 * k)
        px, py = MX + MW + 40, MY + 400; ex, ey = px + 40 + 260 * math.cos(ang) * 0.35, py - 260 * math.sin(-ang + math.pi / 2) * 0 - 260 * math.cos(math.radians(140 * k)) + 0
        ey = py - 260 * math.cos(math.radians(160 * k)); ex = px + 30 + 60 * math.sin(math.radians(160 * k)) * 0.3
        d.line([px + 10, py, ex, ey], fill=(200, 200, 210, 255), width=22); d.ellipse([ex - 44, ey - 44, ex + 44, ey + 44], fill=RED2 + (255,))
        d.ellipse([ex - 26, ey - 30, ex - 6, ey - 12], fill=(255, 255, 255, 110))
        f.alpha_composite(bow, (W // 2 - 260, MY - 200))
        d.ellipse([MX - 40, MY + MH - 40, MX + MW + 40, MY + MH + 80], fill=(250, 252, 255, 255))
        if jack:
            k = t - STOPS[-1] - 0.3; cd = ImageDraw.Draw(f)
            for x, y0, c in conf:
                y = y0 + 700 * k; xx = x + 40 * math.sin(k * 5 + x)
                if 0 < y < H: cd.rectangle([xx, y, xx + 16, y + 26], fill=c + (255,))
            if k < 0.25: f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(120 * (1 - k / 0.25)))))
        ov.draw(f, t); return f
    au = Audio(DUR); au.thud(PULL); au.click(PULL + 0.05, 0.4)
    for t in np.arange(PULL + 0.2, STOPS[-1], 0.06): au.click(t, 0.12)
    for t in STOPS: au.thud(t, 0.3); au.click(t, 0.5)
    for k, t in enumerate(np.arange(STOPS[-1] + 0.3, STOPS[-1] + 1.3, 0.08)): au.bell(t, 1046 * (1.06 ** (k % 8)), 0.5, 0.07)
    au.bed(4.6)
    return frame, DUR, au

# ---------- template: sled ----------
def tpl_sled(spec, accent):
    DUR = 9.0; box, _ = box3d(photo(spec["photo"]), 560, 300, 120, 50)
    sled = Image.new("RGBA", (680, 120), (0, 0, 0, 0)); sd = ImageDraw.Draw(sled)
    sd.rounded_rectangle([40, 20, 640, 52], 14, fill=(150, 92, 48, 255)); sd.line([(70, 52), (70, 92)], fill=(110, 66, 32, 255), width=14)
    sd.line([(610, 52), (610, 92)], fill=(110, 66, 32, 255), width=14)
    sd.line([(20, 96), (640, 96)], fill=(120, 72, 36, 255), width=12); sd.arc([600, 30, 680, 110], -90, 90, fill=(120, 72, 36, 255), width=12)
    rider = Image.new("RGBA", (680, box.height + 100), (0, 0, 0, 0)); rider.alpha_composite(box, (60, 0)); rider.alpha_composite(sled, (0, box.height - 30))
    rider = shadowed(rider, 16, (0, 18), 120)
    SL = math.tan(math.radians(17))
    def ground_y(x, cam): return 900 + (x) * SL
    r = random.Random(5); trees = [(i * 330 + r.uniform(-80, 80), r.uniform(0.7, 1.3), r.choice([-1, 1])) for i in range(-2, 30)]
    village = Image.new("RGBA", (1400, 420), (0, 0, 0, 0)); vd = ImageDraw.Draw(village)
    cols = [(230, 90, 80), (90, 150, 220), (240, 190, 80), (120, 190, 120), (220, 120, 180), (250, 150, 90)]
    for i in range(9):
        x = i * 150 + r.uniform(-10, 10); h = r.uniform(140, 220); c = cols[i % len(cols)]
        vd.rectangle([x, 420 - h, x + 120, 420], fill=c + (255,)); vd.polygon([(x - 14, 420 - h), (x + 60, 420 - h - 80), (x + 134, 420 - h)], fill=(250, 250, 255, 255))
        vd.rectangle([x + 40, 420 - h + 40, x + 80, 420 - h + 80], fill=(255, 220, 120, 255))
    snow = Snow(150, 7); ov = Overlay(spec, accent, 5.6, 7.1, top=150)
    STOP = 5.3
    def cam_x(t):
        v = 1100; k = prog(t, 0, STOP)
        return v * STOP * (k - k * k / 2) * 2 if t < STOP else v * STOP
    def frame(t):
        cam = cam_x(t); f = Image.new("RGBA", (W, H), (0, 0, 0, 255)); d = ImageDraw.Draw(f)
        for y in range(0, H, 8): d.rectangle([0, y, W, y + 8], fill=(int(90 + 100 * y / H), int(150 + 80 * y / H), int(225 + 25 * y / H), 255))
        d.ellipse([80, 180, 360, 280], fill=(255, 255, 255, 230)); d.ellipse([700, 260, 1040, 360], fill=(255, 255, 255, 220))
        for mx, mh in ((-100, 520), (300, 640), (720, 560), (1300, 600), (1600, 520)):
            x = mx - cam * 0.08; d.polygon([(x, 1480), (x + 380, 1480 - mh), (x + 760, 1480)], fill=(176, 196, 226, 255))
            d.polygon([(x + 300, 1480 - mh + 90), (x + 380, 1480 - mh), (x + 460, 1480 - mh + 90)], fill=(255, 255, 255, 255))
        ox = cam % 10000
        gy = lambda sx: 900 + (sx + cam) * 0 + sx * SL - (cam * SL) * 0
        pts = [(-50, 1300 - 50 * SL), (W + 50, 1300 + (W + 50) * SL), (W + 50, H), (-50, H)]
        d.polygon(pts, fill=(246, 249, 255, 255))
        for i in range(6):  # toy village waiting at the end of the run
            vx = 6470 + i * 92 - cam; c = cols[i % len(cols)]; hh = 120 + 30 * (i % 3)
            if -150 < vx < W + 150:
                vy = 1300 + vx * SL + 10
                d.rectangle([vx, vy - hh, vx + 92, vy + 40], fill=c + (255,)); d.polygon([(vx - 12, vy - hh), (vx + 46, vy - hh - 66), (vx + 104, vy - hh)], fill=(250, 250, 255, 255))
                d.rectangle([vx + 30, vy - hh + 30, vx + 62, vy - hh + 62], fill=(255, 220, 120, 255))
        for wx, s, fl in trees:
            sx = wx - cam
            if -200 < sx < W + 200 and wx < 6150:
                base_y = 1300 + sx * SL - 30
                for k in range(3):
                    w2 = (150 - 35 * k) * s; yy = base_y - (110 + 90 * k) * s
                    d.polygon([(sx - w2, yy + 120 * s), (sx, yy - 40 * s), (sx + w2, yy + 120 * s)], fill=(30, 100 + 12 * k, 60, 255))
                    d.polygon([(sx - w2 * .5, yy + 20 * s), (sx, yy - 40 * s), (sx + w2 * .5, yy + 20 * s)], fill=(255, 255, 255, 255))
                d.rectangle([sx - 14 * s, base_y + 20, sx + 14 * s, base_y + 60], fill=(100, 60, 30, 255))
        for prop_x, kind in ((2100, "bauble"), (4300, "snowman")):
            sx = prop_x - cam
            if -400 < sx < W + 400:
                by = 1300 + sx * SL
                if kind == "bauble":
                    d.ellipse([sx - 170, by - 360, sx + 170, by - 20], fill=(200, 30, 40, 255)); d.rectangle([sx - 40, by - 400, sx + 40, by - 350], fill=(225, 185, 80, 255))
                    d.ellipse([sx - 110, by - 300, sx - 50, by - 240], fill=(255, 255, 255, 120))
                else:
                    d.ellipse([sx - 150, by - 280, sx + 150, by + 10], fill=(255, 255, 255, 255)); d.ellipse([sx - 105, by - 470, sx + 105, by - 260], fill=(255, 255, 255, 255))
                    d.ellipse([sx - 40, by - 400, sx - 20, by - 380], fill=(20, 20, 20, 255)); d.ellipse([sx + 20, by - 400, sx + 40, by - 380], fill=(20, 20, 20, 255))
                    d.polygon([(sx, by - 370), (sx + 70, by - 355), (sx, by - 345)], fill=(240, 130, 40, 255))
                    wave = 25 * math.sin(t * 8); d.line([sx + 130, by - 200, sx + 260, by - 330 + wave], fill=(110, 70, 40, 255), width=10)
                    d.line([sx - 130, by - 200, sx - 250, by - 290], fill=(110, 70, 40, 255), width=10)
        # rider
        rx = 400; ry = 1300 + rx * SL - rider.height * 0.95 / 2 + 20
        jump = math.sin(math.pi * prog(t, 3.5, 4.3)) * 170
        tilt = -17 + (8 * math.sin(math.pi * prog(t, 3.5, 4.3)))
        if t >= STOP: tilt = -17 * (1 - out_cubic(prog(t, STOP, STOP + 0.4)))
        paste_scaled(f, rider, rx, ry - jump, 0.95, angle=-tilt)
        if t < STOP + 0.4:  # snow spray behind the sled
            sp = ImageDraw.Draw(f); rr = random.Random(int(t * 30))
            for _ in range(40):
                a = rr.uniform(0.3, 1.2); dist = rr.uniform(20, 220)
                sp.ellipse([rx - 280 - dist * math.cos(a), ry + 120 - jump - dist * math.sin(a) * 0.5, rx - 270 - dist * math.cos(a), ry + 130 - jump - dist * math.sin(a) * 0.5], fill=(255, 255, 255, 220))
        snow.draw(f, t, 0.9); ov.draw(f, t); return f
    au = Audio(DUR); au.noise(0, STOP, 0.05, 0.1, hp=True); au.whoosh(2.5, 0.6, 0.15); au.whoosh(4.9, 0.6, 0.15); au.thud(4.3); au.noise(STOP, 0.6, 0.2, 6)
    au.bed(0.2); au.bell(STOP + 0.1, 1568, 2, 0.15)
    return frame, DUR, au

# ---------- template: skate ----------
def neck_info(sprite):
    a = np.array(sprite.getchannel("A")) > 128; H0 = a.shape[0]
    widths = [(a[y].sum(), y) for y in range(int(H0 * 0.05), int(H0 * 0.32))]
    w, y = min(widths); xs = np.nonzero(a[y])[0]
    cap_xs = np.nonzero(a[int(H0 * 0.03)])[0]
    return y, xs.min(), xs.max(), cap_xs.min(), cap_xs.max()

def tpl_skate(spec, accent):
    DUR = 9.5; prod = cutout(os.path.join(ROOT, spec["photo"]), True, spec.get("clean_side"))
    PH = 760; ps = prod.resize((int(prod.width * PH / prod.height), PH), Image.LANCZOS)
    ny, nl, nr, cl, cr = neck_info(ps)
    deco = Image.new("RGBA", (ps.width + 260, PH + 260), (0, 0, 0, 0)); dd = ImageDraw.Draw(deco); o = 130
    cxm = o + (cl + cr) / 2; cw = (cr - cl) / 2 + 22
    dd.polygon([(cxm - cw, o + 40), (cxm + 30, o - 150), (cxm + cw, o + 40)], fill=RED2 + (255,))  # knitted hat
    for k in range(6): dd.line([(cxm - cw + 10 + k * cw / 3, o + 40), (cxm + 30, o - 150)], fill=RED + (255,), width=3)
    dd.ellipse([cxm, o - 190, cxm + 70, o - 120], fill=(255, 255, 255, 255))
    dd.rounded_rectangle([cxm - cw - 10, o + 10, cxm + cw + 10, o + 62], 24, fill=(250, 250, 250, 255))
    sy = o + ny + 18; sw = (nr - nl) / 2 + 30; sxm = o + (nl + nr) / 2  # scarf
    for k in range(5): dd.rounded_rectangle([sxm - sw, sy - 34 + k * 0, sxm + sw, sy + 30], 22, fill=RED2 + (255,))
    for k in range(4): dd.rectangle([sxm - sw + 20 + k * (2 * sw - 40) / 4, sy - 34, sxm - sw + 34 + k * (2 * sw - 40) / 4, sy + 30], fill=(255, 255, 255, 255))
    dd.polygon([(sxm + sw - 30, sy + 10), (sxm + sw + 70, sy + 190), (sxm + sw + 10, sy + 205), (sxm + sw - 50, sy + 30)], fill=RED2 + (255,))
    for k in range(3): dd.line([(sxm + sw - 20 + 18 * k, sy + 40 + 50 * k), (sxm + sw + 30 + 18 * k, sy + 40 + 50 * k)], fill=(255, 255, 255, 255), width=10)
    char = Image.new("RGBA", deco.size, (0, 0, 0, 0)); char.alpha_composite(ps, (o, o)); char.alpha_composite(deco)
    cd = ImageDraw.Draw(char); by = o + PH - 6  # skates
    for sx in (o + ps.width * 0.3, o + ps.width * 0.7):
        cd.rectangle([sx - 40, by, sx + 40, by + 30], fill=(250, 250, 250, 255)); cd.line([sx - 60, by + 52, sx + 70, by + 52], fill=(200, 205, 215, 255), width=8)
        cd.line([sx - 10, by + 30, sx - 10, by + 52], fill=(200, 205, 215, 255), width=6); cd.line([sx + 20, by + 30, sx + 20, by + 52], fill=(200, 205, 215, 255), width=6)
    refl = char.transpose(Image.FLIP_TOP_BOTTOM); refl.putalpha(refl.getchannel("A").point(lambda v: v * 0.28))
    scene_bg = Image.new("RGBA", (W, H), (0, 0, 0, 255)); d = ImageDraw.Draw(scene_bg)
    for y in range(0, 1100, 6): k = y / 1100; d.rectangle([0, y, W, y + 6], fill=(int(250 - 40 * k), int(190 + 20 * k), int(210 + 20 * k), 255))
    d.ellipse([620, 640, 860, 880], fill=(255, 240, 210, 255))
    for mx, mh, c in ((-150, 420, (170, 160, 200)), (260, 560, (150, 150, 196)), (640, 460, (170, 160, 205))):
        d.polygon([(mx, 1100), (mx + 400, 1100 - mh), (mx + 800, 1100)], fill=c + (255,)); d.polygon([(mx + 320, 1100 - mh + 80), (mx + 400, 1100 - mh), (mx + 480, 1100 - mh + 80)], fill=(255, 255, 255, 255))
    d.rectangle([0, 1080, W, H], fill=(208, 226, 240, 255))
    d.rectangle([760, 980, 920, 1090], fill=(140, 90, 70, 255)); d.polygon([(740, 990), (840, 900), (940, 990)], fill=(250, 250, 255, 255)); d.rectangle([800, 1020, 850, 1060], fill=(255, 210, 120, 255))
    for i in range(30): x = random.Random(i).uniform(0, W); d.line([x, 1150 + i * 25, x + 200, 1150 + i * 25], fill=(235, 245, 252, 255), width=3)
    snow = Snow(140, 9); globe_snow = Snow(220, 11, True); ov = Overlay(spec, accent, 4.9, 7.6, top=150)
    GLOBE = 6.1
    def scene(t):
        f = scene_bg.copy(); x = W / 2 + 300 * math.sin(t * 1.2); tilt = 10 * math.cos(t * 1.2)
        spin = prog(t, 3.6, 4.5); sxk = abs(math.cos(spin * 2 * math.pi)) if 0 < spin < 1 else 1
        c = char if sxk > 0.99 else char.resize((max(4, int(char.width * max(sxk, 0.08))), char.height))
        rf = refl if sxk > 0.99 else refl.resize((max(4, int(refl.width * max(sxk, 0.08))), refl.height))
        paste_scaled(f, rf, x, 1390 + PH / 2 + 40, 1.0, angle=-tilt)
        paste_scaled(f, c, x, 1390 - PH / 2 + 40, 1.0, angle=tilt)
        d = ImageDraw.Draw(f)
        for k in range(14):  # skate trail sparkles
            tx = W / 2 + 300 * math.sin((t - k * 0.05) * 1.2); a = 200 * (1 - k / 14)
            d.ellipse([tx - 6, 1570 - 4, tx + 6, 1570 + 4], fill=(255, 255, 255, int(a)))
        snow.draw(f, t, 0.8); return f
    def frame(t):
        if t < GLOBE: f = scene(t)
        else:
            k = in_out(prog(t, GLOBE, GLOBE + 1.0)); sc = 1 - 0.17 * k; R = 1600 * (1 - k) + 430 * k
            inner = scene(t); f = Image.new("RGBA", (W, H), (0, 0, 0, 255)); d = ImageDraw.Draw(f)
            for y in range(0, H, 8): d.rectangle([0, y, W, y + 8], fill=(int(60 - 30 * y / H), int(20 + 10 * y / H), int(40 - 10 * y / H), 255))
            small = inner.resize((int(W * sc), int(H * sc)), Image.BILINEAR); cx, cy = W / 2, 960
            ax, ay = 540 * sc, (960 + 40 * k) * sc
            m = Image.new("L", small.size, 0); ImageDraw.Draw(m).ellipse([ax - R, ay - R, ax + R, ay + R], fill=255)
            small.putalpha(m); f.alpha_composite(small, (int(cx - ax), int(cy - ay)))
            if k > 0.6:
                a = prog(k, 0.6, 1.0); gd = ImageDraw.Draw(f)
                gd.ellipse([cx - 440, cy - 440, cx + 440, cy + 440], outline=(255, 255, 255, int(200 * a)), width=10)
                gd.arc([cx - 380, cy - 400, cx + 300, cy + 320], 200, 250, fill=(255, 255, 255, int(170 * a)), width=26)
                gd.polygon([(cx - 360, cy + 370), (cx + 360, cy + 370), (cx + 420, cy + 560), (cx - 420, cy + 560)], fill=(120, 30, 40, int(255 * a)))
                gd.rectangle([cx - 420, cy + 560, cx + 420, cy + 600], fill=(225, 185, 80, int(255 * a)))
                gs = Image.new("RGBA", (W, H), (0, 0, 0, 0)); globe_snow.draw(gs, t, a, 1.0, cx, cy)
                mm = Image.new("L", (W, H), 0); ImageDraw.Draw(mm).ellipse([cx - 430, cy - 430, cx + 430, cy + 430], fill=255)
                f.alpha_composite(Image.composite(gs, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mm))
        ov.draw(f, t); return f
    au = Audio(DUR)
    for t in np.arange(0.3, GLOBE, 0.9): au.whoosh(t, 0.5, 0.06)
    au.whoosh(3.6, 0.9, 0.14); au.bell(4.5, 2093, 1.5, 0.12); au.bell(GLOBE + 1.0, 2637, 2.5, 0.18)
    au.bed(0.2, [(0, 659), (0.45, 784), (0.9, 988), (1.35, 784), (1.8, 659), (2.25, 587), (2.7, 659), (3.15, 784)])
    return frame, DUR, au

# ---------- template: giftwrap ----------
def tpl_giftwrap(spec, accent):
    DUR = 9.0; box, quad = box3d(photo(spec["photo"]), 820, 470, 170, 70)
    bg = Image.new("RGBA", (W, H), (40, 22, 14, 255)); d = ImageDraw.Draw(bg); r = random.Random(4)
    for _ in range(40):
        x, y, s = r.uniform(0, W), r.uniform(0, 1100), r.uniform(30, 90); c = r.choice([(255, 200, 110), (255, 160, 80), (255, 230, 170)])
        d.ellipse([x - s, y - s, x + s, y + s], fill=c + (r.randint(25, 75),))
    bg = bg.filter(ImageFilter.GaussianBlur(26)); d = ImageDraw.Draw(bg)
    for y in range(1150, H, 4): k = (y - 1150) / (H - 1150); d.rectangle([0, y, W, y + 4], fill=(int(120 - 50 * k), int(70 - 30 * k), int(38 - 15 * k), 255))
    for i in range(12): d.line([0, 1180 + i * 60, W, 1180 + i * 60 + 10], fill=(96, 54, 28, 255), width=2)
    BX, BY = W / 2 - box.width / 2, 860
    def ribbons(t, f):
        v = in_out(prog(t, 2.0, 2.9)); h = in_out(prog(t, 2.9, 3.7)); dd = ImageDraw.Draw(f)
        (x0, y0), (x1, _), (x2, y2), (x3, _) = [(BX + x, BY + y) for x, y in quad]
        if v > 0:
            topx, botx = (x0 + x1) / 2, (x3 + x2) / 2; hw = 46
            yb = y0 + (y2 + 170 - y0) * v
            ym = min(yb, y2)
            dd.polygon([(topx - hw * .85, y0), (topx + hw * .85, y0), (topx + (botx - topx) * (ym - y0) / (y2 - y0) + hw, ym), (topx + (botx - topx) * (ym - y0) / (y2 - y0) - hw, ym)], fill=RED2 + (255,))
            if yb > y2: dd.rectangle([botx - hw, y2, botx + hw, yb], fill=RED + (255,))
            dd.line([(topx - 10, y0), (topx - 10 + (botx - topx) * (ym - y0) / (y2 - y0), ym)], fill=(255, 140, 150, 200), width=6)
        if h > 0:
            yl = y0 + (y2 - y0) * 0.5; lx = x0 + (x3 - x0) * 0.5; rx2 = x1 + (x2 - x1) * 0.5; hh = 30
            xe = lx + (rx2 - lx) * h
            dd.polygon([(lx, yl - hh), (xe, yl - hh), (xe, yl + hh), (lx, yl + hh)], fill=RED2 + (255,))
            dd.line([(lx, yl - 8), (xe, yl - 8)], fill=(255, 140, 150, 200), width=6)
            if h >= 1: dd.rectangle([x3, y2 + 60, x2, y2 + 110], fill=RED + (255,))
    bow = Image.new("RGBA", (440, 260), (0, 0, 0, 0)); bd = ImageDraw.Draw(bow)
    bd.ellipse([20, 40, 230, 200], fill=RED2 + (255,)); bd.ellipse([210, 40, 420, 200], fill=RED2 + (255,))
    bd.ellipse([70, 80, 190, 160], fill=RED + (255,)); bd.ellipse([250, 80, 370, 160], fill=RED + (255,))
    bd.polygon([(200, 140), (120, 260), (175, 260), (215, 160)], fill=RED + (255,)); bd.polygon([(240, 140), (320, 260), (265, 260), (225, 160)], fill=RED + (255,))
    bd.ellipse([180, 90, 260, 170], fill=RED2 + (255,)); bd.ellipse([196, 104, 222, 126], fill=(255, 255, 255, 110))
    bow = shadowed(bow, 10, (0, 12), 120)
    tag = Image.new("RGBA", (150, 100), (0, 0, 0, 0)); td = ImageDraw.Draw(tag); td.polygon([(30, 0), (150, 0), (150, 100), (30, 100), (0, 50)], fill=(244, 230, 200, 255)); td.ellipse([18, 42, 34, 58], fill=(120, 80, 50, 255))
    orbit = [(random.Random(i).uniform(0, 6.28), random.Random(i + 50).uniform(250, 520), random.Random(i + 9).uniform(10, 24)) for i in range(26)]
    ov = Overlay(spec, accent, 4.6, 7.0, top=150)
    def frame(t):
        f = bg.copy(); sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([BX - 20, BY + box.height - 60, BX + box.width + 20, BY + box.height + 60], fill=(0, 0, 0, 160))
        f.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30)))
        bob = 6 * math.sin(t * 2) if t > 3.8 else 0
        f.alpha_composite(box, (int(BX), int(BY + bob)))
        ribbons(t, f)
        cx = W / 2; topy = BY + (quad[0][1] + quad[3][1]) * 0.5
        if t >= 3.8:
            k = out_back(prog(t, 3.8, 4.25), 2.2); paste_scaled(f, bow, cx, topy - 40, k)
            sw = math.sin(t * 3) * 14 * (1 - prog(t, 4.2, 6.5)); paste_scaled(f, tag, cx + 230, topy + 40, out_back(prog(t, 4.0, 4.4)), angle=sw)
            if t < 4.4:
                fl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); R = 80 + 700 * (t - 3.8) / 0.6
                ImageDraw.Draw(fl).ellipse([cx - R, topy - 40 - R, cx + R, topy - 40 + R], outline=GOLD2 + (int(220 * (1 - (t - 3.8) / 0.6)),), width=16)
                f.alpha_composite(fl.filter(ImageFilter.GaussianBlur(4)))
        sd = ImageDraw.Draw(f); ak = prog(t, 0.9, 1.4) * (1 - prog(t, 3.6, 4.2)) + 0.4 * prog(t, 4.2, 4.8)
        for a0, rad, s in orbit:
            a = a0 + t * 2.4; rr = rad * (1 - 0.35 * prog(t, 1.0, 3.8)); x = cx + rr * math.cos(a); y = BY + 260 + rr * 0.45 * math.sin(a)
            if ak > 0: star(sd, x, y, s * (0.7 + 0.3 * math.sin(t * 7 + a0)), 230 * ak)
        ov.draw(f, t); return f
    au = Audio(DUR); au.whoosh(0.9, 1.0, 0.1); au.whoosh(2.0, 0.9, 0.15); au.whoosh(2.9, 0.8, 0.15); au.bell(3.8, 1568, 2.0, 0.2); au.bell(3.95, 2093, 2.0, 0.14)
    au.bed(4.4); return frame, DUR, au

# ---------- template: dome ----------
def tpl_dome(spec, accent):
    DUR = 9.5; D = 860; tray_ph = cover(photo(spec["photo"]).convert("RGB"), D, D).convert("RGBA")
    m = Image.new("L", (D, D), 0); ImageDraw.Draw(m).ellipse([0, 0, D - 1, D - 1], fill=255); tray_ph.putalpha(m.filter(ImageFilter.GaussianBlur(3)))
    tray = Image.new("RGBA", (D + 80, D + 120), (0, 0, 0, 0)); td = ImageDraw.Draw(tray)
    td.ellipse([0, 40, D + 80, D + 120], fill=(60, 34, 20, 255)); td.ellipse([0, 20, D + 80, D + 100], fill=(96, 56, 32, 255)); tray.alpha_composite(tray_ph, (40, 30))
    tray = shadowed(tray, 30, (0, 30), 200)
    macros = [(cover(photo(p).convert("RGB"), W, H).convert("RGBA"), n) for p, n in spec.get("macros", [])]
    mpills = [pill(n.upper(), F(MONT, 50, 800), DARK + (255,), CREAM) for _, n in macros]
    vapor = [(random.Random(i).uniform(-1, 1), random.Random(i + 3).uniform(0.2, 1), random.Random(i + 6).uniform(60, 140)) for i in range(60)]
    ov = Overlay(spec, accent, 6.7, 8.0, top=170, hook_end=2.4)
    cx, cy = W / 2, 1060; LIFT = (0.6, 1.8); MAC = 4.0; per = 0.65
    def frame(t):
        f = Image.new("RGBA", (W, H), (6, 6, 8, 255))
        mi = int((t - MAC) / per) if t >= MAC else -1
        if 0 <= mi < len(macros):
            k = (t - MAC - mi * per) / per; img = macros[mi][0]; sc = 1.0 + 0.12 * k
            paste_scaled(f, img, W / 2, H / 2, sc)
            vg = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(vg).rectangle([0, H - 420, W, H], fill=(0, 0, 0, 140)); f.alpha_composite(vg.filter(ImageFilter.GaussianBlur(60)))
            paste_scaled(f, mpills[mi], W / 2, 1700, out_back(prog(k, 0, 0.3)))
        else:
            zoom = 1.0 + 0.22 * in_out(prog(t, 2.0, MAC)) if t < MAC else 1.0
            paste_scaled(f, tray, cx, cy, zoom)
            if t < LIFT[1] + 0.1:  # glass dome
                k = in_cubic_(prog(t, *LIFT)); dy = -1500 * k
                g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
                gd.ellipse([cx - 480, cy - 620 + dy, cx + 480, cy + 420 + dy], fill=(255, 255, 255, 26), outline=(255, 255, 255, 120), width=6)
                gd.arc([cx - 400, cy - 560 + dy, cx + 260, cy + 200 + dy], 200, 260, fill=(255, 255, 255, 170), width=24)
                gd.ellipse([cx - 50, cy - 680 + dy, cx + 50, cy - 600 + dy], fill=(200, 200, 210, 255))
                g2 = g.copy(); g2.putalpha(g.getchannel("A")); m2 = Image.new("L", (W, H), 255); ImageDraw.Draw(m2).rectangle([0, cy + 300 + dy, W, H], fill=0)
                f.alpha_composite(Image.composite(g, Image.new("RGBA", (W, H), (0, 0, 0, 0)), m2))
            vk = prog(t, LIFT[0] + 0.2, LIFT[0] + 2.6)
            if 0 < vk < 1:
                vl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); vd = ImageDraw.Draw(vl)
                for vx, vs, r in vapor:
                    x = cx + vx * (300 + 500 * vk); y = cy - 100 + 380 * vk * vs
                    vd.ellipse([x - r, y - r * .6, x + r, y + r * .6], fill=(230, 210, 190, int(70 * math.sin(math.pi * vk))))
                f.alpha_composite(vl.filter(ImageFilter.GaussianBlur(30)))
            sd = ImageDraw.Draw(f)
            for i in range(8):
                a = max(0, math.sin(t * 3 + i * 2)) * 220 * prog(t, LIFT[1], LIFT[1] + 0.5)
                if a > 20: star(sd, cx + 360 * math.cos(i * 0.8 + 0.3), cy + 360 * math.sin(i * 0.8 + 0.3) * 0.9, 16, a)
        if 0 <= t - MAC < 0.05 or (t >= MAC and abs(((t - MAC) % per)) < 0.04 and t < MAC + per * len(macros)):
            f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, 50)))
        ov.draw(f, t); return f
    au = Audio(DUR); au.bell(LIFT[0], 3136, 1.0, 0.08); au.noise(LIFT[0] + 0.2, 1.8, 0.05, 1.2)
    for i in range(len(macros)): au.thud(MAC + i * per, 0.25); au.click(MAC + i * per, 0.2)
    au.bed(2.0, [(0, 523), (0.5, 659), (1.0, 784), (1.5, 1046), (2.0, 988), (2.5, 784), (3.0, 659), (3.5, 784)])
    return frame, DUR, au

def in_cubic_(x): return x ** 3

TEMPLATES = dict(wrap=tpl_wrap, slot=tpl_slot, sled=tpl_sled, skate=tpl_skate, giftwrap=tpl_giftwrap, dome=tpl_dome)

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); accent = tuple(spec.get("accent", [226, 192, 120]))
    frame, dur, au = TEMPLATES[spec["template"]](spec, accent)
    pv = [float(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else None
    encode(frame, dur, sys.argv[2], au, pv)
