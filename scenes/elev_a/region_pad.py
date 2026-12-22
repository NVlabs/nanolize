"""Green islands and the wind. Local +Y seaward at the PAD azimuth,
X tangent, heights absolute MSL. Each fixed trade makes one batch per island.
No external files or runtime simulation.
"""
import math
from math import sin, cos, pi, tau, radians, sqrt, tan
import random
import numpy as np
import bpy
from mathutils import Vector as V
import base
import shared
import craft

SEED = 19327
HULLS = (226, 80)
SIDES = 8
LAMPS_PER_FLAT = 3
CIRCLE_ARCS = 24
RUNS, RISERS = 5, 19
STAIR_X, START_Y, LAND, TREAD = 8.14, -33.30, 1.30, .20
APRON_DROP = 1.20
# Splay one egress route at the hull. Keep the common gate and every
# intermediate landing level while separating the lower run from the chord.
ESCAPE_SPLAY = (.175, .072)

RISE = (base.PAD_Z-base.RING_DECK-APRON_DROP)/(RUNS*RISERS)
PITCH = LAND+TREAD*(RISERS-1)
SOCK_LENGTHS = (3.85, 3.54)
SOCK_PANELS, SOCK_HOOP = 55, 24
SOCK_WATTS = 90.
RIM_STRENGTH, GUIDE_STRENGTH, AMBER_STRENGTH = 3.55, 2.14, 2.31
SOCK_END, SOCK_STEP = 222, 2
# Repair ledger, near and far. Perimeter entries use the local octagon flat index.
SCUFFS = (((.23,.17,1.86,.89),(-.78,-.66,3.73,.51),(-.4,-3.6,4.91,.98)),((.31,.84,4.08,.68),))
ROOSTS = (((7,-.31),(0,.59),(6,.17)),((3,.78),(4,-.62),(2,-.33)))
STAIR_DAMAGE = (((1,3,.41,.12),(1,1,.52,.20),(-1,0,.73,.28)),((-1,2,.46,.11),))
SALT_RUNS = (((7,-.73),(0,2.97),(0,-3.22),(1,2.97)),((1,2.97),(4,-3.27)))
REPAINTS = (((7,-3.5,-1.6),(0,1.25,3.21),(1,-1.88,.57)),((4,-.88,1.93),))
# Pocket depth and lacing slack on two loaded bays along the exposed edge.
POCKETS = {(7,2):(.48,.095), (0,1):(.61,.134)}
R = base.PAD_D/2
Z = base.PAD_Z
G = base.RING_DECK
T = tan(pi/SIDES)
X, Y, UP = V((1,0,0)), V((0,1,0)), V((0,0,1))
BOX = [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]

def v(x,y,z):
    return V((x,y,z))

def polar(i,x,y,z):
    """Point on octagon flat i, x transverse offset, y apothem."""
    a = tau*i/SIDES
    return v(x*cos(a)-y*sin(a), x*sin(a)+y*cos(a), z)

def worn_surface(mat,dark,light,scale,rough,vertical=1.,fleck=False,grit=False):
    """Rain films on aggregate and vertically washed marine enamel."""
    nt=mat.node_tree
    link=nt.links.new
    bs=craft.principled(mat)
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    geom=node('NewGeometry',-1200,170)
    coords=geom.outputs['Position']
    if vertical!=1.:
        s=node('VectorMath',-997,170)
        s.operation='MULTIPLY'
        link(coords,s.inputs[0])
        s.inputs[1].default_value=(1.,1.,vertical)
        coords=s.outputs[0]
    noise=node('TexNoise',-770,210)
    link(coords,noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=4.2
    noise.inputs['Roughness'].default_value=.617
    n=noise.outputs['Fac']
    if mat.name in ('PAD_beam','PAD_steel','PAD_flange','PAD_rail','PAD_drain'):
        # Slightly different paint batches between pipe lengths. The high
        # part of the ramp retains a broken wet sheen after the squall.
        tint=node('Math',-784,488)
        tint.operation='MULTIPLY_ADD'
        link(geom.outputs['Random Per Island'],tint.inputs[0])
        tint.inputs[1].default_value=.146
        tint.inputs[2].default_value=-.073
        total=node('Math',-550,469)
        total.operation='ADD'
        link(n,total.inputs[0])
        link(tint.outputs[0],total.inputs[1])
        n=total.outputs[0]
        bs.inputs['Coat Roughness'].default_value=.172
        wet=node('MapRange',-173,505)
        link(n,wet.inputs[0])
        for socket,val in zip(list(wet.inputs)[1:5],(.415,.59,.007,.45)):
            socket.default_value=val
        link(wet.outputs[0],bs.inputs['Coat Weight'])
    ramp=node('ValToRGB',-480,250)
    link(n,ramp.inputs[0])
    c=ramp.color_ramp
    c.elements[0].color=shared.linear(dark)
    c.elements[0].position=.283
    c.elements[1].color=shared.linear(light)
    c.elements[1].position=.71
    c.elements.new(.504).color=mat.diffuse_color
    if fleck:
        c.elements.new(.245).color=shared.linear('#71503D')
        c.elements.new(.223).color=shared.linear('#9B572D')
    link(ramp.outputs[0],bs.inputs['Base Color'])
    rr=node('MapRange',-450,-40)
    link(n,rr.inputs[0])
    for sock,val in zip(list(rr.inputs)[1:5],(.326,.64,*rough)):
        sock.default_value=val
    link(rr.outputs[0],bs.inputs['Roughness'])
    if grit:
        # Diffuse grit stands proud of the binder. Retain the mirror response
        # at the low spots, especially where the salt has just been rinsed.
        diffuse=node('BsdfDiffuse',58,407)
        link(ramp.outputs[0],diffuse.inputs['Color'])
        diffuse.inputs['Roughness'].default_value=.66
        layer=node('MixShader',363,257)
        layer.inputs[0].default_value=.47 if mat.name.endswith('_deck') else .16
        out=nt.nodes.get('Material Output')
        out.location=(590,259)
        link(bs.outputs[0],layer.inputs[1])
        link(diffuse.outputs[0],layer.inputs[2])
        link(layer.outputs[0],out.inputs[0])
        bs.inputs['Specular IOR Level'].default_value=.138
        detail=node('TexNoise',-756,-220)
        link(coords,detail.inputs['Vector'])
        detail.inputs['Scale'].default_value=23.
        detail.inputs['Detail'].default_value=2.
        bump=node('Bump',-222,-267)
        bump.inputs['Strength'].default_value=.27
        bump.inputs['Distance'].default_value=.003
        link(detail.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs[0],bs.inputs['Normal'])
        link(bump.outputs[0],diffuse.inputs['Normal'])

def fabric(mat):
    """Daylight through dyed nylon. Both faces share the same transmission."""
    nt=mat.node_tree
    bs=craft.principled(mat)
    bs.inputs['Specular IOR Level'].default_value=.22
    bs.inputs['Sheen Weight'].default_value=.089
    layer=nt.nodes.new('ShaderNodeBsdfTranslucent')
    layer.location=(-105,515)
    layer.inputs['Color'].default_value=mat.diffuse_color
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(275,320)
    mix.inputs[0].default_value=.162 if mat.name.endswith('_silk') else .245
    out=nt.nodes.get('Material Output')
    out.location=(532,240)
    nt.links.new(bs.outputs[0],mix.inputs[1])
    nt.links.new(layer.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])


def colors():
    m = {}
    def add(k,c,metal=.10,rough=.41,emit=0):
        name = 'PAD_'+('EMIT_' if emit else '')+k
        a = m[k] = bpy.data.materials.new(name)
        a.use_nodes = True
        a.diffuse_color = shared.linear(c)
        b = craft.principled(a)
        for n,val in [('Base Color',a.diffuse_color),('Metallic',metal),('Roughness',rough)]:
            b.inputs[n].default_value = val
        if emit:
            b.inputs['Emission Color'].default_value = a.diffuse_color
            b.inputs['Emission Strength'].default_value = emit
            a.cycles.emission_sampling = 'NONE'
    add('deck','#24825A',.02,.57)
    add('washed','#2F795F',.01,.33)
    add('chalk','#E5E1D3',.026,.68)
    add('salt','#D2C9AF',.01,.63)
    add('ivory',shared.SALT_IVORY,.17,.29)
    add('skid','#1A3931',.02,.61)
    add('rub','#225143',.02,.54)
    add('white','#E3DECB',.01,.51)
    add('yellow','#DCAF3F',.01,.58)
    add('ink',shared.INK,.02,.5)
    add('beam','#9EADAE',.17,.41)
    add('primer','#964F2A',.09,.56)
    add('chalking','#D3D0BC',.13,.52)
    add('dark coat','#52656D',.26,.31)
    add('grout','#48403D',.02,.76)
    add('paint chip','#DDB063',.15,.37)
    add('flange','#BFCCCA',.22,.36)
    add('coping','#DBDDD1',.09,.42)
    add('rail','#D3AA56',.13,.35)
    add('steel','#435364',.39,.39)
    add('rescue','#E87737',.012,.46)
    add('rubber hose','#AE5233',.046,.424)
    add('safety enamel','#F2BB49',.09,.29)
    add('worn enamel','#D2B581',.18,.397)
    add('bottle','#CD482D',.26,.285)
    add('ochre','#BF882B',.18,.38)
    add('stain','#74695B',.21,.447)
    add('bleed','#854729',.18,.58)
    add('rebuilt','#A2ABA0',.11,.353)
    add('redpipe','#B84830',.18,.33)
    add('drain','#919C93',.25,.31)
    add('alloy',shared.SATIN_ALLOY,.69,.32)
    add('shoe',shared.GRAPHITE,.36,.48)
    add('red','#B04333')
    add('new','#D43B21')
    add('rust','#78422B')
    add('catch','#387567',.01,.58)
    add('hemp','#9B906F',0,.68)
    add('sock','#EC511B',0,.59)
    add('binding','#843922',0,.55)
    add('sockpaint','#AD482A',.16,.389)
    add('lens','#E3DED3',.36,.183)
    add('tail','#F7AD78',0,.62)
    add('selvage','#E89059',0,.65)
    add('tack','#C6582D',0,.59)
    add('silk','#EEECDE',0,.56)
    add('guide','#10DC27',.05,.29,GUIDE_STRENGTH)
    add('aviation','#11EA2A',.01,.24,RIM_STRENGTH)
    add('aviation sea film','#43C32D',.05,.41,3.08)
    add('aviation service','#10E524',.01,.24,3.47)
    add('old lacing','#A3B2A4',.02,.59)
    add('zinc','#BBC4BE',.45,.28)
    add('faded stripe','#8A844B',.04,.53)
    # A single ageing LED ballast. The small ripple is never a signal.
    pin=craft.principled(m['aviation service']).inputs['Emission Strength']
    for f,level in ((0,3.47),(15,3.47),(17,3.09),(19,3.45),(22,3.04),
                    (26,3.49),(61,3.47),(63,3.05),(67,3.48),(222,3.47)):
        pin.default_value=level
        pin.keyframe_insert('default_value',frame=f)
    m['aviation service'].node_tree.animation_data.action.name='PAD_Rim driver'
    add('amber','#FFAD2D',.02,.26,AMBER_STRENGTH)
    worn_surface(m['deck'],'#135037','#399567',.35,(.356,.73),grit=True)
    worn_surface(m['washed'],'#184A38','#398D6B',1.07,(.20,.53),grit=True)
    worn_surface(m['beam'],'#5F6F72','#CCD0C5',1.71,(.61,.22),.57,True)
    worn_surface(m['rebuilt'],'#818D8F','#CCD2C4',1.25,(.48,.235),.79,True)
    worn_surface(m['chalking'],'#A49078','#E2E0D4',3.41,(.62,.357),.27,True)
    worn_surface(m['bleed'],'#673F33','#B46E38',3.57,(.57,.36),.43)
    worn_surface(m['redpipe'],'#6A372B','#D86934',2.16,(.43,.26),.57,True)
    worn_surface(m['drain'],'#64736C','#9DACA3',2.01,(.51,.29),.61,True)
    worn_surface(m['flange'],'#687C7B','#E2E0D6',2.13,(.58,.245),.54,True)
    worn_surface(m['coping'],'#8F9387','#D9E1D9',4.21,(.52,.23),.18,True)
    worn_surface(m['steel'],'#243039','#63727B',1.32,(.53,.275),.50,True)
    worn_surface(m['rail'],'#826028','#F7CC72',2.29,(.58,.243),.51,True)
    for key in ('white','yellow','skid','rub'):
        craft.principled(m[key]).inputs['Specular IOR Level'].default_value=.135
    for key in ('sock','silk','tail','binding','selvage','tack'):
        fabric(m[key])
    return m

class Batch:
    """Merge fixed pieces by function so materials and arms remain editable."""
    def __init__(self,pad,name):
        self.pad, self.name = pad, pad.prefix+name
        self.verts, self.faces, self.codes, self.smooth = [], [], [], []
    def append(self,pts,faces,k,smooth=False):
        j = len(self.verts)
        self.verts.extend(pts)
        for f in faces:
            self.faces.append(tuple(i+j for i in f))
            self.codes.append(k)
            self.smooth.append(smooth and len(f)==4)
    def face(self,pts,k):
        self.append(pts,[range(len(pts))],k)
    def brick(self,c,a,b,h,k):
        c=V(c)
        self.append([c + (i*a+j*b+l*h)*.5 for l in (-1,1)
                     for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],BOX,k)
    def box(self,c,size,k,yaw=0):
        w,d,h=size
        self.brick(c,v(cos(yaw),sin(yaw),0)*w,v(-sin(yaw),cos(yaw),0)*d,UP*h,k)
    def beam(self,a,b,w,d,k):
        a,b=V(a),V(b)
        z=b-a
        x=UP.cross(z).normalized() if abs(z.normalized().z)<.9999 else X
        self.brick((a+b)*.5,x*w,z.normalized().cross(x)*d,z,k)
    def pipe(self,a,b,r,k,n=8,r2=None,cap=True):
        a,b=V(a),V(b)
        z=(b-a).normalized()
        x=z.orthogonal().normalized()
        y=z.cross(x)
        section=[x*cos(tau*i/n)+y*sin(tau*i/n) for i in range(n)]
        pts = [c+p*rad for c,rad in ((a,r),(b,r2 or r)) for p in section]
        fs=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        if cap:
            fs.extend([range(n-1,-1,-1),range(n,2*n)])
        self.append(pts,fs,k,n>=6)
    def path(self,pts,r,k,n=6):
        for a,b in zip(pts,pts[1:]):
            self.pipe(a,b,r,k,n,cap=False)
    def plate(self,outline,z,h,k):
        # Horizontal plate with top at z, accepts either winding.
        n=len(outline)
        if sum(x*b-a*y for (x,y),(a,b) in zip(outline,outline[1:]+outline[:1])) < 0:
            outline=outline[::-1]
        pts=[v(x,y,h1) for h1 in (z-h,z) for x,y in outline]
        self.append(pts,[range(n-1,-1,-1),range(n,2*n)]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],k)
    def collar(self,a,b,t,length,r,k,n=10):
        a,b=V(a),V(b)
        q=a.lerp(b,t)
        h=(b-a).normalized()*(length*.5)
        self.pipe(q-h,q+h,r,k,n)
    def web(self,a,b,w,h,k='beam',lip='flange',th=.04):
        # Rolled section, flange surface normal picked as close to vertical as possible.
        a,b=V(a),V(b)
        z=(b-a).normalized()
        f=z.cross(UP.cross(z)).normalized()*(h-th)*.5
        self.beam(a,b,th,h-th,k)
        for d in (f,-f):
            self.beam(a+d,b+d,w,th,lip)
    def hanging(self,a,b,sag,r,k,segments=9):
        self.path([V(a).lerp(V(b),u)-UP*(4*sag*u*(1-u))
                   for u in (j/segments for j in range(segments+1))],r,k,5)
    def finish(self,origin=None,yaw=None):
        # Only the downhill stair, its fire line and the outer ends of the
        # brackets lie in this strip aft of the top landing. The rigid pad
        # and the two main load paths stay at their design coordinates.
        if origin is None:
            hinge=START_Y+RUNS*PITCH-LAND
            slope=ESCAPE_SPLAY[self.pad.j]
            self.verts=[(x-slope*(hinge-y),y,z) if x < -7.1 and y < hinge
                        else (x,y,z) for x,y,z in self.verts]
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts,[],self.faces)
        idx={k:i for i,k in enumerate(dict.fromkeys(self.codes))}
        for k in idx:
            me.materials.append(self.pad.mats[k])
        me.polygons.foreach_set('material_index',[idx[k] for k in self.codes])
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        self.pad.col.objects.link(ob)
        ob.location = self.pad.origin if origin is None else origin
        ob.rotation_euler.z = self.pad.yaw if yaw is None else yaw
        return ob

class Pad:
    def __init__(self,j,col,mats):
        self.j,self.col,self.mats=j,col,mats
        self.prefix='PAD_%03d_'%base.PAD_AZ[j]
        self.origin=v(*base.PADS[j][:2],0)
        self.yaw=-radians(base.PAD_AZ[j])
        self.delta=radians(base.PAD_AZ[j]-HULLS[j])
        self.wind=radians(90-base.WIND_AZ)
        self.rng=random.Random(SEED+73*j)
    def foot(self,x,r,z):
        return v(x,(r+x*sin(self.delta))/cos(self.delta)-base.PAD_R,z)

def platform(p):
    b=Batch(p,'Flight plate')
    pts=[polar(i,-R*T,R,Z) for i in range(SIDES)]
    b.face(pts,'deck')
    b.face([q-UP*.34 for q in reversed(pts)],'steel')
    for i,a in enumerate(pts):
        c=pts[(i+1)%SIDES]
        b.face([a-UP*.34,c-UP*.34,c,a],'coping')
        b.face([polar(i,x*r*T,r,Z+.002) for x,r in [(-1,R-.30),(1,R-.30),(1,R),(-1,R)]],'white')
        b.beam(a-UP*.34,c-UP*.34,.15,.07,'flange')
        b.pipe(a-UP*.064,c-UP*.064,.061,'coping',10)
        # Pale finish along the rounded rim with a narrow water cut below.
        b.beam(a-UP*.17,c-UP*.17,.044,.113,'coping')
    for f in (-8,-5,-2,2,5,8):
        span=min(R-.17,sqrt(2)*R-abs(f)-.25)
        b.box((f,0,Z-.52),(.18,2*span,.39),'beam')
        b.box((f,0,Z-.71),(.32,2*span,.043),'flange')
    b.finish()

def markings(p):
    b=Batch(p,'Approach marks')
    # The legs run across the pad. The H crossbar bisects the clear sector.
    for y in (-1.125,1.125):
        b.box((0,y,Z+.001),(4,.75,.004),'white')
    b.box((0,0,Z+.001),(.75,1.5,.004),'white')
    # Narrow inset strips above white paint. Lower energy than rim lenses.
    for s in (-1,1):
        b.box((0,1.385*s,Z+.008),(3.85,.108,.012),'guide')
        b.box((s*1.88,1.125,Z+.008),(.108,.445,.012),'guide')
        b.box((s*1.88,-1.125,Z+.008),(.108,.445,.012),'guide')
        b.box((s*.28,0,Z+.008),(.108,1.67,.012),'guide')
        for k in (-1,1):
            b.box((k*1.073,.85*s,Z+.008),(1.656,.108,.012),'guide')
    # ID 10 m, OD 12 m. Leave a break between the inset lights.
    # Wheel wear takes the yellow topcoat in stretches rather than
    # speckling all 24 segments the same way. Keep both painted edges.
    for j in range(CIRCLE_ARCS):
        for k in range(6):
            a=tau*(j+.012+.976*k/6)/CIRCLE_ARCS
            d=a+tau*.976/(6*CIRCLE_ARCS)
            if not p.j:
                def loss(t):
                    return max(.026, min(.94,.36+.35*sin(3*t-.8)+.20*sin(7*t)+.124*cos(26*t)+.092*sin(39*t)))
                # Fragmented outer wheel path, with dark rubber through the primer.
                def point(t,r):
                    return v(r*cos(t),r*sin(t),Z+.003)
                def line(t):
                    return (5,5.92-loss(t),5.92-.27*loss(t),5.92,6)
                A,D=line(a),line(d)
                for i,k1 in enumerate(('yellow','faded stripe','rub' if j in (3,4,10,11,19) else 'deck','yellow')):
                    b.face([point(a,A[i]),point(a,A[i+1]),point(d,D[i+1]),point(d,D[i])],k1)
            else:
                b.face([v(r*cos(t),r*sin(t),Z+.003) for t,r in [(a,5),(a,6),(d,6),(d,5)]],'yellow')
            if k in (1,2,3,4):
                for zz,w,key in ((.006,.103,'shoe'),(.014,.073,'amber')):
                    b.face([v(r*cos(t),r*sin(t),Z+zz) for t,r in [(a,5.5-w),(a,5.5+w),(d,5.5+w),(d,5.5-w)]],key)
                for r,way in [(5.427,1),(5.573,-1)]:
                    b.face([v(r*cos(t),r*sin(t),Z+z) for t,z in
                            [(a,.006),(a,.014),(d,.014),(d,.006)][::way]],'amber')
    # The internal angle facing +Y is 180 + 2*15 degrees.
    for s in (-1,1):
        b.beam((0,-9.48,Z+.006),(s*1.50,-9.48-1.50*tan(pi/12),Z+.006),.196,.005,'ink')
    for i in (0,2,6):
        stencil(b,i,0,8.95,'20')
    stencil(b,4,0,8.1,'9.3t')
    b.finish()

# Paint mask center lines. Breaks in the closed counters retain the stencil bridges.
GLYPHS = {
    '2':(.66, [[(.08,.74),(.08,.82),(.18,.92),(.48,.92),(.58,.82),(.58,.64),(.08,.24),(.08,.08),(.65,.08)]]),
    '0':(.66, [[(.287,.92),(.18,.92),(.08,.82),(.08,.18),(.18,.08),(.287,.08)],
               [(.373,.08),(.48,.08),(.58,.18),(.58,.82),(.48,.92),(.373,.92)]]),
    '9':(.66, [[(.286,.92),(.18,.92),(.08,.82),(.08,.61),(.18,.51),(.286,.51)],
               [(.374,.51),(.48,.51),(.58,.61)],[(.374,.92),(.48,.92),(.58,.82),(.58,.18),(.48,.08),(.17,.08),(.08,.17)]]),
    '.':(.16, [[(0,.08),(.16,.08)]]),
    '3':(.66, [[(.03,.92),(.47,.92),(.58,.81),(.58,.65),(.45,.52),(.58,.4),(.58,.18),(.48,.08),(.04,.08)],[(.24,.52),(.46,.52)]]),
    't':(.43, [[(.16,.88),(.16,.16),(.24,.08),(.43,.08)],[(0,.61),(.42,.61)]])
}

def stencil(b,i,x,y,word):
    w=sum(GLYPHS[c][0]+.17 for c in word)-.17
    offset=-w*.5
    for c in word:
        width,paths=GLYPHS[c]
        for path in paths:
            pts=[polar(i,x-(u+offset),y+.5-v1,Z+.0045) for u,v1 in path]
            tangents=[(q-a).normalized() for a,q in zip(pts,pts[1:])]
            strip=[]
            for a,q,t in zip([tangents[0]]+tangents,pts,tangents+[tangents[-1]]):
                normal=UP.cross(a+t)*(.076/(1+a.dot(t)))
                strip.append((q+normal,q-normal))
            for (a,q),(r,d) in zip(strip,strip[1:]):
                b.face([a,q,d,r],'white')
        offset+=width+.17

def perimeter(p):
    b=Batch(p,'Rim fittings')
    for i in range(SIDES):
        for j in range(LAMPS_PER_FLAT):
            idx=3*i+j
            # Junctions dodge the straps and the joints between planks. Keep
            # corner mounts on the corner and maintain gaps below 3 metres.
            pitch=(R-.062)*T*(2*j/LAMPS_PER_FLAT-1)
            pitch+=0. if not j else .109*sin(2.13*idx+.33*p.j)
            a=polar(i,pitch,R-.062,Z)
            if (idx+5*p.j)%13 in (3,4,11):
                a-=UP*.013
            code='aviation'
            rad=.081
            if not p.j:
                if idx in (1,8,15):
                    code='aviation sea film'
                if idx==19:
                    code='aviation service'
                rad=(.084,.077,.075,.082,.079,.072,.085)[idx%7]
            b.pipe(a-UP*.06,a+UP*.024,.146,'steel')
            b.pipe(a+UP*.024,a+UP*.052,.118,'shoe')
            # Two older castings retain a deeper louvre just under the glass.
            h=.103 if not p.j and idx in (5,22) else .052
            if h>.052:
                b.pipe(a+UP*.05,a+UP*h,.099,'alloy',10,.09)
            b.pipe(a+UP*h,a+UP*.123,rad,code,10,rad*.94)
            b.pipe(a+UP*.123,a+UP*.143,rad*.94,code,10,rad*.56)
            u=polar(i,0,1,0)
            b.box(a+u*.116-UP*.175,(.19,.115,.245),'alloy',i*pi/4)
            b.box(a+u*.17-UP*.18,(.12,.054,.15),'shoe',i*pi/4)
        # Slim exposed gutter and intermittent tabs below the fascia.
        l=polar(i,-R*T,R+.047,Z-.24)
        r=polar(i,R*T,R+.047,Z-.24)
        b.beam(l,r,.079,.038,'beam')
        for t in (.11,.41,.86):
            b.box(l.lerp(r,t)-UP*.064,(.253,.16,.202),'beam',i*pi/4)
        # A bent-out drip lip, with discontinuous caps reflecting the sky.
        if p.j==0 and i in (0,1,6,7):
            u=polar(i,0,1,0)
            for j,(lo,hi) in enumerate(((.012,.279),(.29,.685),(.698,.99))):
                a,c=l.lerp(r,lo),l.lerp(r,hi)
                edge=u*.148-UP*(.093 if (i,j)!=(7,1) else .057)
                b.face([a,c,c+edge,a+edge],'ivory' if (i+j)%3 else 'zinc')
                b.beam(a+edge,c+edge,.063,.069,'ivory' if (i+j)%3 else 'zinc')
                b.beam(a+edge-UP*.042,c+edge-UP*.042,.045,.034,'steel')
                for q in (a,c):
                    b.beam(q+edge-UP*.083,q+UP*.067,.092,.052,'alloy')
    b.finish()

def safety_net(p):
    """Ten degree rise on 1.7 m frames. Two bays have taken a load."""
    b=Batch(p,'Catch nets')
    for i in range(SIDES):
        posts=(-1,-.74,-.478,.478,.74,1) if i in (3,5) else (-1,-.5,0,.5,1)
        for j,(lo,hi) in enumerate(zip(posts,posts[1:])):
            if lo<0<hi:
                continue
            slack=not p.j and (i,j) in POCKETS
            dip,give=POCKETS[i,j] if slack else (.06+.014*sin(j+3.6*i), .015+.011*cos(i+1.7*j))
            def node(u,h):
                r=R+h*1.70
                belly=dip*sin(pi*u)*sin(pi*h)*(1+.19*cos(pi*u+.55*h))
                z=Z-.369+.3*h-belly-give*h*4*u*(1-u)
                return polar(i,r*T*(lo+(hi-lo)*u),r,z)
            for side in ([0,1] if hi<0 and posts[j+2]>0 else [0]):
                a=node(side,0)
                q=node(side,1)
                b.pipe(a,q,.054,'ivory' if not p.j else 'coping',6)
                b.pipe(a+UP*.195,q.lerp(a,.68),.031,'beam',5)
                b.box(a+UP*.111,(.109,.162,.318),'flange',i*pi/4)
                b.pipe(q.lerp(a,.086),q,.063,'alloy',6)
            # Rolled hems between outboard ferrules. One load stretched the
            # net farther than the other and left the old mending cord.
            if not p.j:
                count=6 if slack else 2
                b.path([node(n/count,1) for n in range(count+1)],.044,'zinc' if slack else 'coping',6)
                if slack:
                    for u in (.38,.58):
                        b.path([node(u,n/8) for n in range(9)],.025,'old lacing',5)
                    b.path([node(n/8,.47) for n in range(9)],.032,'old lacing',5)
                for u in (0,.88):
                    b.pipe(node(u,1),node(u+.094,1),.058,'old lacing' if not slack else 'hemp',6)
            else:
                b.pipe(node(0,1),node(1,1),.036,'coping',6)
            b.pipe(node(0,0),node(1,0),.019,'catch',4)
            # Closely spaced knots would be subpixel even on the near frame.
            # Only distorted bays need the extra strand subdivisions.
            samples=7 if slack else (2 if p.j==0 else 1)
            for k in range(1,9):
                b.path([node(n/samples,k/9) for n in range(samples+1)],.015 if not p.j else .011,'catch',3)
            for k in range(1,11):
                b.path([node(k/11,n/samples) for n in range(samples+1)],.013 if not p.j else .010,'catch',3)
    b.finish()

def touchdown(p):
    """Pale landing net, clipped diamond mesh, webbing perimeter, fanned ties."""
    b=Batch(p,'Touchdown lacing')
    half=5.52
    def strap(points,width,height,key):
        # Flat braided webbing. The sections lift over each recessed
        # luminaire and lie down again in the worn wheel positions.
        side=UP.cross(points[-1]-points[0]).normalized()*(.5*width)
        dz=UP*(.5*height)
        verts=[p+offset for p in points for offset in
               (-side-dz,side-dz,side+dz,-side+dz)]
        faces=[]
        for j in range(0,len(verts)-4,4):
            for k in range(4):
                a,c=j+k,j+(k+1)%4
                faces.append((a,c,c+4,a+4))
        b.append(verts,faces,key)
    for i in (1,3):
        for j in range(-22,23):
            a=j*half*sqrt(2)/23
            l=half*sqrt(2)-abs(a)
            if p.j:
                b.pipe(polar(i,a,-l,Z+.021),polar(i,a,l,Z+.021),.0083,'hemp',4,cap=False)
                continue
            intervals=[0.,l]
            for radius in (2.56,3.14,4.75,5.36,5.64,6.33):
                if abs(a)<radius<sqrt(a*a+l*l):
                    intervals.append(sqrt(radius*radius-a*a))
            points=[]
            for t in sorted(set(intervals+[-s for s in intervals])):
                r=sqrt(a*a+t*t)
                high=max(0,min(1,(3.14-r)/.58))
                lip=max(0,min(1,(r-4.75)/.61,(6.33-r)/.69))
                rise=.0091*max(high,lip)
                points.append(polar(i,a,t,Z+.0086+rise+(.0061 if i==1 else 0)))
            strap(points,.018,.0063,'hemp')
    for i in range(0,SIDES,2):
        if not p.j:
            strap([polar(i,t,half,Z+(.020 if abs(t)<2.4 else .014))
                   for t in (-half,-3.7,-2.,2.,3.7,half)],.047,.014,'hemp')
        else:
            b.pipe(polar(i,-half,half,Z+.022),polar(i,half,half,Z+.022),.022,'hemp',5)
        for n in (-3,-2,-1,-.6,.6,1,2,3):
            a=polar(i,n/3*half,half,Z+.017)
            span=n/3*6.46
            end=min(R-.14,sqrt(2)*R-abs(span)-.16)
            q=polar(i,span,end,Z+.017)
            if not p.j:
                strap([a,a.lerp(q,.37)-UP*.011,q-UP*.006],.031,.009,'hemp')
            else:
                b.pipe(a,q,.014,'hemp',4)
            b.pipe(q-UP*.02,q+UP*.004,.072,'shoe',6)
            b.collar(a,q,.88,.209,.026,'alloy',5)
    b.finish()

def wheel_marks(p):
    """One wheel slewed in the ring. Scattered arcs, worn in the middle."""
    b=Batch(p,'Wheel and wash')
    rnd=p.rng
    for x,y,a,amt in SCUFFS[p.j]:
        for track in (-.091,.091):
            count=19
            points=[]
            for j in range(count):
                t=j/(count-1)
                theta=a+amt*t
                radius=2.26+track+.007*sin(27*t)
                w=.083*(.21+sin(pi*t))*rnd.uniform(.69,1.158)
                points.append([v(x+r*cos(theta),y+r*sin(theta),Z+.0056) for r in (radius-w,radius+w)])
            for j in range(count-1):
                if rnd.random()>.083:
                    b.face([*points[j],*reversed(points[j+1])],'skid' if rnd.random()<.89 else 'rub')
    # A fan of clean aggregate across one of the two egress paths.
    # The other edge has a low spot where water collects above the drain.
    if not p.j:
        centre=v(-3.91,6.75,Z+.0015)
        edge=[]
        for j in range(37):
            u=tau*j/37
            edge.append(centre+v(2.14*cos(u)+.64*sin(u),.97*sin(u)+.69*cos(u),0)*rnd.uniform(.72,1.16))
        for i,a in enumerate(edge):
            b.face([centre,a,edge[(i+1)%len(edge)]],'washed')
    s=(1,-1)[p.j]
    q=v(s*4.92,-5.39,Z+.0012)
    rim=[]
    for j in range(41):
        t=tau*j/41
        bloat=rnd.uniform(.76,1.09)
        rim.append(q+v(1.93*cos(t)+.62*sin(t),1.05*sin(t)-1.16*cos(t),0)*bloat)
    for i,a in enumerate(rim):
        b.face([q,a,rim[(i+1)%len(rim)]],'washed')
    b.finish()

def history(p):
    """Fresh paint over two salts, dried traces under the old retainers and on the outer bars."""
    b=Batch(p,'Coping repairs and leaching')
    rnd=p.rng
    for i,start,end in REPAINTS[p.j]:
        b.beam(polar(i,start,R+.020,Z-.07),polar(i,end,R+.020,Z-.07),.096,.088,'ivory')
        b.face([polar(i,t,R+.024,Z-d) for t,d in [(start,.047),(end,.047),(end-.019,.322),(start-.077,.322)]],'ivory')
        for t in (start+.19,end-.13):
            b.box(polar(i,t,R+.021,Z-.22),(.06,.058,.21),'alloy',i*pi/4)
    for i,x in SALT_RUNS[p.j]:
        # Rust brown weep at a drainage clip, chalk band below.
        for j in range(8):
            t=x+rnd.uniform(-.29,.29)
            end=rnd.uniform(.16,.353)
            w=rnd.uniform(.031,.097)
            skew=rnd.uniform(-.046,.021)
            b.face([polar(i,a,R+.026+j*.0008,Z-d) for a,d in
                    [(t-w,.083),(t+w,.084),(t+skew+w*.41,end-.023),(t+skew,end),(t+skew-w*.27,end*.81)]],
                   'salt' if j%3 else 'rust')
    for i,frac in ROOSTS[p.j]:
        # Follow the hem between its ferrules, including the sag of a loaded pocket.
        j=min(3,int((frac+1)*2))
        t=(frac+1)*2-j
        give=POCKETS.get((i,j),(0,.015+.011*cos(i+1.7*j)))[1] if not p.j else 0
        inner=polar(i,(R+1.70)*T*frac,R+1.7,Z-.069-give*4*t*(1-t))
        u=polar(i,1,0,0)
        for j in range(6):
            off=rnd.uniform(-.23,.23)
            q=inner+off*u+UP*.008
            b.pipe(q-.035*u,q+u*rnd.uniform(.03,.091),rnd.uniform(.049,.064),'chalk' if j else 'salt',6)
            if j%3==1:
                t=q+polar(i,0,.035,0)
                b.pipe(t,t-UP*rnd.uniform(.073,.145),.027,'salt',5,.005)
    for s,j,frac,size in STAIR_DAMAGE[p.j]:
        mid=landing(s,j)
        # A ragged chip through the ochre rail. Smaller companion flakes on the toe.
        q=mid+v(.739*s,LAND*(frac-.5),1.064)
        for k in range(7):
            x=Y*rnd.uniform(-size,size)
            b.pipe(q+x,q+x+Y*rnd.uniform(.026,.066),rnd.uniform(.034,.037),'alloy' if k%3 else 'rust',6)
        if not p.j:
            # A chip spreading out from a wrenched stanchion. The sharper
            # exposed zinc ends at a rag of powder coat.
            for k in range(5):
                edge=mid+v(.789*s,LAND*(frac-.5)-.092+k*.069,.144)
                end=edge-UP*rnd.uniform(.085,.269)
                b.face([edge,edge+Y*.075,end+Y*.074,end-UP*rnd.uniform(.018,.072)],
                       'bleed' if k in (1,3) else 'stain')
            b.pipe(q-Y*size,q+Y*size,.044,'rust',7)
            b.pipe(q-Y*(size*.61),q+Y*(size*.24),.047,'alloy',7)
        for k in range(9):
            x=rnd.uniform(-size*1.5,size*1.5)
            h=rnd.uniform(.02,.14)
            w=rnd.uniform(.008,.046)
            a=mid+v(s*(.811+k*.0009),x,.061-h)
            b.face([a,a+UP*.042+Y*w,a+Y*2*w,a-UP*h*.24+Y*w*.26],'rust' if k%2 else 'steel')
    b.finish()

def elbow_run(b,points,r,k,curve=.34,n=8):
    """Swept pipe, with a short-radius bend at each interior point."""
    pts=[points[0]]
    for a,q,d in zip(points,points[1:],points[2:]):
        length=min(curve,(q-a).length*.415,(d-q).length*.415)
        x=q+(a-q).normalized()*length
        y=q+(d-q).normalized()*length
        pts.extend(x*(1-t)**2+q*(2*t*(1-t))+y*t*t for t in (0,.25,.5,.75,1.))
    pts.append(points[-1])
    b.path(pts,r,k,n)

def runoff(p):
    """Collected liquid header on one face of the port strut, back to a
    quarantine valve. Two conduits gather beneath the outboard gutter.
    """
    b=Batch(p,'Drain return')
    s=1 if p.j==0 else -1
    toe=p.foot(5.12*s,517.68,G+.81)
    head=v(s*5.12,-1.8,Z-5.4)
    side=X*s
    A=toe.lerp(head,.062)+side*1.071
    B=head+side*1.071
    origin=v(A.x+s*.714,A.y-.594,G)
    elbow_run(b,[origin,origin+UP*1.34,A,B,B+UP*4.27,v(5.52*s,7.55,Z-.90),v(s*4.59,9.35,Z-.315)],.112,'drain')
    # The lower sleeve picks up the otherwise exposed meeting with the hull.
    b.pipe(origin-.002*UP,origin+UP*.364,.206,'steel',10)
    b.pipe(origin+UP*.352,origin+UP*.56,.169,'flange',10)
    b.pipe(origin+UP*.65,origin+UP*.97,.241,'red',10,.168)
    b.pipe(origin+UP*.66,origin+UP*.73,.24,'rail',10)
    b.pipe(origin+UP*.72,origin+UP*.72+side*.36,.065,'shoe')
    centre=origin+UP*.72+side*.35
    b.path([centre+.208*(Y*cos(tau*j/12)+UP*sin(tau*j/12)) for j in range(13)],.027,'red',5)
    for j in range(3):
        b.pipe(centre,centre+.208*(Y*cos(tau*j/3)+UP*sin(tau*j/3)),.023,'red',5)
    for i,t in enumerate((.05,.17,.33,.48,.60,.745,.89)):
        q=A.lerp(B,t)
        b.beam(q-side*.62,q,.134,.126,'beam')
        b.collar(A,B,t,.126,.146,'steel',8)
        if i in (1,3,6):
            b.collar(A,B,t+.022,.238,.139,'flange',10)
            b.collar(A,B,t+.022,.092,.149,'shoe',10)
    for t in (.10,.816):
        b.collar(A,B,t,.16,.124,'ochre',8)
        b.collar(A,B,t+.009,.061,.125,'ochre',8)
    b.pipe(B+UP*2.21,head+v(s*1.93,1.25,2.21),.065,'beam')
    b.collar(B,B+UP*3.8,.58,.145,.149,'steel')
    b.finish()

def life_ring(b,q):
    """Small faded buoy and grab rope stowed on seawards side of mast stage."""
    def uv(a):
        return X*cos(a)+UP*sin(a)
    for j in range(32):
        a,d=tau*j/32,tau*(j+1)/32
        key='chalk' if (j-1)%8<2 else 'rescue'
        b.pipe(q+.331*uv(a),q+.331*uv(d),.086,key,8,cap=False)
    for j in range(4):
        a=tau*j/4+pi/8
        b.pipe(q+.34*uv(a),q+.44*uv(a),.024,'hemp',5)
        b.path([q+uv(a+pi*.5*t)*(.432+.031*sin(t*pi))-UP*(.045*sin(t*pi))
                for t in (0,.25,.50,.75,1)],.016,'hemp',4)
    for s in (-1,1):
        a=q+.214*s*X-.244*UP
        b.path([a-UP*.14-Y*.156,a-UP*.14+Y*.103,a+Y*.103],.024,'alloy')
        b.pipe(a-UP*.14-Y*.156,a+UP*.32-Y*.156,.03,'shoe')

def cabinet_locker(b,s):
    """Hose reel available from outside the fire cabinet, below the rim."""
    q=v(9.413*s,-7.52,Z-APRON_DROP+.49)
    b.box(q-UP*.414,(.434,.512,.162),'beam')
    b.box(q,(.14,.252,.861),'flange')
    b.pipe(q-X*.23,q+X*.23,.245,'shoe',14)
    for t in (-.178,-.119,-.060,0,.060,.119,.178):
        b.pipe(q+X*(t-.028),q+X*(t+.027),.326,'redpipe',16)
    for d in (-1,1):
        a=q+X*(d*.213)
        b.pipe(a,a+X*(d*.036),.379,'red',16)
        b.pipe(a+X*(d*.025),a+X*(d*.076),.096,'alloy',10)
        b.pipe(a+X*(d*.067),a+X*(d*.092),.073,'shoe')
    b.path([q-v(0,.25,.161),q-v(0,.401,.257),q-v(0,.481,.232),q-v(0,.513,.086)],.033,'ink')
    b.pipe(q-v(0,.513,.086),q-v(0,.513,-.182),.048,'alloy')
    b.pipe(q-v(0,.513,-.168),q-v(0,.513,-.226),.070,'rail')

def controls(p):
    b=Batch(p,'Emergency equipment')
    s=1 if p.j==0 else -1
    cabinet_locker(b,s)
    # The stair nearest the wind indicator has a life ring on the stage
    # and a small no-voltage latch box at the landing.
    ref=landing(1,2)
    life_ring(b,v(9.55,-16.325,ref.z+.573))
    q=landing(s,1)+X*s*.857+UP*.467
    b.box(q,(.34,.691,.864),'steel')
    b.box(q+X*s*.181,(.061,.65,.816),'beam')
    b.box(q+UP*.441,(.411,.75,.049),'coping')
    b.box(q+X*s*.214+UP*.204,(.046,.39,.233),'ochre')
    for j in (-1,1):
        b.pipe(q+X*s*.188+Y*j*.171-UP*.09,q+X*s*.259+Y*j*.171-UP*.09,.078,'ink')
    b.hanging(q-UP*.39,q-UP*.539+Y*.615,.28,.028,'ink',8)
    b.hanging(q-UP*.39-Y*.15,q-UP*.634-Y*.665,.41,.022,'shoe',8)
    for j in (-1,1):
        b.pipe(q+v(-s*.105,j*.28,-.562),q+v(-s*.105,j*.28,.49),.043,'alloy',6)
    # Identification paint on a pair of galvanised socket brackets.
    for j in (-1,1):
        q=landing(j,3)
        b.box(q+v(j*.79,0,.681),(.087,1.14,.413),'steel')
        b.box(q+v(j*.848,0,.684),(.043,1.05,.30),'ivory')
        b.box(q+v(j*.87,.183,.68),(.031,.52,.123),'ink')
        b.box(q+v(j*.87,-.217,.68),(.032,.146,.125),'red')
        for d in (-1,1):
            b.box(q+v(j*.77,.46*d,.377),(.075,.084,.78),'beam')
    b.finish()

def joint_bands(p):
    """Pierced ribs, socket cheek plates and access covers at the deck forks."""
    b=Batch(p,'Bearing shoes')
    for s in (-1,1):
        head=v(s*5.12,-1.8,Z-5.40)
        toe=p.foot(s*5.12,517.68,G+.81)
        knee=toe.lerp(head,.533)
        # Fork Y cheek and keeper.
        for axis in (Y,X*s):
            q=head+axis*.697
            b.pipe(q-axis*.121,q+axis*.131,.349,'flange',12)
            b.pipe(q+axis*.118,q+axis*.159,.301,'steel',12)
            b.pipe(q+axis*.148,q+axis*.184,.198,'alloy',12)
            b.pipe(q+axis*.176,q+axis*.204,.166,'shoe',8)
            for i in range(8):
                a=tau*i/8
                t=q+.252*(axis.cross(UP)*cos(a)+UP*sin(a))
                b.pipe(t+axis*.118,t+axis*.201,.041,'coping',6)
        # The knees have different sized inspection hatches.
        r=.239 if s==1 else .283
        q=knee+X*s*.609
        b.pipe(q-X*s*.10,q+X*s*.048,r+.05,'steel',10)
        b.pipe(q+X*s*.048,q+X*s*.087,r,'flange',10)
        b.box(q+X*s*.09,(.027,.408,.053),'rail' if s<0 else 'beam')
        for x,y,r in [(4.9,-7.5,.29),(4.9,7.5,.346),(9.14,.8,.22),(1.26,.8,.225)]:
            cap=v(s*x,y,Z-.81)
            d=(cap-head).normalized()
            b.pipe(head+d*.652,head+d*1.091,r*1.33,'beam',10,r*1.231)
            b.pipe(head+d*1.03,head+d*1.106,r*1.285,'flange',10)
            if not p.j:
                for u in (-1,1):
                    b.beam(cap+v(0,u*.345,0),cap-d*.46,.069,.112,'steel')
        # A shoe plate on the closed end of the backstay.
        stay=v(s*5.12,-26.3,23.65)
        b.box(stay+UP*.591,(1.21,1.31,.111),'steel')
        b.box(stay+UP*.662,(1.17,1.22,.064),'coping')
        b.box(stay+X*(s*.57),(.053,.86,.715),'beam')
        for u in (-1,1):
            b.box(stay+X*(s*.58)+UP*(u*.41),(.057,1.135,.092),'alloy')
            b.pipe(stay+UP*.713+Y*.29+X*(u*.31),stay+UP*.713-Y*.31+X*(u*.31),.055,'shoe')
    b.finish()

def services(p):
    """Power and signal drops hug the stair. Keep one visible service bight
    at the joint rather than pulling cable tight across the steelwork.
    """
    b=Batch(p,'Looms and fire line')
    for s in (-1,1):
        # Low fire main and service points clipped outside the stringer.
        x=s*(STAIR_X+.96)
        y=START_Y
        q=v(x,y+.34,G-.002)
        b.pipe(q,q+UP*.65,.121,'shoe')
        b.pipe(q+UP*.51,q+UP*.69,.136,'red')
        path=[q,q+UP*.61]
        for j in range(RUNS):
            a=v(x,y+j*PITCH,G+j*RISERS*RISE)
            c=landing(s,j)-Y*(LAND*.5)+s*X*.96
            path.append(c-UP*.064)
            if j<RUNS-1:
                path.append(c-UP*.064+Y*LAND)
            for t in (.33,.72):
                t1=a.lerp(c,t)-UP*.064
                b.box(t1-X*(s*.11),(.263,.122,.121),'steel')
                b.collar(a-UP*.064,c-UP*.064,t,.112,.089,'flange',6)
            if j in (0,3):
                b.collar(a-UP*.064,c-UP*.064,.62,.236,.093,'shoe',8)
                b.collar(a-UP*.064,c-UP*.064,.62,.068,.099,'rail',8)
        path.extend([v(x,-9.22,Z-1.29),v(s*9.35,-9.22,Z-1.07)])
        elbow_run(b,path,.068,'redpipe',.19,6)
        if s<0:
            continue
        for j in range(RUNS):
            a=v(s*(STAIR_X-.57),y+PITCH*j,G+j*RISERS*RISE)-UP*.22
            c=landing(s,j)-Y*(LAND*.5)-s*.57*X-UP*.22
            low=a.lerp(c,.154 if j==0 else 0.)
            b.beam(low,c,.209,.096,'shoe')
            for t in (.26,.70):
                q=a.lerp(c,t)
                b.beam(q-X*.19+UP*.134,q+X*.11,.093,.094,'alloy')
            if j<RUNS-1:
                b.hanging(c,c+Y*LAND,(.29,.10,.22,.14)[j],.044,'ink',5)
        # A switch trunk below the fire point.
        mid=landing(s,4)
        b.box(mid-v(.48,0,.32),(.68,.853,.459),'shoe')
        b.box(mid-v(.48,0,.57),(.74,.89,.079),'beam')
        a=mid-v(.48,0,.48)
        c=v(4.9,-7.5,Z-1.04)
        b.hanging(a,c,.392,.049,'ink')
        b.hanging(a+Y*.092,c+Y*.075,.523,.024,'steel')
    # Laid loose around a slip joint for inspection from a man lift.
    a=v(4.96,-1.56,Z-5.63)
    q=v(-4.94,-1.65,Z-5.56)
    splice=v(-2.85,-1.6,Z-5.555)
    b.box(splice,(.557,.424,.392),'beam')
    b.box(splice-UP*.21,(.61,.453,.054),'steel')
    b.hanging(a,splice,.829,.039,'ink',14)
    b.hanging(a+Y*.118,splice+Y*.097,1.025,.022,'shoe',14)
    b.hanging(splice,q,.219,.039,'ink',6)
    b.finish()

def emergency_set(p):
    'Below the flight plane. A fold-down foam nozzle and stowed fire gear.'
    if p.j:
        return
    b=Batch(p,'Sea fire point')
    # A pipe clipped to the grillage runs out to the folding head.
    z=Z-.896
    q=v(-6.51,7.63,z)
    stem=q+v(-.54,.27,0)
    origin=v(-9.35,-9.22,Z-1.07)
    run=[origin,v(-9.35,-8.66,z),v(-7.76,-7.02,z),v(-7.76,5.52,z),q,stem]
    elbow_run(b,run,.089,'redpipe',.24)
    for y in (-5.97,-2.03,2.21,5.04):
        a=v(-7.76,y,z)
        b.box(a+v(-.131,0,.127),(.329,.093,.27),'beam')
        b.pipe(a-Y*.073,a+Y*.073,.11,'steel')
    # Catch the grillage and fascia together with a triangular shelf.
    b.box(q+v(.278,-.209,.185),(1.56,.453,.78),'steel',pi*.25)
    b.box(q+v(-.17,.073,-.202),(1.25,.938,.078),'flange',pi*.25)
    for i in (-1,1):
        a=q+v(.13,.0,.44)+v(.27,.27,0)*i
        b.beam(a,a+v(-.47,.447,-.64),.122,.07,'zinc')
    b.pipe(stem-UP*.386,stem+UP*.34,.194,'red',10)
    b.pipe(stem-UP*.285,stem-UP*.18,.226,'steel',12)
    b.pipe(stem-Y*.217-UP*.436,stem+Y*.249-UP*.436,.198,'redpipe',12)
    b.pipe(stem+Y*.225-UP*.436,stem+Y*.283-UP*.436,.159,'alloy',12)
    a=stem-UP*.447
    direction=v(-1,.29,-.213).normalized()
    b.pipe(a,a+direction*.875,.126,'bottle',10,.105)
    b.pipe(a+direction*.73,a+direction*1.05,.16,'shoe',12,.179)
    b.pipe(a+direction*.895,a+direction*.984,.177,'rail',10)
    b.pipe(a+direction*1.048,a+direction*1.072,.151,'ink',10)
    b.hanging(a+X*.09,a+direction*.636,.23,.032,'ink',8)
    # Three turns over a wall hook, with the weighing coupler below.
    landing_q=landing(-1,1)
    q=landing_q+v(-1.465,.174,.301)
    b.box(landing_q+v(-.753,-.23,.327),(.11,.152,.769),'steel')
    b.beam(landing_q+v(-.767,-.23,.066),q+v(-.141,-.261,.507),.074,.078,'flange')
    for x in (-.18,.18):
        b.beam(q+v(x,-.25,.514),landing_q+v(-.75,-.23,.64),.102,.096,'beam')
    b.beam(q+v(-.17,-.263,.518),q+v(.24,-.263,.518),.117,.124,'flange')
    b.pipe(q+v(0,-.309,.479),q+v(0,.157,.479),.094,'steel')
    b.pipe(q+v(0,.135,.415),q+v(0,.135,.652),.056,'rail')
    for j in range(3):
        loop=[]
        for i in range(25):
            a=i*tau/24
            loop.append(q+v((.366+.036*j)*sin(a)+.047*j*cos(a),
                              .112*j-.174+.029*sin(2*a),(.573+.03*j)*cos(a)-.039*j))
        b.path(loop,.059,'rubber hose' if j!=1 else 'redpipe',6)
    b.box(q+v(-.024,-.066,.574),(.126,.408,.246),'hemp')
    end=q+v(.375,.105,-.605)
    elbow_run(b,[q+v(.22,.044,.536),q+v(.442,.08,.16),end],.062,'rubber hose',.24)
    b.pipe(end+UP*.14,end-UP*.114,.112,'zinc',8)
    b.pipe(end-UP*.098,end-UP*.214,.094,'ochre',8)
    b.pipe(end-UP*.21,end-UP*.23,.086,'ink',8)
    # Capped intake with a retaining chain and a hanging end on its hook.
    outlet=q+v(-.489,.027,.019)
    b.pipe(q+v(-.219,.014,.533),outlet,.059,'rubber hose')
    b.pipe(outlet+UP*.062,outlet-UP*.125,.097,'alloy',8)
    b.pipe(outlet-UP*.119,outlet-UP*.172,.109,'shoe',8)
    b.hanging(outlet-UP*.143,outlet+X*.12+UP*.212,.17,.018,'shoe',6)
    # A hooded twin extinguisher cradle at the next-to-last rest.
    q=landing(1,3)+v(1.157,.05,.012)
    b.box(q+v(-.16,0,.005),(.81,.99,.092),'zinc')
    b.box(q+v(-.335,0,.535),(.096,1.03,1.129),'dark coat')
    b.box(q+v(-.09,0,1.09),(.683,1.036,.058),'coping')
    b.box(q+v(.226,0,1.025),(.055,1.05,.106),'red')
    for side in (-1,1):
        a=q+Y*(.224*side)
        h=.675 if side>0 else .729
        b.pipe(a+UP*.049,a+UP*h,.168,'bottle' if side==1 else 'red',12)
        b.pipe(a+UP*h,a+UP*(h+.087),.169,'bottle',12,.077)
        b.pipe(a+UP*.343,a+UP*.513,.17,'ivory',12)
        b.pipe(a+UP*.257,a+UP*.305,.181,'ink',12)
        b.pipe(a+UP*(h+.08),a+UP*(h+.178),.063,'alloy',8)
        b.box(a+v(.068,0,h+.164),(.236,.058,.042),'shoe')
        b.path([a+UP*(h+.146),a+v(-.213,0,h+.152),a+v(-.218,.046,h-.31)],.027,'ink')
    for y in (-.421,.421):
        b.beam(q+Y*y,q+v(-.408,y,-.32),.076,.071,'steel')
    # Heel blocks slotted into a low carrier alongside the hose reel.
    q=v(9.47,-8.246,Z-APRON_DROP+.028)
    b.box(q,(.53,.61,.085),'alloy')
    for j in (-1,1):
        a=q+Y*(.14*j)
        b.append([a+v(x,y,z1) for y in (.119,-.119)
                  for x,z1 in ((-.224,.037),(.232,.037),(.232,.342),(.041,.342))],
                 BOX,'safety enamel' if j<0 else 'ochre')
        b.box(a+v(.137,0,.348),(.096,.133,.047),'shoe')
    b.hanging(q+v(.137,-.14,.37),q+v(.137,.14,.37),.052,.027,'hemp',5)
    b.finish()

def safety_gate(b,a,c,paint='rail'):
    """Counterweighted knee rail on an upright pintle."""
    for h in (.47,1.01):
        b.pipe(a+UP*h,c+UP*h,.038,paint)
        b.pipe(a+UP*(h-.09),a+UP*(h+.09),.069,'steel')
    b.pipe(c+UP*.44,c+UP*1.03,.039,paint)
    b.pipe(a+UP*.475,c+UP*.997,.027,'flange',6)
    for t in (.23,.71):
        b.pipe(a.lerp(c,t)+UP*.942,a.lerp(c,t)+UP*1.01,.025,'steel',5)
    b.beam(a.lerp(c,.17)+UP*.843,a.lerp(c,.76)+UP*.843,.043,.217,'coping')
    b.beam(a.lerp(c,.26)+UP*.846,a.lerp(c,.66)+UP*.846,.047,.07,'sockpaint')

def leaching(b,a,c,s):
    """Rust washed down from two sleeve edges. Follow the rolled skin
    even where a stain crosses onto the neighbouring flat of the tube.
    """
    rand=random.Random(SEED+91*s+1700*b.pad.j)
    axis=(c-a).normalized()
    x=axis.orthogonal().normalized()
    y=axis.cross(x)
    n=14
    ring=[x*cos(tau*i/n)+y*sin(tau*i/n) for i in range(n)]
    def pt(t,theta,offset):
        u=theta*n/tau
        f=u%1
        q=math.floor(u)%n
        radial=ring[q].lerp(ring[(q+1)%n],f)
        return a.lerp(c,t)+radial*(.575*(1-.06*t)+offset)
    theta=math.atan2(-y.z,-x.z)
    for joint,fleck,length in ((.304,.58,1.12),(.747,-.39,.64)):
        if s==1 and joint>.5 and not b.pad.j:
            continue
        for k in range(6):
            start=theta+fleck+rand.uniform(-.40,.40)
            depth=rand.uniform(.16,1.33)*length
            w=rand.uniform(.023,.153)
            points=[]
            for j in range(9):
                u=j/8
                t=joint-(.199+depth*u)/(c-a).length
                angle=start+u*(theta-start)*.17
                half=w*(1-u*.94)*rand.uniform(.58,1.16)
                points.append([pt(t,angle+side*half,.0024+.0007*k) for side in (-1,1)])
            for j in range(8):
                b.face([*points[j],*reversed(points[j+1])],
                       'bleed' if k in (1,4) and j<5 else 'stain')
    if not b.pad.j:
        # Primer and runoff travel along the sloped leg and round its
        # belly. Follow the cone's faceted skin exactly at the seams.
        length=(c-a).length
        def band(low,high,from_angle,to_angle,material,offset=.006):
            m=math.ceil(from_angle*n/tau)
            q=[from_angle]+[k*tau/n for k in range(m,math.ceil(to_angle*n/tau))
                            if k*tau/n>from_angle+.0001]+[to_angle]
            for l,h in zip(q,q[1:]):
                b.face([pt(t,j,offset) for t,j in
                        ((low,l),(low,h),(high,h),(high,l))],material)
        # A broad re-coated length, one side only. Short brush ends
        # break the wet edge under the inspection saddle.
        if s==1:
            for i in range(22):
                ang=theta-1.69+i*.10
                radius=.467-.021*cos(i*.38)+rand.uniform(-.011,.009)
                band(radius,.506,ang,ang+.10,'chalking' if i in (8,9,10) else 'rebuilt')
                band(radius-.004,radius,ang,ang+.10,'dark coat',.0067)
        # Vary the start along the circumference. Rust is deepest
        # directly below the bolted flange. A pale bloom dries at its edge.
        for t,dep,rot in ((.296,1.84,-.66),(.501,1.04,-1.2),
                          (.739,1.65,-.8),(.928,1.22,-1.08)):
            if s==1 and t in (.501,.739):
                continue
            rot+=rand.uniform(-.23,.43)
            for i in range(9):
                ang=theta+rot+rand.uniform(-.36,.56)
                d=dep*rand.uniform(.22,1.05)/length
                w=rand.uniform(.044,.21)
                offset=.0085+i*.00037
                # Run to the underside, feather the colour before the point.
                for k in range(7):
                    q=k/7
                    u=t-d*q
                    mid=ang+(theta-ang)*.49*q*q
                    half=w*(1-.88*q)*rand.uniform(.68,1.19)
                    tint='stain' if k>=4 or i%4==1 else ('bleed' if i%3 else 'primer')
                    if i in (1,5):
                        tint='dark coat' if k>=4 else 'chalking'
                    band(u-d/7,u,mid-half,mid+half,tint,offset)
        # Welded longitudinal seam. Only the washed shoulder glints.
        for st,en in ((.078,.294),(.313,.44 if s>0 else .5),(.559,.735),(.76,.915)):
            pos=theta-(1.76 if s>0 else 1.53)
            b.pipe(pt(st,pos,0),pt(en,pos,0),.023,'alloy' if s==1 else 'flange',6)
        return
    # Local touch-up at the heel, mismatch below just one knee splice.
    if s>0:
        for i in range(9):
            ang=theta-.12+.20*i
            height=rand.uniform(.022,.043)
            b.face([pt(u,t,.003) for u,t in ((.493,ang),(.493,ang+.20),
                    (.496-height,ang+.20),(.493-height,ang))],'rebuilt')

def splices(b,a,c,s):
    """Split collar, torque stripe and the line of bolts on the flange."""
    z=(c-a).normalized()
    y=z.cross(X)
    for j,t in enumerate((.304,.747)):
        mid=a.lerp(c,t)
        newer=(s==1 and j==1 and not b.pad.j)
        b.collar(a,c,t,.41,.605,'flange' if newer else 'beam',16)
        b.collar(a,c,t,.051,.703,'shoe',16)
        for sign in (-1,1):
            b.pipe(mid+z*sign*.024,mid+z*sign*.081,.702,'alloy' if newer else 'steel',16)
        for k in range(12 if not b.pad.j else 6):
            theta=tau*k/(12 if not b.pad.j else 6)
            q=mid+.65*(X*cos(theta)+y*sin(theta))
            b.pipe(q-z*.117,q+z*.117,.041,'steel' if newer else 'flange',6)
        b.collar(a,c,t+.0067,.062,.621,'rail' if newer else 'rust',14)
        if not b.pad.j:
            # Two-hand jackscrew pads on opposite sides of the split,
            # with projecting, paired studs and a streak of torque paint.
            for angle in ((.74,3.88) if s>0 else (.22,3.36)):
                normal=X*cos(angle)-y*sin(angle)
                width=z.cross(normal)
                q=mid+.681*normal
                for side in (-1,1):
                    b.brick(q+z*side*.093,width*.424,-normal*.267,z*.156,
                            'zinc' if newer else 'dark coat')
                for side in (-1,1):
                    q1=q+width*.129*side
                    b.pipe(q1-z*.227,q1+z*.228,.057,'shoe',6)
                    b.pipe(q1-z*.258,q1-z*.194,.077,'flange',6)
                    b.pipe(q1+z*.182,q1+z*.226,.084,'alloy',6)
                b.brick(q+normal*.135,width*.087,-normal*.012,z*.292,
                        'paint chip' if newer else 'rust')
            if s<0:
                b.collar(a,c,t-.012,.18,.592,'bleed' if j==0 else 'stain',14)
    # One longer flash of exposed galvanising at a repaired weld.
    if s==1 and b.pad.j==0:
        b.collar(a,c,.790,.26,.558,'coping',16)
        b.collar(a,c,.799,.034,.563,'alloy',16)

def foundation(b,x,r):
    """Box pedestal and drain groove. Plate edges remain inside the RING seats."""
    foot=b.pad.foot(x,r,G)
    # Align foundation shoes to deck perimeter, not the angle of the offset pad.
    angle=b.pad.delta
    for h,w,d,z,k in [(.15,2.81,2.14,.073,'shoe'),(.043,2.74,2.07,.168,'rust'),
                      (.088,2.72,2,.22,'steel'),(.55,2.04,1.53,.52,'beam'),
                      (.08,2.27,1.7,.823,'flange')]:
        b.box(foot+z*UP,(w,d,h),k,angle)
    for i in (-1,1):
        for j in range(-2,3):
            point=foot+v(i*1.18,j*.38,.254)
            b.pipe(point,point+.12*UP,.088,'shoe',6)
            b.pipe(point+.12*UP,point+.15*UP,.055,'alloy',6)
        for j in (-1,0,1):
            u=foot+v(j*.81,i*.73,.77)
            b.beam(u,u+v(0,.22*i,-.49),.075,.12,'flange')
    if not b.pad.j:
        # Scupper staining and failed bedding compound on the exposed
        # face of each plinth, tucked under the overhanging cap plate.
        rnd=random.Random(170*int(x)+int(r))
        for k in range(13):
            x1=rnd.uniform(-.93,.93)
            w=rnd.uniform(.02,.155)
            h=rnd.uniform(.07,.52)
            ps=(v(x1-w,.768, .79),v(x1+w,.768,.79),v(x1+.21*w,.768,.79-h),v(x1-.34*w,.768,.795-h))
            b.face([foot+v(q.x*cos(angle)-q.y*sin(angle),q.y*cos(angle)+q.x*sin(angle),q.z)
                    +Y*.00055*k for q in ps],('stain','bleed','dark coat','rust')[k%4])
        for j in (-1,1):
            b.box(foot+v(j*1.039*cos(angle),j*1.039*sin(angle),.32),(.07,1.54,.145),'grout',angle)
    return foot+UP*.81

def seat(b,foot,end,r,forward):
    axis=(end-foot).normalized()
    b.pipe(foot,end,r,'beam',14,r*.94)
    b.pipe(foot-.18*axis,foot+.92*axis,r*1.18,'steel',14,r*1.10)
    for d,th,k in [(.90,.12,'flange'),(1.20,.33,'rail'),(1.47,.06,'coping')]:
        b.pipe(foot+d*axis,foot+(d+th)*axis,r*1.095,k,14)
    for s in (-1,1):
        post=foot+X*(s*.81)
        b.beam(post,foot+axis*(1.62 if forward else 1.18)+X*(r*.83*s),.14,.16,'beam')
        b.box(post,(.22,1,.16),'steel')

def brackets(p):
    """Pair of three-chord brackets with hubs below the deck grillage."""
    b=Batch(p,'Cantilever')
    corners=[]
    for s in (-1,1):
        x=5.12*s
        heel=foundation(b,x,511.45)
        toe=foundation(b,x,517.68)
        stay=v(x,-26.3,23.65)
        head=v(x,-1.8,Z-5.40)
        knee=toe.lerp(head,.533)
        corners.append((toe,knee,head,stay,heel))
        # Lower strut, backstay and open tie. The knee is picked *on* the sloping chord.
        seat(b,toe,head,.575,True)
        seat(b,heel,stay,.429,False)
        b.pipe(toe,stay,.33,'steel',12)
        b.pipe(stay,head,.345,'flange',12)
        b.pipe(stay,knee,.251,'beam',10)
        splices(b,toe,head,s)
        leaching(b,toe,head,s)
        for t in (.281,.702):
            b.collar(stay,head,t,.36,.396,'steel',12)
            b.collar(stay,head,t-.006,.066,.411,'flange',12)
        b.collar(toe,head,.53,1.52,.63,'flange' if s>0 or p.j else 'beam',14)
        if not p.j:
            for t in (.504,.556):
                b.collar(toe,head,t,.087,.663,'steel' if s==1 else 'rust',14)
                b.collar(toe,head,t+.0024,.037,.671,'zinc',14)
            # Outboard grease ports on each hub beneath weather hoods.
            # Dissimilar service covers on the two nodes.
            front=head+Y*.78
            hood='chalking' if s<0 else 'alloy'
            b.box(front+UP*.337,(.842,.52,.061),hood)
            b.box(front+UP*.285+Y*.238,(.862,.058,.095),hood)
            for sign in (-1,1):
                b.box(front+UP*.183+X*(.392*sign),(.051,.46,.299),'dark coat')
            b.pipe(front+Y*.025,front+Y*.199,.132,'zinc',12)
            b.pipe(front+Y*.181,front+Y*.222,.093,'rail' if s==1 else 'rust',6)
            b.pipe(front-X*.15-UP*.26,front-X*.15-UP*.54,.057,'redpipe',8)
            b.pipe(front-X*.15-UP*.33,front-X*.15-UP*.427,.09,'alloy',8)
            b.hanging(front-X*.15-UP*.525,head-Y*.18-UP*.5,.311,.038,'ink',8)
        b.collar(toe,head,.93,.11,.593,'shoe',14)
        # Crown nodal casting, backing blades and yoke to the radial stringers.
        b.pipe(head-UP*.43,head+UP*.53,.68,'beam',14,.75)
        b.pipe(head+UP*.5,head+UP*.64,.79,'flange',14)
        b.box(stay,(1.11,1.18,1.16),'flange')
        for xx,y,r in [(4.9,-7.5,.29),(4.9,7.5,.346),(9.14,.8,.22),(1.26,.8,.225)]:
            q=v(s*xx,y,Z-.81)
            b.pipe(head,q,r*1.17,'flange',10,r)
            b.collar(head,q,.86,.16,r*1.16,'beam')
            b.collar(head,q,.945,.19,r*1.17,'flange')
            b.box(q,(.75,.92,.20),'steel')
            b.box(q+.116*UP,(.83,.96,.064),'alloy')
        # Supports pick up the landings from underneath, leaving the passage clear.
        for j in range(RUNS):
            mid=landing(s,j)-UP*.307
            edge=mid+X*(s*.76)
            root=v(x,mid.y,mid.z)
            if j==0:
                lower=heel
                upper=heel.lerp(stay,(root.z-heel.z)/(stay.z-heel.z))
            else:
                lower=toe.lerp(head,(mid.y-toe.y)/(head.y-toe.y))
                upper=stay.lerp(head,(mid.y-stay.y)/(head.y-stay.y))
                b.pipe(lower,upper,.124 if j!=3 else .18,'beam',8)
                if root.z>upper.z:
                    b.pipe(upper,root,.15,'flange',8)
            b.web(root,edge,.22,.31,th=.035)
            if j==0:
                b.pipe(root,upper,.135,'beam')
            b.pipe(lower,edge,.129,'flange')
            b.box(edge,(.22,.39,.27),'steel')
            b.box(root,(.31,.32,.40),'beam')
            if j in (2,3,4):
                b.pipe(root+X*(1.8*s),v(x,-23.8+4.9*(j-2),24.0+(j-2)*.12),.091,'steel')
        b.pipe((s*8.21,-8.53,Z-1.52),(x,-8.51,24.36),.153,'flange')
    left,right=corners
    for i in (1,2,3):
        b.pipe(left[i],right[i],.24 if i==2 else .196,'steel')
        for t in (.083,.92):
            b.collar(left[i],right[i],t,.21,.29,'flange')
    # One pair of cross stays aft. Keep the forward opening clear.
    for i in (0,1):
        a=corners[i][0]
        end=corners[1-i][3]
        b.pipe(a,end,.117,'beam')
        b.collar(a,end,.087,.94,.19,'steel')
    for y in (-7.5,.8,7.5):
        w = 6.08 if abs(y)>2 else 9.8
        b.web((-w,y,Z-.52),(w,y,Z-.52),.48,.43,th=.054)
    b.finish()

def landing(s,j):
    """Centre of upper landing of flight j, at walking height."""
    return v(s*STAIR_X,START_Y+PITCH*(j+1)-LAND*.5,G+(j+1)*RISE*RISERS)

def cabinet(b,s):
    """Sea-facing galvanised cover. The north stair here has a newer box."""
    a=v(9.35*s,-9.23,Z-APRON_DROP)
    shade='new' if s==1 and b.pad.j==0 else 'red'
    b.box(a+UP*.56,(.58,.98,1.11),shade)
    b.box(a+UP*1.106,(.66,1.06,.048),'steel')
    b.box(a+UP*1.132,(.61,1.01,.032),shade)
    b.box(a+UP*.60-X*s*.30,(.04,.89,.89),'shoe')
    b.box(a+UP*.60-X*s*.321,(.026,.84,.845),shade)
    for side in (-1,1):
        b.box(a+UP*.70+X*s*(.298 if side>0 else -.339),(.02,.55,.32),'white')
        q=a+UP*.69+X*s*(.312 if side>0 else -.351)
        b.box(q-UP*.019,(.012,.091,.169),shade)
        b.box(q+UP*.085,(.013,.036,.064),shade)
        b.box(q+UP*.104-Y*.031,(.014,.138,.031),shade)
        b.box(q+UP*.016+Y*.085,(.014,.026,.134),shade)
    b.box(a+UP*.57+Y*.34-X*s*.356,(.05,.04,.24),'alloy')
    for h in (.22,.86):
        b.box(a+UP*h-Y*.426-X*s*.35,(.03,.07,.12),'alloy')
    b.box(a+UP*.29+X*s*.3,(.034,.74,.095),'rail')
    b.box(a+UP*.12,(.64,1.0,.1),'shoe')
    if shade=='new':
        # Newer rescue locker has an outboard identification panel, a
        # rolled rain cap and a different pair of exposed latch claws.
        b.box(a+UP*.61+Y*.497,(.446,.027,.557),'ivory')
        b.box(a+UP*.565+Y*.514,(.166,.016,.277),shade)
        b.box(a+UP*.765+Y*.514,(.222,.016,.054),shade)
        b.box(a+UP*.724+Y*.514,(.076,.016,.082),shade)
        b.box(a+UP*1.138,(.753,1.19,.029),'alloy')
        for j in (-1,1):
            b.box(a+v(j*.233,.51,.239),(.059,.058,.212),'alloy')
        b.box(a+UP*.172+Y*.504,(.552,.04,.066),'paint chip')

def guard(b,footpoints,h=1.055,paint='rail',toe=True):
    for q in footpoints:
        b.pipe(q-UP*.09,q+UP*h,.032,'flange',6)
        b.pipe(q-UP*.08,q+UP*.123,.053,'steel',6)
    for a,c in zip(footpoints, footpoints[1:]):
        b.pipe(a+UP*(h*.51),c+UP*(h*.51),.023,'flange',6,cap=False)
        b.pipe(a+UP*h,c+UP*h,.035,paint,6,cap=False)
        if toe:
            b.beam(a+UP*.024,c+UP*.024,.044,.167,'beam')

def upper_landing(b,s):
    """Pentagonal stage with a diagonal cut at 11.1 m. Last six risers turn 45 degrees."""
    z=Z-APRON_DROP
    side=4+s
    yaw=side*tau/SIDES
    y=START_Y+PITCH*RUNS-LAND
    outer=9.8 if s==1 else 9.73
    boundary=11.10*sqrt(2)
    outline=[(6.66*s,y),(outer*s,y),(outer*s,-6.78),
             (s*(boundary-6.78),-6.78),(6.66*s,6.66-boundary)]
    b.plate(outline,z,.18,'steel')
    for (x1,y1),(x2,y2) in zip(outline,outline[1:]+outline[:1]):
        b.beam((x1,y1,z-.12),(x2,y2,z-.12),.089,.225,'flange')
    for k in range(5):
        q=polar(side,0,10.11+.22*k,Z-.20*(k+1))
        b.box(q-UP*.047,(1.50,.259,.094),'beam',yaw)
        b.box(q+polar(side,0,.100,.001),(1.51,.054,.016),'rail',yaw)
    for d in (-1,1):
        q=polar(side,d*.77,10,Z-.14)
        m=polar(side,d*.77,11.10,z)
        b.beam(q,m,.12,.214,'flange')
        # Folding handles, stowed below the clear plane.
        b.pipe(m,m+UP*1.064,.036,'flange')
        b.pipe(m+UP*1.064,q+UP*.049,.038,'rail')
        b.pipe(m+UP*.56,q,.024,'beam')
        if d==s:
            guard(b,[m,v(s*6.66,6.66-boundary,z),v(s*6.66,y,z),v(s*(STAIR_X-.73),y,z)],1.064)
        else:
            guard(b,[m,v(s*(boundary-6.78),-6.78,z),v(s*outer,-6.78,z),
                     v(s*outer,-8.31,z),v(s*outer,y,z),v(s*(STAIR_X+.73),y,z)],1.064)
    cabinet(b,s)
    safety_gate(b,polar(side,s*.77,11.10,z),polar(side,-s*.70,11.10,z))

def stairs(p):
    b=Batch(p,'Escape stairs')
    for s in (-1,1):
        x=s*STAIR_X
        b.box((x,START_Y+.10,G+.053),(1.78,.417,.110),'shoe')
        for j in range(RUNS):
            y=START_Y+PITCH*j
            z=G+j*RISE*RISERS
            mid=landing(s,j)
            for k in range(RISERS-1):
                q=v(x,y+(.5+k)*TREAD,z+RISE*(k+1))
                changed=(k==14 and j==3) or (not p.j and
                    (s,j,k) in {(1,0,3),(1,1,12),(1,1,13),(1,4,6),(-1,0,11),(-1,2,7),(-1,2,8)})
                b.box(q-UP*.041,(1.443,TREAD+.046,.082),'flange' if changed else 'steel')
                # New nosings read in short runs. Paint has abraded back to
                # galvanized steel where boots round the bend at each rest.
                if k in (0,1,RISERS-2):
                    b.box(q-Y*.096,(1.443,.049,.014),'rail')
                elif not p.j:
                    shade='alloy'
                    thick=.043
                    offset=0.
                    length=1.44
                    if changed:
                        shade='safety enamel' if s>0 else 'ivory'
                        thick=.081
                    elif k in (2,3,15,16):
                        offset=s*(.364+.175*cos(3*j+.41*k))
                        length-=2*abs(offset)
                        shade='worn enamel'
                        thick=.069
                    b.box(q+Y*.117-UP*(.081-thick*.5)+X*offset,(length,.028,thick),shade)
            if j<RUNS-1:
                b.box(mid-UP*.085,(1.61,LAND,.17),'beam')
                b.box(mid-UP*.014,(1.53,LAND-.035,.031),'steel')
            for d in (-1,1):
                a=v(x+d*.739,y,z)
                c=mid-Y*(LAND*.5)+X*(d*.739)
                b.beam(a.lerp(c,.044) if j==0 else a,c,.104,.279,'beam')
                b.beam((a.lerp(c,.055) if j==0 else a)-UP*.142,c-UP*.142,.157,.047,'flange')
                q=[a.lerp(c,k/4) for k in range(5)]
                if j<RUNS-1 and not (s==d==1 and j==2):
                    q.append(c+Y*LAND)
                if s==d==1 and j==2:
                    safety_gate(b,c,c+Y*(LAND-.07),'flange')
                paint='rail' if (j,s,d,p.j)!=(1,-1,1,0) else 'flange'
                for point in q[:5]:
                    b.pipe(point,point+UP*1.064,.029,'flange',6)
                    if point==a or point==c:
                        b.pipe(point,point+UP*.165,.052,'shoe',6)
                for h in (.515,1.064):
                    rr=.041 if not p.j and h>1 else (.033 if h>1 else .022)
                    shade=paint if h>1 else 'flange'
                    if not p.j and h>1 and j in ((0,3) if s>0 else (2,4)):
                        shade='safety enamel' if d==s else 'worn enamel'
                    b.path([a+UP*h,c+UP*h]+([q[-1]+UP*h] if len(q)>5 else []),rr,shade)
                if not p.j:
                    # Rounded hand returns and replaceable plated sockets.
                    if j==0:
                        elbow_run(b,[a+UP*1.064,a+v(0,-.227,1.064),
                                     a+v(0,-.227,.558),a+UP*.515],.041,'safety enamel',.134)
                    for t in (a,c):
                        b.pipe(t+UP*.071,t+UP*.315,.061,'chalking' if j!=3 else 'dark coat')
                    b.pipe(c+UP*.922,c+UP*1.067,.051,'flange')
                    if j in (0,2,4):
                        b.pipe(a+UP*.433,a+UP*.549,.055,'alloy')
                if j<RUNS-1:
                    b.box(c+Y*(LAND*.5),(.084,LAND,.29),'flange')
        upper_landing(b,s)
    b.finish()

def halyard(p,b,foot,mouth):
    'The loaded fall is taut. The loose return bows in the same gust as the sock.'
    # Tipping tackle. Pick up the hinged mast below the flood, tie off
    # outside the clear stair, two keeper plates straddling the sheave.
    upper=mouth+v(.41,-.161,-2.94)
    lower=foot+v(.341,-.16,1.157)
    b.beam(mouth-2.94*UP,upper,.104,.087,'beam')
    b.beam(foot+UP*1.05,lower,.125,.154,'flange')
    for sign in (-1,1):
        offset=Y*.071*sign
        b.pipe(upper+offset-Y*.014,upper+offset+Y*.014,.136,'flange',10)
        b.pipe(lower+offset-Y*.023,lower+offset+Y*.023,.14,'alloy',10)
    b.pipe(upper-Y*.143,upper+Y*.152,.058,'steel',8)
    b.pipe(lower-Y*.123,lower+Y*.186,.083,'shoe')
    b.pipe(lower+Y*.136,lower+Y*.204,.097,'ochre')
    b.pipe(lower-X*.079,upper-X*.097,.017,'shoe',6)
    eye=foot+v(.27,.17,.86)
    b.pipe(foot+UP*.86,eye,.039,'steel')
    b.pipe(eye-Y*.078,eye+Y*.077,.055,'alloy')
    b.hanging(lower-Y*.089,eye,.517,.023,'ink',10)
    # Downwind offset plus two transverse modes with anchored ends.
    w=v(cos(p.wind-p.yaw),sin(p.wind-p.yaw),0)
    transverse=UP.cross(w)
    c=Batch(p,'Tipping halyard')
    def pos(t):
        return (lower+.084*X).lerp(upper+.098*X,t)+w*(.346*sin(pi*t))
    c.path([pos(i/24) for i in range(25)],.018,'old lacing')
    ob=c.finish()
    ob.shape_key_add(name='Basis')
    for j,(direction,amp) in enumerate(((transverse,.154),(w,.079),(transverse,.062))):
        key=ob.shape_key_add(name=('Belly','Lift','Second bend')[j],from_mix=False)
        key.slider_min=-1.
        for vtx in key.data:
            t=max(0,min(1,(vtx.co.z-lower.z)/(upper.z-lower.z)))
            vtx.co+=direction*(amp*sin((2 if j==2 else 1)*pi*t))
        for f in range(-3,226,3):
            t=f/base.FPS
            key.value=(.75*sin(t*(3.17,4.06,8.36)[j]+(1.4,.28,1.15)[j])+
                       .22*cos(t*(4.26,6.77,10.45)[j]+.6))
            key.keyframe_insert('value',frame=f)
    ob.data.shape_keys.name=p.prefix+'Tackle'
    ob.data.shape_keys.animation_data.action.name=p.prefix+'Halyard'

def mast_stage(p):
    """Small access gantry off the third rest. Fixed sheave for tipping the mast."""
    b=Batch(p,'Signal platform')
    a=landing(1,2)
    bottom=V(base.PAD_SOCKS[p.j])
    offset=bottom-p.origin
    q=v(offset.x*cos(p.yaw)+offset.y*sin(p.yaw),-offset.x*sin(p.yaw)+offset.y*cos(p.yaw),a.z)
    c=q+v(-.46,-1.15,0)
    # Swing gate at the third landing separates the stair from the mast.
    b.box(c-UP*.119,(1.35,3.42,.234),'steel')
    for s in (-1,1):
        b.web(c+v(.61*s,-1.72,-.19),c+v(.61*s,1.72,-.19),.14,.26,th=.035)
    guard(b,[c+v(-.65,-1.692,0), c+v(.642,-1.692,0),c+v(.642,0,0),
             c+v(.642,1.69,0), c+v(-.65,1.69,0), c+v(-.65,.37,0), c+v(-.65,-.49,0)],
             paint='rail' if p.j else 'safety enamel')
    if not p.j:
        # Three small roosts across the seaward guard. The edges are
        # more conspicuous than the top at this grazing view angle.
        for x,w in ((-.464,.118),(-.229,.076),(.36,.21)):
            stop=c+v(x,1.69,1.055)
            b.pipe(stop-w*X,stop+w*X,.051,'chalk')
            for j in (-1,0,1):
                t=stop+X*j*w*.55+Y*.031
                b.pipe(t,t-UP*(.116+w*cos(j)),.026,'salt',6,.009)
    b.pipe((5.12,-19.25,15.05),q-UP*.28,.155,'beam')
    b.pipe((5.12,-14.35,17.65),q-UP*.28,.145,'beam')
    b.pipe(a-UP*.287,q-UP*.287,.165,'flange')
    b.box(q+v(-.237,0,.18),(.77,.69,.36),'beam')
    b.box(q+v(-.22,0,.37),(.82,.72,.05),'alloy')
    b.box(c+v(.26,-.75,.468),(.45,.552,.94),'coping')
    b.box(c+v(.26,-.75,.953),(.50,.6,.045),'steel')
    b.box(c+v(.486,-.75,.58),(.021,.303,.436),'beam')
    b.box(c+v(.505,-.75,.71),(.03,.18,.093),'rail')
    for d in (-.16,.16):
        b.box(q+v(d,0,.671),(.072,.443,.67),'steel')
    b.pipe(q+v(-.29,0,.815),q+v(.29,0,.815),.116,'alloy')
    b.pipe(q+UP*.44,q+UP*1.62,.142,'shoe',10)
    b.pipe(q+UP*1.35,q+UP*2.4,.174,'beam',10,.141)
    b.pipe(q+UP*2.38,q+UP*5.73,.134,'coping',12,.115)
    b.pipe(q+UP*5.69,q+UP*10.18,.108,'flange',12,.087)
    mouth=v(q.x,q.y,bottom.z)
    b.pipe(q+UP*10.17,mouth-UP*.61,.085,'coping',12,.065)
    for h,r in [(1.43,.181),(2.36,.154),(5.70,.147),(10.16,.115)]:
        b.pipe(q+UP*(h-.046),q+UP*(h+.075),r,'steel')
    # Two bands of sun-bleached signal paint on the portion above deck.
    for z in (Z+.35,Z+2.45):
        b.pipe((q.x,q.y,z),(q.x,q.y,z+.74),.110 if z<Z+1 else .087,'sockpaint')
    b.pipe(mouth-UP*.86,mouth-UP*.59,.112,'steel',10)
    b.pipe(mouth-UP*.62,mouth-UP*.55,.134,'alloy',10)
    b.hanging(c+v(.26,-.46,.61),q+UP*.78,.17,.028,'shoe',5)
    if not p.j:
        halyard(p,b,q,mouth)
    b.finish()

def pivot(p):
    """Open ring. A captive bearing below turns with the hoop."""
    b=Batch(p,'Rocker bearing')
    for h1,h2,rad,k in [(-.59,-.534,.101,'shoe'),(-.55,-.485,.149,'steel'),(-.49,-.432,.079,'alloy')]:
        b.pipe((0,0,h1),(0,0,h2),rad,k,12)
    def pt(j):
        return v(0,.451*cos(j*tau/SOCK_HOOP),.451*sin(j*tau/SOCK_HOOP))
    for j in range(SOCK_HOOP):
        b.pipe(pt(j),pt(j+1),.022,'alloy',6,cap=False)
        if j%3==0:
            b.pipe(pt(j)-X*.024,pt(j)+X*.069,.03,'shoe',6)
    for d in (-1,1):
        b.pipe((0,0,-.50),(0,d*.33,-.305),.021,'steel')
    hoop=b.finish(base.PAD_SOCKS[p.j],p.wind)
    yaw_motion(p,hoop)

def swivel(p):
    """Fixed shielded illuminator offset from the rotating indicator."""
    from mathutils import Matrix
    a=V(base.PAD_SOCKS[p.j])
    b=Batch(p,'Sock flood')
    # The longer near boom washes the end of the drooping cone while
    # the deep cowl still conceals the lens from the deck.
    pos=v(1.54,1.98,-1.49) if not p.j else v(1.12,1.54,-1.234)
    target=v(2.32,0,-.46) if not p.j else v(1.87,0,-.25)
    aim=(target-pos).normalized()
    b.pipe((0,0,-1.93),pos-aim*.176,.041,'steel')
    b.pipe((0,0,-2.64),pos-aim*.21,.028,'beam')
    b.pipe(pos-aim*.36,pos-aim*.065,.141,'shoe',10,.179)
    for h in (-.32,-.261,-.205):
        b.pipe(pos+aim*h,pos+aim*(h+.024),.184,'beam',10)
    b.pipe(pos-aim*.07,pos,.188,'steel',12)
    b.pipe(pos,pos+aim*.009,.149,'lens',12)
    # Flared cowl, open to the fabric.
    b.pipe(pos-aim*.005,pos+aim*.117,.186,'beam',12,.272,False)
    b.hanging((0,0,-2.18),pos-aim*.36,.211,.016,'ink',6)
    b.finish(a,p.wind)
    if p.j==0:
        rot=Matrix.Rotation(p.wind,3,'Z')
        light=bpy.data.lights.new('PAD_LAMP_Sock 4400K','SPOT')
        light.energy=SOCK_WATTS
        light.use_temperature=True
        light.temperature=4400.
        light.spot_size=radians(99)
        light.spot_blend=.43
        light.shadow_soft_size=.112
        ob=bpy.data.objects.new(light.name,light)
        p.col.objects.link(ob)
        ob.location=a+rot@(pos+aim*.041)
        ob.rotation_euler=(rot@aim).to_track_quat('-Z','Y').to_euler()

def yaw_motion(p,ob):
    for f in range(-3,226,3):
        t=f/base.FPS+2.344*p.j
        yaw=-1.1+2.1*p.j+5.76*sin(1.89*t+.4)+2.17*sin(3.71*t-.6)+.79*sin(6.58*t)
        ob.rotation_euler.z=p.wind+radians(yaw)
        ob.keyframe_insert('rotation_euler',index=2,frame=f)
    ob.animation_data.action.name=ob.name+' yaw'
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'

def sock_pose(p,frame):
    """Sweep an open cone along an inextensible centre line.
    The pressure front arrives farther down the cloth later. The low
    frequency modes steer the axis, the high ones crumple the hem.
    """
    u=np.linspace(0,1,SOCK_PANELS+1)[:,None]
    a=tau*np.arange(SOCK_HOOP)[None,:]/SOCK_HOOP
    L=SOCK_LENGTHS[p.j]
    t=frame/base.FPS+p.j*2.344-u*L/base.WIND_SPEED
    sn,cs=np.sin,np.cos
    gust=.55+.22*sn(2.32*t-1.22)+.23*sn(4.06*t+.47)
    travel=1-np.exp(-11*u)
    # The mouth stays horizontal. A lull loads the wet cloth.
    # Wet cloth has a pronounced catenary in the lulls. As pressure
    # builds it rounds out at the mouth first, then the hem snaps up.
    pitch=travel*(-.205-.357*u+.107*sn(3.17*t-.7)+.128*gust)
    pitch+=u**1.27*(.178*cs(8.36*t+.73*sn(t*3))+
                    (.207+.17*gust)*sn(14.2*t+.87*sn(2.85*t)+.3*p.j))
    yaw=travel*(.104*sn(2.21*t+.48)+u*(.155*cs(7.582*t)+.137*sn(13.52*t)))
    def integrate(v):
        return np.vstack(([[0.]],np.cumsum((v[1:]+v[:-1])*.5,axis=0)))*L/SOCK_PANELS
    x,y,z=(integrate(v) for v in (cs(yaw)*cs(pitch),sn(yaw)*cs(pitch),sn(pitch)))
    # Transverse pleats develop from radial seams. One off-centre fold deepens at the exit.
    b=a+.161*u*sn(t*6.74)+.105*u
    r=.449-(.245+.021*p.j)*u
    r=r+travel*(.011*sn(5*b+.62*sn(t*9))+.006*sn(9*b+1.2*u))
    r+=.022*u*sn(3*b+4.2*t-.66)+.009*u*sn(16*t+4*b)
    # Off-axis wrinkles, stronger on the smaller downwind opening.
    r+=u**3*(.066*sn(2*b+5.6*t)+.033*cs(4*b+12.1*t))
    r+=travel*.032*sn(8.2*t+1.43*sn(3*b)+1.9*u+2*b)
    h=r*cs(b)
    k=r*sn(b)
    fore=.073*u**3*sn(2*b+15.4*t)+.023*u*sn(21.19*t+3*b)
    # Worn seam allowances release in two small tufts. Fraying rides
    # the same shape keys and follows the hem as it rolls.
    shreds=np.zeros_like(a)
    shreds[0, [2,3,4,12,15,16,17] if not p.j else [1,6,7,8,13,14,19]]=(.04,.147,.033,.094,.062,.181,.023)
    fore+=u**28*shreds*(.88+.12*sn(18.4*t+2*b))
    k+=u**26*shreds*.69*cs(17.1*t+b)
    # Local orthogonal frame, including the tilt at the moving tail.
    x=x-sn(yaw)*h-cs(yaw)*sn(pitch)*k+fore
    y=y+cs(yaw)*h-sn(yaw)*sn(pitch)*k
    z=z+cs(pitch)*k
    return np.stack([x,y,z],-1).astype(np.float32).reshape(-1,3)

def sock(p):
    b=Batch(p,'Windsock')
    n=SOCK_HOOP
    b.verts=sock_pose(p,0).tolist()
    for i in range(SOCK_PANELS):
        color=('sock','silk','sock','silk','tail')[i*5//SOCK_PANELS]
        if i==0 or i==SOCK_PANELS-3:
            color='binding'
        if i>=SOCK_PANELS-2:
            color='selvage'
        if i in (10,32):
            color='tack'
        for j in range(n):
            q,r=i*n+j,i*n+(j+1)%n
            b.faces.append((q,r,r+n,q+n))
            b.codes.append(color if i<SOCK_PANELS-1 or j%5 else 'tail')
            b.smooth.append(True)
    ob=b.finish(base.PAD_SOCKS[p.j],p.wind)
    yaw_motion(p,ob)
    ob.shape_key_add(name='Basis')
    keys=ob.data.shape_keys
    keys.name=p.prefix+'Gusts'
    keys.use_relative=False
    for f in range(SOCK_STEP,SOCK_END+1,SOCK_STEP):
        sk=ob.shape_key_add(name='Frame %03d'%f,from_mix=False)
        sk.data.foreach_set('co',sock_pose(p,f).ravel())
        sk.interpolation='KEY_CARDINAL'
    for f in (0,SOCK_END):
        keys.eval_time=10*f/SOCK_STEP
        keys.keyframe_insert('eval_time',frame=f)
    act=keys.animation_data.action
    act.name=p.prefix+'Airflow'
    # 4.5 can put the object and Key on two different slots of one action.
    # Explicitly traverse both, so eval_time also samples linear frame time.
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation='LINEAR'

def build():
    col=bpy.data.collections.new('PAD')
    bpy.context.scene.collection.children.link(col)
    m=colors()
    # Each entry produces a separately editable group, with no live dependencies.
    for j in range(len(base.PADS)):
        p=Pad(j,col,m)
        for create in (platform, markings, perimeter, safety_net, touchdown,
                       wheel_marks, history, brackets, joint_bands, stairs,
                       runoff, services, mast_stage, controls, emergency_set, pivot, swivel, sock):
            create(p)
