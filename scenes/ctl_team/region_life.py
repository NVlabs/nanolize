"""After-rain action. No run-time scripts. All mesh coordinates in metres.
The lantern rig is in hook space with its local front facing -Y before turning.

Entry point build() is at the end. Look controls are LANTERN_W, PAPER_STRENGTH,
SWEEP_W and PLUME_DENSITY. Rebuild the sweep to rescale its animated energy.
The two atlases are generated and packed in artwork(). No fonts, paths or caches.
The plume uses one closed, unscaled box with the material in metre coordinates.
All other effects use keyed controls and linked parents within this module.

"""
import math
import random
from math import sin, cos, pi, tau, exp, sqrt
import bpy
import numpy as np
from mathutils import Vector
import base as B
import craft

PAPER_SEED, KNOT_SEED, MOTH_SEED, DRIP_SEED, STREET_SEED = 8612, 645, 71, 731, 159
# Lantern. Counters are per side for studs, lotus border and threads.
RIBS, STAYS, SEGMENTS = 36, 12, 120
STUDS, LOTUS, VENTS = 13, 14, 25
FOLD_STAINS, SOOT_ISLANDS = 15, 10
THREADS, STITCHES = 68, 4  # strands per bunch, stitches per patch
HALF = B.LANTERN_H * .5 - .031
LANTERN_W, PAPER_STRENGTH = 16., 2.24
INSECTS, MILLERS, SHADE_MOTHS = 14, 5, 4
PENDANTS, LIP_BEADS = 41, 15
# Times are in frames and indexed in the same order as B.DRIP_X.
SHEDDING = ((-3,11,36,43,67,109),(7,29,57,88,101,117),(2,19,49,76,85,114),
            (12,32,53,61,82,98),(5,28,48,73,94,115))
# Times follow B.RING_SITES. The -7 impact carries a ripple into frame 1.
IMPACT_TIMES = ((2,35,57,90,116),(-7,21,49,95,101),(12,53,81,114),(27,45,54,82,108))
SPECKS, FRONTS = 6, 3
PLUME_DENSITY = 2.06
SWEEP_W = 348.
ZERO = (0.,0.,0.)


# The print is composed on the unrolled shade. U is the angle around it,
# V is height in half lengths. Brush paths below are hand drawn, in mm.
ART_W, ART_H = 2048, 896
MENDS = ((-.892,-.273,.395,.161,.22),(.934,.273,.208,.204,-.29),
         (1.43,-.555,.24,.142,.34),(-.712,.58,.246,.123,.38),
         (-2.17,-.213,.29,.114,-.27),(.296,-.81,.21,.096,.16),(.776,-.422,.144,.21,-.13))

TEARS=((-.693,.1667,.162,.003),(.607,-.554,.127,.023))

# Local losses of leaf where the lantern is gripped to collapse it.
ABRASIONS = ((-.59,.923,.158,.054),(-.41,.733,.117,.036),(.18,.892,.141,.06),
             (.68,.77,.132,.062),(-1.24,.817,.186,.072),(-.88,-.91,.25,.064),
             (-.315,-.80,.122,.052),(.49,-.737,.159,.045),(1.02,-.896,.218,.057))

# Common construction and keyframes

def obj(name,data=None,location=ZERO,parent=None):
    ob=bpy.data.objects.new('LIFE_'+name,data)
    group.objects.link(ob)
    ob.parent=parent
    ob.location=location
    return ob

def mesh(name,v,f,m,location=ZERO,parent=None,smooth=True):
    me=bpy.data.meshes.new('LIFE_'+name)
    me.from_pydata(v,[],f)
    me.update()
    me.materials.append(m)
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(f))
    return obj(name,me,location,parent)

def basic(name,c,rough=.5,metal=0.,variation=False):
    m=bpy.data.materials.new('LIFE_'+name)
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if variation:
        craft.vary(m,hue=.018,value=.24,rough=.13,scale=37,seed=.25)
    return m

def key(ob,frame,**fields):
    for field,value in fields.items():
        setattr(ob,field,value)
        ob.keyframe_insert(data_path=field,frame=frame)

def linear(ob):
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'

def joinrings(f,n,start,rows,wrap=True):
    for j in range(start,start+n*(rows-1),n):
        for i in range(n if wrap else n-1):
            a=j+i
            b=j+(i+1)%n
            f.append((a,b,b+n,a+n))

def polar(r,a,z):
    return (r*sin(a),-r*cos(a),z)

def lathe(name,profile,m,parent=None,loc=ZERO,n=48):
    v=[polar(r,tau*i/n,z) for r,z in profile for i in range(n)]
    f=[]
    joinrings(f,n,0,len(profile))
    if m.name.startswith('LIFE_Rainwater'):
        # Closed water/air interfaces, including the out-of-focus end caps.
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range(len(v)-n,len(v))))
    return mesh(name,v,f,m,loc,parent)

class Strands:
    """Collect one or more round wires or variable-width threads per material."""
    def __init__(self):
        self.v=[]
        self.f=[]
    def line(self,pts,r,n=6,loop=False):
        pts=list(map(Vector,pts))
        start=len(self.v)
        for i,p in enumerate(pts):
            tangent=(pts[(i+1)%len(pts) if loop else min(i+1,len(pts)-1)]-pts[i-1 if loop else max(i-1,0)]).normalized()
            if i==0:
                side=tangent.orthogonal().normalized()
            front=tangent.cross(side).normalized()
            side=front.cross(tangent).normalized()
            radius=r if isinstance(r,(float,int)) else r[i]
            for k in range(n):
                a=tau*k/n
                self.v.append(tuple(p+radius*(side*cos(a)+front*sin(a))))
        joinrings(self.f,n,start,len(pts))
        if loop:
            for i in range(n):
                a=start+i
                b=start+(i+1)%n
                d=n*(len(pts)-1)
                self.f.append((a+d,b+d,b,a))
        else:
            self.f.extend([tuple(reversed(range(start,start+n))),tuple(range(len(self.v)-n,len(self.v)))])
    def ring(self,r,z,t,n=48,sides=6):
        self.line([polar(r,i*tau/n,z) for i in range(n)],t,sides,True)
    def send(self,name,m,parent=None,loc=ZERO):
        return mesh(name,self.v,self.f,m,loc,parent)

def lamp(name,kind,loc,w,c,size,parent=None):
    name='LAMP_'+name
    d=bpy.data.lights.new('LIFE_'+name,kind)
    d.color=c
    d.energy=w
    d.shadow_soft_size=size
    return obj(name,d,loc,parent)

# The pass and the two-axis lantern suspension

def headlight():
    """Low, wide pool from a tungsten reflector. Dip the beam across the foreground
    at the centre of the pass, keeping direct light below the enamel basin."""
    ob=lamp('Crossing','SPOT',B.SWEEP_PATH[0],SWEEP_W,(1,.661,.341),.074)
    d=ob.data
    d.spot_size=math.radians(49)
    d.spot_blend=.68
    ob.scale=(1,.536,1)
    a,b=map(Vector,B.SWEEP_PATH)
    for f in range(23,103):
        t=(f-23)/79
        pos=a.lerp(b,t)
        yaw=.331+.046*sin(7*t+.6)+.029*cos(.33*f)+.007*sin(.88*f)
        # Ease the dipped beam down and back up before the near lane wall.
        pitch=.041+.034*cos(t*12.5)+.011*sin(f*.75)-.397*exp(-((f-59)/13.9)**4)
        aim=Vector((sin(yaw)*cos(pitch),cos(yaw)*cos(pitch),sin(pitch)))
        key(ob,f,location=pos,rotation_euler=aim.to_track_quat('-Z','Y').to_euler())
    for f,p in [(1,0),(22,0),(33,.96),(39,1),(44,.98),(52,.69),(58,.67),(67,.76),(76,1),(83,.97),(94,0),(120,0)]:
        key(d,f,energy=p*SWEEP_W)
    return ob


def swing(f):
    x=-.058*cos((f-11)*tau/42)+.15*cos((f-38)*tau/61)+.018
    y=-.076*cos((f-35)*tau/59)-.028*cos((f-39)*tau/36)
    twist=.70+.211*sin((f-25)*tau/72)+.053*cos(f*tau/53)
    return x,y,twist

def rig():
    top=obj('Wire eye',None,B.LANTERN_HOOK)
    body=obj('Red festival light',None,Vector(B.LANTERN)-Vector(B.LANTERN_HOOK),top)
    top.rotation_mode='YXZ'
    for f in range(-4,127,2):
        x,y,twist=swing(f)
        key(top,f,rotation_euler=(y,-x,0))
        key(body,f,rotation_euler=(0,0,twist))
    lamp('Paperglow','POINT',ZERO,LANTERN_W,(1,.192,.049),.155,body)
    return top,body

# Pigments and paper relief

def noise2d(generator,h,w):
    """Bilinear, tiled across seam, normal distribution."""
    g=generator.standard_normal((h+1,w+1),dtype=np.float32)
    g[:,-1]=g[:,0]
    x=np.arange(ART_W,dtype=np.float32)*(w/ART_W)
    y=np.arange(ART_H,dtype=np.float32)*(h/ART_H)
    ix=x.astype(int); iy=y.astype(int)
    x-=ix; y=(y-iy)[:,None]
    a=g[:,ix]*(1-x)+g[:,ix+1]*x
    return a[iy,:]*(1-y)+a[iy+1,:]*y

def brush(target,strokes,offset=(0,0),scale=(1,1),amount=1):
    # Capsule strip with independent radii along stroke
    sx,sy=scale
    unit=ART_W/(B.LANTERN_R*tau*1000)
    for path in strokes:
        a,b,c=path[0]
        x=ART_W*.5+unit*(a*sx+offset[0])
        y=ART_H*.5+ART_H/(2000*HALF)*(b*sy+offset[1])
        rad=c*.5*unit*abs(sx)
        for p,q,w in path[1:]:
            x1=ART_W*.5+unit*(p*sx+offset[0])
            y1=ART_H*.5+ART_H/(2000*HALF)*(q*sy+offset[1])
            r1=w*.5*unit*abs(sx)
            ix=max(0,int(min(x,x1)-max(rad,r1)-2)); ex=min(ART_W,int(max(x,x1)+max(rad,r1)+3))
            iy=max(0,int(min(y,y1)-max(rad,r1)-2)); ey=min(ART_H,int(max(y,y1)+max(rad,r1)+3))
            if ex>ix and ey>iy:
                dy,dx=np.ogrid[iy:ey,ix:ex]
                vx=x1-x; vy=y1-y
                u=np.clip(((dx-x)*vx+(dy-y)*vy)/max(.0001,vx**2+vy**2),0,1)
                d=np.hypot(dx-x-u*vx,dy-y-u*vy)
                mask=(np.clip(.55+rad+(r1-rad)*u-d,0,1)*amount)
                section=target[iy:ey,ix:ex]
                np.maximum(section,mask,out=section)
            x,y,rad=x1,y1,r1

def calligraphy(ink):
    # The noodle sign has a firm initial stroke, fine inner lines and upturned ends.
    mian=[
        [(-139,107,1),(-120,101,18),(-73,103,15),(15,110,13),(89,116,19),(108,118,28),(134,109,4),(123,107,8),(64,107,7)],
        [(-8,106,12),(2,101,29),(-9,86,25),(-30,65,12),(-54,47,2)],
        [(-111,67,2),(-100,57,24),(-96,17,21),(-92,-90,24),(-90,-114,17),(-91,-122,2)],
        [(-101,48,12),(-53,51,12),(32,58,11),(87,62,18),(99,66,22),(112,58,25),(104,40,28),(98,-44,23),(94,-91,26),(89,-110,18),(86,-118,3)],
        [(-47,48,8),(-38,37,20),(-36,3,17),(-35,-93,14)],
        [(39,58,13),(46,47,24),(43,-12,18),(37,-91,20)],
        [(-37,8,8),(-14,11,11),(23,14,14),(39,13,8)],
        [(-35,-43,7),(-7,-39,11),(25,-37,15),(40,-38,7)],
        [(-90,-97,15),(-46,-94,14),(12,-89,14),(77,-88,19),(95,-89,12)],
        [(-116,91,1),(-81,93,2),(-44,94,.4)],
        [(-114,54,2),(-107,-6,1),(-107,-65,.4)],
        [(115,39,2),(110,-12,1),(108,-27,.4)],
        [(-18,76,2),(-41,53,.5)],
        [(53,-34,.6),(47,-83,1.4)],
        [(-84,-108,1),(-39,-104,2),(32,-100,.1)]
    ]
    brush(ink,mian,scale=(1.01,.95))

def ornaments(leaf):
    # Bundles of cloud scrolls and double lotus-edge fretwork.
    cloud=[
        [(-88,-15,1),(-62,-12,4),(-36,-1,7),(-17,0,6),(-3,-8,5),(8,-12,5),(22,-12,6),(31,-6,6),(31,2,6),(26,7,5),(20,5,5),(21,0,1)],
        [(-72,-9,1),(-51,-3,2),(-37,9,5),(-23,17,6),(-11,17,6),(-3,28,6),(9,33,6),(19,31,5),(26,21,5),(41,20,6),(48,13,5),(50,0,6),(46,-9,5),(38,-16,5),(20,-20,6),(-2,-19,5),(-31,-10,5),(-45,-11,4),(-61,-16,.4)],
        [(26,21,3),(18,21,6),(10,16,5),(9,10,5),(13,7,2)],
        [(-86,-26,.5),(-43,-19,4),(-22,-21,4),(-4,-26,3),(24,-27,.4)],
        [(46,-9,3),(57,-2,5),(67,10,5),(80,15,3),(90,16,.6)]
    ]
    for u,v,s in [(-291,25,-1),(274,23,1),(-321,-45,1),(309,93,-1),(-443,77,-1),(440,-39,1),(496,22,-1),(-484,-90,1)]:
        brush(leaf,cloud,(u,v),(s*(1 if abs(u)<300 else .7),.95 if abs(u)<300 else .63))
    halfpetal=[[(0,-21,2),(-12,-10,5),(-21,-6,4),(-30,-6,4),(-38,0,5),(-37,8,6),(-28,11,5),(-19,9,4),(-21,3,2)],
               [(0,-13,2),(-8,-6,4),(-9,4,4),(0,12,3)]]
    for sign in (-1,1):
        for i in range(LOTUS):
            center=(i-LOTUS/2+.5)*tau*B.LANTERN_R*1000/LOTUS
            for s in (-1,1):
                brush(leaf,halfpetal,(center,sign*200),(s,sign))
            brush(leaf,[[(-5,0,1),(0,0,7),(5,0,2)]],(center,sign*199))

def artwork():
    rng=np.random.default_rng(PAPER_SEED)
    blank=lambda:np.zeros((ART_H,ART_W),dtype=np.float32)
    clip=lambda a:np.clip(a,0,1)
    x=np.arange(ART_W,dtype=np.float32)[None,:]
    y=np.arange(ART_H,dtype=np.float32)[:,None]
    a=x*(tau/ART_W)-pi
    t=y*(2./ART_H)-1
    grit=noise2d(rng,ART_H,ART_W)
    pulp=noise2d(rng,107,282)
    silk=noise2d(rng,16,750)
    fog=noise2d(rng,17,42)
    warp=noise2d(rng,58,113)
    wick=noise2d(rng,6,183)
    crack=noise2d(rng,68,73)
    # Warm central reflection thinning out under the two smoke-blackened caps.
    heat=np.exp(-((t+.105)**2*3.48+(.46-.43*np.cos(a-.11))))
    light=(.083+.894*heat+.058*fog+.041*warp+.067*pulp+.064*grit+.032*silk+.041*wick)
    # Pasted gores vary in density and overlap beneath the hand brushed design.
    light*=1.-.36*clip((np.abs(a)-.53)*2.1)
    light*=1.-.065*np.cos(a*6-1.63)-.074*np.cos(a*4.0+.68)
    overlap=clip((.08-abs((a*STAYS/tau+.044+.006*wick+.006*warp)%1-.5))*66)
    light*=1.-.235*overlap
    light*=1.-.24*clip((np.abs(t)-.82)*6)
    # Wicking along the ribs and the overlapping vertical seams
    level=(1+t)*RIBS*.5
    seam=np.abs((a*STAYS/tau)%1-.5)
    seams=1.-.39*np.exp(-((seam-.012)*64)**2)-.18*np.exp(-(seam*27)**2)
    fold=abs((level+.5)%1-.5)
    light*=seams*(1-.30*np.exp(-(fold*10)**2)-.13*np.cos(level*tau)+.056*np.sin(level*tau))
    light*=1.-.16*np.exp(-((fold-.15)*24)**2)*clip(.5+fog*.7)
    # Thin water runs starting where moisture has settled on bamboo.
    rng2=random.Random(PAPER_SEED+33)
    for i in range(FOLD_STAINS+9):
        x0=rng2.uniform(-1.76,1.86)
        if i>=FOLD_STAINS: x0=(-.79,-.29,.51,-.91,.11,.72,-.41,.29,.87)[i-FOLD_STAINS]
        dx=rng2.uniform(.042,.27)
        y0=round(rng2.uniform(.08,.93)*RIBS)
        depth=rng2.uniform(.49,2.7)
        if i>=FOLD_STAINS:
            dx*=.73
            y0=(12,30,31,22,9,18,26,22,27)[i-FOLD_STAINS]
        ix=np.where(abs(a[0]-x0)<dx*2.5)[0]
        view=slice(ix[0],ix[-1]+1)
        q=(a[:,view]-x0)/dx
        f=y0-level+warp[:,view]*.064
        mask=clip((1-q*q-f/depth+.15*fog[:,view]+.05*pulp[:,view])*3.)*clip(f*5)
        light[:,view]*=1.-.33*mask-.28*(mask*(1-mask)*4)
    # Smoke feathers and glue spots where the gold catches.
    soot=blank()
    for i in range(SOOT_ISLANDS):
        x0=rng2.uniform(-2.,2.)
        ix=np.where(abs(a[0]-x0)<.58)[0]
        view=slice(ix[0],ix[-1]+1)
        smoky=clip(1.3-((a[:,view]-x0)/.22)**2-((t-.955)/.164)**2+.24*fog[:,view]+.09*pulp[:,view])
        soot[:,view]=np.maximum(soot[:,view],smoky)
        light[:,view]*=1.-.69*smoky
    # Old brown tide marks wick down the paper fibres.
    run=clip(2.6*(.56*wick+.18*silk+.14*crack+.08*grit+.21*warp+abs(t)*1.42-1.65))
    runoff=clip((np.abs(t)-.47)*3)*run
    light*=1.-.24*runoff
    # A flood line left by rainwater held against the wire at the foot.
    level=t+.667+.044*np.sin(a*4+.27)+.016*wick+.019*fog+.009*warp+.004*grit
    tide=clip(-level*42)
    light*=1.-.45*clip(.22-.22*np.sin(a*4)+tide*.81)*tide-.36*np.exp(-(level*51)**2)
    light*=1.-.5*clip(.5*wick+.17*pulp+.41*silk-.36)*clip((.12-level)*6)*clip((level+.21)*7)
    ink,leaf,patch=blank(),blank(),blank()
    calligraphy(ink)
    ornaments(leaf)
    # Gold hoop and narrow gilt border lines. Leave part of the paper unprinted.
    rho=np.hypot((a*B.LANTERN_R)*.90,(t*HALF))
    for radius,width in ((.168,.002),(.176,.00088)):
        leaf=np.maximum(leaf,clip(1.5-abs(rho-radius)/width))
    for pos,width in ((.713,.006),(.733,.015),(.894,.011),(.926,.022),(.96,.005)):
        leaf=np.maximum(leaf,clip(1.6-abs(abs(t)-pos)/width))
    for u,v,w,h,turn in MENDS:
        j=np.where(abs(a[0]-u)<w*1.3)[0]
        view=slice(j[0],j[-1]+1)
        q=(a[:,view]-u)
        d=t-v
        s=np.maximum(abs((q*cos(turn)+d*sin(turn))/w),abs((d*cos(turn)-q*sin(turn))/h))
        patch[:,view]=clip((.5-s+.017*pulp[:,view]+.006*grit[:,view]+.008*warp[:,view])*64)
        light[:,view]*=1-.18*np.exp(-((s-.5)*60)**2)
    # Hairline splits sewn back together, with rust on the paper round each needle hole.
    gum=blank()
    for u,v,w,h,angle in MENDS:
        for k in range(STITCHES):
            xx=(k/STITCHES-.4)*.896*w
            yy=h*.42
            for adj in (-1,1):
                uu=xx+adj*.009
                vv=yy+adj*.021
                cx=u+uu*cos(angle)-vv*sin(angle)
                cy=v+uu*sin(angle)+vv*cos(angle)
                view=np.s_[:,max(0,int((cx+pi)*ART_W/tau)-23):int((cx+pi)*ART_W/tau)+24]
                d=((a[view]-cx)/.022)**2+((t-cy)/.016)**2
                gum[view]=np.maximum(gum[view],clip(1-d*.64+.18*pulp[view]))
    # Broken dry gold. Scuff particularly at the folds where these lanterns
    # get crushed when they are put away.
    scuffs=clip(.26*crack+.47*fog+.35*pulp+.35*grit-1.07)
    lines=clip((.045-abs(warp+.045*grit))*19)*clip(1.35*(pulp+.3*fog))
    light*=1.-.21*lines-.18*scuffs
    # Gold size missed, particularly over creases. Scratchy edges on the ink.
    wear=.19*grit+.16*pulp+.165*warp+.134*fog+.1*silk
    iy=np.clip(np.round(y+warp*.68+pulp*.49+grit*.31),0,ART_H-1).astype(int)
    ix=np.clip(np.round(x+silk*.29+fog*.75+pulp*.55+grit*.41),0,ART_W-1).astype(int)
    gilt=leaf[iy,ix]*clip(1.04+wear*1.45-.55*np.exp(-(fold*12)**2))
    ink=ink[iy,ix]*clip(1.13+wear*.33+.055*silk)
    ink*=1.-.52*clip((grit+pulp+.9*silk-3.18)*1.5)
    ink*=1.-.58*lines
    # Worn ink at the proud part of the fold and dry bristle skips on long strokes.
    skips=clip((1.08*wick+.27*grit+.32*pulp+.34*silk+.21*fog-1.61)*1.76)
    ink*=1.-.49*skips
    ink*=1.-.59*clip((.108-fold)*19)*clip(.37+.55*warp+.4*grit)
    ink*=1.-.38*clip(1.31*crack+.43*grit+.4*warp-1.97)
    # A darker red block behind the gold has slipped by two millimetres.
    size=leaf.copy()
    for xoff,yoff in ((-3,0),(3,0),(0,4),(-1,-3),(0,1)):
        size=np.maximum(size,np.roll(leaf,(yoff,xoff),axis=(0,1)))
    light*=1.-.51*size*clip(.87+.19*crack+.18*silk)
    gilt*=clip(1-.28*tide-.66*runoff-.76*scuffs-.37*lines-.77*soot)
    for u,v,rx,ry in ABRASIONS:
        sel=np.flatnonzero(abs(a[0]-u)<rx*1.55)
        view=slice(sel[0],sel[-1]+1)
        rubbed=clip(1.-((a[:,view]-u)/rx)**2-((t-v)/ry)**2+
                    .18*crack[:,view]+.19*grit[:,view]+.09*silk[:,view])
        gilt[:,view]*=1.-.91*rubbed
    repair_spots=clip(.61*crack+.19*grit+.29*pulp)
    # Plum sprays on the two side panels, a few pink buds outside the gilt disc.
    branch=blank()
    for sign in (-1,1):
        sc=1 if sign==1 else .86
        base=(sign*229,-30 if sign>0 else 19)
        brush(branch, [[(-59,-74,7),(-40,-49,7),(-11,-27,5),(-10,-15,4),
                        (18,12,4),(50,21,2),(57,33,.7)],
                       [(-12,-23,4),(-38,-9,3),(-41,12,2),(-56,24,1)],
                       [(12,6,2),(9,31,1),(14,37,.5)],
                       [(35,16,2),(49,8,1),(79,13,.5)]],base,(sign,sc))
        for n,(cx,cy,rad) in enumerate([(-13,-24,16),(-43,9,11),(17,11,14),(9,33,6),(51,25,7),(-49,-53,7)]):
            ctr=(base[0]+sign*cx,base[1]+sc*cy)
            petals=[]
            for k in range(5):
                rot=k*tau/5+.36*n
                end=(rad*cos(rot),rad*sin(rot),rad*.89)
                petals.append([(0,0,rad*.24),end])
            brush(branch,petals,ctr,(sign,sc))
            brush(gilt,petals,ctr,(sign*.79,sc*.79),.92)
            brush(branch,[[(-.3,0,.5*rad),(.3,0,.5*rad)]],ctr)
    branch*=clip(1.12+.21*pulp+.16*crack-.58*runoff)
    light*=1.-.88*branch
    # Small nicks burn through at the fold. Restrict the frayed orange fringe
    # and the white core to the two real split locations.
    split,fringe=blank(),blank()
    for u,v,span,bias in TEARS:
        path=[(-.51,0.,.23),(-.25,.002,1.9),(-.07,-.003,3.7),(.05,.002,2.7),
              (.24,-.004,1.6),(.34,-.003,1.7),(.55,-.017,.25)]
        def slit(width):
            return [[(x*span*B.LANTERN_R*1000,(y+x*bias)*HALF*1000,w+width) for x,y,w in path]]
        offset=(u*B.LANTERN_R*1000,v*HALF*1000)
        brush(fringe,slit(6),offset)
        brush(split,slit(.75),offset)
    # RGB transmission atlas, linear. Ink density and gilt coverage are distinct.
    data=np.empty((ART_H,ART_W,4),dtype=np.float32)
    for i,(paper_c,gold_c,ink_c,repair_c) in enumerate(zip(
            (1.,.013+.097*heat**2+.019*warp+.026*fog,.004+.005*heat),
            (.79,.378,.069),(.006,.002,.002),(.19,.021,.008))):
        c=paper_c*light
        c+=gilt*(gold_c*(.56+.26*light+.16*grit+.07*wick)-c)
        c+=ink*(ink_c*(.92+.7*light+.38*pulp)-c)
        c+=patch*(repair_c*(.37+.5*light+.10*grit+.39*repair_spots+.23*warp)-c)
        c*=1.-.78*gum
        c+=fringe*(.68+.22*pulp)*((.34,.036,.006)[i]-c)
        c+=split*clip(.98+.09*grit)*((1.,.51,.163)[i]-c)
        data[:,:,i]=clip(c)
    data[:,:,3]=1
    def atlas(name):
        art=bpy.data.images.new('LIFE_'+name,width=ART_W,height=ART_H,alpha=False,float_buffer=False)
        art.colorspace_settings.name='Non-Color'
        art.pixels.foreach_set(data.ravel())
        art.update()
        art.pack()
        return art
    transmission=atlas('\u9762 • wax and soot')  # Wax and soot on the noodle sign
    # Interleaved metal coverage, pulp relief, and surface roughness.
    data[:,:,0]=.82*gilt*(1.-patch)
    data[:,:,1]=clip(.36+.12*grit+.08*silk+.13*pulp+.17*gilt+.22*patch-.23*lines)
    data[:,:,2]=clip(.65+.082*grit+.065*warp-.32*gilt-.22*runoff-.14*patch-.17*ink)
    return transmission,atlas('Pulp • leaf • shellac')

# Lantern shell, hoops, hardware, mending and ornaments

def shape(a,t,lift=0):
    # Local buckling from being collapsed at closing time.
    k=(t+1)*.5*RIBS
    s=.5-.5*cos(tau*k)
    r=B.LANTERN_R*sqrt(1-.81*t*t)
    r-=.0028*s
    r+=.0015*cos(3*a+t*3)+.0007*sin(8*a+t*5)+.0005*sin(33*a+t*2)
    r-=.0012*(.5+.5*cos(a*STAYS))
    z=HALF*t+.0013*sin(2*a+5*t)+.00047*cos(6*a+k*.4)+.00045*sin(a*12+2*t)
    for p,m,sign in ((3,-.257,1),(4,-.289,1),(9,.85,-1),(13,-1.17,1),(22,.97,-1),(29,-.41,-1),(30,-.407,1),(33,.72,1)):
        if abs(p-k)<2:
            w=exp(-2*(p-k)**2-32*(a-m)**2)
            z+=sign*.00445*w
            r-=.0091*w
    return polar(r+lift,a,z)

def paper(body):
    m=basic('EMIT_Lantern',(.45,.05,.024))
    p=craft.principled(m)
    nt=m.node_tree
    tex=nt.nodes.new('ShaderNodeTexImage')
    layers=nt.nodes.new('ShaderNodeTexImage')
    tex.image,layers.image=artwork()
    tex.label='Painted paper transmission'
    layers.label='Gold, pulp, roughness'
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(layers.outputs[0],xyz.inputs[0])
    metal,pulp,rough=xyz.outputs
    nt.links.new(craft._mix_color(nt,metal,tex.outputs[0],(.84,.452,.095)),p.inputs['Base Color'])
    nt.links.new(metal,p.inputs['Metallic'])
    view=nt.nodes.new('ShaderNodeLayerWeight')
    view.inputs['Blend'].default_value=.4
    transmit=craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',view.outputs['Facing'],.84))
    nt.links.new(craft._mix_color(nt,transmit,(.015,.002,.001),tex.outputs[0]),p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value=PAPER_STRENGTH
    m.cycles.emission_sampling='NONE'
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00053
    bump.inputs['Strength'].default_value=.46
    nt.links.new(pulp,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    nt.links.new(rough,p.inputs['Roughness'])
    v=[]; f=[]; uv=[]
    rows=RIBS*7
    for j in range(rows+1):
        for i in range(SEGMENTS):
            v.append(shape(tau*i/SEGMENTS-pi,2*j/rows-1))
            if j<rows:
                uv.extend(((i/SEGMENTS,j/rows),((i+1)/SEGMENTS,j/rows),((i+1)/SEGMENTS,(j+1)/rows),(i/SEGMENTS,(j+1)/rows)))
    joinrings(f,SEGMENTS,0,rows+1)
    skin=mesh('Pleated paper',v,f,m,parent=body)
    layer=skin.data.uv_layers.new(name='LIFE_Hoops')
    layer.data.foreach_set('uv',np.asarray(uv,dtype=np.float32).ravel())
    skin.visible_shadow=False

def stays_and_repairs(body):
    # Twelve longitudinal split-cane members; short protruding stitches over patches.
    cane=basic('Bamboo oxidised',(.255,.071,.018),.67,variation=True)
    thread=basic('Flax through wax',(.64,.365,.149),.73,variation=True)
    tar=basic('Blackened cotton',(.028,.012,.007),.72,variation=True)
    # Torn fibres curl outward, exposing the bright core of each split.
    curled=Strands()
    for a,t,span,bias in TEARS:
        for sign in (-1,1):
            pts=[]
            for j in range(11):
                q=j/10-.5
                b=t+bias*q+sign*.012*(1.-2*abs(q))+.002*sin(j*2.)
                pts.append(shape(a+q*span,b,.0031*(1-4*q*q)))
            curled.line(pts,.00114 if sign==1 else .00083,5)
            for j in (1,4,9):
                x,y,z=pts[j]
                curled.line([(x,y,z),(x+.002,y-.003,z+.001*sign),
                            (x+.004,y-.004,z+.005*sign)],[.00095,.00086,.00028],4)
    curled.send('Lifting fibres',thread,body).visible_shadow=False
    poles=Strands()
    for i in range(STAYS):
        a=tau*(i+.5)/STAYS-pi
        poles.line([shape(a,k/(2*RIBS)-1,-.00182) for k in range(4*RIBS+1)],.0016,4)
    poles.send('Cane stays',cane,body).visible_shadow=False
    pins=[Strands(),Strands()]
    for i,(a,t,w,h,tilt) in enumerate(MENDS):
        def pos(u,v,lift):
            return shape(a+u*cos(tilt)-v*sin(tilt),t+u*sin(tilt)+v*cos(tilt),lift)
        for k in range(STITCHES):
            u=(k/STITCHES-.4)*.896*w
            v=h*.42+.004*cos(5*k+i)
            pins[i%2].line([pos(u-.012,v-.022,-.001),pos(u-.005,v-.008,.0013),
                            pos(u+.003,v+.008,.0019),pos(u+.008,v+.023,-.001)],.00167,6)
        pins[i%2].line([pos(-w*.36,h*.41,0),pos(-w*.40,h*.42,.003),pos(-w*.449,h*.36,.003),
                        pos(-w*.448,h*.22,.001),pos(-w*.36,h*.41,.002),pos(-w*.41,h*.13,.004)],.001,5)
    for paths,mat in zip(pins,[thread,tar]):
        paths.send('Repair stitches',mat,body).visible_shadow=False

def peeling(body):
    """Lifted corners on the glued-on scraps. Short staples are already in the
    paper above them. The adhesive has let go along the lower edge."""
    m=basic('EMIT_Oiled scraps',(.39,.063,.021),.53,variation=True)
    p=craft.principled(m)
    p.inputs['Emission Strength'].default_value=1.26
    m.cycles.emission_sampling='NONE'
    nt=m.node_tree
    tint=nt.nodes.new('ShaderNodeVertexColor')
    tint.layer_name='LIFE_Fade'
    nt.links.new(tint.outputs['Color'],p.inputs['Emission Color'])
    rng=random.Random(PAPER_SEED+17)
    for i,(a,t,w,h,tilt) in enumerate(MENDS):
        if i not in (0,1,3,5,6):continue
        verts=[]; faces=[];colors=[];tips=[]
        n=17
        for j in range(9):
            q=j/8
            for k in range(n):
                p=k/(n-1)
                reach=.61+.28*cos(p*6+.7*i)
                u=w*(-.51+.78*p)
                v=h*(-.47+(.23+.27*p)*q)+.0017*rng.uniform(-1,1)
                strength=(1-q)**2.3*(1-.77*p)
                v+=strength*.011*sin(k*2.8+i)
                lift=.00062+.009*strength*reach
                alpha=a+u*cos(tilt)-v*sin(tilt)
                beta=t+u*sin(tilt)+v*cos(tilt)
                verts.append(shape(alpha,beta,lift))
                tips.append(shape(alpha,beta,lift+.0052*strength))
                fade=(1.-q)**5
                col=(.154+.48*fade,.022+.26*fade,.006+.067*fade)
                colors.append((*[x*rng.uniform(.87,1.09) for x in col],1))
        joinrings(faces,n,0,9,False)
        patch=mesh('Loose rice paper',verts,faces,m,parent=body)
        patch.visible_shadow=False
        attr=patch.data.color_attributes.new('LIFE_Fade','FLOAT_COLOR','POINT')
        attr.data.foreach_set('color',np.array(colors,dtype=np.float32).ravel())
        patch.shape_key_add(name='LIFE_Glued')
        tip=patch.shape_key_add(name='LIFE_Loose corner')
        tip.data.foreach_set('co',np.array(tips,dtype=np.float32).ravel())
        for f in range(-3,124,2):
            gust=.5+.5*cos(tau*(f+i-35)/60)
            key(tip,f,value=.18+.46*gust+(.09+.08*gust)*sin(tau*(f+3*i)/11)+.063*sin(.887*f))
        patch.data.shape_keys.name='LIFE_Tear'
        patch.data.shape_keys.animation_data.action.name='LIFE_Loose end'
        hem=patch.modifiers.new('LIFE_Fold','SOLIDIFY')
        hem.thickness=.00048

def damp_hardware(body,m):
    # A worn lamp: a few nickel tacks that do not match, and stranded beads on
    # the downturned lower flange. Some have merged around the rivets.
    nickel=basic('Nickel plate',(.382,.39,.318),.27,.82,True)
    iron=basic('Oxide',(.146,.067,.031),.47,.42,True)
    steel=Strands()
    tarnish=Strands()
    slots=Strands()
    rng=random.Random(PAPER_SEED+19)
    for s in (1,-1):
        for i in range(STUDS):
            a=tau*(i+.43)/STUDS+rng.uniform(-.028,.028)
            z=s*(HALF+rng.uniform(-.001,.001))
            mat=steel if (i+2*s)%5 in (0,1) else tarnish
            mat.line([polar(r,a,z) for r in (.09,.094,.095,.096,.0965)],
                     [.00197,.00276,.00264,.00212,.00143],n=9)
            if i%3:
                slots.line([polar(.09646,a+u,z+u*.024) for u in (-.019,.019)],.00045,4)
    steel.send('Replacement studs',nickel,body)
    tarnish.send('Copper studs',iron,body)
    slots.send('Slots',iron,body)
    profile=[(.001,-1.04),(.64,-.86),(.964,-.54),(1.,-.20),(.77,.14),(.65,.35),(.98,.66),(.001,.78)]
    for i in range(LIP_BEADS):
        a=rng.uniform(-1.6,1.7)
        s=rng.uniform(.00092,.0022)
        if i in (1,4,9):
            s*=1.71
        r=rng.uniform(.076,.086)
        y=-HALF-.029
        ob=lathe('Water on brass',profile,m,body,polar(r,a,y),n=9)
        ob.scale=(s*rng.uniform(.83,1.2),s,s*rng.uniform(1.07,1.85))
        ob.visible_shadow=False
        ob.rotation_euler.y=.086*sin(7*a)
        if i in (1,4,9):
            # The larger beads flatten and wobble on the lip as it reverses.
            radius=ob.scale.copy()
            for f in range(-3,125,2):
                stretch=1.+.19*sin(f*.47+2*i)+.12*cos(f*.283+i)
                key(ob,f,scale=(radius.x/sqrt(stretch),radius.y/sqrt(stretch),radius.z*stretch),
                    rotation_euler=(.115*cos(.32*f+i),.11*sin(.31*f+i)-.09*cos(.11*f),a))


def pierced(body,metal,s):
    # An annular strip punched before rolling. Eight vertices on each aperture,
    # two sides, with turned edges inside the slots.
    v=[]; faces=[]
    n=VENTS
    zc=s*(HALF+.0138)
    for j in range(n):
        start=len(v)
        for r in (.085,.0867):
            for outer in [True,False]:
                for i in range(8):
                    q=i*tau/8
                    if outer:
                        aa=round(cos(q)); zz=round(sin(q))
                    else:
                        aa=cos(q)*(.56 if j%3 else .28)*(.95+.115*sin(7*j+s)+.047*sin(4*q+j))
                        aa+=.043*cos(17*j)*sin(q)
                        zz=sin(q)*(.73 if j%3 else .80)*(.93+.124*cos(11*j+s))+.067*sin(5*j+s)
                    v.append(polar(r,tau*(j+aa*.5)/n,zc+.009*zz))
        for i in range(8):
            a=start+i; b=start+(i+1)%8
            faces.extend([(b,a,a+8,b+8),(a+16,b+16,b+24,a+24),(b+8,a+8,a+24,b+24)])
    mesh('Punched fret strip',v,faces,metal,parent=body,smooth=False)

def collar_repairs(body,brass,bronze,cord):
    # Repaired fretwork. Two narrow hand-cut straps lap over the rolled lip.
    iron=basic('Old tinned strap',(.207,.165,.113),.42,.74,True)
    shell=basic('Grey green crust',(.071,.171,.122),.61,.32,True)
    ironwire,pins,threads,patina=Strands(),Strands(),Strands(),Strands()
    for s,a,width in ((1,-.483,.204),(-1,.776,.239)):
        v=[];f=[]
        for r,dz in ((.094,.000),(.0945,.003),(.089,.008),(.0885,.017),(.09,.025),(.091,.027),(.087,.030),(.082,.0304)):
            for k in range(6):
                q=(k/5-.5)
                v.append(polar(r+.00053*cos(5*k+dz*181),a+q*width+dz*3,s*(HALF+dz-.003*q)))
        joinrings(f,6,0,8,False)
        strap=mesh('Bent strap',v,[q[::s] for q in f],iron,parent=body,smooth=False)
        strap.modifiers.new('LIFE_Thickness','SOLIDIFY').thickness=.0014
        for dz,r in ((.008,.089),(.023,.089)):
            aa=a+dz*3
            pins.line([polar(r+d,aa,s*(HALF+dz)) for d in (-.004,.001,.0028,.0033)],
                       [.002,.0033,.003,.0018],8)
    # Copper repair lacing snakes through a couple of eyelets and ends in a twist.
    for a,s in ((.731,1),(-.753,-1),(-.249,-1)):
        for direction in (-1,1):
            pts=[polar(r,a+direction*k,s*(HALF+z)) for r,k,z in
                 ((.081,.015,.014),(.09,.021,.016),(.092,.022,.023),
                  (.092,.019,.029),(.085,.012,.032),(.081,0,.031),(.079,0,.029))]
            ironwire.line(pts,.00133,6)
        threads.line([polar(r,a+u,s*(HALF+z)) for r,u,z in
                  ((.081,0,.013),(.091,-.006,.012),(.095,-.016,.020),
                   (.097,.021,.018),(.096,.089,.012),(.095,.151,.011),
                   (.09,.236,.012),(.082,.244,.014))],.00186,6)
    rng=random.Random(273)
    for i in range(21):
        a=rng.choice([.71,-.48,.183,.955,-.24])+rng.uniform(-.1,.15)
        s=rng.choice([-1,1])
        z=rng.choice([.001,.0025,.027])
        radius=.0936 if z<.01 else .09
        patina.line([polar(radius,a+t*.019,s*(HALF+z+.0007*sin(3*t+i))) for t in range(rng.randint(2,5))],
                     rng.uniform(.00061,.00141),4)
    ironwire.send('Fret binding',iron,body)
    pins.send('Brass buttons',brass,body)
    threads.send('Waxed ties',cord,body)
    patina.send('Oxidised weld',shell,body)
    # Collar tightened with a bent copper pin and a porcelain cable insulator.
    china=basic('Bone porcelain',(.58,.47,.31),.23,variation=True)
    lathe('Porcelain eye',[(.006,.327),(.011,.328),(.012,.331),(.01,.334),
            (.009,.34),(.013,.342),(.013,.346),(.01,.348),(.005,.348)],china,body,n=21)
    clip=Strands()
    clip.line([(-.027,0,.32),(-.018,-.004,.326),(-.011,-.009,.338),(.002,-.011,.338),
               (.016,-.009,.337),(.022,-.007,.332),(.02,.002,.331),(.014,.005,.334),
               (.009,.008,.338),(-.004,.011,.337),(-.018,.009,.326),(-.034,.003,.325)],.0017,6)
    clip.send('Cotter pin',bronze,body)
    # The swing briefly exposes the mouth beneath the lamp. A hand-twisted
    # support cradles the eye of the charm under the rolled edge.
    support=Strands()
    support.ring(.041,-.273,.00147,39,5)
    for j,a in enumerate((.24,1.29,2.29,3.41,4.28,5.37)):
        pts=[polar(r,a+offset,-z) for r,offset,z in (
            (.061,0,.267),(.058,.015,.271),(.042,-.015,.273),
            (.029,.061,.276+.002*sin(j)),(.009,.16,.281),(.006,.31,.286))]
        support.line(pts,.00171 if j%3 else .00209,5)
    support.send('Wire cradle',bronze,body)
    lathe('Pendant ferrule',[(.0038,-.288),(.009,-.287),(.011,-.285),(.01,-.282),
                (.008,-.281),(.007,-.277),(.0037,-.277)],brass,body,n=18)


def collars(body):
    brass=basic('Tarnished gold',(.48,.214,.049),.32,.73,True)
    bronze=basic('Smoking bronze',(.115,.052,.022),.36,.71,True)
    cord=basic('Spun crimson',(.25,.018,.012),.69,variation=True)
    gold=basic('Worn yellow silk',(.64,.343,.077),.48,.18,True)
    black=basic('Rubber sleeve',(.026,.022,.022),.43,variation=True)
    backing=basic('EMIT_Leak through fret',(.44,.056,.012))
    p=craft.principled(backing)
    p.inputs['Emission Color'].default_value=(.96,.159,.04,1)
    p.inputs['Emission Strength'].default_value=.91
    backing.cycles.emission_sampling='NONE'
    wire,rope,fittings,rubber=Strands(),Strands(),Strands(),Strands()
    for s in (-1,1):
        pierced(body,brass,s)
        profile=[(.073,-.011),(.088,-.01),(.092,-.005),(.094,-.003),(.093,.001),(.091,.003),
                 (.087,.006),(.084,.007),(.082,.006),(.081,-.002),(.073,-.011)]
        profile2=[(.084,.021),(.088,.022),(.09,.025),(.089,.028),(.086,.029),(.071,.030),
                  (.059,.025),(.056,.021),(.059,.019),(.066,.021),(.078,.023),(.084,.021)]
        for prof in [profile,profile2]:
            lathe('Turned copper lip',[(r,s*(HALF+dz)) for r,dz in prof[::s]],bronze,body,n=72)
        lathe('Holes alight',[(.079,s*(HALF+.002)),(.079,s*(HALF+.025))][::s],backing,body,n=64).visible_shadow=False
        for dz,r,th in ((0,.093,.00168),(.0044,.089,.0012),(.023,.087,.001),(.028,.088,.00135)):
            wire.ring(r,s*(HALF+dz),th,n=64)
        wire.ring(.059,s*(HALF+.024),.0018)
        for j in range(10):
            a=tau*j/10
            fittings.line([polar(r,a,s*(HALF+.025)) for r in (.068,.077,.084,.09)],.0027)
    collar_repairs(body,brass,bronze,cord)
    # Twisted flex, old binding with one bare copper tail at the top.
    reach=B.LANTERN_HOOK[2]-B.LANTERN[2]
    def flex(t):
        return (.005*sin(2*t*pi),.003*sin(3*t*pi),.228+t*(reach-.231))
    for j in range(2):
        pts=[]
        for k in range(92):
            t=k/91; x,y,z=flex(t)
            a=t*10*tau+pi*j
            pts.append((x+.003*cos(a),y+.003*sin(a),z))
        (rubber if j else rope).line(pts,.00365,n=7)
    for s in (1,-1):
        fittings.line([(s*.078,0,.268),(s*.077,0,.277),(s*.038,-.001,.303),(.001,0,.347)],.00295,8)
        fittings.line([(s*.078,0,-.269),(s*.068,.002,-.281),(.01*s,0,-.287),(0,0,-.284)],.00205,7)
        wire.line([(s*.08,0,-.268),(s*.076,0,-.281),(.039*s,-.003,-.286),(0,0,-.291)],.0013)
    for j,z in enumerate((.335,.361,.443,reach-.022)):
        x,y,_=flex((z-.228)/(reach-.231))
        pts=[]
        for k in range(91):
            t=k/90
            pts.append((x+.008*cos(t*tau*5),y+.008*sin(t*tau*5),z+.013*t))
        (wire if j%2 else rope).line(pts,.00155,5)
    for i in range(3):
        x,y,z=flex((.34-.228)/(reach-.231))
        rope.line([(x,y,z),(x-.012,.003,z-.007),(-.016,-.002*i,z-.006),
                   (-.024-i*.004,.002,z-.017-.004*i),(-.042+i*.003,.003,z-.024-i*.005)],.00145)
    wire.send('Gilt rims',brass,body)
    rubber.send('Braided flex',black,body)
    fittings.send('Oxidised bail',bronze,body)
    rope.send('Knotted cord',cord,body)
    tassels(body,brass,gold,cord)
    charm(body,brass,bronze,cord)

def charm(body,brass,bronze,cord):
    # A worn perforated cash charm. Its heavier weight hangs back in the gusts.
    # The square hole, two raised rims, rubbed petals and verdigris are modelled.
    pivot=obj('Good luck',None,(0,0,-HALF-.041),body)
    for f in range(-4,125,2):
        sway=-.05*cos(tau*(f-39)/61)+.067*sin(tau*(f+7)/19)
        angle=.19+.56*sin(tau*f/45)+.14*cos(tau*f/23)
        key(pivot,f,rotation_euler=(.071*sin(tau*f/28),sway,angle))
    n=56
    v=[]; faces=[]
    depth=.072
    patina=basic('Old cash',(.163,.121,.045),.4,.69,True)
    nt=patina.node_tree
    p=craft.principled(patina)
    c=p.inputs['Base Color'].links[0].from_socket
    flake=craft._noise(nt,199,detail=4).outputs[0]
    oxide=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',flake,.49),6.7,clamp=True)
    nt.links.new(craft._mix_color(nt,oxide,c,(.029,.122,.092)),p.inputs['Base Color'])
    profile=[(4.3,1.15,1),(4.6,1.5,1),(5.5,1.5,1),(5.8,1.,1),(15,1.,0),
             (15.3,1.52,0),(16.4,1.54,0),(16.88,1.16,0)]
    full=profile+[(r,-y,b) for r,y,b in reversed(profile)]+[profile[0]]
    for radius,y,square in full:
        for k in range(n):
            a=tau*k/n
            fac=1./max(abs(sin(a)),abs(cos(a))) if square else 1.+.009*cos(a*5)
            v.append((.001*fac*radius*cos(a),-.001*y,.001*fac*radius*sin(a)-depth))
    joinrings(faces,n,0,len(full))
    coin=mesh('Square eye token',v,[f[::-1] for f in faces],patina,parent=pivot)
    coin.data.materials.append(brass)
    for face in coin.data.polygons:
        if face.index//n in (1,5,9,13):face.material_index=1
    relief=Strands()
    for s in (-1,1):
        for k in range(8):
            a=k*pi/4
            pts=[]
            for j in range(10):
                t=j*tau/10
                x=.0035*cos(t)+.011
                z=.0025*sin(t)*(.72-.35*cos(t))
                pts.append((x*cos(a)-z*sin(a),.00105*s,x*sin(a)+z*cos(a)-depth))
            relief.line(pts,.00057,4,True)
    relief.send('Stamped petals',brass,pivot)
    tie=Strands()
    for sign in (-1,1):
        tie.line([(0,.002*sign,.001),(.005*sign,.002*sign,-.008),
                  (.001,.002*sign,-.017),(.003*sin(sign),.002*sign,-.024),
                  (.002*sign,.003*sign,-.039),(0,.003*sign,-.048),(0,.003*sign,-.064),
                  (0,.003*sign,-.07),(0,0,-.072)],.00132)
    for z in [-.016,-.036,-.051]:
        for j in range(3):
            tie.ring(.0045,z-.00136*j,.00089,n=14)
    tie.send('Cotton through charm',cord,pivot)
    copper=Strands()
    copper.line([(.005*sin(i*tau/24),.002*cos(i*tau/24),.005*cos(i*tau/24)-.001) for i in range(24)],.00136,6,True)
    copper.send('Suspension ring',bronze,pivot)

def loose_silk(lock,idx,side,length):
    # Lower parts bend after the top has turned. Two independent modes per lock
    # keep the free ends lively without sending any strand through the fascia.
    name='LIFE_Tassel fold %02d'% (side*5+idx)
    lock.shape_key_add(name='LIFE_Rest')
    data=lock.data.shape_keys
    data.name=name
    for direction in (0,1):
        k=lock.shape_key_add(name='LIFE_Breath '+str(direction),from_mix=False)
        k.slider_min=-1.
        for pt in k.data:
            x,y,z=pt.co
            u=min(1.,max(0.,-z/length))
            if direction==0:
                pt.co.x+=.0125*u**2*cos(5.7*u+1.18)
                pt.co.y-=.009*u*sin(pi*u)
            else:
                pt.co.y+=.017*u*u*sin(4.2*u+.62)
                pt.co.x+=.010*u*sin(4.1*u)
        for f in range(-4,125,2):
            phi=idx*.245+side*1.13+direction*1.73
            value=.51*sin(tau*f/(20+4*side)+phi)+.29*sin(tau*f/(12+idx)+phi)
            value+=.17*cos(tau*(f-37)/61)
            key(k,f,value=value)
    data.animation_data.action.name=name+' action'

def ribbon(top,gold,cord):
    # A short torn end of gold-edged scarlet tape lags behind the heavier silk.
    m=basic('Duller damask',(.45,.036,.023),.58,variation=True)
    p=craft.principled(m)
    p.inputs['Sheen Weight'].default_value=.31
    for j in range(2):
        verts=[]; faces=[]
        for k in range(19):
            t=k/18
            angle=.49*sin(8*t+j)-.57+.57*j
            for n in range(7):
                width=(n-3)/6*(.016+.0025*cos(k*.39+j))
                x=-.007-.028*t-.013*sin(t*3.8)-.026*t*j
                y=-.005-.009*sin(5*t+.7*j)-.013*t
                z=-t*(.117-.048*j)+.0011*sin(k*.87+n)
                if k==18:
                    z+=.009*(1.-abs(n-3)/3)+.002*cos(14*n)
                verts.append((x+width*cos(angle),y+width*sin(angle),z))
        joinrings(faces,7,0,19,False)
        ob=mesh('Trailing damask',verts,faces,m,(0,0,-.114),top)
        ob.data.materials.append(gold)
        ob.data.materials.append(cord)
        for face in ob.data.polygons:
            if face.index%6 in (0,5):face.material_index=1
            elif face.index//6 in (14,16):face.material_index=2
        ob.modifiers.new('LIFE_Selvedge','SOLIDIFY').thickness=.00061
        ob.shape_key_add(name='LIFE_Calm')
        bend=ob.shape_key_add(name='LIFE_Flutter')
        bend.slider_min=-1.
        for pt in bend.data:
            x,y,z=pt.co
            t=max(0,-z/(.117-.048*j))
            pt.co.x+=.021*t*t
            pt.co.y+=.018*t*sin(4.9*t+.7*j)
            pt.co.z-=.007*t
        for f in range(-3,125,2):
            gust=cos(tau*(f-38)/61)
            key(bend,f,value=.54*sin(f*.47+j)+.26*cos(.72*f+1.6*j)+.18*gust)
            key(ob,f,rotation_euler=(.12*cos(.13*f+j),.11*sin(.25*f+j)-.156*gust,.16*cos(.28*f+2.1*j)))
        ob.data.shape_keys.name='LIFE_Damask'
        ob.data.shape_keys.animation_data.action.name='LIFE_Ribbon wind'


def tassels(body,brass,gold,cord):
    jade=basic('Chipped jade beads',(.043,.238,.156),.25,.09,True)
    cinnabar=basic('Cinnabar',(.57,.033,.015),.4,.08,True)
    r=random.Random(KNOT_SEED)
    silks=[basic('Silk %d'%j,c,.51,.08,True) for j,c in enumerate((
        (.56,.025,.014),(.34,.008,.011),(.18,.010,.018),(.605,.071,.012),(.62,.218,.045)))]
    for silk in silks:
        p=craft.principled(silk)
        p.inputs['Sheen Weight'].default_value=.22
        p.inputs['Sheen Roughness'].default_value=.47
        p.inputs['Sheen Tint'].default_value=(.74,.25,.11,1)
    # Stagger the fringes. Strings suspended from two separate holes.
    for i,sign in enumerate((-1,1)):
        top=obj('Silk pendant',None,(.059*sign,0,-HALF-.024),body)
        for f in range(-4,126,2):
            x=.094*sin(tau*(f+5*i-3)/31)+.122*cos(tau*(f-49-3*i)/62)+.037*sign
            y=.107*cos(tau*(f+5*i)/37)+.055*sin(tau*(f+2)/25)
            key(top,f,rotation_euler=(y,-x,.32*sin(.18*f+i)))
        band=Strands()
        plait=Strands()
        # Knotted loop, flat diamond knot, three spacer beads.
        plait.line([(0,0,-.037),(-.01,0,-.016),(-.008,0,-.006),(0,0,.003),
                    (.008,0,-.006),(.01,0,-.015),(0,0,-.037),(0,0,-.113)],.0031)
        for j in range(2):
            pts=[]
            for k in range(65):
                a=tau*k/64
                x=.014*sin(2*a+j*pi)
                y=.0037*sin(5*a+j*.35)
                z=-.049+.017*cos(3*a)
                pts.append((x,y,z))
            plait.line(pts,.00202,6)
        for z,rad,mat in [(-.027,.0085,brass),(-.071,.0112,jade if i else cinnabar),
                          (-.088,.006,brass),(-.101,.0118,cord),(-.116,.014,cord)]:
            prof=[(rad*cos(t*pi/10),z+rad*sin(t*pi/10)) for t in range(-5,6)]
            lathe('Bead',prof,mat,top,n=19)
        for z,rad in ((-.093,.008),(-.106,.011),(-.117,.014),(-.127,.012),(-.132,.012)):
            band.ring(rad,z,.0016,n=24)
        for k in range(6):
            plait.ring(.0115,-.119-k*.002,.0013,n=24)
        plait.send('Clover knot',cord,top)
        if not i:
            ribbon(top,gold,cord)
        band.send('Hand tied bands',gold,top)
        # Ribbon by the left bunch and a ring of seed beads on the right.
        braid=Strands()
        for j in range(2):
            loop=[]
            for k in range(36):
                u=tau*k/36
                loop.append((sign*(.011+.012*(1-cos(u))),-.006-.004*sin(2*u+j),
                             -.046+.011*sin(u)+.005*cos(u)+.0028*j))
            braid.line(loop,.00196,5,True)
        braid.send('Loose knot wings',gold if i else cinnabar,top)
        for j in range(3):
            rad=.0056-.001*j
            m=(brass,jade,gold)[(i+j)%3]
            lathe('Seed bead',[(rad*cos(q*pi/6),rad*sin(q*pi/6)) for q in range(-3,4)],m,top,
                 (sign*(.033-.0025*j),-.0075,-.052+.0078*j),n=11)
        for j in range(2):
            tie=Strands()
            pts=[]
            for k in range(39):
                q=k/38
                a=5.7*pi*q+j*3.1
                radius=.0124+.0027*sin(pi*q)
                pts.append((radius*sin(a),-radius*cos(a),-.130+.025*q+.0014*sin(a)))
            tie.line(pts,.0018,5)
            tie.send('Rebound thread',jade if i and j else silks[3-j],top)
        # Curving groups of strands with split ends. Rotate each lock at its binding.
        length=.207-i*.035
        strands=[Strands() for m in silks]
        for j in range(THREADS):
            a=j*2.3999
            rad=.0105*sqrt((j+1)/THREADS)
            taper=r.uniform(.74,1.13)
            l=length*r.uniform(.83,1.05)
            stray=j%5==0
            ax=r.uniform(-.026,.029) if stray else r.uniform(-.008,.008)
            ay=r.uniform(-.018,.028) if stray else r.uniform(-.007,.009)
            pts=[]; widths=[]
            for k in range(14):
                t=k/13
                w=rad*(1+.75*t+.42*sin(pi*t))+.0009*sin(t*7+a)
                pts.append((w*cos(a)+ax*t*t+.006*t*sin(6*t+i*.8+a*.1),
                            w*sin(a)+ay*t*t+.004*t*cos(9*t+a*.7),-l*t))
                widths.append(.00151*taper*(1-.19*t-.53*t**14))
            lock=strands[r.choice([0,0,0,1,1,1,2,2,3,3,4])]
            lock.line(pts,widths,5)
            if stray:
                x,y,z=pts[-1]
                lock.line([pts[-2],(x+.002,y-.003,z),(x+.006,y-.004,z-.006),
                           (x+.005,y-.007,z-r.uniform(.009,.018))],[.00095,.0008,.00065,.0002],4)
        # A few doubled lengths catch on neighbouring strands, making long
        # broken loops. Give the outer threads their own curl and dye history.
        stray_rng=random.Random(KNOT_SEED+154+i)
        for j in range(15):
            angle=(j+.13*i)*2.39996
            extra=1 if j in (0,6,12) else 0
            l=length*stray_rng.uniform(.81,1.015)
            turn=stray_rng.uniform(-.92,.81)
            reach=stray_rng.uniform(.009,.022)
            pts=[]; widths=[]
            for k in range(13):
                q=k/12
                a=angle+q*turn+.14*sin(6.36*q+i)
                radial=.0108+.0105*sin(2.21*q)+reach*q*q
                x=cos(a)*radial+.003*q*sin(7*q+angle)
                y=sin(a)*radial+.004*q*cos(10*q+angle)
                pts.append((x,y,-q*l))
                widths.append(.00139*(1.+.11*sin(7*q+angle)-.67*q**14))
            if extra:
                x,y,z=pts[-1]
                pts.extend([(x+.0028,y-.004,z-.003),(x+.005,y-.007,z+.001),
                            (x+.004,y-.008,z+.014),(x-.002,y-.005,z+.026)])
                widths[-1:]=[.00111,.00103,.00111,.00095,.00043]
            strands[(0,2,0,4,1,3,2,1,3,1,0,1,4,2,3)[j]].line(pts,widths,5)
        for j,(bundle,mat) in enumerate(zip(strands,silks)):
            if not bundle.v: continue
            lock=bundle.send('Untwisting silk',mat,top,(0,0,-.125))
            loose_silk(lock,j,i,length)
            for f in range(-3,126,2):
                gust=.5+.5*cos(tau*(f-38)/61)
                flutter=.027*sin(tau*(f+3*j)/12.8)+.036*cos(tau*(f+4*i)/18)
                wind=.069*cos(tau*(f-41+2*i)/62)+.063*sin(tau*(f+5*i)/30)
                key(lock,f,rotation_euler=(-.105*gust+.057*sin(tau*(f+j)/22)+flutter,
                                           -wind+flutter*.78,.115*sin(.14*f+i)+.057*j))

# Stockpot steam

def steam():
    """Small volume in pot space. A light draft pulls the plume to street right.
    Warp the advected noise before sampling the horizontal density falloff so
    that eddies lift away from the edges instead of sliding up a fixed column.
    """
    a,b=map(Vector,B.STEAM_BOX)
    p=Vector(B.POT)
    v=[(x-p.x,y-p.y,z-p.z) for z in (a.z,b.z) for x,y in
        ((a.x,a.y),(b.x,a.y),(b.x,b.y),(a.x,b.y))]
    f=[(3,2,1,0),(4,5,6,7)]
    joinrings(f,4,0,2)
    m=bpy.data.materials.new('LIFE_Steam')
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    new=lambda id: nt.nodes.new('ShaderNode'+id)
    link=nt.links.new
    mth=lambda op,x,y=None,clip=False: craft._math(nt,op,x,y,clip)
    def mul(x,y):
        return mth('MULTIPLY',x,y)
    def add(x,y):
        return mth('ADD',x,y)
    def sub(x,y):
        return mth('SUBTRACT',x,y)
    def square(x):
        return mul(x,x)
    def vec(x,y,z):
        combine=new('CombineXYZ')
        for sock,item in zip(combine.inputs,(x,y,z)):
            link(item,sock)
        return combine.outputs[0]
    def xyz(v):
        split=new('SeparateXYZ')
        link(v,split.inputs[0])
        return split.outputs
    def saturate(x):
        return mth('MULTIPLY',1,x,True)
    def animate(label,speed,start):
        value=new('Value')
        value.label=label
        sock=value.outputs[0]
        sock.default_value=start
        craft.drift(sock,'default_value',None,speed)
        return sock
    out=new('OutputMaterial')
    scatter=new('VolumeScatter')
    scatter.inputs['Color'].default_value=(.955,.97,1,1)
    scatter.inputs['Anisotropy'].default_value=.36
    link(scatter.outputs[0],out.inputs['Volume'])
    X,Y,Z=xyz(new('TexCoord').outputs['Object'])
    # Mixture of rising speeds, eddies, and a slower gust about every 2.5s.
    time=animate('Steam age',1/24.,0.)
    phase=add(mul(time,tau/2.56),2.75)
    gust=add(.193,mul(.138,mth('COSINE',phase)))
    rise=sub(Z,mul(time,.51))
    cx=add(mul(gust,Z),mul(mul(.092,Z),mth('SINE',add(mul(rise,9.),.92))))
    x=sub(X,cx)
    y=add(Y,mul(.05,Z))
    motion=vec(x,y,mul(rise,.8))
    large=craft._noise(nt,3.1,detail=2.6,coords=motion,dims='4D',rough=.55)
    link(mul(time,.245),large.inputs['W'])
    A,C,D=xyz(large.outputs['Color'])
    warp=add(.24,mul(Z,.78))
    x1=add(x,mul(warp,sub(A,.5)))
    y1=add(y,mul(warp,sub(C,.5)))
    # Three plumes separate along the rim then entrain each other.
    width=add(.254,mul(Z,.157))
    r=mth('SQRT',add(square(x1),square(y1)))
    fall=saturate(mul(1.56,sub(1,mth('DIVIDE',r,width))))
    # Condensation initially traces narrow plumes off opposite sides of the pot.
    # A thin ridge is carried across the column by the hotter updraft.
    divider=add(mul(.054,mth('SINE',mul(15,rise))),mul(.45,sub(C,.5)))
    sx=mth('ABSOLUTE',sub(x1,divider))
    spacing=mul(.148,sub(1,saturate(mul(Z,.71))))
    wedge=saturate(sub(1,mul(11.2,mth('ABSOLUTE',sub(sx,spacing)))))
    # The moving patch at the near side of the simmering surface peels off
    # first. Its narrow concentric curls roll outward and join the two sheets.
    front=add(.087,mul(.063,mth('COSINE',add(mul(rise,13.7),1.79))))
    plume_x=sub(x1,mul(.071,mth('SINE',add(mul(rise,12.4),2.61))))
    plume_y=add(y1,front)
    plume_r=mth('SQRT',add(square(plume_x),square(plume_y)))
    plume_w=add(.034,mul(Z,.125))
    arc=saturate(sub(1,mul(17.5,mth('ABSOLUTE',sub(plume_r,plume_w)))))
    burst=add(.88,mul(.51,mth('SINE',mul(19.1,rise))))
    third=mul(mul(arc,burst),saturate(sub(1.15,mul(Z,1.27))))
    # The trailing edges billow, bend, and thin into the air.
    curl=vec(x1,y1,add(mul(rise,.52),mul(.42,sub(D,.5))))
    billow=craft._noise(nt,6.5,detail=3.1,coords=curl,dims='4D',rough=.538)
    link(add(4.7,mul(time,.38)),billow.inputs['W'])
    n=billow.outputs[0]
    # Gather fine streamers at the rolling interfaces between wisps.
    edge=saturate(sub(1,mul(30,mth('ABSOLUTE',sub(n,.558)))))
    mass=saturate(mul(14,sub(n,.478)))
    stream=add(add(.233,mul(1.08,wedge)),mul(1.19,third))
    body=mul(stream,add(mul(.53,mass),mul(1.21,edge)))
    # The column cools quickly above the rim. Preserve the backlit ridges,
    # opening gaps through the billows in front of the hanging utensils.
    cooler=saturate(mul(4.4,sub(Z,.132)))
    breathing=add(.67,mul(.092,mth('SINE',add(1.5,mul(9.83,rise)))))
    body=mul(body,sub(1,mul(cooler,sub(1,breathing))))
    fade=mul(saturate(mul(Z,34)),saturate(mul(sub(b.z-a.z,Z),1.5)))
    # Let go of the moving tips before they touch the box.
    fade=mul(fade,saturate(mul(15,sub(.452,mth('ABSOLUTE',sub(X,.096))))))
    fade=mul(fade,saturate(mul(18,sub(.374,mth('ABSOLUTE',Y)))))
    density=mul(PLUME_DENSITY*6.8,mul(body,mul(fade,fall)))
    link(density,scatter.inputs['Density'])
    for socket,label in ((rise,'Lift • 0.51 m/s'),(gust,'Wind from left'),(motion,'Rising eddies'),
                         (n,'Curl detail'),(fall,'Feathered core'),(wedge,'Twin rim sources'),(third,'Burst near front'),
                         (edge,'Thin wisps'),(fade,'Edge fade'),(density,'Steam density')):
        socket.node.label=label
        socket.node.use_custom_color=True
        socket.node.color=(.17,.35,.38)
    nt.animation_data.action.name='LIFE_Stock vapour'
    mesh('Hot convection',v,f,m,B.POT,smooth=False)


# Awning runoff and street water

def water():
    m=basic('Rainwater',(.84,.90,.94),.042)
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=.98
    p.inputs['IOR'].default_value=1.334
    p.inputs['Coat Weight'].default_value=.21
    p.inputs['Coat Roughness'].default_value=.045
    # A rippled film picks up the skyline. Let the pavement show between highlights.
    film=basic('Street sheen',(.03,.04,.05),.067)
    nt=film.node_tree
    nt.nodes.remove(craft.principled(film))
    ref=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    ref.inputs['Color'].default_value=(.89,.95,1,1)
    ref.inputs['Roughness'].default_value=.082
    passthru=nt.nodes.new('ShaderNodeBsdfTransparent')
    fresnel=nt.nodes.new('ShaderNodeFresnel')
    fresnel.inputs['IOR'].default_value=1.334
    mix=nt.nodes.new('ShaderNodeMixShader')
    # Fresnel reflection is strongest almost parallel to the road.
    # Weight crest reflections to mask the image of the unperturbed pool below.
    fac=craft._math(nt,'MULTIPLY',fresnel.outputs[0],1.79,clamp=True)
    nt.links.new(fac,mix.inputs[0])
    nt.links.new(passthru.outputs[0],mix.inputs[1])
    nt.links.new(ref.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    return m,film

# Offset in millimetres of each swinging release point at the instant of
# separation, sampled from the sewn hem in the assembled set. These values
# apply to the free drops only. The bead itself follows the sewn binding.
RELEASE_MM={
    11: (0.51, 1.05, 0.91),
    36: (2.78, -2.85, 2.41),
    43: (1.61, -1.65, 1.42),
    67: (-0.31, -3.14, -0.54),
    109: (-0.01, -4.77, -0.56),
    7: (0.23, -0.54, 0.18),
    29: (1.0, -10.17, -0.99),
    57: (-0.32, -3.54, -0.72),
    88: (1.77, -4.19, 1.02),
    101: (1.53, -4.09, 1.0),
    117: (-0.06, -2.41, -0.41),
    2: (0.55, 1.46, 1.01),
    19: (-0.24, -5.63, -1.17),
    49: (0.47, -1.84, 0.18),
    76: (0.06, -2.93, -0.29),
    85: (1.9, -0.1, 1.96),
    114: (0.49, 0.38, 1.02),
    12: (0.01, -1.96, -0.29),
    32: (1.65, -9.24, -0.16),
    53: (0.55, 0.7, 1.01),
    61: (-0.62, -4.93, -1.26),
    82: (1.16, -1.05, 0.98),
    98: (1.62, -6.68, 0.37),
    5: (0.22, -0.55, 0.26),
    28: (1.25, -7.61, 0.0),
    48: (1.13, 1.17, 1.52),
    73: (0.21, -0.91, 0.41),
    94: (2.28, -4.91, 1.49),
    115: (-0.09, -2.8, -0.34),
}

def hanging(m):
    r=random.Random(DRIP_SEED)
    y,z=B.ROOF_Y[0],B.HEM_Z
    hanging_profile=[(.01,-1.04),(.7,-.91),(.99,-.54),(.9,-.12),(.58,.34),(.65,.71),(1.2,.92),(1.5,1.12),(.01,1.25)]
    # Small beads gather around the five low points, one large head per stream.
    for i in range(PENDANTS):
        j=i%len(B.DRIP_X)
        dx=0 if i<len(B.DRIP_X) else r.choice([-1,1])*r.uniform(.009,.12)
        drop=lathe('Held by tension',hanging_profile,m,loc=(B.DRIP_X[j]+dx,y+.001,z),n=10)
        s=r.uniform(.0014,.0033) if dx else r.uniform(.0035,.0045)
        drop.scale=(s*r.uniform(.67,1.24),s,s*r.uniform(1.16,2.16))
        tilt=r.uniform(-.34,.34)
        drop.rotation_euler=(r.uniform(-.28,.21),tilt,r.uniform(-.8,.8))
        drop.visible_shadow=False
        if not dx:
            # Growing bulb, sudden release, tiny recoil before the next drop.
            for f in SHEDDING[j]:
                for t,q,w in ((-4,1.28,.85),(-1,2.14,1),(0,2.76,1.05),(1,.48,.69),(2,.87,.73)):
                    key(drop,f+t,scale=(s*w,s*w,s*q),
                        rotation_euler=(.12*cos(f),tilt*.6-.095*(q-1),tilt))
    profile=[(.001,-1.),(.58,-.92),(.92,-.74),(1.,-.48),(.79,-.08),(.39,.54),(.15,.94),(.001,1.)]
    satellite=[(.001,-1),(.89,-.65),(.99,-.19),(.72,.47),(.24,.93),(.001,1)]
    edge_y,edge_z=y,z
    for j,(edge_x,times) in enumerate(zip(B.DRIP_X,SHEDDING)):
        for k,f in enumerate(times):
            dx,dy,dz=RELEASE_MM.get(f,(0,-1.5,0))
            x,y,z=edge_x+dx*.001,edge_y+dy*.001,edge_z+dz*.001
            ob=lathe('Hemshed',profile,m,n=12)
            ob.visible_shadow=False
            radius=r.uniform(.00316,.00468)
            drift=r.uniform(-.0014,.0015)+.0008*cos(tau*(f-37)/61)
            ob.rotation_euler.y=-drift*19
            double=(k+j*3)%3==0 or (k+j)%5==3
            if double:
                bead=lathe('Pinched off',satellite,m,n=8)
                bead.visible_shadow=False
            for t in range(-1,11):
                dt=t/24
                dz=.5*9.81*dt**2
                ht=radius*(2.32+.83*t)
                fade=min(1,max(0,(z-.01-dz-B.DRIP_FLOOR)/.17)) if t>=0 else 0.
                key(ob,f+t,location=(x+drift*t,y+.001-.0012*t,max(B.DRIP_FLOOR+ht,z-.009-dz)),
                    scale=(radius*fade,radius*fade,ht*fade))
                if double:
                    # Surface tension leaves a much smaller satellite falling just behind.
                    h=z-.007-.5*9.81*((max(0,t-.79))/24)**2
                    q=radius*.54*min(1,max(0,(h-B.DRIP_FLOOR)/.139)) if t>=1 else 0.
                    key(bead,f+t,location=(x+drift*t*.73,y+.001-.00088*t,max(B.DRIP_FLOOR+6*q,h)),
                        scale=(q,q,q*(1.4+.51*t)))
            linear(ob)
            if double:
                linear(bead)
                neck=lathe('Necking',[(.005,0),(.9,.04),(.4,.32),(.28,.62),(.84,.95),(.005,1)],m,n=8)
                neck.visible_shadow=False
                for t,dist,w in ((0,.007,0),(.5,.011,.46),(1.15,.019,.27),(1.6,.03,.19),(1.9,.03,0)):
                    key(neck,f+t,location=(x+drift*t*.4,y+.001,z-dist-.002),
                        scale=(radius*w,radius*w,dist))
                linear(neck)


def wavelet(index,film,origin,f,angle,size):
    # A cross-section with a sharp crest and longer outside shoulder. Drop
    # small sections back below pool level as the wave loses momentum.
    n=84
    v=[]; faces=[]
    profile=((-1.08,-.39),(-.68,.19),(-.3,.79),(-.13,.99),(.11,.97),(.34,.72),(.86,.14),(1.19,-.28))
    for x,h in reversed(profile):
        for k in range(n):
            a=tau*k/n
            r=.188+.012*x+.002*cos(a*5+angle)+.0011*sin(a*13)
            gate=.78+.23*sin(a*3+angle)+.26*cos(a*8)+.19*cos(2*a+index)+.15*sin(21*a+1.7)
            v.append(polar(r,a,.0042*h*max(.02,gate)))
    joinrings(faces,n,0,len(profile))
    ob=mesh('Capillary arc',v,faces,film,origin)
    ob.rotation_euler.z=angle
    ob.visible_shadow=False
    # The little ridges break unevenly when a wave crosses the moving
    # surface. The crest changes profile; the reference frame stays still.
    ob.shape_key_add(name='LIFE_Gather')
    ebb=ob.shape_key_add(name='LIFE_Recede',from_mix=False)
    ebb.slider_min=-1
    for j,pt in enumerate(ebb.data):
        a=(j%n)*tau/n
        u=(j//n)/7
        delta=.0011*cos(a*6+angle)*sin(pi*u)
        pt.co.x+=delta*sin(a)
        pt.co.y-=delta*cos(a)
        pt.co.z*=1.+.39*cos(4*a+angle+index-.87*u)+.31*sin(11*a+2.4*angle+.77*u)
    for t in range(-1,24,2):
        key(ebb,f+t,value=.78*sin(t*.51+angle)+.21*cos(t*1.34+f))
    ob.data.shape_keys.name='LIFE_Broken reflections'
    ob.data.shape_keys.animation_data.action.name='LIFE_Breaking wave'
    for t,w,h,d in ((-1,0,0,-.7),(0,.107,.18,.08),(2,.235,.68,.12),(5,.46,.70,.10),
                    (10,.765,.52,.095),(14,.951,.456,.02),(17,1.015,.29,-.081),
                    (20,1.025,.072,-.38),(21,1.025,.03,-.52),(23,0,0,-.6)):
        key(ob,f+t,scale=(w*size,w*size*.987,h*(1-.132*index)*size),
            location=(origin[0],origin[1],origin[2]+d*.001))
    linear(ob)

def crown(m,x,y,f,r):
    # A glancing catchlight on a beaded splash sheet, gone after 2 frames.
    n=52
    v=[]; faces=[]
    teeth=r.randrange(7,12)
    phi=r.random()*tau
    for rad,h in ((.009,-.0008),(.017,.007),(.022,.015),(.021,.0156),(.014,.006),(.006,-.0007)):
        for k in range(n):
            a=tau*k/n
            peak=max(0,cos(teeth*a+phi+.32*sin(4*a)))
            v.append(polar(rad*(1+.075*cos(7*a)+.044*sin(11*a+phi)),a,
                           h*(.68+.73*peak**2+.22*sin(3*a-phi)+.37*cos(2*a))))
    joinrings(faces,n,0,6)
    sheet=mesh('Dimple rim',v,faces,m,(x,y,B.WATER_Z))
    sheet.visible_shadow=False
    for t,w,h in ((-.45,0,0),(0,.72,.47),(.6,1,1),(1.25,1.21,.51),(2.,1.5,.05),(2.25,0,0)):
        key(sheet,f+t,scale=(w,w*.973,h))
    linear(sheet)


def impact(m,film,x,y,f,r):
    z=B.WATER_Z
    crown(m,x,y,f,r)
    # Use most of the allowed height. The streak sweeps about half a frame
    # of travel, narrowing with speed, and reaches the impact at subframe -0.12.
    fast=[(.001,-1.),(.65,-.89),(.91,-.52),(.83,.13),(.36,.81),(.001,1.)]
    ob=lathe('From the wires',fast,m,n=8)
    ob.visible_shadow=False
    u=r.uniform(-.002,.003)
    radius=r.uniform(.0024,.0038)
    for t in [*range(-13,0),-.16,0]:
        fade=min(1,max(0,(t+13)/2)) if t<0 else 0
        ht=min(.023+.0036*(t+13),-.29*t)
        key(ob,f+t,location=(x+u*t,y,z+max(0,-.302*t-4.9*(t/24)**2)),scale=(radius*fade,radius*fade,ht*fade))
    linear(ob)
    jet=lathe('Upturned splash',[(.023,-.001),(.013,.005),(.0077,.012),(.0054,.021),
             (.0038,.038),(.0038,.046),(.0051,.051),(.0045,.054),(.0001,.056)],m,loc=(x,y,z),n=10)
    jet.visible_shadow=False
    # Lean only the free surface. Keep the foot entirely within the film.
    lean=r.uniform(-.22,.22)
    for v in jet.data.vertices:
        h=max(0,v.co.z)
        v.co.x+=lean*h*(h/.056)**.63
        v.co.y+=.031*h*sin(27*f)
    jet.data.update()
    for t,w,h in ((-.25,0,0),(0,1.4,.12),(1,.93,.78),(2,.7,1),(3,.75,.67),(5,1.3,.12),(6,0,0)):
        key(jet,f+t,scale=(w,w,h))
    linear(jet)
    ejecta=[]
    for i in range(SPECKS):
        bead=lathe('Kicked up',[(.03,-1),(.81,-.62),(1,.14),(.74,.77),(.03,1)],m,n=6)
        bead.visible_shadow=False
        a=tau*(i+r.random())/SPECKS
        vz=r.uniform(.49,1.14)
        speed=r.uniform(.12,.78)
        s=r.uniform(.00131,.0032)
        if .039<speed*vz/4.905<.111:
            ejecta.append((s,speed*sin(a),-speed*cos(a),vz))
        for t in range(7):
            dt=t/24
            h=vz*dt-4.905*dt*dt
            dx=speed*dt
            rad=s if h>s else 0
            key(bead,f+t,location=(x+dx*sin(a),y-dx*cos(a),z+max(h,0)),scale=(rad,rad,rad*(1+.7*abs(vz-9.81*dt))))
        linear(bead)
    if ejecta and f in (2,35,57,90,21,49,95,12,53,81,27,45,54,82,108):
        returns_to_pool(m,film,max(ejecta)[1:],x,y,f,random.Random(f+654))

def returns_to_pool(m,film,jet,x,y,f,rng):
    # An ejected bead re-enters at a tangent. Two low ringlets, a quarter the
    # size of the original wave train, intersect it; their edges sink first.
    vx,vy,vz=jet
    dt=vz/4.905
    cx=x+vx*dt
    cy=y+vy*dt
    when=f+dt*24
    phase=rng.random()*tau
    size=rng.uniform(.046,.068)
    for order in range(2):
        n=42
        v=[]; faces=[]
        for radius,h in ((1.164,-.13),(1.067,.83),(1.,1.),(.916,.71),(.831,-.22)):
            for i in range(n):
                a=tau*i/n
                gain=.72+.19*cos(a*4+phase)+.31*sin(9*a+order)
                rr=size*radius*(1+.015*sin(a*7+phase))
                v.append(polar(rr,a,h*.0018*gain))
        joinrings(faces,n,0,5)
        wave=mesh('Returning wave',v,faces,film,(cx,cy,B.WATER_Z))
        wave.visible_shadow=False
        wave.rotation_euler.z=phase+.375*order
        for t,w,h,z in ((-.25,0,0,-.0006),(0,.13,.29,.00001),(1.7,.38,.98,.00012),
                 (4,.77,.58,.00005),(7.,.97,.32,-.00008),(9,1.,.10,-.00034),(10,0,0,-.0004)):
            key(wave,when+t+order*1.53,location=(cx,cy,B.WATER_Z+z),
                scale=(w,w*.982,h*(1-.46*order)))
        linear(wave)
    # The dimple traps a small air lens on its return. It drifts and pops.
    dx,dy=rng.uniform(-.014,.014),rng.uniform(-.012,.012)
    for j in range(rng.choice((1,1,2))):
        z=B.WATER_Z-.00051
        ob=lathe('Caught air',[(.65,-.18),(1.,-.019),(.89,.28),(.58,.61),(.001,.745)],m,n=10)
        ob.visible_shadow=False
        radius=rng.uniform(.00345,.00574)*(.69 if j else 1.)
        t=when+rng.uniform(.51,1.06)
        life=rng.uniform(6,14)
        for delay,w,h in ((-.4,0,0),(0,.79,.55),(.73,1,1.27),(1.7,.88,.82),
                          (life-.61,.78,.74),(life,.93,.41),(life+.33,0,0)):
            key(ob,t+delay,location=(cx+j*.008+dx*delay/life,cy+.004*j+dy*delay/life,z),
                 scale=(w*radius,.96*w*radius,h*radius))
        linear(ob)

def street(m,film):
    r=random.Random(STREET_SEED)
    for (cx,cy),times in zip(B.RING_SITES,IMPACT_TIMES):
        for f in times:
            x=cx+r.uniform(-.012,.012)
            y=cy+r.uniform(-.012,.012)
            if f>-6:
                impact(m,film,x,y,f,r)
            size=r.uniform(.93,1.0)*B.RING_CLEAR/.23
            a=r.random()*tau
            for i in range(FRONTS):
                wavelet(i,film,(x,y,B.WATER_Z),f+2*i,a+.37*i,size*(1-.1*i))

# Nocturnal visitors

def moth_wing(parent,materials,i,sign,r):
    # Millimetres here. A chipped trailing fringe and two bands of scales.
    fore=[(.4,2.9),(3,5.4),(6.9,7.4),(12,8.2),(15.2,7.6),(14.9,5.8),
          (14.2,4.1),(13.8,3.7),(13.7,2.8),(12.2,.1),(11.5,.2),
          (11.5,-.9),(10,-1.4),(9.6,-2.3),(8,-2.0),(5,-1.9),(.4,.1)]
    hind=[(1,1.1),(10,.3),(10.6,-2.1),(9.1,-5.5),(7.4,-6.2),(6.7,-6.1),
          (6.2,-6.8),(4.8,-7.5),(2.6,-6.9),(2.5,-5.8),(.9,-1.)]
    v=[]; f=[]; mi=[]
    stretch=r.uniform(.956,1.044)*(.85+.074*(i%5))
    for k,outline in enumerate((fore,hind)):
        outer=[]
        for j,(x,y) in enumerate(outline):
            fray=(r.uniform(-.89,.15) if j>=6 and (i+sign)%3 else 0)
            outer.append((x+fray,y*stretch-.8*k))
        start=len(v); n=len(outer)
        for radius in (.005,.48,.6,.72,.88,.93,1.):
            for j,(xx,yy) in enumerate(outer):
                x=6+(xx-6)*radius
                y=(3-6*k)+(yy-(3-6*k))*radius
                z=.58*sin(radius*pi)-x*.08+.47*cos(.8*y)+.33*k
                v.append((sign*x*.001,y*.001,z*.001))
        joinrings(f,n,start,7)
        for j in range(6):
            mi.extend([1 if (j==1 and s%6!=2 or j==4) else 2 if (j==5 or s%5==1) else 0 for s in range(n)])
    if sign<0:
        f=[quad[::-1] for quad in f]
    ob=mesh('Torn wing',v,f,materials[0],parent=parent)
    for m in materials[1:]:
        ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',mi)
    ob.visible_shadow=False
    return ob

def moth_marks(wing,sign,light,dark):
    # On the larger visitors the dark and pale discal marks still resolve to
    # a few pixels, and alternately catch the bulb as the wings close.
    v=[]; f=[]; mats=[]
    for k,(x,y,rx,ry) in enumerate(((9.4,3.6,2.10,1.51),(6.7,-3.9,1.22,1.14))):
        for s in (1,-1):
            start=len(v)
            for r in (.01,.49,.83,1.):
                for j in range(12):
                    a=j*tau/12
                    u=x+r*rx*cos(a)-r*ry*.23*sin(a)
                    q=y+r*ry*sin(a)
                    z=.48-.08*u+.47*cos(.8*q)+.33*k+.169*s
                    v.append((u*.001*sign,q*.001,z*.001))
            joinrings(f,12,start,4)
            mats.extend([0]*12+[1]*12+[0]*12)
    ob=mesh('Discal fleck',v,f,light,parent=wing)
    ob.data.materials.append(dark)
    ob.data.polygons.foreach_set('material_index',mats)
    ob.visible_shadow=False


def shade_visitors(p,wings,i,shade,phase):
    """A resting moth clings to the top strap. Three smaller ones dart
    near the paper. Their movement and that of the lamp are baked separately."""
    k=i-INSECTS
    if k==0:
        p.parent=shade
        p.location=polar(.0934,-.478,HALF+.013)
        for f in range(-4,126,2):
            blink=exp(-((f-44)/2.7)**2)+exp(-((f-89)/3.2)**2)
            key(p,f,rotation_euler=(pi/2+.018*sin(f*.235),-.29-.14*blink,-.478))
            for wing,sign in zip(wings,(-1,1)):
                wing.rotation_euler.y=sign*(-.45-.1*cos(f*.21)+.68*blink)
                wing.keyframe_insert('rotation_euler',index=1,frame=f)
        return
    def flight(f):
        # Keep the thin flight paths just outside the moving lantern and its
        # hardware. Ease off the farthest parts of their orbits as it swings.
        from mathutils import Euler
        x,y,twist=swing(f)
        rot=Euler((y,-x,0),'YXZ').to_matrix()
        center=rot@Vector((0.,0.,-.52))
        if k==1:
            a=-.68+.89*sin(.091*f+.39)+.17*cos(.32*f)
            z=.112+.089*sin(.164*f+2)+.026*cos(f*.27)
        elif k==2:
            a=1.72+.74*sin(.124*f+3.3)+.072*cos(.48*f)
            z=.015+.143*sin(.118*f+.72)+.018*sin(.287*f)
        else:
            a=.25+.61*cos(.139*f+1.18)+.1*cos(.344*f)
            z=-.115+.097*sin(.17*f+1.45)+.014*sin(.382*f)
        radius=.266+.024*cos(.216*f+phase)+.015*sin(.128*f)-.02*abs(z)/.22
        v=rot@Vector(polar(radius,a,z))
        for d,limit in enumerate((.322,.324)):
            if abs(center[d]+v[d])>limit-.024:
                side=1 if v[d]>0 else -1
                dist=abs(center[d]+v[d])-(limit-.024)
                v[d]=side*(limit-.024+.024*math.tanh(dist/.024))-center[d]
        return Vector(B.LANTERN_HOOK)+center+v
    last=None
    for f in range(-3,125):
        tangent=(flight(f+1)-flight(f-1)).normalized()
        m=tangent.to_track_quat('Y','Z').to_matrix()
        e=m.to_euler('XYZ',last) if last else m.to_euler()
        e[1]+=.41*sin(.24*f+phase)
        key(p,f,location=flight(f),rotation_euler=e)
        last=e.copy()
    linear(p)
    for j in range(-5,370):
        t=j/3
        for wing,sign in zip(wings,(1,-1)):
            wing.rotation_euler.y=sign*(.18+sin(phase+t*(3.31+.25*k)+.58*sin(t*.473)))
            wing.keyframe_insert('rotation_euler',index=1,frame=t)
    for wing in wings:linear(wing)


def insects(shade):
    r=random.Random(MOTH_SEED)
    silk=[]
    for name,col in [('Rice',(.89,.83,.71)),('Oat',(.69,.49,.251)),('Malt',(.34,.18,.071)),('Wing bars',(.12,.061,.032))]:
        m=basic(name,col,.69)
        nt=m.node_tree
        soft=nt.nodes.new('ShaderNodeBsdfTranslucent')
        soft.inputs[0].default_value=(*col,1)
        node=nt.nodes.new('ShaderNodeMixShader')
        node.inputs[0].default_value=.47
        nt.links.new(craft.principled(m).outputs[0],node.inputs[1])
        nt.links.new(soft.outputs[0],node.inputs[2])
        nt.links.new(node.outputs[0],nt.nodes['Material Output'].inputs[0])
        silk.append(m)
    wool=basic('Moth down',(.19,.106,.044),.74,variation=True)
    # Tiny high-value lines on the folded upper edges to catch the swinging lamp.
    guard=basic('Buff wing fringe',(.86,.736,.5),.43)
    guard_bsdf=craft.principled(guard)
    guard_bsdf.inputs['Sheen Weight'].default_value=.32
    guard_bsdf.inputs['Sheen Tint'].default_value=(.82,.73,.52,1)
    # Reserve a corridor for the image of the bulb in the catch basin.
    bulb=np.asarray(B.BULB)
    to_pool=np.asarray(B.HIT)-bulb
    flights=[]
    for i in range(INSECTS+SHADE_MOTHS):
        # Larger miller moths, smaller visitors stay closer to the hot glass.
        p=obj('Wingbeat %02d'%i)
        size=r.uniform(.71,1.21) if i<MILLERS else r.uniform(.23,.59)
        if i==0:
            size=1.53
        size*=1.13 if i<MILLERS else 1.24
        if i>=INSECTS:
            size=(1.18,.79,.87,.54)[i-INSECTS]
        p.scale=(size,size,size)
        body=Strands()
        body.line([(0,-.007,0),(0,-.004,-.0001),(0,-.001,0),(0,.001,0),(0,.003,.0003),(0,.005,.0001)],
                  [.00031,.00125,.00132,.00178,.00158,.001],8)
        for sign in (-1,1):
            body.line([(0,.005,.0002),(.0016*sign,.006,.001),(.003*sign,.009,.0017),(.0036*sign,.012,.0014)],.00022,4)
        if i==0 or i==INSECTS:
            for sign in (-1,1):
                for j in range(3):
                    q=.0029-j*.0027
                    body.line([(.0004*sign,q,.0002),(.0026*sign,q+.0009,-.0003),
                               (.0038*sign,q+.0013,-.0025),(.0056*sign,q+.0021,-.0038)],.00025,4)
        body.send('Antennae',wool,p)
        # Pale margins catch light even on edge. A few visitors are nearly white.
        tone=i%3 if i in (2,4,10,11,13) else 0
        mats=(silk[tone],silk[3 if i not in (0,1,5,9,15,17) else 1],silk[0])
        wings=[moth_wing(p,mats,i,s,r) for s in (-1,1)]
        if i<MILLERS or i==INSECTS:
            for wing,sign in zip(wings,(-1,1)):
                moth_marks(wing,sign,silk[0],silk[3])
                fringe=Strands()
                pts=[]
                for j in (1,2,3,4,5,6,7):
                    pt=wing.data.vertices[17*6+j].co
                    pts.append(tuple(pt))
                fringe.line(pts,[.00021,.00036,.00035,.00041,.00031,.00028,.00016],4)
                for j in (7,8,9,10,11):
                    x,y,z=wing.data.vertices[17*6+j].co
                    fringe.line([(x,y,z),(x+.00048*sign,y-.00095,z+.00043)],[.00029,.00013],3)
                fringe.send('Ragged margin',guard,wing).visible_shadow=False
        if i>=INSECTS:
            shade_visitors(p,wings,i,shade,r.random()*tau)
            continue
        outer=i<MILLERS
        radius=r.uniform(.258,.385) if outer else r.uniform(.203,.294)
        alt=r.uniform(-.082,.071)
        period=r.uniform(66,96)*(1 if i%3 else -1)
        beat=r.uniform(12.8,21.4)
        phase0=r.uniform(0,tau)
        def path(t,phase):
            # Meandering orbit and brief gliding phases. Keep the flight
            # continuously differentiable even very close to the hot glass.
            theta=phase+tau*t/period+.085*sin(t*.206+phase)+.283*sin(t*.069+phase)
            if i in (3,7,9,12):
                # Rock across the hot updraft, turn back, circle again.
                theta=phase+.76*sin(t*.105+phase)+.042*sin(t*.51+phase)+.024*t
            if i==0:
                # A large pale visitor glides across the field and doubles back.
                theta=3.92+.59*math.tanh((t-52)*.046)+.16*sin(t*.103+phase)+.095*sin(.18*t)
            ring=radius*(1+.111*sin(.185*t+phase)+.135*cos(t*.117+2*phase))
            if outer:
                ring+=.137*exp(-((t-17-i*21)/13)**2)
            if i==0:
                ring=.255+.345*exp(-((t-41)/15)**2)+.076*cos(t*.156+phase)
            x=ring*cos(theta)
            y=ring*sin(theta)*.82-.044
            denom=sqrt(x*x+y*y)
            # Soft barrier beyond the bulb and the small swinging cap.
            limit=.176
            eased=.5*(limit+denom+sqrt((denom-limit)**2+.0018))
            z=alt+.087*sin(.178*t+phase)+.024*sin(.4*t+phase)+.023*cos(theta*2)
            if i==0:
                z=.162*sin(.089*t+phase)+.026*sin(.311*t)
            return Vector(B.BULB)+Vector((x*eased/denom,y*eased/denom,z))
        # Reject paths with a near collision, and avoid flocks moving in step.
        best=None
        for trial in range(32):
            phase=phase0+trial*2.4
            track=np.array([tuple(path(t,phase)) for t in range(-3,125)])
            speeds=np.linalg.norm(np.diff(track,axis=0),axis=1)
            clearance=min([.1]+[np.linalg.norm(track-old,axis=1).min() for old in flights])
            u=np.clip((track-bulb)@to_pool/(to_pool@to_pool),0,1)
            pool_gap=np.linalg.norm(track-bulb-u[:,None]*to_pool,axis=1).min()-.018*size
            score=min(.045,clearance)-.4*speeds.max()+min(0.,pool_gap-.114)
            if best is None or score>best[0]:
                best=score,track
            if clearance>.037 and speeds.max()<.049 and pool_gap>.114:
                break
        track=best[1]
        flights.append(track)
        last=None
        for t in range(-2,124):
            v=Vector(track[t+4]-track[t+2]).normalized()
            mat=v.to_track_quat('Y','Z').to_matrix()
            rot=mat.to_euler('XYZ',last) if last else mat.to_euler()
            rot[1]+=.54*sin(.276*t+phase0)+.11*cos(t*.42+phase0)
            last=rot.copy()
            key(p,t,location=track[t+3],rotation_euler=rot)
        linear(p)
        # Key faster than camera fps so motion blur still sees the wing stroke.
        for j in range(-3,370):
            t=j/3
            glide=exp(-((t-28-i*5)/4.5)**2) if i%2==0 else 0
            a=.27+(.94-.72*glide)*sin(phase0+tau*beat*t/24+1.09*sin(t*.57+phase0))
            for w,s in zip(wings,(1,-1)):
                w.rotation_euler.y=a*s
                w.keyframe_insert('rotation_euler',index=1,frame=t)
        for w in wings:
            linear(w)


def shader_layout():
    """Arrange only our node graphs, with the output on the right. Preserve
    node names (and thus f-curve paths) when labeling the plume controls."""
    materials={s.material for ob in group.objects for s in ob.material_slots if s.material}
    for m in materials:
        if not m.use_nodes:continue
        nt=m.node_tree
        columns={}
        source={node:[] for node in nt.nodes}
        for link in nt.links:
            source[link.to_node].append(link.from_node)
        def visit(n,depth):
            if columns.get(n,-1)>=depth:return
            columns[n]=depth
            for child in source[n]:visit(child,depth+1)
        for node in nt.nodes:
            if node.type=='OUTPUT_MATERIAL':visit(node,0)
        y={}
        for node,depth in columns.items():
            dy=y.get(depth,0)
            node.location=(480-depth*328,260-dy)
            node.width=228 if node.type=='TEX_IMAGE' else 185
            node.select=False
            y[depth]=dy+{'BSDF_PRINCIPLED':830,'TEX_IMAGE':415,'TEX_NOISE':495,
                         'MIX':412,'MAPPING':532,'MATH':209}.get(node.type,344)


def build():
    """Entry point called by the stage builder after base.build_base()."""
    global group
    group=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(group)
    _,body=rig()
    paper(body)
    collars(body)
    stays_and_repairs(body)
    headlight()
    steam()
    m,film=water()
    peeling(body)
    damp_hardware(body,m)
    hanging(m)
    street(m,film)
    insects(body)
    shader_layout()
