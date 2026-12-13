"""Photo story reel for a hamper: slow push in on the real photo, bold hook, serif story lines,
item list in a premium panel, name pill and end card.
usage: make_gift_story.py photo out.mp4 spec.json [preview times]"""
import json, math, os, sys
import cv2, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import W, H, FPS, DARK, CREAM, GOLD2, MONT, SERIF, F, prog, out_cubic, out_back, paste_scaled, layout_hook, pill, text_sprite
from make_fx import Audio, encode, endcard

photo, out, specp = sys.argv[1:4]
spec = json.load(open(specp)); DUR = spec.get("dur", 12.0)
preview = [float(x) for x in sys.argv[4:]] or None

src = cv2.cvtColor(cv2.imread(photo), cv2.COLOR_BGR2RGB)
s = max(W / src.shape[1], H / src.shape[0]); base = cv2.resize(src, (int(src.shape[1] * s) + 2, int(src.shape[0] * s) + 2), interpolation=cv2.INTER_LANCZOS4)
bh, bw = base.shape[:2]

# soft dark gradients top and bottom so text always reads
g = np.ones((H, 1), np.float32)
for y in range(H):
    top = max(0.0, 1 - y / 900) * 0.72; bot = max(0.0, (y - 1150) / 770) * 0.78
    g[y] = 1 - max(top, bot)
grad = np.repeat(g[:, :, None], 3, axis=2)

words, _ = layout_hook(spec["hook"], size=100, top=250)
SF = F(SERIF, 84, 600)
NS = len(spec["story"]); SY0 = 300; SH = 90 + 110 * NS
story = [(text_sprite(l, SF, GOLD2 if i == NS - 1 else CREAM, shadow=False), SY0 + 70 + 55 + i * 110) for i, l in enumerate(spec["story"])]
spanel = Image.new("RGBA", (980, SH), (0, 0, 0, 0)); d0 = ImageDraw.Draw(spanel)
d0.rounded_rectangle([0, 0, 979, SH - 1], 40, fill=(11, 25, 17, 232))
d0.rounded_rectangle([14, 14, 965, SH - 15], 30, outline=(226, 192, 120, 170), width=2)

# item panel
items = spec["items"]; pw, ph = 860, 110 + 92 * len(items)
panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); d = ImageDraw.Draw(panel)
d.rounded_rectangle([0, 0, pw - 1, ph - 1], 40, fill=(11, 25, 17, 232))
d.rounded_rectangle([14, 14, pw - 15, ph - 15], 30, outline=(226, 192, 120, 170), width=2)
tf = F(MONT, 34, 700); tt = spec.get("panel_title", "INSIDE THE BOX"); d.text(((pw - d.textlength(tt, font=tf)) / 2, 34), tt, font=tf, fill=GOLD2)
IF = F(SERIF, 58, 500)
item_sprites = [text_sprite(it, IF, CREAM, shadow=False) for it in items]
name = pill(spec["product"].upper(), F(MONT, 46, 800), DARK + (255,), CREAM)
ec = endcard()
PY = 1290  # panel top

def frame(t):
    z = 1.0 + 0.10 * (t / DUR)
    M = np.float32([[z, 0, -(bw * z - W) / 2], [0, z, -(bh * z - H) / 2 - 40 * t / DUR]])
    f = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    dim = 1.0 - 0.25 * prog(t, 9.2, 9.8)
    f = (f.astype(np.float32) * grad * dim).astype(np.uint8)
    im = Image.fromarray(f).convert("RGBA")
    ha = 1 - prog(t, 2.9, 3.3)
    if ha > 0:
        for i, (sp, x, y) in enumerate(words): paste_scaled(im, sp, x, y, out_back(prog(t, 0.04 * i, 0.04 * i + 0.3)), ha)
    sa = 1 - prog(t, 9.0, 9.4)
    spa = out_cubic(prog(t, 3.0, 3.4)) * sa
    if spa > 0: paste_scaled(im, spanel, W / 2, SY0 + SH / 2, 0.96 + 0.04 * spa, spa)
    for i, (sp, y) in enumerate(story):
        a = out_cubic(prog(t, 3.3 + 0.7 * i, 3.9 + 0.7 * i)) * sa
        if a > 0: paste_scaled(im, sp, W / 2, y + 30 * (1 - a), 1.0, a)
    pa = out_cubic(prog(t, 5.6, 6.0)) * (1 - prog(t, 9.0, 9.4))
    if pa > 0:
        p = panel.copy(); dd = ImageDraw.Draw(p)
        for i, sp in enumerate(item_sprites):
            k = out_cubic(prog(t, 6.0 + 0.45 * i, 6.4 + 0.45 * i))
            if k > 0:
                q = sp.copy(); q.putalpha(q.getchannel("A").point(lambda v: int(v * k)))
                p.alpha_composite(q, ((pw - sp.width) // 2, int(92 + 92 * i + 20 * (1 - k))))
        paste_scaled(im, p, W / 2, PY + ph / 2, 0.96 + 0.04 * pa, pa)
    if t >= 9.3:
        k = out_cubic(prog(t, 9.3, 9.7))
        paste_scaled(im, name, W / 2, 1420, out_back(prog(t, 9.3, 9.65)), 1.0)
        paste_scaled(im, ec, W / 2, 1700 + 60 * (1 - k), 1.0, k)
    return im

au = Audio(DUR, seed=7); au.bed(0.3, melody=[(0, 659), (0.5, 784), (1.0, 988), (1.5, 880), (2.2, 784), (2.7, 659), (3.2, 587)])
for i in range(len(spec["story"])): au.bell(3.3 + 0.7 * i, 1319, 1.0, 0.05)
for i in range(len(items)): au.pop(6.0 + 0.45 * i, 0.12)
au.bell(9.3, 1568, 1.6, 0.09)
encode(frame, DUR, out, au, preview)
