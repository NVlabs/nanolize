"""C • ARMS. Dress the nine service trucks of shared.tower, in their local frames.

The shared hinge, ram withdrawal and sleeve keys stay attached. Truck -Y points
out, Z=0 is the connector centre. Head +Y runs back into the shoe. The white
room is parked with -X to the morning light. No dependency on evaluation order.
"""
import math
import random
from math import tau, pi, sin, cos
from types import SimpleNamespace
import bpy
from mathutils import Vector as V, Matrix
import base as b
import shared as s

SEED = 390506
TRUCKS = tuple(range(1, 10))
MOVING = (4, 5, 6, 7, 8)
TRANSFER = (1, 4, 5, 6)
BUNDLES = (1, 2, 4, 5, 6, 7, 8)
BLEACHED = (2, 5, 7, 8)
GATES = (4, 6, 8)
TAPE = (4, 5, 6, 7)
CLIPS = (1, 4, 5, 6, 7, 8)
GATE_X = .91
# Measured along each dark outer service loop, not changing vehicle contacts.
# Peak, separation of the two feed bends, outside curve radius, drop of the bight.
FEEDS = {
    1: (1.94, .12, .137, .74),  2: (1.53, .09, .066, .52),
    4: (2.016, .237, .134, .422),  5: (1.751, .106, .084, .281),
    6: (2.936, .372, .143, .633), 7: (2.287, .256, .099, .345),
    8: (1.829, .118, .106, .514),
}
Z = V((0,0,1))
X = V((1,0,0))
Y = V((0,1,0))

# Pneumatic hose to the swaged end, keeper wire to the same ferrule, hose OD,
# and range time of the first heavy buffeting as the stack overtakes the shoe.
# Unequal, purposely. Each length is in metres. No shot-dependent rest poses.
TAILS = {
    4: (3.15, 2.53, .142, 2.78),
    5: (2.34, 1.99, .119, 3.48),
    6: (3.00, 2.78, .152, 3.58),
    7: (2.59, 2.18, .127, 2.48),
    8: (2.51, 2.61, .144, 3.24)
}
HOSE_SEGMENTS, LANYARD_SEGMENTS = 10, 7
SOLVE_HZ = 96
SWIVEL = V((.935,.026,-.212))
SHACKLE = V((-.542,-.016,-.381))

def materials():
    k=s._Kit('ARMS_Yard')
    def finish(name, pigment, metal, rough, scale, chalk):
        m=k.mat(name,pigment,metal,rough,noise=8.5,bump=.00065)
        s._lut_finish(m,scale,chalk)
        return m
    return SimpleNamespace(
        bleach=finish('Salty upper web','CE795F',.18,.56,1.31,.46),
        spent=finish('Chalk over lead','B85F43',.21,.62,1.08,.54),
        old=finish('Unwashed bays','872E1E',.2,.53,1.61,.644),
        oil=finish('Lubricated ring','382421',.26,.27,2.5,.46),
        new_red=finish('Red oxide repair','B63B20',.21,.397,1.13,.39),
        wrap=finish('Lagging cloth','CEC4AD',.15,.71,2.53,.55),
        alum=finish('Rolled jacket','A6A7A1',.61,.396,2.75,.612),
        cold=finish('Condensate on jacket','F5F8F7',.04,.778,2.15,.145),
        chalk=finish('Sun shop coat','BE593A',.21,.59,1.58,.42),
        dark_oxide=finish('Red lead','9B3B26',.26,.49,1.19,.635),
        oxide=finish('Vermilion',s.OXIDE,.23,.48,1.9,.53),
        primer=finish('Lead primer','8B3723',.19,.50,2.6,.43),
        repair=finish('Touch up','B8391E',.17,.36,1.7,.27),
        brown=finish('Oil stain','563024',.28,.36,3.5,.62),
        rail=finish('Caution',s.LUT_YELLOW,.25,.43,3.5,.42),
        ochre=finish('Faded guard','D99030',.19,.52,2.7,.59),
        graphite=finish('Ferric grey','464843',.42,.47,3.6,.51),
        rubber=finish('Black rubber','25282C',.06,.49,4.6,.39),
        hose=finish('Armoured hose','41464B',.27,.36,5.0,.56),
        tin=finish('Hot dipped zinc','939D9E',.67,.38,4.,.41),
        steel=finish('Plated',s.DURAL,.78,.29,5.6,.35),
        linen=finish('Canvas tape','BCAB8A',.08,.55,5.5,.54),
        lag=finish('Insulation',s.PORCELAIN,.16,.43,3.9,.32),
        sign=finish('Sun struck panel','D8C6A9',.15,.55,2.7,.32),
        joints=finish('Drain','887A67',.26,.45,4.3,.50),
        brass=finish('Bronze','B48250',.66,.37,4.7,.37),
        ink=finish('Faded stencil','383631',.13,.574,4.9,.58),
        port=finish('Smoked glass','304249',.52,.143,2.6,.46),
        shade=finish('Hatch recess','222729',.21,.54,2.,.53))

def bez(points,n=12):
    a,b,c,d=map(V,points)
    return [a*(1-i/n)**3+b*(3*(1-i/n)**2*i/n)+c*(3*(i/n)**2*(1-i/n))+d*(i/n)**3 for i in range(n+1)]

def frame_axes(v):
    normal=V(v).normalized()
    u=normal.cross(Z if abs(normal.z)<.92 else Y).normalized()
    return u, normal.cross(u).normalized()

class Parts:
    """One mesh per subassembly. Round sweeps have independent flat end caps."""
    def __init__(self,axes=None):
        self.axes=axes
        self.v=[]; self.f=[]; self.slots={}; self.ids=[]; self.smooth=[]; self.rolled=[]
    def face(self,verts,mat,sm=False):
        self.f.append(tuple(verts))
        self.ids.append(self.slots.setdefault(mat,len(self.slots)))
        self.smooth.append(sm)
    def rings(self,rows,mat,sm=True,caps=True):
        n=len(rows[0]); k=len(self.v)
        for i,row in enumerate(rows):
            a=len(self.v)
            self.v.extend(row)
            if i:
                m=mat[i-1] if isinstance(mat,(tuple,list)) else mat
                for j in range(n):
                    p=a+j; q=a+(j+1)%n
                    self.face((p-n,q-n,q,p),m,sm)
        if caps:
            self.face(range(k+n-1,k-1,-1),mat[0] if isinstance(mat,(tuple,list)) else mat)
            self.face(range(a,a+n),m)
    def beam(self,a,c,width,mat,depth=None):
        a,c=V(a),V(c)
        u,v=frame_axes(c-a)
        u*=width*.5; v*=(depth or width)*.5
        if width>=.101 and (depth or width)>=.075 and (c-a).length>.18:
            self.rolled.extend(range(len(self.v),len(self.v)+8))
        self.rings([[p-u-v,p+u-v,p+u+v,p-u+v] for p in (a,c)],mat,False)
    def box(self,mid,size,mat):
        p=V(mid); dx,dy,dz=size
        self.beam(p-X*(dx/2),p+X*(dx/2),dy,mat,dz)
    def pipe(self,points,r,mat,n=8,caps=True):
        pts=list(map(V,points)); rows=[]
        axis=frame_axes(pts[1]-pts[0])[0]
        # Transport the crimp's radial axis across exposures. It must not
        # change facets as the hose crosses vertical in a moving shutter.
        if self.axes is not None:
            k=len(self.v)
            d=(pts[1]-pts[0]).normalized()
            if k in self.axes:
                old=self.axes[k]
                axis=(old-d*d.dot(old)).normalized()
            self.axes[k]=axis.copy()
        for i,p in enumerate(pts):
            d=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            v=d.cross(axis).normalized()
            axis=v.cross(d).normalized()
            rad=r if isinstance(r,(int,float)) else r[i]
            rows.append([p+rad*(axis*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n)])
        self.rings(rows,mat,n>6,caps)
    def rod(self,a,c,r,mat,n=8):
        self.pipe([a,c],r,mat,n)
    def band(self,p,d,r,w,mat,n=10):
        p=V(p); a=V(d).normalized()*(w*.5)
        self.rod(p-a,p+a,r,mat,n)
    def finish(self,name,parent,bevel=0.):
        name='ARMS_'+name
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.slots: mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.ids)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        o=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(o)
        o.parent=parent
        if bevel and self.rolled:
            edges=o.vertex_groups.new(name='ARMS_Folds')
            edges.add(self.rolled,1.,'REPLACE')
            mod=o.modifiers.new("ARMS_Fold radius","BEVEL")
            mod.width=bevel; mod.segments=1; mod.limit_method='VGROUP'
            mod.vertex_group=edges.name; mod.harden_normals=True
        return o

def shared_arm_mesh(i,kind):
    suffix='Arm %d.%s'%(i,kind)
    return next(o for o in b.arm(i).children if o.type=='MESH' and o.name.endswith(suffix))

def thru_deck(i):
    """Open the walkway and notch centre cross-ties for six quench sleeves.
    Only the deck islands of the truck move. The ducts to either side stay put.
    """
    ys=[p[1] for p in b.QUENCH_LOCAL[i]]
    h=b.ARM_DZ[i-1]-.83
    # Shared built-up members have disjoint rings, two caps then their sides.
    # Split the members that straddle a bore. Preserve the original datablocks.
    types=('Iron','Lead oxide','Mill primer','Galvanized')
    if i in (4,6,7,8): types+=('Crane paint',)
    for suffix in types:
        ob=shared_arm_mesh(i,suffix)
        me=ob.data; vs=[v.co.copy() for v in me.vertices]
        fs=[tuple(f.vertices) for f in me.polygons]
        part=Parts()
        m=me.materials[0]
        j=0
        while j<len(fs):
            n=len(fs[j]); k=min(fs[j]); block=vs[k:k+2*n]
            jend=j+n+2
            changed=False
            if n==4:
                lo,hi=V(map(min,zip(*block))),V(map(max,zip(*block)))
                cuts=sorted(y for y in ys if lo.y-.073<y<hi.y+.073)
                if lo.x<.074 and hi.x>-.074 and lo.z<h+.094 and hi.z>h-.476 and cuts:
                    changed=True
                    def strip(a,c,u,v):
                        if c-a>.0001 and v-u>.0001:
                            part.box(((a+c)/2,(u+v)/2,(hi.z+lo.z)/2),(c-a,v-u,hi.z-lo.z),m)
                    strip(lo.x,-.074,lo.y,hi.y); strip(.074,hi.x,lo.y,hi.y)
                    y0=lo.y
                    for y in cuts:
                        strip(max(lo.x,-.074),min(.074,hi.x),y0,y-.073)
                        y0=y+.073
                    strip(max(lo.x,-.074),min(.074,hi.x),y0,hi.y)
            if not changed:
                start=len(part.v)
                part.v.extend(block)
                part.f.extend(tuple(q-k+start for q in face) for face in fs[j:jend])
            j=jend
        me.clear_geometry()
        me.from_pydata(part.v,[],part.f)
        me.update()

def quench(i,m):
    thru_deck(i)
    p=Parts()
    xs=.653
    holes=b.QUENCH_LOCAL[i]
    z=holes[0][2]
    level=z+.238
    # Each drop has a brass seat, a steel backing ring, then a hollow sleeve.
    p.rod((xs,-.67,level),(xs,holes[-1][1]-.125,level),.073,m.graphite,10)
    for j,pt in enumerate(holes):
        a=V(pt); y=a.y
        p.band((xs,y,level),Y,.102,.226,m.tin)
        p.pipe([(xs,y,level),(.127,y,level),(.052,y,z+.206),(0,y,z+.144),(0,y,z+.015)],.052,m.tin)
        p.band((xs-.20,y,level),X,.074,.068,m.graphite,8)
        p.band((0,y,z+.10),Z,.086,.092,m.brass,6)
        p.band((0,y,z+.017),Z,.069,.034,m.graphite,10)
        p.rod((0,y,z+.003),(0,y,z+.001),.041,m.rubber)
        # Radially stepped opening, centre of the throat is the exact FX origin.
        # Keep winding continuous around the mouth and back up the bore.
        profile=((0.,.066),(.103,.066),(.178,.081),(.180,.057),(.176,.045),(.0,.041))
        rings=[[a-Z*d+r*(X*cos(tau*k/8)-Y*sin(tau*k/8)) for k in range(8)] for d,r in profile]
        p.rings(rings,[m.tin,m.steel,m.brass,m.graphite,m.graphite],True,False)
        p.box((xs,y+.155,z+.111),(.236,.065,.122),m.primer)
        p.band((xs,y+.155,level),Y,.091,.065,m.oxide,8)
    p.box((xs,-.67,level),(.234,.19,.268),m.oxide)
    p.finish('Deluge manifold %02d'%i,b.arm(i))

def oil_runs(p,m,h,i):
    """Cut the wet traces to the facets of the shaft and kingpin races.
    Oil pushed out at the seal then travels down the stationary surface.
    """
    rng=random.Random(419*i)
    # The inboard upper seal sheds a dirty skirt onto the painted barrel.
    # Fit to the 24 flats of the shared shaft. The bottom race has 16.
    fill={4:1.03,5:.851,6:1.34,7:1.105,8:.74,9:.913}[i]
    for z,rad,n,scale in ((.553,.405,24,fill),(-.631,.524,16,.432)):
        rows=[[],[],[],[],[]]
        for j in range(n):
            d=V((cos(tau*j/n),sin(tau*j/n),0))
            t=scale*rng.uniform(.074,.129)
            uphill=(j+5*i)%n
            load=t*(rng.uniform(1.05,1.7) if uphill not in (1,4,6,10,15) else rng.uniform(2.38,3.81))
            if n==16:load=min(.132,load)
            for row,r,dz in zip(rows,(rad-.01,rad+.004,rad+.005,rad+.013,rad-.006),
                               (-load-.025,-load,-t*.693,-.007,.016)):
                row.append(d*r+Z*(h+z+dz))
        p.rings(rows,[m.brown,m.brown,m.oil,m.graphite],True,False)
    # Grease cap and hex, staggered on the near face of the pin.
    a={4:1.572,5:-.492,6:.398,7:.936,8:1.516,9:2.846}[i]
    d=V((cos(a),sin(a),0))
    cap=Z*(h+(.154 if i%2 else -.217))+d*.425
    p.band(cap,d,.109,.109,m.oil,8)
    p.band(cap+d*.071,d,.071,.071,m.brass,6)
    p.band(cap+d*.122,d,.041,.064,m.tin,6)
    # At the filler a rubbed halo surrounds a black seal. The spill finds
    # a path down the centre of the old stain, ending at the lower lip.
    p.band(cap-d*.013,d,.149,.066,m.brown,12)
    p.band(cap+d*.03,d,.118,.035,m.graphite,10)
    if i in (4,5,6,7,8):
        foot=h-.495
        streak=[[],[],[],[],[],[]]
        sign=1 if i%2==0 else -1
        offset=0.
        for j in range(10):
            u=j/9
            z=(1.-u)*(cap.z-.056)+u*foot
            width=(.118-u*.066)*rng.uniform(.72,1.16)
            offset+=rng.uniform(-.014,.021)*sign
            for row,(x,r) in zip(streak,((-1.,.398),(-.82,.408),(-.21,.411),
                                       (.27,.411),(.82,.408),(1.,.398))):
                q=a+(x*width+offset)/.405
                row.append((r*cos(q),r*sin(q),z))
        # A surface strip with the two lips buried in the cylinder.
        start=len(p.v)
        for row in streak:p.v.extend(row)
        for j,mat in enumerate((m.brown,m.brown,m.oil,m.brown,m.brown)):
            for k in range(9):
                n=start+10*j+k
                p.face((n,n+1,n+11,n+10),mat,True)


def paint_and_bearings(i,m):
    # Dedicated slot for the already fitted plates. Preserve shared lettering.
    if i in BLEACHED:
        ob=shared_arm_mesh(i,'Lagging')
        ob.data.materials[0]=m.sign
    h=b.ARM_DZ[i-1]; end=b.ARM_LENGTH[i-1]-(3.27 if i==9 else 1.59)
    p=Parts()
    # Shadowed grease track under the moving race.
    for side in (-1,1):
        z=h+side*.736
        arc=[(.53*cos(t),.53*sin(t),z+.012*sin(2*t)) for t in (-2.7+j*.189 for j in range(18))]
        p.pipe(arc,.033,m.brown,6)
    if i in MOVING or i==9:
        oil_runs(p,m,h,i)
    if i in BUNDLES:
        rnd=random.Random(SEED+i)
        # Islands of newer paint follow repair welds along the rolled lip.
        repairs={4:(.274,.689),5:(.374,),6:(.442,.801),7:(.716,),8:(.468,)}
        for j,frac in enumerate(repairs.get(i,(.32+.037*(i%5),))):
            pos=-end*frac
            wide=rnd.uniform(.54,1.22)
            broken_patch(p,1.005,pos,h-1.014,wide+.113,.162,m.brown,rnd)
            broken_patch(p,1.008,pos+.023,h-.994,wide,.125,m.new_red if j or i%2 else m.chalk,rnd)
            for y in (pos-.29*wide,pos+.29*wide):
                p.band((1.017,y,h-1.018),X,.038,.029,m.tin,6)
    p.finish('Trunnion grease and repairs %02d'%i,b.arm(i))

def heads(i,m):
    p=Parts()
    # Only the 3rd head is a personnel platform. Its electrical disconnect
    # is on the underside, clear of the open platform.
    if i==3:
        p.box((.41,.39,-.562),(.52,.34,.19),m.primer)
        for j in range(3):
            p.band((.24+.16*j,.173,-.563),Y,.058,.12,m.steel)
        p.finish('Access disconnect 03',b.carrier(i))
        return
    for x in (-.31,0,.31):
        p.band((x,-.009,0),Y,.063,.012,m.rubber,12)
        p.band((x,-.016,0),Y,.030,.012,m.brass,8)
    for k in (-1,1):
        x=k*.622
        p.box((x,.326,-.035),(.152,.249,.559),m.oxide if i in (4,6,7) else m.primer)
        p.band((x,.167,.12),Y,.071,.118,m.steel)
        p.band((x,.10,.12),Y,.049,.023,m.rubber)
        if i in MOVING:
            # Released over-centre jaws and hinge pins at both ends of the shoe.
            a=V((x,.196,-.155))
            tip=a+V((k*.133,-.151,-.212))
            p.beam(a,tip,.108,m.oxide,.134)
            p.beam(tip,tip+V((-.074*k,-.094,-.024)),.116,m.graphite)
            p.band(a,X,.102,.247,m.tin)
            p.band(a+X*(k*.124),X,.063,.042,m.brass,6)
    p.finish('Open carrier %02d'%i,b.carrier(i),.006)

def personnel(i,m):
    """Offset guard returns leave the plugs open. See L12 and FMT 06–07."""
    if i not in (*MOVING,2): return
    p=Parts()
    e=b.ARM_LENGTH[i-1]-1.59; h=b.ARM_DZ[i-1]
    x=1.107; y=-e-.39
    high=h+({4:1.39,5:1.12,6:1.98,7:1.31,8:1.79}.get(i,1.08))
    low=h-.81
    tint=m.rail if i in GATES else m.oxide
    length={4:1.03,6:1.16,8:1.39}.get(i,.83)
    for j,dy in enumerate((0,length)):
        a=(x,y+dy,low)
        p.beam(a,(x,y+dy,high),.087,tint)
        p.beam((x,y+dy,low),(GATE_X,y+dy,low-.07),.132,m.oxide)
        p.box((x,y+dy,high-.24),(.109,.107,.173),m.ochre if i in GATES else m.primer)
    p.beam((x,y,high),(x,y+length,high),.096,tint)
    p.beam((x,y,high-.58),(x,y+length,high-.58),.065,tint)
    p.beam((x,y,low),(x,y+length,low),.099,tint)
    p.beam((x,y+length,low),(x,y,high-.58),.057,tint)
    if i in GATES:
        gate_scars(i,p,x,y,high,low,length,m)
    p.finish('Personnel returns %02d'%i,b.arm(i),.007)

def carrier_local(i,co):
    # By the first frame in C all eight shoes have reached their rear stops.
    a=b.arm(i)
    return V((a['withdrawX'],-a['length']+a['withdrawY'],0.))+Matrix.Rotation(-a['connected'],3,'Z')@V(co)

def bight_swing(i,j,ob,reach,sag):
    """Cable rotates about its two clips. Project arm acceleration onto the
    direction across the walk, then integrate the damped pendulum at 96 Hz.
    Elevation of the free bend changes with swing. The ends remain captive.
    """
    if i not in MOVING:return
    a=b.arm(i)
    dt=1./SOLVE_HZ
    length=.76*sag+.083
    angle=0.; speed=0.
    steps=math.ceil((b.time_at(b.N+2)-.46)/dt)
    samples=[]
    for k in range(steps+1):
        t=.46+dt*k
        heading=turn(a,t,i)
        dd=(turn(a,t+dt,i)+turn(a,t-dt,i)-2*heading)/(dt*dt)
        cross=dd*reach-.121*(cos(heading)*b.WIND[0]+sin(heading)*b.WIND[1])
        pulse=(t-TAILS[i][3])/.21
        if abs(pulse)<3:cross+=(-2.93+.54*j)*math.exp(-pulse*pulse)
        backwash=(t-TAILS[i][3]-.743-.042*j)/.228
        if abs(backwash)<3:cross+=(1.62+.22*j)*math.exp(-backwash*backwash)
        force=(cross*cos(angle)-9.81*sin(angle))/length
        speed+=dt*(force-(2.76+j*.263)*speed)
        angle+=dt*speed
        samples.append(angle)
    for f,t in b.samples(1):
        k=(t-.46)*SOLVE_HZ; a0=int(k)
        ob.rotation_euler.y=samples[a0]+(samples[a0+1]-samples[a0])*(k-a0)
        ob.keyframe_insert('rotation_euler',index=1,frame=f)


def cable_tray(i,m,p,e,h):
    """Under-truck service packs. Suspended bights at the final ties.
    Woven tape splits into narrower strips near the field splices.
    """
    bays=max(5,round(e/1.65))
    pitch=e/bays
    count,skip,width={1:(3,0,2),2:(2,1,2),4:(3,0,2),
                      5:(2,1,1),6:(3,0,1),7:(2,1,2),8:(3,0,2)}[i]
    rng=random.Random(SEED+i)
    start=-e+skip*pitch; stop=start+pitch*width
    z=h-1.244
    for y in (start,stop):
        p.box((.642,y,z-.028),(.662,.184,.153),m.primer)
        p.box((.617,y,z-.085),(.597,.169,.094),m.tin)
    # Unequal spans, some dressed back along the belly, one pinched at a tie.
    for j in range(count):
        x=.425+.17*j
        sag=FEEDS[i][3]*(1+.05*j)*rng.uniform(.67,1.12)
        if i in MOVING:
            # Some are tightly seized to the walk, others double back
            # below the ironwork. Preserve unequal loaded lengths.
            sag={4:(.865,.304,.549),5:(.294,.517),6:(.994,.627,.729),
                 7:(.774,.326),8:(.507,.947,.287)}[i][j]
        frac=rng.uniform(.336,.621)
        a=V((x,start,z-.075)); c=V((x,stop,z-.075))
        lowest=V((x+rng.uniform(.055,.171),start+(stop-start)*frac,a.z-sag))
        u=V((0,.31*(stop-start),0))
        pts=bez([a,a+V((.011,.064,-sag*.78)),lowest-u,lowest],8)
        pts+=bez([lowest,lowest+u,c-V((.027,.126,sag*.93)),c],8)[1:]
        thick=(.069,.048,.029)[j] if i in MOVING else (.054,.034,.022)[j]
        wire=Parts()
        wire.pipe(pts,thick,(m.rubber,m.hose,m.tin)[j],8)
        for v in (a,c):
            p.band(v,Z,thick+.026,.213,m.graphite)
            p.band(v-Z*.086,Z,thick+.033,.055,m.tin)
        if i in TAPE and j==0:
            k={4:6,5:10,6:9,7:5}[i]
            ax=(pts[k+1]-pts[k-1]).normalized()
            length=(.347 if width>1 else .254)
            # Ragged gap in two turns of old tape, dark splice showing.
            wire.band(pts[k],ax,thick+.014,length,m.joints)
            wire.band(pts[k]-ax*length*.274,ax+Z*.081,thick+.023,length*.502,m.linen)
            wire.band(pts[k]+ax*length*.301,ax-Z*.128,thick+.021,length*.376,m.wrap)
            wire.band(pts[k]+ax*.014,ax-Z*.172,thick+.017,.046,m.rubber)
        if j==1 and i%2:
            wire.band(pts[11],pts[12]-pts[10],thick+.017,.089,m.brass)

        centre=V((a.x,0,a.z))
        wire.v=[v-centre for v in wire.v]
        loop=wire.finish('Cable %d belly loop %02d'%(j+1,i),b.arm(i))
        loop.location=centre
        bight_swing(i,j,loop,-(start+stop)*.5,sag)

def return_loom(i,m,p,e,h):
    """A service loop from two clips on the end platform. The sleeve swings
    about the true axis through both clips. Unequal spans fit the gate above
    and stay outside the deluge outlets. Short enough to miss the next arm.
    """
    front,back,sag,x={4:(-.321,1.705,1.058,1.241),6:(-.315,.874,1.334,1.244),
                      7:(.054,1.643,1.234,1.294),8:(1.145,2.94,.825,1.227)}[i]
    for j in range(2 if i in (6,7) else 1):
        length=back-front-j*.114
        drop=sag*(1.-.284*j)
        thick=.053 if not j else .031
        anchor=V((x+.11*j,-e+front+.057*j,h-.932))
        for pt in (anchor,anchor+Y*length):
            p.box(pt-X*(pt.x-.917)*.5,(pt.x-.906,.105,.121),m.primer)
            p.band(pt,Z,thick+.036,.191,m.tin if j else m.graphite,8)
            p.band(pt-Z*.094,Z,thick+.027,.064,m.brass if i==7 else m.tin,8)
        mid=V((.097,length*(.38+.071*(i%4)),-drop))
        # Bezier bends connect the tangents at the lower loop. The load
        # is biased to the splice on the aft leg.
        span=Y*length
        low=Y*(.283*length)
        pts=bez([V(),V((0,.013,-drop*.813)),mid-low,mid],9)
        pts+=bez([mid,mid+low,span+V((.018,0,-drop*.557)),span],9)[1:]
        pack=Parts()
        pack.pipe(pts,thick,m.hose if i in (4,8) or j else m.rubber,8)
        k=12 if not j else 4
        pack.band(pts[k],pts[k+1]-pts[k-1],thick+.017,.17,m.alum if j else m.linen,8)
        ob=pack.finish('Captive jumper %02d.%d'%(i,j+1),b.arm(i))
        ob.location=anchor
        bight_swing(i,j+1,ob,e-.5*(front+back),drop)


def services(i,m):
    if i not in BUNDLES:return
    p=Parts()
    e=b.ARM_LENGTH[i-1]-1.59; h=b.ARM_DZ[i-1]
    crown,spread,r,_=FEEDS[i]
    # The dark hose is above the control lines, which have the tighter bend.
    # Both finish at a swaged elbow on the travelling shoe.
    junc=3.12+.327*(i%3)
    start_z=h+1.056
    p.box((.765,-e+junc+.086,start_z),(.565,.377,.372),m.primer)
    p.box((.763,-e+junc+.086,start_z+.188),(.601,.412,.046),m.oxide)
    p.box((.77,-e+junc+.304,start_z),(.482,.128,.276),m.graphite)
    for j in range(2):
        x=.643+j*.23
        start=V((x,-e+junc-.107,start_z))
        peak=V((.592+j*.279,-e+.71+.28*j+.176*(i%2),h+crown-spread*j))
        end=carrier_local(i,((.364,.583)[j],.381,.327-j*.058))
        # Offset changes are gentle on the armoured supply line.
        pts=bez([start,start-Y*(1.247+.232*j),peak+Y*(.697+.23*j),peak],12)
        pts+=bez([peak,peak-Y*(.897+.052*j),end+Z*(.666+.23*j),end],11)[1:]
        rad=r if j==0 else (.091 if i in (1,4,6,8) else .056)
        sheath=m.rubber if j==0 else m.hose
        if i==5 and j==0: sheath=m.tin
        if i==7 and j==1: sheath=m.alum
        p.pipe(pts,rad,sheath,10)
        for k in (2,10,20):
            p.band(pts[k],pts[k+1]-pts[k-1],rad+.019,.078,m.tin if k!=10 else m.graphite)
        p.band(start,Y,rad+.029,.182,m.oxide)
        p.band(end,Z,rad+.022,.199,m.steel)
        p.rod((x,-e+junc+.231,start_z),(x,-e+junc+.63,start_z),rad*.81,m.hose)
        p.beam((x,-e+junc+.63,start_z),(x,-e+junc+.87,h+.881),rad*1.5,m.tin)
        if i in (6,8) and j==0:
            for k in (13,14,15,16,17):
                p.band(pts[k],pts[k+1]-pts[k-1],rad+.009,.063,m.joints if k==14 else m.linen)
    cable_tray(i,m,p,e,h)
    if i in (4,6,7,8):
        return_loom(i,m,p,e,h)
    if i in TRANSFER:
        xx=-1.128
        a=V((xx,-e+3.48,h+.37)); t=V((xx,-e+1.57,h+(2.43 if i==6 else 1.48)))
        c=carrier_local(i,(-.455,.561,.33))
        pts=bez([a,a-Y*1.38,t+Y*.89,t],12)+bez([t,t-Y*1.45,c+Z*.96,c],12)[1:]
        p.pipe(pts,.153,m.lag,12)
        if i in (4,5,6): jacket_frost(p,m,pts[11:22],.155,i*547)
        for k in (3,12,20):
            p.band(pts[k],pts[k+1]-pts[k-1],.173,.129,m.lag)
        p.band(pts[5],pts[6]-pts[4],.161,.111,m.joints)
        p.band(a,Y,.193,.209,m.tin); p.band(c,Z,.20,.19,m.graphite)
        p.box((-.996,a.y+.076,h+.365),(.318,.202,.414),m.oxide)
        p.beam((-.954,a.y+.07,h+.321),(-.938,a.y+.48,h+.759),.091,m.primer)
    p.finish('Looped supply %02d'%i,b.arm(i))

def disconnect_boom(i,m):
    """The actuating yokes are cocked back on the trucks (L12, FMT 6,7).
    The taller service-module yoke retains its red safety boot. None reaches
    across the air gap. Short leads return to the back of each plug.
    """
    p=Parts()
    e=b.ARM_LENGTH[i-1]-1.59
    h=b.ARM_DZ[i-1]
    x,y,height,stroke={4:(-.56,-.213,1.77,.126),5:(-.51,-.165,1.61,.094),
                        6:(-.87,-.503,3.215,.134),7:(-.65,-.401,2.22,.111),
                        8:(-.62,-.986,2.987,.127)}[i]
    upper=V((x,-e+y,h+height))
    lower=V((x,-e+1.184,h+.779))
    pin=V((x,-e-.205,h+.76))
    # The two high arms have a paired clevis and a forked link.
    second=(i in (6,8))
    p.box(((x-.88)*.5,lower.y,h+.722),(1.09-x*.03,.365,.264),m.oxide)
    p.band(lower,X,.20,.553,m.primer,12)
    p.band(lower+X*.284,X,.11,.093,m.steel,6)
    p.beam(lower,upper,.182,m.oxide,.174 if second else .131)
    if second:
        p.beam(lower-X*.289,upper-X*.289,.116,m.primer,.107)
        for u in (.27,.77):
            p.beam(lower.lerp(upper,u)-X*.328,lower.lerp(upper,u),.109,m.oxide)
    axis=(upper-pin).normalized()
    p.rod(pin,pin.lerp(upper,.52),stroke,m.primer,10)
    p.rod(pin.lerp(upper,.5),upper,stroke*.57,m.steel,10)
    p.band(pin.lerp(upper,.51),axis,stroke+.023,.135,m.graphite)
    p.band(pin,X,.153,.354,m.oxide)
    p.beam(pin,(-GATE_X,-e,h+.812),.134,m.oxide)
    p.band(upper,X,.198 if second else .144,.504,m.oxide)
    p.band(upper+X*.254,X,.122,.085,m.graphite,6)
    p.band(upper+X*.302,X,.072,.035,m.tin,6)
    tip=upper+V((0,-.236,.086))
    p.beam(upper,tip,.274,m.repair,.189)
    p.band(tip,Y,.141,.107,m.hose if i!=6 else m.lag)
    # Two dropping control leads, vertically separated fasteners, swaged joints.
    for j in range(2 if second else 1):
        a=upper+V((.116-.181*j,-.05,-.09))
        c=carrier_local(i,(-.62+.178*j,.318,.163))
        q=bez([a,a+V((0,-.17-j*.26,-.78)),c+V((-.461,-.18,.416)),c],15)
        p.pipe(q,.034 if j==0 else .024,m.hose if j==0 else m.graphite)
        p.band(q[12],q[13]-q[11],.046,.112,m.tin)
    p.finish('Cocked disconnect %02d'%i,b.arm(i),.007)

def shoulder(i,m):
    """Short hanging cradle of the working platform, shaped to its load."""
    if i not in MOVING:return
    p=Parts()
    h=b.ARM_DZ[i-1]
    L=b.ARM_LENGTH[i-1]; e=L-1.59
    z=h-1.116; x=1.047
    # Offset box-iron end cheeks. The IU service head sits on a cranked tray.
    heavy=i in (4,6)
    yp=-e+(.062 if heavy else .225)
    reach={4:1.93,5:.631,6:1.681,7:2.415,8:1.173}[i]
    knee=V((x,yp+.241,z-(.514 if i in (6,7) else .229)))
    a=V((x,yp,z+.167)); back=V((x,yp+reach,z+.021))
    p.beam(a,knee,.135,m.oxide,.119)
    p.beam(knee,back,.083,m.oxide,.093)
    p.beam(knee,knee-X*.44,.114,m.primer)
    p.beam(back-X*.23,back,.127,m.primer)
    p.band(knee,X,.102,.167,m.primer)
    p.band(knee+X*.087,X,.054,.037,m.steel,6)
    if heavy or i==8:
        # Low sliding toe plate and the short return of a ladder.
        p.box((x+.102,yp+.248,z+.153),(.093,.952,.192),m.oxide)
        for j in (0,1):
            p.box((x+.122,yp+.434*j,z+.288),(.101,.089,.437),m.primer)
            p.band((x+.175,yp+.434*j,z+.319),X,.041,.074,m.tin,6)
        for j in (0,1):
            p.rod((x+.134,yp,z+.476-.246*j),(x+.134,yp+.45,z+.476-.246*j),.027,m.tin)
    if i in (5,7):
        # Wide plug carrier visible in the gap over the top lip.
        p.box((-.79,-e+.378,h+1.073),(.626,1.139,.449),m.oxide)
        p.box((-.79,-e+.378,h+1.311),(.677,1.189,.062),m.tin)
        p.box((-.79,-e-.167,h+1.056),(.53,.084,.282),m.graphite)
        for j in range(3):
            p.band((-.979+j*.176,-e-.222,h+1.084),Y,.06,.092,m.steel)
    if i==6:
        # Wrapped pneumatic run alongside the tall yellow guard.
        q=V((1.158,-e+1.48,h+.392))
        w=V((1.158,-e+.08,h+.392))
        p.rod(q,w,.115,m.lag,10)
        for j in range(8):
            p.band(q-Y*(.083+.171*j),Y,.125,.069,m.hose if j%3 else m.joints)
        p.rod(q-X*.217,q,.128,m.tin)
        p.band(w,Y,.164,.183,m.tin)
        p.pipe(bez([w,w-Y*.533,(.769,-e-.633,h+.348),carrier_local(i,(.524,.324,-.133))]),.098,m.rubber)
    if i==8:
        # FMT 07 twin small landing bars high on the module arm.
        xa=.839; za=h+1.361
        p.box((xa,-e+.34,za),(.398,1.296,.087),m.oxide)
        for j in range(2):
            y=-e-.245+j*1.165
            p.beam((xa,y,za),(xa-.26,y,h+.809),.074,m.primer)
            p.beam((xa+.084,y,za),(xa+.084,y,za+.605),.061,m.rail)
        p.beam((xa+.084,-e-.245,za+.605),(xa+.084,-e+.92,za+.605),.061,m.rail)
    p.finish('Head support %02d'%i,b.arm(i),.006)
    terminal_gear(i,m,e,h)

def instrument_returns(p,m,e,h):
    """The instrument-unit relay box is fed from the inner junction.
    Main loom on saddles outside the knee mesh, two separate braided
    leads disappearing into the back of the cap. FMT 53, L12.
    """
    supports=(-2.097,-3.279,-4.94,-6.56,-8.198)
    rnd=random.Random(SEED+217)
    for j in range(3):
        z=h-.314+j*.114
        x=1.111+j*.037
        a=V((1.153,-1.424,z))
        b=V((x,supports[0],z))
        line=bez([a,a-Y*.257-X*.023,b+Y*.329-Z*(.192-.051*j),b],6)
        for k,(u,v) in enumerate(zip(supports,supports[1:])):
            sag=rnd.uniform(.038,.114) if j else .027
            for n in range(1,6):
                f=n/5.
                line.append(V((x+.074*f*(1.-f),u+f*(v-u),z-4.*sag*f*(1.-f))))
            if k==2:
                p.band(line[-3],line[-2]-line[-4],.058,.146-j*.022,m.linen if j else m.graphite,6)
        c=V((1.337+j*.107,-e+2.698-.144*j,h+.485))
        term=V((1.209,-e+2.708-.148*j,h+1.30))
        line+=bez([line[-1],line[-1]-Y*.689,c-Z*.601,c],6)[1:]
        line+=bez([c,c+Z*.566,term+X*.398,term],7)[1:]
        p.pipe(line,(.043,.041,.046)[j],(m.tin,m.rubber,m.hose)[j],8)
        p.band(a,Y,.062,.166,m.tin,8)
        p.band(term,X,.072,.153,m.joints if j else m.brass,8)
    for k,y in enumerate(supports):
        p.box((1.014,y,h-.223),(.326,.093,.084),m.primer)
        p.box((1.241,y,h-.193),(.048,.084,.451),m.tin if k==3 else m.dark_oxide)
        for t in (.011,-.405):
            p.box((1.113,y,h+t),(.264,.094,.039),m.oxide)
    p.box((1.312,-e+2.59,h+.404),(.478,.497,.087),m.dark_oxide)
    p.box((1.089,-e+2.59,h+.388),(.243,.247,.161),m.primer)

def terminal_gear(i,m,e,h):
    # Each head had a quite different complement of services (LAUNCH §1.4).
    # Keep the broken hose and travel of its shoe clear, and the original
    # plate in view on the sunward face. All positions relative to last bay.
    p=Parts()
    j=V((0,-e,h))
    if i==4:
        # S-II fill and drain. Pair of hefty shut-offs and a clipped bypass.
        for k,dy in enumerate((1.592,2.277)):
            a=j+V((1.213,dy,.39 if not k else .724))
            p.band(a,Z,.233,.504,m.primer,10)
            p.band(a-Z*.231,Z,.236,.091,m.tin,10)
            p.band(a+Z*.209,Z,.251,.097,m.dark_oxide,10)
            p.band(a+X*.208,X,.185,.168,m.oxide,10)
            p.band(a+X*.293,X,.104,.101,m.joints,6)
            p.beam(a-X*.137,a+V((-.296,.237,-.48)),.119,m.primer)
        tube=fillet([j+V(q) for q in ((1.307,2.28,.51),(1.416,2.28,-.316),
                       (1.416,1.592,-.316),(1.251,1.592,.307))],.193)
        p.pipe(tube,.066,m.tin,8)
        p.band(tube[6],Y,.093,.137,m.brass)
    if i==5:
        # Low hydrogen vent return, armoured in galvanised sheet.
        q=j+V((1.207,2.16,.316))
        p.box(q,(.413,.592,.547),m.graphite)
        p.box(q+Z*.248,(.508,.691,.081),m.alum)
        p.band(q+X*.223,X,.185,.115,m.primer)
        p.band(q+X*.303,X,.138,.067,m.tin,6)
        p.beam(q-Z*.217,j+V((.935,2.251,-.741)),.087,m.primer)
        p.pipe(fillet([q,q-Y*.433,q-Y*.574+Z*.376,q-Y*.574+Z*.626],.138),
               .087,m.hose)
        # Vertical saddle into the pipe rack.
        p.beam(q+Y*.12,j+V((.92,2.232,.836)),.136,m.oxide)
    if i==6:
        # A loose, pale cluster of pressure lines running over the high loop
        # and the striped lagging in FMT 49 s. Separate bends and dirty ties.
        for k in range(3):
            a=j+V((1.12+.011*k,1.42+.124*k,.416))
            top=j+V((1.112-.122*k,.824+.154*k,2.446+.199*k))
            c=carrier_local(i,(.406-.096*k,.282,.247))
            tube=bez([a,a+V((.441,.274,1.521)),top+Y*.812,top],9)
            tube+=bez([top,top-Y*.961,c+V((-.13,.034,.711)),c],9)[1:]
            p.pipe(tube,.048-.004*k,(m.alum,m.lag,m.hose)[k],8)
            p.band(tube[7],tube[8]-tube[6],.066,.13,m.graphite,8)
            p.band(tube[12],tube[13]-tube[11],.06,.068,m.brass,8)
            p.band(a,Z,.075,.184,m.steel,6)
        p.box(j+V((1.136,1.553,.402)),(.261,.454,.213),m.primer)
    if i==7:
        # IU instrument terminal. Raised weather lid over the relay bank,
        # with a slotted panel and the fan of cable entering from below.
        instrument_returns(p,m,e,h)
        a=j+V((.946,2.409,1.384))
        p.box(a,(.798,.864,.579),m.graphite)
        p.box(a+X*.399,(.048,.706,.432),m.tin)
        p.box(a+Z*.315,(.887,1.03,.116),m.wrap)
        for side in (-1,1):
            w=a+V((.093,side*.301,-.247))
            p.beam(w,w+V((-.107,0,-.369)),.086,m.oxide)
            p.band(w+X*.307,X,.062,.092,m.graphite,6)
        for dz in (-.069,.013,.095):
            p.box(a+V((.429,.071,dz)),(.042,.42,.043),m.graphite)
        for n in range(3):
            u=a+V((.222-.125*n,-.374,-.032))
            c=carrier_local(i,(.482-.103*n,.49,.24))
            tube=bez([u,u+V((.146,-.935,.291+n*.235)),c+V((.268,.494,1.631)),c],15)
            p.pipe(tube,.059 if n==0 else .046,(m.rubber,m.linen,m.tin)[n])
            p.band(tube[2],tube[3]-tube[1],.069,.113,m.joints,8)
    if i==8:
        # The bent red hood and two pale duct mouths flanking the service
        # bundle behind the gate in look_04. L12 has short access steps.
        a=j+V((-.574,1.39,1.434))
        p.box(a,(.776,.61,.764),m.primer)
        p.box(a+Z*.401,(.924,.811,.104),m.new_red)
        p.box(a+X*.374,(.09,.685,.747),m.oxide)
        p.box(a-Y*.306,(.708,.092,.64),m.graphite)
        p.box(a-Z*.52,(.707,.496,.33),m.oxide)
        for k in range(2):
            v=a+V((.154-.318*k,-.306,.036))
            v2=carrier_local(i,(-.195-.244*k,.373,.197))
            curve=bez([v,v-Y*(1.311+.193*k),v2+V((.022,-.052,1.064)),v2],13)
            p.pipe(curve,.117,m.lag if not k else m.alum,10)
            p.band(v-Y*.064,Y,.146,.113,m.steel)
            p.band(curve[7],curve[8]-curve[6],.134,.109,m.hose)
        for y in (0.,.437):
            v=j+V((1.187,y+.218,-.816))
            p.rod(v,v-Z*1.087,.044,m.ochre)
            p.beam(v-X*.238,v,.079,m.primer)
        for z in (-1.131,-1.384,-1.661,-1.874):
            v=j+V((1.188,.218,z))
            p.rod(v,v+Y*.437,.036,m.tin)
    p.finish('Terminal gear %02d'%i,b.arm(i),.009)

def crew_opening(m):
    """Threshold to the room. Cut back the last slats for the descending treads."""
    yc=-b.ARM_LENGTH[8]+1.66
    arm=b.arm(9)
    shell=next(o for o in arm.children if '.Skins' in o.name and o.location.y>yc)
    p=Parts()
    for a,c in ((-1.66,-.372),(.938,1.66)):
        p.box(((a+c)*.5,0,0),(c-a,.107,2.462),m.lag)
    p.box((.283,0,1.102),(1.31,.107,.258),m.lag)
    shell.data.clear_geometry()
    shell.data.from_pydata(p.v,[],p.f)
    shell.data.update()
    for name in ('Galvanized','Lead oxide','Iron','Stainless'):
        me=shared_arm_mesh(9,name).data
        p=Parts()
        j=0
        while j<len(me.polygons):
            face=me.polygons[j]; k=min(face.vertices)
            n=len(face.vertices)
            rows=[v.co.copy() for v in me.vertices[k:k+2*n]]
            lo,hi=V(map(min,zip(*rows))),V(map(max,zip(*rows)))
            mid=(lo+hi)*.5
            j2=j+n+2
            if hi.z<-.70 and hi.x>.0 and lo.x<0.09 and lo.y<-12.63 and hi.y>-14.04:
                # Deck, toe ties and gratings. Stringers at +/-1.088 remain.
                def slab(xa,xb,ya,yb):
                    if xb-xa>.001 and yb-ya>.001:
                        p.box(((xa+xb)/2,(ya+yb)/2,mid.z),(xb-xa,yb-ya,hi.z-lo.z),m.tin)
                slab(lo.x,-.372,lo.y,min(hi.y,-12.63))
                slab(.938,hi.x,lo.y,min(hi.y,-12.63))
                slab(lo.x,hi.x,-12.63,hi.y)
            elif -13.58<mid.y<-13.461 and -.37<mid.x<.937 and hi.y-lo.y<.15 and hi.x-lo.x<.11:
                if hi.z>1.04:
                    p.box((mid.x,mid.y,1.158),(.039,.069,.249),m.tin)
            else:
                start=len(p.v)
                p.v.extend(rows)
                p.f.extend(tuple(q-k+start for q in f.vertices) for f in me.polygons[j:j2])
            j=j2
        me.clear_geometry()
        me.from_pydata(p.v,[],p.f); me.update()
    p=Parts()
    v=-12.63
    for j in range(3):
        pt=V((.283,v-.149-j*.295,-.943-.138*j))
        p.box(pt,(1.288,.287,.068),m.tin)
        p.box(pt+V((0,.104,.038)),(1.226,.069,.018),m.ochre)
        for k in range(3):
            p.box(pt+V((0,.026-k*.063,.033)),(1.183,.028,.01),m.graphite)
    for x in (-.34,.906):
        p.beam((x,v+.13,-.878),(x,v-.889,-1.304),.071,m.oxide,.12)
        p.box((x,yc+2.018,-.041),(.067,.121,2.262),m.graphite)
        p.rod((x,v,-.88),(x,v,.127),.039,m.ochre)
        p.rod((x,v,.127),(x,yc+2.,-.21),.039,m.rail)
    p.finish('Access steps',arm,.006)

def duct_lid(m,yc):
    """Cooling trunks feed a pressed plenum, service loops on stand-offs."""
    p=Parts()
    # Fascia, spill lip and catches
    p.box((-.628,yc+.215,1.655),(1.26,1.69,.352),m.lag)
    p.box((-.628,yc+.215,1.842),(1.34,1.74,.059),m.tin)
    p.box((-.628,yc+.215,1.892),(1.39,1.81,.068),m.lag)
    for side in (-1,1):
        y=yc+.215+side*.712
        p.box((-.819,y,1.673),(1.035,.114,.394),m.tin)
        p.box((-1.35,y,1.648),(.058,.177,.167),m.graphite)
        p.box((-1.375,y,1.729),(.048,.085,.195),m.steel)
        p.box((-.458,yc+side*1.21,1.532),(1.62,.168,.112),m.tin)
    p.box((-1.285,yc+.217,1.68),(.059,.88,.257),m.graphite)
    for j in range(3):
        p.box((-1.327,yc+.217,1.59+j*.081),(.073,.904,.039),m.tin)
    # Duct to the aft corner and braided bonding jumpers.
    p.pipe([(-.68,yc-.56,1.671),(-.68,yc-1.08,1.671),(-.71,yc-1.323,1.725),
            (-.903,yc-1.479,1.77),(-1.16,yc-1.492,1.77),(-1.287,yc-1.492,1.671),
            (-1.339,yc-1.492,1.537),(-1.339,yc-1.492,1.437)],.107,m.lag,10)
    p.band((-.68,yc-.846,1.671),Y,.139,.09,m.joints)
    p.band((-1.339,yc-1.492,1.5),Z,.151,.079,m.steel)
    for j in range(3):
        q=V((j*.109,0,0))
        a=V((-.38,yc+.998,1.671))+q
        e=V((-.712,yc+2.449,1.01))+q*.69
        p.pipe(bez([a,a+V((0,.592,.36-j*.088)),e+V((0,-.677,.44)),e]),.035,m.rubber if j<2 else m.tin)
        p.band(e,Z,.055,.114,m.graphite)
    p.finish('Return air box and jumpers',b.arm(9),.008)

def rim_loop(cx,cy,cz,w,h,r,n=5):
    pts=[]
    for j,(dy,dz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for k in range(n+1):
            t=pi/2*(j+k/n)
            pts.append(V((cx,cy+dy*(w-r)+r*cos(t),cz+dz*(h-r)+r*sin(t))))
    return pts+[pts[0].copy()]

def hatch_recess(m,yy):
    p=Parts()
    # A handle and the shaded metal of the inboard pressure panel.
    p.box((.221,yy,.048),(.049,1.435,1.574),m.tin)
    p.box((.192,yy,.041),(.052,1.339,1.433),m.lag)
    p.pipe(rim_loop(.15,yy,.041,.65,.706,.178),.041,m.linen)
    p.box((.135,yy+.22,.30),(.069,.53,.42),m.shade)
    p.box((.095,yy+.22,.30),(.014,.439,.329),m.port)
    p.rod((.066,yy-.392,-.042),(.066,yy+.169,-.042),.044,m.steel)
    for side in (-1,1):
        p.box((.089,yy-.49*side,-.043),(.143,.13,.18),m.tin)
    # Accordion lip. Hand-set corner radii and a little vertical droop between
    # the two upper catches break the outline of the compressed rubber.
    flap=[]
    for i,(x,w,h,r) in enumerate(((-2.132,.872,.88,.10),(-2.242,.846,.808,.133),
                  (-2.273,.800,.756,.14),(-2.223,.777,.729,.158),(-2.079,.75,.69,.201),
                  (-1.921,.775,.767,.15),(-1.566,.771,.736,.155))):
        row=rim_loop(x,yy,.035,w,h,r,9)[:-1]
        curved=[]
        for j,a in enumerate(row):
            c=row[(j+1)%len(row)]
            for k in range(10 if j%10==9 else 1):
                q=a.lerp(c,k/10)
                low=q.z
                if q.z>.48:
                    q.z-=(1-((q.y-yy)/w)**2)*(.025+.011*i)
                if abs(q.y-yy)>.41:
                    q.y+=.012*sin(low*17+.6*i)
                q.x+=.009*cos(q.z*29+(q.y-yy)*19)
                curved.append(q)
        flap.append(curved)
    p.rings(flap,[m.linen,m.joints,m.rubber,m.rubber,m.hose,m.graphite],True,False)
    p.pipe(rim_loop(-2.225,yy,.034,.951,.963,.094),.04,m.joints)
    p.pipe(rim_loop(-2.239,yy,.034,.855,.859,.102),.053,m.sign)
    # Compressed pale anti-chafe quilt on the visible inside, with scuff seams.
    for side in (-1,1):
        for j in range(6):
            v=-1.41+.244*j
            p.box((v,yy+side*.778,.048),(.222,.116,1.69),m.linen if j!=1 else m.joints)
        p.box((-.812,yy+side*.738,.41),(1.478,.062,.081),m.graphite)
        p.box((-.812,yy+side*.733,.27),(1.488,.089,.082),m.sign)
        p.box((-.812,yy+side*.758,-.46),(1.478,.103,.067),m.tin)
    p.box((-1.327,yy,.87),(1.14,1.51,.056),m.linen)
    p.finish('Pressure door and padded flange',b.arm(9))

def crew_collar(m,yc,yy):
    p=Parts()
    # Lower sill, drip cap, latch ears, hinge ferrules.
    p.box((-2.057,yy,-.997),(.726,2.25,.101),m.joints)
    p.box((-2.113,yy,-1.073),(.471,2.14,.071),m.lag)
    p.box((-2.374,yy,-.947),(.092,1.84,.072),m.steel)
    p.box((-2.009,yy,1.114),(.711,2.281,.086),m.lag)
    p.box((-2.373,yy,1.098),(.061,2.342,.065),m.tin)
    for j in (-1,1):
        y=yy+j*.969
        p.box((-1.882,y,-1.126),(.412,.086,.29),m.oxide)
        p.beam((-1.651,y,-1.282),(-2.21,y,-1.043),.134,m.tin,.105)
        p.beam((-1.721,y,1.375),(-2.327,y,1.121),.111,m.tin,.088)
        p.box((-2.293,y,.124),(.081,.136,1.63),m.lag)
        for h in (-.735,.157,.728):
            p.box((-2.269,y,h),(.145,.213,.136),m.tin)
            p.band((-2.343,y,h),X,.048,.063,m.graphite,6)
            p.band((-2.377,y,h),X,.029,.037,m.steel,6)
        p.rod((-2.208,y+j*.152,-.29),(-2.208,y+j*.152,.57),.038,m.joints)
        p.band((-2.208,y+j*.152,.57),Y,.059,.226,m.steel)
        p.band((-2.208,y+j*.152,-.29),Y,.059,.226,m.steel)
    # The white end hangs from the truck, supported under the elbows.
    for k in (-1,1):
        y=yc+k*1.509
        p.box((0,y,-1.426),(3.311,.205,.159),m.primer)
        p.box((0,y,-1.517),(3.371,.26,.046),m.oxide)
    p.box((-1.549,yc,-1.449),(.116,3.65,.16),m.oxide)
    p.box((-1.667,yc,-1.451),(.056,3.65,.124),m.primer)
    p.box((-1.694,yc,-1.334),(.111,3.891,.082),m.lag)
    for j in range(5):
        y=yc-1.51+j*.754
        p.box((-1.702,y,-1.443),(.071,.079,.201),m.oxide)
    p.finish('Apron and bellows dogs',b.arm(9),.008)

def side_hatches(m,yc,yy):
    p=Parts()
    # A view port in the narrow cheek. Small service hatch at the outer end.
    y=yy+1.476
    p.pipe(rim_loop(-1.687,y,.011,.305,.961,.145),.035,m.joints)
    p.pipe(rim_loop(-1.723,y,.011,.264,.91,.131),.046,m.lag)
    p.box((-1.708,y,.523),(.072,.309,.328),m.graphite)
    p.box((-1.751,y,.523),(.027,.233,.272),m.port)
    p.box((-1.797,y,.756),(.195,.409,.055),m.lag)
    p.box((-1.75,y+.128,-.248),(.075,.092,.397),m.tin)
    p.box((-1.792,y+.129,-.252),(.073,.052,.219),m.graphite)
    y=yy-1.322
    p.box((-1.713,y,-.093),(.109,.41,1.389),m.tin)
    p.box((-1.781,y,-.096),(.082,.367,1.31),m.lag)
    p.box((-1.828,y,-.361),(.021,.279,.571),m.joints)
    for j in range(6):
        p.box((-1.864,y,-.594+j*.091),(.065,.31,.049),m.lag)
    p.pipe([(-1.797,y,.551),(-1.797,y,.796),(-1.797,y+.052,.901),
            (-1.797,y+.112,.921),(-1.642,y+.112,.921)],.045,m.tin)
    # Folded aluminium corner caps. Old vertical caulk meets a fresh drip edge.
    for side in (-1,1):
        y=yc+side*1.843
        p.box((-1.693,y,-.054),(.118,.092,2.487),m.joints)
        p.box((-1.768,y,.282),(.036,.115,1.884),m.lag)
        p.box((-1.718,y,.989),(.118,.231,.115),m.steel)
        p.box((-1.723,y,-1.031),(.129,.187,.092),m.tin)
        p.box((-1.699,yy,.037+side*1.198),(.046,3.607,.059),m.joints)
        p.box((-1.738,yy,.041+side*1.232),(.092,3.629,.065),m.lag)
    p.finish('Hatch surrounds and service louvres',b.arm(9),.009)

def air_isolator(m):
    """Cut-off and diverter over the approach to the white room (L12).
    Short bypass and red return climb to a mechanical gland on the roof.
    No part of this service train projects into the crew's passage.
    """
    p=Parts()
    a=b.arm(9)
    y=-b.ARM_LENGTH[8]+4.839
    x=-1.293
    # Cover straddles the upturned elbow. Split halves and a bent dust skirt.
    c=V((x,y,.852))
    p.box(c,(.434,.392,.62),m.primer)
    p.box(c-X*.224,(.063,.433,.674),m.oxide)
    p.box(c+Z*.333,(.491,.478,.065),m.dark_oxide)
    for j in (-1,1):
        y1=y+.171*j
        p.box((-1.307,y1,.413),(.095,.086,.313),m.primer)
        p.beam((-1.305,y1,.28),(-1.073,y1,.076),.065,m.oxide)
        for dz in (-.235,.215):
            p.band((-1.54,y1,.867+dz),X,.032,.055,m.tin,6)
    p.band((x,y+.257,.732),Y,.159,.103,m.joints,12)
    p.band((x,y+.332,.732),Y,.15,.062,m.steel,12)
    # Packed bronze valve stem and discoloured indicator on the crossover.
    p.band((x,y,1.211),Z,.098,.139,m.brass,8)
    p.band((x,y,1.293),Z,.113,.039,m.primer,6)
    p.band((x,y,1.367),Z,.034,.137,m.tin)
    p.beam((x,y-.054,1.423),(x,y+.285,1.39),.047,m.oxide,.073)
    q=fillet([(x,y-.123,1.079),(x,y-.395,1.079),(-1.004,y-.67,1.209),
              (-1.004,y-1.062,1.209),(-1.004,y-1.273,1.613),(-1.004,y-1.843,1.613),
              (-.747,y-2.171,1.658)],.122)
    p.pipe(q,.076,m.oxide,10)
    p.band((-1.004,y-1.418,1.613),Y,.108,.139,m.brass,8)
    p.band((-1.004,y-1.629,1.613),Y,.116,.178,m.tin,10)
    p.box((-.965,y-1.863,1.563),(.373,.115,.23),m.tin)
    # Control lead to the loaded valve, held back by a short strap.
    q=bez([(-1.474,y,.612),(-1.597,y+.217,-.263),(-1.278,y+.75,.087),
           (-1.253,y+.922,-.201)],14)
    p.pipe(q,.033,m.rubber,8)
    p.band(q[6],q[7]-q[5],.048,.071,m.linen,6)
    for k in range(2):
        v=V((-1.129,y-.04,-.362+k*.12))
        w=V((-1.311+.109*k,y-.246,.588))
        q=bez([v,v+V((-.236,.017,.588)),w+V((-.046,-.239,-.259)),w])
        p.pipe(q,.029,m.graphite if k==0 else m.steel)
        p.band(w,Y,.048,.141,m.tin,6)
    # Upper air return in L12. A line of painted steel separate from
    # the insulation, with flanges at a change in elevation.
    tube=fillet([(x,y+.147,1.02),(x,y+.561,1.02),(-1.068,y+.94,1.217),
                 (-1.068,-7.69,1.217),(-1.068,-7.44,.943),(-1.068,-6.817,.932)],.156)
    p.pipe(tube,.063,m.oxide,10)
    for pos in (-8.019,-9.475,-11.083):
        p.band((-1.068,pos,1.217),Y,.093,.103,m.dark_oxide,10)
        p.beam((-1.068,pos,1.181),(-1.072,pos,.804),.073,m.dark_oxide)
    p.band((-1.068,-8.34,1.217),Y,.106,.163,m.tin,8)
    p.band((-1.068,-8.208,1.217),Y,.109,.138,m.brown,10)
    p.box((-1.07,-6.78,.927),(.192,.244,.197),m.primer)
    p.finish('Crew walk air isolation',a,.009)

def crew_loom(p,m):
    """Three flexible cables and a straight zinc conduit between clamp plates."""
    rnd=random.Random(SEED+942)
    supports=[-1.426-j*1.806 for j in range(7)]
    for j in range(4):
        z=-.584+j*.114
        clip=[]
        for u,v in zip(supports,supports[1:]+[-12.675]):
            sag=0. if j==1 else rnd.uniform(.012,.044)*(u-v)*.581
            step=1 if j==1 else 6
            for n in range(step):
                t=n/step
                clip.append((-1.226-sag*1.563*t*(1.-t),u+(v-u)*t,z-sag*4.*t*(1.-t)))
        clip.append((-1.226,-12.675,z))
        p.pipe(clip,.043,(m.rubber,m.tin,m.graphite,m.hose)[j])
        p.pipe(bez([clip[0],(-1.214,-.659,z),(-.73,-.41,z),(-.441,-.157,z)],8),.044,m.rubber)
        p.pipe(bez([clip[-1],(-1.226,-13.508,z),(-1.347,-13.241,z+.376),(-1.353,-13.608,z+.368)],8),.045,m.tin)
        for k in (1,4):
            c=(-1.226,supports[k]-.123-.037*j,z)
            p.band(c,Y,.055,.112,m.joints if j in (1,2) else m.linen,8)
    for j,y in enumerate(supports):
        p.box((-1.286,y,-.411),(.071,.087,.56),m.oxide if j!=5 else m.tin)
        for z in (-.676,-.165):
            p.box((-1.165,y,z),(.259,.087,.067),m.primer)
            p.band((-1.325,y,z),X,.033,.057,m.steel,6)


def walkway_nine(m):
    p=Parts()
    # Yellow/black wrap on the handrail in L14, with grey side mesh below.
    x=-.939
    end=b.ARM_LENGTH[8]-3.89
    for j in range(9):
        u=-.875-j*(end-.875)/8.
        p.beam((x,u,-.854),(x,u,.321),.058,m.oxide)
        p.band((x,u,.316),Y,.067,.106,m.ochre)
        p.rod((x,u,-.54),(-1.056,u,-.54),.033,m.oxide)
    p.rod((x,-.87,.316),(x,-end,.316),.044,m.rail)
    for j in range(17):
        p.band((x,-1.311-.699*j,.316),Y,.045,.211-j%3*.026,m.graphite)
    for z in (-.593,-.467,-.339,-.212,-.099,.034,.161):
        p.rod((x,-.87,z),(x,-end,z),.014,m.tin,6)
    for j in range(61):
        y=-.938-j*.201
        p.box((x,y,-.185),(.016,.016,.89),m.graphite)
    crew_loom(p,m)
    p.finish('Crew walk handrail and harness',b.arm(9),.003)

def apron_pads(m,yc,yy):
    """Padded cloth doubled back outside the entry seal. The rigid sill and
    the pressure door stay put. L12 and L13 show the compressed fabric,
    thin metal weather edge and two tie-downs above the cone adapter.
    """
    p=Parts()
    # The weather hem rolls outwards between fasteners. Each fabric section
    # has a back, two thicknesses of cloth and a welt along the exposed lip.
    for upper in (True,False):
        sections=[]
        if upper:
            profile=[(-2.227,1.057),(-2.193,.879),(-2.217,.792),(-2.309,.751),
                     (-2.411,.787),(-2.437,.881),(-2.383,.909),(-2.415,.988),
                     (-2.367,1.066)]
            colors=[m.wrap,m.linen,m.joints,m.linen,m.lag,m.wrap,m.linen,m.lag,m.wrap]
        else:
            profile=[(-2.183,-.639),(-2.155,-.742),(-2.23,-.928),(-2.328,-.934),
                     (-2.425,-.881),(-2.388,-.806),(-2.427,-.753),(-2.38,-.692),
                     (-2.264,-.685)]
            colors=[m.wrap,m.wrap,m.linen,m.joints,m.wrap,m.linen,m.lag,m.lag,m.wrap]
        rng=random.Random(521+int(upper))
        for k in range(39):
            v=2*k/38-1
            fold=.5*(1+cos(v*4.26*pi+.992))
            sag=(.1 if upper else .021)*(1.-v*v)
            seam=rng.uniform(-.009,.009)
            row=[]
            for j,(x,z) in enumerate(profile):
                free=(1.-abs(j-4)*.21)
                scallop=.018*sin(22*v-.819*j)+.015*sin(34*v+.47*j)
                dz=seam+scallop*.58-sag-.035*fold
                row.append((x+.031+free*(scallop+seam-.062*fold),yy+v*.918,z+dz*free))
            sections.append(row)
        # One strip of material for each turn of the transverse fold.
        start=len(p.f)
        p.rings(sections,m.wrap,True)
        for idx,ma in enumerate(colors):
            slot=p.slots.setdefault(ma,len(p.slots))
            for n in range(len(sections)-1):
                p.ids[start+n*len(colors)+idx]=slot
        p.pipe([q[4] for q in sections],.019,m.linen if upper else m.joints,6)
        for k in ((3,33) if upper else (4,34)):
            s=sections[k]
            p.pipe([s[j] for j in range(2,9)],.033,m.tin if k>15 else m.linen,6)
            p.box(s[6],(.077,.117,.112),m.tin)
    # Folded gusset on one jamb stands forward of the shaded hatch panel.
    # Recess left clear between them. Vary compression on opposite sides.
    for sign in (-1,1):
        strips=[]
        for j in range(21):
            v=2.*j/20-1
            z=.037+v*.752
            depth=(.167 if sign<0 else .109)*(.782+.506*v*v)
            depth+=.019*cos(v*15+sign*3.18)+.009*cos(v*26+sign)
            row=[]
            for dx,dy in ((.231,.033),(.052,.005),(.022,.48),(.073,.73),
                          (.129,.671),(.151,1.),(.274,.95),(.289,.139)):
                row.append((-2.256+dx-.038*cos(3*v+1)*dy,yy+sign*(.799-dy*depth),z))
            if sign<0:row.reverse()
            strips.append(row)
        p.rings(strips,m.wrap,True)
    # Bolted straps below the threshold, and water-darkened corner caps.
    for sign in (-1,1):
        y=yc+sign*1.841
        p.box((-1.765,y,-.813),(.066,.123,.39),m.joints)
        p.box((-1.789,y,-.686),(.039,.136,.141),m.tin)
        rng=random.Random(907+sign)
        for j in range(3):
            amount=rng.uniform(.121,.318)
            broken_patch(p,-1.799,y+.036*(j-1),-.734-amount*.44,.038,amount,
                         m.brown if j==1 else m.linen,rng)
        p.box((-1.738,y-sign*.133,-1.13),(.127,.38,.109),m.joints)
        p.box((-1.811,y-sign*.14,-1.151),(.029,.367,.064),m.tin)
        p.beam((-2.297,yy+sign*.742,-1.015),(-1.881,yy+sign*.827,-1.314),
               .106,m.tin,.072)
        p.band((-2.323,yy+sign*.742,-1.015),X,.05,.105,m.graphite,6)
    p.finish('White room canvas boots and drains',b.arm(9))

def crew_cladding(m):
    # Darken the lower edge of the chalky skins where rain splashes off
    # the foot strip. Never change the tower's own lagging material.
    mat=m.lag.copy()
    mat.name='ARMS_White room weathered skirts'
    nt=mat.node_tree
    n=nt.nodes
    link=nt.links.new
    bs=n.get('Principled BSDF')
    tex=next(t for t in n if t.type=='TEX_COORD')
    grain=next(t for t in n if t.type=='TEX_NOISE')
    grain.inputs['Scale'].default_value=3.3
    u=n.new('ShaderNodeSeparateXYZ')
    link(tex.outputs['Generated'],u.inputs[0])
    v=n.new('ShaderNodeMath');v.operation='MULTIPLY_ADD'
    link(grain.outputs[0],v.inputs[0]);v.inputs[1].default_value=.435
    link(u.outputs[2],v.inputs[2])
    a=n.new('ShaderNodeMapRange')
    a.inputs[1].default_value=.22
    a.inputs[2].default_value=.487
    link(v.outputs[0],a.inputs[0])
    c=n.new('ShaderNodeMixRGB')
    c.inputs[1].default_value=s._rgba('8C806D')
    link(bs.inputs['Base Color'].links[0].from_socket,c.inputs[2])
    link(a.outputs[0],c.inputs[0]);link(c.outputs[0],bs.inputs['Base Color'])
    for ob in b.arm(9).children:
        if ob.type=='MESH' and ('.Jamb' in ob.name or '.Skins' in ob.name):
            ob.data.materials[0]=mat

def crew_room(m):
    yc=-b.ARM_LENGTH[8]+1.66
    yy=yc-.20
    crew_opening(m)
    duct_lid(m,yc)
    hatch_recess(m,yy)
    crew_collar(m,yc,yy)
    side_hatches(m,yc,yy)
    walkway_nine(m)
    air_isolator(m)
    apron_pads(m,yc,yy)
    crew_cladding(m)

def turn(a,t,i):
    """Same clock/profile as set_tower. Only for loads & telescopic lengths."""
    t=t-s.LUT_START[i-1]
    u=s._ease((t-.08)/(s.LUT_DURATION[i-1]-.08))
    u+=.36*u*(1.-u)
    return a['connected']*(1.-u)+a['parked']*u

def to_world(i,t):
    a=b.arm(i)
    angle=turn(a,t,i)
    d=Matrix.Rotation(angle,3,'Z')
    x=V((a['withdrawX'],a['withdrawY']-a['length'],0.))
    return V(b.ARM_PIVOTS[i-1])+d@x, Matrix.Rotation(angle-a['connected'],3,'Z')

def skin_radius(h):
    if h<66.913: return 5.13
    if h<72.691: return 5.13-(h-66.913)*1.73/(72.691-66.913)
    if h<85.697: return 3.40
    if h<94.232: return 3.40-(h-85.697)*1.34/(94.232-85.697)
    return 2.13

def hose_motion(i):
    """Two linked lines simulated in the inertial frame. The heavy plug is
    caught by a thinner captive cable. Verlet, projection of distance constraints,
    damped bend resistance and a moving collision envelope. Bake once per shot.
    """
    hose,wire,_,kick=TAILS[i]
    rng=random.Random(SEED+127*i)
    n=HOSE_SEGMENTS
    count=n+LANYARD_SEGMENTS
    lengths=[hose/n]*n+[wire/LANYARD_SEGMENTS]*(count-n)
    inv=[0.,0.]+[1.]*(n-2)+[.38]+[2.8]*(count-n-1)+[0.]
    constraints=[]
    for j,length in enumerate(lengths):
        if j==0: continue
        w=inv[j]/(inv[j]+inv[j+1])
        constraints.append((j,length,w,1.-w))
    spin=Matrix.Rotation(-b.arm(i)['connected'],3,'Z')
    clearance=b.QUENCH_LOCAL[i][-1][1]+b.ARM_LENGTH[i-1]-.219-b.arm(i)['withdrawY']
    tick=1./SOLVE_HZ
    first=.60  # Immediately after the 135 ms withdrawal.
    start,aim=to_world(i,first)
    # The clamped end and the crimp adjacent to it fix the tangent.
    sign=-1 if i==6 else 1
    tangent=V((sign*.68,-.41-.05*(i%3),-.55)).normalized()
    anchor=V((SWIVEL.x*sign,SWIVEL.y,SWIVEL.z))
    keeper=V((SHACKLE.x*sign,SHACKLE.y,SHACKLE.z))
    root=anchor+tangent*lengths[0]
    # The slack bight is just coming loose at the end of the ejection stroke.
    p0=start+aim@anchor
    p1=start+aim@root
    pe=start+aim@keeper
    pc=start+aim@V((-.13*sign,.05,-.25-wire*.88))
    now=[p0]+bez([p1,p1+sign*X*.58-Z*.71,pc+sign*X*.63+Z*.29,pc],n-1)
    now+=bez([pc,pc-sign*X*.48,pe-sign*X*.25-Z*.55,pe],count-n)[1:]
    vel=V((rng.uniform(-2.,2.),rng.uniform(2.,4.1),-1.37))
    past=[p-vel*(tick*sin(pi*j/count)) for j,p in enumerate(now)]
    # The local wind behind a rising step and the brief rush of trapped gas.
    gusts=[(kick-.40,.17,V((1.4,-4.,.5))),
           (kick,.16,V((rng.uniform(1.,5.),-rng.uniform(5.,9.),4.3))),
           (kick+.47,.24,V((rng.uniform(-4.,-1.),rng.uniform(3.,6.),1.2))),
           (kick+1.08,.19,V((1.55,-rng.uniform(2.,4.2),1.81)))]
    # In the widening gap air is initially pushed towards the tower. The
    # taller fittings see a later reversal when the wake can get behind them.
    if i in (6,8):
        gusts.insert(0,(2.51,.305,V((1.12,4.36 if i==6 else 1.82,-.36))))

    # In the closing stretch of travel the long exposed lead takes a final
    # shove to the north. Let the arm brake and catch it before park.
    if i==8:
        gusts.append((b.PARK_T[7]-1.284,.25,V((-1.01,4.65,1.13))))
    # The unsupported end of the long transfer line is swept out from
    # behind the upper stage. A smaller buffeting follows at the IU.
    if i==6: gusts.append((3.714,.23,V((1.15,-3.48,1.51))))
    if i==7: gusts.append((4.27,.12,V((-1.32,-4.42,2.336))))
    if i==4: gusts.append((3.90,.163,V((2.37,-4.37,2.01))))
    t=first; samples=[]
    for step in range(int(math.ceil((b.time_at(b.N+2)-first)*SOLVE_HZ))+1):
        t=first+tick*step
        origin,rot=to_world(i,t)
        back=rot.transposed()
        after=s._ease((t-b.PARK_T[i-1]+.7)/1.56)
        drag=math.exp(-tick*(.56+after*2.86))
        accel=V((-.084,.48,-9.81))
        burst=V()
        for when,width,a in gusts:
            if abs(t-when)<width*3:
                burst+=a*math.exp(-((t-when)/width)**2)
        # No periodic forcing. Steel fairleads turn under the captured mass.
        nxt=[origin+rot@anchor,origin+rot@root]
        for j in range(2,count):
            old=now[j]
            d=(old-past[j])*drag
            bend=(now[j-1]+now[j+1]-old*2.)*(.012 if j<n else .002 if j>n else 0.)
            nxt.append(old+d+bend+(accel+burst*(.45+.69*math.sin(pi*j/count)))*(tick*tick))
        nxt.append(origin+rot@keeper)
        past,now=now,nxt
        # Keep the flexible lines outside the S-II taper, SLA, and head.
        if t<3.14:
            up=s.rise(t)
            lean=s.attitude(t)[0]
        for rep in range(6 if step else 32):
            for j,length,w,u in (constraints if rep%2==0 else reversed(constraints)):
                delta=now[j+1]-now[j]
                delta*=1.-length/max(.00001,delta.length)
                now[j]+=delta*w; now[j+1]-=delta*u
            if rep%3!=2: continue
            for j in range(2,count):
                co=now[j]
                if t<3.14:
                    h=co.z-up
                    d=V((co.x,co.y+h*lean,0))
                    r=skin_radius(h)+(.34 if j==n else .132)
                    if d.length<r: co+=d.normalized()*(r-d.length)
                # Restrict the bend just below the carrier. Below the cable tray
                # the ferrule can swing back underneath without hitting steel.
                p=back@(co-origin)
                if p.z>b.ARM_DZ[i-1]-1.273:
                    gap=(spin@p).y-clearance
                    if gap>0: co-=rot.col[1]*(gap*1.06)
        if t>=(b.time_at(0)-tick): samples.append((t,[back@(q-origin) for q in now]))
    # Interpolate the fixed-frequency solve at each camera exposure.
    for f,t in b.samples(1,end=1):
        v=max(0.,(t-samples[0][0])*SOLVE_HZ)
        k=min(int(v),len(samples)-2)
        yield f,[a.lerp(c,v-k) for a,c in zip(samples[k][1],samples[k+1][1])]

def soften(pts):
    out=[pts[0]]
    for i,(a,c) in enumerate(zip(pts,pts[1:])):
        pre=pts[max(0,i-1)]; end=pts[min(i+2,len(pts)-1)]
        out.extend([.5625*(a+c)-.0625*(pre+end),c])
    return out

def reeved_wire(points):
    """A quadratic spline rounds the tight bight at the weight. Keep both
    points of attachment fixed and share a tangent between adjacent spans.
    """
    line=[points[0],(points[0]+points[1])*.5]
    for a,c,d in zip(points,points[1:],points[2:]):
        for t in (.25,.5,.75,1.):
            line.append(c+.5*((1.-t)**2*(a-c)+t*t*(d-c)))
    return line+[points[-1]]

def tail_shape(i,points,m,axes):
    p=Parts(axes)
    r=TAILS[i][2]*.5
    n=HOSE_SEGMENTS
    pts=soften(points[:n+1])
    sheath=[m.rubber if i in (4,6,8) else m.hose]*(len(pts)-1)
    sheath[-3]=m.linen if i in (4,7,8) else m.ochre
    # Moulded reinforcement at the swivel, and a cloth wrap
    # over the worn section just behind the exposed strain relief.
    radius=[r*(1.23 if j<=1 else 1.12 if j>16 else 1.) for j in range(len(pts))]
    p.pipe(pts,radius,sheath,8,False)
    p.band(pts[2],pts[3]-pts[1],r+.018,.075,m.tin,8)
    if i in (4,6,8):
        p.band(pts[-5],pts[-4]-pts[-6],r+.013,.119,m.linen,8)
    # Last point of the thinner wire is secured to the captured ferrule.
    wire=reeved_wire(points[n:][::-1])
    p.pipe(wire,.029 if i in (4,6,8) else .0235,m.rubber,6)
    p.band(wire[-2],wire[-1]-wire[-3],.044,.177,m.tin,8)
    axis=(pts[-1]-pts[-2]).normalized()
    c=pts[-1]
    p.band(c-axis*.051,axis,r+.021,.158,m.rubber)
    p.band(c-axis*.021,axis,r+.028,.043,m.steel)
    p.band(c+axis*.061,axis,r+.052,.102,m.brass if i in (7,8) else m.tin,6)
    p.band(c+axis*.153,axis,r+.026,.117,m.hose)
    p.band(c+axis*.239,axis,r+.021,.148,m.steel if i%2 else m.ochre)
    p.band(c+axis*.301,axis,r+.038,.057,m.graphite)
    p.band(c+axis*.332,axis,r*.73,.014,m.rubber)
    return p

def recoil(i,m):
    """Bake deforming hose, captured end fitting and safety line as one unit."""
    p=Parts()
    p.beam((.624,.30,-.25),SWIVEL,.162,m.oxide)
    p.band(SWIVEL,X,.134,.162,m.graphite)
    p.band(SWIVEL+X*.085,X,.098,.066,m.steel,6)
    p.beam((-.623,.245,-.216),SHACKLE,.079,m.primer)
    p.band(SHACKLE,X,.079,.127,m.tin)
    anchor=p.finish('Fairlead %02d'%i,b.carrier(i))
    # On arm six the fairlead faces west to give the rising taper room.
    if i==6: anchor.scale.x=-1
    ob=None; axes={}
    for f,positions in hose_motion(i):
        shape=tail_shape(i,positions,m,axes)
        if ob is None:
            ob=shape.finish('Pneumatic line and keeper %02d'%i,b.carrier(i))
            key=ob.shape_key_add(name='ARMS_First',from_mix=False)
            keys=ob.data.shape_keys
            keys.name='ARMS_Free line %02d'%i
            keys.use_relative=False
        else:
            key=ob.shape_key_add(name='ARMS_Travel %03d'%f,from_mix=False)
            key.data.foreach_set('co',[x for v in shape.v for x in v])
        key.interpolation='KEY_LINEAR'
        if f in (0,b.N+1):
            keys.eval_time=key.frame
            keys.keyframe_insert('eval_time',frame=f)
    action=keys.animation_data.action
    action.name='ARMS_Hose time %02d'%i
    for curve in action.fcurves:
        for k in curve.keyframe_points: k.interpolation='LINEAR'



def hydraulic(i,m):
    """Crank under the bearing, with the sleeve on the stationary pin.
    Only the rod travels, neither the clevis nor the barrel changes size.
    """
    a=b.arm(i)
    dz=b.ARM_DZ[i-1]
    at=V(b.ARM_PIVOTS[i-1])
    pin=V((1.135,.272,dz-1.639))
    wrist=V((.714,-2.77,dz-1.639))
    base=pin+at
    f=Parts()
    f.beam(at+V((.355,.15,dz-1.14)),base+Z*.205,.243,m.primer,.248)
    f.beam(at+V((.21,.31,dz-1.199)),base-Z*.18,.178,m.oxide,.164)
    f.band(base,Z,.098,.64,m.graphite)
    f.band(base-Z*.306,Z,.121,.056,m.tin,6)
    f.finish('Lower drive knuckle %02d'%i,b.LUT,.008)

    p=Parts()
    for side in (-1,1):
        top=V((.925,wrist.y+side*.842,dz-1.063))
        p.beam(wrist+Z*.184,top,.153,m.oxide,.127)
        p.box(top,(.212,.328,.155),m.primer)
        p.box(wrist+side*Z*.189,(.364,.387,.087),m.primer)
    p.band(wrist,Z,.096,.553,m.tin)
    p.band(wrist-Z*.269,Z,.125,.081,m.graphite,6)
    p.finish('Crank bracket %02d'%i,a,.009)

    p=Parts()
    p.band(V(),Z,.165,.297,m.oxide,12)
    p.rod((.122,0,0),(2.095,0,0),.146,m.primer,12)
    for u in (.29,1.943,2.063):
        p.band((u,0,0),X,.173,.101,m.oxide if u!=2.063 else m.graphite,10)
    for z in (-.065,.065):
        p.rod((.328,.144,z),(1.97,.144,z),.019,m.tin,6)
    p.band((2.131,0,0),X,.126,.087,m.brass)
    sleeve=p.finish('Swing cylinder %02d'%i,b.LUT)
    sleeve.location=base

    p=Parts()
    p.rod((-2.085,0,0),(-.14,0,0),.090,m.steel,12)
    p.rod((-.36,0,0),(0,0,0),.116,m.graphite,10)
    p.band((-.385,0,0),X,.111,.082,m.brown)
    p.band(V(),Z,.163,.279,m.oxide,12)
    eye=p.finish('Piston eye %02d'%i,sleeve)
    for f,t in b.samples(1,end=1):
        d=Matrix.Rotation(turn(a,t,i),3,'Z')@wrist-pin
        sleeve.rotation_euler.z=math.atan2(d.y,d.x)
        eye.location.x=d.length
        sleeve.keyframe_insert('rotation_euler',index=2,frame=f)
        eye.keyframe_insert('location',index=0,frame=f)


def hinge_service(i,m):
    """Concentric unions on top of the kingpin and field-mounted flow valves.
    Two end-bearing covers carry the visible edge of the grease film.
    """
    h=b.ARM_DZ[i-1]; x=1.014 if i!=9 else -1.179
    p=Parts()
    # Bronze rings at the rotating end of the riser. Tops just above the
    # kingpin, enclosing the short inboard ends of the shared pipe pair.
    for z,rad,t,ma in ((1.394,.399,.126,m.primer),(1.463,.425,.071,m.steel),
                       (1.526,.375,.067,m.brown),(1.607,.345,.113,m.oxide),
                       (1.687,.363,.064,m.primer)):
        p.band((0,0,h+z),Z,rad,t,ma,16)
    for side in (-1,1):
        z=h+side*.59
        p.band((0,0,z),Z,.549,.081,m.primer,16)
        for j in range(4):
            t=-.424+j*.262
            pos=V((.55*cos(t),.55*sin(t),h+side*.677))
            p.band(pos,pos.xy.to_3d(),.036,.106,m.graphite if j==3 else m.tin,6)
    p.band((0,0,h-.482),Z,.417,.063,m.brown,16)
    # Inboard return and the knuckle which carries the web onto the drum.
    for sign in (-1,1):
        a=(sign*.293,-.194,h)
        c=(sign*.926,-.472,h)
        p.beam(a,c,.166,m.primer,1.157)
        for dz in (-.56,.56):
            p.beam(V(a)+Z*dz,V(c)+Z*dz,.181,m.oxide,.083)
        p.box((sign*.953,-.346,h),(.212,.289,1.352),m.oxide)
    p.box((x,-.421,h-.05),(.107,.183,1.279),m.primer)
    for h1 in (-.54,-.338,.336,.539):
        p.band((x+math.copysign(.071,x),-.418,h+h1),X,.043,.056,m.tin,6)
    if i in BUNDLES or i==9:
        # Junction boxes and oil lines mounted in the near quarter-bay.
        side=1 if i!=9 else -1
        xx=x+side*.137
        y=-(1.01+(i%3)*.198)
        h1=h-.173 if i%2 else h+.011
        p.box((xx-side*.113,y,h1),(.165,.602,.397),m.primer)
        p.box((xx,y,h1),(.245,.481,.517),m.graphite)
        p.box((xx+side*.137,y,h1),(.057,.519,.543),m.oxide if i in (5,7,9) else m.tin)
        p.box((xx+side*.177,y+.08,h1+.061),(.024,.223,.14),m.hose)
        p.box((xx+side*.18,y-.169,h1-.031),(.038,.041,.216),m.brass)
        for j in range(2):
            a=V((xx,y+.116-j*.196,h1-.3))
            c=V((side*.367,-.232-j*.11,h-.371-j*.071))
            p.band(a,Z,.07,.139,m.tin if j else m.graphite)
            path=bez([a,a-Z*(.624+j*.291),c+V((side*.664,-.263,-.468)),c],11)
            p.pipe(path,.043 if not j else .033,m.rubber if j else m.hose)
            p.band(path[9],path[10]-path[8],.064,.112,m.brass if j else m.steel)
    if i in MOVING:
        # Pilot return around the kingpin down to the cylinder. Space the
        # saddles to allow for replacement of the lower actuator.
        for j in range(2):
            u=.38+.114*j
            pt=[(u,-.516,h+.349),(u,-.718,h+.936),(u,-1.217,h+1.274),
                (u,-1.986,h+1.292),(u,-2.337,h+.941)]
            p.pipe(pt,.046,m.tin if j else m.hose)
            p.band(pt[2],V(pt[3])-V(pt[1]),.068,.158,m.primer)
    p.finish('Union and gland %02d'%i,b.arm(i),.006)

def fillet(points,dist=.193,steps=4):
    """Keep the ends of the fitting. Roll a short radius into each elbow."""
    v=list(map(V,points)); out=[v[0]]
    for a,c,d in zip(v,v[1:],v[2:]):
        r=min((c-a).length*.417,(d-c).length*.417,dist)
        x,y=(a-c).normalized(),(d-c).normalized()
        if x.dot(y)<-.997: out.append(c);continue
        for j in range(steps+1):
            t=j/steps
            out.append(c+r*((1.-t)**2*x+t*t*y))
    return out+[v[-1]]

def jacket_frost(p,m,pts,radius,salt):
    """Ice left on the cold side of a coupling after the outer crust has
    shed. Split lips, interrupted ridges, and a heavier lower edge. Every
    strip beds back into the insulation. No free chips.
    """
    rnd=random.Random(51913+salt)
    rows=[]
    start=rnd.uniform(-.64,.12)
    angle=rnd.uniform(1.88,3.422)
    for k,c in enumerate(pts):
        d=(pts[min(k+1,len(pts)-1)]-pts[max(k-1,0)]).normalized()
        front=X-d*X.dot(d)
        front.normalize()
        down=front.cross(d).normalized()
        if down.z>0: down.negate()
        # Each fractured lip sweeps part of a circumference. Close the
        # cross-section inside the cladding under both broken edges.
        section=[]
        for j in range(11):
            a=start+j/10.*angle
            rad=radius*(rnd.uniform(.95,1.20) if k not in (0,len(pts)-1) else .731)
            if j in (0,10):rad=radius*.79
            if j in (5,6) and 1<k<len(pts)-2:rad+=rnd.uniform(.005,.058)
            section.append(c+(cos(a)*front+sin(a)*down)*rad+d*rnd.uniform(-.035,.035))
        section.append(c)
        if front.cross(down).dot(d)<0: section.reverse()
        rows.append(section)
    p.rings(rows,m.cold,False)

def line_covers(i,p,m,path,rad,side):
    """Split jackets over the cold joints. Fit their ends by distance along
    the original elbow, including the curved transition to the carrier.
    """
    d=[0.]
    for a,c in zip(path,path[1:]): d.append(d[-1]+(c-a).length)
    def at(u):
        f=u*d[-1]
        k=next(k for k,v in enumerate(d) if v>=f)
        return path[k-1].lerp(path[k],(f-d[k-1])/(d[k]-d[k-1]))
    if side<0:
        covers=[(.23,.407,m.alum),(.622,.793,m.cold)]
    else:
        covers={4:[(.237,.397,m.cold),(.685,.858,m.hose)],
                5:[(.213,.314,m.wrap),(.663,.792,m.cold)],
                6:[(.083,.246,m.cold),(.628,.86,m.cold)],
                7:[(.095,.194,m.hose),(.56,.73,m.wrap)],
                8:[(.214,.33,m.linen),(.767,.913,m.lag)]}[i]
    rng=random.Random(506+side*97+i)
    for a,c,surface in covers:
        # Rolled shoulders and a slightly lopsided build-up along the upper
        # half. Clamp the seam with a raised band of discoloured sheet.
        frost=surface==m.cold
        edge=rad+(.045 if frost else .032)
        span=[a,a+.007]+[a+(c-a)*j/8 for j in range(1,8)]+[c-.007,c]
        pts=[at(u) for u in span]
        radii=[edge+rng.uniform(-.013,.018) for _ in pts]
        radii[0]=radii[-1]=rad*.95
        p.pipe(pts,radii,surface,10)
        for pos,t in ((pts[1],pts[2]-pts[0]),(pts[-2],pts[-1]-pts[-3])):
            p.band(pos,t,edge+.013,.062,m.joints if not frost else m.tin,8)
        if surface==m.hose:
            for j in (3,5,7):
                p.band(pts[j],pts[j+1]-pts[j-1],radii[j]+.017,.11,m.graphite)
        elif frost:
            # No airborne chips here. Just the ridge of frost remaining
            # on the cold underside where the insulation is interrupted.
            rim=[q+V((.036*side,0,-rad*.696)) for q in pts]
            p.pipe(rim,[rad*k for k in (.29,.53,.742,.67,.794,.573,.7,.64,.6,.45,.26)],m.cold,7)
            jacket_frost(p,m,pts[1:-1],edge,side*13+i*4+int(a*127))


def pipe_runs(i,m):
    """Dress the shared main runs in place, maintaining the rotating ends.
    Main service #4 has the dropped elbow below the forward bracket.
    """
    p=Parts()
    h=b.ARM_DZ[i-1]
    L=b.ARM_LENGTH[i-1]
    e=L-(1.59 if i!=9 else 3.27)
    truck=b.arm(i)
    for ob in truck.children:
        if ob.type!='CURVE' or '.Insulated elbow' not in ob.name:continue
        cu=ob.data; pts=cu.splines[0].points
        v=[q.co.to_3d() for q in pts]
        rad=cu.bevel_depth
        sign=1 if v[2].x>0 else -1
        xx=v[2].x
        # The 4 arm's returning dropleg to a clamp above the access plate.
        if i==4 and sign==1:
            v[3:]=[V(q) for q in (
                (xx,-1.255,h+1.54),(xx,-3.668,h+.79),(xx,-e+2.29,h+.79),
                (xx,-e+1.57,h+.79),(xx,-e+1.57,h+.092),
                (xx,-e+1.217,h+.046),(.716,-e+.291,h+.046),(.582,-e+.066,h+.161),
                (.378,-e,h+.82))]
        elif i in (4,6) and sign<0:
            # Twin cryogenic lines. Carry one across raised hangers to
            # clear the oxygen rack. The upstand on 6 clears the air duct.
            ht=1.213 if i==4 else 1.496
            v[3:9]=[V(q) for q in (
                (xx,-1.76,h+1.54),(xx,-2.365,h+ht),
                (xx,-e+3.59,h+ht),(xx,-e+2.921,h+ht+.221),
                (xx,-e+1.507,h+ht+.221),(xx,-e+1.272,h+ht+.097))]
            cu.materials[0]=m.wrap if i==4 else m.cold
        elif i in (5,7) and sign==1:
            # Rolled metal jackets on the two vents. The S-II takeoff is
            # dropped close to the pivot. The IU line crosses over a duct.
            cu.materials[0]=m.alum if i==5 else m.tin
            if i==5:
                v[3:7]=[V(q) for q in (
                    (xx,-1.658,h+1.54),(xx,-1.819,h+1.32),
                    (xx,-1.873,h+.79),(xx,-2.386,h+.73))]
                v[8].y+=.34
                v[9].y+=.314
            else:
                v[3:9]=[V(q) for q in (
                    (xx,-2.069,h+1.54),(xx,-2.484,h+1.296),
                    (xx,-4.845,h+1.296),(xx,-5.467,h+.724),
                    (xx,-e+2.16,h+.724),(xx,-e+1.265,h+.865))]
        elif i==8 and sign==1:
            # Offset the air-conditioning supply over the instrumentation shelf.
            v[6:8]=[v[6],V((xx,-5.21,h+.73)),V((xx,-5.509,h+.869)),
                     V((xx,-e+3.633,h+.869)),V((xx,-e+3.267,h+.731)),v[7]]
        path=fillet(v,.252 if rad>.108 else .174)
        pts.add(len(path)-len(pts))
        pts.foreach_set('co',[q for a in path for q in (*a,1.)])
        if sign>0 and i in (4,5,7,8): fit_saddles(i,path)
        if sign<0 and i in (4,6):
            fit_saddles(i,path,-1)
        if i in MOVING and (sign>0 or i in (4,6)):
            line_covers(i,p,m,path,rad,sign)
        if sign>0 and i in CLIPS:
            # Fit the replacement clamp to the actual run, even on the high
            # crossing. Different length straps and dissimilar cover plates.
            y=-e*{1:.43,4:.61,5:.539,6:.395,7:.315,8:.61}[i]
            for a,c in zip(path,path[1:]):
                if c.y<=y<a.y:
                    u=a.lerp(c,(a.y-y)/(a.y-c.y))
                    tangent=(c-a).normalized()
                    color={1:m.steel,4:m.primer,5:m.tin,6:m.oxide,7:m.brass,8:m.tin}[i]
                    w=.121+.047*(i%3)
                    p.beam(u-Z*(rad+.032),(.949,y+.072,h+.427),.113,m.primer)
                    p.band(u,tangent,rad+.066,w,color,10)
                    p.band(u+tangent*(w*.461),tangent,rad+.083,.04,m.graphite,10)
                    p.box(u+X*(rad+.041),(.096,w,.19),color)
                    p.band(u+X*(rad+.104),X,.042,.058,m.steel,6)
                    break
        if sign<0 and i!=9:continue
        # Sleeve spacing follows the pipe, not the truss bay spacing.
        bands={4:(.182,.403,.518,.682),5:(.129,.484,.699),6:(.17,.313,.576,.819),
               7:(.207,.344,.741),8:(.147,.533,.827)}.get(i,(.201,.633,.73))
        cum=[0.]
        for a,c in zip(path,path[1:]):cum.append(cum[-1]+(c-a).length)
        for j,u in enumerate(bands):
            k=next(k for k,c in enumerate(cum) if c>=u*cum[-1])
            d=(path[k]-path[k-1]).normalized()
            pos=path[k-1]+d*(u*cum[-1]-cum[k-1])
            width=(.184,.256,.115,.221)[(j+i)%4]
            aged=j==1 and i in TAPE
            p.band(pos,d,rad+.029,width,m.joints if aged else m.sign,10)
            p.band(pos-d*width*.41,d,rad+.038,.052 if aged else .035,
                   m.oil if aged else m.steel if j else m.graphite,10)
            p.band(pos+d*width*.49,d,rad+.033,.033,m.tin,8)
        # Swivel flange on the high feed line, offset bolted cover below.
        start=V((xx,-1.061,v[2].z))
        p.band(start,Y,rad+.056,.106,m.tin)
        p.band(start-Y*.079,Y,rad+.067,.044,m.primer)
        p.band(start+Y*.062,Y,rad+.034,.061,m.lag)
        if i in (4,5,6,7):
            p.beam(start-Z*rad,(.932,-1.284,h+.832),.102,m.oxide)
        else:
            p.beam(start-Z*rad,(xx*.853,-1.249,h+.823),.063,m.oxide)
    if p.v:p.finish('Lagging and straps %02d'%i,truck)

def panel_changes(i,m):
    """Local repairs on the fixed sections of each moving lattice. Assign
    complete rolled members, so a change of paint stops at a real joint.
    """
    mat=wet_chord(i,m) if i<=8 else m.primer
    me=shared_arm_mesh(i,'Lead oxide').data
    # Different shop histories on the west and east rails. Reduce contrast
    # within each bay and let whole flanges read at the long camera distance.
    mlist=(m.repair,m.primer,m.oxide,m.chalk,mat)
    if i in (5,8):
        me.materials[0]=m.spent if i==5 else m.chalk
        mlist=(m.new_red,m.chalk,m.bleach,m.bleach if i==5 else m.chalk,mat)
    if i in (4,7):
        me.materials[0]=m.dark_oxide
        mlist=(m.oxide,m.old,m.dark_oxide,m.oxide,mat)
    for extra in (*mlist,m.brown,m.spent,m.dark_oxide):me.materials.append(extra)
    rnd=random.Random(SEED+i*803)
    rolled=[]
    h=b.ARM_DZ[i-1]
    j=0
    while j<len(me.polygons):
        n=len(me.polygons[j].vertices)
        k=min(me.polygons[j].vertices)
        coords=[v.co for v in me.vertices[k:k+n*2]]
        lo,hi=V(map(min,zip(*coords))),V(map(max,zip(*coords)))
        centre=(lo+hi)*.5; size=hi-lo
        slot=0
        if n==4:
            # Lower chords retain oil and take the first quench. Chalked
            # exposed flanges above them and red lead visible in shadow.
            if centre.z<h-.776:
                slot=5 if centre.x>-1.01 else 2
            elif centre.z>h+.707:
                slot=4 if rnd.random()>.28 else 3
            elif size.y>.79 and size.z>.79:
                slot=rnd.choices([0,1,2,3,4],[6,2,4,5,2])[0]
            elif size.z>1.32:
                slot=rnd.choices([0,1,2,3],[7,2,2,11])[0]
        if n==24 and i in MOVING and size.z>2.66:
            # Different ages of enamel on the hinge drums. Faded red on
            # the two exposed cases, darker oxide at the old service ports.
            slot={4:2,5:7,6:8,7:8,8:7}[i]
        if n==4 and i in MOVING:
            e=b.ARM_LENGTH[i-1]-1.59
            if centre.y<-e+.18 and centre.z<h+.446 and slot!=5:
                slot=6 if centre.z<h-.561 else 8
            elif -1.35<centre.y<-.01 and centre.z<h+.468 and size.z>.26:
                slot=6 if i in (4,7) else 8
            elif centre.y<-e+1.79 and centre.z>h+.58 and i in (5,8):
                slot=7
        face_side=-1 if i==9 else 1
        if n==4 and size.y>3. and size.z>.14 and centre.x*face_side>.85:
            rolled.extend(range(k,k+8))
        if slot:
            for f in me.polygons[j:j+2+n]:
                f.material_index=slot
        j+=n+2
    # Thin edge glint on both lips of a flanged channel.
    if i>=4 and rolled:
        ob=shared_arm_mesh(i,'Lead oxide')
        lips=ob.vertex_groups.new(name='ARMS_Chords')
        lips.add(rolled,1.,'REPLACE')
        md=ob.modifiers.new('ARMS_Rolled lips','BEVEL')
        md.width=.009; md.segments=1
        md.limit_method='VGROUP'; md.vertex_group=lips.name
        md.harden_normals=True

def wet_chord(i,m):
    """The lower steel changes specularity after its own six outlets open.
    This only wets steel paint. DOUSE supplies the water and vapour.
    """
    mat=m.dark_oxide.copy()
    mat.name='ARMS_Lower chord %02d'%i
    nt=mat.node_tree
    n=nt.nodes; link=nt.links.new
    bs=n.get('Principled BSDF')
    raw=bs.inputs['Base Color'].links[0].from_socket
    tex=next(t for t in n if t.type=='TEX_NOISE')
    if i in MOVING:
        # Old stains under the bearing and umbilical, in truck coordinates
        # so they stay put during the return. Break the edges with existing
        # paint roughness, brightest belt along the dry centre of the walk.
        coord=next(t for t in n if t.type=='TEX_COORD')
        mid=n.new('ShaderNodeVectorMath'); mid.operation='DISTANCE'
        mid.location=(-914,974)
        half=(b.ARM_LENGTH[i-1]-1.59)*.5
        mid.inputs[1].default_value=(0.,-half,b.ARM_DZ[i-1]-.816)
        link(coord.outputs['Object'],mid.inputs[0])
        spot=n.new('ShaderNodeMath'); spot.operation='MULTIPLY_ADD'
        spot.inputs[1].default_value=2.14; spot.location=(-686,953)
        link(tex.outputs[0],spot.inputs[0]); link(mid.outputs[1],spot.inputs[2])
        v=n.new('ShaderNodeMapRange'); v.location=(-479,1034)
        v.inputs[1].default_value=half-1.36; v.inputs[2].default_value=half+.481
        link(spot.outputs[0],v.inputs[0])
        layer=n.new('ShaderNodeMixRGB'); layer.location=(-235,886)
        layer.blend_type='MULTIPLY'
        layer.inputs[2].default_value=(.271,.341,.354,1)
        link(v.outputs[0],layer.inputs[0]); link(raw,layer.inputs[1])
        raw=layer.outputs[0]
    eff=n.new('ShaderNodeMapRange')
    eff.location=(-572,-457)
    eff.inputs[1].default_value=.367; eff.inputs[2].default_value=.596
    eff.inputs[3].default_value=.05; eff.inputs[4].default_value=.92
    link(tex.outputs[0],eff.inputs[0])
    damp=n.new('ShaderNodeMath'); damp.operation='MULTIPLY'; damp.location=(-341,-493)
    link(eff.outputs[0],damp.inputs[0])
    t=b.PARK_T[i-1]
    damp.inputs[1].default_value=1.0 if b.T0>t else 0.
    if b.time_at(0)<t+1.46 and b.time_at(b.N+1)>t:
        for dt,wet in ((0.,0.),(.24,.28),(.89,.88),(1.46,1.)):
            damp.inputs[1].default_value=wet
            damp.inputs[1].keyframe_insert('default_value',frame=b.frame_at(t+dt))
        nt.animation_data.action.name='ARMS_Wet tread %02d'%i
    link(damp.outputs[0],bs.inputs['Coat Weight'])
    bs.inputs['Coat Roughness'].default_value=.116
    bs.inputs['Coat IOR'].default_value=1.334
    mix=n.new('ShaderNodeMixRGB'); mix.location=(-193,583)
    mix.blend_type='MULTIPLY'; mix.inputs[2].default_value=(.54,.49,.395,1)
    link(damp.outputs[0],mix.inputs[0]); link(raw,mix.inputs[1])
    link(mix.outputs[0],bs.inputs['Base Color'])
    return mat


def fit_saddles(i,path,side=1):
    """Seat the original saddle rings on the revised insulation, including
    their original struts and the two bright stainless replacement clamps.
    """
    h=b.ARM_DZ[i-1]+.73
    def height(y):
        for a,c in zip(path,path[1:]):
            if a.y>=y>c.y:
                return a.z+(c.z-a.z)*(y-a.y)/(c.y-a.y)
        return h
    for suffix in ('Lead oxide','Stainless'):
        me=shared_arm_mesh(i,suffix).data
        j=0
        while j<len(me.polygons):
            f=me.polygons[j]; n=len(f.vertices)
            j+=2+n
            if n not in (4,12):continue
            k=min(f.vertices)
            a=me.vertices[k].co
            if side*a.x<.87 or a.y>-2.86: continue
            block=me.vertices[k:k+2*n]
            centre=sum((v.co for v in block),V())/(2*n)
            if n==12 and abs(centre.x*side-1.133)<.002 and abs(centre.z-h)<.003:
                d=height(centre.y)-h
                if abs(d)<.004: continue
                for v in block: v.co.z+=d
            if n==4 and abs(centre.x*side-1.0305)<.002 and abs(centre.z-h+.1585)<.002:
                d=height(centre.y-.03)-h
                for v in block[:n]: v.co.z+=d
        me.update()

def header_inlet(i,m):
    """The quench supply enters on the rotating side of the lower bearing."""
    p=Parts()
    h=b.ARM_DZ[i-1]
    z=h-.592; y=b.QUENCH_LOCAL[i][-1][1]
    p.pipe(fillet([(.265,-.182,h-.41),(.56,-.242,h-.41),
                   (.653,-.411,h-.414),(.653,-.577,z),(.653,-.713,z)],.132),.071,m.graphite)
    p.band((.402,-.213,h-.41),X,.107,.113,m.tin)
    # Bracket the very last tee off the outboard sill.
    p.beam((.641,y+.16,z-.148),(.731,-b.ARM_LENGTH[i-1]+1.316,h-1.017),.103,m.primer)
    p.box((.65,y+.149,z-.163),(.264,.089,.052),m.tin)
    p.beam((.725,y+.149,z-.117),(.871,-b.ARM_LENGTH[i-1]+1.316,h-.863),.076,m.oxide)
    p.band((.653,y-.129,z),Y,.086,.064,m.brass,6)
    p.finish('Quench supply %02d'%i,b.arm(i))

def bellows(i,m):
    """Return fittings on the top-side racks. Worn joints and small parallel
    lines, with a flexible section over the outboard shoe on each high arm.
    """
    if i not in MOVING:return
    p=Parts()
    L=b.ARM_LENGTH[i-1]; e=L-1.59; h=b.ARM_DZ[i-1]
    top=h+.82
    junc=3.12+.327*(i%3)
    # Bellmouth around the back of the conditioner or vent.
    y=-e+junc
    p.box((.76,y+.097,top+.408),(.544,.284,.055),m.primer)
    p.box((.762,y+.067,top+.439),(.598,.328,.035),m.tin)
    p.box((.471,y+.113,top+.169),(.051,.313,.358),m.joints)
    for side in (-1,1):
        p.band((1.056,y+.107+side*.111,top+.293),X,.037,.038,m.tin,6)
        q=(.832+side*.131,y+.483,top+.195)
        p.band(q,Y,.098,.079,m.graphite,10)
    if i in (6,8):
        crown=FEEDS[i][0]
        for j in range(2):
            # Silver pneumatic lines flow around the main dark sleeve.
            a=V((1.039+.089*j,y+.211,top+.125))
            k=V((.947+.097*j,-e+1.09,h+crown-.279-.061*j))
            c=carrier_local(i,(.613,.266-j*.083,.133))
            path=bez([a,a-Y*(1.497-.12*j),k+Y*.672,k],12)
            path+=bez([k,k-Y*.683,c+V((.133,.157,.684)),c],12)[1:]
            p.pipe(path,.038 if j==0 else .026,m.steel if j==0 else m.hose)
            for n in (5,11,17):
                p.band(path[n],path[n+1]-path[n-1],.057,.086,m.joints if j else m.graphite,8)
        p.box((1.053,y+.237,top+.12),(.23,.106,.163),m.primer)
    # Flexible connection out of the roof box at the top of the shared walk.
    trunk=.19 if i%2 else -.19
    for j in range(2):
        a=V((trunk-.119+.176*j,-e+3.044,top+.274))
        c=V((.493+.098*j,-e+4.427,top+.118+.029*j))
        p.pipe(bez([a,a+V((-.061,.619,.187+j*.081)),c+V((0,-.611,.163)),c],10),
               .049-j*.013,m.rubber if j else m.tin)
        p.band(a,Y,.074,.15,m.brass,6)
    p.finish('Pilot lines and rack ends %02d'%i,b.arm(i))

def module_outlets(i,m):
    """Silver returns folded down the outside of the upper instrument bay.
    See the pair at FMT 53–54 s, and the loom behind the lattice in L12.
    """
    p=Parts()
    arm=b.arm(i)
    h=b.ARM_DZ[i-1]
    e=b.ARM_LENGTH[i-1]-1.59
    y=-e+3.12+.327*(i%3)
    # A detachable two-hole saddle ties the pipes across the lower rail.
    # Each tube turns separately into the junction housing.
    for k in (0,1):
        rad=.046 if k==0 else .037
        x=1.296
        u=y-.019+.172*k
        v=V((1.029,u,h+1.086))
        elbow=V((x,u,h-.264))
        path=fillet([v,(x,u,h+1.086),elbow,(x,u-.234,h-.453),
                     (1.109,u-.508,h-.453)],.215)
        p.pipe(path,rad,m.steel if k==0 else m.tin,10)
        p.band((1.063,u,h+1.086),X,rad+.021,.081,m.graphite,6)
        p.band((x,u,h+.506),Z,rad+.012,.093,m.joints if k else m.tin,8)
        p.band((x,u,h-.133),Z,rad+.026,.129,m.brass if k==0 else m.graphite,8)
        # Separate entries for the two tubes, both on the junction housing.
        p.band((1.097,u-.508,h-.453),X,rad+.028,.119,m.graphite,8)
    p.box((1.046,y-.472,h-.426),(.142,.447,.311),m.primer)
    p.box((1.034,y-.491,h-.253),(.18,.484,.051),m.oxide)
    p.box((1.234,y+.067,h+.127),(.222,.354,.049),m.tin)
    p.box((1.122,y+.067,h+.109),(.327,.182,.109),m.primer)
    p.box((1.355,y+.067,h+.127),(.046,.37,.082),m.oxide)
    for k in (-1,1):
        p.band((1.381,y+.067+k*.143,h+.127),X,.025,.053,m.steel,6)
    # The light metal shade and dark cable gland on the exposed controller.
    # Its replacement lid overlaps the older painted casting (L12).
    p.box((.784,y+.229,h+1.397),(.664,.681,.286),m.graphite)
    p.box((.784,y+.219,h+1.544),(.706,.729,.063),m.tin)
    p.box((1.126,y+.212,h+1.388),(.033,.592,.195),m.alum)
    for yy in (y-.052,y+.439):
        p.band((1.153,yy,h+1.389),X,.049,.067,m.ochre,6)
    # A dark harness follows the straight horizontal stringer to the box.
    p.box((.772,-.631,h-.069),(.237,.204,.416),m.primer)
    p.box((.792,-.627,h+.152),(.266,.227,.054),m.oxide)
    p.box((.756,y+.335,h+.811),(.362,.334,.106),m.graphite)
    for k in range(3):
        z=h+.106+.086*k
        start=V((.768,-.698,z-.263))
        back=V((.784,-1.943,z))
        end=V((.784,y+.346+.118*k,z))
        plug=V((.661+.097*k,y+.345,h+.79))
        line=bez([start,start-Y*.52,back+Y*.49,back],7)
        line+=bez([back,back-Y*1.543-Z*.02,end+Y*1.16-Z*.06,end],9)[1:]
        line+=bez([end,end-Y*.436,plug+Y*(.23*k)-Z*.427,plug],7)[1:]
        p.pipe(line,.038,(m.rubber,m.graphite,m.hose)[k])
        p.band(start,Y,.053,.123,m.tin if k else m.joints,6)
    for j in range(4):
        u=-2.31-j*1.727
        p.box((.826,u,h+.176),(.054,.067,.352),m.primer)
        p.box((.874,u,h+.316),(.169,.067,.052),m.oxide)
    p.finish('Module drops and communications',arm,.005)


def weathered_guard(m):
    """Patch loss in handled safety paint, over primer and plated steel."""
    mat=m.rail
    nt=mat.node_tree; n=nt.nodes
    link=nt.links.new
    p=n.get('Principled BSDF')
    raw=p.inputs['Base Color'].links[0].from_socket
    tex=next(t for t in n if t.type=='TEX_NOISE')
    tex.inputs['Scale'].default_value=6.61
    mask=n.new('ShaderNodeValToRGB')
    mask.location=(-396,833)
    r=mask.color_ramp
    r.elements[0].position=.326
    r.elements[0].color=s._rgba('554436')
    r.elements[1].position=.411
    r.elements[1].color=s._rgba('E8AB40')
    r.elements.new(.358).color=s._rgba('8F8270')
    r.elements.new(.378).color=s._rgba('AE7145')
    link(tex.outputs[0],mask.inputs[0])
    mix=n.new('ShaderNodeMixRGB'); mix.location=(-128,693)
    mix.inputs[0].default_value=.812
    link(raw,mix.inputs[1]); link(mask.outputs[0],mix.inputs[2])
    link(mix.outputs[0],p.inputs['Base Color'])

def broken_patch(p,x,y,z,w,h,mat,rnd):
    """Uneven lip of a brushed repair on sheet steel. Extrude off the face."""
    pts=[]
    for j in range(7):
        pts.append((y-w*.5+w*j/6,z-h*rnd.uniform(.34,.61)))
    for j in range(6,-1,-1):
        pts.append((y-w*.5+w*j/6,z+h*rnd.uniform(.31,.58)))
    p.rings([[(q,a,c) for a,c in pts] for q in (x-.002,x+.002)],mat,False)

def gate_scars(i,p,x,y,high,low,length,m):
    """Old striping under the latch, zinc showing on the polished top edge."""
    rng=random.Random(SEED+7*i)
    yb=y+length; d=high-.338
    for u in (y,yb):
        p.box((x,u,d+.232),(.108,.104,.143),m.ochre)
        p.band((x+.063,u,d+.224),X,.029,.047,m.steel,6)
    # The catch protrudes on one gate, on others one sees the bent keeper.
    z=high-(.731 if i==8 else .522)
    p.box((x+.063,y,z),(.093,.129,.247),m.ochre)
    p.box((x+.119,y-.033,z+.048),(.029,.108,.077),m.graphite)
    p.band((x+.154,y-.063,z+.046),X,.034,.053,m.tin)
    p.beam((x+.145,y-.071,z+.045),(x+.154,y+.166,z-.037),.043,m.tin,.058)
    p.band((x+.153,y+.177,z-.043),Y,.038,.129,m.rubber)
    for j in range(3):
        h=high-.819-.235*j
        broken_patch(p,x+.044,y,h,.062,.163*rng.uniform(.41,1.21),m.joints,rng)
    broken_patch(p,x+.048,y+length*.667,high,.387,.071,m.tin,rng)
    # The outer post has worn through to primer below the polished latch.
    w=.19+.041*(i%3)
    broken_patch(p,x+.046,y,z-.276,.079,w,m.primer,rng)
    broken_patch(p,x+.049,y,z-.245,.044,w*.659,m.tin,rng)
    for j in (0,1):
        u=V((x,y+.206+j*(length-.41),high-.58))
        p.box(u,(.077,.125 if j else .176,.076),m.graphite if i==8 else m.joints)
    # Knee screen below handrail. Two bent clips hold the mesh off the steps.
    for j in range(8):
        v=y+.123+j*(length-.245)/7
        p.rod((x-.029,v,low+.043),(x-.027,v,low+.642),.012,m.graphite,6)
    for j in range(5):
        p.box((x-.02,y+length*.5,low+.127*j+.129),(.018,length,.021),m.ochre)
    p.beam((x,y,low+.669),(x,yb,low+.669),.046,m.ochre)
    p.box((x,y+length*.5,low+.02),(.121,length+.095,.095),m.ochre)

def plate_edges(i,m):
    """Back the original numbered plaques on their existing stand-offs.
    The exposed hand edges on the three older faces have lost some enamel.
    """
    p=Parts()
    side=-1 if i==9 else 1
    x=(.928 if i!=9 else 1.088)+.32
    e=b.ARM_LENGTH[i-1]-(3.27 if i==9 else 1.59)
    z=b.ARM_DZ[i-1]-.15; y=-e+.71
    p.box(((x-.034)*side,y,z),(.037,.619,.638),m.primer if i%3 else m.joints)
    for j in (-1,1):
        p.box(((x-.03)*side,y+.278*j,z),(.067,.036,.611),m.graphite if i==7 else m.tin)
        p.box(((x-.022)*side,y,z+.284*j),(.069,.548,.029),m.joints)
        for k in (-1,1):
            p.band(((x+.023)*side,y+.213*k,z+.233*j),X,.023,.017,m.steel,6)
    if i in BLEACHED:
        rng=random.Random(SEED+107*i)
        for j in range(3):
            broken_patch(p,x+.0175,y+.177-j*.157,z+.261,.091,.033,m.linen,rng)
        for ob in b.arm(i).children:
            if ob.type=='FONT' and '.Arm number' in ob.name:
                ob.data.materials[0]=m.ink
    p.finish('Number plate fittings %02d'%i,b.arm(i))


def build():
    with b.active('ARMS'):
        m=materials()
        weathered_guard(m)
        for i in TRUCKS:
            paint_and_bearings(i,m)
            plate_edges(i,m)
            hinge_service(i,m)
            pipe_runs(i,m)
            if i==9:
                crew_room(m)
                panel_changes(i,m)
                continue
            quench(i,m)
            header_inlet(i,m)
            panel_changes(i,m)
            heads(i,m)
            personnel(i,m)
            services(i,m)
            if i in MOVING:
                if i==8: module_outlets(i,m)
                disconnect_boom(i,m)
                shoulder(i,m)
                bellows(i,m)
                hydraulic(i,m)
                recoil(i,m)
