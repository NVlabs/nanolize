"""RAIN AT DYER'S SIDING • the stranded changeover.

Only the 1.85 matte and its return lamp live in the room. The smaller picture is
drawn into two packed contact sheets at build time, then read by a stepped
material action. No external footage, handlers, or startup scripts.
The optical path in picture space is water -> positive -> wear -> fixed gate.
All drawing coordinates are fractions from TOP LEFT as seen by the operator.

For the next pass, adjust WHITE_RADIANCE to change the whole projected
image and RETURN_WATTS to change only the light bounced into the house.
water(), fence(), and twilight() make the moving image. expose() collects
the optical events on one piece of film. gate_map() never moves. The two
actions are authored at global g and shifted for each shot by b.story().
"""
from concurrent.futures import ThreadPoolExecutor
from math import pi, sin, cos
import numpy as np
import bpy
import base as b

# House and optical controls
WHITE_RADIANCE = 11.24
RETURN_WATTS = 300.0
LAMP_Y = 23.32
ARC_RGB = (.86, .955, 1.)
OLD_STOCK = (1., .68, .401)
STOCK_CURVE = ((0,(.46,.74,.97)),(.28,(.57,.86,.96)),(.54,(.86,.96,.92)),
               (.79,(1.,.877,.68)),(.927,(.97,.953,.903)),(1,ARC_RGB))
ASPECT = b.SCREEN_W / b.SCREEN_H
SEED = 781006
TILES = 5
W, H = 800, 432                  # about 790 x 425 in S4 at 4K
BUILD_WORKERS = 4
FIRST = b.OFFSETS["S4"] + 1

# Original photography, with the pool measured in units of six metres
SPECTRUM_SEED = 71845
POOL_SIZE = (2.64, 1.29)
NX, NZ = 640, 384
ORIGINAL_SHUTTER = .5
GLOSS_WIDTH = .058
PICTURE_GAIN = 1.59
POSTS = ((.82, .0158, .054, -.019), (1.66, .01555, .078, .012))
BANK_LIGHTS = ((-.166,.013,.005,.009),(-.139,.007,.007,.023),
               (-.121,.001,.009,.062),(-.092,-.006,.008,.011),(-.076,.002,.008,.085),
               (-.056,.006,.008,.035),(-.031,-.001,.006,.031),(-.007,0,.01,.34),
               (.012,.002,.011,3.26),(.015,-.032,.005,.095),(.063,.01,.005,.037))

# Physical print. Scratch triples give x, first frame and last frame.
CUE = (.935, .165, .1145)
CUE_GAPS = (2.16, 1.98, 2.27, 2.075)
CUE_FRAMES = len(CUE_GAPS)
SPLICE = b.PICTURE_END - 3
LEADER = b.END_FLASH + 3
CUTS = ((.157, 434, 461), (.728, 448, 480))
CUT_ROWS = 6
CUT_START = min(c[1] for c in CUTS)
CUT_LAST = max(c[2] for c in CUTS)
BASE_WEAR = ((.362, 433, 440), (.636, 438, 454), (.879, 450, 470))
DIRT = (349, 357, 380, 383, 404, 421, 427, 434, 436, 449, 453, 455)
PATCHES = ((468,.23), (472,.80), (474,.61), (479,.36))
# Vertical scores bunch at tracks left by grit. Sparse in the middle.
TAIL_TRACKS = (.042,.069,.075,.079,.091,.093,.099,.110,.128,.136,.149,.181,
               .261,.265,.301,.368,.577,.694,.721,.734,.821,.825,.862,.886,
               .936,.939,.953,.966)
DUST_AT_STOP = ((.082,.035,11),(.687,.017,8),(.921,.027,5))
MAX_SCUFFS = 24
MAX_GRIT = 58
END_CHIPS = 46
TORN_EDGE_GRIT = 44
DENSE_PINHOLES = 18
SOUND_PITCH = .00635
SOUND_RADIUS = .0006


def grid(w,h):
    return ((np.arange(w,dtype='f')+.5)/w)[None,:], ((np.arange(h,dtype='f')+.5)/h)[:,None]


def smooth(t):
    k = np.clip(t,0,1)
    return k*k*(3.-2.*k)


def soften(a, steps=(1,)):
    # Optical blur with extra border pixels to prevent edge wrapping.
    pad = sum(steps)
    a = np.pad(a,pad,mode='edge')
    for k in steps:
        a=.5*a+.25*(np.roll(a,-k,0)+np.roll(a,k,0))
        a=.5*a+.25*(np.roll(a,-k,1)+np.roll(a,k,1))
    return a[pad:-pad,pad:-pad]


def weave(g, x, y, rng):
    flutter = {SPLICE-1:.026, SPLICE:-.141, SPLICE+1:.041, SPLICE+2:-.012}
    dx=.00148*sin(g*.31)+rng.normal(0,.00041)+(.008 if g==SPLICE else 0.)
    return x+dx, y+.0013*cos(g*.63)+rng.normal(0,.00195)+flutter.get(g,0)


def spectrum():
    """Wind ripples in deep water. Positive frequencies mostly run away
    from us. Return complex amplitudes and dispersion frequencies."""
    Lx,Lz=POOL_SIZE
    rng = np.random.default_rng(SPECTRUM_SEED)
    kx=np.fft.fftfreq(NX,Lx/NX)[None,:]
    kz=np.fft.fftfreq(NZ,Lz/NZ)[:,None]
    k=np.maximum(.01,np.sqrt(kx**2+kz**2))
    # Wind blowing obliquely. Longer waves cross the fine capillary train.
    sigma = np.exp(-.5*((kx+.13*kz)/(1.+.145*k))**2)
    sigma += .28*np.exp(-.5*((kx-.25*kz)/(1.+.40*k))**2)
    amp = sigma*np.exp(-(8./k)**2-(k/122.)**2)/k**1.027
    # Signed travel, some reflected wave trains
    amp *= np.where(kz>0,1,.62)
    phase = rng.standard_normal(k.shape)+1j*rng.standard_normal(k.shape)
    h=amp*phase
    h *= NX*NZ / np.sqrt((abs(h)**2).sum()/2)
    # pack perpendicular and along-wind slopes into one transform
    coeff=h*kz/k
    cross=h*kx/k
    return coeff, cross, -1j*np.sqrt((2*pi*9.81/6.)*k)


def waves(t,x,y,spec):
    """View the water in perspective. Return slope at every screen pixel."""
    coeff,cross,omega=spec
    spin=np.exp(t*omega)
    slope=coeff*spin
    across=cross*spin
    # even conjugates to grab 2 real arrays via one inverse FFT
    z=.5*(slope+1j*across+np.conj(np.roll(np.flip(slope-1j*across,(0,1)),(1,1),axis=(0,1))))
    field=np.fft.ifft2(z).astype('complex64')
    # sample from end of platform
    dist=1/np.maximum(y+.33,.51)
    u=((x-.5)*dist+.048*t+.85)*(NX/POOL_SIZE[0])
    v=(dist-.704)*(NZ/POOL_SIZE[1])
    i=np.floor(u).astype(np.int32); j=np.floor(v).astype(np.int32)
    fx=u-i.astype('f'); fy=v-j.astype('f')
    i%=NX; j%=NZ
    i1=(i+1)%NX; j1=(j+1)%NZ
    s=((field[j,i]*(1-fx)+field[j,i1]*fx)*(1-fy)
       +(field[j1,i]*(1-fx)+field[j1,i1]*fx)*fy)
    drips(t,u,v,s,H-len(y))
    return s.real, s.imag


# A few drops fall from the bridge and break the reflected light. Time in
# seconds and position in the same horizontal plane as the wave spectrum.
DROPS = ((-.28,.586,.916,.67),(.32,.739,.868,1.),(.41,.752,.890,.44),
         (1.51,.861,.974,.87),(2.14,.966,1.131,.53),(2.83,1.12,.891,.92),
         (3.14,1.207,.872,.56),(4.01,1.29,1.049,.96))


def drips(t,u,v,field,skip):
    """Short trains of capillary waves on a tilted surface. Distort the
    normals before evaluating the light, so the crests can go into shadow."""
    for onset,x0,z0,amp in DROPS:
        age=t-onset
        if not 0.<age<1.13:
            continue
        # Work in metres only in the immediate vicinity of the impact.
        px=(x0-.85-.048*t)/z0+.5
        py=1./z0-.33
        area=np.s_[max(0,int(H*(py-.21))-skip):int(H*(py+.21))-skip,
                   max(0,int(W*(px-.14))):int(W*(px+.14))]
        dv=6*(v[area[0]]*(POOL_SIZE[1]/NZ)+.704-z0)
        du=6*(u[area]*(POOL_SIZE[0]/NX)-x0)
        radius=np.sqrt(du*du+dv*dv+.000005)
        front=radius-.335*age
        damping=smooth(age*13.)*smooth((1.13-age)*1.13)
        gradient=np.sin(120*front-10*age)*np.exp(-(front/(.046+.027*age))**2)
        gradient*=amp*.26*damping/(radius+.041)
        field.real[area]+=gradient*dv
        field.imag[area]+=gradient*du*.58


def twilight(t,x,y,source):
    """Passing pools of silver seen through rain on the far bank."""
    dx=x-source
    z=x+t*.026
    glow=np.exp(-(dx/.164)**2)
    # A low silhouette under the last of the sky, drifting more slowly
    # than the fence. Break it with the reflection of the nearer train.
    cut=.087+.016*np.sin(13*z)+.007*np.sin(61*z)+.003*np.sin(150*z)
    cut-=.055*smooth((.083-abs(z-.324))/.019)
    cut-=.024*smooth((.042-abs(z-.876))/.017)
    sky=smooth((cut-y+.024)/.062)
    bank=.0011+.008*sky*(.64+.41*np.cos(9*z-2))
    bank+=.022*glow*np.exp(-((y-.171)/.143)**2)
    ridge=.205+.012*np.sin(13*z)+.003*np.cos(129*z)+.007*np.sin(35*z)
    band=smooth((y-ridge)/.024)*smooth((.244-y-.009*np.cos(34*z))/.027)
    bank+=.029*np.exp(-(dx/.149)**2)*band
    # Uneven bays, a single headlamp and the halo in the rain.
    bokeh=.00021
    row=.171+.021*source+.0024*sin(t*5.)
    for u,v,r,B in BANK_LIGHTS:
        r*=1.01+.073*cos(t*2+u*13)
        d=((dx-u)/r)**2+((y-row-v-.05*u)/(r*ASPECT))**2
        bokeh+=B*(smooth((1.48-d)/1.13)+.10*np.exp(-d*.219))
    upright=np.ones_like(y+x)
    for j,w,slope in ((.215,.016,-.104),(.294,.008,.021),(.49,.028,-.13),
                      (.71,.019,.020),(.765,.011,-.137),(.794,.005,-.169)):
        upright*=1.-.96*np.exp(-((z-j-slope*(y-.05))/w)**2)
    bank+=bokeh
    bank*=.036+upright*.964
    return bank+.00064


def glint(t):
    # Reflected source crosses the fence twice as the tracking shot closes.
    return .18+t*.122+.021*sin(t*1.9)


def reflection(t,x,y,spec):
    dx=x-glint(t)
    a,c=waves(t,x,y,spec)
    # The wake turns obliquely across the reflected light. Broad scattered
    # glow below a narrow core. Only facets at the right angle catch it.
    wake=y-.54+.19*dx+.076*sin(t*1.77)-.035*np.sin(9*x+1.8*t)
    a+=.21*np.exp(-(wake/.132)**2)*np.cos(wake*92+5*t)
    d=dx+c*(.175+.275*y)+.014*a+.084*(y-.46)
    h=(y-.34)*1.90+a
    light=np.exp(-((d/(GLOSS_WIDTH+.026*y))**2+((h-.04)/.492)**2))
    sky=.009*np.exp(-((h-.22)/.54)**2)
    halo=np.exp(-((d/.27)**2+((h-.01)/.81)**2))
    return .0009 + sky + halo*.067 + light*1.93, a


def water(g,x,y,spec):
    # Integrate the moving facets across a 180 degree shutter on the
    # imaginary film camera. Two time samples by Gaussian quadrature.
    t=(g-FIRST)/b.FPS
    offset=ORIGINAL_SHUTTER/(2*b.FPS*3**.5)
    # Exclude sky pixels from water sampling, keeping a margin for defocus
    # and for the horizon displaced by the waves at the join.
    first,end=np.searchsorted(y[:,0],[.216,.378])
    surface=y[first:]
    r0,a0=reflection(t-offset,x,surface,spec)
    r1,a1=reflection(t+offset,x,surface,spec)
    refl=(r0+r1)*.5
    a=(a0+a1)*.5
    z=x+.019*t
    horizon=.279+.036*x+.007*np.sin(z*11)+.003*np.cos(z*84)
    overlap=end-first
    edge=smooth((surface[:overlap]-horizon+.004*a[:overlap])/.050)
    # Long lens: focus is on the middle of the pool
    far=smooth((.497-surface)/.23)
    near=smooth((surface-.642)/.39)
    soft=soften(refl,(1,2,3))
    refl += (.70*far+.79*near)*(soft-refl)
    sky=twilight(t,x,y[:end],glint(t))
    refl[:overlap]=sky[first:]*(1-edge)+refl[:overlap]*edge
    return np.concatenate((sky[:first],refl))


def fence(a,g,x,y):
    """Two uprights carrying the last sag of wire along the track."""
    t=g-FIRST
    u=x+.0157*t
    line=.614-.14*u+.022*np.sin(3.73*(u-.82))
    wire=y-line-.0034*np.sin(u*18)*np.sin(u*5)
    a*=1.-.966*np.exp(-(wire/.017)**2)
    # Moisture catches the travelling light in the low spot.
    a+=.013*np.exp(-((wire-.008)/.011)**2)*np.exp(-((x-glint(t/b.FPS))/.22)**2)
    for p,speed,width,tilt in POSTS:
        d=x-p+speed*t+tilt*(y-.5)
        bolt=y-(.614-.14*p)
        lump=smooth((.044-abs(bolt))/.038)
        # The rain-wet side turned towards the passing source takes a soft
        # streak. Its direction reverses as the source goes behind the post.
        angle=glint(t/b.FPS)-p+speed*t
        side=smooth(.5+angle*3.1)
        rough=.0020*np.sin(19*y+p*7)+.00079*np.sin(51*y)
        half=width*.56+.009*lump+rough
        profile=abs(d)-half
        rim=smooth(.5+60*d)*side+smooth(.5-60*d)*(1.-side)
        patch=.57+.24*np.cos(21*y+p*2)+.145*np.sin(44*y)+.048*np.sin(128*y)
        patch*=1.-.84*smooth((.036-abs(bolt))/.026)
        gloss=np.exp(-((profile+.014+.0021*np.sin(31*y+p))/.0083)**2)
        face=.00113+rim*(.00111+.0186*gloss*patch)
        a=face+(a-face)*smooth((profile+.019)/.038)
    return a


def irregular(rng, k, phase):
    """Continuous irregularity round one circumference."""
    noise=rng.standard_normal(k+1)
    noise[-1]=noise[0]
    return np.interp(phase,np.linspace(-pi,pi,k+1),noise).astype('f')


def cue_mark(a, g, x, y, rng):
    """The tool has cut right through in places. Leave a short gap where
    its point skipped, a little comb of loose flakes on the outside."""
    u,v,d = CUE
    rows,cols=slice(0,H//3),slice(int(.86*W),W)
    a=a[rows,cols]
    dx,dy=x[:,cols]-u,(y[rows]-v)/ASPECT
    angle=np.arctan2(dy,dx)
    dist=np.sqrt(dx*dx+dy*dy)-d/2
    j=g-(b.CUE1 if g<b.CUE2 else b.CUE2)
    dist+=.00069*irregular(rng,12,angle)+.00033*irregular(rng,83,angle)
    pressure=.51*irregular(rng,9,angle)+.27*irregular(rng,57,angle)
    flakes=rng.standard_normal(a.shape,dtype='f')
    radius=np.maximum(.00076,.00169*(1.+pressure))+.00051*flakes
    # Less loose emulsion on the tightly masked side. Keep the nominal
    # centre line of the tool, sacrificing only its outer swarf.
    right=smooth((.75-abs(angle))/.54)
    radius*=1.-.27*right
    nib=smooth((radius-abs(dist)+.00044)/.00105)
    edge=smooth((radius-dist+.0021)/.002)*smooth((dist-.001)/.0017)
    pressure=smooth((.14+pressure)*2.2)
    cut=nib*(.34+.51*pressure+.19*np.clip(flakes,-1,1))
    cut+=.38*edge*smooth(flakes-.12)
    # Flakes lifted outside the main groove, heavier on the entry side.
    lip=smooth(1.-abs(dist-.0042)/.0041)
    chip=smooth(.87*irregular(rng,97,angle)+.76*flakes-1.21)
    cut+=.33*lip*chip*smooth((angle-.69)*3.)
    cut*=1.-right*smooth((dist-.00073)/.00148)
    cut*=smooth((abs(angle-CUE_GAPS[j])-.10+flakes*.026)/.187)
    a*=1.-.85*smooth((.006-abs(dist))/.002)
    a+=(.929-a)*np.minimum(1,cut)


def fleck(a, u,v, size, tone, rng):
    """Dirt clings in asymmetric little clusters across a few millimetres."""
    h,w=a.shape
    ix,iy=int(u*w),int(v*h)
    r=int(2.6*size)+2
    l,t=max(0,ix-r),max(0,iy-r)
    frag=a[t:max(0,iy+r),l:max(0,ix+r)]
    if not frag.size:
        return
    j,i=np.ogrid[:frag.shape[0],:frag.shape[1]]
    x,y=i+l-u*w,j+t-v*h
    angle=rng.uniform(-pi,pi)
    d1=x*cos(angle)+y*sin(angle)
    d2=(-x*sin(angle)+y*cos(angle))*rng.uniform(.46,1.4)
    rr=irregular(rng,12,np.arctan2(d2,d1))
    rr+=.48*rng.standard_normal(frag.shape,dtype='f')
    dist=np.hypot(d1,d2)-size*(1.+.29*rr)
    frag+=(tone-frag)*smooth(.45-dist/.8)


# Four lint fragments carried on different pieces of film. Coordinates are
# local to a single frame. The one long strand on the stop stays separate.
LINT = {436:(.62,.342, 13.,-18.,-13.),453:(.80,.662,-29.,16.,12.),
        464:(.094,.717,21.,-31.,-16.),476:(.830,.267,7.,35.,-19.)}


def lint(a,g,rng):
    u,v,dx,dy,bend=LINT[g]
    x0,y0=round(u*W),round(v*H)
    q=a[y0-50:y0+50,x0-50:x0+50]
    x,y=grid(100,100)
    x,y=100*x-50,100*y-50
    d=np.full_like(q,4096.)
    angle=np.arctan2(dy,dx)
    for t in np.linspace(0.,1.,72):
        offset=(sin(pi*t)+.075*sin(3*pi*t))*bend
        i,j=t*dx-sin(angle)*offset,t*dy+cos(angle)*offset
        w=.61+.89*(1.-t)+rng.uniform(-.16,.17)
        d=np.minimum(d,((x-i)**2+(y-j)**2)/w**2)
    q*=1.-.992*smooth(1.32-.72*d)
    for k in range(4):
        fleck(a,rng.normal(u,.003),rng.normal(v,.005),rng.uniform(.75,2.8),.0003,rng)


def dirt(a,g,rng):
    if g in DIRT:
        i=DIRT.index(g)
        # Keep opaque specks legible against silver, the two pinpricks
        # against denser stock. Small satellites break off the main chip.
        tone=.59 if i in (3,8) else .0002
        for j in range(8):
            u,v=rng.uniform(.12,.88),rng.uniform(.31,.88)
            p,q=round(u*W),round(v*H)
            grey=a[q-5:q+6,p-5:p+6].mean()
            if (tone<.1 and grey>.064) or (tone>.1 and grey<.028):
                break
        size=rng.uniform(3.4,5.65)
        for j in range(5):
            fleck(a,u,v,size/(1+j),tone,rng)
            u+=rng.normal(0,.009)
            v+=rng.normal(0,.016)
    # Handling of the very end leaves grit, mostly along the rails.
    rate=np.clip((g-b.CUE2-CUE_FRAMES+1)/23,0,1)
    if g>=LEADER:
        rate*=.33  # the scored base has its own clumps of dirt
    for _ in range(int(MAX_GRIT*rate)):
        u=rng.random()
        if rng.random()<.65:
            u=rng.choice((.109,.178,.267,.671,.826))+rng.normal(0,.032)
        size=rng.exponential(.67)+.36
        tone=.001 if rng.random()<.61 or g==b.END_FLASH else rng.uniform(.17,.7)
        fleck(a,u,rng.random(),size,tone,rng)
    if g in LINT:
        lint(a,g,rng)


def score(g,x,y,u,start,end,rng,width):
    """Intermittent pressure along a longitudinal abrasion. The trace runs
    some way down the film before the edge of the sprocket lets it go."""
    distance=(g-start)+(y-.5)*b.APERTURE[1]/b.FRAME_PITCH
    drift=.00141*np.sin(.37*distance+u*61)+.00044*np.sin(2.63*distance)
    chatter=rng.normal(0,.00014,y.shape).astype('f')
    d=x-u-drift+chatter
    strength=smooth(.56+.44*np.sin(distance*3.52)+.37*np.cos(distance*.85)+.11*np.sin(y*23))
    if g==start:
        strength*=smooth((y-.22)*9)
    if g==end:
        strength*=smooth((.73-y)*6)
    w=width*(.62+.42*strength)
    return smooth((w-abs(d)+.00046)/.0012)*(.22+.78*strength)


def dye_cuts(g):
    """Reserve a small strip in sheet 2 for each frame of exposed green dye.
    Keep the full horizontal resolution. The scratches run almost vertically.
    """
    rng=np.random.default_rng(SEED+g)
    x,y=weave(g,*grid(W,H//CUT_ROWS),rng)
    ink=np.zeros((len(y),W),dtype='f')
    for j,(u,start,end) in enumerate(CUTS):
        if start<=g<=end:
            s=score(g,x,y,u,start,end,rng,.00129 if not j else .00141)
            strength=.76+.21*rng.standard_normal(y.shape,dtype='f')
            strength*=.23+.77*smooth(.49+.384*np.cos(7*y+g*1.737+j*4.8))
            ink+=s*strength
    return np.clip(ink,0,1)


def scratches(a,g,x,y,rng):
    for u,start,end in BASE_WEAR:
        if start<=g<=end:
            s=score(g,x,y,u,start,end,rng,.00225)
            a*=1-s*rng.uniform(.88,.99)
            a+=.011*np.roll(s,2,1)
    # Lighter scuffs and short stray incisions enter in little groups.
    if g<b.CUE2+CUE_FRAMES:
        return
    scale=min(1.,(g-b.CUE2-CUE_FRAMES+1)/25)
    if g>=LEADER:
        scale*=.38
    for j in range(int(MAX_SCUFFS*scale)):
        u=rng.choice((.056,.138,.321,.755,.919))+rng.normal(0,.018)
        l=int(u*W)
        cols=slice(max(l-13,0),max(l+13,0))
        d=y-rng.random()
        bend=rng.uniform(-.015,.014) if j%6 else rng.uniform(-.035,.035)
        trace=x[:,cols]-u+d*bend+.00046*np.sin(y*12)+.005*d*d
        trace+=rng.standard_normal(y.shape,dtype='f')*.00021
        s=smooth((rng.uniform(.00057,.00148)-abs(trace))/.001)
        s*=smooth((rng.uniform(.052,.44)-abs(d))*12)
        s*=.77+.23*np.sin(y*rng.uniform(13,43)+j)
        s*=np.clip(.84+rng.normal(0,.19,y.shape),.02,1.)
        if j%5==3:
            # A second, paler score runs beside the groove and tails off.
            s+=.45*np.roll(s,4,1)*smooth(.5-3*d)
        old=a[:,cols]
        tone=.002 if g>=LEADER else rng.uniform(.061,.49)
        old+=(tone-old)*s*rng.uniform(.46,.89)


def splice(a,x,y,rng):
    """With an old repair in the trap the frame lurches and shows the join."""
    burr=rng.normal(0,.0013,x.shape).astype('f')
    dist=y-.061-.019*x-.0018*np.sin(29*x)+burr+.003*smooth((x-.189)*76)
    seam=smooth((.014-abs(dist))/.004)
    # Overlap of cemented stock, intermittent clear lip, two caught chips.
    a*=1.-.68*smooth((.019-dist)/.006)
    a*=1.-.94*seam
    # A few areas of clear stock, a few lifted and blocked by dirt.
    rough=np.interp(x,np.linspace(0,1,44),rng.standard_normal(44))
    glue=np.clip(.54+.45*np.sin(x*17)+.27*rough,.0,1.)
    width=.00135+.0029*glue
    lip=(.04+.33*glue**2)*rng.uniform(.36,1.18,x.shape)
    a+=lip*smooth((width-abs(dist-.016+.00088*rough))/.00195)
    a*=1.-.97*smooth((.007-abs(dist-.015))/.003)*smooth((.054-abs(x-.67))/.015)
    for u,size,count in ((.199,2.45,8),(.622,1.31,3)):
        for j in range(count):
            fleck(a,rng.normal(u,.011),rng.normal(.211+u*.021,.006),rng.uniform(.8,size),.211,rng)


def mottling(rng,n,m,slant=0):
    """Interpolated patches of uneven optical density."""
    x,y=grid(W,H)
    u,v=x*n,y*m
    if slant:
        u,v=(u+slant*(y-.45)*n)%n,(v-.45*slant*(x-.55)*m)%m
    i,j=u.astype(int),v.astype(int)
    t,s=smooth(u-i.astype('f')),smooth(v-j.astype('f'))
    a=rng.standard_normal((m+1,n+1),dtype='f')
    if slant:
        # Tilt the fine emulsion layers relative to the large patches.
        i=np.clip(i,0,n-1)
        j=np.clip(j,0,m-1)
        return (1-s)*(a[j,i]*(1-t)+a[j,i+1]*t)+s*(a[j+1,i]*(1-t)+a[j+1,i+1]*t)
    v0=a[:,i[0]]*(1-t)+a[:,i[0]+1]*t
    return v0[j[:,0],:]*(1-s)+v0[j[:,0]+1,:]*s


def end_flash(x,y,rng):
    """One rough lab slug. Draw the block letters from cut shapes."""
    x=x+.0008*mottling(rng,94,38)+.00051*rng.standard_normal((H,W),dtype='f')
    y=y-.018*(x-.5)+.0011*mottling(rng,112,70)+.001*rng.standard_normal((H,W),dtype='f')
    # Slight misalignment between the three punches, hand-cleaned burrs.
    y+=.012*smooth((x-.42)*70)-.017*smooth((x-.60)*70)
    v=(y-.268)/.444
    u=(x-.20+(.007-.008*smooth((x-.38)*18))*(v-.5))/.21
    e=(u>=0)&(u<.84)&((u<.244)|(v<.182)|(v>.818)|((v>.392)&(v<.566)&(u<.73)))
    n=(u>=1)&(u<1.88)&((u<1.241)|(u>1.639)|(abs(u-1.11-v*.68)<.146))
    r=((u-2.35)/.52)**2+((v-.5)*2)**2
    d=(u>=2)&((u<2.35)|(r<1))&~((u>2.236)&((u<2.35)|(r<.334))&(v>.196)&(v<.804))
    slug=np.where((e|n|d)&(v>0)&(v<1),.001,.623).astype('f')
    slug*=.962+.081*mottling(rng,14,7)+.052*mottling(rng,52,8)
    # Where the black has flaked off in ragged clumps on the punched edge.
    for cx,cy in ((.201,.392),(.363,.63),(.512,.526),(.667,.48),(.705,.270)):
        for _ in range(9):
            fleck(slug,rng.normal(cx,.005),rng.normal(cy,.009),rng.uniform(.7,3.3),rng.uniform(.02,.55),rng)
    for _ in range(END_CHIPS):
        fleck(slug,rng.uniform(.19,.81),rng.uniform(.25,.705),rng.uniform(.3,1.6),.206,rng)
    return slug


def tear_shadow(a,x,y,rng):
    """Last frame of the leader has slipped, leaving a corner of the
    aperture clear with a narrow, dirt-trapping fold on its retreating lip."""
    yy=np.interp(x,[0,.043,.077,.182,.227,.242,.257,.316,.703,.87,1.],
                  [.785,.823,.84,.878,.91,.943,.92,.94,1.021,1.073,1.09])
    fibre=rng.uniform(-.0018,.0018,x.shape)
    for n,w in ((43,.004),(128,.0018)):
        fibre+=w*np.interp(x,np.linspace(0,1,n),rng.normal(size=n))
    fold=y-yy-fibre
    a*=1.-.93*smooth((fold+.021)/.014)
    a+=smooth((fold+.001)/.006)*(1-a)
    a*=1.-.61*smooth((.004-abs(fold+.027))/.003)
    # A split propagates in from the lip, showing white through one side.
    tip=x-.239+.27*(y-.932)+.0013*np.sin(62*y)
    vis=smooth((y-.818)/.055)*smooth((yy-y)*109)
    gap=smooth((.0042-abs(tip))/.0031)*vis
    a*=1.-.92*gap
    a+=.38*smooth((.00197-abs(tip-.0048))/.0027)*vis
    for _ in range(TORN_EDGE_GRIT):
        u=rng.uniform(0,.45)
        v=np.interp(u,x[0],yy[0])+rng.normal(-.018,.016)
        fleck(a,u,v,rng.uniform(.3,2.5),.003,rng)


def leader(g,x,y,rng):
    """Reused protecting stock, marked with dragged grit and four cloudy
    emulsion patches. It still takes a stop or two out of the white."""
    broad=mottling(rng,6,3)
    broken=mottling(rng,22,14)
    speckled=mottling(rng,137,82,.34)
    # Longitudinal discolouration and fine streaks from pressure in the gate.
    drag=mottling(rng,183,2)
    edge=np.abs((x-.49)*2)**4
    pressure=.13*drag+.18*broad+.077*broken+.061*speckled-.495*edge
    pressure-=.60*np.exp(-((x-.102+.018*y)/.063)**2)
    a=np.exp(pressure)
    for j,(frame,u) in enumerate(PATCHES):
        if g==frame:
            v=rng.uniform(.31,.78)
            # Elongated rubs, a bloom on one side and a dragged smear.
            wx,wy,slant,depth=((.174,.455,-.092,.74),(.265,.27,.41,.84),
                               (.229,.51,.167,.942),(.155,.42,-.324,.77))[j]
            z=((x-u+(.5-y)*slant)/wx)**2+((y-v)/wy)**2
            grain=mottling(rng,64,36,-.3)
            cloud=smooth(1.2-z+.21*broad+.16*grain+.082*speckled)
            a*=1.-depth*cloud
            a*=1.-.22*np.exp(-((z-1.4)/.30)**2)
    a*=b.light_level(g)/a.mean()
    a=np.minimum(a,.52)
    # Embedded tracks last between frames, thinner and deeper near the end.
    for j,u in enumerate(TAIL_TRACKS):
        u+=.0016*sin(g*.37+j)
        l=int(W*u)
        width=rng.uniform(.00069,.00176)
        d=x[:,l-9:l+9]-u+.0014*y+.0023*np.sin(3*y+j)
        shade=rng.uniform(.40,.976)
        s=smooth((width+.00039-abs(d))/.00084)
        s*=np.clip(.72+.30*np.sin(4*y+g*.173+j*.94)+.09*rng.standard_normal(y.shape,dtype='f'),0,1)
        a[:,l-9:l+9]*=1.-s*shade
    # Perforation dust gathers in little bunches on the abraded film.
    for j in range(5):
        u,v=rng.choice((.11,.86,.062,.52,.77)),rng.random()
        for _ in range(rng.integers(3,22)):
            fleck(a,rng.normal(u,.017),rng.normal(v,.042),.5+rng.exponential(.91),.0002,rng)
    if g==b.WHITE-1:
        tear_shadow(a,x,y,rng)
    return a


def dense_stock(x,rng):
    """The remaining frames of black before the identification slug."""
    a=.0041*np.exp(.19*mottling(rng,5,3)+.076*mottling(rng,72,7))
    a+=.0028*smooth((x-.75)/.25)
    for j in range(DENSE_PINHOLES):
        fleck(a,rng.random(),rng.random(),rng.uniform(.4,1.4),rng.uniform(.1,.58),rng)
    return a


def expose(g,spec=None):
    rng = np.random.default_rng(SEED+g)
    if g>=b.WHITE:
        return np.ones((H,W),dtype='f')
    x,y = weave(g,*grid(W,H),rng)
    if g < b.PICTURE_END:
        a=fence(water(g,x,y,spec or spectrum()),g,x,y)
        a *= PICTURE_GAIN*b.light_level(g)/a.mean()
        # Photographic shoulder and a little light scattered back around
        # strong highlights within the positive, ahead of the projection.
        a=.88*np.tanh(a/.88)
        a+=.023*soften(np.maximum(0.,a-.17),(1,2,4,8))
        # A passing loss of focus as the tightly wound last wraps lift
        # slightly in the gate. Scratches still read through the slur.
        if g>b.CUE2+6:
            falloff=.27*smooth((g-440)/14)+.085*(.5+.5*sin(g*1.693))
            a+=falloff*(soften(a,(1,2,4))-a)
        if b.is_cue(g):
            cue_mark(a,g,x,y,rng)
    elif g==b.END_FLASH:
        a=end_flash(x,y,rng)
    elif g<LEADER:
        a=dense_stock(x,rng)
    else:
        a=leader(g,x,y,rng)
    scratches(a,g,x,y,rng)
    if g==SPLICE:
        splice(a,x,y,rng)
    dirt(a,g,rng)
    # Small interframe density variation ends with the last of the stock.
    a*=1.+.016*sin(g*1.465)+.006*rng.normal()
    a *= 1+.102*rng.standard_normal(a.shape,dtype='f')
    return np.sqrt(np.clip(soften(a),.001,1))


def matte(x,y):
    """Staggered acoustic perforations. At this distance 1.2 mm apertures
    sit well below one pixel. Prefilter the actual open area to avoid moiré."""
    pitch=SOUND_PITCH
    radius=SOUND_RADIUS
    sigma=.00215
    u,v=b.SCREEN_W*x/pitch,b.SCREEN_H*y/pitch
    open_fraction=0.
    for parity in (0,1):
        dx=(u+.5*parity+.5)%1-.5
        dy=(v+parity+1)%2-1.
        open_fraction+=.5*(radius/sigma)**2*np.exp(-.5*(pitch/sigma)**2*(dx*dx+dy*dy))
    return 1.-open_fraction


def aperture(x,y,rng):
    """Only the positives weave. A filed plate just outside the plane of
    focus leaves a penumbra, a trace of keystone and four hand-cut corners."""
    def blade(uv):
        stops=np.linspace(0,1,61)
        wobble=np.interp(uv,stops,rng.standard_normal(stops.size))
        return (.00043*wobble+.00012*rng.normal(size=uv.shape)).astype('f')

    # Left and bottom blades bite a little deeper than the others. Keep
    # the exposed radius of the scribe clear even at maximum lateral weave.
    left=x-.0034+blade(y)-.0022*(.5-y)
    right=1.-x-.0015+blade(y)+.0018*(y-.5)
    top=y/ASPECT-.003+blade(x)+.0016*(x-.4)
    foot=(1.-y)/ASPECT-.0052+.0028*np.sin(pi*x)+blade(x)
    dx,dy=np.minimum(left,right),np.minimum(top,foot)
    radius=.010+.002*x+.0018*y
    # Signed distance to the aperture, in widths of the picture.
    d=np.minimum(dx,dy)
    arc=radius-np.hypot(np.maximum(0,radius-dx),np.maximum(0,radius-dy))
    d=np.where(d<radius,arc,d)
    a=.002+.998*smooth((d+.0036)/(.0104-.0027*x))

    # One strand with a kink at the root and a finer doubled-back tip.
    # Work locally for the subpixel wisps. Coordinates are in atlas pixels
    # from the bottom edge. The bulb disappears under the edge of the stop.
    nick=a[-126:,1040:1160]
    u,v=np.ogrid[:nick.shape[0],:nick.shape[1]]
    q=(v-94).astype('f')
    r=(126-u).astype('f')
    a0=((1,0),(0,13),(-16,22),(-30,31))
    a1=(a0[-1],(-64,56),(-40,87),(-30,89))
    a2=(a1[-1],(-26,91),(-19,100),(-20,105))
    field=np.full_like(nick,-5.)
    last=None
    for j,c in enumerate([a0,a1,a2]):
        for t in np.linspace(0.,1.,40):
            w=1-t
            i,k=np.array((w**3,3*w*w*t,3*w*t*t,t**3))@c
            if last is not None:
                px,py=last
                h=i-px
                l=k-py
                z=np.clip(((q-px)*h+(r-py)*l)/(h*h+l*l+1.e-7),0,1)
                dist=np.sqrt((q-px-h*z)**2+(r-py-l*z)**2)
                radius=4.23-.75*(j+t)-1.54*smooth((j+t-2.17)*1.16)
                field=np.maximum(field,radius-dist)
            last=(i,k)
    nick*=1.-.999*smooth((field+1.22)/2.33)
    # Fragments caught in dust on the plate.
    for left,spread,n in DUST_AT_STOP:
        for _ in range(n):
            h=rng.normal(left,spread)
            v=.993-.0026*np.cos(h*6.28)+rng.normal(0,.0024)
            fleck(a,h,v,rng.uniform(1,5.8),.006,rng)
    for u,v,size in ((.709,.991,8.9),(.703,.985,5.8),(.713,.984,3.),
                     (.839,.005,6.1),(.844,.009,3.),(.036,.009,4.6),
                     (.004,.641,8.),(.006,.636,4.2),(.995,.754,4.8)):
        fleck(a,u,v,size,.01,rng)
    return soften(a)


def coating(x,y):
    """Fixed wear on the white vinyl. Long welded overlaps, fine puckering
    where the backing pulls, two marks low down and one plugged slit."""
    gain=np.ones((len(y),x.shape[1]),dtype='f')
    for u,phase,depth in ((.214,1.3,.32),(.494,-2.7,.19),(.791,2.6,.241)):
        seam=x-u+.0012*np.cos(y*4+phase)+.00026*np.sin(21*y+phase)
        stress=.52+.36*np.sin(5*y+phase)+.11*np.cos(42*y)
        # Sparse dark seam ends where the tension has relaxed.
        stress*=.18+.82*smooth((abs(y-.5)-.18)*4.8)
        gain-=depth*stress*np.exp(-(seam/.00245)**2)
        gain+=.025*stress*np.exp(-((seam-.002)/.00112)**2)
        gain-=.03*stress*np.exp(-(seam/.012)**2)
    # A backing patch glimpsed mostly in the held white. Avoid ready-made
    # patterns across the screen, keep this detail down by the stage.
    v=y-.868+.37*(x-.17)
    u=x-.159-.072*v
    patch=smooth((.020-abs(u))/.004)*smooth((.028-abs(v))/.003)
    slit=v-.11*np.sin(u*29)+.0036*np.sin(u*480)
    gain*=1.-.216*patch
    gain*=1.-.69*smooth((.005-abs(slit))/.0026)*smooth((.010-abs(u))/.004)
    # A handful of almost invisible pinholes where the coating has come
    # away from the backing near the repair.
    for dx,dy,r in ((-.010,-.025,.003),(-.007,-.017,.00142),(.008,.014,.00197)):
        gain*=1.-.59*smooth((r-np.hypot(u-dx,(v-dy)/ASPECT))/.0016)
    tint=np.zeros_like(gain)
    for cx,cy,wx,wy in ((.081,.955,.043,.068),(.944,.834,.018,.067)):
        d=np.hypot((x-cx+.077*(y-cy))/wx,(y-cy)/wy)
        d+=.155*np.sin(97*x+81*y)+.13*np.sin(454*x-31*y)+.105*np.sin(206*y)
        tint+=smooth(1.22-d)*.36+.085*np.exp(-((d-.86)/.12)**2)
    return gain,tint


def gate_map():
    """All visible structure on the empty gate stays in this single map.
    Reflectance drops roughly a quarter from hot spot to corners."""
    rng=np.random.default_rng(SEED)
    x,y=grid(W*2,H*2)
    r2=(x-.527)**2+(y-.465)**2
    # A cooler crater a little off centre. The arc fades and warms at
    # the outside of its field. Diffuse soot along the top binding.
    edge=(x-.5)**4*6.1+(y-.5)**4*3.7
    oblique=1.-.124*r2-.230*edge
    coating_gain,fox=coating(x,y)
    a=matte(x,y)*oblique*aperture(x,y,rng)*coating_gain
    a*=.993+.018*rng.standard_normal(a.shape,dtype='f')
    a*=1.-.25*np.exp(-y*22)*(.68+.22*np.sin(25*x)+.10*np.cos(170*x))
    # Darker margins on an old plate. Side and foot have a broader
    # shadow than the top. Leave almost all the centre of the field clean.
    d=np.minimum(np.minimum(x,1.-x),np.minimum(y,1.-y)/ASPECT)
    a*=1.-.29*np.exp(-60*d)
    # A few stains and cinders persist on the outer edges of the plate.
    for u,v,rad in ((.021,.771,.0036),(.088,.972,.0048),(.119,.944,.0022),
                    (.297,.034,.0035),(.302,.038,.0015),(.464,.981,.0027),
                    (.841,.018,.0028),(.964,.901,.0018),(.813,.97,.0022)):
        dust=np.exp(-(((x-u)/rad)**2+((y-v)/(rad*ASPECT))**2))
        a*=1.-.61*dust
    warm=.26*r2+.237*edge+fox
    return np.stack((a*(1.-.37*fox),a*(1.-.14*warm-.44*fox),
                     a*(1.-.76*warm-.27*fox)),axis=-1)


def pack(name, pixels):
    h,w=pixels.shape[:2]
    im=bpy.data.images.new("PRINT_"+name,w,h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    arr=np.empty((h,w,4),dtype='f')
    arr[:,:,:3]=pixels[::-1,:,:]
    arr[:,:,3]=1.
    im.pixels.foreach_set(arr.ravel())
    im.update()
    im.pack()
    return im


def positive_frame(g):
    # Outside the operator's shot, keep the water passing. Only the two
    # four-frame cue windows may ever address marked positives.
    if g<FIRST:
        if b.is_cue(g):
            g=b.CUE2+g-b.CUE1
        else:
            g=FIRST+(g-FIRST)%(b.CUE2-FIRST)
    return min(g,b.WHITE)


def address(g):
    index=positive_frame(g)-FIRST
    channel, tile=divmod(index,TILES*TILES)
    row,col=divmod(tile,TILES)
    return channel, (col/TILES,1-(1+row)/TILES,0)


def dye_tile(g):
    # The first 139 cells store one positive apiece. Use the spare cells in
    # the final channel as 6 shorter slivers each. Reserve one blank sliver.
    i=1+g-CUT_START if CUT_START<=g<=CUT_LAST else 0
    tile,q=divmod(i,CUT_ROWS)
    ntiles=TILES*TILES
    tile+=b.WHITE-FIRST+1-5*ntiles
    assert 0<=tile<ntiles and H%CUT_ROWS==0
    row,col=divmod(tile,TILES)
    return col*W,row*H+q*(H//CUT_ROWS)


def reflected_hues(exposures):
    """Sample the print through the same dye curve for the return lamp.
    A little white spill dilutes the cast. The show's light curve sets
    watts independently. Each colour becomes an ordinary held key."""
    hues={}
    levels,cols=zip(*STOCK_CURVE)
    bins=np.arange(256,dtype=float)/255.
    transmission=np.array([np.interp(bins,levels,col) for col in zip(*cols)]).T
    transmission*=bins[:,None]**2
    amber=transmission.copy()
    covered=np.clip((.951-bins)/(.951-.828),0,1)
    amber*=1.-covered[:,None]*(1.-np.array(OLD_STOCK))
    for g,hist in exposures.items():
        if g>=b.WHITE:
            hues[g]=ARC_RGB
            continue
        rgb=hist@(amber if g>=LEADER else transmission)
        base=(1.,.775,.554) if g>=LEADER else ARC_RGB
        hues[g]=tuple(.63*np.array(base)+.37*rgb/max(1.e-8,rgb.max()))
    return hues


def sheets():
    """Bake all the original stock once. RGB components store separate
    monochrome frames as sqrt(transmittance), for precision in the toe.
    Only numeric array work runs in the pool. Join before touching bpy.
    """
    spec=spectrum()
    result=[]
    exposures={}
    per_page=3*TILES*TILES
    for page in range(2):
        atlas=np.zeros((H*TILES,W*TILES,3),dtype='f')
        start=FIRST+page*per_page
        frames=range(start,min(start+per_page,b.WHITE+1))
        with ThreadPoolExecutor(max_workers=BUILD_WORKERS) as pool:
            for k,image in enumerate(pool.map(lambda g: expose(g,spec),frames)):
                signal=(255.*image[::5,::5]).round().astype(np.uint8)
                exposures[start+k]=np.bincount(signal.ravel(),minlength=256)
                channel,tile=divmod(k,TILES*TILES)
                r,c=divmod(tile,TILES)
                atlas[r*H:r*H+H,c*W:c*W+W,channel]=image
        if page==1:
            for g in range(CUT_START,CUT_LAST+1):
                i,j=dye_tile(g)
                atlas[j:j+H//CUT_ROWS,i:i+W,2]=dye_cuts(g)
        result.append(pack("R6_sheet_%d"%(page+1),atlas))
    return result,reflected_hues(exposures)


def register(owner, name):
    action=owner.animation_data.action
    action.name='PRINT_'+name
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='CONSTANT'
    b.story(owner)


def projection():
    """The RGB selector changes in steps, like a shutter hiding pulldown.
    Tile positions are half a sample inside each frame to prevent bleed.
    The green dye map is indexed independently of the main picture.
    """
    mat=bpy.data.materials.new("PRINT_EMIT_picture")
    mat.use_nodes=True
    mat.cycles.emission_sampling='NONE'
    tree=mat.node_tree
    tree.nodes.clear()

    def node(kind, label, x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.name=n.label='PRINT_'+label
        n.location=(x,y)
        return n

    def vector(op,label,x,y,one,two=None):
        v=node("VectorMath",label,x,y)
        v.operation=op
        link(one,v.inputs[0])
        if isinstance(two,tuple): v.inputs[1].default_value=two
        elif two is not None: link(two,v.inputs[1])
        return v

    def sample(im,coords,x,y):
        n=node("TexImage",im.name[6:],x,y)
        n.image=im
        n.extension='EXTEND'
        link(coords,n.inputs[0])
        return n.outputs[0]

    link=tree.links.new
    uv=node('TexCoord','plate',-1600,0).outputs['UV']
    scale=vector('MULTIPLY','tile size',-1400,0,uv,((1-1/W)/TILES,(1-1/H)/TILES,1))
    move=vector('ADD','pull down',-1200,0,scale.outputs[0])
    pick=[]
    images,hues=sheets()
    for j,image in enumerate(images):
        color=sample(image,move.outputs[0],-980,290-380*j)
        pick.append(vector('DOT_PRODUCT','positive %d'%j,-660,290-380*j,color))
    dy=H//CUT_ROWS
    size=vector('MULTIPLY','cut size',-1400,-602,uv,((W-1)/(W*TILES),(dy-1)/(H*TILES),1))
    cutpos=vector('ADD','score position',-1200,-602,size.outputs[0])
    cuts=sample(images[1],cutpos.outputs[0],-980,-602)
    mask=vector('DOT_PRODUCT','emulsion',-660,-602,cuts,(0.,0.,1.))
    for g in range(1,b.WHITE+1):
        if CUT_START-1<=g<=CUT_LAST+1:
            x,y=dye_tile(g)
            off=cutpos.inputs[1]
            off.default_value=((x+.5)/(W*TILES),1-(y+dy-.5)/(H*TILES),0.)
            off.keyframe_insert('default_value',frame=g)
        layer,(u,v,_) = address(g)
        pos=move.inputs[1]
        pos.default_value=(u+.5/(W*TILES),v+.5/(H*TILES),0)
        pos.keyframe_insert('default_value',frame=g)
        gain=1.0
        if g<FIRST:
            gain=(b.light_level(g)/b.light_level(positive_frame(g)))**.39
        for j,n in enumerate(pick):
            n.inputs[1].default_value=tuple(gain if layer==3*j+i else 0. for i in range(3))
            n.inputs[1].keyframe_insert('default_value',frame=g)

    add=node('Math','projected frame',-430,80)
    add.operation='ADD'
    for i in (0,1): link(pick[i].outputs['Value'],add.inputs[i])
    decode=vector("MULTIPLY","linear light",-230,80,add.outputs[0],add.outputs[0])
    fixed=sample(pack("aperture",gate_map()),uv,-480,-320)
    # A restrained dye cast in the toe and a little warmth in the late glint.
    # Clear material goes to the arc colour at the very end.
    dyes=node('ValToRGB','positive stock',-105,393)
    ramp=dyes.color_ramp
    ramp.elements.remove(ramp.elements[-1])
    for signal,rgb in STOCK_CURVE:
        spot=ramp.elements.new(signal) if signal else ramp.elements[0]
        spot.color=(*rgb,1.)
    link(add.outputs[0],dyes.inputs[0])
    tint=vector("MULTIPLY","dye transmission",85,80,decode.outputs[0],dyes.outputs[0])
    amber=vector("MULTIPLY","old acetate",300,80,tint.outputs[0])
    for g,color in ((LEADER-1,(1.,1.,1.)),(LEADER,OLD_STOCK),(b.WHITE,(1.,1.,1.))):
        amber.inputs[1].default_value=color
        amber.inputs[1].keyframe_insert('default_value',frame=g)
    # In g480, a torn corner lets bare light through the warm base.
    clear=node('MapRange','clear edge',315,419)
    clear.inputs[1].default_value=.828
    clear.inputs[2].default_value=.951
    clear.clamp=True
    link(add.outputs[0],clear.inputs[0])
    stock=node('MixRGB','acetate and air',537,302)
    link(clear.outputs[0],stock.inputs[0])
    link(amber.outputs[0],stock.inputs[1])
    link(tint.outputs[0],stock.inputs[2])
    mix=node('MixRGB','dye loss',740,80)
    link(mask.outputs['Value'],mix.inputs[0])
    link(stock.outputs[0],mix.inputs[1])
    # A shallow cut shows green dye, a deep cut goes through to clear base.
    cut_colour=node('ValToRGB','scraped layers',328,-407)
    depths=cut_colour.color_ramp
    depths.elements[0].color=(.092,.278,.156,1.)
    depths.elements[1].color=(.89,.935,.773,1.)
    depths.elements.new(.59).color=(.132,.579,.202,1.)
    link(mask.outputs['Value'],cut_colour.inputs[0])
    link(cut_colour.outputs[0],mix.inputs[2])
    film=vector("MULTIPLY","aperture and screen",950,80,mix.outputs[0],fixed)
    em=node('Emission','screen gain',1160,80)
    link(film.outputs[0],em.inputs[0])
    em.inputs[1].default_value=WHITE_RADIANCE
    out=node("OutputMaterial",'surface',1370,80)
    link(em.outputs[0],out.inputs['Surface'])
    register(tree,'four_perf')
    return mat,hues


def screen(col, mat):
    me=bpy.data.meshes.new("PRINT_perforated_matte")
    uv=((0,0),(1,0),(1,1),(0,1))
    me.from_pydata([((u-.5)*b.SCREEN_W,0,(v-.5)*b.SCREEN_H) for u,v in uv],[],[(0,1,2,3)])
    layer=me.uv_layers.new(name="PRINT_flat")
    for loop,coord in zip(layer.data,uv):
        loop.uv=coord
    me.materials.append(mat)
    ob=bpy.data.objects.new("PRINT_matte_white",me)
    col.objects.link(ob)
    ob.location=b.SCREEN
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False


def screen_return(col,hues):
    data=bpy.data.lights.new('PRINT_LAMP_return','AREA')
    data.shape='RECTANGLE'
    data.size=b.SCREEN_W*.955
    data.size_y=b.SCREEN_H*.955
    data.color=ARC_RGB
    lamp=bpy.data.objects.new(data.name,data)
    col.objects.link(lamp)
    lamp.location=(b.SCREEN[0],LAMP_Y,b.SCREEN[2])
    lamp.rotation_euler=(-pi/2,0,0)
    for g in range(1,b.WHITE+1):
        data.energy=RETURN_WATTS*b.light_level(g)
        data.keyframe_insert('energy',frame=g)
        data.color=hues[positive_frame(g)]
        data.keyframe_insert('color',frame=g)
    register(data,'returned_flux')


def build():
    col=bpy.data.collections.new('PRINT')
    bpy.context.scene.collection.children.link(col)
    mat,hues=projection()
    screen(col,mat)
    screen_return(col,hues)
