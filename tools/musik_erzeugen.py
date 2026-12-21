import numpy as np, subprocess, sys
from scipy.signal import lfilter, fftconvolve
SR=44100; rng=np.random.default_rng(7)
mt=lambda m:440*2**((m-69)/12)
def lp(x,fc):a=np.exp(-2*np.pi*fc/SR);return lfilter([1-a],[1,-a],x)
def hp(x,fc):return x-lp(x,fc)
def env(n,a,d,s=0,r=None):
    t=np.arange(n)/SR;e=np.minimum(1,t/max(a,1e-4))*np.exp(-t*d)
    return e*(1-s)+s*np.minimum(1,t/max(a,1e-4)) if s else e
class Track:
    def __init__(s,dur):s.N=int(dur*SR);s.bus={}
    def put(s,bus,t,x,g=1.0):
        L=s.bus.setdefault(bus,np.zeros(s.N));a=int(t*SR)
        if a>=s.N or a<0:return
        b=min(s.N,a+len(x));L[a:b]+=x[:b-a]*g
def piano(m,dur,v=1.0):
    n=int(dur*SR);t=np.arange(n)/SR;f=mt(m);x=np.zeros(n)
    for k,a in enumerate([1,.55,.32,.2,.12,.08,.05],1):
        fk=f*k*np.sqrt(1+0.0004*k*k)
        if fk>SR/2.2:break
        x+=a*np.sin(2*np.pi*fk*t+rng.random()*6)*np.exp(-t*(0.6+k*0.55+f/900))
    x+=hp(rng.standard_normal(n),2000)*np.exp(-t*80)*0.05
    return x*np.minimum(1,t/0.003)*v
def pad(ms,dur,bright=1500,att=1.2):
    n=int(dur*SR);t=np.arange(n)/SR;x=np.zeros(n)
    for m in ms:
        for d in(-0.004,0,0.005):
            ph=(mt(m)*(1+d)*t+rng.random())%1; x+=2*ph-1
    x=lp(lp(x,bright),bright*1.3)/len(ms)/3
    e=np.minimum(1,t/att)*np.minimum(1,(dur-t)/min(att,dur/2)); return x*e
def strings(ms,dur,att=0.8):
    n=int(dur*SR);t=np.arange(n)/SR;x=np.zeros(n);vib=1+0.004*np.sin(2*np.pi*5.2*t)
    for m in ms:
        for d in(-0.006,-0.002,0.003,0.007):
            ph=np.cumsum(mt(m)*(1+d)*vib/SR)%1; x+=2*ph-1
    x=lp(lp(x,2600),3200)/len(ms)/4;e=np.minimum(1,t/att)*np.minimum(1,(dur-t)/0.4);return x*e
def pluck(m,dur,bright=.5):
    n=int(dur*SR);P=int(SR/mt(m));x=np.zeros(n);x[:P]=lp(rng.uniform(-1,1,P),2000+bright*6000)
    a=np.zeros(P+2);a[0]=1;a[P]=-0.497;a[P+1]=-0.497
    y=lfilter([1],a,x);return y*np.minimum(1,np.arange(n)/SR/0.002)
def bass808(m,dur,glide=None):
    n=int(dur*SR);t=np.arange(n)/SR;f=mt(m)*np.ones(n)
    if glide is not None:f=mt(m)*(2**((glide*np.minimum(1,t/0.12))/12))
    ph=np.cumsum(f/SR);x=np.sin(2*np.pi*ph)+0.25*np.sin(4*np.pi*ph)
    x=np.tanh(x*1.8)*np.exp(-t*0.9)*np.minimum(1,t/0.004);x[-400:]*=np.linspace(1,0,400);return x
def kick(hard=1.0):
    n=int(.45*SR);t=np.arange(n)/SR;f=45+120*np.exp(-t*28)
    return np.tanh(np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*7)*1.5*hard)+hp(rng.standard_normal(n),3000)*np.exp(-t*300)*0.3
def snare(tone=190,noise=.8,d=14):
    n=int(.35*SR);t=np.arange(n)/SR
    return np.sin(2*np.pi*tone*t)*np.exp(-t*25)*.6+lp(hp(rng.standard_normal(n),900),8000)*np.exp(-t*d)*noise
def clap():
    n=int(.3*SR);t=np.arange(n)/SR;x=hp(rng.standard_normal(n),1200);e=np.zeros(n)
    for o in(0,.011,.022):e+=np.exp(-np.maximum(0,t-o)*60)*(t>=o)
    return lp(x,7000)*e*.7
def hat(open_=False):
    n=int((.25 if open_ else .05)*SR);t=np.arange(n)/SR;return hp(rng.standard_normal(n),7000)*np.exp(-t*(12 if open_ else 90))*.5
def shaker():
    n=int(.09*SR);t=np.arange(n)/SR;return hp(rng.standard_normal(n),5000)*np.sin(np.pi*t/.09)**2*.35
def reverb(x,size=2.2,wet=.25,damp=5000):
    n=int(size*SR);ir=rng.standard_normal(n)*np.exp(-np.arange(n)/SR*6.9/size);ir=lp(ir,damp);ir[:int(.012*SR)]=0
    w=fftconvolve(x,ir)[:len(x)];w/=np.abs(w).max()+1e-9;w*=np.abs(x).max()+1e-9;return x*(1-wet)+w*wet
def mix(T,levels,name):
    out=np.zeros(T.N)
    for k,(g,rv) in levels.items():
        if k not in T.bus:continue
        x=T.bus[k]; x=x/(np.sqrt((x**2).mean())+1e-9)*0.1
        if rv:x=reverb(x,*rv)
        out+=x*g
    out=np.tanh(out*1.3);out/=np.abs(out).max();out*=0.89
    f=int(1.5*SR);out[-f:]*=np.linspace(1,0,f);out[:int(.02*SR)]*=np.linspace(0,1,int(.02*SR))
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','1','-i','-','-b:a','192k',name],input=out.astype(np.float32).tobytes(),check=True)

def chord(root,q):return [root+i for i in {'m':[0,3,7],'M':[0,4,7],'m7':[0,3,7,10],'M7':[0,4,7,11],'sus':[0,5,7]}[q]]

# ---------- 1) GYM: episch, 161 BPM (Halbtakt-Gefühl), fis-Moll, schwerer Bass, Streicher, Klavier-Ostinato
def gym(name,D=100):
    T=Track(D);bpm=161;b=60/bpm;bar=4*b
    prog=[(42,'m'),(38,'M'),(45,'M'),(40,'M'),(42,'m'),(47,'m'),(38,'M'),(40,'sus')]  # F#m D A E F#m Bm D Esus
    nb=int(D/bar)+1
    for i in range(nb):
        t0=i*bar;r,q=prog[i%8];sec=i//8
        ch=chord(r+12,q)
        if sec>=0:T.put('str',t0,strings([c+12 for c in ch],bar+.2),1)
        # Klavier-Ostinato (eigene Figur: 8tel, Muster 1-5-8-5 / 3)
        pat=[0,2,4,2,1,2,4,2]
        notes=[ch[0]+24,ch[1]+24,ch[2]+24,ch[0]+36,ch[2]+24]
        for k in range(8):T.put('pno',t0+k*b/2,piano(notes[pat[k]],1.2),.8 if k%4==0 else .55)
        if sec>=1 or i%8>=4:
            for k in range(4):
                T.put('drm',t0+k*b,kick(1.1),1.0 if k in(0,) else (.8 if k==2 and sec>=2 else 0))
                if k in(1,3):T.put('drm',t0+k*b,snare(180,1,10),.8)
                T.put('hat',t0+k*b+b/2,hat(),.5)
            T.put('bas',t0,bass808(r-12+12,bar*.95),1)
        if sec>=2:  # Toms/Impact am Ende jeder 8er-Phrase
            if i%8==7:
                for k in range(6):T.put('drm',t0+2*b+k*b/3,snare(120+k*15,.4,8),.5+k*.08)
        if i%8==0 and i>0:T.put('fx',t0,reverb(np.concatenate([snare(60,1.5,3),np.zeros(SR*2)]),3,.6),1)
        # Melodie (eigene) ab Teil 2: lange Töne
        if sec>=2 and i%2==0:
            mel=[[54,57,61,59],[57,54,52,54]][(i//2)%2]
            for k,m in enumerate(mel):T.put('lead',t0+k*b,strings([m+12],b*1.9,.1),1)
    mix(T,{'str':(.55,(2.5,.35)),'pno':(.5,(2.0,.3)),'drm':(.7,(1.2,.12)),'hat':(.15,None),'bas':(.55,None),'fx':(.35,None),'lead':(.4,(2.5,.35))},name)

# ---------- 2) LIFEHACK A: dunkler R&B/Trap-Beat, 123 BPM, f-Moll, schwerer 808, Hi-Hat-Rolls, Synth-Pluck
def dark(name,D=100):
    T=Track(D);bpm=123;b=60/bpm;bar=4*b
    prog=[(49,'M7'),(44,'M'),(41,'m7'),(48,'sus')]  # Dbmaj7 Ab Fm7 Csus (eigene Folge)
    nb=int(D/bar)+1
    for i in range(nb):
        t0=i*bar;r,q=prog[i%4];sec=i//8;ch=chord(r+12,q)
        T.put('pad',t0,pad([c+12 for c in ch],bar+.3,1800,.4),1)
        mel=[[7,0,3,5],[5,3,0,-2],[3,5,7,10],[7,5,3,0]][i%4]  # Pluck-Figur über f-Moll-Skala (eigene)
        sc=[65,67,68,70,72,73,75,77]
        for k,o in enumerate(mel):
            m=65+o; T.put('plk',t0+k*b+(b/2 if k%2 else 0),pluck(m+12,1.0),.8)
        if sec>=1 or i%8>=4:
            T.put('808',t0,bass808(r-24+12,b*2.6),1);T.put('808',t0+2.5*b,bass808(r-24+12,b*1.4,glide=-2 if i%2 else 3),.9)
            for k in(0,):T.put('drm',t0+k*b,kick(.9),1)
            T.put('drm',t0+2.75*b,kick(.8),.7)
            for k in(1,3):T.put('drm',t0+k*b,clap(),.9)
            for k in range(16):
                if i%4==3 and k>=12:
                    for j in range(3):T.put('hat',t0+k*b/4+j*b/12,hat(),.45)
                else:T.put('hat',t0+k*b/4,hat(),.55 if k%2==0 else .3)
    mix(T,{'pad':(.45,(2.2,.4)),'plk':(.45,(1.6,.3)),'808':(.95,None),'drm':(.7,(0.8,.1)),'hat':(.22,None)},name)

# ---------- 3) LIFEHACK B: locker, 108 BPM, F-Dur, saubere Nylon-Gitarre, Shaker, runder Bass, Marimba-Melodie
def nylon(m,dur,v=1.0):  # sauberer Gitarren-Ton (additiv, keine Rausch-Anregung)
    n=int(dur*SR);t=np.arange(n)/SR;f=mt(m);x=np.zeros(n)
    for k,a in enumerate([1,.45,.25,.14,.08,.04],1):
        if f*k>SR/2.5:break
        x+=a*np.sin(2*np.pi*f*k*t)*np.exp(-t*(1.8+k*1.1))
    return x*np.minimum(1,t/0.004)*v
def softbass(m,dur):
    n=int(dur*SR);t=np.arange(n)/SR;f=mt(m)
    x=np.sin(2*np.pi*f*t)+.18*np.sin(4*np.pi*f*t)
    return x*np.minimum(1,t/0.01)*np.exp(-t*1.4)*np.minimum(1,(dur-t)/0.05)
def marimba(m,dur):
    n=int(dur*SR);t=np.arange(n)/SR;f=mt(m)
    return (np.sin(2*np.pi*f*t)+.25*np.sin(2*np.pi*f*4*t)*np.exp(-t*12))*np.exp(-t*3.2)*np.minimum(1,t/0.003)
def light(name,D=100):
    T=Track(D);bpm=108;b=60/bpm;bar=4*b
    prog=[(53,'M'),(57,'m'),(58,'M'),(48,'M')]  # F Am Bb C
    nb=int(D/bar)+1
    for i in range(nb):
        t0=i*bar;r,q=prog[i%4];sec=i//8;ch=chord(r,q)
        voic=sorted([c if c>=55 else c+12 for c in ch])
        for s,acc,up in [(0,1,0),(1,.55,1),(1.5,.6,0),(2.5,.55,1),(3,.7,0)]:  # Schlagmuster
            notes=voic[::-1] if up else voic
            for j,m in enumerate(notes):T.put('gtr',t0+s*b+j*.018,nylon(m,1.4),acc*.6)
        T.put('bas',t0,softbass(r-24 if r-24>=36 else r-12,b*1.9),1);T.put('bas',t0+2*b,softbass((ch[2]-24) if ch[2]-24>=36 else ch[2]-12,b*1.9),.85)
        for k in range(8):T.put('shk',t0+k*b/2,shaker(),.8 if k%2 else .5)
        if sec>=1 or i%8>=4:
            for k in(0,2):T.put('drm',t0+k*b,kick(.55),.7)
            for k in(1,3):T.put('drm',t0+k*b,snare(220,.45,22),.55)
        if sec>=1 and i%2==0:
            mel=[[72,74,76,77,76,74],[74,72,69,72,74,77]][(i//2)%2];rh=[0,.5,1,2,3,3.5]
            for k,m in enumerate(mel):T.put('mel',t0+rh[k]*b,marimba(m,1.2),1)
    mix(T,{'gtr':(.6,(1.4,.2)),'bas':(.45,None),'shk':(.13,None),'drm':(.45,(0.8,.1)),'mel':(.4,(1.8,.3))},name)

# ---------- 4) GLAUBE: Nocturne im Chopin-Stil (eigene Melodie), b-Moll, Klavier mit Arpeggien + sanftem Beat
def nocturne(name,D=100):
    T=Track(D);bpm=62;b=60/bpm;bar=4*b
    prog=[(46,'m'),(42,'M'),(49,'M'),(41,'M'),(46,'m'),(39,'m'),(41,'M'),(41,'M')]  # Bbm Gb Db F | Bbm Ebm F F
    melA=[(0,73,1.5),(1.5,72,.5),(2,70,1),(3,68,1)];melB=[(0,77,1),(1,75,.5),(1.5,73,.5),(2,72,1.5),(3.5,70,.5)]
    melC=[(0,68,1),(1,70,.5),(1.5,72,.5),(2,73,2)];melD=[(0,72,2),(2,69,1),(3,72,1)]
    mels=[melA,melB,melC,melD]
    nb=int(D/bar)+1
    for i in range(nb):
        t0=i*bar;r,q=prog[i%8];sec=i//8;ch=chord(r,q)
        arp=[r-12,ch[1],ch[2],r+12,ch[1]+12,ch[2]]
        for k in range(12):T.put('lh',t0+k*b/3,piano(arp[k%6],2.4,.5),.55)
        for (o,m,d) in mels[i%4]:
            T.put('rh',t0+o*b,piano(m+(12 if sec==1 and i%8>=4 else 0),d*b+1.5,1),1)
            if d>=1:T.put('rh',t0+(o+d-.25)*b,piano(m+2,.4,.4),.35)  # kleine Verzierung
        if sec>=1:
            T.put('drm',t0,kick(.5),.6);T.put('drm',t0+2.5*b,kick(.5),.45)
            for k in(1,3):T.put('drm',t0+k*b,snare(200,.35,25),.4)
            for k in range(8):T.put('hat',t0+k*b/2,hat(),.25)
            T.put('pad',t0,pad([c+12 for c in ch],bar+.3,1200,1.0),1)
    mix(T,{'lh':(.55,(2.8,.35)),'rh':(.75,(2.8,.35)),'drm':(.3,(1.0,.15)),'hat':(.08,None),'pad':(.2,(2.5,.4))},name)

# ---------- 5) OLDSCHOOL HIP-HOP (Boom-Bap): 90 BPM, geswingte 16tel, harte Kick/Snare, Vinyl-Knistern,
#              jazzige Rhodes-Akkorde (Moll-7), Kontrabass-artiger Bass, kurze Bläser-Stabs. Eigene Akkorde/Melodien.
def rhodes(ms,dur,v=1.0):
    n=int(dur*SR);t=np.arange(n)/SR;x=np.zeros(n)
    for m in ms:
        f=mt(m);x+=(np.sin(2*np.pi*f*t+1.1*np.exp(-t*5)*np.sin(2*np.pi*f*t))+.12*np.sin(2*np.pi*f*3*t)*np.exp(-t*6))*np.exp(-t*1.1)
    trem=1+.08*np.sin(2*np.pi*4.5*t); return x/len(ms)*trem*np.minimum(1,t/0.005)*np.minimum(1,(dur-t)/0.06)*v
def upright(m,dur):
    n=int(dur*SR);t=np.arange(n)/SR;f=mt(m)
    x=np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t)*np.exp(-t*6)+.15*np.sin(6*np.pi*f*t)*np.exp(-t*9)
    return np.tanh(x*1.2)*np.exp(-t*2.2)*np.minimum(1,t/0.006)*np.minimum(1,(dur-t)/0.04)
def stab(ms,dur=.28):
    n=int(dur*SR);t=np.arange(n)/SR;x=np.zeros(n)
    for m in ms:
        for d in(-.003,.003):ph=(mt(m)*(1+d)*t)%1;x+=2*ph-1
    return lp(x,2500)/len(ms)/2*np.exp(-t*7)*np.minimum(1,t/0.01)
def bkick():
    n=int(.4*SR);t=np.arange(n)/SR;f=50+90*np.exp(-t*35)
    return np.tanh(np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*9)*2.2)+lp(rng.standard_normal(n),3000)*np.exp(-t*120)*.35
def bsnare():
    n=int(.3*SR);t=np.arange(n)/SR
    return np.tanh((np.sin(2*np.pi*185*t)*np.exp(-t*30)*.7+lp(hp(rng.standard_normal(n),700),6500)*np.exp(-t*16))*1.6)
def boombap(name,D=100):
    T=Track(D);bpm=90;b=60/bpm;bar=4*b;sw=0.16  # Swing
    prog=[(50,'m7'),(55,'m7'),(48,'M7'),(53,'M7')]  # Dm7 Gm7 Cmaj7 Fmaj7 (eigene Folge, jazzig)
    q=lambda k:(k//2)*b/2+((k%2)*b/4*(1+sw))  # 16tel mit Swing
    kick_pat=[0,7,10];snare_pat=[4,12];ghost=[14]
    nb=int(D/bar)+1
    for i in range(nb):
        t0=i*bar;r,qq=prog[i%4];sec=i//4;ch=chord(r+12,qq)
        T.put('keys',t0,rhodes(ch,b*1.5),1);T.put('keys',t0+q(6),rhodes(ch,b*1.2),.7);T.put('keys',t0+q(11),rhodes([c+12 for c in ch[:3]],b*.9),.5)
        line=[r-12,r-12,r-5,r-10] if i%2==0 else [r-12,r-9,r-7,r-5]
        for k,(st,m) in enumerate(zip([0,6,8,13],line)):T.put('bas',t0+q(st),upright(m,b*.9),1 if k==0 else .8)
        if sec>=1 or i>=2:
            kp=kick_pat+([15] if i%2 else [])
            for k in kp:T.put('drm',t0+q(k),bkick(),1)
            for k in snare_pat:T.put('drm',t0+q(k),bsnare(),.95)
            for k in ghost:T.put('drm',t0+q(k),bsnare(),.25)
            for k in range(16):
                if k%2==0 or k in(3,11):T.put('hat',t0+q(k),hat(k in (6,)),.55 if k%4==0 else .35)
        if sec>=2 and i%4==3:  # Bläser-Stab als Antwort am Phrasenende
            for k,o in enumerate([12,13.5,14]):T.put('horn',t0+q(int(o)),stab([62,65,69]),.9 if k==0 else .7)
        if sec>=3 and i%2==0:  # kurze Melodie (eigene), Rhodes oben
            for st,m in zip([0,3,6,8,11],[77,76,74,72,74] if i%4==0 else [72,74,76,79,77]):T.put('mel',t0+q(st),rhodes([m],b*.6),1)
    n=T.N;crk=np.zeros(n);idx=rng.integers(0,n,int(D*35));crk[idx]=rng.uniform(-1,1,len(idx));T.bus['vin']=lp(hp(crk,800),9000)+lp(rng.standard_normal(n),400)*.05
    mix(T,{'keys':(.5,(1.6,.25)),'bas':(.55,None),'drm':(.85,(0.6,.08)),'hat':(.18,None),'horn':(.3,(1.4,.3)),'mel':(.35,(1.8,.3)),'vin':(.06,None)},name)

w=sys.argv[1]
{'gym':gym,'dark':dark,'light':light,'nocturne':nocturne,'boombap':boombap}[w](f'/tmp/mg/{w}.mp3')
