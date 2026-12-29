"""C • The last white cloud.  The two high lights in the 001 shield.

Stations around a light go clockwise on the drawing, starting just aft of
the top forward radius. Flat drawing distances are u, v, not metres. The
forming and machining dimensions below are in mm, except in shader space.
The white centre web is the uncut enamel of the shield between the flanges.
"""
from math import cos, sin, pi, tau, sqrt, exp, asin
from random import Random

import bpy
from mathutils import Vector
import shared
import base

SEED = 3761973
SIDES = (-1, 1)
# Uniform angle on corners, and extra rings at the splice.
EDGES = (147, 36, 71, 36, 156, 36, 71, 36)
GLASS_U, GLASS_V, GLASS_RADIUS = 105, 66, 20
TRIM_PITCH = .081
PIN_PITCH = .107
SPLICE = (4, .369)
# Pairs of stop/start marks in the fillet at the blade turnarounds.
JOINS = {1:((0,.417),(4,.369)),-1:((0,.318),(4,.760))}
SQUEEZE = {1:((0,.414,4.8),(0,.424,2.8),(2,.552,5.8),(4,.371,5.6),
              (4,.705,3.1),(6,.214,2.2)),
           -1:((0,.319,5.1),(0,.343,3.6),(2,.203,2.6),(4,.763,3.9),(6,.603,5.8))}
FILL = (2, .56)
PRESSED = ((1, 4, .68, .048), (1, 2, .34, .068), (-1, 0, .71, .068))
RETOUCHED = ((1, 2), (1, 15), (1, 33), (-1, 38))
FRESH = (1, 26)
# Two hardware batches with different finishing wear, not a repeating pattern.
DULL = {1:(1,5,8,16,17,25,31,38), -1:(2,3,7,11,19,23,30,39)}
BLED = {1:(1,2,5,7,8,11,15,19,22,25,29,36,39),
        -1:(0,3,6,7,10,13,22,28,30,31,35,38)}
FLAKED = ((1,2),(1,7),(1,25),(-1,3))
CHIPS = ((1, 4, .34, 3.5), (1, 4, .344, 1.9), (1, 1, .9, 2.7),
         (1, 6, .38, 2.0), (-1, 0, .28, 3.7))
TICKS = ((1, 2, .48, 19), (1, 4, .712, 35), (1, 4, .723, 29),
         (1, 5, .75, 23), (1, 0, .27, 47), (-1, 6, .63, 35), (-1, 6, .69, 18))
SWEEPS = ((1, .21, .67), (1, .82, .36), (-1, .74, .54))
DUST = ((1, 2, .47), (-1, 0, .36))
DUST_GROUPS = ((-53,5.7,13),(-24,9.5,27),(0,21,31),(62,9,15),(98,10,6))
BEAD_STEPS = 82
HEAD_ARC, PIN_ARC = 14, 9
MM = .001
D = base.PANE_D * 1000.
PREFIX = 'VISOR_'

def title(s):
    return 'P_' if s < 0 else 'S_'

def pos(s, u, v, z=D):
    return base.pane_uv('HighLight', s, u, v, MM*z, rounded=False)

def differential(s, u, v, z=D):
    # Differentiate the compound loft in the flat drawing, before corner clipping.
    e = .003
    return ((pos(s, u+e, v, z) - pos(s, u-e, v, z))/(2*e),
            (pos(s, u, v+e, z) - pos(s, u, v-e, z))/(2*e))

def normal(s, u, v, z=D):
    a,b = differential(s,u,v,z)
    return a.cross(b).normalized()*s

def contour(j, a):
    """Curve, tangent. The ellipses are the exact base.high end cuts."""
    if j == 0: return (.06+.88*a, 0, 1, 0)
    if j == 2: return (1, .1+.8*a, 0, 1)
    if j == 4: return (.94-.88*a, 1, -1, 0)
    if j == 6: return (0, .9-.8*a, 0, -1)
    theta = (j//2-1+a)*pi/2
    return ((.94 if j<4 else .06) + .06*cos(theta),
            (.1 if j in (1,7) else .9) + .1*sin(theta),
            -.06*sin(theta), .1*cos(theta))

class Station:
    """Outward transverse offset in the metric of the forming, around both radii."""
    def __init__(self, s, j, a):
        u,v,di,dj = contour(j, a)
        A,B = differential(s,u,v,4)
        t = (A*di+B*dj).normalized()
        x,y = t.dot(B), -t.dot(A)
        k = MM/(A*x+B*y).length
        self.s,self.j,self.a = s,j,a
        self.u,self.v,self.x,self.y = u,v,x*k,y*k

    def uv(self, r):
        return (self.u+self.x*r,self.v+self.y*r)

    def point(self, r, z):
        return pos(self.s,*self.uv(r),z)

def stations(s):
    rows=[]
    for j,n in enumerate(EDGES):
        aa = [i/n for i in range(n)]
        if s==1 and j==SPLICE[0]:
            aa += [SPLICE[1]+d*.001 for d in (-4.6,-2.3,-1.04,-.53,-.26,.25,.49,.81,1.36,2.29,4.7)]
        rows.extend(Station(s,j,a) for a in sorted(aa))
    return rows

class Parts:
    """Join small groups of related fittings, retaining separate material slots."""
    def __init__(self,s,name):
        self.name = PREFIX+title(s)+name
        self.s = s
        self.v,self.f,self.m,self.smooth = [],[],[],[]
    def verts(self, vs):
        i=len(self.v)
        self.v.extend(vs)
        return list(range(i,len(self.v)))
    def face(self, indices, mat, smooth=True):
        self.f.append(indices)
        self.m.append(mat)
        self.smooth.append(smooth)
    def join(self, a, b, mat, smooth=True):
        for i in range(len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),mat,smooth)
    def finish(self, collection, mats, normals=None):
        if not self.f: return
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        keys=list(dict.fromkeys(self.m))
        for key in keys:
            mesh.materials.append(mats[key])
        for f,m,smo in zip(mesh.polygons,self.m,self.smooth):
            f.material_index=keys.index(m)
            f.use_smooth=smo
        mesh.update()
        if normals is not None: mesh.normals_split_custom_set_from_vertices(normals)
        ob=bpy.data.objects.new(self.name,mesh)
        collection.objects.link(ob)
        ob.parent=base.jet()
        return ob

def lathe(c, mats, rows, name, profile, deform=None):
    """Outside facing cross-section, travelling outwards. Material on next span."""
    b = Parts(rows[0].s, name)
    prev = []
    colors=[]
    for i,(r,z,key) in enumerate(profile):
        colors.extend([r*MM]*len(rows))
        ring=b.verts(p.point(*(deform(p,r,z,i) if deform else (r,z))) for p in rows)
        if b.s==1: ring.reverse()
        if prev: b.join(prev,ring,profile[i-1][2])
        prev=ring
    ob=b.finish(c,mats)
    band=ob.data.attributes.new('VISOR_Offset','FLOAT','POINT')
    band.data.foreach_set("value",colors)
    return ob

def material(name, color, rough, metal=0, coat=0):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    m.diffuse_color=shared._linear('#'+color)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.16
    return m

def finishes():
    return dict(
        white=shared.finish('white',PREFIX+'Flange'),
        steel=material('Burnished','CAC8B9',.233,.82),
        land=material('Satin aluminium','ACADA7',.336,.73),
        slot=material('Slot','252428',.55,.26),
        zinc=material('Bite','807A6F',.47,.38),
        well=material('Bore','474440',.57,.25),
        bright=material('Bright cut','DCD8CD',.18,.84),
        soot=material('Grease line','978E7C',.49,.22),
        apron=material('Countersink shoulder','E6E4DB',.31,.07,.21),
        pin=material('Pins','BBBAB1',.33,.51),
        screw=material('Flush','CECDC5',.36,.475,.21),
        new=material('New','D6DCDC',.23,.75),
        old=material('Old cadmium','91928C',.42,.48),
        under=material('Flange undercoat','B7A983',.44,.14),
        lap=material('Hermetic','27282A',.50),
        seal=material('Seal','222329',.52),
        mastic=material('Thumbed bedding','282726',.38),
        ridge=material('Rubbed ridge','494846',.46,.045),
        jointlip=material('Joint faces','665E53',.481),
        edge=material('Lip','161B22',.37),
        joint=material('Combed in','524D48',.56),
        fillet=material('Rolled edge','D8D6C8',.27,.21,.25),
        gap=material('Dry joint','73716B',.46),
        inter=material('Interlayer','887A56',.21,.21,.4),
        temper=material('Second return','394544',.16,.43,.44),
        primer=material('Primer','AEA583',.52,.24),
        cement=material('Proud bead','786A58',.47,.05),
        tar=material('Scarf','101217',.65),
        grit=material('Trapped','988572',.74),
        fleck=material('Light strike','606E75',.42,.21,.05))

def triplex(s):
    from region_visor_optics import triplex as optics
    A,B=differential(s,.5,.5)
    n=A.cross(B).normalized()*s
    x=A.normalized()
    return optics(s,(x,n.cross(x)*s,n),SWEEPS)

def pane(c,mats,s):
    mean=normal(s,.5,.5)
    # Radius rows use uniform polar angle to avoid coarse arc facets near tangencies.
    vs=[.1-.1*cos(i*pi*.5/GLASS_RADIUS) for i in range(GLASS_RADIUS)]
    vs=vs+[.1+.8*i/GLASS_V for i in range(GLASS_V+1)]+[1-v for v in vs[::-1]]
    b=Parts(s,'HighLight')
    nn=[]
    uv=[]
    for j,v in enumerate(vs):
        k=.06*(1-sqrt(max(0,1-max(0,(abs(v-.5)-.4)*10)**2)))
        for i in range(GLASS_U+1):
            u=k+(1-2*k)*i/GLASS_U
            b.v.append(pos(s,u,v))
            uv.append((u,v))
            n=normal(s,u,v)
            e=min(v,1-v,2*u,2-2*u)
            f=.505+.052*exp(-e*29)
            d=Vector((.004*sin(u*7+v*4+s),.005*cos(v*8-u*5+s),0))
            nn.append((mean.lerp(n,f)+d).normalized())
            if i and j:
                a=len(b.v)-1
                b.face((a-GLASS_U-2,a-GLASS_U-1,a,a-1)[::s],'triplex')
    mats['triplex']=triplex(s)
    ob=b.finish(c,mats,nn)
    layer=ob.data.uv_layers.new(name='VISOR_Drawing')
    for i,loop in enumerate(ob.data.loops):
        layer.data[i].uv=uv[loop.vertex_index]

def rebate(c,mats,rows):
    # Visible cut of the PVB and its second dark-silver line under the lip.
    def interlayer(p,r,z,i):
        a=p.u*213.+p.v*98.-p.s
        width=.23*sin(1.46*a)+.152*sin(.123*a)
        return r+(width if i==3 else width*.3),z
    lathe(c,mats,rows,'Triplex return',[
        (-13,5,'temper'),(-12.18,D+.024,'temper'),(-11.6,D+.12,'lap'),
        (-10.8,D+.11,'inter'),(-9.28,D+.16,'temper'),(-7.7,D+.14,'lap'),
        (1.0,D-.75,'lap'),(3,1,'')],interlayer)

def pressed(p):
    return sum(exp(-((a-p.a)/w)**2) for s,j,a,w in PRESSED if (s,j)==(p.s,p.j))

def seal(c,mats,rows):
    def seat(p,r,z,i):
        d=pressed(p)
        if p.s==1 and p.j==SPLICE[0]:
            h=(p.a-SPLICE[1])*1000
            d+=1.33*exp(-(h/.85)**2)-.34*exp(-((h+1.24)/.68)**2)
        k=min(1,max(0,(z-7.)/1.45))
        x=43.*p.u+31.*p.v+p.s
        grain=.170*sin(2*x)+.106*sin(4.5*x+1.33)+.082*sin(7.8*x)
        return r+k*(d*(r-3)*.084+grain),z-k*(d*.74-.61*grain)
    ob=lathe(c,mats,rows,'Compression seal',[
        (-4.9,5,'edge'),(-4.65,7.13,'edge'),(-4.4,7.55,'edge'),
        (-3.7,7.97,'edge'),(-2.6,8.21,'lap'),(-1.8,8.09,'lap'),
        (-1.38,7.82,'seal'),(-.8,8.36,'seal'),(.3,8.75,'seal'),
        (2.2,8.93,'seal'),(6.15,8.81,'seal'),(6.77,8.59,'lap'),
        (7.15,8.47,'seal'),(7.9,8.87,'seal'),(9.7,8.54,'edge'),
        (10.8,8.03,'edge'),(11.26,7.26,'lap'),(11.38,5.4,'lap'),
        (13.7,4.1,'lap'),(14.6,2,'')],seat)
    a=ob.data.attributes.new('VISOR_Set','FLOAT','POINT')
    a.data.foreach_set('value',[pressed(p) for p in rows]*(len(ob.data.vertices)//len(rows)))

def bedding(c,mats,rows):
    """Drawn fillet between the cut line of the PVB and the inner bead.
    Local extra stations turn small rises and fall into the two joints.
    """
    s=rows[0].s
    fine=list(rows)
    for j,a,width in (*SQUEEZE[s],*((j,a,2.6) for j,a in JOINS[s])):
        root=Station(s,j,a)
        for i in range(-6,7):
            fine.append(travel(root,width*i*.202))
    fine.sort(key=lambda p:(p.j,p.a))
    # Keep rows monotone where the mouth of a bead meets a joint.
    fine=[p for k,p in enumerate(fine) if not k or
          p.j!=fine[k-1].j or p.a>fine[k-1].a+.000014]
    for p in fine:
        x=p.u*162.+p.v*113.-s
        width=.74*sin(.29*x)+.32*cos(.901*x+1.97)+.24*cos(3.34*x)
        height=.078*sin(.714*x+1.03)+.051*sin(x*2.17)
        # Fillet is combed towards the glass when a seal has taken a set.
        width+=.91*pressed(p)
        for j,a,w in SQUEEZE[s]:
            if p.j!=j: continue
            h=(p.a-a)*(960. if j in (0,4) else 446.)/w
            mass=exp(-(abs(h)*1.76)**2.4)
            width+=mass*(w*.66+.29*sin(h*11.))
            height+=mass*(.41+.099*w+.057*cos(h*7.8))
        for j,a in JOINS[s]:
            if p.j!=j: continue
            h=(p.a-a)*960.
            height+=.34*exp(-((h+1.16)/1.061)**2)-.53*exp(-(h/.76)**2)
            width+=.62*exp(-((h+1.91)/2.41)**2)
        p.bed=(width,height)
    def deform(p,r,z,i):
        a,h=p.bed
        k=min(1.,max(0.,(-r-3.71)/4.82))
        f=(.0,.32,.71,.88,1.,.69,.46,.16,0.)[i]
        return r-k*a,z+f*h
    lathe(c,mats,fine,'Bedding fillet',[
        (-8.65,6.88,'edge'),(-8.46,7.23,'mastic'),(-8.04,7.45,'mastic'),
        (-7.66,7.49,'mastic'),(-6.12,7.42,'mastic'),(-5.34,7.52,'mastic'),
        (-4.45,7.87,'ridge'),(-3.98,7.92,'lap'),(-3.32,7.59,'')],deform)

def land(c,mats,rows):
    # Turned edge and a low hollow before the painted feather.
    lathe(c,mats,rows,'Rebate',[
        (10.1,2.7,'lap'),(11,6.41,'lap'),(12.3,6.86,'steel'),
        (12.55,7.54,'steel'),(13.04,7.88,'steel'),(14.03,7.97,'land'),
        (16.8,7.80,'land'),(21.1,6.84,'land'),(22.35,6.24,'steel'),
        (23.12,5.63,'steel'),(23.30,4.76,'well'),(23.45,3.95,'joint'),
        (24.8,3.9,'joint'),(26.92,3.8,'gap'),(28.0,1,'')])

def fitting_wear(ob,sites,s):
    """Assign the nearest actual screw to each quad, giving wear a cause and
    keeping the shader the same size regardless of the number of heads.
    """
    mesh=ob.data
    centres=[p.point(r,1.35) for i,p,r,_ in sites]
    rng=Random(SEED+1033*s)
    activity=[rng.uniform(.812,1.32) if i in BLED[s] else rng.uniform(.19,.74)**2
              for i,p,r,_ in sites]
    mesh.attributes.new('VISOR_Fitting','FLOAT_VECTOR','FACE')
    mesh.attributes.new('VISOR_Rub','FLOAT','FACE')
    a=mesh.attributes['VISOR_Fitting']
    w=mesh.attributes['VISOR_Rub']
    for poly in mesh.polygons:
        q=poly.center
        j=min(range(len(centres)),key=lambda k:(q-centres[k]).length_squared)
        a.data[poly.index].vector=centres[j]
        w.data[poly.index].value=activity[j]

def flange(c,mats,rows):
    s=rows[0].s
    sites=list(fastener_sites(s,TRIM_PITCH,50.4,SEED+s))
    seats=[p.point(r,1.35) for i,p,r,_ in sites]
    # Subtle pillowing of the rolled edge between fixings. The flat bed
    # with the fasteners stays at its manufacturing datum.
    for p in rows:
        q=p.point(50.4,1.35)
        h=min((q-v).length for v in seats)
        p.spring=(.122+.049*sin(p.u*43+p.v*22))*(1-exp(-(h/.023)**2))
    def sprung(p,r,z,i):
        h=min(1.,max(0.,(r-56.)/5.))
        w=p.u*62.+p.v*45.+p.s*1.52
        ripple=.186*sin(w)+.116*sin(w*2.74+.77)+.105*cos(w*5.5)
        return r+h*ripple,z+p.spring*exp(-((r-34.)/6.5)**2)+h*.33*ripple
    mesh=lathe(c,mats,rows,'Enamel doubler',[
        (25.3,1.4,'fillet'),(25.45,4.14,'fillet'),(25.86,4.44,'white'),
        (26.39,4.53,'white'),(27.29,4.48,'white'),(28.74,4.29,'white'),
        (31.32,3.71,'white'),(35.50,2.63,'white'),(38.1,1.985,'white'),
        (40.14,1.60,'white'),(42.8,1.385,'white'),(44.32,1.35,'white'),
        (57.0,1.35,'white'),(60.94,1.17,'white'),(61.66,.98,'fillet'),
        (62.12,.48,'gap'),(62.84,.35,'gap'),(63.66,.26,'gap'),(63.91,-.64,'')],sprung)
    fitting_wear(mesh,sites,s)

def fastener_sites(s,pitch,r,seed):
    """Follow the actual developed trim length, rather than spacing in UV."""
    rng=Random(seed)
    idx=0
    for j in range(8):
        sample=[Station(s,j,i/40).point(r,1.35) for i in range(41)]
        length=sum((x-y).length for x,y in zip(sample,sample[1:]))
        count=max(1,round(length/pitch))
        for k in range(count):
            p=Station(s,j,(k+.5+rng.uniform(-.028,.028))/count)
            yield idx,p,r+rng.uniform(-1.18,1.18),rng.random()*pi
            idx+=1

def head(b,p,r,angle,material_id,scuffed,flaked,rng):
    """Low countersink. Rubs around the counterbore, two bevels and a recessed slot."""
    s=p.s
    N=normal(s,*p.uv(r),1.35)
    X=N.orthogonal().normalized()
    Y=N.cross(X)
    X=cos(angle)*X+sin(angle)*Y
    Y=N.cross(X)
    C=p.point(r,1.35)
    size=rng.uniform(.924,1.072)
    # Shallow differences in seating and tool size. Shoulder is almost
    # flush with the neighbouring paint and picks up spill on one side.
    h=rng.uniform(-.063,.114)
    slot=.56+rng.uniform(-.101,.179)
    # The head can lean by a fraction of a degree with tightening. Paint
    # just creeps over the rolled seat in places, avoiding a black annulus.
    lean=.010*sin(angle*5.3+C.x*113.)
    bite=.016*cos(C.z*192.-C.y*70.)
    ellipticity=.022*sin(C.x*612.+C.y*147.)
    def point(x,y,z):
        if x*x+y*y<18.1:
            z+=x*lean+y*bite
        return C+(size*x*MM*(1+ellipticity))*X+(size*y*MM*(1-ellipticity))*Y+(z*MM)*N
    steps=HEAD_ARC
    def circle(r,z,head=False):
        a=asin(slot/r)
        def rim(t):
            f=max(0.,min(1.,(r-4.2)*.65))
            radius=r+f*(.33*sin(4*t+C.x)+.12*cos(t*7+angle))
            rise=z+(h if head else 0)+f*(.048*sin(t*4.5)+.037*cos(t*3+angle))
            return point(radius*cos(t),radius*sin(t),rise)
        return b.verts(rim(half+a+(pi-2*a)*i/steps)
                       for half in (0,pi) for i in range(steps+1))
    # Roll the displaced paint up round the head. The outside edge cuts
    # below the enamel. The thin land is just proud of the seat.
    prev=circle(7.75,-.255)
    for radius,height,key in ((6.74,.061,'apron'),(5.73,.168,'apron'),
                     (5.32,.206,'apron'),(5.04,.185,'apron'),
                     (4.81,.095,'soot'),(4.63,.064,'well'),
                     (4.19,.046,'slot'),(4.123,.206,'zinc'),
                     (3.98,.310,material_id),(3.61,.351,material_id)):
        q=circle(radius,height,radius<=4.16)
        b.join(prev,q,key)
        prev=q
    for n in range(2):
        a=1-2*n
        arc=prev[n*(steps+1):(n+1)*(steps+1)]
        b.face(arc,material_id,False)
        left,right=arc[0],arc[-1]
        lip=b.verts([point(x*a,(slot-.139)*a,.221+h) for x in (-3.58,3.58)])
        cut=b.verts([point(x*a,.274*a,.059) for x in (-3.58,3.58)])
        b.face((right,lip[0],lip[1],left),'bright' if scuffed else 'zinc',False)
        b.face((lip[0],cut[0],cut[1],lip[1]),'well',False)
        if n: b.face((floor[1],floor[0],cut[1],cut[0]),'slot',False)
        floor=cut
    if flaked:
        # Paint chipped off in a crescent where a driver was dragged out.
        # Two materials break through on the one exposed shoulder.
        rng2=Random(round(C.x*17881.))
        width=rng2.uniform(1.44,2.59)
        for j in range(3):
            start=angle+j*1.83+rng2.uniform(-.32,.18)
            extent=width*(1.,.44,.17)[j]
            prev=None
            for k in range(13):
                m=k/12
                t=start+extent*m
                scale=(.55+.47*cos((m-.5)*pi))*rng2.uniform(.76,1.18)
                w=scale*(2.21,1.4,.91)[j]
                u=4.82+rng2.uniform(-.18,.35)
                R=b.verts(point(a*cos(t),a*sin(t),z) for a,z in
                          ((u,.103),(u+.23*w,.26),(u+.65*w,.218),
                           (u+.94*w,.165),(u+1.03*w,.014)))
                if prev is not None:
                    for idx,key in enumerate(('soot','zinc' if k%6 else 'old','under','apron')):
                        b.face((prev[idx],prev[idx+1],R[idx+1],R[idx]),key,False)
                prev=R
    if scuffed:
        # Burrs raised on the driving edges, and the tool just slipped
        # across the outside of the countersink.
        for d in (1,-1):
            A=b.verts(point(x*d,y*d,z+h) for x,y,z in
                    ((.23,.52,.38),(2.22,.35,.271),(3.06,.61,.435),
                    (1.87,1.20,.329),(1.45,.48,.57)))
            for i in range(4): b.face((A[i],A[(i+1)%4],A[4]),'bright',False)
        b.face(b.verts(point(x,y,z) for x,y,z in
            ((5.38,-.36,.158),(5.96,-.38,.145),(8.44,-1.13,.039),
             (7.05,-.31,.061),(6.33,-.02,.127),(5.61,.27,.165))),'zinc',False)

def screws(c,mats,s):
    b=Parts(s,'Slotted fasteners')
    rng=Random(SEED+3191*s)
    for i,p,r,angle in fastener_sites(s,TRIM_PITCH,50.4,SEED+s):
        key='new' if (s,i)==FRESH else ('old' if i in DULL[s] else 'screw')
        head(b,p,r,angle,key,(s,i) in RETOUCHED,(s,i) in FLAKED,rng)
    b.finish(c,mats)

def keepers(c,mats,s):
    """Small flush retaining pins in the unpainted glazing rail."""
    b=Parts(s,'Retaining pins')
    rng=Random(SEED-772*s)
    for i,p,_,a in fastener_sites(s,PIN_PITCH,17.83,SEED-773*s):
        r=rng.uniform(17.52,18.1)
        # Seat the counterbore across the change of slope of the alloy.
        def rail(a):
            return p.point(a,7.80-(a-16.8)*(.96/4.3))
        vec=(rail(r+1)-rail(r-1)).normalized()
        n=normal(s,*p.uv(r))
        y=n.cross(vec).normalized()
        axis=vec.cross(y)
        C=rail(r)
        size=rng.uniform(.891,1.106)
        kerf=.497+.075*sin(1.47*i+3*a)
        def point(x,y1,z):
            # Follow the convex lip on the inner side of the fastener.
            turn=max(0.,16.8-r-.977*size*x)
            return C+MM*(size*x*vec+size*y1*y+(z-.151*turn)*axis)
        def circle(rr,h):
            alpha=asin(kerf/rr)
            return b.verts(point(rr*cos(t),rr*sin(t),h) for angle in (a,a+pi)
                    for t in [angle+alpha+(pi-2*alpha)*k/PIN_ARC for k in range(PIN_ARC+1)])
        A=circle(3.61,-.39)
        key=rng.choice(('pin','pin','old','screw','zinc','screw'))
        for rr,h,mat in ((3.35,.065,'zinc'),(3.14,.146,'steel'),(2.91,.071,'well'),
                         (2.76,.065,'slot'),(2.61,.188,'zinc'),(2.36,.225,key)):
            B=circle(rr,h)
            b.join(A,B,mat)
            A=B
        # Shallow driver kerf. Its floor is bounded by the rolled shoulders.
        for side in (0,1):
            arc=A[side*(PIN_ARC+1):(side+1)*(PIN_ARC+1)]
            b.face(arc,key,False)
            sign=1-2*side
            low=b.verts(point(sign*(x*cos(a)-.345*sin(a)),sign*(x*sin(a)+.345*cos(a)),.026)
                        for x in (-2.28,2.28))
            b.face((arc[-1],low[0],low[1],arc[0]),'steel' if side else 'well',False)
            if side: b.face((first[1],first[0],low[1],low[0]),'slot',False)
            first=low
    b.finish(c,mats)

def travel(p,dist):
    """Tiny displacements along the bed in mm. Only used on isolated patches."""
    j,a=p.j,p.a
    du,dv=contour(j,a)[2:]
    A,B=differential(p.s,p.u,p.v)
    fac=(.88 if j%4==0 else .8) if j%2==0 else pi/2
    speed=(A*du+B*dv).length*fac
    return Station(p.s,j,a+dist*MM/speed)

def chip(b,p,r,z,length,width,key,rng,tilt=0.,depth=.16):
    """A little irregular exposed patch in the plane of a bevel."""
    k=rng.randint(8,13)
    v=[]
    for i in range(k):
        th=(i+rng.uniform(-.18,.18))*tau/k
        dr=.5*width*rng.uniform(.67,1.16)*sin(th)
        x=length*.5*rng.uniform(.72,1.14)*cos(th)
        v.append((travel(p,x),dr,tilt*dr))
    bottom=b.verts(q.point(r+dr,z+dz-.23) for q,dr,dz in v)
    top=b.verts(q.point(r+dr,z+dz+depth*rng.uniform(.33,1)) for q,dr,dz in v)
    if b.s>0:
        bottom.reverse()
        top.reverse()
    b.join(bottom,top,key,False)
    b.face(top,key,False)

def edge_chips(c,mats,s):
    b=Parts(s,'Enamel chips')
    rng=Random(SEED+3*s)
    for side,j,a,l in CHIPS:
        if side!=s: continue
        p=Station(s,j,a)
        chip(b,p,60.92,1.19,l+1.,2.33,'primer',rng,-.21,.135)
        chip(b,travel(p,.13),61.17,1.34,l,1.32,'well',rng,-.24,.125)
    b.finish(c,mats)

def impacts(c,mats,s):
    """Faint, tapered chips near the outside cut. Two or three reflecting facets."""
    rng=Random(SEED-283*s)
    b=Parts(s,'Tiny impacts')
    for side,j,a,offset in TICKS:
        if side!=s: continue
        p=Station(s,j,a)
        angle=rng.uniform(-1.1,1.1)
        u,v=p.uv(-offset)
        A,B=differential(s,u,v)
        t=A.normalized()
        n=A.cross(B).normalized()*s
        l=n.cross(t)
        x=t*cos(angle)+l*sin(angle)
        y=n.cross(x)
        C=pos(s,u,v)
        size=rng.uniform(.62,1.25)
        def pt(a,b,h): return C+MM*(size*a*x+size*b*y+h*n)
        p0,p1,p2,p3,p4,p5,p6=b.verts([
            pt(-.69,-.09,.027),pt(.25,-.52,-.012),pt(.92,-.23,.046),
            pt(1.72,.46,-.038),pt(-.23,.53,.031),pt(-.1,.03,.127),
            pt(-1.8,.29,-.052)])
        b.face((p0,p1,p5),'edge',False)
        b.face((p1,p2,p5),'fleck',False)
        b.face((p2,p3,p5),'fleck' if s<0 else 'zinc',False)
        b.face((p3,p4,p5),'fleck',False)
        b.face((p4,p6,p0,p5),'edge',False)
    b.finish(c,mats)

def splice(c,mats,s):
    if s<0: return
    j,a=SPLICE
    b=Parts(s,'Scarf joint')
    prev=None
    # The ends have been cut on a slight bias and compressed in the clamp.
    # The split itself sits in a trough between the raised edges.
    for i,(r,z) in enumerate([(-3.9,7.87),(-2.1,8.12),(-1.2,7.98),
                              (.41,8.74),(2.2,8.97),(5.1,8.89),
                              (7.1,8.63),(8.1,8.86),(9.72,8.55),(10.64,8.04)]):
        p=Station(s,j,a+.00005*(r-3.)+.00019*sin(.77*r))
        ring=b.verts([travel(p,x).point(r,z+h) for x,h in
                      ((-2.31,-.36),(-1.52,.21),(-.82,.33),(-.55,.03),
                       (-.26,-.266),(.41,-.23),(.66,-.06),(1.25,.11),(1.77,-.22))])
        if prev is not None:
            keys=('lap','ridge','jointlip','tar','tar','tar','ridge','lap')
            for k,key in enumerate(keys):
                b.face((prev[k],ring[k],ring[k+1],prev[k+1]),key)
        prev=ring
    b.finish(c,mats)

def bead(c,mats,s):
    if s<0: return
    b=Parts(s,'Squeezed mastic')
    j,a=FILL
    rng=Random(SEED+158)
    p=Station(s,j,a)
    prev=None
    for i in range(BEAD_STEPS+1):
        d=i/BEAD_STEPS
        q=travel(p,(d-.5)*66)
        w=max(.03,sin(pi*d)**.63)*(.86+.17*cos(29*d)+.13*cos(53*d)+rng.uniform(-.085,.085))
        center=24.91+.46*cos(d*9.3)+.14*sin(d*42)
        z=3.75+w*.42
        ring=b.verts(q.point(center+r*w,z+h*w) for r,h in
            ((-1.52,-.64),(-1.12,.49),(-.63,.98),(.58,1.12),(1.94,.74),(2.65,-.65)))
        if prev is not None:
            for k in range(len(ring)-1):
                b.face((prev[k],prev[k+1],ring[k+1],ring[k]),'joint' if k<2 else 'cement')
        prev=ring
    b.finish(c,mats)

def dust(c,mats,s):
    rng=Random(SEED-173*s)
    b=Parts(s,'Dust in the bed')
    for side,j,a in DUST:
        if side!=s: continue
        p=Station(s,j,a)
        for offset,spread,n in DUST_GROUPS:
            for i in range(n):
                q=travel(p,offset+rng.gauss(0.,spread))
                lip=rng.random()<.43
                sz=.38+1.07*rng.random()**2
                if lip:
                    r=rng.uniform(26.2,29.44)
                    z=4.48-.105*(r-27.)
                else:
                    r=rng.uniform(23.7,25.2)
                    z=3.927
                chip(b,q,r,z,sz*rng.uniform(.70,2.42),sz,
                     rng.choice(('grit','soot','primer','well')),rng,-.104,sz*.24)
    b.finish(c,mats)

def age(c,mats,s):
    splice(c,mats,s)
    bead(c,mats,s)
    dust(c,mats,s)
    edge_chips(c,mats,s)
    impacts(c,mats,s)


def build():
    c=bpy.data.collections.new('VISOR')
    bpy.context.scene.collection.children.link(c)
    mats=finishes()
    from region_visor_surface import surface
    surface(mats)
    originals=[]
    for s in SIDES:
        rows=stations(s)
        pane(c,mats,s)
        rebate(c,mats,rows)
        seal(c,mats,rows)
        bedding(c,mats,rows)
        land(c,mats,rows)
        flange(c,mats,rows)
        screws(c,mats,s)
        keepers(c,mats,s)
        age(c,mats,s)
        originals.extend(base.part('HighLight'+tag,s) for tag in
                         ('','.seal','.rim','.Trim.Heads','.Trim.Slots'))
    for ob in originals:
        ob.hide_render=ob.hide_viewport=True
