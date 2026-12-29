"""03 / 21. One continuously paved surface in field coordinates.

The road atlas is made here at build time from metre measurements. Extra
texels are concentrated under the starboard truck. Surface, repairs, paint
and rubber are all in the same plane and move with BASE_FIELD. No decals.
"""
import math
import numpy as np
import bpy
import assets
import base
import shared

EDGE, LENGTH, Z = base.EDGE, base.RUNWAY_L, base.GRADE
ROLL_SEED, TYRE_SEED, REPAIR_SEED, DUST_SEED = 603, 376, 216, 703
PAVERS = (-EDGE, -16.13, -9.40, -3.21, 3.05, 9.77, 16.21, EDGE)
SEAMS = PAVERS[1:-1] + (5.62,)  # last one is an older wheel path repair
# Front edges, length and change in value of the six batches in the close pass.
# 1531/1579/1629 are near f15/29/43. Carry the last pale lift beyond f63.
BATCHES = ((1492.8,18.,.084),(1531.,27.,-.095),(1579.1,30.,.132),
           (1629.5,19.,-.136),(1671.7,45.,.151),(1717.1,8.,-.044))
# t, s, width, length, tone, end skew, lateral drift per metre,
# signed extra width of the second cut and offset as a fraction of length
MILL = ((5.94,1503.9,2.65,5.9,.369,.15,-.038,-.20,.15),
        (3.23,1546.2,3.82,10.1,.383,-.07,.088,.34,-.09),
        (4.51,1599.8,1.61,4.6,.435,.31,-.147,.14,.21),
        (6.66,1660.3,3.35,25.3,.463,-.27,.096,.22,-.14))
CRACKS = (1458.2,1510.3,1558.6,1586.6,1636.4,1709.1)
OIL = ((-3.6,420.,.43,3.),(4.2,1302.,.38,3.6),(4.58,1572.7,.31,1.9),(-4.3,2676.,.34,2.5),
       (5.68,1227.5,.74,2.29),(-4.62,1264.4,.55,1.84),(4.21,1278.7,.86,3.21),
       (5.12,1342.,.62,2.41),(-3.21,1391.,.52,2.3),(5.69,1442.7,.91,3.3),
       (6.24,1532.1,.57,2.31),(5.94,1615.3,.41,1.68))
DUST = ((-1,211.),(1,620.),(-1,1157.),(1,1271.),(1,1416.),(-1,1714.),(1,1849.),(-1,2598.))
GHOSTS = ((-.32,1204.),(.28,1529.),(-.29,1842.))
ERASURES = (221.,464.,1257.4,1253.,1174.,1322.,1433.,1417.5,1618.,1846.,2544.)
REPAINT = ((-1,1161.,1215.),(1,1295.,1372.),(-1,1802.,1856.))
N_LINK_LINES = 4
# Proportions read against the 30 m threshold bars and their lateral pitch
# in the aerial photograph. The station and all runway widths come from base.
DIGIT_SCALE, DIGIT_OFFSET = .735, 3.10
N_SCARS, N_TYRE_PAIRS, N_REVEALS = 92, 23, 4380
N_SPALLS, CHIPS_PER_SPALL, SPALL_SEED = 17600, 12, 5682
# Short fragments where a wheel has scrubbed the worn edge of an old pass.
# t, s, length, half-width of affected zone
SCRUBS = ((5.62,1487.4,8.3,.18),(4.87,1519.,11.6,.23),
          (5.86,1564.9,7.3,.19),(4.83,1587.2,8.7,.15),(5.32,1620.7,13.,.26),
          (5.78,1648.9,9.,.16),(5.39,1677.5,7.9,.26),(6.22,1691.4,6.2,.22),
          (5.97,1722.3,8.,.19))
NOSE_WEAR = (1180.,1360.,1420.,1480.,1600.,1660.,1720.,1840.)
HISTORY_SEED, STONE_SEED, PAINT_SEED, SILL_SEED = 1483, 1680, 191, 317
MARGIN_SEED = 1973
# Short patch runs where the exposed edge had broken away. Side,
# stations, distance in from shoulder, taper, new aggregate tone.
SILL_CUTS = ((-1,1239.5,1258.,3.72,-.069,.32),
             (-1,1291.,1297.8,2.27,.106,.367),
             (-1,1332.,1354.6,4.71,-.056,.374),
             (-1,1406.,1435.5,3.57,.037,.343),
             (1,1171.,1185.,3.35,.058,.357),
             (1,1253.2,1264.,4.01,-.086,.318),
             (1,1428.5,1447.,2.64,.057,.349),
             (1,1788.,1814.,4.09,-.033,.353))
# Extra lengths re-rolled away from S3. Edges tied to the same course breaks.
NEW_LIFTS = ((5,1137.,1189.,-.092),(2,1268.,1312.,.068),(0,1323.,1352.,-.058),
             (4,1344.,1372.,-.098),(5,1357.,1444.,.053),(2,1410.,1454.,-.089),
             (4,1812.,1896.,-.08),(2,1926.,1957.,.068))
LANES = (2.71,3.88,5.23)
# Short drag marks from the late part of a landing roll. Centre t,
# start, length, drift, peak density of the double track.
BRAKING = ((4.57,1497.4,20.3,.57,.48),(5.77,1543.1,16.,-.43,.44),
           (4.41,1589.8,23.8,.68,.39),(5.61,1623.3,15.8,-.61,.5),
           (4.87,1666.8,21.,.76,.46),(5.99,1693.1,19.2,-.54,.35))
N_SKIDS = 33  # individual contact streaks per landing fan
STONE_MAP = 'acg_asphalt031'
STONE_M = 2.17

# Piecewise linear UV spacing, all distances in field metres.
T_COORD = (-EDGE, -.8, 1., 10.9, EDGE)
T_PIXEL = (0,456,528,1518,1764)
S_COORD = (0.,36.,50.,100.,975.,1085.,1460.,1760.,1845.,1940.,2625.,2740.,3000.,LENGTH)
S_PIXEL = (0,144,284,484,1359,2019,4269,7869,8294,8864,9549,10239,10499,10899)


def sat(x):
    return np.clip(x,0.,1.)


class Surface:
    """Float channels: aggregate value, chalk, rubber, dust / taxi enamel."""
    def __init__(self):
        self.w, self.h = T_PIXEL[-1], S_PIXEL[-1]
        self.t = np.interp(np.arange(self.w)+.5,T_PIXEL,T_COORD).astype('f')
        self.s = np.interp(np.arange(self.h)+.5,S_PIXEL,S_COORD).astype('f')
        self.data = np.zeros((self.h,self.w,4),'f')
        self.data[:,:,0] = .5

    def area(self,t0,t1,s0,s1):
        a,b = np.searchsorted(self.t,(t0,t1))
        c,d = np.searchsorted(self.s,(s0,s1))
        return self.t[None,a:b],self.s[c:d,None],self.data[c:d,a:b,:]

    def bar(self,t,s,w,h,amount=.93):
        _,_,m = self.area(t-.5*w,t+.5*w,s-.5*h,s+.5*h)
        m[:,:,1] = amount

    def polygon(self,pts,amount):
        a,b=zip(*pts)
        t,s,m=self.area(min(a),max(a),min(b),max(b))
        inside=np.zeros(m.shape[:2],bool)
        prev=pts[-1]
        for x,y in pts:
            x0,y0=prev
            if y0!=y:
                inside ^= ((s>=y0) != (s>=y)) & (t < x+(x0-x)*(s-y)/(y0-y))
            prev=x,y
        m[:,:,1][inside]=amount

    def pack(self):
        im=bpy.data.images.new('STRIP_03-21.inlays',width=self.w,height=self.h,
                               alpha=True,float_buffer=False,is_data=True)
        im.alpha_mode='CHANNEL_PACKED'
        np.clip(self.data,0.,1.,out=self.data)
        im.pixels.foreach_set(self.data.ravel())
        im.update()
        im.pack()
        return im


def courses(r):
    rng=np.random.default_rng(ROLL_SEED)
    for i,(left,right) in enumerate(zip(PAVERS,PAVERS[1:])):
        t,s,m=r.area(left,right,0.,LENGTH)
        m[:,:,0] = (.535,.442,.515,.477,.499,.429,.547)[i]
        knots=np.arange(-65.,LENGTH+110.,65.)
        m[:,:,0]+=np.interp(s,knots,rng.uniform(-.04,.042,len(knots)))
        if i in (0,1,5,6):
            # Different loads of coarse stone in the outer courses. The
            # same broad return dies away well outside the contact tracks.
            loc=np.arange(-21.,LENGTH+42.,21.)
            quarry=np.random.default_rng(ROLL_SEED+120+i)
            m[:,:,0]+=np.interp(s,loc,quarry.uniform(-.077,.065,len(loc)))
        # Faint parallel streaks in the aggregate delivered by the screed.
        x=np.arange(left-.3,right+.6,.16)
        m[:,:,0]+=np.interp(t,x,rng.normal(0,.022,len(x)))
    # Small changes where the roller picked up a new load across the wheel path.
    for i,(start,length,contrast) in enumerate(BATCHES):
        # Crop each operation to its own footprint, including the long
        # feather at the front. The rest of the atlas need not be touched.
        t,s,m=r.area(PAVERS[3],11.5,start-19.,start+length+6.)
        k = s-start-(t-4.)*rng.uniform(-.48,.5)-.17*np.sin(t*4.31+i)
        # The pale aggregate is feathered into the previous lift. With about
        # 3.6 m between exposures a square change here would read as a flash.
        if start < base.LIFT_S < start+length:
            # Clean stone is visible along the freshly worn inner track.
            # The overlap of older asphalt farther out stays darker longer.
            overlap=sat((t-4.55)/1.35)
            rise=sat(.41+(k-.42*(t-4.)-8.7*overlap)/20.)
        else:
            rise=sat(.57+k/5.7)
        w=rise*sat((length-k)/(11. if length>40. else 5.))
        m[:,:,0]+=w*contrast*sat((11.5-t)/2.77)


def repaving(r):
    rng=np.random.default_rng(ROLL_SEED+2)
    for i,begin,end,delta in NEW_LIFTS:
        t,s,m=r.area(PAVERS[i],PAVERS[i+1],begin-2.,end+2.)
        shear=(t-PAVERS[i])*rng.uniform(-.22,.22)
        d=np.minimum(s-begin-shear,end-s+.4*shear)
        m[:,:,0]+=delta*sat(d+.5)-.071*sat(1-abs(d)/.65)


def joints(r):
    rng=np.random.default_rng(ROLL_SEED+1)
    for i,x in enumerate(SEAMS):
        t,s,m=r.area(x-.62,x+.62,0.,LENGTH)
        knots=np.arange(0.,LENGTH+6.,4.)
        dx=t-x-np.interp(s,knots,rng.normal(0,.022,len(knots)))
        melt=np.interp(s,knots,rng.uniform(.44,1.,len(knots)))
        # Bitumen weathers away in runs, leaving only part of the original
        # joints. Reduce the hard line between adjacent pale paving courses.
        seam=np.random.default_rng(483+i)
        key=np.arange(-8.,LENGTH+12.,2.7)
        melt*=np.interp(s,key,sat(seam.uniform(-.3,1.6,len(key))))
        if x==PAVERS[5]:
            dx+=np.interp(s,key,seam.uniform(-.065,.061,len(key)))
            melt*=.75
        if i==len(SEAMS)-1:
            # Overlap from a narrower repair pass, filled again where open.
            # Only traces remain on the light older batch under the lift.
            dx+=np.interp(s,knots,rng.normal(0.,.044,len(knots)))
            melt*=np.interp(s,(1420,1440,1508,1516,1540,1562,1615,1638,1650,1681,1718,1729,1767),
                              (0.,.84,1.,1.,.3,.91,.84,.92,.14,.18,.85,.67,0.))
        width=np.interp(s,knots,rng.uniform(.63,1.6,len(knots)))
        d=abs(dx)/width
        m[:,:,0]-=melt*(.09*sat(1.-d/.24)+.158*sat(1.-d/.051))
        m[:,:,0]+=melt*.058*sat(1.-abs(dx+.12)/.052)


def mill_repairs(r):
    """Dark, more recently milled asphalt insets and their hot-poured borders."""
    rng=np.random.default_rng(REPAIR_SEED)
    for i,(x,y,w,h,value,slope,drift,cut,offset) in enumerate(MILL):
        t,s,m=r.area(x-w-.55,x+w+.55,y-h,y+h)
        dx=t-x-drift*(s-y)
        ds=s-y-slope*dx
        u=.5*w-abs(dx)-rng.normal(0,.014,s.shape)
        knots=np.linspace(x-w,x+w,88)
        wiggle=np.interp(t,knots,rng.normal(0,.028,len(knots)))
        v=.5*h-abs(ds)-wiggle
        # A second bite at one corner. Leave a short return in the cut line.
        side=math.copysign(1.,cut)
        extension=np.minimum(.5*w+abs(cut)-dx*side,.19*h-abs(ds-h*offset))
        edge=np.maximum(np.minimum(u,v),np.minimum(extension,dx*side))
        fade=sat(16*edge+.5)
        remnant=1.
        if i==len(MILL)-1:
            # Later resurfacing over the seaward edge leaves the inboard
            # seam and a tongue of aggregate. Lose the abrupt end of the cut.
            remnant=sat((ds+.5*h)/3.)*sat((.5*h-ds)/5.)*sat((1.45-dx)*.76)
            fade*=remnant
        # The narrower pass of the milling head left more binder at its
        # outside edge. Keep the worn lip paler over parts of its length.
        fresh=value+rng.normal(0,.018,t.shape)+.034*np.sin(7*dx+.8*i)
        m[:,:,0]=m[:,:,0]*(1-fade)+fresh*fade
        # Overspilled bitumen and a finer line of rolled aggregate outside.
        phase=np.linspace(y-h,y+h,25)
        wash=np.interp(s,phase,rng.uniform(.54,1.05,len(phase)))
        width=.078+.045*np.sin(ds*3.2+dx*2.3)+rng.uniform(.0,.035,s.shape)
        tar=sat(1.-abs(edge+.018)/width)*wash*remnant
        m[:,:,0]=m[:,:,0]*(1-tar)+.131*tar
        m[:,:,0]+=.118*sat(1.-abs(edge+.137)/.086)*(1.34-wash)*remnant
        m[:,:,0]-=.047*sat(1.-abs(edge-.22)/.16)*remnant
        m[:,:,2]*=1.-.72*fade


def hot_seals(r):
    rng=np.random.default_rng(REPAIR_SEED+1)
    for i,y in enumerate(CRACKS):
        left,right=rng.uniform(-8.,1.),rng.uniform(6.,11.)
        t,s,m=r.area(left,right,y-2.,y+2.)
        u=np.linspace(left,right,91)
        hair=np.interp(t,u,rng.normal(0.,.047,len(u)))
        k=s-y-hair-.12*np.sin(t*2.41+i)-rng.uniform(-.2,.24)*(t-4.)
        # A narrow (3-5 cm) core with a weathered apron. Integrate coverage
        # over a texel in the direction of travel to keep the line continuous.
        width=np.interp(t,u,rng.uniform(.03,.051,len(u)))
        ds=np.gradient(s[:,0])[:,None]
        cover=sat((k+.5*ds+width*.5)/ds)-sat((k+.5*ds-width*.5)/ds)
        m[:,:,0]-=(.24*cover+.086*sat(1.-abs(k)/.15))*sat(.42*(t-left))*sat(right-t)


def oil(r):
    rng=np.random.default_rng(REPAIR_SEED+2)
    for x,y,w,h in OIL:
        t,s,m=r.area(x-w,x+w,y-h,y+h)
        mark=sat(1-((t-x)/w)**2-((s-y)/h)**2)
        for j in range(28):
            xx,yy=rng.normal(x,w*.39),rng.normal(y,h*.36)
            rad=rng.uniform(.008,.066)
            mark=np.maximum(mark,sat(1.-((t-xx)/rad)**2-((s-yy)/(.11+rad*3))**2))
        m[:,:,2]+=mark*.52
        m[:,:,0]-=mark*.096


def margin_dust(r):
    rng=np.random.default_rng(DUST_SEED)
    for side in (-1,1):
        t,s,m=r.area(*sorted((side*(EDGE-2.4),side*EDGE)),0.,LENGTH)
        knots=np.arange(0.,LENGTH+10.,10.)
        spread=np.interp(s,knots,rng.uniform(.24,1.57,len(knots)))
        # Windblown fines deposit along the outer joints in small gusts.
        bank=np.interp(s,knots,rng.uniform(.094,.34,len(knots)))
        m[:,:,3]=sat(1.-(EDGE-abs(t))/spread)*(bank+.038*side)
        edge=sat(1.-(EDGE-abs(t))/.28)
        m[:,:,3]+=edge*np.interp(s,knots,rng.uniform(.032,.18,len(knots)))
    for side,y in DUST:
        x=side*EDGE
        h=rng.uniform(15.,55.)
        t,s,m=r.area(x-1.61,x+1.61,y-h,y+h)
        front=np.interp(s,np.linspace(y-h,y+h,20),rng.uniform(.58,1.48,20))
        plume=sat(1.-abs(x-t)/front-((s-y)/h)**2)
        for j in range(49):
            # Scoured fingers extending in the direction of the wind.
            dx=rng.uniform(.04,1.06)
            yy=rng.normal(y,h*.39)
            l=rng.uniform(.7,6.)
            streak=sat(1.-abs(t-x+side*dx-.047*(s-yy))/.136-((s-yy)/l)**2)
            plume=np.maximum(plume,streak*.59)
        m[:,:,3]+=plume*.193
        np.minimum(m[:,:,3],.45,out=m[:,:,3])


def edge_wear(r):
    """The loose edge weathers first. Sealant is exposed in the low
    spots between small tongues of wind-blown fines. Stay off the links.
    """
    rng=np.random.default_rng(MARGIN_SEED)
    for side in (-1,1):
        t,s,m=r.area(*sorted((side*(EDGE-3.),side*EDGE)),0.,LENGTH)
        d=EDGE-abs(t)
        def drift(pitch,lo,hi):
            x=np.arange(-pitch,LENGTH+pitch,pitch)
            return np.interp(s,x,rng.uniform(lo,hi,len(x)))
        # Bare outside course between the shoulder and the white stripe.
        close=sat((s-45.)/24.)*sat((LENGTH-45.-s)/24.)
        if side==-1:
            for y,apron in base.LINKS:
                slope=(y-apron)/(-base.TAXI_T-EDGE)
                half=.5*base.LINK_W*math.hypot(1.,slope)
                close*=sat((abs(s-y)-half-5.)/18.)
        sealer=drift(4.,.064,.35)*sat(1.-abs(d-.77-drift(3.,-.21,.20))/.87)
        m[:,:,0]-=close*sealer
        washed=drift(6.,-.71,1.6)+drift(1.3,-.46,.41)
        fine=sat(1.-(d-.14)/(drift(3.,.37,2.22)+.13))*sat(washed-.16*d)
        m[:,:,3]+=close*.73*fine
        # Darker pass of exposed sealer inside the windblown fines.
        feather=sat(.37+(drift(5.,2.,3.55)-d)*1.72)
        m[:,:,0]-=feather*close*drift(7.,.006,.115)
        np.minimum(m[:,:,3],.49,out=m[:,:,3])
        # Abrasion works from the outside in, particularly where the
        # stripe sits on open stone. The centre of a new pass stays dense.
        q=abs(t)-base.LINE_T
        lost=sat(drift(4.6,-.7,1.1)+drift(1.2,-.37,.42)+.82*q)
        chipped=sat(.48+q+drift(2.2,-.18,.17)+rng.normal(0.,.2,lost.shape))
        m[:,:,1]*=1.-.88*lost*chipped*close


def edge_resurfacing(r):
    """Short runs of dressing lap onto the worn surface, then receive
    a lighter second pass of paint. Nothing projects onto the verge."""
    rng=np.random.default_rng(MARGIN_SEED+1)
    for side,begin,end,deep,skew,value in SILL_CUTS:
        t,s,m=r.area(*sorted((side*EDGE,side*(EDGE-6.))),begin-7.,end+7.)
        d=EDGE-abs(t)
        knots=np.linspace(begin-7.,end+7.,20)
        step=np.interp(s,knots,rng.uniform(-.19,.19,len(knots)))
        wall=deep+skew*(s-.5*(begin+end))+step-d
        # A second bite closes one end where erosion reached farther in.
        bite=sat(.5+np.minimum(s-begin-2.3,begin+.38*(end-begin)-s)*3.)
        wall+=bite*.84
        saw=np.minimum(s-begin+d*rng.uniform(-.3,.77),end-s-.66*d)
        edge=np.minimum(wall,saw)
        coat=sat(.5+edge*4.)
        # The hot joint is narrow. Bitumen spreads onto the older surface.
        bleed=sat(1.-abs(edge+.04)/.36)
        mottling=.042*np.sin(d*3.6)+rng.normal(0,.033,wall.shape)
        m[:,:,0]=m[:,:,0]*(1.-coat)+(value-.072+mottling)*coat-.106*bleed
        m[:,:,3]*=1.-.65*coat
        fines=sat(1.-abs(edge-.54)/.58)*sat(1.-d/4.)
        m[:,:,3]+=fines*.199
        np.minimum(m[:,:,3],.48,out=m[:,:,3])
        # Original sideline partly lost at both saw cuts. Limit coverage
        # of the quick repaint to the middle, with occasional thin spots.
        lost=sat(1.-abs(saw)/2.41)
        thick=coat*sat((saw-1.6)/2.)
        new=sat(1.26-abs(abs(t)-base.LINE_T-.056)/.214)
        m[:,:,1]=(1.-.98*lost)*((1.-.85*thick)*m[:,:,1]+.81*thick*new)


def rollout(r):
    """Light, old braking and taxi residue between the heavy touchdown zones."""
    rng=np.random.default_rng(HISTORY_SEED)
    for side in (-1,1):
        # Smooth tracks from passing tires. The most worn portions expose
        # light aggregate. Later rubber deposits catch chiefly on the ridges.
        for lane in (3.05,4.27,5.33):
            t,s,m=r.area(side*lane-1.,side*lane+1.,818.,2240.)
            knots=np.arange(800.,2320.,18.)
            flow=np.interp(s,knots,rng.uniform(.015,.185,len(knots)))
            offset=np.interp(s,knots,rng.uniform(-.08,.08,len(knots)))
            m[:,:,2]+=flow*sat(1.-abs(t*side-lane-offset)/.875)
        for i in range(N_TYRE_PAIRS):
            track=rng.uniform(2.91,5.22)
            y=rng.uniform(986.,1950.)
            h=rng.uniform(29.,184.)
            toe=rng.uniform(-.35,.35)
            gain=rng.uniform(.059,.33)
            for x in (track,track+rng.uniform(.53,.79)):
                tt,ss,n=r.area(x*side-.79,x*side+.79,y,y+h)
                u=(ss-y)/h
                xx=abs(tt)-x-toe*u
                ww=rng.uniform(.11,.194)
                fade=sat(18*u)*sat((1.-u)*2.3)
                trace=sat((ww-abs(xx))/(ww*.64))*(.62+.38*sat(abs(xx)/.042))
                deposit=trace*fade*gain
                # Maintenance cleared much of the wheel lane at release.
                n[:,:,2]+=deposit*sat((abs(ss-base.LIFT_S-8.)-1.)/24.)


def brake_traces(r):
    """Separate short arcs left by the ribs of a pair of braking tyres.
    The outer rib loads first. Individual bands grab on rough spots."""
    rng=np.random.default_rng(HISTORY_SEED+4)
    for x,y,h,drift,density in BRAKING:
        t,s,m=r.area(x-1.58,x+1.58,y,y+h)
        u=(s-y)/h
        centre=x+drift*u+.155*np.sin(math.pi*u)*math.copysign(1.,drift)
        for spacing,weight in ((0.,1.),(.615,.72)):
            d=t-centre-spacing
            width=rng.uniform(.25,.34)
            transfer=sat(8.*u)*sat(1.65*(1.-u))
            marks=sat((.51*width-abs(d))/.07)*.21
            for offset,gain in ((-.39,.79),(-.12,.38),(.15,.51),(.39,.96)):
                # Very little of a smooth shoulder survives intact.
                rib=sat(1.2-abs(d-offset*width)/rng.uniform(.021,.043))
                k=np.linspace(y,y+h,31)
                grab=sat(np.interp(s,k,rng.uniform(-.22,1.51,len(k))))
                marks+=rib*gain*grab
            print_through=sat(rng.normal(.81,.34,marks.shape))
            m[:,:,2]+=marks*transfer*weight*density*print_through


# Near the tyres one vertical pixel covers about 6 cm of road. Closer
# to the lens the foreground crosses the frame in less than 1/2 frame.
# Let clumps and skips in the screed show the run under a short shutter.
def dragged_mix(r):
    """Segregation of aggregate on the screed. Occasional long pockets
    of porous, abraded stone and denser patches of dark fines."""
    rng=np.random.default_rng(300673)
    t,s,m=r.area(1.55,11.15,1461.,1758.)
    span=sat((s-1461.)/9.)*sat((1758.-s)/18.)
    cover=span*sat((t-1.55)/2.5)*sat((11.15-t)/.94)
    # A variable pitch in both directions avoids the square grid of a
    # regular texture. Interpolate along each row, then between rows.
    def clouds(width,length):
        def knots(a,b,pitch):
            return a-pitch+np.cumsum(rng.uniform(.54,1.52,
                                        math.ceil((b-a)/pitch*1.4)+6))*pitch
        x=knots(float(t.min()),float(t.max()),width)
        y=knots(float(s.min()),float(s.max()),length)
        strips=np.array([np.interp(t[0],x,rng.normal(size=len(x))) for _ in y],'f')
        i=np.clip(np.searchsorted(y,s[:,0]),1,len(y)-1)
        u=sat((s[:,0]-y[i-1])/(y[i]-y[i-1])).astype('f')[:,None]
        return strips[i-1]+u*(strips[i]-strips[i-1])

    flow=clouds(.85,7.2)
    streak=clouds(.164,1.21)
    grit=clouds(.057,.48)
    weather=sat(.72+.39*clouds(.59,3.4))
    # Patches of bare warm chips break up first at the grain boundaries.
    coarse=sat((grit+.49*streak-.86)*1.57)
    pitch=sat((-grit-.54*streak-1.04)*1.68)
    gain=.052*flow+.091*streak+.074*grit
    m[:,:,0]+=cover*(.025+gain*(.32+.68*weather)+weather*(.195*coarse-.124*pitch))
    # Oxidised stone at one side of a darkened inner wheel track. This
    # is the strongest return in the narrow gap when the wheels lift.
    pol=sat(1.-abs(t-4.13-.11*flow)/1.32)*sat((s-1644.)/29.)*sat((1735.-s)/26.)
    m[:,:,0]+=pol*(.105+.026*grit)
    m[:,:,2]*=1.-.61*pol


def drifting_tracks(r):
    """Offset pairs on the back half of old landing runs. Load starts
    on one shoulder, skips across the ribs, then trails off on that side.
    Marks share a curve but the second tyre often leaves just a whisper."""
    rng=np.random.default_rng(21376)
    # start, centre of inboard tyre, reach, delta t, max opacity
    runs=((1464.,4.6,36.,.61,.51),(1473.,6.1,26.,-.44,.59),
          (1491.,3.13,12.,.35,.54),(1497.,4.82,19.,-.41,.72),
          (1517.8,5.9,32.,.93,.65),(1525.,4.53,38.,-.39,.58),
          (1534.4,3.81,31.,-.78,.37),(1547.,5.42,22.,.35,.57),
          (1561.7,6.38,20.,-.46,.63),(1564.,4.18,24.,.11,.44),
          (1573.9,5.43,29.,-.74,.73),(1585.,3.53,36.,.72,.45),
          (1592.,6.92,26.,-.79,.53),(1599.2,5.09,37.,.91,.65),
          (1608.3,4.54,19.,-.58,.57),(1621.,5.84,19.,.6,.46),
          (1629.2,3.62,15.,.24,.36),(1633.,4.98,32.,-.58,.72),
          (1651.4,6.41,26.,-.82,.54),(1654.,3.25,23.,.43,.43),
          (1670.,5.48,29.,.83,.56),(1688.1,6.35,20.,.32,.75),
          (1693.4,5.35,32.,-.46,.51),(1704.6,3.06,19.,-.62,.31),
          (1712.3,6.23,32.,.83,.59))
    for y,x,length,toe,density in runs:
        step=rng.uniform(.55,.835)
        lo=min(x,x+toe)-.48
        hi=max(x,x+toe)+step+.48
        t,s,m=r.area(lo,hi,y,y+length)
        u=(s-y)/length
        track=x+toe*u+rng.uniform(-.101,.105)*4.*u*(1.-u)
        wide=rng.uniform(.33,.49)
        for offset,load in ((0.,1.),(step,rng.uniform(.42,1.12))):
            dots=np.linspace(y,y+length,round(length/.43))
            width=wide*np.interp(s,dots,rng.uniform(.83,1.16,len(dots)))
            d=(t-track-offset)/width
            outside=sat((.55-abs(d))/.16)
            band=outside*(.7+.27*sat((abs(d)-.10)*6.))
            band-=.36*sat(1.-abs(abs(d)-.217)/.064)
            band-=.29*sat(1.-abs(d)/.067)
            grab=sat(np.interp(s,dots,rng.uniform(.39,1.33,len(dots))))
            fade=sat((u-rng.uniform(0.,.082))*8.)*sat((1.-u)*1.4)
            # Preserve grain breaking through even in the darkest trails.
            skips=sat(rng.normal(.98,.23,band.shape))
            pull=band*(density*load)*fade*grab*skips
            m[:,:,2]+=(1.-m[:,:,2])*pull
            # Narrow line of scoured, paler chips on the heavy shoulder.
            m[:,:,0]+=.078*sat(1.-abs(d-.54)/.16)*fade*grab


# A narrow saw pass across the failing edges of old paving. Coordinates:
# t, station, width, length, value of new stone, skew of the end, side rake.
# Most are darker. A few old ones have bleached pale and worn down flush.
INLAYS = (
    # Trailing view past the hot pipes, then the approach through the pan.
    (15.21,1147.,3.6,28.2,.365,.16,.03),
    (11.1,1210.,5.3,42.4,.579,-.12,-.012),
    (-9.43,1246.9,4.93,12.3,.33,.22,-.021),
    (7.38,1252.,3.23,8.55,.261,-.13,.073),
    (-14.7,1278.,2.95,7.7,.334,.11,-.014),
    (-5.9,1285.1,2.6,3.4,.283,.26,-.12),
    (13.7,1294.5,5.2,23.6,.587,-.34,-.029),
    (-9.8,1307.7,3.7,12.,.34,-.21,.048),
    (4.37,1318.,3.13,5.9,.281,.23,-.056),
    (-17.,1347.1,3.9,14.2,.26,-.16,.028),
    (11.8,1348.6,4.72,11.7,.293,-.27,-.02),
    (10.31,1356.4,2.18,3.77,.33,-.37,.01),
    (5.22,1366.9,2.18,6.4,.29,.34,.081),
    (-9.2,1370.,4.27,19.5,.605,.1,-.025),
    (8.56,1407.3,3.36,11.3,.321,.26,-.048),
    (-6.82,1427.3,1.83,6.13,.276,-.09,.047),
    (-14.,1435.7,4.4,23.2,.27,.323,.037),
    (13.79,1463.7,6.8,11.13,.31,-.177,.005),
    # Crossing the 9.77 joint close to the wheel camera. Irregular overlaps
    # with the neighbouring lift as well as short hot-poured patches.
    (8.98,1498.4,3.3,16.7,.41,-.24,.027),
    (7.59,1509.6,1.84,5.5,.352,.18,-.072),
    (8.17,1526.2,2.42,9.4,.379,-.39,.052),
    (9.92,1552.3,3.74,24.7,.491,.16,-.014),
    (7.71,1564.4,2.91,4.2,.302,-.42,-.108),
    (6.73,1583.7,2.5,8.95,.421,.46,-.062),
    (9.21,1585.2,2.11,24.3,.584,.37,.029),
    (7.28,1606.37,2.24,11.3,.361,-.49,.017),
    (9.72,1622.,2.69,13.9,.408,.41,.082),
    (7.45,1633.2,2.83,16.1,.363,-.21,-.052),
    (8.99,1668.7,3.71,20.3,.463,.34,-.033),
    (8.13,1691.2,2.57,13.3,.486,-.46,.071),
    (9.41,1709.1,2.95,21.4,.414,-.26,.087),
    (7.09,1716.4,1.61,8.9,.331,-.16,-.06),
    # Across the shadow in the far pan.
    (13.33,1778.4,7.2,20.7,.296,-.08,.012),
    (8.22,1807.,5.7,11.4,.574,.238,.021),
    (15.94,1878.,7.96,33.2,.327,-.56,-.025),
    (-10.72,1927.,8.6,27.1,.356,.111,-.004),
    (14.1,1983.,6.,17.4,.62,-.36,-.044),
)


def lap_repairs(r):
    """A bitumen lip along each side and the pale, roughly scoured edge
    of the cold joint. The unsawn side follows an earlier paving pass."""
    rng=np.random.default_rng(14085)
    for x,y,width,length,value,cut,rake in INLAYS:
        radius=width*.5+abs(rake)*length*.5+1.16
        t,s,m=r.area(x-radius,x+radius,y-length*.5-radius,y+length*.5+radius)
        u=t-x-rake*(s-y)
        v=s-y
        along=np.arange(y-length*.5-radius-1.,y+length*.5+radius+2.,.38)
        across=np.arange(x-radius-1.,x+radius+2.,.227)
        bend=np.interp(s,along,rng.normal(0,.033,len(along)))
        front=np.interp(t,across,rng.normal(0,.06,len(across)))
        v=v-u*cut-front
        u=u-bend
        lip=width*.5-abs(u)
        near=length*.5-abs(v)
        d=np.minimum(lip,near)
        # Return of a second, shorter pass. A nick in one side remains
        # where the edges of the two cuts don't quite line up.
        side=rng.choice((-1.,1.))
        ll=rng.uniform(.24,.66)*length
        over=rng.uniform(.18,.46)
        join=np.minimum(width*.5+over-u*side,
                        np.minimum(v+length*.5-.06,ll-length*.5-v))
        d=np.maximum(d,np.minimum(join,u*side))
        # Coarse, dusty scatter outside the lap. The dressed side is
        # porous where the gravel hasn't quite taken the hot binder.
        irregular=np.interp(s,along,rng.uniform(.58,1.38,len(along)))
        irontone=np.interp(t,across,rng.normal(0,.056,len(across)))
        coverage=sat(.5+d*6.8)
        edge=sat(1.-abs(d+.004)/(.046+.085*irregular))
        scour=sat(1.-abs(d+.151)/.156)
        grit=rng.normal(0.,.049,m.shape[:2])
        fade=sat(1.82-irregular+.14*irontone)
        strength=.76 if y<1470 or y>1735 else .66
        m[:,:,0]+=coverage*strength*(value-m[:,:,0]+irontone+grit)
        m[:,:,0]+=scour*fade*(.119+grit)
        m[:,:,0]-=edge*irregular*(.182+grit)
        m[:,:,2]*=1.-.66*coverage


def overband(r):
    """Discontinuous, angled hand seals with flared ends. Integrate the
    narrow core of the poured ribbon over each texel in the s direction."""
    rng=np.random.default_rng(379)
    for x,y,width,slope in (
            (-4.,1237.,11.,.41), (5.,1258.,5.1,-.23), (9.,1267.,7.,.59),
            (-12.,1291.,7.,.21), (-11.,1293.,5.1,.34), (0.,1321.4,13.,-.6),
            (-9.,1340.,12.,.52), (6.,1357.,12.,-.28), (16.,1377.,7.,.31),
            (7.,1386.,8.5,-.52), (-14.,1398.,9.,.18), (-6.,1416.,6.1,.49),
            (3.,1424.,9.,.2), (4.,1425.7,6.,.27), (8.,1448.7,8.7,-.56),
            (7.9,1486.2,6.6,-.42), (7.92,1510.6,5.26,.807),
            (6.31,1530.9,6.36,-.397), (8.42,1538.1,5.69,.64),
            (6.2,1565.4,5.67,.76), (7.3,1596.5,4.6,-.53),
            (8.29,1600.4,5.7,-.39), (6.84,1621.95,5.24,.623),
            (7.8,1643.,5.73,-.44), (7.62,1644.24,3.32,-.68),
            (8.,1654.16,4.96,.34), (6.91,1683.3,4.74,-.53),
            (8.1,1698.08,4.28,.57), (7.77,1720.1,4.62,.58)):
        t,s,m=r.area(x-width*.5,x+width*.5,y-width,y+width)
        knots=np.linspace(x-width*.5,x+width*.5,round(width/.17))
        bends=knots[::5]
        line=s-y-(t-x)*slope-np.interp(t,bends,rng.normal(0,.146,len(bends)))
        line-=np.interp(t,knots,rng.normal(0,.041,len(knots)))
        end=sat((.5*width-abs(t-x))/.47)
        rim=np.interp(t,knots,rng.uniform(.014,.051,len(knots)))
        ds=np.gradient(s[:,0])[:,None]
        core=sat((line+rim)/ds+.5)-sat((line-rim)/ds+.5)
        flank=sat(1.-abs(line)/(.14+1.7*rim))
        wear=np.interp(t,bends,rng.uniform(.42,1.2,len(bends)))
        weight=sat((.64*core+.46*flank)*wear*end)
        m[:,:,0]+=weight*(.124-m[:,:,0])
        m[:,:,0]+=.071*sat(1.-abs(line-.19)/.122)*wear*end
        m[:,:,2]+=weight*.25



def broken_lap(r):
    """Ravelled edge of the starboard paving pass. The shutter travels
    0.6 m, almost the entire nearest foreground. Keep the short voids in
    clusters separated by islands of intact binder across the pass."""
    rng=np.random.default_rng(6973)
    t,s,m=r.area(4.4,10.9,1466.,1746.)
    def grain(dt,ds):
        # Bilinear samples from a small lattice in field metres.
        x=np.arange(4.,11.5+dt,dt)
        y=np.arange(1463.,1749.+ds,ds)
        row=np.array([np.interp(t[0],x,rng.standard_normal(x.size)) for _ in y],'f')
        k=np.searchsorted(y,s[:,0])
        w=((s-y[k-1,None])/ds).astype('f')
        return row[k-1]*(1.-w)+row[k]*w
    edge=sat((t-4.4)/2.4)*sat((10.9-t)/.49)*sat((s-1466.)/11.)*sat((1746.-s)/15.)
    # Pockets of fines and chips break through the thin coat at the lap.
    coarse=grain(.29,.38)
    drag=grain(.069,.19)
    grit=grain(.024,.115)
    patch=sat(.61+.49*grain(.71,2.35)+.17*coarse)
    cut=.61*drag+.43*grit+.41*coarse
    holes=sat((-cut-.38)*2.5)
    bright=sat((cut-.55)*2.7)
    weight=edge*(.35+.65*patch)
    m[:,:,0]+=weight*(.082*coarse+.067*drag+.28*bright-.24*holes)
    m[:,:,2]+=weight*holes*.31
    # Raked, tar-rich returns at the ends of the repairs. Old stone
    # on the far side stays pale and ragged. Let their ends die out.
    for x,y,skew,width in ((7.4,1483.1,.41,.19),(8.84,1530.9,-.61,.24),
            (6.37,1551.6,.27,.28),(7.34,1579.6,-.43,.17),
            (8.31,1600.42,.39,.29),(6.4,1629.72,-.42,.27),
            (7.34,1647.6,.35,.22),(8.31,1668.86,-.49,.18),
            (7.92,1679.71,.34,.21),(8.3,1690.51,-.49,.29),
            (7.61,1698.55,.43,.23),(6.54,1716.9,-.35,.25)):
        a,b=np.searchsorted(s[:,0],(y-2.5,y+2.5))
        z=m[a:b]
        u=t-x
        seam=s[a:b]-y-skew*u+.082*drag[a:b]+.064*coarse[a:b]
        end=sat(1.55-abs(u)/1.87)*edge[a:b]
        key=sat(1.36-abs(seam)/(width+.062*grit[a:b].clip(-1.4,1.4)))
        z[:,:,0]+=end*(.101*sat(1.-abs(seam-.34)/.24)-.271*key)
        z[:,:,2]+=end*key*.33


def roller_stops(r):
    """Cold joins across the pan. Each gang has ended at a different
    station, with crushed light chips dragged past the end of the mat."""
    rng=np.random.default_rng(578)
    for x,y,span,slope,colour in (
            (-12.4,1256.,6.,.32,-.17),(4.1,1261.,8.,-.16,.116),
            (12.4,1287.,6.4,-.49,-.134),(-8.,1295.,7.,.41,-.11),
            (-3.7,1338.,9.,-.62,.127),(6.5,1353.1,7.9,.45,-.159),
            (-10.8,1350.6,10.4,-.31,-.17),(-13.5,1384.,6.,.4,.107),
            (7.7,1392.,6.5,-.68,-.151),(-12.,1427.6,5.2,-.66,-.156),
            (8.,1446.1,9.1,-.47,-.174),(-5.2,1461.,8.5,.42,.12)):
        t,s,m=r.area(x-span,x+span,y-12.,y+20.)
        knots=np.linspace(x-span,x+span,51)
        torn=np.interp(t,knots,rng.normal(0.,.18,len(knots)))
        skew=s-y-(t-x)*slope-torn
        end=sat(1.3-abs(t-x+.09*skew)/(.43*span))
        end*=sat((11.5-abs(skew-2.))/4.)
        bleed=sat(1.1-abs(skew)/.39)
        late=sat(.59+skew*1.91)
        grains=np.interp(t,knots,rng.uniform(.58,1.12,len(knots)))
        m[:,:,0]+=end*grains*(colour*late-.21*bleed+.12*sat(1.-abs(skew+.56)/.53))
        m[:,:,2]=sat(m[:,:,2]+end*.28*bleed)
    # Worn areas on each edge have been flooded with sealer and
    # only partly repainted. Thin tongues of buff fines cross them.
    for side,spots in ((-1,(1269.4,1302.,1341.2,1357.8,1382.,1427.2,1450.)),
                       (1,(1248.,1292.3,1325.,1354.1,1373.,1408.,1442.1,1464.))):
        for y in spots:
            t,s,m=r.area(*sorted((side*(EDGE-4.5),side*EDGE)),y-7.,y+8.)
            d=abs(t)-base.LINE_T
            k=np.linspace(y-7.,y+8.,32)
            reach=np.interp(s,k,rng.uniform(-.33,.32,len(k)))
            v=s-y-d*side*rng.uniform(.39,1.3)
            bite=sat(1.6-abs(v)/rng.uniform(1.1,2.8))
            repair=sat(.97+(d+.48+reach)*1.43)*bite
            m[:,:,0]+=repair*(.192-m[:,:,0])
            m[:,:,1]*=1.-repair*.91
            blown=sat(1.-abs(v-1.4+.52*d)/1.92)*sat(.57+d*.48+reach)
            m[:,:,3]=np.minimum(.46,m[:,:,3]+.33*blown)


def washed_course(r):
    """Through the late roll an old central pass has been scoured clear
    of tyre rubber, with a faint overlap onto the neighbouring lift. It
    continues under the centre dashes. The bare basalt catches sky even
    in shade. Let the truck cross the boundary well before it unloads."""
    t,s,m=r.area(-4.,5.53,1650.,1730.)
    rng=np.random.default_rng(2716)
    p=np.arange(1647.,1735.,1.7)
    lip=np.interp(s,p,rng.normal(0.,.127,len(p)))
    blend=sat(.54+(t+3.16+lip)/.92)*sat(.46+(4.29+lip-t)/1.84)
    front=sat((s-1657.+1.2*t)/23.)*sat((1723.-s-.71*t)/15.)
    brush=blend*front
    knots=np.arange(-4.5,6.,.084)
    pale=np.interp(t,knots,rng.normal(.807,.025,len(knots)))
    m[:,:,0]+=brush*.87*(pale-m[:,:,0])
    m[:,:,2]*=1.-.9*brush
    # Scoured stone reflects the open sky under the wing. Keep the
    # polished band inside the wheel track and taper it before the
    # directly sunlit pass. No change in grade or illumination.
    polish=brush*sat((t+2.9)/1.7)*sat((4.11-t)/.82)
    m[:,:,0]+=polish*(.112+.025*np.sin(t*14.+lip*3.))


def drag_skips(r):
    """Little interrupted fans of torn binder interleaved with light
    crushed grit. Under the shutter each cluster gives a brief, uneven
    flash of a few dozen exposed facets or the dark pit behind them."""
    rng=np.random.default_rng(6426)
    for i in range(348):
        x=rng.uniform(4.67,9.98)
        y=rng.uniform(1471.,1739.)
        dx=rng.uniform(-.19,.19)
        spread=rng.uniform(.031,.146)
        length=rng.uniform(.14,.52)
        gain=rng.uniform(.13,.36)
        if rng.random()<.67:
            gain*=-1.
        t,s,m=r.area(x-.64,x+.64,y-1.31,y+1.31)
        for j in range(rng.integers(4,11)):
            offset=rng.normal(0.,spread)
            centre=y+rng.uniform(-.55,.55)*length
            u=s-centre
            d=t-x-offset-u*dx
            half=rng.uniform(.019,.083)
            extent=length*rng.uniform(.39,1.16)
            hit=sat(1.63-(u/extent)**2-(d/half)**2)
            # Keep individual grains poking through the larger skips.
            hit*=sat(rng.uniform(.16,1.38,size=hit.shape))
            m[:,:,0]+=hit*gain*rng.uniform(.34,1.31)
            if gain<0.:
                m[:,:,2]+=hit*.148


def scars(r):
    """Small, sporadic tyre scrubs and chips exposing paler aggregate."""
    rng=np.random.default_rng(STONE_SEED)
    for i in range(N_SCARS):
        x=rng.uniform(2.02,7.11)
        y=rng.uniform(1474.,1745.)
        if 1676.<y<1703.:
            continue
        t,s,m=r.area(x-.48,x+.48,y-1.4,y+1.4)
        h=rng.uniform(.11,.57)
        for j in range(rng.integers(3,16)):
            xx,yy=rng.normal(x,.112),rng.normal(y,.34)
            width=rng.uniform(.012,.069)
            k=sat(1-((t-xx)/width)**2-((s-yy)/h)**2)
            m[:,:,0]+=k*rng.uniform(-.134,.16)


def exposed_grains(r):
    """Small, sparse clusters of exposed aggregate and the pitted tails
    behind them. 1 cm transverse sampling and 8.3 cm longitudinal coverage.
    Use the same field coordinates as everything else on the pavement.
    """
    rng=np.random.default_rng(STONE_SEED+1)
    x=rng.uniform(1.55,10.32,N_REVEALS)
    y=rng.uniform(1462.,1758.,N_REVEALS)
    density=rng.uniform(.28,1.,N_REVEALS)
    density*=1.-.24*sat((abs(x-4.)-1.)/1.9)
    for j in range(4):
        xx=x+rng.normal(0.,.042,N_REVEALS)
        yy=y+rng.normal(0.,.18,N_REVEALS)
        width=rng.uniform(.012,.049,N_REVEALS)
        length=rng.uniform(.083,.172,N_REVEALS)
        gain=density*rng.uniform(.13,.38,N_REVEALS)
        if j==2: gain*=-.66
        ix=np.searchsorted(r.t,xx)
        iy=np.searchsorted(r.s,yy)
        for i in range(-5,5):
            a=ix+i
            for k in range(-3,3):
                b=iy+k
                falloff=sat(1.-((r.t[a]-xx)/width)**2-((r.s[b]-yy)/length)**2)
                np.add.at(r.data[:,:,0],(b,a),falloff*gain)


def ravelled_mix(r):
    """Broken binder along older wheel paths. Tiny pale skips in patches
    of open texture, interspersed with dark pockets of missing aggregate.
    Full shutter travel here is ~0.6 m. Keep these short in *both* axes.
    """
    rng=np.random.default_rng(SPALL_SEED)
    n=N_SPALLS
    t=rng.uniform(1.35,10.5,n)
    s=rng.uniform(1464.,1750.,n)
    spread=rng.uniform(.032,.162,n)
    # Most survive on the lips of the tracks instead of down their centre.
    amplitude=.53+.47*sat(1.-abs(t-4.97)/2.3)
    amplitude*=rng.uniform(.62,1.12,n)
    amplitude*=sat((s-1465.)/14.)*sat((1750.-s)/20.)
    pale=rng.random(n)<.37
    rows=r.data[:,:,0]
    for _ in range(CHIPS_PER_SPALL):
        x=t+rng.normal(0.,spread)
        y=s+rng.normal(0.,2.6*spread)
        ix=np.searchsorted(r.t,x)
        iy=np.searchsorted(r.s,y)
        width=rng.uniform(.003,.012,n)
        # Some chips remain polished and some have dropped out. Keep
        # those two populations clustered by the state of their binder.
        light=np.logical_xor(pale,rng.random(n)<.18)
        gain=amplitude*rng.uniform(.72,1.26,n)
        tail=rng.uniform(.04,.61,n)
        for j in range(-3,3):
            k=ix+j
            profile=sat((width-abs(r.t[k]-x))/.007+.24)*gain
            mark=profile*np.where(light,.69,-.59)
            valid=profile>0.
            yy,xx=iy[valid],k[valid]
            np.add.at(rows,(yy,xx),mark[valid])
            np.add.at(rows,(yy-1,xx),(mark*tail)[valid])


def tread_scrubs(r):
    rng=np.random.default_rng(HISTORY_SEED+1)
    for x,y,length,spread in SCRUBS:
        t,s,m=r.area(x-.86,x+.86,y-length*.65,y+length*.65)
        slope=rng.uniform(-.057,.041)
        # Pale streaks of crushed stone interleaved with shorter black skips.
        for j in range(29):
            dx=rng.normal(0.,spread*.73)
            ds=rng.uniform(-.46,.46)*length
            halfwidth=rng.uniform(.014,.047)
            reach=rng.uniform(.19,.98)
            dark=(j%3==0)
            dist=abs(t-x-dx-slope*(s-y))
            tail=sat(1.-((s-y-ds)/reach)**2)*sat(1.-dist/halfwidth)
            if dark:
                m[:,:,2]+=tail*rng.uniform(.22,.64)
            else:
                m[:,:,0]+=tail*rng.uniform(.084,.24)


def rubber(r):
    rng=np.random.default_rng(TYRE_SEED)
    for sign in (-1,1):
        for direction in (1,-1):
            for k,track in enumerate(LANES):
                # Soft beds under the discrete streaks. 03 carries most traffic.
                x=sign*track
                start=(0 if direction==1 else LENGTH)
                t,s,m=r.area(x-2.,x+2.,*sorted((start,start+direction*1340.)))
                dy=(s-start)*direction
                w=sat(1-abs(t-x)/1.81)
                smear=sat((dy-105.)/212.)*sat((1330.-dy)/900.)
                m[:,:,2]+=w*smear*(.2,.33,.225)[k]*(1 if direction>0 else .71)
                for j in range(N_SKIDS):
                    x0=x+rng.normal(0,.53)
                    a=rng.uniform(113.,718.)
                    y=start+direction*a
                    h=rng.uniform(21.,256.)
                    width=rng.uniform(.102,.26)
                    t1,s1,n=r.area(x0-.94,x0+.94,*sorted((y,y+h*direction)))
                    u=(s1-y)*direction/h
                    d=abs(t1-x0-rng.uniform(-.65,.65)*u)
                    mark=sat(1.-d/width)*sat(22.*u)*(1-u)**1.34
                    n[:,:,2]+=mark*rng.uniform(.14,.51)


# Outline coordinates in a condensed, clipped-corner airport stencil.
ZERO=[(-2.4,-5.8),(-1.52,-7.),(1.52,-7.),(2.4,-5.8),(2.4,5.8),(1.52,7.),(-1.52,7.),(-2.4,5.8)]
STENCILS={
    '0':(ZERO,[(x*.49,y*.77) for x,y in ZERO]),
    '3':([(-2.4,7.),(2.4,7.),(2.4,5.3),(.13,.86),(1.5,.86),(2.4,-.45),(2.4,-5.74),(1.5,-7.),
          (-1.5,-7.),(-2.4,-5.74),(-2.4,-3.78),(-1.15,-3.78),(-1.15,-5.3),(1.15,-5.3),
          (1.15,-.85),(-1.27,-.85),(-1.27,.82),(1.04,5.3),(-2.4,5.3)],),
    '2':([(-2.4,5.64),(-1.52,7.),(1.52,7.),(2.4,5.64),(2.4,2.2),(-1.12,-4.23),(-1.12,-5.31),
          (2.4,-5.31),(2.4,-7.),(-2.4,-7.),(-2.4,-3.49),(1.12,2.91),(1.12,5.31),
          (-1.12,5.31),(-1.12,3.61),(-2.4,3.61)],),
    '1':([(-1.8,4.54),(-.5,7.),(.65,7.),(.65,-7.),(-.65,-7.),(-.65,4.52),(-1.8,3.15)],)
}


def ends(r):
    for direction,label in ((1,'03'),(-1,'21')):
        origin=0 if direction==1 else LENGTH
        for t in base.BARS_T:
            r.bar(t,origin+direction*(base.BAR_S+.5*base.BAR_L),base.BAR_W,base.BAR_L)
        for digit,offset in zip(label,(-DIGIT_OFFSET,DIGIT_OFFSET)):
            for loop,amount in zip(STENCILS[digit],(.96,0.)):
                r.polygon([(direction*(offset+DIGIT_SCALE*t), origin+direction*
                            (base.NUMBER_S+DIGIT_SCALE*s)) for t,s in loop],amount)
        for d,count in base.TOUCHDOWN:
            for side in (-1,1):
                for k in range(count):
                    r.bar(side*(7.3+k*2.8),origin+d*direction,1.8,22.,.91)


def stripes(r):
    # More binder shows through at old edges of the centre dashes, where
    # the wheels have been scrubbing the paint. Preserve all 49 marks.
    rng=np.random.default_rng(PAINT_SEED)
    for t,s in GHOSTS:
        r.bar(t,s,.41,28.,.072)
    for i,s in enumerate(base.DASHES):
        density=.84+.051*math.sin(i*2.194)
        t,y,m=r.area(-.34,.34,s,s+base.DASH_LEN)
        width=base.LINE_W*.5
        flake=np.interp(y,np.linspace(s,s+base.DASH_LEN,23),rng.uniform(-.017,.014,23))
        edge=sat((width-abs(t)+flake+.016)/.032)
        scoured=sat((abs(t)-.135)/.1)*rng.uniform(.075,.31,size=y.shape)
        m[:,:,1]=np.maximum(m[:,:,1],density*edge*(1.-scoured))
    # The port stripe turns out at the five apron mouths. The east edge
    # carries straight on. The stripe is a little greyer on the inland side.
    for sign in (-1,1):
        a,b=sorted((sign*(base.LINE_T-.5),sign*EDGE))
        limit=base.BAR_S+base.BAR_L
        t,y,m=r.area(a,b,limit,LENGTH-limit)
        offset=np.full_like(y,base.LINE_T)
        if sign<0:
            for exit_s,apron_s in base.LINKS:
                slope=(exit_s-apron_s)/(-base.TAXI_T-EDGE)
                half=.5*base.LINK_W*math.hypot(1.,slope)
                offset+=2.26*sat(1-(abs(y-exit_s)-half+2.2)/19.)**2
        edge=sat(5.5-21.*abs(abs(t)-offset))
        knots=np.arange(-1.,LENGTH+19.,9.)
        film=np.interp(y,knots,rng.uniform(.63,.92,len(knots)))
        m[:,:,1]=edge*(film+.021*sign)


def paint_repairs(r):
    rng=np.random.default_rng(PAINT_SEED+1)
    for side,y0,y1 in REPAINT:
        for lo,hi in ((y0,y0+.27*(y1-y0)),(y0+.31*(y1-y0),y1)):
            r.bar(side*base.LINE_T,(lo+hi)/2,.51,hi-lo,.98)
    for i,y in enumerate(ERASURES):
        t0=base.LINE_T*(-1 if i%2 else 1)
        t,s,m=r.area(t0-.32,t0+.32,y-5.,y+5.)
        side=math.copysign(1.,t0)
        # Where the outside course has been patched the old paint has
        # gone in islands. Let the loss reach partway into the stripe.
        erase=sat(1.26-abs(t-t0-.19*side)/.34-((s-y)/3.6)**2)
        for j in range(35):
            x,z=rng.normal(t0+.14*side,.12),rng.normal(y,2.41)
            pit=sat(1.-((t-x)/rng.uniform(.03,.1))**2-((s-z)/rng.uniform(.18,1.3))**2)
            erase=np.maximum(erase,pit)
        m[:,:,1]*=1.-.92*erase
        t,s,m=r.area(*sorted((side*EDGE,t0-.8*side)),y-6.,y+6.)
        boundary=side*(t-t0)+.2+.062*np.sin((s-y)*2.6+i)
        d=np.minimum(boundary,3.-abs(s-y+.43*boundary))
        m[:,:,0]-=.093*sat(1.+2.3*d)+.11*sat(1.-abs(d)/.25)


def nose_wear(r):
    """Old oxide and islands of lost paint on a few centre dashes."""
    rng=np.random.default_rng(PAINT_SEED+2)
    for start in NOSE_WEAR:
        t,s,m=r.area(-.26,.26,start,start+base.DASH_LEN)
        for sign in (-1,1):
            path=sign*.153+np.interp(s,np.linspace(start,start+base.DASH_LEN,6),
                                      rng.uniform(-.026,.026,6))
            faded=sat(1.-abs(t-path)/.116)
            blot=np.interp(s,np.linspace(start,start+base.DASH_LEN,24),
                           rng.uniform(.032,.53,24))
            m[:,:,1]*=1.-faded*blot
            for j in range(26):
                pos=rng.uniform(start,start+base.DASH_LEN)
                dx=rng.uniform(-.045,.066)
                streak=sat(1.-abs(t-path-dx)/rng.uniform(.02,.10)-
                           ((s-pos)/rng.uniform(.16,.98))**2)
                m[:,:,1]*=1.-.84*streak
        fade=sat(1.-abs(s-start-6.35-rng.uniform(-2.12,4.75)+t*1.3)/2.39)
        m[:,:,1]*=1.-.57*fade
        # The tail of the paint gun leaves a finer, more porous layer.
        m[:,:,1]*=1.-.18*sat((s-start-base.DASH_LEN+1.7)/1.7)


def turnouts(r):
    """Parameterise the guide curves by station, including the approach
    tangent at the link. Clip both ends before rasterising the stripe."""
    for i,(y,other) in enumerate(base.LINKS):
        sign = -1 if other>y else 1
        slope=(other-y)/(base.TAXI_T+EDGE)
        x0=-EDGE
        t,s,m=r.area(-EDGE,-.22,y-102.,y+102.)
        if i<N_LINK_LINES:
            u=np.linspace(0.,1.,540)
            if i==0:
                # South entry turns onto the centre after 03. Keep the curve
                # well to port while passing the 0.
                xx=x0*(1-u)**3-3*9.9*(1-u)**2*u-3*.58*(1-u)*u**2-.58*u**3
                ds=3*44.*(1-u)*u**2+54.*u**3
            else:
                xx=x0+(-.57-x0)*(1-(1-u)**2)
                ds=abs(slope)*(xx-x0)+49.*u**2
            along=sign*(s-y)
            dx=np.interp(along,ds,xx)
            cosine=np.interp(along,ds,np.gradient(ds)/np.hypot(np.gradient(ds),np.gradient(xx)))
            distance=abs(t-dx)*cosine
            # At the initial tangent of the south curve use the other axis.
            if i==0:
                distance=np.where((along<3.) & (t<-10.),abs(along-np.interp(t,xx,ds))*
                                  np.interp(t,xx,np.gradient(xx)/np.hypot(np.gradient(ds),np.gradient(xx))),distance)
                distance=np.where((along<3.) & (t>=-10.),1.,distance)
            wear_rng=np.random.default_rng(PAINT_SEED+31+i)
            stations=np.arange(0.,ds[-1]+3.,1.5)
            coat=np.interp(along,stations,wear_rng.uniform(.79,1.01,len(stations)))
            end=sat(1.-abs(along-ds[-1]*.66)/1.63)
            # A second coat of yellow, an old edge and a longer scuffed spot.
            lead=(along>-.01)*(along<ds[-1])*sat(1.-distance/.346)*coat*(1.-.62*end)
            faded=(along>4.)*(along<ds[-1]-9.)*sat(1.-abs((dx-t)*cosine-.23)/.117)
            m[:,:,1]=np.maximum(m[:,:,1],faded*.091*(t>dx-1.3))
            m[:,:,3]=np.maximum(m[:,:,3],lead)
        # Little fans of raked stone beyond the turning wheel. The unlined
        # north access has a perpendicular entry.
        if i==N_LINK_LINES:
            trail=abs(s-y-4.12)
        else:
            curve_y=y+sign*np.interp(t,xx,ds)
            div=np.interp(t,xx,np.gradient(xx)/np.hypot(np.gradient(ds),np.gradient(xx)))
            trail=abs((s-curve_y)*div-3.75)
        streak=1.-(t-x0)/15.
        rake=.072*sat(1.-trail/1.18)+.087*sat(1.-abs(trail-.29)/.243)
        m[:,:,0]+=sat(streak)*rake


def passing_rubber(r):
    """Older pairs of long, faint tracks near mid-field. In the pan
    these pass into and out of the hard wing shadow. The few late, black
    braking marks begin abruptly on one side and decay over many metres."""
    rng=np.random.default_rng(1146)
    for sign in (-1,1):
        for i in range(21):
            y=rng.uniform(1080.,1425.)
            length=rng.uniform(39.,126.) if i<11 else rng.uniform(9.,46.)
            x=rng.uniform(2.1,6.4)
            toe=rng.uniform(-.018,.02)
            side=rng.uniform(.57,.96)
            intensity=rng.uniform(.17,.465) if i<11 else rng.uniform(.36,.77)
            for offset in (0.,side):
                near=x+offset
                end=near+toe*length
                left=sign*(min(near,end)-.66)
                right=sign*(max(near,end)+.66)
                t,s,m=r.area(min(left,right),max(left,right),y,y+length)
                u=(s-y)/length
                d=t*sign-near-(s-y)*toe+.113*u*(1.-u)*4.
                grip=np.linspace(y,y+length,round(length/1.6))
                rubber=np.interp(s,grip,rng.uniform(.56,1.17,len(grip)))
                slow=sat(u*rng.uniform(8.,21.))*sat((1.-u)*rng.uniform(1.2,2.7))
                w=rng.uniform(.15,.263)
                tread=sat((w-abs(d))/.084)*(.71+.29*sat(abs(d)/.089))
                wear=sat(rubber*tread*slow*intensity)
                m[:,:,2]+=(1.-m[:,:,2])*wear
    # Nose-wheel residue crossing the paint in a different place on each
    # dash. Keep the old white at the outside, largely lost at the ridge.
    for start in (1120.,1180.,1240.,1300.,1360.,1420.,1540.,1660.,1780.,1840.,1960.):
        t,s,m=r.area(-.85,.85,start-3.,start+base.DASH_LEN+4.)
        drift=rng.uniform(-.37,.41)+rng.uniform(-.022,.017)*(s-start)
        for offset in (-.18,.18):
            k=abs(t-drift-offset)
            peak=rng.uniform(start+2.,start+base.DASH_LEN-2.)
            intensity=sat(1.-abs(s-peak)/rng.uniform(7.,16.))
            rub=sat(1.47-k/.112)*intensity
            m[:,:,2]+=rub*rng.uniform(.22,.57)
            m[:,:,1]*=1.-rub*rng.uniform(.42,.91)


def line_losses(r):
    """Older undercoat lies a hand's width past the fresh line. Erosion
    reaches in from the windward edge in long dark bites, not a dotted
    succession of holes. The dirty coat is dullest across dressed joints."""
    rng=np.random.default_rng(1264)
    for side in (-1,1):
        a,b=sorted((side*EDGE,side*(base.LINE_T-1.13)))
        t,s,m=r.area(a,b,1079.,1811.)
        d=t*side-base.LINE_T
        def mottles(step,lower,upper):
            k=np.arange(1072.,1820.+step,step)
            return np.interp(s,k,rng.uniform(lower,upper,len(k)))
        old=sat((.22-abs(d+.214+mottles(7.,-.036,.057)))/.1)
        old*=sat(mottles(15.,-1.07,.95)+mottles(1.2,-.26,.38))
        m[:,:,1]=np.maximum(m[:,:,1],old*.203)
        # Shallow bites and occasional lifts of nearly the whole width.
        k=sat(mottles(5.2,-.96,.94)+mottles(1.15,-.37,.375))
        broke=sat(.28+d*2.2+k+rng.normal(0.,.23,m.shape[:2]))
        m[:,:,1]*=1.-.87*broke*k
        spots=(1217.,1253.7,1256.4,1289.7,1301.4,1321.5,1346.4,
               1371.1,1392.9,1410.3,1427.6,1453.,1537.,1684.,1732.)
        for y in spots:
            loc=y+(rng.uniform(-13.,14.) if side>0 else 0.)
            length=rng.uniform(1.74,4.56)
            bite=.14+rng.uniform(-.07,.07)
            lo,hi=np.searchsorted(s[:,0],(loc-6.,loc+6.))
            dx=abs(d-bite-mottles(.55,-.102,.088)[lo:hi])
            lost=sat(1.7-dx/.37-((s[lo:hi]-loc)/length)**2)
            m[lo:hi,:,1]*=1.-lost*.94
            m[lo:hi,:,0]-=lost*.096
            m[lo:hi,:,3]*=1.-lost*.61
        # Short streaks of grass-coloured fines breaking over the faded
        # outside edge. Core of a fresh stripe remains white.
        spray=sat(mottles(5.,-.45,1.29)-.74*abs(d-.72)+mottles(.7,-.17,.22))
        m[:,:,3]+=spray*.32
        m[:,:,1]*=1.-.51*spray
        np.minimum(m[:,:,3],.48,out=m[:,:,3])


def flurries(r):
    """A little windblown sand has crept in from the seaward shoulder.
    The trace stays put and the fine, mobile fraction skims along it."""
    rng=np.random.default_rng(3518)
    # Only the tails reach into the outer reaches of the close pass.
    for t0,s0,length in ((8.5,1491.,17.),(9.72,1518.,12.),
                          (8.75,1588.7,32.),(8.3,1611.5,15.),
                          (9.1,1675.4,25.),(9.54,1704.8,13.)):
        t,s,m=r.area(6.8,12.,s0-length,s0+length)
        for j in range(rng.integers(5,12)):
            origin=t0+rng.normal(0,.48)
            y=s0+rng.normal(0.,length*.26)
            v=s-y
            w=t-origin-v*rng.uniform(.084,.18)
            pulse=sat(1.-(w/rng.uniform(.096,.48))**2-(v/(length*.48))**2)
            m[:,:,3]=np.maximum(m[:,:,3],pulse*rng.uniform(.025,.119))
        m[:,:,3]*=sat((t-6.8)/.61)*sat((12.-t)/.95)


def material(atlas):
    mat=bpy.data.materials.new('STRIP_Basalt • dry rolled mix')
    mat.use_nodes=True
    mat.diffuse_color=shared._linear('#646366')
    tree=mat.node_tree
    nodes=tree.nodes
    nodes.clear()
    def setv(socket,source):
        if isinstance(source,bpy.types.NodeSocket):
            tree.links.new(source,socket)
        else:
            socket.default_value=source
    def node(kind,label,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.label=label
        n.name='STRIP_'+label
        n.location=(x,y)
        return n
    def mul(a,b,label,x,y):
        n=node('Math',label,x,y)
        n.operation='MULTIPLY'
        setv(n.inputs[0],a)
        setv(n.inputs[1],b)
        return n.outputs[0]
    def mix(f,a,b,label,x,y,mode='MIX'):
        n=node('MixRGB',label,x,y)
        n.blend_type=mode
        for i,v in enumerate((f,a,b)):
            setv(n.inputs[i],v)
        return n.outputs[0]
    def remap(a,l,h,d,e,label,x,y):
        n=node('MapRange',label,x,y)
        for i,v in enumerate((a,l,h,d,e)):
            setv(n.inputs[i],v)
        return n.outputs[0]
    def scale(a,b,label,x,y):
        n=node('VectorMath',label,x,y)
        n.operation='MULTIPLY'
        setv(n.inputs[0],a)
        setv(n.inputs[1],b)
        return n.outputs[0]
    def noise(v,s,detail,label,x,y):
        n=node('TexNoise',label,x,y)
        n.noise_dimensions='2D'
        setv(n.inputs['Vector'],v)
        setv(n.inputs['Scale'],s)
        setv(n.inputs['Detail'],detail)
        return n.outputs['Fac']

    def photo(channel,vec,label,x,y):
        # Own these datablocks even if a neighbour also uses this scan.
        im=bpy.data.images.load(assets.path(STONE_MAP,channel),check_existing=False)
        im.name='STRIP_Stone.'+channel
        im.colorspace_settings.name='sRGB' if channel=='color' else 'Non-Color'
        tex=node('TexImage',label,x,y)
        tex.image=im
        setv(tex.inputs[0],vec)
        return tex.outputs[0]

    rgb=shared._linear
    coords=node('TexCoord','Survey',-3100,550)
    local=coords.outputs['Object']
    field=node('TexImage','Road plan • 03 to 21',-2740,1150)
    field.image=atlas
    field.extension='EXTEND'
    setv(field.inputs[0],coords.outputs['UV'])
    layer=node('SeparateColor','Batches / paint / rubber',-2370,1150)
    setv(layer.inputs[0],field.outputs['Color'])
    batch,paint,black=layer.outputs[:3]
    soil=field.outputs['Alpha']

    # Stone in metre coordinates. A slow drift breaks the optical repeat
    # without disturbing the geometry of the road markings or the tar.
    stone=scale(local,(1/STONE_M,1/STONE_M,1.),'Stone size',-2410,-1260)
    drift=node('TexNoise','Paver drift',-2730,-1490)
    drift.noise_dimensions='2D'
    setv(drift.inputs['Vector'],local)
    setv(drift.inputs['Scale'],.26)
    setv(drift.inputs['Detail'],1.)
    shift=node('VectorMath','Irregular pitch',-2170,-1270)
    shift.operation='ADD'
    setv(shift.inputs[0],stone)
    setv(shift.inputs[1],scale(drift.outputs['Color'],(.51,.51,.0),'Grain drift',-2420,-1500))
    plan=shift.outputs[0]
    grey=photo('color',plan,'Exposed basalt',-1920,-1010)
    relief=photo('disp',plan,'Pores',-1920,-1440)
    chip=remap(grey,.09,.296,.18,2.29,'Chips',-1590,-999)
    pitting=remap(relief,.45,.69,.54,1.2,'Scatter in the pores',-1580,-1440)

    # Three levels of history: binder weathered in broad courses, variations
    # in the ratio of gravel to fines, and the streaks left by the roller.
    tone=mul(batch,2.,'Seven screed passes',-2080,1080)
    coord=scale(local,(.57,.105,1.),'Along the run',-2720,550)
    broad=noise(coord,1.,2.5,'Weathering',-2450,530)
    # Preserve the undisturbed fields towards the shoulders.
    axis=node('SeparateXYZ','Road axes',-2730,880)
    setv(axis.inputs[0],local)
    lateral=node('Math','Centre distance',-2410,800)
    lateral.operation='ABSOLUTE'
    setv(lateral.inputs[0],axis.outputs[0])
    lane=remap(lateral.outputs[0],5.,16.,.63,.29,'Wheel polish',-2120,819)
    spread=mix(lane,(.5,.5,.5,1.),broad,'Untouched shoulder',-2150,536)
    col=mix(remap(spread,.30,.70,0.,1.,'Fading',-1910,542),
            rgb('#525356'),rgb('#807D78'),'Oxidised binder',-1910,223)
    col=mix(1.,col,tone,'Load changes',-1680,555,'MULTIPLY')
    grab=scale(local,(13.,5.17,1.),'Clumps',-2720,40)
    clumps=noise(grab,1.,2.,'Aggregate pockets',-2450,40)
    shape=remap(clumps,.235,.77,.48,1.51,'Clumped stone',-2180,40)
    col=mix(.53,col,shape,'Screed rake',-1450,550,'MULTIPLY')
    lanes=scale(local,(51.,9.24,1.),'Traffic',-2720,-440)
    rolled=noise(lanes,1.,1.3,'Long polish',-2450,-440)
    streaks=remap(rolled,.19,.81,.51,1.53,'Long grain',-2180,-440)
    col=mix(.39,col,streaks,'Roller streaks',-1210,550,'MULTIPLY')
    # A few denser pockets catch warmth where the field surface spalls.
    chips=remap(rolled,.696,.832,0.,.31,'Exposed grains',-1930,-440)
    grit=mul(chips,shape,'Isolated flecks',-1660,-310)
    col=mix(grit,col,rgb('#A29E96'),'Angular inclusions',-960,550)
    col=mix(.94,col,chip,'Dry grains',-730,550,'MULTIPLY')
    face=remap(batch,.84,1.,0.,.72,'Clean fractures',-1330,1330)
    col=mix(face,col,rgb('#C8C6C1'),'Chipped faces',-650,840)
    tar=remap(batch,.33,.16,0.,.81,'Hot bitumen',-980,1200)
    col=mix(tar,col,rgb('#362F32'),'Poured edge',-500,550)
    # Fine grains creep before the trades. Only the mobile fraction of dry
    # dust moves. It shares a bed with the fixed, encrusted sand. Rotate
    # object coordinates into wind axes, then advect along the wind.
    gust=node('Mapping','Wind across grade',-2740,1750)
    setv(gust.inputs['Vector'],local)
    setv(gust.inputs['Rotation'],(0.,0.,math.radians(base.WIND_FROM-base.HEADING)))
    offset=gust.inputs['Location']
    for b in range(-6,291,4):
        seconds=b/base.FPS
        offset.default_value[1]=4.19*seconds+.63*math.sin(2.38*seconds)+.12*math.sin(5.71*seconds)
        offset.keyframe_insert('default_value',index=1,frame=b)
    base.master(tree,linear=True)
    tree.animation_data.action.name='STRIP_Windblown fines'
    flow=scale(gust.outputs[0],(1.83,.37,1.),'Ribbons of fines',-2470,1750)
    flying=noise(flow,1.,1.3,'Fine sand',-2220,1750)
    blown=remap(flying,.39,.73,.61,1.68,'Skimming grains',-1950,1750)
    east=remap(axis.outputs[0],-1.,5.,0.,1.,'Seaward drift',-1860,1490)
    blown=mix(east,(1.,1.,1.,1.),blown,'Windward side',-1615,1640)
    sand=mul(soil,blown,'Dust ripples',-1355,1750)
    dust=remap(sand,0.,.51,0.,.81,'Fine ochre',-665,1200)
    col=mix(dust,col,rgb('#B4987A'),'Windward margin',-260,550)
    yellow=remap(soil,.60,.855,0.,.73,'Lead-in',-385,1200)
    col=mix(yellow,col,rgb('#CDA653'),'Turning enamel',-20,550)
    # Paint wears off high points. Leave visible aggregate in broken edges.
    tooth=mul(rolled,clumps,'Pore wear',-1330,-50)
    tooth=remap(tooth,.34,.56,1.,.19,'Lacunae',-1040,-50)
    chalk=mul(paint,tooth,'Chipped lines',-40,1130)
    col=mix(chalk,col,rgb('#C9C9C4'),'Broken white',220,550)
    skid=mix(clumps,rgb('#1D1E29'),rgb('#33323B'),'Scuffed rubber',200,980)
    col=mix(black,col,skid,'Contact residue',460,550)
    col=mix(1.,col,pitting,'Relief and voids',705,550,'MULTIPLY')

    # Different dry finishes. Dense rubber and the sealant take a low sheen,
    # while the porous weathered mix has a broad diffuse return.
    rough=remap(clumps,.26,.74,.66,.895,'Mastic',-755,-390)
    worn=remap(black,0.,.8,1.,.81,'Rubber polish',-500,-690)
    finish=mul(rough,worn,'Wheel lanes',-250,-390)
    seal=remap(tar,0.,1.,1.,.74,'Fresh seal',-45,-690)
    finish=mul(finish,seal,'Tar finish',250,-400)
    bump=node('Bump','Flush relief',660,-175)
    setv(bump.inputs['Height'],relief)
    setv(bump.inputs['Distance'],.0062)
    setv(bump.inputs['Strength'],.66)
    bsdf=node('BsdfPrincipled','Weathered macadam',1000,530)
    setv(bsdf.inputs['Base Color'],col)
    polished=remap(batch,.57,.87,1.,.68,'Polished stone',298,-733)
    finish=mul(finish,polished,'Surface wear',710,-522)
    setv(bsdf.inputs['Roughness'],finish)
    # An open, unpolished mix gives less of a sky reflection near the
    # shoulders, especially across the old patches at a grazing angle.
    exterior=remap(lateral.outputs[0],10.,19.,0.,1.,'Outer courses',-505,-1790)
    openmix=remap(batch,.19,.64,.095,.268,'Dry shoulders',-251,-1670)
    reflection=mix(exterior,(.30,.30,.30,1.),openmix,'Porous mix',174,-1360)
    tooth=remap(batch,.18,.93,.53,1.51,'Openness',-225,-1030)
    skid_gloss=remap(black,.09,.68,1.,.44,'Carbon dust',-234,-1270)
    spec=mul(tooth,skid_gloss,'Worn pores',212,-1050)
    spec=mul(reflection,spec,'Reflected sky',510,-970)
    burnish=remap(batch,.80,.975,1.,2.15,'Polished facets',780,-1200)
    track=remap(lateral.outputs[0],3.4,4.42,1.,0.,'Scrubbed lane',742,-1490)
    sheen=mix(track,(1.,1.,1.,1.),burnish,'Wheel burnish',1006,-1310)
    spec=mul(spec,sheen,'Exposed faces',1010,-995)
    setv(bsdf.inputs['Specular IOR Level'],spec)
    setv(bsdf.inputs['Normal'],bump.outputs[0])
    final=node('OutputMaterial','Surface at grade',1380,500)
    setv(final.inputs[0],bsdf.outputs[0])
    return mat


def pavement(collection,mat):
    """Exact top datum, tucked chipped bevel to the lower shoulder grade.
    Only the outermost few cm, beyond either line, have a bevel. The lower
    boundary is always at exactly +/- EDGE. At apron mouths use TAXI_Z.
    """
    name='STRIP_03.21 • moving pavement'
    mesh=bpy.data.meshes.new(name)
    ss=[]
    for lo,hi in zip(S_COORD,S_COORD[1:]):
        step=.78 if 975.<=lo<1460. else (2.7 if 1460.<=lo<2080. else 15.)
        ss.extend(np.linspace(lo,hi,math.ceil((hi-lo)/step),endpoint=False))
    ss.append(LENGTH)
    tt=sorted(set(T_COORD+PAVERS))
    rng=np.random.default_rng(SILL_SEED)
    ss=np.array(ss)
    zport=np.full_like(ss,base.SHOULDER_Z)
    for y,apron in base.LINKS:
        slope=(y-apron)/(-base.TAXI_T-EDGE)
        half=.5*base.LINK_W*math.hypot(1.,slope)
        zport+=(base.TAXI_Z-base.SHOULDER_Z)*sat((half+11.-abs(ss-y))/9.)
    knots=np.arange(0.,LENGTH+9.,7.)
    rough=np.interp(ss,knots,rng.uniform(.012,.071,len(knots)))
    h=len(ss)
    erode=(rough[:,None]*rng.uniform(.36,1.31,(h,2))).clip(.002,.081)
    erode[0,:]=erode[-1,:]=.001
    w=len(tt)+4
    verts=[]
    for j,y in enumerate(ss):
        verts.extend([(-EDGE,y,-.32),(-EDGE,y,zport[j])])
        verts.append((-EDGE+erode[j,0],y,Z))
        verts.extend((x,y,Z) for x in tt[1:-1])
        verts.append((EDGE-erode[j,1],y,Z))
        verts.extend([(EDGE,y,base.SHOULDER_Z),(EDGE,y,-.32)])
    top=[(i,i+1,i+w+1,i+w) for i in range(w*(h-1)) if i%w!=w-1]
    # Close both ends downwards. The skirt is buried below the join.
    for off in (0,w*(h-1)):
        ids=list(range(off,off+w))
        top.append(tuple(ids[::-1] if off==0 else ids))
    mesh.from_pydata(verts,[],top)
    mesh.update()
    uv=mesh.uv_layers.new(name='STRIP_Plan')
    coords=np.array(verts)
    uv_array=np.column_stack((np.interp(coords[:,0],T_COORD,T_PIXEL)/T_PIXEL[-1],
                              np.interp(coords[:,1],S_COORD,S_PIXEL)/S_PIXEL[-1]))
    idx=np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',idx)
    uv.data.foreach_set('uv',uv_array[idx].astype('f').ravel())
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(name,mesh)
    collection.objects.link(ob)
    ob.parent=base.field()


def build():
    collection=bpy.data.collections.new('STRIP')
    bpy.context.scene.collection.children.link(collection)
    r=Surface()
    for paint in (courses,repaving,joints,rubber,rollout,mill_repairs,hot_seals,
                  dragged_mix,lap_repairs,overband,scars,exposed_grains,ravelled_mix,tread_scrubs,
                  brake_traces,drifting_tracks,drag_skips,
                  margin_dust,oil,ends,stripes,paint_repairs,nose_wear,
                  edge_wear,edge_resurfacing,line_losses,passing_rubber,roller_stops,broken_lap,washed_course,flurries,turnouts):
        paint(r)
    pavement(collection,material(r.pack()))
