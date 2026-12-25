# Bus Watch app icons, tidied 199 bus (26 Dec 2026, owner picked it). Run: python3 tools/icons/make_icons.py OUTDIR site  -> OUTDIR/normal and OUTDIR/xmas, copy into icons/.
import sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
OUT = sys.argv[1]
K = 4; S = 512*K
SC=1.0
def P(*v): return tuple(int(round((256+(x-256)*SC)*K)) for x in v)
NAVY1=(16,34,78); NAVY2=(9,20,48); WHITE=(246,248,252); BLUE=(37,99,235)
AMBER=(255,193,61); DARK=(10,16,32); GLASS=(38,64,120); CREAM=(255,244,204); GREEN=(34,197,94)
FONT="/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"

def bg(d):
    for y in range(S):
        t=y/S; c=tuple(int(NAVY1[i]*(1-t)+NAVY2[i]*t) for i in range(3))
        d.line([(0,y),(S,y)],fill=c)

def bus(d, x0,y0,x1,y1, sign="eye", lights="round", rim=True, sb=0.23):
    w=x1-x0; h=y1-y0; r=36
    # mirrors
    mw=16
    d.rounded_rectangle(P(x0-mw-10, y0+h*0.30, x0-6, y0+h*0.48), radius=8*K, fill=(200,212,230))
    d.rounded_rectangle(P(x1+6, y0+h*0.30, x1+mw+10, y0+h*0.48), radius=8*K, fill=(200,212,230))
    # wheels
    ww=w*0.2
    d.rounded_rectangle(P(x0+w*0.08, y1-14, x0+w*0.08+ww, y1+26), radius=8*K, fill=DARK)
    d.rounded_rectangle(P(x1-w*0.08-ww, y1-14, x1-w*0.08, y1+26), radius=8*K, fill=DARK)
    # rim (thick light outline so the edge holds at small sizes)
    if rim:
        d.rounded_rectangle(P(x0-8,y0-8,x1+8,y1+8), radius=(r+8)*K, fill=(180,200,235))
    # body: white top, blue bottom
    d.rounded_rectangle(P(x0,y0,x1,y1), radius=r*K, fill=WHITE)
    split=y0+h*0.62
    d.rounded_rectangle(P(x0,split,x1,y1), radius=r*K, fill=BLUE)
    d.rectangle(P(x0,split,x1,split+r), fill=BLUE)
    d.rectangle(P(x0,split-10,x1,split), fill=AMBER)
    # sign
    sx0,sy0,sx1,sy1 = x0+w*0.1, y0+h*0.07, x1-w*0.1, y0+h*sb
    d.rounded_rectangle(P(sx0,sy0,sx1,sy1), radius=10*K, fill=DARK)
    cx=(sx0+sx1)/2; cy=(sy0+sy1)/2; sh=sy1-sy0
    if sign=="eye":
        ew=sh*2.3; eh=sh*0.72
        d.ellipse(P(cx-ew/2,cy-eh/2,cx+ew/2,cy+eh/2), fill=AMBER)
        d.ellipse(P(cx-eh*0.42,cy-eh*0.42,cx+eh*0.42,cy+eh*0.42), fill=DARK)
        d.ellipse(P(cx-eh*0.18,cy-eh*0.18,cx+eh*0.18,cy+eh*0.18), fill=AMBER)
    elif sign=="text":
        f=ImageFont.truetype(FONT, int(sh*0.66*K))
        d.text((cx*K,cy*K+sh*0.02*K),"WATCH",font=f,fill=AMBER,anchor="mm")
    elif sign=="199":
        f=ImageFont.truetype(FONT, int(sh*0.74*K*SC))
        d.text(P(cx,cy+sh*0.03),"199",font=f,fill=AMBER,anchor="mm")
    elif sign=="lit":
        d.rounded_rectangle(P(sx0+8,sy0+8,sx1-8,sy1-8), radius=6*K, fill=AMBER)
    # windscreen
    gx0,gy0,gx1,gy1 = x0+w*0.06, y0+h*(sb+0.06), x1-w*0.06, split-22
    d.rounded_rectangle(P(gx0,gy0,gx1,gy1), radius=14*K, fill=GLASS)
    d.polygon(P(gx0+w*0.12,gy0+8, gx0+w*0.24,gy0+8, gx0+w*0.12,gy1-8, gx0+w*0.02,gy1-8) if False else
              [P(gx0+w*0.10,gy0+8)[0],P(0,gy0+8)[1], P(gx0+w*0.22,0)[0],P(0,gy0+8)[1],
               P(gx0+w*0.10,0)[0],P(0,gy1-8)[1], P(gx0+w*0.0+10,0)[0],P(0,gy1-8)[1]], fill=(72,100,160))
    # lights
    ly=(split+y1)/2+2; lr=h*0.075
    for lx in (x0+w*0.19, x1-w*0.19):
        if lights=="round":
            d.ellipse(P(lx-lr,ly-lr,lx+lr,ly+lr), fill=CREAM)
        elif lights=="eyes":
            R=lr*1.45
            d.ellipse(P(lx-R,ly-R*1.05,lx+R,ly+R*0.95), fill=WHITE)
            pr=R*0.55; px=lx+R*0.18; py=ly-R*0.05
            d.ellipse(P(px-pr,py-pr,px+pr,py+pr), fill=DARK)
            hr=pr*0.32
            d.ellipse(P(px+pr*0.2-hr,py-pr*0.35-hr,px+pr*0.2+hr,py-pr*0.35+hr), fill=WHITE)
    if lights=="round":
        d.rounded_rectangle(P(x0+w*0.37, ly-9, x1-w*0.37, ly+9), radius=9*K, fill=(28,72,180))

def live_badge(d, cx, cy):
    R=46
    d.ellipse(P(cx-R-8,cy-R-8,cx+R+8,cy+R+8), fill=NAVY2)
    d.ellipse(P(cx-R,cy-R,cx+R,cy+R), fill=GREEN)
    d.ellipse(P(cx-11,cy-11,cx+11,cy+11), fill=WHITE)
    for rr in (24,37):
        d.arc(P(cx-rr,cy-rr,cx+rr,cy+rr), start=-50, end=50, fill=WHITE, width=7*K)
        d.arc(P(cx-rr,cy-rr,cx+rr,cy+rr), start=130, end=230, fill=WHITE, width=7*K)


import math, random
def eye_badge(d, cx, cy):
    R=46
    d.ellipse(P(cx-R-9,cy-R-9,cx+R+9,cy+R+9), fill=NAVY2)
    d.ellipse(P(cx-R,cy-R,cx+R,cy+R), fill=AMBER)
    from PIL import ImageChops
    def lens(r,dd):
        m1=Image.new("L",(S,S),0); ImageDraw.Draw(m1).ellipse(P(cx-r,cy+dd-r,cx+r,cy+dd+r),fill=255)
        m2=Image.new("L",(S,S),0); ImageDraw.Draw(m2).ellipse(P(cx-r,cy-dd-r,cx+r,cy-dd+r),fill=255)
        return ImageChops.multiply(m1,m2)
    d._image.paste(DARK,(0,0),lens(44.5,23.5))   # outline
    d._image.paste(WHITE,(0,0),lens(38.6,21.6))
    ir=14; d.ellipse(P(cx-ir,cy-ir,cx+ir,cy+ir), fill=DARK)
    g=5; d.ellipse(P(cx+3-g,cy-6-g,cx+3+g,cy-6+g), fill=WHITE)

SHOW_EYE=False
BUS=(100,86,412,440)
def base():
    im=Image.new("RGB",(S,S)); d=ImageDraw.Draw(im); bg(d); return im,d

def normal():
    im,d=base()
    bus(d,*BUS, sign="199", sb=0.27)
    if SHOW_EYE: eye_badge(d, 406, 96)
    return im

RED=(214,40,48); RED2=(178,28,36)
def xmas():
    im,d=base()
    rnd=random.Random(7)
    for _ in range(26):
        x=rnd.uniform(10,502); y=rnd.uniform(10,500); r=rnd.uniform(4,7)
        if BUS[0]-20<x<BUS[2]+20 and y>BUS[1]-40: continue
        d.ellipse(P(x-r,y-r,x+r,y+r), fill=(225,232,245))
    bus(d,*BUS, sign="199", sb=0.27)
    # lights along the amber line
    x0,y0,x1,y1=BUS; h=y1-y0; split=y0+h*0.62
    cols=[(239,68,68),(34,197,94),(250,204,21),(59,130,246)]
    n=7
    for i in range(n):
        x=x0+30+i*(x1-x0-60)/(n-1); y=split+6
        d.line(P(x,y-6,x,y+2),fill=DARK,width=3*K)
        d.ellipse(P(x-10,y,x+10,y+20), fill=cols[i%4])
    # Santa hat, flopping to the left, band across the roof
    d.polygon([P(150,90),P(360,90),P(300,22),P(200,8),P(110,40)], fill=RED)
    d.polygon([P(200,8),P(110,40),P(150,60)], fill=RED2)
    d.rounded_rectangle(P(126,70,386,112), radius=21*K, fill=WHITE)
    d.ellipse(P(80,22,124,66), fill=WHITE)
    if SHOW_EYE: eye_badge(d, 406, 96)
    return im

def strip(im, path):
    W=180+64+32+4*24; st=Image.new("RGB",(W,228),(236,239,244)); x=24
    for s in (180,64,32):
        st.paste(im.resize((s,s),Image.LANCZOS),(x,24+(180-s)//2)); x+=s+24
    st.save(path)

os.makedirs(OUT, exist_ok=True)
MODE = sys.argv[2] if len(sys.argv)>2 else "preview"
if MODE=="preview":
    for name,fn in (("tidy-199-normal",normal),("tidy-199-christmas",xmas)):
        im=fn().resize((512,512),Image.LANCZOS)
        im.save(f"{OUT}/{name}-512.png"); strip(im,f"{OUT}/{name}-small-sizes.png")
else:  # site set: OUT/normal and OUT/xmas
    for sub,fn in (("normal",normal),("xmas",xmas)):
        os.makedirs(f"{OUT}/{sub}",exist_ok=True)
        SC=1.0; big=fn()
        for n,sz in (("icon-512.png",512),("icon-192.png",192),("apple-touch-icon.png",180)):
            big.resize((sz,sz),Image.LANCZOS).save(f"{OUT}/{sub}/{n}", optimize=True)
        SC=0.8; fn().resize((512,512),Image.LANCZOS).save(f"{OUT}/{sub}/maskable-512.png", optimize=True)
        SC=1.0
print("ok")
