"""I • F-WTSS. Clipped brake lines, swages, strain relief and rocking hose tails.

Author in metres, +X aft, +Y inboard, +Z up. Part.mount mirrors the
starboard vertices and the winding once. Fixed assemblies live in Gear
space. Each mobile assembly has its origin at that side's LINE_UNION on
the sliding Oleo. All of this is independent of shot selection.

For the next pass, adjust the port directions in seats(), stock lengths
and deflection in response()/centres(). For surface close work see
terminal(), closure(), stations() and Surface.fabric(). Nothing in here
runs after assembly. Shape keys carry the fabric, ID tape and stitching.
"""
import math
from math import cos,sin,pi,tau,radians
import random
import numpy as np
from mathutils import Vector
import bpy
import base, shared

TAG = "LINES_"
SEED = 376091
BINDING_SEED = SEED + 478
WEAR_SEED = SEED + 225
CRIMP_SEED = SEED + 317
SIDES = ("S","P")
RUNS = (-1,0,1)        # i, in order from forward to aft on either side
FEEDS = (0,1)          # two ports on the inboard end of each pin
DUST_PER_POCKET = 19
TRAPPED_GRAINS = 21
SPLIT_GUARD = (.344,.674)
GUARD_STEPS = 154
GUARD_SIDES = 40
FRAY_PER_PATCH = 8
ORIGINALS = ('Hydraulic','Brake.clamp','Brake.union','Line.nut')
# Three split guides, two screw seats per guide and two safety ties per side.
GUIDES = (-.46,-1.095,-2.29)
TIES = (-.795,-2.04)
BAND_DISTANCES = {"S":{0:.129,1:.785},"P":{0:.77}}
PIPE_R = (.0097,.0083,.0104)
HOSE_R = (.0117,.010,.0128)
STOCK = (.518,.578,.665)  # tangent to tangent, excluding metal ends
PORT_ALLOWANCE = .002
SOCKET_L = .082
FIRST, LAST = -2, 389
SAMPLING = {"S":(160,32),"P":(80,14)}   # tangent samples and section sides
MODE_LIMIT = 32
MODE_TOLERANCE = 3.e-6
IN = {"S":-1,"P":1}
X,Y,Z = Vector((1.,0,0)), Vector((0.,1,0)), Vector((0.,0,1))

def seats(side,i):
    """Centres of the tube bead and of the receiving port (at its seat)."""
    x,y,z=base.LINE_UNION[side]
    a=Vector((.127+.046*i,.223+.003*i,base.WIPER+.190+.030*i))
    # Offset the row on its foot so that the inboard chrome remains clear
    # through X = +70 mm, including the filleted corner on the first bore.
    b=Vector((x+.054+.044*i,abs(y)+.016-.001*i,z+.063-.021*i))
    da=Vector((.73+.027*i-.04*(i==0),.108+.041*i,-.69)).normalized()
    db=Vector((.79+.04*i,.19+.06*i,.615)).normalized()
    return a,da,b,db

def response(frames,side,i):
    """An air tremor, followed by a kick and an unequal pair of afterswings."""
    f=frames.astype(float)
    lag=(-.77,.0,1.28)[i+1]+(.65 if side=='P' else 0.)
    t=f-base.REAR-lag
    def bump(centre,width):
        return np.exp(-((t-centre)/width)**2)
    load = np.clip((t-2)/20,0,1)
    gust = f+.63*i + (1.52 if side=='P' else 0.)
    # The three lengths see the same slipstream but have different periods.
    # The short return damps first. The heavier, sleeved line hangs behind
    # it, particularly after the axle recoil.
    pulse=gust+(.025,-.008,-.04)[i+1]*t
    air = (.0044*np.sin(.95*gust+.58*np.sin(.32*gust))+.0029*np.sin(1.72*pulse-.9*i)
           +.0042*np.sin(.467*pulse+1.1))*(1-.57*load)
    flick=(.005*bump(2.1,1.1)-.041*bump(5.85,2.1)+.020*bump(11.4,2.9)
           -.028*bump(17.2,2.4)+.015*bump(22.9,2.8)-.011*bump(29.7,2.9)
           +.006*bump(35.4,2.9)-.003*bump(41.5,3.0))*np.clip(t/1.75,0,1)
    # The guard carries its own inertia. It follows the first kick, then
    # recovers more slowly, with the upper arm held up by its sewn binding.
    # Give the shorter bare hose a slightly quicker rebound.
    t=t-(-.049,0.,.102)[i+1]*np.maximum(0.,t-7.5)
    rock = (.052*bump(3,1.5)-.111*bump(7.9,2.4)+.092*bump(13.4,2.7)
             -.06*bump(20,2.9)+.044*bump(26,2.7)-.026*bump(32.4,3.1)
             +.013*bump(39.2,3.3)-.006*bump(46.4,3.2))
    if i==1:
        rock+=.031*bump(11.,3.8)+.071*bump(21.3,4.3)+.019*bump(30.,6.)
    flutter=(.016*np.sin(1.2*pulse+1.11)+.019*np.sin(.539*gust-.74*i))*(1-.48*load)
    return air+flick*(.91,1.15,1.22)[i+1],rock*(1.48,1.27,1.56)[i+1]+flutter

def centres(side,i,frames,n=80):
    """Integrate the tangent of an inextensible bent tube.

    Inboard excursion is a Hermite curve with a wind mode that vanishes
    with its derivative at both swivels. In the aft-vertical plane solve
    the two lowest bending modes for exact end position at fixed arc
    length. Both tangent angles stay clamped. All times solved in parallel.
    """
    a,da,b,db=seats(side,i)
    p=np.array(a+da*SOCKET_L)
    q=np.array(b+db*SOCKET_L)
    dz=np.array([base.LOAD-base.extension(F) for F in frames])[:,None]
    length=stock_length(side,i)
    ds=length/n
    sw,rock=response(frames,side,i)
    # The light braid moves back towards the post as the load settles.
    settle=np.array([base.smooth((f-base.LOADED)/16) for f in frames])
    if i==1:
        # Take up some of the side bow as the piston returns on the snubber.
        sw-=.020*np.exp(-((frames-base.LOADED-10.)/4.6)**2)
    sw+=(-.003,-.036,.009)[i+1]*settle
    u=(np.arange(n)[None,:]+.5)/n
    xi,eta=np.sin(pi*u),np.sin(tau*u)
    yp=(da.y*(1-u)*(1-3*u)-db.y*u*(3*u-2)+6*(q[1]-p[1])/length*u*(1-u)
        +pi*eta*(((.018,.024,.038)[i+1]+sw[:,None])/length)
        +(-.025,.009,.006)[i+1]*xi*(2.-3.*xi*xi))
    # A shearing motion in the two arms, strongest on the rebound. The
    # derivative of the odd mode dies at each ferrule. It integrates to
    # zero displacement between the ends, even on the sampled stock.
    t=frames-base.LOADED-(.89*i+(.65 if side=='P' else 0.))
    ring=np.exp(-np.maximum(0.,t-8.)/14.)*np.clip((t-1.)/6.,0.,1.)
    slip=(.00074*np.sin(.85*t+1.5*i)+.00044*np.sin(1.37*t+.22*i))
    shear=slip+(.0038+.0007*i)*ring*np.sin((.49-.044*i)*t)
    yp+=tau*(shear/length)[:,None]*(np.cos(tau*u)-np.cos(2*tau*u))
    h=ds*np.sqrt(1-yp**2)
    # The guard is stiffer at the turn. Let the plain stock take set and
    # curl sooner, and the long covered return carry its weight a bit lower.
    crush=(dz-base.HANG)/base.TRAVEL
    angle=(math.atan2(da.x,-da.z)*(1-u)-math.atan2(db.x,db.z)*u
           +((-.099,-.031,-.065)[i+1]+(.005,-.029,-.096)[i+1]*crush+rock[:,None])*np.sin(3*pi*u)
           +((-.018,.046,.082)[i+1]+(-.008,.017,.092)[i+1]*crush)*np.sin(4*pi*u)
           +(.12+.72*crush)*eta)
    # The flexible braid retrieves its slack towards the drum, while
    # the mass of the canvas damps the lower arm a little below it.
    angle+=settle[:,None]*((0.,.046,-.082)[i+1]*np.sin(3*pi*u)
                           +(0.,-.012,.024)[i+1]*np.sin(4*pi*u))
    def total(v): return np.sum(v,axis=1,keepdims=True)
    for step in range(6):
        sx=h*np.sin(angle)
        sz=-h*np.cos(angle)
        er=q[0]-p[0]-total(sx)
        ez=q[2]+dz-p[2]-total(sz)
        ax,bx=-total(sz*xi),-total(sz*eta)
        az,bz=total(sx*xi),total(sx*eta)
        det=ax*bz-az*bx
        angle+=xi*((er*bz-ez*bx)/det)+eta*((ez*ax-er*az)/det)
    inc=np.stack((h*np.sin(angle),ds*yp,-h*np.cos(angle)),axis=-1)
    c=p+np.concatenate((np.zeros((len(frames),1,3)),np.cumsum(inc,axis=1)),axis=1)
    c[:,-1,:2]=q[:2]
    c[:,-1,2]=q[2]+dz[:,0]
    return c


# ----- Machined parts. Batch by assembly, not by fastener. -------------------
def span(direction):
    d=Vector(direction).normalized()
    u=(X if abs(d.x)<.94 else Y)
    u=(u-u.dot(d)*d).normalized()
    return u,d.cross(u),d

class Part:
    def __init__(self,side):
        self.side=side
        self.high=side=='S'
        self.v=[]
        self.f=[]
        self.mi=[]
        self.slots=[]
        self.uv=[]
        self.loose=[]
        self.seats=[]

    def face(self,vs,mat,uv=None):
        if mat not in self.slots: self.slots.append(mat)
        self.mi.append(self.slots.index(mat))
        self.f.append(vs)
        if uv is not None: self.uv.append(uv)

    def loft(self,rings,mat,cap=True,mats=None):
        """Loft CCW rings. Flat cap normals are split in mount()."""
        n=len(rings[0])
        for j,ring in enumerate(rings):
            k=len(self.v)
            self.v.extend(ring)
            if j==0:
                if cap: self.face(tuple(range(k+n-1,k-1,-1)),mat)
                continue
            m=mats[j-1] if mats and mats[j-1] else mat
            for l in range(n):
                a,b=k+l,k+(l+1)%n
                self.face((a-n,b-n,b,a),m)
        if cap: self.face(tuple(range(k,k+n)),mat)

    def lathe(self,p,d,profile,mat,n=20,roll=0):
        """Turned part. Stations (distance, radius [, finish towards next])."""
        u,v,d=span(d)
        if not self.high: n=max(8,round(.6*n)) if n>10 else n
        edges=[cos(tau*i/n+roll)*u+sin(tau*i/n+roll)*v for i in range(n)]
        self.loft([[p+d*t[0]+e*t[1] for e in edges] for t in profile],mat,
                  mats=[t[2] if len(t)>2 else None for t in profile])

    def rod(self,p,d,start,end,r,mat,n=16,lip=0.):
        prof=((start,r),(end,r))
        if lip and self.high:
            prof=((start,r-lip),(start+lip,r),(end-lip,r),(end,r-lip))
        self.lathe(p,d,prof,mat,n)

    def plate(self,p,du,dv,sizes,mat,corner=.002,lip=.00065,steps=3):
        """Rounded billet with rolled face edges; du,dv span the broad face."""
        a,b,h=(s/2 for s in sizes)
        u,v=du.normalized(),dv.normalized()
        w=u.cross(v)
        corner=min(a*.975,b*.975,corner)
        lip=min(corner*.9,h*.8,lip)
        if not self.high: steps=1
        rings=[]
        for z,delta in ((-h,lip),(-h+lip,0),(h-lip,0),(h,lip)):
            ring=[]
            for j,(ex,ey) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                centre=p+u*((a-corner)*ex)+v*((b-corner)*ey)+w*z
                for m in range(steps+1):
                    t=(j+m/steps)*pi/2
                    ring.append(centre+(u*cos(t)+v*sin(t))*(corner-delta))
            rings.append(ring)
        self.loft(rings,mat)

    def pipe(self,path,r,mat,n=12,cap=True):
        """Parallel transport keeps the round section on tight wire bends."""
        if not self.high: n=max(6,round(.71*n))
        pts=[Vector(a) for a in path]
        u=span(pts[1]-pts[0])[0]
        rings=[]
        for j,pt in enumerate(pts):
            d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            u=(u-d*u.dot(d)).normalized()
            v=d.cross(u)
            rings.append([pt+(u*cos(tau*l/n)+v*sin(tau*l/n))*r for l in range(n)])
        self.loft(rings,mat,cap=cap)

    def mount(self,name,parent,sharp=36,origin=(0,0,0)):
        name=TAG+self.side+'_'+name
        me=bpy.data.meshes.new(name)
        sign=IN[self.side]
        ax,ay,az=origin
        v=[(x-ax,y*sign-ay,z-az) for x,y,z in self.v]
        f=self.f if sign>0 else [vs[::-1] for vs in self.f]
        me.from_pydata(v,[],f)
        for m in self.slots: me.materials.append(MAT[m])
        me.polygons.foreach_set("material_index",self.mi)
        me.polygons.foreach_set("use_smooth",[True]*len(f))
        if self.uv:
            uv=me.uv_layers.new(name=TAG+'Sleeve')
            uvdata=[v for vs in self.uv for v in (vs if sign>0 else vs[::-1])]
            uv.data.foreach_set('uv',np.asarray(uvdata,dtype=np.float32).ravel())
        if self.seats:
            # Sealant and fine dust collect behind wrench flats and in
            # the undercuts. Measure from the seat of each fitting in
            # its own axial coordinates, before mirroring the assembly.
            xyz=np.array(self.v)
            dirt=np.zeros(len(v),dtype=np.float32)
            for start,stop,seat,direction,amount in self.seats:
                h=(xyz[start:stop]-seat)@np.array(direction)
                zones=((.006,.0058),(.031,.0047),(.075,.0037))
                film=sum(np.exp(-((h-centre)/width)**2) for centre,width in zones)
                dirt[start:stop]=amount*film
            attr=me.attributes.new(TAG+'Recess','FLOAT','POINT')
            attr.data.foreach_set('value',dirt)
        me.update()
        if sharp: me.set_sharp_from_angle(angle=radians(sharp))
        obj=bpy.data.objects.new(name,me)
        COLL.objects.link(obj)
        obj.parent=parent
        obj.location=origin
        return obj


def curve(points,cut=.032,steps=6):
    """Round each bend, leaving straight runs alongside the saddles."""
    pts=[Vector(p) for p in points]
    out=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        r=min(cut,.475*(b-a).length,.475*(c-b).length)
        s=b+(a-b).normalized()*r
        e=b+(c-b).normalized()*r
        for j in range(steps+1):
            t=j/steps
            out.append(s*((1-t)**2)+b*(2*t*(1-t))+e*t*t)
    out.append(pts[-1])
    return out

# ----- Fixed plumbing ---------------------------------------------------------
def tube_station(path,z):
    """Interpolate along the formed pipe at one of the attachment levels."""
    points=np.asarray(path)
    lengths=np.insert(np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1)),0,0.)
    f=np.interp(z,points[::-1,2],lengths[::-1])/lengths[-1]
    def at(h):
        return Vector([np.interp(h,points[::-1,2],col) for col in points[::-1].T])
    return f,at(z),(at(z+.009)-at(z-.009)).normalized()

def p_clip(part,path,r,i,bank):
    """Individual sprung retainers on the straight runs either side of the stay.
    Rolled rubber edges stand slightly proud of the steel keeper. The two
    folded ears bear on a standoff below an M6 bolt and a locking washer."""
    z=((-1.223,-1.213,-1.206),(-2.179,-2.171,-2.183))[bank][i+1]
    _,p,d=tube_station(path,z)
    dx=(X-X.dot(d)*d).normalized()*(1 if i==1 else -1)
    part.lathe(p,d,[(-.009,r+.0011),(-.008,r+.0027),
                    (.008,r+.0027),(.009,r+.0011)],'liner',16)
    part.lathe(p,d,[(-.0067,r+.0022),(-.0062,r+.004),
              (.0058,r+.004),(.0065,r+.0024)],
              ('aged','steel','bandmetal')[(bank+1+i)%3],20)
    ear=p+dx*.018
    standoff=ear+dx*.0025
    seat=math.sqrt((.159 if not bank else .162)**2-standoff.x**2)-.004
    length=standoff.y-.0023-seat
    part.plate(standoff-Y*(length*.5+.0023),X,Z,
               (.0145,.016,length),'parker',.003,.00085,2)
    for side in (-1,1):
        part.plate(ear+Y*side*.00116,dx,d,(.018,.0132,.00236),
                   'aged' if side>0 else 'tube',.004,.00041,2)
    part.rod(standoff,Y,.002,.0038,.0065,'washer',14,.00031)
    part.lathe(standoff,Y,[(.0037,.0051),(.0041,.00588),
              (.008,.00588),(.0088,.00483)],'nickel',6,bank*.49-i*.32)
    part.rod(standoff,Y,.00874,.00896,.00255,'steel',10)


def hardline(part,i):
    a,da,_,_=seats(part.side,i)
    x=.044+.041*i
    r=PIPE_R[i+1]
    # Take the upper dogleg forward of the jack and the lower one aft
    # of the diagonal side stay. The last straight is coaxial with the nut.
    # The outer two pipes were sprung slightly out of plane to pass the
    # stay casting. Straight through the clamp bores and both brazes.
    jog=({-1:.0068,0:0.,1:-.0054}[i] if part.high else 0.)
    aft=[(x,.193,-2.061),(x+jog*.31,.193+jog,-2.149),
         (x+jog*.31,.193+jog,-2.201),(x,.193,-2.261)] if jog else []
    path=curve([(x+.069,.237,.087),(x+.069,.237,-.139),(x-.024,.193,-.336),
            (x-.024,.193,-.584),(x,.193,-.700),(x,.193,-1.27),
            (x+.108,.202+jog,-1.41),(x+.108+jog*.72,.197+jog,-1.727),
            (x,.193,-1.915),*aft,(x,.193,-2.356),(x+.011,.217,-2.446),a-da*.071,a+.009*da],
            .063,8 if part.high else 4)
    part.pipe(path,r,('parker','tube','graphite')[i+1],18)
    part.rod(path[0],-Z,-.005,.09,r+.0045,'nickel',12,.001)
    if part.high:
        for bank in range(2):
            p_clip(part,path,r,i,bank)
        # Short faded circuit codes where the visible tubes turn into the bridge.
        z=(-2.476,-2.419,-2.443)[i+1]
        pipe_mark(part,path,r,tube_station(path,z)[0],(2,0,1)[i+1],.79*i+.62)
        if i==-1: pipe_mark(part,path,r,tube_station(path,-1.947)[0],1,-.24)
    # Insertion witness at the braze.
    part.lathe(a,da,[(-.025,r-.0005),(-.023,r+.0019),(-.017,r+.0025),
                     (-.015,r+.004),(-.012,r+.004)],'bandmetal',20)

def reaction_bridge(part):
    """Dark anti-rotation bridge behind the fixed ends. A short foot
    transfers the bending moment into the wide band above the seal.
    """
    a,da,_,_=seats(part.side,0)
    q=a-da*.009-Y*.017
    u=Vector((.046,0,.030)).normalized()
    v=u.cross(Y)
    # Stamped web behind the three shoulders. A narrow folded edge and
    # three half shells brazed in place catch the light below it.
    part.plate(q,u,v,(.131,.022,.017),'steel',.007,.0014,4)
    part.plate(q-.005*Y-.0104*v,u,v,(.121,.007,.015),'parker',.002,.00073)
    part.plate(q-.035*u-.021*Y,u,v,(.059,.028,.046),'cast',.005,.0012)
    part.plate(q-.021*u-.032*Y,u,v,(.053,.038,.042),'cast',.008,.0015)
    for i in RUNS:
        a,da,_,_=seats(part.side,i)
        part.lathe(a,da,[(-.015,.0148),(-.0138,.0167),(-.009,.0167),
                          (-.008,.0161)],'parker',24)
    for k in (-1,1):
        pt=q+.026*k*u
        part.rod(pt,Y,.008,.010,.008,'parker',18,.00046)
        if part.high:
            # Two ends of the through studs project unequally from the nuts.
            # Pick up the turned shoulder between the blackened bosses.
            part.lathe(pt,Y,[(.0098,.0071),(.010,.00791),(.01085,.00791),
                              (.0111,.0074)],'rim',24)
            part.lathe(pt,Y,[(.0109,.0061),(.0114,.0071),(.0157,.0071),
                             (.01655,.0060)],'nickel',6,k*.41)
            a=.0178+(.00108 if k==-1 else 0)
            part.rod(pt,Y,.01646,.01674,.00436,'slot',22,.000096)
            part.lathe(pt,Y,[(.01657,.00356),(a,.00356,'bright'),
                              (a+.00048,.00308)],'steel',22)
            for j in range(1 if k==1 else 2):
                h=.01698+.00091*j
                part.lathe(pt,Y,[(h-.00028,.00351),(h,.00394),
                                 (h+.00024,.00356)],'tube',18)
            part.rod(pt,Y,a+.00037,a+.00055,.00122,'slot',14)
        else:
            part.lathe(pt,Y,[(.0095,.006),(.0106,.0069),(.014,.0069),
                             (.0148,.0058)],'tube',6,k*.36)
            part.rod(pt,Y,.0145,.015,.0031,'steel',12,.00024)

def screw(part,p,d,roll,size=.0064):
    u,v,d=span(d)
    x=u*cos(roll)+v*sin(roll)
    part.rod(p,d,-.001,.0016,size*1.4,'washer',16,.0003)
    part.lathe(p,d,[(.00155,size*.89),(.002,size),(.0059,size),
                     (.0069,size*.83)],'bright',16)
    part.plate(p+d*.00682,x,d.cross(x),(size*1.52,.00172,.00032),'slot',.00032,.00015,1)

def guide(part,z,rng):
    """Split guide on the leg. The metal strap bears on two moulded halves."""
    p=Vector((.020 if z==GUIDES[0] else .044,.193,z))
    part.plate(p-Y*.039,X,Z,(.101,.044,.057),'cast',.006,.0015)
    for s in (-1,1):
        part.plate(p+Y*(s*.018),X,Z,(.151,.031,.008),'nickel',.007,.0012)
        part.plate(p+Y*(s*.0114),X,Z,(.117,.034,.0064),'liner',.003,.0008)
        pt=p+X*(s*.064)
        part.rod(pt,Y,-.018,.018,.007,'steel',12)
        screw(part,pt+Y*.021,Y,rng.uniform(-pi,pi))
        part.rod(pt,Y,-.029,-.021,.008,'steel',6)
        if part.high:
            # Rolled return on the keeper.
            part.plate(pt+Z*.001,X,Z,(.021,.017,.026),'parker',.002,.0008)
            part.plate(p+Y*.022+Z*(s*.012),X,Z,(.098,.0026,.0013),'tube',.0012,.00045,2)
    for i in RUNS:
        h=p+X*(i*.041)
        r=PIPE_R[i+1]+.003
        part.lathe(h,Z,[(-.021,r-.0015),(-.020,r),(.020,r),(.021,r-.0015)],'liner',16)
        if part.high and z==GUIDES[-1]:
            part.rod(h,Z,-.023,-.020,r+.0004,'dust',16,.0006)

def safety_tie(part,k,z):
    """Thin stainless keeper bent around three sprung fibre bushes."""
    p=Vector((.044,.193,z))
    for i in RUNS:
        part.lathe(p+X*(i*.041),Z,[(-.008,.0115),(-.007,.01215),
                   (.0065,.01215),(.008,.0115)],'liner',16)
    # Sleeve with hollow section follows the rubber. It is not a solid bar.
    loops=[]
    for h,r in [(-.00455,.01207),(-.00451,.01294),(-.0041,.01318),
                (.0041,.01318),(.00451,.01294),(.00455,.01207),(-.00455,.01207)]:
        n=9 if part.high else 5
        ring=[]
        for m in (1,-1):
            for j in range(n+1):
                ang=pi*j/n-pi/2
                ring.append(p+X*m*(.041+r*cos(ang))+Y*m*r*sin(ang)+Z*h)
        loops.append(ring)
    part.loft(loops,'bandmetal',cap=False)
    where=p+Y*.014+X*(.018 if k else -.03)
    part.plate(where,X,Z,(.019,.012,.005),'nickel',.002,.00065)
    part.plate(where+.003*Y,X,Z,(.009,.004,.002),'parker',.001,.00046)
    if part.high:
        # Local oxidised nicks at the folded corners.
        for j in range(4):
            part.plate(where+Y*.00253+X*(.007-.0015*j)+Z*(.003+.0011*sin(4*j+k)),
                       X,Z,(.0028,.0023,.00034),'rust',.00093,.00016,2)

def dust_pocket(part,z,rng):
    p=Vector((.044,.204,z-.01697))
    for k in range(DUST_PER_POCKET):
        a=p+Vector((rng.uniform(-.014,.014),rng.uniform(-.0004,.0024),rng.uniform(-.00016,.00006)))
        part.rod(a,Y,-.0013,.0012,rng.uniform(.00032,.00124),'dust',5)

# ----- Piston fittings -------------------------------------------------------
# u along the row of transfer drillings. v is up the machined face.
U=Vector((.044,0,-.021)).normalized()
V=U.cross(Y)
PORT_STEP=math.hypot(.044,.021)
BOSS_R=.01165
PLUG_ROLL=(.046,-.276)  # the two hole axes follow flats on these heads
LOCK_R=.00058

def face_origin(side):
    return seats(side,0)[2]-.038*V+.029*Y

def foot_bolts(part,foot):
    """A pair of recessed fasteners on the cast mounting foot.
    The adjoining cylinder is on the same sliding member."""
    for k in range(2):
        p=foot+X*(-.010+.064*k)+Y*.0315+Z*(.003-.003*k)
        # Relief at the foot of a thick, dark counterbored boss.
        part.lathe(p,Y,[(-.0028,.01165),(.00027,.01165,'parker'),
                        (.0007,.01067,'cast'),(.00124,.01045,'steel'),
                        (.00124,.0097,'slot'),(.00103,.00926)],
                   'parker',32)
        part.lathe(p,Y,[(.00092,.0082),(.00134,.0088),(.00245,.0088),
                         (.00285,.0085)],'bandmetal' if k else 'rim',26)
        # One bolt is blackened, one rubbed nearly bright at the outer edge.
        face='steel' if k else 'aged'
        part.lathe(p,Y,[(.0027,.0063),(.00294,.00698),(.00547,.00698,'rim'),
                         (.00603,.00651,face),(.00631,.00589,face),
                         (.00631,.00451,'steel'),(.00614,.00392,'slot'),
                         (.00314,.00392)],face,32)
        socket(part,p+.00608*Y,.00331,.00264,-.354 if k else .225)

def manifold(part):
    """Three bores on the angled face, two pressure take-offs below.
    The foot sits on the collar of the moving socket, below the mirror.
    """
    q=face_origin(part.side)
    x,y,z=base.LINE_UNION[part.side]
    pin=Vector((x,abs(y),z))
    # Cast foot and gusset behind the distributor. Stop short of the chrome.
    foot=pin+.006*X-.034*Y-.048*Z
    part.plate(foot,X,Z,(.092,.066,.058),'cast',.013,.0028,5)
    part.plate(foot+.024*X+.018*Y+.014*Z,X,Z,(.101,.078,.027),'steel',.009,.002,4)
    part.plate(foot+.022*X+.017*Y+.040*Z,U,V,(.090,.035,.023),'cast',.008,.002,4)
    part.plate(foot+.001*X+.024*Y-.021*Z,X,Z,(.081,.010,.020),'cast',.005,.001,4)
    if part.high: foot_bolts(part,foot)
    # The body is a forging with the two ends relieved, a darker gasket and
    # a machined lid. A rolled bevel outlines the bright interrupted edge.
    part.plate(q-.038*Y,U,V,(.153,.066,.065),'cast',.014,.0022,5)
    part.plate(q-.0055*Y,U,V,(.146,.062,.003),'slot',.012,.0009,4)
    part.plate(q-.0023*Y,U,V,(.149,.063,.0046),'rim',.012,.0012,5)
    part.plate(q-.0012*Y,U,V,(.1457,.0598,.00256),'milled',.0107,.0008,4)
    for i in RUNS:
        _,_,b,d=seats(part.side,i)
        part.lathe(b,d,[(-.016,.0194),(-.003,.0194),(-.0014,.0188),(.0004,.0164)],'cast',24)
        closure(part,q+U*(i*PORT_STEP),i)
    if part.high:
        wear=random.Random(WEAR_SEED)
        pressure_edge(part,q,wear)
        tool_scratches(part,q,wear)
    return q

def pressure_edge(part,p,rng):
    """Small broken meniscus by the lower edge of the centre seal.
    The broader satin print below it is the material's damp_patch().
    """
    ribs=[]
    for j in range(72):
        t=j/71
        a=-2.34+t*1.93
        e=cos(a)*U+sin(a)*V
        lobe=math.exp(-((a+1.103)/.161)**2)
        w=.12+.79*sin(pi*t)**.67*(.76+.14*sin(a*25)+.12*sin(62*a))+.96*lobe
        rib=[]
        for dr,h in ((-.00055,-.00009),(.00232,.00001),(.00208,.00018),
                     (.0017,.00029),(.00121,.00036),(.00072,.00048),
                     (.00039,.00060),(.00007,.00093),(-.00029,.00117)):
            bead=(.00077*lobe+.00019)*math.exp(-((dr-.00135)/.00058)**2)
            rib.append(p+e*(.0205+dr*w)+Y*(h*(.44+.59*min(w,1))+bead))
        ribs.append(rib)
    part.loft(ribs,'film')
    # A few separate lenses of oil in the old print. Flatten the contact
    # side and leave a convex rim for the reflected strip.
    for a,d,r in ((-1.126,.02569,.00164),(-.881,.02327,.00089),
                  (-1.299,.02487,.00044),(-1.214,.02708,.00036),
                  (-1.803,.02262,.00085),(-1.877,.02232,.00039)):
        e=cos(a)*U+sin(a)*V
        q=p+e*d
        rings=[]
        for h,l in ((-.15,.87),(.06,1),(.24,.94),(.421,.8),(.51,.58),(.55,.31),(.56,.11)):
            ring=[]
            for j in range(20):
                t=tau*j/20
                ring.append(q+e*r*(cos(t)*l*1.24)+e.cross(Y)*r*(sin(t)*l*(1+.08*cos(t)))+
                            Y*(.000082+1.19*h*r))
            rings.append(ring[::-1])
        part.loft(rings,'film')
    # Trapped particles sit next to the lip rather than all over the part.
    for j in range(TRAPPED_GRAINS):
        a=rng.uniform(-1.56,-.79)
        e=cos(a)*U+sin(a)*V
        size=rng.uniform(.000166,.000742)*(.76 if j%4 else 1.35)
        h=p+e*rng.uniform(.02139,.02634)
        part.lathe(h,Y,[(.000008,size*.68),(.00033,size*1.09),
                  (.00024+size*1.26,size*.56)],('dust','dust','parker','bandmetal')[j%4],5,rng.random())

def tool_scratches(part,p,rng):
    """A tool slipped as the locking wire was fitted. Broken arcs along the
    two flats, polished dings on the outer machined edge."""
    for ctr,a0,arc in ((p-U*PORT_STEP,1.2,.59),(p,-2.9,.37),(p+U*PORT_STEP,.1,.53)):
        for j in range(3):
            r=.02108+.00056*j
            start=a0+rng.uniform(-.25,.13)
            stop=start+arc*rng.uniform(.53,1)
            strip=[]
            for k in range(11):
                a=start+(stop-start)*k/10
                d=U*cos(a)+V*sin(a)
                w=.000018+.000201*sin(k*pi/10)*rng.uniform(.63,1.24)
                q=ctr+r*d+.000133*Y
                strip.append([q-w*d-.000092*Y,q+w*d-.000092*Y,q+w*.6*d+.000034*Y,q-w*d+.000062*Y])
            part.loft(strip,'bright' if j==1 else ('steel' if j==2 else 'nickel'))
    # High points on the lid are rubbed bright by the socket.
    for along,sign in ((-.051,1),(.024,1),(-.005,-1)):
        for j in range(4):
            h=p+U*(along+rng.uniform(-.002,.003))+sign*V*.02952
            part.plate(h,U,V,(rng.uniform(.00072,.0031),rng.uniform(.00035,.0008),
                       .00041),'bright' if j%3 else 'steel',.00014,.00013,1)

def socket(part,p,r,depth,roll):
    """Blind Allen socket with bright cut edge."""
    # A real recess with bevelled walls. The dark bottom is set back.
    dirs=list(rolled_hex(Y,roll,r,.00032))
    rings=[]
    for h,scale in ((-.00071,1.32),(.0002,1.28),(.00042,1.123),
                    (.00034,1.065),(-.00008,1.),(-depth+.00032,.991),(-depth,.914)):
        rings.append([p+h*Y+e*(radius*scale) for _,_,e,radius in dirs])
    part.loft(rings,'steel',cap=False,mats=['nickel','rim','bright','tube','aged','steel'])
    n=len(dirs)
    part.face(tuple(range(len(part.v)-n,len(part.v))),'slot')

def rolled_hex(d,roll,r,corner):
    """A milled hex with small roundovers. Radii in one section let the
    turned bevel run out on each flat. Keep adjacent normals close enough
    for continuous highlights even with separate cap normals."""
    u,v,d=span(d)
    for j in range(6):
        theta=roll+j*pi/3
        crest=u*cos(theta)+v*sin(theta)
        flat=u*cos(theta+pi/6)+v*sin(theta+pi/6)
        c=crest*(r-corner/cos(pi/6))
        for k in range(-2,3):
            a=theta+k*pi/12
            t=c+corner*(u*cos(a)+v*sin(a))
            yield j,True,t.normalized(),t.length
        for a in (-.31,0.,.31):
            t=flat*(r*cos(pi/6))+d.cross(flat)*r*a
            yield j,False,t.normalized(),t.length

def plug_head(part,p,roll,mat):
    if not part.high:
        part.lathe(p,Y,[(.0053,.0104),(.0064,BOSS_R),
                     (.0136,BOSS_R),(.0145,.0102)],mat,6,roll)
        return
    arr=list(rolled_hex(Y,roll,BOSS_R,.00084))
    rings=[]
    for h in (.00519,.00562,.0071,.0127,.01421):
        ring=[]
        for j,corner,e,r in arr:
            depth=BOSS_R-r
            if h==.0071: z=h-.63*depth
            elif h==.0127: z=h+.65*depth
            else:
                r=.00932 if h==.00519 else .00991
                z=h
            ring.append(p+Y*z+e*r)
        rings.append(ring)
    # The newer plug has a nearly flat face and three raised strokes.
    # The old one has a deeper recess and the centre mark from the lathe.
    worn=roll==PLUG_ROLL[1]
    seat=.01378 if worn else .0142
    mats=['steel',mat,mat,'bright']
    land=[(.01454,.00949,'rim'),(.01469,.00903,'bright')]
    if worn:
        land+=[(.01469,.00823,'nickel'),(.01453,.00798,'bright'),
               (seat+.00011,.00751,'steel'),(seat,.00725,'aged'),
               (seat,.00698,mat),(seat,.00191,mat),(seat,.00162,mat),
               (seat+.00012,.00135,'bright'),(seat-.00033,.00071,'steel')]
    else:
        land+=[(.01469,.00888,'tube'),(.01455,.00820,'rim'),
               (seat+.00005,.00807,'steel'),(seat,.00790,'bright'),
               (seat,.00766,mat)]
    for h,r,m in land:
        rings.append([p+h*Y+r*e for _,_,e,_ in arr])
        mats.append(m)
    part.loft(rings,mat,mats=mats)
    # Worn radial grade strokes coined into the forging.
    for j in range(0 if worn else 3):
        a=pi/6-roll+tau*j/3
        e=X*cos(a)+Z*sin(a)
        q=p+Y*(seat+.00021)+e*.00489
        part.plate(q,e,Y.cross(e),(.00384,.00112,.00063),'bright',.00053,.00028,3)
    if worn:
        # Spanner chatter over one of the old points.
        for i in range(4):
            a=2.05+i*.107
            e=X*cos(a)+Z*sin(a)
            part.plate(p+Y*.01467+e*.00864,e,Y.cross(e),(.00099,.00023,.0002),
                       'steel' if i%3 else 'bright',.00011,.000072,1)

def closure(part,p,i):
    # Circular spotface, copper crush seal only just visible under the plug.
    part.lathe(p,Y,[(-.002,.0206),(.0006,.0206),(.00135,.0198),
               (.00135,.0174,'nickel'),(.0008,.0168),(.0008,.008)],'rim',32)
    part.rod(p,Y,.0006,.0022,.0168,'slot',32,.00024)
    part.lathe(p,Y,[(.0019,.0154),(.0023,.016),(.0035,.016),
                      (.00385,.0156)],'washer',32)
    part.lathe(p,Y,[(.00365,.0138),(.004,.0143),(.0051,.0143),
                    (.0055,.0138)],'parker',28)
    if i==1:
        # Recessed bleed blank, dark socket just below the machined rim.
        part.lathe(p,Y,[(.0048,.0117),(.0055,.0128),(.006,.0129),
                   (.009,.0129),(.010,.0124),(.0106,.0117,'rim'),
                   (.0106,.0096),(.0103,.0091),(.0103,.0076,'steel'),
                   (.0099,.0071),(.0099,.0065,'slot'),(.007,.0065)],'nickel',32)
        socket(part,p+Y*.01035,.006,.00314,.27)
    else:
        plug_head(part,p,PLUG_ROLL[i+1],'nickel' if i else 'rim')
    if part.high:
        # Small peened circuit marks along the lower edge of the land.
        for j in range(2+i):
            part.plate(p+.00022*Y-.0245*V+(j-(1+i)*.5)*.0023*U,
                       U,V,(.001,.0045,.00035),'steel',.00045,.00015,2)

def lockwire(part,q):
    """Double twist from the drilled flats of adjacent plugs. Fold tail back."""
    p=q+.01056*Y
    p1=p-PORT_STEP*U
    def radial(a):
        return X*cos(a)+Z*sin(a)
    a,b=(pi/6-roll for roll in PLUG_ROLL)
    e,g=radial(a),radial(b)
    flat=BOSS_R*cos(pi/6)
    r=flat+LOCK_R
    n=86 if part.high else 28
    def seat(c,axis,sign):
        if part.high:
            # Relieved exit at the drill. Wire dives below the dark lip.
            part.lathe(c,axis*sign,[(flat-.00035,.00142),(flat+.00007,.00134,'rim'),
                       (flat+.00015,.00112,'slot'),(flat+.00018,.00088)],'slot',18)
    for c,axis in ((p1,e),(p,g)):
        for sign in (-1,1): seat(c,axis,sign)
    def bent_around(c,alpha,at,step):
        # Follow the flats. Round over the points a little more loosely.
        pts=[]
        for t in np.linspace(at,at+step*pi,32 if part.high else 14):
            angle=(t-alpha+pi/6)%(pi/3)-pi/6
            length=min(r/cos(angle),BOSS_R+.00053)
            pts.append(c+radial(t)*length+Y*(.00048*sin(3*(t-at))))
        return pts
    start=p1+(r+.00034)*e+e.cross(Y)*(-.00154)
    finish=p-(r+.00042)*g+g.cross(Y)*.00162
    side=(finish-start).normalized().cross(Y)
    rad=LOCK_R*1.055
    for k in range(2):
        way=[p1-e*.0092]
        if k:
            way+=bent_around(p1,a,a+pi,-1)
        else:
            way+=[p1+e*r]
        for j in range(n+1):
            u=j/n
            turn=tau*6*u+k*pi
            way.append(start.lerp(finish,u)+Y*(.00049*sin(u*pi))+
                       rad*(side*cos(turn)+Y*sin(turn)))
        if k: way+=bent_around(p,b,b+pi,1)
        else: way+=[p-.01057*g,p+.01059*g]
        # Dress the cut end against the shoulder of the second washer.
        for j in range(43 if part.high else 17):
            h=j/(42 if part.high else 16)
            t=pi*k-tau*3.12*h
            normal=radial(b+.095+1.24*h)
            distance=.01185+.0033*sin(h*pi)
            way.append(p+normal*(distance+rad*sin(t))+
                       Y*(.00026+rad*cos(t)-.00548*h**2))
        part.pipe(way,LOCK_R,'wire' if not k else 'bright',9 if part.high else 7)

# The crosspin turns inside BOGIE's larger fixed inboard bearing.
# These two elbows are drilled through the housing, clear of the moving cap.
BEARING_R=.147

def pipe_mark(part,path,r,fraction,code,roll):
    """A short identification wrap follows a pipe even across a bend.
    Fold the cut edge over itself, with the paper showing through worn ink."""
    if not part.high: return
    path=[Vector(p) for p in path]
    d=np.asarray(path)
    arc=np.insert(np.cumsum(np.linalg.norm(np.diff(d,axis=0),axis=1)),0,0.)
    station=fraction*arc[-1]
    def point(s):
        j=max(0,min(len(path)-2,int(np.searchsorted(arc,s))-1))
        return path[j].lerp(path[j+1],(s-arc[j])/(arc[j+1]-arc[j]))
    axis=(point(station+.004)-point(station-.004)).normalized()
    u,v,_=span(axis)
    # Vary the slip angle of each turn. Lift slightly at the cut end.
    masks=('oxide_ink','buff','blue_ink')
    mark=masks[code]
    rings=[]
    ends=[(-7.1,-.24,'edge'),(-6.8,.24,'edge'),(-6.4,.46,mark),
          (-4.,.46,'buff'),(-2.3,.47,mark),(3.6,.47,'inked'),
          (5.1,.46,mark),(6.3,.45,'edge'),(6.8,.23,'edge'),(7.0,-.24,'edge')]
    for l,h,_ in ends:
        ring=[]
        for j in range(22):
            t=tau*j/22
            overlap=max(0.,cos(t-roll))**18
            z=.001*(l*(1. if code else .86)+1.55*sin(t+roll)+.21*sin(4*t))
            p=point(station+z)
            a=(point(station+z+.003)-point(station+z-.003)).normalized()
            e=u*cos(t)+v*sin(t)
            e=(e-a*e.dot(a)).normalized()
            ring.append(p+e*(r+.001*(h+.37*overlap+.054*sin(t*7+l))))
        rings.append(ring)
    part.loft(rings,'edge',False,mats=[row[2] for row in ends])

def feed_nut(part,p,axis,z0,z1,r,roll,finish):
    """Round the wrench lands into the turned face at each end."""
    if not part.high:
        part.lathe(p,axis,[(z0,.86*r),(z0+.001,r),(z1-.001,r),
                         (z1,.86*r)],finish,6,roll)
        return
    radial=list(rolled_hex(axis,roll,r,.00091))
    rings=[]
    for h,bevel in ((z0,.8),(z0+.00042,.846),(z0+.00187,0.),
                    (z1-.00185,0.),(z1-.00051,.846),(z1,.8)):
        ring=[]
        for _,_,e,v in radial:
            offset=(r-v)*(.66 if h>=(z0+z1)*.5 else -.66) if not bevel else 0.
            ring.append(p+axis*(h+offset)+e*(r*bevel if bevel else v))
        rings.append(ring)
    part.loft(rings,finish,mats=['steel','rim',finish,'rim','aged'])

def pin_seat(part,b,roll):
    """Through boss from the 252 mm pin to the outer bearing. The
    counterbore lands on the curved face and stands proud along the feed."""
    n=28 if part.high else 12
    rings=[]
    part.rod(b,Z,-.032,.003,.0121,'cast',18)
    for h,r,follow in [(-.005,.0198,1.),(.0015,.0198,1.),(.0038,.0185,.90),
                       (.012,.0163,.33),(.015,.0163,0),(.0159,.0153,0)]:
        ring=[]
        for j in range(n):
            t=tau*j/n
            loc=b+r*(X*cos(t)+Y*sin(t))
            # Take up the relieved back edge and the turned-off front arc.
            rad=BEARING_R-min(.004,max(.195-loc.y,0)*.302+max(loc.y-.202,0)*.43)
            dz=math.sqrt(rad**2-loc.x**2)-b.z
            ring.append(loc+Z*(h+follow*dz))
        rings.append(ring)
    part.loft(rings,'cast',mats=['steel','parker','cast','cast','rim'])
    part.lathe(b,Z,[(.0155,.0144),(.0165,.0156),(.0182,.0156),(.019,.0141)],
               'rim',24)
    part.rod(b,Z,.0185,.0206,.0131,'washer',20,.00046)
    feed_nut(part,b,Z,.020,.032,.0141,roll,'nickel')
    part.lathe(b,Z,[(.031,.0103),(.032,.0116),(.0337,.0116,'steel'),
                    (.0341,.01092,'rim'),(.0357,.0115),(.0364,.0101)],'bandmetal',20)

def short_feeds(part):
    """Two hand-formed runs into the stationary side of the bearing.
    BOGIE owns the other side. Both ends remain coaxial with their seats."""
    q=face_origin(part.side)
    for k in FEEDS:
        a=q+(-.026+.052*k)*U-.025*Y-.033*V
        bx=.020+.054*k
        b=Vector((bx,.192,math.sqrt(BEARING_R**2-bx**2)))
        lo=b+Z*.036
        hi=a-V*.030
        h1=lo+Z*(.051-.016*k)
        h2=hi-V*(.052+.011*k)
        path=[b+.030*Z]
        for t in np.linspace(0,1,23 if part.high else 9):
            bow=16*t*t*(1-t)**2
            offset=Y*(.006+k*.012)+X*(-.0045 if not k else .0048)
            path.append((1-t)**3*lo+3*t*(1-t)**2*h1+3*t*t*(1-t)*h2+t**3*hi+bow*offset)
        path.append(a-.021*V)
        part.pipe(path,.0097,'graphite' if not k else 'cast',20)
        pipe_mark(part,path,.0097,.47 if k==0 else .645,k,.93 if k else -.84)
        part.lathe(a,-V,[(-.009,.0163),(.002,.0163),(.003,.0153),
                  (.004,.0124),(.006,.0124)],'cast',24)
        part.rod(a,-V,.004,.007,.0143,'washer',20,.0006)
        feed_nut(part,a,-V,.006,.0184,.0149,.32+k*.63,'aged' if k else 'nickel')
        part.lathe(a,-V,[(.017,.0108),(.0201,.0108,'rim'),(.021,.0125),
                  (.022,.0125,'steel'),(.023,.01212),(.0236,.0125),
                  (.029,.01252,'rim'),(.030,.0125),(.031,.0116)],'parker',20)
        pin_seat(part,b,.22+.43*k)

def hex_nut(part,p,d,roll,r,scar,rng,groove=False):
    """Turned bevel through milled flats, rolled corners and wrench damage."""
    u,v,d=span(d)
    if not part.high:
        part.lathe(p,d,[(.008,.835*r),(.010,r),(.026,r),(.028,.835*r)],'nickel',6,roll)
        return
    front=Y-.46*X
    near=max(range(6),key=lambda j:(u*cos(roll+tau*j/6)+v*sin(roll+tau*j/6)).dot(front))
    radial=list(rolled_hex(d,roll,r,.00106))
    mid=sorted(rng.uniform(.0125,.024) for _ in range(2))
    rings=[]
    # A turned identification groove on the narrow upper coupling. It
    # runs deeper over the six high points and just grazes the flats.
    relief=[.01994,.02021,.02061,.02092,.02128,.02155] if groove else []
    for h in [.008,.00845,.0105,*(mid if scar else relief),.0255,.02755,.028]:
        ring=[]
        for j,corner,e,r0 in radial:
            outer=r0
            z=h
            if h==.008 or h==.028: outer=r*.807
            elif h==.00845 or h==.02755: outer=r*.844
            elif h in (.0105,.0255):
                z+=(-1 if h==.0105 else 1)*(r-r0)*.74
            elif groove and h in relief[1:-1]:
                outer=min(r0,r*(.954 if h in (relief[1],relief[-2]) else .883))
            if scar and j==near and corner and h in mid:
                outer-=rng.uniform(.00041,.00083)
            ring.append(p+d*z+e*outer)
        rings.append(ring)
    begin=len(part.f)
    if groove:
        part.loft(rings,'aged',mats=['rim','bright','aged','rim','bright',
                  'steel','nickel','rim','aged','bright','rim'])
    else:
        coat='aged' if scar and d.z<0 else 'nickel'
        part.loft(rings,coat,mats=(['rim','bright',coat,coat,coat,'bright','rim']
                                if scar else ['rim','bright',coat,'bright','rim']))
    if scar:
        # Exposed silver at the rubbed high point, streaks in the adjacent flat.
        j=near*8
        for row in (2,3):
            for delta in (1,2,3):
                part.mi[begin+1+row*48+j+delta]=part.slots.index('bright')
        axis=roll+near*tau/6
        hand=1 if (v*cos(axis)-u*sin(axis)).dot(front)>0 else -1
        a=axis+hand*pi/6
        normal=u*cos(a)+v*sin(a)
        tangent=d.cross(normal)*hand
        centre=p+d*.0178+normal*(.8660254*r+.000062)
        # Broken tracks from the jaw, wide at the corner and running out
        # into hairlines. Carry a slight burr along one side of each groove.
        for j in range(9):
            f=centre+tangent*r*rng.uniform(-.326,-.092)+d*rng.uniform(-.005,.005)
            axis=(tangent+d*rng.uniform(-.325,.21)).normalized()
            cross=normal.cross(axis)
            length=rng.uniform(.002,.0073)
            width=rng.uniform(.00023,.00054)
            cuts=[]
            for h in range(9):
                s=h/8.
                depth=.000033*sin(31*s+j)
                taper=(.07+sin(s*pi)**.53*(1.23-.71*s))*(.9+.23*cos(h*1.69+2*j))
                q=f+(s-.5)*axis*length+cross*depth
                cuts.append([q+cross*width*taper*x+normal*y for x,y in
                    [(-.69,-.00019),(.60,-.00019),(.59,.000043),(.0,.000024),
                     (-.43,.000117+depth),(-.68,.000014)]])
            part.loft(cuts,'bright' if j%3 else 'steel')

def thread(part,p,d,r,roll):
    """Three visible crests where the crimp stem meets the union nut."""
    part.rod(p,d,.027,.0352,r,'steel',20)
    if not part.high: return
    u,v,d=span(d)
    path=[]
    for j in range(81):
        t=tau*3.6*j/80+roll
        path.append(p+(r-.000075)*(u*cos(t)+v*sin(t))+d*(.027+j*.0083/80))
    part.pipe(path,.00068,'rim',6)

def witness(part,p,d,roll,r):
    """Cracked inspection lacquer on the oldest flare. The stroke skips
    over the corner and resumes on the fixed shoulder."""
    u,v,d=span(d)
    normals=[u*cos(a)+v*sin(a) for a in (roll+pi/6+j*pi/3 for j in range(6))]
    e=max(normals,key=lambda w: w.y-.53*w.x)
    across=d.cross(e)
    rng=random.Random(CRIMP_SEED+1)
    face=r*cos(pi/6)
    def stroke(points,half):
        rings=[]
        for h,radial,k in points:
            x=h*.001
            q=p+x*d+e*radial+across*(.0031-.12*x+rng.uniform(-.00024,.00023))
            w=half*k*.001
            h=rng.uniform(.00018,.00043)
            rings.append([q+across*s*w+e*y for s,y in
              ((-1.,-.00038),(1.,-.00038),(.88,.00011),(.24,h),(-.75,h*.83))])
        part.loft(rings,'witness')
    stroke([(9.7,face,.48),(10.4,face,.81),(11.2,face,1.),(12.5,face,1.12),
            (13.4,face,.98),(14.5,face,.73),(15.4,face,.89),(16.6,face,.53),
            (17.8,face,.15)],1.46)
    stroke([(18.3,face,.17),(19.,face,.38),(19.8,face,.05)],1.04)
    stroke([(-3.4,.01927,.28),(-3.,.0192,.71),(-1.38,.01869,1.),
            (.32,.01645,.96),(1.1,.01611,.87),(2.4,.01613,.52),
            (3.1,.01612,.61),(3.52,.01591,.35)],1.43)
    stroke([(3.98,.01754,.34),(4.7,.01763,1.),(5.23,.01768,.94),
            (5.62,.01761,.62)],1.35)

def repair_swage():
    """The replacement has a pair of short press lands and a rolled exit.
    The anodising is scuffed through at the high points of the die."""
    m='blue'
    return [(.036,.00142,0,m),(.0366,.00351,0,'bright'),(.0374,.00438,0,m),
            (.0382,.00460,0,m),(.0408,.00460,0,'blue_edge'),(.0414,.00444,0,m),
            (.0423,.00388,0,'steel'),(.0432,.00388,0,m),
            (.0438,.00455,0,'blue_edge'),(.0444,.00461,0,m),
            (.045,.00459,.05,m),(.0464,.00436,.97,m),
            (.0527,.00425,1,m),(.0537,.00453,.14,m),(.0544,.00456,0,'blue_edge'),
            (.0551,.00453,0,m),(.0563,.00453,0,m),(.0574,.00436,.92,m),
            (.0647,.00429,1,m),(.0655,.00438,.77,m),(.0668,.00464,0,'blue_edge'),
            (.0674,.00465,0,m),(.0683,.00462,0,m),(.0691,.00414,0,'steel'),
            (.0698,.00414,0,m),(.0704,.00469,0,m),(.0725,.0047,0,m),
            (.0736,.00454,0,'blue_edge'),(.0744,.00397,0,'rim'),(.075,.00286,0,m)]

def die_scars(part,p,d,u,v,profile,hose_r):
    """Slivers along two beaten lips of the blue sleeve. Follow the rolled
    edge down its slope. The unbroken blue between them matters more."""
    rng=random.Random(CRIMP_SEED)
    phi=math.atan2(v.y-.53*v.x,u.y-.53*u.x)
    for k,offset in ((4,.26),(8,-.19),(14,.13),(27,-.51)):
        a,r0=profile[k][:2]
        b,r1=profile[k+1][:2]
        for j in range(4):
            first=phi+offset+rng.uniform(-.16,.14)
            length=rng.uniform(.025,.205)
            width=rng.uniform(.32,1.12)
            ribs=[]
            for t in (0,.18,.37,.56,.71,.93,1.):
                q=first+length*t
                e=u*cos(q)+v*sin(q)
                w=rng.uniform(.7,1)*width*sin(t*pi)**.55+.02
                rr=rng.uniform(.000048,.000108)
                ring=[]
                for f,rise in ((0,-.00016),(w,-.00016),(w,rr),(0,rr)):
                    ring.append(p+d*(a+(b-a)*f)+e*(hose_r+r0+(r1-r0)*f+rise))
                ribs.append(ring)
            part.loft(ribs,'rim' if j%2 else 'bright')

def swage(part,p,d,r,metal,angle,pinch):
    """Each die leaves a shallow flat and the stock rises between bites."""
    u,v,d=span(d)
    dies=8
    if part.high:
        # h, offset from hose OD, depth of each die bite, finish to next ring
        data=[(.036,.00105,0,metal),(.0368,.00282,0,'rim'),
              (.038,.00393,0,metal),(.039,.00419,0,metal),
              (.0421,.00419,0,metal),(.04252,.00374,0,'steel'),
              (.04325,.00374,0,metal),(.04367,.00419,0,metal),
              (.047,.00419,0,metal),(.0482,.00419,.94,metal),
              (.061,.00414,1.,metal),(.066,.00418,.95,metal),
              (.0673,.00418,0,metal),(.0682,.00418,0,'steel'),
              (.06878,.00354,0,metal),(.0697,.00354,0,metal),
              (.0702,.00415,0,metal),(.0735,.00413,0,metal),
              (.0742,.00392,0,'rim'),(.075,.0028,0,metal)]
        n=48
        if metal=='blue':
            data=repair_swage()
            n,dies=60,6
            die_scars(part,p,d,u,v,data,r)
        elif pinch:
            # Older long socket. Worn shallow grooves are left by the rollers
            # right up at the foot, the hose end still has its original bead.
            data=[(.036,.00142,0,metal),(.0376,.0034,0,metal),(.0384,.00386,0,'rim'),
                  (.0391,.00399,0,metal),(.0404,.00399,0,metal),(.041,.00356,0,'steel'),
                  (.0418,.00356,0,metal),(.0424,.00405,0,'rim'),
                  (.0431,.00405,0,metal),(.0437,.00364,0,'steel'),
                  (.0444,.00364,0,metal),(.045,.00408,0,metal),
                  (.0468,.004,.9,metal),(.0641,.00387,1.,metal),
                  (.0657,.00405,.77,metal),(.0674,.00434,0,'rim'),
                  (.0682,.00451,0,metal),(.0701,.00451,0,metal),
                  (.0706,.00417,0,'steel'),(.0712,.00417,0,'rim'),
                  (.0719,.00458,0,metal),(.074,.00453,0,'rim'),(.075,.00294,0,metal)]
    else:
        data=[(.036,.002,0,metal),(.038,.004,0,metal),(.046,.004,0,metal),
              (.047,.003,0,metal),(.067,.003,0,metal),(.068,.004,0,metal),
              (.073,.004,0,metal),(.075,.0029,0,metal)]
        n=16
    rings=[]
    for h,inc,die,_ in data:
        ring=[]
        for j in range(n):
            theta=angle+j*tau/n
            e=u*cos(theta)+v*sin(theta)
            # Unequal flats, with the displaced lip surviving in the die gaps.
            bite=(.00076-.00054*cos(dies*(theta-angle))+.00009*sin(theta*3+.4))*die
            squeeze=.00075*min(1,max(0,(h-.065)*100))*sin(theta+.3)**4 if pinch else 0.
            ring.append(p+h*d+(r+inc-bite-squeeze)*e)
        rings.append(ring)
    part.loft(rings,metal,mats=[row[-1] for row in data])
    part.lathe(p,d,[(.074,r+.0016),(.0755,r+.0018),(.076,r+.0018),
                    (.0766,r+.0012),(.0792,r+.0012),(.0813,r+.0008),(.083,r-.00092)],
               'liner',24)

def tab_lock(part,p,d,r,roll):
    """A thin keeper bent up against one flat of the forward coupling.
    Its other ear turns back behind the shoulder into the bridge."""
    u,v,d=span(d)
    normals=[u*cos(a)+v*sin(a) for a in (roll+pi/6+j*pi/3 for j in range(6))]
    face=max(normals,key=lambda w:w.y-.21*w.x)
    tangent=d.cross(face)
    h=r*cos(pi/6)
    part.lathe(p,d,[(.00697,h-.001),(.00714,h+.00011),(.0078,h+.00011),
                    (.00812,h-.00042)],'tube',36)
    def ear(e,profile):
        rings=[]
        a=d.cross(e)
        for z,rad,tx,ty,w,skew in profile:
            c=p+d*z+rad*e+skew*a
            out=ty*e+tx*d
            rings.append([c+out*(.00046*t)-a*(l*w) for t,l in
                          ((-1.,-.94),(-.64,-1.),(.7,-1.),(1.,-.96),
                           (1.,.96),(.5,1.),(-.86,1.),(-1.,.94))])
        part.loft(rings,'rim',mats=['tube','bright','bright','tube']+
                  ['rim']*(len(profile)-6)+['bright'])
    ear(face,[(.00755,h-.0026,1,0,.005,0),(.00755,h-.00076,1,0,.005,0),
              (.00771,h+.00011,.79,-.6,.005,-.00006),
              (.0082,h+.00053,.24,-.96,.00495,-.00009),
              (.00895,h+.00058,0,-1,.0049,-.00011),
              (.0129,h+.00048,0,-1,.00485,-.00044),
              (.0156,h+.00054,.15,-1,.0045,-.0006),
              (.01664,h+.00081,.39,-.9,.00376,-.00072),
              (.01725,h+.00124,.67,-.75,.00294,-.0006)])
    ear(-face,[(.00746,h-.002,1,0,.004,0),(.00746,h+.00034,1,0,.004,0),
               (.00724,h+.00111,.62,.78,.004,0),(.0066,h+.00155,0,1,.004,0),
               (-.004,h+.00155,0,1,.0038,0),(-.006,h+.00155,0,1,.00276,0)])
    # Two narrow scores where the tab was dressed down.
    for j in range(2):
        c=p+d*(.0126+.00115*j)+face*(h+.00093)-tangent*(.00042+j*.00036)
        a=(tangent+d*(.136-.032*j)).normalized()
        part.plate(c,a,face.cross(a),(.0062-.00179*j,.0004,.00012),
                   'bright' if j else 'steel',.000135,.000056,2)

def terminal(part,i,upper,rng):
    """From sealing ring through wrench flats to crimp and strain relief."""
    a,da,b,db=seats(part.side,i)
    p,d=(a,da) if upper else (b,db)
    r=HOSE_R[i+1]
    start=len(part.v)
    blue=part.high and i==0 and not upper
    metal='blue' if blue else ('nickel','gunmetal' if upper else 'parker','steel' if upper else 'aged')[i+1]
    scar=part.high and i==(1 if upper else -1)
    angle=rng.uniform(0,tau)
    if upper and i==0: angle-=.332
    part.lathe(p,d,[(-.0165,r+.0022),(-.015,r+.004),(-.010,r+.004),
                   (-.009,r+.00335),(-.008,r+.00335),(-.007,r+.0042),
                   (.003,r+.0042),(.004,r+.0034)],'steel',24)
    grooved=part.high and upper and i==0
    part.rod(p,d,.0035,.0062,r+.005,'bandmetal' if grooved else 'washer',24,.0005)
    part.rod(p,d,.0057,.0098,r+.0013,'slot',24)
    hex_nut(part,p,d,angle,r+.00725,scar,rng,groove=grooved)
    if part.high and upper and i==-1:
        tab_lock(part,p,d,r+.00725,angle)
    if part.high and i==1 and not upper:
        witness(part,p,d,angle,r+.00725)
    thread(part,p,d,r-.0014,angle)
    part.lathe(p,d,[(.0328,r-.0013),(.0336,r+.0017),(.0352,r+.0017),
                    (.0356,r+.0012),(.037,r+.0002)],'washer',24)
    swage(part,p,d,r,metal,5.77 if blue else angle,(i==1))
    if part.high:
        amount=(.72,.56,.97)[i+1] if upper else (.93,.37,.82)[i+1]
        part.seats.append((start,len(part.v),p,d,amount))

# ----- Moving skins ----------------------------------------------------------
def _unit(a):
    return a/np.linalg.norm(a,axis=-1,keepdims=True)

def bake(ob,frames,traj,skin,sign,loose):
    """Store deformations as a small set of modes. Pivot on the worst
    residual on the centreline or tube frame. Convert each mode to a mesh
    just once. The file only needs shape keys and linear F-curves.
    """
    def mesh(data):
        xy=skin(data)
        xy[:,:,1]*=sign
        return xy.ravel()
    ob.shape_key_add(name=TAG+'Free',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=ob.name+'_Flex'
    scale=np.array([1.,.016,.016])[None,:,None,None]
    coords=mesh(traj[:1])
    err=((traj-traj[:1])*scale).reshape(len(frames),-1)
    for j in range(MODE_LIMIT):
        amp=np.abs(err)
        f,k=divmod(int(amp.argmax()),amp.shape[1])
        if amp[f,k]<MODE_TOLERANCE: break
        shape=err[f].copy()
        w=err[:,k]/err[f,k]
        key=ob.shape_key_add(name=TAG+'Mode%02d'%j,from_mix=False)
        key.slider_min=-1.
        delta=mesh(shape.reshape(traj[:1].shape)/scale)
        key.data.foreach_set('co',np.asarray(coords+delta,dtype=np.float32))
        base._keys(keys,key.path_from_id('value'),0,zip(frames,w),absolute=False)
        err-=w[:,None]*shape[None,:]
    # Two tufts have lost their lower lock stitch. Only their very tips
    # shiver in the airflow. The roots move with the sleeve modes above.
    for k,ends in enumerate(loose):
        delta=np.zeros_like(coords).reshape(-1,3)
        for j,(start,count) in enumerate(ends):
            s=np.linspace(0.,1.,count//5).repeat(5)
            delta[start:start+count]=np.outer(s**1.6,[.00034,sign*.00065,
                                                      (.00139-.00024*j)*(1 if k else -1)])
        key=ob.shape_key_add(name=TAG+'Fray%02d'%k,from_mix=False)
        key.slider_min=-1.
        key.data.foreach_set('co',np.asarray(coords+delta.ravel(),dtype=np.float32))
        w=.62*np.sin((1.84+.21*k)*frames+k)+.32*np.sin(1.17*frames-1.12*k)
        base._keys(keys,key.path_from_id('value'),0,zip(frames,w),absolute=False)
    base.sync(keys)

def stock_length(side,i):
    return STOCK[i+1]+(PORT_ALLOWANCE if side=='P' else 0.)

def stations(side,i):
    """Millimetre folds are concentrated at sewn hems and tape edges.
    Return fractional arc, thickness, material from here, axial skew code.
    """
    length=stock_length(side,i)
    h=.001/length
    mat=('rubber' if side=='S' else 'rubber2','braid','rubber2')[i+1]
    rows=[(s,0,mat,0) for s in np.linspace(0,1,121 if side=='S' else 55)]
    if side=='S' and i:
        # A small bead of rubber squeezed out of the ferrule mouth.
        rows=[k for k in rows if h*12.<k[0]<1-h*12.]
        for d,r in [(0,-.96),(.95,-.15),(1.8,.16),(3.15,.37),(4.7,.31),(7.8,.085),(11,0.)]:
            rows.append((d*h,r*.001,mat,0))
            rows.append((1-d*h,r*.0008,mat,0))
    band=BAND_DISTANCES[side].get(i)
    if band is not None:
        # Clear the furthest corner of the tilted tape on both sides.
        rows=[k for k in rows if abs(k[0]-band)>h*9.]
        for d,r,m in [(-5.2,-.08,mat),(-4.6,-.06,'id'),(-4.2,.48,'id'),
                      (-3.7,.54,'id'),(-2.38,.49,'ink'),(-1.10,.53,'id'),
                      (2.6,.56,'id'),(3.9,.50,'id'),(4.3,.42,'id'),
                      (4.75,-.08,mat),(5.4,-.04,mat)]:
            rows.append((band+d*h,r*.001,m,1))
    if i==1:
        a,b=SPLIT_GUARD
        rows=[k for k in rows if not a-h*7<k[0]<b+h*7]
        for s in np.linspace(a+8.6*h,b-8.6*h,GUARD_STEPS if side=='S' else 22):
            rows.append((s,.00148,'guard',2))
        # The sleeve hems are turned and bound over a compressed patch.
        for mid,sign in ((a,1),(b,-1)):
            prof=[(-3.4,-.04,mat),(-2.1,-.20,'hem'),(-1.6,1.1,'hem'),
                  (-1.1,1.81,'hem'),(-.43,2.08,'hem'),(.34,2.12,'hem'),
                  (1.0,1.89,'hem'),(1.55,1.9,'hem'),(2.0,2.17,'hem'),
                  (3.1,2.05,'hem'),(4.1,1.64,'hem'),(4.7,1.5,'guard'),
                  (7,1.5,'guard')]
            for j,(d,r,m) in enumerate(prof):
                if sign<0: m=prof[max(0,j-1)][2]
                rows.append((mid+sign*d*h,.001*r,m,2))
    return sorted(rows)

def hose_sections(side,i,rows,m):
    """Cut tube, slightly oval at the crimp and beneath the abrasion guard.
    Tape has its own bias, its last turn overlaps for about 40 degrees.
    """
    length=stock_length(side,i)
    r=HOSE_R[i+1]
    t=np.arange(m)[None,:]*tau/m-pi
    circle=np.cos(t)
    s=np.array([a for a,_,_,_ in rows])[:,None]
    wall=np.array([r0 for _,r0,_,_ in rows])[:,None]
    marking=np.array([kind for *_,kind in rows])[:,None]
    shift=(.0029*np.sin(t+.7)+.00022*np.cos(4*t))*(1 if i==0 else -1) if side=='S' else np.zeros_like(t)
    shift=np.where(marking==1,shift,0)
    turn=.00096*np.sin(2*t+15*s)+.0015*np.cos(t+18*s)
    shift+=np.where(marking==2,turn,0)
    s=s+shift/length
    flat=np.exp(-s*23)+np.exp((s-1)*23)
    base_r=r*(1-.089*flat*circle**6+.008*np.sin(21*s+4*t)+.004*np.sin(49*s-3*t))
    fold=np.maximum(0,np.cos(t+.72))**16
    wall=wall+np.where(marking==1,fold*wall*.72,0)
    if i==1:
        # The old cover has taken a set on the short side of the elbow.
        # Bias each tuck a little differently across the warp. Fade them
        # under the longitudinal seam and the two folded end bindings.
        bunch=np.zeros_like(s)
        for x,width,height,skew in ((.391,.007,.48, .008),(.434,.004,.51,-.012),
                (.479,.006,.69,-.006),(.501,.004,.92,.005),(.543,.007,.87,.016),
                (.567,.005,.59,.008),(.592,.004,.32,-.010),(.625,.006,.47,-.013)):
            a=(s-x+skew*np.cos(t)+.0019*np.sin(t*3+21*s))/width
            bunch+=height*(np.exp(-a*a)-.42*np.exp(-1.8*(a-1.22)**2))
        # The bias cover has more cloth on the inside of the turn.
        # Tucks fade to zero under the seam, with shorter gathers nearer
        # the lower binding. The exposed back stays stretched.
        crease=np.maximum(-np.sin(t-.04),0)**2
        seam_clearance=np.clip((-t-.57)/.38,0.,1.)
        bunch*=1.57*crease*seam_clearance
        wall+=np.where(marking==2,.001*bunch+.00017*np.sin(97*s+t*3)
                       +.00011*np.sin(178*s-t*2)+.00008*np.sin(365*s+7*t),0.)
    flat_guard=np.maximum(np.sin(t-.58),0)**8
    radius=base_r+wall-.00072*flat_guard*np.exp(-((s-.48)/.143)**2)*(i==1)
    # Highest wear lies on the exposed outer radius. This attribute follows
    # deformation, unlike a field evaluated in object or world coordinates.
    centre=(.575,.459,.526)[i+1]
    angle=(-.64,-.51,-.83)[i+1]
    wear=np.exp(-((s-centre)/.106)**2-((t-angle+np.sin(s*27)*.18)/.59)**2)
    wear+=.56*np.exp(-((s-centre+.048)/.087)**2-((t-angle+.54)/.14)**2)
    if i==1:
        # Dirty burnished shoulders where the old binding once sat.
        for stop,sign in zip(SPLIT_GUARD,(-1,1)):
            wear+=.77*np.exp(-((s-stop-.016*sign+.004*np.cos(t))/.013)**2
                             -((t+.4*sign)/1.05)**2)*(marking==0)
    if side=='S':
        # A slightly ragged edge to each polished flat.
        wear*=1.+.17*np.sin(173*s+4*t+.91*i)+.22*np.cos(17*t-112*s)
    wear=np.minimum(1,wear)
    return s,t,radius-.00021*wear,wear

# Small repairs and stitching are modelled in straight stock coordinates
# (arc length, inboard, cross). They use the very same deformation as the skin.
def polar(arc,angle,r):
    return Vector((arc,r*cos(angle),r*sin(angle)))

def hem_detail(part,length,r):
    """Fold of the aft line's removable chafe sleeve and short lock stitches."""
    rng=random.Random(BINDING_SEED)
    a,b=(q*length for q in SPLIT_GUARD)
    def theta(s): return -.35+.147*sin(s*18.7)+.065*sin(s*71)+.029*cos(s*177)
    def seam(s,g,h):
        return polar(s,theta(s)+g/(r+.00155),r+.00149+h)
    rings=[]
    for j in range(69):
        s=(a+.0048)+(b-a-.0096)*j/68
        wiggle=.00016*sin(s*204)
        ring=[seam(s,g*.001+wiggle,h*.001+wiggle*.4) for g,h in
               [(-2.6,-.72),(-2.5,.41),(-2.1,.89),(-1.66,.97),(-1.28,.72),
                (-.79,.59),(1.35,.67),(2.14,.46),(2.4,-.72)]]
        rings.append(ring)
    part.loft(rings,'hem')
    s=a+.0068
    while s < b-.0086:
        step=rng.uniform(.00424,.0058)
        way=[]
        seam_pos=(s-a)/(b-a)
        strain=math.exp(-((seam_pos-.548)/.11)**2)
        spread=.00092*(1+.24*sin(s*180.))
        if .46<seam_pos<.56:
            # Two low knots and several shorter, reversed hand stitches.
            # The original thread lies in the seam either side of this repair.
            step*=.83
            spread*=-1.53
        for j in range(7):
            t=j/6
            lift=.00129+.00016*sin(s*130.)+.00022*strain
            way.append(seam(s+t*step*.816,(2*t-1.)*spread,
                            -.00025+lift*sin(pi*t)**.55))
        part.pipe(way,.000375+.000081*strain,'fuzz' if spread<0 else 'stitch',6)
        s+=step
    for t in (.453,.556):
        h=a+t*(b-a)
        for k in range(2):
            way=[seam(h+.00081*k+.00023*sin(5*x),-.0026+.0052*x,
                      -.00014+.00149*sin(pi*x)**.57) for x in np.linspace(0,1,8)]
            part.pipe(way,.000435,'fuzz' if k else 'stitch',6)
    # Intermittent thread visible on the bound ends. Follow the same
    # skew as the edge of the sleeve all around its circumference.
    for edge,d in ((a,1),(b,-1)):
        for j in range(19):
            phase=tau*(j+.4)/19
            way=[]
            for u in (0.,.17,.5,.83,1.):
                t=phase+u*.24
                h=edge+d*(.00338+.0003*sin(3*t))
                h+=.00096*sin(2*t+15*h/length)+.0015*cos(t+18*h/length)
                way.append(polar(h,t,r+.00108+.00109*sin(pi*u)**.4))
            part.pipe(way,.00027,'stitch',5)
    # A few broken fibres, biased aft, worn into the yarn. No long loose tails.
    for centre,base_t in [(a,-.46),(b,-.13),(b,.66),(.521*length,-.56),
                          (.473*length,-.87),(.498*length,.78),(.516*length,.74)]:
        for j in range(FRAY_PER_PATCH):
            t=base_t+rng.uniform(-.32,.32)
            h=rng.uniform(.00068,.00228)
            w=rng.uniform(-.32,.42)
            root=centre+rng.uniform(-.003,.003)
            ds=rng.uniform(.0022,.0062)
            way=[polar(root+ds*u,t+w*u+.032*sin(u*6.9),
                       r+.00118+h*sin(u*2.22)+.00021*sin(u*8.)-.00194*max(0,1-u/.35)**2)
                 for u in (0,.24,.43,.61,.83,1.)]
            part.pipe(way,rng.uniform(.000112,.000238),'fuzz' if j%3 else 'stitch',5)

    # Untwisted ends of a few yarns on the windward sides of the hems.
    # Lift them just clear of the silhouette and comb them aft.
    for h,t,sign in ((a+.0017,.70,1),(b-.0015,1.21,-1)):
        ends=[]
        for j in range(2 if sign>0 else 3):
            way=[]
            for step in range(10):
                u=step/9
                x=h+sign*((.0047 if sign>0 else .0079)-.00083*j)*u
                ang=t+(.22-.14*j)*u+.057*sin(6.34*u+j*sign)+.1*j*sin(u*pi)
                lift=.00138+((.0032 if sign>0 else .0052)-.00092*j)*u+.00122*sin(pi*u)+.00027*sin(u*9.8+j)
                way.append(polar(x,ang,r+lift))
            start=len(part.v)
            part.pipe(way,.000212-.000025*j,'fuzz' if j else 'stitch',5)
            ends.append((start,len(part.v)-start))
        part.loose.append(ends)

def tape_lap(part,band,length,i,r):
    """Overlapped return of the ID tape with the cut end just lifting."""
    rings=[]
    sign=1 if i==0 else -1
    centre=-.42 if i==0 else .174
    for j in range(11):
        t=centre-.52+j*.073
        s=band*length+sign*(.0029*sin(t+.7)+.00022*cos(4*t))
        rise=.00074+.00047*(j/10)**8+.00011*cos(5*t)+.00026*cos(t+.72)**16
        rings.append([polar(s+l*.001,t,r+z) for l,z in
                      [(-4.14,-.00023),(4.09,-.00023),(4.09,rise),(-4.14,rise)]])
    part.loft(rings,'id')
    overlap=[]
    for j in range(9):
        t=centre-.52+j*.082
        s=band*length+sign*(.0029*sin(t+.7)+.00022*cos(4*t))
        rise=.00084+.0005*(j/8)**8+.00011*cos(5*t)+.00026*cos(t+.72)**16
        overlap.append([polar(s+l*.001,t,r+z) for l,z in
                      [(-2.40,0),(-1.15,0),(-1.15,rise),(-2.40,rise)]])
    part.loft(overlap,'ink')

def flexible(side,i,leg):
    part=Part(side)
    frames=np.arange(FIRST,LAST+1)
    n,m=SAMPLING[side]
    if part.high and i==1: m=GUARD_SIDES
    c=centres(side,i,frames,n)
    _,da,_,db=seats(side,i)
    tan=_unit(np.gradient(c,axis=1))
    tan[:,0]=da
    tan[:,-1]=-db
    u=_unit(np.array([0.,1.,0.])-tan*tan[:,:,1:2])
    v=np.cross(tan,u)
    rows=stations(side,i)
    s,t,radius,wear=hose_sections(side,i,rows,m)
    # Wind rings on the solved tube, interpolating along the physical
    # stock for the skewed binding tapes. Interpolation is linear in pose,
    # so it also works for each baked mode independently.
    length=stock_length(side,i)
    r=HOSE_R[i+1]
    stock=np.stack((s*length,radius*np.cos(t),radius*np.sin(t)),axis=-1)
    part.v=stock.reshape(-1,3).tolist()
    for j in range(len(rows)-1):
        for l in range(m):
            a,b=j*m+l,j*m+(l+1)%m
            uv=[(tau*r*(x/m-.5),length*s[y,x%m]) for x,y in
                ((l,j),(l+1,j),(l+1,j+1),(l,j+1))]
            part.face((a,b,b+m,a+m),rows[j][2],uv)
    if part.high:
        band=BAND_DISTANCES[side].get(i)
        if band is not None: tape_lap(part,band,length,i,r)
        if i==1: hem_detail(part,length,r)
    flat=np.asarray(part.v,dtype=float)
    j=flat[:,0]*n/length
    j0=np.minimum(j.astype(int),n-1)
    wt=(j-j0)[:,None]
    ty,tz=flat[:,1:2],flat[:,2:3]
    if len(part.uv)<len(part.f):
        uv=np.stack((np.arctan2(tz[:,0],ty[:,0])*r,flat[:,0]),axis=1)
        for vs in part.f[len(part.uv):]:
            part.uv.append(uv[list(vs)])
    def skin(data):
        cc,uu,vv=data.reshape(-1,3,n+1,3).transpose(1,0,2,3)
        def section(j):
            return cc[:,j]+uu[:,j]*ty+vv[:,j]*tz
        return ((1-wt)*section(j0)+wt*section(j0+1)).reshape(len(cc),-1,3)
    traj=np.stack((c,u,v),axis=1)
    part.v=skin(traj[:1])[0].tolist()
    ob=part.mount('Tail_%d'%(i+2),leg,sharp=0)
    attr=ob.data.attributes.new(TAG+'Rub','FLOAT','POINT')
    rubbed=np.zeros(len(part.v),dtype=np.float32)
    if part.high: rubbed[:wear.size]=wear.ravel()
    attr.data.foreach_set('value',rubbed)
    ob['free_length_m']=length
    ob['section_mm']=round(r*2000,1)
    bake(ob,frames,traj,skin,IN[side],part.loose)

# ----- Surfaces --------------------------------------------------------------
def colour(code):
    return shared._linear('#'+code)

class Surface:
    """Small node builder. Flex UVs are in metres (across, along)."""
    def __init__(self,name,flex):
        mat=self.mat=bpy.data.materials.new(TAG+name)
        mat.use_nodes=True
        self.nt=mat.node_tree
        self.bs=self.nt.nodes.get('Principled BSDF')
        self.level={}
        self.layers={}
        self.co=self.new('TexCoord',(),0).outputs['UV' if flex else 'Object']
        self.name=name

    def put(self,n,index,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.nt.links.new(value,n.inputs[index])
        else:
            n.inputs[index].default_value=value

    def new(self,kind,args=(),layer=None):
        n=self.nt.nodes.new('ShaderNode'+kind)
        if layer is None:
            prev=[self.level.get(t.node.name,-1) for t in args if isinstance(t,bpy.types.NodeSocket)]
            layer=1+max(prev,default=0)
        row=self.layers.get(layer,0)
        n.location=(layer*270,-312*row)
        self.level[n.name]=layer
        self.layers[layer]=row+1
        return n

    def math(self,op,a,b=0.):
        n=self.new('Math',(a,b))
        n.operation=op
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs[0]

    def add(self,a,b): return self.math('ADD',a,b)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)

    def mix(self,f,a,b):
        n=self.new('MixRGB',(f,a,b))
        for j,t in enumerate((f,a,b)): self.put(n,j,t)
        return n.outputs[0]

    def ramp(self,fac,low,high,x0=.33,x1=.67):
        n=self.new('ValToRGB',(fac,))
        for e,p,col in zip(n.color_ramp.elements,(x0,x1),(low,high)):
            e.position=p
            e.color=colour(col)
        self.put(n,0,fac)
        return n.outputs[0]

    def remap(self,a,lo,hi,p=0.,q=1.):
        n=self.new('MapRange',(a,))
        for j,t in enumerate((a,lo,hi,p,q)): self.put(n,j,t)
        return n.outputs[0]

    def noise(self,scale,detail=4.,coords=None):
        if coords is None: coords=self.co
        n=self.new('TexNoise',(coords,))
        self.put(n,'Vector',coords)
        self.put(n,'Scale',scale)
        self.put(n,'Detail',detail)
        self.put(n,'Roughness',.69)
        return n.outputs[0]

    def vec(self,op,a,b):
        n=self.new('VectorMath',(a,b))
        n.operation=op
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs[1 if op in ('DISTANCE','DOT_PRODUCT') else 0]

    def weave(self,x,y,pitch):
        """Cross two runs of yarn. Which one covers the other switches
        in the trough between each pair, so the ridges pass over and under."""
        a=self.mul(x,tau/pitch)
        b=self.mul(y,tau*.88/pitch)
        p=self.add(a,b)
        q=self.math('SUBTRACT',a,b)
        def odd(t):
            return self.math('SINE',self.add(pi*.25,self.mul(.5,t)))
        alt=self.remap(self.mul(odd(p),odd(q)),-.27,.27)
        def ridged(t):
            return self.add(self.math('SINE',t),self.mul(.22,self.math('COSINE',self.mul(3,t))))
        return self.mix(alt,ridged(p),ridged(q))

    def tracer(self,x,y,tooth,base_col):
        """Cracked buff tracer with a missing section on the forward line."""
        axis=self.add(.0015,self.mul(.00173,self.math('SINE',self.mul(17.,y))))
        dx=self.math('ABSOLUTE',self.math('SUBTRACT',x,axis))
        width=self.remap(dx,.00067,.00132,1.,0.)
        # The painted line survives longest on the two straight arms. The exposed
        # turn has scrubbed right through the tracer to polished rubber.
        edge=self.add(self.math('ABSOLUTE',self.add(y,-.278)),self.mul(.017,tooth))
        skip=self.remap(edge,.047,.051)
        coverage=self.remap(self.noise(72,2.6),.31,.61,.19,1.)
        wear=self.mul(coverage,self.remap(tooth,.367,.563,0.,.85))
        mask=self.mul(width,self.mul(skip,wear))
        return self.mix(mask,base_col,colour('CCB88F'))

    def vulcanised(self,x,y,base_col,rough,tooth,rub):
        """Two jackets. A faint impression of the winding tape survives
        on the return. Dust takes in the valleys, then rubs off in streaks.
        All patterns are in material coordinates, even in the bends."""
        tracer=self.name=='rubber'
        # The light wrapping left a little of the cloth in the surface.
        # The other line has a smoother extruded jacket with a parting rib.
        grain=self.noise(224.,3.)
        if tracer:
            offset=self.add(.0028,self.mul(.0014,self.math('SINE',self.mul(17.,y))))
            depth=self.math('ABSOLUTE',self.add(x,offset))
            impression=self.remap(depth,.00008,.00067,1.,0.)
            relief=self.mul(impression,.50)
            base_col=self.tracer(x,y,self.noise(470),base_col)
        else:
            drift=self.mul(.0028,self.noise(23.,2.))
            bias=self.add(self.mul(x,1./(tau*HOSE_R[2])),self.mul(self.add(y,drift),1./.0164))
            phase=self.math('FRACT',bias)
            impression=self.mul(self.remap(phase,.804,.951),self.remap(phase,.962,1.,1.,0.))
            impression=self.mul(impression,self.remap(grain,.335,.637,.14,1.14))
            relief=self.add(self.mul(impression,.47),self.mul(.14,self.weave(x,y,.00231)))
        # Grey wax bloom and more specular streaks where the hose rubs
        # neighbouring hardware during servicing and stowage.
        lengthwise=self.vec('MULTIPLY',self.co,(1,.115,1))
        smudge=self.noise(147,3.,coords=lengthwise)
        scratches=self.noise(810,2.,coords=lengthwise)
        bloom=self.remap(self.add(self.mul(.7,smudge),self.mul(.30,grain)),.395,.655,0.,.29 if tracer else .42)
        polish=self.mul(rub,self.remap(smudge,.297,.587,.35,1.))
        scuff=self.mul(polish,self.remap(scratches,.454,.72,0.,.98))
        col=self.mix(self.add(bloom,self.mul(.061 if tracer else .165,impression)),base_col,
                     colour('968E86' if tracer else '8C8679'))
        col=self.mix(self.mul(.69,polish),col,colour('55504A'))
        col=self.mix(scuff,col,colour('C4B49D'))
        gloss=self.add(rough,self.add(self.mul(.41,bloom),self.mul(-.166,polish)))
        self.put(self.bs,'Coat Weight',self.add(.105 if tracer else .024,self.mul(.29,polish)))
        self.put(self.bs,'Coat Roughness',self.add(.23,self.mul(-.10,polish)))
        self.put(self.bs,'Sheen Weight',self.add(.085,self.mul(.42,bloom)))
        self.put(self.bs,'Sheen Roughness',.36)
        tooth=self.add(self.add(self.mul(tooth,.49),relief),self.mul(scuff,-.52))
        return col,gloss,tooth

    def fabric(self,base_col,rough,tooth):
        sep=self.new('SeparateXYZ',(self.co,))
        self.put(sep,0,self.co)
        x,y=sep.outputs[0],sep.outputs[1]
        name=self.name
        rub=self.new('Attribute',(),0)
        rub.attribute_name=TAG+'Rub'
        if name in ('rubber','rubber2'):
            return self.vulcanised(x,y,base_col,rough,tooth,rub.outputs['Fac'])
        pitch={'guard':.00216,'braid':.00262,'hem':.00285}[name]
        # Unequal take-up of the textile over a bend disturbs its bias
        # without making the texture swim over the animated skin.
        thread_x=self.add(x,self.mul(.00056,self.noise(84.,2.5)))
        thread_y=self.add(y,self.mul(.00042,self.noise(62.,2.)))
        if name=='guard':
            # The cover is cut on the bias. Its coarse yarn bends over
            # the creases, distinct from the regular stainless braid.
            thread_x=self.add(thread_x,self.mul(.00163,self.noise(38.,1.6)))
            thread_y=self.mul(.78,self.add(thread_y,self.mul(.0014,self.noise(48.,2.1))))
        if name=='braid':
            # Drawn wire in paired carriers. Let individual wires catch
            # the light inside the broader over-and-under weave. Work in
            # the rest UVs, so the crossings travel with the rubber core.
            thread_x=self.add(thread_x,self.mul(.00084,self.noise(33.,2.)))
            thread_y=self.add(thread_y,self.mul(.00065,self.noise(28.,1.8)))
        h=self.weave(thread_x,thread_y,pitch)
        scale=.33 if name=='guard' else .235
        tooth=self.add(self.mul(h,scale),self.mul(tooth,.72))
        base_col=self.mix(self.remap(h,-1.,1.,0.,.29),base_col,colour(
                          'CBC6BB' if name=='braid' else ('A49B86' if name=='guard' else '827F79')))
        rough=self.add(rough,self.mul(h,.078))
        if name=='braid':
            # A trough down each pair, softer where dirt beds in next
            # to the crimp. A few wiped lengths still show a cold glint.
            bundle=self.remap(self.noise(64.,2.),.31,.67)
            valley=self.remap(h,-.86,.16,.57,0.)
            ridge=self.remap(h,.67,1.,0.,.87)
            crest=self.mul(self.remap(h,-.02,.81),self.add(1.,self.mul(-.76,ridge)))
            crest=self.mul(crest,self.remap(bundle,0.,1.,.05,.58))
            foot=self.math('MINIMUM',y,self.math('SUBTRACT',STOCK[1],y))
            deposit=self.remap(self.add(foot,self.mul(.038,bundle)),.015,.079,.86,0.)
            base_col=self.mix(valley,base_col,colour('282629'))
            base_col=self.mix(crest,base_col,colour('CDCFCE'))
            base_col=self.mix(deposit,base_col,colour('48403A'))
            rough=self.add(rough,self.add(self.mul(-.275,crest),self.mul(.145,deposit)))
            tooth=self.add(tooth,self.mul(-.159,ridge))
        elif name=='guard':
            # The scuffed cover loses its sizing in broad irregular patches.
            nap=self.remap(self.noise(71.,2.4),.36,.61)
            valley=self.mul(self.remap(h,-.95,.28,.66,0.),nap)
            base_col=self.mix(valley,base_col,colour('272422'))
            # Worn nap is pressed smooth in narrow tracks along the guard.
            tracks=self.noise(338.,2.,self.vec('MULTIPLY',self.co,(1.,.084,1.)))
            worn=self.mul(rub.outputs['Fac'],self.remap(tracks,.38,.66))
            base_col=self.mix(self.mul(.53,worn),base_col,colour('9B8E77'))
            rough=self.add(rough,self.mul(-.11,nap))
        # Dust haze interrupted by small polished rubs following the bend.
        vec=self.vec('MULTIPLY',self.co,(1,.18,1))
        scrub=self.noise(388.,coords=vec)
        streak=self.mul(self.remap(scrub,.37,.668),rub.outputs['Fac'])
        base_col=self.mix(self.mul(streak,.62 if name=='guard' else .43),
                          base_col,colour('D1BFA1' if name=='guard' else 'B7AA91'))
        rough=self.add(rough,self.mul(-.21,streak))
        self.put(self.bs,'Sheen Weight',.225 if name=='guard' else .055)
        self.put(self.bs,'Sheen Roughness',.51)
        return base_col,rough,tooth

    def damp_patch(self,base_col,rough,cloud):
        """Pressure film along the bottom of the starboard centre plug."""
        origin=face_origin('S')+.007*U-.0158*V
        origin.y*=-1
        origin-=Vector(base.LINE_UNION['S'])
        r=self.vec('DISTANCE',self.co,origin)
        w=self.add(r,self.mul(cloud,.013))
        oil=self.remap(w,.0173,.0228,1.,0.)
        # Thin capillary print at the lower plug, with a short tail trailing
        # aft towards the edge of the cover. Confine it to the one seal.
        delta=self.vec('SUBTRACT',self.co,origin)
        x=self.vec('DOT_PRODUCT',delta,(U.x,0.,U.z))
        down=self.vec('DOT_PRODUCT',delta,(-V.x,0.,-V.z))
        edge=self.add(self.mul(.006,cloud),self.mul(.73,down))
        band=self.math('ABSOLUTE',self.math('SUBTRACT',x,edge))
        trailing=self.mul(self.remap(down,.0,.0052),self.remap(down,.011,.015,1.,0.))
        dribble=self.mul(self.remap(band,.00064,.00252,1.,0.),trailing)
        oil=self.math('MAXIMUM',oil,self.mul(dribble,.78))
        self.put(self.bs,'Coat Weight',self.mul(.48,oil))
        self.put(self.bs,'Coat Roughness',.178)
        return self.mix(self.mul(.72,oil),base_col,colour('493831')),self.add(rough,self.mul(oil,-.16))

    def create(self,low,high,rough,metal,grain,flex):
        P=self.bs
        P.inputs['Metallic'].default_value=metal
        self.mat.diffuse_color=colour(high)
        cloud=self.noise(grain)
        tooth=self.noise(grain*8,3.6)
        fac=self.add(self.mul(cloud,.62),self.mul(tooth,.38))
        col=self.ramp(fac,low,high)
        gloss=self.remap(fac,.31,.69,rough-.108,rough+.122)
        if flex:
            if self.name in ('id','ink'):
                # Remnants of the ink line in the older, more exposed wrap.
                s=self.vec('DOT_PRODUCT',self.co,(0.,1.,0.))
                older=self.remap(s,.18,.36)
                broken=self.mul(older,self.remap(fac,.42,.574))
                target='B6A27A' if self.name=='ink' else '514432'
                col=self.mix(self.mul(.65,broken),col,colour(target))
                gloss=self.add(gloss,self.mul(.13,broken))
            elif self.name not in ('stitch','fuzz'):
                col,gloss,tooth=self.fabric(col,gloss,tooth)
        else:
            # Reused nuts have different plating. Keep fine lathe marks out
            # of the smooth replacement finish and away from the fluid itself.
            if self.name in ('milled','cast','steel','nickel','rim','tube','washer','parker'):
                rand=self.new('NewGeometry',(),0).outputs['Random Per Island']
                gloss=self.add(gloss,self.remap(rand,0,1,-.036,.036))
                col=self.mix(self.mul(rand,.127),col,colour('443D37'))
            if self.name in ('nickel','aged','gunmetal','steel'):
                # Burnished tool chatter at the scale of a spanner jaw,
                # broken up by surviving patches of plated surface.
                grain_dir=self.vec('MULTIPLY',self.co,(.19,.32,1.))
                stria=self.noise(1240,2.4,grain_dir)
                found=self.mul(self.remap(stria,.36,.68),self.remap(cloud,.36,.59))
                haze=self.mul(self.remap(cloud,.51,.694),self.remap(tooth,.43,.64))
                gloss=self.add(gloss,self.add(self.mul(found,-.147),self.mul(haze,.107)))
                col=self.mix(self.mul(.28,haze),col,colour('473933'))
                col=self.mix(self.mul(.15,found),col,colour('B6AB98'))
                tooth=self.add(self.mul(.62,tooth),self.mul(.68,stria))
            if self.name=='milled':
                coords=self.vec('MULTIPLY',self.co,(.24,.12,1.))
                burnish=self.noise(1740,2.1,coords)
                tooth=self.add(self.mul(burnish,.71),self.mul(tooth,.42))
                gloss=self.add(gloss,self.remap(burnish,.34,.66,-.051,.051))
                col,gloss=self.damp_patch(col,gloss,cloud)
            if self.name in ('blue','blue_edge'):
                self.put(P,'Coat Weight',.19)
                self.put(P,'Coat Roughness',.234)
                # A little chalking of the dye on the pressed lands.
                faded=self.mul(self.remap(cloud,.46,.69),self.remap(tooth,.38,.66))
                col=self.mix(self.mul(.34,faded),col,colour('9C9392'))
                gloss=self.remap(fac,.31,.69,rough-.055,rough+.084)
                tooth=self.mul(tooth,.50)
            if self.name in ('steel','aged','rim','bright','washer','nickel',
                             'gunmetal','blue','blue_edge','parker'):
                dirt=self.new('Attribute',(),0)
                dirt.attribute_name=TAG+'Recess'
                mask=self.mul(dirt.outputs['Fac'],self.remap(fac,.33,.60,.91,.24))
                col=self.mix(mask,col,colour('44362D'))
                gloss=self.add(gloss,self.mul(.182,mask))
            if self.name=='film':
                self.put(P,'Coat Weight',.92)
                self.put(P,'Coat Roughness',.083)
                tooth=self.mul(tooth,.04)
                gloss=self.remap(cloud,.3,.7,.105,.168)
        self.put(P,'Base Color',col)
        self.put(P,'Roughness',gloss)
        bump=self.new('Bump',(tooth,))
        self.put(bump,'Strength',.68 if flex else (.22 if self.name=='blue' else .41))
        self.put(bump,'Distance',.0006 if flex else .000113)
        self.put(bump,'Height',tooth)
        self.put(P,'Normal',bump.outputs[0])
        P.location=((1+max(self.level.values()))*270,0)
        self.nt.nodes.get('Material Output').location=(P.location.x+320,0)
        return self.mat

def finish(name,low,high,rough,metal,grain,flex=False):
    return Surface(name,flex).create(low,high,rough,metal,grain,flex)

def surfaces():
    specs=[
        ('oxide_ink','653C33','B6674B',.6,.04,185),
        ('blue_ink','374252','7D929A',.56,.07,167),
        ('edge','40362B','937656',.59,.03,181),
        ('buff','86745A','C6B799',.62,.04,201),
        ('inked','2F2E2B','5D554D',.49,.07,207),
        ('film','44392D','624631',.172,.11,182),
        ('rim','81827E','B3ABA1',.301,.82,185),
        ('milled','797670','B4B1A9',.354,.765,155),
        ('tube','767876','BFC0B8',.31,.8,91),
        ('cast','54515A','919093',.405,.75,126),
        ('nickel','878175','CECBBE',.32,.82,135),
        ('steel','413F42','878892',.345,.82,115),
        ('bright','A29A8F','E1DFDA',.22,.89,190),
        ('washer','705641','C9A070',.37,.83,139),
        ('parker','37363E','66656B',.395,.76,107),
        ('graphite','25232A','4D5051',.44,.42,97),
        ('wire','9A9488','DBD9D1',.257,.80,135),
        ('bandmetal','7C6959','ACA99A',.34,.84,125),
        ('rust','69341D','A9683F',.61,.26,330),
        ('gunmetal','4E5053','999891',.354,.765,113),
        ('blue','43486C','7877A7',.301,.69,94),
        ('blue_edge','626A8F','A0A0BC',.291,.79,244),
        ('aged','676460','B2A797',.351,.75,128),
        ('slot','19181A','28292C',.56,.3,134),
        ('liner','1C1E23','413E3B',.59,.03,99),
        ('dust','8A7058','CCB692',.69,.03,310),
        ('witness','877149','D8B76A',.485,.07,230),
        ('rubber','27272C','565459',.346,.02,52,True),
        ('rubber2','211F21','494744',.435,.014,63,True),
        ('braid','49494C','8C8985',.336,.813,78,True),
        ('guard','373536','776A57',.603,.04,61,True),
        ('stitch','99886E','D0BCA2',.66,.02,260,True),
        ('fuzz','645842','998871',.73,.015,178,True),
        ('hem','413D39','75675B',.57,.015,102,True),
        ('ink','373532','584B45',.54,.03,160,True),
        ('id','86704D','DAC79E',.59,.02,141,True)]
    return {args[0]:finish(*args) for args in specs}

def build():
    global COLL,MAT
    COLL=bpy.data.collections.new('LINES')
    bpy.context.scene.collection.children.link(COLL)
    MAT=surfaces()
    rng=random.Random(SEED)
    for side in SIDES:
        leg=base.part('Gear.'+side)
        piston=base.part('Oleo.'+side)
        fixed,mobile=Part(side),Part(side)
        for i in RUNS:
            hardline(fixed,i)
        for z in GUIDES: guide(fixed,z,rng)
        reaction_bridge(fixed)
        for j,z in enumerate(TIES): safety_tie(fixed,j,z)
        if fixed.high:
            for z in GUIDES[1:]: dust_pocket(fixed,z,rng)
        fixed.mount('Supply',leg)
        centre=manifold(mobile)
        lockwire(mobile,centre)
        short_feeds(mobile)
        mobile.mount('Union',piston,25,base.LINE_UNION[side])
        upper,lower=Part(side),Part(side)
        for i in RUNS:
            terminal(upper,i,True,rng)
            terminal(lower,i,False,rng)
            flexible(side,i,leg)
        upper.mount('Fixed_swages',leg,23)
        lower.mount('Traveller_swages',piston,23,base.LINE_UNION[side])
    # Only touch the old renderers after both sides are complete. Leave
    # the axle feeds (Brake.line) and the post banding (Clamp) to neighbours.
    stems=tuple(base.PREFIX+'.'+name for name in ORIGINALS)
    for side in SIDES:
        for ob in base.part('Gear.'+side).children:
            if ob.name.startswith(stems):
                ob.hide_render=True
