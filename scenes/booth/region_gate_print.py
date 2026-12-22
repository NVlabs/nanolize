"""Procedural laboratory. Nothing here uses an external picture.
Pixels are computed in linear transmittance. The five small plates become embedded PNGs.
"""
from math import pi,sin,cos
import numpy as np
import bpy
import base as b

STOCK_SEED=19271
PICTURE_SEED=5606
GLUE_SEED=519
ATLAS=(12,8)
CELL=(400,272)
WIDTH,ROWS,LENGTH=1120,608,12
GRAIN=(1250,1650)
GLUE_W,GLUE_L=1344,912
GLUE_RANGE=1.2
PITS=53
W=1000*b.FILM_W
F=1000*b.FRAME_PITCH
def pack(title,rgba):
    h,w=rgba.shape[:2]
    img=bpy.data.images.new('GATE_'+title,width=w,height=h,alpha=False,float_buffer=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.ascontiguousarray(rgba,dtype='f').ravel())
    img.update()
    img.pack()
    return img

def clamp(v):
    return np.clip(v,0.,1.)

# Small block letters on unexposed stock. Also cut the 12 and END stencils with these punches.
GLYPH={
'S':(15,16,16,14,1,1,30),'A':(14,17,17,31,17,17,17),'F':(31,16,16,30,16,16,16),
'E':(31,16,16,30,16,16,31),'T':(31,4,4,4,4,4,4),'Y':(17,17,10,4,4,4,4),
'I':(14,4,4,4,4,4,14),'L':(16,16,16,16,16,16,31),'M':(17,27,27,21,17,17,17),
'1':(4,12,4,4,4,4,14),'2':(14,17,1,2,4,8,31),'7':(31,1,2,4,4,8,8),
'D':(30,17,17,17,17,17,30),'N':(17,25,25,21,19,19,17),'R':(30,17,17,30,20,18,17),
' ': (0,)*7,'^':(0,4,4,14,14,31,31),'0':(14,17,17,17,17,17,14)}
def letters(word,sy,sx):
    a=np.array([[int((GLYPH[c][j]>>(5-i))%2) for c in word for i in range(6)] for j in range(7)],dtype=np.float32)
    a=np.repeat(np.repeat(a,sy,axis=0),sx,axis=1)
    return (a*4+sum(np.roll(a,k,axis=ax) for k in (-1,1) for ax in (0,1)))*.125

def latent_type(word):
    # Condensed strokes, with the rounded shoulders and halation of an edge exposure.
    alphabet={
    'S':[[[8,2],[7,1],[5.8,.35],[2.6,.35],[.9,1.2],[.35,2.4],[.35,4.1],[1.4,5.3],[6.9,7.3],[8,8.7],[8,10.2],[7.1,11.4],[5.8,11.91],[2,11.91],[.45,10.91],[.16,10]]],
    'A':[[[0,12],[3.82,.25],[4.34,.25],[8,12]],[[1.65,8.1],[6.65,8.1]]],
    'F':[[[.48,12],[.48,.37],[7.95,.37]],[[.5,5.6],[6.3,5.6]]],
    'E':[[[8,.37],[.48,.37],[.48,11.8],[8,11.8]],[[.48,5.76],[6.37,5.76]]],
    'T':[[[.1,.32],[8,.32]],[[4.04,.32],[4.04,12]]],
    'Y':[[[.2,.3],[4,6.4],[8,.3]],[[4,6.4],[4,12]]],
    'I':[[[4,.23],[4,11.8]]],
    'L':[[[.24,.25],[.24,11.75],[7.63,11.75]]],
    'M':[[[.15,12],[.15,.3],[.6,.3],[4.1,8.1],[7.93,.3],[8.4,.3],[8.4,12]]],
    '1':[[[1.41,2.67],[4.4,.12],[4.4,11.8]],[[1.48,11.8],[7.5,11.8]]],
    '2':[[[.2,2],[1.25,.74],[3.4,.18],[6,.26],[7.85,1.7],[8,3.9],[6.7,5.7],[.4,11.5],[.4,11.9],[8,11.9]]],
    '7':[[[.2,.4],[8,.4],[2.5,12]]],
    }
    glyphs=[]
    for letter in word:
        y,x=np.mgrid[0:38,0:26].astype('f')*.465
        x-=2.1;y-=2.61
        d=np.full(x.shape,999,dtype='f')
        for line in alphabet.get(letter,[]):
            for (u,v),(a,b0) in zip(line,line[1:]):
                dx=a-u;dy=b0-v
                proj=clamp(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy))
                d=np.minimum(d,np.hypot(x-u-proj*dx,y-v-proj*dy))
        mask=clamp((1.06-d)*1.14)
        if letter=='^':mask=clamp(np.minimum(y*.548-abs(x-4.1)-.69,11.45-y)*1.4)
        if letter=='I':mask=mask[:,6:-6]
        glyphs.append(mask)
    alpha=np.concatenate(glyphs,axis=1)
    for axis in (0,1):
        alpha=.58*alpha+.21*(np.roll(alpha,1,axis=axis)+np.roll(alpha,-1,axis=axis))
    return alpha

def dapple(plane,u,v,rw,rh,value,opacity,rng):
    # Scaled ellipse with feathered, broken margins.
    h,w=plane.shape
    x0=max(0,int(u-rw-2)); x1=min(w,int(u+rw+3))
    y0=max(0,int(v-rh-2)); y1=min(h,int(v+rh+3))
    if x1<=x0 or y1<=y0:return
    y,x=np.ogrid[y0:y1,x0:x1]
    f=clamp(2.2*(1-((x-u)/rw)**2-((y-v)/rh)**2)+rng.normal(0,.21,(y1-y0,x1-x0)))*opacity
    region=plane[y0:y1,x0:x1]
    region+=f*(value-region)

def stock():
    """R base / dark silver transmission, G emulsion losses, B picture window."""
    rng=np.random.default_rng(STOCK_SEED)
    h=ROWS*LENGTH; w=WIDTH
    a=np.ones((h,w,4),np.float32)
    density,wear,window=[a[:,:,j] for j in range(3)]
    y=((np.arange(h,dtype='f')+.5)*F/ROWS)[:,None]
    x=((np.arange(w,dtype='f')+.5)/w*W-W*.5)[None,:]
    wear[:]=0
    # Rolled-off densities at the edges, especially on the heavily worked side.
    margin=W*.5-abs(x)
    density[:]=.785-.23*np.exp(-margin/.61)-.21*np.exp(-margin/.08)+.027*np.sin(x*3.56)
    density+=.012*np.sin(x*15+np.sin(y*.192))+.008*np.sin(19*x+np.sin(y*.17))
    # Keep gouges and pressure blooms in the outer half-millimetre. Correlated with
    # the travel direction but not simply repeated along the slit edge.
    for side in (-1,1):
        a0=.06*np.sin(y*.48)+.032*np.cos(y*2.12+.9)
        bias=.35+.22*np.sin(y*.81+side*2)+.15*np.sin(y*.374)
        rail=17.24+a0*.27
        density-=clamp(.65-abs(side*x-rail)*7.5)*bias
        density-=clamp((side*x-16.83)*2.61)*(.113+.091*np.sin(y*1.91)+.052*np.cos(y*.28))
        wear+=clamp(.72-abs(side*x-17.389+.012*np.sin(y*.62))*15.25)*(.28+.21*np.sin(y*.764+side*2.44))
    # The far rebate carries amber stain in a band from the pressure
    # shoe. It deepens into a narrow line at the worn outer rim.
    density*=1.-.502*clamp((-x-12.44)*6)
    density-=clamp((-x-16.29)*2.7)*(.051+.027*np.cos(y*.98))
    # Variable area monaural trace. Paired outlines of the same signal.
    left,right=(W/2-b.TRACK[1]*1000,W/2-b.TRACK[0]*1000)
    lane=abs(x-(left+right)/2)
    peak=.09+.95*(.5+.5*np.sin(y*.46-1)*np.sin(y*.22))**1.27
    wave=.526+peak*(.351*np.sin(y*4.72+np.sin(.49*y))+.263*np.cos(y*13.27)+.161*np.sin(y*28.28)
                       +.11*np.cos(y*1.27)+.143*np.cos(y*16.13+.84)+rng.normal(0,.053,y.shape))
    wave=.53+.47*np.tanh((wave-.53)/.59)
    # Bilateral silver modulation, split in two along a fine opaque spine.
    # The channels have the same envelope, like the mono reference.
    silver=.032+.648*clamp(.5+(.457*wave-abs(lane-.559))*32)
    # Slight density variation left by the redeveloper. The central
    # modulation stays identical on the two sides of the recorded signal.
    silver*=.949+.063*np.sin(11.3*x+np.sin(.341*y))+.026*np.sin(36*x+.728*y)
    silver+=.031*clamp(.7+np.cos(17*x+y*.121))*clamp((lane-.66)*1.83)
    trace=(lane<1.405)
    density[:]=np.where(trace,silver,density)
    density[:,(lane[0]>1.31)&(lane[0]<1.383)]=.31
    # Narrow printer fall-off (NOT the projector mask). Inter-frame band is nearly opaque.
    u=x+1000*b.FX
    window[:]=clamp((11.11-abs(u))*9)
    v=abs(y%F-F*.5)
    mask=clamp((7.47-v)*9)
    density[:]=np.where(abs(u)<11.2,.009+mask*.98,density)
    density[:,(u[0]<-11.17)&(u[0]>-11.28)]=.055
    density+=rng.normal(0,.011,(h,w)).astype('f')
    # Rough oxidised-silver fringe close to the recorded area.
    density[:,(lane[0]>1.13)&(lane[0]<1.22)]+=.091
    # Contact with teeth is intermittent. Small dark cusps on the trailing edge.
    for side in (-1,1):
        centre=w*(.5+side*(.5-(b.PERF_EDGE+b.PERF_W*.5)/b.FILM_W))
        for i in range(4*LENGTH):
            j=(i+.5)*ROWS/4
            sx=rng.choice([-1,1])
            if rng.random()<.61:
                dapple(density,centre+sx*25,j-31,10,2.8,.025,rng.uniform(.29,.79),rng)
            if rng.random()<.44:
                dapple(density,centre+sx*39,j-24,8,8,.17,rng.uniform(.12,.54),rng)
                dapple(wear,centre+sx*40,j-23,4,5,.5,.28,rng)
    # A trail of little hooks where the emulsion has been nipped against the die,
    # and dark crescents hanging off the edge exposed to the operator.
    for k in range(30):
        j=rng.integers(0,4*LENGTH)
        centre=w*(1-(b.PERF_EDGE+b.PERF_W*.5)/b.FILM_W)
        x0=centre+41
        y0=(j+.5)*ROWS/4+23
        width=rng.uniform(4,13)
        for t in np.linspace(0,1,13):
            dx=t*width;dy=-9*t-8*t*t
            dapple(density,x0+dx,y0+dy,rng.uniform(.6,1.6),1.4,.026,.26*(1-t),rng)
    # Tiny grind marks at the die-cut edges. Some are in the thickness of the
    # backing, some bright where the emulsion has been lifted.
    for j in range(2*LENGTH):
        u=rng.uniform(.978*w,w-1)
        v=rng.uniform(0,h-1)
        r=rng.uniform(.97,3.14)
        dapple(density,u,v,r,r*1.84,.01,.69,rng)
        dapple(wear,u-1.5,v-.71*r,r*.72,r*.77,.81,.93,rng)
    # Lateral stock inscription in a two-millimetre lane.
    for start,col,label in ((.72,.968,'SAFETY FILM  ^'),(6.32,.972,'27  1'),(7.32,.969,'S 17  ^'),(9.03,.029,'S   17')):
        a0=int(start*ROWS)
        glyph=latent_type(label).T[::-1,::-1]
        p,q=glyph.shape
        a1=int(w*col-q/2)
        region=density[a0:a0+p,a1:a1+q]
        region[:]*=1-(.82+.055*np.sin(np.arange(p)[:,None]*.076)+rng.normal(0,.034,(p,q)))*glyph
    # Three base-colour scratches through the emulsion, one darker base scratch.
    for xx,brightness,phase,sw in [(-8.87,.33,8.,.022),(7.28,.53,6.,.034),(7.49,.18,3.,.021),(-2.1,-.40,1.,.046)]:
        centre=xx+.022*np.sin(y*.631+phase)+.021*np.sin(y*.125)
        span=clamp(.75+.61*np.sin(y*.095+phase)+.22*np.cos(y*2.42)+rng.normal(0,.29,y.shape))
        injury=clamp(1-abs(x-centre)/sw)*span
        if brightness>0:wear+=injury*brightness
        else:density+=injury*brightness
    # Abrasions restricted to the far edge and the upper surface of the track.
    for _ in range(PITS):
        xx=rng.choice([-1,1])*rng.uniform(12.6,17.41)
        j=rng.integers(0,h)
        length=rng.uniform(8,64)
        tilt=rng.uniform(-.19,.19)
        opacity=rng.uniform(.09,.43)
        for k in range(int(length)):
            dapple(density,w*(.5+xx/W)+k*tilt,j+k,1.62,1.45,.04,opacity*(1-k/length),rng)
    # Flecks, emulsion pits, a few larger irregular clumps.
    for i in range(GRAIN[0]):
        u=rng.uniform(0,w); v=rng.uniform(0,h)
        r=.48+6.5*rng.random()**6
        dapple(density,u,v,r*.8,r*rng.uniform(.52,1.5),.002,rng.uniform(.36,1.),rng)
        if r>4:
            dapple(density,u+r*.87,v-r*.78,r*.47,r*.69,.005,.88,rng)
            dapple(wear,u+r*.44,v+r*.87,r*.36,r*.26,.32,.68,rng)
    for i in range(GRAIN[1]):
        r=.52+2.73*rng.random()**7
        dapple(wear,rng.uniform(0,w),rng.uniform(0,h),r,r*.89,1,rng.uniform(.15,.75),rng)
    # Retracting teeth leave a burnished half moon and a short comma of
    # peeled gelatin. Each crescent follows the rounded KS shoulder.
    sec=np.random.default_rng(720)
    for side in (-1,1):
        centre=w*(.5+side*(.5-(b.PERF_EDGE+b.PERF_W*.5)/b.FILM_W))
        for j in range(4*LENGTH):
            if sec.random()<.28:continue
            y0=(j+.5)*ROWS/4
            sx=sec.choice([-1,1])
            radius=sec.uniform(16.5,19.2)
            off=sec.uniform(-.45,.79)
            span=sec.uniform(.45,1.74)
            pull=sec.uniform(.7,1.75)
            for k,angle in enumerate(np.linspace(off,off+span,40)):
                u=centre+sx*(28.3+radius*sin(angle))
                v=y0+15.35+radius*cos(angle)
                m=sin(k*pi/40)**1.47
                dapple(density,u,v,2.2*pull,2.4,.042,.29*m,sec)
                dapple(wear,u+sx*3.64,v+1.86,1.31,1.1,.56,.36*m,sec)
            if j%3==2:
                for i in range(sec.integers(4,13)):
                    dapple(density,centre+sx*sec.uniform(29,43),y0+sec.uniform(27,39),
                           sec.uniform(.57,2),sec.uniform(.6,2.2),.015,.61,sec)
    # A few discontinuous rail scratches, one splitting into a hook.
    for xx,phase,wide in [(-11.72,3.3,.055),(4.78,1.5,.040),(11.42,.52,.061)]:
        centre=xx+.037*np.sin(y*.16+phase)+.013*np.sin(y*.69)
        track=clamp(1.33-abs(x-centre)/wide)
        strength=clamp(.29+.56*np.sin(y*.047+phase)+.23*np.sin(y*.36)+sec.normal(0,.09,y.shape))
        density-=.327*track*strength
        wear+=clamp(1.-abs(x-centre-.061)/.043)*strength*.114
    for j in (3,5,6,9):
        x0=sec.uniform(.72,.94)*w
        y0=ROWS*(j+sec.random())
        for k in range(sec.integers(43,120)):
            u=x0-.18*k+.006*k*k
            dapple(wear,u,y0+k,sec.uniform(.68,1.44),1.37,.85,.62*(1.-k/121),sec)
            if k<35:dapple(wear,u-.45*k,y0+k,.97,1.,.37,.41*(1.-k/36),sec)
    for cx,cy,ang,reach in [(.891,7.48,-.77,2.53),(.813,4.18,.66,1.31),(.462,6.88,-.07,1.36),(.925,9.26,1.02,2.05)]:
        for z in range(72):
            x1=.011*z*reach
            y1=.22*reach*sin(z*.053)+.087*cos(z*.092)
            u=cx*w+(x1*cos(ang)-y1*sin(ang))*w/W
            v=cy*ROWS+(y1*cos(ang)+x1*sin(ang))*ROWS/F
            dapple(density,u,v,1.09,1.24,.013,.69*sin(pi*z/72)**.35,sec)
            if z<42:dapple(wear,u+1.27,v+.72,1.19,.73,.68,.31,sec)
    return pack('edge print and variable area',clamp(a))

def river():
    """Rain at Dyer's Siding. A moving train glints through the trees.
    Original upside-down positive. The screen and this cutaway share a
    subject and lens direction, drawn separately at their respective scales.
    """
    r=np.random.default_rng(PICTURE_SEED)
    w,h=CELL
    nx,ny=ATLAS
    a=np.ones((h*ny,w*nx,4),np.float32)
    v,u=np.ogrid[0:h,0:w]
    u=(1-2*(u+.5)/w).astype('f')
    v=(2*(v+.5)/h-1).astype('f')
    # Distant bank, mill and jetty. Fine branches break the double ridge.
    bank=-.47+.022*np.sin(u*4)+.004*np.sin(u*38)
    skyline=bank-.083-.014*np.sin(u*69)-.079*np.sin(u*8.1)**4
    for rate in (34,71,151,207,343,492,720):
        skyline+=r.uniform(.006,.021)*np.sin(u*rate+r.uniform(0,6))
    ridge=-.69+.09*np.cos(u*4.3)+.021*np.sin(u*27)+.009*np.sin(u*53)
    mill=np.zeros((h,w),'f')
    for j in range(5):
        e=-.41+j*.075
        roof=bank-.112-.045*clamp(1-abs(u-e)*18)
        mill=np.maximum(mill,clamp((v-roof)*120)*clamp((.041-abs(u-e))*141))
    for x0,y0,rad in ((-.099,-.815,.012),(-.324,-.723,.008),(.58,-.766,.006),(.393,-.665,.006)):
        mill=np.maximum(mill,clamp((v-y0)*191)*clamp((rad+.009*(v+.62)-abs(u-x0))*200+.7))
        mill=np.maximum(mill,clamp((.012-abs(v-y0-.024))*111)*clamp((rad+.011-abs(u-x0))*180))
    # A low bank of mist preserves the tonal steps behind the tree line.
    sky=.246+.079*np.cos(3.4*u)+.036*np.sin(22*v+.92*np.sin(5*u))
    sky*=1-.52*clamp((v-ridge)*28)
    sky*=1-.845*clamp((v-skyline)*121)
    sky=sky*(1.-.91*mill)+.008
    for x0 in (-.409,-.387,-.365,-.23,-.206,-.179,.565):
        sky+=.277*clamp((.007-abs(u-x0))*156)*clamp((.012-abs(v+.512))*120)
    # Wave phases integrated once, then rotated through integer cycles.
    # Oblique travel directions mix short shivers with large troughs.
    phases=[]
    y=1.1*np.log(1.5+v)+.061*u
    for j in range(25):
        k=r.uniform(21,86) if j<9 else r.uniform(104,306)
        theta=u*r.uniform(3.,k*.29)*r.choice([-1.,1.])+y*k+r.uniform(-pi,pi)
        amp=r.uniform(.13,.37)*(1 if j<9 else .58)
        phases.append((amp*np.sin(theta).astype('f'),amp*np.cos(theta).astype('f'),
                       int(round(sin(j*14.2)*k**.5))))
    for i in range(nx*ny):
        t=2*pi*i/(nx*ny)
        slope=np.zeros((h,w),'f')
        lateral=np.zeros_like(slope)
        for j,(st,ct,freq) in enumerate(phases):
            slope+=st*cos(freq*t)+ct*sin(freq*t)
            lateral+=(ct*cos(freq*t)-st*sin(freq*t))*(.64 if j%3 else -.83)
        glint=.484*sin(t-.63)
        # Bright facets drift and break apart in front of the train.
        dx=u-glint+.122*lateral+.097*slope+.042*v
        d=.18+.098*v
        flash=np.exp(-(dx/d)**2)
        sparkle=clamp(.24+.72*slope)**2
        brightness=.032+.015*slope+.119*sparkle+.038*np.cos(3.9*v)
        water=np.maximum(.013,brightness)+flash*(.162+sparkle*.979)
        banklit=sky+.41*np.exp(-((u-glint)/.205)**2-((v+.551)/.125)**2)
        for delta,size in ((0,.025),(-.061,.009),(.067,.008),(.109,.006),(-.088,.01)):
            banklit+=1.72*np.exp(-((u-glint-delta)/size)**2-((v+.53)/(1.35*size))**2)
        banklit*=1-.88*clamp((.013-abs(u-.174+.117*v))*87)
        shore=clamp((v-bank+.006*lateral)*74)
        img=banklit*(1.-shore)+water*shore
        # The sagging wire and its clamps pass in shallow focus. A streak
        # changes sides as the source crosses the face of the nearest post.
        slide=(u+1.74*t/pi+1.18+.025*v)%1.74
        sag=.16+.173*(slide-.81)**2
        img*=1.-.808*np.exp(-((v-sag)/.023)**2)
        for x0,wid in ((.197,.066),(1.07,.042)):
            width=wid+.016*clamp((.063-abs(v-sag))/.035)+.0017*np.sin(v*37)
            edge=abs(slide-x0)-width
            img*=1.-.971*clamp(.53-edge*25)
            img+=.033*np.exp(-((edge+.011)/.015)**2)*clamp(.5+(slide-x0)*(glint-u)*38)
        img*=.97-.165*u*u-.112*v*v
        # Subtle halation on silver, with an optical roll-off and toe.
        for axis in (0,1):
            img=.68*img+.16*(np.roll(img,1,axis)+np.roll(img,-1,axis))
        value=img/(.77+.61*img)+r.normal(0,.005,(h,w)).astype('f')
        hot=flash*shore+(1.-shore)*clamp(banklit-.13)
        d=a[i//nx*h:(i//nx+1)*h,i%nx*w:(i%nx+1)*w]
        d[:,:,0]=clamp(.794*value+hot*.087+.008)
        d[:,:,1]=clamp(.983*value+.009)
        d[:,:,2]=clamp(1.17*value+.016-hot*.081)
    return pack('Dyers siding | water positive',a)

def leaders():
    # Parked Academy leader above END on the same card. Read upside down from lamp.
    w,h=384,288
    y,x=np.mgrid[:h,:w].astype('f')
    radius=np.sqrt(((x-w/2)/w*1.445)**2+((y-h/2)/h)**2)
    a=np.ones((h*2,w,4),np.float32)
    for i,word in enumerate(('END','12')):
        plate=np.full((h,w),.834 if not i else .18,dtype='f')
        if i:
            plate[abs(radius-.414)<.007]=.025
            plate[abs(radius-.387)<.005]=.031
            plate[radius<.36]=.814
        glyph=letters(word,17 if i else 14,12 if i else 14)[:,::-1]
        yp,xp=glyph.shape
        plate[(h-yp)//2:(h-yp)//2+yp,(w-xp)//2:(w-xp)//2+xp]*=1-.96*glyph
        a[h*i:h*(i+1),:,:3]=plate[:,:,None]*[.9,.83,.62]
    return pack('Academy twelve and tail',a)

def tape():
    # R = dirt and raised air pockets. G = local diffuse reflectance and yellow cast.
    # B = tape and lap edges. Wavy brittle glue squeezed into the hand-cut butt joint.
    r=np.random.default_rng(GLUE_SEED)
    a=np.zeros((GLUE_L,GLUE_W,4),'f')
    a[:,:,3]=1.
    h,w=a.shape[:2]
    y,x=np.ogrid[0:h,0:w]
    span=F*GLUE_RANGE
    yy=(y+.5-h/2)*span/h
    dx=(x+.5-w/2)*W/w
    seam=.012*dx+.026*np.sin(2.8*dx)+r.normal(0,.023,(1,w))
    cut=abs(yy-(.005*dx+.005*np.sin(1.76*dx)+.132*seam))
    dist=abs(yy+dx*.03492-.08)-9.45
    dirty,foam,mask=[a[:,:,j] for j in range(3)]
    mask[:]=clamp(.5-dist*23)
    foam[:]=mask*(.024+r.normal(.007,.009,(h,w)))
    dirty[:]=.89*clamp((.19-abs(dist))*7)
    gum=.68+.17*np.sin(dx*1.85+.085)+.11*np.cos(dx*6.82)+.06*np.sin(dx*22.52)
    dirty[:]+=clamp((.116-cut)*22)*(.9+.1*gum)
    foam[:]+=clamp((.071+.031*gum-cut)*16)*gum*.84+.078*clamp((.31-cut)*4)
    foam[:]+=clamp((.14-abs(dist+.02))*11)*.54
    for _ in range(420):
        u=r.uniform(0,w)
        v=r.choice([-1,1])*(9.45+r.normal(0,.123))*h/span+h/2-.03492*(u-w/2)*W/w*h/span
        rr=r.uniform(.87,5)
        dapple(dirty,u,v,rr*1.89,rr,.94,.64,r)
    for _ in range(65):
        u=r.uniform(0,w)
        v=r.uniform(85,h-85)
        rr=r.uniform(.58,3.7)
        dapple(foam,u,v,rr*2,rr,.9,.61,r)
    for u,v in ((w*.832,h*.636),(w*.227,h*.39)):
        for _ in range(24):
            dapple(foam,u+r.normal(0,6.),v+r.normal(0,3.),r.uniform(.94,8.9),r.uniform(1.,5.5),.87,.31,r)
        dapple(dirty,u+4,v-1,6,8,.95,.89,r)
    # Trapped lines of air at the overlap. These are adjacent to the splice only.
    for j in range(7):
        u=r.uniform(w*.1,w*.92)
        v=r.uniform(h*.39,h*.63)
        for k in range(r.integers(21,71)):
            dapple(foam,u+k,v+.12*k+.48*np.sin(.34*k),1.75,1.27,.583,r.uniform(.17,.45),r)
    # Skin oil from pinching the repaired rebate between two fingers.
    # Only ridges which made contact with the fresh tape retain dust.
    for xc,yc,angle,spread in [(13.6,3.85,.48,4.5),(-13.62,-3.94,-.66,3.6)]:
        xx=(dx-xc)*cos(angle)+(yy-yc)*sin(angle)
        vv=-(dx-xc)*sin(angle)+(yy-yc)*cos(angle)
        rad=np.hypot(xx+.071*vv*vv-.11*np.sin(vv*1.45),vv*.715+.09*np.cos(1.12*xx))
        ring=clamp((np.cos(rad*16+.23*np.sin(2.6*vv))-.18)*2.)
        film=clamp(1.-(xx/spread)**2-(vv/(spread*1.36))**2)
        smudge=film*ring*mask*clamp(.52+r.normal(0,.18,(h,w))+.27*np.cos(xx*4.23+vv))
        dirty+=smudge*.15
        foam+=smudge*.136
    # Trapped air, approximately 1.5 mm across. A bright crescent on
    # the upper face and an oily skirt where gum was squeezed out.
    dx1=dx-7.92
    dy1=(yy-3.82)+dx1*.29
    rsq=(dx1/.77)**2+(dy1/.55)**2
    rsq+=.075*np.cos(9*dx1+3*dy1)+.039*np.sin(13*dy1)
    foam+=clamp(1-rsq)*.098+clamp(.66-abs(rsq-.90)*1.8)*clamp(.38-.76*dy1)
    dirty+=clamp(.8-abs(rsq-1.23)*1.87)*clamp(.49+.59*dy1)
    # Fine ochre haze and brittle tips on the untrimmed adhesive.
    residue=clamp(1.-abs(dist))**2*clamp(.74+.21*np.cos(6.*dx)+r.normal(0,.18,(h,w)))
    variation=clamp(.723+.146*np.sin(dx*4.16+yy*.217)+.173*np.cos(dx*1.71)+r.normal(0,.087,(h,w)))
    foam*=1.-clamp((.46-abs(dist))*4.)*(1.-.76*variation)
    dirty+=residue*.25
    foam+=residue*.056
    mask[:]=np.maximum(mask,.56*residue)
    # Tension pulls a few tiny cracks out from stretched corners.
    for pos,edge,corner in ((-2.375,1,1),(-7.125,1,-1),(2.375,-1,1),(7.125,1,1)):
        for z in range(2):
            for k in range(25-z*10):
                x1=edge*14.08+corner*(1.0+.018*k+.065*sin(k*.35+z))
                y1=pos+1.04+.031*k-.0012*z*k*k
                u=(x1/W+.5)*w
                v=(y1/span+.5)*h
                dapple(dirty,u,v,1.42,1.35,.94,.85*(1-k/25),r)
                dapple(foam,u-1,v+1,1.35,1.31,.85,.55*(1-k/26),r)
    return pack('butt splice tape',clamp(a))

def grain_plate():
    """The moving top coat. R = polished grain, G = developed dirt and
    snagged lint, B = burnishing and tiny abrasions. Periods of 5 and 12
    film frames on the two plates keep neighbouring marks independent."""
    r=np.random.default_rng(86713)
    w,h=1456,3950
    layers=np.ones((h,w,4),'f')
    grain,dirt,polish=[layers[:,:,j] for j in range(3)]
    # Coarse, broken matte finish, and fine grooves from gate pressure.
    grain[:]=r.normal(.5,.126,(h,w)).astype('f')
    for n,size,gain in ((24,7,.044),(10,22,.062),(3,2,.072)):
        v=r.normal(0,gain,(h//n+1,w//size+1)).astype('f')
        v=v.repeat(n,0).repeat(size,1)[:h,:w]
        for axis,step in ((0,n),(1,size)):
            for shift in (max(1,step//4),max(1,step//9),1):
                v=.5*v+.25*(np.roll(v,shift,axis)+np.roll(v,-shift,axis))
        grain+=v
    dirt[:]=0.
    polish[:]=.48
    x=((np.arange(w,dtype='f')+.5)/w-.5)*W
    lanes=.21+.77*clamp((abs(x)-12.58)*.55)
    slit=np.arange(h,dtype='f')[:,None]
    for dy,size,sigma in ((64,2,.11),(151,1,.173),(31,1,.083)):
        stripes=r.normal(0,sigma,(h//dy+2,w//size+1)).astype('f').repeat(size,1)[:,:w]
        j=(slit/dy).astype(int)[:,0]; fr=slit/dy-j[:,None]
        polish+=lanes*(stripes[j]*(1.-fr)+stripes[j+1]*fr)
    # Traces of oxidized gelatin and trapped fibres, often next to a hole.
    for i in range(212):
        x0=r.uniform(.01,.99)*w
        if i%2:x0=w*(1.-r.uniform(.006,.16))
        y0=r.uniform(0,h)
        rad=.9+6.5*r.random()**2
        for j in range(r.integers(3,11)):
            dapple(dirt,x0+r.normal(0,rad*.58),y0+r.normal(0,rad*.56),
                   rad*r.uniform(.18,.65),rad*r.uniform(.1,.61),1.,r.uniform(.35,.92),r)
        if i%8==0:
            dx=r.uniform(-.46,.58);dy=r.choice([-1,1])
            length=r.uniform(16,51)
            for k in range(round(length)):
                dapple(dirt,x0+dx*k+.007*k*k,y0+dy*k+.47*sin(.35*k),
                       1.25,.96,.89,.76*(1.-k/length),r)
    for _ in range(1200):
        dapple(dirt,r.uniform(0,w),r.uniform(0,h),r.uniform(.7,1.7),r.uniform(.5,2.),.88,r.uniform(.15,.74),r)
    return pack('rail polish • dust in gelatin',clamp(layers))

def plates():
    return (stock(),river(),leaders(),tape(),grain_plate())
