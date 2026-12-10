"""Out of stock story for kithul treacle and kithul jaggery: Christmas look, SOLD OUT stamp,
an 'elves at work' loading bar, back soon message. Usage: python3 tools/make_oos_story.py out.mp4 [preview times]"""
import os, sys, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import W, H, FPS, DARK, CREAM, GOLD2, MONT, LOGO, ROOT, F, prog, out_back, out_cubic, paste_scaled, text_sprite
from make_ice import cutout, star
from make_fx import Snow, garland, shadowed, encode, Audio, RED, RED2

DUR = 9.0
GOLD = (236, 200, 120)
out = sys.argv[1]; pv = [float(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else None

bg = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(bg)
for y in range(0, H, 6):
    k = y / H; d.rectangle([0, y, W, y + 6], fill=(int(16 - 6 * k), int(62 - 30 * k), int(44 - 20 * k), 255))
r = random.Random(3)
for _ in range(30):
    x, y, s = r.uniform(0, W), r.uniform(200, H), r.uniform(20, 60)
    d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 210, 130, r.randint(8, 22)))
bg = bg.filter(ImageFilter.GaussianBlur(24))

def prod(name, h):
    c = cutout(os.path.join(ROOT, "photos", name))
    return shadowed(c.resize((int(c.width * h / c.height), h), Image.LANCZOS), 22, (0, 24), 160)
treacle, jaggery = prod("kithul-treacle.jpg", 560), prod("kithul-jaggery.jpg", 540)

t1 = text_sprite("SOLD OUT FOR NOW", F(MONT, 82, 900), GOLD, stroke=3)
t2 = text_sprite("Kithul treacle & kithul jaggery", F(MONT, 52, 700), CREAM, stroke=2)
l1 = text_sprite("Santa's elves are in Lakshapana", F(MONT, 50, 700), CREAM, stroke=2)
l2 = text_sprite("making a fresh batch", F(MONT, 50, 700), CREAM, stroke=2)
l3 = text_sprite("Back soon. We'll let you know!", F(MONT, 58, 800), GOLD, stroke=2)
l4 = text_sprite("DM us to get on the list", F(MONT, 44, 700), CREAM, stroke=2)
bar_lbl = text_sprite("ELVES AT WORK", F(MONT, 40, 800), CREAM, stroke=2)

stamp = Image.new("RGBA", (860, 250), (0, 0, 0, 0)); sd = ImageDraw.Draw(stamp)
sd.rounded_rectangle([6, 6, 853, 243], 30, outline=RED2 + (255,), width=16)
sf = F(MONT, 150, 900); tw = sd.textlength("SOLD OUT", font=sf); sd.text(((860 - tw) / 2, 30), "SOLD OUT", font=sf, fill=RED2 + (255,))
rr = random.Random(9); sa = np.array(stamp)
for _ in range(1400):  # worn ink look
    x, y = rr.randrange(860), rr.randrange(250); sa[max(0, y - 2):y + 2, max(0, x - 2):x + 2, 3] = 0
stamp = Image.fromarray(sa)

logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((int(logo.width * 150 / logo.height), 150), Image.LANCZOS)
card = Image.new("RGBA", (logo.width + 60, 190), (0, 0, 0, 0)); ImageDraw.Draw(card).rounded_rectangle([0, 0, card.width - 1, 189], 36, fill=CREAM + (240,)); card.alpha_composite(logo, (30, 20))
snow = Snow(170, 5)

def frame(t):
    f = bg.copy(); garland(f, t, -10)
    paste_scaled(f, t1, W / 2, 330, out_back(prog(t, 0.1, 0.45)))
    paste_scaled(f, t2, W / 2, 440, out_back(prog(t, 0.25, 0.6)))
    sway = math.sin(t * 2) * 3
    paste_scaled(f, treacle, W / 2 - 230, 800, out_back(prog(t, 0.3, 0.8)), angle=-6 + sway)
    paste_scaled(f, jaggery, W / 2 + 230, 810, out_back(prog(t, 0.45, 0.95)), angle=6 - sway)
    if t >= 1.4:  # stamp slams on
        k = prog(t, 1.4, 1.62); sc = 1.9 - 0.9 * out_cubic(k)
        paste_scaled(f, stamp, W / 2, 820, sc, min(1, k * 2), angle=-12)
    sdraw = ImageDraw.Draw(f)
    for i in range(9):
        a = max(0, math.sin(t * 3 + i * 1.9)) * 230 * prog(t, 2.0, 2.5)
        if a > 20: star(sdraw, W / 2 + 430 * math.cos(i * 0.7), 800 + 300 * math.sin(i * 1.3), 16 + 6 * math.sin(t * 5 + i), a)
    paste_scaled(f, l1, W / 2, 1200, out_back(prog(t, 2.4, 2.75)))
    paste_scaled(f, l2, W / 2, 1262, out_back(prog(t, 2.55, 2.9)))
    # candy cane loading bar
    if t >= 3.0:
        bk = out_cubic(prog(t, 3.0, 3.3)); bx, by, bw, bh = 140, 1400, W - 280, 64
        bar = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(bar)
        bd.rounded_rectangle([bx, by, bx + bw, by + bh], 32, fill=(255, 255, 255, int(60 * bk)), outline=(255, 255, 255, int(200 * bk)), width=4)
        fill = (0.08 + 0.77 * out_cubic(prog(t, 3.2, 6.2)) + 0.02 * math.sin(t * 6) * prog(t, 6.2, 6.6)) * bw
        stripes = Image.new("RGBA", (W, bh), (255, 255, 255, 255)); st = ImageDraw.Draw(stripes); off = int(t * 120) % 80
        for x in range(-80, W, 80): st.polygon([(x + off, 0), (x + off + 40, 0), (x + off + 40 - bh, bh), (x + off - bh, bh)], fill=RED2 + (255,))
        m = Image.new("L", (W, bh), 0); ImageDraw.Draw(m).rounded_rectangle([bx + 6, 6, bx + 6 + max(40, fill - 12), bh - 7], 26, fill=int(255 * bk))
        bar.paste(stripes, (0, by), m); f.alpha_composite(bar)
        paste_scaled(f, bar_lbl, W / 2, by + bh + 40, bk)
    paste_scaled(f, l3, W / 2, 1600, out_back(prog(t, 4.2, 4.6)))
    paste_scaled(f, l4, W / 2, 1668, out_back(prog(t, 4.5, 4.9)))
    paste_scaled(f, card, W / 2, 1782, out_cubic(prog(t, 5.0, 5.4)))
    snow.draw(f, t, 0.9)
    return f

au = Audio(DUR); au.bed(0.2); au.thud(1.45, 0.5); au.noise(1.45, 0.3, 0.2, 14)
for t in (0.1, 2.4, 4.2): au.bell(t, 1568, 1.2, 0.1)
for t in np.arange(3.2, 6.2, 0.25): au.click(t, 0.08)
encode(frame, DUR, out, au, pv)
