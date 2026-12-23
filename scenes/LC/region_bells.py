"""The height of the tower | flexible F-1 insulation and aft shielding.

All dimensions here are engine-local. Quilt and strakes keep the shared mesh,
with the same gores fitted tight around their retainers. All new parts travel
on the existing F-1 roots. No rig, light, driver or render-time Python.
"""
import math
from math import pi, tau, atan2, sin, cos, exp, sqrt, hypot
from random import Random
import numpy as np
import bpy
from mathutils import Vector
import base as b
import shared as s
import assets

SEED = 506110
ENGINES = (1, 2, 3, 4, 5)
GORES, ROWS, COLS = 16, 80, 128     # topology of shared.saturn Quilt
PITCH = tau / GORES
RIM_SECTORS = 16
STUD_ROWS = (128,160)               # manifold, exit
GUSSETS = 14                         # two omitted at the gimbals
BARREL_LUGS = (.11,1.35,1.96,2.83)
BUTT_STRAPS = 28
R = b.EXIT / 2.
# Clocking in gore pitches, signed CCW from the outboard face. Port sees -2.38
# on engine 2, socket sees -.31, tracker sees -2.66 on 1 and +1.35 on 4.
VISIBLE = {1:(0,1,2,3,4,5,6), 2:(-5,-4,-3,-2,-1,0,1,2,3),
           3:(-7,-6,-5,-4,-3), 4:(5,6,7,-8), 5:(2,3,4,5,6)}
FOLD_SEAMS = {1:(-2,3), 2:(-4,-2,0,2), 3:(-5,), 4:(1,), 5:(4,)}
PANELS = {1:(-3,2,4), 2:(-4,-2,-1,1), 3:(-6,-4), 4:(1,6), 5:(3,5)}
# Different rolls of aluminised facing. Each core is still a neutral silver.
FACE_TINT = ('A4A5A6','B5B4AE','A99F94','A3A6A0','ACAAA5')
BULGES = {1:((-2.45,.88),),2:((-.52,.47),(-2.69,1.21),(1.32,2.26)),
          3:(),4:((1.43,.87),),5:((3.6,1.13),)}
STAIN = {1:3,2:-1,3:-5,4:6,5:4}
OXIDIZED = {(1,3),(2,-2),(2,1),(4,6)}
TARNISH = {1:(-3,2,4),2:(-4,-2,0,2),3:(-5,),4:(1,3),5:(3,5)}
# Strake height, finished width and outside offset from the hard nozzle.
BANDS = ((.09,.059,.089),(.18,.049,.089),(1.46,.064,.089),(1.62,.177,.182),
         (1.91,.063,.093),(2.52,.127,.133),(3.18,.061,.094),(3.86,.057,.094))
USE_FOIL = True
# Engine, side, collar along the duct (upper=0, lower=1).
BAND_TAILS={(1,1,0),(1,-1,1),(2,-1,0),(2,-1,1),(2,1,0),(3,-1,1),(4,1,0),(5,1,1)}
GATHERS={(1,1),(1,-1),(2,-1),(2,1),(3,-1),(4,1),(5,1)}
CLAMP_ROWS=(12,24)
# Sweep from the original inlet via the shoulder into the receiver. Last row
# tucked inside blanket. Radii in metres before drawing in the two straps.
ELBOW=((0,1.060,5.31,.217),(0,1.026,3.74,.221),(0,.969,3.32,.264),
       (0,1.075,3.08,.273),(0,1.190,2.798,.253),(.008,1.304,2.56,.254),
       (.055,1.410,2.344,.263),(.187,1.520,2.137,.261),(.358,1.581,1.917,.26),
       (.48,1.56,1.767,.238),(.583,1.46,1.703,.209),(.644,1.251,1.698,.157))
DUCT_STEPS=(1,3,4,4,4,4,4,5,5,4,3)


# Each existing ring of keeper blocks is dressed to the slope of its band.
# These are the accessible closures. The rest bed into the insulated return.
CLOSURES={1:(-3,-2,1,2,3,5),2:(-3,-2,-1,0,1,2,3),3:(-6,-5,-3,-7),
          4:(0,1,2,6,7),5:(2,3,5,6)}
REPLACED={(2,-2,0),(2,1,1),(4,1,1)}
LAPS={1:(-4,-3,-2,2,3,5),2:(-5,-3,-2,-1,0,1,2,3),3:(-5,-3,-2,1),
      4:(-2,-1,0,1,2),5:(1,2,3,5,6)}
FLAPS={1:(-2.51,2.5,5.5),2:(-3.46,-1.56,.57,2.59),3:(-4.57,-6.55),
       4:(.45,2.43,6.51),5:(2.52,4.55)}
PATCHES={1:((2.7,1.13,.21,.17),),2:((-.36,.98,.19,.146),(-2.47,.55,.144,.205)),
         3:((-5.42,.72,.187,.122),),4:((1.6,.69,.195,.17),),5:()}
KEEPERS={1:(-3,2,3,5),2:(-3,-2,0,2),3:(-5,-3),4:(0,1,2),5:(2,3,5)}

WASHERS={(1,2),(2,-3),(2,0),(4,1)}
SPLICES={1:((2.18,5.81),(2.47,)),2:((-1.05,1.26,-2.61),(.41,-2.10)),
         3:((-6.43,-4.94),(-5.36,)),4:((.54,6.25),(6.56,)),5:((2.51,5.14),(3.24,))}
# Closures accessible from the service side of each engine. Tie the lower
# skirt between the beaten tabs and the foot of the lap. Other ties stitch
# the jacket at the receiver and the shoulder, clear of the two slip bands.
EYELETS={
    1:((1,2,3,5,6), (2,3,5), (0,1,3,6)),
    2:((-4,-2,0,1,3), (-3,-1,0,2), (-2,-1,0,1)),
    3:((-7,-6,-5,-3,-1), (-7,-6,-3), (-6,-5,-3,1)),
    4:((-1,1,2,5,7), (1,5,7), (0,1,3,7)),
    5:((0,2,3,5,6), (0,3,5), (0,2,3,5)),
}
# On the inboard side of the skirts some edge binding is under the return.
BURIED={1:(-8,-7,7),2:(),3:(3,4,5,6,7),4:(-7,-6,-5,6,7),5:(-5,-3,-1)}

def polar(a,r,z):
    return (r*cos(a),r*sin(a),z)

def pieces(p,kind):
    return sorted((ob for ob in p.children if ob.name.split('.')[:2]==['SV',kind]),
                  key=lambda ob:ob.name)

def dress(obj,mat):
    # Slots on shared cylinders and clips link per object, never mutate the
    # common saturn material or a mesh belonging to another department.
    slot=obj.material_slots[0]
    slot.link='OBJECT'
    slot.material=mat

class Batch:
    """One mesh per trade and engine. Sections in (station, radius) order."""
    def __init__(self):
        self.v=[]; self.f=[]; self.slots={}; self.idx=[]; self.sm=[]
    def face(self,indices,mat,smooth=False):
        self.f.append(indices)
        self.idx.append(self.slots.setdefault(mat,len(self.slots)))
        self.sm.append(smooth)
    def strip(self,rows,mat,loop=False,smooth=True,reverse=False):
        start=len(self.v)
        for j,row in enumerate(rows):
            w=len(row)
            self.v.extend(row)
            if j:
                m=mat[j-1] if isinstance(mat,(tuple,list)) else mat
                for k in range(w if loop else w-1):
                    a=start+k; d=start+(k+1)%w
                    q=(a,d,d+w,a+w)
                    self.face(q[::-1] if reverse else q,m,smooth)
                start+=w
    def turn(self,profile,mat,n=80,xy=(0,0),sector=None,smooth=True):
        a0,a1=sector or (0,tau)
        arc=[(cos(a0+(a1-a0)*j/n),sin(a0+(a1-a0)*j/n)) for j in range(n+bool(sector))]
        self.strip([[(xy[0]+r*x,xy[1]+r*y,z) for x,y in arc] for z,r in profile],
                   mat,not sector,smooth)
    def axle(self,center,axis,profile,mat,n=12,cap=False,smooth=True):
        Z=Vector(axis).normalized()
        X=Z.orthogonal().normalized();Y=Z.cross(X)
        rings=[cos(tau*i/n)*X+sin(tau*i/n)*Y for i in range(n)]
        start=len(self.v)
        self.strip([[(Vector(center)+Z*h)+u*r for u in rings] for h,r in profile],
                   mat,True,smooth=smooth)
        if cap:
            self.face(tuple(reversed(range(start,start+n))),mat[0] if isinstance(mat,list) else mat)
            self.face(tuple(range(len(self.v)-n,len(self.v))),mat[-1] if isinstance(mat,list) else mat)
    def strap(self,section,W,m):
        # Sweep a cross section from the near side to the far side.
        start=len(self.v); n=len(section)
        self.strip([section,[Vector(x)+Vector(W) for x in section]],m,True,False)
        self.face(tuple(reversed(range(start,start+n))),m)
        self.face(tuple(range(start+n,start+2*n)),m)
    def finish(self,k,label,p,bevel=0):
        if not self.f:return
        slots=list(self.slots)
        o=k.mesh(label,self.v,self.f,slots[0],p,bevel=bevel)
        for m in slots[1:]:o.data.materials.append(m)
        if bevel:o.modifiers[-1].segments=1
        o.data.polygons.foreach_set('material_index',self.idx)
        o.data.polygons.foreach_set('use_smooth',self.sm)
        return o


# Edge gathers, in the actual cut of the blanket, not in world coordinates.
# A corner produces fans of unequal tent folds. Each is a rolled ridge between
# two shallow valleys, dying to nothing in the field of the panel. One repeat
# wraps all sixteen gores. Different engines start at different pattern pieces.
FOLD_RES=(2560,1024)
FOLD_RELIEF=.049
def crease_pattern():
    w,h=FOLD_RES
    rng=Random(SEED+112)
    # Pixels per metre on a panel at the exit. Let the folds narrow as
    # the pattern tapers towards the throat.
    sx,sy=w/(b.EXIT*pi),h/4.24
    field=np.zeros((h,w),dtype='f')
    def fan(u,z,dx,dz,width,lift):
        # u in gores, other dimensions in metres
        x=u*w/GORES; y=z*sy
        x1=x+dx*sx; y1=y+dz*sy
        margin=3*width
        xlo=math.floor(min(x,x1)-margin*sx); xhi=math.ceil(max(x,x1)+margin*sx)
        ylo=max(0,math.floor(min(y,y1)-margin*sy)); yhi=min(h,math.ceil(max(y,y1)+margin*sy))
        X=(np.arange(xlo,xhi,dtype='f')[None,:]-x)/sx
        Y=(np.arange(ylo,yhi,dtype='f')[:,None]-y)/sy
        d2=dx*dx+dz*dz
        along=(dx*X+dz*Y)/d2
        across=(dx*Y-dz*X)/sqrt(d2)
        t=np.clip(along,0,1)
        bend=rng.uniform(-1.4,1.4)*np.sin(t*4.8)*t
        s=across/width-bend
        spread=rng.uniform(.33,1.17)
        r=s/(.42+.63*t+spread*t*(1-t))
        f=(gaussian(r)-.49*gaussian(r+1.33)-.35*gaussian(r-1.43))
        f*=lift*(np.maximum(0,np.sin(t*pi))**.82)*(1.35-t)
        field[ylo:yhi,np.arange(xlo,xhi)%w]+=f
    for q in range(GORES):
        for z0,z1 in ((.202,1.438),(1.51,1.91),(1.94,2.465),(2.58,3.167),(3.19,3.78)):
            depth=z1-z0
            for side in (-1,1):
                root=z0 if side==1 else z1
                for angle in (-1,1):
                    for ri in range(rng.choice([2,2,3,4])):
                        tip=rng.uniform(.05,min(.55,depth*.81))
                        fan(q+angle*rng.uniform(-.023,.061),root-side*.018,
                            angle*rng.uniform(.039,.295),side*tip,
                            rng.uniform(.012,.041),rng.uniform(.003,.016))
                    for ri in range(rng.randint(1,4)):
                        fan(q+angle*rng.uniform(.10,.46),root-side*.019,
                            angle*rng.uniform(-.07,.106),side*rng.uniform(.043,.194),
                            rng.uniform(.011,.026),rng.uniform(.002,.009))
            for ri in range(round(14*depth)):
                side=rng.choice([-1,1])
                fan(q,z0+rng.random()*depth,side*rng.uniform(.056,.23),rng.uniform(-.118,.118),
                    rng.uniform(.010,.03),rng.uniform(.001,.008))
    # Slack runs on the bias from one attachment towards the next. Use a
    # few long, branched draw lines to carry the tension into the skirt.
    # The leaves of each fold stiffen at the apex and flatten outwards.
    for q in range(GORES):
        for sign in (-1,1):
            bottom=sign>0
            z0=.215 if bottom else 1.425
            side=rng.choice((-1,1))
            u=q+.052*side
            dz=sign*rng.uniform(.38,.99)
            dx=side*rng.uniform(.22,.54)
            fan(u,z0,dx,dz,rng.uniform(.026,.055),rng.uniform(.006,.013))
            for _ in range(rng.randint(3,6)):
                t=rng.uniform(.025,.64)
                fan(u+t*dx*GORES/(pi*b.EXIT),z0+t*dz,
                    dx*rng.uniform(.08,.57),dz*rng.uniform(.13,.5),
                    rng.uniform(.009,.024),rng.uniform(.003,.008))
        # Short transverse gathers close to a stitched return.
        for z0 in (.25,1.34,2.015):
            for _ in range(rng.randint(3,8)):
                side=rng.choice((-1,1))
                fan(q+side*rng.uniform(.014,.10),z0+rng.uniform(-.07,.111),
                    side*rng.uniform(.04,.21),rng.uniform(-.091,.093),
                    rng.uniform(.008,.018),rng.uniform(.002,.006))
    # A small number of secondary creases propagate across a gore. Others
    # die at the stitch line. Overlap the ends and leave slack between fans.
    for q in range(GORES):
        for _ in range(rng.randint(7,14)):
            root=rng.choice((.215,1.42,1.948,2.44,2.621,3.158))
            side=1 if root in (.215,1.948,2.621) else -1
            u=q+rng.uniform(.09,.91)
            angle=rng.uniform(-.22,.22)
            length=rng.uniform(.095,.41)
            for kk in range(rng.randint(2,4)):
                fan(u+kk*.034,root+rng.uniform(-.02,.021),angle+rng.uniform(-.073,.07),
                    side*length*rng.uniform(.53,1.03),rng.uniform(.008,.021),rng.uniform(.002,.008))
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=np.clip(.5+field[:,:,None]/.047,.01,.99)
    im=bpy.data.images.new('BELLS_Bias gathers',width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

def burnished(k,name,low,high,temper=False):
    """Rolled strip with draw marks running around its circumference.

    The wide soft reflection moves with the camera. Narrow scores in the
    strip and fine creases across it break up the reflection in two axes.
    """
    m=k.mat(name,high,.82,.33)
    nt=m.node_tree
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    def node(kind,x,y):
        a=nt.nodes.new('ShaderNode'+kind);a.location=(x,y)
        return a
    tex=node('TexCoord',-1580,20)
    def layer(scale,y,detail):
        v=node('VectorMath',-1320,y);v.operation='MULTIPLY'
        v.inputs[1].default_value=scale;link(tex.outputs['Object'],v.inputs[0])
        n=node('TexNoise',-1080,y)
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.51
        link(v.outputs[0],n.inputs[0])
        return n.outputs[0]
    draw=layer((1.8,1.8,69.),395,2.1)
    dent=layer((14.,14.,2.75),-72,2.)
    scale=node('MapRange',-674,339)
    scale.interpolation_type='SMOOTHSTEP'
    for sock,value in enumerate((.20,.81,.243,.421),1):scale.inputs[sock].default_value=value
    link(draw,scale.inputs[0]);link(scale.outputs[0],p.inputs['Roughness'])
    color=node('MixRGB',-376,638)
    color.inputs[1].default_value=s._rgba(low)
    color.inputs[2].default_value=s._rgba(high)
    link(dent,color.inputs[0]);link(color.outputs[0],p.inputs['Base Color'])
    if temper:
        scale.location=(-850,339)
        color.location=(-830,640)
        stain=node('Attribute',-800,950)
        stain.attribute_name='BELLS_Temper'
        mul=node('MixRGB',-375,680)
        mul.blend_type='MULTIPLY'
        mul.inputs[0].default_value=1.
        link(color.outputs[0],mul.inputs[1])
        link(stain.outputs[0],mul.inputs[2])
        link(mul.outputs[0],p.inputs['Base Color'])
        scuff=node('Math',-350,347)
        scuff.operation='ADD'
        link(scale.outputs[0],scuff.inputs[0])
        link(stain.outputs['Alpha'],scuff.inputs[1])
        link(scuff.outputs[0],p.inputs['Roughness'])
    b1=node('Bump',-650,-144)
    b1.inputs['Strength'].default_value=.82;b1.inputs['Distance'].default_value=.009
    link(dent,b1.inputs['Height'])
    b2=node('Bump',-360,-127)
    b2.inputs['Strength'].default_value=.63;b2.inputs['Distance'].default_value=.0015
    link(draw,b2.inputs['Height']);link(b1.outputs[0],b2.inputs['Normal'])
    link(b2.outputs[0],p.inputs['Normal'])
    return m

def finishes(k):
    m={}
    for key,col,metal,rough,texture,bump in (
        ('Welt','726E62',.62,.46,16,.0012),
        ('Drawn','CAC6BA',.89,.275,11,.00047),
        ('Satin','A3A49F',.82,.34,8,.00074),
        ('Cuff','9B9990',.79,.34,8,.0022),
        ('Lock','7D776F',.79,.37,8,.0008),
        ('New','575754',.71,.39,10,.0004),
        ('Braid','696354',.58,.48,14,.0012),
        ('Binding wire','D2CDBB',.775,.265,32,.00049),
        ('Grommet','534D44',.75,.4,12,.00059),
        ('Seal','46423C',.39,.5,22,.0012),
        ('Slot','2B2724',.27,.63,24,.0008),
        ('Straw','8C7554',.75,.39,9,.0012),
        ('Heat','65584C',.68,.45,13,.0007),
        ('Temper','4B4039',.765,.42,11,.00124),
        ('Panel','938D81',.71,.42,5,.0011),
        ('Shield','7A7469',.69,.43,7,.0013),
    ):
        m[key]=k.mat(key,col,metal,rough,noise=texture,bump=bump)
    m['Drawn strip']=burnished(k,'Drawn strip','706557','C9C6B8')
    m['Oxide film']=burnished(k,'Oxide film','322923','817867')
    m['Burnt flange']=burnished(k,'Burnt flange','272424','514438')
    m['Rolled steel']=burnished(k,'Rolled steel','696055','C9C2AE',True)
    if USE_FOIL:
        height=bpy.data.images.load(assets.path('acg_foil002','disp'),check_existing=False)
        height.name='BELLS_Foil relief'
        height.colorspace_settings.name='Non-Color'
        height.pack()
    else:height=None
    m['Jacket']=cloth(k,'Aluminised fibre','ADAEAC',.82,.315,height,True)
    m['Duct']=cloth(k,'Manifold covers','B0ACA1',.784,.303,height)
    m['Repaired']=cloth(k,'Splice foil','C4C3B7',.913,.289,height,patch=True)
    return m

def cloth(k,name,tint,metal,rough,image,main=False,patch=False):
    mat=k.mat(name,tint,metal,rough)
    nt=mat.node_tree; link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind); n.location=(x,y)
        return n
    space=node('TexCoord',-2160,200).outputs['Object']
    # Keep the photographed relief tied to each piece, but cut from different
    # places in the roll. A field patch has fresher, smaller-scale crumpling.
    obj=node('ObjectInfo',-2160,-165)
    roll=node('VectorMath',-1920,0);roll.operation='SCALE'
    roll.inputs[0].default_value=(2.11,4.33,7.29)
    link(obj.outputs['Random'],roll.inputs['Scale'])
    origin=node('VectorMath',-1660,35);origin.operation='ADD'
    link(space,origin.inputs[0]);link(roll.outputs[0],origin.inputs[1])
    coord=origin.outputs[0]
    noise=node('TexNoise',-1270,480)
    link(coord,noise.inputs[0])
    for key,value in [('Scale',4.3),('Detail',2.6),('Roughness',.56)]:
        noise.inputs[key].default_value=value
    v=node('MapRange',-670,390)
    v.interpolation_type='SMOOTHSTEP'
    v.inputs[1].default_value=.24; v.inputs[2].default_value=.73
    v.inputs[3].default_value=rough-.062; v.inputs[4].default_value=rough+.074
    link(noise.outputs['Fac'],v.inputs[0]); link(v.outputs[0],p.inputs['Roughness'])
    if main:
        color=node('Attribute',-620,690); color.attribute_name='BELLS_Sizing'
        link(color.outputs['Color'],p.inputs['Base Color'])
        # The soft fibres show at the crimps where the aluminium has been
        # abraded. Leave the face between them free to reflect the dark pad.
        nap=node('Attribute',-615,157);nap.attribute_name='BELLS_Abrasion'
        mix=node('Math',-338,379);mix.operation='ADD'
        link(v.outputs[0],mix.inputs[0]);link(nap.outputs['Fac'],mix.inputs[1])
        link(mix.outputs[0],p.inputs['Roughness'])
    base=node('Bump',-590,-55)
    base.inputs['Strength'].default_value=.63; base.inputs['Distance'].default_value=.031
    link(noise.outputs['Fac'],base.inputs['Height'])
    normal=base.outputs[0]
    if image:
        scale=node('VectorMath',-1340,-310); scale.operation='MULTIPLY'
        scale.inputs[1].default_value=(1.57,1.57,1.14) if patch else (1.03,1.03,.74) if main else (1.16,1.16,1.03)
        link(coord,scale.inputs[0])
        tex=node('TexImage',-1090,-250);tex.image=image
        tex.projection='BOX';tex.projection_blend=.34
        link(scale.outputs[0],tex.inputs[0])
        b2=node('Bump',-290,-113)
        b2.inputs['Strength'].default_value=.76
        b2.inputs['Distance'].default_value=.017 if patch else .014 if main else .018
        if main:
            # Broad areas left taut, broken where the facing gathers on the backing.
            tension=node('TexNoise',-1340,-628)
            link(coord,tension.inputs[0])
            tension.inputs['Detail'].default_value=1.4
            tension.inputs['Scale'].default_value=1.63
            power=node('MapRange',-988,-588)
            power.interpolation_type='SMOOTHERSTEP'
            for index,x in enumerate((.26,.71,.30,.875),1):power.inputs[index].default_value=x
            link(tension.outputs[0],power.inputs[0])
            link(power.outputs[0],b2.inputs['Strength'])
        link(tex.outputs[0],b2.inputs['Height'])
        link(normal,b2.inputs['Normal'])
        normal=b2.outputs[0]
    if main:
        folds=node('TexImage',-590,-530)
        folds.image=crease_pattern();folds.interpolation='Cubic'
        uv=node('UVMap',-830,-530);uv.uv_map='BELLS_Cut'
        link(uv.outputs[0],folds.inputs['Vector'])
        ridge=node('Bump',-65,-260)
        ridge.inputs['Strength'].default_value=.83
        ridge.inputs['Distance'].default_value=FOLD_RELIEF
        link(folds.outputs[0],ridge.inputs['Height'])
        link(normal,ridge.inputs['Normal'])
        normal=ridge.outputs[0]
    link(normal,p.inputs['Normal'])
    return mat

def radius_mesh(obj,n):
    return np.array([(v.co.z, v.co.x) for v in list(obj.data.vertices)[::n]])

def roll(x,period):
    return (x+period/2)%period-period/2

def gaussian(x):return np.exp(-x*x)

def padding(z):
    # Extra pack at the exhaust manifold and under the upper hoop.
    return np.interp(z,[0,.18,.29,1.31,1.46,1.506,1.58,1.70,1.79,1.85,
                        1.91,2.04,2.29,2.48,2.58,2.72,3.01,3.32,3.56,3.90,4.2],
                       [.060,.06,.074,.072,.065,.13,.156,.154,.139,.105,
                        .062,.086,.082,.11,.105,.083,.079,.085,.11,.066,.07])

class Jacket:
    def __init__(self,i,p,k,m):
        self.id=i; self.p=p;self.k=k;self.m=m
        self.rng=Random(SEED+97*i)
        self.chamber=radius_mesh(pieces(p,'Chamber')[0],112)
        self.z=np.linspace(.065,4.173,ROWS)
        # Keep all sixteen joins while allowing the fitted pieces to differ
        # in width. End hems register at the flange. A repaired gore can
        # draw its neighbours sideways above the end hem.
        tailor=Random(SEED+1203*i)
        self.shift=np.array([tailor.uniform(-.185,.185) for _ in range(GORES)])
        self.shift[::3]*=.29
        assert abs(self.chamber[0,1]-R)<.0001
    def angle(self,q,z):
        a=math.floor(q)
        u=q-a
        g=self.shift[a%GORES]*(1-u)+self.shift[(a+1)%GORES]*u
        # Ends of the long seam land inside the rigid fittings.
        return (q+g*min(1.,max(0.,(z-.16)*2.7)))*PITCH
    def drift(self,h,t):
        # Flexible outer ties, where the backing slips between attachments.
        # The steel thrust bands, upper hoops and exit stay on their datums.
        if h==1.91 or h==3.18:
            phase=t+.84*self.id+.6*h
            return (.050 if h==1.91 else .034)*np.sin(phase)+.009*np.sin(4*t-1.11*self.id)
        return 0.
    def r(self,z):
        return np.interp(z,self.chamber[:,0],self.chamber[:,1])
    def at(self,q,z,lift=0):
        """Surface point by gore index (fractional) and height, with offset."""
        z0=max(0,min(ROWS-2,int((z-self.z[0])/.052)))
        u=math.floor(q*8); v=q*8-u
        h=(z-self.z[z0])/.052
        def mix(t):return self.rad[t,u%COLS]*(1-v)+self.rad[t,(u+1)%COLS]*v
        return polar(self.angle(q,z),mix(z0)*(1-h)+mix(z0+1)*h+lift,z)
    def quilt(self):
        i=self.id; rng=self.rng
        q,z=np.meshgrid(np.arange(COLS)/8,self.z)
        d=roll(q,1)
        shift=np.interp(q,np.arange(GORES+1),np.r_[self.shift,self.shift[0]])
        ang=(q+shift*np.clip((z-.16)*2.7,0,1))*PITCH
        grip=np.minimum.reduce([np.abs(z-h-self.drift(h,ang))-w*.5 for h,w,r in BANDS])
        free=np.clip((grip+.03)/.105,0,1)
        broad=np.clip((grip+.01)/.32,0,1)
        seam=gaussian(d/.132)
        w=.023*(1-seam)*broad-.009*seam
        # Bias-cut creases close to the laps, fading into smooth strained cloth.
        w+=.004*np.sin(8.6*q+z*3+i)*np.cos(3.7*q-6*z)
        for j in range(GORES):
            x=roll(q-j,GORES)
            for lo,hi in ((.20,1.425),(1.95,2.44),(2.64,3.14),(3.22,3.81)):
                for a in (lo,hi):
                    slope=rng.uniform(-.61,.61)
                    u=(z-a)/(hi-lo)
                    length=rng.uniform(.23,.79)
                    amount=rng.uniform(.005,.024)
                    dist=(x-slope*u-.075*sin(a+i+j))/rng.uniform(.065,.18)
                    w+=amount*(gaussian(dist)-.85*gaussian(dist-1.23))*gaussian(u/length)
        for j in FOLD_SEAMS[i]:
            x=roll(q-j,GORES)
            w+=.015*gaussian((x-.15)/.132)*np.sin(25*z+1.9*j)*gaussian((z-.93)/.63)
        for j,h in BULGES[i]:
            w+=.046*gaussian(roll(q-j,GORES)/.27)*gaussian((z-h)/.155)
        rad=self.r(z)+padding(z)+w*(.33+1.05*free)
        for h,width,a in BANDS:
            t=np.clip((np.abs(z-h-self.drift(h,ang))-width*.5+.01)/.055,0,1)
            rad=np.minimum(rad,self.r(z)+a-.014+t*.129)
        self.rad=rad
        xyz=np.stack((rad*np.cos(ang),rad*np.sin(ang),z),axis=2)
        ob=pieces(self.p,'Quilt')[0]
        mesh=ob.data
        mesh.vertices.foreach_set('co',xyz.astype('f').ravel())
        # Press marks and just a trace of oil, below a keeper rather than
        # over the whole garment. The colour boundary belongs to the gore.
        lum=(1-.40*seam-.38*(1-free))*(1-.18*gaussian((z-.20)/.30))
        # A narrow contact shadow on the tucked side of each lap. Small
        # changes in tension stain the fold in runs, leaving gaps between.
        tuck=gaussian((d+.096)/.091)
        lum*=1-tuck*(.18+.12*np.sin(8*z+2.1*q+i))
        run=roll(q-STAIN[i]-.12-.033*np.cos(16*z+i),GORES)
        oil=gaussian(run/.165)*gaussian((z-1.408)/.37)
        oil+=.43*gaussian((run-.14)/.079)*gaussian((z-1.32)/.41)
        lum*=1-.68*oil
        # Hot exhaust under the first-stage base recirculates most on the
        # inner faces. A little soot collects in the crease above the hem.
        inner=.5-.5*np.cos(q*PITCH) if i!=5 else .88
        hem=gaussian((z-.23-.02*np.cos(q*5.1+i))/.106)
        temper=gaussian((z-1.462)/.142)
        # Sparse fan-shaped streaks above the hem. The return flow catches
        # at the exposed clips and is drawn up over the next few decimetres.
        dirt=Random(SEED+1401*i)
        fume=np.zeros_like(q)
        for seam_no in dirt.sample(list(range(GORES)),11):
            up=(z-.135)/dirt.uniform(.22,.61)
            root=seam_no+dirt.uniform(-.285,.29)
            axis=root+up*dirt.uniform(-.31,.31)+.026*np.sin(z*18+root)
            spread=dirt.uniform(.078,.189)+up*.11
            fume+=dirt.uniform(.38,.87)*gaussian(roll(q-axis,GORES)/spread)*gaussian(up)
        fume=np.clip(fume,0,1)
        # Thin discoloured faces, first against the studs and then the
        # upward eddies at the hem. Keep some clean exposed silver here.
        wash=.17*gaussian((z-.24)/.44)*(.58+.42*np.cos(5*ang+.9*i))
        lum*=(1-.31*inner)*(1-.45*hem-.29*temper)*(1-.84*fume)*(1-wash)
        rgb=np.array(s._rgba(FACE_TINT[i-1]))*lum[:,:,None]
        rgb[:,:,1]*=1-.14*fume-.14*oil
        rgb[:,:,2]*=1-.24*hem-.15*temper-.26*oil-.30*fume
        rgb[:,:,3]=1
        shade=np.ones(COLS)
        for j in range(GORES):
            shade[j*8:j*8+8]=dirt.uniform(.914,1.067)
        for order,j in enumerate(PANELS[i]):
            shade[(np.arange(COLS)//8)==(j%GORES)]=(.71,1.205,.643,1.115)[order]
            rng.random()
        c=mesh.color_attributes.new(name='BELLS_Sizing', type='FLOAT_COLOR',domain='CORNER')
        loops=np.empty(len(mesh.loops),dtype='i')
        mesh.loops.foreach_get('vertex_index',loops)
        colors=rgb.reshape((-1,4))[loops]
        panel=np.repeat(np.tile(shade,ROWS-1),4)
        # Upper skirts cut from a different part of the roll. Splices
        # hide beneath the broad bands and never continue as painted stripes.
        zones=np.repeat(np.repeat(self.z[:-1],COLS),4)
        panel=np.where(zones<1.57,panel,np.where(zones<2.5,
                       np.roll(panel,8*4*5),np.roll(panel,8*4*7)))
        colors[:,:3]*=panel[:,None]
        c.data.foreach_set('color',colors.astype('f').ravel())
        nap=.056*seam+.082*(1-free)+.12*oil+.025*hem+.107*fume
        lay=mesh.attributes.new(name='BELLS_Abrasion',type='FLOAT',domain='CORNER')
        lay.data.foreach_set('value',(nap.ravel()[loops]+.085*(1-panel)).astype('f'))
        cut=mesh.uv_layers.new(name='BELLS_Cut',do_init=False)
        uv=np.column_stack((q.ravel()[loops]/GORES,z.ravel()[loops]/4.24))
        uv[3::4,0]=uv[::4,0]
        uv[1::4,0]=uv[2::4,0]=uv[::4,0]+1/COLS
        uv[:,0]+=((i*3+7)%GORES)/GORES
        cut.data.foreach_set('uv',uv.astype('f').ravel())
        mesh.update()
        dress(ob,self.m['Jacket'])
        skirt_pressure(ob,self,xyz,ang,q,z)
    def welts(self):
        for o in pieces(self.p,'Welt'):
            sp=o.data.splines[0]
            v=sp.points[0].co
            j=round(atan2(v.y,v.x)/PITCH)
            if self.id==2 and j in VISIBLE[2]:
                samples=sorted(set([0,1,2,ROWS-3,*range(4,ROWS-4,3),*range(25,38),*range(45,51)]))
            elif j in VISIBLE[self.id]:
                samples=[0,1,3,6,10,14,19,23,25,26,27,28,29,31,33,34,35,36,40,44,46,48,49,51,54,57,60,63,65,67,69,72,77]
                o.data.bevel_resolution=0
            else:
                samples=[0,1,3,9,15,22,25,26,28,29,32,34,36,41,46,48,50,57,62,69,77]
                o.data.bevel_resolution=0
            sp.points.add(len(samples)-len(sp.points))
            o.data.bevel_depth=.010
            for t,pt in zip(samples,sp.points):
                z=self.z[t]
                offset=seam_offset(self,j,z)
                pt.co=(*self.at(j+offset,z,.007),1.)
                pt.radius=self.rng.uniform(.83,1.16)
            dress(o,self.m['Heat' if (self.id,j) in OXIDIZED else 'Welt'])
    def strakes(self):
        for o in pieces(self.p,'Strake'):
            z0=o.data.vertices[0].co.z
            if abs(o.data.vertices[0].co.x-self.r(z0))<.017 or o.data.vertices[0].co.x<self.r(z0):continue
            h,w,dr=min(BANDS,key=lambda row:abs(row[0]-z0-.0325))
            n=len(o.data.vertices)//4
            t,y=np.meshgrid(np.arange(n)*tau/n,[-1,-.81,.81,1])
            z=h+y*w/2+self.drift(h,t)
            wide=w>.09
            warp=(.0035 if wide else .0009)*np.cos(t*19+3.4*self.id)*np.cos(7*t+y*.84)
            z=z+warp
            r=self.r(z)+dr-((np.abs(y)==1)*(.026 if wide else .014))+warp*.73
            co=np.stack((r*np.cos(t),r*np.sin(t),z),axis=2).astype('f')
            o.data.vertices.foreach_set('co',co.ravel())
            o.data.update()
            dress(o,self.m['Drawn strip' if wide else 'Satin'])
            if h==.09 or h==.18 or h==1.46:
                # Annealed sections on either side of an expansion cut.
                # Keep the bright top roll, the shadow just below it and a
                # short return of exposed clean alloy at irregular intervals.
                dress(o,self.m['Rolled steel'])
                dose=np.zeros_like(t)
                for q in TARNISH[self.id]:
                    u=roll(t/PITCH-q-.43-.045*y,GORES)
                    dose+=.65*gaussian(u/.56)+.25*gaussian((u+.27)/.21)
                tone=.65+.14*np.cos(7*t+self.id+h)+.20*np.sin(t*13+.45*y+4*h)
                factor=.57 if h==.09 else .81 if h==1.46 else .94
                value=(factor*(1-.81*dose)*tone)*np.array([.44,.95,1.06,1.28])[:,None]
                patina=np.stack((value,value*(1-.10*dose),value*(1-.26*dose),
                                 .029+.096*dose),axis=2)
                c=o.data.color_attributes.new(name='BELLS_Temper',type='FLOAT_COLOR',domain='POINT')
                c.data.foreach_set('color',patina.astype('f').ravel())

    def selvedge(self):
        # Narrow raised returns, supported on the flat just inside the roll.
        # Bury each one at the ends of the saddle joint.
        m=self.m
        batch=Batch()
        for h,w,dr in BANDS:
            if w<.1:continue
            n=112
            for sign in (-1,1):
                rows=[]
                for pos,d in ((.642,-.005),(.683,.004),(.757,.006),(.821,-.002)):
                    row=[]
                    y=sign*pos
                    for it in range(n):
                        t=tau*it/n
                        warp=.0035*cos(t*19+3.4*self.id)*cos(7*t+y*.84)
                        z=h+y*w/2+warp
                        row.append(polar(t,self.r(z)+dr+d+warp*.73,z))
                    rows.append(row)
                batch.strip(rows,[m['Heat'],m['Satin'],m['Lock']],loop=True,reverse=sign<0)
        batch.finish(self.k,'Rolled straps %d'%self.id,self.p)

def ring_seal(j):
    m=j.m; batch=Batch()
    # The hard exit, carbon lining and zero datum are all shared. This return
    # covers the open edge from the steel channel up to the blanket hem.
    dress(pieces(j.p,'Channel')[0],m['Lock'])
    batch.turn([(.012,R+.001),(.018,R+.012),(.022,R+.017),(.053,R+.058),
                (.073,R+.069),(.091,R+.068)],
               [m['Lock'],m['Drawn'],m['Heat'],m['Seal'],m['Braid']],128)
    for q in range(-RIM_SECTORS//2,RIM_SECTORS//2):
        a=q*PITCH
        edge=.0025
        worn=q in TARNISH[j.id]
        batch.turn([(.022,R+.014),(.029,R+.034),(.048,R+.071),(.054,R+.074),
                    (.071,R+.073),(.074,R+.064)],
                   [m['Temper'],m['Burnt flange'],m['Oxide film' if worn else 'Drawn strip'],
                    m['Temper' if worn else 'Cuff'],m['Seal']],10,
                   sector=(a+edge,a+PITCH-edge))
    batch.finish(j.k,'Rolled hem %d'%j.id,j.p)

def stud_finish(j):
    """Dressed in place, flats individually clocked about the shank.
    Keep the original pitch, bore size and both axial planes. Most of a
    run is one finish, with occasional fresh or tempered hardware."""
    rng=Random(SEED+1391*j.id)
    for ob in pieces(j.p,'Studs'):
        mesh=ob.data
        count=len(mesh.vertices)//12
        assert count in STUD_ROWS and len(mesh.polygons)==7*count and mesh.users==1
        raw=np.empty((count,12,3),dtype='f')
        mesh.vertices.foreach_get('co',raw.ravel())
        centres=raw.mean(axis=1)
        normal=centres.copy()
        normal[:,2]=0.
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        tangent=np.column_stack((-normal[:,1],normal[:,0],normal[:,2]))
        shift=raw-centres[:,None,:]
        u=(shift*tangent[:,None,:]).sum(axis=-1)
        v=shift[:,:,2]
        angle=np.array([rng.uniform(-pi/6,pi/6) for _ in range(count)])[:,None]
        raw+=((u*np.cos(angle)-v*np.sin(angle)-u)[:,:,None]*tangent[:,None,:])
        raw[:,:,2]+=u*np.sin(angle)+v*(np.cos(angle)-1.)
        mesh.vertices.foreach_set('co',raw.ravel())
        dress(ob,j.m['Lock'])
        for key in ('Heat','Satin','Straw','New'):mesh.materials.append(j.m[key])
        finish=[]
        for k in range(count):
            q=((k*GORES//count+8)%GORES)-8
            if rng.random()<.14:
                finish.append(rng.choice((1,2,4)))
            elif q in TARNISH[j.id] and rng.random()<.72:
                finish.append(rng.choice((1,3)))
            else:finish.append(0)
        mesh.polygons.foreach_set('material_index',np.repeat(finish,7).astype('i'))
        mesh.update()

def split_pins(j):
    """Short dark interruptions along the bright folded lower edge, FMT 11."""
    m=j.m
    bead=Batch(); straps=Batch()
    rng=Random(SEED+284*j.id)
    for i in range(RIM_SECTORS):
        a=i*tau/RIM_SECTORS
        x,y=Vector((cos(a),sin(a),0)),Vector((-sin(a),cos(a),0))
        # Crimped U tabs bridge adjacent segments. None projects below the
        # annulus or touches the dark turbine stream at/below local z=0.
        w=rng.uniform(.018,.024)
        metal=m['Heat' if i%3 else 'Lock']
        sec=[x*(R+r)-y*w+Vector((0,0,z)) for z,r in
             ((.013,.015),(.017,.031),(.037,.072),(.054,.079),(.065,.076),
              (.065,.07),(.052,.070),(.043,.064),(.025,.026),(.019,.006))]
        straps.strap(sec,y*2*w,metal)
        bead.axle(polar(a,R+.055,.038),.484*x+Vector((0.,0.,-.875)),
                  [(-.006,.011),(.011,.011),(.014,.008)],m['New'],6,True,False)
    straps.finish(j.k,'Crimp plates %d'%j.id,j.p)
    bead.finish(j.k,'Edge pins %d'%j.id,j.p)

def tie_ends(j):
    """Thread a short steel tongue into a crimped keeper on each soft
    hoop. Follow the angle of the tie so the edges bed in the insulation."""
    m=j.m
    rng=Random(SEED+2673*j.id)
    ends=Batch()
    for level,group in enumerate(SPLICES[j.id]):
        h,w,dr=BANDS[6 if level else 4]
        radius=j.r(h)+dr
        for q in group:
            a=j.angle(q,h)
            def land(u,v,relief):
                t=a+u/radius
                z=h+j.drift(h,t)+v
                return Vector(polar(t,j.r(z)+dr+relief,z))
            axis=(land(0,-.013,.03)-land(0,.013,-.03)).normalized()
            # Two thicknesses appear at the return. The last part of the
            # overlap has a narrow flash of polished metal from the pliers.
            lead=rng.uniform(.086,.142)
            width=rng.uniform(.016,.021)
            bias=rng.uniform(-.005,.005)
            rows=[]
            for f in (-1.,-.77,.68,1.):
                rows.append([land(u*lead,f*width+u*bias,dr0-(.003 if abs(f)==1. else 0.))
                             for u,dr0 in ((-.58,-.007),(-.52,.009),(-.24,.016),
                                           (.22,.018),(.68,.010),(.95,.021),
                                           (1.0,.013),(.91,-.004))])
            ends.strip(rows,[m['Heat'],m['Drawn strip'],m['Temper']])
            # Pressed keeper, turned in on both sides. A punched rivet
            # either side of the tongue, one head fresher than the other.
            u=rng.uniform(.022,.032)
            sides=((-1.22,-.011),(-1.18,.013),(-.92,.024),(.92,.024),
                   (1.18,.014),(1.22,-.011))
            ends.strip([[land(du,v*w*.55,g) for du in (-u,-u*.8,u*.74,u)]
                        for v,g in sides],[m['Seal'],m['Drawn'],m['Lock'],m['Satin'],m['Heat']])
            for du,v,g in ((0.,.006,.021),(.68*lead,bias,.009)):
                ends.axle(land(du,v,g),axis,[(-.008,.015),(.011,.015),(.014,.01)],
                          [m['Heat'],m['Binding wire' if du else 'Satin']],6,True,False)
    ends.finish(j.k,'Tie returns %d'%j.id,j.p)

def clips(j):
    m=j.m; catches=Batch(); foot=Batch()
    for o in pieces(j.p,'Clip'):
        v=o.location
        q=round(atan2(v.y,v.x)/PITCH)
        top=int(v.z>2)
        h,width,d=BANDS[5 if top else 3]
        slope=atan2(j.r(h+.04)-j.r(h-.04),.08)
        face=q in CLOSURES[j.id]
        z=h+j.rng.uniform(-.005,.005)
        a=j.angle(q,z)+j.rng.uniform(-.007,.007)
        r=j.r(z)+d+(-.003 if face else -.023)
        o.location=polar(a,r,z)
        o.rotation_euler=(j.rng.uniform(-.041,.041),slope,a)
        o.scale=(.62,j.rng.uniform(.87,1.04),width/.108*.915)
        if face:j.k._bevel(o,.005).modifiers[-1].segments=1
        replacement=(j.id,q,top) in REPLACED
        dress(o,m['New' if replacement else 'Lock' if face else 'Cuff'])
        if not face:continue
        # Two-stage spring latch over a buried keeper. Lip ends have a return
        # and the back of the release has an open space under it.
        A=o.rotation_euler.to_matrix()
        def pt(x,y,z):return o.location+A@Vector((x,y,z*width))
        Y=A.col[1];X=A.col[0]
        metal=m['New'] if replacement else m['Satin']
        catches.axle(pt(.024,0,.266),Y,[(-.049,.009),(-.044,.014),(.044,.014),(.049,.009)],
                     [m['Drawn'],m['Heat'],m['Drawn']],10,True)
        latch=[(.017,.245),(.028,.276),(.045,.193),(.047,.08),(.039,-.267),
               (.046,-.323),(.036,-.347),(.027,-.27),(.032,.055),(.029,.137)]
        foot.strap([pt(x,-.029,h) for x,h in latch],Y*.058,metal)
        for sign in (-1,1):
            y=sign*.034
            foot.strap([pt(x,y-.006,z0) for x,z0 in
                        ((.011,.42),(.023,.387),(.032,.30),(.029,.167),(.015,.11),(.009,.10))],
                       Y*.012,m['Satin'])
        catches.axle(pt(.015,0,-.359),X,[(0,.012),(.007,.012),(.01,.009)],m['Drawn'],10,True)
        catches.axle(pt(.043,0,-.066),X,[(-.005,.009),(.002,.009)],m['Seal'],8,True)
    catches.finish(j.k,'Hinges %d'%j.id,j.p)
    foot.finish(j.k,'Spring clips %d'%j.id,j.p,bevel=.0017 if j.id==2 else 0)

def seams(j):
    cloth=Batch();m=j.m
    movement=[]
    rng=Random(SEED+347*j.id)
    for q in range(-8,8):
        if q in BURIED[j.id]:continue
        rows=[]
        # Roll the left return down, let the overlaid edge lift to meet the
        # welt and allow seam tension to pull it off the ruler.
        for t,z in enumerate(j.z):
            if z>3.79: break
            if q not in VISIBLE[j.id] and t%4 and t not in (1,25,27,29,35,47,71):continue
            qr=q+seam_offset(j,q,z)
            pinch=.002*sin(19*z+q)
            w=.5/(PITCH*max(.96,j.r(z)))
            if q in VISIBLE[j.id]:
                profile=((-.091,-.004),(-.073,.007),(-.028,.009),
                         (.003,.008),(.061,.004),(.082,-.006))
                names=('Braid','Duct','Welt','Cuff','Heat')
            else:
                profile=((-.091,-.004),(-.069,.009),(.052,.007),(.082,-.006))
                names=('Braid','Cuff','Heat')
            rows.append([j.at(qr+du*w,z,off+pinch) for du,off in profile])
        cloth.strip(list(zip(*rows)),[m[key] for key in names],reverse=True)
    for q in LAPS[j.id]:
        rows=[]; h=j.rng.uniform(1.18,1.295)
        shear=j.rng.uniform(-.032,.032)
        # The loose fold underneath the band carries a small curled tab.
        # Ends of hand-finished ties have differing wire tension.
        lift=rng.uniform(.009,.024)
        swivel=rng.choice((-1,1))
        reach=rng.uniform(.86,1.22)
        delta=[]
        for z,r,gain in ((h+.012,.018,.85),(h,.020,1.),(h+.007,.029,1.),(h+.042,.024,.74),
                         (h+.089,.021,.31),(1.396,.02,0.),(1.448,.003,0.)):
            row=[]
            for u in (-.094,-.071,0,.071,.094):
                curl=gain*(.83+swivel*3.85*u)
                ds=r+lift*curl+(.005 if u==0 else -.007)+.003*sin(u*36+h*31)
                row.append(j.at(q+u*reach+shear*(1.45-z)*5,z+shear*u+.004*curl,ds))
                delta.append((lift*.79+.006)*curl)
            rows.append(row)
        movement.append((len(cloth.v),j.angle(q,h),delta))
        cloth.strip(rows,[m['Heat'],m['Cuff'],m['Satin'],m['Duct'],m['Duct'],m['Welt']])
    obj=cloth.finish(j.k,'Lap edges %d'%j.id,j.p)
    pressure(obj,j.id,movement,lap=True)

def seam_offset(j,q,z):
    return (.013*sin(6.04*z+q*3.2+j.id)+.008*sin(19.6*z-q)+
            (.013*sin(24.9*z+j.id) if q in FOLD_SEAMS[j.id] else 0))

def lacing(j):
    """Lockwire bridges through two punched returns. Each follows the
    local tangent through a shallow arch, crimping into the second eye."""
    m=j.m
    rng=Random(SEED+10231*j.id)
    eyes=Batch()
    ties=Batch()
    for zone,joins in enumerate(EYELETS[j.id]):
        for q in joins:
            if zone==0:
                n=rng.randint(5,8)
                start=rng.uniform(.36,.46)
                step=min(rng.uniform(.103,.141),(1.118-start)/(n-1))
            elif zone==1:
                n=3
                start=rng.uniform(2.086,2.14)
                step=rng.uniform(.098,.123)
            else:
                n=3
                start=rng.uniform(2.675,2.741)
                step=rng.uniform(.115,.148)
            tension=rng.uniform(.038,.055)
            slope=rng.uniform(-.045,.034)
            for h in range(n):
                z=start+h*step+rng.uniform(-.014,.014)
                width=tension+rng.uniform(-.006,.006)
                dz=slope+rng.uniform(-.021,.022)
                pts=[]
                for side in (-1,1):
                    height=z+side*dz*.5
                    u=q+seam_offset(j,q,height)+side*width/((.068+j.r(height))*PITCH)
                    t=j.angle(u,height)
                    pos=Vector(j.at(u,height,.003))
                    radial=Vector((cos(t),sin(t),0))
                    axis=(radial+Vector((0,0,.21 if zone==0 else .52))).normalized()
                    r=rng.uniform(.0124,.0162)
                    # Blackened annulus and a crushed eye on the outward face.
                    if j.id==2 or q in VISIBLE[j.id]:
                        eyes.axle(pos,axis,[(-.012,r*1.25),(.006,r),(.009,.0061)],
                                  [m['Grommet'],m['Satin' if rng.random()<.84 else 'Heat']],6)
                    else:
                        eyes.axle(pos,axis,[(-.008,r),(.008,r*.72)],m['Grommet'],5,True)
                    pts.append(pos+axis*.006)
                # The centre sits just over the doubled welting. Vary wire
                # temper at a few replacements and leave the cut end down.
                c=Vector(j.at(q+seam_offset(j,q,z),z,rng.uniform(.025,.036)))
                a,bp=pts
                via=a.lerp(bp,.5)
                lift=c-via
                w=rng.uniform(.0035,.0055)
                rows=[]
                for f in (0.,.18,.55,.84,1.):
                    centre=a.lerp(bp,f)+lift*(4*f*(1-f))**.58
                    slope3=(bp-a+lift*3.65*(1-2*f)).normalized()
                    X=slope3.cross(radial).normalized()
                    Y=slope3.cross(X)
                    rows.append((centre+w*X,centre+w*Y,centre-w*X,centre-w*Y))
                key='Binding wire' if rng.random()>.17 else 'Lock'
                ties.strip(rows,m[key],loop=True)
    eyes.finish(j.k,'Crimped eyes %d'%j.id,j.p)
    ties.finish(j.k,'Safety wire %d'%j.id,j.p)

# Real-time pressure on the light foil. Sample the same gusts in seconds
# at every capture rate, including the shutter handles on either side.
def buffet(key,seed):
    rng=Random(seed)
    rate=rng.uniform(21.,28.)
    high=[rng.uniform(-1,1) for _ in range(468)]
    low=[rng.uniform(-1,1) for _ in range(145)]
    def sample(values,t):
        i=int(t)
        return values[i]+(t-i)*(values[i+1]-values[i])
    key.slider_min=-1.
    for k in range(2*b.N+3):
        f=k*.5
        t=b.time_at(f)
        phase=t*rate+5.
        value=.68*sample(high,phase)-.23*sample(high,phase-.96)+.32*sample(low,t*6.3)
        key.value=max(-1.,min(1.,1.18*value))
        key.keyframe_insert('value',frame=f)

def skirt_pressure(obj,j,base,ang,q,z):
    # Only the padded field between the turned seams can belly out. Pin the
    # lap, the eyelets, both retaining hoops, the repair foil and the hard
    # exit. Reflections jump on the bias as the leading crease straightens.
    rng=Random(SEED+301*j.id)
    obj.shape_key_add(name='BELLS_Taut',from_mix=False)
    k=obj.data.shape_keys
    k.name='BELLS_Skirt %d'%j.id
    mask=np.clip((abs(roll(q,1))-.18)/.21,0.,1.)
    mask*=np.clip((z-.23)/.11,0.,1.)*np.clip((.82-z)/.17,0.,1.)
    for pos,h,w,height in PATCHES[j.id]:
        u=np.abs(roll(q-pos,GORES))-.14-w*.9
        v=np.abs(z-h)-height*.54-.055
        mask*=np.clip(np.maximum(u,v)/.14,0,1)
    for mode in range(3):
        field=np.zeros_like(q)
        for u in range(GORES):
            x=roll(q-u-.5,GORES)
            dz=z-rng.uniform(.29,.62)+x*rng.uniform(-.44,.44)
            width=rng.uniform(.066,.171)
            fold=gaussian(dz/width)-.46*gaussian((dz-.136)/width)
            amp=rng.uniform(.008,.015)*rng.choice((-1,1))
            field+=amp*gaussian(x/rng.uniform(.23,.46))*fold
        delta=mask*field
        shape=obj.shape_key_add(name='BELLS_Reseat %d.%d'%(j.id,mode+1),from_mix=False)
        pts=base+np.stack((delta*np.cos(ang),delta*np.sin(ang),delta*.22),axis=2)
        shape.data.foreach_set('co',pts.astype('f').ravel())
        buffet(shape,SEED+554*j.id+23*mode)
    k.animation_data.action.name=k.name

def pressure(obj,engine,weights,lap=False):
    obj.shape_key_add(name='BELLS_Closed',from_mix=False)
    key=obj.data.shape_keys
    key.name='BELLS_%s %d'%('Tab' if lap else 'Vent',engine)
    for slot,(first,angle,delta) in enumerate(weights):
        seed=SEED+743*engine+431*slot+(15714 if lap else 0)
        name='%s.%d'%(key.name,slot+1)
        flap=obj.shape_key_add(name=name,from_mix=False)
        for i,amount in enumerate(delta,first):
            flap.data[i].co+=Vector((cos(angle),sin(angle),.50 if lap else .44))*amount
        buffet(flap,seed)
    key.animation_data.action.name=key.name

def flapwork(j):
    m=j.m; batch=Batch(); fold=Batch()
    weights=[]
    rng=Random(SEED+172*j.id)
    for q in FLAPS[j.id]:
        z0=j.rng.uniform(2.005,2.068)+j.drift(1.91,j.angle(q,2.))
        tilt=j.rng.uniform(-.054,.054)
        scale=.98+.12*sin(7*q+j.id)
        tuck=rng.uniform(-.012,.013)
        arch=rng.uniform(.92,1.21)
        def ap(u,z,d):
            return j.at(q+u*scale+.10*tilt,z0+z+u*tilt+tuck*u*u*28,d)
        # The face below the opening is dark. Perimeter turns back into
        # the jacket on three sides. A little curl remains at the fourth.
        xs=(-1,-.90,-.76,-.50,-.25,0,.25,.50,.76,.90,1)
        batch.strip([[ap(u*.13,z,.004) for u in xs] for z in (-.012,.018,.073)],m['Slot'])
        rows=[]
        delta=[]
        for z,w,d in ((.021,.14,.016),(.004,.159,.029),(-.005,.17,.052),
                      (.012,.179,.054),(.035,.18,.047),(.078,.18,.029),
                      (.114,.179,.021),(.147,.17,.012),(.155,.14,-.004)):
            rows.append([ap(w*u,z+.016*u*u, -.004+arch*d*min(1.,1.94*(1-abs(u)**3))
                         +.006*sin(8*u+z*9+q)*(1-u**4)) for u in xs])
            delta.extend(.024*(1-min(1,z/.128))*(1-u*u)**1.6 for u in xs)
        weights.append((len(batch.v),j.angle(q,z0),delta))
        batch.strip(rows,[m['Slot'],m['Temper'],m['Drawn'],m['Cuff'],m['Duct'],m['Duct'],m['Duct'],m['Welt']])
        for v in (-.159,.158):
            batch.strip([[ap(v+u,z,d) for u in (-.013,0,.013)]
                         for z,d in ((.006,.001),(.023,.029),(.082,.021),(.143,.009),(.154,.001))],m['Welt'])
            axis=Vector(ap(v,.117,.012))-Vector(ap(v,.138,-.036))
            batch.axle(ap(v,.130,.014),axis,[(-.014,.014),(.006,.014),(.011,.009)],
                       [m['Grommet'],m['Satin']],6,True)
    for q,z,w,h in PATCHES[j.id]:
        hand=Random(SEED+j.id*37+round(100*q))
        a=hand.uniform(-.21,.18)
        # Pressed by hand. The dragged corner forms a fan of pleats in
        # the face, with a sliver of returning foil along the lower edge.
        # Keep the boundary tucked into the fabric all the way round.
        corner=hand.choice((-1.,1.))
        bias=hand.uniform(.49,.91)
        air=hand.uniform(-.17,.23)
        rows=[]
        for t in (-.525,-.50,-.477,-.451,-.408,-.31,-.21,-.13,-.044,.077,.165,.28,.38,.454,.50,.518):
            row=[]
            for u in (-.518,-.5,-.443,-.388,-.31,-.24,-.14,-.068,.019,.12,.22,.32,.43,.481,.50,.516):
                x=u*w+.0026*cos(9*t+q)+hand.uniform(-.00095,.00095)
                y=t*h+.0047*sin(u*7+t+q)+hand.uniform(-.00092,.00092)
                s0=corner*u
                bite=exp(-((t+.12)/.064)**2)
                x-=corner*.0084*bite*max(0.,(s0-.22)*3.2)
                p=min(.5-abs(t),.5-abs(u))
                if abs(u)+abs(t)>.89:
                    clip=(abs(u)+abs(t)-.89)*.58
                    x*=1-clip
                    y*=1-clip*.91
                dr=.0038+.003*exp(-((p-.06)/.036)**2)
                dr+=.007*exp(-((s0-air)/.24)**2-((t+.12)/.22)**2)
                dr+=.0018*sin(13*t+10*u)*sin(11*u)
                dr+=.009*exp(-((t+bias*s0-.02)/.081)**2)
                dr+=.005*exp(-((t+.093+.39*s0)/.042)**2)
                dr+=.008*exp(-((s0-.36)/.186)**2-((t+.444)/.086)**2)
                if p<0:dr=-.002
                row.append(j.at(q+(x-y*a)/(PITCH*j.r(z)),z+y+a*x,dr))
            rows.append(row)
        fold.strip(rows,[m['Heat'],m['Drawn strip']]+[m['Repaired']]*12+[m['Cuff']])
    obj=batch.finish(j.k,'Vent hoods %d'%j.id,j.p)
    pressure(obj,j.id,weights)
    fold.finish(j.k,'Field repairs %d'%j.id,j.p)

def screws(j):
    rings=Batch();m=j.m
    for q in KEEPERS[j.id]:
        z=.268; a=j.angle(q,z)
        pos=j.at(q,z,.013)
        plate=j.k.box('Corner keeper',pos,(.029,.183,.078),m['Lock'],j.p,
                      rot=(j.rng.uniform(-.05,.05),-.16,a),bevel=.007)
        A=plate.rotation_euler.to_matrix()
        for y in (-.055,.055):
            c=plate.location+A@Vector((.014, y, 0))
            axis=A.col[0]
            rubbed=(j.id,q) in WASHERS
            # Recessed socket with dark hex well under a rubbed ring.
            rings.axle(c,axis,[(-.0006,.034),(.002,.031),(.006,.026),
                       (.006,.023),(.002,.022),(.002,.014)],
                       [m['Drawn' if rubbed else 'Heat'],m['Satin'],m['Lock'],
                        m['Seal'],m['Slot']],16)
            rings.axle(c,axis,[(.001,.019),(.006,.018),(.008,.015),(.008,.009),(.002,.008)],
                       [m['Lock'],m['Drawn'],m['Satin'],m['Slot']],6,False,False)
            rings.axle(c,axis,[(0,.009),(.0025,.009)],m['Slot'],6,True,False)
    rings.finish(j.k,'Recessed keepers %d'%j.id,j.p)

def fair_elbow():
    """Cubic fairing through control stations, tangent-length limited."""
    a=[Vector(v) for v in ELBOW]
    for i,n in enumerate(DUCT_STEPS):
        x,y=a[i],a[i+1]
        l=(x-y).length
        tx=(y-a[max(i-1,0)]).normalized()*l
        ty=(a[min(i+2,len(a)-1)]-x).normalized()*l
        for k in range(n):
            u=k/n
            yield x.lerp(y,u*u*(3-2*u))+u*(1-u)*((1-u)*tx-u*ty)
    yield a[-1]

class Elbow:
    """A local moving frame around the shared duct. Positive angle winds
    about the centreline from inlet to outlet. The two ducts are mirrored."""
    def __init__(self,j,o,side):
        self.j=j;self.sign=side
        self.rng=Random(SEED+402*j.id+side)
        self.shape=list(fair_elbow())
        self.path=[Vector((x,y*side,z)) for x,y,z,r in self.shape]
        self.tangent=[];self.u=[];self.v=[];self.r=[]
        self.scrunch=(j.id,side) in GATHERS
        sp=o.data.splines[0]
        sp.points.add(len(self.path)-len(sp.points))
        X=Vector((1,0,0))
        for i,(pos,section,pt) in enumerate(zip(self.path,self.shape,sp.points)):
            T=(self.path[min(i+1,len(self.path)-1)]-self.path[max(i-1,0)]).normalized()
            X=(X-T*T.dot(X)).normalized()
            self.tangent.append(T);self.u.append(X);self.v.append(T.cross(X))
            r=section.w+self.rng.uniform(-.004,.004)
            for ci in CLAMP_ROWS:
                r-=.021*exp(-((i-ci)/1.31)**2)
            if self.scrunch and i in (18,20,25,28,31,32):
                r+=self.rng.uniform(-.009,.016)
            self.r.append(r)
            pt.co=(*pos,1);pt.radius=r/o.data.bevel_depth
        o.data.bevel_resolution=8 if j.id==2 else 6 if j.id==1 else 5
        dress(o,j.m['Duct'])
    def at(self,s,a,offset=0):
        """Point on insulated duct. s is continuous in station indices."""
        i=min(int(s),len(self.path)-2)
        t=s-i
        def pos(q):
            return self.path[q]+(self.r[q]+offset)*(self.u[q]*cos(a)+self.v[q]*sin(a))
        return pos(i).lerp(pos(i+1),t)
    def binding(self,batch,locks):
        j=self.j;sign=self.sign; m=j.m
        # Rolled longitudinal edge, disappearing under straps and saddle.
        seam=-sign*self.rng.uniform(.27,.50)
        rows=[]
        for i in range(4,32):
            drift=seam+.037*sin(i*.48+j.id)
            # The two ends pinch under the inlet boot and bias-cut cuff.
            sink=.024*max(0,1-.58*(i-4),1-.58*(31-i))
            rows.append([self.at(i,drift+u,v-sink) for u,v in
                         ((-.113,-.008),(-.072,.007),(.004,.011),(.062,.008),(.086,-.006))])
        batch.strip(list(zip(*rows)),[m['Heat'],m['Cuff'],m['Duct'],m['Welt']],reverse=True)
        for which,row in enumerate(CLAMP_ROWS):
            P,T,r=self.path[row], self.tangent[row],self.r[row]
            w=.047 if which else .036
            grab=r+.023
            batch.axle(P,T,[(-w-.005,r-.014),(-w,grab-.004),(-w+.007,grab),
                           (w-.008,grab),(w,grab-.004),(w+.005,r-.014)],
                       [m['Heat'],m['Drawn'],m['Satin'],m['Drawn'],m['Heat']],28)
            if (j.id,sign,which) not in BAND_TAILS:continue
            # Bent-back clamp tail passes a shallow guide and curls in.
            a=-sign*self.rng.uniform(.54,1.16)
            if j.id==5 and sign>0:a=-1.43
            E=cos(a)*self.u[row]+sin(a)*self.v[row]; B=T.cross(E)
            def tip(theta,lift,axial):
                return P+(cos(theta)*E+sin(theta)*B)*(grab+lift)+axial*T
            rows=[]
            length=self.rng.uniform(.35,.81)
            for z in (-.59*w,.59*w):
                rows.append([tip(t*length,l,z+.003*t) for t,l in
                            ((-.20,-.005),(.01,.012),(.18,.019),(.47,.009),
                             (.74,.006),(.95,.017),(1.,.015),(1.01,.01),(.86,.002),(.74,-.003))])
            batch.strip(rows,m['Drawn'])
            A=P+(grab+.015)*E
            locks.strap([A+y*B+x*E-.73*w*T for y,x in
                       ((-.039,-.023),(.041,-.023),(.039,.019),(.02,.028),(-.039,.025))],
                        1.46*w*T,m['Lock'])
            batch.axle(A,E,[(.019,.021),(.034,.021),(.041,.015)],m['Satin'],6,True,False)

    def outer_lap(self,batch):
        """The excess length of a cover on the outside of a compound
        bend is taken up by a turned overlap. Lock its two long stretches
        through backing washers. Thin parts dive under both bands."""
        if not self.scrunch:return
        m=self.j.m
        rng=Random(SEED+167*self.j.id+self.sign)
        phi=rng.uniform(1.28,1.95)
        def angle(s):
            return -self.sign*(phi+.10*cos(.34*s+phi)+.032*sin(1.31*s))
        rows=[]
        for i in range(7,32):
            s=float(i)
            a=angle(s)
            sink=.024*max(0.,(8.-s),(s-29.5))
            if i in CLAMP_ROWS:sink=.004
            wiggle=.003*sin(s*1.721)
            rows.append([self.at(s,a+u,d-sink+wiggle) for u,d in
                         ((-.195,-.008),(-.17,.009),(-.117,.014),(-.04,.008),
                          (.013,.015),(.093,.009),(.106,-.008))])
        batch.strip(list(zip(*rows)),[m[key] for key in
                    ('Temper','Cuff','Duct','Braid','Satin','Heat')],reverse=True)
        for index in (9.42,14.62,17.01,19.33,21.79,26.23,28.39):
            s=index+rng.uniform(-.24,.24)
            turn=rng.uniform(-.37,.43)
            a=angle(s)
            rows=[]
            for dy in (-.125,.125):
                rows.append([self.at(s+dy+turn*u,a+u,d) for u,d in
                             ((-.203,-.003),(-.189,.017),(-.126,.023),(.035,.027),
                              (.185,.016),(.193,-.003))])
            batch.strip(rows,m['Lock' if s<20 else 'Heat'])
            for u in (-.172,.153):
                pt=self.at(s+turn*u,a+u,.016)
                axis=pt-self.at(s+turn*u,a+u,-.05)
                batch.axle(pt,axis,[(-.011,.013),(.009,.011)],m['Drawn'],5,True)
    def saddle(self,batch):
        # Bias-cut elbow boot. The stitch turns around the outside of the
        # bend and the excess facing gathers in the neck of the collector.
        m=self.j.m; phase=self.rng.uniform(.4,2.9)
        rows=[]
        n=40 if self.j.id==2 else 32 if self.j.id==1 else 24
        for station,dr,lift in ((29.1,-.012,0),(29.34,.006,.002),(29.7,.016,.003),
                               (30.06,.009,.004),(30.41,.013,.005),(31.35,.016,.005),
                               (31.63,.025,.004),(31.93,.02,.004),(32.14,.012,.004),
                               (33.1,.016,.009),(34.5,.023,.015),(35.5,.021,.011),
                               (36.2,.013,.005),(36.45,.023,.004),(36.8,.024,.004),
                               (37.1,.010,.003),(37.7,.016,.011),(38.5,.026,.016),
                               (39.6,.023,.013),(41.,-.021,0)):
            row=[]
            for t in range(n):
                a=t*tau/n
                cut=.65*cos(a+phase)+.18*sin(5*a+phase)+.11*cos(9*a-.38*station)
                s=station+cut*min(1.,(41-station)*.61)
                pleat=.8*sin(9*a+.43*s)*cos(3*a-.17*s+phase)+.5*cos(6*a-.91*s)
                row.append(self.at(s,a,dr+lift*pleat))
            rows.append(row)
        batch.strip(rows,[m[k] for k in ('Heat','Satin','Cuff','Welt','Duct',
                         'Welt','Satin','Braid','Duct','Duct','Duct','Duct',
                         'Heat','Cuff','Welt','Braid','Duct','Duct','Heat')],loop=True)
    def tuck(self,batch):
        # The folds converge at the inside of a bend. Each raised dart
        # travels only part-way round the section and dives back underneath.
        if not self.scrunch:return
        m=self.j.m
        # One side has surplus material above its retaining band. Break
        # the creases at different stations on the other side of the engine.
        pattern=(16.4,18.26,26.41,27.93,29.24) if self.sign<0 else (14.8,16.66,19.4,26.32,28.15)
        for row in pattern:
            row+=self.rng.uniform(-.25,.25)
            skew=self.rng.uniform(-1.22,1.05)
            bias=self.rng.uniform(.21,.61)
            amp=self.rng.uniform(.011,.021)
            end=self.rng.uniform(-.84,-.24)
            start=self.rng.uniform(1.41,2.05)
            rows=[]
            for v,d in ((-.48,-.009),(-.26,.71),(.02,1.),(.36,-.008)):
                points=[]
                for k in range(14):
                    t=k/13
                    a=(end+t*(start-end))*(-self.sign)
                    s=row+skew*t+bias*sin(2.7*t+row)+v
                    r=d if d<0 else (d*amp+.004)*sin(pi*t)**.9-.006
                    points.append(self.at(s,a,r))
                rows.append(points)
            batch.strip(rows,[m['Cuff'],m['Duct'],m['Welt']],reverse=self.sign==1)

def turbine(j,sn,batch):
    m=j.m
    # The sliding joint is backed by cloth. The flange overhangs it. Offset
    # the transition towards the duct below to avoid a bare end on the bend.
    rows=[]
    for h,r,offset in ((3.054,.24,.146),(3.079,.277,.137),(3.095,.292,.129),
                       (3.116,.291,.122),(3.127,.278,.119),(3.16,.289,.112),(3.213,.302,.078),
                       (3.247,.308,.058),(3.29,.333,.023),(3.362,.34,0),
                       (3.411,.365,0),(3.449,.364,0),(3.487,.336,0)):
        row=[]
        n=40 if j.id in (1,2) else 28
        for k in range(n):
            a=tau*k/n
            rise=max(0.,3.235-h)
            r0=r+(.004 if h<3.13 else .011)*sin(9*a+2*h)*sin(5*a+sn*j.id)
            # The lower return is perpendicular to the inclined duct.
            z=h+.005*sin(11*a)+.55*rise*sn*sin(a)
            row.append((r0*cos(a),sn*(.94+offset)+r0*sin(a),z))
        rows.append(row)
    batch.strip(rows,[m[x] for x in ('Heat','Cuff','Satin','Welt','Duct','Duct',
                    'Duct','Braid','Heat','Duct','Cuff','Lock')],True)
    for h in (3.513,3.926):
        batch.turn([(h-.031,.337),(h-.022,.356),(h+.014,.354),(h+.032,.336)],
                    [m['Heat'],m['Satin'],m['Cuff']],40,xy=(0,sn*.94))
    # One recessed vent per turbine barrel. A shadow gap below the folded
    # sloping visor. Tucks into the curved drum, above the lower ferrule.
    a=sn*(.59+.075*sin(j.id+sn))
    def drum(v,dr,z):
        c=(.34+dr)
        return (c*cos(a+v),sn*.94+c*sin(a+v),z)
    xs=(-1,-.92,-.81,-.70,-.42,0,.42,.70,.81,.92,1)
    batch.strip([[drum(u*.378,.003,h) for u in xs] for h in (3.614,3.694)],m['Slot'])
    profile=((3.592,.003),(3.608,.016),(3.623,.01),(3.636,.003),(3.671,.003),
             (3.651,.049),(3.661,.057),(3.714,.028),(3.749,.011),(3.764,-.004))
    rows=[]
    for h,r in profile:
        rows.append([drum(u*.436, r*(1-u**8)+.013*exp(-((abs(u)-.85)/.09)**2)-.002,h+.013*u*u) for u in xs])
    batch.strip(rows,[m[k] for k in ('Cuff','Satin','Lock','Slot','Seal','Drawn','Cuff','Duct','Welt')])
    for a in (sn*1.57,-sn*.18):
        batch.strip([[drum(du,d,h) for du,d in ((-.064,-.002),(-.045,.011),(.019,.012),(.049,-.003))]
                    for h in (3.498,3.57,3.856,3.949)],m['Welt'])

    # Pull the corners into the service band, and leave a wrist-wide quieter
    # stretch across the accessible side of the barrel.
    a=sn*(.59+.075*sin(j.id+sn))
    for u in (-.437,.437):
        ang=a+u
        axis=Vector((cos(ang),sin(ang),0))
        for h in (3.633,3.726):
            p=Vector(drum(u,.005,h))
            batch.axle(p,axis,[(-.008,.02),(.005,.021),(.006,.013),(.014,.011)],
                       [m['Lock'],m['Heat'],m['Satin']],8,True)
    # Thin mounting lugs under the boot. A hook across each pair of flanges.
    for angle in BARREL_LUGS:
        a=angle*sn
        axis=Vector((cos(a),sin(a),0))
        p=Vector(drum(0,.030,3.414))
        batch.axle(p,(0,0,-1),[(-.05,.037),(-.043,.043),(-.028,.043),(-.023,.035),
                       (.035,.033),(.04,.044),(.051,.044),(.054,.034)],
                   [m[k] for k in ('Heat','Satin','Lock','Cuff','Heat','Lock','Satin')],10,True)
        batch.axle(p,(0,0,-1),[(.053,.029),(.073,.029),(.078,.023),(.078,.016),(.097,.015)],
                   [m['Lock'],m['Drawn'],m['New'],m['Heat']],6,True,False)

def ducts(j):
    batch=Batch();locks=Batch()
    for o in pieces(j.p,'Duct'):
        sign=1 if o.data.splines[0].points[0].co.y>0 else -1
        branch=Elbow(j,o,sign)
        branch.binding(batch,locks)
        branch.tuck(batch)
        branch.saddle(batch)
        branch.outer_lap(batch)
        turbine(j,sign,batch)
    for o in pieces(j.p,'Turbine'):dress(o,j.m['Duct'])
    for o in pieces(j.p,'Joint'):dress(o,j.m['Satin'])
    batch.finish(j.k,'Manifold binding %d'%j.id,j.p)
    locks.finish(j.k,'Retainers %d'%j.id,j.p,bevel=.0025)

def ankle_seats(j,batch):
    """Insulated ram socket protruding through the floating annular seal."""
    m=j.m
    for ob in pieces(j.p,'Gimbal'):
        side=1 if ob.location.x>0 else -1
        dress(ob,m['Lock'])
        axis=Vector((.88*side,0,1.72)).normalized()
        # A bolted shoe on the chamber supports the pivot. Only the tip of
        # the actuator is visible through this opening under the upper plate.
        root=Vector((side*.551,0,3.715))
        r=Vector((side,0,0))
        # Soft compressed collar, then stiff keeper flanges and cross pin.
        batch.axle(root,axis,[(-.141,.088),(-.125,.133),(-.086,.176),(-.063,.18),
                             (-.032,.151),(.034,.143),(.066,.157),(.091,.151),
                             (.12,.123),(.157,.132)],
                   [m[k] for k in ('Heat','Duct','Cuff','Duct','Seal','Lock','Satin','Heat','Duct')],
                   18 if j.id==2 else 12,True)
        batch.axle(root+axis*.017,r,[(.048,.099),(.121,.098),(.149,.076),(.167,.07),
                   (.174,.064),(.174,.049),(.164,.046)],
                   [m[k] for k in ('Lock','Cuff','Heat','Drawn','Satin','Slot')],16 if j.id==2 else 10,True)
        batch.axle(root+axis*.017,r,[(.163,.035),(.179,.033),(.182,.027)],
                   [m['Heat'],m['Lock']],6,True,False)
    for ob in pieces(j.p,'Ram'):dress(ob,m['Duct'])

def diaphragm(j,batch):
    """Folded stainless bellows. Flexure is between the two spun flanges."""
    m=j.m
    # Cross section from the jacket to just under the shared ring at 4.099.
    profile=[(3.735,.49,.00),(3.741,.595,.00),(3.756,.623,.00),(3.779,.628,.01),
             (3.797,.611,.01),(3.817,.626,.03),(3.853,.751,.44),
             (3.854,.776,.78),(3.817,.796,.93),(3.801,.844,1.),
             (3.817,.886,.98),(3.921,.955,.85),(3.908,.982,.97),
             (3.891,1.058,1.),(3.968,1.14,.86),(3.985,1.216,.62),
             (3.988,1.252,.08),(4.01,1.273,.01),(4.062,1.297,.00),
             (4.075,1.361,.00),(4.085,1.399,.00),(4.105,1.408,.00)]
    rows=[]
    for z0,r0,f in profile:
        row=[]
        n=104 if j.id==2 else 68
        for q in range(n):
            a=tau*q/n
            l=.019*sin(12*a+2.1*j.id+4*r0)+.017*cos(7*a-6*r0-j.id)
            l+=.012*sin(29*a+7.41*r0+1.4*j.id)+.019*cos(5*a+r0)
            l+=.04*exp(-((sin(a))/.154)**2)
            row.append(polar(a,r0+f*l*.32,z0-f*l))
        rows.append(row)
    batch.strip(rows,[m[k] for k in ('Heat','Satin','Lock','Welt','Heat','Duct',
           'Duct','Welt','Cuff','Duct','Duct','Welt','Cuff','Duct','Duct',
           'Duct','Heat','Lock','Cuff','Satin','Lock')],True)
    # Only a slight peek at these under the overhanging ring on each fairing.
    for q in range(24):
        a=q*tau/24
        p=polar(a,1.329,4.059)
        batch.axle(p,(0,0,-1),[(-.021,.022),(.015,.022),(.02,.017)],m['Lock'],6,True,False)

def stationary_socket(j,batch):
    # Between the fixed engine and the honeycomb thrust plate the reach is
    # longer. The injector and tops of the hoses stay concealed behind it.
    m=j.m
    profile=[(4.076,1.35),(4.12,1.413),(4.149,1.417),(4.169,1.39),
            (4.205,1.25),(4.26,1.226),(4.31,1.239),(4.396,1.219),(4.43,1.185),
            (4.49,1.188),(4.72,1.188),(4.75,1.229),(4.849,1.256),(4.87,1.232),
            (4.912,1.265),(4.982,1.426),(5.025,1.568),(5.073,1.637),(5.081,1.65)]
    batch.turn(profile,[m[k] for k in ('Satin','Lock','Heat','Duct','Seal','Cuff','Duct',
            'Lock','Seal','Panel','Heat','Duct','Satin','Seal','Panel','Shield','Satin','Lock')],64)
    # Recessed web gussets at each land. Deliberate gaps for the joints.
    for n in range(GUSSETS):
        if n in (0,GUSSETS//2):continue
        a=n*tau/GUSSETS
        rows=[]
        for z,r in ((4.168,1.281),(4.20,1.304),(4.292,1.311),(4.339,1.30),
                    (4.438,1.251),(4.479,1.239),(4.68,1.242),(4.78,1.283),
                    (4.867,1.313),(4.903,1.35),(4.979,1.519),(5.002,1.554),
                    (5.04,1.615),(5.076,1.656)):
            rows.append([polar(a+da,r+dr,z) for da,dr in
                         ((-.047,-.128),(-.027,-.043),(-.027,.004),(-.021,.009),
                          (.021,.009),(.027,.004),(.027,-.043),(.047,-.128))])
        batch.strip(list(zip(*rows)),[m[k] for k in ('Heat','Lock','Satin','Panel',
                    'Satin','Lock','Heat')],smooth=False,reverse=True)
        # Draw bolts at the head and foot of the strap hold the two
        # split annuli. Flat edge of the washer takes the hot reflection.
        axis=Vector((cos(a),sin(a),0))
        for z,r in ((4.266,1.318),(4.806,1.30)):
            foot=polar(a,r,z)
            batch.axle(foot,axis,[(-.008,.026),(.007,.026),(.009,.021)],
                       [m['Heat'],m['Lock']],10,True)
            batch.axle(foot,axis,[(.006,.016),(.021,.016),(.024,.013)],
                       [m['Lock'],m['Drawn']],6,True,False)
    for side in (-1,1):feed_boot(j,side,batch)

def feed_boot(j,side,batch):
    # Fixed engine has a longer inlet between the ribs. Follow the small
    # outward set of the shared pipe from the barrel to the plate. Roll
    # the edges down under two bindings at the change in section.
    m=j.m
    rows=[]
    for z,y,r,wrinkle in (
        (4.120,.940,.298,0),(4.209,.94,.366,0),(4.25,.94,.34,0),
        (4.33,.94,.341,0),(4.409,.96,.347,.0),(4.433,.981,.334,.003),
        (4.445,.99,.334,0),(4.455,.994,.326,0),(4.49,1.006,.314,0),
        (4.501,1.011,.304,.002),(4.553,1.031,.311,.011),
        (4.635,1.042,.306,.008),(4.73,1.048,.287,.006),
        (4.766,1.049,.262,0),(4.774,1.049,.27,0),(4.813,1.05,.27,0),
        (4.819,1.05,.265,0),(4.89,1.052,.284,.013),(5.017,1.055,.265,0)):
        row=[]
        for i in range(32):
            a=i*tau/32
            lift=wrinkle*sin(8*a+2*side+6*z)*cos(5*a-8*z)
            row.append(((r+lift)*cos(a),y*side+(r+lift)*sin(a),z+.47*lift))
        rows.append(row)
    batch.strip(rows,[m[k] for k in ('Duct','Lock','Panel','Satin','Duct',
                  'Heat','Drawn','Lock','Heat','Cuff','Duct','Duct','Cuff',
                  'Heat','Satin','Lock','Duct','Cuff')],True)

def collars(j):
    batch=Batch()
    ankle_seats(j,batch)
    diaphragm(j,batch)
    if j.id==5:stationary_socket(j,batch)
    batch.finish(j.k,'Expansion seal %d'%j.id,j.p)

def seal_returns(j):
    """Only the exposed returns at 4.099 m belong to the engine department.
    Bed a strap at each of the 18 radial expansion joints and dress the
    underside of the two existing annular channels. Leave the discs alone.
    """
    root=pieces(b.fin('ABCD'[j.id-1]),'Engine seal')[0]
    m=j.m
    rng=Random(SEED+137*j.id)
    plates=Batch()
    heads=Batch()
    for channel in pieces(root,'Channel'):
        me=channel.data
        assert me.users==1
        z0=root.location.z+me.vertices[0].co.z
        assert abs(z0-4.099)<.001
        outer=me.vertices[0].co.x>2.
        slot=len(me.materials)
        for name in ('Lock','Oxide film','Burnt flange','Straw','Cuff'):
            me.materials.append(m[name])
        stains=[(rng.uniform(-pi,pi),rng.uniform(.076,.24)) for _ in range(6)]
        for face in me.polygons:
            if face.normal.z>-.98:continue
            a=atan2(face.center.y,face.center.x)
            f=max(exp(-(roll(a-at,tau)/width)**2) for at,width in stains)
            color=2 if f>.72 else 1 if f>.28 else 3 if f>.11 else 4 if outer else 0
            face.material_index=slot+color
        if not outer:continue
        pitch=tau/18
        for idx in range(18):
            # Slotted clamp astride the cut. The screws are on the metal
            # return, not through the floating centre of the thermal disc.
            t=pitch*(idx+.5)
            X=Vector((cos(t),sin(t),0))
            Y=Vector((-sin(t),cos(t),0))
            Z=Vector((0,0,1))
            C=2.286*X+z0*Z
            w=rng.uniform(.043,.060)
            section=[C+y*w*Y+dz*Z for y,dz in
                      ((-1,.002),(-.91,-.008),(-.32,-.01),(-.19,-.016),
                       (.22,-.016),(.34,-.01),(.92,-.008),(1,.002))]
            plates.strap(section,X*.096,m['Heat' if idx%5 else 'Lock'])
            for turn in (-.262,-.053,.054,.241):
                a=t+turn*pitch+rng.uniform(-.002,.002)
                radius=rng.uniform(.014,.017)
                foot=polar(a,2.334+rng.uniform(-.005,.005),z0)
                h=.022 if abs(turn)<.1 else .014
                key='Grommet' if rng.random()<.58 else 'Temper'
                heads.axle(foot,-Z,[(-.002,radius),(h,radius*.89)],m[key],6,True,False)
    plates.finish(j.k,'Radial seal straps %d'%j.id,j.p)
    heads.finish(j.k,'Outer seal bolts %d'%j.id,j.p)

def sandwich(m):
    """A fine trace of the core on stainless face sheet. Cells aren't open."""
    # Repeatable rectangular primitive cell of an equilateral lattice.
    size=128
    u,v=np.meshgrid(np.arange(size)/size,np.arange(size)*sqrt(3)/size)
    depth=[]
    for dx,dy in ((0,0),(.5,.5)):
        x=np.abs(roll(u-dx,1.))
        y=np.abs(roll(v-sqrt(3)*dy,sqrt(3)))
        depth.append(.5-np.maximum(x,x*.50+y*.8660254))
    d=np.maximum(*depth)
    value=np.clip(d*8.,0,1)
    rgba=np.ones((size,size,4),dtype='f')
    rgba[:,:,:3]=(.5-.5*np.cos(value*np.pi))[:,:,None]
    im=bpy.data.images.new('BELLS_Core trace',width=size,height=size,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update(); im.pack()
    nt=m.node_tree
    bs=nt.nodes['Principled BSDF']
    nodes=nt.nodes.new;link=nt.links.new
    t=nodes('ShaderNodeTexCoord');t.location=(-1170,-540)
    xy=nodes('ShaderNodeVectorMath');xy.location=(-921,-540);xy.operation='MULTIPLY'
    xy.inputs[1].default_value=(27,27/sqrt(3),0)
    link(t.outputs['Object'],xy.inputs[0])
    tex=nodes('ShaderNodeTexImage');tex.location=(-667,-540);tex.image=im
    link(xy.outputs[0],tex.inputs['Vector'])
    relief=nodes('ShaderNodeBump');relief.location=(-295,-460)
    link(bs.inputs['Normal'].links[0].from_socket,relief.inputs['Normal'])
    link(tex.outputs[0],relief.inputs['Height'])
    relief.inputs['Distance'].default_value=.00013
    relief.inputs['Strength'].default_value=.71
    link(relief.outputs[0],bs.inputs['Normal'])

def shield(k,m):
    """The shared cylinder is the core and both face sheets; add only joints."""
    ob=pieces(b.datum(),'Thrust plate')[0]
    sandwich(m['Shield'])
    # The bottom skin belongs to BELLS. Keep the original finish on the
    # cylindrical edge and top face adjoining STACK.
    mesh=ob.data
    assert mesh.users==1
    slot=len(mesh.materials)
    mesh.materials.append(m['Shield'])
    for face in mesh.polygons:
        if face.normal.z<-.99:face.material_index=slot
    low=ob.location.z+min(v.co.z for v in ob.data.vertices)
    a=Batch()
    for r in (1.7,2.11,4.81):
        a.turn([(low+.001,r-.048),(low-.025,r-.044),(low-.031,r+.029),(low+.001,r+.038)],
               [m['Seal'],m['Satin'],m['Lock']],128)
    # Butt straps die into the outer angle. A few wider joints are inspection
    # lands with a drift of straw temper and paired screw heads just inset.
    for i in range(BUTT_STRAPS):
        angle=i*tau/BUTT_STRAPS
        w=.052 if i%7==0 else .024
        adjacent=abs(cos(2*angle))>.37
        length=4.812 if adjacent else 3.12
        rows=[]
        for r in (2.09,2.17,length-.095,length):
            rows.append([polar(angle+t/r,r,low-d) for t,d in
                       ((-w-.003,-.002),(-w,.014),(-w+.005,.022),(w-.002,.022),
                        (w,.014),(w+.006,-.002))])
        a.strip(list(zip(*rows)),[m['Seal'],m['Lock'],m['Panel' if i%7 else 'Satin'],m['Lock'],m['Heat']],reverse=True)
        section=angle+pi/BUTT_STRAPS
        for r in (2.34,4.51) if adjacent else (2.34,):
            a.turn([(low,.056),(low-.019,.059),(low-.029,.052),(low-.029,.043),(low-.023,.04)],
                    [m['Seal'],m['Satin'],m['Cuff'],m['Heat']],12,xy=polar(section,r,0)[:2])
            a.axle(polar(section,r,low),(0,0,-1),[(0,.039),(.024,.039),(.037,.022)],
                  [m['Heat'],m['Lock']],6,True,False)
        if i%7==0:
            for dr in (2.73,2.84,3.98,4.09):
                a.axle(polar(angle,dr,low),(0,0,-1),[(.016,.021),(.039,.021)],m['Heat'],6,True,False)
    a.finish(k,'Lower shield',b.datum())

def build():
    with b.active('BELLS'):
        k=s._Kit('BELLS_F1')
        m=finishes(k)
        for i in ENGINES:
            p=b.bell(i)
            assert hypot(p.location.x-b.BELL_XY[i-1][0],p.location.y-b.BELL_XY[i-1][1])<1.e-4
            j=Jacket(i,p,k,m)
            j.quilt()
            j.welts()
            j.strakes()
            j.selvedge()
            ring_seal(j)
            stud_finish(j)
            split_pins(j)
            tie_ends(j)
            clips(j)
            seams(j)
            lacing(j)
            flapwork(j)
            screws(j)
            ducts(j)
            collars(j)
            if i!=5:seal_returns(j)
        shield(k,m)
