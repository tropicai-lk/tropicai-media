"""Teaching carousel (new framework, 13 Dec): hook slide, story slides, a diagram (steps), practical slides, one simple ask.
1080 x 1350 slides (the size the Instagram API accepts) with every word inside the central 3:4 zone (x 34 to 1046),
left aligned, a progress bar and a page count on every slide. Also writes a slideshow mp4 for TikTok.
usage: make_carousel.py spec.json outdir"""
import json, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import DARK, CREAM, GOLD2, MONT, SERIF, ROOT, F, cover

W, H = 1080, 1350; X0 = 90; TW = 900
GREEN = (16, 40, 27); INK = (24, 30, 26); MUTED = (92, 98, 90)
LOGO = Image.open(os.path.join(ROOT, "photos", "logo-mark.png")).convert("RGBA") if os.path.exists(os.path.join(ROOT, "photos", "logo-mark.png")) else None

def P(p):
    for base in (ROOT, "/home/claude/tropicai-lk/tropicai-website/public"):
        q = p if os.path.isabs(p) else os.path.join(base, p)
        if os.path.exists(q): return Image.open(q).convert("RGB")
    raise FileNotFoundError(p)

def wrap(d, text, font, width):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=font) <= width or not cur: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
    return lines

def block(d, x, y, text, font, fill, width=TW, lh=1.3):
    for ln in wrap(d, text, font, width):
        d.text((x, y), ln, font=font, fill=fill); y += int(font.size * lh)
    return y

def block_h(d, text, font, width=TW, lh=1.3): return len(wrap(d, text, font, width)) * int(font.size * lh)

def rounded_photo(im, w, h, r=36):
    c = cover(im, w, h).convert("RGBA"); m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255); c.putalpha(m); return c

def chrome(im, i, n, dark):
    d = ImageDraw.Draw(im); fg = CREAM if dark else INK
    seg = (TW - 8 * (n - 1)) / n
    for k in range(n):
        x = X0 + k * (seg + 8)
        d.rounded_rectangle([x, 1262, x + seg, 1268], 3, fill=GOLD2 if k <= i else ((255, 255, 255, 70) if dark else (0, 0, 0, 40)))
    f = F(MONT, 28, 700); t = f"{i + 1} / {n}"
    d.text((W - X0 - d.textlength(t, font=f), 72), t, font=f, fill=GOLD2 if dark else MUTED)
    wf = F(MONT, 28, 800); d.text((X0, 72), "TROPICAI", font=wf, fill=GOLD2 if dark else (120, 92, 40))
    if i == 0:
        tf = F(MONT, 26, 800); tag = "SAVE FOR LATER"
        tw_ = d.textlength(tag, font=tf)
        d.rounded_rectangle([X0, 1192, X0 + tw_ + 40, 1240], 24, outline=GOLD2 if dark else INK, width=2)
        d.text((X0 + 20, 1203), tag, font=tf, fill=GOLD2 if dark else INK)
    if i < n - 1:
        sf = F(MONT, 30, 700); s = "Swipe  →"
        d.text((W - X0 - d.textlength(s, font=sf), 1200), s, font=sf, fill=fg)

def s_hook(sl):
    im = cover(P(sl["photo"]), W, H).convert("RGBA")
    g = np.zeros((H, W, 4), np.uint8); a = np.clip((np.arange(H) - 300) / 560, 0, 1) ** 1.1 * 245
    g[..., :3] = (8, 20, 13); g[..., 3] = a[:, None]; top = np.clip((240 - np.arange(H)) / 240, 0, 1) * 150
    g[..., 3] = np.maximum(g[..., 3], top[:, None].astype(np.uint8))
    im.alpha_composite(Image.fromarray(g, "RGBA")); d = ImageDraw.Draw(im)
    tf = F(SERIF, sl.get("size", 92), 700); kf = F(MONT, 32, 800); bf = F(MONT, 40, 500)
    hgt = 60 + block_h(d, sl["title"], tf, lh=1.12) + (30 + block_h(d, sl.get("sub", ""), bf) if sl.get("sub") else 0)
    y = 1170 - hgt
    d.text((X0, y), sl.get("kicker", "").upper(), font=kf, fill=GOLD2); y += 60
    y = block(d, X0, y, sl["title"], tf, CREAM, lh=1.12)
    if sl.get("sub"): block(d, X0, y + 30, sl["sub"], bf, (235, 228, 214))
    return im, True

def s_story(sl):
    im = Image.new("RGBA", (W, H), GREEN + (255,)); d = ImageDraw.Draw(im)
    ph = rounded_photo(P(sl["photo"]), TW, sl.get("photo_h", 600)); im.alpha_composite(ph, (X0, 150))
    y = 150 + ph.height + 60
    y = block(d, X0, y, sl["title"], F(SERIF, 66, 700), GOLD2, lh=1.12) + 22
    block(d, X0, y, sl["body"], F(MONT, 40, 500), CREAM, lh=1.38)
    return im, True

def s_steps(sl):
    im = Image.new("RGBA", (W, H), CREAM + (255,)); d = ImageDraw.Draw(im)
    y = block(d, X0, 170, sl["title"], F(SERIF, 72, 700), INK, lh=1.1) + 50
    nf = F(MONT, 36, 800); bf = F(MONT, 40, 500); pts = []
    for k, st in enumerate(sl["steps"]):
        h = max(70, block_h(d, st, bf, TW - 110, 1.32)); pts.append((y, h)); y += h + 46
    for k in range(len(pts) - 1):
        d.line([(X0 + 34, pts[k][0] + 34), (X0 + 34, pts[k + 1][0] + 34)], fill=(201, 164, 92), width=4)
    for k, (yy, h) in enumerate(pts):
        d.ellipse([X0, yy, X0 + 68, yy + 68], fill=GREEN); t = str(k + sl.get('start', 1))
        d.text((X0 + 34 - d.textlength(t, font=nf) / 2, yy + 12), t, font=nf, fill=GOLD2)
        block(d, X0 + 110, yy + 8, sl["steps"][k], bf, INK, TW - 110, 1.32)
    yb = pts[-1][0] + pts[-1][1] + 50
    if sl.get("photo") and 1170 - yb > 220:
        im.alpha_composite(rounded_photo(P(sl["photo"]), TW, 1170 - yb, 30), (X0, yb))
    elif sl.get("note"): block(d, X0, 1110, sl["note"], F(MONT, 30, 500), MUTED)
    return im, False

def s_grid(sl):
    im = Image.new("RGBA", (W, H), GREEN + (255,)); d = ImageDraw.Draw(im)
    y = block(d, X0, 160, sl["title"], F(SERIF, 66, 700), GOLD2, lh=1.1) + 40
    it = sl["items"]; n = len(it); cols = 2; gap = 24; cw = (TW - gap) // 2
    rows = (n + 1) // 2; ch = min(cw, (1170 - y - gap * (rows - 1)) // rows)
    lf = F(MONT, 32, 700)
    for k, (lab, ph) in enumerate(it):
        x = X0 + (k % cols) * (cw + gap); yy = y + (k // cols) * (ch + gap)
        im.alpha_composite(rounded_photo(P(ph), cw, ch, 28), (x, yy))
        tw_ = d.textlength(lab, font=lf); d.rounded_rectangle([x + 16, yy + ch - 70, x + 16 + tw_ + 40, yy + ch - 16], 27, fill=(11, 25, 17, 235))
        d.text((x + 36, yy + ch - 63), lab, font=lf, fill=CREAM)
    return im, True

def s_tip(sl):
    im = Image.new("RGBA", (W, H), GREEN + (255,)); d = ImageDraw.Draw(im)
    tf = F(SERIF, sl.get("size", 84), 700); bf = F(MONT, 40, 500)
    hgt = block_h(d, sl["title"], tf, lh=1.12) + 40 + block_h(d, sl.get("body", ""), bf, lh=1.38)
    y = (H - hgt) // 2 - 30
    d.rectangle([X0, y - 50, X0 + 90, y - 44], fill=GOLD2)
    y = block(d, X0, y, sl["title"], tf, CREAM, lh=1.12) + 40
    block(d, X0, y, sl.get("body", ""), bf, (225, 220, 205), lh=1.38)
    return im, True

def s_cta(sl):
    im = Image.new("RGBA", (W, H), CREAM + (255,)); d = ImageDraw.Draw(im)
    ph = rounded_photo(P(sl["photo"]), TW, 520); im.alpha_composite(ph, (X0, 150))
    y = 150 + 520 + 56
    y = block(d, X0, y, sl["question"], F(SERIF, 64, 700), INK, lh=1.12) + 18
    y = block(d, X0, y, sl.get("body", "Tell us in the comments."), F(MONT, 38, 500), MUTED) + 26
    if sl.get("price"): y = block(d, X0, y, sl["price"], F(MONT, 38, 700), (120, 92, 40)) + 10
    d.text((X0, y + 6), "tropicai.net", font=F(MONT, 44, 800), fill=GREEN)
    if sl.get("keyword"):
        kf = F(MONT, 34, 800); t = f"Comment {sl['keyword']}"
        d.rounded_rectangle([X0, 1110, X0 + d.textlength(t, font=kf) + 48, 1170], 30, fill=GREEN)
        d.text((X0 + 24, 1121), t, font=kf, fill=CREAM)
        sf2 = F(MONT, 28, 600); d.text((X0 + d.textlength(t, font=kf) + 72, 1126), sl.get("keyword_note", "and we'll reply with it"), font=sf2, fill=MUTED)
    else:
        d.text((X0, 1126), "Save this post for later.", font=F(MONT, 30, 700), fill=MUTED)
    return im, False

def s_compare(sl):
    """Side by side (15 Dec): a dark two column panel, ordinary on the left, real on the right, then why it matters."""
    im = Image.new("RGBA", (W, H), CREAM + (255,)); d = ImageDraw.Draw(im)
    y = block(d, X0, 160, sl.get("title", ""), F(SERIF, 60, 700), INK, lh=1.1) + 40 if sl.get("title") else 170
    cw = (TW - 4) // 2; hf = F(SERIF, 40, 700); bf = F(MONT, 36, 600)
    lh_ = max(block_h(d, sl["left"], bf, cw - 56, 1.3), block_h(d, sl["right"], bf, cw - 56, 1.3))
    ph = 40 + 56 + 30 + lh_ + 40
    d.rounded_rectangle([X0, y, X0 + TW, y + ph], 22, fill=(30, 24, 20))
    d.line([(X0 + cw + 2, y + 30), (X0 + cw + 2, y + ph - 30)], fill=(90, 80, 66), width=2)
    for k, (lab, txt, col) in enumerate(((sl.get("left_label", "ORDINARY"), sl["left"], (205, 196, 180)), (sl.get("right_label", "TROPICAI"), sl["right"], CREAM))):
        x = X0 + 28 + k * (cw + 4)
        d.text((x, y + 40), lab.upper(), font=hf, fill=(150, 140, 125) if k == 0 else GOLD2)
        block(d, x, y + 40 + 56 + 30, txt, bf, col, cw - 56, 1.3)
    y += ph + 54
    if sl.get("why_bold"): y = block(d, X0, y, sl["why_bold"], F(MONT, 40, 800), INK, lh=1.3) + 18
    if sl.get("why"): block(d, X0, y, sl["why"], F(MONT, 38, 500), MUTED, lh=1.38)
    return im, False

def s_ingredients(sl):
    """Recipe card ingredients (29 Dec): title, serves line, two column list of amount + ingredient."""
    im = Image.new("RGBA", (W, H), CREAM + (255,)); d = ImageDraw.Draw(im)
    y = block(d, X0, 170, sl.get("title", "You'll need"), F(SERIF, 72, 700), INK, lh=1.1) + 14
    if sl.get("serves"): y = block(d, X0, y, sl["serves"], F(MONT, 32, 600), MUTED) + 30
    else: y += 30
    af = F(MONT, 36, 800); nf = F(MONT, 36, 500)
    for amt, name in sl["items"]:
        d.line([(X0, y - 18), (X0 + TW, y - 18)], fill=(220, 210, 190), width=2)
        d.text((X0, y), amt, font=af, fill=(120, 92, 40))
        yy = block(d, X0 + 330, y, name, nf, INK, TW - 330, 1.3)
        y = max(y + 60, yy) + 26
    if sl.get("note"): block(d, X0, max(y + 10, 1080), sl["note"], F(MONT, 30, 600), MUTED)
    return im, False

KIND = {"ingredients": s_ingredients, "compare": s_compare, "hook": s_hook, "story": s_story, "steps": s_steps, "grid": s_grid, "tip": s_tip, "cta": s_cta}

def main():
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    n = len(spec["slides"]); files = []
    for i, sl in enumerate(spec["slides"]):
        im, dark = KIND[sl["type"]](sl); chrome(im, i, n, dark)
        p = os.path.join(out, f"slide-{i + 1:02d}.jpg"); im.convert("RGB").save(p, quality=90); files.append(p)
    # TikTok slideshow: slow push on each slide over a cream pad, short crossfades, soft bed
    sec = spec.get("sec", 3.2); parts = []
    for k, p in enumerate(files):
        o = os.path.join(out, f"_s{k}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(sec), "-i", p, "-vf",
                        f"scale=1080:-2,zoompan=z='1+0.035*on/{int(sec * 30)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1350:fps=30,"
                        f"pad=1080:1920:0:285:color=0x10281B,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", o], check=True)
        parts.append(o)
    inputs = sum([["-i", q] for q in parts], []); fc = ""; last = "[0:v]"; off = 0.0
    for k in range(1, len(parts)):
        off += sec - 0.35; lab = f"[x{k}]"
        fc += f"{last}[{k}:v]xfade=transition=slideleft:duration=0.35:offset={off:.2f}{lab};"; last = lab
    vid = os.path.join(out, "_v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc.rstrip(";"), "-map", last, "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", vid], check=True)
    from make_fx import Audio
    dur = sec * n - 0.35 * (n - 1); au = Audio(dur, seed=3); au.hook_hit = False; au.bed(0.2)
    for k in range(1, n): au.whoosh(k * (sec - 0.35), 0.3, 0.05)
    wav = os.path.join(out, "_a.wav"); au.save(wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                    "-shortest", os.path.join(out, "slideshow.mp4")], check=True)
    for q in parts + [vid, wav]: os.remove(q)
    print("\n".join(files))

if __name__ == "__main__":
    main()
