"""Polar unwrap and rubber finish. Nothing in this file runs at render time.

The actual points of the shared inflated section set the UV distances. All
working units for the maps below are mm measured along the outer section.
R is a tonal scale, G a roughness and B fractional relief. No alpha. Bake
once per casing and pack so tread and marks deform across the footprint.
"""
from math import tau, pi, cos, sin
import numpy as np
import bpy
import base
import shared
import region_wheels_load as load

AROUND = 192
ROLL = base.R * tau * 1000.
P = 505.   # section extends to +/- 499.96 mm at the beads
UV = 'WHEELS_TyreUV'
BEARING = 'WHEELS_ContactRibs'
REFLECT = 'WHEELS_RibReflection'
POWDER = 'WHEELS_ShoulderDust'
F32 = np.float32
RES = ((4096,1216),(3072,960))
DISTANT_RES = (1024,320)
WING_RES = (2176,640)
BRUSH = {'S.F.O':(1.195,-11.,178.,112.,.89),'S.F.I':(2.037,44.,139.,96.,.64),
         'S.A.I':(4.324,3.,192.,110.,.55),'S.A.O':(1.105,-24.,228.,93.,.83)}
GLANCES = {'S.F.O':((.614,-93.,-.67),(1.63,17.,1.6)),
           'S.F.I':((2.59,162.,1.3),(3.213,68.,-1.8),(5.16,14.,.81)),
           'S.A.I':((3.55,-75.,1.67),(.53,178.,-.8))}
WITNESS = (.943, 4.944)
LOCATORS = (.37,2.62,3.53,5.53)
MOULD_BARS = 11
PIN_STATIONS = 40
SHOULDER_PATCHES = 19
# On the inboards a few wipes extend well beyond the edge of the tread.
# Angle, station, half-length, half-width, skew and strength of each wipe.
SIDE_RUBS = (
    ((5.915,262.,155.,20.,-.146,.90), (.633,277.,103.,12.,.215,.66),
     (1.615,243.,215.,17.,.074,.83), (3.65,288.,159.,31.,.13,.47),
     (4.89,257.,135.,10.,-.17,.35)),
    ((5.166,224.,178.,14.,.08,.54), (2.43,267.,220.,32.,-.14,.61),
     (.86,276.,93.,14.,.086,.33)))
WEAR_LANES = ((-198,-151),(-116,-60),(-27,27),(59,116),(151,200))
LANE_STREAKS = (28,12)
CHALK = {'S.A.I': 4.102, 'S.F.I': 4.655, 'P.A.O': 2.04}
# Ribs that have met a stone on a previous landing. The cut ends in the land.
CUTS = (((.176,184,32,11), (6.028, 99, 23,-7)),
        ((5.279, 102,25,-9), (5.734,172,29,9)))
SCRUBS = (((.318,12), (5.841,-73)),
          ((5.042,89),(5.922,-68)))

def unwrap(mesh):
    """UV islands join at 2pi and stop on the inside of the casing."""
    uv=mesh.uv_layers.new(name=UV)
    coords=np.zeros((len(mesh.loops),2),F32)
    # Resolve the order and number of rings from the actual linked mesh.
    a=mesh.polygons[0].vertices[1]
    count=next(p.index for p in mesh.polygons if p.material_index!=0)//a
    assert a==AROUND and count==73
    rings=np.asarray([mesh.vertices[j*a].co[:2] for j in range(count)])
    steps=np.linalg.norm(np.diff(rings,axis=0),axis=1)
    d=np.r_[0.,np.cumsum(steps)]
    s=(d-d[count//2])*base.R/rings[count//2,0]*1000.
    s=(s/P+1.)*.5
    q=coords[:4*count*a].reshape(count,a,4,2)
    j=np.arange(a)
    q[:,:,0,0]=q[:,:,1,0]=j/a
    q[:,:,2,0]=q[:,:,3,0]=(j+1)/a
    q[:,:,0,1]=q[:,:,3,1]=s[:,None]
    q[:,:,1,1]=q[:,:,2,1]=np.roll(s,-1)[:,None]
    uv.data.foreach_set('uv',coords.ravel())
    # Grip profile for first contact. Exclude the groove walls, bottoms
    # and shoulders. The profile is exactly symmetric between the two beads.
    weights=np.zeros(len(mesh.vertices),F32)
    half=[1.,1.,.69,0.,0.,.54,.89,.87,.76,.63,0.,0.,.43,.5,.34,.08,0.]
    pressure=np.zeros(count,F32)
    pressure[count//2:count//2+len(half)]=half
    pressure[:count//2]=pressure[:count//2:-1]
    weights[:count*a]=np.repeat(pressure,a)
    mesh.attributes.new(BEARING,'FLOAT','POINT').data.foreach_set('value',weights)
    # A polished land returns a line of sky, the recessed walls stay dry.
    # Use the physical cross-section, including the rounded run into the cut.
    # At a grazing angle a uniform reflection used to fill the whole groove.
    sheen=np.full_like(weights,.43)
    curve=np.array([.44,.44,.18,.03,.03,.18,.45,.46,.44,.18,
                    .03,.03,.19,.45,.46,.43,.48,.5],F32)
    sheen[:count*a]=np.repeat(np.pad(np.r_[curve[:0:-1],curve],19,constant_values=.48),a)
    mesh.attributes.new(REFLECT,'FLOAT','POINT').data.foreach_set('value',sheen)
    # Fine dust catches grazing light across the roll of the sidewall.
    # Interpolate along the actual section so the catch follows its flex.
    shoulder=np.zeros_like(weights)
    arc=np.abs((s-.5)*2.*P)
    shoulder[:count*a]=np.repeat(np.interp(arc,
        [0.,188.,209.,237.,261.,291.,314.,327.,344.,405.,437.],
        [0.,0.,.12,.57,1.,.47,.25,.15,.15,.10,0.]),a)
    mesh.attributes.new(POWDER,'FLOAT','POINT').data.foreach_set('value',shoulder)

def sat(a):
    return np.clip(a,0.,1.)
def rise(a,lo,hi):
    q=sat((a-lo)/(hi-lo))
    return q*q*(3.-2.*q)
def bell(x,r):
    return np.maximum(1.-(x/r)**2,0.)**2
def upsample(data,n,axis):
    size=data.shape[axis]
    pos=np.arange(n,dtype=F32)*(size/n)
    i=pos.astype(np.int32)
    t=(pos-i).astype(F32)
    t=t*t*(3.-2.*t)
    if axis==0: t=t[:,None]
    left=np.take(data,i,axis=axis)
    right=np.take(data,(i+1)%size,axis=axis)
    return left+(right-left)*t

class Casing:
    def __init__(self,key,seed,res):
        self.key=key
        self.rng=np.random.default_rng(seed)
        self.w,self.h=res
        self.du=ROLL/self.w
        self.dv=2*P/self.h
        self.p=(np.arange(self.h,dtype=F32)[:,None]+.5)*self.dv-P
        self.x=(np.arange(self.w,dtype=F32)[None,:]+.5)*self.du

    def grain(self,a,b=None):
        """Smooth periodic fields, with different length along and across the roll."""
        nx=max(1,min(self.w,round(ROLL/a)))
        ny=max(1,min(self.h,round(2*P/(a if b is None else b))))
        g=self.rng.standard_normal((ny,nx),dtype=F32)
        if nx!=self.w: g=upsample(g,self.w,1)
        if ny!=self.h: g=upsample(g,self.h,0)
        return g

    def rubber(self):
        p=np.abs(self.p)
        # Fillets retain brake dust, two concentric mould ribs are rubbed high.
        valley=rise(p,28.8,37.)*rise(p,58,49)+rise(p,118,128)*rise(p,149,139)
        raised=(bell(p-332.1,3)+bell(p-345.5,3.4)+bell(p-442,4.2))
        shade=(bell(p-338.9,4.5)+bell(p-350.3,3.6)+bell(p-449,4.4))
        mottle=self.grain(118,60)
        fine=self.grain(5.1,3.6)
        pepper=self.grain(1.1)
        # Cut compound, uneven shoulder polish, matte wall, dust near bead.
        boundary=self.grain(212,170)*6.9+self.grain(39,38)*2.+fine*.55
        edge=p-self.rng.uniform(194,215)+boundary
        land=rise(edge,8.,-19.)
        scuff=bell(edge+2.,18.)*(.8+.21*mottle)
        polish=bell(edge-20.,22.)*sat(.66+.38*self.grain(149,25))
        bed=rise(p,431.,472.)
        # Directional grain on the wear face, bands of differing rubber, a cool
        # shadow beneath the shoulder. Give the eye a long edge to follow.
        lanes=self.grain(316,8.4)
        lines=self.grain(72,1.8)
        grain=self.grain(13,11)
        density=.25
        if self.key in ('S.A.I','S.F.I'):
            density=.25-.14*rise(p,185.,254.)
        dust=sat(.56+density*mottle+.12*grain+.11*fine+.09*pepper)
        rim=bell(p-287.+boundary*.29,45.)
        lip=bell(p-247.+boundary*.34,20.)*sat(.72+.33*mottle+.25*grain+.15*fine)
        smear=bell(p-236.+boundary*.52,12.)
        polish_line=bell(p-252.,6.2)
        self.tone=(57.+18.*dust+8.*raised-10.*shade-8.*bed+
              rim*11.5+smear*9.5+polish_line*5.+lip*8.5+
              (11.-12.*dust+4.2*lanes+5.1*lines-1.*mottle)*land+
              22.*scuff-11.*polish-50.*valley+2.6*grain+3.2*fine+3.4*pepper)
        self.rough=(.701-.108*land-.19*polish-.12*raised+.16*valley-.053*rim-.098*smear+
              .043*grain+.023*fine+.021*pepper+.05*mottle+.036*lines)
        self.height=(.49+.025*grain+.039*fine+.032*pepper+
                (.042*lines+.012*lanes)*land)
        # Flecks of aggregate and a torn-looking edge, sparse micro-pitting.
        crumb=sat((pepper+.41*fine-1.65)*.96)*(.46+.54*land)
        self.tone+=crumb*12.
        self.height-=crumb*.14
        self.rub=dust
        self.fine=fine
        self.pepper=pepper

    def stroke(self,a,v,length,rise_mm,radius,tone,height=0.,rough=0.,
               worn=.25,taper=.50,curvature=0.,scale=1.):
        """A scarf or chalk stroke with lifted ends. Work on a small tile only."""
        u=(a/tau%1)*ROLL
        mx=abs(length)*.5+radius*2.+2.
        my=abs(rise_mm)*.5+radius*2.+abs(curvature)+2.
        sy=slice(max(0,int((v-my+P)/self.dv)), min(self.h,1+int((v+my+P)/self.dv)))
        for mid in ((u, u+ROLL) if u<mx else (u, u-ROLL) if u>ROLL-mx else (u,)):
            sx=slice(max(0,int((mid-mx)/self.du)), min(self.w,1+int((mid+mx)/self.du)))
            k=sy,sx
            x,y=self.x[:,sx]-mid,self.p[sy]-v
            t=sat(.5+(x*length+y*rise_mm)/max(1.,length**2+rise_mm**2))
            d=t-.5
            d2=(x-d*length)**2+(y-d*rise_mm+curvature*(1.-4.*d**2))**2
            f,g,c=self.fine[k],self.pepper[k],self.rub[k]
            rad=radius*(1.-taper*3.6*d**2)
            edge=rise(np.sqrt(d2)+worn*(.67*f+.33*g),rad+.73,rad-.8)
            opacity=scale*edge*sat(1.+worn*(.63*f+.37*g+1.8*(c-.64)))
            self.tone[k]+=opacity*tone
            if height: self.height[k]+=opacity*height
            if rough: self.rough[k]+=opacity*rough

    def shoulder(self):
        # Abrasive streaks in packets along the crown and out onto the shoulder.
        rng=self.rng
        for side in (-1,1):
            for _ in range(SHOULDER_PATCHES):
                a,v=rng.uniform(0,tau),rng.uniform(152,283)
                drift=rng.uniform(-6.,6.)
                tilt=rng.uniform(-.05,.05)
                L=rng.uniform(55,385)
                change=rng.choice((-1,1))
                for k in range(rng.integers(4,19)):
                    length=L*rng.uniform(.29,1.)
                    self.stroke(a+rng.normal(0,.052),side*(v+rng.normal(0,5.4)),length,
                        tilt*length+rng.normal(0,1.5),rng.uniform(.54,2.5),
                        change*rng.uniform(5.,21.),-.026,-.05,.64,.78,drift)
        # Faint seam and the paired hairs of an old shoulder mould.
        p=np.abs(self.p)
        for center,w,gain in [(265.,1.12,.16),(274.,.8,.055),(312.,1.6,.07),
                              (315.,.9,.082),(361.,1.2,.068),(432.,1.,.055)]:
            self.height+=gain*bell(p-center,w+.45)
            self.tone+=gain*53.*bell(p-center,w+.6)
            self.tone-=gain*42.*bell(p-center-2.,1.6)

    def running(self,idx):
        """Old brake scrubs. Fine cuts only in the lands, faint splays of
        hot rubber dragged away and two chafed circumferential shoulders."""
        rng=self.rng
        p=np.abs(self.p)
        # Light grabs the raised and torn edges with a little blackening
        # behind them. Some patches are worn almost into the next land.
        shear=self.grain(63,15)*.81+self.grain(10,3)*.44
        y=p+.68*shear
        for v,sign in ((29,-1),(57,1),(118,-1),(148,1)):
            nick=sat((self.fine+.3*self.pepper+.77*shear-1.3)*1.2)
            lip=bell(y-v,1.95)
            notch=nick*bell(y-v-sign*1.8,4.1)
            self.tone+=lip*14.-notch*37.
            self.rough-=lip*.043
            self.height+=lip*.09-notch*.225
        # Worn lands have individual degrees of polish and fine long strokes.
        for lo,hi in WEAR_LANES:
            mid=(lo+hi)*.5
            w=hi-lo
            band=bell(self.p-mid,w*.71)
            self.tone+=band*rng.uniform(-4.,6.)
            self.rough+=band*rng.uniform(-.05,.05)
            for _ in range(LANE_STREAKS[0 if idx<2 else 1]):
                a=rng.uniform(0,tau)
                t=rng.uniform(lo+4.,hi-4.)
                L=rng.uniform(42.,580.)
                sgn=rng.choice((-1.,1.))
                for j in range(rng.integers(2,8)):
                    v=t+rng.normal(0.,2.1)
                    self.stroke(a+rng.normal(0,.08),v,L*rng.uniform(.5,1.),
                                rng.uniform(-4.,4.),rng.uniform(.55,1.86),
                                rng.uniform(7.,21.)*sgn,-.053,-.042,.58,.81,.7)
        # Torn rubber nearer a groove is less reflective.
        self.rough+=.044*sat((shear-.18)*1.6)*rise(p,200,164)

    def earlier_touch(self):
        """A previous patch of transfer. The hot brush left a directional
        mark over two or three adjacent ribs, skipping all four grooves."""
        if self.key not in BRUSH: return
        a,v,dx,dy,grain=BRUSH[self.key]
        center=a/tau*ROLL
        rng=self.rng
        q=slice(int((v-dy-34.+P)/self.dv),int((v+dy+34.+P)/self.dv))
        i=slice(int((center-dx*1.8)/self.du),int((center+dx*1.8)/self.du))
        k=q,i
        p=np.abs(self.p[q])
        # Edges change placement within a few mm from one pass to the next.
        ribs=(rise(p,34,28)+rise(p,51,58)*rise(p,125,117)+rise(p,145,151))
        x=self.x[:,i]-center
        z=self.p[q]-v
        peel=upsample(rng.standard_normal((32,2),dtype=F32),len(z),0)
        peel=upsample(peel,len(x[0]),1)
        u=(x+.18*z)/dx
        w=(z+.011*x)/dy
        dist=u*u+w*w+.046*self.fine[k]+.088*peel
        d=rise(dist,1.43,.26)*ribs
        tail=rise(dist,1.3,.47)*rise(dist,.53,.78)
        self.tone[k]+=grain*(-24.+peel*3.8+self.pepper[k]*4.)*d
        self.tone[k]+=grain*tail*ribs*(4.8+3.*self.pepper[k])
        self.rough[k]+=d*grain*(.023*peel-.041)
        self.height[k]-=grain*d*(.13+.04*self.pepper[k])
        for _ in range(48):
            y=v+rng.normal(0,dy*.44)
            if (31<abs(y)<54 or 118<abs(y)<150 or abs(y)>193): continue
            self.stroke(a+rng.uniform(-.11,.11),y,
                    rng.uniform(.28,1.92)*dx,rng.uniform(-5.,1.),
                    rng.uniform(.55,2.9),grain*rng.uniform(-17.,8.),-.03,-.02,.57,.81)

    def skids(self):
        """A short, uneven wipe carried across adjacent ribs on an older landing.
        The fresh rib edge comes and goes during the last part of S1."""
        if self.key not in GLANCES: return
        rng=self.rng
        for a,v,slope in GLANCES[self.key]:
            for k in range(6):
                sign=(1 if k<4 else -1)
                offset=rng.uniform(-.043,.043)
                i=rng.uniform(-20.,26.)
                for _ in range(17):
                    dv=rng.normal(0,15.)
                    y=v+i+dv
                    l=rng.uniform(17.,51.)
                    angle=a+offset+(slope*(i+dv)+rng.normal(0.,13.))/571.5
                    self.stroke(angle,y,l*slope,l,rng.uniform(.65,2.23),
                                sign*rng.uniform(7.,17.),-.042,-.034,.81,.77,.38)

    def scrubs(self,idx):
        """Oblique skips across the running ribs and two short stone nicks."""
        rng=self.rng
        for a,p in SCRUBS[idx]:
            slope=rng.uniform(.38,1.8)
            for _ in range(39):
                v=p+rng.normal(0,7.)
                l=rng.uniform(9.,34.)
                self.stroke(a+rng.normal(0,.042),v,l*slope,l,rng.uniform(.5,2.7),
                            rng.uniform(6.,25.),-.061,-.035,.57,.82,.98)
        for a,v,x,y in CUTS[idx]:
            self.stroke(a,v+2.25,x,y,2.04,27,.18,-.08,.38,.76,2.35)
            self.stroke(a,v,x,y,2.49,-57,-.41,.13,.24,.69,2.35)
            self.stroke(a-.012,v-y*.3,14,-5,1.54,-33,-.21,.11,.31,.71)

    def chalk(self):
        if self.key not in CHALK: return
        a=CHALK[self.key]
        # Wax pencil inventory slash, wiped once with the side of a glove.
        strokes=[(-2,390,46,-52,3.5,61),(20,401,26,-29,2.6,46),(-15,389,24,12,3.,33)]
        if self.key=='S.F.I':
            strokes=[(-7,389,55,12,2.6,55),(8,374,30,8,2.2,42)]
        for dx,v,l,h,r,c in strokes:
            self.stroke(a+dx/base.R*.001,v,l,h,r+3.,c*.20,0.,.01,.96,.8,1.4)
            self.stroke(a+dx/base.R*.001,v,l,h,r*1.14,c*1.24,.024,.043,1.27,.54,1.4)

    def witness(self):
        """Two shallow embossed inspection lozenges inside the bead ribs."""
        for a in WITNESS:
            for v in (377.,402.):
                self.stroke(a,v,73,0,1.45,10,.22,-.13,.14,.06)
                self.stroke(a,v-1.83,71,0,1.1,-11,-.075,.03,.1,.09)
            for sign in (-1,1):
                self.stroke(a+sign*37/(1000*base.R),390,0,22.,1.53,8,.21,-.11,.12,.03)
            for j,l in enumerate((3,11,7,7,12,5)):
                x=a+(j-2.5)*.015
                self.stroke(x-.004,396.-l*.5,0,l,1.7,-11,-.11,.06,.22,.12)
                self.stroke(x,395.-l*.5,0,l,1.6,17,.26,-.08,.18,.12)

    def torn_pockets(self,clusters):
        """Soft smears where the points of aggregate have caught. Deliberately
        some bare rubber around the last, single speck."""
        rng=self.rng
        for a,p,n in clusters:
            L=10.+n*7.
            v=rng.uniform(-10.,7.)
            self.stroke(a,p,L,v,3.5,9.,-.025,-.028,1.12,.62)
            for i in range(n):
                x=a+rng.normal(0,.012)
                y=p+rng.normal(0,2.4)
                l=rng.uniform(.17,.62)*L
                self.stroke(x,y,l,v*.31,.93,-14.,-.09,.047,.6,.8)
                self.stroke(x,y-1.28,l,v*.31,.77,17.,.061,-.06,.74,.8)

    def sidewall(self,idx):
        """Wear zones bounded by the mould details, a slightly cooler and
        more recently changed casing on the front station."""
        p=self.p
        if idx==1:
            self.tone-=rise(abs(p),185.,253.)*4.7
            self.rough-=rise(abs(p),164.,219.)*.018
        # Worn little stipples where the tyre left the mould. Debris gathers
        # immediately under the triangular wear indicators and ribbing.
        for a in LOCATORS:
            for i in range(MOULD_BARS):
                self.stroke(a+.015*i+.014,396.,9.,-54.,2.83,-18.5,.004,.043,.33,.13)
                self.stroke(a+.015*i+.003,396.,9.,-53.,1.8,8.6,.002,.02,.5,.34)
            self.stroke(a+.089,426.,91,1.,4.,11.,.012,.09,.6,.71)
            self.stroke(a+.235,361.,39.,0.,2.3,-12.,-.02,.08,.31,.55)
        # Broad scuffs with a veil of dust trapped at the edges of the wipe.
        a=4.102 if idx==0 else 4.655
        for k in range(17):
            v=self.rng.uniform(377.,416.)
            self.stroke(a+self.rng.uniform(-.138,.101),v,
                        self.rng.uniform(42.,179.), self.rng.uniform(-11.,9.),
                        self.rng.uniform(.8,4.2),self.rng.uniform(-8.,6.),-.012,
                        -.032,1.15,.81,-5.5)
        # A few mould pins interrupt the ring. No pegs across the running face.
        for j in range(PIN_STATIONS):
            th=.034+j*tau/PIN_STATIONS
            if j%5==0 or j in (7,8,11,25):continue
            v=298.+self.rng.uniform(-.8,.8)
            d=self.rng.uniform(1.15,2.2)
            self.stroke(th,v,.7,0,d+1.45,-8.,.036,.04,.18,.07)
            self.stroke(th,v,.7,0,d,13.5,.215,-.11,.16,.07)

    def shoulder_wipes(self,idx):
        """Dust held on buffed rubber. Distinguish broad, older abrasion
        from a few fine scores where grit caught in the rubber on a turn."""
        rng=self.rng
        row=slice(int((P+182)/self.dv),int((P+344)/self.dv))
        p=self.p[row]
        f=self.fine[row]
        g=self.pepper[row]
        dirt=self.rub[row]
        def broken(xlen,ylen):
            a=rng.standard_normal((round(len(p)*self.dv/ylen),round(ROLL/xlen)),dtype=F32)
            return upsample(upsample(a,len(p),0),self.w,1)
        broad=broken(311.,34.)
        filaments=broken(107.,1.8)
        chip=broken(18.,5.)
        # Work dust into a wandering edge. The front casing is newer and
        # retains a darker, smoother strip just inboard of the buff line.
        split=broken(143.,14.)*3.2+chip*1.7+f*.74
        v=p+split
        finish=bell(v-(251 if idx==0 else 224),50.)
        grain=sat(.59+.21*broad+.25*filaments+.13*g+.15*f)
        self.tone[row]+=finish*((15. if idx==0 else 8.)*grain-1.)
        self.rough[row]-=finish*(.063 if idx==0 else .044)*grain
        # Powder accumulates against the narrow mould hair. A softer
        # adjacent band is rubbed clean, keeping the curve readable at speed.
        hair=p+split*.43-265.
        deposit=bell(hair+5.,18.)*sat(.25+.87*grain+.22*broad)
        self.tone[row]+=deposit*(17. if idx==0 else 7.)-6.*bell(hair-9.,6.)
        self.rough[row]+=.054*deposit-.06*bell(hair-9.,6.)
        polish=bell(p+split*.34-(294. if idx==0 else 273.),20.)
        self.tone[row]-=polish*(4. if idx==0 else 9.)
        self.rough[row]-=polish*(.105+.038*broad)
        for a,center,length,width,slope,strength in SIDE_RUBS[idx]:
            u=self.x-a*base.R*1000
            dx=u/length
            v=p-center-u*slope+dx*dx*3.6
            mask=bell(dx,1.15)*bell(v+.56*split,width)
            worn=mask*strength*sat(.53+.23*chip+.32*filaments+.19*g+.23*f+.52*(dirt-.5))
            self.tone[row]+=worn*48.
            self.rough[row]-=worn*.092
            self.height[row]+=worn*.074
            # Short groups of hairlines run off the abrasion into clean
            # rubber, with a little compressed lip along the deepest one.
            for j in range(19):
                dx=rng.uniform(-.64,.65)*length
                dy=rng.normal(0.,width*.42)
                ang=a+dx/(base.R*1000)
                t=center+dx*slope+dy
                span=rng.uniform(.22,1.21)*length
                climb=span*(slope+rng.normal(0.,.022))
                size=rng.uniform(.66,1.92)
                tone=rng.uniform(11.,29.) if j%3 else -rng.uniform(8.,23.)
                self.stroke(ang,t,span,climb,size,tone,-.076,-.07,.94,.75,1.32,strength)
                if j%4==0:
                    self.stroke(ang,t-1.3,span,climb,.82,19.,.08,-.05,.71,.64,1.32,strength)

        # A broken patch of old scuffing that will turn away at touchdown.
        # The band is made from bent patches of compressed dust and a second
        # fringe of darker torn rubber. One end is worn until almost bare.
        mid=1.704 if idx==0 else .894
        u=self.x-mid*571.5
        track=(220. if idx==0 else 207.)+split+.037*u+.00011*u*u
        bare=bell(u,436. if idx==0 else 242.)*(1. if idx==0 else .69)
        worn=bare*bell(p-track,22.)*sat(.58+.36*filaments+.26*chip+.13*g)
        self.tone[row]+=worn*32.-bare*bell(p-track+15.,6.)*15.
        self.rough[row]+=worn*.075
        self.height[row]+=worn*.07
        rng=np.random.default_rng(51380+idx)
        for i in range(31):
            x=rng.normal(0.,106.)
            t=mid+x/571.5
            v=(218. if idx==0 else 208.)+rng.normal(0.,9.)+.037*x+.00011*x*x
            length=rng.uniform(23.,167.)
            h=length*(.037+.00022*x+rng.normal(0.,.032))
            self.stroke(t,v,length,h,rng.uniform(.75,2.48),
                        rng.uniform(9.,25.) if i%3 else -rng.uniform(8.,18.),
                        -.073,-.038,.88,.74,.66)

    def side_scrub(self,idx):
        """Where a previous landing under yaw brushed the powder aside.
        A sweep exposes dull black rubber. Only little islands of the
        powder ridge survive at the edge, where the pressure fell away."""
        row=slice(int((P+175)/self.dv),int((P+343)/self.dv))
        p=self.p[row]
        f,g=self.fine[row],self.pepper[row]
        rng=np.random.default_rng(73408+idx)
        def field(length,width):
            a=rng.standard_normal((round(len(p)*self.dv/width),round(ROLL/length)),dtype=F32)
            return upsample(upsample(a,len(p),0),self.w,1)
        grain=field(71.,2.3)
        spots=field(15.,7.)
        edge=3.9*field(80.,28.)+1.37*spots+.94*f
        packets=(((.142,252.,340.,.080,1.),(2.48,265.,224.,-.108,.81),
                  (4.72,223.,254.,-.067,.7)),
                 ((5.63,239.,247.,-.157,.74),(2.142,258.,275.,.062,.9)))
        for a,station,span,slope,amount in packets[idx]:
            dx=(self.x-571.5*a+ROLL*.5)%ROLL-ROLL*.5
            u=dx/span
            y=p-station-slope*dx+11.*u*u+edge
            core=bell(u+.08,1.05)*bell(y,46.)
            buff=amount*sat(core*(1.21+.39*grain+.24*spots+.11*g+.19*f))
            lip=bell(y-29.,10.)*bell(u-.07,.85)*sat(.47+.37*spots+.22*f+.41*grain)
            self.tone[row]+=lip*37.-buff*39.
            self.rough[row]+=.044*lip-.058*buff
            self.height[row]+=.094*lip-.072*buff
            for j in range(21):
                q=rng.uniform(-.59,.56)
                v=station+q*span*slope-11.*q*q+rng.normal(21.,8.)
                l=rng.uniform(35.,143.)
                h=l*(slope-22.*q/span+rng.normal(0.,.026))
                self.stroke(a+q*span/571.5,v,l,h,rng.uniform(.96,2.78),
                            -33. if j%3 else 21.,-.13,.04,.76,.85,-1.81)

    def rolling_wear(self,idx):
        """Work across or along the rubber, depending on how the tread was
        dragged. Leave the long difference between ribs in the shutter blur.
        Keep the scuff within its rib and out of the groove bottoms."""
        rng=self.rng
        band=slice(int((P-216)/self.dv),int((P+216)/self.dv))
        v=self.p[band]
        # One tyre has run more on the outside rib, the other on the inside.
        profile=((2,-4,6,-8,9),(-4,6,-5,8,-5),(6,1,-6,8,-4),(-4,-6,4,-2,8))[idx]
        for j,(lo,hi) in enumerate(WEAR_LANES):
            t=rise(v,lo-1,lo+6)*rise(v,hi+2,hi-4)
            self.tone[band]+=t*profile[j]
            self.rough[band]+=t*profile[j]*.004
        # Compressed edges, and an interrupted scatter of lighter material
        # just outside them. In places grains have torn off short splinters.
        for center,sgn in ((116,-1),(150,1),(-116,1),(-150,-1),(58,1),(-58,-1)):
            row=slice(int((P+center-20)/self.dv),int((P+center+20)/self.dv))
            rough=self.fine[row]
            u=rng.standard_normal((1,19),dtype=F32)
            reach=upsample(u,self.w,1)
            d=(self.p[row]-center)*sgn+.46*rough+.63*reach
            edge=bell(d-3.,4.8)*sat(.59+.35*reach+.27*rough)
            damp=bell(d-10.,7.3)*sat(.68+.25*rough+.3*self.pepper[row])
            self.tone[row]+=edge*23.-damp*11.
            self.rough[row]+=.037*edge-.084*damp
            self.height[row]+=.077*edge-.043*damp
        # A thin residue on the undamaged lands gives the grooves a
        # second edge in shadow. The sunlit outer tyre needs less of it.
        if idx in (0,1):
            velour=sat(.73+.21*self.fine[band]+.56*(self.rub[band]-.5))
            j=abs(v)
            edges=bell(j-24.,6.7)+bell(j-65.,8.8)+bell(j-111.,7.)+bell(j-158.,8.8)
            ridges=bell(j-86.,33.)+bell(j-175.,25.)+bell(j,31.)
            old=velour*(edges*15.+ridges*7.)
            self.tone[band]+=old*(.54 if idx==0 else 1.3)
            self.rough[band]+=.043*velour*edges
        # Older cross-scrubs leave small lifted bits at the trailing edge.
        # Place the longest ones high on the two still front tyres in S1.
        a=((.25,164.),(2.88,87.),(1.48,-74.),(1.26,-160.))[idx]
        for i in range(32):
            off=rng.uniform(-43.,63.)
            w=rng.uniform(9.,38.)
            x=a[0]+off/571.5
            y=a[1]+.066*off+rng.normal(0.,5.6)
            l=w*(1.52 if idx%2 else -.88)
            self.stroke(x,y,l,w,rng.uniform(.97,2.4),rng.uniform(11.,27.),-.1,
                        -.03,.68,.64,.61)
            if i%4==1:
                self.stroke(x,y-2.6,l,w,1.17,-20.,-.09,.09,.45,.92,.59)
        for i in range(7):
            a,v=(((.145,176),(.481,147.)),((2.75,69),(5.47,162)),
                 ((1.93,-89),(1.2,-168)),((1.43,152),(1.927,-107)))[idx][i%2]
            L=rng.uniform(28.,72.)
            tilt=rng.uniform(-9.,9.)
            p=v+rng.uniform(-10.,14.)
            self.stroke(a+i*.023,p,L,tilt,1.9,-35.,-.24,.12,.41,.91,2.8)
            self.stroke(a+i*.023,p+2.8,L,tilt,1.24,24.,.13,-.072,.61,.93,2.8)

    def handling(self,idx):
        """Broken dust in the mould seams. Direction changes at the bead,
        where the side of a glove crosses the stiffer edge of the casing."""
        rng=self.rng
        row=slice(int((P+258.)/self.dv),int((P+470.)/self.dv))
        p=self.p[row]
        grit=self.fine[row]
        dust=self.rub[row]
        drift=upsample(rng.standard_normal((1,22),dtype=F32),self.w,1)
        dirt=sat(.36+.54*dust+.16*grit+.23*drift)
        # Two mould lands and the abrupt step into the chafer. Their dusty
        # side picks up light intermittently, even at full rolling speed.
        for at,w,tone in ((304.,2.4,11.),(312.,2.,16.),(329.,3.4,18.),
                          (345.,3.,13.),(430.,2.,12.),(442.,4.,15.)):
            t=p-at+.26*grit+.46*drift
            rim=bell(t,w)*dirt
            self.tone[row]+=rim*tone-bell(t-4.,w*1.19)*10.
            self.rough[row]-=rim*.113
            self.height[row]+=rim*.14
        # Slightly cooler protected side of the mould bead. A wide broken
        # brush of dust before the raised upper moulding, a dark shelf below.
        self.tone[row]+=bell(p-319.,11.)*dirt*14.-bell(p-355.,11.)*8.
        self.tone[row]-=bell(p-426.,14.)*6.+bell(p-462.,18.)*5.
        self.tone[row]+=bell(p-373.,57.)*drift*(5. if idx==0 else 3.)
        self.rough[row]+=bell(p-377.,47.)*.057*drift
        # Thumb smears and missed arcs. These are the really old marks,
        # longer and wider than the fresh flecks around the shoulder.
        packets=(((.09,307.,.09,194.),(.72,290.,.029,406.),(2.04,296.,-.051,267.),
                  (4.21,391.,-.142,165.),(5.28,308.,-.061,330.),(6.07,364.,.27,112.)),
                 ((2.67,294.,-.081,308.),(3.49,369.,.2,153.),(4.58,392.,.28,88.),
                  (5.943,303.,.102,274.),(5.39,311.,-.093,179.)))
        for a,v,s,L in packets[idx]:
            self.stroke(a,v,L,L*s,12.,8.,.02,.026,.92,.72,2.)
            for i in range(22):
                x=rng.uniform(-.33,.33)*L
                length=L*rng.uniform(.1,.69)
                t=a+x/571.5
                h=v+x*s+rng.normal(0.,5.1)
                gain=rng.uniform(9.,26.) if i%4 else -rng.uniform(9.,29.)
                self.stroke(t,h,length,(s+rng.uniform(-.043,.043))*length,
                            rng.uniform(.85,2.35),gain,-.069,-.028,.84,.70,1.38)
        # The soft, interrupted ghosts left by rubbing out the chalk.
        a=CHALK[self.key]
        for j in range(12):
            u=rng.uniform(-65.,111.)
            v=388.+rng.normal(0.,9.)-.095*u
            self.stroke(a+u/571.5,v,rng.uniform(24.,145.),-7.,rng.uniform(1.4,4.),
                        rng.uniform(6.,21.),.009,.082,1.7,.89,-4.)

    def pixels(self,idx,clusters):
        self.rubber()
        if self.key in BRUSH:
            self.shoulder()
            self.running(idx)
            self.skids()
            self.earlier_touch()
        if idx<2:
            self.scrubs(idx)
            self.torn_pockets(clusters)
            self.sidewall(idx)
            self.shoulder_wipes(idx)
        if idx<4: self.rolling_wear(idx)
        if idx<2:
            self.handling(idx)
            self.side_scrub(idx)
        self.chalk()
        if not self.key.startswith('N'): self.witness()
        rgb=np.empty((self.h,self.w,4),F32)
        rgb[:,:,0]=self.tone/175.
        rgb[:,:,1]=np.clip(self.rough,.38,.94)
        rgb[:,:,2]=self.height
        rgb[:,:,3]=1.
        np.clip(rgb,0.,1.,out=rgb)
        return rgb


def rolling_scrub(nt,node,key,uv,sep):
    """Only the five high ribs lose their dust. The leading edge of this
    wipe is underneath, at the footprint. The trailing edge rides back up
    with the first turn. No second wheel animation or retraction driver.
    """
    nose=key.startswith('N')
    tyre=next(o for o in base.part('Wheel.'+key).children
              if o.name.startswith(base.PREFIX+'.Tyre.'))
    f0=base.NOSE_TOUCH if nose else base.REAR if '.A.' in key else base.FRONT
    slope=base.pitch if nose else base.rock
    sign=1 if cos(tyre.rotation_euler.z)>0 else -1
    bottom=(tyre.rotation_euler.y-pi*.5+sign*slope(f0))/tau
    # Signed change of the low point in turns. A small transition at
    # contact for the finite length of contact, interpolated over subframes.
    n=node('Value',-1270,-575)
    n.label='First turn, '+key
    n.name='Scuff'
    for f in range(f0-1,f0+7):
        n.outputs[0].default_value=min(1.2,max(0.,(slope(f0)-slope(f)-base.spin(f,key))/tau)) if f>=f0 else 0.
        n.outputs[0].keyframe_insert(data_path='default_value',frame=f)
    nt.animation_data.action.name='WHEELS_'+key+'.Tread'
    for fc in nt.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    base.sync(nt)
    def math_node(op,x,y,*sockets):
        q=node('Math',x,y)
        q.operation=op
        for j,v in enumerate(sockets):
            if isinstance(v,bpy.types.NodeSocket):
                nt.links.new(v,q.inputs[j])
            else:
                q.inputs[j].default_value=v
        return q.outputs['Value']
    axis=node('SeparateXYZ',-1770,20)
    nt.links.new(uv.outputs[0],axis.inputs[0])
    raw=math_node('MULTIPLY_ADD',-1580,-100,axis.outputs[0],-sign,sign*bottom)
    arc=math_node('FRACT',-1380,-100,raw)
    travel=math_node('SUBTRACT',-1060,-290,n.outputs[0],arc)
    edge=node('MapRange',-847,-290)
    edge.interpolation_type='SMOOTHSTEP'
    edge.inputs['From Min'].default_value=0.
    edge.inputs['From Max'].default_value=.052
    nt.links.new(travel,edge.inputs[0])
    attr=node('Attribute',-811,-624)
    attr.attribute_name=BEARING
    w=math_node('MULTIPLY',-570,-300,edge.outputs[0],attr.outputs['Fac'])
    tone=math_node('MULTIPLY_ADD',-321,364,w,-.062,sep.outputs[0])
    finish=math_node('MULTIPLY_ADD',-321,116,w,-.053,sep.outputs[1])
    return tone,finish

def tread(source,key,im):
    """Local material copy. Leave the original dust ramp and its users alone."""
    mat=source.copy()
    mat.name='WHEELS_'+key+'.Vulcanised'
    nt=mat.node_tree
    n=nt.nodes
    link=nt.links.new
    p=next(q for q in n if q.type=='BSDF_PRINCIPLED')
    output=next(q for q in n if q.type=='OUTPUT_MATERIAL')
    output.location=(810,330)
    p.location=(470,330)
    for q in list(n):
        if q not in (p,output): n.remove(q)
    def node(kind,x,y):
        q=n.new('ShaderNode'+kind)
        q.location=(x,y)
        return q
    uv=node('UVMap',-1770,360)
    uv.uv_map=UV
    pic=node('TexImage',-900,350)
    pic.image=im
    pic.interpolation='Linear'
    link(uv.outputs[0],pic.inputs[0])
    sep=node('SeparateColor',-565,300)
    link(pic.outputs[0],sep.inputs[0])
    tone,finish=rolling_scrub(nt,node,key,uv,sep)
    ramp=node('ValToRGB',-65,448)
    ramp.label='Cured grooves to dust and wax'
    stops=((0,'1D1C21'),(34,'282930'),(54,'32343A'),(74,'494848'),(96,'67605A'),(150,'ABA599'),(175,'C1B89D'))
    r=ramp.color_ramp
    for i,(v,col) in enumerate(stops):
        e=r.elements[0] if not i else r.elements[-1] if i==len(stops)-1 else r.elements.new(v/175.)
        e.position=v/175.
        e.color=shared._linear('#'+col)
    if key in ('S.A.I','S.F.I'):
        tone=load.pressed_dust(nt,link,tone,key)
    link(tone,ramp.inputs[0])
    link(ramp.outputs[0],p.inputs['Base Color'])
    link(finish,p.inputs['Roughness'])
    reflect=node('Attribute',35,92)
    reflect.attribute_name=REFLECT
    link(reflect.outputs['Fac'],p.inputs['Specular IOR Level'])
    if key in ('S.A.I','S.F.I'):
        dust=node('Attribute',-590,-684)
        dust.attribute_name=POWDER
        veil=node('Math',-315,-639)
        veil.operation='MULTIPLY'
        link(dust.outputs['Fac'],veil.inputs[0])
        link(tone,veil.inputs[1])
        link(veil.outputs[0],p.inputs['Sheen Weight'])
        p.inputs['Sheen Tint'].default_value=shared._linear('#d3d0c9')
        p.inputs['Sheen Roughness'].default_value=.72
    b=node('Bump',30,-145)
    b.inputs['Distance'].default_value=.00255
    b.inputs['Strength'].default_value=.61
    link(sep.outputs[2],b.inputs['Height'])
    link(b.outputs[0],p.inputs['Normal'])
    return mat
