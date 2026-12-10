"""Tropicai Advent: a Christmas door opens each day (12 to 24 Dec) and reveals one product,
then teases tomorrow's door with a clue so people come back.
Usage: python3 tools/make_advent.py spec.json out.mp4 [preview times]
spec: {"day":12,"photo":"photos/fizzy/shot-mango.jpg","cut":true,"name":"Mango ginger bug soda",
       "line":"Naturally fizzy, sweetened with bee honey","price":"Rs 700",
       "next_clue":"Something for the tea lovers"}"""
import os, sys, json, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import W, H, DARK, CREAM, MONT, LOGO, ROOT, F, prog, out_back, out_cubic, in_out, paste_scaled, text_sprite
from make_ice import cutout, star
from make_fx import Snow, garland, shadowed, rounded, encode, Audio, RED, RED2

DUR = 8.0
GOLD = (236, 200, 120)
spec = json.load(open(sys.argv[1])); out = sys.argv[2]
pv = [float(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else None
day = int(spec["day"]); sleeps = 25 - day

# background: deep green with warm bokeh
bg = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(bg)
for y in range(0, H, 6):
    k = y / H; d.rectangle([0, y, W, y + 6], fill=(int(16 - 6 * k), int(62 - 30 * k), int(44 - 20 * k), 255))
r = random.Random(day)
for _ in range(34):
    x, y, s = r.uniform(0, W), r.uniform(150, H), r.uniform(20, 70)
    d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 210, 130, r.randint(8, 24)))
bg = bg.filter(ImageFilter.GaussianBlur(24))

# door
DW, DH = 600, 760; DCX, DCY = W // 2, 900
def make_door():
    im = Image.new("RGBA", (DW, DH), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
    dd.rounded_rectangle([0, 0, DW - 1, DH - 1], 36, fill=(150, 28, 34, 255), outline=GOLD + (255,), width=12)
    for i in range(0, DW, 26):  # subtle wood grain
        dd.line([(i, 20), (i + 8, DH - 20)], fill=(120, 18, 26, 35), width=2)
    dd.rounded_rectangle([50, 50, DW - 50, DH * 0.46], 24, outline=GOLD + (200,), width=6)
    dd.rounded_rectangle([50, DH * 0.52, DW - 50, DH - 50], 24, outline=GOLD + (200,), width=6)
    nf = F(MONT, 260, 900); s = str(day); tw = dd.textlength(s, font=nf)
    dd.text(((DW - tw) / 2 + 6, DH * 0.2 + 10), s, font=nf, fill=(60, 8, 12, 160))
    dd.text(((DW - tw) / 2, DH * 0.2), s, font=nf, fill=GOLD + (255,))
    # little holly wreath knob
    kx, ky = DW - 95, DH * 0.62
    dd.ellipse([kx - 26, ky - 26, kx + 26, ky + 26], fill=GOLD + (255,))
    for a in range(0, 360, 40):
        x, y = kx + 46 * math.cos(math.radians(a)), ky + 46 * math.sin(math.radians(a))
        dd.ellipse([x - 16, y - 9, x + 16, y + 9], fill=(30, 110, 60, 255))
    dd.ellipse([kx - 10, ky - 60, kx + 10, ky - 40], fill=RED2 + (255,))
    return im
door = make_door()
frame_ring = Image.new("RGBA", (DW + 60, DH + 60), (0, 0, 0, 0))
ImageDraw.Draw(frame_ring).rounded_rectangle([0, 0, DW + 59, DH + 59], 48, outline=(90, 60, 30, 255), width=30)
inside = Image.new("RGBA", (DW, DH), (0, 0, 0, 0)); idr = ImageDraw.Draw(inside)
idr.rounded_rectangle([0, 0, DW - 1, DH - 1], 36, fill=(255, 214, 140, 255))
for yy in range(0, DH, 4):
    k = yy / DH; idr.rectangle([8, yy, DW - 9, yy + 4], fill=(255, int(226 - 40 * k), int(160 - 60 * k), 255))
idr.rounded_rectangle([0, 0, DW - 1, DH - 1], 36, outline=(255, 214, 140, 255), width=10)
inside = Image.alpha_composite(inside, Image.new("RGBA", (DW, DH), (0, 0, 0, 0)))
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(glow).ellipse([DCX - 520, DCY - 620, DCX + 520, DCY + 620], fill=(255, 210, 120, 120))
glow = glow.filter(ImageFilter.GaussianBlur(90))

# product
p = os.path.join(ROOT, spec["photo"])
if spec.get("cut", True):
    c = cutout(p, mirror_fix=bool(spec.get('clean_side')), side=spec.get('clean_side')); hh = spec.get("h", 640)
    prod = c.resize((int(c.width * hh / c.height), hh), Image.LANCZOS)
    if prod.width > 820: prod = c.resize((820, int(c.height * 820 / c.width)), Image.LANCZOS)
else:
    ph = Image.open(p).convert("RGBA"); hv = spec.get('h', 660)
    ph = ph.resize((int(ph.width * hv / ph.height), hv), Image.LANCZOS)
    pf = Image.new("RGBA", (ph.width + 28, ph.height + 28), CREAM + (255,)); pf.alpha_composite(ph, (14, 14))
    prod = rounded(pf, 34)
prod = shadowed(prod, 26, (0, 26), 170)

top1 = text_sprite("TROPICAI ADVENT", F(MONT, 46, 800), GOLD, stroke=2)
top2 = text_sprite(f" {sleeps} SLEEPS TO CHRISTMAS " if sleeps > 1 else " 1 SLEEP TO CHRISTMAS ", F(MONT, 66, 900), CREAM, stroke=3)
def name_pill(text):
    f = F(MONT, 54, 800); dm = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w = int(dm.textlength(text, font=f)) + 90
    while w > W - 80: f = F(MONT, f.size - 4, 800); w = int(dm.textlength(text, font=f)) + 90
    im = Image.new("RGBA", (w, 104), (0, 0, 0, 0)); di = ImageDraw.Draw(im)
    di.rounded_rectangle([0, 0, w - 1, 103], 52, fill=CREAM + (250,))
    di.text((45, 20), text, font=f, fill=DARK)
    return im
pill = name_pill(spec["name"])
line = text_sprite(spec["line"], F(MONT, 44, 700), CREAM, stroke=2)
price = None
if spec.get("price"):
    price = Image.new("RGBA", (250, 250), (0, 0, 0, 0)); pd = ImageDraw.Draw(price)
    pts = [(125 + (118 if i % 2 == 0 else 104) * math.cos(math.pi * i / 12), 125 + (118 if i % 2 == 0 else 104) * math.sin(math.pi * i / 12)) for i in range(24)]
    pd.polygon(pts, fill=GOLD + (255,)); pf_ = F(MONT, 54, 900)
    for j, tx in enumerate(spec["price"].split(" ", 1)):
        tw = pd.textlength(tx, font=pf_); pd.text((125 - tw / 2, 70 + j * 60), tx, font=pf_, fill=DARK)
nxt = spec.get("next_clue")
if nxt:
    t_tom = text_sprite(f" TOMORROW: DOOR {day + 1} ", F(MONT, 62, 900), GOLD, stroke=3)
    t_clue = text_sprite(f"Clue: {nxt}", F(MONT, 46, 700), CREAM, stroke=2)
    t_back = text_sprite("Guess it in the comments. Come back to see!", F(MONT, 40, 700), CREAM, stroke=2)
else:
    t_tom = text_sprite("TOMORROW IS CHRISTMAS", F(MONT, 62, 900), GOLD, stroke=3)
    t_clue = text_sprite("Thank you for opening every door with us", F(MONT, 40, 700), CREAM, stroke=2)
    t_back = None
logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((int(logo.width * 120 / logo.height), 120), Image.LANCZOS)
card = Image.new("RGBA", (logo.width + 50, 150), (0, 0, 0, 0)); ImageDraw.Draw(card).rounded_rectangle([0, 0, card.width - 1, 149], 30, fill=CREAM + (240,)); card.alpha_composite(logo, (25, 15))
snow = Snow(150, day)

T_KNOCK, T_OPEN0, T_OPEN1 = 0.6, 1.25, 2.0
def frame(t):
    f = bg.copy(); garland(f, t, -10)
    paste_scaled(f, top1, W / 2, 300, out_back(prog(t, 0.05, 0.4)))
    paste_scaled(f, top2, W / 2, 372, out_back(prog(t, 0.15, 0.5)))
    ok = prog(t, T_OPEN0, T_OPEN1)
    # frame + glowing inside
    f.alpha_composite(frame_ring, (DCX - DW // 2 - 30, DCY - DH // 2 - 30))
    if ok > 0:
        g = glow.copy(); g.putalpha(g.getchannel("A").point(lambda v: int(v * min(1, ok * 1.6)))); f.alpha_composite(g)
        f.alpha_composite(inside, (DCX - DW // 2, DCY - DH // 2))
    # door swing (hinge on the left)
    ang = in_out(ok) * 0.95 * math.pi / 2
    shake = math.sin(t * 50) * 6 * (prog(t, T_KNOCK, T_KNOCK + 0.1) - prog(t, T_KNOCK + 0.35, T_KNOCK + 0.45)) if t < T_OPEN0 else 0
    w = max(2, int(DW * math.cos(ang)))
    if ok < 1:
        dr = door.resize((w, DH), Image.BILINEAR)
        if ok > 0:  # darken as it turns, small perspective lift
            dark = Image.new("RGBA", dr.size, (0, 0, 0, int(140 * ok))); dr = Image.alpha_composite(dr, Image.composite(dark, Image.new("RGBA", dr.size, (0, 0, 0, 0)), dr.getchannel("A")))
        f.alpha_composite(dr, (DCX - DW // 2 + int(shake), DCY - DH // 2))
    else:
        f.alpha_composite(Image.new("RGBA", (int(DW * 0.08), DH), (110, 20, 26, 255)), (DCX - DW // 2 - int(DW * 0.06), DCY - DH // 2))
    # product pops out
    pk = prog(t, 1.7, 2.35)
    if pk > 0:
        bob = math.sin(t * 2.2) * 6
        paste_scaled(f, prod, DCX, DCY - 10 + bob + 40 * (1 - out_cubic(pk)), 0.55 + 0.45 * out_back(pk), min(1, pk * 3))
        sd = ImageDraw.Draw(f)
        for i in range(10):
            a = max(0, math.sin(t * 3 + i * 1.7)) * 240 * prog(t, 2.0, 2.4)
            if a > 20: star(sd, DCX + 380 * math.cos(i * 0.63), DCY + 430 * math.sin(i * 1.1), 16 + 6 * math.sin(t * 5 + i), a)
    if price is not None: paste_scaled(f, price, DCX + 330, DCY - 300, out_back(prog(t, 2.7, 3.05)), angle=-10)
    paste_scaled(f, pill, W / 2, 1350, out_back(prog(t, 2.4, 2.8)))
    paste_scaled(f, line, W / 2, 1440, out_back(prog(t, 2.6, 3.0)))
    # tomorrow's tease
    paste_scaled(f, t_tom, W / 2, 1540, out_back(prog(t, 4.3, 4.7)))
    paste_scaled(f, t_clue, W / 2, 1610, out_back(prog(t, 4.6, 5.0)))
    if t_back is not None: paste_scaled(f, t_back, W / 2, 1668, out_cubic(prog(t, 5.0, 5.4)))
    paste_scaled(f, card, W / 2, 1770, out_cubic(prog(t, 5.6, 6.0)) * 0.9)
    snow.draw(f, t, 0.9)
    return f

au = Audio(DUR); au.bed(0.2)
for k in (0.0, 0.18, 0.36): au.thud(T_KNOCK + k, 0.35)
au.noise(T_OPEN0, 0.6, 0.12, 6); au.bell(1.9, 1568, 1.4, 0.14); au.bell(2.05, 2093, 1.2, 0.1)
au.bell(4.3, 1319, 1.0, 0.09); au.bell(4.45, 1568, 1.0, 0.09)
encode(frame, DUR, out, au, pv)
