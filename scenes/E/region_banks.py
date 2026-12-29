"""E / BANKS • Low broken altocumulus above the dust.

All distances are metres. Each anchor is a single, irregular, hollow shell with
through holes, never a stack of transparent pieces. The field used to sculpt it
is discarded at build time. Per-vertex attributes encode light penetration
and extinction. E_Field supplies the moving light. The common SUN casts the
actual shadows, including the thin gaps between individual scraps.

Tuning by zero-based base.BANKS index. Bank 00 crosses S1 in soft focus.
02 crosses into blue near image centre, 03 and 05 cast onto LAND in S2.
07 just grazes the lower right on the long lens, 12 passes behind the tail
of 001 in S4. The rest of 07 is visible below the wing reflection in S5.
"""
import math
import bpy
import numpy as np
import base

SEED = 376053
OFFSETS = {2:101, 3:866, 5:29, 7:13}
ROLLS = {0:56, 2:89, 3:189, 4:22, 5:116, 7:168, 9:41, 12:109, 15:52}
BANK_COUNT = len(base.BANKS)
ACTIVE = (0, 2, 3, 4, 5, 7, 9, 11, 12, 13, 15, 16, 17)
SHEAR_LIMIT = 68.     # m, differential drift across a bank over several minutes
OVERTURN = 38.        # m of convection in mixed layers
RAFT_DROP = {2:342.}  # m below the main bank on its southern flank
PATH_SCALE = 1400.    # metres represented by one unit of the fourth path channel
PATH_STEPS = (32,67,106,146,191,241,298,364,440,527,624,737,862,1000,1160,1350)
# Zero-based indices in base.BANKS. The longest lens looks across 5 and 7.
CORES = (0, 2, 3, 5, 7, 12)
RAFTS = (0, 1, 2, 3, 5, 6, 7, 9, 11, 12, 15)
EXTRA_SHELVES = (2, 3, 5, 7, 12)                 # plus one for every bank
RECEDING = (0, 1, 3, 5, 7, 9, 13, 14, 15)
FRINGES = (0, 2, 3, 5, 7, 9, 12)
SPLITS = (2, 3, 5, 7, 12)
# A second updraught can start on the opposite lip of a gap, or trail low
# across the wind. Break up the repeated diagonal of the long bank axes.
SPLIT_SITES = {2:(.13,.55,.54), 12:(.19,-.52,.51)}
GUTTERS = (3, 5, 7)
WASTING = (1, 6, 13, 17)
STRAYS = (0, 2, 3, 5, 7, 9, 10, 12, 15)
HOLLOWS = (2, 3, 7)
TILTED = (1, 2, 3, 5, 9, 15)
TAILS = (0, 3, 7, 12, 15)
SHALLOW = {6:485, 13:465, 17:390}        # low relief, in metres
SOFT_SHADOWS = (0, 3, 13, 15)
PINHOLES = (3, 12)
SINGLE_GAP = (10, 17)                     # otherwise a bite from both sides
# Paired low knots whose smaller, separate shadows can clear the wing.
# Each tuple gives u, v, two radii, height, lift and count of side rolls.
SHADOW_KNOTS = {
    3: ((.92,-.08,.065,.148,.63,.066,5), (.484,.728,.108,.131,.56,.045,5)),
    5: ((-.745,.395,.104,.167,.76,.12,6), (-.785,.005,.075,.132,.47,.08,4)),
}
CURL_CLUSTERS = {2:21, 3:27, 5:21, 7:29, 12:18}
# Horizontal coarseness, footprint centre of lift, fractions of footprint
# radii for the main cell, height above its local condensation level, optical
# density. Small easterly scraps stay dilute under the nose of 001.
SHAPES = (
    (48, -.14, -.07, .32, .41,  910, .88),
    (66,  .28, -.16, .24, .45,  795, .62),
    (43, -.445, .47, .245,.28, 1190, .82),
    (33,  .695, .363,.163,.355,1230, .99),
    (39, -.21,  .32, .31, .37,  720, .79),
    (37,  .36,  .04, .22, .32,  915, .87),
    (55, -.30,  .21, .31, .33,  SHALLOW[6], .58),
    (24, -.16,  .12, .218,.348, 965, .99),
    (64, -.07, -.26, .34, .47,  850, .77),
    (66,  .07, -.27, .26, .29,  820, .71),
    (50,  .22,  .38, .30, .37,  780, .65),
    (54, -.18,  .27, .30, .40,  875, .77),
    (45, -.285, .475,.195,.286,1005, .78),
    (55,  .19, -.615,.376,.162, SHALLOW[13], .51),
    (85,  .23,  .04, .23, .36,  910, .58),
    (62,  .14, -.20, .237,.32,  815, .77),
    (54,  .27, -.12, .21, .36,  750, .50),
    (75, -.26,  .05, .20, .25,  SHALLOW[17], .42),
)


# Short wind-torn plumes, on the thin side of each raft. Their centres
# are (u,v, lift above the local condensation level), followed by radius
# in metres and number of knots. Preserve the large lanes of clear air.
TRAILS = {
    0: ((-.58,-.33,.34,155,4), (.28,-.16,.47,123,3),
        (-.83,-.39,.663,119,2)),
    2: ((-.28,.12,.46,136,4), (-.50,-.24,.27,156,4),
        (.035,.44,.53,122,2), (.37,-.37,.21,122,2)),
    3: ((-.31,.37,.19,132,2), (-.43,-.15,.26,140,3),
        (.32,.54,.39,160,3), (.64,-.27,.29,108,2),
        (.235,.29,.28,90,1), (-.054,.60,.22,123,2)),
    4: ((.44,-.28,.31,131,3), (.13,-.48,.23,127,3),
        (-.51,.23,.54,117,3), (.29,.62,.24,106,2)),
    5: ((-.40,.44,.32,142,3), (.19,.465,.39,105,2),
        (.66,-.21,.38,153,4), (-.42,-.18,.27,110,2),
        (.49,.535,.28,102,1)),
    7: ((-.46,.68,.67,96,3), (-.13,.68,.61,84,2),
        (.10,.65,.54,111,2), (.27,.70,.37,78,1),
        (-.67,.545,.62,78,2), (-.57,.63,.735,55,1),
        (-.376,.825,.63,57,2), (-.27,.655,.53,61,2)),
    9: ((-.53,-.14,.33,178,4), (-.125,.08,.57,166,3),
        (.46,-.05,.38,158,4), (.65,-.23,.30,150,2),
        (.48,.32,.30,141,1), (.533,.28,.34,115,2)),
    11: ((-.42,.46,.36,155,3), (.43,.41,.32,150,2)),
    12: ((-.565,.12,.35,154,3), (-.445,-.345,.29,158,3),
         (-.31,.76,.60,147,3), (.275,.19,.34,137,3),
         (.31,-.02,.24,107,2), (.54,-.113,.305,124,2),
         (.092,.62,.423,114,1), (.416,.352,.597,116,1)),
    16: ((-.185,-.06,.40,127,3),),
    17: ((.319,-.32,.44,138,2), (.222,-.433,.375,112,1),)
}


def noise_grid(rng, shape, pitches):
    """Continuous, nonperiodic noise. Resample the coarse lattice a dimension at a time."""
    count = [int(n/p)+3 for n,p in zip(shape,pitches)]
    a = rng.standard_normal(count, dtype=np.float32)
    for i,(n,p) in enumerate(zip(shape,pitches)):
        g = np.arange(n, dtype=np.float32)/p + rng.random()
        low = g.astype(np.int32)
        t = g - low.astype(np.float32)
        t = (t*t*(3-2*t)).reshape([n if j==i else 1 for j in range(len(shape))])
        a = np.take(a,low,i)*(1-t) + np.take(a,low+1,i)*t
    return a


class Bank:
    """Sculpt local axes before putting them on the curved moving Earth."""
    def __init__(self,i):
        self.i = i
        self.seed = SEED + OFFSETS.get(i,0)
        self.anchor = base.BANKS[i]
        x,y,top,self.a,self.b,twist = self.anchor
        self.step,self.u,self.v,self.w,self.d,self.rise,self.wet = SHAPES[i]
        self.rng = np.random.default_rng(self.seed+101*i)
        # About 3.6 to 4 km ASL, with dissipating wisps below.
        self.floor = top-self.rise
        self.c,self.s = math.cos(math.radians(twist)),math.sin(math.radians(twist))
        self.pitch = np.array([self.step,self.step,min(self.step,self.rise/12)],np.float32)
        self.start = np.array([-self.a,-self.b,-.26*self.rise],np.float32)
        shape = tuple(np.ceil((-2*self.start + (0,0,self.rise))/self.pitch).astype(int)+1)
        self.f = np.full(shape, -1000, np.float32)
        self.x,self.y,self.z = [np.arange(n,dtype=np.float32)*p+t for n,p,t in zip(shape,self.pitch,self.start)]
        self.xx = self.x[:,None,None]
        self.yy = self.y[None,:,None]
        self.zz = self.z[None,None,:]
        # Shear of the updraughts. The platform is lopsided and the tips
        # of the filaments veer independently along their length.
        self.U = self.xx/self.a
        self.V = self.yy/self.b
        self.slant = self.rng.choice((-1.,1.))*self.rng.uniform(.06,.13) if i in TILTED else 0.
        self.X = self.xx + self.zz*.19 + self.n2(550,480)*92 + self.n2(225,190)*39
        self.Y = self.yy + self.zz*.04 + self.n2(820,480)*110 + self.n2(285,205)*52
        self.Z = self.zz - self.rise*self.slant*self.U - self.n2(560,380)*47

    def n2(self,a,b):
        return noise_grid(self.rng,self.f.shape[:2],(a/self.step,b/self.step))[:,:,None]

    def plume(self,u,v,w,d,h,base_h=0.,haze=0.):
        """One buoyant parcel, dimensions in fractions of the local anchor.
        Smooth max joins all the parcels before the surface is extracted."""
        a,b,r = self.a,self.b,self.rise
        rx,ry = w*a,d*b
        rz = max(60,h*r*.67)
        elev = base_h*r+h*r-rz
        # Sparse windows on the grid, avoiding full-bank work at tuft scale.
        def band(vec,c,rad,margin):
            lo,hi=np.searchsorted(vec,(c-2*rad-margin,c+2*rad+margin))
            return slice(lo,hi)
        ix=band(self.x,u*a,rx,580)
        iy=band(self.y,v*b,ry,450)
        iz=band(self.z,elev,rz,260)
        dsq = ((self.X[ix,iy,iz]-u*a)/rx)**2 + ((self.Y[ix,iy,iz]-v*b)/ry)**2
        dsq += ((self.Z[ix,iy,iz]-elev)/rz)**2
        v0 = (1.-np.sqrt(dsq))*min(rx,ry,rz) - haze
        old = self.f[ix,iy,iz]
        old[:] = np.maximum(old,v0) + np.maximum(0,65-np.abs(old-v0))**2/260

    def bunch(self,u,v,w,d,h,lift=0.,sat=6,haze=0.):
        """A crest with subordinate rolls, each coming off a common base."""
        self.plume(u,v,w,d,h*.83,lift,haze)
        rand = self.rng.uniform
        for j in range(sat):
            angle = rand(0,math.tau)
            t = rand(.1,1.15)
            x,y = u+math.cos(angle)*w*t,v+math.sin(angle)*d*t
            size = rand(.21,.67)
            high = h*(1.05-.35*t)*rand(.6,1.21)
            self.plume(x,y,w*size,d*rand(.32,.77),high,lift+rand(-.04,.08),haze)

    def core(self):
        i,u,v,w,d = self.i,self.u,self.v,self.w,self.d
        self.bunch(u,v,w,d,1.,sat=12 if i in CORES else 6)
        if i in CORES:
            self.bunch(u-w*.45,v-.18*d,w*.76,d*.78,.88,-.08,7)
        if i in SPLITS:
            su,sv,sh=SPLIT_SITES.get(i,(.40 if u<0 else -.26, -.20 if v>0 else .16,.62))
            self.bunch(su,sv,w*.64,d*.68,sh,.015,5)

    def raft(self):
        # A long lower stratum split by vertical air lanes.
        v = -.58 if self.v>0 else .57
        self.bunch(-.10 if self.u>0 else .13,v,.29,.137,.32,-.035,6)
        if self.i in GUTTERS:
            self.bunch(-.27 if self.u>0 else -.08,v-.04,.20,.17,.28,-.06,4)
            xc = -.15 if self.u>0 else .1
            self.lane=(xc,v)

    def shelves(self):
        i,u,v,w,d=self.i,self.u,self.v,self.w,self.d
        self.bunch(min(u+w*1.46,.76),v-.12,.133,.18,.42,.06,5,23 if i in WASTING else 0.)
        for knot in SHADOW_KNOTS.get(i,()):
            self.bunch(*knot)
        if i in EXTRA_SHELVES:
            self.bunch(.46,-.43,.145,.14,.30,-.05,5)

    def background(self):
        self.bunch(-.49 if self.u>0 else .48,.48,.185,.17,.47,.01,6)

    def fringe(self):
        # Intermittent tatters along the flank. The five longer tails
        # break up in the direction of the crosswind.
        u,v,w=self.u,self.v,self.w
        count=9 if self.i in TAILS else 5
        for j in range(count):
            t=j/count
            self.plume(u-(.68+(.55+u)*t)*w-.19*t, v-.18*t+.09*math.sin(7*t),
                       .135-.068*t,.19-.107*t,.43-.21*t,.055+.16*t,12*t)
        if self.i in TAILS:
            self.bunch(-.66,-.38,.13,.075,.225,.05,3,14)

    def orphan(self):
        sites={0:(-.57,.52),2:(.67,-.41),3:(-.69,-.17),5:(-.48,-.56),
               7:(-.73,.26),9:(.74,.21),10:(-.54,-.11),12:(-.77,-.24),15:(.68,.19)}
        u,v=sites[self.i]
        self.bunch(u,v,.063,.118,.365,.09,4)

    def curls(self):
        """Scales of detached condensation. The youngest rolls blow off high
        flanks, older tatters form short streaks below the condensation line."""
        rng=np.random.default_rng(self.seed+35*self.i+402)
        r=rng.uniform
        # Sample the high part of the actual bank, then push *groups*
        # of boils out across the perimeter. Vary the radius within groups.
        ids=np.argwhere((self.f>10)&(self.f<75)&(self.Z>.36*self.rise))
        if not len(ids): return
        count=CURL_CLUSTERS.get(self.i,9)
        for ix,iy,iz in ids[rng.choice(len(ids),count,replace=True)]:
            u,v,z=self.X[ix,iy,iz]/self.a,self.Y[ix,iy,iz]/self.b,self.Z[ix,iy,iz]/self.rise
            radius=r(80,200)
            for j in range(rng.integers(2,6)):
                a=radius*r(.56,1.18)
                h=a/self.rise
                self.plume(u+r(-.8,.8)*radius/self.a,v+r(-.7,.7)*radius/self.b,
                           a/self.a,a*r(.76,1.24)/self.b,h*r(1.,1.75),z-.37*h)
        for j in range(count//2):
            u,v=r(-.80,.65),r(-.66,.66)
            if u*u+v*v>.73: continue
            # Threads in the lee of the main body
            for k in range(rng.integers(1,5)):
                size=r(75,170)*(1-.12*k)
                self.plume(u-.028*k,v+.038*k,
                           1.7*size/self.a,.84*size/self.b,1.5*size/self.rise,r(-.05,.13),5.)

    def billow(self,center,r):
        """A late roll enters after the broad shear has acted on the bank."""
        xl,yl,zl=center
        vs=[]
        for vec,p in zip((self.x,self.y,self.z),center):
            low,high=np.searchsorted(vec,(p-r*1.65,p+r*1.65))
            vs.append(slice(low,high))
        a,b,c=vs
        q=self.f[a,b,c]
        cap=r-np.sqrt((self.xx[a]-xl)**2+(self.yy[:,b]-yl)**2+
                      (self.zz[:,:,c]-zl)**2)
        # Small fusion radius leaves the occluded V between adjacent rolls.
        q[:]=np.maximum(q,cap)+np.maximum(0,24-np.abs(q-cap))**2/96

    def scallops(self):
        """A few clusters of broken rolling crests on the upstream faces."""
        rng=np.random.default_rng(self.seed+93*self.i+20)
        count=ROLLS.get(self.i,0)
        if not count: return
        shell=(self.f>-6)&(self.f<41)&(self.zz>.197*self.rise)&(self.zz<self.rise)
        if self.i in (4,9):
            # Isolated caps in the downward view. Pick out their shallow
            # flanks without raising the established crest or lowering its foot.
            shell &= (self.zz>.295*self.rise)&(self.zz<self.rise-286)
        pts=np.argwhere(shell)
        if not len(pts): return
        centers=pts[rng.choice(len(pts),count)]*self.pitch+self.start
        for p in centers:
            size=rng.uniform(68,158)
            self.billow(p,size)
            for j in range(rng.integers(1,6)):
                offset=rng.standard_normal(3)
                offset[2]+=.22
                offset=offset/np.linalg.norm(offset)
                self.billow(p+offset*size*rng.uniform(.75,1.35),size*rng.uniform(.47,.83))

    def streamers(self):
        """Detached ends of rolls incorporated in the same extinction field.

        The toes are drawn out westwards. Each progressively smaller knot has
        one exposed head and a less distinct lee. Leave holes between them.
        Slant is relative to the common wind, not to the footprint axes.
        """
        rng=np.random.default_rng(self.seed+791*self.i+506)
        for u,v,lift,width,count in TRAILS.get(self.i,()):
            angle=rng.uniform(-.32,.58)
            dx,dy=-math.cos(angle),-math.sin(angle)
            along=dx*self.c+dy*self.s
            across=dy*self.c-dx*self.s
            pos=np.array([self.a*u,self.b*v,lift*self.rise])
            phi=rng.uniform(0,math.tau)
            for j in range(count):
                r=width*(1.-.57*j/count)*rng.uniform(.83,1.09)
                # A little transverse wander breaks the rows. Resolve the
                # coarsest erosion at the surface, the finer one in the shader.
                if j:
                    a=r*rng.uniform(1.19,3.73)
                    b=1.36*r*math.sin(phi+j*1.51)
                    pos+=np.array([along*a-across*b,across*a+along*b,r*rng.uniform(-.63,.36)])
                if (pos[0]/self.a)**2+(pos[1]/self.b)**2 > .90: continue
                if pos[2]<.43*r or pos[2]>self.rise-.75*r: continue
                half=r*3.15
                sl=tuple(slice(*np.searchsorted(axis,(center-half,center+half)))
                         for center,axis in zip(pos,(self.x,self.y,self.z)))
                piece=self.f[sl]
                if not piece.size: continue
                x=self.xx[sl[0]]-pos[0]
                y=self.yy[:,sl[1]]-pos[1]
                z=self.zz[:,:,sl[2]]-pos[2]
                long=(along*x+across*y-.52*z)/r
                cross=(-across*x+along*y)/r
                # Split the lee edge and cut away hanging vapour.
                turbulence=noise_grid(rng,piece.shape,np.maximum(1.2,.84*r/self.pitch))
                ripple=noise_grid(rng,piece.shape,np.maximum(1.,.47*r/self.pitch))
                rz=r*rng.uniform(.59,.96)
                bend=.24*np.sin(long*2.5+phi+j)
                d=(long/(1.5+.27*np.tanh(long)))**2+(cross+bend)**2+(z/rz)**2
                puff=r*(1.-np.sqrt(d)+.28*turbulence+.16*ripple)
                puff=np.minimum(puff,self.rise*.995-self.zz[:,:,sl[2]])
                piece[:]=np.maximum(piece,puff)

    def apertures(self):
        """Off-centre warm intrusions eat into every bank. A couple of the
        larger ones make pinholes all the way along the solar ray."""
        i=self.i
        rng=np.random.default_rng(self.seed+71*i)
        for side in ((-1,1) if i not in SINGLE_GAP else (-1,)):
            du=self.u+side*self.w*rng.uniform(.92,1.32)
            dv=self.v-self.d*rng.uniform(-.6,.83)
            # A fork cut into the sides, tied into the same gust as the tufts.
            g=(self.X-du*self.a)*rng.uniform(.76,1.4)
            h=self.Y-dv*self.b+.46*g
            bite=(np.sqrt(g*g+h*h*.46)-rng.uniform(88,168))
            # Open from underneath and erode alternating sides of the tuft.
            bite += .46*np.maximum(0.,self.zz-.48*self.rise)
            np.minimum(self.f,bite,out=self.f)
        if i in PINHOLES:
            x,y,z=base.SUN_RAY
            sx=(self.c*x+self.s*y)/z
            sy=(self.c*y-self.s*x)/z
            a=self.xx-self.a*(self.u+.046)-(self.zz-.5*self.rise)*sx
            b=self.yy-self.b*(self.v-.085)-(self.zz-.5*self.rise)*sy
            a=a-.63*b+self.n2(225,245)*87
            b=b+self.n2(240,230)*59
            cut=np.sqrt(.86*a*a+.41*b*b)-148
            np.minimum(self.f,cut,out=self.f)

    def weather(self):
        """Turbulent cap, ragged lower margins and air channels."""
        i=self.i
        self.core()
        if i in RAFTS: self.raft()
        self.shelves()
        if i in RECEDING: self.background()
        if i in FRINGES: self.fringe()
        if i in STRAYS: self.orphan()
        self.curls()
        f=self.f
        for span,amplitude in ((520,68),(253,42)):
            if span < self.pitch[0]*1.12: continue
            q=noise_grid(self.rng,f.shape,(span*1.17,span,span*.82)/self.pitch)
            f += q*amplitude
        f -= 30
        # A broken condensation level. Dry intrusions scallop the underside.
        low = -.045*self.rise+self.n2(260,195)*49+self.n2(134,95)*23
        if i in HOLLOWS:
            low += .37*self.rise*np.exp(-((self.U-self.u)/(.7*self.w))**2-((self.V-self.v+.28)/.25)**2)
        np.minimum(f,self.Z-low,out=f)
        if i in GUTTERS:
            xc,yc=self.lane
            dx=np.abs(self.xx-xc*self.a+.23*self.yy+self.n2(270,290)*52)-133
            dy=np.abs(self.yy-yc*self.b)-.32*self.b
            np.minimum(f,np.maximum(dx,dy),out=f)
        self.apertures()
        self.scallops()
        for span,amplitude in ((154,34),(79,24),(40,17)):
            if span < self.pitch[0]: continue
            q=noise_grid(self.rng,f.shape,(span*1.11,span,span*.95)/self.pitch)
            f += amplitude*(.85*q-.36*np.abs(q)+.18)
        # Thin and scallop the few crests approaching the local inversion
        # before the top of the lattice. Avoid even a tiny clipped table top.
        self.streamers()
        roll=self.n2(290,175)*.054+self.n2(130,115)*.029
        ceiling=self.rise*(1.115+np.clip(roll,-.16,.045))-self.zz
        smooth=.102*self.rise
        f[:]=np.minimum(f,ceiling)-np.maximum(0.,smooth-np.abs(f-ceiling))**2/(4.*smooth)
        # At the inversion, erode the windward edge into separate tongues.
        # The thin isolated end of 03 breaks up well below its higher neighbour.
        # The mask fades out before the lower shelf. mesh_data enforces the crest height.
        if i in (3,7):
            if i == 7:
                ridge = np.clip((self.zz/self.rise-.82)*6.3,0.,1.)
                area = np.exp(-((self.U+.21)/.167)**2-((self.V+.06)/.244)**2)
            else:
                ridge = np.clip((self.zz/self.rise-.19)*4.,0.,1.)
                area = np.exp(-((self.U-.905)/.078)**2-((self.V+.31)/.175)**2)
            rng=np.random.default_rng(self.seed + 71*i + (1093 if i==7 else 1066))
            rough=noise_grid(rng,f.shape,(3.4,2.7,2.15))
            fine=noise_grid(rng,f.shape,(1.53,1.75,1.29))
            f += self.step * (1.51 if i==7 else 1.31) * area * ridge * (rough+.59*fine-.31)
        # Do not grow onto adjacent weather or leave a hard grid edge.
        np.minimum(f,(1-self.U**2-self.V**2)*self.b + self.n2(460,245)*55,out=f)
        f[0,:,:]=f[-1,:,:]=f[:,0,:]=f[:,-1,:]=f[:,:,0]=f[:,:,-1]=-130.
        regularize(f,self.step)


def regularize(field, step):
    """Resolve checkerboards on the lattice before building the dual shell.
    Diagonally touching pockets can leave pinched four-way seams. Let the
    sign at the least certain corner yield rather than losing whole rolls."""
    stride=np.array(field.strides)//field.itemsize
    flat=field.ravel()
    for turn in range(12):
        mask=field>0
        swaps=[]
        for k in range(3):
            l=(k+1)%3
            # Face corners in cyclic order, one slice for each axis.
            def corner(u,v):
                slices=[slice(None)]*3
                slices[k]=slice(1,None) if u else slice(None,-1)
                slices[l]=slice(1,None) if v else slice(None,-1)
                return mask[tuple(slices)]
            a,b,c,d=corner(0,0),corner(1,0),corner(1,1),corner(0,1)
            hits=np.column_stack(np.nonzero((a!=b)&(b!=c)&(c!=d)))
            if not len(hits): continue
            ids=(hits@stride)[:,None]+np.array([0,stride[k],stride[k]+stride[l],stride[l]])
            densities=flat[ids]
            cost=np.abs(densities)
            # A persisting tie favours clear air.
            if turn>2: cost[densities<0]=1e7
            swaps.append(ids[np.arange(len(hits)),np.argmin(cost,axis=1)])
        if not swaps: return
        which=np.unique(np.concatenate(swaps))
        flat[which]=np.where(flat[which]>0,-1.,1.)*step*(.29+.09*turn)


def surface_net(field):
    """Dual quads around sign-changing edges. One vertex per boundary cell,
    averaged from its interpolated crossings. Positive means inside."""
    occupied=field>0
    strides=np.array(field.strides)//field.itemsize
    ids=[]
    pt=[]
    for k in range(3):
        a,b=(k+1)%3,(k+2)%3
        p=np.column_stack(np.nonzero(np.diff(occupied,axis=k)))
        ind=p @ strides
        start=field.ravel()[ind]
        end=field.ravel()[ind+strides[k]]
        pts=p.astype(np.float32)
        # Avoid sub-centimetre slivers in the large coordinate frame.
        pts[:,k]+=np.clip(start/(start-end),.03,.97)
        signs=(start>0)
        # CCW seen from outside
        offsets=np.array([0,strides[a],strides[a]+strides[b],strides[b]])
        corners=ind[:,None]-offsets
        corners[~signs]=corners[~signs,::-1]
        ids.append(corners)
        pt.append(pts)
    corners=np.concatenate(ids)
    pts=np.concatenate(pt)
    keys,sort=np.unique(corners.ravel(),return_inverse=True)
    count=np.bincount(sort)
    # A cube with isolated antipodal corners contains two disjoint patches,
    # each bounded by three crossings. Give them distinct dual vertices.
    candidates=np.flatnonzero(count==6)
    xyz=np.indices((2,2,2)).reshape(3,-1).T
    signs=occupied.ravel()[keys[candidates,None]+xyz@strides]
    total=signs.sum(axis=1)
    split=((total==2)|(total==6)) & (signs==signs[:,::-1]).all(axis=1)
    targets=candidates[split]
    if len(targets):
        minority=signs[split]!=(total[split,None]>4)
        axes=2*xyz[np.argmax(minority,axis=1)]-1
        center=np.column_stack(np.unravel_index(keys[targets],field.shape))+.5
        patch=np.full(len(keys),-1,np.int32)
        patch[targets]=np.arange(len(targets))
        usage=np.flatnonzero(patch[sort]>=0)
        j=patch[sort[usage]]
        one_side=np.sum((pts[usage//4]-center[j])*axes[j],axis=1)>0
        sort[usage[one_side]]=len(keys)+j[one_side]
        count=np.bincount(sort)
    points=np.column_stack([np.bincount(sort,weights=np.repeat(x,4))/count for x in pts.T])
    return points.astype(np.float32),sort.reshape(-1,4).astype(np.int32)


def sample(points, *grids):
    """Trilinear lookup. Reuse corner indices for all coincident fields."""
    grid=grids[0]
    xyz=np.clip(points,0,np.asarray(grid.shape,np.float32)-1.001)
    low=xyz.astype(np.int32)
    f=xyz-low.astype(np.float32)
    x,y,z=f.T
    steps=(np.asarray(grid.strides)//grid.itemsize).astype(np.int32)
    index=low@steps
    dx,dy,dz=steps
    # All channels share a C-contiguous lattice.
    ix=index+dx
    iy=index+dy
    ixy=ix+dy
    iz=index+dz
    xz=ix+dz
    yz=iy+dz
    ixyz=ixy+dz
    a,b,c=1-x,1-y,1-z
    def read(v):
        face1=(v[index]*a+v[ix]*x)*b+(v[iy]*a+v[ixy]*x)*y
        face2=(v[iz]*a+v[xz]*x)*b+(v[yz]*a+v[ixyz]*x)*y
        return face1*c+face2*z
    return tuple(read(g.ravel()) for g in grids)


# The mount travels 88 km. At both ends of each stretch of travel,
# estimate which faces become opaque as the sightline changes. These
# columns describe geometry only. Light stays live in the shared field.
PATH_TIMES = (-150., -146.5, -108., -102., -46., -40.75, -7., 0., 6.5)


def light_depth(rho, pitch, ray):
    """Path of the light through each bank. Sweep from top down, carrying
    forward the slanted integrated thickness. The bilinear filter emulates
    some diffusion as the length of the path increases."""
    length = pitch[2]/ray[2]
    dx,dy = ray[:2]*length/pitch[:2]
    inc_x,inc_y = -int(np.sign(dx)), -int(np.sign(dy))
    dx,dy = abs(dx),abs(dy)
    def advect(a):
        x = a*(1-dx) + np.roll(a,inc_x,axis=0)*dx
        y = x*(1-dy) + np.roll(x,inc_y,axis=1)*dy
        y[0,:]=y[-1,:]=y[:,0]=y[:,-1]=0
        return y
    col=np.zeros_like(rho)
    for k in range(rho.shape[2]-2,-1,-1):
        z = rho[:,:,k]*(.5*length)
        col[:,:,k] = z + advect(col[:,:,k+1]+rho[:,:,k+1]*(.5*length))
    return col


def lateral_light(bank,rho,pitch):
    """Fraction of the eastern opening visible from inside the cloud.
    The bright band illuminates from the side even after the zenith goes dark.
    Sweep along the fastest lattice axis so advection stays within one cell.
    Integral over the two sectors is broad enough to soften a hard terminator.
    """
    gap = np.zeros_like(rho)
    for x,y,z,w in ((.91,.38,.085,.57),(.25,.95,.13,.43)):
        ray=np.array([bank.c*x+bank.s*y,bank.c*y-bank.s*x,z],np.float32)
        ray/=np.linalg.norm(ray)
        main=int(np.argmax(np.abs(ray/pitch)))
        axes=[(main+1)%3,(main+2)%3,main]
        direction=ray[axes]
        order=1 if direction[2]>0 else -1
        direction[2]*=order
        r=rho.transpose(axes)[:,:,::order]
        depth=light_depth(r,pitch[axes],direction)
        gap.transpose(axes)[:,:,::order] += w*np.exp(-depth/240.)
    return gap


def transfer(bank,p,pitch,position,t,depth,sky_light,rho,slit):
    """Integrate near-side light through each rolling front, at the angle
    seen from flight level. A little clear air between two folds transmits
    light from the deeper fold. A resolved gap leaves a separate crossing."""
    # Project the ray onto the local twisted axes of the lattice.
    xyz=position.copy()
    xyz[:,:2] -= np.array((base.VEL.x*t,base.VEL.y*t),np.float32)
    xyz[:,2] += (base.SPEED*t)**2/(2*base.R)
    dx,dy,dz=xyz.T
    ray=np.column_stack((bank.c*dx+bank.s*dy,bank.c*dy-bank.s*dx,dz))
    ray /= np.linalg.norm(ray,axis=1,keepdims=True)*pitch
    length = 103./bank.wet
    weight = np.ones(len(p),np.float32)
    on = np.ones_like(weight)
    light = np.zeros_like(weight)
    sky = np.zeros_like(weight)
    east = np.zeros_like(weight)
    reach_sum = np.zeros_like(weight)
    # Break along a real dry channel. Allow a little slack at the first
    # point for interpolation between the scalar field and dual surface.
    tolerance=160.+.65*bank.step
    last=0
    for reach in PATH_STEPS:
        q=p+ray*((last+reach)*.5)
        dist,density,tau,day,rim=sample(q,bank.f,rho,depth,sky_light,slit)
        on *= np.clip((dist+tolerance)/(tolerance-65.),0,1)
        value=weight*on*(1.-np.exp(density*((last-reach)/length)))
        light += value*np.exp(-tau/110.)
        sky += value*day
        east += value*rim
        reach_sum += value*((reach+last)*.5)
        weight -= value
        last=reach
    opacity=1.-weight
    # Store the first four integrals together. The fourth channel is
    # the weighted first moment of depth, not the opacity used by Cycles.
    return np.column_stack((opacity,light,sky,reach_sum/PATH_SCALE,east))


def sky_fraction(rho,pitch,primary):
    """Diffuse penetration comes from the whole sky, including light from
    the open sides of each hollow. Integrate four broad sectors and sunward sky."""
    sky=np.exp(-primary/452.)*.24
    for a,b in ((.78,.36),(-.36,.78),(-.78,-.36),(.36,-.78)):
        ray=np.array([a,b,1.],np.float32)
        ray /= np.linalg.norm(ray)
        sky += .19*np.exp(-light_depth(rho,pitch,ray)/395.)
    return sky


def diffuse_paths(faces, point_count):
    """Diffuse the view samples only along the cloud skin. A loose wisp
    receives no data from its neighbours across a gap, even a narrow one."""
    src=faces.ravel()
    dst=faces[:,[1,2,3,0]].ravel()
    # Every edge is shared by two oppositely wound quads.
    degree=np.bincount(dst,minlength=point_count).astype(np.float32)
    def smooth(path):
        mean=np.column_stack([np.bincount(dst,weights=component[src])/degree for component in path.T])
        # This radius is below one cell. In particular it removes high
        # contrast pinstripes where a line of sight skims a very narrow fold.
        return (.49*path+.51*mean).astype(np.float32)
    return smooth


def droplet_density(bank):
    """Mixed-out pockets on two scales. Use the same interior for light
    penetration, transmitted sunlight and optical paths back to the lens."""
    rng=np.random.default_rng(bank.seed+399+bank.i*114)
    vapour = np.clip((bank.f+1)/155,0,1)
    moist = noise_grid(rng,bank.f.shape,(320.,248.,184.)/bank.pitch)
    mist = noise_grid(rng,bank.f.shape,(135.,112.,92.)/bank.pitch)
    return vapour*np.clip(1.+.39*moist+.32*mist,.18,1.68)


def bake(bank,p,pitch,position,faces):
    rho = droplet_density(bank)
    x,y,z=base.SUN_RAY
    sun=np.array([bank.c*x+bank.s*y,bank.c*y-bank.s*x,z],np.float32)
    depth=light_depth(rho,pitch,sun)
    sky_light=sky_fraction(rho,pitch,depth)
    result = {'BANKS_Column': sample(p,depth)[0]/355.}
    soften=diffuse_paths(faces,len(p))
    slit=lateral_light(bank,rho,pitch)
    # Store the nine low-angle integrals as three vectors.
    east=[]
    for j,t in enumerate(PATH_TIMES):
        view=soften(transfer(bank,p,pitch,position,t,depth,sky_light,rho,slit))
        result['BANKS_Path%d'%j]=view[:,:4]
        east.append(view[:,4])
    for k in range(3):
        result['BANKS_East%d'%k]=np.column_stack(east[3*k:3*k+3])
    return result


def mesh_data(bank):
    bank.weather()
    points,faces=surface_net(bank.f)
    local=points*bank.pitch+bank.start
    x,y,top=bank.anchor[:3]
    z=local[:,2]
    z0=max(3110.,bank.floor-.18*bank.rise)
    asl=z0+(top-z0)*(z-z.min())/(z.max()-z.min())
    # The southern raft has sagged below the condensation level in the
    # westerly group. Let the higher northerly fragments pass it in depth.
    if bank.i in RAFT_DROP:
        u,v=local[:,0]/bank.a,local[:,1]/bank.b
        low=np.clip((.13-v)/.41,0,1)*np.clip((u+.44)/.49,0,1)
        asl-=RAFT_DROP[bank.i]*(low*low*(3.-2.*low))
    xx=x+bank.c*local[:,0]-bank.s*local[:,1]
    yy=y+bank.s*local[:,0]+bank.c*local[:,1]
    root=base.geo(x,y,bank.floor)
    # Include the local tangent slope even across one bank.
    zz=np.fromiter((base.geo(float(a),float(b),float(h)).z
                    for a,b,h in zip(xx,yy,asl)), np.float32, count=len(xx))
    co=np.column_stack((xx-x,yy-y,zz-root.z))
    pitch=bank.pitch.copy()
    pitch[2]*=(top-z0)/(z.max()-z.min())
    lighting=bake(bank,points,pitch,np.column_stack((xx,yy,zz)),faces)
    lighting['BANKS_Lift']=np.clip((asl-z0)/(top-z0),0.,1.)
    return root,co,faces,lighting


def weather_material():
    """One material. Direct exposure comes entirely through E_Umbra.
    Scattered radiance uses the same position and the same encounter clock."""
    m = bpy.data.materials.new('BANKS_EMIT_Dusty_altocumulus')
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    tree = m.node_tree
    tree.nodes.clear()
    rows = {}
    def place(n,x):
        # Reserve extra space for Noise, Geometry and Light Path nodes.
        gap = {'TEX_NOISE':550,'NEW_GEOMETRY':405,'LIGHT_PATH':505}.get(n.type,330)
        y = rows.get(x,0)
        n.location=(x*235,y)
        rows[x]=y-gap
        return n
    def put(a,b):
        if isinstance(a,bpy.types.NodeSocket): tree.links.new(a,b)
        else: b.default_value=a
    def node(kind,x,inputs=(),label=''):
        n=place(tree.nodes.new('ShaderNode'+kind),x)
        for i,v in enumerate(inputs):
            if v is not None: put(v,n.inputs[i])
        if label: n.label=label
        return n
    def op(kind,a,b,x):
        n=node('Math',x)
        n.operation=kind
        put(a,n.inputs[0])
        put(b,n.inputs[1])
        return n.outputs[0]
    def mul(a,b,x): return op('MULTIPLY',a,b,x)
    def add(a,b,x): return op('ADD',a,b,x)
    def inv(a,x): return op('SUBTRACT',1.,a,x)
    def ramp(a,lo,hi,dark,light,x,label=''):
        n=node('MapRange',x,label=label)
        n.interpolation_type='SMOOTHSTEP'
        for i,v in enumerate((a,lo,hi,dark,light)): put(v,n.inputs[i])
        return n.outputs[0]
    def tint(a,c1,c2,x):
        return node('MixRGB',x,(a,(*c1,1.),(*c2,1.))).outputs[0]
    field=place(base.field(tree),-2).outputs
    partial=field['Partial']
    geo=node('NewGeometry',-2).outputs
    path=node('LightPath',-2).outputs
    def dot(a,b):
        n=node('VectorMath',-1)
        n.operation='DOT_PRODUCT'
        put(a,n.inputs[0])
        put(b,n.inputs[1])
        return n.outputs['Value']
    slope=dot(geo['Normal'],base.SUN_RAY)

    def attr(label,kind='Vector'):
        prop=node('Attribute',-3)
        prop.attribute_name='BANKS_'+label
        return prop.outputs[kind] if kind else (prop.outputs['Vector'],prop.outputs['Alpha'])
    column=attr('Column','Fac')
    height=attr('Lift','Fac')
    slots=[s for k in range(3)
           for s in node('SeparateXYZ',-2,[attr('East%d'%k)]).outputs]
    horizon=slots[0]
    values,length=attr('Path0',None)
    for j in range(1,len(PATH_TIMES)):
        fade=ramp(field['Seconds'],PATH_TIMES[j-1],PATH_TIMES[j],0.,1.,-1)
        v,d=attr('Path%d'%j,None)
        values=node('MixRGB',j-1,[fade,values,v]).outputs[0]
        length=node('MixRGB',j-1,[fade,length,d]).outputs[0]
        horizon=node('MixRGB',j-1,[fade,horizon,slots[j]]).outputs[0]
    opacity,raw_light,raw_sky=node('SeparateXYZ',len(PATH_TIMES)-1,[values]).outputs
    # Premultiplied interpolation across the most sharply turning facets.
    denominator=add(opacity,.008,4)
    light=op('DIVIDE',raw_light,denominator,5)
    sky=op('DIVIDE',raw_sky,denominator,5)
    opening=op('DIVIDE',horizon,denominator,6)
    params=node('ObjectInfo',-2).outputs['Color']
    wet,soft,speed=node('SeparateXYZ',-1,[params]).outputs
    tc=node('TexCoord',-2)
    def eddy(vector,scale,x):
        n=node('TexNoise',x)
        put(vector,n.inputs['Vector'])
        for socket,val in (('Scale',scale),('Detail',3.25),('Roughness',.57),('Distortion',.25)):
            n.inputs[socket].default_value=val
        return n.outputs['Fac']
    # Interior eddies are seen between the front surface and the mean
    # scattering depth. Fine shreds ride the skin and follow its shear.
    view=node('VectorTransform',-1,[geo['Incoming']])
    view.vector_type='VECTOR'
    view.convert_from='WORLD'
    view.convert_to='OBJECT'
    reach=op('DIVIDE',length,denominator,6)
    sample_shift=node('VectorMath',6)
    sample_shift.operation='SCALE'
    put(view.outputs[0],sample_shift.inputs[0])
    put(mul(reach,PATH_SCALE*.68,7),sample_shift.inputs[3])
    inner_pos=node('VectorMath',8,[tc.outputs['Object'],sample_shift.outputs[0]])
    inner_pos.operation='SUBTRACT'
    # Fine droplets slide relative to the large overturning lobes at
    # about 1.5 to 3 m/s. Use the same wind for sun rays and eye rays.
    # Scale the movement with the visible gusts at different heights.
    wind=node('VectorMath',3,label='Westward shear in metres')
    wind.operation='SCALE'
    put((2.92,.61,-.68),wind.inputs[0])
    span=mul(field['Seconds'],speed,1)
    put(mul(span,ramp(height,.13,.89,.71,1.14,2),3),wind.inputs[3])
    def advected(p):
        n=node('VectorMath',4,[p,wind.outputs[0]])
        n.operation='ADD'
        return n.outputs[0]
    coords=advected(inner_pos.outputs[0])
    shift=node('VectorMath',-1)
    shift.operation='ADD'
    put(coords,shift.inputs[0])
    put(tuple(32*q for q in base.SUN_RAY),shift.inputs[1])
    fray=eddy(coords,.008,0)
    rill=eddy(shift.outputs[0],.008,0)
    skin=advected(tc.outputs['Object'])
    rip=eddy(skin,.027,0)
    humid=eddy(tc.outputs['Object'],.00162,1)
    relief=op('SUBTRACT',fray,rill,1)
    # The first two scattering lengths resolve larger shadow pockets.
    # A change in sunward density darkens one shoulder of a roll and
    # lights the other. Keep this tied to the same flowing condensate.
    upstream=node('VectorMath',0)
    upstream.operation='ADD'
    put(coords,upstream.inputs[0])
    put(tuple(88.*q for q in base.SUN_RAY),upstream.inputs[1])
    parcel=eddy(coords,.0039,1)
    shade=eddy(upstream.outputs[0],.0039,1)
    hollow=op('SUBTRACT',parcel,shade,2)
    fine=add(ramp(fray,.29,.71,-.21,.21,1),ramp(rip,.28,.72,-.14,.14,1),2)
    # Let turbulence disintegrate the low-density edges. Keep a full path
    # through a large cell opaque, no dark creases on overlapping folds.
    body=add(opacity,mul(mul(opacity,inv(opacity,4),5),mul(fine,3.7,4),6),7)
    veil=ramp(height,-.055,.49,.42,1.,4,'Dust at the base')
    clumps=mul(body,ramp(humid,.29,.73,.82,1.12,3),4)
    alpha=mul(ramp(clumps,-.02,1.07,0.,.99,5),veil,6)
    # Sunlight transmitted to the land. The diminishing crescent sharpens
    # the transition without making a cast darker once direct light is gone.
    local_fray=ramp(eddy(skin,.010,0),.28,.72,-.102,.102,1)
    fringe=add(column,add(local_fray,ramp(rip,.27,.73,-.065,.065,1),2),3)
    broad=ramp(fringe,-.115,add(.485,mul(.176,soft,0),1),.002,.986,3,'Extended source')
    # The fringe of torn cloud stays softer than the dense heads even
    # at the narrowest crescent. The holes remain open onto the sand.
    limits=ramp(humid,.31,.68,.297,.247,2,'Diffuse shelf margins')
    tight=ramp(fringe,.169,limits,0.,.999,3,'Narrow crescent')
    width=ramp(partial,.738,.777,.01,1.,2,'Penumbra width')
    shadow=add(mul(width,broad,4),mul(inv(width,3),tight,4),5)
    switch=path['Is Shadow Ray']
    air=ramp(field['Range'],18000.,92500.,.945,.285,4)
    vis=add(mul(inv(switch,5),mul(alpha,air,7),8),mul(mul(shadow,switch,6),wet,7),9)
    vis=mul(vis,inv(geo['Backfacing'],7),10)
    vis=mul(vis,inv(field['Fade'],8),11)
    # Scattered light penetrates the thin ridges more easily than the core.
    # Cool shoulders and a smaller, brighter core to the warm light.
    # The detail on a retreating edge comes from extinction, not a Fresnel rim.
    lit=add(mul(op('POWER',light,1.16,5),1.72,6),mul(sky,.226,6),7)
    # Brightest patches are warm exposed crowns. Shadowed facets get a
    # cooler diffuse contribution from the common world.
    carve=mul(ramp(slope,-.72,.90,.98,1.04,2),ramp(height,.14,.79,.625,1.17,3),4)
    top=mul(carve,add(.099,lit,8),9)
    # Clear ridges hold finer contrast than hollow or evaporating sides.
    change=mul(ramp(relief,-.245,.25,-.28,.332,5),ramp(light,.0,.64,.185,1.04,6),7)
    change=mul(change,ramp(humid,.27,.68,.68,1.29,5),8)
    depth_shade=mul(ramp(hollow,-.29,.26,-.207,.192,5),ramp(height,.13,.68,.25,1.,5),7)
    texture=add(add(1.,depth_shade,8),change,9)
    detail=mul(texture,ramp(rip,.24,.74,.96,1.042,5),10)
    top=mul(top,detail,10)
    flank=ramp(light,.04,.64,.0,1.,7,'Depth of the warm return')
    pale=tint(flank,(.176,.204,.258),(.344,.27,.196),8)
    bounce=node('MixRGB',9,[field['Sky'],(.010,.015,.030,1.),pale]).outputs[0]
    scatter=mul(top,ramp(partial,-.02,.57,.071,1.,3),11)
    haze=node('Emission',12,(bounce,scatter),'Skylight in suspension')
    # Diffuse skylight wraps around the droplets even in hollows facing
    # away from the sun. Its path through the bank is baked per vertex.
    fill=tint(sky,(.024,.031,.047),(.043,.055,.073),5)
    blue=mul(add(.173,mul(.689,partial,8),9),ramp(height,.0,.81,.59,1.06,8),10)
    # Light from the low eastern strip. Keep the folds facing into the
    # bank cold even when the white overhead light has disappeared.
    fraction=ramp(opening,.025,.58,.018,1.,8,'Low sky between billows')
    lifted=ramp(height,.17,.93,.12,1.,8)
    slit=mul(mul(lifted,fraction,9),detail,10)
    slit_color=tint(field['Sky'],(.020,.018,.015),(.033,.028,.021),10)
    gap=node('Emission',12,(slit_color,slit),'Eastern horizon through dust')
    cold=node('Emission',12,(fill,blue),'Diffuse light between lobes')
    inner=node('AddShader',13,[cold.outputs[0],gap.outputs[0]])
    # High diffuse roughness, no specular lobe. Keep the cold side legible.
    albedo=tint(sky,(.064,.076,.088),(.179,.188,.197),8)
    diffuse=node('BsdfDiffuse',9,(albedo,.94))
    ambient=node('AddShader',13,[inner.outputs[0],haze.outputs[0]])
    both=node('AddShader',14,[diffuse.outputs[0],ambient.outputs[0]])
    tr=node('BsdfTransparent',10)
    mix=node('MixShader',14,[vis,tr.outputs[0],both.outputs[0]])
    node('OutputMaterial',15,[mix.outputs[0]])
    # Nodes are created in dependency order. If the flight baseline has
    # many sample points, push their consumers right of the mix chain.
    for n in tree.nodes:
        links = [ln.from_node for ip in n.inputs for ln in ip.links]
        if links:
            n.location.x=max(n.location.x, max(a.location.x for a in links)+235)
    rows.clear()
    for n in tree.nodes:
        place(n,round(n.location.x/235))
    return m


def overturn(ob, i, co, height):
    """Slow shear between the condensation level and the top of the cell.
    The origin is tied to Earth. The motion here is differential only.
    Shape at t=0 is exactly the sculpted bank. There is no timelapse."""
    ob.shape_key_add(name='BANKS_Rest', from_mix=False)
    ob.data.shape_keys.name=ob.name+'_Wind'
    dx,dy,dz=co.T
    theta=1.527*i
    nx=np.sin(.0026*dx+theta)*np.cos(.0043*dy-.5*theta)
    ny=np.cos(.0018*dx-.0035*dy-theta)
    band=4.*height*(1.-height)
    # Small velocity differences carry tops west of the lower air.
    # Only the very lowest fragments go in the opposite direction.
    shift=(.27-height)*SHEAR_LIMIT
    sway=np.column_stack((shift*(1.+.20*nx),shift*(.31+.17*ny),band*9.*ny))
    turn=np.column_stack((ny*8.,nx*14.,band*OVERTURN*(.6*nx+.4*ny)))
    def pose(label,offset,period,phase):
        key=ob.shape_key_add(name='BANKS_'+label,from_mix=False)
        key.slider_min=-2.
        key.slider_max=2.
        key.data.foreach_set('co',np.ascontiguousarray(co+offset,np.float32).ravel())
        base.animate(key,'value',lambda t:math.sin(t/period+phase)-math.sin(phase),step=12)
    pose('Shear',sway,87.+i,.06*i)
    pose('Lift',turn,24.+.71*i,theta)
    # Small eddies at the mixed layer turn over faster than the large
    # mass. Two quarter cycles of the same smooth flow move a crest up
    # against the wind, roll it back, then lose it in the colder side.
    # Cap vertical travel at both ends of the condensation column.
    phase=.0053*dx+.0018*dy+.0031*dz+theta
    period=7.4+1.8*math.sin(theta*.71)
    for k,tag in enumerate(('Updraught','Breakaway')):
        u=phase+k*math.pi*.5
        strength=(.64+.36*np.cos(dy*.0038-.0022*dx))
        swirl=np.column_stack((-12.*np.sin(u)*height,
                               -6.*np.sin(u-.66)*height,
                               16.*np.cos(u)*band))
        pose(tag,swirl*strength[:,None],period,theta+k*math.pi*.5)


def add_bank(i,coll,mat):
    bank=Bank(i)
    root,co,faces,optics=mesh_data(bank)
    key='BANKS_%02d'%i
    mesh=bpy.data.meshes.new(key+'_Shell')
    mesh.from_pydata(co.tolist(),[],faces.tolist(),shade_flat=False)
    mesh.update()
    for label,val in optics.items():
        if val.ndim==2 and val.shape[1]==4:
            att=mesh.attributes.new(label,'FLOAT_COLOR','POINT')
            att.data.foreach_set('color',np.ascontiguousarray(val,np.float32).ravel())
            continue
        scalar = val.ndim==1
        att=mesh.attributes.new(label,'FLOAT' if scalar else 'FLOAT_VECTOR','POINT')
        att.data.foreach_set('value' if scalar else 'vector',np.ascontiguousarray(val,np.float32).ravel())
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(key+'_Bank',mesh)
    coll.objects.link(ob)
    ob.parent=base.earth()
    ob.location=root
    # Object Info carries water content, penumbra softness and shear speed.
    ob.color=(min(bank.wet,1.),float(i in SOFT_SHADOWS),.83+.15*math.cos(i*2.65),1.)
    ob.visible_diffuse=False
    if i in ACTIVE:
        overturn(ob,i,co,optics['BANKS_Lift'])
    return ob


def build():
    coll=bpy.data.collections.new('BANKS')
    bpy.context.scene.collection.children.link(coll)
    mat=weather_material()
    for i in range(BANK_COUNT):
        add_bank(i,coll,mat)
