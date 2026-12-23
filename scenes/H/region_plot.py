"""LP0317 and 0047 for the MOCR. +X right, +Z up, drawing dimensions in metres.

The artwork is ruled anew in memory, straight into the diffusion screen's own
texture. No external fonts, images or Python at render time. A little strip
of packed frames holds only the *new* trace. The two luminous travelling
marks are independent objects. See _schedule for the link to the master clock.
"""
import math
import random

import bpy
import numpy as np

import base
import shared

SEED = 3170047
RED_SEED = SEED+14
SAMPLES = 26                 # historic crosses per chart
SCATTER = 8
OVERSTRIKES = (6, 14, 23)
OFFSETS = ((3, 7, 16, 19), (5, 11, 20))
CARMINE = (6,10,16,21,27,31,36, 81,85,91,94,100,105,112,116,122,126,129,
           135,143,148,151,155, 166,172,177,180,185,193,197,202,205,211,
           216,222,226,229,234,242,247,250,255,262,266,270,277,282,285,
           296,300,305,311,317,321)
UNEVEN = (((False,1),(True,10)),((False,8),(True,3)))
# Horizontal ruling index, position, half-width, lost intensity.
FAINT_RULES = ({7:(.34,.053,.68), 9:(.82,.059,.61)}, {4:(.235,.064,.68)})
MARGIN_MARKS = 4
LENS_DUST = ((-2.397,3.820),(-1.324,3.483),(1.644,2.282))
# Margin wear is concentrated where the slide is handled. Two
# small coloured scratches and a short red leak at the foot of 0047 refer
# to the rightmost edge of the archival screen. Dimensions in metres.
SCRATCHES = (
    (-3.023,4.193,.039,.081,.073,'D7E9F6'),
    (-3.014,4.204,.024,.049,.036,'D7E9F6'),
    (-2.611,4.322,.093,-.008,.051,'C8BAA1'),
    (-2.335,3.927,.024,-.033,.046,'DFC6A8'),
    (-1.225,4.291,.068,.024,.044,'BBE8EF'),
    (-.571,3.556,-.019,.043,.037,'B8CBDF'),
    (1.734,1.558,-.057,.107,.112,'BCEAE7'),
    (2.864,2.215,-.079,.098,.082,'E7E9A6')
)
# Time of prominent strikes and scatter by chart, seconds from PDI.
# The observations constrain the arcs, individual print locations are estimates.
STRIKES = (
    (20,83,110,130,139,146,152,162,171,182,190,196,202,210,218,230,240,251,257,262,273,281,290,296,307,315),
    (7,15,20,24,82,90,99,107,112,120,131,143,150,164,178,190,197,216,222,235,249,265,273,290,300,311)
)
OUTLIERS = (
    ((101,.030),(133,.028),(148,.024),(229,.020),(270,-.029),(275,-.032),(284,-.041),(302,.057)),
    ((5,-.024),(9,-.038),(18,-.067),(124,.021),(151,-.036),(245,.018),(276,-.075),(284,-.133))
)
# The first gap in HISTORY spans almost four minutes. Estimate the
# change in deceleration at GET 102:33:31 from FACTS (descent and LM-5).
THROTTLE_UP = 31.-5.01
MINIMUM = .13
FULL_BRAKING = 43900./15151./.3048    # ft/s², initial mass and thrust
LAST = 216
PERIOD = 7                   # sampled, 7 film frames between gates
TRIGGER = 36                 # first-shot emphasis
START = 322.                 # seconds from PDI at end of permanent trace
WIDTH = 5120                 # slide raster, 2:1 (choose multiples of 128)
SCALE = 1.70                 # linear energy at full transmission
GRID = .63
POWER = (1., .68)            # left and right projection channels
TRACKING = (3.6, 1.65)
SPAN = (.120, .084)
WIRE = (.00485,.00435)
# Deposit at S1 f36, through the elided interval, and in the gallery.
RECEIPTS = tuple(base.PDI_BACK + t for t in (
    28.25, base.seconds(TRIGGER,'S1'), 34.54, 38.36, 41.34, 43.8, 46.46,
    48.25, base.seconds(32,'S2'), base.seconds(60,'S2'), 54.52, 58.12, 60.35))
# The velocity pen makes a separate impression on the next whole second
# after the paired fix. It is exposed on its usual gate, S1 frame 50.
FIXES = (RECEIPTS, tuple(sorted((*RECEIPTS,base.PDI_BACK+32.))))
# Interleaved smaller strikes from the carmine record. Keep the strikes
# through the omitted time so the second shot picks up the same history.
CONTACTS = tuple(base.PDI_BACK+t for t in (
    base.seconds(15,'S1'),base.seconds(57,'S1'),36.41,39.97,42.86,45.37,
    47.63,base.seconds(11,'S2'),53.22,56.74,59.9))
W, H, Z = base.SCREEN_W, base.SCREEN_H, base.SCREEN_Z
CHARTS = base.PLOT_LEFT, base.PLOT_RIGHT
TIP = base.pen, base.speed_pen
INKS = ('B72C54', 'F5D853', 'CBDFEF')
SHEET = 'BBD8EE'
LETTER = 'C2DFF8'
BLACK = (.00555,.00081,.00725)

def _rgb(col):
    return np.array(shared._rgba(col)[:3], np.float32)

# Single-stroke slide lettering. Each glyph is a width, then pen runs.
# Each tuple gives one endpoint, with optional Bezier controls before it.
# H denotes dotted h, g denotes gamma, and _ denotes the little subscript S.
GLYPHS = {
    '0': (6.2, [(3.1,10.), (5.3,10,6.2,8.1,6.2,5.), (6.2,2.,5.4,0,3.1,0),
                (.8,0,0,2.,0,5.), (0,8.1,.9,10,3.1,10)]),
    '1': (5.8, [(.4,7.8), (2.4,8.4,3.6,10), (3.6,0)]),
    '2': (6.2, [(0,7.5), (.3,11.2,6.2,10.7,6,7.2), (5.9,4.7,.8,3.4,0,0),(6.2,0)]),
    '3': (6.2, [(.3,8.1),(1.1,11.1,5.9,10.5,5.9,7.6),(5.9,6.3,5.,5.5,3.3,5.4),
                (2.4,5.4),(3.3,5.4),(5.2,5.3,6.2,4.5,6.2,2.6),(6.2,-.5,1,-1.1,0,2.)]),
    '4': (6.4, [(4.9,0),(4.9,10),(0,3.3),(6.4,3.3)]),
    '5': (6.1, [(5.5,9.9),(.9,9.9),(.2,5),(2.8,7,6.1,5.7,6.1,3),
                (6.1,-.5,1,-1.2,0,1.65)]),
    '6': (6.2, [(5.7,8.6),(4.6,10.9,0,11,0,4.9),(0,2.2,.9,0,3.3,0),
                (7.3,0,7.3,6.3,3.2,6.3),(1.5,6.3,0,5.1,.25,3.)]),
    '7': (6.3, [(0,9.9),(6.3,9.9),(3.7,6.4,2,3.6,1.6,0)]),
    '8': (6.2, [(3.1,5.4),(-.45,5.4,-.4,10,3.1,10),(6.65,10,6.65,5.4,3.1,5.4),
                (-1.05,5.4,-1.05,0,3.1,0),(7.25,0,7.25,5.4,3.1,5.4)]),
    '9': (6.2, [(.4,1.4),(1.6,-.9,6.2,-1,6.2,5.1),(6.2,7.8,5.3,10,2.9,10),
                (-1.1,10,-1.1,3.7,3,3.7),(4.7,3.7,6.2,4.9,5.95,7.)]),
    '(': (2.7, [(2.7,10.8),(-.7,7.,-.7,2.,2.7,-1.8)]),
    ')': (2.7, [(0,10.8),(3.4,7.,3.4,2.,0,-1.8)]),
    'L': (5.9, [(0,10),(0,0),(5.9,0)]),
    'P': (6.4, [(0,0),(0,10),(3.4,10),(7.4,10,7.3,4.6,3.4,4.6),(0,4.6)]),
    'K': (6.9, [(0,10),(0,0)],[(0,3.5),(6.5,10)],[(2.8,6.3),(6.9,0)]),
    'F': (6., [(0,0),(0,10),(6,10)],[(0,5.5),(5.25,5.5)]),
    'T': (7., [(0,10),(7,10)],[(3.5,10),(3.5,0)]),
    'V': (7.7, [(0,10),(3.85,0),(7.7,10)]),
    'S': (6.6, [(6.3,8.3),(5.3,11,0,10.6,.2,7.6),(.4,4.5,6.6,6,6.6,2.6),
                (6.7,-.8,.6,-.9,0,1.9)]),
    'h': (5.8, [(0,10),(0,0)],[(0,4),(.1,7.5,5.8,8.3,5.8,4.45),(5.8,0)]),
    'v': (6.2, [(0,7.),(3.1,0),(6.2,7.)]),
    's': (5.4, [(5.,5.8),(4.5,7.5,.1,7.6,.2,5.3),(.35,3,5.4,4.3,5.4,1.75),
                (5.45,-.5,.4,-.5,0,1.2)]),
    'g': (7.3, [(0,6.5),(1.1,7.9,2.4,7.5,2.9,5.1),(3.65,.1),(3.45,-.9,2.8,-2.3,2.6,-2.1),
                (2.2,-1.75,2.6,-1.15,3.65,.1),(4.9,3.,6.2,5.6,7.3,7.)]),
    '-': (5.4, [(0,4.15),(5.4,4.15)]),
    '.': (.5, [(.25,.28),(.25,.51)]),
    ',': (.8, [(.8,.42),(.72,-.67,0,-1.65)]),
    ' ': (2.3,),
}
GLYPHS['H']=(*GLYPHS['h'],[(2.8,12.9),(2.95,13.1)])
GLYPHS['_']=(4.6, [(4.5,3.7),(3.8,5.8,.1,5.6,.1,3.4),(.3,1.4,4.6,2.4,4.6,.1),
                   (4.6,-2.3,.5,-2.65,0,-.93)])

def _strokes(run):
    pts=[run[0]]
    for knot in run[1:]:
        p=pts[-1]
        if len(knot)==2:
            pts.append(knot)
        else:
            n=6 if len(knot)==4 else 10
            for j in range(1,n+1):
                u=j/n
                v=1.-u
                if len(knot)==4:
                    pts.append(tuple(p[i]*v*v+2*u*v*knot[i]+u*u*knot[i+2] for i in (0,1)))
                else:
                    pts.append(tuple(p[i]*v**3+3*u*v*v*knot[i]+3*u*u*v*knot[i+2]+u**3*knot[i+4]
                                     for i in (0,1)))
    return pts

PEN={ch:[_strokes(run) for run in g[1:]] for ch,g in GLYPHS.items()}

class Plate:
    """A small light table. Multiple strikes of one pen are a union.
    Different lanterns add. The pen footprint includes the optical spread."""
    def __init__(self,x,z,w,h,n,m):
        self.x,self.z = x,z
        self.w,self.h = w,h
        self.n,self.m = n,m
        self.a,self.b = n/w,m/h
        self.px = (np.arange(n,dtype='f')+.5) / self.a + x
        self.pz = (np.arange(m,dtype='f')+.5) / self.b + z
        self.plate = np.zeros((m,n,3),'f')
        self.ink = np.zeros((m,n),'f')
        self.marks = None

    def expose(self,color,intensity=1.):
        # Only transfer the inked part of the image. The narrow flight track
        # may be just a few millimetres long on a six-metre plate.
        if self.marks is None:
            return
        x0,x1,z0,z1=self.marks
        mask=self.ink[z0:z1,x0:x1]
        rgb=self.plate[z0:z1,x0:x1]
        for i,value in enumerate(_rgb(color)*intensity):
            rgb[:,:,i]+=mask*value
        mask.fill(0.)
        self.marks=None

    def line(self, p, q, width, strength=1., bloom=.046):
        x,z = p
        dx,dz = q[0]-x,q[1]-z
        radius = width*3.15
        l=max(0, math.floor((min(p[0],q[0])-radius-self.x)*self.a))
        r=min(self.n,math.ceil((max(p[0],q[0])+radius-self.x)*self.a))
        j=max(0, math.floor((min(p[1],q[1])-radius-self.z)*self.b))
        k=min(self.m,math.ceil((max(p[1],q[1])+radius-self.z)*self.b))
        if r<=l or k<=j:
            return
        if self.marks is None:
            self.marks=(l,r,j,k)
        else:
            x0,x1,z0,z1=self.marks
            self.marks=(min(x0,l),max(x1,r),min(z0,j),max(z1,k))
        u,v = self.px[None,l:r]-x, self.pz[j:k,None]-z
        t = np.clip((u*dx+v*dz) / max(1e-16,dx*dx+dz*dz),0.,1.)
        d2 = ((u-dx*t)**2+(v-dz*t)**2)*(-2.77259/(width*width))
        a = np.exp(d2) + bloom*np.exp(.13*d2)
        field = self.ink[j:k,l:r]
        np.maximum(field,a*strength,out=field)

    def path(self, xy, w, gain=1.):
        for a,b in zip(xy,xy[1:]):
            self.line(a,b,w,gain)

    def text(self,s,x,z,size,aspect=.92,gain=.95,weight=.125):
        # x,z refer to the centre of the cap box, excluding dots and subscripts
        u,v = aspect*size/10,size/10
        advance = [GLYPHS[ch][0]+(2. if b=='_' else 3.25) for ch,b in zip(s,s[1:]+' ')]
        x -= .5*u*(sum(advance)-3.25)
        z -= .5*size
        # Separate transfers on a common baseline. A small variation in
        # pressure or registration is shared by all strokes of a character.
        for ch,dx in zip(s,advance):
            waver=math.sin(131.*x+z*55.)
            press=math.cos(89.*x-z*23.)
            width = size*weight*(1.03+.074*press)*({'_':.83, '.':1.26, '-':.86}.get(ch,1.))
            for run in PEN[ch]:
                self.path([(x+(a+.073*press)*u,z+(b+.119*waver)*v) for a,b in run],
                          width,gain*(.97+.056*press))
            x += dx*u

    def mark(self,x,z,size,gain=1.,w=.006,tilt=0.,aspect=.77,bloom=.046):
        u,v=size*aspect*.5,size*.5
        self.line((x-u,z-u*tilt),(x+u,z+u*tilt),w,gain,bloom)
        self.line((x+v*tilt,z-v),(x-v*tilt,z+v),w,gain,bloom)

    def image(self, name, power=SCALE):
        # Square-root coding keeps the veiled blacks intact through packing.
        buf=np.ones((self.m,self.n,4),'f')
        np.clip(self.plate,0,power,out=self.plate)
        self.plate*=1./power
        np.sqrt(self.plate,out=buf[:,:,:3])
        image=bpy.data.images.new('PLOT_'+name,width=self.n,height=self.m,alpha=False)
        image.colorspace_settings.name='Non-Color'
        image.pixels.foreach_set(buf.ravel())
        image.update()
        image.pack()
        return image


# --- The fixed slide -------------------------------------------------------

def _scales(i):
    return (base.HEIGHT_X,base.HEIGHT_Z) if i==0 else (base.SPEED_X,base.SPEED_Z)

def _axes(i):
    a,b,c,d = CHARTS[i]
    xx,zz = _scales(i)
    def mapped(lo,hi,row):
        return [lo+(hi-lo)*(n-row[0])/(row[-1]-row[0]) for n in row]
    return mapped(a,b,xx[0]), mapped(c,d,zz[0])

def _rules(p,i):
    """Ruled carrier under the three moving records.
    The lamp aperture softens out at the edges. Individual rulings pick
    up their own long changes in contact width and emulsion density.
    """
    a,b,c,d=CHARTS[i]
    xs,zs=_axes(i)
    rng=random.Random(SEED+i)
    for horizontal,coords,lo,hi in ((False,xs,c,d),(True,zs,a,b)):
        def point(pos,t,delta=0.):
            x,z=pos+delta,lo+t*(hi-lo)
            return (z,x) if horizontal else (x,z)
        center=(len(coords)-1)*.5
        for k,pos in enumerate(coords):
            width=rng.uniform(.00365,.00505)*(1. if i else 1.02)
            intensity=rng.uniform(.85,1.01)
            bend=(k/center-1.)*.0047
            phase=rng.uniform(0,2*math.pi)
            dry=FAINT_RULES[i].get(k) if horizontal else None
            var=.245 if (horizontal,k) in UNEVEN[i] else .138
            prev=point(pos,0.)
            for j in range(1,106):
                u=j/105
                pulse=math.sin(u*11.4+phase)+.47*math.sin(u*22.63-phase)
                bow=bend*math.sin(math.pi*u)+.00053*pulse+.00015*math.cos(u*49.+phase)
                nxt=point(pos,u,bow)
                fade=.90+.116*math.sin(8.9*u-phase)+.049*math.sin(31.4*u+phase)
                if dry:
                    loc,sigma,depth=dry
                    fade*=1.-depth*math.exp(-((u-loc)/sigma)**2)
                x,z=nxt
                off=((x-(-1.55,1.61)[i])/1.48)**2+((z-2.95)/1.59)**2
                w=width*(1.+var*pulse+rng.uniform(-.035,.035)+.19*off)
                # Broader, cooler edges. Retain a subtle warm line at the
                # centre, with less density on the vertical through the fix.
                loss=(.75,.385)[i]*off
                if not i and not horizontal and k==4:
                    fade*=1.-.34*math.exp(-((z-2.88)/.29)**2)
                p.line(prev,nxt,w,intensity*fade/(1.+loss),.074+.041*off)
                prev=nxt
            p.line(point(pos,0.),point(pos,-.0034),width*.79,.83)
            p.line(prev,point(pos,1.0005),width*.68,.62)
        for v0,v1 in zip(coords,coords[1:]):
            for step in range(1,5):
                pos=v0+step*(v1-v0)/5
                p.line(point(pos,0.),point(pos,.0046),.00335,.43)
    p.expose(SHEET, GRID*POWER[i])


def _number(i, axis, group, val):
    if i==0:
        return ('%.1f' if axis and group==1 and val else '%g') % val
    if axis:
        return ('%.1f' if group==2 and val else '%g') % val
    if group==0:
        return ('%.2f'%val if abs(val)>.001 else '0').replace('0.','.').replace('.90','.9')
    if group==2 and abs(val)<1:
        return ('%.1f'%val if val else '0').replace('0.','.')
    return '%.1f'%val

def _letter(p,i):
    a,b,c,d=CHARTS[i]
    xx,zz=_scales(i)
    xs,zs=_axes(i)
    mid=(a+b)*.5
    for axis,families in enumerate((xx,zz)):
        for j,nums in enumerate(families):
            for k,num in enumerate(nums):
                txt=_number(i,axis,j,num)
                if axis:
                    x,z = a+((-.165,-.064),(-.357,-.219,-.087))[i][j],zs[k]
                    if i==0:
                        # Two tight columns. Keep the decimal places aligned
                        # and give the primary (thousands of feet) scale priority.
                        if j==0:
                            p.text(txt,x,z,.040,.82,weight=.147)
                        else:
                            if 0<num<10:
                                x+=.0124
                            p.text(txt,x,z,.036,.733,.78,weight=.138)
                    else:
                        p.text(txt,x,z,.047,.805,weight=.142)
                else:
                    p.text(txt,xs[k],c-.070-.117*j,.048,.89,weight=.141)
    if i==0:
        p.text('LP0317',a+.197,d+.068,.045,.873,.85,weight=.14)
        p.text('h vs H',mid,d+.069,.056,.94)
        p.text('h',a-.104,(zs[5]+zs[6])*.5,.051)
        p.text('KFT',a-.104,(zs[4]+zs[5])*.5,.046)
        p.text('H',.5*(xs[4]+xs[5]),c-.13,.05)
    else:
        p.text('0047',b-.45,d+.067,.044)
        p.text('g vs V, V_',mid,d+.075,.057,.92)
        p.text('g',a-.205,zs[3]-.179,.066)
        p.text('V, V_ (KFPS)',mid,c-.422,.052,.885)
    p.expose(LETTER,.86*POWER[i]**.84)

def _carrier(p):
    """Uneven illumination of the slide, independent of the tracking pens.
    A weak secondary reflection, defocused and offset toward the nearer
    side of the glass, is most apparent in the upper corners.
    """
    x=p.px[None,:]
    for k in range(0,p.m,64):
        z=p.pz[k:k+64,None]
        pool=np.exp(-((x+1.34-.22*(z-3.)) / 1.13)**2-((z-3.08)/1.12)**2)
        paper=p.plate[k:k+64]
        paper[:,:,0]*=.93+.52*pool
        paper[:,:,1]*=1.+.181*pool
        paper[:,:,2]*=1.06-.114*pool
    # Secondary short optical path through the plate. Filter the faint
    # return separately to keep the primary stroke legible.
    for j,tint in enumerate((.029,.041,.067)):
        src = p.plate[:,:,j]
        sec = .5*src+.25*(np.roll(src,2,0)+np.roll(src,-2,0))
        sec = .5*sec+.25*(np.roll(sec,2,1)+np.roll(sec,-2,1))
        src[:-2,6:]+=tint*sec[2:,:-6]


# --- Flight history ---------------------------------------------------------

def _residuals():
    # Registration errors in metres and relative gain, one set per PDI
    # second. Keep the same sequence across the join to the moving strip.
    rng=random.Random(RED_SEED)
    return tuple((rng.gauss(0.,.0013),rng.gauss(0.,.0018),rng.uniform(.65,1.2))
                 for _ in range(math.ceil(base.HISTORY[-1][0])+2))

RESIDUALS = _residuals()

def _limits(p):
    # Fixed design envelopes from the lower graph. Kept lower in contrast
    # and continuous, unlike the discrete telemetry strikes.
    for limit,top,exponent in ((23.5,32.8,1.47),(28.,22.5,1.96)):
        line=[]
        for n in range(81):
            u=n/80
            x,_,z=base.height_point(10000.+(top-10.)*1000.*u**exponent,10*limit*u)
            line.append((x,z))
        for n,(a,b) in enumerate(zip(line,line[1:])):
            u=n/(len(line)-1)
            den=(.435-.15*u)*(1.-.54*u**8)
            p.line(a,b,.0064+.0008*math.cos(u*12),den,.062)
    p.expose('BAD8EA')

def _values(t):
    """Reconstruct the ignition arc to meet the first measured sink rate.
    Fit the sparse early height, sink and speed readings. The live segments
    use the exact shared clock interpolation.
    """
    first,turn,radar,dh = base.HISTORY[:4]
    if t>=dh[0]:
        h,s,v=base.telemetry(base.at_second(t-base.PDI_BACK))
        # During the omitted interval the measured sink rate turns back
        # at T+338. Round the join between the two secants over four
        # seconds either side. Preserve the logged point and both end
        # slopes. Every visible update uses the original clock values.
        peak,alt,sink,_=base.HISTORY[4]
        u=abs(t-peak)/4.
        if u<1.:
            weight=(1.-u)**2
            h+=weight*((alt-sink*(t-peak))-h)
            s+=weight*(sink-s)
        return h,s,v
    if t<turn[0]:
        t0,h0,s0,v0=first
        t1,h1,s1,v1=turn
        u=(t-t0)/(t1-t0)
        # Integral of a quadratic sink rate. Anchor both heights and slopes.
        target=(h0-h1)/(t1-t0)
        c=3*(s0+s1)-6*target
        b=s1-s0-c
        sink=s0+b*u+c*u*u
        h=h0-(t1-t0)*u*(s0+.5*b*u+c*u*u/3.)
        # These first speed strikes should bunch up at the right end.
        # Approximate along-track deceleration at minimum power, then a
        # linear increase at full power constrained by the next log entry.
        v=v0-MINIMUM*FULL_BRAKING*(min(t,THROTTLE_UP)-t0)
        if t>THROTTLE_UP:
            dt=t-THROTTLE_UP
            span=t1-THROTTLE_UP
            v+=-FULL_BRAKING*dt+(v1-v+FULL_BRAKING*span)*(dt/span)**2
        return h,sink,v
    start,end = (turn,radar) if t<radar[0] else (radar,dh)
    t0,h0,s0,v0=start
    t1,h1,s1,v1=end
    u=(t-t0)/(t1-t0)
    h=h0+(h1-h0)*u*u*(3.-2.*u)-(t1-t0)*u*(1.-u)*(s0*(1.-u)-s1*u)
    return h,s0+(s1-s0)*u,v0+(v1-v0)*u

def _point(i,t,ink=2):
    h,s,v=_values(t)
    x,y,z = base.speed_point(v,s) if i else base.height_point(h,s)
    # A small discrepancy between the colour records. Reconstructed from
    # the character of the plate, never a time offset of the playing tip.
    if ink<2:
        u=max(0.,(t-2)/315.)
        if i==0:
            # The records diverge with altitude lost. At near-zero sink
            # a time-based offset would make the yellow pen climb first.
            lost=max(0.,base.HISTORY[0][1]-h)
            rise=lost/(lost+(490. if ink else 155.))
            # As the records approach the 35 kft crossing in the
            # reference slide, the red marks tuck back under the white.
            # Preserve the displacement of the measured pen itself.
            join=min(1.,max(0.,(t-278.)/44.))
            join=join*join*(3.-2.*join)
            z+=(-.019-.008*math.sin(t*.035),.012+.007*math.cos(t*.030))[ink]*rise*(1.-.59*join)
            x+=(-.010,.008)[ink]*u*(1.-.63*join)
            # A little of the separation becomes visible on the turn.
            x+=(-.005,.003)[ink]*math.exp(-((t-338.)/5.)**2)
        else:
            z+=(.050,.020)[ink]*(1.-math.exp(-3.3*u*u))
            x+=(-.008,.006)[ink]*u
        if ink==1:
            x+=.00078*math.sin(.398*t)
            z+=.00084*math.cos(.287*t)+.00042*math.cos(.715*t)
        if ink==0:
            k=int(t)
            f=t-k
            dx,dz,_=RESIDUALS[k]
            dx1,dz1,_=RESIDUALS[k+1]
            x+=dx+f*(dx1-dx)
            z+=dz+f*(dz1-dz)
    return x,z

def _trace(p,i,start,end):
    # The yellow hairline is relatively steady. More irregular etching
    # and data losses in the other two records. Preserve open paper ahead.
    times=list(np.arange(start,end,1.))+[end]
    for j,col in enumerate(INKS):
        old=_point(i,times[0],j)
        for t in times[1:]:
            x,z=_point(i,t,j)
            if j==0:
                gain=(.30+.11*math.sin(.24*t))*RESIDUALS[int(t)][2]
                w=.0057+.0012*math.sin(.73*t)
                if 40<t<77 or 157<t<164 or 212<t<215 or 289<t<293:
                    gain*=.14
                elif not i and (179<t<202 or 226<t<233 or 248<t<253 or 266<t<270):
                    gain*=.07
                elif t in CARMINE:
                    # The red lamp leaves a chain of distinct small contacts.
                    dx=.0031*math.sin(.327*t)
                    dz=.0043*math.sin(.763*t)
                    size=.012+.010*(.5+.5*math.cos(t*.515))
                    hit=.56+.22*math.sin(.43*t)+.18*math.cos(.19*t)
                    if not i:
                        hit*=.52 if t>=305 else .97+.23*math.sin(t*.296)
                        dz+=.0035*math.cos(t*.44)
                    p.mark(x+dx,z+dz,size,hit,.0054,.066*math.cos(.61*t),.68)
            elif j==1:
                # The gold line is made of short exposures. The nib runs
                # a shade light between strokes, with two thin contacts.
                gain=(.85+.107*math.cos(.153*t))*(.79+.24*RESIDUALS[int(t)][2])
                w=.00549+.0006*math.sin(.220*t)+.00027*math.cos(.89*t)
                if 165.<t<173. or 236.<t<241.:
                    gain*=.68
                if i:
                    w*=.91
            else:
                gain=.16+.11*math.sin(.25*t)+.031*math.sin(.65*t)
                w=.0044+.0009*math.sin(.91*t)
                # Thin early return and the dropout around throttle-up.
                if t<121 and not i:
                    gain*=.19
                if 26<t<69 or 193<t<206 or 241<t<244:
                    gain*=.06
                if t>307:
                    gain=.43
            if i==0:
                # A wider contact from the gold lamp at acquisition. The
                # continuous line thins where the three records converge.
                if j==1:
                    gain*=.80+.055*math.sin(.085*t)
                    w*=.77+.23*math.exp(-((t-100.)/25.)**2)
                if j<2:
                    gain*=1.-(.53,.66)[j]*min(1.,max(0.,(t-294.)/29.))
            p.line(old,(x,z),w,gain)
            old=x,z
        p.expose(col,SCALE*POWER[i])

def _old_return(i,t):
    # The first white contacts on LP0317 sit above the yellow hairline.
    # A small residual closes as the records converge near the 45 kft rule.
    # Only the independent old sample marks have this registration error.
    x,z=_point(i,t)
    if not i and t>100:
        z+=.035*math.exp(-((t-137.)/53.)**2)+.011*math.exp(-((t-219.)/41.)**2)
    return x,z

def _crosses(p,i):
    # The archival plot has bunched up white strikes, strongest late in the
    # run. The two reticles are the only full-white elements of the display.
    rng=random.Random(SEED+17+i)
    doubles=[]
    for k in range(SAMPLES):
        t=STRIKES[i][k]
        x,z=_old_return(i,t)
        err=.019 if k in OFFSETS[i] else .0073
        x+=rng.uniform(-err,err)
        z+=rng.uniform(-err,err)
        size=rng.uniform(.022,.039)
        gain=rng.uniform(.41,.88)
        if i==0:
            # Older returns are cooler and less dense. Avoid making the
            # clutch of strikes around 48 kft a second hot tracking head.
            gain*=.78+.17*math.sin(.041*t)
            if t<=110:
                gain*=.39
            if t>304:
                gain*=.56
        w=rng.uniform(.0042,.0063)
        tilt=rng.uniform(-.061,.081)
        # Unequal arms and horizontal slippage in the commutated image.
        # The scatter has no alignment error on the actual live head.
        half=size*.5
        span=half*rng.uniform(.55,.83)
        error=.0033*math.sin(t*.47)
        p.line((x-span,z-span*tilt+error),(x+span,z+span*tilt+error),
               w*(.92+.124*math.sin(t*.28)),gain*(.89+.145*math.cos(t)),.068)
        p.line((x+tilt*half,z-half),(x-tilt*half,z+half),w,gain,.073)
        if k in OVERSTRIKES:
            doubles.append((x+.004*math.sin(.35*t),z+.0048*math.cos(.72*t),
                            size*1.04,.62+.083*math.cos(.38*t),.0061,tilt*.51))
    if not i:
        # Short groups of intervening white returns near the centre of
        # the arc. Broken, fainter strokes leave the yellow ink visible.
        contacts=random.Random(SEED+100)
        for t in (142,149,156,167,174,178,186,199,206,213,221,
                  225,235,247,267,277,286,293,301):
            x,z=_old_return(i,t)
            x+=contacts.gauss(0.,.0033)
            z+=contacts.gauss(0.,.0063)
            p.mark(x,z,contacts.uniform(.016,.031),contacts.uniform(.27,.59),
                   contacts.uniform(.0039,.0058),contacts.uniform(-.09,.12),
                   contacts.uniform(.52,.78),.062)
    for k in range(SCATTER):
        # Slightly wild samples tend to gather together. Keep the last
        # reading isolated for a small patch of quiet around the live head.
        t,dz=OUTLIERS[i][k]
        x,z=_point(i,t)
        p.mark(x+rng.uniform(-.01,.01),z+dz,rng.uniform(.018,.031),
               rng.uniform(.35,.72),.0053,rng.uniform(-.14,.14))
    p.expose('BCD8EC',SCALE*POWER[i])
    # Expose twice where contact is made twice. These six strikes have
    # two different centres of light under a single diffuse envelope.
    for hit in doubles:
        p.mark(*hit)
    p.expose('E5E9DB',SCALE*POWER[i])


# --- Exposure and scattering in the diffuser -------------------------------

def _scatter_glass(rgb,stride,level):
    """Weak, wide scatter between the rules. Pool before blurring.
    Bilinear enlargement, in strips to bound peak memory in the build."""
    m,n,_=rgb.shape
    h,w=m//stride,n//stride
    field=rgb.reshape(h,stride,w,stride,3).mean(axis=(1,3))
    for axis in (0,1):
        for _ in range(4):
            q=np.pad(field,((1,1),(1,1),(0,0)),mode='edge')
            if axis==0:
                a,b=q[2:,1:-1],q[:-2,1:-1]
            else:
                a,b=q[1:-1,2:],q[1:-1,:-2]
            field=.5*field+.25*(a+b)
    def interp(count):
        x=np.clip((np.arange(count*stride,dtype='f')+.5)/stride-.5,0,count-1)
        base_x=np.floor(x).astype('i')
        return base_x, np.minimum(base_x+1,count-1), x-base_x.astype('f')
    x0,x1,fx=interp(w)
    y0,y1,fy=interp(h)
    rows=(field[:,x0,:]*(1.-fx[None,:,None])+field[:,x1,:]*fx[None,:,None])*level
    for k in range(0,m,32):
        bias=fy[k:k+32,None,None]
        rgb[k:k+32]+=(1.-bias)*rows[y0[k:k+32]]+bias*rows[y1[k:k+32]]

def _transmission(p):
    """One sheet, two slightly offset pools from the optical train."""
    x,z=p.px[None,:],p.pz[:,None]
    a=np.exp(-((x+1.78+.10*(z-3.25))/1.21)**2-((z-3.25)/1.39)**2)
    b=np.exp(-((x-1.30-.18*(z-2.72))/1.32)**2-((z-2.72)/1.58)**2)
    return .408+.725*a+.453*b

def _mottle(p):
    """Small variations in diffusion from casting and grinding the screen.
    Cubic interpolation on three independent, non-repeating lattices.
    """
    rng=np.random.default_rng(SEED+604)
    def axis(n,nodes):
        u=np.linspace(0,nodes-.001,n,dtype='f')
        idx=u.astype('i')
        u-=idx
        return idx,u*u*(3.-2.*u)
    mottle=np.ones((p.m,p.n),'f')
    for nx,nz,amount in ((11,8,.064),(57,47,.044),(316,119,.067)):
        lut=rng.standard_normal((nz+1,nx+1),dtype='f')
        x,u=axis(p.n,nx)
        z,v=axis(p.m,nz)
        band=(1.-u)*lut[:,x]+u*lut[:,x+1]
        for k in range(0,p.m,64):
            f=v[k:k+64,None]
            j=z[k:k+64]
            mottle[k:k+64]+=amount*((1.-f)*band[j]+f*band[j+1])
    return mottle

def _diffuser(p):
    # A little light into the voids between rules. Both scales live in
    # the set and survive changes of camera and compositor.
    _scatter_glass(p.plate,16,.098)
    _scatter_glass(p.plate,64,.058)
    gain=_transmission(p)
    mottle=_mottle(p)
    x=p.px[None,:]
    previous={}
    for k in range(0,p.m,64):
        z=p.pz[k:k+64,None]
        stock=mottle[k:k+64]
        trans=gain[k:k+64]*stock
        # The gate has a deep toe at the top corners and loses contrast
        # in the last couple of centimetres next to the retaining strips.
        u,v = W*.5-abs(x),H*.5-abs(z-Z-H*.5)
        edge=np.exp(-u/.017)+np.exp(-v/.020)
        spill=.47*edge+.29*np.exp(-((x+.24)/2.1)**2-((z-Z-H)/.46)**2)
        # Short pencil of light returned from the polished perimeter
        # inside the black frame. The seat on the top rail is uneven.
        glint=np.exp(-((u-.006-.0014*(stock-1.))/.0028)**2)*(
            .012+.043*np.exp(-((z-4.12)/.134)**2)+.013*np.exp(-((z-3.61)/.15)**2))
        glint+=np.exp(-((v-.007+x*.0005)/.0024)**2)*(
            .007+.037*np.exp(-((x+2.65)/.31)**2)+.017*np.exp(-((x+1.16)/.15)**2))
        glint*=np.clip(1.+4.*(stock-1.),0.,1.75)
        # Two faint striations in transmission, broken and low in contrast
        # so that this still reads as one continuous screen.
        striae=(np.exp(-((x+2.283-.002*(z-3.))/.0098)**2)*np.exp(-((z-4.)/.52)**2)
                +np.exp(-((x+.882+.001*z)/.005)**2)*np.exp(-((z-3.02)/.74)**2))
        glint+=.0042*striae*stock**3
        # The top of the slide aperture sits just inside the retaining
        # strip. A glancing pencil from the edge catches the diffuser in
        # two places. Keep the unexposed strip between it and the frame.
        rim=Z+H-z-.034+.0053*x+.0017*x*x-.0011*(stock-1.)
        aperture=np.clip(.5+rim/.031,0.,1.)
        trans*=.58+.42*aperture*aperture*(3.-2.*aperture)
        edge_light=(np.exp(-((x+2.52)/.33)**2)
                   +.80*np.exp(-((x+1.17)/.47)**2))
        veil=(.013*np.exp(-(rim/.009)**2)
              +.0077*np.exp(-((rim-.019)/.048)**2)
              +.0038*np.exp(-((rim-.126)/.175)**2)) * edge_light * stock
        # Soft distance-dependent loss in the lamp condenser on the
        # right of LP0317. This is over the blank grid ahead of the data.
        penumbra=np.exp(-((x+.56+.35*(z-3.57))/.49)**2-((z-3.57)/.58)**2)
        trans*=1.-.29*penumbra
        warm=np.exp(-((x+1.69-.29*(z-3.))/1.01)**2-((z-3.37)/.88)**2)
        for j,black in enumerate(BLACK):
            channel=p.plate[k:k+64,:,j]
            if j!=1:
                # Displacement of the colour at the edges of the optics.
                # The centre of the field remains in register.
                side=1.-j
                dx=side*x*.308
                dz=side*(z-Z-H*.5)*.461
                top=max(0,k-1)
                sub=p.plate[top:k+65,:,j].copy()
                if k:
                    sub[0]=previous[j]
                previous[j]=sub[k-top+len(z)-1].copy()
                for direction in (-1,1):
                    sub+=np.maximum(dx*direction,0.)*(np.roll(sub,direction,axis=1)-sub)
                a=k-top
                b=a+len(z)
                channel[:]=sub[a:b]
                for direction in (-1,1):
                    shifted=np.roll(sub,direction,axis=0)[a:b]
                    channel+=np.maximum(dz*direction,0.)*(shifted-sub[a:b])
                channel*=1.+(.063-.167*x*x/9.3-.049*(z-Z-H*.5)**2)*side
            channel*=trans*np.maximum(.31,1.-.32*edge)
            channel+=black*(.79*trans**2+.267)+(.004,.0016,.0024)[j]*spill
            channel+=(.00321,.00079,.00082)[j]*warm*stock
            channel+=(.51,.76,1.)[j]*veil
            channel+=(.77,.81,.95)[j]*glint

def _blemishes(p):
    rng=random.Random(SEED+11)
    # Thin registration corners. Wiped edges have little short bright
    # scratches, restrained to the first centimetres near their mounts.
    for k in range(MARGIN_MARKS):
        sign=1 if k<2 else -1
        up=(-1)**k
        z=Z+(.022 if up==1 else H-.022)
        x=(-W*.5+.014)*sign
        p.path([(x+sign*.031,z),(x,z),(x,z+rng.uniform(.017,.033)*up)],.004,rng.uniform(.12,.28))
    for x,sign in ((-W*.5,1),(W*.5,-1)):
        for height in (4.18,3.534,2.571,1.55):
            middle=height+rng.uniform(-.079,.079)
            for _ in range(rng.randint(6,15)):
                z=rng.gauss(middle,.061)
                u=x+rng.uniform(.001,.016)*sign
                p.line((u,z),(u+rng.uniform(.0005,.004)*sign,z+rng.uniform(.006,.06)),
                       rng.uniform(.002,.005),rng.uniform(.015,.069))
    p.expose('E4D8D4')
    # Flecks in the dark parts of the slide admit a trace of the lamp.
    # Only at a few worn patches does more than one speck catch the light.
    for u,v,n in ((-2.91,4.26,7),(-2.442,3.849,5),(-2.597,3.139,5),
                  (-1.935,4.267,5),(-1.001,3.444,4),(-.357,3.871,7),
                  (-.462,2.175,4),(.41,3.41,6),(2.79,2.17,9)):
        for k in range(n):
            point=(rng.gauss(u,.057),rng.gauss(v,.035))
            w=rng.uniform(.0024,.0075)
            p.line(point,(point[0]+.27*w,point[1]-.44*w),w,
                   rng.uniform(.013,.073),.10)
    p.expose('FFF1D2')
    for x,z,dx,dz,level,color in SCRATCHES:
        w=rng.uniform(.0024,.0039)
        prev=x,z
        for k in range(1,18):
            t=k/17.
            bend=(.005+rng.uniform(-.00045,.00045))*math.sin(t*math.pi)
            nxt=x+t*dx+bend*.67,z+t*dz+bend*.33
            r=rng.uniform(.22,1.)*math.sin(t*math.pi)**.76
            p.line(prev,nxt,w,level*r,.074)
            prev=nxt
        p.expose(color)
    p.line((2.526,Z),(2.501,Z+.154),.010,.15,.095)
    p.expose('D54756')
    # Soft gate contamination interrupts the light of a rule. A couple
    # of tiny pinholes next to each pull a trace of colour into the field.
    for x,z in LENS_DUST:
        for _ in range(rng.randint(4,9)):
            point=(rng.gauss(x,.010),rng.gauss(z,.007))
            p.line(point,point,rng.uniform(.0035,.0076),rng.uniform(.022,.098))
    p.expose('EFDEDD')
    for x,z in LENS_DUST:
        for _ in range(rng.randint(3,6)):
            pt=(rng.gauss(x,.005),rng.gauss(z,.004))
            p.line(pt,pt,rng.uniform(.005,.019),rng.uniform(.30,.78))
    p.plate*=(1.-p.ink[:,:,None])
    p.ink.fill(0.)
    p.marks=None

def _slide():
    p=Plate(-W*.5,Z,W,H,WIDTH,WIDTH//2)
    _limits(p)
    for i in range(2):
        _rules(p,i)
        _letter(p,i)
    _carrier(p)
    for i in range(2):
        _trace(p,i,base.HISTORY[0][0],START)
        _crosses(p,i)
    _blemishes(p)
    _diffuser(p)
    return p.image('LP0317_0047')


# --- Blending the optical layers on the common 6.10 m face -----------------

def _schedule():
    # Always initialise the first frame. Continue on one absolute cadence
    # across the omitted interval (S1 36, S2 32 and 60 are all on it).
    gate=base.seconds(TRIGGER,'S1')
    return [1]+[f for f in range(2,LAST+1)
                if round((base.seconds(f)-gate)*base.FPS)%PERIOD==0]

def _lamp_curve():
    """About two percent drift in the slide lamp, separate from the pen.
    Evaluate the same smooth response at a given GET across cuts.
    """
    keys=[]
    for f in range(0,LAST+2):
        t=base.seconds(f)
        v=.012*math.sin(5.17*t)+.008*math.sin(13.634*t+.76)+.005*math.cos(23.23*t)
        keys.append((f,1.+v))
    return keys

def _key(owner,target,props,keys,mode='CONSTANT'):
    for frame,value in keys:
        setattr(target,props,value)
        target.keyframe_insert(data_path=props,frame=frame)
    action=owner.animation_data.action
    if not action.name.startswith('PLOT_'):
        action.name='PLOT_'+owner.name[:42]+'_keys'
    for curve in action.fcurves:
        for kp in curve.keyframe_points:
            kp.interpolation=mode

def _material(name,im,energy,overlay=False,slides=None,energy_keys=None):
    mat=bpy.data.materials.new('PLOT_EMIT_'+name)
    mat.use_nodes=True
    mat.cycles.emission_sampling='NONE'
    tree=mat.node_tree
    tree.nodes.clear()
    connect=tree.links.new
    def node(t,x,y):
        n=tree.nodes.new('ShaderNode'+t)
        n.location=x,y
        return n
    out=node('OutputMaterial',990,60)
    add=node('AddShader',780,60)
    glow=node('Emission',530,175)
    glow.label='Projector gain'
    glow.inputs['Strength'].default_value=energy
    uv=node('TexCoord',-1000,140)
    tex=node('TexImage',-600,340)
    tex.image=im
    tex.extension='EXTEND'
    if slides:
        step=node('VectorMath',-810,315)
        step.label='Writing head gate'
        step.operation='ADD'
        _key(tree,step.inputs[1],'default_value',slides)
        connect(uv.outputs['UV'],step.inputs[0])
        connect(step.outputs[0],tex.inputs[0])
    else:
        connect(uv.outputs['UV'],tex.inputs[0])
    decode=node('VectorMath',-220,340)
    decode.label='Linear light'
    decode.operation='MULTIPLY'
    for dest in (0,1):
        connect(tex.outputs[0],decode.inputs[dest])
    # Granulation in the fixed diffuser softens the ideal pen marks. Use
    # world units so the little mobile highlights run over the same texture.
    pos=node('NewGeometry',-1010,-380)
    grain=node('TexNoise',-760,-350)
    grain.inputs['Scale'].default_value=154.
    grain.inputs['Detail'].default_value=1.6
    grain.inputs['Roughness'].default_value=.62
    connect(pos.outputs['Position'],grain.inputs['Vector'])
    density=node('MapRange',-535,-290)
    density.inputs['To Min'].default_value=.42
    density.inputs['To Max'].default_value=1.58
    connect(grain.outputs['Fac'],density.inputs[0])
    thru=node('VectorMath',10,140)
    thru.label='Ground glass'
    thru.operation='SCALE'
    connect(decode.outputs[0],thru.inputs[0])
    connect(density.outputs[0],thru.inputs['Scale'])
    if energy_keys:
        mod=node('VectorMath',230,195)
        mod.label='Fresh return' if overlay else 'Slide lamp'
        mod.operation='SCALE'
        connect(thru.outputs[0],mod.inputs[0])
        connect(mod.outputs[0],glow.inputs[0])
        _key(tree,mod.inputs['Scale'],'default_value',energy_keys,'LINEAR')
    else:
        connect(thru.outputs[0],glow.inputs[0])
    if overlay:
        surface=node('BsdfTransparent',480,-120)
    else:
        surface=node('BsdfPrincipled',420,-120)
        surface.inputs['Base Color'].default_value=shared._rgba('211B23')
        surface.inputs['Specular IOR Level'].default_value=.23
        frosting=node('TexNoise',-700,-760)
        frosting.inputs['Scale'].default_value=7.
        frosting.inputs['Detail'].default_value=2.8
        frosting.inputs['Roughness'].default_value=.56
        connect(pos.outputs['Position'],frosting.inputs['Vector'])
        rough=node('MapRange',-350,-660)
        rough.inputs['To Min'].default_value=.31
        rough.inputs['To Max'].default_value=.78
        connect(frosting.outputs['Fac'],rough.inputs[0])
        connect(rough.outputs[0],surface.inputs['Roughness'])
    connect(surface.outputs[0],add.inputs[1])
    connect(glow.outputs[0],add.inputs[0])
    connect(add.outputs[0],out.inputs['Surface'])
    return mat

def _plane(col,name,x,z,w,h,y,mat,uv=(1.,1.)):
    me=bpy.data.meshes.new('PLOT_'+name)
    me.from_pydata([(x,y,z),(x+w,y,z),(x+w,y,z+h),(x,y,z+h)],[],[(0,1,2,3)])
    layer=me.uv_layers.new()
    u,v=uv
    for l,xy in zip(layer.data,((0,0),(u,0),(u,v),(0,v))):
        l.uv=xy
    ob=bpy.data.objects.new(me.name,me)
    col.objects.link(ob)
    me.materials.append(mat)
    return ob


# --- Light from the moving pencils ----------------------------------------

def _energy(i,frames,halo):
    """Short exposures persist in the glass, strongest on a fresh fix.
    Keep the displacement and arrival of the return exactly on the gate.
    Most of the extra light is in the soft skirt around the wire.
    """
    keys=[]
    rng=random.Random(SEED+i)
    for prior,f in zip(frames,frames[1:]):
        # A fix received between gates first appears with the following
        # exposure. Use the same inclusive end time as the strip below.
        start=base.seconds(prior)+base.PDI_BACK+1.e-6
        end=base.seconds(f)+base.PDI_BACK+1.e-6
        fresh=any(start<s<=end for s in FIXES[i])
        if halo:
            rest=(.36,.34)[i]
            peak=(2.72,3.38)[i] if fresh else rng.uniform(.46,.70)
        else:
            rest=(.70,.62)[i]
            peak=(1.30,1.58)[i] if fresh else rng.uniform(.77,.94)
        if any(start<s<=end for s in CONTACTS):
            peak=(1.21,1.37)[i] if halo else (1.11,1.2)[i]
        if start<base.seconds(32,'S2')+base.PDI_BACK<=end:
            peak=.48*(rest+peak)
        if start<base.seconds(60,'S2')+base.PDI_BACK<=end:
            peak*=(1.22,1.13)[i] if halo else 1.06
        for dt,light in ((-1.,0.),(0.,1.),(1.,.95),(2.,.71),(3.,.46),(4.,.25),(5.,.09),(6.,0.)):
            keys.append((f+dt,rest+light*(peak-rest)))
    return keys

def _head(col,i,frames):
    """One centred image of a wire reticle and its weaker diffuse spill.

    The carrier origins are exactly pen() or speed_pen(). The glass is at
    y=0 so place their optical layers just in front of the coating. The
    additive materials transmit the background without a dark surround.
    """
    d=SPAN[i]
    w=WIRE[i]
    for halo in (False,True):
        name=(('Cross','Velocity'),('HeightScatter','SpeedScatter'))[halo][i]
        side=d*2.34 if halo else d
        p=Plate(-side*.5,-side*.5,side,side,256,256)
        bleed=.0 if halo else .01
        # Wire mask in a second optical path. The bar is short enough
        # to clear the minus thirteen rule even on the last S1 exposure.
        # Slight skew between the two images in the ground glass.
        p.mark(.0001,-.00035,d*.877,.98,w if not halo else w*2.3,
               .012,.80 if i else .634,bloom=bleed)
        p.mark(-.00095,.0014,d*.78,.42,w*1.08 if not halo else w*3.06,
               -.007,.78 if i else .68,bloom=bleed)
        p.expose('F2F8FF' if not i else 'CDEBFF',1. if not halo else .035)
        h=p.px[None,:]
        v=p.pz[:,None]
        r2=(h*h+v*v)/(d*d)
        if halo:
            p.plate+=_rgb('CDDFEF')*(.008*np.exp(-r2*4.7)+.043*np.exp(-r2*22.))[:,:,None]
            p.plate*=np.clip(r2*23,.10,1.)[:,:,None]
            p.plate+=_rgb('FFF2C9')*(.89*np.exp(-r2*405.)+.061*np.exp(-r2*72.))[:,:,None]
        else:
            # A small opening in the wires exposes the actual strike.
            # The diffuse light fills the gap on a fresh reading.
            # The outer ends of the crossed wires are lit through the
            # round field stop, the one facing the grid falls off first.
            aperture=((h*1.32+v*.034+.0025)**2+(v+.0014)**2)/(d*d)
            profile=np.clip(1.10-3.53*aperture,.24,1.)
            profile*=np.clip((r2-.0017)*244.,0.,1.)
            p.plate*=profile[:,:,None]
        # Taper the far field of the spread well inside the image.
        rad=np.maximum(abs(h),abs(v))/side
        p.plate*=np.clip((.5-rad)*25,0.,1.)[:,:,None]
        mat=_material(name,p.image(name,1.),TRACKING[i],True,energy_keys=_energy(i,frames,halo))
        y=(-.00094 if halo else -.0013)-TIP[i](1)[1]
        ob=_plane(col,name,-side*.5,-side*.5,side,side,y,mat)
        _key(ob,ob,'location',[(f-.5,TIP[i](f)) for f in frames])

def _receipts(tile,i,end):
    """New measured marks stay in place as the symbol moves away."""
    for j,t in enumerate(FIXES[i]):
        if t>end+1.e-6:
            break
        x,z=_point(i,t)
        power=(.89,.54,.78)[j%3]*(.21 if i else .61)
        tile.mark(x,z,.0078 if i else .016,power,.0036 if i else .00435,.055,.69)
    tile.expose('D3EDFF',SCALE*POWER[i])
    for n,t in enumerate(CONTACTS):
        if t>end+1.e-6:
            break
        x,z=_point(i,t,0)
        tile.mark(x,z,.011+.002*math.sin(n),.48,.0039,.068*math.sin(3.85*n),.69)
    tile.expose(INKS[0],SCALE*POWER[i])
    # One pin-prick at the leading edge of the wet trace.
    x,z=_point(i,end)
    tile.line((x,z),(x,z),.0064,.78)
    tile.expose('FDF8CC',SCALE)

def _tail(col,i,frames):
    # Each new exposure is the difference from the continuous still image.
    # This avoids overstriking the seam at START. The strip is indexed by
    # the same stepped frame keys as the independent moving light.
    name=('HeightTail','VelocityTail')[i]
    seam=START-8
    points=[TIP[i](f) for f in (base.at_second(seam-base.PDI_BACK),*frames)]
    x=min(p[0] for p in points)-.085
    z=min(p[2] for p in points)-.1
    w=max(p[0] for p in points)-x+.085
    h=max(p[2] for p in points)-z+.1
    n,m=math.ceil(w*960),math.ceil(h*960)
    count=math.ceil(math.sqrt(len(frames)))
    film=Plate(x,z,w*count,h*count,n*count,m*count)
    fixed=Plate(x,z,w,h,n,m)
    field=_transmission(fixed)
    _trace(fixed,i,seam,START)
    slides=[]
    for j,f in enumerate(frames):
        tile=Plate(x,z,w,h,n,m)
        end=base.seconds(f)+base.PDI_BACK
        _trace(tile,i,seam,end)
        np.subtract(tile.plate,fixed.plate,out=tile.plate)
        _receipts(tile,i,end)
        tile.plate*=field[:,:,None]
        coln,row=j%count,j//count
        film.plate[row*m:(row+1)*m,coln*n:(coln+1)*n]=tile.plate
        slides.append((f-.5,(coln/count,row/count,0)))
    mat=_material(name,film.image(name),SCALE,True,slides)
    _plane(col,name,x,z,w,h,-.0006,mat,(1./count,1./count))

def build():
    """Complete surface at the survey datum, y=0, facing the gallery."""
    col=bpy.data.collections.new('PLOT')
    bpy.context.scene.collection.children.link(col)
    mat=_material('Diffuser',_slide(),SCALE,energy_keys=_lamp_curve())
    face=_plane(col,'Screen',-W*.5,Z,W,H,0.,mat)
    solid=face.modifiers.new('Ground glass','SOLIDIFY')
    solid.thickness=.007
    bevel=face.modifiers.new('Rolled edge','BEVEL')
    bevel.width=.0015
    bevel.segments=3
    frames=_schedule()
    for i in range(2):
        _tail(col,i,frames)
        _head(col,i,frames)
