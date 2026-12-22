"""ROAD, The last drops. World metres, +Y up the lane, +Z up.

build() is the only entry point. Each pass owns a deterministic stream derived
from SEED. Edit the survey, counts and the two gust peaks below. The shot
close-up is in hero_bract(), close_grass(), seed_drops() and the special edge
treatment in stone(). Pools and stormwater animate on material sockets. The
water mesh must remain level in the four RING_SITES discs for LIFE.

Batch emits world-space static meshes. The small moving meshes below are built
at the origin instead. carry() places and keys each. index_ground() only runs
during build. No caches, drivers, handlers or external resources at render.
"""
import math
import random
import bpy
import numpy as np
from math import sin, cos, tau, pi, sqrt, hypot, atan2
from mathutils import Vector

import base
import craft
from base import (ROAD_X, ROAD_Y, ROAD_Z, CURB_Y, WALK_Z, FRONT_Y, LANE_X,
                  LANE_END, WATER_Z, PUDDLES, RING_CLEAR, RING_SITES, S3_WALK_PATCH)

# Survey and pass counts
FRONT_COUNTS=(86,62)
RETURN_COUNT=11
FLAG_COUNTS=(34,24)
LANE_ROWS=44
LANE_POOLS=37
LANE_TRACKS=14
LANE_CRACKS=32
DRAIN_BRICKS=103
POOL_PITCH=.042
WAVE_BASE=.00189
WAVE_GUST=.00334
WIND=((1,.49),(18,.416),(28,.81),(38,1.),(51,.739),(69,.432),(82,.45),
      (93,.97),(101,.886),(116,.58),(120,.51))
SILT_SITES=(-6.8,-4.37,-3.59,-2.82,-1.29,.65,1.92,2.26,5.96,6.51,7.57)
PACK_SITES=((-1.67,-4.366),(6.103,-4.312),(2.02,-4.248),(-3.23,-4.08),(5.637,-6.755))
RINDS=((6.461,-4.457,.32),(6.582,-4.406,1.12),(6.79,-4.267,-.63),
       (6.731,-4.34,1.36),(5.993,-5.373,-.32),(5.912,-5.41,.054),
       (5.825,-7.638,1.24),(-.754,-8.655,-.24))
TIES=((-1.21,-4.334),(6.36,-4.603),(-2.17,-4.379),(.227,-8.576),(6.18,-5.16),(6.54,-4.294))
SEED=19860518
SIDE_DRAIN=.153
REPAIRS=37
SEAMS=25
SCUFFS=14
SATELLITES=45
LEAVES=462
BRACTS=72
GRIT=8500
GROUT_SAND=540
BUTTS=98
CAPS=35
SCRAPS=31
TWIGS=20
SPLINTERS=40
MATCHES=17
WEEDS=52
CRACKS=41
OIL=9
TREADS=16
DAMS=15
MOSS=17
BEDDING=18
GUM=8
C=CURB_Y
Z=ROAD_Z
W=WALK_Z
A,B=LANE_X
L,H=ROAD_X
WALKS=((L,A),(B,H))
M={}
P='ROAD_'
DRAIN_X=(-23.4,-20.22,-17.78,-14.08,-11.5,-7.34,-4.42,-1.22,1.91,6.38,9.41,12.62,16.86,19.73,22.81,25.17)
LIDS=((4.83,-7.89,.338),(-2.67,-5.48,.28),(6.36,-5.52,.219),(-9.76,-7.24,.39),(13,-8,.41),(-1.9,-12.63,.338))
GUTTER_Y=C-.275
KERB_WIDTH=.221
STONES=[]
JOINTS=[]
GT=[]
DRIFTS=((-7.1,.141),(-5.86,.095),(-4.61,.19),(-3.42,.109),(-2.11,.08),(-1.48,.115),
        (-1.01,.082),(-.33,.154),(.65,.128),(1.72,.1),(2.16,.102),(5.94,.11),
        (6.58,.117),(7.29,.147),(8.61,.09))
STONE_FLECKS=[(.151,.123,.094),(.184,.171,.136),(.273,.265,.229),(.086,.069,.057),(.044,.039,.032),
              (.09,.10,.12),(.111,.064,.035),(.222,.135,.098),(.354,.331,.261),(.042,.045,.046)]
LEAF_TONES=[(.29,.103,.026),(.119,.065,.022),(.345,.205,.037),(.14,.13,.027),(.213,.053,.018),
            (.081,.137,.023),(.427,.221,.024),(.062,.076,.016),(.324,.315,.056),(.065,.029,.015)]
PINKS=[(.457,.028,.114),(.61,.049,.143),(.286,.018,.048),(.493,.097,.186)]
DRIFT_AREAS=((-1.95,-6.21),(-.97,-6.03),(.45,-7.01),(1.31,-6.5),(1.99,-6.73),
             (.17,-8.88),(.93,-9.54),(2.32,-9.23),(2.87,-8.92),(4.45,-4.83),(-4.6,-4.66))
SOLE_PATHS=[
    (-1.49,-3.875,1.13),(-1.126,-3.531,.928),(-.735,-3.12,1.496),
    (.77,-3.949,2.06),(.306,-3.639,2.76),(-.185,-3.503,2.59),
    (4.071,-4.138,1.75),(4.091,-3.64,1.43),(3.93,-3.124,1.81),
    (4.12,-2.54,1.54),(3.956,-1.927,1.691),(4.21,-1.311,1.411),
    (4.18,-.669,1.483),(4.43,-.116,1.169),(4.488,.457,1.523)]


# Assembly


def build():
    global col,support
    M.clear()
    col=bpy.data.collections.new('ROAD')
    bpy.context.scene.collection.children.link(col)
    foundation()
    paving()
    ironwork()
    gutters()
    lane_edge()
    access()
    pools()
    stain_materials()
    blacktop_repairs()
    walk_cracks()
    tracks()
    spills()
    offset_bedding()
    service_repairs()
    wetfilm("alley_rain",True)
    alley_wear()
    index_ground()
    sole_prints()
    foot_stains()
    awning_splatter()
    plant_materials()
    leaf_fall()
    bougainvillea()
    weeds()
    moss()
    trash_materials()
    cigarettes()
    crowns()
    wood_fragments()
    papers()
    grit()
    seed_drops()
    hero_bract()
    close_grass()
    flotsam()
    gutters_run()
    citrus()
    straw_ties()
    matchbox()
    runoff_detail()
    seats_detail()
    street_detail()
    street_motion()
    support=None
    organize_nodes()


# Mesh helpers


class Batch:
    """Mesh of static parts. Rings around positive z, counterclockwise."""
    def __init__(self,name):
        self.name=P+name
        self.v=[]; self.f=[]; self.mi=[]; self.keys={}
    def pts(self,vertices):
        k=len(self.v)
        self.v.extend(vertices)
        return list(range(k,len(self.v)))
    def face(self,k,indices):
        self.f.append(indices)
        self.mi.append(self.keys.setdefault(k,len(self.keys)))
    def join(self,k,a,b,closed=True):
        for i in range(0 if closed else 1,len(a)):
            self.face(k,(a[i-1],a[i],b[i],b[i-1]))
    def prism(self,k,xy,lo,hi):
        a=self.pts([(x,y,lo) for x,y in xy])
        b=self.pts([(x,y,hi) for x,y in xy])
        self.face(k,a[::-1]); self.face(k,b); self.join(k,a,b)
    def box(self,k,x0,y0,x1,y1,lo,hi):
        self.prism(k,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],lo,hi)
    def done(self,collection=None,smooth=False):
        if not self.v:return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.keys:me.materials.append(M[k])
        if self.f:me.polygons.foreach_set('material_index',self.mi)
        if smooth:me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        me.update()
        obj=bpy.data.objects.new(self.name,me)
        (col if collection is None else collection).objects.link(obj)
        return obj

def polar(x,y,rad,n=32,angle=0):
    return [(x+rad*cos(tau*i/n+angle),y+rad*sin(tau*i/n+angle)) for i in range(n)]

def xyrotate(x,y,co,ang):
    u,v=co
    return x+u*cos(ang)-v*sin(ang),y+u*sin(ang)+v*cos(ang)

def plank(b,k,x,y,dx,dy,ang,lo,hi):
    b.prism(k,[xyrotate(x,y,(i*dx*.5,j*dy*.5),ang) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],lo,hi)

def profile(b,k,x,y,rz,n=48,a=0,caps=False):
    for idx,(rad,z) in enumerate(rz):
        ring=b.pts([(u,v,z) for u,v in polar(x,y,rad,n,a)])
        if idx:b.join(k,prev,ring)
        elif caps:b.face(k,ring[::-1])
        prev=ring
    if caps:b.face(k,ring)
    return ring

def hole(b,k,x,y,r,lo,hi):
    inner=b.pts([(u,v,hi) for u,v in polar(x,y,r,64)])
    outer=b.pts([(x+r*cos(a)/max(abs(cos(a)),abs(sin(a))),y+r*sin(a)/max(abs(cos(a)),abs(sin(a))),hi) for a in [i*tau/64 for i in range(64)]])
    b.join(k,outer,inner)
    base=b.pts([(u,v,lo) for u,v in polar(x,y,r,64)])
    b.join('sink',inner,base)
    b.face('sink',base)

def torn(r,x,y,u,v,a,n=25,noise=.19,rect=1.):
    p=[]
    phase=r.random()*tau
    for i in range(n):
        t=tau*i/n
        f=r.uniform(1.-noise,1.+noise)+.10*sin(3*t+phase)+.05*cos(7*t)
        p.append(xyrotate(x,y,(u*math.copysign(abs(cos(t))**rect,cos(t))*f,
                                 v*math.copysign(abs(sin(t))**rect,sin(t))*f),a))
    return p

def layer(b,k,xy,z):
    b.face(k,b.pts([(x,y,z) for x,y in xy]))

def ribbon(b,k,points,widths):
    """Variable width strip. Quads ordered upward for paint and cracked stone."""
    for j,(x,y,z) in enumerate(points):
        u,v,_=points[max(j-1,0)]
        a,d,_=points[min(j+1,len(points)-1)]
        t=atan2(d-v,a-u)
        dx=-sin(t)*widths[j]*.5;dy=cos(t)*widths[j]*.5
        cur=b.pts([(x+dx,y+dy,z),(x-dx,y-dy,z)])
        if j:b.join(k,old,cur,False)
        old=cur

def cylinder_between(b,k,p,q,r0,r1,n=6,end=None):
    a=Vector(p);d=Vector(q)
    w=(d-a).normalized()
    u=w.orthogonal().normalized();v=w.cross(u)
    def ring(c,r):
        return b.pts([tuple(c+r*(cos(tau*j/n)*u+sin(tau*j/n)*v)) for j in range(n)])
    first=ring(a,r0);last=ring(d,r1)
    b.join(k,first,last)
    b.face(end or k,first[::-1]); b.face(end or k,last)

def round_cord(b,k,path,w,n=6):
    # Transport a small cord across the pavement, with slight twist.
    for j,p in enumerate(path):
        d=Vector(path[min(j+1,len(path)-1)])-Vector(path[max(0,j-1)])
        d.normalize()
        u=d.cross(Vector((0,0,1))).normalized()
        v=d.cross(u).normalized()
        a=.39*j
        row=b.pts([tuple(Vector(p)+w*(cos(tau*i/n+a)*u+sin(tau*i/n+a)*v)) for i in range(n)])
        if j:b.join(k,prev,row)
        else:b.face(k,row[::-1])
        prev=row
    b.face(k,row)


# Surface helpers and materials


def material(name,color,rough=.4,metal=0):
    m=M[name]=bpy.data.materials.new(P+name)
    m.use_nodes=True
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    m.diffuse_color=(*color,1)
    return m.node_tree,p

def bump(nt,p,height,dist,strength=.65):
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=strength
    b.inputs['Distance'].default_value=dist
    nt.links.new(height,b.inputs['Height'])
    nt.links.new(b.outputs[0],p.inputs['Normal'])
    return b

def mineral_detail(nt,p,pos,color,damp,ht,asphalt,close):
    """Exposed quartz, black inclusions and washed fines. Shared across the stone palette."""
    link=nt.links.new
    N=nt.nodes.new
    def mathop(op,a,b):return craft._math(nt,op,a,b)
    def add(a,b):return mathop('ADD',a,b)
    def mul(a,b):return mathop('MULTIPLY',a,b)
    def contrast(a,mid,s):return craft._math(nt,'MULTIPLY',mathop('SUBTRACT',a,mid),s,True)
    def mix(*args):return craft._mix_color(nt,*args)
    grain=craft._noise(nt,359,2.6,rough=.59).outputs[0]
    cloud=craft._noise(nt,50,3.4,rough=.58).outputs[0]
    stone=N('ShaderNodeTexVoronoi')
    stone.inputs['Scale'].default_value=112 if asphalt else 144 if close else 162
    # Distort the crushed aggregate by a little under a millimetre.
    warp=craft._noise(nt,214,2.9,coords=pos,rough=.54)
    offset=N('ShaderNodeVectorMath')
    offset.operation='SCALE'
    link(warp.outputs['Color'],offset.inputs[0])
    offset.inputs['Scale'].default_value=.0082 if close else .0054
    q=N('ShaderNodeVectorMath')
    q.operation='ADD'
    link(offset.outputs[0],q.inputs[0]); link(pos,q.inputs[1])
    link(q.outputs[0],stone.inputs['Vector'])
    d=add(stone.outputs['Distance'],mul(grain,.52 if close else .82))
    rnd=N('ShaderNodeSeparateColor')
    link(stone.outputs['Color'],rnd.inputs[0])
    d=add(d,mul(rnd.outputs[2],.414))
    islands=contrast(d,.955 if close else .925,-13.8 if close else -10.6)
    tint=contrast(rnd.outputs[1],.21,1.63)
    sparkle=mix(tint,(.022,.018,.015),(.202,.186,.163) if asphalt else (.363,.332,.294))
    mixw=mul(islands,add(.615,mul(-.337,damp)))
    if close:
        # Unpolished chips seated in darker fines on the hero flags.
        mixw=mul(islands,add(.59,mul(-.193,damp)))
        sparkle=mix(tint,(.038,.033,.026),(.212,.191,.154))
        # Broad dapple breaks up the density of exposed chips.
        mixw=mul(mixw,add(.451,mul(.671,contrast(cloud,.408,5.3))))
    col=mix(mixw,color,sparkle)
    col=mix(contrast(grain,.348,-8.3),col,(.027,.024,.019))
    col=mix(mul(contrast(grain,.659,11),.44),col,(.201,.202,.207) if asphalt else (.437,.437,.394))
    col=mix(mul(contrast(cloud,.36,-6.),.42),col,(.084,.059,.042))
    rough=add(mul(grain,.116),add(mul(damp,-.318),.414))
    rough=add(rough,mul(islands,-.032))
    if close:
        rough=add(.366,add(mul(damp,-.25),mul(islands,-.031)))
        p.inputs['Coat Weight'].default_value=.19
        p.inputs['Coat Roughness'].default_value=.119
    link(rough,p.inputs['Roughness'])
    # Height breaks apart at the waterline. Pitting is in the matrix only.
    ht=add(mul(.66,ht),add(mul(.35,grain),mul(.162,islands)))
    b=bump(nt,p,ht,.0035 if asphalt else .00184 if close else .00132)
    link(add(mul(damp,-.54),.821),b.inputs['Strength'])
    if close:
        # The washed patch has a broken margin. The stool has left a splash halo.
        def distance(x,y):
            dn=N('ShaderNodeVectorMath')
            dn.operation='DISTANCE'
            link(pos,dn.inputs[0])
            dn.inputs[1].default_value=(x,y,W)
            return dn.outputs['Value']
        edge=add(mul(cloud,.042),mul(grain,.018))
        patch=contrast(add(distance(.465,-2.948),edge),.177,-156.)
        mark=contrast(add(distance(1.30,-3.63),edge),.327,-55.)
        dark=add(mul(patch,.23),mul(mark,.32))
        col=mix(dark,col,(.016,.014,.012))
    return col

def salt_and_algae(nt,pos,c):
    """Watermarks on vertical stone. Draw a broken, rather than constant tide line."""
    link=nt.links.new
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    def only_z(v):
        sep=nt.nodes.new('ShaderNodeSeparateXYZ')
        link(v,sep.inputs[0]);return sep.outputs['Z']
    def add(a,b):return craft._math(nt,'ADD',a,b)
    def mul(a,b):return craft._math(nt,'MULTIPLY',a,b)
    def mask(a,b,s):return craft._math(nt,'MULTIPLY',add(a,-b),s,True)
    stone=nt.nodes.new('ShaderNodeVectorMath')
    stone.operation='MULTIPLY'
    link(pos,stone.inputs[0]); stone.inputs[1].default_value=(1.,1.,.186)
    trails=craft._noise(nt,29,5,coords=stone.outputs[0],rough=.63).outputs[0]
    tide=craft._noise(nt,7,4,coords=pos,rough=.69).outputs[0]
    vertical=mask(only_z(geo.outputs['Normal']),.83,-5)
    h=add(only_z(pos),add(mul(trails,-.085),mul(tide,-.092)))
    line=mul(vertical,mask(h,-.035,-38.))
    stain=craft._mix_color(nt,mask(trails,.41,6.6),(.029,.022,.017),(.065,.079,.04))
    return craft._mix_color(nt,mul(.76,line),c,stain)

def mineral(name,c,asphalt=False,close=False):
    nt,p=material(name,c,.36)
    mix=lambda *args:craft._mix_color(nt,*args)
    def noise(s,d):return craft._noise(nt,s,d,rough=.63).outputs[0]
    def gain(v,mid,s):return craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',v,mid),s,True)
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    grain=noise(76,2)
    stains=noise(2.1,6)
    damp=gain(stains,.353 if close else .40,5.7)
    quartz=gain(grain,.34,3.5)
    color=mix(quartz,[v*.26 for v in c],[v*1.45 for v in c])
    color=mix(gain(noise(13,5),.31,4.1),[v*.48 for v in c],color)
    color=mix(damp,color,[v*.31 for v in c])
    factor=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',geo.outputs['Random Per Island'],.45),.76)
    val=nt.nodes.new('ShaderNodeHueSaturation')
    if not asphalt:nt.links.new(factor,val.inputs["Value"])

    nt.links.new(val.outputs[0],p.inputs['Base Color'])

    ht=craft._math(nt,'ADD',grain,craft._math(nt,'MULTIPLY',noise(18,4),1.9))
    col=mineral_detail(nt,p,geo.outputs['Position'],color,damp,ht,asphalt,close)
    if not asphalt:col=salt_and_algae(nt,geo.outputs['Position'],col)
    nt.links.new(col,val.inputs['Color'])

def wetfilm(name='rain',run=False):
    """Opaque wet asphalt base and moving capillary normals. Trade reflection for
    exposed grains at low film thickness. All temporal inputs live on sockets."""
    nt,p=material(name,(.036,.034,.031),.054)
    p.inputs['IOR'].default_value=1.354
    def add(a,b):return craft._math(nt,'ADD',a,b)
    def mul(a,b):return craft._math(nt,'MULTIPLY',a,b)
    def contrast(a,mid,s):return craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',a,mid),s,True)
    link=nt.links.new
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    mp=nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value=(.43,3.1,1) if run else (.79,1.68,1)
    link(pos,mp.inputs['Vector'])
    mp.inputs['Rotation'].default_value=(0,0,.016 if run else .08)
    n=craft._noise(nt,7.26 if not run else 13,2.3,coords=mp.outputs[0],dims='4D',rough=.419)
    fine=craft._noise(nt,26.31,1.3,coords=mp.outputs[0],dims='4D',rough=.357)
    undulation=craft._noise(nt,2.15,1.8,coords=mp.outputs[0],dims='4D',rough=.43)
    waves=add(add(n.outputs[0],mul(.124,fine.outputs[0])),mul(2.93,undulation.outputs[0]))
    wet=craft._noise(nt,4.6,5,coords=pos,rough=.606)
    # Traces of wind alternating with flat calms. The roadside trickle runs faster.
    patches=contrast(wet.outputs[0],.331,3.3)
    if not run:
        height=nt.nodes.new('ShaderNodeSeparateXYZ')
        link(pos,height.inputs[0])
        depth=mul(add(height.outputs['Z'],-Z),1/(WATER_Z-Z))
        grit=craft._noise(nt,99,3.0,coords=pos,rough=.631).outputs[0]
        low=add(mul(wet.outputs[0],.631),mul(grit,.873))
        dry=contrast(add(low,mul(-1.,depth)),.063,2.3)
        base=craft._mix_color(nt,grit,(.025,.024,.023),(.059,.056,.05))
        link(craft._mix_color(nt,dry,base,(.068,.061,.054)),p.inputs['Base Color'])
        link(add(.056,add(mul(.034,patches),mul(.312,dry))),p.inputs['Roughness'])
        substrate=bump(nt,p,grit,.00268)
        link(mul(.726,dry),substrate.inputs['Strength'])
        b=bump(nt,p,waves,.0031)
        beat=bump(nt,p,fading_drops(nt,pos,dry),.00091,.74)
        beat.label='Residual wire drips'
        link(substrate.outputs[0],beat.inputs['Normal'])
        link(beat.outputs[0],b.inputs['Normal'])
        link(b.outputs[0],p.inputs['Normal'])
    else:
        b=bump(nt,p,waves,.00279)
    strength=nt.nodes.new('ShaderNodeValue')
    strength.label='Gust response'
    mp.label='Surface drift'
    undulation.label='Broad ripples'
    n.label='Wavelets'
    fine.label='Capillaries'
    b.label='Wind disturbance'
    link(mul(strength.outputs[0],add(.523,mul(.698,patches))),b.inputs['Strength'])
    # The drafts cross the puddles from the west. Height and coarseness peak
    # several frames after the rain canopy responds. Do not move the geometry
    # itself here, as the LIFE ripples are laid directly on the water.
    for frame,amp in WIND:
        for sock,v in ((mp.inputs['Location'],(-frame*(.0059 if not run else .0041),.00086*frame,0)),
                       (n.inputs['W'],.015*frame),(fine.inputs['W'],.024*frame),
                       (undulation.inputs['W'],.0073*frame),(strength.outputs[0],amp),
                       (b.inputs['Distance'],.00292 if run else WAVE_BASE+WAVE_GUST*amp**2)):
            sock.default_value=v
            sock.keyframe_insert('default_value',frame=frame)
    nt.animation_data.action.name=P+name+'_wind'
    # Advection has no pause at the ends of the shot.
    for fc in nt.animation_data.action.fcurves:
        if ('Mapping' in fc.data_path or 'Noise' in fc.data_path or 'ROAD_drop_phase' in fc.data_path):
            for key in fc.keyframe_points:key.interpolation='LINEAR'

def ironwork():
    for k,c,metal in [('rust',(.108,.052,.026),.35),('iron',(.077,.072,.063),.71),('brass',(.234,.119,.044),.65),('scour',(.165,.144,.116),.69)]:
        nt,p=material(k,c,.29,metal)
        craft.vary(M[k],value=.31,rough=.28,scale=18)
        bump(nt,p,craft._noise(nt,198,2).outputs[0],.00063)

def stain_materials():
    for k,c,t in [('sealer',(.027,.025,.024),.214),('cinders',(.055,.042,.031),.41),('split',(.026,.022,.016),.61),
                  ('clay',(.145,.087,.041),.46),('ochre',(.204,.141,.074),.4),('rubber',(.044,.043,.044),.372),
                  ('rubberwet',(.039,.036,.033),.174),('gum',(.264,.239,.179),.56)]:
        nt,p=material(k,c,t)
        craft.vary(M[k],value=.42,rough=.24,scale=12)
        bump(nt,p,craft._noise(nt,104,3).outputs[0],.0023)
    mineral('coldpatch',(.057,.052,.049),True)
    mineral('eroded',(.156,.139,.117),True)
    nt,p=material('oil',(.038,.031,.027),.141)
    p.inputs['IOR'].default_value=1.61
    p.inputs['Thin Film IOR'].default_value=1.29
    oil=craft._noise(nt,9.6,5,rough=.5)
    oil.inputs['Distortion'].default_value=2.8
    nt.links.new(craft._math(nt,'MULTIPLY',oil.outputs[0],1073.),p.inputs['Thin Film Thickness'])
    # The film is broken up by dusty emulsion. Keep the colour restricted
    # to thin fringes of oil so the sky still dominates at grazing angles.
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    tones=ramp.color_ramp
    tones.interpolation='EASE'
    tones.elements[0].position=.29
    tones.elements[0].color=(.037,.035,.029,1)
    tones.elements[1].position=.71
    tones.elements[1].color=(.046,.045,.041,1)
    for x,tint in [(.402,(.052,.039,.041)),(.429,(.067,.043,.078)),
                   (.456,(.033,.071,.073)),(.479,(.041,.042,.039)),
                   (.56,(.04,.034,.026)),(.588,(.088,.064,.035)),
                   (.606,(.059,.04,.071)),(.629,(.034,.047,.059))]:
        tones.elements.new(x).color=(*tint,1)
    nt.links.new(oil.outputs[0],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],p.inputs['Base Color'])
    bump(nt,p,oil.outputs[0],.00097)

def plant_materials():
    for i,c in enumerate(LEAF_TONES+PINKS):
        nt,p=material('leaf'+str(i),c,.296 if i<10 else .349)
        craft.vary(M['leaf'+str(i)],hue=.047,value=.44,rough=.28,scale=46)
        bump(nt,p,craft._noise(nt,204,3).outputs[0],.00044)
        mottled=craft._noise(nt,63,4,rough=.63).outputs[0]
        damaged=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',mottled,.542),6.11,True)
        col0=craft._source(nt,p.inputs['Base Color'])
        nt.links.new(craft._mix_color(nt,damaged,col0,(.136,.051,.022) if i<10 else (.284,.028,.054)),p.inputs['Base Color'])
        p.inputs['Coat Weight'].default_value=.3
        p.inputs['Coat Roughness'].default_value=.109
    for k,c in [('rush',(.083,.149,.025)),('sedge',(.16,.198,.041)),('rib',(.243,.139,.052)),('sprout',(.111,.196,.061)),
                ('lichen',(.06,.072,.018)),('moss',(.071,.114,.032)),('petiole',(.142,.094,.038)),('rosevein',(.336,.077,.066))]:
        nt,p=material(k,c,.34)
        craft.vary(M[k],value=.49,rough=.32,scale=78)
        bump(nt,p,craft._noise(nt,164,3).outputs[0],.00082)

def trash_materials():
    tones={
        'paper':(.416,.348,.248),'seal':(.24,.047,.023),'ticket':(.419,.214,.124),
        'ricepaper':(.46,.417,.353),'filter':(.363,.161,.04),'ash':(.043,.038,.036),
        'match':(.357,.221,.098),'bark':(.098,.049,.023),'ink':(.051,.076,.081),
        'stub':(.247,.191,.134),'wrapper':(.094,.188,.171),'news':(.294,.27,.223),
        'crown':(.31,.035,.018),'jade':(.035,.128,.102),'gold':(.284,.163,.032)}
    for k,c in tones.items():
        metal=k in ('gold','jade','crown')
        nt,p=material(k,c,.28 if metal else .436,.36 if metal else 0)
        craft.vary(M[k],value=.42,rough=.25,scale=86)
        bump(nt,p,craft._noise(nt,257,2).outputs[0],.00041)

def organize_nodes():
    """Leave editable shader graphs, with advection and roughness easy to find."""
    for mat in M.values():
        nt=mat.node_tree
        parents={node:[] for node in nt.nodes}
        for edge in nt.links:
            parents[edge.to_node].append(edge.from_node)
        depth={}
        def walk(node,d):
            if depth.get(node,-1)>=d:return
            depth[node]=d
            for v in parents[node]:walk(v,d+1)
        for node in nt.nodes:
            if node.type=='OUTPUT_MATERIAL':walk(node,0)
        offset={}
        for node,d in depth.items():
            h=offset.get(d,0)
            node.location=(660-294*d,265-h)
            offset[d]=h+{'BSDF_PRINCIPLED':745,'TEX_NOISE':470,'TEX_VORONOI':476,'TEX_IMAGE':396,
                         'NEW_GEOMETRY':395,'MAPPING':546,'VALUE':164,'TEX_COORD':336,'MATH':252}.get(node.type,345)
        for node in nt.nodes:
            if node not in depth:
                node.location=(720,-655)
                node.hide=True


# Road bed, footways and lane


def foundation():
    mineral('bitumen',(.104,.098,.092),True)
    for k,c in [('flags',(.24,.212,.174)),('slate',(.163,.161,.15)),('lime',(.316,.317,.304)),('sand',(.27,.206,.151)),('basalt',(.125,.135,.145)),('replacement',(.314,.273,.23)),('beds',(.079,.068,.048)),('kerb',(.215,.207,.187))]:
        mineral(k,c)
    mineral('wet_flags',(.234,.205,.172),close=True)
    mineral('wet_slate',(.165,.156,.142),close=True)
    material('sink',(.019,.015,.011),.74)
    b=Batch('Carriageway')
    def tar(l,y,h,v):b.box('bitumen',l,y,h,v,Z-.26,Z)
    left=L
    for x,y,r in sorted(LIDS):
        tar(left,ROAD_Y[0],x-r,GUTTER_Y)
        tar(x-r,ROAD_Y[0],x+r,y-r)
        tar(x-r,y+r,x+r,GUTTER_Y)
        hole(b,'bitumen',x,y,r,Z-.24,Z)
        left=x+r
    tar(left,ROAD_Y[0],H,GUTTER_Y)
    b.box('beds',A,GUTTER_Y,B,LANE_END,Z-.245,Z-.008)
    b.box('sink',L,GUTTER_Y,H,FRONT_Y,Z-.292,Z-.092)
    for l,h in WALKS:b.box('beds',l+.006,C+.01,h-.006,FRONT_Y,Z-.16,W-.0075)
    b.done()

def stone(b,r,k,rect,level,depth,turn=False,kerb=False,chip=False):
    """Split chamfer at each corner, worn outward edge and occasional missing flake."""
    x,y,u,v=rect
    if turn:x,y,u,v=y,x,v,u
    rad=r.uniform(.004,.012) if not kerb else r.uniform(.01,.021)
    x+=r.uniform(.001,.006); u-=r.uniform(.001,.006)
    y+=r.uniform(.001,.0045); v-=r.uniform(.001,.0045)
    if kerb:y-=.001
    chips=[r.uniform(.005,.026) if kerb else r.uniform(.003,.019) for _ in range(4)]
    if chip:chips[r.randrange(2)]=r.uniform(.033,.071)
    split=r.uniform(.24,.76)
    # Coherent notching on the two stones either side of the catch basin.
    (ax,ay,_),(bx,by,_)=S3_WALK_PATCH
    close=not turn and not kerb and u>ax-.06 and x<bx+.08 and v>ay and y<by
    if close and k in ('flags','slate'):k='wet_'+k
    def rim(t,drop):
        a=x+t; d=y+t; c=u-t; e=v-t
        aa,ab,ac,ad=[max(.002,q-t*.44) for q in chips]
        p=[(a,d+aa),(a+aa,d)]
        if chip:
            mid=a+(c-a)*split
            cut=(t/rad)**.58
            p.extend([(mid-.064,d+.005*cut),(mid-.04,d+.024*cut),(mid-.017,d+.02*cut),(mid-.004,d+.035*cut),(mid+.037,d+.013*cut),(mid+.069,d)])
        p.extend([(c-ab,d),(c,d+ab),(c,e-ac),(c-ac,e),(a+ad,e),(a,e-ad)])
        if turn:p=[(v,u) for u,v in reversed(p)]
        raw=[(u+r.uniform(-.0009,.0009),v+r.uniform(-.0009,.0009),level-drop) for u,v in p]
        if kerb and not turn and -8<x<8.5:
            rand=random.Random(int(11235*x)+SEED)
            worn=[]
            for i,(a,d,h) in enumerate(raw):
                worn.append((a,d,h))
                if (i==1 and not chip) or (chip and i in range(1,8)):
                    f,g,_=raw[i+1]
                    steps=29 if not chip else 5
                    for m in range(1,steps):
                        j=m/steps
                        # A battered upper lip above a flatter, stained riser.
                        scar=rand.uniform(.0004,.0031)+max(0,sin(33*a+6*j))**5*.0041
                        dh=rand.uniform(-.001,.0013)*min(1,drop/.0035)
                        fall=min(1,drop/.014)
                        worn.append((a+(f-a)*j,d+(g-d)*j+scar*(.015+1.17*t/rad),h+dh+fall*.0023*sin(8*j+a*162)))
            return b.pts(worn)
        if not close:return b.pts(raw)
        rr=random.Random(SEED+int(10000*x+3000*y))
        eroded=[]
        for i,(a,d,h) in enumerate(raw):
            eroded.append((a,d,h))
            f,g,_=raw[(i+1)%len(raw)]
            if i in (1,len(raw)-3):
                count=round((u-x)/.004)
            elif i in (len(raw)-5,len(raw)-1):
                count=round((v-y)/.008)
            else:continue
            if chip and i==1:count=5
            f-=a;g-=d
            mag=hypot(f,g)
            phase=rr.random()*tau
            for m in range(1,count):
                j=m/count
                wear=.0027+.0036*max(0,sin(m*.246+phase))**5+.0049*max(0,cos(m*.077+phase))**7
                # Vary the depth of the chamfer as well as its silhouette.
                wear*=.62+.29*sin(1.02*m+phase)+.154*rr.random()
                depth=wear*(.10+.94*t/rad)
                dh=.31*wear*sin(1.67*m+phase)*min(1,drop/.003)
                eroded.append((a+f*j-g/mag*depth,d+g*j+f/mag*depth,h+dh))
        return b.pts(eroded)
    # All the bedding below -7.5 mm is solid. Leave fully buried
    # side courses off the close flags, keeping the same chamfer above.
    layers=[(0,depth),(0,rad),(.31*rad,.31*rad),(rad,0)]
    if close and rad>.0095:
        start=len(b.v)
        rim(0,depth)  # consume the original random stream for the next flag
        del b.v[start:]
        layers=layers[1:]
    for i,(t,drop) in enumerate(layers):
        row=rim(t,drop)
        if i:b.join(k,prev,row)
        elif kerb:b.face(k,row[::-1])
        prev=row
    b.face(k,row)
    STONES.append((*rect,level,k))

def split_edges(r,l,h,n,jitter=.18):
    step=(h-l)/n
    return [l]+[l+step*(i+r.uniform(-jitter,jitter)) for i in range(1,n)]+[h]

def paving():
    STONES.clear(); JOINTS.clear()
    r=random.Random(SEED+2)
    b=Batch('Bluestone_and_granite')
    kerb=Batch('Battered_nosing')
    n=replaced=chipped=0
    for j,(l,h) in enumerate(WALKS):
        xx=split_edges(r,l,h,FRONT_COUNTS[j],.23)
        for i,(x,u) in enumerate(zip(xx,xx[1:])):
            chip=i%6==1 or (r.random()<.44 and -6<x<7)
            chipped+=chip
            stone(kerb,r,r.choice(['kerb','kerb','slate','flags','lime','basalt']), (x,C,u,C+KERB_WIDTH),W+r.uniform(-.0017,.0014),.203,kerb=True,chip=chip)
            JOINTS.append((x,C+.018,'nose'))
        yy=split_edges(r,C+KERB_WIDTH,FRONT_Y,RETURN_COUNT)
        for i,(y,v) in enumerate(zip(yy,yy[1:])):
            chip=i%5==2
            chipped+=chip
            stone(kerb,r,r.choice(['kerb','slate','kerb','flags']),(h-KERB_WIDTH if not j else l,y,h if not j else l+KERB_WIDTH,v),W+r.uniform(-.0015,.0015),.204,turn=True,kerb=True,chip=chip)
        if j:l+=KERB_WIDTH
        else:h-=KERB_WIDTH
        yy=([C+KERB_WIDTH,-3.423,-2.786,-2.224,-1.669,-1.154,-.588,FRONT_Y] if j==0 else split_edges(r,C+KERB_WIDTH,FRONT_Y,7))
        for row,(y,v) in enumerate(zip(yy,yy[1:])):
            count=FLAG_COUNTS[j]+[2,-1,1,-2,-1,1,0][row]
            xx=split_edges(r,l,h,count,.264)
            k=r.choice(['slate','flags','flags','kerb','slate'])
            for i,(x,u) in enumerate(zip(xx,xx[1:])):
                if r.random()<.18:k=r.choice(['slate','flags','slate','flags','kerb','sand','basalt'])
                replace=n%16==8
                replaced+=replace
                zz=W+r.uniform(-.00155,.0012)
                stone(b,r,'replacement' if replace else k,(x,y,u,v),zz,.068,chip=r.random()<.164)
                JOINTS.append((x,r.uniform(y+.057,v-.057),'flag'))
                n+=1
    kerb.done();b.done()
    print('ROAD flags',n,'replaced',replaced,'chipped kerbs',chipped)
    mineral('setts',(.177,.093,.054))
    alley=Batch('Lane_setts')
    yy=split_edges(r,GUTTER_Y,LANE_END,LANE_ROWS,.19)
    for i,(y,v) in enumerate(zip(yy,yy[1:])):
        xx=split_edges(r,A+SIDE_DRAIN,B-SIDE_DRAIN,r.choice([4,4,5,6]),.26)
        for j,(x,u) in enumerate(zip(xx,xx[1:])):
            k=r.choice(['basalt','slate','kerb','slate','basalt','flags'])
            stone(alley,r,k,(x,y,u,v),Z+r.uniform(-.0016,.0011),.058,chip=r.random()<.29)
    alley.done()

def lane_edge():
    """Inset water courses against the shop walls. Slots open to the bedding."""
    r=random.Random(SEED+27)
    b=Batch('Gulley_bricks')
    w=SIDE_DRAIN
    for side in (0,1):
        x=A if side==0 else B-w
        yy=split_edges(r,GUTTER_Y,LANE_END,DRAIN_BRICKS,.213)
        group='slate'
        for i,(a,d) in enumerate(zip(yy,yy[1:])):
            if i%11==2:group=r.choice(['slate','setts','basalt','slate'])
            k=group if r.random()<.83 else r.choice(['kerb','setts','basalt'])
            z=Z+r.uniform(-.0018,.0008)
            z0=z-.03
            u=x+r.uniform(.001,.003); v=x+w-r.uniform(.002,.005)
            a+=r.uniform(.001,.005);d-=r.uniform(.002,.005)
            # Sometimes the slab is notched, often the gap has closed.
            lower=[(u,a+.005),(u+.007,a),(v-.009,a),(v,a+.006),(v,d-.005),(v-.007,d)]
            if i%3==0:
                lower.extend([(v-.039,d),(v-.043,d-.043),(u+.034,d-.043),(u+.032,d)])
            lower.extend([(u+.006,d),(u,d-.009)])
            high=[(u+.006,a+.012),(u+.015,a+.006),(v-.016,a+.006),(v-.007,a+.013),(v-.006,d-.012),(v-.012,d-.006)]
            if i%3==0:high.extend([(v-.034,d-.006),(v-.036,d-.05),(u+.028,d-.05),(u+.026,d-.006)])
            high.extend([(u+.013,d-.006),(u+.006,d-.016)])
            bottom=b.pts([(p,q,z0) for p,q in lower])
            mid=b.pts([(p,q,z-.006) for p,q in lower])
            upper=b.pts([(p,q,z) for p,q in high])
            b.join(k,bottom,mid);b.join(k,mid,upper);b.face(k,upper)
            if i%3==0:
                b.box('sink',u+.026,d-.055,v-.029,d,Z-.034,Z-.0056)
                plank(b,'iron',x+w*.5,d-.025,.013,.048,0,z-.012,z-.0011)
        # Narrow moving runnels. Body of water is flush with the pavers.
        xx=x+w*.45
        for i in range(213):
            a=GUTTER_Y+(LANE_END-GUTTER_Y)*(i/212)
            s=.016+.014*sin(2.48*a)+r.uniform(.005,.024)
            h=Z+.00104
            row=b.pts([(xx-s,a,Z-.003),(xx-.83*s,a,h),(xx+.96*s,a,h),(xx+1.44*s,a,Z-.003)])
            if i:b.join('current',prev,row,False)
            prev=row
    b.done()

def alley_wear():
    r=random.Random(SEED+28)
    b=Batch('Cross_lane')
    for i in range(LANE_TRACKS):
        # Gravel and traces of handcart traffic left in twin sweeps.
        y=r.uniform(-4.15,10.)
        x=r.choice([3.31,4.87,4.78,5.121])+r.uniform(-.147,.145)
        ang=r.uniform(-.082,.089)
        n=r.randint(14,47)
        path=[];widths=[]
        for j in range(n):
            y+=.079
            x+=ang*.079
            if not A+.22<x<B-.22:break
            path.append((x+.045*sin(1.14*y),y,Z+.00115+i*.000017))
            widths.append(r.uniform(.016,.081)*min(1,j*.317,(n-j)*.184)*(.84+.33*cos(y*9.8+i)))
        ribbon(b,r.choice(['rubberwet','rubberwet','rubber','cinders']),path,widths)
    alley=[s for s in STONES if s[4]<.01 and s[1]<10.91]
    for i,(x,y,u,d,z,k) in enumerate(r.sample(alley,LANE_CRACKS)):
        ax=x+r.uniform(.034,.23)
        q=r.uniform(-.071,.23)
        path=[];widths=[]
        for j in range(17):
            v=j/16
            path.append((ax+v*q+r.uniform(-.027,.026),y+(d-y)*v,z+.00017))
            widths.append(r.uniform(.003,.021))
        ribbon(b,'split',path,widths)
    # The lane stones retain little reflective streaks in the wheel ruts.
    for i in range(LANE_POOLS):
        x=r.uniform(3.84,5.324);y=r.uniform(-4.04,13.64)
        k='alley_rain'
        a=r.uniform(-.31,.23)
        u=r.uniform(.096,.283)
        v=r.uniform(.035,.233)
        xy=torn(r,x,y,u,v,a,34,.193)
        outer=b.pts([(p,q,Z-.0026) for p,q in xy])
        inner=b.pts([(x+(p-x)*.92,y+(q-y)*.92,Z+.00127+i*.000016) for p,q in xy])
        b.join(k,outer,inner);b.face(k,inner)
    b.done()


# Drains and service access


def bolt(b,x,y,z,r=.013):
    profile(b,'rust',x,y,[(r*1.41,z-.003),(r*1.4,z+.0004),(r*1.18,z+.0014)],12,caps=True)
    profile(b,'scour',x,y,[(r,z+.0001),(r,z+.0034),(.77*r,z+.005)],6,x*6+y,True)

def cast_bar(b,x,y,w,d,angle,lo,hi,rad):
    """Three sloping facets turn the wet, foot-polished upper edge."""
    def outline(t,z):
        u=w/2-t;v=d/2-t
        c=min(.27*min(u,v),.00167)
        path=[(-u,-v+c),(-u+c,-v),(u-c,-v),(u,-v+c),(u,v-c),(u-c,v),(-u+c,v),(-u,v-c)]
        return b.pts([(*xyrotate(x,y,p,angle),z) for p in path])
    last=outline(0,lo)
    b.face('rust',last[::-1])
    for k,offset,dz in [('iron',0,1),('iron',.14,.47),('scour',.484,.139),('scour',1,0)]:
        row=outline(rad*offset,hi-dz*rad)
        b.join(k,last,row)
        last=row
    b.face('scour',last)

def grating(b,r,x,y,dx,dy,z,i):
    # Mortised frame, rotting ends and two interrupted courses of cross-bars.
    w=dx*.5; h=dy*.5
    b.box('sink',x-w,y-h,x+w,y+h,Z-.094,z-.044)
    for s in [-1,1]:
        plank(b,'rust',x,y+s*(h-.012),dx,.024,0,Z-.045,z-.001)
        plank(b,'iron',x,y+s*(h-.016),dx-.012,.014,0,z-.005,z)
        plank(b,'iron',x+s*(w-.015),y,.028,dy-.048,0,Z-.045,z)
        for t in [-1,1]:bolt(b,x+s*(w-.019),y+t*(h-.048),z,.008)
    plank(b,'iron',x,y,dx-.04,.019,0,z-.039,z-.0012)
    n=round(dx/.05)
    for j in range(1,n):
        a=x+(dx-.05)*(j/n-.5)
        top=z-r.uniform(.0003,.0023)
        for t in [-1,1]:
            if j==2 and i%4==1 and t==1:continue
            width=r.uniform(.016,.024)
            yaw=r.uniform(-.05,.05)
            if -5<x<7:
                cast_bar(b,a,y+t*h*.46,width,h-.024,yaw,z-.035,top+.00043,.0024)
            else:
                plank(b,'iron',a,y+t*h*.46,width,h-.024,yaw,z-.035,top)
                plank(b,'scour',a,y+t*h*.46,.011,h-.028,0,top-.001,top+.0005)

def channel(b,x0,x1,width):
    """Cross section of running water in the gulley, slumping into the side groove."""
    n=max(4,round((x1-x0)*21))
    for i in range(n+1):
        x=x0+(x1-x0)*i/n
        w=.091+.027*sin(12*x)+.013*sin(38*x+.52)+.009*cos(59*x)+.68*(width-.064)*sin(pi*i/n)
        # Clamp the trickle to leave a body of water under drifting debris.
        w=max(.069,w)
        shape=[(C-w-.013,-.0021),(C-w,.00007),(C-w+.006,.00032),(C-.007,.00031),(C-.002,.00069),(C+.001,.002)]
        row=b.pts([(x,y,Z+z) for y,z in shape])
        if i:b.join('current',row,prev,False)
        prev=row

def gutters():
    wetfilm('current',True)
    b=Batch('Stormwater')
    cast=Batch('Drain_castings')
    GT.clear()
    r=random.Random(SEED+4)
    n=0
    for l,h in WALKS:
        a=l
        for j,x in enumerate(DRAIN_X+(None,)):
            if x is not None and not l<x<h:continue
            dx=r.uniform(.39,.57)
            limit=h if x is None else x-.5*dx
            xx=split_edges(r,a,limit,max(1,round((limit-a)/1.16)))
            for x0,x1 in zip(xx,xx[1:]):
                z=Z-r.uniform(.00055,.002)
                b.box(r.choice(['slate','kerb','beds','basalt']),x0+.002,GUTTER_Y,x1-.002,C,Z-.105,z)
                width=r.uniform(.035,.11)
                channel(b,x0,x1,width)
                n+=1
            if x is not None:
                a=x+.5*dx
                z=Z-(.0018 if j%4==3 else .0002)
                grating(cast,r,x,.5*(C+GUTTER_Y),dx,C-GUTTER_Y,z,j)
                GT.append((x-.5*dx,x+.5*dx))
    b.done()
    cast.done()
    print('ROAD gutter sections',n)

def access():
    b=Batch('Water_authority')
    for j,(x,y,r) in enumerate(LIDS):
        a=.3+j*1.43
        def rings(k,rz):profile(b,k,x,y,[(r*u,Z+v) for u,v in rz],64)
        rings('rust',[(1,-.085),(1,-.003),(.972,0),(.87,0),(.86,-.019)])
        rings('iron',[(.85,-.026),(.85,-.003),(.838,-.0018),(.06,-.0018)])
        for u in (.803,.35):
            rings('scour',[(u,-.002),(u-.008,.0008),(u-.029,.0008),(u-.037,-.002)])
        profile(b,'iron',x,y,[(.08*r,Z-.03),(.08*r,Z-.0014)],16,caps=True)
        for xx,yy in polar(x,y,r*.927,8,a):bolt(b,xx,yy,Z,.009)
        # Broken diamond grip cast into the surface.
        for i in range(-5,6):
            for t in range(-5,6):
                if not 2.9<hypot(i,t)<5.45:continue
                xx,yy=xyrotate(x,y,(r*.13*i,r*.13*t),a)
                if j==0:
                    cast_bar(b,xx,yy,r*.114,r*.034,a+(-1)**(i+t)*.73,Z-.003,Z+.0017,.00138)
                else:
                    plank(b,'scour',xx,yy,r*.114,r*.034,a+(-1)**(i+t)*.73,Z-.003,Z+.0017)
        # Cast the water symbol into the metal.
        lines=[[(-.025,.23),(.0,-.207),(-.071,-.165)],[(-.213,.087),(-.088,.087),(-.135,-.056),(-.217,-.128)],[(.182,.128),(.061,.012)],[(.028,.054),(.106,-.068),(.184,-.102)]]
        for line in lines:
            pts=[xyrotate(x,y,(i*r,t*r),a) for i,t in line]
            for (u,v),(w,q) in zip(pts,pts[1:]):
                plank(b,'scour',(u+w)/2,(v+q)/2,hypot(w-u,q-v)+.006,r*.032,atan2(q-v,w-u),Z-.004,Z+.0019)
    b.done()

def service_repairs():
    """Cold-mix ring round the cut in the road and short splintering radial cracks.
    Use small open wedge strips, with edge fretting rather than a machined circle."""
    r=random.Random(SEED+29)
    b=Batch('Sawcut_and_subsidence')
    material('old_pitch',(.028,.023,.021),.238)
    craft.vary(M['old_pitch'],value=.38,rough=.26,scale=53)
    for lid,(x,y,rad) in enumerate(LIDS[:3]):
        n=164
        loops=[[] for _ in range(5)]
        for j in range(n):
            a=j*tau/n
            # A cut core filled in by hand with a narrow concrete collar.
            c=cos(a);s=sin(a)
            extra=.016+.009*sin(4*a+lid)+.004*cos(7*a-.63)+r.uniform(-.004,.008)
            edge=rad+.032+min(.029,extra)
            wide=rad+.089+.036*cos(a*3.0+.71)+.047*(1-max(abs(s),abs(c)))+r.uniform(-.021,.024)
            for ring,(rho,h) in enumerate([(rad-.001,.00002),(rad+.006,.00185),(edge,.00156),(max(edge+.017,wide),.00118),(max(edge+.019,wide+.014),-.00091)]):
                loops[ring].append((x+c*rho,y+s*rho,Z+h+r.uniform(-.000185,.000145)))
        strips=[b.pts(row) for row in loops]
        for i in range(4):
            inner=strips[i];outer=strips[i+1]
            for j in range(n):
                k=['sealer','eroded','coldpatch','old_pitch'][i]
                if i==1 and r.random()<.043:k='cinders'
                b.face(k,(inner[j-1],outer[j-1],outer[j],inner[j]))
        for j in range(9):
            a=tau*(j+.2*r.random())/9
            length=r.uniform(.054,.44) if lid==0 else r.uniform(.06,.19)
            x0=x+(rad+.008)*cos(a); y0=y+(rad+.008)*sin(a)
            path=[];ww=[]
            for i in range(18):
                f=i/17
                ang=a+r.uniform(-.58,.58)
                x0+=cos(ang)*length/18
                y0+=sin(ang)*length/18
                path.append((x0,y0,Z+.001946-i*.000025))
                ww.append((1.06-f)*r.uniform(.004,.017))
            ribbon(b,'split',path,ww)
            # Lateral fractures taper to hairlines.
            xr,yr,h=path[5]
            branch=[(xr,yr,h+.000038)]
            for i in range(7):
                ang=a+.87+r.uniform(-.38,.38)
                xr+=cos(ang)*length*.054
                yr+=sin(ang)*length*.054
                branch.append((xr,yr,Z+.001988))
            ribbon(b,'split',branch,[.005*(1-i/8) for i in range(8)])
        # The pry slots in the lid are packed with black mud.
        for sign in (-1,1):
            a=.3+lid*1.43
            u,v=xyrotate(x,y,(0,sign*rad*.737),a)
            plank(b,'rust',u,v,.059,.016,a,Z-.0019,Z+.0018)
            plank(b,'sink',u,v,.05,.011,a,Z+.0017,Z+.00195)
        # A few chips of the cast lip broken off into the bedding.
        for i in range(36):
            a=r.uniform(0,tau)
            u,v=xyrotate(x,y,(r.uniform(rad+.014,rad+.12),0),a)
            shape=torn(r,u,v,r.uniform(.004,.018),r.uniform(.003,.01),a+.93,7,.27)
            b.prism(r.choice(['rust','cinders','bitumen','coldpatch','eroded']),shape,Z-.001,Z+r.uniform(.00171,.00318))
    b.done()

def offset_bedding():
    r=random.Random(SEED+25)
    b=Batch('Repointing')
    jj=[(x,y) for x,y,k in JOINTS if k=='nose' and -6.9<x<7.464]
    for i,(x,y) in enumerate(r.sample(jj,BEDDING)):
        sign=1 if i%3 else -1
        z=W-r.uniform(.0027,.0053)
        old=None
        for j in range(18):
            d=j/17
            u=x+sign*.009*sin(pi*d)+r.uniform(-.002,.002)
            v=C+.018+.187*d
            w=r.uniform(.005,.013)
            h=z+r.uniform(-.0017,.0019)
            row=b.pts([(u-w,v,W-.012),(u-.59*w,v,h-.0006),(u+.15*w,v,h),(u+w,v,W-.011)])
            if old:b.join(r.choice(['beds','beds','beds','slate']),old,row,False)
            old=row
        # Fines crumbled out beside the crooked seam.
        for _ in range(13):
            u=x+r.gauss(.004,.009);v=C+r.uniform(.016,.223)
            radius=r.uniform(.0013,.0041)
            z0=W+r.uniform(-.003,-.00014)
            profile(b,r.choice(['sand','beds','slate']),u,v,[(radius,z0-.004),(radius*.82,z0),(.45*radius,z0+.00139)],5,caps=True)
    b.done()


# Rain and contact queries


def pools():
    wetfilm()
    # Height field, intersecting bitumen; depressions share edges and waterline.
    r=random.Random(SEED)
    rng=np.random.default_rng(SEED)
    spacing=POOL_PITCH
    x,y=np.meshgrid(np.arange(-9,10,spacing),np.arange(-11.5,C-.24,spacing))
    D=np.full_like(x,-5.)
    def patch(a,b,u,v):
        np.maximum(D,1.-np.sqrt(((x-a)/u)**2+((y-b)/v)**2),out=D)
    for p in PUDDLES:patch(*p)
    for p in [(1.05,-7.74,.88,.74),(1.35,-9.53,1.58,.57),(-.46,-5.34,1.10,.44),(6.9,-6.1,1.42,.64),(-5,-7.1,1.4,.39)]:patch(*p)
    for i in range(SATELLITES):
        patch(r.uniform(-7,8),r.uniform(-9.83,-4.81),r.uniform(.18,.94),r.uniform(.09,.32))
    def fb(s):
        a=(x-x.min())*s*.66; b=(y-y.min())*s
        ix=a.astype(int); iy=b.astype(int)
        a-=ix; b-=iy
        g=rng.normal(0,1,(iy.max()+2,ix.max()+2))
        return (1-b)*((1-a)*g[iy,ix]+a*g[iy,ix+1])+b*((1-a)*g[iy+1,ix]+a*g[iy+1,ix+1])
    D+=.23*fb(2)+.155*fb(5)+.1*fb(12)+.067*fb(24)
    # Break the still margins over crown high spots, wheel ruts and the lane lip.
    D-=np.clip((y-GUTTER_Y+.216)*3.42,0,1)
    D+=.09*fb(35)
    for rut,offset,angle in [(-7.496,.096,-.036),(-8.865,.077,.011),(-6.25,.089,-.023),(-5.142,.052,.047)]:
        delta=y-rut-angle*x-.084*np.sin(.745*x+rut)
        ridge=np.exp(-((delta-offset)*16)**2)+.78*np.exp(-((delta+offset)*12.4)**2)
        D-=ridge*(.279+.131*np.cos(4.57*x+rut*2))
    for a,b in RING_SITES:patch(a,b,RING_CLEAR+.19,RING_CLEAR+.19)
    z=Z+np.clip(D*4.45,-1.,1.)*(WATER_Z-Z)
    z[[0,-1],:]=Z-.003; z[:,[0,-1]]=Z-.003
    b=Batch('Pavement_hollows')
    idx=np.arange(z.size).reshape(z.shape)
    vis=z>Z-.000001
    used=idx[:-1,:-1][vis[1:,1:]|vis[:-1,1:]|vis[1:,:-1]|vis[:-1,:-1]]
    stride=z.shape[1]
    f=np.stack([used,used+1,used+stride+1,used+stride],1)
    ii,jj=np.unique(f.ravel(),return_inverse=True)
    b.v=np.stack([x,y,z],-1).reshape(-1,3)[ii].tolist()
    b.f=jj.reshape(-1,4).tolist()
    b.keys={'rain':0}; b.mi=[0]*len(f)
    b.done(smooth=True)
    print('ROAD pool faces',len(f))
    global WATER_GRID
    WATER_GRID=x.min(),y.min(),spacing,z

# Contact heights, including the intersection of the pool plane with the road.
def water_height(x,y):
    ox,oy,s,z=WATER_GRID
    a=(x-ox)/s; b=(y-oy)/s
    u=int(a); v=int(b)
    if not (0<=u<z.shape[1]-1 and 0<=v<z.shape[0]-1):return Z
    a-=u; b-=v
    return float(max(Z,(1-b)*(z[v,u]*(1-a)+z[v,u+1]*a)+b*(z[v+1,u]*(1-a)+z[v+1,u+1]*a)))

def height(x,y):
    if y<GUTTER_Y:return water_height(x,y)
    if y<C and not A<x<B:return Z-.0006
    for l,d,h,e,z,k in STONES:
        if l<=x<h and d<=y<e:return z
    return Z

def reserved(x,y,pad=.06):
    return any(hypot(x-a,y-b)<RING_CLEAR+pad for a,b in RING_SITES) or any(hypot(x-a,y-b)<r+pad for a,b,r in LIDS)

def streetspot(r,pad=.065,dry=False):
    for _ in range(350):
        x=r.uniform(-6.25,7.4)
        y=r.uniform(-10.09,GUTTER_Y-pad)
        if not reserved(x,y,pad) and (not dry or water_height(x,y)<=Z):return x,y
    return x,y

def index_ground():
    """A temporary surface query, only used during construction. In particular the
    gravel must find the bottom of a joint, not float over the negative space."""
    from mathutils.bvhtree import BVHTree
    global support
    vertices=[]; faces=[]
    for obj in col.objects:
        if obj.type!='MESH' or obj.name in ('ROAD_Pavement_hollows',):continue
        i=len(vertices)
        vertices.extend(v.co for v in obj.data.vertices)
        faces.extend(tuple(k+i for k in f.vertices) for f in obj.data.polygons)
    support=BVHTree.FromPolygons(vertices,faces)

def stone_top(x,y):
    hit=support.ray_cast((x,y,.142),(0,0,-1),.32)[0]
    return hit.z if hit is not None else height(x,y)


# Wear


def blacktop_repairs():
    b=Batch('Cut_and_patched')
    r=random.Random(SEED+5)
    for i in range(REPAIRS):
        u=r.uniform(.138,.694); v=r.uniform(.06,.286)
        x,y=streetspot(r,1.1*u,True)
        ang=r.uniform(-.16,.16)
        if i%8==2:ang+=1.33
        z=Z+.00042+r.uniform(0,.00044)
        p=torn(r,x,y,u,v,ang,42,.107,r.uniform(.27,.88))
        outline=[(x+(a-x)*1.031,y+(d-y)*1.067) for a,d in p]
        layer(b,'sealer',outline,z-.0003)
        b.prism('eroded' if i%5==3 else 'coldpatch',p,Z-.002,z)
        if i%3:
            for a,d in r.sample(p,10):
                layer(b,'cinders',torn(r,a,d,.021,.009,r.random()*tau,7),z+.0002)
    for i in range(SEAMS):
        x,y=streetspot(r,.22,True)
        ang=r.uniform(-pi,pi)
        path=[];wd=[]
        n=r.randint(17,49)
        width=r.uniform(.012,.045)
        h=Z+r.uniform(.00094,.00117)
        for j in range(n):
            a=ang+r.uniform(-.51,.51)
            x+=.047*cos(a);y+=.047*sin(a)
            if y>GUTTER_Y-.05 or reserved(x,y,.049):break
            if r.random()<.117:ang+=r.uniform(-.62,.62)
            path.append((x,y,h))
            wd.append(width*r.uniform(.48,1.61)*min(1,(j+.1)*.51,(n-j)*.46))
        ribbon(b,'sealer',path,wd)
    b.done()

def walk_cracks():
    b=Batch('Subsidence')
    r=random.Random(SEED+6)
    stones=[s for s in STONES if -8<s[0]<8 and s[1]<-.4 and s[2]-s[0]>.36 and s[3]-s[1]>.31 and s[4]>.05]
    for i,(x,y,u,v,z,k) in enumerate(r.sample(stones,CRACKS)):
        t1=r.uniform(.055,.945)
        t2=r.uniform(.055,.945)
        a=x+(u-x)*t1
        d=x+(u-x)*t2
        w0=r.uniform(.002,.011)
        line=[];wd=[]
        for j in range(28):
            t=j/27
            xx=a+(d-a)*t+.027*sin(t*9)+r.uniform(-.016,.016)
            xx=min(u-.015,max(x+.015,xx))
            yy=y+.01+(v-y-.019)*t
            line.append((xx,yy,z+.00019));wd.append(w0*r.uniform(.4,1.25))
        ribbon(b,'beds',line,[w*1.89 for w in wd])
        ribbon(b,'split',[(a,d,h+.00007) for a,d,h in line],wd)
        j=r.randint(8,18);x0,y0,h=line[j]
        branch=[(x0,y0,h+.00013)]
        sign=1 if (u-x0)>(x0-x) else -1
        for j in range(1,13):
            branch.append((x0+j*sign*.012,y0+.007*j+r.uniform(-.009,.009),h+.00013))
        ribbon(b,'split',branch,[w0*(13-j)/17 for j in range(13)])
    b.done()

def soften_track(b,k,path,widths,random_seed):
    """Torn deposits, washed away unevenly on both sides."""
    r=random.Random(random_seed)
    n=len(path)
    if n<3:return
    taper=[w*min(1.,(i+.044)/3.3,(n-i-.92)/4.) for i,w in enumerate(widths)]
    # Residual wipe lines continue where the main stain ends.
    for s in [-1,1]:
        marks=[]
        for j,(x,y,z) in enumerate(path):
            w=taper[j]
            marks.append((x,y+w*s*r.uniform(.4,.68),z+.000027*s))
        ribbon(b,k,marks,[w*r.uniform(.017,.147) for w in taper])
    ribbon(b,k,path,[w*r.uniform(.53,.94) for w in taper])

def tracks():
    b=Batch('Cycle_tracks')
    r=random.Random(SEED+7)
    for i in range(SCUFFS):
        y=GUTTER_Y-.58-i*.392
        x0=r.uniform(-10,-2)
        ang=r.uniform(-.06,.06)
        w=r.uniform(.051,.181)
        h=Z+r.uniform(.00011,.00032)
        k='rubberwet' if i%3 else 'rubber'
        path=[];widths=[]
        for j in range(161):
            x=x0+j*.104
            d=y+.19*sin(.423*x+i)+ang*x
            if d>GUTTER_Y-.131 or reserved(x,d,.126) or sin(.86*x+i*5.12)<-.68:
                if path:soften_track(b,k,path,widths,SEED+300*i+j)
                path=[];widths=[];continue
            path.append((x,d+r.uniform(-.012,.012),h));widths.append(w*r.uniform(.68,1.07))
        if path:soften_track(b,k,path,widths,SEED+300*i+j)
    # Curved, dropping mud, mostly lost where a tyre washes clean.
    for i in range(TREADS):
        x,y=streetspot(r,.216,True)
        ang=r.uniform(-.7,.7)
        if i%3==1:ang+=pi
        curv=r.uniform(-.027,.027)
        w=r.uniform(.024,.064)
        k=r.choice(['clay','cinders','rubber','cinders'])
        z=Z+r.uniform(.00119,.00127)
        n=r.randint(16,48)
        for j in range(n):
            x+=.044*cos(ang);y+=.044*sin(ang)
            ang+=curv
            if y>GUTTER_Y-.083 or reserved(x,y,.08):break
            for sign in [-1,1]:
                if r.random()<.23+.57*(j/n):continue
                u,v=xyrotate(x,y,(0,w*sign*.47),ang)
                layer(b,k,torn(r,u,v,r.uniform(.007,.015),w*.46,ang+sign*.54,8,.27,.5),z)
    b.done()

def spills():
    b=Batch('Diesel_silt_and_gum')
    r=random.Random(SEED+8)
    for i in range(OIL):
        x,y=streetspot(r,.32,True)
        if i==1:x,y=-4.98,-4.73
        u=r.uniform(.096,.211);v=r.uniform(.058,.172)
        for j in range(r.randint(4,9)):
            s=1 if j==0 else r.uniform(.063,.51)
            layer(b,'oil',torn(r,x+r.uniform(-u,u),y+r.uniform(-v,v),u*s,v*s,r.random()*tau,30,.136),Z+r.uniform(.00134,.00156))
    for i in range(GUM):
        x,y,z=r.choice([(r.uniform(-2.09,.46),r.uniform(C+.08,-3.5),W),(r.uniform(-6,2),-4.86,Z)])
        z=height(x,y)
        b.prism('gum',torn(r,x,y,.016,.009,r.random()*tau,18,.239),z-.002,z+.00139)
    for x in SILT_SITES:
        size=r.uniform(.14,.5)
        for j in range(17):
            a=-pi*.5+r.uniform(-.93,.93)
            d=r.uniform(.06,size)
            n=11;path=[];wd=[]
            for t in range(n):
                path.append((x+t*d*cos(a)/n+.009*r.random(),GUTTER_Y+t*d*sin(a)/n-.011,Z+.000052+.000008*j))
                wd.append(r.uniform(.009,.054)*(1-t/n))
            ribbon(b,r.choice(['cinders','cinders','clay','rubber']),path,wd)
    b.done()


def foot_stains():
    """Iron wash and the old tar footprint at fixed post bases. Only stains
    belong here. The actual pole boots and brackets belong to WIRE and FRAME."""
    r=random.Random(SEED+34)
    b=Batch('Ferric_wash')
    for k,c,rough in [('ironwash',(.084,.039,.017),.358),('splash',(.047,.041,.037),.148),
                       ('milk_lime',(.226,.201,.153),.476),('dried_mud',(.121,.083,.044),.403)]:
        nt,p=material(k,c,rough)
        craft.vary(M[k],hue=.025,value=.63,rough=.33,scale=35)
        bump(nt,p,craft._noise(nt,140,4).outputs[0],.00174)
    anchors=[(x,y,base.POST_R) for x in base.POST_X for y in base.POST_Y]
    anchors.extend((x,y,.086) for x,y,_ in base.POLES)
    for i,(x,y,radius) in enumerate(anchors):
        for j in range(52):
            d=r.uniform(.77,1.74)*radius
            a=r.uniform(0,tau)
            u=x+cos(a)*d;v=y+sin(a)*d
            z=stone_top(u,v)
            if z<W-.0024:continue
            k=r.choice(['ironwash','ironwash','dried_mud','splash','splash','cinders'])
            layer(b,k,torn(r,u,v,r.uniform(.002,.015),r.uniform(.002,.01),a,9,.261),
                  z+r.uniform(.000036,.00016))
        for j in range(32):
            u=x+r.gauss(0,.063);v=y+r.gauss(-.043,.057)
            z=stone_top(u,v)
            if z<W-.0024:continue
            k=r.choice(['ironwash','milk_lime','dried_mud'])
            layer(b,k,torn(r,u,v,r.uniform(.0016,.0057),r.uniform(.0014,.0047),r.uniform(0,tau),7),
                  z+r.uniform(.00007,.00016))
    b.done()

def awning_splatter():
    """Thin wet streaks on the outermost sheltered flags, following the roof hem."""
    r=random.Random(SEED+35)
    b=Batch('Eaves_wash')
    for x in base.DRIP_X:
        y=base.ROOF_Y[0]
        for j in range(48):
            u=x+r.gauss(0,.053)
            v=y+r.gauss(-.032,.058)
            radius=r.uniform(.003,.014)
            z=stone_top(u,v)
            if z<W-.0021:continue
            k=r.choice(['splash','splash','rubberwet','splash','cinders'])
            layer(b,k,torn(r,u,v,radius,radius*r.uniform(.71,1.11),r.uniform(0,tau),11,.22),
                  z+r.uniform(.00004,.000183))
    b.done()


def sole_prints():
    r=random.Random(SEED+33)
    b=Batch('Tracked_in')
    for k,c,gloss in [('soles',(.073,.061,.046),.243),('soles_dry',(.127,.102,.079),.448)]:
        nt,p=material(k,c,gloss)
        craft.vary(M[k],hue=.012,value=.48,rough=.22,scale=49)
        bump(nt,p,craft._noise(nt,151,3).outputs[0],.00103)
    for j,(x,y,a) in enumerate(SOLE_PATHS):
        size=r.uniform(.933,1.025)
        k='soles' if j<6 or j%3 else 'soles_dry'
        sign=1 if j%2 else -1
        lost=r.uniform(.068,.428)
        for i in range(17):
            if i in (5,6):continue
            t=i/16
            width=math.sqrt(max(.036,1-((t-.718)/.302)**2))*.047 if i>6 else .034*(.87+.13*sin(pi*i/4))
            dx=(t-.5)*.231*size
            for s in (-1,1):
                if r.random()<lost:continue
                u,v=xyrotate(x,y,(dx,width*s*.478+.011*sign*sin(t*pi)),a)
                h=stone_top(u,v)
                if h<(.11 if x<A else -.002):continue
                shape=torn(r,u,v,r.uniform(.0028,.0062),width*r.uniform(.315,.561),a+s*.27,10,.272,.66)
                layer(b,k,shape,h+.000096)
    b.done()


# Leaf dams and crevice plants


def drift(r,i):
    x,s=DRIFTS[i%DAMS]
    r.uniform(-.45,.45)  # Keep the scatter stream stable when modifying eddy width.
    return min(A-.073,x+r.gauss(0,s)) if x<A else max(B+.073,x+r.gauss(0,s)), C-.035-min(.44,abs(r.gauss(0,s*1.03)))

def waste(r,kind='leaf',i=0):
    a=r.random()
    if a<.34:
        return drift(r,i)
    if a<.52:
        x=r.uniform(-7.35,8.25)
        if A-.06<x<B+.06:x=r.uniform(-5.66,2.17)
        return x,C-r.uniform(.027,.311)
    if a<.73:
        if i%5==2:return r.uniform(3.81,5.71),r.uniform(-3.9,6.45)
        x=r.uniform(-6.78,7.94)
        if A-.11<x<B+.11:x=r.uniform(-3.1,2.22)
        return x,C+r.uniform(.068,.64 if i%3 else 2.26)
    return streetspot(r,.073)

def blade(b,k,x,y,z,a,length,width,lift,sag,curve,num=6):
    for j in range(num+1):
        f=j/num
        w=width*(1.02-f**1.7)*.5
        d=curve*f*f
        h=z+lift*f+sag*4*f*(1-f)
        row=b.pts([(*xyrotate(x,y,(length*f,d+t*w),a),h+(abs(t)-.2)*w*.31) for t in [-1,0,1]])
        if j:b.join(k,row,prev,False)
        prev=row

def leaf(b,r,x,y,z,ang,length,pink=False,hero=False):
    """Pleated fallen leaf, central midrib extending as stem. Occasional broken edge."""
    k='leaf'+str(r.randrange(10,14) if pink else r.randrange(10))
    hero=hero or (-2.91<x<1.53 and C-.59<y<-2.67) or (length>.108 and -9.83<y<-7.67)
    n=15 if hero else (8 if pink else 7)
    width=length*(r.uniform(.338,.415) if pink else r.uniform(.143,.292))
    curve=length*r.uniform(-.177,.177)
    loft=min(.0082 if z>.08 else .016 if hero and y>C-.49 else .009,length*.133)
    skew=r.uniform(.03,.176)
    bite=r.randrange(2,n) if r.random()<.44 else -1
    bias=r.uniform(.67,1.25) if not pink else .68
    curl=r.uniform(.22,1.)
    widths=[];rib=[]
    phase=r.random()*tau
    for i in range(n+1):
        f=i/n
        s=sin(pi*f)
        dx=length*(f-.5)
        dy=s*curve
        w=width*(.014+sin(pi*f**bias)**(.516 if pink else .76))
        h=z-.00017+loft*((1-s)**1.66*curl+.082*s)
        if hero and y<C and y>C-.66:h+=.0023*sin(f*8+phase)*s
        tip=loft*(.637+.224*cos(f*9+phase))
        edge=[-1,-.59,0,.62,1] if hero else [-1,0,1]
        row=[]
        for t in edge:
            skewed=f+abs(t)*skew*s
            u=length*(skewed-.5)
            v=dy+t*w*r.uniform(.852,1.064)*(.49 if i==bite and t==1 else 1)
            up=abs(t)**1.74*s*tip*(1+.63*sin(f*14+phase*t))
            if hero:up+=.17*t*s*loft*sin(4.7*f+phase)
            row.append((*xyrotate(x,y,(u,v),ang),min(W+.0143,h+up)))
        cur=b.pts(row)
        if i:b.join(k,cur,prev,False)
        if hero and i%3==2 and i<n-2:
            for side in (-1,1):
                sequence=[(u,v,d+.00019) for u,v,d in [row[2],row[2+side],row[2+side*2]]]
                ribbon(b,'rosevein' if pink else 'petiole',sequence,[.00063,.00042,.000071])
        prev=cur
        rib.append((*xyrotate(x,y,(dx,dy),ang),h+.00016))
        widths.append((1.06-f)*(.00057 if pink else .00152))
    rib.insert(0,(*xyrotate(x,y,(-length*.655,-curve*.28),ang),z+.00031))
    widths.insert(0,widths[0]*.655)
    ribbon(b,'rosevein' if pink else 'rib',rib,widths)

def leaf_fall():
    b=Batch('Windfall')
    r=random.Random(SEED+10)
    for i in range(LEAVES):
        if i<219:x,y=drift(r,i)
        elif i<332:x,y=waste(r,i=i)
        elif i<374:
            x=r.choice([2.425,5.79])+r.gauss(0,.064)
            if x<3:x=max(x,2.455)
            else:x=min(x,5.745)
            y=r.uniform(C+.07,3.22)
        else:x,y=streetspot(r,.112)
        if -.02<y<.2:y=-.18
        a=r.uniform(0,tau)
        size=r.uniform(.048,.145) if i%3 else r.uniform(.028,.086)
        if i<219 and i%5==0:size*=1.31
        z=height(x,y)
        if y<C and i<219:
            z+=r.uniform(.0001,.0037)
            if -1.68<x<-.965 and y>C-.295:z+=(i%5)*.00171
        leaf(b,r,x,y,z,a,size)
    b.done(smooth=True)

def bougainvillea():
    b=Batch('Petals_on_the_walk')
    r=random.Random(SEED+11)
    for i in range(BRACTS):
        if i<20:
            x=min(A-.061,r.gauss(1.89,.41));y=r.uniform(C-.22,C-.045)
        elif i<39:x,y=r.uniform(.52,2.11),r.uniform(C+.045,-3.59)
        elif i<47:x,y=r.uniform(2.48,2.78),r.uniform(C+.01,-1.23)
        elif i<58:x,y=streetspot(r)
        elif i<67:x,y=r.uniform(-2.26,-.82),r.uniform(C+.077,-3.76)
        else:x,y=r.uniform(1.81,2.31),r.uniform(-3.05,-.83)
        size=r.uniform(.024,.049)
        leaf(b,r,x,y,height(x,y),r.uniform(0,tau),size,True)
    b.done()

def weeds():
    r=random.Random(SEED+12)
    b=Batch('Plantain_and_wall_grass')
    ends=[j for j in JOINTS if -8<j[0]<8.8 and j[2]=='nose']
    r.shuffle(ends)
    for i in range(WEEDS):
        x,y,_=ends[i%len(ends)]
        x+=r.uniform(-.028,.028)
        y=C-r.uniform(.006,.038)
        if i%6==2:
            x=r.choice([A+.017,B-.017])
            y=r.uniform(C+.063,-.1)
            if x<A+.09 and y>base.SEAT_SIDE[0][1]:x=B-.017
        for j in range(r.randint(4,10)):
            a=r.uniform(-pi,.1)
            k=r.choice(['sedge','rush','rush','sprout','lichen'])
            length=r.uniform(.013,.08)
            blade(b,k,x+r.gauss(0,.006),y,Z-.003,a,length,r.uniform(.0019,.0094),
                  r.uniform(.007,.074),r.uniform(.007,.022),length*r.uniform(-.4,.4),5)
    b.done()

def moss():
    r=random.Random(SEED+13)
    b=Batch('Moss_in_the_bedding')
    joints=[j for j in JOINTS if -5.8<j[0]<8.82 and j[2]=='nose']
    for x,y,_ in r.sample(joints,MOSS):
        for j in range(r.randint(11,31)):
            d=r.uniform(.009,.19)
            u=x+r.gauss(0,.005)
            radius=r.uniform(.003,.011)
            z=W+r.uniform(-.005,.0003)
            profile(b,r.choice(['moss','lichen','beds']),u,C+d,[(radius,z-.008),(radius,z),(radius*.19,z+.004)],5,caps=True)
        for j in range(5):
            u=x+r.uniform(-.021,.021)
            up=r.uniform(.008,.083)
            row=b.pts([(u-.005,C-.0006,Z),(u+.008,C-.0006,Z),(u,C-.0006,Z+up)])
            b.face('lichen',row)
    b.done()


# Street sweepings


def cigarettes():
    r=random.Random(SEED+15)
    b=Batch('Stubbed_out')
    for i in range(BUTTS):
        x,y=waste(r,'butt',i)
        if i<18:
            x=r.gauss(r.choice([-2.14,-3.61,.116,2.058]),.219)
            y=r.uniform(C-.166,C-.014) if x>2.26 or i%3 else r.uniform(C+.024,C+.267)
        z=max(stone_top(x,y),height(x,y)-.0011)+.0031
        ang=r.uniform(0,tau)
        ln=r.uniform(.009,.022)
        off=r.uniform(-.22,.22)
        def p(t,j=0):return (*xyrotate(x,y,(t,max(0,t-ln)*off),ang),z+j)
        cylinder_between(b,r.choice(['filter','filter','stub','paper']),p(0),p(ln),.0036,.004,8,'stub')
        cylinder_between(b,'gold',p(ln-.0028),p(ln-.0016),.0041,.0041,8)
        t=ln+r.uniform(.002,.013)
        cylinder_between(b,'ricepaper',p(ln),p(t),.00402,.00384,8)
        cylinder_between(b,'ash',p(t),p(t+r.uniform(.001,.006),-.0007),.004,.0028,7,'cinders')
    b.done()

def crowns():
    b=Batch('Crimped_crowns')
    r=random.Random(SEED+16)
    for i in range(CAPS):
        x,y=waste(r,'cap',i)
        z=height(x,y)
        ang=r.uniform(0,tau)
        k=r.choice(['crown','jade','gold','gold','scour'])
        n=42
        # Crimp the lower skirt, stamped steel edge.
        upside=i%3==1
        skew=r.uniform(.89,1.12)
        for j,(radius,crimp,h) in enumerate([(.0153,.0014,0),(.01334,.00082,.0047),(.01296,.0001,.0058),(.0116,0,.0066)]):
            cur=[]
            for t in range(n):
                a=t*tau/n
                u=radius+crimp*(1 if t%2==0 else -1)
                xx,yy=xyrotate(x,y,(u*cos(a)*skew,u*sin(a)),ang)
                zz=z+(.0062-h if upside else h)+r.uniform(-.00029,.00024)
                cur.append((xx,yy,zz))
            row=b.pts(cur[::-1] if upside else cur)
            if j:b.join(k if j!=2 else 'scour',prev,row)
            prev=row
        b.face(k,row)
        if upside:
            profile(b,'stub',x,y,[(.0104,z),(.0104,z+.00083)],14,caps=True)
        else:
            layer(b,'paper',polar(x,y,.006,15),z+.00694)
            layer(b,k,[(x+(.0046 if j%2 else .0022)*cos(j*pi/5),y+(.0046 if j%2 else .0022)*sin(j*pi/5)) for j in range(10)],z+.00713)
    b.done()

def wood_fragments():
    b=Batch('Rattan_twigs_matchsticks')
    r=random.Random(SEED+17)
    for i in range(TWIGS):
        x,y=waste(r,i=i)
        z=height(x,y)+.0014
        a=r.uniform(0,tau)
        length=r.uniform(.088,.293)
        w=r.uniform(.0015,.0047)
        p=(x,y,z)
        for j in range(5):
            a+=r.uniform(-.37,.37)
            q=(p[0]+length*.2*cos(a),p[1]+length*.2*sin(a),z+r.uniform(0,.004))
            cylinder_between(b,'bark',p,q,w,w*.91,end='match')
            w*=.91
            if j in (1,3):
                t=a+r.choice([-1,1])*.74
                cylinder_between(b,'petiole',p,(p[0]+.044*cos(t),p[1]+.044*sin(t),z+.0062),w*.67,w*.22,5)
            p=q
    for i in range(SPLINTERS):
        x,y=waste(r,i=i)
        z=height(x,y)
        a=r.uniform(0,tau)
        b.prism(r.choice(['match','bark','stub']),torn(r,x,y,r.uniform(.016,.079),r.uniform(.0012,.0032),a,8,.27),z-.0003,z+r.uniform(.001,.004))
    for i in range(MATCHES):
        x,y=waste(r,i=i)
        z=height(x,y)
        a=r.uniform(0,tau)
        plank(b,'match',x,y,.042,.0022,a,z-.0003,z+.00187)
        u,v=xyrotate(x,y,(.021,0),a)
        plank(b,'ash' if i%3 else 'seal',u,v,.0065,.0034,a,z-.0003,z+.0031)
    b.done()

# A small two-ink printing plate. Stroke coordinates are local, no system fonts.
def printing_plate():
    r=random.Random(SEED+26)
    rng=np.random.default_rng(SEED+26)
    side=384
    img=np.zeros((side,side*3,4),np.float32)
    img[:,:,3]=1
    def line(x,y,a,b,radius=1,ink=0):
        x0=max(0,int(min(x,a)-radius-1)); y0=max(0,int(min(y,b)-radius-1))
        x1=min(side*3,int(max(x,a)+radius+2));y1=min(side,int(max(y,b)+radius+2))
        u,v=np.ogrid[y0:y1,x0:x1]
        t=np.clip(((v-x)*(a-x)+(u-y)*(b-y))/max(.1,(a-x)**2+(b-y)**2),0,1)
        d=np.sqrt((x-v+t*(a-x))**2+(y-u+t*(b-y))**2)
        rect=img[y0:y1,x0:x1,ink]
        np.maximum(rect,np.clip(radius+.34-d,0,1),out=rect)
    def box(x,y,u,v,w,ink):
        for a,b,c,d in [(x,y,u,y),(u,y,u,v),(u,v,x,v),(x,v,x,y)]:line(a,b,c,d,w,ink)
    def glyph(x,y,size,paths,ink=0):
        for path in paths:
            for (a,b),(c,d) in zip(path,path[1:]):line(x+a*size,y+b*size,x+c*size,y+d*size,size*.041,ink)
    hire=[[(.07,.29),(.39,.29)],[(.244,.07),(.238,.88),(.108,.847)],[(.035,.646),(.415,.466)],
          [(.419,.14),(.913,.14),(.862,.467),(.732,.42)],[(.611,.167),(.569,.353),(.412,.505)],
          [(.463,.916),(.463,.581),(.861,.581),(.861,.913)],[(.466,.856),(.836,.856)]]
    work=[[(.149,.216),(.841,.216)],[(.492,.232),(.492,.831)],[(.069,.833),(.925,.833)]]
    noodles=[[(.064,.129),(.918,.129)],[(.478,.142),(.391,.317)],[(.134,.918),(.134,.322),(.858,.322),(.858,.924)],
             [(.373,.329),(.373,.881)],[(.641,.325),(.641,.866)],[(.376,.51),(.637,.51)],[(.38,.688),(.647,.688)],[(.138,.875),(.848,.875)]]
    # Columns of small type below the various titles. They read as print texture.
    def typecase(x,y,w,h,ink,pitch):
        for j in range(y,y+h-pitch,int(1.32*pitch)):
            for i in range(x,x+w-pitch,pitch):
                if r.random()<.084:continue
                a=int(.7*pitch);m=r.randint(0,a)
                img[j:j+a,i+m,ink]=.91
                for _ in range(r.randint(2,4)):
                    row=j+r.randrange(a)
                    img[row,i:i+r.randint(2,a+1),ink]=.946
                img[j+1:j+a,i+r.randrange(a),ink]=.902
    box(9,9,371,370,1.6,0)
    box(17,16,363,365,.7,0)
    glyph(26,23,95,hire)
    glyph(127,24,95,work)
    typecase(239,29,116,90,0,11)
    line(22,126,354,126,3)
    for i in range(3):
        a=25+112*i;typecase(a,142,106,219,0,8)
        if i:line(a-6,135,a-6,351)
    box(238,222,348,345,1.8,1)
    # A small red food ticket.
    off=side
    box(off+14,9,off+369,375,4,1)
    box(off+27,19,off+356,363,1.7,1)
    glyph(off+91,55,193,noodles,1)
    for y in (42,255):line(off+39,y,off+347,y,3,1)
    typecase(off+44,270,293,87,0,16)
    for j in range(6):
        for a in (off+46,off+304):box(a,64+29*j,a+26,83+29*j,2,1)
    # A faded paper sleeve with mountains in a double frame.
    off=2*side
    box(off+22,20,off+362,367,3,0)
    box(off+30,27,off+353,360,2,1)
    for j in range(13):
        line(off+15+j*29,43,off+30+j*29,61,3,1)
    for j in range(5):
        line(off+46,268+j*9,off+338,268+j*9,2,0)
    for j in range(8):
        x=off+28; y=191+j*6
        for a,d in [(85,146),(129,173),(214,79),(245,117),(263,109),(355,194)]:
            line(x,y,off+a,d+j*6,2.1,1)
            x,y=off+a,d+j*6
    typecase(off+54,311,270,44,0,14)
    img[:,:,:2]*=rng.uniform(.89,1,(side,side*3,1))
    plate=bpy.data.images.new(P+'letterpress',width=3*side,height=side,alpha=True)
    plate.colorspace_settings.name='Non-Color'
    plate.pixels.foreach_set(img[::-1].copy().ravel())
    plate.update()
    plate.pack()
    for k in ('ticket','news','paper','ricepaper','stub'):
        mk='print_'+k
        tone=M[k].diffuse_color[:3]
        nt,p=material(mk,tuple((.96 if k=='news' else .811)*v for v in tone),.379)
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=plate
        sep=nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(tex.outputs[0],sep.inputs[0])
        c=craft._mix_color(nt,sep.outputs[0],p.inputs['Base Color'].default_value[:3],(.025,.028,.024))
        c=craft._mix_color(nt,sep.outputs[1],c,(.294,.031,.022))
        nt.links.new(c,p.inputs['Base Color'])
        craft.vary(M[mk],hue=.028,value=.46,rough=.27,scale=36)
        bump(nt,p,craft._noise(nt,138,2.4).outputs[0],.00078)

def soaked_paper(b,r,x,y,ang,width,length,k,pack=False,news=False):
    z=height(x,y)
    n,m=(14,21) if pack else (7,10)
    if news:n,m=26,29
    color=r.choice(['seal','ink','wrapper'])
    phase=r.uniform(0,tau)
    curl=r.uniform(.003,.010)
    shift=r.uniform(-.16,.2)
    index=0 if news else (2 if pack else (1 if k in ('ticket','ricepaper','paper') else 0))
    for j in range(m+1):
        row=[]
        for i in range(n+1):
            u=i/n;v=j/m
            edge=i in (0,n) or j in (0,m)
            skew=.012 if pack else (.018 if news else .052)
            du=(r.uniform(-skew,skew) if edge else 0)
            dv=(r.uniform(-skew,skew) if edge else 0)
            fold=sin(8*u+phase+v)**10
            up=.00041+.00124*fold+curl*(u**8)*v*v+.00058*sin(v*14+phase)+r.uniform(0,.00076)
            if news:
                # Water has stuck most of the paper flat, one torn point lifts in the draft.
                up+=.0058*math.exp(-abs(u-.76*v-.11)*28)+.0043*math.exp(-abs(v-.68)*36)
                du+=max(0,.133-.59*abs(v-.31))*max(0,1-2*u)
                dv+=max(0,.216-u*.775)*max(0,1-2*v)
                du-=max(0,u-.64)*max(0,v-.46)**2
                up+=.011*max(0,1-4*u)*v**5
            row.append((*xyrotate(x,y,((u-.5+du+shift*(v-.5))*width,(v-.5+dv)*length),ang),z+up))
            b.mapping.append(((index+.019+.962*u)/3,.022+.951*v))
            b.wind.append((max(0,u-.55)/.45)**1.6*v*v if news else 0.)
        cur=b.pts(row)
        if j:b.join('print_'+k,cur,prev,False)
        prev=cur

def papers():
    printing_plate()
    r=random.Random(SEED+18)
    b=Batch('Waterlogged_paper')
    b.mapping=[]; b.wind=[]
    for i in range(SCRAPS):
        x,y=waste(r,'paper',i)
        if i<7:x,y=streetspot(r,.15,True)
        k=r.choice(['ticket','paper','news','stub','ricepaper','news'])
        soaked_paper(b,r,x,y,r.uniform(0,tau),r.uniform(.022,.081),r.uniform(.045,.144),k)
    for x,y in PACK_SITES:
        soaked_paper(b,r,x,y,r.uniform(0,tau),.075,.138,'paper',True)
    soaked_paper(b,r,5.835,-8.188,-.59,.191,.222,'news',news=True)
    ob=b.done()
    uv=ob.data.uv_layers.new(name=P+'impression')
    uv.data.foreach_set('uv',np.asarray([b.mapping[v.vertex_index] for v in ob.data.loops],dtype=np.float32).ravel())
    ob.shape_key_add(name=P+'pulp')
    ob.data.shape_keys.name=P+'paper_fold'
    key=ob.shape_key_add(name=P+'wind')
    for i,w in enumerate(b.wind):
        if w:
            key.data[i].co.z+=w*.025
            key.data[i].co.x-=w*.008
    for frame,value in [(1,0),(24,.03),(31,.47),(35,.12),(40,.83),(47,.16),(57,.02),(85,.02),(94,.81),(99,.26),(103,.5),(113,0),(120,.02)]:
        key.value=value;key.keyframe_insert('value',frame=frame)
    ob.data.shape_keys.animation_data.action.name=P+'flutter'
    thickness=ob.modifiers.new(P+'ragged_fibres','SOLIDIFY')
    thickness.thickness=.00043

# Specific remnants: bruised rind below the fruit pushcart, straw tie ends, a
# crushed and half-open paper matchbox below the bicycle repairer's apron.
def rind(b,r,x,y,a,length,w,up):
    z=height(x,y)
    c=r.uniform(-.012,.033)
    phase=r.uniform(0,tau)
    for j in range(20):
        f=j/19
        t=sin(pi*f)
        wide=w*(.29+.73*t**.42)
        dx=length*(f-.5)
        dy=c*t
        group=[]
        for i in range(-4,5):
            q=i/4
            xx=dx+q*.004*sin(7*f+phase)+r.uniform(-.00074,.00074)
            yy=dy+wide*q*r.uniform(.93,1.09)
            h=z+.00016+(.003+.002*sin(phase+f*5))*q*q+.007*abs(2*f-1)**3
            h+=r.uniform(-.00026,.00028)
            group.append((*xyrotate(x,y,(xx,yy),a),h))
        lower=b.pts(group)
        upper=b.pts([(u,v,h+r.uniform(.0019,.0033)) for u,v,h in group])
        if j:
            b.join('zest' if up else 'pith',upper,top,False)
            b.join('pith' if up else 'zest',bottom,lower,False)
            b.face('pith',(top[-1],upper[-1],lower[-1],bottom[-1]))
            b.face('zest',(bottom[0],lower[0],upper[0],top[0]))
        else:b.join('pith',upper,lower,False)
        top=upper;bottom=lower
    b.join('pith',bottom,top,False)

def citrus():
    r=random.Random(SEED+30)
    for k,c in [('zest',(.476,.128,.015)),('pith',(.412,.28,.118)),('straw',(.226,.152,.047)),('cord',(.283,.024,.021))]:
        nt,p=material(k,c,.35)
        craft.vary(M[k],hue=.02,value=.53,rough=.32,scale=83)
        bump(nt,p,craft._noise(nt,362,2).outputs[0],.00089)
    b=Batch('Tangerine_peel')
    for j,(x,y,a) in enumerate(RINDS):
        length=r.uniform(.065,.136)
        rind(b,r,x,y,a,length,r.uniform(.011,.022),j%3!=2)
        for p in range(r.randrange(2,8)):
            u=x+r.gauss(0,.064);v=y+r.gauss(0,.052)
            z=height(u,v)
            b.prism('pith' if p%2 else 'zest',torn(r,u,v,.009,.004,r.random()*tau,8),z-.00016,z+r.uniform(.0009,.0038))
    b.done()

def straw_ties():
    r=random.Random(SEED+31)
    b=Batch('Broken_ties')
    for j,(x,y) in enumerate(TIES):
        a=r.random()*tau
        u=r.uniform(.042,.083);v=r.uniform(.017,.04)
        p=[]
        for i in range(38):
            f=i/37; t=tau*(f*1.54-.24)
            dx=u*cos(t)+u*(f-.68)**3*6
            dy=v*sin(t*1.16)+.073*f**8
            xx,yy=xyrotate(x,y,(dx,dy),a)
            p.append((xx,yy,height(x,y)+.00154+.00123*sin(t*2.38)+.0023*f))
        round_cord(b,'cord' if j in (0,4) else 'straw',p,.00128 if j==0 else .00155,6)
        for i in range(4):
            xx,yy,h=r.choice([p[0],p[-1]])
            angle=a+r.uniform(-.6,.6)
            blade(b,'straw',xx,yy,h,angle,r.uniform(.022,.058),.0009,-.001,.0023,.008,5)
    b.done()

def matchbox():
    b=Batch('Spent_matches')
    r=random.Random(SEED+32)
    x,y=-1.974,C+.086
    z=height(x,y)-.00031
    a=.551
    def slat(k,u,v,w,d,lo,hi,turn=0):
        xx,yy=xyrotate(x,y,(u,v),a)
        plank(b,k,xx,yy,w,d,a+turn,z+lo,z+hi)
    slat('stub',0,0,.047,.034,0,.0095)
    slat('paper',.019,0,.047,.032,.0003,.0016)
    for s in [-1,1]:
        slat('bark',0,s*.017,.047,.00085,.001,.009)
        slat('news',.02,s*.0155,.046,.00072,.001,.0079)
        slat('paper',s*.022,.0,.002,.032,.009,.00983)
    slat('stub',.043,0,.0017,.032,.0001,.0081)
    slat('seal',0,0,.041,.028,.00948,.00992)
    slat('ticket',0,0,.037,.025,.00989,.01001)
    for i in range(6):
        slat('seal',-.004+.00094*i,.006-i*.002,.016-i*.00083,.00137,.00996,.01012,.11*i)
    for j in range(5):
        off=-.011+j*.0043
        slat('match',.017,off,.041,.0021,.0017,.0038,.015*j)
        slat('seal',.037,off,.0047,.0035,.0014,.00469)
    for j in range(4):
        ang=r.random()*tau
        u,v=xyrotate(x,y,(r.uniform(-.086,.146),r.uniform(.041,.078)),a)
        h=height(u,v)
        plank(b,'match',u,v,.04,.0021,ang,h-.00027,h+.00181)
        p,q=xyrotate(u,v,(.019,0),ang)
        plank(b,'ash' if j%2 else 'seal',p,q,.0051,.0032,ang,h-.00015,h+.0034)
    b.done()

# One un-realized GN scatter, ten small, distinct broken stones.
# The originals are stowed in the foundation (and Reset Children is on).
def grit():
    r=random.Random(SEED+19)
    variants=bpy.data.collections.new(P+'Chip_library')
    col.children.link(variants)
    for i,c in enumerate(STONE_FLECKS):
        k='chip'+str(i)
        nt,p=material(k,c,r.uniform(.17,.46))
        craft.vary(M[k],value=.46,rough=.21,scale=140)
        b=Batch(k)
        n=5
        p.inputs['Specular IOR Level'].default_value=.245
        p.inputs['Roughness'].default_value=max(.36,p.inputs['Roughness'].default_value)
        z=r.uniform(.00175,.0037)
        a=r.uniform(.0031,.0062)
        outline=torn(r,0,0,a,a*r.uniform(.5,.91),0,n,.19)
        base_ring=b.pts([(x,y,-.0007) for x,y in outline])
        mid=b.pts([(x*.799,y*.799,z*r.uniform(.51,.87)) for x,y in outline])
        if i in (0,2,3,5,7,8):
            # Small shattered slivers draw as angular wedge inclusions.
            b.v.clear()
            tri=b.pts([(outline[j][0],outline[j][1],-.00064) for j in (0,2,4)])
            apex=b.pts([(-a*.13,.0006,z*.62)])[0]
            b.face(k,tri[::-1])
            for j in range(3):b.face(k,(tri[j-1],tri[j],apex))
        else:
            b.join(k,base_ring,mid)
            b.face(k,base_ring[::-1])
            b.face(k,mid)
        ob=b.done(collection=variants)
        ob.location=(i*.02,0,-.32)
    scatter=Batch('Scree')
    # Catch basins and rough, eroded bedding carry gravel of different sizes.
    pockets=[streetspot(r,.097,True) for _ in range(68)]
    joints=[p for p in JOINTS if -6.1<p[0]<7.8 and p[1]<-.55]
    sizes=[]
    for i in range(GRIT):
        t=i/GRIT
        scl=.97
        if t<.26:
            x,y=pockets[i%len(pockets)]
            x+=r.gauss(0,.127)
            y=min(GUTTER_Y-.01,y+r.gauss(0,.056))
            scl=1.21
        elif t<.43:
            x,y=drift(r,i)
            scl=1.16
        elif t<.57:
            x,y,_=r.choice(joints)
            x+=r.gauss(0,.022)
            y=min(-.031,y+r.gauss(0,.083))
        elif t<.765:
            x,y=streetspot(r,.055,True)
            scl=1.31
        elif t<.874:
            x=r.uniform(-2.83,2.38)
            y=r.uniform(C+.024,-2.55)
            scl=.83
        elif t<.94:
            x=r.uniform(.63,1.66)
            y=r.gauss(-3.423,.012) if i%3 else r.gauss(-2.786,.023)
            scl=.64
        else:
            x=r.uniform(A+.015,B-.015);y=r.uniform(C,4)
        if reserved(x,y,.018):x,y=streetspot(r,.049,True)
        z=stone_top(x,y)
        if .36<x<1.71 and -3.63<y<-2.46:
            scl*=.42
            z-=.00024
        scatter.v.append((x,y,z-.00015))
        sizes.append(scl*r.uniform(.47,1.71))
    # Fines only a millimetre or two across settle in the lower hollows
    # of the displaced bedding. Probe the eroded geometry for every sample.
    sand=random.Random(SEED+36)
    eddies=[(.819,-3.423),(.906,-3.423),(.845,-3.408),(.87,-3.435),
            (1.495,-2.786),(1.453,-2.786),(.613,-2.8),(.565,-2.785)]
    for i in range(GROUT_SAND):
        x0,y0=sand.choice(eddies)
        x=sand.gauss(x0,.024)
        y=sand.gauss(y0,.0064 if i%4 else .019)
        scale=sand.uniform(.077,.232)
        scatter.v.append((x,y,stone_top(x,y)-scale*.00052))
        sizes.append(scale)
    # Thin ridges of sorted sand where the seam overflows. Probe each chip.
    for x0,y0,n in [(.573,-2.803,103),(.552,-2.951,58),(1.45,-2.774,105),
                    (1.405,-2.633,53),(.861,-3.435,89),(1.551,-3.219,56),
                    (3.36,-4.388,60),(5.65,-3.84,60),(-1.414,-3.897,54)]:
        for j in range(n):
            x=sand.gauss(x0,.049)
            y=sand.gauss(y0,.007 if j%3 else .021)
            scale=sand.uniform(.15,.58) if x>0 and x<2 else sand.uniform(.55,1.31)
            scatter.v.append((x,y,stone_top(x,y)-.00016*scale))
            sizes.append(scale)
    obj=scatter.done()
    obj.data.attributes.new(P+'diameter','FLOAT','POINT').data.foreach_set('value',sizes)
    ng=bpy.data.node_groups.new(P+'Scree_variants','GeometryNodeTree')
    ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    N=ng.nodes.new;link=ng.links.new
    gi,go=N('NodeGroupInput'),N('NodeGroupOutput')
    inst=N('GeometryNodeInstanceOnPoints')
    info=N('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value=variants
    info.inputs['Separate Children'].default_value=True
    info.inputs['Reset Children'].default_value=True
    inst.inputs['Pick Instance'].default_value=True
    yaw=N('FunctionNodeRandomValue')
    yaw.inputs[3].default_value=tau
    size=N('GeometryNodeInputNamedAttribute')
    size.data_type='FLOAT'
    size.inputs['Name'].default_value=P+'diameter'
    rot=N('ShaderNodeCombineXYZ')
    link(gi.outputs[0],inst.inputs['Points'])
    link(info.outputs[0],inst.inputs['Instance'])
    link(yaw.outputs[1],rot.inputs['Z'])
    link(rot.outputs[0],inst.inputs['Rotation'])
    link(size.outputs[0],inst.inputs['Scale'])
    link(inst.outputs[0],go.inputs[0])
    for node,pos in zip([gi,go,inst,info,yaw,size,rot],[(-400,430),(255,430),(0,430),(-400,217),(-630,-210),(-220,-193),(-390,-69)]):node.location=pos
    obj.modifiers.new(P+'cast','NODES').node_group=ng


# Close paving


# Close corners. Rain lenses, a bit of grass pinned by the stool,
# and one of the discarded flower's drowned, translucent bracts.
def bead(b,r,x,y,z,rad):
    n=23 if rad>.0023 else 13
    ang=r.uniform(0,tau)
    skew=r.uniform(.746,1.0)
    h=rad*r.uniform(.36,.69)
    for j,(rho,t) in enumerate([(.918,-.19),(1,.035),(.857,.51),(.547,.862),(.146,.984)]):
        row=[]
        for i in range(n):
            a=tau*i/n
            radius=rad*rho*(1+.054*cos(a*3+ang)+.024*sin(a*5))
            u=radius*cos(a);v=radius*skew*sin(a)
            row.append((*xyrotate(x,y,(u,v),ang),z+t*h))
        cur=b.pts(row)
        if j:b.join('drops',prev,cur)
        else:b.face('drops',cur[::-1])
        prev=cur
    b.face('drops',cur)

def seed_drops():
    nt,p=material('drops',(.891,.915,.92),.062)
    p.inputs['IOR'].default_value=1.335
    p.inputs['Transmission Weight'].default_value=1
    # Caustics are off on the farm. Pass shadow rays through the bead.
    mix=nt.nodes.new('ShaderNodeMixShader')
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs['Color'].default_value=(.91,.919,.927,1)
    rays=nt.nodes.new('ShaderNodeLightPath')
    nt.links.new(rays.outputs['Is Shadow Ray'],mix.inputs[0])
    nt.links.new(p.outputs[0],mix.inputs[1])
    nt.links.new(clear.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    r=random.Random(SEED+21)
    b=Batch('Beads')
    for x,y,n in [(.88,-3.459,21),(.833,-3.38,9),(.597,-2.863,11),(1.473,-2.687,13),(1.527,-3.224,19),(.52,-2.819,6)]:
        for j in range(n):
            u=x+r.gauss(0,.031);v=y+r.gauss(0,.022)
            if min(abs(v+3.423),abs(v+2.786),abs(u-.7904))<.013:v+=.032
            radius=r.uniform(.00078,.00322) if j%4 else r.uniform(.0031,.0059)
            if hypot(u-.871,v+3.468)<.027:continue
            bead(b,r,u,v,height(u,v)-radius*.01,radius*.83)
    b.done(smooth=True)

def hero_bract():
    r=random.Random(SEED+20)
    nt,p=material('bruise',(.334,.024,.085),.31)
    n=craft._noise(nt,147,4,rough=.58)
    n.inputs['Distortion'].default_value=.62
    c=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n.outputs[0],.283),2.18,True)
    nt.links.new(craft._mix_color(nt,c,(.527,.041,.152),(.187,.012,.038)),p.inputs['Base Color'])
    pressed=craft._noise(nt,536,3,rough=.62).outputs[0]
    bump(nt,p,craft._math(nt,'ADD',pressed,craft._math(nt,'MULTIPLY',c,.66)),.00034)
    p.inputs['Coat Weight'].default_value=.41
    p.inputs['Coat Roughness'].default_value=.104
    material('pinkrib',(.47,.118,.16),.269)
    material('pinkstrand',(.339,.052,.097),.342)
    b=Batch('Single_fallen_bract')
    drops=Batch('Flower_dew')
    x,y=.871,-3.468
    z=height(x,y)
    ang=.765
    def petal(t,v,h=0):
        # Longitudinal arch with lifted heart-shaped shoulders.
        s=sin(t*pi)
        w=.01772*(sin(pi*t**.65)**.795+.009)
        u=.046*(t-.5)+v*v*s*.0034
        d=v*w*(1+.068*sin(27*t+v*3)+.034*cos(71*t))-.004*s
        up=.00017+.0021*(1-s)+.00165*v*v*s*(1+.78*sin(t*13+v*2))+.00036*abs(v)*sin(t*22+v)
        up+=.00039*abs(v)*s*sin(6*v+31*t)+.00018*s*sin(v*10-15*t)
        return (*xyrotate(x,y,(u,d),ang),z+up+h)
    for i in range(41):
        t=i/40
        row=b.pts([petal(t,j/9) for j in range(-9,10)])
        if i:b.join('bruise',row,old,False)
        old=row
    ribbon(b,'pinkrib',[petal(j/40,0,.000094) for j in range(41)],[.00054*(1.2-j/40) for j in range(41)])
    for side in (-1,1):
        for i in range(6):
            t=.055+i*.107+r.uniform(-.023,.019)
            points=[petal(t+.245*(j/10)**1.6,j/11*side,.000064) for j in range(11)]
            ribbon(b,'pinkstrand',points,[.000274*(1.12-j/10) for j in range(11)])
            for start in (4,7):
                pts=[]
                for j in range(5):
                    k=start+j*.792
                    pts.append(petal(t+.245*(k/10)**1.6-.015*j,side*k/11,.000072))
                ribbon(b,'pinkrib',pts,[.000097,.000088,.000067,.000043,.00001])
    u,v,h=petal(0,0)
    cylinder_between(b,'petiole',(u-.005,v-.004,z+.0004),(u,v,h),.00038,.00041)
    for t,v,rad in [(.42,-.41,.00185),(.61,.544,.00122),(.55,-.521,.00075),(.292,.162,.00081)]:
        bead(drops,r,*petal(t,v),rad)
    bloom=b.done()
    skin=bloom.modifiers.new(P+'petal_skin','SOLIDIFY')
    skin.thickness=.000117
    drops.done(smooth=True)
    # A soaked centre stays stuck while the dry edge catches the gust.
    bloom.shape_key_add(name=P+'resting')
    bloom.data.shape_keys.name=P+'petal_breath'
    lift=bloom.shape_key_add(name=P+'peel_back')
    for pt in lift.data:
        u=(pt.co.x-x)*cos(ang)+(pt.co.y-y)*sin(ang)
        w=max(0,(u-.011)/.012)**2
        pt.co.z+=w*.00188
        pt.co.x-=w*.00059
    for t,v in ((1,.08),(17,0),(29,.14),(34,.79),(38,.25),(43,.44),(53,.07),
                (72,.02),(87,.38),(94,1),(101,.12),(106,.31),(116,0),(120,.05)):
        lift.value=v
        lift.keyframe_insert('value',frame=t)
    bloom.data.shape_keys.animation_data.action.name=P+'petal_draft'

def close_grass():
    b=Batch('Lodged_grass')
    r=random.Random(SEED+22)
    x,y=1.473,-2.774
    for j in range(4):
        a=1.89+.38*j
        blade(b,r.choice(['rush','lichen','sedge']),x+r.uniform(-.004,.004),y,height(x,y)-.0012,
              a,r.uniform(.033,.096),r.uniform(.0022,.0054),.00172,r.uniform(.0051,.0098),.013,12)
    blade(b,'sedge',.817,-3.418,W-.002,-1.29,.051,.0032,.00323,.0061,-.032,13)
    blade(b,'rush',.817,-3.418,W-.002,-1.75,.034,.0021,.00355,.0026,-.002,12)
    b.done()


# Moving debris and runoff


def plateau(center,travel,radius):
    x0,y0,s,z=WATER_GRID
    x,y=center
    best=10; point=None
    for i in range(-9,10):
        for j in range(-9,10):
            a=x+i*s; d=y+j*s
            if i*i+j*j>best:continue
            if reserved(a,d,radius+travel+.014):continue
            min_x=int((a-radius-x0)/s);max_x=int((a+radius+travel-x0)/s)+2
            min_y=int((d-radius-.066-y0)/s);max_y=int((d+radius+.023-y0)/s)+2
            if max_y>len(z):continue
            if z[min_y:max_y,min_x:max_x].min()>=WATER_Z-.00002:
                best=i*i+j*j;point=(a,d)
    return point

def carry(ob,x,y,z,a,travel,turn,dy,r,catch=False):
    delay=r.randint(-4,5)
    for t,f,twist in [(1,0,0),(24+delay,.105,.21),(41+delay,.399,.31),(58+delay,.495,.74),
                      (82+delay,.609,.5),(102+delay,.913,.93),(120,1,1)]:
        if catch:f=min(1,1.68*f)
        ob.location=x+travel*f,y+dy*f+.007*sin(f*pi*3),z
        ob.rotation_euler[2]=a+turn*twist+.087*sin(f*11)
        ob.keyframe_insert(data_path='location',frame=t)
        ob.keyframe_insert(data_path='rotation_euler',index=2,frame=t)
    ob.animation_data.action.name=ob.name+'_drift'

def flotsam():
    count=0
    for i,area in enumerate(DRIFT_AREAS):
        r=random.Random(SEED+80+i)
        pink=i in (1,3,8)
        length=r.uniform(.071,.142) if not pink else r.uniform(.034,.051)
        travel=r.uniform(.11,.291)
        pt=plateau(area,travel,.65*length)
        if not pt:
            travel*=.61
            length*=.81
            pt=plateau(area,travel,.69*length)
        if not pt:continue
        b=Batch('Adrift_%02d'%i)
        leaf(b,r,0,0,-.00087,r.uniform(-.3,.3),length,pink,True)
        ob=b.done()
        carry(ob,*pt,WATER_Z,r.random()*tau,travel,r.uniform(-1.08,1.45),r.uniform(-.058,-.017),r)
        count+=1
    print('ROAD moving leaves on pools',count)

def gutters_run():
    r=random.Random(SEED+24)
    for i,(lo,hi) in enumerate(GT):
        if lo< -8 or lo>7:continue
        b=Batch('Runoff_%02d'%i)
        length=r.uniform(.038,.078)
        leaf(b,r,0,0,-.00035,.083,length,i in (6,7,8))
        x=lo-r.uniform(.416,.851)
        if lo>B:x=max(B+.067,x)
        carry(b.done(),x,C-.032,Z+.00028,-.26,lo-x-.021,.63,-.013,r,True)
    # Small moving rafts of grey foam. No self illumination.
    nt,p=material('froth',(.337,.314,.253),.18)
    p.inputs['IOR'].default_value=1.33
    p.inputs['Transmission Weight'].default_value=.35
    n=0
    for i,(lo,hi) in enumerate(GT):
        if lo< -8 or lo>7:continue
        for j in range(3):
            x=lo-r.uniform(.16,1.85)
            if lo>B:x=max(B+.012+r.uniform(.01,.106),x)
            b=Batch('Foam_%02d_%d'%(i,j))
            for _ in range(r.randint(6,17)):
                u,v=r.gauss(0,.034),r.gauss(0,.006)
                rad=r.uniform(.0018,.0053)
                profile(b,r.choice(['drops','froth','drops']),u,v,
                        [(rad,-.00063),(rad,.00025),(.76*rad,.56*rad),(.3*rad,.688*rad)],7,caps=True)
            travel=min(r.uniform(.25,.89),lo-x-.079)
            carry(b.done(smooth=True),x,C-r.uniform(.02,.042),Z+.00031,0,travel,r.uniform(-.19,.26),-.004,r)
            n+=1
    print('ROAD foam groups',n)


# Round two. The hollowed stone that catches drops outside the washbowl.
# All fourteen meshes have local origins on the water plane. Six use a travelling
# capillary wave shader with separate arrival times. The ground under the
# film is opaque. Very thin films also pass some of the substrate shading.
def skim(name,arrivals=(),offset=(0,0,0),radius_scale=1):
    nt,p=material(name,(.059,.054,.046),.064)
    N=nt.nodes.new
    link=nt.links.new
    def op(kind,a,b=None):return craft._math(nt,kind,a,b)
    def add(a,b):return op('ADD',a,b)
    def mul(a,b):return op('MULTIPLY',a,b)
    def mask(val,start,rate):return craft._math(nt,'MULTIPLY',add(val,-start),rate,True)
    p.inputs['IOR'].default_value=1.369
    p.inputs['Specular IOR Level'].default_value=.67
    # In close-up, the damp rock beneath remains visible through a thin
    # clear sheet. The crown of its upturned meniscus catches a fine line.
    near=name in ('skim_left','skim_right','skim')
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    grit=craft._noise(nt,182,2.2,coords=pos,rough=.61).outputs[0]
    fleck=craft._noise(nt,387,1.9,coords=pos,rough=.46).outputs[0]
    tint=craft._mix_color(nt,mask(grit,.271,2.4),(.029,.024,.021),(.09,.078,.068))
    if near:
        tint=craft._mix_color(nt,mask(fleck,.427,1.84),tint,(.108,.094,.079))
    link(craft._mix_color(nt,mask(fleck,.658,6.8),tint,(.141,.125,.098)),p.inputs['Base Color'])
    link(add(.034,mul(.064,grit)),p.inputs['Roughness'])
    breeze=craft._noise(nt,23,2,coords=pos,dims='4D',rough=.36)
    for fr in (1,120):
        breeze.inputs['W'].default_value=.014*fr
        breeze.inputs['W'].keyframe_insert('default_value',frame=fr)
    surface=add(mul(.55,breeze.outputs[0]),mul(.021,grit))
    if arrivals:
        origin=N('ShaderNodeTexCoord').outputs['Object']
        dist=N('ShaderNodeVectorMath')
        dist.operation='DISTANCE'
        dist.inputs[1].default_value=offset
        link(origin,dist.inputs[0])
        rad=N('ShaderNodeValue')
        rad.label='Secondary drop radius'
        amp=N('ShaderNodeValue')
        amp.label='Damping at wet edge'
        for i,start in enumerate(arrivals):
            interval=arrivals[i+1]-start if i+1<len(arrivals) else 20
            for t,r,h in ((-1,0,0),(0,.002,.35),(2,.013,1),(6,.032,.59),(10,.046,.18),(16,.068,0)):
                if t>0 and t>=interval-2:continue
                for sock,value in ((rad.outputs[0],r*radius_scale),(amp.outputs[0],h)):
                    sock.default_value=value
                    sock.keyframe_insert('default_value',frame=start+t)
        delta=op('SUBTRACT',dist.outputs[1],rad.outputs[0])
        tail=mask(op('ABSOLUTE',delta),.016,-62.5)
        train=mul(op('COSINE',mul(delta,612.)),mul(tail,tail))
        surface=add(surface,mul(mul(amp.outputs[0],train),.69))
    bump(nt,p,surface,.00086 if near else .00063,.78)
    if near:
        clear=N('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value=(.681,.697,.721,1)
        mix=N('ShaderNodeMixShader')
        mix.inputs[0].default_value=.341
        link(p.outputs[0],mix.inputs[1])
        link(clear.outputs[0],mix.inputs[2])
        link(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    nt.animation_data.action.name=P+name+'_capillary'
    for fc in nt.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='LINEAR'

def wash_mesh(r,i,x,y,u,v,a,kind):
    b=Batch('Dished_stone_%02d'%i)
    z=stone_top(x,y)
    n=118
    # The water disappears into the rock along the perimeter.
    phase=r.uniform(-pi,pi)
    outline=[]
    for j in range(n):
        t=tau*j/n
        f=1+.174*cos(3*t+phase)+.116*sin(5*t-1)+.048*sin(9*t+phase)+.027*cos(15*t-1.7*phase)
        f+=.019*sin(19*t+phase)+r.uniform(-.012,.012)
        t+=.028*sin(4*t+phase)+.041*sin(7*t-.41)+.015*cos(13*t)
        outline.append(xyrotate(0,0,(cos(t)*u*f,sin(t)*v*f),a))
    edge=[(1.019,-.00083),(.993,.00024),(.971,0)]
    if i<4:edge=[(1.041,-.00073),(1.005,.00034),(.993,.000395),(.98,0)]
    for j,(s,h) in enumerate(edge):
        ring=b.pts([(p*s,q*s,h+r.uniform(-.00011,.00013) if j==1 else h) for p,q in outline])
        if j:b.join(kind,old,ring)
        old=ring
    b.face(kind,ring)
    ob=b.done()
    ob.location=(x,y,z+.00061)
    traces=Batch('Wick_%02d'%i)
    for j in range(21):
        p,q=r.choice(outline)
        s=r.uniform(1.04,1.32)
        px=x+p*s;py=y+q*s
        d=r.uniform(.0016,.007)
        k=r.choice(['splash','rubberwet','splash','soles'])
        layer(traces,k,torn(r,px,py,d,d*r.uniform(.41,1),a,12),stone_top(px,py)+r.uniform(.000053,.00019))
    traces.done()

def hairline(b,r,x,y,a,length):
    path=[]
    wd=[]
    angle=a
    z0=stone_top(x,y)
    for j in range(39):
        f=j/38
        z=stone_top(x,y)
        if abs(z-z0)>.00047:break
        path.append((x,y,z+.000115))
        wd.append(r.uniform(.00123,.00225)*(1.09-f**2))
        if j%5==0:angle=a+r.uniform(-.69,.69)
        t=angle+r.uniform(-.54,.57)
        x+=length/38*cos(t);y+=length/38*sin(t)
    if len(path)<2:return
    ribbon(b,'beds',path,[w*r.uniform(1.42,2.87) for w in wd])
    ribbon(b,'sink',[(u,v,z+.000051) for u,v,z in path],wd)
    if len(path)<15:return
    x,y,z=path[r.randint(8,14)]
    branch=[(x,y,z+.00014)]
    for j in range(13):
        t=a+r.uniform(.23,1.51)
        x+=.004*cos(t);y+=.004*sin(t)
        branch.append((x,y,stone_top(x,y)+.000177))
    ribbon(b,'split',branch,[.0011*(1-j/14) for j in range(14)])

def runoff_detail():
    r=random.Random(SEED+201)
    skim('skim')
    skim('skim_left',(14,58,110))
    skim('skim_right',(-4,40,85))
    # Roughly sixteen frames of free fall from the awning edge. Match
    # LIFE's shedding sequence without importing or relying on that layer.
    skim('hem_W',(13,27,52,59,83,125),(.102,.058,0),1.31)
    skim('hem_stool',(23,45,73,104,117),(-.057,-.011,0),1.17)
    skim('hem_mid',(18,35,65,92,101,130),(-.113,-.01,0),1.35)
    skim('nose',(9,63,104),(.011,-.008,0),.87)
    for i,data in enumerate([(.593,-2.918,.082,.043,.74,'skim_left'),
                  (1.411,-2.675,.061,.04,-.41,'skim_right'),
                  (.845,-3.351,.061,.033,1.06,'skim'),
                  (1.552,-3.218,.063,.037,-.73,'skim'),
                  (1.431,-3.813,.132,.055,.12,'skim'),
                  (.684,-3.528,.093,.046,.23,'skim')]):
        wash_mesh(r,i,*data)
    b=Batch('Hairlines')
    for p in ((.505,-2.804,-1.016,.252),(.651,-2.801,-.38,.137),
              (1.514,-2.604,-2.02,.212),(1.529,-3.403,1.18,.254),(.925,-3.445,-1.76,.086)):
        hairline(b,r,*p)
    b.done()
    # Scattered dew turns the shallow boundary into broken points of light.
    dew=Batch('Cast_off_spray')
    dew_r=random.Random(SEED+552)
    for x,y,n in [(.568,-2.979,7),(.629,-2.861,7),(1.423,-2.722,6),
                  (1.458,-2.603,6),(.853,-3.451,5),(1.556,-3.174,5)]:
        for j in range(n):
            px=x+dew_r.gauss(0,.014)
            py=y+dew_r.gauss(0,.0048)
            rad=dew_r.uniform(.00083,.00216) if j else dew_r.uniform(.0026,.00391)
            bead(dew,dew_r,px,py,stone_top(px,py)-.000062,rad)
    dew.done(smooth=True)
    b=Batch('Tide_at_stool')
    for j in range(85):
        a=r.uniform(0,tau)
        d=r.uniform(.183,.29)
        x=1.30+d*cos(a)
        y=-3.63+d*sin(a)
        h=stone_top(x,y)+r.uniform(.00007,.00016)
        w=r.uniform(.0012,.0074)
        layer(b,r.choice(['splash','splash','ironwash','soles']),torn(r,x,y,w,w*.8,a,13),h)
    b.done()


def wind_lift(o,weights,amount,lag):
    """Pinned edges stay down. Independent wind response at the free tips."""
    o.shape_key_add(name=P+'still')
    o.data.shape_keys.name=o.name+'_flex'
    key=o.shape_key_add(name=P+'lift')
    for pt,f in zip(key.data,weights):
        pt.co.x+=amount*f
        pt.co.y+=amount*.22*f
        pt.co.z+=amount*.53*f
    for t,v in ((-4,.21),(12,.04),(22,.19),(33,.87),(39,.43),(44,.76),(57,.09),
                (71,0),(82,.23),(91,1),(98,.32),(104,.48),(116,.08),(126,.16)):
        key.value=v
        key.keyframe_insert('value',frame=t+lag)
    o.data.shape_keys.animation_data.action.name=o.name+'_gusts'

def seam_plants(r):
    # Small tufts grow out of the washed-out joint under the counter and
    # behind the stool. Only the tips respond, with no animated transforms.
    for j,(x,y,direction) in enumerate([(.541,-2.786,-1.14),(1.522,-2.786,2.11),
                (1.337,-3.384,1.7),(.797,-3.423,-.88),(-.97,-3.928,2.01),
                (-1.655,-3.901,1.44),(-.13,-3.565,1.69)]):
        b=Batch('Windgrass%02d'%j)
        w=[]
        for k in range(r.randint(4,7)):
            a=direction+r.uniform(-1.37,1.33)
            ln=r.uniform(.019,.058)
            h=r.uniform(.006,.012)
            blade(b,r.choice(['sprout','rush','sedge','lichen']),x+r.uniform(-.003,.003),y,
                  W-.005,a,ln,r.uniform(.0016,.0045),h,r.uniform(.003,.009),r.uniform(-.011,.014),9)
            w.extend([ln/.058*(i/9)**1.9 for i in range(10) for _ in range(3)])
        wind_lift(b.done(),w,.0066,j-2)

def half_shell(b,r,x,y,a,large):
    """Dark ridged seed hulls, some turned over to expose the fibrous inside."""
    z=stone_top(x,y)
    if z<.113:return
    back=r.random()<.44
    w=r.uniform(.0032,.0043)
    length=r.uniform(.013,.019)
    curve=r.uniform(-.002,.002)
    m=8 if large else 5
    for i in range(m+1):
        t=i/m
        side=w*(.084+sin(pi*t**.726)**.615)
        up=sin(pi*t)*w*.69
        row=[]
        for s in (-1,-.72,0,.72,1):
            h=(1-abs(s)**1.6 if back else abs(s)**1.65)*up
            row.append((*xyrotate(x,y,((t-.5)*length,curve*t*t+s*side),a),
                        z+.00027+h+r.uniform(-.00017,.00019)+.00075*t**4))
        ring=b.pts(row)
        if i:
            for k in range(4):
                key=('husk' if back else 'kernel') if k in (1,2) else ('rib' if back else 'husk')
                b.face(key,[prev[k],ring[k],ring[k+1],prev[k+1]])
        prev=ring

def band(b,r,x,y,a,s):
    pts=[]
    for j in range(41):
        t=j*tau/40
        p,q=xyrotate(x,y,((.03*cos(t)+.004*cos(3*t+.82))*s,
                           (.014*sin(t)+.006*sin(2*t+.67))*s),a)
        h=max(stone_top(x,y)-.001,stone_top(p,q))
        pts.append((p,q,h+.00081+.0016*max(0,sin(t*3.0))**7))
    round_cord(b,'rubber_band',pts,.00113,5)

def spring_onion(b,r,x,y,a):
    # The outer skin of a chopped onion curls back on itself.
    z=stone_top(x,y)
    rad=r.uniform(.0047,.0078)
    arc=r.uniform(.69,.99)
    for j in range(13):
        t=arc*j*tau/12
        h=.004+.00094*sin(3*t+.48)
        row=b.pts([(*xyrotate(x,y,(cos(t)*u,.71*sin(t)*u),a),z+v)
                   for u,v in [(rad,-.00015),(rad,h),(.77*rad,h+.00009),(.76*rad,.00003)]])
        if j:
            for q,key in enumerate(['sprout','pith','sedge']):
                b.face(key,[old[q],row[q],row[q+1],old[q+1]])
        else:b.face('pith',row[::-1])
        old=row
    b.face('pith',row)

def small_litter(r):
    for k,c in [('kernel',(.394,.261,.105)),('husk',(.051,.026,.015)),('pith',(.301,.337,.103)),
                ('rubber_band',(.307,.089,.038)),('chilli',(.28,.036,.009)),('porcelain',(.398,.393,.327)),
                ('cobalt',(.035,.083,.154))]:
        nt,p=material(k,c,.31)
        craft.vary(M[k],value=.39,rough=.35,scale=149)
        bump(nt,p,craft._noise(nt,382,2.4).outputs[0],.00015)
    b=Batch('Split_seed_hulls')
    for x,y,n in [(.55,-2.838,4),(1.449,-2.624,4),(.89,-3.443,4),(1.521,-3.263,4),
                  (-1.33,-3.842,8),(-1.17,-3.541,6),(-.637,-3.308,7),(-1.79,-3.894,6)]:
        for i in range(n):
            half_shell(b,r,r.gauss(x,.031),r.gauss(y,.012),r.uniform(0,tau),x>0)
    ob=b.done()
    skin=ob.modifiers.new(P+'shell','SOLIDIFY')
    skin.thickness=.00035
    b=Batch('Supper_leavings')
    for x,y,a in [(.639,-3.052,.19),(.619,-3.046,-2.1),(1.48,-2.622,1.06),
                  (-1.495,-3.879,-.9),(-1.161,-3.816,2.47),(-1.172,-3.826,2.07),
                  (-.696,-3.486,.178),(-.703,-3.471,.67),(-.558,-3.334,-.41)]:
        spring_onion(b,r,x,y,a)
    for x,y,a,s in [(1.473,-2.702,-1.44,.83),(-1.459,-3.846,.51,1.26),(-.383,-3.273,-.72,1.08)]:
        band(b,r,x,y,a,s)
    for x,y,a in [(.581,-2.963,-.26),(-.539,-3.364,1.1),(-1.235,-3.885,.31),
                  (-1.955,-3.76,-.65),(-.705,-3.246,.58),(1.492,-3.239,.83)]:
        h=stone_top(x,y)+.00073
        def point(d):return (*xyrotate(x,y,(d,0),a),h)
        cylinder_between(b,'match',point(-.027),point(.026),.00093,.00084,7)
        cylinder_between(b,'rib',point(.026),point(.035),.00084,.00016,7)
        cylinder_between(b,'kernel',point(-.032),point(-.027),.00012,.00093,7)
    # Wet crumbs tend to lie in pairs or in the grain of the slab.
    for x,y,n in [(.91,-3.485,7),(.644,-3.025,9),(1.411,-2.614,8),(1.481,-3.21,9),
                  (-1.23,-3.85,13),(-.714,-3.485,12),(-.588,-3.346,11),(-1.772,-3.858,13)]:
        for j in range(n):
            u=r.gauss(x,.021);v=r.gauss(y,.013)
            w=r.uniform(.0011,.0036)
            z=stone_top(u,v)
            k=r.choice(['chilli','husk','kernel','stub','ricepaper','sprout'])
            b.prism(k,torn(r,u,v,w,w*r.uniform(.35,.93),r.uniform(0,tau),5),z-.00031,z+r.uniform(.00059,.00163))
    # Broken blue rim of an old soup bowl. Unglazed clay cuts on either side.
    for x,y,ang,span in [(-1.743,-3.882,1.87,.83),(-1.706,-3.847,-2.74,.38),
                         (-.509,-3.249,.72,.59),(-.552,-3.263,-.58,.35)]:
        z=stone_top(x,y)
        for i in range(12):
            t=(i/11-.5)*span
            row=[]
            depth=.012*(.96-.86*abs(t/span)*2)+r.uniform(.004,.008)
            for d,h in [(-depth,.0004),(-.008,.0031),(-.006,.0037),(-.004,.0046),
                        (-.0024,.0052),(-.0005,.0054),(0,.0041),(-.0007,.002),(-depth,-.001)]:
                row.append((*xyrotate(x,y,((.079+d)*cos(t)-.079,(.079+d)*sin(t)),ang),z+h))
            cur=b.pts(row)
            if i:
                for j in range(8):
                    b.face('cobalt' if j in (1,3,6) else 'porcelain',[cur[j],old[j],old[j+1],cur[j+1]])
                b.face('stub',[old[-1],cur[-1],cur[0],old[0]])
            else:b.face('stub',cur)
            old=cur
        b.face('stub',cur[::-1])
    b.done()
    b=Batch('Drowned_blossoms')
    for i,(x,y,a,ln,pink) in enumerate([
        (.467,-2.921,1.54,.036,1),(1.389,-2.626,.57,.024,1),(1.529,-3.285,2.2,.032,1),
        (.854,-3.39,-2.13,.028,1),(1.005,-3.771,.57,.06,0),(1.37,-3.821,1.44,.036,1),
        (-1.219,-3.466,-.39,.079,0),(-1.635,-3.95,.17,.085,0),(-.689,-3.341,.65,.036,1),
        (-1.363,-3.943,2.69,.068,0),(-.151,-3.299,.3,.039,1),(-.84,-3.52,1.74,.056,0)]):
        z=stone_top(x,y)
        start=len(b.v)
        leaf(b,r,x,y,z,a,ln,pink,True)
        if i%3!=1:
            b.v[start:]=[(u,v,z+.00026+.36*(h-z)) for u,v,h in b.v[start:]]
    b.done(smooth=True)

def post_dirt(r):
    b=Batch('Apron_spatter')
    marks=[]
    for x,y,w,d,angle in [(-1.55,-3.39,.88,.64,-7),(.292,-3.215,.382,.313,-16),(3.034,-2.04,.84,1.14,4)]:
        for i in (-1,1):
            for j in (-1,1):
                marks.append(xyrotate(x,y,(i*(w/2-.06),j*(d/2-.06)),angle*pi/180))
    for j in range(4):
        a=(61+90*j)*pi/180
        marks.append((-.783+.208*cos(a),-3.767+.208*sin(a)))
    for x,y in marks:
        for j in range(23):
            u,v=xyrotate(x,y,(r.uniform(.024,.081),0),r.uniform(-pi,pi))
            radius=r.uniform(.0025,.014) if j else .028
            z=stone_top(u,v)
            k=r.choice(['ironwash','cinders','soles','soles','splash','soles_dry'])
            layer(b,k,torn(r,u,v,radius,radius*.74,r.uniform(0,tau),11),z+r.uniform(.000045,.000195))
    for j in range(130):
        x=r.uniform(-2.04,1.84);y=-2.54-r.uniform(.002,.077)
        rad=r.uniform(.0012,.0091)
        layer(b,r.choice(['soles','cinders','splash','ironwash']),torn(r,x,y,rad*1.8,rad,0,12),stone_top(x,y)+r.uniform(.00004,.00014))
    b.done()

def seats_detail():
    r=random.Random(SEED+208)
    # Heel-flattened gum pushed into the mineral grain and ground-in
    # crumbs along the high edges. Most of each stain is at stone level.
    b=Batch('Trampled_gum')
    gum=random.Random(SEED+347)
    for x,y,w in [(-1.626,-4.046,.021),(-1.173,-3.919,.015),(-.47,-3.406,.014),
                  (-.263,-3.77,.018),(-.167,-3.134,.02),(3.782,-3.711,.026)]:
        a=gum.uniform(0,tau)
        level=stone_top(x,y)
        p=torn(gum,x,y,w,w*.647,a,21,.207)
        low=b.pts([(u,v,level-.00058) for u,v in p])
        high=b.pts([(x+(u-x)*.91,y+(v-y)*.89,level+gum.uniform(.00034,.00114)) for u,v in p])
        b.join('cinders',low,high)
        b.face(gum.choice(['gum','soles_dry','stub']),high)
        for i in range(8):
            u,v=gum.choice(p)
            layer(b,gum.choice(['beds','milk_lime','dried_mud']),torn(gum,u,v,.0031,.0026,a,7),level+.00119)
    b.done()
    seam_plants(r)
    small_litter(r)
    post_dirt(r)
    for i,data in enumerate([(-1.37,-3.75,.197,.108,.21,'hem_W'),
             (-1.931,-3.709,.182,.082,-.396,'skim'),(-.788,-3.651,.147,.126,.42,'hem_stool'),
             (-.517,-3.241,.147,.081,.47,'skim'),(.078,-3.648,.182,.094,-.18,'hem_mid'),
             (-1.131,-3.159,.131,.083,1.44,'skim'),(-.018,-3.039,.186,.067,-1.07,'skim'),
             (-1.296,-4.026,.098,.043,.06,'nose')]):
        wash_mesh(r,i+6,*data)


# Road repairs. A cold roller patch, the edges of two reinstated service
# trenches, and tread-block impressions disappearing into the wheel ruts.
def tar_wear(r):
    for key,tint in [('ashfill',(.149,.14,.125)),('slag',(.079,.079,.084)),('shale',(.12,.103,.081))]:
        mineral(key,tint,True)
    for key,tint in [('kaolin',(.264,.232,.155)),('faded',(.162,.151,.119)),('yellow_earth',(.192,.115,.055))]:
        nt,p=material(key,tint,.422)
        craft.vary(M[key],hue=.016,value=.61,rough=.38,scale=23)
        bump(nt,p,craft._noise(nt,147,3).outputs[0],.00222)
    b=Batch('Roller_repairs')
    for i,(x,y,u,v,a,k) in enumerate([(-3.61,-6.31,.636,.271,-.23,'shale'),
            (-1.674,-7.963,.852,.354,.19,'slag'),(-.395,-8.691,.421,.195,.44,'ashfill'),
            (4.61,-5.911,.71,.266,-.14,'slag'),(5.157,-8.642,.56,.287,-.48,'shale'),
            (3.115,-7.495,.531,.228,.32,'ashfill')]):
        outline=torn(r,x,y,u,v,a,94,.051,.34)
        layer(b,'old_pitch',[(x+1.038*(p-x),y+1.115*(q-y)) for p,q in outline],Z+.00089)
        b.prism(k,outline,Z-.00042,Z+.00107)
        for j in range(42):
            p,q=r.choice(outline)
            u1=x+(p-x)*r.uniform(.97,1.12)
            v1=y+(q-y)*r.uniform(.94,1.24)
            width=r.uniform(.008,.055)
            layer(b,r.choice([k,'cinders','sealer','coldpatch']),torn(r,u1,v1,width,width*.49,
                    a+r.uniform(-.38,.82),10,.24),Z+r.uniform(.00111,.00134))
    for x0,y0,tilt,ln in [(-2.978,-4.775,.52,3.97),(3.112,-5.257,.159,4.87)]:
        # Two passes of the saw. Some squeezed-out bitumen stands proud
        # of the chips, in other places the patch is fretted to the stone.
        paths=[[] for _ in range(4)]
        widths=[[] for _ in range(4)]
        for j in range(85):
            t=j/84
            x=x0+tilt*t*ln+.02*sin(13*t)+.011*sin(64*t)
            y=y0-ln*t
            if reserved(x,y,.155):
                for path,wd,key in zip(paths,widths,['old_pitch','slag','cinders','sealer']):
                    if len(path)>1:ribbon(b,key,path,wd)
                    path.clear();wd.clear()
                continue
            for l,(dx,w) in enumerate([(0,.26),(0,.208),(-.092,.019),(.135,.027)]):
                p=x+dx+r.uniform(-.013,.014)
                paths[l].append((p,y,Z+.00139+l*.00005))
                widths[l].append(w*r.uniform(.83,1.16) if l<2 else w*r.uniform(.11,1.37))
        for path,wd,key in zip(paths,widths,['old_pitch','slag','cinders','sealer']):
            if len(path)>1:ribbon(b,key,path,wd)
    b.done()
    # Two old dribbles from bicycle hubs and a patch close to the cover.
    b=Batch('Water_shedding_pitch')
    stains=random.Random(SEED+211)
    for x,y,ang,w in [(-2.087,-6.131,.72,.22),(-.508,-8.849,.361,.157),
                      (4.121,-7.642,-.22,.216),(5.461,-8.083,-.603,.122)]:
        for j in range(16):
            size=1 if not j else stains.uniform(.041,.276)
            u=x if not j else x+stains.gauss(0,w*.72)
            v=y if not j else y+stains.gauss(0,w*.42)
            if reserved(u,v,w*size):continue
            layer(b,'oil',torn(stains,u,v,w*size,w*size*.581,ang,53 if j==0 else 13,.186),Z+.00181+j*.000006)
    b.done()
    b=Batch('Remnants_of_lime')
    # A flaking, incomplete edge marking. Gaps run longer than surviving paint.
    for x,n in [(-5.97,17),(-5.21,7),(-4.58,23),(-3.36,8),(-3.09,23),(-1.59,12),(-.74,11),
                (.45,15),(1.11,4),(1.84,18),(2.64,6),(5.86,19),(6.94,7)]:
        for j in range(n):
            x+=.024
            y=-5.152+.021*x+.008*sin(x*4.68)
            if reserved(x,y,.06) or r.random()<.17:continue
            for t in (-1,0,1):
                if r.random()<.19:continue
                layer(b,r.choice(['kaolin','faded','faded','eroded']),torn(r,x,y+.024*t+r.uniform(-.008,.008),
                   r.uniform(.007,.026),r.uniform(.006,.019),.03,11,.329,.59),Z+r.uniform(.00158,.00174))
    b.done()

def pressed_mud(r):
    # Twin herringbone marks from a loaded cart and narrow bicycle sipes.
    b=Batch('Clay_tracks')
    for i,(x,y,a,bend,n,w) in enumerate([(-3.971,-7.294,-.04,-.008,49,.086),
            (-2.827,-8.846,.05,.0045,62,.067),(-1.268,-9.834,.19,.0042,45,.044),
            (2.337,-5.607,-.71,.009,78,.087),(3.319,-8.366,-.34,.0056,63,.064),
            (5.125,-6.373,-1.895,.017,55,.056),(4.339,-4.263,1.973,-.016,68,.063)]):
        step=.054 if w>.06 else .042
        for j in range(n):
            x+=step*cos(a);y+=step*sin(a)
            a+=bend
            if reserved(x,y,.104) or not (-6.5<x<7.21):continue
            strength=.33+.55*(.5+.5*sin(j*.31+2.36*i))
            for side in (-1,1):
                if r.random()>strength:continue
                u,v=xyrotate(x,y,(side*.004,.284*w*side),a)
                z=Z+.00178 if y<GUTTER_Y else stone_top(u,v)+.00033
                key=r.choice(['yellow_earth','dried_mud','dried_mud','cinders','clay','rubber'])
                layer(b,key,torn(r,u,v,.0124,w*r.uniform(.235,.377),a+side*.57,11,.224,.45),z)
                if r.random()<.57:
                    p,q=xyrotate(u,v,(r.uniform(-.024,.031),side*w*r.uniform(.21,.82)),a)
                    layer(b,r.choice(['dried_mud','rubber','clay']),torn(r,p,q,r.uniform(.004,.018),
                          .007,a,7,.33),z+.000083)
    b.done()

def drawdown(r):
    # A silt edge upstream of each grate. Fine lines of pale suspended clay
    # break up into islands, accumulate in seams, then vanish into the slots.
    b=Batch('High_water')
    for x0,x1 in [(-7,2.38),(5.84,7.95)]:
        for j in range(round((x1-x0)*25)):
            x=x0+j*.04
            if any(lo-.006<x<hi+.006 for lo,hi in GT):continue
            y=C-.12-.02*sin(12*x)-.016*cos(5.19*x)-.014*sin(29*x)
            w=r.uniform(.022,.141)
            z=stone_top(x,y)
            if z<Z-.0024:continue
            k=r.choice(['cinders','soles','dried_mud','soles_dry','cinders','old_pitch'])
            layer(b,k,torn(r,x,y,w,w*r.uniform(.08,.33),.128*sin(x*6),
                            22,.282),z+r.uniform(.00006,.00035))
            for t in range(2):
                a=x+r.uniform(-.052,.052);d=y+r.uniform(-.067,.019)
                z=stone_top(a,d)
                layer(b,r.choice(['rubberwet','ochre','soles','cinders','clay']),torn(r,a,d,
                         r.uniform(.007,.032),r.uniform(.002,.009),-.07,8),z+r.uniform(.00026,.00049))
    b.done()
    b=Batch('Pulp_and_grass')
    for center,spread in [(-5.68,.28),(-4.857,.37),(-3.785,.19),(-2.08,.19),(-1.412,.19),
                     (-.868,.074),(-.145,.193),(1.46,.27),(2.29,.081),(6.24,.39),(6.821,.17)]:
        for j in range(r.randint(8,15)):
            x=r.gauss(center,spread*.55);y=C-r.uniform(.068,.235)
            if A<x<B:continue
            z=max(Z-.0019,stone_top(x,y))
            a=r.uniform(-.53,.54) if j%3 else r.uniform(-pi,pi)
            if j%5==0:
                blade(b,r.choice(['sedge','lichen','petiole']),x,y,z-.001,a,r.uniform(.056,.131),
                      r.uniform(.004,.01),.0016,r.uniform(.003,.012),r.uniform(-.029,.024))
                continue
            w=r.uniform(.01,.042)
            k=r.choice(['lichen','leaf1','leaf6','leaf2','leaf4','leaf7','leaf9','bark','stub'])
            b.prism(k,torn(r,x,y,w,w*r.uniform(.224,.63),a,9,.33),z-.00079,z+r.uniform(.0005,.0027))
    b.done()

def alley_details(r):
    b=Batch('Caught_along_setts')
    # The open lane breaks up the kerb. Wash traces run to the threshold,
    # with a few fallen leaves turning up along the side of the crossing.
    for j in range(30):
        x,y,dev=r.choice([(3.38,-4.092,.11),(5.572,-3.862,.183),
                     (4.734,-4.374,.14),(5.429,-1.516,.27),(3.828,-2.965,.13),
                     (4.328,-.784,.23),(5.613,1.14,.197)])
        x+=r.gauss(0,dev*.63);y+=r.gauss(0,dev)
        x=min(B-.078,x)
        z=height(x,y)
        leaf(b,r,x,y,z+.00008,r.uniform(-pi,pi),r.uniform(.058,.144),j%8==1)
        for t in range(5):
            p=r.gauss(x,.103);q=r.gauss(y,.131)
            if p>B-.064:continue
            k=r.choice(['dried_mud','splash','soles_dry','cinders','lichen'])
            layer(b,k,torn(r,p,q,r.uniform(.009,.048),r.uniform(.008,.026),r.uniform(-pi,pi),
                       13,.196),stone_top(p,q)+r.uniform(.000097,.000327))
    b.done(smooth=True)
    b=Batch('Along_the_sluice')
    for x0,y0 in [(3.318,-4.323),(3.472,-4.247),(5.18,-4.362),(5.43,-4.274),
                  (5.413,-3.795),(4.781,-2.656),(5.667,-2.648),(4.094,-1.249)]:
        x=x0;y=y0
        for i in range(26):
            x+=r.uniform(-.044,.056);y+=r.uniform(-.029,.057)
            p=min(B-.058,x)
            z=stone_top(p,y)
            k=r.choice(['cinders','eroded','dried_mud','coldpatch','split'])
            layer(b,k,torn(r,p,y,r.uniform(.011,.062),r.uniform(.013,.048),.47,13,.241),z+r.uniform(.0001,.00076))
    b.done()

def street_detail():
    r=random.Random(SEED+209)
    tar_wear(r)
    pressed_mud(r)
    drawdown(r)
    alley_details(r)


def fading_drops(nt,pos,dry):
    # Each Voronoi point catches one of the very last drops in a little over
    # six seconds. The impulses are time offsets of an expanding damped wave.
    # Keep the four clearings for LIFE's larger impacts untouched.
    N=nt.nodes.new
    link=nt.links.new
    op=lambda f,a,b=None:craft._math(nt,f,a,b)
    add=lambda a,b:op('ADD',a,b)
    mul=lambda a,b:op('MULTIPLY',a,b)
    mask=lambda a,b,g:craft._math(nt,'MULTIPLY',add(a,-b),g,True)
    sites=N('ShaderNodeTexVoronoi')
    sites.voronoi_dimensions='2D'
    sites.inputs['Scale'].default_value=1.52
    link(pos,sites.inputs['Vector'])
    sites.label='Last drops off the wires'
    rnd=N('ShaderNodeSeparateColor')
    link(sites.outputs['Color'],rnd.inputs[0])
    time=N('ShaderNodeValue')
    time.name=P+'drop_phase'
    time.label='Elapsed shot fraction'
    for frame in (1,120):
        time.outputs[0].default_value=frame/148.
        time.outputs[0].keyframe_insert('default_value',frame=frame)
    age=mul(op('FRACT',add(time.outputs[0],rnd.outputs[0])),148.)
    r=mul(age,add(.0097,mul(rnd.outputs[2],.0054)))
    radial=mul(sites.outputs['Distance'],1/1.52)
    delta=op('SUBTRACT',radial,r)
    envelope=mask(op('ABSOLUTE',add(delta,.013)),.054,-18.52)
    envelope=mul(envelope,mul(mask(age,0,.64),mask(age,15,-.092)))
    envelope=mul(envelope,mask(dry,.43,-2.34))
    for x,y in RING_SITES:
        dist=N('ShaderNodeVectorMath')
        dist.operation='DISTANCE'
        link(pos,dist.inputs[0])
        dist.inputs[1].default_value=(x,y,WATER_Z)
        envelope=mul(envelope,mask(dist.outputs[1],RING_CLEAR,11))
    return mul(envelope,op('COSINE',mul(delta,216.)))

def spillover(r):
    # Follow the actual geometry of the sloping lip. The moving normal has
    # a vertical flow axis, separate from the faster horizontal channel.
    nt,p=material('weep',(.579,.557,.529),.077)
    p.inputs['IOR'].default_value=1.36
    p.inputs['Transmission Weight'].default_value=.86
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    mp=nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value=(2.6,1,.43)
    nt.links.new(pos,mp.inputs[0])
    n=craft._noise(nt,39,2.2,coords=mp.outputs[0],dims='4D')
    for f in (1,120):
        mp.inputs['Location'].default_value=(0,0,f*.00227)
        mp.inputs['Location'].keyframe_insert('default_value',frame=f)
        n.inputs['W'].default_value=f*.0081
        n.inputs['W'].keyframe_insert('default_value',frame=f)
    bump(nt,p,n.outputs[0],.0029,.63)
    nt.animation_data.action.name=P+'run_down_stone'
    for fc in nt.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    b=Batch('Runoff_from_chips')
    def front(x,h):
        loc=support.ray_cast((x,C-.046,h),(0,1,0),.095)[0]
        return loc.y if loc else C+.007
    for j,x in enumerate([-4.433,-2.013,-1.535,-1.336,-1.322,-.853,-.825,.583,1.848,6.208]):
        top=height(x,C+.024)-.0022
        w=r.uniform(.0018,.0062)
        for i in range(23):
            t=i/22
            h=top*(1-t)
            dx=.0023*sin(t*12+j)+.003*sin(t*7+j)
            width=w*(1+.21*sin(11*t-j)+.28*cos(24*t)+.64*t**7)
            row=[]
            for f in (-1,-.74,0,.82,1):
                px=x+dx+width*f
                y=front(px,h)+.00031-(1-f*f)*(.0016+.00038*cos(t*21))
                row.append((px,y,h))
            cur=b.pts(row)
            if i:b.join('weep',cur,prev,False)
            prev=cur
    b.done(smooth=True)

def soaked_tickets(r):
    # Jobs from the nearby repair shop, a pair of wrapped straw sleeves,
    # and thin torn chits, with the same plate as the newsprint in the street.
    for j,(x,y,ang,w,d,k) in enumerate([
        (-1.546,-8.188,.68,.087,.167,'ticket'),(-1.448,-8.201,-.67,.045,.081,'stub'),
        (3.299,-4.087,.93,.048,.122,'ricepaper'),(-.648,-3.246,-.52,.051,.094,'ticket'),
        (-1.489,-3.827,.23,.023,.141,'paper'),(-2.615,-4.318,1.33,.046,.144,'stub'),
        (5.347,-6.964,-.48,.067,.095,'ticket'),(5.568,-3.586,.37,.091,.139,'news'),
        (.939,-3.382,-.319,.038,.071,'stub'),(-.618,-9.672,-.22,.073,.103,'news')]):
        b=Batch('Chit_%02d'%j)
        b.mapping=[]; b.wind=[]
        soaked_paper(b,r,x,y,ang,w,d,k)
        h=stone_top(x,y) if y>GUTTER_Y else max(water_height(x,y),stone_top(x,y))
        b.v=[(p,q,h+.00015+(z-height(x,y))*(.74 if j%2 else 1.02)) for p,q,z in b.v]
        ob=b.done()
        uv=ob.data.uv_layers.new(name=P+'impression')
        uv.data.foreach_set('uv',np.asarray([b.mapping[v.vertex_index] for v in ob.data.loops],dtype=np.float32).ravel())
        skin=ob.modifiers.new(P+'ragged_stock','SOLIDIFY')
        skin.thickness=.00043
        if j in (0,3,4,7,9):
            weights=[max(0,((i%8)/7-.46)/.54)**1.42*(i//8/10)**2 for i in range(len(b.v))]
            wind_lift(ob,weights,.009 if y>C else .017,2*j-6)

def windthrow(r):
    """Twigs and rafts of spent flowers at the high water line."""
    b=Batch('Storm_litter')
    for i,(x,y,a,s) in enumerate([(-1.157,-8.401,.79,.235),(-3.491,-6.872,-.41,.18),
            (-4.93,-4.351,2.82,.231),(-1.473,-4.271,-.41,.172),
            (4.917,-8.207,-.49,.202),(5.607,-3.011,1.95,.269),
            (4.421,-5.347,.18,.183),(3.168,-9.18,-.06,.182)]):
        pts=[]
        for j in range(12):
            t=j/11
            p,q=xyrotate(x,y,(t*s,.013*sin(t*6)+r.uniform(-.004,.004)),a)
            z=height(p,q)
            if q<GUTTER_Y:z=max(z,stone_top(p,q))
            pts.append((p,q,z+.0019+.0038*sin(t*7)**4))
        round_cord(b,'bark',pts,r.uniform(.0017,.0033),5)
        for j in [3,6,10]:
            p,q,h=pts[j]
            theta=a+(-1)**j*r.uniform(.51,1.28)
            length=r.uniform(.054,.132)
            u,v=xyrotate(p,q,(length*.454,0),theta)
            leaf(b,r,u,v,max(height(u,v),stone_top(u,v)-.0002),theta,length*(.61 if i in (3,7) else 1),i in (3,7) and j!=6,True)
        for j in range(14):
            p=x+r.gauss(0,.057);q=y+r.gauss(0,.049)
            if reserved(p,q,.039):continue
            z=max(height(p,q),stone_top(p,q))
            k=r.choice(['bark','leaf4','leaf9','leaf8','rib','leaf5','leaf1','lichen'])
            w=r.uniform(.006,.026)
            b.prism(k,torn(r,p,q,w,w*.451,a+r.uniform(-1.16,1.16),7,.254),z-.00045,z+r.uniform(.0006,.0023))
    b.done(smooth=True)

def street_motion():
    r=random.Random(SEED+210)
    spillover(r)
    soaked_tickets(r)
    windthrow(r)
