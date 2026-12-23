"""The Eagle Has Landed • Part One, The Launch • Blender 4.5.17

One coordinate system and clock. Metres, +X east, +Y north, +Z up, XYZ radians.
Zero height is the F-1 exit plane at rest, including on the mobile launcher.
Supply short unique prefixes. Objects link to the active collection. The roots
carry the keys or point to keyed parts. No scene changes on import. The vehicle,
mesh tools and eight pigments build on the finished film's shared module.

A–C  Set scene fps to 24. Construct terrain, pad, ship and daylight once.
     t0 is range seconds at the first output frame f0. Set slow to capture
     fps divided by 24. Example for the start of a bolted engineering view

     import shared as s
     f0, f1, t0, slow = 1, 48, -3.7, 2.
     p, c, v, sun = s.pad39a(T=t0), s.cape(), s.saturn(), s.morning()
     white = s.f1_core(stack=v, T=t0, slow=slow)     # B & C only
     wash = s.flame_light(T=t0)
     for f in range(f0-round(2*24*slow), f1+2):
         t = t0 + (f-f0)/(24*slow)
         s.set_pad(p,t,f)
         s.set_cape(c,t,f)
         s.set_stack(v,t,f)
         s.set_flame_light(wash,t,f)
         s.set_f1_core(white,t,f)
     shot = dict(T=t0, frames=(f0,f1), slow=slow)
     plates = s.ice_shower(**shot)
     sparks = s.igniters(**shot)    # use deck_drops instead over +2 in C
     solids = tuple(s.flow_solids(stack=v).children)
     jets = s.launch_gas('Well', kind='close', stack=v, obstacles=solids, **shot)
     fire = s.launch_gas('Burst', kind='start', stack=v, obstacles=solids, **shot)

     Use only the volumes in view. Key source motion through their warm frames.
     Each launch_gas call runs a real bake or loads a matching cached sequence.
     Read kit/gas.py for preview, resolution, bounds and packing.
     Kinds by location
       A    vent, relief, deflector
       B–C  deflector, trench, south, north, quench (give arm=1 through 8)
       B    start + jet (or close)      C    column + steam
       D    rim and mach follow v. The separate trail stays behind.
     After aiming the camera call pad_shiver for deck, tower or metric mounts.

D–E  Replace morning with flight_sky(T=t0) and key set_flight_sky. Each frame
     call set_stack(v,t,f,flight=True). For tracking, key a parent of v at
     flight_position(t)-flight_position(t0) through the preroll. Use the same
     shot range for trail. Keep that bake in world coordinates. Add f1_core
     inside the simulated rim, thin_plume at +85 and staging around +162.
     Pass stack=v and T=t0. Sample the matching set_ function every frame.
     Pass slow=slow to thin_plume if overcranking.

E    Aft view after S-IC exits. Use saturn(parts=SV_PARTS[1:]), staging with
     solids=False, flight_sky with onboard=True and atlantic with set_atlantic.
     Keep v at the origin. Assign aft_camera(stack=v) to scene.camera.
     AFT_SLOW is 40/24. Always keep the scene clock itself at 24.

All  Use film_print once for the common CPU lens pass. No callbacks at render.
     Build and check one continuous clock at a time. Never bridge a time cut
     with interpolation. The shot team controls the framing and bake scale.
"""

import bpy, math
from math import sin, cos, pi, radians, sqrt, atan2, tau
from mathutils import Vector, Euler, Matrix, Quaternion

PORCELAIN='E8E5D9'
CARBON='18191C'
DURAL='BFC4C2'
MARE='524F4B'
KAPTON='DA9240'
OXIDE='BC482B'
PHOSPHOR='A3EC95'
CONTACT='4FA9FF'
FLAG_ASPECT=1.9
FLAG_RED='B31942'
FLAG_BLUE='193461'
FLAG_WHITE='F4F3EE'

def _rgba(hex6):
    def linear(x):
        return x / 12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    b = bytes.fromhex(hex6.lstrip('#'))
    return tuple(linear(v/255.) for v in b[:3]) + (1.,)

class _Kit:
    """Small low-overhead mesh builders. Share identical data within an assembly."""
    def __init__(self, prefix):
        self.prefix = prefix
        self.cache = {}
        self.mats = {}
        self.collection = bpy.context.collection
    def _name(self, name):
        return self.prefix + '.' + name
    def _obj(self,name,data,loc,rot,parent):
        o = bpy.data.objects.new(self._name(name),data)
        self.collection.objects.link(o)
        if parent is not None:
            o.parent=parent
        o.location=loc
        if isinstance(rot, Quaternion):
            o.rotation_mode='QUATERNION'
            o.rotation_quaternion=rot
        else:
            o.rotation_euler=rot
        return o
    def empty(self,name,loc=(0,0,0),rot=(0,0,0),parent=None):
        o=self._obj(name,None,loc,rot,parent)
        o.empty_display_size=.12
        return o
    def mat(self,name,hex6,metal=0,rough=.42,*,noise=0,bump=0):
        key=(name,hex6,metal,rough,noise,bump)
        if key in self.mats:
            return self.mats[key]
        m=bpy.data.materials.new(self._name(name))
        m.diffuse_color=_rgba(hex6)
        m.metallic=metal
        m.roughness=rough
        m.use_nodes=True
        nd=m.node_tree.nodes
        lk=m.node_tree.links.new
        p=nd.get("Principled BSDF")
        p.inputs['Base Color'].default_value=m.diffuse_color
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        if noise:
            tex=nd.new('ShaderNodeTexCoord')
            tex.location=(-970,90)
            a=nd.new('ShaderNodeTexNoise')
            a.location=(-760,90)
            a.inputs['Scale'].default_value=noise
            a.inputs['Detail'].default_value=4
            lk(tex.outputs['Object'],a.inputs['Vector'])
            v=nd.new('ShaderNodeMapRange')
            v.location=(-540,150)
            v.inputs[3].default_value=max(.01,rough-.14)
            v.inputs[4].default_value=min(1,rough+.14)
            lk(a.outputs[0],v.inputs[0])
            lk(v.outputs[0],p.inputs['Roughness'])
            if bump:
                b=nd.new('ShaderNodeBump')
                b.location=(-370,-150)
                b.inputs['Distance'].default_value=bump
                b.inputs['Strength'].default_value=.65
                lk(a.outputs[0],b.inputs['Height'])
                lk(b.outputs[0],p.inputs['Normal'])
        self.mats[key]=m
        return m
    def _bevel(self,o,width):
        if width:
            b=o.modifiers.new(self._name('edge radius'),'BEVEL')
            b.width=width
            b.segments=2
            b.limit_method='ANGLE'
            b.angle_limit=.52
            b.harden_normals=True
        return o
    def _geo(self,name,verts,faces,mat,smooth):
        data=bpy.data.meshes.new(self._name(name))
        data.from_pydata(verts,[],faces)
        if mat:
            data.materials.append(mat)
        if smooth:
            data.polygons.foreach_set('use_smooth',[True]*len(data.polygons))
        data.update()
        return data
    def mesh(self,name,verts,faces,mat,parent,smooth=False,bevel=0):
        data=self._geo(name,verts,faces,mat,smooth)
        return self._bevel(self._obj(name,data,(0,0,0),(0,0,0),parent),bevel)
    def box(self,name,loc,size,mat,parent,rot=(0,0,0),bevel=0):
        key=('box',tuple(size),mat)
        if key not in self.cache:
            x,y,z=[d*.5 for d in size]
            vv=[(u,v,w) for w in (-z,z) for u,v in ((-x,-y),(x,-y),(x,y),(-x,y))]
            ff=[(3,2,1,0),(4,5,6,7)]+[(j,(j+1)%4,(j+1)%4+4,j+4) for j in range(4)]
            self.cache[key]=self._geo(name,vv,ff,mat,False)
        return self._bevel(self._obj(name,self.cache[key],loc,rot,parent),bevel)
    def cyl(self,name,loc,r,h,mat,parent,rot=(0,0,0),n=32,bevel=0,r2=None):
        if r2 is None: r2=r
        key=('cyl',r,h,r2,n,mat)
        if key not in self.cache:
            vv=[(rad*cos(tau*j/n),rad*sin(tau*j/n),z)
                for rad,z in ((r,-h*.5),(r2,h*.5)) for j in range(n)]
            ff=[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
            ff.extend((tuple(reversed(range(n))),tuple(range(n,2*n))))
            data=self._geo(name,vv,ff,mat,False)
            if n>8:
                data.polygons.foreach_set('use_smooth',[True]*n+[False,False])
            self.cache[key]=data
        return self._bevel(self._obj(name,self.cache[key],loc,rot,parent),bevel)
    def rod(self,name,a,b,r,mat,parent,n=12,r2=None):
        a,b=Vector(a),Vector(b)
        d=b-a
        return self.cyl(name,(a+b)*.5,r,d.length,mat,parent,d.to_track_quat('Z','Y'),n,r2=r2)
    def ball(self,name,loc,r,mat,parent,scale=(1,1,1),n=24):
        key=('ball',r,tuple(scale),n,mat)
        if key not in self.cache:
            k=n//2
            vv=[(0,0,-r*scale[2])]
            for i in range(1,k):
                phi=pi*i/k-pi*.5
                vv.extend((r*scale[0]*cos(phi)*cos(tau*j/n),r*scale[1]*cos(phi)*sin(tau*j/n),
                           r*scale[2]*sin(phi)) for j in range(n))
            top=len(vv)
            vv.append((0,0,r*scale[2]))
            ff=[]
            for j in range(n):
                a,b=j+1,(j+1)%n+1
                ff.append((0,b,a))
                for i in range(k-2):
                    ff.append((a,b,b+n,a+n))
                    a+=n
                    b+=n
                ff.append((a,b,top))
            self.cache[key]=self._geo(name,vv,ff,mat,True)
        return self._obj(name,self.cache[key],loc,(0,0,0),parent)
    def tube(self,name,points,r,mat,parent,cyclic=False,res=1):
        cu=bpy.data.curves.new(self._name(name),'CURVE')
        cu.dimensions='3D'
        cu.bevel_depth=r
        cu.bevel_resolution=res
        cu.use_fill_caps=True
        cu.materials.append(mat)
        sp=cu.splines.new('POLY')
        sp.points.add(len(points)-1)
        sp.points.foreach_set('co',[v for pt in points for v in (*pt,1.)])
        sp.use_cyclic_u=cyclic
        return self._obj(name,cu,(0,0,0),(0,0,0),parent)
    def text(self,name,body,loc,height,mat,parent,rot=(pi/2,0,0),width=None):
        cu=bpy.data.curves.new(self._name(name),'FONT')
        cu.body=body
        cu.size=height/.71
        cu.align_x='CENTER'
        cu.align_y='CENTER'
        cu.resolution_u=5
        cu.materials.append(mat)
        o=self._obj(name,cu,loc,rot,parent)
        if width:
            widths={'I':.235,'T':.555,'L':.522,'S':.58,'E':.57,'A':.657,'U':.66,'W':.91,' ':.32}
            est=max(sum(widths.get(c,.635) for c in line) for line in body.splitlines())
            o.scale.x=width/(cu.size*max(est,.1))
        return o
    def flag(self,name,loc,height,parent,rot=(pi/2,0,0)):
        # Standard canton and staggered five-point stars, planar vector decal.
        mats=[self.mat('Flag.'+t,c,rough=.53) for t,c in
              (('white',FLAG_WHITE),('red',FLAG_RED),('blue',FLAG_BLUE))]
        key=('flag',height)
        if key not in self.cache:
            vv=[]; ff=[]; indices=[]
            def patch(points,index):
                a=len(vv)
                vv.extend(((x-.95)*height,(.5-y)*height,0) for x,y in points)
                ff.append(tuple(range(a,len(vv))))
                indices.append(index)
            for i in range(13):
                x=.76 if i<7 else 0
                patch([(x,(i+1)/13),(1.9,(i+1)/13),(1.9,i/13),(x,i/13)],1-i%2)
            patch([(0,7/13),(.76,7/13),(.76,0),(0,0)],2)
            for i in range(9):
                for j in range(6-i%2):
                    x=.76*(1+i%2+2*j)/12
                    y=(i+1)*7/130
                    patch([(x-rad*sin(pi*u/5),y-rad*cos(pi*u/5))
                           for u in range(10) for rad in [(.01177 if u%2 else .0308)]],0)
            data=self._geo(name,vv,ff,mats[0],False)
            for m in mats[1:]: data.materials.append(m)
            data.polygons.foreach_set('material_index',indices)
            # Raise stars just above the blue field.
            for v in list(data.vertices)[56:]:
                v.co.z=height*.0005
            self.cache[key]=data
        return self._obj(name,self.cache[key],loc,rot,parent)

def us_flag(prefix='Flag', location=(0,0,0), rotation=(pi/2,0,0), height=.19):
    """Centred 50-star flag facing -Y at default rotation. Local XY artwork."""
    return _Kit(prefix).flag('Union',location,height,None,rotation)



# S-IC LOX insulation. Visible plate proportions are reconstruction choices.
RIME='E9F1F2'
FROST_BELT=(25.33,39.12)
PLATE_SIZE=(.452,.261,.017)

def rime(prefix='Ice'):
    """Porous tank frost. Use on the body skin and detached plates."""
    k=_Kit(prefix)
    m=k.mat('Rime',RIME,0,.735,noise=16,bump=.016)
    tree=m.node_tree
    coords=next(n for n in tree.nodes if n.type=='TEX_COORD')
    coarse=next(n for n in tree.nodes if n.type=='BUMP')
    n=tree.nodes.new('ShaderNodeTexNoise')
    n.location=(-788,-338)
    n.inputs['Scale'].default_value=495.
    n.inputs['Detail'].default_value=3.4
    tree.links.new(coords.outputs['Object'],n.inputs['Vector'])
    a=tree.nodes.new('ShaderNodeBump')
    a.location=(-573,-333)
    a.inputs['Distance'].default_value=.00135
    a.inputs['Strength'].default_value=.44
    tree.links.new(n.outputs[0],a.inputs['Height'])
    tree.links.new(a.outputs['Normal'],coarse.inputs['Normal'])
    p=tree.nodes.get('Principled BSDF')
    p.inputs['Subsurface Weight'].default_value=.095
    p.inputs['Subsurface Scale'].default_value=.006
    p.inputs['Subsurface Radius'].default_value=(.63,.84,1.)
    return m

def frost_plate(prefix='Shard',location=(0,0,0),rotation=(0,0,0),*,
                seed=11,size=PLATE_SIZE,material=None):
    """One curved broken LOX plate, outward face -Y. Tap the edge with keyframes
    then let go. Instance meshes from several seeds for smaller fragments.
    To put on the tank at azimuth a from +X use yaw a+pi/2.
    """
    import random
    rng=random.Random(seed)
    k=_Kit(prefix)
    mat=material if material is not None else rime(prefix)
    w,h,d=size
    vv=[];ff=[]
    n=41
    outline=[]
    for i in range(n):
        a=(i+rng.uniform(-.27,.27))*tau/n
        t=cos(a)
        b=sin(a)
        amp=(.945+.118*sin(3*a+.86*seed)+.091*cos(7*a+.324*seed))*rng.uniform(.845,1.121)
        outline.append((.5*w*math.copysign(abs(t)**.64,t)*amp,.5*h*math.copysign(abs(b)**.67,b)*amp))
    vv=[(0,-.55*d,0)]
    for j,(scale,depth) in enumerate(((.38,-.51),(.81,-.52),(.979,-.415),(1.,-.138),(.997,.31),(.88,.5))):
        for i,(u,v) in enumerate(outline):
            x=scale*u
            z=scale*v
            y=x*x/10.06+d*(depth+rng.uniform(-.12,.12))
            vv.append((x,y,z))
            a=1+j*n+i;b=1+j*n+(i+1)%n
            if j==0:ff.append((0,a,b))
            else:ff.extend(((a-n,a,b),(b,b-n,a-n)))
    q=len(vv)
    vv.append((0,.47*d,0))
    for i in range(n):
        a=1+5*n+i;b=1+5*n+(i+1)%n
        ff.append((b,a,q))
    o=k.mesh('Flake',vv,ff,mat,None)
    o.location=location
    o.rotation_euler=rotation
    return o

def _frost_mask(k,ice,around,steps,shed):
    """Repeatable breaking edges on the same surface in A, B and C."""
    import numpy as np
    rng=np.random.default_rng(506)
    # Correlated, periodic field over the unwrapped skirt. Low values go first.
    v=np.zeros((steps+1,around))
    for nx,ny,gain in ((14,8,.75),(44,23,1.),(105,67,.68),(242,118,.38)):
        a=rng.standard_normal((ny+1,nx))
        x=np.arange(around)*nx/around
        y=np.arange(steps+1).reshape(-1,1)*(ny-.0001)/steps
        i=x.astype(int)
        j=y.astype(int)
        dx=x-i
        dy=y-j
        nxt=(i+1)%nx
        v+=gain*((1.-dy)*((1.-dx)*a[j,i]+dx*a[j,nxt])
            +dy*((1.-dx)*a[j+1,i]+dx*a[j+1,nxt]))
    v+=rng.normal(0,.18,v.shape)
    order=v.ravel().argsort()
    gp=ice.vertex_groups.new(name=k._name('Adhesion'))
    for b,indices in enumerate(np.array_split(order,256)):
        gp.add(indices.tolist(),(b+.5)/256.,'REPLACE')
    op=ice.modifiers.new(k._name('Shed'),'MASK')
    op.mode='VERTEX_GROUP'
    op.vertex_group=gp.name
    op.use_smooth=True
    op.threshold=float(shed)
    edges=ice.modifiers.new(k._name('Broken edges'),'SOLIDIFY')
    edges.thickness=PLATE_SIZE[2]
    edges.offset=-1.

class _Steel:
    """Batch fixed framing by material. No per-fastener Blender objects."""
    def __init__(self,k,parent):
        self.k=k
        self.parent=parent
        self.batch={}
    def member(self,a,b,w,m,d=None,sides=4):
        a,b=Vector(a),Vector(b)
        z=(b-a).normalized()
        if z.length<.5:return
        x=z.cross(Vector((0,0,1) if abs(z.z)<.96 else (0,1,0))).normalized()
        y=z.cross(x)
        if sides==4:
            x*=w*.5
            y*=(d or w)*.5
            ring=(-x-y,x-y,x+y,-x+y)
        else:
            ring=[(x*cos(tau*i/sides)+y*sin(tau*i/sides))*w*.5 for i in range(sides)]
        v,f=self.batch.setdefault(m,([],[]))
        j=len(v)
        v.extend(p+h for p in (a,b) for h in ring)
        f.append(tuple(j+i for i in reversed(range(sides))))
        f.append(tuple(j+i+sides for i in range(sides)))
        f.extend((j+i,j+(i+1)%sides,j+(i+1)%sides+sides,j+i+sides) for i in range(sides))
    def flush(self,name):
        for m,(v,f) in self.batch.items():
            self.k.mesh(name+'.'+m.name.split('.')[-1],v,f,m,self.parent)
        self.batch.clear()

# Launch coordinate convention. The closed base and the mound are separate.
PAD_STACK = (0.,0.,0.)
PAD_DECK = (41.10,48.80,7.62)
PAD_Z, PAD_BASE, PAD_Y, PAD_WELL = 2.8,-11.52,9.8,13.70
PAD_TRENCH = (17.7,137.,12.8)
PAD_SEA, PAD_GRADE = -26.12,-24.32
F1_DARK_LENGTH = 2.75
F1_START = (-6.1,-5.9,-6.1,-6.,-6.4)   # engine ID 1 through 5
F1_GLOW = (-4.6,-4.4,-4.6,-4.5,-4.9)  # film interpolation retaining stagger
F1_CUT = (161.63,)*4+(135.20,)
SV_II_J2_XY = tuple((2.665*cos(pi/4+i*pi/2),2.665*sin(pi/4+i*pi/2)) for i in range(4))+((0.,0.),)
SV_RING_H = 4.978
LOX_PORTS = tuple((5.321*cos(radians(t)),5.321*sin(radians(t)),39.62) for t in (-25,155))
SV_PORTS = {4:(0.,5.27,53.),5:(0.,5.27,66.),6:(0.,3.50,73.),7:(0.,3.50,84.),8:(0.,2.13,96.)}
PAD_WIND = (-3.29*sin(radians(175)), -3.29*cos(radians(175)), 0.)
PAD_SUN = (83.5,36.5)
HIGH_SUN = (84.,38.)
BEARING = 72.058
EARTH_R = 6371000.
F1_COLUMN = 14.0
LANCE_LENGTH = 390.
TRAIL_LENGTH = 600.
WARM_WHITE = 'EEECE2'
LEGEND = 'B92822'

def enamel(prefix='White'):
    """Porcelain on the flown vehicle."""
    return _Kit(prefix).mat('Enamel',PORCELAIN,.08,.39,noise=6,bump=.0004)

def roll_black(prefix='Black'):
    return _Kit(prefix).mat('Roll',CARBON,.05,.47,noise=9,bump=.00036)

def dural(prefix='Alloy'):
    return _Kit(prefix).mat('Titanium',DURAL,.78,.35,noise=4,bump=.00056)

def oxide(prefix='Paint'):
    return _Kit(prefix).mat('Lead oxide',OXIDE,.24,.48,noise=12,bump=.0009)

def _sockets(k,par,numbers):
    """Matching receiver faces on the +Y meridian at the carrier stations."""
    zinc=k.mat('Plate','A7A79C',.68,.36)
    cover=k.mat('Base',PORCELAIN,.2,.46)
    seal=k.mat('Seals',CARBON,.18,.53)
    for i in numbers:
        _,y,z=SV_PORTS[i]
        k.box('Connection '+str(i),(0,y-.172,z),(1.018,.234,.76),cover,par,bevel=.034)
        k.box('Receiver',(0,y-.052,z),(.954,.067,.633),zinc,par,bevel=.018)
        for x in (-.31,0,.31):
            k.rod('Insulator',(x,y-.027,z),(x,y,z),.117,seal,par,n=24)
            k.rod('Bore',(x,y,z),(x,y+.001,z),.076,zinc,par,n=24)
        for x in (-.424,.424):
            for dz in (-.253,.253):
                k.rod('Nut',(x,y-.021,z+dz),(x,y-.004,z+dz),.029,seal,par,n=6)

# CSM-107 · From aft service module rim forward along +Z. Metres.
CSM_DIAMETER = 3.912
CSM_SM_Z = (0., 3.937, 4.597)
CSM_CM_Z = (4.115, 7.506)
CSM_DOCK_Z = 6.970
CSM_PROBE_EXTENSION = .680
CSM_BELL_Z = -2.80
CSM_BELL_DIAMETER = 2.50
CSM_DISH_DIAMETER = .79
CSM_HATCH_WINDOW = .230
CSM_HATCH_Z = 5.815
CSM_HATCH_ANGLE = radians(33)


def _csm_shell(k, name, profile, mat, parent, n=96):
    """Lathe radius,z pairs from bottom to top. Assign flats to separate rings."""
    v = [(r*cos(i*tau/n), r*sin(i*tau/n), z) for r,z in profile for i in range(n)]
    f = [(j+i, j+(i+1)%n, j+(i+1)%n+n, j+i+n)
         for j in range(0,len(v)-n,n) for i in range(n)]
    return k.mesh(name,v,f,mat,parent,smooth=True)


def columbia(prefix='CSM', location=(0,0,0), rotation=(0,0,0),
             covered=True, deployed=False, probe=True):
    """CSM exterior. Origin at aft rim, +Z toward nose, side hatch at -Y.
    From nose with +Y up, umbilical above, HGA upper left. Empty 'HGA'
    rotates in local X from 0 (stowed) to -pi/2 (deployed). 'DishHead'
    gimbals independently. 'Probe' translates down its local Z on capture.
    Docked use probe=False and align Z=6.970 to the LM mating plane.
    covered=True includes the BPC, folding antenna, no probe or EVA light.
    The white 'BPC' is separable. Swap to uncovered state at LES jettison
    for the deployed probe and floodlight.
    """
    k = _Kit(prefix)
    root = k.empty('Root',location,rotation)
    if covered:
        deployed = probe = False
    sm = k.empty('SM',parent=root)
    cm = k.empty('CM',parent=root)
    aluminum = k.mat('Brushed shell',DURAL,.78,.32,noise=108,bump=.000075)
    darkal = k.mat('Anodized sheet','9CA5A8',.76,.36,noise=102,bump=.00007)
    satin = k.mat('Dull tooling','818A89',.71,.43)
    steel = k.mat('Bright fasteners','E2E2D8',.94,.20)
    black = k.mat('Thermal paint',CARBON,.12,.53)
    gasket = k.mat('Sealant','37393B',.27,.39)
    white = k.mat('Radiator','ECECE5',.11,.32,noise=75,bump=.00007)
    dullwhite = k.mat('Ceramic bands',PORCELAIN,.22,.36)
    mirror = k.mat('Aluminized tape','D9E2E4',.974,.118,noise=13,bump=.00038)
    mirror2 = k.mat('Tape lap','CFD6D9',.956,.145,noise=11,bump=.00035)
    for m in (mirror,mirror2):
        # Long silver streaks bend slightly at the tape laps.
        for node in m.node_tree.nodes:
            if node.type=='MAP_RANGE':
                node.inputs[3].default_value=m.roughness-.038
                node.inputs[4].default_value=m.roughness+.038
    copper = k.mat('Thermal interface','AC714F',.69,.33)
    glass = k.mat('Coated glass','132330',.56,.087)
    titanium = k.mat('Titanium skirt','687581',.56,.43,noise=34,bump=.00011)
    darkjet = k.mat('Niobium','514E4D',.56,.42,noise=84,bump=.00008)
    inside = k.mat('Nozzle interior','2A2829',.42,.55,noise=66,bump=.000065)
    foil = k.mat('Shielding','C7B594',.76,.33,noise=37,bump=.003)
    rect, cyl, line, rod = k.box, k.cyl, k.tube, k.rod
    def radial(a,r,z):
        return (r*sin(a), -r*cos(a), z)
    def arc(name, a, width, lo, hi, rad, mat, par=sm, r2=None):
        # Curved skins. Resolve even very thin relief with smooth normals.
        n = max(2,math.ceil(abs(width)*55))
        span = [a+width*(j/n-.5) for j in range(n+1)]
        v = [radial(t,rad,lo) for t in span]+[radial(t,rad if r2 is None else r2,hi) for t in span]
        faces=[(i,i+1,i+n+2,i+n+1) for i in range(n)]
        # Return side flanges so that grazing views have a closed silhouette.
        t=.012 if rad<1.965 else .024
        for ind in (0,n+1):
            base=len(v)
            v.extend(radial(a,rad-t,lo if ind==0 else hi) for a in span)
            for i in range(n):
                f=(ind+i,base+i,base+i+1,ind+i+1)
                faces.append(f if ind==0 else tuple(reversed(f)))
        faces.extend([(0,n+1,3*n+3,2*n+2),(n,3*n+2,4*n+3,2*n+1)])
        # Split the return flanges from the visible cylindrical sheet.
        edge=len(v)
        v.extend(v[:2*(n+1)])
        faces[:n]=[tuple(t+edge for t in f) for f in faces[:n]]
        piece=k.mesh(name,v,faces,mat,par)
        piece.data.polygons.foreach_set('use_smooth',[True]*n+[False]*(len(faces)-n))
        return piece
    def ring(name,z,r,h,mat,par=sm):
        return arc(name,0,tau,z-h/2,z+h/2,r,mat,par)
    def band(name,z,r,thick,mat,par=sm):
        return line(name,[radial(i*tau/144,r,z) for i in range(144)],thick,mat,par,cyclic=True)
    def studs(name,sites,mat,par,size=.009):
        # One mesh for a large field of flush countersunk fasteners.
        v,f = [],[]
        for a,r,z in sites:
            j = len(v)
            for s in (0,.003):
                for i in range(6):
                    q = tau*i/6
                    v.append(radial(a+cos(q)*size/r, r+s, z+size*sin(q)))
            f.extend([(j+i,j+(i+1)%6,j+(i+1)%6+6,j+i+6) for i in range(6)])
            f.append(tuple(range(j+6,j+12)))
        return k.mesh(name,v,f,mat,par)

    # Seamed satin barrel and the collar which overlaps the CM aft shield.
    r = CSM_DIAMETER/2
    cyl('Pressure bay',(0,0,1.971),r-.012,3.942,gasket,sm,n=192)
    cyl('Fairing core',(0,0,4.261),1.961,.646,satin,sm,n=192)
    ports = []
    angle = radians(-45)
    for i,w in enumerate((50,70,60)*2):
        width = radians(w)
        for j in range(3):
            a = angle+width*(j+.5)/3
            arc('Sector %d'%(i+1),a,width/3-.0014,.034,3.936,r,
                darkal if (i,j) in ((4,0),(1,2),(2,0),(5,1)) else aluminum)
        arc('Splice',angle,.012,.049,3.93,r+.003,satin)
        ports.extend((angle+d,r+.004,.07+u*.068) for d in [-.009,.009] for u in range(57))
        angle += width
    for z,s,t,m in ((.033,.012,.05,steel),(.297,.005,.027,satin),(.312,.008,.015,steel),
                    (1.466,.008,.014,steel),(1.493,.005,.018,gasket),
                    (3.9,.007,.044,white),(3.953,.031,.037,steel),(4.566,.031,.036,steel)):
        ring('Circumferential splice',z,r+s,t,m)
    ports.extend((i*tau/168,r+.001,z) for i in range(168) for z in (.078,.22,1.525,3.842))
    studs('Panel rivets',ports,steel,sm,.0075)
    for i in range(16):
        a = (i+.5)*tau/16
        power = (i%2 == 0)
        arc('Power radiator' if power else 'Fairing sheet',a,tau/16-.003,3.983,4.543,
            1.979,white if power else aluminum)
        if power:
            for j in range(5):
                z = 4.014+.113*j
                arc('Forward cell',a,tau/16-.012,z,z+.04,1.985,dullwhite)
                arc('Cell shadow',a,tau/16-.012,z,z+.009,1.986,satin)
        else:
            for s in (-1,1):
                arc('Foil border',a+s*.125,.010,3.982,4.54,1.982,dullwhite)
            arc('Access door',a,.11,4.188,4.317,1.981,satin)
            arc('Door face',a,.105,4.193,4.312,1.984,aluminum)
    # Opposed white cabin radiator banks. The gap between them is visible
    # as the craft rolls. Separate ribs pick up the long grazing highlight.
    for a in (radians(80),radians(260)):
        width=1.49
        arc('Cabin radiator',a,width,.333,1.449,r+.011,white)
        for j in range(7):
            z = .368+.151*j
            arc('Heat tube',a,width-.011,z,z+.072,r+.022,white)
            arc('Tube edge',a,width-.011,z,z+.013,r+.023,satin)
        studs('Rib ties',[(a+d,r+.024,.406+j*.151) for d in (-.581,0,.581) for j in range(7)],satin,sm)
    for i in range(56):
        a=i*tau/56
        if min(abs((a-b+pi)%tau-pi) for b in (radians(80),radians(260)))>.75:
            arc('Rear stiffener',a,.013,.327,1.443,r+.008,satin)
    for i in range(8):
        a=(i+.5)*pi/4
        arc('Service hatch',a,.147,1.682,1.978,r+.004,satin)
        arc('Flush cover',a,.142,1.689,1.971,r+.006,aluminum)
        for z in (1.72,1.948):
            arc('Latch',a+.047,.029,z,z+.018,r+.008,dullwhite)
    for a in (pi/4,pi*1.25):
        holder = k.empty('Nationality',rot=(0,0,a),parent=sm)
        arc('White field',0,.418,3.449,3.89,r+.009,white,holder)
        # Individually set on cylinder, avoiding a flat floating name board.
        for z,word in ((3.773,'UNITED'),(3.558,'STATES')):
            for j,ch in enumerate(word):
                theta = radians(((-8.85,-5.1,-2.15,.8,4.45,8.18) if word=='UNITED' else (-9.48,-5.78,-2.16,1.79,5.68,9.44))[j])
                glyph=k.text('Drum letters',ch,radial(theta,r+.011,z),.150,black,holder,
                       rot=(pi/2,0,theta),width=.051 if ch=='I' else (.107 if word=='UNITED' else .111))
                glyph.data.offset=.0031
        k.flag('National colors',(0,-r-.005,3.308),.19,holder)
    # Fastened service plates and bright right-angle splices.
    rivets=[]
    for i in range(4):
        angle=i*pi/2
        for side in (-1,1):
            a=angle+side*.17
            arc('Axial seam',a,.006,1.56,3.86,r+.006,satin)
            rivets.extend((a+side*.011,r+.007,1.599+.062*j) for j in range(37))
            arc('Aft splice',angle+side*.088,.164,1.56,1.575,r+.007,dullwhite)
        for u,z in ((-.096,2.082),(-.096,2.556),(.094,3.627)):
            a=angle+u
            cyl('Flush socket',radial(a,r+.012,z),.105,.007,satin,sm,(pi/2,0,a),n=48)
            cyl('Face plate',radial(a,r+.017,z),.094,.006,aluminum,sm,(pi/2,0,a),n=48)
            rivets.extend((a+.042*sin(tau*j/10),r+.022,z+.082*cos(tau*j/10)) for j in range(10))
        for z in (2.31,3.426):
            arc('Panel joint',angle,.338,z,z+.008,r+.005,satin)
            rivets.extend((angle-.14+.02*j,r+.006,z-.019) for j in range(15))
    studs('Panel fasteners',rivets,steel,sm,.008)
    # Small white VHF scimitars curl above the shell.
    for a in (radians(42),radians(222)):
        holder = k.empty('VHF',radial(a,r,2.008),(0,0,a),sm)
        rect('Feed block',(0,-.014,.166),(.088,.047,.128),gasket,holder,bevel=.011)
        profile = [(-.027,.208),(-.06,.20),(-.166,.082),(-.204,-.004),
                   (-.218,-.096),(-.207,-.184),(-.154,-.294),(-.164,-.205),
                   (-.145,-.125),(-.078,.05),(-.033,.086)]
        v=[(x,y,z) for x in (-.018,.018) for y,z in profile]
        n=len(profile)
        k.mesh('Scimitar',v,[tuple(range(n)),tuple(reversed(range(n,2*n)))]+
               [(i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n)],white,holder,bevel=.005)

    # 4 x 4 RCS motors, dark inside the thin bells.
    for i in range(4):
        a = i*pi/2
        unit = k.empty('Quad %s'%'ABCD'[i],radial(a,r,3.02),(0,0,a),sm)
        rect('Hardpoint',(0,-.012,0),(.312,.106,.459),satin,unit,bevel=.021)
        rect('Quilt',(0,-.092,0),(.278,.164,.412),white,unit,bevel=.024)
        rect('Manifold',(0,-.21,0),(.219,.215,.308),darkal,unit,bevel=.013)
        rect('White cover',(0,-.318,0),(.192,.047,.252),white,unit,bevel=.011)
        for s in (-1,1):
            for t in (-1,1):
                cyl('Retainer',(.083*s,-.344,.105*t),.011,.011,steel,unit,(pi/2,0,0),n=6)
        for j in range(4):
            axis=Vector((sin(j*pi/2),-.15,cos(j*pi/2))).normalized()
            motor=k.empty('Jet %d'%(j+1),Vector((0,-.203,0))+axis*.145,
                          axis.to_track_quat('Z','Y'),unit)
            cyl('Chamber',(0,0,.039),.052,.09,steel,motor)
            _csm_shell(k,'Jet bell',[(.027,.066),(.043,.121),(.065,.19),(.073,.254)],
                       darkjet,motor,32)
            _csm_shell(k,'Bore',[(.071,.254),(.062,.19),(.04,.121),(.023,.073)],black,motor,32)
            cyl('Throat',(0,0,.083),.029,.009,inside,motor)
            band('Mouth',.254,.072,.0026,steel,motor)

    # Aft heat shield, gimbal ring and the two materials of the service bell.
    cyl('Aft shield',(0,0,-.037),1.899,.119,aluminum,sm,n=128,bevel=.021)
    for i in range(6):
        a = radians(15+60*i)
        k.ball('Aft dome',radial(a,1.088,-.054),.68,foil,sm,scale=(1,1,.39),n=32)
        cylinder = k.empty('Aft fitting',radial(a,1.695,-.112),(0,0,a),sm)
        cyl('Socket',(0,0,0),.128,.084,satin,cylinder)
        cyl('Plug',(0,0,-.048),.086,.018,gasket,cylinder)
        for d in range(5):
            cyl('Pin',radial(tau*d/5,.054,-.061),.018,.017,steel,cylinder,n=8)
    cyl('SPS boot',(0,0,-.147),.663,.215,darkjet,sm,n=96,bevel=.036)
    motor = k.empty('SPS',parent=sm)
    lower=[(1.266,CSM_BELL_Z),(1.225,-2.51),(1.158,-2.10),(1.104,-1.852),(1.008,-1.478)]
    upper=[(1.008,-1.478),(.914,-1.16),(.80,-.84),(.684,-.565),(.467,-.161)]
    _csm_shell(k,'Titanium extension',lower,titanium,motor,144)
    _csm_shell(k,'Niobium extension',upper,darkjet,motor,144)
    _csm_shell(k,'Dark divergent',[(rr-.016,z) for rr,z in reversed(lower+upper[1:])],inside,motor,144)
    cyl('SPS throat',(0,0,-.24),.504,.01,black,motor,n=96)
    for rr,z,thick,mat in ((1.258,-2.8,.011,satin),(1.266,-2.779,.016,gasket),
                           (1.011,-1.478,.023,gasket),(1.014,-1.45,.007,satin),
                           (.802,-.84,.004,satin),(.684,-.565,.004,satin)):
        band('SPS hoop',z,rr,thick,mat,motor)
    # Folding four-reflector S-band assembly. Arm hangs parallel to SPS
    # when stowed. Rx=-90 lifts it to the radial working position.
    az = k.empty('Antenna axis',rot=(0,0,-3*pi/4),parent=sm)
    rect('HGA hinge bed',(0,-1.506,-.108),(.317,.364,.146),darkal,az,bevel=.032)
    hga = k.empty('HGA',(0,-1.506,-.183),(-pi/2 if deployed else 0,0,0),az)
    cyl('Hinge',(0,0,0),.105,.426,steel,hga,(0,pi/2,0))
    rect('Boom',(0,0,-.713),(.109,.108,1.424),dullwhite,hga,bevel=.008)
    for s in (-1,1):
        rod('Feed cable',(.061*s,0,-.021),(.061*s,0,-1.463),.014,satin,hga)
    for z in (.121,.591,1.219,1.371):
        rect('Boom band',(0,0,-z),(.169,.144,.036),steel,hga,bevel=.004)
    head = k.empty('DishHead',(0,0,-1.445),(pi/2,0,0),hga)
    rect('Central feed',(0,0,.139),(.28,.28,.302),white,head,bevel=.01)
    rect('Feed face',(0,0,.292),(.248,.248,.009),satin,head)
    head_mat = k.mat('Mesh reflectors','393D3E',.66,.40)
    # Subpixel screen mesh transmits some light. The ribs stay opaque.
    nd = head_mat.node_tree.nodes
    lk = head_mat.node_tree.links.new
    fade = nd.new('ShaderNodeMixShader')
    fade.inputs[0].default_value=.47
    clear = nd.new('ShaderNodeBsdfTransparent')
    lk(clear.outputs[0],fade.inputs[2])
    lk(nd.get('Principled BSDF').outputs[0],fade.inputs[1])
    lk(fade.outputs[0],nd.get('Material Output').inputs[0])
    for i,(x,y) in enumerate(((-.412,.412),(.412,.412),(.412,-.412),(-.412,-.412))):
        dish = k.empty('Dish %d'%(i+1),(x,y,0),parent=head)
        rod('Dish yoke',(0,0,-.04),(-x,-y,.002),.024,satin,dish)
        cyl('Receiver',(0,0,-.01),.069,.095,steel,dish)
        profile=[(.021,.005)]+[(.395*j/9,.005+.113*(j/9)**2) for j in range(1,10)]
        _csm_shell(k,'Reflector',list(reversed(profile)),head_mat,dish,48)
        band('Wire rim',.118,.395,.005,black,dish)
        for j in range(8):
            line('Parabolic rib',[radial(j*tau/8,rr,z) for rr,z in profile],.0047,black,dish)
        cyl('Feed horn',(0,0,.155),.019,.295,white,dish,r2=.032)
        cyl('Horn cap',(0,0,.307),.036,.023,steel,dish)

    # CM shoulder, then conical sheets of silver thermal-control tape.
    # The buried portion of the convex shield is hidden in the fairing.
    _csm_shell(k,'Rounded shoulder',[(1.924,4.533),(1.957,4.551),(1.962,4.607),
                                   (1.947,4.665),(1.92,4.709)],mirror,cm,192)
    band('CM separation seam',4.592,1.962,.016,black,cm)
    slope = math.tan(CSM_HATCH_ANGLE)
    def cone(z):
        return 1.920-slope*(z-4.709)
    # Narrow strips in axial runs, with alternating lap roughness and
    # a small break at the forward heatshield seam.
    for lo,hi in ((4.709,6.337),(6.337,6.872)):
        N = 180 if lo<6 else 104
        step = tau/N
        a = [t*step+d for t in range(N) for d in (0,.980*step)]
        row = len(a)
        points = [radial(t,cone(z),z) for z in (lo,hi) for t in a]
        faces = [(i,(i+1)%row,(i+1)%row+row,i+row) for i in range(row)]
        shell = k.mesh('Kapton strips',points,faces,mirror,cm,smooth=True)
        shell.data.materials.append(mirror2)
        shell.data.materials.append(mirror2)
        for f in shell.data.polygons:
            f.material_index = 2 if f.index%2 else (1 if f.index%14==0 else 0)
    band('Forward heatshield seam',6.337,cone(6.337),.009,gasket,cm)
    band('Seal',6.363,cone(6.363),.008,steel,cm)

    # Raised housing spanning SM/CM seam, opposite the hatch.
    bridge = k.empty('Umbilical',rot=(0,0,pi),parent=sm)
    yz = [(-1.908,3.97),(-2.049,4.019),(-2.138,4.136),(-2.162,4.267),
          (-2.139,4.445),(-1.879,5.086),(-1.808,5.156),(-1.597,5.144)]
    v = [(x,y,z) for x in (-.217,.217) for y,z in yz]
    n = len(yz)
    k.mesh('Umbilical fairing',v,[tuple(range(n)),tuple(reversed(range(n,2*n)))]+
           [(i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n)],aluminum,bridge,bevel=.026)
    for s in (-1,1):
        line('Folded border',[(s*.218,y,z) for y,z in yz[1:-1]],.011,steel,bridge)
    rect('Connector',(0,-2.154,4.284),(.334,.035,.146),satin,bridge,bevel=.012)

    def patch(parent,angle,z):
        return k.empty('Aperture',radial(angle,cone(z),z),(-CSM_HATCH_ANGLE,0,angle),parent)
    def side_disk(name,frame,x,z,depth,r,mat,h=.007,n=32):
        return cyl(name,(x,-depth,z),r,h,mat,frame,(pi/2,0,0),n=n)
    if not covered:
        hatch=patch(cm,0,CSM_HATCH_Z)
        # Trapezoid with radiused corners, wrapped to the conical shell.
        def hatch_pt(x,t,d):
            z=CSM_HATCH_Z+t*cos(CSM_HATCH_ANGLE)
            return radial(x/cone(z),cone(z)+d,z)
        perimeter = [(-.445,-.505),(-.486,-.454),(-.407,.307),(-.353,.351),
                     (.353,.351),(.407,.307),(.486,-.454),(.445,-.505)]
        for d,size,m in ((.016,.014,gasket),(.027,.009,steel)):
            outline = []
            for i,(x,t) in enumerate(perimeter):
                u,v = perimeter[(i+1)%len(perimeter)]
                outline.extend(hatch_pt(x+(u-x)*s/32,t+(v-t)*s/32,d) for s in range(32))
            line('Hatch rebate',outline,size,m,cm,cyclic=True)
        for s in (-1,1):
            for t in (-.30,.07):
                rect('Latch',hatch_pt(s*.351,t,.025),(.087,.056,.117),aluminum,cm,
                     rot=(-CSM_HATCH_ANGLE,0,s*.286),bevel=.011)
                rect('Latch strike',hatch_pt(s*.351,t,.062),(.048,.016,.056),satin,cm,
                     rot=(-CSM_HATCH_ANGLE,0,s*.286),bevel=.006)
        rect('Door handle',(0,-.041,-.249),(.335,.052,.055),dullwhite,hatch,bevel=.01)
        for radius,dep,mat in ((.168,.013,satin),(.157,.022,steel),(.126,.028,gasket),
                               (CSM_HATCH_WINDOW/2,.034,glass)):
            side_disk('Hatch window',hatch,0,0,dep,radius,mat,n=64)
        for i in range(16):
            side_disk('Bezel bolt',hatch,.145*sin(tau*i/16),.145*cos(tau*i/16),.029,.007,satin,n=8)
        # Side windows are squared. Two forward lights have chamfered tips.
        for sign in (-1,1):
            side=patch(cm,sign*radians(64),5.53)
            for d,w,m in ((.008,.437,satin),(.018,.413,steel),(.027,.356,gasket),(.034,.33,glass)):
                rect('Side window',(0,-d,0),(w,.022,w),m,side,bevel=.009)
            for i in (-1,1):
                for j in (-1,1):
                    side_disk('Clamp',side,.19*i,.19*j,.033,.012,darkal,n=8)
            fw=patch(cm,sign*radians(32),5.795)
            outline=[(-.11,-.128),(-.094,-.165),(.102,-.165),(.102,.153),
                     (.067,.165),(-.11,.006)]
            for d,g,m in ((.01,1.46,aluminum),(.02,1.35,steel),(.027,1.14,gasket),(.034,1.,glass)):
                points=[(x*sign*g,-d,z*g) for x,z in outline]
                k.mesh('Rendezvous glass',points,[tuple(range(6)) if sign>0 else tuple(reversed(range(6)))],m,fw)
            for i in (-1,1):
                side_disk('Bezel bolt',fw,.136*i,-.207,.025,.009,satin,n=8)
            # Paired flush orifices around the CM.
            for azim,z in ((4,4.865),(88,4.88),(176,6.468),(128,6.451)):
                port=patch(cm,sign*radians(azim),z)
                side_disk('Jet ferrule',port,0,0,.009,.072,darkjet)
                side_disk('Jet lip',port,0,0,.015,.062,copper)
                side_disk('CM jet',port,0,0,.021,.048,black)
            for a in (29,49,110):
                panel=patch(cm,sign*radians(a),5.04)
                rect('Flush access',(0,-.005,0),(.298,.012,.308),mirror2,panel,bevel=.005)
                rect('Seal tape',(0,-.013,0),(.261,.008,.267),mirror,panel)
                for j in (-1,1):
                    side_disk('Latch',panel,.113*j,.123,.021,.013,black,n=12)
        # Tunnel and nose ring with retaining clips and probe tripod.
        cyl('Docking tunnel',(0,0,6.599),.491,.27,darkal,cm,n=96,bevel=.012)
        cyl('Forward hatch',(0,0,6.724),.431,.023,aluminum,cm,n=96)
        cyl('Recess',(0,0,6.742),.398,.01,gasket,cm,n=96)
        cyl('Hatch cap',(0,0,6.756),.361,.019,steel,cm,n=96)
        if not covered:
            # EVA floodlight at four o'clock in the hatch-down nose view.
            a = radians(61)
            lamp = k.empty('EVA light',radial(a,cone(5.185),5.185),(0,0,a),cm)
            rect('Shoe',(0,0,0),(.106,.097,.13),darkal,lamp,bevel=.014)
            rod('Mast',(0,0,0),(0,-1.132,.733),.0098,steel,lamp)
            rod('Reflector',(0,-1.132,.733),(0,-1.141,.775),.023,white,lamp,r2=.031)
        _csm_shell(k,'Docking collar',[(.48,6.70),(.518,6.825),(.518,6.966),
                    (.515,CSM_DOCK_Z),(.411,CSM_DOCK_Z),(.406,6.958),(.406,6.727)],steel,cm,112)
        for z,rr,m in ((6.812,.512,black),(6.856,.518,copper),(6.923,.517,gasket),
                       (6.964,.476,copper),(6.964,.435,gasket)):
            band('Tunnel seal',z,rr,.006,m,cm)
        for i in range(12):
            a=(i+.5)*tau/12
            rect('Docking latch',radial(a,.394,6.828),(.069,.053,.126),satin,cm,
                 rot=(0,0,a),bevel=.008)
            cyl('Latch pivot',radial(a,.393,6.904),.022,.076,steel,cm,(0,pi/2,a))
            cyl('Ring fastener',radial(a,.494,6.969),.012,.002,darkal,cm,n=8)
        if probe:
            carriage=k.empty('Probe',(0,0,CSM_DOCK_Z),parent=cm)
            cyl('Shaft',(0,0,.223),.047,.72,steel,carriage)
            cyl('Guide tube',(0,0,.032),.076,.329,darkal,carriage,bevel=.008)
            for i in range(3):
                a=i*tau/3
                rod('Swivel',radial(a,.312,-.15),radial(a,.278,.244),.021,satin,carriage)
                rod('Capture strut',radial(a,.278,.244),(0,0,.563),.024,steel,carriage)
                rod('Damper',radial(a,.289,-.134),(0,0,.173),.03,darkal,carriage)
                k.ball('Clevis',radial(a,.278,.244),.033,darkjet,carriage,n=12)
                k.ball('Latch',radial(a,.057,.606),.025,steel,carriage,n=12)
            cyl('Probe head',(0,0,.598),.07,.09,darkal,carriage,bevel=.009)
            cyl('Pilot',(0,0,.66),.055,.04,steel,carriage,r2=.024,bevel=.004)
    if covered:
        bpc=k.empty('BPC',parent=root)
        cover=k.mat('Glass cloth','EEECE2',.016,.46,noise=124,bump=.00012)
        def cloth(z):
            return 1.994-(z-4.68)*.54
        _csm_shell(k,'Boost protection',[(1.987,4.545),(1.994,4.68),
                   (cloth(7.50),7.50)],cover,bpc,192)
        cyl('Nose plug',(0,0,7.497),cloth(7.50),.018,cover,bpc,n=96)
        band('BPC hem',4.60,1.997,.017,dullwhite,bpc)
        for z in (4.73,6.30,7.446):
            band('BPC seam',z,cloth(z)+.004,.009,dullwhite,bpc)
        for i in range(8):
            a=(i+.5)*tau/8
            rod('Panel seam',radial(a,cloth(4.73),4.73),radial(a,cloth(7.45),7.45),.016,dullwhite,bpc)
        for a in (-1.117,-.559,0,.559,1.117):
            z=5.525 if abs(a)>.9 else 5.795
            support=k.empty('BPC glazing',radial(a,cloth(z)+.008,z),(-math.atan(.54),0,a),bpc)
            if a==0:
                side_disk('Hatch seal',support,0,0,.015,.164,dullwhite)
                side_disk('Hatch glass',support,0,0,.022,.115,glass)
            else:
                rect('Cover pad',(0,-.009,0),(.371,.027,.384),dullwhite,support,bevel=.009)
                rect('Pane',(0,-.026,0),(.324,.012,.337),
                     glass if a==-1.117 else cover,support,bevel=.005)
    return root

# SA-506. +X east = position I, +Y north = II.
SV_TIP = 110.646
SV_BASE_DIAMETER = 10.06
SV_FIN_SPAN = 19.20
SV_III_DIAMETER = 6.60
SV_CUTS = (42.656, 47.634, 72.691, 87.767, 94.232)
SV_F1_RING = 4.6215
SV_F1_EXIT = 3.64
SV_J2_EXIT = 1.96
SV_F1_XY = tuple((SV_F1_RING*cos(pi/4+i*pi/2), SV_F1_RING*sin(pi/4+i*pi/2))
                 for i in range(4))+((0.,0.),)  # engine numbers 1–5
SV_II_J2_Z = 42.24
SV_III_J2_Z = 67.18
SV_LM_Z = 84.68
SV_PARTS = ('SIC','Ring','SII','SIVB','SLA','CSM','LES')

def saturn(prefix='SV', location=(0,0,0), rotation=(0,0,0), *,
           parts=SV_PARTS, frost=True, shed=0.):
    """Saturn V, AS-506. Metres up from F-1 rims, +Y to tower. Prefix.name throughout.

    Default whole stack with Columbia under the boost cover and LES. Subsets
    retain their stations. SIC, Ring, SII, SIVB and LES pivot around local Z
    stations 21.328, 45.145, 57.9, 78.94 and 104.762. Use set_stack() to key
    rise, attitude, shedding and separation. Use frost_plate() for debris.
    """
    import random
    rng=random.Random(506)
    k=_Kit(prefix)
    root=k.empty('Stack',location,rotation)
    root['stack_prefix']=prefix
    root['origin']=tuple(location)
    root['basis']=tuple(rotation)
    w=enamel(prefix)
    b=roll_black(prefix)
    seam=k.mat('Seam','747779',.46,.42)
    off=k.mat('Stringers','D9D7CD',.21,.43)
    red=k.mat('Legend',LEGEND,.07,.39)
    sl=dural(prefix)
    wall=k.mat('Inboard','776F60',.64,.42,noise=2,bump=.0008)
    heat=k.mat('HeatShield','635D56',.7,.43,noise=5,bump=.003)
    duct=k.mat('BrightMetal','D7D7CF',.82,.21,noise=6,bump=.001)
    jacket=k.mat('Blanket','C3C0B8',.77,.32,noise=22,bump=.011)
    carbon=k.mat('Throat','252424',.55,.56,noise=23,bump=.001)
    nozzle=k.mat('Nozzle','67635F',.73,.32,noise=15,bump=.0007)
    frostmat=rime(prefix)
    roll=(b,w)*4
    q=pi/2
    def pos(r,t,z):
        return (r*cos(t),r*sin(t),z)
    def frame(name,z):
        pivot=k.empty(name,(0,0,z),parent=root)
        return k.empty(name+'.Datum',(0,0,-z),parent=pivot)
    def skin(p,name,profile,m,n=192,*,flute=0,smooth=True,ripple=False):
        # Profile order (z, radius), ascending for outside walls, descending inside.
        verts=[]; faces=[]
        multi=isinstance(m,tuple)
        if flute:
            rad=[0,.028,.028,0]
            angles=[(j+d)*tau/flute for j in range(flute) for d in (0,.12,.33,.45)]
            n=len(angles)
        else:
            angles=[tau*j/n for j in range(n)]
        for i,(z,r) in enumerate(profile):
            for j,t in enumerate(angles):
                rr=r+(rad[j%4] if flute else 0)
                if ripple:
                    rr+=.011*sin(25*t+z*6)*cos(7*t-11*z)+rng.uniform(-.008,.008)
                verts.append(pos(rr,t,z))
                if i:
                    a=(i-1)*n+j; c=(i-1)*n+(j+1)%n
                    faces.append((a,c,c+n,a+n))
        o=k.mesh(name,verts,faces,m[0] if multi else m,p,smooth=smooth and not flute)
        if multi:
            slots=list(dict.fromkeys(m))
            for mat in slots[1:]: o.data.materials.append(mat)
            idx=[slots.index(m[int(t*len(m)/tau)%len(m)]) for t in angles]
            o.data.polygons.foreach_set('material_index',idx*(len(profile)-1))
        return o
    def band(p,z,r,h,m,n=192):
        d=min(h*.27,.017)
        return skin(p,'Strake',[(z-h/2,r-d*1.8),(z-h/2+d,r),
                    (z+h/2-d,r),(z+h/2,r-d*1.8)],m,n)
    def ribs(p,r,z0,z1,count,m,width=.055,depth=.095,r2=None):
        # One mesh for a complete run of internal stiffeners.
        vv=[]; ff=[]
        if r2 is None: r2=r
        for i in range(count):
            t=tau*(i+.5)/count; a=len(vv)
            for z,rad in ((z0,r),(z1,r2)):
                for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)):
                    x=rad+u*.5*depth; y=v*.5*width
                    vv.append((x*cos(t)-y*sin(t),x*sin(t)+y*cos(t),z))
            ff.extend((a+j,a+(j+1)%4,a+4+(j+1)%4,a+4+j) for j in range(4))
            ff.extend(((a+3,a+2,a+1,a),(a+4,a+5,a+6,a+7)))
        return k.mesh('Longerons',vv,ff,m,p)
    def studs(p,z,r,count,m,radius=.017,n=6):
        vv=[]; ff=[]
        for i in range(count):
            t=tau*(i+.5)/count; a=len(vv)
            for dr in (-.45,.45):
                for j in range(n):
                    rr=r+dr*radius; y=radius*cos(j*tau/n)
                    vv.append((rr*cos(t)-y*sin(t),rr*sin(t)+y*cos(t),z+radius*sin(j*tau/n)))
            ff.extend((a+j,a+(j+1)%n,a+n+(j+1)%n,a+n+j) for j in range(n))
            ff.append(tuple(range(a+n,a+2*n)))
        return k.mesh('Studs',vv,ff,m,p)
    def annulus(p,z,inner,outer,m,h=.066,n=192):
        return skin(p,'Channel',[(z,inner),(z,outer),(z+h,outer),(z+h,inner),(z,inner)],m,n,smooth=False)
    def race(p,t,r,z1,z2,m,wide=.31):
        # Raised cable chase with shallow raked ends.
        f=k.empty('Conduit',pos(r,t,0),(0,0,t),p)
        v=[(x,y,z) for z,x in ((z1,.01),(z1+.5,.14),(z2-.5,.14),(z2,.01))
           for y in (-wide/2,wide/2)]
        v+= [(-.04,y,z) for z in (z1,z2) for y in (-wide/2,wide/2)]
        k.mesh('Fairing',v,[(0,1,3,2),(2,3,5,4),(4,5,7,6),(8,0,2,4,6,10),
                           (1,9,11,7,5,3),(10,6,7,11),(8,9,1,0)],m,f,bevel=.018)
        for j in range(int((z2-z1)/1.8)):
            k.box('Splice',(.08,0,z1+.9+1.8*j),(.156,wide+.02,.035),off,f)
    def print_column(p,word,t,z,d,h):
        for i,c in enumerate(word):
            if c!=' ':
                k.text('Ink',c,pos(5.044,t,z-i*d),h,red,p,(q,0,t+q),
                       width=h*(.268 if c=='I' else .78))
    def motor(p,t,z,r,kind):
        f=k.empty(kind,pos(r,t,z),(0,-radians(10),t),p)
        k.cyl('Motor', (0,0,0),.159,2.06,w,f,bevel=.028)
        k.cyl('Cap',(0,0,1.095),.15,.155,off,f,r2=.075)
        k.cyl('Exit',(0,0,-1.10),.173,.24,sl,f,r2=.076)
        k.cyl('ExitBlack',(0,0,-1.221),.152,.009,carbon,f)
        for d in (-.82,.79):
            k.cyl('Clamp',(0,0,d),.177,.066,off,f)
    def bell(p,at_angle,x,y,z,number,first=False):
        f=k.empty(('F1.' if first else 'J2.')+str(number),(x,y,z),(0,0,at_angle),p)
        if first:
            outside=[(0,1.82),(.06,1.824),(.34,1.781),(.74,1.692),(1.18,1.58),
                     (1.54,1.47),(1.8,1.38),(2.05,1.26),(2.48,1.06),(2.85,.84),
                     (3.18,.59),(3.40,.46),(3.54,.398),(3.66,.398),(3.88,.51),(4.38,.55)]
        else:
            outside=[(0,.98),(.24,.943),(.64,.853),(.95,.759),(1.33,.61),(1.63,.464),
                     (1.95,.257),(2.08,.183),(2.18,.165),(2.29,.205),(2.42,.244),(2.74,.25)]
        n=112 if first else 72
        skin(f,'Chamber',outside,nozzle,n)
        skin(f,'Carbon',[(u,v-.027) for u,v in reversed(outside)],carbon,n)
        k.cyl('Injector',(0,0,outside[-1][0]),outside[-1][1],.04,carbon,f)
        annulus(f,0,outside[0][1]-.03,outside[0][1]+.003,sl,.03,n)
        def at(h):
            for (u,v),(a,c) in zip(outside,outside[1:]):
                if a>=h:return v+(c-v)*(h-u)/(a-u)
        if first:
            # Lapped insulating jacket, fluted seams, two wide relief bands.
            shell=[(.065+i*.052,at(.065+i*.052)+.061) for i in range(80)]
            skin(f,'Quilt',shell,jacket,128,ripple=True)
            for h in (.09,.18,1.46,1.62,1.91,2.52,3.18,3.86):
                band(f,h,at(h)+.089,.065,duct,112)
            for j in range(16):
                a=tau*j/16
                k.tube('Welt',[pos(v+.006,a,u) for u,v in shell[::4]],.014,sl,f)
                for h in (1.61,2.51):
                    k.box('Clip',pos(at(h)+.09,a,h),(.042,.105,.108),wall,f,(0,0,a))
            studs(f,1.46,at(1.46)+.089,128,wall)
            studs(f,.105,1.907,160,wall,.012)
            for h in (.2,.95,1.52,2.23):
                band(f,h,at(h)-.014,.049,heat,112)
            # Gimbals, feed lines and the insulated turbine manifold.
            k.cyl('InjectorCase',(0,0,4.43),.67,.63,jacket,f,bevel=.085)
            for sign in (-1,1):
                k.rod('Gimbal',(sign*1.45,0,5.47),(sign*.57,0,3.75),.096,sl,f)
                k.rod('Ram',(sign*1.45,0,5.47),(sign*.9,0,4.38),.135,jacket,f)
                k.cyl('Turbine',(0,sign*.94,3.88),.34,.94,sl,f,bevel=.055)
                k.tube('Duct',[(0,sign*1.06,5.31),(0,sign*1.075,3.08),
                       (0,sign*1.38,2.42),(.39,sign*1.585,1.87),(.48,sign*1.56,1.74)],.217,jacket,f,res=3)
                for h in (3.32,4.02,4.37):
                    k.cyl('Joint',(0,sign*.94,h),.37,.06,wall,f)
            k.cyl('GimbalBlock',(0,0,5.04),.42,1.08,nozzle,f)
        else:
            for h in (.06,.19,.37,.57,.78,.98,1.19,1.41,1.62,1.82,1.95):
                band(f,h,at(h)+.019,.036,sl,72)
            studs(f,.065,.997,96,wall,.013)
            for j in range(4):
                a=q*j+pi/4
                k.rod('Mount',pos(.63,a,3.74),pos(.30,a,2.24),.052,sl,f)
                k.rod('Socket',pos(.63,a,3.74),pos(.42,a,2.82),.082,wall,f)
                k.tube('Line',[pos(.33,a,3.60),pos(.38,a,2.03),
                               pos(.62,a,1.43),pos(.66,a,1.3)],.041,duct,f)
            k.cyl('Manifold',(0,0,2.67),.35,.48,sl,f,bevel=.025)
            k.cyl('GimbalBlock',(0,0,3.29),.21,1.06,wall,f)
            k.cyl('Pump',(.48,0,2.60),.18,.85,jacket,f,bevel=.06)
            k.tube('Supply',[(.6,0,4.28),(.48,0,3.32),(.48,0,2.21),(.7,0,1.29)],
                   .092,duct,f,res=2)
    def flag(t):
        # Split stripes along the arc. Keep all four decals under the ice.
        p=sic
        H=1.83
        vv=[]; ff=[]; slots=[]
        def xy(x,z,raised=False):
            return pos(5.041 if raised else 5.034,t+(x-.95)*H/5.03,30.94-z*H)
        for i in range(13):
            for j in range(40):
                slot=2 if i<7 and j<16 else (1-i%2)
                a=len(vv)
                vv.extend(xy((j+u)*1.9/40,(i+v)/13) for u,v in ((0,1),(1,1),(1,0),(0,0)))
                ff.append((a,a+1,a+2,a+3)); slots.append(slot)
        for i in range(9):
            for j in range(6-i%2):
                x=.76*(1+i%2+2*j)/12; y=(i+1)*7/130; a=len(vv)
                for u in range(10):
                    radius=.01177 if u%2 else .0308
                    vv.append(xy(x-radius*sin(pi*u/5),y-radius*cos(pi*u/5),True))
                ff.append(tuple(range(a,a+10))); slots.append(0)
        o=k.mesh('Flag',vv,ff,k.mat('Flag.white',FLAG_WHITE),p)
        for label,color in (('red',FLAG_RED),('blue',FLAG_BLUE)):
            o.data.materials.append(k.mat('Flag.'+label,color))
        o.data.polygons.foreach_set('material_index',slots)
    def shroud(i,t):
        f=k.empty('Fairing.'+'ABCD'[i],rot=(0,0,t),parent=sic)
        # Bell housing, fairing blends into the skirt at the tangent.
        def shell(profile,m):
            vv=[]; ff=[]; n=80
            for row,(z,r) in enumerate(profile):
                for j in range(n+1):
                    phi=(j/n-.5)*pi
                    vv.append((SV_F1_RING+r*cos(phi),r*sin(phi),z))
                    if row and j:
                        a=(row-1)*(n+1)+j-1
                        ff.append((a,a+1,a+n+2,a+n+1))
            obj=k.mesh('Engine cowl',vv,ff,m,f,True)
            if m==b:
                obj.data.materials.append(w)
                obj.data.polygons.foreach_set('material_index',[int(j>=n//2) for j in range(n)]*(len(profile)-1))
        shell([(4.1,2.44),(4.18,2.44),(5.52,2.124)],heat)
        shell([(5.5,2.117),(9.32,1.25),(11.77,.655),(12,.53),(12.09,.417)],b)
        for h,r in ((4.135,2.46),(5.46,2.158),(9.19,1.30)):
            shell([(h-.038,r-.017),(h-.028,r),(h+.028,r-.018),(h+.038,r-.042)],sl)
        disk=k.empty('Engine seal',(SV_F1_RING,0,4.111),parent=f)
        k.cyl('Thermal disc',(0,0,.044),2.425,.06,heat,disk,n=96)
        for inner,outer in ((1.36,1.46),(2.28,2.39)):
            annulus(disk,-.012,inner,outer,sl,.033,96)
        for j in range(18):
            angle=tau*(j+.5)/18
            k.rod('Expansion seam',pos(1.44,angle,.018),pos(2.35,angle,.018),.019,wall,disk)
        # Blend tangents to the circular thrust structure at the cowl root.
        for side in (-1,1):
            v=[(x,side*y,z) for z,y in ((4.13,2.437),(5.125,2.218),(5.51,2.123))
               for x in (4.10,SV_F1_RING)]
            k.mesh('Side plate',v,[(0,2,3,1),(2,4,5,3)],heat,f)
        # Titanium wedge. Chisel edge along leading spar.
        vv=[(x,d*y,z) for d in (-1,1) for x,y,z in
            ((6.26,.114,4.89),(9.60,.068,4.89),(9.60,.018,6.35),(6.04,.041,8.62))]
        k.mesh('Fin.'+'ABCD'[i],vv,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(3,2,6,7),
               (1,5,6,2),(0,3,7,4)],sl,f,bevel=.014)
        k.box('Trailing strip',(8.12,0,5.03),(2.96,.209,.25),heat,f,bevel=.012)
        for j in (-1,1):
            k.rod('Spar',(6.33,j*.038,8.429),(9.575,j*.018,6.379),.022,duct,f)
            k.rod('Edge join',(6.61,j*.097,5.39),(9.594,j*.058,5.39),.012,wall,f)
            k.box('ID patch',(8.29,j*.094,6.22),(.72,.022,.86),w,f)
            k.text('Letter','ABCD'[i],(8.29,j*.109,6.22),.66,b,f,(q,0,pi if j>0 else 0),width=.49)
            # Retro outlet blisters near the leading edge. Fire forward in pairs.
            k.rod('Retro',(6.26,j*.32,7.86),(5.64,j*.32,10.17),.175,b if j<0 else w,f)
            k.rod('Lip',(5.64,j*.32,10.12),(5.59,j*.32,10.23),.133,seam,f)
            k.rod('Port',(5.59,j*.32,10.22),(5.586,j*.32,10.245),.106,carbon,f)
    if 'SIC' in parts:
        sic=frame('SIC',21.328)
        skin(sic,'Thrust skirt',[(5.12,5.028),(11.95,5.028)],roll,flute=224)
        skin(sic,'RP-1',[(11.95,5.03),(18.77,5.03)],roll)
        skin(sic,'Intertank',[(18.77,5.02),(25.33,5.02)],w,flute=216)
        skin(sic,'Oxygen',[(25.33,5.03),(39.13,5.03)],w)
        skin(sic,'Forward skirt',[(39.13,5.026),(42.656,5.026)],roll,flute=224)
        skin(sic,'Top liner',[(42.656,4.94),(39.13,4.94)],wall)
        ribs(sic,4.9,39.35,42.63,72,sl)
        annulus(sic,42.58,4.84,5.045,sl,.076)
        annulus(sic,41.91,4.83,4.97,wall,.085)
        k.ball('LOX head',(0,0,39.02),4.91,k.mat('LOX dome','B48B63',.39,.51),
               sic,scale=(1,1,.525),n=96)
        for t in (0,q,pi,3*q):
            k.tube('LOX pressurant',[pos(r,t,z) for r,z in
                ((.1,41.67),(1.2,41.60),(2.7,41.22),(3.65,40.85),(4.24,40.38),(4.79,40.38))],.068,sl,sic)
            k.ball('Tank',pos(4.33,t+.18,40.54),.28,sl,sic,scale=(1,1,1.63))
        k.cyl('Valve',(0,0,41.66),.35,.18,sl,sic,bevel=.032)
        for z,h,r,m in ((5.33,.45,5.075,sl),(6.79,.078,5.06,roll),(10.32,.055,5.06,roll),
                        (11.98,.16,5.079,roll),(18.71,.105,5.075,w),(25.345,.155,5.078,w),
                        (39.14,.1,5.071,w),(42.084,.076,5.07,roll),(42.60,.093,5.074,w)):
            band(sic,z,r,h,m)
        for z in (5.35,11.92,18.694,25.33,42.59): studs(sic,z,5.079,224,seam,.013)
        for z in (13.56,16.89,28.38,31.71,35.04,38.37): band(sic,z,5.038,.026,w if z>20 else roll)
        k.cyl('Thrust plate',(0,0,5.20),5.02,.245,heat,sic,n=120)
        for i in range(4):
            t=q*i
            # Hardened seat above two draw pins. Mate to the dies on ML-1.
            shoe=k.empty('Shoe'+str(i+1),loc=(0,0,.710),rot=(0,0,t),parent=sic)
            k.box('Heel',(5.068,0,5.315),(.084,.712,.488),sl,shoe,bevel=.012)
            k.box('Shoe',(5.18,0,5.277),(.352,.641,.354),off,shoe,bevel=.019)
            k.box('Contact face',(5.223,0,5.467),(.21,.428,.032),duct,shoe,bevel=.004)
            for d in (-1,1):
                k.cyl('Hold pin',(5.218,d*.154,5.022),.033,.156,duct,shoe,n=24,bevel=.003)
                k.box('Shoe flange',(5.215,d*.300,5.266),(.294,.052,.306),sl,shoe,bevel=.009)
                for z in (5.181,5.359):
                    k.cyl('Heel lock',(5.347,d*.287,z),.031,.052,wall,shoe,(0,q,0),n=6,bevel=.003)
                for x in (5.15,5.291):
                    k.cyl('Shoe stud',(x,d*.33,5.267),.036,.024,duct,shoe,(q,0,0),n=6,bevel=.002)
            k.box('Station pad',pos(5.04,t,12.61),(.056,.96,.94),w,sic,(0,0,t))
            k.text('Station',('I','II','III','IV')[i],pos(5.071,t,12.61),.71,b,sic,(q,0,t+q))
            print_column(sic,'USA',t+3*pi/8,17.38,1.97,1.40)
            flag(t+3*pi/8)
            shroud(i,t+pi/4)
            for d in (-1,1):
                a=t+.51*d
                k.box('Telemetry',pos(5.076,a,41.58),(.094,.39,.407),sl,sic,(0,0,a),.019)
                k.box('Aerial',pos(5.134,a,41.58),(.031,.24,.30),b,sic,(0,0,a))
        for i,(x,y) in enumerate(SV_F1_XY): bell(sic,atan2(y,x),x,y,0,i+1,True)
        race(sic,radians(2.8),5.044,7.1,42.35,w)
        race(sic,radians(182.8),5.047,7.1,42.35,w,.205)
        for a in (10,170,190):
            t=radians(a)
            k.box('Tail interface',pos(5.056,t,6.3),(.105,1.08,1.12),w,sic,(0,0,t),.022)
            k.box('Socket plate',pos(5.113,t,6.3),(.037,.91,.95),seam,sic,(0,0,t))
            for d in (-.04,.04):
                k.rod('Coupling',pos(5.124,t+d,6.3),pos(5.16,t+d,6.3),.161,carbon,sic)
        for z in (24.0,41.1):
            k.box('Service',(0,5.061,z),(1.12,.126,.886),off,sic,bevel=.05)
            for x in (-.31,0,.31):
                k.rod('Port',(x,5.12,z),(x,5.168,z),.121,seam,sic,n=24)
        # Vent at the bright edge of a roll block, near the skirt foot.
        for t in (radians(-25),radians(155)):
            k.rod('LOX vent',pos(5,t,39.62),pos(5.31,t,39.62),.176,w,sic,n=24)
            k.rod('Grille',pos(5.31,t,39.62),pos(5.321,t,39.62),.147,b,sic,n=24)
        if frost:
            # Solid white base, broken platelet edges on top. Hide for dry rollout.
            vv=[]; ff=[]; n=624; steps=216
            for i in range(steps+1):
                for j in range(n):
                    t=tau*j/n+rng.uniform(-.0026,.0026)
                    z=25.33+13.79*i/steps+rng.uniform(-.020,.020)
                    thick=.034+.005*sin(21*t+sin(z*3))+.003*cos(59*t-.3*z)+rng.uniform(0,.006)
                    vv.append(pos(5.03+thick,t,z))
                    if i:
                        a=(i-1)*n+j; c=(i-1)*n+(j+1)%n
                        ff.append((a,c,c+n,a+n))
            ice=k.mesh('SIC.Ice',vv,ff,frostmat,sic)
            _frost_mask(k,ice,n,steps,shed)
    if 'Ring' in parts:
        ring=frame('Ring',45.145)
        skin(ring,'Split skirt',[(42.656,5.033),(47.634,5.033)],roll,flute=224)
        skin(ring,'Burn face',[(47.634,4.94),(42.656,4.94)],wall)
        ribs(ring,4.892,42.66,47.63,96,sl)
        for z in (42.656,43.08,44.41,45.77,47.09,47.551):
            annulus(ring,z,4.82,4.955,sl,.083)
        for z in (42.705,47.573):
            band(ring,z,5.081,.118,w)
            studs(ring,z,5.081,256,seam)
            annulus(ring,z-.041,4.85,5.035,sl,.081)
        for i in range(4):
            t=q*i
            motor(ring,t,43.92,5.395,'Ullage')
            k.box('Saddle',pos(5.176,t,43.97),(.335,.386,1.88),w,ring,(0,0,t),.038)
            k.box('Raceway',pos(4.79,t+.11,45.07),(.103,.19,4.74),wall,ring,(0,0,t),.012)
    if 'SII' in parts:
        ii=frame('SII',57.9)
        _sockets(k,ii,(4,5))
        skin(ii,'Aft skirt',[(47.634,5.026),(48.57,5.026)],roll,flute=224)
        skin(ii,'Crossbelt',[(48.57,5.026),(49.12,5.026)],b,flute=224)
        skin(ii,'Tank',[(49.12,5.03),(64.63,5.03)],w)
        skin(ii,'Flange',[(64.63,5.025),(66.913,5.025)],w,flute=224)
        if frost: _ice_collar(k,ii,'SII',5.030,49.18,51.68,frostmat,shed)
        # Truncated thrust cone and thermal curtain behind the removable skirt.
        # The five thrust mounts stay with S-II as the ring slips past them.
        k.cyl('Upper ring',(0,0,47.7),5.021,.132,wall,ii,n=160)
        k.cyl('Thrust cone',(0,0,46.618),3.632,2.166,wall,ii,n=128,r2=4.58)
        k.cyl('Heat shield',(0,0,45.378),3.732,.334,heat,ii,n=128,bevel=.034)
        for rad in (1.35,2.41,3.24,3.61): annulus(ii,45.168,rad-.068,rad,sl,.053)
        for i in range(24):
            t=tau*i/24
            k.rod('Web',pos(1.4,t,45.211),pos(3.65,t,45.211),.033,sl,ii)
            k.rod('Thrust rib',pos(3.63,t,45.49),pos(4.58,t,47.67),.044,sl,ii)
        for i in range(5):
            t=pi/4+q*i
            r=2.665 if i<4 else 0.
            k.cyl('Gimbal bellows',pos(r,t,45.027),.64,.45,jacket,ii,n=48,r2=.83)
            k.cyl('Valve skirt',pos(r,t,44.825),.67,.058,sl,ii,n=48)
        for z,r,h,m in ((47.69,5.075,.10,w),(49.12,5.064,.09,w),(49.89,5.058,.069,off),
                        (64.603,5.068,.10,off),(66.856,5.086,.112,w)):
            band(ii,z,r,h,m);studs(ii,z,r,180,seam,.013)
        for j in range(9): band(ii,50.38+j*1.65,5.039,.028,w)
        for i in range(4):
            t=q*i
            print_column(ii,'UNITED STATES',t+pi/8,63.32,.928,.76)
            race(ii,t,5.05,47.64,53.94,w,.32)
            k.rod('Feed extension',pos(5.03,t+.055,48.29),pos(5.03,t+.055,51.82),.095,off,ii)
            a=t+pi/4
            x,y,_=pos(2.665,a,0)
            bell(ii,a,x,y,SV_II_J2_Z,i+1)
        bell(ii,0,0,0,SV_II_J2_Z,5)
        skin(ii,'Taper',[(66.913,5.03),(69.86,4.148)],(w,w,w,w,b,b,b,w))
        skin(ii,'Taper crown',[(69.86,4.148),(72.691,3.30)],w)
        skin(ii,'Taper liner',[(72.691,3.227),(66.913,4.957)],wall)
        ribs(ii,4.91,66.913,72.691,80,sl,r2=3.18)
        k.cyl('Tank crown',(0,0,66.816),4.976,.185,sl,ii,n=128)
        annulus(ii,72.615,3.13,3.301,sl,.076)
        band(ii,72.634,3.368,.109,off)
        for i in range(4):
            t=q*i+pi/4
            a=pos(4.256,t,70.02); c=pos(3.597,t,72.197)
            k.rod('SII retro',a,c,.179,off,ii,n=24)
            k.rod('SII retro throat',c,pos(3.55,t,72.36),.089,nozzle,ii,r2=.146)
    if 'SIVB' in parts:
        iii=frame('SIVB',78.94)
        _sockets(k,iii,(6,7))
        skin(iii,'Aft skirt',[(72.691,3.296),(74.61,3.296)],off,flute=152)
        skin(iii,'Hydrogen',[(74.61,3.30),(81.955,3.30)],w)
        if frost: _ice_collar(k,iii,'SIVB',3.30,74.73,76.50,frostmat,shed)
        skin(iii,'Forward skirt',[(81.955,3.296),(83.41,3.296)],w,flute=152)
        skin(iii,'Roll band',[(83.41,3.3),(84.783,3.3)],b)
        skin(iii,'Instrument unit',[(84.783,3.305),(85.697,3.305)],b)
        for z,m in ((72.73,sl),(74.55,off),(74.67,w),(81.96,off),(83.4,b),
                    (84.78,b),(85.67,b)):
            band(iii,z,3.338,.062,m)
            studs(iii,z,3.342,152,seam,.011)
        for z in (75.98,77.21,78.44,79.67,80.9):
            band(iii,z,3.316,.035,w)
        k.cyl('Aft insulation',(0,0,72.7),3.28,.10,wall,iii,n=96)
        k.cyl('Thrust cone',(0,0,71.84),.624,1.77,sl,iii,n=64,r2=2.77)
        for i in range(12):
            t=tau*i/12
            k.rod('Thrust rib',pos(.62,t,70.992),pos(2.792,t,72.67),.045,duct,iii)
        bell(iii,0,0,0,SV_III_J2_Z,1)
        for t in (0,pi):
            race(iii,t,3.314,72.813,83.89,off,.178)
            a=t+pi/4
            aps=k.empty('Auxiliary unit',pos(3.29,a,73.72),(0,0,a),iii)
            k.box('APS shroud',(.228,0,0),(.611,.788,1.84),off,aps,bevel=.156)
            k.box('APS inset',(.526,0,-.074),(.031,.583,1.291),w,aps,bevel=.014)
            for side in (-1,1):
                k.rod('Jet',(.246,.371*side,-.086),(.247,.48*side,-.091),.05,sl,aps,r2=.094)
                k.rod('Jet lip',(.247,.48*side,-.091),(.247,.484*side,-.091),.078,carbon,aps)
            k.cyl('Settling jet',(.253,0,-.971),.108,.179,nozzle,aps,r2=.055)
            # Antennas break up the black cylinder below the bright adapter.
            for dt in (.19,.84,1.91,2.27):
                k.box('IU plate',pos(3.333,t+dt,84.55),(.065,.314,.41),w,iii,(0,0,t+dt),.019)
                k.box('IU aerial',pos(3.379,t+dt,84.55),(.042,.178,.261),sl,iii,(0,0,t+dt),.008)
        # Fixed lower 81.49 inch collar. Clear centre and recess the tank
        # head so that the folded landing gear can sit below the IU plane.
        skin(iii,'Collar',[(85.697,3.3),(87.767,3.3)],w)
        skin(iii,'Dark liner',[(87.767,3.269),(84.37,3.269)],heat)
        ribs(iii,3.253,84.39,87.723,72,wall,width=.041,depth=.022)
        k.ball('S-IVB dome',(0,0,82.59),3.235,sl,iii,scale=(1,1,.716),n=80)
        k.cyl('IU floor',(0,0,84.25),3.256,.199,wall,iii,n=128)
        for z in (84.47,85.52,86.52,87.69):
            annulus(iii,z,3.255,3.299,sl,.072)
        for z in (85.717,87.701):
            band(iii,z,3.327,.069,w)
            studs(iii,z,3.33,184,seam,.017)
        for i in range(4):
            t=q*i
            k.box('Ejection spring',pos(3.272,t,87.554),(.047,.304,.14),sl,iii,(0,0,t),.027)
            k.cyl('Pin',pos(3.264,t,87.656),.015,.118,seam,iii,n=24)
            for d in (-.24,.24):
                a=t+d
                k.box('Clamp',pos(3.31,a,87.58),(.074,.165,.295),off,iii,(0,0,a),.017)
                k.rod('Hinge',pos(3.32,a-.039,87.717),pos(3.32,a+.039,87.717),.057,sl,iii)
            a=t+pi/4
            k.box('Latch',pos(3.31,a,87.651),(.091,.201,.195),seam,iii,(0,0,a),.012)
    if 'SLA' in parts:
        sla=k.empty('SLA',(0,0,87.767),parent=root)
        for i in range(4):
            t=q*i
            # Local -Y outward. Each door has its own tangent hinge.
            hinge=k.empty('Door'+str(i+1),pos(3.3,t,0),(0,0,t+q),sla)
            panel=k.empty('Honeycomb',(0,3.3,0),parent=hinge)
            n=64
            def edge(j,z,offset=0.):
                a=j*pi/128-pi/4
                r=3.3-(3.3-1.956)*z/6.465+offset
                return (sin(a)*r,-cos(a)*r,z)
            v=[edge(j,z,d) for d in (0,-.044) for z in (0,6.465) for j in range(n+1)]
            s=n+1
            f=[(j,j+1,s+j+1,s+j) for j in range(n)]
            f.extend((2*s+j,3*s+j,3*s+j+1,2*s+j+1) for j in range(n))
            f.extend((j,2*s+j,2*s+j+1,j+1) for j in range(n))
            f.extend((s+j,s+j+1,3*s+j+1,3*s+j) for j in range(n))
            f.extend(((0,s,3*s,2*s),(n,2*s+n,3*s+n,s+n)))
            shell=k.mesh('SLA panel',v,f,w,panel)
            shell.data.materials.append(wall)
            shell.data.materials.append(sl)
            shell.data.polygons.foreach_set('material_index',[0]*n+[1]*n+[2]*(2*n+2))
            shell.data.polygons.foreach_set('use_smooth',[True]*(n*2)+[False]*(2*n+2))
            for j in (0,n): k.rod('Joint',edge(j,0),edge(j,6.465),.017,off,panel)
            for j in (1,16,32,48,63):
                k.rod('Internal rail',edge(j,.046,-.05),edge(j,6.306,-.05),.023,sl,panel)
            for z in (.085,6.401):
                k.tube('Hoop',[edge(j,z,.003) for j in range(n+1)],.021,off,panel)
            for j in (22,42):
                k.rod('Spring cap',edge(j,.05,.036),edge(j,.39,.036),.104,w,panel,r2=.029)
    if 'CSM' in parts:
        csm=columbia(prefix+'.CSM',(0,0,94.232),(0,0,pi),covered='LES' in parts,deployed=False)
        csm.parent=root
        _sockets(k,root,(8,))
    if 'LES' in parts:
        les=frame('LES',104.762)
        if 'CSM' in parts:
            for o in csm.children:
                if o.name.startswith(prefix+'.CSM.BPC'):
                    o.parent=les
                    o.location.z+=94.232
                    o.rotation_euler.z+=pi
        # Escape motor, tapering four-leg truss and black pressure probe.
        z0=100.532
        def leg(i,z):
            return pos(1.03-(z-z0)*.093,pi/4+q*i,z)
        for i in range(4):
            a=q*i
            k.rod('Longeron',leg(i,z0),leg(i,103.94),.054,w,les,n=20)
            k.cyl('Foot',leg(i,z0),.082,.168,off,les)
            for lo,hi in ((101.387,102.263),(102.263,103.88)):
                k.rod('Girt',leg(i,lo),leg(i+1,lo),.037,w,les)
                k.rod('Truss',leg(i,lo),leg(i+1,hi),.034,w,les)
                k.rod('Truss',leg(i+1,lo),leg(i,hi),.034,w,les)
            k.rod('LES nozzle',pos(.55,a,103.74),pos(.23,a,104.38),.255,heat,les,n=32,r2=.099)
            k.rod('LES bore',pos(.557,a,103.726),pos(.55,a,103.74),.222,carbon,les,n=32)
        k.cyl('Nozzle fairing',(0,0,104.25),.809,.586,w,les,n=80,r2=.338)
        band(les,103.958,.817,.035,off,80)
        k.cyl('Escape motor',(0,0,107.222),.336,5.50,w,les,n=80)
        for z in (104.576,104.63,107.96,108.41,109.43,109.93):
            band(les,z,.35,.045,off,72)
        k.cyl('Ball cone',(0,0,110.192),.335,.442,w,les,n=64,r2=.108)
        k.cyl('Q-ball',(0,0,110.508),.112,.19,b,les,n=48,r2=.064)
        k.ball('Pressure tip',(0,0,110.592),.054,b,les,n=24)
    return root

# Interpolation and reconstruction. T is range seconds, relative to 13:32:00 UTC.
# Last column of RISE is vertical speed. Values .45 and 10.8 tie visible events
# to 19 mm carrier trip and 124.1 m crane crossing. 30 s is approximate.
RISE = ((.30,0.,0.),(.45,.019,.24),(1.,.4,1.1),(2.,2.6,3.2),
        (3.,7.,5.6),(4.,13.6,7.8),(5.,22.6,10.2),(6.,34.,12.6),
        (8.,64.,17.6),(10.,104.,22.7),(10.8,124.10,24.94),(11.,129.,25.5),
        (12.,155.,28.2),(14.,218.,34.1),(30.,1250.,89.82))
# Range seconds, altitude km, Earth-relative speed m/s, flight path (degrees).
# Angle at 135.2 interpolated. Hold the stage attitude from 160 to 204.
ASCENT = ((30.,1.25,90.,86.4),(60.,6.15,267.,68.4),(90.,16.97,602.,47.8),
          (120.,33.12,1196.,33.5),(150.,55.95,2020.,24.6),(162.3,66.7,2403.,22.1))
FROST_KEYS = ((-3.55,0.),(-2.84,.026),(-2.37,.034),(-1.69,.084),(.29,.092),
              (.68,.151),(1.7,.164),(3.,.187),(5.,.21),(8.,.229),(10.8,.24),
              (30.,.33),(66.3,.40),(90.,.422),(135.2,.46),(161.63,.49))
STAGE_1_GAP = ((0.,0.,0.),(.32,.41,3.15),(.52,1.5,8.),(.72,3.4,10.5))
RING_GAP = ((0.,0.,0.),(.5,1.2,4.7),(.94,4.5,9.),(1.06,5.61,9.5))

def _interp(table,t,hermite=False):
    if t<=table[0][0]: return float(table[0][1])
    for a,b in zip(table,table[1:]):
        if t<=b[0]:
            d=b[0]-a[0]
            u=(t-a[0])/d
            if not hermite: return (1-u)*a[1]+u*b[1]
            return a[1]+(b[1]-a[1])*u*u*(3-2*u)+d*u*(1-u)*((1-u)*a[2]-u*b[2])
    return float(table[-1][1])

def _ease(t):
    u=max(0.,min(1.,t))
    return u*u*(3.-2.*u)

def rise(T):
    """F-1 rim rise above the launcher datum, metres. For pad views through +30 s."""
    return _interp(RISE,T,True)

def frost_loss(T):
    """Mask threshold, never target individual flags. Based on remaining mass at +135."""
    return _interp(FROST_KEYS,T)

def _ice_collar(k,parent,name,r,lo,hi,m,shed):
    import random
    rng=random.Random(91 if name=='SII' else 117)
    v=[]; faces=[]; n=320; rows=40
    for j in range(rows+1):
        for i in range(n):
            a=tau*i/n+rng.uniform(-.002,.002)
            z=lo+(hi-lo)*j/rows+rng.uniform(-.022,.022)
            rr=r+.019+rng.uniform(-.002,.002)
            v.append((rr*cos(a),rr*sin(a),z))
            if j:
                l=(j-1)*n+i; h=(j-1)*n+(i+1)%n
                faces.append((l,h,h+n,l+n))
    ice=k.mesh(name+'.Ice',v,faces,m,parent)
    _frost_mask(k,ice,n,rows,shed)
    ice.modifiers[-1].thickness=.009

def attitude(T):
    """Local XYZ radians. Small yaw south, then reconstructed tilt and roll
    about +Z. Path is a visual guide only, not measured body attitude.
    """
    away=_ease((T-1.7)/4.)*(1.-_ease((T-5.7)/4.))
    lean=_interp(((13.2,0.),(30.,3.6),(60.,21.6),(90.,42.2),
                  (120.,56.5),(150.,65.4),(160.,67.9)),T)
    return (radians(1.5*away),radians(lean),radians(90.-BEARING)*_ease((T-13.2)/17.9))

def _gap(table,d,accel):
    if d<=table[-1][0]: return _interp(table,d,True)
    last,h,v=table[-1]; age=d-last
    return h+v*age+.5*accel*age*age

def stage_gaps(T):
    """Relative distances aft in metres. Reconstructed from Apollo 6. Key the
    dead stage only as long as visible, drop SIC from parts after the cut.
    """
    d=T-162.30
    # Coast for the J-2 ignition interval, 8 m/s² relative once established.
    sic=_gap(STAGE_1_GAP,d,0.)+4.*max(0.,d-3.9)**2
    ring=_gap(RING_GAP,T-192.3,8.)
    return sic,ring

def set_stack(root,T,frame=None,*,flight=False):
    """Apply one sample, insert keys when given a frame. For a pad shot leave
    flight=False. For a tracking or onboard view flight=True keeps the origin
    stationary. Add the flight translation on the parent as appropriate. The
    passed location and rotation of saturn() are respected in either mode.
    T after +197.9 is for the aft view only, with tower jettison out of frame.
    """
    def mark(ob,prop):
        if frame is not None: ob.keyframe_insert(data_path=prop,frame=frame)
    pre=root['stack_prefix']+'.'
    base=Euler(tuple(root['basis'])).to_matrix()
    root.location=Vector(root['origin']) + base @ Vector((0.,0.,0. if flight else rise(T)))
    root.rotation_euler=(base @ Euler(attitude(T)).to_matrix()).to_euler('XYZ')
    mark(root,'location'); mark(root,'rotation_euler')
    for name in ('SIC','SII','SIVB'):
        ice=bpy.data.objects.get(pre+name+'.Ice')
        if ice:
            m=ice.modifiers[pre+'Shed']
            m.threshold=frost_loss(T)
            if frame is not None: m.keyframe_insert('threshold',frame=frame)
    sic,ring=stage_gaps(T)
    for name,z,gap in (('SIC',21.328,sic),('Ring',45.145,ring)):
        part=bpy.data.objects.get(pre+name)
        if part is None: continue
        part.location.z=z-gap
        mark(part,'location')
        if name=='Ring':
            # Tiny rotation during clearance, then a slow unforced tumble.
            d=max(0.,T-192.80)
            turn=radians(6.)*(d-.5*(1.-math.exp(-2.*d)))
            part.rotation_euler=(turn,-.48*turn,.61*turn)
            mark(part,'rotation_euler')
    return root

# Path interpolation for world-fixed tracking cameras and smoke. Rows contain
# range time, altitude MSL, rate of climb, downrange, ground speed. Published
# heights/angles/speeds are the constraints. Intermediate values and ground
# track between pad and first separation are reconstructed. Earth-relative.
TRACK = ((14.,244.12,34.1,.01,.03),
         (30.,1250.,89.82,32.,5.65),
         (60.,6150.,248.25,1295.,98.29),
         (66.3,7800.,277.9,2029.,135.),
         (83.,13600.,389.,5471.,297.6),
         (90.,16970.,445.96,7940.,404.38),
         (120.,33120.,660.12,28120.,997.33),
         (135.20,44000.,756.2,46210.,1398.64),
         (150.,55950.,840.89,70130.,1836.66),
         (161.63,66100.,907.59,93611.,2221.77),
         (162.3,66700.,904.07,95100.,2226.45),
         (192.3,91200.,736.,167100.,2580.),
         (197.9,95000.,628.,181761.,2650.))

def flight_position(T):
    """Approximate ENU position relative to the pad datum through +197.9.
    Angles refer to the local horizon. Use differences over one shot, e.g.
    parent.location=flight_position(t)-flight_position(t0) with flight=True.
    """
    if T<=14.: return Vector((0.,0.,rise(T)))
    z=_interp(TRACK,T,True)+PAD_SEA
    run=_interp(tuple((p[0],p[3],p[4]) for p in TRACK),T,True)
    a=radians(BEARING)
    return Vector((run*sin(a),run*cos(a),z))

# The low-contrast environment supplies texture in the veil and reflected
# light. Only the separate 0.525 degree solar disc casts a hard shadow.
PAD_SKY_MAP = __import__('os').environ['C2V_ASSETS']+'/hdri/kloofendal_overcast_puresky.exr'

def morning(prefix='Day',location=(0,0,0),rotation=(0,0,0),*,scene=None):
    """A–C. Install world and matching 5200 K sun once in the active scene.
    Use the same rotation on the ground and this rig. The HDRI is packed.
    """
    sc=scene or bpy.context.scene
    k=_Kit(prefix)
    root=k.empty('Daylight',location,rotation)
    az,el=map(radians,PAD_SUN)
    direction=Vector((sin(az)*cos(el),cos(az)*cos(el),sin(el)))
    data=bpy.data.lights.new(k._name('East'),'SUN')
    data.energy=2.75
    data.color=(1.,.877,.735)
    data.angle=radians(.525)
    k._obj('Sun',data,(0.,0.,250.),(-direction).to_track_quat('-Z','Y'),root)
    w=bpy.data.worlds.new(k._name('Cirrostratus'))
    w.use_nodes=True
    tree=w.node_tree; N=tree.nodes.new; L=tree.links.new
    tc=N('ShaderNodeTexCoord'); tc.location=(-1050,25)
    coord=N('ShaderNodeMapping'); coord.location=(-855,25)
    coord.inputs['Rotation'].default_value=Euler(rotation).to_matrix().inverted().to_euler()
    L(tc.outputs['Generated'],coord.inputs[0])
    rot=N('ShaderNodeMapping'); rot.location=(-615,25)
    rot.inputs['Rotation'].default_value[2]=az-radians(119.44)
    rot.inputs['Scale'].default_value[2]= .576
    L(coord.outputs[0],rot.inputs[0])
    env=N('ShaderNodeTexEnvironment'); env.location=(-373,25)
    img=bpy.data.images.load(PAD_SKY_MAP,check_existing=False)
    img.name=k._name('High veil')
    img.pack()
    env.image=img
    L(rot.outputs[0],env.inputs[0])
    tint=N('ShaderNodeVectorMath'); tint.operation='MULTIPLY';tint.location=(-60,25)
    tint.inputs[1].default_value=(.89,.985,1.12)
    L(env.outputs[0],tint.inputs[0])
    # Retain a bright hemispheric fill while allowing the camera to see
    # variation in the high cloud through the long lens. The sky texture
    # receives an optical density grade. Sun position and shadows stay fixed.
    bg=tree.nodes.get('Background'); bg.location=(250,25)
    L(tint.outputs[0],bg.inputs[0])
    bg.inputs['Strength'].default_value=.415
    separate=N('ShaderNodeSeparateXYZ'); separate.location=(-400,-320)
    L(coord.outputs[0],separate.inputs[0])
    level=N('ShaderNodeMapRange'); level.location=(-215,-320)
    for q,val in enumerate((0.,.30,0.,1.),1): level.inputs[q].default_value=val
    L(separate.outputs['Z'],level.inputs[0])
    optical=N('ShaderNodeMixRGB'); optical.location=(13,-360)
    optical.inputs[1].default_value=(.235,.315,.407,1.)
    optical.inputs[2].default_value=(.071,.126,.21,1.)
    L(level.outputs[0],optical.inputs[0])
    gamma=N('ShaderNodeGamma'); gamma.location=(-158,-155)
    gamma.inputs[1].default_value=1.78
    L(env.outputs[0],gamma.inputs[0])
    density=N('ShaderNodeVectorMath'); density.operation='MULTIPLY'; density.location=(235,-205)
    L(gamma.outputs[0],density.inputs[0]); L(optical.outputs[0],density.inputs[1])
    photo=N('ShaderNodeBackground'); photo.location=(458,-185)
    L(density.outputs[0],photo.inputs[0])
    path=N('ShaderNodeLightPath'); path.location=(295,350)
    mix=N('ShaderNodeMixShader'); mix.location=(696,51)
    L(path.outputs['Is Camera Ray'],mix.inputs[0]); L(bg.outputs[0],mix.inputs[1])
    L(photo.outputs[0],mix.inputs[2])
    out=tree.nodes.get('World Output'); out.location=(890,50)
    L(mix.outputs[0],out.inputs['Surface'])
    sc.world=w
    return root

# LC-39A, July 1969. X east, Y north, Z = 0 at the F-1 exit planes.
# The shape between measured stations, exact camera bearings, apron equipment,
# deflector profile, lamp, pond and coastline positions are reconstructions.
PAD_APRON = (99.1,118.9)                       # E-W, N-S
PAD_MOUTHS = (-54.5,82.5)                     # south then north, metres Y
PAD_DEFLECTOR = (15.2,31.,12.8)               # transverse, along trench, rise
# (Absolute Y, height above invert) for the two sides of the deflector and FX proxies.
PAD_DEFLECTOR_PROFILE = ((0,12.8),(.21,12.74),(.6,12.31),(1.46,10.35),(2.72,7.82),
                         (4.31,5.61),(6.48,3.72),(9.16,2.42),(12.45,1.58),(15.5,1.23))
PAD_POLES = ((-42.,-34.),(34.,-36.),(-46.,7.),(47.,5.),(-44.,57.),(38.,59.))
PAD_CAMERA = (396*cos(pi/6),-198.,PAD_GRADE+2.75)
CAPE_TANKS = ((-312.54,312.54,10.84),(312.54,312.54,10.84)) # LOX, LH2
CAPE_PONDS = ((-57.,215.,46.,76.),(57.,215.,46.,76.))
CAPE_WATER = (1000*sin(radians(130.)),1000*cos(radians(130.)),PAD_SEA+4.2)

def _ground_finish(k,name,light,dark,scale,grain,relief,rough=.79):
    m=k.mat(name,light,0,rough,noise=grain,bump=relief)
    t=m.node_tree
    f=t.nodes.new('ShaderNodeTexNoise')
    f.location=(-760,446)
    f.inputs['Scale'].default_value=scale
    f.inputs['Detail'].default_value=6.5
    f.inputs['Roughness'].default_value=.66
    ramp=t.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-455,455)
    for e,color,pt in zip(ramp.color_ramp.elements,(dark,light),(.275,.725)):
        e.position=pt
        e.color=_rgba(color)
    coord=next(n for n in t.nodes if n.type=='TEX_COORD')
    t.links.new(coord.outputs['Object'],f.inputs['Vector'])
    t.links.new(f.outputs[0],ramp.inputs[0])
    t.links.new(ramp.outputs[0],t.nodes.get('Principled BSDF').inputs['Base Color'])
    return m

def _ground_face(batch,mat,*pts):
    verts,faces=batch.batch.setdefault(mat,([],[]))
    j=len(verts)
    verts.extend(pts)
    faces.append(tuple(range(j,len(verts))))

def _deflector(k,par,name,xy,angle,spare=False):
    """Steel chassis, ceramic skin over curved plate and transverse lattice ties."""
    p=k.empty(name,(*xy,PAD_GRADE),(0,0,angle),par)
    plate=k.mat('Bare primer','E3B345',.23,.42,noise=4,bump=.002) if spare else \
          _ground_finish(k,'Black ceramic','343030','0D1012',.38,16,.006,.56)
    frame=k.mat('Ochre truss','BC842F',.5,.54) if spare else k.mat('Blue black','302D2A',.68,.56)
    wheel=k.mat('Wheel','393536',.71,.34)
    f=_Steel(k,p)
    M=f.member
    w=PAD_DEFLECTOR[0]
    # y and height above floor, tangent running nearly flat at each toe.
    curve=PAD_DEFLECTOR_PROFILE
    arch=[(-y,z) for y,z in reversed(curve[1:])]+list(curve)
    for a,b in zip(arch,arch[1:]):
        for x in (-w/2+.1,0,w/2-.1):
            M((x,a[0],a[1]-.58),(x,b[0],b[1]-.58),.22,frame,.35)
        M((-w*.5,a[0],a[1]-.42),(w*.5,a[0],a[1]-.42),.18,frame,.22)
    n=len(arch)
    skin=[(x,y,z) for offset in (0,.155) for x in (-w/2,w/2) for y,z0 in arch for z in [z0-offset]]
    loops=[]
    for i in range(n-1):
        for u,v in ((0,1),(1,3),(3,2),(2,0)):
            loops.append((i+n*u,i+n*v,i+n*v+1,i+n*u+1))
    loops += [(0,2*n,3*n,n),(n-1,2*n-1,4*n-1,3*n-1)]
    k.mesh(name+'.Facing',skin,loops,plate,p,bevel=.035)
    for x in (-7.45,-3.7,0.,3.7,7.45):
        M((x,-15,.64),(x,15,.64),.25,frame,.48)
        for s in (-1,1):
            for y,z in (curve[0],curve[3],curve[5],curve[6],curve[7],curve[8]):
                if y>0 or s==1:
                    M((x,s*y,.62),(x,s*y,z-.46),.17,frame)
            M((x,0,11.58),(x,s*6.48,.69),.29,frame)
            M((x,s*6.48,3.4),(x,s*9.16,.69),.16,frame)
            M((x,0,1.),(x,s*4.31,5.32),.17,frame)
    for y in (-13.,-9.,-4.,0.,4.,9.,13.):
        M((-7.6,y,.7),(7.6,y,.7),.35,frame)
        for x in (-6.72,6.72):
            M((x-.25,y,.50),(x+.25,y,.50),.64,wheel,sides=16)
    f.flush(name)
    return p

def hardstand(prefix='Ground',location=(0,0,0),rotation=(0,0,0)):
    """Pad top, slopes and crawler ramp, double-ended trench and deflectors.
    Pair with cape(), launcher() and tower() at identical transforms. Clear
    throat X ±8.85, floor Z -24.32, black ridge across Y=0 at Z -11.52.
    Water sources are left dry for each shot's simulation. For collisions use
    the apron blocks, lining, invert and Deflector.Facing or their dimensions.
    """
    import random
    rng=random.Random(3901969)
    k=_Kit(prefix)
    root=k.empty('Hardstand',location,rotation)
    f=_Steel(k,root)
    M=f.member
    B=k.box
    z=PAD_BASE
    g=PAD_GRADE
    sy,ny=PAD_MOUTHS
    a=PAD_APRON[0]/2
    b=PAD_APRON[1]/2
    y0,y1=14.-b,14.+b
    j=PAD_TRENCH[0]/2
    concrete=_ground_finish(k,'Apron','B3AB99','77756D',.16,3.5,.006)
    road=_ground_finish(k,'Weathered path','9D9585','5A5552',.17,4,.004)
    strip=[_ground_finish(k,'Beton%d'%i,hi,lo,.21,9,.003) for i,(hi,lo) in
           enumerate((('C3BCAC','847767'),('C6BFAF','807264'),('B8AE9E','776A5A')))]
    gravel=_ground_finish(k,'River stone','B8A07F','7D634B',.58,8,.021)
    grass=_ground_finish(k,'Median','807943','585435',.21,9,.013)
    brick=_ground_finish(k,'Burnt firebrick','705C4E','241E1B',.64,18,.004)
    tar=k.mat('Joint','4B4845',.04,.86)
    tin=k.mat('Galvanized','949794',.66,.48,noise=14,bump=.0005)
    dark=k.mat('Oxidized','41484E',.45,.57,noise=8,bump=.0011)
    paint=k.mat('Lagging',PORCELAIN,.2,.49)
    rust=k.mat('Fittings','9F5034',.36,.55)
    yellow=k.mat('Safety','D2A146',.29,.47)
    def slabs(mat,p,q,r,t,count=1):
        p,q,r,t=map(Vector,(p,q,r,t))
        for i in range(count):
            pts=[u.lerp(v,l/count) for u,v,l in ((p,q,i),(p,q,i+1),(t,r,i+1),(t,r,i))]
            if count>1:
                M(pts[0]+Vector((0,0,.013)),pts[3]+Vector((0,0,.013)),.035,road,.03)
            if (pts[1]-pts[0]).cross(pts[3]-pts[0]).z<0:pts.reverse()
            _ground_face(f,mat if mat else rng.choice(strip),*pts)
    def rail(A,B):
        a,b=Vector(A),Vector(B)
        height=Vector((0,0,1.04))
        steps=max(1,math.ceil((a-b).length/2.2))
        for i in range(steps+1):
            x=a.lerp(b,i/steps)
            M(x,x+height,.056,tin)
        for t in (.47,1.0):
            M(a+t*height,b+t*height,.048,tin,sides=6)
    B('Invert',(0,14.,g-.25),(2*j,137.,.5),road,root)
    _deflector(k,root,'Deflector',(0.,0.),0.)
    _deflector(k,root,'Spare',(101.,150.),-pi/2,True)
    # Both mouths remain clear. Spare in a siding north of the mound as in L08.
    for i in range(20):
        l,h=i*pi/40,(i+1)*pi/40
        def siding(t,u):
            return (49.-(49.-u)*cos(t),101.+(49.-u)*sin(t),g+.03)
        slabs(concrete,siding(l,-9.),siding(h,-9.),siding(h,9.),siding(l,9.))
    B('Track bed',(84.,150.,g-.071),(70.,18.,.202),concrete,root)
    B('Runout',(0,91.75,g-.08),(18.,18.5,.22),concrete,root)
    for s in (-1,1):
        x=s*6.72
        path=[(x,sy,g+.1),(x,101.,g+.1)]+[(49.-(49.-x)*cos(i*pi/40),
              101.+(49.-x)*sin(i*pi/40),g+.1) for i in range(1,21)]+[(119.,150.+x,g+.1)]
        for u,v in zip(path,path[1:]):M(u,v,.15,dark,.19)
        B('Apron',(s*(a+j+.19)/2,14.,(g+z)/2),(a-j-.19,2*b,z-g),concrete,root,bevel=.025)
        B('Lining',(s*(j+.1),14.,(g+z)/2),(.20,137.,z-g),brick,root)
        for y in (sy+4.525,ny-4.525):
            B('Lip return',(s*14.52,y,(z+g)/2),(10.95,9.05,z-g),concrete,root)
        for i in range(39):
            h=g+.325*(i+1)
            M((s*(j+.004),sy,h),(s*(j+.004),ny,h),.017,tar,.021)
        for i in range(46):
            y=sy+2.99*i
            M((s*j,y,g),(s*j,y,z),.023,tar)
        # Feed header and inward-pointed cooling heads at the active wedge.
        M((s*8.71,-15.8,z-.38),(s*8.71,15.8,z-.38),.27,dark,sides=16)
        for i in range(17):
            y=1.85*(i-8)
            M((s*8.72,y,z-.38),(s*8.40,y,z-.60),.138,tin,sides=12)
            M((s*8.46,y,z-.56),(s*8.37,y,z-.63),.196,rust,sides=12)
        # The twin lanes leave 17.7 m between them. Approach on a five percent grade.
        toe=sy-256.
        for l,h,mat in ((j,20.,gravel),(20.,22.,grass),(22.,29.,road)):
            slabs(mat,(s*l,sy,z+.03),(s*h,sy,z+.03),(s*h,toe,g+.03),(s*l,toe,g+.03))
        for l,h in ((10.7,11.3),(17.7,18.3)):
            slabs(road,(s*l,sy,z+.035),(s*h,sy,z+.035),(s*h,toe,g+.035),(s*l,toe,g+.035))
        # Beyond the mouth the central runout rises gradually to the grassy median.
        rise=z+.03+(-120.-sy)*.05
        slabs(road,(0.,sy,g+.01),(s*j,sy,g+.01),(s*j,-120.,rise),(0.,-120.,rise))
        slabs(grass,(0.,-120.,rise),(s*j,-120.,rise),(s*j,toe,g+.03),(0.,toe,g+.03))
        slabs(road,(s*j,sy,z+.03),(s*j,sy,g),(s*j,toe,g-.02),(s*j,toe,g+.03))
        slabs(None,(s*29.,sy,z+.03),(s*29.,toe,g+.03),(s*29.12,toe,g),(s*79.,sy,g),32)
        # Fan the pour around the shoulder joining the ramp's long edge to
        # the end of the hardstand. A twisted four-corner panel would throw
        # a diagonal highlight across each bay in morning light.
        shoulder=[]; faces=[]; slots=[]
        nc,ns=14,16
        slabs(road,(s*20.,sy,z),(s*29.,sy,z+.03),(s*29.,y0,z+.03),(s*20.,y0,z))
        finishes=[rng.randrange(3) for _ in range(nc//2)]
        for col in range(nc+1):
            u=col/nc
            top=Vector((s*(29.+(a-29.)*u),y0,z+.03*(1-u)))
            foot=Vector((s*(29.+50.*u),sy,(z+.03)*(1.-u)+g*u))
            for row in range(ns+1):
                v=row/ns
                point=top.lerp(foot,v)
                if row and col and row<ns and col<nc:
                    point.z+=.15*sin(v*pi)*sin(u*pi)
                i=len(shoulder)
                shoulder.append(point)
                if col and row:
                    face=(i-ns-2,i-ns-1,i,i-1)
                    faces.append(face if s==1 else face[::-1])
                    slots.append(finishes[(col-1)//2])
            if not col%2:
                M(top+Vector((0,0,.007)),foot+Vector((0,0,.007)),.047,road,.019)
        apron=k.mesh('Shoulder',shoulder,faces,strip[0],root,True)
        for m in strip[1:]: apron.data.materials.append(m)
        apron.data.polygons.foreach_set('material_index',slots)
        for x in (23.,28.8):
            M((s*x,sy,z+.055),(s*x,toe,g+.055),.145,paint,.018)
        for x in (j,11.,12.3,16.5,17.8,19.8):
            M((s*x,sy,z+.058),(s*x,-15.,z+.058),.34 if x!=j else .09,road,.05)
        # Poured strips either side of the gas/terminal rooms, with a recessed arcade.
        for l,h,ll,hh in ((y0,9.,sy,9.),(43.,y1,43.,99.)):
            slabs(None,(s*a,l,z),(s*a,h,z),(s*79.,hh,g),(s*79.,ll,g),12)
        slabs(None,(s*20.,y1,z),(s*a,y1,z),(s*79.,99.,g),(s*20.,ny,g),8)
        slabs(concrete,(s*20.,y1,z),(s*20.,ny,g),(s*20.,ny,z),(s*20.,y1,z))
        B('Recess',(s*50.,26.,g+4.75),(1.2,34.,9.5),dark,root)
        B('Canopy',(s*56.,26.,z-3.35),(14.,34.,.93),strip[0],root,bevel=.07)
        slabs(None,(s*a,9.,z),(s*a,43.,z),(s*63.,43.,z-3.),(s*63.,9.,z-3.),7)
        M((s*62.55,9.,z-3.),(s*62.55,43.,z-3.),.9,strip[0],.54)
        for y in (9.,43.):
            _ground_face(f,strip[1],(s*a,y,g),(s*79.,y,g),(s*63.,y,z-3.),(s*a,y,z))
        for i in range(7):
            y=9.+i*34./6
            M((s*62.35,y,g),(s*62.35,y,z-3.),.58,strip[0])
            if i<6:
                M((s*50.75,y+.18,g+3.),(s*50.75,y+5.45,g+3.),.25,concrete,6.)
                for h in (1.,2.,3.,4.,5.):
                    M((s*50.9,y+.19,g+h),(s*50.9,y+5.42,g+h),.073,dark,.045)
        M((s*76.,-5.,g+.005),(s*76.,53.,g+.005),35.,road,.07)
        for y in (-9.,49.7):
            for j2 in range(4):
                yy=y+.62*j2
                M((s*46.,yy,z+.52),(s*80.,yy,g+.59),.18+.07*j2,tin if j2!=1 else paint,sides=10)
            for l in range(8):
                x=49.+4*l
                t=z+.27-(x-46.)*12.73/34
                M((s*x,y-.24,t),(s*x,y+2.15,t),.24,dark)
            for offset in (-.5,2.55):
                rail((s*49.,y+offset,z+.08),(s*79.,y+offset,g+.08))
                M((s*49.,y+offset,z+.063),(s*79.,y+offset,g+.063),.2,tar,.24)
            for i in range(11):
                u=i/11.
                M((s*(49.+30.*u),y-.46,z-12.8*u+.12),(s*(49.+30.*u),y+2.46,z-12.8*u+.12),.28,dark,.24)
        # Slab joints, approach lane and exposed duct crossing the concrete.
        for i in range(8):
            x=j+4.9*(i+1)
            M((s*x,y0,z+.002),(s*x,y1,z+.002),.028,road,.012)
        for i in range(23):
            y=y0+5.*(i+1)
            M((s*j,y,z+.004),(s*a,y,z+.004),.03,road,.012)
        M((s*26.,y0,z+.017),(s*26.,-14.,z+.017),7.,road,.027)
        rail((s*48.,-21.,z),(s*48.,57.,z))
        for y in (-6.,27.):
            M((s*49.,y,z+.17),(s*21.,y,z+.17),1.,dark,.32)
            for u in (-.32,0.,.32):
                M((s*49.,y+u,z+.39),(s*21.,y+u,z+.39),.19,tin,sides=12)
    f.flush('Earthworks')
    _pad_services(k,root,tin,dark,paint,yellow,rust)
    return root

def _pad_services(k,root,tin,dark,white,yellow,rust):
    """Mound pole lights, elevated pipe gantries and manifolds. All unoccupied."""
    import random
    rng=random.Random(19690716)
    z=PAD_BASE
    g=PAD_GRADE
    f=_Steel(k,root)
    M=f.member
    glass=k.mat('Lamp lens','ACBBC4',.49,.12)
    for i,(x,y) in enumerate(PAD_POLES):
        h=z+18.3
        M((x,y,z),(x,y,h),.186,tin,sides=12)
        M((x,y,z),(x,y,z+1.6),.355,dark,sides=12)
        M((x,y,z),(x,y,z+.27),.87,dark)
        t=atan2(-x,y)
        def p(u,v,w):return x+u*cos(t)-v*sin(t),y+u*sin(t)+v*cos(t),h+w
        M(p(-1.34,0,0),p(1.34,0,0),.116,tin)
        M(p(0,0,-1),p(0,0,1.4),.036,dark,sides=8)
        for a in (-1.,-.34,.34,1.):
            M(p(a,.26,.45),p(a,-.11,.20),.55,dark,.57)
            M(p(a,-.11,.20),p(a,-.14,.18),.42,glass,.47)
            M(p(a,.15,.10),p(a,-.12,.10),.068,tin)
        if i==1:
            M(p(0,0,1.27),p(.69,0,1.27),.045,dark,sides=6)
            for j in range(3):
                M(p(.69,0,1.27),p(.69+.24*sin(tau*j/3),.24*cos(tau*j/3),1.27),.045,tin,sides=6)
    for s in (-1.,1.):
        X=26.*s
        Y=33. if s==1 else 38.
        for x in (-2.7,2.7):
            for y in (-2.2,2.2):
                M((X+x,Y+y,z),(X+x,Y+y,z+10.3),.34,dark)
                M((X+x,Y+y,z),(X+x,Y+y,z+1.),.68,tin)
                for i in range(4):
                    zz=z+2.5*i
                    M((X+x,Y+y,zz),(X-x,Y+y,zz+2.5),.129,tin)
                    M((X+x,Y+y,zz),(X+x,Y-y,zz+2.5),.129,tin)
                    M((X+x,Y+y,zz+2.5),(X-x,Y+y,zz+2.5),.158,dark)
                    M((X+x,Y+y,zz+2.5),(X+x,Y-y,zz+2.5),.158,dark)
        for x in (-1.8,-.9,.0,.8,1.7):
            r=rng.choice((.42,.29,.56))
            M((X+x,Y,z),(X+x,Y,z+10.55),r,tin if x!=0 else white,sides=12)
            M((X+x,Y,z+10.4),(X+x,Y+3.,z+10.4),r,tin,sides=12)
            for j in range(4):
                M((X+x,Y,z+2.22*j+1.3),(X+x,Y,z+2.22*j+1.47),r+.13,dark,sides=12)
        for x in (-1.85,1.85):
            M((X+x,Y+2.7,z+.25),(X+x,Y+2.7,z+12.5),.22,dark)
            M((X+x,Y+2.7,z+12.5),(X+x,Y-.8,z+12.5),.22,dark)
        # Three raised pipe bundles over the ground-level service runs.
        for y in (Y-1.6,Y,Y+1.6):
            a=(X,y,z+6.4)
            b=(s*20.45,y-6.,z+6.4)
            M(a,b,.63,dark,sides=10)
            for d in (.0,.22,.44,.66,.88):
                p=Vector(a).lerp(Vector(b),d)
                M(p,p+(Vector(b)-Vector(a))*.025,.77,tin,sides=12)
        for x,y,w,d,h in ((44.,14.,4.,5.,2.9),(40.,-13.,2.,3.,1.6),(30.,55.,7.,5.,3.9),
                         (33.,13.,2.,10.,2.2),(45.,40.,4.,5.,1.8),(36.,-30.,2.,4.,1.3)):
            mat=rng.choice((white,tin,tin,dark))
            if s>0 and y in (13.,-13.):continue
            h*=rng.uniform(.58,1.1)
            M((s*x,y-d*.5,z+h*.5),(s*x,y+d*.5,z+h*.5),w,mat,h)
            M((s*x,y-d*.5-.14,z+h),(s*x,y+d*.5+.14,z+h),w+.21,dark,.16)
            for i in range(6):
                ht=z+h*(.29+.1*i)
                M((s*(x+w/2),y-d*.4,ht),(s*(x+w/2),y,ht),.12,dark,.083)
        for r,x,y in ((.4,42,1),(.3,36,21),(.35,38,-14),(.42,22,51),(.41,31,-29)):
            for side in (0,1,2):
                yy=y+side*1.05
                h=z+r+.6
                M((s*x,yy,h),(s*(x+5),yy,h),r*2,white if side==1 else tin,sides=12)
                M((s*x,yy,h),(s*x,yy,z),.27,dark,sides=8)
                M((s*(x+4),yy,h),(s*(x+4),yy,z),.31,dark,sides=8)
                M((s*(x+3),yy,h),(s*(x+3),yy,h+r+.46),.18,tin,sides=8)
                M((s*(x+3),yy,h+r+.38),(s*(x+3),yy,h+r+.48),.45,rust,sides=10)
        for x,y in ((35.,-37.),(37.,29.),(29.,46.),(45.,49.)):
            for step in range(14):
                a=x-.17*step
                M((s*a,y,z),(s*a,y,z+2.84),.11,dark,sides=8)
            for h in (.32,1.46,2.52):
                M((s*x,y,z+h),(s*(x-2.4),y,z+h),.18,tin)
        # Parallel pipe runs above the shoulder. Keep the gap under ML-1 open.
        x=s*46.52
        start=-44. if s>0 else -38.
        for j in range(22):
            y=start+4.66*j
            for d in (-.87,.87):
                M((x+d,y,z),(x+d,y,z+1.39),.117,dark)
            for h in (.32,1.18):
                M((x-1.,y,z+h),(x+1.,y,z+h),.13,tin)
            M((x-.87,y,z+.32),(x+.87,y,z+1.18),.091,dark)
        for j in range(3):
            d=(j-1)*.63
            th=(.47,.24,.34)[j]
            tube=(dark,white,tin)[j]
            M((x+d,start,z+1.48),(x+d,start+98.,z+1.48),th,tube,sides=10)
            M((x+d,start,z+1.48),(x+d,start,z+.06),th,tube,sides=10)
            for j2 in range(11):
                y=start+8.83*j2
                M((x+d,y,z+1.48),(x+d,y+.147,z+1.48),th+.13,dark,sides=10)
        for j in range(3):
            y=-27.+44.*j
            h=z+2.3-.32*j
            M((s*44.8,y,h),(s*35.,y,h),.29,tin,sides=10)
            M((s*44.8,y,h),(s*44.8,y,z),.29,tin,sides=10)
            M((s*35.,y,h),(s*35.,y,z),.29,tin,sides=10)
        # Low guard cables and drainage boxes down each side of the south ramp.
        for j in range(35):
            y=PAD_MOUTHS[0]-j*7.
            h=z-.35*j
            x=s*28.96
            if j%8==0:
                M((x,y,h-.15),(x,y-1.,h-.15),1.09,dark,.68)
                M((x,y,h+.21),(x,y-1.,h+.21),1.11,tin,.083)
            M((x,y,h+.06),(x,y,h+1.12),.089,dark,sides=6)
            if j:
                M((x,y,h+1.12),(x,y+7.,h+1.47),.066,tin)
                M((x,y,h+.48),(x,y+7.,h+.83),.043,dark)
        for j in range(3):
            x=s*(30.+j*.71)
            y=PAD_MOUTHS[0]
            h=z+.34+.12*j
            M((x,y,h),(x,y-224.,h-11.21),.21,(dark,white,tin)[j],sides=8)
            M((x,y,h),(x,-23.,h),.21,(dark,white,tin)[j],sides=8)
        for j in range(27):
            y=PAD_MOUTHS[0]-8.5*j
            h=z-.425*j
            M((s*29.76,y,h+.25),(s*31.62,y,h+.25),.133,tin)
            M((s*30.,y,h-.84),(s*30.,y,h+.29),.155,dark)
        # Lightweight access stair with safety rails.
        for i in range(65):
            u=i/65
            h=z-12.8*u
            x=s*(49.55+(79.-49.55)*u)
            M((x,-13.,h),(x,-10.8,h),.47,tin,.11)
            if i%5==0:
                for y in (-13.,-10.8):
                    M((x,y,h),(x,y,h+1.1),.073,tin,sides=6)
        for y in (-13.,-10.8):
            for h in (-.11,.57,1.1):
                M((s*49.55,y,z+h),(s*79.,y,g+h),.069 if h>0 else .28,tin)
        for x in (() if s>0 else (83.,89.,95.)):
            M((s*x,-24.,g+2.),(s*x,-15.,g+2.),2.7,white,sides=20)
            for y in (-23.,-18.,-16.):
                M((s*x,y,g),(s*x,y,g+1.95),1.98,dark,.32)
                M((s*x,y,g+2.),(s*x,y+.18,g+2.),2.81,tin,sides=20)
            M((s*x,-15.,g+2.),(s*x,-11.,g+2.),.405,tin,sides=10)
            M((s*x,-11.,g+2.),(s*x,-11.,g),.405,tin,sides=10)
        # Observation and floodlight platforms to each side of the ramp.
        for x,y in ((34.,-36.),(32.,-27.)):
            if x>33 and s>0:continue
            y+=1.8 if s<0 else -1.6
            x*=s
            for dx in (-1.2,1.2):
                for dy in (-.9,.9):
                    M((x+dx*1.86,y+dy,z),(x+dx,y+dy,z+4.1),.16,dark)
                    M((x+dx,y+dy,z+4.1),(x+dx,y+dy,z+5.25),.078,tin)
                    M((x+dx,y+dy,z+5.25),(x-dx,y+dy,z+5.25),.059,tin)
                    M((x+dx,y+dy,z+5.25),(x+dx,y-dy,z+5.25),.059,tin)
                    M((x+dx*1.82,y+dy,z),(x-dx,y+dy,z+3.96),.13,dark)
            M((x-1.4,y,z+4.15),(x+1.4,y,z+4.15),2.19,dark,.27)
            M((x,y,z+4.28),(x,y,z+6.76),.31,dark,sides=8)
            M((x+s*.4,y,z+6.77),(x-s*.61,y,z+6.77),.58,dark,.42)
            M((x+s*.4,y,z+6.77),(x+s*.48,y,z+6.77),.25,glass,sides=8)
            for i in range(11):
                t=i/10.
                M((x-.37,y-2.9+t*2,z+.3+t*3.70),(x+.37,y-2.9+t*2,z+.3+t*3.70),.2,tin,.08)
            for dx in (-.37,.37):
                M((x+dx,y-3.,z),(x+dx,y-.9,z+4.18),.11,dark)
        if s<0:continue
        # East service riser. L03 and LOOK 01 show a dark truss with return pipes.
        for side in (-1.,1.):
            for x in (21.66,24.48):
                y=10.2+side*1.36
                M((x,y,z),(x,y,3.73),.25,dark)
                for j in range(5):
                    h=z+j*3.
                    M((x,y,h),(x,10.2-side*1.36,h+3.),.13,tin)
                    M((x,y,h),(46.14-x,y,h+3.),.13,tin)
                    M((x,y,h),(46.14-x,y,h),.24,dark)
                    M((x,y,h),(x,10.2-side*1.36,h),.2,dark)
        for n in range(6):
            y=9.15+.41*n
            x=21.92+.36*n
            h=2.-.4*n
            M((x,y,z),(x,y,h),.34,tin,sides=12)
            M((x,y,h),(20.45,y,h),.34,tin,sides=12)
            for t in (.3,.47,.76):
                M((x,y,z+(h-z)*t),(x,y,z+(h-z)*t+.17),.48,dark,sides=12)
        for i in range(5):
            h=-3.42-.54*i
            x=27.+i*.68
            M((x,42.,z),(x,42.,h),.45,white,sides=10)
            M((x,42.,h),(x,37.,h),.45,white,sides=10)
            M((x,37.,h),(22.,37.,h),.45,white,sides=10)
            M((x,42.,h-.29),(x,42.,h-.12),.57,tin,sides=10)
        for i in range(5):
            x=32.+1.51*i
            y=15.+i*.52
            M((x,y,z),(x,y,z+1.7),.39,tin,sides=12)
            M((x,y,z+1.),(x,y,z+1.5),.74,dark,sides=10)
            M((x,y,z+1.7),(x,y,z+1.83),.79,yellow,sides=12)
            M((x,y,z+.5),(x,y+5.,z+.5),.32,tin,sides=10)
    # Shielded enclosure with a short overhead run and electrical gear on the east.
    for x,y,w,d,h in ((40.2,-39.,3.7,4.,2.56),(42.,-19.,2.1,8.,2.),(33.,47.,5.,7.1,3.7)):
        M((x,y,z+h*.5),(x,y+d,z+h*.5),w,dark,h)
        M((x,y-.08,z+h),(x,y+d+.08,z+h),w+.23,tin,.17)
        for i in range(3):
            u=y+d*.25*(i+1)
            M((x-.3*w,u,z+h),(x+.33*w,u,z+h),.56,dark,.54)
            M((x-.3*w,u,z+h+.32),(x+.33*w,u,z+h+.32),.61,white,.08)
            M((x+w*.5,u,z+h*.52),(x+w*.5+.06,u,z+h*.52),d*.18,tin,h*.7)
    for x,y in ((42.,-34.),(44.,-22.),(36.,-24.),(44.,32.)):
        for i in range(3):
            j=x-i*.78
            h=z+3.28-.46*i
            M((j,y,z),(j,y,h),.23,dark,sides=8)
            M((j,y,h),(j,y-3.,h),.23,tin,sides=8)
            M((j,y-3.,z),(j,y-3.,h),.23,dark,sides=8)
            M((j,y-1.,h+.38),(j,y-1.,h),.11,rust,sides=8)
            M((j,y-1.,h+.38),(j,y-1.,h+.48),.32,yellow,sides=8)
    f.flush('Services')

def _cape_lagoon(k):
    """Two lengths of wave. To advect, key the material's Drift input 1
    via set_cape(). T in range seconds, also when retimed.
    """
    mat=k.mat('Atlantic','1A424F',.18,.094)
    tree=mat.node_tree
    nt=tree.nodes
    link=tree.links.new
    p=nt.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.333
    c=nt.new('ShaderNodeTexCoord')
    c.location=(-1370,100)
    drift=nt.new('ShaderNodeVectorMath')
    drift.name='Drift'
    drift.operation='ADD'
    drift.location=(-1140,95)
    drift.inputs[1].default_value=(0,0,0)
    link(c.outputs['Object'],drift.inputs[0])
    n=None
    # Explicit small slope perturbations keep glints resolved at a grazing angle,
    # where screen-space bump derivatives filter the whole capillary pattern away.
    for i,(u,v,h) in enumerate(((.54,.95,.37),(2.4,5.6,.29))):
        t=nt.new('ShaderNodeVectorMath')
        t.operation='MULTIPLY'
        t.inputs[1].default_value=(u,v,1.)
        t.location=(-915,180-336*i)
        link(drift.outputs[0],t.inputs[0])
        f=nt.new('ShaderNodeTexNoise')
        f.location=(-705,180-336*i)
        f.inputs['Detail'].default_value=2.
        link(t.outputs[0],f.inputs[0])
        f.inputs['Scale'].default_value=1.
        def op(label,name,offset,source,second):
            a=nt.new('ShaderNodeVectorMath')
            a.operation=label
            a.location=(offset,230-336*i)
            a.label=name
            link(source,a.inputs[0])
            if isinstance(second,tuple):a.inputs[1].default_value=second
            else:link(second,a.inputs[1])
            return a.outputs[0]
        a=op('SUBTRACT','Slope',-520,f.outputs[1],(.5,.5,.5))
        b=op('MULTIPLY','Height',-350,a,(h*.68,h,0.))
        if i==0:n=b
        else:n=op('ADD','Cross ripples',-182,b,n)
    n=op('ADD','Mean surface',-18,n,(0.,0.,1.))
    norm=nt.new('ShaderNodeVectorMath')
    norm.operation='NORMALIZE'
    norm.location=(176,-116)
    link(n,norm.inputs[0])
    p.location=(417,195)
    nt.get('Material Output').location=(742,166)
    link(norm.outputs[0],p.inputs['Normal'])
    return mat

def _barrier(k,root,sand,dune,scrub,lawn):
    """A low barrier spit with inlets and the remnant lagoons between the ridges.
    Derived shapes, suitable for tower lenses and ground sightlines only.
    """
    import numpy as np
    rng=np.random.default_rng(396)
    ax=np.r_[np.arange(-9000.,-2500.,97.),np.arange(-2490.,-720.,42.),
             np.arange(-712.,1460.,13.),np.arange(1470.,4200.,47.)]
    ay=np.r_[np.arange(-9600.,-2600.,103.),np.arange(-2590.,-980.,41.),
             np.arange(-976.,987.,13.),np.arange(990.,2650.,43.),np.arange(2652.,9600.,109.)]
    X,Y=np.meshgrid(ax,ay)
    g=PAD_GRADE
    S=PAD_SEA
    def noise(x,y):
        r=rng.uniform(-1,1,(257,257))
        a,b=np.mod(x,256),np.mod(y,256)
        i,j=a.astype(np.int32),b.astype(np.int32)
        p,q=a-i,b-j
        p*=p*(3.-2*p)
        q*=q*(3.-2*q)
        return (1.-p)*((1.-q)*r[i,j]+q*r[i,j+1])+p*((1.-q)*r[i+1,j]+q*r[i+1,j+1])
    t=X+.276*Y
    wave=noise(t/144,Y/433)+.62*noise(t/280,Y/611)+.31*noise(t/39,Y/114)
    coast=1080.-.276*Y+31.*noise(X/932,Y/415)
    D=coast-X
    H=S+2.35*wave+.13
    H=np.where((D<175.)&(D>0),S+np.minimum(D/17,1.9)+.45*wave,H)
    H=np.where(D<0,S-3.,H)
    H=np.where((D>2550.)&(D<4900.),H-2.,H)
    H=np.where(D>4900.,H+1.7,H)
    H=np.where((D>270.)&(D<540.)&(abs(Y)<795.),S-1.,H)
    # Crawlerway runs south, then SSW past the service tower stand.
    slope=(Y+706.)*.56-43.
    H=np.where(((abs(X)<44.)&(Y<-415.)&(Y>-760.))|
          ((abs(X-slope)<48.)&(Y<=-716.)&(Y>-2660.))|
          ((Y<-2640.)&(Y>-2725.)&(X<-1100.)),g-.16,H)
    octagon=np.maximum(np.maximum(abs(X),abs(Y)),(abs(X)+abs(Y))*.70710678)
    H=np.where(octagon<570.,g-.41+.60*wave,H)
    H=np.where(octagon<484.,g-.064,H)
    H=np.where((octagon>482.)&(octagon<551.),g-.18+.42*wave,H)
    # Low tidal pool in front of the ESE range sites.
    waterline=X*.815-Y*.58
    offset=X*.58+Y*.815
    H=np.where((waterline>559.+6.*wave)&(abs(offset)<282.)&(waterline<936.),S-1.,H)
    veg=np.select((D<52.,D<125.,(waterline>540.)&(abs(offset)<245.)),(0,1,4),default=2)
    m,n=H.shape
    verts=np.stack((X,Y,H),axis=2).reshape(-1,3)
    first=np.arange(m*n,dtype=np.int32).reshape(m,n)[:-1,:-1].ravel()
    faces=np.stack((first,first+1,first+n+1,first+n),axis=1)
    island=k.mesh('Merritt',verts.tolist(),faces.tolist(),sand,root,True)
    strand=_ground_finish(k,'Wet strand','978263','312E21',.55,2.84,.086,.78)
    for mat in (dune,scrub,lawn,strand):island.data.materials.append(mat)
    island.data.polygons.foreach_set('material_index',veg[:-1,:-1].ravel().astype(np.int32))
    # Irregular stands of low scrub out by the water, clear of the camera ring.
    bush=[_ground_finish(k,'Coastal%d'%i,hi,lo,.87,2.63,.39,.93) for i,(hi,lo) in enumerate((
         ('35422B','162512'),('324327','0E1711'),('565431','27291E'),('4E532D','172019')))]
    f=_Steel(k,root)
    patches=np.argwhere((H>S+.28)&(octagon>513.)&(D>76.)&(octagon<1950.))
    fronds=[k.mat('Frond%d'%i,c,0,.95) for i,c in enumerate(
        ('22301B','18291B','343E1E','4D5628','41461F','515322','706438'))]
    def crown(x,y,z,w,h,mat,close):
        verts,faces=f.batch.setdefault(mat,([],[]))
        a=len(verts)
        verts.append((x,y,z+h))
        skew=U(.64,1.69)
        for row in range(2):
            for i in range(7):
                t=tau*i/7
                d=(.54 if row==0 else 1.12)*U(.65,1.35)
                verts.append((x+w*d*cos(t),y+w*d*skew*sin(t),z+(h*U(.24,.95) if row==0 else (-.44 if close else -1.9))))
        for i in range(7):
            q,r=a+i+1,a+(i+1)%7+1
            faces.extend(((a,q,r),(q,q+7,r+7,r)))
        if close:
            # Asymmetrical sprays break the sunlit edge of the palmettos.
            for b in range(4 if w<1.3 else 3):
                t=U(0,tau)
                sx,sy=x+.25*w*cos(t),y+.25*w*sin(t)
                zz=z+U(.41,.91)*h
                arm=U(.19,.51)*min(1.5,h+.4)
                for j in range(7):
                    q=t+(j-3)*.675
                    x1=sx+w*.63*cos(q)
                    y1=sy+w*.63*skew*sin(q)
                    z1=zz+arm*U(-.31,1.21)
                    u,v=arm*sin(q)*.12,-arm*cos(q)*.12
                    _ground_face(f,fronds[rng.integers(len(fronds))],(sx,sy,zz),
                                 (x1+u,y1+v,z1),(x1+arm*.49*cos(q),y1+arm*.49*sin(q),z1+.04),
                                 (x1-u,y1-v,z1))
    U=rng.uniform
    def stand(x,y,z,w,h,count):
        for i in range(count):
            u,v=U(-w,w),U(-w,w)
            radius=U(.5,1.13)*w/sqrt(count)*1.59
            t=h*U(.38,1.09)
            crown(x+u,y+v,z,radius,t,bush[rng.integers(4)],count>4 or w<1.6)
    for jj,ii in patches[::4]:
        x,y,z=X[jj,ii],Y[jj,ii],H[jj,ii]
        if abs(x)<46 and y<-400:continue
        if abs(x-((y+706.)*.56-43.))<48. and y<-685.:continue
        if X[jj,ii]*.815-Y[jj,ii]*.58>426 and abs(offset[jj,ii])<296:continue
        stand(x,y,z,U(3.2,11.2),U(.64,3.6),3)
    for i in range(173):
        r,d=U(513.,544.),U(-163.,154.)
        x,y=.815*r+.58*d,-.58*r+.815*d
        if max(abs(x),abs(y),(abs(x)+abs(y))*.7071)<487:continue
        stand(x,y,g-.35,U(1.3,5.5),U(.49,1.64),14)
        if i%3==0:stand(x,y,g-.30,U(1.71,4.5),U(.8,2.12),23)
    # The broken tideline slopes away from the upright flats.
    r=np.r_[0.:235.:.188]
    d=r-145.+rng.uniform(-.16,.16,len(r))
    r=rng.uniform(547.,563.,len(r))
    x,y=.815*r+.58*d,-.58*r+.815*d
    def height(x,y):
        i,j=np.searchsorted(ax,x)-1,np.searchsorted(ay,y)-1
        u,v=(x-ax[i])/13.,(y-ay[j])/13.
        return (H[j,i]*(1-u)+H[j,i+1]*u)*(1-v)+(H[j+1,i]*(1-u)+H[j+1,i+1]*u)*v
    z=height(x,y)
    vertices=[]
    blades=[]
    colours=[]
    # One clump bends together. Nearby clumps see the same gust with a small delay.
    tips=[]
    for a,b,c in zip(x,y,z):
        if c<S-.12:continue
        h=U(.24,.88)*min(1.,max(.1,c-S)+.3)
        if c>S+.32 and U(0,1)<.39:
            stand(a,b,c-.14,U(.27,.86),h*.82,5)
        if U(0,1)<.18:continue
        for j in range(28):
            X1,Y1=a+U(-1.2,1.2),b+U(-.82,.82)
            lengths=U(.29,1.23)*h
            i=len(vertices)
            vertices.extend(((X1,Y1,c-.41),(X1+.026,Y1+.047,c-.41),
                          (X1+U(-.16,.13),Y1+.23*lengths+U(.04,.11),c+lengths)))
            blades.append((i,i+1,i+2))
            colours.append(int(rng.integers(len(fronds))))
            tips.append(U(.7,1.2)*lengths)
    reeds=k.mesh('Sea oats',vertices,blades,fronds[0],root)
    for m in fronds[1:]:reeds.data.materials.append(m)
    reeds.data.polygons.foreach_set('material_index',colours)
    reeds.shape_key_add(name=k._name('Rest'),from_mix=False)
    reeds.data.shape_keys.name=k._name('Breeze')
    root['cape_grass']=reeds
    # Tether roots. Weight the tips across four overlapping gusts.
    arr=np.asarray(vertices,dtype=np.float32)
    tip=arr[2::3]
    phase=np.mod((-tip[:,0]*.08716+tip[:,1]*.99619)*.52,4.)
    for n in range(4):
        gust=reeds.shape_key_add(name=k._name('Gust%d'%n),from_mix=False)
        data=arr.copy()
        w=np.maximum(1.-abs(np.mod(phase-n+2.,4.)-2.),0.)*np.asarray(tips)
        data[2::3]+=np.outer(w,(-.01656,.1893,-.055)).astype(np.float32)
        gust.data.foreach_set('co',data.ravel())
    for mat,(verts,faces) in f.batch.items():
        k.mesh('Hammocks',verts,faces,mat,root,mat in bush)

def set_cape(root,T,frame=None):
    """Pose lagoon ripples and anchored sea oats. Key one sample per output
    frame when seen in A–C. T is range time in seconds. Breeze from 175°.
    """
    import random
    drift=root['cape_water'].node_tree.nodes['Drift'].inputs[1]
    drift.default_value=(.04532*T,-.51802*T,0.)
    if frame is not None:drift.keyframe_insert(data_path='default_value',frame=frame)
    def air(t,channel):
        i=math.floor(t)
        u=t-i
        s=u*u*(3.-2.*u)
        a=random.Random(506+channel+19*i).random()
        b=random.Random(506+channel+19*(i+1)).random()
        return a+(b-a)*s
    gusts=root['cape_grass'].data.shape_keys.key_blocks
    for n in range(4):
        t=T-n*.585
        gust=gusts[n+1]
        gust.value=.06+.27*air(t*.64,0)+.44*air(t*2.65,1)+.23*air(t*6.3,2+n)
        if frame is not None:gust.keyframe_insert(data_path='value',frame=frame)
    return root

def cape(prefix='Cape',location=(0,0,0),rotation=(0,0,0)):
    """914 m site to the Atlantic for ground, hill and tower views.
    Call hardstand() separately. Use PAD_CAMERA for the metric camera
    and CAPE_WATER across the lagoon. Look to (0,0,50) at 47 mm and
    (0,0,45) at 90 mm, respectively, on a 36 mm horizontal gate.
    Use set_cape(root,T,frame) for the water and grasses.
    """
    k=_Kit(prefix)
    root=k.empty('Cape',location,rotation)
    g=PAD_GRADE
    B=k.box
    f=_Steel(k,root)
    M=f.member
    water=_cape_lagoon(k)
    root['cape_water']=water
    white=k.mat('Enamel',PORCELAIN,.16,.49,noise=3,bump=.001)
    tin=k.mat('Galvanized','9A9992',.6,.51,noise=5,bump=.0007)
    black=k.mat('Target','333436',.43,.56)
    sand=_ground_finish(k,'Sand','D6C9AC','988974',.041,2.,.019)
    dune=_ground_finish(k,'Sea oats','AF9962','766948',.021,.18,.42)
    scrub=_ground_finish(k,'Scrub','71724C','1C342C',.019,.28,.56)
    lawn=_ground_finish(k,'Cut grass','826D41','333C25',.031,1.18,.029)
    road=_ground_finish(k,'Service road','86857D','5A5750',.038,.9,.008)
    gravel=_ground_finish(k,'River stone','B8A07F','7D634B',.58,8,.021)
    B('Water',(0,0,PAD_SEA-.25),(52000.,52000.,.5),water,root)
    _barrier(k,root,sand,dune,scrub,lawn)
    # Perimeter, drain apron and concrete service drives.
    edge=457.
    q=edge*(sqrt(2.)-1.)
    polygon=((-edge,q),(-q,edge),(q,edge),(edge,q),(edge,-q),(q,-edge),(-q,-edge),(-edge,-q))
    _ground_face(f,lawn,*[(x*.978,y*.978,g-.005) for x,y in reversed(polygon)])
    import random
    bank=random.Random(457)
    points=[]
    for (x,y),(u,v) in zip(polygon,polygon[1:]+polygon[:1]):
        for i in range(62):
            scale=bank.uniform(1.042,1.061)
            points.append(((x+(u-x)*i/62.)*scale,(y+(v-y)*i/62.)*scale,g-.027))
    _ground_face(f,sand,*reversed(points))
    ditch=k.mat('Drain','3D4034',.08,.63)
    for (x,y),(u,v) in zip(polygon,polygon[1:]+polygon[:1]):
        M((x,y,g+.024),(u,v,g+.024),14.,sand,.08)
        M((x,y,g+.097),(u,v,g+.097),9.,road,.085)
        M((x,y,g-.02),(x,y,g+.16),9.45,road,sides=16)
        # Concrete pad edge, cable duct and a line of steel fence posts.
        M((x*1.018,y*1.018,g+.13),(u*1.018,v*1.018,g+.13),.51,road,.32)
        for i in range(65):
            t=i/65.
            x1=(x+(u-x)*t)*1.022
            y1=(y+(v-y)*t)*1.022
            if abs(x1)<42. and y1<0.:continue
            M((x1,y1,g-.16),(x1,y1,g+1.93),.092,tin,sides=6)
            M((x1,y1,g+1.93),(x1+(u-x)/64.7,y1+(v-y)/64.7,g+1.93),.035,tin)
    for d in (-1.,1.):
        M((d*111.,-453.,g-.07),(d*111.,124.,g-.07),3.4,ditch,.16)
        M((d*114.,-441.,g+.02),(d*114.,140.,g+.02),2.7,sand,.09)
        M((d*88.,22.,g+.02),(d*457.,150.,g+.02),7.2,road,.25)
        M((d*88.,17.,g+.012),(d*409.,-237.,g+.012),7.2,road,.25)

        M((d*64.,108.,g+.044),(d*152.,457.,g+.044),4.6,road,.11)
        M((d*84.,22.,g+.04),(d*80.,-56.,g+.04),9.2,road,.18)
        M((d*85.,22.,g+.03),(d*64.,108.,g+.03),7.,road,.19)
        M((d*61.,97.,g+.051),(d*52.,173.,g+.051),4.,sand,.17)
        M((d*52.,173.,g+.064),(d*84.,173.,g+.064),4.,sand,.17)
        M((d*52.,-192.,g+.056),(d*35.,-458.,g+.056),5.,road,.17)
        M((d*52.,-192.,g+.046),(d*86.,-78.,g+.046),5.,road,.17)
        M((d*86.,-78.,g+.028),(d*80.,-56.,g+.028),5.,road,.17)
        # Parallels carved by tyres and a pale gravel verge along the engineering road.
        r=220. if d<0 else 166.
        M((d*r,-219.,g+.029),(d*296.,-351.,g+.029),6.5,road,.15)
        for u in (-3.79,3.79):
            M((d*r+u,-219.,g+.07),(d*296.+u,-351.,g+.07),.68,sand,.065)
        M((d*112.,-166.,g+.066),(d*r,-166.,g+.066),7.,road,.166)
        M((d*86.,-78.,g+.083),(d*112.,-166.,g+.083),7.,road,.166)
        M((d*r,-166.,g+.075),(d*r,-219.,g+.075),7.,road,.166)
        M((d*r,-219.,g+.056),(d*100.,-219.,g+.056),7.,road,.166)
        M((d*100.,-219.,g+.066),(d*74.,-119.,g+.066),7.,road,.166)
        for x,y in ((r,-219.),(100.,-219.),(r,-166.),(112.,-166.),(86.,-78.)):
            M((d*x,y,g),(d*x,y,g+.182),8.7,road,sides=16)
        # Straight insulated cryogenic runs on small stands, as in L03.
        A=Vector((d*80.,50.8,g+1.1))
        C=Vector((d*306.,305.,g+1.1))
        for j in (-1.,1.):
            offset=Vector((j*.61,0.,0.))
            M(A+offset,C+offset,.62 if j<0 else .32,white if j<0 else tin,sides=10)
        for i in range(46):
            P=A.lerp(C,i/45)
            M(P+Vector((-1.1,0,-.4)),P+Vector((1.1,0,-.4)),.28,tin)
            M(P+Vector((0,0,-.4)),P+Vector((0,0,-1.11)),.34,black)
        for i in range(4 if d<0 else 1):
            x=d*(142.+i*18.)
            B('Concrete pad',(x,-191.,g+.06),(18.,43.,.16),sand,root)
            B('Cabin',(x,-191.,g+2.),(8.,23.,3.87),white,root)
            B('Roof',(x,-191.,g+4.),(8.22,23.36,.21),tin,root)
            for j in range(6):
                M((x-4.02,-199.+j*3.,g+2.5),(x+4.02,-199.+j*3.,g+2.5),1.26,black,1.31)
            for offset in (-8.,5.):
                M((x-2.3,-191.+offset,g+4.21),(x+2.,-191.+offset,g+4.21),1.8,black,.39)
                for w in (-1.3,-.32,.66,1.64):
                    M((x+w,-191.+offset,g+4.43),(x+w,-191.+offset,g+4.56),.58,tin,sides=8)
            M((x-3.2,-203.,g+.13),(x+3.2,-203.,g+.13),3.1,road,.37)
            M((x-1.,-202.66,g+1.41),(x+1.,-202.66,g+1.41),.42,tin,2.82)
            M((x-1.4,-202.91,g+2.82),(x+1.4,-202.91,g+2.82),.98,black,.18)
            for side in (-1,1):
                M((x+3.12*side,-203.6,g+.2),(x+3.12*side,-203.6,g+1.16),.18,tin)
    for x,y,w,h in CAPE_PONDS:
        B('Bund',(x,y,g+.08),(w+7,h+7,.23),sand,root)
        B('Retention',(x,y,g+.19),(w,h,.06),water,root)
    for x,y,r in CAPE_TANKS:
        B('Plinth',(x,y,g+.091),(58.,46.,.34),road,root)
        k.ball('Cryogen',(x,y,g+14.),r,white,root,n=52)
        k.cyl('Valve',(x,y,g+24.97),1.8,.48,tin,root)
        for i in range(16):
            u=x+8.8*cos(i*pi/8)
            v=y+8.8*sin(i*pi/8)
            M((u,v,g),(u,v,g+9.),.61,tin,sides=8)
            M((u,v,g+6.8),(u,v,g+8.6),.90,black,sides=8)
        k.tube('Ring',[(x+10.84*cos(tau*j/64),y+10.84*sin(tau*j/64),g+14.) for j in range(64)],.079,tin,root,True)
        M((x,y-11.,g),(x,y-11.,g+15),.30,tin)
        M((x,y-11.,g+15),(x,y,g+25),.24,tin)
    for i in range(3):
        x=330.+i*12.
        k.cyl('RP-1',(x,253.,g+4.),4.69,8.,white,root,bevel=.12)
        k.cyl('RP-1 roof',(x,253.,g+8.38),4.77,.76,tin,root,r2=.03)
    B('Burn pond',(233.,290.,g+.075),(34.,31.,.21),water,root)
    for i in range(6):
        M((221.+i*4.85,275.,g+.43),(221.+i*4.85,305.,g+.43),.22,tin)
    # Six metric sites, all with a 26 m target offset left. No rig in front of PAD_CAMERA.
    for az in (-15.,57.,120.,165.,233.,293.):
        x=sin(radians(az))
        y=cos(radians(az))
        def pt(r,d,h):return (x*r-y*d,y*r+x*d,g+h)
        distance=457./max(abs(x),abs(y),.7071*(abs(x)+abs(y)))
        M(pt(393.,0,.11),pt(distance,0,.11),6.5,road,.19)
        M(pt(396.,-14.,.22),pt(396.,14.,.22),10.,sand,.20)
        M(pt(327.5,-7.8,0),pt(327.5,-7.8,26),.25,black,sides=10)
        for h in (2.,8.,14.,20.,25.9):
            M(pt(327.5,-7.8,h),pt(327.5,-8.23,h),.095,black)
            M(pt(327.5,-8.23,h-.13),pt(327.5,-8.23,h+.13),.21,white,.23)
        for j in range(-2,3):
            d=5.*j
            M(pt(394.,d,.39),pt(398.,d,.39),3.9,tin,.19)
            M(pt(396.,d,.46),pt(396.,d,2.),.77,tin)
            M(pt(396.,d,.48),pt(396.,d,.63),1.46,black)
            M(pt(396.,d,1.78),pt(396.,d,2.),1.07,black)
            M(pt(395.5,d,2.08),pt(396.5,d,2.08),1.2,white,.56)
            M(pt(395.9,d,2.06),pt(396.9,d,2.06),.73,tin,.42)
            M(pt(395.5,d,2.08),pt(394.96,d,2.21),.36,black,sides=10)
            for o in (-.7,.7):
                M(pt(396.,d+o,.51),pt(396.,d+o,1.73),.046,black)
                M(pt(396.,d+o,1.73),pt(396.5,d+o,1.73),.046,black)
    # South approach and bend towards the VAB, islands in the lagoon beyond.
    T=-PAD_MOUTHS[0]+256.
    bend=math.atan(.56)
    spine=[(0.,-T,0.),(0.,-540.,0.)]+[(-340.+340.*cos(i*bend/12),-540.-340.*sin(i*bend/12),
            i*bend/12) for i in range(1,13)]+[(-1150.,-2682.,bend),(-6800.,-2682.,pi/2)]
    for (x,y,t),(u,v,h) in zip(spine,spine[1:]):
        for mid,r,mat,height in ((0,35,sand,.009),(0,20,lawn,.039),(-14.425,5.575,gravel,.083),
                                  (14.425,5.575,gravel,.083),(25.,3.5,road,.07),(-25.,3.5,road,.07)):
            _ground_face(f,mat,*[(X+a*cos(A),Y-a*sin(A),g+height) for X,Y,A,a in
                ((x,y,t,mid-r),(u,v,h,mid-r),(u,v,h,mid+r),(x,y,t,mid+r))])
        M((x,y,g-1.57),(u,v,g-1.57),67.,sand,3.12)
    B('Azimuth building',(0,-210.,g+2.14+5.02),(8.2,12.,4.3),white,root)
    B('Azimuth roof',(0,-210.,g+4.3+5.02),(8.6,12.4,.24),tin,root)
    for s in (-1,1):
        x=s*4.16
        M((x,-215.,g+7.77),(x,-205.,g+7.77),.22,tin,1.82)
        for j in range(6):
            y=-214.+j*1.57
            M((x-.14,y,g+7.72),(x+.14,y,g+7.72),1.3,black,1.33)
        M((x,-208.,g+9.44),(x,-208.,g+10.8),.09,black,sides=8)
        M((x,-215.,g+4.88),(x,-204.,g+4.88),.4,road,.59)
    M((0,-214.,g+9.61),(0,-211.,g+9.61),4.,tin,.82)
    M((0,-214.,g+10.06),(0,-211.,g+10.06),4.26,black,.16)
    # Service structure already parked off the crawlerway, ~2.1 km away.
    x,y=-805.,-1940.
    B('Parking',(x+16.,y,g-1.6),(115.,130.,3.51),sand,root)
    for dx in (-17.,17.):
        for dy in (-17.,17.):
            M((x+dx,y+dy,g),(x+dx,y+dy,g+122.5),1.35,tin)
            for j in range(14):
                h=g+8.75*j
                M((x+dx,y+dy,h),(x-dx,y+dy,h+8.75),.58,tin)
                M((x+dx,y+dy,h),(x+dx,y-dy,h+8.75),.58,tin)
                M((x+dx,y+dy,h),(x-dx,y+dy,h),.74,black)
                M((x+dx,y+dy,h),(x+dx,y-dy,h),.74,black)
    B('Parked platforms',(x,y,g+83.),(23.,24.,66.),tin,root)
    f.flush('Site')
    return set_cape(root,0.)

# Mobile Launcher 1. All coordinates relative to the F-1 exit plane.
# References: LAUNCH 1.1–1.5, L06/09/10, TIS figs 8 and 22, E-8.
# The footprint, opening and attachment stations are interfaces. Individual
# casting profiles, controls and pipe routes are reconstructions.
ML_DIE_Z=5.810
ML_SHOE=(5.218,.154,ML_DIE_Z)    # each anchor has a pair, ±Y in local axes
ML_FOOTPRINT=(2.70,1.80)
ML_PEDESTALS=tuple((18*s,y) for s in (-1,1) for y in (-12.45,9.8,32.05))
ML_STIFFENERS=tuple((10.53*s,7.46*t) for s in (-1,1) for t in (-1,1))
ML_TSM_DEG=(10,170,190)           # couplings on the S-IC measured from +X
ML_TSM_NAMES=('1-2','3-2','3-4')
ML_TSM_RZ=(5.16,6.30)
ML_TIE_T=(.30,.50)
ML_COVER_T=(.55,1.)
ML_TAIL_T=(.45,1.05)
# Tested sight lines derived from E-8 and the shoe. Reconstructed camera
# coordinates for scale. Lenses assume a 36 mm film gate.
ML_E8, ML_E8_AIM, ML_E8_MM=(-12.55,13.90,5.75),(-.56,0.,6.50),24.
ML_JAW, ML_JAW_AIM, ML_JAW_MM=(6.49,-4.2,6.46),(6.37,.15,5.52),41.
# Reconstructed well-wall views for the transients. Stay out of the
# plume itself. These are sightlines, not surveyed AS-506 mount records.
ML_LIP, ML_LIP_AIM, ML_LIP_MM=(6.697,.35,-1.21),(2.88,3.25,-.56),22.
ML_WELL, ML_WELL_AIM, ML_WELL_MM=(-6.65,5.91,-2.61),(-2.95,3.35,-.38),17.
ML_CURTAIN_Z=PAD_Z-.204           # water curtain slot around the blast liner
# Nozzle lips in the same coordinates. Start spray at T+2, into the well.
ML_NOZZLES=tuple((x,y,PAD_Z+.198) for d in (-1,1)
    for x,y in ([(d*10.45,a) for a in (-9.10,-7.,-4.95,-2.9,2.9,4.95,7.,9.10)]+
                [(a,d*10.45) for a in (-8.2,-5.5,-2.8,2.8,5.5,8.2)]))+((0,10.45,PAD_Z+.198),)

def set_launcher(root,T,frame=None):
    """Pose launcher() at range time T seconds. Pass frame to key this sample.
    Sample every output frame through .30–1.36, including endpoints. The two
    draw pins on each saturn() shoe travel up with the vehicle in fixed dies.
    The jets, water and ice are separate simulations belonging to the shot.
    """
    def progress(times):
        a,b=times
        t=max(0.,min(1.,(T-a)/(b-a)))
        return t*t*(3.-2.*t)
    def key(name,amount,path='rotation_euler',axis=1):
        o=root[name]
        getattr(o,path)[axis]=amount
        if frame is not None: o.keyframe_insert(path,index=axis,frame=frame)
    for n in '1234':
        key('Clamp'+n,radians(77)*progress(ML_TIE_T))
        key('Cover'+n,-radians(76)*progress(ML_COVER_T) if n!='1' else 0.)
    for n in '123':
        key('Carrier'+n,.215*progress((ML_TAIL_T[0],.535)),'location',0)
        key('Tail'+n,radians(86)*progress((.49,ML_TAIL_T[1])))
        key('Visor'+n,-radians(69)*progress((1.05,1.36)))
    return root

def _ml_finish(m,freq=.73,wet=False,vertical=False,wear=None,repeat=1.5):
    """Faded shop paint, streaks on upright faces or patchy damp steel."""
    nt=m.node_tree
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    uv=next(u for u in nt.nodes if u.type=='TEX_COORD')
    def add(t,x,y):
        n=nt.nodes.new(t)
        n.location=(x,y)
        return n
    mul=add('ShaderNodeVectorMath',-1030,455)
    mul.operation='MULTIPLY'
    mul.inputs[1].default_value=(2.,2.,.22) if vertical else (1.,1.,1.)
    link(uv.outputs['Object'],mul.inputs[0])
    tex=add('ShaderNodeTexNoise',-808,520)
    tex.inputs['Scale'].default_value=freq
    tex.inputs['Detail'].default_value=6.
    tex.inputs['Roughness'].default_value=.68
    link(mul.outputs[0],tex.inputs[0])
    tone=add('ShaderNodeValToRGB',-524,518)
    levels=(.53,1.24) if vertical or wet else (.83,1.09)
    for e,pos,amount in zip(tone.color_ramp.elements,(.32,.64),levels):
        e.position=pos
        e.color=tuple(amount*c for c in m.diffuse_color[:3])+(1.,)
    link(tex.outputs[0],tone.inputs[0])
    link(tone.outputs[0],bs.inputs['Base Color'])
    if wear is not None:
        # The single CC0 scratch map is scalar data. World scale in metres
        # comes from object coordinates, so the wear moves with each part.
        scale=add('ShaderNodeVectorMath',-1240,-514)
        scale.operation='SCALE'
        scale.inputs['Scale'].default_value=1/repeat
        link(uv.outputs['Object'],scale.inputs[0])
        pic=add('ShaderNodeTexImage',-1030,-514)
        pic.image=wear
        pic.projection='BOX'
        pic.projection_blend=.18
        link(scale.outputs[0],pic.inputs[0])
        erode=add('ShaderNodeBump',-361,-519)
        erode.inputs['Distance'].default_value=min(.00072,repeat*.00049)
        erode.inputs['Strength'].default_value=.64
        erode.invert=True
        link(bs.inputs['Normal'].links[0].from_socket,erode.inputs['Normal'])
        link(pic.outputs[0],erode.inputs['Height'])
        link(erode.outputs[0],bs.inputs['Normal'])
        rough=add('ShaderNodeMapRange',-589,-711)
        for i,v in enumerate((.08,.4,m.roughness-.064,m.roughness+.243),1):
            rough.inputs[i].default_value=v
        link(pic.outputs[0],rough.inputs[0])
        link(rough.outputs[0],bs.inputs['Roughness'])
        fade=add('ShaderNodeMixRGB',-217,481)
        fade.blend_type='MULTIPLY'
        fade.inputs[2].default_value=(.28,.25,.21,1)
        link(pic.outputs[0],fade.inputs[0])
        link(tone.outputs[0],fade.inputs[1])
        link(fade.outputs[0],bs.inputs['Base Color'])
    if wet:
        # Clear coat breaks into islands along welds and shallow deck hollows.
        water=add('ShaderNodeMapRange',-478,878)
        for i,val in enumerate((.425,.508,.94,.05),1): water.inputs[i].default_value=val
        link(tex.outputs[0],water.inputs[0])
        link(water.outputs[0],bs.inputs['Coat Weight'])
        bs.inputs['Coat IOR'].default_value=1.333
        bs.inputs['Coat Roughness'].default_value=.07

def _ml_plate(k,par,name,section,y,width,m,b=.012):
    # Extrude a radial XZ silhouette along Y. Positive winding faces -Y.
    n=len(section)
    if sum(x*section[(j+1)%n][1]-z*section[(j+1)%n][0] for j,(x,z) in enumerate(section))<0:
        section=section[::-1]
    v=[(x,y+s*width/2,z) for s in (-1,1) for x,z in section]
    f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
    f.extend((j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n))
    return k.mesh(name,v,f,m,par,bevel=b)

def launcher(prefix='ML1',location=(0,0,0),rotation=(0,0,0),*,T=-8.0):
    """ML-1 without LUT or hardstand. Deck +2.8, F-1 exits zero, base -4.82.
    Use same world transform as saturn(), tower() and the hardstand. Rig pivots
    are available as root['Clamp1'] ... root['Clamp4'] etc. Call set_launcher
    to pose/key. All upper work interior to the deck edge is bolted to Deck.
    """
    k=_Kit(prefix)
    root=k.empty('MobileLauncher1',location,rotation)
    B=k.box
    steel=k.mat('Weathered siding','575D62',.31,.56,noise=3.2,bump=.0022)
    deck=k.mat('Damp deck','646469',.43,.31,noise=9,bump=.0007)
    dark=k.mat('Steel web','383E44',.41,.52,noise=21,bump=.00034)
    rim=k.mat('Throat','645C56',.46,.44,noise=11,bump=.0009)
    paint=k.mat('Heat shield white','DFD9C5',.21,.40,noise=28,bump=.00036)
    iron=k.mat('Casting','626260',.54,.42,noise=38,bump=.00044)
    zinc=k.mat('Zinc','9C9B92',.74,.40,noise=63,bump=.00013)
    hub=k.mat('Turned steel','BDBDB3',.83,.24,noise=100,bump=.000065)
    black=k.mat('Flex',CARBON,.03,.57)
    cobalt=k.mat('Fitting','526A70',.35,.46)
    grey=k.mat('Footing','A89D8B',.02,.76,noise=11,bump=.002)
    glass=k.mat('Port','293841',.58,.12)
    # Packed ambientCG CC0 roughness data. A plain procedural finish is
    # retained if this fragment is built on a machine without the kit.
    try:
        wear=bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/acg_metal007/rough.jpg',check_existing=False)
        wear.name=prefix+'.acg_metal007.rough'
        wear.colorspace_settings.name='Non-Color'
        wear.pack()
    except RuntimeError:
        wear=None
    for m in (steel,dark,rim): _ml_finish(m,.65,vertical=True)
    for m,period in ((iron,1.370),(hub,.44),(zinc,1.175),(paint,1.82)):
        _ml_finish(m,2.2,wear=wear,repeat=period)
    _ml_finish(deck,.42,wet=True,wear=wear,repeat=3.74)

    W,L,D=PAD_DECK
    w,l,h=W*.5,L*.5,PAD_WELL*.5
    z=PAD_Z
    b=z-D
    y0,y1=PAD_Y-l,PAD_Y+l
    ground=PAD_BASE
    f=_Steel(k,root)
    M=f.member
    # Six braced bearings. The two end pairs have tall outboard attachment
    # yokes, catwalks, steps and ladder cages, silhouetted in L09.
    for x,y in ML_PEDESTALS:
        s=1 if x>0 else -1
        end=1 if y>20 else (-1 if y<0 else 0)
        B('Plinth',(x,y,ground+.27),(4.55,4.55,.54),grey,root,bevel=.068)
        for za,zb,r,m in ((ground+.54,b-.50,1.43,steel),(b-.8,b-.42,1.96,dark),
                            (b-.42,b,1.70,zinc),(ground+.55,ground+.83,1.88,dark)):
            M((x,y,za),(x,y,zb),r,m,sides=20)
        for t in (-1,1):
            # Buttressing kneebraces over base plates, with double flanges.
            ax=x-3.31*s if end else x
            ay=y+t*2.14 if end else y+t*3.6
            a=(ax,ay,ground+.66)
            c=(x,y,b-1.25)
            M(a,c,.19,steel,.67)
            d=(Vector(c)-Vector(a)).normalized()
            u=d.cross(Vector((0,0,1))).normalized().cross(d)
            for i in (-1,1):
                q=u*(.31*i)
                M(Vector(a)+q,Vector(c)+q,.47,steel,.055)
            M((ax,ay,ground),(ax,ay,ground+.51),1.92,grey,1.83)
            M((ax,ay,ground+.51),(ax,ay,ground+.74),1.44,dark,1.37)
        M((x,y,b-.73),(x,y,b-.50),3.78,steel,4.05)
        for r in range(14):
            a=tau*(r+.5)/14
            p=(x+.84*cos(a),y+.84*sin(a))
            M((*p,ground+.79),(*p,ground+.94),.117,iron,sides=6)
        for i in (-1,1):
            M((x+1.28*i,y-1.86,b-.84),(x+1.28*i,y+1.86,b-.84),.154,dark,.279)
            for t in range(5):
                X=x-1.8+.9*t
                Y=y+1.95*i
                M((X,Y,b-.55),(X,Y,b-.016),.051,zinc,sides=8)
            for r in (-.12,-.016):
                M((x-1.82,y+1.95*i,b+r),(x+1.82,y+1.95*i,b+r),.044,zinc,sides=8)
                M((x+1.82*i,y-1.95,b+r),(x+1.82*i,y+1.95,b+r),.044,zinc,sides=8)
        if not end: continue
        ax=x+.29*s
        ay=y+3.01*end
        j=k.empty('Yoke',(ax,ay,b-.5),(0,0,0 if end<0 else pi),root)
        B('Access landing',(.0,.28,.0),(2.35,1.87,.17),steel,j,bevel=.02)
        for u in (-1,1):
            _ml_plate(k,j,'Clevis',[(-.70,.065),(.04,.065),(.93,4.57),(.81,4.92),
                      (.51,5.05),(.15,4.98),(-.06,4.72)],u*.23,.14,steel,.031)
        B('Face plate',(.04,0,2.67),(.76,.41,4.12),dark,j,(0,.174,0),.04)
        k.cyl('Kingpin',(.51,0,4.59),.289,.83,zinc,j,(pi/2,0,0),bevel=.018)
        k.cyl('Lock',(.51,-.43,4.59),.157,.18,dark,j,(pi/2,0,0),n=8)
        M((x,y,b-.84),(ax,ay,b-.50),.39,steel,.38)
        M((x,y,ground+.72),(ax,ay,b-.50),.37,steel,.39)
        M((ax,ay,b-.65),(ax,ay-.45*end,b+1.41),.16,dark,.19)
        for u in (-1,1):
            M((ax+u*.98,ay-.57*end,b-.40),(ax+u*.98,ay-.57*end,b+.44),.051,zinc,sides=8)
            for v in (b+.44,b+.02):
                M((ax+u*.98,ay-.57*end,v),(ax+u*.98,ay+end,v),.046,zinc,sides=8)
                M((ax+u*.98,ay+end,v),(ax,ay+end,v),.046,zinc,sides=8)
        for u in (-1,1):
            M((ax+u*.39,ay-.68*end,ground),(ax+u*.39,ay-.68*end,b+.69),.058,dark)
        for u in range(22):
            a=ground+.26+u*.299
            M((ax-.38,ay-.68*end,a),(ax+.38,ay-.68*end,a),.048,zinc,sides=8)
    for x,y in ML_STIFFENERS:
        for za,zb,d,m in ((ground,ground+.38,2.36,grey),
                        (ground+.38,b-2.3,1.32,steel),(b-2.3,b-2.05,1.52,dark),
                        (b-2.05,b-.41,1.07,zinc),(b-.41,b,1.54,dark)):
            M((x,y,za),(x,y,zb),d,m,sides=16)
        for i in (-1,1):
            M((x,y,ground+.45),(x,y+2.3*i,b-.14),.24,steel)
            M((x,y+2.3*i,b-.205),(x,y+2.3*i,b),.59,dark,.61)
    f.flush('Pedestal')

    # A continuous two-storey shell in four wings. Inner profile is exactly
    # 13.70 square down to z=-4.82. No floor under the engine exits.
    skin=.173
    number=[(-.39,-.68),(.39,-.68),(.39,-.517),(.16,-.476),(.16,.68),
            (-.149,.68),(-.363,.54),(-.363,.368),(-.119,.424),
            (-.119,-.476),(-.39,-.517)]
    for s in (-1,1):
        left=h+.112
        right=w-skin
        yy=(h+.112+y1-skin)*.5 if s>0 else (-h-.112+y0+skin)*.5
        plen=(y1 if s>0 else -y0)-h-.112-skin
        B('Side wing',(s*(left+right)*.5,PAD_Y,(z+b-.14)*.5),
          (right-left,L-2*skin,D-.14),steel,root,bevel=.012)
        B('Cross wing',(0,yy,(z+b-.14)*.5),
          (2*left,plen,D-.14),steel,root,bevel=.012)
        B('Blast shield EW',(s*(h+.056),0,(b+z)*.5),(.112,2*h+.224,D),rim,root,bevel=.009)
        B('Blast shield NS',(0,s*(h+.056),(b+z)*.5),(2*h,.112,D),rim,root,bevel=.009)
        for i in range(10):
            u=(i-4.5)*1.37
            for a in (0,1):
                pt=(s*(h+.005),u) if a else (u,s*(h+.005))
                M((*pt,z-.17),(*pt,b+.05),.020,dark,.019)
                for v in (b+.17,z-.29,b+2.46,b+4.95):
                    x,y=pt
                    M((x,y,v),(x*(.998 if a else 1),y*(1 if a else .998),v),.066,zinc,sides=6)
        for v in (b+.04,b+2.42,b+4.96,z-.14):
            M((-h,h*s,v),(h,h*s,v),.026,dark,.038)
            M((h*s,-h,v),(h*s,h,v),.026,dark,.038)
        for a in (0,1):
            for j in range(42):
                v=-6.72+j*.320
                p=(s*h,v,ML_CURTAIN_Z)
                q=(s*h,v+.278,ML_CURTAIN_Z)
                if a: p,q=(v,s*h,ML_CURTAIN_Z),(v+.278,s*h,ML_CURTAIN_Z)
                M(p,q,.012,black,.034)
        M((s*(h+.075),-h-.14,z+.039),(s*(h+.075),h+.14,z+.039),.15,rim,.101)
        M((-h,s*(h+.075),z+.039),(h,s*(h+.075),z+.039),.15,rim,.101)
        # Under the plate, shallow flanges carry the ribs. Leave the central
        # chamber open, especially visible when looking up from the trench.
        for j in range(13):
            x=s*(h+.22+j*1.092)
            M((x,y0+.28,b-.056),(x,y1-.28,b-.056),.061,steel,.117)
            M((x,y0+.28,b-.122),(x,y1-.28,b-.122),.181,dark,.031)
        for j in range(6 if s<0 else 19):
            y=s*(h+.44+j*1.33)
            M((-h-.23,y,b-.056),(h+.23,y,b-.056),.061,steel,.117)
            M((-h-.23,y,b-.122),(h+.23,y,b-.122),.181,dark,.031)
        for v in (b+.087,z-.082):
            M((s*(w-.126),y0,v),(s*(w-.126),y1,v),.252,dark,.166)
            M((-w,y0 if s<0 else y1,v),(w,y0 if s<0 else y1,v),.212,dark,.166)
        # Unbroken walls behind vertical T-stiffeners. No exposed truss.
        for i in range(21):
            y=y0+.14+(L-.28)*i/20
            M((s*(w-.105),y,b+.13),(s*(w-.105),y,z-.13),.164,steel,.072)
            M((s*(w-.023),y,b+.13),(s*(w-.023),y,z-.13),.046,dark,.201)
        for i in range(18):
            x=-w+.14+(W-.28)*i/17
            y=(y0 if s<0 else y1)
            M((x,y-s*.105,b+.13),(x,y-s*.105,z-.13),.072,steel,.164)
            M((x,y-s*.023,b+.13),(x,y-s*.023,z-.13),.201,dark,.046)
        for v in (b+2.58,b+5.13):
            M((s*(w-skin),y0+.14,v),(s*(w-skin),y1-.14,v),.014,dark,.018)
            M((-w+.14,y-s*skin,v),(w-.14,y-s*skin,v),.014,dark,.018)
        # Marks read from the exterior. Side 1 is south, side 4 east.
        for d in (-1,1):
            p=(d*(w-1.33),y-s*(skin-.011))
            q=(s*(w-skin+.011),PAD_Y+d*(l-1.36))
            for xy,rot,body in ((p,(pi/2,0,pi if s>0 else 0),
                     'SIDE 3   NORTH' if s>0 else 'SIDE 1   SOUTH'),
                    (q,(pi/2,0,s*pi/2),'SIDE 4   EAST' if s>0 else 'SIDE 2   WEST')):
                obj=_ml_plate(k,root,'Platform ID',number,0,.004,paint,0.)
                obj.location=(*xy,b+2.14)
                obj.rotation_euler.z=rot[2]
                k.text('Side',body,(*xy,b+1.09),.238,paint,root,rot,width=2.01)
    f.flush('Shell')
    # Steel plate deck with flush access covers and drains.
    top=k.empty('Deck',(0,0,z),parent=root)
    f=_Steel(k,top)
    M=f.member
    for s in (-1,1):
        B('Deck wing',(s*(w+h+.112)*.5,PAD_Y,-.07),(w-h-.112,L,.14),deck,top,bevel=.009)
        far=y1 if s>0 else -y0
        B('Deck end',(0,s*(far+h+.112)*.5,-.07),(2*h+.224,far-h-.112,.14),deck,top,bevel=.009)
        for i in range(1,6):
            x=s*(h+.112+(w-h-.112)*i/6)
            M((x,y0,0),(x,y1,0),.016,dark,.008)
        for i in range(1,20):
            y=y0+i*L/20
            M((s*(h+.112 if abs(y)<h+.112 else .002),y,0),(s*w,y,0),.017,dark,.005)
        for y in (-11.5,-4.48,5.2,14.5,25.95,30.95):
            x=s*13.05
            M((x,y-.96,.011),(x,y+.96,.011),1.37,dark,.02)
            M((x,y-.91,.023),(x,y+.91,.023),1.28,zinc,.02)
            for i in range(8):
                for d in (-1,1):
                    a=(x+d*.58,y+i*.237-.821)
                    M((*a,.033),(*a,.051),.034,dark,sides=6)
            for i in range(15):
                a=y-.63+.09*i
                M((x-.31,a,.035),(x+.31,a,.035),.034,dark,.004)
    # Quench nozzles and feed collars are passive geometry.
    for x,y,v in ML_NOZZLES:
        d=Vector((x,y,0)).normalized()
        a=Vector((x,y,.198))
        q=a+d*.155-Vector((0,0,.092))
        M((q.x,q.y,0),(q.x,q.y,.114),.21,iron,sides=12)
        M((q.x,q.y,.013),(q.x,q.y,.052),.309,zinc,sides=12)
        M(q,a,.131,zinc,sides=12)
        M(a,a-d*.006,.094,black,sides=12)
    f.flush('Deck iron')

    # Utilities feed upward from outside the launcher and remain clear of
    # the centre working area, as on E-8. Leave the rail broken at access.
    f=_Steel(k,root)
    M=f.member
    for s in (-1,1):
        def handrail(a,c,steps):
            p,q=Vector(a),Vector(c)
            for t in range(steps+1):
                r=p.lerp(q,t/steps)
                M(r,r+Vector((0,0,1.01)),.046,zinc,sides=8)
            for v in (.49,1.0):
                wv=Vector((0,0,v))
                M(p+wv,q+wv,.044,zinc,sides=8)
        handrail((s*20.31,-14.31,z),(s*20.31,-4,z),7)
        handrail((s*20.31,4,z),(s*20.31,33.95,z),18)
        handrail((s*20.31,y0+.29,z),(s*12,y0+.29,z),5)
        handrail((s*20.31,y1-.25,z),(s*18.25,y1-.25,z),2)
        handrail((s*16.75,y1-.25,z),(s*.001,y1-.25,z),9)
        for j in range(4):
            r=(.174,.137,.129,.077)[j]
            x=s*(19.90-.495*j)
            a=23.-.52*j
            m=zinc if j%2 else paint
            k.tube('Feed main',[(x,-10,z-.10),(x,-10,z+.19),(x,-9.73,z+.46),
                    (x,a-.29,z+.46),(x-s*.29,a,z+.46),(s*13.3,a,z+.46),
                    (s*13.,a,z+.16),(s*13.,a,z-.22)],r,m,root,res=2)
            for yi in range(-9,23,3):
                M((x,yi,z+.46),(x,yi+.096,z+.46),r*2+.08,iron,sides=12)
            for v in range(-7,22,4):
                M((x,v,z),(x,v,z+.46-r+.018),.116,dark,.206)
            # outboard feeder and a cluster of joints along each long flank
            ux=s*(21.33+.42*j)
            k.tube('Outboard riser',[(ux,24.41,ground),(ux,24.41,z-.75-.45*j),
                   (ux,24.11,z-.45-.45*j),(ux,18,z-.45-.45*j),
                   (ux-.25*s,17.75,z-.45-.45*j),(s*20.2,17.75,z-.45-.45*j)],r,m,root,res=2)
            for h0 in range(5):
                v=ground+1.5+h0*2.1
                M((ux,24.41,v),(ux,24.41,v+.13),r*2+.083,steel,sides=12)
        for y in (20.,23.8):
            M((s*20.36,y,z-2.18),(s*23.,y,z-2.18),.149,steel,.162)
            M((s*20.36,y,z-4.04),(s*23.,y,z-2.18),.128,dark,.17)
        # Cable trough with discrete ties.
        for d in (-1,1):
            x=s*15.64+d*.33
            M((x,-9,z+.145),(x,30.5,z+.145),.051,steel,.231)
        for i in range(6):
            x=s*15.64+(i-2.5)*.099
            M((x,-9,z+.15),(x,30.5,z+.15),.08,black if i%3 else zinc,sides=8)
        for i in range(64):
            y=-9+.622*i
            M((s*15.29,y,z+.027),(s*15.99,y,z+.027),.09,dark,.054)
            if i%4==0: M((s*15.29,y,z+.20),(s*15.99,y,z+.20),.083,zinc,.021)
        # Engineering service gantry against the side of the base.
        x=s*22.24
        for t in (-1,1):
            for u in (-1,1):
                M((x+t*1.39,2.94*u,ground),(x+t*1.39,2.94*u,z+1.26),.137,steel)
            for j in range(5):
                a=ground+(z-ground)*j/5
                c=ground+(z-ground)*(j+1)/5
                M((x+t*1.39,-2.94,a),(x+t*1.39,2.94,c),.122,steel)
                M((x+t*1.39,-2.94,c),(x+t*1.39,2.94,a),.122,steel)
                M((x+t*1.39,-2.94,c),(x+t*1.39,2.94,c),.166,steel)
                for u in (-1,1): M((x-1.39,u*2.94,c),(x+1.39,u*2.94,c),.122,steel)
        for j in range(5):
            v=ground+(z-ground)*(j+1)/5
            M((x,-2.94,v-.063),(x,2.94,v-.063),2.82,steel,.126)
            M((x-s*1.32,-2.94,v-.071),(x-s*1.32,2.94,v-.071),.897,dark,.135)
        for u in (-1,1):
            M((x+1.39*u,-2.94,ground),(x+1.39*u,-2.94,ground+.28),.455,steel,.455)
            M((x+1.39*u,2.94,ground),(x+1.39*u,2.94,ground+.28),.455,steel,.455)
            handrail((x+s*1.38,u*2.94,z),(x-s*1.6,u*2.94,z),2)
        handrail((x+s*1.38,-2.94,z),(x+s*1.38,2.94,z),4)
        for t in (-1,1):
            M((x+t*.39,-3.07,ground),(x+t*.39,-3.07,z+1.12),.066,dark)
        for i in range(51):
            a=ground+.302*i
            M((x-.39,-3.07,a),(x+.39,-3.07,a),.041,zinc,sides=6)
        for i in range(2):
            x=s*(w-5.12-i*1.82)
            M((x,y0+.37,z),(x,y0+.37,z+1.12),.11,steel,sides=8)
            M((x,y0+.37,z+1.07),(x,y0+.37,z+1.21),.272,zinc,sides=12)
            B('Unit hood',(x,y0+.37,z+1.40),(.45,.64,.424),paint,root,bevel=.058)
            B('Unit lens',(x,y0+.699,z+1.40),(.32,.036,.32),glass,root,bevel=.012)
            k.tube('Instrument loop',[(x,y0+.054,z+1.37),(x,y0-.15,z+1.25),
                (x-.13,y0-.19,z+.53),(x-.06,y0-.18,z+.20),
                (x+.19,y0-.17,z+.13),(x+.35,y0+.27,z-.03)],.018,black,root)
        # Shielded camera and drop lead, as on the front face in L09.
        x=s*(w-3.74)
        M((x,y0+.23,z-.85),(x,y0-.54,z-.85),.28,dark,.22)
        M((x,y0-.34,z-.85),(x,y0-.34,z+.61),.18,zinc)
        M((x,y0-.34,z+.61),(x+s*.19,y0-.34,z+.61),.327,paint,sides=12)
        M((x-.43,y0-.34,z+.78),(x+.43,y0-.34,z+.78),.19,dark,.23)
        for u in (-1,1):
            M((x+.43*u,y0-.34,z+.78),(x+.61*u,y0-.34,z+.78),.21,iron,sides=12)
            M((x+.61*u,y0-.34,z+.78),(x+.64*u,y0-.34,z+.78),.187,glass,sides=12)
        k.tube('Drop lead',[(x,y0-.34,z-.82),(x-.12,y0-.34,z-1.65),
                (x-.10,y0-.34,z-1.84),(x+.09,y0-.34,z-1.94),
                (x+.32,y0-.33,z-1.81),(x+.40,y0-.32,z-1.31),
                (x+.41,y0+.20,z-.85)],.034,black,root)
    f.flush('Services')
    _ml_tiedowns(k,root,top,iron,zinc,hub,dark,black,paint,cobalt)
    _ml_tails(k,root,top,iron,zinc,hub,dark,black,paint,cobalt)
    return set_launcher(root,T)

def _ml_tiedowns(k,root,top,iron,zinc,hub,dark,black,paint,cobalt):
    B=k.box
    for i in range(4):
        n=str(i+1)
        par=k.empty('Anchor'+n,rot=(0,0,i*pi/2),parent=top)
        def plate(name,section,y,width,m,p=par,b=.015):
            return _ml_plate(k,p,name,section,y,width,m,b)
        def pin(name,x,y,z,r,w,m,p=par,n=32):
            return k.cyl(name,(x,y,z),r,w,m,p,(pi/2,0,0),n,bevel=min(.005,w*.17))
        # Cast steel with broad feet, solid shoulders and an anvil hung
        # over the rim of the opening. Separate seat for each tapered pin.
        B('Hold down foot',(8.2,0,.195),(*ML_FOOTPRINT,.19),iron,par,bevel=.023)
        B('Grout',(8.34,0,.054),(2.36,1.73,.108),dark,par,bevel=.014)
        profile=[(5.107,2.78),(5.107,2.844),(5.59,2.844),(6.15,2.395),
            (6.29,2.46),(6.76,2.46),(7.71,2.21),(8.56,1.55),(9.22,.278),
            (6.941,.278),(6.90,.56),(6.495,1.553),(5.575,2.377)]
        # Deep saddle for the turning hook, between two load-bearing webs.
        saddle=profile[:3]+[(6.147,1.725),(6.889,1.697),(7.479,2.008)]+profile[6:10]+[
                (6.786,.518),(6.089,1.341),(5.509,2.309)]
        plate('Anvil',saddle,0,.673,iron,b=.028)
        B('Die table',(5.303,0,2.806),(.437,.71,.075),dark,par,bevel=.009)
        die_profile=[(.106,2.8435),(.115,2.851),(.114,2.890),(.094,2.903),
                     (.094,2.995),(.082,3.010),(.035,3.010),(.034,2.999),(.034,2.842)]
        B('Pressure box',(8.034,0,.973),(1.43,1.206,1.37),iron,par,bevel=.067)
        f=_Steel(k,par)
        M=f.member
        for s in (-1,1):
            x,y,_=ML_SHOE
            vv=[(x+r*cos(tau*j/48),s*y+r*sin(tau*j/48),z) for r,z in die_profile for j in range(48)]
            ff=[(i*48+j,i*48+(j+1)%48,(i+1)*48+(j+1)%48,(i+1)*48+j)
                for i in range(len(die_profile)-1) for j in range(48)]
            k.mesh('Draw die',vv,ff,hub,par)
            plate('Casting cheek',profile,s*.351,.09,iron,b=.021)
            # A shallow reveal, thick radiused ribs and relieved pockets.
            plate('Inset',[(5.50,2.644),(6.34,1.855),(6.74,1.87),
                    (6.96,1.34),(7.235,1.466),(7.22,1.979),
                    (6.89,2.183),(6.12,2.196),(5.59,2.725)],s*.395,.015,dark,b=.004)
            plate('Load path',[(5.147,2.752),(5.47,2.74),(6.961,.937),
                   (7.69,.262),(6.91,.262),(6.85,.564),(6.455,1.502),
                   (5.507,2.32)],s*.403,.075,zinc,b=.018)
            plate('Reinforcement',[(6.971,.315),(7.415,1.841),(7.844,1.59),
                   (8.76,.315)],s*.59,.12,iron,b=.031)
            B('Access flange',(8.037,s*.64,1.059),(.797,.05,.871),zinc,par,bevel=.017)
            B('Seal',(8.037,s*.674,1.059),(.68,.019,.769),black,par,bevel=.005)
            B('Hatch',(8.037,s*.692,1.059),(.639,.042,.724),iron,par,bevel=.013)
            B('Tag',(8.03,s*.716,1.226),(.36,.013,.122),cobalt,par,bevel=.004)
            for x in (7.874,8.186):
                M((x,.716*s,1.226),(x,.728*s,1.226),.027,hub,sides=8)
            M((8.199,s*.714,1.04),(8.33,s*.714,1.04),.034,dark,.056)
            for v in (.826,1.282):
                M((7.703,.694*s,v-.073),(7.703,.694*s,v+.073),.056,hub,sides=8)
                M((7.667,.694*s,v),(7.798,.694*s,v),.034,zinc,.051)
            for j in range(3):
                z=1.218+j*.022
                M((7.909,s*.723,z),(8.098,s*.723,z),.006,zinc,.006)
            for j in range(4):
                x=7.726+j*.207
                for v in (.66,1.445):
                    M((x,s*.664,v),(x,s*.692,v),.039,hub,sides=6)
            for x in (7.08,7.45,7.83,8.2,8.59,8.96,9.31):
                M((x,s*.795,.285),(x,s*.795,.313),.158,dark,sides=12)
                M((x,s*.795,.313),(x,s*.795,.399),.114,zinc,sides=6)
                M((x,s*.795,.399),(x,s*.795,.447),.075,hub,sides=10)
            for j in range(8):
                x=5.55+.178*j
                z=2.52-.193*j
                M((x,.423*s,z),(x,.441*s,z),.069,dark,sides=12)
                M((x,.433*s,z),(x,.459*s,z),.047,hub,sides=6)
            # Paired pneumatic lines with flats on each fitting.
            for d in (0,.077):
                k.tube('Pressure pipe',[(8.336+d,.625*s,1.56),(8.336+d,.625*s,1.781+d),
                    (8.158+d,.625*s,1.94+d),(7.741,.586*s,1.94+d),
                    (7.503,.531*s,1.801+d),(7.32,.462*s,1.801+d)],.023,zinc,par,res=2)
                M((8.336+d,s*.625,1.51),(8.336+d,s*.625,1.665),.088,hub,sides=6)
                M((7.275,s*.462,1.801+d),(7.393,s*.462,1.801+d),.073,hub,sides=6)
            B('Valve',(7.196,.451*s,1.83),(.237,.22,.248),cobalt,par,bevel=.019)
            for x in (7.134,7.258):
                M((x,.56*s,1.85),(x,.606*s,1.85),.044,hub,sides=6)
            M((7.196,.556*s,1.78),(7.196,.614*s,1.78),.054,black,sides=8)
        # Jaw follows an arc up and out. Toe rests on the upper face of
        # the shoulder bolted to saturn(), at Z=6.193 in world coordinates.
        axis=k.empty('Clamp'+n,(6.565,0,2.05),parent=par)
        root['Clamp'+n]=axis
        jaw=k.empty('Claw datum',(-6.565,0,-2.05),parent=axis)
        plate('Claw',[(5.136,3.413),(5.316,3.413),(5.386,3.477),
            (5.57,3.264),(6.258,1.932),(6.556,1.754),(6.83,1.983),
            (6.784,2.30),(5.871,3.667),(5.705,3.738),(5.203,3.738),
            (5.136,3.656)],0,.396,iron,jaw,.021)
        B('Toe',(5.219,0,3.416),(.168,.382,.046),hub,jaw,bevel=.005)
        pin('Trunnion',6.565,0,2.05,.235,.843,iron,jaw)
        jf=_Steel(k,jaw)
        for s in (-1,1):
            plate('Jaw face',[(5.162,3.48),(5.414,3.48),(5.618,3.217),
                   (6.361,2.135),(6.584,2.29),(5.81,3.592),(5.624,3.695),
                   (5.217,3.695),(5.162,3.615)],s*.224,.066,zinc,jaw)
            plate('Jaw fillet',[(5.525,3.476),(6.35,2.264),(6.40,2.304),
                   (5.751,3.537),(5.572,3.57)],s*.259,.016,dark,jaw,.005)
            pin('Toe knuckle',5.256,s*.261,3.578,.083,.047,iron,jaw)
            pin('Toe pin',5.256,s*.291,3.578,.057,.025,hub,jaw)
            pin('Hex',5.256,s*.306,3.578,.025,.008,black,jaw,6)
            for x,z in ((5.416,3.606),(5.519,3.617),(5.711,3.62)):
                jf.member((x,.247*s,z),(x,.28*s,z),.046,hub,sides=6)
            for j in range(8):
                x=5.829+.072*j
                z=3.45-.123*j
                jf.member((x,.242*s,z),(x,.266*s,z),.049,iron,sides=10)
                jf.member((x,.252*s,z),(x,.279*s,z),.034,hub,sides=6)
            pin('Bearing',6.565,s*.412,2.05,.347,.095,dark)
            pin('Race',6.565,s*.462,2.05,.224,.046,hub)
            pin('Hub',6.565,s*.494,2.05,.155,.053,iron,jaw)
            pin('Key',6.565,s*.53,2.05,.091,.043,hub,jaw,8)
            B('Slot',(6.565,s*.554,2.05),(.121,.01,.025),dark,jaw,(0,.77,0),.002)
            for j in range(14):
                a=tau*(j+.5)/14
                x,z=6.565+.291*cos(a),2.05+.291*sin(a)
                M((x,s*.451,z),(x,s*.472,z),.079,iron,sides=10)
                M((x,s*.47,z),(x,s*.502,z),.053,zinc,sides=6)
        jf.flush('Jaw bolts')
        # Curved enameled shields on their own axles. Leave number 1 open.
        ax,az=7.22,2.43
        hinge=k.empty('Cover'+n,(ax,0,az),parent=par)
        root['Cover'+n]=hinge
        hood=k.empty('Cover datum',(-ax,0,-az),parent=hinge)
        def arc(r):
            return [(ax+r*sin(radians(36+2*j)),az+r*cos(radians(36+2*j))) for j in range(40)]
        p=arc(1.69)
        plate('Heat hood',p+arc(1.651)[::-1],0,1.327,paint,hood,.006)
        for x,z in (p[0],p[-1]): pin('Rolled edge',x,0,z,.034,1.36,hub,hood)
        hf=_Steel(k,hood)
        for s in (-1,1):
            plate('Hinge seat',[(6.892,2.048),(7.044,2.57),(7.296,2.606),
                    (7.684,1.96)],.453*s,.258,iron,b=.031)
            plate('Shield cheek',arc(1.674)+[(ax+.126,az-.164),(ax-.112,az-.113),
                  (ax-.176,az+.044),(ax-.11,az+.204)],s*.647,.043,paint,hood,.01)
            k.tube('Hood lap',[(x,s*.675,z) for x,z in arc(1.605)],.012,zinc,hood)
            pin('Shield boss',ax,s*.644,az,.141,.172,iron,hood)
            pin('Shield hinge',ax,s*.70,az,.079,.135,hub,hood,8)
            for x,z in arc(1.562)[2::4]:
                hf.member((x,s*.663,z),(x,s*.674,z),.035,zinc,sides=8)
            for x,z in arc(1.683)[2::4]:
                loc=Vector((x,s*.555,z))
                hf.member(loc,loc+(loc-Vector((ax,loc.y,az)))*.010,.033,zinc,sides=8)
        hf.flush('Cover rivets')
        f.flush('Foot fasteners')

def _ml_tails(k,root,top,iron,zinc,hub,dark,black,paint,cobalt):
    B=k.box
    for i,deg in enumerate(ML_TSM_DEG):
        n=str(i+1)
        a=radians(deg)
        t=radians((25,155,205)[i])
        r,z=ML_TSM_RZ
        # Splay the masts to clear the hold-down casting on either side.
        ax,az=2.27,z-PAD_Z-.25
        pos=(r*cos(a)+ax*cos(t),r*sin(a)+ax*sin(t),0)
        par=k.empty('Mast'+ML_TSM_NAMES[i],pos,(0,0,t),top)
        f=_Steel(k,par)
        M=f.member
        B('Base',(.43,0,.119),(1.51,1.27,.238),dark,par,bevel=.024)
        B('Mast footing',(.36,0,.93),(1.251,1.143,1.54),paint,par,(0,-.092,0),.064)
        for s in (-1,1):
            B('Inset',(.365,.569*s,.908),(.719,.062,.811),iron,par,bevel=.017)
            B('Cabinet',(.365,.61*s,.908),(.623,.026,.719),paint,par,bevel=.021)
            for u in (-1,1):
                M((.36+.409*u,s*.602,.182),(.36+.409*u,s*.602,.324),.104,zinc,sides=6)
                for v in (.649,1.163):
                    M((.365+.249*u,s*.614,v),(.365+.249*u,s*.637,v),.038,hub,sides=6)
            def post(j,u):
                return (.296-.074*j+u*(.665-.022*j),s*(.586-.017*j),1.54+.774*j)
            for u in (-1,1):
                M(post(0,u),post(4,u),.105,iron)
            for j in range(4):
                u=1 if j%2==0 else -1
                M(post(j,-1),post(j,1),.083,iron)
                M(post(j,u),post(j+1,-u),.065,zinc)
                if j<2: M(post(j,-u),post(j+1,u),.065,iron)
                if s>0: M(post(j,1),(post(j,1)[0],-post(j,1)[1],post(j,1)[2]),.071,dark)
                for u in (-1,1):
                    x,y,z0=post(j,u)
                    M((x,y,z0),(x,y+.06*s,z0),.181,iron,sides=10)
                    M((x,y+.06*s,z0),(x,y+.087*s,z0),.073,hub,sides=6)
            M(post(4,-1),post(4,1),.121,iron)
            M((.075,s*.563,4.55),(.075,s*.563,5.529),.106,dark)
            M((.012,s*.548,1.51),(.044,s*.548,3.268),.16,dark)
            for j in range(4):
                h=1.59+j*.397
                M((.012,s*.548,h),(.012,s*.548,h+.049),.195,zinc,sides=8)
            k.cyl('TSM pivot',(0,s*.546,az),.191,.206,iron,par,(pi/2,0,0),bevel=.014)
            k.cyl('TSM cap',(0,s*.654,az),.131,.076,hub,par,(pi/2,0,0),n=8,bevel=.009)
        for d in range(3):
            y=(d-1)*.213
            k.tube('Umbilical',[(.467,y,1.64),(.349,y,2.4),(.331,y,2.826),
                                (.178,y,3.046),(0,y,3.122)],.085,black,par,res=2)
            for j in range(6):
                z0=1.718+.155*j
                x0=.467-.118*min(1.,(z0-1.64)/.76)
                M((x0,y,z0),(x0-.003,y,z0+.029),.192,zinc if j in (0,5) else dark,sides=12)
        f.flush('Mast iron')
        # Pull the carrier along its guide before pitching the boom upright.
        tail=k.empty('Tail'+n,(0,0,az),parent=par)
        root['Tail'+n]=tail
        k.cyl('TSM axle',(0,0,0),.191,1.041,iron,tail,(pi/2,0,0),bevel=.013)
        tf=_Steel(k,tail)
        for s in (-1,1):
            # Split cheeks keep the central feed lines clear on retraction.
            B('Counterweight',(.405,s*.378,-.102),(.593,.118,.43),dark,tail,(0,.251,0),.031)
            k.rod('Stem',(0,s*.286,0),(-1.937,s*.309,.22),.115,zinc,tail,n=16)
            k.rod('Yoke',(-1.77,s*.309,.2),(-1.91,s*.309,.22),.151,iron,tail)
            for j in range(3):
                y=s*(.041+j*.045)
                tf.member((0,y,0),(-1.712,y,.19),.041,cobalt if j==2 else black,sides=8)
            for j in range(3):
                dist=.58+j*.467
                tf.member((-dist,s*.3,dist*.113),(-dist-.073,s*.3,dist*.113+.008),.257,iron,sides=12)
        tf.flush('Tail lines')
        B('Flange',(-1.76,0,.188),(.27,.809,.429),dark,tail,(0,.11,0),.019)
        carrier=k.empty('Carrier'+n,parent=tail)
        root['Carrier'+n]=carrier
        face=k.empty('Plug',(-ax,0,.25),(0,0,a-t),carrier)
        B('End plate',(.128,0,0),(.201,.834,.908),iron,face,bevel=.035)
        B('Collar',(.034,0,0),(.069,.816,.85),hub,face,bevel=.026)
        for d in (-1,1):
            k.cyl('Coupling',(.025,.205*d,0),.163,.071,dark,face,(0,pi/2,0),bevel=.01)
            k.cyl('Connector',(.007,.205*d,0),.116,.04,zinc,face,(0,pi/2,0),bevel=.01)
            for j in range(2):
                k.rod('Slides',(-1.598,d*.223,.10+j*.231),(-2.124,d*.223,.14+j*.231),
                      .059,hub,carrier)
        # White side plates and a separate visor which comes down after
        # the carrier is behind the aperture. Open inboard until then.
        cz=5.24
        def arc(r,a0,a1):
            return [(r*sin(radians(a0+j*(a1-a0)/28)),r*cos(radians(a0+j*(a1-a0)/28))) for j in range(29)]
        cover=k.empty('Mast hood',(0,0,cz),parent=par)
        for s in (-1,1):
            _ml_plate(k,cover,'Hood wall',arc(.808,-90,90)+[(.79,-.675),(-.59,-.675),(-.808,-.231)],
                      s*.603,.063,paint,.012)
            k.cyl('Hood bearing',(0,s*.636,0),.126,.092,iron,cover,(pi/2,0,0),bevel=.012)
            k.cyl('Hood cap',(0,s*.689,0),.066,.065,zinc,cover,(pi/2,0,0),n=8,bevel=.009)
        _ml_plate(k,cover,'Hood crown',arc(.832,-41,112)+arc(.799,-41,112)[::-1],
                  0,1.26,paint,.006)
        visor=k.empty('Visor'+n,parent=cover)
        root['Visor'+n]=visor
        _ml_plate(k,visor,'TSM visor',arc(.908,-45,30)+arc(.864,-45,30)[::-1],
                  0,1.367,paint,.006)
        for s in (-1,1):
            _ml_plate(k,visor,'Visor cheek',arc(.89,-45,30)+[(.01,-.03),(-.076,-.019)],
                      s*.656,.035,paint,.009)

# Mobile Launcher 1. Tower datum, F-1 rims at rest. See LAUNCH 1.4 and
# TIS Fig. 8. Intermediate decks, swing geometry, individual arm durations,
# routing, cabin proportions and lanyard path are reconstructions.
PAD_TOWER = (0.,24.4,115.824)                 # centre X,Y and steel height
LUT_DECK, LUT_STEEL, LUT_CRANE, LUT_MAST = 2.8,118.624,124.1,136.25
LUT_FEET = (17.50,9.10)
LUT_LEVELS = (0,30,60) + tuple(range(80,381,20))
PAD_ARMS = (24.,41.1,46.,53.,66.,73.,84.,96.,100.336)
LUT_REACH = (5.168,5.168,5.06,5.27,5.27,3.50,3.50,2.13,1.49)
PAD_RELEASE = (6.4,7.4,7.7,8.4,9.)
LUT_START = (-30.,-16.2,-43200.) + (.45,)*5 + (-300.,)
LUT_DURATION = (9.9,7.,8.) + PAD_RELEASE + (10.,)
LUT_SHEAVE = (0.,16.9,118.49)
LUT_YELLOW = 'E8AB40'
LUT_LENS = (0.,17.12,113.60)  # clear of steel on the 360-ft lip
LUT_WHITE_ROOM = (3.32,3.95,2.83)

def _lut_finish(mat,scale,depth):
    """Irregular loss of gloss and chalking along salt-exposed members."""
    nt=mat.node_tree
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    coords=next(q for q in nt.nodes if q.type=='TEX_COORD')
    speck=next(q for q in nt.nodes if q.type=='TEX_NOISE')
    def new(kind,x,y):
        o=nt.nodes.new(kind)
        o.location=(x,y)
        return o
    vec=new('ShaderNodeVectorMath',-1160,540)
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(scale,scale,.46*scale)
    link(coords.outputs['Object'],vec.inputs[0])
    streaks=new('ShaderNodeTexNoise',-942,540)
    streaks.inputs['Scale'].default_value=1.
    streaks.inputs['Detail'].default_value=6.
    streaks.inputs['Roughness'].default_value=.706
    link(vec.outputs[0],streaks.inputs[0])
    combine=new('ShaderNodeMath',-709,471)
    combine.operation='MULTIPLY'
    link(streaks.outputs[0],combine.inputs[0])
    link(speck.outputs[0],combine.inputs[1])
    tint=new('ShaderNodeValToRGB',-498,520)
    for e,(position,strength) in zip(tint.color_ramp.elements,((.135,1.-depth),(.382,1.+.3*depth))):
        e.position=position
        e.color=tuple(c*strength for c in mat.diffuse_color[:3])+(1.,)
    link(combine.outputs[0],tint.inputs[0])
    link(tint.outputs[0],p.inputs['Base Color'])

def set_tower(root,T,frame=None):
    """Sample tower() by range seconds T in the last 100 s or through ascent.
    With frame=, insert ordinary transform keys. Sample once each output frame.
    Arm1..9 are hinge objects. Carrier1..8 origins track the contact faces.
    Only 1, 2 and 4–8 move during this film. Quench each parked arm from
    T >= max(0,start+duration).
    """
    def smooth(f):
        u=max(0.,min(1.,f))
        return u*u*(3.-2.*u)
    def get(n):
        return bpy.data.objects[root['lut_'+n]]
    def put(obj,attr,val):
        setattr(obj,attr,val)
        if frame is not None: obj.keyframe_insert(attr,frame=frame)
    for i,(start,dur) in enumerate(zip(LUT_START[:8],LUT_DURATION[:8]),1):
        arm=get('Arm'+str(i))
        # Throw the carrier back before turning the heavy arm.
        t=T-start
        u=smooth((t-.08)/(dur-.08))
        # Spend more of the stroke early so the lower rail of arm 6
        # clears the conical interstage. Arrive softly at the same time.
        u+=.36*u*(1.-u)
        a=arm['connected']*(1-u)+arm['parked']*u
        put(arm,'rotation_euler',(0,0,a))
        c=get('Carrier'+str(i))
        if i!=3:
            v=smooth(t/.135)
            put(c,'location',(arm['withdrawX']*v,-arm['length']+arm['withdrawY']*v,0))
            put(get('Loops'+str(i)).data.shape_keys.key_blocks[1],'value',v)
    dt=T+8.9
    spread=smooth(dt/.17)
    travel=smooth(dt/1.7)
    head=Vector((0,16.11*travel,111.22+spread*.29+4.33*travel+1.29*sin(pi*travel)))
    for sign,side in ((-1,'W'),(1,'E')):
        o=get('Cap'+side)
        put(o,'location',head+Vector((sign*.44*spread,0,-.65+.16*spread)))
        put(o,'rotation_euler',(-.52*spread,sign*1.29*spread,sign*.68*travel))
        a=o.location + o.rotation_euler.to_matrix() @ Vector((sign*.15,0,.03))
        cable=get('Tether'+side)
        d=head-a
        put(cable,'location',(a+head)/2)
        put(cable,'scale',(1,1,d.length))
        put(cable,'rotation_quaternion',d.to_track_quat('Z','Y'))
    length=Vector(LUT_SHEAVE)-head
    cable=get('Retrieve')
    put(cable,'location',head+length*.5)
    put(cable,'scale',(1,1,length.length))
    put(cable,'rotation_quaternion',length.to_track_quat('Z','Y'))
    return root

def tower(prefix='LUT',location=(0,0,0),rotation=(0,0,0),*,T=-8.0):
    """Launch umbilical tower on deck, 18 platforms plus the nine arms.
    Use directly at F-1 datum or as part of pad39a(). Same XY as saturn().
    Default T=-8 means 4..8 connected, 1..3 and 9 back, cap in retrieval.
    1..8 turn to the west, white room parked along the east face.
    LUT_LENS is a clear mount on the south lip near 360 ft.
    """
    k=_Kit(prefix)
    root=k.empty('LUT',location,rotation)
    red=k.mat('Lead oxide',OXIDE,.24,.48,noise=12,bump=.0009)
    dark=k.mat('Mill primer','762F24',.23,.51,noise=24,bump=.00056)
    wall=k.mat('Iron','4D5154',.42,.56,noise=28,bump=.00077)
    cage=k.mat('Elevator','495959',.39,.44,noise=22,bump=.00054)
    zinc=k.mat('Galvanized','A9A8A2',.71,.41,noise=36,bump=.00019)
    silver=k.mat('Stainless',DURAL,.83,.31,noise=28,bump=.00024)
    rubber=k.mat('Neoprene','282828',.04,.56,noise=16,bump=.00023)
    white=k.mat('Lagging',PORCELAIN,.14,.49,noise=23,bump=.00047)
    yellow=k.mat('Crane paint',LUT_YELLOW,.20,.38,noise=11,bump=.00057)
    black=k.mat('Lettering',CARBON,.18,.47)
    glass=k.mat('Glazing','344752',.52,.12)
    for m,scale,depth in ((red,.97,.49),(dark,1.27,.43),(wall,.65,.42),
                          (cage,.54,.54),(white,2.61,.25),(yellow,.83,.33),(zinc,1.07,.49)):
        _lut_finish(m,scale,depth)
    B=k.box
    def mobile(obj,key):
        root['lut_'+key]=obj.name
        return obj
    # Lower four bays flare. Recessed stair landings and twin elevator
    # shafts behind the chevrons. Local origin at tower centre on deck.
    mast=k.empty('Columns',(0,PAD_TOWER[1],LUT_DECK),parent=root)
    steel=_Steel(k,mast)
    M=steel.member
    levels=[i*.3048 for i in LUT_LEVELS]
    def spans(h):
        f=max(0.,1-h/30.48)
        return tuple(6.10+(u-6.10)*f for u in LUT_FEET)
    for s in (-1,1):
        for t in (-1,1):
            x,y=LUT_FEET[0]*s,LUT_FEET[1]*t
            M((x-.67,y,.135),(x+.67,y,.135),1.34,wall,.27)
            for i in (-1,1):
                for j in (-1,1):
                    a=x+i*.5
                    b=y+j*.5
                    M((a,b,.26),(a,b,.43),.109,zinc,sides=6)
        # Hoistway pair to level 340, then headgear.
        x=s*1.23
        M((x,1.62,.05),(x,1.62,103.65),2.37,cage,3.68)
        for y in (-.24,3.47):
            for t in (-1,1):
                M((x+t*1.11,y,0),(x+t*1.11,y,104.47),.14,dark,.18)
        for h in levels[:-3]:
            M((x-.79,-.27,h+1.22),(x+.79,-.27,h+1.22),.074,wall,2.44)
            M((x,-.32,h),(x,-.32,h+2.44),.024,rubber)
            M((x-.87,-.31,h+2.47),(x+.87,-.31,h+2.47),.103,zinc,.09)
        B('Winding motor',(x,1.69,104.8),(2.24,3.2,2.52),wall,mast,bevel=.062)
    for i,(lo,h) in enumerate(zip(levels,levels[1:])):
        a,b=spans(lo)
        c,d=spans(h)
        paint=wall if i==0 else red
        # Deep edge girders. Keep a 2.98 x 4.48 opening for stair flights.
        for x0,x1,y,w in ((-c,-5.54,0,2*d),(-2.56,c,0,2*d),
                           (-5.54,-2.56,-d/2-1.12,d-2.24),
                           (-5.54,-2.56,d/2+1.12,d-2.24)):
            M((x0,y,h-.099),(x1,y,h-.099),w,wall,.18)
        for s in (-1,1):
            for t in (-1,1):
                p=(s*a,t*b,lo)
                M(p,(s*c,t*d,h),.56 if i>2 else .66,paint,.594)
                for r in ((0,t*d,h-.35),(s*c,0,h-.35)):
                    M(p,r,.246,paint,.284)
                    M((s*c,t*d,h-.36),r,.291,paint,.61)
                    M((s*c,t*d,h-.64),(r[0],r[1],h-.64),.457,paint,.083)
                    M((s*c,t*d,h-.08),(r[0],r[1],h-.08),.46,paint,.074)
                M((s*c,t*d,h-.77),(s*c,t*d,h+.22),.71,paint,.73)
                for v in (-.26,.26):
                    for z in (-.62,-.42,-.22,-.02):
                        M((s*(c+.36),t*d+v,h+z),(s*(c+.395),t*d+v,h+z),.063,dark,sides=6)
            M((s*a,0,lo),(s*c,0,h),.195,paint)
            M((0,s*b,lo),(0,s*d,h),.19,paint)
            for j in range(9):
                u=j*.25-1
                M((u*c,s*d,h),(u*c,s*d,h+1.074),.041,red)
                M((s*c,u*d,h),(s*c,u*d,h+1.074),.041,red)
            for z in (.57,1.071):
                M((-c,s*d,h+z),(c,s*d,h+z),.039,red)
                M((s*c,-d,h+z),(s*c,d,h+z),.039,red)
            # Return flights on the west. Gap between flights picks up sunlight.
            x=-4.05+s*.692
            z1=(lo+h)*.5 if s<0 else lo
            z2=h if s<0 else (lo+h)*.5
            for delta in (-.569,.569):
                j=x+delta
                M((j,-s*2.22,z1),(j,s*2.22,z2),.12,dark,.19)
                M((j,-s*2.22,z1+.98),(j,s*2.22,z2+.98),.049,zinc)
            count=21 if i<2 else 16
            for j in range(count):
                z=z1+(z2-z1)*(j+1)/count
                y=s*(-2.22+4.44*(j+.5)/count)
                M((x-.571,y,z),(x+.571,y,z),4.59/count,zinc,.054)
                if not j%4:
                    M((x+s*.57,y,z),(x+s*.57,y,z+1.),.042,red)
        M((-5.48,2.79,(lo+h)*.5),(-2.61,2.79,(lo+h)*.5),1.23,wall,.126)
        # Cabinet islands catch different light in each opening.
        if i not in (0,5,9,13,15,17):
            x=4.2
            y=2.9 if i%2 else 1.47
            M((x-1.03,y,lo+1.24),(x+1.03,y,lo+1.24),2.33,cage,2.48)
            for j in range(11):
                M((x+1.07,y-.95,lo+.46+j*.073),(x+1.07,y+.95,lo+.46+j*.073),.059,zinc,.039)
        if i in (3,5,7,8,10,12,14,16):
            # Outboard instruments and camera platforms. Shroud aimed south.
            for s in (-1,1):
                if s>0 and i==14:continue
                x=s*6.06
                M((x,-5.73,h-.095),(x+s*1.96,-5.73,h-.095),1.64,red,.182)
                for t in (-1,1):
                    y=-5.73+t*.792
                    M((x,y,h-1.22),(x+s*1.84,y,h-.13),.126,red)
                    M((x+s*1.87,y,h),(x+s*1.87,y,h+1.01),.048,red)
                    for r in (.54,1.01):
                        M((x,y,h+r),(x+s*1.87,y,h+r),.044,red)
                        M((x+s*1.87,-6.52,h+r),(x+s*1.87,-4.94,h+r),.044,red)
                x+=s*1.42
                M((x,-5.87,h),(x,-5.87,h+1.15),.149,wall,sides=8)
                M((x,-5.68,h+1.32),(x-s*.22,-6.35,h+1.23),.361,white,.35)
                M((x-s*.2,-6.30,h+1.24),(x-s*.256,-6.49,h+1.21),.21,black,sides=12)
    # Large clustered risers, thinner electrical conduits and an outside
    # ladder. Sleeves at each landing in the dark behind the orange steel.
    for s in (-1,1):
        for j in range(11):
            x=s*(.36+.435*j)
            y=-4.96 if j%2 else -4.31
            w=(.32,.173,.19,.436,.138)[j%5]
            m=(zinc,wall,rubber,white if s>0 else zinc,dark)[j%5]
            z1=levels[12+(3*j+(s+1))%6]
            M((x,y,0),(x,y,z1),w,m,sides=12)
            for h in levels[1:]:
                if h>z1:break
                M((x,y,h-.89),(x,y,h-.741),w+.113,dark,sides=10)
                M((x,y,h-.93),(x,y,h-.89),w+.079,zinc,sides=10)
        for h in levels[1:-1]:
            M((s*5.58,-4.75,h-.81),(0,-4.75,h-.81),1.24,dark,.084)
        for j in range(10):
            x=s*(1.32+j*.33)
            M((x,4.63,0),(x,4.63,104.52),.178 if j%2 else .26,wall if j%3 else zinc,sides=8)
    for t in (-1,1):
        M((6.36,3.+t*.38,30.48),(6.36,3.+t*.38,116.81),.064,red)
    for j in range(261):
        h=30.52+.33*j
        M((6.34,2.62,h),(6.34,3.38,h),.039,zinc,sides=6)
        if j%3==0:
            for t in (-1,1): M((6.18,3.+t*.38,h),(6.99,3.+t*.38,h),.034,red)
            M((6.99,2.62,h),(6.99,3.38,h),.036,red)
    # Pipe gallery, outer ladder and trays follow different faces. Broken
    # runs of pale jacket catch side light outside the dark hoistways.
    for j in range(10):
        y=-3.74+j*.363
        x=5.52 if j%2 else 5.13
        dia=(.337,.23,.151,.298,.125)[j%5]
        m=(wall,zinc,rubber,cage,dark)[j%5]
        end=levels[10+(2*j+j//5)%7]
        M((x,y,.06),(x,y,end),dia,m,sides=10)
        for h in levels[1:]:
            if h>=end: break
            z=h+.59
            M((x,y,z),(x,y,z+.147),dia+.085,zinc if j!=1 else dark,sides=8)
            M((x,y,z+.137),(x,y,z+.21),dia+.108,wall,sides=8)
    for j in range(4):
        # Painted water risers and projecting rectangular expansion loops.
        x=6.50+.151*(j%2)
        y=-4.62+j*.317
        dia=(.196,.124,.164,.263)[j]
        m=(white,zinc,wall,zinc)[j]
        low=31.1
        M((x,-.46,low),(x,y,low),dia,m,sides=10)
        for k1 in range(4):
            high=low+15.7+2.*j
            if k1==3:high=103.7-.62*j
            M((x,y,low),(x,y,high),dia,m,sides=10)
            if k1<3:
                for a in (high,high+1.26):
                    M((x,y,a),(x+.72,y,a),dia,m,sides=10)
                M((x+.72,y,high),(x+.72,y,high+1.26),dia,m,sides=10)
            else:
                M((x,y,high),(3.82,y,high),dia,m,sides=10)
            low=high+1.26
    for i,h in enumerate(levels[1:]):
        w,d=spans(h)
        # Utility racks hung from the platforms. Staggered switch cabinets.
        for j in range(5):
            x=3.14+j*.381
            M((x,-d+.5,h-.293),(x,d-.5,h-.293),.145,dark,.48)
        for side in (-1,1):
            M((side*5.41,1.3,h-.628),(side*5.41,-4.36,h-.628),.65,wall,.094)
            for j in range(4):
                x=side*(5.15+.16*j)
                M((x,1.3,h-.537),(x,-4.36,h-.537),.117,rubber if j%2 else zinc,sides=8)
        if 0<i<17:
            M((2.36,-2.4,h),(2.36,-2.4,h+1.41),.988,wall,.66)
            M((2.86,-2.691,h+.772),(2.86,-2.11,h+.772),.061,cage,1.181)
            if i%3:
                M((-1.92,-3.67,h+.66),(.174,-3.67,h+.66),.803,cage,1.32)
        if 3<=i<=15:
            M((6.02,-4.93,h-.438),(6.74,-4.93,h-.438),.148,red,.184)
            M((6.74,-4.93,h-.438),(6.74,-3.17,h-.438),.118,red,.147)
            M((6.74,-3.17,h-.438),(6.02,-3.17,h-.438),.148,red,.184)
            for j in range(3):
                y=.748+.351*j
                M((6.58,y,h-6.13),(6.58,y,h),.291,dark,.216)
                for p in range(3):
                    M((6.71,y-.10+p*.1,h-6.13),(6.71,y-.10+p*.1,h),.082,zinc if j==0 else wall)
            for z in (h-.369,h-3.601):
                M((6.201,.56,z),(6.756,.56,z),.068,red)
                M((6.764,.56,z),(6.764,1.62,z),.078,red)
    # Overhead steel in the high, otherwise empty machinery bays plus
    # slide-wire attachment at the 320 ft landing.
    for s in (-1,1):
        x=s*3.15
        for i in (16,17):
            lo,h=levels[i:i+2]
            M((x,-3.,lo),(x,-3.,h),.236,dark)
            M((x,3.,lo),(x,3.,h),.236,dark)
            M((x,-3.,lo+.37),(x,3.,h-.63),.167,red)
            M((x,3.,lo+.37),(x,-3.,h-.63),.167,red)
            for y in (-3.,3.):
                M((x,y,h-.274),(0,y,h-.274),.296,dark,.529)
    for y in (-1.76,-.47):
        M((-6.1,y,97.54),(-6.1,y,99.27),.15,red)
        M((-6.1,y,99.27),(-4.34,y,97.54),.131,dark)
    M((-6.11,-1.74,98.636),(-6.11,-.48,98.636),.268,wall,sides=12)
    M((-6.11,-1.4,98.636),(-6.11,-.88,98.636),.549,yellow,sides=24)
    # Lower bays have an inner load path and dense service chases.
    for s in (-1,1):
        for t in (-1,1):
            M((s*6.1,t*6.1,.016),(s*6.1,t*6.1,30.48),.41,dark,.47)
            for i,h in enumerate(levels[:4]):
                w,d=spans(h)
                h1=levels[i+1]
                w1,d1=spans(h1)
                prim=wall if i==0 else dark
                M((s*w,t*d,h+.14),(s*6.1,t*6.1,h1-.38),.229,prim,.269)
                M((s*w,t*d,h+.14),(s*6.1,t*d1,h1-.38),.162,prim,.173)
                M((s*w,t*d,h+.14),(s*w1,t*6.1,h1-.38),.189,prim,.227)
                M((s*6.1,t*6.1,h),(s*w1,t*d1,h1-.38),.143,prim,.172)
                if i<3:
                    # Short flanges on both sides of the main splayed web.
                    for dx in (-.325,.325):
                        M((s*(w+dx),t*d,h),(s*(w1+dx),t*d1,h1),.073,prim,.847)
                    M((s*w,t*d,h+.28),(s*w1,t*d1,h1-.28),.723,prim,.576)
                M((s*6.1,t*6.1,h+.13),(0,t*6.1,h1-.38),.132,prim,.192)
                if i<2:
                    # Conduit chases bridging the triangular outer bays.
                    xx=10.51 if i==0 else 8.02
                    for j in range(6):
                        y=t*(.43+.38*j)
                        x1=xx+j*.285
                        M((s*x1,y,h+.04),(s*x1,y,h1-.84),.177 if j%2 else .286,
                          (wall,zinc,rubber,cage)[j%4],sides=10)
                        M((s*x1,y,h1-.844),(s*(x1-.984),y,h1-.12),.184,zinc,sides=10)
                        for h2 in (h+2.2,h+4.5,h+6.7):
                            M((s*x1,y,h2),(s*x1,y,h2+.147),.346,dark,sides=10)
                    M((s*(xx-.21),t*1.45,h+.367),(s*(xx+1.63),t*1.45,h+.367),2.59,wall,.564)
                    for z in (h+2.15,h+4.45,h+6.65):
                        M((s*6.1,t*.34,z),(s*(xx+1.63),t*.34,z),.193,dark,.124)
                        M((s*(xx+1.63),t*.34,z),(s*(xx+1.63),t*2.6,z),.119,dark,.177)
        for j in range(5):
            x=s*(6.76+j*.51)
            M((x,3.,0),(x,3.,18.051),.307,wall if j%2 else zinc,sides=10)
            M((x,3.,18.051),(s*5.43,2.44+j*.32,19.68),.307,zinc,sides=10)
        for t in (-1,1):
            M((s*5.94,t*2.56,1.788),(s*2.68,t*2.56,1.788),2.29,cage,3.53)
            M((s*5.99,t*2.56,1.818),(s*5.99,t*2.56+1.044,1.818),.109,wall,2.898)
            for j in range(8):
                x=s*(4.62+.27*j)
                y=t*5.16
                M((x,y,1.06),(x,y,7.91),.203,wall if j%3 else zinc,sides=10)
                M((x,y,7.88),(x,t*4.31,8.64),.194,zinc,sides=10)
                M((x,t*4.31,8.64),(s*3.02,t*3.68,8.77),.153,wall,sides=8)
            # Paired service galleries in the lower 30 ft, above deck.
            v=s*7.96
            M((v,t*4.74,4.53),(v,t*.48,4.53),3.38,wall,.31)
            for dx in (-1.46,1.46):
                u=v+dx
                M((u,t*4.68,.05),(u,t*4.68,5.76),.167,wall)
                M((u,t*.51,.05),(u,t*.51,5.76),.167,wall)
                M((u,t*4.68,.26),(u,t*.51,4.44),.095,zinc)
                M((u,t*4.68,4.44),(u,t*.51,.26),.105,wall)
                for h in (5.18,5.76):
                    M((u,t*4.68,h),(u,t*.51,h),.059,zinc)
            for j in range(4):
                x=v+s*(j*.317-.97)
                k.tube('Downcomer',[(x,t*3.86,4.77),(x,t*3.86,6.57),
                     (x,t*3.71,7.11),(x,t*3.37,7.38),(x,t*2.05,7.59),
                     (x,t*.72,7.41),(x,t*.64,7.13),(x,t*.68,5.77)],.101,wall,mast)
            M((v-1.141,t*2.44,1.47),(v+1.141,t*2.44,1.47),2.43,cage,2.937)
            M((v-1.221,t*3.25,5.13),(v+1.221,t*3.25,5.13),1.072,wall,.814)
    steel.flush('Headframe')
    # Slide wire leaves the tower, never the spacecraft.
    k.tube('Slide wire',[(-6.17-663.83*i/48,23.3,
        PAD_ARMS[8]+1.1-(PAD_ARMS[8]+1.1+24.4-1.5)*i/48-7.2*sin(pi*i/48))
        for i in range(49)],.0145,wall,root,res=2)
    # Nine individual arms. Fixed tower ends carry the doglegs into the
    # risers. The outboard sections and hose loops travel with the kingpins.
    for num,(z,r) in enumerate(zip(PAD_ARMS,LUT_REACH),1):
        x,y=(8.49,16.04) if num==9 else (2.76 if num<6 else 3.72,15.16 if num==1 else 16.04)
        angle=-atan2(x,y-r)
        L=sqrt(x*x+(y-r)**2) if num<9 else 17.21
        parked=radians(-87.5) if num<9 else pi
        arm=mobile(k.empty('Arm'+str(num),(x,y,z),(0,0,parked),root),'Arm'+str(num))
        arm['connected']=angle
        arm['parked']=parked
        arm['length']=L
        arm['withdrawX']=.49*sin(angle)
        arm['withdrawY']=.49*cos(angle)
        dz=(-.18,-.41,-.11,-.53,-.36,-1.27,-.41,-.18,.0)[num-1]
        f=_Steel(k,arm)
        M=f.member
        R=steel.member
        # Corresponding hinge shoes on south face, service stubs to elbows.
        q=y-24.4
        h=z-LUT_DECK+dz
        height=h-.831
        near=min(levels,key=lambda d:abs(d-height))
        y1=q+.46
        x1=min(x,4.77)
        R((x,y1,height),(x1,-5.71,height),1.84,wall,.204)
        R((x,y1,height-.13),(x1,-5.71,near-1.46),.225,dark,.231)
        for s in (-1,1):
            a=x+s*.80
            b=x1+s*.80
            R((a,y1,height),(b,-5.71,height),.171,red,.216)
            R((a,y1,height),(b,-5.71,near-1.17),.127,red)
            for t in (.61,1.102):
                R((a,y1+.56,height+t),(b,-5.71,height+t),.051,red)
            R((a,y1+.56,height),(a,y1+.56,height+1.11),.063,red)
            R((b,-5.71,height),(b,-5.71,height+1.11),.063,red)
        for sign in (-1,1):
            a=h+sign*1.06
            R((x,q,a),(min(5.93,x),-5.36,a),.87,red,.356)
            R((x,q,a),(min(5.93,x),-5.32,a+sign*1.07),.305,dark,.28)
            R((x,q,a-.17),(x,q,a+.183),1.084,red,sides=16)
            R((x,q,a-.189),(x,q,a-.155),1.108,silver,sides=16)
            M((0,0,dz+sign*.558),(0,0,dz+sign*.866),1.047,dark,sides=16)
            M((0,0,dz+sign*.78),(0,0,dz+sign*.843),1.104,zinc,sides=16)
        M((0,0,dz-1.37),(0,0,dz+1.37),.81,red,sides=24)
        # Access walk. Side X braces alternate at different pitches.
        end=L-(3.27 if num==9 else 1.59)
        w=.928 if num!=9 else 1.088
        bottom,top=dz-1.012,dz+.82
        bays=max(5,round(end/1.65))
        M((0,.04,bottom+.18),(0,-end-.25,bottom+.18),w*2,wall,.121)
        for s in (-1,1):
            j=w*s
            for t in (bottom,top):
                M((j,0,t),(j,-end,t),.151,red,.201)
                M((j,0,t-.096),(j,-end,t-.096),.189,red,.043)
            M((j,-end,bottom+.32),(j,0,bottom+.32),.092,dark,.235)
            for ht in (.77,1.31):
                M((j,-end,bottom+ht),(j,0,bottom+ht),.046,red,sides=6)
            for i in range(bays+1):
                u=-end*i/bays
                M((j,u,bottom),(j,u,top),.103,red)
                M((j,u,bottom+.028),(0,u,bottom+.028),.142,red,.185)
                M((j,u,top),(0,u,top),.064,red,.083)
                if i!=bays:
                    v=u-end/bays
                    M((j,u,bottom),(j,v,top),.084,red)
                    M((j,u,top),(j,v,bottom),.061,dark)
                    M((j,u,top),(-j,v,top),.058,red)
                for t in (bottom,top):
                    M((j+s*.07,u-.116,t),(j+s*.07,u+.116,t),.043,red,.231)
                    for oy in (-.06,.06):
                        for oz in (-.058,.058):
                            M((j+s*.087,u+oy,t+oz),(j+s*.11,u+oy,t+oz),.036,zinc,sides=6)
            # Grid infill and kick strip. Narrow shadows between slats.
            if num not in (3,9):
                for i in range(13):
                    t=bottom+.438+i*.088
                    M((j*.94,0,t),(j*.94,-end,t),.017,wall)
                for i in range(1,bays*7):
                    u=-end*i/(bays*7)
                    M((j*.94,u,bottom+.44),(j*.94,u,bottom+1.50),.017,dark)
                for i in range(5):
                    xx=s*(w-.177)
                    t=bottom+.465+i*.123
                    M((xx,0,t),(xx,-end+.44,t),.105 if i%2 else .084,
                      (cage,rubber,wall,zinc,dark)[i],sides=8)
        for j in range(1,bays*6):
            u=-end*j/(bays*6)
            M((-w,u,bottom+.246),(w,u,bottom+.246),.041,zinc,.014)
        # Main insulated gooseneck(s) and bare control lines. A second
        # cryogenic line sits atop the truck on arms 4 and 6.
        cryo=num in (1,4,5,6,7)
        for s in (-1,1):
            m=white if (s==1 or num in (4,6,9)) else zinc
            dia=.31 if cryo and m==white else (.245 if num==9 else .136)
            if num==3: dia=.074
            xx=s*(w+.205)
            z0=top-.09
            z1=z0+(.81 if cryo else .56)
            rr=dia*.49
            # Fixed lift up over the joint. The horizontal run from the
            # joint turns with the arm and bends back down into the carrier.
            R((x,s*.3+q+.2,h+1.322),(x,s*.3+q+.2,h+1.97),dia*.91,m,sides=12)
            R((x,s*.3+q+.2,h+1.97),(x,s*.3+q+.67,h+2.38),dia*.91,m,sides=12)
            R((x,s*.3+q+.67,h+2.38),(min(x,4.14),-4.51+s*.27,h+2.38),dia*.91,m,sides=12)
            R((min(x,4.14),-4.51+s*.27,h+2.38),(min(x,4.14),-4.51+s*.27,h+.21),dia*.91,m,sides=12)
            k.tube('Insulated elbow',[(0,.12*s,dz+1.57),(xx*.72,-.48,z1),
                (xx,-.76,z1),(xx,-1.64,z1),(xx,-2.,z1-.096),(xx,-2.61,z0+.109),
                (xx,-2.94,z0),(xx,-end+1.92,z0),(xx,-end+1.43,z0+.13),
                (xx*.899,-end+.87,top+.247),(xx*.63,-end+.46,top+.33),
                (xx*.44,-end+.18,top+.29),(xx*.33,-end,top)],rr,m,arm,res=2)
            for i in range(4,bays*2-3):
                u=-end*i/(bays*2)
                M((xx,u,z0),(xx,u-.062,z0),dia+.051,red if i%3 else silver,sides=12)
                M((xx,u,z0-.042),(s*w,u,z0-.275),.067,red)
            if num!=3:
                for j in range(4):
                    t=bottom-.157
                    a=s*(.11+.18*j)
                    M((a,-.2,t),(a,-end+.12,t),.119,zinc if j%2 else rubber,sides=8)
                for j in range(1,bays+1):
                    u=-end*j/bays
                    M((s*w,u,bottom),(s*w,u,bottom-.241),.059,red)
                    M((s*w,u,bottom-.24),(0,u,bottom-.24),.081,dark,.044)
        for s in (-1,1):
            a=s*(w+.32)
            t=dz-.15
            u=-end+.71
            M((s*w,u,t),(a,u,t),.126,dark)
            M((a,u-.271,t),(a,u+.271,t),.034,white,.574)
            for i in (-1,1):
                for j in (-1,1):
                    M((a+s*.009,u+i*.213,t+j*.233),(a+s*.033,u+i*.213,t+j*.233),
                      .026,zinc,sides=6)
            k.text('Arm number',str(num),(a+s*.025,u,t),.409,black,arm,(pi/2,0,s*pi/2))
            # Arched jumper cages and the upper cable bundle. Small clamps
            # catch the sun along the walkway seen from the 360 ft mount.
            for j in range(3):
                xx=s*(.492+j*.09)
                z0=top+.117+.029*j
                M((xx,-.66,z0),(xx,-end+.56,z0),.079,wall if j!=2 else zinc,sides=8)
                M((xx,-end+.56,z0),(xx*.87,-end+.14,z0+.162),.078,zinc,sides=8)
                M((xx*.87,-end+.14,z0+.162),(xx*.67,-end-.14,top-.209),.079,rubber,sides=8)
            for j in range(1,bays):
                u=-end*j/bays
                M((.42*s,u,top+.216),(.756*s,u,top+.216),.078,red,.048)
                M((.42*s,u,top+.216),(.42*s,u,top+.023),.059,dark)
                M((.76*s,u,top+.216),(.76*s,u,top+.023),.059,dark)
            M((s*.248,-end+1.28,top+.057),(s*.248,-end+2.152,top+.057),.104,dark,.073)
        M((-.347,-end+1.73,top+.112),(.347,-end+1.73,top+.112),.684,white,.042)
        k.text('Arm ID',str(num),(0,-end+1.73,top+.136),.475,black,arm,(0,0,pi))
        if num in (6,9):
            # Baseline index keeps the two numbers distinct from either end.
            M((-.164,-end+2.01,top+.138),(.164,-end+2.01,top+.138),.029,black,.006)
        # An instrument box, junctions and the curved jumper to the carrier.
        x=.19 if num%2 else -.19
        M((x-.241,-end+2.73,top+.18),(x+.241,-end+2.73,top+.18),.691,cage,.367)
        M((x-.246,-end+2.73,top+.369),(x+.246,-end+2.73,top+.369),.698,zinc,.036)
        for j in range(3):
            t=x+.1*j-.10
            M((t,-end+3.05,top+.17),(t,-end+3.20,top+.17),.069,wall,sides=8)
            M((t,-end+3.20,top+.17),(t,-end+3.71,top-.034),.042,rubber,sides=8)
        if num==9:
            # White room parked along the east side. Bellows and dark
            # hatch seal, folded grey cloth joints and white cooling trunk.
            a,b,c=LUT_WHITE_ROOM
            yc=-L+1.66
            yy=yc-.20
            for s in (-1,1):
                B('White room',(0,yc,.049+s*(c-.185)/2),(a,b,.185),white,arm,bevel=.065)
                B('Skins',(0,yc+s*(b-.107)/2,.049),(a,.107,c-.368),white,arm,bevel=.031)
                y=yc+s*(b+.043)/2
                for j in range(7):
                    xx=-1.468+j*.489
                    M((xx,y,-1.19),(xx,y,1.283),.039,zinc,.069)
                    for dz1 in (-1.11,-.51,.09,.69,1.19):
                        M((xx,y,dz1),(xx,y+s*.054,dz1),.035,silver,sides=6)
                for i in range(10):
                    z1=-.632+.061*i
                    M((-1.18,y,z1),(-.38,y,z1),.082,white,.039)
            B('Outer wall',(1.598,yc,.049),(.124,b-.24,c-.28),white,arm)
            B('Inner hatch',(.35,yy,.094),(.157,1.83,1.973),wall,arm,bevel=.046)
            B('Inside panel',(.263,yy,.094),(.04,1.529,1.69),cage,arm,bevel=.043)
            for s in (-1,1):
                ya=yy+s*.974
                yb=yc+s*1.89
                B('Jamb',(-1.598,(ya+yb)/2,.041),(.126,abs(yb-ya),2.448),white,arm,bevel=.041)
                B('Sill',(-1.598,yy,.04+s*1.071),(.123,1.97,.373),white,arm,bevel=.037)
                M((-1.534,yy+s*.82,.047),(-.06,yy+s*.82,.047),.064,zinc,1.81)
                M((-1.534,yy,.047+s*.887),(-.06,yy,.047+s*.887),1.66,wall,.073)
                M((-2.126,yy+s*.904,-.951),(-2.126,yy+s*.904,1.017),.18,white,.166)
                M((-2.126,yy-.914,.033+s*.902),(-2.126,yy+.914,.033+s*.902),.18,white,.166)
                for i in range(9):
                    dx=-1.613-.051*i
                    m=wall if i%2 else rubber
                    M((dx,yy+s*.908,-.937),(dx,yy+s*.908,.998),.052,m,.12 if i%2 else .068)
                    M((dx,yy-.934,.031+s*.901),(dx,yy+.934,.031+s*.901),.052,m,.107)
            for s in (-1,1):
                for j in range(7):
                    v=-L+.055+.53*j
                    M((s*1.49,v,1.465),(0,v,1.465),.057,white,.048)
                    if j in (0,5,6) or s>0:
                        M((s*1.663,v,-1.19),(s*1.663,v,1.24),.056,zinc,.046)
                M((s*1.2,-L,-1.438),(s*.91,-end,-1.438),.182,red)
                M((s*.91,-end,-1.438),(s*.91,-end+2.4,bottom),.178,red)
                for j in range(24):
                    u=-L+.22+j*.138
                    M((s*1.663,u,-1.161),(s*1.688,u,-1.161),.032,zinc,sides=6)
            B('Cooling fan',(1.699,-L+2.637,.18),(.153,.945,1.102),zinc,arm,bevel=.038)
            for i in range(15):
                M((1.791,-L+2.19,-.29+i*.067),(1.791,-L+3.07,-.29+i*.067),.074,white,.03)
            for i in range(2):
                xx=.282+i*.329
                k.tube('Cooling elbow',[(xx,-L+.13,1.228),(xx,-L+.13,1.634),
                       (xx,-L+.36,1.731),(xx,-L+3.231,1.731),
                       (xx,-L+3.628,1.555),(.742,-L+3.948,top+.18)],
                       .094,white,arm,res=2)
                for j in range(4):
                    u=-L+.61+j*.751
                    M((xx,u,1.731),(xx,u+.059,1.731),.241,zinc,sides=10)
                    M((xx,u,1.685),(xx,u,1.452),.046,zinc)
        else:
            c=mobile(k.empty('Carrier'+str(num),(0,-L,0),(0,0,-angle),arm),'Carrier'+str(num))
            feed=_Steel(k,c)
            F=feed.member
            # Guide rails under the ejected carrier. Yellow personnel gates
            # enclose the outer end. Three faces index to the vehicle sockets.
            for s in (-1,1):
                color=yellow if num in (4,6,7,8) else red
                a=s*.91
                for t in (bottom,top):
                    M((a,-end,t),(a,-end-.39,t),.081,color)
                    M((a,-end-.39,t),(a,-end-.39,.01),.077,color)
                    M((a,-end-.39,t),(0,-end-.39,t),.084,color)
                M((a,-end-.39,bottom+.47),(a,-end-.39,top+.29),.074,color)
                M((a,-end-.39,top+.281),(a,-end+1.28,top+.281),.058,color)
                M((a,-end+1.28,top+.281),(a,-end+1.28,top),.06,color)
                M((a,-end,bottom),(s*.51,-L+.82,-.11),.17,red)
                M((a,-end-.39,bottom+.11),(a,-end+.11,top+.15),.077,color)
                M((a,-end+.12,bottom+.11),(a,-end-.39,top+.15),.063,color)
                M((s*.47,-end+.54,-.221),(s*.47,-L+.74,-.221),.139,zinc,sides=10)
                F((s*.47,.37,-.221),(s*.47,1.48,-.221),.083,silver,sides=10)
                F((s*.47,.37,-.221),(s*.47,.37,.29),.163,red)
                for i in range(7):
                    y1=.127+.05*i
                    F((s*.487,y1,-.309),(s*.487,y1,.32),.038,dark)
            if num==3:
                F((-.826,.41,-.41),(.826,.41,-.41),1.146,wall,.141)
                F((-.83,.203,.559),(.83,.203,.559),.069,yellow)
                for j in (-.82,0,.82):
                    F((j,.209,-.41),(j,.209,.559),.073,yellow)
            else:
                B('Carrier shoe',(0,.337,.012),(1.123,.262,.768),wall,c,bevel=.041)
                F((-.519,.68,.061),(.519,.68,.061),.209,dark,.32)
                M((-.72,-L+2.26,dz+.49),(.72,-L+2.26,dz+.49),.257,red,.28)
                for s in (-1,1):
                    F((s*.536,.679,.061),(s*.536,.43,.061),.086,zinc)
                    for j in range(4):
                        z1=-.216+j*.143
                        F((s*.572,.22,z1),(s*.583,.22,z1),.059,silver,sides=6)
                    # Actuator behind the face, separate from each plug.
                    F((s*.483,.42,.137),(s*.512,.96,.297),.127,red,sides=12)
                    F((s*.512,.96,.297),(s*.538,1.21,.281),.089,silver,sides=10)
                    F((s*.456,1.21,.281),(s*.591,1.21,.281),.147,dark,sides=12)
                    F((s*.491,1.21,.281),(s*.459,.63,-.062),.091,red)
                    F((s*.591,1.21,.281),(s*.612,1.21,.281),.083,silver,sides=8)
                    for j in range(4):
                        u=.74+.067*j
                        z1=.137+(u-.42)*.292
                        F((s*.502,u,z1),(s*.502,u+.021,z1+.006),.151,dark,sides=10)
                for j in (-.31,0,.31):
                    F((j,-.002,0),(j,.726,0),.186,zinc,sides=20)
                    for y0,m in ((.0,silver),(.047,rubber),(.167,silver),(.417,dark),(.556,red)):
                        F((j,y0,0),(j,y0+.044,0),.245,m,sides=20)
                    F((j,-.004,0),(j,.0,0),.161,wall,sides=20)
                    F((j,-.006,0),(j,-.004,0),.126,rubber,sides=20)
                    F((j,-.008,0),(j,-.006,0),.062,zinc,sides=16)
                    for m in range(8):
                        angle1=tau*m/8
                        x0,z0=j+.104*cos(angle1),.104*sin(angle1)
                        F((x0,.057,z0),(x0,-.006,z0),.022,wall,sides=6)
                for s in (-1,1):
                    for j in range(5):
                        x1=.428-.214*j
                        z2=s*.287
                        F((x1,.193,z2),(x1,.243,z2),.122,zinc,sides=12)
                        F((x1,.151,z2),(x1,.193,z2),.074,silver,sides=6)
                _lut_hoses(k,root,arm,L,angle,dz,num,(zinc,white,rubber,silver))
            feed.flush('Coupling '+str(num))
        f.flush('Arm '+str(num))
    steel.flush('Trunnions')

    # Damper braces carried clear of the vehicle in the final count.
    for s in (-1,1):
        a=(s*.98,18.14,112.6)
        mid=(s*.87,17.64,108.63)
        b=(s*.71,17.08,103.81)
        k.rod('Damper barrel',a,mid,.135,zinc,root,n=20)
        k.rod('Damper piston',mid,b,.082,silver,root)
        for p in (a,mid,b):
            k.cyl('Damper pin',p,.169,.4,red,root,(0,pi/2,0),n=24)
        k.rod('Saddle',b,(s*1.08,18.31,104.58),.084,red,root)
    _lut_crane(k,root,(red,dark,yellow,zinc,wall,silver,black,glass,white))
    return set_tower(root,T)

def _lut_hoses(k,root,arm,L,ang,dz,num,mats):
    """Slack loops bridge from the fixed yoke to a moving carrier.
    A shape key follows its 49 cm withdrawal. No callbacks or drivers.
    """
    zinc,cream,black,steel=mats
    v=[]; f=[]; indices=[]; weights=[]
    # Hose sweep. Eighteen links with coarser bend radii on cryogenic lines.
    for j in range(9):
        x=(j-4)*.148
        r=(.053,.025,.04,.046,.085,.05,.039,.028,.06)[j]
        y=.522+(.19 if abs(j-4)<3 else .05)
        clr=(1,0,2,0,1,2,3,0,2)[j]
        # Work in the carrier orientation where +Y is due north.
        p=Vector((x*.72,y,.095 if j%3 else .183))
        q=Vector((x,y+.14,1.44-.31*abs(x)+.14*(j%3)+max(dz,-.35)))
        b=Vector((x*.55,1.016,1.97+dz+.091*j))
        c=Vector((x*.976,2.3,.51+dz))
        turn=Matrix.Rotation(ang,3,'Z')
        b=turn @ b
        c=turn @ c
        seq=[]
        for step in range(19):
            t=step/18.
            h=1.-t
            seq.append(h**3*p+3*h*h*t*q+3*h*t*t*b+t**3*c)
        side_axis=Vector((1,0,0))
        for i,o in enumerate(seq):
            n=(seq[min(18,i+1)]-seq[max(0,i-1)]).normalized()
            u=n.cross(side_axis).normalized()
            side_axis=u.cross(n).normalized()
            offset=len(v)
            R=r*(1.19 if i in (1,16) else 1)
            for l in range(8):
                a=tau*l/8
                v.append(o+R*(cos(a)*side_axis+sin(a)*u))
                weights.append((1-i/18.)**1.69 + .15*sin(pi*i/18))
            if i:
                for l in range(8):
                    a,b1=offset+l,offset+(l+1)%8
                    f.append((a-8,b1-8,b1,a))
                    indices.append(3 if i in (2,16) else clr)
    bundle=k.mesh('Hose loops '+str(num),v,f,zinc,arm,smooth=True)
    bundle.location.y=-L
    bundle.rotation_euler.z=-ang
    for m in mats[1:]: bundle.data.materials.append(m)
    bundle.data.polygons.foreach_set('material_index',indices)
    bundle.shape_key_add(name=k._name('Stowed'),from_mix=False)
    key=bundle.shape_key_add(name=k._name('Take slack'),from_mix=False)
    bundle.data.shape_keys.name=k._name('Loop travel '+str(num))
    for j,w in enumerate(weights):
        key.data[j].co.y+=.49*w
        key.data[j].co.z+=.119*sin(w*pi)
    root['lut_Loops'+str(num)]=bundle.name

def _lut_crane(k,root,mats):
    """E-W trussed 26 m jib, arched machinery casing to the east."""
    red,dark,yellow,zinc,wall,silver,black,glass,white=mats
    crane=k.empty('Hammerhead',(0,24.4,LUT_STEEL),parent=root)
    k.cyl('Slew table',(0,0,.27),3.48,.54,wall,crane,n=72,bevel=.04)
    k.cyl('Thrust ring',(0,0,.56),3.13,.104,red,crane,n=72)
    f=_Steel(k,crane)
    M=f.member
    high=LUT_CRANE-LUT_STEEL
    for i in range(64):
        ang=tau*i/64
        x,y=3.26*cos(ang),3.26*sin(ang)
        M((x,y,.519),(x,y,.587),.082,zinc,sides=6)
    for s in (-1,1):
        y=s*1.93
        M((-26.,y,.84),(11.46,y,.84),.283,red,.472)
        M((-26.,y,.62),(11.46,y,.62),.406,yellow,.104)
        M((-26.,y,.99),(9.7,y,.99),.45,yellow,.109)
        M((-26.,s*.48,.61),(4.,s*.48,.61),.207,dark,.22)
        def crown(x):
            return min(high-.147,1.59+(x+26.)*.178)
        for j in range(14):
            a=-26.+2.*j
            b=a+2.
            u,h=crown(a),crown(b)
            M((a,y,u),(b,y,h),.207,red,.206)
            M((a,y,.907),(a,y,u),.147,red)
            if j%2: M((a,y,.89),(b,y,h),.131,red)
            else: M((a,y,u),(b,y,.89),.131,red)
            M((a,y,.89),(a,0,.89),.159,red)
            M((a,y,u),(a,0,u),.102,red)
            M((a,y,u),(b,-y,h),.082,dark)
            M((a,y,.89),(b,-y,.89),.098,dark)
            M((a,y,.83),(a,y,1.96),.043,yellow)
            M((a,y,1.95),(b,y,1.95),.048,yellow)
            M((a,y,1.49),(b,y,1.49),.038,yellow)
        for d in (-.206,.206):
            M((-17.11+d,s*.17,.62),(-17.11+d,s*.17,-1.54),.039,wall,sides=8)
        M((-17.11,s*.17,-1.52),(-17.11,s*.17,-1.78),.409,yellow,sides=10)
    k.box('Hook block',(-17.11,0,-1.65),(.607,.429,.46),yellow,crane,bevel=.104)
    k.tube('Crane hook',[(-17.11,0,-1.71),(-17.11,0,-2.04),(-17.29,0,-2.28),
                         (-17.21,0,-2.48),(-17.02,0,-2.55),(-16.84,0,-2.43),(-16.81,0,-2.33)],
           .069,wall,crane,res=2)
    # Machinery enclosure. Rounded roof and vertical end wall like L23/L26.
    section=[(-2.69,.857),(2.69,.857),(2.69,2.10)]
    section.extend((2.69*cos(pi*j/32),2.10+3.136*sin(pi*j/32)) for j in range(1,33))
    n=len(section)
    k.mesh('Crane shed',[(x,y,z) for x in (1.51,11.54) for y,z in section],
           [tuple(reversed(range(n))),tuple(range(n,2*n))]+
           [(j,(j+1)%n,n+(j+1)%n,j+n) for j in range(n)],yellow,crane,bevel=.054)
    for j in range(10):
        x=1.56+j*1.101
        k.tube('Roof rib',[(x,y*1.004,z+.013) for y,z in section[2:]],.037,yellow,crane)
    for s in (-1,1):
        y=s*2.733
        M((1.54,y,1.105),(11.46,y,1.105),.112,dark,.18)
        for j in range(5):
            x=2.13+j*1.1
            M((x-.367,y,1.863),(x+.367,y,1.863),.069,dark,.641)
            M((x-.321,y+s*.041,1.863),(x+.321,y+s*.041,1.863),.036,glass,.538)
        for j in range(14):
            x=8.9+j*.129
            M((x,y,1.31),(x,y,2.19),.103,yellow,.093)
        M((11.56,s*.741,2.1),(11.56,s*.741,3.04),.086,zinc)
        M((1.51,y,.97),(1.51,y,2.91),.099,yellow)
    for j in range(12):
        M((11.562,-.727,2.14+j*.073),(11.562,.727,2.14+j*.073),.081,yellow,.041)
    # Thin lattice lightning mast above crane, needle tip and side stays.
    h=LUT_MAST-LUT_STEEL
    for j in range(3):
        a=j*tau/3
        x,y=.321*cos(a),.321*sin(a)
        b=(j+1)*tau/3
        u,v=.321*cos(b),.321*sin(b)
        M((x,y,.73),(x,y,h-1.24),.088,red,sides=6)
        M((x,y,6.43),(x*5,y*5,4.56),.077,red)
        for i in range(16):
            z=4.84+i*(h-6.08)/16
            M((x,y,z),(u,v,z),.055,red)
            M((x,y,z),(u,v,z+(h-6.08)/16),.041,red)
        M((x,y,h-1.24),(0,0,h-.58),.043,red)
    M((0,0,h-2.),(0,0,h),.081,silver,sides=8)
    f.flush('Crane')
    # Split foam cap at Q-ball. Scale and rotate actual wire geometry to
    # follow the moving cap. Ends remain anchored on the sheave and shell.
    foam=k.mat('Foam cap','D7CE9C',.05,.83,noise=88,bump=.00063)
    for sign,side in ((-1,'W'),(1,'E')):
        p=k.empty('Cap'+side,parent=root)
        root['lut_Cap'+side]=p.name
        arc=[(r*cos(q*pi/32)*sign,r*sin(q*pi/32),z)
             for r,z in ((.207,-.25),(.171,.034),(.139,.07),(.077,.117),(.016,.13))
             for q in range(-16,17)]
        faces=[(j,j+1,j+34,j+33) for i in range(4) for j in range(i*33,i*33+32)]
        if sign<0: faces=[tuple(reversed(q)) for q in faces]
        shell=k.mesh('Split foam',arc,faces,foam,p,smooth=True)
        solid=shell.modifiers.new(k._name('Liner'),'SOLIDIFY')
        solid.thickness=.018
        k.cyl('Pull boss',(sign*.146,0,.028),.043,.062,wall,p,(0,pi/2,0),n=20)
    for name,r in (('TetherE',.009),('TetherW',.009),('Retrieve',.012)):
        cable=k.cyl(name,(0,0,0),r,1.,wall,root,n=8)
        cable.rotation_mode='QUATERNION'
        root['lut_'+name]=cable.name
    k.rod('Sheave support',(0,18.36,118.238),LUT_SHEAVE,.082,red,root)
    k.cyl('Pulley',LUT_SHEAVE,.152,.109,yellow,root,(0,pi/2,0))
    k.rod('Hoist wire',LUT_SHEAVE,(0,21.43,119.99),.012,wall,root,n=8)

def pad39a(prefix='Pad',location=(0,0,0),rotation=(0,0,0),*,T=-8.):
    """Assemble the common pad. Add cape() and saturn() separately in the
    same coordinates. Use set_pad() for keys. T is time since range zero.
    """
    k=_Kit(prefix)
    root=k.empty('39A',location,rotation)
    for kind,obj in (('ground',hardstand(prefix+'.G')),
                     ('launcher',launcher(prefix+'.M',T=T)),
                     ('tower',tower(prefix+'.L',T=T))):
        obj.parent=root
        root[kind]=obj.name
    return root

def set_pad(root,T,frame=None):
    """Pose or key the launcher and tower together once per frame."""
    set_launcher(bpy.data.objects[root['launcher']],T,frame)
    set_tower(bpy.data.objects[root['tower']],T,frame)
    return root

# Scale-specific gas. These functions only load the kit on request. The VDB
# bakes belong to the shot. Choose the box and the preroll for its framing.
# All speeds in metres per range second. Set scene.render.fps=24 first.
def _gas():
    import sys
    import gas
    return gas

GAS_LOOKS = {
    'relief':dict(look='steam',color=(.92,.97,1.),density=1.7,anisotropy=.31),
    'quench':dict(look='steam',density=1.56,anisotropy=.465),
    'deflector':dict(look='steam',density=1.12,anisotropy=.43),
    'mach':dict(look='steam',color=(.95,.98,1.),density=1.57,anisotropy=.36),
    'vent':dict(look='steam',color=(.91,.95,.985),density=4.55,anisotropy=.39),
    'trench':dict(look='exhaust',density=.67,emission=66.,flame_density=.19,color=(.413,.32,.23)),
    'steam':dict(look='steam',density=.074,anisotropy=.43),
    'south':dict(look='steam',color=(.985,.961,.896),density=.86,anisotropy=.42),
    'north':dict(look='steam',color=(.77,.567,.467),density=.72,anisotropy=.38),
    'start':dict(look='fireball',color=(.027,.021,.017),emission=23.,flame_density=.66,
                 edge=(1.,.125,.008),heart=(1.,.34,.018),density=6.25,glow=.135),
    'jet':dict(look='kerosene',emission=72.,t_lo=800.,flame_density=.31,density=.83,glow=.12),
    'column':dict(look='kerosene',emission=49.,t_lo=760.,flame_density=.21,density=.45,glow=.12),
    'close':dict(look='kerosene',emission=34.,t_lo=800.,flame_density=.31,density=1.2,glow=.15),
    'rim':dict(look='kerosene',emission=58.,t_lo=800.,flame_density=.10,density=.25,glow=.13,edge=(1.,.39,.012)),
    'trail':dict(look='grey',color=(.18,.155,.137),density=.28,anisotropy=.28),
    'soot':dict(look='black',density=1.52),
}

def exhaust_material(prefix='FX',kind='jet',*,stack=None,**changes):
    """Material for gas.simulate(look=...). For jet/close pass the stack to
    suppress incandescence in the fuel-rich curtain immediately below the rim.
    The density and motion of that dark band come from the simulation itself.
    """
    options=GAS_LOOKS[kind].copy()
    options.update(changes)
    m=_gas().material(name=prefix+'.'+kind,**options)
    if kind in ('north','south'):
        # A brown-black, entrained layer low to the ground. Its form comes
        # from the same density field, so it rolls over with the cloud.
        nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
        pos=N('ShaderNodeNewGeometry')
        z=N('ShaderNodeSeparateXYZ'); L(pos.outputs['Position'],z.inputs[0])
        grade=N('ShaderNodeMapRange'); grade.interpolation_type='SMOOTHSTEP'
        L(z.outputs[2],grade.inputs[0])
        for i,x in enumerate((-20.,4.,0.,1.),1): grade.inputs[i].default_value=x
        pv=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
        dye=N('ShaderNodeMixRGB')
        dye.inputs[1].default_value=(.127,.082,.056,1.)
        dye.inputs[2].default_value=pv.inputs['Color'].default_value
        L(grade.outputs[0],dye.inputs[0]); L(dye.outputs[0],pv.inputs['Color'])
        # Sub-grid bounce from the open mouth, proportional to simulated
        # scattering mass. Direct and indirect scene lighting still apply.
        distance=N('ShaderNodeVectorMath'); distance.operation='DISTANCE'
        L(pos.outputs['Position'],distance.inputs[0])
        distance.inputs[1].default_value=(0.,PAD_MOUTHS[int(kind=='north')],-13.5)
        fall=N('ShaderNodeMapRange'); fall.interpolation_type='SMOOTHSTEP'
        L(distance.outputs['Value'],fall.inputs[0])
        for i,x in enumerate((3.,59.,1.09 if kind=='south' else .8,0.),1):
            fall.inputs[i].default_value=x
        scatter=N('ShaderNodeMath'); scatter.operation='MULTIPLY'
        L(fall.outputs[0],scatter.inputs[0])
        L(pv.inputs['Density'].links[0].from_socket,scatter.inputs[1])
        power=N('ShaderNodeValue'); power.name='Mouth'; power.outputs[0].default_value=1.
        gain=N('ShaderNodeMath'); gain.operation='MULTIPLY'
        L(scatter.outputs[0],gain.inputs[0]); L(power.outputs[0],gain.inputs[1])
        L(gain.outputs[0],pv.inputs['Emission Strength'])
        pv.inputs['Emission Color'].default_value=(1.,.275,.048,1.)
    if stack is not None and kind in ('jet','close','column'):
        nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
        pos=N('ShaderNodeTexCoord'); pos.object=stack
        sep=N('ShaderNodeSeparateXYZ'); L(pos.outputs['Object'],sep.inputs[0])
        gate=N('ShaderNodeMapRange'); gate.interpolation_type='SMOOTHSTEP'
        L(sep.outputs['Z'],gate.inputs[0])
        for i,x in enumerate((-F1_DARK_LENGTH-.36,-F1_DARK_LENGTH+.36,1.,.002),1):
            gate.inputs[i].default_value=x
        pv=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
        em=pv.inputs['Emission Strength']
        old=em.links[0].from_socket
        multiply=N('ShaderNodeMath'); multiply.operation='MULTIPLY'
        L(old,multiply.inputs[0]); L(gate.outputs[0],multiply.inputs[1]); L(multiply.outputs[0],em)
        # Concentrated soot absorbs the gold sky return just below the
        # lip, following the gas grid. The curtain turns clear as it burns.
        ab=next(n for n in nt.nodes if n.type=='VOLUME_ABSORPTION')
        sigma=ab.inputs['Density']
        soot=N('ShaderNodeMath'); soot.operation='MULTIPLY_ADD'
        L(gate.outputs[0],soot.inputs[0])
        soot.inputs[1].default_value=-4.2
        soot.inputs[2].default_value=5.2
        absorb=N('ShaderNodeMath'); absorb.operation='MULTIPLY'
        L(sigma.links[0].from_socket,absorb.inputs[0])
        L(soot.outputs[0],absorb.inputs[1]); L(absorb.outputs[0],sigma)
        ab.inputs['Color'].default_value=(.275,.102,.023,1.)
        # The turbine gas can be dense and cold before any local flame
        # grid appears. Weight the same smoke grid, concentrated only at
        # the exits. It absorbs more blue than red under the hot lights.
        axial=N('ShaderNodeMapRange')
        axial.interpolation_type='SMOOTHERSTEP'
        L(sep.outputs['Z'],axial.inputs[0])
        for i,x in enumerate((-.14,.32,1.,0.),1): axial.inputs[i].default_value=x
        cold=N('ShaderNodeMath')
        cold.operation='SUBTRACT'
        L(axial.outputs[0],cold.inputs[0])
        L(gate.outputs[0],cold.inputs[1]); cold.use_clamp=True
        attr=N('ShaderNodeAttribute'); attr.attribute_name='density'
        depth=N('ShaderNodeMath'); depth.operation='MULTIPLY'
        L(cold.outputs[0],depth.inputs[0]); L(attr.outputs['Fac'],depth.inputs[1])
        total=N('ShaderNodeMath'); total.operation='MULTIPLY_ADD'
        L(depth.outputs[0],total.inputs[0]); total.inputs[1].default_value=5.6
        L(sigma.links[0].from_socket,total.inputs[2]); L(total.outputs[0],sigma)
    if stack is not None and kind=='rim':
        _cooling(m,stack,True)
    return m

def _cooling(mat,stack,simulated):
    """Profile the heat lost to mixing. All small scale structure in the
    luminous mantle and all wake density still come from the VDB grids."""
    nt=mat.node_tree; N=nt.nodes.new; L=nt.links.new
    p=N('ShaderNodeTexCoord'); p.object=stack
    sep=N('ShaderNodeSeparateXYZ'); L(p.outputs['Object'],sep.inputs[0])
    height=sep.outputs['Z']
    def window(begin,end,high,low):
        r=N('ShaderNodeMapRange')
        r.interpolation_type='SMOOTHSTEP'
        for j,x in enumerate((-end,-begin,low,high),1): r.inputs[j].default_value=x
        L(height,r.inputs[0]); return r.outputs[0]
    def product(a,b):
        n=N('ShaderNodeMath'); n.operation='MULTIPLY'
        L(a,n.inputs[0]); L(b,n.inputs[1])
        return n.outputs[0]
    node=next(n for n in nt.nodes if n.type==('PRINCIPLED_VOLUME' if simulated else 'EMISSION'))
    c,power=(node.inputs['Emission Color'],node.inputs['Emission Strength']) if simulated else node.inputs[:2]
    temp=N('ShaderNodeMixRGB')
    temp.inputs[1].default_value=(1.,.475,.026,1.)
    temp.inputs[2].default_value=(1.,1.,1.,1.)
    L(window(80,344,1.,0.),temp.inputs[0])
    tint=N('ShaderNodeVectorMath'); tint.operation='MULTIPLY'
    L(c.links[0].from_socket,tint.inputs[0]); L(temp.outputs[0],tint.inputs[1])
    L(tint.outputs[0],c)
    radiance=product(power.links[0].from_socket,window(107,351,1.,.205))
    if simulated:
        radiance=product(radiance,window(355,420,1.,0.))
        radiance=product(radiance,window(65,200,.21,1.))
        # Radial cooling of the mixed gas. Retain VDB density and tongues
        # at the edge while letting the most distant eddies go dark.
        flat=N('ShaderNodeCombineXYZ')
        L(sep.outputs[0],flat.inputs[0]); L(sep.outputs[1],flat.inputs[1])
        radius=N('ShaderNodeVectorMath'); radius.operation='LENGTH'
        L(flat.outputs[0],radius.inputs[0])
        grad=N('ShaderNodeMapRange'); grad.interpolation_type='SMOOTHSTEP'
        L(radius.outputs['Value'],grad.inputs[0])
        for i,x in enumerate((8.9,19.6,1.,.029),1): grad.inputs[i].default_value=x
        radiance=product(radiance,grad.outputs[0])
        edge=N('ShaderNodeValue'); edge.name='Afterburn'; edge.outputs[0].default_value=1.
        radiance=product(radiance,edge.outputs[0])
        # Weak soot beside the bright lance, thicker in the cooling wake.
        # Both soot and absorption fade with the afterburn as the pressure
        # drops. Leave no dark VDB outline behind the transparent high fan.
        density=product(edge.outputs[0],window(172.,369.,.14,1.))
        for n in (node,next(n for n in nt.nodes if n.type=='VOLUME_ABSORPTION')):
            d=n.inputs['Density']
            L(product(d.links[0].from_socket,density),d)
    L(radiance,power)

def flow_solids(prefix='Baffles',location=(0,0,0),rotation=(0,0,0),*,stack=None):
    """Closed invisible collision meshes. Pass tuple(root.children) to gas.
    Use the default pad datum for the world-space simulation examples.
    Optional thrust structure follows the stack (pad at rest before lift).
    """
    k=_Kit(prefix)
    root=k.empty('Solids',location,rotation)
    def block(name,x0,x1,y0,y1,z0,z1):
        o=k.box(name,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),None,root)
        o.hide_render=True
        o.display_type='WIRE'
    h=PAD_WELL/2
    x,y=PAD_DECK[0]/2,PAD_DECK[1]/2
    z=PAD_Z-PAD_DECK[2]
    for a,b in ((-x,-h),(h,x)): block('Box',a,b,PAD_Y-y,PAD_Y+y,z,PAD_Z)
    for a,b in ((PAD_Y-y,-h),(h,PAD_Y+y)): block('Lip',-h,h,a,b,z,PAD_Z)
    for a,b in ((-49.55,-8.85),(8.85,49.55)):
        block('Wall',a,b,*PAD_MOUTHS,PAD_GRADE-1.,PAD_BASE)
    profile=([(-15.5,0.)]+[(-y,z) for y,z in reversed(PAD_DEFLECTOR_PROFILE[1:])]
             +list(PAD_DEFLECTOR_PROFILE)+[(15.5,0.)])
    n=len(profile)
    o=k.mesh('Black wedge',[(u,v,PAD_GRADE+w) for u in (-7.6,7.6) for v,w in profile],
             [tuple(range(n)),tuple(reversed(range(n,n*2)))]+
             [(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)],None,root)
    o.hide_render=True; o.display_type='WIRE'
    if stack is not None:
        o=k.cyl('Stage',(0,0,0),5.03,37.536,None,root,n=48)
        o.hide_render=True; o.display_type='WIRE'
        c=o.constraints.new('COPY_TRANSFORMS'); c.target=stack
        c.name=prefix+'.Follow'
        # Store the axial offset in the mesh, under the evaluated transform.
        o.data.transform(Matrix.Translation((0.,0.,23.888)))
    return root

def launch_gas(prefix='Flow',location=(0,0,0),rotation=(0,0,0),*,kind='south',
               T=-3.4,frames=(1,96),slow=1.,stack=None,obstacles=(),box=None,
               res=None,warm=None,look=None,arm=1,**options):
    """One real VDB simulation, returns the parent of the volume frames.
    T is range time at frames[0]. Make independent calls for south/north,
    jets, start transient, C column and steam. Supply stack=saturn root for jets, rim
    and obstacles=tuple(flow_solids(stack=v).children) in pad collisions.
    A–C default source coordinates in the common unrotated set. D 'rim'
    follows the ship. For this run box and points are local. location and
    rotation offset the returned cache as a whole, in its parent space.
    Override box, warm, res, look or gas.simulate keywords for each scale.
    Examples in the bible. Use preview=True only for flow tests.
    """
    gas=_gas()
    def cue(t): return frames[0]+(t-T)*24.*slow
    defaults=dict(slow=slow,swirl=.65,seed=506,obstacles=obstacles)
    sources=[]
    if kind in ('south','north'):
        side=1 if kind=='north' else -1
        y=PAD_MOUTHS[int(side>0)]
        delay=.4 if side==1 else 0.
        # A low fast tongue plus expanding, rising gas in the same flow.
        # The lift is injected within the tongue once it is downstream.
        bounds=((-101.,min(y-side*15.,y+side*293.),PAD_GRADE),
                (101.,max(y-side*15.,y+side*293.),167.))
        size,pre=268,round(max(0,min(T+3.42,4.5))*24*slow)
        defaults.update(buoyancy=6.,swirl=.79,wind=PAD_WIND,seed=506+side)
        sources.append(gas.opening((0,y,-17.8),(17.2,10.9),104.,(0,side,.095),
                       start=cue(-3.19+delay),ramp=.18*slow,heat=3.,spread=.29))
        # Keep the high-pressure turn inside the tongue. Use staggered lift
        # across the width rather than firing all the steam on one vector.
        for u,v,w,dx,dy,dz,speed,begin in (
                (-8.,27.,15.,-.15,.36,.906,111.,-2.81),
                (5.,21.,17.,.22,.57,.816,94.,-2.86),
                (1.,45.,21.,.05,.62,.782,122.,-2.60),
                (-6.,57.,16.,-.18,.86,.49,102.,-2.37)):
            if side>0:
                # The farther cloud stays lower and darker on F70.
                dz*=.67; speed*=.83; dx*=-1.3
            sources.append(gas.opening((u*side,y+side*v,-12.85),(w,12.7),speed,
                           (dx*side,dy*side,dz),start=cue(begin+delay),
                           ramp=.14*slow,heat=3.,spread=.36))
    elif kind=='trench':
        # Intermediate-scale deflected flow. Bridge from the impact to
        # the two larger mouth domains. Give this run the pad obstacles.
        bounds=((-23.,-70.,PAD_GRADE),(23.,93.,9.))
        size,pre=197,round(max(0.,min(T+4.57,2.))*24*slow)
        defaults.update(swirl=.79,buoyancy=1.18,burn=1.3,soot=.69)
        for side in (-1,1):
            sources.append(gas.opening((0.,side*10.,-15.61),(14.,7.23),129.,
                           (0,side,-.13),smoke=.73,fuel=.75,heat=2.,spread=.16,
                           start=cue(-4.31),ramp=1.32*slow))
    elif kind=='vent':
        bounds=((-22.,-10.,20.),(25.,31.,46.))
        size,pre=212,round(2.*24*slow)
        defaults.update(wind=PAD_WIND,buoyancy=.65,fade=2.8,floor=False)
        for x,y,z in LOX_PORTS:
            sources.append(gas.opening((x*1.035,y*1.035,z),(1.68,1.57),15.8,
                           (x,.37*y+.86,-.92),smoke=.98,heat=-.57,spread=.39,stop=cue(-72.)))
    elif kind=='relief':
        # Faint upper-stage relief near the forward carrier. Approximate
        # emergence point, no main S-II vent in this part of the count.
        bounds=((-6.,-4.,74.),(15.,20.,89.))
        size,pre=171,round(1.4*24*slow)
        defaults.update(wind=PAD_WIND,buoyancy=.41,swirl=.76,fade=1.22,floor=False)
        sources.append(gas.opening((.61,3.72,83.72),(.76,.71),7.,
                       (.76,.36,-.16),smoke=.31,heat=-.3,spread=.38,stop=cue(.45)))
    elif kind=='deflector':
        # The two rows of angled heads modelled in hardstand(). Resolve
        # atomised spray, add separate drops near a close lens.
        bounds=((-11.,-18.,PAD_GRADE),(11.,18.,-8.4))
        size,pre=202,round(max(0.,min(T+10.,.92))*24*slow)
        defaults.update(buoyancy=.1,fade=.45,swirl=.79)
        for side in (-1,1):
            for i in range(17):
                sources.append(gas.opening((side*8.27,(i-8)*1.85,PAD_BASE-.64),
                     (.811,.67),17.,(-side,0.,-.46),smoke=.52,heat=0.,spread=.23,
                     start=cue(-10.),ramp=.29*slow))
    elif kind=='quench':
        # Spray leaving a service arm once it is parked. One arm per
        # domain, use only around a visible arm. Do not follow the stack.
        if arm not in (1,2,3,4,5,6,7,8):
            raise ValueError('arm= is the returning arm number 1..8')
        z=PAD_ARMS[arm-1]
        x,y=(2.76 if arm<6 else 3.72,15.16 if arm==1 else 16.04)
        reach=math.hypot(x,y-LUT_REACH[arm-1])
        line_z=z+(-.18,-.41,-.11,-.53,-.36,-1.27,-.41,-.18)[arm-1]-.83
        onset=max(0.,LUT_START[arm-1]+LUT_DURATION[arm-1])
        bounds=((x-reach-5.,y-7.,line_z-14.),(x+3.,y+7.,z+1.7))
        size,pre=199,round(max(0.,min(T-onset,1.68))*24*slow)
        defaults.update(wind=PAD_WIND,buoyancy=.56,swirl=.54,fade=.67,floor=False,seed=560+arm)
        for i in range(6):
            along=(.34+.116*i)*reach
            a=radians(-87.5)
            point=(x+along*sin(a),y-along*cos(a),line_z)
            sources.append(gas.opening(point,(1.13,.83),9.+i*.46,
                      (-.11,-.14,-1.),smoke=.58,heat=-.48,spread=.38,
                      start=cue(onset+.035*(i%3)),ramp=.23*slow))
    elif kind=='start':
        bounds=((-24.,-24.,-7.),(24.,24.,25.))
        size,pre=186,max(0,round((T+3.73)*24*slow))
        defaults.update(buoyancy=2.6,swirl=.67,burn=1.84,soot=1.48,fade=.72,floor=False)
        # Fuel and cold soot have different starts. The gases must share
        # one domain or the down-draught cannot entrain the rolling caps.
        import random
        rng=random.Random(506)
        for i in range(12):
            a=tau*(i+.41)/12.
            x,y=cos(a),sin(a)
            r=5.79/max(abs(x),abs(y))
            onset=-3.60+rng.uniform(0,.12)
            v=rng.uniform(36.,52.)
            d=(x+.09,y,rng.uniform(.92,1.9))
            sources.append(gas.nozzle((r*x,r*y,1.78),rng.uniform(2.,2.83),v,d,
                 fuel=0.,smoke=.99,heat=.93,spread=.54,ramp=.09*slow,
                 start=cue(onset-.075),stop=cue(-2.99)))
            sources.append(gas.nozzle((r*x,r*y,1.38),rng.uniform(1.92,2.47),v*.84,
                 (x,y,rng.uniform(.93,1.35)),fuel=rng.uniform(.74,1.36),smoke=.23,
                 heat=2.,spread=.45,ramp=.09*slow,start=cue(onset+.11),
                 stop=cue(-2.91+rng.uniform(-.1,.12))))
        # Induced air along every lip entrains the short burst back down.
        for i in range(8):
            x,y=cos(i*pi/4),sin(i*pi/4)
            sources.append(gas.opening((x*11.,y*11.,8.),(8.9,6.4),112.,
                           (-x,-y,-.62),smoke=.0001,heat=0.,spread=.10,
                           start=cue(-2.85),ramp=.15*slow))
        sources.append(gas.nozzle((0,0,2.56),12.,136.,fuel=0.,smoke=.0001,heat=0.,
                       start=cue(-2.92),ramp=.18*slow,spread=.15,core=.25))
    elif kind in ('jet','close','column'):
        if stack is None: raise ValueError('Supply stack= for a moving jet')
        bounds=((-19.,-19.,PAD_GRADE),(19.,19.,9.))
        size,pre=160,round(max(0,min(T+4.95,1.6))*24*slow)
        defaults.update(buoyancy=.38,swirl=.51,soot=.16)
        if kind=='column':
            last=T+(frames[1]-frames[0])/(24.*slow)
            top=max(20.,rise(last)+9.)
            bounds=((-34.,-34.,PAD_GRADE),(34.,34.,top))
            size=max(144,math.ceil((top-PAD_GRADE)/.895))
            pre=round(max(0.,min(T+4.95,2.45))*24*slow)
            mixed=_Kit(prefix).empty('Mixed',(0.,0.,-7.6),parent=stack)
            sources.append(gas.nozzle(mixed,13.8,147.,fuel=1.45,smoke=.118,spread=.066,
                               start=cue(2.41),ramp=.66*slow,inherit=.35,core=1.1))
        # Each nozzle follows its own delivered bell pivot.
        for i,start in enumerate(F1_GLOW,1):
            lip=bpy.data.objects[stack['stack_prefix']+'.F1.'+str(i)]
            sources.append(gas.nozzle(lip,SV_F1_EXIT,109.,fuel=1.24,smoke=.16,spread=.075,
                           start=cue(start),ramp=1.4*slow,inherit=.24,core=.47))
    elif kind=='steam':
        bounds=((-30.,-30.,.1),(30.,35.,16.))
        size,pre=244,round(max(0.,min(T-1.96,1.25))*24*slow)
        defaults.update(wind=PAD_WIND,buoyancy=3.,fade=1.45,swirl=.79)
        for x,y,z in ML_NOZZLES:
            sources.append(gas.opening((x,y,z+.41),(1.37,1.),26.,(-x,-y,2.75),smoke=.58,
                     heat=1.3,spread=.29,start=cue(2.),ramp=.265*slow))
        # Curtain around liner descends inside the opening, followed by
        # the outgoing sheet of steam entrained at the impact.
        for i in range(4):
            x,y=cos(i*pi/2),sin(i*pi/2)
            sources.append(gas.opening((6.21*x,6.21*y,ML_CURTAIN_Z),(11.7,1.12),13.,
                      (-.064*x,-.064*y,-1.),smoke=.68,heat=.39,spread=.13,
                      start=cue(2.),ramp=.31*slow))
        for i in range(12):
            x,y=cos(i*pi/6),sin(i*pi/6)
            sources.append(gas.opening((7.1*x,7.1*y,PAD_Z+1.22),(4.76,1.87),51.,
                      (x,y,.065),heat=2.,spread=.18,start=cue(2.094),ramp=.46*slow))
    elif kind=='mach':
        # Local condensation in rapidly expanding air behind the shoulder.
        # The brief pressure change is prescribed, not solved by Mantaflow.
        # The solver carries the visible mist away. Never attach to the ground.
        if stack is None: raise ValueError('Supply stack= for a following domain')
        import random
        rng=random.Random(912)
        bounds=((-21.,-21.,23.),(21.,21.,83.))
        size,pre=152,round(max(0.,min(T-65.57,1.56))*24*slow)
        defaults.update(follow=stack,buoyancy=0.,floor=False,swirl=.51,fade=.17)
        for i in range(18):
            a=tau*(i+.3)/18.
            u,v=cos(a),sin(a)
            r=rng.uniform(4.17,4.63)
            radial=rng.uniform(.31,.49)
            p=(r*u,r*v,73.1+rng.uniform(-.31,.23))
            sources.append(gas.opening(p,(2.12,2.02),rng.uniform(78.,98.),
                       (radial*u,radial*v,-1.),heat=-.46,smoke=.48,fuel=0.,
                       start=cue(65.69+rng.uniform(0.,.12)),ramp=.36*slow,
                       stop=cue(66.66+rng.uniform(0.,.16)),spread=.25,core=.55))
    elif kind=='trail':
        # D, fixed in the air. Apply flight_position(t)-flight_position(T)
        # to the actor's parent, or shift the volume by location to match
        # another origin. Deposit smoke only where the lance cools.
        rate=24.*slow
        pre=round(min(3.6, max(0.,T-18.))*rate) if warm is None else warm
        tip=_Kit(prefix).empty('Afterburn')
        tip.empty_display_size=1.
        origin=flight_position(T)
        pts=[]
        for f in range(frames[0]-pre,frames[1]+1):
            t=T+(f-frames[0])/rate
            offset=Vector((0.,0.,-374.+79.*_ease((t-57.)/26.)))
            tip.location=flight_position(t)-origin+Euler(attitude(t)).to_matrix()@offset
            tip.rotation_euler=attitude(t)
            for path in ('location','rotation_euler'): tip.keyframe_insert(path,frame=f)
            pts.append(tip.location.copy())
        mn=tuple(min(v[i] for v in pts)-p for i,p in enumerate((79.,69.,155.)))
        mx=tuple(max(v[i] for v in pts)+p for i,p in enumerate((64.,69.,39.)))
        bounds=(mn,mx)
        size=max(118,math.ceil(max(b-a for a,b in zip(mn,mx))/3.9))
        defaults.update(buoyancy=.3,floor=False,fade=10.,wind=PAD_WIND,swirl=.79)
        sources.append(gas.nozzle(tip,21.,55.,smoke=.57,fuel=0.,heat=.58,
                       spread=.36,inherit=.03,core=.5,stop=cue(79.)))
    elif kind=='rim':
        if stack is None: raise ValueError('Supply stack= for a following domain')
        bounds=((-61.,-61.,-656.),(61.,61.,9.))
        size,pre=414,round(3.6*24*slow)
        defaults.update(follow=stack,buoyancy=0.,floor=False,swirl=.77,burn=.65,soot=.28)
        # The unresolved supersonic spine keeps depositing energy hundreds
        # of metres downstream. Feed the mixing layer along its length so
        # that it can roll and burn right to the visible smoky end. Taper
        # the added fuel out. Smoke left far behind needs a fixed domain.
        for z,d,speed,fuel,spread,a,b in (
             (10,14.5,135,1.18,.09,.0,.0),(61,14.6,144,1.05,.13,.01,.01),
             (104,15.,137,1.16,.15,-.01,.0),(162,17.2,150,1.13,.16,.01,-.01),
             (221,17.,138,1.04,.21,.0,.01),(269,16.,126,.92,.21,-.015,-.01),
             (301,16.3,118,.84,.24,.02,.0),(338,15.,143,.72,.25,-.01,.0),
             (365,14.,114,.49,.28,.0,-.02),(391,14.,96,.28,.33,.012,.01)):
            sources.append(gas.nozzle((0,0,-z),d,speed,direction=(a,b,-1.),
                           fuel=fuel,smoke=.16 if z<300 else .45,spread=spread,
                           core=1.4,flicker=.24))
    else:
        raise ValueError('kind must be south, north, trench, vent, start, jet, close, column, steam, trail, rim, mach, quench, relief or deflector')
    defaults.update(options)
    if look is None: look=exhaust_material(prefix,kind,stack=stack)
    if isinstance(look,dict):
        look=gas.material(**dict(look,name=prefix+'.'+kind))
    if kind in ('north','south') and isinstance(look,bpy.types.Material) and look.node_tree.nodes.get('Mouth'):
        level=look.node_tree.nodes['Mouth'].outputs[0]
        for t,x in ((2.,1.),(6.,.87),(12.,.34),(17.,0.)):
            level.default_value=x
            level.keyframe_insert('default_value',frame=cue(t))
    if kind=='rim' and isinstance(look,bpy.types.Material) and look.node_tree.nodes.get('Afterburn'):
        edge=look.node_tree.nodes['Afterburn'].outputs[0]
        for t,x in ((57.,1.),(68.,.77),(83.,.34),(92.,.055),(97.,0.)):
            edge.default_value=x
            edge.keyframe_insert('default_value',frame=cue(t))
    if kind=='mach' and isinstance(look,bpy.types.Material):
        # Rapid evaporation once the pressure recovers. A gentle envelope
        # on actual grid density keeps the aft boundary free of a hard cut.
        nt=look.node_tree
        pv=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
        d=pv.inputs['Density']
        fade=nt.nodes.new('ShaderNodeMath')
        fade.operation='MULTIPLY'
        nt.links.new(d.links[0].from_socket,fade.inputs[0])
        nt.links.new(fade.outputs[0],d)
        for t,x in ((65.61,0.),(65.93,.48),(66.3,1.),(66.73,.46),(67.22,0.)):
            fade.inputs[1].default_value=x
            fade.inputs[1].keyframe_insert('default_value',frame=cue(t))
    root=gas.simulate(prefix+'.VDB',box or bounds,sources,frames=frames,res=res or size,
                      warm=pre if warm is None else warm,look=look,**defaults)
    root.location=location; root.rotation_euler=rotation
    return root

# Low-frequency light transfer supplements the solver's own emission. These
# soft practicals live inside the luminous gas, one set in pad coordinates.
# Tune with 'gain' when measuring path-traced indirect illumination.
def flame_light(prefix='Wash',location=(0,0,0),rotation=(0,0,0),*,T=-8.9,gain=1.):
    """Ancillary bounce for B and C. Always sample set_flame_light as well."""
    k=_Kit(prefix)
    root=k.empty('Bounce',location,rotation)
    root['gain']=gain
    for name,xyz,r in (('Ridge',(0.,0.,-7.88),4.2),('Lips',(0.,0.,-.4),4.),
                       ('South',(0.,PAD_MOUTHS[0]-1.,-12.8),10.),
                       ('North',(0.,PAD_MOUTHS[1]+1.,-12.8),10.),
                       ('Impact',(0.,0.,4.7),7.),('Column',(0.,0.,5.),8.)):
        data=bpy.data.lights.new(k._name(name),'POINT')
        data.shadow_soft_size=r
        data.use_custom_distance=True
        data.cutoff_distance=122.
        ob=k._obj(name,data,xyz,(0,0,0),root)
        root[name]=ob
    return set_flame_light(root,T)

def set_flame_light(root,T,frame=None):
    """Fire colour is linear. Only the moving jet heats upper levels."""
    red=_ease((T+4.90)/1.3)
    gold=_ease((T+3.6)/.85)
    start=_ease((T+3.52)/.24)*(1.-_ease((T+2.73)/.34))
    clear=_ease((T-2.)/.88)
    height=rise(T)
    near=_ease((T+3.16)/.67)
    far=_ease((T+2.76)/.67)
    def fill(name,power,color,z=None):
        lamp=root[name]
        light=lamp.data
        light.energy=max(0.,power*root['gain'])
        light.color=color
        if frame is not None:
            light.keyframe_insert('energy',frame=frame)
            light.keyframe_insert('color',frame=frame)
        if z is not None:
            lamp.location.z=z
            if frame is not None: lamp.keyframe_insert('location',index=2,frame=frame)
    amber=(1.,.14+.45*gold,.023+.168*gold)
    fill('Ridge',(10000.*red+225000.*gold)*(1.-.6*clear),amber)
    fill('Lips',1800.*red+53000.*start+32500.*gold,
         (1.,.11+.37*gold*(1.-start),.017+.126*gold*(1.-start)),height-.45+start*4.)
    strength=1.-.75*_ease((T-5.2)/7.)
    fill('South',840000.*near*strength,(1.,.34,.085))
    fill('North',730000.*far*strength,(1.,.28,.057))
    fill('Impact',88450.*clear*strength,(1.,.48,.156))
    fill('Column',226000.*_ease((height-11.)/35.),(1.,.54,.181),max(2.,height-17.))
    return root

def _control_emission(ob):
    """Insert a keyed power multiplier before the kit volume's emission."""
    nt=ob.data.materials[0].node_tree
    socket=next(n for n in nt.nodes if n.type=='EMISSION').inputs['Strength']
    gain=nt.nodes.new('ShaderNodeMath'); gain.name='Thrust'; gain.operation='MULTIPLY'
    nt.links.new(socket.links[0].from_socket,gain.inputs[0])
    nt.links.new(gain.outputs[0],socket)

def _power(ob,x,frame):
    socket=ob.data.materials[0].node_tree.nodes['Thrust'].inputs[1]
    socket.default_value=max(0.,x)
    if frame is not None: socket.keyframe_insert('default_value',frame=frame)

def _film_cooling(core):
    """On each F-1 the colder fuel-rich sleeve delays combustion at the
    perimeter. Curve the luminous onset inside the jet and keep a dark rim
    under the lip. The moving brown curtain comes from the surrounding VDB.
    """
    nt=core.data.materials[0].node_tree
    N,L=nt.nodes.new,nt.links.new
    def mathnode(op,a,b):
        m=N('ShaderNodeMath')
        m.operation=op
        for i,item in enumerate((a,b)):
            if isinstance(item,float):m.inputs[i].default_value=item
            else:L(item,m.inputs[i])
        return m.outputs[0]
    x,y,z=next(n for n in nt.nodes if n.type=='SEPXYZ').outputs
    r2=mathnode('ADD',mathnode('MULTIPLY',x,x),mathnode('MULTIPLY',y,y))
    dist=mathnode('ADD',z,mathnode('MULTIPLY',r2,.268))
    light=N('ShaderNodeMapRange')
    light.interpolation_type='SMOOTHERSTEP'
    L(dist,light.inputs[0])
    for i,a in enumerate((-1.30,0.,1.,0.),1): light.inputs[i].default_value=a
    m=nt.nodes['Thrust']
    L(mathnode('MULTIPLY',m.inputs[0].links[0].from_socket,light.outputs[0]),m.inputs[0])

def _join_five(core):
    """Let the common core emerge between the five individual jets. The
    outer edge reaches full brightness downstream of their conjunction.
    Local distances before the pressure-dependent width scaling."""
    nt=core.data.materials[0].node_tree
    N,L=nt.nodes.new,nt.links.new
    x,y,z=next(n for n in nt.nodes if n.type=='SEPXYZ').outputs
    v=N('ShaderNodeCombineXYZ')
    L(x,v.inputs[0]); L(y,v.inputs[1])
    r=N('ShaderNodeVectorMath')
    r.operation='LENGTH'
    L(v.outputs[0],r.inputs[0])
    dist=N('ShaderNodeMath')
    dist.operation='MULTIPLY_ADD'
    L(r.outputs['Value'],dist.inputs[0]); dist.inputs[1].default_value=1.11
    L(z,dist.inputs[2])
    gain=N('ShaderNodeMapRange')
    gain.interpolation_type='SMOOTHERSTEP'
    L(dist.outputs[0],gain.inputs[0])
    for i,value in enumerate((-1.26,3.7,1.,0.),1):
        gain.inputs[i].default_value=value
    n=nt.nodes['Thrust']
    e=N('ShaderNodeMath')
    e.operation='MULTIPLY'
    L(n.inputs[0].links[0].from_socket,e.inputs[0])
    L(gain.outputs[0],e.inputs[1])
    L(e.outputs[0],n.inputs[0])

def f1_core(prefix='White',location=(0,0,0),rotation=(0,0,0),*,stack=None,T=0.,slow=1.):
    """B–D supersonic heart only, inside launch_gas jet/close and rim runs.
    Parent to the stack and key set_f1_core at the same T samples. The deck
    clips the impinging flow up to tower clear. After it, use a free lance.
    """
    k=_Kit(prefix)
    root=k.empty('F1',location,rotation)
    if stack is not None: root.parent=stack
    gas=_gas()
    for i,(x,y) in enumerate(SV_F1_XY,1):
        core=gas.column(k._name('Lip'+str(i)),(x,y,-F1_DARK_LENGTH+.31),
            length=11.8,diameter=3.67,brightness=78.,taper=1.29,diamonds=0,
            edge=(1.,.49,.061),heart=(1.,.90,.65),flicker=0.)
        core.parent=root
        _control_emission(core)
        _film_cooling(core)
        root['Lip'+str(i)]=core
    for label,length,brightness,diameter,taper,edge in (
            ('Pad',244.,77.,15.62,1.08,(1.,.67,.125)),
            ('Lance',365.,65.,17.4,1.02,(1.,.38,.012))):
        core=gas.column(k._name(label),(0,0,-6.4),length=length,
                    diameter=diameter,brightness=brightness,taper=taper,
                    diamonds=0,edge=edge,heart=(1.,.90,.66),flicker=0.)
        core.parent=root
        _control_emission(core)
        if label=='Pad':
            # As the stack rises the deck interrupts a much longer jet.
            # It stays saturated almost to impact. Keep the kit's natural
            # fade for the free lance out over the ocean.
            nt=core.data.materials[0].node_tree
            for n in nt.nodes:
                if n.type=='MATH' and n.operation=='POWER' and abs(n.inputs[1].default_value-1.3)<1.e-5:
                    n.name='Along'
                    break
        if label=='Lance':
            _cooling(core.data.materials[0],root,False)
            _join_five(core)
        root[label]=core
    return set_f1_core(root,T)

def set_f1_core(root,T,frame=None):
    """Continuous power and penetration distance. Keep the tips in the well."""
    def size(ob,v):
        ob.scale=v
        if frame is not None: ob.keyframe_insert('scale',frame=frame)
    pre=_ease((T+3.27)/.98)
    flight=_ease((T-13.6)/5.1)
    fade=1.-_ease((T-85.)/12.)
    h=rise(T)
    for i in range(1,6):
        o=root['Lip'+str(i)]
        start=_ease((T+3.62-(F1_START[i-1]+6.4)*.46)/1.02)
        _power(o,start*fade,frame)
    # The limit follows the wedge until the column is a full launch plume.
    # Emission is integrated along the ray, so avoid a sudden scale jump.
    near=root['Pad']
    size(near,(1.,1.,min(1.,(h+5.12)/244.)))
    along=near.data.materials[0].node_tree.nodes.get('Along')
    if along is not None:
        along.inputs[1].default_value=1.30-1.01*_ease((h-11.)/33.)
        if frame is not None: along.inputs[1].keyframe_insert('default_value',frame=frame)
    _power(near,pre*(1.-flight),frame)
    far=root['Lance']
    widen=1.+_interp(((30.,0.),(60.,.19),(83.,.65),(90.,1.)),T)
    length=min(365.,h+8.)*(1.-.24*_ease((T-57.)/26.))
    size(far,(widen,widen,length/365.))
    _power(far,fade*flight/widen,frame)
    return root

def _base_heat(k,root,*,tint=(1.,.32,.166,1.),strength=.053):
    # The low-pressure recirculation zone, no free jets. A much lower
    # radiance than the wake. Continuous decay to zero inside the boundary.
    m=bpy.data.materials.new(k._name('Recirculation'))
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    N,L=nt.nodes.new,nt.links.new
    p=N('ShaderNodeTexCoord')
    d=N('ShaderNodeVectorMath'); d.operation='DISTANCE'
    d.inputs[1].default_value=(.5,.5,.5)
    L(p.outputs['Generated'],d.inputs[0])
    fade=N('ShaderNodeMapRange'); fade.interpolation_type='SMOOTHERSTEP'
    for i,x in enumerate((0.,.50,strength,0.),1): fade.inputs[i].default_value=x
    L(d.outputs['Value'],fade.inputs[0])
    e=N('ShaderNodeEmission'); e.inputs[0].default_value=tint
    L(fade.outputs[0],e.inputs[1])
    L(e.outputs[0],N('ShaderNodeOutputMaterial').inputs['Volume'])
    heat=k.ball('Bloom',(0,0,0),1.,m,root,n=48)
    _control_emission(heat)
    root['Bloom']=heat

def thin_plume(prefix='Fan',location=(0,0,0),rotation=(0,0,0),*,stack=None,
               T=120.,slow=1.):
    """D–E. One translucent mass with luminous pressure lanes and five
    local jet roots. Thin-air exception in gas.md. +Z points forward.
    This look is for a tracking camera seeing the plume through blue air.
    """
    k=_Kit(prefix)
    root=k.empty('Bell',location,rotation)
    if stack is not None: root.parent=stack
    gas=_gas()
    fan=gas.fan(k._name('Wake'),(0,0,-2.2),length=755.,half_angle_deg=33.,
               diameter=13.3,brightness=.395,color=(.47,.695,1.),heart=(.91,.94,1.),
               streaks=.59,flow=340./slow,seed=11)
    # As the outer engines shut down, the low density axis fades first.
    # Retain a thin, moving annulus until the plume disperses.
    nt=fan.data.materials[0].node_tree
    N,L=nt.nodes.new,nt.links.new
    def mul(a,b,op='MULTIPLY'):
        n=N('ShaderNodeMath')
        n.operation=op
        for i,o in enumerate((a,b)):
            if isinstance(o,float): n.inputs[i].default_value=o
            else: L(o,n.inputs[i])
        return n.outputs[0]
    x,y,z=next(n for n in nt.nodes if n.type=='SEPXYZ').outputs
    w=mul(6.65,mul(-math.tan(radians(33.)),z),'ADD')
    r2=mul(mul(x,x),mul(y,y),'ADD')
    q2=mul(r2,mul(w,w),'DIVIDE')
    shell=N('ShaderNodeMapRange')
    L(q2,shell.inputs[0])
    shell.interpolation_type='SMOOTHSTEP'
    for i,value in enumerate((.19,.62,0.,5.),1):shell.inputs[i].default_value=value
    amount=N('ShaderNodeValue')
    amount.name='Hollow'
    amount.outputs[0].default_value=0.
    delta=mul(shell.outputs[0],-1.,'ADD')
    ratio=mul(1.,mul(delta,amount.outputs[0]),'ADD')
    e=next(n for n in nt.nodes if n.type=='EMISSION').inputs['Strength']
    L(mul(e.links[0].from_socket,ratio),e)
    root['Wake']=fan
    fan.parent=root
    _control_emission(fan)
    for i,(x,y) in enumerate(SV_F1_XY,1):
        name='Source'+str(i)
        o=gas.fan(k._name(name),(x,y,-.06),length=97. if i==5 else 60.,
                  half_angle_deg=26.,diameter=3.62,brightness=4. if i==5 else 1.2,
                  color=(1.,.53,.34),heart=(1.,.925,.805),streaks=.16,
                  flow=286./slow,seed=i)
        o.parent=root
        root[name]=o
        _control_emission(o)
    _base_heat(k,root)
    return set_thin_plume(root,T)

def set_thin_plume(root,T,frame=None):
    """Key the same fan at increasing altitude. Centre dims before outboards.
    Responsive narrowing and decay at +161.63, no visibility toggle.
    """
    blend=_ease((T-85.)/12.)
    centre=1.-_ease((T-135.20)/.5)
    cutoff=_ease((T-161.63)/.5)
    for i in range(1,6):
        _power(root['Source'+str(i)],blend*(centre if i==5 else 1.-_ease((T-161.63)/.36)),frame)
    angle=_interp(((85.,3.),(90.,5.),(105.,14.),(120.,22.5),(135.,27.),
                   (150.,32.),(161.63,34.)),T)
    haze=root['Bloom']
    reach=_interp(((99.,5.8),(120.,15.),(135.2,21.),(135.8,13.),(150.,32.),
                   (153.,31.3),(157.,33.),(161.63,31.5),(162.13,8.)),T)
    radius=10.+reach*.181
    haze.scale=(radius,radius,.62*reach)
    haze.location.z=.38*reach
    if frame is not None:
        haze.keyframe_insert('scale',frame=frame)
        haze.keyframe_insert('location',index=2,frame=frame)
    _power(haze,_ease((T-99.)/21.)*(1.-cutoff)*(.87+.13*centre),frame)
    wake=root['Wake']
    inner=wake.data.materials[0].node_tree.nodes['Hollow'].outputs[0]
    inner.default_value=_ease((T-161.63)/.32)
    if frame is not None: inner.keyframe_insert('default_value',frame=frame)
    scale=math.tan(radians(angle))/math.tan(radians(33.))
    width=scale*(1.-.68*cutoff)
    wake.scale=(width,width,1.-.38*cutoff)
    wake.location.z=-2.2-cutoff*107.
    if frame is not None:
        wake.keyframe_insert('scale',frame=frame)
        wake.keyframe_insert('location',index=2,frame=frame)
    _power(wake,blend*(.67+.33*centre)*(1.-cutoff)/max(.18,scale),frame)
    return root

def pad_shiver(camera,frames,T,*,slow=1.,site='deck',seed=506,first_frame=1):
    """Bake fine pitch/yaw only on a fixed camera, after framing. T is range
    time at first_frame. frames is the integer number of frames. Returns the
    kit's movement report at 3840 wide. Enable shutter motion blur separately.
    Site is 'deck', 'tower', or 'metric' (396 m). Never apply to a tracker.
    """
    import sys
    import tremble
    limit={'deck':30.,'tower':19.,'metric':7.35}[site]
    base='AS506.'+site
    prior=tremble.PRESETS.get(base)
    hz=(6.,17.) if site=='metric' else (13.,32.)
    tremble.PRESETS[base]=dict(tremble.PRESETS['shiver'],calm=.48,bump=(0.,0.),
        roll=(0.,0.,0.),fast_hz=tuple(h/slow for h in hz),gust_every=1.24*slow)
    def weight(f):
        t=T+(f-first_frame)/(24.*slow)
        if site=='metric':
            return _interp(((-.1,0.),(.6,.14),(7.,.47),(13.,1.),(16.,1.),(21.,0.)),t)
        if site=='tower':
            return _interp(((-4.8,0.),(-2.,.68),(.3,.91),(4.,.87),(10.8,1.),(20.,0.)),t)
        return _interp(((-5.1,0.),(-3.5,.46),(-2.35,.96),(.3,1.),(3.,.87),
                        (7.,.76),(12.,.36),(20.,0.)),t)
    try:
        return tremble.bake(camera,frames,seed=seed,preset=base,location=False,
                  peak_px=limit,width=3840,substeps=6,first_frame=first_frame,envelope=weight)
    finally:
        if prior is None: del tremble.PRESETS[base]
        else: tremble.PRESETS[base]=prior

# Tank debris, seed and adhesion bins shared across shot windows.
ICE_WINDOW = (-3.55,13.60)
ICE_BELTS = (('SIC',624,216,5.067,*FROST_BELT),
             ('SII',320,40,5.049,49.18,51.68),
             ('SIVB',320,40,3.319,74.73,76.50))

def _ice_sources():
    """Reproduce the rank field in _frost_mask without reading scene state.
    Return active source cells with release times from the very same bins.
    """
    import numpy as np
    limits=frost_loss(ICE_WINDOW[1])
    inverse=[(amount,t) for t,amount in FROST_KEYS]
    stamps=[_interp(inverse,(i+.5)/256.) for i in range(256) if (i+.5)/256.<=limits]
    sources=[]
    for name,n,rows,r,lo,hi in ICE_BELTS:
        # Keep the mask's periodic frequencies, seed, interpolation and jitter.
        rng=np.random.default_rng(506)
        field=np.zeros((rows+1,n))
        for nx,ny,gain in ((14,8,.75),(44,23,1.),(105,67,.68),(242,118,.38)):
            a=rng.standard_normal((ny+1,nx))
            x=np.arange(n)*nx/n
            y=np.arange(rows+1).reshape(-1,1)*(ny-.0001)/rows
            i,j=x.astype(int),y.astype(int)
            dx,dy=x-i,y-j
            nxt=(i+1)%nx
            field+=gain*((1.-dy)*((1.-dx)*a[j,i]+dx*a[j,nxt])
                +dy*((1.-dx)*a[j+1,i]+dx*a[j+1,nxt]))
        field+=rng.normal(0.,.18,field.shape)
        bins=np.array_split(field.ravel().argsort(),256)
        cells=np.concatenate(bins[:len(stamps)])
        times=np.repeat(stamps,[len(b) for b in bins[:len(stamps)]])
        sources.append((cells,times))
    return sources

def _ice_clock(index,cache):
    """Half-frame ticks of the common pad clock, including moving obstructions."""
    if index not in cache:
        t=index/48.
        arms=[]
        for i in range(3,8):
            x0=2.76 if i<5 else 3.72
            ll=sqrt(x0*x0+(16.04-LUT_REACH[i])**2)
            a0=-atan2(x0,16.04-LUT_REACH[i])
            u=_ease((t-LUT_START[i]-.08)/(LUT_DURATION[i]-.08))
            ang=a0+(radians(-87.5)-a0)*(u+.36*u*(1.-u))
            arms.append((PAD_ARMS[i]+(-.53,-.36,-1.27,-.41,-.18)[i-3],
                         x0,sin(ang),cos(ang),ll))
        rot=Euler(attitude(t)).to_matrix()
        cache[index]=(rise(t),rot,rot.transposed(),arms)
    return cache[index]

def _ice_impact(p,margin,t,arms):
    """Conservative envelopes. Deck hardware, steel, grading and umbilicals."""
    x,y,z=p
    m=margin
    foot=_ease((33.-z)/30.)
    if 17.6-2.8*foot-m<y<32.+2.*foot and abs(x)<6.65+11.*foot+m and z<119.:
        return True
    if -10.-m<x<4.2+m and 13.6-m<y<17.55+m and z<48.+m and min(
            abs(z-h) for h in PAD_ARMS[:3])<1.41+m:
        return True
    if y>1.5 and 48.<z<99.:
        for h,px,s,c,ll in arms:
            if abs(z-h)>1.14+m:continue
            u=(x-px)*s-(y-16.04)*c
            v=(x-px)*c+(y-16.04)*s
            if -.56-m<u<ll+m and abs(v)<1.23+m:return True
    if z>10.+m:return False
    a,b=abs(x),abs(y)
    if a>20.55 or y< -14.6 or y>34.2:return z<=PAD_BASE+m
    if z<=PAD_Z+m:return True
    if z<=PAD_Z+1.08+m and (a>20.12-m or y< -14.24+m):return True
    if z<=PAD_Z+.645+m and a>18.-m and y> -10.:return True
    if z<=PAD_Z+.291+m and abs(a-15.64)<.385+m:return True
    if z<=PAD_Z+.245+m and abs(max(a,b)-10.45)<.175+m:return True
    # Four cheeks and the open or closing hoods, then the three
    # splayed masts. The eastern arm's cover stays open.
    d=max(a,b)
    if 5.09-m<d<9.55+m and min(a,b)<.741+m:
        top=6.66 if d<6.91 else 5.62
        if d>8.09-m or (t>.55 and x!=d and d>5.94-m):top=6.99
        if z<top+m:return True
    if x<0 or y>0:
        if abs(a-7.17)<1.106+m and abs(b-1.85)<.967+m and z<8.96+m:return True
        if t<1.1 and 5.-m<a<7.47+m and abs(b-1.33)<.83+m and z<7.17+m:return True
    return False

def _ice_motion(rng,stage,az,height,tick,w,cache,end):
    """World-space ballistics in pad axes, 48 Hz. The free plate inherits
    translation and yaw rate. A drag law models the wind and induced flow.
    Return position and orientation samples plus the time of contact, if any.
    """
    _,_,_,radius,_,_=ICE_BELTS[stage]
    radial=Vector((cos(az),sin(az),0))
    side=Vector((-sin(az),cos(az),0))
    local=radial*radius+Vector((0.,0.,height))
    def attached(j):
        z,R,_,_=_ice_clock(j,cache)
        return R @ local+Vector((0,0,z))
    p=attached(tick)
    v=(attached(tick+1)-attached(tick-1))*24.
    _,R,_,_=_ice_clock(tick,cache)
    kick=.51+.54*w+2.19*rng.random()**1.7+(.89 if stage==2 else 0.)
    v+=R @ (radial*kick+side*rng.uniform(-.89,.89)+Vector((0,0,rng.uniform(-.91,1.11))))
    initial=R.to_quaternion() @ Quaternion((0.,0.,1.),az+pi/2)
    axis=initial @ Vector((rng.uniform(-1.,1.),rng.uniform(-.36,.36),rng.uniform(-1.,1.))).normalized()
    spin=rng.uniform(3.2,11.1)*min(1.83,(.49/w)**.37)
    twist=rng.uniform(-3.8,3.8)
    air=Vector(PAD_WIND)+side*rng.uniform(-1.33,1.33)
    drag=9.80665/(rng.uniform(26.,40.)*min(1.08,(w/.20)**.127))**2
    margin=.39*w
    track=[]
    dt=1./48.
    for j in range(tick,end+1):
        t=j/48.
        age=(j-tick)*dt
        rise_z,R,inv,arms=_ice_clock(j,cache)
        c=inv @ (p-Vector((0.,0.,rise_z)))
        r=max(.001,math.hypot(c.x,c.y))
        h=c.z
        # Rebound off the taper and the thicker lower stages. The clearance
        # grows as the plate peels up from its tangent to the original skin.
        if h>4.:
            body=5.087-.300*max(0.,min(5.78,h-66.91))
            if 42.3<h<45.5 and min(abs(c.x),abs(c.y))<.26+margin:body=5.68
            if 72.65<h<74.7 and abs(abs(c.x)-abs(c.y))<.66+margin:body=3.93
            safe=body+margin
            if age<.50:
                safe=min(safe,radius+.003+(body+margin-radius)*(1.-math.exp(-10.*age)))
            if r<safe:
                n=R @ Vector((c.x/r,c.y/r,0))
                p+=n*(safe-r)
                v-=n*(1.16*min(0.,v.dot(n)))
                c.x*=safe/r
                c.y*=safe/r
                r=safe
        # Chips shatter against a fairing or fin, vanish inside the jet,
        # or break up on a deck obstacle. Do not cross opaque structures.
        u=(abs(c.x)+abs(c.y))*.707107
        a=abs(abs(c.x)-abs(c.y))*.707107
        hit=(4.04<h<12.26 and math.hypot(u-4.622,a)<max(.47,2.47-.241*(h-4.1))+margin)
        hit|=(4.79<h<8.73 and a<.136+margin and 6.01-margin<u<9.61+margin)
        hit|=(0.<h<4.14 and math.hypot(u-4.622,a)<max(1.10,1.921-.287*h)+margin)
        hit|=(h< -2.5 and r<6.94+margin)
        hit|=_ice_impact(p,margin,t,arms)
        if j==tick or not (j-tick)%2 or j==end or hit:
            turn=math.log1p(.19*age)/.19
            q=Quaternion(axis,spin*turn) @ initial @ Quaternion((0.,1.,0.),twist*turn)
            # Avoid sign flips at the quaternion branch cut.
            if track and q.dot(track[-1][2])<0:q.negate()
            track.append((t,tuple(p),q))
        if hit:return track,t
        # Limited downdraft at the aft end. Turbulent crossflow is strongest
        # just above the deck and entrainment decreases with radial distance.
        airflow=air.copy()
        draw=max(0.,min(1.,1.-h/36.))*max(0.,min(1.,(15.-r)/8.))
        airflow.z=-17.*draw*_ease((t+3.07)/.74)
        if p.z<11. and t>2.:
            airflow+=radial*(18.*_ease((11.-p.z)/8.)*_ease((t-2.)/1.2))
        dv=airflow-v
        accel=dv*(drag*dv.length)
        accel.z-=9.80665
        p+=v*dt+accel*(dt*dt*.5)
        v+=accel*dt
    return track,None

def _ice_keys(obj,track,death,start,finish,rate,T,scale):
    """Blender 4.5 action with sparse linear curves, including shutter tails."""
    import numpy as np
    action=bpy.data.actions.new(obj.name+'.Flight')
    def cue(t):return start+(t-T)*rate
    def curves(attr,ts,vals):
        keys=np.empty((len(ts),2),dtype=np.float32)
        keys[:,0]=ts
        # LINEAR = 1 on Blender 4.5.
        linear=np.ones(len(ts),dtype=np.int32)
        for i,column in enumerate(zip(*vals)):
            f=action.fcurves.new(data_path=attr,index=i)
            pts=f.keyframe_points
            pts.add(len(ts))
            keys[:,1]=column
            pts.foreach_set('co',keys.ravel())
            pts.foreach_set('interpolation',linear)
            f.update()
    times=[cue(t) for t,p,q in track]
    curves('location',times,[p for t,p,q in track])
    curves('rotation_quaternion',times,[q for t,p,q in track])
    on=cue(obj['release_T'])
    off=cue(death) if death is not None else float('inf')
    edge=rate/24.
    # Allow shutter tails but leave no plates hanging outside this shot.
    left,right=start-.51,finish+.51
    pulses=[start-.98,left]+[f for f in (on,on+edge,off-edge,off) if left<f<right]+[right,finish+.98]
    values=[]
    for t in pulses:
        a=max(0.,min(1.,(t-on)/edge,(off-t)/edge)) if left<=t<=right else 0.
        values.append(tuple(x*a for x in scale))
    curves('scale',pulses,values)
    obj.animation_data_create().action=action

def ice_shower(prefix='Flakes',location=(0,0,0),rotation=(0,0,0),*,
               T=-3.6,frames=(1,96),slow=1.,count=1400,seed=506):
    """Loose plates for pad shots. Align with pad39a(), never parent to
    saturn(). T = range seconds at frames[0], inclusive shot frame pair,
    slow = playback duration / real duration. Keep seed and count identical
    at cuts. count budgets the full -3.55..+13.60 s event, not this window.
    The first N particles stay the same when count grows. Sources follow the
    ranked frost breakup. Trajectories and collision envelopes are estimates.
    Returns a root with just the linked pieces whose flights overlap the shot.
    Use on top of the keyed frost_loss mask, even if the source is off screen.
    """
    import random
    start,finish=frames
    if slow<=0. or finish<start or count<0:raise ValueError('Check slow, frames and count')
    k=_Kit(prefix)
    root=k.empty('Shower',location,rotation)
    root['event_count']=count
    root['seed']=seed
    root['first_T']=T
    rate=24.*slow
    lo=T-1.01/rate
    hi=T+(finish-start+1.01)/rate
    if hi<ICE_WINDOW[0] or not count:return root
    # Simulate on a fixed grid independent of the cut and the transfer speed.
    stop=math.ceil((hi+.125)*48.)
    bank=_ice_sources()
    cache={}
    models={}
    mat=None
    for i in range(count):
        rng=random.Random(int(seed)*10000019+i)
        typ=rng.random()
        stage=0 if typ<.786 else 1 if typ<.93 else 2
        name,n,rows,r,z0,z1=ICE_BELTS[stage]
        cells,stamps=bank[stage]
        size=rng.random()
        kind=0 if size<.42 else 1 if size<.84 else 2
        w=rng.uniform(*((.024,.135),(.135,.475),(.475,.96))[kind])
        for trial in range(128):
            ix=rng.randrange(len(cells))
            row,col=divmod(int(cells[ix]),n)
            az=tau*col/n
            h=z0+(z1-z0)*row/rows
            if min(h-z0,z1-h)<.29*w+.023:continue
            # Keep the footprint clear of the fixed raceways and arm shoes.
            limit=.22+w*.54
            if stage==0 and abs(r*sin(az-radians(2.8)))<limit:continue
            if stage==1 and r*min(abs(cos(az)),abs(sin(az)))<limit:continue
            if stage==2 and (r*abs(sin(az))<limit or
                (sin(az)>0 and r*abs(cos(az))<1.41+w*.5)):continue
            break
        tick=round((float(stamps[ix])+rng.uniform(0.,.036))*48.)
        birth=tick/48.
        if birth>hi:continue
        track,death=_ice_motion(rng,stage,az,h,tick,w,cache,stop)
        if death is not None and (death<lo or death-birth<.13):continue
        track=[v for v in track if lo-.05<=v[0]<=hi+.05]
        if len(track)<2:continue
        variant=kind*6+rng.randrange(6)
        if mat is None:mat=rime(prefix)
        base=(.078,.29,.745)[kind]
        depth=(.007,.011,.016)[kind]
        if variant not in models:
            ob=frost_plate(prefix+'.P%02d'%variant,seed=538+variant,
                           size=(base,base*.61,depth),material=mat)
            models[variant]=ob.data
        else:ob=k._obj('Chip',models[variant],(0,0,0),(0,0,0),None)
        ob.name=k._name('Chip%05d'%i)
        ob.parent=root
        ob.rotation_mode='QUATERNION'
        ob['release_T']=birth
        ob['tank']=name
        ob['mask_vertex']=int(cells[ix])
        scales=(w/base,w/base*rng.uniform(.645,1.478),rng.uniform(.71,1.19))
        _ice_keys(ob,track,death,start,finish,rate,T,scales)
    return root

# Incandescent particles from the igniters and deck water drops. Only the
# ballistic, resolved component. All spray mist, steam, soot and hot gas
# should come from launch_gas(). Particle counts are optical estimates.
def _specks(k,root,emit,frames,T,slow):
    a,b=frames
    if b<a or slow<=0: raise ValueError('Check frames and slow')
    rate=24.*slow
    lo=T-1./rate
    hi=T+(b+1-a)/rate
    g=Vector((0.,0.,-9.80665))
    for birth,p,v,drag,lifetime,r,mat,stop in emit:
        if birth>hi or birth+lifetime<lo: continue
        # Exact trajectory with linear drag and gravity. The first contact
        # ends a track. Key paired subframes for a clean photographic streak.
        end=birth+lifetime
        track=[]
        terminal=g/drag
        for j in range(math.ceil(lifetime*120.)+1):
            dt=min(j/120.,lifetime)
            pos=p+terminal*dt+(v-terminal)*(-math.expm1(-dt*drag)/drag)
            hit=stop(pos)
            if hit: end=birth+dt
            if j%2==0 or hit or dt>=lifetime:
                track.append((birth+dt,tuple(pos),Quaternion()))
            if hit: break
        if end-birth<.064 or end<lo: continue
        o=k.ball('Particle',track[0][1],1.,mat,root,n=8)
        o.rotation_mode='QUATERNION'
        o['release_T']=birth
        _ice_keys(o,track,end,a,b,rate,T,(r,r,r))
    return root

def igniters(prefix='Lightoff',location=(0,0,0),rotation=(0,0,0),*,
             T=-8.90,frames=(1,48),slow=1.,seed=506):
    """B. Hot flecks from the two extension igniters in each F-1, then a
    shorter scattering of embers in the first flow. Use the shot clock and
    a moving shutter. Positions, durations and velocities reconstructed.
    """
    import random
    r=random.Random(seed+703)
    k=_Kit(prefix)
    root=k.empty('Sparks',location,rotation)
    metals=[]
    for tag,c,e in (('Hot','FFD578',137.),('Amber','FF961E',81.),('Cinder','FF7211',38.)):
        m=k.mat(tag,c)
        m.cycles.emission_sampling='NONE'
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Emission Color'].default_value=_rgba(c)
        bs.inputs['Emission Strength'].default_value=e
        metals.append(m)
    def stop(pos):
        if pos.z<PAD_Z and max(abs(pos.x),abs(pos.y))>PAD_WELL*.5-.034:return True
        if pos.z>.181:
            return any((pos.x-x)**2+(pos.y-y)**2<1.815**2 for x,y in SV_F1_XY)
        return pos.z<PAD_BASE
    def emit():
        for i,(x,y) in enumerate(SV_F1_XY):
            for j in range(214):
                pyro=j<88
                a=(i*.5+.07+j%2)*pi if pyro else r.random()*tau
                d=1.62 if pyro else r.uniform(1.78,1.906)
                p=Vector((x+cos(a)*d,y+sin(a)*d,.18 if pyro else -.18))
                b=a+pi+r.uniform(-1.01,1.01) if pyro else a+r.uniform(-.85,.85)
                side=r.uniform(3.,15.) if pyro else r.uniform(2.,12.)
                z=r.uniform(-21.,-5.) if pyro else r.uniform(4.,32.)
                t=-8.9+r.uniform(.006,.215) if pyro else F1_GLOW[i]+r.uniform(.03,1.69)
                v=Vector((cos(b)*side,sin(b)*side,z))
                radius=r.uniform(.0027,.0102)
                yield (t,p,v,r.uniform(1.,4.6),r.uniform(.13,.48),radius,r.choice(metals),stop)
    return _specks(k,root,emit(),frames,T,slow)

def deck_drops(prefix='Rain',location=(0,0,0),rotation=(0,0,0),*,
               T=2.,frames=(1,48),slow=1.,seed=506,rate=40):
    """C. Resolved beads in the first metres from the 29 quench openings.
    Use with the 'steam' simulation in deck close-ups. Their rate is per
    head per real second. The seed belongs to the head and second, so cuts
    preserve trajectories. Each bead is an instance of the same mesh.
    """
    import random
    k=_Kit(prefix)
    root=k.empty('Drops',location,rotation)
    m=k.mat('Water','E9F4FF',rough=.069)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Transmission Weight'].default_value=.955
    p.inputs['IOR'].default_value=1.333
    def stop(pos):
        return (pos.z<PAD_Z or math.hypot(pos.x,pos.y)<7.02)
    def emit():
        end=math.ceil(T+(frames[1]+1-frames[0])/(24.*slow))
        for s in range(max(2,math.floor(T-.72)),end):
            for i,(x,y,z) in enumerate(ML_NOZZLES):
                r=random.Random((seed*10000+s)*31+i)
                inward=Vector((-x,-y,0.)).normalized()
                for j in range(rate):
                    t=s+r.random()
                    if t<2.012: continue
                    p=Vector((x,y,z+.011))
                    speed=r.uniform(14.,27.)*_ease((t-2.)/.28)
                    v=(inward+Vector((r.uniform(-.11,.11),r.uniform(-.11,.11),r.uniform(.06,.42))))*speed
                    if speed<1.: continue
                    yield (t,p,v,r.uniform(1.,2.48),r.uniform(.29,.58),r.uniform(.002,.0078),m,stop)
    return _specks(k,root,emit(),frames,T,slow)

# Atmosphere seen by a long lens, then directly from above. Same clock for
# daylight, tracking and the aft camera. No lights fixed to a camera.
TRACKING_BLUE=(.012,.032,.108)
AFT_BRACKET=(-4.13,0.,45.93)
AFT_VIEW=(.098,-.084,-1.)
AFT_LENS=28.5
AFT_SLOW=5./3.

def flight_sky(prefix='Air',location=(0,0,0),rotation=(0,0,0),*,T=30.,onboard=False,scene=None):
    """One morning daylight rig with a camera-only change in sightline.
    D & E tracking, then E onboard=True above the atmosphere with atlantic().
    Do not stack morning() on top. Key set_flight_sky() like set_stack().
    """
    sc=scene or bpy.context.scene
    root=morning(prefix,location,rotation,scene=sc)
    nt=sc.world.node_tree
    photo=next(n for n in nt.nodes if n.type=='BACKGROUND' and n.name!='Background')
    photo.name='Photographic'
    mix=nt.nodes.new('ShaderNodeMixRGB'); mix.name='Sightline'
    mix.inputs[2].default_value=(*TRACKING_BLUE,1.)
    nt.links.new(photo.inputs[0].links[0].from_socket,mix.inputs[1])
    nt.links.new(mix.outputs[0],photo.inputs[0])
    root['world']=sc.world
    root['onboard']=bool(onboard)
    root['sun']=next(o for o in root.children if o.type=='LIGHT')
    return set_flight_sky(root,T)

def set_flight_sky(root,T,frame=None):
    """Keep the Sun in ENU. The optical sky never adds light above the air."""
    nt=root['world'].node_tree
    s=root['sun']
    def keyed(ob,path,value):
        setattr(ob,path,value)
        if frame is not None: ob.keyframe_insert(data_path=path,frame=frame)
    frac=_ease(T/159.)
    az,el=(radians(a+(b-a)*frac) for a,b in zip(PAD_SUN,HIGH_SUN))
    direct=Vector((sin(az)*cos(el),cos(az)*cos(el),sin(el)))
    keyed(s,'rotation_quaternion',(-direct).to_track_quat('-Z','Y'))
    high=_ease((T-49.)/62.)
    keyed(s.data,'energy',2.75+.94*high)
    keyed(s.data,'color',(1.,.877+.057*high,.735+.118*high))
    # Near ground retain the photographic veil. For tracking in thin air
    # retain a small amount of ocean bounce without an ambient star field.
    above=root['onboard']
    keyed(nt.nodes['Background'].inputs[1],'default_value',0. if above else .415-.378*high)
    keyed(nt.nodes['Photographic'].inputs[1],'default_value',0. if above else 1.)
    keyed(nt.nodes['Sightline'].inputs[0],'default_value',_ease((T-32.)/72.))
    return root

def atlantic(prefix='Sea',location=(0,0,0),rotation=(0,0,0),*,T=192.3,segments=512):
    """True curvature and maps under E's aft set. Near T=192.30 the origin is
    about 91.2 km above the ocean. Use clip_end=1e9 and flight_sky(onboard=True).
    Key set_atlantic() on the same T as the vehicle. Based on kit.sky.earth,
    with a regional cloud layer. Ranges, cloud patterns and winds estimated.
    """
    import sys
    import sky
    k=_Kit(prefix)
    rig=k.empty('Atlantic',location,rotation)
    pivot=k.empty('Ground track',parent=rig)
    rig['centre']=pivot
    la,lo=map(radians,(29.05,-78.95))
    up=Vector((cos(la)*cos(lo),cos(la)*sin(lo),sin(la)))
    north=Vector((-sin(la)*cos(lo),-sin(la)*sin(lo),cos(la)))
    # Earth coordinates viewed from outside. East, north, up at nadir.
    mat=Matrix((north.cross(up),north,up))
    def layer(name,h):
        mesh=sky._sphere(k._name(name),EARTH_R+h,segments,segments//2)
        m=bpy.data.materials.new(k._name(name))
        mesh.materials.append(m)
        o=k._obj(name,mesh,(0,0,0),mat.to_quaternion(),pivot)
        m.use_nodes=True
        m.node_tree.nodes.clear()
        t=sky._T(m.node_tree,k._name(name))
        return o,t,sky._globe_vector(t),t.new('ShaderNodeOutputMaterial').inputs[0]
    def photo(name,colour):
        path=__import__('os').environ['C2V_ASSETS']+'/space/earth_'+name+'_8k.'+('png' if name=='water' else 'jpg')
        im=bpy.data.images.load(path,check_existing=False)
        im.name=k._name(name)
        if not colour: im.colorspace_settings.name='Non-Color'
        im.pack()
        return im
    def sample(t,im,d):
        n=t.new('ShaderNodeTexEnvironment')
        n.image=im
        t.link(d,n.inputs[0])
        return n.outputs[0]
    day=photo('day',True)
    sea=photo('water',False)
    cloud=photo('clouds',False)
    surface,t,g,out=layer('Blue water',0.)
    pb=t.new('ShaderNodeBsdfPrincipled')
    coast=sample(t,sea,g)
    color=sample(t,day,g)
    # The coastal shallows are lighter than the open Atlantic.
    ocean=t.mix(t.ramp(color,.01,.09),(.002,.019,.055),(.006,.033,.080))
    tint=t.vmath('MULTIPLY',color,t.vec((.38,.53,.78)))
    channels=t.sep(color)
    offshore=t.math('SUBTRACT',channels[2],channels[0])
    water=t.math('MAXIMUM',coast,t.ramp(offshore,.005,.041))
    tone=t.mix(water,tint,ocean)
    t.link(tone,pb.inputs['Base Color'])
    t.link(t.ramp(water,.3,.8,.87,.38),pb.inputs['Roughness'])
    t.link(pb.outputs[0],out)
    air,t,g,out=layer('Trade clouds',4270.)
    rig['clouds']=air
    air.rotation_mode='XYZ'
    rig['base']=tuple(air.rotation_euler)
    # The map encodes large-scale cover. Resample patches of the same CC0
    # field at two finer scales for broken cloud streets seen near the limb.
    def patch(scale,dx,dy):
        local=t.vmath('SUBTRACT',g,t.vec((up[0],-up[1],up[2])))
        northward=t.vmath('DOT_PRODUCT',local,t.vec((north.x,-north.y,north.z)))
        east=north.cross(up)
        eastward=t.vmath('DOT_PRODUCT',local,t.vec((east.x,-east.y,east.z)))
        v=t.xyz(t.math('MULTIPLY_ADD',eastward,scale/tau,dx),
                t.math('MULTIPLY_ADD',northward,scale/pi,dy),0.)
        n=t.new('ShaderNodeTexImage')
        n.image=cloud
        t.link(v,n.inputs[0])
        return n.outputs[0]
    broad=sample(t,cloud,g)
    cells=patch(8.,.338,.607)
    small=patch(36.,.472,.605)
    value=t.math('MULTIPLY_ADD',cells,.45,t.math('MULTIPLY',small,.534))
    value=t.math('MULTIPLY_ADD',broad,.35,value)
    alpha=t.math('ADD',t.ramp(value,.226,.735,0.,.91),t.ramp(broad,.016,.73,.006,.095),clamp=True)
    pb=t.new('ShaderNodeBsdfPrincipled')
    pb.inputs['Roughness'].default_value=1.
    pb.inputs['Specular IOR Level'].default_value=0.
    t.link(alpha,pb.inputs['Alpha'])
    t.link(t.mix(t.ramp(small,.16,.92),(.48,.56,.71),(.95,.96,.98)),pb.inputs[0])
    t.link(pb.outputs[0],out)
    limb,t,g,out=layer('Atmosphere',60000.)
    limb.visible_shadow=False
    # A view-dependent spherical atmosphere. Distance b from centre to ray
    # determines path length. Above the limb thin exponentially with height.
    geo=t.new('ShaderNodeNewGeometry')
    b=t.vmath('LENGTH',t.vmath('CROSS_PRODUCT',geo.outputs['Normal'],geo.outputs['Incoming']))
    b=t.math('MULTIPLY',b,EARTH_R+60000.)
    h=t.math('MAXIMUM',t.math('SUBTRACT',b,EARTH_R),0.)
    escape=t.math('EXPONENT',t.math('DIVIDE',h,-8850.))
    cosine=t.math('SQRT',t.math('MAXIMUM',0.,t.math('SUBTRACT',1.,
                  t.math('POWER',t.math('DIVIDE',b,EARTH_R),2.))))
    depth=t.math('DIVIDE',.021,t.math('ADD',cosine,.044))
    scatter=t.math('MULTIPLY',depth,escape)
    rays=t.new('ShaderNodeLightPath')
    seen=t.math('ADD',rays.outputs['Is Camera Ray'],rays.outputs['Is Glossy Ray'])
    front=t.math('SUBTRACT',1.,geo.outputs['Backfacing'])
    level=t.math('MULTIPLY',scatter,t.math('MULTIPLY',front,seen))
    em=t.new('ShaderNodeEmission')
    t.link(t.mix(t.ramp(h,0.,28700.),(.19,.455,.88),(.053,.189,.70)),em.inputs[0])
    t.link(t.math('MULTIPLY',level,1.02),em.inputs[1])
    tr=t.new('ShaderNodeBsdfTransparent')
    add=t.new('ShaderNodeAddShader')
    t.link(tr.outputs[0],add.inputs[0]); t.link(em.outputs[0],add.inputs[1])
    t.link(add.outputs[0],out)
    return set_atlantic(rig,T)

def set_atlantic(root,T,frame=None):
    """Kinematic continuation of the flown path near S-IC and skirt release.
    T=162.3 to 196.0. Rotation carries the ground and retains ENU orientation.
    """
    pivot=root['centre']
    dt=T-192.30
    elevation=_interp(TRACK,T,True)
    run=_interp(tuple((p[0],p[3],p[4]) for p in TRACK),T,True)-167100.
    pivot.location.z=-EARTH_R-elevation
    beta=radians(BEARING)
    pivot.rotation_mode='AXIS_ANGLE'
    pivot.rotation_axis_angle=(run/EARTH_R,cos(beta),-sin(beta),0.)
    cloud=root['clouds']
    cloud.rotation_euler.z=root['base'][2]+dt*8./EARTH_R
    if frame is not None:
        pivot.keyframe_insert('location',frame=frame)
        pivot.keyframe_insert('rotation_axis_angle',frame=frame)
        cloud.keyframe_insert('rotation_euler',frame=frame)
    return root

def aft_camera(prefix='Aft',location=AFT_BRACKET,rotation=(0,0,0),*,stack=None,lens=AFT_LENS):
    """Fixed analogue, local S-II coordinates. Use stack= with set_stack(...,
    flight=True) and the attitude hold. rotation is additional XYZ offset in
    the sighting frame. Returns the camera. Does not switch the active view.
    """
    k=_Kit(prefix)
    cam=bpy.data.cameras.new(k._name('Engineering'))
    cam.sensor_fit='HORIZONTAL'; cam.sensor_width=36.; cam.lens=lens
    cam.clip_start=.032; cam.clip_end=1e9
    view=Vector(AFT_VIEW).normalized()
    zenith=Euler(attitude(192.3)).to_matrix().transposed() @ Vector((0.,0.,1.))
    right=view.cross(zenith).normalized()
    up=right.cross(view)
    basis=Matrix((right,up,-view)).transposed()
    return k._obj('Camera',cam,location,(basis @ Euler(rotation).to_matrix()).to_quaternion(),stack)

def _spindle(k,rig,gas):
    """Thin column behind S-II through the long lens. Near-vacuum fan.
    Through ignition the pressure boundary scatters more than the interior.
    The line of sight through that layer increases near the limb of the jet.
    """
    a=14.
    length=460.
    plume=gas.fan(k._name('Expansion'),(0.,0.,42.),length=length,
                        half_angle_deg=a, diameter=8.,brightness=.077,
                        color=(.42,.7,1.),heart=(.68,.87,1.),streaks=0.)
    plume.parent=rig
    rig['Spindle']=plume
    plume.visible_shadow=False
    plume.visible_diffuse=False
    _control_emission(plume)
    mat=plume.data.materials[0]
    mat.cycles.volume_step_rate=4.
    nt=mat.node_tree
    # The kit's fan has a parabolic radial profile prof=(1-q*q)^2.
    # Thin luminous interface at q~.82. Retain the inverse-square thinning
    # and far fade of that fan. The apparent edge comes from integrating it.
    N,L=nt.nodes.new,nt.links.new
    def m(op,x,y):
        n=N('ShaderNodeMath')
        n.operation=op
        for i,c in enumerate((x,y)):
            if isinstance(c,float):n.inputs[i].default_value=c
            else:L(c,n.inputs[i])
        return n.outputs[0]
    x,y,z=next(n for n in nt.nodes if n.type=='SEPXYZ').outputs
    d=m('MULTIPLY',z,-1.)
    r2=m('ADD',m('MULTIPLY',x,x),m('MULTIPLY',y,y))
    flare=m('MULTIPLY',d,math.tan(radians(a)))
    w=m('ADD',4.,m('DIVIDE',flare,m('ADD',1.,m('MULTIPLY',d,.0027))))
    q2=m('DIVIDE',r2,m('MULTIPLY',w,w))
    delta=m('SUBTRACT',q2,.73)
    line=m('POWER',math.e,m('MULTIPLY',-85.,m('MULTIPLY',delta,delta)))
    edge=m('ADD',.15,m('MULTIPLY',line,21.))
    scale=m('POWER',m('DIVIDE',w,4.),.68)
    p=nt.nodes['Thrust'].inputs[0]
    L(m('MULTIPLY',p.links[0].from_socket,m('MULTIPLY',scale,edge)),p)

def staging(prefix='Stage',location=(0,0,0),rotation=(0,0,0),*,stack=None,T=162.,solids=True):
    """Short-lived solid jets above the sensible air and almost invisible
    hydrogen exhaust. Pass solids=False for flights after ullage burnout.
    Use set_staging for all keys. The root shares saturn's datum, not the
    pivot of the moving S-IC part. One sky and one exposure throughout.
    """
    k=_Kit(prefix)
    rig=k.empty('Plumes',location,rotation,stack)
    gas=_gas()
    def jet(name,p,d,h,a,D,power,color):
        o=gas.fan(k._name(name),p,d,length=h,half_angle_deg=a,diameter=D,
                  brightness=power,color=color,streaks=0.)
        _control_emission(o)
        o.data.materials[0].cycles.volume_step_rate=12.
        o.visible_shadow=False
        o.visible_diffuse=False
        o.parent=rig
        rig[name]=o
    if solids:
        # Radiance of the merged, unresolved jet fronts around the gap.
        _base_heat(k,rig,tint=(.96,.978,1.,1.),strength=.10)
        rig['Bloom'].location.z=42.656
        rig['Bloom'].data.materials[0].name=k._name('Solid exhaust')
        for i in range(4):
            a=i*pi/2+pi/4
            x,y=cos(a),sin(a)
            for j,side in enumerate((-.32,.32)):
                p=(5.586*x-side*y,5.586*y+side*x,10.245)
                b=a+side*.85
                jet('Retro'+str(2*i+j),p,((1.12+j*.33)*cos(b),(1.12+j*.33)*sin(b),1.),
                    (172. if j else 154.),21.,.212,495.,(1.,.955,.874))
            a=i*pi/2
            x,y=cos(a),sin(a)
            jet('Ullage'+str(i),(5.607*x,5.607*y,42.717),(.17633*x,.17633*y,-1.),
                132.,25.,.304,13.,(.78,.875,1.))
    _spindle(k,rig,gas)
    for i,(x,y) in enumerate(SV_II_J2_XY):
        jet('Hydrogen'+str(i),(x,y,SV_II_J2_Z),(0.,0.,-1.),2.14,33.,1.96,.053,(.254,.563,1.))
        # Faint cool light returned inside the skirt and at the nozzle rims.
        data=bpy.data.lights.new(k._name('Throat'),'POINT')
        data.color=(.405,.681,1.)
        data.shadow_soft_size=.64
        data.use_custom_distance=True; data.cutoff_distance=7.
        rig['Return'+str(i)]=k._obj('Return',data,(x,y,SV_II_J2_Z-.67),(0.,0.,0.),rig)
    return set_staging(rig,T)

def set_staging(root,T,frame=None):
    """Retro duration 0.55 s plus a dispersing front. The second stage is
    already at full burn before the empty skirt comes off half a minute later.
    """
    def gate(ob,absent):
        # Skip integration well outside the visible fade interval.
        ob.hide_render=absent
        if frame is not None: ob.keyframe_insert('hide_render',frame=frame)
    d=T-162.30
    if 'Retro0' in root:
        gap,_=stage_gaps(T)
        strength=_ease((d+.018)/.115)*(1.-_ease((d-.508)/.409))
        reach=.046+_ease((d+.017)/.248)*(.93+.25*_ease((d-.36)/.5))
        merged=root['Bloom']
        merged.scale=(88.*reach,88.*reach,68.*reach)
        merged.location.z=42.656+max(0.,d-.56)*47.
        if frame is not None:
            merged.keyframe_insert('scale',frame=frame)
            merged.keyframe_insert('location',frame=frame)
        _power(merged,strength,frame)
        gate(merged,d<-.051 or d>1.03)
        for i in range(8):
            o=root['Retro'+str(i)]
            o.location.z=10.245-gap+max(0.,d-.556)*195.
            o.scale=(reach,reach,reach)
            if frame is not None:
                o.keyframe_insert('location',frame=frame)
                o.keyframe_insert('scale',frame=frame)
            _power(o,strength,frame)
            gate(o,d<-.051 or d>1.03)
        for i in range(4):
            gate(root['Ullage'+str(i)],T<162.01 or T>166.24)
            _power(root['Ullage'+str(i)],_ease((d+.2)/.14)*(1.-_ease((T-165.98)/.21)),frame)
    wake=root['Spindle']
    # As the ullage jets expire, the spindle resolves. It fades in the
    # thinner air, leaving the nearly invisible blue at the five throats.
    brightness=_ease((T-163.)/.96)*(1.-.998*_ease((T-169.)/15.))
    gate(wake,T<162.94)
    _power(wake,brightness,frame)
    burn=.13*_ease((T-163.)/.62)+.87*_ease((T-163.51)/2.69)
    for i in range(5):
        gate(root['Hydrogen'+str(i)],T<162.90)
        _power(root['Hydrogen'+str(i)],burn,frame)
        light=root['Return'+str(i)].data
        light.energy=15.*burn
        if frame is not None: light.keyframe_insert('energy',frame=frame)
    return root

def film_print(prefix='Print',*,scene=None,engineering=False,glare=1.,air_m=0.):
    """Final CPU lens pass. Use once on the finished scene with no other
    lens pass. Returns the glare node for fine exposure trims. No baked-in
    words or aspect change. Use engineering=True for the bolted cameras.
    For long lenses aimed across the pad, pass air_m as the optical path
    at low altitude. Assumes the subject is all at one distance. Leave at
    zero if using true haze, onboard or for a clear high-altitude lens.
    """
    import sys
    import filmlook
    sc=scene or bpy.context.scene
    sc.render.compositor_device='CPU'
    old=set(sc.node_tree.nodes) if sc.node_tree else set()
    tex=set(bpy.data.textures)
    nt,out,src=filmlook._tree(sc)
    if air_m>0.:
        # 5 percent contrast at the reported 15.9 km visibility. A mild
        # long-lens grade holds detail at the negative's dark end. Long
        # filtered sightlines retain the separate camera background.
        veil=nt.nodes.new('CompositorNodeMixRGB')
        veil.label='Low altitude scattering'
        veil.location=(out.location.x,220.)
        veil.inputs[0].default_value=min(.203,.68*(1.-math.exp(-3.*air_m/15900.)))
        veil.inputs[2].default_value=(.174,.234,.315,1.)
        nt.links.new(src,veil.inputs[1])
        src=veil.outputs[0]
        out.location.x+=270.
    node=nt.nodes.new('CompositorNodeGlare')
    node.name=prefix+'.Veil'
    node.location=(out.location.x,220.)
    node.glare_type='FOG_GLOW'; node.quality='HIGH'
    for n,x in (('Threshold',1.7),('Smoothness',.48),('Size',.30),
                ('Strength',(.228 if engineering else .136)*glare),('Clamp',True),
                ('Maximum',39.),('Tint',(1.,.79,.477,1.)),('Saturation',.81)):
        node.inputs[n].default_value=x
    nt.links.new(src,node.inputs['Image'])
    nt.links.new(node.outputs['Image'],out.inputs[0])
    out.location.x+=270.
    filmlook.lens(sc,grain=.037 if engineering else .027,grain_size=1.42,chroma=.185,
                  halation=.043*glare,chromatic=.003,distortion=-.003,vignette=.088)
    for n in nt.nodes:
        if n not in old and n!=node:
            if n.type=='GLARE':
                n.inputs['Clamp'].default_value=True
                n.inputs['Maximum'].default_value=48.
                n.inputs['Threshold'].default_value=1.37
            n.name=prefix+'.'+n.name
    for name in set(bpy.data.textures)-tex: name.name=prefix+'.'+name.name
    return node
