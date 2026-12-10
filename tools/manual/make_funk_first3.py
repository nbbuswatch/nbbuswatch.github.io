"""The 3 funk samples the owner picked on 11 Dec 2026 (original, written from scratch), 24 s each -> assets/music/funk01-03.m4a"""
import wave, subprocess, numpy as np, sys, os
OUT=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),"assets","music")
SR=44100
def hz(m): return 440*2**((m-69)/12)
rng=np.random.default_rng(1)
def kick(v=.5):
    n=int(.25*SR);t=np.arange(n)/SR;return v*np.sin(2*np.pi*(45+90*np.exp(-t*35))*t)*np.exp(-t*12)
def snare(v=.25):
    n=int(.2*SR);t=np.arange(n)/SR;return v*(.7*rng.standard_normal(n)*np.exp(-t*22)+.4*np.sin(2*np.pi*190*t)*np.exp(-t*25))
def hat(v=.06,open_=False):
    n=int((.18 if open_ else .05)*SR);t=np.arange(n)/SR
    x=rng.standard_normal(n);x=np.diff(np.concatenate([[0],x]))
    return v*x*np.exp(-t*(12 if open_ else 70))
def bass(m,d,v=.35):
    n=int(d*SR);t=np.arange(n)/SR;f=hz(m)
    w=np.sin(2*np.pi*f*t)+.5*np.sin(4*np.pi*f*t)*np.exp(-t*18)+.25*np.sin(6*np.pi*f*t)*np.exp(-t*25)
    return v*w*np.minimum(1,t/.004)*np.exp(-t*3)*np.where(t<d*.85,1,0.2)
def clav(ms,d,v=.06):
    n=int(d*SR);t=np.arange(n)/SR;o=np.zeros(n)
    for m in ms:
        f=hz(m);o+=np.sign(np.sin(2*np.pi*f*t))*.5+np.sin(2*np.pi*f*t)
    return v*o*np.minimum(1,t/.002)*np.exp(-t*14)
def keys(ms,d,v=.05):
    n=int(d*SR);t=np.arange(n)/SR;o=np.zeros(n)
    for m in ms:f=hz(m);o+=np.sin(2*np.pi*f*t)+.3*np.sin(2*np.pi*2*f*t)*np.exp(-t*4)
    return v*o*np.minimum(1,t/.01)*np.exp(-t*1.5)
def lead(m,d,v=.12):
    n=int(d*SR);t=np.arange(n)/SR;f=hz(m)*(1+.004*np.sin(2*np.pi*5.5*t)*np.minimum(1,t/.15))
    ph=2*np.cumsum(np.pi*f)/SR;w=np.sin(ph)+.35*np.sin(2*ph)+.2*np.sin(3*ph)
    return v*w*np.minimum(1,t/.01)*np.where(t<d*.85,1,np.exp(-(t-d*.85)/.03))
def song(bpm,bassline,chords,melody,secs,out,swing=0.0,horn=False):
    B=60/bpm;s=B/4;N=int(secs*SR);o=np.zeros(N+SR)
    def add(t,x):
        i=int(t*SR);j=min(len(o),i+len(x))
        if j>i:o[i:j]+=x[:j-i]
    bar=0
    while bar*16*s<secs:
        T=bar*16*s
        for k in range(16):
            tk=T+k*s+(swing*s if k%2 else 0)
            if k in (0,6,10) or (bar%2 and k==14): add(tk,kick())
            if k in (4,12): add(tk,snare())
            if k in (7,15) and bar%2: add(tk,snare(.07))   # ghost notes
            add(tk,hat(.07 if k%4==2 else .04,open_=(k==14)))
        for k,m,l in bassline[bar%len(bassline)]:
            add(T+k*s+(swing*s if k%2 else 0),bass(m,l*s))
        ch=chords[bar%len(chords)]
        for k in (2,5,7,10,13): add(T+k*s+(swing*s if k%2 else 0),clav(ch,s*.9))
        add(T,keys([c-12 for c in ch],16*s,.035))
        if bar>=2:
            for k,m,l in melody[(bar-2)%len(melody)]:
                add(T+k*s,lead(m,l*s,.13 if horn else .1))
        bar+=1
    o=o[:N];o/=np.abs(o).max()*1.1;pass
    with wave.open("/tmp/_f.wav","wb") as w:
        w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.stack([o,o],1)*32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i","/tmp/_f.wav","-af","aecho=0.8:0.4:40:0.15,loudnorm=I=-14:TP=-1.5","-ar","44100","-c:a","aac","-b:a","192k",out],check=True)

# 1: classic E minor funk groove (all original)
E=40
bl1=[[(0,E,2),(3,E+12,1),(6,E,1),(8,E+3,1),(10,E+5,2),(13,E+7,1),(14,E+10,2)],
     [(0,E,2),(3,E+12,1),(6,E,1),(8,E+7,1),(10,E+5,1),(11,E+3,1),(12,E,2),(15,E-2,1)]]
ch1=[[64,67,71,74],[64,67,71,74],[69,72,76,79],[64,67,71,74]]
me1=[[(0,76,3),(4,79,2),(7,81,1),(8,79,4),(12,76,4)],[(2,74,2),(4,76,6),(12,71,4)],
     [(0,76,3),(4,79,2),(7,83,1),(8,81,4),(12,79,2),(14,76,2)],[(0,74,4),(6,76,10)]]
song(104,bl1,ch1,me1,24.0,os.path.join(OUT,"funk01.m4a"),swing=.12,horn=True)
# 2: disco-funk, four on the floor feel via faster tempo, A minor
A=45
bl2=[[(0,A,1),(2,A+12,1),(4,A,1),(6,A+12,1),(8,A+3,1),(10,A+15,1),(12,A+5,1),(14,A+17,1)],
     [(0,A-2,1),(2,A+10,1),(4,A-2,1),(6,A+10,1),(8,A-4,1),(10,A+8,1),(12,A-5,1),(14,A+7,1)]]
ch2=[[69,72,76,79],[67,71,74,77]]
me2=[[(0,81,2),(2,79,2),(4,76,4),(10,79,2),(12,81,4)],[(0,83,2),(2,81,2),(4,79,4),(8,76,8)]]
song(118,bl2,ch2,me2,24.0,os.path.join(OUT,"funk02.m4a"),swing=0,horn=False)
# 3: slow sleazy groove, D dorian, heavy swing
D=38
bl3=[[(0,D,3),(4,D+12,1),(6,D+10,1),(7,D+7,1),(10,D,2),(13,D+3,1),(14,D+5,2)],
     [(0,D+5,3),(4,D+17,1),(6,D+15,1),(7,D+12,1),(10,D+5,2),(13,D+7,1),(14,D+8,1),(15,D+9,1)]]
ch3=[[62,65,69,72],[67,71,74,77]]
me3=[[(0,74,2),(3,77,1),(4,79,4),(10,77,2),(12,74,4)],[(0,72,2),(3,74,1),(4,77,6),(12,81,4)]]
song(92,bl3,ch3,me3,24.0,os.path.join(OUT,"funk03.m4a"),swing=.25,horn=True)
