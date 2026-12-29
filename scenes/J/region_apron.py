"""Fort-Lamy J. Concrete, bitumen and line paint away from the curled flake.
Local coordinates are base.u,v in metres.  The upper surface is z=0, including
the wheel stops. Only the buried support and the two coating tails continue
into the SPALL aperture. Fixed paving with a low scatter of moving
fines in the sunward reflection. Motion is stored as shape keys.

The lists below give the placements and counts. To modify the
scale of wear, start with TURNS, FRACTURES and POURS. To balance glancing
light, see surface() for binder and mineral() for the old cuts. history()
packs stand marks into one image at build time. Nothing runs on the farm.
"""
import math
from math import sin, cos, pi, floor, ceil, hypot
import random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
import numpy as np
import base as B
import shared

PREFIX = "APRON_"
SLAB_SEED, LINE_SEED, GRIT_SEED, PATCH_SEED = 303756, 5410, 6183, 80417
PAD = B.PAD
P = B.SLAB
HALF = B.STRIPE_WIDTH/2
A, Z = B.MACRO_RUN
# Cell i,j is [U(i),U(i+1)] x [V(j),V(j+1)]. J=0 straddles the hero.
def U(i): return B.SLOT_U + i*P
def V(j): return B.SLOT_V + (j-.5)*P

# Selected pours are older or from a different batch. Value, roughness, cracking.
POURS = {(1,-23):(.85,.031,.95), (2,-23):(.88,.021,.9),
         (4,-20):(1.17,-.027,.1), (-1,-14):(.889,.021,.7),
         (7,-8):(1.15,-.011,.15), (3,3):(.89,.01,.32)}
# Lighter, siliceous later pours. One job replaced a pair, the others
# are isolated. The wider differences are in the face of the aggregate.
RECAST = {(-1,-19):(1.155,-.013,.17), (0,-18):(1.11,.002,.21),
          (2,-9):(1.135,-.015,.28), (3,-9):(1.15,-.009,.22),
          (6,-2):(1.135,-.015,.27), (1,2):(1.12,-.008,.25)}
# Sunken runs. Cell, side (bottom/right/top/left), depth in metres
FAILED = {(0,-24,1):.008, (1,-24,1):.004, (4,-23,3):.011,
          (3,-19,3):.006, (4,-18,3):.009, (-1,-17,1):.007,
          (0,-9,1):.011, (7,-9,1):.006, (6,-3,3):.004,
          (-1,-23,1):.005, (0,-23,2):.008, (2,-22,2):.005,
          (0,-18,3):.007, (3,-16,1):.005, (5,-14,3):.009,
          (5,-12,2):.004, (2,-11,1):.005, (5,-9,1):.011,
          (1,-6,3):.006, (-1,-5,1):.008, (1,1,1):.006}
# Loss at a corner. Corner index from SW, anti-clockwise.
SPALLS = {(0,-24,2):.19, (3,-22,1):.29, (3,-21,0):.16, (1,-16,2):.23,
          (-1,-23,2):.14, (0,-22,0):.13, (0,-20,1):.091, (1,-19,2):.12,
          (2,-18,1):.15, (0,-18,1):.14, (1,-17,0):.092, (0,-17,2):.088,
          (4,-16,2):.115, (4,-15,1):.126, (6,-13,2):.132, (4,-11,0):.135,
          (2,-10,3):.082, (3,-9,1):.096, (6,-9,3):.136, (7,-9,2):.108,
          (1,-6,0):.115, (0,-6,1):.102, (1,1,3):.087, (-1,2,3):.13}
EDGE_CHIPS = {(0,12,3):.27, (7,12,2):.42,(8,12,3):.16}
# t at centre, length of missing paint, breadth of repair, skew across stripe
MENDS = [(-41.,.27,.82,.18),(-12.28,.5,.52,.12),(-7.6,.18,.69,-.31),
         (9.82,.53,1.15,.32),(19.0,.19,.59,-.57),(36.43,.96,1.66,.06),
         (41.48,.49,.56,.23),(59.2,.33,.71,-.41)]
LOST = [(-8.81,.075,.22),(11.84,.088,-.04),(48.34,.15,-.5)]
GHOSTS = [(-26.2,3.61),(7.2,1.07),(15.91,2.17),(32.3,2.70),(54.31,5.06)]

# Stand marks are built in apron coordinates. One texel covers 31 x 73 mm,
# an oblong footprint for the grazing views. R = transferred rubber and oil,
# G = burnish, B = loose powder. None of these is a shadow or lighting.
HISTORY_SIZE = 3456, 3584
HISTORY_EXTENT = -32., 76., PAD[2], PAD[3]
HISTORY_SEED = 376071
# Anchor u,v, angle from u, curvature coefficient, run, footprint, amount
DUST_U, DUST_V = tuple((x+y)*.5 for x,y in zip(*B.BREEZE_PATH))[:2]
LANES = [(DUST_U,DUST_V,.113,.0021,63.,3.55,.56),
         (17.,-152.3,.52,-.0056,72.,3.35,.58),
         (39.,-3.84,.018,-.0046,62.,3.82,.35)]
# Radius, wheel width, run, intensity, centre on track (u,v), bearing, rubber, polish.
TURNS = [(21.7,.368,26.,.53, 18.,-156.,.5, 1.87,.47),
         (27.9,.32,25.,.31, 16.,-149.35,.55, .94,.96),
         (-15.8,.26,15.,.52, 1.6,-120.,1.24, 1.74,.26),
         (34.,.34,39.,.38, 14.1,-94.,.105, 1.48,.66),
         (-22.3,.29,29.,.36, 27.,-57.,-.306, 2.27,.28),
         (-31.,.38,23.,.51, 45.,-5.6,-.21, 2.04,.42),
         (22.5,.4,23.,.46, 13.,-18.4,-.21, 2.25,.28),
         # Lower, tighter scrub of a tug on the stand. One tandem set.
         (-11.2,.255,17.1,.57, 2.9,-145.5,.85, 2.9,.12),
         (14.1,.29,19.2,.54, -.65,-64.2,-.55, 2.27,.17),
         (18.8,.25,14.1,.47, 2.3,-17.1,-.35, 2.32,.33)]
# Broad tracks where a later pass wore off the scored top.
ABRASIONS = [(8.2,-96.,.18,14.,.68), (20.,-93.,.15,8.,.75),
             (4.,-160.,.57,6.,1.01), (21.8,-150.,.44,12.6,.41),
             (5.,-158.,.53,13.,.82), (42.,-4.2,.024,14.,.76),
             (26.,-4.,.13,9.,.42), (15.5,-22.,-.06,6.,.54)]
STAINS = [(B.NOSE_U+1.65,-.61,1.15),(B.MAIN_U-4.3,-5.81,1.9),
          (B.MAIN_U+5.9,-6.16,2.31),(47.86,-12.9,1.3)]
CRESCENTS = [(B.NOSE_U-.25,-.46,.53,2.5),(B.NOSE_U+.76,.15,.6,.08),
             (B.MAIN_U-1.3,-4.15,.64,4.),(B.MAIN_U+1.0,-4.47,.51,5.5)]
# Long drift fans. The uneven band at the north shoulder is wind-scoured.
DRIFTS = [(-4.,36.,98.,9.),(45.,30.,34.,4.6),(-14.,-47.,73.,6.4),
          (1.,-75.,35.,3.4),(25.,-133.6,31.,5.4),(-4.,-167.5,28.,3.9)]

# Photographic variation goes into paste loss and porosity rather than
# replacing the binder colour. Maps are re-oriented on every pour.
WEAR_SET='concrete_floor_damaged_01'
CRAZING_SET='cracked_concrete'

# Five interior stations plus the two nibbled banks.
COATS=(-1.,-.58,-.345,-.06,.235,.55,1.)
COAT_STEP=.042

# Discontinuities not accounted for by the aggregate. Endpoints are fractions
# of one pour. Fourteen of the wider cracks have old dribbles of tar.
CRACK_SEED = 3751973
FRACTURES = [
    (-1,-24,.99,.26,.59,.61,.50),
    (0,-24,.22,.03,.97,.92,1.0),
    (1,-23,.02,.08,.62,.99,.71),
    (1,-23,.91,.52,.49,.05,.87),
    (2,-22,.02,.28,.92,.81,.58),
    (4,-21,.03,.06,.51,.97,.65),
    (0,-19,.86,.05,.05,.98,1.0),
    (2,-18,.97,.53,.59,.02,.74),
    (5,-16,.97,.94,.22,.16,.88),
    (3,-13,.71,.03,.34,.93,.82),
    (7,-8,.89,.38,.33,.92,.97),
    (8,-3,.03,.78,.76,.05,.85),
    # Older sealed runs on either side of the reflected sun and at the
    # earlier loading positions. Kept clear of the stripe and the insert.
    (-1,1,.16,.83,.88,.063,.9),
    (0,1,.05,.88,.75,.095,.88),
    (0,-16,.12,.97,.34,.01,.82),
    (1,-6,.98,.43,.32,.04,.93),
    (3,-10,.89,.02,.57,.99,.83),
    (5,-12,.049,.33,.87,.96,.89),
    (4,-18,.13,.04,.76,.93,.8),
    (0,-23,.08,.04,.33,.98,.88)]
# Crack number, start and end fractions, width. Not a continuous repair.
SEALS = [
    (1,.12,.27,.058),(1,.288,.322,.071),(1,.33,.41,.05),(1,.78,.87,.082),
    (2,.096,.35,.075),(2,.37,.45,.052),(2,.48,.73,.061),
    (5,.1,.18,.13),(5,.185,.56,.10),
    (6,.12,.47,.064),(6,.50,.55,.056),(6,.58,.60,.05),
    (8,.02,.32,.13),(8,.66,.85,.083),(8,.88,.97,.06),
    (10,.22,.46,.14),(10,.48,.63,.10),(10,.77,.9,.12),
    (12,.16,.26,.083),(12,.31,.93,.10),
    (13,.34,.59,.09),(13,.61,.72,.11),
    (14,.02,.11,.059),(14,.15,.39,.079),(14,.63,.86,.054),
    (15,.37,.96,.127),(16,.05,.26,.087),(16,.29,.79,.079),
    (17,.36,.88,.135),(18,.41,.48,.083),(18,.49,.94,.098),
    (19,.23,.46,.12),(19,.47,.51,.069),(19,.58,.74,.097)]
# Anchor u,v, characteristic length along u. Entrained in concrete.
GRIT_FANS = [(-5.,39.23,3.4),(U(0)+.48,39.51,1.4),(U(7)+3.,38.7,4.7),
             (U(8)+.12,39.85,1.4),(18.,-218.,3.8),(4.,-219.4,2.4),(11.,39.2,2.9)]

# Smallest readable damage in the wide frame. Positions tied to joint
# failures and friable corners, not distributed evenly over the pavement.
RAVEL_SEED=2740
# Uneven losses from the edges of the exposed joints, where a wheel can
# pull aggregate free. Both halves sample a common sequence along the cut.
BANK_SEED=99017
BANK_RANGE=(-2, 8, -31, -9)
BANK_LOSSES=(0,1,2,3)
BANK_WEIGHTS=(.43,.29,.21,.07)
# The long cut seen end-on in S1. Allow the fill to rise gradually beyond
# the two inset slabs so a vertical dam doesn't stop the channel at V(1).
SLOT_DEPTH=.0115
SLOT_RISE=1.29
# i,j,along the left cut, side of cut, reach, scatter
FISSURED_LIPS = [(1,-24,.84,-1,1.56,.23), (1,-24,.92,1,.92,.15),
                 (2,-21,.23,1,1.13,.16), (4,-23,.61,1,1.73,.23),
                 (3,-19,.16,-1,.71,.26), (0,-17,.41,1,2.75,.19),
                 (1,-16,.97,1,.86,.27), (1,-9,.27,-1,1.44,.23),
                 (8,-9,.77,1,1.06,.32), (6,-3,.48,1,2.71,.42)]
# Flecks from lifting the tar kettle. Position along a repaired crack,
# offset of the lift from the tar and overall length of the splashed run.
SEAL_TAILS = [(1,.863,-.126,.54),(2,.352,.09,.36),(5,.55,.1,1.12),
              (6,.45,-.11,.65),(8,.85,.165,1.15),(10,.88,-.19,.73)]


def mat(name, color, rough=.72, spec=.5):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    m.diffuse_color=shared._linear(color)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Specular IOR Level'].default_value=spec
    return m

class Batch:
    """One mesh per operation. Coordinates and surface data share vertices."""
    def __init__(self, name, materials):
        self.name=PREFIX+name
        self.mats=materials
        self.points=[]
        self.faces=[]
        self.indices=[]
        self.data={}
    def vert(self, p):
        self.points.append(p)
        return len(self.points)-1
    def face(self, inds, material=0):
        self.faces.append(tuple(inds))
        self.indices.append(material)
    def data_since(self, name, start, value):
        attr=self.data.setdefault(name,[])
        assert len(attr)==start
        attr.extend([value]*(len(self.points)-start))
    def finish(self, c):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.points,[],self.faces)
        for m in self.mats: me.materials.append(m)
        me.polygons.foreach_set('material_index',np.asarray(self.indices,dtype=np.int32))
        for key,vals in self.data.items():
            attr=me.attributes.new(PREFIX+key, 'FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',np.asarray(vals,dtype=np.float32).ravel())
        me.update()
        o=bpy.data.objects.new(self.name,me)
        o.rotation_euler=B.ROT
        c.objects.link(o)
        return o

def support(c):
    bed=Batch('Compacted base',[mat('Base course','#625b50',.89)])
    x,X,y,Y=PAD
    for z in [-.285,B.BED_Z]:
        for u,v in [(x,y),(X,y),(X,Y),(x,Y)]: bed.vert((u,v,z))
    bed.face((3,2,1,0))
    bed.face((4,5,6,7))
    for i in range(4):
        j=(i+1)%4
        bed.face((i,j,j+4,i+4))
    bed.finish(c)

# Stand use and wind --------------------------------------------------------
class History:
    def __init__(self):
        self.w,self.h=HISTORY_SIZE
        self.r=random.Random(HISTORY_SEED)
        x,X,y,Y=HISTORY_EXTENT
        self.u=x+(np.arange(self.w,dtype='f')+.5)*((X-x)/self.w)
        self.v=y+(np.arange(self.h,dtype='f')+.5)*((Y-y)/self.h)
        self.data=np.zeros((self.h,self.w,3),dtype='f')
    def patch(self, u,v, size, theta=0., feather=1.):
        l,w=size
        cs,sn=cos(theta),sin(theta)
        half_x=.5*(abs(cs)*l+abs(sn)*w)*feather
        half_y=.5*(abs(sn)*l+abs(cs)*w)*feather
        a,b=self.u.searchsorted((u-half_x,u+half_x))
        m,n=self.v.searchsorted((v-half_y,v+half_y))
        x=self.u[None,a:b]-u
        y=self.v[m:n,None]-v
        return cs*x+sn*y,cs*y-sn*x,self.data[m:n,a:b,:]
    def pack(self):
        tmp=np.ones((self.h,self.w,4),dtype='f')
        # Exponentially approach coverage on overlapping marks.
        np.negative(self.data,out=self.data)
        np.expm1(self.data,out=self.data)
        np.negative(self.data,out=tmp[:,:,:3])
        img=bpy.data.images.new(PREFIX+'Ground-in traces',width=self.w,height=self.h,alpha=False,float_buffer=False)
        img.colorspace_settings.name='Non-Color'
        img.pixels.foreach_set(tmp.ravel())
        img.update()
        img.pack()
        return img

def clip(x): return np.clip(x,0.,1.)

def lanes(field):
    for u,v,theta,curve,length,width,power in LANES:
        x,y,d=field.patch(u,v,(length,width*2+abs(curve)*(length*.5)**2*2),theta)
        y-=curve*x*x+.15*np.sin(x*.14)
        fade=clip(2.5-5.*abs(x)/length)
        v0=np.exp(-(1.86*y/width)**2)
        h=fade*(power*1.3)
        d[:,:,1]+=v0*h
        d[:,:,0]+=v0*h*.18
        for offset,drift,q in [(-.78,.008,.3),(.99,.018,.48),(.82,-.005,.32)]:
            scuff=np.exp(-((y-offset-x*drift)/q)**2)*h
            d[:,:,0]+=.11*scuff
            d[:,:,1]+=.35*scuff

def rubber_turns(field):
    for i,(radius,width,length,power,u,v,theta,load,polish) in enumerate(TURNS):
        side=1. if radius>0 else -1.
        R=abs(radius)
        x,y,d=field.patch(u,v,(length*1.12,1.8*R*(1-cos(length*.55/R))+3.),theta)
        delta=np.hypot(x,y-radius)-R
        run=R*np.arctan2(x,R-side*y)
        end=clip(3.1-6.2*abs(run)/length)
        q=end*end*power*(.8+.18*np.sin(run*1.27+i)+.11*np.sin(run*2.57-i))
        # Old tread marks show as the scuffed outside shoulder. Lock
        # was applied intermittently, and each path has weathered differently.
        worn=(1.63,1.23,1.71,.92,1.81,1.7,1.01,.73,.95,.93)[i]
        n=np.sin(run*.554+i)**3+.29*np.cos(run*6.42)
        skip=clip(.58+.5*np.sin(run*.824+i)+.46*np.sin(run*1.94-i-1.)
                  +.26*np.sin(run*7.812+2*i))
        q*=worn*(.94+.37*n)*(.23+.99*skip)
        delta+=.011*np.sin(2.6*run+i)+.036*np.sin(.927*run+2*i)
        # A rubbed shoulder and tread ribs, feathering away on each side.
        for offset,amount in [(0,1.),(.63,.74 if i in (0,1,5,6,8) else 0.)]:
            if amount==0: continue
            t=(delta-offset)/width
            q2=q*amount*np.exp(-2.4*t*t)
            band=q2*(.36+.52*clip(3.-6*abs(t))+.27*np.cos(t*21.)+.24*np.cos(11.*t))
            # The tighter service-vehicle turns transfer more rubber than
            # the two sweeps on powder. Some retain a polished inside rim.
            d[:,:,0]+=np.maximum(0.,band)*load*1.13
            # Small fan of scoured powder clear of the grooves.
            fan=np.exp(-.74*(t-.36)**2)*q*amount
            d[:,:,0]+=.25*fan*load
            d[:,:,1]+=.31*fan
            if i>=3:
                # A little extra transfer where the shoulder dragged. Rub
                # is intermittent, with clean concrete inside the turn.
                scrub=clip(.64+.41*np.sin(run*.87+i)-.29*np.cos(run*.53-i))
                d[:,:,0]+=scrub*q2*load*(.52+.66*clip(.85+t*1.9))
            d[:,:,1]+=q2*polish
            d[:,:,2]+=.11*q*amount*np.exp(-11*(t-.71)**2)

def wheel_polish(field):
    for i,(u,v,a,L,w) in enumerate(ABRASIONS):
        x,y,d=field.patch(u,v,(L,w*2.2),a)
        z=2.0*(y+.05*np.sin(x*.4))/w
        t=clip(2-4*abs(x)/L)*np.exp(-1.2*z*z)
        d[:,:,1]+=t*(.7+.19*np.cos(7*z+i))
        d[:,:,0]+=t*(.16+.05*np.sin(18*z))

def service_stains(field):
    r=field.r
    for u,v,w in STAINS:
        for n in range(27):
            ext=n>8
            x0=u+r.gauss(0,(.33 if ext else .16)*w)
            y0=v+r.gauss(0,.23*w)
            a=w*(r.uniform(.08,.24) if ext else r.uniform(.35,.95))
            b=a*r.uniform(.42,.95)
            x,y,d=field.patch(x0,y0,(a,b),r.uniform(-pi,pi),2.)
            radius=np.hypot(x*(2./a),y*(2./b))
            p=clip((1.-radius)*4+.24*np.cos(x*37+y*13))
            d[:,:,0]+=p*(1.12 if ext else .47)+.17*np.exp(-1.3*radius**2)
            d[:,:,1]+=.09*p
            d[:,:,2]+=.08*np.exp(-10*(1.-radius)**2)

def oil_rings(field):
    for u,v,radius,angle in CRESCENTS:
        x,y,d=field.patch(u,v,(radius*3,radius*3),angle)
        phi=np.arctan2(y,x)
        radial=np.hypot(x,y)-radius-.033*np.cos(7*phi)
        t=np.exp(-(radial/.104)**2)*clip(2.-1.6*abs(phi))
        d[:,:,0]+=t*(1.37+.69*np.sin(phi*9.))
        d[:,:,1]+=.34*t
        d[:,:,2]+=.19*np.exp(-((radial-.086)/.11)**2)*t

def powder(field):
    r=field.r
    wind=math.atan2(B.WIND_UV[1],B.WIND_UV[0])
    for u,v,l,w in DRIFTS:
        for j in range(13):
            a,b=l*r.uniform(.14,.98), w*r.uniform(.05,.52)
            theta=wind+r.uniform(-.045,.04)
            t,g=r.uniform(-.28,.28)*l, r.gauss(0,w*.24)
            x,y,d=field.patch(u+t*cos(wind),v+g+t*sin(wind),(a,b),theta,1.6)
            s=2*x/a
            h=(y*2/b+.18*np.sin(x*.46))*(1.1-.48*s)
            # Irregular bare stretches where the last gust stripped it again.
            bare=clip(.79+.25*np.sin(.67*x+v)+.28*np.sin(.17*x+u*1.25))
            d[:,:,2]+=np.exp(-1.85*(h*h+s*s))*r.uniform(.12,.65)*bare
    # Fines gather along the exposed edges of the stand.
    field.data[:,:,2]+=np.exp(-.22*(np.minimum(PAD[3]-field.v,field.v-PAD[2]))[:,None])*.34
    # Fade the local marks through the side margins of the survey.
    x,X,_,_=HISTORY_EXTENT
    field.data*=clip(np.minimum(field.u-x,X-field.u)/4.)[None,:,None]

# The contact patches occupy more than the current parking spot. The
# lighter tidemarks were made in the hollows of the worn wheel paths.
# (u,v, extent, intensity). No liquid or wet lobe on the surface.
OIL = [(35.93,-5.21,1.36,1.72),(32.74,-4.17,.68,1.28),
       (38.11,-4.88,.86,1.84),(39.52,-6.83,.82,1.02),
       (17.48,-1.12,.56,1.34),(16.49,-.21,.7,1.28),
       (35.86,4.05,1.27,1.41),(31.41,3.35,.59,.98),
       (9.49,-16.63,.98,1.05),(22.55,-51.13,.82,.91),
       (21.19,-52.27,.7,.89),(-3.01,-53.47,1.37,1.23),
       (3.93,-121.12,.88,1.19),(15.91,-149.61,1.58,1.36),
       (16.58,-149.33,.38,1.78),(2.49,-155.47,1.03,.86),
       (3.91,-20.63,.67,.64),(3.67,-20.32,.32,.54)]
HALOS = [(32.81,-4.81,2.43,.84),(18.78,-4.39,1.27,.85),
         (21.17,-51.8,2.23,.82),(15.62,-149.41,1.83,1.12),
         (34.36,-102.98,1.9,.82),(-4.28,-12.39,2.13,.79)]
TIDES = [(-1.21,-152.13,4.29,.82),(1.8,-151.83,3.04,.69),
         (8.9,-128.21,3.4,.77),(4.3,-78.84,5.33,.88),
         (29.71,-102.5,2.83,.74),(27.62,-100.81,4.72,.95),
         (45.47,-27.,4.4,.73),(46.83,-24.74,2.6,.67),
         (7.71,-14.84,3.78,.82),(12.9,11.7,3.31,.8)]
def footprints(field):
    r=random.Random(HISTORY_SEED+92)
    for kind,marks in enumerate((OIL,HALOS,TIDES)):
        for u,v,length,load in marks:
            w=length*r.uniform(.54,1.13)
            angle=r.uniform(-1.2,1.2)
            x,y,d=field.patch(u,v,(length,w),angle,1.73)
            # A lobed contact line with small bays along its run. Displace
            # in metres so that the smallest breaks stay roughly one stone.
            q=r.random()*pi*2
            a,b=2.*x/length,2.*y/w
            s=np.hypot(a,b)+.081*np.sin(6*a-3*b+q)+.090*np.cos(5*b+q)
            s+=.069*np.cos(9*a+7*b+2*q)+.035*np.sin(13*a+7*b-q)
            s+=.051*np.sin(x*26+y*14)+.031*np.cos(y*33+x*52+q)
            z=clip((1-s)*9.)
            rim=np.exp(-((s-.914)*8.7)**2)
            dust=clip(.71+.47*np.sin(x*5.+3*y+q)+.29*np.sin(22*x-12*y))
            if kind==0:
                d[:,:,0]+=load*(z*.67+.53*rim+.37*np.exp(-1.26*s*s))*(.53+.47*dust)
                d[:,:,2]+=np.exp(-((s-1.13)*6.9)**2)*.26*dust
                # Detached hydraulic drips, between 5 and 40 cm, clustered
                # along the path followed by the hose.
                for n in range(r.randint(7,19)):
                    du,dv=r.gauss(.15,.62)*length,r.gauss(-.06,.45)*length
                    size=.056+.335*r.random()**2
                    p,h,t=field.patch(u+du,v+dv,(size,size*1.28),r.uniform(0.,pi),1.72)
                    drop=clip(2.14-np.hypot(p,h*.85)*3.9/size)
                    t[:,:,0]+=drop*r.uniform(1.3,3.1)
                    t[:,:,2]+=drop*.09
            elif kind==1:
                d[:,:,0]+=load*(z*.26+rim*dust*.98)
                d[:,:,1]+=load*z*.15
                d[:,:,2]+=.56*dust*np.exp(-((s-1.06)*9.1)**2)
            else:
                # Evaporated water leaves a pair of receding fine margins.
                inside=np.exp(-((s-.72)*13.)**2)
                d[:,:,2]+=load*dust*(rim*1.78+.58*inside+.25*z)
                d[:,:,1]+=load*dust*(.43*rim+.23*inside+.26*z)
                d[:,:,0]+=.38*dust*np.exp(-((s-1.055)*16.)**2)

# Fans of laterite eroded from the shoulder. The darkest gouges opposite
# the slabs continue on PLAIN. Here, just the thin scoured layer on top.
# Centre along the edge, width, depth into PAD, loose earth or hard crust.
FANS = [(-13.3,5.12,2.1,0),(-9.7,2.36,1.07,1),(-5.6,6.2,1.8,1),
        (-1.41,6.1,3.8,0),(1.08,4.8,1.26,1),(5.6,2.9,1.8,1),
        (12.94,2.7,2.81,0),(16.7,4.55,2.21,0),(20.03,4.2,1.12,1),
        (23.95,7.8,3.02,1),(26.86,1.8,.9,1),(31.4,3.42,1.83,0),
        (35.17,6.51,3.73,0),(39.43,6.81,1.96,1),(45.6,2.3,1.28,1),
        (50.6,3.94,2.33,0),(53.41,6.1,3.63,1),(58.76,7.13,1.3,1),
        (67.9,7.12,3.2,0)]
def shoulder(field):
    rng=np.random.default_rng(8166)
    for n,(centre,width,depth,pale) in enumerate(FANS):
        x,y,d=field.patch(centre,PAD[3],(2.77*width,2.67*depth))
        r=-y/depth
        a=(x-rng.uniform(-.76,.9)*r)/width
        lobe=1.-np.abs(1.9*a)**1.43-r
        # Abrupt coarse tongues on a broad skirt of fines. A residue
        # sheltered by each tongue runs out along +u in the prevailing wind.
        lobe+=.14*np.sin(27*a+2*r)+.15*np.sin(18*a+4*r+n)+.075*np.sin(56*a-7*r)
        lobe+=rng.uniform(-.13,.13,x.shape)
        chipped=clip(lobe*3.7+.25)*clip(1.-r+.68)
        base=clip((lobe+.58)*.71)
        grains=clip(.56+.29*np.sin(19*x-28*y)+rng.uniform(-.6,.6,x.shape))
        coat=(.43*base+.92*chipped)*(.64+.66*grains)
        if pale:
            d[:,:,2]+=coat*1.7
            d[:,:,1]+=coat*.16
        else:
            d[:,:,0]+=coat*.57
            d[:,:,2]+=coat*.31
        for q in range(5):
            span=rng.uniform(.43,1.35)*width
            v=PAD[3]-rng.uniform(.14,.88)*depth
            u=centre+rng.uniform(.09,.62)*width
            a,b,z=field.patch(u,v,(span,.91),rng.uniform(.04,.147))
            t=np.exp(-((b-.04*np.sin(a*3.7))/rng.uniform(.05,.18))**2)
            t*=clip(1.-(a*2./span)**2)
            z[:,:,2]+=t*rng.uniform(.38,.98)
            z[:,:,0]+=t*(.14 if pale else .33)

# Slight bleeding of primer and binder around the guide and old cutbacks.
def weathered_repairs(field):
    for i,j,x,y,w,h,a,m in INFILLS:
        u,v=U(i+x),V(j+y)
        p,q,d=field.patch(u,v,(w+1.97,h+1.97),a)
        # Longer on the downhill side, irregular around the fretted corner.
        edge=np.maximum(abs(p)-.5*w,abs(q)-.5*h)
        phase=3.18*u
        warp=.045*np.sin(17*p+8*q+phase)+.046*np.sin(9*q+phase)+.021*np.cos(57*p-22*q)
        dark=clip(.67-.38*np.sin(p*4+8*q)+.28*np.sin(p*16-19*q+phase))
        d[:,:,0]+=(.79*dark*np.exp(-((edge+warp)/.127)**2)+.21*np.exp(-((edge+.04)/.32)**2))
        d[:,:,2]+=.29*dark*np.exp(-((edge-.24+warp)/.23)**2)
    for t,l,w,k in MENDS:
        u,v,_=B.stripe_uv(t)
        p,q,d=field.patch(u,v,(l+1.6,w+1.36),B.STRIPE_ANGLE)
        rim=np.maximum(abs(p-q*k)-l*.52,abs(q)-w*.5)
        wash=.47+.21*np.sin(14*p+7*q)+.25*np.cos(4*p-15*q)
        d[:,:,0]+=.89*wash*np.exp(-((rim-.024)/.156)**2)


def edge_wear(field):
    """Silt and torn seal dragged out of a joint. Biased to known failures.
    Powder travels across the cut. Oil from the old binder stays close to it.
    Bake the centimetre detail into the same map as the scuffs.
    """
    rng=np.random.default_rng(27359)
    def fringe(u,v,theta,length,depth,charge):
        x,y,d=field.patch(u,v,(length,depth*4.),theta)
        side=rng.choice((-1.,1.))
        wave=rng.uniform(0.,6.28)
        rad=2*x/length
        ragged=rng.random(x.shape,'f')
        edges=clip(.48+.34*np.sin(7.4*x+wave)+.23*np.cos(22*x-wave)
                   +.19*np.cos(26*y+14*x)+.44*(ragged-.5))
        taper=clip(2.4*(1.-rad*rad))
        # Let a torn-out section collect debris on one bank. Only high
        # spots along the perimeter retain pale grains of the aggregate.
        h=y*side/depth
        loss=abs(h-.19)-(.17+.69*edges)*taper
        silt=clip(.31-3.*loss)*taper
        stain=clip(.93+.45*np.cos(5*x+wave)-.57*ragged)
        d[:,:,0]+=charge*(.95*stain*silt+.37*taper*np.exp(-1.26*h*h))
        d[:,:,2]+=taper*(.53*edges*np.exp(-((loss-.18)*3.3)**2)+
                         .26*ragged*np.exp(-2.6*(h-.77)**2))
    for (i,j,k),depth in FAILED.items():
        along=rng.uniform(.24,.81)
        fringe(U(i+((k==1) if k%2 else along)),V(j+(along if k%2 else (k==2))),
               pi/2 if k%2 else 0.,rng.uniform(1.8,4.7),rng.uniform(.072,.214),.32+depth*57.)
    for (i,j,k),loss in SPALLS.items():
        # The apron is repaired from one side. Fan out from the lost corner
        # into its slab, with scarcer dust along the other arm of the joint.
        du,dv=(-1 if k in (1,2) else 1),(-1 if k>=2 else 1)
        u,v=U(i+int(du<0)),V(j+int(dv<0))
        L=rng.uniform(.32,1.76)
        load=min(1.,loss*4.7)
        fringe(u+.31*du*L,v+dv*loss*.46,rng.uniform(-.093,.093),L,loss*1.24,.57*load)
        L=rng.uniform(.7,2.45)
        fringe(u+du*loss*.31,v+.33*dv*L,pi/2,L,loss,.74*load)
    # Sand over a few sound joints on the approach and in the foreground.
    for i,j,t in [(1,-21,.24),(0,-22,.69),(0,-19,.53),(2,-24,.18),
                  (1,-15,.97),(2,-12,.38),(3,-5,.21),(-1,-4,.8),(6,2,.61)]:
        u,v=U(i),V(j+t)
        x,y,d=field.patch(u+.085,v,(1.42,3.75))
        spread=.165+.095*np.sin(6*y+i)+.13*rng.random(x.shape,'f')
        coat=np.exp(-((x-.026*y)/spread)**2-(y/.79)**2)
        d[:,:,2]+=coat*(.9+.6*np.cos(9*x+7*y))
        d[:,:,0]+=.34*coat*clip(.84+np.sin(14*x-3*y))

def stand_use(field):
    """Short transfers along the taxi direction, little tread-width
    offsets on different visits and fragments of the dried pick-up.
    """
    rng=np.random.default_rng(646712)
    for u,v,length,width in [(34.,-4.18,8.7,.32),(34.1,-3.52,7.8,.29),
            (36.7,-4.28,6.54,.25),(34.,3.56,7.7,.31),(34.7,4.16,5.87,.33),
            (18.5,-.29,5.17,.19),(18.6,.24,4.13,.2),(17.4,-.67,3.14,.186)]:
        angle=rng.uniform(-.032,.026)
        x,y,d=field.patch(u,v,(length,1.42),angle)
        t=(y+.036*np.sin(1.14*x+u))/width
        bare=rng.random(x.shape,'f')
        q=clip(1.8-3.6*abs(x)/length)*clip(.57+.45*np.sin(x*2.9+v)+.28*np.cos(x*7.-v)+.19*bare)
        scuff=q*(.62+.53*bare)*np.exp(-2.4*t*t)
        d[:,:,0]+=scuff*(1.27+.5*np.cos(14.*t)+.44*np.sin(5.*t))
        d[:,:,1]+=.26*scuff
        d[:,:,2]+=.46*q*np.exp(-11*(t-.67)**2)
    for u,v,l,w in [(32.8,-5.9,3.75,2.27),(38.61,-6.73,2.81,1.47),
                    (35.4,-8.6,1.24,1.58),(18.14,-1.2,2.4,1.27)]:
        x,y,d=field.patch(u,v,(l,w),.18,2.)
        r=np.hypot(2*x/l,2*y/w)
        r+=.096*np.sin(11*y-3*x)+.071*np.sin(7*x-5*y)+.087*rng.random(x.shape,'f')
        d[:,:,0]+=.8*clip((1.-r)*5.)+.65*np.exp(-((r-1.)/.14)**2)
        d[:,:,2]+=.37*np.exp(-((r-1.2)/.13)**2)


def history():
    field=History()
    lanes(field)
    rubber_turns(field)
    wheel_polish(field)
    service_stains(field)
    oil_rings(field)
    footprints(field)
    # Ground-in rubber fades to an umber trace under the surface powder.
    field.data[:,:,0]*=.67
    stand_use(field)
    edge_wear(field)
    shoulder(field)
    weathered_repairs(field)
    powder(field)
    return field.pack()

# Materials -----------------------------------------------------------------
class Finish:
    """Small helpers for building and laying out the static shader trees."""
    def __init__(self, material):
        self.m=material
        self.t=material.node_tree
        self.bs=self.t.nodes['Principled BSDF']
        self.out=self.t.nodes['Material Output']
    def new(self,typ,label='',**opts):
        n=self.t.nodes.new('ShaderNode'+typ)
        n.label=label
        for k,v in opts.items(): setattr(n,k,v)
        return n
    def set(self,n,inputs):
        for k,v in inputs.items():
            socket=n.inputs[k]
            if isinstance(v,bpy.types.NodeSocket): self.t.links.new(v,socket)
            else: socket.default_value=v
        return n.outputs[0]
    def get(self,typ,inputs,**opts):
        return self.set(self.new(typ,**opts),inputs)
    def attr(self,channel):
        return self.new('Attribute',channel,attribute_name=PREFIX+channel).outputs['Vector']
    def parts(self,xyz):
        n=self.new('SeparateXYZ')
        self.set(n,{0:xyz})
        return n.outputs[:3]
    def math(self,op,a,b,clamp=False):
        return self.get('Math',{0:a,1:b},operation=op,use_clamp=clamp)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)
    def remap(self,v,a,b,c=0.,d=1.):
        return self.get('MapRange',{0:v,1:a,2:b,3:c,4:d})
    def sum(self,a,*terms):
        for f,x in terms:
            a=self.get('Math',{0:f,1:x,2:a},operation='MULTIPLY_ADD')
        return a
    def vec(self,op,x,y):
        return self.get('VectorMath',{0:x,'Scale' if op=='SCALE' else 1:y},operation=op)
    def noise(self,p,scale,detail,label,warp=0):
        return self.get('TexNoise',{0:p,'Scale':scale,'Detail':detail,'Roughness':.58,
                                    'Distortion':warp},label=label,noise_dimensions='2D')
    def tex(self,p,img,ext='REPEAT'):
        return self.get('TexImage',{0:p},image=img,label=img.name,extension=ext)
    def photo(self,p,name,key):
        import assets
        image=bpy.data.images.load(assets.path(name,key),check_existing=False)
        image.name=PREFIX+name+' '+key
        image.colorspace_settings.name='Non-Color'
        return self.tex(p,image)
    def place(self):
        cols={}
        def visit(n,col):
            if cols.get(n,-1)>=col: return
            cols[n]=col
            for inp in n.inputs:
                for link in inp.links: visit(link.from_node,col+1)
        visit(self.out,0)
        offset={}
        for n,col in cols.items():
            offset[col]=offset.get(col,0)+1
            n.location=(1200-col*315,-offset[col]*395)
        return self.m

def surface():
    f=Finish(mat('Cured cement',B.PAD_TINT))
    point=f.new('TexCoord').outputs['Object']
    value,shift,age=f.parts(f.attr('mix'))
    stain_uv=f.attr('wear_uv')
    plate_uv=f.attr('crazing_uv')
    # Anchor the service history to the stand and keep the photographic
    # impressions local to their own pour.
    x,X,y,Y=HISTORY_EXTENT
    at=f.vec('MULTIPLY',f.vec('SUBTRACT',point,(x,y,0)),(1/(X-x),1/(Y-y),1))
    rubber,rubbed,powder=f.parts(f.tex(at,history(),'CLIP'))
    wear=f.photo(stain_uv,WEAR_SET,'color')
    pores=f.photo(stain_uv,WEAR_SET,'rough')
    # Hairline cracking in localised patches, deformed as it opens around stones.
    curl=f.new('TexNoise',label='Break up reticulations',noise_dimensions='2D')
    f.set(curl,{0:point,'Scale':.57,'Detail':3,'Roughness':.54})
    warp=f.vec('SCALE',f.vec('SUBTRACT',curl.outputs['Color'],(.5,.5,.5)),.075)
    plate_uv=f.vec('ADD',plate_uv,warp)
    fracture=f.photo(plate_uv,CRAZING_SET,'color')
    # In the nearest slabs two copies of the same large fracture would
    # be legible in one pour. Make a soft cut between independent crops.
    recut=f.vec('ADD',f.vec('SCALE',stain_uv,1.40),warp)
    other=f.tex(recut,fracture.node.image)
    division=f.noise(point,.58,2.65,'Break up the repeated patches')
    choose=f.remap(division,.39,.565)
    # Keep the dark centre of each fissure intact through the overlap.
    # Averaging the two colour prints first buries the branches in the paste.
    # Traffic works the cracks open on the stand. Across the more
    # sheltered foreground the same fractures retain some powder.
    _,v,_=f.parts(point)
    opened=f.remap(v,-125.,-61.,0.,.027)
    def fissure(sample):
        return f.remap(f.math('SUBTRACT',sample,opened),.384,.221)
    first=fissure(fracture)
    broken=f.sum(first,(choose,f.math('SUBTRACT',fissure(other),first)))
    fracture=f.get('MixRGB',{0:choose,1:fracture,2:other})
    macro=f.noise(point,.106,4,'Older binder')
    # A broom brushed across the lane before curing. Only isolated runs
    # survive between polished patches and dust.
    broom=f.noise(f.vec('MULTIPLY',point,(1.,.18,1.)),18.,2.,'Drag of stiff bristles')
    cuts=f.remap(broom,.415,.61,0.,1.)
    grit=f.noise(point,3.94,3.4,'Exposed mineral')
    zone=f.noise(point,.525,4,'Penetration of cracks',.38)
    fleck=f.remap(f.sum(zone,(.49,grit)),.555,.92,.21,1.14)
    rubbed=f.mul(rubbed,fleck)
    powder=f.mul(powder,f.sum(.25,(.98,fleck)))
    # Dark rubber adheres to the exposed stone. In between, the scored
    # grooves and high spots show through even the most heavily used turn.
    broken_rub=f.sum(.118,(1.,fleck),(.23,f.math('SUBTRACT',cuts,.5)))
    rubber=f.mul(rubber,broken_rub)
    abrasion=f.math('SUBTRACT',1.,rubbed,True)
    trace=f.mul(f.mul(f.remap(zone,.42,.68),abrasion),f.math('SUBTRACT',cuts,.5))
    # Cracking is heavy only where the top has started to disintegrate.
    spread=f.remap(f.sum(zone,(.48,age)),.613,.905,.048,1.01)
    checks=f.mul(spread,broken)
    # The paste flakes away first on the older pours. In the friable
    # areas give clusters of dark aggregate their own dry, pale rims.
    weak=f.remap(f.sum(macro,(.47,zone),(-.44,wear),(.062,age)),.55,.89,.1,.81)
    stone=f.noise(point,10.3,1.52,'Open aggregate in worn cement')
    inclusions=f.mul(weak,f.remap(stone,.416,.244))
    high=f.mul(weak,f.remap(stone,.549,.718))
    # Microscopic aggregate and larger, salt-stained wear fields.
    white=f.remap(wear,.12,.45,.833,1.139)
    field=f.remap(macro,.27,.72,.9,1.09)
    # A little of the same pale fines crosses the boundary between batches.
    # Keep the age, subdue the square changes of value in weathered areas.
    wash=f.remap(f.sum(macro,(.4,zone)),.52,.87,.985,.46)
    value=f.sum(1.,(wash,f.math('SUBTRACT',value,1.)))
    mottled=f.mul(f.mul(field,white),value)
    leaf=f.remap(grit,.25,.76,.88,1.12)
    pits=f.remap(fracture,.404,.562,-.071,.079)
    leaf=f.sum(leaf,(.14,trace),(1.,pits),(-.48,inclusions),(.27,high))
    luminance=f.sum(f.mul(mottled,leaf),(-.84,checks),(-.761,rubber),(-.115,rubbed))
    light=f.math('MAXIMUM',.226,luminance)
    cement=f.vec('MULTIPLY',f.vec('SCALE',f.m.diffuse_color[:3],light),f.attr('batch'))
    warm=f.get('MixRGB',{0:f.mul(powder,.68),1:cement,2:shared._linear('#c4a479')})
    # Approach the inset with nominal roughness. Elsewhere dust
    # disperses the reflection; wheel-polished paths recover a little.
    anchor=f.new('VectorMath','To the flaking line',operation='DISTANCE')
    f.set(anchor,{0:point,1:(B.SLOT_U,B.SLOT_V,0.)})
    dist=anchor.outputs['Value']
    reach=f.remap(dist,3.,32.,.3,1.)
    # Avoid a change of gloss where the independent SPALL meshes meet
    # this surface. Keep a little local tooth through the transition.
    x0,x1,y0,y1=B.INSET
    delta=f.vec('SUBTRACT',point,((x0+x1)*.5,(y0+y1)*.5,0.))
    outside=f.vec('SUBTRACT',f.vec('ABSOLUTE',delta,(0,0,0)),((x1-x0)*.5,(y1-y0)*.5,0.))
    dx,dy,_=f.parts(outside)
    # The two smooth panels form part of a scuffed, burnished pass.
    # Feather the lobe right down to the common .72 at the aperture.
    # Even a weak remnant of the powder lobe shows as a step at 1 degree.
    away=f.math('MAXIMUM',dx,dy)
    transition=f.sum(away,(f.remap(away,.2,4.1),f.sum(-2.9,(4.,macro),(1.8,zone))))
    join=f.remap(transition,0.,5.64,0.,1.)
    tooth=f.remap(away,0.,1.36,0.,1.)
    warm=f.get('MixRGB',{0:tooth,1:f.m.diffuse_color,2:warm})
    reach=f.mul(reach,join)
    rough=f.sum(.72,(.045,reach),(1.,shift),(-.078,rubbed),(.028,powder),(.061,rubber),(.102,checks),(.036,trace),
                (.085,inclusions),(-.042,high))
    rough=f.sum(rough,(.18,f.math('SUBTRACT',.875,pores)),
                (.074,f.math('SUBTRACT',.5,grit)),(.099,f.math('SUBTRACT',macro,.5)))
    rough=f.math('MINIMUM',.9,f.math('MAXIMUM',.63,rough))
    rough=f.sum(.72,(join,f.math('SUBTRACT',rough,.72)))
    relief=f.sum(f.mul(grit,.29),(.41,pores),(-1.1,checks),(.23,zone),(.095,trace),(.55,pits),
                 (-.39,inclusions),(.21,high))
    normal=f.get('Bump',{'Height':relief,'Distance':.0031,'Strength':f.mul(.67,tooth)},label='Chips in the paste')
    p=f.set(f.bs,{'Base Color':warm,'Roughness':rough,'Normal':normal})
    grain=f.get('BsdfDiffuse',{'Color':warm,'Roughness':.23,'Normal':normal},label='Powder in the bloom')
    coating=f.remap(wear,.15,.445,.42,.53)
    cover=f.sum(coating,(.18,powder),(-.298,rubbed),(.62,checks),(.344,inclusions),(-.214,high))
    # Scuffs eat into the reflected sky even over the burnished lane.
    coverage=f.sum(f.mul(reach,cover),(.464,f.mul(tooth,rubber)))
    coverage=f.math('ADD',coverage,0.,True)
    final=f.get('MixShader',{0:coverage,1:p,2:grain})
    f.t.links.new(final,f.out.inputs[0])
    return f.place()

def mineral(name,color,rough=.8,depth=.43,bank=False):
    """Fine sand dulls exposed sealant in patches at the glancing sun angle."""
    f=Finish(mat(name,color,rough))
    pos=f.new('TexCoord').outputs['Object']
    pits=f.noise(pos,8.,2.,'Quartz in bitumen')
    dust=f.noise(pos,.76,3.,'Sand over mastic')
    value=f.remap(f.sum(dust,(.55,pits)),.46,1.04,.79,1.19)
    if bank:
        # Compacted sand mutes the glossy facets on the two cut faces.
        # Only the washed areas expose the darker mastic underneath.
        sand=f.remap(f.sum(dust,(.22,pits)),.502,.676)
        value=f.sum(value,(.265,sand))
        amount=f.sum(.734,(-.36,sand))
    else:
        amount=f.remap(f.sum(dust,(.35,pits)),.47,.89,depth-.33,depth+.27)
    col=f.vec('SCALE',f.m.diffuse_color[:3],value)
    if bank:
        col=f.get('MixRGB',{0:f.mul(sand,.81),1:col,2:shared._linear('#a29279')})
    lobe=f.remap(dust,.27,.71,rough-.034,rough+.044)
    relief=f.noise(pos,64.,2.,'Paste lost around gravel')
    normal=f.get('Bump',{'Height':relief,'Distance':.00078,'Strength':.67})
    p=f.set(f.bs,{'Base Color':col,'Roughness':lobe,'Normal':normal})
    grain=f.get('BsdfDiffuse',{'Color':col,'Roughness':.24,'Normal':normal})
    shader=f.get('MixShader',{0:amount,1:p,2:grain})
    f.t.links.new(shader,f.out.inputs[0])
    return f.place()

# Dry pours, inset boundary and support -------------------------------------
def cell_data(b,i,j,start,r):
    # Base sand colour follows batches across two or three adjacent pours.
    # The state of the surface is specific to the slab.
    batch=random.Random(SLAB_SEED+floor((i+.4*j)/3)+27*floor(j/2))
    bias=batch.uniform(-.027,.027)
    typical=(r.uniform(.937,1.063)+bias,r.uniform(-.017,.017),r.uniform(.15,.78))
    mix=RECAST.get((i,j),POURS.get((i,j),typical))
    b.data_since('mix',start,mix)
    temp=batch.uniform(-.042,.042)+batch.uniform(-.041,.041)
    if (i,j) in RECAST: temp=-.082
    b.data_since('batch',start,(1.+temp*.60,1.+.09*temp,1.-temp*.92))
    # Random orientation and scale within each 5.6 m pour.
    for key,size in [('wear_uv',5.),('crazing_uv',3.28)]:
        a=r.random()*2*pi
        scale=r.uniform(.80,1.18)/size
        sx,sy=scale*cos(a),scale*sin(a)
        dx,dy=r.random(),r.random()
        b.data.setdefault(key,[]).extend(
            (u*sx-v*sy+dx,v*sx+u*sy+dy,0.) for u,v,z0 in b.points[start:])

def tar_height(i,j,edge,q):
    """Shared centre elevation on both banks. q runs counterclockwise."""
    a,b=((0,-1),(1,0),(0,1),(-1,0))[edge]
    other=FAILED.get((i+a,j+b,(edge+2)%4),0.)
    q0=q
    if other: q=1.-q
    depth=other or FAILED.get((i,j,edge),0.)
    t=min(1.,max(0.,(q-.12)*6),max(0.,(.88-q)*5))
    z=-.00086
    if edge in (1,3):
        # A flush drift over the old bitumen, often several metres long.
        u=U(i+(edge==1))
        v=V(j+(q0 if edge==1 else 1.-q0))
        cover=.5+.315*sin(1.34*v+.91*u)+.185*sin(3.12*v-3.58*u)
        z+=.00053*cover*min(1.,q*5.,(1.-q)*5.)
    return z-depth*t*(.84+.16*sin(q*14.87))

def broken_banks(cross,j,knots):
    """Stations ordered from low to high v, identical for both slabs.

    A blow takes out a short irregular arc of one concrete shoulder,
    sometimes nicking the opposite bank of the same joint.
    """
    x0,x1,y0,y1=BANK_RANGE
    if not (x0<=cross<=x1 and y0<=j<=y1): return {}
    r=random.Random(BANK_SEED+cross*7+j*137)
    extra={}
    for _ in range(r.choices(BANK_LOSSES,BANK_WEIGHTS)[0]):
        centre=r.uniform(.127,.873)
        length=r.uniform(.14,.79)
        size=r.uniform(.014,.048)
        side=r.randrange(2)
        count=ceil(length/.033)
        for m in range(count+1):
            rel=2*(m+r.uniform(-.24,.24))/count-1 if 0<m<count else 2*m/count-1
            q=centre+rel*.5*length/P
            if any(abs(q-k)<.009/P for k in knots): continue
            width=size*max(0.,1.-rel**2)**.57*r.uniform(.55,1.23)
            pair=[width,width*r.uniform(.01,.28)]
            extra[q]=pair if side==0 else pair[::-1]
            knots.append(q)
    knots.sort()
    return extra

def broken_corner(b,r,u,v,du,dv,xw,yw,loss,k):
    """Uneven break across a corner, the lip and the granular floor below."""
    count=ceil(loss/.009)
    phase=r.random()*2*pi
    sx,sy=loss*r.uniform(.65,1.04),loss*r.uniform(.69,.97)
    outer=b.vert((u,v,-.00086))
    rim=[]
    for j in range(count+1):
        fraction=j/count if k%2==0 else 1.-j/count
        a=fraction*pi*.5
        f=.79+.125*sin(a*4+phase)+.055*cos(a*18+phase)+r.uniform(-.066,.066)
        x=xw+.004+sx*f*sin(a)
        y=yw+.004+sy*f*cos(a)
        gutter=-.0025-r.uniform(.006,.018)*loss
        p=b.vert((u+du*x,v+dv*y,0.))
        radius=r.uniform(.85,.93)
        q=b.vert((u+du*x*radius,v+dv*y*radius,gutter))
        rim.append((p,q,outer))
    for p,q in zip(rim,rim[1:]):
        b.face((p[0],p[1],q[1],q[0]),1)

    # Triangulate the eroded floor, respecting both edges of the old seal.
    # Work within a few centimetres of zero for numerical precision.
    anchors=[outer]+[row[1] for row in reversed(rim)]
    coords=[Vector((b.points[k][0]-u,b.points[k][1]-v)) for k in anchors]
    n=ceil(loss/.011)
    for j in range(n):
        for i in range(n):
            x=sx*(i+r.uniform(.11,.89))/n
            y=sy*(j+r.uniform(.11,.89))/n
            coords.append(Vector((du*x,dv*y)))
    verts,_,tri,source,_,_=delaunay_2d_cdt(coords,[],[list(range(len(anchors)))],1,1e-6)
    keys={}
    for face in tri:
        for n0 in face:
            if n0 in keys: continue
            idx=source[n0][0]
            if idx<len(anchors):
                keys[n0]=anchors[idx]
            else:
                x,y=verts[n0]
                z=-.0025-loss*(.017+.006*sin(77*x+19*y)+r.uniform(-.006,.006))
                keys[n0]=b.vert((u+x,v+y,z))
        b.face([keys[p] for p in face],2)
    return rim

def pour(b,i,j):
    xmin,xmax,ymin,ymax=PAD
    l,h=max(xmin,U(i)),min(xmax,U(i+1))
    lo,hi=max(ymin,V(j)),min(ymax,V(j+1))
    start=len(b.points)
    r=random.Random(SLAB_SEED+i+103*j)
    dense=-4<=i<=13
    # All edges common to two cells are subdivided identically.
    def parts(axis,cross):
        if axis=='u': return 6 if dense else 1
        return (3 if hi-lo<P*.4 else 12) if -3<=cross<=12 else 1
    divisions=[parts('u',j),parts('v',i+1),parts('u',j+1),parts('v',i)]
    rim=[lo==ymin,h==xmax,hi==ymax,l==xmin]
    opening=[j==1 and i in (-1,0),j==0 and i==-2,
             j==-1 and i in (-1,0),j==0 and i==1]
    bounds=[a or o for a,o in zip(rim,opening)]
    # A complete kerf on our side of INSET. Nominal half-width elsewhere.
    width=[.004 if a else (B.SLOT_W-.003 if o else r.uniform(.005,.0105)) for a,o in zip(rim,opening)]
    corners=[(l,lo),(h,lo),(h,hi),(l,hi)]
    dirs=[(1,1),(-1,1),(-1,-1),(1,-1)]
    ids=[]
    walls=[]
    def section(u,v,w,z,t0,t1,gutter,depth,outer):
        # Three rings. Sound surface / chamfer / dust or sunken tar.
        ids.append([b.vert((u+w,v+z,0.)),b.vert((u+t0,v+t1,gutter)),b.vert((u,v,depth))])
        walls.append(outer)
    for k,((u,v),(du,dv)) in enumerate(zip(corners,dirs)):
        sx=(3,1,1,3)[k]
        sy=(0,0,2,2)[k]
        loss=SPALLS.get((i,j,k),EDGE_CHIPS.get((i,j,k),0.))
        if loss:
            corners_cut=broken_corner(b,r,u,v,du,dv,width[sx],width[sy],loss,k)
            ids.extend(corners_cut)
            walls.extend([False]*(len(corners_cut)-1)+[bounds[k]])
        elif j==1 and i in (-1,0) and v==V(1) and u==U(0):
            half=B.SLOT_W*.5
            section(u,v,du*(half+.0035),dv*(width[sy]+.004),
                    du*(half+.0002),dv*width[sy],-SLOT_DEPTH*.95,-SLOT_DEPTH,bounds[k])
        else:
            section(u,v,du*(width[sx]+.004),dv*(width[sy]+.004),
                    du*width[sx],dv*width[sy],-.0007,-.00086,bounds[k])
        n=divisions[k]
        u2,v2=corners[(k+1)%4]
        ex,ey=((0,1),(-1,0),(0,-1),(1,0))[k]
        # The shoulders break away at irregular intervals. A given
        # point on the seal must be shared, in reverse order, by both slabs.
        seed=(i+(k==1))*307+(j+(k==2))*71+int(k%2)*13
        rr=random.Random(SLAB_SEED+seed)
        knots=[m/n+(rr.uniform(-.29,.29)/n if n>4 else 0.) for m in range(1,n)]
        broken=broken_banks(i+(k==1),j,knots) if k%2 else {}
        # Continue the open slot on the *outside* of the far INSET edge.
        # The extra stations on the cross-cut remove the little end wall
        # that would otherwise be seen down the length of the slot.
        throat=(j==1 and k%2==1 and i+(k==1)==0)
        if throat:
            knots.extend(s/P for s in (.033,.104,.186,.276,.362,.491,.574,.668))
            knots.sort()
        if k==0 and opening[k]:
            knots.extend(s/P if i==0 else 1.-s/P for s in (.019,.029,.072,.19))
            knots.sort()
        for pos in (reversed(knots) if k>=2 else knots):
            q=1.-pos if k>=2 else pos
            z=tar_height(i,j,k,q)
            chip=broken.get(pos,(0.,0.))[int(k==3)]
            d=width[k]*r.uniform(.75,1.18)+.59*chip
            spall=(r.random()**9)*.006
            edge=d+r.uniform(.0032,.0064)+spall+.41*chip
            drop=z*r.uniform(.69,.94)-spall*.035-.056*chip
            if k==0 and opening[k] and min(q,1.-q)*P<.022:
                d=width[k]
                edge=d+.004
                z=-SLOT_DEPTH
                drop=-SLOT_DEPTH*.94
            if throat:
                x=min(1.,pos*P/SLOT_RISE)
                weight=1.-x*x*(3.-2.*x)
                z+=weight*(-SLOT_DEPTH-z)
                drop+=weight*(-SLOT_DEPTH*.95-drop)
                d+=weight*(B.SLOT_W*.5+.0002-d)
                edge+=weight*(B.SLOT_W*.5+.0035-edge)
            section(u+(u2-u)*q,v+(v2-v)*q,ex*edge,ey*edge,
                    ex*d,ey*d,drop,z,bounds[k])
    b.face(p[0] for p in ids)
    for idx,(p,q) in enumerate(zip(ids,ids[1:]+ids[:1])):
        if p[2]==q[2]: continue
        for layer in (0,1):
            m=3 if layer and min(b.points[p[2]][2],b.points[q[2]][2])<-.003 else layer+1
            b.face((p[layer],p[layer+1],q[layer+1],q[layer]),m)
        if walls[idx]:
            a,d=(b.vert((*b.points[q0][:2],B.BED_Z)) for q0 in (p[2],q[2]))
            b.face((p[2],a,d,q[2]),3)
    cell_data(b,i,j,start,random.Random(SLAB_SEED+i+103*j))

def slabs(c):
    b=Batch('Pours and expansion cuts',[surface(),mineral('Ravelled edges','#7c7162',.78,bank=True),
            mineral('Dust-filled mastic','#4b4137',.79,bank=True),mineral('Open bitumen','#403831',.87,.71)])
    x,X,y,Y=PAD
    for j in range(floor((y-V(0))/P),ceil((Y-V(0))/P)):
        for i in range(floor((x-U(0))/P),ceil((X-U(0))/P)):
            if j==0 and i in (-1,0): continue
            pour(b,i,j)
    b.finish(c)
    # A transient query surface to bed embedded grains in actual spalls.
    return BVHTree.FromPolygons(b.points,b.faces)

# The two outside reaches of the guide stripe --------------------------------
def breaks():
    c,s=cos(B.STRIPE_ANGLE),sin(B.STRIPE_ANGLE)
    cuts=[(t-a*.5,t+a*.5,k) for t,a,w,k in MENDS]
    cuts.extend((t-a*.5,t+a*.5,k) for t,a,k in LOST)
    for zero,rate,origin in [(U(0),c,B.STRIPE_O[0]), (V(0),s,B.STRIPE_O[1])]:
        for n in range(-30,31):
            t=(zero+n*P-origin)/rate
            # Stand off the chipped shoulders, particularly at the full
            # kerf on our side of INSET. The correction is in normal metres.
            damaged=rate==c and n in (-3,-2,-1,1,11,12)
            w=((.038 if damaged else .019)+.004*abs(sin(n*12.3)))/rate
            if B.RUN[0]<t<B.RUN[1] and not A<t<Z:
                cuts.append((t-w,t+w,s/c if rate==c else -c/s))
    return sorted(cuts)

def chalk():
    f=Finish(mat('Oxide white',B.LINE_TINT,.74))
    at=f.new('TexCoord').outputs['Object']
    # The values return exactly to the shared dry line at both hand-offs.
    u,v,_=f.parts(at)
    t=f.sum(0.,(cos(B.STRIPE_ANGLE),f.math('SUBTRACT',u,B.STRIPE_O[0])),
                  (sin(B.STRIPE_ANGLE),f.math('SUBTRACT',v,B.STRIPE_O[1])))
    distance=f.math('ABSOLUTE',t,0.)
    fade=f.remap(distance,Z+.008,Z+.57)
    chalk=f.noise(at,10.,3.,'Chalk binder')
    chalking=f.remap(chalk,.31,.68,1.084,1.22)
    damage=f.noise(at,1.87,4.,'Wheel scuffs')
    scuff=f.remap(damage,.534,.658,0.,.61)
    film=f.sum(chalking,(-1.,scuff))
    worn=f.vec('SCALE',f.m.diffuse_color[:3],film)
    col=f.get('MixRGB',{0:fade,1:f.m.diffuse_color,2:worn})
    burnish=f.noise(at,.32,3.,'Polished by tyres')
    buff=f.remap(burnish,.35,.6,-.24,-.093)
    rough=f.sum(.74,(fade,f.sum(buff,(.44,scuff))))
    # The oxide-loaded paint scatters across the worn brush marks. It
    # retains more of the low sky than the adjacent porous aggregate.
    index=f.sum(1.5,(.242,fade))
    # Cross-strokes in the chalk binder leave a directional tooth.
    # The stroke is weakest on the abraded runs and disappears at the
    # two joins so both ends still meet the close paint at roughness .74.
    tooth=f.sum(.86,(.385,f.math('SUBTRACT',.5,burnish)),(-1.05,scuff))
    streaks=f.mul(fade,f.math('MAXIMUM',0.,tooth))
    direction=f.get('CombineXYZ',{0:cos(B.STRIPE_YAW),1:sin(B.STRIPE_YAW)})
    f.set(f.bs,{'Base Color':col,'Roughness':rough,'IOR':index,
                'Anisotropic':streaks,'Tangent':direction})
    return f.place()

def paint_bank(t,d,z=B.PAINT_Z):
    # The local form of B.stripe(t,d,z), rotated once in Batch.finish.
    return B.stripe_uv(t,d,z)

# A wheel scrubs one side through to the old ground first. Each entry
# gives t, half length and a signed maximum fraction lost across the line.
ABRADED_PAINT=((-10.06,.69,.79),(-6.86,.32,-.62),(4.23,.49,-.72),
               (8.71,.21,.84),(10.54,.47,.67),(13.44,.45,-.58),
               (16.33,.99,-.77),(19.72,.646,.81),(21.21,.24,.75),
               (25.08,1.18,-.94),(26.29,.35,.58),(31.44,.41,.69),
               (35.21,.91,-.92),(38.88,.51,.67),(40.93,.25,-.59),
               (42.99,.68,.89),(47.6,.53,-.86),(52.36,1.46,.77))
def stripe_loss(t):
    for u,w,s in ABRADED_PAINT:
        delta=abs(t-u)/w
        if delta>=1.: continue
        chipped=.82+.235*cos(13.71*t)+.18*sin(32.94*t)-.142*sin(69.27*t)
        return s*min(1.,chipped)*(1.-delta**2)**.74
    return 0.

def paint_piece(b,r,t0,t1,k0,k1):
    """Extruded irregular film. Top stays level with the adjoining hero.
    Joints follow their true oblique passage all the way across the line."""
    length=t1-t0
    if length<.005: return
    step=COAT_STEP if abs(t0)>12. else .019
    n=max(2,ceil(length/step))
    pitch=length/n
    prev=None
    corners=None
    for j in range(n+1):
        q=j/n
        t=t0 if j==0 else t1 if j==n else t0+(t1-t0)*q
        contact=(j==0 and t0==Z) or (j==n and t1==A)
        cap=(j==0 or j==n)
        ridge=(1-q)*k0+q*k1
        lost=stripe_loss(t)
        row=[]
        for idx,a in enumerate(COATS):
            d=a*HALF
            x=t
            if not contact and not (cap and t in B.RUN):
                if idx in (0,len(COATS)-1):
                    notch=(.5+.5*sin(11*t+a))**4
                    d-=a*(r.uniform(.0002,.0016)+r.random()**4*(.005+.007*notch))
                else: d+=r.uniform(-.0023,.0023)
                if cap:
                    x+=(1 if j==0 else -1)*r.random()**1.8*min(.012,.43*pitch)
            # Compress every station, keeping their order along a broken
            # edge. At a cut the film still ends parallel to the kerf.
            d=d*(1.-abs(lost))-HALF*lost
            x+=ridge*d
            top=paint_bank(x,d)
            row.append(b.vert(top))
        skin=[b.vert((*b.points[row[k]][:2],0.)) for k in (0,-1)]
        if cap and not contact:
            foot=[skin[0]]+[b.vert((*b.points[k][:2],0.)) for k in row[1:-1]]+[skin[1]]
            for k in range(len(row)-1):
                ends=(row[k],row[k+1],foot[k+1],foot[k])
                b.face(ends if j else ends[::-1],1)
        if j:
            for k in range(len(row)-1):
                b.face((prev[k],row[k],row[k+1],prev[k+1]))
            b.face((prev[0],corners[0],skin[0],row[0]),1)
            b.face((prev[-1],row[-1],skin[1],corners[1]),1)
        prev,corners=row,skin

def paint(c):
    materials=[chalk(),mineral('Paint edge','#b4aa90',.80,.30)]
    r=random.Random(LINE_SEED)
    for low,high,label in [(B.RUN[0],A,'west'),(Z,B.RUN[1],'east')]:
        b=Batch('Chalk guide '+label,materials)
        t,slant=low,0.
        for to,end,k in [(a,d,w) for a,d,w in breaks() if low<a<high]+[(high,high,0.)]:
            paint_piece(b,r,t,to,slant,k)
            t,slant=end,k
        b.finish(c)


# Local losses, repairs and the margins -------------------------------------
def centre_line(r,a,b):
    """Offset successive midpoints normal to the large-scale course.
    Keeping progression along the first chord rules out loops in a fork."""
    x,y=a
    dx,dy=b[0]-x,b[1]-y
    L=hypot(dx,dy)
    n=2**max(4,ceil(math.log2(L/.039)))
    off=[0.]*(n+1)
    step=n
    gain=r.uniform(.06,.12)
    while step>=2:
        for i in range(0,n,step):
            off[i+step//2]=.5*(off[i]+off[i+step])+r.uniform(-gain,gain)
        gain*=.49
        step//=2
    return [(x+dx*i/n-dy*q,y+dy*i/n+dx*q) for i,q in enumerate(off)]

def scar(b,r,path,width,height,kind,edge=0):
    """Thin ridges of slurry and dark fines in a fissure.
    The edges feather into the paving, without a second coplanar plane."""
    n=len(path)-1
    if n<2: return
    prev=None
    for i,(u,v) in enumerate(path):
        upto=path[min(i+1,n)]
        last=path[max(i-1,0)]
        du,dv=upto[0]-last[0],upto[1]-last[1]
        length=max(.0001,hypot(du,dv))
        taper=min(1., (n-i+.02)*6./n,(i+.02)*9./n)**.46
        half=.5*width*r.uniform(.61,1.17)*taper
        x,y=-dv*half/length,du*half/length
        z=height*r.uniform(.85,1.)*(.88+.12*taper)
        row=[b.vert((u+x*f,v+y*f,z*h)) for f,h in
             [(-1.32,.02),(-.48,1.),(.42,1.),(r.uniform(.89,1.44),.02)]]
        if i:
            for j in range(3): b.face((prev[j],row[j],row[j+1],prev[j+1]),kind if j==1 else edge)
        prev=row

def heat_cracks(c):
    b=Batch('Heat cracks',[mineral('Dry grit in cracks','#74695c',.82,.71),
            mineral('Fractured binder','#50473e',.78,.68)])
    seal=Batch('Local tar repairs',[mineral('Feathered repair','#766754',.80,.63),
            mineral('Oxidised bitumen','#433b33',.8,.73)])
    for idx,(i,j,x,y,a,d,scale) in enumerate(FRACTURES):
        r=random.Random(CRACK_SEED+idx)
        p=centre_line(r,(U(i+x),V(j+y)),(U(i+a),V(j+d)))
        def lock(points):
            return [(min(U(i+1)-.045,max(U(i)+.045,u)),
                     min(V(j+1)-.045,max(V(j)+.045,v))) for u,v in points]
        if idx>=12 and len(p)>69:
            # Foreshortening swallows finer bends in the mid distance.
            p=p[::2]
        p=lock(p)
        scar(b,r,p,.021*scale,.000091,1)
        for k in range(r.randint(2,5)):
            where=int((len(p)-1)*r.uniform(.14,.87))
            mid=p[where]
            theta=math.atan2(d-y,a-x)+(-1)**k*r.uniform(.52,1.4)
            length=r.uniform(.44,1.83)
            end=mid[0]+cos(theta)*length,mid[1]+sin(theta)*length
            end=lock([end])[0]
            if hypot(end[0]-mid[0],end[1]-mid[1])<.25: continue
            fork=centre_line(r,mid,end)
            if idx>=12: fork=fork[::2]
            scar(b,r,lock(fork),r.uniform(.0059,.0142)*scale,.000048,1)
        for j0,start,end,width in SEALS:
            if idx!=j0: continue
            a0=round(start*(len(p)-1))
            b0=max(a0+2,round(end*(len(p)-1)))
            scar(seal,r,p[a0:b0+1],width,.00024,1)
    b.finish(c)
    seal.finish(c)

def mends(c):
    """Old flush patches across the line. Small proud, irregularly screeded
    shoulders and ochre cement mixed into the exposed patch."""
    b=Batch('Guide line mends',[mineral('Cold patch','#686152',.81,.63),
            mineral('Later cement','#756c5f',.83,.57),mineral('Old adhesive','#534939',.76,.67)])
    r=random.Random(PATCH_SEED)
    for idx,(t,length,width,k) in enumerate(MENDS):
        n=ceil(width/.021)
        prev=None
        off=r.uniform(-.105,.105)
        angle=r.random()*pi
        front=r.uniform(2.1,9.8)
        back=r.uniform(2.45,7.8)
        for j in range(n+1):
            q=j/n
            d=width*(q-.5+off)
            f=min(1.,(q+.001)*front,(1.001-q)*back)
            taper=f**(.75 if idx%2==0 else .23)
            undulation=sin(9.6*q+angle)+.7*sin(26.*q+angle)
            edge_factor=min(1.,abs(d)*5.)
            depth=.5*length*taper*(1.-edge_factor*.16*undulation)
            centre=t+d*k+edge_factor*(.07*sin(q*7+angle)+.009*cos(q*54))
            sides=[]
            for s in (-1.,1.):
                side=centre+s*(depth*r.uniform(.87,1.065))
                edge=side+s*r.uniform(.006,.041)
                sides.append((edge,side))
            (l,x),(h,y)=sides
            row=[b.vert(B.stripe_uv(u,d,z)) for u,z in [(l,.000009),(x,.00014),(y,.00014),(h,.000009)]]
            if prev:
                for col in range(3):
                    b.face((prev[col],prev[col+1],row[col+1],row[col]),idx%2 if col==1 else 2)
            prev=row
        for sign in (-1,1):
            if r.random()<.28: continue
            d0=width*(off+.4*sign)
            x,y,_=B.stripe_uv(t+d0*k,d0)
            i,j=floor((x-B.SLOT_U)/P),floor((y-V(0))/P)
            end=B.stripe_uv(t+d0*k+r.uniform(-.23,.23),d0+sign*r.uniform(.18,.61))[:2]
            path=centre_line(r,(x,y),end)
            clear=[]
            for u,v in path:
                if not (U(i)+.056<u<U(i+1)-.056 and V(j)+.056<v<V(j+1)-.056): break
                clear.append((u,v))
            if len(clear)>2: scar(b,r,clear,.052,.000125,2,1)
    # Smaller losses where narrow seals were brushed over bare cement.
    for t,length,k in LOST:
        if B.INSET[0]<B.stripe_uv(t)[0]<B.INSET[1]: continue
        path=[B.stripe_uv(t+k*d+.011*sin(d*39),d)[:2] for d in np.linspace(-.23,.33,33)]
        scar(b,r,path,length*.71,.000155,2)
    b.finish(c)

def gravel(c):
    r=random.Random(GRIT_SEED)
    b=Batch('Shoulder gravel',[mat('Flint','#615548',.86),mat('Red stone','#916145',.82),
                              mat('Quartz','#aca18c',.80),mat('Trampled aggregate','#837566',.87)])
    for u0,v0,length in GRIT_FANS:
        for j in range(r.randint(24,59)):
            q=r.random()**1.6
            u=u0+length*q
            v=v0+r.gauss(0,.045+.16*q)+q*.09
            if v>PAD[3]-.025 or v<PAD[2]+.025: continue
            theta=r.uniform(-pi,pi)
            cs,sn=cos(theta),sin(theta)
            l=r.uniform(.003,.016)*(1.31-q*.76)
            w=l*r.uniform(.3,.94)
            h=r.uniform(.0006,.0019)
            n=r.randint(4,8)
            idx=r.randrange(len(b.mats))
            bottom,top=[],[]
            for i in range(n):
                angle=2*pi*(i+r.uniform(-.24,.24))/n
                x=l*cos(angle)*r.uniform(.82,1.10)
                y=w*sin(angle)*r.uniform(.79,1.11)
                dx=x*cs-y*sn
                dy=x*sn+y*cs
                bottom.append(b.vert((u+dx,v+dy,-.002)))
                top.append(b.vert((u+dx*.61,v+dy*.68,h*r.uniform(.54,1.))))
            for i in range(n):
                b.face((bottom[i-1],bottom[i],top[i],top[i-1]),idx)
            b.face(top,idx)
    b.finish(c)

def ghosts(c):
    """Remnants of the offset pass, with actual height and broken edges."""
    b=Batch('Earlier margins',[mineral('Abraded calcium','#c7bca2',.687,.27)])
    r=random.Random(LINE_SEED+22)
    for i,(t0,L) in enumerate(GHOSTS):
        n=ceil(L/.023)
        s=(-1)**i
        prev=None
        for j in range(n+1):
            t=t0+L*(j/n-.5)
            offset=(.077+.006*sin(t*1.83)+.003*cos(t*7.3))*s
            span=r.uniform(.006,.017)
            broken=sin(13.4*t)+r.uniform(-.8,.56)>.62
            u,v,_=paint_bank(t,offset)
            # Vestiges of the first coat are scoured out at each saw cut.
            if (abs(math.remainder(u-U(0),P))<.051 or
                abs(math.remainder(v-V(0),P))<.052):
                prev=None
                continue
            if j and j<n and not broken:
                h=.000262
            else: h=0.
            current=[b.vert(paint_bank(t,offset+a*span,z*h))
                     for a,z in [(-1.,0.),(-.58,1.),(.42,1.),(1.,0.)]]
            if prev and (h or last):
                for k in range(3): b.face((prev[k],current[k],current[k+1],prev[k+1]))
            prev=current
            last=h
    b.finish(c)

def embedded_chip(b,r,u,v,angle,rx,ry,h,m,splinter=False):
    """Make an irregular, cambered contact with a ring seated into the slab."""
    n=r.choice((5,6,7,9))
    cs,sn=cos(angle),sin(angle)
    pts=[]
    for i in range(n):
        a=2*pi*(i+r.uniform(-.295,.295))/n
        f=r.uniform(.62,1.13)
        x=rx*cos(a)*f
        y=ry*sin(a)*f
        pts.append((x*cs-y*sn,x*sn+y*cs))
    # Thin skin with a sunward and a shaded lip. No face in the load plane.
    inner,outer=[],[]
    for x,y in pts:
        outer.append(b.vert((u+x,v+y,-.000061)))
        scale=r.uniform(.48,.78) if splinter else .84
        inner.append(b.vert((u+scale*x,v+scale*y,h*r.uniform(.42,1.))))
    centre=b.vert((u,v,h))
    for k in range(n): b.face((inner[k-1],inner[k],centre),m)
    for k in range(n):
        b.face((outer[k-1],outer[k],inner[k],inner[k-1]),m)

def fretting(c,paving):
    r=random.Random(RAVEL_SEED)
    b=Batch('Fretted lips',[mineral('Ochre chip','#9e8970',.83,.48),
           mineral('Blue-grey chip','#777572',.81,.61),mineral('Dry small void','#61574e',.85,.7),
           mineral('Exposed binder','#aca18e',.79,.45)])
    for i,j,along,side,length,spread in FISSURED_LIPS:
        a=U(i)
        v=V(j+along)
        for n in range(r.randint(7,15)):
            axis=r.uniform(0.01,1.)**2
            du=.052+spread*axis
            u=a+du*side
            y=v+r.gauss(0,length*.33)
            scale=r.uniform(.014,.066)*(1-.61*axis)
            embedded_chip(b,r,u,y,r.uniform(1.,2.12),scale,scale*r.uniform(.34,.76),
                    r.uniform(.00017,.00039),r.choice([1,2,2,3]),True)
            # Several smaller stones to a crumbled edge with a cool grey core.
            for k in range(r.randint(4,13)):
                radius=r.uniform(.004,.0148)
                offset=r.gauss(.007,.033)
                x=a+side*max(.042,du+offset)
                z=y+r.gauss(.023,.105)
                embedded_chip(b,r,x,z,r.random()*pi,radius,radius*r.uniform(.53,1.),
                        r.uniform(.00033,.00118),r.choice([0,0,1,1,2,3]),True)
    # Fine chips collected against the cross-cut at V(1). Thin, dragged
    # streaks run into the first cracks, with one short spill of dark grit.
    for start,offset,extent,spread,N in ((1.62,.063,.36,.032,35),
            (2.21,.24,.24,.083,15),(3.23,.094,.7,.036,51),
            (3.21,1.2,.58,.12,18),(.29,.074,.23,.031,25)):
        for k in range(N):
            along=r.random()**2.63
            u=start+extent*along
            v=V(1)+max(.052,offset+r.gauss(0.,spread*1.77)+along*.12)
            size=r.uniform(.00095,.0043)*(1.-along*.52)
            if k<3: size*=2.4
            height=min(.00189,size*r.uniform(.18,.51))
            embedded_chip(b,r,u,v,r.uniform(-.52,.52),size,size*r.uniform(.42,.86),
                          height,r.choice([0,1,2,2,3]),True)
    for k,(u,v,h) in enumerate(b.points):
        hit=paving.ray_cast((u,v,.01),(0.,0.,-1.),.055)[0]
        if hit is not None:
            b.points[k]=(u,v,h+hit.z)
    b.finish(c)

def bitumen_drops(c):
    b=Batch('Lift-off drips in sealant',[mineral('Bitumen drips','#484039',.785,.61),
           mineral('Faded bits of sealant','#675942',.81,.52)])
    for idx,t,offset,length in SEAL_TAILS:
        i,j,x,y,a,d,_=FRACTURES[idx]
        r=random.Random(CRACK_SEED+idx)
        line=centre_line(r,(U(i+x),V(j+y)),(U(i+a),V(j+d)))
        u,v=line[round((len(line)-1)*t)]
        angle=math.atan2(d-y,a-x)+r.uniform(-.35,.35)
        cs,sn=cos(angle),sin(angle)
        for n in range(r.randint(12,28)):
            q=r.random()**1.6
            along=length*q
            off=offset*q+r.gauss(.04,.038+q*.042)
            px=u+along*cs-sn*off
            py=v+along*sn+cs*off
            if not (U(i)+.064<px<U(i+1)-.064 and V(j)+.064<py<V(j+1)-.064): continue
            rad=r.uniform(.008,.044)*(1.-.53*q)
            embedded_chip(b,r,px,py,angle+r.uniform(-.4,.4),rad*1.17,rad*r.uniform(.46,.84),
                    r.uniform(.00028,.00071),r.randrange(2))
    b.finish(c)

# Tar patching in a sawn excavation. Positions in slab coordinates, then
# dimensions in metres, saw angle and finish. Kept entirely within one pour.
INFILLS = [(-1,-21,.71,.55,1.53,2.66,.056,0),
           (4,-17,.79,.65,.91,1.95,-.12,1),
           (2,-6,.41,.68,1.94,1.18,.037,2),
           (-1,2,.64,.56,1.25,2.14,-.069,1)]
def cold_mix(name, tone, dull):
    f=Finish(mat(name,tone,.79))
    p=f.new('TexCoord').outputs['Object']
    # Pale grit rolled in when the bitumen was still tacky.
    coarse=f.noise(p,2.65,3.1,'Loose screenings')
    hard=f.noise(p,17.36,1.54,'Sharp gravel')
    bits=f.remap(f.sum(coarse,(.73,hard)),.765,1.15)
    fill=f.remap(hard,.24,.66,.65,1.07)
    tar=f.vec('SCALE',f.m.diffuse_color[:3],fill)
    colour=f.get('MixRGB',{0:bits,1:tar,2:shared._linear('#a79b84')})
    height=f.sum(hard,(.72,bits))
    normal=f.get('Bump',{'Height':height,'Distance':.00154,'Strength':.74})
    lobe=f.remap(hard,.27,.76,.855,.72)
    coat=f.set(f.bs,{'Base Color':colour,'Normal':normal,'Roughness':lobe})
    grit=f.get('BsdfDiffuse',{'Color':colour,'Normal':normal,'Roughness':.33})
    factor=f.sum(dull,(-.34,bits))
    shader=f.get('MixShader',{0:factor,1:coat,2:grit})
    f.t.links.new(shader,f.out.inputs[0])
    return f.place()

def infills(c):
    r=random.Random(637285)
    b=Batch('Limit of saw cuts',[cold_mix('Cold mix under dust','#797266',.63),
            cold_mix('Cold mix clean','#605950',.69),cold_mix('Cold mix rolled','#766e61',.60),
            mineral('Overband','#504740',.805,.64),
            mineral('Seal chippings','#978971',.787,.54)])
    for i,j,x,y,w,h,a,m in INFILLS:
        u,v=U(i+x),V(j+y)
        cs,sn=cos(a),sin(a)
        def at(s,t,z):
            return (u+cs*s-sn*t,v+sn*s+cs*t,z)
        # Drill-out at one corner and two misaligned edges.
        gap=r.uniform(.11,.31)
        corners=[(-w*.49,-h*.5),(w*(.49-gap),-h*.49),(w*.486,-h*.51),
                 (w*.496,h*.18),(w*.531,h*.264),(w*.51,h*.46),
                 (w*.417,h*.52),(-w*(.52-gap),h*.5),
                 (-w*.46,h*(.53-.8*gap)),(-w*.51,h*.21)]
        rows=[]
        for (p,q),(t,l) in zip(corners,corners[1:]+corners[:1]):
            length=hypot(t-p,l-q)
            n=math.ceil(length/.043)
            phase=r.uniform(0,2*pi)
            for k in range(n):
                b0=(k+(0 if not k else r.uniform(-.22,.22)))/n
                s0=p+(t-p)*b0
                t0=q+(l-q)*b0
                mag=1./hypot(s0,t0)
                nick=.021*sin(7.8*b0+phase)+r.uniform(-.028,.028)
                lip=.018+.025*(.5+.5*cos(14.23*b0+phase))+r.random()**3*.056
                row=[]
                for d,z in [(nick-lip*.47,.00013),(nick,.00028),
                            (nick+lip*.63,.00021),(nick+lip,.000037)]:
                    scale=1.+d*mag
                    row.append(b.vert(at(scale*s0,scale*t0,z)))
                rows.append(row)
                if r.random()<.128:
                    radius=r.uniform(.014,.043)
                    k0=1.+(nick+lip+r.uniform(.021,.118))*mag
                    px,py,_=at(k0*s0,k0*t0,0)
                    embedded_chip(b,r,px,py,a+r.uniform(-1.,1.),radius,radius*.71,
                                  r.uniform(.00031,.001),r.choice((m,3,4)),True)
        b.face(row[0] for row in rows)
        for left,right in zip(rows[-1:]+rows[:-1],rows):
            for k in range(3):
                mortar=3 if k==1 else m if k==0 else r.choice((4,m,m,3))
                b.face((left[k],left[k+1],right[k+1],right[k]),mortar)
        # Sealant feathered out over the remaining branches of the break.
        for side,side_y in [(1,.33),(-1,-.39)]:
            origin=at(w*.493*side,h*side_y,0.)
            path=centre_line(r,origin[:2],at(side*(w*.57+r.uniform(.28,.67)),
                                             h*side_y+r.uniform(-.88,.77),0.)[:2])
            clear=[]
            for p,q in path:
                if not (U(i)+.078<p<U(i+1)-.078 and V(j)+.078<q<V(j+1)-.078): break
                clear.append((p,q))
            scar(b,r,clear,.077 if side>0 else .046,.00033,3,m)
    b.finish(c)

# S1. Low creeping sand on the dry, level concrete just beyond the cut.
# Each fleck slips a different distance, then sticks in the surface tooth.
# Anchored in the left slab, upwind of the slot, clear of SPALL and LIFE.
SAND_ORIGIN=(-.536,-22.91,0.)
SAND_SEED=301973
def fines(c):
    r=random.Random(SAND_SEED)
    b=Batch('Creeping grains',[mat('Rolled laterite','#995939',.87),
            mat('Fine quartz','#c5ad86',.75),mat('Ochre dust','#9b7f5e',.88),
            mat('Siliceous fines','#736255',.82)])
    particles=[]
    wind=B.WIND_UV[1]/B.WIND_UV[0]
    # Wind leaves grains in small pockets. The grains at the outer
    # edge break loose first. Others lodge again after a few centimetres.
    gust=random.Random(SAND_SEED+97)
    for x0,y0,xs,ys,count in [(-.17,.077,.075,.079,69),(.032,-.015,.041,.049,172),
                              (.061,.331,.018,.081,81),(-.059,.816,.16,.099,53),
                              (.19,.58,.039,.15,54)]:
        for j in range(count):
            x=min(.23,r.gauss(x0,xs))
            y=max(-.187,r.gauss(y0,ys)+wind*x)
            rad=r.uniform(.00054,.00155)
            h=min(.00188,rad*r.uniform(.55,1.24))
            n=r.choice([4,5,6])
            first=len(b.points)
            m=r.choice((0,1,2,2,3))
            top=b.vert((x+rad*.17,y,h))
            for i in range(n):
                a=(i+r.uniform(-.21,.21))*2*pi/n
                b.vert((x+rad*cos(a)*1.28,y+rad*sin(a),-.000083))
            for i in range(n):
                b.face((first+1+i,first+1+(i+1)%n,top),m)
            if r.random()<.13: continue
            reach=min(.528-x,r.uniform(.165,.376)*(.98+.22*(.001-rad)/.001))
            f0=r.uniform(-6.,2.)-x*16.
            dt=r.uniform(15.7,25.3)
            side=r.uniform(-.095,.11)
            # Two gusts vary in strength down the trail. A short pause
            # between them is visible only before the pull to the flake.
            reach*=gust.uniform(.36,.84) if y>.16 else gust.uniform(.74,1.02)
            reach=min(.514-x,reach)
            pause=gust.uniform(.22,.61)
            split=gust.uniform(.35,.87)
            # Bound peak speed using the derivative of the two smoothsteps.
            # At this range, 20 mm is about 17 pixels on the negative.
            rate=1.5*(.58+.42*max(split/pause,(1.-split)/(.92-pause)))
            reach=min(reach,.020*dt/rate)
            particles.append((first,n+1,f0,dt,reach,side,pause,split))
    ob=b.finish(c)
    ob.location=B.at(*SAND_ORIGIN)
    ob.shape_key_add(name=PREFIX+'In the lee')
    keys=ob.data.shape_keys
    keys.name=PREFIX+'Ground drift'
    base=np.asarray(b.points,dtype=np.float32)
    samples=list(range(-10,37,2))
    for idx,t in enumerate(samples[1:],start=1):
        points=base.copy()
        for i,n,start,duration,run,side,pause,split in particles:
            p=min(1.,max(0.,(t-start)/duration))
            step=min(1.,p/pause)
            after=max(0.,(p-pause-.08)/(.92-pause))
            f=split*step*step*(3.-2.*step)+(1.-split)*after*after*(3.-2.*after)
            # A remnant of forward drift persists through the lull.
            f=.42*f+.58*p*p*(3.-2.*p)
            # The breeze steadily combs the loose particles towards 020.
            u=f*run
            v=u*(wind+side)+.0023*sin(f*6.28)*sin(i*.28)
            points[i:i+n,0]+=u
            points[i:i+n,1]+=v
        key=ob.shape_key_add(name=PREFIX+'Slip %02d'%idx,from_mix=False)
        key.data.foreach_set('co',points.ravel())
        for frame,value in [(t-2,0.),(t,1.),(t+2,0.)]:
            if idx==len(samples)-1 and frame>t: break
            key.value=value
            key.keyframe_insert(data_path='value',frame=frame)
    action=keys.animation_data.action
    action.name=PREFIX+'First breath'
    for curve in action.fcurves:
        for key in curve.keyframe_points: key.interpolation='LINEAR'
        curve.extrapolation='CONSTANT'
    for key in keys.key_blocks: key.value=0.

# Public entry --------------------------------------------------------------
def build():
    c=bpy.data.collections.new('APRON')
    bpy.context.scene.collection.children.link(c)
    support(c)
    paving=slabs(c)
    fretting(c,paving)
    del paving
    heat_cracks(c)
    bitumen_drops(c)
    mends(c)
    infills(c)
    paint(c)
    ghosts(c)
    gravel(c)
    fines(c)
