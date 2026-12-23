"""Draws rattle_eval/snake.svg, a coiled diamondback, scale by scale. Needs numpy, scipy and matplotlib.

The snake is a tube in 3D. Each scale gets its color from the diamond pattern and its size from the light,
and is drawn only if nothing lies in front of it. The dark lines are what's left between the scales.
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import CubicSpline
from scipy import ndimage
INK,RUST,CREAM,SAND="#22183a","#bf4f26","#fff3d0","#e79a3c"
EL=np.radians(27); K=4
def proj(p): return p[...,0], -(p[...,2]*np.cos(EL)+p[...,1]*np.sin(EL)), p[...,1]*np.cos(EL)-p[...,2]*np.sin(EL)
unit=lambda v:v/np.linalg.norm(v,axis=-1,keepdims=True)
# centre line: (x, depth, height, radius, dorsal x, y, z)
P=[]
def add(x,y,z,r,d): P.append((x,y,z,r,*d))
up=(0,0,1)
# tail: rises at the left, then joins the outer coil
add(-150,34,112,7.5,(-1,0,.1)); add(-153,32,88,9.5,(-1,0,.1)); add(-158,24,58,12.5,(-1,-.1,.3)); add(-157,4,32,16,(-.8,-.2,.8)); 
turns=2.42; a0=np.pi*1.06; n=30
for i in range(n+1):
    t=i/n; a=a0+t*turns*2*np.pi
    R=146-88*t**1.05; h=21+62*t**1.25
    add(R*np.cos(a),R*np.sin(a)*.93,h,17+8.5*min(1,t*4)-2.5*max(0,t-.7)/.3,up)
P=P[:-1]
# neck: an S out of the middle, head to the right
add(34,52,100,21.5,(.1,.3,1)); add(-20,50,116,20.5,(-.4,.3,1)); add(-62,22,140,19.5,(-1,.1,.45)); add(-60,-18,170,18,(-1,0,.35)); add(-24,-40,193,16.5,(-.45,0,1)); add(16,-46,203,15,(-.1,.05,1)); add(46,-50,204,14.2,(.03,.05,1))
P=np.array(P); c=P[:,:3]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]
C=CubicSpline(s,c); Rr=lambda q:np.interp(q,s,P[:,3]); Dd=CubicSpline(s,P[:,4:])
Lb=s[-1]
def frame(q):
    T=unit(C(q,1)); D=Dd(q); D=unit(D-(D*T).sum(-1,keepdims=True)*T); return C(q),T,D,np.cross(T,D)
def surf(q,v,k=1.):
    p,T,D,B=frame(q); r=Rr(q)[...,None]*k; n=D*np.cos(v)[...,None]+B*np.sin(v)[...,None]; return p+r*n,n
# head: its own axis, profile and flat cross-section
H0=C(Lb); HT=unit(np.array([1,-.34,-.10])); HD=unit(np.array([.10,-.16,1.])-np.dot([.10,-.16,1.],HT)*HT); HB=np.cross(HT,HD); HL=88
u_=[0,.10,.25,.42,.58,.74,.88,.96,1]
top=CubicSpline(u_,[14,15,18,20.5,21,18.5,14.5,10,2]); bot=CubicSpline(u_,[14,14.5,15.5,15,13,11,9,6.5,2]); wid=CubicSpline(u_,[14,18,27,30,26,20,15.5,10,2])
def head(u,v):
    cv,sv=np.cos(v),np.sin(v); h=np.where(cv>0,top(u),bot(u))
    p=H0+HT*(u*HL)[...,None]+HD*(h*cv)[...,None]+HB*(wid(u)*sv)[...,None]; return p
def headn(u,v):
    e=1e-3; a=head(u+e,v)-head(u-e,v); b=head(u,v+e)-head(u,v-e); n=unit(np.cross(b,a)); mid=H0+HT*(u*HL)[...,None]; f=np.sign(((head(u,v)-mid)*n).sum(-1)); return n*np.where(f==0,1,f)[...,None]
# depth buffer
Z=2; X0,Y0,W,Hh=-206,-248,420,312
buf=np.full((Hh*Z,W*Z),1e9)
def stamp(p):
    x,y,d=proj(p); i=((y-Y0)*Z).astype(int).ravel(); j=((x-X0)*Z).astype(int).ravel(); np.minimum.at(buf,(i,j),d.ravel())
q,v=np.meshgrid(np.linspace(0,Lb,5200),np.linspace(-np.pi,np.pi,300)); stamp(surf(q,v)[0])
u,v=np.meshgrid(np.linspace(0,1,320),np.linspace(-np.pi,np.pi,440)); stamp(head(u,v))
mask=buf<1e8
def vis(p,tol):
    x,y,d=proj(p); i=np.clip(((y-Y0)*Z).astype(int),0,Hh*Z-1); j=np.clip(((x-X0)*Z).astype(int),0,W*Z-1); return d<buf[i,j]+tol
view=np.array([0,-np.cos(EL),np.sin(EL)]); light=unit(np.array([-.45,-.35,.95]))
out={RUST:[],CREAM:[],SAND:[]}
def poly(pts,col):
    x,y,_=proj(pts); x=np.rint((x-X0)*K).astype(int); y=np.rint((y-Y0)*K).astype(int)
    s=f"M{x[0]} {y[0]}l"+" ".join(f"{x[i]-x[i-1]} {y[i]-y[i-1]}" for i in range(1,len(x)))+"z"; out[col].append(s.replace(" -","-"))
# body scales
N=22
q=6.; row=0; TAILBAND=74; LD=(Lb-74)/round((Lb-74)/76)
while q<Lb+2:
    r=float(Rr(min(q,Lb))); dv=2*np.pi/N; dl=r*dv*1.32/2
    vs=(np.arange(N)+(row%2)*.5)*dv-np.pi
    for w in vs:
        qq=min(q,Lb-.01); p,nn=surf(np.array([qq]),np.array([w])); f=(nn@view)[0]
        if f<.10: continue
        lit=float(np.clip((nn@light)[0],-.3,1)); 
        a=abs(w)
        if q<TAILBAND: col=None if int(q/12.5)%2==0 else CREAM
        else:
            t=abs(((q-TAILBAND)/LD)%1-.5)*2; m=(1-t); d=m/1.0+0; k=(1-m) + a/1.25   # 0 at the middle of a diamond
            if a>2.05: col=CREAM
            elif k<.42: col=RUST
            elif k<.80: col=None
            elif k<1.08: col=CREAM
            else:
                col=SAND
                if a>1.35 and abs(((q-TAILBAND)/LD)%1-.0)<.13 or a>1.35 and ((q-TAILBAND)/LD)%1>.87: col=None
        size=.60+.34*max(0,lit)
        if lit<.12: size*=.80
        if col is None: continue
        e=np.array([[-dl,0],[-dl*.15,dv*.5],[dl,0],[-dl*.15,-dv*.5]])*size
        pts,_=surf(np.clip(qq+e[:,0],0,Lb),w+e[:,1])
        if not vis(pts,2.2).all(): continue
        # a dark gap where one coil lies on another
        chk,_=surf(np.clip(qq+e[:,0]*1.5,0,Lb),w+e[:,1]*1.5)
        if not vis(chk,3.0).all(): continue
        poly(pts,col)
    q+=dl; row+=1
# head scales: small on the crown, plates on the lip
def hp(us,vs): return head(np.array(us,float),np.array(vs,float))
SGN=1 if (headn(np.array([.5]),np.array([np.pi/2]))@view)[0]>0 else -1
eye=(.70,.98)
def stripe(u,a): # dark band from the eye to the jaw corner
    c=.98+(.70-u)*.95; return abs(a-c)
M=26; u=.0; row=0
while u<.97:
    w0=float(wid(u)); du=(.030 if u<.6 else .024); dv=2*np.pi/M
    for w in (np.arange(M)+(row%2)*.5)*dv-np.pi:
        U=np.array([u]); V=np.array([w]); nn=headn(U,V); f=(nn@view)[0]
        if f<.12: continue
        a=w*SGN; lit=float((nn@light)[0]); 
        if a>1.62: continue   # lips and chin drawn below
        col=SAND
        st=stripe(u,a)
        if u<.74 and u>.08 and st<.20: continue
        if u<.76 and u>.06 and st<.42: col=CREAM
        elif a<.55 and .18<u<.62 and (abs(a)<.28): col=RUST
        elif u>.78: col=SAND
        if (u-eye[0])**2/.075**2+(a-eye[1])**2/.36**2<1: continue
        size=.62+.32*max(0,lit)
        e=np.array([[-du,0],[0,dv*.5],[du,0],[0,-dv*.5]])*size
        pts=head(np.clip(u+e[:,0],0,1),w+e[:,1])
        if vis(pts,2.5).all(): poly(pts,col)
    u+=du; row+=1
def curve(f,ts): return np.array([head(np.array([f(t)[0]]),np.array([f(t)[1]*SGN]))[0] for t in ts])
def band(us,a0,a1): # plate on the head surface between two angles
    t=np.linspace(us[0],us[1],4); return np.r_[hp(t,[SGN*a0(x) for x in t]),hp(t[::-1],[SGN*a1(x) for x in t[::-1]])]
lip=lambda x:1.98-.10*np.sin(np.pi*x)
for i in range(9):  # upper lip
    a=.26+i*.078; poly(band((a+.006,a+.070),lambda x:1.66,lambda x:lip(x)-.05),CREAM)
for i in range(8):  # chin
    a=.24+i*.080; 
    pts=band((a+.006,a+.072),lambda x:lip(x)+.10,lambda x:2.42)
    if vis(pts,3).all(): poly(pts,CREAM)
# silhouette from the mask, slightly grown
m=ndimage.binary_closing(mask,iterations=2); m=ndimage.binary_dilation(m,iterations=3);
g=ndimage.gaussian_filter(m.astype(float),1.5); cs=plt.contour(g,[.5]); 
def simp(p,e):
    if len(p)<3: return p
    a,b=p[0],p[-1]; d=b-a; L=np.hypot(*d); D=np.abs(d[0]*(p-a)[:,1]-d[1]*(p-a)[:,0])/L if L>0 else np.hypot(*(p-a).T); i=int(D.argmax())
    return np.r_[simp(p[:i+1],e)[:-1],simp(p[i:],e)] if D[i]>e else np.array([a,b])
sil=""
for seg in cs.allsegs[0]:
    if len(seg)<60: continue
    h=len(seg)//2; pts=np.r_[simp(seg[:h],.9)[:-1],simp(seg[h:],.9)]*K/Z; pts=np.rint(pts).astype(int); sil+=f"M{pts[0][0]} {pts[0][1]}L"+" ".join(f"{a} {b}" for a,b in pts[1:])+"z"
def P2(p): x,y,_=proj(p); return (x-X0)*K,(y-Y0)*K
ex,ey=P2(hp([eye[0]],[SGN*eye[1]])); ex,ey=ex[0],ey[0]
nx,ny=P2(hp([.93],[SGN*1.0])); px,py=P2(hp([.83],[SGN*1.35])); tx,ty=P2(hp([.985],[SGN*2.0]))
bx,by=P2(C(np.array([2.]))); bx,by=bx[0],by[0]
# rattle: loose rings, each hooked into the last, thinner to the tip
rt=""; y=by+14
for i,wd in enumerate((40,47,46,42,36,29,20)):
    h=[33,35,34,31,28,25,22][i]; w=wd
    rt=f'<path d="M{bx-w*.62:.0f} {y:.0f}C{bx-w*1.25:.0f} {y-h*.25:.0f} {bx-w:.0f} {y-h*1.1:.0f} {bx-w*.42:.0f} {y-h*1.12:.0f}H{bx+w*.42:.0f}C{bx+w:.0f} {y-h*1.1:.0f} {bx+w*1.25:.0f} {y-h*.25:.0f} {bx+w*.62:.0f} {y:.0f}Q{bx:.0f} {y+9:.0f} {bx-w*.62:.0f} {y:.0f}z"/><path d="M{bx-w*.52:.0f} {y-h*.52:.0f}Q{bx:.0f} {y-h*.28:.0f} {bx+w*.52:.0f} {y-h*.52:.0f}" fill="none" stroke-width="5"/>'+rt; y-=h
tail=f'<g id="tail" fill="{CREAM}" stroke="{INK}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round">{rt}</g>'
tx,ty=tx[0],ty[0]
tongue=f'<g id="tongue" fill="none" stroke="#c22860" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"><path d="M{tx-10:.0f} {ty:.0f}c34 8 52-10 84 2c18 6 26-10 44-20M{tx+74:.0f} {ty+2:.0f}c20 8 28 18 46 18"/></g>'
eyes=f'<ellipse cx="{ex:.0f}" cy="{ey:.0f}" rx="25" ry="21" fill="{INK}"/><ellipse cx="{ex:.0f}" cy="{ey+2:.0f}" rx="17" ry="15" fill="#ffcb3d"/><ellipse cx="{ex:.0f}" cy="{ey+2:.0f}" rx="4" ry="14" fill="{INK}"/><path d="M{ex-30:.0f} {ey-15:.0f}Q{ex+2:.0f} {ey-24:.0f} {ex+30:.0f} {ey-5:.0f}" fill="none" stroke="{INK}" stroke-width="11" stroke-linecap="round"/><ellipse cx="{nx[0]:.0f}" cy="{ny[0]:.0f}" rx="6" ry="5" fill="{INK}"/><ellipse cx="{px[0]:.0f}" cy="{py[0]:.0f}" rx="7" ry="6" fill="{INK}"/>'
body=tail+tongue+f'<path fill="{INK}" d="{sil}"/>'+"".join(f'<path fill="{k}" d="{"".join(d)}"/>' for k,d in out.items())+eyes
svg=f'<svg xmlns="http://www.w3.org/2000/svg" id="snake" viewBox="112 280 1376 952" role="img" aria-label="A coiled diamondback rattlesnake">{body}</svg>\n'
pathlib.Path(__file__).parents[2].joinpath("rattle_eval/snake.svg").write_text(svg,encoding="utf-8",newline="\n")
print("The tail turns around",round(bx),round(by),"and the tongue starts at",round(tx),round(ty))
