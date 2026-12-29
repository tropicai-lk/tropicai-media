"""Twist reel (29 Dec): real footage with word by word captions, hard cut to the reveal photos, end card.
usage: make_twist.py spec.json out.mp4"""
import json, os, sys, subprocess
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import W, H, FPS, CREAM, GOLD2, MONT, SERIF, F, cover, text_sprite, paste_scaled, prog, out_back, out_cubic
from make_fx import Audio, endcard, encode
from make_carousel import P

spec = json.load(open(sys.argv[1])); out = sys.argv[2]
clip = spec["clip"]; cdur = spec["clip_dur"]
# read clip frames, fit landscape into vertical: blurred fill + sharp centre crop
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", clip, "-t", str(cdur), "-vf", f"fps={FPS},scale=1080:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
pw, ph = 1080, int(round(1080 * spec["clip_h"] / spec["clip_w"] / 2) * 2)
fr = np.frombuffer(raw, np.uint8).reshape(-1, ph, pw, 3)
def clip_frame(i):
    a = Image.fromarray(fr[min(i, len(fr) - 1)])
    big = cover(a, W, H)  # centre crop, fills the frame
    return big.convert("RGBA")
shots = [(s["photo"], s["dur"], s.get("text", "")) for s in spec["shots"]]
photos = [cover(P(p), int(W * 1.12), int(H * 1.12)).convert("RGBA") for p, _, _ in shots]
caps = spec["captions"]  # [[t_in, t_out, text], ...] over the clip
cf = F(MONT, 82, 900); sf = F(SERIF, 86, 700)
cap_sp = [[text_sprite(l, cf, (255, 255, 255), stroke=5) for l in c[2].split("|")] for c in caps]
shot_sp = [[text_sprite(l, sf, CREAM, stroke=5) for l in t.split("|")] if t else None for _, _, t in shots]
starts = []; t0 = cdur
for _, d, _ in shots: starts.append(t0); t0 += d
END = t0; ec = endcard()
def frame(t):
    if t < cdur:
        f = clip_frame(int(t * FPS))
        for (a, b, _), sp in zip(caps, cap_sp):
            if a <= t < b:
                for j, l in enumerate(sp): paste_scaled(f, l, W / 2, H * 0.42 + j * 96, out_back(prog(t, a + 0.05 * j, a + 0.25 + 0.05 * j)))
        return f
    k = max(i for i, s in enumerate(starts) if t >= s); lt = t - starts[k]; d = shots[k][1]
    im = photos[k]; z = 1 + 0.06 * lt / d
    w2, h2 = int(W * 1.12 / z), int(H * 1.12 / z); x0 = (im.width - w2) // 2; y0 = (im.height - h2) // 2
    f = im.crop((x0, y0, x0 + w2, y0 + h2)).resize((W, H), Image.BILINEAR)
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); a = np.clip((np.arange(H) - 900) / 700, 0, 1) * 200
    ga = np.zeros((H, W, 4), np.uint8); ga[..., 3] = a[:, None]; f.alpha_composite(Image.fromarray(ga, "RGBA"))
    if shot_sp[k] is not None:
        for j, sp in enumerate(shot_sp[k]): paste_scaled(f, sp, W / 2, H * 0.60 + j * 104, out_back(prog(lt, 0.05 * j, 0.3 + 0.05 * j)))
    if k == len(shots) - 1:
        e = out_cubic(prog(lt, 0.6, 1.0)); paste_scaled(f, ec, W / 2, 1640 + 40 * (1 - e), 1.0, e)
    return f
au = Audio(END, seed=7)
for a, b, _ in caps: au.pop(a)
au.impact(cdur, 0.6); au.whoosh(cdur - 0.15)
for s in starts[1:]: au.whoosh(s - 0.1, 0.3, 0.08)
import music_lanka
mus = music_lanka.make(END, spec.get('music_seed', 3), spec.get('mood', 'calm'))
au.a[: len(mus)] = au.a[: len(mus)] * 0.25 + mus[: au.n] * 1.0
au.hook_hit = False
prev = [float(x) for x in sys.argv[3:]] or None
encode(frame, END, out, au, prev)
if not prev:
    tmp = out + '.ln.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out, '-c:v', 'copy', '-af', 'loudnorm=I=-24:TP=-4:LRA=11', '-c:a', 'aac', '-b:a', '160k', tmp], check=True)
    os.replace(tmp, out)
