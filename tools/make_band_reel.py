"""Luxury recipe reel from one 4:5 photo: photo centred on a 9:16 dark frame with a slow push in,
serif hook in the top band, recipe lines fading in the bottom band, Tropicai wordmark at the end, a song from the
music library under it.
spec: {"photo": path, "hook": "line|line", "lines": ["step", ...], "music": path to mp3, "dur": 12}
usage: make_band_reel.py spec.json out.mp4"""
import json, os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
W, H, FPS = 1080, 1920, 30
spec = json.load(open(sys.argv[1])); out = sys.argv[2]
DUR = spec.get("dur", 12)
LORA = os.path.join(HERE, "fonts", "Lora.ttf"); MONT = os.path.join(HERE, "fonts", "Montserrat.ttf")
BG = (22, 30, 24); CREAM = (244, 236, 220); GOLD = (201, 164, 92)
ph = Image.open(spec["photo"] if os.path.isabs(spec["photo"]) else os.path.join(ROOT, spec["photo"])).convert("RGB")
PW = W; PH = int(ph.height * W / ph.width); PY = (H - PH) // 2 + 40
big = ph.resize((int(PW * 1.12), int(PH * 1.12)), Image.LANCZOS)

def font(p, s):
    f = ImageFont.truetype(p, s)
    try: f.set_variation_by_axes([700])
    except Exception: pass
    return f

hf = font(LORA, 68); lf = font(LORA, 44); wf = font(MONT, 30)
def centred(d, y, text, f, fill, alpha):
    if alpha <= 0: return
    w = d.textlength(text, font=f); d.text(((W - w) / 2, y), text, font=f, fill=fill + (int(255 * alpha),))

def ease(p): p = max(0, min(1, p)); return p * p * (3 - 2 * p)
lines = spec["lines"]; seg = (DUR - 3.0) / max(1, len(lines))
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", out + ".v.mp4"], stdin=subprocess.PIPE)
for k in range(int(DUR * FPS)):
    t = k / FPS; z = 1.0 + 0.10 * (t / DUR)
    cw, ch = int(big.width / 1.12 / z * 1.12 / 1.12 * 1.12), 0
    # crop window shrinking over time = slow push in
    ww = big.width / (1.12 * z) * 1.0; hh = big.height / (1.12 * z)
    x0 = (big.width - ww) / 2; y0 = (big.height - hh) / 2
    frame = Image.new("RGB", (W, H), BG)
    frame.paste(big.resize((PW, PH), Image.BILINEAR, box=(x0, y0, x0 + ww, y0 + hh)), (0, PY))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    a = ease(t / 0.6)
    for j, l in enumerate(spec["hook"].split("|")):
        centred(d, 150 + j * 86, l, hf, CREAM, a)
    d.line([(W / 2 - 60, 150 + 86 * len(spec["hook"].split("|")) + 20), (W / 2 + 60, 150 + 86 * len(spec["hook"].split("|")) + 20)], fill=GOLD + (int(255 * a),), width=3)
    for j, l in enumerate(lines):
        s0 = 1.2 + j * seg; s1 = s0 + seg
        al = ease((t - s0) / 0.5) * (1 - ease((t - s1 + 0.3) / 0.4)) if j < len(lines) - 1 else ease((t - s0) / 0.5) * (1 - ease((t - (DUR - 1.8)) / 0.4))
        centred(d, PY + PH + 60, l, lf, CREAM, al)
    we = ease((t - (DUR - 1.6)) / 0.6)
    centred(d, PY + PH + 50, "TROPICAI", font(LORA, 64), GOLD, we)
    centred(d, PY + PH + 140, "tropicai.net", wf, CREAM, we)
    frame = Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")
    p.stdin.write(frame.tobytes())
p.stdin.close(); p.wait()
m = spec["music"]
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out + ".v.mp4", "-i", m, "-filter_complex",
                f"[1:a]atrim=0:{DUR},afade=t=in:d=0.6,afade=t=out:st={DUR-1.5}:d=1.5,loudnorm=I=-16:TP=-1.5[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
os.remove(out + ".v.mp4")
