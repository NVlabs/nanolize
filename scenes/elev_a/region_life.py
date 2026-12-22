"""Wind in the working ring. LIFE uses local time for all ambient movement.
Handedness follows base. Small hardware is drawn in mm then stored in metres.
Nothing in this module runs at render time.
"""
from math import sin, cos, exp, pi, tau, atan2, tanh
from random import Random

import bpy
import numpy as np
from mathutils import Vector as V, Matrix, Quaternion, geometry
import base
import shared

PREFIX = "LIFE_"
SEED_TAG, SEED_SPRAY, SEED_FLOCK = 43179, 1241, 937
LOW_COUNT, HIGH_COUNT = 5, 2
FRAYS = 4
NEAR_VEILS, FAR_VEILS = 3, 2
WIND = V((*base.WIND_XY, 0))
FRAMES = range(-2, 221)
FPS = base.FPS

# Permit drawing in mm. Punch is purposely off centre to clear the splice.
PRINT_SCALE=7     # samples per mm
PUNCH = (55,14)
PINHOLES = ((6,13),(74,12),(6,114),(74,113))
CORD_MM=50.
PLY_Z = (.24,.115,-.115,-.24)

# Crossing lane, range stagger, height, wingspan and phase in radians.
LOW_FLIGHT = ((4.23,1.4,1.89,.893,.66), (3.14,-3.7,-2.21,.856,1.9),
              (1.62,5.1,.74,.875,4.1),(-1.15,-.3,1.4,.828,3.6),
              (-3.72,-5.8,-1.36,.867,5.4))
HIGH_FLIGHT = ((-16.2,-4.,-.65,.85,3.14), (-11.9,3.,2.4,.879,2.17))
# Wave impact frame, offset on wall, active width, water ejection speed,
# number of individually transported foam clumps. Shorter jets in the lee.
BREAKERS = (
    (17,-10.,14.2,15.25,3390), (-13,-24.,12.1,13.2,2050),
    (7,0.,24.,16.35,1490), (47,0.,21.,16.95,1190), (11,3.,25.,16.95,690))
# The same oblique crest reaches a second pocket at 245, about
# 17 m farther along the wall and 1.7 seconds after the first impact.
AFTERWASH=(28,-6.8,6.7,9.1,382)
DROP_STEP=2
# Two oblique fingers at 235 and a smaller, earlier one at 245.
VEILS=((0,-2.74,11.4,.914,2),(0,3.45,10.3,.849,10),(1,-1.,11.3,.95,2),
       (2,-1.4,19.,1.0,3),(3,3.,18.,1.04,1))
VEIL_GRID=(92,23)
DRIBBLES=((0,-5.3,1.2,13.1,5),(0,3.55,-.82,12.3,11),(1,1.1,-.78,11.8,6))
TAIL_POINTS=125


# --- Local geometry and material utilities.

def obj(name, data=None, parent=None, xyz=(0,0,0)):
    o = bpy.data.objects.new(PREFIX+name, data)
    bpy.data.collections['LIFE'].objects.link(o)
    if parent is not None:
        o.parent = parent
    o.location = xyz
    if not data:
        o.empty_display_size = .02
    return o

def surface(name, color, rough=.54, metal=0.):
    m = bpy.data.materials.new(PREFIX+name)
    m.diffuse_color = shared.linear(color)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    return m

def mesh(name, verts, faces, mats, parent=None, ids=None, smooth=True):
    me = bpy.data.meshes.new(PREFIX+name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if ids is not None:
        me.polygons.foreach_set('material_index', np.asarray(ids,dtype=np.int32))
    if smooth:
        me.polygons.foreach_set('use_smooth', np.ones(len(faces),dtype=bool))
    me.update()
    return obj(name, me, parent)

def linear(o):
    a = o.animation_data.action
    if not a.name.startswith(PREFIX):
        a.name = PREFIX+a.name
    for c in a.fcurves:
        for k in c.keyframe_points:
            k.interpolation = 'LINEAR'

def basis(x,y):
    x=V(x).normalized()
    z=x.cross(V(y)).normalized()
    return Matrix((x,z.cross(x),z)).transposed().to_quaternion()

def tube(name, path, radius, m, parent, sides=8, taper=0.):
    pts = [V(p) for p in path]
    v,f = [],[]
    u=None
    for j,p in enumerate(pts):
        t=(pts[min(j+1,len(pts)-1)] - pts[max(0,j-1)]).normalized()
        if u is None: u=t.orthogonal()
        b=t.cross(u).normalized()
        u=b.cross(t)
        r=radius*(1-taper*(j/(len(pts)-1))**2)
        for i in range(sides):
            a=tau*i/sides
            v.append((p+r*(cos(a)*u+sin(a)*b))*.001)
            if j:
                k=(j-1)*sides+i
                l=(j-1)*sides+(i+1)%sides
                f.append((k,l,l+sides,k+sides))
    f.extend([tuple(reversed(range(sides))),tuple(range(len(v)-sides,len(v)))])
    return mesh(name,v,f,[m],parent)

# --- Stamp and paper. Generate two packed maps in memory, with no resource files.
# Letterpress face is a little straight-line alphabet rather than an external font.
GLYPHS={
    'P': [[(0,1),(0,0),(.77,0),(1,.13),(1,.42),(.79,.54),(0,.54)]],
    'E': [[(1,1),(0,1),(0,0),(1,0)],[(0,.47),(.76,.47)]],
    'R': [[(0,1),(0,0),(.77,0),(1,.13),(1,.39),(.78,.51),(0,.51)],[(.51,.51),(1,1)]],
    'M': [[(0,1),(0,0),(.49,.56),(1,0),(1,1)]],
    'I': [[(.5,0),(.5,1)]],
    'T': [[(0,0),(1,0)],[(.5,.01),(.5,1)]],
    'A': [[(0,1),(.45,0),(.55,0),(1,1)],[(.17,.66),(.82,.66)]],
    'C': [[(1,.18),(1,.11),(.81,0),(.23,0),(0,.13),(0,.87),(.21,1),(.81,1),(1,.89),(1,.77)]],
    '-': [[(.08,.55),(.92,.55)]],
    '1': [[(.06,.15),(.53,0),(.53,1)],[(.12,1),(.95,1)]],
    '2': [[(0,.16),(.18,0),(.8,0),(1,.12),(1,.35),(0,.9),(0,1),(1,1)]],
    '7': [[(-.05,0),(1.05,0),(.35,1)]],
    ' ': []
}

def print_fields():
    # Coordinates on the printed side, the hole at the bottom for reading from
    # the floor of the gallery. Generate physical colour, roughness and relief.
    n=PRINT_SCALE
    w,h=80*n,120*n
    rng=np.random.default_rng(SEED_TAG+3)
    iy,ix=np.indices((h,w),dtype=np.float32)
    x=(ix+.5)/n
    y=(iy+.5)/n
    clip=lambda x: np.clip(x,0.,1.)
    def noise(u,v=None):
        sx=u*n
        sy=(v or u)*n
        a=ix/sx
        b=iy/sy
        i,j=np.int32(a),np.int32(b)
        g=rng.standard_normal((int(h/sy)+3,int(w/sx)+3),dtype=np.float32)
        p,q=a-i,b-j
        p,q=p*p*(3-2*p),q*q*(3-2*q)
        return ((g[j,i]*(1-p)+g[j,i+1]*p)*(1-q)+(g[j+1,i]*(1-p)+g[j+1,i+1]*p)*q).astype('f')
    grit=rng.standard_normal(ix.shape,dtype=np.float32)
    fibre=noise(.66,.18)
    dust=noise(.29)
    grain=noise(1.5)
    tide=noise(3.64)
    cloud=noise(13)
    # Ink spread, a wandering baseline and a mechanical nick through one letter
    px=x+.038*grain+.054*dust+.015*grit
    py=y+.066*fibre+.062*tide
    def stroke(target,a,b,radius,X=px,Y=py):
        u,v=a
        dx,dy=b[0]-u,b[1]-v
        t=clip(((X-u)*dx+(Y-v)*dy)/(dx*dx+dy*dy+.00001))
        d=((X-u)-t*dx)**2+((Y-v)-t*dy)**2
        target[:]=np.maximum(target,clip(.5+(radius**2-d)*n/(2*radius)))
    def text(target,string,x0,y0,width,height,radius,advance,X=px,Y=py):
        for i,ch in enumerate(string):
            skew=rng.uniform(-.008,.008)
            off=rng.uniform(-.07,.07)
            def point(p):
                return x0+i*advance+width*p[0]+skew*height*p[1], y0+p[1]*height+off
            for path in GLYPHS[ch]:
                for a,b in zip(path,path[1:]):
                    stroke(target,point(a),point(b),radius,X,Y)
    ink=np.zeros_like(x)
    text(ink,'PERMIT',11.55,16.1,3.85,6.3,.72,6.99)
    text(ink,'R-21',10.35,38.1,7,13.2,1.22,11.25)
    for yi,r in ((26.1,.48),(27.8,.19),(62.1,.35),(90.35,.27)):
        stroke(ink,(7.2,yi),(72.7,yi),r)
    # Short alternating boxes next to the two inspection punch stations.
    for start,stop in ((6,22),(48,73)):
        mark=(py>94)&(py<99)&(px>=start)&(px<stop)&((px-.42*py)%5.<2.45)
        ink[mark]=1.
    # Two pencil squares on the short end. Only the last was cancelled.
    for xx in (56.,66.):
        for a,b in (((0,0),(6,0)),((6,0),(6,6)),((6,6),(0,6)),((0,6),(0,0))):
            stroke(ink,(xx+a[0],16+a[1]),(xx+b[0],16+b[1]),.28)
    stroke(ink,(65,23),(74,14),.6)
    # ink skips and a broken bridge in the R
    flecks=.32*grit+.24*fibre+.34*dust+.21*tide+.17*grain
    ink*=clip(1.07+flecks*.36)*clip(1.95+flecks*1.94)
    ink[(px<15)&(np.abs(py-43.45)<.62)]=0
    ink[(px>42)&(px<49)&(np.abs(py-44.65)<.46)]=0
    # Overlapping dispatch date struck a second time by the heel of the stamp.
    X=(px-39)*.984-(py-77)*.177
    Y=(py-77)*.984+(px-39)*.177
    mark=np.zeros_like(x)
    text(mark,'12 MAR',-18,-2.9,3.9,6,.5,6.45,X,Y)
    for a,b in ((25,12.1),(22.9,10.4)):
        mark=np.maximum(mark,clip(1.6-abs(np.sqrt((X/a)**2+(Y/b)**2)-1)*37))
    ghost=np.roll(mark,(5,8),(0,1))
    stamp=clip(mark*.86+ghost*.22)*clip(.61+flecks*.31-.14*cloud)
    # Grease pencil tick across the old seal, with a tail from the lifted point.
    initial=np.zeros_like(x)
    for a,b,r in (((50,78),(55,84),.92),((55,84),(67,68),.98),((65,70),(70,65),.52)):
        stroke(initial,a,b,r)
    initial*=clip(.85+flecks*.44+.15*grain)
    # Tide marks, stain round the fastening, smears below soluble ink.
    d=np.minimum.reduce([x,80-x,y,120-y,(x+120-y-10)*.707,
                         (80-x+120-y-9)*.707])
    for u,v in PINHOLES:
        d=np.minimum(d,np.hypot(x-80+u,y-120+v)-1.65)
    edge=np.maximum(0,d-.65*grain-.32*dust)
    eye=np.hypot(x-80+PUNCH[0],y-120+PUNCH[1])
    dark=np.exp(-edge/2.5)*.29+clip(1.13-eye/12+.06*grain)*.55
    water=np.zeros_like(x)
    for ax,ay,bx,by in ((12,47,4.1,25),(56,83,6.4,22)):
        dist=np.sqrt(((x-ax+(y-ay)*.09)/bx)**2+((y-ay)/by)**2)+.15*tide+.06*grain
        dark+=.21*np.exp(-((dist-1.0)*8)**2)
        water+=clip(1.7-dist*1.6)
    seep=clip(water*.79+.14*cloud+.12*tide+.07*grain)
    drag=np.zeros_like(x)
    for dy in (3,7,14,23,36):
        drag+=np.roll(ink*.125+stamp*.25,(dy,-dy//12),(0,1))
    # The heel spent most of a watch in an oily pocket. A tide line has
    # migrated through the fibres, especially round the old punch.
    wetline=y-87.+.072*(x-34)+4.0*np.sin(.151*x)+1.8*tide+.91*grain+.38*dust
    soak=clip(.5+wetline*.083)
    dark+=.19*soak+.16*np.exp(-abs(wetline)*.78)+.034*tide*soak
    seep=clip(seep+.25*soak+.43*np.exp(-abs(wetline)*.36))
    # Sun and wet abrasion lift the right half of the print more than the
    # half sheltered inside the doubled permit. Preserve the pencil.
    fade=clip((x-24.)/40+.09*tide+.06*grain)
    ink*=1-fade*clip(.41+.16*grain+.08*fibre)
    rubout=clip((grain*.55+.34*fibre+.19*grit+.25*tide-.92)*2.8)
    ink*=1-.76*rubout
    # Bright pulp showing through the first skin at folds and abrasion.
    crease=np.abs((x+y-18)*.707+.26*grain+.13*fibre)
    rub=clip(.90-crease/.86)+clip(.49-edge*.35+.19*dust+.13*grit)
    # A hard crease across the outer third from being doubled in a pocket.
    foldline=abs(x*.31+y-68.4+.33*np.sin(.4*x)+.1*grain)
    ridge=clip(.88-foldline*.48)*clip(.95-x/58+grain*.15)
    rub+=ridge*clip(.45+dust*.62+fibre*.31)
    second=abs(.67*x-.78*y+6.9+.28*tide+.13*fibre)
    scuff=clip((second*-1.15+1.2)*clip(1.2-y*.024))
    rub+=scuff*clip(.64+.42*fibre)
    tears=clip(rub*(.92+.4*grain+.5*dust))
    color=np.ones((*x.shape,3),dtype='f')*np.array(shared.linear('#988E71')[:3],dtype='f')
    color*=np.maximum(.22,1+.054*grain+.085*cloud+.051*tide+.041*grit+.075*fibre-dark-seep*.33)[:,:,None]
    def glaze(rgb,alpha):
        a=clip(alpha)[:,:,None]
        color[:]=color*(1-a)+a*np.array(shared.linear(rgb)[:3],dtype='f')
    glaze('#6D573B', .32*np.exp(-edge/7.)+.34*seep)
    glaze('#554839',.46*np.exp(-abs(wetline)*.49)*clip(.6+.42*grain))
    glaze('#CABFA8',.29*fade*clip(.7+.22*cloud-.4*soak))
    glaze('#473628',drag*water)
    glaze('#5A4634',np.exp(-foldline/1.32)*.53)
    glaze('#635748',np.exp(-second/1.13)*.52*clip(1.3-y*.025))
    # Translucent rivulets in the wax, darker near the wet margin.
    spots=clip((.04-edge*.03)+.05*grain+.37*seep+.67*np.maximum(0.,dust-1.6))
    glaze('#7C623A',spots*.74)
    glaze('#27292B',ink*.84)
    glaze('#7D2821',stamp*.93)
    glaze('#28222A',initial*.84)
    glaze('#ECD199',tears)
    rough=np.maximum(.135,clip(.53+.114*grain+.057*grit-.44*seep+.09*ink+.17*tears))
    relief=clip(.53+.16*fibre+.1*grit+.081*grain-.12*ink-.16*tears-.32*rub+.18*scuff)
    return color,np.stack((rough,relief,seep),axis=-1)

def print_material():
    m=surface('Ochre rag stock','#D19642',.52)
    nt=m.node_tree
    nodes,L=nt.nodes,nt.links
    p=nodes.get("Principled BSDF")
    out=nodes.get('Material Output')
    def map_node(label,values):
        name=PREFIX+label
        h,w,_=values.shape
        img=bpy.data.images.new(name,width=w,height=h,alpha=False,float_buffer=False)
        img.colorspace_settings.name='Non-Color'
        data=np.ones((h,w,4),dtype=np.float32)
        data[:,:,:3]=np.clip(values,0,1)
        img.pixels.foreach_set(data.reshape(-1))
        img.update()
        img.pack()
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=img
        tex.extension='EXTEND'
        return tex.outputs[0]
    colour,wet=print_fields()
    basecol=map_node('Type and dates',colour)
    props=map_node('Stock surface',wet)
    channels=nodes.new('ShaderNodeSeparateColor')
    L.new(props,channels.inputs[0])
    L.new(basecol,p.inputs['Base Color'])
    L.new(channels.outputs[0],p.inputs['Roughness'])
    L.new(channels.outputs[2],p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value=.165
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00021
    bump.inputs['Strength'].default_value=.64
    L.new(channels.outputs[1],bump.inputs['Height'])
    L.new(bump.outputs['Normal'],p.inputs['Normal'])
    # Backlight through damp, compressed fibres. No illumination of its own.
    tr=nodes.new('ShaderNodeBsdfTranslucent')
    L.new(basecol,tr.inputs[0])
    mix=nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.16
    L.new(p.outputs[0],mix.inputs[1])
    L.new(tr.outputs[0],mix.inputs[2])
    L.new(mix.outputs[0],out.inputs[0])
    return m

# --- The permit. +X along the heading, +Y toward the tie, +Z printed face.
# u, v below are millimetres right and down from top left.
def sheet_point(u,v,z=0):
    x,y=u-PUNCH[0],PUNCH[1]-v
    r=min(1,(x*x+y*y)/235)
    h=r*(1.17*sin(u*.074+v*.041)+.63*cos(v*.115-.4)+.00074*x*y+.00044*y*y)
    # Two softened diagonal ridges, registered to the broken ink above.
    # Low buckles in the damp heel stop short of the crimp.
    a=.31*u+v-76.4+.56*sin(u*.31)
    b=.67*(80-u)-.78*(120-v)+6.9+.44*cos(v*.283)
    h+=r*(1.85*exp(-abs(a)/3.5)-.63*exp(-abs(a+5)/4.2))*max(0,u/80.)**.66
    h+=r*1.55*exp(-abs(b)/3.15)*max(0,(v-68)/52)
    h+=r*(.93*sin(.34*u-.09*v)+.67*cos(.19*u+.21*v))*max(0,1-v/33.)
    h+=.46*sin(.36*u+.17*v)*min(1,max(0,(v-84)*.03))
    h+=.92*sin(.23*v+.16*u)*max(0,1-min(u,80-u)/9.)
    # Curled/caught lower corner. A tightened hinge over a 2 mm crease,
    # turning the paper toward the camera, with true ply separation.
    k=.70710678
    fold=k*(u+v-182)
    if fold<=-1: return V((x,y,h+z))*.001
    width=2.6
    radius=width/1.84
    a=min(width,fold+1)/radius
    over=max(0.,fold+1-width)
    delta=fold+1-(radius-z)*sin(a)-over*cos(a)
    return V((x-k*delta,y+k*delta,h+radius-(radius-z)*cos(a)+over*sin(a)))*.001

def card(pivot, paper):
    # Constrained triangles along water-softened edges, holes and the pressed fold.
    rng=Random(SEED_TAG)
    corners=[(.25,10),(1.1,8.4),(7.6,1),(10,.12),(68,.33),(69.7,.61),
             (79.7,10.75),(79.85,45),(78.83,46.7),(79.8,47.3),
             (79.9,85.1),(77.9,86.35),(79.8,86.4),(79.9,115.3),
             (77.25,119.15),(75,119.85),(56,119.9),(54.3,118.28),
             (53.1,119.84),(13.2,119.7),(7.84,118.87),(4.7,119.63),
             (3.89,116.2),(6.75,109.1),(3.7,112.3),(3.47,111.52),
             (2.54,114.03),(.39,114.61),(.24,82.2),(4.34,79.85),(.02,80.99),(.24,10)]
    outline=[]
    for p,q in zip(corners,corners[1:]):
        a,b=V(p),V(q)
        steps=max(1,round((a-b).length/1.34))
        for i in range(steps):
            x,y=a.lerp(b,i/steps)
            outline.append((x+rng.uniform(-.14,.14),y+rng.uniform(-.15,.15)))
    bounds=[outline]
    for j,((x,y),r) in enumerate(zip((PUNCH,*PINHOLES),(4.4,1.72,1.69,1.79,1.76))):
        n=36 if r>3 else 18
        loop=[]
        for i in range(n):
            a=tau*i/n
            radius=r+rng.uniform(-.12,.12)
            if j==3 and i in (3,4): radius*=1.52 if i==3 else 2.38
            loop.append((x+radius*cos(a), y+radius*sin(a)))
        bounds.append(loop)
    pts,edges=[],[]
    for loop in bounds:
        j=len(pts)
        pts.extend(loop)
        edges.extend((j+k,j+(k+1)%len(loop)) for k in range(len(loop)))
    for x in range(2,80,3):
        for y in range(2,120,3):
            pts.append((x+rng.uniform(-.88,.88),y+rng.uniform(-.88,.88)))
    for k in (-2,-1,-.3,.4,1.1,1.8,2.45):
        for x in range(60,81,2):
            pts.append((x,182+k*1.414214-x))
    # Type 1 keeps interior triangles. Odd-even test discards triangulated holes.
    xy,_,tris,*_=geometry.delaunay_2d_cdt([V(p) for p in pts],edges,[],1,.0001)
    def solid(t):
        x,y=sum((xy[i] for i in t),V((0,0)))/3
        for (a,b),loop in zip((PUNCH,*PINHOLES),bounds[1:]):
            if abs(x-a)<5 and abs(y-b)<5:
                hits=0
                for (x1,y1),(x2,y2) in zip(loop,loop[1:]+loop[:1]):
                    if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1:
                        hits+=1
                if hits%2: return False
        return True
    tris=[t for t in tris if solid(t)]
    n=len(xy)
    v=[sheet_point(x,y,z) for z in (PLY_Z[0],PLY_Z[-1]) for x,y in xy]
    uv=[(1-x/80.,1-y/120.) for x,y in xy]*2
    f=[tuple(reversed(t)) for t in tris] + [tuple(i+n for i in t) for t in tris]
    ids=[0]*len(f)
    for j,loop in enumerate(bounds):
        for k,z in enumerate(PLY_Z):
            start=len(v)
            v.extend(sheet_point(x,y,z) for x,y in loop)
            uv.extend((1-x/80.,1-y/120.) for x,y in loop)
            if k:
                for i in range(len(loop)):
                    a=start+i
                    b=start+(i+1)%len(loop)
                    q=(a,b,b-len(loop),a-len(loop))
                    f.append(q if j==0 else tuple(reversed(q)))
                    ids.append(2 if k==2 else 1)
    o=mesh('Permit',v,f,[paper,surface('Cut edges','#E2C387'),surface('Manila pulp','#835531')],pivot,ids)
    uvmap=o.data.uv_layers.new(name=PREFIX+'Stock')
    coords=np.asarray([uv[loop.vertex_index] for loop in o.data.loops],dtype='f')
    uvmap.data.foreach_set('uv',coords.ravel())
    return o

def ferrule(pivot):
    alloy=surface('Rolled nickel','#A0A6A1',.33,.81)
    dull=surface('Bloom on rim','#535646',.62,.51)
    v,f,ids=[],[],[]
    profile=[(4.36,-.7),(6.1,-.55),(6.5,-.85),(5.9,-1.07),(4.39,-1.1),
             (3.81,-.74),(3.77,.68),(4.0,1.08),(4.64,1.25),(5.8,1.21),
             (6.52,1.02),(6.66,.7),(6.34,.52),(4.36,.50)]
    n=56
    for j,(r,z) in enumerate(profile):
        for i in range(n):
            a=tau*i/n
            dent=exp(-((a-5.45)/.32)**2)
            radius=r-dent*.79+.072*cos(9*a)
            v.append((.001*radius*cos(a),.001*radius*sin(a),.001*(z*.79-.45*dent+.071*cos(5*a))))
            k=(j+1)%len(profile)
            q=(i+1)%n
            f.append((j*n+i,k*n+i,k*n+q,j*n+q))
            ids.append(int(dent>.42 or j in (4,5,11)))
    verdigris=surface('Oxide in crimp','#46544F',.62,.37)
    for i,(x,y,_) in enumerate(v):
        if ids[i] and sin(2860*x+1250*y)>.57: ids[i]=2
    return mesh('Eyelet',v,f,[alloy,dull,verdigris],pivot,ids)

def reinforcement(root):
    # Pressed canvas washer. An old registration tab is lifting under its rim.
    disk=surface('Fibre doubler','#986333',.78)
    cut=surface('Flax rim','#D0AB72',.68)
    grunge=surface('Trapped iron','#594133',.71)
    rng=Random(SEED_TAG+7)
    v,f,ids=[],[],[]
    p=((5.1,.56),(6.7,.74),(7.2,.86),(8.6,.87),(9.02,.76),(9.01,.32))
    steps=63
    worn=[rng.uniform(-.25,.25) for _ in range(steps)]
    for j,(r,z) in enumerate(p):
        for i in range(steps):
            a=tau*i/steps
            peel=exp(-((a-3.84)/.35)**2)
            radius=r+(.5*worn[i]+.053*cos(a*13))*j/5
            dz=z-.275+(peel*.82+.064*sin(a*17))*j/5
            v.append(sheet_point(PUNCH[0]+radius*cos(a),PUNCH[1]-radius*sin(a),dz))
            if j:
                i0=(j-1)*steps+i
                i1=(j-1)*steps+(i+1)%steps
                f.append((i0,i0+steps,i1+steps,i1))
                ids.append(1 if j==5 or (j==4 and worn[i]>.1) else 2 if j==1 else 0)
    return mesh('Washer',v,f,[disk,cut,grunge],root,ids)

def split_ply(root):
    # Papery flaps where the laminate has taken water on the cut ends.
    face=surface('Soaked underleaf','#A88751',.69)
    split=surface('Split edge','#CEB888',.75)
    v,f,ids=[],[],[]
    for x0,y0,dx,dy,depth in ((49,119.25,12,0,3.4),(66,.37,-12,0,2.8),(26,.35,-8,0,2.1),(79.05,81.7,0,7.8,1.6),
                              (1.26,87,0,-13,1.7),(8,119,9,0,2.6)):
        length=(dx*dx+dy*dy)**.5
        nx,ny=-dy/length,dx/length
        for i in range(19):
            t=i/18
            size=sin(t*pi)**.75*(.75+.25*sin(t*4.2+x0))
            x=x0+t*dx
            y=y0+t*dy
            level=size*(.48+.16*cos(11*t+x0)+.35*t)
            a=len(v)
            for u,z in ((-1,.46),(-.34,.55+level*.47),(0,.52+level),
                        (.23,.59+level*1.5),(.21,.40+level*1.5)):
                d=u*depth*size
                v.append(sheet_point(x+nx*d,y+ny*d,z-.28))
            if i:
                for k in range(4):
                    b=a+k
                    f.append((b-5,b,b+1,b-4))
                    ids.append(1 if k==3 else 0)
    return mesh('Parted skins',v,f,[face,split],root,ids)

def curved(points,step=.74):
    # Knee points of a loose bend, resampled in mm for the strand pitch.
    path=[V(p) for p in points]
    smooth=[]
    for i,(b,c) in enumerate(zip(path,path[1:])):
        a=path[max(0,i-1)]
        d=path[min(i+2,len(path)-1)]
        n=max(3,round((c-b).length/step))
        for k in range(n):
            t=k/n
            smooth.append(.5*(b*2+t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))))
    return smooth+[path[-1]]

def loose_end(o,i):
    # The last centimetre of the cut fibres follows the local eddy faster
    # than the loaded lanyard. The first twist stays locked to the knot.
    o.shape_key_add(name='Basis')
    key=o.shape_key_add(name='Whisker')
    key.slider_min=-1.
    o.data.shape_keys.name=o.name+' spring'
    for j,v in enumerate(o.data.vertices):
        weight=min(1,max(0,(v.co.x-.018)/.013))**1.8
        key.data[j].co+=V((.00024,.00165,.0011*cos(1.5*i)))*weight
    for f in FRAMES:
        t=f/FPS
        gust=.48+.38*exp(-((t-1.61)/.4)**2)+.41*exp(-((t-4.2)/.53)**2)
        key.value=gust*(.73*sin(31*t+sin(9*t)+.28*i)+.25*cos(44.6*t-2.2*i))
        key.keyframe_insert('value',frame=f)
    linear(o.data.shape_keys)

def tie(root):
    # Doubled, three-strand waxed cord. One loop through the lug, one through
    # the eyelet. Braid breaks apart where the spare end has been cut.
    thread=[surface('Hemp binder','#BDB099',.78),surface('Flax twist','#DDD1B2',.81),
            surface('Tarred yarn','#90856F',.64)]
    fine=surface('Wicked fibre','#E6D7B3',.76)
    for strand in (*thread,fine):
        p=strand.node_tree.nodes.get('Principled BSDF')
        p.inputs['Sheen Weight'].default_value=.28
        p.inputs['Sheen Roughness'].default_value=.64
        # Matting at the knot and uneven wax along the lay.
        nt=strand.node_tree
        tex=nt.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value=395.
        tex.inputs['Detail'].default_value=3.
        nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],tex.inputs[0])
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position=.25
        ramp.color_ramp.elements[0].color=tuple(x*.45 for x in strand.diffuse_color[:3])+(1.,)
        ramp.color_ramp.elements[1].position=.65
        ramp.color_ramp.elements[1].color=strand.diffuse_color
        nt.links.new(tex.outputs[0],ramp.inputs[0])
        nt.links.new(ramp.outputs[0],p.inputs['Base Color'])
    rng=Random(SEED_TAG+112)
    def cable(name,points,pitch=8.,width=1.):
        path=curved(points,step=.77)
        s=0
        strands=[[],[],[]]
        axis=None
        for i,p in enumerate(path):
            forward=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
            if axis is None: axis=forward.orthogonal()
            cross=forward.cross(axis).normalized()
            axis=cross.cross(forward)
            if i: s+=(p-path[i-1]).length
            for j,strand in enumerate(strands):
                a=tau*(s/pitch+j/3)+.125*sin(.71*s)+.07*cos(.31*s+j)
                strand.append(p+(cos(a)*axis+sin(a)*cross)*((.69+.056*sin(.9*s+j))*width))
        for strand,mat in zip(strands,thread):
            tube(name,strand,.78*width,mat,root,6)
        return path
    line=cable('Three lay',[(2,42,-.4),(2,47,-2.2),(1,51,-3.2),
                 (0,54,-1.2),(-.85,53,2.2),(-1,50,3.1),(-1.9,43,1.9),
                 (-2.7,37,1.48),(-3.8,28,3.31),(-3.6,17,4.75),(-2,9,3.8),
                 (-.5,4.6,2.9),(0,2.6,1.48),(.2,2.35,-1.25),(.46,4,-2.92),
                 (.82,9,-4),(1.6,17,-5.5),(2.43,25,-4),
                 (2.29,34,-2.49),(2,41,-1),(2,45,-.7)])
    cable('Rolling hitch',[(2.2,44,.1),(4,42,2.9),(.5,40.1,4.17),(-3,40,4.51),
              (-5.6,39.6,2.1),(-4.68,39,-2.56),(.48,38,-4.9),(4.46,37,-3.2),
              (4.82,36,2.4),(-.4,35.4,4.32),(-5.4,35,3.45),(-6.5,34,-.4),
              (-4,33,-4),(.6,32,-5.6),(4.7,32,-3.7),(5.11,32,1.3),
              (2.72,31.8,4.2),(.1,33.3,6.22),(-.06,36.6,6.03),(3.9,37.87,4.6),
              (9,36.2,3.86),(13.5,34.4,4.04),(18.93,34.5,5.35)],7.,.91)
    # A few fraying turns of dark waxed sail twine keep the tail from
    # unlaying through the rolling hitch. The last one rides up.
    whipping=[]
    for i in range(43):
        t=i/42.
        a=3.72*tau*t+.47
        size=1.42+.10*sin(a*.5)
        whipping.append((13.37+4.62*t+.22*cos(a),
                         34.39+.12*t+size*cos(a),4.07+1.1*t+size*sin(a)))
    tube('Stop whipping',whipping,.56,surface('Waxed twine','#63533C',.45),root,5,taper=.13)
    ends=(((25,30,6.6),(29,30.6,5.6),(33,28,6.8),(36,26.5,6.4)),
          ((22.5,31.8,7.6),(24.7,33.1,7.4),(27.1,32.7,8.1),(31.5,31.7,8.5)),
          ((23.5,36.5,5.3),(27.7,34.7,6.),(30.3,36.2,6.6),(33.8,36.36,6.42)),
          ((22.9,38.3,7.1),(25.4,41,8.45),(25.7,43.2,9.54),(24.22,45.74,9.4)))
    for i in range(FRAYS):
        lift=i-1.5
        path=[(16,34.52,4.75),(19,34.5+lift*.36,5.18+lift*.58),
              (21.7,34.58+lift*1.71,5.9+lift*.67),
              *ends[i]]
        end=tube('Ravelled ends',curved(path,1.),.494+i*.034,fine if i%2 else thread[1],root,5,taper=.62)
        loose_end(end,i)
        # A few unspun fibrils fork away from the four heavier strands.
        core=curved(path,1.)
        for k in (0,1):
            start=len(core)//2-k*2
            fringe=[p+V((.1,(-1)**k*.53*sin(t*.58),.37*cos(t*.59+i)))*min(1,t/2.)
                    for t,p in enumerate(core[start:-2])]
            fringe.append(fringe[-1]+V((1.6,.81-k*2.,.38)))
            fibre=tube('Split flax',fringe,.122+.026*k,fine,root,4,taper=.63)
            loose_end(fibre,i)
    # short escape loops along the wetted standing part
    for i in range(19):
        k=rng.randint(17,len(line)-10)
        side=(line[k+1]-line[k]).normalized().orthogonal().normalized()
        side=Quaternion((line[k+1]-line[k]).normalized(),rng.uniform(0,tau))@side
        path=[line[k+j]+side*(.91+1.46*sin(pi*j/6)) for j in range(7)]
        tube('Lint',path,.116,fine,root,4)

def water_skin():
    m=surface('Rain held on wax','#C4A97E',.095)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.334
    p.inputs['Transmission Weight'].default_value=.81
    p.inputs['Coat Weight'].default_value=.23
    p.inputs['Coat Roughness'].default_value=.07
    # With refractive caustics disabled, let some incident light through
    # the shallow lens to the paper instead of leaving a black disc.
    shadow=nt.nodes.new('ShaderNodeLightPath').outputs['Is Shadow Ray']
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.79,.82,.84,1.)
    mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(shadow,mix.inputs[0])
    nt.links.new(p.outputs[0],mix.inputs[1])
    nt.links.new(clear.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    return m

def on_card(pivot):
    # Clumps, in the waxy margin and the valleys of the ink, broken by the dry
    # area recently held with a thumb. Skew the meniscus towards the lower edge.
    seeds=[(6,37,1.17),(8,32,.41),(8.8,36,.36),(11,30,.25),(2,20,.6),
           (63,45,.74),(65,43,.42),(68,42,.31),(68,82,1.13),(66,80,.61),
           (68.4,77,.36),(24,47,.91),(24,44,.65),(23,42,.34),
           (15,116,1.05),(21,118,.46),(22,117.5,.31),(10,110,.73),
           (70,4,.81),(73,8,.33),(78,51,.76),(79,54,.27)]
    rng=Random(SEED_TAG+5)
    v,f=[],[]
    seeds.extend(((58,20,1.28),(60,23,.63),(57.25,16.1,.42),(55.2,22,.31),
                  (32,92,.49),(32.7,95,1.31),(35,92,.32),(78,75,.96),
                  (5.2,100,1.03),(5.25,103,.48),(74,89,1.27),(72,86,.54)))
    n=9
    for u,w,r in seeds:
        stretch=rng.uniform(1.07,1.64)
        for j,(radius,lift) in enumerate(((.82,-.25),(1,.1),(.88,.32),(.52,.57),(.04,.65))):
            start=len(v)
            for i in range(n):
                a=tau*i/n
                x=u+r*radius*cos(a)
                y=w+r*radius*stretch*sin(a)+lift*r*.26
                v.append(sheet_point(x,y,.225+r*lift*1.16))
                if j:
                    a=start+i
                    b=start+(i+1)%n
                    f.append((a-n,a,b,b-n))
            if j==0: f.append(tuple(range(start,start+n)))
            if j==4: f.append(tuple(reversed(range(start,start+n))))
    return mesh('Held beads',v,f,[water_skin()],pivot)

def feather_edge(pivot):
    # Sprigs of exposed paper fibre on the soft short end, plus delamination.
    rng=Random(SEED_TAG+14)
    v,f,ids=[],[],[]
    for x,y,dx,dy in ((3.1,113,-.42,1),(61,.5,0,-1),(6,119.2,0,1),(54,119,0,1),(79,85,1,0),
                      (6,115.4,0,-1),(2,81,-1,0),(79,46,1,0)):
        for k in range(13):
            s=rng.uniform(-2,2)
            a=x+s*dy
            b=y+s*dx
            length=rng.uniform(.65,3.24)
            thick=rng.uniform(.065,.335)
            z=rng.uniform(-.18,.19)
            l=len(v)
            for factor in (0,.6,1):
                # Splayed wet fibres roll over the torn lip, especially
                # at the fork where the top punch tore through.
                t=length*factor
                if x==6 and y>118: t*=.76+.14*sin(k*.83)
                curl=(.19+.78*sin(3.83*k+x))*factor**2
                u=a+dx*(t-.83)+dy*(curl+.24*sin(k*factor))
                w=b+dy*(t-.83)+dx*(curl+.24*cos(k*factor))
                for side in (-1,1):
                    width=thick*side*(1-.87*factor)
                    v.append(sheet_point(u+dy*width,w+dx*width,z+(.24+.43*sin(1.7*k))*factor))
            f.extend(((l,l+1,l+3,l+2),(l+2,l+3,l+5,l+4)))
            ids.extend((k%2,k%2))
    return mesh('Rag ends',v,f,[surface('Wet lint','#AD834D'),surface('Paper nap','#EACB90')],pivot,ids)

def flex(o):
    # A travelling bend, lagging the pivot. The loop and the ferrule sit on
    # the unflexed end. Same deformations for the debris and paper.
    o.shape_key_add(name='Basis')
    sail=o.shape_key_add(name='Camber')
    twist=o.shape_key_add(name='Torsion')
    o.data.shape_keys.name=o.name+' flex'
    sail.slider_min=twist.slider_min=-1.
    for i,v in enumerate(o.data.vertices):
        x,y,z=v.co
        d=max(0,(-y-.005)*10.)
        sail.data[i].co.z+=.0069*d*d
        twist.data[i].co.z+=.0052*d*x*25.
    return sail,twist

def runnel(fixed,poses):
    # One drop creeps to the low corner. At breakaway it inherits the
    # motion of the stock, then falls independently of the next swing.
    # Work in lug coordinates so the integrated lug offset also carries
    # the entire trajectory. No scene calls at render time.
    n,rows=12,9
    release=57
    grav=fixed.rotation_quaternion.inverted()@V((0,0,-1))
    drift=fixed.rotation_quaternion.inverted()@WIND
    def ease(x):
        y=min(1.,max(0.,x))
        return y*y*(3.-2.*y)
    def contact(frame):
        pos,rot,sail,twist=poses[frame]
        run=.24*ease((frame-6)/22)+.67*ease((frame-31)/15)+.09*ease((frame-47)/6)
        u=57.15+4.51*run+.43*sin(11*run)
        v=93.67+25.93*run
        q=sheet_point(u,v,.24)
        x,y,z=q
        d=max(0,(-y-.005)*10.)
        q.z+=.0069*sail*d*d+.0052*twist*d*x*25.
        return pos+rot@q,rot,run
    def centre(f):
        q,rot,run=contact(f)
        peel=ease((f-release+6)/6.)
        return q+rot@V((0,-.00032,-.00004))+grav*(.00019+.00293*peel)
    last=centre(release)
    start_v=(last-centre(release-2))*(FPS/2)
    free=V((0.,0.,1.)).rotation_difference(grav)
    def trajectory(f):
        _,rot,run=contact(min(f,release))
        dt=max(0,f-release)/FPS
        peel=ease((f-release+6)/6.)
        axis=rot.slerp(free,peel)
        r=.00128+.00032*run
        p=centre(f) if f<=release else last+dt*start_v+dt*dt*(4.9*grav+.55*drift)
        r*=1-ease((dt-.30)/.07)
        flat=.74+.22*peel
        sy=1.36-.36*peel+.31*exp(-((f-39)/6.)**2)
        neck=exp(-((f-release+1)/1.6)**2)
        verts=[]
        for j in range(rows):
            a=pi*(j+.025)/(rows-.95)
            z=-cos(a)
            rad=sin(a)*(1+min(0,z)*neck*.65)
            for i in range(n):
                ang=i*tau/n
                local=V((rad*cos(ang),rad*sy*sin(ang),z*flat*(1+.52*neck)))
                verts.append(p+axis@(local*r))
        return verts
    faces=[]
    for j in range(rows-1):
        for i in range(n):
            a=j*n+i
            b=j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    faces.extend([tuple(reversed(range(n))),tuple(range((rows-1)*n,rows*n))])
    runner=mesh('Last drop',trajectory(FRAMES.start),faces,[bpy.data.materials[PREFIX+'Rain held on wax']],fixed)
    runner.shape_key_add(name='Basis')
    keys=runner.data.shape_keys
    keys.name=PREFIX+'Peel and release'
    keys.use_relative=False
    for k,f in enumerate(range(FRAMES.start,release+11)):
        if k:
            key=runner.shape_key_add(name='LIFE_Drop %03d'%f,from_mix=False)
            key.interpolation='KEY_LINEAR'
            key.data.foreach_set('co',np.asarray(trajectory(f),dtype=np.float32).ravel())
        keys.eval_time=k*10.
        if k==0 or f==release+10: keys.keyframe_insert('eval_time',frame=f)
    linear(keys)


def permit():
    # On the sheltered side of the terminal post. A doubled lanyard holds
    # the paper out against the underside of the tube. Deflected air loads
    # it broadside. The free corner stirs first when the load falls off.
    fixed=obj('Tie lug axis',xyz=base.TAG)
    fixed.rotation_mode='QUATERNION'
    fixed.rotation_quaternion=basis((-.867,.325,-.379),(.149,.889,.49))
    thread=obj('Cord load',parent=fixed)
    tag=obj('Permit swivel',parent=thread)
    stock=card(tag,print_material())
    flexes=[flex(o) for o in (stock,on_card(tag),feather_edge(tag),split_ply(tag))]
    reinforcement(tag)
    ferrule(tag)
    tie(thread)
    poses={}
    for f in FRAMES:
        t=f/FPS
        # Flutter dies back as the weight shifts to the rising car.
        g=.22+.68*exp(-((t-1.61)/.36)**2)+.59*exp(-((t-4.2)/.51)**2)+.54*exp(-((t-6.74)/.66)**2)
        tremor=22*t+1.7*sin(t*5.1)+.38*sin(t*11.2)
        # The damp stock resists sharp reversals at the gust peak.
        damping=1-.29*g*g
        twitch=damping*(sin(tremor)+.32*sin(38*t))
        yaw=-.057+.052*sin(7.79*t+.8+.6*cos(3*t))+.024*sin(4.2*t-1.37)+.041*g*twitch
        # A brief edge-on turn to the gust, with a slower return.
        gust=.30*exp(-((t-1.63)/.22)**2)-.23*exp(-((t-4.10)/.34)**2)
        slack=1.-.58*exp(-((t-5.68)/.72)**2)
        thread.rotation_euler=(g*.105*sin(8*t)+.028*sin(t*4.1),
                               .06*sin(12*t)*slack+.57*gust, yaw*slack)
        thread.location=thread.rotation_euler.to_quaternion()@V((0,-CORD_MM*.001,0))
        # Heavier wet stock twists against the eye, then springs back.
        # Wind brings the card briefly edge-on twice and lets it settle.
        tag.rotation_euler=(-.02+.115*g*twitch+.061*g*sin(12*t), .123*sin(11*t)*slack+
                            g*.134*sin(t*19-1)+.57*gust,.07*g*sin(17*t))
        thread.keyframe_insert('location',frame=f)
        for a in (thread,tag):
            a.keyframe_insert('rotation_euler',frame=f)
        for sail,twist in flexes:
            sail.value=g*(.58*sin(tremor-.75)+.26*sin(31*t))+.15*cos(t*9)
            twist.value=g*(.64*cos(tremor-.1)+.23*sin(40*t-1))
            for key in (sail,twist): key.keyframe_insert('value',frame=f)
        poses[f]=(thread.location.copy(),thread.rotation_euler.to_quaternion() @ tag.rotation_euler.to_quaternion(),sail.value,twist.value)
    runnel(fixed,poses)
    linear(thread)
    linear(tag)
    for sail,_ in flexes: linear(sail.id_data)

# --- Sooty terns. Body coordinates in metres, bill north, starboard +X.

def plumage():
    return [surface('Sooty mantle','#26262C',.77),surface('Breast','#E3E0D8',.8),
            surface('Slate remiges','#3C404A',.71),surface('Smoke underwing','#909496',.74),
            surface('Horn bill','#1A191D',.35),surface('White blaze','#ECEADD',.8)]

def tern_body(root,m):
    # contour: longitudinal station, half beam, depth, centre height
    sections=[(-.108,.005,.005,.002),(-.08,.018,.016,0),(-.043,.032,.026,.001),
              (-.003,.038,.033,0),(.038,.036,.035,.001),(.071,.026,.026,.006),
              (.09,.023,.024,.012),(.109,.027,.026,.016),(.123,.024,.023,.017),
              (.137,.018,.015,.018),(.146,.009,.008,.014),
              (.164,.005,.005,.012),(.186,.001,.001,.009)]
    v,f,ids=[],[],[]
    n=16
    for j,(y,w,h,z) in enumerate(sections):
        for i in range(n):
            a=i*tau/n
            v.append((w*sin(a),y,z+h*cos(a)))
            if j:
                l=(j-1)*n+i
                r=(j-1)*n+(i+1)%n
                f.append((l,r,r+n,l+n))
                high=cos(a+pi/n)
                ids.append(4 if j>10 else 5 if j in (9,10) and high>.46 else 0 if high>(-.11 if j>=7 else .18) else 1)
    mesh("Tern keel and cap",v,f,m,root,ids)

def forked_tail(root,m,j):
    v,f,ids=[],[],[]
    # Rectrices part further out, ending in the narrow white-edged streamers.
    for s in (-1,1):
        for k in range(6):
            a=k/5
            length=.072+.081*a**2.2
            if k==5 and j in (0,4): length+=s*.012
            x0=s*.012*a
            x1=s*(.006+(.053+.005*cos(2.32*j))*a)
            i=len(v)
            for u in (0,.66,.92,1):
                w=(.011-.005*a)*(1-.73*u**6)
                x=x0*(1-u)+x1*u
                y=-.061-length*u
                z=.002+.01*u+.004*a*u+.0005*k
                for d in (-1,1):
                    v.append((x+d*w,y,z+.0004*d))
            for k2 in range(3):
                h=i+2*k2
                f.append((h,h+2,h+3,h+1))
                ids.append(1 if k==5 else 2 if k==4 else 0)
    return mesh('Forked rectrices',v,f,m,root,ids)

def foil(root,m,j,s):
    # Leading edge and chord at each span station. The inner arm and wrist
    # share skin. The wrist has independent lag and folds up on recovery.
    spans=[(.018,.060,.10,.0),(.04,.065,.123,.008),(.081,.067,.132,.018),
           (.14,.080,.128,.025),(.181,.087,.121,.027),(.206,.09,.117,.028),
           (.226,.087,.114,.028),(.255,.078,.107,.026),(.291,.065,.103,.021),
           (.329,.041,.088,.013),(.36,.015,.069,.005),(.39,-.012,.051,-.006),
           (.418,-.044,.025,-.018),(.435,-.071,.002,-.027)]
    v,f,ids=[],[],[]
    def edge(x):
        k=next(i for i in range(1,len(spans)) if x<=spans[i][0]+1e-6)
        t=(x-spans[k-1][0])/(spans[k][0]-spans[k-1][0])
        return [a+t*(b-a) for a,b in zip(spans[k-1][1:],spans[k][1:])]
    shape=[(0,0),(.08,.060),(.32,.083),(.58,.063),(.8,.032),(1,.0),
           (.8,.010),(.58,.024),(.32,.026),(.08,.008)]
    # Jagged, overlapping trailing edge. Three interrupted primaries.
    stations=[(.018,0),(.035,0)]
    for k in range(19):
        x=.05+k*.018
        if k < 11:
            stations.extend([(x,.004),(x+.007,0)])
            continue
        stations.extend([(x,.004 if k<11 else .009),(x+.005,.001),(x+.014,0)])
    stations.extend([(.392,.003),(.403,0),(.412,.006),(.42,0),(.435,0)])
    n=len(shape)
    for h,(x,notch) in enumerate(stations):
        front,w,z=edge(x)
        # Slightly spread secondaries, more open under load at the wrist.
        w+=.0108*(1+.18*cos(j+s))*max(0.,sin(pi*(x-.018)/.417))**.7
        # Three different moult gaps, with a neighbouring feather loose.
        gap={0:(1,.32),3:(-1,.356),5:(1,.302)}.get(j)
        if gap and s==gap[0] and abs(x-gap[1])<.0055: notch=.032 if x<gap[1]+.002 else .016
        notch*=1+.14*sin(195*x+1.7*j+s)
        z+=.0035*sin(19*x+j)*x/.435
        if x>.23:
            # The longest primaries trail the wrist, asymmetrically.
            front-=(.025+.006*sin(j-.8*s))*((x-.23)/.205)**1.7
        for i,(u,y) in enumerate(shape):
            v.append((s*x,front-w*u+notch*u**9,z+w*y+.008*u*(x/.435)**2))
            if h:
                a=(h-1)*n+i
                b=(h-1)*n+(i+1)%n
                q=(a,b,b+n,a+n)
                f.append(q if s>0 else tuple(reversed(q)))
                ids.append((0 if x<.23 and i<=3 else 2) if i<5 else
                           (2 if x>.382 or (i in (5,6) and x>.294) else 1 if x<.27 else 3))
    wing=mesh('Wing R' if s>0 else 'Wing L',v,f,m,root,ids)
    wing.shape_key_add(name='Basis')
    up=wing.shape_key_add(name='Wrist rise')
    up.slider_min=-1.
    fold=wing.shape_key_add(name='Wrist gather')
    wing.data.shape_keys.name=wing.name+' flex'
    for i,(x,y,z) in enumerate(v):
        d=max(0,abs(x)-.205)
        up.data[i].co.z += d
        up.data[i].co.y -= d*.085
        fold.data[i].co.x -= s*d
        fold.data[i].co.y -= d*.42
    return wing,up,fold

def flight_path(index,t,high):
    a,b,h,span,phase=(HIGH_FLIGHT if high else LOW_FLIGHT)[index]
    if high:
        # Cross the shoulder towards the south. Late handles stay out of view.
        origin=V(base.TERN_HIGH)
        travel=t-2.37
        speed=8.27+index*.38
        # Each rides a different part of the eddy. The leader shows the
        # shaded face of its primaries against the bright cloud shoulder.
        omega=1.86 if index==0 else 1.62
        x=a+1.49*sin(travel*omega+phase)
        # Flare into the wind before the glide across the gap. The second
        # bird catches the rising air a little later and hangs for longer.
        width=.66+.27*index
        shift=tanh((travel+.73-.72*index)/width)
        drag=(2.48+.28*index)
        y=b-travel*speed+drag*width*shift
        z=h+.52*cos(t*1.85+phase)+.33*travel+.68*shift
        pos=origin+V((x,y,z))
        velocity=V((1.49*omega*cos(travel*omega+phase),-speed+drag*(1-shift**2),
                    .33-.962*sin(t*1.85+phase)+.68*(1-shift**2)/width))
        turn=V((-1.49*omega*omega*sin(travel*omega+phase+.23),
                -2*drag*shift*(1-shift**2)/width,0))
    else:
        origin=V(base.TERN_LOW)
        travel=t-1.82
        along=V((.866,.5,0))
        across=V((.5,-.866,0))
        # Loaded into the easterly. A shallow arc gives each bird a different
        # closing speed, roll and crosswind crab.
        speed=4.13+.26*cos(phase)
        x=a+speed*travel+.87*sin(2.23*travel+phase)
        y=b+travel*(6.85+sin(phase))
        z=h+travel*.46+.64*sin(travel*1.8+phase)
        pos=origin+across*x+along*y+V((0,0,z))
        velocity=across*(speed+1.94*cos(2.23*travel+phase))+along*(6.85+sin(phase))
        velocity.z=.46+1.152*cos(travel*1.8+phase)
        turn=across*(-4.33*sin(2.23*travel+phase+.24))
    air=velocity-WIND
    yaw=-atan2(air.x,air.y)
    # Roll into the turn slightly ahead of the change in track.
    lateral=V((cos(yaw),sin(yaw),0)).dot(turn)
    bank=atan2(lateral,9.81)+.132*sin(3.52*t+phase*2)
    bank+=.058*cos(5.14*t+phase*3.1)
    pitch=.054+atan2(velocity.z,air.length)
    return pos, (pitch,bank,yaw)

def tern(m,index,high):
    a,b,h,span,phase=(HIGH_FLIGHT if high else LOW_FLIGHT)[index]
    j=index+LOW_COUNT if high else index
    root=obj(('Upper' if high else 'Outer')+' tern %d'%index)
    root.scale=(span/.87, .985+.025*cos(phase),1+.04*sin(phase))
    tern_body(root,m)
    tail=forked_tail(root,m,j)
    wings=[foil(root,m,j,s) for s in (-1,1)]
    rng=Random(SEED_FLOCK+j)
    strokes=[(k*2.17+rng.uniform(-.55,.55)+.72,rng.uniform(.25,.5)) for k in range(5)]
    # Staggered starts. An answering pair of strokes works back to the
    # straggler while the two birds out front are already gliding.
    first=(.25, 1.21, .68, 1.79, .28, .74, 1.48)
    second=(1.84, 3.03, 2.85, 4.04, 2.03, 2.35, 3.09)
    strokes[0]=(first[j],strokes[0][1])
    strokes[1]=(second[j],.268 if j==0 else strokes[1][1])
    for f in FRAMES:
        t=(f-1)/FPS
        pos,rot=flight_path(index,t,high)
        energy=sum(exp(-((t-peak)/w)**4) for peak,w in strokes)
        beat=tau*t*(3.59+.19*sin(phase))+phase+.32*sin(6*t)+(2.36 if j==3 else 0.)
        root.location=pos+V((0,0,-.018*energy*sin(beat)))
        root.rotation_euler=rot
        root.keyframe_insert('location',frame=f)
        root.keyframe_insert('rotation_euler',frame=f)
        tail.rotation_euler=(.07*sin(5.2*t+phase)+.065*energy*sin(beat-.56),0,.13*rot[1])
        tail.keyframe_insert('rotation_euler',frame=f)
        for s,(wing,up,fold) in zip((-1,1),wings):
            p=beat+s*.059
            # Positive dihedral at the elbow and swept, yielding tips.
            # The hand lags a quarter stroke, then the short flat glide.
            glide=.133+.075*cos(4.39*t+phase)+.04*sin(2.7*t+phase*2)
            angle=glide+energy*(.65*sin(p)+.048)+s*.109*rot[1]
            wrist=-.134+.091*cos(4*t+phase)-energy*(.46*cos(p)+.158)
            wrist+=s*.037*sin(6.6*t+phase)+.069*rot[1]
            wing.rotation_euler.y=-s*angle
            wing.keyframe_insert('rotation_euler',index=1,frame=f)
            up.value=sin(wrist)
            fold.value=1-cos(wrist)
            for key in (up,fold): key.keyframe_insert('value',frame=f)
    for o in (root,tail,*(w[0] for w in wings),*(w[0].data.shape_keys for w in wings)):
        linear(o)

def flock():
    m=plumage()
    for j in range(LOW_COUNT): tern(m,j,False)
    for j in range(HIGH_COUNT): tern(m,j,True)

# --- Spindrift

def spindrift(m,j,echo=False):
    az=base.SPRAY_AZ[j]
    anchor=V(base.SPRAY[j])
    out=V((*base.bearing(az),0))
    tangent=V((*base.bearing(az+90),0))
    start,along,width,speed,n=AFTERWASH if echo else BREAKERS[j]
    rng=np.random.default_rng(SEED_SPRAY+j+73*echo)
    uni=lambda lo,hi:rng.uniform(lo,hi,n)
    gauss=lambda s:rng.normal(0,s,n)
    # A handful of closely spaced fans break one after another.
    centre=rng.uniform(-.47,.47,5 if echo else 11)
    idx=rng.integers(0,len(centre),n)
    u=centre[idx]
    spread=gauss(.042)
    lane=(u+spread)*width
    born=.50*(u+.48)+uni(-.08,.37)+gauss(.065)
    altitude=rng.uniform(.73,1,len(centre))[idx]
    speed_z=speed*altitude*uni(.48,1.07)*np.exp(-abs(spread)*2)
    speed_out=uni(.32,1.6)
    speed_cross=spread*width*1.8+uni(-.3,.3)
    windage=uni(.13,.48)
    radii=.012+.061*uni(0,1)**2.38
    if echo: radii*=1.13
    if j>=2: radii*=1.68
    else:
        # The small drops shear away faster than clusters of large bubbles.
        windage+=.12*(1-radii/.073)**2
        speed_z*=.94+.08*np.cos(15*u+.6*j)
        born+=.115*np.sin(12*u+.91*j)
    angles=uni(0,tau)
    # Tetrahedra in batches rather than one animated object per bead.
    unit=np.array(((0,0,1.8),(.94,0,-.65),(-.47,.814,-.65),(-.47,-.814,-.65)))
    unit=np.tile(unit[None,:,:],(n,1,1))
    c,s=np.cos(angles)[:,None],np.sin(angles)[:,None]
    x,y=unit[:,:,0].copy(),unit[:,:,1].copy()
    unit[:,:,0]=c*x-s*y
    unit[:,:,1]=s*x+c*y
    f=(np.arange(n)[:,None,None]*4+np.array(((0,1,2),(0,2,3),(0,3,1),(3,2,1)))).reshape(-1,3)
    def eval_cloud(t):
        age=np.clip(t-born,0,4.7)
        height=age*(speed_z-4.91*age)
        dist=lane+age*speed_cross
        travel=windage*age*age*.43
        p=np.outer(dist,tangent)+np.outer(.35+age*speed_out,out)+np.outer(travel,WIND)
        p[:,2]=np.maximum(-1.75,height-1.32)
        scale=np.minimum(1,np.maximum(height*3,0))*radii
        pts=p[:,None,:]+unit*scale[:,None,None]
        return np.ascontiguousarray(pts.reshape(-1),dtype=np.float32)
    o=mesh('Windborne foam %d'%az,eval_cloud(0).reshape(-1,3),f,m,
           ids=np.repeat(rng.choice(len(m),n),4),smooth=True)
    o.location=anchor+along*tangent
    bake_spray(o,start,eval_cloud,DROP_STEP,126)

# Each burst is baked as an independent one-shot animation of a fixed mesh.
# Repeat after one wave period. All points are submerged at the loop seam.
def bake_spray(o,start,evaluate,step,finish):
    o.shape_key_add(name='Basis')
    keys=o.data.shape_keys
    keys.name=o.name+' trajectories'
    keys.use_relative=False
    for k in range(step,finish+step,step):
        key=o.shape_key_add(name='t%03d'%k,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',evaluate(k/FPS))
    for local in (0,finish,round(base.TRAINS[0][2]*FPS)):
        keys.eval_time=min(local,finish)*10/step
        keys.keyframe_insert('eval_time',frame=start+local)
    linear(keys)
    for fc in keys.animation_data.action.fcurves:
        fc.modifiers.new('CYCLES')
    return o

def bubble_foam(thick=False):
    # The thin part picks up sky behind the wave and breaks into open lace.
    mat=surface('Air and brine','#F3F5F3',.33 if thick else .25)
    nt=mat.node_tree
    N,L=nt.nodes,nt.links
    p=N.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.34
    out=N.get('Material Output')
    thin=N.new('ShaderNodeBsdfTranslucent')
    thin.inputs[0].default_value=shared.linear('#E0E9E8')
    mix=N.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.07 if thick else .16
    L.new(p.outputs[0],mix.inputs[1])
    L.new(thin.outputs[0],mix.inputs[2])
    holes=N.new('ShaderNodeTexNoise')
    holes.inputs['Scale'].default_value=14.3 if thick else 12.9
    holes.inputs['Roughness'].default_value=.65
    holes.inputs['Detail'].default_value=3.8
    holes.inputs['Distortion'].default_value=.27
    coord=N.new('ShaderNodeTexCoord')
    L.new(coord.outputs['UV'],holes.inputs['Vector'])
    ramp=N.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.365 if thick else .411
    ramp.color_ramp.elements[1].position=.513 if thick else .511
    L.new(holes.outputs[0],ramp.inputs[0])
    normals=N.new('ShaderNodeBump')
    normals.inputs['Strength'].default_value=.44
    normals.inputs['Distance'].default_value=.14
    L.new(holes.outputs[0],normals.inputs['Height'])
    # Subpixel bubbles scatter overhead light even at grazing angles.
    # Bias their mean orientation skywards, keeping all illumination
    # incident from the real environment.
    cup=N.new('ShaderNodeVectorMath')
    cup.operation='ADD'
    L.new(normals.outputs[0],cup.inputs[0])
    cup.inputs[1].default_value=(0,0,.52 if thick else .58)
    norm=N.new('ShaderNodeVectorMath')
    norm.operation='NORMALIZE'
    L.new(cup.outputs[0],norm.inputs[0])
    L.new(norm.outputs[0],p.inputs['Normal'])
    # Thin, drained laces of dark water in the roots of the advancing foam.
    tint=N.new('ShaderNodeValToRGB')
    tint.color_ramp.elements[0].position=.27
    tint.color_ramp.elements[0].color=shared.linear('#697F84' if thick else '#8FA5AF')
    tint.color_ramp.elements[1].position=.52
    tint.color_ramp.elements[1].color=shared.linear('#FBFBF7')
    L.new(holes.outputs[0],tint.inputs[0])
    L.new(tint.outputs[0],p.inputs['Base Color'])
    weight=N.new('ShaderNodeAttribute')
    weight.attribute_name=PREFIX+'film'
    mul=N.new('ShaderNodeMath')
    mul.operation='MULTIPLY'
    L.new(weight.outputs['Fac'],mul.inputs[0])
    L.new(ramp.outputs[0],mul.inputs[1])
    # Stretched areas disintegrate, then die away into the spray.
    mask=N.new('ShaderNodeMath')
    mask.operation='MULTIPLY'
    mask.inputs[1].default_value=1.
    L.new(mul.outputs[0],mask.inputs[0])
    fade=N.new('ShaderNodeMixShader')
    L.new(mask.outputs[0],fade.inputs[0])
    L.new(N.new('ShaderNodeBsdfTransparent').outputs[0],fade.inputs[1])
    L.new(mix.outputs[0],fade.inputs[2])
    L.new(fade.outputs[0],out.inputs[0])
    return mat,mask.inputs[1]

def veil(k,echo=False):
    j,offset,width,scale,delay=(1,-.7,6.,.984,1) if echo else VEILS[k]
    az=base.SPRAY_AZ[j]
    out=V((*base.bearing(az),0))
    tangent=V((*base.bearing(az+90),0))
    start,along,_,velocity,_=AFTERWASH if echo else BREAKERS[j]
    start+=delay
    root=V(base.SPRAY[j])+tangent*(along+offset)
    rng=np.random.default_rng(SEED_SPRAY+40+k)
    nx,ny=(47,14) if echo else VEIL_GRID if j<2 else (64,17)
    uu,vv=np.meshgrid(np.linspace(-1,1,nx),np.linspace(0,1,ny))
    u,v=uu.ravel(),vv.ravel()
    wobble=rng.random(len(u))-.5
    # The wall intercepts an oblique front. Random angular tears are kept
    # on the same material points in successive frames.
    phase=k*2.7+.3
    a=.82+.15*np.sin(6.3*u+phase)+.087*np.sin(17*u-phase)+.08*np.sin(39*u)
    a*=.75+.25*np.sin(2.31*u+phase)**2
    a*=np.clip(1.18-abs(u)**3,.18,1.)
    # Hold the near edge in the heave, stretching those first rivulets
    # from sea level. Pinched lobes throw isolated fingers over the crest.
    speed=velocity*scale*(.36+.67*a)*(.17+.83*v**.89 if j<2 else .45+.55*v)
    speed*=1+.023*np.sin(37*u+3*v+phase)+.04*wobble
    born=.21*(u+1)+.03*np.cos(u*7+phase)+.37*(1-v)
    uu=u*.49+.024*np.cos(27*u+1.4*v+phase)*v+.014*wobble
    lateral=(.58+v*.95)*u+.72*np.sin(5*u+phase)+.17*wobble
    radial=.76+.47*np.sin(8*u+2*v+phase)+.31*wobble
    drift=(.023+.24*v**1.4)*(.9+.36*np.cos(6.7*u))
    if j>=2:
        # Wind arrives from outboard here. Coarse water climbs the face
        # before finer spume spills in across the eight metre lip.
        drift*=.38
        radial*=.71
    def evaluate(t):
        age=np.maximum(t-born,0.)
        z=age*(speed-age*4.91)-1.6
        if j<2:
            # Accordion at the foot where the backwash hits the next heave.
            z+=.22*np.sin(17*u-5.6*t+4*v+phase)*np.minimum(1.,age*3.)
            z+=.43*np.sin(7*u+phase)*v*age
        side=uu*width+age*lateral
        spread=.36+np.maximum(0,age*radial)
        p=np.outer(side,tangent)+np.outer(spread,out)+np.outer(age**2*drift,WIND)
        p[:,2]=np.maximum(z,-1.85)
        return np.ascontiguousarray(p.ravel(),dtype=np.float32)
    faces=[]
    for y in range(ny-1):
        for x in range(nx-1):
            i=y*nx+x
            if v[i]>.6 and rng.random()<(v[i]-.59)*.92: continue
            faces.append((i,i+1,i+nx+1,i+nx))
    mat,fade=bubble_foam()
    for tick,amt in ((0,.04),(9,1.),(19,1.),(26,.96),(33,.61),(40,.19),
                     (49,0.),(round(base.TRAINS[0][2]*FPS),.04)):
        fade.default_value=amt if j<2 else amt*.58
        fade.keyframe_insert('default_value',frame=start+tick)
    linear(mat.node_tree)
    for fc in mat.node_tree.animation_data.action.fcurves: fc.modifiers.new('CYCLES')
    o=mesh('Thrown sheet %d'%k,evaluate(0).reshape(-1,3),faces,[mat])
    o.location=root
    # Stretched, frayed hem above a dense broken toe.
    ribs=.47*np.sin(11*u+.76*np.sin(5*v)+phase)+.3*np.cos(27*u+v*4)
    coverage=np.clip((1-abs(u)**2.65)*(1-.93*v**2.18)*(1.39+wobble*.65+ribs),0,1)
    att=o.data.attributes.new(PREFIX+'film','FLOAT','POINT')
    att.data.foreach_set('value',np.asarray(coverage,dtype=np.float32))
    uv=o.data.uv_layers.new(name=PREFIX+'froth')
    coords=np.column_stack((u,v*.565)).astype(np.float32)
    uvs=np.array([coords[l.vertex_index] for l in o.data.loops],dtype=np.float32)
    uv.data.foreach_set('uv',uvs.ravel())
    bake_spray(o,start,evaluate,2,84)

# Tails of a breaking jet. Each is a string of larger falling drops trailing
# one thick lobe, with a finer flurry of spray caught by the wind behind it.
def dribble(m,k):
    site,edge,v_cross,launch,lag=DRIBBLES[k]
    az=base.SPRAY_AZ[site]
    start,along,*_=BREAKERS[site]
    tangent=V((*base.bearing(az+90),0))
    out=V((*base.bearing(az),0))
    origin=V(base.SPRAY[site])+(along+edge)*tangent
    n=TAIL_POINTS
    rng=np.random.default_rng(SEED_SPRAY+760+k)
    order=np.sort(rng.uniform(0,1,n))
    jitter=rng.uniform(0,1,n)
    t0=.68*order+.065*jitter
    vz=launch*(1.03-.28*order+.02*np.sin(30*order)-.06*jitter)
    vx=v_cross-.92*order+.08*np.cos(order*16)+rng.normal(0,.08,n)
    vy=.92+.42*jitter
    r=(.016+.044*(1-order)**.7)*(.77+.48*jitter)
    wind=.101+.052*jitter
    octa=np.array(((1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,-1.36),(0,0,1.62)))
    face=np.array([[i,(i+1)%4,5] for i in range(4)]+[[(i+1)%4,i,4] for i in range(4)])
    f=(np.arange(n)[:,None,None]*6+face).reshape(-1,3)
    def streak(t):
        age=np.maximum(0,t-t0)
        h=age*(vz-4.91*age)
        scale=r*np.clip(h*2.,0,1)
        p=np.outer(age*vx,tangent)+np.outer(.6+age*vy,out)+np.outer(age**2*wind,WIND)
        p[:,2]=np.maximum(h-1.45,-1.82)
        pts=p[:,None,:]+octa[None,:,:]*scale[:,None,None]
        return np.ascontiguousarray(pts.ravel(),dtype=np.float32)
    o=mesh('Dribble %d'%k,streak(0).reshape(-1,3),f,m,ids=np.repeat(rng.choice(len(m),n),8))
    o.location=origin
    bake_spray(o,start+lag,streak,2,82)

def reflux(site,echo=False):
    # Dense aerated roots sit below the much thinner spindrift. A ragged
    # lip running along the wall folds over and washes away from the face.
    az=base.SPRAY_AZ[site]
    start,along,width,_,_=AFTERWASH if echo else BREAKERS[site]
    anchor=V(base.SPRAY[site])
    out=V((*base.bearing(az),0))
    tangent=V((*base.bearing(az+90),0))
    rng=np.random.default_rng(SEED_SPRAY+333+site+91*echo)
    nx,ny=(48,11) if echo else (89,13) if not site else (66,11)
    u,v=np.meshgrid(np.linspace(-1,1,nx),np.linspace(0,1,ny))
    u,v=u.ravel(),v.ravel()
    r=rng.uniform(-1,1,u.shape)
    p=site*4.25+.31+2.28*echo
    clump=np.cos(12.6*u+p)+.38*np.sin(35*u-p)
    folds=np.sin(48*u+p+v*3)*.107+.155*np.sin(17*u-2*v)
    delay=.28*(1+u)+.084*np.sin(9*u+p)+.07*clump
    crest=np.clip(1-.86*abs(u)**2.3,.04,1)*(.66+.18*clump+.095*r+.3*np.sin(6*u+p))
    def evaluate(t):
        age=np.maximum(0,t-delay)
        fall=np.maximum(0,age-.86)
        energy=(1-np.exp(-age*4.6))*np.exp(-fall*fall*.68)
        # X follows the seawall, v rolls down the round face of the wash.
        roll=pi*v+folds*.42
        z=-.88+(1.23+(.71 if echo else 1.11)*crest+folds+.19*r)*np.sin(roll)*energy
        z+=.13*np.sin(51*u+11*v-6*t)*energy
        side=width*(.63*u+.033*folds+.008*r)+energy*(.98*u+.39*clump)*v
        sweep=(.22+v*(3.9+.92*clump+.78*np.sin(6*u+p)+2.6*fall)+.61*folds+.42*r)
        sweep+=energy*.35*np.sin(roll*2.1+p+u*8)
        points=np.outer(side,tangent)+np.outer(np.maximum(.06,sweep),out)
        points+=np.outer(energy*age*.13*v,WIND)
        points[:,2]=np.maximum(-1.9,z-1)
        return np.ascontiguousarray(points.ravel(),dtype='f')
    f=[]
    for j in range(ny-1):
        for i in range(nx-1):
            a=j*nx+i
            f.append((a,a+nx,a+nx+1,a+1))
    mat,fade=bubble_foam(thick=True)
    for tick,amt in ((0,0),(13,.85),(25,1.),(41,.86),(57,.31),(77,0),
                     (round(base.TRAINS[0][2]*FPS),0)):
        fade.default_value=amt
        fade.keyframe_insert('default_value',frame=start+tick)
    linear(mat.node_tree)
    for fc in mat.node_tree.animation_data.action.fcurves: fc.modifiers.new('CYCLES')
    o=mesh('Breaking lip %d'%az,evaluate(0).reshape(-1,3),f,[mat])
    o.location=anchor+along*tangent
    coverage=np.clip((.99-.91*abs(u)**3)*(.78+.28*np.sin(pi*v)+.34*r+.16*clump),.0,1.)
    att=o.data.attributes.new(PREFIX+'film','FLOAT','POINT')
    att.data.foreach_set('value',coverage.astype('f'))
    uv=o.data.uv_layers.new(name=PREFIX+'return flow')
    coords=np.column_stack((u,v*.55)).astype('f')
    uv.data.foreach_set('uv',np.asarray([coords[l.vertex_index] for l in o.data.loops],dtype='f').ravel())
    bake_spray(o,start,evaluate,2,84)


def spray():
    m=[surface('White water','#E0E5E2',.33),surface('Entrained air','#B6C5C8',.39)]
    for mat in m:
        nt=mat.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.inputs['IOR'].default_value=1.34
        flake=nt.nodes.new('ShaderNodeBsdfTranslucent')
        flake.inputs[0].default_value=shared.linear('#EBEFEA')
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.18
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(flake.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    for j in range(len(base.SPRAY)):
        spindrift(m,j)
    for site in (0,1): reflux(site)
    for k in range(len(DRIBBLES)): dribble(m,k)
    for k in range(NEAR_VEILS+FAR_VEILS):
        veil(k)
    spindrift(m,1,echo=True)
    reflux(1,echo=True)
    veil(len(VEILS),echo=True)

def build():
    life = bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(life)
    permit()
    flock()
    spray()
