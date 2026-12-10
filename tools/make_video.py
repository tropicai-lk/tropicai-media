"""Animated 9s vertical promo from one product photo.
Scenes: circle reveal + hook word pop (0 to 3.6s), whip pan, product card with
name pill and price sticker (3.9 to 6.5s), green circle wipe to logo outro (6.5 to 9s).
Frames drawn with PIL and piped raw into ffmpeg (one encode)."""
import math, os, random, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
DARK, CREAM, GOLD, GOLD2 = (14, 31, 21), (247, 241, 230), (201, 164, 92), (226, 192, 120)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MONT = os.path.join(HERE, "fonts", "Montserrat.ttf")
SERIF = os.path.join(HERE, "fonts", "Lora.ttf")
LOGO = os.path.join(ROOT, "photos", "logo-full.png")

def F(path, size, wght):
    f = ImageFont.truetype(path, size)
    try: f.set_variation_by_axes([wght])
    except Exception: pass
    return f

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return clamp((t - a) / (b - a))
def out_cubic(x): return 1 - (1 - x) ** 3
def in_cubic(x): return x ** 3
def out_back(x, s=1.9):
    x -= 1; return x * x * ((s + 1) * x + s) + 1
def in_out(x): return 3 * x * x - 2 * x ** 3

def strip_emoji(s):
    s = re.sub(r"[\u2300-\u23FF\U0001F000-\U0001FFFF☀-➿⬀-⯿️‍\U000E0000-\U000E007F]", "", s)
    return re.sub(r"\s+", " ", s).strip(" :")

def cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))

def paste_scaled(base, sprite, cx, cy, scale, alpha=1.0, angle=0):
    if scale <= 0.01 or alpha <= 0.01: return
    sp = sprite
    if abs(scale - 1) > 0.002:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BILINEAR)
    if angle: sp = sp.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        a = sp.getchannel("A").point(lambda v: int(v * alpha)); sp = sp.copy(); sp.putalpha(a)
    base.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))

def text_sprite(text, font, fill, stroke=0, shadow=True):
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=font, stroke_width=stroke)
    pad = 24
    im = Image.new("RGBA", (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - l + 4, pad - t + 8), text, font=font, fill=(0, 0, 0, 170), stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=DARK)
    return im

def layout_hook(hook, size=112, top=300, accent=None):
    """Words with positions, centred, max 3 lines, last line gold."""
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    accent = accent or GOLD2
    while True:
        f = F(MONT, size, 850)
        lines, cur = [], []
        for w in hook.upper().split():
            t = " ".join(cur + [w])
            if d.textlength(t, font=f) <= W - 150 or not cur: cur.append(w)
            else: lines.append(cur); cur = [w]
        lines.append(cur)
        if len(lines) <= 3 or size <= 70: break
        size -= 8
    sp = d.textlength(" ", font=f); lh = int(size * 1.15)
    words = []
    for li, ln in enumerate(lines):
        widths = [d.textlength(w, font=f) for w in ln]
        x = (W - (sum(widths) + sp * (len(ln) - 1))) / 2
        for w, wd in zip(ln, widths):
            col = accent if li == len(lines) - 1 and len(lines) > 1 else CREAM
            words.append((text_sprite(w, f, col, stroke=3), x + wd / 2, top + li * lh + size * 0.55))
            x += wd + sp
    return words, top + len(lines) * lh

def pill(text, font, bg, fg, padx=44, pady=22):
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=font)
    w, h = r - l + padx * 2, b - t + pady * 2
    im = Image.new("RGBA", (w + 30, h + 30), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([15, 21, 15 + w, 21 + h], h // 2, fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    dd = ImageDraw.Draw(im)
    dd.rounded_rectangle([15, 15, 15 + w, 15 + h], h // 2, fill=bg)
    dd.text((15 + padx - l, 15 + pady - t), text, font=font, fill=fg)
    return im

def sticker(price, col=GOLD2):
    """Premium price tag: deep green disc, fine gold rings, serif price. No 'only', no starburst."""
    r = 140
    im = Image.new("RGBA", (r * 2 + 40, r * 2 + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([20, 30, 20 + 2 * r, 30 + 2 * r], fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(im); g = (226, 192, 120)
    d.ellipse([20, 20, 20 + 2 * r, 20 + 2 * r], fill=(18, 52, 38))
    d.ellipse([28, 28, 12 + 2 * r, 12 + 2 * r], outline=g, width=3)
    d.ellipse([38, 38, 2 + 2 * r, 2 + 2 * r], outline=g + (120,), width=1)
    parts = price.split(" ", 1); cur, num = (parts[0], parts[1]) if len(parts) == 2 else ("", price)
    f1 = F(MONT, 34, 600); f2 = F(SERIF, 78 if len(num) <= 3 else 62 if len(num) <= 5 else 52, 600)
    for txt, f, y in ((cur.upper(), f1, -40), (num, f2, 22)):
        if not txt: continue
        w = d.textlength(txt, font=f)
        d.text((20 + r - w / 2, 20 + r + y - f.size * 0.62), txt, font=f, fill=g)
    return im

def card(photo):
    cw = 820; ch = int(cw * 1.12)
    c = cover(photo, cw, ch).convert("RGBA")
    m = Image.new("L", (cw, ch), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, cw - 1, ch - 1], 48, fill=255)
    out = Image.new("RGBA", (cw + 80, ch + 100), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([40, 60, 40 + cw, 60 + ch], 54, fill=(0, 0, 0, 170))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    border = Image.new("RGBA", (cw + 20, ch + 20), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle([0, 0, cw + 19, ch + 19], 56, fill=CREAM)
    out.alpha_composite(border, (30, 30))
    out.paste(c, (40, 40), m)
    return out

class Dust:
    def __init__(self, n, seed):
        rnd = random.Random(seed)
        self.p = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(2, 6), rnd.uniform(40, 140), rnd.uniform(0, 6.28)) for _ in range(n)]
    def draw(self, base, t, alpha):
        if alpha <= 0: return
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        for x, y, r, sp, ph in self.p:
            yy = (y - sp * t) % H; xx = x + 18 * math.sin(t * 1.3 + ph)
            a = int(alpha * 255 * (0.45 + 0.45 * math.sin(t * 3 + ph)))
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=GOLD2 + (a,))
        base.alpha_composite(layer)

THEMES = {"gold": (226, 192, 120), "festive": (214, 58, 58), "fresh": (150, 205, 95), "amber": (235, 150, 50)}

def render(spec, out):
    """spec keys: photo, hook, beats (list of up to 2 lines), labels (optional, same length),
    product, price, footer, theme, card_photo (optional), music (optional mp3/m4a path)."""
    acc = THEMES.get(spec.get("theme", "gold"), THEMES["gold"])
    photo = Image.open(spec["photo"]).convert("RGB")
    cphoto = Image.open(spec.get("card_photo") or spec["photo"]).convert("RGB")
    beats = [strip_emoji(b) for b in spec.get("beats", [])][:2]
    labels = (spec.get("labels") or ["THE TRUTH", "THE PROOF"])[:len(beats)]
    T_HOOK_END = 2.95
    T_BEATS = 3.25
    T_B = T_BEATS + 2.0 * len(beats) + (0.0 if beats else -0.3)
    T_WHIP2 = T_B - 0.3
    T_OUT = T_B + 2.6
    DUR = T_OUT + 2.6
    N = int(FPS * DUR)
    big = cover(photo, int(W * 1.22), int(H * 1.22)).convert("RGBA")
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(grad)
    for y in range(H):
        a = 200 * clamp(1 - y / 900) ** 1.4 + 120 * clamp((y - 1350) / 570) ** 1.6
        gd.line([(0, y), (W, y)], fill=(5, 14, 9, int(a)))
    blurbg = cover(cphoto, W, H).filter(ImageFilter.GaussianBlur(36)).convert("RGBA")
    blurbg.alpha_composite(Image.new("RGBA", (W, H), DARK + (150,)))
    beatbg = cover(photo, W, H).filter(ImageFilter.GaussianBlur(22)).convert("RGBA")
    beatbg.alpha_composite(Image.new("RGBA", (W, H), DARK + (185,)))
    crd = card(cphoto)
    words, hook_bottom = layout_hook(strip_emoji(spec["hook"]), accent=acc)
    beat_words = [layout_hook(b, size=96, top=820, accent=acc) for b in beats]
    beat_labels = [pill(l.upper(), F(MONT, 40, 800), acc, DARK, 34, 14) for l in labels]
    name_sp = pill(spec["product"].upper(), F(MONT, 52, 800), acc, DARK)
    stk = sticker(spec["price"], acc) if spec.get("price") else None
    foot = pill(spec.get("footer") or "Farm direct from Sri Lanka", F(MONT, 36, 600), DARK + (235,), CREAM, 34, 16)
    logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((760, int(760 * logo.height / logo.width)), Image.LANCZOS)
    cta1 = text_sprite("ORDER NOW", F(MONT, 58, 800), CREAM, shadow=False)
    url_f = F(SERIF, 92, 700); url = "tropicai.net"
    dust = Dust(34, hash(out) & 0xffff)
    tmp = out[:-4] + ".part.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)

    def ring_wipe(base, layer, p, col):
        m = Image.new("L", (W, H), 0); R = p * 1150
        ImageDraw.Draw(m).ellipse([W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R], fill=255)
        base.paste(layer, (0, 0), m)
        ImageDraw.Draw(base).ellipse([W / 2 - R - 10, H / 2 - R - 10, W / 2 + R + 10, H / 2 + R + 10], outline=col, width=11)

    for i in range(N):
        t = i / FPS
        fr = Image.new("RGBA", (W, H), DARK + (255,))
        # A: hook over the photo
        if t < T_BEATS:
            z = 1.22 - 0.14 * out_cubic(prog(t, 0, T_HOOK_END))
            cw, chh = min(int(W * 1.22 / z), big.width), min(int(H * 1.22 / z), big.height)
            x0, y0 = (big.width - cw) // 2, (big.height - chh) // 2
            A = big.crop((x0, y0, x0 + cw, y0 + chh)).resize((W, H), Image.BILINEAR)
            A.alpha_composite(grad); dust.draw(A, t, 0.8)
            for k, (sp, cx, cy) in enumerate(words):
                p = prog(t, 0.3 + k * 0.13, 0.62 + k * 0.13)
                if p <= 0: continue
                ex = in_cubic(prog(t, 2.45, 2.9))
                paste_scaled(A, sp, cx, cy + (1 - out_cubic(p)) * 60 - ex * 120, out_back(p), clamp(p * 2) * (1 - ex))
            up = out_cubic(prog(t, 0.5 + len(words) * 0.13, 0.9 + len(words) * 0.13)) * (1 - prog(t, 2.45, 2.8))
            if up > 0: ImageDraw.Draw(A).rounded_rectangle([W / 2 - 220 * up, hook_bottom + 20, W / 2 + 220 * up, hook_bottom + 34], 7, fill=acc)
            rp = out_cubic(prog(t, 0, 0.55))
            if rp < 1: ring_wipe(fr, A, rp, acc)
            else: fr = A
            if t >= T_HOOK_END:
                wp = in_cubic(prog(t, T_HOOK_END, T_BEATS)); shot = fr
                fr = Image.new("RGBA", (W, H), DARK + (255,))
                fr.alpha_composite(shot.filter(ImageFilter.BoxBlur(int(4 + 40 * wp))), (int(-W * wp), 0))
        # B: expose and prove beats
        if beats and T_HOOK_END <= t < T_B:
            Bf = beatbg.copy(); dust.draw(Bf, t, 0.5)
            for bi, (bw, bb) in enumerate(beat_words):
                s0 = T_BEATS + 2.0 * bi; s1 = s0 + 2.0
                if not (s0 - 0.05 <= t < s1): continue
                lp = out_back(prog(t, s0, s0 + 0.3), 2.2)
                paste_scaled(Bf, beat_labels[bi], W / 2, 700, lp, clamp(lp))
                for k, (sp, cx, cy) in enumerate(bw):
                    p = prog(t, s0 + 0.1 + k * 0.07, s0 + 0.36 + k * 0.07)
                    if p <= 0: continue
                    ex = in_cubic(prog(t, s1 - 0.3, s1))
                    paste_scaled(Bf, sp, cx - ex * 200, cy + (1 - out_cubic(p)) * 50, out_back(p) * (1 - 0.15 * ex), clamp(p * 2) * (1 - ex))
            if t < T_BEATS:
                wp = out_cubic(prog(t, T_HOOK_END, T_BEATS))
                fr.alpha_composite(Bf.filter(ImageFilter.BoxBlur(int(40 * (1 - wp) + 1))), (int(W * (1 - wp)), 0))
            elif t >= T_WHIP2:
                wp = in_cubic(prog(t, T_WHIP2, T_B))
                fr = Image.new("RGBA", (W, H), DARK + (255,))
                fr.alpha_composite(Bf.filter(ImageFilter.BoxBlur(int(4 + 40 * wp))), (int(-W * wp), 0))
            else:
                fr = Bf
        # C: product card
        if T_WHIP2 <= t < T_OUT + 0.6:
            C = blurbg.copy(); dust.draw(C, t, 0.6)
            p = prog(t, T_B - 0.05, T_B + 0.5); tt = t - T_B
            bob = 12 * math.sin(tt * 2.6)
            paste_scaled(C, crd, W / 2, 860 + bob + (1 - out_cubic(p)) * 500, 0.8 + 0.2 * out_back(p, 1.4), 1, -7 + 4.5 * out_cubic(p) + 1.2 * math.sin(tt * 1.7))
            pn = out_cubic(prog(t, T_B + 0.35, T_B + 0.8))
            if pn > 0: paste_scaled(C, name_sp, W / 2 - (1 - pn) * 900, 1500, 1, pn)
            if stk:
                ps = prog(t, T_B + 0.75, T_B + 1.15)
                if ps > 0: paste_scaled(C, stk, 840, 420 + bob * 0.5, out_back(ps, 2.4), clamp(ps * 3), -14 + 14 * out_cubic(ps) + 4 * math.sin(t * 2))
            pf = out_cubic(prog(t, T_B + 1.1, T_B + 1.5))
            if pf > 0: paste_scaled(C, foot, W / 2, 1640 + (1 - pf) * 60, 1, pf)
            if t < T_B:
                wp = out_cubic(prog(t, T_WHIP2, T_B))
                fr.alpha_composite(C.filter(ImageFilter.BoxBlur(int(40 * (1 - wp) + 1))), (int(W * (1 - wp)), 0))
            else:
                fr = C
        # D: outro
        if t >= T_OUT:
            wp = in_out(prog(t, T_OUT, T_OUT + 0.55))
            O = Image.new("RGBA", (W, H), DARK + (255,)); dust.draw(O, t, 0.9)
            pl = prog(t, T_OUT + 0.1, T_OUT + 0.6)
            paste_scaled(O, logo, W / 2, 760, 0.6 + 0.4 * out_back(pl, 1.6), clamp(pl * 2))
            pc = out_cubic(prog(t, T_OUT + 0.8, T_OUT + 1.1))
            paste_scaled(O, cta1, W / 2, 1180 + (1 - pc) * 40, 1, pc)
            n = int(len(url) * prog(t, T_OUT + 1.05, T_OUT + 1.55))
            if n:
                d = ImageDraw.Draw(O); tw = d.textlength(url, font=url_f)
                d.text(((W - tw) / 2, 1240), url[:n], font=url_f, fill=acc)
                ul = out_cubic(prog(t, T_OUT + 1.55, T_OUT + 1.9))
                if ul > 0: d.rounded_rectangle([W / 2 - tw / 2 * ul, 1370, W / 2 + tw / 2 * ul, 1380], 5, fill=CREAM)
            if wp < 1: ring_wipe(fr, O, wp, acc)
            else: fr = O
        ff.stdin.write(fr.convert("RGB").tobytes())
    ff.stdin.close()
    if ff.wait() != 0: raise SystemExit("ffmpeg failed")
    music = spec.get("music")
    if music and os.path.exists(music):
        tmp2 = out[:-4] + ".mix.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-stream_loop", "-1", "-i", music, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-af", f"afade=t=in:d=0.3,afade=t=out:st={DUR - 0.8:.2f}:d=0.8,loudnorm=I=-14:TP=-1.5",
                        "-c:a", "aac", "-b:a", "128k", "-t", f"{DUR:.2f}", "-movflags", "+faststart", tmp2], check=True)
        os.replace(tmp2, tmp)
    else:
        tmp2 = out[:-4] + ".mix.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "64k", "-t", f"{DUR:.2f}", "-movflags", "+faststart", tmp2], check=True)
        os.replace(tmp2, tmp)
    os.replace(tmp, out)
    return DUR


def touch_dot(base, x, y, press=0.0, ring=0.0):
    d = ImageDraw.Draw(base)
    r = 34 - 6 * press
    d.ellipse([x - r - 6, y - r - 6, x + r + 6, y + r + 6], fill=(0, 0, 0, 60))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 230))
    if ring > 0:
        R = 40 + 120 * ring
        d.ellipse([x - R, y - R, x + R, y + R], outline=(255, 255, 255, int(220 * (1 - ring))), width=8)

def heart(size, col):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pts = []
    for k in range(120):
        a = k / 120 * 2 * math.pi
        x = 16 * math.sin(a) ** 3; y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((size / 2 + x * size / 36, size / 2 - y * size / 36))
    d.polygon(pts, fill=col)
    return im

def render_swipe(spec, out):
    """spec: hook, cards [{photo, name, price}] (2 to 4; the last one is the match), match_text,
    footer, theme, music. Swipes through the cards like a dating app, the last one is a match."""
    acc = THEMES.get(spec.get("theme", "gold"), THEMES["gold"])
    cards = spec["cards"]; n = len(cards)
    SW = 1.25  # seconds per swiped card
    T_IN = 0.5; T_MATCH = T_IN + SW * (n - 1); T_OUT = T_MATCH + 3.2; DUR = T_OUT + 2.6
    N = int(FPS * DUR)
    bg = cover(Image.open(cards[-1]["photo"]).convert("RGB"), W, H).filter(ImageFilter.GaussianBlur(40)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), DARK + (200,)))
    sprites = [card(Image.open(c["photo"]).convert("RGB")) for c in cards]
    names = [pill(c["name"].upper(), F(MONT, 46, 800), CREAM, DARK, 36, 18) for c in cards]
    words, hook_bottom = layout_hook(strip_emoji(spec["hook"]), size=86, top=150, accent=acc)
    nope = pill("NEXT", F(MONT, 44, 900), (255, 255, 255), DARK, 30, 12)
    match_sp = text_sprite(spec.get("match_text", "IT'S A MATCH").upper(), F(MONT, 118, 900), acc, stroke=4)
    hrt = heart(220, acc + (255,))
    last = cards[-1]
    stk = sticker(last["price"], acc) if last.get("price") else None
    foot = pill(spec.get("footer") or "Order at tropicai.net", F(MONT, 36, 600), DARK + (235,), CREAM, 34, 16)
    logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((760, int(760 * logo.height / logo.width)), Image.LANCZOS)
    cta1 = text_sprite("ORDER NOW", F(MONT, 58, 800), CREAM, shadow=False)
    url_f = F(SERIF, 92, 700); url = "tropicai.net"
    dust = Dust(30, hash(out) & 0xffff)
    tmp = out[:-4] + ".part.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    CY = 1020
    for i in range(N):
        t = i / FPS
        fr = bg.copy(); dust.draw(fr, t, 0.6)
        # hook stays on top during the swipes
        for k, (sp, cx, cy) in enumerate(words):
            p = prog(t, 0.1 + k * 0.08, 0.4 + k * 0.08)
            if p <= 0: continue
            ex = in_cubic(prog(t, T_MATCH - 0.2, T_MATCH + 0.2))
            paste_scaled(fr, sp, cx, cy + (1 - out_cubic(p)) * 40 - ex * 80, out_back(p), clamp(p * 2) * (1 - ex))
        # stack: draw from the back
        for c in range(n - 1, -1, -1):
            t0 = T_IN + SW * c  # moment this card is on top and starts its swipe
            if c < n - 1:
                gone = prog(t, t0 + 0.55, t0 + 1.0)
                if gone >= 1: continue
            else:
                gone = 0
            depth = max(0, c - max(0, int((t - T_IN) // SW)))
            if c < n - 1 and t >= t0: depth = 0
            sc = 0.86 - 0.05 * depth if t < t0 else 0.86
            y = CY + 40 * depth
            drag = 0
            if c < n - 1 and t >= t0:
                hold = prog(t, t0, t0 + 0.55)
                drag = -60 * math.sin(hold * math.pi / 2) * 0.4 - 1400 * in_cubic(gone)
            ang = -drag / 40
            enter = out_back(prog(t, 0, 0.45), 1.2) if c == 0 else 1
            paste_scaled(fr, sprites[c], W / 2 + drag, y + (1 - enter) * 900, sc * (0.9 + 0.1 * enter), 1, ang)
            if c < n - 1 and t >= t0 and gone < 1:
                paste_scaled(fr, names[c], W / 2 + drag, y + 520 * sc, 1, 1, ang)
                if gone > 0: paste_scaled(fr, nope, W / 2 + drag + 220, y - 380, 1.2, clamp(gone * 3), ang + 12)
                # finger: press, then swipe left
                hold = prog(t, t0, t0 + 0.55)
                touch_dot(fr, W / 2 + 160 + drag * 0.9, y + 200, press=hold, ring=0)
        # match moment
        if t >= T_MATCH:
            tm = t - T_MATCH
            pt = prog(tm, 0, 0.25)
            if tm < 0.6: touch_dot(fr, W / 2 + 120, CY + 150, press=pt, ring=prog(tm, 0.2, 0.6))
            ph = prog(tm, 0.25, 0.75)
            if 0 < ph < 1:
                paste_scaled(fr, hrt, W / 2, CY - 50 - 300 * out_cubic(ph), 0.4 + 1.4 * out_cubic(ph), 1 - ph)
            pm = prog(tm, 0.3, 0.7)
            if pm > 0:
                paste_scaled(fr, match_sp, W / 2, 330, out_back(pm, 2.2), clamp(pm * 2), 3 * math.sin(tm * 3))
            pn = out_cubic(prog(tm, 0.5, 0.9))
            if pn > 0: paste_scaled(fr, names[-1], W / 2, CY + 470, 1.1, pn)
            if stk:
                ps = prog(tm, 0.8, 1.2)
                if ps > 0: paste_scaled(fr, stk, 860, CY - 400, out_back(ps, 2.4), clamp(ps * 3), -14 + 14 * out_cubic(ps))
            pf = out_cubic(prog(tm, 1.1, 1.5))
            if pf > 0: paste_scaled(fr, foot, W / 2, 1760, 1, pf)
        # outro
        if t >= T_OUT:
            wp = in_out(prog(t, T_OUT, T_OUT + 0.55))
            O = Image.new("RGBA", (W, H), DARK + (255,)); dust.draw(O, t, 0.9)
            pl = prog(t, T_OUT + 0.1, T_OUT + 0.6)
            paste_scaled(O, logo, W / 2, 760, 0.6 + 0.4 * out_back(pl, 1.6), clamp(pl * 2))
            pc = out_cubic(prog(t, T_OUT + 0.8, T_OUT + 1.1))
            paste_scaled(O, cta1, W / 2, 1180 + (1 - pc) * 40, 1, pc)
            nn = int(len(url) * prog(t, T_OUT + 1.05, T_OUT + 1.55))
            if nn:
                d = ImageDraw.Draw(O); tw = d.textlength(url, font=url_f)
                d.text(((W - tw) / 2, 1240), url[:nn], font=url_f, fill=acc)
            if wp < 1:
                m = Image.new("L", (W, H), 0); R = wp * 1150
                ImageDraw.Draw(m).ellipse([W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R], fill=255)
                fr.paste(O, (0, 0), m)
                ImageDraw.Draw(fr).ellipse([W / 2 - R - 10, H / 2 - R - 10, W / 2 + R + 10, H / 2 + R + 10], outline=acc, width=11)
            else:
                fr = O
        ff.stdin.write(fr.convert("RGB").tobytes())
    ff.stdin.close()
    if ff.wait() != 0: raise SystemExit("ffmpeg failed")
    finish_audio(tmp, out, spec.get("music"), DUR)
    return DUR

def render_cart(spec, out):
    """spec: hook, items [{photo, name, price?}] (2 or 3), done_text, footer, theme, music.
    A phone shows the Tropicai shop; each item is added to the cart, ORDER NOW is tapped,
    and the products pop out of the screen."""
    acc = THEMES.get(spec.get("theme", "gold"), THEMES["gold"])
    items = spec["items"]; n = len(items)
    PW, PH = 640, 1280; PX, PY = (W - PW) // 2, 520
    STEP = 1.05; T0 = 0.8; T_ORDER = T0 + STEP * n; T_POP = T_ORDER + 0.7; T_OUT = T_POP + 3.4; DUR = T_OUT + 2.6
    N = int(FPS * DUR)
    bg = cover(Image.open(spec.get("background") or items[-1]["photo"]).convert("RGB"), W, H).filter(ImageFilter.GaussianBlur(38)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), DARK + (190,)))
    photos = [Image.open(it["photo"]).convert("RGB") for it in items]
    shots = [cover(ph, PW - 80, 640).convert("RGBA") for ph in photos]
    m = Image.new("L", shots[0].size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], 36, fill=255)
    for sh in shots: sh.putalpha(m)
    thumbs = [card(ph) for ph in photos]
    words, _ = layout_hook(strip_emoji(spec["hook"]), size=80, top=110, accent=acc)
    f_name, f_small, f_btn = F(MONT, 44, 800), F(MONT, 30, 600), F(MONT, 40, 900)
    logo_mark = Image.open(os.path.join(ROOT, "photos", "logo-mark.png")).convert("RGBA").resize((64, 65), Image.LANCZOS)
    done = text_sprite(spec.get("done_text", "ORDERED").upper(), F(MONT, 104, 900), acc, stroke=4)
    foot = pill(spec.get("footer") or "Delivered to your door", F(MONT, 40, 700), CREAM, DARK, 36, 18)
    logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((760, int(760 * logo.height / logo.width)), Image.LANCZOS)
    cta1 = text_sprite("ORDER NOW", F(MONT, 58, 800), CREAM, shadow=False)
    url_f = F(SERIF, 92, 700); url = "tropicai.net"
    dust = Dust(26, hash(out) & 0xffff)
    tmp = out[:-4] + ".part.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    btn_y = 980
    for i in range(N):
        t = i / FPS
        fr = bg.copy(); dust.draw(fr, t, 0.5)
        for k, (sp, cx, cy) in enumerate(words):
            p = prog(t, 0.1 + k * 0.08, 0.4 + k * 0.08)
            if p <= 0: continue
            ex = in_cubic(prog(t, T_POP - 0.1, T_POP + 0.3))
            paste_scaled(fr, sp, cx, cy + (1 - out_cubic(p)) * 40 - ex * 80, out_back(p), clamp(p * 2) * (1 - ex))
        # ---- phone screen ----
        scr = Image.new("RGBA", (PW, PH), CREAM + (255,)); d = ImageDraw.Draw(scr)
        d.rectangle([0, 0, PW, 150], fill=DARK + (255,))
        scr.alpha_composite(logo_mark, (36, 62))
        d.text((116, 76), "tropicai.net", font=F(SERIF, 40, 700), fill=GOLD2)
        # cart icon + badge
        count = sum(1 for k in range(n) if t >= T0 + STEP * k + 0.95)
        cx0, cy0 = PW - 80, 94
        d.rounded_rectangle([cx0 - 30, cy0 - 18, cx0 + 26, cy0 + 20], 6, outline=CREAM, width=5)
        d.ellipse([cx0 - 22, cy0 + 26, cx0 - 10, cy0 + 38], fill=CREAM); d.ellipse([cx0 + 8, cy0 + 26, cx0 + 20, cy0 + 38], fill=CREAM)
        if count:
            bump = max(0, 1 - (t - (T0 + STEP * (count - 1) + 0.95)) * 4)
            r = 22 + 8 * bump
            d.ellipse([cx0 + 14 - r, cy0 - 30 - r, cx0 + 14 + r, cy0 - 30 + r], fill=acc)
            s = f"0{count}"; tw = d.textlength(s, font=f_small)
            d.text((cx0 + 14 - tw / 2, cy0 - 48), s, font=f_small, fill=DARK)
        if t < T_ORDER:
            k = min(n - 1, max(0, int((t - T0) // STEP))) if t >= T0 else 0
            tk = t - (T0 + STEP * k)
            slide = out_cubic(prog(tk, -0.05, 0.18)) if k > 0 else 1
            fly = in_cubic(prog(tk, 0.75, 1.0))
            x = 40 + (1 - slide) * PW
            if fly < 1:
                sh = shots[k]
                if fly > 0:
                    s2 = 1 - 0.9 * fly
                    sh = sh.resize((max(1, int(sh.width * s2)), max(1, int(sh.height * s2))), Image.BILINEAR)
                    x = 40 + (cx0 - 40 - sh.width / 2) * fly; y = 190 + (cy0 - 190) * fly
                else:
                    y = 190
                scr.alpha_composite(sh, (int(x), int(y)))
            if fly == 0:
                d.text((x, 860), items[k]["name"], font=f_name, fill=DARK)
                if items[k].get("price"): d.text((x, 916), items[k]["price"], font=f_small, fill=(90, 90, 80))
            press = prog(tk, 0.45, 0.65)
            bx = 40 + (1 - slide) * PW
            d.rounded_rectangle([bx, btn_y, bx + PW - 80, btn_y + 110], 55, fill=DARK + (255,) if press < 0.5 else (40, 70, 50, 255))
            lab = "ADD TO CART"; tw = d.textlength(lab, font=f_btn)
            d.text((bx + (PW - 80 - tw) / 2, btn_y + 32), lab, font=f_btn, fill=CREAM)
        else:
            to = t - T_ORDER
            d.text((40, 200), "Your cart", font=F(MONT, 52, 800), fill=DARK)
            for k in range(n):
                th = shots[k].resize((140, 140 * shots[k].height // shots[k].width))
                scr.alpha_composite(th, (40, 300 + k * 190))
                d.text((210, 340 + k * 190), items[k]["name"], font=F(MONT, 34, 700), fill=DARK)
            press = prog(to, 0.25, 0.45)
            d.rounded_rectangle([40, btn_y + 30, PW - 40, btn_y + 150], 60, fill=acc if press < 0.5 else DARK + (255,))
            lab = "ORDER NOW"; tw = d.textlength(lab, font=f_btn)
            d.text(((PW - tw) / 2, btn_y + 66), lab, font=f_btn, fill=DARK if press < 0.5 else CREAM)
        pm = Image.new("L", (PW, PH), 0); ImageDraw.Draw(pm).rounded_rectangle([0, 0, PW - 1, PH - 1], 60, fill=255)
        phone = Image.new("RGBA", (PW + 40, PH + 40), (0, 0, 0, 0))
        ImageDraw.Draw(phone).rounded_rectangle([0, 0, PW + 39, PH + 39], 78, fill=(18, 18, 18, 255))
        phone.paste(scr, (20, 20), pm)
        ImageDraw.Draw(phone).rounded_rectangle([PW / 2 - 60, 34, PW / 2 + 60, 62], 14, fill=(18, 18, 18, 255))
        enter = out_cubic(prog(t, 0, 0.5)); leave = in_cubic(prog(t, T_POP + 0.2, T_POP + 0.8))
        fr.alpha_composite(phone, (PX - 20, int(PY - 20 + (1 - enter) * 1400 + leave * 1500)))
        # finger taps
        if t < T_ORDER and t >= T0:
            k = min(n - 1, int((t - T0) // STEP)); tk = t - (T0 + STEP * k)
            if 0.3 < tk < 0.85: touch_dot(fr, PX + PW / 2 + 80, PY + btn_y + 55, press=prog(tk, 0.45, 0.6), ring=prog(tk, 0.55, 0.85))
        if T_ORDER <= t < T_POP:
            to = t - T_ORDER
            touch_dot(fr, PX + PW / 2 + 60, PY + btn_y + 90, press=prog(to, 0.25, 0.4), ring=prog(to, 0.35, 0.7))
        # products pop out of the screen
        if t >= T_POP:
            tp = t - T_POP
            spots = [(W / 2 - 270, 1180, -8), (W / 2 + 270, 1180, 7), (W / 2, 820, 0)][:n] if n == 3 else [(W / 2 - 230, 1000, -6), (W / 2 + 230, 1000, 6)]
            order = list(range(n))
            for k in order:
                pk = prog(tp, 0.12 * k, 0.12 * k + 0.6)
                if pk <= 0: continue
                tx, ty, ang = spots[k]
                x = W / 2 + (tx - W / 2) * out_cubic(pk); y = PY + 500 + (ty - PY - 500) * out_cubic(pk)
                paste_scaled(fr, thumbs[k], x, y + 10 * math.sin(t * 2.4 + k), 0.2 + 0.36 * out_back(pk, 1.6), 1, ang)
            pd = prog(tp, 0.7, 1.1)
            if pd > 0: paste_scaled(fr, done, W / 2, 330, out_back(pd, 2.2), clamp(pd * 2), 2 * math.sin(tp * 3))
            pf = out_cubic(prog(tp, 1.0, 1.4))
            if pf > 0: paste_scaled(fr, foot, W / 2, 1560, 1, pf)
        if t >= T_OUT:
            wp = in_out(prog(t, T_OUT, T_OUT + 0.55))
            O = Image.new("RGBA", (W, H), DARK + (255,)); dust.draw(O, t, 0.9)
            pl = prog(t, T_OUT + 0.1, T_OUT + 0.6)
            paste_scaled(O, logo, W / 2, 760, 0.6 + 0.4 * out_back(pl, 1.6), clamp(pl * 2))
            pc = out_cubic(prog(t, T_OUT + 0.8, T_OUT + 1.1))
            paste_scaled(O, cta1, W / 2, 1180 + (1 - pc) * 40, 1, pc)
            nn = int(len(url) * prog(t, T_OUT + 1.05, T_OUT + 1.55))
            if nn:
                dd = ImageDraw.Draw(O); tw = dd.textlength(url, font=url_f)
                dd.text(((W - tw) / 2, 1240), url[:nn], font=url_f, fill=acc)
            if wp < 1:
                mm = Image.new("L", (W, H), 0); R = wp * 1150
                ImageDraw.Draw(mm).ellipse([W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R], fill=255)
                fr.paste(O, (0, 0), mm)
                ImageDraw.Draw(fr).ellipse([W / 2 - R - 10, H / 2 - R - 10, W / 2 + R + 10, H / 2 + R + 10], outline=acc, width=11)
            else:
                fr = O
        ff.stdin.write(fr.convert("RGB").tobytes())
    ff.stdin.close()
    if ff.wait() != 0: raise SystemExit("ffmpeg failed")
    finish_audio(tmp, out, spec.get("music"), DUR)
    return DUR

def finish_audio(tmp, out, music, DUR):
    tmp2 = out[:-4] + ".mix.mp4"
    if music and os.path.exists(music):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-stream_loop", "-1", "-i", music, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-af", f"afade=t=in:d=0.3,afade=t=out:st={DUR - 0.8:.2f}:d=0.8", "-c:a", "aac", "-b:a", "128k",
                        "-t", f"{DUR:.2f}", "-movflags", "+faststart", tmp2], check=True)
    else:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "64k", "-t", f"{DUR:.2f}", "-movflags", "+faststart", tmp2], check=True)
    os.replace(tmp2, out); os.remove(tmp)

if __name__ == "__main__":
    import json
    spec = json.load(open(sys.argv[1]))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    for k in ("photo", "card_photo", "music"):
        if spec.get(k) and not os.path.isabs(spec[k]):
            cand = os.path.join(ROOT, spec[k])
            spec[k] = cand if os.path.exists(cand) else os.path.join(base, spec[k])
    for c in spec.get("cards", []) + spec.get("items", []):
        if not os.path.isabs(c["photo"]): c["photo"] = os.path.join(ROOT, c["photo"])
    if spec.get("background") and not os.path.isabs(spec["background"]): spec["background"] = os.path.join(ROOT, spec["background"])
    fn = {"swipe": render_swipe, "cart": render_cart}.get(spec.get("template"), render)
    print(f"{fn(spec, sys.argv[2]):.1f}s", sys.argv[2])
