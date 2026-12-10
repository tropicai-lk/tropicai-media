"""Replace the made up label on the gift in the Gemini Achchi video with a Tropicai label,
tracked frame by frame, then add a short end shot of the real beli mal pouch and the logo card.
Usage: python3 tools/relabel.py in.mp4 out.mp4 [preview frame numbers]"""
import os, sys, subprocess, math, json
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import ROOT, MONT, LOGO, cover, out_cubic, prog
from make_fx import endcard, Audio

LORA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Lora.ttf")
SRC, OUT = sys.argv[1], sys.argv[2]
PREVIEW = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else None
SHOT = (96, 147)          # the close shot where the label can be read
SEED = (520.0, 895.0)     # where the label starts in frame 96

def make_card():
    W0, H0 = 640, 400
    c = Image.new("RGB", (W0, H0), (252, 250, 244)); d = ImageDraw.Draw(c)
    d.rounded_rectangle([14, 14, W0 - 15, H0 - 15], 30, outline=(40, 40, 36), width=5)
    d.ellipse([60, 30, W0 - 60, H0 - 30], outline=(200, 190, 170), width=3)
    lg = Image.open(LOGO).convert("RGBA"); lh = 190; lg = lg.resize((int(lg.width * lh / lg.height), lh), Image.LANCZOS)
    c.paste(lg, ((W0 - lg.width) // 2, 52), lg)
    f = ImageFont.truetype(LORA, 64); f.set_variation_by_axes([700]) if hasattr(f, "set_variation_by_axes") else None
    t = "BAEL FLOWER"; tw = d.textlength(t, font=f); d.text(((W0 - tw) / 2, 262), t, font=f, fill=(30, 30, 28))
    return np.array(c)[:, :, ::-1]

def detect(frames):
    out = {}; prev = np.array(SEED)
    for i in range(*SHOT):
        hsv = cv2.cvtColor(frames[i], cv2.COLOR_BGR2HSV)
        m = ((hsv[..., 2] > 178) & (hsv[..., 1] < 105) & (hsv[..., 0] < 30)).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        n, lab, st, cen = cv2.connectedComponentsWithStats(m)
        best = None
        for k in range(1, n):
            if not 1500 < st[k, 4] < 40000: continue
            dist = np.hypot(*(cen[k] - prev))
            if dist > 90: continue
            sc = st[k, 4] - 60 * dist
            if best is None or sc > best[0]: best = (sc, k)
        if best is None: continue
        k = best[1]; prev = cen[k]
        cnt, _ = cv2.findContours((lab == k).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnt = max(cnt, key=cv2.contourArea)
        pts = cv2.boxPoints(cv2.minAreaRect(cnt))
        paper = frames[i][lab == k].reshape(-1, 3).astype(np.float32)
        out[i] = (pts, np.percentile(paper, 70, axis=0))
    return out

def params(det):
    """Centre, width axis angle, width and height for each frame, with the width axis kept continuous."""
    res = {}; prev_th = None
    for i in sorted(det):
        p, col = det[i]; c = p.mean(0)
        e1, e2 = p[1] - p[0], p[2] - p[1]
        cands = []
        for e, o in ((e1, e2), (e2, e1)):
            th = math.atan2(e[1], e[0])
            if th > math.pi / 2: th -= math.pi
            if th <= -math.pi / 2: th += math.pi
            cands.append((th, np.linalg.norm(e), np.linalg.norm(o)))
        ok = [c_ for c_ in cands if abs(c_[0]) <= math.radians(62)] or cands
        if prev_th is None:
            th, w, h = max(ok, key=lambda x: x[0])
        else:
            th, w, h = min(ok, key=lambda x: abs(x[0] - prev_th))
        prev_th = th; res[i] = [c[0], c[1], th, w, h, *col]
    keys = sorted(res); arr = np.array([res[k] for k in keys])
    sm = arr.copy()
    for j in range(arr.shape[1]):
        sm[:, j] = np.convolve(np.pad(arr[:, j], 2, mode="edge"), np.ones(5) / 5, mode="valid")
    return {k: sm[n] for n, k in enumerate(keys)}

def composite(frame, prm, card):
    cx, cy, th, w, h, b, g, r = prm
    w, h = w * 1.05 + 4, h * 1.07 + 4
    ux, uy = math.cos(th), math.sin(th); vx, vy = -uy, ux
    hw, hh = w / 2, h / 2
    dst = np.float32([[cx - ux * hw - vx * hh, cy - uy * hw - vy * hh], [cx + ux * hw - vx * hh, cy + uy * hw - vy * hh],
                      [cx + ux * hw + vx * hh, cy + uy * hw + vy * hh], [cx - ux * hw + vx * hh, cy - uy * hw + vy * hh]])
    ch, cw = card.shape[:2]
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]]), dst)
    H, W = frame.shape[:2]
    tint = np.array([b, g, r], np.float32) / 252.0 * 0.9
    cd = np.clip(card.astype(np.float32) * tint[None, None, :], 0, 255).astype(np.uint8)
    warped = cv2.warpPerspective(cd, M, (W, H), flags=cv2.INTER_AREA)
    mask = cv2.warpPerspective(np.full((ch, cw), 255, np.uint8), M, (W, H))
    mask = cv2.GaussianBlur(mask, (5, 5), 0).astype(np.float32)[..., None] / 255
    warped = cv2.GaussianBlur(warped, (3, 3), 0)
    noise = np.random.default_rng(int(cx * 7)).normal(0, 3, warped.shape)
    warped = np.clip(warped.astype(np.float32) + noise, 0, 255)
    return (frame.astype(np.float32) * (1 - mask) + warped * mask).astype(np.uint8)

def end_frames(last, n_frames, fps, W, H):
    ph = Image.open(os.path.join(ROOT, "photos", "beli-mal.jpg")).convert("RGB")
    ec = endcard(); ec = ec.resize((int(ec.width * W / 1080), int(ec.height * W / 1080)), Image.LANCZOS)
    for k in range(n_frames):
        t = k / fps; z = 1.0 + 0.06 * t
        im = cover(ph, int(W * z), int(H * z)); im = im.crop(((im.width - W) // 2, (im.height - H) // 2 - int(40 * t), (im.width + W) // 2, (im.height + H) // 2 - int(40 * t)))
        arr = np.array(im)[:, :, ::-1].astype(np.float32)
        arr = arr * np.array([0.92, 0.98, 1.06]) * 0.96   # warm it towards the film's dusk look
        a = min(1.0, t / 0.4)
        fr = (last.astype(np.float32) * (1 - a) + arr * a).clip(0, 255).astype(np.uint8)
        if t >= 1.0:
            pil = Image.fromarray(fr[:, :, ::-1]).convert("RGBA"); e = out_cubic(prog(t, 1.0, 1.4))
            card = ec.copy(); card.putalpha(card.getchannel("A").point(lambda v: int(v * e)))
            pil.alpha_composite(card, ((W - ec.width) // 2, int(H * 0.80 + 30 * (1 - e))))
            fr = np.array(pil.convert("RGB"))[:, :, ::-1]
        yield fr

def main():
    cap = cv2.VideoCapture(SRC); fps = cap.get(cv2.CAP_PROP_FPS); frames = []
    while True:
        ok, f = cap.read()
        if not ok: break
        frames.append(f)
    H, W = frames[0].shape[:2]
    det = detect(frames); prm = params(det); card = make_card()
    if PREVIEW:
        for i in PREVIEW:
            fr = composite(frames[i], prm[i], card) if i in prm else frames[i]
            cv2.imwrite(f"/tmp/relabel_{i}.jpg", fr)
        return
    END = 2.6; tmp = OUT + ".v.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i, f in enumerate(frames):
        p.stdin.write((composite(f, prm[i], card) if i in prm else f).tobytes())
    for fr in end_frames(frames[-1], int(END * fps), fps, W, H): p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    au = Audio(END + 0.2); au.bell(0.05, 1568, 2.2, 0.16); au.bell(0.25, 2093, 2.2, 0.12); au.bell(1.0, 2637, 1.6, 0.08)
    wav = OUT + ".wav"; au.save(wav)
    dur = len(frames) / fps
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", SRC, "-i", wav, "-filter_complex",
                    f"[1:a]afade=t=out:st={dur - 0.8}:d=1.2,apad=pad_dur={END}[a1];[2:a]adelay={int(dur * 1000)}|{int(dur * 1000)},volume=0.5[a2];[a1][a2]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", OUT], check=True)
    os.remove(tmp); os.remove(wav)

main()
