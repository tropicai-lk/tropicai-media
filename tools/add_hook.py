"""Burn a bold text hook onto the first seconds of a video (visible from frame 0).
usage: add_hook.py in.mp4 out.mp4 "LINE ONE|LINE TWO" [accent_line_index] [seconds]"""
import sys, os, subprocess
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import MONT, F, text_sprite
src, out, txt = sys.argv[1:4]
acc = int(sys.argv[4]) if len(sys.argv) > 4 else -1
secs = float(sys.argv[5]) if len(sys.argv) > 5 else 3.5
w, h = map(int, subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", src]).decode().strip().split(","))
lines = txt.split("|"); sz = int(w * 0.085)
f = F(MONT, sz, 900)
sp = [text_sprite(l, f, (242, 176, 52) if i == acc else (255, 255, 255), stroke=4) for i, l in enumerate(lines)]
while max(s.width for s in sp) > w * 0.94:
    sz -= 4; f = F(MONT, sz, 900); sp = [text_sprite(l, f, (242, 176, 52) if i == acc else (255, 255, 255), stroke=4) for i, l in enumerate(lines)]
lh = int(sz * 1.15); ov = Image.new("RGBA", (w, h), (0, 0, 0, 0)); y0 = int(h * 0.19)
for i, s in enumerate(sp): ov.alpha_composite(s, ((w - s.width) // 2, y0 + i * lh - 24))
png = out + ".hook.png"; ov.save(png)
fo = secs - 0.4
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-loop", "1", "-i", png, "-filter_complex",
    f"[1:v]format=rgba,fade=t=out:st={fo}:d=0.4:alpha=1,trim=duration={secs}[o];[0:v][o]overlay=0:0:eof_action=pass,format=yuv420p[v]",
    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "copy", out], check=True)
os.remove(png)
