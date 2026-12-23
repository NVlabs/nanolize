"""F • Eagle / Columbia. The two facing ferrules.

Geometry in the shop functions is in mm. A section is a list of (outside
radius, station [, material of NEXT span]). Station 0 is the pressure face,
negative inside either ship. Both rings are turned in their own +Z frame,
using the SAME angular grid. No fastener may project past station zero.

Use the two native meshes as the actual lands. The factory contact planes,
tunnel stationing, clip pitch, closed covers and drogue are the datums. Fine
section shapes, dogging and finish are reconstructions for this close view.
References are LOOK 09 and 12, FACTS 95–126, 165 and base._seat_hardware.
S1 sees the LM tab at −150 degrees and the CSM keeper at +32.7 degrees.
Both rig transforms already provide the kick. Native nodes on the free wire
and short bond read only their separation. Neither seat is deformed.
"""
import math
from math import pi, tau, radians as rad, cos, sin, atan2
import random
import bpy
from mathutils import Vector as V, Matrix
import base, shared

SEED = 107050
N_STATIONS = 12
N_TABS = 4
N_PINBORES = 6
N_RIBS = 3
N_ARMS = 3
POLISHED = {10:1,0:2,8:3}
RUBBED = {0,3,4,5}
DULLED = {1,4}
TORQUE = {0:107,2:84,3:-72,4:113,7:-108}
CLOCKING = (-7,9,4,-11,-18,17,8,15)
N_STRIPS = 104             # CONE strips at the shoulder
N_FOIL = N_STRIPS*13
WRAP_ENDS=((22,2.12),(56.03,3.47))
N_TURN = 384               # shared by both lands, multiple of 24
R = base.RING_R*1000.
B = base.BORE_R*1000.
LM, CM = 'LM', 'CSM'
SEAT = {LM:base.LM_SEAT, CM:base.CM_SEAT}
PARENT = {LM:base.LM, CM:base.CSM}
MM = .001
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
# Flat fittings read local X tangential, Y axial, Z outward.
OUT = Matrix((Y,Z,X)).transposed()

# Large scale areas of interrupted tool feed and short handling marks.
WEAR = 'SEAL_Machining'
INTERRUPTIONS = ((LM,-150,13,-25),(LM,-166,8,-40),(CM,25,10,-26))
SLIDES = ((LM,-131.4,-122.9,527.,-38.4),(CM,33,40.65,518.,-29.3))


# ---- Local geometry and installation


def polar(a,r,z):
    return V((r*cos(a),r*sin(a),z))


def rz(a):
    return Matrix.Rotation(a,3,'Z')


def part(ship,name,i=0):
    return 'SEAL_'+ship+'_'+name+('.%03d'%i if i else '')


def place(ship, name, mesh, origin=(0,0,0), rotation=None):
    """Install tooling on the corresponding vehicle, in lieu of its coarse
    factory shape where one exists. Retain object identity for both targets."""
    col = base.collection('SEAL')
    o = col.objects.get(name)
    prop = None
    if o and o.type=='CURVE':
        # A round solid in place of a low-sided factory spline.
        prop = o.get('factory')
        old = o.data
        bpy.data.objects.remove(o,do_unlink=True)
        if not old.users:
            bpy.data.curves.remove(old)
        o = None
    if o is None:
        o = bpy.data.objects.new(name,mesh)
        col.objects.link(o)
        if prop:
            o['factory']=prop
    elif o.data != mesh:
        old = o.data
        o.data = mesh
        if not old.users:
            bpy.data.meshes.remove(old)
    o.modifiers.clear()
    o.parent=base.obj(PARENT[ship])
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = Z*SEAT[ship] + V(origin)*MM
    o.scale=(1,1,1)
    o.rotation_mode='QUATERNION'
    o.rotation_quaternion=(rotation if rotation is not None else Matrix.Identity(3)).to_quaternion()
    return o


class Batch:
    """One mesh per assembly. Use the resulting mesh more than once for the
    identical forgings. Keep small runs batched within a single parent."""
    def __init__(self):
        self.points=[]
        self.faces=[]
        self.ids=[]
        self.smooth=[]
        self.slots=[]

    def add(self, points, faces, m, smooth=False):
        n=len(self.points)
        self.points.extend(points)
        if m not in self.slots:
            self.slots.append(m)
        idx=self.slots.index(m)
        for face in faces:
            self.faces.append(tuple(n+i for i in face))
            self.smooth.append(smooth)
            self.ids.append(idx)

    def section(self,profile,mat,n=32,p=(0,0,0),rot=None,phase=0,
                start=None,end=None,close=True,caps=False,smooth=True):
        # Positive winding outside. Open angular sweeps include end returns.
        arc = start is not None
        count=n+int(arc)
        ang=[phase+(start + (end-start)*i/n if arc else tau*i/n) for i in range(count)]
        xy=[(cos(a),sin(a)) for a in ang]
        points=[(r*x,r*y,z) for r,z,*_ in profile for x,y in xy]
        if rot is not None or tuple(p)!=(0,0,0):
            p=V(p)
            rot=rot if rot is not None else Matrix.Identity(3)
            points=[p+rot@V(v) for v in points]
        self.points.extend(points)
        off=len(self.points)-len(points)
        L=len(profile)
        for j in range(L-1+int(close)):
            m=profile[j][2] if len(profile[j])==3 else mat
            if m not in self.slots:
                self.slots.append(m)
            self.ids.extend([self.slots.index(m)]*n)
            self.smooth.extend([smooth]*n)
            a=off+count*j
            b=off+count*((j+1)%L)
            self.faces.extend((a+i,a+(i+1)%count,b+(i+1)%count,b+i) for i in range(n))
        if arc and close:
            self.faces.append(tuple(off+count*i for i in range(L)))
            self.faces.append(tuple(off+count*i+n for i in reversed(range(L))))
        elif caps and not close:
            self.faces.append(tuple(off+i for i in reversed(range(count))))
            self.faces.append(tuple(off+count*(L-1)+i for i in range(count)))
        else:
            return
        self.ids.extend([self.ids[-1]]*2)
        self.smooth.extend([False]*2)

    def solid(self,profile,mat,n=24,**kw):
        self.section(profile,mat,n,close=False,caps=True,**kw)

    def mesh(self,name,angle=28):
        me=bpy.data.meshes.new(name)
        me.from_pydata([(x*MM,y*MM,z*MM) for x,y,z in self.points],[],self.faces)
        for m in self.slots:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        me.set_sharp_from_angle(angle=rad(angle))
        return me

    def fit(self,ship,item,i=0,origin=(0,0,0),rotation=None,angle=28):
        name=part(ship,item,i)
        return place(ship,name,self.mesh(name,angle),origin,rotation)


def turn(ship,item,profile,m,i=0,n=N_TURN):
    b=Batch()
    b.section(profile,m,n)
    return b.fit(ship,item,i,angle=25)


def rounded_rect(w,h,r,n=5):
    contour=[]
    for j,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(n+1):
            a=(j+i/n)*pi/2
            contour.append((u*(w/2-r)+r*cos(a),v*(h/2-r)+r*sin(a)))
    return contour


def loft(b,rows,mat,p=(0,0,0),rot=None,base_cap=True,top_cap=True):
    """Parallel cross sections. Each row = height, XY contour, [finish]."""
    count=len(rows[0][1])
    p=V(p)
    rot=rot if rot is not None else Matrix.Identity(3)
    start=len(b.points)
    for j,(z,points,*surface) in enumerate(rows):
        b.points.extend(p+rot@V((x,y,z)) for x,y in points)
        if j==len(rows)-1:
            break
        m=surface[0] if surface else mat
        if m not in b.slots:
            b.slots.append(m)
        at=start+j*count
        for i in range(count):
            a=at+i
            c=at+(i+1)%count
            b.faces.append((a,c,c+count,a+count))
            b.ids.append(b.slots.index(m))
            b.smooth.append(True)
    for add,row,idx in ((base_cap,reversed(range(start,start+count)),-count*(len(rows)-1)),
                        (top_cap,range(len(b.points)-count,len(b.points)),-1)):
        if add:
            b.faces.append(tuple(row))
            b.ids.append(b.ids[idx])
            b.smooth.append(False)


def tablet(b,w,h,r,z0,z1,bev,m,p=(0,0,0),rot=None,n=4):
    rows=[]
    for z,s in ((z0,bev),(z0+bev,0),(z1-bev,0),(z1,bev)):
        rows.append((z,rounded_rect(w-2*s,h-2*s,r-s,n)))
    loft(b,rows,m,p,rot)


def tube(b,path,r,mat,n=8):
    # Parallel-transport the profile through each elbow.
    path=list(map(V,path))
    q=V((0,0,1))
    start=len(b.points)
    for j,v in enumerate(path):
        t=(path[min(j+1,len(path)-1)]-path[max(0,j-1)]).normalized()
        if abs(q.dot(t))>.999:
            q=t.orthogonal()
        w=t.cross(q).normalized()
        q=w.cross(t).normalized()
        b.points.extend(v+r*(cos(tau*i/n)*q+sin(tau*i/n)*w) for i in range(n))
    if mat not in b.slots:
        b.slots.append(mat)
    for j in range(len(path)-1):
        at=start+j*n
        b.faces.extend((at+i,at+(i+1)%n,at+(i+1)%n+n,at+i+n) for i in range(n))
    b.faces.extend([tuple(reversed(range(start,start+n))),tuple(range(len(b.points)-n,len(b.points)))])
    b.ids.extend([b.slots.index(mat)]*((len(path)-1)*n+2))
    b.smooth.extend([True]*((len(path)-1)*n)+[False,False])


def shaft(b,p0,p1,r,m,n=14,chamfer=1):
    t=V(p1)-V(p0)
    d=t.length
    v=min(chamfer,d*.4,r*.4)
    rot=t.to_track_quat('Z','Y').to_matrix()
    b.solid([(r-v,0),(r,v),(r,d-v),(r-v,d)],m,n,p=p0,rot=rot)


def socket_screw(b,s,p,r,h,material=None,rot=None,n=18):
    """Small flush flanged screw with a genuine inset six-flat drive.
    p is the level of the CROWN, also the limit on axial projection."""
    mat=material if material else s['bolt']
    circle=[(cos(i*tau/n),sin(i*tau/n)) for i in range(n)]
    def ring(radius):
        return [(x*r*radius,y*r*radius) for x,y in circle]
    def socket(radius):
        out=[]
        for i,(x,y) in enumerate(circle):
            k=r*radius/cos((tau*i/n)%(pi/3)-pi/6)
            out.append((k*x,k*y))
        return out
    loft(b,[(-h,ring(1.01),s['film']),(-.66*h,ring(1.01),s['ring']),
            (-.63*h,ring(.88)),(-.27*h,ring(.88),s['shine']),
            (0,ring(.745),mat),(0,socket(.365),s['ring']),
            (-h*.24,socket(.31),s['groove']),(-h*.91,socket(.31),s['black'])],
         mat,p,rot)


# ---- Finish library


def stock():
    """Clean flight metal. Different cutting speeds on the extrusions,
    nickel land, aluminium sidewalls and ground strike plate."""
    k=base.kit('SEAL')
    s={}
    def metal(key,name,col,met,rough,grain=0):
        m=s[key]=k.mat(name,col,met,rough)
        if grain:
            cut_finish(m,rough,grain)
        return m
    metal('rim','Turned nickel','DCDDD6',.91,.205,1)
    metal('shoulder','Spanner shoulder','C5C6BF',.91,.179,.7)
    metal('edge','Wheel polished bevel','E4E1D4',.95,.155,.6)
    metal('land','Joint face lapped','CECDC4',.87,.24,.8)
    metal('neck','Rolled 2024','919489',.729,.442,.87)
    metal('cm','Steel housing','B1B8BD',.84,.303,.83)
    metal('dull','Anodized recess','777E7E',.65,.425,.75)
    metal('groove','Tool relief','464647',.56,.43)
    metal('film','Dry film lubricant','2E3034',.27,.476)
    moulding(metal('seal','Silicone elastomer','33302F',.055,.52))
    moulding(metal('boot','Moulded cuff','2C2B29',.098,.465))
    metal('black','Gland shadow',shared.CARBON,.135,.6)
    metal('copper','Copper witness','B87752',.814,.284,.94)
    metal('amber','Interface overlap','985839',.72,.304,.58)
    metal('rose','Seating compound','CD8568',.21,.43)
    metal('alloy','Hard coat lug','655D4E',.74,.355)
    metal('bolt','Plated heads','B8B6AA',.86,.26)
    metal('die','Bolt coining','928E82',.74,.322)
    metal('shine','Wrench rub','DDD9CB',.92,.196)
    metal('ring','Hardened seat','666B6E',.75,.346)
    metal('wire','Safety wire','979A98',.733,.31)
    metal('paint','Inspection enamel','853621',.099,.445)
    moulding(metal('rub','Drawn mould line','484843',.15,.36))
    moulding(metal('rosin','Folded amber return','965633',.69,.278))
    moulding(metal('honey','Tacked copper end','C18047',.74,.255))
    metal('oxide','Index lacquer','892F19',.08,.48)
    metal('ochre','Inspector ochre','AB7537',.118,.469)
    # Satin actuator housing, with rolled edges on insulated struts.
    metal('strut','Satin struts','E1DFD8',.55,.37)
    metal('hub','Polished cap','D1CFC9',.822,.258,.62)
    metal('bead','Flange liner','AC9084',.53,.425)

    return s


def cut_finish(m,rough,grain):
    """Local-space tool feed and a much slower change in cutting polish.
    Feed is measured axially along a wall, radially on a face."""
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    def node(typ,x,y):
        n=nodes.new('ShaderNode'+typ)
        n.location=(x,y)
        return n
    tex=node('TexCoord',-1640,270).outputs['Object']
    slow=node('TexNoise',-920,550)
    link(tex,slow.inputs[0])
    slow.inputs['Scale'].default_value=13.
    slow.inputs['Detail'].default_value=3.4
    xy=node('VectorMath',-1440,110)
    xy.operation='MULTIPLY'
    link(tex,xy.inputs[0])
    xy.inputs[1].default_value=(1,1,0)
    radius=node('VectorMath',-1250,110)
    radius.operation='LENGTH'
    link(xy.outputs[0],radius.inputs[0])
    axial=node('SeparateXYZ',-1440,-130)
    link(tex,axial.inputs[0])
    feed=node('Math',-1050,110)
    feed.operation='ADD'
    link(radius.outputs['Value'],feed.inputs[0])
    link(axial.outputs['Z'],feed.inputs[1])
    xyz=node('CombineXYZ',-880,100)
    link(axial.outputs['X'],xyz.inputs[0])
    link(axial.outputs['Y'],xyz.inputs[1])
    link(feed.outputs[0],xyz.inputs[2])
    scale=node('VectorMath',-700,90)
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(17,17,635)
    link(xyz.outputs[0],scale.inputs[0])
    fine=node('TexNoise',-505,70)
    link(scale.outputs[0],fine.inputs[0])
    fine.inputs['Scale'].default_value=1
    fine.inputs['Detail'].default_value=2.5
    blend=node('Math',-490,500)
    blend.operation='ADD'
    link(fine.outputs[0],blend.inputs[0])
    link(slow.outputs[0],blend.inputs[1])
    remap=node('MapRange',-290,500)
    link(blend.outputs[0],remap.inputs[0])
    remap.inputs[1].default_value=.52
    remap.inputs[2].default_value=1.48
    remap.inputs[3].default_value=rough-.085*grain
    remap.inputs[4].default_value=rough+.105*grain
    link(remap.outputs[0],bs.inputs['Roughness'])
    bump=node('Bump',-260,10)
    bump.inputs['Strength'].default_value=.53
    bump.inputs['Distance'].default_value=.000029*grain
    link(fine.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    tan=node('Tangent',-250,-230)
    tan.direction_type='RADIAL'
    tan.axis='Z'
    bs.inputs['Anisotropic'].default_value=.28
    link(tan.outputs[0],bs.inputs['Tangent'])


def satin(s):
    """Measured-mean roughness variation on the two broad curved surfaces.
    Project along the turned axis so the direction stays circumferential,
    including across the angular seam. Leave the polished lands clean."""
    import assets
    maps={}
    for key in ('acg_metal009','acg_metal011'):
        # Separate ownership even if a second package uses the same source.
        im=bpy.data.images.load(assets.path(key,'rough'),check_existing=False)
        im.name='SEAL_'+key+' finish'
        im.colorspace_settings.name='Non-Color'
        maps[key]=im
    for key,src,revs,axial,gain,dy in [
            ('neck','acg_metal009',4,1.38,.79,.71),
            ('cm','acg_metal011',5,1.75,.73,.115),
            ('alloy','acg_metal011',0,2.9,1.02,.55),
            ('bolt','acg_metal009',0,5.,.54,.103)]:
        mat=s[key]
        link=mat.node_tree.links.new
        nodes=mat.node_tree.nodes
        def node(typ,x,y=-810):
            n=nodes.new('ShaderNode'+typ)
            n.location=(x,y)
            return n
        tex=node('TexCoord',-2080).outputs['Object']
        coord=tex
        if revs:
            comp=node('SeparateXYZ',-1870)
            link(tex,comp.inputs[0])
            angle=node('Math',-1670)
            angle.operation='ARCTAN2'
            link(comp.outputs['Y'],angle.inputs[0])
            link(comp.outputs['X'],angle.inputs[1])
            uv=node('CombineXYZ',-1490)
            link(angle.outputs[0],uv.inputs[0])
            link(comp.outputs['Z'],uv.inputs[1])
            coord=uv.outputs[0]
        mul=node('VectorMath',-1310)
        mul.operation='MULTIPLY'
        mul.inputs[1].default_value=(revs/tau if revs else axial,axial,axial)
        link(coord,mul.inputs[0])
        offset=node('VectorMath',-1110)
        offset.operation='ADD'
        link(mul.outputs[0],offset.inputs[0])
        offset.inputs[1].default_value=(.321,dy,0)
        sampler=node('TexImage',-917)
        sampler.image=maps[src]
        if not revs:
            sampler.projection='BOX'
            sampler.projection_blend=.15
        link(offset.outputs[0],sampler.inputs['Vector'])
        finish=node('Math',-616)
        finish.operation='SUBTRACT'
        link(sampler.outputs[0],finish.inputs[0])
        finish.inputs[1].default_value=.469 if src.endswith('009') else .536
        result=node('Math',-412)
        result.operation='MULTIPLY_ADD'
        result.use_clamp=True
        link(finish.outputs[0],result.inputs[0])
        result.inputs[1].default_value=gain
        p=nodes.get('Principled BSDF')
        dest=p.inputs['Roughness']
        if dest.links:
            link(dest.links[0].from_socket,result.inputs[2])
        else:
            result.inputs[2].default_value=dest.default_value
        link(result.outputs[0],dest)


def moulding(m):
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    tex=n.new('ShaderNodeTexCoord')
    tex.location=(-780,60)
    pore=n.new('ShaderNodeTexNoise')
    pore.location=(-570,65)
    link(tex.outputs['Object'],pore.inputs[0])
    pore.inputs['Scale'].default_value=296.
    pore.inputs['Detail'].default_value=2.1
    bs=n.get('Principled BSDF')
    remap=n.new('ShaderNodeMapRange')
    remap.location=(-320,165)
    remap.inputs[3].default_value=m.roughness-.134
    remap.inputs[4].default_value=m.roughness+.117
    link(pore.outputs[0],remap.inputs[0])
    link(remap.outputs[0],bs.inputs['Roughness'])
    bump=n.new('ShaderNodeBump')
    bump.location=(-330,-180)
    bump.inputs['Strength'].default_value=.31
    bump.inputs['Distance'].default_value=.000085
    link(pore.outputs[0],bump.inputs['Height'])
    link(bump.outputs['Normal'],bs.inputs['Normal'])


def glazed(s):
    """Positive pressure masks polish a face. A glazed edge also breaks
    the concentric feed pattern inside that area."""
    for key in ('rim','cm','land','edge','shoulder'):
        m=s[key]
        tree=m.node_tree
        nodes=tree.nodes
        link=tree.links.new
        p=nodes.get('Principled BSDF')
        att=nodes.new('ShaderNodeAttribute')
        att.attribute_name=WEAR
        att.location=(-807,-430)
        af=att.outputs['Fac']
        remap=nodes.new('ShaderNodeMapRange')
        remap.location=(-513,-410)
        link(af,remap.inputs[0])
        remap.inputs[3].default_value=.53
        remap.inputs[4].default_value=.12
        dest=p.inputs['Roughness']
        constant={'shoulder':.085,'land':.115,'rim':.134,'cm':.194,'edge':.10}[key]
        mix=nodes.new('ShaderNodeMixRGB')
        mix.location=(-222,832)
        val=dest.links[0].from_socket
        link(af,mix.inputs[0])
        link(val,mix.inputs[1])
        mix.inputs[2].default_value=(constant,)*3+(1.,)
        link(mix.outputs[0],dest)
        bump=next(n for n in nodes if n.type=='BUMP')
        link(remap.outputs[0],bump.inputs['Strength'])


# ---- Shared machining operations


def milled_ports(b,profile,n,span,holes,s):
    """Spot-face a set of service holes INTO an existing round sidewall.

    Unroll a few of its quads around each hole and bridge the boundary down
    through the cut. Centres are half way along the span. Inputs per hole:
    clock index, width in steps, outside radius, depth and radial insert.
    """
    first=n*span
    radius,z=profile[span][:2]
    center=(z+profile[span+1][1])*.5
    assert radius==profile[span+1][0]
    removed=set()
    def face(loop,m,smooth=True):
        if m not in b.slots:
            b.slots.append(m)
        b.ids.append(b.slots.index(m))
        b.smooth.append(smooth)
        b.faces.append(loop)
    for index,steps,r,depth,insert in holes:
        k0=round(index-steps/2)
        a=(k0+steps/2)*tau/n
        for k in range(steps):
            removed.add(first+(k0+k)%n)
        bottom=[first+(k0+k)%n for k in range(steps+1)]
        top=[v+n for v in bottom[::-1]]
        square=bottom+top
        # Sample 24 points. Uninterrupted outer cylinder, narrow chrome
        # bevel, bare wall and shadowed base of the actual counterbore.
        N=24
        start=len(b.points)
        if insert:
            rings=[(r,0,s['die']),(r-.36,-.18,s['shine']),(r-.73,-.87,s['ring']),
                   (r-.73,-depth+.44,s['ring']),(r-1.12,-depth,s['film'])]
        else:
            # The blind sockets for the spanner have an abraded seat,
            # a fresh entry chamfer and an unpolished drilled bottom.
            rings=[(r,0,s['edge']),(r-.31,-.22,s['die']),
                   (r-1.28,-.28,s['bolt']),(r-1.94,-.97,s['dull']),
                   (r-1.94,-depth+.64,s['groove']),(r-2.23,-depth,s['groove'])]
        for ri,(radial,h,m) in enumerate(rings):
            off=len(b.points)
            for j in range(N):
                phi=pi*1.25+j*tau/N
                angle=a+cos(phi)*radial/radius
                b.points.append(polar(angle,radius+h,center+sin(phi)*radial))
                if ri<len(rings)-1:
                    q=off+j
                    t=off+(j+1)%N
                    face((q,t,t+N,q+N),m)
            if ri==len(rings)-1:
                face(tuple(range(off,off+N)),m,False)
        # Match corners to quadrants, fan from each unbroken wall edge.
        indices=[round(j*6/steps) for j in range(steps+1)]
        indices += [j+12 for j in indices]
        indices += [N]
        m=b.slots[b.ids[first]]
        for j,v in enumerate(square):
            w=square[(j+1)%len(square)]
            lo,hi=indices[j:j+2]
            middle=(lo+hi)//2
            for u in range(lo,hi):
                face((v if u<middle else w,start+(u+1)%N,start+u),m)
            face((v,w,start+middle%N),m)
        if insert:
            insert(a,radius,center,r,depth)
    for i in sorted(removed,reverse=True):
        del b.faces[i],b.smooth[i],b.ids[i]


def inspection_line(b,fn,profile,mat,seed,depth=.26):
    """Short pull of lacquer over more than one level of metal. Each row
    gives the distance up the stroke, height, width and lateral shift."""
    rng=random.Random(seed)
    pts=[]
    count=7
    for i,(u,h,w,k) in enumerate(profile):
        for j in range(count):
            t=j/(count-1)*2-1
            x=u+(rng.uniform(-.17,.17) if 0<i<len(profile)-1 else 0.)
            y=t*w*.5+k+rng.uniform(-.12,.12)
            z=h+depth*((1-t*t)**.46-.35)+rng.uniform(-.051,.048)
            pts.append(fn(x,y,z))
    b.add(pts,[(i,i+count,i+count+1,i+1) for i in range(len(pts)-count) if i%count!=count-1],mat,True)


def index_marks(s):
    """Assembled angular registration, applied to the outer heel of each
    turned piece. The mating faces and both contact lands stay bare."""
    for ship,deg in ((LM,-146.45),(CM,26.38)):
        b=Batch()
        if ship==LM:
            # A faded pair of dividers' scribe lines running up to the break.
            stripe=[(-7.92,517.97,4.56,-.1),(-7.27,518.02,5.85,.12),
                    (-5.82,518.04,5.29,.03),(-4.3,518.02,5.46,.06),
                    (-2.51,518.01,5.73,-.05),(-1.54,517.99,5.5,.0),
                    (-1.33,517.89,5.32,.03)]
        else:
            stripe=[(-12.42,517.94,4.28,.12),(-12.1,518.03,4.7,.04),
                    (-11.25,518.01,4.67,.14),(-8.16,518.03,4.55,.06),
                    (-6.73,518.06,4.64,.0),(-5.72,518.04,4.78,.01),
                    (-4.22,518.03,4.59,-.1),(-4.0,517.89,4.1,-.16)]
        def pp(x,y,h):
            return polar(rad(deg)-y/518,h,x)
        inspection_line(b,pp,stripe,s['oxide'],SEED+(85 if ship==LM else 115),.126)
        # Narrow alignment prick beside the painted index, at the same
        # azimuth relative to the two ships' docking transform.
        k=-4.42 if ship==LM else 5.61
        start=-7.51 if ship==LM else -12.1
        end=-1.27 if ship==LM else -4.45
        inspection_line(b,pp,[(start,518.,.57,k),(.5*(start+end),518.,.73,k),
                        (end,518.,.52,k)],s['groove'],516,.15)
        b.fit(ship,'Seating index')


def barrel_ports(b,p,s):
    """Two retainers per fork on a common 42 mm pitch. The set has been
    checked at assembly with alternating inspection compound and dye."""
    tools=Batch()
    rng=random.Random(SEED+47)
    holes=[]
    stripes={0:(1.61,'ochre'),1:(.94,'oxide'),3:(-2.47,'oxide'),
             4:(2.09,'ochre'),6:(-1.3,'oxide'),11:(1.53,'ochre'),18:(.4,'oxide')}
    def stud(a,r,z,w,d):
        i=len(done)
        done.append(a)
        axis=rz(a)@OUT
        basis=axis@rz(rng.uniform(-pi,pi))
        surf=s[('die','bolt','ring','bolt','die','bolt','ring')[i%7]]
        crown=r-rng.uniform(.19,.54)
        nr=w-rng.uniform(.43,.84)
        socket_screw(tools,s,polar(a,crown,z),nr,d-.13,surf,basis,n=18)
        if i in stripes:
            angle,ink=stripes[i]
            u,v=cos(angle),sin(angle)
            def point(x,y,h):
                return polar(a+(x*u-y*v)/r,h,z+x*v+y*u)
            # The paint follows the head down into the counterbore, then
            # over its chamfer onto the barrel. Tiny tails left by the brush.
            length=(11.4,9.53,10.84)[i%3]
            weight=(1.07,1.22,1.15,1.29)[i%4]
            profile=[(3.02,crown-.1,.82,.09),(3.76,crown+.06,1.76,.05),
                (.741*nr,crown+.11,2.2,.14),(.86*nr,crown-.67,1.96,.03),
                (6.15,r-.95,2.18,.13),(6.54,r-.61,2.17,.06),
                (7.34,r+.11,2.64,.07),(7.74,r+.12,2.23,.22),
                (8.28,r+.09,2.09,.21),(length-.68,r+.068,1.83,.07),
                (length-.22,r+.034,1.36,.1),(length,r-.13,.85,.23)]
            inspection_line(tools,point,[(x,h,f*weight,k) for x,h,f,k in profile],s[ink],SEED+i)
    done=[]
    for j in range(N_STATIONS):
        at=(j+.5)*N_TURN/N_STATIONS
        for sign in (-1,1):
            holes.append((at+sign*2.5,3,7.35,4.6,stud))
    span=next(i for i,x in enumerate(p) if x[1]==-95)
    milled_ports(b,p,N_TURN,span,holes,s)
    tools.fit(CM,'Trunnion retainers')
    index_marks(s)


def radial_normals(mesh,r0,zlo,zhi):
    """Tool paths on an analytic cylinder. At changes in tessellation by a
    hole the rolled face is still round, even beside the lead-in chamfer."""
    # Preserve automatically split normals everywhere else.
    normals=[]
    for v,n in zip(mesh.loops,mesh.corner_normals):
        p=mesh.vertices[v.vertex_index].co
        x,y,z=p*1000
        if zlo-.01<z<zhi+.01 and abs(math.hypot(x,y)-r0)<.04:
            ref=V((x,y,0)).normalized()
            if n.vector.dot(ref)>.975:
                normals.append(ref)
                continue
        normals.append((0,0,0))
    mesh.normals_split_custom_set(normals)


# ---- Principal profiles and seals


def eagle_neck(s):
    e,ni,wall,relief,anod=s['edge'],s['rim'],s['neck'],s['groove'],s['dull']
    # Original stepped foot and straight .486 neck. Relief behind the lip.
    # Two square-bottom channels with short lead-in chamfers inboard.
    turn(LM,'Dock rim',[
        (530,-410),(532.1,-349),(532.5,-330),(533,-283),
        (532.8,-281),(532.2,-279.5,ni),(530,-277),(489,-235,wall),
        (487,-232.5),(486.2,-230.6),(486,-228),
        (486,-221,ni),(485.4,-220,relief),(485.4,-218.5,ni),
        (486,-218),(486,-211,wall),(486,-76),(487,-73,anod),
        (R,-57),(R,-12,relief),(517,-10),(517,-8.83,ni),
        (517.46,-8.56,e),(517.88,-8.03),(R,-7.51,ni),
        (R,-1.12,e),(517.91,-.70,e),(517.67,-.29,anod),(517.2,0,s['land']),(514.7,0,s['land']),(510,0,s['land']),
        (509.,0,ni),(508,-1,relief),(508,-2.4),(507.4,-3,anod),
        (444,-3,ni),(443.4,-2.4),(443,-1.6,s['land']),
        (430,-1.6,relief),(429,-2.6),(427.4,-2.6,ni),(426.8,-1.1),
        (426.35,-.85,relief),(426,-1.3),(426,-6.5),(422,-6.5),(422,-1.6,ni),
        (421.6,-1.2),(420.45,-1.2,relief),(420,-1.65),(420,-6.5),
        (415.7,-6.5),(415.7,-1.4,ni),(414.8,-.9),(414,-.9),
        (413,0,s['land']),(407,0,e),(B,-1,ni),
        (B,-19,anod),(B+1.8,-21,relief),(B+1.8,-31,anod),
        (B,-32.5),(B,-270),(417,-404)
        ],wall)
    # Keep a sharp silver glint on the contact chamfer. Polish on
    # the broader, turned band retains the tool grain in grazing sun.
    heel=s['shoulder']
    lip=[
        (516.6,-57.8),(518.4,-56.8,anod),(519.42,-55.58),
        (525.5,-48.3,e),(526.24,-47.04,ni),(526.81,-45.53,heel),
        (527,-44,heel),(527,-40,heel),(527,-26,heel),(527,-23,heel),
        (527,-21.66,ni),(526.93,-20.82),(526.64,-19.54,e),
        (526,-18,ni),(525.48,-17.32,e),(520.21,-10.96,ni),
        (519.64,-10.42),(519.04,-9.95,relief),(518.31,-9.6),(516.6,-9.4)
        ]
    b=Batch()
    b.section(lip,wall,N_TURN)
    ports=[(N_TURN*(j/N_PINBORES-135/360),2,5.24,5.25,None)
           for j in range(N_PINBORES)]
    milled_ports(b,lip,N_TURN,7,ports,s)
    o=b.fit(LM,'Ring lip',angle=25)
    radial_normals(o.data,527,-44,-22)
    turn(LM,'Tunnel seam',[
        (531,-327),(533,-326.3),(540,-317.2),(541,-315),
        (540.5,-307),(539.6,-301.5,e),(538,-300),
        (532,-300.5,relief)],anod,n=288)
    aft_boot(s)


def columbia_neck(s):
    e,ni,cm,relief,anod=s['edge'],s['rim'],s['cm'],s['groove'],s['dull']
    # Cone blankets stop here. One narrow rebate in front of the clasp,
    # a wide unbroken barrel behind it so the moving lunar return survives.
    profile=[
        (480,-270),(R,-145),(R,-99,relief),(517,-98),(517,-97,cm),
        (R,-95),(R,-56,ni),(517.88,-55.56,e),(517.5,-55,relief),(516,-54),
        (516,-40),(517,-39,ni),(517.78,-38.26,e),(R,-37.57,cm),
        (R,-34,cm),(R,-30,cm),(R,-26,cm),(R,-22,cm),
        (R,-19.1,ni),(517.9,-18.54,e),(517.23,-17.75,relief),(516,-17.3),
        (516,-14.2,s['groove']),(517.25,-13.61,ni),(517.78,-13.21,e),
        (R,-12.65,ni),(R,-4,e),(517.89,-3.51,ni),(517.65,-3.1,anod),
        (515.60,-.48,ni),(515.27,-.12,ni),(515,0,s['land']),(514.7,0,s['land']),(510,0,s['land']),(509,0,ni),(508,-1.7,anod),
        (484,-1.7,ni),(483,-3),(482.4,-3.5,relief),(482.4,-10),
        (469.6,-10),(469.6,-4,ni),(468.8,-3,s['bead']),
        (442,-3,ni),(441,-3.8,relief),(441,-10),(429,-10),(429,-3,ni),
        (427,0,s['land']),(411,0,e),(410,-1,ni),(B,-12),
        (B,-19,relief),(B+1.3,-20),(B+1.3,-27,anod),(B,-28),
        (B,-233),(B+4,-243),(460,-243)
        ]
    b=Batch()
    b.section(profile,cm,N_TURN)
    barrel_ports(b,profile,s)
    o=b.fit(CM,'Docking collar',angle=25)
    radial_normals(o.data,R,-95,-56)
    turn(CM,'Tunnel seal',[(511,-165),(517,-162),(518,-151),(512,-149)],
         s['film'],0,168)
    outer_seal(s)
    turn(CM,'Tunnel seal',[(470,-10.25),(470,-4),(471.2,-2.25),
        (472,-1.9),(480,-1.9),(481.7,-3.7),(481.7,-10.25)][::-1],
         s['rose'],3,288)
    turn(CM,'Tunnel seal',[(429.3,-10.1),(440.4,-10.1),(440.4,-3.7),
        (438.6,-1.55),(431.4,-1.55),(429.3,-3.75)],
         s['film'],4,288)


def outer_seal(s):
    # A flattened tyre under the keeper. Mould flash remains on only one
    # shoulder, worn slick where the small straps run over its crown.
    profile=[(515.8,-53.2),(521.4,-52.8),(522.7,-51),
             (523,-49),(523.22,-48.64,s['rub']),(523.23,-48.24,s['rub']),
             (523,-47.97),(523,-44.7),(522.1,-42.3),(521,-41),(515.8,-40.7)]
    b=Batch()
    n=288
    b.section(profile,s['seal'],n)
    for i,(x,y,z) in enumerate(b.points):
        a=atan2(y,x)
        r=math.hypot(x,y)
        # A little proud to either side of the squeeze, with the moulded
        # meridian almost polished out under a turn of band.
        d=abs(atan2(sin(a-rad(32.7)),cos(a-rad(32.7))))*523
        dr=.12*sin(41*a)+.056*sin(113*a+.59*z)
        dr-=.31*max(0,1-d/56)
        dr+=.15*math.exp(-((d-32)/5)**2)
        if abs(z+47.1)<2.6: dr-=.23*max(0,min(1,.67+1.4*sin(a+1)))
        b.points[i]=polar(a,r+dr,z+.085*cos(37*a)+.045*cos(11*a))
    b.fit(CM,'Tunnel seal',2,angle=37)

    # Suspended ends of a sprung strip return under the blocks of the
    # keeper. Rolled double retainers bind down the transition to the cuff.
    b=Batch()
    for sign in (-1,1):
        a=rad(32.7)+sign*.021
        e=rad(32.7)+sign*(.168 if sign<0 else .143)
        b.section([(522.13,-50.92),(523.35,-50.65),(523.68,-50.17,s['ring']),
                   (523.62,-49.51),(523.62,-44.56,s['bolt']),(523.31,-44.08),
                   (522.22,-43.8)],s['dull'],n=18,start=min(a,e),end=max(a,e))
        for offset in (.088,abs(e-rad(32.7))-.009):
            h=rad(32.7)+sign*offset
            start=len(b.points)
            b.section([(519.1,-54.03),(521.3,-53.47,s['ring']),(523.2,-51.97),
                       (524.18,-50.65,s['bolt']),(524.4,-49.54,s['die']),
                       (524.44,-44.53,s['bolt']),(524.04,-43.18),
                       (522.42,-41.61),(519.73,-40.17),(518.8,-40.21),
                       (522.1,-43.62),(523.28,-45.62),(523.1,-48.86),
                       (521.64,-51.74)],s['ring'],n=6,start=h-.0053,end=h+.0053)
            # Break the corners of the strap, round over the exposed
            # edges of the stamped bridge. A small set from the pliers.
            for i in range(len(b.points)-start):
                row,col=divmod(i,7)
                x,y,z=b.points[i+start]
                az=h+(-.0053,-.00493,-.00406,0,.00406,.00493,.0053)[col]
                az+=sign*.000112*(z+47)
                corner=(.34,.09,0.,0.,0.,.09,.34)[col]
                radius=math.hypot(x,y)
                if row<=9:
                    radius-=corner+.21*(1-abs(col-3)/3)**2
                    z-=corner*(z+47)*.14
                b.points[i+start]=polar(az,radius,z)
    b.fit(CM,'Cuff tension strip',angle=33)


def compression_faces(s):
    # Both runs press on Columbia's continuous 411–427 flat.
    b=Batch()
    for r in (417.85,424):
        b.section([(r+1.95,-6.65),(r+1.95,-1.7),(r+1.75,-.8),
                   (r+1.22,-.2),(r+.76,0),(r-.89,0),(r-1.3,-.27),
                   (r-1.72,-.78),(r-1.94,-1.92),(r-1.94,-6.65)],
                   s['seal'],288)
    b.fit(LM,'Inboard seal',angle=48)


def aft_boot(s):
    """The vulcanised join is in the outer boot. Both pressure O-rings
    remain continuous mouldings. The join is skived and compressed down
    the length of the shoulder, with a thin line of squeezed-out rubber."""
    prof=[(485,-93),(488.2,-92.1),(491.1,-90.3),(492.6,-88.2),
          (493,-86.7),(493,-83.3),(493.34,-83.03),(493.48,-82.68),
          (493.22,-82.4),(493,-82.3),(493,-74.5),
          (492.67,-72.95),(491.14,-71.6),(485,-70)]
    b=Batch()
    n=288
    b.section(prof,s['boot'],n)
    b.slots.append(s['film'])
    # Move a few meridians in towards the bond, remaining a closed skin.
    at=178
    for i,(r,z) in enumerate(prof):
        for k,(dist,offset) in enumerate(((-9,0),(-2.2,.15),(-.82,.46),
                                         (.63,.33),(1.32,-.13),(6.75,0))):
            a=tau*at/n+(dist+(z+83)*.31)/493
            j=i*n+at+k-2
            b.points[j]=polar(a,r+offset,z)
            if k==2:
                b.ids[j]=1
    b.fit(LM,'Tunnel seal',angle=33)


# ---- Eagle sleeve and bolted tabs


def pan_head(b,s,p,rot,finish=None):
    """Each side of the driver slot is half of the turned crown. Roll the
    lips down into the milled cut. The bottom is 1.68 mm below the top."""
    b.solid([(5.45,.48),(5.62,.81),(5.62,1.04,s['groove']),
             (5.48,1.16)],s['ring'],n=28,p=p,rot=rot)
    def cut(r,h):
        start=math.asin(h/r)
        return [(r*cos(a),r*sin(a))
                for a in (start+(pi-2*start)*k/14 for k in range(15))]
    # A driver bears on opposing lips of the slot. A little metal has
    # been pushed up along those edges, the opposite corners stay bright.
    for a in (0,pi):
        begin=len(b.faces)
        metal=finish or s['bolt']
        r=rot@rz(a)
        loft(b,[(1.04,cut(5.58,.77)),(1.46,cut(5.43,.77)),
                (2.06,cut(4.86,.77)),(2.44,cut(4.18,.77)),
                (2.69,cut(3.38,.84),s['shine']),(2.84,cut(2.55,1.03))],
             metal,p,r)
        for j in range(4):
            k=begin+j*15+14
            b.ids[k]=b.slots.index(s['ring'])
            b.smooth[k]=False
        if finish:
            pts=[]
            for x,h,spread in [(1.45,2.8,.03),(1.69,2.93,.15),(2.46,2.86,.34),
                               (2.81,2.75,.36),(3.61,2.6,.3),(4.24,2.31,.26),
                               (4.59,1.94,.06)]:
                y=1.08-.09*(x-1.5)
                for k,z in [(-1,h-.34),(-.37,h),(1,h-.2)]:
                    pts.append(p+r@V((x,y+spread*k,z)))
            b.add(pts,[(i,i+3,i+4,i+1) for i in range(len(pts)-3) if i%3!=2],s['shine'],True)


def sleeve_tie(b,s,rng,angle,z,r,driven):
    p=polar(angle,r-.21,z)
    rot=rz(angle)@OUT@rz(rng.uniform(-pi/2,pi/2))
    if driven:
        b.solid([(6.85,-1.05),(7,.32),(6.82,.55),(5.94,.67)],
                s['ring'],n=20,p=p,rot=rot)
        pan_head(b,s,p,rot,s['die' if z<-125 else 'ring'])
    else:
        b.solid([(4.18,-.53),(4.9,.14),(4.6,.96,s['bolt']),
                 (3,1.5),(1.85,1.62,s['ring']),(1.08,1.39)],
                s['ring'],n=16,p=p,rot=rot)


def unload(o,mode,period,decay,kind):
    """A damped elastic response driven by the actual gap, not local
    frame numbers. The docked root spacing is 13.410 m and grows at
    0.12 m/s in the opening shot. The resulting field is exactly zero
    before separation and in all three later shots.

    The attachment vertices get a zero mode vector. Shape and timing
    survive reload in native Geometry Nodes without a driver or handlers.
    """
    name='SEAL_Release '+kind
    mesh=o.data
    field=mesh.attributes.new('SEAL_Free span','FLOAT_VECTOR','POINT')
    for vertex,v in zip(mesh.vertices,field.data):
        v.vector=MM*mode(vertex.index,1000*vertex.co)
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    link=ng.links.new
    def node(typ,loc,label):
        n=ng.nodes.new(typ)
        n.location=loc
        n.label=label
        return n
    def math_node(op,a,b,loc,label):
        n=node('ShaderNodeMath',loc,label)
        n.operation=op
        link(a,n.inputs[0])
        if b is not None:
            if isinstance(b,float): n.inputs[1].default_value=b
            else: link(b,n.inputs[1])
        return n.outputs[0]
    distance=node('ShaderNodeVectorMath',(-1210,0),'Spacing')
    distance.operation='DISTANCE'
    for idx,root in enumerate((base.LM,base.CSM)):
        n=node('GeometryNodeObjectInfo',(-1450,180-390*idx),root)
        n.inputs['Object'].default_value=base.obj(root)
        n.transform_space='ORIGINAL'
        link(n.outputs['Location'],distance.inputs[idx])
    gap=math_node('SUBTRACT',distance.outputs['Value'],float(sum(SEAT.values())+.00001),(-980,0),'Open distance')
    positive=math_node('MAXIMUM',gap,0.,(-778,0),'After release')
    phase=math_node('MULTIPLY',positive,tau/(period*base.KICK),(-548,80),'First impulse')
    osc=math_node('SINE',phase,None,(-368,80),'Elastic travel')
    drag=math_node('MULTIPLY',positive,-1./(decay*base.KICK),(-548,-144),'Decay')
    env=math_node('EXPONENT',drag,None,(-368,-144),'Attenuation')
    amp=math_node('MULTIPLY',osc,env,(-154,36),'Travel')
    attribute=node('GeometryNodeInputNamedAttribute',(-167,320),'Shape of the free span')
    attribute.data_type='FLOAT_VECTOR'
    attribute.inputs['Name'].default_value=field.name
    scale=node('ShaderNodeVectorMath',(68,214),'Flex')
    scale.operation='SCALE'
    link(attribute.outputs['Attribute'],scale.inputs[0])
    link(amp,scale.inputs['Scale'])
    gn=node('NodeGroupInput',(84,430),'')
    displace=node('GeometryNodeSetPosition',(253,381),'Displace between terminals')
    go=node('NodeGroupOutput',(493,382),'')
    link(gn.outputs['Geometry'],displace.inputs['Geometry'])
    link(scale.outputs[0],displace.inputs['Offset'])
    link(displace.outputs['Geometry'],go.inputs['Geometry'])
    o.modifiers.new(name,'NODES').node_group=ng


def bond_tag(s,b,anchor,axes,angle,back):
    """Tinned lug crimped onto the sleeve-to-shoulder bond. Local y along
    the throw, z normal to the seat. Leave room to get a driver on the screw."""
    def at(x,y,z):
        return anchor+axes@V((x,y,z))
    # Raised spot, insulating finish removed under connection.
    b.solid([(11.2,-.99),(11.05,.65),(10.63,1.13,s['bolt']),
             (9.8,1.18)],s['ring'],n=28,p=anchor,rot=axes)
    tablet(b,16.6,25.8,7.6,1.05,2.6,.38,s['die'],at(0,4.87,0),axes,n=5)
    # Two creases pressed into one sleeve. A short band of sleeve is
    # blackened at the mouth where the braid starts.
    r=axes@Matrix.Rotation(-pi/2,3,'X')
    rows=[]
    for y,d,key in [(10,1.34,'die'),(11,.4,'bolt'),(11.9,0,'die'),
                    (13.6,0,'die'),(14.2,.48,'ring'),(15.3,.48,'die'),
                    (15.9,0,'die'),(17.6,0,'die'),(18.1,.45,'ring'),
                    (19,.46,'die'),(19.7,0,'bolt'),(21.2,.1,'ring'),(21.6,.63,'ring')]:
        rows.append((y,rounded_rect(12.14-d,5.57-1.46*d,2.62-.56*d,3),s[key]))
    loft(b,rows,s['bolt'],at(0,0,3.53),r)
    loft(b,[(20,rounded_rect(11.56,4.77,2.1,3)),
            (20.46,rounded_rect(11.82,4.98,2.31,3),s['film']),
            (24.78,rounded_rect(11.59,4.64,2.1,3),s['groove']),
            (25.22,rounded_rect(10.83,3.57,1.7,3))],
         s['black'],at(0,0,3.53),r)
    b.solid([(7.1,2.53),(7.31,2.88,s['bolt']),(7.24,3.69),(6.8,3.97)],
             s['ring'],32,p=anchor,rot=axes)
    if back:
        socket_screw(b,s,at(0,0,7.62),6.59,4.14,s['bolt'],axes@rz(angle),n=24)
    else:
        pan_head(b,s,at(0,0,3.35),axes@rz(angle))
    if back:
        # A stroke of lacquer, turning the corner of the hex, shoulder
        # and two separate washers. Lay it radially on each cylindrical
        # part so the outer edges of the mark also sit on the hardware.
        def paint(x,y,z):
            theta=-.472+y/x
            return at(x*cos(theta),x*sin(theta),z)
        inspection_line(b,paint,[(3.23,7.48,1.16,0),(3.76,7.68,1.87,.11),
             (4.34,7.71,2.02,.25),(4.89,7.73,2.33,.25),(5.24,7.38,2.41,.34),
             (5.88,6.54,2.66,.44),(5.94,5.36,2.74,.41),(6.11,5.13,2.68,.33),
             (6.66,4.96,2.53,.4),(6.82,4.24,2.28,.31),(7.08,3.91,2.41,.31),
             (7.39,3.4,2.49,.3),(7.41,2.77,2.34,.32),(7.81,2.65,2.22,.18),
             (8.2,2.23,2.05,.13),(8.47,1.34,1.62,.18),(9.18,1.27,1.51,.31),
             (9.72,1.08,.98,.49)],s['ochre'],SEED+301,.226)
    return at(0,24.2,3.53), axes@Y


def bond(s):
    """One short electrical equalisation strap, all of it on Eagle, over
    the insulated step between the rolled sleeve and the machined ring."""
    import region_seal_finish
    b=Batch()
    a0,a1=rad(-179.4),rad(-173.87)
    p,d=bond_tag(s,b,polar(a0,486.88,-165.4),rz(a0)@OUT@rz(rad(-30)),.42,True)
    q,e=bond_tag(s,b,polar(a1,527,-33.8),rz(a1)@OUT@rz(rad(167)),.21,False)
    b.fit(LM,'Bond terminals',angle=31)
    controls=[p,p+d*23,p+d*33+polar(a0,16,0),
              q+e*32+polar(a1,11,0),q+e*17,q]
    def curve(t):
        return sum((math.comb(5,i)*(1-t)**(5-i)*t**i*c for i,c in enumerate(controls)),V((0,0,0)))
    # Flattened, slightly curled woven strap. V wraps once around the
    # braid from the underside. Vary section twist over the unsupported arc.
    n=60
    profile=[(0,-1.18),(3.75,-1.14),(4.45,-.77),(4.76,0),(4.43,.82),(3.7,1.16),
             (1.72,1.36),(0,1.33),(-1.92,1.31),(-3.76,1.17),
             (-4.43,.83),(-4.69,.03),(-4.46,-.77),(-3.76,-1.14)]
    m=len(profile)
    st=[0.]
    for a,c in zip(profile,profile[1:]+profile[:1]):
        st.append(st[-1]+(V(a)-V(c)).length)
    st=[v/st[-1] for v in st]
    pts,faces,uv=[],[],[]
    for i in range(n+1):
        t=i/n
        center=curve(t)
        side=(curve(t+.001)-curve(t-.001)).normalized()
        out=polar(a0+t*(a1-a0),1,0)
        across=side.cross(out).normalized()
        normal=across.cross(side).normalized()
        twist=rad(21)*sin(t*pi*1.44)*sin(t*pi)
        for j,(x,z) in enumerate(profile):
            w=x*(1+sin(pi*t)*(.016*sin(26*t)+.038*cos(83*t)))
            h=z+.128*sin(j*.74+i*2.37)*sin(pi*t)
            pts.append(center+across*(w*cos(twist)-h*sin(twist))+normal*(h*cos(twist)+w*sin(twist)))
            if i==n: continue
            a=i*m+j
            h=i*m+(j+1)%m
            faces.append((a,a+m,h+m,h))
            uv.extend((t,st[j],(i+1)/n,st[j],(i+1)/n,st[j+1],t,st[j+1]))
    b=Batch()
    b.add(pts,faces,region_seal_finish.weave(),True)
    o=b.fit(LM,'Flexible bond',angle=71)
    o.data.uv_layers.new(name='SEAL_Braid',do_init=False).data.foreach_set('uv',uv)
    def span(i,v):
        t=(i//m)/n
        u=max(0.,min(1.,(t-.025)/.95))
        return sin(pi*u)**2*(polar(a0+pi/2,1.63,0)+polar(a0,-.54,.34))
    unload(o,span,.182,.158,'braid')


def roll_sleeve(s):
    """Panels bow by fractions of a millimetre. One row of pan heads
    pulls a scarf onto each next leaf, blind rivets fix the return."""
    straps=Batch()
    rivets=Batch()
    rng=random.Random(SEED+6)
    start=rad(-126.5)
    radius=486
    length=tau*radius/N_TABS
    z0,z1=-222.2,-87.5
    for j in range(N_TABS):
        alpha=start+j*tau/N_TABS
        panels=[(12.,z,True) for z in (-207,-151.3,-104)]
        xpositions=(94.,269.,477.,668.)
        panels.extend((x+rng.uniform(-1.1,1.1),-205+rng.uniform(-1,1),False)
                      for x in xpositions)
        phase=rng.uniform(0,6)
        def gauge(x,z):
            # The free edge climbs over the end of the previous segment.
            r=486.99+.14*cos(.053*x+phase+.015*z)+.08*sin(.11*z-.014*x)
            r+=.07*sin(.13*x+.056*z)*cos(.016*x+.21*z)
            r+=max(0.,1-x/13.5)*.85
            for u,w,_ in panels:
                d2=(x-u)**2+(z-w)**2
                if d2<2700:
                    r-=.31*math.exp(-d2/131)
            return r
        def wrap(x,z,r):
            # Small shear at the join of the two trimmed edges.
            a=alpha+(x+.012*(z+150)+.16*sin(z*.077))/radius
            return polar(a,r,z)
        for x,z,driven in panels:
            p=wrap(x,z,gauge(x,z))
            sleeve_tie(rivets,s,rng,atan2(p.y,p.x),z,math.hypot(p.x,p.y),driven)
        # Finer subdivision only at the roll, the tab feet and pull-downs.
        xs=sorted(set([-.55,.13,1.2,3.2,6.2,length-1.6,length+.85]
              +[float(x) for x in range(9,int(length)-3,7 if j in (0,3) else 12)]
              +[u+k for u,w,_ in panels for k in (-8,-4,0,4,8)]))
        zs=sorted(set([z0,z0+.7,z0+2.1,z1-2.1,z1-.72,z1]+
                      [float(z) for z in range(-217,-90,6 if j in (0,3) else 10)]))
        pts=[]
        for row,z in enumerate(zs):
            for i,x in enumerate(xs):
                r=gauge(x,z)
                if i==0: r-=.27
                if row in (0,len(zs)-1): r-=.26
                pts.append(wrap(x,z,r))
        N=len(xs)
        loops=[(i,i+1,i+1+N,i+N) for i in range(len(pts)-N) if i%N!=N-1]
        straps.add(pts,loops,s['neck'],True)
        # Return to the underlying shell, with the lap covering the cut edge.
        for sequence in (list(range(N)),list(range(N-1,len(pts),N)),
                         list(range(len(pts)-1,len(pts)-N-1,-1)),
                         list(range(len(pts)-N,-1,-N))):
            pts2=[]
            for i in sequence:
                v=pts[i]
                pts2.extend((v,polar(atan2(v.y,v.x),485.7,v.z)))
            straps.add(pts2,[(i+2,i,i+1,i+3) for i in range(0,len(pts2)-2,2)],
                       s['dull'],True)
    straps.fit(LM,'Tunnel sleeve',angle=38)
    rivets.fit(LM,'Sleeve fixings')


def lug_stock(s):
    from mathutils.geometry import tessellate_polygon
    b=Batch()
    # Reinforcing shim and draft. The raised boss is relieved behind the
    # bolts. Use a real pocket so the wall shadows rotate with the vehicle.
    tablet(b,122,97,14,-23,-12.5,1.3,s['groove'],n=9)
    tablet(b,119,94,13,-14,-9.4,1.55,s['dull'],n=9)
    def r(w,h,f):
        return rounded_rect(w,h,f,9)
    outer=r(96,74,5.2)
    loft(b,[(-11,r(112,89,11)),(-7.5,r(107,85,10)),
            (14.8,r(103,81,8.5)),(17.7,r(102,80,8)),
            (19.1,r(100.7,78.7,7.55),s['ring']),(20,r(99.44,77.44,6.92),s['die']),
            (20.65,r(98,76,6.2)),(20.92,r(96.95,74.95,5.67)),
            (21,outer)],s['alloy'],top_cap=False)
    # A single end-mill pass round an oblong relief and a pressed-in
    # bushing on the opposite side. Triangulate only the planar table.
    holes=[]
    lookup=list(range(len(b.points)-len(outer),len(b.points)))
    for cx,cy,width,height,corner,depth in ((.1,-26.6,52,11.6,5,6.3),(-23.5,23.1,14,14,6.92,4.9)):
        def path(inset):
            return [(cx+x,cy+y) for x,y in rounded_rect(width-2*inset,height-2*inset,corner-inset,n=6)][::-1]
        outline=path(0)
        holes.append(outline)
        lookup.extend(range(len(b.points),len(b.points)+len(outline)))
        loft(b,[(21,outline,s['die']),(20.88,path(.36),s['bolt']),
                (20.18,path(.94),s['ring']),(19.8,path(1.05),s['groove']),
                (22.34-depth,path(1.21)),(21.47-depth,path(1.57)),
                (21.12-depth,path(2.06),s['ring']),(21-depth,path(2.65))],
                s['alloy'],base_cap=False,top_cap=False)
        b.faces.append(tuple(reversed(range(len(b.points)-len(outline),len(b.points)))))
        b.ids.append(b.slots.index(s['alloy']))
        b.smooth.append(False)
    for tri in tessellate_polygon([[V(t) for t in loop] for loop in [outer]+holes]):
        face=tuple(lookup[i] for i in tri)
        p,q,v=(b.points[i] for i in face)
        if (q-p).cross(v-p).z<0: face=face[::-1]
        b.faces.append(face)
        b.ids.append(b.slots.index(s['alloy']))
        b.smooth.append(False)
    for x in (-31,31):
        # Coined seat, then a dished spring washer. Keep the black gasket
        # behind its thin returned edge. The chamfer is polished by fitting.
        b.section([(18.13,20.87),(17.94,21.35),(17.74,21.69,s['die']),
                   (17.5,21.87,s['ring']),(16.51,21.91,s['bolt']),
                   (16.21,21.79,s['groove']),(16.03,21.52,s['film']),
                   (15.9,20.9)],s['ring'],48,p=(x,-3,0))
    b.solid([(5.72,15.92),(5.86,17.61),(5.75,19.71,s['shine']),(5.32,20.19),
             (4.45,20.23,s['ring']),(4.17,20.07,s['groove']),(4.03,19.35),
             (3.7,19.25,s['bolt']),(3.6,20.96),(3.22,21.36,s['ring']),
             (1.73,21.38),(1.38,20.83,s['film']),(1.04,18.22)],
              s['die'],24,p=(-23.5,23.1,0))
    return b.mesh('SEAL_LM_Lug casting',angle=34)


def rounded_hex(r,bevel,phase=0):
    # True wrench flats. Extra vertices on the flat make the crown taper
    # from a hexagon below to a turned circle at the top.
    rr=r-bevel/cos(pi/6)
    points=[]
    for i in range(6):
        a=phase+tau*i/6
        center=polar(a,rr,0)
        for j in range(4):
            points.append(center+polar(a+pi*(j/3-.5)/3,bevel,0))
        m=polar(a+pi/6,r*cos(pi/6),0)
        v=polar(a+pi*2/3,rr/4,0)
        points.extend((m-v,m,m+v))
    return [(x,y) for x,y,z in points]


def hex_cap(b,s,p,polished,dull):
    # A circular crown chamfer trimmed by the six flats. In a conventional
    # screw blank the cut reaches farther down at the corners of the hex.
    edge=s['shine'] if polished else s['ring']
    material=s['ring'] if dull else s['bolt']
    h=rounded_hex(12.41,.53)
    cap=[(10.21*cos(atan2(y,x)),10.21*sin(atan2(y,x))) for x,y in h]
    crown=[(9.8*cos(atan2(y,x)),9.8*sin(atan2(y,x))) for x,y in h]
    first=len(b.faces)
    mark=len(b.points)
    loft(b,[(3.77,rounded_hex(11.85,.63),edge),(4.36,h),
            (11.62,h,edge),(11.96,rounded_hex(12.17,.57),s['bolt']),
            (12.22,cap,s['die']),(12.34,crown)],material,p=p)
    for i,(x,y) in enumerate(h):
        offset=.63*(math.hypot(x,y)-10.76)
        b.points[mark+2*len(h)+i].z-=offset
        b.points[mark+3*len(h)+i].z-=offset
    if polished or dull:
        first_corner=1 if dull else 3
        for opposite in (0,3):
            start=((first_corner+opposite)%6)*7
            for j in (2,3,4,5):
                index=first+len(h)+start+j
                b.ids[index]=b.slots.index(s['ring'] if dull else edge)
    # Irregularly filled die, two different depths of stamp, three raised
    # forging lines. A fine centre punch breaks the tool finish.
    high=12.6 if dull else 12.77
    b.solid([(9.22,12.24),(9.08,12.43,s['groove']),(8.81,12.54,s['die']),
             (8.48,12.53),(8.24,12.38),(7.87,12.36,s['ring']),
             (7.38,high),(3.1,high,s['die']),(2.65,high-.14,s['ring']),
             (2.34,12.37)],material,n=30,p=p)
    b.solid([(1.14,12.31),(1.11,12.5,s['groove']),(.94,12.57),(.53,12.39)],
            s['ring'],n=14,p=(.33 if dull else -.11,.24,0))
    for j in range(3):
        a=tau*j/3+pi/6+.032*j
        tablet(b,1.23,3.72-.19*j,.54,high-.18,high+.47,.19,s['bolt'] if dull else edge,
               p=V(p)+polar(a,5.26,.023*j),rot=rz(a-pi/2),n=2)
    for j in (-1,1):
        b.solid([(1.47,-.43),(1.29,.12,s['film']),(.97,.12),(.78,.015)],
                s['ring'],16,p=V(p)+V((0,10.74*j,7.6)),rot=Matrix.Rotation(-pi*j/2,3,'X'))


def bolt(s,polished=False,dull=False):
    b=Batch()
    # Two narrow bearing lands. The edge of the washer is rolled in a
    # press, leaving an undercut immediately below the wrench flats.
    b.solid([(15.88,-.07),(16.06,.33),(15.99,1.26),(15.45,1.59)],
            s['black'],48)
    b.solid([(15.42,1.21),(15.71,1.39),(15.78,2.31,s['shine']),
             (15.62,2.72),(15.17,3.01,s['bolt']),(14.64,3.12,s['ring']),
             (13.82,3.11),(13.55,2.96,s['groove']),(11.98,2.97)],
            s['ring'],48)
    b.solid([(11.85,2.93),(12.1,3.23),(12.04,3.78,s['die']),(11.53,4.13)],
            s['ring'] if dull else s['bolt'],42)
    hex_cap(b,s,(0,0,0),polished,dull)
    return b.mesh('SEAL_LM_Fitted hex',angle=24)


def lockwire(b,s,j):
    """One tight double twist pulling both flats in the tightening direction.
    The free end doubles back and is tucked down on the washer."""
    metal=s['wire']
    ends=[]
    for k,x in enumerate((-31,31)):
        zero=V((x,-3,28.6))
        rot=rz(rad(CLOCKING[2*j+1-k])+pi*k)
        def bend(theta,r,z=0):
            return zero+rot@polar(rad(theta),r,z)
        # Through the cross drilling, heel around the two corners.
        path=[bend(-90,10.55),bend(-90,11.44),bend(-95,11.67),
              bend(-116,12.6),bend(-120,13.03),bend(-124,12.7),
              bend(-146,11.69),bend(-154,11.63),bend(-177,12.75),
              bend(-180,13.03),bend(-184,12.7),bend(-207,11.73),
              bend(-214,11.72),bend(-236,12.72),bend(-240,13),
              bend(112,12.42,.19),bend(100,11.88,.37),bend(90,11.67,.51),
              bend(74,12.0,.49),bend(62,13.08,.42),bend(59.5,13.18,.41)]
        other=[bend(90,10.37),bend(90,11.23,-.39),bend(85,11.55,-.7),
               bend(74,11.91,-.71),bend(62,12.95,-.71),bend(59.5,13.13,-.61)]
        ends.append((path,other))
    n=86
    left=V((-19.5,6.54,28.51))
    right=V((19.5,-12.76,28.41))
    w=(right-left).normalized().cross(Z)
    for i in (0,1):
        segment=[]
        for h in range(n+1):
            t=h/n
            a=(i+.48)*pi+tau*(6.5+.5*(j%2))*t+.28*sin(tau*1.82*t)+.14*sin(t*34)
            segment.append(left.lerp(right,t)+.68*(cos(a)*w+sin(a)*Z)
                           +sin(t*pi)*(1.07*Z+(.7+.27*sin(t*6))*w))
        # Connect +Z to the high strand at both ends of a half turn.
        far=1-(i+j)%2
        tube(b,ends[0][i]+segment+ends[1][far][::-1],.648,metal,n=8)
    # The twisted tail stays inside the tab footprint.
    for i in (0,1):
        # One short tail emerges from the far drilling, then both ends
        # return together. The washer protects the tucked end.
        origin=ends[1][0][0]
        path=[origin+Z*(i*.8)]
        for h in range(26):
            t=h/25
            a=i*pi+t*5*pi
            path.append(V((33.5+8.8*t,8.3+2*sin(t*pi*.87)+.54*cos(a),28.6-6.5*t**3+.54*sin(a))))
        tube(b,path,.54,metal,n=5)


def torque_paint(b,s,i,x):
    """Inspection compound. Thinnest at the sharp step, slightly heavier
    over the join between the washer and the spotface."""
    rng=random.Random(SEED+i)
    a=rad(TORQUE[i])
    side=V((-sin(a),cos(a),0))
    mat=s['paint']
    flat=10.75/cos((a-rad(CLOCKING[i]))%(pi/3)-pi/6)
    profile=[(flat-.21,27.51,.09),(flat+.075,27.27,.48),
             (flat+.06,26.75,.55),(flat+.08,25.42,.74),
             (11.65,24.82,.8),(11.87,24.28,.96),(12.46,24.42,1.12),
             (14.69,24.32,.97),(15.47,24.32,1.2),(15.98,23.74,.95),
             (16.05,22.75,.78),(16.23,22.13,.86),(17.42,22.11,.9),
             (17.94,21.76,.97),(18.22,21.23,.99),(20.73,21.19,1.),
             (22.48,21.16,1.01),(23.23,21.13,.83),(23.78,21.09,.74),(23.94,20.94,.24)]
    pts=[]
    arc=9
    for j,(r,z,f) in enumerate(profile):
        centre=V((x,-3,0))+polar(a,r,z)+side*rng.uniform(-.43,.36)
        size=rng.uniform(1.5,2.18)
        for g in range(arc):
            t=pi*(g/(arc-1))
            pts.append(centre-side*(size*f*cos(t))+Z*(.61*sin(t)**.51-.45+.125*sin(5*t+.4*j))
                       +polar(a,.115*cos(t*5.1+j)+.21*cos(t-1.)*max(0.,j/18),0))
    b.add(pts,[(i,i+arc,i+arc+1,i+1) for i in range(len(pts)-arc) if i%arc!=arc-1],mat,True)
    # A small, off-centre drop at the end where the applicator lifted.
    b.solid([(.54,-.21),(.49,.1),(.31,.18)],mat,10,
            p=V((x,-3,21))+polar(a,24.41,0)+side*.6)


def tab_set(s):
    lug=lug_stock(s)
    bolts={}
    for j in range(N_TABS):
        a=rad(30)+j*tau/N_TABS
        rot=rz(a)@OUT
        origin=polar(a,502,-144)
        place(LM,part(LM,'Tunnel tab',j),lug,origin,rot)
        b=Batch()
        lockwire(b,s,j)
        for k,x in enumerate((31,-31)):
            i=2*j+k
            if i in TORQUE:
                torque_paint(b,s,i,x)
            key=i in RUBBED,i in DULLED
            if key not in bolts:
                bolts[key]=bolt(s,*key)
            p=origin+rot@V((x,-3,21))
            place(LM,part(LM,'Latch',i),bolts[key],p,rot@rz(rad(CLOCKING[i])))
        wire=b.fit(LM,'Tab lockwire',j,origin,rot,angle=46)
        if j==2:
            # Both helices bend together. Only the taut stretch between
            # the two heads is free. The tails and all lacquer stay seated.
            def span(i,v):
                u=(v.x+18.)/36.
                if 0<u<1 and v.z>26:
                    return sin(pi*u)**1.36 * V((.16,.44,-.22))
                return V((0,0,0))
            unload(wire,span,.105,.105,'lockwire')


# ---- Columbia band and copper foil


def witness_band(s):
    """Copper witness foil finishes over the forward ends of the 104
    silver strips. The rounded edge sits on a turned metal shoulder.
    Tiny compression folds stop at the clamped edge, not at a UV seam.
    """
    b=Batch()
    profile=[(517,-110.5,s['film']),(522.9,-109.1,s['amber']),
             (523.64,-108.69),(524.15,-107.38),(524.48,-105.5),
             (524.52,-103.7),(524.55,-102.1),(524.46,-100.6),
             (524.4,-98.8),(524.31,-97),(524.25,-95.6),
             (523.87,-94.6),(522.84,-94.08,s['amber']),
             (519.46,-93.66),(517.2,-93.6)]
    b.section(profile,s['copper'],N_FOIL)
    def spring(a,z):
        # A turned-under edge bridges the valley between adjacent pieces
        # of the cone. The other edge bears against the metal ferrule.
        f=max(0,min(1.,(-z-93.7)/15.))
        phi=N_STRIPS*a+.76*sin(11*a+.67)+.43*cos(31*a)+(z+101)*.173
        bridge=(.5+.5*cos(phi))**7
        ridge=(.5+.5*sin(183*a+.32*z+.55*cos(55*a-.17*z)))**6
        pinch=.27+.24*sin(35*a+3.)+.065*sin(17*a)
        wrinkle=(.103*sin(73*a+.22*z)+.054*cos(148*a-.43*z)+
                 .075*sin(247*a+.421*z)+.071*sin(21*a))
        dr=(.07*sin(24*a+1.73)+pinch*bridge+wrinkle-.3*ridge)*(.42+1.09*f)
        dz=(.28*sin(12*a+.55)+.19*cos(37*a)+.31*bridge-.17*ridge)*(.37+f)
        return dr,dz
    for i,(x,y,z) in enumerate(b.points):
        a=atan2(y,x)
        dr,dz=spring(a,z)
        b.points[i]=polar(a,math.hypot(x,y)+dr,z+dz)
    for j,(at,width) in enumerate(WRAP_ENDS):
        count=19
        k=len(b.points)
        rows=[(521.6,-108.75)]+profile[2:14]+[(519.02,-97.1)]
        b.section(rows,s['amber'],count,start=rad(at),end=rad(at+width))
        for n in range(len(b.points)-k):
            row,i=divmod(n,count+1)
            x,y,z=b.points[k+n]
            u=i/count
            # Slight slant of the cut, with a burnished corner lifted by
            # four tenths at the end of the overlap.
            a=atan2(y,x)+(z+100)*(.00031 if j==0 else -.00038)
            a+=u**6*(.00034*cos(z*1.64)+.00091*sin(z*.59))
            dr,dz=spring(a,z)
            dr+=.296+.283*u**7+.125*sin(pi*u+(z+102)*.57)
            dr+=.22*sin(tau*u*1.5+.64*z)*u**3
            dz+=.105*cos(pi*u+z*.3)
            b.points[k+n]=polar(a,math.hypot(x,y)+dr,z+dz)
    # A hand-torn return over the end of the copper lap and a second,
    # narrower temporary hold-down left under the crease at the next bay.
    # Neither protrudes onto the cone's silver blanket.
    for j,(center,width,finish) in enumerate(((24.08,16.3,s['honey']),(59.47,11.28,s['rosin']))):
        count=23
        k=len(b.points)
        rows=[(521.3,-108.91),(523.57,-108.63),(524.31,-107.92),
              (524.79,-107.22),(524.97,-106.18),(524.99,-104.52),
              (525.01,-102.49),(524.92,-100.94),(524.88,-99.6),
              (524.74,-97.6),(524.67,-95.38),(524.33,-94.41),
              (523.51,-93.69),(522.7,-93.3),(521.06,-93.17),
              (519.47,-92.6),(518.66,-91.5),(518.26,-89.9),
              (518.24,-88.5),(518.21,-86.9),(518.19,-84.73),
              (518.17,-82.71),(518.14,-81.66),(517.72,-81.58),(516.6,-105)]
        b.section(rows,finish,count,start=rad(center)-width/1048,end=rad(center)+width/1048)
        for n in range(len(b.points)-k):
            row,i=divmod(n,count+1)
            x,y,z=b.points[k+n]
            u=i/count
            a=atan2(y,x)+(z+100)*(.00027 if j==0 else -.00039)
            a+=.00028*cos(z*1.3)*(.8-u)
            r=math.hypot(x,y)
            if row>=16 and j==1:
                z=-91.5+(z+91.5)*.69
            f=max(0.,min(1.,(-z-91.)/4.))
            dr,dz=spring(a,z)
            # Match the slanted step in the foil under each strip.
            dr+=(.72 if j==0 else .69)*min(1.,max(0.,1.5-u*2))
            dr*=f
            dz*=f
            dz+=min(1.,max(0.,(z+88.)/6))*(.57*sin(u*12+1)+.2*cos(u*29)+2.2*(u-.6))
            fold=.34*math.exp(-((u-.56-.021*(z+99))/.07)**2)*math.exp(-((z+95)/5.1)**2)
            dr+=fold+.18*cos(17*u+.31*z)*math.exp(-((z+92.)/4.2)**2)
            dr+=.085*sin(pi*u*1.91+.64*z)
            dr-=.16*(2*u-1)**8
            b.points[k+n]=polar(a,r+dr,z+dz)
    b.fit(CM,'Tunnel seal',1,angle=36)


def screw_thread(b,s,start,turns,pitch=.91):
    """Single continuous thread on the keeper drawbolt. Close the ends
    below the diameter of the shank, with a short runout at the shoulder."""
    path=[]
    rings=turns*20
    for j in range(rings+1):
        t=j/20
        a=t*tau
        x=start+t*pitch
        rise=min(1,t*1.26,(turns-t)*.84)
        for off,height in ((-.47,-.09),(-.09,.406),(.056,.429),(.48,-.12)):
            r=2.49+height*rise
            path.append((x+off*pitch,r*cos(a),8.4+r*sin(a)))
    b.add(path,[(i,i+4,i+5,i+1) for i in range(4*rings) if i%4!=3],s['bolt'],True)


def band_closure(s):
    """An exposed section of the keeper over the elastomer backing.
    The draw bolt and all the turned-up ends are aft of the seal."""
    a=rad(32.7)
    b=Batch()
    for sign in (-1,1):
        x=sign*15.8
        # Rolled end and foot. A narrow captor strap returns under each.
        tablet(b,21,15,2.3,-2.8,1.18,.62,s['ring'],(x+sign*4,0,0),n=3)
        tablet(b,17,13.5,1.9,1,1.93,.42,s['bolt'],(x+sign*3,0,0),n=3)
        tablet(b,6.7,12.5,2,.9,12.5,.74,s['bolt'],(x,0,0),n=3)
        # Rolled collar, a slight step at each lip and the annular break
        # where the turned bushing bears against the sheet.
        r=Matrix.Rotation(pi/2,3,'Y')
        b.solid([(5.17,-3.98),(5.68,-3.94,s['shine']),(5.91,-3.65,s['groove']),
                 (6.09,-3.56,s['bolt']),(6.44,-3.27),(6.54,-2.99,s['bolt']),
                 (6.55,-2.82),(6.53,-2.59,s['die']),(6.46,-2.41),
                 (6.46,2.15,s['bolt']),(6.55,2.41),(6.55,2.98,s['shine']),
                 (6.43,3.3,s['ring']),(6.19,3.6,s['groove']),
                 (5.86,3.63,s['bolt']),(5.7,3.9),(5.44,3.98)],
                s['ring'] if sign>0 else s['die'],n=28,p=(x,0,8.4),rot=r)
        b.solid([(2.62,1.63),(2.7,2.17),(2.45,2.55,s['bolt']),(1.98,2.86),
                 (1.44,2.95,s['groove']),(1.17,2.53),(.82,2.27)],
                s['dull'],n=14,p=(x+sign*8.7,0,0))
    shaft(b,(-27.8,0,8.4),(24,0,8.4),2.54,s['ring'],n=20,chamfer=.31)
    rot=Matrix.Rotation(pi/2,3,'Y')
    screw_thread(b,s,-13,17)
    screw_thread(b,s,-28.17,5)
    for x in (19.8,-24.6):
        b.solid([(5.27,x),(5.94,x+.65),(5.94,x+4.3,s['shine']),
                (5.21,x+4.81)],s['bolt'],n=6,p=(0,0,8.4),rot=rot,
                smooth=False,phase=x)
    b.solid([(2.5,-27.95),(2.87,-27.54),(2.84,-24.32)],
            s['dull'],n=16,p=(0,0,8.4),rot=rot)
    b.fit(CM,'Band keeper',origin=polar(a,523,-47),rotation=rz(a)@OUT)


# ---- Retainers in the pressure faces, Eagle seats and folded Columbia latches


def ring_fasteners(s):
    rng=random.Random(SEED)
    for ship,radius,offsets,crown,r,h in (
        (LM,482,(.07,-.07),-.50,5.8,2.77),
        (CM,494,(0,),-.25,10.6,1.73)):
        b=Batch()
        socket_screw(b,s,(0,0,0),r,h,s['bolt'] if ship==LM else s['dull'])
        me=b.mesh(part(ship,'Counterbored flange bolt'))
        for j in range(N_STATIONS):
            a=tau*j/N_STATIONS + (pi/N_STATIONS-pi/2 if ship==CM else 0)
            for k,da in enumerate(offsets):
                name=part(ship,'Ring fastener',len(offsets)*j+k)
                place(ship,name,me,polar(a+da,radius,crown),rz(a+rad(rng.uniform(0,60))))

    # The bigger set of twelve hex retainers lie in the relieved valley
    # between the two lands. Do not key them out of it at release.
    b=Batch()
    b.solid([(15.9,-3.22),(16.1,-2.82),(16,-2.3),(15.7,-2.16)],
            s['groove'],n=24)
    b.solid([(14.3,-2.26),(14.1,-1.9),(13.6,-1.78)],s['ring'],n=24)
    b.solid([(12.9,-1.83),(12.9,-.88,s['shine']),(12.12,-.5)],
            s['alloy'],n=6,smooth=False)
    b.solid([(7.1,-.65),(6.7,-.48),(6.25,-.43)],s['dull'],n=16)
    stud=b.mesh('SEAL_LM_Keyed retainer')
    for j in range(N_STATIONS):
        a=tau*j/N_STATIONS
        place(LM,part(LM,'Latch stud',j),stud,polar(a,465,0),rz(a+rad(rng.uniform(-18,18))))


def receivers(s):
    """The passive seats on Eagle. Their inner ledges follow the pitch of
    the folding dogs on Columbia, staggered relative to the ring fasteners."""
    b=Batch()
    for j in range(N_STATIONS):
        a=tau*(j+.5)/N_STATIONS
        # Cut face to take the toe and the pair of locating keys in the bore.
        b.section([(407,-35),(407,-8.1),(405,-8.3),(402,-10,s['ring']),
                   (399,-14),(399,-18.8,s['bolt']),(401.6,-20.5),
                   (405.2,-21.1,s['groove']),(405.2,-31),(403,-32),
                   (403,-35)],s['dull'],n=10,start=a-.091,end=a+.091)
        for sign in (-1,1):
            ang=a+sign*.079
            b.section([(407,-37),(407,-10),(401,-10),
                       (398,-15),(398,-34),(400,-36)],s['ring'],n=3,
                      start=ang-.012,end=ang+.012)
            socket_screw(b,s,polar(ang,397.5,-25),4.35,2.8,
                         rot=rz(ang+pi)@OUT,n=12)
    b.fit(LM,'Receiving shoulders')


def link_plate(b,wheel,thickness,points,material):
    """A shear plate on one side of a pin. X is radial, second coordinate
    axial. Through thickness runs along the pin. Break both arrises."""
    y=wheel+thickness*.5
    ctr=sum((V(xz) for xz in points),V((0,0)))/len(points)
    bevel=[ctr+(V(xz)-ctr)*.925 for xz in points]
    # Sort the winding only. Keep re-entrant milled notches in the polygon.
    cross=sum(x*z1-x1*z for (x,z),(x1,z1) in zip(points,points[1:]+points[:1]))
    if cross<0:
        points,bevel=points[::-1],bevel[::-1]
    loft(b,[(0,bevel),(1.4,points),(thickness-1.4,points),
            (thickness,bevel)],material,(0,y,0),Matrix((X,Z,-Y)).transposed())


def latch_pin(s):
    # Tangential, projecting just past both cheeks.
    b=Batch()
    b.solid([(15.1,-42.3),(17.2,-41.1),(18,-40),(18,-37.6),
             (20.8,-37.2),(22,-35.6),(22,-32.6,s['ring']),
             (19,-32),(19,32,s['bolt']),(22,32.6),(22,35.6),
             (20.8,37.2,s['shine']),(17.4,37.6),(17.4,40),
             (16,41.5),(14.4,42.2)],s['bolt'],n=16)
    for sign in (-1,1):
        socket_screw(b,s,(0,0,43.4*sign),9.,2.35,s['dull'],
                     Matrix.Rotation(0 if sign>0 else pi,3,'X'),n=12)
    return b.mesh('SEAL_CSM_Trunnion')


def retracting_latch(s,bright):
    """Forked pedestal, knee joint, heel and rolled tip. The toggle has
    folded into the tunnel, entirely behind the front face."""
    b=Batch()
    # The cradle keys to the sidewall of the bore.
    tablet(b,75,140,7,-10,7,2,s['groove'],(404,0,-128),OUT,n=2)
    tablet(b,64,133,6,-16,1,1.45,s['ring'],(404,0,-128),OUT,n=2)
    for sign in (-1,1):
        link_plate(b,sign*25,11,[(383,-195),(399,-195),(403,-73),
            (396,-54),(384,-51),(373,-62),(371,-83),(383,-123)],s['dull'])
        link_plate(b,sign*14.5,8,[(365,-172),(380,-171),(380,-122),
                                      (365,-121),(359,-147)],s['bolt'])
    # Knee pin and its dark retainer.
    rot=Matrix.Rotation(pi/2,3,'X')
    b.solid([(7.3,-25),(9,-23),(9,23),(7.3,25)],
            s['bolt'],n=16,p=(372,0,-157),rot=rot)
    # Folded claw. The clear polished lips catch the last line of daylight
    # seen from the side and leave the dark space inside the throat intact.
    link_plate(b,0,22,[(374,-156),(365,-150),(357,-82),
        (352,-65),(352,-44),(361,-27),(381,-27),(386,-34),(385,-46),
        (377,-47),(376,-41),(368,-41),(368,-57),(389,-60),
        (393,-77),(374,-101)],s['ring'])
    palm=(s['ring'],s['shine'],s['die'],s['bolt'])[bright]
    # The backed toe and its working shoe. A dark break at the heel
    # distinguishes the pin from the shoe when the far wall is in light.
    tablet(b,29,22.6,4,-37.2,-27.91,1.36,s['alloy'],(372,0,0),n=2)
    tablet(b,28.5,22.63,3.2,-28.12,-25.4,.79,palm,(372,0,0),n=2)
    b.solid([(6.78,-16.6),(7.14,-15.44),(7.14,-14.84,s['groove']),
             (7.,14.84,s['die']),(7.26,15.7),(6.62,16.55)],s['die'],n=12,
            rot=rot,p=(364,0,-34.8))
    b.solid([(6.6,-15),(7.7,-13),(7.7,13),(6.6,15)],s['shine'],
            n=18,p=(358,0,-53),rot=rot)
    # Cross-pin heads on the rolled lip and the three rubbed noses.
    socket_screw(b,s,(369,0,-24.1),6.7,3.4,s['ring'] if bright==1 else s['bolt'],n=12)
    tablet(b,5,21,1.7,-26.85,-23.4,.59,s['shine'] if bright else s['ring'],
           (381,0,0),n=2)
    if bright:
        # Each patch is where the toe slides under the mating flange.
        c=(-3.6,2.1,3.4)[bright-1]
        size=(9,16,12)[bright-1]
        tablet(b,3.13,size,.88,-23.67,-23.33,.087,s['bolt'] if bright==1 else s['shine'],
               (380.8,c,0),rz(rad(2.8-bright)),n=2)
    b.solid([(9.4,-21),(11,-19),(11,19),(9.4,21)],s['alloy'],
            n=16,p=(366,0,-113),rot=rot)
    return b.mesh('SEAL_CSM_Capture lever' + (' rubbed' if bright else ''))


def latches(s):
    # The shared CSM builder measures from -Y. At the mated transform a CM
    # azimuth a faces LM azimuth 240 degrees - a.
    lever=[retracting_latch(s,i) for i in range(len(POLISHED)+1)]
    pin=latch_pin(s)
    for j in range(N_STATIONS):
        a=(j+.5)*tau/N_STATIONS-pi/2
        place(CM,part(CM,'Docking latch',j),lever[POLISHED.get(j,0)],rotation=rz(a))
        place(CM,part(CM,'Latch pivot',j),pin,polar(a,393,-66),
              rz(a)@Matrix.Rotation(pi/2,3,'X'))


# ---- Columbia forward hatch and Eagle drogue


def rocker(b,s,a,pivot,material):
    """Short half-round collars and return links above each clevis."""
    Yt=polar(a+pi/2,1,0)
    A=pivot-Yt*43
    B=pivot+Yt*43
    shaft(b,A,B,14.5,s['dull'],n=16)
    for side in (-1,1):
        P=pivot+Yt*side*34
        shaft(b,P+Yt*side*3,P+Yt*side*15,19,s['strut'],n=16,chamfer=2)
        shaft(b,P+Yt*side*14,P+Yt*side*21,13.7,s['ring'],n=8)
        # Scissors are stacked just inside the central carrier, neither
        # end is allowed to cross the open mouth of the collar.
        D=polar(a+side*.32,225,-143)
        end=polar(a+side*.73,267,-182)
        shaft(b,P,D,11.7,material,n=12)
        shaft(b,D,end,9.2,s['dull'],n=12)
        shaft(b,D.lerp(end,.27),D.lerp(end,.8),15,s['ring'],n=16)
        shaft(b,D-Z*16,D+Z*16,15.7,s['alloy'],n=16)
        shaft(b,D+Z*15,D+Z*20,9.6,s['shine'],n=8)
        shaft(b,end-Z*23,end+Z*10,16,material,n=16)


def keeper_lines(b,s):
    """Restrained cables from the mechanism to the hatch cover. The clips
    are asymmetric and the flex return has room in the recess."""
    for amount,wire in ((0,'film'),(13,'bolt')):
        path=[]
        a0,a1=rad(14),rad(121)
        for i in range(38):
            t=i/37
            a=a0+(a1-a0)*t
            r=236+amount+24*sin(t*tau+.2)
            z=-173+19*sin(pi*t)+6*sin(3*t*pi)
            path.append(polar(a,r,z))
        tube(b,path,6.58,s[wire],n=9)
        if amount==0:
            for k in (0,12,26,37):
                a=a0+(a1-a0)*k/37
                r=math.hypot(path[k].x,path[k].y)+6
                z=path[k].z+8
                tablet(b,36,17,5,-207,z,2.4,s['ring'],polar(a,r,0),rz(a),2)
                tablet(b,34,16,4,z-1,z+3,1.35,s['bolt'],polar(a,r,0),rz(a),2)
    # One bright shoe and a dark terminal block at the end of the race.
    a=rad(110)
    tablet(b,83,61,12,-207,-135,4,s['groove'],polar(a,165,0),rz(a))
    tablet(b,78,55,9,-139,-124,3,s['bolt'],polar(a,165,0),rz(a))
    shaft(b,polar(a,154,-127),polar(a,217,-144),13.4,s['ring'])
    shaft(b,polar(a,199,-139),polar(a,239,-168),8.8,s['film'])


def joint_hub(b,s):
    """Segmented flange around the central shaft cover and three spring
    retainers. The aperture is capped. No projecting docking probe."""
    for i in range(N_ARMS):
        a=-pi/2+i*tau/N_ARMS
        b.section([(58,-81),(75,-81),(81,-74),(78,-66),
                   (63,-57),(56,-56)],s['bolt'],n=11,
                  start=a-.46,end=a+.46)
        shaft(b,polar(a,48,-65),polar(a,71,-74),10.5,s['ring'],n=12)
        b.solid([(11.1,-77),(11.1,-61),(9.6,-59)],s['shine'],n=10,
                p=polar(a,67,0))
        # A stepped rim with offset studs around the closed hatch plate.
        u=a+pi/3
        b.section([(156,-205),(184,-205),(183,-184),(179,-181),
                   (167,-182),(166,-193),(157,-194)],s['ring'],n=19,
                   start=u-.69,end=u+.69)
        for j in (-1,1):
            b.solid([(9,-187),(10,-182),(9.5,-177),(8,-176)],
                    s['bolt'],n=6,p=polar(u+.51*j,173,0),smooth=False)
    # Separate the short closed cap from the three lugs that retain it.
    # There is a dark elastomer bead below the coin-bright rim. Three
    # scalloped partial seats leave a dark sliver between each arm.
    for i in range(N_ARMS):
        a=-pi/2+i*tau/N_ARMS
        for side in (-1,1):
            ang=a+side*.38
            b.section([(31,-49),(50,-51.5),(52,-49),(51,-45.5,s['ring']),
                       (49.6,-44.24,s['bolt']),(37,-43.1),(33.1,-40.23),
                       (31.9,-39.41)],s['die'],n=5,start=ang-.146,end=ang+.146)
            b.solid([(4.7,-46),(5.27,-43),(5.08,-41.8,s['bolt']),(4.47,-41.3),
                     (2.21,-41.32,s['groove']),(1.89,-42.4)],s['dull'],n=12,
                    p=polar(ang,43,0))
        # Stop block over each fork.
        tablet(b,14.4,18,4,-54,-41.9,1.21,s['ring'],polar(a,49.5,0),rz(a),n=3)
        socket_screw(b,s,polar(a,49.5,-39.6),5,4.5,s['bolt'],rot=rz(a+.25),n=12)
    b.solid([(29.2,-42),(31.6,-39,s['groove']),(31.4,-36.8),
             (30.9,-35.88,s['ring']),(30.2,-35.1,s['bolt']),(28.1,-33.72),
             (25.6,-32.45,s['hub']),(23.27,-31.59,s['groove']),
             (21.61,-32.91,s['film']),(18.46,-33.21,s['die']),
             (17.4,-30.52,s['bolt']),(14.2,-30,s['die']),(10.55,-30.4),
             (8.74,-32.13,s['ring']),(7.8,-32.42)],
            s['hub'],n=42)
    b.solid([(6.76,-32.57),(6.56,-31.4),(5.8,-31.02)],s['dull'],n=8,
            smooth=False,phase=.33)


def folded_bridge(s):
    """Flush three-legged mounting for the stowed mechanism, silhouette
    from AS11-37-5445. No forward shaft. Highest point is 30 mm INBOARD."""
    b=Batch()
    nickel=s['strut']
    satin=s['ring']
    edge=s['hub']
    b.solid([(109,-206),(110,-186,s['dull']),(100,-179),
             (86,-176),(82,-166),(82,-147,s['bolt']),
             (84,-145),(84,-135),(77,-129),(68,-127),
             (66,-108,s['ring']),(66,-89),(74,-85,s['hub']),
             (74,-76),(66,-71),(65,-67,s['dull']),
             (62.6,-66,s['groove']),(62,-63.1,s['die']),(63,-61,s['hub']),
             (58.8,-56.4,s['bolt']),(57.54,-55.4,s['ring']),(53.47,-50.1,s['hub']),
             (52,-49),(45,-46,s['dull']),(43,-45)],
            nickel,48)
    b.section([(36,-47),(36,-42,s['bolt']),(33.8,-38.8,s['ring']),
               (32,-36,s['film']),(29,-35,s['groove']),(26,-34.3),(19,-34),
               (15,-36,s['ring']),(15,-46)],edge,40)
    joint_hub(b,s)
    keeper_lines(b,s)
    for j in range(N_ARMS):
        a=-pi/2+j*tau/N_ARMS
        def p(r,z):
            return polar(a,r,z)
        tangent=polar(a+pi/2,1,0)
        # A pair of clevises against the circular plate.
        tablet(b,82,105,13,-209,-171,5,satin,p(285,0),rz(a),n=2)
        for sign in (-1,1):
            tablet(b,65,15,4,-179,-111,2.5,s['dull'],
                   p(298,0)+sign*34*tangent,rz(a),n=2)
            socket_screw(b,s,p(261,-168)+sign*34*tangent,9.2,7,rot=rz(a),n=12)
        shaft(b,p(298,-133)-48*tangent,p(298,-133)+48*tangent,16,edge)
        A=p(45,-93)
        D=p(300,-134)
        shaft(b,A,D,24,nickel,n=24,chamfer=2)
        shaft(b,A.lerp(D,.04),A.lerp(D,.264),30.5,edge,n=18,chamfer=3)
        shaft(b,A.lerp(D,.284),A.lerp(D,.322),26,satin)
        shaft(b,A.lerp(D,.753),A.lerp(D,.875),27.8,s['hub'])
        shaft(b,A.lerp(D,.886),D,30,satin)
        # Slender inboard brace and pinned return link.
        for sign in (-1,1):
            p1=polar(a+sign*.47,185,-197)
            p2=p(102,-106)+sign*13.6*tangent
            shaft(b,p1,p2,9.7,s['wire'],n=10)
            shaft(b,p1-Z*10,p1+Z*11,16,satin,n=12)
        rocker(b,s,a,p(298,-133),s['bolt'] if j==0 else s['ring'])
        # Link across the outer feet.
        leg=polar(a+tau/N_ARMS,290,-138)
        shaft(b,D,leg,5.4,s['ring'],n=10)
        shaft(b,D.lerp(leg,.08),D.lerp(leg,.18),8.6,s['shine'],n=14)
        shaft(b,D.lerp(leg,.81),D.lerp(leg,.92),9.8,s['bolt'],n=14)
        if j==0:
            # Fixed conduit protected by the lower, wide arm.
            pts=[A.lerp(D,.07)+tangent*33,A.lerp(D,.31)+tangent*37,
                 A.lerp(D,.56)+tangent*37,A.lerp(D,.73)+tangent*34,
                 A.lerp(D,.84)+tangent*24-Z*14,D-Z*31]
            tube(b,pts,7.7,s['film'],n=10)
            for u in (.33,.68):
                shaft(b,A.lerp(D,u),A.lerp(D,u+.073),28.4,s['shine'],n=20)
                tablet(b,13,26,5,-9,12,2,s['dull'],
                       A.lerp(D,u+.036)+tangent*31,rz(a),2)
    b.fit(CM,'Recessed three arm support')


def closed_cap(s):
    # Keep the stepped shared forward hatch and black setback. Roll the
    # bottom onto a dark insert so that the three arms read separately.
    b=Batch()
    b.solid([(360,-211.5),(361,-207),(361,-201.9,s['bolt']),
             (359,-199.5),(352,-198),(337,-198,s['ring']),
             (330,-202.5),(325,-203.5,s['film']),
             (166,-203.5,s['ring']),(157,-197),(150,-196.5),
             (146,-197.4,s['groove']),(135,-203)],s['ring'],120)
    for j in range(N_STATIONS):
        a=j*tau/N_STATIONS
        socket_screw(b,s,polar(a,344,-195.3),7.9,5.,n=12)
    # Restraints on the peripheral channel.
    b.section([(398,-230),(398,-211),(396,-207),(390,-204),
               (372,-205),(369,-214),(369,-228)],s['groove'],96)
    b.fit(CM,'Hatch cap')
    folded_bridge(s)


def funnel(s):
    # Turn the original dark conical drogue inwards, with the bright rolled
    # interface at .40. Preserve the well and the three radial capture ribs.
    turn(LM,'Capture seal',[(401.3,-99),(421,-99),(417,-34),
         (412,-33),(405,-35),(402,-39),(402,-81)],s['seal'],n=144)
    turn(LM,'Drogue',[(82,-407),(410,-90),(409,-86),(403,-91),
                       (83,-401)],s['dull'],n=192)
    turn(LM,'Drogue edge',[(394,-96),(404,-95),(404,-87),(402,-85),
                           (395,-85),(393,-89)],s['rim'],n=144)
    turn(LM,'Well rim',[(81,-400),(101,-395),(97,-387),
                         (94,-385),(87,-385),(83,-389)],s['ring'],n=72)
    b=Batch()
    for j in range(N_RIBS):
        a=tau*(j+.5)/N_RIBS
        shaft(b,polar(a,373,-112),polar(a,387,-98),15,s['ring'],n=16)
        shaft(b,polar(a,101,-381),polar(a,119,-363),15,s['bolt'],n=16)
    b.fit(LM,'Drogue rib shoes')


# ---- Contact polish and tool wear


def working_faces(s):
    glazed(s)
    for ship,it in ((LM,'Dock rim'),(CM,'Docking collar'),(LM,'Ring lip')):
        me=base.obj(part(ship,it)).data
        attr=me.attributes.new(WEAR,'FLOAT','POINT')
        values=[]
        for v in me.vertices:
            x,y,z=v.co*1000
            r=math.hypot(x,y)
            a=atan2(y,x)
            t=a if ship==LM else 4*pi/3-a
            # 12 areas of higher compression between the ground faces.
            bearing=.44+.17*sin(5*t)+.27*cos(N_STATIONS*t-pi)+.097*cos(73*t)
            score=0
            if z>=-.001:
                if 509.3<r<514.92:
                    score=bearing*1.22
                elif 407<=r<=427.1:
                    score=bearing*.86
            if -8.2<z<-.001 and r>=515:
                score=.49*bearing
            for target,center,width,station in INTERRUPTIONS:
                if ship!=target or r<517.8:
                    continue
                offset=atan2(sin(a-rad(center)),cos(a-rad(center)))
                u=offset/rad(width)
                d=(z-station)+u*5.9
                f=max(0,1-4*u*u-d*d/36)
                score+=f**.57*(.84+.14*sin(184*t))
            values.append(max(0.,min(.96,score)))
        attr.data.foreach_set('value',values)


def sliding_arcs(s):
    # Small silver draw marks left where handling shoes rode on the sleeve.
    # Shallow rolled-over burrs, confined to the cylindrical heel, are at
    # least 20 mm BEHIND the joint. The contact plane itself stays flat.
    rng=random.Random(SEED+83)
    for ship,lo,hi,r,h in SLIDES:
        b=Batch()
        for j in range(9):
            u=rad(lo+rng.uniform(-2.,2.9))
            v=rad(hi+rng.uniform(-3.4,.86))
            y=h+rng.uniform(-1.67,1.8)
            width=rng.uniform(.13,.69)
            if j==0:
                width=1.12
            A=[]
            for k in range(25):
                t=k/24
                a=u+(v-u)*t
                w=width*(.1+.9*sin(t*pi)**.53)*rng.uniform(.83,1.15)
                z=y+.75*t+.20*sin(4.55*t)+.035*cos(19*t+j)
                A.extend((polar(a,r-.018,z-w*.5),polar(a,r+.046+j*.005,z-w*.26),
                          polar(a,r+.044+j*.005,z+w*.29),polar(a,r-.018,z+w*.5)))
            loops=[(i,i+4,i+5,i+1) for i in range(96) if i%4!=3]
            b.add(A,loops,s['shine'] if j%3 else s['ring'],True)
        b.fit(ship,'Draw marks')


# ---- Assembly


def build():
    """Install SEAL onto the shared factory assemblies, once per build."""
    s=stock()
    eagle_neck(s)
    columbia_neck(s)
    compression_faces(s)
    witness_band(s)
    tab_set(s)
    ring_fasteners(s)
    receivers(s)
    latches(s)
    closed_cap(s)
    funnel(s)
    satin(s)
    roll_sleeve(s)
    bond(s)
    band_closure(s)
    working_faces(s)
    sliding_arcs(s)
    import region_seal_finish
    region_seal_finish.finish(s)
