"""Unwrap the turned section, then paint the wear by distance along the roll.
RGB channels are enamel loss, metal/oxide colour, and staining/chalk."""
import numpy as np
import math,random
from math import tau, pi, cos, sin
SEED=299863
WIDTH=6480
HEIGHT=1032
PX=6
CHIPS=14
MINERAL=28
DROPRINGS=23
DRAGS=278
PITS=179
RUNS=21
def make(path,dings,pocks):
    p=np.asarray([(q[0],q[1]) for q in path])
    d=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    # UV measured positive from top of lip to the inside, x wraps
    j=int(np.argmax(p[:,1]))
    d-=d[j]
    d=d*PX+47*PX
    inner=np.interp(0,p[j:,1][::-1],d[j:][::-1])/PX
    v=np.clip(d/HEIGHT,.001,.998)
    rg=np.random.default_rng(SEED)
    rr=random.Random(SEED)
    uniform=rr.uniform
    data=np.zeros((HEIGHT,WIDTH,4),'f')
    data[:,:,3]=1.
    def noise(step):
        a=rg.standard_normal((HEIGHT//step+3,WIDTH//step+3),dtype=np.float32)
        x=np.arange(WIDTH,dtype='f')/step
        y=np.arange(HEIGHT,dtype='f')/step
        ix=x.astype(int); t=x-ix.astype('f')
        iy=y.astype(int); u=y-iy.astype('f')
        b=a[:,ix]*(1-t)+a[:,ix+1]*t
        return b[iy]*(1-u[:,None])+b[iy+1]*u[:,None]
    soot=data[:,:,2]
    rust=data[:,:,1]
    steel=data[:,:,0]
    fine=noise(2)
    medium=noise(7)
    broad=noise(39)
    soot[:]=.063+.052*broad+.034*medium+.022*fine+np.maximum(0,medium-1.68)*.083
    coord=np.arange(HEIGHT,dtype='f')[:,None]/PX
    soot[:]+=.087*np.exp(-((coord-inner-3)/6)**2)+.074*np.exp(-((coord-38)/6)**2)
    def patch(x,y,w,h):
        x0=max(0,int((x-w)*PX));x1=min(WIDTH,int((x+w)*PX)+1)
        y0=max(0,int((y-h)*PX));y1=min(HEIGHT,int((y+h)*PX)+1)
        sl=np.s_[y0:y1,x0:x1]
        return sl,np.arange(x0,x1)/PX-x,np.arange(y0,y1)[:,None]/PX-y
    # Drying water lines. Gaps and changes of thickness from interrupted wetting
    for i in range(MINERAL):
        x=uniform(8,WIDTH/PX-8)
        y=inner+rr.choice([-3,-4,.9,1.3,3,5,19,37,39])+.4*rr.random()
        w=uniform(7,64)
        box,dx,dy=patch(x,y,w,5)
        cy=dy-.2*np.sin(dx*.45)-medium[box]*.14-.27*np.sin(dx*.17)
        band=np.exp(-(dx/(w*.71))**4-(cy/uniform(.22,.76))**2)
        soot[box]+=band*(.25+fine[box]*.11+medium[box]*.13)
        soot[box]+=np.exp(-(dx/(w*.71))**4-((cy-.71)/1.74)**2)*.064
    # Scale rings, old rivulets collected under rim
    for i in range(DROPRINGS+RUNS):
        x=uniform(2,WIDTH/PX-2)
        r=uniform(.8,4)
        y=rr.choice([uniform(inner-16,inner+21),uniform(8,34),uniform(inner+35,inner+57)])
        l=0 if i<DROPRINGS else uniform(6,23)
        box,dx,dy=patch(x,y,r*2,r*2+l)
        z=np.clip(-dy/l,0,1) if l else 0
        norm=np.hypot(dx-.42*np.sin(7*z),dy*(.58 if not l else .87))/r+fine[box]*.021
        soot[box]+=(.14+medium[box]*.059)*np.exp(-((norm-1)*9)**2)
        if l:
            soot[box]+=np.where((z>0)&(z<1),(.092+fine[box]*.042)*np.exp(-((dx-.7*np.sin(5*z))/(r*.55))**2),0)
    # Edge of glaze fractured in islands over dull blued steel. Water gets
    # under the white slip and leaves orange blooms out past the bare metal.
    def breakage(x,y,w,h,corrosion):
        box,dx,dy=patch(x,y,w*2.12+.43,h*2.12+.43)
        a=uniform(-.4,.4)
        d=np.hypot(dx/w,(dy-dx*a*h/w)/h)
        n=d+medium[box]*.196+fine[box]*.115+.13*np.sin(dy*1.51+dx*.97)
        filigree=rg.standard_normal(n.shape,dtype='f')
        n+=.066*filigree
        soot[box]+=corrosion*np.exp(-n**2*.81)*.74
        k=np.clip((1.17-n)*8,0,1)
        color=np.clip((n-.33)*.89+filigree*.062+medium[box]*.09+corrosion*.28,0,1)
        rust[box]=np.where(k>.05,color,rust[box])
        steel[box]=np.maximum(steel[box],k)
    for i in range(CHIPS+pocks):
        x=(dings[i]*WIDTH/tau/PX if i<len(dings) else uniform(7,WIDTH/PX-7))
        y=uniform(44,57) if i<CHIPS else rr.choice([uniform(15,38),uniform(55,126)])
        w=uniform(1.2,5.97) if i<CHIPS else uniform(.33,2.27)
        h=w*uniform(.27,.66)
        corrosion=uniform(.06,1)
        breakage(x,y,w,h,corrosion)
        for k in range(rr.randint(3,16)):
            z=uniform(.13,.46)
            breakage(x+rr.gauss(0,w*1.55),y+rr.gauss(0,h*.9),z*1.42,z*.81,corrosion)
    # The basin is always gripped at the same two points. The drag there
    # scours the top colour back to the old milk-white ground.
    for x,y,length in [(390,53,21),(382,54,8),(79,57,13),(932,47,18),(547,44,23)]:
        box,dx,dy=patch(x,y,length,6)
        norm=np.hypot(dx/length,(dy+.21*dx+.38*np.sin(dx*.36))/1.08)
        k=np.clip(1.1-norm+medium[box]*.37+fine[box]*.27,0,.95)
        rust[box]=np.where(k>.1,1.,rust[box])
        steel[box]=np.maximum(steel[box],k)
    for i in range(PITS):
        x=uniform(2,WIDTH/PX-2)
        y=uniform(28,131)
        r=uniform(.07,.47)
        breakage(x,y,r,r*.83,uniform(.3,.91))
    # Slipped tools under the rolled rim, circumferential scrubbing elsewhere
    for i in range(DRAGS):
        x=uniform(8,WIDTH/PX-8)
        y=rr.choice([uniform(37,60),uniform(inner-15,inner+43),uniform(7,39)])
        w=uniform(1.2,14)
        a=uniform(-.4,.4)
        for j in range(rr.randint(1,3)):
            box,dx,dy=patch(x,y,w,w*.55+1.6)
            cy=dy-dx*a+.005*dx*dx-uniform(-.58,.58)+fine[box]*.021
            band=np.exp(-(dx/(w*.72))**4-(cy/uniform(.095,.22))**2)
            if j==0 and i%4==0:
                steel[box]=np.maximum(steel[box],band*.87)
                rust[box]=np.where(band>.19,.977,rust[box])
            else:soot[box]+=band*uniform(.21,.58)
    # Water repeatedly held just above today's level leaves a dotted brown
    # front, then a chalky crust where the last film dried against the glaze.
    box=np.s_[int((inner-11)*PX):int((inner+9)*PX),:]
    x=np.arange(WIDTH,dtype='f')[None,:]/PX
    edge=coord[box]-inner+2.34+.51*np.sin(.09*x)+.19*np.sin(.41*x)+.12*medium[box]
    intact=np.clip(.53+.34*broad[box]+.13*medium[box]+.112*fine[box]+.27*np.sin(x*.036),0,1)
    tide=.205*np.exp(-((edge-.96)/2.68)**2)+.356*np.exp(-((edge+.36)/.43)**2)
    crust=np.clip(medium[box]+fine[box]*1.02-.67,0,2)*.15
    tide+=crust*np.exp(-((edge+.78)/1.2)**2)
    soot[box]+=tide*intact
    # New blows and small crescent fractures. Four streaks flow out from
    # the worn red edge where the steel is exposed down over the two stripes.
    for i,(a,w,y) in enumerate([(1.31,4.83,54.6),(1.716,2.72,53.4),(2.21,6.13,51.8),(.805,2.32,56.4),
                                (3.21,5.31,52.3),(3.255,1.69,53.1),(2.187,1.81,56.2),
                                (5.59,7.24,45.4),(5.34,3.66,49.9),(5.62,2.46,47.5),
                                (4.95,6.18,36.8),(4.89,1.77,35.6),(.18,3.1,48.5),
                                (3.77,4.63,50.1),(1.289,1.51,51.6),(2.75,2.97,55.3)]):
        x=a*WIDTH/(PX*tau)
        if i<4 or i==10:
            dr=-1 if i==10 else 1
            l=(22,13,27,17)[i] if i<4 else 23
            sl,dx,dy=patch(x,y,w*2,l+4)
            u=dy/l*dr
            center=dx+np.sin(9*u+i)*.49+u*2.2+.17*medium[sl]
            rusty=(np.exp(-(center/(.41+w*.36*np.exp(-u*3)))**2)
                +.35*np.exp(-((center-w*.52)/.42)**2))
            flow=(.39+.13*medium[sl]+.061*fine[sl])*np.clip(1-u,0,1)**.54*np.clip(9*u,0,1)
            soot[sl]+=flow*rusty
            halo=np.clip(.36*rusty*flow*2.15,0,.59)
            rust[sl]=np.where(halo>.02,np.clip(.72+.057*medium[sl],.48,.82),rust[sl])
            steel[sl]=np.maximum(steel[sl],halo)
        breakage(x,y,w,w*uniform(.21,.47),uniform(.53,.98))
        for _ in range(11):
            r=uniform(.13,.66)
            breakage(x+rr.gauss(0,w*1.36),y+rr.gauss(0,w*.43),r*1.6,r*.69,.79)
        # Star cracks emanate from a few of the impacts.
        for k in range(rr.randint(1,4)):
            a0=uniform(-pi,pi)
            x0=x+.49*w*cos(a0); y0=y+.24*w*sin(a0)
            for j in range(rr.randint(3,7)):
                a0+=uniform(-.63,.63)
                length=uniform(.47,2.61)
                sl,dx,dy=patch(x0,y0,3,3)
                t=np.clip((dx*cos(a0)+dy*sin(a0)),0,length)
                d=(dx-t*cos(a0))**2+(dy-t*sin(a0))**2
                soot[sl]+=np.exp(-d/.013)*.48/(1+.28*j)
                x0+=length*cos(a0); y0+=length*sin(a0)
    # A scrubbed-out area on the inward-facing stripes, in the direction
    # the basin is normally wiped. It skips over the low spots.
    for x,y,w in [(217,inner-10,26),(346,inner-11,19),(372,inner-12,8),(491,inner-8,17),(158,inner-47,35),(309,inner+53,29),(91,inner-12,13)]:
        box,dx,dy=patch(x,y,w,5)
        for k in range(9):
            cy=dy+dx*uniform(-.11,.073)+uniform(-2.1,2.1)+fine[box]*.056
            stroke=np.exp(-((dx+uniform(-.37,.37)*w)/(w*.39))**4-(cy/uniform(.064,.381))**2)
            k=np.clip(stroke*(.69+.16*fine[box]+.21*medium[box]),0,.92)
            rust[box]=np.where(k>.057,1.,rust[box])
            steel[box]=np.maximum(steel[box],k)
    np.clip(data,0,1,out=data)
    data[:3,:,:3]=0
    data[-4:,:,:3]=0
    return v,data
