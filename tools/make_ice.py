"""Ice crack reel: the product is frozen under a sheet of ice, three hammer strikes crack it,
the ice shatters, the product rises out with cold mist, then name pill, price and logo.
spec: photo, hook, product, price, accent (rgb list), mirror_fix (bool), out duration 9s.
Usage: python3 tools/make_ice.py spec.json out.mp4"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import (W, H, FPS, DARK, CREAM, GOLD2, MONT, LOGO, F, clamp, prog, out_cubic,
                        out_back, in_out, paste_scaled, text_sprite, layout_hook, pill, sticker, strip_emoji)

DUR = 9.5
SWITCHES = [4.0, 4.6, 5.2, 5.8]
LINEUP = 6.5
STRIKES = [0.55, 1.35, 2.15]
SHATTER = 2.9

def clean_bottle(a, side=None):
    """Bottle photos often have fruit beside or in front of the bottle. Keep only the bottle's columns,
    then copy the cleaner side over the other side near the bottom (never across the label text)."""
    al = a[:, :, 3]
    ys = np.nonzero(al.max(1) > 128)[0]; top, bot = ys.min(), ys.max(); hgt = bot - top
    row = al[top + int(hgt * 0.5)] > 200
    runs, start = [], None
    for x, v in enumerate(list(row) + [False]):
        if v and start is None: start = x
        if not v and start is not None: runs.append((start, x - 1)); start = None
    L, R = max(runs, key=lambda r: r[1] - r[0]); cx = (L + R) // 2; half = (R - L) // 2 + 3
    a[:, : max(0, cx - half)] = 0; a[:, cx + half + 1:] = 0
    y0 = top + int(hgt * 0.87); y1 = top + int(hgt * 0.74)
    lc = (a[y1:, cx - half: cx, 3] > 200).sum(); rc = (a[y1:, cx + 1: cx + half + 1, 3] > 200).sum()
    left_clean = (lc >= rc) if side is None else side == "left"
    rng = range(cx, cx + half + 1) if left_clean else range(cx - half, cx + 1)
    for x in rng:
        mx = 2 * cx - x
        if not (0 <= mx < a.shape[1]): continue
        a[y0:, x] = a[y0:, mx]
        if abs(x - cx) > half * 0.72: a[y1:y0, x] = a[y1:y0, mx]
    a[:, :, 3] = np.where(a[:, :, 3] > 30, a[:, :, 3], 0)
    return a

def cutout(photo, mirror_fix=False, side=None):
    cache = os.path.splitext(photo)[0] + ".cut.png"
    if os.path.exists(cache):
        im = Image.open(cache).convert("RGBA")
    else:
        from rembg import remove, new_session
        im = remove(Image.open(photo), session=new_session("u2net")).convert("RGBA")
        im.save(cache)
    a = np.array(im)
    if mirror_fix: a = clean_bottle(a, side)
    im = Image.fromarray(a)
    return im.crop(im.getbbox())

def ice_texture(seed=3):
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, H)[:, None]
    base = np.zeros((H, W, 3), np.float32)
    top, bot = np.array([214, 233, 246]), np.array([158, 196, 226])
    base[:] = top * (1 - y[..., None] * 0 - y[..., None]) + bot * y[..., None]
    for sc, amp, bl in ((60, 10, 20), (180, 14, 40), (420, 12, 60)):
        n = rng.random((H // sc + 2, W // sc + 2)).astype(np.float32)
        n = Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(bl))
        n = np.array(n, np.float32) / 255
        base += (n[..., None] - 0.5) * amp * 4
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    r = random.Random(seed)
    for _ in range(900):  # frost speckles
        x, yy, s = r.uniform(0, W), r.uniform(0, H), r.uniform(1, 3.5)
        d.ellipse([x - s, yy - s, x + s, yy + s], fill=(255, 255, 255, r.randint(60, 200)))
    for _ in range(60):  # faint old scratches
        x, yy = r.uniform(0, W), r.uniform(0, H); a = r.uniform(0, math.pi); L = r.uniform(60, 260)
        d.line([x, yy, x + L * math.cos(a), yy + L * math.sin(a)], fill=(255, 255, 255, 50), width=2)
    return im.filter(ImageFilter.GaussianBlur(0.6))

def crack_paths(cx, cy, seed=7):
    r = random.Random(seed); levels = [[], [], []]
    def branch(x, y, ang, length, lvl, depth):
        pts = [(x, y)]; seg = 26
        for _ in range(int(length / seg)):
            ang += r.uniform(-0.35, 0.35); x += seg * math.cos(ang); y += seg * math.sin(ang); pts.append((x, y))
            if depth < 2 and r.random() < 0.12:
                branch(x, y, ang + r.choice([-1, 1]) * r.uniform(0.5, 1.0), length * 0.45, min(2, lvl + 1), depth + 1)
        levels[lvl].append(pts)
    for i in range(7): branch(cx, cy, i / 7 * 2 * math.pi + r.uniform(-.2, .2), r.uniform(220, 380), 0, 0)
    for i in range(9): branch(cx, cy, r.uniform(0, 2 * math.pi), r.uniform(420, 700), 1, 0)
    for i in range(12): branch(cx + r.uniform(-60, 60), cy + r.uniform(-60, 60), r.uniform(0, 2 * math.pi), r.uniform(500, 900), 2, 0)
    return levels

def draw_cracks(im, levels, upto, grow):
    d = ImageDraw.Draw(im)
    for lvl in range(upto + 1):
        g = grow if lvl == upto else 1.0
        for pts in levels[lvl]:
            n = max(2, int(len(pts) * g))
            p = pts[:n]
            d.line([(x + 2, y + 3) for x, y in p], fill=(60, 100, 140, 150), width=3)
            d.line(p, fill=(255, 255, 255, 235), width=4 if lvl == 0 else 3)

def ring_points(cx, cy, rx, ry, seed=11, n=40, jag=0.12):
    r = random.Random(seed); pts = []
    for i in range(n):
        a = i / n * 2 * math.pi; k = 1 + r.uniform(-jag, jag)
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    return pts

def shards(cx, cy, rx, ry, seed=5):
    r = random.Random(seed); out = []
    for i in range(34):
        a = r.uniform(0, 2 * math.pi); rad = r.uniform(0.1, 1.0)
        x, y = cx + rx * rad * math.cos(a), cy + ry * rad * math.sin(a)
        s = r.uniform(50, 130); poly = []
        k = r.randint(3, 5)
        for j in range(k):
            aa = j / k * 2 * math.pi + r.uniform(-.4, .4); rr = s * r.uniform(0.5, 1)
            poly.append((rr * math.cos(aa), rr * math.sin(aa)))
        sp = r.uniform(700, 1500)
        out.append(dict(x=x, y=y, vx=math.cos(a) * sp * r.uniform(.6, 1), vy=math.sin(a) * sp * r.uniform(.6, 1) - 300,
                        rot=r.uniform(-400, 400), poly=poly, shade=r.randint(215, 250)))
    return out

def mist_particles(n=120, seed=9):
    r = random.Random(seed)
    return [(r.uniform(150, W - 150), r.uniform(900, 1700), r.uniform(18, 55), r.uniform(40, 120), r.uniform(0, 6.28)) for _ in range(n)]

def star(d, x, y, s, a):
    c = (255, 255, 255, int(a))
    d.polygon([(x, y - s), (x + s * .18, y - s * .18), (x + s, y), (x + s * .18, y + s * .18), (x, y + s),
               (x - s * .18, y + s * .18), (x - s, y), (x - s * .18, y - s * .18)], fill=c)

def make_audio(path):
    sr = 44100; n = int(DUR * sr); a = np.zeros(n, np.float32); rng = np.random.default_rng(1)
    def add(t, sig):
        i = int(t * sr); j = min(n, i + len(sig)); a[i:j] += sig[: j - i]
    def bell(f, d=1.6, v=0.18):
        tt = np.arange(int(d * sr)) / sr
        return v * np.exp(-3.2 * tt) * (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt) + 0.25 * np.sin(2 * np.pi * f * 5.4 * tt))
    for t in STRIKES:  # crack: sharp noise burst plus low thud
        L = int(0.22 * sr); tt = np.arange(L) / sr
        noise = rng.standard_normal(L).astype(np.float32) * np.exp(-28 * tt)
        hp = np.concatenate([[0], np.diff(noise)])
        add(t, 0.55 * hp + 0.35 * np.sin(2 * np.pi * 90 * tt) * np.exp(-18 * tt))
    L = int(1.2 * sr); tt = np.arange(L) / sr  # shatter and tinkles
    add(SHATTER, 0.45 * np.concatenate([[0], np.diff(rng.standard_normal(L).astype(np.float32))]) * np.exp(-4 * tt))
    for k in range(14):
        add(SHATTER + rng.uniform(0, 0.9), bell(rng.uniform(2200, 4200), 0.35, 0.05))
    L = int(1.6 * sr); tt = np.arange(L) / sr  # fizz
    fz = rng.standard_normal(L).astype(np.float32); fz = np.concatenate([[0], np.diff(fz)]) * 0.12
    add(3.6, fz * np.minimum(1, tt * 4) * np.exp(-1.6 * tt))
    for t in SWITCHES:  # whoosh and pop on each flavour switch
        L = int(0.25 * sr); tt = np.arange(L) / sr
        add(t - 0.08, 0.10 * rng.standard_normal(L).astype(np.float32) * np.sin(np.pi * tt / 0.25))
        add(t, 0.35 * np.sin(2 * np.pi * (500 + 900 * tt) * tt) * np.exp(-25 * tt))
    for k, t in enumerate(np.arange(LINEUP, LINEUP + 0.5, 0.1)): add(t, bell(1046 + 130 * k, 0.6, 0.08))
    melody = [(4.0, 784), (4.3, 988), (4.6, 1175), (4.9, 1568), (5.6, 1319), (5.9, 1175), (6.2, 988), (6.8, 1175), (7.2, 1568)]
    for t, f in melody: add(t, bell(f, 1.4, 0.12))
    for t in np.arange(3.9, DUR - 0.3, 0.6):  # soft sleigh bell shake on the beat
        L = int(0.12 * sr); tt = np.arange(L) / sr
        add(t, 0.06 * rng.standard_normal(L).astype(np.float32) * np.exp(-30 * tt) * np.sin(2 * np.pi * 6000 * tt))
    fade = np.ones(n, np.float32); fl = int(0.6 * sr); fade[-fl:] = np.linspace(1, 0, fl)
    a = np.clip(a * fade / max(1e-6, np.abs(a).max()) * 0.9, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((a * 32767).astype(np.int16).tobytes())

def render(spec, out, preview=None):
    accent = tuple(spec.get("accent", [235, 150, 50]))
    flav = spec.get("flavours") or [{"photo": spec["photo"], "name": spec["product"]}]
    PH = 1080; sprites = []
    for fl in flav:
        pr = cutout(fl["photo"], spec.get("mirror_fix", False), fl.get("clean_side"))
        sprites.append(pr.resize((int(pr.width * PH / pr.height), PH), Image.LANCZOS))
    ps = sprites[0]
    flav_pills = [pill(fl["name"].upper(), F(MONT, 50, 800), DARK + (255,), CREAM) for fl in flav]
    LH = 560; small = [sp.resize((int(sp.width * LH / sp.height), LH), Image.LANCZOS) for sp in sprites]
    gap = 14; total = sum(sp.width for sp in small) + gap * (len(small) - 1)
    if total > W - 60:
        k = (W - 60) / total; small = [sp.resize((int(sp.width * k), int(sp.height * k)), Image.LANCZOS) for sp in small]
        total = sum(sp.width for sp in small) + gap * (len(small) - 1)
    lx = []; x = (W - total) / 2
    for sp in small: lx.append(x + sp.width / 2); x += sp.width + gap
    head = text_sprite(spec.get("lineup_title", "").upper(), F(MONT, 92, 900), accent, stroke=3) if spec.get("lineup_title") else None
    sub = text_sprite(spec.get("lineup_sub", "").upper(), F(MONT, 46, 800), CREAM, stroke=2) if spec.get("lineup_sub") else None
    cx, cy = W // 2, 1060
    frozen = ps.filter(ImageFilter.GaussianBlur(4))
    fa = np.array(frozen).astype(np.float32); fa[..., :3] = fa[..., :3] * 0.72 + np.array([150, 190, 225]) * 0.28
    fa[..., 3] *= 0.85; frozen = Image.fromarray(fa.astype(np.uint8))
    ice = ice_texture()
    levels = crack_paths(cx, cy - 60)
    hole_rx, hole_ry = ps.width / 2 + 120, PH / 2 + 110
    hole = ring_points(cx, cy, hole_rx, hole_ry)
    hole_mask = Image.new("L", (W, H), 0); ImageDraw.Draw(hole_mask).polygon(hole, fill=255)
    hole_mask = hole_mask.filter(ImageFilter.GaussianBlur(2))
    depth = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(depth)  # inside of the hole: deep blue water
    dd.polygon(hole, fill=(40, 90, 140, 255))
    inner = ring_points(cx, cy, hole_rx - 40, hole_ry - 40, seed=12, jag=0.08)
    dd.polygon(inner, fill=(24, 62, 104, 255))
    depth = depth.filter(ImageFilter.GaussianBlur(18))
    rim = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(rim).line(hole + [hole[0]], fill=(255, 255, 255, 230), width=14)
    rim = rim.filter(ImageFilter.GaussianBlur(3))
    sh = shards(cx, cy, hole_rx, hole_ry); mist = mist_particles()
    words, _ = layout_hook(strip_emoji(spec["hook"]), size=100, top=150, accent=accent)
    name = pill(spec["product"].upper(), F(MONT, 46, 800), DARK + (255,), CREAM)
    stick = sticker(spec["price"], accent)
    logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((520, int(logo.height * 520 / logo.width)), Image.LANCZOS)
    endcard = Image.new("RGBA", (720, 340), (0, 0, 0, 0)); ed = ImageDraw.Draw(endcard)
    ed.rounded_rectangle([0, 0, 719, 339], 46, fill=CREAM + (245,))
    lh = 210; lg = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
    endcard.alpha_composite(lg, ((720 - lg.width) // 2, 22))
    uf = F(MONT, 50, 800); uw = ed.textlength("tropicai.net", font=uf)
    ed.text(((720 - uw) / 2, 340 - 84), "tropicai.net", font=uf, fill=DARK)
    sr = random.Random(4); sparks = [(sr.uniform(-0.4, 0.4), sr.uniform(-0.45, 0.45), sr.uniform(14, 30), sr.uniform(0, 6.28)) for _ in range(9)]
    tmp = out + ".tmp.mp4"
    times = preview if preview else [fi / FPS for fi in range(int(DUR * FPS))]
    p = None if preview else subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for t in times:
        shake = 0.0
        for s in STRIKES + [SHATTER]:
            if 0 <= t - s < 0.25: shake = max(shake, (1 - (t - s) / 0.25) * (22 if s == SHATTER else 14))
        ox, oy = int(math.sin(t * 90) * shake), int(math.cos(t * 77) * shake)
        f = Image.new("RGBA", (W, H), (150, 190, 220, 255))
        broken = t >= SHATTER
        if not broken:
            f.alpha_composite(frozen, (cx - frozen.width // 2, cy - frozen.height // 2))
            iceL = ice.copy(); iceL.putalpha(105); f.alpha_composite(iceL)
        else:
            f.alpha_composite(ice)
            f.alpha_composite(Image.composite(depth, Image.new("RGBA", (W, H), (0, 0, 0, 0)), hole_mask))
        # cracks
        lvl, grow = -1, 1.0
        for i, s in enumerate(STRIKES):
            if t >= s: lvl = i; grow = out_cubic(prog(t, s, s + 0.18))
        if lvl >= 0:
            cr = Image.new("RGBA", (W, H), (0, 0, 0, 0)); draw_cracks(cr, levels, lvl, grow)
            if broken:  # cracks stay only on the ice around the hole
                cr = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 0)), cr, hole_mask)
            f.alpha_composite(cr)
        if broken:
            f.alpha_composite(rim)
            # product rises: pops clear, then lifts towards camera
            rise = out_back(prog(t, SHATTER, SHATTER + 0.7), 1.4); lift = 0.0
            idx = min(len(sprites) - 1, sum(1 for sw in SWITCHES[: len(sprites) - 1] if t >= sw))
            last_sw = max([SHATTER] + [sw for sw in SWITCHES[: len(sprites) - 1] if t >= sw])
            pop = out_back(prog(t, last_sw, last_sw + 0.28), 2.2) if last_sw > SHATTER else 1.0
            exitk = in_out(prog(t, LINEUP - 0.15, LINEUP + 0.25)) if len(sprites) > 1 else 0.0
            sc = (0.92 + 0.08 * rise + 0.015 * math.sin(t * 2)) * (0.78 + 0.22 * pop) * (1 - 0.55 * exitk)
            ps = sprites[idx]
            shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(shadow).ellipse([cx - ps.width * .45 * sc, cy + PH * .42 * sc + 40 * lift, cx + ps.width * .45 * sc, cy + PH * .52 * sc + 60 * lift], fill=(10, 30, 60, int(150 - 60 * lift)))
            f.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(30 + 30 * lift)))
            frost = 1 - prog(t, SHATTER + 0.4, 4.6)
            sprite = ps
            if frost > 0:
                fr = np.array(ps).astype(np.float32); fr[..., :3] = fr[..., :3] * (1 - 0.35 * frost) + 235 * 0.35 * frost
                sprite = Image.fromarray(fr.astype(np.uint8))
            paste_scaled(f, sprite, cx, cy - 70 * lift, sc, 1 - exitk)
            if last_sw > SHATTER and t - last_sw < 0.3:  # burst ring on each switch
                k = (t - last_sw) / 0.3; bl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(bl); R = 120 + 520 * k
                bd.ellipse([cx - R, cy - R, cx + R, cy + R], outline=accent + (int(230 * (1 - k)),), width=22)
                f.alpha_composite(bl.filter(ImageFilter.GaussianBlur(5)))
            if exitk > 0:  # the line up of every flavour
                for i, (sp, x) in enumerate(zip(small, lx)):
                    k = out_back(prog(t, LINEUP + 0.08 * i, LINEUP + 0.08 * i + 0.4), 1.8)
                    paste_scaled(f, sp, x, 1090 + 30 * math.sin(t * 2 + i), k)
                if head: paste_scaled(f, head, W / 2, 330, out_back(prog(t, LINEUP + 0.2, LINEUP + 0.55)))
                if sub: paste_scaled(f, sub, W / 2, 450, out_back(prog(t, LINEUP + 0.35, LINEUP + 0.7)))
            d = ImageDraw.Draw(f)
            for sx, sy, ss, ph in sparks:
                a = max(0, math.sin(t * 4 + ph)) * 255 * prog(t, SHATTER + 0.3, SHATTER + 0.8) * (1 - exitk)
                if a > 10: star(d, cx + sx * ps.width * sc, cy - 70 * lift + sy * PH * sc, ss * (0.6 + 0.4 * math.sin(t * 6 + ph)), a)
            # flying shards
            st = t - SHATTER
            if st < 1.1:
                d = ImageDraw.Draw(f)
                for s in sh:
                    x = s["x"] + s["vx"] * st; y = s["y"] + s["vy"] * st + 900 * st * st
                    ang = math.radians(s["rot"] * st); a = int(255 * (1 - st / 1.1))
                    pts = [(x + px * math.cos(ang) - py * math.sin(ang), y + px * math.sin(ang) + py * math.cos(ang)) for px, py in s["poly"]]
                    d.polygon(pts, fill=(s["shade"], s["shade"] + 3 if s["shade"] < 252 else 255, 255, a), outline=(255, 255, 255, a))
            # cold mist
            ml = Image.new("RGBA", (W, H), (0, 0, 0, 0)); md = ImageDraw.Draw(ml)
            ma = prog(t, SHATTER, SHATTER + 0.5) * (1 - 0.6 * prog(t, 6.0, 8.0))
            for x, y, r, spd, ph in mist:
                yy = y - spd * (t - SHATTER) * 1.5; xx = x + 30 * math.sin(t + ph)
                md.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 255, 255, int(40 * ma)))
            f.alpha_composite(ml.filter(ImageFilter.GaussianBlur(14)))
        # impact flashes
        for s in STRIKES + [SHATTER]:
            k = t - s
            if 0 <= k < 0.3:
                fl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fd = ImageDraw.Draw(fl); R = 60 + 900 * k
                fd.ellipse([cx - R, cy - 60 - R, cx + R, cy - 60 + R], outline=(255, 255, 255, int(220 * (1 - k / 0.3))), width=18)
                f.alpha_composite(fl.filter(ImageFilter.GaussianBlur(6)))
                if k < 0.06: f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, 90)))
        # hook text on screen from frame one
        ha = 1 - prog(t, 2.6, 2.9)
        if ha > 0:
            for i, (sp, x, y) in enumerate(words):
                pin = out_back(prog(t, 0.04 * i, 0.04 * i + 0.3))
                paste_scaled(f, sp, x, y, pin, ha)
        # name pill and price
        if t >= SHATTER + 0.3:
            last = max([SHATTER + 0.3] + [sw for sw in SWITCHES[: len(sprites) - 1] if t >= sw])
            pk = out_back(prog(t, last, last + 0.3))
            paste_scaled(f, flav_pills[idx if broken else 0], W / 2, 1745, pk, 1 - prog(t, LINEUP - 0.2, LINEUP))
        if t >= 4.0:
            fade = 1 - prog(t, LINEUP - 0.2, LINEUP)
            paste_scaled(f, stick, W - 150, 760, out_back(prog(t, 4.0, 4.4)), fade, angle=-12)
        if t >= LINEUP + 0.6:
            k = out_cubic(prog(t, LINEUP + 0.6, LINEUP + 1.0))
            paste_scaled(f, endcard, W / 2, 1700 + 60 * (1 - k), 1.0, k)
        frame = f.convert("RGB")
        if ox or oy: frame = ImageChops.offset(frame, ox, oy)
        if preview:
            frame.save(f"{out}.{t:.2f}.jpg", quality=88); continue
        p.stdin.write(frame.tobytes())
    if preview: return
    p.stdin.close(); p.wait()
    wav = out + ".wav"; make_audio(wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    os.remove(tmp); os.remove(wav)

if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fix = lambda p: p if os.path.isabs(p) else os.path.join(root, p)
    if "photo" in spec: spec["photo"] = fix(spec["photo"])
    for fl in spec.get("flavours", []): fl["photo"] = fix(fl["photo"])
    pv = [float(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else None
    render(spec, sys.argv[2], pv)
