"""Tern / notebook, free keeper, drink bag. Local dimensions in mm, ship in m.
S4 and S5 share a 252 frame take. Only the three roots are in ship space.
"""
import bpy, base, math, random
import region_log_marks as marks
from math import pi, sin, cos, sqrt, exp, radians, atan2
from mathutils import Vector as V, Euler, Matrix
import numpy as np

SEED=27411
N_PAGES=32
N_COILS=16
N_STITCHES=24
N_FIBRES=3
N_BURRS=96
N_FOAM=31
N_DROPS=22
N_KNURLS=22
N_CORNER=23
N_RIBS=12
N_SCARS=17
N_CORD=124
N_SIDES=18
NX,NZ=99,149
PAGE_TAKE=[(1,.47),(47,.17),(105,.34),(151,.14),(181,.25),(194,.96),(211,.18),(225,.39),(252,.24)]
CATCH=186
TAU=2*pi
W,D,H=[1000*x for x in base.BOOK_SIZE]
EYE=V((-W/2+10,0,-H/2+10))
PIN=V(base.CLIP)*1000
M={}
ZERO=(0,0,0)

def obj(name,data=None,parent=None,p=ZERO):
    ob=bpy.data.objects.new('LOG_'+name,data)
    col.objects.link(ob)
    ob.parent=parent
    ob.location=p
    return ob

def mesh(name,parent,verts,faces,mat,smooth=False,p=ZERO):
    me=bpy.data.meshes.new('LOG_'+name)
    me.from_pydata(verts,[],faces)
    if mat: me.materials.append(M[mat])
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    me.update()
    return obj(name,me,parent,p)

def grids(nx,nz):
    return [(i,i+1,i+nx+1,i+nx) for j in range(nz-1) for i in range(j*nx,(j+1)*nx-1)]

def bevel(o,w,s=3):
    if w:
        b=o.modifiers.new('Rolled edges','BEVEL')
        b.width=w
        b.segments=s
        b.harden_normals=True
        n=o.modifiers.new('Faces','WEIGHTED_NORMAL')
        n.keep_sharp=True
    return o

def box(name,parent,p,d,mat,b=0,rot=ZERO):
    vs=[(x*d[0]/2,y*d[1]/2,z*d[2]/2) for z in (-1,1) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    o=mesh(name,parent,vs,[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,4+i) for i in range(4)],mat,False,p)
    o.rotation_euler=rot
    return bevel(o,b)

def rings(n,m,loop=False):
    return [(j*n+i,j*n+(i+1)%n,((j+1)%m)*n+(i+1)%n,((j+1)%m)*n+i)
            for j in range(m if loop else m-1) for i in range(n)]

def turned(name,parent,p,profile,mat,n=32,rot=ZERO,closed=False):
    vs=[(r*cos(TAU*i/n),r*sin(TAU*i/n),z) for r,z in profile for i in range(n)]
    fs=rings(n,len(profile),closed)
    if not closed: fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    o=mesh(name,parent,vs,fs,mat,True,p)
    if not closed:
        for f in o.data.polygons[-2:]: f.use_smooth=False
    o.rotation_euler=rot
    return o

def cyl(name,parent,p,r,h,mat,b=.2,n=32,rot=ZERO):
    v=h/2
    b=min(b,h*.33)
    return turned(name,parent,p,[(r-b,-v),(r-.2*b,-v+.18*b),(r,-v+b),(r,v-b),(r-b*.25,v-b*.25),(r-b,v)],mat,n,rot)

def tubeverts(path,r,n,loop=False,axis=(0,1,0)):
    points=list(map(V,path))
    side=V(axis)
    vs=[]
    for i,p in enumerate(points):
        t=(points[(i+1)%len(points) if loop else min(len(points)-1,i+1)]-points[i-1 if loop else max(0,i-1)]).normalized()
        if abs(side.dot(t))>.985: side=V((1,0,0)) if abs(t.x)<.8 else V((0,0,1))
        w=t.cross(side).normalized()
        side=w.cross(t)
        rad=float(r[i] if isinstance(r,list) else r)
        for j in range(n):
            a=TAU*j/n
            vs.append(p+rad*(side*cos(a)+w*sin(a)))
    return vs

class Bundle:
    def __init__(self): self.v=[]; self.f=[]
    def line(self,path,r,n=8,loop=False,axis=(0,1,0)):
        start=len(self.v)
        v=tubeverts(path,r,n,loop,axis)
        self.v.extend(v)
        self.f.extend(tuple(start+i for i in f) for f in rings(n,len(path),loop))
        if not loop:
            self.f.extend([tuple(reversed(range(start,start+n))),tuple(range(start+len(v)-n,start+len(v)))])
    def make(self,name,parent,mat):
        return mesh(name,parent,self.v,self.f,mat,True)

def tube(name,parent,path,r,mat,n=10,loop=False):
    q=Bundle()
    q.line(path,r,n,loop)
    return q.make(name,parent,mat)

def mat(name,color,rough=.5,metal=0.,grain=0.,alpha=1.):
    m=M[name]=bpy.data.materials.new('LOG_'+name)
    m.use_nodes=True
    t=m.node_tree
    nodes,link=t.nodes,t.links.new
    b=nodes.get('Principled BSDF')
    def setv(s,v): b.inputs[s].default_value=v
    setv('Base Color',(*color,1)); setv('Roughness',rough); setv('Metallic',metal)
    setv('Alpha',alpha)
    if grain:
        coord=nodes.new('ShaderNodeTexCoord')
        def noise(scale):
            a=nodes.new('ShaderNodeTexNoise')
            a.inputs['Scale'].default_value=scale
            a.inputs['Detail'].default_value=3.
            link(coord.outputs['Object'],a.inputs['Vector'])
            return a.outputs[0]
        low=noise(.16)
        high=noise(2.8)
        c=nodes.new('ShaderNodeMixRGB')
        c.inputs[1].default_value=(*(i*.64 for i in color),1)
        c.inputs[2].default_value=(*(i*1.24 for i in color),1)
        link(low,c.inputs[0]); link(c.outputs[0],b.inputs['Base Color'])
        f=nodes.new('ShaderNodeMath'); f.operation='MULTIPLY_ADD'
        f.inputs[1].default_value=.42; f.inputs[2].default_value=rough-.21
        link(low,f.inputs[0]); link(f.outputs[0],b.inputs['Roughness'])
        bm=nodes.new('ShaderNodeBump')
        bm.inputs['Strength'].default_value=.46
        bm.inputs['Distance'].default_value=grain*.001
        link(high,bm.inputs['Height']); link(bm.outputs[0],b.inputs['Normal'])
    return b

def palette():
    mat('Linen',(.104,.192,.206),.76,0,.2).inputs['Sheen Weight'].default_value=.22
    mat('Faded warp',(.552,.367,.19),.81,0,.151)
    mat('Black tape',(.03,.036,.039),.65,0,.1)
    mat('Paper',(.79,.731,.567),.79,0,.07)
    mat('Leaf',(.8,.76,.614),.75,0,.133)
    mat('Cut pulp',(.334,.263,.16),.82,0,.18)
    mat('Board',(.425,.32,.194),.8,0,.1)
    mat('Steel',(.51,.49,.424),.26,.88,.02)
    mat('Brass',(.52,.245,.071),.34,.71,.034)
    mat('Graphite',(.041,.046,.059),.32,.36,.024)
    mat('Thread',(.456,.071,.028),.72,0,.206).inputs['Sheen Weight'].default_value=.195
    mat('Tag',(.72,.39,.055),.64,0,.101)
    mat('Sky',(.22,.43,.484),.58,0,.04)
    mat('Ink',(.022,.046,.09),.55)
    mat('Selvedge',(.38,.314,.218),.72,0,.18)
    mat('Cord',(.51,.417,.291),.74,0,.21)
    foil=mat('Laminate',(.721,.708,.651),.253,.718,.012)
    foil.inputs['Coat Weight'].default_value=.24
    foil.inputs['Coat Roughness'].default_value=.217
    import craft
    # Beer absorption from the actual die thickness at every vertex. The
    # shot contract rules out a volume, including inside a little pouch.
    M['Coffee']=craft.broth('LOG_Coffee',depth_tint=0,oil=0,ripple=0,ior=1.337)
    mat('Adapter',(.714,.689,.58),.34,0,.012)
    silicone=mat('Silicone',(.692,.736,.68),.152,0,.004,.21)
    silicone.inputs['Coat Weight'].default_value=.55
    silicone.inputs['Coat Roughness'].default_value=.117
    silicone.inputs['Transmission Weight'].default_value=.62
    silicone.inputs['IOR'].default_value=1.408
    mat('Clamp',(.019,.129,.513),.27,0,.014)

def sync(block,linear=False):
    act=block.animation_data.action
    if not act.name.startswith('LOG_'): act.name='LOG_'+act.name
    if linear:
        for f in act.fcurves:
            for k in f.keyframe_points: k.interpolation='LINEAR'
    base.sync(block,'S4')

def pose(f):
    u=(f-96)/90
    a=f-CATCH
    recoil=(a+sqrt(a*a+8))/132
    pos=V(base.BOOK)*1000+V((13+11*u-25*recoil,-51*u+32*recoil,5+12*u-30*recoil))
    ang=Euler((.105+.045*u+.09*recoil,.046+.253*u-.378*recoil,-.085-.029*u-.221*recoil))
    return pos,ang

def animate():
    for f in CORD_FRAMES:
        p,e=pose(f)
        book.location=p*.001
        book.rotation_euler=e
        for k in ['location','rotation_euler']: book.keyframe_insert(k,frame=f)
    sync(book,True)
    for f in [1,252]:
        u=(f-138)/251
        bulb.location=V(base.BULB)+V((-.002,0,-.015))+V((.066,.014,.043)).normalized()*(.08*u)
        bulb.rotation_euler=(.435-1.55*u,-.275+1.012*u,-.112-.948*u)
        for k in ['location','rotation_euler']: bulb.keyframe_insert(k,frame=f)
    sync(bulb,True)

# Punched strip at left. The clipped arch at lower left leaves the metal eye free.
BIND_Z=tuple(-77+11*i for i in range(N_COILS))
LEAF_THICK=.19

def shape_rel(o,name,coords,values):
    o.shape_key_add(name='Rest')
    k=o.shape_key_add(name=name,from_mix=False)
    k.data.foreach_set('co',np.array(coords,'f').ravel())
    keys=o.data.shape_keys
    keys.name=o.name+' flex'
    for f,val in values:
        k.value=val
        k.keyframe_insert('value',frame=f)
    sync(keys)

def solid(o,d):
    a=o.modifiers.new('Gauge','SOLIDIFY')
    a.thickness=d
    a.offset=-1
    return o

def stock():
    """Individual displaced stock edges share a compressed core."""
    vs,fs,mi=[],[],[]
    for i in range(N_PAGES):
        dx=rng.uniform(-.53,.53)
        dz=rng.uniform(-.51,.51)
        bias=rng.uniform(-.46,.46)
        y=-5.75+.28*i
        if i in (0,2,5,7):
            dx+=(-.28,1.61,.92,1.2)[(0,2,5,7).index(i)]
            dz+=(1.49,-1.75,1.17,-1.02)[(0,2,5,7).index(i)]
            bias+=.87 if i in (0,7) else -.64
        contour=[(-73,-80.5),(-69,-81.6),(-62,-82.6),(-55.9,-86.2),(-56,-98.5)]
        contour+=[(-57+129*j/9,-98.5+rng.uniform(-.18,.18)) for j in range(1,10)]
        contour+=[(73+rng.uniform(-.12,.12),-97+194*j/13) for j in range(14)]
        contour+=[(72-144*j/10,98.5+rng.uniform(-.16,.16)) for j in range(11)]
        contour+=[(-73,97)]
        ix=len(vs)
        n=len(contour)
        variation=rng.uniform(0.,1.)
        for j in range(2):
            for x,z in contour:
                lift=(.34*sin(z*.078+i*.21)+.22*cos(x*.081+i*.05))*(x+73)/146.
                if i<6:
                    # Slightly splayed at the free edge, compressed at the binding.
                    lift-=(1-i/6.)**2*((x+73)/146)**3*(.84+1.18*(z/99)**6)
                vs.append((x+dx+z*.006*bias,y+.25*j+lift,z+dz-x*.006*bias))
        # the punched half of the text block is inset under the next leaf
        fs.extend([tuple(ix+j for j in range(n)),tuple(ix+n+j for j in reversed(range(n)))])
        mi.extend([0,0])
        for j in range(n):
            a=ix+j; b=ix+(j+1)%n
            fs.append((a,a+n,b+n,b))
            mi.append(1 if variation>.65 else 0)
    o=mesh('Sewn stock • 32 edges',book,vs,fs,'Paper')
    o.data.materials.append(M['Board'])
    o.data.polygons.foreach_set('material_index',np.asarray(mi,'i'))

def paper_xy(first):
    xs=[-73,-71.6,-69.35,-68.7,-63.1,-62.4,-59.35]+list(np.linspace(-55,53,28))+list(np.linspace(54.5,73,N_CORNER))
    zs=[-98.5,-94,-90,-87,-84,-82]
    for z in BIND_Z:zs.extend([z-3.46,z+3.46])
    if first:
        # The lower silhouette rolls through nearly a right angle at
        # peak lift. Sample that curl on a finer grid, up to the binding.
        xs=sorted(xs+list(range(11,52,4)))
        zs[:6]=list(np.linspace(-98.5,-80.46,25,endpoint=False))
        xs[4:4]=[-67.55,-64.29]
        for z in BIND_Z:zs.extend([z-2.24,z+2.24])
    zs.extend([94,98.5])
    # Extra divisions on the free corners without multiplying the page count.
    add=np.linspace(78,98.5,N_CORNER) if first else np.linspace(-98.5,-80,N_CORNER)
    zs=sorted(set(zs+list(add)))
    xx=[]
    for j,z in enumerate(zs):
        for i,x in enumerate(xs):
            # Clear the metal grommet and scallop its margin.
            zz=z
            if z < -80.46:
                x+=max(0.,-80.46-z)**.672*max(0,(-x-41)/18.35)*.94
            if x in (-73,73): x=x+(.18*sin(zz*.129)+.1*cos(zz*.645))
            if x< -62:
                x+=.13*sin(zz*.26)+.08*sin(zz*1.27)
                zz+=.093*cos(x*.73+zz*.65)
            # A few slots are elongated from repeated turning.
            if i==3:
                x-=.63*exp(-((z-84)/7.6)**2)+.76*exp(-((z+73)/6.4)**2)
            if first and 3<=i<=6:
                d=z-min(BIND_Z,key=lambda e:abs(e-z))
                if abs(d)<3.5:
                    if abs(d)>3.4 and i in (3,6):
                        x+=(1 if i==3 else -1)*(.47+.14*sin(z))
                        zz-=math.copysign(.53+.19*cos(z),d)
                    x+=.155*sin(.49*z+i)
                    zz+=.12*sin(3.1*i+z*.19)
            if z>98:
                zz+=.15*sin(.26*x)+.085*sin(1.12*x)
            if z<-98:
                zz+=.19*sin(.273*x+.21)+.093*sin(x*.66)
            xx.append((x,zz))
    faces=[]
    for j in range(len(zs)-1):
        hole=any(abs((zs[j]+zs[j+1])/2-z)<3.45 for z in BIND_Z)
        for i in range(len(xs)-1):
            if 3<=i<(6 if first else 4) and hole: continue
            a=j*len(xs)+i
            if i<(8 if first else 6) and zs[j+1]<-80.45:continue
            faces.append((a,a+1,a+1+len(xs),a+len(xs)))
    return xx,faces

def bend(x,z,first,amount):
    # Finite radius diagonal crease rather than a reflected triangle lying on the paper.
    u=max(0.,(x+73)/146)
    v=(z+98.5)/197
    y=-6.73-.58*sin(.053*x+.021*z)*u-.46*sin(.08*z-.034*x)*u
    y-=.64*exp(-((x+65)/6.)**2)
    y-=u**3*(1.6+2.4*v*v)
    # The splayed signatures preload the two lowest leaves. Each keeps
    # its own clearance at the free edge and at the punched side.
    y-=1.31*exp(-((z+93.)/28)**2-((x-21.)/39)**4)
    if first:
        y-=.51*exp(-((x+68.)/10)**2)
        y-=.56+1.75*u+.57*cos(.04*x+.036*z)*u
        y-=.55*u+.91*u**1.52*sin(.087*x+.064*z+.41*sin(z*.13))
        y-=u**2*.63*cos(x*.171-.042*z)
        # Finger dents on the free margin, with a shallower crease where the
        # fold used to be. All offsets expressed in the unrolled paper.
        y-=1.42*exp(-((x-69)/4.6)**2-((z+18)/12)**2)
        y+=.97*exp(-((x+z-144.)/1.56)**2)
        y-=1.1*exp(-((x-z-140.)/3.68)**2)
        y-=.58*sin(.98*z+.14*x)*exp(-((x+65.5)/5.5)**2)
        # Tension checks this corner first, then a short wave of the loose leaf.
        # The free corner rolls around a diagonal. A bend, rather than
        # a straight pull out of plane, keeps the length of the edge.
        q=max(0.,(.71*x-.704*z)-76.5)
        theta=.006+.037*amount
        edge=q*theta
        y-=(1-cos(edge))/theta
        delta=q-sin(edge)/theta
        x-=.71*delta
        z+=.704*delta
        y-=.94*u**4*sin(.11*z)+1.43*(u*v)**4
        y-=.16*cos(.238*x+.14*z)*u*u+.31*sin(x*.11-z*.053)*u**2
        # A compressed crease near the punched strip and local edge ruckles.
        y-=.26*sin(.68*z+.41)*exp(-((x+72)/5)**2)
        y-=.57*exp(-((x-67)/3.18)**2)*(.67+.25*sin(z*.4))
    else:
        flap=max(0.,(.68*x-.73*z)-81.)
        y-=amount*.0041*flap**2
        x-=amount*.00047*flap**2
        z+=amount*.00051*flap**2
        x+=1.24*u
        z-=1.52
    sign=1 if first else -1
    fold=(x+sign*z-(149.2 if first else 158.3))*.707107
    if fold>0:
        r=1.55 if first else .93
        stop=(2.69+.11*sin((x-z)*.1)+.045*amount) if first else 2.85
        a=min(stop,fold/r)
        extra=max(0.,fold-stop*r)
        h=r*(1-cos(a))+extra*sin(a)
        offset=(r*sin(a)+extra*cos(a)-fold)*.707107
        y-=h
        x+=offset
        z+=sign*offset
    return x,y,z

def flyleaf(first):
    pts,fs=paper_xy(first)
    o=mesh('Watch 047' if first else 'Next leaf',book,[bend(x,z,first,0) for x,z in pts],fs,'Leaf' if first else 'Paper',True)
    solid(o,LEAF_THICK)
    if first:
        marks.stock_uv(o,[(.5+x/146,.5+z/197) for x,z in pts])
        marks.record(M['Leaf'])
        # A dry ball point compresses the paper. Catch the pressure on
        # the edges of the strokes without thickening the lettering.
        tree=M['Leaf'].node_tree
        sheet=tree.nodes['Principled BSDF']
        countersink=tree.nodes.new('ShaderNodeBump')
        countersink.inputs['Distance'].default_value=.000054
        countersink.inputs['Strength'].default_value=.64
        tree.links.new(tree.nodes['LOG_Watch 047'].outputs[0],countersink.inputs['Height'])
        tree.links.new(sheet.inputs['Normal'].links[0].from_socket,countersink.inputs['Normal'])
        tree.links.new(countersink.outputs[0],sheet.inputs['Normal'])
        soften_material('Leaf',(.84,.784,.616),.089)
        shape_rel(o,'Air',[bend(x,z,True,1) for x,z in pts],
                  PAGE_TAKE)
    # The dark mouths continue into the board, visible between the binding wires.
    if not first:
        shape_rel(o,'Return leaf',[bend(x,z,False,1) for x,z in pts],
                  [(1,.1),(63,.29),(147,.067),(185,.06),(198,.86),(214,.25),(252,.125)])
        v,f=[],[]
        for z in BIND_Z:
            q=len(v)
            for y,s in ((-6.8,1),(-5.95,.94)):
                for dx,dz in [(-2.8,-3.61),(2.8,-3.61),(2.8,3.61),(-2.8,3.61)]:
                    v.append((-65.9+dx*s,y,z+dz*s))
            f.extend([(q+j,q+(j+1)%4,q+4+(j+1)%4,q+4+j) for j in range(4)])
            f.append(tuple(q+4+j for j in range(4)))
        o=mesh('Die-cut slots',book,v,f,'Cut pulp')
        o.data.materials.append(M['Black tape'])
        for face in list(o.data.polygons)[4::5]:face.material_index=1

def tape_in():
    # Destructive readout clipped from an earlier correlation pass. A single
    # strip of tape holds the thermogram down. The free end takes a curl.
    p=marks.Print(33,20,12,(190,205,192))
    ink=(48,57,62)
    p.type(-14,5.6,'A/B 60 M',1.93,ink,.173,.21)
    p.rect(-14,4.05,28,.4,ink)
    for j in range(7):p.rect(-14+j*4.5,-7.7,.14,10,(155,163,144))
    p.rect(-14,-5.81,28,.22,(129,144,139))
    trace=[]
    for a in np.linspace(-14.,14.,135):
        t=(a-4.4)*1.59
        trace.append((a,-5.31+7.46*np.sinc(t/pi)+.28*cos(a*12.53)+.18*sin(a*3.61)))
    p.stroke(trace,ink,.462,.91)
    p.stroke([(10,4.4),(7.,1.8),(6.7,-.6)],(162,53,29),.46,.91)
    mat('Thermal paper',(.74,.69,.61),.78,0,.137)
    p.pack('Correlation peak',M['Thermal paper'],6)
    mat('Adhesive',(.67,.454,.169),.344,0,.061,.56)
    # Derive the carrier surface from the actual triangles on the flexed page.
    leaf=bpy.data.objects['LOG_Watch 047']
    from mathutils.bvhtree import BVHTree
    faces=[f.vertices[:] for f in leaf.data.polygons]
    states=[BVHTree.FromPolygons([v.co for v in k.data],faces) for k in leaf.data.shape_keys.key_blocks]
    for tape in (False,True):
        u,v=plane(21,15)
        a=5.8*u+6.5+1.15*v if tape else 16.5*u
        b=3.85*v+10.12-.32*u+.22*np.sin(u*19)*v**12 if tape else v*10+.18*np.cos(u*33)*v**10
        x,z=39+a-.13*b,-61+b+.13*a
        lift=.236+.21*np.sin(x*.31+z*.33)**2+.8*np.maximum(0,-v)**2+1.44*np.maximum(0,(u-v-1.12))**2
        if tape:lift=.213+.34*np.clip(1-v*3,0,1)+.11*np.sin(u*4.71+v*.28)**2
        def conform(t):
            pts=[]
            for X,Z,L in zip(x.ravel(),z.ravel(),lift.ravel()):
                hit=states[t].ray_cast((X,-90.,Z),(0.,1.,0.))[0]
                pts.append((X,hit.y-L,Z))
            return pts
        o=mesh('Amber tape' if tape else 'Trace slip',book,conform(0),grids(21,15),'Adhesive' if tape else 'Thermal paper',True)
        marks.stock_uv(o,list(zip((u.ravel()+1)*.5,(v.ravel()+1)*.5)))
        shape_rel(o,'Page curl',conform(1),PAGE_TAKE)
        solid(o,.069 if tape else .164)

def index_tabs():
    for i,(x,z,angle) in enumerate([(-19,99,-.11),(45,98,.087)]):
        y=.65-3.75*i
        path=[(-13,-10),(13,-10),(13,9),(12.6,10),(11.9,10.6)]
        if i:
            path+=[(2.6+3.64*cos(pi*j/18),10.6-3.64*sin(pi*j/18)) for j in range(19)]
        path+=[(-11.5,10.6),(-13,9.1)]
        vs=[(a,h+.004*a*b,b) for h in (-.23,.23) for a,b in path]
        n=len(path)
        fs=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
        fs+=[(j,n+j,n+(j+1)%n,(j+1)%n) for j in range(n)]
        o=mesh('Payout • bite' if i else 'Channel index',book,vs,fs,'Tag' if i else 'Sky',p=(x,y,z))
        o.rotation_euler=(.085,.087 if i else -.062,angle)
        bevel(o,.11,2)
        a=Bundle()
        for j in range(i+1):
            a.line([(-8+j*1.7,-.77,4),(-7.5+j*1.7,-.77,8)],.39,6)
        a.make('Tab tallies',o,'Ink')

# ---- Covers, clasp and repaired wire binding -----------------------------
def roundcorners(w,h,r,res=8):
    return [(sx*(w*.5-r)+r*cos(a),sz*(h*.5-r)+r*sin(a)) for j,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for a in np.linspace(j*pi*.5,(j+1)*pi*.5,res+1)]

def canvas_board(y,index):
    # Rounded boards and a true through-hole for the corner grommet.
    outer=roundcorners(W,H,4.12)
    edge=[]
    for j,(x,z) in enumerate(outer):
        a,b=outer[(j+1)%len(outer)]
        n=max(1,round(math.hypot(a-x,b-z)/5.5))
        edge.extend([(x+(a-x)*k/n,z+(b-z)*k/n) for k in range(n)])
    n=len(edge)
    ex,_,ez=EYE
    v=[]
    e=.775
    for radius,t,offset in [(4.39,None,-e),(None,.55,-e),(None,.16,-.68),(None,0,-.31),
                            (None,0,.26),(None,.15,.61),(None,.57,e),(4.39,None,e)]:
        for x,z in edge:
            if radius:
                h=radius/math.hypot(x-ex,z-ez)
                a,b=ex+h*(x-ex),ez+h*(z-ez)
            else:
                a=x*(1-2*t/W);b=z*(1-2*t/H)
            v.append((a,y+offset,b))
    # Circumference runs CCW on the page, so the top plane is front-facing for -Y.
    faces=[tuple(reversed(f)) for f in rings(n,8,True)]
    o=mesh('Cloth board '+str(index+1),book,v,faces,'Linen',True)
    for i in [0,6]:
        for face in o.data.polygons[n*i:n*(i+1)]: face.use_smooth=False

def cover_patch():
    # A palm-sized pile field with rounded woven tape edges, hand-stitched on the back.
    patch=obj('Mooring pad',None,book,(9,6.56,-56))
    patch.rotation_euler.y=.019
    box('Hook tape edge',patch,(0,.38,0),(90,1.25,51),'Graphite',.53)
    box('Pile underlay',patch,(0,1.05,0),(84,1.23,45),'Black tape',.57)
    selvedge=Bundle()
    wear=Bundle()
    for z in (-24,24):
        for j in range(N_STITCHES):
            x=-42+3.55*j
            selvedge.line([(x,.89,z),(x+1.12,1.31,z+rng.uniform(-.26,.23)),(x+2.41,.9,z)],.25,5)
    for x in (-43.5,43.5):
        for j in range(13):
            z=-22+3.56*j
            selvedge.line([(x,.9,z),(x,1.4,z+1.12),(x,.9,z+2.47)],.25,5)
    for j in range(138):
        x=rng.uniform(-42,42); z=rng.uniform(-23,23)
        wear.line([(x,1.5,z),(x+.34,2.2,z+.32),(x+.87,1.59,z+.45)],.215,4)
    selvedge.make('Patch stitches',patch,'Selvedge')
    # Compression has buffed one corner smooth. Pale lint gathers on its
    # boundary where the mating strip was pulled away, not across the field.
    mat('Hook nylon',(.096,.098,.095),.82,0,.29).inputs['Sheen Weight'].default_value=.31
    pile=mat('Loop backing',(.086,.082,.073),.74,0,.31)
    pile.inputs['Sheen Weight'].default_value=.34
    tree=M['Loop backing'].node_tree
    base_colour=pile.inputs['Base Color']
    dye=base_colour.links[0].from_node
    # The strip is burnished irregularly along the direction of removal.
    abrasion=tree.nodes.new('ShaderNodeValToRGB')
    abrasion.color_ramp.elements[0].position=.37
    abrasion.color_ramp.elements[0].color=(.052,.051,.048,1)
    abrasion.color_ramp.elements[1].position=.651
    abrasion.color_ramp.elements[1].color=(.096,.088,.079,1)
    pattern=dye.inputs[0].links[0].from_socket
    pattern.node.inputs['Scale'].default_value=.36
    tree.links.new(pattern,abrasion.inputs[0])
    tree.links.new(abrasion.outputs[0],base_colour)
    wear.make('Hook pile',patch,'Hook nylon')
    lining=next(k for k in patch.children if 'underlay' in k.name)
    lining.data.materials[0]=M['Loop backing']
    lint=Bundle()
    r=random.Random(605)
    for j in range(56):
        x=r.uniform(-40,-26) if j<27 else r.uniform(-38,41)
        z=r.uniform(-21,-8) if j<27 else r.choice([-1,1])*r.uniform(18,23)
        length=r.uniform(.6,3.81)
        lint.line([(x-t*length,1.42+sin(pi*t)*1.3,z+t*1.5+.36*sin(t*5)) for t in (0,.25,.7,1)],
                  [.16,.244,.189,.074],4)
    lint.make('Matted loops',patch,'Selvedge')
    # Four crossed passes through the peeled corner and through the cloth.
    tie=Bundle()
    for i in range(4):
        x=41.8-i*3.27
        z=-20-i*1.25
        tie.line([(x+1.75,.09,z-4.21),(x+.81,1.4,z-3.14),
                  (x-.69,1.78,z-.59),(x-2.35,1.32,z+1.47),(x-2.53,.31,z+1.63)],
                 [.21,.34,.31,.29,.13],6)
    tie.make('Patch repair',patch,'Faded warp')

def backplate():
    # Reverse-transfer strip with the last digit abraded. S4 reads from +Y.
    p=marks.Print(94,26,7,(201,191,160))
    ink=(43,59,56)
    p.type(-42,-1,'TERN',8,ink,.152,.38)
    p.rect(-42,-4,39,.82,ink)
    p.type(-42,-9,'FLIGHT RECORD',2.83,ink,.155)
    p.rect(2,-10,.56,19,ink)
    p.write(8.4,-5.4,'P01',11.8,(21,38,61),.138,.078,.16)
    for j in range(57):
        x=rng.uniform(-47,45); y=rng.choice([-1,1])*rng.uniform(8,12)
        p.stroke([(x,y),(x+.75,y+.6)],(97,94,78),rng.uniform(.25,.88),.49)
    mat('Transfer',(.5,.45,.41),.71,0,.13)
    p.pack('Sleeve stamp',M['Transfer'],6.)
    v=[(x+(.45*sin(z*5.8)+.59*sin(z*.58))*(abs(x)/47)**12,6.79+.11*sin(.22*x+.08*z)+.083*cos(.21*x)+max(0,x+z-52)**1.42*.101,z+.24*cos(x*.95)) for z in np.linspace(-13,13,10) for x in np.linspace(-47,47,38)]
    o=mesh('Stowage label',book,v,[tuple(reversed(f)) for f in grids(38,10)],'Transfer',True,(-2,0,64))
    o.rotation_euler.y=.023
    marks.stock_uv(o,[(.5-x/94,.5+z/26) for x,y,z in v])
    solid(o,.27)

def textile():
    for j in range(2):canvas_board(D*.5-.78-1.64*j,j)
    cover_patch()
    backplate()
    # Back of the book. Cotton is scoured to its pale warp on the two
    # diagonal corners. Use the flat cut pattern directly as the UV chart.
    p=marks.Print(152,203,5,(87,120,121))
    h,w=p.a.shape[:2]
    z,x=np.mgrid[:h,:w]/5.
    x-=76;z-=101.5
    rand=np.random.default_rng(SEED+780)
    raw=rand.standard_normal((h,w))
    slub=raw*.33+np.sin(x*6.81+.11*z)*np.cos(z*6.97-x*.13)*.27
    edge=np.minimum(76-abs(x),101.5-abs(z))
    warp=np.clip(.48+slub+.24*np.cos(1.31*x+.42*z)+.14*np.sin(4.7*z),0,1)
    fade=np.exp(-np.maximum(edge,0)/2.51)*.69
    for i in (-1,1):
        fade+=1.56*np.exp(-((x-i*73)/13)**2-((z-i*99)/10)**2)
    worn=np.clip(fade*warp,0,1)
    p.a[:,:,:3]+=((slub*17+3.7*np.sin(.16*x+z*.09))[:,:,None]+worn[:,:,None]*np.array([131,79,42]))
    for j in range(2):
        p.stroke([(-72,98-j*196),(71,98-j*196)],(41,55,52),1.05,.66)
        p.stroke([(-73+146*j,-97),(-73+146*j,98)],(41,55,52),1.1,.7)
    p.pack('Flight linen',M['Linen'],3.)
    for panel in (o for o in col.objects if o.name.startswith('LOG_Cloth board')):
        marks.stock_uv(panel,[(.5+v.co.x/152,.5+v.co.z/203) for v in panel.data.vertices])
    # Folded tape corners rubbed through to the linen foundation.
    d=Bundle()
    for sx,sz in [(-1,-1),(1,1)]:
        for _ in range(19):
            a=rng.uniform(-.3,1.71)
            y=rng.uniform(3.35,6.05)
            d.line([(sx*(72+4*cos(a+t)),y+.47*t,sz*(97.5+4*sin(a+t))) for t in np.linspace(-.21,.23,5)],rng.uniform(.09,.31),5)
        for _ in range(15):
            x=sx*rng.uniform(65,74)
            z=sz*(98.8-rng.uniform(.1,1.1))
            d.line([(x,6.48,z),(x-sx*.4,6.63,z-1.1*sz),(x-sx*2,6.43,z-3*sz)],.134,5)
    d.make('Canvas rubs',book,'Board')
    # Broken waxed edge seam.
    s=Bundle()
    for z in (-98.1,98.1):
        for i in range(39):
            if i in (0,3,4,5,37):continue
            x=-71+3.64*i
            s.line([(x,6.43,z),(x+1,6.75,z+.11),(x+2.6,6.45,z)],.27,5)
    for x in (-72.8,72.8):
        for i in range(52):
            if i in (0,1,47,48):continue
            z=-94+3.6*i
            s.line([(x,6.43,z),(x+.083,6.75,z+1.52),(x,6.45,z+2.62)],.24,5)
    s.make('Cover seam',book,'Selvedge')

def bookblock():
    textile()
    stock()
    flyleaf(False)
    flyleaf(True)
    index_tabs()
    tape_in()

def eyelet():
    # Turned rolled brass washer and inner blackened return, between the two boards.
    turned('Crimped eye',book,EYE,
           [(4.33,-6.23),(6.68,-6.36),(7.17,-6.51),(7.13,-6.97),(6.81,-7.31),
            (6.25,-7.37),(4.69,-7.29),(4.06,-7.04),(3.78,-6.53),(3.78,-3.33),
            (3.94,-2.32),(4.58,-1.75),(5.37,-1.62),(6.59,-1.74),(7.05,-2.09),(7.05,-2.61),(6.78,-2.99),(4.31,-3.17)],
           'Brass',48,(pi/2,0,0),True)
    # The reinforcing washer extends onto the margin but doesn't fasten the leaves.
    turned('Canvas doubler',book,EYE,[(4.44,-3.44),(8.57,-3.41),(8.84,-3.21),(8.72,-2.61),(8.41,-2.41),(4.4,-2.5)],'Black tape',40,(pi/2,0,0),True)

def binding():
    h=Bundle()
    def loop(x0,x1,z,off=0):
        pts=[]
        for j,(x,y,r) in enumerate([(x1-3.8,5.4,3.8),(x0+7.12,2.08,7.12),(x0+7.12,-3.46,7.12),(x1-3.8,-6.78,3.8)]):
            for a in np.linspace(j*pi/2,(j+1)*pi/2,7):
                pts.append((x+(r+off)*cos(a),y+(r+off)*sin(a),z))
        return pts
    for i,z in enumerate(BIND_Z):
        x0=-83.25+rng.uniform(-.34,.17)
        x1=-65.58+rng.uniform(-.18,.25)
        for dz in (-1.48,1.48):
            turns=loop(x0,x1,z+dz+rng.uniform(-.115,.11))
            pull=.77 if i in (1,10,14) else .26
            turns=[(x+pull*.31*sin(k*.51+i),y+.31*cos(i*4.8+k*.32),
                    zz+pull*cos(k*.39+i*3.71)*abs(x-x1)/18.) for k,(x,y,zz) in enumerate(turns)]
            h.line(turns,.762+.046*cos(i*4.),10,True,(0,0,1))
        h.line([(x0,-.4,z-1.47),(x0-.32,-.33,z),(x0,-.4,z+1.48)],.8,9)
        if i:
            h.line([(-69.9,9.15,z-9.51),(-69.81,9.18,z-1.46)],.74,8)
    o=h.make('Twin loop wire',book,'Steel')
    mat('Darkened nickel',(.261,.254,.226),.36,.82,.04)
    o.data.materials.append(M['Darkened nickel'])
    for face in o.data.polygons:
        x,y,z=face.center
        if (z>67 or -58<z<-51 or 3<z<17 or y>2.8):
            face.material_index=1
    # A single damaged pitch wound with faded cord. The tied ends are still captive.
    t=Bundle()
    for i in range(4):
        z=-79.36+1.48*i
        path=loop(-83.2,-65.51,z,.68)
        t.line([(x+.2*sin(j*.44+i),y,z+.21*sin(.73*j+.63*i)) for j,(x,y,z) in enumerate(path)],.81,9,True,(0,0,1))
    for i in range(3):
        t.line([(-77+1.36*i+.69*cos(a),-10.68+1.55*cos(a),-77.24+3.4*sin(a)) for a in np.linspace(0,TAU,20,endpoint=False)],.71,8,True,(1,0,0))
    t.line([(-76,-11.4,-76),(-74,-12.31,-78),(-73,-12.54,-78.7),(-71,-12.43,-79.35),(-68.86,-10.22,-80.9),(-69,-8.64,-82.74)],.6,8)
    t.make('Vermilion binding graft',book,'Thread')
    eyelet()

# ---- Captive spring pen --------------------------------------------------

def spring_clip(p):
    # Formed clip has a rounded turned-under nose. Surface rubs expose nickel.
    q=obj('Clip seat',None,p)
    q.rotation_euler.z=-.052
    rails=[(62.5,-4.12,1.6),(61.8,-5.77,2.37),(61.4,-6.64,2.48),(60.4,-7.13,2.48),
           (59.7,-7.24,2.36),(56.1,-7.17,1.98),(36.3,-7.95,1.45),
           (28.7,-8.16,1.41),(25.97,-7.98,1.63),(24.96,-7.42,1.72),
           (24.94,-6.59,1.64),(25.33,-5.75,1.42),(26.4,-5.08,1.18),(27.25,-5.08,.91)]
    vs=[]
    for z,y,w in rails:
        vs.extend([(w*t,y+.31*t*t,z) for t in np.linspace(-1,1,9)])
    o=mesh('Fretted spring',q,vs,[f[::-1] for f in grids(9,len(rails))],'Brass',True)
    solid(o,.68)
    bevel(o,.14,2)
    seam=Bundle()
    for side in (-1,1):
        seam.line([(w*side,y+.24,z) for z,y,w in rails],.21,6,False)
    seam.make('Worn plating',q,'Steel')
    nick=Bundle()
    for j in range(N_SCARS):
        z=rng.choice((rng.uniform(28.,36.6),rng.uniform(54.9,59.4)))
        x=rng.uniform(-1.32,.94)
        line=[]
        for k in range(3):
            zz=z-.61*k
            yy=np.interp(zz,[28.7,36.3,56.1,59.7],[-8.16,-7.95,-7.17,-7.24])
            w=np.interp(zz,[28.7,36.3,56.1,59.7],[1.41,1.45,1.98,2.36])
            line.append((x+.11*k,yy+.3*(x/w)**2-.056,zz))
        nick.line(line,rng.uniform(.048,.205),5)
    nick.make('Clip abrasion',q,'Steel')
    cyl('Clip rivet',q,(0,-7.21,59.38),.96,.51,'Steel',.18,18,(pi/2,0,0))

def bungees(p):
    # Two loops return to brass end plates on the covers, clear of the paper.
    for j,(z,skew) in enumerate(((-31,-.19),(14,.13))):
        q=obj('Shock tie',None,p,(0,0,z))
        q.rotation_euler.y=skew
        side=1 if j else -1
        pts=[(-8.5,4.35,-1.37),(-7.19,-1.5,-1.22),(-6.1,-4.75,-1.12),(-4.8,-5.93,-.72)]
        pts+=[(6.73*cos(a),6.73*sin(a),.22+.7*sin(a)) for a in np.linspace(-2.,1.91,24)]
        pts+=[(-4.54,5.92,.43),(-7.11,5.44,.23),(-8.63,4.94,.32)]
        tube('Braided bungee',q,pts,1.21,'Thread' if j else 'Cord',12)
        tracer=Bundle()
        tracer.line([(7.85*cos(a),7.85*sin(a),.22+.7*sin(a)) for a in np.linspace(-1.93,1.86,24)],.26,6)
        tracer.make('Bungee tracer',q,'Board' if j else 'Graphite')
        # Crossed picks in the elastic, flattening where it presses the barrel.
        wrap=Bundle()
        for a in np.linspace(-1.83,1.34,32):
            braid=[]
            for t in np.linspace(-1.43,1.48,8):
                b=a+.083*t
                radius=6.73+1.17*cos(t)
                braid.append((radius*cos(b),radius*sin(b),.22+.7*sin(b)+1.21*sin(t)))
            wrap.line(braid,.139 if j else .111,4)
        wrap.make('Elastic picks',q,'Faded cotton underlay' if j else 'Selvedge')
        box('Tab root',q,(-9.51,5.92,0),(8.3,2.45,9),'Linen',.8)
        box('Bungee brass',q,(-7.99,6.18,0),(4.81,2.1,6.55),'Brass',.67)
        cyl('Keeper rivet',q,(-9.89,7.16,0),1.56,1.41,'Steel',.39,22,(pi/2,0,0))

def pen():
    mat('Faded cotton underlay',(.655,.208,.082),.682,0,.121)
    mat('Satin chrome',(.69,.683,.591),.375,.49,.018)
    p=obj('Ballpoint',None,book,(81.58,-.94,2.24))
    # The two captive elastics give a little as the tether comes taut.
    p.rotation_euler.y=.015
    for f,pitch,roll in [(1,-.046,.041),(113,-.065,.094),(183,-.079,.15),
                         (191,-.036,.021),(205,-.069,.109),(231,-.053,.084),(252,-.06,.093)]:
        p.rotation_euler.x=pitch
        p.rotation_euler.z=roll
        p.keyframe_insert('rotation_euler',frame=f)
    sync(p)
    turned('Pressurised barrel',p,ZERO,
           [(4.82,-58.4),(5.07,-58.1),(5.18,-56.35),(5.18,24.39),(5.24,24.9),(5.24,27.8),
            (5.13,28.64),(5.13,54.8),(4.97,56.2),(4.92,60.4),(4.48,62.4),(4.14,62.81)],
           'Satin chrome',40)
    cyl('Band',p,(0,0,27.1),5.44,2.98,'Graphite',.39)
    cyl('Cap shoulder',p,(0,0,29.02),5.37,1.01,'Steel')
    cyl('Cap lip',p,(0,0,55.9),5.21,1.26,'Steel')
    cyl('Chase',p,(0,0,60.8),4.91,1.52,'Brass')
    cyl('Push collar',p,(0,0,62.11),4.78,2.14,'Graphite',.34)
    cyl('Button',p,(0,0,65.55),3.51,5.73,'Steel',.6)
    cyl('Button rubber',p,(0,0,68.1),3.08,.74,'Black tape',.33)
    cyl('Grip',p,(0,0,-43.87),5.37,28.45,'Graphite',.34)
    r=Bundle()
    for j in range(N_RIBS):
        z=-54.28+j*1.64
        r.line([(5.35*cos(a),5.35*sin(a),z) for a in np.linspace(0,TAU,32,endpoint=False)],.34,6,True,(0,0,1))
    mat('Rubbed grip',(.153,.164,.167),.397,.13,.036)
    r.make('Grip checkering',p,'Rubbed grip')
    turned('Retracted point',p,ZERO,[(1,-68.46),(1.63,-68.21),(3.46,-62.55),(4.85,-59.61),
               (5.27,-58.85),(5.27,-57.23),(5.02,-56.84)],'Satin chrome',32)
    cyl('Return bore',p,(0,0,-68.48),.64,.11,'Graphite',.043,16)
    cyl('Nib ring',p,(0,0,-57.63),5.34,.69,'Brass')
    cyl('Ink mark',p,(0,0,-24.2),5.26,1.04,'Ink')
    # Parallel rubs from repeated stowage and two old ink spots, mostly
    # hidden under the lower keeper. No hard manufacturer's mark.
    scratch,ink=Bundle(),Bundle()
    rr=random.Random(SEED+163)
    for i in range(24):
        z=rr.choice([-23,11,31])+rr.uniform(-2.4,3.3)
        a=rr.uniform(-2.33,-.48)
        t=rr.uniform(.18,.51)
        scratch.line([(5.195*cos(a+k*t),5.195*sin(a+k*t),z+k*.71)
                     for k in np.linspace(0,1,5)],[.04,.09,.13,.096,.04],4)
    for i in range(2):
        a=-1.32-.24*i
        ink.line([(5.15*cos(a),5.15*sin(a),-27+.7*i+z) for z in (0,.39,.78)],
                 [.121,.38-.12*i,.15],5)
    scratch.make('Barrel wear',p,'Steel')
    ink.make('Old ink',p,'Ink')
    spring_clip(p)
    bungees(p)

# ---- Free flight ----------------------------------------------------------
# The keeper is a press-fitted braid between two snap shackles. Calculate
# centreline slack in free fall, roll the bend through the impulse, then save
# the swept sections as absolute keys (no hooks or live physics on the farm).
CORD_R=2.24
CORD_FRAMES=(1,14,28,42,56,70,84,98,112,125,139,149,159,167,174,179,182,184,186,
             188,190,193,197,202,209,217,227,239,252)
FERRULE_X=29.
RAIL_X=41.

def keeper_uv(o):
    # Interlaced four-over-four braid. One tracer picks up the warm repair colour.
    n=384
    y,x=np.mgrid[:n,:n]/n
    a,b=(x+y)*9,(x-y)*9
    top=(np.floor(a)+np.floor(b))%2==0
    strand=np.where(top,a,b)
    v=strand%1
    body=np.sin(v*pi)**.52
    thread=np.sin(v*10*pi)**2
    cross=np.where(top,b,a)%1
    lobe=1-(cross-.5)**2*.78
    ref=(.43+.57*body)*(.78+.22*thread)*lobe
    idx=np.floor(strand)%9
    basec=np.where((top & (idx==0))[:,:,None],(121,39,17),
               np.where((idx==4)[:,:,None],(73,70,46),(232,214,170)))
    pic=marks.Print(1,1,n,(255,255,255))
    pic.a[:,:,:3]=ref[:,:,None]*basec
    pic.pack('Nine carrier tracer',M['Cord'],5)
    tree=M['Cord'].node_tree
    node=tree.nodes.get('LOG_Nine carrier tracer')
    node.extension='REPEAT'
    bump=next(n for n in tree.nodes if n.type=='BUMP')
    bump.inputs['Strength'].default_value=.63
    bump.inputs['Distance'].default_value=.00041
    tree.links.new(node.outputs[0],bump.inputs['Height'])
    o.data.uv_layers.new(name='LOG_Carriers')
    uv=[]
    for i in range(N_CORD):
        for j in range(N_SIDES):
            uv.extend([((j+u)/N_SIDES,16*(i+v)/N_CORD) for u,v in ((0,0),(1,0),(1,1),(0,1))])
    o.data.uv_layers.active.data.foreach_set('uv',np.asarray(uv,'f').ravel())

def clip(name,par,p,extent):
    o=obj(name,None,par,p)
    # +X points along the pull, gate facing the crew. The spine clears the folded boards.
    r=9.84 if par==book else 11.3
    rear=extent-r
    path=[(r+r*cos(pi+i*pi/32),r*sin(pi+i*pi/32),0) for i in range(17)]
    path.extend([(rear+r*cos(-pi/2+i*pi/32),r*sin(-pi/2+i*pi/32),0) for i in range(33)])
    path.extend([(r+r*cos(pi/2+i*pi/32),r*sin(pi/2+i*pi/32),0) for i in range(16)])
    b=Bundle()
    b.line(path,1.48,12,True,(0,0,1))
    b.make(name+' bow',o,'Steel')
    rot=(0,pi/2,0)
    cyl(name+' gate',o,(extent*.5,-r,0),1.99,rear-r+3,'Graphite',.4,20,rot)
    cyl(name+' slide',o,(rear-1.45,-r,0),2.31,4.3,'Brass',.4,20,rot)
    for i in (-1,0,1): cyl('Machined groove',o,(rear-1.3+i,-r,0),2.39,.36,'Steel',.1,16,rot)
    cyl('Lock pin',o,(r+.44,-r-1.96,0),.85,.48,'Steel',.1,16,(pi/2,0,0))
    turned('Sling ferrule',o,(extent,0,0),[(2.1,-2.6),(2.9,-2.4),(3.48,-1.1),(3.48,3),
          (3.21,3.5),(3.16,4),(3.32,4.8),(3.34,7.45),(3,7.8),(2.61,7.86)],'Steel',24,rot)
    cyl('Black braid shoe',o,(extent+10,0,0),2.94,5.1,'Black tape',.6,24,rot)
    for i in range(3):
        cyl('Whipping',o,(extent+12.7+i*.62,0,0),2.54,.69,'Thread' if par==book else 'Board',.24,18,rot)
    if par==book:
        def picks(pull):
            q=Bundle()
            for j in range(N_FIBRES):
                s=2.04+j*.94
                pts=[]
                for t in np.linspace(0,1,14):
                    a=s+.84*t+.38*pull*t
                    r=1.93+(2.29+j*.79)*sin(1.86*t)+1.02*t*pull
                    pts.append((extent+12.95+(6.31+j*2.24)*t,r*cos(a),r*sin(a)+.77*sin(5*t)))
                q.line(pts,[.188*(1-.8*i/13) for i in range(14)],5)
            return q
        fibres=picks(0).make('Three frayed picks',o,'Paper')
        shape_rel(fibres,'Untwist',picks(1).v,[(1,.52),(78,.18),(138,.47),(184,.08),(195,.92),(222,.28),(252,.51)])
    return o

def clip_pose(f):
    p,e=pose(f)
    R=e.to_matrix()
    eye=p+R@EYE+R@V((0,3.7,0))
    d=(eye-PIN).normalized()
    # Align the book shackle with the nearest edge, keeping its gate astride the leaf.
    dl=R.transposed()@(-d)
    dl.y*=.81
    dl.normalize()
    def rotation(x,y):
        z=x.cross(V(y)).normalized()
        return Matrix((x,z.cross(x),z)).transposed()
    rail=rotation(d,(0,1,0))
    snap=rotation(dl,(0,1,0))
    a=PIN+d*(RAIL_X+11.)
    b=eye+R@dl*(FERRULE_X+11.)
    return rail,snap,a,b,d,-(R@dl)

def cordline(f,length,origin,end,d0,d1):
    d=end-origin
    u=d.normalized()
    # Sideways S bend, coasting in depth. A short residual bend survives peak tension.
    up=V((0,1,0)).cross(u).normalized()
    s=u.cross(up).normalized()
    roll=.16+(f-118)*.005+.86*(.5+.5*math.tanh((f-190)/14))
    n1=cos(roll)*up+sin(roll)*s
    n2=-sin(roll)*up+cos(roll)*s
    v=np.linspace(0,1,201)[:,None]
    basepath=np.array(origin)+v*np.array(d)+(1-v)**2*v*np.array((d0-u)*d.length)+v**2*(v-1)*np.array((d1-u)*d.length)
    # Zero slope at both swages. The bend is out of plane, with no fixed 'down'.
    phi=(f-126)/81
    swing=(.56*np.sin(2*pi*v)+.54*np.sin(pi*v))*np.sin(pi*v)*np.array(n1)
    swing+=np.sin(pi*v)**2*(.51+.21*np.sin(phi+2*pi*v))*np.array(n2)
    def evaluate(a):
        path=basepath+a*swing
        L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        return path,L
    lo,hi=1.5,145.
    for _ in range(17):
        mid=.5*(lo+hi)
        path,L=evaluate(mid)
        if L[-1]<length: lo=mid
        else:hi=mid
    samples=np.linspace(0,L[-1],N_CORD+1)
    pts=np.array([np.interp(samples,L,row) for row in path.T]).T
    return tubeverts(pts,CORD_R,N_SIDES)

def keeper():
    shoe=clip('Rail shackle',root,PIN,RAIL_X)
    snap=clip('Eye shackle',book,EYE+V((0,3.7,0)),FERRULE_X)
    _,_,a,b,d0,d1=clip_pose(CATCH)
    length=(b-a).length+.142
    for i,f in enumerate(CORD_FRAMES):
        r,s,a,b,d0,d1=clip_pose(f)
        for part,rot in ((shoe,r),(snap,s)):
            part.rotation_mode='QUATERNION'
            part.rotation_quaternion=rot.to_quaternion()
            part.keyframe_insert('rotation_quaternion',frame=f)
        pts=cordline(f,length,a,b,d0,d1)
        if i==0:
            o=mesh('Woven safety',root,pts,rings(N_SIDES,N_CORD+1),'Cord',True)
            keeper_uv(o)
            o.shape_key_add(name='Rest')
            keys=o.data.shape_keys
            keys.name='LOG_Keeper'
            keys.use_relative=False
        else:
            k=o.shape_key_add(name='Slack %03d'%f,from_mix=False)
            k.data.foreach_set('co',np.asarray(pts,'f').ravel())
        keys.eval_time=i*10
        keys.keyframe_insert('eval_time',frame=f)
    sync(keys,True)
    sync(snap,True)
    sync(shoe,True)

# ---- Coffee: a soft form made from two dissimilar films --------------------
# Vectorised construction in die space. u and v both range -1..1 inside
# the weld. All printed matter and the contact face of the coffee follow
# the same creases, rather than interpenetrating the bag.
DRINK_ML=210.
CHAMBER_X,CHAMBER_Z=39.4,65.0
WINDOW=.382
FOLDS=[
    # centre x,z, slope in degrees, length, radius and signed throw
    (-26,44,-59,27,1.62,2.88),(-28,35,-74,32,2.15,-2.77),
    (-23,50,33,19,1.1,1.83),(-15,49,-87,26,2.63,-3.24),
    (  3,52,-61,18,1.64,2.6),(19,50,68,23,1.71,-2.8),
    ( 28,38,51,18,1.33,1.6),(31,17,-31,18,1.46,1.43),
    (-29, 7,32,20,2.10,-2.25),(-29,1,36,15,1.09,1.54),
    (-30,-13,-64,17,1.04,1.23),(-12,-26,-39,27,2.6,-2.5),
    ( 32,-11,-29,22,2.35,-3.23),(24,-24,-47,20,1.2,1.93),
    ( 28,-39,67,29,2.25,-2.99),(30,-47,41,23,1.4,2.44),
    ( 13,-48,43,25,1.85,2.24),(18,-52,78,16,1.3,-2.18),
    ( -4,-52,-73,20,1.68,-3.23),(-9,-48,56,23,1.45,2.69),
    (-28,-45,-48,23,1.8,-2.91),(-22,-54,-76,30,1.15,2.15)]

def plane(nx,nz):
    return np.meshgrid(np.linspace(-1,1,nx),np.linspace(-1,1,nz))

def skin_frame(u,v):
    up=np.maximum(v,0.)
    x=CHAMBER_X*u*(1-.123*up**5-.06*v**8-.042*np.exp(-((v-.028)*4.3)**2))
    x+=2.83*up**6-1.3*v**4+.63*np.sin(v*8+1.8*u)+.26*np.sin(16*v-4*u)
    z=CHAMBER_Z*v+.89*u+1.05*np.cos(5.2*u+v)+.43*np.sin(11*u-3*v)
    yc=1.48*np.cos(3.4*u+4.18*v)+.93*np.sin(8*v-6*u+.48)+.26*np.sin(13*v+14*u)-1.06*u*v
    return x,yc,z

def wrinkle(u,v,sign):
    x=CHAMBER_X*u
    z=CHAMBER_Z*v
    if sign>0:
        x=-x
        z=z*.96+5.
    val=.47*np.sin(.12*x-.073*z)+.34*np.sin(.114*z+.24*x)+.19*np.cos(.39*z-.17*x)
    # Narrow power creases branch out from the larger opposing squeezes.
    # The side along the lap stays taut and flat.
    for slope,h,length,amp in ((1.32,36,15,.82),(.87,27,10,-1.04),(-1.45,-51,14,1.21),
                              (.11,-7,13,.75),(-.71,-20,19,-1.14),(.53,-38,19,.68)):
        d=z-h-x*slope
        val+=amp*np.exp(-((x+22)/length)**2)*(np.exp(-(d/1.32)**2)-.31*np.exp(-((d+2.3)/3.)**2))
    for x0,z0,theta,length,width,depth in FOLDS:
        c=cos(radians(theta));s=sin(radians(theta))
        a,b=x-x0,z-z0
        along=(a*c+b*s)/length
        dist=(b*c-a*s+.48*np.sin(6*along+.8))/width
        val+=depth*np.exp(-along**2*1.76)*(np.exp(-np.abs(dist)**1.5)-.47*np.exp(-((dist-1.81)*.96)**2))
    # opposing pad marks from thumb and forefinger
    val-=3.45*np.exp(-((x+21)/9)**2-((z-6)/14)**2)
    val-=2.71*np.exp(-((x-27)/8.4)**2-((z+13)/11)**2)
    return val

def swelling(u,v,sign):
    g=np.maximum(0,1-u*u)*np.maximum(0,1-v*v)
    # A thin raised root remains beneath the offset septum.
    collar=5*np.exp(-((u-.25)/.18)**4-((v-1)/.11)**2)
    h=DEPTH*g**.665
    return np.maximum(.54*h,h+wrinkle(u,v,sign)*np.minimum(1.,8*g**.64))+collar

def film(u,v,sign,lift=0):
    x,y,z=skin_frame(u,v)
    return x,y+sign*(.165+swelling(u,v,sign)+lift),z

def asverts(x,y,z):
    return np.column_stack((x.ravel(),y.ravel(),z.ravel()))

def point_attr(o,key,arr):
    a=o.data.attributes.new('LOG_'+key,'FLOAT','POINT')
    a.data.foreach_set('value',arr.astype('f').ravel())

def read_attr(t,key):
    n=t.nodes.new('ShaderNodeAttribute')
    n.attribute_name='LOG_'+key
    return n.outputs['Fac']

def window_shader():
    # Clear co-extrusion left in the foil. Hold the specular layer even
    # through the transparent band so an oblique highlight crosses both.
    t=M['Laminate'].node_tree
    make,link=t.nodes.new,t.links.new
    b=t.nodes.get('Principled BSDF')
    clear=make('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.96,.916,.824,1)
    body=make('ShaderNodeBsdfPrincipled')
    body.inputs['Base Color'].default_value=(.412,.472,.451,1)
    body.inputs['Roughness'].default_value=.108
    body.inputs['Coat Weight'].default_value=.82
    body.inputs['Coat Roughness'].default_value=.122
    body.inputs['Metallic'].default_value=.339
    B=next(node for node in t.nodes if node.type=='BUMP')
    link(B.outputs['Normal'],body.inputs['Normal'])
    link(B.outputs['Normal'],body.inputs['Coat Normal'])
    link(B.outputs['Normal'],b.inputs['Coat Normal'])
    # The uncoated window is milkier where the film curves away.
    light=make('ShaderNodeLayerWeight')
    mult=make('ShaderNodeMath');mult.operation='MULTIPLY_ADD'
    mult.inputs[1].default_value=.62
    mult.inputs[2].default_value=.061
    link(light.outputs['Fresnel'],mult.inputs[0])
    polymer=make('ShaderNodeMixShader')
    link(mult.outputs[0],polymer.inputs[0])
    link(clear.outputs[0],polymer.inputs[1]);link(body.outputs[0],polymer.inputs[2])
    mix=make('ShaderNodeMixShader')
    link(read_attr(t,'Sight'),mix.inputs[0])
    link(b.outputs[0],mix.inputs[1]);link(polymer.outputs[0],mix.inputs[2])
    link(mix.outputs[0],t.nodes.get('Material Output').inputs['Surface'])

def bag_skins():
    u,v=plane(NX,NZ)
    window_shader()
    for side in [-1,1]:
        path=asverts(*film(u,v,side))
        faces=grids(NX,NZ)
        if side==1: faces=[f[::-1] for f in faces]
        o=mesh('Coffee window' if side<0 else 'Back laminate',bulb,path,faces,'Laminate',True)
        x,z=(u-WINDOW)*CHAMBER_X,(v-.031)*CHAMBER_Z
        if side>0: x=(u+.131)*23.6
        d=np.hypot(np.maximum(abs(x)-9,0.),np.maximum(abs(z)-49,0.))
        point_attr(o,'Sight',np.clip((7.36-d)*1.68,0,1))

def meniscus(u):
    # An irregular capillary front spanning the two laminate walls, no horizon.
    c=.982-.526*np.exp(-((u-.463)/.349)**2)+.006*np.sin(19*u)+.012*np.sin(9*u)
    # The contact line pins in a crease. Low points spread sideways on
    # the adjacent facet before the two films finally meet at the edge.
    return c+.124*np.exp(-((u-.341)/.063)**2)-.072*np.exp(-((u-.586)/.084)**2)+.036*np.exp(-((u-.679)/.04)**2)

def make_fill(u,v):
    u=u*.995
    v=-.992+.5*(v+1)*(meniscus(u)+.992)
    dome=np.sqrt(np.clip((meniscus(u)-v)*11,0,1))*np.sqrt(np.clip((v+.992)*43,0,1))
    dome*=np.sqrt(np.clip((.995-abs(u))*33,0,1))
    x,y,z=skin_frame(u,v)
    fore=y-np.maximum(.0,swelling(u,v,-1)-.735)*dome
    back=y+np.maximum(.0,swelling(u,v,1)-.735)*dome
    return x,fore,back,z

def liquid():
    # Scale thickness by integrating the actual distorted footprint. The pouch
    # encloses 210 ml, with a smaller air pocket held to one side.
    global DEPTH
    u,v=plane(76,112)
    def indentation(t):
        a,b=large_gas(t)
        vv=-.992+.5*(v+1)*(meniscus(u*.995)+.992)
        dx=u*.995-a; dz=vv-b
        ang=np.arctan2(dz*CHAMBER_Z,dx*CHAMBER_X)
        lobe=1+.047*np.cos(3*ang+t*2)+.026*np.sin(5*ang+t)
        r=np.hypot(dx*CHAMBER_X/9.49,dz*CHAMBER_Z/8.49)/lobe
        return 9.*np.sqrt(np.maximum(0,1-r*r))
    def measure(h):
        global DEPTH
        DEPTH=h
        x,fore,back,z=make_fill(u,v)
        area=np.gradient(x,axis=1)*np.gradient(z,axis=0)-np.gradient(z,axis=1)*np.gradient(x,axis=0)
        return ((back-fore-indentation(.5))*area).sum()/1e3
    a=measure(19.)
    b=measure(23.)
    DEPTH=19+4*(DRINK_ML-a)/(b-a)
    x,fore,back,z=make_fill(u,v)
    # A flattened lens of gas pushed up under the transparent wall.
    def filled(t):
        return np.vstack([asverts(x,fore+indentation(t),z),asverts(x,back,z)])
    point=filled(0)
    faces=grids(u.shape[1],u.shape[0])
    faces+= [tuple(i+u.size for i in reversed(q)) for q in faces]
    o=mesh('210 ml • coffee',bulb,point,faces,'Coffee',True)
    capillary_motion(o,[filled(t) for t in GAS_STEPS[1:]])
    t=M['Coffee'].node_tree
    make,link=t.nodes.new,t.links.new
    brown=t.nodes.get('Principled BSDF')
    # craft.broth handles shadow rays. Preserve the clear refracting
    # component, with a little diffuse light from suspended coffee fines.
    brown.inputs['Roughness'].default_value=.076
    body=make('ShaderNodeBsdfTranslucent')
    ramp=make('ShaderNodeValToRGB')
    col=ramp.color_ramp
    col.elements[0].color=(.96,.608,.176,1)
    d=.5*(meniscus(u*.995)+.992)*(1-v)
    height=back-fore
    path_tint=np.clip(height/39.,0,1)*(1-.85*np.exp(-d/.072))
    for q in [.12,.24,.45,.73,1.]:
        e=col.elements[-1] if q==1. else col.elements.new(q)
        e.color=(.912*exp(-q*2.19),.645*exp(-q*4.46),.226*exp(-q*7.25),1)
    point_attr(o,'Body',np.tile(path_tint.ravel(),2))
    link(read_attr(t,'Body'),ramp.inputs[0])
    link(ramp.outputs[0],body.inputs[0])
    link(ramp.outputs[0],brown.inputs['Base Color'])
    mix=make('ShaderNodeMixShader')
    mix.inputs[0].default_value=.51
    link(brown.outputs[0],mix.inputs[1]);link(body.outputs[0],mix.inputs[2])
    single=make('ShaderNodeMixShader')
    link(make('ShaderNodeNewGeometry').outputs['Backfacing'],single.inputs[0])
    link(mix.outputs[0],single.inputs[1])
    link(make('ShaderNodeBsdfTransparent').outputs[0],single.inputs[2])
    output=t.nodes.get('Material Output').inputs['Surface'].links[0].from_node
    link(single.outputs[0],output.inputs[1])

GAS_TAKE=[(1,.92),(54,.51),(92,.19),(161,.48),(215,.83),(252,.71)]

GAS_STEPS=np.linspace(0.,1.,10)
def capillary_motion(o,poses):
    o.shape_key_add(name='Dimple')
    keys=o.data.shape_keys
    keys.name=o.name+' roll'
    keys.use_relative=False
    for j,coords in enumerate(poses):
        k=o.shape_key_add(name='Film contact %02d'%j,from_mix=False)
        k.data.foreach_set('co',np.asarray(coords,'f').ravel())
    for f,val in GAS_TAKE:
        keys.eval_time=10*(len(GAS_STEPS)-1)*val
        keys.keyframe_insert('eval_time',frame=f)
    sync(keys)

def large_gas(t):
    return (.321+.134*t,.048+.212*t)

def coffee_stain():
    # A clinging tide mark inside the film, separated from the living edge.
    m=mat('Essence',(.582,.166,.021),.107,0,.007,.94)
    m.inputs['Coat Weight'].default_value=.51
    m.inputs['Coat Roughness'].default_value=.091
    soften_material('Essence',(.866,.358,.083),.57)
    mat('Wash',(.473,.201,.069),.23,0,.013,.122)
    u,v=plane(56,24)
    u=.4+.462*u
    v=meniscus(u)+(.992-meniscus(u))*(v+1)*.5
    x,y,z=film(u,v,-1,-.275)
    mesh('Tannin film',bulb,asverts(x,y,z),grids(56,24),'Wash',True)
    lines=Bundle()
    for j in range(2):
        u=np.linspace(.042,.772 if not j else .488,66)
        v=meniscus(u)+(.214 if j else .009)+(.36-u)*.042+.018*np.sin(u*8+j)
        v=np.minimum(.945,v)
        pts=asverts(*film(u,v,-1,-.68))
        lines.line(pts,[rng.uniform(.144,.312) if j else .462+.163*sin(i*.287) for i in range(len(pts))],6)
    lines.make('Crema residue',bulb,'Essence')
    # Few residual beads pressed into the empty pocket
    vs,fs=[],[]
    for j in range(N_DROPS):
        a=rng.uniform(.145,.691)
        b=meniscus(a)+rng.uniform(.039,.223)
        r=rng.uniform(.51,2.18)*(1 if j<5 else .45)
        if b>.853:continue
        theta=np.linspace(0,TAU,11,endpoint=False)
        R,T=np.meshgrid([.06,.88,1],theta,indexing='ij')
        u=a+r*R*np.cos(T)/CHAMBER_X
        v=b+.84*r*R*np.sin(T)/CHAMBER_Z
        h=-.19-.52*r*(1.-R**3)
        fs.extend([tuple(i+len(vs) for i in f) for f in rings(11,3)])
        vs.extend(asverts(*film(u,v,-1,h)))
    mesh('Adhering drops',bulb,vs,[q[::-1] for q in fs],'Essence',True)

def welded_flange():
    # Die-pressed wrap, separate folded bead right at its outer edge.
    u,v=plane(NX,NZ)
    def outline(a):
        return np.concatenate((a[0,:-1],a[:-1,-1],a[-1,:0:-1],a[:0:-1,0]))
    u,v=outline(u),outline(v)
    x,y,z=skin_frame(u,v)
    n=len(u)
    profile=[(0,-.165),(.16,-.244),(.26,-.62),(.37,-.25),(.78,-.22),(.88,-.45),(1,-.28),(1,.25),(.9,.45),(.78,.21),(.32,.24),(.19,.48),(.09,.18),(0,.165)]
    vs=[]
    for t,dy in profile:
        # Rounded seal corners on the flattened die.
        xx=x+5.6*t*u**17
        zz=z+6.73*t*v**23
        yy=y+t*(.4*np.sin(x*.44+z*.29)+.69*np.sin(z*.172-x*.24))+.45*t*t*u
        pin=np.exp(-((u-.25)/.176)**4-((v-1)/.11)**2)
        # Shallow chevron imprint of the sealing tool. Faintly scalloped
        # on the short sides, with a crease across the bottom corner.
        dist=np.where(np.abs(u)>.999,z,x)
        amp=.113*np.maximum(0,np.sin((t-.24)*pi/.63))
        yy+=dy+np.sign(dy)*(5*pin+amp*np.cos(2.1*dist+4.6*abs(t-.53)))
        yy+=t*t*np.where(v<-.91,1.51*np.exp(-((u+.64)*17)**2),0.)
        vs.extend(asverts(xx,yy,zz))
    mat('Heat weld',(.61,.584,.524),.307,.672,.034)

    o=mesh('Pressed foil perimeter',bulb,vs,[tuple(reversed(face)) for face in rings(n,len(profile))],'Heat weld',True)
    mat('Seal roll',(.56,.54,.511),.233,.676,.017)
    mat('Crushed return',(.401,.395,.377),.361,.49,.031)
    o.data.materials.append(M['Seal roll'])
    o.data.materials.append(M['Crushed return'])
    for face in o.data.polygons:
        k=face.index//n
        if k in (1,4,7,11):face.material_index=1
        if k in (0,5,6,12):face.material_index=2
    # Embossed tool marks at the shoulder, with the interruption at the nozzle.
    b=Bundle()
    for j in range(48):
        u=np.array([-1+(j+.5)/24]*2)
        if abs(u[0]-.25)<.23:continue
        v=np.array([1,1])
        x,y,z=skin_frame(u,v)
        t=np.array([.35,.82])
        b.line(asverts(x+5.6*t*u**17,y+t*(.4*np.sin(x*.44+z*.29)+.69*np.sin(z*.172-x*.24))+.45*t*t*u-.31,z+6.73*t),.21,5)
    b.make('Jaw knurling',bulb,'Laminate')
    # A handful of hairline scuffs across the leading side of the fold.
    patina=Bundle()
    rr=random.Random(947)
    for _ in range(39):
        a,c=rr.choice([(-.81,.51),(-.79,-.59),(-.71,.46),(-.359,.834),(-.114,-.71)])
        a+=rr.uniform(-.07,.069)
        c+=rr.uniform(-.11,.11)
        t=np.linspace(0,1,9)
        u=a+rr.uniform(.04,.21)*t
        v=c+rr.uniform(.01,.079)*t-.004*np.sin(3*t)
        patina.line(asverts(*film(u,v,-1,.062)),[rr.uniform(.068,.143)*(.3+.7*sin(pi*i)) for i in t],3)
    patina.make('Fold scuffs',bulb,'Crushed return')

def drink_label():
    w,h=73.,21.
    p=marks.Print(w,h,12,(224,220,202))
    ink=(45,42,41)
    p.type(-32.8,-.95,'COFFEE',5.56,ink,.157,.309)
    p.type(-32.8,-6.85,'BLACK',2.87,ink,.123,.18)
    p.type(-15.4,-6.85,'210 ML',2.88,ink,.147,.24)
    p.rect(3.7,-7,.36,14,ink)
    p.type(7.1,-6.5,'17 44 A',2.42,ink,.17)
    for j in range(40):
        p.rect(7.2+j*.61,-2,.121*rng.choice([1,2,3,4]),8+rng.choice([.7,.7,1.06]),ink)
    p.rect(-36.4,-10.48,73,.88,(147,76,39))
    for i in range(41):
        a=rng.uniform(-32,30);b=rng.choice([-1,1])*rng.uniform(6.73,10.34)
        p.stroke([(a,b),(a+rng.uniform(.2,2.6),b-.31)],(101,72,37),rng.uniform(.11,.64),rng.uniform(.15,.46))
    mat('Drink label',(.64,.63,.54),.62,0,.04)
    p.pack('Brew lot',M['Drink label'],4.3)
    a,b=plane(77,25)
    u=-.39-b*h*.5/CHAMBER_X+.058*a
    v=-.027+a*w*.5/CHAMBER_Z+.011*b
    # Label follows the bag except for the rolled corner.
    lift=.512+.22*np.exp(-((u+.51)**2+(v-.496)**2)/.022)+np.power(np.maximum(0,b+a-1.47)*2,1.8)*3.1
    x,y,z=film(u,v,-1,lift)
    o=mesh('Hand applied label',bulb,asverts(x,y,z),grids(a.shape[1],a.shape[0]),'Drink label',True)
    marks.stock_uv(o,np.column_stack(((a.ravel()+1)*.5,(b.ravel()+1)*.5)))
    solid(o,.168)

def inner_film():
    # Narrow translucent bond around the sight strip. It catches the disc
    # separately from the foil, as the surfaces overlap at the edge.
    mat('Lap silver',(.69,.68,.662),.209,.42,.018,.861)
    mat('Skive',(.145,.108,.079),.31,.24,.012)
    outline=[]
    path=roundcorners(32.9,112.8,7.46,12)
    for j,(x,z) in enumerate(path):
        a,b=path[(j+1)%len(path)]
        n=max(1,round(math.hypot(a-x,b-z)/.71))
        outline.extend([(x+(a-x)*k/n,z+(b-z)*k/n) for k in range(n)])
    x,z=np.array(outline).T
    u=x/CHAMBER_X+WINDOW
    v=z/CHAMBER_Z+.031
    rail=asverts(*film(u,v,-1,.26))
    tube('Polymer seam',bulb,rail,.29,'Lap silver',6,True)
    # A trace of fluid in the imperfect inner seam extends towards the neck.
    g=Bundle()
    for i in range(2):
        u=np.linspace(.31,.812-i*.26,33)
        v=.871+.024*np.sin(11*u)+i*.011+.007*np.cos(29*u)
        radius=[.044+(.39 if not i else .21)*sin(j*pi/32)**.58*rng.uniform(.7,1.2) for j in range(33)]
        g.line(asverts(*film(u,v,-1,-.36)),radius,7)
    g.make('Underseal stain',bulb,'Essence')
    # Short screen-printed alignment bars for the jaw, over the welded laminate.
    bar=Bundle()
    for i in range(3):
        u=np.linspace(-.879,-.649,14)
        v=np.full_like(u,-.8-i*.038)
        bar.line(asverts(*film(u,v,-1,.15)),.531 if i==0 else .233,5)
    bar.make('Seal witness',bulb,'Skive')
    # Back strip, required by S4. The opaque metal stops clear of the window.
    p=marks.Print(66,14,7,(174,171,159))
    p.type(-29,-2.45,'210 ML',4.92,(54,65,66),.178,.23)
    p.rect(-1,-4,.44,8,(96,98,88))
    for j in range(32):
        p.rect(4+j*.757,-4,.16*rng.choice([1,2,3]),8.,(60,60,55))
    mat('Drink rear ID',(.5,.5,.48),.53,0,.07)
    p.pack('Heat lot',M['Drink rear ID'],4.3)
    a,b=plane(57,16)
    u=.568+b*.176-.013*a
    v=-.043+a*.52+.006*b
    o=mesh('Reverse drink tag',bulb,asverts(*film(u,v,1,.738)),grids(57,16),'Drink rear ID',True)
    marks.stock_uv(o,np.column_stack(((a.ravel()+1)*.5,(b.ravel()+1)*.5)))
    solid(o,.17)

def pouch():
    liquid()
    bag_skins()
    coffee_stain()
    welded_flange()
    drink_label()
    inner_film()

# ---- Drink coupling and tubing -------------------------------------------
NOZZLE=(11.4,-1.38,71.4)

def soften_material(name,albedo,amount):
    # Thin polymer mouldings transmit light through the back wall. The
    # direct response is strongest at edges, and retains a broad highlight.
    t=M[name].node_tree
    make,link=t.nodes.new,t.links.new
    trans=make('ShaderNodeBsdfTranslucent')
    trans.inputs[0].default_value=(*albedo,1)
    mix=make('ShaderNodeMixShader')
    mix.inputs[0].default_value=amount
    link(t.nodes.get('Principled BSDF').outputs[0],mix.inputs[1])
    link(trans.outputs[0],mix.inputs[2])
    out=t.nodes.get('Material Output').inputs['Surface']
    if name=='Leaf':
        link(mix.outputs[0],out)
        return
    # The coloured shell absorbs on entry, with the backface mostly transmitting.
    clear=make('ShaderNodeBsdfTransparent')
    weight=make('ShaderNodeMath');weight.operation='MULTIPLY'
    weight.inputs[1].default_value=.92 if name=='Silicone' else .74
    link(make('ShaderNodeNewGeometry').outputs['Backfacing'],weight.inputs[0])
    inside=make('ShaderNodeMixShader')
    link(weight.outputs[0],inside.inputs[0])
    link(mix.outputs[0],inside.inputs[1])
    link(clear.outputs[0],inside.inputs[2])
    link(inside.outputs[0],out)

def valve(p):
    # Two asymmetric ears where foil overlaps the welded neck.
    turned('Bag plug',p,ZERO,[(5,-8),(6.41,-7.75),(6.69,-6),(6.69,.42),(7.41,1),
        (7.84,1.3),(7.89,3),(7.61,3.35),(6.2,3.44),(6.2,6.34),(6.01,6.67)],'Adapter',40)
    mat('Gasket',(.112,.113,.103),.6)
    cyl('Seal',p,(0,0,4.75),6.44,1.25,'Gasket',.28)
    for sign in (-1,1):
        box('Welded ear',p,(sign*8.85,0,-1.29),(7.3,5.14,3.56),'Adapter',1.31,(0,sign*.13,0))
    turned('Receiver',p,ZERO,[(6,5.56),(7.34,5.77),(7.68,6.4),(7.68,11.43),
             (7.17,12.01),(5.91,12.02),(5.68,13.1),(5.29,13.3),(5.29,17.72),
             (5.14,18),(4.33,18.53),(4.21,19.64)],'Adapter',36)
    cyl('Coffee line seal',p,(0,0,12.21),5.98,.58,'Thread')
    for j in range(3):cyl('Barb',p,(0,0,j*1.63+13.68),5.94,1.31,'Adapter',.42,28)
    grip=Bundle()
    for j in range(N_KNURLS):
        a=j*TAU/N_KNURLS
        grip.line([(7.68*cos(a),7.68*sin(a),z) for z in (6.72,11.2)],.44,7)
    grip.make('Grip flutes',p,'Adapter')
    mat('Baked coffee',(.268,.083,.017),.398,0,.038,.88)
    mat('Stain edge',(.497,.223,.047),.226,0,.018,.695)
    # Pinned to the valve moulding by surface tension, spread along the
    # underside of the flange and interrupted by successive dried spots.
    dried=Bundle()
    varnish_v,varnish_f=[],[]
    for dx,z,r,h in [(-1.21,-2.12,1.04,1.16),(-.81,-1.22,.39,.55),
                     (-2.41,-2.72,.37,.71),(-3.43,-1.79,.31,.38),
                     (-1.63,-4.19,.41,.68),(4.41,-2.07,.63,.89),(4.03,-1.08,.24,.42)]:
        x=dx+.07*z
        angles=np.linspace(0,TAU,19,endpoint=False)
        v=[]
        first=len(varnish_v)
        varnish_v.append((x,-sqrt(6.69**2-x*x)-.078,z))
        for j,a in enumerate(angles):
            rho=1+.16*sin(3*a+dx)+.078*sin(5*a+.5*z)
            i=x+r*rho*(.746*sin(a)-.19*cos(a))
            k=z+h*rho*cos(a)
            v.append((i,-sqrt(6.69**2-i*i)-.068,k))
            varnish_f.append((first,first+1+(j+1)%19,first+1+j))
        varnish_v.extend(v)
        dried.line(v,[.031+.087*(.8+.65*sin(2*a+z)) for a in angles],5,True)
    mesh('Thinned stain',p,varnish_v,varnish_f,'Stain edge',True)
    dried.make('Dried rims',p,'Baked coffee')
    f=Bundle()
    for j in range(2):
        a=np.linspace(-2.47+j*.39,-1.22+j*.45,26)
        f.line([(6.75*cos(t),6.75*sin(t),.14-j*.34+.157*sin(8.53*t)) for t in a],
               [.032+.33*sin(q)**.72 for q in np.linspace(0,pi,len(a))],6)
    f.make('Coffee under collar',p,'Stain edge')

def straw_axis(z):
    a=max(0,z-49.)
    b=max(0,z-21.)
    return (.14*b+.014*a*a+.003*b*b/(1+b/11),-.0037*b*b/(1+b/14),z)

def pipe(p):
    # The trapped column is still dark behind the pinch. With no broad
    # illuminated back to scatter off, a little sediment remains visible.
    m=mat('Drawn brew',(.183,.046,.008),.108,0,.007)
    m.inputs['Transmission Weight'].default_value=.52
    m.inputs['IOR'].default_value=1.336
    soften_material('Drawn brew',(.552,.189,.023),.37)
    # Closed oval section of the lumen between the two lips, opening at the rim.
    N=32
    v=[]
    for h in np.linspace(18.8,82,58):
        x,y,z=straw_axis(h)
        pinch=exp(-((h-45)/3.42)**2)
        slope=(straw_axis(h+.1)[0]-x)*10
        for i in range(N):
            a=TAU*i/N
            dx=3.72*(1-.794*pinch)*cos(a)/sqrt(1+slope*slope)
            dy=3.72*(1+.31*pinch)*sin(a)
            bite=exp(-((h-75.6)/2.41)**2)+.61*exp(-((h-71.2)/1.63)**2)
            dy*=1-.224*bite
            dx*=1+.077*bite+.014*cos(a+.7)
            v.append((x+dx,y+dy,z-slope*dx))
    o=mesh('Draw tube',p,v,rings(N,58),'Silicone',True)
    solid(o,.71)
    # The handle is shut. Coffee in the lower hose ends at the pinch, only
    # a thin annulus of residual colour is visible in the upper hose.
    points=[straw_axis(z) for z in np.linspace(18.9,44.67,24)]
    tube('Drawn coffee',p,points,[2.85*(1-.94*exp(-((i-23)/3.5)**2)) for i in range(24)],'Drawn brew',16)
    x,y,z=straw_axis(81.95)
    angle=atan2(straw_axis(82.1)[0]-straw_axis(81.9)[0],.2)
    turned('Drinking lip',p,(x,y,z),[(3.73,-.76),(3.8,-.19),(3.69,.08),
            (3.18,.2),(2.92,.05),(2.91,-1.8)],'Silicone',32,(0,angle,0),True)
    turned('Wet ring',p,(x,y,z),[(2.8,-1.62),(2.87,-.5),(2.77,-.24),(2.68,-.64),(2.69,-1.21)],
           'Essence',30,(0,angle,0),True)
    # The trace left on the inside at the last pull stops at the bite.
    drops=Bundle()
    for h,a,r,w in [(65.51,-1.9,.76,1.45),(64.3,-1.5,.34,.56),(68.13,-2.16,.29,.53),
                    (60.65,-1.98,.46,.74),(71.6,-.652,.32,.55),(67.47,-1.43,.24,.31)]:
        path=[]
        for t in np.linspace(-1.,1.,7):
            z=h+t*w
            slope=(straw_axis(z+.1)[0]-straw_axis(z)[0])*10
            dx=2.86*cos(a)/sqrt(1+slope*slope)
            path.append(V(straw_axis(z))+V((dx,2.82*sin(a),-slope*dx)))
        drops.line(path,[r*(1-t*t*.976)**.55 for t in np.linspace(-1,1,7)],8)
    drops.make('Last sip',p,'Drawn brew')

def clamp(p):
    # Fold-over spring, two opposed heels and the ratchet caught on the last notch.
    o=obj('Closed clamp',None,p,straw_axis(45))
    o.rotation_euler=(.045,.157,-.35)
    mat('Cobalt edge',(.045,.186,.619),.32,0,.019)
    mat('Cobalt deep',(.006,.051,.33),.34,0,.018)
    for shade in ('Clamp','Cobalt edge','Cobalt deep'):
        soften_material(shade,(.045,.206,.612),.42)
    for side in (-1,1):
        box('Clip cheek',o,(side*6.3,0,.36),(3.41,11.91,21.4),'Clamp',1.21,(0,side*-.075,0))
        box('Closure rib',o,(side*2.95,0,.03),(4.44,11.17,3.82),'Cobalt edge',1.3)
        for z in (-3.62,3.65):
            box('Clamp incline',o,(side*3.83,0,z),(2.4,9.21,6.6),'Clamp',.77,(0,.54*side*(1 if z>0 else -1),0))
        box('Bite edge',o,(side*1.18,0,0),(.94,10.61,1.5),'Cobalt deep',.42)
    # Spring crowns over the front and back leave a pair of real passages.
    for side in (-1,1):
        box('Heel span',o,(0,side*5.07,-9.56),(14.97,2.21,3.5),'Clamp',1.08)
        box('Catch lug',o,(.76,side*5.39,10.02),(15.94,2.53,3.24),'Clamp',.75)
    box('Latch spring',o,(8.04,0,9.11),(2.41,13,6.09),'Cobalt edge',.76,(0,.14,0))
    box('Thumb release',o,(-7,0,11.2),(8,13.4,2.14),'Cobalt edge',.88,(0,.12,0))
    for i in range(4):
        box('Release ridges',o,(-9.71+1.36*i,0,12.61-.16*i),(.73,12,.7),'Clamp',.3)
    cyl('Hinge',o,(6.61,0,-8.82),2.09,13.51,'Cobalt deep',.37,24,(pi/2,0,0))
    # Parting witness, two circular ejection pads and polished high points.
    mat('Cobalt polish',(.097,.242,.547),.224,0,.014)
    mat('Cobalt bloom',(.18,.31,.55),.36,0,.019)
    polish=Bundle()
    for i in (-1,1):
        cyl('Ejector pad',o,(i*6.15,-5.946,4.32),1.19,.212,'Cobalt edge',.1,20,(pi/2,0,0))
        cyl('Ejector inset',o,(i*6.15,-6.071,4.32),.915,.083,'Clamp',.032,18,(pi/2,0,0))
        polish.line([(6.3*i-.075*i*z,-5.962,z) for z in (-8.,-3.,2.9)],.118,5)
    polish.line([(-6.15,-6.23,-9.78),(-4.54,-6.28,-9.93),(1.83,-6.16,-9.78)],.19,6)
    polish.make('Mould witness',o,'Cobalt polish')
    q=Bundle()
    for j in range(3):
        q.line([(-10.39+j,-6.16,12.21-.13*j),(-10.3+j,-4.81,12.39-.13*j),
                (-10.32+j,-2.54,12.44-.12*j)],.188,5)
    q.make('Latch wear',o,'Cobalt bloom')
    cyl('Hinge pin',o,(6.61,0,-8.82),.92,13.91,'Steel',.16,18,(pi/2,0,0))

def straw():
    p=obj('Valve',None,bulb,NOZZLE)
    soften_material('Adapter',(.81,.756,.61),.432)
    soften_material('Silicone',(.69,.719,.63),.079)
    valve(p)
    pipe(p)
    clamp(p)

def paper_burrs():
    """Small tear-outs, still attached at the die cuts and two page corners."""
    rnd=random.Random(SEED+491)
    # Both extremes use the same random paths and the same law as the page
    # so the attached fibres stay on the moving edge.
    paths=[]
    for i in range(N_BURRS):
        if i < N_BURRS//2:
            x,z=-73.,rnd.choice(BIND_Z)+rnd.uniform(-2.8,3.6)
            dx,dz=-rnd.uniform(.14,.78),rnd.uniform(-1.,.75)
        elif i<N_BURRS*.8:
            x,z=73.,rnd.uniform(-94.,-60.)
            dx,dz=rnd.uniform(.21,.84),rnd.uniform(-.65,1.6)
        else:
            x,z=rnd.uniform(47.,65.),98.5
            dx,dz=rnd.uniform(-.87,.44),rnd.uniform(.27,.64)
        paths.append((x,z,dx,dz,rnd.uniform(.06,.126)))
    def extreme(t):
        bunch=Bundle()
        for x,z,dx,dz,r in paths:
            p=V(bend(x,z,True,t))
            bunch.line([p+V((dx*k,.08-.39*k+.2*k*k,dz*k)) for k in (-.42,.23,.63,1.)],
                       [r,r*.84,r*.61,r*.22],4)
        return bunch
    o=extreme(0).make('Turned pulp',book,'Paper')
    shape_rel(o,'Air',extreme(1).v,PAGE_TAKE)

def darn():
    # The thread sheared round the wire, then the strands were whipped
    # together over it. Less colour on the sun-facing picks.
    mat('Faded cotton',(.74,.225,.097),.81,0,.12)
    r=random.Random(SEED+11)
    b=Bundle()
    for _ in range(31):
        x=r.uniform(-80,-74.)
        y=-11.26-.6*exp(-((x+76)/2.2)**2)
        z=r.choice([-79.29,-77.93,-76.31,-74.81])+r.uniform(-.19,.29)
        s=r.uniform(-1.87,1.74)
        b.line([(x+t*s,y-.79*sin(t*2.1),z+.46*t*sin(t*5)) for t in np.linspace(0,1,5)],
              [.138,.097,.091,.068,.031],4)
    for j in range(5):
        b.line([(-77+.38*j+.24*cos(a),-10.94+1.89*cos(a),-77.25+3.58*sin(a))
                for a in np.linspace(0,TAU,27,endpoint=False)],.176,5,True,(1,0,0))
    b.make('Frayed graft',book,'Faded cotton')

def air_pockets():
    """Gas trapped along the wetted wall, below the laminate."""
    prng=random.Random(SEED+3)
    m=mat('Crema',(.73,.35,.069),.131,.07,.008,.96)
    m.inputs['Coat Weight'].default_value=.43
    m.inputs['Coat Roughness'].default_value=.09
    soften_material('Crema',(.996,.58,.207),.71)
    mat('Contact rim',(.922,.661,.273),.15,.09,.005)
    def band(x,r,dist):
        z=meniscus(x)-dist/CHAMBER_Z
        dots.append((x,z,r))
    dots=[]
    band(.386,1.53,2.4)
    band(.332,.77,2.9)
    band(.423,.611,2.92)
    band(.617,1.04,1.48)
    band(.695,.54,6.83)
    for j in range(N_FOAM):
        a=prng.uniform(.159,.73)
        r=.19+prng.random()**3*.49
        band(a,r,r+prng.uniform(.1,1.3)+(prng.random()**5)*3.6)
    v,f=[],[]
    q=Bundle()
    for a,b,r in dots:
        steps=16 if r>.59 else 9
        ts=np.linspace(0,TAU,steps,endpoint=False)
        R,T=np.meshgrid([.05,.64,.88,1],ts,indexing='ij')
        u=a+r*R*np.cos(T)/CHAMBER_X
        w=b+.93*r*R*np.sin(T)/CHAMBER_Z
        x,y,z=film(u,w,-1,-.22-.46*R**3)
        base_idx=len(v)
        v.extend(asverts(x,y,z))
        f.extend([tuple(i+base_idx for i in face) for face in rings(steps,4)])
        if r>.51:
            q.line(asverts(x[-2],y[-2],z[-2]),.216,5,True)
    mesh('Adhering gas',bulb,v,[face[::-1] for face in f],'Crema',True)
    q.make('Air pocket rims',bulb,'Contact rim')

def captured_air():
    # An off-axis bubble cluster, constrained by the film. Depth and curvature
    # change fastest at the outer rim where the gas meets the liquid.
    m=mat('Air in brew',(.644,.288,.073),.084,.13,.004,.47)
    m.inputs['Coat Weight'].default_value=.98
    m.inputs['Coat Roughness'].default_value=.079
    m.inputs['Transmission Weight'].default_value=.56
    m.inputs['IOR'].default_value=1.336
    mat('Wet contact',(.16,.053,.011),.145,.21,.009,.77)
    m=mat('Amber lip',(.926,.596,.187),.118,.077,.007,.955)
    m.inputs['Coat Weight'].default_value=.61
    soften_material('Amber lip',(.978,.694,.279),.685)
    # Daughters remain pinned to wrinkle junctions.
    little=[(.105,.26,1.14),(.121,.31,.68),(.73,.12,1.15),
            (.658,-.32,2.23),(.725,-.259,.84),(.62,-.252,.92),(.691,-.383,.68),
            (.329,-.67,2.81),(.24,-.644,.64),(.262,-.593,1.08),(.42,-.7,.91),
            (.13,-.42,1.23),(.078,-.395,.59),(.228,-.241,.61),(.276,-.226,1.83),
            (.66,.312,1.98),(.693,.245,.85),(.588,.377,.72)]
    for large in (False,True):
        def state(t):
            verts,faces=[],[]
            edge,lens=Bundle(),Bundle()
            drops=[(*large_gas(t),9.49)] if large else little
            for j,(a,b,r) in enumerate(drops):
                n=68 if large else (18 if r>1.5 else 11)
                theta=np.linspace(0,TAU,n,endpoint=False)
                R,T=np.meshgrid([.007,.35,.67,.84,.94,.991,1.045],theta,indexing='ij')
                lobe=1+.047*np.cos(3*T+t*2+j)+.026*np.sin(5*T+t)
                dx=r*R*lobe*np.cos(T)
                dz=r*.894*R*lobe*np.sin(T)
                u=a+dx/CHAMBER_X; v=b+dz/CHAMBER_Z
                h=-(.48+1.94*(1-R**2)**2+.31*R**6) if large else -.25-.403*R**6
                x,y,z=film(u,v,-1,h)
                start=len(verts)
                verts.extend(asverts(x,y,z))
                faces.extend([tuple(i+start for i in face[::-1]) for face in rings(n,7)])
                edge.line(asverts(x[-1],y[-1],z[-1]),.24 if large else min(.17,r*.18),5,True)
                # Amber caustic on the far side with a smaller, opposite catch.
                for aa,bb,w in [(3.78,5.99,.49),(.96,1.94,.26)]:
                    phase=.41*sin(j*4.75+t*.67)
                    span=np.linspace(aa+phase+.37*sin(3*j+t),bb+phase+.21*cos(.8*j+t),21 if large else 7)
                    rr=r*.918*(1+.047*np.cos(3*span+t*2+j)+.026*np.sin(5*span+t))
                    u=a+rr*np.cos(span)/CHAMBER_X; v=b+.894*rr*np.sin(span)/CHAMBER_Z
                    lens.line(asverts(*film(u,v,-1,-.383)),
                              [.028+min(w,r*.19)*sin(q)**1.03*(.98+.28*sin(7*q+2.18*j)) for q in np.linspace(0,pi,len(u))],5)
            return [(verts,faces,'Air in brew'),(edge.v,edge.f,'Wet contact'),(lens.v,lens.f,'Amber lip')]
        still=state(0)
        moving=[state(t) for t in GAS_STEPS[1:]] if large else None
        for j,(v,f,shade) in enumerate(still):
            o=mesh(('Gas lens ' if large else 'Gas satellites ')+str(j+1),bulb,v,f,shade,True)
            if large:capillary_motion(o,[k[j][0] for k in moving])

def build():
    global col,root,book,bulb,rng
    rng=random.Random(SEED)
    col=bpy.data.collections.new('LOG')
    bpy.context.scene.collection.children.link(col)
    root=obj('Anchor')
    book=obj('Logbook')
    bulb=obj('Squeeze bulb')
    for o in (root,book,bulb): o.scale=(.001,)*3
    palette()
    animate()
    bookblock()
    binding()
    pen()
    keeper()
    pouch()
    straw()
    paper_burrs()
    darn()
    air_pockets()
    captured_air()
