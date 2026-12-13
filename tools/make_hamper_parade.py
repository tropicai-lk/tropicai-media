"""Hamper "what's inside" reel: hamper card with hook, quick cuts of every item (real photos) with
a counter and name pill, then the hamper again with name pill, premium price tag and end card.
usage: make_hamper_parade.py spec.json out.mp4 [preview times]"""
import json, math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import W, H, FPS, DARK, CREAM, GOLD2, MONT, SERIF, ROOT, F, prog, out_cubic, out_back, paste_scaled, layout_hook, pill, sticker, card, text_sprite
from make_fx import Audio, encode, endcard

spec = json.load(open(sys.argv[1])); out = sys.argv[2]; preview = [float(x) for x in sys.argv[3:]] or None
def P(p): return Image.open(p if os.path.isabs(p) else os.path.join(ROOT, p)).convert("RGB")

items = spec["items"]; N = len(items); STEP = spec.get("step", 0.55)
T_IN = 2.6; T_OUT = T_IN + N * STEP; DUR = T_OUT + 3.4

# background: deep green gradient with a warm glow, drawn once
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
k = yy / H; bg = np.zeros((H, W, 3), np.float32)
for c, (a, b) in enumerate(zip((12, 44, 28), (5, 18, 12))): bg[..., c] = a * (1 - k) + b * k
glow = np.exp(-(((xx - W / 2) / 620) ** 2 + ((yy - 980) / 760) ** 2))
bg += glow[..., None] * np.array([70, 52, 22], np.float32)
BG = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert("RGBA")
rng = random.Random(5); specks = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.5, 4), rng.uniform(20, 70), rng.uniform(0, 6.28)) for _ in range(110)]

hamper = card(P(spec["hamper"]))
item_cards = [card(P(it["photo"])) for it in items]
words, _ = layout_hook(spec["hook"], size=100, top=200)
hdr = text_sprite(spec.get("inside", "WHAT'S INSIDE"), F(MONT, 44, 800), GOLD2, shadow=False)
LF = F(SERIF, 60, 600); CF = F(MONT, 34, 700)
labels = [pill(it["name"], LF, (11, 25, 17, 240), CREAM, padx=50, pady=20) for it in items]
counts = [text_sprite(f"{i + 1} / {N}", CF, GOLD2, shadow=False) for i in range(N)]
name = pill(spec["product"].upper(), F(MONT, 46, 800), DARK + (255,), CREAM)
stick = sticker(spec["price"]) if spec.get("price") else None
ec = endcard()

def frame(t):
    im = BG.copy(); d = ImageDraw.Draw(im)
    for x, y, s, sp, ph in specks:
        y2 = (y + sp * t) % H; x2 = x + 14 * math.sin(t + ph); a = int(120 + 100 * math.sin(t * 2 + ph))
        d.ellipse([x2 - s, y2 - s, x2 + s, y2 + s], fill=(226, 192, 120, max(0, a)))
    if t < T_IN:
        sc = 0.9 * out_back(prog(t, 0.0, 0.45)) + 0.03 * t / T_IN
        a = 1 - prog(t, T_IN - 0.15, T_IN)
        paste_scaled(im, hamper, W / 2, 1090, sc, a)
        for i, (sp, x, y) in enumerate(words): paste_scaled(im, sp, x, y, out_back(prog(t, 0.04 * i, 0.04 * i + 0.3)), a)
    elif t < T_OUT:
        i = min(N - 1, int((t - T_IN) / STEP)); lt = t - T_IN - i * STEP
        paste_scaled(im, hdr, W / 2, 250, 1.0)
        paste_scaled(im, item_cards[i], W / 2, 990, 0.92 + 0.08 * (1 - out_cubic(prog(lt, 0, 0.18))) * 0.6 + 0.03 * lt / STEP)
        paste_scaled(im, counts[i], W / 2, 1585, 1.0)
        paste_scaled(im, labels[i], W / 2, 1680, out_back(prog(lt, 0, 0.16)))
    else:
        lt = t - T_OUT
        paste_scaled(im, hamper, W / 2, 900, 0.84 * out_back(prog(lt, 0, 0.4)))
        if lt > 0.5:
            paste_scaled(im, name, W / 2, 1450, out_back(prog(lt, 0.5, 0.85)))
            if stick: paste_scaled(im, stick, W - 190, 470, out_back(prog(lt, 0.75, 1.1)), angle=-12)
        if lt > 1.0:
            k = out_cubic(prog(lt, 1.0, 1.4)); paste_scaled(im, ec, W / 2, 1730 + 60 * (1 - k), 1.0, k)
        if lt < 0.6:  # keep the hook line visible as a title over the final shot
            pass
    return im

au = Audio(DUR, seed=11); au.bed(0.3)
for i in range(N): au.pop(T_IN + i * STEP, 0.16); au.click(T_IN + i * STEP, 0.12)
au.bell(T_OUT, 1568, 1.6, 0.1); au.bell(T_OUT + 0.5, 1976, 1.4, 0.06)
encode(frame, DUR, out, au, preview)
