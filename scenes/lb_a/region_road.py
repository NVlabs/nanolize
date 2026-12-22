"""Still open • Camera-side paving, water, and what the rain has washed down.
Metres. The only entry point is build(). No external files or render-time code.

Survey extracts the shared.street flag corners and heights before paving()
hand-cuts their edges. Traces produces the packed wear map used by traffic().
wet_slate controls the broad streaks, water_mat the animated puddle normals.
Keep the eight full-depth centres in water_skin() clear for LIFE.
Gutter flow speeds are in m/s. All moving pieces use native F-curves.
Geometry counts refer to pieces before batching into named objects.
"""
from math import sin,cos,tau,pi,sqrt,exp,floor,atan2,hypot
import random
import numpy as np
import bpy
from mathutils import Vector
import shared as S
import base as B
import craft

SEED=19860918
BROOM_SITES=((.542,-.46,.54,-.24),(-.865,-.39,.81,-.11),(2.3,-.61,.62,-.8),
             (2.8,-1.16,.75,.77),(-2.31,-.97,.614,.83),(-.99,-2.47,.68,-.26))
BEADS_STONE,BEADS_LEAVES,BEADS_AFLOAT=95,121,5
FAULTS,HALOS=34,218
ONION_SITES=((1.184,-3.462,-.54),(-.16,-.326,-.13),(1.43,-.324,2.45),(-2.21,-1.49,.21),(2.37,-1.75,.61))
X0,X1,Y0,Y1=B.ROAD_RECT
DX,DY=S.PITCH
Z=B.ROAD_Z
GY,GZ,GX=B.GUTTER_Y,B.GUTTER_Z,B.GRATE_X
WZ=B.WATER_SKIN_Z
SATELLITES=26
LEAVES,CAUGHT,PODS=36,15,16
SMOKES,PAPERS,FRAYED,CAPS,CRUSHED,SHARDS,STRAW=39,17,7,12,9,21,32
GRIT,WEEDS,TRACKS,PRINTS=380,18,6,14
SPLITS,PATCHES,CAVES,RUST,OILS,SILT,ALGAE=14,8,23,11,6,9,4

TWIG_SITES=((1.64,-4.04,.29),(-2.26,-3.06,-.63),(2.55,-.37,.19))
TWINE_SITES=((1.91,-2.608,2.83),(-1.83,-4.09,-.15),(-.72,-.39,.52))
PEEL_SITES=((1.36,-3.09,1.67),(-1.62,-2.66,-.78),(2.42,-.86,2.55))
SPLINTER_SITES=((.957,-3.205,-.31),(-1.1,-.43,.17),(2.67,-1.73,1.32))
WASHES=73
MX,MY,PPM,MAP_LEFT=4096,2176,400,-4.65
FOAM_STREAMS,FOAM_GROUPS=4,19
FLOW_SPEED=.29
GUTTER_LEAVES=((-0.37,1.032),(-2.87,-1.36))

def rng(i):
    return random.Random(SEED+i)

class Surface:
    def __init__(self,mat):
        self.m=mat
        self.tree=mat.node_tree
        self.p=craft.principled(mat)
        self.pos=self.node('NewGeometry',-2100,0).outputs['Position']
    def node(self,name,x,y):
        n=self.tree.nodes.new('ShaderNode'+name)
        n.location=(x,y)
        return n
    def use(self,n,k,v):
        if isinstance(v,bpy.types.NodeSocket): self.tree.links.new(v,n.inputs[k])
        else: n.inputs[k].default_value=v
    def math(self,op,a,b,clip=False):
        return craft._math(self.tree,op,a,b,clip)
    def remap(self,src,lo,hi,a,b,x=-750,y=400):
        n=self.node('MapRange',x,y)
        for i,q in enumerate([src,lo,hi,a,b]):self.use(n,i,q)
        return n.outputs[0]
    def noise(self,scale,x,y,det=3,stretch=None,flow=0,w=0,coord=None):
        xyz=self.pos if coord is None else coord
        if flow:
            n=self.node('VectorMath',x-470,y)
            n.operation='ADD'
            self.use(n,0,xyz)
            self.use(n,1,(0,0,0))
            craft.drift(n.inputs[1],'default_value',0,-flow/24)
            xyz=n.outputs[0]
        if stretch:
            n=self.node('VectorMath',x-235,y)
            n.operation='MULTIPLY'
            self.use(n,0,xyz)
            self.use(n,1,stretch)
            xyz=n.outputs[0]
        n=self.node('TexNoise',x,y)
        if w:
            n.noise_dimensions='4D'
            # Noise scale also multiplies the 4th dimension. Specify the
            # rate in noise cells per second, independent of feature size.
            craft.drift(n.inputs['W'],'default_value',None,w/(24*scale))
        for k,v in [('Vector',xyz),('Scale',scale),('Detail',det),('Roughness',.57)]:self.use(n,k,v)
        return n.outputs['Fac']
    def bump(self,h,d,x,y,normal=None):
        n=self.node('Bump',x,y)
        self.use(n,'Height',h)
        self.use(n,'Distance',d)
        if normal is not None:self.use(n,'Normal',normal)
        return n.outputs[0]

def wet_slate(m):
    """Retain shared granite and its five colours. Break up the rain varnish."""
    g=Surface(m)
    p=g.p
    def src(k):return p.inputs[k].links[0].from_socket
    def mul(a,b):return g.math('MULTIPLY',a,b)
    def add(a,b):return g.math('ADD',a,b)
    def sub(a,b):return g.math('SUBTRACT',a,b)
    def mix(f,a,b):return craft._mix_color(g.tree,f,a,b)
    # Distance from the arris in metres. The middle of the stone is worn
    # by walking, the edges collect dirt, polish and a deeper film.
    attr=g.node('Attribute',-2850,300)
    attr.attribute_name='ROAD_block'
    pos=g.node('SeparateXYZ',-2500,450)
    center=g.node('SeparateXYZ',-2500,300)
    g.use(pos,0,g.pos)
    g.use(center,0,attr.outputs['Vector'])
    ax,ay,b=center.outputs
    dx=sub(.3,g.math('ABSOLUTE',sub(pos.outputs[0],ax),None))
    dy=sub(b,g.math('ABSOLUTE',sub(pos.outputs[1],ay),None))
    dist=g.math('MINIMUM',dx,dy)
    cloud=g.noise(2.6,-1590,960,5,(.69,1.32,1))
    # Cleavage terminates at the arris. Offset its origin for each flag,
    # leaving the continuous water, sediment and traffic masks in world space.
    block=g.node('VectorMath',-2330,-220)
    block.operation='ADD'
    g.use(block,0,g.pos)
    g.use(block,1,attr.outputs['Vector'])
    q=block.outputs[0]
    flakes=g.noise(18,-1660,645,3,(.68,1.71,1),coord=q)
    gravel=g.noise(68,-1590,-900,2,coord=q)
    layers=g.noise(7.2,-1560,-1260,2,(.86,3.13,1),coord=q)
    scar=g.remap(add(layers,mul(gravel,.29)),.463,.548,1,0)
    band=g.remap(add(layers,mul(flakes,.29)),.764,.866,0,1)
    patina=g.remap(add(dist,mul(sub(flakes,.5),.112)),.002,.042,1,0)
    age=mul(patina,g.remap(cloud,.34,.59,.29,.85))
    c=mix(age,src('Base Color'),S.linear('#262418'))
    # Fine inclusions in the granite, with some occluded and some quite pale.
    pits=g.remap(add(gravel,mul(flakes,.41)),.476,.605,1,0)
    glint=g.remap(add(gravel,mul(flakes,.4)),.818,.933,0,1)
    c=mix(mul(scar,.55),c,S.linear('#242D2C'))
    c=mix(mul(band,.31),c,S.linear('#8C8069'))
    c=mix(mul(pits,.81),c,S.linear('#101411'))
    c=mix(mul(glint,.54),c,S.linear('#A8A79B'))
    g.use(p,'Base Color',c)
    film=sub(add(add(cloud,mul(flakes,.58)),mul(scar,.11)),mul(patina,.15))
    g.use(p,'Coat Weight',g.remap(film,.649,.959,1,.16))
    g.use(p,'Coat Roughness',g.remap(add(film,mul(gravel,.29)),.825,1.118,.048,.40))
    # The hood shelters the step from drizzle. Splashback and the last
    # brushing leave streaks within that shadow.
    sheltered=g.remap(add(pos.outputs[1],mul(sub(flakes,.5),.68)),B.LIP_Y+.12,-.17,0,1)
    g.use(p,'Coat Weight',mul(src('Coat Weight'),sub(1,mul(sheltered,.62))))
    g.use(p,'Coat Roughness',add(src('Coat Roughness'),mul(sheltered,.12)))
    # Coarse ridging, tightly scaled tooth on the body. Wet specular lobe
    # rides broader undulations. Less grain where water has filled the pores.
    eroded=g.bump(flakes,.0042,-310,-410,src('Normal'))
    g.use(p,'Normal',g.bump(sub(glint,pits),.00086,-280,-200,eroded))
    undulate=g.noise(13,-1430,-450,3,(.71,1.62,1),flow=.024,w=1.03)
    normal=g.bump(undulate,.0039,-260,-870,src('Coat Normal'))
    normal=g.bump(flakes,g.remap(film,.6,.96,.00038,.00365),-240,-630,normal)
    g.use(p,'Coat Normal',g.bump(gravel,g.remap(film,.61,.94,.00017,.00098),-240,-410,normal))
    g.use(p,'Roughness',g.remap(gravel,.34,.666,.207,.58,-510,740))
    # Fine tyre-polished grooves along the long street broaden highlights
    # across the grain. The rounded shoulders of each plate stay rougher.
    g.use(p,'IOR',1.49)
    g.use(p,'Tangent',(0,1,0))
    g.use(p,'Anisotropic',g.remap(film,.57,1,.86,.53))


# The low shoulder of the lane drains across the staggered bed towards the
# channel. These extra catchments share the same feathered mesh as the others.
LOW_SHOULDERS=(
    (2.42,-4.144,.464,.227),
    (1.406,-4.624,.463,.238),
    (2.762,-3.427,.428,.203),
    (3.442,-2.897,.534,.290),
    (4.426,-2.132,.567,.278),
    (2.319,-2.064,.411,.192),
    (3.689,-1.103,.366,.249),
)

def wake_sources(o,vert):
    """Coordinates for short wave trains where trickles enter these pools.
    No objects atop the water, no new rain impacts. The centres for LIFE stay
    free. Coordinates are in metres, onset and period in seconds."""
    a=np.array(vert)
    r=rng(58)
    delta=np.zeros((len(vert),3),dtype=np.float32)
    delta[:,0]=.198
    delta[:,2]=1.43
    # Keep the sources apart by at least two decay lengths. Alternating
    # sides stop the interference appearing to march up the street.
    for j,(x,y,w,h) in enumerate(LOW_SHOULDERS):
        for k in range(3):
            u=x+(k-1)*(.325+r.uniform(-.006,.018))
            v=y+(-1)**(k+j)*h*r.uniform(.27,.64)
            dx,dy=a[:,0]-u,a[:,1]-v
            d=np.hypot(dx+dy*r.uniform(-.1,.1),dy*r.uniform(.95,1.06))
            mask=d<delta[:,0]
            delta[mask,0]=d[mask]
            delta[mask,1]=r.uniform(0,1.27)+.049*k
            delta[mask,2]=r.uniform(1.02,1.79)
    o.data.attributes.new('ROAD_runnel','FLOAT_VECTOR','POINT').data.foreach_set('vector',delta.ravel())

def runnels(g,normal,drift):
    src=g.node('Attribute',-2140,-1900)
    src.attribute_name='ROAD_runnel'
    coord=g.node('SeparateXYZ',-1870,-1900)
    g.use(coord,0,src.outputs['Vector'])
    d,delay,period=coord.outputs
    t=g.node('Value',-2120,-2140)
    t.outputs[0].default_value=.0
    craft.drift(t.outputs[0],'default_value',None,1/24)
    plus=lambda x,y:g.math('ADD',x,y)
    mul=lambda x,y:g.math('MULTIPLY',x,y)
    # The wavefront reaches 12 cm in about half a second. The faint crests
    # behind it interfere with the broader surface undulation.
    age=g.math('MODULO',plus(t.outputs[0],delay),period)
    path=plus(d,mul(drift,.022))
    e=plus(plus(mul(age,.321),-.045),mul(path,-1))
    fade=g.remap(g.math('ABSOLUTE',e,None),0,.056,1,0)
    fade=mul(fade,g.remap(d,.077,.129,1,0))
    rip=mul(mul(fade,fade),g.math('SINE',mul(e,162),None))
    # Thin, aerated front on the outward slope, broken by crossing chop.
    crest=mul(g.remap(rip,.15,.68,0,1),g.remap(drift,.395,.618,.018,.53))
    return g.bump(rip,.00138,-515,-1600,normal),crest

def water_mat():
    # A very thin skin. Transmit straight through to see the actual joint bed.
    m=S._mat('ROAD_runny sky','#465253',.1)
    g=Surface(m)
    g.tree.nodes.remove(g.p)
    shore=g.node('Attribute',-1640,900)
    shore.attribute_name='ROAD_depth'
    edge=g.noise(56,-1580,450,3)
    # Capillary band. A small travelling ripple teases at the ragged contour.
    tide=g.noise(16,-1600,1350,2,(1,1.72,1),flow=.034,w=.97)
    wet=g.math('ADD',shore.outputs['Fac'],g.math('ADD',g.math('MULTIPLY',edge,.29),g.math('MULTIPLY',tide,.22)))
    fac=g.remap(wet,.492,.942,0,1,-900,820)
    swell=g.noise(6.4,-1490,25,2,(.85,1.48,1),flow=.044,w=1.22)
    frill=g.noise(23,-1430,-480,2,(.81,1.28,1),flow=.053,w=1.93)
    xyz=g.node('SeparateXYZ',-1850,-860)
    g.use(xyz,0,g.pos)
    east=g.remap(xyz.outputs[0],1.05,1.93,0,1)
    n=g.bump(swell,g.remap(east,0,1,.0051,.0039),-940,50)
    n=g.bump(frill,.00135,-720,-120,n)
    lip=g.remap(wet,.71,1.094,0,1,-730,-900)
    n=g.bump(lip,.00102,-580,470,n)
    n,crest=runnels(g,n,frill)
    f=g.node('Fresnel',-485,220)
    g.use(f,'IOR',1.334)
    g.use(f,'Normal',n)
    rough=g.remap(tide,.31,.67,.048,.169,-650,-460)
    rough=g.math('MULTIPLY',rough,g.remap(east,0,1,1,.53))
    spec=g.node('BsdfAnisotropic',-250,-120)
    g.use(spec,'Color',oil_film(g,frill))
    g.use(spec,'Roughness',rough)
    g.use(spec,'Normal',n)
    g.use(spec,'Tangent',(0,1,0))
    g.use(spec,'Anisotropy',.57)
    clear=g.node('BsdfTransparent',-250,215)
    tint=craft._mix_color(g.tree,east,(.61,.67,.7),(.89,.91,.93))
    g.use(clear,'Color',craft._mix_color(g.tree,fac,(1,1,1),tint))
    mix=g.node('MixShader',40,175)
    g.use(mix,0,g.math('MULTIPLY',fac,g.math('MULTIPLY',f.outputs[0],g.remap(east,0,1,1,1.12),True)))
    g.use(mix,1,clear.outputs[0])
    g.use(mix,2,spec.outputs[0])
    # Sky-lit microbubbles scatter on just the forward edge, borrowing the
    # light of the street. No extra transparent shell or light source.
    air=g.node('BsdfDiffuse',-90,-490)
    g.use(air,'Color',(.40,.46,.48,1))
    g.use(air,'Normal',n)
    tip=g.node('MixShader',200,220)
    g.use(tip,0,g.math('MULTIPLY',fac,crest))
    g.use(tip,1,mix.outputs[0])
    g.use(tip,2,air.outputs[0])
    g.use(g.tree.nodes['Material Output'],0,tip.outputs[0])
    return m

def pools():
    r=rng(1)
    out=list(B.POOLS)
    # Secondary lows along the worn paths and near the mouth of the lane
    for i in range(SATELLITES):
        while True:
            x,y=r.uniform(-3.5,4.9),r.uniform(-4.86,-.46)
            a=r.uniform(.12,.44)
            b=r.uniform(.055,.23)
            if abs(y-GY)>b+.16 and all(hypot((x-u)/(a+c),(y-v)/(b+d))>.94 for u,v,c,d in out):
                out.append((x,y,a,b))
                break
    out.extend(LOW_SHOULDERS)
    return out

def water_skin(col):
    # Union the irregular catchments before meshing. The outside band feathers
    # down to zero optical depth. LIFE has a clean horizontal centre at WZ.
    step=.0296
    xs=np.arange(-4.4,5.8,step)
    ys=np.arange(-5.45,-.04,step)
    depth=np.zeros((len(ys),len(xs)),dtype=float)
    r=rng(2)
    for i,(x,y,a,b) in enumerate(pools()):
        j0,j1=np.searchsorted(xs,[x-a*1.7,x+a*1.7])
        k0,k1=np.searchsorted(ys,[y-b*1.7,y+b*1.7])
        u=xs[None,j0:j1]-x
        v=ys[k0:k1,None]-y
        off=r.random()*tau
        w=.12*np.sin(15*u+9*v+off)+.10*np.sin(23*v-8*u-off)+.065*np.cos(55*u+42*v+off)+.055*np.sin(89*v-67*u)
        rad=np.hypot(u/a,v/b)
        value=np.maximum(.69-rad, .99+w-rad)
        ink=value*min(b/.061,4.5)+.21
        if i<len(B.POOLS):
            # Full optical weight across the entire central half, even at
            # its corners. Outside it the shallowest coves fade to stone.
            core=((u/a)**4+(v/b)**4)**.25
            ink=np.maximum(ink,(.851-core)*7.8)
        np.maximum(depth[k0:k1,j0:j1],ink,out=depth[k0:k1,j0:j1])
    depth=np.minimum(depth,np.maximum(0,(abs(ys[:,None]-GY)-.08)/.045))
    np.clip(depth,0,1,out=depth)
    mask=depth>0
    valid=mask[:-1,:-1]|mask[1:,:-1]|mask[:-1,1:]|mask[1:,1:]
    vert=[];fa=[];vals=[];by={}
    def point(x,y):
        if (x,y) not in by:
            by[x,y]=len(vert)
            vert.append((xs[x],ys[y],WZ))
            vals.append(depth[y,x])
        return by[x,y]
    for y,x in zip(*np.where(valid)):
        x,y=int(x),int(y)
        fa.append((point(x,y),point(x+1,y),point(x+1,y+1),point(x,y+1)))
    o=S._mesh('ROAD_Pooled rain',vert,fa,water_mat(),col=col)
    o.data.attributes.new('ROAD_depth','FLOAT','POINT').data.foreach_set('value',np.array(vals,dtype=np.float32))
    oil_mask(o,vert)
    wake_sources(o,vert)
    o.visible_shadow=False

def gutter(root):
    ob=next(c for c in root.children if 'runoff' in c.name)
    ob.location.y=GY
    ob.location.z=GZ-.007
    g=Surface(ob.data.materials[0])
    surge=g.noise(9,-1580,-480,3,(1,5,1),flow=FLOW_SPEED)
    comb=g.noise(20,-1450,770,2,(.65,6.6,1),flow=.34)
    n=g.bump(surge,.0033,-820,-540)
    n=g.bump(comb,.00111,-560,-530,n)
    g.use(g.p,'Normal',n)
    g.use(g.p,'Coat Normal',n)
    g.use(g.p,'Coat Weight',.94)
    g.use(g.p,'Coat Roughness',.063)
    g.use(g.p,'Base Color',craft._mix_color(g.tree,g.remap(g.math('ADD',comb,surge),.955,1.245,0,1),S.linear('#213336'),S.linear('#E7E8D7')))


# ------------------------------------------------------------------------- kit
class Batch:
    """Bake groups of small handmade pieces into one mesh, grouped by purpose."""
    def __init__(self):
        self.v=[];self.f=[];self.mi=[];self.materials={}
    def pts(self,coords):
        start=len(self.v)
        self.v.extend(coords)
        return list(range(start,len(self.v)))
    def face(self,ids,m):
        self.f.append(ids)
        self.mi.append(self.materials.setdefault(m,len(self.materials)))
    def join(self,a,b,m,loop=True):
        for j in range(len(a) if loop else len(a)-1):
            k=(j+1)%len(a)
            self.face((a[j],a[k],b[k],b[j]),m)
    def tube(self,pts,rad,m,n=6,cap=True):
        old=None
        pts=[Vector(p) for p in pts]
        for i,p in enumerate(pts):
            axis=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            cross=Vector((0,0,1)) if abs(axis.z)<.95 else Vector((0,1,0))
            u=axis.cross(cross).normalized()
            v=axis.cross(u)
            w=rad[i] if isinstance(rad,(list,tuple)) else rad
            ring=self.pts([tuple(p+w*(u*cos(tau*j/n)+v*sin(tau*j/n))) for j in range(n)])
            if old:self.join(old,ring,m)
            elif cap:self.face(ring[::-1],m)
            old=ring
        if cap:self.face(old,m)
    def commit(self,col,label,bevel=0,me=None):
        if not self.f:return
        if me is None:
            me=bpy.data.meshes.new('ROAD_'+label)
            ob=S._obj(me.name,me,S.ZERO,S.ZERO,None,col)
        else:
            me.clear_geometry()
            me.materials.clear()
            ob=None
        me.from_pydata(self.v,[],self.f)
        for m in self.materials:me.materials.append(m)
        me.polygons.foreach_set('material_index',np.array(self.mi,dtype=np.int32))
        me.update()
        if bevel and ob:
            mod=ob.modifiers.new('Soft edges','BEVEL')
            mod.width=bevel;mod.segments=2;mod.harden_normals=True
        return ob

def mat(name,color,rough=.34,metal=0,grain=48,depth=.00035,wear=None,coat=.38):
    return S._mat('ROAD_'+name,'#'+color,rough,metal,grain,depth,wear=('#'+wear if wear else None),coat=coat,var=.52)

def palette(name,colors,*args,**kw):
    return [mat(name+str(i),h,*args,**kw) for i,h in enumerate(colors.split())]

def plane(x,y,z,a=0):
    c,s=cos(a),sin(a)
    return lambda u,v,h=0:(x+u*c-v*s,y+u*s+v*c,z+h)

def inside_pool(x,y,spare=.66):
    return any(((x-u)/a)**2+((y-v)/b)**2<spare**2 for u,v,a,b in B.POOLS)

def joint(x,y):
    j=int(-y/DY)
    return (floor(x/DX+.5*(j%2)),j)

class Survey:
    """Index the shared meshes before cutting them, for deterministic contact heights."""
    def __init__(self,flags):
        self.tiles={}
        self.z={}
        self.flags=flags
        m=flags.data
        for k in range(0,len(m.vertices),8):
            corners=[tuple(v.co) for v in m.vertices[k+4:k+8]]
            x,y,z=tuple((Vector(corners[0])+Vector(corners[2]))*.5)
            key=joint(x,y)
            self.tiles[key]=(corners,m.materials[m.polygons[k//8*6+1].material_index])
            self.z[key]=z
    def height(self,x,y):
        if abs(y-GY)<.06:return GZ
        return self.z.get(joint(x,y),Z)
    def location(self,r,small=False):
        # Debris is caught by the gutter lips, ankle of the building and open seams.
        for trial in range(240):
            t=r.random()
            if t<.22:
                x=r.uniform(-3.6,4.4)
                y=r.uniform(-.46,-.19)
            elif t<.46:
                x=r.choice([r.gauss(GX,.38),r.uniform(-3.25,4.65)])
                y=GY+r.choice([-1,1])*r.uniform(.083,.164)
            elif t<.6:
                x,y=r.choice([(-2.78,-2.46),(2.14,-2.91),(-1.62,-3.55),(.96,-3.20),(.52,-4.16),(3.39,-1.91),(-.75,-.45)])
                x+=r.gauss(0,.17);y+=r.gauss(0,.095)
            else:
                y=r.uniform(-4.72,-.45)
                x=r.uniform(-3.3-.2*y,4.9+.52*y)
                if t<.78:
                    y=round(y/DY)*DY+r.choice([-1,1])*r.uniform(.009,.048)
                else:
                    d=.5*(int(-y/DY)%2)
                    x=(round(x/DX+d)-d)*DX+r.choice([-1,1])*r.uniform(.008,.039)
            if x<X0+.1 or x>X1-.1 or y>-.12 or abs(y-GY)<.078:continue
            if inside_pool(x,y,.63 if small else .79):continue
            if not small and B.SEATS_RECT[0]<x<B.SEATS_RECT[1] and B.SEATS_RECT[2]<y<B.SEATS_RECT[3]:continue
            if not small and -.4<x<.85 and -2.8<y<-.2:continue
            return x,y,self.height(x,y)
        raise ValueError('No suitable road site')

def beveled_strip(b,points,m):
    old=None
    for row in points:
        cur=b.pts(row)
        if old:b.join(old,cur,m,False)
        old=cur

def chip(b,p,r,a,ww,h,m,n=5):
    # Faceted flake with a broken rim, buried underside.
    xy=[(a*cos(tau*j/n)*r.uniform(.68,1.1),ww*sin(tau*j/n)*r.uniform(.69,1.2)) for j in range(n)]
    bot=b.pts([p(x,y,-.0013) for x,y in xy])
    top=b.pts([p(x*.82,y*.82,h*r.uniform(.62,1.04)) for x,y in xy])
    b.join(bot,top,m)
    b.face(top,m)

def drain_fittings(root,col):
    rust=mat('Shoe of iron','574233',.38,.62,28,.0011,'282624')
    nick=mat('Knocked edges','9D9071',.27,.79,57,.0005,'583924')
    b=Batch()
    # Rolled lips set down into the channel with occasional stepped joins
    r=rng(3)
    for side in (-1,1):
        for j in range(16):
            xa=X0+j*1.5+.002
            y=GY+side*.059
            dz=r.uniform(-.002,.0005)
            profiles=[]
            steps=12 if -5<xa<6 else 3
            for k in range(13):
                x=xa+k*1.496/12
                z=Z-.003+dz+r.uniform(-.0007,.0007)
                row=[(x,y+side*dy,z+h) for dy,h in [(-.006,-.016),(-.006,-.002),(-.004,0),(.003,-.0001),(.005,-.011)]]
                if k%(12//steps)==0:profiles.append(row if side==-1 else row[::-1])
            beveled_strip(b,profiles,rust)
    b.commit(col,'Oxidised gutter edge')
    for side in (-1,1):
        S._box('ROAD_grate collar',root,rust,(GX,GY+.055*side,-.007),(.512,.018,.017),.002)
        S._box('ROAD_grate ends',root,rust,(GX+.248*side,GY,-.007),(.016,.105,.016),.0018)
    b=Batch()
    for j in range(5):
        for side in (-1,1):
            x=GX+.116*(j-2)+r.uniform(-.002,.002);y=GY+.056*side
            b.tube([(x,y,.0009),(x,y,.0027),(x,y,.004)],[.0067,.0065,.0052],nick if j%2 else rust,7)
    b.commit(col,'Grate hex keys')
    for o in root.children:
        if '_bar' in o.name:
            o.rotation_euler.z=r.uniform(-.031,.029)
            o.location.z+=r.uniform(-.001,.0009)
            o.location.x+=r.uniform(-.0018,.0018)
            o.data.materials[0]=rust

def leaf(b,p,r,m,stem,L=None,W=None,afloat=False):
    L=L or r.uniform(.07,.153)
    W=W or L*r.uniform(.12,.247)
    curl=r.uniform(-.006,.007) if not afloat else r.uniform(.008,.012)
    lift=r.uniform(.002,.017) if not afloat else r.uniform(.021,.029)
    bend=r.uniform(-.22,.22)
    veins=[]
    old=None
    # Folded, serrated blade with a rain-polished rib.
    for i in range(13):
        t=i/12
        u=(t-.44)*L
        v=L*bend*t*(1-t)
        h=.0006+lift*t**4+abs(curl)*.65*(1-t)**4+.0006*sin(t*pi)
        veins.append(p(u,v,h+.00034))
        width=(.013+sin(pi*t)**.83)*(1.18-.36*t)*W
        row=[]
        for side in [-1,-.56,0,.55,1]:
            s=side*r.uniform(.90,1.07)
            if (i==4 or i==7) and side==-1 and r.random()<.46:s*=.67
            z=h+(abs(s*curl)+.004*s*(t-.5))*sin(pi*t)+r.uniform(-.0006,.0006)*abs(s)
            row.append(p(u-L*.064*(1-t)*abs(s),v+width*s,z))
        cur=b.pts(row)
        if old:b.join(cur,old,m,False)
        old=cur
    petiole=[p(-.60*L,-.006,.0006),p(-.51*L,-.002,.0018)]+veins[::3]
    b.tube(petiole,[.0011,.00135,.00105,.0009,.00072,.0005,.00027],stem,5)
    for i in (3,6,8):
        t=i/12
        for side in [-1,1]:
            u=(t-.44)*L+.12*L
            v=L*bend*(t+.12)*(1-t-.12)
            h=.001+lift*(t+.12)**4+.63*abs(curl)
            b.tube([veins[i],p(u,v+side*.72*W*sin((t+.12)*pi),h)],[.00054,.00018],stem,3,False)

def foliage(col,ground):
    r=rng(4)
    leaves=palette('Windfall','77642B 5F6524 93622A 63502B 9F7534 4F5528 818832 AE8937 70462B',.31,0,67,.00021,'482D1D',.55)
    rib=palette('Midrib','A48C48 79512D 918044',.49)
    b=Batch()
    # Heavier bits have found their way to the mouth of the drain
    for i in range(CAUGHT):
        x=r.choice([r.gauss(GX-.27,.084),r.gauss(GX+.18,.07),r.uniform(-3.0,4.3)])
        y=GY+r.choice([-1,1])*r.uniform(.033,.069)
        a=r.uniform(-.58,.64)+r.choice([0,pi])
        h=.001 if abs(x-GX)<.24 else -.004
        leaf(b,plane(x,y,h,a),r,r.choice(leaves[:6]),r.choice(rib))
    front=[(-1.14,-3.30,2.82),(.78,-4.08,-.28),(1.52,-2.84,.82),(-1.95,-3.72,1.34),
           (.93,-3.16,3.65),(-.94,-4.29,-.36),(2.87,-2.45,2.38),(-.47,-.32,2.83),(1.96,-.43,.76)]
    for i in range(LEAVES-CAUGHT-len(GUTTER_LEAVES)):
        if i<len(front):
            x,y,a=front[i];z=ground.height(x,y)
        else:
            x,y,z=ground.location(r)
            a=r.random()*tau
        leaf(b,plane(x,y,z-.0004,a),r,r.choice(leaves),r.choice(rib))
    o=b.commit(col,'Wet banyan and lychee leaves')
    o.modifiers.new('Blade edge','SOLIDIFY').thickness=.00036
    bright=palette('Swirl','C29736 9FB14B',.29,0,62,.00024,'965126',.84)
    for i,(start,end) in enumerate(GUTTER_LEAVES):
        b=Batch()
        leaf(b,plane(0,0,0),r,bright[i],rib[0],.15+i*.012,.023,afloat=True)
        ob=b.commit(col,'Drifting leaf')
        ob.modifiers.new('Folded edge','SOLIDIFY').thickness=.00034
        for frame in range(-9,139,4):
            t=(frame-1)/119
            u=(1-(1-min(1,t/.83))**1.25) if i==0 else t
            ob.location=(start+(end-start)*u+.009*sin(t*17),GY+.010*sin(12*t+i*5),GZ+.00066*sin(37*t+i))
            ob.rotation_euler=(.14*sin(t*17),.043*sin(t*31),pi*i+.23*sin(11*t+i*4)+.30*max(0,u-.72)*3)
            ob.keyframe_insert('location',frame=frame)
            ob.keyframe_insert('rotation_euler',frame=frame)

def seedpods(col,ground):
    r=rng(5)
    m=palette('Split shell','774022 9B6734 47371E BB965C',.42)
    b=Batch()
    for i in range(PODS):
        x,y,z=ground.location(r)
        p=plane(x,y,z,r.random()*tau)
        l=r.uniform(.019,.042)
        for side in [-1,1]:
            rows=[]
            for j in range(6):
                t=j/5
                h=.006*sin(pi*t)
                rows.append([p(l*t,side*.001,.0004+h),p(l*t,side*h,.0007),p(l*t,side*(h+.001),h*.54)])
            beveled_strip(b,rows,r.choice(m[:3]))
        b.tube([p(-.006,-.001,0),p(.005,0,.002),p(.86*l,0,.005)],[.0009,.0013,.0004],m[3],4)
    b.commit(col,'Split pods')

def weeds(col,ground):
    r=rng(6)
    m=palette('Plantain','576725 344524 7B8B39 70732D 3C4C18 63702B',.33)
    b=Batch()
    for i in range(WEEDS):
        x,y=r.choice([(-2.08,-.32),(1.8,-.32),(2.02,-.64),(4.49,-.64),(4.72,-.32),(-2.9,-.64),(-.96,-.32),(-3.51,-.96),(3.31,-1.92),(-2.39,-2.56)])
        x+=r.uniform(-.16,.16)
        for j in range(r.randint(4,11)):
            p=plane(x+r.uniform(-.014,.014),y+r.uniform(-.003,.003),Z-.004,r.random()*tau)
            L=r.uniform(.025,.096)
            H=r.uniform(.026,.064)
            W=r.uniform(.002,.008)
            rows=[]
            for k in range(6):
                t=k/5;w=W*(sin(pi*t)**.72+.03)
                rows.append([p(L*t**1.6,v*w,H*sin(t*2.11)+.002*t*abs(v)) for v in (1,0,-1)])
            beveled_strip(b,rows,r.choice(m))
    b.commit(col,'Weeds in the cracks')

# --------------------------------------------------------------- things shed
def caps(col,ground):
    r=rng(7)
    b=Batch()
    paint=palette('Crown paint','913628 3D6361 B68E4A 405573 83754A',.29,.47,75,.00009,'58463B')
    bare=mat('Dull tin','ADA89A',.27,.82,61,.00017,'775441')
    liner=mat('Soaked cork','927552',.61,grain=87)
    # A crown crimper has 21 teeth. Flattened skirts splay asymmetrically.
    front=[(-1.44,-3.579),(.867,-3.271),(-.82,-4.154),(1.86,-2.46),(2.13,-1.494)]
    for i in range(CAPS):
        if i<len(front):
            x,y=front[i];z=ground.height(x,y)
        else:x,y,z=ground.location(r)
        p=plane(x,y,z,r.random()*tau)
        tint=r.choice(paint)
        crush=i<CRUSHED
        up=i%3==1
        tilt=r.uniform(-.15,.18) if crush else 0
        old=None
        for k,(rad,h,lobe,m) in enumerate([(.010,.006,0,liner if up else tint),(.0112,.0064,0,bare),
                (.0125,.00655,.0001,tint),(.0132,.00595,.00032,tint),(.0141,.00245,.00099,tint),
                (.0154,.0002,.00114,bare)]):
            pts=[]
            for j in range(42):
                a=tau*j/42
                u=rad+(-1)**j*lobe
                H=h
                if crush:
                    stress=max(0,cos(2*a+.5))
                    u+=.0035*stress*(1-h/.006)+.0006*sin(5*a)
                    H=h*(.64-.4*stress)+.0018*(1+cos(3*a+.34))
                pts.append(p(u*cos(a),u*sin(a),(.0063-H if up else H)+tilt*u*cos(a)))
            cur=b.pts(pts)
            if old:b.join(cur,old,m)
            else:b.face(cur,m)
            old=cur
    o=b.commit(col,'Stamped crown caps')
    o.modifiers.new('Stamped skirt','SOLIDIFY').thickness=.00032

def pottery(col,ground):
    r=rng(8)
    clay=palette('Chipped biscuit','AA8063 855339 CAB694',.64)
    glaze=palette('Shattered glaze','BAB9A6 507575 3F5684 695334 9B765B',.19,0,37,.00016,None,.75)
    b=Batch()
    for i in range(SHARDS):
        x,y,z=ground.location(r)
        if i<7:
            x,y=r.gauss(2.53,.081),r.gauss(-2.52,.077)
            z=ground.height(x,y)
        p=plane(x,y,z,r.random()*tau)
        m=glaze[2] if i in (1,4,5) else (glaze[0] if i<7 else r.choice(glaze))
        k=r.randint(3,7)
        l=r.uniform(.006,.028)
        w=l*r.uniform(.38,.9)
        xy=[(l*cos(tau*j/k)*r.uniform(.6,1.2),w*sin(tau*j/k)*r.uniform(.62,1.32)) for j in range(k)]
        bot=b.pts([p(u,v,-.0008) for u,v in xy])
        top=b.pts([p(u,v,.0036+u*u*5+v*.14) for u,v in xy])
        b.join(bot,top,r.choice(clay))
        b.face(top,m)
    b.commit(col,'Old china and tile',.00052)

def smoking(col,ground):
    r=rng(9)
    b=Batch()
    plug=palette('Filter','BB8341 96643D A47748',.55,0,145,.00024)
    ash=mat('Burnt','2D2826',.79,grain=124,wear='7D7772')
    wrap=mat('Damp roll','CABD99',.46,grain=132,wear='846F4D')
    stick=mat('Stick','C8A672',.55,grain=70)
    for i in range(SMOKES):
        x,y,z=ground.location(r)
        if i in (0,4,5,9,12,13):
            x=r.gauss(-1.44,.12);y=r.gauss(-3.58,.051)
            z=ground.height(x,y)
        p=plane(x,y,z,r.random()*tau)
        if i%3:
            h=r.uniform(.0025,.0041)
            l=r.uniform(.011,.024)
            end=l+r.uniform(.002,.013)
            b.tube([p(0,0,h),p(l*.8,0,h),p(l,0,h)],[h*.92,h, h*.82],r.choice(plug),8)
            b.tube([p(l,0,h),p(end,.001,h)],[h*.9,h*.94],wrap,8,False)
            b.tube([p(end,.001,h),p(end+.003,.002,h*.84)],[h,h*.73],ash,7)
            b.tube([p(-.0002,0,h),p(.001,0,h)],h*.76,wrap,7)
        else:
            l=r.uniform(.019,.042)
            b.tube([p(0,0,.0011),p(.7*l,0,.0011)],.00145,stick,4)
            b.tube([p(.7*l,0,.0011),p(l-.002,.001,.002),p(l,.001,.0022)],[.00148,.00225,.0017],ash,6)
    b.commit(col,'Spent matches and filtered ends')

def clippings(col,ground):
    r=rng(10)
    m=palette('Rice straw','C19E63 887140 82653A 9D834E B08143',.49)
    b=Batch()
    for i in range(STRAW):
        x,y,z=ground.location(r)
        p=plane(x,y,z,r.random()*tau)
        l=r.uniform(.024,.123)
        dy=r.uniform(-.008,.008)
        k=r.choice(m)
        b.tube([p(0,0,.0004),p(l*.44,dy,.0024),p(l,dy*.6,.0005)],[.00072,.00146,.00114],k,5)
        if i%3==0:
            b.tube([p(l*.44,dy,.0024),p(l*.82,dy+.006,.009),p(l*1.12,dy+.009,.004)],[.00084,.00116,.00017],k,4)
    b.commit(col,'Split rice straw')

def scraps(col,ground):
    r=rng(11)
    m=palette('Pulp dye','AD986F 9D5650 877D67 C0B69C 667C81 825850',.51,0,34,.00032,'685138')
    b=Batch()
    torn=Batch()
    for i in range(PAPERS):
        x,y,z=ground.location(r)
        if i in (0,1,2):
            x,y=[(-1.85,-3.22),(1.37,-4.02),(-.33,-.282)][i]
            z=ground.height(x,y)
        p=plane(x,y,z,r.random()*tau)
        l=r.uniform(.032,.087)
        w=r.uniform(.009,.026)
        k=r.choice(m)
        old=None
        bend=r.uniform(.002,.017)
        for j in range(11):
            t=j/10
            off=r.uniform(.56,1.06)
            row=[]
            for v in (-1,-.34,.34,1):
                h=.0007+abs(v)*bend*t**5+.006*exp(-abs(t-.3)*23)*(.6-.4*v)+.0007*sin(16*t+v)
                row.append(p(t*l,v*w*(off if v>0 else r.uniform(.82,1)),h))
            cur=b.pts(row)
            if old:b.join(cur,old,k,False)
            if i<FRAYED:
                pt=row[-1]
                a=t*l
                torn.tube([pt,p(a+.002,off*w+r.uniform(.002,.009),h*.76)],[.0008,.00023],k,3,False)
            old=cur
    o=b.commit(col,'Shreds of paper')
    o.modifiers.new('Wet tear edge','SOLIDIFY').thickness=.00052
    torn.commit(col,'Paper fibres')

def grit(col,ground):
    r=rng(12)
    m=palette('Washed grit','5C574C 665747 2A2826 948B7D 564F48 726452 624133 A08367 4D443E BCAE91',.54,0,97,.00042)
    b=Batch()
    for i in range(GRIT):
        x,y,z=ground.location(r,small=True)
        surf=r.choice(m)
        for k in range(r.randint(4,10)):
            xx,yy=x+r.gauss(0,.025),y+r.gauss(0,.012)
            h=ground.height(xx,yy)
            if inside_pool(xx,yy,.56):xx,yy,h=x,y,z
            s=r.uniform(.003,.013)/(1+.37*k)
            chip(b,plane(xx,yy,h,r.random()*tau),r,s,s*r.uniform(.42,.95),s*r.uniform(.21,.71),
                 surf if r.random()<.6 else r.choice(m),r.choice([3,4,4,5]))
    b.commit(col,'Windrows of grit')

# --------------------------------------------------------- cut and joint stone
def broken_edge(b,r,corners,m,exposure,split=False,spall=None):
    """Carve the arris of a shared block in situ. Keep a level bearing plane.
    Use the same fracture line on the parent and the slumped corner."""
    corners=list(map(Vector,corners))
    z=corners[0].z
    if split:
        j=r.randrange(4)
        corners=corners[j:]+corners[:j]
        a=corners[0]
        ax=(corners[1]-a).normalized()
        ay=(corners[-1]-a).normalized()
        u=a+ax*r.uniform(.074,.209)
        v=a+ay*r.uniform(.066,.132)
        line=[v.lerp(u,t)+(ax+ay)*r.uniform(-.010,.010) for t in (.19,.39,.58,.83)]
        cut=[v]+line+[u]
        p=[a]+list(reversed(cut))
        q=[a*.992+u*.008]+[pt-(ax+ay)*.0021 for pt in p[1:]]
        for pt in q:pt.z-=r.uniform(.0015,.0043)
        broken_edge(b,r,q,m,1)
        corners=cut+corners[1:]
    rim=[]
    n=len(corners)
    # Smoothly worn on long sides, quite angular where a chunk came off.
    base_width=r.uniform(.003,.008)
    damage=rng(13198+int(1938*corners[0].x-3457*corners[0].y))
    for j,a in enumerate(corners):
        c=corners[(j+1)%n]
        d=(c-a).normalized()
        back=(corners[j-1]-a).normalized()
        inset=Vector((-d.y,d.x,0))
        length=(c-a).length
        # Let one shoulder flake back by a few millimetres, varying how
        # wide the open joint reads. The base and crown datum stay fixed.
        setback=0
        if exposure==2 and length>.2 and a.y<-1.69 and damage.random()<.32:
            setback=damage.uniform(.003,.007)
        if exposure==0:
            rim.append((a,d+back,.005,0))
            continue
        if length<.045 or (corners[j-1]-a).length<.045:
            rim.append((a,(d+back).normalized(),.0022,r.uniform(-.003,0)))
        else:
            trim=r.uniform(.003,.015)
            if r.random()<.14:trim+=r.uniform(.006,.022)
            if j==spall:trim=damage.uniform(.027,.044)
            trim=min(length*.15,(corners[j-1]-a).length*.14,trim)
            rim.append((a+back*trim,(d+back*.4),base_width*r.uniform(.52,1.4),r.uniform(-.002,.0001)))
            rim.append((a+d*trim*r.uniform(.61,1.49),(back+d*.4),base_width*r.uniform(.67,1.37),r.uniform(-.002,.0001)))
        if length>.135:
            count=max(1,int(length*(15 if exposure==2 else 7)))
            for k in range(1,count+1):
                t=(k+r.uniform(-.28,.28))/(count+1)
                w=base_width*r.uniform(.49,1.32)
                wear=r.uniform(-.00066,.00031)
                if r.random()<.18:
                    # Bite out of the top corner. Lower course stays in place.
                    w+=r.uniform(.002,.014)
                    wear-=r.uniform(.001,.006)
                rim.append((a.lerp(c,t)+inset*(r.uniform(-.0009,.0022)+setback*(.61+.39*sin(pi*t))),inset,w+setback*.43,wear))
    # Small secondary notches in worn lengths. Keep the parent layout and
    # the seed stream of neighbouring blocks independent of these cuts.
    if exposure==2 and -4.97<corners[0].y<-1.68:
        rr=rng(490+int(corners[0].x*8231+corners[0].y*92247))
        cuts=[]
        for i,pt in enumerate(rim):
            cuts.append(pt)
            a,d,w,wear=pt
            edge=rim[(i+1)%len(rim)][0]-a
            if edge.length<.043 or rr.random()>.37:continue
            axis=Vector((-edge.y,edge.x,0)).normalized()
            t=rr.uniform(.23,.77)
            depth=rr.uniform(.0016,.011)
            cuts.append((a+edge*t+axis*depth*.32,axis,
                         w*.72+depth,wear-rr.uniform(.0009,.0041)))
        rim=cuts
    old=None
    stages=[(0,-.065),(0,-.007),(.4,-.0018),(1,0)] if exposure else [(0,-.065),(0,-.007),(1,0)]
    if exposure==2:stages.insert(-1,(.71,-.000208))
    for f,h in stages:
        pts=[]
        for a,d,w,wear in rim:
            p=a+d*w*f
            drop=h if h<-.02 else (h*(.48+.52*w/.005)+wear if h<0 else 0)
            if f==.71:
                # Rolled top catches a soft thread of sky behind a hard lip.
                drop=h*max(.46,w/.004)+min(0,wear)*.32
            pts.append((p.x,p.y,p.z+drop))
        cur=b.pts(pts)
        if old:b.join(old,cur,m)
        else:b.face(cur[::-1],m)
        old=cur
    b.face(old,m)

def paving(ground):
    flags=ground.flags
    flags.modifiers.clear()   # Replace uniform modifier with the cut bevel courses
    r=rng(13)
    b=Batch()
    keys=[ij for ij in ground.tiles if -4<=ij[0]<=4 and 5<ij[1]<15]
    broken=set(r.sample(keys,SPLITS))
    rs=rng(202)
    faces=[ij for ij in ground.tiles if -3<=ij[0]<=5 and 6<=ij[1]<=14 and ij not in broken]
    spalls={k:rs.randrange(4) for k in rs.sample(faces,19)}
    centers=[]
    for ij,(corners,m) in ground.tiles.items():
        x,y,z=corners[0]
        exposure=0
        if y>-5.5 and -5.9-y*.47<x<8.6+y*.73:
            exposure=1
            if -3.45<x<4.3 and y>-5.19:exposure=2
        begin=len(b.v)
        broken_edge(b,r,corners,m,exposure,ij in broken,spalls.get(ij))
        u,v,_=corners[2]
        centers.extend([((u+x)*.5,(v+y)*.5,(v-y)*.5)]*(len(b.v)-begin))
    b.commit(None,'',me=flags.data)
    attr=flags.data.attributes.new('ROAD_block','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.asarray(centers,dtype='f').ravel())

def pointing(col,ground):
    """Mortar sitting several mm below crown, interrupted by open washouts."""
    r=rng(14)
    b=Batch()
    bed=palette('Joint','39352A 4C493F 544E3D 44443B 383A34',.57,0,69,.001,'252421',.37)
    lime=palette('New pointing','8B8371 736A5C 807762',.55,0,49,.00124,'55503E')
    # One side of each joint belongs to the neighbour. Fill the varying gap.
    candidates=[ij for ij in ground.tiles if -4<=ij[0]<=5 and 4<=ij[1]<=13 and ij[1]!=5]
    repairs=r.sample(candidates,PATCHES+CAVES)
    new=set(repairs[:PATCHES])
    gone=set(repairs[PATCHES:])
    for (i,j),(corners,m) in ground.tiles.items():
        a,c,e,f=[Vector(q) for q in corners]
        if not (-5.7<a.x<8.4 and j<17):continue
        # Less mortar tessellation on the buried runs outside the dolly fan.
        side_run=a.x<(-4.72-.48*a.y) or a.x>(7.3+.92*a.y) or j>15
        level=ground.z[i,j]
        for horizontal in [False,True]:
            if horizontal and j in [0,5]:continue
            start,end=(f,e) if horizontal else (a,f)
            x,y=start.x,start.y
            vx,vy=end.x-x,end.y-y
            repaired=(i,j) in new and horizontal
            lost=(i,j) in gone and not horizontal
            mat=r.choice(lime) if repaired else r.choice(bed)
            t0=r.uniform(.09,.43)
            t1=t0+r.uniform(.33,.55)
            rows=[]
            count=10 if horizontal else 6
            for k in range(count+1):
                t=k/count
                u=x+vx*t-(.0035 if not horizontal else 0)
                v=y+vy*t+(.003 if horizontal else 0)
                z=level-.0026+r.uniform(-.0023,.00195)
                w=r.uniform(.0076,.012)
                if repaired:
                    z+=.0036
                    w+=r.uniform(.001,.014)
                if lost and t0<t<t1:z-=.011
                if horizontal:
                    row=[(u,v+w,z-.002),(u,v,z),(u,v-w,z-.002)]
                else:
                    row=[(u-w,v,z-.002),(u,v,z),(u+w,v,z-.002)][::-1]
                if not side_run or k in (0,count//2,count):rows.append(row)
            # Face normals up for the two runs.
            beveled_strip(b,rows if horizontal else rows[::-1],mat)
    b.commit(col,'Mortar, patches and voids')

# ------------------------------------------------------- painted by traffic
# A sparse three-channel image, generated and packed in memory. 2.5 mm/texel.
# R = earth and oxide, G = wheel polish, B = plant matter. Outside the playing
# area the masks fall to zero. All disturbance lies below the coat and water.
class Traces:
    def __init__(self):
        self.px=np.zeros((MY,MX,4),dtype=np.float32)
        self.px[:,:,3]=1
        self.x=MAP_LEFT+(np.arange(MX,dtype=np.float32)+.5)/PPM
        self.y=(np.arange(MY,dtype=np.float32)-MY+.5)/PPM
        self.gen=np.random.default_rng(SEED+15)
    def oval(self,k,x,y,w,h,a,d,falloff=1,grit=.27):
        c,s=cos(a),sin(a)
        rx,ry=abs(w*c)+abs(h*s),abs(w*s)+abs(h*c)
        i0,i1=np.searchsorted(self.x,[x-rx,x+rx])
        j0,j1=np.searchsorted(self.y,[y-ry,y+ry])
        if i0==i1 or j0==j1:return
        u=self.x[None,i0:i1]-x
        v=self.y[j0:j1,None]-y
        r2=((c*u+s*v)/w)**2+((c*v-s*u)/h)**2
        q=self.px[j0:j1,i0:i1,k]
        z=d*np.clip((1-r2)*falloff,0,1)*(1+grit*(self.gen.random(q.shape,dtype=np.float32)-.55)*2)
        np.maximum(q,z,out=q)
    def image(self):
        im=bpy.data.images.new('ROAD_Roadwear',width=MX,height=MY,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        np.clip(self.px,0,1,out=self.px)
        im.pixels.foreach_set(self.px.ravel())
        im.update()
        im.pack()
        return im

def wheels(canvas):
    r=rng(16)
    for i in range(TRACKS):
        # Bicycle and barrow lines bend onto the lane. Offset, interrupt and
        # skip pieces of the herringbone impression as it washes away.
        y0,gradient,k=[(-4.03,.18,.12),(-3.68,.12,.124),(-3.13,-.14,.03),(-2.51,.31,.083),
                       (-4.72,.14,.015),(-2.06,-.052,-.024)][i]
        phase=r.uniform(-3,3)
        w=r.uniform(.017,.034)
        for j in range(316):
            x=-3.5+j*.029
            y=y0+gradient*x+k*x*x+.047*sin(x*2.2+phase)
            if y>-.07 or y<-5.34:continue
            a=atan2(gradient+2*k*x+.103*cos(x*2.2+phase),1)
            density=.39+.16*sin(2.1*x+phase)+.22*sin(6.43*x+phase)
            canvas.oval(1,x,y,.081,w*1.14,a,density,.97)
            if r.random()<.78:
                s=r.choice([-1,1])
                canvas.oval(0,x,y+w*s*1.02,.062,w*.3,a,.45*density,1.48)
            for s in (-1,1):
                if r.random()<.13:continue
                canvas.oval(1,x-s*w*.44*sin(a),y+s*w*.44*cos(a),w*.81,.0068,a+s*.83,density*1.48,3)
            if j%2:
                canvas.oval(1,x,y,.062,.004,a,.9*density,4)
            if r.random()<.16:
                canvas.oval(0,x,y+r.gauss(0,.044),.006,.004,a,.65,2.3)

def footwear(canvas):
    r=rng(17)
    steps=[(.14,-3.37,1.55),(.47,-2.85,1.25),(.29,-2.24,1.68),(.45,-1.84,1.37),
           (1.66,-3.07,.48),(1.32,-3.58,.68),(.68,-3.77,.44),(.21,-4.21,.60),
           (-1.21,-3.29,-1.74),(-1.86,-3.67,-2.16),(-.98,-2.69,-1.76),(-1.28,-2.27,-1.72),
           (2.52,-1.78,1.33),(2.23,-2.12,1.68)]
    for i,(x,y,a) in enumerate(steps[:PRINTS]):
        p=plane(x,y,0,a)
        fade=r.uniform(.31,.84)
        side=(-1)**i
        for half in (-1,1):
            if r.random()<.26 and half==1:continue
            for j in range(9 if half==1 else 6):
                u=.005+j*.013 if half==1 else -.116+j*.013
                w=(.045*sqrt(max(.18,1-((u-.057)/.073)**2)) if half==1 else .032*r.uniform(.88,1.1))
                for s in (-1,1):
                    if r.random()<.29:continue
                    v=s*w*r.uniform(.35,.62)
                    xx,yy,_=p(u,v)
                    canvas.oval(0,xx,yy,w*.66,.005,a+pi/2+.28*s,fade*r.uniform(.36,1.2),3,.71)
                    xx,yy,_=p(u,v*2.03)
                    canvas.oval(0,xx,yy,.011,.004,a,fade*.8,2,.66)
                if j%3==1:
                    xx,yy,_=p(u,side*.024)
                    canvas.oval(0,xx,yy,.054,w*.66,a,fade*.38)
        for j in range(12):
            xx,yy,_=p(r.uniform(-.14,.13),side*r.gauss(.035,.018))
            canvas.oval(0,xx,yy,r.uniform(.002,.009),.0037,a,r.uniform(.35,.78),2)

def iron_stains(canvas):
    r=rng(18)
    for i in range(RUST):
        x=GX-.214+.043*i
        side=r.choice([-1,1])
        y=GY+side*.064
        L=r.uniform(.083,.32)
        for j in range(20):
            t=j/20
            canvas.oval(0,x+.046*t+r.gauss(0,.005),y+side*L*t,.023*r.uniform(.5,1.56),.051,.11,
                        .97*(1-t),1.65,.41)
    for i in range(ALGAE):
        x,y,L=[(-2.25,-.32,.91),(.3,-.163,1.53),(2.04,-.28,.94),(4.59,-.77,1.26)][i]
        for j in range(143):
            xx=x+r.uniform(-.5,.5)*L
            canvas.oval(2,xx,y+r.gauss(0,.055),r.uniform(.011,.154),r.uniform(.007,.065),.08,r.uniform(.22,.9),1.47,.57)
    # The cast iron lip at the edge of each short drain section.
    for x in (-3.,-1.5,0,1.5,3.,4.5):
        for j in range(28):
            t=r.random()
            y=GY+(.073+t*.118)*(-1 if j%3 else 1)
            canvas.oval(0,r.gauss(x+.027*t,.033),y,.034,.077,.36,.76*(1-t),1.74,.69)
    for i in range(350):
        x=r.uniform(-4.23,5.5)
        y=GY+r.choice([-1,1])*r.gauss(.076,.017)
        canvas.oval(r.choice([0,0,2]),x,y,r.uniform(.009,.14),r.uniform(.007,.055),.042,r.uniform(.18,.59),1.66)

def traffic(flags):
    masks=Traces()
    wheels(masks)
    footwear(masks)
    iron_stains(masks)
    faults(masks)
    deposits(masks)
    sweeping(masks)
    img=masks.image()
    for m in flags.data.materials:
        g=Surface(m)
        tex=g.node('TexImage',-2050,1590)
        tex.image=img
        tex.extension='CLIP'
        xyz=g.node('VectorMath',-2520,1550)
        xyz.operation='ADD'
        g.use(xyz,0,g.pos)
        g.use(xyz,1,(-MAP_LEFT,MY/PPM,0))
        mult=g.node('VectorMath',-2300,1550)
        mult.operation='MULTIPLY'
        g.use(mult,0,xyz.outputs[0])
        g.use(mult,1,(PPM/MX,PPM/MY,0))
        g.use(tex,'Vector',mult.outputs[0])
        split=g.node('SeparateXYZ',-1680,1590)
        g.use(split,0,tex.outputs[0])
        mud,rubber,algae=split.outputs
        rubber=g.remap(rubber,.014,.766,0,1)
        mud=g.remap(mud,.012,.665,0,1)
        def src(k):return g.p.inputs[k].links[0].from_socket
        mix=lambda fac,a,b:craft._mix_color(g.tree,fac,a,b)
        color=mix(mud,src('Base Color'),S.linear('#9B6942'))
        color=mix(rubber,color,S.linear('#1D1D1C'))
        color=mix(algae,color,S.linear('#565821'))
        g.use(g.p,'Base Color',color)
        stroke=g.math('ADD',mud,algae,True)
        dry=g.math('ADD',stroke,g.math('MULTIPLY',rubber,.83),True)
        g.use(g.p,'Coat Weight',g.math('MULTIPLY',src('Coat Weight'),g.math('SUBTRACT',1,g.math('MULTIPLY',dry,.83))))
        g.use(g.p,'Coat Roughness',g.math('ADD',src('Coat Roughness'),g.math('MULTIPLY',dry,.235)))
        g.use(g.p,'Normal',g.bump(g.math('SUBTRACT',stroke,rubber),.0013,-390,1530,src('Normal')))
        g.use(g.p,'Coat Normal',g.bump(dry,.00068,-390,1290,src('Coat Normal')))

def faults(canvas):
    """Hairline cleavage and the line of dust beside a short fracture.
    Start each at an arris and stop before the next block."""
    r=rng(27)
    for i in range(FAULTS):
        j=r.randint(2,14)
        if j==5:j=6
        k=r.randint(-5,5)
        x=(k-.5*(j%2))*DX
        y=-j*DY
        xdir,ydir=r.choice([-1,1]),-1
        L=r.uniform(.108,.322)
        w=r.uniform(.0017,.0034)
        ang=r.uniform(.34,1.14)
        d0=r.uniform(.013,.167)
        def fissure(u,v,ang,L,w,depth):
            a=ang
            for l in range(max(1,round(L/.006))):
                if v>.295 or u>.572 or min(u,v)<-.01:break
                t=l*.006/L
                a=ang+.48*(a-ang)+r.uniform(-.59,.59)
                xx,yy=x+xdir*(u+.003*cos(a)),y+ydir*(v+.003*sin(a))
                width=w*(1.15-.7*t)*r.uniform(.72,1.21)
                canvas.oval(1,xx,yy,.0064,width,-xdir*a,.94-.32*t,3.6,.14)
                if l%3==0:canvas.oval(0,xx,yy,.018,width*4.5,-xdir*a,.27,1.2,.66)
                if depth==0 and r.random()<.102:
                    fissure(u,v,ang+r.choice([-1,1])*r.uniform(.32,.97),r.uniform(.018,.086),w*.72,1)
                u+=.006*cos(a)
                v+=.006*sin(a)
        fissure(d0,.002,ang,L,w,0)

def deposits(canvas):
    r=rng(28)
    # Runoff washes dust against the downstream edge of lodged fragments.
    for i in range(HALOS):
        x=r.uniform(-3.58,4.72)
        y=-DY*r.randint(1,15)+r.choice([-1,1])*.017
        if abs(y-GY)<.08:y+=.09
        w=r.uniform(.009,.039)
        channel=r.choice([2,0,0,1,2])
        for k in range(8):
            u=x+r.gauss(.007,.067)
            v=y+r.gauss(0,.011)
            canvas.oval(channel,u,v,r.uniform(.029,.081),w*r.uniform(.16,1),r.uniform(-.23,.23),r.uniform(.14,.55),1.021,.85)
            canvas.oval(0,u,v+r.gauss(0,w),.018,.006,.32,r.uniform(.08,.5),1.15,.86)
    # Tea and rinse water along the footing, dark shadow below the pass.
    for i in range(76):
        x=r.uniform(-1.96,1.96)
        y=r.uniform(-.48,-.21)
        canvas.oval(0,x,y,r.uniform(.027,.194),r.uniform(.019,.112),1.38,r.uniform(.06,.48),1.28,.47)

def sweeping(canvas):
    # Damp brush striations under the hatch and around both ends of the lane.
    # Interrupted strokes finish in the small sludge lines and caught leaves.
    r=rng(33)
    for i,(x,y,w,angle) in enumerate(BROOM_SITES):
        p=plane(x,y,0,angle)
        phase=r.random()*tau
        for j in range(13):
            L=w*r.uniform(.72,1.07)
            delta=r.gauss(0,.035)
            for k in range(17):
                t=k/16
                if r.random()<.22:continue
                u=(t-.5)*L
                v=delta+L*(t-.5)**2*.32+.006*sin(8*t+phase)
                xx,yy,_=p(u,v)
                canvas.oval(i%2,xx,yy,L*.079,r.uniform(.0021,.0068),angle+.58*(t-.5),r.uniform(.09,.57),1.86,.39)
            xx,yy,_=p(.45*L,.067*L+delta)
            canvas.oval(0,xx,yy,.057,.019,angle,r.uniform(.12,.43))

# ---------------------------------------------------------- deposited by water
def silt_banks(col,ground):
    r=rng(19)
    silt=palette('Tide of dirt','66513B 423A2C 514F31 7D6B4D',.58,0,95,.00082,'362B25',.31)
    chips=palette('Pebbles','857970 5D5E59 80806E 645440 A49075 494038',.42,0,88,.0005)
    b=Batch()
    for i,(x,y,L,angle) in enumerate([(-2.32,-1.493,.54,.018),(.83,-1.68,.63,-.016),(1.61,-1.51,.42,.12),
        (2.65,-1.7,.94,-.026),(-1.51,-1.69,.76,-.01),(-1.78,-3.46,.8,-.15),(.32,-3.23,.62,-.06),
        (1.57,-3.95,.93,.084),(2.27,-2.48,.51,.1)][:SILT]):
        p=plane(x,y,0,angle)
        phase=r.random()*tau
        m=r.choice(silt)
        rows=[]
        for j in range(47):
            t=j/46
            u=L*t
            v=.011*sin(9*t+phase)+.004*cos(t*31+phase)
            w=.024*sin(t*pi)*r.uniform(.5,1.23)
            h=r.uniform(.002,.006)*sin(t*pi)
            row=[]
            for f,k in [(1,-.001),(.32,.55*h),(.05,h),(-.34,.65*h),(-1,-.001)]:
                xx,yy,_=p(u,v+w*f)
                row.append((xx,yy,ground.height(xx,yy)+k))
            rows.append(row)
            if r.random()<.62:
                xx,yy,_=p(u,r.gauss(v,.019))
                z=ground.height(xx,yy)
                if not inside_pool(xx,yy,.61):
                    w=r.uniform(.002,.01)
                    chip(b,plane(xx,yy,z,r.random()*tau),r,w,.57*w,.72*w,r.choice(chips))
        beveled_strip(b,rows,m)
    b.commit(col,'Silt and stones')

def oil_mask(o,vert):
    # A few iridescent seams in the sheen. No second surface above LIFE.
    a=np.array(vert)
    d=np.zeros(len(a))
    r=rng(20)
    for x,y,w,h in [(-1.24,-2.98,.245,.107),(.78,-2.46,.19,.067),
        (-1.10,-3.88,.39,.164),(.39,-3.79,.32,.145),(-.73,-4.55,.42,.16),(1.94,-3.29,.29,.17)][:OILS]:
        u,v=a[:,0]-x,a[:,1]-y
        off=r.random()*tau
        t=np.hypot(u/w,(v+.14*u)/h)+.12*np.sin(44*u+18*v+off)+.085*np.cos(87*v+9*u+off)
        d=np.maximum(d,np.clip(1.08-t,0,1))
    o.data.attributes.new('ROAD_scum','FLOAT','POINT').data.foreach_set('value',d.astype(np.float32))

def oil_film(g,n):
    oil=g.node('Attribute',-1520,-934)
    oil.attribute_name='ROAD_scum'
    t=g.math('ADD',oil.outputs['Fac'],g.math('MULTIPLY',n,.34))
    tint=g.node('ValToRGB',-810,-1000)
    ramp=tint.color_ramp
    ramp.elements[0].color=(1,1,1,1)
    ramp.elements[0].position=.27
    for f,hue in [(.37,(.55,.85,.97)),(.45,(.97,.58,.49)),(.54,(1,.88,.55)),
                  (.66,(.54,.64,1)),(.81,(.6,.99,.76)),(.97,(.99,.66,.49))]:
        ramp.elements.new(f).color=(*hue,1)
    g.use(tint,0,t)
    return tint.outputs[0]

def current(col):
    r=rng(21)
    froth=palette('Froth','BBB9A6 D6D5C5 9C9B86 D5CBB8 908D7E',.24,.01,42,.00019,coat=.71)
    # Bubble combs elongate into the racing centre. Several different speeds.
    for k in range(FOAM_STREAMS):
        b=Batch()
        for j in range(FOAM_GROUPS):
            x=r.uniform(-5.95,5.9)
            y=r.uniform(-.033,.042) if k%2 else r.uniform(.012,.042)
            for a in range(r.randint(2,7)):
                L=r.uniform(.005,.061)
                w=r.uniform(.0018,.0061)
                p=plane(x+r.gauss(0,.047),y+r.uniform(-.006,.006),0,r.uniform(-.048,.048))
                m=r.choice(froth)
                beveled_strip(b,[[p(L*u,w*f*sin(pi*(u+.5)),h*sin(pi*(u+.5))) for f,h in [(1,-.0004),(0,w*.87),(-1,-.0003)]]
                                 for u in (-.48,-.29,.02,.36,.48)],m)
        ob=b.commit(col,'Entrained air')
        ob.location=(0,GY,GZ+.00025)
        craft.drift(ob,'location',0,(.20+.051*k)/24)

# ------------------------------------------------------ fallen from the lane
# Placements checked against the travelling wheel, east light and rain centres.

def fallen_twigs(col,ground):
    r=rng(22)
    wood=mat('Banyan stem','62412A',.51,0,94,.00031,'A78359',.33)
    stem=mat('Sprig','988046',.46)
    buds=mat('Bud','A19B53',.35)
    foliage=palette('Banyan','48652D 6C7D2D 7F9132 967932 8B983B',.29,0,67,.00029,'65461F',.85)
    for i,(x,y,a) in enumerate(TWIG_SITES):
        b=Batch()
        z=ground.height(x,y)
        p=plane(x,y,z-.0006,a)
        b.tube([p(-.163,0,.003),p(-.085,-.012,.005),p(0,0,.006),p(.053,.008,.003),p(.108,.005,.001)],
               [.0039,.0032,.0027,.0021,.0011],wood,8)
        for j,(u,v,th) in enumerate([(-.084,-.012,-.72),(-.047,-.006,1.18),(.008,.001,-.43),(.052,.008,.51),(.108,.005,-.11)]):
            d=th+r.uniform(-.23,.19)
            L=r.uniform(.057,.112)
            ux,uy=cos(d),sin(d)
            dist=.017+.6*L
            tx,ty,_=p(u+ux*dist,v+uy*dist)
            tz=ground.height(tx,ty)
            b.tube([p(u,v,.004),p(u+ux*.021,v+uy*.021,.0048),p(u+ux*.037,v+uy*.037,.0026)],
                  [.00162,.0011,.0007],stem,6)
            leaf(b,plane(tx,ty,max(z,tz)+.0006,d+a),r,r.choice(foliage),stem,L,L*.22)
            if j%2==0:
                b.tube([p(u,v,.0043),p(u+.006,v,.009),p(u+.014,v,.011)],[.002,.0036,.00055],buds,6)
        ob=b.commit(col,'Blown twig')
        ob.modifiers.new('Leaf gauge','SOLIDIFY').thickness=.00032
        # Only the high free edges flex. The rain has stuck the rest down.
        ob.shape_key_add(name='Rainbound')
        flex=ob.shape_key_add(name='Stir')
        for pt in flex.data:
            cx,cy,cz=pt.co
            amp=max(0,cz-z-.004)
            pt.co.x+=amp*.26
            pt.co.y+=amp*.084
            pt.co.z+=amp*.37*(.45+sin(cx*41))
        for fr,v in [(-20,0),(7,.21),(14,.14),(26,.89),(31,.43),(35,.76),(46,.12),(72,.24),(84,.82),(89,.61),(97,.97),(105,.26),(124,.12),(142,.39)]:
            flex.value=v
            flex.keyframe_insert('value',frame=fr+5*i)

def strings(col,ground):
    r=rng(23)
    twine=palette('Wrapping string','567078 B69D6E 844635',.54,0,146,.00033)
    twist=palette('Fibre lit','879492 D7B77E AB6D4F',.54,0,143,.00012)
    b=Batch()
    for i,(x,y,a) in enumerate(TWINE_SITES):
        p=plane(x,y,0,a)
        pts=[]
        scale=1-.15*i
        for j in range(78):
            t=j/77
            u=(.29*(t-.5)+.055*cos(2.38*pi*t))*scale
            v=(.027*sin(2*pi*t)+.019*sin(4.1*pi*t+.56))*scale
            xx,yy,_=p(u,v)
            pts.append((xx,yy,ground.height(xx,yy)+.0011+.009*exp(-((t-.64)/.095)**2)+.00064*sin(19*t)))
        b.tube(pts,.00146,twine[i],6)
        for k in range(4):
            start=pts[0 if k%2 else -1]
            q=plane(*start,a+(pi if k%2 else 0)+r.uniform(-.7,.7))
            b.tube([q(0,0),q(.007,.001,.002),q(.014,.003,.0001)],[.00062,.00047,.00022],twist[i],4)
        for j in range(4,75,2):
            q=plane(*pts[j],a)
            b.tube([q(-.001,-.001,.0007),q(0,0,.00134),q(.001,.001,.00078)],.00039,twist[i],3,False)
    b.commit(col,'Frayed string from a parcel')

def rinds(col,ground):
    r=rng(24)
    skin=palette('Tangerine skin','AB5921 925522 BE6A2A',.38,0,173,.00052,'844A16',.68)
    pith=mat('Pith','CFB181',.61,grain=192)
    b=Batch()
    for i,(x,y,a) in enumerate(PEEL_SITES):
        p=plane(x,y,ground.height(x,y)-.00043,a)
        for j in range(3):
            old=None
            L=r.uniform(.028,.063)
            w=r.uniform(.005,.013)
            ox,oy=r.uniform(-.032,.022),r.uniform(-.029,.031)
            tilt=r.uniform(-1,1)
            for k in range(10):
                t=k/9
                width=w*(.53+sin(t*pi)*.56)*r.uniform(.78,1.2)
                h=.003+.014*(t**4)+.004*(1-t)**3
                v=tilt*t*L+.008*sin(4.1*t)
                row=[p(t*L+ox,v+oy+width*d,h+zz+.003*(1-abs(d))) for d,zz in [
                        (1,0),(.82,.0013),(0,.0016),(-.97,.0008),(-1,-.002),(0,-.0022),(.93,-.0018)]]
                cur=b.pts(row)
                if old:
                    for q in range(7):
                        a1=(q+1)%7
                        b.face([old[q],old[a1],cur[a1],cur[q]],skin[i] if (q<3)==(j!=2) else pith)
                else:b.face(cur[::-1],pith)
                old=cur
            b.face(cur,pith)
    b.commit(col,'Twisted rind')

def broken_sticks(col,ground):
    r=rng(25)
    cane=mat('Split bamboo','A78350',.39,0,125,.00019,'62442C')
    red=mat('Old lacquer','852F1C',.21,0,63,.00009,'A07D52',.73)
    white=mat('Exposed fibres','D2B987',.56,grain=73)
    b=Batch()
    for i,(x,y,a) in enumerate(SPLINTER_SITES):
        p=plane(x,y,ground.height(x,y)+.00224,a)
        L=r.uniform(.072,.12)
        b.tube([p(-L,0),p(-.74*L,0),p(-.703*L,0)],[.0033,.0035,.0033],red,7)
        b.tube([p(-.703*L,0),p(-.68*L,0)],.0033,white,7)
        b.tube([p(-.68*L,0),p(0,0)],[.0033,.0027],cane,7)
        for k in range(6):
            b.tube([p(-.006,.002*cos(k),.0016*sin(k)),p(r.uniform(.002,.014),.0026*cos(k),.002*sin(k))],
                   [.0011,.00032],r.choice([white,cane]),4)
        q=plane(*p(.023,.012),a+r.uniform(.67,1.1))
        b.tube([q(0,0),q(.082,0)],[.00236,.00187],cane,7)
    b.commit(col,'Snapped sticks')

# Dark shallow fills ebb between silt and the edges of the flags. These are
# deliberately below the rain skins and never the site of LIFE's impacts.
def wet_joints(col,ground):
    r=rng(26)
    dirt=palette('Packed mud','453D2C 403A2F 665643 746652',.4,0,106,.00063,'403A32',.56)
    mineral=palette('Ochre sand','9F896C 575851 776454 857C63 935F3C 4D483B',.52,0,127,.00044)
    water=mat('Waterlogged joint','39372B',.16,0,64,.00015,'574C34',.72)
    g=Surface(water)
    flowing=g.noise(13,-1560,-560,2,(1,3.1,1),flow=.046,w=1.39)
    g.use(g.p,'Coat Normal',g.bump(flowing,.0013,-770,-560))
    g.use(g.p,'Coat Roughness',g.remap(flowing,.31,.68,.064,.15))
    b=Batch()
    for i in range(WASHES):
        if i<6:
            j=13
            x=[-1.58,-.78,-.29,.077,.846,1.46][i]
        else:
            j=r.choice([1,2,3,6,7,8,9,10,11,12,12,13,14,15])
            y=-j*DY
            x=r.uniform(-3.29-.18*y,4.61+.57*y)
        y=-j*DY
        L=r.uniform(.102,.332)
        w=r.uniform(.004,.011)
        rows=[]
        inset=r.uniform(-.0012,.00077)
        phase=r.random()*tau
        for k in range(19):
            t=k/18
            u=x+L*(t-.5)
            v=y+.0019*sin(14*t+phase)
            hi=ground.height(u,y+.032)
            lo=ground.height(u,y-.032)
            width=w*(.16+.88*sin(pi*t))*r.uniform(.72,1.29)
            z=(hi+lo)*.5+inset+.00047*sin(9*t+phase)-.0025*(2*t-1)**8
            z=min(.00178,z)
            rows.append([(u,v+width,hi-.0013),(u,v+.51*width,z+.00016),
                         (u,v-.54*width,z-.00017),(u,v-width,lo-.00123)])
            if r.random()<.49:
                a=r.uniform(.002,.008)
                pt=plane(u,v+r.uniform(-.008,.008),z-.0007,r.random()*tau)
                chip(b,pt,r,a,a*.69,min(.00215-z,a*r.uniform(.24,.62)),r.choice(mineral),4)
        beveled_strip(b,rows,water if i%4!=0 else r.choice(dirt))
    b.commit(col,'Saturated grit in joints')

# ------------------------------------------------------------ static wet beads
def bead_material():
    # Keep the color of the carrier visible through these sub-centimetre beads.
    m=S._mat('ROAD_Clear bead','#8897A7',.07)
    g=Surface(m)
    g.tree.nodes.remove(g.p)
    f=g.node('Fresnel',-560,60)
    g.use(f,'IOR',1.333)
    pearl=g.node('BsdfAnisotropic',-300,165)
    g.use(pearl,'Roughness',.083)
    g.use(pearl,'Color',(.96,.99,1,1))
    clear=g.node('BsdfTransparent',-300,310)
    g.use(clear,'Color',(.68,.71,.74,1))
    mix=g.node('MixShader',48,320)
    g.use(mix,0,f.outputs[0])
    g.use(mix,1,clear.outputs[0])
    g.use(mix,2,pearl.outputs[0])
    g.use(g.tree.nodes['Material Output'],0,mix.outputs[0])
    return m

def bead(b,m,r,p,rad,tall,normal=(0,0,1)):
    p=Vector(p)
    n=Vector(normal).normalized()
    if n.z<0:n=-n
    u=n.orthogonal().normalized()
    v=n.cross(u)
    a=r.uniform(.76,1.1)
    psi=r.random()*tau
    count=7
    old=None
    for w,h in [(1,-.18),(.91,.44),(.48,.871)]:
        ring=b.pts([tuple(p+rad*(w*(u*cos(tau*i/count+psi)+a*v*sin(tau*i/count+psi))+n*h*tall)) for i in range(count)])
        if old:b.join(old,ring,m)
        old=ring
    b.face(old,m)

def beaded_leaves(col,m):
    r=rng(29)
    # Sample the blade surface itself. Prefer the low flanks of the midrib.
    for ob in list(col.objects):
        if 'Wet banyan' not in ob.name and 'Drifting leaf' not in ob.name:continue
        b=Batch()
        free='Drifting leaf' in ob.name
        blades=[p for p in ob.data.polygons if len(p.vertices)==4 and
                'Windfall' in ob.data.materials[p.material_index].name or
                (free and len(p.vertices)==4 and 'Swirl' in ob.data.materials[p.material_index].name)]
        for f in r.sample(blades,BEADS_AFLOAT if free else BEADS_LEAVES):
            bead(b,m,r,f.center,r.uniform(.00108,.00285),r.uniform(.65,1.06),f.normal)
        beads=b.commit(col,'Wax and rain')
        beads.parent=ob
        beads.data.polygons.foreach_set('use_smooth',[True]*len(beads.data.polygons))
        beads.visible_shadow=False

def beaded_stone(col,ground,m):
    r=rng(30)
    b=Batch()
    for i in range(BEADS_STONE):
        for j in range(200):
            if i%5==0:
                x=r.uniform(-1.75,1.73);y=r.uniform(-.82,-.27)
            else:
                x=r.uniform(-2.57,3.35);y=r.uniform(-4.74,-2.23)
            if inside_pool(x,y,1.13):continue
            u=(x/DX+.5*(int(-y/DY)%2))%1
            v=(-y/DY)%1
            if min(u,1-u)*DX>.051 and min(v,1-v)*DY>.046:break
        rad=r.uniform(.0018,.0041)
        for k in range(3):
            pt=x+r.gauss(0,.008),y+r.gauss(0,.007),ground.height(x,y)
            bead(b,m,r,pt,rad,r.uniform(.31,.68))
            rad*=.73
    ob=b.commit(col,'Drops lodged in stone')
    ob.data.polygons.foreach_set('use_smooth',[True]*len(ob.data.polygons))
    ob.visible_shadow=False

# The lightest windfall and a half onion root washed from the step. The
# water advances very slowly away from the gutter. Do not cross ripple centres.
def float_item(ob,x,y,yaw,travel,phase):
    for fr in range(-12,139,4):
        t=(fr-1)/119
        dx=travel*(t+.045*sin(t*9+phase))
        dy=.021*t+.0031*sin(15*t+phase)
        ob.location=(x+dx,y+dy,WZ-.00028+.00024*sin(t*26+phase))
        ob.rotation_euler=(.049*cos(t*18+phase),.009*sin(t*26+phase),yaw+.43*t+.11*sin(9*t+phase))
        ob.keyframe_insert('location',frame=fr)
        ob.keyframe_insert('rotation_euler',frame=fr)

def drifting_leaf(col,rain):
    r=rng(31)
    b=Batch()
    tint=mat('Elm fleck','AA8036',.27,0,66,.00026,'796727',.73)
    stem=mat('Vein of elm','C4A858',.38)
    leaf(b,plane(0,0,0),r,tint,stem,.119,.023)
    ob=b.commit(col,'Drifting elm')
    ob.modifiers.new('Leaf edge','SOLIDIFY').thickness=.00036
    float_item(ob,-1.347,-3.67,2.93,.084,1.25)
    b=Batch()
    for i in [4,9,13,22,24,31,35,39]:
        face=ob.data.polygons[i]
        bead(b,rain,r,face.center,r.uniform(.0012,.00257),.89,face.normal)
    o=b.commit(col,'Pearly surface')
    o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons))
    o.parent=ob
    o.visible_shadow=False

def onion_trimmings(col,ground):
    r=rng(32)
    green=palette('Onion tip','83913A 567031 697635 99A452',.31,0,146,.00021,coat=.58)
    white=mat('Onion flesh','C7BD8B',.26,0,130,.00016,'8A7932',.66)
    hair=mat('Roots','B09761',.57)
    outer=mat('Skin on onion','A6AC6C',.29)
    b=Batch()
    for i,(x,y,a) in enumerate(ONION_SITES):
        p=plane(x,y,ground.height(x,y),a) if i else plane(0,0,0)
        L=r.uniform(.028,.063)
        b.tube([p(-.005,0,.0027),p(0,0,.0046),p(.018,.001,.0038),p(L,0,.004)],[.0029,.0051,.0044,.0038],white,8)
        b.tube([p(.018,.001,.0038),p(L-.002,0,.0041)],[.0045,.004],outer,8,False)
        b.tube([p(.8*L,0,.004),p(L+.0006,0,.0041)],[.0042,.0039],r.choice(green),8,False)
        for j in range(9):
            v=r.uniform(-.012,.013)
            u=r.uniform(-.03,-.013)
            b.tube([p(-.003,v*.12,.003),p(u*.41,v*.54,.0023),p(u*.63,v,.0018),
                    p(u,v*.7+r.uniform(-.005,.005),r.uniform(.0005,.0035))],[.00067,.00061,.00044,.00022],hair,4,False)
        if not i:
            ob=b.commit(col,'Adrift at pool edge')
            float_item(ob,x,y,a,.063,4.32)
            b=Batch()
        else:
            for j in range(r.randint(2,4)):
                q=plane(*p(r.uniform(-.032,.028),r.uniform(-.041,.035)),a+r.uniform(-1,1))
                L=r.uniform(.021,.087)
                b.tube([q(0,0,.0012),q(L*.5,.002,.0038),q(L,-.006,.0016)],[.0021,.0023,.0019],r.choice(green),7,False)
    b.commit(col,'Swept scallions')

def chit(col,ground):
    """A bit of the red-ruled chit under the counter. Wet enough to lie flat."""
    paper=mat('Old pulp','BAA37B',.55,0,94,.00025,'837055',.28)
    rule=mat('Ruled edge','914939',.53,0,94,.00023,'B09C73')
    b=Batch()
    r=rng(34)
    x,y=.674,-.471
    p=plane(x,y,ground.height(x,y),-.37)
    old=None
    for i in range(25):
        u=i/24
        width=.046*r.uniform(.941,1.02)
        pts=[]
        for f in [0,.09,.134,.19,.206,.77,.795,.95,1]:
            h=.0006+.007*(u*f)**6+.0026*exp(-abs(u-.24)*31)*f+.0011*sin(19*u+f*3)*f
            pts.append(p(.089*(u-.5)+r.uniform(-.002,.002)*(i in [0,24]),width*(f-.5),h))
        cur=b.pts(pts)
        if old:
            for j in range(len(cur)-1):
                m=rule if j in (1,3,5) or i in (3,21) else paper
                b.face((cur[j],cur[j+1],old[j+1],old[j]),m)
        old=cur
    o=b.commit(col,'Corner of a torn chit')
    o.modifiers.new('Swollen pulp','SOLIDIFY').thickness=.00062


# A corner of a paper packet flattened by traffic. A little wax on the printed
# side keeps one crease standing up. Irregular motion is only at the free tip.
def parcel_bits(col,ground):
    r=rng(51)
    pulp=palette('Wicking paper','D0B88D A78E66 AF9F81 C6B294',.53,0,106,.00029,'7E5F48',.22)
    ink=palette('Washed ink','AD4330 355D65 996435',.41,0,72,.00018,'896544',.52)
    for i,(x,y,a,L,W) in enumerate([(1.742,-4.385,-.32,.122,.061),(-1.838,-2.851,2.56,.111,.049),
           (1.614,-4.356,1.68,.033,.029),(3.61,-1.743,.51,.091,.047),
           (-1.723,-2.817,-.88,.046,.023),(-1.12,-4.304,-.58,.078,.035),
           (2.47,-3.181,2.78,.072,.033)]):
        b=Batch()
        z=ground.height(x,y)
        p=plane(x,y,z,a)
        dye=ink[[0,1,0,2,1,2,0][i]]
        base=pulp[i%4]
        old=None
        amp=L*r.uniform(.16,.29)
        for j in range(20):
            t=j/19
            v0=-.5+r.uniform(-.06,.05)+.28*t**3
            v1=.5+.092*sin(13*t)+r.uniform(-.05,.07)
            if j==14:v1-=.22
            row=[]
            for k,s in enumerate((0,.18,.26,.31,.43,.65,.69,.86,1)):
                v=v0+s*(v1-v0)
                u=t-.5+.043*sin(9*v)+(r.uniform(-.087,.049) if j in [0,19] else 0)
                h=.00056+.0011*sin(17*t+6*v)+amp*(.38*exp(-abs(t+.22*v-.43)*28)+
                    .17*(1-t)**5 + t**4*(.09+s*.91))
                row.append(p(L*(u-.083*t**7*s),W*v,h))
            cur=b.pts(row)
            if old:
                for k in range(len(cur)-1):
                    printed=(k in (1,3,5) or j in (5,6)) and r.random()>.086
                    m=dye if printed else base if r.random()<.95 else r.choice(pulp)
                    b.face((cur[k],cur[k+1],old[k+1],old[k]),m)
            if r.random()<.52:
                tip=row[0]
                b.tube([tip,(tip[0]+r.uniform(-.004,.006),tip[1]-.006,tip[2]-.001)],
                       [.00072,.00024],pulp[0],3,False)
            old=cur
        o=b.commit(col,'Torn sleeve')
        o.modifiers.new('Paper edge','SOLIDIFY').thickness=.00057
        if i in (0,1,3):
            o.shape_key_add(name='Pinned')
            key=o.shape_key_add(name='Free end')
            for pt in key.data:
                h=max(0,pt.co.z-z-.005)
                pt.co.x+=.42*h
                pt.co.y+=.18*h
                pt.co.z+=.63*h
            for f,v in [(-18,0),(8,.14),(22,.83),(26,.25),(31,.6),(36,.19),(54,.06),
                    (72,.18),(81,.94),(86,.56),(88,.76),(101,.12),(121,.28),(145,.15)]:
                key.value=v
                key.keyframe_insert('value',frame=f+3*i)

def longans(col,ground):
    # Split ochre skins with the pale pith visible at a broken lip, glossy
    # black stones, the pale patch where the stalk pulled away.
    r=rng(52)
    husks=palette('Longan husk','A2622B 865029 B57838 81532B C18C48',.48,0,232,.00048,'6B4020',.48)
    lining=palette('Longan lining','DEC291 C6A778',.53,0,118,.00012)
    eye=mat('Longan seed','281713',.24,0,73,.00014,'452716',.84)
    wood=mat('Fruit stem','856235',.54,0,96,.00025,'574129',.47)
    b=Batch()
    for j,(x,y,a) in enumerate([(-1.49,-4.076,-.32),(2.51,-3.79,2.89),(-2.27,-2.212,.77)]):
        p=plane(x,y,ground.height(x,y),a)
        b.tube([p(-.109,.015,.002),p(-.061,-.004,.005),p(-.026,-.009,.003),p(.022,-.005,.003)],
               [.002,.0027,.0018,.00091],wood,6)
        for k in range(4):
            u=-.021*k
            b.tube([p(u,-.008+.001*k,.003),p(u+.006,.007,.009),p(u+.023,.014,.005)],
                   [.0016,.0012,.0023],wood,5)
        for k in range(6-j):
            xx,yy,_=p(r.uniform(-.06,.19),r.gauss(-.028,.031))
            q=plane(xx,yy,ground.height(xx,yy),r.random()*tau)
            rad=r.uniform(.010,.015)
            m=r.choice(husks)
            old=None
            tip=[r.uniform(.66,1.18) for _ in range(12)]
            tip[r.randrange(12)]=.42
            tilt=r.uniform(-.54,.54)
            for row,(w,h) in enumerate([(.37,-.12),(.78,.28),(1,.83),(.88,.82),(.69,.37),(.29,.14)]):
                pts=[]
                for t in range(12):
                    u=cos(t*tau/12)*w
                    v=sin(t*tau/12)*w
                    H=h*(tip[t] if row in (2,3) else 1)+tilt*u+.088
                    pts.append(q(rad*u,rad*v,rad*H))
                cur=b.pts(pts)
                if old:b.join(old,cur,m if row<=2 else lining[j%2])
                else:b.face(cur[::-1],m)
                old=cur
            b.face(old,lining[j%2])
        for k in range(4):
            xx,yy,_=p(r.uniform(-.17,.16),r.uniform(-.077,.042))
            q=plane(xx,yy,ground.height(xx,yy),r.random()*tau)
            b.tube([q(-.006,0,.005),q(-.003,0,.005),q(.001,0,.006),q(.0053,0,.006),q(.0064,0,.0064)],
                   [.002,.0051,.006,.004,.0026],eye,8)
            b.tube([q(.0061,0,.006),q(.0067,0,.0064)],[.0024,.0019],lining[0],6)
    b.commit(col,'Longan husks and seeds')

def porcelain_bits(col,ground):
    # A few arcs of glazed rim flaked off onto the edge of the wet lane.
    r=rng(53)
    body=mat('Exposed stoneware','A99377',.56,0,178,.0003,'796049')
    white=mat('Glazed rim','DAD4BC',.23,0,67,.00008,'8D7963',.61)
    ink=mat('Blue on rim','1F4971',.20,0,101,.0001,'8D8FA1',.73)
    b=Batch()
    for x,y,a,L,W in [(2.237,-2.86,.45,.074,.025),(2.165,-2.851,2.33,.046,.014),
                        (2.318,-2.888,-1.2,.028,.016),(.638,-4.22,.36,.052,.019),
                        (.577,-4.237,-.63,.024,.014),(-1.79,-3.801,2.81,.046,.021)]:
        q=plane(x,y,ground.height(x,y),a)
        old=None
        slope=r.uniform(-.36,.31)
        for j in range(10):
            t=j/9
            u=(t-.5)*L
            v=W*(.52-t*.24)+r.uniform(-.003,.002)
            width=W*(.72+.28*sin(pi*t))
            row=[]
            for k,h in [(0,-.001),(0,.004),(.3,.004),(.53,.004),(.64,.004),(.73,.004),(.92,.0038),(1,.002),(.98,-.001),( .81,-.002)]:
                xx=u+(r.uniform(-.003,.003)+k*W*slope if j in (0,9) else 0)
                yy=v-width*(1-k)
                row.append(q(xx,yy,h+xx*xx*5+.19*k*width))
            cur=b.pts(row)
            if old:
                for k in range(len(cur)):
                    l=(k+1)%len(cur)
                    b.face((cur[k],cur[l],old[l],old[k]),body if k in (0,9) else ink if k in (2,4) else white)
            else:b.face(cur,body)
            old=cur
        b.face(old[::-1],body)
        for k in range(8):
            xx,yy,_=q(r.gauss(0,.05),r.gauss(0,.026))
            d=r.uniform(.002,.009)
            chip(b,plane(xx,yy,ground.height(xx,yy),r.random()*tau),r,d,d*.6,d*.54,r.choice([body,white,ink]),4)
    b.commit(col,'Cobalt rim chips')


def wash_grit(col,ground):
    """Stranded tailings. Bleached chips in old mortar, brick dust by the iron,
    almost black scoria in shallow drifts carried along the open seams."""
    r=rng(54)
    pts=[];scale=[];rot=[]
    for i in range(242):
        row=r.choice([5,5,6,7,8,9,10,10,11,12,12,13,13,14,14,15])
        y=-DY*row
        x=r.uniform(-3.64-.34*y,6.43+.96*y)
        left=(round(x/DX+.5*(row%2))-.5*(row%2))*DX
        slope=r.uniform(-.12,.12)
        if row==5:
            y+=r.choice([-1,1])*r.uniform(.072,.095)
            a=.028*r.uniform(-1,1)
        elif i%4==0:
            x=left
            y-=r.uniform(.014,.29)
            a=pi*.5+slope*.5
        else:
            a=slope
            if r.random()<.43:x=left+r.gauss(0,.052)
        L=r.uniform(.037,.18)
        t=r.choice([-1,1])
        p=plane(x,y,0,a)
        for k in range(r.randint(7,29)):
            weight=r.random()
            u=t*(.74-weight)*L
            v=r.gauss(0,.003+.032*(1-weight)**2)+.008*sin(u*16)
            xx,yy,_=p(u,v)
            if inside_pool(xx,yy,.74) or abs(yy-GY)<.069 or yy<-4.96:continue
            if -1.995<xx<1.995 and yy>-2.399:continue
            z=ground.height(xx,yy)
            radius=(.0018+.0076*r.random()**2)*(.66+.5*weight)
            h=radius*r.uniform(.18,.73)
            pts.append((xx,yy,z-.0006))
            scale.append((radius*r.uniform(.89,1.42),radius*r.uniform(.44,.93),h))
            rot.append((r.uniform(-.36,.36),r.uniform(-.27,.27),r.random()*pi))
    # One faceted primitive, scaled and turned independently, never realized.
    m=mat('Gravel mix','686765',.51,0,98,.00063,coat=.42)
    g=Surface(m)
    tone=g.node('ValToRGB',-520,-920)
    ramp=tone.color_ramp
    ramp.elements[0].color=(*S.linear('#292927'),1.)
    ramp.elements[1].color=(*S.linear('#D9C7AA'),1.)
    for f,t in [(.18,'423729'),(.42,'615441'),(.58,'9C613D'),(.66,'605E53'),(.88,'948872'),(.96,'B6AEA0')]:
        ramp.elements.new(f).color=(*S.linear(t),1.)
    ident=g.node('ObjectInfo',-800,-920)
    g.use(tone,0,ident.outputs['Random'])
    g.use(g.p,'Base Color',tone.outputs[0])
    o=S._mesh('ROAD_Grit trapped by flag edges',pts,[],m,col=col)
    group=bpy.data.node_groups.new('ROAD_Mineral drift','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n=group.nodes.new(kind)
        n.location=(x,y)
        return n
    link=group.links.new
    ins=node('GeometryNodeInstanceOnPoints',-30,80)
    link(node('NodeGroupInput',-540,180).outputs[0],ins.inputs['Points'])
    link(ins.outputs[0],node('NodeGroupOutput',230,80).inputs[0])
    rock=node('GeometryNodeMeshIcoSphere',-670,10)
    rock.inputs['Subdivisions'].default_value=1
    apply=node('GeometryNodeSetMaterial',-388,10)
    apply.inputs['Material'].default_value=m
    link(rock.outputs[0],apply.inputs[0])
    link(apply.outputs[0],ins.inputs['Instance'])
    for index,(key,arr) in enumerate([('Rotation',rot),('Scale',scale)]):
        name='ROAD_grain_'+key
        o.data.attributes.new(name,'FLOAT_VECTOR','POINT').data.foreach_set('vector',np.array(arr,dtype=np.float32).ravel())
        attr=node('GeometryNodeInputNamedAttribute',-320,-162-index*180)
        attr.data_type='FLOAT_VECTOR'
        attr.inputs['Name'].default_value=name
        link(attr.outputs[0],ins.inputs[key])
    o.modifiers.new('Small stones','NODES').node_group=group

def old_mends(col,ground):
    # Shallow, hand-trowelled mortar squeezed out around chipped corners.
    # Some repairs have opened again. Grains of brick and shell in the mix.
    r=rng(56)
    bands=palette('Crumbling cement','777265 584C41 71604F 8D8373 6A6351 544C40',.61,0,85,.0016,'352E27',.19)
    bits=palette('Brick aggregate','934E30 A78665 9A7656 4C3C2E B59E7A',.52,0,153,.00064,'514536')
    b=Batch()
    for i,(x,y,axis) in enumerate([(-1.8,-3.52,0),(-.9,-3.84,0),(-.6,-4.16,1),
          (0,-3.2,0),(.6,-3.84,1),(.9,-4.48,0),(1.8,-4.48,1),(2.4,-3.84,1),
          (2.7,-3.2,0),(3,-2.56,0),(3.6,-2.24,1),(3.9,-1.92,0),(-1.2,-3.2,1),
          (-1.5,-2.56,0),(1.2,-2.56,0),(2.1,-1.92,1),(-1.2,-4.48,0),(1.2,-4.8,0)]):
        # Orient a vertical spur towards its own row.
        if axis:
            row=int(round(-y/DY))
            a=-pi/2 if abs((x/DX+.5*(row%2))%1-.5)>.4 else pi/2
        else:
            a=r.choice([0,pi])
        p=plane(x,y,0,a)
        if inside_pool(x,y,.68):continue
        L=r.uniform(.089,.258)
        m=r.choice(bands)
        rows=[]
        for j in range(19):
            t=j/18
            u=L*(t-.18)
            v=r.gauss(0,.0023)
            size=.001+.007*sin(t*pi)+.028*exp(-abs(t-.18)*13)
            lo,hi=size*r.uniform(.52,1.42),size*r.uniform(.61,1.28)
            h=-.00138+.0026*sin(pi*t)**.6+r.uniform(-.00075,.00062)
            row=[]
            for d,k in [(hi,-.0024),(.58*hi,-.00023),(.10*hi,.0005),(-lo*.68,-.00004),(-lo,-.0022)]:
                xx,yy,_=p(u,v+d)
                row.append((xx,yy,min(.002,h+k+r.uniform(-.0007,.0004))))
            rows.append(row)
            if r.random()<.64:
                xx,yy,_=p(u,v+r.uniform(-lo,hi))
                if inside_pool(xx,yy,.7):continue
                z=ground.height(xx,yy)
                w=r.uniform(.002,.009)
                chip(b,plane(xx,yy,max(z,h)-.0009,r.random()*pi),r,w,w*r.uniform(.37,.89),w*.48,r.choice(bits),4)
        beveled_strip(b,rows,m)
    b.commit(col,'Shell lime and brick in hairline repairs')


def water_weeds(col,ground):
    """Moss cushions and small adventitious blades at the edges that stay
    wet between storms. Roots in the pointing, tips just catching the sky."""
    r=rng(61)
    moss=palette('Wet moss','39401B 43471D 525A21 6B7324 4F591C 687128',.52,0,86,.00078,'36301A',.28)
    tip=palette('Sprouting','929341 777F24 819632 A4A33C 616826 626B21',.37,0,68,.00017,'4A5018',.64)
    b=Batch()
    for i,(x,y) in enumerate([(-2.429,-2.24),(-2.15,-3.52),(-1.302,-3.2),(-1.28,-3.2),
          (-.273,-4.16),(.727,-4.16),(2.314,-3.84),(2.291,-3.84),(3.227,-3.2),
          (3.64,-2.56),(2.974,-1.92),(2.842,-2.24),(4.12,-1.92),(4.19,-1.92),
          (4.72,-1.531),(-2.93,-1.536),(-2.85,-1.531),(2.92,-1.533),(3.707,-1.67),
          (2.0,-1.67),(2.041,-1.676),(-2.767,-.32),(3.575,-.321),(4.461,-.963)]):
        if inside_pool(x,y,.76):continue
        k=r.choice(moss)
        for j in range(8):
            u=x+r.gauss(0,.029)
            v=y+r.gauss(0,.008)
            warm=r.choice([k,k,r.choice(moss)])
            w=r.uniform(.005,.016)
            p=plane(u,v,-.0015,r.gauss(0,.27))
            chip(b,p,r,w,w*r.uniform(.45,.87),r.uniform(.003,.009),warm,5)
        for j in range(11 if i%4==2 else 6):
            p=plane(x+r.gauss(0,.011),y+r.gauss(0,.004),-.002,r.random()*tau)
            h=r.uniform(.018,.045) if i%4==2 else r.uniform(.007,.021)
            l=h*r.uniform(.5,1.3)
            w=r.uniform(.0019,.0052)
            mid=r.choice(tip)
            rows=[[p(l*t*t,s*w*(.076+sin(t*pi)**.71),h*sin(2.016*t)-abs(s)*.002) for s in (1,0,-1)] for t in (0,.46,.83,1)]
            beveled_strip(b,rows,mid)
    b.commit(col,'Moss in open joints')

def racing_edge(col):
    """Two more leaves in the eastern reach. One spins free, the other
    lodges briefly against the rusty lip, then noses back into the current."""
    r=rng(62)
    blades=palette('Washed leaves','DAA03B 97A546',.25,0,96,.00021,'995927',.83)
    stem=mat('Adrift midrib','DDC286',.34,0,137,.00012)
    foam=palette('Bubbles against iron','DDD4BB 989784 C7C7BA A9AC9E',.16,.06,66,.0002,coat=.86)
    for j in range(2):
        b=Batch()
        leaf(b,plane(0,0,0),r,blades[j],stem,.149-.034*j,.023-.003*j,True)
        ob=b.commit(col,'Drifting eastern leaf')
        ob.modifiers.new('Edge of blade','SOLIDIFY').thickness=.0004
        for f in range(-12,142,3):
            t=(f-1)/119
            # Velocity integral of a current interrupted by a short snag.
            prog=t if not j else t-.121*(1+np.tanh((t-.55)*8))
            x=(1.931,3.204)[j]+(1.48,1.68)[j]*prog+.007*sin(t*32+j)
            stop=exp(-((t-.55)/.13)**2)*j
            y=.011+.011*sin(15*t+3*j)+.004*stop
            ob.location=(x,GY+y,GZ+.00071*sin(34*t+2*j))
            ob.rotation_euler=(.18*sin(t*19),.041*cos(t*28),pi*j+.213*sin(t*13+j)+.092*cos(t*22))
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
    # Flecks of aerated scum collect upstream of the bars. A few separate
    # into the faster channel beside them. Each has a different drift rate.
    for j in range(4):
        b=Batch()
        for k in range(17):
            x=r.gauss(0,.052 if j else .031)
            y=r.uniform(.008,.042)
            rad=r.uniform(.0028,.0079)
            p=plane(x,y,0,r.uniform(-.37,.37))
            old=None
            m=r.choice(foam)
            for w,h in [(1,-.096),(.92,.47),(.56,.77)]:
                ring=b.pts([p(1.2*rad*w*cos(tau*l/6),w*rad*sin(tau*l/6),h*rad) for l in range(6)])
                if old:b.join(old,ring,m)
                old=ring
            b.face(old,m)
        o=b.commit(col,'Skating froth')
        o.location=((1.096,-1.421,1.916,3.095)[j],GY,GZ+.0004)
        o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons))
        if j:
            craft.drift(o,'location',0,(.264+.034*j)/24)
        else:
            craft.sway(o,'location',0,.014,17,seed=64)
        craft.sway(o,'location',1,.0027,11+j*3,seed=65+j)
        craft.sway(o,'scale',2,.22,9+j,seed=71+j)


def windfalls(col,ground):
    # Flowers beaten down by the rain. The petals curl up and overlap at
    # the tube, then turn back over the water. Several have come loose.
    r=rng(67)
    heart=palette('Petal base','CE9632 B87F36 AD743A',.47,0,111,.00016,'835326',.36)
    petal=palette('Bruised corolla','D6C9A1 B89465 CAA674 BBA986 E0CCA0',.38,0,96,.00014,'A37545',.43)
    brown=mat('Knocked petal','734628',.41,0,103,.00025,'BE925D',.57)
    def lobe(b,p,length,spread,lift,m):
        old=None
        angle=r.uniform(.13,.33)
        for i in range(9):
            t=i/8
            off=length*angle*sin(pi*t)
            w=spread*(.064+sin(pi*t**1.46)**.53)
            row=[]
            for s in (-1,-.57,.03,.62,1):
                u=t*length-.13*w*abs(s)
                v=off+w*s*r.uniform(.91,1.13)
                z=.001+lift*sin(pi*t*.84)+(.004*s+.0047*s*s)*sin(pi*t)+.0024*s*t*t
                row.append(p(u,v,z))
            cur=b.pts(row)
            if old:
                for k in range(4):
                    b.face((cur[k],cur[k+1],old[k+1],old[k]),r.choice(heart) if i<4 else
                           brown if k in (0,3) and r.random()<.16 else m)
            old=cur
    for j,(x,y,a) in enumerate([(3.201,-2.983,.61),(2.926,-1.736,-.46),(-1.7,-3.193,2.67)]):
        b=Batch()
        for k in range([5,4,3][j]):
            ang=k*tau/5+r.uniform(-.15,.15)
            p=plane(.002*cos(ang),.002*sin(ang),0,ang)
            lobe(b,p,r.uniform(.031,.044),r.uniform(.009,.014),r.uniform(.007,.016),r.choice(petal))
        b.tube([(0,0,-.001),(0,.002,.004),(.002,.005,.009)],[.003,.006,.0025],heart[j],7)
        o=b.commit(col,'Fallen frangipani')
        o.modifiers.new('Petal thickness','SOLIDIFY').thickness=.00039
        if j==0:
            float_item(o,x,y,a,.213,2.07)
        else:
            o.location=(x,y,ground.height(x,y)-.0006)
            o.rotation_euler.z=a
    b=Batch()
    for j,(x,y) in enumerate([(2.822,-1.751),(2.999,-1.766),(3.092,-1.69),(3.355,-3.126),
            (3.408,-3.171),(-1.627,-3.203),(-1.47,-3.132),(-1.467,-3.082),(-2.28,-3.942),
            (1.201,-4.438),(1.242,-4.388),(1.069,-4.451)]):
        p=plane(x,y,ground.height(x,y),r.random()*tau)
        lobe(b,p,r.uniform(.023,.042),r.uniform(.008,.013),r.uniform(.002,.007),r.choice(petal))
    o=b.commit(col,'Loose petals')
    o.modifiers.new('Thin edges','SOLIDIFY').thickness=.00044

def burnt_ends(col,ground):
    r=rng(68)
    red=palette('Incense dye','A33C28 942E1C BB5634 774327',.39,0,82,.00029,'B79055')
    char=mat('Ash on cane','4B443A',.63,0,74,.00022,'8A7972',.23)
    core=mat('Rattan pith','BC9A6B',.5,0,146,.0002,'8C6039')
    b=Batch()
    for x,y,a,k in [(3.73,-1.716,.18,5),(-2.07,-3.196,-.37,3),(-1.831,-3.856,-.76,1),
                   (2.378,-3.605,-.55,2)]:
        for j in range(k):
            u,v=r.gauss(x,.039),r.gauss(y,.026)
            p=plane(u,v,ground.height(u,v)+.00123,a+r.gauss(0,.41))
            L=r.uniform(.049,.118)
            b.tube([p(-L*.42,0,.001),p(0,.003,.002),p(L*.48,0)],[.00147,.00177,.0016],r.choice(red),6)
            b.tube([p(L*.48,0),p(L*.58,-.0001,.0007),p(L*.64,0,.0006)],[.0017,.0021,.0012],char,6)
            b.tube([p(-L*.42,0,.001),p(-L*.49,.001,.001)],[.0015,.00071],core,5)
    b.commit(col,'Burnt ends of joss sticks')

def layout(m):
    """Order the long shader graphs for the next pass. No changes to links."""
    tree=m.node_tree
    output=tree.nodes.get('Material Output')
    levels={}
    inputs={n:[] for n in tree.nodes}
    for link in tree.links:
        inputs[link.to_node].append(link.from_node)
    def visit(n,depth):
        if levels.get(n,-1)>=depth:return
        levels[n]=depth
        for k in inputs[n]:visit(k,depth+1)
    visit(output,0)
    for n in list(tree.nodes):
        if n not in levels:tree.nodes.remove(n)
    columns={}
    for n,d in levels.items():
        columns.setdefault(d,[]).append(n)
    for idx,col in columns.items():
        y=135*len(col)
        for n in col:
            n.location=(610-310*idx,y)
            y-={'TEX_NOISE':505,'MAPPING':422,'BSDF_PRINCIPLED':684,'TEX_IMAGE':430,'ATTRIBUTE':280,
                'TEX_COORD':345,'NEW_GEOMETRY':466,'MIX':314,'MAP_RANGE':364}.get(n.type,270)
def build():
    with B.package('ROAD') as col:
        root=S.street((0,0,Z),prefix='ROAD_S_',collection=col)
        flags=next(c for c in root.children if c.name.endswith('flags'))
        for m in flags.data.materials:wet_slate(m)
        ground=Survey(flags)
        paving(ground)
        traffic(flags)
        pointing(col,ground)
        water_skin(col)
        gutter(root)
        drain_fittings(root,col)
        foliage(col,ground)
        seedpods(col,ground)
        weeds(col,ground)
        caps(col,ground)
        pottery(col,ground)
        smoking(col,ground)
        clippings(col,ground)
        scraps(col,ground)
        grit(col,ground)
        silt_banks(col,ground)
        current(col)
        fallen_twigs(col,ground)
        strings(col,ground)
        rinds(col,ground)
        broken_sticks(col,ground)
        wet_joints(col,ground)
        rain=bead_material()
        beaded_leaves(col,rain)
        beaded_stone(col,ground,rain)
        drifting_leaf(col,rain)
        onion_trimmings(col,ground)
        chit(col,ground)
        parcel_bits(col,ground)
        longans(col,ground)
        porcelain_bits(col,ground)
        wash_grit(col,ground)
        old_mends(col,ground)
        water_weeds(col,ground)
        racing_edge(col)
        windfalls(col,ground)
        burnt_ends(col,ground)
        for material in flags.data.materials:layout(material)
        layout(next(o for o in col.objects if o.name.endswith('Pooled rain')).data.materials[0])
        layout(next(o for o in col.objects if o.name.endswith('runoff')).data.materials[0])
