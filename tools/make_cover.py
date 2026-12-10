"""Reel cover 1080x1920. Text kept inside the 3:4 grid crop (y 240..1680).
usage: make_cover.py bg.jpg out.jpg "LINE1|LINE2" "ACCENT|LINE" [--pos top|bottom] [--sub "text"]"""
import sys, argparse
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F='/home/claude/tropicai-media/tools/fonts/Montserrat.ttf'
LOGO='/home/claude/tropicai-media/photos/logo-full.png'
ORANGE=(245,166,35); WHITE=(255,255,255); DARK=(20,32,24)
def font(sz,w=800):
    f=ImageFont.truetype(F,sz)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f
def fit(path):
    im=Image.open(path).convert('RGB'); W,H=1080,1920
    s=max(W/im.width,H/im.height); im=im.resize((round(im.width*s),round(im.height*s)),Image.LANCZOS)
    x=(im.width-W)//2; y=(im.height-H)//2; return im.crop((x,y,x+W,y+H))
ap=argparse.ArgumentParser(); ap.add_argument('bg'); ap.add_argument('out'); ap.add_argument('lines')
ap.add_argument('--accent',default=''); ap.add_argument('--pos',default='top'); ap.add_argument('--sub',default='')
ap.add_argument('--shade',type=float,default=0.75)
ap.add_argument('--nologo',action='store_true')
ap.add_argument('--inset',type=int,default=-1,help='place photo at full width from this y over a blurred fill')
a=ap.parse_args()
im=fit(a.bg); W,H=im.size
if a.inset>=0:
    src=Image.open(a.bg).convert('RGB'); s_=W/src.width; ph=Image.open(a.bg).convert('RGB').resize((W,round(src.height*s_)),Image.LANCZOS)
    im=im.resize((270,480)).filter(ImageFilter.GaussianBlur(12)).resize((W,H),Image.BICUBIC)
    m=Image.new('L',ph.size,255); md=ImageDraw.Draw(m)
    for i in range(120): md.line((0,i,W,i),fill=int(255*i/120))
    im.paste(ph,(0,a.inset),m)
lines=a.lines.split('|'); acc=set(a.accent.split('|')) if a.accent else set()
sz=120
while True:
    f=font(sz); widths=[f.getlength(l) for l in lines]
    if max(widths)<=940 or sz<=70: break
    sz-=4
lh=int(sz*1.12); block=lh*len(lines)+(70 if a.sub else 0)
y0=300 if a.pos=='top' else 1640-block
# gradient shade behind text
g=Image.new('L',(1,H),0); gp=g.load()
for y in range(H):
    if a.pos=='top': d=max(0,min(1,(y0+block+260-y)/(block+260)))
    else: d=max(0,min(1,(y-(y0-260))/(block+260)))
    gp[0,y]=int(255*a.shade*d**1.3)
g=g.resize((W,H)); im=Image.composite(Image.new('RGB',(W,H),DARK),im,g)
d=ImageDraw.Draw(im); f=font(sz)
for i,l in enumerate(lines):
    col=ORANGE if l in acc else WHITE
    x=(W-f.getlength(l))/2; y=y0+i*lh
    d.text((x+4,y+5),l,font=f,fill=(0,0,0))
    d.text((x,y),l,font=f,fill=col)
if a.sub:
    fs=font(46,700); x=(W-fs.getlength(a.sub))/2
    d.text((x,y0+lh*len(lines)+18),a.sub,font=fs,fill=(235,235,225))
# small logo pill bottom of safe area (or top if text bottom)
try:
    if a.nologo: raise SystemExit
    lg=Image.open(LOGO).convert('RGBA'); s=110/lg.height; lg=lg.resize((int(lg.width*s),110),Image.LANCZOS)
    pw,ph=lg.width+50,140; py=1500 if a.pos=='top' else 270
    pill=Image.new('RGBA',(pw,ph),(0,0,0,0)); ImageDraw.Draw(pill).rounded_rectangle((0,0,pw-1,ph-1),40,fill=(250,245,232,235))
    pill.alpha_composite(lg,(25,15)); im.paste(pill,((W-pw)//2,py),pill)
except (Exception,SystemExit) as e: pass
im.save(a.out,quality=92); print(a.out,sz)
