"""The Eagle Has Landed • shared construction library • Blender 4.5
One unit = one metre. Right-handed. Rotation arguments use local XYZ radians.
Import is inert. Call a factory with a short unique prefix. It links to the
active collection and returns its root. All children use local coordinates.
Key the named pivots or parent the root. No handlers, drivers or saved scripts.

Public constructors by scene. See each docstring for dimensions and pivots.
 A B   pad39a, cape, saturn(location=PAD_STACK), rime, frost_plate
 B C   f1_plume, saturn (SIC, Ring, SII, SIVB, SLA, CSM, LES)
 C D   earth, saturn(parts=('SIVB','SLA','CSM'), payload=True) for D
 D E F columbia, columbia_window, eagle, earth, moon
 G I J eagle, kapton, lm_cabin, lm_window, dsky, set_dsky, iva_suit,
       iva_glove, nasa_patch, mission_patch, us_flag
 H     us_flag (planar art, height in metres)
 I J   tranquility, regolith, dust_sheet, earth, HANDOFF_POS, HANDOFF_ROT,
       RIGHT_EYE, RIGHT_AIM, RIGHT_HFOV, REST_POS, REST_ROT, key_touchdown

All builds use independent materials per prefix. Assets reference only
the supplied local planet and PBR maps. Save with packed images on the farm.
Animated material controls use scene frames. The calling shot supplies
camera, lighting, key poses, exposure, ground motion and story timing.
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
             covered=False, deployed=True, probe=True):
    """CSM exterior. Origin at aft rim, +Z toward nose, side hatch at -Y.
    From nose with +Y up, umbilical above, HGA upper left. Empty 'HGA'
    rotates in local X from 0 (stowed) to -pi/2 (deployed). 'DishHead'
    gimbals independently. 'Probe' translates down its local Z on capture.
    Docked use probe=False and align Z=6.970 to the LM mating plane.
    covered=True includes the BPC, folding antenna, no probe or EVA light.
    The white 'BPC' is separable. Swap to uncovered state at LES jettison
    for the deployed probe and floodlight. For through-window
    inserts use columbia_window() separately in cabin coordinates.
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
        _csm_shell(k,'Boost protection',[(1.987,4.545),(1.995,4.698),(1.976,4.804),
                   (1.03,6.30),(.612,7.091),(.551,7.455),(.433,7.506)],cover,bpc,160)
        cyl('Nose plug',(0,0,7.497),.433,.018,cover,bpc,n=96)
        band('BPC hem',4.60,1.997,.017,dullwhite,bpc)
        band('Break line',6.30,1.031,.012,gasket,bpc)
        for i in range(8):
            a=(i+.5)*tau/8
            rod('Panel seam',radial(a,1.986,4.806),radial(a,1.033,6.294),.026,dullwhite,bpc)
        for a in (-1.117,-.559,0,.559,1.117):
            z=5.525 if abs(a)>.9 else 5.795
            support=k.empty('BPC glazing',radial(a,1.985-.632*(z-4.804),z),(-.564,0,a),bpc)
            if a==0:
                side_disk('Hatch seal',support,0,0,.015,.164,dullwhite)
                side_disk('Hatch glass',support,0,0,.022,.115,glass)
            else:
                rect('Cover pad',(0,-.009,0),(.371,.027,.384),dullwhite,support,bevel=.009)
                rect('Pane',(0,-.026,0),(.324,.012,.337),
                     glass if a==-1.117 else cover,support,bevel=.005)
    return root


def columbia_window(prefix='Hatch',location=(0,0,0),rotation=(0,0,0)):
    """CSM-107 side hatch insert for an interior set. Ø230 mm clear.
    Face +Y from the cabin with +Z up. Three thin reflective interfaces
    pass the view straight through with no displacement. Toggle 'Pane'
    objects to isolate ghosts. Keep 0.20 to 0.50 m of working distance.
    The bezel and fittings are period approximations for this insert.
    """
    k=_Kit(prefix)
    root=k.empty('Root',location,rotation)
    n=128
    metal=k.mat('Satin aluminium','A4A8A5',.86,.34,noise=219,bump=.000047)
    polish=k.mat('Turned sockets',DURAL,.92,.19,noise=325,bump=.000018)
    rubber=k.mat('Neoprene','252628',.04,.64,noise=305,bump=.000081)
    paint=k.mat('Hatch enamel','6F7979',.28,.41,noise=226,bump=.000068)
    olive=k.mat('Door backing','45494A',.36,.46,noise=178,bump=.000090)
    felt=k.mat('Light trap','17191E',0,.91,noise=286,bump=.000092)
    bronze=k.mat('Heater trace','A77443',.65,.35,noise=238,bump=.000023)
    enamel=k.mat('Keeper stripe',PORCELAIN,.15,.39)
    pane=k.mat('Fused silica','D0DAF2',1,.055)
    nd=pane.node_tree.nodes
    lk=pane.node_tree.links.new
    path=nd.new('ShaderNodeMixShader')
    path.location=(386,212)
    air=nd.new('ShaderNodeBsdfTransparent')
    air.location=(33,430)
    air.inputs[0].default_value=(.992,.995,.998,1)
    fresnel=nd.new('ShaderNodeFresnel')
    fresnel.location=(-130,663)
    fresnel.inputs[0].default_value=1.33
    lk(fresnel.outputs[0],path.inputs[0])
    lk(air.outputs[0],path.inputs[1])
    lk(nd.get('Principled BSDF').outputs[0],path.inputs[2])
    output=nd.get('Material Output')
    output.location=(660,240)
    lk(path.outputs[0],output.inputs[0])
    def ring(name,profile,mat):
        piece=_csm_shell(k,name,profile,mat,root,n)
        piece.rotation_euler.x=pi/2
        return piece
    def point(r,a,d):
        return (r*cos(a),-d,r*sin(a))
    # Rectangular door cut to a true circular aperture.
    outside=[]
    inside=[]
    for i in range(n):
        a=tau*i/n
        outside.append(point(min(.46/max(.00001,abs(cos(a))),.47/max(.00001,abs(sin(a)))),a,.026))
        inside.append(point(.166,a,.026))
    k.mesh('Door',inside+outside,[(i,i+n,n+(i+1)%n,(i+1)%n) for i in range(n)],paint,root)
    ring('Deep reveal',[(.171,.026),(.171,.042),(.169,.045),(.136,.046),
                        (.121,.029),(.116,-.044),(.172,-.054)],olive)
    ring('Extrusion',[(.180,.024),(.181,.044),(.178,.048),(.163,.048),
                      (.157,.052),(.152,.052),(.151,.048),(.146,.048)],metal)
    ring('Finger rub',[(.18,.045),(.179,.047),(.176,.0484)],polish)
    ring('Pressure seal',[(.169,.050),(.166,.054),(.165,.058),(.158,.059),
                         (.156,.054),(.151,.053)],rubber)
    ring('Retainer',[(.155,.051),(.154,.061),(.151,.067),(.149,.068),
                     (.135,.068),(.131,.066),(.127,.058),(.126,.052)],paint)
    ring('Bare lip',[(.132,.065),(.130,.066),(.129,.063)],polish)
    ring('Inner baffle',[(.129,.057),(.123,.056),(.115,.041),(.115,.038),(.126,.024)],felt)
    for i,y in enumerate((-.031,0.,.039)):
        d=-y
        vertices=[point(.118,j*tau/n,d) for j in range(n)]
        k.mesh('Pane %d'%(i+1),vertices,[tuple(range(n))],pane,root)
        ring('Rubber land',[(.121,d+.008),(.116,d+.007),(.115,d+.004),
                           (.115,d-.004),(.121,d-.007)],rubber)
        ring('Trace',[(.1157,d+.0054),(.115,d+.0047),(.1149,d+.0035)],bronze)
    for i in range(24):
        a=tau*(i+.5)/24
        for label,r,d,h,m,seg in (('Recess',.0057,.068,.00065,rubber,24),
                                   ('Bolt',.0049,.0688,.00125,metal,24),
                                   ('Socket',.00265,.06943,.00033,felt,6)):
            k.cyl(label,point(.142,a,d),r,h,m,root,(pi/2,a,0),n=seg,bevel=.00006)
    # Slightly broken burnishing at the pressure ring.
    for i in range(9):
        a=tau*(i+.17)/9
        for j in range(3):
            arc=[point(.138-.0003*j,a+.0038*t+.007*j,.06805) for t in range(11+i)]
            k.tube('Burnish',arc,.000058+(.000043 if i%2 else 0),metal,root)
    for i in range(12):
        a=tau*(i+.5)/12
        k.cyl('Heel',point(.171,a,.049),.004,.003,polish,root,(pi/2,a,0),n=8,bevel=.00048)
    for s in (-1,1):
        k.box('Stiffener',(s*.237,-.039,-.02),(.036,.044,.735),olive,root,bevel=.007)
        k.box('Rib',(s*.235,-.063,-.012),(.024,.01,.703),paint,root,bevel=.004)
        for j in range(7):
            k.cyl('Fastener',(s*.234,-.069,j*.095-.29),.008,.007,metal,root,(pi/2,0,0),n=6,bevel=.001)
    # Keeper and thumb turn. Scuffs follow the hand's arc.
    boss=k.empty('Thumb turn',(.15,-.038,-.135),parent=root)
    for r,d,h,m in ((.031,.004,.033,olive),(.026,.023,.009,metal),
                     (.019,.029,.005,rubber),(.015,.036,.019,polish)):
        k.cyl('Pivot',(0,-d,0),r,h,m,boss,(pi/2,0,0),n=48,bevel=.0015)
    k.box('Keeper',(0,-.046,0),(.079,.018,.021),paint,boss,(0,-.28,0),bevel=.003)
    k.box('Witness',(.024,-.055,.0068),(.006,.001,.018),enamel,boss,(0,-.28,0),bevel=.00025)
    for j in range(7):
        pts=[point(.034+j*.00084,-.29-j*.075+t*.043,-.0117) for t in range(11+j)]
        k.tube('Fine wear',pts,.00010+j*.000008,metal,boss)
    for s in (-1,1):
        k.box('Clamp',(s*.129,-.048,.145),(.044,.041,.028),metal,root,bevel=.004)
        k.cyl('Clamp boss',(s*.129,-.073,.145),.011,.012,rubber,root,(pi/2,0,0),n=16,bevel=.001)
        k.cyl('Head',(s*.129,-.080,.145),.008,.009,polish,root,(pi/2,0,0),n=6,bevel=.001)
    return root


# LM-5. +Z up, -Y through ladder and hatch. Facing it from outside,
# -X (left of frame) is Aldrin, +X Armstrong. Units in metres.
LM_HEIGHT, LM_SPAN, LM_WIDTH, LM_DECK_Z = 6.985, 9.45, 4.29, 3.23
LM_DOCK_Z, LM_DOCK_BORE, LM_FLOOR_Z = 6.44, .812, 3.56
LM_EYE = (.56,-1.49,5.18)       # Armstrong. Reflect in X for Aldrin.
LM_WINDOW = ((.48,-2.03,5.28),(.48,-1.69,4.74),(1.02,-1.69,5.09))
LM_HATCH = (0,-1.93,4.025)
LM_PAD_R, LM_PAD_D, LM_PROBE, LM_BELL_D = 4.242, .94, 1.70, 1.50
LM_HINGE = (0,-3.061,2.874)     # each leg in a local front-facing frame

LM_PROBE_STOW=175.0
LM_RADAR_Z=6.666
LM_RR_D, LM_SBAND_D, LM_JET_D = .610, .660, .146
LM_CAPTURE_Z=6.050
LM_FILMS={
    'thin':('Kapton thin','F4BE60',.971,.149,42,.0017),
    '2mil':('Kapton 2mil',KAPTON,.97,.16,45,.0021),
    '5mil':('Kapton 5mil','B85E32',.91,.215,55,.0023),
    'nickel':('Nickel blanket','E0DAD0',.91,.22,46,.0028),
    'black':('Black blanket',CARBON,.085,.565,32,.0021)
}

def _detail_map(mat,prefix,asset,filename,point,scale,loc,box=False):
    """A supplied CC0 map as scalar data. Reuse only within this assembly."""
    path=__import__('os').environ['C2V_ASSETS']+'/pbr/'+asset+'/'+filename
    name=prefix+'.'+asset+'.'+filename
    im=bpy.data.images.get(name)
    if im is None or im.filepath!=path:
        im=bpy.data.images.load(path,check_existing=False)
        im.name=name
        im.colorspace_settings.name='Non-Color'
    nd=mat.node_tree.nodes
    link=mat.node_tree.links.new
    size=nd.new('ShaderNodeVectorMath')
    size.operation='SCALE'
    size.inputs['Scale'].default_value=1/scale
    size.location=(loc[0]-198,loc[1])
    link(point,size.inputs[0])
    n=nd.new('ShaderNodeTexImage')
    n.image=im
    if box:n.projection='BOX';n.projection_blend=.23
    n.location=loc
    link(size.outputs[0],n.inputs[0])
    return n.outputs[0]

def kapton(prefix='Film',grade='2mil'):
    """Thermal blanket. grade may be 'thin', '2mil', '5mil', 'black' or 'nickel'.
    Crease scale in object metres. Pair with broad geometric folds.
    """
    name,color,metal,rough,size,depth=LM_FILMS[grade]
    m=_Kit(prefix).mat(name,color,metal,rough,noise=size,bump=depth)
    nd=m.node_tree.nodes
    lk=m.node_tree.links.new
    coords=next(n for n in nd if n.type=='TEX_COORD')
    noise=next(n for n in nd if n.type=='TEX_NOISE')
    bump=next(n for n in nd if n.type=='BUMP')
    wave=nd.new('ShaderNodeVectorMath')
    wave.operation='SCALE'
    wave.inputs['Scale'].default_value=.042
    wave.location=(-704,-355)
    lk(noise.outputs['Color'],wave.inputs[0])
    add=nd.new('ShaderNodeVectorMath')
    add.operation='ADD'
    add.location=(-520,-347)
    lk(wave.outputs[0],add.inputs[0]); lk(coords.outputs['Object'],add.inputs[1])
    fold=nd.new('ShaderNodeTexVoronoi')
    fold.feature='DISTANCE_TO_EDGE'
    fold.inputs['Scale'].default_value=17.5
    fold.location=(-329,-420)
    lk(add.outputs[0],fold.inputs['Vector'])
    crease=nd.new('ShaderNodeBump')
    crease.inputs['Distance'].default_value=.0049
    crease.inputs['Strength'].default_value=.68
    crease.location=(-87,-366)
    lk(fold.outputs['Distance'],crease.inputs['Height'])
    # The measured wrinkle pattern is in metres on the metal. The noise
    # above only breaks up longer ribs and the specular width.
    crinkles=_detail_map(m,prefix,'acg_foil002','disp.jpg',coords.outputs['Object'],.94,(-515,-787),True)
    fold_normal=nd.new('ShaderNodeBump')
    fold_normal.location=(-147,-776)
    fold_normal.inputs['Distance'].default_value={'black':.009,'nickel':.026,'thin':.029}.get(grade,.024)
    fold_normal.inputs['Strength'].default_value=.95
    lk(crinkles,fold_normal.inputs['Height'])
    lk(fold_normal.outputs[0],crease.inputs['Normal'])
    lk(crease.outputs['Normal'],bump.inputs['Normal'])
    return m

def eagle(prefix='LM', location=(0,0,0), rotation=(0,0,0), folded=False,
          *, landed=False, radar=-24, glass=True):
    """Eagle exterior. Returns parent at the center of the extended pad plane.
    folded=True fits the SLA. Omit for July 20 undock through approach.
    landed=True sets the three probe hinges near horizontal. Keep the nominal
    .48 m bell lip. Let terrain rise .14 m under it for the .34 m clearance.
    Use key_touchdown(root) on the site, or key the empty named
    '<prefix>.Left Probe pivot' from +5 to
    +90 degrees X (toward center). Right and Aft go from -5 to -90. Adjust
    the scrape with local Y rotation. Each '<side> pad joint' tilts separately.
    radar is a signed elevation in degrees. Animate 'Rendezvous radar' X as
    radians(90-elevation). Key the 'Tracking light' material's Principled
    Emission Strength for inspection. glass=False opens both front triangles.
    Nominal dimensions follow FACTS. Folded link poses and trim are approximations.
    """
    import random
    rng = random.Random(50611)
    k = _Kit(prefix)
    root = k.empty('Eagle', location, rotation)
    D = k.empty('Descent',parent=root)
    A = k.empty('Ascent',parent=root)
    black=k.mat('Pyromark',CARBON,.05,.57,noise=85,bump=.00028)
    dark=k.mat('Jet alloy','504745',.82,.33)
    recess=k.mat('Void','060708',.01,.79)
    silver=k.mat('Skin 2024',DURAL,.78,.31,noise=47,bump=.00013)
    alu=k.mat('Shield 5056','D2D0B5',.42,.41,noise=17,bump=.00032)
    light=k.mat('White enamel',PORCELAIN,.2,.36)
    rim=k.mat('Machined lip','D5D6D3',.92,.19)
    pane=k.mat('UV outer film','4A5275',.5,.135)
    gold,film,deep,nickel,blanket=(kapton(prefix,g) for g in ('thin','2mil','5mil','nickel','black'))
    tape=k.mat('Tape','D58F47',.78,.24)
    green=k.mat('Probe alignment','AADE7B',.17,.32)
    skirt=k.mat('Niobium','AFAFA9',.5,.43,noise=48,bump=.00022)

    def studs(name,a,b,n,m,par,r=.008):
        a,b=Vector(a),Vector(b)
        vv=[]; ff=[]
        for j in range(n):
            o=a.lerp(b,(j+.5)/n)
            # Low metal heads along panel edges. Batch each run as one mesh.
            start=len(vv)
            vv.extend([o+Vector(q)*r for q in ((1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,.77),(0,0,-.77))])
            for i in range(4):
                u,v=start+i,start+(i+1)%4
                ff.extend([(u,v,start+4),(v,u,start+5)])
        return k.mesh(name,vv,ff,m,par)
    def plate(name, points, m, par=A):
        return k.mesh(name,points,[tuple(range(len(points)))],m,par)
    def loft(name,rings,m,par,closed=False,caps=False,smooth=False):
        n=len(rings[0])
        faces=[]
        for j in range(len(rings)-1):
            for i in range(n if closed else n-1):
                a=j*n+i
                b=j*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
        if caps:
            faces.extend([tuple(reversed(range(n))),tuple(range(n*(len(rings)-1),n*len(rings)))])
        return k.mesh(name,[p for ring in rings for p in ring],faces,m,par,smooth=smooth)
    def lathe(name,profile,m,par,n=72,wrinkle=0):
        rr=[]
        for r,z in profile:
            rr.append([((r+wrinkle*rng.uniform(-1,1))*cos(i*tau/n),
                        (r+wrinkle*rng.uniform(-1,1))*sin(i*tau/n),
                         z+wrinkle*rng.uniform(-1,1)) for i in range(n)])
        return loft(name,rr,m,par,True,smooth=True)
    def foil(name,corners,m,par,nu=11,nv=12,w=.022):
        """Tensioned four-corner skin. Long folds turn under the tape."""
        a,b,c,d=map(Vector,corners)
        normal=(b-a).cross(d-a).normalized()
        phase=rng.uniform(-.94,.94)
        pts=[]; faces=[]
        for j in range(nv+1):
            for i in range(nu+1):
                edge=i==0 or i==nu or j==0 or j==nv
                u=(i+(0 if edge else rng.uniform(-.38,.38)))/nu
                v=(j+(0 if edge else rng.uniform(-.37,.37)))/nv
                q=a.lerp(b,u).lerp(d.lerp(c,u),v)
                if not edge:
                    # Broad stretched ridges with sparse breaks in direction.
                    fold=.8*abs(sin(13*u-4*v+1.4*sin(v*7+u*14+phase)))+.7*abs(sin(7*v+10*u+phase))
                    fold+=.55*abs(cos(17*v+26*u))+.5*sin(17*v-14*u+.7*sin(15*u))
                    q+=normal*w*(fold-1.28+rng.uniform(-.42,.42))
                pts.append(q)
                if i*j:
                    t=j*(nu+1)+i
                    f=(t-nu-2,t-nu-1,t,t-1)
                    if rng.random()<.5: f=f[1:]+f[:1]
                    faces.extend((f[:3],(f[0],f[2],f[3])))
        surface=k.mesh(name,pts,faces,m,par,smooth=True)
        if m in (gold,film,nickel):
            # Broader stretched facets survive in a long shot. Intermediate
            # normals keep the triangles from reading as separate plates.
            mesh=surface.data
            normals=[]
            for f in mesh.polygons:
                for j in f.vertices:
                    normals.append(mesh.vertices[j].normal.lerp(f.normal,.54).normalized())
            mesh.normals_split_custom_set(normals)
        return surface
    def wrap(name,p,q,r,m,par):
        a,b=Vector(p),Vector(q)
        u=(b-a).normalized()
        x=u.orthogonal().normalized(); y=u.cross(x)
        rings=[]
        sleeve=name=='Thermal sleeve'
        count=39 if sleeve else 22
        N=72 if sleeve else 26
        for j in range(count+1):
            row=[]
            for i in range(N):
                t=(i+rng.uniform(-.27,.27))*tau/N
                if sleeve:
                    pleat=abs(sin(7*t+.023*j+.41*sin(4*t-.12*j)))-.64
                    dr=r*(1.+.136*pleat+.024*sin(t*17-.080*j)+rng.uniform(-.014,.016))
                    along=j if j in (0,count) else j+rng.uniform(-.31,.31)
                else:
                    dr=r*(1+rng.uniform(-.048,.05)+.025*sin(t*6+sin(j*.82)))
                    along=j
                row.append(a.lerp(b,along/count)+(x*cos(t)+y*sin(t))*dr)
            rings.append(row)
        return loft(name,rings,m,par,True,True,True)

    def crimp(pad,i):
        # The film turns back under the dish. Gather surplus at the lip
        # and spread it into longer, shallower creases towards the socket.
        profile=[(.008,-.10),(.15,-.10),(.278,-.10),(.339,-.089),
                 (.384,-.073),(.417,-.049),(.438,-.028),(.456,-.005),
                 (.464,.015),(.466,.037),(.465,.049),(.462,.065),
                 (.452,.076),(.438,.078),(.423,.072),(.412,.061),
                 (.389,.053),(.355,.047),(.307,.031),(.252,.016),
                 (.216,.013),(.164,.008),(.122,-.001),(.109,-.007)]
        cr=random.Random(1970+i)
        phase=cr.uniform(0,tau)
        count=216
        rr=[]
        for j,(rad,h) in enumerate(profile):
            ring=[]
            for u in range(count):
                a=tau*(u+cr.uniform(-.27,.27))/count
                taper=min(1.,rad/.3,max(.0,(j-2)*.42),max(0.,(23-j)*.38))
                wave=14*a+phase+.11*j+sin(7*a+phase+.49*j)
                folds=abs(sin(wave)+.32*sin(7*a-.31*j))-.638
                gathers=sin(47*a+sin(9*a+j*.18)+i)*.55
                r=rad+taper*(folds+gathers+cr.uniform(-.56,.44))*(.013 if j<10 else .005)
                z=h+taper*(.006*folds+.005*sin(13*a+.67*j+i)+cr.uniform(-.004,.004))
                ring.append((r*cos(a),r*sin(a),z))
            rr.append(ring)
        loft('Pad blanket',rr,gold,pad,True,smooth=True)
        # Folded bead with lapped ends and sparse amber patches.
        for j in range(6):
            strip=[]
            for r,z in ((.004,-.006),(.006,-.004),(.006,.003),(.001,.005)):
                band=[]
                for u in range(38):
                    x,y,H=rr[10][(u+36*j)%count]
                    L=math.hypot(x,y)
                    band.append((x*(1+r/L),y*(1+r/L),H+z+.0015*j/6.))
                strip.append(band)
            loft('Folded hem',strip,film if j%3 else deep,pad,smooth=True)
            if j%2:
                loft('Splice',[[(1.007*x,1.007*y,z+.003) for x,y,z in row[j*36:j*36+4]]
                                for row in rr[7:16]],tape,pad,smooth=True)

    # Eight folded faces and lower nickel heat shield. The raised rib below
    # each side continues across the floor and out into a landing truss.
    k.cyl('Descent core',(0,0,2.405),2.126,1.51,black,D,(0,0,pi/8),n=8)
    ap=2.06
    half=ap*math.tan(pi/8)
    for j in range(8):
        P=k.empty('Bay %d'%j,rot=(0,0,j*pi/4),parent=D)
        a,b=-half,half
        for lo,hi,mat in ((1.58,1.72,deep),(1.72,3.075,blanket if j%2 else film),(3.075,3.23,blanket)):
            foil('Insulation',[(a,-ap,lo),(b,-ap,lo),(b,-ap,hi),(a,-ap,hi)],mat,P,
                 28,24 if hi-lo>1 else 3,.031 if mat==film else .013)
        for z,mat in ((1.58,nickel),(3.23,deep)):
            foil('Deck',[(a,-ap,z),(b,-ap,z),(.25,-.60,z),(-.25,-.60,z)],mat,P,19,19,.021)
        k.rod('Tape splice',(a,-ap,1.59),(a,-ap,3.22),.012,tape,P)
        if j%2:
            # Overlapping flaps, fasteners and cap strips. Leave the
            # equipment doors shut. Tape is attached across the seams.
            for x in (-.78,-.39,.27,.73):
                for z in (1.76,2.81,3.06):
                    k.box('Tab',(x,-2.089,z),(.066,.005,.017),tape,P,(0,rng.uniform(-.3,.3),0))
            for lo,hi,z in ((a,-.42,2.76),(-.42,.54,2.654),(.54,b,2.88)):
                foil('Flap',[(lo,-2.092,z),(hi,-2.092,z-.015),(hi,-2.075,3.081),(lo,-2.075,3.081)],
                     blanket,P,11,7,.009)
                studs('Apron pins',(lo,-2.096,z+.003),(hi,-2.096,z-.012),6,rim,P,.006)
                k.box('Seal',(lo,-2.092,(3.072+z)/2),(.011,.004,3.072-z),tape,P)
            if j==3:
                # Wrinkled hood on the apron. The projecting shadow is as
                # important as the angled facets in the covering material.
                pts=[(-.36,-2.067,1.79),(.36,-2.067,1.79),(.38,-2.073,2.204),(.08,-2.081,2.484),
                     (-.035,-2.081,2.484),(-.36,-2.073,2.218)]
                cap=[(x*.59,y-.233,z*.62+.781) for x,y,z in pts]
                for a0 in range(6):
                    a1=(a0+1)%6
                    foil('Hood wall',[pts[a0],pts[a1],cap[a1],cap[a0]],blanket,P,9,7,.011)
                foil('Hood flap',[cap[i] for i in (0,1,2,5)],blanket,P,10,9,.013)
                foil('Hood top',[cap[i] for i in (5,2,3,4)],blanket,P,10,9,.008)
                k.tube('Hood splice',pts,.006,tape,P,True)
                for j1 in range(0,6,2):
                    k.box('Corner strip',pts[j1],(.069,.02,.033),tape,P,(0,.602,0))
            if j==5:
                # Closed aft bay. No experiment package outside.
                foil('Equipment bay seal',[(-.621,-2.102,1.769),(.66,-2.102,1.769),
                     (.66,-2.084,2.556),(-.621,-2.084,2.566)],blanket,P,19,12,.011)
                k.tube('Closure strip',[(-.621,-2.102,1.769),(.66,-2.102,1.769),
                     (.66,-2.084,2.556),(-.621,-2.084,2.566)],.009,tape,P,True)
                studs('Closure pins',(-.61,-2.112,1.79),(.63,-2.112,1.79),12,rim,P,.008)
                k.box('Stencil',(.014,-2.112,2.255),(.148,.01,.05),tape,P)
            if j==7:
                k.box('MESA panel',(0,-2.086,2.163),(1.03,.038,.86),black,P,bevel=.018)
                k.flag('Quad IV flag',(0,-2.107,1.972),.365,P)
            if j==1:
                k.box('Border',(0,-2.103,1.972),(.762,.009,.389),tape,P)
                k.box('Decal',(0,-2.109,1.972),(.737,.006,.365),light,P)
                for line,z in (('UNITED',2.055),('STATES',1.889)):
                    letters=k.text('Quad I',line,(0,-2.113,z),.145,black,P,width=.67)
                    letters.data.offset=.0032
        else:
            foil('Heat skirt',[(a,-ap,1.731),(b,-ap,1.731),(b,-ap-.035,1.478),(a,-ap-.035,1.478)],
                 deep,P,16,5,.013)
            k.rod('Floor girder',(-half,-ap,1.50),(half,-ap,1.50),.076,deep,P)
    k.box('Landing radar',(.74,.97,1.32),(.64,.58,.35),nickel,D,(.17,-.22,.14),.028)
    k.box('Landing radar plate',(.77,.992,1.135),(.61,.56,.025),light,D,(.17,-.22,.14))
    engine=k.empty('DPS gimbal',(0,0,1.58),parent=D)
    lip=.48
    lathe('DPS outside',[(.75,lip-1.58),(.705,lip-1.35),(.65,-.58),(.56,-.22),(.42,.09)],skirt,engine,96)
    lathe('DPS inside',[(.406,.09),(.544,-.22),(.634,-.58),(.691,lip-1.35),(.74,lip-1.58)],dark,engine,96)
    lathe('DPS roll',[(.74,lip-1.566),(.74,lip-1.58),(.758,lip-1.58),(.758,lip-1.56),(.744,lip-1.56)],silver,engine,96)
    k.cyl('Throat',(0,0,.04),.407,.025,recess,engine)

    lathe('DPS blanket',[(.904,1.57),(.781,1.441),(.573,1.351),(.53,1.355)],
          nickel,D,88,.022)
    lathe('DPS rim detail',[(.707,-.871),(.713,-.868),(.708,-.863)],silver,engine,96)
    lathe('Bell flange',[(.577,-.282),(.602,-.267),(.599,-.251)],dark,engine,96)
    for i in range(4):
        C=k.empty('Stage join',rot=(0,0,i*pi/2),parent=D)
        k.cyl('Ascent bolt',(.83,-.83,3.319),.084,.223,rim,C,bevel=.012)
        wrap('Bolt cap',(.83,-.83,3.258),(.83,-.83,3.341),.113,deep,C)
    k.cyl('Stage interconnect',(0,0,3.32),.623,.28,blanket,D)
    # Hinge-local landing gear. Two trunnions on either side of each leg.
    for i,label in enumerate(('Front','Left','Aft','Right')):
        F=k.empty(label+' gear',rot=(0,0,i*pi/2),parent=D)
        r=2.56 if folded else LM_PAD_R
        h=.10
        top=Vector(LM_HINGE)
        base=Vector((0,-r,h))
        axis=(top-base).normalized()
        L=(top-base).length
        leg=k.empty(label+' primary',top,(atan2(-axis.y,axis.z),0,0),parent=F)
        for sign in (-1,1):
            topbase=(sign*.83,-2.053,3.035)
            wrap('Upper outrigger',topbase,top,.115,blanket,F)
            wrap('Diagonal',(sign*.83,-2.054,1.61),top,.082,deep,F)
            knee=(sign*(.8 if folded else 1.1195),-2.24 if folded else -2.996,1.19)
            wrap('Lower folding truss',(sign*.83,-2.054,1.61),knee,.067,film,F)
            wrap('Secondary brace',knee,base.lerp(top,.305),.066,nickel,F)
            k.rod('Brace insulation',knee,Vector(knee).lerp(base.lerp(top,.305),.48),.073,black,F)
            k.ball('Fold lock',knee,.08,deep,F)
            k.rod('Strut link',knee,(sign*.817,-2.1,1.49),.036,rim,F)
            k.rod('Truss pin',(sign*.754,-2.089,1.56),(sign*.924,-2.089,1.56),.045,rim,F,n=12)
            k.rod('Attachment',(sign*.732,-2.086,3.08),(sign*.351,-2.555,3.018),.017,silver,F)
            k.ball('Outrigger fitting',topbase,.121,blanket,F,n=12)
            k.cyl('Outrigger stud',(sign*.839,-2.062,3.137),.043,.057,silver,F,n=6)
            k.rod('Heat strip',topbase,Vector(topbase).lerp(top,.15),.123,deep,F)
            k.rod('Anchor',Vector(topbase).lerp(top,.135),Vector(topbase).lerp(top,.149),.124,tape,F)
            k.rod('Knee lug',knee,Vector(knee).lerp(base.lerp(top,.305),.107),.076,nickel,F)
            k.ball('Knee collar',knee,.088,silver,F,n=10)
            k.rod('Knee hinge',Vector(knee)+Vector((-.087,0,0)),Vector(knee)+Vector((.087,0,0)),
                  .044,rim,F,n=16)
        k.rod('Cross tube',(-knee[0],*knee[1:]),knee,.049,film,F)
        k.box('Landing trunnion',top,(.211,.171,.186),silver,F,bevel=.028)
        for offset in (-.065,.065):
            k.cyl('Cap nut',(offset,-3.061,2.972),.025,.021,dark,F,n=6)
        k.rod('Hinge',(-.135,-3.061,2.874),(.135,-3.061,2.874),.068,rim,F)
        if folded:
            k.box('Mount',(0,-3.179,2.874),(.154,.136,.093),rim,F,bevel=.007)
        # Silver ball partly exposed below the crinkled thermal cover.
        k.cyl('Pad shaft',(0,0,-L+.065),.071,.148,rim,leg,n=24)
        for lo,hi,rad,m in ((.028,.25,.115,gold),(.25,.34,.095,silver),(.34,.915,.113,nickel),(.915,1,.097,silver)):
            wrap('Thermal sleeve',(0,0,(lo-1)*L),(0,0,(hi-1)*L),rad,m,leg)
        # Copper underside follows the inner half of the silver sleeve.
        rings=[[ (.118*cos(t*pi/14),.118*sin(t*pi/14),-.245-h0*.074)
                 for t in range(15)] for h0 in range(23)]
        loft('Amber sleeve',rings,deep,leg)
        for side in (-1,1):
            k.rod('Hinge stud',(side*.125,-3.061,2.874),(side*.154,-3.061,2.874),.038,dark,F,n=6)
        for j in range(10):
            bandmat=black if j in (2,7) else tape
            z=-.114-j*.194+rng.uniform(-.022,.022)
            k.cyl('Leg tape',(0,0,z),.121,.033 if j!=7 else .114,bandmat,leg,
                  (rng.uniform(-.047,.047),rng.uniform(-.03,.03),0),n=32)
        for il in (0,1):
            z=-L+.283+.303*il
            k.cyl('Strut gold line',(0,0,z),.12,.012,gold,leg,(.059,.026,0),n=36)
        k.cyl('Compression collar',(0,0,-.673*L),.113,.045,rim,leg,n=24,bevel=.006)
        k.cyl('Yoke',(0,0,-.69*L),.105,.252,rim,leg,(0,pi/2,0),n=24,bevel=.004)
        pad=k.empty(label+' pad joint',base,parent=F)
        k.cyl('Sole',(0,0,-.099),.274,.0032,film,pad,n=72)
        crimp(pad,i)
        lathe('Socket',[(.137,-.016),(.137,.018),(.114,.018),(.104,.052),(.086,.052),(.086,.02)],
              silver,pad,24)
        k.cyl('Socket base',(0,0,.008),.111,.023,dark,pad,n=16)
        k.ball('Pad ball',(0,0,.056),.09,rim,pad)
        lathe('Socket seal',[(.095,.048),(.096,.055),(.088,.057),(.084,.053)],dark,pad,48)
        for j in range(8):
            u=(j+.5)*pi/4
            k.box('Socket rib',(.111*cos(u),.111*sin(u),.034),(.045,.015,.036),silver,pad,
                  (0,.45,u),bevel=.0021)
        for j in range(8):
            u=j*pi/4
            k.cyl('Pad bolt',(.127*cos(u),.127*sin(u),.021),.009,.021,rim,pad,n=6)
        if i:
            angle=LM_PROBE_STOW if folded else ((90 if landed else 5)*(1 if i==1 else -1))
            k.rod('Probe hinge',(-.049,.335,-.083),(.049,.335,-.083),.028,rim,pad,n=16)
            pivot=k.empty(label+' Probe pivot',(0,.335,-.086),(radians(angle),0,0),pad)
            k.box('Probe collar',(0,0,-.114),(.034,.041,.218),tape,pivot,bevel=.006)
            k.cyl('Probe stem',(0,0,-.844),.016,1.683,deep,pivot,n=12)
            for z in (-.055,-.59,-1.43):
                k.cyl('Probe ferrule',(0,0,z),.021,.046,rim,pivot,n=12)
            k.box('Lock plate',(0,-.018,-.104),(.039,.012,.063),green,pivot)
            k.cyl('Reed switches',(0,0,-1.645),.023,.11,gold,pivot,n=16)
        else:
            for x in (-.254,.254):
                k.box('Ladder rail',(x,-.201,-1.256),(.028,.046,1.927),silver,leg,bevel=.005)
                for z in (-.335,-1.976):
                    k.rod('Standoff',(x,-.201,z),(0,0,z),.017,silver,leg)
            for j in range(9):
                z=-.34-.229*j
                k.rod('Rung',(-.255,-.20,z),(.255,-.20,z),.016,rim,leg,n=20)
            k.box('Flag kit shield',(-.235,-.124,-1.245),(.08,.082,1.20),silver,leg,bevel=.012)
            for z in (-1.726,-.752):
                k.box('Shield strap',(-.235,-.124,z),(.084,.088,.023),rim,leg)
            k.box('Plaque cover',(0,-.117,-1.31),(.25,.045,.235),nickel,leg,bevel=.022)

    # The porch, stowage side strips and bent handrails.
    k.box('Porch',(0,-2.48,3.415),(.81,1.14,.062),black,D,bevel=.01)
    k.box('Porch base',(0,-2.48,3.381),(.827,1.161,.016),deep,D,bevel=.006)
    k.rod('Porch nosing',(-.398,-3.052,3.45),(.398,-3.052,3.45),.013,rim,D)
    for j in range(35):
        k.box('Corrugation',(0,-1.951-.031*j,3.451),(.807,.017,.012),tape,D)
    for s in (-1,1):
        k.rod('Porch edge',(s*.398,-3.05,3.45),(s*.398,-1.935,3.45),.016,rim,D)
        for y in (-1.99,-2.27):
            k.cyl('Handrail flange',(s*.36,y,3.46),.026,.036,rim,D)
        k.tube('Handrail',[(s*.36,-2,3.477),(s*.36,-2,3.723),(s*.36,-2.04,3.76),
               (s*.36,-2.22,3.76),(s*.36,-2.27,3.72),(s*.36,-2.27,3.45)],.014,silver,D)
        k.rod('Porch support',(s*.35,-3.01,3.39),(0,-3.06,2.89),.018,silver,D)

    # Aft electronics compartment, side tanks and faceted cabin midsection.
    def hull(name,out,y1,y2,mat):
        return loft(name,[[(x,y,z) for x,z in out] for y in (y2,y1)],mat,A,True,True)
    hull('Pressure core',[(-1.11,3.38),(1.11,3.38),(1.255,4.14),(1.21,5.48),
        (.76,6.04),(-.76,6.04),(-1.225,5.53),(-1.25,4)],-1.21,1.06,alu)
    aft=[(-1.05,3.97),(1.05,3.97),(1.05,5.11),(.76,5.42),(.25,5.59),(-.39,5.59),(-1.05,5.15)]
    hull('Equipment bay',aft,1,2.015,alu)
    for i in range(4):
        x=-1.05+.525*i
        y=2.032+rng.uniform(-.008,.008)
        foil('Aft panel',[(x+.522,y,3.98),(x,y,3.98),(x,y+.017,5.1),(x+.522,y+.017,5.1)],alu,A,3,4,.009)
        k.rod('Bay seam',(x,y,3.98),(x,y+.017,5.1),.003,silver,A)
        studs('Fasteners',(x+.019,y,3.98),(x+.019,y+.017,5.1),5,silver,A,.013)
        studs('Cap studs',(x,y,3.98),(x+.52,y,3.98),3,light,A,.013)
    plate('Aft cap',[(-1.05,2.065,5.092),(-.39,2.042,5.59),(.19,2.037,5.59),(.19,2.063,5.082)],alu)
    plate('Aft cap',[(.19,2.064,5.082),(.19,2.039,5.59),(.76,2.042,5.42),(1.05,2.061,5.11)],alu)
    k.ball('Aft pad',(.817,2.052,4.18),.088,tape,A,(.52,.32,1.04))
    k.cyl('Aft connection',(-.894,2.066,4.743),.063,.108,silver,A,(pi/2,0,0))
    k.cyl('Aft wiring',(-.894,2.128,4.743),.034,.091,dark,A,(pi/2,0,0))
    k.tube('Harness',[(-.894,2.17,4.743),(-.83,2.176,4.685),(-.883,2.18,4.55),(-1.023,2.121,4.57),
            (-1.08,1.899,4.9)],.011,dark,A)
    k.rod('Bay seam',(-1.04,2.06,5.093),(1.046,2.061,5.099),.004,dark,A)
    for s in (-1,1):
        x=s*1.074
        foil('Thermal edge',[(x,2.058,3.97),(x,1.099,3.97),(x,1.099,5.11),(x,2.058,5.11)],nickel,A,9,12,.012)
        k.rod('Lap strip',(x,2.058,3.97),(x,2.058,5.11),.015,silver,A)
        k.rod('Bottom strip',(x,2.061,3.97),(x,1.097,3.97),.008,rim,A)
        k.tube('Bay edge',[(x,2.051,5.097),(s*.419,2.042,5.593),(s*.419,1.04,5.593)],.011,rim,A)
        # Slightly bowed covers over the sloping sides of the pressure shell.
        for j in range(4):
            y=-1.214+j*.566
            foil('Side cover',[(s*.764,y,6.052),(s*.764,y+.566,6.052),
                 (s*1.254,y+.566,5.47),(s*1.254,y,5.47)],alu if j%3 else silver,A,3,4,.014)
            studs('Cover pins',(s*.764,y,6.052),(s*1.254,y,5.47),5,dark,A,.008)
            k.rod('Seam strip',(s*.764,y,6.052),(s*1.254,y,5.47),.004,rim,A)
        plate('Underbody skirt',[(s*1.12,1.06,3.38),(s*1.262,1.06,4.106),(s*1.262,-1.20,4.106),
                                  (s*1.12,-1.20,3.38)],black)
        k.tube('Belly rail',[(s*1.12,1.06,3.38),(s*1.262,1.06,4.106),(s*1.262,-1.20,4.106),
                                  (s*1.12,-1.20,3.38)],.014,silver,A)
    foil('Interstage wrap',[(-1.11,1.071,3.39),(1.11,1.071,3.39),(1.11,1.071,3.95),(-1.11,1.071,3.95)],
         deep,A,16,5,.019)
    for j in range(27):
        y=1.03+.036*j
        k.rod('Louvers',(-1.05,y,3.96),(1.05,y,3.96),.009,silver,A,n=8)
    for s in (-1,1):
        c=1.504 if s==1 else 1.396
        z=4.564 if s==1 else 4.888
        rings=[]
        for x,r in ((c-.777,.266),(c-.278,.79),(c+.168,.755),(c+.58,.469)):
            rings.append([(s*x,.021+r*cos(i*pi/4),z+r*sin(i*pi/4)) for i in range(8)])
        if s<0: rings.reverse()
        loft('Tank shroud',rings,black if s==1 else alu,A,True,True)
        for ring in rings:
            k.tube('Shroud rim',ring,.006,silver,A,True)
        for i in range(8):
            k.tube('Seam',[r[i] for r in rings],.0048,silver,A)
            studs('Shroud pins',rings[1][i],rings[2][i],5,light,A,.009)
        for i in (2,4,6):
            k.rod('Bolt',rings[2][i],rings[1][i],.006,silver,A)
        cap=rings[0] if s<0 else rings[-1]
        for j in (0,2,4):
            studs('Tank flange',cap[j],cap[j+1],4,rim,A,.01)
        k.rod('Shield tie',(s*1.85,0,4.12),(s*1.19,.2,3.22),.023,silver,A)

    # Projecting front cylinder, slanted triangular panes and projecting brow.
    hull('Cabin wall',[(-.49,3.48),(.49,3.48),(.49,4.519),(-.49,4.519)],-1.88,-1.21,deep)
    k.box('Hatch frame',(0,-1.892,4.025),(.934,.052,.919),silver,A,bevel=.023)
    k.box('Hatch seal',(0,-1.913,4.025),(.843,.026,.843),black,A,bevel=.012)
    k.box('Hatch',LM_HATCH,(.81,.018,.81),alu,A,bevel=.008)
    for x,r in ((-.333,.083),(.322,.128)):
        k.cyl('Hatch fitting',(x,-1.947,4.095),r,.018,deep,A,(pi/2,0,0),n=36)
        k.cyl('Hatch hub',(x,-1.96,4.095),r*.25,.023,rim,A,(pi/2,0,0))
        for j in range(6):
            a=tau*j/6
            k.cyl('Hatch fastener',(x+r*.79*cos(a),-1.962,4.095+r*.79*sin(a)),.007,.02,rim,A,(pi/2,0,0),n=6)
    for z in (3.595,4.458):
        studs('Hatch seal',(-.41,-1.927,z),(.41,-1.927,z),12,dark,A)
    for s in (-1,1):
        x=.432*s
        studs('Hatch screws',(x,-1.926,3.609),(x,-1.926,4.447),12,dark,A)
        k.rod('Chine strip',(x,-1.927,3.61),(x,-1.927,4.441),.013,rim,A)
    for z in (3.74,4.316):
        k.box('Hinge',(-.408,-1.96,z),(.069,.072,.102),silver,A,bevel=.01)
    for y in (4.016,4.08,4.144):
        k.box('Instruction strip',(.04,-1.941,y),(.181,.004,.017),light,A)
    brow=[(-.49,-2.08,4.56),(.49,-2.08,4.56),(.329,-2.132,5.685),(-.329,-2.132,5.685)]
    plate('Central reflector',brow,silver)
    k.tube('Brow edge',brow,.014,rim,A,True)
    plate('Brow base',[brow[0],(-.49,-1.66,4.44),(.49,-1.66,4.44),brow[1]],black)
    for x,z,r in ((0,4.974,.13),(-.258,4.984,.026),(.258,4.984,.026),(.184,5.515,.059)):
        k.cyl('Trim',(x,-2.12-(z-5)*.05,z),r,.027,rim,A,(pi/2,0,0))
        k.cyl('Port',(x,-2.139-(z-5)*.05,z),r*.69,.024,dark,A,(pi/2,0,0))
    for j in range(4):
        studs('Reflector studs',brow[j],brow[(j+1)%4],9,dark,A,.016)
    # The visible beacon is separately keyable for Collins' inspection.
    beacon=k.mat('Tracking light','413835',.38,.16)
    led=beacon.node_tree.nodes.get('Principled BSDF')
    led.inputs['Emission Color'].default_value=(1,.978,.942,1)
    led.inputs['Emission Strength'].default_value=0.
    k.cyl('Tracking light',(0,-2.153,4.974),.067,.011,beacon,A,(pi/2,0,0),n=40)
    for j in range(11):
        t=tau*j/11
        k.cyl('Beacon pin',(.111*cos(t),-2.143,4.974+.111*sin(t)),.006,.019,black,A,(pi/2,0,0),n=6)
    for s,label in ((1,'Armstrong'),(-1,'Aldrin')):
        a,b,c=[Vector((s*x,y,z)) for x,y,z in LM_WINDOW]
        # A genuine aperture. The black mask wraps from the brow to each cheek.
        U=Vector((s*.372,-2.10,5.396)); V=Vector((s*.474,-1.622,4.39))
        W=Vector((s*1.257,-1.547,4.56)); T=Vector((s*1.274,-1.456,5.29))
        for face in ((a,b,V,U),(b,c,W,V),(c,a,U,T),(c,T,W)):
            plate('Window velvet',face,black)
        # Quadratic radii leave the nominal edges and eye position unchanged.
        boundary=[]
        normal=((b-a).cross(c-a)).normalized()*s
        for left,corner,right in ((c,a,b),(a,b,c),(b,c,a)):
            u=corner.lerp(left,.068)
            v=corner.lerp(right,.068)
            arc=[u.lerp(corner,t/8).lerp(corner.lerp(v,t/8),t/8) for t in range(9)]
            plate('Window fillet',[corner]+arc,black)
            boundary.extend(arc)
        k.tube('Window seal',boundary,.019,black,A,True)
        center=(a+b+c)/3
        k.tube('Heater bus',[center.lerp(p,.952)+normal*.002 for p in boundary],.004,rim,A,True)
        if glass: plate(label+' glass',boundary if s==1 else boundary[::-1],pane)
        for x,y in ((a,b),(b,c),(c,a)):
            studs('Glazing clips',x+normal*.018,y+normal*.018,8,dark,A,.007)
        p=(s*.333,-2.13,5.685)
        q=(s*.939,-1.28,5.788)
        r=(s*1.28,-1.225,5.452)
        foot=(s*.504,-1.754,3.515)
        mask=black if s==-1 else alu
        plate('Side shield',(V,W,(s*.98,-1.4,3.824),foot),mask)
        shoulder=(s*1.23,-1.16,4.09)
        plate('Cheek',(W,T,(s*1.273,-1.16,5.505),shoulder),black)
        plate('Cheek',(W,shoulder,(s*.98,-1.4,3.824)),black)
        plate('Cheek',(q,r,(s*1.273,-1.16,5.505),(s*.758,-1.207,6.04)),silver)
        plate('Front cowl',(r,T,(s*1.273,-1.16,5.505)),black)
        plate('Hatch base',(foot,(s*.51,-1.17,3.405),(0,-1.17,3.405),(0,-1.754,3.515)),deep)
        plate('Chin',(foot,(s*.98,-1.4,3.824),(s*1.23,-1.16,4.09),(s*.51,-1.17,3.405)),black)
        plate('Upper arc',(U,T,r,q,p),alu)
        plate('Canopy',(p,q,(s*.758,-1.207,6.04),(0,-1.19,6.04),(0,-2.13,5.685)),silver)
        plate('Spine',((s*.334,-2.13,5.685),U,V,foot,(s*.491,-1.93,3.51),(s*.491,-2.08,4.56)),deep)
        k.tube('Inboard brace',[foot,V,U,p],.013,deep,A)
        k.tube('Chine',[V,W,T,U],.009,silver,A)
        k.tube('Lower rail',[foot,(s*.98,-1.4,3.824),shoulder],.013,silver,A)
        # A secondary seam splits the side cover.
        p1=V.lerp(Vector(foot),.504)
        p2=W.lerp(Vector((s*.98,-1.4,3.824)),.56)
        k.rod('Face seam',p1,p2,.006,rim,A)
        for x,y in ((p1,p2),(V,W),(T,U),(q,p)):
            studs('Face tabs',x,y,8,silver,A,.013)
        k.cyl('Shield fitting',(s*.715,-1.658,3.976),.039,.094,dark,A,(pi/2,0,0))
        k.cyl('Shield cap',(s*.715,-1.706,3.976),.036,.015,rim,A,(pi/2,0,0))
        k.rod('Handhold',(s*.458,-1.915,4.56),(s*.458,-1.915,4.777),.017,deep,A)
        k.rod('Front brace',(s*.49,-1.8,3.47),(s*1.535,-1.48,4.782),.018,silver,A)


    # Docking funnel and tunnel. For transposition the CSM nose approaches +Z.
    lathe('Dock rim',[(.53,6.03),(.533,6.16),(.486,6.208),(.486,6.367),
          (.518,6.383),(.518,LM_DOCK_Z),(.406,LM_DOCK_Z),(.406,6.17)],rim,A,96)
    lathe('Drogue',[(.082,6.038),(.403,6.349),(.408,6.352)],dark,A,96)
    k.cyl('Capture well',(0,0,LM_CAPTURE_Z-.0045),.082,.009,recess,A,n=64)
    lathe('Capture seal',[(.402,6.341),(.402,6.401),(.415,6.407),(.419,6.341)],black,A)
    for i in range(12):
        a=tau*i/12
        k.cyl('Latch stud',(.465*cos(a),.465*sin(a),6.441),.013,.003,dark,A,n=6)
        if i%4==2:
            k.rod('Capture rib',(.108*cos(a),.108*sin(a),6.065),(.389*cos(a),.389*sin(a),6.34),.012,silver,A)
    lathe('Tunnel seam',[(.532,6.113),(.541,6.124),(.539,6.139)],silver,A)
    lathe('Tunnel seal',[(.485,6.348),(.493,6.352),(.493,6.37)],black,A)
    for s in (-1,1):
        for x in (.725,.575):
            k.rod('Roof seam',(s*x,-1.21,6.049),(s*x,1.021,6.049),.004,dark,A)
            studs('Roof flange',(s*x,-1.211,6.05),(s*x,1.02,6.05),16,rim,A,.011)
    # Top foil split clear of the sunken conical drogue.
    for x0,y0,x1,y1 in ((-.764,.535,.764,1.051),(-.764,-1.21,.764,-.535),
                         (-.764,-.535,-.536,.535),(.536,-.535,.764,.535)):
        foil('Roof lap',[(x0,y0,6.05),(x1,y0,6.05),(x1,y1,6.05),(x0,y1,6.05)],alu,A,8,5,.009)

    # Black metallic glare shield runs forward of the tunnel toward the
    # radar yoke. Keep its cover below both probe and retracted CM rim.
    k.box('Upper hatch shield',(0,-.818,6.101),(.629,.621,.095),black,A,bevel=.026)
    edge=[(.315,-.516,6.162),(.315,-1.043,6.186),(.295,-1.25,6.11),
          (.309,-1.596,5.994),(.247,-1.884,5.869),(.186,-2.045,5.768)]
    for s in (-1,1):
        arc=[(x*s,y,z) for x,y,z in edge]
        k.tube('Glare shield rail',arc,.011,rim,A)
        for j in range(len(edge)-1):
            a0,a1=arc[j],arc[j+1]
            plate('Glare shield',[(0,a0[1],a0[2]+.03),a0,a1,(0,a1[1],a1[2]+.03)],black if j!=3 else dark)
            plate('Glare shield lip',[a0,a1,(a1[0],a1[1],a1[2]-.176),(a0[0],a0[1],a0[2]-.176)],black)
            studs('Rail tabs',a0,a1,5,silver,A,.009)
    # Multiple lip depths catch the moving solar glint on final approach.
    lathe('Ring lip',[(.517,6.383),(.527,6.394),(.527,6.421),(.518,6.431)],silver,A,128)
    lathe('Inboard seal',[(.415,6.431),(.418,6.442),(.426,6.442),(.431,6.434)],black,A,128)
    lathe('Drogue edge',[(.393,6.345),(.395,6.354),(.402,6.354),(.404,6.349)],rim,A,128)
    lathe('Well rim',[(.084,6.048),(.089,6.055),(.095,6.055),(.099,6.048)],dark,A,64)
    for j in range(12):
        a=tau*j/12
        for t,r in ((a+.07,.482),(a-.07,.482)):
            k.cyl('Ring fastener',(r*cos(t),r*sin(t),6.441),.005,.003,rim,A,n=8)
        if j%3==1:
            k.box('Tunnel tab',(.502*cos(a),.502*sin(a),6.296),(.042,.103,.081),dark,A,(0,0,a),.007)
            for t in (a+.061,a-.061):
                k.rod('Latch',(.51*cos(t),.51*sin(t),6.293),(.526*cos(t),.526*sin(t),6.293),.012,rim,A,n=6)

    k.box('Overhead frame',(.542,-1.103,6.056),(.186,.401,.078),deep,A,bevel=.019)
    k.box('Overhead glass',(.542,-1.103,6.097),(.127,.33,.013),pane,A,bevel=.006)
    k.box('Docking sight',(.542,-1.103,6.106),(.125,.005,.005),deep,A)
    k.box('Docking sight',(.542,-1.103,6.106),(.005,.32,.005),deep,A)
    # Round docking target offset from the capture ring above the left tank.
    target=k.empty('Docking target',(1.391,.041,5.951),parent=A)
    for s in (-1,1):
        k.rod('Target truss',(.175,s*.175,-.013),(-.284,s*.396,-.59),.017,silver,target)
        k.rod('Target truss',(-.175,s*.175,-.013),(-.319,s*.177,-.461),.017,black,target)
    for j,(r,m) in enumerate(((.269,silver),(.251,light),(.181,black),(.123,light),(.054,black))):
        k.cyl('Dock target',(0,0,.008*j),r,.011,m,target,n=64)
    for j in range(32):
        a=tau*j/32
        k.cyl('Index',(.156*cos(a),.156*sin(a),.022),.006,.004,light,target,n=8)
    k.rod('Stadia pole',(0,0,.019),(0,0,.344),.009,silver,target)
    k.rod('Sight bar',(-.132,0,.337),(.132,0,.337),.009,black,target)
    k.rod('Sight bar',(0,-.132,.337),(0,.132,.337),.009,black,target)
    studs('Target studs',(-.132,0,.344),(.132,0,.344),12,light,target,.006)

    # Four jet clusters. Rib lines and throat wall share a revolved surface.
    for sx in (-1,1):
        for sy in (-1,1):
            x=sx*1.665; y=sy*1.56
            z=4.95 if sy==-1 else 4.785
            J=k.empty('RCS quad',(x,y,z),parent=A)
            k.box('Inconel housing',(0,0,0),(.242,.239,.287),dark,J,bevel=.035)
            k.box('Thruster blanket',(-sx*.272,-sy*.067,0),(.43,.31,.285),nickel,J,(0,0,sx*sy*.25),.028)
            wrap('Boom',(-sx*.09,0,-.041),(-sx*.63,-sy*.119,-.014),.13,nickel,J)
            for i in (-1,1):
                foil('Quad lap',[(i*.123,-.122,-.13),(i*.123,.122,-.13),
                     (i*.123,.122,.146),(i*.123,-.122,.146)],nickel,J,5,6,.009)
                k.rod('Quad tie',(-sx*.126,-.107,i*.127),(-sx*.435,-sy*.204,i*.127),.013,tape,J)
            foil('Quad hood',[(-sx*.442,-sy*.18,.14),(-sx*.065,-sy*.156,.14),
                 (-sx*.065,sy*.156,.14),(-sx*.442,sy*.113,.14)],black,J,5,4,.014)
            k.rod('Low brace',(x,y,z-.162),(sx*1.45,sy*1.459,3.223),.018,silver,A)
            for direction in ((0,0,1),(0,0,-1),(sx,0,0),(0,sy,0)):
                m=Vector(direction)
                jet=k.empty('Jet',.083*m,m.to_track_quat('Z','Y'),J)
                prof=[(.046,.0),(.046,.064),(.027,.076)]
                for j in range(8):
                    zz=.088+j*.018
                    rr=.032+j*.00535
                    prof.extend(((rr,zz), (rr+.0025,zz+.0015), (rr+.0025,zz+.004), (rr,zz+.0055)))
                prof.extend([(.073,.222),(.069,.222),(.024,.076)])
                lathe('Jet exit',prof,dark if direction[2]<=0 else silver,jet,n=28)
                k.cyl('Jet throat',(0,0,.065),.029,.021,recess,jet,n=16)
            # The deflector is a 47 degree sector. Silver back, black jet face.
            W=k.empty('Deflector',(x,y,3.27),rot=(0,0,atan2(y,x)),parent=D)
            for m,offset in ((black,0),(nickel,.008)):
                rows=[]
                for h,r in ((0,.916),(.6,.592),(1.185,.301)):
                    rows.append([(r*(cos(j*.0512)-1)+.305-.176*h+offset,
                                  r*sin(j*.0512),h) for j in range(-8,9)])
                if m==nickel:
                    # Lifted edges and fine puckers on the outer facing.
                    outer=[]
                    for i in range(13):
                        p=i/6
                        rr=[]
                        for j in range(17):
                            u=max(0,min(1,int(p)))
                            v=Vector(rows[u][j]).lerp(Vector(rows[u+1][j]),p-u)
                            if 0<i<12 and 0<j<16:
                                v.x+=rng.uniform(-.004,.007)
                            rr.append(v)
                        outer.append(rr)
                    loft('Plume guard',outer,m,W,smooth=True)
                else:
                    loft('Plume guard',rows,m,W,smooth=True)
            for s in (-1,1):
                k.tube('Shield binding',[row[0 if s<0 else -1] for row in rows],.009,silver,W)
                q=rows[0][0 if s<0 else -1]
                k.rod('X brace',(-.41,s*1.01,-.235),q,.016,silver,W)
                k.rod('Truss',(-.34,-s*1.267,-.232),q,.011,silver,W)
                studs('Guard rivets',q,rows[2][0 if s<0 else -1],27,rim,W,.006)
                k.rod('Deflector support',(-.521,s*.44,-.15),rows[2][0 if s<0 else -1],.011,silver,W)

    # Four sets of roof aerials, then the two steerable reflectors.
    for s in (-1,1):
        q=Vector((s*.85,.71,5.844))
        v=Vector((s*.68,0,.73)).normalized()
        k.rod('VHF mount',q,q+.43*v,.049,deep,A)
        k.rod('VHF boom',q+.39*v,q+.684*v,.028,rim,A)
        tip=q+.656*v
        for e in (Vector((0,1,0)),Vector((v.z,0,-v.x))):
            k.rod('VHF crossed rod',tip-e*.362,tip+e*.362,.007,dark,A)
            for sign in (-1,1):
                k.ball('Aerial tip',tip+e*.362*sign,.013,light,A,n=12)
        # Inflight omnidirectional aerial with an open wire cage.
        base=Vector((s*.68,.93,5.936))
        tip=Vector((s*1.685,1.241,6.595))
        shaft=tip-base
        radial=shaft.orthogonal().normalized()*.104
        other=shaft.normalized().cross(radial)
        k.rod('Omni stem',base,tip,.011,black,A)
        hoop=[tip-shaft*.31+radial*cos(i*tau/12)+other*sin(i*tau/12) for i in range(12)]
        k.tube('Omni loop',hoop,.004,dark,A,True)
        for p in hoop[::2]:
            k.rod('Omni wire',p,tip,.003,dark,A,n=8)
        k.ball('Omni tip',tip,.018,rim,A,n=12)
    def dish(label,pivot,theta,yaw,r,m):
        mount=k.empty(label,pivot,(pi/2-radians(theta),0,radians(yaw)),A)
        # Local +Z is optical axis.
        lathe('Reflector',[(r*j/16,.069*(j/16)**2) for j in range(1,17)],m,mount)
        lathe('Rim',[(r-.005,.06),(r+.004,.062),(r+.004,.074),(r-.003,.074)],silver,mount)
        for j in range(3):
            ang=tau*j/3+pi/2
            k.rod('Feed leg',(.85*r*cos(ang),.85*r*sin(ang),.052),(0,0,.219),.008,black,mount)
        k.cyl('Feed',(0,0,.177),.041,.115,dark,mount)
        k.cyl('Collector',(0,0,.141),.053,.017,black,mount)
        k.cyl('Elbow',(0,0,-.153),.084,.06,dark,mount,bevel=.007)
        k.cyl('Gimbal',(0,0,-.066),.117,.177,black,mount,bevel=.013)
        return mount
    for s in (-1,1):
        k.rod('Radar tripod',(s*.294,-1.349,5.937),(s*.112,-1.859,LM_RADAR_Z),.024,black,A)
        k.rod('Radar yoke',(s*.21,-2.023,5.638),(s*.116,-1.957,LM_RADAR_Z),.023,black,A)
    k.rod('Radar hinge',(-.152,-1.932,LM_RADAR_Z),(.152,-1.932,LM_RADAR_Z),.047,dark,A)
    dish('Rendezvous radar',(0,-1.987,LM_RADAR_Z),-70 if folded else radar,0,LM_RR_D/2,alu)
    k.rod('S-band mast',(-.846,-.045,5.763),(-1.672,-.061,6.056),.065,nickel,A)
    k.rod('S-band brace',(-1.087,-.824,5.66),(-1.594,-.059,6.03),.034,nickel,A)
    k.rod('Steerable joint',(-1.672,-.061,6.056),(-1.847,-.127,6.155),.086,black,A)
    k.cyl('S-band elbow',(-1.783,-.11,6.143),.122,.165,dark,A,(pi/2,0,0))
    for i in range(7):
        k.cyl('Elbow band',(-1.783,-.176+i*.021,6.143),.123,.01,rim,A,(pi/2,0,0))
    dish('Steerable S-band',(-1.882,-.161,6.174),34,-67,LM_SBAND_D/2,black)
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
           parts=SV_PARTS, frost=True, payload=False, shed=0.):
    """Saturn V, AS-506. Metres up from F-1 rims, +Y to tower. Prefix.name throughout.

    Whole stack by default. Use parts=('SIVB','SLA','CSM'), payload=True for extraction,
    or ('SIVB',) for spent stage with fixed collar. Payload adds a folded eagle, root
    at Z SV_LM_Z. Omit LES after tower jettison. LES drives boost cover when present.
    Key immediate children SIC, Ring, SII, SIVB, SLA, LES at their axial pivots.
    Under SLA, Door1..4 hinge on LOCAL +X. Use positive X rotation to open each
    through 45°, then translate radially outward and aft. CSM faces hatch +Y.
    SIC.Ice has a keyed control for the frost over the four flags. For B use
    m=bpy.data.objects[prefix+'.SIC.Ice'].modifiers[prefix+'.Shed']
    m.threshold=0.24 then m.keyframe_insert('threshold',frame=...) for tower
    clearance. C can start at shed=.46. Add loose debris using frost_plate.
    Height stations are measured from the stack root even on subsets.
    """
    import random
    rng=random.Random(506)
    k=_Kit(prefix)
    root=k.empty('Stack',location,rotation)
    w=k.mat('Enamel',PORCELAIN,.08,.39,noise=6,bump=.0004)
    b=k.mat('Roll',CARBON,.05,.47,noise=9,bump=.00036)
    seam=k.mat('Seam','747779',.46,.42)
    off=k.mat('Stringers','D9D7CD',.21,.43)
    red=k.mat('Legend','B92822',.07,.39)
    sl=k.mat('Titanium',DURAL,.78,.35,noise=4,bump=.00056)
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
                k.tube('Duct',[(0,sign*1.06,5.31),(0,sign*1.06,3.08),
                       (0,sign*1.34,2.42),(.39,sign*1.36,1.87),(.48,sign*1.14,1.74)],.217,jacket,f,res=3)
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
            shoe=k.empty('Shoe'+str(i+1),rot=(0,0,t),parent=sic)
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
        skin(ii,'Aft skirt',[(47.634,5.026),(48.57,5.026)],roll,flute=224)
        skin(ii,'Crossbelt',[(48.57,5.026),(49.12,5.026)],b,flute=224)
        skin(ii,'Tank',[(49.12,5.03),(64.63,5.03)],w)
        skin(ii,'Flange',[(64.63,5.025),(66.913,5.025)],w,flute=224)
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
        skin(iii,'Aft skirt',[(72.691,3.296),(74.61,3.296)],off,flute=152)
        skin(iii,'Hydrogen',[(74.61,3.30),(81.955,3.30)],w)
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
    if payload:
        lm=eagle(prefix+'.LM',(0,0,SV_LM_Z),folded=True)
        lm.parent=root
    if 'CSM' in parts:
        csm=columbia(prefix+'.CSM',(0,0,94.232),(0,0,pi),covered='LES' in parts,deployed=False)
        csm.parent=root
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


# Launcher 1 / pad A. Datum is deck at vehicle centre. Columns flare south
# and north, jib parked across the launch axis. Working arm elevations are
# reconstruction stations, measured off the launcher drawing and stack.
PAD_DECK=(41.10,48.80,7.62)
PAD_BASE=-14.326
PAD_WELL=13.70
PAD_STACK=(0.,0.,-1.55)
PAD_TRENCH=(17.7,137.,12.8)
PAD_TOWER=(0.,24.4,115.824)
PAD_ARMS=(24.0,41.1,48.6,50.4,66.2,73.5,85.2,95.95,99.8) # from F-1 exits
PAD_PARK=radians(86)
PAD_RELEASE=(6.4,7.4,7.7,8.4,9.)
PAD_TAIL_ANGLES=(10,170,190)
PAD_Y=9.8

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

def pad39a(prefix='ML1',location=(0,0,0),rotation=(0,0,0),early=False,*,cap=None):
    """1969 pad, trench, tower and mobile launcher. Put saturn at PAD_STACK.
    early=True sets the boarding state. Otherwise arms 1/2/3/9 are safe.
    Key Arm4..8 rotation_euler.z from as built to PAD_PARK. Set Arm1/2
    to their ['connected'] angle for -30/-16.2 if starting earlier.
    Slide Carrier4..8 local Y +0.25 m after 19 mm of rise before the swing.
    Clamp1..4 local Y 0 to +60 deg swings out. Tail1..3 Y 0 to +80 deg.
    Once the jaws are back, rotate Cover2..4 local Y to -80 deg. Cover1 stays open.
    Aft of the damp deck add reflections of your water, exhaust and steam.
    Topography beyond the concrete and all effects belong to the scene.
    """
    k=_Kit(prefix)
    root=k.empty('Pad39A',location,rotation)
    red=k.mat('Lead oxide',OXIDE,.24,.48,noise=12,bump=.0009)
    red2=k.mat('Truss shade','772B20',.3,.45,noise=7,bump=.0007)
    zinc=k.mat('Zinc','95958B',.77,.38,noise=46,bump=.00013)
    cream=k.mat('Cladding',PORCELAIN,.21,.42,noise=17,bump=.0003)
    blue=k.mat('Servicing','598193',.58,.36)
    ochre=k.mat('Machine yellow','E7A43C',.3,.4,noise=19,bump=.0004)
    iron=k.mat('Mill scale','3A4046',.55,.41,noise=31,bump=.0007)
    rubber=k.mat('Hose',CARBON,.05,.6)
    wall=k.mat('Structure','52565A',.54,.53,noise=18,bump=.0005)
    deck=k.mat('Deck','45474A',.5,.44 if early else .23,noise=3,bump=.0007)
    concrete=k.mat('Apron','ADA496',0,.77,noise=8,bump=.003)
    refractory=k.mat('Fireclay','695B53',.08,.7,noise=7,bump=.002)
    chrome=k.mat('Collar',DURAL,.84,.24)
    glass=k.mat('Port','34454E',.54,.11)
    B=k.box
    # Concrete. The pit runs north-south, open on both ends past the base.
    z=PAD_BASE
    for s in (-1,1):
        B('Apron',(s*44.425,0,z-6.46),(71.15,137,12.92),concrete,root,bevel=.10)
        B('Side lining',(s*8.91,0,z-6.5),(.22,136.96,12.8),refractory,root)
    B('Invert',(0,0,z-13.05),(17.74,137,.50),concrete,root)
    for s in (-1,1):
        B('Track',(s*6.78,0,z-12.65),(.36,137,.3),wall,root)
    section=[(-15.,-12.48),(-15.,-11.87),(-11.,-11.42),(-8.,-10.31),(-5.,-8.24),
             (-2.18,-4.83),(-.6,-2.42),(0,-2.16),(.6,-2.42),(2.18,-4.83),
             (5.,-8.24),(8.,-10.31),(11.,-11.42),(15.,-11.87),(15.,-12.48)]
    n=len(section)
    k.mesh('Deflector',[(x,y,z+t) for x in (-7.63,7.63) for y,t in section],
           [(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]+[tuple(range(n)),tuple(reversed(range(n,2*n)))],
           refractory,root,bevel=.05)
    # Rim and structural bays. Leave a real open throat.
    f=_Steel(k,root)
    M=f.member
    for s in (-1,1):
        B('Launch base side',(13.7*s,PAD_Y,-3.86),(13.7,48.8,7.51),iron,root,bevel=.05)
        B('Deck wing',(13.7*s,PAD_Y,-.06),(13.70,48.8,.12),deck,root,bevel=.008)
        for y in (-11.5,8.8,30.1):
            B('Pier',(s*16.5,y,z+3.353),(2.05,2.22,6.706),wall,root,bevel=.1)
            for h in (.19,6.52): B('Bearing',(s*16.5,y,z+h),(2.58,2.73,.38),zinc,root)
            for a in (-1,1):
                M((s*16.5,y,z+.15),(s*16.5,y+a*3.18,-7.58),.27,iron)
        for y in (-4.,22.):
            M((s*10.8,y,z),(s*11.6,y,-7.61),1.4,iron,sides=12)
        for i in range(15):
            y=-14.6+48.8*i/14
            M((s*20.62,y,-7.52),(s*20.62,y,-.10),.22,wall,.27)
        for h in (-.35,-3.81,-7.34):
            M((s*20.6,-14.65,h),(s*20.6,34.27,h),.15,wall,.3)
        M((s*6.81,-6.85,-.1),(s*6.81,6.85,-.1),.19,zinc)
        for i in range(10):
            y=-5.97+i*1.32
            M((s*8.74,y,z-.23),(s*8.4,y,z-.53),.18,zinc,sides=8)
        for i in range(5):
            M((s*(8.8+2.41*i),-14.57,.001),(s*(8.8+2.41*i),34.17,.001),.016,iron,.004)
    for s,y,length in ((-1,-10.725,7.75),(1,20.525,27.35)):
        B('Launch base end',(0,y,-3.86),(13.7,length,7.51),iron,root,bevel=.035)
        B('Deck end',(0,y,-.06),(13.70,length,.12),deck,root,bevel=.008)
        t=y+s*length*.5
        for j in range(15):
            x=41.1*(j/14-.5)
            M((x,t+s*.08,-7.52),(x,t+s*.08,-.1),.22,wall,.26)
        M((-6.85,s*6.81,-.1),(6.85,s*6.81,-.1),.19,zinc)
        for h in (-.28,-3.81,-7.34):
            M((-20.69,t+s*.064,h),(20.69,t+s*.064,h),.15,wall,.3)
    B('Numeral backing',(1.39,-14.896,-3.95),(2.66,.05,5.3),iron,root)
    k.text('Launcher number','1',(1.39,-14.931,-3.95),3.76,cream,root)
    for s in (-1,1):
        for j in range(16):
            y=-14.4+j*3.18
            M((s*20.2,y,0),(s*20.2,y,1.04),.053,wall)
        for h in (.55,1.03):M((s*20.2,-14.4,h),(s*20.2,33.3,h),.042,zinc,sides=8)
        for i in range(3):
            x=s*(18.3-i*.51)
            k.tube('Feed',[(x-1.5*s,-13.,.22),(x,-13.,.22),(x,25.,.22+i*.11),
                           (s*(4.5-i*.51),25.,.22+i*.11),(s*(4.5-i*.51),25.,4)],.16-i*.027,zinc,root)
    # 29 deck jets.
    for j in range(29):
        t=tau*j/29
        r=10.35/max(abs(cos(t)),abs(sin(t)))
        x,y=r*cos(t),r*sin(t)
        M((x,y,0),(x,y,.23),.19,iron,sides=8)
        M((x,y,.2),(x*.981,y*.981,.31),.119,zinc,sides=8)
    # Feed pipes, filled trusses below the platform, and detachable services.
    for s in (-1,1):
        for u in range(12):
            y=-13.5+u*4.06
            M((s*20.83,y,-7.27),(s*20.83,y+3.90,-4.05),.12,wall)
            M((s*20.83,y,-.53),(s*20.83,y+3.90,-3.73),.10,wall)
            for t in (-1,1):
                M((s*20.81,y+1.89,-5.56+t*.56),(s*20.81,y+2.71,-5.56+t*.56),.119,zinc)
        for i in range(4):
            x=s*(15.30+i*.395)
            y=6.1
            M((x,y,z),(x,y,-1.30),.355,zinc if i%2 else wall,sides=12)
            for j in range(8):
                h=z+j*1.56+.42
                M((x,y,h),(x,y,h+.11),.425,iron,sides=12)
        for y in (-8.,18.):
            for d in (-1,1):
                for e in (-1,1):
                    x=s*21.77+d*1.01
                    M((x,y+.95*e,z),(x,y+.71*e,1.17),.137,wall)
            for j in range(5):
                h=z+.05+2.78*j
                M((s*21.77,y-.97,h),(s*21.77,y+.97,h),2.28,wall,.19)
                for d in (-1,1):
                    M((s*22.8,y+d*.86,h),(s*22.8,y-d*.86,h+2.78),.094,wall)
            for d in (-1,1):
                M((s*21.77+d*.31,y-1.,z),(s*21.77+d*.31,y-1.,1.14),.044,iron)
            for j in range(49):
                M((s*21.46,y-1.,z+.32*j),(s*22.08,y-1.,z+.32*j),.034,zinc,sides=6)
    f.flush('Base steel')
    # The fixed anvils carry the vehicle. The jaws pull down from ABOVE,
    # releasing up and out while two pins draw through each die block.
    # Radial sections reconstructed for the lip-to-deck offset in PAD_STACK.
    casting=k.mat('Forged steel','525B60',.62,.43,noise=31,bump=.00045)
    burnish=k.mat('Ground steel','B4AC99',.87,.25,noise=135,bump=.000065)
    covercoat=k.mat('Shield enamel','CFC6AE',.34,.39,noise=47,bump=.00026)
    # Rolled edges, worn zinc and the abraded finish of the anvil.
    cheek=k.mat('Jaw zinc','A5A7A2',.75,.36,noise=97,bump=.00021)
    socketsteel=k.mat('Gunsmoke','343A42',.59,.45,noise=61,bump=.0003)
    for mat,scale in ((casting,1.47),(cheek,1.18),(socketsteel,.93),(burnish,.47),(covercoat,1.32)):
        nodes=mat.node_tree.nodes
        link=mat.node_tree.links.new
        xyz=next(n for n in nodes if n.type=='TEX_COORD').outputs['Object']
        p=nodes['Principled BSDF']
        # Keep the original metal colour under the fine scored finish.
        scratches=_detail_map(mat,prefix,'acg_metal007','rough.jpg',xyz,scale,(-1060,-460),True)
        abrasion=nodes.new('ShaderNodeBump')
        abrasion.location=(-575,-510)
        abrasion.inputs['Strength'].default_value=.49
        abrasion.inputs['Distance'].default_value=.00051 if mat!=burnish else .00012
        abrasion.invert=True
        link(p.inputs['Normal'].links[0].from_socket,abrasion.inputs['Normal'])
        link(scratches,abrasion.inputs['Height'])
        link(abrasion.outputs[0],p.inputs['Normal'])
        tint=nodes.new('ShaderNodeValToRGB')
        tint.location=(-740,465)
        tint.color_ramp.elements[0].position=.055
        tint.color_ramp.elements[1].position=.332
        for n,mult in enumerate((1.08,.77) if mat==covercoat else (1.12,.57)):
            tint.color_ramp.elements[n].color=tuple(v*mult for v in mat.diffuse_color[:3])+(1,)
        link(scratches,tint.inputs[0])
        link(tint.outputs[0],p.inputs['Base Color'])
        finish=p.inputs['Roughness'].links[0].from_node
        finish.location=(-322,310)
        for v,num in ((.05,1),(.36,2),(mat.roughness-.055,3),(mat.roughness+.243,4)):
            finish.inputs[num].default_value=v
        link(scratches,finish.inputs[0])
        link(finish.outputs[0],p.inputs['Roughness'])
    for i in range(4):
        base=k.empty('Anchor'+str(i+1),(0,0,0),(0,0,i*pi*.5),root)
        def plate(name,section,y,width,m,p=base,bevel=.012):
            # Extruded forgings, coordinates in the XZ plane through one shoe.
            n=len(section)
            if sum(x*section[(j+1)%n][1]-z*section[(j+1)%n][0] for j,(x,z) in enumerate(section))<0:
                section=section[::-1]
            v=[(x,y+s*width/2,z) for s in (-1,1) for x,z in section]
            f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
            f.extend((j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n))
            return k.mesh(name,v,f,m,p,bevel=bevel)
        def pin(name,x,y,z,r,w,m,p=base,n=40):
            return k.cyl(name,(x,y,z),r,w,m,p,(pi/2,0,0),n,bevel=min(.005,w*.17))
        B('Tie plinth',(7.66,0,.119),(1.98,1.045,.238),iron,base,bevel=.024)
        plate('Anvil',[(5.066,3.358),(5.066,3.122),(6.896,.204),(7.492,.204),
                       (5.462,3.358)],0,.557,casting,bevel=.032)
        B('Die block',(5.248,0,3.339),(.447,.60,.089),iron,base,bevel=.014)
        B('Valve cabinet',(7.647,0,1.112),(.96,.734,1.762),wall,base,bevel=.036)
        for s in (-1,1):
            die=_csm_shell(k,'Drawing die',[(.115,0),(.115,.045),(.098,.061),(.098,.149),
                     (.084,.1665),(.035,.1665),(.034,.162),(.034,0)],burnish,base,48)
            die.location=(5.218,s*.154,3.3835)
            collar=_csm_shell(k,'Die collar',[(.11,.025),(.12,.028),(.12,.057),
                              (.117,.06),(.094,.06)],casting,base,48)
            collar.location=die.location
            plate('Web',[(6.14,2.54),(6.228,2.707),(6.951,3.241),(7.17,3.241),
                   (8.302,.212),(6.826,.212),(5.073,3.104),(5.084,3.323),
                   (5.448,3.323),(6.09,2.396)],s*.344,.085,casting)
            plate('Rib',[(5.094,3.103),(5.168,3.136),(6.976,.231),(6.83,.231)],
                  s*.394,.034,zinc)
            plate('Recess',[(6.406,2.033),(6.908,2.715),(7.19,2.759),
                   (7.317,2.458),(7.092,.514),(6.856,.514),(6.016,1.962)],
                   s*.387,.009,iron,bevel=.003)
            B('Inspection lip',(7.646,s*.394,1.033),(.602,.055,.998),zinc,base,bevel=.022)
            B('Gasket',(7.646,s*.423,1.033),(.558,.021,.953),rubber,base,bevel=.009)
            B('Inspection door',(7.646,s*.436,1.033),(.523,.023,.919),wall,base,bevel=.009)
            for x in (7.46,7.84):
                for z in (.659,1.413):
                    pin('Fastener',x,s*.452,z,.025,.017,zinc,base,6)
            for x in (7.049,7.502,7.964,8.433):
                k.cyl('Anchor bolt',(x,s*.46,.268),.047,.077,zinc,base,n=6,bevel=.003)
            for d in (0,.064):
                k.tube('Pressure line',[(7.56+d,s*.418,1.64),(7.52+d,s*.418,1.96),
                      (7.401+d,s*.418,2.056),(6.918+d,s*.418,2.056),
                      (6.839+d,s*.418,2.143),(6.839+d,s*.418,2.4)],.017,zinc,base,res=2)
            B('Check valve',(6.863,s*.404,2.404),(.187,.088,.153),iron,base,bevel=.011)
            for j in range(7):
                u=j/6
                pin('Web nut',5.281+1.73*u,s*.408,3.101-2.733*u,.029,.036,burnish,base,6)

        axis=k.empty('Clamp'+str(i+1),(6.43,0,2.4),parent=base)
        jaw=k.empty('Forging',(-6.43,0,-2.4),parent=axis)
        plate('Claw',[(5.124,3.953),(5.291,3.953),(5.374,3.974),(5.443,3.902),
              (5.523,3.605),(6.215,2.248),(6.455,2.177),(6.72,2.43),
              (6.651,2.667),(5.88,4.149),(5.252,4.221),(5.124,4.182)],
              0,.36,casting,jaw,.023)
        B('Toe',(5.22,0,3.953),(.167,.34,.04),burnish,jaw,bevel=.005)
        pin('Trunnion',6.43,0,2.4,.235,.794,iron,jaw)
        details=_Steel(k,jaw)
        bolts=_Steel(k,base)
        for s in (-1,1):
            plate('Jaw cheek',[(5.159,3.988),(5.398,3.988),(5.559,3.593),
                  (6.233,2.347),(6.582,2.601),(5.839,4.108),(5.297,4.181),
                  (5.159,4.146)],s*.193,.045,cheek,jaw)
            plate('Jaw relief',[(5.621,3.632),(6.239,2.55),(6.403,2.637),
                  (5.789,3.937),(5.526,3.965)],s*.215,.017,socketsteel,jaw,.007)
            plate('Web stiffener',[(5.68,3.663),(6.259,2.63),(6.332,2.667),
                  (5.727,3.683)],s*.229,.037,casting,jaw)
            pin('Toe knuckle',5.268,s*.218,4.077,.079,.046,iron,jaw)
            pin('Toe pin',5.268,s*.245,4.077,.051,.02,burnish,jaw)
            pin('Hex socket',5.268,s*.255,4.077,.023,.007,rubber,jaw,6)
            for x,z in ((5.443,4.068),(5.596,4.051),(5.756,4.028)):
                pin('Washer',x,s*.218,z,.033,.006,casting,jaw,32)
                pin('Pin keeper',x,s*.227,z,.026,.035,burnish,jaw,6)
            for j in range(10):
                t=(j+.5)*tau/10
                x,z=6.43+.258*cos(t),2.4+.258*sin(t)
                bolts.member((x,s*.416,z),(x,s*.461,z),.041,zinc,sides=6)
            for j in range(8):
                x,z=5.855+.086*j,3.96-.174*j
                pin('Washer',x,s*.218,z,.026,.006,casting,jaw,32)
                details.member((x,s*.208,z),(x,s*.238,z),.035,burnish,sides=6)
            pin('Bearing',6.43,s*.401,2.4,.306,.066,iron)
            pin('Race',6.43,s*.435,2.4,.201,.036,zinc)
            pin('Hub',6.43,s*.461,2.4,.155,.042,casting,jaw)
            pin('Shaft',6.43,s*.48,2.4,.097,.027,burnish,jaw,8)
            B('Key',(6.43,s*.497,2.4),(.129,.019,.037),iron,jaw,(0,.45,0),.005)
        details.flush('Clamp fixings')
        bolts.flush('Bearing nuts')

        # Curved shield rides outside the twin cheek plates. Separate pivots
        # preserve the open cover on number one after liftoff.
        hinge=k.empty('Cover'+str(i+1),(7.036,0,3.085),parent=base)
        hood=k.empty('Shell',(-7.036,0,-3.085),parent=hinge)
        def arc(r):
            return [(7.036+r*sin(radians(47+2*j)),3.085+r*cos(radians(47+2*j))) for j in range(36)]
        outer=arc(1.535)
        plate('Heat hood',outer+arc(1.506)[::-1],0,.897,covercoat,hood,.004)
        for x,z in (outer[0],outer[-1]):
            pin('Rolled edge',x,0,z,.03,.918,burnish,hood)
        for s in (-1,1):
            plate('Shield cheek',arc(1.52)+[(7.044,2.959),(6.961,3.077),(6.974,3.166)],
                  s*.433,.038,covercoat,hood)
            k.tube('Hood lap',[(x,s*.458,z) for x,z in arc(1.472)],.009,zinc,hood)
            pin('Shield boss',7.036,s*.424,3.085,.125,.107,casting,hood)
            pin('Shield hinge',7.036,s*.477,3.085,.067,.036,burnish,hood,8)
    for i,deg in enumerate(PAD_TAIL_ANGLES):
        base=k.empty('Mast'+str(i+1),(0,0,0),(0,0,radians(deg)),root)
        B('Pedestal',(7.65,0,.85),(1.4,1.38,1.70),wall,base,bevel=.091)
        for s in (-1,1):
            for t in (-1,1):
                k.rod('Column',(7.65+s*.625,t*.59,1.64),(7.2+s*.34,t*.48,5.15),.073,iron,base)
            for u in range(3):
                for d in (-1,1):
                    k.rod('Mast web',(7.65-.15*u+d*(.6-.087*u),s*.5,1.6+1.16*u),
                          (7.5-.15*u-d*(.513-.087*u),s*.5,2.76+1.16*u),.044,iron,base,n=8)
        B('Hood',(7.25,0,5.83),(2.01,1.55,1.69),wall,base,(0,.305,0),.25)
        B('Face',(6.25,0,5.96),(.085,1.10,1.19),rubber,base,(0,.305,0),.03)
        tail=k.empty('Tail'+str(i+1),(7.06,0,4.55),parent=base)
        for s in (-1,1):
            k.rod('Stem',(0,s*.23,0),(-1.86,s*.28,.19),.138,zinc,tail)
        B('Connector',(-1.88,0,.19),(.23,1.13,.73),iron,tail,bevel=.061)
        for j in range(4):
            a=-.39+j*.26
            k.tube('Hose',[(-.12,a,-.29),(-.8,a,-.55),(-1.68,a,-.46),(-1.8,a,.08)],.057,rubber,tail)
    # Tower. Main columns, chevrons, elevator run, stair flights, manifold.
    mast=k.empty('Tower',(0,24.4,0),parent=root)
    f=_Steel(k,mast)
    M=f.member
    levels=[0.,7.62,15.24,24.38,30.48,36.58,42.67,48.77,54.86,60.96,67.06,73.15,79.25,85.34,91.44,97.54,103.63,109.73,115.824]
    def span(h):return 6.10+3.34*max(0,1-h/24.38)
    for i,h in enumerate(levels[1:]):
        lo=levels[i]
        a,b=span(lo),span(h)
        paint=wall if i==0 else red
        B('Platform',(0,0,h-.175),(2*b+.25,2*b+.25,.32),iron,mast,bevel=.025)
        B('Elevator',(0,1.66,(h+lo)/2),(3.36,4.1,h-lo),red2,mast)
        for s in (-1,1):
            for t in (-1,1):
                M((a*s,a*t,lo),(b*s,b*t,h),.57,paint,.65)
                M((s*b,t*b,h-.31),(0,t*b,h-.31),.29,paint,.56)
                M((t*b,s*b,h-.31),(t*b,0,h-.31),.28,paint,.54)
                M((s*a,t*a,lo),(0,t*b,h-.43),.285,paint)
                M((t*a,s*a,lo),(t*b,0,h-.43),.28,paint)
                M((s*1.82,t*1.94+1.66,lo),(s*1.82,t*1.94+1.66,h),.14,iron)
            for d in range(8):
                x=(d/7-.5)*2*b
                M((x,s*b,h),(x,s*b,h+1.05),.049,paint)
                M((s*b,x,h),(s*b,x,h+1.05),.049,paint)
            for dz in (.55,1.05):
                M((-b,s*b,h+dz),(b,s*b,h+dz),.039,zinc)
                M((s*b,-b,h+dz),(s*b,b,h+dz),.039,zinc)
        for flight in (0,1):
            s=(-1)**flight
            x=-3.96+.72*s
            z0=lo+(h-lo)*flight/2
            for d in (-.58,.58):
                M((x+d,-s*2,z0),(x+d,s*2,z0+(h-lo)/2),.116,red2,.2)
                M((x+d,-s*2,z0+.94),(x+d,s*2,z0+.94+(h-lo)/2),.046,zinc)
            for j in range(17):
                y=s*(4*j/17-2)
                u=z0+j*(h-lo)/34
                M((x-.63,y,u),(x+.63,y,u),.26,wall,.065)
                if j%4==0:M((x+.58,y,u),(x+.58,y,u+.94),.035,red)
            M((-5.33,s*2.41,z0+(h-lo)/2),(-2.61,s*2.41,z0+(h-lo)/2),.9,wall,.1)
        for j in range(7):
            x=2.55+.46*j
            r=.18 if j%2 else .315
            M((x,-3.71,lo),(x,-3.71,h),r,zinc if j<5 else cream,sides=12)
            for u in (lo+.57,h-.7): M((x,-3.71,u),(x,-3.71,u+.081),r+.065,iron,sides=12)
        if i%2:
            B('Cabinet',(4,3.85,lo+1.31),(2.6,2.53,2.62),wall,mast,bevel=.052)
            B('Door',(5.321,3.84,lo+1.36),(.06,1.16,2.24),red2,mast)
    # Ladder cages, feed risers and brackets. The back of each platform
    # remains visible between the conduits.
    for sx in (-1,1):
        for j in range(6):
            x=sx*(.66+j*.57)
            M((x,-4.66,0),(x,-4.66,112.),.213 if j%3 else .39,iron if j%2 else zinc,sides=10)
            for h in levels[1:-1]:
                M((x,-4.66,h-1.4),(x,-4.66,h-.91),.28 if j%3 else .45,red2,sides=10)
                M((x,-4.66,h+.13),(x,-4.66,h+.25),.318 if j%3 else .55,zinc,sides=10)
        for d in (-1,1):
            M((sx*6.29,d*.42+3.22,15.4),(sx*6.29,d*.42+3.22,116.78),.055,red)
        for j in range(304):
            h=15.48+.331*j
            M((sx*6.29,2.8,h),(sx*6.29,3.64,h),.038,zinc,sides=6)
            if j%3==0:
                M((sx*6.87,2.8,h),(sx*6.87,3.64,h),.035,red)
                for d in (-1,1):
                    M((sx*6.29,3.22+.42*d,h),(sx*6.87,3.22+.42*d,h),.038,red)
        for h in levels[3:]:
            for t in (-1,1):
                M((sx*6.32,t*6.10,h-.31),(sx*6.32,t*6.10,h+.38),.405,red,.887)
            M((sx*6.11,-5.96,h-1.),(sx*6.11,-3.4,h-.18),.18,red2)
            M((sx*.21,-6.19,h-.31),(sx*1.2,-6.19,h-.31),.09,red2,.74)
    f.flush('Tower')
    # Swing arms. Rotations about the vertical hinge are in tower space.
    for i,(station,r0) in enumerate(zip(PAD_ARMS,(5.07,5.07,5.07,5.19,5.07,3.34,3.34,1.995,2.03)),1):
        h=station+PAD_STACK[2]
        x=.78 if i!=3 else -.78
        y=16.28
        ang=-atan2(x,y-r0)
        L=sqrt(x*x+(y-r0)**2)
        parked=i==3 or (not early and i in (1,2,9))
        a0=-PAD_PARK if i==3 else PAD_PARK
        arm=k.empty('Arm'+str(i),(x,y,h),(0,0,a0 if parked else ang),root)
        arm['connected']=ang
        arm['safe']=a0
        k.cyl('Kingpin',(0,0,0),.38,2.52,red2,arm,bevel=.044)
        for u in (-.95,.95):
            k.cyl('Journal',(0,0,u),.49,.19,zinc,arm)
            B('Hinge',(x,y+1.06,h+u),(.86,2.5,.28),red,root)
        f=_Steel(k,arm)
        M=f.member
        end=L-(3.66 if i==9 else .74)
        for j in range(5):
            x0=-.57+j*.281
            k.tube('Return',[(x0,-end*.19,-.55),(x0,-end*.84,-.55),(x0,-end*.89,-.41),
                             (x0,-end*.92,.03)],.089,rubber if j%2 else zinc,arm)
        for j in range(23):
            u=-end*(j+.4)/23
            for d in (-1,1):
                M((d*.982,u,-.684),(d*1.019,u,-.684),.062,zinc,sides=6)
        for s in (-1,1):
            for t in (-.72,.35):
                M((s*.9,0,t),(s*.9,-end,t),.16,red,.20)
            for j in range(10):
                u=-end*j/9
                M((s*.9,u,-.74),(s*.9,u,1.11),.082,red)
                if j<9:
                    M((s*.9,u,-.72),(s*.9,u-end/9,.35),.091,red)
                M((s*.9,u,-.38),(0,u,-.38),.074,red2)
            M((s*.9,0,1.11),(s*.9,-end,1.11),.046,zinc,sides=8)
            M((s*.9,0,.74),(s*.9,-end,.74),.041,red,sides=8)
        B('Walkway',(0,-end/2,-.34),(1.82,end,.096),wall,arm)
        for j in range(4):
            d=(-1 if j%2 else 1)
            x1=d*(1.07+.175*(j//2))
            z1=.08+.46*(j//2)
            M((x1,0,z1),(x1,-end,z1),.21 if j>=2 else .29,cream if j==0 else zinc,sides=12)
            for u in range(7):
                v=-end*(u+.55)/7
                M((x1,v,z1),(x1,v-.077,z1),.281 if j>=2 else .365,iron,sides=12)
                M((x1,v,z1),(d*.86,v,-.24),.082,red)
        for d in (-1,1):
            B('Plate',(d*1.421,-end*.56,-.12),(.036,1.,.87),cream,arm)
            for u in (-.37,.37): M((d*.89,-end*.56+u,-.27),(d*1.415,-end*.56+u,-.27),.043,zinc)
            k.text('Number',str(i),(d*1.450,-end*.56,-.12),.66,iron,arm,(pi/2,0,d*pi/2))
        B('Top plate',(0,-end*.63,-.284),(1.27,1.27,.012),cream,arm)
        k.text('Arm ID',str(i),(0,-end*.63,-.274),.96,iron,arm,(0,0,pi))
        if i==9:
            B('White room',(0,-L+1.94,.08),(3.03,3.88,2.67),cream,arm,bevel=.20)
            B('Seal',(0,-L-.246,.03),(1.52,.793,1.13),rubber,arm,bevel=.117)
            for s in (-1,1):
                for v in (1.44,2.47):
                    B('Window trim',(s*1.515,-L+v,.25),(.04,.59,.64),iron,arm,bevel=.018)
                    B('Window',(s*1.544,-L+v,.25),(.023,.52,.57),glass,arm,bevel=.01)
                for v in (.48,3.2):
                    B('Join',(s*1.519,-L+v,0),(.04,.063,2.41),zinc,arm)
            M((-.52,-end,-1.2),(-.52,-end+3,-.41),.22,red)
            for s in (-1,1):
                M((1.27*s,-L+.17,-1.22),(1.27*s,-L+3.78,-1.22),.16,red)
                M((1.27*s,-L+3.75,-1.22),(.87*s,-end+2.14,-.65),.16,red)
                for j in range(23):
                    v=-L+.32+j*.147
                    for t in (-1,1):
                        M((s*1.519,v,t*1.012),(s*1.529,v,t*1.012),.023,zinc,sides=6)
                for j in range(7):
                    v=.35+j*.475
                    M((s*1.458,-L+v,1.34),(0,-L+v,1.34),.054,cream,.04)
                B('Vent bank',(s*1.526,-L+2.86,-.585),(.028,.51,.473),zinc,arm)
                for j in range(10):
                    M((s*1.553,-L+2.63,-.8+j*.046),(s*1.553,-L+3.09,-.8+j*.046),.035,cream,.02)
            k.tube('Flex lead',[(-.15,-L+3.7,1.38),(.84,-L+3.75,1.45),
                         (1.19,-L+4.02,1.36),(1.19,-L+4.34,.5)],.079,rubber,arm)
        else:
            carrier=k.empty('Carrier'+str(i),parent=arm)
            B('Service face',(0,-L+.47,0),(1.83,.65,1.24),wall,carrier,bevel=.075)
            for j in range(7):
                d=-.69+j*.23
                k.rod('Coupler',(d,-L+.36,0),(d,-L-.08,0),.093,chrome,carrier)
                k.tube('Flex',[(d,-end+.78,-.43),(d,-end+.87,.63),(d,-end+.58,1.03),
                               (d,-end+.19,1.21),(d,-L+.43,.97),(d,-L+.49,.40)],.067,
                       rubber if j%2 else zinc,arm)
            for s in (-1,1):
                k.tube('Jumper',[(s*1.12,-end+.71,.18),(s*1.28,-end+.71,.88),
                       (s*1.19,-end,1.49),(s*.76,-L+.49,1.50),(s*.69,-L+.51,.59)],.105,cream,arm)
                M((s*.86,-end,-.35),(s*.5,-L+.49,.26),.16,red)
        f.flush('Lattice')
    # Split foam cover over the Q-ball, removed just before start.
    if (early if cap is None else cap):
        foam=k.mat('Foam','DBDAD0',0,.89,noise=165,bump=.00061)
        for side in (-1,1):
            pivot=k.empty('Cap W' if side<0 else 'Cap E',(0,0,109.034),parent=root)
            arc=[(r*cos(q*pi/32)*side,r*sin(q*pi/32),h)
                 for r,h in ((.174,-.22),(.17,.018),(.139,.074),(.07,.112))
                 for q in range(-16,17)]
            faces=[(j,j+1,j+34,j+33) for i in range(3) for j in range(i*33,i*33+32)]
            faces.append(tuple(range(99,132)))
            k.mesh('Foam guard',arc,faces,foam,pivot,True)
            k.tube('Lanyard',[(side*.145,0,0),(side*.18,.02,.41),(side*.046,0,.81)],.012,iron,pivot)
        k.tube('Retrieve',[(0,0,109.81),(0,17,114.2),(0,24.4,116.)],.016,iron,root)
    # Crosswise crane and slide wires.
    crane=k.empty('Hammerhead',(0,24.4,115.824),parent=root)
    k.cyl('Turntable',(0,0,.39),3.41,.78,iron,crane)
    B('Machinery',(6.01,0,2.25),(10.49,5.04,3.57),ochre,crane,bevel=.64)
    for j in range(9):B('Rib',(1.6+j*1.08,0,2.14),(.08,5.16,3.31),ochre,crane,bevel=.037)
    f=_Steel(k,crane)
    M=f.member
    for s in (-1,1):
        M((-25.91,s*1.24,.72),(9,s*1.24,.72),.29,red)
        for j in range(13):
            a=-25.91+2.2*j
            b=a+2.2
            u=1.69+.265*j
            M((a,s*1.24,u),(b,s*1.24,u+.265),.21,red)
            M((a,s*1.24,u),(a,s*1.24,.72),.145,red)
            M((a,s*1.24,.72),(b,s*1.24,u+.265),.143,red)
            M((a,s*1.24,.72),(a,0,.72),.14,red)
        M((-24,s*1.21,1.43),(-1.,s*1.21,6.22),.05,iron,sides=8)
        M((-22,s*.13,.66),(-22,s*.13,-2.),.042,iron,sides=8)
    M((0,0,3.8),(0,0,16.28),.21,red,sides=10)
    M((0,0,15.65),(0,0,17.45),.076,zinc,sides=8)
    f.flush('Jib')
    for j in range(3):
        k.tube('Slide cable',[(-5.87,21+j*.41,97.63),(-200,21+j*.47,64.2),
                (-424,21+j*.51,30.1),(-760,21+j*.55,-18.4)],.019,iron,root)
    return root



# Low country backing beyond the launcher. The ponds, storage area,
# slab grid, shore and service roads are a blocking reconstruction.
PAD_SEA=-28.956
PAD_GRADE=-27.126
CAPE_TANKS=((-312.54,312.54,10.84),(312.54,312.54,10.84))
CAPE_PONDS=((-47.,197.,45.72,76.20),(47.,197.,45.72,76.20))

def cape(prefix='Cape', location=(0,0,0), rotation=(0,0,0)):
    """Optional common A/B backing. Align with pad39a. Includes a 5% south
    ramp, concrete flares, blast exits, light poles, distant water and scrub.
    Leave sky, aerial haze and high-detail near vegetation to the scene.
    """
    k=_Kit(prefix)
    root=k.empty('Surround',location,rotation)
    z=PAD_BASE
    lo=PAD_GRADE
    grey=k.mat('Road','7D7870',.04,.73,noise=.94,bump=.005)
    light=k.mat('Concrete','ADA496',0,.77,noise=8,bump=.003)
    pale=k.mat('Gravel','AC9E81',.02,.78,noise=3,bump=.014)
    zinc=k.mat('Metal','878684',.62,.38)
    white=k.mat('Tank',PORCELAIN,.16,.49)
    water=k.mat('Atlantic','1C4152',.18,.201,noise=.48,bump=.042)
    shrub=k.mat('Palmetto','495138',.0,.93,noise=.44,bump=.53)
    nt=shrub.node_tree
    field=nt.nodes.new('ShaderNodeTexNoise')
    field.location=(-899,404)
    field.inputs['Scale'].default_value=.0097
    field.inputs['Detail'].default_value=8
    field.inputs['Roughness'].default_value=.682
    nt.links.new(next(a for a in nt.nodes if a.type=='TEX_COORD').outputs['Object'],field.inputs[0])
    r=nt.nodes.new('ShaderNodeValToRGB')
    r.location=(-606,438)
    ramp=r.color_ramp
    ramp.elements[0].position=.28
    ramp.elements[0].color=_rgba('232E2E')
    ramp.elements[1].position=.72
    ramp.elements[1].color=_rgba('9C865E')
    ramp.elements.new(.50).color=_rgba('484E34')
    nt.links.new(field.outputs[0],r.inputs[0])
    nt.links.new(r.outputs[0],nt.nodes.get('Principled BSDF').inputs['Base Color'])
    B=k.box
    f=_Steel(k,root);M=f.member
    def quad(name,points,mat):
        return k.mesh(name,points,[(0,1,2,3)],mat,root)
    B('Sea',(0,0,PAD_SEA-1),(40000,40000,2),water,root)
    # Widely separated flat islands and two sinuous strips of coast.
    vv=[];ff=[]
    for j in range(101):
        y=-6800+136*j
        x=1140-y*.295+77*sin(.003*y)+33*sin(.00423*y+.27)
        v=-2450-184*sin(.003*y+.1)-61*cos(.002*y)
        vv.extend(((v,y,lo-.06),(x-60,y,lo-.06),(x,y,lo-.06),(x+57,y,PAD_SEA-.3)))
        if j:
            i=4*j
            ff.extend(((i-4,i-3,i+1,i),(i-3,i-2,i+2,i+1),(i-2,i-1,i+3,i+2)))
    coast=k.mesh('Merritt Island',vv,ff,shrub,root)
    coast.data.materials.append(pale)
    coast.data.polygons.foreach_set('material_index',[0,0,1]*100)
    B('Far bank',(-6830,0,lo-1.04),(5000,16100,2.),shrub,root)
    B('Causeway',(-3345,0,lo+.42),(3260,16,1.4),grey,root)
    for x,y,w,h in CAPE_PONDS:
        B('Bund',(x,y,lo+.12),(w+8,h+8,.24),pale,root)
        B('Retention',(x,y,lo+.231),(w,h,.025),water,root)
    # Long roads broken at the apron and crossed by the crawlerway.
    for d in (-1,1):
        for t in (-1,1):
            M((d*177,t*101,lo),(d*101,t*177,lo),8.1,grey,.26)
            M((d*136,t*142,lo+.034),(d*310,t*311,lo+.034),7.6,grey,.24)
        M((d*177,-101,lo),(d*177,101,lo),8.1,grey,.26)
        M((-101,d*177,lo),(101,d*177,lo),8.1,grey,.26)
        M((d*274,-1356,lo),(d*274,1051,lo),7.2,grey,.24)
        M((d*312,280,lo),(d*143,102,lo),.93,white,sides=10)
        M((d*143,102,lo),(d*94,51,z-.25),.93,white,sides=10)
        for i in range(4):
            x=d*(104+i*26)
            B('Servicing',(x,-191.,lo+2.28),(16,9.53,4.48),white,root)
            B('Roof',(x,-191.,lo+4.58),(16.51,10.2,.28),grey,root)
        # Ramp against the two long sides. Leave the central pit open.
        quad('Bank',[(d*80.,-68.5,z),(d*80.,68.5,z),(d*137.,83.,lo),(d*137.,-83.,lo)],light)
        for side in (-1,1):
            a=(d*8.85,side*68.5,z);b=(d*80.,side*68.5,z)
            c=(d*137.,side*83.,lo);e=(d*77.,side*131.,lo)
            quad('Shoulder',[a,b,c,e],light)
            quad('Trench cheek',[a,e,(d*8.85,side*131.,lo),(d*8.85,side*68.5,lo)],grey)
            M((d*8.85,side*68.5,z),(d*8.85,side*133.,lo),.31,white)
        for i in range(20):
            M((d*80,-66+6.8*i,z+.006),(d*137,(-66+6.8*i)*1.212,lo+.006),.043,grey,.015)
    M((-39.,-68.5,z-.44),(-39.,-324.5,lo-.44),33.,light,.9)
    M((39.,-68.5,z-.44),(39.,-324.5,lo-.44),33.,light,.9)
    for d in (-1,1):
        M((d*38.,-324.5,lo+.033),(d*38.,-628.,lo+.033),32.,pale,.2)
        M((d*49.,-68.5,z+.07),(d*49.,-324.5,lo+.07),.26,white)
        M((d*43.,-68.5,z+.04),(d*43.,-324.5,lo+.04),5.,pale,.1)
        M((d*33.,-68.5,z+.04),(d*33.,-324.5,lo+.04),5.,pale,.1)
    for x,y,r in CAPE_TANKS:
        B('Cryogenic storage',(x,y,lo+.12),(72,68,.3),light,root)
        k.ball('Sphere',(x,y,lo+14.01),r,white,root,n=52)
        k.cyl('Collar',(x,y,lo+24.87),1.84,.54,grey,root)
        for j in range(12):
            dx,dy=7.9*cos(j*pi/6),7.9*sin(j*pi/6)
            M((x+dx,y+dy,lo),(x+dx,y+dy,lo+10),.49,zinc,sides=8)
            M((x+dx,y+dy,lo+6.6),(x+dx,y+dy,lo+8.1),.72,grey,sides=8)
    for x in (-73,73):
        for y in (-61,-19,31,62):
            M((x,y,z),(x,y,z+19.),.24,zinc,sides=12)
            M((x-1.5,y,z+18.8),(x+1.5,y,z+18.8),.14,zinc)
            for t in (-1,0,1):
                B('Hood',(x+.94*t,y,z+18.63),(.67,.71,.8),grey,root,(0,-.4,0),.063)
                B('Beam glass',(x+.94*t,y-.38,z+18.63),(.61,.07,.73),white,root,(0,-.4,0))
    f.flush('Ground')
    return root



# IV pressure garment and insignia. Face -Y, +Z up, crew right is -X.
IVA_EYE = (0.,-.104,1.62)
IVA_WRIST_R = (-.265,-.131,1.008)
IVA_WRIST_L = ( .265,-.131,1.008)
IVA_GRIP = (.042,-.188,0.)
IVA_PRESS = (0.,-.253,.036)
IVA_RING_D = .115
IVA_HELMET_D = .334
IVA_FLAG_H = .052
IVA_PATCH_D = .093
IVA_COUPLING_RED = 'A71428'
IVA_COUPLING_BLUE = '144A89'


def _iva_patch(k,root,mission):
    """Locally drawn 1969 patches, front -Y. Layered thread and cloth."""
    def dye(name,c):
        return k.mat(name,c,.06,.58,noise=1880,bump=.000052)
    gold=dye('Ochre','D4A04B')
    ivory=dye('Cream','E5E3D9')
    sky=dye('Blue','245A8C' if mission else '183777')
    black=dye('Night','10161A')
    red=dye('Vector','C92239')
    rad=IVA_PATCH_D/2
    def disk(name,r,d,mat):
        return k.cyl(name,(0,-d,0),r*rad,.00028,mat,root,(pi/2,0,0),n=96)
    def plane(name,pp,d,m):
        if sum(x*b-y*a for (x,y),(a,b) in zip(pp,pp[1:]+pp[:1]))<0:
            pp=list(reversed(pp))
        return k.mesh(name,[(x*rad,-.00044-.00004*d,y*rad) for x,y in pp],
                      [tuple(range(len(pp)))],m,root)
    def thread(name,pp,d,r,m,close=False):
        return k.tube(name,[(x*rad,-.00044-.00004*d,y*rad) for x,y in pp],
                      r*rad,m,root,cyclic=close)
    def ellipse(x,z,a,b,n=36):
        return [(x+a*cos(tau*i/n),z+b*sin(tau*i/n)) for i in range(n)]
    if not mission:
        disk('Meatball',1,.0001,sky)
        thread('Seam',ellipse(0,0,.991,.991,96),0,.008,sky,True)
        import random
        rng=random.Random(1959)
        stars=[]
        for _ in range(68):
            t=rng.uniform(0,tau)
            r=.92*sqrt(rng.random())
            x,z=cos(t)*r,sin(t)*r
            u=rng.uniform(.004,.014)
            stars.extend([(x*rad,-.0005,(z+u)*rad),((x+u)*rad,-.0005,z*rad),
                          (x*rad,-.0005,(z-u)*rad),((x-u)*rad,-.0005,z*rad)])
        k.mesh('Starfield',stars,[(x+3,x+2,x+1,x) for x in range(0,len(stars),4)],ivory,root)
        for x,z in ((-.53,.473),(-.18,.778),(.378,.372),(.65,-.364),(-.31,-.658)):
            plane('Glint',[(x-.037,z),(x-.006,z+.007),(x,z+.052),(x+.006,z+.007),
                           (x+.037,z),(x+.006,z-.007),(x,z-.052),(x-.006,z-.007)],2,ivory)
        thread('Orbit',[(.757*cos(i*tau/96)+.25*sin(i*tau/96),
                         -.574*cos(i*tau/96)+.30*sin(i*tau/96)) for i in range(96)],3,.008,ivory,True)
        plane('Red wing',[(-1.09,-.448),(-.78,-.245),(-.43,-.044),(.316,.235),(.78,.428),
                           (1.18,.70),(.96,.44),(.548,.215),(.11,.09),(-.475,-.084),
                           (-.839,-.30)],5,red)
        thread('Swept edge',[(1.158,.683),(.71,.331),(.181,-.179),(-.154,-.526),
                             (-.481,-.791),(-.699,-.913)],6,.012,red)
        # Drawn serifs keep the 1959 insignia independent of installed fonts.
        def serif(x0):
            for x in (x0,x0+.284):
                plane('Serif',[(x-.063,-.168),(x+.066,-.168),(x+.038,-.141),
                               (x-.028,-.141)],10,ivory)
        x=-.784
        serif(x)
        for v in (x,x+.284):
            plane('Stem',[(v-.017,-.16),(v+.019,-.16),(v+.019,.163),(v-.017,.163)],11,ivory)
            plane('Top',[(v-.058,.174),(v+.059,.174),(v+.028,.146),(v-.027,.146)],10,ivory)
        plane('N',[(x-.025,.166),(x+.082,.166),(x+.299,-.168),(x+.198,-.168)],12,ivory)
        for x in (-.382,.458):
            serif(x)
            plane('A',[(x-.019,-.161),(x+.100,.162),(x+.183,.162),(x+.316,-.161),
                       (x+.193,-.161),(x+.108,.081),(x+.021,-.161)],11,ivory)
            plane('Bar',[(x+.035,-.063),(x+.219,-.063),(x+.219,-.031),(x+.035,-.031)],12,ivory)
        plane('S',[(.304,.155),(.247,.171),(.134,.17),(.081,.129),(.064,.062),
                   (.094,.018),(.245,-.053),(.26,-.106),(.221,-.135),(.161,-.130),
                   (.081,-.057),(.081,-.162),(.148,-.168),(.269,-.16),(.329,-.101),
                   (.33,-.03),(.299,.012),(.147,.082),(.142,.119),(.205,.147),
                   (.25,.124),(.304,.071)],12,ivory)
        thread('Orbit front',[(.757*cos(i*tau/96)+.25*sin(i*tau/96),
                               -.574*cos(i*tau/96)+.30*sin(i*tau/96)) for i in range(5,19)],18,.009,ivory)
    else:
        disk('Edge',1,.0001,black)
        thread('Gold braid',ellipse(0,0,.968,.968,96),0,.019,gold,True)
        thread('Blue braid',ellipse(0,0,.929,.929,96),0,.014,sky,True)
        for c,a in zip('APOLLO 11',(-34,-25,-16,-7,1,10,18,25,32)):
            if c==' ':
                continue
            a=radians(a)
            k.text('Mission',c,(rad*.787*sin(a),-.00079,rad*.787*cos(a)),
                   rad*.142,gold,root,(pi/2,a,0))
        plane('Earth',ellipse(-.441,.36,.168,.176),2,sky)
        plane('Terminator',[(-.586,.442),(-.54,.489),(-.438,.532),(-.5,.465),(-.516,.372),
              (-.494,.291),(-.424,.194),(-.509,.209),(-.585,.278),(-.616,.36)],3,black)
        for j in range(3):
            thread('Cloud',[(-.484+.045*j,.446-.09*j),(-.422+.038*j,.455-.09*j),
                   (-.381+.035*j,.435-.09*j),(-.357+.028*j,.458-.09*j)],4,.012,ivory)
        plane('Lunar limb',[(-.794,-.431),(-.422,-.404),(.32,-.415),(.794,-.448)]+
              [(.907*cos(radians(a)),.907*sin(radians(a))) for a in range(-30,-151,-4)],3,ivory)
        shadow=dye('Shaded mare','797477')
        for x,z,s in ((-.154,-.724,.211),(.472,-.615,.109),(-.534,-.562,.106),
                      (.115,-.535,.079),(.174,-.792,.070),(-.491,-.681,.044)):
            plane('Rim',ellipse(x,z,s*1.12,s*.38),4,shadow)
            plane('Bowl',ellipse(x+.011,z+.002,s*.77,s*.24),5,black)
        sienna=dye('Warm feathers','85513C')
        brown=dye('Dark feathers','482B25')
        green=dye('Olive','326654')
        for j in range(6):
            z=.461-.052*j
            x=.637+.084*sin(j*.852)
            plane('Primary',[(.101,.195),(.252,z-.055),(.431,z+.01),(x,z+.05),
                   (x+.039,z+.018),(.417,z-.067),(.217,z-.135),(.125,.072)],6+j,sienna)
            thread('Quill',[(x+.01,z+.019),(.472,z-.028),(.298,z-.082),(.174,.118)],8+j,.01,brown)
            x=-.457+.036*j
            z=-.332-.084*sin(j)
            plane('Primary',[(-.348,.019),(x-.061,-.143),(x-.04,z),(x,z-.023),
                   (x+.064,-.2),(-.209,-.008)],6+j,sienna)
            thread('Quill',[(x,z),(x+.017,-.219),(-.299,.008)],7+j,.012,brown)
        plane('Flight',[(-.294,.116),(.037,.141),(.087,.324),(.165,.399),(.364,.425),
              (.338,.271),(.407,.168),(.312,-.083),(.219,-.156),(.091,-.102),
              (.31,-.283),(.349,-.351),(.201,-.446),(.079,-.423),(-.025,-.383),
              (-.095,-.432),(-.146,-.412),(-.08,-.246),(-.209,-.038)],16,brown)
        for j in range(5):
            thread('Tail',[(.119,-.221),(.27-j*.039,-.313-j*.024)],17,.016,shadow)
            thread('Wing',[(.123,.161-j*.045),(.196,.13-j*.05),(.246,.086-j*.056)],18,.012,sienna)
        plane('Bald head',[(-.298,.076),(-.233,.136),(-.131,.147),(-.045,.117),
               (-.077,.075),(-.033,.047),(-.082,.028),(-.029,.014),(-.139,-.043),
               (-.219,.005),(-.304,.011)],20,ivory)
        plane('Beak',[(-.283,.049),(-.326,.013),(-.324,-.03),(-.277,-.041),(-.299,-.019),
               (-.238,.019)],21,gold)
        plane('Eye',ellipse(-.235,.058,.011,.012,8),21,black)
        thread('Branch',[(-.403,-.497),(-.144,-.508),(.206,-.505)],21,.008,green)
        for i in range(8):
            x=-.357+.074*i
            for j in (-1,1):
                plane('Leaf',[(x,-.501),(x+.029,-.507+.039*j),(x+.09,-.512+.063*j),
                       (x+.065,-.509+.025*j)],22,green)
        for x in (-.095,.019):
            thread('Claw',[(x,-.395),(x-.023,-.469),(x-.067,-.501),(x-.041,-.533)],23,.017,gold)
    return root


def nasa_patch(prefix='NASA',location=(0,0,0),rotation=(0,0,0)):
    """Round blue 1969 insignia, 93 mm disk facing -Y."""
    k=_Kit(prefix)
    return _iva_patch(k,k.empty('Badge',location,rotation),False)


def mission_patch(prefix='Apollo',location=(0,0,0),rotation=(0,0,0)):
    """Apollo 11 emblem, 93 mm cloth badge facing -Y."""
    k=_Kit(prefix)
    return _iva_patch(k,k.empty('Badge',location,rotation),True)


def _iva_loft(k,name,par,mat,sections,reference=(1,0,0),fold=0,
              cycles=6,n=36,steps=5,seed=0,ribs=0):
    """Smooth variable-section sweep, parallel transported down the limb.
    A section is (x,y,z,semiwidth,semidepth). Optional moving fold line.
    """
    rows=[]
    for i in range(len(sections)-1):
        p,q,r,s=[sections[min(len(sections)-1,max(0,j))] for j in (i-1,i,i+1,i+2)]
        for j in range(steps):
            t=j/steps
            vals=tuple(b+.5*t*((c-a)+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))
                       for a,b,c,d in zip(p,q,r,s))
            rows.append(vals)
    rows.append(sections[-1])
    points=[Vector(v[:3]) for v in rows]
    axis=Vector(reference)
    rings=[]
    for i,(center,row) in enumerate(zip(points,rows)):
        tangent=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        if abs(tangent.dot(axis))>.989:
            axis=Vector((0,1,0)) if abs(tangent.y)<.8 else Vector((0,0,1))
        other=tangent.cross(axis).normalized()
        axis=other.cross(tangent).normalized()
        t=i/(len(rows)-1)
        ring=[]
        for j in range(n):
            a=tau*j/n
            u=sin(t*pi)**.59
            d=0.
            if fold:
                f=cycles*tau*t + seed + 2.15*sin(2*a+4.8*t+seed)+1.43*cos(a-13*t)+sin(4*a-6*t)
                d=fold*u*(.46*sin(f)+.18*sin(2*f-.79)+.135*cos(1.6*f+3*a)+
                          .23*cos(4*a-9*t)+.15*sin(9*a+4*t)+.095*sin(15*a-6*t))
            if ribs:
                d+=ribs*u*cos(tau*t*(len(rows)//4))
            ring.append(center+axis*((row[3]+d)*cos(a))+other*((row[4]+d)*sin(a)))
        rings.append(ring)
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
           for i in range(len(rows)-1) for j in range(n)]
    faces.extend([tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))])
    k.mesh(name,[p for ring in rings for p in ring],faces,mat,par,smooth=True)
    return rings


def _iva_fabric(k):
    cloth=k.mat('Beta cloth',PORCELAIN,.064,.54,noise=860,bump=.000127)
    cotton=k.mat('Cotton tape','EBE5D5',.012,.64,noise=990,bump=.000132)
    thread=k.mat('Topstitch','B1AB9C',.04,.58)
    steel=k.mat('Chrome','D7DBDA',.87,.204,noise=115,bump=.000034)
    for m in (cloth,cotton):
        nd=m.node_tree.nodes
        if nd.get('Weave'):
            continue
        lk=m.node_tree.links.new
        bs=nd.get('Principled BSDF')
        bs.inputs['Sheen Weight'].default_value=.16
        coords=next(n for n in nd if n.type=='TEX_COORD')
        nap=nd.new('ShaderNodeTexNoise')
        nap.name='Weave'
        nap.location=(-740,475)
        nap.inputs['Scale'].default_value=52
        nap.inputs['Detail'].default_value=4.6
        nap.inputs['Roughness'].default_value=.6
        lk(coords.outputs['Object'],nap.inputs['Vector'])
        mix=nd.new('ShaderNodeMixRGB')
        mix.location=(-409,375)
        mix.inputs[1].default_value=_rgba('C2B9A8')
        mix.inputs[2].default_value=_rgba('FFFEF5')
        lk(nap.outputs[0],mix.inputs[0])
        lk(mix.outputs[0],bs.inputs['Base Color'])
        micro=next(n for n in nd if n.type=='BUMP')
        creases=nd.new('ShaderNodeBump')
        creases.location=(-119,-451)
        creases.inputs['Strength'].default_value=.58
        creases.inputs['Distance'].default_value=.00091
        lk(nap.outputs[0],creases.inputs['Height'])
        lk(micro.outputs[0],creases.inputs['Normal'])
        lk(creases.outputs[0],bs.inputs['Normal'])
    return cloth,cotton,thread,steel


def _iva_hand(k,root,right,grip,surname):
    cloth,cotton,thread,steel=_iva_fabric(k)
    rubber=k.mat('Hand bladder','242526',.042,.295,noise=725,bump=.000048)
    knuckle=k.mat('Ribbed rubber','1D1E20',.06,.26,noise=860,bump=.000048)
    damask=k.mat('Woven strap','14171A',.012,.62,noise=1550,bump=.000139)
    matte=k.mat('Seal','161B20',.3,.44)
    coupling=k.mat('Anodized wrist',IVA_COUPLING_RED if right else IVA_COUPLING_BLUE,.62,.24)
    side=1 if right else -1
    # Forward local -Y through wrist. Thumb up. Palm faces +X at right.
    for y,r,w,m in ((.012,.055,.012,matte),(.004,.0565,.008,steel),
                    (-.005,.0575,.011,coupling),(-.013,.056,.006,coupling),
                    (-.017,.057,.002,steel)):
        k.cyl('Wrist bearing',(0,y,0),r,w,m,root,(pi/2,0,0),n=72,bevel=.0007)
    for i in range(3):
        a=i*tau/3
        k.box('Spring lock',(.055*cos(a),-.005,.055*sin(a)),(.009,.019,.016),
              coupling,root,(0,-a,0),bevel=.0012)
        k.rod('Spring screw',(.059*cos(a),-.005,.059*sin(a)),
              (.061*cos(a),-.005,.061*sin(a)),.0022,steel,root,n=8)
    cuff=_iva_loft(k,'Cuff',root,cloth,[(0,-.011,0,.053,.053),(0,-.022,0,.059,.060),
          (0,-.034,0,.058,.059),(0,-.049,0,.055,.058),(0,-.062,0,.054,.057),
          (0,-.078,0,.052,.054),(0,-.09,0,.049,.053),(0,-.096,0,.048,.053)],
          fold=.0067,cycles=3.7,n=60,steps=9,seed=.7*side)
    for j in (1,2,14,15,31,32,46,47):
        k.tube('French seam',[row[j] for row in cuff],.00052,thread,root)
    # Twin rows of embossed stitches where the rubber meets the cloth.
    for j in (-7,-4):
        row=cuff[j]
        k.tube('Seam tape',row,.00115,cotton,root,cyclic=True)
        for i in range(0,60,3):
            a,b=row[i],row[(i+2)%60]
            p=a.lerp(b,.47)
            t=.00107*Vector((p.x,0,p.z)).normalized()
            k.rod('Stitch',a+t,p+t,.00019,thread,root,n=6)
    for j in (7,9,-3,-5):
        k.tube('Folded hem',cuff[j],.00068,cotton,root,cyclic=True)
    if surname:
        # Stamped cotton tape follows the folds radially, including the ink.
        def surface(u,v,depth):
            t=8.+49.*u
            i=int(t)
            row=[a.lerp(b,t-i) for a,b in zip(cuff[i],cuff[i+1])]
            a=(30 if right else 60)-side*(v-.5)*3.25
            j=math.floor(a)
            p=row[j%60].lerp(row[(j+1)%60],a-j)
            p.x-=side*depth
            return p
        vs=[surface(i/49,j/6,.00053) for i in range(50) for j in range(7)]
        faces=[(i*7+j,i*7+j+7,i*7+j+8,i*7+j+1) for i in range(49) for j in range(6)]
        if not right:
            faces=[tuple(reversed(f)) for f in faces]
        k.mesh('Name tape',vs,faces,cotton,root,smooth=True)
        for j in (.045,.955):
            k.tube('Stitch',[surface(i/49,j,.00064) for i in range(50)],.00021,thread,root)
        glyphs=dict(A='002440 1232',R='000434433202 2240',M='0004224440',
                    S='4414031232413000',T='0444 2420',O='103041433414030110',
                    N='00044044',G='441403011030414222',L='040040',
                    D='00042443412000',I='1030 1434 2420',C='441403011040')
        for j,letter in enumerate(surname[:10]):
            for run in glyphs.get(letter,'').split():
                path=[]
                pairs=list(zip(run[::2],run[1::2]))
                for (x,z),(x2,z2) in zip(pairs,pairs[1:]):
                    for a in [0,.25,.5,.75,1]:
                        u=.5+(j-len(surname[:10])/2+.167+.166*(int(x)*(1-a)+int(x2)*a))*.099
                        v=.23+.135*(int(z)*(1-a)+int(z2)*a)
                        pt=surface(u if right else 1.-u,v,.00078)
                        if not path or (path[-1]-pt).length>1.e-7:
                            path.append(pt)
                k.tube('Stamped '+letter,path,.000578,matte,root)
    _iva_loft(k,'Palm',root,rubber,[(0,-.087,0,.041,.048),(-.002*side,-.098,0,.043,.051),
           (-.005*side,-.116,0,.039,.055),(-.008*side,-.138,0,.033,.054),
           (-.005*side,-.154,.001,.024,.051),(-.004*side,-.167,.002,.017,.047),
           (-.002*side,-.175,.004,.012,.044),(-.001*side,-.181,.005,.006,.036)],
           fold=.0024,cycles=3.1,n=44,steps=6)
    # Dorsal webbing, keepers and spring buckle.
    strap=_iva_loft(k,'Webbing',root,damask,[(-.008*side,-y,0,r,.056) for y,r in
                    ((.133,.0372),(.136,.0371),(.147,.0359),(.15,.0353))],n=48,steps=2)
    for j in (1,-2):
        k.tube('Strap edge',strap[j],.00052,damask,root,cyclic=True)
    # Short bars of transverse stitching over the back of the hand.
    for j in range(7):
        a=strap[1][27+j if right else 3+j]
        b=strap[-2][27+j if right else 3+j]
        k.rod('Box tack',a,b,.00031,matte,root,n=6)
    buckle=k.empty('Buckle',(-.044*side,-.141,.006),(0,0,-side*pi/2),root)
    for x in (-.0088,.0088):
        k.rod('Keeper rail',(x,-.002,-.008),(x,-.002,.008),.0011,steel,buckle)
    for z in (-.007,.002,.007):
        k.rod('Roller',(-.009,-.002,z),(.009,-.002,z),.00145,steel,buckle)
    k.box('Return',(0,-.0027,.0045),(.015,.0011,.004),damask,buckle,bevel=.0003)
    # The four digits wrap a 40 mm upright grip. Released index reaches
    # an instrument key. Raised joint rolls are part of each finger sweep.
    for j,(z,r,reach) in enumerate(((.036,.0126,1.),(.012,.013,1.04),(-.013,.0125,.96),(-.036,.0111,.82))):
        extends=(not grip and j==0)
        if extends:
            path=[(-.007,-.15),(-.007,-.179),(-.005,-.204),(-.002,-.226),(0,-.253)]
        elif grip:
            path=[(-.007,-.15),(-.002,-.179),(.011,-.206),(.04,-.222),(.068,-.207)]
        else:
            path=[(-.007,-.15),(-.002,-.179),(.008,-.195),(.033,-.205),(.054,-.197)]
        finger=k.empty(('Index','Middle','Ring','Little')[j],(-.007*side,-.15,z),parent=root)
        segments=[]
        for t,mul in ((0,1.14),(.14,1.1),(.31,1.01),(.39,.99),(.417,1.21),
                      (.439,1.237),(.459,1.11),(.48,.97),(.63,.936),(.697,.91),
                      (.714,1.04),(.734,1.13),(.751,.99),(.769,.91),(.882,.889),
                      (.926,.82),(.966,.651),(.988,.396),(1,.085)):
            u=t*4
            idx=min(int(u),3)
            x,y=[a+(u-idx)*(b-a) for a,b in zip(path[idx],path[idx+1])]
            dx=x+.007
            dy=(y+.15)*reach
            if grip and j==3:
                dy-=.005*t
            segments.append((dx*side,dy,-.0016*j*t,r*mul,r*mul*.936))
        rings=_iva_loft(k,'Moulded finger',finger,knuckle,segments,reference=(0,0,1),
                        steps=7,n=22,ribs=.000205)
        if j:
            k.tube('Finger web',[row[11] for row in rings[:30]],.0011,rubber,finger)
    thumb_path=[(.001,-.106,.016,.0255,.027),(.014,-.12,.025,.025,.023),
                (.037,-.139,.044,.019,.019),(.057,-.151,.054,.015,.015),
                (.066,-.16,.055,.0165,.016),(.069,-.17,.054,.014,.014),
                (.073,-.183,.052,.0125,.013),(.067,-.192,.05,.003,.003)]
    thumb=k.empty('Thumb',parent=root)
    _iva_loft(k,'Thumb bladder',thumb,rubber,[(side*x,y,z,r,h) for x,y,z,r,h in thumb_path],
              reference=(0,0,1),steps=9,n=28,ribs=.000146)
    return root


def iva_glove(prefix='IV',location=(0,0,0),rotation=(0,0,0),right=True,grip=True,
              surname='ARMSTRONG'):
    """A7L intravehicular hand insert. Wrist pivot, fingers along -Y.
    grip=True fits a 40 mm upright centred at IVA_GRIP (mirror X for left).
    grip=False points index at IVA_PRESS. For keypad use surname='ALDRIN'.
    Tweak the four digit pivots locally for pressure or switch travel.
    """
    k=_Kit(prefix)
    return _iva_hand(k,k.empty('Wrist',location,rotation),right,grip,surname)


def iva_suit(prefix='A7L',location=(0,0,0),rotation=(0,0,0),surname='ARMSTRONG',hands=True):
    """Anonymous standing cabin suit for back views through the Eagle set.
    Origin between soles, crew facing -Y. Place at (+.56,-1.386,3.56)
    or (-.56,-1.386,3.56) with surname='ALDRIN' on the right. The cap
    encloses an unfeatured dark volume. Frame only from behind. Hoses
    and waist lines carry local endpoints to dress to your cabin.
    'Torso' at waist, 'Helmet' at neck and 'Wrist R/L' are pivots for
    restrained motions. For instrument views build the hand separately.
    """
    k=_Kit(prefix)
    root=k.empty('Root',location,rotation)
    cloth,cotton,thread,steel=_iva_fabric(k)
    wool=k.mat('Communication cap','242323',.013,.74,noise=790,bump=.00012)
    back=k.mat('Head pad','25578B',.04,.57,noise=505,bump=.00009)
    dark=k.mat('Shadow','0C0F11',.04,.79)
    nylon=k.mat('Webbing','C3B69B',.035,.67,noise=934,bump=.00021)
    silver=k.mat('Abrasion mesh','B8B9B7',.59,.46,noise=879,bump=.00016)
    red=k.mat('Neck ring',IVA_COUPLING_RED,.67,.219,noise=113,bump=.000018)
    blue=k.mat('Blue fittings',IVA_COUPLING_BLUE,.79,.249,noise=113,bump=.000018)
    rubber=k.mat('Boot sole','565A56',.015,.68)
    neck=.529
    waist=k.empty('Torso',(0,0,.95),parent=root)
    def trace(label,points,diam,mat,par,closed=False):
        return k.tube(label,points,diam/2,mat,par,cyclic=closed)
    # Boots and relaxed knees. No EVA overshoe, PLSS or gold overvisor.
    for s in (-1,1):
        x=s*.132
        y=.022*s
        k.box('Boot',(x,y-.043,.02),(.16,.287,.04),rubber,root,bevel=.017)
        k.box('Hook sole',(x,y-.048,.007),(.145,.268,.014),wool,root,bevel=.006)
        k.box('Instep',(x,y-.047,.076),(.161,.281,.103),cloth,root,bevel=.041)
        leg=_iva_loft(k,'Leg',root,cloth,[(x,y,.077,.081,.096),(x,y,.147,.086,.091),
           (x,y,.245,.084,.089),(x,-.009+y,.362,.091,.094),
           (x,-.039+y,.505,.094,.11),(s*.128,-.047+y,.581,.097,.113),
           (s*.114,-.018,.722,.105,.121),(s*.109,-.01,.842,.111,.139),
           (s*.107,0,.948,.097,.12)],fold=.020,cycles=12.3,steps=12,n=50,seed=s*2)
        for j in (1,2,23,24):
            trace('Taped seam',[row[j] for row in leg],.0025,cotton,root)
        for j in (9,12,50,53,66,68):
            trace('Leg panel',leg[j],.0024,cotton,root,True)
    # Relative to the waist. Cap ring at world Z=1.479 m.
    torso=_iva_loft(k,'Pressure garment',waist,cloth,[(0,0,-.118,.181,.117),
        (0,0,-.065,.207,.145),(0,0,.014,.205,.157),(0,-.007,.112,.201,.159),
        (0,-.015,.218,.216,.166),(0,-.022,.312,.235,.165),(0,-.024,.387,.244,.165),
        (0,-.032,.457,.21,.147),(0,-.044,.499,.167,.136),(0,-.047,.521,.145,.131)],
        fold=.015,cycles=6.96,n=80,steps=11,seed=.7)
    for j in (4,5,18,22,35,36,48,51,69,72):
        trace('Body seam',[row[j] for row in torso],.0027,cotton,waist)
    for j in (15,18,24,25,55,57,77,79,89):
        trace('Body panel',torso[j],.0022,cotton,waist,True)
    # Flexible backing above the entry zip. Wrinkled silver abrasion patch.
    def panel(label,lo,hi,start,end,m,offset,edges=True):
        v=[]
        f=[]
        w=end-start+1
        for j in range(lo,hi+1):
            for t in range(start,end+1):
                p=torso[j][t%80].copy()
                p.y+=offset+.0019*sin(t*1.24+j*.84)
                v.append(p)
                q=len(v)-1
                if t>start and j>lo:
                    f.append((q-w-1,q-w,q,q-1))
        k.mesh(label,v,f,m,waist,smooth=True)
        if edges:
            outline=v[:w]+v[2*w-1::w]+list(reversed(v[-w:-1]))+list(reversed(v[w:-w:w]))
            trace('Bound edge',outline,.0035,thread,waist,True)
    panel('Pressure zipper',8,94,18,22,cotton,.005)
    panel('Zip flap',8,94,19,22,cloth,.009)
    panel('Abrasion pad',50,77,10,19,silver,.013)
    panel('Abrasion pad',51,78,20,30,silver,.014)
    for j in (13,27,43,59,73):
        p=torso[j][20]+Vector((0,.015,0))
        k.box('Pull tab',p,(.046,.012,.039),cotton,waist,bevel=.004)
    for j in (13,27,43,59,73):
        p=torso[j][20]+Vector((0,.022,0))
        k.cyl('Back snap',p,.007,.005,steel,waist,(pi/2,0,0),n=16,bevel=.0006)
    for s in (-1,1):
        # Down-running restraints at each side.
        a=(s*.205,.015,.029)
        k.box('Anchor',a,(.034,.071,.052),steel,waist,bevel=.007)
        k.rod('Roller',(s*.221,-.02,.017),(s*.221,.05,.017),.008,wool,waist)
        trace('Waist tether',[(s*.224,.016,.013),(s*.231,.026,-.208),
              (s*.239,.055,-.626),(s*.242,.061,-.921)],.0067,silver,waist)
        k.box('Reel',(s*.242,.061,.025),(.061,.085,.05),rubber,root,bevel=.007)
        sleeve=_iva_loft(k,'Sleeve',waist,cloth,[(s*.165,-.017,.462,.056,.07),
               (s*.218,-.022,.422,.099,.11),(s*.248,-.018,.379,.095,.097),
               (s*.256,.026,.299,.089,.093),(s*.272,.057,.212,.084,.09),
               (s*.28,.071,.137,.081,.094),(s*.282,.037,.094,.085,.085),
               (s*.277,-.021,.064,.082,.078),(s*.273,-.069,.056,.073,.071),
               (s*.265,-.121,.058,.062,.064)],fold=.016,cycles=9.32,n=48,steps=11,seed=s*.85)
        for j in (4,5,19,20,31,32,42,43):
            trace('Sleeve seam',[row[j] for row in sleeve],.0027,cotton,waist)
        for j in (14,17,40,42,55,58,85,87,94,96):
            trace('Sleeve band',sleeve[j],.0024,cotton,waist,True)
        # Stowed zippered sleeve pocket.
        k.box('Sleeve pocket',(s*.35,.031,.261),(.019,.105,.103),cotton,waist,bevel=.009)
        k.box('Pocket flap',(s*.36,.031,.291),(.014,.105,.035),cloth,waist,bevel=.006)
        k.cyl('Snap',(s*.369,.031,.286),.006,.006,steel,waist,(0,pi/2,0),n=16,bevel=.001)
        if s>0:
            k.box('Flag backing',(.351,-.036,.364),(.017,.109,.063),cotton,waist,bevel=.007)
            k.flag('Left arm',(.3598,-.036,.364),IVA_FLAG_H,waist,(pi/2,0,pi/2))
        if hands:
            loc=Vector(IVA_WRIST_L if s>0 else IVA_WRIST_R)-Vector((0,0,.95))
            wrist=k.empty('Wrist L' if s>0 else 'Wrist R',loc,parent=waist)
            _iva_hand(k,wrist,s<0,True,surname)
        # Four blue and two red connectors for the lunar EVA suits.
        for i in range(3):
            z=.264-.093*i
            x=s*(.093 if i else .068)
            conn=k.empty('Connector',(x,-.163,z),(.037,0,s*.335),waist)
            body=blue if i<2 else red
            for y,r,h,m in ((0,.045,.047,body),(-.023,.039,.01,steel),(-.032,.034,.013,body),
                            (-.042,.026,.012,dark),(-.053,.022,.015,steel)):
                k.cyl('Valve',(0,y,0),r,h,m,conn,(pi/2,0,0),n=36,bevel=.0015)
            if i==0 and s==-1:
                k.cyl('Socket',(0,-.061,0),.018,.003,dark,conn,(pi/2,0,0),n=32)
                for j in range(12):
                    k.cyl('Pin',(.013*cos(j*tau/12),-.063,.013*sin(j*tau/12)),
                          .0012,.002,steel,conn,(pi/2,0,0),n=8)
            elif i<2:
                k.cyl('Cap',(0,-.061,0),.024,.019,blue,conn,(pi/2,0,0),n=14,bevel=.003)
                k.box('Seal bar',(0,-.071,0),(.037,.004,.006),nylon,conn,(0,-.61,0),bevel=.001)
            else:
                k.cyl('Elbow',(0,-.057,0),.024,.019,red,conn,(pi/2,0,0),n=14,bevel=.002)
            for n in range(6):
                t=n*tau/6
                k.cyl('Nut',(.039*cos(t),-.026,.039*sin(t)),.0035,.008,steel,
                      conn,(pi/2,0,0),n=6)
        # Ribbed ventilation hoses route to the rear cabin.
        path=[(s*.110,-.218,.078),(s*.113,-.238,.047),(s*.123,-.225,-.042),
              (s*.171,-.202,-.206),(s*.243,-.162,-.272),(s*.294,.009,-.248),
              (s*.292,.176,-.182),(s*.228,.30,-.101)]
        _iva_loft(k,'Ventilation hose',waist,cotton,[(*p,.021,.021) for p in path],
                  n=18,steps=48,ribs=.00249)
    k.box('Center strap',(0,-.193,.185),(.041,.011,.235),nylon,waist,bevel=.004)
    k.box('Web cover',(0,-.201,.178),(.073,.012,.15),cloth,waist,bevel=.004)
    for s in (-1,1):
        k.rod('Web piping',(s*.032,-.208,.116),(s*.032,-.208,.242),.0012,thread,waist,n=8)
        k.cyl('Snap',(s*.031,-.209,.227),.006,.005,steel,waist,(pi/2,0,0),n=16,bevel=.0008)
    k.box('Harness keeper',(0,-.209,.268),(.059,.016,.049),steel,waist,bevel=.003)
    k.box('Keeper band',(0,-.218,.267),(.042,.005,.027),nylon,waist,bevel=.001)
    for s in (-1,1):
        patch=k.empty('Sewn patch',(s*.118,-.176,.376),(-.106,0,s*.34),waist)
        k.box('Patch panel',(0,.008,0),(.119,.03,.109),cotton,patch,bevel=.009)
        mark=mission_patch if s>0 else nasa_patch
        obj=mark(prefix+('.Mission' if s>0 else '.NASA'),(0,-.0078,0))
        obj.parent=patch
        for z in (-.048,.048):
            k.rod('Patch stitching',(-.054,-.0072,z),(.054,-.0072,z),.00072,thread,patch,n=6)
        for x in (-.054,.054):
            k.rod('Patch stitching',(x,-.0072,-.048),(x,-.0072,.048),.00072,thread,patch,n=6)
    k.box('Name tape',(0,-.193,.356),(.13,.014,.035),cotton,waist,bevel=.003)
    k.text('Surname',surname,(0,-.2004,.356),.013,dark,waist,width=.086)
    # Folded cloth neck seal. The white edge wrinkles beneath the bearing.
    bib=_iva_loft(k,'Neck cloth',waist,cloth,[(0,-.048,.429,.182,.123),
          (0,-.048,.444,.196,.129),(0,-.045,.465,.184,.136),
          (0,-.045,.477,.167,.145),(0,-.045,.495,.161,.150),
          (0,-.044,.506,.155,.145)],n=64,steps=6,fold=.0062,cycles=1.47)
    for j in (7,9,-2,-4):
        trace('Neck seam',bib[j],.0024,cotton,waist,True)
    # White fabric seat and a red locking collar meet the clear bubble.
    helmet=k.empty('Helmet',(0,-.044,neck),parent=waist)
    for z,r,h,m in ((-.036,.156,.034,cloth),(-.018,.148,.019,steel),(-.008,.15,.017,red),
                    (.003,.148,.008,red),(.009,.145,.005,steel),(.014,.144,.007,dark)):
        k.cyl('Neck bearing',(0,0,z),r,h,m,helmet,n=96,bevel=.002)
    for a in (0,pi/2,pi,3*pi/2):
        k.box('Catch',(.15*sin(a),-.15*cos(a),-.004),(.036,.017,.022),
              red,helmet,(0,0,a),bevel=.003)
        k.box('Keeper',(.16*sin(a),-.16*cos(a),-.004),(.019,.004,.008),
              steel,helmet,(0,0,a),bevel=.001)
    # No facial model. The cloth hood and earpieces carry the rear silhouette.
    cap=k.empty('Headset',parent=helmet)
    k.ball('Hood',(0,.019,.125),.115,wool,cap,scale=(.85,.92,1.16),n=56)
    k.ball('Center cloth',(0,.019,.13),.118,cotton,cap,scale=(.49,.928,1.129),n=40)
    k.ball('Occlusion',(0,-.045,.112),.083,dark,cap,scale=(.92,.79,1.26),n=36)
    for s in (-1,1):
        k.ball('Ear cup',(s*.092,.013,.121),.044,wool,cap,scale=(.473,1.,1.25),n=28)
        trace('Mic boom',[(s*.099,.016,.111),(s*.084,-.031,.077),
              (s*.076,-.093,.068),(s*.033,-.113,.075)],.005,dark,cap)
        k.ball('Microphone',(s*.026,-.114,.074),.011,wool,cap,scale=(1.3,.64,.82))
    poly=k.mat('Pressure bubble','E4EEFC',1,.048)
    nd=poly.node_tree.nodes
    lk=poly.node_tree.links.new
    fresnel=nd.new('ShaderNodeFresnel')
    fresnel.inputs[0].default_value=1.586
    air=nd.new('ShaderNodeBsdfTransparent')
    blend=nd.new('ShaderNodeMixShader')
    lk(fresnel.outputs[0],blend.inputs[0])
    lk(air.outputs[0],blend.inputs[1])
    lk(nd.get('Principled BSDF').outputs[0],blend.inputs[2])
    lk(blend.outputs[0],nd.get('Material Output').inputs[0])
    _iva_loft(k,'Pressure bubble',helmet,poly,[(0,0,.01,.138,.14),(0,0,.05,.152,.157),
          (0,0,.116,.166,.17),(0,0,.171,.164,.166),(0,0,.216,.149,.15),
          (0,0,.264,.11,.111),(0,0,.294,.057,.057),(0,0,.303,.002,.002)],
          n=92,steps=8)
    pad=[(.098*cos(a),.106+.021*sin(a),.089+.102*sin(a)) for a in
         [radians(-13+206*i/34) for i in range(35)]]
    trace('Blue rear pad',pad,.032,back,helmet)
    trace('Bound edge',[(x,y+.016,z) for x,y,z in pad],.004,cotton,helmet)
    # Cable and blue retaining strap beneath the transparent helmet.
    trace('Communication lead',[(-.09,.048,.114),(-.085,.08,.072),(-.060,.088,.034),
          (-.021,.084,.016)],.007,dark,cap)
    for s in (-1,1):
        trace('Cap seam',[(s*.043,.021+.093*cos(a),.126+.11*sin(a))
                         for a in (radians(-25+4*i) for i in range(43))],.0022,thread,cap)
        k.box('Pad trim',(s*.097,.106,.064),(.019,.026,.007),back,helmet,bevel=.003)
    for j in range(8):
        a=radians(53+j*10)
        k.box('Retainer tab',(.139*cos(a),.139*sin(a),.026),(.011,.006,.017),
              cotton,helmet,(0,0,a-pi/2),bevel=.002)
    return root


# Equirectangular planet maps. Globe centres, ranges and radii use metres.
EARTH_R = 6371000.
MOON_R = 1737400.
EARTH_RANGE = EARTH_R/sin(radians(.94))
EARTH_SKY = (-.5113,.0196,.8592)
LM_SUN = (.9824,.0205,.1857)

def _planet_map(prefix,filename,data=False):
    im=bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/space/'+filename,check_existing=False)
    im.name=prefix+'.'+filename
    im.colorspace_settings.name='Non-Color' if data else 'sRGB'
    return im

def _planet_basis(location,direction,dist,scale,lat,lon,north):
    """Map 0 E to local +X, 90 E to +Y and the north pole to +Z."""
    centre=Vector(location) if location is not None else Vector(direction).normalized()*dist*scale
    f=(-centre).normalized() if centre.length else (-Vector(direction)).normalized()
    if north is None:
        # 70 degrees clockwise from screen up at Tranquility.
        right=Vector((0,0,1)).cross(f)
        if right.length<1.e-5: right=Vector((1,0,0))
        right.normalize()
        north=f.cross(right)*cos(radians(70))+right*sin(radians(70))
    n=Vector(north)-f*f.dot(Vector(north))
    if n.length<1.e-5: n=f.orthogonal()
    n.normalize()
    lat,lon=radians(lat),radians(lon)
    fm=Vector((cos(lat)*cos(lon),cos(lat)*sin(lon),sin(lat)))
    nm=Vector((-sin(lat)*cos(lon),-sin(lat)*sin(lon),cos(lat)))
    M=Matrix((n.cross(f),n,f)).transposed() @ Matrix((nm.cross(fm),nm,fm))
    return centre,M.to_quaternion(),(nm.cross(fm),nm,fm)

def _planet_surface(k,root,name,mat,radius,basis,segments,limit,height=None,scale=1.):
    # Angular sampling favours the near cap. One shared UV convention for
    # displacement and reflectance, so the crater relief follows the albedo.
    import numpy as np
    n=max(int(segments),64)
    m=n//2
    mid=int(.74*m)
    tail=np.linspace(0,1,m-mid+1)[1:]
    p=np.concatenate((np.linspace(0,limit,mid+1),limit+(pi-limit)*tail*(.09+.91*tail)))
    az=np.arange(n)*tau/n
    a=np.outer(np.sin(p[1:-1]),np.cos(az)).ravel()
    b=np.outer(np.sin(p[1:-1]),np.sin(az)).ravel()
    c=np.repeat(np.cos(p[1:-1]),n)
    v=np.vstack(((0,0,1),np.column_stack((a,b,c)),(0,0,-1))) @ np.asarray(basis)
    if height is not None:
        # 16-bit lunar samples, two counts per metre, zero at -10 km.
        W,H=height.size
        raw=np.empty(len(height.pixels),np.float32)
        height.pixels.foreach_get(raw)
        z=raw.reshape(H,W,-1)[:,:,0]
        u=(.5+np.arctan2(v[:,1],v[:,0])/tau)*W-.5
        t=np.clip((.5+np.arcsin(np.clip(v[:,2],-1,1))/pi)*H-.5,0,H-1.00001)
        i=np.floor(u).astype(int); j=np.floor(t).astype(int)
        du=u-i; dt=t-j; u0=i%W; u1=(i+1)%W
        z0=(1-du)*z[j,u0]+du*z[j,u1]
        z1=(1-du)*z[j+1,u0]+du*z[j+1,u1]
        h=((1-dt)*z0+dt*z1)*32767.5-10000.
        v*=(radius+h*scale)[:,None]
    else:
        v*=radius
    tip=len(v)-1
    f=[(0,i+1,(i+1)%n+1) for i in range(n)]
    for j in range(m-2):
        base=j*n+1
        for i in range(n):
            u=base+i; w=base+(i+1)%n
            f.append((u,u+n,w+n,w))
    f.extend((tip,tip-n+(i+1)%n,tip-n+i) for i in range(n))
    return k.mesh(name,v.tolist(),f,mat,root,smooth=True)

class _PlanetShader:
    def __init__(self,k,name):
        self.k=k
        self.mat=bpy.data.materials.new(k._name(name))
        self.mat.use_nodes=True
        self.nodes=self.mat.node_tree.nodes
        self.nodes.clear()
        self.link=self.mat.node_tree.links.new
        self.rows={}
        self.vector=None
    def node(self,kind,step=0):
        n=self.nodes.new('ShaderNode'+kind)
        n.name=self.k._name(kind)
        row=self.rows.get(step,0)
        self.rows[step]=row+1
        n.location=(step*235,-row*330)
        return n
    def put(self,node,slot,value):
        if isinstance(value,bpy.types.NodeSocket): self.link(value,node.inputs[slot])
        else: node.inputs[slot].default_value=value
    def v(self,op,a,b=None,step=-4):
        n=self.node('VectorMath',step); n.operation=op
        self.put(n,0,a)
        if b is not None: self.put(n,'Scale' if op=='SCALE' else 1,b)
        return n.outputs[1 if op in ('DOT_PRODUCT','LENGTH') else 0]
    def math(self,op,a,b=None,step=-3,clamp=False):
        n=self.node('Math',step); n.operation=op; n.use_clamp=clamp
        self.put(n,0,a)
        if b is not None:self.put(n,1,b)
        return n.outputs[0]
    def remap(self,x,a,b,c=0.,d=1.,step=-2):
        n=self.node('MapRange',step); n.clamp=True
        for i,source in enumerate((x,a,b,c,d)): self.put(n,i,source)
        return n.outputs[0]
    def mix(self,f,a,b,step=-1):
        n=self.node('MixRGB',step)
        for i,x in enumerate((f,a,b)): self.put(n,i,x)
        return n.outputs[0]
    def coords(self):
        if self.vector is None:
            o=self.node('TexCoord',-12).outputs['Object']
            self.vector=self.v('NORMALIZE',self.v('MULTIPLY',o,(1,-1,1),-11),step=-10)
        return self.vector
    def tex(self,im):
        g=self.coords()
        n=self.node('TexEnvironment',-9)
        n.image=im
        self.put(n,0,g)
        return n.outputs['Color']
    def noise(self,rate,detail=4):
        n=self.node('TexNoise',-9)
        self.put(n,'Vector',self.coords())
        self.put(n,'Scale',rate)
        self.put(n,'Detail',detail)
        self.put(n,'Roughness',.58)
        return n.outputs[0]
    def bump(self,height,distance,strength,normal=None,step=-1):
        n=self.node('Bump',step)
        self.put(n,'Height',height); self.put(n,'Distance',distance); self.put(n,'Strength',strength)
        if normal is not None:self.put(n,'Normal',normal)
        return n.outputs[0]
    def end(self,shader):
        self.put(self.node('OutputMaterial',3),'Surface',shader.outputs[0])
        return self.mat

def earth(prefix='Earth',location=None,rotation=(0,0,0),*,
          direction=EARTH_SKY,distance_m=EARTH_RANGE,scale=1.,
          lat_deg=-4.,lon_deg=-56.,north=None,sun_dir=LM_SUN,
          air_strength=1.,clouds=True,segments=384):
    """Earth from Tranquility by default. Set every camera clip_end to 1e9.
    Camera around (0,0,0). The root centre is direction * distance_m * scale
    unless location is supplied in scene units. Keep scale=1 for motion.
    The surface point facing the origin is lat_deg, lon_deg. Projected north
    is a world vector, default 70 degrees clockwise from up. Key the root
    rotation for ground motion. One external Sun lamp must match sun_dir.
    For first separation use direction=(0,0,-1),distance_m=6437700,
    lat_deg=28.865,lon_deg=-79.676,north=(0,1,0),sun_dir=(.784,.082,.616).
    For disc angle A degrees use distance_m=EARTH_R/sin(radians(A/2)).
    air_strength scales the optical contribution of clear air, 1 at a key
    near 4 W/m² in Blender. No night-light map and no change of world.
    """
    k=_Kit(prefix)
    centre,Q,basis=_planet_basis(location,direction,distance_m,scale,lat_deg,lon_deg,north)
    root=k.empty('Earth',centre,rotation)
    R=EARTH_R*scale
    limit=min(1.92,.21+math.acos(min(1,R/max(centre.length,.001))))
    def layer(name,shader,h):
        o=_planet_surface(k,root,name,shader,R+h*scale,basis,segments,limit)
        o.rotation_mode='QUATERNION'; o.rotation_quaternion=Q
        return o
    s=_PlanetShader(k,'Geography')
    color=s.tex(_planet_map(prefix,'earth_day_8k.jpg'))
    water=s.tex(_planet_map(prefix,'earth_water_8k.png',True))
    topo=s.tex(_planet_map(prefix,'earth_topo_8k.png',True))
    whiten=s.v('MULTIPLY',color,(1.07,1.08,1.1),-7)
    blue=s.v('ADD',whiten,(.001,.007,.018),-6)
    # Keep coast colours but suppress baked-in tile boundaries in deep water.
    blue=s.mix(.69,blue,(.008,.038,.118,1),-5)
    sea=s.noise(270.,6)
    sheen=s.remap(sea,.24,.78,.23,.34,-4)
    pb=s.node('BsdfPrincipled',1)
    s.put(pb,'Base Color',s.mix(water,whiten,blue))
    s.put(pb,'IOR',1.335)
    s.put(pb,'Roughness',s.remap(water,.2,.8,.95,sheen))
    s.put(pb,'Normal',s.bump(sea,490*scale,.26,s.bump(topo,10200*scale,.36,step=-3)))
    layer('Surface',s.end(pb),0)
    if clouds:
        # Thin, shadowing deck. Break up the map below its ~5 km pixel size.
        s=_PlanetShader(k,'Cloud veil')
        weather=s.tex(_planet_map(prefix,'earth_clouds_8k.jpg',True))
        detail=s.noise(1340,6)
        broken=s.remap(detail,.22,.79,-.222,.222,-7)
        cloud=s.math('ADD',weather,broken,-6)
        density=s.remap(cloud,.084,.716,0.,.994,-5)
        pb=s.node('BsdfPrincipled',1)
        s.put(pb,'Alpha',density)
        s.put(pb,'Roughness',1.)
        s.put(pb,'Specular IOR Level',0.)
        s.put(pb,'Base Color',(.9,.918,.96,1))
        s.put(pb,'Normal',s.bump(cloud,3200*scale,.46))
        layer('Weather',s.end(pb),7300)
        if centre.length<1.27*R:
            # Trade cumulus below the orbital cloud sheet. At higher ranges
            # these are subpixel. Separate height gives the overhead pass depth.
            s=_PlanetShader(k,'Broken low deck')
            cells=s.noise(550.,5)
            tops=s.noise(4080.,5)
            density=s.math('ADD',tops,s.remap(cells,.23,.78,-.16,.16,-7),-5)
            alpha=s.remap(density,.599,.75,0.,.97,-3)
            pb=s.node('BsdfPrincipled',1)
            s.put(pb,'Alpha',alpha)
            s.put(pb,'Roughness',1.)
            s.put(pb,'Specular IOR Level',0.)
            s.put(pb,'Base Color',(.83,.88,.96,1))
            s.put(pb,'Normal',s.bump(density,1480*scale,.57))
            layer('Cumulus',s.end(pb),1930)
    if air_strength>0:
        # Ray impact height on a sphere. A long slant path at the horizon,
        # an exponential falloff outside it. Front face only, no ambient fill.
        s=_PlanetShader(k,'Rayleigh')
        geom=s.node('NewGeometry',-15)
        N,V=geom.outputs['Normal'],geom.outputs['Incoming']
        L=tuple(Vector(sun_dir).normalized())
        cross=s.v('CROSS_PRODUCT',N,V,-14)
        impact=s.v('LENGTH',cross,step=-13)
        km=s.math('SUBTRACT',s.math('MULTIPLY',impact,6431.,-12),6371.,-11)
        out=s.math('MAXIMUM',km,0.,-10)
        above=s.math('EXPONENT',s.math('MULTIPLY',out,-1/8.4,-9),step=-8)
        cos_ground=s.math('SQRT',s.math('DIVIDE',km,-3185.5,-10,True),step=-9)
        below=s.math('DIVIDE',1.,s.math('ADD',1.,s.math('MULTIPLY',cos_ground,18.,-8),-7),-6)
        density=s.math('MINIMUM',above,below,-5)
        solar=s.v('DOT_PRODUCT',N,L,-12)
        day=s.remap(solar,-.091,.14,0.,1.,-9)
        axis=s.v('DOT_PRODUCT',V,L,-12)
        toward=s.math('POWER',s.math('MAXIMUM',0.,s.math('MULTIPLY',axis,-1.,-10),-9),12.,-8)
        forward=s.math('ADD',1.,s.math('MULTIPLY',toward,3.2,-7),-6)
        facing=s.math('SUBTRACT',1.,geom.outputs['Backfacing'],-11)
        strength=s.math('MULTIPLY',density,s.math('MULTIPLY',day,facing,-7),-4)
        lit=s.math('MULTIPLY',s.math('MULTIPLY',forward,strength,-3),air_strength,-2)
        tint=s.mix(s.remap(out,0,24,step=-7),(.228,.493,1.,1),(.017,.144,.82,1),-6)
        color=s.mix(s.remap(solar,-.091,.022,step=-7),(.48,.315,.28,1),tint,-5)
        em=s.node('Emission',0)
        s.put(em,'Color',color); s.put(em,'Strength',lit)
        tr=s.node('BsdfTransparent',0)
        s.put(tr,'Color',s.remap(strength,0.,1.,1.,.24))
        add=s.node('AddShader',1)
        s.put(add,0,em.outputs[0]); s.put(add,1,tr.outputs[0])
        air=layer('Air',s.end(add),60000)
        air.visible_shadow=False
        air.visible_diffuse=False
        air.data.materials[0].cycles.emission_sampling='NONE'
    return root

def moon(prefix='Moon',location=None,rotation=(0,0,0),*,
         direction=(0,0,-1),distance_m=1853900.,scale=1.,
         lat_deg=1.11,lon_deg=116.21,north=(0,1,0),relief=True,segments=512):
    """Lunar globe under the 20 July undocking. Same coordinates as earth().
    Use one Sun lamp, no world glow. Camera clip_end=1e9. For approach pass
    direction=(0,1,0), north=(0,0,1), distance_m=MOON_R/sin(radians(A/2))
    for angular diameter A degrees. Key root rotation for ground travel.
    Real mapped heights plus smaller procedural impact marks. For the distant
    dark disc use relief=False. Replace by the local site for low flight.
    """
    k=_Kit(prefix)
    centre,Q,basis=_planet_basis(location,direction,distance_m,scale,lat_deg,lon_deg,north)
    root=k.empty('Moon',centre,rotation)
    R=MOON_R*scale
    limit=min(1.95,.37+math.acos(min(1,R/max(centre.length,.001))))
    s=_PlanetShader(k,'Highlands and seas')
    base=s.tex(_planet_map(prefix,'moon_color_8k.jpg'))
    pb=s.node('BsdfPrincipled',1)
    color=s.v('ADD',s.v('MULTIPLY',base,(.332,.331,.325),-7),(.036,.034,.031),-6)
    s.put(pb,'Roughness',1.)
    s.put(pb,'Specular IOR Level',0.)
    height=None
    if relief:
        height=_planet_map(prefix,'moon_disp_4k.tif',True)
        normal=s.bump(s.tex(height),21800*scale,.55,step=-3)
        # Below the measured 2.67 km grid, sparse bowl-and-rim relief
        # layered over a broken ash texture. All fields fixed to the globe.
        noise=s.noise(950,6)
        grain=s.noise(5920,5)
        tint=s.remap(noise,.16,.81,.786,1.186,-6)
        tint=s.math('MULTIPLY',tint,s.remap(grain,.206,.79,.89,1.121,-7),-5)
        for idx,freq in enumerate((364.,1140.,2950.,9580.)):
            vor=s.node('TexVoronoi',-9)
            vor.feature='F1'
            s.put(vor,'Scale',freq); s.put(vor,'Vector',s.coords())
            size=s.remap(vor.outputs['Color'],.24,.9,.08,.3,-8)
            irregular=s.remap(s.noise(freq*3.33,3),.14,.83,.83,1.139,-8)
            r=s.math('MULTIPLY',size,irregular,-7)
            d=s.math('DIVIDE',vor.outputs['Distance'],r,-6)
            bowl=s.remap(s.math('MULTIPLY',d,d,-5),.068,.931,-.68,0.,-4)
            edge=s.math('ABSOLUTE',s.math('SUBTRACT',d,1.,-5),step=-4)
            rim=s.remap(edge,0.,.28,.178,0.,-3)
            crater=s.math('MULTIPLY',s.math('ADD',bowl,rim,-2),r,-1)
            # Fresh, bright ejecta rings are the exception.
            fresh=s.node('SeparateXYZ',-8)
            s.put(fresh,0,vor.outputs['Color'])
            contrast=s.remap(fresh.outputs[2],.58,.994,.066,.48,-6)
            ash=s.remap(edge,.0,.608,contrast,0.,-3)
            tint=s.math('ADD',tint,ash,-2+idx)
            normal=s.bump(crater,R*.27/freq,.73,normal,idx)
        s.put(pb,'Normal',s.bump(grain,46*scale,.54,s.bump(noise,260*scale,.57,normal,3),4))
        color=s.v('SCALE',color,tint,2)
    s.put(pb,'Base Color',color)
    surface=_planet_surface(k,root,'Relief',s.end(pb),R,basis,segments,limit,height,scale)
    surface.rotation_mode='QUATERNION'; surface.rotation_quaternion=Q
    return root


# Cockpit. Directions follow Eagle. Individual controls are built as flat
# panels with local +X to screen right, +Z up and -Y out towards the operator.
DSKY_SIZE=(.206,.175,.203)
DSKY_POS=(0,-1.798,4.540)
DSKY_ROT=(-.59,0.,pi)
PANEL_SIZE=(.725,.595)
CONTACT_SIZE=.025
CONTACT_POS=((-0.005,-.0098,.074),(.339,-.0098,.062)) # panel face coords
ACA_POS=(.337,-1.705,4.595)
TTCA_POS=(.794,-1.555,4.595)
IV_GRIP_AXIS=(.042,-.188,0)
LM_ROD_POS=(.706,-1.578,4.635)
LM_LPD_PANES=(1.,.956)
LM_BAR=((-0.436,-1.845,5.201),(-.956,-1.621,5.099))
_SEGS={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg',
       '5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg',
       '-':'g','+':'gh',' ':'', '−':'g'}

def _emit(k,name,hex6,strength,base=None,rough=.36):
    m=k.mat(name,base or hex6,rough=rough)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=_rgba(hex6)
    p.inputs['Emission Strength'].default_value=strength
    return m

def _segment(k,parent,name,point,h,color,letter):
    # clipped six-sided luminous strokes
    e=h*.264
    t=h*.052
    ax,az,angle,length={
        'a':(0,h*.48,0,e), 'g':(0,0,0,e), 'd':(0,-h*.48,0,e),
        'b':(e,h*.24,pi/2,h*.24), 'c':(e,-h*.24,pi/2,h*.24),
        'f':(-e,h*.24,pi/2,h*.24), 'e':(-e,-h*.24,pi/2,h*.24),
        'h':(0,0,pi/2,h*.29)}[letter]
    L=length-h*.016
    x,y,z=point
    verts=[(x+ax+u*cos(angle)-v*sin(angle),y,z+az+u*sin(angle)+v*cos(angle))
           for u,v in ((-L,0),(-L+t,-t),(L-t,-t),(L,0),(L-t,t),(-L+t,t))]
    return k.mesh(name,verts,[tuple(range(6))],color,parent)

def _number(k,parent,name,x,y,z,h,value,mat,animated=False,advance=.89):
    for j,c in enumerate(value):
        letters=_SEGS[c]
        ctr=(x+(j-(len(value)-1)/2)*h*advance,y,z)
        choices=('gh' if name in ('R1','R2','R3') and j==0 else 'abcdefg') if animated else letters
        for letter in choices:
            o=_segment(k,parent,name+'.'+str(j)+letter,ctr,h,mat,letter)
            if animated:
                o['cell']=name+str(j)+letter
                o.hide_render=o.hide_viewport=letter not in letters

def _fields(program,verb,noun,rows):
    def digits(v,n):
        v=str(v).replace('−','-')
        if len(v)>n or any(c not in _SEGS for c in v):
            raise ValueError('Bad DSKY register: '+v)
        return v.rjust(n)
    return {'P':digits(program,2),'V':digits(verb,2),'N':digits(noun,2),
            **{'R'+str(j+1):digits(rows[j],6) for j in range(3)}}

def set_dsky(root,frame,program='63',verb='05',noun='09',
             rows=('01202','00000','00000'),alarm=True):
    """Key an existing dsky() root or lm_cabin() root. Include an initial key.
    For P66 use '66','06','60',('+00194','-00029','+00244'),False.
    For blank fields use ''. Keep leading zeros. No handler required.
    """
    fields=_fields(program,verb,noun,rows)
    for o in root.children_recursive:
        if 'cell' in o:
            token=o['cell']
            c=fields[token[:-2]][int(token[-2])]
            o.hide_render=o.hide_viewport=token[-1] not in _SEGS[c]
            o.keyframe_insert('hide_render',frame=frame)
            o.keyframe_insert('hide_viewport',frame=frame)
        if o.get('tile')=='PROG':
            socket=o.active_material.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
            socket.default_value=3.35 if alarm else 0
            socket.keyframe_insert('default_value',frame=frame)
            for fc in o.active_material.node_tree.animation_data.action.fcurves:
                for p in fc.keyframe_points: p.interpolation='CONSTANT'

def _fastener(k,p,x,z,y,metal,slot,r=.0025):
    k.cyl('Screw',(x,y,z),r,.00185,metal,p,(pi/2,0,0),n=12,bevel=.00024)
    k.box('Driver',(x,y-.00094,z),(1.5*r,.00008,.24*r),slot,p,(0,8*sin(108*x+500*z),0))

def dsky(prefix='DSKY', location=(0,0,0), rotation=(0,0,0),
         *,program='63',verb='05',noun='09',rows=('01202','00000','00000'),alarm=True):
    """Panel 4 guidance unit. Local origin in face plane. Normal -Y.
    Keys named prefix+'.Key.'+legend travel +Y by 0.0025 m.
    Use set_dsky for stepped readout and yellow PROG animation.
    """
    k=_Kit(prefix)
    p=k.empty('Guidance',location,rotation)
    body=k.mat('Body','868581',.35,.48,noise=156,bump=.000059)
    trim=k.mat('Plate','A3A39A',.28,.39,noise=430,bump=.000046)
    dark=k.mat('Shadow','141717',.18,.5)
    screw=k.mat('Stainless',DURAL,.86,.24,noise=310,bump=.00005)
    ivory=k.mat('White tile','BBBEB1',.04,.42)
    amber=k.mat('Yellow tile','B5AC8E',.09,.36)
    caution=_emit(k,'PROG','FFCB38',3.35 if alarm else 0,'A39D80')
    ink=k.mat('Type','20241D',.05,.4)
    green=_emit(k,'Digits',PHOSPHOR,2.40,'709455')
    words=_emit(k,'EL','C9E8C5',.66,'C2D1BE')
    line=_emit(k,'Divider','A3E597',1.28,'90A887')
    olive=k.mat('Filter','272915',.21,.165,noise=120,bump=.000009)
    button=k.mat('Bakelite','282927',.13,.37,noise=250,bump=.000042)
    B=k.box
    B('Chassis',(0,.0875,0),DSKY_SIZE,body,p,bevel=.0052)
    B('Faceplate',(0,.0008,0),(.204,.006,.201),trim,p,bevel=.0026)
    for x in (-.0925,.0925):
        for z in (-.089,-.022,.037,.089):_fastener(k,p,x,z,-.0029,screw,dark,.0034)
    for x in (-.078,.078):
        for z in (-.092,.092):_fastener(k,p,x,z,-.0028,screw,dark,.0024)
    B('Annunciators',(-.0408,-.0035,.0351),(.076,.004,.112),body,p,bevel=.002)
    B('Sealing bead',(.0403,-.0035,.0351),(.078,.0045,.112),dark,p,bevel=.002)
    B('Glass',(.0403,-.006,.0351),(.073,.002,.108),olive,p,bevel=.00095)
    for col,tiles in enumerate((('UPLINK ACTY','NO ATT','STBY','KEY REL','OPR ERR','',''),
                                ('TEMP','GIMBAL LOCK','PROG','RESTART','TRACKER','ALT','VEL'))):
        for i,t in enumerate(tiles):
            x=-.0586+col*.0356
            z=.0806-.0152*i
            m=caution if t=='PROG' else (ivory if not col else amber)
            o=B('Tile.'+(t or 'Blank'),(x,-.00675,z),(.0345,.0033,.01434),m,p,bevel=.0007)
            o['tile']=t
            if t:k.text('Legend',t,(x,-.00849,z),.00312 if len(t)>8 else .00351,ink,p)
    fields=_fields(program,verb,noun,rows)
    for title,x,z,token in (('PROG',.057,.084,'P'),('VERB',.0229,.060,'V'),('NOUN',.057,.060,'N')):
        B('Filter frame',(x,-.0071,z),(.023,.00021,.0069),line,p,bevel=.00009)
        k.text('Display legend',title,(x,-.00731,z),.00423,ink,p)
        _number(k,p,token,x,-.00738,z-.0114,.0119,fields[token],green,True,.94)
    k.text('Legend','COMP\nACTY',(.0229,-.0073,.0775),.00415,green,p)
    for j in range(3):
        z=.0298-.01862*j
        B('Rule',(.0403,-.00724,z+.00919),(.0665,.00017,.00075),line,p)
        tag='R'+str(j+1)
        _number(k,p,tag,.0403,-.00738,z,.0126,fields[tag],green,True,.875)
    def key(x,z,t):
        B('Socket',(x,-.0029,z),(.02254,.0025,.02115),dark,p,bevel=.0009)
        key=B('Key.'+t,(x,-.00665,z),(.02184,.0078,.02054),button,p,bevel=.00126)
        k.text('Cap',t.replace(' ','\n'),(0,-.00399,0),.0068 if len(t)==1 else .00347,words,key)
    for i,row in enumerate((('+','7','8','9','CLR'),('-','4','5','6','PRO'),('0','1','2','3','KEY REL'))):
        for j,t in enumerate(row):key(.02287*(j-2),-.03464-.02152*i,t)
    for side,a,b in ((-1,'VERB','NOUN'),(1,'ENTR','RSET')):
        key(side*.06861,-.0454,a)
        key(side*.06861,-.06692,b)
    return p

def lm_window(prefix='Pane', location=(0,0,0), rotation=(0,0,0), *,left=True,glass=True):
    """LM-local double window and bars. left=True for the commander's ruled panes.
    Calculated paired LPD engraving lines meet on axis at LM_EYE. Right has
    unruled panes, a fixed bar, camera mount and coil. Use glass=False to
    keep only the surround and rule for plates needing zero transmission loss.
    """
    k=_Kit(prefix)
    p=k.empty('Left' if left else 'Right',location,rotation)
    s=1 if left else -1
    eye=Vector((LM_EYE[0]*s,*LM_EYE[1:]))
    v=[Vector((s*x,y,z)) for x,y,z in LM_WINDOW]
    a,b,c=v
    n=(b-a).cross(c-a).normalized()
    if (eye-a).dot(n)<0:n=-n
    ctr=(a+b+c)/3
    felt=k.mat('Velvet','111213',.01,.84,noise=210,bump=.00011)
    al=k.mat('Bus',DURAL,.84,.25,noise=173,bump=.000052)
    lead=k.mat('Coil','903F31',.16,.44,noise=160,bump=.000064)
    frame=k.mat('Wall','75776E',.34,.43,noise=84,bump=.00023)
    film=k.mat('Silica','9BAAC2',.15,.078)
    tree=film.node_tree
    pr=tree.nodes.get('Principled BSDF')
    out=tree.nodes.get('Material Output')
    tr=tree.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.991,.996,1.,1.)
    mix=tree.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.069
    tree.links.new(tr.outputs[0],mix.inputs[1])
    tree.links.new(pr.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],out.inputs[0])
    # rounded corners built as quadratic arcs
    boundary=[]
    for j,r in enumerate(v):
        a1,a2=(r.lerp(v[(j+d)%3],.064) for d in (-1,1))
        boundary += [a1*(1-t)**2+2*r*t*(1-t)+a2*t*t for t in [l/9 for l in range(10)]]
    def rim(size,offset=0):
        return [ctr+(r-ctr)*size+n*offset for r in boundary]
    k.tube('Frame',rim(1.115,.027),.038,frame,p,True,3)
    k.tube('Seal',rim(1.012,.019),.019,felt,p,True,2)
    k.tube('Wire',rim(1.034,.038),.0039,al,p,True,2)
    for j,r in enumerate(v):
        for i in range(12):
            pt=r.lerp(v[(j+1)%3],(i+.5)/12)
            pt=ctr+(pt-ctr)*1.123+n*.064
            k.rod('Captive nut',pt-n*.008,pt+n*.003,.0052,al,p,n=8)
    for i,scale in enumerate(LM_LPD_PANES):
        vv=[eye+(r-eye)*scale for r in boundary]
        if glass:k.mesh('Pane'+str(i+1),vv,[tuple(range(len(vv)))],film,p)
        k.tube('Heater',vv,.0038,al,p,True)
        if not left:continue
        mark=k.mat('Inner' if i else 'Outer','DF9182' if i else '95C7A5',.05,.54)
        def tick(h,v):
            d=Vector((-math.tan(radians(h)),-cos(radians(v)),-sin(radians(v))))
            return eye+d*(scale*(a-eye).dot(n)/d.dot(n))+n*.00031
        def line(u,v):k.rod('Etch',u,v,.00057,mark,p,n=6)
        line(tick(0,-2),tick(0,60))
        xaxis=n.cross(Vector((0,0,1))).normalized()
        # choose tangent whose projection onto the view points screen-right
        if xaxis.x>0:xaxis.negate()
        yaxis=n.cross(xaxis)
        q=Matrix((xaxis,yaxis,n)).transposed().to_quaternion()
        for j in range(0,61,2):
            width=2.0 if not j%10 else 1.06
            if j in (0,50): width=7.
            line(tick(-width,j),tick(width,j))
            if j%10==0:
                k.text('LPD',str(j),tick(3.1,j+.9),.0096,mark,p,q)
            if j in (0,50):
                for h in (-5,5):
                    line(tick(h,j-1),tick(h,j+1))
                    k.text('Azimuth','5',tick(h,j-2),.009,mark,p,q)
    if not left:
        a,b=map(Vector,LM_BAR)
        k.rod('Crash bar',a,b,.012,al,p,n=28)
        k.rod('Grip',a.lerp(b,.17),a.lerp(b,.85),.015,felt,p,n=28)
        k.box('Camera mount',(-.51,-1.923,5.29),(.105,.10,.12),felt,p,(.25,0,0),.014)
        k.cyl('Objective',(-.51,-1.969,5.238),.029,.075,felt,p,(1.18,0,0))
        k.tube('Lead',[(-.47-.467*i/192,-1.957+.26*i/192+.012*cos(i*.915),
                  5.372-.126*i/192+.012*sin(i*.915)) for i in range(193)],.004,lead,p,res=2)
    return p


def lm_cabin(prefix='Cabin', location=(0,0,0), rotation=(0,0,0), *,
             program='63',verb='05',noun='09',rows=('01202','00000','00000'),
             alarm=True,contact=False,quantity=False,stopped=False,fuel='',oxidizer='',glass=True):
    """LM-local insert. Parent to the moving LM transform, clear the exterior
    shell behind the camera for interiors. Both panes, panels 1-4, a panel 5
    excerpt and two controller handles. Optical insert, not a pressure hull.
    Set DSKY initial fields here. Use set_dsky(returned_root,frame,...) later.
    Set Emission Strength on prefix+'.Contact', '.Stop', '.Quantity' for cues.
    Timers and quantity digits are dark for unspecified data. Dress for GET
    before exposing them. Key the ACA pivot, ROD and Engine stop buttons.
    """
    k=_Kit(prefix)
    root=k.empty('Cabin',location,rotation)
    for left,name in ((True,'.CDR'),(False,'.LMP')):
        lm_window(prefix+name,left=left,glass=glass).parent=root
    guidance=dsky(prefix+'.DSKY',DSKY_POS,DSKY_ROT,program=program,verb=verb,noun=noun,
                  rows=rows,alarm=alarm)
    guidance.parent=root
    panel=k.mat('Enamel','81857F',.28,.46,noise=224,bump=.000091)
    side=k.mat('Frame','575D59',.34,.5,noise=105,bump=.000113)
    liner=k.mat('Liner','C8BDA6',.07,.64,noise=324,bump=.00017)
    ink=k.mat('Black','1D211E',.12,.51)
    dial=k.mat('Dial','141916',.23,.27,noise=380,bump=.000035)
    key=k.mat('Toggle','CCD5BC',.08,.37,noise=231,bump=.000047)
    grip=k.mat('Handgrip','D7C8A8',.06,.36,noise=162,bump=.000087)
    ice=k.mat('Case','CFD2C7',.37,.4)
    chrome=k.mat('Fastener','BDC2C5',.97,.28,noise=70,bump=.000026)
    letters=_emit(k,'Legend','DDE6DE',.29,'DDE6DA')
    lamp=_emit(k,'Contact',CONTACT,2.54 if contact and not stopped else 0,'142F46',.22)
    stop=_emit(k,'Stop','FD3926',2.1 if stopped else 0,'592423',.21)
    # An incandescent source diffused through the coloured cap. Preserve a
    # dim rim and the hard reflections of the guards when power is applied.
    for mat,rgb,is_round in ((stop,'FD3926',False),(lamp,CONTACT,True)):
        nodes=mat.node_tree.nodes
        link=mat.node_tree.links.new
        uv=nodes.new('ShaderNodeTexCoord')
        uv.location=(-1120,-335)
        xy=nodes.new('ShaderNodeVectorMath')
        xy.operation='MULTIPLY'
        xy.location=(-910,-335)
        xy.inputs[1].default_value=(1,1,0) if is_round else (1,0,1)
        link(uv.outputs['Generated'],xy.inputs[0])
        distance=nodes.new('ShaderNodeVectorMath')
        distance.location=(-700,-335)
        distance.operation='DISTANCE'
        distance.inputs[1].default_value=(.5,.5,0) if is_round else (.5,0,.5)
        link(xy.outputs[0],distance.inputs[0])
        tint=nodes.new('ShaderNodeValToRGB')
        tint.location=(-470,-335)
        rr=tint.color_ramp
        rr.interpolation='EASE'
        rr.elements[0].color=_rgba(rgb)
        rr.elements[1].position=.51 if is_round else .67
        rr.elements[1].color=tuple(v*.135 for v in _rgba(rgb)[:3])+(1,)
        link(distance.outputs[1],tint.inputs[0])
        link(tint.outputs[0],nodes['Principled BSDF'].inputs['Emission Color'])
    qty=_emit(k,'Quantity','FF3925',2.9 if quantity else 0,'A49B85')
    green=_emit(k,'Timer','E2E5C2',1.14,'A8AD84')
    B=k.box
    def text(p,x,z,t,size=.0034,y=-.001):
        k.text('Label',t,(x,y,z),size,letters,p)
    def disk(p,name,x,z,r,y,depth,mat,n=28):
        return k.cyl(name,(x,y,z),r,depth,mat,p,(pi/2,0,0),n=n,bevel=min(r*.12,depth*.18))
    def plate(parent,num,pos,tilt,w,h):
        p=k.empty('Panel'+str(num),pos,(-tilt,0,pi),parent)
        B('Backplate',(0,.025,0),(w,.048,h),side,p,bevel=.006)
        B('Enclosure',(0,.003,0),(w-.002,.006,h-.002),panel,p,bevel=.0023)
        for s in (-1,1):
            for i in range(5):
                _fastener(k,p,s*(w*.5-.008),(i-2)*(h-.02)*.25,-.0008,chrome,ink,.0033)
            for i in range(3):
                _fastener(k,p,(i-1)*(w-.04)*.25,s*(h*.5-.008),-.0008,chrome,ink,.0033)
        return p
    def flip(p,x,z,tag,d=1):
        disk(p,'Nut',x,z,.009,-.003,.006,chrome,6)
        disk(p,'Boot',x,z,.0061,-.006,.007,ink)
        k.rod('Stem',(x,-.007,z),(x,-.022,z+.010*d),.0029,chrome,p)
        k.rod('Tip',(x,-.017,z+.006*d),(x,-.029,z+.014*d),.004,key,p)
        text(p,x,z+.020,tag,.0036)
    def knob(p,x,z,tag,a):
        disk(p,'Bezel',x,z,.024,-.003,.004,side)
        disk(p,'Selector',x,z,.019,-.012,.021,panel)
        B('Pointer',(x,-.025,z),(.037,.012,.009),ice,p,(0,a,0),.002)
        text(p,x,z+.029,tag,.0036)
    def contact_lens(p,x,z):
        disk(p,'Socket',x,z,.0151,-.003,.008,chrome)
        disk(p,'Shadow',x,z,.0136,-.007,.005,ink)
        disk(p,'LUNAR CONTACT',x,z,.0125,-.0098,.005,lamp,n=48)
        text(p,x-.006,z+.023,'LUNAR CONTACT',.00384)
        for i in range(-4,5):
            for j in range(-4,5):
                if (i*i+j*j)<21:
                    k.cyl('Lens cut',(x+i*.00244,-.01234,z+j*.00244),.00095,.00048,lamp,p,
                          (pi/2,0,0),n=6,r2=.00047)
    def tape(p,x,z,w,h,tag):
        B('Tape rim',(x,-.003,z),(w+.01,.006,h+.01),ice,p,bevel=.002)
        B('Tape',(x,-.007,z),(w,.005,h),dial,p,bevel=.0018)
        text(p,x,z+h*.5+.01,tag)
        for j in range(31):
            L=w*(.44 if j%5==0 else .22)
            B('Graduation',(x-w*.44+L*.5,-.00956,z+(j-15)*h*.03),(L,.0001,.00087),letters,p)
        B('Cursor',(x+w*.11,-.011,z-.01),(w*.64,.001,.0036),key,p)
    def ball(p,x,z):
        disk(p,'Attitude bezel',x,z,.068,-.002,.013,side,8)
        disk(p,'Roll ring',x,z,.064,-.011,.013,ink,8)
        dialroot=k.empty('Attitude',(x,-.015,z),parent=p)
        # Two hemispheres with painted pitch lines just proud of the sphere.
        r=.054
        for sign,m in ((1,ice),(-1,ink)):
            v=[];f=[]
            for j in range(16):
                lat=sign*(pi*.5-.0001)*j/15
                for i in range(48):
                    a=i*tau/48
                    v.append((r*cos(lat)*sin(a),-r*cos(lat)*cos(a),r*sin(lat)))
            for j in range(15):
                for i in range(48):
                    ia=48*j+i
                    ib=48*j+(i+1)%48
                    face=(ia,ib,ib+48,ia+48)
                    f.append(face if sign>0 else face[::-1])
            k.mesh('Sphere',v,f,m,dialroot,True)
            for j in range(1,7):
                lat=sign*j*pi/18
                l=.49 if j%3==0 else .25
                k.tube('Pitch',[(.05435*cos(lat)*sin(i*l/6),-.05435*cos(lat)*cos(i*l/6),
                                 .05435*sin(lat)) for i in range(-6,7)],.00042,
                       ink if sign>0 else ice,dialroot)
        for j in range(36):
            a=j*pi/18
            B('Scale',(x+.057*sin(a),-.018,z+.057*cos(a)),(.00115,.0008,.005 if j%3==0 else .0026),ice,p,(0,a,0))
        B('Index',(x,-.0703,z),(.077,.0012,.0019),chrome,p)
        B('Index',(x,-.0706,z),(.0016,.0011,.073),side,p)
    # Fill around the apertures, leaving space for the lower glare fence,
    # the pressure cylinder and separate front work panels.
    B('Wall behind fascia',(0,-2.039,4.786),(.84,.074,1.55),side,root,bevel=.025)
    B('Head liner',(0,-1.41,5.607),(2.27,1.458,.13),liner,root,bevel=.048)
    B('Floor',(0,-1.324,3.524),(2.182,1.058,.072),side,root,bevel=.014)
    for sign in (1,-1):
        a,b,c=[Vector((sign*x,y+.013,z)) for x,y,z in LM_WINDOW]
        h1=(.369*sign,-2.04,5.547)
        h2=(.399*sign,-1.82,4.388)
        h3=(1.15*sign,-1.619,4.467)
        h4=(1.14*sign,-1.54,5.538)
        for face in ((a,b,h2,h1),(b,c,h3,h2),(c,a,h1,h4),(c,h4,h3)):
            k.mesh('Mask',list(face),[tuple(range(len(face)))],side,root)
        B('Crown',(.574*sign,-1.83,5.472),(.53,.54,.163),liner,root,(0,sign*.11,0),.051)
        B('Gusset',(.33*sign,-1.947,4.771),(.28,.043,.708),ink,root)
        B('Trim',(.488*sign,-1.856,4.231),(.161,.049,.59),side,root,bevel=.009)
    # Folding card on the commander's side, out of the sight line.
    card=k.empty('Cue card',(.315,-1.828,5.342),(-.041,.035,pi),root)
    for index,(dx,dz) in enumerate(((.005,-.006),(-.008,-.003),(0,0))):
        B('Paper',(dx,.0012*(2-index),dz),(.121,.0007,.130),ice,card,(0,.028*(2-index),0),.00021)
    for j in range(10):
        B('Rule',(0,-.0005,.041-.0094*j),(.103,.00012,.00036),ink,card)
    for j,label in enumerate(('LUNAR LANDING','PROGRAM','P63','P64','ATT HOLD','P66','CONTACT LIGHT','ENGINE STOP')):
        k.text('Cue',label,(-.003,-.0008,.051-.0108*j),.0037,ink,card)
    for x in (-.041,.041):
        B('Tape',(x,-.0013,.067),(.021,.0007,.039),liner,card,(0,2*x,0))
    # Main fascia, panel positions estimated from the LM-6 layout using DSKY width.
    for sign in (-1,1):
        p=plate(root,1 if sign<0 else 2,(-sign*.1815,-1.929,5.116),.071,.362,.595)
        ball(p,.045*sign,-.059)
        tape(p,-sign*.053,-.041,.035,.103,'RANGE')
        tape(p,-sign*.104,-.041,.037,.103,'RATE')
        for j,t in enumerate(('MODE','ENG ARM','REG 1','REG 2','ALT','VEL')):
            flip(p,(j-2.5)*.049,-.215,t,1 if j%3 else -1)
        for j,t in enumerate(('RATE','THR CONT','ASCENT','DESCENT')):
            flip(p,j*.064-.123,-.155,t,-1)
        knob(p,.116,-.148,'PRPLNT QTY MON' if sign<0 else 'MODE',-.42)
        for j,tag in enumerate(('THRUST','TEMP','PRESS')):
            tape(p,-sign*(.035+j*.046),.065,.031,.067,tag)
        B('Glass',(sign*.110,-.002,.063),(.091,.009,.078),ink,p,bevel=.003)
        B('Scale',(sign*.110,-.008,.063),(.081,.004,.071),ice,p,bevel=.001)
        B('X pointer',(sign*.110,-.0105,.063),(.001,.001,.068),ink,p)
        B('Y pointer',(sign*.110,-.0107,.063),(.080,.001,.001),ink,p)
        for j in range(4):
            for i in range(5):
                u=-.094+j*.052
                label=(('CES AC','ASC PRESS','DES REG','DES QTY','')[i] if j==0 and sign<0 else '')
                B('Caution',(u,-.003,.273-i*.014),(.050,.007,.0129),qty if label=='DES QTY' else side,p,bevel=.0009)
                if label:k.text('Caution legend',label,(u,-.0068,.273-i*.014),.0041,ink,p)
        for tag,u,w in (('MISSION TIMER',-.108,.111),('EVENT TIMER',-.01,.064),('HELIUM',.125,.064)):
            B(tag,(u,-.003,.155),(w,.008,.026),dial,p,bevel=.003)
            text(p,u,.178,tag,.0041)
        if sign<0:
            contact_lens(p,-.005,.074)
            for tag,z0,v in (('FUEL',.140,fuel),('OXIDIZER',.172,oxidizer)):
                B(tag,(.056,-.004,z0),(.046,.008,.022),dial,p,bevel=.002)
                text(p,.056,z0+.0154,tag,.0041)
                if v:_number(k,p,tag,.056,-.0081,z0,.0134,str(v).zfill(2),green)
            if stopped:_number(k,p,'Frozen',-.108,-.0071,.155,.0125,'9023447',green)
        else:
            for j in range(3):flip(p,(j-1)*.024,.105,('DC','AC','TEST')[j])
        for pos in (-.155,.155):
            if sign*pos<0:continue
            B('Glare fence',(pos*1.19,-.050,0),(.005,.135,.582),ink,p,bevel=.0017)
    p3=plate(root,3,(0,-1.864,4.724),.339,.777,.198)
    contact_lens(p3,.339,.062)
    for j,t in enumerate(('CABIN','S-BAND','GUID CONT','RCS','GIMBAL','PROP')):
        u=(j-2.5)*.112
        knob(p3,u,.033,t,.32*(j%3-1))
        for i in range(3):
            flip(p3,u+(i-1)*.029,-.047,('ON','AUTO','OFF')[i],1 if (i+j)%3 else -1)
    p4=plate(root,4,(0,-1.805,4.535),.59,.333,.223)
    for i in range(3):
        flip(p4,-.133,.051-i*.057,('LAMP','TEST','DIM')[i])
        flip(p4,.133,.051-i*.057,('HOLD','MODE','RATE')[i],-1)
    # Window cheeks and the lower pressure bulkhead.
    B('Forward hatch',(0,-1.835,4.003),(.806,.042,.812),liner,root,bevel=.021)
    B('Hatch gasket',(0,-1.875,4.003),(.868,.043,.864),ink,root,bevel=.019)
    for sign in (-1,1):
        B('Knee panel',(sign*.685,-1.926,4.128),(.463,.155,.954),side,root,bevel=.013)
        B('Sidewall',(sign*1.094,-1.296,4.616),(.084,.814,1.31),panel,root,bevel=.018)
        for i in range(5 if sign>0 else 4):
            for j in range(15):
                pos=(sign*1.048,-1.609+j*.041,5.169-i*.039)
                k.cyl('Breaker',pos,.0105,.029,ink,root,(0,pi/2,0),n=14)
    # Distinct pivots at controller bases. The right-hand thumb fits around a 40 mm post.
    for sign,x,name in ((1,ACA_POS[0],'ACA'),(-1,-ACA_POS[0],'LMP grip'),(-1,TTCA_POS[0],'TTCA')):
        _,y,z=TTCA_POS if name=='TTCA' else ACA_POS
        box=k.empty('Stand',(x,y,z-.129),parent=root)
        B('Controller',(0,0,-.065),(.149,.152,.101),side,box,bevel=.013)
        for j in range(5):k.cyl('Pleat',(0,0,-.014+.007*j),.062-.004*j,.007,ink,box,bevel=.002)
        pivot=k.empty(name,parent=box)
        k.cyl('Lower',(0,0,.033),.021,.041,ice,pivot,bevel=.004)
        k.cyl('Grip',(0,0,.102),.021,.124,grip,pivot,bevel=.009,r2=.0186)
        for j in range(4):
            k.ball('Rest',(-sign*.009,-.008,.061+.026*j),.014,grip,pivot,(1,1,.69))
        B('Head',(0,-.011,.167),(.047,.066,.033),grip,pivot,(.13,0,0),.012)
        k.cyl('Trigger',(0,-.046,.165),.009,.013,ink,pivot,(pi/2,0,0))
    # Under the left glare shield, between the controllers on the crew side
    # of the pressure liner. Clear the TTCA, rate switch and the sight line.
    B('Switch console',(.555,-1.793,4.475),(.295,.186,.238),side,root,bevel=.018)
    p5=plate(root,5,(.555,-1.649,4.506),.287,.291,.231)
    text(p5,-.028,.056,'ENGINE STOP',.0065)
    B('Stop housing',(-.028,-.012,.009),(.051,.024,.053),ink,p5,bevel=.003)
    B('Switch flange',(-.028,-.0021,.009),(.071,.004,.078),side,p5,bevel=.003)
    for u in (-1,1):
        for v in (-1,1):
            _fastener(k,p5,-.028+u*.030,.009+v*.033,-.0042,chrome,ink,.0026)
    B('Stop bezel',(-.028,-.023,.009),(.043,.005,.043),chrome,p5,bevel=.004)
    B('Stop recess',(-.028,-.025,.009),(.040,.006,.040),ink,p5,bevel=.0037)
    B('Engine stop',(-.028,-.024 if stopped else -.029,.009),(.035,.013,.035),stop,p5,bevel=.0037)
    for t in (-1,1):
        B('Guard',(-.028+t*.026,-.025,.009),(.005,.047,.059),chrome,p5,bevel=.0018)
        B('Guard lip',(-.028+t*.026,-.0475,.009),(.006,.006,.054),chrome,p5,bevel=.0027)
    for j in range(3):flip(p5,.065+j*.027,-.033,('DES','ARM','AUTO')[j])
    B('Throttle support',(.794,-1.665,4.401),(.125,.168,.186),side,root,bevel=.012)
    B('Rate support',(.713,-1.605,4.553),(.046,.093,.066),side,root,bevel=.005)
    rod=k.empty('ROD',LM_ROD_POS,parent=root)
    x,y,z=LM_ROD_POS
    B('Switch mount',(x,y-.017,z-.048),(.056,.081,.061),side,root,bevel=.006)
    k.cyl('Nut',(x,y,z-.015),.012,.005,chrome,root,n=6,bevel=.00044)
    k.cyl('Retainer',(x,y,z-.011),.007,.006,ink,root,n=24,bevel=.0007)
    for sign in (-1,1):
        k.cyl('Screw',(x+sign*.02,y-.038,z-.017),.0036,.002,chrome,root,bevel=.00035)
        B('Driver',(x+sign*.02,y-.038,z-.0159),(.005,.00081,.00021),ink,root,(0,0,.34*sign))
    k.cyl('Rate lever',(0,0,-.005),.005,.041,chrome,rod)
    k.cyl('Rate tip',(0,0,.013),.008,.022,key,rod,bevel=.002)
    return root



# Mare Tranquillitatis • east, north in metres relative to landed LM.
SITE_LATLON=(.67416,23.47314)
WEST=(540.,-105.,190.,30.)           # centre E,N, diameter, depth
LITTLE_WEST=(74.,4.,40.,4.)
DOUBLE=(-9.85,-1.74,12.,6.)
REST_ROT=tuple(radians(a) for a in (-4.4,.5,-76.7))
REST_POS=(0.,0.,-.030)
# Reconstructed attitude at the 750 ft call. A ray through the aligned 35°
# marks meets the NE apron of West near x=588 y=-12. Optional lens 54 mm.
WEST_POS=(1260.,94.,228.6)
WEST_ROT=tuple(radians(a) for a in (-15.96,0.,-81.12))
WEST_AIM=tuple(a+b for a,b in zip(LM_EYE,(math.tan(radians(7)),-cos(radians(36)),-sin(radians(36)))))
HANDOFF_POS=(2.,3.,5.7)
HANDOFF_ROT=tuple(radians(a) for a in (-3.,.5,-75.))
RIGHT_EYE=(-.56,-1.49,5.18)
RIGHT_AIM=(-.95,-2.58,4.69)
RIGHT_HFOV=55.
MARKER=(-17.6,3.4,.56,.33) # constructed split stone E,N, width,height
# Reconstructed geography dress anchors. q and v from LOOK 22 pixel ratios.
EJECTA=((264.55,-13.2,3.5,2.0),(294.25,-70.4,4.6,2.45),
        (-76.45,46.75,2.45,1.49),(-72.4,42.1,1.93,1.13),
        (-69.7,44.9,1.70,1.02),(-19.8,52.8,1.,.5))
GRAVITY_MOON=1.62
DUST_ELEVATION=2.6

# Final approach and settling, indexed by J frames.
# XYZ rotations below are degrees. These are staging keys, not telemetry.
# At 317 the LM moves left at .63 m/s and down at .52. The two soles have
# about 45 mm vertical separation from their different patches of ground.
J_SETTLE=(
    (247,(-.23,2.04,1.795),(-3.85,-1.,-74.7)),
    (305,(-.159,.604,.400),(-3.5,-1.1,-74.68)),
    (317,(-.078,.300,.138),(-3.455,-1.,-74.7)),
    (319,(-.064,.249,.095),(-3.329,-.5,-74.7)),
    (324,(-.034,.130,.040),(-4.,-.1,-75.2)),
    (329,(-.010,.033,-.007),(-4.35,.4,-76.4)),
    (333,(-.002,.009,-.023),(-4.47,.49,-76.74)),
    (341,(0,.001,-.029),(-4.38,.5,-76.7)),
    (353,REST_POS,(-4.4,.5,-76.7)))
# Left, aft, right hinge angles in degrees for the 1.70 m probes. Each tip
# follows its own patch of soil until burial. The ladder foot has none.
J_PROBES=(
    (247,5.,-5.,-5.),(248,5.,-5.,-12.8),(250,5.,-5.,-18.7),
    (253,5.,-5.,-25.3),(254,5.,-8.6,-27.2),(255,5.,-12.2,-29.0),
    (256,12.4,-15.2,-30.7),(258,19.2,-20.6,-33.8),(262,28.4,-28.2,-39.3),
    (266,35.1,-34.8,-44.3),(270,40.7,-39.8,-48.9),(275,46.8,-45.5,-54.3),
    (280,52.3,-51.,-59.3),(285,57.3,-55.9,-64.),(290,62.1,-60.5,-68.6),
    (295,66.5,-65.,-73.1),(300,70.7,-69.3,-77.5),(305,74.9,-73.5,-81.7),
    (310,78.6,-76.9,-85.3),(315,82.1,-80.4,-88.8),(317,83.5,-81.8,-90.),
    (319,85.5,-82.9,-90.),(324,88.,-86.9,-90.),(329,90.,-89.7,-90.),(333,90.,-90.,-90.))

def key_touchdown(lander,frame=317,*,cabin=None):
    """Optional final approach for J. Key an upright deployed eagle() root
    in site coordinates from frame-70 until frame+36, and its probes.
    For the optional cabin, first parent lm_cabin() to lander at identity.
    The helper keys its blue lamps, then their extinction and the red stop
    lamp and 5 mm of pushbutton travel. It leaves other displays and the earlier
    flight to the shot. Use tranquility(contact_frame=frame) for the soil.
    """
    offset=frame-317
    def linear(obj,paths):
        for curve in obj.animation_data.action.fcurves:
            if curve.data_path in paths:
                for pt in curve.keyframe_points:
                    if frame-70<=pt.co.x<=frame+36:pt.interpolation='LINEAR'
    if lander.rotation_mode!='XYZ':
        raise ValueError('Use the standard XYZ eagle root in site coordinates')
    for f,pos,angles in J_SETTLE:
        lander.location=pos
        lander.rotation_euler=tuple(radians(a) for a in angles)
        for path in ('location','rotation_euler'):
            lander.keyframe_insert(path,frame=f+offset)
    linear(lander,('location','rotation_euler'))
    pivots={o.name.rsplit('.',1)[-1]:o for o in lander.children_recursive
            if o.name.endswith(' Probe pivot')}
    for index,side in enumerate(('Left','Aft','Right')):
        pivot=pivots[side+' Probe pivot']
        for row in J_PROBES:
            pivot.rotation_euler.x=radians(row[index+1])
            pivot.keyframe_insert('rotation_euler',index=0,frame=row[0]+offset)
        linear(pivot,('rotation_euler',))
    if cabin is not None:
        prefix=cabin.name.rsplit('.',1)[0]
        button=next(o for o in cabin.children_recursive if o.name==prefix+'.Engine stop')
        for f,y in ((349,-.029),(353,-.024)):
            button.location.y=y
            button.keyframe_insert('location',index=1,frame=f+offset)
        for label,samples in (('Contact',((246,0.),(247,2.54),(352,2.54),(353,0.))),
                              ('Stop',((352,0.),(353,2.1)))):
            tree=bpy.data.materials[prefix+'.'+label].node_tree
            socket=tree.nodes['Principled BSDF'].inputs['Emission Strength']
            for f,strength in samples:
                socket.default_value=strength
                socket.keyframe_insert('default_value',frame=f+offset)
            tree.animation_data.action.name=prefix+'.'+label+' cue'
            for curve in tree.animation_data.action.fcurves:
                if curve.data_path==socket.path_from_id('default_value'):
                    for pt in curve.keyframe_points:pt.interpolation='CONSTANT'
    return lander

def regolith(prefix='Mare', *, rock=False):
    """Dry, rough basaltic fines under a single LM_SUN. Meter-space texture.
    Includes a mild opposition brightening. Keep north aligned to world +Y.
    rock=True for darker freshly broken material on the scattered blocks.
    """
    k=_Kit(prefix)
    m=k.mat('Breccia' if rock else 'Fines','43413F' if rock else MARE,.0,.88)
    nt=m.node_tree
    add=nt.nodes.new;link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Specular IOR Level'].default_value=.095
    geo=add('ShaderNodeNewGeometry')
    geo.location=(-1470,495)
    tex=add('ShaderNodeTexCoord')
    tex.location=(-1470,-60)
    def op(kind,l,r,x,y):
        o=add('ShaderNodeMath')
        o.operation=kind
        o.location=(x,y)
        for inp,v in zip(o.inputs,(l,r)):
            if isinstance(v,(float,int)):inp.default_value=v
            else:link(v,inp)
        return o.outputs[0]
    # Dark earth, lighter fresh ejecta. Phase term is optical only.
    dot=add('ShaderNodeVectorMath')
    dot.location=(-1220,490)
    dot.operation='DOT_PRODUCT'
    dot.inputs[1].default_value=LM_SUN
    link(geo.outputs['Incoming'],dot.inputs[0])
    # The opposition effect belongs to fine dust. Vertical fractures should
    # stay dark when the soil seen next to the shadow washes out.
    phase=op('POWER',op('MAXIMUM',dot.outputs[1],.0,-1020,560),11.,-850,560)
    surge=op('ADD',op('MULTIPLY',phase,.23 if rock else 1.65,-670,560),.74 if rock else .98,-492,560)
    point=tex.outputs['Object']
    def noise(scale,y):
        n=add('ShaderNodeTexNoise')
        n.location=(-1200,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=4.
        n.inputs['Roughness'].default_value=.64
        link(point,n.inputs['Vector'])
        return n.outputs[0]
    patch=noise(3.5 if rock else .27,220)
    rough=noise(36. if rock else 5.,-80)
    grit=noise(344. if rock else 205.,-400)
    def detail(asset,file,size,y):
        return _detail_map(m,prefix,asset,file,point,size,(-1020,y),rock)
    if rock:
        speckle=detail('rock_boulder_dry','color.jpg',.88,-780)
        value=op('MAXIMUM',op('SUBTRACT',op('MULTIPLY',speckle,3.4,-790,-740),.89,-610,-560),.14,-405,-581)
        layers=[(speckle,.014,.81),(rough,.014,.82),(grit,.0023,.84)]
    else:
        # Three scales of relief. The first adds broken rims and smaller
        # impacts below the terrain grid. Offset the sample axes between maps.
        warp=add('ShaderNodeVectorMath')
        warp.operation='MULTIPLY_ADD'
        warp.location=(-1520,-840)
        link(noise(.043,-762).node.outputs['Color'],warp.inputs[0])
        warp.inputs[1].default_value=(6.2,6.2,0.)
        link(point,warp.inputs[2])
        pits=_detail_map(m,prefix,'moon_01','disp.png',warp.outputs[0],91.73,(-1000,-1430))
        clods=detail('moon_01','disp.png',3.1,-768)
        fines=detail('moon_macro_01','disp.png',.4,-1110)
        value=op('ADD',op('MULTIPLY',fines,1.16,-781,-1011),.37,-575,-611)
        # Break the horizon at the scale of the ejecta but keep the last
        # few metres relatively smooth. Use fixed ground space, never camera LOD.
        radius=add('ShaderNodeVectorMath')
        radius.operation='LENGTH'
        radius.location=(-1210,-1760)
        link(point,radius.inputs[0])
        broad=add('ShaderNodeMapRange')
        broad.location=(-963,-1730)
        for sock,v in zip(list(broad.inputs)[1:5],(62.,252.,.083,1.276)):sock.default_value=v
        link(radius.outputs[1],broad.inputs[0])
        layers=[(pits,broad.outputs[0],.69),(clods,.022,.7),(rough,.022,.62),(fines,.009,.91),(grit,.0022,.62)]
    mottling=op('ADD',op('MULTIPLY',patch,.68,-961,210),op('MULTIPLY',grit,.93,-973,-292),-765,172)
    value=op('MULTIPLY',op('ADD',mottling,.18,-562,174),value,-374,144)
    value=op('MULTIPLY',value,surge,-184,297)
    c=add('ShaderNodeVectorMath')
    c.operation='SCALE'
    c.inputs[0].default_value=m.diffuse_color[:3]
    c.location=(21,376)
    link(value,c.inputs['Scale'])
    link(c.outputs[0],p.inputs['Base Color'])
    prev=None
    for j,(v,d,st) in enumerate(layers):
        b=add('ShaderNodeBump')
        b.location=(-665+209*j,-365-172*j)
        b.inputs['Strength'].default_value=st
        if isinstance(d,bpy.types.NodeSocket):link(d,b.inputs['Distance'])
        else:b.inputs['Distance'].default_value=d
        link(v,b.inputs['Height'])
        if prev:link(prev,b.inputs['Normal'])
        prev=b.outputs[0]
    link(prev,p.inputs['Normal'])
    p.location=(480,134)
    nt.nodes['Material Output'].location=(811,132)
    return m

def tranquility(prefix='Base',location=(0,0,0),rotation=(0,0,0),*,stones=True,contact_frame=None):
    """I and J use the same deterministic clearing, crater apron and rocks.
    Returns ground MESH at LM datum. Use ground.ray_cast((x,y,2000),(0,0,-1))
    for local dressing. Children include named split stone and e1-e4 blocks.
    Densest within 25 m of the feet. No exhaust marks, footprints or dust.
    With stones=True, pass contact_frame=317 for the growing lips of displaced
    soil in J. Leave it unset for I. Adjust local shape keys if the pad path
    changes. Angles REST_ROT give a mean 4 cm pad sink when
    root of eagle() is at REST_POS. The site is a reconstruction, not a DEM.
    """
    import numpy as np
    import random
    rng=random.Random(11071969)
    k=_Kit(prefix)
    mat=regolith(prefix)
    def axis(east):
        # Smooth graded spacing for metres, tens of metres and kilometres.
        def half(is_east):
            x=0.
            out=[]
            while x<62000:
                dx=min(.087+.00079*x*x, .078+max(0,x-7)*.018,3.0)
                if is_east and 80<x<=865:dx=min(dx,1.39)
                if x> (865 if is_east else 345):
                    dx+=.038*(x-(865 if is_east else 345))
                x+=dx
                out.append(x)
            return out
        return np.asarray([-v for v in half(False)[::-1]]+[0.]+half(east))
    xs,ys=axis(True),axis(False)
    nx,ny=len(xs),len(ys)
    x,y=xs[None,:],ys[:,None]
    rr=x*x+y*y
    z=-.5*rr/MOON_R
    # Smooth non-repeating noise, present from 1.8 km undulations to 12 cm.
    def noise(period,Xbase=x,Ybase=y):
        # Integer lattice hash. Stable for arbitrary sampling bounds.
        def pick(X,Y):
            q=np.sin(X*3.1269173+Y*21.321191+period*48.5423)*12531.173
            return 2*(q-np.floor(q)) - 1.
        X=Xbase/period+.416
        Y=Ybase/period+.587
        u=np.floor(X)
        v=np.floor(Y)
        a=X-u;b=Y-v
        a=a*a*(3.-2.*a);b=b*b*(3.-2.*b)
        return (1-b)*((1-a)*pick(u,v)+a*pick(u+1,v))+b*((1-a)*pick(u,v+1)+a*pick(u+1,v+1))
    for per,amp in ((1800,15.),(590,5.5),(198,2.5),(58,.87),(19,.40),(6.5,.145),
                    (2.1,.065),(.79,.03),(.29,.013),(.126,.0062)):
        z+=amp*noise(per)*np.minimum(1.,rr/(.39*per*per+1.))
    def scope(cx,cy,r):
        i,j=np.searchsorted(xs,[cx-r,cx+r])
        l,h=np.searchsorted(ys,[cy-r,cy+r])
        return (slice(l,h),slice(i,j)),x[:,i:j]-cx,y[l:h]-cy
    def crater(cx,cy,r,depth,rim=.13,squash=1.,jag=.026,base=None):
        sl,u,v=scope(cx,cy,1.95*r)
        if u.size<3 or v.size<3:return
        t=np.arctan2(v,u)
        f=rng.uniform(0,tau)
        d=np.hypot(u,v/squash)/r*(1+jag*(np.sin(3*t+f)+np.cos(7*t-f)+.46*np.sin(17*t+2*f)))
        bed=z[sl]
        if base is not None:
            w=np.clip((1.86-d)/.75,0,1)
            bed+=w*w*(3-2*w)*(base+.15*bed-bed)
        bowl=np.maximum(0,1-d*d)**1.31
        mound=np.exp(-((d-1.03)/.172)**2)
        bed+=depth*(mound*rim*(1+.23*np.sin(6*t)) - bowl)
    # Far pits and worn imprints. Keep the photographed neighbourhood clear.
    for count,ext,rlo,rhi in ((560,8900,39,231),(680,2010,8.,40.),(1320,914,1.4,10.4),
                              (1060,209,.67,3.57),(740,61,.19,1.11),(265,25,.136,.60)):
        for _ in range(count):
            cx,cy=rng.uniform(-ext,ext),rng.uniform(-ext,ext)
            r=rng.uniform(rlo,rhi)
            if math.hypot(cx,cy)<7.+1.2*r:continue
            if math.hypot(cx-540,cy+105)<110+r:continue
            if math.hypot(cx-74,cy-4)<23+r:continue
            if math.hypot(cx+10,cy+1.74)<6+r:continue
            if r>5 and math.hypot(cx,cy)<85+1.43*r:continue
            crater(cx,cy,r,r*rng.uniform(.049,.31),rng.uniform(.07,.21),rng.uniform(.84,1.1))
    # West's broken rim: absolute floor around -29, outer lip around -3.
    crater(540,-105,95,26.7,.057,.985,.021,-3.04)
    sl,u,v=scope(540,-105,199)
    z[sl]+=np.exp(-((np.hypot(u,v)-98)/55)**2)*(1.75*noise(16,u,v)+.61*noise(5.7,u,v)+.20*noise(2.1,u,v))
    for _ in range(165):
        a=rng.uniform(0,tau); r=rng.uniform(97,183)
        rad=rng.uniform(1.61,6.)
        crater(540+r*cos(a),-105+r*sin(a),rad,rad*rng.uniform(.057,.24))
    crater(74,4,20.,3.04,.127,.935,.041,-1.)
    crater(-20.6,50.,4.12,.92,.14)
    sl,u,v=scope(-47,26,51)
    z[sl]+=1.65*np.exp(-(u/10)**2-(v/29)**2)
    # Produce a real tilt under the four feet. A gentle rise under the bell
    # accounts for the difference between nominal clearance and the landing.
    sl,u,v=scope(0,0,14)
    norm=Euler(REST_ROT).to_matrix()@Vector((0,0,1))
    d=np.hypot(u,v)
    w=np.clip((10.15-d)/4.6,0,1)
    gz=-(norm.x*u+norm.y*v)/norm.z+.109*np.exp(-(d/1.64)**2)
    gz+=.010*noise(.33,u,v)+.004*noise(.147,u,v)
    z[sl]+=w*w*(3-2*w)*(gz-z[sl])
    crater(-8.21,-2.74,3.83,.33,.075,.81)
    crater(-7.36,-1.67,3.49,.47,.064,.90)
    crater(-12.3,-1.76,3.61,.75,.112,.884)
    # Small superposed pits. Keep the same shots of the inner rim, the
    # exact bearing of the split stone and the surface under the soles.
    path=rng.getstate()
    for i in range(2810):
        if i<1610:
            cx,cy=rng.uniform(262,794),rng.uniform(-330,217)
            r=rng.uniform(1.82,4.24)
        else:
            cx,cy=rng.uniform(-52,110),rng.uniform(-59,67)
            if math.hypot(cx,cy)<7.6 or math.hypot(cx+17.6,cy-3.4)<1.53:continue
            r=rng.uniform(.22,1.42)
        crater(cx,cy,r,r*rng.uniform(.059,.29),rng.uniform(.07,.27))
    rng.setstate(path)
    # A small rise brings the broken crown through the lowest dust.
    sl,u,v=scope(MARKER[0],MARKER[1],6.5)
    z[sl]+=.263*np.exp(-((u/2.1)**2+(v/1.68)**2))
    # Ease the hollow's lip into the slope under the ladder foot.
    sl,u,v=scope(-4.128,-.975,1.48)
    z[sl]-=.03*np.exp(-((u/.84)**4+(v/.84)**4))
    # Preserve the graded grid as quads for subsequent dressing.
    xyz=np.empty((ny,nx,3),dtype=np.float32)
    xyz[:,:,0]=x;xyz[:,:,1]=y;xyz[:,:,2]=z
    ids=np.arange(nx*ny,dtype=np.int32).reshape(ny,nx)
    a=ids[:-1,:-1].ravel()
    faces=np.column_stack((a,a+1,a+nx+1,a+nx))
    mesh=bpy.data.meshes.new(prefix+'.Heights')
    mesh.vertices.add(nx*ny)
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.loops.add(4*len(a))
    mesh.loops.foreach_set('vertex_index',faces.ravel())
    mesh.polygons.add(len(a))
    mesh.polygons.foreach_set('loop_start',np.arange(0,4*len(a),4,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(a),dtype=np.bool_))
    mesh.materials.append(mat)
    mesh.update(calc_edges=True)
    ground=k._obj('Tranquility',mesh,location,rotation,None)
    if not stones:return ground
    def height(u,v):
        j=np.searchsorted(xs,u)-1
        i=np.searchsorted(ys,v)-1
        a=(u-xs[j])/(xs[j+1]-xs[j])
        b=(v-ys[i])/(ys[i+1]-ys[i])
        return (1-b)*((1-a)*z[i,j]+a*z[i,j+1])+b*((1-a)*z[i+1,j]+a*z[i+1,j+1])
    if contact_frame is not None:
        # The leading (southward) edge rolls soil up against the blanket.
        # Each windrow is a separate stationary ring. Only the height grows.
        # This is a local impression, independent of the moving dust.
        load=random.Random(11720)
        lm=Euler(REST_ROT).to_matrix()
        for i,(leg,delay) in enumerate((('Front',2),('Left',12),('Aft',9),('Right',0))):
            pos=lm@Vector((LM_PAD_R*sin(i*pi/2),-LM_PAD_R*cos(i*pi/2),0))
            nv=268
            sections=[(.234,-.029),(.302,.002),(.338,.027),(.37,.042),
                      (.397,.029),(.427,.015),(.466,.005),(.49,.0007),(.520,-.002),(.532,-.014)]
            verts=[];faces2=[];flat=[]
            for a in range(nv):
                t=a*tau/nv
                lead=max(0.,.242*cos(t)-.970*sin(t))
                weight=(.28+.84*lead+.167*sin(5*t+i)+.137*cos(11*t-2.1*i)+
                        .089*cos(28*t)+load.uniform(-.14,.14))
                length=1.+.058*sin(6*t+.57*i)+.028*sin(17*t)+.057*lead
                base=a*len(sections)
                end=((a+1)%nv)*len(sections)
                for j,(radius,z0) in enumerate(sections):
                    r=radius*(1+(length-1)*j/8)+load.uniform(-.008,.008)
                    phi=t+load.uniform(-.012,.012)
                    u,v=pos.x+r*cos(phi),pos.y+r*sin(phi)
                    Z=height(u,v)
                    crumble=load.uniform(-.004,.004)*max(.09,1.-max(0,j-4)*.215)
                    h=min(.047,z0*weight+crumble) if z0>0 else z0
                    verts.append((u,v,Z+h))
                    flat.append((u,v,Z-.009))
                    if j:faces2.append((base+j-1,base+j,end+j,end+j-1))
            edge=k.mesh(leg+' soil',flat,faces2,mat,ground,True)
            edge.shape_key_add(name=k._name('Undisturbed'))
            edge.data.shape_keys.name=k._name(leg+' load')
            key=edge.shape_key_add(name=k._name('Compressed'))
            key.data.foreach_set('co',np.asarray(verts,dtype=np.float32).ravel())
            for offset,amount in ((0,0.),(4,.46),(12,1.)):
                key.value=amount
                key.keyframe_insert('value',frame=contact_frame+delay+offset)
            edge.data.shape_keys.animation_data.action.name=k._name(leg+' soil motion')
    basalt=regolith(prefix,rock=True)
    # Keep stone placement independent of how finely a broken face is sampled.
    chips=random.Random(19690720)
    def block(u,v,w,h,size,split=0):
        # Intersect oblique fracture planes with a weathered rounded block.
        # Offset the two sides of the named split by one hand's width in depth.
        from mathutils.noise import noise as relief
        r=chips.uniform
        Z=height(u,v)
        start=len(verts)
        angle=r(-pi,pi) if not split else -.19
        ca,sa=cos(angle),sin(angle)
        thick=r(.52,.97) if not split else (.65 if split<0 else .50)
        shear,bank,grade=r(-.23,.23),r(-.29,.33),r(-.32,.32)
        phase=(r(0,12),r(0,12),r(0,12))
        planes=[]
        for i in range(chips.randint(5,10)):
            a=i*2.39996+r(-.55,.55)
            b=r(-.89,1.24)
            l=r(.76,1.24)
            planes.append((l*cos(a)*cos(b),l*sin(a)*cos(b),l*sin(b)))
        power=r(2.5,5.5)
        # Tilt, shear and break the ejecta. Some flat slabs barely protrude,
        # some stand on edge. Preserve the reconstructed block under the 35° mark.
        vary=(size==7 and u>200 and not (586.<u<590. and -14.<v<-9.))
        embed=0.
        if vary:
            embed=phase[0]*.032
            shear*=1.85
            bank*=2.36
            grade*=1.85
            thick*=.70+.028*phase[2]
            planes.extend(((.43*cos(phase[0]),.59*sin(phase[0]),1.+.036*phase[1]),
                           (1.24*cos(phase[2]),1.31*sin(phase[2]),.48)))
        nu,nv=2*size,size
        for j in range(nv+1):
            for i in range(nu if 0<j<nv else 1):
                b=pi*((j+r(-.23,.23) if 0<j<nv else j)/nv-.5)
                t=tau*(i+r(-.26,.26))/nu
                x,y,z0=cos(t)*cos(b),sin(t)*cos(b),sin(b)
                scale=max((abs(x)**power+abs(y)**power+abs(z0)**power)**(1/power),
                          *(x*a+y*b+z0*c for a,b,c in planes))
                if split:
                    scale=max(scale,-split*y*1.32+.19*z0+.20*x)
                # Larger cracks break only one side of the surface.
                s=(x/scale,y/scale,z0/scale)
                def ridge(freq):
                    return relief(tuple(freq*s[i]+phase[i] for i in range(3)))
                rough=.121*ridge(1.6)+.064*ridge(3.4)+.029*ridge(8.4)
                if size>10:
                    rough+=.024*ridge(18)+.011*ridge(36)-.054*max(0.,1-14*abs(ridge(2.1)))
                if vary:rough=1.55*rough-.08*max(0.,1-5*abs(ridge(1.41)))
                f=1./scale+rough
                a=.5*w*(x*f+shear*z0); b=.5*w*thick*y*f
                dz=h*(.2-embed+.73*z0*f+.47*(bank*x+grade*y))
                verts.append((u+a*ca-b*sa,v+b*ca+a*sa,Z+dz))
        def at(i,j):
            if j==0:return start
            if j==nv:return start+1+nu*(nv-1)
            return start+1+(j-1)*nu+i%nu
        for j in range(nv):
            for i in range(nu):
                a,b,c,d=at(i,j),at(i+1,j),at(i+1,j+1),at(i,j+1)
                if a!=b:faces2.append((a,b,d))
                if d!=c:faces2.append((b,c,d))
    def stone(u,v,w,h,detail=False):
        # Reserve the first probe's scrape. Keep the same random stream on
        # both visits, even for stones moved off the contact line.
        if -1.85<u<-1.14 and 5.55<v<6.69:
            u-=.86
        # Angular debris, from slabs nearly buried in the silt to upended chunks.
        if detail and (w>1.45 or math.hypot(u,v)<24.):
            block(u,v,w,h,5 if w<1.45 else 7)
            return
        Z=height(u,v)
        start=len(verts)
        n=chips.choice((5,6,7,8))
        a=chips.uniform(0,tau)
        sa,ca=sin(a),cos(a)
        shape=chips.uniform(.43,1.)
        lean=chips.uniform(-.36,.36); slope=chips.uniform(-.45,.58)
        radii=[chips.uniform(.77,1.19) for _ in range(n)]
        angles=[tau*(j+chips.uniform(-.26,.26))/n for j in range(n)]
        dz0=chips.uniform(-.23,.36)
        rings=[(-.82,.68),(dz0,1.),(chips.uniform(.38,.96),chips.uniform(.35,.94))]
        for j,(dz,r) in enumerate(rings):
            for i,t in enumerate(angles):
                rad=.5*w*r*radii[i]*chips.uniform(.89,1.08)
                X=rad*cos(t)+lean*w*dz;Y=shape*rad*sin(t)
                H=Z+h*(dz+slope*cos(t)+chips.uniform(-.17,.17))
                verts.append((u+ca*X-sa*Y,v+sa*X+ca*Y,H))
                if j:
                    q=start+(j-1)*n
                    l=(i+1)%n
                    faces2.extend(((q+i,q+l,q+n+i),(q+l,q+n+l,q+n+i)))
        faces2.append(tuple(start+i for i in reversed(range(n))))
        faces2.append(tuple(start+2*n+i for i in range(n)))
    for j,(u,v,w,h) in enumerate((MARKER,)+EJECTA):
        verts=[];faces2=[]
        if j in (0,2):
            block(u-.086*w,v-.172*w,w*.78,h,42 if not j else 24,-1)
            block(u+.105*w,v+.136*w,w*.585,h*.56,32 if not j else 19,1)
        else:
            block(u,v,w,h,17)
        if j==6:
            for t in (-1,1):block(u+t*.89,v+.22,.49,.28,11)
        name=('Split stone','q1','v2','e1','e2','e3','e4')[j]
        obj=k.mesh(name,verts,faces2,basalt,ground,True)
    # Local spalls at the feet of larger blocks. Small irregularities catch
    # the light but most of a fragment remains below the surface.
    def debris(u,v,w,count):
        for _ in range(count):
            t=chips.uniform(0,tau)
            d=chips.uniform(.42,1.58)*w
            width=w*chips.uniform(.024,.19)
            stone(u+d*cos(t),v+d*sin(t),width,width*chips.uniform(.23,.79))
    verts=[];faces2=[]
    for u,v,w,h in (MARKER,)+EJECTA:debris(u,v,w,15)
    for count,extent,lo,hi in ((1140,180,.27,1.36),(2310,58,.098,.56),(7800,24,.03,.28)):
        for _ in range(count):
            a=rng.uniform(0,tau)
            d=extent*sqrt(rng.random())
            u=d*cos(a);v=d*sin(a)
            w=min(hi*rng.uniform(.51,1.),lo*(1-rng.random())**(-.53))
            if d<6.1 and w>.088:continue
            if d<68. and w>.49:continue
            if -18.1<u<-17.0 and 2.94<v<3.87:continue
            stone(u,v,w,w*rng.uniform(.22,.65),w>.115)
            if w>.235:debris(u,v,w,4)
    # Rays around the sharp crater and a rubble bed in Little West.
    spray=[]
    for i in range(1870):
        a=rng.uniform(0,tau) if i%3 else rng.gauss(.91,.48)
        r=95+187*rng.random()**1.96
        w=.35+2.97*rng.random()**3.72
        u,v=540+r*cos(a),-105+r*sin(a)
        stone(u,v,w,w*rng.uniform(.41,.87),w>1.79)
        if w>1.5:
            debris(u,v,w,6)
            spray.append((u,v,w))
    # Chips travel in the same direction as the parent slab, then fall
    # short in small clusters, catching the light at differing angles.
    for u,v,w in spray:
        angle=atan2(v+105,u-540)
        for bundle in range(chips.randrange(1,4)):
            d=chips.uniform(-1.1,1.7)*w
            x,y=u+cos(angle)*d,v+sin(angle)*d
            for shard in range(chips.randrange(3,10)):
                a=chips.uniform(0,tau)
                r=chips.uniform(.13,.84)*w
                scale=chips.uniform(.046,.236)*w
                stone(x+r*cos(a),y+r*sin(a),scale,scale*chips.uniform(.18,.63))
    for i in range(198):
        a=rng.uniform(0,tau)
        r=10*rng.random()
        w=.22+1.93*rng.random()**3
        stone(74+r*cos(a),4+r*sin(a),w,.64*w)
    k.mesh('Rays and fragments',verts,faces2,basalt,ground)
    # Sparse grit caught in the raking light close to the pads. One mesh.
    verts=[];faces2=[]
    for i in range(13500):
        t=chips.uniform(0,tau)
        d=8.*math.sqrt(chips.random())
        u,v=d*cos(t),d*sin(t)
        w=.004+.026*chips.random()**3
        high=chips.uniform(.21,.69)*w
        Z=height(u,v)
        start=len(verts)
        a=chips.uniform(0,tau)
        for j in range(5):
            b=a+1.2566*j
            verts.append((u+.5*w*cos(b),v+.42*w*sin(b),Z-high*.32))
        verts.append((u+w*.17*sin(a),v+w*.21*cos(a),Z+high))
        verts.append((u-w*.23*sin(a),v-w*.16*cos(a),Z+high*.72))
        for j1,j2,j3 in ((0,1,5),(1,2,5),(2,6,5),(2,3,6),(3,4,6),(4,0,6),(0,5,6)):
            faces2.append((start+j1,start+j2,start+j3))
    k.mesh('Chips',verts,faces2,basalt,ground)
    return ground



# Matching optical baselines across the cut. Animated materials use F-curves
# on the node trees, no drivers or frame handlers. The scene owns the keying
# of thrust/opacity, the gas interacting with the trench, ice and debris.
DUST_VELOCITY=58.
DUST_AT_CUT=.62
DUST_HANDOFF=(1.7,2.9,-.038)
DUST_FINAL=(-.16,-.02,.117)
F1_DARK_LENGTH=2.75

class _Flow(_PlanetShader):
    def value(self,name,v):
        node=self.node('Value',-14)
        node.label=name
        node.name=self.k._name(name)
        node.outputs[0].default_value=v
        return node.outputs[0]
    def ramp(self,name,samples):
        out=self.value(name,samples[0][1])
        for f,v in samples:
            out.default_value=v
            out.keyframe_insert(data_path='default_value',frame=f)
        action=self.mat.node_tree.animation_data.action
        action.name=self.k._name('Flow')
        for fc in action.fcurves:
            fc.extrapolation='LINEAR'
            for p in fc.keyframe_points:p.interpolation='LINEAR'
        return out
    def field(self,point,scale,detail,step):
        n=self.node('TexNoise',step)
        self.put(n,'Vector',point)
        self.put(n,'Scale',scale)
        self.put(n,'Detail',detail)
        self.put(n,'Roughness',.62)
        return n.outputs[0]
    def xyz(self,a,b,c,step):
        n=self.node('CombineXYZ',step)
        for i,d in enumerate((a,b,c)):self.put(n,i,d)
        return n.outputs[0]

def dust_sheet(prefix='Dust',location=DUST_FINAL,rotation=(0,0,0),*,
               phase_frame=1,cutoff=None,strength=DUST_AT_CUT,velocity=DUST_VELOCITY,
               stone=MARKER):
    """A thin, partially transmitting sheet expanding across local XY.
    Put centre just above the surface below the bell, translate with thrust.
    Zero phase on I frame 844 or J frame 1. Key the material's node
    prefix+'.Density' output between 0 (clear) and 1 (thick). For J pass
    cutoff=353. The last unpowered material runs outward, no settling veil.
    Two ballistic ranges share one mesh. The lower stream parts at the
    fixed stone (world X,Y,width,height). Set stone=None outside the site.
    """
    k=_Kit(prefix)
    sh=_Flow(k,'Stream')
    m=sh.math
    uv=sh.node('TexCoord',-16).outputs['Object']
    xy=sh.v('MULTIPLY',uv,(1,1,0),-15)
    r=sh.v('LENGTH',xy,step=-14)
    ray=sh.v('NORMALIZE',xy,step=-14)
    # The sparse low stream grazes the stone crowns. The faster, higher
    # particles see the Sun farther into the shadow. Both use one clock.
    tag=sh.node('Attribute',-16)
    tag.attribute_name=k._name('Skim')
    low=tag.outputs['Fac']
    speed=m('SUBTRACT',1.,m('MULTIPLY',low,.31,-15),-14)
    phase=sh.ramp('Travel',[(phase_frame,0),(phase_frame+24,velocity)])
    d=m('SUBTRACT',m('DIVIDE',r,speed,-13),phase,-12)
    def lanes(freq,width,offset,lo=.31,hi=.69):
        seed=m('ADD',offset,m('MULTIPLY',low,11.63,-13),-12)
        ray3=sh.v('ADD',sh.v('SCALE',ray,freq,-12),
                  sh.xyz(seed,0,m('MULTIPLY',d,1./width,-11),-10),-9)
        return sh.remap(sh.field(ray3,1.,2.4,-8),lo,hi,0.,1.,-7)
    # Radial sorting. Fine filaments travel inside broader, intermittent
    # pulses. Avoid opaque curtains and uniform lines across the window.
    comb=lanes(442.,6.4,2.2)
    veins=lanes(110.,14.,4.3,.26,.74)
    surge=lanes(9.5,9.5,9.1,.35,.65)
    flicker=lanes(25.,3.6,7.8,.32,.72)
    fine=m('ADD',m('MULTIPLY',comb,.34,-6),m('MULTIPLY',veins,.66,-6),-5)
    bands=m('ADD',m('MULTIPLY',surge,.72,-6),m('MULTIPLY',flicker,.28,-6),-5)
    weight=m('ADD',m('MULTIPLY',fine,.69,-5),m('MULTIPLY',bands,1.04,-5),-4)
    opacity=m('MULTIPLY',weight,m('ADD',.51,m('MULTIPLY',low,.27,-6),-5),-4)
    if stone is not None:
        # The low fraction strikes the fractured block. Feather the impact
        # zone and taper the gap along the local direction of travel. The
        # higher grains continue across it until the engine has stopped.
        geo=sh.node('NewGeometry',-15).outputs['Position']
        from_stone=sh.v('SUBTRACT',geo,(stone[0],stone[1],0.),-14)
        delta=sh.v('MULTIPLY',from_stone,(1.,1.,0.),-13)
        along=sh.v('DOT_PRODUCT',ray,delta,-12)
        downstream=m('MAXIMUM',along,0.,-11)
        axis=sh.v('SCALE',ray,m('MULTIPLY',downstream,.89,-10),-9)
        offset=sh.v('LENGTH',sh.v('SUBTRACT',delta,axis,-8),step=-7)
        width=stone[2]
        shield=sh.remap(offset,.49*width,1.17*width,1.,0.,-6)
        opacity=m('MULTIPLY',opacity,m('SUBTRACT',1.,m('MULTIPLY',low,shield,-5),-4),-3)
    opacity=m('MULTIPLY',opacity,sh.remap(r,.81,2.32,0,1,-7),-4)
    outer=m('SUBTRACT',93.,m('MULTIPLY',low,65.,-9),-8)
    opacity=m('MULTIPLY',opacity,sh.remap(r,4.,outer,1.,0.,-7),-4)
    if cutoff is not None:
        gap=sh.ramp('Clearance',[(cutoff,-.5),(cutoff+24,velocity-.5)])
        gap=m('MULTIPLY',gap,speed,-7)
        edge=m('ADD',m('SUBTRACT',r,gap,-6),m('MULTIPLY',m('SUBTRACT',veins,.50,-6),2.3,-5),-4)
        opacity=m('MULTIPLY',opacity,sh.remap(edge,-1.6,1.6,0,1,-4),-3)
    opacity=m('MULTIPLY',opacity,sh.value('Density',strength),-2,True)
    bs=sh.node('BsdfDiffuse',-2)
    sh.put(bs,'Color',sh.mix(fine,_rgba('67635C'),_rgba('807A72'),-3))
    sh.put(bs,'Roughness',.79)
    tr=sh.node('BsdfTransparent',-2)
    mix=sh.node('MixShader',0)
    sh.put(mix,0,opacity)
    sh.put(mix,1,tr.outputs[0])
    sh.put(mix,2,bs.outputs[0])
    material=sh.end(mix)
    vv=[];ff=[];mask=[]
    count=144
    n=Euler(REST_ROT).to_matrix()@Vector((0,0,1))
    for layer,span,angle,speed_m in ((0,95.,DUST_ELEVATION,velocity),(1,29.,.84,velocity*.69)):
        for j in range(85):
            radius=.81+span*(j/84)**1.64
            h=math.tan(radians(angle))*radius-.5*GRAVITY_MOON*(radius/speed_m)**2
            start=len(vv)
            for i in range(count):
                theta=tau*i/count
                x,y=radius*cos(theta),radius*sin(theta)
                slope=-(n.x*x+n.y*y)/n.z*math.exp(-(radius/7.)**2)
                # The denser fraction leaves the skirt closer to the soil.
                skim=.092*layer*min(1.,max(0.,(radius-1.)/5.))
                vv.append((x,y,slope+h-skim))
                mask.append(float(layer))
                if j:
                    a=start-count+i
                    b=start-count+(i+1)%count
                    ff.append((a,a+count,b+count,b))
    o=k.mesh('Sheet',vv,ff,material,None,smooth=True)
    attr=o.data.attributes.new(tag.attribute_name,'FLOAT','POINT')
    attr.data.foreach_set('value',mask)
    o.location=location
    o.rotation_euler=rotation
    o.visible_shadow=False
    return o

def f1_plume(prefix='Jet',location=(0,0,0),rotation=(0,0,0),*,length=42.,
             spread=.049,speed=36.,seed=1,strength=1.,dark=F1_DARK_LENGTH):
    """One established F-1 jet, origin on the exit, directed down local -Z.
    B: one at each SV_F1_XY, bound length to the distance to the deflector
    before tower clear. C: increase spread and length, add the separated
    flow curling back. These are glowing gases only, supplement their light
    on wet steel with keyed area bounce. Throttle via prefix+'.Thrust'
    in the material. speed is apparent turbulent feature travel in m/s.
    """
    k=_Kit(prefix)
    root=k.empty('Plume',location,rotation)
    sh=_Flow(k,'Kerosene')
    m=sh.math
    pt=sh.node('TexCoord',-17).outputs['Object']
    d=m('SUBTRACT',length*.5,sh.v('DOT_PRODUCT',pt,(0,0,1),-16),-15)
    phase=sh.ramp('Travel',[(1,0.),(25,speed)])
    flow=m('SUBTRACT',d,phase,-14)
    radius=m('ADD',1.72,m('MULTIPLY',spread,d,-14),-13)
    r=sh.v('LENGTH',sh.v('MULTIPLY',pt,(1,1,0),-15),step=-14)
    ratio=m('DIVIDE',r,radius,-12)
    ray=sh.v('SCALE',sh.v('MULTIPLY',pt,(1,1,0),-15),m('DIVIDE',1.,radius,-12),-11)
    p=sh.v('ADD',ray,sh.xyz(seed*7.91,seed*.143,m('MULTIPLY',flow,.061,-13),-12),-10)
    a=sh.field(p,2.05,5.,-9)
    b=sh.field(p,6.7,3.,-9)
    # Regularize the angular coordinate inside the jet to avoid a hard
    # seam on axis. Fine structure is swept downstream with the main flow.
    ray2=sh.v('SCALE',ray,m('DIVIDE',1.,m('MAXIMUM',ratio,.54,-11),-10),-9)
    warp=sh.v('SCALE',sh.v('SUBTRACT',a.node.outputs['Color'],(.5,.5,.5),-10),.17,-9)
    ray2=sh.v('ADD',ray2,warp,-8)
    fibre=sh.field(sh.v('ADD',ray2,sh.xyz(.12,seed,m('MULTIPLY',flow,.029,-11),-10),-9),12.,3.,-8)
    # Long entrained streaks and a shorter shear layer at the rim. Start at
    # the bore diameter. The boundary becomes less coherent as it expands.
    tear=sh.field(sh.v('ADD',ray2,sh.xyz(seed,.13,m('MULTIPLY',flow,.016,-10),-9),-8),26.,3.,-7)
    shear=sh.field(sh.v('MULTIPLY',p,(2.3,2.3,5.),-9),3.8,4.,-8)
    outer=sh.remap(d,.1,6.,.01,1.25,-9)
    fray=m('ADD',m('MULTIPLY',m('SUBTRACT',a,.50,-9),1.2,-8),
                m('MULTIPLY',m('SUBTRACT',shear,.50,-9),.83,-8),-7)
    width=m('ADD',ratio,m('MULTIPLY',fray,outer,-6),-5)
    width=m('ADD',width,m('MULTIPLY',m('SUBTRACT',fibre,.49,-7),.32,-6),-5)
    body=sh.remap(width,.89,1.035,1.,0.,-4)
    streak=sh.remap(fibre,.30,.72,.23,1.20,-7)
    sparks=sh.remap(tear,.41,.74,0.,1.,-6)
    # The fuel-rich flow is optically dense at the hot end of the nozzle.
    # Let thin luminous striations break through the sooty film before the
    # broad region of near-white fire starts. Leave the mouth in silhouette.
    throat=sh.remap(d,.22,dark*1.7,0.,1.,-9)
    front=m('ADD',m('SUBTRACT',throat,.54,-8),m('MULTIPLY',a,.36,-8),-7)
    front=m('ADD',front,m('MULTIPLY',b,.60,-8),-6)
    front=m('ADD',front,m('MULTIPLY',m('SUBTRACT',tear,.49,-8),.68,-7),-6)
    hot=sh.remap(front,.42,.82,0,1,-5)
    waver=m('ADD',m('MULTIPLY',a,.59,-8),m('MULTIPLY',shear,.41,-8),-7)
    core=m('MULTIPLY',sh.remap(width,.40,1.,1.,.007,-5),sh.remap(waver,.26,.65,.08,1.,-6),-4)
    alpha=m('MULTIPLY',body,sh.remap(d,length*.67,length,1.,0.,-5),-4)
    shape=m('MULTIPLY',alpha,sh.value('Thrust',strength),-3)
    shape=m('MULTIPLY',shape,streak,-2)
    heat=m('MULTIPLY',core,hot,-3)
    trail=m('MULTIPLY',sh.remap(waver,.31,.68,.000,.035,-5),sparks,-4)
    heat=m('ADD',heat,m('MULTIPLY',trail,sh.remap(d,.02,dark,.046,1.,-5),-4),-2)
    radiance=m('MULTIPLY',m('MULTIPLY',shape,heat,-2),111.,-1)
    color=sh.mix(sh.remap(heat,.085,.59,0.,1.,-2),(1,.189,.027,1),(1,.81,.45,1),-1)
    vol=sh.node('VolumePrincipled',1)
    sh.put(vol,'Density',m('MULTIPLY',shape,1.60,-1))
    sh.put(vol,'Color',(.063,.046,.034,1))
    sh.put(vol,'Emission Strength',radiance)
    sh.put(vol,'Emission Color',color)
    sh.put(sh.node('OutputMaterial',3),'Volume',vol.outputs[0])
    sh.mat.cycles.volume_step_rate=.27
    sh.mat.cycles.emission_sampling='NONE'
    k.cyl('Gas',(0,0,-length*.5),2.19+1.31*spread*length,length,sh.mat,root,n=32,r2=2.19)
    return root
