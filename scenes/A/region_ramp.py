"""Gando / port service equipment. All dimensions in metres.

Two local frames under the apron root. The stair climbs in +Y and the light
projects in +Y of the head (pivot at the virtual source, glass set back).
The entrance is at LOW. TOP locates the next tread station where the
landing begins. All wear indices start at the foot of the stair, from zero.
The release webbing lifts in the wind and a wire lags behind the gust.
The practical is aimed in apron space,
directly under the package root, independently of the head mesh.

No operators, live simulations or external data.
"""
import math
from math import sin, cos, pi, tau, atan2, radians
import random

import bpy
from mathutils import Matrix, Vector as V
import base
import shared
import craft

SEED = 630073
SIDES = (-1, 1)

# Stair traveller, tread schedule and damage
TREADS = 13
LOW = -base.STAIR_SIZE[1]*.5+.32
GOING = .35
RISE = (base.LANDING_H-.267)/TREADS
TOP = LOW + GOING*TREADS
NEW_TYRE = (-1, -1)  # cheek, axle
WORN = (1, 5, 11)  # raised lips just past each change of step
DIPS = {2: -1, 8: 1}
POST_Y = (LOW-.068, -1.32, .17, TOP-.014, 2.778)
RAIL_H = base.STAIR_SIZE[2]-.026
RAIL_BEND = TOP+.249
RETURN_X = .830
RAIL_X = base.STAIR_SIZE[0]*.5-.1
RAIL_SPLICES = (-.29,1.32)
GUARD_HEIGHT = .464
GUARD_START = (2.135,1.908)  # independently retracted door guards
PUNCH = (12,3)  # slots across and along each tread
GRIP_WEAR = ((-2.65,-1.95),(1.67,2.79),(-2.21,-1.68),(1.74,2.79))
STEP_W = .878  # half width
STEP_D = .151  # half depth before rolling the nosing
LIP_DIVS = 40
AXLES = ((-1.525, .206), (2.22, .258))
ARCH_DIVS = 32
WING_FIXINGS = (41,136)
BRAKE_SIDE = -1
FORK_RAKE = .141
FORK_SPAN = 1.028
WEB_STEPS, WEB_TURN = 18, 12
WEB_LENGTH, WEB_WIDTH = .361, .070

# Tower sections (bottom, top, radius), stays, supply lead and flood
COLUMN = ((.85, 2.92, .084), (2.8, 4.89, .064), (4.76, 6.54, .048))
STAYS = ((-.58,-.303),(.58,-.303),(.08,.37))
TURNS = 4  # regular turns, plus one longer bight
VENTS = 8
PRISMS = 19
REFLECTOR_POWER = 65.

X, Y, Z = (V(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
I = Matrix.Identity(3)
ZERO = (0,0,0)


# Surface finishes and optical face

def paint(name, hexcode, rough, metal=0., coat=0.):
    m = bpy.data.materials.new('RAMP_'+name)
    m.use_nodes = True
    p = craft.principled(m)
    m.diffuse_color = shared._linear('#'+hexcode)
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = .29
    return m

def finishes():
    m = {k: shared.finish(k, 'RAMP_Service') for k in ('steel','alloy','rubber','well','chrome')}
    m.update(cream=paint('OldIvory','C8C1A9',.42,.07,.11),
             chalk=paint('SunBleached','E1D8BB',.51,.01,.05),
             grey=paint('DoveGrey','93918B',.49,.18,.09),
             treadpaint=paint('AntiSlip','484542',.68,.16),
             ochre=paint('SafetyYellow','B99C60',.64,.10),
             blush=paint('OxideRun','A08264',.72,.05),
             oil=paint('LeakedGrease','443830',.43,.32),
             oxide=paint('Bloom','693B29',.77,.18),
             lap=paint('WornGalvanising','9C978B',.54,.53),
             repair=paint('ColdZinc','9A9C96',.46,.29),
             liner=paint('WornCushion','49443F',.72),
             slate=paint('StoresEnamel','4B5457',.59,.21),
             primer=paint('StrippedEdge','92573B',.69,.13),
             tube=paint('RailPaint','B5B3A5',.47,.29,.08),
             grip=paint('PolishedGrip','E2E2D9',.267,.61),
             zinc=paint('WeatheredZinc','777879',.54,.64),
             silver=paint('Burnished','CDCEC7',.235,.82),
             rust=paint('Oxide','734E3B',.64,.23),
             red=paint('Primer','974633',.63),
             hood=paint('Hood','373839',.53,.24),
             green=paint('FieldCase','737362',.49,.18),
             canvas=paint('Flax','E6D7B7',.78),
             selvage=paint('Selvage','D5C59C',.59),
             binding=paint('Binding','AA7447',.71),
             new=paint('Spare','747575',.59),
             stone=paint('ReplacementWheel','D2D4D1',.39,.26,.14),
             cable=paint('WireRope','777476',.44,.72),
             cord=paint('DrawRope','9B805D',.76),
             road=paint('RoadDust','595448',.76),
             sidewall=paint('Carcass','333236',.62),
             glass=paint('EMIT_Reflector','FFC588',.21,.16))
    for k in ('road','sidewall'):
        craft.vary(m[k],hue=.017,value=.29,rough=.13,scale=14.,seed=SEED%100)
    craft.grime(m['road'],amount=.45,height=.21,streaks=False)
    for i,k in enumerate(('cream','grey','zinc','rust','red','new','silver','green','hood')):
        craft.vary(m[k],hue=.014,value=.27 if k!='silver' else .16,rough=.17,scale=3.7,seed=i+SEED%100)
    for i,k in enumerate(('cream','grey','steel','alloy','new')):
        craft.grime(m[k],amount=.44 if k!='new' else .23,height=.73,streaks=k=='cream',seed=i+3.)
    craft.vary(m['chalk'],hue=.012,value=.21,rough=.19,scale=5.,seed=SEED%100)
    craft.grime(m['chalk'],amount=.67,streaks=True,seed=11)
    for i,k in enumerate(('treadpaint','ochre','tube','grip','primer',
                          'blush','oil','oxide','lap','repair','liner','slate','stone','cable','cord')):
        craft.vary(m[k],hue=.013,value=.28,rough=.14,scale=6.2,seed=33+i)
    m['tread']=shoe_polish(True)
    m['boots']=shoe_polish(False)
    # The unlined canvas passes a little tungsten through its weave.
    for k,weight in (('canvas',.35),('selvage',.23),('binding',.087)):
        cloth=m[k]
        nt=cloth.node_tree
        p=craft.principled(cloth)
        p.inputs['Sheen Weight'].default_value=.28
        thin=nt.nodes.new('ShaderNodeBsdfTranslucent')
        thin.inputs['Color'].default_value=cloth.diffuse_color
        thin.location=(115,-375)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=weight
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(thin.outputs[0],mix.inputs[2])
        mix.location=(362,122)
        out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        out.location=(594,130)
        nt.links.new(mix.outputs[0],out.inputs['Surface'])
    glass_finish(m['glass'])
    return m

def shoe_polish(worn):
    """Local X is across the flight. Polishing from shoes is irregular, fades
    down the face of the rolled edge, and is offset on each worn tread."""
    mat=paint('FootTraffic' if worn else 'DullTread','82837F',.47,.49)
    nt=mat.node_tree
    p=craft.principled(mat)
    def node(kind,x,y):
        q=nt.nodes.new('ShaderNode'+kind)
        q.location=(x,y)
        return q
    def feed(socket,v):
        if isinstance(v,bpy.types.NodeSocket):
            nt.links.new(v,socket)
        else:
            socket.default_value=v
    def math_node(method,a,b,x,y):
        n=node('Math',x,y)
        n.operation=method
        feed(n.inputs[0],a)
        feed(n.inputs[1],b)
        return n.outputs[0]
    def between(source,lo,hi,out0,out1,x,y):
        n=node('MapRange',x,y)
        n.clamp=True
        for socket,v in zip(n.inputs,(source,lo,hi,out0,out1)):
            feed(socket,v)
        return n.outputs[0]
    co=node('TexCoord',-2100,100)
    xyz=node('SeparateXYZ',-1900,200)
    feed(xyz.inputs[0],co.outputs['Object'])
    a,_,c=xyz.outputs
    coarse=node('TexNoise',-1920,0)
    feed(coarse.inputs[0],co.outputs['Object'])
    coarse.inputs['Scale'].default_value=2.35
    coarse.inputs['Detail'].default_value=3.
    fine=node('TexNoise',-1680,-200)
    feed(fine.inputs[0],co.outputs['Object'])
    fine.inputs['Scale'].default_value=20.
    fine.inputs['Detail'].default_value=3.
    dx=between(coarse.outputs[0],.23,.78,-.334,.307,-1630,225)
    radius=math_node('ABSOLUTE',math_node('ADD',a,dx,-1410,230),0.,-1220,260)
    fold=math_node('SUBTRACT',base.LANDING_H+.012,c,-1660,498)
    depth=math_node('MODULO',fold,RISE,-1430,508)
    drop=between(depth,.049,.089,0.,.27,-1210,540)
    scars=between(fine.outputs[0],.19,.81,-.17,.196,-1190,-54)
    distance=math_node('ADD',math_node('ADD',radius,drop,-993,356),scars,-759,272)
    # Most steps are dark with ground-in rubber across the path of feet.
    # On three proud nosings that track has been stripped through to aluminium.
    rub=between(distance,.174 if worn else .218,.34 if worn else .465,1.,0.,-560,174)
    tone=node('MixRGB',-314,433)
    target=shared._linear('#E6E5DD' if worn else '#302F2A')
    for socket,value in zip(tone.inputs,(rub,mat.diffuse_color,target)):
        feed(socket,value)
    feed(p.inputs['Base Color'],tone.outputs[0])
    feed(p.inputs['Roughness'],between(rub,0,1,.56,.18 if worn else .76,-310,139))
    feed(p.inputs['Metallic'],between(rub,0,1,.47,.86 if worn else .11,-310,-130))
    return mat

def glass_finish(mat):
    """Tungsten behind a ribbed, slightly browned plate. Keep the direct lamp
    independent of the material, including for the light department's trims."""
    nt=mat.node_tree
    p=craft.principled(mat)
    p.inputs['Emission Strength'].default_value=REFLECTOR_POWER
    p.inputs['Emission Color'].default_value=(*base.WORK_RGB,1.)
    mat.cycles.emission_sampling='NONE'
    def op(typ,operation,loc,*values):
        n=nt.nodes.new('ShaderNode'+typ)
        n.location=loc
        n.operation=operation
        for i,v in enumerate(values):
            if isinstance(v,bpy.types.NodeSocket):
                nt.links.new(v,n.inputs[i])
            else:
                n.inputs[i].default_value=v
        return n.outputs['Value' if operation in ('DOT_PRODUCT','LENGTH') else 0]
    tex=nt.nodes.new('ShaderNodeTexCoord')
    tex.location=(-1370,250)
    xyz=tex.outputs['Object']
    uv=op('VectorMath','MULTIPLY',(-1160,300),xyz,(3.28,0.,5.12))
    d=op('VectorMath','LENGTH',(-920,300),uv)
    x=op('VectorMath','DOT_PRODUCT',(-1160,0),xyz,(PRISMS*tau/.575,0.,.8))
    wave=op('Math','COSINE',(-920,-50),x)
    f=op('Math','MULTIPLY',(-725,-70),wave,.016)
    # Baked-on deposits soften the prism return towards the edges.
    grit=nt.nodes.new('ShaderNodeTexNoise')
    grit.location=(-1170,-304)
    nt.links.new(xyz,grit.inputs[0])
    grit.inputs['Scale'].default_value=22.
    grit.inputs['Detail'].default_value=5.
    grit.inputs['Roughness'].default_value=.69
    marks=op('Math','SUBTRACT',(-925,-285),grit.outputs[0],.5)
    smudge=op('Math','MULTIPLY',(-720,-287),marks,.152)
    flute=op('Math','ADD',(-532,-190),smudge,f)
    r=op('Math','ADD',(-532,150),flute,d)
    lamp=nt.nodes.new('ShaderNodeValToRGB')
    lamp.location=(-352,10)
    ramp=lamp.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=(*base.WORK_RGB,1.)
    ramp.elements[1].color=(.027,.007,.0014,1.)
    ramp.elements.new(.51).color=(.55,.224,.077,1.)
    ramp.elements.new(.84).color=(.16,.052,.013,1.)
    rough=op('Math','ADD',(-325,-310),smudge,.209)
    nt.links.new(rough,p.inputs['Roughness'])
    nt.links.new(r,lamp.inputs['Fac'])
    nt.links.new(lamp.outputs['Color'],p.inputs['Emission Color'])


# Construction helpers

def basis(axis, ref=X):
    w=V(axis).normalized()
    u = ref if abs(w.dot(ref))<.999 else (Y if abs(w.y)<.999 else Z)
    v=w.cross(u).normalized()
    return Matrix((v.cross(w),v,w)).transposed()

def obj(parent, name, data=None, pos=ZERO, angles=ZERO):
    o=bpy.data.objects.new('RAMP_'+name,data)
    parent.users_collection[0].objects.link(o)
    o.parent=parent
    o.location=pos
    o.rotation_euler=angles
    if data is None:
        o.empty_display_size=.12
    return o

class Part:
    """Build one related group of static pressings or fittings per mesh."""
    def __init__(self, parent, name):
        self.parent,self.name=parent,name
        self.verts,self.faces,self.slots,self.indices,self.smooth=[],[],[],[],[]
    def add(self, mat, verts, faces, smooth=False, start=None):
        k=len(self.verts) if start is None else start
        self.verts.extend(verts)
        if mat not in self.slots:
            self.slots.append(mat)
        slot=self.slots.index(mat)
        for face in faces:
            self.faces.append(tuple(i+k for i in face))
            self.indices.append(slot)
            self.smooth.append(smooth)
    def box(self,m,c,size,rot=I):
        a,b,d=(v*.5 for v in size)
        verts=[V(c)+rot@V((x*a,y*b,z*d)) for z in SIDES for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.add(m,verts,[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
    def beam(self,m,a,b,width,depth=None,ref=X):
        a,b=V(a),V(b)
        self.box(m,(a+b)*.5,(width,depth or width,(b-a).length),basis(b-a,ref))
    def rod(self,m,a,b,r,n=12):
        a,b=V(a),V(b)
        self.turn(m,a,b-a,[(0,r),((b-a).length,r)],n)
    def turn(self,m,c,axis,profile,n=24,flat=False,loop=False):
        """Turn (distance along axis, radius) pairs around c. Loop closes a rim."""
        rot=basis(axis)
        u,v,w=rot.col
        ring=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        verts=[V(c)+w*d+q*r for d,r in profile for q in ring]
        self.rings(m,verts,n,not flat and n>7,loop)

    def rings(self,m,verts,n,smooth=True,loop=False,trim=()):
        """m varies along the run, optional (finish, edges) vary around its section."""
        end=len(verts)-n
        start=len(self.verts)
        self.verts.extend(verts)
        def faces(mat,rows,soft):
            if mat not in self.slots:
                self.slots.append(mat)
            self.faces.extend(rows)
            self.indices.extend([self.slots.index(mat)]*len(rows))
            self.smooth.extend([soft]*len(rows))
        mats = m if isinstance(m,list) else [m]*(len(verts)//n)
        stripe={}
        for mat,edges in trim:
            if mat not in self.slots:
                self.slots.append(mat)
            stripe.update((j,self.slots.index(mat)) for j in edges)
        for i in range(0,len(verts) if loop else end,n):
            a,b=start+i,start+(i+n)%len(verts)
            faces(mats[i//n],[(a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n)],smooth)
            for j,slot in stripe.items():
                self.indices[j-n]=slot
        if not loop:
            faces(mats[0],[tuple(range(start+n-1,start-1,-1))],False)
            faces(mats[-1],[tuple(range(start+end,start+end+n))],False)

    def tube(self,m,points,r,n=10):
        p=list(map(V,points))
        verts=[]
        u=basis(p[1]-p[0]).col[0].copy()
        for i,c in enumerate(p):
            w=(p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
            v=w.cross(u).normalized()
            u=v.cross(w)
            verts.extend(c+r*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n))
        self.rings(m,verts,n)

    def plate(self,m,c,u,v,outline,thickness):
        """Extruded profile, given as ordered offsets in the u,v plane."""
        d=u.cross(v).normalized()*(thickness*.5)
        area=sum(x*y1-x1*y for (x,y),(x1,y1) in zip(outline,outline[1:]+outline[:1]))
        if area<0:
            outline=outline[::-1]
        self.rings(m,[V(c)+x*u+y*v+s*d for s in SIDES for x,y in outline],len(outline),False)

    def bolt(self,c,axis,r=.014,m='steel',washer='zinc'):
        if washer:
            self.rod(washer,V(c)-axis*(r*.13),V(c)+axis*r*.24,1.42*r,12)
        self.turn(m,c,axis,[(0,r),(.87*r,r),(1.04*r,.78*r)],6)

    def finish(self,rounding=0.,segments=2):
        mesh=bpy.data.meshes.new('RAMP_'+self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        for key in self.slots:
            mesh.materials.append(MATERIALS[key])
        mesh.polygons.foreach_set('material_index',self.indices)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        ob=obj(self.parent,self.name,mesh)
        if rounding:
            mod=ob.modifiers.new('RAMP_RolledEdge','BEVEL')
            mod.width=rounding
            mod.segments=segments
            mod.harden_normals=True
        return ob

def fair(points,subdivide=5):
    """Cubic Hermite cable interpolation, with chord-length-weighted tangents."""
    p=[V(v) for v in points]
    result=[]
    for i,(b,c) in enumerate(zip(p,p[1:])):
        a=p[max(i-1,0)]
        d=p[min(i+2,len(p)-1)]
        length=(b-c).length
        m=(c-a)*length/((c-b).length+(b-a).length)
        n=(d-b)*length/((d-c).length+(c-b).length)
        for j in range(subdivide):
            t=j/subdivide
            result.append(b.lerp(c,t*t*(3.-2*t))+t*(1-t)*((1-t)*m-t*n))
    return result+[p[-1]]

def spot(root):
    name='RAMP_LAMP_Crown'
    data=bpy.data.lights.new(name,'SPOT')
    data.energy=base.WORK_W
    data.color=base.WORK_RGB
    data.spot_size=radians(base.WORK_CONE)
    data.spot_blend=.64
    data.shadow_soft_size=base.WORK_RADIUS
    data.specular_factor=base.WORK_SPECULAR
    axis=(V(base.MAST_TARGET)-V(base.MAST)).normalized()
    obj(root,'LAMP_Crown',data,base.MAST,axis.to_track_quat('-Z','Y').to_euler())
    return atan2(-axis.x,axis.y), math.asin(axis.z)


# Rolling gear common to steps and tower

def hub(parent,name,centre,r,side,spare=False):
    """Loaded bias ply tyre, two rain grooves, pressed steel wheel and hub."""
    wheel=Part(parent,name)
    w=.079*(r/.22)**.55
    c=V(centre)
    c.z=r-.011
    out=side*X
    profile=((-1.,.70),(-.96,.81),(-.82,.928),(-.69,.979),(-.53,1),
             (-.29,1),(-.26,.975),(-.18,.975),(-.155,1),
             (.155,1),(.18,.975),(.26,.975),(.29,1),(.53,1),(.67,.985),
             (.83,.939),(.98,.821),(1.022,.728),(1.,.63),(.89,.557),
             (-.90,.557))
    if name=='RoadWheel':
        # Light concrete dust on the contact bands, darker grooves. A bead
        # and a fine moulding rib catch sky on the unloaded part of the wall.
        profile=profile[:16]+((.92,.889),(.986,.816),(.998,.795),
                   (1.031,.79),(1.035,.766),(1.01,.758),(1.025,.726),
                   (1.002,.665),(1.027,.655),(1.035,.611),(1.,.598))+profile[19:]
        rub='new' if spare else 'sidewall'
        labels=[rub]*len(profile)
        for j in (3,4,8,12,13):
            labels[j]='new' if spare and j in (3,13) else 'road'
        for j in (5,6,7,9,10,11,20,25):
            labels[j]='rubber'
        if spare:
            # The sidewall shows the older black compound either side
            # of the grey retread and where it seats in the new rim.
            for j in (15,16,17,23,24):
                labels[j]='sidewall'
        wheel.turn(labels,c,out,[(w*d,r*h) for d,h in profile],44,loop=True)
    else:
        wheel.turn('rubber',c,out,[(w*d,r*h) for d,h in profile],36,loop=True)
    for p in wheel.verts:
        if p.z<.055:
            p.x+=(.004 if p.x>c.x else -.004)*min(1.,(.055-p.z)/.048)**2
        p.z=max(-.0016,p.z)
    # The recessed dish and axle dust cap remain visible through the tyre.
    wheel.turn('stone' if spare else 'cream',c,out,[(w*d,r*h) for d,h in (
        (-.94,.571),(.86,.574),(.96,.596),(1.025,.571),(1,.529),(.56,.457),
        (.532,.396),(.62,.362),(.699,.34),(.739,.268))],30)
    wheel.turn('alloy' if not spare else 'silver',c,out,[(w*d,r*h) for d,h in (
        (.46,.252),(1.,.252),(1.02,.212),(1.21,.196),(1.295,.135))],20)
    wheel.turn('steel',c,out,[(w*1.28,.109*r),(w*1.32,.089*r)],10)
    if spare:
        # New rim still has a bright edge where the tyre levers ran.
        wheel.turn(['silver','grip','stone','zinc'],c,out,[(.949*w,.553*r),(1.024*w,.593*r),
                                    (1.06*w,.557*r),(1.043*w,.502*r)],30,loop=True)
    elif name=='RoadWheel':
        wheel.turn('chalk',c,out,[(.943*w,.558*r),(1.021*w,.594*r),
                   (1.063*w,.57*r),(1.056*w,.514*r),(.995*w,.513*r)],32,loop=True)
        wheel.turn('silver',c,out,[(1.283*w,.15*r),(1.316*w,.14*r),
                   (1.337*w,.121*r),(1.308*w,.10*r)],18,loop=True)
    rng=random.Random(SEED+round(c.y*200)*side)
    phase=rng.uniform(0,tau)
    for i in range(5):
        a=phase+i*tau/5
        pos=c+r*.323*(cos(a)*Y+sin(a)*Z)
        wheel.bolt(pos+.685*w*out,out,.013,'steel' if i else 'rust','zinc')
        a+=pi/5
        pos=c+r*.434*(cos(a)*Y+sin(a)*Z)
        wheel.rod('well',pos+.53*w*out,pos+.585*w*out,.013,12)
    wheel.finish()


# Folded stair carriage

def chassis(root):
    """Nested box frame with cross bearers and a longitudinal tension rod."""
    p=Part(root,'SlidingChassis')
    plates=Part(root,'ChassisIronwork')
    for s in SIDES:
        x=.666*s
        p.box('grey',(x,.948,.314),(.125,3.66,.16))
        p.box('cream',(x,.937,.375),(.148,3.64,.037))
        p.box('zinc',(x,-1.42,.308),(.098,1.58,.122))
        p.box('cream',(x,-.835,.312),(.158,.161,.185))
        p.box('steel',(x,-.921,.312),(.137,.029,.148))
        p.box('zinc',(x+.054*s,.892,.284),(.037,3.542,.036))
        plates.bolt((x+s*.079,-.852,.317),s*X,.024,'rust')
        for y in (-1.817,-1.65,-1.483,-1.316,-1.149):
            plates.rod('well',(x+.048*s,y,.31),(x+.051*s,y,.31),.015)
        for y in (-.523,1.214,2.685):
            plates.bolt((x+.062*s,y,.32),s*X,.018,'alloy')
    for y,w in ((-2.09,1.87),(-.58,1.422),(1.25,1.404),(2.69,1.86)):
        p.box('grey',(0,y,.311),(w,.116,.133))
    plates.rod('zinc',(0,-2.1,.243),(0,2.64,.246),.019)
    plates.turn('steel',(0,1.,.245),Y,[(-.62,.038),(.32,.038),(.341,.026)],14)
    p.finish(.004)
    plates.finish()
    axles(root)
    handbrake(root)
    braces(root)
    lift(root)

def axles(root):
    iron=Part(root,'AxleHangers')
    p=Part(root,'Axles')
    for i,(y,r) in enumerate(AXLES):
        h=r-.011
        p.rod('steel',(-.858,y,h),(.858,y,h),.053,16)
        p.rod('zinc',(-.603,y,h),(.603,y,h),.065,16)
        for s in SIDES:
            x=.853*s
            hub(root,'RoadWheel',(x,y,h),r,s,(s,2*i-1)==NEW_TYRE)
            iron.plate('grey',(.668*s,y,h),Y,Z,
                       [(-.161,.094),(-.062,-.067),(.062,-.067),(.161,.094)],.135)
            for d in SIDES:
                iron.box('steel',(.666*s,y+d*.083,h+.072),(.149,.034,.127))
                p.bolt((s*.739,y+d*.083,h+.079),s*X,.017,'alloy')
            if i==1:
                mudguard(root,V((x,y,h)),s)
                for d in SIDES:
                    iron.beam('zinc',(s*.703,y+d*.231,.314),(s*.772,y+d*.234,.459),.069,.044)
    iron.finish(.004,1)
    p.finish()

def mudguard(root,centre,s):
    """Pressed crown and turned-under flange. The outer edge on the pump
    side has caught something, folding the leading ear towards the tyre."""
    part=Part(root,'PressedWing')
    section=((-117,281),(-106,281),(-103,302),(-88,313),(-50,317),
             (57,317),(92,313),(103,311),(104,285),(99,281),
             (96,276),(103,272),(113,274),(118,281),(118,309),
             (115,318),(105,325),(78,329),(67,327),(56,332),
             (47,334),(-48,334),(-57,332),(-66,327),(-87,327),
             (-104,324),(-116,316))
    def surface(a,x,r):
        # Section offsets are in mm. Seat the fasteners in the same dent.
        strike=math.exp(-((a-2.48)/.23)**2) if s<0 else 0.
        radial=Y*cos(a)+Z*sin(a)
        dent=strike*max(0.,x/118)**2
        return centre+X*s*(x*.001-.025*dent)+radial*(r*.001-.012*dent)
    pts=[]
    n=len(section)
    for i in range(ARCH_DIVS+1):
        a=radians(14+154*i/ARCH_DIVS)
        pts.extend(surface(a,x,r) for x,r in (section if s>0 else section[::-1]))
    def edges(start,end):
        return [(j if s>0 else n-2-j) for j in range(start,end)]
    part.rings('cream',pts,n,True,trim=(('zinc',edges(0,10)),('alloy',edges(10,13)),
                                        ('chalk',edges(15,18))))
    for deg in WING_FIXINGS:
        part.bolt(surface(radians(deg),118,296),s*X,.013,'zinc' if deg<80 else 'rust','steel')
    part.finish()

def handbrake(root):
    """A single handle left up on its quadrant with the steps parked.
    The crank below the pin pulls the rod to the rear axle."""
    s=BRAKE_SIDE
    axis=X*s
    mount=Part(root,'BrakeQuadrant')
    handle=Part(root,'ParkingBrake')
    c=V((s*.778,1.694,.386))
    mount.plate('cream',c-.037*axis,Y,Z,
                [(-.174,-.107),(.157,-.107),(.139,.038),(.093,.096),
                 (.028,.121),(-.059,.104),(-.156,.055)],.041)
    mount.plate('steel',c-.009*axis,Y,Z,
                [(-.143,.036),(-.099,.085),(-.043,.119),(.024,.13),(.024,.089),
                 (-.043,.08),(-.101,.02)],.017)
    for d in (-1,1):
        handle.bolt(c-.014*axis+.107*d*Y-.055*Z,axis,.019,'zinc')
    handle.rod('steel',c-.075*axis,c+.069*axis,.047,16)
    handle.bolt(c+.069*axis,axis,.026,'alloy','zinc')
    # Pull handle towards the front of the chassis to set the brake.
    v=(.058*axis-.487*Y+.88*Z).normalized()
    a=c+.032*axis
    b=a+.385*v
    mount.beam('cream',a-v*.158,b,.033,.051)
    handle.turn('steel',b,v,[(-.085,.029),(.008,.029),(.014,.022)],12)
    handle.turn('rubber',b,v,[(0,.034),(.011,.038),(.038,.032),(.145,.033),
                (.163,.039),(.181,.038),(.187,.024)],16)
    handle.rod('alloy',b+.18*v,b+.211*v,.018)
    lower=a-.132*v
    handle.bolt(lower+.016*axis,axis,.02,'zinc')
    # Keep the rod on the inboard side of the wheel and link it to the
    # drum below the housing, clearing the hanger and the loaded tyre.
    y,r=AXLES[1]
    crank=V((s*.739,y-.052,r-.116))
    pivot=V((s*.739,y,r-.011))
    handle.turn('zinc',pivot,axis,[(-.02,.096),(.013,.096),(.018,.085)],20)
    mount.beam('steel',pivot,crank,.032,.03)
    lug=V((crank.x,lower.y,lower.z))
    handle.rod('zinc',lower,lug,.026)
    handle.rod('steel',lug,crank,.014)
    handle.bolt(crank+.014*axis,axis,.017,'alloy')
    mount.finish(.004,1)
    handle.finish()

def braces(root):
    """Lock the two knuckles just shy of dead centre in the tow position."""
    p=Part(root,'KneeBraces')
    pins=Part(root,'ClevisPins')
    for s in SIDES:
        x=.79*s
        foot,head=V((x,2.66,.34)),V((x,2.343,2.033))
        p.beam('cream',foot,foot.lerp(head,.48),.126,.116)
        p.beam('grey',foot.lerp(head,.44),head,.099,.090)
        p.beam('zinc',foot.lerp(head,.44),foot.lerp(head,.48),.151,.14)
        for v in (.025,.457,.598,.667,.736,.805,.951):
            c=foot.lerp(head,v)
            if v in (.025,.457,.951):
                stand=.076 if v==.457 else .063 if v==.025 else .05
                pins.bolt(c+stand*X*s,s*X,.023,'alloy','steel')
            else:
                pins.rod('well',c+.048*s*X,c+.051*s*X,.014,10)
        p.plate('grey',(x,2.31,2.021),Y,Z,
                [(-.199,.097),(.229,.097),(.101,-.105),(-.036,-.105)],.155)
        # Folding diagonal, double cheek at centre taking a lock pin.
        a=V((.701*s,.04,.325))
        b=V((.829*s,1.058,1.053))
        d=V((.828*s,1.929,2.041))
        p.beam('grey',a,b,.082,.091)
        p.beam('cream',b,d,.074,.087)
        p.plate('grey',a,Y,Z,[(-.171,-.086),(.12,-.086),(.056,.139),(-.048,.139)],.121)
        p.plate('grey',d,Y,Z,[(-.1,.076),(.156,.076),(.027,-.122),(-.068,-.106)],.133)
        for sign in SIDES:
            p.plate('rust' if sign<0 and s<0 else 'grey',b+X*(.052*sign),Y,Z,
                    [(-.158,-.066),(-.109,-.123),(.033,-.071),(.139,.081),(.057,.153),(-.085,.042)],.023)
        for point in (a,b,d):
            pins.rod('steel',point-.078*X,point+.078*X,.046,14)
            pins.bolt(point+s*X*.077,s*X,.027,'alloy','zinc')
        pins.turn('zinc',b+s*X*.027,s*X,[(0,.058),(.044,.058),(.053,.050)],16)
    p.finish(.005)
    pins.finish()
    safety_wire(root)


def safety_wire(root):
    """Retain the two locking pins on a single length of wire rope.
    The thimbles lie outboard of the sliding leg and the hinge. """
    p=Part(root,'HingeEyes')
    a=V((-.79,2.66,.34)).lerp(V((-.79,2.343,2.033)),.457)
    b=V((-.829,1.058,1.053))
    ends=[]
    across=[]
    for index,c in enumerate((a,b)):
        # Roll pins and bow eyes. Each wire end returns to a swage.
        t=.114 if not index else .117
        p.turn('steel',c,-X,[(.093,.018),(t,.021),(t+.018,.015)],12)
        q=c-t*X
        u=(Y+(.22 if index else -.38)*X).normalized()
        path=[q-.044*Z+.051*(Z*cos(k*pi/11)+u*sin(k*pi/11)) for k in range(23)]
        p.tube('alloy',path,.009,8)
        ends.append(path[11])
        across.append(u.cross(Z))
    p.finish()
    p=Part(root,'HingeLanyard')
    a,b=ends
    def arc(t):
        return a.lerp(b,t)-4*t*(1-t)*.238*Z+.007*sin(2*tau*t)*Z
    p.tube('cable',[arc(i/34) for i in range(1,34)],.010,9)
    for d in (0,1):
        end=arc(d)
        a1,a2=(arc(d+t*(1-2*d)) for t in (.028,.08))
        v=across[d]
        eye=[end+.021*(v*cos(j*pi/9)+Z*sin(j*pi/9)) for j in range(10)]
        p.tube('cable',[a1+.007*v,end+.021*v-.018*Z]+eye+
               [end-.021*v-.018*Z,a1-.007*v],.0075,8)
        p.rod('zinc' if d else 'repair',a1,a2,.019,12)
        p.rod('steel',a2,a2+(a2-a1)*.245,.021,12)
    # Rotation about the two eye centres preserves the sag length and
    # keeps both loops seated. The heavier wire follows the cotton pull late.
    p.verts=[v-a for v in p.verts]
    line=p.finish()
    line.location=a
    line.rotation_mode='AXIS_ANGLE'
    line.rotation_axis_angle=(0.,*(b-a).normalized())
    for f in range(-4,223,3):
        pressure=(3.2+1.78*sin(.287*f+2.21)+.72*sin(.144*f)+.48*sin(.413*f+.49)
                  +2.83*math.exp(-((f-63.)/7.94)**2)
                  +1.98*math.exp(-((f-106.)/10.4)**2))
        line.rotation_axis_angle[0]=radians(pressure)
        line.keyframe_insert(data_path='rotation_axis_angle',index=0,frame=f)
    line.animation_data.action.name='RAMP_WireSwing'


def lift(root):
    """Pair of short hydraulic rams and the frame-mounted manual pump."""
    body=Part(root,'PumpReservoir')
    p=Part(root,'LiftRams')
    for s in SIDES:
        a=V((s*.732,-.531,.348))
        b=V((s*.821,-1.015,flight_h(-1.015)-.144))
        body.plate('zinc',b+.045*s*X,Y,Z,[(-.109,.039),(-.039,-.064),(.054,-.061),(.112,.105)],.058)
        axis=(b-a).normalized()
        p.rod('cream',a,a.lerp(b,.704),.069,18)
        p.rod('chrome',a.lerp(b,.69),b,.033,16)
        p.rod('steel',a.lerp(b,.64),a.lerp(b,.718),.075,16)
        for pt in (a,b):
            p.rod('steel',pt-X*.092,pt+X*.092,.063,18)
            p.bolt(pt+X*s*.091,s*X,.028,'zinc','grey')
        c=a+.183*axis
        # Hose swaged to a steel elbow. Let the lower bight turn smoothly
        # out of both ferrules so the bend can't look like a broken end.
        ferrule=c+.089*s*X
        p.rod('zinc',c+.054*s*X,c+.096*s*X,.031,6)
        p.rod('alloy',ferrule,ferrule+.029*s*X,.024)
        hose=fair([ferrule,c+X*s*.124,c+X*s*.136+Y*.035-Z*.042,
                   c+X*s*.113+Y*.09-Z*.119,(.849*s,-.327,.222),
                   (.806*s,-.131,.165),(.664*s,.036,.163),
                   (.56*s,.087,.221),(.56*s,.087,.335)])
        p.tube('rubber',hose,.015,10)
        p.tube('zinc',hose[8:12],.021,10)
        p.rod('zinc',hose[-1]-.073*Z,hose[-1],.025,6)
    body.box('grey',(-.43,-.18,.46),(.34,.554,.183))
    body.box('zinc',(-.429,-.207,.36),(.35,.536,.031))
    p.rod('steel',(-.6,.087,.335),(.6,.087,.335),.027)
    p.rod('zinc',(-.41,.087,.335),(-.41,.063,.421),.026)
    for sign in SIDES:
        p.rod('zinc',(.537*sign,.087,.335),(.589*sign,.087,.335),.032,6)
    p.rod('steel',(-.43,-.18,.536),(-.43,-.18,.59),.041)
    p.rod('rust',(-.635,-.365,.49),(-.494,-.365,.49),.048)
    p.rod('zinc',(-.629,-.365,.49),(-.727,.154,.589),.019)
    p.rod('rubber',(-.709,.064,.572),(-.751,.28,.615),.027)
    p.finish()
    body.finish(.023,3)

def jacks(root):
    """Feet wound clear. The locking handles do not quite line up."""
    j=Part(root,'Levellers')
    blocks=Part(root,'JackLugs')
    for s in SIDES:
        x=.918*s
        for i,y in enumerate((-2.055,2.696)):
            lowered=.046 if not i else 0.
            z=.076+.015*s+.012*i
            c=V((x,y,z))
            j.turn('zinc',c,Z,[(-.028,.082),(-.021,.09),(-.005,.089),(.017,.036)],16)
            j.rod('steel',c,(x,y,.405-lowered),.024,14)
            j.rod('cream',(x,y,.179),(x,y,.389-lowered),.049,12)
            j.rod('grey',(x,y,.171),(x,y,.216),.056)
            j.rod('steel',(x,y,.385-lowered),(x,y,.414-lowered),.044,10)
            a=(.435+i*1.17)*s
            d=V((cos(a),sin(a),0))
            if not i:
                j.rod('alloy',V((x,y,.407-lowered))-d*.079,V((x,y,.407-lowered))+d*.082,.011)
            blocks.box('grey',(x,y,.304-lowered*.47),(.107,.152,.089))
            j.bolt((x+.053*s,y,.312),X*s,.019)
            if i:
                # Two winding cranks. One handle is down behind its jack.
                a=V((x,y,.411))
                b=a+d*s*(.162 if s<0 else .128)-s*X*.021
                stem=Z if s<0 else -Z
                j.rod('zinc',a,b,.017,12)
                j.rod('steel',b-.01*stem,b+.138*stem,.014,12)
                j.turn('liner' if s<0 else 'rust',b,stem,
                       [(.024,.018),(.03,.025),(.115,.025),(.121,.019)],12)
                for num in range(4):
                    base_z=z+.04+num*.023
                    j.turn('zinc',(x,y,base_z),Z,[(0,.024),(.007,.029),(.011,.024)],12)
    j.finish()
    blocks.finish(.007)

def parked_wedges(root):
    """A mismatched pair of hard rubber scotches round the big wheel.
    A short rope joining the wedges sits in the dust next to the sidewall."""
    p=Part(root,'Scotches')
    trim=Part(root,'ScotchEdges')
    rope=Part(root,'ScotchRope')
    rng=random.Random(SEED+205)
    y=AXLES[1][0]
    anchors=[]
    # Roll the working faces back from the sidewall. Keep the trailing
    # edge of the inboard wedge clear of the raised jack.
    profile=[(.102,-.0015),(.102,.010),(.143,.031),(.178,.059),(.202,.086),(.223,.115),
             (.244,.129),(.314,.126),(.343,.109),(.359,.021),(.352,-.0015)]
    for d,angle,shift in ((-1,.114,-.014),(1,-.038,.005)):
        along=Y*cos(angle)*d+X*sin(angle)
        out=-X*cos(angle)+Y*(sin(angle)*d)
        c=V((-.853+shift,y,0))
        face=c+out*.099
        p.plate('liner' if d<0 else 'sidewall',c,along,Z,profile,.198)
        # Faded painted band across the crown and down the outer side.
        stripe=[(.187,.004),(.236,.121),(.299,.119),(.245,.003)]
        if d<0:
            stripe[1]=(.239,.121)
            stripe[3]=(.263,.004)
        trim.plate('ochre',face,along,Z,stripe,.0017)
        trim.plate('ochre',c,along,Z,[(.24,.126),(.24,.13),(.301,.128),(.301,.125)],.196)
        if d<0:
            trim.plate('ochre',c,along,Z,[(.340,.099),(.345,.100),(.359,.025),(.355,.025)],.193)
        for j in range(4):
            q=face+out*.00081+along*rng.uniform(.229,.258)+Z*rng.uniform(.037,.091)
            scuff(trim,'sidewall',rng,q,along,Z,rng.uniform(.014,.044),.017)
        hole=face+.307*along+.06*Z
        trim.rod('rubber',hole-.004*out,hole+.005*out,.03,12)
        rope.rod('cord',hole,hole+.017*out,.017,11)
        anchors.append(hole+.014*out)
    a,b=anchors
    strand=fair([a,a+V((-.017,.027,-.004)),(-.990,2.025,.012),
                 (-.961,2.104,.009),(-.965,2.263,.01),(-.988,2.413,.014),
                 b+V((-.019,-.028,.005)),b])
    for pt in strand:
        pt.z=max(pt.z,.0098)
    rope.tube('cord',strand,.011,9)
    rope.rod('binding',strand[3],strand[6],.018,10)
    p.finish(.004,2)
    trim.finish()
    rope.finish()


def towbar(root):
    """Double-shear hinges below the first tread. The fork is folded up
    towards the flight on its locking pins with the ring facing forward."""
    b=Part(root,'Drawbar')
    pin=Part(root,'TowPin')
    c=V((0,LOW-.246,.124))
    d=(Z+FORK_RAKE*Y).normalized()
    out=X.cross(d)
    turn=Matrix((X,d,out)).transposed()
    knee=V((0,LOW+.165,.175))
    wear=Part(root,'ForkWear')
    rng=random.Random(SEED+9)
    # Rails and crossmember beneath the low tread support the fork. The
    # dropped hinge keeps the entire arc of its knuckles clear of the lip.
    b.box('grey',c+.15*Y,(1.795,.081,.074))
    for s in SIDES:
        axis=s*X
        shoulder=.5*FORK_SPAN*axis
        p=c+shoulder
        foot=V((0,-2.089,.272))+shoulder
        b.beam('grey',foot,knee+shoulder,.087,.079)
        b.beam('grey',knee+shoulder,p+.14*Y,.087,.079)
        for t in SIDES:
            b.plate('primer' if t<0 else 'cream',p+.054*t*X,Y,Z,
                    [(-.064,-.036),(-.037,-.059),(.162,-.046),(.18,.042),
                     (.019,.063),(-.041,.056),(-.064,.033)],.024)
        pin.rod('steel',p-.091*axis,p+.091*axis,.035,16)
        pin.bolt(p+.083*axis,axis,.026,'zinc','alloy')
        pin.bolt(p+.067*axis+.022*Y+.043*Z,axis,.014,'rust')
        end=c+.054*axis+.519*d
        along=(end-p).normalized()
        flange=(axis-axis.dot(along)*along).normalized()
        b.beam('grey',p,end,.052,.074,out)
        b.beam('chalk' if s<0 else 'cream',p+.029*flange,end+.029*flange,.066,.021,out)
        b.beam('zinc',p-.032*flange,end-.032*flange,.061,.016,out)
        for offset in (.156,.19,.465):
            spot=p+offset*along+.026*out
            scuff(wear,'steel',rng,spot,along,flange,.094,.017)
        scuff(wear,'rust',rng,p+.112*along+.033*out+.032*flange,along,flange,.091,.017)
    top=c+.504*d
    b.plate('red',top+.028*out,X,d,
            [(-.189,-.104),(.181,-.104),(.076,.061),(-.069,.061)],.019)
    b.box('red',top+.034*d,(.137,.17,.067),turn)
    pin.turn('alloy',c+.697*d,out,[(-.023,.055),(-.027,.073),(-.018,.091),
             (0,.099),(.02,.095),(.026,.072),(.018,.049),(0,.043)],32,loop=True)
    pin.turn('zinc',top+.079*d,d,[(-.026,.049),(.005,.056),(.041,.056),(.044,.032)],16)
    for s in SIDES:
        pin.bolt(top+.038*out+.105*s*X-.055*d,out,.017,'alloy')
    scuff(wear,'zinc',rng,top+.0375*out-.074*d+.016*X,X,d,.092,.019)
    scuff(wear,'rust',rng,top+.0375*out-.028*d-.095*X,X,d,.074,.026)
    b.finish(.005)
    pin.finish()
    wear.finish()


# Flight and landing

def flight_h(y):
    return base.LANDING_H+min(y-TOP,0)*RISE/GOING

def stringers(root):
    """Two nested channels on each cheek, with a much thinner return flange."""
    metal=Part(root,'FoldedStringers')
    pins=Part(root,'StairPivots')
    edging=Part(root,'ChannelReturns')
    slope=RISE/GOING
    along=(Y+Z*slope).normalized()
    normal=X.cross(along)
    start=V((0,LOW-.168,flight_h(LOW)-.168*slope-.028))
    length=(TOP-.012-start.y)/along.y
    for s in SIDES:
        low=start+X*(.908*s)
        high=low+along*length
        metal.beam('cream',low,high,.074,.20)
        for h in (-.095,.095):
            metal.beam('grey' if h<0 else 'cream',low+h*normal,high+h*normal,.101,.023)
        # The wing of the lower shoe overlaps the sliding upper length.
        seam=low+.605*(high-low)
        metal.beam('cream',low+.04*along+s*.039*X,seam+s*.039*X,.021,.169)
        metal.beam('zinc',low+.026*along+s*.048*X-.054*normal,seam+s*.048*X-.054*normal,.019,.024)
        for c,w in ((low+.049*along,.085),(seam,.123)):
            metal.box('grey',c,(.122,w,.233),Matrix((X,along,normal)).transposed())
            pins.bolt(c+s*.061*X,s*X,.023,'steel')
        # Riveted fishplate spanning two old pan holes at the kink. The outer
        # wall of the lower channel is flush here, between its folded returns.
        if s<0:
            cheek=low+s*X*.0495
            repair=cheek+along*((LOW+2.5*GOING-low.y)/along.y)
            metal.plate('repair',repair+.005*s*X,along,normal,
                        [(-.246,-.037),(-.218,-.052),(.232,-.052),(.256,-.016),
                         (.246,.056),(.195,.073),(-.206,.067),(-.268,.041)],.012)
        # The nested sections have separate rolled returns. A bright radius
        # over a narrow undercut keeps the bend visible in raking light.
        for a,b in ((low+.094*along,seam-.064*along),(seam+.064*along,high-.071*along)):
            mid=(a+b)*.5
            edge=[(-.045,.092),(-.061,.093),(-.063,.106),(-.060,.113),
                  (-.053,.117),(.050,.117),(.058,.113),(.062,.107),
                  (.062,.096),(.056,.086),(.046,.086),(.046,.103),(-.045,.103)]
            edging.plate('chalk' if s<0 else 'tube',mid,s*X,normal,edge,(b-a).length)
            offset=s*.055*X+normal*.086
            pins.rod('zinc',a+offset,b+offset,.009,10)
        # Worn shoes cap the two noses just above the apron. The pump-side
        # one has already gone through to the backing at the outside corner.
        shoe=low-.017*along
        metal.plate('zinc',shoe,X*s,normal,
                    [(-.061,-.108),(.064,-.114),(.068,.091),(.054,.115),
                     (-.049,.115),(-.064,.095)],.035)
        metal.plate('sidewall',shoe-.023*along,X*s,normal,
                    [(-.054,-.097),(.024,-.092 if s>0 else -.065),
                     (.056,-.089 if s>0 else -.032),(.056,.079),
                     (.039,.092),(-.038,.092),(-.054,.077)],.028)
        pins.bolt(shoe-.037*along+.044*normal,-along,.016,'zinc')
        # A fork over the top pivot, and a short lock lever on the slide.
        head=high+s*.049*X
        metal.plate('grey',head,along,normal,
                    [(-.202,-.068),(-.071,-.108),(.103,-.091),(.076,.079),
                     (-.054,.094),(-.202,.023)],.026)
        pins.bolt(head+s*.013*X,s*X,.034,'alloy','steel')
        pins.bolt(head+s*.013*X-.15*along,s*X,.018,'zinc')
        axis=seam+.061*s*X
        latch=axis-.202*along-.041*normal
        metal.beam('zinc',axis+.007*s*X,latch+.007*s*X,.018,.043)
        pins.turn('zinc',latch,s*X,[(-.021,.035),(.011,.035),(.022,.028)],12)
        pins.bolt(latch+s*.021*X,s*X,.016,'rust','')
        for i in range(TREADS):
            pos=low+along*((LOW+GOING*i-low.y)/along.y)+X*s*(.05 if i<8 else .037)
            if s<0 and i in (2,3):
                pos+=s*.011*X
            # Dissimilar heads from pan replacements. Same holes in the rail.
            pins.bolt(pos,X*s,.019 if i in DIPS else .016,
                      'rust' if i in DIPS else 'zinc' if i in (1,6,10) else 'alloy',
                      'oxide' if i in DIPS else 'cream' if i in (4,5,10) else 'zinc')
    metal.finish(.004)
    pins.finish()
    edging.finish(.002,1)

def scuff(mark,mat,rng,centre,u,v,length,height):
    """Tiny broken edge on a painted flat, bisected by the original skin."""
    a=[]
    for i in range(24):
        t=i*tau/24
        j=rng.uniform(.61,1.09)
        a.append((cos(t)*length*j*.5,sin(t)*height*j*.5))
    mark.plate(mat,centre,u,v,a,.0012)

def stain(p,c,u,down,length,width,rng,oil=False):
    """Two ragged tongues drain from an exposed weld. c sits on the skin.
    Narrow the stain away from the joint and break it at the trailing edge."""
    def tail(x,w,l,offset,mat):
        rows=[]
        for j in range(8):
            t=j/7
            half=w*(1-t*.95)**1.21*rng.uniform(.22,.69)
            mid=x+w*(.13*sin(t*9)+rng.uniform(-.13,.13))
            rows.append(((mid-half,t*l),(mid+half,t*l)))
        p.plate(mat,c,u,down,[a for a,b in rows]+[b for a,b in reversed(rows)],.0009+2*offset)
    tail(0,width,length,0.,'blush')
    tail(-width*.184,width*(.275 if oil else .54),length*rng.uniform(.47,.96),.00034,'oil' if oil else 'oxide')
    tail(width*.25,width*.31,length*rng.uniform(.24,.64),.00049,'oxide' if oil else 'primer')


def service_wear(root):
    """Concentrate knocks at the bottom, the slide and one latch on the deck."""
    p=Part(root,'PaintLoss')
    rng=random.Random(SEED+3)
    rail=(Y+Z*(RISE/GOING)).normalized()
    normal=X.cross(rail)
    start=V((0,LOW-.168,flight_h(LOW)-.168*(RISE/GOING)-.028))
    # Steel along the leading edge of the nested channel and two boot scuffs.
    for s in SIDES:
        for distance,length,h in ((.277,.246,.073),(.413,.097,.055),
                                  (1.07,.148,.071),(2.866,.225,.065)):
            distance+=rng.uniform(-.045,.047)
            c=start+rail*distance+X*s*.9575+normal*h
            scuff(p,'zinc',rng,c,rail,normal,length,.016)
            scuff(p,'steel',rng,c-.019*normal,rail,normal,length*.53,.009)
        c=start+.111*rail+X*s*.9575
        scuff(p,'rust',rng,c,rail,normal,.046,.081)
        for i in ((2,6,9) if s<0 else (1,5,10)):
            off=.9575 if i<8 else .945
            c=start+X*off*s+rail*((LOW+GOING*i-start.y)/rail.y)
            scuff(p,'rust',rng,c,rail,normal,.064,.053)
            scuff(p,'zinc',rng,c-.024*Z,Z,Y,.079,.019)
        # The pressed panel has been scraped and water has crept under a washer.
        c=V((s*.953,2.304,base.LANDING_H-.115))
        scuff(p,'zinc',rng,c,Y,Z,.236,.024)
        c=V((s*.953,2.903,base.LANDING_H-.081))
        scuff(p,'rust',rng,c,Y,Z,.124,.094)
        # Scuffed turning edges around the lower posts and where the
        # telescoping sections rub. These flats are visible from the apron.
        marks=((.28,.302),(.76,.126),(1.62,.197),(2.96,.24),(4.8,.12)) if s<0 else (
               (.19,.16),(.86,.31),(1.52,.208),(1.93,.138),(3.48,.278),(4.47,.225))
        for place,length in marks:
            c=start+rail*place+X*s*.906+normal*.117
            scuff(p,'lap',rng,c,rail,X,length,.079)
            scuff(p,'steel',rng,c+.017*X-.037*rail+normal*.00042,rail,X,length*.77,.032)
            scuff(p,'zinc',rng,c-.027*X+rail*length*.57,rail,X,.087,.021)
        # Boots on the lower folded edge, then zinc brushed across the
        # repair. A few long scratches pick up light inside the rubs.
        heel=random.Random(SEED+318+s)
        rubs=((.29,.34),(1.12,.5),(2.44,.29),(4.57,.23)) if s<0 else (
              (.5,.53),(1.26,.21),(1.81,.32),(3.23,.27),(3.64,.46))
        for n,(place,size) in enumerate(rubs):
            c=start+rail*place+X*s*.905+normal*.117
            shade='repair' if s<0 and n==1 else 'lap' if n%2 else 'zinc'
            scuff(p,shade,heel,c+.0008*normal,rail,X,size,.086)
            scuff(p,'steel',heel,c+.0016*normal-s*.025*X,rail,X,size*.81,.026)
            scuff(p,'grip',heel,c+.00225*normal-.037*rail-.028*s*X,rail,X,size*.57,.013)
        # The inboard cheek catches toes as they turn off the landing.
        # Keep the marks on the web, clear of the open gaps between pans.
        if s>0:
            for index in (1,4,5,8,11):
                c=start+X*.871+rail*((LOW+GOING*index-start.y)/rail.y)
                scuff(p,'blush',heel,c,rail,normal,.277,.136)
                scuff(p,'oil',heel,c-.0008*X-.045*rail,rail,normal,.197,.107)
                scuff(p,'lap',heel,c-.0015*X-.047*rail,rail,normal,.125,.043)
        # Runoff from the sockets and pivots follows the lower lip of each
        # stringer. The upper pressed section has less sun and less wear.
        for i in ((1,3,7,11) if s<0 else (0,5,9)):
            center=start+rail*((LOW+GOING*i-start.y)/rail.y)
            if s<0:
                c=center+s*X*(.9575 if i<8 else .945)+normal*.059
                stain(p,c,-rail,-normal,.136,.115 if i==3 else .085,rng)
            else:
                c=center+X*.871+normal*.055
                stain(p,c,rail,-normal,.134,.102,rng)
        # Rocker collar and heel of the knee bracing. The left outrigger
        # sees the pump operator, the far side retains most of its enamel.
        foot=V((s*.79,2.66,.34))
        head=V((s*.79,2.343,2.033))
        axis=(head-foot).normalized()
        v=axis.cross(X)
        c=foot.lerp(head,.44)-.058*v
        stain(p,c,-X,-axis,.191 if s<0 else .121,.092,rng,oil=s<0)
        if s<0:
            stain(p,foot.lerp(head,.44)-.063*X,v,-axis,.171,.094,rng)
            scuff(p,'repair',rng,foot.lerp(head,.235)-.058*v,X,axis,.115,.139)
            # A second run from the corner and two small skips at the tail.
            wash=random.Random(SEED+80)
            scuff(p,'rust',wash,c+.041*X-.098*axis,axis,X,.192,.021)
            scuff(p,'blush',wash,c+.038*X-.222*axis,axis,X,.067,.034)
            scuff(p,'blush',wash,c-.02*X-.207*axis,axis,X,.043,.022)
            scuff(p,'oxide',rng,foot.lerp(head,.097)-.058*v,axis,X,.117,.059)
            scuff(p,'steel',rng,foot.lerp(head,.291)-.063*X,axis,v,.2,.046)
        c=V((s*.953,2.795 if s<0 else 2.15,base.LANDING_H-.006))
        stain(p,c,-s*Y,-Z,.123,.127,rng)
    p.finish()


def punch_pan(p,map_xyz,mat):
    """Continuous pressed sheet. Outer cell edges share vertices. Each oblong
    perforation goes through to the underside, even on the two bent corners."""
    nx,ny=PUNCH
    verts=[]
    lookup={}
    deck=[]
    back=[]
    wall=[]
    def ix(x,y,z):
        key=(round(x,6),round(y,6),z)
        if key not in lookup:
            lookup[key]=len(verts)
            verts.append(map_xyz(x,y,z))
        return lookup[key]
    u,v=STEP_W/nx,STEP_D/ny
    edge=((-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0))
    opening=((-.51,-.30),(0,-.30),(.51,-.30),(.692,0),(.51,.30),(0,.30),(-.51,.30),(-.692,0))
    for a in range(nx):
        for b in range(ny):
            x,y=-STEP_W+(a*2+1)*u,-STEP_D+(b*2+1)*v
            top,inside,bottom,exit_hole=([ix(x+dx*u,y+dy*v,z) for dx,dy in shape]
                                       for z in (0,-.0065) for shape in (edge,opening))
            for j in range(8):
                k=(j+1)%8
                deck.append((top[j],top[k],inside[k],inside[j]))
                back.append((bottom[j],exit_hole[j],exit_hole[k],bottom[k]))
                wall.append((inside[j],inside[k],exit_hole[k],exit_hole[j]))
                if (j in (0,1) and not b or j in (2,3) and a==nx-1 or
                    j in (4,5) and b==ny-1 or j in (6,7) and not a):
                    wall.append((top[k],top[j],bottom[j],bottom[k]))
    # Each set of faces refers to the same batch of points.
    start=len(p.verts)
    p.add(mat,verts,deck)
    for material,faces in (('zinc',back),('steel',wall)):
        p.add(material,(),faces,start=start)

def tread_lips(p,point,mat,i):
    """Boot contact rolls over the rim. A pressed bead and the inturned
    hem below it keep the long free edge of the pan from flapping."""
    front=[(.149,-.0065),(.149,0),(.157,-.001),(.165,-.004),(.171,-.010),
           (.174,-.017),(.174,-.021),(.166,-.028),(.166,-.051),
           (.164,-.059),(.158,-.063),(.130,-.063),(.130,-.057),
           (.156,-.057),(.160,-.052),(.160,-.026),(.167,-.018),
           (.165,-.012),(.159,-.008)]
    flat=[.149,.149,.156,.162,.165,.166,.166,.166,.166,
          .164,.158,.130,.130,.156,.160,.160,.160,.158,.154]
    back=[(.149,-.007),(.149,0),(.155,-.002),(.159,-.008),(.159,-.032),
          (.154,-.035),(.13,-.035),(.13,-.031),(.152,-.031),(.152,-.008)]
    marked=i in (0,TREADS-1)
    for side,profile,steps in ((-1,front,LIP_DIVS*(2 if marked else 1)),(1,back[::-1],12)):
        rings=[]
        for j in range(steps+1):
            x=STEP_W*(2*j/steps-1)
            # Small flats where a boot has turned on the outside of the fold.
            set_in=.0021*sin(8.6*x+i*2.4)+.0017*cos(21.1*x-1.7*i)
            # A flattened area on the proud steps cuts into the crown of
            # the rolled bead, pitching the polished flat up to the sky.
            wear=0.
            if i in WORN:
                wear=math.exp(-((x-.116*cos(i*2.6))/.31)**4)
                set_in-=.003*wear
            roll=.064*sin(i*3.52+.8)+.043*cos(5.13*x+2.4*i)
            pitch=wear*(.252+.076*sin(14*x-1.35*i))
            for k,(y,z) in enumerate(profile):
                if side<0:
                    y+=wear*(flat[k]-y)
                flex=max(0.,min(1.,(y-.151)/.017)) if side<0 else 0.
                # Carry the same bend into the return to hold gauge.
                # Each lip has taken a slightly different set.
                set_back=0.
                if side<0:
                    bend=max(0.,min(1.,(y-.149)/.01))
                    set_back=bend*(roll*(.018+z)+pitch*(.022+z))
                # Faded warning bands wrap just the ends of the first and
                # final lip. Shear the bands into the fold, fixing both ends.
                sx=x
                if marked and side<0:
                    sx+=.75*z*min(1.,(STEP_W-abs(x))/.084)
                rings.append(point(sx,side*(y+flex*set_in-set_back),z+flex*set_in*.61))
        if side>0:
            p.rings(mat,rings,len(profile),False)
            continue
        # Steel exposed at the crease. A nick in one end of the bottom mark.
        band=[]
        for j in range(steps):
            x=STEP_W*((2*j+1)/steps-1)
            finish=mat
            if marked and abs(x)>.388:
                finish='ochre' if int((abs(x)-.388)/.123)%2==0 else 'treadpaint'
                if (i==0 and j in (9,10,62)) or (i and j in (17,70)):
                    finish='zinc'
            # Two pans have had non-slip paint touched up around the
            # ends since the central run was worn down.
            if (i==3 and x<-.2 or i==9 and (x<-.44 or x>.29)) and j not in (6,31):
                finish='treadpaint'
            band.append(finish)
        trim=(('zinc',(9,10,11)),)
        if i not in WORN:
            trim+=(('steel',(6,)),)
        p.rings(band,rings,len(profile),False,trim=trim)

def treads(root):
    pans=Part(root,'PunchedPans')
    returns=Part(root,'RolledNoses')
    seats=Part(root,'TreadRibs')
    rng=random.Random(SEED)
    for i in range(TREADS):
        y=LOW+GOING*i
        h=flight_h(y)+rng.uniform(-.002,.002)
        bow=.013 if i in WORN else rng.uniform(.001,.007)
        tilt=rng.uniform(-.003,.003)
        def point(x,dy,z):
            # A bent pan returns slightly at its bolted ear.
            d=max(0.,(x*DIPS.get(i,0)-.39)/.49)
            corner=d*d*(4.9-4.4*d)
            dip=corner*(.058 if i==2 else .049)*(.56-dy*2.7)
            return (x,y+dy,h+tilt*x+z-dip-bow*(1.-(x/STEP_W)**2))
        mat='tread' if i in WORN else 'boots'
        punch_pan(pans,point,mat)
        tread_lips(returns,point,mat,i)
        for x in (-.846,.846):
            seats.beam('steel',point(x,-.145,-.03),point(x,.145,-.03),.053,.052)
        # Shallow channel running across the underside between the two supports.
        for sign in SIDES:
            seats.beam('zinc',point(0,.055,-.021),point(.87*sign,.055,-.021),.023,.031,Y)
    pans.finish()
    returns.finish()
    seats.finish(.003,1)

def landing(root):
    h=base.LANDING_H
    y0=TOP-.16
    deck=Part(root,'Landing')
    fittings=Part(root,'LandingFittings')
    deck.box('zinc',(0,(3+y0)/2,h-.021),(1.818,3-y0,.042))
    # Folded leading lip in front of the recessed cross member.
    deck.box('grey',(0,y0+.031,h-.046),(1.824,.066,.072))
    deck.box('alloy',(0,y0+.009,h-.009),(1.81,.032,.023))
    for y in (2.14,2.68,2.94):
        deck.box('grey',(0,y,h-.093),(1.862,.082,.12))
    for x in (-.71,.71):
        deck.box('steel',(x,2.305,h-.066),(.069,1.36,.079))
    for s in SIDES:
        deck.box('cream',(s*.911,2.34,h-.079),(.084,1.326,.184))
        deck.box('grey',(s*.911,2.34,h-.155),(.107,1.327,.036))
        # End of the movable deck runs on two shoes under the fixed part.
        deck.box('zinc',(s*.5,2.699,h-.149),(.081,.61,.067))
        for y in (1.89,2.15,2.66,2.932):
            fittings.bolt((s*.953,y,h-.081),s*X,.018,'zinc','alloy')
    deck.finish(.005)
    fittings.finish()
    toe_plates(root,h)
    door_guards(root,h)
    buffer(root,h)
    yard_tag(root,h)

def yard_tag(root,h):
    """Single faded inventory digit cut from a stencil. No external font."""
    metal=Part(root,'StoresDisc')
    c=V((-.961,2.433,h-.081))
    u=(-Y-.038*Z).normalized()
    v=u.cross(X)
    metal.plate('slate',c,u,v,[(-.146,-.098),(.144,-.098),(.150,-.09),
                              (.150,.091),(.144,.098),(-.148,.098)],.011)
    metal.plate('tube',c-X*.0056,u,v,[(-.055,.062),(.054,.062),(.054,.035),
              (-.003,-.065),(-.038,-.065),(.018,.034),(-.055,.034)],.0011)
    for sign in SIDES:
        mount=c+.119*sign*u
        metal.rod('zinc',mount+.011*X,mount-.006*X,.015,10)
        metal.bolt(mount-.0055*X,-X,.011,'alloy','')
    metal.finish()


def toe_plates(root,h):
    """Stamped guard. The near side was hit from outside, folding its top in."""
    for s in SIDES:
        pan=Part(root,'CrimpedKickplate')
        profile=[(0.,-.019),(.004,.047),(.017,.058),(.017,.077),(.004,.088),
                 (.005,.143),(.017,.154),(.017,.172),(.005,.183),(.005,.219),(-.007,.229)]
        profile+= [(x-.008,z-.002) for x,z in reversed(profile)]
        verts=[]
        for j in range(17):
            y=1.777+1.055*j/16
            dent = (max(0,1-abs(y-1.97)/.184)**1.25 if s<0 else 0.)
            for x,z in (profile[::-1] if s>0 else profile):
                crush=dent*max(0,z/.229)
                verts.append((s*(.883+x-.079*crush), y,h+z-.078*crush))
        bands=['cream']*17
        if s<0:
            bands[2:5]=['repair','zinc','lap']
        pan.rings(bands,verts,len(profile),False,trim=(('lap',(9,10,11)),))
        pan.finish(.0014,1)

def contact_y(z):
    """The rubber return bends under the lip of a round fuselage."""
    return 2.832+.207*max(0.,1.-z/.48)**2.38

def door_guards(root,h):
    """Independent sliding guards. The upper corners of the stampings roll
    down towards the steps. A rubber strip protects the aircraft side."""
    shell=Part(root,'SlidingGuards')
    catches=Part(root,'GuardLocks')
    lips=Part(root,'DoorCushions')
    wear=Part(root,'GuardWear')
    rng=random.Random(SEED+11)
    for s,y0 in zip(SIDES,GUARD_START):
        axis=s*X
        height=GUARD_HEIGHT+(.060 if s<0 else -.021)
        z=h+height
        y1=contact_y(height)
        yc=(y0+y1)*.5
        length=y1-y0
        # Unequal returns. The corner of the far panel sweeps back to
        # give clearance at the handhold.
        radius=.173 if s<0 else .235
        sweep=.128 if s>0 else 0.
        def ends(t):
            u=max(0.,min(1.,(t-height+radius)/radius))
            return (y0+radius*(1-math.sqrt(1-u*u))+sweep*u,
                    contact_y(t)-.013-.05*max(0.,(t-height+.089)/.089)**2)
        profile=[(.006,.012)]
        for k in (.084,.165,.246,.327):
            profile.extend(((.006,k),(.021,k+.015),(.021,k+.032),(.006,k+.047)))
        for k in (.382,.395,.407,.417,.427,.435,.438,.473,.493,.517,.522):
            if .374<k<height-.004:
                profile.append((.006,k))
        profile.append((.006,height))
        # Sweep between the two outlines so the trimmed ends stay closed
        # even where the stiffening beads run into the corner.
        verts=[]
        for x,t in profile:
            a,b=ends(t)
            corners=((x-.006,a),(x,a),(x,b),(x-.006,b))
            for u,y in (corners if s>0 else reversed(corners)):
                verts.append(axis*(.945+u)+Y*y+Z*(h+t))
        shell.rings('chalk',verts,4,False)
        shell.box('zinc',(s*.95,yc+.05,h+.051),(.039,length+.096,.037))
        # A round, hemmed rail at the stairward end, around the cut corner
        # and along the upper edge. A little daylight under the grab return.
        hem=[V((s*.941,y0,h+.017))]
        for j in range(9):
            t=height-radius+radius*sin(j*pi/16)
            hem.append(V((s*.941,ends(t)[0],h+t)))
        hem.append(V((s*.941,y1-.071,z)))
        lips.tube('chalk' if s>0 else 'cream',hem,.036,14)
        shell.box('grey',(s*.94,y0,h+.061),(.076,.064,.107))
        # Keep the thick rubber to the fuselage contact. The elbow is
        # bound in two places on the older, outboard shoe.
        edge=[V((s*.943,contact_y(t),h+t)) for t in (.006,.05,.096,.15,.21,.28,.316,height-.113)]
        edge+=soften_corners([edge[-1],V((s*.943,y1,z)),V((s*.943,y1-(.37 if s<0 else .161),z))],(.103,))[1:]
        lips.tube('zinc',[p-.046*Y-.041*Z for p in edge],.033,14)
        lips.tube('rubber' if s<0 else 'liner',edge,.053,16)
        if s<0:
            for d,mat in ((.205,'liner'),(.277,'lap')):
                p=V((s*.943,y1-d,z))
                lips.turn(mat,p,Y,[(-.039,.054),(-.03,.059),(.031,.058),(.036,.053)],16)
        else:
            # Polished return over a dark finger plate on the cabin side.
            a=V((s*.941,yc+.061,z-.120))
            shell.plate('well',a,Y,Z,[(-.17,-.024),(.16,-.024),(.181,0),
                        (.162,.024),(-.17,.024),(-.196,0)],.017)
            lips.tube('grip',fair([a-.187*Y,a-.059*X-.141*Y-.038*Z,
                      a-.059*X+.144*Y-.038*Z,a+.163*Y],3),.018,10)
            for d in (-.187,.163):
                catches.bolt(a-.003*X+d*Y,-axis,.016,'alloy','')
        for i in (2,6):
            p=edge[i]
            v=(edge[i+1]-edge[i-1]).normalized()
            lips.rod('sidewall',p-.019*v,p+.019*v,.055,16)
        lips.turn('grey',edge[-1],-Y,[(-.021,.055),(.001,.057),(.009,.049),(.011,.035)],16)
        # A folding lever on a flat mounting pad on the outer face.
        pad=V((s*.968,yc-.023,h+.265))
        shell.plate('chalk',pad,Y,Z,[(-.146,-.178),(.154,-.178),(.154,.103),
                                   (.107,.151),(-.146,.151)],.012)
        a=pad+.010*axis+.054*Z
        b=a+.007*axis-.165*Z+(.079 if s<0 else -.019)*Y
        catches.rod('steel',a-.012*axis,a+.021*axis,.047,16)
        catches.rod('zinc',a+.012*axis,a+.022*axis,.029,6)
        catches.rod('steel',a,b,.015,10)
        catches.rod('well',a.lerp(b,.42),b,.02,12)
        for k in (.083,.381):
            for y,r in ((ends(k)[0],.971),(contact_y(k)-.108,.951)):
                catches.bolt((s*r,y,h+k),axis,.013,'steel')
        for j in range(4):
            c=V((s*.951,yc+.133*sin(2.5*j+s),h+.244+.021*j))
            scuff(wear,'zinc',rng,c,Y,Z,.118+.024*j,.015)
        scuff(wear,'rust',rng,pad+.006*axis-.063*Y-.081*Z,Y,Z,.064,.042)
    shell.finish(.002,1)
    catches.finish()
    lips.finish()
    wear.finish()

def buffer(root,h):
    # D-section rubber, compressed off centre on the port end.
    p=Part(root,'RubberBuffer')
    profile=[(-.01,-.154),(.049,-.153),(.085,-.142),(.1,-.119),(.102,-.039),
             (.088,-.012),(.057,.001),(-.01,.001)]
    verts=[]
    for i in range(31):
        x=.963*(i/15-1)
        dent=math.exp(-((x+.934)/.123)**2)
        for y,z in profile:
            a=max(0,y/.102)
            verts.append((x,3.+y-.046*dent*a,h+z-.047*dent*a))
    p.rings(['liner','sidewall']+['rubber']*29,verts,len(profile),True)
    # Hollow D extrusion crushed into a narrow oval at the exposed end.
    p.plate('well',(-.964,3.023,h-.104),Y,Z,[(-.013,-.05),(.009,-.038),
             (.018,-.009),(.013,.045),(-.012,.063)],.004)
    p.finish()

def soften_corners(points,cutoffs):
    """Quadratic bends on straight tube runs. Keep the long runs straight."""
    result=[points[0]]
    for i,d in enumerate(cutoffs,1):
        p=points[i]
        a=p+(points[i-1]-p).normalized()*d
        b=p+(points[i+1]-p).normalized()*d
        for j in range(9):
            t=j/8
            result.append(a*(1-t)**2+p*(2*(1-t)*t)+b*t**2)
    result.append(points[-1])
    return result

def rails(root):
    # Ten socketed uprights. Outside uprights are the returned ends of each
    # handrail. The near grip has sprung out a little above the lowest post.
    p=Part(root,'GrabRails')
    sockets=Part(root,'SocketFeet')
    caps=Part(root,'PostCollars')
    for index,s in enumerate(SIDES):
        x=RAIL_X*s
        fs=POST_Y[0]
        end=POST_Y[-1]
        def top(y):
            drift=.028*max(0.,(RAIL_BEND-y)/(RAIL_BEND-fs)) if s<0 else -.006
            run=RAIL_BEND-LOW
            lift=min(y-RAIL_BEND,0.)*(TREADS*RISE)/run
            return V((x+drift*s,y,RAIL_H+lift))
        path=soften_corners([V((x,fs,flight_h(fs))),top(fs-.013),top(RAIL_BEND),V((RETURN_X*s,end,RAIL_H)),
                             V((RETURN_X*s,end,base.LANDING_H))],(.148,.31,.194))
        # Room for the hand polish to taper along each of the two grips.
        points=[]
        for a,b in zip(path,path[1:]):
            n=math.ceil((b-a).length/.087)
            points.extend(a.lerp(b,i/n) for i in range(n))
        points.append(path[-1])
        worn=GRIP_WEAR[2*index:2*index+2]
        labels=[]
        for q in points:
            # A newer length on the side with the hand pump. Both grips
            # polish through where passengers first reached for them.
            mat='alloy' if q.y<RAIL_SPLICES[0] else 'tube'
            if s<0 and RAIL_SPLICES[0]<q.y<RAIL_SPLICES[1]:
                mat='cream'
            if any(a<q.y<b for a,b in worn) and q.z>flight_h(q.y)+.54:
                mat='grip'
            labels.append(mat)
        p.tube(labels,points,.026,14)
        for i,y in enumerate(POST_Y):
            foot=V((RETURN_X*s if y==end else x,y,flight_h(y)))
            tip=top(y)
            if 0<i<len(POST_Y)-1:
                start=foot+Y*((.006,-.012,.002)[i-1]*s)
                if s<0 and i==1:
                    # Pump-side post struck just over its socket, hence the
                    # small dogleg and flaked paint on the outside of the kink.
                    tip=top(y-.055)
                    bend=start+.264*Z
                    p.tube('cream',soften_corners([start,bend,tip],(.053,)),.022,12)
                    caps.rod('primer',bend-.057*Z,bend+.031*Z-.003*Y,.023,12)
                else:
                    p.rod('cream',start,tip,.022,12)
                caps.rod('grey',tip-Z*.078,tip-Z*.009,.027,12)
            sockets.box('grey',foot+Z*.071,(.083,.092,.134))
            caps.turn('zinc',foot,Z,[(.102,.035),(.153,.035),(.174,.029),(.18,.029)],12)
            caps.bolt(foot+s*X*.042+Z*.102,s*X,.014,'steel')
        # Sleeves over the splice joints on the nested lengths.
        d=(top(TOP)-top(-1.)).normalized()
        if s<0:
            # Black cloth tape over one worn join. The wraps build up at
            # the lower end and leave the polished length above it clear.
            a=top(-2.54)
            caps.turn('liner',a,d,[(-.071,.026),(-.062,.033),(-.01,.034),
                      (.024,.031),(.092,.03),(.098,.026)],14)
            caps.turn('rubber',a,d,[(-.046,.033),(-.038,.036),(.003,.035),(.009,.032)],14)
        for y in RAIL_SPLICES:
            a=top(y)
            caps.turn('zinc',a,d,[(-.084,.027),(-.075,.034),(.072,.034),(.076,.027)],14)
            caps.turn('alloy',a,d,[(-.074,.033),(-.069,.037),(-.052,.037),(-.045,.033)],14)
            caps.turn('steel',a,d,[(.043,.033),(.051,.036),(.071,.036),(.074,.031)],14)
    p.finish()
    sockets.finish(.005)
    caps.finish()


# Deck latch and baked movement

def flutter(f):
    """The old pull loop is heavy. Swings are broad, twists travel faster.
    Separate the short tug following the knock at the cart from the lull."""
    gust=(.746*math.exp(-((f-53.9)/7.42)**2)+.322*math.exp(-((f-99.)/9.8)**2)
          +.27*math.exp(-((f-158.)/13.)**2))
    swing=.388+.20*sin(.161*f-.77)+.094*cos(.285*f+.33)+.04*sin(.463*f)+.693*gust
    twist=.063+.41*sin(.316*f-.39)+.33*sin(.171*f)+.21*cos(.561*f+.19)+.36*gust
    side=.09*sin(.247*f)-.084*cos(.144*f)
    return swing,twist,side

def loop_mesh(parent,f):
    """Transport a flattened web along a constant-length centreline. It wraps
    the pin at one end, is sewn shut at the neck and opens into a handhold."""
    web=Part(parent,'ReleaseWeb')
    pts=[]
    rings=[]
    length=WEB_LENGTH/WEB_STEPS
    c=V(ZERO)
    for j in range(WEB_STEPS+1):
        u=j/WEB_STEPS
        # Slack at the free end allows the bend to follow the pull at the pin.
        phase=f-3.85*u
        angle,roll,side=flutter(phase)
        # The folded end trails the pinned half and turns down under
        # its own weight, especially when the gust loads the strap.
        angle+=(.21+.41*angle)*(.45-u)+.16*sin(phase*.417-4.4*u)*u
        drift=side*u
        a=V((sin(angle),0,-cos(angle)))
        t=a*cos(drift)+Y*sin(drift)
        if j:
            c=c+(t+pts[-1][3]).normalized()*length
        margin=Y*cos(drift)-a*sin(drift)
        twist=roll*u**1.28+.137*sin(phase*.319+3.1*u)*u
        w=margin*cos(twist)-t.cross(margin)*sin(twist)
        n=t.cross(w)
        # The two plies meet at the tack. The curve below it is under tension.
        v=max(0.,min(1.,(u-.234)/.766))
        span=.0027+.0169*max(0,1-u/.181)**2+.063*v*v*(3-2*v)
        pts.append((c,w,n,t,span))
    for c,w,n,t,span in pts:
        rings.append((c+span*n,w))
    for j in range(1,WEB_TURN):
        a=pi*j/WEB_TURN
        rings.append((c+span*(n*cos(a)+t*sin(a)),w))
    for c,w,n,t,span in reversed(pts):
        rings.append((c-span*n,w))
    for j in range(1,WEB_TURN):
        a=pi*j/WEB_TURN
        rings.append((c-span*(n*cos(a)+t*sin(a)),w))
    # Slight cup across the width and raised woven edges.
    verts=[]
    cross=((-1,-.37),(-.82,-.64),(0,-1),(.82,-.64),(1,-.37),
           (1,1.54),(.82,1.36),(0,.88),(-.82,1.36),(-1,1.54))
    for j,(c,w) in enumerate(rings):
        tangent=(rings[(j+1)%len(rings)][0]-rings[j-1][0]).normalized()
        normal=tangent.cross(w).normalized()
        for x,z in cross:
            verts.append(c+w*(x*WEB_WIDTH*.5)+normal*(z*.00255))
    # Reinforce the tack on both sides. The fold has a lighter selvage
    # where the coloured binding has been rubbed soft by a hooked hand.
    plies=['canvas']*len(rings)
    for j in (4,5,2*WEB_STEPS+WEB_TURN-6,2*WEB_STEPS+WEB_TURN-5):
        plies[j]='binding'
    web.rings(plies,verts,len(cross),True,loop=True,trim=(('selvage',(3,4,5,9)),))
    return web

def pull_loop(root):
    # Drop clevis riveted under the sliding footboard. The strap can
    # swing up under the buffer without striking the lower deck edge.
    drop=.132
    pivot=V((-.945,2.952,base.LANDING_H-.218-drop))
    bearing=atan2(base.WIND[1],base.WIND[0])-base.STAIR_YAW
    rot=Matrix.Rotation(bearing,3,'Z')
    hinge=rot@Y
    pin=Part(root,'PullRing')
    pin.box('zinc',pivot+V((.016,-.016,.058+drop)),(.103,.179,.031))
    for s in SIDES:
        pin.plate('grey',pivot+.047*s*hinge,rot@X,Z,
                  [(-.026,.001),(-.022,-.016),(-.009,-.025),(.010,-.025),
                   (.026,-.009),(.021,.058),(.041,.045+drop),(-.027,.045+drop)],.016)
        pin.bolt(pivot+.055*s*hinge,s*hinge,.014,'steel','zinc')
    pin.rod('steel',pivot+.15*Z-hinge*.059,pivot+.15*Z+hinge*.059,.022,12)
    pin.rod('zinc',pivot-.056*hinge,pivot+.056*hinge,.014)
    pin.finish(.002,1)

    # Absolute keys preserve the hem length through the turn. A single linear
    # curve reads the poses in order, including the two shutter handles.
    frames=range(-4,223,2)
    loop=loop_mesh(root,frames.start).finish()
    loop.location=pivot
    loop.rotation_euler.z=bearing
    first=loop.shape_key_add(name='Rest')
    data=loop.data.shape_keys
    data.name='RAMP_WebBends'
    data.use_relative=False
    first.interpolation='KEY_CATMULL_ROM'
    for f in frames[1:]:
        key=loop.shape_key_add(name='Bend %03d'%f,from_mix=False)
        key.interpolation='KEY_CATMULL_ROM'
        for p,v in zip(key.data,loop_mesh(root,f).verts):
            p.co=v
    for f,pose in ((frames[0],first),(frames[-1],key)):
        data.eval_time=pose.frame
        data.keyframe_insert(data_path='eval_time',frame=f)
    action=data.animation_data.action
    action.name='RAMP_DeckLatch'
    for curve in action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation='LINEAR'

# Portable lighting tower

def trolley(root):
    """Separate, ballasted tender below the post. Two wheels and dropped feet."""
    case=Part(root,'BallastChest')
    frame=Part(root,'TenderFrame')
    hardware=Part(root,'Outriggers')
    frame.box('steel',(0,0,.339),(1.383,.935,.149))
    frame.box('zinc',(0,0,.391),(1.422,.974,.042))
    case.box('green',(0,0,.72),(1.31,.854,.655))
    case.box('grey',(0,0,1.059),(1.364,.91,.052))
    hardware.rod('steel',(-.81,.139,.232),(.81,.139,.232),.052,16)
    for s in SIDES:
        # Protective rub angles and removable lifting handles.
        frame.box('zinc',(s*.627,-.421,.731),(.061,.045,.617))
        frame.box('zinc',(s*.627,.417,.731),(.061,.045,.617))
        handle=[V((s*x,y,.942)) for x,y in ((.648,-.216),(.763,-.216),(.763,.136),(.648,.136))]
        hardware.tube('alloy',soften_corners(handle,(.053,.053)),.022,10)
        for y in (-.216,.136):
            frame.box('steel',(s*.664,y,.93),(.025,.081,.094))
            hardware.bolt((s*.676,y,.902),X*s,.012,'grey')
        # Spring covers clear the wheel by 26 mm.
        frame.plate('green',(s*.763,.139,.232),Y,Z,
                    [(-.309,.067),(-.194,.295),(.194,.295),(.313,.061),
                     (.282,.057),(.175,.26),(-.178,.26),(-.285,.058)],.237)
        frame.box('steel',(s*.674,.139,.24),(.089,.229,.197))
        hub(root,'TowWheel',(s*.766,.139,.232),.243,s)
        # Outriggers pivot in the lower channel and drop on round pressure pads.
        pt=V((s*.767,-.491,0))
        frame.beam('grey',(.566*s,-.359,.326),pt+.22*Z,.103,.084)
        hardware.rod('grey',pt+.127*Z,pt+.307*Z,.052,12)
        hardware.rod('steel',pt+.039*Z,pt+.351*Z,.025,12)
        hardware.rod('alloy',pt+.343*Z-X*.067,pt+.343*Z+X*.077,.012,10)
        hardware.turn('zinc',pt,Z,[(-.001,.091),(.016,.094),(.027,.074),(.039,.037)],18)
        frame.beam('steel',(s*.493,.379,.323),(s*.049,.866,.267),.063,.064)
    hardware.turn('zinc',(0,.899,.267),Z,[(-.019,.048),(-.024,.074),(0,.089),(.024,.074),(.019,.048)],
                  n=22,loop=True)
    case.finish(.024,3)
    frame.finish(.006)
    hardware.finish()
    shutter(root)

def shutter(root):
    h=Part(root,'ServiceShutter')
    trim=Part(root,'LiftCatches')
    h.box('well',(0,-.424,.721),(1.148,.023,.518))
    h.box('green',(0,-.437,.719),(1.12,.027,.493))
    for s in SIDES:
        for i in range(VENTS):
            z=.547+i*.05
            h.box('well',(s*.221,-.45,z),(.349,.009,.019))
            h.box('green',(s*.221,-.464,z+.009),(.359,.032,.013),Matrix.Rotation(.41,3,'X'))
        h.box('zinc',(s*.493,-.465,.542),(.047,.03,.132))
        h.box('alloy',(s*.493,-.49,.513),(.029,.029,.077),Matrix.Rotation(.2,3,'X'))
        trim.rod('steel',(.493*s-.033,-.49,.551),(.493*s+.033,-.49,.551),.011)
        h.box('zinc',(s*.377,-.454,.973),(.128,.018,.072))
        trim.rod('steel',(.377*s-.074,-.473,.977),(.377*s+.074,-.473,.977),.014)
    h.finish(.003)
    trim.finish()

def tower(root):
    t=Part(root,'TelescopicMast')
    lugs=Part(root,'StayShoes')
    t.turn('green',(0,0,1.059),Z,[(0,.173),(.064,.173),(.078,.118),(.265,.115)],24)
    for i,(low,high,r) in enumerate(COLUMN):
        t.rod('zinc' if i!=1 else 'alloy',(0,0,low),(0,0,high),r,24)
        t.turn('steel',(0,0,high),Z,[(-.124,r+.001),(-.113,r+.019),(-.025,r+.019),
                                     (-.009,r+.025),(.0,r+.025)],24)
        t.turn('grey',(0,0,high),Z,[(-.039,r+.023),(-.014,r+.023)],24)
        t.rod('steel',(-r-.028,0,high-.07),(r+.033,0,high-.07),.022)
        t.bolt((r+.03,0,high-.07),X,.021,'alloy')
    t.rod('grey',(0,0,2.5),(0,0,2.628),.101,24)
    for x,y in STAYS:
        out=V((x,y,0)).normalized()
        side=Z.cross(out)
        a,b=V((x,y,1.13)),.092*out+2.551*Z
        t.rod('grey',a,b,.022,12)
        t.rod('steel',a,a.lerp(b,.105),.035,12)
        t.rod('zinc',a.lerp(b,.81),a.lerp(b,.89),.026,12)
        lugs.box('zinc',a,(.117,.126,.098))
        t.bolt(a+.056*side,side,.017,'steel')
    t.finish()
    lugs.finish(.011)

def winch(root):
    p=Part(root,'HandWinch')
    beams=Part(root,'WindlassBrackets')
    c=V((0,-.211,1.52))
    p.rod('steel',c-.167*X,c+.204*X,.043,18)
    p.rod('zinc',c-.119*X,c+.119*X,.083,24)
    for s in SIDES:
        x=s*.116
        p.rod('grey',c+x*X,c+(x+.015*s)*X,.126,26)
        beams.plate('green',(s*.142,0,1.52),Y,Z,
                    [(-.279,-.042),(-.253,.082),(.05,.073),(.05,-.149),(-.139,-.149)],.024)
        p.bolt(c+s*.154*X,X*s,.029,'alloy')
    p.rod('grey',(-.157,0,1.48),(.157,0,1.48),.047)
    # Galvanized hoisting line leading over the guide sheave into the column.
    for i in range(13):
        x=-.095+i*.015
        p.turn('steel',c+x*X,X,[(-.007,.083),(0,.093),(.007,.083)],18,loop=True)
    p.rod('zinc',(-.041,-.118,1.52),(-.041,-.139,2.92),.006,8)
    p.rod('steel',(-.083,-.101,2.917),(.01,-.101,2.917),.049,16)
    beams.box('grey',(-.035,-.105,2.948),(.107,.103,.043))
    p.rod('zinc',(.185,-.211,1.52),(.185,-.348,1.4),.023)
    p.turn('rubber',(.179,-.348,1.4),X,[(0,.018),(.022,.028),(.121,.03),(.137,.023)],14)
    p.finish()
    beams.finish(.007)

def feed(root):
    """Soft service cable on its own hanger, clear of the winding handle."""
    clips=Part(root,'CableClips')
    f=Part(root,'PowerFlex')
    f.turn('well',(-.337,-.357,1.083),Z,[(0,.038),(.067,.038),(.123,.017)],14)
    clips.tube('zinc',[(-.03,0,1.70),(-.165,-.093,1.70),(-.339,-.116,1.70),
                        (-.367,-.116,1.71),(-.371,-.116,1.769)],.016,12)
    # Flatten the loops on the hanger. The outermost spare hangs lower.
    cable=[(-.337,-.357,1.182),(-.341,-.36,1.224),(-.344,-.311,1.257),(-.343,-.245,1.228)]
    for i in range(40*(TURNS+1)+1):
        k=i/40
        t=tau*k
        r=.225+.063*max(0,1-k)+.006*cos(k*2.3)
        cable.append((-.34+.026*k+.008*sin(t),-.121+(.143+.012*cos(k*1.73))*sin(t),
                      1.729-r*(1+cos(t))+.008*cos(t*2)))
    cable+=[(-.195,-.009,1.321),(-.171,.051,1.427),(-.154,.061,1.602),(-.116,.011,1.99)]
    for z in (2.02,2.864,4.828,6.397):
        x=-.121 if z<3 else (-.096 if z<5 else -.083)
        if z>2.1:
            last=V(cable[-1])
            pt=V((x,.044,z))
            for j in range(1,12):
                u=j/12
                cable.append(tuple(last.lerp(pt,u)+sin(pi*u)*V((-.039,-.096*(z-last.z),-.032))))
        cable.append((x,.044,z))
        clips.rod('zinc',(x+.056,.005,z),(x-.007,.047,z),.024)
        clips.rod('steel',(x,.044,z-.021),(x,.044,z+.024),.018)
    cable += [(-.119,-.014,6.47),(-.182,-.12,6.474),(-.201,-.334,6.488),
              (-.211,-.539,6.572),(-.209,-.629,6.731),(-.209,-.615,6.827),(-.209,-.538,6.858)]
    # The loop is already dense. Keep the flexible tails round as well.
    last=4+40*(TURNS+1)
    path=fair(cable[:6],6)[:-6]+cable[5:last]+fair(cable[last:],4)
    f.tube('rubber',path,.011,10)
    clips.finish()
    f.finish()


# Optical head, in its own frame at MAST

def flood(root):
    """Rolled hood and tilt clamp on a port-side portable tungsten flood.
    The lens and cheeks sit behind the source plane. The side cheeks flare to
    leave the clover, about 28 degrees off the optical axis, in full view."""
    shell=Part(root,'FloodHousing')
    iron=Part(root,'VentTrim')
    # Two deep drawn shells held by a seam at the shoulder.
    verts=[]
    for y,x,z in ((-.498,.229,.151),(-.485,.261,.18),(-.396,.315,.211),
                  (-.286,.33,.236),(-.081,.33,.236)):
        e=.036
        verts.extend([(a,y,b) for a,b in ((-x+e,z),(x-e,z),(x,z-e),(x,-z+e),
                      (x-e,-z),(-x+e,-z),(-x,-z+e),(-x,z-e))])
    shell.rings('hood',verts,8,False)
    shell.box('hood',(0,-.501,.006),(.437,.036,.264))
    for s in SIDES:
        # Rear vents and a projecting lip keep dew out of the lantern.
        for j in range(6):
            z=.022*j-.041
            iron.box('well',(.101*s,-.52,z),(.153,.004,.015))
            iron.box('hood',(.101*s,-.526,z+.005),(.165,.021,.008),Matrix.Rotation(.43,3,'X'))
        for j in range(4):
            iron.box('hood',(.289*s,-.417+.024*j,.002),(.071,.01,.243))
        # Rolled sheet cheeks and raised top visor, behind the lamp datum.
        shell.plate('hood',(.337*s,0,0),Y,Z,
                    [(-.184,-.212),(-.085,-.221),(-.015,-.157),
                     (-.006,.234),(-.064,.261),(-.184,.227)],.021)
        for z in (-.171,.166):
            iron.bolt((.348*s,-.125,z),s*X,.013,'steel')
    shell.box('hood',(0,-.193,.249),(.708,.356,.023),Matrix.Rotation(.064,3,'X'))
    shell.box('steel',(0,-.02,.262),(.71,.012,.027))
    # Rear cable gland, strain relief and latch.
    iron.turn('well',(-.209,-.462,-.154),-Y,[(-.012,.032),(.052,.032),(.072,.02),(.088,.015)],14)
    iron.box('zinc',(0,-.526,-.094),(.086,.019,.029))
    shell.finish(.006,2)
    iron.finish(.0015,1)
    lens(root)
    yoke(root)

def lens(root):
    bezel=Part(root,'LensBezel')
    for s in SIDES:
        bezel.box('zinc',(.308*s,-.084,0),(.045,.062,.472))
        bezel.box('steel',(0,-.079,.211*s),(.586,.054,.041))
        bezel.box('well',(.288*s,-.069,0),(.007,.021,.392))
        bezel.box('well',(0,-.069,.191*s),(.584,.021,.006))
        bezel.rod('steel',(-.299,-.054,.133*s),(.299,-.054,.133*s),.003)
        for z in (-.197,.006,.195):
            bezel.bolt((s*.306,-.053,z),Y,.011,'steel','grey')
    bezel.finish(.002)
    p=Part(root,'Lens')
    p.box('glass',(0,-.078,0),(.575,.032,.38))
    p.finish(.01,3)

def yoke(root):
    supports=Part(root,'TiltYoke')
    locks=Part(root,'YokeBrakes')
    for s in SIDES:
        c=V((0,-.255,.013))
        supports.plate('hood',(.391*s,0,0),Y,Z,
                       [(-.289,-.432),(-.327,-.007),(-.295,.076),(-.234,.077),
                        (-.186,.012),(-.212,-.436)],.035)
        locks.turn('zinc',c,s*X,[(.294,.079),(.366,.079),(.381,.061)],24)
        locks.turn('steel',c,s*X,[(.404,.081),(.417,.077),(.432,.059)],22)
        # Dissimilar bolt heads where the wing clamp has been replaced.
        if s>0:
            locks.bolt(c+.432*X,X,.035,'rust','zinc')
        else:
            locks.turn('alloy',c,-X,[(.416,.024),(.454,.041),(.461,.037)],8,True)
            supports.beam('zinc',c+V((-.45,-.041,.029)),c+V((-.45,.055,-.036)),.03,.021)
    supports.box('hood',(0,-.25,-.436),(.821,.101,.039))
    supports.beam('steel',(0,-.254,-.45),(0,0,-.502),.132,.084)
    locks.turn('zinc',(0,0,-.559),Z,[(0,.074),(.064,.083),(.094,.042)],20)
    locks.rod('steel',(0,-.066,-.505),(.159,-.206,-.49),.017)
    locks.rod('rubber',(.109,-.168,-.496),(.199,-.24,-.49),.023)
    supports.finish(.008)
    locks.finish()

def build():
    """Install both islands and the single practical in the RAMP collection."""
    global MATERIALS
    MATERIALS=finishes()
    _,root=base.package('RAMP')
    yaw,pitch=spot(root)
    stair=obj(root,'Steps',pos=base.STAIR,angles=(0,0,base.STAIR_YAW))
    chassis(stair)
    jacks(stair)
    parked_wedges(stair)
    towbar(stair)
    stringers(stair)
    treads(stair)
    landing(stair)
    service_wear(stair)
    rails(stair)
    pull_loop(stair)
    mast=obj(root,'Tower',pos=(*base.MAST[:2],0.),angles=(0,0,yaw))
    trolley(mast)
    tower(mast)
    winch(mast)
    feed(mast)
    head=obj(mast,'Yoke',pos=(0,0,base.MAST[2]),angles=(pitch,0,0))
    flood(head)
