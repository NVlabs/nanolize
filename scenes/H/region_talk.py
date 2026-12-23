"""CAPCOM transmission plunger.  All shop dimensions in mm from base.cue().
Local XY is the shelf. +X follows the press bar. +Z is out of the housing.
All motion, including the lamp and the spring, is stored in Blender.
"""
from math import sin, cos, pi, tau, radians, sqrt
import random

import bpy
from mathutils import Vector, geometry
import base
import shared

SEED = 39601
SPRING_TURNS = 6
WIPE_GROUPS = 55
WIPE_RES = 832
SCUFF_RES = 1536
BAR_HAIRLINES = 55
PRINT_RES = 1024
GRIP_SCREWS = ((26.65,-26.5),(150,71))
FIXINGS = ((-173, 25, -17), (173, 25, 84), (-173, -141, 42), (173, -141, -61))
THREADS = ((-8.37,-18.59,26.74,.12,1.54,.173),(-19.51,-8.7,26.,1.23,1.81,.31),
           (-18.39,-17.37,26.,-.88,2.12,.58),(9.,-19.34,26.,-.106,1.27,.38))
# x, y, bearing, count, spread and max granule diameter
DUST_PATCHES = ((-11.74,-14.63,.065,27,.534,.409),
                (-4.37,-14.61,-.023,14,.474,.255),
                (9.62,-14.75,-.026,20,.73,.277))
GUIDE_ARCS = ((-11.88,191,269),(11.88,273,331))
DESK_MOTES = 69
SEAL_MOTES = 127
GASKET_MOTES = 42
SCREW_MOTES = 23
LAMP_MOTES = 15
SCUFFS = ((28.96,-1.33,4.83,-3.04), (42.9,4.14,4.71,-1.62), (44.17,3.26,2.31,-.84))
FLECKS = ((-15.8,-19.99,26,.91,-.37), (7.94,-16.74,29.84,.91,.17))
# x, z, slant, half width, half height and depth of tool strikes on the rim
RIM_DENTS = ((-13.07,29.5,-1.16,.55,.396,.083),
             (-12.23,29.39,-1.08,.177,.28,.041),
             (-6.11,29.08,.788,.243,.554,.039),
             (-13.51,29.41,-.89,.23,.33,.041),
             (-10.52,29.24,-1.24,.21,.37,.04),
             (-10.04,29.22,-1.61,.12,.23,.035),
             ( 10.09,29.26,-.49,.68,.175,.063),
             (4.22,29.71,.21,.334,.256,.051),
             (4.54,29.74,.32,.134,.152,.019))
# A touch of lash before the snap. Small elastic recoil on the seat.
STROKE = ((1, 0), (14, 0), (14.55, .027), (15, .099), (16, .37), (17, .764),
          (base.GO_FRAME, 1), (18.9, .953), (20, 1), (20.9, .9935), (22, 1), (24, 1))
# Small contact bounce under the shutter. Thermal inertia of the filament
# damps it out quickly, leaving the circuit steadily illuminated.
LIGHT = ((1, 0), (16, 0), (17, .046), (base.GO_FRAME, .563),
         (18.24, .535), (19, .826), (20.35, .968), (22, 1), (26, .986))
WARMUP = ((1,0.),(16,0.),(17,.135),(18,.504),(19,.811),(20,.94),(22,1.))
GREEN = 2.46
WATTS = .00145
MM = .001
X0,X1,Y0,Y1,H = [a*1000 for a in base.PLATE]
A,B,C,D = [a*1000 for a in base.PADDLE]
JX,JY,JZ = [a*1000 for a in base.JACK]
W = base.KEY_W * 1000
TOP = base.KEY_Z * 1000
THROW = base.KEY_THROW * 1000
ZERO = (0,0,0)
MAPS = {'Wipe': ('acg_surfaceimperfections003','opacity'),
        'Latent prints': ('acg_fingerprints009','opacity'),
        'Polish': ('acg_plastic010','rough')}


def timed(owner, prop, values, name, index=-1):
    """Key only the stated channel. No visibility toggles or drivers."""
    for f,v in values:
        if index < 0:
            setattr(owner,prop,v)
        else:
            getattr(owner,prop)[index]=v
        owner.keyframe_insert(data_path=prop,index=index,frame=base.insert_frame(f))
    action=owner.id_data.animation_data.action
    action.name='TALK_'+name
    for fc in action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='BEZIER'
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


def part(name, data, p=ZERO, parent=None, rot=ZERO):
    ob=bpy.data.objects.new('TALK_'+name,data)
    COLL.objects.link(ob)
    if parent is not None:
        ob.parent=parent
        ob.location=Vector(p)*MM
    else:
        ob.location=base.cue(*(MM*x for x in p))
    ob.rotation_euler=rot
    if data is None:
        ob.empty_display_size=.005
    return ob


def solid(name, v, f, mat, p=ZERO, parent=None, rot=ZERO, smooth=True):
    m=bpy.data.meshes.new('TALK_'+name)
    m.from_pydata([(x*MM,y*MM,z*MM) for x,y,z in v],[],f)
    m.materials.append(mat)
    if smooth: m.polygons.foreach_set('use_smooth',[True]*len(f))
    m.update()
    return part(name,m,p,parent,rot)


def rect(x,y,r,n=10,center=(0,0)):
    """CCW rounded outline, with real arcs and tangential corners."""
    cx,cy=center
    r=min(r,x/2-.001,y/2-.001)
    return [(cx+sx*(x*.5-r)+r*cos((k+i/n)*pi/2),
             cy+sy*(y*.5-r)+r*sin((k+i/n)*pi/2))
            for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for i in range(n+1)]


def circle(r,n=64,center=(0,0)):
    return [(center[0]+r*cos(tau*i/n),center[1]+r*sin(tau*i/n)) for i in range(n)]


def skin(name, rings, mat, p=ZERO, parent=None, rot=ZERO, closed=False):
    """Loft a series of CCW sections. Close back on itself for a hollow part."""
    v=[]; f=[]
    n=len(rings[0])
    for j,loop in enumerate(rings):
        a=len(v)
        v.extend(loop)
        if j<len(rings)-1 or closed:
            b=a+n if j<len(rings)-1 else 0
            f.extend((a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n))
    if not closed:
        f.extend([tuple(reversed(range(n))), tuple(range(len(v)-n,len(v)))])
    ob=solid(name,v,f,mat,p,parent,rot)
    if not closed:
        ob.data.polygons[-1].use_smooth=ob.data.polygons[-2].use_smooth=False
    return ob


def casting(name, sections, mat, p=ZERO, parent=None, rot=ZERO, closed=False, n=10):
    return skin(name,[[(x,y,z) for x,y in rect(w,d,r,n)] for z,w,d,r in sections],
                mat,p,parent,rot,closed)


def roundbox(name,p,size,r,b,mat,parent=None,rot=ZERO,n=8):
    w,d,h=size
    sections=[]
    for s in (-1,1):
        for j in range(6):
            a=(j if s==1 else 5-j)*pi/10
            inset=b*(1-cos(a))
            sections.append((s*(h/2-b+b*sin(a)),w-2*inset,d-2*inset,r-inset))
    return casting(name,sections,mat,p,parent,rot,n=n)


def turn(name,p,profile,mat,parent=None,rot=ZERO,n=64,closed=False):
    return skin(name,[[(x,y,z) for x,y in circle(r,n)] for z,r in profile],
                mat,p,parent,rot,closed)


def wire(name,points,r,mat,parent=None,p=ZERO,rot=ZERO,taper=False):
    cu=bpy.data.curves.new('TALK_'+name,'CURVE')
    cu.dimensions='3D'
    cu.bevel_depth=r*MM
    cu.bevel_resolution=1
    cu.use_fill_caps=True
    spl=cu.splines.new('POLY')
    spl.points.add(len(points)-1)
    for i,(pt,v) in enumerate(zip(spl.points,points)):
        pt.co=(*[a*MM for a in v],1)
        if taper: pt.radius=.06+.94*sqrt(max(0,sin(pi*i/(len(points)-1))))
    cu.materials.append(mat)
    return part(name,cu,p,parent,rot)


def type_line(name,text,p,sz,mat,parent=None,rot=ZERO,bold=0):
    cu=bpy.data.curves.new('TALK_'+name,'FONT')
    cu.body=text
    cu.align_x=cu.align_y='CENTER'
    cu.size=sz*MM
    cu.extrude=.009*MM
    cu.offset=bold*MM
    cu.bevel_depth=.012*MM
    cu.bevel_resolution=2
    cu.space_character=1.12
    cu.materials.append(mat)
    return part(name,cu,p,parent,rot)


def paint(name,hx,rough,metal=0,spec=.5):
    m=bpy.data.materials.new('TALK_'+name)
    m.use_nodes=True
    m.diffuse_color=shared._rgba(hx)
    sh=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',m.diffuse_color),('Roughness',rough),
                ('Metallic',metal),('Specular IOR Level',spec)]:
        sh.inputs[k].default_value=v
    return m


class Finish:
    """Small material graph utilities. Positions on the part are in mm."""
    def __init__(self,mat):
        self.m=mat
        self.nt=mat.node_tree
        self.p=self.nt.nodes.get('Principled BSDF')
        self.y={}
        ob=self.node('TexCoord',-18).outputs['Object']
        self.xyz=self.vec('MULTIPLY',ob,(1000,1000,1000),-17)
        self.x,self.sy,self.z=self.node('SeparateXYZ',-16,{0:self.xyz}).outputs[:]
    def put(self,socket,val):
        if isinstance(val,bpy.types.NodeSocket):
            self.nt.links.new(val,socket)
        else:
            socket.default_value=val
    def out(self,key,val):
        self.put(self.p.inputs[key],val)
    def node(self,t,col,inputs=None):
        n=self.nt.nodes.new('ShaderNode'+t)
        n.location=(210*col,self.y.get(col,630))
        self.y[col]=n.location[1]-(510 if t=='TexNoise' else 290)
        if inputs:
            for k,v in inputs.items():
                self.put(n.inputs[k],v)
        return n
    def vec(self,op,a,b,c):
        n=self.node('VectorMath',c,{0:a})
        n.operation=op
        if b is not None: self.put(n.inputs['Scale' if op=='SCALE' else 1],b)
        return n.outputs[1 if op in ('LENGTH','DISTANCE','DOT_PRODUCT') else 0]
    def calc(self,op,a,b,c,d=None):
        n=self.node('Math',c,{0:a})
        n.operation=op
        if b is not None: self.put(n.inputs[1],b)
        if d is not None: self.put(n.inputs[2],d)
        return n.outputs[0]
    def scale(self,v,v1,v2,r1,r2,c,soft=False):
        n=self.node('MapRange',c,{0:v,1:v1,2:v2,3:r1,4:r2})
        n.clamp=True
        if soft: n.interpolation_type='SMOOTHSTEP'
        return n.outputs[0]
    def mix(self,f,a,b,c):
        n=self.node('MixRGB',c,{0:f,1:a,2:b})
        return n.outputs[0]
    def noise(self,c,scale,detail=3,xyz=None):
        n=self.node('TexNoise',c,{'Scale':scale,'Detail':detail,'Roughness':.588,
                                 'Vector':self.xyz if xyz is None else xyz})
        return n.outputs[0]
    def relief(self,value,strength,dist):
        bump=self.node('Bump',-2,{'Height':value,'Strength':strength,'Distance':dist*MM})
        self.out('Normal',bump.outputs[0])
    def lamp(self,v):
        # More red passes the filter when the wire is still cool. One
        # wire lights the printed surface and sends light to the shoulder.
        temp=self.node('Value',-4)
        timed(temp.outputs[0],'default_value',WARMUP,'Filament')
        tone=self.mix(temp.outputs[0],(1.63,.85,.34,1.),(1.,1.,1.,1.),-3)
        self.out('Emission Color',self.vec('MULTIPLY',v,tone,-1))
        timed(self.p.inputs['Emission Strength'],'default_value',
              [(f,GREEN*k) for f,k in LIGHT],'Filament')
        self.m.cycles.emission_sampling='NONE'
        return self.m


def ink_diffusion(f,light,body,grain):
    """A faint scattering fringe where the opal meets the ink. The filter
    and its raised print share one light source and one frame curve."""
    flag=f.node('Attribute',-16)
    flag.attribute_name='TALK_Ink'
    inside=flag.outputs['Fac']
    uv=f.node('Mapping',-15,{'Vector':f.xyz,'Scale':(1/26,1/26,1),
                             'Location':(.5,.5,0)}).outputs[0]
    mask=f.node('TexImage',-13,{'Vector':uv})
    mask.image=screen_edge()
    feather,loss,_=f.node('SeparateXYZ',-11,{0:mask.outputs[0]}).outputs[:]
    mill=f.noise(-12,5.7,2.4)
    # The pigment is thinner right where the screen lifts.
    density=f.scale(mill,.25,.74,.05,.435,-9)
    veil=f.calc('MULTIPLY_ADD',feather,density,-8,
                f.scale(grain,.35,.69,.0001,.0107,-10))
    veil=f.calc('ADD',veil,loss,-7)
    outside=f.scale(feather,0,1,1.,.58,-8)
    passage=f.mix(inside,outside,veil,-5)
    pigment=f.mix(f.scale(grain,.25,.76,.0,1.,-8),
                  shared._rgba('0C0D0D'),shared._rgba('242123'),-6)
    f.out('Base Color',f.mix(inside,body,pigment,-3))
    f.out('Specular IOR Level',f.scale(inside,0,1,.32,.146,-4))
    return f.vec('MULTIPLY',light,passage,-2)


def opal():
    """One diffusing core. The green plastic cuts more red in the thick margins.
    A soft offset falloff behind the mask suggests the one small incandescent.
    """
    f=Finish(paint('EMIT_Opal','628856',.385,0,.32))
    # Local datum of the insert is the plane of the printed legend.
    p=f.vec('MULTIPLY',f.xyz,(.93,1.,0),-16)
    bulb=f.vec('DISTANCE',p,(-1.64,.72,0),-15)
    ax=f.calc('ABSOLUTE',f.x,None,-15)
    ay=f.calc('ABSOLUTE',f.sy,None,-15)
    sd=f.calc('MAXIMUM',ax,ay,-14)
    # Small incipient shadows near the reflector wall.
    edge=f.scale(sd,10.53,11.52,0,1,-11,True)
    broad=f.noise(-13,.23)
    fg=f.noise(-13,3.85,2.5)
    opal=f.mix(fg,shared._rgba('223523'),shared._rgba('4D5E37'),-11)
    body=f.mix(edge,opal,shared._rgba('0E2717'),-7)
    centre=shared._rgba(shared.PHOSPHOR)
    phosphor=tuple(q*v for q,v in zip(centre,(1.00,1.93,.81,1)))
    # Oblique falloff of a miniature bulb behind opal, including the cosine
    # of the incidence angle. A narrow, warmer core gives way to the more
    # heavily filtered return from the edge of the cup. One source curve.
    radial=f.calc('MULTIPLY',bulb,bulb,-13)
    frac=f.calc('DIVIDE',30.15,f.calc('ADD',radial,30.15,-12),-11)
    hotspot=f.calc('POWER',frac,1.48,-10)
    lit=f.mix(hotspot,(.001,.067,.012,1),phosphor,-9)
    ring=f.scale(sd,7.68,10.97,1.,.64,-10,True)
    lit=f.vec('SCALE',lit,ring,-8)
    # The reflector cuts off most of the light on the sides, especially
    # at the corners. The lower lip of the filter pipes a narrow bright line.
    along=f.calc('MINIMUM',ax,ay,-13)
    corners=f.scale(along,.39,12.17,1.18,.223,-10,True)
    piping=f.scale(f.z,-1.95,-1.04,1.,0.,-11,True)
    wall=f.scale(f.z,-1.03,-.03,0.,1.,-11,True)
    side=f.mix(wall,(.002,.127,.019,1),(.012,.265,.034,1),-9)
    side=f.mix(piping,side,(.019,.362,.058,1),-8)
    margin=f.vec('SCALE',side,corners,-7)
    light=f.mix(edge,lit,margin,-7)
    grain=f.calc('ADD',f.scale(fg,.18,.78,-.38,.38,-9),f.scale(broad,.14,.82,.79,1.17,-8),-6)
    return f.lamp(ink_diffusion(f,f.vec('SCALE',light,grain,-4),body,fg))


def wiping():
    """Scratches left by hand wiping the acrylic.

    Draw a height field of ribbons in mm. Use pill-ended fans, several small
    arcs with a common direction and a few short isolated straight hairlines.
    A sparse single image keeps the cost of the shader independent of count.
    """
    import numpy as np
    N=WIPE_RES
    size=28.
    s=N/size
    rng=random.Random(SEED+94)
    mask=np.zeros((N,N),dtype=np.float32)
    def stroke(x,y,L,w,angle,k,amount):
        r=L*.74+5*w
        x=(x+size*.5)*s
        y=(y+size*.5)*s
        a=max(0,int(x-r*s)); b=min(N,int(x+r*s)+1)
        c=max(0,int(y-r*s)); d=min(N,int(y+r*s)+1)
        if a>=b or c>=d: return
        dx=(np.arange(a,b)[None,:]+.5-x)/s; dy=(np.arange(c,d)[:,None]+.5-y)/s
        t=(dx*cos(angle)+dy*sin(angle))/L
        r2=dx*sin(angle)-dy*cos(angle)-k*t*t
        value=np.exp(-(r2/w)**2-8.42*t*t)*amount
        mask[c:d,a:b]=np.maximum(mask[c:d,a:b],value)
    for j in range(WIPE_GROUPS):
        x=rng.uniform(-11,11)
        y=rng.uniform(-11,11)
        length=1.1+4.6*rng.random()**2
        angle=rng.gauss(.22,.175) if j%3 else rng.uniform(-2.2,2.2)
        sweeps=rng.randrange(1,7)
        bow=rng.uniform(-.04,.079)*length
        amount=rng.uniform(.08,.3)
        for k in range(sweeps):
            stroke(x+rng.gauss(0,.21),y+rng.gauss(0,.41),
                   length*rng.uniform(.61,1.14),rng.uniform(.021,.059),
                   angle+rng.gauss(0,.027),bow,amount*rng.uniform(.5,1.6))
    # Two light cross-grain marks near the outside, a smaller erratic one
    # in the upper field and a pair of short marks where the edge is nicked.
    for args in [(-8.42,-6.54,4.3,.035,.825,-.18,.508),
                 (-8.97,-6.58,2.4,.035,.799,-.091,.347),
                 (4.52,7.59,5.1,.031,-.204,.133,.47),
                 (-10.49,-10.31,3.51,.036,1.12,.067,.85),
                 (-10.21,-10.34,2.01,.031,.83,-.05,.68)]:
        stroke(*args)
    # A break and fine striae along the outer, frequently wiped lip.
    for x,y,theta in ((-7.72,-8.32,.982),(-9.33,5.74,1.27),(8.06,-8.37,.54)):
        for j in range(5):
            stroke(x+rng.gauss(0,.21),y+rng.gauss(0,.28),rng.uniform(1.42,4.2),
                   rng.uniform(.021,.068),theta+rng.gauss(.0,.043),
                   rng.uniform(-.34,.41),rng.uniform(.19,.66))
    # A nick left by a relamping tool is deep at the edge and feathers out
    # very quickly. Minute angular stress cracks run back to the same point.
    for x,y,l,w,angle,k,weight in (
            (-9.92,8.96,4.34,.054,-1.001,.729,.684),
            (-10.28,9.32,3.14,.033,-1.352,.871,.403),
            (8.72,-8.18,5.1,.047,.764,-.981,.75),
            (9.22,-7.89,2.87,.068,.692,-.48,.464),
            (-9.53,-5.81,5.11,.069,.211,-.62,.562)):
        stroke(x,y,l,w,angle,k,weight)
        for _ in range(rng.randint(1,4)):
            stroke(x+rng.gauss(.0,.21),y+rng.gauss(0,.19),l*rng.uniform(.41,.86),
                   w*.741,angle+rng.gauss(0,.134),k,weight*rng.uniform(.28,.52))
    return height_image('Wipe lines',mask)


def height_image(name,mask):
    # Store one or three scalar channels in non-colour space, packed in the shot.
    import numpy as np
    h,w=mask.shape[:2]
    image=bpy.data.images.new('TALK_'+name,width=w,height=h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    data=np.ones((h,w,4),dtype=np.float32)
    data[:,:,:3]=mask[:,:,None] if mask.ndim==2 else mask
    image.pixels.foreach_set(data.ravel())
    image.update()
    image.pack()
    return image


def wipe_map(f):
    uv=f.node('Mapping',-16,{'Vector':f.xyz,'Scale':(1/28,1/28,1/28),
                             'Location':(.5,.5,0.)}).outputs[0]
    n=f.node('TexImage',-14,{'Vector':uv})
    n.image=wiping()
    return n.outputs[0]


def acrylic():
    """The moulding is slightly amber from use. Both the rolled margin and
    polished reading window bend rays by the same amount. Suppress the
    double reflection of two surfaces in contact with the lamp diffuser.
    """
    f=Finish(paint('Honey clear','F8F4DE',.10))
    f.out('Transmission Weight',1.)
    f.out('IOR',1.481)
    marks=photograph(f,'Polish',69,(.275,.55),-16,-.14)
    thumb=photograph(f,'Latent prints',123,(.706,.391),-16,-.44)
    centre=f.vec('DISTANCE',f.xyz,(-8.95,6.20,0),-14)
    cover=f.scale(centre,1.52,6.16,1.,.0,-12,True)
    front=f.scale(f.z,-.83,-.24,0.,1.,-10,True)
    touch=f.calc('MULTIPLY',cover,front,-9)
    print_mask=f.calc('MULTIPLY',touch,f.scale(thumb,.139,.58,0.,1.,-9),-8)
    chip=f.node('Attribute',-12)
    chip.attribute_name='TALK_LensBruise'
    frost=chip.outputs['Fac']
    local=f.calc('ADD',f.scale(marks,.15,.78,-.039,.087,-10),
                 f.scale(print_mask,0,1,0,.17,-9),-9)
    polish=f.calc('ADD',local,f.scale(f.noise(-13,.79),.13,.84,.054,.142,-8),-5)
    lines=f.calc('MULTIPLY',wipe_map(f),front,-9)
    polish=f.calc('MULTIPLY_ADD',lines,.33,-4,polish)
    polish=f.calc('MULTIPLY_ADD',frost,.46,-4,polish)
    texture=f.calc('MULTIPLY_ADD',lines,-2.1,-7,marks)
    texture=f.calc('MULTIPLY_ADD',print_mask,.33,-6,texture)
    f.relief(texture,.54,.026)
    f.out('Roughness',polish)
    ax=f.calc('ABSOLUTE',f.x,None,-15)
    ay=f.calc('ABSOLUTE',f.sy,None,-15)
    sd=f.calc('MAXIMUM',ax,ay,-14)
    edge=f.scale(sd,10.35,12.38,0.,1,-11,True)
    tint=f.mix(edge,(.999,.994,.971,1),(.87,.932,.574,1),-5)
    tint=f.mix(f.scale(lines,.0,.61,0,.97,-6),tint,(.283,.338,.274,1),-4)
    tint=f.mix(print_mask,tint,(.629,.632,.559,1),-4)
    tint=f.mix(frost,tint,(.88,.818,.68,1),-3)
    f.out('Base Color',tint)
    glass=f.node('BsdfRefraction',0,{'Color':tint,'IOR':1.481,'Roughness':polish})
    f.put(glass.inputs['Normal'],f.p.inputs['Normal'].links[0].from_socket)
    # Reflect the room on the outside only in the reading area. Otherwise
    # we get two reflections from the closely spaced optical surfaces.
    coat=f.calc('MULTIPLY',front,f.scale(print_mask,.02,.63,.143,.72,-8),-6)
    coat=f.calc('MULTIPLY_ADD',lines,1.19,-5,coat)
    reflect=f.calc('MAXIMUM',edge,coat,-3)
    mix=f.node('MixShader',2,{0:reflect,1:glass.outputs[0],2:f.p.outputs[0]})
    shadow=f.node('LightPath',1).outputs['Is Shadow Ray']
    tr=f.node('BsdfTransparent',2,{'Color':(.92,.97,.88,1)})
    mix=f.node('MixShader',3,{0:shadow,1:mix.outputs[0],2:tr.outputs[0]})
    out=f.nt.nodes.get('Material Output')
    out.location=(900,40)
    f.put(out.inputs['Surface'],mix.outputs[0])
    return f.m


def photograph(f, name, width, offset, col, rotate=0):
    """Scalar imperfections only. Tangible scales, UV derived in the part's frame."""
    path,channel=MAPS[name]
    label='TALK_'+name
    photo=bpy.data.images.get(label)
    if photo is None:
        photo=bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/'+path+'/'+channel+'.jpg',
                                   check_existing=False)
        photo.name=label
        photo.colorspace_settings.name='Non-Color'
        photo.pack()
    sc=1/width
    uv=f.node('Mapping',col,{'Vector':f.xyz,'Scale':(sc,sc,sc),'Rotation':(0,0,rotate),
                            'Location':(*offset,.21)}).outputs[0]
    im=f.node('TexImage',col+2,{'Vector':uv})
    im.image=photo
    im.projection='BOX'
    im.projection_blend=.18
    return im.outputs['Color']


def enamel_marks(f):
    """Ground paint picked up by the cord, shirt cuffs and tools. Two
    scales in every stroke. A much broader shiny trail survives beside the
    broken scratch itself. The three fields are packed once for both plates."""
    import numpy as np
    rng=random.Random(SEED+408)
    x0,y0=-146,-71
    ppm=12
    W,H=ppm*246,ppm*108
    channels=np.zeros((H,W,3),np.float32)
    def stroke(x,y,theta,length,bow,width,depth):
        dx,dy=length*cos(theta),length*sin(theta)
        R=width*9+abs(bow)+.63
        l=max(0,int(ppm*(x-x0+min(0,dx)-R)))
        r=min(W,int(ppm*(x-x0+max(0,dx)+R)))
        a=max(0,int(ppm*(y-y0+min(0,dy)-R)))
        b=min(H,int(ppm*(y-y0+max(0,dy)+R)))
        if l>=r or a>=b: return
        u=(np.arange(l,r,dtype=np.float32)[None,:]+.5)/ppm+x0-x
        v=(np.arange(a,b,dtype=np.float32)[:,None]+.5)/ppm+y0-y
        t=(u*dx+v*dy)/(length*length)
        k=(v*dx-u*dy)/length
        # Wandering cut, with a kink where a hard speck turns.
        def rnd(n,low,high):
            return np.interp(t,np.linspace(0,1,n),[rng.uniform(low,high) for _ in range(n)])
        k-=bow*4*t*(1-t)+rnd(7,-.09,.09)+rnd(34,-.024,.024)
        taper=(np.clip(t*(1-t)*5.,0.,1.))**.51
        w=width*rnd(22,.67,1.37)
        pressed=taper*depth*rnd(9,.34,1.15)
        cut=np.exp(-(k/w)**2)*pressed*rnd(72,.11,1.08)
        lip=np.exp(-((k+.9*w)/w)**2)*pressed*rnd(141,.01,.92)
        rub=np.exp(-((k-.72*w)/(3.9*w))**2)*pressed
        patch=channels[a:b,l:r]
        for i,val in enumerate((cut,lip,rub)):
            np.maximum(patch[:,:,i],val,out=patch[:,:,i])
    # Short slipped tools at the removable cover. Wiping stops at the foot.
    for args in [(-40.05,-22.87,1.177,5.7,-.29,.083,.871),
                 (-39.97,-22.77,1.113,4.4,-.012,.041,.61),
                 (-33.1,-11.51,.18,11.01,.18,.062,.9),
                 (-31.2,-11.41,.18,5.88,.079,.044,.49),
                 (56.69,-26.81,-.551,5.8,.13,.061,.55),
                 (-14.7,-25.66,.363,8.3,.123,.054,.41)]:
        stroke(*args)
    # Scattered scores and the light trails alongside them, with a few
    # parallel pairs. Keep the editor's landing area outside the pattern.
    for j in range(45):
        if j<15:
            x,y=rng.uniform(-127,-63),rng.uniform(-5,29)
            bearing=rng.gauss(-.006,.55)
            depth=rng.uniform(.26,.66)
        elif j<32:
            x,y=rng.uniform(-35,-23),rng.uniform(-25,16)
            bearing=rng.gauss(.0,1.3)
            depth=rng.uniform(.35,.93)
        else:
            x,y=rng.uniform(-26,47),rng.uniform(-42,-14)
            bearing=rng.gauss(-.2,.74)
            depth=rng.uniform(.25,.87)
        length=rng.uniform(5,21) if j%4 else rng.uniform(20,29)
        bow=rng.uniform(-.042,.056)*length
        width=rng.uniform(.039,.077)
        weight=(.89 if j<15 else .73 if j<32 else .64)
        if j>=15: length=5+.46*(length-5)
        # Two scores near the small replacement screw would read as a
        # letter if they met. Keep them shorter and offset their start.
        if j in (20,21):
            x-=2.44
            y-=2.28
            length*=.64
            bearing+=.47
        if j==22: weight*=.36
        stroke(x,y,bearing,length,bow,width,depth*weight)
        if j%6==3:
            stroke(x+.27,y+.49,bearing+.024,length*.86,bow*.7,.05,depth*.53*weight)
    # A nearly wiped away paper-cup print near the hand-set cord. Only
    # short bits of the foot survive in the rub and the enamel colour.
    # Use the same three fields to leave ridges on two sides of the trace.
    l,r,a,b=map(int,((9.5)*ppm,77*ppm,37*ppm,101*ppm))
    u=(np.arange(l,r,dtype=np.float32)[None,:]+.5)/ppm+x0+103.7
    v=(np.arange(a,b,dtype=np.float32)[:,None]+.5)/ppm+y0+1.47
    t=np.arctan2(v,u)
    rad=np.sqrt(u*u+v*v*1.034)
    def broken(n):
        return np.interp(t,np.linspace(-pi,pi,n),[rng.random() for _ in range(n)])
    d=rad-26.85-.22*np.sin(t*4.)-.53*broken(70)-.119*broken(760)
    width=.4+1.21*broken(23)+.3*broken(153)
    sections=np.clip(.65+.65*np.cos(3.*t-.68)+.6*broken(17)-.59,.0,1.)
    sections*=broken(62)*.69+.54*broken(183)
    sections*=np.clip(1.09-1.04*np.sin(t),.24,1.)
    trace=np.exp(-((d+.03)/width)**2)*sections
    outer=np.exp(-((d-.62)/(.17*width))**2)*sections
    inner=np.exp(-((d+.45)/(.54*width))**2)*sections
    patch=channels[a:b,l:r]
    patch[:,:,1]+=trace*.094+outer*.131+inner*.036
    patch[:,:,2]+=trace*.089+outer*.18
    patch[:,:,0]+=inner*.278
    # Ragged, short parallel drags at right angles to the old sweep of the
    # cable, clear of the quiet lower apron. Lifted specks at their ends.
    for trail in ((-94.1,-22.9,.707,9.1,-.563,.073,.45),
                  (-94.24,-22.84,.729,6.9,-.367,.052,.565),
                  (-75.,-3.3,.975,10.31,-.61,.103,.69),
                  (-67.4,-19.5,.535,11.7,.947,.092,.477),
                  (-66.9,-18.9,.545,11.61,.86,.064,.353),
                  (-55.7,-6.4,-1.684,3.83,.38,.067,.319)):
        stroke(*trail)
    uv=f.node('Mapping',-16,{'Vector':f.xyz,'Scale':(ppm/W,ppm/H,1.),
                             'Location':(-x0*ppm/W,-y0*ppm/H,0.)}).outputs[0]
    n=f.node('TexImage',-14,{'Vector':uv})
    n.image=height_image('Contact trails',channels)
    n.extension='CLIP'
    return f.node('SeparateXYZ',-11,{0:n.outputs[0]}).outputs[:]


def enamel():
    f=Finish(paint('Wrinkle enamel','252528',.53,0,.266))
    # Old paint with 0.3 mm orange peel. Softer across the heel of the palm.
    rub=f.vec('MULTIPLY',f.vec('ADD',f.xyz,(-43,33,-26),-15),(.51,1.11,0),-14)
    dist=f.vec('LENGTH',rub,None,-13)
    heel=f.scale(dist,2,57,.61,0,-11,True)
    # This broad diagonal is where the old cable sweeps the back edge.
    trail=f.vec('ADD',f.xyz,(86,-17,-26),-15)
    trail=f.node('Mapping',-14,{'Vector':trail,'Rotation':(0,0,-.366)}).outputs[0]
    trail=f.vec('MULTIPLY',trail,(.263,1.07,1.),-13)
    sweep=f.scale(f.vec('LENGTH',trail,None,-12),1.,14.,.68,0.,-11,True)
    rubbed=f.calc('MAXIMUM',heel,sweep,-10)
    marks=photograph(f,'Wipe',108,(.316,.348),-15,.315)
    age=photograph(f,'Polish',142,(.74,.41),-14,-.19)
    peel=f.noise(-12,3.68,2.48)
    slow=f.noise(-12,.137)
    mottling=f.calc('ADD',f.scale(age,.19,.74,-.132,.138,-9),
                    f.scale(slow,.2,.74,-.037,.031,-8),-7)
    nick,lip,sheen=enamel_marks(f)
    # The cloth misses the last fraction of a millimetre beside the seal.
    # Distance to the rolled foot, with a broken, feathered outside edge.
    v=f.vec('ABSOLUTE',f.xyz,None,-15)
    v=f.vec('SUBTRACT',v,(14.82,14.82,H),-14)
    foot=f.vec('LENGTH',f.vec('MAXIMUM',v,(0,0,0),-13),None,-12)
    fine=f.noise(-13,6.17,2.1)
    dist=f.calc('ADD',foot,f.scale(peel,.23,.7,-.42,.49,-10),-9)
    edge=f.scale(dist,4.22,5.204,.738,0,-8,True)
    edge=f.calc('MULTIPLY',edge,f.scale(slow,.33,.642,.04,1.,-8,True),-7)
    residue=f.calc('MULTIPLY',edge,f.scale(fine,.368,.724,.0,.84,-8),-6)
    # Wiping leaves a band 1–14 mm outside the rubber. It narrows under
    # the lever. Mottling breaks the transition. No generic glossy puddles.
    clear=f.scale(dist,5.,9.,0.,1.,-8,True)
    far=f.scale(dist,10.,22.,1.,0.,-8,True)
    band=f.calc('MULTIPLY',clear,far,-7)
    band=f.calc('MULTIPLY',band,f.scale(slow,.186,.84,.24,.91,-9),-6)
    smooth=f.calc('MAXIMUM',rubbed,band,-5)
    rough=f.calc('ADD',f.scale(marks,.02,.42,-.016,.044,-10),
                 f.scale(smooth,0,1,.592,.403,-8),-6)
    satin=f.calc('ADD',rough,mottling,-4)
    satin=f.calc('ADD',satin,f.scale(peel,.327,.66,-.042,.056,-5),-4)
    satin=f.calc('MULTIPLY_ADD',sheen,-.254,-3,satin)
    satin=f.calc('MULTIPLY_ADD',nick,.35,-3,satin)
    # Different batches of charcoal. A little warmer in the fixed panel,
    # with different sheen. Keep the bare area beside the key low in contrast.
    lid=f.node('Attribute',-10)
    lid.attribute_name='TALK_Cover'
    panel=lid.outputs['Fac']
    satin=f.calc('MULTIPLY_ADD',panel,-.025,-2,satin)
    f.out('Roughness',f.calc('MULTIPLY_ADD',residue,.29,-2,satin))
    body=f.mix(f.calc('ADD',f.scale(marks,0,.58,.0,.22,-9),
               f.scale(peel,.26,.756,.034,.86,-7),-6),
               shared._rgba(shared.CARBON),shared._rgba('403F3C'),-5)
    light=f.scale(age,.21,.57,.78,1.16,-6)
    body=f.vec('SCALE',body,light,-4)
    body=f.vec('MULTIPLY',body,f.mix(panel,(1.045,.976,.929,1),(.872,.93,.98,1),-4),-3)
    body=f.mix(nick,body,shared._rgba('100E0E'),-3)
    body=f.mix(lip,body,shared._rgba('8D806F'),-2)
    f.out('Base Color',f.mix(residue,body,shared._rgba('716A5A'),-1))
    relief=f.calc('ADD',f.calc('MULTIPLY',peel,f.scale(smooth,0,1,1,.57,-8),-7),
                  f.calc('MULTIPLY',age,.414,-7),-6)
    relief=f.calc('MULTIPLY_ADD',nick,-.917,-4,relief)
    f.relief(f.calc('MULTIPLY_ADD',residue,.995,-4,relief),.55,.044)
    return f.m


def bezel():
    """Blackened cast metal, rubbed bright where the hand passes over the
    forward shoulder. Polishing is broken by the tooth of the casting."""
    f=Finish(paint('Well shoulder','484B4A',.38,.63))
    thumb=f.vec('DISTANCE',f.xyz,(-10.4,-17.61,29.24),-14)
    shoulder=f.calc('ABSOLUTE',f.calc('SUBTRACT',f.z,29.472,-15),None,-14)
    heat=f.scale(thumb,1.1,16,1,.146,-12,True)
    edge=f.scale(shoulder,.069,.517,1.,0.,-12,True)
    skin=f.calc('MULTIPLY',heat,edge,-10)
    strike=f.node('Attribute',-12)
    strike.attribute_name='TALK_Impact'
    skin=f.calc('MULTIPLY_ADD',strike.outputs['Fac'],.79,-9,skin)
    grooves=f.noise(-13,2.36,3.75)
    coarse=f.noise(-13,.463)
    flat=f.vec('MULTIPLY',f.xyz,(.18,1.22,1.8),-15)
    file=f.noise(-13,4.32,2.4,flat)
    pits=f.calc('ADD',f.scale(grooves,.23,.73,-.36,.36,-10),
                f.scale(coarse,.18,.81,-.55,.55,-10),-9)
    wear=f.scale(f.calc('ADD',skin,pits,-8),.837,1.13,0,.733,-7,True)
    under=f.mix(coarse,shared._rgba('232629'),shared._rgba('494847'),-6)
    bare=f.mix(file,shared._rgba('696761'),shared._rgba('B2AD9F'),-6)
    f.out('Base Color',f.mix(wear,under,bare,-4))
    f.out('Metallic',f.scale(wear,0,1,.612,.924,-4))
    satin=f.scale(wear,0,1,.428,.31,-5)
    f.out('Roughness',f.calc('ADD',satin,f.scale(pits,-.66,.63,-.162,.162,-5),-3))
    tooth=f.calc('MULTIPLY_ADD',file,.535,-8,grooves)
    f.relief(f.calc('MULTIPLY_ADD',wear,-.784,-6,tooth),.478,.052)
    return f.m


def grip_scuffs(f):
    """The slipped driver and a double scratch in the rubbing area. The
    bottom of the cut is dark. Only the fractured edges whiten. Finer marks
    further down the bar disturb the reflection without cutting the resin."""
    import numpy as np
    N=SCUFF_RES
    left,span=20,48
    s=N/span
    marks=np.zeros((N//2,N,3),np.float32)
    rng=random.Random(SEED+156)
    def cut(x,y,dx,dy,wide,bend,deep,fine=False):
        length=sqrt(dx*dx+dy*dy)
        r=.32+abs(bend)
        a=max(0,int(s*(x-left-r)))
        b=min(N,int(s*(x-left+dx+r)))
        c=max(0,int(s*(y+min(dy,0)+12-r)))
        e=min(N//2,int(s*(y+max(dy,0)+12+r)))
        if a>=b or c>=e: return
        u=(np.arange(a,b)[None,:]+.5)/s+left-x
        v=(np.arange(c,e)[:,None]+.5)/s-12-y
        t=(u*dx+v*dy)/(length*length)
        k=(v*dx-u*dy)/length
        k-=bend*4*t*(1.-t)+.018*np.sin(t*12.6)+.006*np.sin(t*36.)
        def variation(size,lo,hi):
            return np.interp(t,np.linspace(0,1,size),[rng.uniform(lo,hi) for _ in range(size)])
        taper=np.clip(4.1*t*(1-t),0,1)**.56
        width=wide*(.57+.43*taper)*variation(13,.48,1.14)
        depth=deep*variation(31,.31,1.)*taper
        gouge=depth*np.exp(-(k/width)**2)
        patch=marks[c:e,a:b]
        if fine:
            patch[:,:,2]=np.maximum(patch[:,:,2],gouge)
        else:
            lip=depth*np.exp(-((k-width*.92)/(.72*width))**2)
            patch[:,:,0]=np.maximum(patch[:,:,0],gouge)
            patch[:,:,1]=np.maximum(patch[:,:,1],lip*variation(65,.012,1.34))
    for j,args in enumerate(SCUFFS):
        cut(*args,(.074,.046,.035)[j],(-.143,.214,.089)[j],(1.,.91,.72)[j])
    # Steeper, shallow grazes at the lip of the thumb polish.
    cut(35.7,-6.92,2.16,1.59,.047,.036,.71)
    cut(35.86,-6.85,1.62,1.21,.038,.043,.38)
    for j in range(BAR_HAIRLINES):
        x=rng.gauss(39.,7.7)
        y=rng.gauss(-2.2,4.7)
        dx=rng.uniform(.4,3.64)
        dy=dx*rng.gauss(.32 if j%3 else -.6,.23)
        cut(x,y,dx,dy,rng.uniform(.019,.041),rng.uniform(-.11,.12),rng.uniform(.09,.55),True)
    offset=(((B+A+6.2)*.5-left)/span,.5,0)
    uv=f.node('Mapping',-16,{'Vector':f.xyz,'Scale':(1/span,2/span,1),
                             'Location':offset}).outputs[0]
    n=f.node('TexImage',-14,{'Vector':uv})
    n.image=height_image('Bar scuffs',marks)
    n.extension='CLIP'
    top=f.scale(f.z,3.24,4.,0,1,-12)
    return f.node('SeparateXYZ',-10,{0:f.vec('SCALE',n.outputs[0],top,-11)}).outputs[:]


def moulded():
    """Black phenolic bar, rubbed satin at the front. A thumb repeatedly
    sweeps the same small diagonal field on the upper surface."""
    f=Finish(paint('Moulded phenolic','242427',.34,0,.327))
    f.out('Specular Tint',(.957,.83,.707,1.))
    marks=photograph(f,'Polish',122,(.37,.32),-15,.047)
    ridges=photograph(f,'Latent prints',108,(.384,.375),-15,-.25)
    # This part has a centred local origin.
    contact=f.vec('ADD',f.xyz,((B+A+6.2)*.5-44.,.61,-4.),-15)
    contact=f.vec('MULTIPLY',contact,(.58,.93,1.25),-14)
    contact=f.vec('LENGTH',contact,None,-12)
    micro=f.noise(-13,2.83)
    haze=f.noise(-13,.245)
    pressure=f.scale(f.calc('ADD',contact,f.scale(haze,.15,.81,0,5.6,-11),-10),4,19,1,0,-9,True)
    # A warmer fibrous grain shows through where the polished skin of the
    # phenolic has been knocked back, especially on the rounded shoulder.
    flow=f.vec('MULTIPLY',f.xyz,(.29,1.14,1.25),-14)
    streak=f.noise(-13,2.3,3.2,flow)
    edge=f.scale(f.z,4.,3.06,0,1,-10,True)
    pores=f.scale(f.calc('MULTIPLY_ADD',micro,.575,-11,streak),.891,1.116,0.,1.,-10,True)
    flaw=f.node('Attribute',-12)
    flaw.attribute_name='TALK_BarEdge'
    chip=flaw.outputs['Fac']
    dull=f.calc('MULTIPLY',edge,pores,-9)
    dull=f.calc('MAXIMUM',f.calc('MULTIPLY',chip,.64,-9),dull,-8)
    rough=f.calc('ADD',f.scale(pressure,0,1,.482,.174,-8),
                 f.scale(ridges,0,.52,0,.22,-8),-6)
    scatter=f.calc('ADD',f.scale(micro,.09,.84,-.069,.082,-9),
                   f.scale(marks,.17,.84,-.242,.218,-8),-6)
    groove,lip,rub=grip_scuffs(f)
    scuff=f.calc('MULTIPLY_ADD',rub,.34,-8,groove)
    satin=f.calc('ADD',rough,scatter,-5)
    satin=f.calc('MULTIPLY_ADD',dull,.28,-4,satin)
    f.out('Roughness',f.calc('MULTIPLY_ADD',scuff,.43,-3,satin))
    bakelite=f.mix(f.scale(marks,.21,.58,0,1,-8),shared._rgba('121011'),shared._rgba('37302B'),-7)
    face=f.mix(f.scale(pressure,0,1,0,.61,-7),bakelite,shared._rgba('121114'),-6)
    face=f.mix(dull,face,shared._rgba('49392C'),-5)
    face=f.mix(chip,face,f.mix(micro,shared._rgba('271C19'),shared._rgba('524130'),-5),-4)
    face=f.mix(groove,face,shared._rgba('100F0C'),-4)
    f.out('Base Color',f.mix(lip,face,shared._rgba('A8937A'),-3))
    grooves=f.calc('MULTIPLY_ADD',marks,.64,-9,d=micro)
    grooves=f.calc('MULTIPLY_ADD',dull,-1.4,-8,grooves)
    relief=f.calc('MULTIPLY_ADD',scuff,-4.71,-6,grooves)
    relief=f.calc('MULTIPLY_ADD',lip,1.44,-4,relief)
    f.relief(relief,.46,.018)
    return f.m


def slide_material():
    """A moulded dark resin slide with two main areas of wear. The guide
    leaves vertical tracks in the lower field. At the two catches a blade
    slips under the tang and marks the lip, especially on the left."""
    f=Finish(paint('Ebonite slide','272322',.35,0.,.46))
    draw=f.vec('MULTIPLY',f.xyz,(2.93,1.,.139),-15)
    tracks=f.noise(-13,3.43,2.5,draw)
    granules=f.noise(-13,5.6,2.2)
    flank=f.calc('ABSOLUTE',f.x,None,-15)
    side=f.scale(flank,7.4,11.46,0.,1.,-13,True)
    band=f.scale(f.z,32.83,33.69,1.,0.,-13,True)
    wall=f.calc('MULTIPLY_ADD',side,.63,-12,.37)
    wear=f.calc('MULTIPLY',wall,band,-11)
    track=f.scale(tracks,.447,.734,0.,1.,-10,True)
    rubbed=f.calc('MULTIPLY',wear,track,-9)
    chip=f.vec('DISTANCE',f.xyz,(-8.62,-12.78,34.83),-14)
    heat=f.scale(chip,.25,1.72,1.,0.,-12,True)
    pry=f.scale(f.calc('MULTIPLY_ADD',granules,.78,-11,tracks),.96,1.29,0.,1.,-10,True)
    blemish=f.calc('MULTIPLY',pry,heat,-9)
    bare=f.calc('MULTIPLY_ADD',rubbed,.52,-8,blemish)
    body=f.mix(f.noise(-12,1.27,2.71),shared._rgba('171714'),shared._rgba('3D3630'),-7)
    f.out('Base Color',f.mix(bare,body,shared._rgba('79664F'),-5))
    sheen=f.scale(granules,.26,.73,.262,.51,-7)
    f.out('Roughness',f.calc('MULTIPLY_ADD',rubbed,-.126,-5,sheen))
    height=f.calc('MULTIPLY_ADD',bare,-1.81,-7,granules)
    f.relief(height,.56,.036)
    return f.m


def rolled_eye():
    """Darkened steel over a bronze bearing. Traces of two pressing tools
    and slight circumferential score in the turned ends. Local Z is the pin."""
    f=Finish(paint('Turned and blued','444744',.38,.71))
    end=f.calc('ABSOLUTE',f.z,None,-15)
    draw=f.vec('MULTIPLY',f.xyz,(.28,.32,2.19),-15)
    turn=f.noise(-13,3.1,3.4,draw)
    mill=f.noise(-13,4.42,2.3)
    oxide=f.noise(-13,1.65,2.8)
    raw=f.scale(end,3.82,4.91,0.,1.,-12,True)
    # Raised outer edges and a diagonal stripe from the folded blade.
    u=f.calc('MULTIPLY_ADD',f.x,.13,-14,f.z)
    stripe=f.calc('ABSOLUTE',f.calc('ADD',u,-2.74,-13),None,-12)
    burnish=f.scale(stripe,.05,.73,.711,0.,-10,True)
    pressure=f.calc('ADD',raw,burnish,-9)
    variation=f.calc('ADD',f.scale(turn,.24,.724,-.57,.61,-10),
                     f.scale(oxide,.26,.728,-.37,.39,-10),-9)
    dry=f.scale(f.calc('ADD',pressure,variation,-8),.33,1.123,0.,1.,-7,True)
    body=f.mix(oxide,shared._rgba('201F1D'),shared._rgba('575A5A'),-8)
    steel=f.mix(turn,shared._rgba('826D4B'),shared._rgba('CCBE93'),-8)
    f.out('Base Color',f.mix(dry,body,steel,-4))
    f.out('Metallic',f.scale(dry,0.,1.,.71,.89,-4))
    tooth=f.calc('MULTIPLY_ADD',mill,.36,-9,turn)
    sat=f.scale(tooth,.34,.96,-.134,.168,-7)
    polish=f.scale(dry,0.,1.,.398,.282,-7)
    f.out('Roughness',f.calc('ADD',polish,sat,-4))
    f.relief(f.calc('MULTIPLY_ADD',dry,-.73,-4,tooth),.48,.053)
    return f.m


def pressed_ears():
    """Sheared cheeks. Older dark oxide against a fine fringe of bevel
    burnished by a circling peen on the near face only."""
    f=Finish(paint('Stamped cheek','524D43',.344,.71))
    flat=f.vec('MULTIPLY',f.xyz,(1.,1.,0),-15)
    r=f.vec('LENGTH',flat,None,-13)
    face=f.scale(f.z,.78,1.,0.,1.,-12)
    rim=f.scale(r,1.76,2.124,1.,0.,-12,True)
    ring=f.calc('MULTIPLY',face,rim,-10)
    crest=f.scale(f.sy,1.75,2.396,0.,1.,-11,True)
    edge=f.scale(f.calc('ABSOLUTE',f.z,None,-13),.69,1.,.08,.96,-11,True)
    wear=f.calc('MULTIPLY_ADD',crest,edge,-9,ring)
    pits=f.noise(-13,4.,3.7)
    co=f.noise(-12,1.463,3.)
    scuff=f.calc('ADD',f.scale(pits,.238,.727,-.37,.38,-10),
                 f.scale(co,.3,.72,-.42,.41,-10),-9)
    patch=f.scale(f.calc('ADD',wear,scuff,-8),.46,1.2,0.,1.,-6,True)
    dark=f.mix(co,shared._rgba('201E1E'),shared._rgba('524A45'),-6)
    f.out('Base Color',f.mix(patch,dark,shared._rgba('B0996C'),-4))
    sheen=f.scale(patch,0.,1.,.399,.279,-5)
    f.out('Roughness',f.calc('MULTIPLY_ADD',scuff,.19,-4,sheen))
    f.relief(f.calc('MULTIPLY_ADD',patch,-.73,-4,pits),.41,.047)
    return f.m


def blued_steel(newer=False):
    """Fine turning rings and breaks in the oxide on the bit's bearing edges.
    Each half-head is in its own frame with the slot along its local X."""
    f=Finish(paint('Phosphate repair head' if newer else 'Blued screw','434347',.325,.88))
    blank=f.vec('MULTIPLY',f.xyz,(1,1,0),-15)
    radius=f.vec('LENGTH',blank,None,-13)
    turning=f.calc('SINE',f.calc('MULTIPLY',radius,29.3 if newer else 39.6,-12),None,-11)
    pit=f.noise(-13,4.9,2.6)
    temper=f.noise(-13,1.37,3.1)
    edge=f.scale(f.sy,.311,.583,1.,0.,-11,True)
    cut=f.scale(f.x,-.48,-1.48,0,1,-11,True)
    mark=f.calc('MULTIPLY',edge,cut,-10)
    rim=f.scale(radius,1.84,2.115,0,.58,-9,True)
    exposed=f.calc('ADD',mark,rim,-8)
    wear=f.calc('ADD',exposed,f.scale(pit,.12,.8,-.39,.52,-10),-7)
    wear=f.scale(wear,.35,1.17,0.,1.,-6,True)
    scale=f.mix(f.scale(temper,.24,.68,.0,1.,-8),
                shared._rgba('28282B'),shared._rgba('56544E'),-7)
    if newer:
        scale=f.mix(f.scale(temper,.31,.786,0.,1.,-8),
                    shared._rgba('474039'),shared._rgba('797871'),-7)
        f.out('Metallic',.69)
    f.out('Base Color',f.mix(wear,scale,shared._rgba('B4A994'),-4))
    tooth=f.calc('MULTIPLY_ADD',turning,.209,-8,pit)
    satin=f.calc('ADD',f.scale(tooth,.14,.821,-.152,.188,-8),
                 f.scale(wear,.0,1.,.344,.224,-7),-5)
    if newer:
        satin=f.calc('ADD',satin,.091,-4)
    f.out('Roughness',satin)
    f.relief(f.calc('MULTIPLY_ADD',wear,-.79,-4,tooth),.41,.042)
    return f.m


def stock(name,hx,rough,metal=0,spec=.45,grain=2.2,dist=.014,spread=.105,
          age=.24,draw=None):
    """Grain on small parts. A draw vector stretches it in the feed direction."""
    f=Finish(paint(name,hx,rough,metal,spec))
    p=f.vec('MULTIPLY',f.xyz,draw,-15) if draw else f.xyz
    grain1=f.noise(-13,grain,2.5,p)
    age1=f.noise(-13,.71,3.2)
    shift=f.scale(grain1,.12,.83,-spread,spread,-11)
    patch=f.scale(age1,.13,.81,rough-spread*.63,rough+spread*.69,-8)
    f.out('Roughness',f.calc('ADD',shift,patch,-5))
    col=shared._rgba(hx)
    f.out('Base Color',f.vec('SCALE',col[:3],f.scale(age1,.2,.79,1-age,1+age,-7),-4))
    f.relief(grain1,.38,dist)
    return f.m


def throw_light():
    """Line of light re-radiated through the operator-side wall of the lens.
    The visible glass and seated diffuser are not sampled as lamps."""
    data=bpy.data.lights.new('TALK_LAMP_Spill','AREA')
    data.shape='RECTANGLE'
    data.size=.0217
    data.size_y=.00215
    timed(data,'color',[(f,(.084-.036*k,.85+.15*k,.039+.07*k)) for f,k in WARMUP],
          'Rim bounce')
    data.cycles.max_bounces=1
    timed(data,'energy',[(f,k*WATTS) for f,k in LIGHT],'Rim bounce')
    part('LAMP_Spill',data,(0,-13.33,TOP-2.87),SLIDE,(.133,0,0))


def surfaces():
    return dict(panel=enamel(),
                side=paint('Under enamel',shared.CARBON,.48),
                seam=stock('Black joint','191717',.53,grain=4.9,dist=.013),
                bezel=bezel(),eye=rolled_eye(),ear=pressed_ears(),
                shim=stock('Shim brass','B38449',.294,.822,grain=3.3,spread=.17,
                           dist=.033,age=.42,draw=(1.1,1.1,.31)),
                pin=stock('Swaged nickel','C8BDA6',.324,.84,grain=3.7,dist=.038,
                           spread=.18,age=.37,draw=(.85,1.44,.59)),
                metal=stock('Satin manganese','545654',.36,.65,grain=3.,dist=.018,spread=.142),
                sleeve=stock('Burnished sliding face','888984',.299,.91,draw=(.15,3.9,.23)),
                bronze=stock('Thrust bronze','806740',.34,.81,grain=4),
                link=stock('Brushed tang','55534C',.412,.733,grain=2.1,dist=.022,draw=(.32,1.79,.3)),
                old=stock('Smoked plate','343330',.447,.68,grain=3.7,dist=.024,draw=(.32,1.47,.3)),
                slot=blued_steel(),
                fastener=stock('Black oxide','302E2C',.448,.58,grain=4.2,dist=.032,
                               age=.49,spread=.168,draw=(.48,1.57,.61)),
                renew=blued_steel(True),
                nickel=stock('Nickel',shared.DURAL,.253,.93,dist=.009,draw=(.14,3.24,.49)),
                used=paint('Blackened slot','65645E',.41,.82),
                rubber=stock('Rubber','232220',.589,dist=.069,grain=3.8,spread=.161,age=.46),
                slide=slide_material(),
                catch=stock('Bent clips','938879',.371,.72,grain=3.77,dist=.035,
                            spread=.16,age=.57,draw=(.31,.8,1.7)),
                black=stock('Key body','232120',.341,0,.39,dist=.013,draw=(2,1,.28)),
                bar=moulded(),
                fibre=paint('Pressed fibre','48312A',.69),
                lens=acrylic(),
                opal=opal(),
                oxide=stock('Aluminium chip','969387',.46,.66,grain=6.),
                lint=paint('Cotton lint','CBC1B0',.74),
                scratch=paint('Tool undercut','3D382F',.66),
                calcite=stock('Paper fines','958671',.65,spec=.29,grain=4.9,age=.61),
                dirt=stock('Ground in','4A4132',.54,spec=.29,grain=5.2,age=.44),
                dust=paint('Dust','6F6353',.78),
                scar=paint('Rubs','4B4941',.55))


# A removable flush transmission assembly in the panel. Dimensions here refer
# to the actual milled outline, before rounding back the lips of the enamel.
PORT = (-46.4, 165.0, -31.3, 23.34)
COVER_HEADS = ((-40.71,17.66,81.,2.19),(-40.62,-25.47,143.,2.34),
               (54.09,17.57,22.6,2.16),(54.12,-25.58,72.,2.22),
               (159.21,17.61,37.,2.16),(159.23,-25.51,126.,2.20))


def cover_outline(d,dx=0,dy=0):
    x0,x1,y0,y1=PORT
    return rect(x1-x0+2*d,y1-y0+2*d,4.9+d,18,((x0+x1)/2+dx,(y0+y1)/2+dy))


def sheet(name,contours,holes,material):
    """Roll an outside edge and each pierced edge. End the profile with
    a tiny flat so a grazing light shows the roundover across the join."""
    v=[];f=[]
    decks=[[],[]]
    for hole,rings in enumerate([contours]+holes):
        for j,(z,loop) in enumerate(rings):
            a=len(v); n=len(loop)
            v.extend((x,y,z) for x,y in loop)
            if j in (0,len(rings)-1):
                decks[int(j>0)].append((loop,list(range(a,a+n))))
            if j:
                for i in range(n):
                    q=(a-n+i,a-n+(i+1)%n,a+(i+1)%n,a+i)
                    f.append(q[::-1] if hole else q)
    sides=len(f)
    for i,deck in enumerate(decks):
        numbers=[k for loop,ids in deck for k in ids]
        tris=geometry.tessellate_polygon([[Vector((x,y,0)) for x,y in l] for l,ids in deck])
        for tri in tris:
            a,b,c=(numbers[k] for k in tri)
            ax,ay,_=v[a]; bx,by,_=v[b]; cx1,cy1,_=v[c]
            ccw=(bx-ax)*(cy1-ay)>(cx1-ax)*(by-ay)
            f.append((a,b,c) if ccw==bool(i) else (a,c,b))
    lid=solid(name,v,f,material)
    for i in range(sides,len(f)): lid.data.polygons[i].use_smooth=False
    return lid


def service_cover(m):
    def straight(loop):
        return [(23.30,loop),(H,loop)]
    cover=[(23.30,cover_outline(-.17)),(23.44,cover_outline(-.02)),
            (23.55,cover_outline(0)),(25.52,cover_outline(0))]
    for j in range(1,10):
        a=pi*j/18
        cover.append((25.52+.48*sin(a),cover_outline(.48*(cos(a)-1))))
    cover.append((H,cover_outline(-.61)))
    holes=[straight(rect(31.2,31.2,3,10)),straight(circle(5.8,48,(150,0)))]
    # Dished countersinks with the merest flash of the finish below the head.
    for j,(x,y,yaw,r) in enumerate(COVER_HEADS):
        z=H-(.37,.32,.36,.396,.38,.37)[j]
        rings=[(23.3,1.44),(24.78,1.44),(z-.56,r*.88),(z-.43,r+.017),
               (z-.24,r+.097),(H-.235,r+.111),(H-.138,r+.142),
               (H-.042,r+.21),(H-.008,r+.32),(H,r+.38),(H,r+.49)]
        holes.append([(d,circle(radius,56,(x,y))) for d,radius in rings])
        turn('Countersink land',(x,y,z),[(-.42,r+.018),(-.29,r+.115),
               (-.16,r+.108),(-.123,r+.086),(-.146,r+.036),(-.316,r-.13)],
               m['used'] if j==1 else m['old'],closed=True,n=56)
        slotted('Cover fixing',(x,y,z),r,radians(yaw),m['renew' if j==1 else 'fastener'],
                m,worn=(.76,.13,.34,1.,.225,.42)[j])
    lid=sheet('Service cover',cover,holes,m['panel'])
    matID=lid.data.attributes.new('TALK_Cover','FLOAT','POINT')
    matID.data.foreach_set('value',[1.]*len(lid.data.vertices))
    # Rubber strip bonded to the rebate. The gasket is visible at the bottom
    # of a real gap. The switch and its stabilizer remain free inside.
    lip=[(22.41,1.04),(23.28,1.04),(23.313,.38),(23.5,.31),(23.50,.08),
         (23.287,-.01),(23.287,-1.1),(22.41,-1.1)]
    skin('Port seal',[[(x,y,z) for x,y in cover_outline(d)] for z,d in lip],m['seam'],closed=True)


def faceplate(m):
    """Formed panel, fitted switch cover, and flush aperture for the jack."""
    cx,cy=(X0+X1)/2,(Y0+Y1)/2
    def shell(shrink):
        return rect(X1-X0-shrink*2,Y1-Y0-shrink*2,4.5-shrink,12,(cx,cy))
    contours=[(23.3,shell(.4)),(23.7,shell(0)),(24.43,shell(0))]
    for j in range(1,13):
        a=pi*j/24
        contours.append((24.43+1.57*sin(a),shell(1.57*(1-cos(a)))))
    contours.append((H,shell(1.78)))
    opening=[(23.3,cover_outline(.56)),(23.6,cover_outline(.431)),(25.68,cover_outline(.431))]
    for j in range(1,9):
        a=pi*j/16
        opening.append((25.68+.32*sin(a),cover_outline(.431+.32*(1-cos(a)))))
    opening.append((H,cover_outline(.91)))
    jack_hole=[(z,circle(10.3,64,(JX,JY))) for z in (23.3,H)]
    sheet('Voice panel',contours,[opening,jack_hole],m['panel'])
    service_cover(m)
    w,d=X1-X0,Y1-Y0
    casting('Lower return',[(0,w-7,d-7,3),(1.1,w-3,d-3,3.45),
                             (2,w-.8,d-.8,4),(2.4,w-.55,d-.55,4),
                             (22.6,w-.55,d-.55,4),(23,w-1,d-1,3.8),
                             (23,w-3,d-3,3),(4,w-4,d-4,3)],m['side'],(cx,cy,0),closed=True)
    roundbox('Bed',(cx,cy,2),(w-4.5,d-4.5,3.8),3,.4,m['side'])
    casting('Perimeter joint',[(22.8,w-2,d-2,4),(23.38,w-2,d-2,4),
                               (23.38,w-6,d-6,3),(22.8,w-6,d-6,3)],m['seam'],(cx,cy,0),closed=True)
    for i,x in enumerate((-105,105)):
        roundbox('Captive tab %d'%i,(x,Y1-1.85,17),(17,3.65,13.6),.98,.23,m['metal'])
    type_line('Stamp','63-1084-2',(-54,Y1-.266,14),4.8,m['metal'],rot=(pi/2,0,pi))


def half_head(radius,gap,n,side,wear):
    """One half of a driver slot. A pair of battered lips where the blade bites."""
    from math import asin
    arc=asin(gap/radius)
    path=[]
    for j in range(n+1):
        t=arc+(pi-2*arc)*j/n
        path.append((radius*cos(t),radius*sin(t)))
    edge=path[0][0]
    for j in range(1,41):
        t=j/41
        k=max(0,1-abs(t-(.25 if side==0 else .33))*9)
        burr=wear*k*(.112+.028*sin(2*j))
        path.append((edge*(2*t-1),gap+burr))
    return path


def slotted(name,p,r,yaw,mat,m,parent=None,worn=0):
    """Low fillister heads, shallow crown terminating in a rolled land.
    Each lip is independently rounded, with small local dents from a blade."""
    turn(name+' root',p,[(-1.8,.524*r),(-.66,.524*r),(-.54,.84*r),(-.44,.98*r),
                         (-.3,r),(-.235,r)],m['seam'],parent)
    turn(name+' rim',p,[(-.32,r),(-.245,r),(-.215,r),(-.207,.96*r),
                        (-.207,.62*r),(-.32,.62*r)],mat,parent,closed=True)
    gap=.121*r
    p0=[(-.241,r-.02,0),(-.12,r,.01),(.006,r,.011),
        (.13,r-.041,.021),(.192,r-.112,.041),(.224,r-.172,.074),
        (.232,r-.217,.107),(.232,r-.274,.139)]
    for side in (0,1):
        def crown(x,y):
            return .215*(1-(x*x+y*y)/(r*r))
        sections=[]
        for i,(z,radius,g) in enumerate(p0):
            q=half_head(radius,gap+g,54,side,worn*min(1,max(0,i-2)*.23))
            sections.append([(x,y,z+min(1,i*.256)*crown(x,y)) for x,y in q])
        for i in range(1,9):
            t=i/8.5
            path=[]
            for x,y in q:
                a,b=x*(1-t),y*(1-t)+r*.482*t
                path.append((a,b,.232+crown(a,b)))
            sections.append(path)
        skin(name+' lug',sections,mat,p,parent,(0,0,yaw+side*pi))
        if worn:
            # Rubbed bright along one edge of the slot.
            start=-.604 if side==0 else -.457
            L=.35 if side==0 else .249
            points=[]
            for j in range(21):
                w=j/20
                x=(start+w*L)*r
                y=gap+.113+.109*sin(pi*w)
                points.append((x,y,.223+crown(x,y)+.013*sin(5.31*j)))
            wire(name+' tool shine',points,.055*worn,m['oxide'],parent,p,
                 (0,0,yaw+side*pi),taper=True)


def fasteners(m):
    for j,(x,y,alpha) in enumerate(FIXINGS):
        z=H
        if j in (0,2):
            turn('Fibre washer',(x,y,z),[(0,4),(.12,4.12),(.52,4.07),(.59,3.94),
                                        (.59,2.25),(0,2.25)],m['fibre'],closed=True)
            z+=.55
        mat=m['nickel' if j==1 else 'used']
        turn('Head foot',(x,y,z),[(0,3.36),(.27,3.55),(.93,3.55)],mat)
        slotted('Panel screw',(x,y,z+1.15),3.55,radians(alpha),mat,m,worn=int(j==0))


def jack(m):
    """1/4 inch well. The shoulder of LIFE's plug rests on the flush lip at
    JZ. True round bore through a hex nut set into the turned escutcheon."""
    p=(JX,JY,JZ)
    turn('Socket seat',p,[(-5,10.73),(-2.77,10.73),(-2.73,10.26),
                          (-.47,10.26),(-.23,10.24),(-.094,10.08),(-.031,9.88),
                          (-.018,9.72),(-.019,9.21),(-.065,9.05),(-.184,8.96),
                          (-.32,8.96),(-2.43,8.96),(-2.48,8.83),(-2.51,8.33),
                          (-2.51,5.26),(-5,5.26)],m['metal'],n=84,closed=True)
    turn('Socket packing',p,[(-2.54,8.84),(-2.31,8.84),(-2.26,8.52),
                             (-2.26,5.23),(-2.54,5.23)],m['rubber'],closed=True)
    rings=[]
    # More samples at the corner radii than along each flat.
    for z,r,prism in ((-2.29,8.14,1),(-2.13,8.42,1),(-2.03,8.43,1),
                      (-.69,8.43,1),(-.58,8.4,1),(-.42,8.18,1),
                      (-.26,7.76,.75),(-.19,7.38,.45),(-.18,7.09,.09),
                      (-.18,6.84,0),(-.18,5.61,0),(-.22,5.50,0),
                      (-.44,5.22,0),(-.58,5.19,0),(-2.29,5.19,0)):
        path=[]
        for j in range(6):
            for t in (0,.018,.04,.109,.202,.301,.402,.5,.598,.699,.798,.891,.96,.982):
                a=pi/3*(j+t)
                d=r*(1-prism+prism*cos(pi/6)/cos(pi/3*(t-.5)))
                if t==0: d-=prism*.036
                path.append((d*cos(a),d*sin(a),z))
        rings.append(path)
    skin('Socket nut',rings,m['sleeve'],p,rot=(0,0,.132),closed=True)
    turn('Socket barrel',p,[(-18,5.12),(-.5,5.12),(-.23,5.01),(-.091,4.94),
                             (-.014,4.83),(0,4.7),(0,3.72),(-.016,3.6),(-.13,3.37),
                             (-.28,3.22),(-18,3.22)],m['nickel'],n=88,closed=True)
    turn('Socket insulator',p,[(-21,7.9),(-4.91,7.9),(-4.91,5.14),(-18,5.14),
                                (-18.1,3.29),(-21,3.29)],m['rubber'],closed=True)


def spring(m):
    # The centreline changes pitch while wire diameter and end coils remain
    # fixed. The two stops seat 0.50 mm music-wire radii at either end.
    n=SPRING_TURNS
    samples=48
    def points(press):
        result=[]
        end=.75
        pitch=1.032
        gap=12.01-press*THROW
        for i in range(n*samples+1):
            u=i/samples
            flat=min(u,end)+max(0,u-n+end)
            middle=(u-flat)/(n-2*end)
            z=flat*pitch+(gap-2*end*pitch)*middle
            result.append((7.75*cos(tau*u),7.75*sin(tau*u),z))
        return result
    ob=wire('Return spring',points(0),.5,m['nickel'],p=(0,0,9.15))
    ob.data.bevel_resolution=6
    ob.shape_key_add(name='TALK_Relaxed')
    key=ob.shape_key_add(name='TALK_Closed')
    ob.data.shape_keys.name='TALK_Travel'
    for pt,co in zip(key.data,points(1)):
        pt.co=Vector(co)*MM
    timed(key,'value',STROKE,'Compression')


def well_trim(m):
    """Die-cast stepped rim. Short facets along the front edge let a few
    dents catch the light. Carry the same damage into the oxide layer."""
    profile=[(26.66,35.9,3.62),(26.82,36.36,3.7),(27.1,36.54,3.75),
             (27.21,36.54,3.75),(28.38,36.54,3.75),(28.62,36.54,3.75),
             (28.86,36.54,3.75),(28.98,36.52,3.74),(29.07,36.45,3.705),
             (29.16,36.32,3.64),(29.25,36.19,3.575),(29.34,36.06,3.51),
             (29.43,35.93,3.445),(29.52,35.8,3.38),(29.61,35.67,3.315),
             (29.69,35.52,3.24),(29.77,35.31,3.135),(29.82,35.06,3.01),
             (29.84,34.83,2.895),(29.84,34.4,2.74),(29.84,32.10,2.33),
             (29.79,31.82,2.22),(29.68,31.63,2.19),(29.15,31.05,2.24),
             (26.8,31,2.21)]
    rings=[]
    knocked=[]
    # Stay in correspondence across the bevel with the same number of
    # samples per row. Only the near flat takes knocks from servicing.
    n=20
    cuts=380
    for z,w,r in profile:
        line=rect(w,w,r,n)
        i=3*(n+1)
        line[i:i]=[((w/2-r)*(2*j/cuts-1),-w/2) for j in range(1,cuts)]
        loop=[]
        for x,y in line:
            d=strip=0.
            if y<-17.12 and z>28.37:
                for x0,z0,slope,rx,rz,depth in RIM_DENTS:
                    a=(x-x0+slope*(z-z0))/rx
                    if abs(a)>1.15: continue
                    b=(z-z0)/rz
                    q=max(0.,1.-sqrt(a*a+b*b)+.065*sin(27*x+z)+.084*sin(43*z-15*x))
                    d=max(d,depth*q)
                    strip=max(strip,min(1.,q*1.73))
            loop.append((x,y+.63*d,z-.72*d))
            knocked.append(strip)
        rings.append(loop)
    ob=skin('Switch well',rings,m['bezel'],closed=True)
    wear=ob.data.attributes.new('TALK_Impact','FLOAT','POINT')
    wear.data.foreach_set('value',knocked)


def well(m):
    def ring(name,table,mat):
        return casting(name,[(z,w,w,r) for z,w,r in table],m[mat],closed=True,n=16)
    ring('Shadow gasket',[(25.96,38,4.2),(26.13,38.21,4.28),(26.29,38.26,4.3),
                          (26.44,38.22,4.3),(26.6,38.15,4.2),(26.719,37.95,4.12),
                          (26.74,37.69,4.1),(26.74,36,3.7),(26.74,31.9,2.4),(25.96,31.9,2.4)],'rubber')
    well_trim(m)
    ring('Inner seat',[(8.2,30.89,2.31),(29.07,30.89,2.31),(29.3,30.76,2.26),
                        (29.45,30.47,2.18),(29.47,30.2,2.16),(29.47,28.45,1.85),
                        (29.3,27.93,1.71),(28.95,27.8,1.7),(8.2,27.8,1.7)],'seam')
    ring('Guide sleeve',[(9,27.59,1.89),(28.82,27.59,1.89),(29,27.49,1.84),
                          (29.07,27.3,1.77),(29.07,26.64,1.58),(28.98,26.55,1.55),
                          (28.78,26.5,1.53),(9,26.5,1.53)],'sleeve')
    ring('Sleeve seat',[(5.6,29.24,2.2),(9.24,29.24,2.2),
                           (9.24,25.88,1.59),(5.6,25.88,1.59)],'used')
    roundbox('Switch floor',(0,0,6),(30.8,30.8,4),2,.35,m['black'])
    turn('Spring seat',(0,0,8),[(0,9.3),(.45,9.12),(.67,8.6)],m['used'])
    spring(m)
    ring('Base flange',[(7.6,32.6,3.4),(8.66,32.63,3.4),
                         (8.66,29.45,2.0),(7.6,29.45,2.0)],'used')
    ring('Underplate clip',[(22.23,34.,3.93),(23.38,34.,3.93),
                             (23.37,30.84,2.41),(22.23,30.84,2.41)],'link')
    turn('Push rod',(0,0,0),[(13.437,5.5),(21.5,5.5),(21.75,9.5),(23.5,9.5)],m['metal'],SLIDE)
    casting('Stem shoe',[(23.81,25.5,25.5,1.78),(24.24,25.96,25.96,1.85),
             (30.47,25.96,25.96,1.85),(30.62,25.89,25.89,1.85),
             (30.68,25.63,25.63,1.8)],m['link'],parent=SLIDE,n=16)
    stem(m)


def stem(m):
    """Two spring catches below the snap-on cap for relamping.
    The shallow relief itself is in the fore wall of the stem."""
    rows=[(23.29,24,1.48,0),(23.88,25.45,1.72,0),(24.18,25.56,1.74,0)]
    rows.extend((z,25.56,1.74,f) for z,f in ((30.49,0),(34.68,0),
                (34.73,0),(34.83,.05),(34.92,.87),(34.99,1),
                (35.86,1),(35.94,.92),(36.06,.05),(36.14,0),(36.9,0)))
    rows.extend([(37.3,26.08,1.9,0),(37.5,26.1,1.92,0),
                 (37.8,26.1,1.92,0),(38.6,25.6,1.83,0)])
    rings=[]
    for z,w,r,k in rows:
        ring=[(x,y,z) for x,y in rect(w,w,r,16)]
        xs=[(-3.03,0),(-2.77,0),(-2.67,.08),(-2.55,.89),(-2.48,.997),
            (-2.34,1),(2.34,1),(2.48,.997),(2.55,.89),(2.67,.08),(2.77,0),(3.03,0)]
        ring[51:51]=[(u+x*.452,-w/2+.365*k*q,z) for u in (-8.,8.) for x,q in xs]
        rings.append(ring)
    skin('Stem',rings,m['slide'],parent=SLIDE)
    # The cap is a separate service part and the join has a narrow step.
    casting('Crimp',[(38.092,25.886,25.886,1.83),(38.129,26.062,26.062,1.932),
          (38.178,26.106,26.106,1.94),(38.255,26.067,26.067,1.933),
          (38.314,25.986,25.986,1.89),(38.329,25.79,25.79,1.83),
          (38.287,25.516,25.516,1.8),(38.112,25.51,25.51,1.81)],
          m['old'],parent=SLIDE,closed=True,n=16)
    for x in (-8.,8.):
        # A bowed piece of spring steel. Rolled tip eased from below by
        # the tool. Keep the high point inside the guide in every position.
        left=x<0
        tilt=.045 if left else -.013
        span=1.924 if left else 1.776
        rings=[]
        for z,y,t,d in [(34.99,-12.876,.157,.12),(35.022,-12.888,.258,.042),
                        (35.092,-12.902,.304,.01),(35.151,-12.902,.308,0.),
                        (35.235,-12.89,.27,0.),(35.347,-12.842,.228,0.),
                        (35.651,-12.77,.207,0.),(36.002,-12.69,.201,.011),
                        (36.18,-12.643,.191,.021),(36.317,-12.514,.182,.067),
                        (36.385,-12.442,.095,.184)]:
            cy=y+(.003 if left else .046)
            rings.append([(u,cy+v,z-tilt*u) for u,v in rect(span-d,t,.14,8)])
        skin('Retainer spring',rings,m['catch' if left else 'link'],(x,0,0),SLIDE)
        roundbox('Retainer barb',(x,-12.955 if left else -12.884,35.188),
                 (span*.96,.204,.271),.091,.075,m['pin' if left else 'catch'],
                 SLIDE,(.112,tilt,.018 if left else .0))
    # Two shallow tool slips on the cover wall. Shorter one caught in the
    # edge of the slot. A few fine vertical guides clearly travel at take-up.
    for j,(x,z,dx,dz,r) in enumerate(((-9.57,33.91,1.24,.868,.047),
                      (-9.33,34.03,.74,.635,.032),(7.67,34.765,.56,-.37,.035))):
        wire('Tool scar',[(x+dx*t,-12.775+.009*sin(29*t),z+t*dz+.039*sin(7*t+j))
                          for t in [i/18 for i in range(19)]],r,m['scar' if j else 'scratch'],SLIDE,taper=True)
    for i,x in enumerate((-10.18,-9.93,-9.76,6.23,6.42,8.65)):
        wire('Vertical score',[(x+.039*sin(4*t)-.021*t,-12.78+.006*sin(27*t+i),
             30.58+(2.45+.3*sin(i*3.6))*t) for t in [j/15 for j in range(16)]],
             .028 if i%2 else .047,m['scar'],SLIDE,taper=True)


def strokes():
    """Draw the six heavy sans capitals on a one-cap-height grid. Kept here as
    punch outlines so all builds get the same ink, including the counter shapes.
    """
    def path(*points):
        out=[]
        for p in points:
            if len(p)==2:
                out.append(p)
                continue
            x,y=out[-1]
            a,b,c,d,e,g=p
            for i in range(1,16):
                t=i/15; s=1-t
                out.append((s**3*x+3*t*s*s*a+3*t*t*s*c+t**3*e,
                            s**3*y+3*t*s*s*b+3*t*t*s*d+t**3*g))
        return out
    return {
        'A': [[(0,0),(.36,1),(.60,1),(.954,0),(.717,0),(.647,.212),
               (.300,.212),(.229,0)], [(.35,.388),(.473,.774),(.595,.388)]],
        'I': [[(0,0),(0,1),(.221,1),(.221,0)]],
        'R': [path((0,0),(0,1),(.463,1),(.68,1,.797,.899,.797,.701),
                   (.797,.563,.723,.477,.602,.428),(.842,0),(.59,0),(.377,.385),
                   (.218,.385),(.218,0)),
              path((.218,.562),(.406,.562),(.52,.562,.577,.601,.577,.696),
                   (.577,.784,.526,.817,.417,.817),(.218,.817))],
        'G': [path((.902,.548),(.482,.548),(.482,.373),(.699,.373),
                   (.69,.246,.611,.163,.471,.163),
                   (.302,.163,.222,.307,.222,.501),
                   (.222,.714,.324,.838,.479,.838),
                   (.596,.838,.649,.787,.684,.693),
                   (.899,.693),(.86,.913,.706,1.022,.476,1.022),
                   (.188,1.022,0,.815,0,.506),(0,.163,.197,-.02,.442,-.02),
                   (.583,-.02,.669,.032,.729,.112),(.754,0),(.902,0))],
        'N': [[(0,0),(0,1),(.233,1),(.61,.361),(.61,1),(.826,1),(.826,0),
               (.602,0),(.214,.647),(.214,0)]],
        'D': [path((0,0),(0,1),(.382,1),(.712,1,.859,.823,.859,.515),
                   (.859,.204,.7,0,.401,0)),
              path((.22,.188),(.368,.188),(.54,.188,.632,.275,.632,.509),
                   (.632,.751,.539,.811,.365,.811),(.22,.811))]
    }


def printed_edge(points,rng,soft):
    # Round the ends of strokes by about a tenth of a millimetre. Add
    # correlated edge relief at the scale of the printing screen.
    v=[Vector(p) for p in points]
    contour=[]
    for j,b in enumerate(v):
        a=v[j-1]; c=v[(j+1)%len(v)]
        t=min(.153,(a-b).length*.42,(c-b).length*.42)
        u=b+(a-b).normalized()*t; w=b+(c-b).normalized()*t
        if ((b-a).normalized()).dot((c-b).normalized())>.95:
            contour.append(b)
        else:
            contour.extend([(1-t)**2*u+2*t*(1-t)*b+t**2*w for t in (0,.25,.5,.75,1)])
    out=[]
    shift=0
    for j,b in enumerate(contour):
        a=contour[j-1]
        n=max(1,round((b-a).length/.09))
        normal=Vector((a.y-b.y,b.x-a.x)).normalized()
        for k in range(n):
            shift=.52*shift+rng.uniform(-1,1)*(.035 if soft else .021)
            out.append(a.lerp(b,k/n)+normal*shift)
    return out


def printed_lines():
    # Coordinates in the plane of the opal, including the small twist of
    # the print relative to the mould.
    rng=random.Random(SEED+11)
    shapes=strokes()
    height=6.09
    for word,cy,gap in [('AIR',4.00,1.44),('GND',-4.01,1.08)]:
        widths=[max(x for x,y in shapes[c][0])*height for c in word]
        x0=-sum(widths)/2-gap
        outlines=[]
        for letter,width in zip(word,widths):
            def xy(x,y):
                u=x0+x*height
                v=cy+(y-.5)*height
                return .09+u*cos(.006)-v*sin(.006),u*sin(.006)+v*cos(.006)
            outlines.append([printed_edge([xy(x,y) for x,y in row],
                                           rng,letter=='G') for row in shapes[letter]])
            x0+=gap+width
        yield word,outlines


def screen_edge():
    # Distances at the print edge only. A short diffusion length gives
    # roughly two pixels of wrap at 2160 lines. Both sides use the same map.
    import numpy as np
    N=PRINT_RES
    scale=N/26.
    fringe=np.zeros((N,N),dtype=np.float32)
    for word,outlines in printed_lines():
        for loops in outlines:
            for loop in loops:
                for a,b in zip(loop,loop[1:]+loop[:1]):
                    x,y=(a.x+13)*scale,(a.y+13)*scale
                    i,j=int(x),int(y)
                    q=np.arange(-13,14)+.5
                    X,Y=q[None,:]+i-x,q[:,None]+j-y
                    dx,dy=(b.x-a.x)*scale,(b.y-a.y)*scale
                    t=np.clip((dx*X+dy*Y)/max(1.e-6,dx*dx+dy*dy),0,1)
                    dist=(X-t*dx)**2+(Y-t*dy)**2
                    blur=.122 if word=='GND' and a.x<-3 else .096
                    patch=fringe[j-13:j+14,i-13:i+14]
                    np.maximum(patch,np.exp(-dist/(scale*blur)**2),out=patch)
    # Thin pigment and a few pinholes in the silk-screen, mainly at the
    # shoulder of the G and on the right leg of the R. Under the clear cap.
    loss=np.zeros_like(fringe)
    rng=random.Random(SEED+328)
    for cx,cy,sx,sy,n in ((-8.17,-4.19,.45,1.4,48),(-6.9,-1.51,.9,.29,33),
                           (7.07,2.18,.4,.63,32),(.26,3.91,4.65,3.27,86)):
        for _ in range(n):
            x,y=rng.gauss(cx,sx),rng.gauss(cy,sy)
            if max(abs(x),abs(y))>10.: continue
            i,j=(x+13)*scale,(y+13)*scale
            u,v=int(i),int(j)
            q=np.arange(-12,13)+.5
            X,Y=q[None,:]+u-i,q[:,None]+v-j
            size=(.026+.074*rng.random()**2)*scale
            length=size*rng.uniform(.36,1.54)
            d=(X/size)**2+(Y/length)**2
            patch=loss[v-12:v+13,u-12:u+13]
            np.maximum(patch,rng.uniform(.039,.24)*np.exp(-d),out=patch)
    return height_image('Ink perimeter',np.stack((fringe,loss,loss),axis=2))


def legend(m):
    # Printed directly on the opal, a millimetre under the face.
    for word,outlines in printed_lines():
        v=[]; f=[]
        for loops in outlines:
            tris=geometry.tessellate_polygon(loops)
            k=len(v); n=sum(map(len,loops))
            for z in (.0015,.024):
                v.extend((x,y,z) for loop in loops for x,y in loop)
            for t in tris:
                a,b,c=(i+k for i in t)
                ax,ay,_=v[a]; bx,by,_=v[b]; cx,by2,_=v[c]
                if (bx-ax)*(by2-ay)<(cx-ax)*(by-ay): b,c=c,b
                f.extend(((c,b,a),(a+n,b+n,c+n)))
            for j,outline in enumerate(loops):
                order=list(range(k,k+len(outline)))
                area=sum(a.x*b.y-b.x*a.y for a,b in zip(outline,outline[1:]+outline[:1]))
                if (area<0)==(j==0): order.reverse()
                for a,b in zip(order,order[1:]+order[:1]):
                    f.append((a,b,b+n,a+n))
                k+=len(outline)
        ob=solid('Key '+word,v,f,m['opal'],(0,0,TOP-1.13),SLIDE,smooth=False)
        ink=ob.data.attributes.new('TALK_Ink','FLOAT','POINT')
        ink.data.foreach_set('value',[1.]*len(v))
        ob['legend']=word


def mould_glass(name,table,mat,datum,parent):
    """Press-formed acrylic with a shell nick on its near left corner. The
    surface is cut back locally, exposing a flake facet that breaks the glint."""
    path=[]
    for j,(z,w,r) in enumerate(table):
        if j>10 and z<-.13:
            Z,U,R=table[j-1]
            steps=max(1,round((z-Z)/.092))
            for i in range(1,steps):
                t=i/steps
                path.append((Z+(z-Z)*t,U+(w-U)*t,R+(r-R)*t))
        path.append((z,w,r))
    rings=[]
    scale=31
    damage=[]
    # Small shell chips in the rounded upper arris. The tiny halo is
    # stressed, milkier acrylic, distinct from the removed material.
    chips=((-8.26,-11.92,.14,.234,.091),(-7.91,-11.71,.116,.14,.048),
           (4.82,-12.15,.266,.228,.107),(8.93,-11.69,.129,.143,.072))
    for k,(z,w,r) in enumerate(path):
        loop=[]
        outline=rect(w,w,r,scale)
        # Several samples across each tiny spur on the sill.
        n=356
        outline[96:96]=[((w*.5-r)*(2*j/n-1),-w/2) for j in range(1,n)]
        for j,(x,y) in enumerate(outline):
            p=Vector((x,y,z))
            frost=0.
            if k>=10 and -12.82<y<-10.7 and z>-.96:
                # Small wave where the polished tool rolls over the corner.
                p.z+=.0084*(sin(x*1.81-.72*y)+.58*sin(x*2.9))*(1-abs(y+11.77)/1.08)
                for X,Y,rx,ry,height in chips:
                    if abs(x-X)>rx*1.56: continue
                    d=sqrt(((x-X+(y-Y)*.44)/rx)**2+((y-Y)/ry)**2)
                    cut=max(0.,1.-d+.15*sin(48*x+26*y))
                    p.z-=height*cut
                    p.y+=height*.38*cut
                    frost=max(frost,min(1.,max(0.,1.43-d)))
            if k>=10 and x<-10.2 and y<-10.2:
                # A small notch from one knock against the corner. Slightly
                # scooped and faceted, with two bordering compression marks.
                a=(x+11.72)*.91-(y+12.51)*.41
                b=z+.789+.41*a
                d=sqrt((a/.546)**2+(b/.57)**2)
                cut=max(0.,1.-d)
                if cut:
                    p+=Vector((.14,.243,-.203))*min(.73,cut)*(
                        1+.21*cos(19*a-24*b)+.12*sin(35*a+4*b))
                    frost=max(frost,min(.82,cut*(1.24+.32*sin(32*b-53*a))))
            damage.append(frost)
            loop.append(p)
        rings.append(loop)
    ob=skin(name,rings,mat,(0,0,datum),parent)
    attr=ob.data.attributes.new('TALK_LensBruise','FLOAT','POINT')
    attr.data.foreach_set('value',damage)
    return ob


def key(m):
    # Black retaining skirt, slight flare and moulded shoulder.
    def square(name,table,mat,zero=TOP):
        return casting(name,[(z,w,w,r) for z,w,r in table],m[mat],(0,0,zero),SLIDE,n=20)
    square('Retaining skirt',[(-5.62,25.56,1.81),(-5.39,25.79,1.92),
             (-5.23,25.98,1.97),(-5.07,W,2.01),(-4.31,W,2.01),(-4.17,25.96,1.99),
             (-3.94,25.58,1.91),(-3.92,25.22,1.72)],'black')
    # Wide diffuser retaining a hot central region. Rim and face use the same lamp.
    square('Key diffusion filter',[(-2.82,24.51,1.87),(-2.71,24.82,1.84),
             (-2.59,24.92,1.79),(-2.245,24.93,1.8),(-2.177,24.88,1.75),
             (-2.154,24.07,1.57),(-2.11,23.96,1.53),(-.64,23.96,1.53),
             (-.32,23.79,1.5),(-.12,23.42,1.43),(-.03,23.22,1.36),
             (0,22.86,1.27),(0,22.45,1.15)],'opal',TOP-1.13)
    legend(m)
    # Outer and inner surfaces of a polished cap. A 1 mm clear desk-facing
    # surface and a 0.8 mm skirt. Closed shell with its end caps on top.
    mould_glass('Key clear lens',[(-1.04,22.7,1.53),(-1.055,23.51,1.51),
             (-1.27,24.13,1.6),(-1.55,24.23,1.62),(-3.12,24.23,1.62),
             (-3.26,24.58,1.7),(-3.30,25.12,1.81),(-3.27,25.45,1.83),
             (-3.19,25.71,1.94),(-3.03,25.89,1.96),(-2.86,25.96,2.01),
             (-2.74,25.96,2.01),(-2.68,25.985,2.012),(-2.65,W,2.013),
             (-2.589,25.963,2.012),(-2.52,25.965,2.013),
             (-1.41,W,2.03),(-1.13,25.94,2.02),(-.91,25.79,1.98),
             (-.61,25.34,1.92),(-.34,24.57,1.8),(-.22,24.04,1.68),
             (-.16,23.4,1.41),(-.13,22.82,1.26),(-.06,19.6,1.17),
             (-.015,11.39,.99),(0,3.54,.82)],m['lens'],TOP,SLIDE)


def knuckle(m):
    """The narrow yoke belongs to the illuminated carriage. A rolled steel eye
    at the inboard end of the bar turns on the transverse pin for servicing.
    In use the second guide keeps the bar parallel throughout the stroke."""
    x=A+2.9
    z=37.06
    rx=(pi/2,0,0)
    # A pair of stamped ears and two narrow thrust shims.
    for s in (-1,1):
        profile=[]
        for off,b in ((-1.02,.22),(-.985,.12),(-.90,.032),(-.81,0),
                      (.81,0),(.9,.032),(.985,.12),(1.02,.22)):
            r=2.41-b
            path=[(-4.82,-r,off)]+[(r*cos(pi*(i/40-.5)),r*sin(pi*(i/40-.5)),off)
                    for i in range(41)]+[(-4.82,r,off)]
            profile.append(path)
        # Relief for 2.4 mm pin through the cheek.
        for off,r in ((1.02,1.385),(1,1.30),(.934,1.23),(-.86,1.23),(-1.02,1.33)):
            profile.append([(r*cos(a),r*sin(a),off) for a in
                           [-2.675]+[pi*(i/40-.5) for i in range(41)]+[2.675]])
        skin('Paddle cheek',profile,m['ear'],(x,s*6.57,z),SLIDE,rx,True)
        shim_r=2.362 if s<0 else 2.29
        turn('Paddle shim',(x,s*5.415,z),[(-.135,shim_r-.071),(-.076,shim_r),
                        (.072,shim_r-.012),(.135,shim_r-.087),(.135,1.23),(-.135,1.23)],
                        m['shim' if s<0 else 'bronze'],SLIDE,rx,closed=True)
    # Shallow turned rings and the hollow peened end on the visible side.
    head=turn('Paddle pin',(x,0,z),[(-8.14,.53),(-8.09,1.23),(-8.01,1.55),(-7.92,1.63),
         (-7.72,1.64),(-7.6,1.51),(-7.58,1.21),(7.57,1.21),(7.60,1.49),
         (7.65,1.71),(7.73,1.76),(7.91,1.76),(8,1.69),(8.1,1.54),(8.12,1.43),
         (8.11,1.38),(8.09,1.34),(8.12,1.29),(8.14,1.23),(8.14,.93),
         (8.08,.815),(7.99,.742),(7.80,.704),(7.67,.51),(7.51,.10)],m['pin'],
         SLIDE,rx,n=64)
    # Peening pushes the rim a little farther to one side. Keep the bearing
    # cylindrical and the underside seated flat against the cheek.
    for j,v in enumerate(head.data.vertices):
        if v.co.z<7.63*MM: continue
        a=tau*(j%64)/64
        w=min(1.,max(0.,(v.co.z/MM-7.63)*3.25))
        dr=w*(.033*sin(3*a)+.027*cos(5*a)+.015*sin(11*a)+.007*sin(29*a))
        v.co.x+=MM*(w*.043+dr*cos(a))
        v.co.y+=MM*(w*.027+dr*sin(a))
        v.co.z+=MM*w*(.021*sin(a*6.)+.011*sin(14*a)+.022*sin(a+1.))
    head.data.update()
    turn('Paddle swage shadow',(x,0,z),[(7.61,.50),(7.68,.51),(7.72,.506),
                                       (7.74,.24)],m['used'],SLIDE,rx,n=44)
    eye=turn('Paddle eye',(x,0,z),[(-5.28,2.06),(-5.245,2.21),(-5.18,2.284),(-4.69,2.284),
          (-4.54,2.263),(-4.47,2.199),(-4.39,2.194),(-4.24,2.234),(-4.15,2.284),
          (-3.98,2.284),(3.94,2.284),(4.15,2.284),(4.24,2.235),(4.37,2.21),
          (4.46,2.214),(4.55,2.263),(4.69,2.284),(5.18,2.284),(5.245,2.21),(5.28,2.06),(5.28,1.35),(5.16,1.238),
          (-5.16,1.238),(-5.28,1.35)],m['eye'],SLIDE,rx,n=96,closed=True)
    # The rolled outer tube has a slightly oval section. Wipe two short
    # arcs into the oxide on its upper surface, following the machining.
    for j,v in enumerate(eye.data.vertices):
        if Vector((v.co.x,v.co.y)).length<2.*MM: continue
        a=tau*(j%96)/96
        scale=1.+.0126*sin(a*2-.4)+.0045*sin(a*5+.2)+.0022*sin(11*a)
        v.co.x*=scale
        v.co.y*=scale
    eye.data.update()
    for j,(off,th,sz) in enumerate(((3.91,.91,.71),(-3.77,1.03,.53),(3.67,.98,.48))):
        marks=[]
        for i in range(22):
            a=th+sz*i/21
            r=2.278*(1.+.0126*sin(a*2-.4)+.0045*sin(a*5+.2)+.0022*sin(11*a))
            marks.append((r*cos(a),r*sin(a),off+.056*sin(a*6.9+j)))
        wire('Paddle score',marks,.047 if j==0 else .034,m['oxide'],SLIDE,(x,0,z),rx,True)
    # One bent tongue in the mounting slot, with a line where it enters the grip.
    roundbox('Paddle tang',(24.675,0,z),(13.05,10.17,3.34),.82,.34,m['old'],SLIDE)
    for s in (-1,1):
        roundbox('Paddle shoulder',(19.56,s*4.55,z+.67),(2.5,.52,2.45),.235,.156,
                 m['sleeve' if s==-1 else 'link'],SLIDE)


def grip_path(inset):
    # The bar necks down at the shaft. Corners made tangent before insetting.
    x0=A+6.2
    x1=B
    r0=3.38
    r1=4.52
    path=[]
    for sign in (1,-1):
        def arc(cx,cy,r,a,b):
            return [(cx+(r-inset)*cos(t),cy+(r-inset)*sin(t))
                    for t in [a+(b-a)*i/20 for i in range(21)]]
        q=arc(x1-r1,D-r1,r1,0,pi/2)
        # More stations only along the shoulder the camera sees. The
        # outline between them follows the same tangent as the mould.
        if sign<0:
            q.extend((x0+27+21*j/90,D-inset) for j in range(90,0,-1))
        samples=184 if sign<0 else 24
        for j in range(samples+1):
            t=j/samples
            q.append((x0+27-22*t,D-inset-2.19*t*t*(3-2*t)))
        q.extend(arc(x0+r0,D-2.19-r0,r0,pi/2,pi))
        path.extend(q if sign==1 else [(x,-y) for x,y in reversed(q)])
    return path


def grip(m):
    # Cast handle with a tiny parting line on the sill and shallow running
    # groove parallel to the shoulder. The two screws really sit in blind seats.
    gmid=(A+B+6.2)*.5
    ctr=(gmid,(C+D)*.5,38.2)
    rings=[(34.11,1.52),(34.17,.96),(34.34,.55),(34.70,.194),(34.97,.08),
           (35.10,.068),(35.165,.132),(35.21,.211),(35.309,.211),(35.38,.068),
           (35.46,.031),(35.56,.016),(38.87,0),(39.68,.061),(40.37,.211),
           (41.06,.526),(41.62,.95),(42.,1.49),(42.236,2.07),(42.3,2.41),
           (42.3,2.69),(42.235,2.79),(42.12,2.87),(42.10,2.97),(42.10,3.02),
           (42.153,3.14),(42.25,3.21),(42.30,3.26)]
    # Uneven tool-polished lower edge. The casting itself loses tiny flakes
    # to repeated handling, most at the near corner and neck. The very top,
    # cylindrical bores, and groove edges are left exactly in plane.
    bruise=[]
    dings=((28.42,41.59,.69,.35,.73,.15),(28.83,41.62,.21,.27,.29,.069),
           (29.52,41.37,.162,.34,.51,.094),(27.27,41.69,.32,.19,.48,.063),
           (35.91,40.52,.49,.306,-.62,.136),(36.13,40.54,.184,.292,-.71,.087),
           (50.49,41.99,.914,.38,.34,.14),(51.41,41.89,.36,.21,.88,.124),
           (54.92,41.936,.397,.21,.72,.092),(55.61,41.887,.141,.13,.02,.057))
    # Cubic tool radius with tangent continuity at each station.
    profile=[]
    for i,(z,d) in enumerate(rings):
        if 13<=i<=19:
            p,q,r,t=(Vector(c) for c in rings[i-2:i+2])
            length=(r-q).length
            u=(r-p).normalized()*length
            w=(t-q).normalized()*length
            n=max(2,round(length/.128))
            for j in range(1,n):
                b=j/n
                a=1.-b
                profile.append(tuple(q*(1+2*b)*a*a+r*(1+2*a)*b*b+
                                     u*a*a*b-w*a*b*b))
        profile.append((z,d))
    rings=profile
    def edge_point(x,y,z):
        score=wear=0.
        if y<0. and 24.7<x<68. and 39.31<z<42.29:
            for x0,z0,rx,rz,tilt,depth in dings:
                if abs(x-x0)>1.35: continue
                a=(x-x0+tilt*(z-z0))/rx
                b=(z-z0)/rz
                t=max(0.,.91-sqrt(a*a+b*b)+.147*sin(23.73*x-28.2*z)+.091*cos(49*x+32*z))
                score=max(score,t*depth)
                wear=max(wear,min(1.,t*1.74))
            q=min(1.,(x-24.7)*.18,(68.-x)*.3)
            brush=.008*sin(x*2.31)+.006*cos(x*3.36-1.3*z)+.004*sin(x*9.45+2.43*z)
            y+=brush*q+score*.84
            z-=score*.76
        bruise.append(wear)
        return (x-gmid,y,z-ctr[2])
    # skin vertices in local coordinates so the polished area maps to the press.
    v=[];f=[]; N=len(grip_path(0))
    for i,(z,d) in enumerate(rings):
        a=len(v)
        v.extend(edge_point(x,y,z) for x,y in grip_path(d))
        if i:
            f.extend((a+j-N,a+(j+1)%N-N,a+(j+1)%N,a+j) for j in range(N))
    f.append(tuple(reversed(range(N))))
    base_face=len(f)-1
    top=[grip_path(rings[-1][1])]
    numbers=list(range(len(v)-N,len(v)))
    for j,(x,yaw) in enumerate(GRIP_SCREWS):
        n=64
        # Build wall with normals facing the axis of the screw.
        for k,(z,r) in enumerate(((42.3,2.58),(42.284,2.491),(42.196,2.377),
                  (42.1,2.318),(42.01,2.31),(40.82,2.31),(40.79,2.19))):
            outline=circle(r,n,(x,0))
            a=len(v)
            v.extend((cx-gmid,cy,z-ctr[2]) for cx,cy in outline)
            if k==0:
                top.append(outline)
                numbers.extend(range(a,a+n))
            else:
                f.extend((a+i-n,a+(i+1)%n-n,a+(i+1)%n,a+i) for i in range(n))
        f.append(tuple(range(a,a+n)))
        slotted('Paddle screw',(x,0,41.836),2.149,radians(yaw),m['slot'],m,SLIDE,worn=int(j==0))
        # The brass liner and a partly rubbed bright chamfer. Stop below
        # the face to avoid turning this little screw into a second lamp.
        turn('Paddle cup',(x,0,41.82),[(-.94,2.302),(.128,2.302),
             (.168,2.275),(.192,2.219),(.176,2.17),(.14,2.136),(-.31,2.136),
             (-.58,1.43),(-.94,1.43)],m['bronze'],SLIDE,n=72,closed=True)
    planar=len(f)
    for tri in geometry.tessellate_polygon([[Vector(q) for q in item] for item in top]):
        a,b,c=(numbers[i] for i in tri)
        x,y,_=v[a]; x1,y1,_=v[b]; x2,y2,_=v[c]
        f.append((a,b,c) if (x1-x)*(y2-y)>(y1-y)*(x2-x) else (b,a,c))
    ob=solid('Paddle grip',v,f,m['bar'],ctr,SLIDE)
    damage=ob.data.attributes.new('TALK_BarEdge','FLOAT','POINT')
    damage.data.foreach_set('value',bruise+[0.]*(len(v)-len(bruise)))
    ob.data.polygons[base_face].use_smooth=False
    for i in range(planar,len(f)): ob.data.polygons[i].use_smooth=False
    return ob


def paddle(m):
    knuckle(m)
    grip(m)
    turn('Paddle guide',(150,0,0),[(17,4.76),(33,4.76),(33.8,6),(35,6)],m['sleeve'],SLIDE)
    turn('Bar bushing',(150,0,0),[(21,5.8),(25.8,5.8),(26,7.52),(27.2,7.52),
                                      (27.85,6.82),(27.85,5.15),(27.62,5),(21,5)],m['black'],closed=True)


class Debris:
    """Contact patches for little angular grains caught against edges.
    All the grains of one finish and support share a mesh."""
    def __init__(self,rng):
        self.v=[]
        self.f=[]
        self.rng=rng
    def mote(self,x,y,z,w,d,h,theta):
        a=len(self.v)
        ct,st=cos(theta),sin(theta)
        n=self.rng.randrange(5,9)
        outline=[]
        for i in range(n):
            angle=tau*i/n+self.rng.uniform(-.22,.22)
            r=self.rng.uniform(.31,.60)
            u,v=r*w*cos(angle),r*d*sin(angle)
            outline.append((u*ct-v*st,v*ct+u*st))
        for offset,scale in ((-.085,.81),(.24,1.),(.90,.62)):
            for i,(u,v) in enumerate(outline):
                self.v.append((x+scale*u,y+scale*v,z+h*(offset+self.rng.uniform(-.084,.082))))
        self.f.append(tuple(reversed(range(a,a+n))))
        for k in range(2):
            b=a+k*n
            self.f.extend((b+i,b+(i+1)%n,b+n+(i+1)%n,b+n+i) for i in range(n))
        self.f.append(tuple(range(a+2*n,a+3*n)))
    def make(self,name,mat,parent=None):
        if self.v: return solid(name,self.v,self.f,mat,parent=parent,smooth=False)


def deposits(m):
    rng=random.Random(SEED+34)
    # Contact is the horizontal shelf of the seal. The camera hardly sees
    # into the slot below it. Clumps grow in the turn of the corner.
    for j,(x,y,heading,count,spread,diameter) in enumerate(DUST_PATCHES):
        c=Debris(rng)
        bright=Debris(rng)
        for i in range(count):
            dx=rng.gauss(0,spread)
            dy=rng.uniform(-.19,.19)
            w=.109+(diameter-.109)*rng.random()**1.37
            mat=bright if i%8==3 else c
            mat.mote(x+dx*cos(heading)-dy*sin(heading),y+dy*cos(heading)+dx*sin(heading),
                     29.465,w,w*rng.uniform(.51,1.02),w*.41,rng.uniform(0,tau))
        c.make('Dust behind lip %d'%j,m['calcite'])
        bright.make('Cotton ends %d'%j,m['lint'])
    rng=random.Random(SEED+26)
    sand=Debris(rng)
    pale=Debris(rng)
    for i in range(DESK_MOTES):
        x=rng.uniform(-16.4,16.4)
        y=-19.12-rng.expovariate(.79)
        if i%4==1: x,y=y,x
        if i%5==0:
            x,y=rng.gauss(-22.8,8.2),-21.-rng.uniform(0.,6.5)
        w=.092+.193*rng.random()**2.45
        material=pale if rng.random()<.22 else sand
        material.mote(x,y,H-.002,w,w*rng.uniform(.4,1.),w*.39,rng.uniform(0,pi))
    for i in range(GASKET_MOTES):
        x=-15+rng.random()*30
        y=-18.57+rng.uniform(-.18,.18)
        w=rng.uniform(.089,.204)
        (pale if i%9==3 else sand).mote(x,y,26.737,w,w*rng.uniform(.58,1.08),w*.48,rng.random()*pi)
    # A few less mobile particles, pressed in along the gasket and in its
    # radiused corner. Reuse the two grain finishes from the panel.
    u=random.Random(SEED+148)
    for i in range(SEAL_MOTES):
        r=4.325+u.expovariate(4.9)
        if i%3:
            x=max(-14.8,min(14.8,u.gauss(u.choice((-11.,-8.,3.,9.)),1.81)))
            y=-14.82-r
        else:
            a=u.uniform(pi,1.5*pi)
            x,y=-14.82+r*cos(a),-14.82+r*sin(a)
        w=.046+.124*u.random()**1.98
        (pale if u.random()<.08 else sand).mote(
            x,y,H-.001,w,w*u.uniform(.37,.88),w*.53,u.uniform(0,pi))
    # Bevels break the flow of the wiping cloth. Catch a sprinkling on the
    # flat just inside the lip, concentrated near the left corner.
    for i in range(36):
        x=rng.gauss(rng.choice((-12.7,-9.8,4.5)),.64)
        y=-rng.uniform(16.13,16.89)
        w=.071+rng.random()**2*.156
        sand.mote(x,y,29.837,w,w*rng.uniform(.53,1.1),w*.39,rng.uniform(0,pi))
    pale.make('Fines',m['lint'])
    sand.make('Gasket grit',m['dust'])
    caught=Debris(rng)
    for j in range(LAMP_MOTES):
        x,y=rng.uniform(-9.6,9.6),rng.choice((-1,1))*rng.uniform(8.01,11.09)
        if j%2:
            x,y=y,x
        w=.051+rng.random()**1.93*.172
        caught.mote(x,y,TOP-1.132,w,w*rng.uniform(.5,1.1),.017,rng.uniform(0,tau))
    # Under the rim a few grains stay forever even after a wipe. One
    # thread of dark flock folded under the glass, lying on the opal.
    for x,y in ((8.31,-9.48),(-9.83,5.44),(-4.78,10.36)):
        for j in range(6):
            w=rng.uniform(.077,.243)*(1. if j<2 else .65)
            caught.mote(x+rng.gauss(0,.42),y+rng.gauss(0,.27),TOP-1.132,
                        w,w*rng.uniform(.46,1.),.027,rng.uniform(0,tau))
    caught.make('Under glass',m['scar'],SLIDE)
    wire('Key flock',[(9.88+.215*sin(4.9*t)+.054*sin(11.7*t),2.9+1.63*t,
                       TOP-1.11+.004*sin(t*21)) for t in [i/25 for i in range(26)]],
         .027,m['scar'],SLIDE,taper=True)
    # Most small crumbs stick by the countersunk screw.
    specks=Debris(rng)
    for i in range(SCREW_MOTES):
        a=rng.gauss(3.92,.642)
        r=2.67+rng.random()**2*2.29
        w=.044+rng.random()**1.36*.124
        specks.mote(GRIP_SCREWS[0][0]+r*cos(a),r*sin(a),42.299,w,w*.8,w*.41,a)
    specks.make('In screw margin',m['dust'],SLIDE)


def lint(m):
    # Fine curls of pale fibre on and immediately beside the rubber seal.
    for j,(x,y,z,theta,length,bow) in enumerate(THREADS):
        pts=[]
        for i in range(25):
            t=i/24
            u=length*t
            v=bow*(.71*sin(4.4*t+.2)+.22*cos(9.2*t)+.055*sin(18*t))
            pts.append((x+u*cos(theta)-v*sin(theta),y+u*sin(theta)+v*cos(theta),
                        z+.003+.016*sin(t*pi)+.022*sin(pi*t)**6))
        wire('Lint %d'%j,pts,[.041,.039,.031,.038][j],m['lint' if j in (0,2) else 'calcite'],taper=True)


def wear(m):
    rng=random.Random(SEED+13)
    # Bare aluminium with a thin varnish-dark perimeter exposed by two impacts.
    for x,y,z,w,a in FLECKS:
        patch=Debris(rng)
        patch.mote(x,y,z-.003,w*1.2,w*.44,.014,a)
        patch.make('Enamel breach',m['side'])
        glint=Debris(rng)
        for i in range(5):
            u=(i-2)*.145*w
            glint.mote(x+u*cos(a),y+u*sin(a),z+.008,w*rng.uniform(.3,.51),
                       w*rng.uniform(.12,.36),.018+rng.random()*.013,a)
        glint.make('Oxidised fleck',m['oxide'])
    # Gleams confined to the tracks of the corners on the polished guide.
    for j,(x,start,end) in enumerate(GUIDE_ARCS):
        path=[]
        for i in range(27):
            t=i/26
            a=radians(start+(end-start)*t)
            r=1.694+.046*sin(4*t+j)+rng.uniform(-.011,.011)
            path.append((x+r*cos(a),-11.82+r*sin(a),29.066+.016*sin(11*t+j)))
        wire('Guide wear',path,.057,m['nickel'],taper=True)
    # Bearing scar concentric with the turned end. No slip between components.
    rub=[]
    for i in range(27):
        t=i/26
        a=.13+1.91*t
        r=1.92+.042*sin(7*t)+rng.uniform(-.023,.023)
        rub.append((A+2.9+r*cos(a),-7.592,37.06+r*sin(a)))
    wire('Pin wear',rub,.076,m['oxide'],SLIDE,taper=True)


def snag(m):
    """One end of a fibre is trapped in the recess. At take-up the other
    slips off the shoe and comes to rest on the lip of the guide."""
    def path(down):
        points=[]
        for i in range(28):
            t=i/27
            x=-4.75+1.04*t+.106*sin(9*t)+.16*sin(4.22*t)-.56*down*t*t
            # Embed the fine end in the shoe by 0.01 mm at rest. At
            # release it peels back and the root stays pinched in the seat.
            y=-14.75+1.742*t+.049*sin(t*6.28)+.06*t**4-.45*down*t*t
            z=29.458+.037*sin(9.41*t)+.132*sin(pi*t)+1.08*t*t
            if down:
                u=max(0.,(t-.41)/.59)
                flat=29.458+.075*sin(pi*t)-.428*u*u*(3-2*u)
                z+=down*(flat-z)
            points.append((x,y,z))
        return points
    ob=wire('Caught fibre',path(0),.042,m['calcite'],taper=True)
    ob.shape_key_add(name='TALK_Caught')
    state=ob.shape_key_add(name='TALK_Free')
    ob.data.shape_keys.name='TALK_Fibre'
    for pt,co in zip(state.data,path(1)):
        pt.co=Vector(co)*MM
    timed(state,'value',[(1,0),(14,0),(15,.14),(16,.82),(17,1.),
                         (18,.86),(19.8,.987),(22,.967),(24,.97)],'Release')


def grip_dust(m):
    """Short deposits on the bottom of the moulding's real groove. The
    bar itself moves, so every bit of dust has to inherit the pivot."""
    rng=random.Random(SEED+713)
    tan=Debris(rng)
    dark=Debris(rng)
    for i in range(190):
        if i<33:
            x=23.17+rng.uniform(-.031,.047)
            y=max(-6.37,min(6.37,rng.gauss(-4.2,1.84)))
        else:
            a=rng.choice((26.2,28.3,32.,42.,46.4,59.1))
            x=max(23.62,rng.gauss(a,2.12))
            t=max(0.,min(1.,(47.2-x)/22.))
            y=-12+2.965+2.19*t*t*(3-2*t)+rng.uniform(-.038,.042)
            if i%5==3: y*=-1
        w=.061+rng.random()**1.9*.209
        h=.077+w*.22
        (tan if rng.random()<.13 else dark).mote(
            x,y,42.102,w,w*rng.uniform(.52,1.1),h,rng.uniform(0,tau))
    for i in range(39):
        x,y=rng.gauss(29.77,.64),rng.gauss(-5.44,.223)
        w=.059+rng.random()**2*.188
        (tan if i%7==0 else dark).mote(x,y,42.298,w,.76*w,.45*w,rng.uniform(0,pi))
    tan.make('Paddle dust',m['calcite'],SLIDE)
    dark.make('Paddle edge deposits',m['dirt'],SLIDE)


def seam_marks(m):
    """Edge knocked back during service and breaks in the lip of the
    countersink. Low build-up of dirt right beside the removable panel."""
    rng=random.Random(SEED+912)
    grit=Debris(rng)
    chalk=Debris(rng)
    nicks=Debris(rng)
    x,y=COVER_HEADS[1][:2]
    for i in range(140):
        a=rng.choice((-.56,-1.15,1.16,2.37))+rng.gauss(0,.37)
        r=2.69+rng.expovariate(1.31)
        w=.056+rng.random()**2.7*.176
        (grit if rng.random()<.81 else chalk).mote(
            x+r*cos(a),y+r*sin(a),25.997,w,w*.619,w*.57,a+.5)
    # The previous washer fretted the enamel before removal. Short uneven
    # arcs nearly concentric with the present head.
    for t0,delta,rad,amount in ((-.91,.372,2.777,9),(.758,.575,2.83,13),
                                 (2.277,.704,2.858,8),(1.474,.22,2.7,7)):
        for j in range(amount):
            a=t0+delta*j/amount+rng.gauss(0,.016)
            r=rad+rng.gauss(0,.049)
            w=rng.uniform(.12,.443)
            nicks.mote(x+r*cos(a),y+r*sin(a),25.996,w,.41*w,.032,a+pi/2)
    for i in range(251):
        # Debris catches on the flat just before it falls into the crack.
        if i%3:
            x=-45.87+rng.expovariate(2.4)
            y=max(-26.23,min(18.11,rng.gauss(rng.choice((-24.,-21.,-4.,11.)),2.61)))
        else:
            y=-30.74+rng.expovariate(3.31)
            x=rng.gauss(rng.choice((-37.,-33.,-18.,19.)),2.91)
        w=.064+rng.random()**1.82*.201
        (grit if rng.random()<.88 else chalk).mote(
            x,y,25.997,w,w*.773,w*.49,rng.uniform(0,tau))
    for i in range(22):
        x=rng.gauss(-45.79,.072)
        y=rng.gauss(-20.43,.46)
        w=rng.uniform(.114,.41)
        nicks.mote(x,y,25.991,w,.625*w,.044,rng.gauss(1.3,.36))
    nicks.make('Land scars',m['oxide'])
    chalk.make('In the seam',m['calcite'])
    grit.make('Edge debris',m['dirt'])


def cord_wake(m):
    # What catches in the rough enamel, out beyond the wiping cloth.
    # Broken footprint of the cup and a few scraps brushed along by
    # the cord. Keep the front third of the panel bare for the caption.
    rng=random.Random(SEED+614)
    grey,tan,light=[Debris(rng) for _ in range(3)]
    for i in range(48):
        a=rng.gauss(rng.choice((-1.56,-1.36,-1.27,.039,.23)),.079)
        r=27.+rng.gauss(0.,.311)
        x,y=-103.7+cos(a)*r,-1.47+sin(a)*r*.983
        w=.1+.372*rng.random()**2.6
        (tan if i%3 else grey).mote(x,y,H-.002,w,w*rng.uniform(.34,.65),
                                   .031,rng.gauss(a+pi/2,.312))
    for x0,y0,count in ((-88.,-19.,10),(-77.2,-2.3,17),(-57.4,-13.3,18),
                          (-109.3,3.6,16),(-66.5,-18.5,9),(-124.,13.,9)):
        for i in range(count):
            r=rng.expovariate(.39)
            a=rng.uniform(0.,tau)
            x=min(-48.,x0+r*cos(a))
            y=max(-34.,min(29.8,y0+r*.69*sin(a)))
            w=.069+rng.random()**2*.232
            grain=rng.choices((grey,tan,light),(7,4,1))[0]
            grain.mote(x,y,H-.002,w,w*rng.uniform(.38,.98),w*.34,
                       rng.uniform(0,tau))
    # Two small, differently curled fibres brushed clear of the joint.
    for x,y,a,l,h,r in ((-87.14,-19.46,.641,2.9,.212,.041),
                         (-57.82,-21.66,2.021,1.27,-.367,.041)):
        points=[]
        for j in range(24):
            t=j/23
            u=l*t
            v=h*(sin(5.56*t)+.71*sin(9.1*t)+.071*sin(23*t))
            points.append((x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),
                           H+.009+.016*sin(16*t)+.048*sin(3.99*t)**8))
        wire('Panel fibre',points,r,m['dust'],taper=True)
    grey.make('Panel grains',m['scratch'])
    tan.make('Sweepings',m['dust'])
    light.make('Outer fines',m['calcite'])


def use_marks(m):
    deposits(m)
    cord_wake(m)
    seam_marks(m)
    lint(m)
    snag(m)
    wear(m)
    grip_dust(m)


def build():
    global COLL, SLIDE
    COLL=bpy.data.collections.new('TALK')
    bpy.context.scene.collection.children.link(COLL)
    SLIDE=part('Carriage',None)
    # All coupled parts inherit the same translation, including between frames.
    timed(SLIDE,'location',[(f,base.cue(0,0,-k*base.KEY_THROW)[2]) for f,k in STROKE],
          'Press',2)
    m=surfaces()
    faceplate(m)
    fasteners(m)
    jack(m)
    well(m)
    key(m)
    throw_light()
    paddle(m)
    use_marks(m)
