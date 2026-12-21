"""North Spur 17 • receive end of the trunk tray, tower and anchorage system.
Everything dimensioned in metres. Geometry is batched by assembly. Cross-sections
run CCW seen from the free end, and all detail is part of the saved file.

Extension notes
    See build() for assembly order. Use Batch for static pieces. Use animate()
    on a new batch for deforming geometry. A sampler must produce the same
    number and order of vertices on every call and must not consume the RNG.
    Coordinates are world metres, including in the MAST_rest shader attribute.
    On the guys, d points uphill, u is horizontal, v = d cross u is downhill.
    At the tray, leave the front tie dropped and start the eight jackets
    exactly at MAST_PORTS. The outboard parts of the RF stations belong to RIG.
"""
import bpy, random
from mathutils import Vector as V
from math import sin, cos, pi, tau, exp
import base

SEED = 173112
ICE_SEED, FEATHER_SEED = SEED+101, SEED+102
CAST_SEED, FITTING_SEED = SEED+201, SEED+202
MARK_SEED, BOND_SEED, LABEL_SEED = SEED+305, SEED+306, SEED+307
N_BAYS, N_LEGS = base.MAST_BAYS, 4
N_RUNGS, N_HOOPS, N_SADDLES = 33, 8, 17
# Chord/bay or face/bay/end. Bay zero starts at MAST_FOOT.
PATCHES = [(0,1),(1,6),(0,4),(3,8)]
SKEWED = [(0,0,1),(0,2,0),(0,5,1),(0,7,0),(1,3,1),(2,1,0),(3,0,1),(3,6,1)]
BROKEN = (6,9)
# Port and height. Final value is wrap length or target chord.
WRAPS = ((0,2.757,.122),(4,4.94,.16),(7,8.72,.133))
JUMPERS = [(0,3.55,0),(7,4.8,1),(6,5.48,1),(0,7.56,0),(5,8.29,3),(1,9.53,0),(7,9.84,2)]
# Front tie number (one-based), fraction left to right, identifier, enamel.
ACCESS = [(1,.271,'','ivory'),(2,.807,'B4','ivory'),(3,.696,'','fade'),(6,.32,'17','slate'),(9,.556,'','ivory')]
LANDINGS = (4,8)
MISSING_TIES = ((1,1),(4,-1),(8,1))
ICE_LOADED = ((0,1,0),(0,3,1),(0,4,0),(0,6,0),(0,8,1),(0,9,0),
              (3,1,1),(3,2,0),(3,5,0),(3,7,1),(3,9,0),(1,3,0),(1,7,0))
THAW = ((1,.514,6),(3,.452,7),(4,.136,5),(5,.312,4),(7,.76,6),(9,.34,5))
FROST_BAYS = (0,1,2,3,5,7,8,9)
NOTCHES = (1,4,6,12,17,24)
WIRE_TURNS = 21
MARKERS = (.608,.551)
N_GUYS, N_FEEDS = len(base.GUYS), base.FEED_COUNT
LOW, HIGH = base.MAST_FOOT, base.MAST_Z
STEP = (HIGH - LOW) / N_BAYS
C = V(base.MAST)
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
DIRS = (-Y, X, Y, -X)
WIND = V(base.WIND)
R = random.Random(SEED)
U = R.uniform

def leg(i,z):
    return V(base.mast_chord(i,z))

def centre(z):
    return C + Z*z

def unit(v):
    return v.normalized()

def perp(d,hint):
    return unit(hint-d*d.dot(hint))

def palette():
    global mats
    mats = {}
    colors = {
        'old_dip':((.205,.224,.202),.38,.645),
        'bloom':((.43,.112,.028),.14,.73),
        'zinc':((.30,.32,.31),.62,.49),
        'iron':((.118,.136,.144),.71,.42),
        'tin':((.53,.545,.54),.68,.34),
        'nickel':((.37,.355,.31),.79,.33),
        'olive':((.16,.185,.124),.29,.59),
        'slate':((.12,.17,.192),.41,.49),
        'oxide':((.236,.063,.027),.21,.67),
        'primer':((.365,.105,.051),.28,.55),
        'earth':((.03,.12,.107),.2,.55),
        'copper':((.285,.128,.054),.7,.36),
        'pitch':((.028,.033,.038),.03,.51),
        'rubber':((.048,.054,.063),.05,.61),
        'tape':((.024,.022,.024),.09,.32),
        'enamel':((.855,.791,.623),.05,.32),
        'dipped':((.588,.618,.603),.43,.292),
        'vermilion':((.66,.092,.035),.16,.501),
        'warning':((.86,.435,.044),.08,.49),
        'fade':((.72,.439,.107),.05,.58),
        'red':((.77,.086,.023),.02,.55),
        'ivory':((.73,.705,.554),.07,.46),
        'foot':((.342,.316,.268),0,.82),
        'grout':((.167,.166,.15),0,.85),
        'snow':(base.SNOW_RGB,0,.85),
        'glaze':((.418,.491,.56),0,.23),
        'rime':(base.CRUST_RGB,0,.56)}
    for name,(color,metal,rough) in colors.items():
        m=bpy.data.materials.new('MAST_'+name)
        mats[name]=m
        m.use_nodes=True
        m.diffuse_color=(*color,1)
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*color,1)
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        surface(name,m,color,rough)


# ---- Materials -------------------------------------------------------------
        layout_nodes(m.node_tree)

def layout_nodes(tree):
    """Keep the generated material editable in the Shader Editor."""
    from collections import defaultdict
    depths={}
    def walk(node,depth):
        if depths.get(node,-1)>=depth:return
        depths[node]=depth
        for socket in node.inputs:
            for link in socket.links: walk(link.from_node,depth+1)
    walk(next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL'),0)
    heights=defaultdict(int)
    for node,depth in depths.items():
        node.location=(460-345*depth,220-heights[depth])
        heights[depth]+={'BSDF_PRINCIPLED':850,'TEX_NOISE':540,'MAPPING':550,
                         'NEW_GEOMETRY':450,'TEX_COORD':380}.get(node.type,335)
    for node in tree.nodes:
        if node not in depths:
            node.location=(810,220-heights[-1])
            heights[-1]+=360

def surface(name,m,basecolor,rough):
    # Rest positions are written before shape keying. All scales are metric.
    import craft
    nt=m.node_tree
    N,L=nt.nodes,nt.links
    p=N.get('Principled BSDF')
    uvw=N.new('ShaderNodeAttribute')
    uvw.attribute_name='MAST_rest'
    rest=uvw.outputs['Vector']
    island=N.new('ShaderNodeNewGeometry').outputs['Random Per Island']
    def noise(freq,detail=3,coords=rest,rough=.58):
        n=N.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        L.new(coords,n.inputs['Vector'])
        return n.outputs['Fac']
    def affine(val,slope,offset,clamp=False):
        n=N.new('ShaderNodeMath'); n.operation='MULTIPLY_ADD'; n.use_clamp=clamp
        L.new(val,n.inputs[0]); n.inputs[1].default_value=slope; n.inputs[2].default_value=offset
        return n.outputs[0]
    def add(a,b):
        n=N.new('ShaderNodeMath'); n.operation='ADD'
        L.new(a,n.inputs[0]); L.new(b,n.inputs[1])
        return n.outputs[0]
    def tone(s):
        return tuple(min(.9,x*s) for x in basecolor)
    def ramp(x,colors):
        n=N.new('ShaderNodeValToRGB')
        r=n.color_ramp
        for k,(t,col) in enumerate(colors):
            el=r.elements[k] if k<2 else r.elements.new(t)
            el.position=t
            el.color=(*col,1)
        L.new(x,n.inputs['Fac'])
        return n.outputs['Color']
    def blend(t,a,b,mode='MIX'):
        n=N.new('ShaderNodeMixRGB'); n.blend_type=mode
        for i,v in enumerate((t,a,b)):
            if isinstance(v,tuple):n.inputs[i].default_value=(*v,1)
            elif isinstance(v,(float,int)):n.inputs[i].default_value=v
            else:L.new(v,n.inputs[i])
        return n.outputs[0]
    def anisotropic(xy,z):
        mp=N.new('ShaderNodeVectorMath'); mp.operation='MULTIPLY'
        L.new(rest,mp.inputs[0]); mp.inputs[1].default_value=(xy,xy,z)
        return mp.outputs[0]
    def bump(height,strength,distance):
        node=N.new('ShaderNodeBump')
        node.inputs['Distance'].default_value=distance
        node.inputs['Strength'].default_value=strength
        L.new(height,node.inputs['Height'])
        L.new(node.outputs[0],p.inputs['Normal'])
    def color_socket(color):
        L.new(color,p.inputs['Base Color'])
    def rough_socket(value):
        L.new(value,p.inputs['Roughness'])

    if name in ('foot','grout'):
        cloud=noise(4.4,4)
        grit=noise(102,2.4,rough=.67)
        aggregate=noise(38,3.5)
        runs=noise(1,3.2,anisotropic(28,3))
        col=ramp(affine(cloud,1.45,-.23),[(.21,(.153,.151,.132)),(.49,tone(1.02)),(.8,tone(1.45))])
        col=blend(affine(runs,4.3,-2.32,True),col,(.104,.072,.055))
        col=blend(.44,col,ramp(aggregate,[(.2,(.20,.22,.218)),(.44,(.69,.654,.579)),
                  (.57,(1.08,1.06,1.03)),(.64,(1.48,1.45,1.28)),(.73,(.22,.225,.231))]),'MULTIPLY')
        chip=ramp(grit,[(.31,(.078,.065,.048)),(.36,(.48,.435,.37)),(.55,(1.21,1.18,1.14)),(.74,(1.62,1.63,1.66))])
        color_socket(blend(.55,col,chip,'MULTIPLY'))
        rough_socket(affine(grit,.76,.37,True))
        bump(add(aggregate,grit),.41,.0046)
        craft.grime(m,amount=.62,height=.246,seed=31)
        return
    if name=='glaze':
        p.inputs['IOR'].default_value=base.ICE_IOR
        p.inputs['Transmission Weight'].default_value=.26
        p.inputs['Coat Weight'].default_value=.41
        p.inputs['Coat Roughness'].default_value=.116
        bulk=noise(33,2)
        rough_socket(affine(bulk,.57,.003,True))
        bump(bulk,.41,.0022)
        return
    if name in ('snow','rime'):
        old=name=='rime'
        fleck=noise(110 if old else 80,2.1)
        bulk=noise(13,4)
        color_socket(ramp(add(affine(bulk,.8,-.1),affine(fleck,.4,0)),
                          [(.27,tone(.64)),(.53,tone(1)),(.72,tone(1.15))]))
        rough_socket(affine(fleck,.89,rough-.48,True))
        bump(add(affine(bulk,1.8,0),fleck),.44,.004 if old else .0027)
        p.inputs['IOR'].default_value=base.ICE_IOR
        p.inputs['Coat Weight'].default_value=.17 if old else .04
        p.inputs['Coat Roughness'].default_value=.27 if old else .49
        return
    if name in ('tape','rubber','pitch'):
        scuff=noise(31,3)
        color_socket(ramp(add(affine(scuff,1.04,-.22),affine(island,.38,0)),
                          [(.3,tone(.54)),(.67,tone(1.44)),(.8,tone(2.1))]))
        rough_socket(affine(scuff,.93,rough-.466,True))
        bump(scuff,.2,.0012)
        return
    if name in ('red','warning','fade','ivory','enamel','vermilion'):
        if name=='enamel':
            p.inputs['Coat Weight'].default_value=.21
            p.inputs['Coat Roughness'].default_value=.196
        # Photo-bleached vinyl, salt pocks and isolated losses to substrate.
        cloud=noise(9.3,3.8)
        fleck=noise(117,2.8)
        wear=noise(1,3.8,anisotropic(69,14))
        shade=ramp(cloud,[(.2,tone(.41)),(.47,tone(.93)),(.65,tone(1.18)),(.82,(.79,.723,.523))])
        abrasion=add(affine(fleck,.45,0),affine(wear,.55,0))
        mask=affine(abrasion,34,-20.45 if name=='fade' else -21.85,True)
        color_socket(blend(mask,shade,(.168,.107,.064) if name!='red' else (.51,.393,.271)))
        rough_socket(affine(fleck,1.15,rough-.527,True))
        bump(add(fleck,affine(mask,.46,0)),.33,.0021)
        return
    # Dipped steel, machined hardware and flaking repairs.
    mill=name in ('tin','nickel','copper','dipped')
    paint=name in ('slate','primer','olive','earth')
    fleck=noise(75 if mill else 49,3.2)
    grain=noise(8.5,4.1)
    scum=add(affine(fleck,.61,0),affine(grain,.39,0))
    luma=add(affine(scum,1.43,-.327),affine(island,.236,0))
    flat=ramp(luma,[(.2,tone(.39)),(.47,tone(.91)),(.642,tone(1.19)),(.77,tone(1.76))])
    if name=='old_dip':
        # Rust leaches from the original mill scale along vertical score marks.
        stripes=noise(1.,2.55,anisotropic(43,3.1))
        stain=affine(add(affine(stripes,.8,0),affine(grain,.24,0)),9.5,-5.43,True)
        flat=blend(stain,flat,(.149,.064,.025))
    if name not in ('oxide','bloom'):
        scale=-20.7 if paint else (-23.5 if mill else -21.55)
        mask=affine(scum,35,scale,True)
        exposed=ramp(grain,[(.36,(.26,.268,.262)),(.54,(.365,.203,.095)),(.62,(.17,.047,.017)),(.68,(.092,.039,.023))])
        flat=blend(mask,flat,exposed)
        metallic=p.inputs['Metallic'].default_value
        L.new(affine(mask,.12-metallic,metallic),p.inputs['Metallic'])
    color_socket(flat)
    rough_socket(affine(scum,1.36,rough-.642,True))
    bump(fleck,.32,.0014 if mill else .0031)


def circ(n,ang=0):
    return [(cos(ang+tau*i/n),sin(ang+tau*i/n)) for i in range(n)]

def section(w,h,b=0):
    w,h=w*.5,h*.5
    if not b: return [(-w,-h),(w,-h),(w,h),(-w,h)]
    b=min(w*.95,h*.95,b)
    return [(-w+b,-h),(w-b,-h),(w,-h+b),(w,h-b),(w-b,h),(-w+b,h),(-w,h-b),(-w,-h+b)]

class Batch:
    def __init__(self,name):
        self.name='MAST_'+name
        self.v=[]; self.f=[]; self.slots={}; self.mat=[]; self.smooth=[]
    def face(self,m,idx,s=False):
        self.mat.append(self.slots.setdefault(m,len(self.slots)))
        self.f.append(idx); self.smooth.append(s)
    def loft(self,rings,m,s=False,caps=True):
        a=len(self.v)
        n=len(rings[0])
        if caps: self.face(m,tuple(reversed(range(a,a+n))))
        for k,ring in enumerate(rings):
            self.v.extend(ring)
            if k:
                for i in range(n):
                    j=(i+1)%n
                    self.face(m,(a+i,a+j,a+j+n,a+i+n),s)
                a+=n
        if caps: self.face(m,tuple(range(a,a+n)))
    def prism(self,a,b,profile,m,hint=X):
        d=unit(b-a)
        u=perp(d,hint if abs(d.dot(hint))<.999 else Y)
        v=d.cross(u)
        self.loft([[o+u*x+v*y for x,y in profile] for o in (a,b)],m)
    def box(self,o,size,m,u=X,v=Y,b=0):
        h=u.cross(v)*(size[2]*.5)
        self.prism(o-h,o+h,section(*size[:2],b),m,u)
    def bar(self,a,b,w,h,m,hint=X,bevel=0):
        self.prism(a,b,section(w,h,bevel),m,hint)
    def cyl(self,a,b,r,m,n=10,s=True,ang=0):
        d=unit(b-a)
        u=perp(d,X if abs(d.x)<.98 else Y)
        v=d.cross(u)
        rim=[(u*x+v*y)*r for x,y in circ(n,ang)]
        self.loft([[o+p for p in rim] for o in (a,b)],m,s)
    def pin(self,o,d,r,l,m,n=10,s=True,ang=0):
        self.cyl(o-d*(l*.5),o+d*(l*.5),r,m,n,s,ang)
    def bolt(self,o,d,r=.016,head='tin',washer='iron'):
        if washer: self.cyl(o-d*.002,o+d*.004,r*1.38,washer,9,False)
        self.cyl(o+d*(.003 if washer else -.0015),o+d*r*.98,r,head,6,False,U(0,1))
    def tube(self,pts,r,m,n=8,hint=X,s=True,caps=True):
        rs=r if isinstance(r,(list,tuple)) else [r]*len(pts)
        rings=[]; u=hint; c=circ(n)
        for i,p in enumerate(pts):
            d=unit(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)])
            u=perp(d,u if abs(u.dot(d))<.999 else (Z if abs(d.z)<.98 else Y))
            v=d.cross(u)
            rings.append([p+(u*x+v*y)*rs[i] for x,y in c])
        self.loft(rings,m,s,caps)
    def finish(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.slots: mesh.materials.append(mats[m])
        mesh.polygons.foreach_set('material_index',self.mat)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        rest=mesh.attributes.new('MAST_rest','FLOAT_VECTOR','POINT')
        rest.data.foreach_set('vector',[x for p in self.v for x in p])
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        collection.objects.link(ob)
        return ob

def spline(pts,sub=5):
    """Interpolating Hermite segments with chord-length tangent scaling."""
    out=[]
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        v=unit(b-pts[max(0,i-1)])*(b-a).length
        w=unit(pts[min(i+2,len(pts)-1)]-a)*(b-a).length
        for j in range(sub):
            t=j/sub
            out.append(a*(1-3*t*t+2*t**3)+b*(3*t*t-2*t**3)+v*(t-2*t*t+t**3)+w*(t**3-t*t))
    return out+[pts[-1]]

def footings():
    g=Batch('grouted_bases')
    for i in range(N_LEGS):
        o=leg(i,LOW)
        g.box(o-Z*.334,(.58,.58,.56),'foot',b=.035)
        g.box(o-Z*.052,(.455,.455,.034),'grout',b=.012)
        g.box(o-Z*.017,(.396,.396,.039),'iron',b=.023)
        for k in DIRS:
            w=Z.cross(k)
            g.bolt(o+k*.15+w*.15,Z,.028,'nickel')
            g.pin(o+k*.15+w*.15+Z*.035,Z,.014,.041,'oxide',8)
            g.bar(o+k*.141+Z*.013,o+k*.048+Z*.176,.016,.046,'zinc',w)
        g.pin(o+Z*.051,Z,.076,.096,'iron',16)
        d=unit(o-centre(LOW))
        g.tube(spline([o+d*.046+Z*.263,o+d*.157+Z*.214,o+d*.341-Z*.019,o+d*.349-Z*.43]),.012,'earth')
        g.pin(o+d*.068+Z*.26,d,.022,.024,'copper')
    g.finish()

# ---- Weldments -------------------------------------------------------------
def brown_run(g,p,n,length,width,mat='oxide'):
    """Run-off follows gravity. Break stream into an upper bloom and a taper."""
    u=Z.cross(n)
    levels=[]
    walk=U(-.45,.45)
    for i in range(7):
        t=i/6
        v=p-Z*(t*length)+u*(t*walk*width+.003*sin(t*9))
        h=width*(1-t*.94)*U(.54,1.23)
        levels.append([v+u*(x*h)+n*y for x,y in section(1,.0024)])
    # u cross n points downward.
    g.loft(levels,mat)

def tie_plates(g,i,j,o,k,n,u):
    sign=1-2*k
    skew=(i,j,k) in SKEWED
    tilt=(U(.064,.118)*(-1 if i%2 else 1)) if skew else U(-.017,.017)
    dx=unit(u+Z*tilt)
    dz=n.cross(dx)
    d=dx*sign
    # Haunched six millimetre connection tab on the back of a hot-dipped cover plate.
    m='olive' if (j+i)%5==0 else ('slate' if j%3 else 'zinc')
    zmax=.033 if j==N_BAYS-1 else U(.088,.113)
    depth=U(.139,.164)
    profile=[(-.051,-depth+.009),(-.042,-depth),(.073,-depth),
             (.158,-.052),(.158,.041 if zmax>.06 else .013),
             (.128,zmax),(-.033,zmax),(-.051,zmax-.018)]
    if sign<0: profile=profile[::-1]
    for rear in (True,False):
        start,end,mat=(-.066,-.049,'iron') if rear else (.05,.069,m)
        g.loft([[o+n*h+d*x+dz*z for x,z in profile] for h in (start,end)],mat)
    g.box(o+d*.104,(.09,.117,.055),'iron',dx,n,.003)
    g.pin(o+n*.036-d*.012,n,.046,.059,'slate',9)
    for m,(x,z) in enumerate(((-.012,zmax-.037),(-.013,-.096),(.115,-.008),(.053,-.09))):
        q=o+d*x+dz*z+n*.069
        old=((i*19+j*2+k+m*5)%9==0)
        g.bolt(q,n,.017 if m!=2 else .019,'iron' if old else 'tin','oxide' if old else 'nickel')
        if m==0 and i in (0,3):
            brown_run(g,q+n*.0004,n,.133,.035,'oxide' if j%2 else 'primer')
        if m==3 and (i==0 or (i==3 and (j+k)%2==0)):
            # Run from the exposed nut, then down over the toe of the cover.
            state=R.getstate()
            chip(g,q+n*.0007,dx,dz,U(.021,.034),U(.018,.028),'oxide',.0017)
            brown_run(g,q+n*.0016,n,U(.045,.072),.027,'bloom')
            R.setstate(state)
        if m==3 and i==0:
            g.pin(q+n*.02,n,.009,.014,'oxide',7)
    if j in (1,2,4,7,9) or i==0:
        # Unused pilot hole with a rolled lip.
        q=o+d*.049+dz*(zmax-.029)+n*.069
        g.pin(q,n,.013,.004,'nickel',10)
        g.pin(q+n*.002,n,.009,.002,'pitch',10)

def splice_patch(g,i,j,o,r):
    if (i,j) not in PATCHES: return
    # Dissimilar post repair sleeves held by two split collars.
    t=PATCHES.index((i,j))
    n=DIRS[i]
    u=Z.cross(n)
    h=(.36,.218,.314,.261)[t]
    m=('primer','olive','tin','primer')[t]
    g.pin(o,Z,r+.017,h,m,15)
    for sign in (-1,1):
        p=o+Z*(sign*(h*.5-.032))
        g.pin(p,Z,r+.023,.033,'iron',14)
        g.box(p+n*(r+.019),(.12,.02,.043),'nickel',u,n,.003)
        for k in (-1,1):
            g.bolt(p+n*(r+.029)+u*(k*.033),n,.011,'iron',None)
    g.pin(o+Z*(.047 if t!=1 else .019),Z,r+.018,.018,'ivory',15)

def web_joint(g,i,j,lo,hi,n,u):
    # Centre ferrule joining the two back-to-back angle sections.
    za=base.mast_half(lo)
    zb=base.mast_half(hi)
    z=lo+STEP*za/(za+zb)
    p=centre(z)+n*base.mast_half(z)
    g.pin(p,n,.025,.109,'iron',9)
    g.box(p+n*.063,(.073,.008,.067),'nickel',u,n,.002)
    g.bolt(p+n*.066,n,.014,'tin','oxide' if (j+i)%3==1 else 'iron')
    if i in (0,3):
        g.bolt(p-n*.058,-n,.015,'iron',None)
        g.pin(p+n*.082,n,.008,.017,'oxide',6)

def steelwork():
    for i in range(N_LEGS):
        g=Batch('bay_face_%d'%i)
        n=DIRS[i]; u=Z.cross(n)
        for j in range(N_BAYS):
            a=LOW+STEP*j; b=a+STEP
            p,q,up,uq=leg(i,a),leg(i+1,a),leg(i,b),leg(i+1,b)
            r=.061-.0019*j
            g.cyl(p,up,r,'old_dip' if (2*j+i)%5==1 else ('zinc' if (i+j)%3 else 'slate'),14)
            axis=unit(up-p)
            g.pin(up-Z*.018,axis,r+.012,.064,'iron',14)
            if j in (1,3,6,8):
                for h in (-.185,-.21):
                    g.pin(up+axis*h,axis,r+.012,.013,'nickel',14)
            splice_patch(g,i,j,p.lerp(up,.562),r)
            if i==0 and j==1:
                # Dropped channel for the incoming tray. Joined at compound mitres.
                path=[up,up+u*.043,up+u*.108-Z*.296,up+u*.647-Z*.296,up+u*.797,uq]
                for elbow in path[1:-1]:
                    g.pin(elbow,n,.037,.068,'slate',10)
                    g.bolt(elbow+n*.033,n,.015,'tin')
            else:
                path=[up,uq]
            for l,h in zip(path,path[1:]):
                g.bar(l,h,.059,.068,'old_dip' if (j+3*i)%5==2 else 'zinc',n,.004)
                g.bar(l+n*.03-Z*.023,h+n*.03-Z*.023,.008,.014,'iron',n,.002)
            for k,(l,h) in enumerate(((p,uq),(q,up))):
                normal=n*(1-k*2)
                v=unit(h-l)
                origin=l+normal*.041+v*.042
                end=h+normal*.041-v*.042
                finish='iron' if k else 'zinc'
                if (j+i*3+k*2)%5==1: finish='old_dip'
                if (i,j,k) in ((0,1,0),(0,4,1)): finish='dipped'
                g.prism(origin,end,[(-.021,-.021),(.02,-.021),(.022,-.019),(.022,.021),
                                    (.016,.021),(.016,-.012),(.013,-.015),(-.021,-.015)],finish,normal)
            web_joint(g,i,j,a,b,n,u)
            for k,o in enumerate((up,uq)):
                tie_plates(g,i,j,o,k,n,u)
            if j==0:
                for k,o in enumerate((p,q)):
                    g.box(o+n*.061+u*((1-2*k)*.046)+Z*.087,(.183,.019,.148),'iron',u,n,.006)
                    for h in (.035,.112):
                        g.bolt(o+n*.072+u*((1-2*k)*.019)+Z*h,n,.02)
        g.finish()

# ---- Climbing gear, behind the receiver brackets ----------------------------
def rear(z):
    return centre(z)+Y*(base.mast_half(z)+.225)

def rail_hardware(g,o,index):
    # Two-part riser bracket, lock screw and channel rail.
    g.box(o+Y*.02,(.097,.042,.045),'slate',b=.005)
    g.box(o+Y*.039,(.102,.009,.043),'iron',b=.002)
    for sign in (-1,1):
        g.bolt(o+X*(sign*.036)+Y*.044,Y,.010,'tin',None)
    if index==0:
        q=o+Y*.069-Z*.06
        g.box(q,(.067,.061,.139),'warning',b=.007)
        g.pin(q+Y*.027,X,.022,.083,'iron',10)
        points=[q+X*(.029*cos(pi*j/9))+Y*(.088+.043*sin(pi*j/9)) for j in range(10)]
        g.tube([q+X*.027]+points+[q-X*.027],.008,'nickel',7,Z)

def cage(g):
    for j in range(N_HOOPS):
        o=rear(2.69+j*1.061)
        path=[o-X*.216,o-X*.338+Y*.094]+[o+Y*(.345+.356*sin(pi*i/14))-X*.356*cos(pi*i/14) for i in range(15)]+[o+X*.338+Y*.094,o+X*.216]
        g.tube(path,.015,'zinc',7,Z)
        for side in (-1,1):
            p=o+X*side*.234
            g.box(p,(.034,.057,.078),'iron',b=.004)
            g.bolt(p+X*(side*.016),side*X,.014,'zinc',None)
        if j%2==1:
            deposit(g,path[6]+Z*.009,path[10]+Z*.009-Y*.001,.036,.026,ns=7)
    for k in range(5):
        p=Y*(.345+.356*sin(pi*k/4))-X*.356*cos(pi*k/4)
        points=[]
        for j in range(N_HOOPS):
            o=rear(2.69+j*1.061)+p
            if (k,j) in ((0,3),(3,4)):
                points.extend([o-Z*.531+X*(.088 if k else -.092)+Y*.049,o-Z*.256+Y*.041])
            points.append(o)
        g.tube(points,.012,'iron',6)

def landing(g,j):
    o=rear(LOW+STEP*j)
    for i in range(13):
        g.box(o+X*(.237+i*.024)+Y*.214,(.009,.45,.026),'zinc')
    for t in (0,.42):
        g.box(o+Y*t+X*.371,(.343,.035,.047),'iron')
        for k in (0,1):
            g.bar(o+Y*t+X*(.25+.245*k),o-Z*.316+X*.212,.031,.029,'slate')
    for k in range(6):
        g.box(o+X*.382+Y*(.059+.06*k),(.313,.008,.009),'iron')
    g.box(o+X*.538+Z*.026+Y*.213,(.014,.466,.093),'olive')
    for off in (.022,.417):
        g.pin(o+X*.529+Y*off+Z*.403,Z,.018,.82,'zinc',8)
    g.pin(o+X*.529+Y*.222+Z*.796,Y,.018,.43,'zinc',9)
    deposit(g,o+X*.512+Y*.023+Z*.058,o+X*.512+Y*.411+Z*.058,.088,.061,ns=9)
    deposit(g,o+X*.529+Y*.017+Z*.806,o+X*.529+Y*.42+Z*.806,.049,.028,ns=9)

def ladder():
    g=Batch('fall_arrest_ladder')
    g.bar(leg(2,LOW),leg(3,LOW),.072,.075,'iron',Y,.004)
    for side in (-1,1):
        g.bar(rear(LOW)+X*(.213*side),rear(HIGH)+X*(.213*side),.042,.061,'iron',X,.004)
        for j in range(N_BAYS):
            o=rear(LOW+STEP*j)+X*(.213*side)
            if (j,side) in MISSING_TIES:
                # Abandoned lugs remain on the rail.
                g.box(o-Y*.035,(.059,.012,.084),'oxide',b=.004)
                for h in (-.025,.025):
                    g.pin(o-Y*.043+Z*h,Y,.009,.008,'pitch',8)
                continue
            g.bar(o,o-Y*.242,.039,.047,'zinc',X)
            g.bolt(o+Y*.03,Y,.012,'zinc',None)
    for i in range(N_RUNGS):
        o=rear(LOW+.185+i*.304)
        if i in NOTCHES:
            p=U(-.105,.112)
            g.tube([o+X*x for x in (-.244,p-.025,p-.009,p+.007,p+.017,.244)],
                   [.016,.016,.010,.012,.016,.016],'nickel',8,Z)
            g.pin(o+X*p,X,.012,.014,'oxide',8)
        else:
            g.pin(o,X,.016,.488,'zinc',9)
        for k in (-1,1):
            g.pin(o+X*(k*.244),X,.021,.013,'iron',8)
        if i%3==0 or i==N_RUNGS-1: rail_hardware(g,o,i)
    g.bar(rear(LOW)+Y*.05,rear(HIGH)+Y*.05,.033,.029,'tin')
    g.bar(rear(LOW)+Y*.066,rear(HIGH)+Y*.066,.014,.005,'pitch')
    cage(g)
    for j in LANDINGS:landing(g,j)
    g.finish()

def trunk(i,z):
    x=base.MAST_PORTS[i][0]-C.x
    return centre(z)+X*(x+.033*(z-2.7))-Y*(base.mast_half(z)-.257)

def elbow_radius(i):
    return {0:.232,3:.211,7:.245}.get(i,.256)

def feeders():
    g=Batch('transmission_lines')
    for i,port in enumerate(base.MAST_PORTS):
        p=V(port)
        z=p.z+.294
        end=trunk(i,z)
        radius=elbow_radius(i)
        start=V((p.x,end.y-radius,p.z))
        path=[p]+[start+Y*(radius*sin(a))+Z*(.294*(1-cos(a))) for a in [pi*j/20 for j in range(11)]]
        path.append(trunk(i,z+.14))
        if i in (0,3,7):
            # Ease back to each saddle, leaving slack in the unclipped
            # centres. Skip intervals with a tap or a taped splice.
            for j in range(8):
                za=2.89+j*.456
                path.append(trunk(i,za))
                if (i,j) in ((0,1),(7,4)): continue
                bow=.034+.019*cos(i*13+j*3.39)
                for t in (.21,.5,.79):
                    path.append(trunk(i,za+t*.456)-Y*(bow*sin(pi*t)**2))
            path.append(trunk(i,za+.456))
        path.append(trunk(i,HIGH-.054))
        g.tube(path,base.FEED_D*.5,'pitch' if i%3 else 'rubber')
    for j in range(N_SADDLES):
        z=2.89+j*.456
        o=(trunk(0,z)+trunk(N_FEEDS-1,z))*.5
        g.box(o+Y*.034,(.354,.037,.047),'slate')
        g.box(o-Y*.023-X*(.042 if j in BROKEN else 0),(.242 if j in BROKEN else .328,.026,.038),'tin')
        saddle_hardware(g,j,z,o)
        g.bar(o+Y*.028,leg(0,z),.034,.037,'iron',Z)
    g.finish()

# ----- Terminal hardware -----------------------------------------------------
def shackle_pin(g,o,u,span,r,front):
    g.pin(o,u,r,span,'iron',12)
    for k in (-1,1):
        q=o+u*(k*span*.45)
        g.bolt(q,u*k,r*1.35,'nickel','tin')
        if front and k==1:
            g.pin(q+u*(r*.66),u,.014,.029,'oxide',9)
            g.pin(q+u*(r*1.1),Z,.003,.059,'tin',6)
            g.cyl(q+u*(r*1.1)-Z*.011,q+u*(r*1.56)-Z*.032,.002,'tin',6)

def strand_clip(g,p,d,u,v,front=False):
    """Cast saddle on the live part. Forged bow goes over the tail."""
    g.box(p-u*.022,(.068,.033,.023),'zinc',v,d,.005)
    g.box(p-u*.011,(.049,.044,.014),'nickel',v,d,.005)
    bow=[p-u*.052-v*.021,p+u*.025-v*.021]
    bow+=[p+u*(.026+.017*sin(t*pi/8))-v*(.021*cos(t*pi/8)) for t in range(1,9)]
    bow+=[p-u*.052+v*.021]
    g.tube(bow,.0048,'tin',7,d)
    for side in (-1,1):
        o=p-u*.037+v*(.021*side)
        g.bolt(o,-u,.010,'nickel' if side==1 else 'iron',None)
        if front: g.pin(o-u*.011,u,.005,.019,'oxide',7)

def thimble(g,p,d,u,v,front=False):
    # Axis D runs from clevis pin to long span.
    for side in (-1,1):
        rib=[p+u*(.035*cos(t*pi/14))-d*(.035*sin(t*pi/14))+v*(.009*side) for t in range(15)]
        rib=[p+u*.014+d*.114+v*(.009*side)]+rib+[p-u*.015+d*.114+v*(.009*side)]
        g.tube(rib,.008,'tin',6,v)
    shackle_pin(g,p,v,.114,.022,front)
    path=[p+u*(.048*cos(t*pi/16))-d*(.048*sin(t*pi/16)) for t in range(17)]
    path=[p+u*.027+d*.159,p+u*.029+d*.098,p+u*.042+d*.034]+path+[p-u*.041+d*.04,p-u*.011+d*.09,p+d*.123,p+d*.146]
    g.tube(path,.012,'nickel',10,v)

def ropes_end(g,a,d,u,v,span,i):
    front=(i==0)
    for is_high in (False,True):
        s=-1 if is_high else 1
        o=a+d*span if is_high else a
        w=d*s
        h=.121 if is_high else .786
        p=o+w*h
        thimble(g,p,w,u,v*s,front)
        if front and not is_high:wire_tail(g,p,u,v,d)
        g.cyl(p+w*.144,o+w*(.517 if is_high else 1.253),.012,'nickel',10)
        end=o+w*(.476 if is_high else 1.203)+u*.027
        g.cyl(p+w*.146+u*.027,end,.012,'zinc',10)
        for j in range(3 if not is_high else 2):
            q=p+w*(.177+.079*j)
            strand_clip(g,q,w,u,v*s,front)
        g.pin(end-w*.021,w,.0139,.036,'tape',10)
        g.pin(end-w*.007,w,.0145,.007,'red' if front else 'ivory',10)
        if front:
            for k in range(6):
                tip=end+(u*cos(tau*k/6)+v*sin(tau*k/6))*.007
                g.cyl(tip,tip+w*U(.015,.041)+u*U(.002,.015),.0026,'tin',5)
        if is_high:
            g.pin(o,Z,.084,.155,'iron',14)
            for dz in (-.062,.062):
                g.pin(o+Z*dz,Z,.088,.025,'zinc',14)
            for side in (-1,1):
                g.bar(o+v*(side*.04),p+v*(side*.04),.027,.082,'olive',v,.004)
                g.pin(p+v*.04*side,v,.041,.028,'olive',12)

def tensioner(g,a,d,u,v,i):
    # Jaw-to-jaw open-body turnbuckle. Lower jaw is cross-pinned through
    # the deck ear. The other is rotated 90 degrees to expose the thimble.
    front=(i==0)
    shackle_pin(g,a,u,.174,.027,front)
    for k in (-1,1):
        q=a+u*(k*.042)
        g.pin(q,u,.055,.029,'slate',16)
        g.bar(q,q+d*.156-u*k*.022,.029,.085,'slate',u,.005)
        p=a+d*.786+v*k*.041
        g.pin(p,v,.041,.021,'iron',14)
        g.bar(p,p-d*.106-v*k*.022,.021,.068,'iron',v,.004)
    for t,s in ((.139,1),(.706,-1)):
        o=a+d*t
        g.pin(o,d,.045,.055,'iron',11)
        g.cyl(o,o+d*(s*.202),.021,'nickel',14)
        if front:
            # Shallow turned witness rings mark the two exposed tension screws.
            for k in range(16):
                g.pin(o+d*(s*(.032+.0062*k)),d,.0228,.0028,'tin' if k%4 else 'oxide',14)
        g.pin(o+d*(s*.095),d,.037,.036,'zinc',6,False,.31)
        g.pin(o+d*(s*.119),d,.041,.012,'oxide',14)
        g.pin(o+d*(s*.156),d,.052,.061,'slate',10,False,.16)
    for sign in (-1,1):
        path=[a+d*h+u*sign*r for h,r in ((.28,.032),(.332,.058),(.526,.058),(.574,.031))]
        for p,q in zip(path,path[1:]):
            g.bar(p,q,.024,.047,'zinc' if sign>0 else 'iron',u,.0035)
        if front:
            g.bar(path[1]+v*.023,path[2]+v*.023,.016,.003,'primer' if sign<0 else 'nickel',u)
    # Wire seal through body and jaw, returning doubled, with crimp.
    pts=[a+d*.15-u*.032+v*.025,a+d*.316-u*.055+v*.029,
         a+d*.371-u*.062+v*.027,a+d*.447+u*.072+v*.018,
         a+d*.52+u*.063-v*.023,a+d*.679+v*.025]
    g.tube(spline(pts,3),.0039,'copper',6,u)
    g.pin(pts[2],d,.011,.025,'tin',8)

def form_skin(g,layers,ng):
    # A sealer course still visible below tide mark. Skin follows the chips
    # and the casting instead of a parallel plane through high spots.
    n=ng*4
    def pt(j,t):
        return layers[int(t)][j%n].lerp(layers[int(t)+1][j%n],t-int(t))
    def shell(j,t,dist):
        dir=unit((pt(j+1,t)-pt(j-1,t)).cross(Z))
        return pt(j,t)+dir*dist
    core=[]
    for i in range(n+1):
        high=3.16+.218*sin(i*.5)+.16*cos(i*1.61)+U(-.21,.21)
        low=1.18
        core.append([shell(i,low,-.003),shell(i,low,.002),shell(i,high,.002),shell(i,high,-.003)])
    g.loft(core,'pitch',False,False)
    # The old work-zone stripes wrap onto the fractured front panel.
    # Sample each strip from the same draft as the concrete face itself.
    rng=random.Random(SEED+700)
    for number,mid in enumerate((2.85,5.32,18.30,20.83)):
        ribs=[]
        for row in range(12):
            t=5.1+row*.713
            x=mid+.112*(row-6)
            def point(j):
                k=int(j)
                return shell(k,t,.0032).lerp(shell(k+1,t,.0032),j-k)
            a=point(x-.79+rng.uniform(-.17,.16))
            b=point(x+.79+rng.uniform(-.13,.18))
            ribs.append([a,b,b+Z.cross(unit(b-a))*.007,a+Z.cross(unit(b-a))*.007])
        g.loft(ribs[:4],'primer')
        g.loft(ribs[3:],'warning' if number in (0,3) else 'fade')
        for row in (4,6,8,10):
            p=ribs[row][0].lerp(ribs[row][1],rng.uniform(.08,.92))
            g.bar(p-Z*.004,p+Z*rng.uniform(.002,.018)+unit(b-a)*.003,rng.uniform(.005,.019),.004,
                  'foot' if row in (8,10) else 'grout',unit(b-a))
    # Partial yellow diagonals, worn down to primer at the bottom and feathered at the edges.
    for i in (ng+5,ng+12):
        strokes=[]
        for j in range(17):
            t=3.25+j*.556
            normal=unit((pt(i+1,t)-pt(i-1,t)).cross(Z))
            def edge(index):
                k=int(index)
                return shell(k,t,.0024).lerp(shell(k+1,t,.0024),index-k)
            a=edge(i+.35*j+U(-.181,.153))
            b=edge(i+.35*j+2.78+U(-.254,.22))
            strokes.append([a-normal*.0045,b-normal*.0045,b,a])
        g.loft(strokes[:6],'primer')
        g.loft(strokes[5:],'fade')
        for j in (7,13):
            line=strokes[j]
            a=line[2].lerp(line[3],U(.12,.8))
            b=a+Z*U(.009,.028)
            g.bar(a,b,U(.01,.025),.003,'grout',unit(line[2]-line[3]))
    for j in range(3):
        k=1.8+j*5.1
        # Small shrinkage cracks have forks near the weathered top edge.
        origin=int(k)+5
        def crack(x,t):
            h=int(x)
            return shell(h,t,.0009).lerp(shell(h+1,t,.0009),x-h)
        x=origin
        path=[]
        for r in range(11):
            x+=U(-.6,.56)
            path.append(crack(x,13.44-r*.648))
        g.tube(path,[.0034-.00025*r for r in range(11)],'grout',5,X)
        g.tube([path[3],path[3]+unit(path[8]-path[3])*.031,path[7]],.0015,'grout',4,X)

def chipped_plaque(g,o,u,v):
    n=u.cross(v)
    for s in (-1,1):
        q=o+u*(.122*s)
        g.pin(q+n*.017,n,.005,.012,'oxide',6)
        brown_run(g,q+n*.0076,n,.044,.008)
    for j in range(23):
        h=U(-.116,.116)
        p=o+u*h+v*(R.choice((-.064,.064)))+n*.0075
        side=u*U(.002,.012)
        g.bar(p-side,p+side+v*U(-.003,.003),U(.0017,.0055),.0018,
              R.choice(('grout','iron','oxide')),v)

def lifting_loops(g,top,u,q,w):
    # One intact rebar bale and one cut stump cast in each side of the plate.
    for s in (-1,1):
        p=top+u*(.287*s)
        if s==1:
            path=[p-q*.081-w*.025,p-q*.081+w*.091,
                  p-q*.054+w*.134,p+w*.142,p+q*.055+w*.129,
                  p+q*.077+w*.094,p+q*.077-w*.021]
            bale=spline(path,4)
            g.tube(bale,.0125,'oxide',10,u)
            for j in range(4,21):
                axis=unit(bale[j+1]-bale[j-1])
                g.pin(bale[j],axis,.014,.0045,'nickel' if j%4==0 else 'iron',8)
            deposit(g,bale[9]+w*.007,bale[15]+w*.007,.033,.026,w,ns=8)
        else:
            for k in (-1,1):
                g.pin(p+q*k*.084+w*.039,w,.018,.145,'oxide',10)
                g.pin(p+q*k*.084+w*.112,w,.014,.005,'nickel',10)

def corroded_sockets(g,top,u,l):
    for k in (-1,1):
        start=top+u*(.238*k)-l*.404-Z*.134
        normal=unit(-l+Z*.088)
        q=start+normal*.009
        g.pin(q,normal,.029,.011,'oxide',12,False)
        g.pin(q+normal*.006,normal,.021,.003,'iron',12,False)
        g.pin(q+normal*.008,normal,.013,.003,'pitch',10)
        # Dried run-off from the rusty recess, following the mould draft.
        for j in range(3):
            at=top+u*(.238*k+U(-.017,.017))-l*.403-Z*.131
            rings=[]
            for t in range(11):
                centre=at-(Z+l*.088)*(t*.016)+u*(sin(t+j)*.003)
                width=(1-t/11)*U(.006,.019)
                rings.append([centre+u*(width*x)-l*y for x,y in section(1,.008)])
            g.loft(rings,'oxide' if j==0 else 'grout')
    # Round cross-section of reinforcing rod exposed by a corner spall.
    p=top+u*.325-l*.349-Z*.105
    g.pin(p,Z,.009,.173,'oxide',9)
    for j in range(9):
        g.pin(p+Z*(j-4)*.015,unit(Z+u*.26),.011,.004,'iron',7)

def pin_retainer(g,a,d,u,v):
    # Captive clevis chain, wired through the split pin so it can't be lost.
    centre=a+u*.113
    g.pin(centre,u,.012,.035,'tin',8)
    p=centre+v*.007-Z*.021
    target=a+u*.049+d*.095+v*.046
    pts=spline([p,p+u*.046-Z*.033+v*.011,p+u*.081+Z*.011+v*.017,
                p+u*.019+Z*.077+v*.014,target],6)
    for j in range(1,len(pts)-1,2):
        o=pts[j]
        axis=unit(pts[j+1]-pts[j-1])
        span=perp(axis,v if j%4==1 else u+Z*.415)
        length=max((pts[j+1]-pts[j-1]).length*.5,.01)
        path=[o+axis*(x*(length+.004))+span*(.009*y) for x,y in circ(12)]
        g.tube(path+path[:1],.003,'nickel' if j%3 else 'oxide',6,unit(axis.cross(span)),True,False)
    g.bolt(a+u*.043+d*.096+v*.039,v,.011,'iron')

def inspection_seal(a,d,u,v):
    # Crimped torque witness, riveted and punched. Flutters around the seal wire.
    o=a+d*.40+u*.068+v*.012
    g=Batch('seal_link')
    bend=o+u*.019+v*.021
    pts=[o-u*.014,o-d*.042+u*.009,bend,o+d*.024,o+d*.035-u*.014]
    g.tube(spline(pts,4),.0035,'nickel',6,Z)
    g.pin(bend,u,.009,.021,'copper',9)
    g.finish()
    seal=Batch('tension_test')
    down=-Z
    plane=perp(down,u)
    n=plane.cross(Z)
    q=bend+plane*.056+down*.064
    seal.box(q,(.118,.126,.003),'earth',plane,Z,.018)
    seal.box(q+n*.002,(.112,.12,.002),'enamel',plane,Z,.016)
    seal.box(q+n*.0033+Z*.043,(.075,.021,.001),'vermilion',plane,Z)
    lettering(seal,q+n*.00375+Z*.004,plane,Z,'24',.043,'pitch')
    seal.box(q+n*.0034-Z*.024,(.092,.004,.0012),'oxide',plane,Z)
    for k in range(4):
        p=q+n*.0033+plane*(k-1.5)*.021-Z*.041
        seal.pin(p,n,.006,.002,'pitch' if k!=3 else 'tin',9)
    seal.pin(bend+plane*.012+down*.013,n,.011,.013,'copper',10)
    seal.pin(bend+plane*.012+down*.013+n*.006,n,.006,.005,'pitch',9)
    verts=seal.v
    def pose(f):
        from mathutils import Quaternion
        twist=.13+.38*sin(.43*f)+.39*recoil(f-1)
        angle=.34+.34*sin(.312*f)+.54*recoil(f-3)
        rot=Quaternion(Y,-angle)@Quaternion(Z,twist)
        return [bend+rot@(p-bend) for p in verts]
    seal.v=pose(0)
    animate(seal,pose,2)

def concrete_core(g,top,u,l,i):
    """Splayed precast ballast. Carve seven impact spalls out of the mould edges."""
    w,h=.368,.391
    ng=24 if i==0 else 11
    ring=[]
    for j in range(4):
        corners=((-w,-h),(w,-h),(w,h),(-w,h))
        p,q=corners[j],corners[(j+1)%4]
        for t in range(ng):
            f=t/ng
            ring.append((p[0]*(1-f)+q[0]*f,p[1]*(1-f)+q[1]*f))
    chips=[(0,.047,.129,.103),(1,.171,.107,.083),(3,.021,.111,.116)] if i==0 else [(1,.032,.146,.122),(2,.211,.132,.091)]
    depths=[.649,.44,.345,.299,.271,.245,.217,.184,.153,.13,.099,.077,.049,.027,.018,0]
    layers=[]
    for z in depths:
        level=[]
        for j,(x,y) in enumerate(ring):
            corner=min(j%ng,ng-j%ng)/ng
            erosion=max(.024-.41*corner,0)
            lip=.016 if z==0 else 0
            for k,hole,r,hgt in chips:
                dist=min(abs(j-k*ng),4*ng-abs(j-k*ng))*.75/ng
                depth=1-dist/r-abs(z-hole)/hgt
                erosion+=max(0,depth)*U(.049,.105)
            loss=erosion*U(.85,1.16)+lip+U(-.002,.002)-max(z-.07,0)*.088
            xx=x*(1-loss/w)
            yy=y*(1-loss/h)
            level.append(top+u*xx+l*yy-Z*(z+yy*.162+U(-.002,.002)))
        layers.append(level)
    g.loft(layers,'foot')
    if i==0:
        form_skin(g,layers,ng)
        corroded_sockets(g,top,u,l)
    # Flush cast-in lifting sockets and a strip of bitumen below the old snow line.
    for k in (-1,1):
        q=top+u*(.238*k)-l*.397-Z*.134
        g.pin(q,l,.026,.028,'grout',12)
        g.pin(q-l*.014,l,.014,.006,'pitch',12)

def deadman(g,a,d,u,v,i):
    l=Z.cross(u)
    q=unit(l-Z*.162)
    w=u.cross(q)
    top=a-Z*.138
    first=len(g.v)
    concrete_core(g,top,u,l,i)
    anchor_snow(g,top,u,q,w,i)
    face=top-l*.421-Z*(.083 if not i else .142)
    face_up=unit(Z+l*.088)
    dx,dz=unit(u+face_up*.029),unit(face_up-u*.029)
    if i==0:
        # Renewed sign on the old backplate. Only the chipped red margin shows.
        g.box(face+l*.010,(.304,.169,.013),'vermilion',dx,dz,.016)
        g.box(face+l*.019,(.315,.174,.008),'iron',dx,dz,.015)
    tag(g,face,dx,dz,.273,.142,'ABC'[i]+base.SITE_NO,'enamel' if i==0 else 'ivory')
    for side in (-1,1):
        p=face+dx*.12*side
        g.cyl(p-dx.cross(face_up)*.041,p,.016,'iron',10)
    if i==0:
        chipped_plaque(g,face,dx,dz)
        lifting_loops(g,top,u,q,w)
        pin_retainer(g,a,d,u,v)
        inspection_seal(a,d,u,v)
    if i==2:
        # The north-west deadman has a narrower footing against the boundary.
        for k in range(first,len(g.v)):
            point=g.v[k]
            g.v[k]=V((a.x+(point.x-a.x)*.858,a.y+(point.y-a.y)*.858,point.z))
    g.box(top+w*.008,(.496,.374,.036),'grout',u,q,.027)
    g.box(top+w*.036,(.459,.346,.029),'iron',u,q,.019)
    g.box(top+w*.052,(.422,.312,.008),'primer',u,q,.015)
    for side in (-1,1):
        for j in (-1,1):
            o=top+u*(side*.17)+q*(j*.109)+w*.056
            g.bolt(o,w,.031,'nickel','iron')
            g.pin(o+w*.038,w,.016,.046,'oxide',10)
            g.pin(o+w*.056,w,.017,.006,'tin',10)
            if i==0:
                for k in range(3):
                    g.pin(o+w*(.035+k*.006),w,.017,.002,'zinc',10)
        g.bar(top+u*(.119*side)+w*.063,a-Z*.013,.019,.081,'slate',q,.003)
    g.pin(a,u,.076,.059,'iron',18)
    g.bar(a,top+w*.054,.059,.176,'iron',u,.004)
    # Fore and aft triangular foot webs.
    for side in (-1,1):
        g.bar(top+q*(.128*side)+w*.055,a+q*.042*side,.016,.047,'zinc',u,.003)

def stays():
    for i,(a,b) in enumerate(zip(base.GUYS,base.GUY_HEADS)):
        g=Batch('deadman_%d'%i)
        a,b=V(a),V(b)
        d=unit(b-a)
        u=unit(d.cross(Z))
        v=d.cross(u)
        # For the right-handed (u,v,d) basis, V points downhill.
        # Keep inspection marks and the seal on the exposed upper face.
        deadman(g,a,d,u,-v,i)
        tensioner(g,a,d,u,-v,i)
        ropes_end(g,a,d,u,v,(b-a).length,i)
        g.finish()
        guy_motion(i,a,b)

# Keyed absolute samples keep the motion deterministic even with random frame order.
# Store material coordinates with the mesh, so salt and tape wear move with the wire.
def animate(batch,sample,stride=2):
    ob=batch.finish()
    ob.shape_key_add(name="MAST_Rest")
    keys=ob.data.shape_keys
    keys.name=batch.name+'_motion'
    keys.use_relative=False
    samples=range(stride,base.FRAMES[-1]+stride,stride)
    keys.key_blocks[0].interpolation='KEY_LINEAR'
    for frame in samples:
        sk=ob.shape_key_add(name="MAST_f%03d"%frame,from_mix=False)
        sk.interpolation='KEY_LINEAR'
        sk.data.foreach_set('co',[x for v in sample(frame) for x in v])
    for t,val in [(0,0.),(samples[-1],float(sk.frame))]:
        keys.eval_time=val
        keys.keyframe_insert(data_path='eval_time',frame=t)
    for fc in keys.animation_data.action.fcurves:
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'
    return ob

def gust(f):
    return sum(w*exp(-((f-t)/width)**2) for t,w,width in zip(base.GUSTS,(.83,1.,.72),(7.2,6.2,5.1)))

def recoil(f):
    return gust(f)-.51*gust(f-11)+.18*gust(f-20)

def sleeve_details(g,a,d,u,v,j,start,stop):
    # Half-shell warning guard, held closed with hose clips. Lower end has
    # exposed black neoprene, upper end collects a lip of blown snow.
    for k,(s,sign) in enumerate(((start,-1),(stop,1))):
        o=a+d*s
        g.pin(o,d,.049,.014,'fade',24)
        g.pin(o+d*.006*sign,d,.039,.009,'rubber',24)
        g.pin(o+d*.011*sign,d,.021,.012,'iron',12)
        g.pin(o+d*.018*sign,d,.018,.009,'tape',12)
        p=o-d*(.024*sign)
        # Cast stainless worm-drive tang, pinch tab and captive head.
        r=unit(v*.68+u*(.72 if j else -.72))
        l=d.cross(r)
        g.box(p+r*.051,(.031,.029,.012),'nickel',l,d,.003)
        g.pin(p+r*.06,l,.0085,.039,'iron',10)
        g.bolt(p+r*.06+l*.017,l,.009,'tin',None)
        g.bar(p+r*.049-l*.013,p+r*.061-l*.049,.014,.0034,'tin',d)
        for ang in (.39,.72,1.02,1.31):
            normal=r*cos(ang)+l*sin(ang)
            g.box(p+normal*.053,(.004,.013,.0015),'iron',d.cross(normal),d)
    # Broken oblique bands of underprinted retroreflector. Draw them with
    # thickness and skip torn arcs, including the split on the lee side.
    for idx in range(2):
        base_s=start+.173+idx*.089
        for low,high in ((-.87,.31),(.33,.97)):
            rings=[]
            for k in range(23):
                angle=pi*(low+(high-low)*k/22)+j*.27
                r=v*cos(angle)+u*sin(angle)
                p=a+d*(base_s+.041*sin(angle)+U(-.001,.001))+r*.0483
                edge=.019*(1+U(-.15,.19))*(.72 if k in (0,22) else 1)
                # Wind around the span from the exposed side.
                rings.append([p+r*x+d*y for x,y in ((-.0015,-edge),(.0018,-edge),(.0018,edge),(-.0015,edge))])
            g.loft([list(reversed(row)) for row in rings],'pitch' if not (j==1 and idx==1) else 'primer',True)
    rngstate=R.getstate()
    # More recent clips are shiny, strapping on the upper sleeve has burs.
    r=unit(v*.81+u*(.57 if j else -.57))
    tang=d.cross(r)
    for index,h in enumerate((start+.036,stop-.048)):
        o=a+d*h
        g.pin(o,d,.0525,.018,'dipped' if index!=j else 'nickel',16)
        g.box(o+r*.052,(.041,.017,.017),'iron',tang,d,.003)
        g.pin(o+r*.063,tang,.011,.04,'dipped',8,False)
    # Broken seam of material, peeled away with the top layer of foil.
    for idx in range(2):
        r=unit(v*.66+u*(-.78 if idx==0 else .78))
        tang=d.cross(r)
        lo=start+.112+.105*idx+.044*j
        path=[]
        for k in range(6):
            edge=1-k/6
            p=a+d*(lo+k*.016)+r*(.048+.029*(k/5)**2)+tang*(.012*sin(6*k))
            path.append([p+tang*(x*.025*edge)+r*y for x,y in section(1,.003)])
        g.loft(path,'pitch' if idx else 'fade')
    # Windward scab on the flange. Exposed rusty joint, old white paint on edges.
    for k in range(13):
        theta=U(-.95,.78)
        r=v*cos(theta)+u*sin(theta)
        o=a+d*(start+U(.089,.466))+r*.049
        chip(g,o,d.cross(r),d,U(.003,.012),U(.004,.017),
             R.choice(('primer','iron','grout','ivory','iron')),.0017)
    R.setstate(rngstate)
    # Old zip tie just below the snap ferrule. Clip tail left to catch the ice.
    o=a+d*(start+.057)
    g.pin(o,d,.051,.009,'tape',20)
    g.box(o-u*.046+v*.016,(.018,.021,.016),'pitch',v,d,.002)
    g.bar(o-u*.048+v*.016,o-u*.112+v*.044-d*.022,.009,.0034,'rubber',d)
    z=unit(-u+v*.51)
    origin=a+z*.045
    deposit(g,origin+d*(start+.021),origin+d*(start+.144+.067*j),.029,.015,z,'rime',ns=10)
    deposit(g,origin+d*(stop-.176+.041*j),origin+d*(stop+.01),.021,.013,z,'snow',ns=9)
    if j:
        o=a+d*stop
        deposit(g,o-u*.036+d*.01,o+u*.024+d*.009,.061,.023,d,ns=9)
        g.bar(o+v*.033-d*.015,o+v*.021+d*.061,.014,.008,'tape',u)
    if j==0:
        # Peeling corner of field-replaced white reflector.
        p=a+d*(stop-.19)+u*.037+v*.032
        g.bar(p,p+u*.031+v*.006+d*.009,.034,.002,'ivory',d)

def wire_lay(g,path,u,v):
    """Six laid strands. Ease the profile into the simpler uphill cross-section.
    Only the near half of the south span projects wider than four pixels."""
    count=12*WIRE_TURNS
    trace=[]
    for j in range(count+1):
        t=j/count
        # Interpolate on the vibrating core so the wind crust never separates.
        step=6.72+t*23.12
        floor=int(step)
        point=path[floor].lerp(path[floor+1],step-floor)
        ring=[]
        for k in range(18):
            a=k*(tau/18)+t*tau*WIRE_TURNS
            r=(.01135 if k%3==0 else .0141)
            r*=.74+.26*min(1,j/5,(count-j)/21)
            ring.append(point+(u*cos(a)+v*sin(a))*r)
        trace.append(ring)
    idx=len(g.mat)
    g.loft(trace,'nickel',True)
    for j in range(count):
        for k in range(18):
            if k%3==2 or k in (4,):
                g.mat[idx+1+j*18+k]=g.slots.setdefault('iron',len(g.slots))

def wire_tail(g,p,u,v,d):
    """Lays on the ferrule and the small end doubled back over the clips."""
    for offset in (0,.027):
        for strand in range(4):
            path=[]
            for j in range(26):
                ang=strand*pi*.5+j*pi*.16
                path.append(p+u*offset+d*(.155+j*.009)+(u*cos(ang)+v*sin(ang))*.011)
            g.tube(path,.00255,'iron' if strand==1 else 'tin',5,u)

def span_accessories(i,pos,length,u,v,d):
    """Spiral visibility marker on each back stay, plus a small vibration
    damper below the upper thimble. These follow the vibrating core directly."""
    s=length*MARKERS[i-1]
    reveal='fade' if i==1 else 'ivory'
    def hardware(f):
        g=Batch('visibility_spiral_%d'%i)
        path=[]
        # Four close turns each end. The broad, open centre faces the wind.
        for k in range(141):
            t=k/140
            angle=(11*t-.67*sin(t*tau))*tau+1.51*i
            radius=.0175+.065*sin(t*pi)**4
            station=s+.615*(t-.5)
            points=pos(station,f)
            path.append(points+(u*cos(angle)+v*sin(angle))*radius)
        g.tube(path,.009,reveal,7,d)
        for h in (-.283,.284):
            p=pos(s+h,f)
            g.pin(p,d,.022,.058,'rubber',10)
            g.pin(p,d,.024,.019,'red' if i==1 else 'primer',10)
        # A partial spiral of rime clings to the windward turns.
        for lo in (16,47,81,109):
            g.tube([p-X*.006+Z*.002 for p in path[lo:lo+11]],
                   [.005+.002*sin(3.51*j) for j in range(11)],'rime',5,Y)
        # Clamp and twin cast counterweights on a loose length of strand.
        station=length-(1.68 if i==1 else 1.35)
        o=pos(station,f)
        down=v+u*(.08*sin(f*.33+i)+.113*recoil(f-2))
        g.pin(o,d,.026,.085,'zinc',10)
        g.bar(o,o+down*.111,.034,.053,'iron',u,.003)
        g.pin(o+down*.048,u,.013,.061,'nickel',6,False)
        mid=o+down*.115
        g.pin(mid,d,.021,.073,'iron')
        for side in (-1,1):
            droop=.046+.008*sin(f*1.12+side)+.013*recoil(f-2*side)
            end=mid+d*side*(.172 if side==1 else .139)+down*droop
            tangent=unit(end-mid)
            g.tube(spline([mid,mid+d*.079*side,end],4),.008,'nickel',7,u)
            g.pin(end,tangent,.034,.082,'slate',10)
            g.pin(end+tangent*.029,tangent,.039,.028,'zinc',10)
            g.pin(end+tangent*.044,tangent,.019,.009,'iron',8)
        return g
    animate(hardware(0),lambda f:hardware(f).v,2)

def guy_motion(i,a,b):
    """Sway the shallow catenary across the line of pull. End fittings stay put."""
    d=unit(b-a)
    u=unit(d.cross(Z))
    v=d.cross(u)
    le=(b-a).length
    begin,end=1.248,le-.511
    length=end-begin
    bowed=perp(d,WIND)
    # Incident wind in the plane across each span, plus a weaker cross-mode.
    normal=d.cross(bowed)
    def bend(s,f):
        t=(s-begin)/length
        lag=f-t*(4+i)-i*1.2
        push=recoil(lag)
        side=.059+.158*push+.037*sin(.3*lag+i)+.015*sin(.47*lag+2.6*i)
        tremor=sin(t*23-f*.89+i)*(.010+.010*gust(lag))
        return sin(pi*t)*(bowed*(side+tremor)+v*(.11-.025*push)+normal*(.034*sin(.24*f-5*t+i)+.035*push))*(length/11)**.79
    def pos(s,f):
        return a+d*s+bend(s,f)
    def strand(f):
        return [pos(begin+length*t/64,f) for t in range(65)]
    def bundle(f):
        g=Batch('guy_%d'%i)
        path=strand(f)
        g.tube(path,.012,'nickel',10,u)
        if not i:wire_lay(g,path,u,v)
        # Irregular rime adheres to the windward side. Gaps where it has shed.
        for lo,hi in ((1,8),(10,28),(32,38),(42,55),(57,64)):
            g.tube([p-bowed*.009-v*.003 for p in path[lo:hi+1]],
                   [.005+.004*(.5+.5*sin(2.72*k+i)) for k in range(lo,hi+1)],'rime',6,u)
        # Wind packs a ridge along the upstream side. At a gap the rime
        # feathers down to the steel instead of a square cut end.
        for j,s in enumerate((.072,.164,.317,.387,.477,.661,.745,.873)):
            if (i,j) in ((0,0),(2,4)): continue
            wide=.017+.007*(.5+.5*cos(j*53+i*12))
            span=(.029+.021*(.5+.5*cos(j*3.8+i)))*length
            start=begin+length*s
            points=[]
            for k in range(6):
                p=pos(start+span*k*.2,f)
                points.append(p-bowed*(.011+.004*sin(k*11+j))+v*(.003+.005*cos(k*7+j)))
            g.tube(points,[.006,wide*.86,wide*.68,wide,wide*.79,.004],
                   'snow' if (i+j)%3==0 else 'rime',6,u)
            if (j+i)%2:
                p=points[3]
                g.tube([p,p-bowed*.024-Z*.008,p-bowed*.041-Z*.021],
                       [.014,.009,.001],'rime',5,Z)
        return g
    animate(bundle(0),lambda f:bundle(f).v)
    # Two lengths of sawn PVC lashed in line. Follow as rigid halves.
    for j,(start,stop) in enumerate(((1.29,1.856),(1.888,2.46))):
        g=Batch('split_guard_%d_%d'%(i,j))
        mid=(start+stop)*.5
        m='fade' if i==0 else ('warning' if j==0 else 'ivory')
        g.cyl(a+d*start,a+d*stop,.048,m,20)
        for h in (start+.018,stop-.026):
            g.pin(a+d*h,d,.052,.024,'iron',20)
            g.pin(a+d*h,d,.053,.008,'tin',20)
        g.pin(a+d*(stop-.117),d,.0489,.064,'pitch',20)
        g.pin(a+d*(stop-.19),d,.049,.035,'ivory',20)
        g.pin(a+d*(start+.089),d,.0489,.021,'red' if j else 'pitch',20)
        g.bar(a+d*start+v*.046,a+d*stop+v*.046,.009,.007,m,u)
        if i==0:
            sleeve_details(g,a,d,u,-v,j,start,stop)
            for h in (start+.02,stop-.029):
                g.bolt(a+d*h+v*.052,v,.009,'iron')
        ref=a+d*mid
        def transform(f):
            w=unit(pos(stop,f)-pos(start,f))
            q=d.rotation_difference(w)
            o=pos(mid,f)
            return [o+q@(p-ref) for p in verts]
        verts=g.v
        g.v=transform(0)
        animate(g,transform,3)
    if i==0:
        streamers(pos,u,v,d)
        vibration_absorber(pos,u,v,d)
        shedding(pos,u,v,d,begin,length)
    else: span_accessories(i,pos,le,u,v,d)


def vibration_absorber(pos,u,v,d):
    """Offset clamp and two asymmetric Stockbridge weights below the loop."""
    def damper(f):
        g=Batch('south_damper')
        o=pos(3.62,f)
        axis=unit(pos(3.68,f)-pos(3.56,f))
        side=perp(axis,-u+v*(.24+.151*recoil(f-1)+.075*sin(f*.34)))
        n=axis.cross(side)
        g.pin(o,axis,.024,.134,'rubber',10)
        g.pin(o,axis,.033,.088,'dipped',8,False)
        for s in (-1,1):
            g.pin(o+axis*s*.054,axis,.026,.013,'primer' if s==-1 else 'warning',10)
        g.bar(o+side*.019,o+side*.128,.045,.026,'slate',axis,.004)
        for t in (.038,.104):
            g.pin(o+side*t,n,.016,.052,'dipped',6,False)
        mid=o+side*.129
        g.pin(mid,axis,.024,.076,'zinc',10)
        for sign in (-1,1):
            h=axis*sign
            offset=.029+.01*sin(.79*f+sign)+.017*recoil(f+sign*2)
            p=mid+h*(.131 if sign>0 else .158)+side*offset
            g.tube([mid,mid+h*.054,mid+h*.086+side*offset*.25,p],.009,'tin',7,n)
            tangent=unit(h+side*(.21+offset*5))
            g.pin(p,tangent,.026,.045,'iron',9)
            g.pin(p+tangent*.027,tangent,.037,.041,'slate',10)
            g.pin(p+tangent*.048,tangent,.041,.012,'dipped',10)
            g.pin(p+tangent*.057,tangent,.027,.017,'iron',10)
            g.pin(p+tangent*.062,tangent,.012,.014,'oxide',7)
            # An iced rim follows each moving casting.
            q=p+tangent*.036+side*.028
            g.tube([q-tangent*.033,q,q+tangent*.022+side*.009,q+tangent*.026+side*.025],
                   [.009,.015,.012,.002],'rime',6,n)
        return g
    animate(damper(0),lambda f:damper(f).v)

def shedding(pos,u,v,d,begin,length):
    """Ice travels with the strand until release. Bake fragments ballistically
    from that exact position, rolling apart and burying in the drifts."""
    from mathutils import Quaternion
    rng=random.Random(SEED+839)
    parts=[]
    for j,(fraction,frame) in enumerate(((.317,28),(.477,31),(.164,77),(.387,81),(.317,107))):
        for k in range(3):
            station=begin+length*fraction+.042*j+.032*k
            radius=(.033,.017,.012)[k]
            offset=-u*.015+v*.011
            axis=unit(u*rng.uniform(-1,1)+v*rng.uniform(-1,1)+d*.74)
            spin=rng.uniform(4,13)
            speed=V((rng.uniform(.23,1.15),rng.uniform(-.11,.17),rng.uniform(-.37,.05)))
            shape=[]
            for h,r in ((-.92,.39),(-.11,1),(.75,.62),(1.41,.12)):
                shape.append([(u*x*r+v*y*r+d*h)*radius*rng.uniform(.75,1.19) for x,y in circ(5,h*.51)])
            parts.append((station,frame+k,offset,axis,spin,speed,shape,k))
    def shower(f):
        g=Batch('shedding_crust')
        for s,release,offset,axis,spin,speed,shape,k in parts:
            t=max(f-release,0)/24
            p=pos(s,min(f,release))+offset+speed*t+X*(1.13*t*t)-Z*(4.905*t*t)
            p.z=max(.045,p.z)
            scale=max(.007,min(1.,(p.z-.071)*7))
            rotation=Quaternion(axis,t*spin)
            g.loft([[p+rotation@x*scale for x in ring] for ring in shape],
                   'snow' if k==0 else 'rime',False)
        return g
    animate(shower(0),lambda f:shower(f).v,1)

def reflector(g,rings):
    # Interrupted retroreflective stripe on both sides of the longer tape.
    # Follow its folded cross sections exactly. There is a tear on the lower hem.
    def skin_station(index,r):
        j=int(index)
        p=rings[j][6-r].lerp(rings[j+1][6-r],index-j)
        q=rings[j][7+r].lerp(rings[j+1][7+r],index-j)
        return p+(p-q)*.39,q+(q-p)*.39
    for j in (0,1):
        rows=[]
        for r in range(7):
            t=6.1+.27*r+1.56*j
            a,b=skin_station(t,r)
            off=(.27 if j or r==0 else .82)+.11*sin(r*5)
            c,d=skin_station(t+off,r)
            rows.append([b,a,c,d])
        g.loft(rows,'ivory' if j==0 else 'fade',True)
    # A second, wider band of reflective silk screen splits with the weave.
    for offset,end in ((0,2),(3,6)):
        rows=[]
        for r in range(offset,end+1):
            t=14.65+r*.23+.18*cos(r*5)
            a,b=skin_station(t,r)
            c,d=skin_station(t+1.18-.25*sin(r*7),r)
            rows.append([b,a,c,d])
        g.loft(rows,'enamel',True)
    # Reinforced fold at the knotted end. Scuffed thread on the short edge.
    for j in range(2,18,2):
        a,b=skin_station(j,0)
        c,d=skin_station(j+.61,0)
        g.cyl(a,c,.0017,'fade',5)

def streamers(pos,u,v,d):
    for k,(s,l,w) in enumerate(((2.51,.657,.1),(2.525,.431,.054))):
        def lash(f):
            g=Batch('survey_tape_%d'%k)
            o=pos(s,f)
            tint='red' if k==0 else 'warning'
            g.pin(o,d,.024,.049,tint,10)
            if not k:
                # Folded overhand knot, two exposed corners either side of the tie.
                for i in range(3):
                    axis=unit(d+u*(.36-i*.29)+v*.11)
                    g.pin(o+d*(i-1)*.015,axis,.038+.003*sin(12*i),.019,
                          ('vermilion','warning','red')[i],10)
                for i in range(2):
                    a=o-u*.032+v*(.008-i*.023)
                    b=a-u*.04+d*(.006+.012*i)
                    g.bar(o,a,.029,.012,'red',d)
                    g.bar(a,b,.021,.011,'vermilion',d)
            N=24
            p=o
            rings=[]
            border=[]
            strands=[[] for _ in range(3)]
            for j in range(N+1):
                t=j/N
                lag=f-4*t
                power=gust(lag)
                wave=lag*(.52+.061*k)-t*3.8+k*3.27
                # Integrate tangent angles to conserve cloth length through the whip.
                droop=.415+.305*k-.53*power+.30*sin(wave)+.204*sin(2.03*wave-2*t)
                yaw=.21+.35*cos(wave*.78)+.18*sin(wave*1.86)+k*.19
                h=(X*cos(yaw)+Y*sin(yaw))*cos(droop)-Z*sin(droop)
                if j:p=p+h*(l/N)
                twist=t*(1.18*sin(wave*.84)+.36*cos(wave*1.79))+k*.53
                across=perp(h,Z*cos(twist)-Y*sin(twist))
                thick=h.cross(across)
                line=[]
                for r in range(7):
                    a=r/3-1
                    edge=.003*sin(r*11+j*4) if r in (0,6) else 0
                    fray=(.05*(1-abs(a))+.016*sin(15*r+k)) if j==N else 0
                    line.append(p+across*(a*(.5*w+edge))+thick*(.005*sin(5*a+wave+t)-.004*a*a)-h*fray)
                rings.append(list(reversed(line))+[x-thick*.00145 for x in line])
                border.append(line[-1])
                for e in range(3):
                    strands[e].append(line[2*e+1])
            g.loft(rings,tint,True)
            if not k:
                g.tube(border[:-2],.0033,'warning',5,Z)
                reflector(g,rings)
            # Individual tufts of separated plastic filaments at a torn edge.
            for r in (1,2,4,6):
                tip=rings[-1][r]
                h=unit(tip-rings[-3][r])
                t=tip+h*(.038+.005*r)+Z*(.024*sin(f*.71+r))
                end=t+h*(.014+.01*r)+Y*(.01*sin(f*.65+r))+Z*(.016*cos(f*.6-r))
                g.tube([tip-h*.006,tip,t,end],[.004,.004,.002,.0009],
                       'fade' if r==1 else tint,4,Z)
            for e in range(3):
                t=strands[e][-1]
                ray=unit(t-strands[e][-2])
                g.tube([t-ray*.014,t,t+ray*.024,t+ray*(.043+e*.012)+Z*(sin(f*.65+e)*.018)],
                       [.0034,.0041,.003,.001],tint,5,Z)
            g.pin(o+u*.017,d,.025,.044,tint,9)
            g.pin(o+u*.021+v*.006,u,.029,.027,'red' if k==0 else 'warning',8)
            return g
        animate(lash(0),lambda f:lash(f).v,1)


def field_boot(g,path,trace,f):
    """Heat-shrink splice in the unsupported length and a stamped marker on
    a twisted tie. Both ride the arclength-corrected cable."""
    from mathutils import Quaternion
    for j,k in enumerate((12,44)):
        p=path[k]
        axis=unit(path[k+1]-path[k-1])
        radius=.033 if j==0 else .029
        g.pin(p,axis,radius,.161,'vermilion' if j==0 else 'rubber',11)
        for side in (-1,1):
            q=p+axis*side*.076
            g.pin(q,axis,radius+.002,.023,'tape',10)
            g.pin(q+axis*side*.019,axis,radius-.005,.024,'iron',9)
            g.pin(q-axis*side*.019,axis,radius+.001,.013,'dipped',10)
        for z in (-.025,0,.025):
            g.pin(p+axis*z,axis,radius+.001,.011,'primer' if j==0 else 'old_dip',10)
    # Loose tail curling off the black jacket on the uphill return.
    p=path[42]-Y*.021
    edge=[]
    for j in range(8):
        t=j/7
        yaw=.16+.28*sin(f*.39-t*3)
        pitch=.51-.49*recoil(f-t*3)+.37*cos(f*.48-t*4)
        axis=V((cos(yaw)*cos(pitch),sin(yaw)*cos(pitch),-sin(pitch)))
        across=perp(axis,Z+Y*(.54*sin(f*.39+t*3)))
        thick=axis.cross(across)
        if j:p+=axis*.021
        edge.append([p+across*x+thick*y for x,y in section(.032 if j<7 else .015,.003)])
    g.loft(edge,'vermilion',True)
    # A metal circuit marker hangs from the pilot in the lee of the loop.
    p=trace[33]-Y*.008
    link=p-Z*.046
    g.tube([p+Y*.01,p-X*.018-Z*.011,link-X*.008,link+X*.01,p+X*.019-Z*.012,p],
           .0047,'tin',5,Y)
    start=len(g.v)
    q=link-Z*.061+X*.028
    g.box(q,(.082,.133,.006),'iron',X,Z,.012)
    g.box(q-Y*.004,(.077,.125,.004),'fade',X,Z,.01)
    lettering(g,q-Y*.006,X,Z,'7',.073,'pitch')
    g.pin(link,Y,.011,.012,'nickel',8)
    g.pin(link-Y*.007,Y,.005,.004,'pitch',7)
    tilt=.17+.36*sin(f*.36)+.51*recoil(f-2)
    rot=Quaternion(Y,-tilt)@Quaternion(Z,.30*sin(f*.48)+.26*recoil(f))
    for i in range(start,len(g.v)):
        g.v[i]=link+rot@(g.v[i]-link)

def pilot_line(g,path,f):
    # A smaller control lead tied to the feed. One failed tie opens the
    # bottom of the pair. Preserve the relative spacing under the remaining ties.
    trace=[]
    slack_vectors={}
    for i,p in enumerate(path):
        d=unit(path[min(i+1,len(path)-1)]-path[max(0,i-1)])
        v=perp(d,Y)
        u=v.cross(d)
        angle=.76*sin(i*.156+.47)
        radial=v*(-cos(angle))+u*sin(angle)
        radius=.0315
        if 11<=i<=13 or 43<=i<=45: radius=.043
        offset=radial*radius
        if 15<i<42:
            slack=sin(pi*(i-15)/27)**1.6
            theta=.31*sin(f*.29-i*.216)+.21*cos(f*.18)
            slack_vectors[i]=slack*(u*.082+v*theta*.162-X*.066-Z*.081)
        if i in (0,len(path)-1): offset=-Y*.021
        trace.append(p+offset)
    # Conserve the length of the thinner cable separately. Limit the fall
    # when its return wraps around the outer flank during a strong gust.
    lo,hi=.45,1.7
    for step in range(12):
        scale=(lo+hi)*.5
        fit=trace[:]
        for i,vector in slack_vectors.items():
            delta=trace[i]+vector*scale-path[i]
            fit[i]=path[i]+(unit(delta)*.0315 if delta.length<.0315 else delta)
        length=sum((p-q).length for p,q in zip(fit,fit[1:]))
        if length<3.687:lo=scale
        else:hi=scale
    trace=fit
    g.tube(trace,.0109,'pitch',8,Y)
    # Hard rime built up at the dropped pilot, and the remnant of a
    # cloth binder now hanging apart from the main service loop.
    for first,last in ((17,24),(31,37)):
        g.tube([p-X*.009+Z*.003 for p in trace[first:last]],
               [.007+.003*sin(i*3.8) for i in range(first,last)],'rime',6,Y)
    for k in (20,37):
        g.tube(trace[k:k+2],.014,'vermilion' if k==20 else 'enamel',8,Y)
    field_boot(g,path,trace,f)
    for k in (7,15,42,51):
        p=path[k]
        d=unit(path[k+1]-path[k-1])
        normal=unit(trace[k]-p)
        center=p+normal*.007
        g.pin(center,d,.029,.021,'tape',11)
        g.pin(center,d,.03,.009,'ivory' if k!=42 else 'primer',11)
        edge=p+normal*.033
        g.pin(edge,d,.009,.023,'iron',7)
        if k in (15,42):
            # Untrimmed tails, short and stiff, flick in gusts.
            free=edge+normal*.044+X*(.068+.019*sin(f*.66))+Z*(.029*sin(f*.6+k))
            g.bar(edge,free,.012,.003,'pitch',Z)
    # Exposed remnants where the small cable has broken away from the large one.
    o=path[28]
    d=unit(path[29]-path[27])
    g.pin(o,d,.0245,.034,'tape',12)
    g.pin(o,d,.025,.013,'primer',12)
    g.tube([o-Y*.021,o-Y*.045-X*.029,o-Y*.06-X*.024-Z*.041],
           [.006,.005,.002],'rubber',5,Y)
    # Powder catches on the windward run and has been shed from the lowest bend.
    g.tube([p-X*.017-Y*.007 for p in path[7:21]],
           [.009+.003*sin(i*4) for i in range(14)],'rime',7,Y)
    g.tube([p+Z*.016 for p in path[1:9]],[.013,.017,.013,.014,.013,.012,.012,.009],'snow',8,Y)

def cable_termination(g,p,forward):
    # Rubber weather boot, metal barrel and a paint witness laid over the joint.
    d=unit(forward)
    q=p+d*.039
    g.pin(q,d,.039,.073,'rubber',14)
    for i,(r,material) in enumerate(((.039,'iron'),(.043,'nickel'),(.038,'slate'),(.036,'tape'))):
        g.pin(p+d*(.016+i*.021),d,r,.021,material,12,False)
    for i in range(4):
        g.pin(p+d*(.089+i*.009),d,.031-.002*i,.006,'rubber',12)
    g.pin(p+d*.059,d,.04,.009,'primer',12)
    g.bar(p,p-Y*.039+Z*.023,.024,.024,'zinc')

def loop():
    """Two-ended service bight. The open bottom gets the most gust and lag."""
    a,b=V(base.LOOP_TOP),V(base.LOOP_BOTTOM)
    c=leg(0,4.475)-X*.141-Y*.112
    full=spline([a,a-X*.251-Y*.092-Z*.092,b-X*.192+Z*.645,b-X*.148+Z*.124,
                 b,b+X*.227+Z*.046,c-X*.134-Z*.278,c],8)
    # Preserve arclength through the swing. First displace in plan, adjust the
    # sag to fit the cable, then redistribute the sleeve stations to their
    # original arclengths so paint and insulation do not crawl on the jacket.
    def measure(path):
        lengths=[0.]
        for p,q in zip(path,path[1:]):
            lengths.append(lengths[-1]+(p-q).length)
        return lengths
    lengths=measure(full)
    def pose(f):
        path=[]
        weights=[]
        for j,p in enumerate(full):
            t=lengths[j]/lengths[-1]
            weight=sin(pi*t)**1.26
            lag=f-5.8*weight+2*t
            sway=.353*recoil(lag)+.102*sin(.23*lag)+.038*cos(.354*lag)
            dy=.141*sin(.22*lag+.13)-.17*recoil(lag-4)
            dz=.037*sin(9*t-.294*f)
            path.append(p+weight*(X*sway+Y*dy+Z*dz))
            weights.append(weight)
        bottom,top=-.49,.49
        for i in range(16):
            sag=(bottom+top)*.5
            fit=[p-Z*(sag*w) for p,w in zip(path,weights)]
            dist=measure(fit)
            if dist[-1]<lengths[-1]: bottom=sag
            else: top=sag
        k=1
        result=[a]
        for target in lengths[1:-1]:
            while k<len(dist)-1 and target>dist[k]: k+=1
            result.append(fit[k-1].lerp(fit[k],(target-dist[k-1])/(dist[k]-dist[k-1])))
        return result+[c]
    def cable(f):
        path=pose(f)
        g=Batch('swinging_feeder')
        g.tube(path,.020,'pitch',12,Y)
        for k in (3,24,49):
            g.tube(path[k:k+3],.023,'tape',10,Y)
            g.tube(path[k:k+2],.0238,'fade' if k==24 else 'ivory',10,Y)
        pilot_line(g,path,f)
        return g
    animate(cable(0),lambda f:cable(f).v)
    g=Batch('bight_retention')
    for end in (a,c):
        cable_termination(g,end,full[1]-a if end==a else full[-2]-c)
        k=leg(0,end.z)
        g.pin(k,Z,.078,.087,'iron',14)
        g.cyl(k,end,.032,'zinc')
        g.pin(end,Y,.034,.078,'tape')
        g.tube(spline([end,end+X*.082+Y*.046-Z*.052,trunk(0,end.z)-Z*.082]),.016,'pitch')
    g.finish()


# ---- Accreted snow ---------------------------------------------------------
# For a deposit, A/B are the line of contact and 'up' the growth direction.
# A scalloped lip overhangs the host. Increase 'ns' on hero ridges only.
def deposit(g,a,b,width,height,up=Z,m='snow',ns=12,rough=.13):
    axis=unit(b-a)
    height_axis=perp(axis,up)
    side=height_axis.cross(axis)
    shoulder=U(-.37,.37)
    # Heel runs into the metal. Rounded crown blown over to the lee.
    section=[(-.82,-.26),(.72,-.25),(1.02,.05),(1.03,.38),(.68,.72),
             (.19,1),(-.29,.94),(-.75,.74),(-1,.32),(-1.01,.02)]
    rings=[]
    phase=U(-pi,pi)
    for j in range(ns+1):
        t=j/ns
        p=a.lerp(b,t)
        taper=.08+.92*min(1,sin(pi*t)**.57*1.55)
        radius=taper*(1+rough*sin(t*13+phase)+U(-rough,rough))
        depth=taper*(1+.21*cos(t*8+phase)+U(-rough,rough))
        edge=width*.5*radius
        crown=height*depth
        offset=side*(.21*edge*sin(t*7+phase))
        rings.append([p+offset+side*(edge*(x+shoulder*y)*U(.90,1.08))+
                      height_axis*(crown*y*U(.85,1.13))+axis*U(-.06,.06)*width/ns
                      for x,y in section])
    # On the far trusses and the two distant anchors, preserve the lip and
    # both ends of each ridge but sample its interior less densely.
    if g.name in ('MAST_wind_ice_2','MAST_wind_ice_1','MAST_deadman_1',
                  'MAST_deadman_2','MAST_foot_snow') and len(rings)>8:
        rings=rings[:2]+rings[2:-2:2]+rings[-2:]
    g.loft(rings,m,True)

def comb(g,p,zdir,wind,size,count):
    for j in range(count):
        t=j/(count-1)
        start=p+zdir*(2*t-1)*size-wind*.012
        length=U(.016,.074)*(.5+.75*(1-abs(.5-t)))
        d=unit(wind+Z*U(-.49,.084)+Y*U(-.52,.51))
        r=U(.006,.014)
        g.tube([start,start+d*(length*.62+.012)+Z*.004,start+d*(length+.012)],
               [r,r*U(.34,.91),.0012],'rime' if j%4 else 'snow',5,Z)

def rime():
    for i in range(N_LEGS):
        g=Batch('wind_ice_%d'%i)
        n=DIRS[i]; u=Z.cross(n)
        for j in range(N_BAYS):
            a=LOW+STEP*j; b=a+STEP
            p,q,up,uq=leg(i,a),leg(i+1,a),leg(i,b),leg(i+1,b)
            r=.061-.0019*j
            if not (i==0 and j==1) and j<N_BAYS-1:
                h=Z*.03+n*U(-.009,.011)
                f=U(.58,1.06)
                deposit(g,up.lerp(uq,U(.03,.18))+h,up.lerp(uq,f)+h,
                        U(.065,.102),U(.023,.068),ns=15)
                if i in (0,3) and j in (0,2,4,5,7):
                    deposit(g,up+Z*.025+n*.02,up.lerp(uq,.33)+Z*.029+n*.03,.094,.038,ns=8)
            # Windward layers on tubular chords and selected webs.
            d=unit(-X-Y*U(.14,.68))
            start,end=U(.04,.164),U(.824,1.01)
            w,h=(U(.082,.125),U(.042,.083)) if i in (0,3) else (U(.045,.069),U(.016,.039))
            if (i+3*j)%5==2: start+=.163; h*=.63
            if (i+j)%4==3: end-=.163; h*=.82
            deposit(g,p.lerp(up,start)+d*(r-.012),p.lerp(up,max(start+.096,end))+d*(r-.012),
                    w,h,d,'rime',ns=15,rough=.2)
            if i in (0,3) and j in (0,2,3,5,7,8):
                o=p.lerp(up,(start+end)*.5)+d*(r+.004)
                comb(g,o,Z,d,.118,13)
                deposit(g,o-Z*.17-Y*.015,o+Z*.126-Y*.012,.029,h*.8,d,'snow',ns=9)
            # Short patches, stopping at rubbed-off areas and joints.
            if i!=2 or j%2==0:
                A,B=(p,uq) if j%3!=1 else (q,up)
                v=unit(B-A)
                outside=perp(v,Z)
                off=outside*.016+n*(.052 if j%3!=1 else -.052)
                deposit(g,A.lerp(B,U(.063,.246))+off,A.lerp(B,U(.754,.934))+off,
                        U(.029,.057),U(.023,.041),Z,'rime' if j%3 else 'snow',ns=12,rough=.25)
        g.finish()

def foot_snow():
    g=Batch('foot_snow')
    for i in range(4):
        o=leg(i,LOW)
        for n in DIRS:
            u=Z.cross(n)
            p=o+n*.241-Z*.056
            deposit(g,p-u*.264,p+u*.277,U(.108,.16),U(.065,.118),ns=14)
            p=o+n*.141
            deposit(g,p-u*U(.086,.16),p+u*U(.107,.175),.153,U(.042,.086),ns=9)
        deposit(g,o-X*.097-Y*.136,o-X*.126+Y*.142,.177,.135)
        # Wind plaster on exposed corners above the plough line.
        basepoint=o-X*.274-Z*.216
        deposit(g,basepoint-Y*.224,basepoint+Y*.205,.214,.054,-X,'rime',ns=13)
    g.finish()

def anchor_snow(g,top,u,q,w,i):
    for k in (-1,1):
        p=top+q*(.302*k)
        deposit(g,p-u*.363,p+u*.366,.212,U(.055,.103),w,ns=23)
        p=top+u*(.281*k)
        deposit(g,p-q*.359,p+q*.378,.219,U(.072,.122),w,ns=23)
        p=top+q*(.113*k)+w*.054
        deposit(g,p-u*.197,p+u*.206,.093,U(.031,.052),w,ns=11)
    if i!=0:return
    p=top-q*.393
    deposit(g,p-u*.354-w*.024,p+u*.038-w*.007,.107,.086,w,ns=23,rough=.19)
    p=top-u*.104-q*.088+w*.057
    deposit(g,p-u*.052,p+u*.108,.124,.072,w,ns=14)
    for j in range(17):
        t=U(-.323,-.177) if j<11 else U(.184,.304)
        o=top-q*.409+u*t+Z*.008
        length=U(.036,.109)*(1.36 if t<-.15 else .92)
        rad=U(.006,.017)
        g.tube([o+q*.051+Z*.021,o,o-Z*.019-lateral(q)*.01,o-Z*length+X*.005-lateral(q)*.015],
               [rad*.86,rad,rad*.79,.0016],'rime',7,X)

def lateral(v):
    return unit(V((v.x,v.y,0)))

# ----- Coax and mast-side lashings ------------------------------------------
def saddle_hardware(g,j,z,o):
    for i in range(N_FEEDS):
        p=trunk(i,z)
        g.pin(p,Z,.018,.045,'rubber',8)
        if (j+i)%3==1:
            g.pin(p-Z*.035,Z,.0147,.017,'fade' if i in (1,4) else 'ivory',8)
    for i in (-1,0,1):
        if j in BROKEN and i==1:continue
        q=o+X*(.15*i)
        g.pin(q,Y,.0065,.11,'nickel',6)
        g.bolt(q-Y*.036,-Y,.011,'iron','zinc')
    if j in BROKEN:
        end=o+X*.081-Y*.025
        g.bar(end,end+X*.087-Y*.044-Z*.033,.019,.041,'oxide',Y)
        g.pin(end+X*.073-Y*.038-Z*.025,Y,.009,.033,'iron',6)
    seat=leg(0,z)
    g.pin(seat,Z,.064,.047,'slate',12)

def jumpers():
    g=Batch('patch_leads')
    for i,(port,z,corner) in enumerate(JUMPERS):
        p=trunk(port,z)
        q=leg(corner,z+.127)
        inner=unit(centre(z+.127)-q)
        # Tap sleeves, connector with three shoulders, insulated reducing boot.
        for o in (p,q):
            g.pin(o,Z,.022 if o==p else .059,.095,'tape',10)
            g.pin(o-Z*.036,Z,.023 if o==p else .061,.013,'tin',10)
        endpoint=q+inner*.078
        sag=U(.13,.305)
        points=[p,p+Y*.047-Z*.032,p.lerp(endpoint,.35)+Y*.102-Z*sag,
                p.lerp(endpoint,.69)+Y*.086-Z*(sag-.045),endpoint-Z*.13,endpoint,q]
        path=spline(points,5)
        g.tube(path,.013,'rubber' if i%2 else 'pitch',8)
        g.pin(endpoint-Z*.078,Z,.023,.074,'nickel',8,False)
        g.pin(endpoint-Z*.038,Z,.021,.019,'slate',10)
        g.pin(endpoint-Z*.092,Z,.024,.014,'copper',10)
        g.tube(path[4:7],.0158,('fade','ivory','red','earth')[i%4],8)
    for port,z,h in WRAPS:
        p=trunk(port,z)
        d=unit(trunk(port,z+.1)-p)
        g.pin(p,d,.017,h,'tape',8)
        for i in range(6):
            g.pin(p+d*(i-2.5)*h/6,unit(d-X*.13),.018,h*.089,'rubber' if i!=1 else 'primer',9)
    g.finish()
    # An old service lead has been cut. Insulating cap still attached.
    z=LOW+STEP*3
    a=leg(0,z)+X*.193-Y*.102
    b=trunk(3,z+.04)
    g=Batch('orphan_tie')
    g.tube(spline([b,b-Y*.097+Z*.12,a+Z*.119,a],6),.011,'rubber',8,X)
    for k in (-1,1):
        g.box(a+X*(k*.016)+Y*.061,(.012,.149,.094),'iron',b=.004)
    g.finish()
    def hang(f):
        g=Batch('orphan_tail')
        path=[a]
        for j in range(1,17):
            t=j/16
            yaw=.096+recoil(f-t*4)*.297+.27*sin(.38*f-t*2)+.32*sin(6*t)
            d=unit(X*yaw+Y*(.14*sin(.4*f-t*3)-.27*cos(t*3))-Z)
            path.append(path[-1]+d*.033)
        g.tube(path,.012,'pitch',8,X)
        g.tube(path[-4:],.018,'tape',8,X)
        g.tube(path[-3:-1],.019,'warning',8,X)
        g.tube(path[1:4],.015,'tape',9,X)
        g.tube(path[4:6],.014,'ivory',9,X)
        g.tube(path[-5:-3],.017,'nickel',8,X)
        tip=path[-1]
        # Scorched yellow caution tape tells the next crew this drop is dead.
        # The back half remains attached to the conductor by a hard crimp.
        p=path[-3]
        tangent=unit(path[-2]-path[-4])
        g.pin(p,tangent,.022,.027,'warning',10)
        for j in range(2):
            q=p-Y*.012
            rings=[]
            for k in range(7):
                t=k/6
                lag=f-2.3*t
                yaw=.22+.28*sin(lag*.47-t+j*2)
                pitch=.41+.27*j-.32*recoil(lag)+.29*sin(lag*.41+j*2)
                axis=V((cos(yaw)*cos(pitch),sin(yaw)*cos(pitch),-sin(pitch)))
                up=perp(axis,Z+Y*.38*sin(.45*f+2*t))
                if k:q+=axis*(.018-.005*j)
                rings.append([q+up*x+axis.cross(up)*y for x,y in section(.029-t*.014,.003)])
            g.loft(rings,'fade' if j==0 else 'vermilion',True)
        direction=unit(tip-path[-2])
        g.pin(tip,direction,.018,.021,'iron',6,False)
        for k in range(4):
            root=tip+X*((k-1.5)*.005)
            b=root+direction*.032+Y*(.01*sin(k))
            end=b+direction*(.012+k*.007)+X*(.007*k+.006*sin(k+f*.76))
            g.tube([root,b,end],[.0039,.0032,.002],'copper' if k%2 else 'pitch',6,Y)
        return g
    animate(hang(0),lambda f:hang(f).v)

# ---- Enamel plaques & stamped circuit numbers ------------------------------
FONT = {
'A':(((0,0),(.39,1),(.61,1),(1,0)),((.18,.39),(.82,.39))),
'B':(((0,0),(0,1),(.72,1),(.94,.86),(.94,.64),(.7,.52),(0,.52)),((.72,.52),(1,.37),(1,.16),(.76,0),(0,0))),
'C':(((1,.85),(.74,1),(.26,1),(0,.82),(0,.16),(.28,0),(.75,0),(1,.14)),),
'1':(((.14,.8),(.56,1),(.56,0)),((.11,0),(.96,0))),
'7':(((0,.87),(0,1),(1,1),(.29,0)),),
'2':(((0,.82),(.24,1),(.77,1),(1,.8),(1,.66),(0,.09),(0,0),(1,0)),),
'3':(((0,.92),(.26,1),(.76,1),(1,.81),(.89,.58),(.42,.52),(.86,.46),(1,.33),(.9,.12),(.71,0),(.24,0),(0,.12)),),
'4':(((.72,0),(.72,1),(0,.35),(0,.29),(1,.29)),)}
def lettering(g,o,u,v,string,h,mat):
    for idx,char in enumerate(string):
        shift=(idx-(len(string)-1)*.5)*.83
        for stroke in FONT[char]:
            points=[o+u*((shift+(x-.5)*.595)*h)+v*((y-.5)*h) for x,y in stroke]
            for a,b in zip(points,points[1:]):
                axis=unit(b-a)
                g.bar(a-axis*h*.05,b+axis*h*.05,h*.147,h*.034,mat,u.cross(v).cross(axis))

def triangle(g,o,u,v,r):
    n=u.cross(v)
    for m,offset,h in [('pitch',0,1),('warning',.002,.81)]:
        g.prism(o+n*(offset-.001),o+n*(offset+.002),[(-r*h,-.54*r*h),(r*h,-.54*r*h),(0,1.12*r*h)],m,u)
    g.prism(o+n*.003,o+n*.005,[(0,.62*r),(.24*r,.62*r),(.014*r,.19*r),(.28*r,.19*r),(-.2*r,-.38*r),(-.036*r,.04*r),(-.26*r,.04*r)],'pitch',u)

def tag(g,o,u,v,width,height,string='',field='ivory',large=False,rf=False):
    n=u.cross(v)
    g.box(o,(width,height,.009),'iron',u,v,.008)
    g.box(o+n*.005,(width-.009,height-.009,.005),field,u,v,.006)
    inner=o+n*.008
    if string:
        lettering(g,inner+v*height*.035,u,v,string,height*.49,'pitch' if field!='slate' else 'ivory')
        g.box(inner-v*height*.357,(width*.752,.083*height,.002),'primer' if field!='slate' else 'fade',u,v)
    else:
        if rf:
            rf_symbol(g,inner+v*.021,u,v,height*.34)
        else:
            triangle(g,inner,u,v,height*.444)
        for j in range(3 if large else 1):
            g.box(inner-v*height*(.317+j*.058),(width*(.61-.125*j),.018*height,.002),'pitch',u,v)
    for k in (-1,1):
        g.bolt(inner+u*k*(width*.5-.014),n,.006 if width<.17 else .008,'tin','oxide')

def access_tags():
    g=Batch('line_identification')
    for i,(j,t,code,shade) in enumerate(ACCESS):
        z=LOW+STEP*j
        o=leg(0,z).lerp(leg(1,z),t)
        # Cantilever off the tie if near the ladder, flag off the angle otherwise.
        h=.151 if code else (.183 if j==9 else .245)
        width=.227 if code else (.183 if j==9 else .224)
        y=.113
        if j==1:
            U(-.044,.044) # preserve the remaining plate angles
            isolation_sign(g,o,width,h)
            continue
        for k in (-1,1):
            x=X*k*width*.369
            g.bar(o+x,o+x-Y*y,.024,.052,'iron',X)
            g.box(o+x-Y*(y-.01),(.022,.017,h*.81),'zinc')
        t=U(-.044,.044)+(.124 if j==3 else 0)
        tag(g,o-Y*y,unit(X+t*Z),unit(Z-t*X),width,h,code,shade,True,rf=(j in (3,9)))
    g.finish()

# ----- Lower bay lightning protection ---------------------------------------
def trunnion(g,p,up):
    """Coated palm with a crimp barrel and heat-shrink boot."""
    g.box(p-Y*.006+up*.019,(.032,.066,.009),'copper',X,Z,.007)
    g.pin(p-Y*.016,Y,.018,.016,'nickel',12)
    g.bolt(p-Y*.024,-Y,.014,'tin','iron')
    q=p-Y*.014+up*.053
    g.pin(q,up,.016,.051,'nickel',10)
    for s in (-1,1):
        g.pin(q+up*.011*s,up,.017,.005,'iron',10)
    g.pin(q+up*.028,up,.018,.019,'tape',12)
    return q+up*.034

def lug_boot(g,p,up,tint):
    g.pin(p+up*.014,up,.015,.034,tint,9)
    for i in range(2):
        g.pin(p+up*(.005+i*.013),up,.0159,.007,'fade',9)

def ground_bar():
    g=Batch('earth_bus')
    z=LOW+STEP
    p=leg(0,z)
    # Four earth terminations facing outward underneath the RF isolation plate.
    o=p+X*.367-Y*.114-Z*.315
    for k in (-1,1):
        down=p+X*(.367+k*.163)
        g.box(down-Y*.047-Z*.151,(.041,.043,.413),'slate',b=.004)
        g.bar(down+Z*.034,down-Y*.075+Z*.034,.043,.012,'zinc',X)
        g.bolt(down-Y*.068,-Y,.016,'tin')
        stop=o+X*.163*k
        g.pin(stop+Y*.027,Y,.027,.055,'ivory',10)
        for j in range(3):
            g.pin(stop+Y*(.013+j*.013),Y,.031,.006,'grout',10)
        g.bolt(stop-Y*.008,-Y,.014,'nickel','oxide')
    g.box(o,(.396,.018,.092),'copper',b=.005)
    g.box(o+Y*.006+Z*.046,(.405,.042,.006),'slate')
    deposit(g,o-X*.204+Z*.049,o+X*.159+Z*.049,.059,.034,ns=14)
    for k in range(4):
        up=Z if k in (0,3) else -Z
        h=o+X*((k-1.5)*.061)-Y*.01
        q=trunnion(g,h,up)
        tint=('earth','earth','rubber','pitch')[k]
        lug_boot(g,q,up,tint)
        if k in (0,3):
            gland=q+Z*.061
            g.pin(gland,Z,.022,.022,'iron',12)
            g.pin(gland+Z*.017,Z,.024,.018,'nickel',6,False)
            g.pin(gland+Z*.033,Z,.018,.017,'tape',12)
        if k==0:
            end=leg(0,1.763)-Y*.076+X*.033
            via=[q+up*.103,q-X*.112+up*.156-Y*.024,p+X*.126-Y*.124+Z*.158,
                 end+X*.055-Y*.037-Z*.037]
            g.pin(leg(0,end.z),Z,.074,.048,'copper',14)
            g.box(end,(.095,.03,.043),'earth',b=.005)
            g.bolt(end-Y*.015,-Y,.016,'tin','copper')
        elif k==1:
            end=leg(0,LOW)+X*.176-Y*.21-Z*.5
            via=[q+up*.164+X*.032,q+up*.247-X*.037-Y*.051,end+Z*.701-X*.033,end+Z*.464]
            # Ground test rod and protective angled cap wedged into snow.
            g.pin(end+Z*.298,Z,.023,.587,'iron',11)
            g.pin(end+Z*.556,Z,.033,.059,'copper',9)
            g.box(end+Z*.529,(.079,.057,.048),'earth',b=.007)
            g.bolt(end+Z*.529-Y*.029,-Y,.014,'nickel')
        elif k==2:
            end=leg(0,LOW)+Y*.01+Z*.186
            via=[q+up*.107,q+up*.232+X*.065,q+up*.425-Y*.066+X*.022,end+X*.228-Y*.056-Z*.017]
            g.pin(end,Z,.067,.034,'nickel',12)
        else:
            end=leg(0,LOW+STEP*2)-Y*.064
            via=[q+up*.103,q+X*.089+up*.174+Y*.008,q+X*.079+up*.284+Y*.044,
                 q+X*.111+up*.454+Y*.077,end+X*.222+Y*.073-Z*.244]
            g.bolt(end-Y*.005,-Y,.017,'copper','iron')
        path=spline([q]+via+[end],7)
        g.tube(path,.011,tint,9,Y)
        if k==3:
            t=path[21]
            g.pin(t,Z,.019,.032,'tin',10)
            g.bar(t,t+Y*.105,.029,.022,'iron',X)
            g.bolt(t-Y*.017,-Y,.011,'nickel')
        if k==0:
            t=path[16]
            g.pin(t,Z,.017,.026,'iron',10)
            g.bar(t,t+Y*.144,.025,.022,'zinc',X)
        g.tube(path[6:9],.0135,'fade' if k!=2 else 'ivory',8,Y)
        g.tube(path[-6:-3],.014,'tape',8,Y)
        for j in (11,13):
            g.tube(path[j:j+2],.0123,'warning' if k<2 else 'rubber',8,Y)
    # Scoured marks on the copper earth bar and two torque witnesses
    # under the cracked ice where the test jumpers have been removed.
    state=R.getstate()
    for k in range(4):
        q=o+X*((k-1.5)*.061)-Y*.049
        g.pin(q,Y,.007,.009,'dipped' if k!=1 else 'oxide',6,False)
        if k in (0,2):
            g.bar(q-X*.006-Z*.009,q+X*.009+Z*.008,.005,.014,'warning',X)
        for j in range(3):
            p=o+X*((k-1.5)*.061+U(-.023,.023))-Y*.009-Z*U(.017,.034)
            chip(g,p,X,Z,.008,.005,'earth' if j else 'oxide',.002)
    for offset in (-.17,.154):
        p=o+X*offset-Y*.027-Z*.039
        g.bar(p,p+Y*.019,.024,.014,'old_dip',X)
        pendant(g,p,U(.064,.106),.013,True)
    R.setstate(state)
    # Overhead weather cap with bent return on one side.
    cap=o+Z*.148+Y*.013
    g.box(cap,(.419,.146,.007),'zinc',b=.003)
    g.bar(cap-Y*.071-X*.206,cap-Y*.071+X*.208-Z*.006,.009,.019,'iron',Y)
    deposit(g,cap-X*.204,cap+X*.211,.168,.056,ns=18)
    for i in range(8):
        p=cap+X*U(-.19,.106)-Y*.07
        g.tube([p+Z*.004,p-Z*.021,p-Z*U(.027,.071)+X*.006],
               [.013,.008,.001],'rime',7)
    g.finish()

# Gaps in the ice front correspond to missing sheets of rime. Heavier
# accretion around warm/cold transitions at the joints and where coax turns.
def pendant(g,p,length,r,wet=False):
    axis=unit(V((U(.075,.155),U(-.058,.056),-1)))
    lean=X*U(.002,.013)
    path=[p+Z*.008,p+axis*(.13*length),p+axis*(.41*length)+lean*.4,
          p+axis*(.73*length)+lean*.6,p+axis*length+lean]
    g.tube(path,[r*1.32,r,r*U(.59,.83),r*.42,U(.0007,.0026)],
           'glaze' if wet else 'rime',7,X)
    if wet:
        g.tube(path[0:3],[r*.77,r*.75,r*.53],'rime',6,X)

def iced_tabs():
    R.seed(ICE_SEED)
    g=Batch('ice_aprons')
    for m,(i,j,k) in enumerate(ICE_LOADED):
        z=LOW+STEP*j
        n=DIRS[i]
        u=Z.cross(n)*(1-k*2)
        p=leg(i+k,z)
        start=p+n*.036-u*.056+Z*.086
        end=p+n*.049+u*U(.108,.204)+Z*.082
        depth=U(.034,.076)
        deposit(g,start,end,U(.089,.136),depth,ns=11,rough=.236)
        down=unit(n-X*.42)
        # Crust climbing around the post with a fractured outer lip.
        o=p+n*.063-u*.013
        h=U(.053,.166)
        deposit(g,o-Z*h,o+Z*.116,U(.066,.106),U(.024,.046),down,'rime',ns=10,rough=.25)
        for index in range(7 if i==0 else 3):
            pos=o+Z*U(-h,.085)+u*U(-.022,.026)
            outer=down*U(.026,.066)-X*U(.008,.029)
            width=U(.007,.017)
            g.tube([pos,pos+outer*.65-Z*.006,pos+outer-Z*.009],
                   [width,width*.7,.002],'snow' if index%3==0 else 'rime',5,Z)
        if m%3==1: continue
        for j in range(R.randint(2,6)):
            pos=p+n*.078+u*U(.026,.122)+Z*.107
            pendant(g,pos,U(.032,.123),U(.006,.014),wet=(j%3==0))
    g.finish()
    g=Batch('drain_points')
    for ix,(j,t,k) in enumerate(THAW):
        z=LOW+STEP*j
        a=leg(0,z).lerp(leg(1,z),t)
        p=a-Y*.029-Z*.03
        length=U(.11,.197)
        deposit(g,p-X*length*.55,p+X*length*.64,.059,.026,-Y,'rime',ns=9)
        for n in range(k):
            offset=(n+.22*U(-1,1))/(k-1)
            pt=p+X*(length*(offset-.5))-Y*.006
            stretch=.083+.82*(1-abs(offset-.5))
            pendant(g,pt,U(.052,.17)*stretch,U(.006,.016),wet=n%3!=2)
    # A little frost on the fallen shoulders of the tray cradle.
    o=leg(0,LOW+STEP*2)
    for s in (.092,.611):
        p=o+X*s-Z*.296-Y*.033
        deposit(g,p-X*.032,p+X*.073,.044,.031,-Y,'rime',ns=8)
        for j in range(5):
            pendant(g,p+X*U(-.023,.061),U(.029,.078),U(.005,.011),True)
    g.finish()

def frost_feathers():
    # Ragged silhouette where the wind first hits a web. Sharp laminated scales
    # should grow along the wind axis rather than dropping in long vertical lines.
    R.seed(FEATHER_SEED)
    g=Batch('frost_feathers')
    for j in FROST_BAYS:
        a=LOW+j*STEP
        for k in range(2):
            start=U(.24,.69)
            length=U(.056,.138)
            for idx in range(R.randint(8,15)):
                t=start+length*R.random()
                p=leg(0,a+t*STEP)
                radius=.061-.0019*j
                growth=unit(-X-Y*U(-.31,.87)+Z*U(-.21,.21))
                origin=p+growth*(radius-.012)
                extent=U(.046,.111)*(.9+.1*j/N_BAYS)
                tip=origin+growth*extent
                width=U(.007,.014)
                g.tube([origin,origin.lerp(tip,.44),tip-Z*U(-.003,.019)],
                       [width,width*.85,.0018],'rime' if idx%2 else 'snow',5,Z)
                if idx%3==0:
                    side=origin.lerp(tip,.67)
                    g.tube([side,tip+Y*.011+Z*.016],[width*.69,.001],'snow',5,Z)
    g.finish()

def termination_bar():
    # Windproof bulkhead ending the eight jackets inside the crown. RIG can
    # connect at the chord centres. Two service loops feed the back pair.
    g=Batch('upper_fanout')
    z=HIGH-.112
    p=(trunk(0,z)+trunk(N_FEEDS-1,z))*.5
    g.box(p,(.338,.121,.045),'slate',b=.012)
    g.box(p+Z*.016,(.352,.125,.013),'tin',b=.007)
    for sign in (-1,1):
        m=p+X*(sign*.156)
        g.bar(m,leg(0 if sign==-1 else 1,HIGH)-Z*.029,.023,.038,'iron',Z,.004)
        g.pin(m-Y*.061,Y,.014,.021,'oxide',8)
    for i in range(N_FEEDS):
        o=trunk(i,z)
        g.pin(o-Z*.046,Z,.0175,.056,'tape',9)
        g.pin(o-Z*.044,Z,.018,.016,'fade' if i in (0,1,5) else 'ivory',9)
        g.pin(o+Z*.029,Z,.018,.023,'nickel',6,False)
        g.pin(o+Z*.05,Z,.016,.031,'rubber',9)
        g.pin(o+Z*.061,Z,.014,.016,'tin',6)
        target=(0,0,3,3,2,2,1,1)[i]
        end=leg(target,HIGH-.046)
        off=Y*(.036 if target>1 else -.043)
        path=spline([o+Z*.059,o+Z*(.084+.009*(i%2))+off*.37,
                     o.lerp(end,.59)+Z*(.059-.012*(i%2))+off,end],5)
        g.tube(path,.009,'pitch' if i%2 else 'rubber',7,X)
    g.finish()

def tray_elbow():
    g=Batch('feeder_bend')
    # Slotted bend support on the mast side of the demarcation plane.
    port=V(base.TRAY_END)
    center=port+Y*.166
    m=leg(0,LOW+STEP*2)-Z*.157
    g.bar(m,center-Z*.106,.04,.049,'zinc',Z,.005)
    g.bar(center-Z*.108,center+Z*.017,.051,.026,'slate',X)
    g.box(center-Z*.04,(.374,.049,.035),'zinc',b=.004)
    g.box(center+Z*.098,(.356,.034,.024),'iron',b=.004)
    for k in (-1,0,1):
        q=center+X*k*.157
        g.pin(q+Z*.038,Z,.007,.183,'nickel',8)
        g.bolt(q+Z*.112,Z,.013,'iron')
    for i in range(N_FEEDS):
        p=V(base.MAST_PORTS[i])
        radius=elbow_radius(i)
        sine=1-(trunk(i,p.z+.294).y-p.y-.166)/radius
        cosine=(1-sine*sine)**.5
        axis=unit(Y*(radius*cosine)+Z*(.294*sine))
        q=p+Y*.166+Z*(.294*(1-cosine))
        g.pin(q,axis,.017,.062,'rubber',8)
        g.pin(q-axis*.034,axis,.015,.008,'ivory' if i%3 else 'fade',8)
    for i in (0,2,7):
        v=trunk(i,2.661)
        g.pin(v,Z,.016,.054,'tape',9)
        g.pin(v,Z,.017,.026,'red' if i==7 else 'ivory',9)
        g.pin(v-Z*.019,Z,.017,.006,'warning',10)
    g.finish()

def rf_symbol(g,o,u,v,r):
    # Radiofrequency field warning at the high level and entry point.
    n=u.cross(v)
    g.pin(o,n,r,.003,'pitch',26)
    g.pin(o+n*.002,n,r*.888,.002,'warning',26)
    face=o+n*.004
    g.pin(face,n,r*.118,.0028,'pitch',12)
    g.bar(face,face-v*(r*.735),r*.078,.002,'pitch',u)
    for s in (-1,1):
        for i in (1,2,3):
            path=[face+(u*(s*cos(t*.13))+v*sin(t*.13))*(r*(i*.207+.095)) for t in range(-5,6)]
            g.tube(path,.052*r,'pitch',5,n)


# ---- Micro relief at the south anchorage -----------------------------------
def chip(g,o,u,v,w,h,m,depth=.002):
    n=u.cross(v)
    ring=[]
    for x,y in circ(8,U(0,1)):
        ring.append(o+u*(x*w*U(.64,1.12))+v*(y*h*U(.57,1.18)))
    g.loft([[x-n*depth for x in ring],[x+n*depth for x in ring]],m)

def anchor_patina():
    R.seed(CAST_SEED)
    a=V(base.GUYS[0])
    d=unit(V(base.GUY_HEADS[0])-a)
    u=unit(d.cross(Z)); v=d.cross(u)
    l=Z.cross(u); w=unit(Z+l*.088)
    top=a-Z*.138
    g=Batch('cast_patina')
    # Project directly onto the spalled shell, including recessed corners.
    from mathutils.bvhtree import BVHTree
    mesh=collection.objects['MAST_deadman_0'].data
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(poly.vertices) for poly in mesh.polygons])
    def contact(p,n):
        hit=tree.ray_cast(p+n*.017,-n,.12)[0]
        return p if hit is None else hit
    # Small sand pockets and pale stones in two localised areas of honeycombing.
    for dx,dz in ((-.282,-.16),(.255,-.068),(.317,-.215),(-.092,-.229)):
        for i in range(26):
            x=dx+U(-.067,.065)
            y=dz+U(-.038,.038)
            p=top+u*x-l*(.391-.088*y)+Z*y
            # Cast face has a five degree mould draft.
            r=U(.002,.009)
            chip(g,contact(p,-l),u,w,r,r*U(.54,1),R.choice(('grout','grout','iron','foot','rime')),.0025)
    # Chips in the original side paint, concentrated along abrasion lines.
    for k in range(2):
        for j in range(11):
            h=U(.055,.21)
            offset=-.139+.211*k+.79*(.169-h)
            e=top+u*(.367+max(h-.07,0)*.088)+l*(offset+U(-.043,.041))-Z*(h+offset*.162)
            chip(g,contact(e,u),l,unit(Z-u*.088),U(.005,.014),U(.002,.011),'grout' if j%3 else 'oxide',.003)
    # Partially packed snow on the windward shoulder. Rough up the crust by
    # overlapping short deposits swept along the local direction of travel.
    q=unit(l-Z*.162)
    w=u.cross(q)
    for j in range(6):
        start=top-u*.337-q*U(.078,.344)+w*U(.051,.078)
        deposit(g,start,start+u*U(.102,.237)+q*U(.014,.05),U(.032,.071),
                U(.019,.045),w,'snow',ns=7,rough=.24)
    p=top-u*.321-q*.39+w*.012
    deposit(g,p-w*.126,p+w*.056,.116,.052,-q,'rime',ns=9,rough=.3)
    for k in range(13):
        o=p+u*U(-.022,.051)-w*U(.012,.101)
        g.tube([o+q*.031,o,o-q*.04-X*.024-Z*.009],
               [.016,.013,.002],'snow' if k%3 else 'rime',5,Z)
    g.finish()

def frozen_fittings():
    R.seed(FITTING_SEED)
    g=Batch('ferrule_freeze')
    a=V(base.GUYS[0])
    d=unit(V(base.GUY_HEADS[0])-a)
    u=unit(d.cross(Z))
    v=-d.cross(u)
    # Thin ledges only. Leave the threads clear around the locknuts.
    p=a+d*.302
    for x,h,s in ((-.047,.065,.029),(.04,.053,.017)):
        o=p+u*x+v*.018
        deposit(g,o-d*.021,o+d*h,.025,s,v,'rime',ns=8,rough=.24)
    p=a-u*.052+Z*.038
    deposit(g,p-u*.033,p+u*.059,.082,.041,Z,'snow',ns=11)
    p=a+d*.786+v*.038
    deposit(g,p-u*.023-d*.016,p+u*.019+d*.019,.047,.025,v,'rime',ns=7)
    p=a+d*.956-u*.027+v*.011
    deposit(g,p-d*.041,p+d*.126,.024,.018,v,'snow',ns=13,rough=.39)
    for j in range(10):
        o=p+d*U(-.011,.124)
        g.tube([o,o-u*.025+v*.009,o-u*U(.033,.054)+Z*U(-.018,-.006)],
               [.009,.007,.0017],'rime',5,Z)
    # Dings in the baked enamel on the open body. A yellow registration line
    # across the lower and upper sleeves is used to check for loosening.
    for j in (-1,1):
        for i in range(16):
            x=U(-.009,.009)
            q=a+d*U(.337,.518)+u*(j*.058+x)+v*.0241
            chip(g,q,d,u,U(.003,.009),U(.0017,.005),'oxide' if i%2 else 'iron',.0012)
    for t in (.291,.556):
        p=a+d*t+v*.051
        g.bar(p-d*.024,p+d*.022,.011,.005,'fade',u)
    g.finish()

# ----- Weather traces and maintenance details at the S2 sightline -----------
def bay_marks():
    R.seed(MARK_SEED)
    g=Batch('witness_marks')
    # Expansion collars. Edge flash over the galvanizing is missing in places,
    # paint pen crosses the bolt head and plate to show any turn since inspection.
    for i in (0,3):
        u=Z.cross(DIRS[i]); n=DIRS[i]
        for j in (1,2,3,5,6,8):
            z=LOW+j*STEP
            for side in (0,1):
                x=u*(1-side*2)
                o=leg(i+side,z)
                face=o+n*.069
                for k in range(4):
                    p=face-x*.041+Z*U(-.097,.057)
                    chip(g,p,u,Z,.004,U(.004,.017),R.choice(('iron','oxide','tin')),.0014)
                for k in range(2):
                    p=face+x*U(.024,.122)-Z*.033
                    chip(g,p,u,Z,.008,.002,'oxide',.0011)
                if (i+j+side)%3==1:
                    p=face+x*.115-Z*.008
                    h=p-x*.002+n*.018
                    g.bar(h-Z*.009,h+Z*.013,.005,.004,'warning',u)
                    g.bar(h+Z*.013,p+n*.005+Z*.029,.005,.004,'fade',u)
                    g.bar(p+n*.003+Z*.023,p+Z*.037,.004,.003,'warning',u)
    g.finish()

def service_braid():
    # Tinned bonding braid running around the repaired sleeve and under its
    # hose clamps. Keep the patch recognisable as an intentional repair.
    R.seed(BOND_SEED)
    g=Batch('splice_bonds')
    for i,j in PATCHES:
        z=LOW+(j+.562)*STEP
        o=leg(i,z)
        n=DIRS[i]
        x=Z.cross(n)*(-1 if i==1 else 1)
        ht=(.36,.218,.314,.261)[PATCHES.index((i,j))]*.5
        p=o+Z*(ht+.062)+n*.061
        q=o-Z*(ht+.066)+n*.067
        for at in (p,q):
            g.pin(at-n*.041,n,.023,.102,'copper',10)
            g.box(at,(.042,.016,.083),'earth',x,n,.005)
            g.bolt(at+n*.009,n,.015,'nickel','oxide')
        way=[p,p+n*.041+x*.039-Z*.029,o+x*.084+n*.128-Z*.028,q+n*.056+x*.039+Z*.022,q]
        pts=spline(way,6)
        for k in range(4):
            braid=[point+x*((k-1.5)*.005)+n*(.0028*sin(pi*m/2+k)) for m,point in enumerate(pts)]
            g.tube(braid,.0037,'copper' if k in (1,2) else 'nickel',5,x)
        for t in (.28,.68):
            at=int(t*(len(pts)-1))
            g.bar(pts[at],pts[at+1],.025,.014,'tape',x,.002)
    g.finish()

def safety_labels():
    # A numbered inspection strip and covers over the two captive bolts.
    R.seed(LABEL_SEED)
    g=Batch('inspection_strip')
    p=leg(0,LOW+STEP*3)
    q=leg(1,LOW+STEP*3)
    r=p.lerp(q,.371)-Y*.032
    g.box(r,(.178,.009,.046),'pitch',b=.002)
    g.box(r-Y*.006,(.159,.006,.042),'slate',b=.002)
    for i,h in enumerate('B43'):
        lettering(g,r-Y*.0091+X*((i-1)*.032),X,Z,h,.029,'ivory')
    for side in (-1,1):
        g.bolt(r+X*(.069*side)-Y*.009,-Y,.006,'nickel',None)
    for i in range(6):
        o=p.lerp(q,U(.17,.29))-Y*.032+Z*.017
        chip(g,o,X,Z,U(.002,.007),U(.003,.006),'oxide',.003)
    g.finish()


def lock_wire():
    """Safety wire through both eyes, with a sleeved return and two crimps.
    The lashing should never look as taut as the load-bearing stay."""
    R.seed(SEED+707)
    a=V(base.GUYS[0])
    d=unit(V(base.GUY_HEADS[0])-a)
    u=unit(d.cross(Z))
    v=-d.cross(u)
    g=Batch('turnbuckle_safety_wire')
    low=a-u*.084
    high=a+d*.801+v*.043
    # Copper split pin. Split tails fold down on either side of the lug.
    o=low-u*.026
    for side in (-1,1):
        pts=[o+v*.039,o+v*.022+d*side*.016,o-v*.026+d*side*.004,
             o-v*.042+d*side*.024,o-v*.046+d*side*.054+u*.022]
        g.tube(spline(pts,2),.005,'dipped',6,u)
    pts=[low+v*.011,low-d*.022-u*.019,low-d*.012-u*.049,low+d*.037-u*.052+v*.023,
         a+d*.228-u*.17+v*.057,a+d*.461-u*.161+v*.104,
         a+d*.637-u*.103+v*.084,high-d*.028-u*.051,high+v*.008-u*.039,
         high+d*.031,high+d*.014+u*.019,high-d*.023]
    wire=spline(pts,4)
    g.tube(wire,.0068,'dipped',7,v)
    g.tube(wire[15:24],.0108,'vermilion',8,v)
    for j in (16,21,22):
        g.tube(wire[j:j+2],.0117,'tape' if j!=21 else 'ivory',7,v)
    for j,sign in [(13,1),(27,-1)]:
        p=wire[j]
        axis=unit(wire[j+1]-wire[j-1])
        g.pin(p,axis,.016,.052,'nickel',8,False)
        for k in (-1,1):
            g.pin(p+axis*k*.017,axis,.0169,.008,'dipped',8,False)
        g.tube([p+u*.006,p+axis*sign*.056+u*.011,p+axis*sign*.087+u*.019],.0056,'iron',6)
    # Painted red index stripe, a change of locknut and two heavy scars.
    for h in (.198,.585):
        g.pin(a+d*h,d,.033,.018,'vermilion',6,False,.31)
    for j,h in enumerate((.238,.608,.709,.137)):
        p=a+d*h
        g.pin(p,d,.041 if j<2 else .046,.013,'dipped' if j in (0,2) else 'primer',12)
    for side in (-1,1):
        p=a+d*.356+u*side*.058+v*.024
        g.bar(p+d*.011,p+d*(.157 if side==1 else .064),.018,.004,
              'warning' if side==1 else 'dipped',u)
        for t in (.037,.055,.118):
            g.bar(p+d*t-u*.008,p+d*(t+.006)+u*.01,.004,.006,'oxide',d)
    # A short thimble lock wired back under the rope clips.
    p=a+d*.985-u*.027+v*.016
    lead=[p,p-u*.049+v*.006-d*.013,p-u*.059+v*.019+d*.026,
          p+v*.036+d*.063,p+u*.047+v*.021+d*.101,p+u*.037+d*.116]
    g.tube(spline(lead,3),.0057,'dipped',6,d)
    g.pin(lead[3],u,.011,.032,'oxide',8)
    g.pin(lead[3],u,.0115,.01,'enamel',8)
    # Folded-back turn ends capped in rubber, split at the cut.
    for j in range(2):
        start=p+u*(.054+.009*j)+d*.167
        g.tube([start,start+u*.021+d*.009,start+u*(.043+.017*j)+d*(.026-.033*j)],
               [.007,.005,.003],'tin',5,v)
    # Two flakes of wet white crust caught on the guard wire and the heavy nut.
    deposit(g,wire[14],wire[18],.018,.015,-u,'rime',ns=6)
    deposit(g,a+d*.574-u*.035,a+d*.635-u*.029,.039,.024,-u,'snow',ns=7)
    # Broken freeze-thaw crust over the front of the anchor.
    top=a-Z*.138
    l=Z.cross(u)
    for x in (-.313,-.254,.197,.273):
        p=top+u*x-l*.397+Z*.061
        deposit(g,p+u*.032,p-u*.034,.051,U(.017,.046),-l,'rime',ns=6,rough=.26)
        for i in range(3):
            pendant(g,p+u*U(-.022,.022)-l*.008,U(.038,.108),U(.006,.012),i==0)
    g.finish()


def isolation_sign(g,o,width,h):
    """Abandoned right mounting ear. The left bolt is the pivot of the tag."""
    from mathutils import Quaternion
    p=o-Y*.182+Z*.064
    left=p-X*(width*.5-.014)
    for sign in (-1,1):
        q=p+X*(width*.5-.014)*sign
        end=q+Y*(.011 if sign==-1 else .061)
        g.bar(o+X*(width*.5-.014)*sign,end,.024,.041,'iron',X,.002)
        g.box(end,(.036,.012,.084),'zinc',b=.003)
        if sign==1:
            g.pin(end-Y*.011,Y,.013,.018,'oxide',8)
        else:
            g.pin(left,Y,.009,.051,'dipped',8)
    sign=Batch('loose_isolator_sign')
    tag(sign,p,X,Z,width,h,'','enamel',True)
    # Exposed primer under the bent lower corner.
    for x,z in ((.084,-.111),(.102,-.092),(.097,-.103),(-.108,.049),(-.084,.113)):
        sign.bar(p+X*x+Z*z-Y*.008,p+X*(x-.009)+Z*(z+.003)-Y*.008,.009,.003,'oxide',Z)
    sign.pin(left+X*(width-.028)-Y*.018,Y,.009,.003,'pitch',10)
    pts=sign.v
    def pose(f):
        kick=gust(f)
        flutter=sin(f*.82)+.45*cos(f*1.27)
        pitch=.096+.018*sin(f*.559)+.033*recoil(f)
        rot=Quaternion(Z,-.082-.074*kick-(.013+.046*kick)*flutter)@Quaternion(Y,pitch)
        return [left+rot@(q-left) for q in pts]
    sign.v=pose(0)
    animate(sign,pose,1)

def weather_edges():
    """Broken plates of hard rime on the exposed edge of the L sections."""
    R.seed(SEED+812)
    g=Batch('windward_web_ice')
    for i in (0,3,1):
        n=DIRS[i]
        for j in range(9):
            lo=LOW+j*STEP
            k=0 if j%3==1 else 1
            a=leg(i+k,lo)+n*(.041 if not k else -.041)
            b=leg(i+1-k,lo+STEP)+n*(.041 if not k else -.041)
            axis=unit(b-a)
            wind=perp(axis,-WIND)
            across=wind.cross(axis)
            r=U(.025,.046) if i==0 else U(.021,.034)
            p=U(.063,.211)
            end=U(.73,.931)
            rings=[]
            for t in range(10):
                f=t/9
                point=a.lerp(b,p+(end-p)*f)+wind*.014
                w=r*U(.61,1.38)*(.2+.8*sin(pi*f)**.5)
                rings.append([point+across*(x*w)+wind*(y*w) for x,y in
                             ((-.52,-.22),(.49,-.23),(.47,.63),(.09,1.24),(-.36,.76))])
            g.loft(rings,'rime' if j%3!=0 else 'snow',True)
            if i==0 and j<6:
                for k in range(4):
                    pt=rings[2+(2*k+j)%6][3]-wind*.011
                    tips=[pt,pt+wind*.026-axis*.007,pt+wind*U(.031,.068)-axis*.011-Z*.006]
                    g.tube(tips,[.014,.009,.001],'snow',4,Z)
    # Thick and thin melt-out grouped in three short runs on the ties.
    for j,t,n in ((1,.471,5),(3,.25,4),(4,.602,4)):
        z=LOW+j*STEP
        p=leg(0,z).lerp(leg(1,z),t)-Y*.029
        for k in range(n):
            q=p+X*((k-n*.5)*.029+U(-.006,.008))-Z*.022
            length=(.188,.082,.124,.057,.079)[k]*U(.72,1.09)
            g.tube([q,q-Z*.038+X*.006,q-Z*length*.72+X*length*.077,
                    q-Z*length+X*length*.15],[.016,.012,U(.004,.008),.0013],
                   'glaze' if k==0 else 'rime',6,X)
    g.finish()

def field_repairs():
    R.seed(SEED+918)
    g=Batch('web_repairs')
    # Extra splice straps on the two renewed members. Flared washers and
    # a battered packer under the heel of one angle.
    for j,k,t,mat in ((0,0,.487,'old_dip'),(1,0,.347,'zinc'),(2,0,.575,'old_dip'),
                      (3,0,.702,'primer'),(4,1,.369,'dipped')):
        lo=LOW+j*STEP
        a=leg(k,lo)
        b=leg(1-k,lo+STEP)
        axis=unit(b-a)
        n=perp(axis,-Y)
        side=n.cross(axis)
        p=a.lerp(b,t)-Y*(.041 if k==0 else -.041)
        plate=p+n*.026
        g.box(plate,(.209,.071,.013),mat,axis,side,.009)
        g.box(p-n*.026,(.189,.062,.014),'iron',axis,side,.004)
        for sign in (-1,1):
            q=plate+axis*sign*.071+n*.007
            g.bolt(q,n,.014,'dipped' if sign==1 else 'nickel','oxide' if sign==-1 else 'iron')
            g.pin(q-n*.074,n,.009,.038,'iron',7)
        g.bar(plate-axis*.023+n*.007,plate+axis*.027+n*.007,.025,.003,
              'warning' if j!=3 else 'enamel',side)
        g.bar(plate-side*.029-axis*.08+n*.007,plate-side*.029+axis*.084+n*.007,
              .006,.005,'oxide',side)
    # Paint-pen leg numbers follow the curvature and taper of the chord.
    for legno,z in ((1,3.769),(0,1.055)):
        start=len(g.v)
        p=leg(legno,z)
        lettering(g,p,X,Z,'17',.079,'enamel')
        radius=.061-.0019*int((z-LOW)/STEP)
        for i in range(start,len(g.v)):
            x,y,h=g.v[i]-p
            theta=x/radius-.21
            g.v[i]=leg(legno,z+h+x*.08)+(radius+.0016-y)*(X*sin(theta)-Y*cos(theta))
    # Bare scuffed strip down the climber's left rail with chips of old primer.
    for i in range(9):
        z=.49+i*.298+U(-.023,.024)
        p=rear(z)-X*.227-Y*.031
        g.bar(p,p+Z*U(.042,.179),U(.007,.015),.005,'dipped' if i%3 else 'primer',X)
    g.finish()

def hanging_bond():
    """Broken saddle between the lower two angles. Curve the earth tail
    with a moving centre, keeping the working length and terminals fixed."""
    R.seed(SEED+941)
    g=Batch('split_bonding_clip')
    z=LOW+STEP
    p=leg(0,z)
    b=p.lerp(leg(1,z+STEP),.347)-Y*.095
    # Strap to descending web. Extend through its back flange.
    a=leg(1,z).lerp(leg(0,z+STEP),.826)-Y*.097
    g.bar(a,a+Y*.154,.030,.054,'iron',X,.004)
    for k,q in enumerate((a,b)):
        g.pin(q,Y,.026,.061,'copper',10)
        g.pin(q-Y*.029,Y,.021,.015,'earth',9)
        g.bolt(q-Y*.036,-Y,.014,'dipped','oxide')
        g.box(q+Z*(.028 if k else -.028),(.048,.024,.067),'old_dip',b=.005)
    mid=(a+b)*.5
    g.bar(mid+Y*.113,mid-Y*.008,.029,.018,'zinc',X)
    g.bar(mid+Y*.113,leg(0,mid.z),.018,.022,'iron',Z)
    for side in (-1,1):
        g.bar(mid-X*.026,mid+X*.002+Z*side*.016,.017,.009,'vermilion',Y)
    g.finish()
    def wire(f):
        g=Batch('loose_earth_strap')
        pts=[]
        outward=perp(unit(b-a),-Y)
        side=unit(b-a).cross(outward)
        for i in range(15):
            t=i/14
            lag=f-4*t
            angle=.32+.46*sin(.316*lag)+.43*recoil(lag)
            offset=sin(t*pi)*.139
            pts.append(a.lerp(b,t)+(outward*cos(angle)-side*sin(angle))*offset)
        g.tube(pts,.0108,'earth',8,X)
        for index,tint in ((1,'fade'),(3,'tape'),(8,'ivory'),(11,'fade'),(12,'tape')):
            g.tube(pts[index:index+2],.0136,tint,8,X)
        at=pts[8]
        g.bar(at,at+X*(.058+.014*sin(f*.46))+Z*.027-Y*.008,.014,.004,'rubber',Z)
        return g
    animate(wire(0),lambda f:wire(f).v,2)


def cable_dressing():
    R.seed(SEED+965)
    g=Batch('trunk_lashings')
    for j in range(12):
        z=2.89+j*.456
        for i in (0,7):
            if j in BROKEN and i==7: continue
            x=-X if i==0 else X
            q=trunk(i,z)-Y*.027+x*.031
            g.box(q,(.021,.041,.062),'rubber',b=.003)
            r=q-Y*.019
            g.box(r,(.031,.016,.028),'iron',b=.002)
            tone=R.choice(('pitch','pitch','zinc','tape','rubber'))
            b=r+x*U(.016,.049)-Y*U(.021,.066)+Z*U(-.029,.024)
            c=b+x*U(.036,.096)-Y*.015-Z*U(-.036,.051)
            g.bar(r,b,.014,.005,tone,Z)
            g.bar(b,c,.014,.004,tone,Z)
        if j in (0,1,2,4,6,9):
            k=(2,5,1,6,3,5)[(0,1,2,4,6,9).index(j)]
            tint=('enamel','fade','vermilion')[j%3]
            p=trunk(k,z-.097)
            axis=unit(trunk(k,z)-p)
            g.pin(p,axis,.017,.077,'tape',8)
            g.pin(p,axis,.0175,.044,tint,9)
            g.pin(p+axis*.031,axis,.0175,.008,'enamel',8)
    # Stubs of the snapped clamps visibly hang out to the right.
    for j in BROKEN:
        z=2.89+j*.456
        o=trunk(7,z)+X*.021-Y*.058-Z*.024
        pts=[o,o+X*.069-Y*.04-Z*.031,o+X*.116-Y*.044-Z*.099,o+X*.111-Y*.049-Z*.143]
        for p,q in zip(pts,pts[1:]):
            g.bar(p,q,.027,.009,'primer',Y)
        g.pin(pts[-1],Y,.016,.039,'iron',7)
        g.pin(pts[-1]-Y*.024,Y,.013,.015,'dipped',6,False)
    g.finish()

def fall_protection():
    """Forgotten snap hook on a sewn web sling. Strap trapped on the tie,
    with a weathered aluminium gate and a worn lock screw hanging free."""
    from mathutils import Quaternion
    R.seed(SEED+988)
    z=LOW+STEP*4
    p=leg(0,z).lerp(leg(1,z),.399)
    g=Batch('webbing_anchor')
    o=p-Y*.100-Z*.096
    for i in range(2):
        x=X*(i-.5)*.009
        points=[o+x,p-Y*.062+Z*.049+x,p+Y*.039+Z*.046+x,p+Y*.053-Z*.044+x,
                p-Y*.027-Z*.059+x,o+x]
        for j,(a,b) in enumerate(zip(points,points[1:])):
            g.bar(a,b,.045,.006,'fade' if i else 'oxide',X)
    g.pin(o,Y,.021,.041,'iron',10)
    g.pin(o-Y*.022,Y,.012,.013,'dipped',7)
    for j in range(4):
        a=o+Z*(.032+j*.011)+Y*(.003*j)-Y*.002
        g.bar(a-X*.02,a+X*.02,.006,.016,'primer',Z)
    g.finish()
    h=Batch('snap_hook')
    loop=[(-.011,.011),(-.04,-.006),(-.039,-.089),(-.026,-.151),(.004,-.17),(.036,-.155),
          (.059,-.111),(.017,.002),(-.011,.011)]
    pts=[o+X*x+Z*t-Y*.031 for x,t in loop]
    h.tube(spline(pts,3),.0125,'dipped',8,Y)
    h.pin(pts[6],Y,.016,.032,'zinc',9)
    h.pin(pts[6]-Y*.014,Y,.009,.011,'oxide',8)
    axis=unit(pts[7]-pts[6])
    q=pts[6].lerp(pts[7],.65)
    h.pin(q,axis,.018,.071,'vermilion',10)
    for i in range(5):
        h.pin(q+axis*((i-2)*.013),axis,.0188,.004,'iron',8)
    verts=h.v
    def sample(f):
        side=.143+.29*recoil(f-4)+.24*sin(f*.237)
        rot=Quaternion(Y,-side)@Quaternion(Z,.26*sin(f*.415)+.21*gust(f))
        return [o+rot@(v-o) for v in verts]
    h.v=sample(0)
    animate(h,sample)


def splice_cabinet():
    """Old monitoring pair terminated at an interior tie box. The catch has
    snapped, leaving the top-hinged cover to lift in the draught."""
    from mathutils import Quaternion
    R.seed(SEED+1034)
    g=Batch('test_pair')
    z=LOW+5*STEP
    p=leg(0,z).lerp(leg(1,z),.53)
    face=p+Y*.103-Z*.171
    for s in (-1,1):
        root=p+X*(s*.064)
        g.bar(root,root+Y*.184,.027,.022,'iron',X)
        g.bar(root+Y*.184,root+Y*.184-Z*.258,.031,.017,'old_dip',X)
        g.bolt(root-Y*.03,-Y,.013,'dipped')
        g.box(face+X*s*.091+Y*.031,(.014,.077,.203),'olive',b=.003)
        g.box(face+Z*s*.096+Y*.026,(.184,.071,.015),'slate',b=.003)
    g.box(face+Y*.066,(.187,.018,.204),'iron',b=.009)
    g.box(face+Y*.039+Z*.008,(.136,.04,.094),'pitch',b=.005)
    for j in range(4):
        q=face+X*(j-1.5)*.032+Y*.012
        g.box(q,(.029,.028,.062),'ivory' if j!=1 else 'fade',b=.003)
        g.pin(q-Y*.016,Y,.009,.011,'copper',7)
    for j in range(2):
        q=face+X*(j-.5)*.089+Y*.028-Z*.102
        g.pin(q,Z,.02,.037,'nickel',6,False)
        g.pin(q-Z*.023,Z,.016,.033,'tape',8)
        end=trunk(5+j,q.z-.165)
        way=[q-Z*.03,q-Z*(.136+.043*j),q-X*.069+Y*.02-Z*(.21+.036*j),
             end-Y*.041-Z*.064,end]
        g.tube(spline(way,4),.011,'earth' if j else 'pitch',7,X)
    joint=face+Z*.098-Y*.015
    g.pin(joint,X,.013,.21,'oxide',9)
    for side in (-1,1):
        g.pin(joint+X*side*.068,X,.017,.042,'nickel',9)
    deposit(g,joint-X*.091+Z*.011,joint+X*.093+Z*.009,.047,.027,Z,'rime',ns=7)
    g.finish()
    h=Batch('broken_hasp')
    mid=joint-Z*.102
    h.box(mid,(.196,.017,.213),'old_dip',b=.006)
    h.box(mid-Y*.009,(.173,.008,.193),'olive',b=.003)
    h.box(mid-Y*.014+Z*.024,(.107,.006,.055),'enamel',b=.002)
    lettering(h,mid-Y*.018+Z*.027,X,Z,'B2',.04,'iron')
    for i in range(3):
        h.bar(mid-Y*.014-Z*(.024+.014*i)-X*.047,mid-Y*.014-Z*(.024+.014*i)+X*.05,
              .01,.008,'iron',Z)
    split=[(-.094,-.072),(-.048,-.065),(-.059,-.056),(-.038,-.014),(-.016,-.011)]
    for (x,y),(a,b) in zip(split,split[1:]):
        h.bar(mid+X*x+Z*y-Y*.014,mid+X*a+Z*b-Y*.014,.005,.004,'oxide',X)
    h.box(mid-Z*.102-Y*.012,(.039,.035,.033),'primer',b=.004)
    h.pin(mid-Z*.11-Y*.027,Y,.011,.009,'tin',8)
    pts=h.v
    def flap(f):
        lift=.507+.061*sin(f*.38)+.141*recoil(f-3)+.034*sin(f*.92)
        rot=Quaternion(X,-lift)
        return [joint+rot@(p-joint) for p in pts]
    h.v=flap(0)
    animate(h,flap,2)

def granular_ice():
    """Jagged windbreaks, remnant skins and pencil icicles. These project
    from contacts, not a uniform frost shell over the complete structure."""
    R.seed(SEED+1105)
    g=Batch('frost_lips')
    a=V(base.GUYS[0])
    d=unit(V(base.GUY_HEADS[0])-a)
    u=unit(d.cross(Z))
    l=Z.cross(u)
    top=a-Z*.138
    # An old frozen layer with flaky new snow over the left shoulder.
    for j in range(3):
        p=top-l*(.413-.013*j)-u*.267+Z*(.073+.025*j)
        deposit(g,p-u*.069,p+u*(.277-j*.044)+l*.019,.046,.021,
                unit(Z-l*.62),'rime' if j==0 else 'snow',ns=11,rough=.36)
    for j in range(21):
        x=U(-.304,.324)
        p=top+u*x-l*U(.388,.405)+Z*U(.049,.114)
        ang=-l*U(.58,.85)-u*U(.4,.94)
        end=p+ang*U(.021,.058)+Z*U(-.012,.011)
        g.tube([p+l*.009,p.lerp(end,.68),end],[U(.013,.021),.011,.004],
               'rime' if j%3 else 'snow',5,Z)
    # Crust and rough angular chips on the shadow-facing base cleats.
    for i in (0,2):
        o=leg(i,LOW)+X*.15-Y*.15
        g.pin(o+Z*.052,Z,.024,.013,'dipped',6,False)
        deposit(g,o-X*.05+Z*.043,o+X*.022+Z*.056,.043,.022,Z,'snow',ns=7)
    # Feathered scales on three exposed diagonals at the opening beyond the hut.
    for j,t in ((0,.444),(1,.24),(2,.578),(3,.592),(4,.316)):
        p=leg(0,LOW+STEP*j)
        q=leg(1,LOW+STEP*(j+1))
        axis=unit(q-p)
        d=perp(axis,-X-Y*.42)
        o=p.lerp(q,t)-Y*.041
        for n in range(9):
            u0=o+axis*U(-.124,.113)+d*.012
            tip=u0+d*U(.035,.081)-X*.019
            w=U(.009,.022)
            g.tube([u0,u0.lerp(tip,.67),tip+Z*U(-.012,.002)],[w,w*.68,.001],
                   'rime' if n%3 else 'snow',5,Z)
    g.finish()

def build():
    global collection
    R.seed(SEED)
    collection=bpy.data.collections.new('MAST')
    bpy.context.scene.collection.children.link(collection)
    palette()
    footings()
    steelwork()
    ladder()
    feeders()
    loop()
    stays()
    rime()
    foot_snow()
    jumpers()
    access_tags()
    ground_bar()
    iced_tabs()
    frost_feathers()
    termination_bar()
    tray_elbow()
    anchor_patina()
    frozen_fittings()
    bay_marks()
    service_braid()
    safety_labels()
    lock_wire()
    weather_edges()
    field_repairs()
    hanging_bond()
    cable_dressing()
    fall_protection()
    splice_cabinet()
    granular_ice()
