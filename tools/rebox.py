"""Replace the headline box baked into our older reels with a new premium headline (whole video).
usage: rebox.py in.mp4 out.mp4 "LINE|LINE" [accent_line]"""
import sys, os, subprocess
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import SERIF, F
src, out, txt = sys.argv[1:4]; acc = int(sys.argv[4]) if len(sys.argv) > 4 else -1
W, H = 1080, 1920; x0, y0, x1, y1 = 46, 182, 1036, 610
ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
d.rounded_rectangle([x0, y0, x1, y1], 34, fill=(11, 25, 17, 255))
d.rounded_rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], 26, outline=(226, 192, 120, 160), width=2)
lines = txt.split("|"); sz = 96
while True:
    f = F(SERIF, sz, 700)
    if max(d.textlength(l, font=f) for l in lines) < (x1 - x0 - 90) and sz * 1.18 * len(lines) < (y1 - y0 - 70): break
    sz -= 4
lh = sz * 1.18; ty = (y0 + y1) / 2 - lh * len(lines) / 2
for i, l in enumerate(lines):
    w = d.textlength(l, font=f)
    d.text(((W - w) / 2, ty + i * lh), l, font=f, fill=(226, 192, 120) if i == acc else (250, 246, 236))
png = out + ".box.png"; ov.save(png)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", png, "-filter_complex", "[0:v][1:v]overlay=0:0,format=yuv420p[v]",
                "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "copy", out], check=True)
os.remove(png)
