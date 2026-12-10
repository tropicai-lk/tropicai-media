"""Add a short ending to a Gemini video: fade to a real product photo, then the Tropicai logo card.
Usage: python3 tools/add_end.py in.mp4 photo.jpg out.mp4 [seconds]"""
import os, sys, subprocess
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_video import ROOT, cover, out_cubic, prog
from make_fx import endcard, Audio

SRC, PHOTO, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
END = float(sys.argv[4]) if len(sys.argv) > 4 else 2.6

cap = cv2.VideoCapture(SRC); fps = cap.get(cv2.CAP_PROP_FPS); frames = []
while True:
    ok, f = cap.read()
    if not ok: break
    frames.append(f)
H, W = frames[0].shape[:2]
ph = Image.open(PHOTO if os.path.isabs(PHOTO) else os.path.join(ROOT, PHOTO)).convert("RGB")
ec = endcard(); ec = ec.resize((int(ec.width * W / 1080), int(ec.height * W / 1080)), Image.LANCZOS)
tmp = OUT + ".v.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps),
                      "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
for f in frames: p.stdin.write(f.tobytes())
last = frames[-1]
for k in range(int(END * fps)):
    t = k / fps; z = 1.0 + 0.06 * t
    im = cover(ph, int(W * z), int(H * z))
    im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width + W) // 2, (im.height + H) // 2))
    arr = np.array(im)[:, :, ::-1].astype(np.float32) * np.array([0.92, 0.98, 1.06]) * 0.96
    a = min(1.0, t / 0.4); fr = (last.astype(np.float32) * (1 - a) + arr * a).clip(0, 255).astype(np.uint8)
    if t >= 1.0:
        pil = Image.fromarray(fr[:, :, ::-1]).convert("RGBA"); e = out_cubic(prog(t, 1.0, 1.4))
        card = ec.copy(); card.putalpha(card.getchannel("A").point(lambda v: int(v * e)))
        pil.alpha_composite(card, ((W - ec.width) // 2, int(H * 0.80 + 30 * (1 - e))))
        fr = np.array(pil.convert("RGB"))[:, :, ::-1]
    p.stdin.write(fr.tobytes())
p.stdin.close(); p.wait()
au = Audio(END + 0.2); au.bell(0.05, 1568, 2.2, 0.16); au.bell(0.25, 2093, 2.2, 0.12); au.bell(1.0, 2637, 1.6, 0.08)
wav = OUT + ".wav"; au.save(wav); dur = len(frames) / fps
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", SRC, "-i", wav, "-filter_complex",
                f"[1:a]afade=t=out:st={dur - 0.8}:d=1.2,apad=pad_dur={END}[a1];[2:a]adelay={int(dur * 1000)}|{int(dur * 1000)},volume=0.5[a2];[a1][a2]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", OUT], check=True)
os.remove(tmp); os.remove(wav)
