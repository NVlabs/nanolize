"""F · the low transport. A detachable horizontal machine, seen from port.

All dimensions in this drawing are mm. X=0 at SLOT centre, Y and Z absolute
unless a parent is specified. Objects and mesh vertices use metres at scale 1.
No dependencies on other packages. Animation times refer to F, not local shots.
"""
import math as m
import random
from math import sin, cos, pi, tau, radians as deg
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import base
import shared

SEED = 19730630
N_SECTORS, N_LUGS = 6, 3
N_FASCIA, N_BED = 18, 14
KEYS = ('Rewind', 'Advance', 'Stop', 'Play', 'Record')
N_RIM = 336
HUB_CLOCKING = (-2.101, .277-deg(24.))
CUE_ANGLE = (-.484, -2.693)
N_TANGENT_STEPS = 32
N_METER_SAMPLES = 855
LENS_RISE = 1.83  # vertical bow of the cast acrylic over the scale
SCALE_RATIO = .943
# Residual runout of the removable platters, in radians. At the perimeter
# these stand respectively 196 and 411 microns off the level of the spindle.
RUNOUT = ((.00137,-.00056,0.),(-.00142,.00276,0.))
SLOT_X = base.SLOT[0]
X0,X1 = ((x-SLOT_X)*1000 for x in base.TAPE_X)
Z0,Z1 = (1000*z for z in base.TAPE_Z)
FRONT = 1000*base.FRONT
CZ = 1000*base.SLOT[2]
W,H = 1000*base.SLOT_W, 1000*base.SLOT_H
D = base.DECK_Z*1000
R = base.REEL_R*1000
TOP = base.REEL_TOP*1000
MID = TOP-5.70
TW = 1000*base.TAPE_WIDTH
TURN = base.CUT-.5
DATES = (-5, TURN-.2, TURN+.2, 850)
GUIDES = ((-178,-254),(178,-254))
GUIDE_R = 9.5
RUN_Y = GUIDES[0][1]-GUIDE_R
VU_WATTS = (.060,.046)
FACE = (pi/2,0,0)
ZERO = (0.,0.,0.)
P = 'TAPE_'

def xyz(xyz_m):
    x,y,z=xyz_m
    return ((x-SLOT_X)*1000,y*1000,z*1000)

def metres(v):
    return tuple(k*.001 for k in v)

def rgb(col):
    return shared._linear(col)

def polar(r,a,z):
    return (r*cos(a),r*sin(a),z)

def material(name,col,metal=0.,rough=.4,power=0.):
    ma=base._mat(P+('EMIT_' if power else '')+name,col,metal,rough,power)
    MAT[name]=ma
    return ma

def materials():
    for args in (
        ('Blue','#A8B6C3',.16,.39), ('Primer','#66757B',.1,.58),
        ('Bed','#373B40',.03,.76), ('Black','#15161A',.04,.50),
        ('Rubber','#222124',.02,.68), ('Carbon','#29292B',.11,.31),
        ('Rim','#CEDCE3',.61,.242), ('Silver','#D1E0E2',.32,.268),
        ('Mist','#B7C6CD',.25,.348), ('Burnish','#A8B2B9',.78,.28),
        ('Nickel','#A89D83',.7,.336), ('Oxide','#4E3227',.15,.40),
        ('Iron','#5C5E64',.66,.39), ('Red','#AC3229',.04,.33),
        ('Wire','#764435',.15,.42), ('Key','#9E9C92',.04,.355),
        ('Lens','#E80B04',.01,.19,2.36), ('Garnet','#990705',.14,.22,.54),
        ('Filament','#FF9872',.03,.22,5.), ('ScaleA','#FFAA61',0,.52,.35),
        ('ScaleB','#FFB46B',0,.54,.33), ('Print','#211918',.1,.57),
        ('Scarlet','#A72A17',.05,.54,.112), ('Ivory','#E6DFBC',.07,.37),
    ):
        material(*args)
    MAT['Chrome']=shared.finish('chrome',P+'Roller')

def obj(name,data=None,loc=ZERO,parent=None,rot=ZERO):
    o=bpy.data.objects.new(P+name,data)
    COLL.objects.link(o)
    o.parent=parent or ROOT
    o.location=metres(loc)
    o.rotation_euler=rot
    return o

def mesh(name,verts,faces,mat,loc=ZERO,parent=None,rot=ZERO,b=0.,segments=2):
    # Link recurring hardware, castings and laminae at the mesh level.
    key=(name,mat,b,segments,tuple(map(tuple,verts)),tuple(map(tuple,faces)))
    data=MESH_CACHE.get(key)
    if data is None:
        data=bpy.data.meshes.new(P+name)
        data.from_pydata([metres(v) for v in verts],[],faces)
        data.materials.append(MAT[mat])
        MESH_CACHE[key]=data
    o=obj(name,data,loc,parent,rot)
    if b>0:
        for poly in data.polygons: poly.use_smooth=True
        bev=o.modifiers.new('Radius','BEVEL')
        bev.width=.001*b
        bev.segments=segments
        bev.limit_method='ANGLE'
        bev.angle_limit=.54
        bev.use_clamp_overlap=False
        o.modifiers.new('Normals','WEIGHTED_NORMAL').keep_sharp=True
    return o

def block(name,loc,size,mat,b=.3,parent=None,rot=ZERO,segments=2):
    x,y,z=(d/2 for d in size)
    verts=[(u,v,w) for w in (-z,z) for u,v in ((-x,-y),(x,-y),(x,y),(-x,y))]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    return mesh(name,verts,faces,mat,loc,parent,rot,b,segments)

def loop(r,n):
    return [polar(r,i*tau/n,0)[:2] for i in range(n)]

def rr(w,h,r,n=8,offset=(0,0)):
    pts=[]
    for i,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        x,y=offset[0]+u*(w/2-r),offset[1]+v*(h/2-r)
        pts.extend((x+r*cos(a),y+r*sin(a)) for a in [(i+j/n)*pi/2 for j in range(n+1)])
    return pts

def stamp(name,loc,outline,depth,mat,b=0.,parent=None,holes=(),rot=ZERO,segments=2):
    # Without boolean unions, both skins and every cut wall are continuous.
    rings=[[Vector((x*.001,y*.001,0)) for x,y in pts] for pts in
           [outline]+[list(reversed(h)) for h in holes]]
    flat=[(p.x*1000,p.y*1000) for ring in rings for p in ring]
    count=len(flat)
    verts=[(x,y,z) for z in (-depth/2,depth/2) for x,y in flat]
    ff=[]
    for a,b1,c in tessellate_polygon(rings):
        x,y=flat[a]
        if (flat[b1][0]-x)*(flat[c][1]-y)<(flat[c][0]-x)*(flat[b1][1]-y):
            b1,c=c,b1
        ff.extend(((c,b1,a),(a+count,b1+count,c+count)))
    i=0
    for ring in rings:
        for j in range(len(ring)):
            u,v=i+j,i+(j+1)%len(ring)
            ff.append((u,v,v+count,u+count))
        i+=len(ring)
    return mesh(name,verts,ff,mat,loc,parent,rot,b,segments)

def plate(name,loc,outline,depth,mat,b,parent=None,holes=(),rot=ZERO,segments=4):
    """Punched sheet with hand-rolled edges. Explicit tangent radii keep
    highlights continuous across the triangulation between adjacent holes."""
    rings=[outline]+[list(reversed(h)) for h in holes]
    verts,faces,normals,edges=[],[],[],[]
    spans=[]
    # Positive offsets go into metal on both outside and inside boundaries.
    for pts in rings:
        i0=len(edges)
        for j,(x,y) in enumerate(pts):
            x0,y0=pts[j-1]
            x1,y1=pts[(j+1)%len(pts)]
            d0,d1=m.hypot(x-x0,y-y0),m.hypot(x1-x,y1-y)
            a=Vector(((y-y0)/d0,(x0-x)/d0))
            c=Vector(((y1-y)/d1,(x-x1)/d1))
            normal=(a+c).normalized()
            v=normal/max(.25,normal.dot(c))
            if d0>6*d1: normal=a
            elif d1>6*d0: normal=c
            edges.append((x,y,v,normal))
        spans.append((i0,len(edges)))
    n=len(edges)
    for s in (-1,1):
        for k in range(segments+1):
            t=(k/segments-(1 if s<0 else 0))*pi/2
            off=b*(1-cos(t))
            z=(.5*depth-b)*s+b*sin(t)
            start=len(verts)
            for x,y,v,nv in edges:
                verts.append((x-off*v.x,y-off*v.y,z))
                normals.append((cos(t)*nv.x,cos(t)*nv.y,sin(t)))
            if start:
                for i0,i1 in spans:
                    for j in range(i0,i1):
                        u,v=start+j,start+(i0 if j+1==i1 else j+1)
                        faces.append((u-n,v-n,v,u))
    caps=[[Vector((x*.001,y*.001,0)) for x,y,z in verts[u:v]] for u,v in spans]
    for i,j,k in tessellate_polygon(caps):
        x,y,z=verts[i]
        if (verts[j][0]-x)*(verts[k][1]-y)<(verts[k][0]-x)*(verts[j][1]-y): j,k=k,j
        faces.extend(((k,j,i),(i+start,j+start,k+start)))
    o=mesh(name,verts,faces,mat,loc,parent,rot)
    o.data.polygons.foreach_set('use_smooth',[True]*len(faces))
    o.data.normals_split_custom_set_from_vertices(normals)
    return o

def turned(name,loc,profile,mat,parent=None,n=64,rot=ZERO,closed=False):
    """Revolve a radius,height profile. Start at bottom, work upwards."""
    v=[polar(r,i*tau/n,z) for r,z in profile for i in range(n)]
    L=len(profile)
    f=[]
    smooth=[]
    for j in range(L if closed else L-1):
        k=(j+1)%L
        for i in range(n):
            h=(i+1)%n
            f.append((j*n+i,j*n+h,k*n+h,k*n+i))
            smooth.append(profile[j][1]!=profile[k][1])
    if not closed:
        f.extend([tuple(reversed(range(n))),tuple(range(n*(L-1),L*n))])
        smooth.extend((False,False))
    o=mesh(name,v,f,mat,loc,parent,rot)
    o.data.polygons.foreach_set('use_smooth',smooth)
    return o

def cyl(name,loc,r,h,mat,b=.18,parent=None,n=48,rot=ZERO):
    d=h/2
    b=min(b,d*.88,r*.82)
    prof=[(r,-d),(r,d)] if b==0 else [
        (r-b,-d),(r,-d+b),(r,d-b),(r-.293*b,d-.293*b),(r-b,d)]
    return turned(name,loc,prof,mat,parent,n,rot)

def ring(name,loc,r1,r2,h,mat,parent=None,n=64,rot=ZERO):
    return turned(name,loc,[(r2,-h/2),(r2,h/2),(r1,h/2),(r1,-h/2)],mat,parent,n,rot,True)

def line(name,pts,r,mat,parent=None,cyclic=False):
    data=bpy.data.curves.new(P+name,'CURVE')
    data.dimensions='3D'
    data.bevel_depth=.001*r
    data.bevel_resolution=1
    data.use_fill_caps=True
    data.materials.append(MAT[mat])
    sp=data.splines.new('POLY')
    sp.points.add(len(pts)-1)
    for p,pt in zip(sp.points,pts): p.co=(*metres(pt),1)
    sp.use_cyclic_u=cyclic
    return obj(name,data,parent=parent)

def linear(owner):
    base.sequence(owner)
    for fc in base.action_curves(owner.animation_data.action):
        for k in fc.keyframe_points: k.interpolation='LINEAR'
        fc.update()
    return owner

def spin(item,fn):
    for f in DATES:
        item.rotation_euler.z=fn(f)
        item.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
    return linear(item)

def screw(name,loc,r,parent=None,front=False,swap=False,slip=False):
    """A recessed, milled slotted head. The slot actually cuts the head."""
    a=rng.uniform(.08,pi+.08)
    p=obj(name,loc=loc,parent=parent,rot=((pi/2,-a,0) if front else (0,0,a)))
    q=1.46 if swap else 1.26
    seat='Nickel' if swap else ('Burnish' if front else 'Iron')
    cyl('Socket',(0,0,.026),r*q+.14,.23,'Black',.055,p,32)
    turned('Washer',ZERO,[(q*r,.11),(q*r,.33),(q*r-.17,.51),(1.088*r,.51),
            (r+.12,.26),(r+.09,.13)],seat,p,32,closed=True)
    cyl('Slot floor',(0,0,.19),r,.27,'Iron',.088,p,28)
    w=r*.105
    # The two half crowns end at the actual walls of the screwdriver cut.
    profile=[(r,.27,w),(r,.71,w),(r-.095,.912,w),(r-.24,1.015,w+.092),(r-.42,1.05,w+.105)]
    if front:
        # Polished pan head rather than a flat disc. Use a broad rolled
        # shoulder to pick up a sliver of window near the screwdriver cut.
        profile=[(r,.27,w),(r,.655,w),(r-.094,.793,w),(r-.26,.889,w+.028),
                 (r-.53,.989,w+.08),(r-.9,1.083,w+.12),(r-1.36,1.167,w+.154),
                 (r-1.95,1.222,w+.182),(r-2.53,1.242,w+.202)]
    n=22 if front else 13
    verts,faces=[],[]
    for s in (-1,1):
        start=len(verts)
        for k,(radius,z,space) in enumerate(profile):
            a0=m.asin((space+(.118*s if slip else 0))/radius)
            for j in range(n+1):
                t=a0+(pi-2*a0)*j/n
                verts.append((s*radius*cos(t),s*radius*sin(t),z))
            if not k:
                faces.append(tuple(reversed(range(start,start+n+1))))
                continue
            for j in range(n+1):
                u=start+(k-1)*(n+1)+j
                v=u+1 if j<n else u-n
                faces.append((u,v,v+n+1,u+n+1))
        faces.append(tuple(range(len(verts)-n-1,len(verts))))
    o=mesh('Cheese head',verts,faces,'Rim' if front or swap else 'Burnish',parent=p)
    for i,f in enumerate(o.data.polygons):
        k=i%(2+(len(profile)-1)*(n+1))
        f.use_smooth=0<k<1+(len(profile)-1)*(n+1) and k%(n+1)!=0
    if slip:
        # The driver skated through one cheek of the softer pan head,
        # crossing the shoulder and leaving a raised lip on the trailing side.
        skate=[(.23,-.17,1.24),(.31,-.44,1.197),(.38,-.642,1.096),
               (.45,-.771,.986),(.48,-.827,.889),(.495,-.854,.78),
               (.539,-.903,.355),(.599,-.97,.5),(.653,-1.03,.49),
               (.677,-1.087,.317),(.7,-1.2,.254),(.78,-1.305,.066)]
        line('Slip',[(x*r,y*r,z) for x,y,z in skate],.146,'Iron',p)
        line('Bright burr',[(x*r+.113,y*r+.062,z+.02) for x,y,z in skate[:6]],
             .093,'Chrome',p)
        streak('Skate',[(.77*r,-1.29*r,.042),(.83*r,-1.59*r,.037),
             (.95*r,-2.02*r,.03),(1.19*r,-2.68*r,.027)],[.15,.55,.36,.026],'Primer',p)
    return p

def streak(name,path,widths,material,parent,rot=ZERO,loc=ZERO):
    """Tapered irregular strip. 'path' is a succession of (x,y,height)."""
    v,f=[],[]
    for k,((x,y,z),width) in enumerate(zip(path,widths)):
        a=path[max(0,k-1)]
        b=path[min(len(path)-1,k+1)]
        t=m.atan2(b[1]-a[1],b[0]-a[0])
        v.extend([(x-u*sin(t),y+u*cos(t),z) for u in (-width*.5,width*.5)])
        if k: f.append((2*k-2,2*k,2*k+1,2*k-1))
    # Give scratches on the same part a single acceleration structure.
    # Preserve local coordinates and the moving part's transform.
    points,quads=MARKS.setdefault((name,material,parent,rot,loc),([],[]))
    start=len(points)
    points.extend(v)
    quads.extend(tuple(i+start for i in poly) for poly in f)

def wear_arc(name,centre,rad,a,b,width,material,parent,n=48,rough=.15):
    path=[]
    widths=[]
    for i in range(n+1):
        t=i/n
        k=a+(b-a)*t
        rr=rad+width*rng.gauss(0,rough)
        path.append((centre[0]+rr*cos(k),centre[1]+rr*sin(k),centre[2]))
        widths.append(width*max(.02,(sin(pi*t)**.53)*rng.gauss(1,rough)))
    streak(name,path,widths,material,parent)

def latch():
    # Hasp and hinge on the outside of the lower return.
    p=obj('Latch mount',loc=(0,FRONT,CZ-H*.5-8.28),rot=FACE)
    ring('Bearing land',(0,0,.46),3.3,6.73,.95,'Iron',p)
    cyl('Hinge',(0,0,2.5),5.75,4.55,'Burnish',.55,p)
    latch=obj('Hasp',loc=(0,0,4.25),rot=(0,0,.077),parent=p)
    plate('Pull',(0,-12,2.79),rr(15,38,5.25),5.8,'Carbon',1.18,latch)
    plate('Grip pad',(0,-22,6.5),rr(15.15,17.57,4.26),5.,'Black',1.28,latch)
    for j in range(4):
        block('Thumb rib',(0,-26.1+j*2.6,9.12),(11.93,.86,.76),'Carbon',.344,latch)
    screw('Pin',(0,0,5.61),4.24,latch)
    for j in range(3):
        wear_arc('Polish path',(0,0,.014+j*.014),28.24+j*.68,-1.77,-.095+j*.145,
                  (3.4,1.62,.32)[j],('Rub','Rub','Burnish')[j],p,69,.143)
    # Remains of a circular inspection seal farther along the paint.
    for i in range(4):
        a=rng.uniform(-2.59,-1.73)
        wear_arc('Fibres',(147,-22,.031+i*.008),rng.uniform(15.28,16.2),a,a+.128,
                 rng.uniform(.14,.46),'Adhesive' if i%3 else 'Fibre',p,10,.146)
    # Horizontal rubs made by lifting the case across its rolled sill.
    for i,(x,y,w,l) in enumerate(((-122,4.98,.87,44),(-112,3.1,.38,20),(67,4.43,.69,47))):
        pts=[]
        widths=[]
        for j in range(41):
            t=j/40
            pts.append((x+t*l,y+.36*sin(3.38*t+.56*i)+rng.uniform(-.069,.069),.04))
            widths.append(w*max(.015,sin(pi*t)*rng.gauss(1,.38)))
        streak('Sill rub',pts,widths,'Primer',p)
        streak('High edge',[(a,b+.26,c+.025) for a,b,c in pts],[q*.54 for q in widths],'Rim',p)


def supports():
    # Twin drawer runners seat the bed in the cheeks. Fold over the two
    # inner corners and leave the empty space over the reels uninterrupted.
    zc=(Z0+Z1)/2
    for s in (-1,1):
        block('Front angle',(s*292,FRONT+10.4,zc),(61,6.6,298),'Bed',1.19)
        block('Runner',(s*314,-111,D-23.8),(14.8,455,27),'Iron',1.38)
        block('Slide',(s*302,-111,D-33.6),(27.3,454,4.38),'Black',1.23)
        block('Bed return',(s*307,-108,D-6.34),(4.02,444,12.9),'Bed',1.68)
        block('Fold',(s*317.65,111.,D+82),(5.61,21.1,163),'Bed',.85)
        block('Rear angle',(s*308.2,118.2,D+82),(19.72,4.18,163),'Iron',.64)
        for z in (D+36,D+131):
            cyl('Rivet',(s*306.2,115.41,z),3.62,2.,'Iron',.84,rot=FACE,n=32)
    block('Rear flange',(0,116,D-14),(614,12,26.5),'Bed',1.14)
    block('Upper flange',(0,FRONT+10.77,Z1-8.8),(602,6.6,13.5),'Bed',1.14)
    block('Lower flange',(0,FRONT+11.4,Z0+15),(602,8.4,23),'Bed',1.12)
    block('Apron',(0,FRONT+11.2,D-7.23),(610,9.36,30.96),'Carbon',1.76)

def enclosure():
    zc=(Z0+Z1)/2
    material('Return','#ACBAC3',.29,.427)
    plate('Cassette',(0,FRONT+3.9,zc),rr(X1-X0-2,Z1-Z0-2,5),7.8,'Blue',1.42,
          holes=[rr(W,H,11,14,(0,CZ-zc))],rot=FACE,segments=4)
    for sign in (-1,1):
        block('Ear',(sign*317,FRONT-1.8,zc),(25,4,Z1-Z0-16),'Burnish',1.35)
        block('Cheek',(sign*322,-103,zc),(4,474,300),'Return',1.1)
    pts=[(sign*x,FRONT,z) for x,z in ((94,Z1-9),(229,Z1-9),(264,-303),
          (264,-382),(160,Z0+16),(278,Z0+16)) for sign in (-1,1)]
    pts.extend((sign*317,FRONT-3.7,z) for z in (-280,-405,-533) for sign in (-1,1))
    assert len(pts)==N_FASCIA
    for i,at in enumerate(pts):
        screw('Dzus',at,4.5 if i>=12 else 3.75,front=True,swap=i==7,slip=i in (4,11))
    latch()
    supports()
    block('Bed',(0,-111,D-16),(615,452,32),'Bed',2.3)
    block('Drive case',(0,-101,D-78),(613,448,96),'Carbon',3)
    block('Back',(0,127,zc),(644,14,300),'Bed',2)
    block('Lid',(0,-101,Z1-5),(644,480,8),'Return',1)
    pos=[(sign*x,y,D) for x,y in ((285,-308),(289,-196),(288,-57),
          (277,78),(104,78),(68,-234),(157,-257)) for sign in (-1,1)]
    assert len(pos)==N_BED
    for at in pos: screw('Bed bolt',at,3.15)

def cubic_path(start,segments,n=12):
    pts=[]
    for a,b,c in segments:
        for k in range(n):
            t=k/n
            pts.append(tuple((1-t)**3*q+3*t*(1-t)**2*u+3*t*t*(1-t)*v+t**3*w
                             for q,u,v,w in zip(start,a,b,c)))
        start=c
    return pts

def windows():
    # Apertures photographed through the slot are softly triangular, drawn
    # around a central island and a narrow land at the outer circumference.
    half=cubic_path((121,0),[
        ((121,11),(119,23),(115,33)),((111,44),(103,46),(92,41)),
        ((77,34),(59,26),(52,18)),((47,13),(45,6),(45,0))],10)
    contour=half+[(45,0)]+[(x,-y) for x,y in half[:0:-1]]
    holes=[]
    for j in range(N_SECTORS):
        a=tau*(j+.5)/N_SECTORS
        holes.append([(x*cos(a)-y*sin(a),y*cos(a)+x*sin(a)) for x,y in contour])
    return holes

def flange(parent,side,upper):
    z=-.86 if upper else -10.54
    finish=('Silver','Mist')[side] if upper else 'Burnish'
    plate('Flange',(0,0,z),loop(R-.43,N_RIM),1.72,finish,.47,parent,windows(),segments=4)
    turned('Rolled lip',(0,0,z),[(R-1.7,-.88),(R-.54,-1.03),(R-.13,-.84),
        (R,-.51),(R,.48),(R-.09,.77),(R-.25,.94),(R-.47,1.02),
        (R-.94,1.04),(R-1.45,.96),(R-1.93,.79)],
        'Rim',parent,N_RIM,closed=True)
    if upper:
        # The shallow witness of the press tool, just inside the hem.
        turned('Press line',ZERO,[(R-2.2,-.05),(R-2.23,.074),
               (R-2.39,.134),(R-2.55,.127),(R-2.69,.068),(R-2.78,-.04)],
               'Burnish',parent,N_RIM,closed=True)
        # A second catch at the dished edge of the mounting boss.
        turned('Shoulder',ZERO,[(36.52,-.15),(36.38,.094),(36.1,.22),
               (35.91,.27),(35.52,.31),(34.88,.29),(34.32,.2),(33.9,-.11)],
               'Rim',parent,172,closed=True)

def witness(parent,side):
    # Handling marks sit on the narrow circular lands, clear of the apertures.
    ang=.52 if side==0 else -1.59
    radii=(38.85,125.63) if not side else (122.91,)
    for k,r in enumerate(radii):
        a=ang-.92-.76*k
        sweep=(1.38 if r<45 else .69)
        for j in range(6):
            d=rng.uniform(-.068,.29)
            rad=r+rng.uniform(-.49,.87)
            width=.14 if j else .28
            wear_arc('Wipe',(0,0,.018+j*.008),rad,a+d,a+sweep-d,width,
                     'Wipe' if j%3 else 'Scuff',parent,54,.207)
    # A worn grease-pencil slash. Little gaps in the wax on the brushed face.
    a=CUE_ANGLE[side]
    for j in range(3):
        pts=[]
        widths=[]
        for i in range(24):
            u=i/23
            t=a+(u-.5)*.069+.016*j+rng.gauss(0,.0015)
            t+=.027*sin(u*pi*1.21+j*.3)+.019*(1-u)*(1-u)
            pts.append(polar(36.69+.46*j+u*(6.94-.68*j),t,.055+.011*j))
            width=rng.gauss(1.34-.23*j,.31)
            pressure=(.36+1.21*(1.-u))*sin(pi*u)**.41
            widths.append(max(.024,pressure*width))
        shade='Pencil' if side else ('Wax' if j!=2 else 'Worn red')
        if j!=1:
            streak('Check',pts[:14],widths[:14],shade,parent)
            streak('Check',pts[15:],widths[15:],shade,parent)
        else:
            streak('Check',pts,widths,shade,parent)
    for j in range(5):
        a0=a+rng.uniform(-.04,.04)
        wear_arc('Wax drag',(0,0,.104+j*.008),rng.uniform(38,43),a0,a0+.068,.2,
                 'Pencil' if side else 'Wax',parent,12,.31)
    # Fine directional nicks close to one opening, irregular and sparse.
    for k in range(11):
        a=pi/3*(1 if side else 4)+rng.uniform(-.084,.096)
        r=rng.uniform(84,117)
        d=rng.uniform(1.53,7.83)
        streak('Score',[polar(r-u*d,a+.003*u,.017) for u in (0,.55,1)],
               [.015,rng.uniform(.076,.248),.016],'Scuff' if k%3 else 'Wipe',parent)

def hub(parent,side):
    cyl('Drum',(0,0,-5.7),39.8,10.32,'Iron',.4,parent,96)
    turned('Arbor',ZERO,[(34.15,-.1),(34.15,.12),(34.05,.37),(33.36,1.13),(33.11,1.21),
            (24.19,1.21),(23.79,.87),(23.56,.46),(23.56,-.12)],'Burnish',parent,144,closed=True)
    ring('Scribe',(0,0,1.22),31.89,32.07,.06,'Iron',parent,128)
    ring('High land',(0,0,1.25),32.14,32.4,.11,'Rim',parent,128)
    cyl('Lock socket',(0,0,1.19),23.9,2.53,'Black',.34,parent,112)
    turned('Spinner',ZERO,[(19.67,2.12),(20.73,2.73),(20.91,3.36),(20.74,3.82),
           (20.47,4.11),(19.64,4.25),(18.73,4.25),(18.5,3.92),(17.26,3.92),
           (16.98,4.1),(12.94,4.1)],'Rim',parent,116)
    for j in range(N_LUGS):
        a=j*tau/N_LUGS
        screw('Hub bolt',polar(28.5,a,1.15),3.08,parent)
    # Rounded lobes form the scalloped black quick-release.
    lock=obj('Lock',loc=(0,0,3.79),parent=parent,rot=(0,0,.43+.14*side))
    arc=[]
    for k in range(144):
        a=k*tau/144
        t=(1+cos(3*a))*.5
        r=10.4+7.43*(t**2.15)
        arc.append((r*cos(a),r*sin(a)))
    plate('Three ears',(0,0,3.23),arc,6.67,'Phenolic',1.37,lock,segments=4)
    for i in range(3):
        grip=obj('Wing',parent=lock,rot=(0,0,i*tau/3))
        for j in range(4):
            block('Lock ridge',(10.13+j*1.45,0,6.59),(.66,7.62-.71*j,.48),
                   'Carbon',.188,grip)
    cyl('Lock flange',(0,0,6.56),8.35,1.05,'Black',.43,lock,80)
    turned('Button',(0,0,6.82),[(6.29,.0),(6.96,.46),(6.94,1.01),(6.59,1.49),
            (5.6,1.9),(4.28,2.08),(3.01,2.19)],'Burnish',lock,92)
    ring('Fine groove',(0,0,9.006),2.42,2.65,.045,'Iron',lock)
    cyl('Button centre',(0,0,9.025),2.29,.144,'Chrome',.052,lock)
    witness(parent,side)

def spool(side):
    x,y,z=xyz(base.REELS[side])
    rot=obj(('Supply','Take-up')[side],loc=(x,y,z))
    # First spoke crosses x=32.82 at y=-.172 during the edit.
    phi=HUB_CLOCKING[side]-base.reel_angle(TURN,side)%tau
    spin(rot,lambda f: base.reel_angle(f,side)+phi)
    cyl('Drive cup',(x,y,D+8),51,16.4,'Black',1.3,n=112)
    cyl('Mandrel',(x,y,D+16),29,3.7,'Iron',.63,n=72)
    plating=obj('Platter',parent=rot,rot=RUNOUT[side])
    flange(plating,side,False)
    flange(plating,side,True)
    r0=1000*base.WIND[0][side]
    pack=cyl('Winding',(0,0,MID-z),r0,TW,'Oxide',.09,rot,N_RIM)
    for i in range(2):
        q=base.WIND[i][side]/base.WIND[0][side]
        pack.scale=(q,q,1.)
        pack.keyframe_insert(data_path='scale',frame=DATES[i+1])
    linear(pack)
    stock_edges(pack,side)
    hub(plating,side)

def tape_distance(frame):
    return frame*base.TAPE_SPEED/base.FPS

def stock_finish():
    mat=MAT['Oxide']
    nt=mat.node_tree
    p=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    r=radius(nt,uv)
    # One turn is only 26 microns. Groups of consecutive turns pushed
    # to one side of the pack are resolvable in grazing light. Let the
    # seating wander across the circumference by a few tape thicknesses.
    seating=noise(nt,uv,18,1.7)
    run=op(nt,'ADD',r,op(nt,'MULTIPLY',.00049,seating))
    layer=noise(nt,run,3015,1.66)
    band=noise(nt,run,623,1.45)
    weave=noise(nt,scaled(nt,uv,(39,39,887)),1.,2.)
    # The oxide coating is smooth viewed side-on. Thousands of thin staggered
    # polyester edges are visible from above as broken tracks of silver light.
    n=nt.nodes.new('ShaderNodeNewGeometry')
    zz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(n.outputs['True Normal'],zz.inputs[0])
    top=op(nt,'ABSOLUTE',zz.outputs[2])
    grain=op(nt,'ADD',op(nt,'MULTIPLY',.62,layer),op(nt,'MULTIPLY',.38,band))
    bands=op(nt,'MULTIPLY',2.64,op(nt,'SUBTRACT',grain,.346))
    coat=blend(nt,weave,rgb('#180F0C'),rgb('#56342A'))
    edges=blend(nt,bands,rgb('#30251F'),rgb('#73533F'))
    grain=blend(nt,top,weave,grain)
    nt.links.new(blend(nt,top,coat,edges),p.inputs['Base Color'])
    nt.links.new(op(nt,'ADD',.16,op(nt,'MULTIPLY',.39,grain)),p.inputs['Roughness'])
    p.inputs['Anisotropic'].default_value=.74
    tangent=nt.nodes.new('ShaderNodeTangent')
    tangent.direction_type='RADIAL'
    tangent.axis='Z'
    nt.links.new(tangent.outputs[0],p.inputs['Tangent'])
    emboss(nt,p,grain,.105,.72)
    # The cut edges are a scattering surface. At a glancing angle a glossy
    # resin shader would reflect almost as much of the return as a spoke.
    cut=nt.nodes.new('ShaderNodeBsdfDiffuse')
    cut.inputs['Roughness'].default_value=.78
    nt.links.new(edges,cut.inputs['Color'])
    nt.links.new(p.inputs['Normal'].links[0].from_socket,cut.inputs['Normal'])
    mix=nt.nodes.new('ShaderNodeMixShader')
    gloss=op(nt,'MULTIPLY',.103,op(nt,'MAXIMUM',0.,bands))
    nt.links.new(op(nt,'MULTIPLY',top,op(nt,'SUBTRACT',.981,gloss)),mix.inputs[0])
    nt.links.new(p.outputs[0],mix.inputs[1])
    nt.links.new(cut.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])

def stock_edges(parent,side):
    # At some changes in web tension a small stack of turns sits proud,
    # though rarely all the way round. Bury the relief where the pack sits
    # flush. This breaks up the bands without a discontinuity in the motion.
    r=1000*base.WIND[0][side]
    g=random.Random(1018+side)
    factors=(.994,.980,.959,.954,.935,.914,.876,.849,.844,.815,.771,.737,.696,.613)
    coils={}
    for i,q in enumerate(factors):
        if r*q<40: continue
        spoke=g.random()*tau
        off=g.uniform(.082,.23) * (.72 if side else 1.)
        p=g.uniform(.038,.116)
        d=g.uniform(.046,.147)
        verts,faces=coils.setdefault('Roll edge' if i%3 else 'Polyester',([],[]))
        start=len(verts)
        n=239
        for j in range(n):
            t=j*tau/n
            h=sin(t*3+spoke)*.29+sin(t*5-spoke)*.074+cos(t+2.*spoke)*.4
            height=p*(.34+h+g.uniform(-.12,.12))
            a=r*q+d*(sin(t*2-.16*i)+.43*cos(t*4-.58*i))+.01*g.uniform(-1.,1.)
            b=off*(.84+h*.24)
            for dr,z in ((0.,-.17),(0.,height-.005),(-.79*b,height),(-b,-.17)):
                verts.append(polar(a+dr,t,z))
            u=start+j*4
            v=start+(j+1)%n*4
            for k in range(4):
                l=(k+1)%4
                faces.append((u+k,v+k,v+l,u+l))
    # These concentric loops have overlapping bounds. Batch by finish.
    for name,(verts,faces) in coils.items():
        o=mesh('Raised turn',verts,faces,name,(0,0,TW/2),parent)
        o.data.polygons.foreach_set('use_smooth',[True,False,False,False]*(len(faces)//4))

def rim_nicks(parent,side):
    """Machining burrs on a few portions of the rolled hem and minute
    grey flecks of the film stock caught at the hub."""
    g=random.Random(751+side)
    for a0 in ((-.47,2.06,4.31) if side else (.24,1.35,3.96)):
        for i in range(6):
            a=a0+g.uniform(-.153,.084)
            h=g.uniform(-1.243,-.513)
            span=g.uniform(.0021,.0317)
            points=[polar(R+.013,a+span*j/6,h+.081*sin(j*.43)+g.gauss(0,.01)) for j in range(7)]
            line('Lip score',points,g.uniform(.027,.112),'Iron' if i%3 else 'Alloy',parent)
    v,f=[],[]
    for i in range(56):
        x,y,z=polar(g.uniform(34.6,43.1),g.uniform(0,tau),0)
        if i<18:
            a=g.randrange(6)*tau/6+g.gauss(0,.06)
            x,y,z=polar(g.uniform(51,108),a,0.)
        k=len(v)
        size=g.uniform(.041,.23)
        for a in (.61,2.41,4.9):
            v.append((x+size*cos(a),y+size*sin(a),-.02))
        v.append((x+.036,y,.59*size))
        f.extend(((k,k+1,k+3),(k+1,k+2,k+3),(k+2,k,k+3),(k+2,k+1,k)))
    mesh('Flange grit',v,f,'Iron',parent=parent)

def ribbon_material(strip):
    ma=material('Running oxide','#653726',.034,.36)
    nt=ma.node_tree
    p=nt.nodes['Principled BSDF']
    strip.data.materials[0]=ma
    ports=[]
    # Longitudinal UV in metres, both sets registered to the same head.
    for j in range(2):
        pts=route(j)
        distance=[0.]
        for a,b in zip(pts,pts[1:]): distance.append(distance[-1]+m.dist(a,b)*.001)
        zero=distance[len(pts)//2]
        coords=[(u-zero,v*base.TAPE_WIDTH) for u in distance for v in (0,1)]
        uv=strip.data.uv_layers.new(name=P+('In','Out')[j])
        for k,loop in enumerate(strip.data.loops): uv.data[k].uv=coords[loop.vertex_index]
        node=nt.nodes.new('ShaderNodeUVMap')
        node.uv_map=uv.name
        ports.append(node.outputs[0])
    step=nt.nodes.new('ShaderNodeValue')
    step.label='Tape geometry after cut'
    for i in range(2):
        step.outputs[0].default_value=i
        step.outputs[0].keyframe_insert(data_path='default_value',frame=DATES[i+1])
    uv=blend(nt,step.outputs[0],*ports)
    move=nt.nodes.new('ShaderNodeVectorMath')
    move.operation='SUBTRACT'
    move.label='0.1905 m/s'
    nt.links.new(uv,move.inputs[0])
    for f in DATES:
        move.inputs[1].default_value=(tape_distance(f),0.,0.)
        move.inputs[1].keyframe_insert(data_path='default_value',index=0,frame=f)
    linear(nt)
    if not nt.animation_data.action.name.startswith(P): nt.animation_data.action.name=P+'Web'
    tex=move.outputs[0]
    def slope(field,origin,gain):
        return op(nt,'MULTIPLY',gain,op(nt,'SUBTRACT',field,origin))
    def unit(field):
        return op(nt,'MINIMUM',1.,op(nt,'MAXIMUM',0.,field))
    # The upper and lower margins are rubbed by the guides. Keep the
    # travelling shine broken into runs longer than the shutter travel.
    bands=noise(nt,scaled(nt,tex,(53,134,1)),1,1.35)
    wipe=noise(nt,scaled(nt,tex,(67,1240,1)),1,1.5)
    polished=unit(slope(bands,.404,5.7))
    wear=op(nt,'ADD',op(nt,'MULTIPLY',polished,.526),op(nt,'MULTIPLY',wipe,.474))
    coating=blend(nt,wear,rgb('#221918'),rgb('#825541'))
    # Narrow longitudinal shedding of the binder, varying with the
    # position on the web. The textured back still catches the lamps.
    shed=noise(nt,scaled(nt,tex,(24,2410,1)),1.,1.3)
    stripes=op(nt,'MULTIPLY',unit(slope(shed,.649,9.3)),unit(slope(wipe,.396,4.7)))
    coating=blend(nt,op(nt,'MULTIPLY',.7,stripes),coating,rgb('#402C23'))
    # On the unsupported span a thin polished margin and broken wipe lines
    # move through the heads with the tape, even across the change of radius.
    separate=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tex,separate.inputs[0])
    edge=op(nt,'ABSOLUTE',op(nt,'SUBTRACT',separate.outputs[1],.5*base.TAPE_WIDTH))
    margin=op(nt,'ADD',edge,slope(wipe,.46,.00041))
    mask=unit(slope(margin,.00266,4280))
    track=noise(nt,scaled(nt,tex,(61,287,1)),1,.77)
    rubbed=unit(slope(track,.515,11.9))
    abrasion=op(nt,'MULTIPLY',mask,op(nt,'ADD',.065,op(nt,'MULTIPLY',.719,rubbed)))
    nt.links.new(blend(nt,abrasion,coating,rgb('#D9CDB5')),p.inputs['Base Color'])
    nt.links.new(op(nt,'SUBTRACT',.541,op(nt,'MULTIPLY',wear,.458)),p.inputs['Roughness'])
    # Raking light catches a wavering bevel of clear binder and an
    # intermittent streak on the moving web. Use longitudinal coordinates.
    p.inputs['Coat Weight'].default_value=.284
    p.inputs['Coat Roughness'].default_value=.162
    high=blend(nt,.36,blend(nt,.5,wipe,shed),track)
    emboss(nt,p,high,.036,.61)

def route(state):
    curves=[]
    for j,(gx,gy) in enumerate(GUIDES):
        x,y,z=xyz(base.REELS[j])
        r=1000*base.WIND[state][j]
        dx,dy=gx-x,gy-y
        a=m.atan2(dy,dx)+(2*j-1)*m.acos((r-GUIDE_R)/m.hypot(dx,dy))
        pts=[(x+r*cos(a),y+r*sin(a))]
        for k in range(N_TANGENT_STEPS+1):
            t=a+(-pi/2-a)*k/N_TANGENT_STEPS
            pts.append((gx+GUIDE_R*cos(t),gy+GUIDE_R*sin(t)))
        curves.append(pts)
    # Keep the common middle registered even after adding span samples.
    return curves[0]+[(x,RUN_Y) for x in range(-176,177,4)]+curves[1][::-1]

def tape():
    def verts(state):
        return [(x,y,MID+dz*TW*.5) for x,y in route(state) for dz in (-1,1)]
    v=verts(0)
    strip=mesh('Quarter inch',v,[(i,i+2,i+3,i+1) for i in range(0,len(v)-2,2)],'Oxide')
    strip.shape_key_add(name='Early')
    shift=strip.shape_key_add(name='After cut')
    strip.data.shape_keys.name=P+'Tangents'
    for pt,co in zip(shift.data,verts(1)): pt.co=metres(co)
    for i in range(2):
        shift.value=i
        shift.keyframe_insert(data_path='value',frame=DATES[i+1])
    linear(strip.data.shape_keys)
    web_tension(strip)
    ribbon_material(strip)
    solid=strip.modifiers.new('Polyester','SOLIDIFY')
    solid.thickness=.000026
    solid.offset=1

def oxide_dust():
    # Faint brown residue flung off the supply guide. Stay between the
    # velocity selector and the threading path, out of the moving ribbon.
    v,f=[],[]
    for i in range(141):
        s=rng.random()
        x=-178+30*s+rng.gauss(0,1.8)
        y=RUN_Y-8.59-s*(2.37+rng.gauss(0,3.08))
        a=rng.random()*pi
        r=rng.uniform(.08,.52)*(1-.38*s)
        k=len(v)
        for j in range(4):
            u=a+j*pi/2
            v.append((x+2*r*cos(u),y+r*sin(u),D+.051+r*.1))
        f.append((k,k+1,k+2,k+3))
    mesh('Oxide dust',v,f,'Chocolate')

def pinch_track():
    # Pressed nitrile. The edges of the stock have worked two narrow
    # lines through the ingrained oxide. A satiny band passes between.
    ma=material('Nitrile','#262223',.0,.57)
    nt=ma.node_tree
    p=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def sub(a,b):return op(nt,'SUBTRACT',a,b)
    def mul(a,b):return op(nt,'MULTIPLY',a,b)
    def cap(a):return op(nt,'MINIMUM',1.,op(nt,'MAXIMUM',0.,a))
    grit=noise(nt,uv,1390,2.34)
    spots=noise(nt,uv,82.5,2.7)
    axe=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv,axe.inputs[0])
    h=op(nt,'ABSOLUTE',mul(1000.,axe.outputs[2]))
    contact=sub(sub(h,.28),mul(.44,grit))
    rub=cap(mul(3.75,sub(2.76,contact)))
    bank=cap(mul(2.1,sub(.89,op(nt,'ABSOLUTE',sub(contact,3.26)))))
    basecolour=blend(nt,grit,rgb('#131416'),rgb('#323238'))
    graphite=blend(nt,spots,rgb('#151316'),rgb('#41302C'))
    track=blend(nt,rub,basecolour,graphite)
    nt.links.new(blend(nt,mul(bank,spots),track,rgb('#784B32')),p.inputs['Base Color'])
    micro=sub(.78,mul(.32,spots))
    nt.links.new(sub(micro,mul(.324,rub)),p.inputs['Roughness'])
    emboss(nt,p,sub(grit,mul(.82,rub)),.077,.54)

def retainers(p,side):
    # Hardened split retainer riding in the collar. Catch the cross-light
    # at the leading edge of the split, with one pinhole in each ear.
    turn=(-1.16 if side<0 else 2.42)
    v,f=[],[]
    n=64
    for i in range(n+1):
        a=turn+.146+(tau-.292)*i/n
        q=7.318+.906*m.exp(-(min(i,n-i)/3.1)**2)
        for r,z in ((5.08,6.837),(q,6.837),(q,7.139),(5.08,7.139)):
            v.append(polar(r,a,z))
        if i:
            for j in range(4):
                k=i*4+j
                h=i*4+(j+1)%4
                f.append((k-4,k,h,h-4))
    h=4*n
    f.extend([(0,1,2,3),(h+3,h+2,h+1,h)])
    mesh('Circlip',v,f,'Iron' if side<0 else 'Burnish',parent=p,b=.071)
    for e in (-1,1):
        cyl('Pin recess',polar(6.46,turn+e*.282,7.13),.69,.093,'Black',.029,p,16)
    # Broken arc of oxide at one edge. It follows the drum even
    # though the screw holding the bearing down is stationary.
    for j in range(3):
        a=turn+j*2.215
        wear_arc('Transfer',(0,0,6.887+j*.008),8.87,a,a+.48+j*.52,
                 (.57,.26,.71)[j],'Chocolate' if j!=1 else 'Nickel',p,21)

def rollers():
    pinch_track()
    for sign,(x,y) in zip((-1,1),GUIDES):
        # Guide arm and fixed journal. The bolt is independent of the drum.
        block('Arm',(x-sign*10.5,y-1.5,D+2.53),(34,12.5,5.4),'Burnish',2.03,
              rot=(0,0,.14*sign))
        turned('Heel',(x,y,D),[(11.21,-.1),(12.2,.8),(12.2,5.68),(10.35,6.76),
                (9.58,6.96),(9.58,14.26),(9.06,15.41),(7.96,16.3)],'Iron')
        cyl('Guide post',(x,y,MID-1),4.37,18.64,'Nickel',.28)
        guide=obj('Tension',loc=(x,y,MID))
        cyl('Guide',ZERO,GUIDE_R,9.33,'Chrome',.21,guide,96)
        for dz in (-5.67,5.67):
            turned('Collar',(0,0,dz),[(10.59,-1.14),(11.46,-.86),(11.58,-.46),
                    (11.58,.57),(11.11,1.04),(10.4,1.19),(4.83,1.19),
                    (4.53,.86),(4.53,-1.14)],'Burnish',guide,84,closed=True)
        ring('High polish',(0,0,6.91),9.39,10.14,.129,'Chrome',guide,80)
        retainers(guide,sign)
        screw('Journal',(x,y,MID+8.25),3.5)
        spin(guide,lambda f:tape_distance(f)*1000/GUIDE_R)
    block('Pinch carrier',(-20,-277,D+2.84),(34,13.3,6.03),'Iron',2.,
          rot=(0,0,.154))
    for i,(r,tag,m1) in enumerate(((5,'Capstan','Chrome'),(11,'Pinch','Nitrile'))):
        x,y= -9,RUN_Y+(1-2*i)*r
        p=obj(tag,loc=(x,y,MID))
        cyl('Bushing',(x,y,MID-17),r+1,13,'Iron',.44)
        cyl('Roll',ZERO,r,23,m1,.49,p,n=84)
        if i:
            ring('Retainer',(0,0,11.57),4.92,8.68,.31,'Iron',p,72)
            cyl('Axle',(x,y,MID+11.74),5.94,2.1,'Nickel',.49)
            screw('Keeper',(x,y,MID+12.72),2.69)
        else:
            ring('Turned edge',(0,0,11.57),3.51,4.41,.2,'Burnish',p)
            cyl('Dimple',(0,0,11.55),.91,.16,'Iron',.031,p)
        spin(p,lambda f:(1-2*i)*tape_distance(f)*1000/r)
    oxide_dust()

def headstack():
    # Recesses leave the strip itself visible, running in front of the three
    # pole faces. The bridge over them is isolated by hard rubber washers.
    block('Base',(-82,-246,D+5.39),(119,44.5,11.2),'Hammered',2.3)
    for i,x in enumerate((-116,-84,-52)):
        block('Pole shoe',(x,RUN_Y+10.76,MID-3.45),(18,21,20.7),'Burnish',2.)
        # Bright rounded cheeks flank the gap. The apex of each crown
        # meets the oxide on the flat run between the two guides.
        block('Ferrite',(x,RUN_Y+.49,MID),(11,.92,11.54),'Black',.37)
        block('Gap',(x,RUN_Y+.045,MID),(.33,.08,10.93),'Black',.034)
        for s in (-1,1):
            block('Pole face',(x+2.21*s,RUN_Y+.188,MID),
                  (3.92,.376,11.18),'Rim',.176,segments=3)
        block('Head foot',(x,RUN_Y+10.46,D+11.51),(21.7,23.95,1.31),
              'Nickel',.45,segments=3)
        block('Rebate',(x,RUN_Y+.26,MID-8.27),(14.77,1.36,2.59),
              'Iron',.49)
        for s in (-1,1):
            cyl('Head pin',(x+5.15*s,RUN_Y-.38,MID-8.22),.763,.52,
                'Brushed trim',.203,rot=FACE,n=24)
        block('Clip',(x,-249,-394),(20.62,12.96,1.68),'Nickel',.64)
    for x in (-132,-31):
        cyl('Stud',(x,-251,-402),4.96,21,'Iron',.52)
        ring('Damper',(x,-251,-393.3),2.7,6.5,1.92,'Black')
    block('Shield',(-82,-246,MID+10),(118,42,8),'Hammered',2.1,segments=4)
    block('Shield trim',(-82,-267.04,MID+10.3),(114.1,.82,2.89),'Brushed trim',.37)
    block('Lower rail',(-82,-267.9,D+8.21),(114.9,.88,1.2),'Black',.228)
    for x in (-132,-31): screw('Bridge screw',(x,-251,MID+13.92),2.88)
    block('Lift',(-82,-266,MID+11.52),(28,5.2,3.64),'Black',.89)
    for j in range(3):
        block('Lift ribs',(-82,-267.55+1.39*j,MID+13.56),(22,.63,.53),'Carbon',.233)
    for k in range(2):
        x=-53+11*k
        y=-207-7*k
        lead=cubic_path((x,-245,-400),[
            ((x+7,-233,-404),(x+11,-224,-417),(x+17,-219,-417.6)),
            ((x+22,-215,-417.6),(x+24,y,-412),(x+24,y,-424))],10)
        line('Pigtail',lead,1.66,'Wire' if k else 'Rubber')
        cyl('Ferrule',(x+24,y,D+1.14),3.73,2.75,'Black',.68)
        ring('Grommet',(x+24,y,D+2.42),2,2.85,.76,'Iron')

def symbol(parent,j):
    # Inlaid transport marks scaled for the foreshortened view of the keys.
    shade='Ivory' if j==4 else 'Black'
    if j==4:
        cyl('Record dot',(0,0,7.017),3.84,.094,shade,.035,parent,36)
    elif j==2:
        stamp('Square',(0,0,7.024),rr(7.88,7.94,.76,3),.11,shade,.032,parent)
    else:
        s=-1 if j==0 else 1
        for q in ((-.27,) if j==3 else (-3.21,3.21)):
            a=7.92 if j==3 else 5.92
            shape=[(s*q-s*a*.5,-5.09),(s*q+s*a*.5,0),(s*q-s*a*.5,5.09)][::s]
            stamp('Arrow',(0,0,7.032),shape,.115,shade,.03,parent)

def rocker(p,j):
    # Moulded key with a projecting toe. The broad flat on top takes the
    # filled legend, the two narrow radii along the toe catch the slot.
    shade=('Key','Spare','Key','Play cap','Red')[j]
    yz=[(-15.2,-6.68),(15.6,-6.68),(17.15,4.69),(15.77,7.),
        (-15.92,7.),(-17.9,5.40),(-17.9,3.49),(-15.66,2.88)]
    v=[(s*(11.36-.036*(z+6.68)),y,z) for s in (-1,1) for y,z in yz]
    n=len(yz)
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    f.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    mesh('Cap',v,f,shade,parent=p,b=.77,segments=4)
    block('Skirt',(0,0,-6.5),(21.24,31.1,2.34),'Carbon',.91,p)
    symbol(p,j)

def keys():
    block('Keyway',(-103,-309,D+3.8),(145,43,8.41),'Hammered',2.65)
    block('Recess',(-103,-309,D+6.7),(122.1,39.2,4.16),'Black',1.6)
    plate('Switch escutcheon',(-103,-309,D+8.68),rr(144,42.6,3.75),1.98,
          'Satin steel',.36,holes=[rr(120.4,37.4,1.81)])
    plate('Key guide',(-103,-309,D+10.06),rr(123,39.52,2.83),1.57,
          'Carbon',.37,holes=[rr(119.57,37.42,1.81)])
    # Played and armed. The more frequently used caps have a thumb polish.
    for j,key in enumerate(KEYS):
        x=-151+24*j
        down=j>2
        p=obj(key,loc=(x,-309,D+(11.7 if down else 16.4)+rng.uniform(-.17,.19)),
              rot=((.059 if down else .152)+rng.uniform(-.006,.005),
              .009 if j==0 else 0.,rng.uniform(-.012,.012)))
        block('Plunger',(x,-308,D+7),(17.7,27.23,13.43),'Black',1.3)
        rocker(p,j)
        if down:
            # The cap edge has been burnished on the return stroke.
            pts=[(-9.8+k*.96,-15.25+.16*sin(k/4.),7.037) for k in range(19)]
            widths=[.64*sin(k*pi/18)**.43*rng.uniform(.81,1.14) for k in range(19)]
            streak('Thumb polish',pts,widths,'Worn red' if j==4 else 'Rub',p)
            a=(-1.94,-1.32)[j-3]
            wear_arc('Bright corner',(0,-5,7.02),10.5,a-.345,a+.15,.38,
                     'Fibre' if j==4 else 'Rub',p,19,.18)
            wear_arc('Polish',(0,-4.7,7.064),10.27,a-.61,a+.52,1.03,
                     'Worn red' if j==4 else 'Rub',p,41,.13)
    block('Edging',(-103,-330.37,D+8.66),(137.25,.92,1.99),'Rim',.446)
    for x in (-170,-36):
        screw('Switch fixing',(x,-312,D+9.64),2.83)

def gain_skirt(p):
    vertices,faces=[],[]
    for j in range(41):
        a=deg(35+2.75*j)
        r1=19.67 if j%4 else 18.1
        k=len(vertices)
        for angle,r in ((a-.009,r1),(a-.009,21.59),(a+.009,21.59),(a+.009,r1)):
            vertices.append(polar(r,angle,4.68))
        faces.append((k,k+1,k+2,k+3))
    mesh('Ticks',vertices,faces,'Ivory',parent=p)

def knurl(parent,r,h,mid,count):
    v,f=[],[]
    for index in range(count):
        a=tau*index/count
        for j in range(3):
            k=len(v)
            t=a+tau*(j-1)/count/3.
            radius=r+(.25 if j==1 else -.205)
            v.extend([polar(radius,t,mid+z) for z in (-h/2,h/2)])
            if j: f.append((k-2,k,k+1,k-1))
    return mesh('Flutes',v,f,'Carbon',parent=parent)

def controls():
    keys()
    for i,x in enumerate((-208,182,226)):
        p=obj(('Speed','Level A','Level B')[i],loc=(x,-308,D))
        r=25.7 if not i else 21.95
        cyl('Control rim',(0,0,1.91),r,4.63,'Iron',.66,p,n=96)
        cyl('Scale',(0,0,4.02),r-.28,1.14,'Black',.37,p,n=92)
        cyl('Grip',(0,0,11.33),15,14.77,'Carbon',1.26,p,n=84)
        knurl(p,15.,9.2,11,72)
        cyl('Crown',(0,0,18.53),12,1.41,'Burnish',.42,p,n=76)
        ring('Bead',(0,0,19.25),10.97,11.34,.079,'Rim',p)
        a=(1.05,1.58,1.8)[i]
        block('Index',polar(10.78,a,19.32),(7.72,1.24,.44),'Ivory',.135,p,(0,0,a))
        if not i:
            ring('Large circle',polar(20.9,a,4.67),2.86,3.74,.18,'Ivory',p)
            ring('Small circle',polar(20.9,pi-a,4.67),1.44,2.24,.18,'Ivory',p)
            legend(p,polar(20.77,pi/2,4.73),'0',4.17,'Ivory')
        else: gain_skirt(p)


def stock(name,dark,hot,age):
    """Ivory stock lit from the ends of the glass, with a little paper tooth."""
    ma=MAT[name]
    p=ma.node_tree.nodes['Principled BSDF']
    nt=ma.node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    comps=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv,comps.inputs[0])
    # coordinates relative to the 57 x 32 dial
    def delta(q,c,s):
        t=op(nt,'SUBTRACT',q,c)
        return op(nt,'MULTIPLY',s,t)
    u=delta(comps.outputs[0],0,35.08)
    v=delta(comps.outputs[1],.001,62.5)
    absu=op(nt,'ABSOLUTE',u)
    absv=op(nt,'ABSOLUTE',v)
    edge=op(nt,'MAXIMUM',absu,absv)
    vignette=op(nt,'POWER',edge,6.)
    spotx=delta(absu,.842 if name=='ScaleA' else .812,4.13)
    spoty=delta(v,-.31 if name=='ScaleA' else .29,1.38)
    sqdist=op(nt,'ADD',op(nt,'MULTIPLY',spotx,spotx),op(nt,'MULTIPLY',spoty,spoty))
    hotend=op(nt,'DIVIDE',1.,op(nt,'ADD',1.,sqdist))
    tooth=noise(nt,uv,1440,2.)
    stain=noise(nt,uv,102 if name=='ScaleA' else 137,3.)
    core=op(nt,'ADD',.721,op(nt,'MULTIPLY',hotend,1.59))
    gain=op(nt,'MAXIMUM',.05,op(nt,'SUBTRACT',core,op(nt,'MULTIPLY',vignette,.592)))
    gain=op(nt,'ADD',gain,delta(tooth,.5,.51))
    gain=op(nt,'ADD',gain,delta(stain,.5,age))
    gain=op(nt,'ADD',gain,delta(u,0,(-.27 if name=='ScaleA' else .32)*age))
    color=blend(nt,op(nt,'MULTIPLY',gain,.74),rgb(dark),rgb(hot))
    x2=op(nt,'MULTIPLY',u,8.)
    y2=delta(v,-.489,4.5)
    distance=op(nt,'ADD',op(nt,'MULTIPLY',x2,x2),op(nt,'MULTIPLY',y2,y2))
    halo=op(nt,'DIVIDE',.71,op(nt,'ADD',1.,distance))
    nt.links.new(blend(nt,halo,color,rgb('#FF3018')),p.inputs['Emission Color'])
    gain=filament(nt,name,u,v,gain,stain)
    gain=op(nt,'ADD',gain,op(nt,'MULTIPLY',.81,halo))
    nt.links.new(op(nt,'MULTIPLY',gain,p.inputs['Emission Strength'].default_value),p.inputs['Emission Strength'])

def op(nt,kind,a,b=None):
    M=nt.nodes.new('ShaderNodeMath')
    M.operation=kind
    for i,v in enumerate((a,b)):
        if v is None: continue
        if isinstance(v,(float,int)): M.inputs[i].default_value=v
        else: nt.links.new(v,M.inputs[i])
    return M.outputs[0]

def blend(nt,t,a,b):
    node=nt.nodes.new('ShaderNodeMixRGB')
    for i,v in enumerate((t,a,b)):
        if isinstance(v,(int,float,tuple,list)): node.inputs[i].default_value=v
        else: nt.links.new(v,node.inputs[i])
    return node.outputs[0]

def noise(nt,uv,freq,detail):
    n=nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=freq
    n.inputs['Detail'].default_value=detail
    nt.links.new(uv,n.inputs['Vector'])
    return n.outputs['Fac']

def crystal():
    # Cast acrylic, optically clear in the middle, radius around its lip.
    # Transparent to shadow rays so that it doesn't black out the card.
    ma=material('Acrylic','#E4F5FA',.0,.041)
    nt=ma.node_tree
    glass=nt.nodes.new('ShaderNodeBsdfGlass')
    glass.inputs['Color'].default_value=(.985,.975,.951,1)
    glass.inputs['Roughness'].default_value=.031
    glass.inputs['IOR'].default_value=1.487
    fil=nt.nodes.new('ShaderNodeBsdfTransparent')
    fil.inputs[0].default_value=(.963,.956,.937,1)
    path=nt.nodes.new('ShaderNodeLightPath')
    mx=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(path.outputs['Is Shadow Ray'],mx.inputs[0])
    nt.links.new(glass.outputs[0],mx.inputs[1])
    nt.links.new(fil.outputs[0],mx.inputs[2])
    nt.links.new(mx.outputs[0],nt.nodes['Material Output'].inputs[0])
    # Small moulded indicator covers. A little scattering in the coloured
    # acrylic lets the filament fill the lens while the rim stays dark red.
    ma=material('Ruby','#A70904')
    nt=ma.node_tree
    gem=nt.nodes.new('ShaderNodeBsdfGlass')
    gem.inputs['Color'].default_value=(.989,.53,.34,1)
    gem.inputs['Roughness'].default_value=.143
    gem.inputs['IOR'].default_value=1.47
    nt.links.new(gem.outputs[0],nt.nodes['Material Output'].inputs[0])


def legend(parent,loc,txt,size,mat='Print',a=0):
    font=bpy.data.curves.new(P+'Legend','FONT')
    font.align_x='CENTER'
    font.align_y='CENTER'
    font.body=txt
    font.size=size*.001
    font.resolution_u=4
    font.materials.append(MAT[mat])
    return obj('Legend',font,loc,parent,(0,0,a))

def angle(db):
    # Moving coil is linear in voltage. 0 VU is 70.8% of a +3 scale.
    return (10**((db-3)*.05)-.5)*2.094

def dial_point(a,r,h):
    return (r*SCALE_RATIO*sin(a),r*SCALE_RATIO*cos(a)-13.58,h)

def scale(parent):
    black,red=([],[]),([],[])
    def tick(group,a,b,ri,ro,level=1.554,n=1):
        verts,faces=group
        for i in range(n+1):
            t=a+(b-a)*i/n
            k=len(verts)
            verts.extend([dial_point(t,r,level) for r in (ri,ro)])
            if i: faces.append((k-2,k-1,k+1,k))
    cut=angle(0)
    tick(black,-pi/3,cut,22.45,22.96,n=74)
    tick(red,cut,pi/3,22.42,23.99,n=52)
    # Graduations: a logarithmic main scale and voltage percentages below it.
    for db in (-20,-15,-10,-9,-8,-7,-6,-5,-4,-3,-2,-1,0,.5,1,1.5,2,2.5,3):
        a=angle(db)
        major=db in (-20,-10,-7,-5,-3,-2,-1,0,1,2,3)
        width=(.012 if db in (-3,0) else .008) if major else .0058
        tick(black if db<0 else red,a-width,a+width,22.42,
             24.94 if major else 24.28,1.56)
        if major:
            text=str(abs(db)) if db!=-20 else '-20'
            legend(parent,dial_point(a,27.12,1.56),text,
                   3.79 if db in (0,-3) else 3.31,'Print' if db<0 else 'Scarlet',-a)
    tick(black,-pi/3,cut,20.7,20.97,n=74)
    for percent in range(0,101,5):
        a=-pi/3+(cut+pi/3)*percent*.01
        tick(black,a-.006,a+.006,19.8 if percent%10 else 19.23,20.72,1.56)
        if percent%20==0:
            legend(parent,dial_point(a,17.71,1.56),str(percent),2.15,'Print',-a)
    mesh('Log scale',*black,'Print',parent=parent)
    mesh('Overload',*red,'Scarlet',parent=parent)
    legend(parent,(-12.2,-8.75,1.56),'VU',4.25)
    legend(parent,(12.6,-8.75,1.56),'dB',2.95)
    legend(parent,(15.71,-2.01,1.56),'+',4.35,'Scarlet')
    legend(parent,(-18.69,-5.32,1.56),'-',4.25)
    for sign in (-1,1):
        cyl('Rivet',(sign*23,-11.,1.625),.85,.24,'Nickel',.065,parent,20)

def needle(parent,j):
    pivot=obj(('Signal','Timebase')[j],loc=(0,-13.58,2.35),parent=parent)
    stamp('Vane',(0,0,0),[(.49,-3.8),(.49,4.7),(.29,8.5),(.222,24.2),
        (-.222,24.2),(-.29,8.5),(-.49,4.7),(-.49,-3.8)],.19,'Print',.055,pivot)
    block('Counterweight',(0,-2.77,0),(3.28,2.65,.79),'Iron',.28,pivot)
    turned('Bearing cup',ZERO,[(2.24,.48),(2.21,.88),(2.05,1.17),
           (1.86,1.29),(1.75,1.26),(1.52,.95),(1.52,.6)],'Rim',pivot,56,closed=True)
    cyl('Bobbin',(0,0,.07),2.38,1.37,'Carbon',.31,pivot)
    cyl('Bearing',(0,0,.77),1.14,.36,'Nickel',.1,pivot,32)
    cyl('Jewel',(0,0,1),.59,.21,'Black',.05,pivot,24)
    # A near-steady carrier and the more active science channel. Damp the
    # rectifier peaks, and give the two movements different return speeds.
    g=random.Random(SEED+12+j)
    motion=velocity=0.
    for f in range(-30,N_METER_SAMPLES):
        t=f/base.FPS
        if j:
            u=.36*sin(7.4*t+.32)+.23*sin(15.7*t)+.34*cos(3.67*t)
            # short dips against the time code, with a little overshoot
            u-=1.78*m.exp(-((t%2-.88)/.126)**2)
        else:
            t+=.538
            u=.88*sin(6.3*t+.12*sin(2*t))+.41*sin(13.25*t+.75)+.34*cos(1.7*t)
            u+=.21*cos(24.92*t+.66*sin(3.34*t))
        u+=g.gauss(0,.61 if j else .81)
        velocity=.53*velocity+.273*(u-motion)
        motion+=velocity
        if f>=-5:
            pivot.rotation_euler.z=-angle(-3+motion)
            pivot.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
    base.sequence(pivot)

def lens_z(y):
    return 8.02+LENS_RISE*(1.-(y/16.295)**2)

def record_lens(parent,j):
    # Small ruby pilot set in the crystal, clear of the pointer behind.
    seat=obj('Indicator',loc=(0,-7,lens_z(-7)),parent=parent,
             rot=(m.atan(14*LENS_RISE/16.295**2),0,(-.47,.19)[j]))
    cyl('Lamp ferrule',(0,0,-.99),2.28,2.67,'Black',.13,seat,48)
    turned('Eyelet',ZERO,[(2.39,-.16),(2.45,.12),(2.34,.45),
            (2.07,.56),(1.92,.37),(1.91,.02)],'Rim',seat,56,closed=True)
    ring('Lamp gasket',(0,0,.46),1.69,1.99,.36,'Carbon',seat,48)
    turned('Pilot edge',ZERO,[(1.76,.22),(1.81,.64),(1.76,.85),(1.49,.94),
           (1.37,.8),(1.34,.51)],'Garnet',seat,56,closed=True)
    cyl('Record lamp',(0,0,.54),1.48,.385,'Lens',.113,seat,56)
    # Slender filament between two supports, seen through a domed jewel.
    line('Filament',[(-.62,-.14,.732),(-.44,.129,.827),(-.14,.24,.851),
         (.31,.20,.846),(.56,.08,.812),(.69,-.15,.726)],.164,'Filament',seat)
    turned('Jewel cover',ZERO,[(1.51,.933),(1.62,1.17),(1.61,1.42),
        (1.46,1.72),(1.17,1.95),(.836,2.11),(.51,2.19),(.21,2.218)],
        'Ruby',seat,56)

def bowed_window(parent):
    # A cylindrically crowned front and a plane back. Each horizontal
    # section runs from one rounded corner to the opposite one.
    v,f,normals=[],[],[]
    corner=2.78
    x0,y0=29.07-corner,16.295-corner
    steps=12
    ys=[(-y0,(i/steps-1)*pi/2) for i in range(steps)]
    ys.extend((y0*(i/16-1),0.) for i in range(32))
    ys.extend((y0,i/steps*pi/2) for i in range(steps+1))
    n=2*len(ys)
    for front in (False,True):
        for j in range(8):
            offset=len(v)
            a=(j/7-int(not front))*pi/2
            r=corner-.76*(1-cos(a))
            for side in (1,-1):
                for cy,t in ys[::side]:
                    x,y=side*(x0+r*cos(t)),cy+r*sin(t)
                    height=lens_z(y)-.76 if front else 5.28+.76
                    v.append((x,y,height+.76*sin(a)))
                    slope=2*LENS_RISE*y/16.295**2 if front else 0.
                    normals.append(Vector((side*cos(t)*cos(a),
                                           sin(t)*cos(a)+slope*sin(a),sin(a))).normalized())
            if offset:
                for i in range(n):
                    l,h=offset+i,offset+(i+1)%n
                    f.append((l-n,h-n,h,l))
    for i in range(len(ys)-1):
        q=(i,i+1,n-2-i,n-1-i)
        f.extend([q[::-1],tuple(offset+k for k in q)])
    win=mesh('Window',v,f,'Acrylic',parent=parent)
    win.data.polygons.foreach_set('use_smooth',[True]*len(f))
    win.data.normals_split_custom_set_from_vertices(normals)

def bubble(parent):
    bowed_window(parent)
    plate('Light well',(0,0,3.23),rr(58.37,32.83,2.9),3.74,'Nickel',.24,
          parent,holes=[rr(57.36,31.73,2.54)],segments=3)
    # The inside edges of this small channel reflect the paper and
    # make a thin line of light behind the glass as the camera passes.
    for s in (-1,1):
        block('Sill reflector',(s*14.41,-15.68,3.47),(23.16,.55,2.48),
              'Nickel',.24,parent,(deg(25),0,0))


def meter(j):
    x,y,z=xyz(base.VU[j])
    p=obj('Meter',loc=(x,y,z),rot=(deg(71.4 if j else 69.55),.009 if j else -.003,-.007 if j else .004))
    block('Stand',(x,y+4,D+9),(61,27,18),'Carbon',1.7)
    block('Housing',(0,0,-8.1),(66,38.7,18.8),'Carbon',2.65,p,segments=4)
    stamp('Diffuser',(0,0,1.1),rr(59.2,34.1,2.6),.7,('ScaleA','ScaleB')[j],.19,p)
    plate('Surround',(0,0,2.9),rr(67.5,40,4),6.48,'Black',.6,p,
          holes=[rr(58.3,32.78,2.89)],segments=3)
    plate('Step',(0,0,6.22),rr(66.3,39.1,3.6),.93,'Satin steel',.35,p,
          holes=[rr(64.13,36.97,3.02)])
    plate('Inlay',(0,0,6.32),rr(59.58,33.91,3.27),.53,'Burnish',.235,p,
          holes=[rr(58.31,32.79,2.93)])
    plate('Fillet',(0,0,5.02),rr(58.15,32.82,2.92),.47,'Black',.10,p,
          holes=[rr(57.13,31.89,2.41)])
    bubble(p)
    scale(p)
    needle(p,j)
    record_lens(p,j)
    dial_fittings(p,j)
    # Warm spill through the backs of the meters. LIFE supplies the cold light.
    source=(base.SLOT[0]+(.022,.122)[j],-.291,-.356)
    target=(base.SLOT[0]+(-.186,.137)[j],(-.126,-.058)[j],base.REEL_TOP)
    lamp=base._area(P+'LAMP_Dial_'+str(j+1),source,target,
            VU_WATTS[j],.057,.032,(1,.354,.122),collection=COLL)
    lamp.data.spread=(1.47,1.52)[j]
    lamp.data.cycles.max_bounces=1

def scaled(nt,uv,axes):
    n=nt.nodes.new('ShaderNodeVectorMath')
    n.operation='MULTIPLY'
    nt.links.new(uv,n.inputs[0])
    n.inputs[1].default_value=axes
    return n.outputs['Vector']

def radius(nt,uv):
    n=nt.nodes.new('ShaderNodeVectorMath')
    n.operation='LENGTH'
    nt.links.new(scaled(nt,uv,(1,1,0)),n.inputs[0])
    return n.outputs['Value']

def emboss(nt,p,h,dist,strength):
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=strength
    b.inputs['Distance'].default_value=dist*.001
    nt.links.new(h,b.inputs['Height'])
    nt.links.new(b.outputs[0],p.inputs['Normal'])

def brushed(name,radial,amount):
    ma=MAT[name]
    nt=ma.node_tree
    p=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    r=radius(nt,uv)
    # A faint turning pattern over rolled alloy stock. The latter rotates
    # with its reel, so the return from the optics sweeps through the grain.
    turning=noise(nt,r,2180,1.45)
    roll=noise(nt,scaled(nt,uv,(46.,2710.,1430.)),1.,1.65)
    tooth=blend(nt,radial,roll,turning)
    if name in ('Silver','Mist'):
        # Some wider combs of the brush are still resolved during the half
        # frame of travel, especially when a spoke is normal to the return.
        drag=noise(nt,scaled(nt,uv,(18.,603.,175.)),1.,2.25)
        lapped=noise(nt,r,622.,1.62)
        passes=blend(nt,.69 if name=='Mist' else .46,drag,lapped)
        tooth=op(nt,'ADD',tooth,op(nt,'MULTIPLY',1.21 if name=='Mist' else .93,op(nt,'SUBTRACT',passes,.5)))
    stain=noise(nt,uv,52,3.4)
    patina=noise(nt,uv,159,2.2)
    d=op(nt,'SUBTRACT',tooth,.5)
    micro=op(nt,'MULTIPLY',d,.302*amount)
    mix=op(nt,'ADD',micro,op(nt,'MULTIPLY',op(nt,'SUBTRACT',stain,.48),.276))
    nt.links.new(op(nt,'ADD',p.inputs['Roughness'].default_value,mix),p.inputs['Roughness'])
    c=ma.diffuse_color
    weight=op(nt,'ADD',op(nt,'MULTIPLY',patina,.30),op(nt,'MULTIPLY',tooth,.70))
    spread=.427 if name=='Mist' else .283
    albedo=blend(nt,weight,tuple(x*(.98-spread) for x in c),tuple(x*(.98+spread) for x in c))
    nt.links.new(albedo,p.inputs['Base Color'])
    # Tangent up the rim of a lathe cut. Keep the streak narrow on the blades.
    p.inputs['Anisotropic'].default_value=.43 if radial>.6 else .26
    tangent=nt.nodes.new('ShaderNodeTangent')
    tangent.direction_type='RADIAL'
    tangent.axis='Z'
    nt.links.new(tangent.outputs[0],p.inputs['Tangent'])
    emboss(nt,p,tooth,.057,.286*amount)
    if name in ('Silver','Mist'):
        skinned_metal(name,name=='Mist',uv,patina,stain,r)

def handle_resin():
    # Pressed phenolic. The ends of the three ears have been buffed by
    # fingers. The recessed material retains the powder of machining.
    ma=material('Phenolic','#292629',.063,.39)
    nt=ma.node_tree
    p=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def mul(a,b):return op(nt,'MULTIPLY',a,b)
    def add(a,b):return op(nt,'ADD',a,b)
    def sub(a,b):return op(nt,'SUBTRACT',a,b)
    def cap(a):return op(nt,'MINIMUM',1.,op(nt,'MAXIMUM',0.,a))
    fine=noise(nt,uv,1235,1.32)
    pores=noise(nt,scaled(nt,uv,(193.,193.,327.)),1.,2.21)
    rub=cap(mul(182,sub(radius(nt,uv),.0107)))
    # Mottled polish and fine grain. Keep the warm reflection of the
    # meter lights, broken by duller patches on the high parts only.
    smooth=mul(rub,cap(add(.037,mul(1.66,pores))))
    resin=blend(nt,fine,rgb('#14151A'),rgb('#3D3534'))
    patina=cap(mul(4.11,sub(add(pores,mul(.32,fine)),.787)))
    nt.links.new(blend(nt,mul(patina,.498),resin,rgb('#5E4A3D')),p.inputs['Base Color'])
    rough=add(add(.198,mul(.291,pores)),mul(.127,fine))
    nt.links.new(sub(rough,mul(.186,smooth)),p.inputs['Roughness'])
    emboss(nt,p,add(fine,mul(.74,patina)),.047,.57)

def surfaces():
    handle_resin()
    for name,r,q in [('Silver',.4,1.),('Mist',.54,1.18),('Rim',.77,.77),
                     ('Burnish',.91,.68),('Nickel',.97,.74)]:
        brushed(name,r,q)


def paint():
    """The blue-grey instrument enamel. Wear follows the actual curved
    punched edge, heaviest where the case has knocked both lower corners."""
    ma=MAT['Blue']
    nt=ma.node_tree
    p=nt.nodes['Principled BSDF']
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    axes=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv,axes.inputs[0])
    x,y=axes.outputs[0],axes.outputs[1]
    def add(a,b): return op(nt,'ADD',a,b)
    def mul(a,b): return op(nt,'MULTIPLY',a,b)
    def sub(a,b): return op(nt,'SUBTRACT',a,b)
    def ab(a): return op(nt,'ABSOLUTE',a)
    def mx(a,b): return op(nt,'MAXIMUM',a,b)
    def mn(a,b): return op(nt,'MINIMUM',a,b)
    def positive(a): return mx(a,0.)
    def clip(a): return mn(1.,positive(a))
    def length(a,b): return op(nt,'SQRT',add(mul(a,a),mul(b,b)))
    def bump_band(a,r,w):
        return clip(mul(1./w,sub(r,ab(a))))
    # SDF in mm in the plate's own XY plane
    x=mul(x,1000.)
    y=sub(mul(y,1000.),CZ-(Z0+Z1)*.5)
    dx=sub(ab(x),W*.5-11)
    dy=sub(ab(y),H*.5-11)
    sd=add(length(positive(dx),positive(dy)),mn(mx(dx,dy),0))
    sd=sub(sd,11.)
    chip=noise(nt,uv,214,4.5)
    grit=noise(nt,uv,2370,2.7)
    grain=noise(nt,uv,579,3.5)
    fleck=add(mul(4.63,sub(chip,.5)),add(mul(2.06,sub(grain,.5)),mul(.92,sub(grit,.5))))
    corner1=bump_band(length(sub(x,-228.2),add(y,H/2)),23.,19.)
    corner2=bump_band(length(sub(x,238.),add(y,H/2-2)),15.,12.)
    # Other parts stay almost entirely clean.
    wear=add(mul(3.92,corner1),mul(5.13,corner2))
    wear=add(wear,mul(.91,bump_band(length(add(x,9.),add(y,H/2)),65.,62.)))
    # Knocks in the header by the moving grip and the left end of the
    # drawer where it has dragged. One knock tends to leave several scars.
    for u,v,r,q in ((-238,68,19,4.5),(-107,70,23,3.41),(-83,70,9,2.84),
                    (38,70,33,2.55),(175,70,12,3.17),(-245,36,16,3.12),
                    (-245,-8,29,2.14),(-143,-70,44,3.2),(78,-70,20,3.4),
                    (221,-70,25,3.23)):
        d=length(sub(x,u),sub(y,v))
        wear=add(wear,mul(q,bump_band(d,r,.94*r)))
    abrasion=add(sub(wear,sd),add(-1.23,fleck))
    show=clip(add(.31,mul(5.2,abrasion)))
    primer=clip(add(1.92,mul(3.7,abrasion)))
    bare=blend(nt,grit,rgb('#637071'),rgb('#D9D5BD'))
    basecoat=blend(nt,grain,rgb('#424C50'),rgb('#71818A'))
    cloud=noise(nt,uv,22.,3.7)
    age=clip(mul(1.88,sub(cloud,.228)))
    aged=blend(nt,age,rgb('#8496A6'),rgb('#BACBD5'))
    # Hand grime adjacent to the edge, mostly on the face below the slot.
    touch=mul(bump_band(sd,24,26),mn(1,mul(.32,wear)))
    palm=mul(bump_band(length(add(x,247),sub(y,23)),53.,46.),bump_band(sd,23.,27.))
    thumb=mul(palm,clip(mul(3.71,sub(cloud,.39))))
    glaze=blend(nt,add(mul(.92,mul(cloud,touch)),mul(.433,thumb)),aged,rgb('#4C5052'))
    # Crescent of discoloured residue from a peeled paper seal, still
    # shiny at the outer rim. The lighter flecks are separate paper fibres.
    cx=sub(x,147.)
    cy=add(y,H/2+30.28)
    edge=add(length(cx,cy),mul(.39,fleck))
    inside=clip(mul(4.,sub(17.1,edge)))
    torn=add(length(add(cx,3.68),sub(cy,4.4)),mul(2.1,fleck))
    remnant=mul(inside,clip(sub(torn,16.32)))
    gum=mul(remnant,clip(add(.25,mul(3.1,sub(chip,.27)))))
    glaze=blend(nt,mul(.7,gum),glaze,rgb('#8D7C54'))
    pigment=blend(nt,primer,glaze,basecoat)
    nt.links.new(blend(nt,show,pigment,bare),p.inputs['Base Color'])
    nt.links.new(add(.132,mul(.65,show)),p.inputs['Metallic'])
    rough=sub(add(.224,add(mul(.185,age),mul(.151,grain))),mul(.152,thumb))
    rough=add(rough,sub(mul(.16,primer),mul(.29,show)))
    nt.links.new(sub(sub(rough,mul(.14,touch)),mul(.144,gum)),p.inputs['Roughness'])
    p.inputs['Coat Weight'].default_value=.248
    p.inputs['Coat Roughness'].default_value=.29
    emboss(nt,p,add(sub(add(mul(.48,grit),mul(.18,grain)),primer),gum),.124,.68)

def hard_finishes():
    material('Rub','#B2BEC6',.26,.235)
    material('Adhesive','#A69F90',.07,.47)
    material('Fibre','#C3BCA6',.06,.69)
    material('Wipe','#9BA5A0',.66,.37)
    material('Scuff','#CDD0C6',.63,.234)
    material('Wax','#C95536',.07,.59)
    material('Pencil','#ECE5CB',.08,.41)
    material('Play cap','#B2AB98',.04,.284)
    mat=material('Hammered','#26272A',.092,.453)
    mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.36
    for mat,rough in ((material('Brushed trim','#C8CBCC',.76,.36),.279),
                      (material('Satin steel','#A3ACAC',.36,.55),.47)):
        nt=mat.node_tree
        p=nt.nodes['Principled BSDF']
        uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        cut=noise(nt,scaled(nt,uv,(71,1550,2390)),1,1.68)
        nt.links.new(op(nt,'ADD',rough,op(nt,'MULTIPLY',cut,.17)),p.inputs['Roughness'])
        emboss(nt,p,cut,.013,.37)
    material('Spare','#8C9397',.05,.39)
    material('Worn red','#BF5444',.15,.22)
    paint()
    import craft
    for j,name in enumerate(('Primer','Bed','Rubber','Carbon','Black','Iron','Key','Red','Adhesive','Hammered','Play cap')):
        ma=MAT[name]
        craft.vary(ma,hue=.012,value=.118,rough=.054,scale=52.1,seed=j*.027)
        nt=ma.node_tree
        p=nt.nodes['Principled BSDF']
        u=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        emboss(nt,p,noise(nt,u,1770,1.86),.044,.38 if name!='Bed' else .75)
        if name in ('Hammered','Bed'):
            # Granular enamel. The crown of the stipple is worn down on
            # the head cover. On the bed almost no binder sits proud of
            # the pigment, even viewed at a very shallow angle.
            bed=name=='Bed'
            grit=noise(nt,u,780 if bed else 1170,2.66)
            chips=noise(nt,u,134 if bed else 248,2.14)
            tooth=blend(nt,.37,grit,chips)
            emboss(nt,p,tooth,.19 if bed else .086,.78)
            dull=nt.nodes.new('ShaderNodeBsdfDiffuse')
            dull.inputs['Roughness'].default_value=.84 if bed else .59
            nt.links.new(p.inputs['Base Color'].links[0].from_socket,dull.inputs['Color'])
            nt.links.new(p.inputs['Normal'].links[0].from_socket,dull.inputs['Normal'])
            mix=nt.nodes.new('ShaderNodeMixShader')
            matt=op(nt,'SUBTRACT',1.,op(nt,'MULTIPLY',.101 if bed else .31,tooth))
            nt.links.new(matt,mix.inputs[0])
            nt.links.new(p.outputs[0],mix.inputs[1])
            nt.links.new(dull.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])


def field_tape(parent,loc,angle,width,height,name,material,seed,lift=.65):
    """A torn length of pressure-sensitive linen. The last few mm lift,
    exposing the glue below the tear. Small surface waves over the weave."""
    g=random.Random(seed)
    p=obj(name,loc=loc,parent=parent,rot=(0,0,angle))
    v,f=[],[]
    nx,ny=31,22
    for j in range(ny+1):
        y=height*(j/ny-.5)
        end=.52*sin(j*.31)+g.gauss(0,.23)
        start=.69*sin(.19*j-.95)+g.gauss(0,.27)
        for i in range(nx+1):
            u=i/nx
            x=width*(u-.5)+(end if i==nx else start if not i else g.uniform(-.14,.14))
            zz=.127+g.uniform(-.012,.012)
            zz+=lift*(max(0.,(u-.867)*7.5)**2)*(.16+.84*(j/ny)**2)
            zz+=.13*m.exp(-((u+.012*sin(j*.1)-.876)*42)**2)
            k=len(v)
            v.append((x,y+g.uniform(-.047,.047),zz))
            if i*j: f.append((k-nx-2,k-nx-1,k,k-1))
    tape=mesh('Linen strip',v,f,material,parent=p)
    tape.data.polygons.foreach_set('use_smooth',[True]*len(f))
    sol=tape.modifiers.new('Cloth backing','SOLIDIFY')
    sol.thickness=.000158
    return p

def handwriting(parent,strokes,width,colour,seed,offset=(0,0),z=.171,scale=1.):
    g=random.Random(seed)
    for stroke in strokes:
        pts=[]; widths=[]
        for a,b in zip(stroke,stroke[1:]):
            n=max(1,int(3.5*m.dist(a,b)))
            for i in range(n):
                u=i/n
                x=a[0]+u*(b[0]-a[0])
                y=a[1]+u*(b[1]-a[1])
                pts.append((offset[0]+x*scale,offset[1]+y*scale+g.uniform(-.048,.048),z))
                widths.append(width*g.uniform(.72,1.2))
        widths[0]*=.42
        widths[-1]*=.37
        streak('Pencilled',pts,widths,colour,parent)

def field_marks():
    # A short setting on dimpled black tape. Individually pressed letters,
    # with the oxide on the metal broken through under the peeled corner.
    p=obj('Rate strip',loc=(-278,FRONT,-279.2),rot=FACE)
    d=obj('Embossing',parent=p,rot=(0,0,-.034))
    plate('Gum',(0,0,.098),rr(43.,9.32,.6,4),.28,'Primer',.081,d)
    plate('Tape base',(0,0,.36),rr(42.6,9.1,.69,4),.41,'Bakelite',.118,d)
    g=random.Random(76)
    for i,c in enumerate('7 1/2 IPS'):
        if c==' ': continue
        t=legend(d,((i-4.15)*4.172,g.uniform(-.17,.17),.553),c,5.7,'Fibre',g.uniform(-.027,.023))
        t.data.extrude=.000129
        t.data.bevel_depth=.000079
        t.data.bevel_resolution=1
    line('Carrier edge',[(-20.46,-3.95,.55),(-12,-4.02,.55),(-6,-4.03,.55),
        (9,-3.95,.55),(20.72,-4,.55)],.088,'Iron',d)
    # Brief hand-written routing note for the second channel beside the
    # crank. Keep the chipped header and the top seam exposed.
    tab=obj('Routing',loc=(-181,FRONT,-263.25),rot=FACE)
    linen=field_tape(tab,ZERO,.028,39.1,10.,'Mark','Cloth',947,1.68)
    handwriting(linen,[
        [(-12,.8),(-11.48,1.77),(-10.3,2.45),(-9.1,2.46),(-8.64,1.7),(-8.89,.76),
         (-12.68,-2.73),(-10.5,-2),(-8.1,-2.13)],
        [(-5.4,-.67),(-2.08,-.28)],
        [(1.15,2.4),(.51,.4),(.03,-1.6),(.51,-2.17),(1.33,-2.18),(2.8,-1.42),(4.26,2.7),(3.26,-2.31)],
        [(9.2,2.28),(7.79,-2.37)],[(6.2,2.13),(11.82,2.61)],
        [(-.57,-3.39),(5.81,-2.87),(11.24,-2.72)]
    ],.64,'Marking',652)
    # Quick scratches along the front rounding, at the entry of the case.
    for x,z,w,a in [(-237,-268.1,17,.107),(-206,-268.59,32,.034),(-102,-268.42,17,-.026),
                     (-91,-267.74,12,-.068),(13,-268.43,42,.031),(178,-269,19,.088),
                     (-286,-285,14,.171)]:
        pts=[]
        widths=[]
        for j in range(28):
            u=j/27
            pts.append((x+u*w,z+a*u*w+g.gauss(0,.066)+.12*sin(u*pi),.032))
            widths.append(max(.03,.77*sin(pi*u)*g.uniform(.27,1.42)))
        streak('Paint rub',pts,widths,'Primer',ROOT,FACE,(0,FRONT,0))
        streak('Scraped',[(q,b-.21,c+.014) for q,b,c in pts],
               [v*.46 for v in widths],'Scuff',ROOT,FACE,(0,FRONT,0))

def fasteners():
    # DZUS heads caught at the edge. Slightly proud on a dished cup
    # washer and a paint shadow. Several screws were removed and refitted.
    g=random.Random(801)
    material('Cadmium','#E7DFCC',.43,.244)
    brushed('Cadmium',.87,.79)
    material('Fibre washer','#665447',.18,.55)
    material('Red seal','#B34729',.04,.35)
    studs=[o for o in COLL.objects if o.name.startswith(P+'Dzus')]
    material('Plating','#D8DEE0',.76,.187)
    brushed('Plating',.81,.66)
    for i,p in enumerate(studs[:8]):
        replacement=i in (1,4,5)
        p.rotation_euler.y=(-.73,-.31,-1.79,-2.13,-2.82,-1.28,-.69,-2.25)[i]
        # Preserve the seating plane. Stretch the curved shoulder to expose
        # a full fillet to the opposing window and warmer floor bounce.
        p.scale=(1.034,1.034,1.99 if replacement else 1.77)
        for ob in p.children:
            if ob.name.startswith(P+'Cheese head'):
                ob.material_slots[0].link='OBJECT'
                ob.material_slots[0].material=MAT['Plating' if i in (0,1,3,5,6) else ('Cadmium' if replacement else 'Rim')]
        ring('Bed stain',(.08,-.067,.006),4.4,5.87 if replacement else 5.4,.05,
             'Fibre washer' if replacement else 'Primer',p,48)
        turned('Cup',ZERO,[(5.63,.01),(5.59,.13),(5.33,.26),(5.13,.29),
            (4.86,.231),(4.68,.13),(4.66,.013)],'Cadmium' if i==1 else 'Burnish',
            p,48,closed=True)
        if i in (0,1,3,4,7):
            for j in range(3):
                rad=g.uniform(5.61,6.44)
                a=g.uniform(-1.1,.04)
                wear_arc('Tool turn',(.16,.0,.025+j*.008),rad,a,a+g.uniform(.64,2.8),
                        g.uniform(.1,.51),'Primer' if j else 'Scuff',p,24)
        if i in (1,3,5,6):
            a=(1.83 if i==1 else -1.33)
            xy=[(1.6,1.272),(2.22,1.239),(3.18,1.058),(3.59,.9),(3.76,.68),
                 (4.01,.38),(4.34,.546),(4.66,.48),(4.91,.274),(5.38,.245),
                 (5.68,.036),(6.6,.024),(7.32,.032)]
            streak('Torque stripe',[polar(r,a+g.uniform(-.039,.039),z) for r,z in xy],
                [.52,1.35,1.64,1.6,1.44,1.61,1.59,2.08,2.1,1.68,1.21,.87,.35],
                'Red seal',p)

def tape_finishes():
    material('Bakelite','#222126',.04,.29)
    material('Cloth','#C9B589',.02,.69)
    material('Marking','#344157',.04,.65)
    for name in ('Cloth','Bakelite'):
        nt=MAT[name].node_tree
        p=nt.nodes['Principled BSDF']
        uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        grain=noise(nt,scaled(nt,uv,(3760,1124,160)),1,2.59)
        stain=noise(nt,uv,146,3.25)
        cloth=name=='Cloth'
        if cloth:
            colour=blend(nt,stain,rgb('#957C54'),rgb('#F2E2B8'))
            nt.links.new(blend(nt,op(nt,'MULTIPLY',.42,grain),colour,rgb('#B9AE91')),p.inputs['Base Color'])
        nt.links.new(op(nt,'ADD',.39 if cloth else .094,op(nt,'MULTIPLY',.47,stain)),p.inputs['Roughness'])
        emboss(nt,p,grain,.086,.83)


def return_wiring():
    """The deck pulls out towards the aisle. Leave enough slack in the
    two outputs for servicing. The wiring lives beyond the optical path."""
    for name,col,r in (('Jacket','#525350',.48),('Output','#965134',.41),
                        ('Lacing','#C4B698',.6),('Sheath','#777D79',.55)):
        ma=material(name,col,.072,r)
        nt=ma.node_tree
        p=nt.nodes['Principled BSDF']
        uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        n=noise(nt,uv,120,3.1)
        nt.links.new(op(nt,'ADD',r-.18,op(nt,'MULTIPLY',.35,n)),p.inputs['Roughness'])
        emboss(nt,p,noise(nt,uv,1834,1.4),.069,.55)
    # From the two chassis glands up the sides of the tray. Follow one
    # grey sheath and one old brown coax round each bend with a power pair.
    for s in (-1,1):
        h=-28 if s<0 else -17
        drop=29 if s<0 else 0
        end=73 if s<0 else 44
        boot=(s*290,-270,D)
        cyl('Lead boss',boot,13,5,'Iron',1.3,n=44)
        cyl('Rubber bush',(boot[0],boot[1],D+3),10,8,'Rubber',1,n=36)
        route=cubic_path((s*290,-270,D+4),[
            ((s*290,-270,-372),(s*304,-260,-344+h),(s*307,-206,-341+h)),
            ((s*310,-154,-343+h),(s*289,-75,-402),(s*307,29,-364)),
            ((s*311,65,-352),(s*299,102,-357),(s*239,104,-365)),
            ((s*212,104,-368),(s*137,108,-407-drop*.5),(s*(end+29),104,-384-drop*.6)),
            ((s*end,103,-367-drop),(s*end,109,-355-drop),(s*end,123,-355-drop))
        ],24)
        for j,(r,material_name) in enumerate(((3.67,'Sheath'),(2.68,'Output'),
                                        (2.44,'Carbon'),(1.98,'Jacket'))):
            points=[]
            for k,pt in enumerate(route):
                a=((.32,2.11,3.95,5.18)[j] + .49*sin(k*.073+.27*s)+.52*k/120)
                direction=(Vector(route[min(len(route)-1,k+1)])-Vector(route[max(0,k-1)])).normalized()
                # Parallel transport through the bend avoids a twist at the clamp.
                if k:
                    normal=(prev-direction*direction.dot(prev)).normalized()
                else:
                    normal=direction.cross(Vector((1.,0,.53*s))).normalized()
                prev=normal
                t=normal*cos(a)+direction.cross(normal)*sin(a)
                points.append(tuple(Vector(pt)+t*(4.35 if j!=3 else 4.8)))
            line('Harness',points,r,material_name)
        for k in ((10,24,34,51,79,93) if s<0 else (10,24,51,79,93)):
            d=(Vector(route[k+1])-Vector(route[k-1])).normalized()
            rot=d.to_track_quat('Z','Y').to_euler()
            if k==34:
                # Cable marker, its end bound with two turns of black tape.
                cyl('Cord marker',route[k],8.43,13.8,'Cloth',.37,n=32,rot=rot)
                for q in (-6.7,-4.52,5.51):
                    cyl('Cord binding',Vector(route[k])+d*q,8.59,1.34,
                        'Carbon' if q<0 else 'Red seal',.23,n=32,rot=rot)
            elif k in (24,51):
                cyl('Sleeve',route[k],8.53,13.2,'Rubber',.68,n=28,rot=rot)
                if k==24:
                    cyl('Adel clamp',route[k],9.14,9.61,'Burnish',.33,n=36,rot=rot)
                    block('Anchor',(s*315,-206,-351+h),(10.21,10.31,23.71),'Iron',1.14)
                    cyl('Bed stud',(s*309.34,-206,-358+h),3.46,2.51,'Rim',.53,n=24,rot=(0,pi/2,0))
                else:
                    cyl('Strap',route[k],8.77,5.81,'Bakelite',.27,n=28,rot=rot)
            else:
                for j in range(3):
                    point=Vector(route[k])+d*(j-.5)*.91
                    cyl('Lacing',point,7.84+j*.07,.973,'Lacing',.39,n=24,rot=rot)
        cyl('Gland',(s*end,116,-355-drop),13.07,10,'Jacket',.69,n=8,rot=FACE)
        cyl('Connector',(s*end,110,-355-drop),9.13,8.11,'Rubber',.37,n=36,rot=FACE)
    # A shallow folded shield behind the service loop. The matte cavity
    # remains open to the return source in front of it at y=93 mm.
    for s in (-1,1):
        upper= -323 if s>0 else -346
        block('Relay cover',(s*195,118,upper-22),(169.5,5.,98.),'Carbon',2.1)
        block('Bent lip',(s*195,112,upper+24),(165.5,10,1.8),'Satin steel',.87)
        for j in range(9):
            for k in range(2):
                q=s*(146+j*13)
                z=upper-8-26*k
                stamp('Louvre',(q,115.37,z),rr(6.2,20.7,3.,4),.7,'Black',.2,rot=FACE)
                block('Vent vane',(q-2.1,114.54,z),(2.,2.,17.1),'Iron',.83,rot=(0,0,.12))
        for x in (s*123,s*268):
            for z in (upper+15,upper-46):
                cyl('Blind rivet',(x,115.3,z),3.4,1.4,'Burnish',.68,n=24,rot=FACE)
    # Rolled return of the cutout and a dark compressible strip along each
    # inside vertical face, behind the edge of the skin.
    for s in (-1,1):
        block('Inside angle',(s*249,FRONT+12.7,CZ),(5.21,11.2,119.),'Primer',1.62)
        block('Felt seal',(s*249.68,FRONT+19.11,CZ+.94),(5.49,4.13,118.12),'Rubber',1.1)
        for z in (-295,-374):
            cyl('Rebate rivet',(s*246.4,FRONT+13.66,z),2.65,1.32,'Nickel',.51,n=20,rot=(0,pi/2,0))
        # Clearance holes for the bent-down case flange under the speed
        # setting. Dark sealant around the blind rivet bodies.
        for x,z in ((286,-320),(286,-350)):
            cyl('Butyl',(s*x,FRONT,z),3.22,.398,'Primer',.121,n=32,rot=FACE)
            cyl('Pull rivet',(s*x,FRONT-.52,z),2.67,1.16,'Rub',.54,n=32,rot=FACE)
            cyl('Tail',(s*x+.095,FRONT-1.13,z),.98,.18,'Iron',.081,n=24,rot=FACE)


def die_marks(parent,side):
    """The 'break' at the punched windows is not the same as the machined
    lip. On the second pressing the tool has left a shallow rolled bead."""
    for j,outline in enumerate(windows()):
        v,f=[],[]
        n=len(outline)
        height=.129 if side else .051
        profile=((.49,-.042),(.59,.31*height),(.89,height),(1.14,.95*height),
                 (1.51,.41*height),(1.81,-.023))
        for k,(x,y) in enumerate(outline):
            d=(Vector(outline[(k+1)%n])-Vector(outline[k-1])).normalized()
            for l,(delta,z) in enumerate(profile):
                t=delta*(.99+.064*sin(k*.44+j))
                v.append((x+d.y*t,y-d.x*t,z))
                if l:
                    a=k*len(profile)+l
                    b=a-len(profile) if k else a+(n-1)*len(profile)
                    f.append((b-1,b,a,a-1))
        o=mesh('Draw mark',v,f,'Rim' if side else 'Silver',parent=parent)
        o.data.polygons.foreach_set('use_smooth',[True]*len(f))
    # Slight runout. A narrow bruise in the turned lip has lost its polish.
    for j in range(4):
        a0=(.64 if side else -.32)+.022*j
        path=[polar(131.38+.16*j+sin(i*2.)*.104,a0+.004*i,.183) for i in range(16)]
        streak('Bruise',path,[.49*sin(pi*i/15)**.51 for i in range(16)],
               'Wipe' if j!=1 else 'Rim',parent)

def reel_marks(parent,side):
    """One labelling strip left by the loader, the far end of the other
    reel's old splice parked on a spoke. Both must go round with the metal."""
    die_marks(parent,side)
    g=random.Random(299+side)
    for k in range(3):
        a=(1.21,-2.01,-.25)[k]+1.54*side
        r=(127.6,124.3,40.88)[k]
        for j in range(6):
            q=r+g.uniform(-1.42,1.27)
            u=a+g.uniform(-.28,.25)
            sweep=g.uniform(.34,.98)
            wear_arc('Scar',(0,0,.017+.006*j),q,u,u+sweep,
                g.uniform(.088,.29),'Scar' if j%3 else 'Alloy',parent,34,.232)
    if not side:
        # Date in blue chinagraph. One turned corner on the loading label.
        p=field_tape(parent,polar(66.5,5*pi/3,.0),5*pi/3+.047,32.1,12.93,
                     'Load date','Cloth',911,.37)
        handwriting(p,[
           [(-12,2.29),(-10.71,3.45),(-8.62,3.63),(-7.74,2.84),(-8.2,1.52),(-10.43,.31),
            (-8.56,.21),(-8.11,-.61),(-8.91,-2.36),(-10.16,-3.15),(-11.6,-3.23),(-12.75,-2.35)],
           [(-3.81,3.41),(-4.96,2.96),(-6.11,1.19),(-6.55,-1.31),(-6.28,-2.6),(-5.28,-3.01),
            (-4.14,-2.68),(-2.79,-.44),(-2.11,1.58),(-2.54,3.1),(-3.92,3.4),(-5.09,2.77)],
           [(-1.92,-4.18),(1.63,.71),(4.02,4.52)],
           [(10.55,3.5),(8.88,3.39),(6.93,1.64),(5.18,-.95),(5.,-2.67),(6.14,-3.46),(8.32,-2.89),
            (9.55,-1.14),(9.25,.28),(8.11,.74),(6.52,.0),(5.12,-1.4)],
           [(-11.12,-4.75),(-5.09,-4.07),(5.07,-4.45)]
        ],.91,'Marking',370)
        # Hand check at the brake. A little wax dragged backwards off
        # the mark is a useful indicator of rotation at shallow angles.
        a=pi-.11
        for i in range(4):
            pts=[polar(117.3+.67*j,a+.012*i-.011*sin(j*.24)+j*.003,.034+i*.013) for j in range(19)]
            streak('Wax check',pts,[g.uniform(.45,1.77)*sin(pi*j/18)**.34 for j in range(19)],
                    'Wax' if i!=3 else 'Worn red',parent)
    else:
        p=field_tape(parent,polar(99,2*pi/3,.0),2*pi/3-.12,17.5,6.27,
                     'Splice','Splice red',734,.92)
        streak('Crease',[(4.1,-2.96,.166),(4.91,-1.76,.17),(5.87,.61,.17)],
               [.05,.33,.07],'Worn red',p)
        # A fine distance scale on this spool. Correct radii for the stock,
        # engraved in the brushed side before assembly.
        a=4*pi/3
        p=obj('Footage',parent=parent,rot=(0,0,a))
        for ft in range(500,5000,250):
            r=m.sqrt(39.8**2+ft*304.8*.026/pi)
            b=1.27 if ft%500 else 3.61
            block('Etching',(r,-5.13+.5*b,.016),(.403,b,.049),'Etch',.012,p)
            if not ft%1000:
                legend(p,(r,.79,.07),str(ft//1000),3.91,'Etch',pi*.5)
        legend(p,(58.7,4.29,.06),'1000 FT',3.02,'Etch')

def skinned_metal(name,side,uv,grain,stain,distance):
    """Local thumb deposits. Use a broken film in the roughness of the
    aluminium, not an overlay on top of the specular return."""
    nt=MAT[name].node_tree
    p=nt.nodes['Principled BSDF']
    def add(a,b):return op(nt,'ADD',a,b)
    def sub(a,b):return op(nt,'SUBTRACT',a,b)
    def mul(a,b):return op(nt,'MULTIPLY',a,b)
    def clamp(q):return op(nt,'MINIMUM',1.,op(nt,'MAXIMUM',0.,q))
    def finger(x,y,angle):
        # Coordinates in mm, turned with the flange. A shallow elliptical
        # pad with a rubbed-out centre and broken ridges at the periphery.
        t=nt.nodes.new('ShaderNodeVectorRotate')
        t.rotation_type='Z_AXIS'
        t.inputs['Angle'].default_value=angle
        z=nt.nodes.new('ShaderNodeVectorMath')
        z.operation='SUBTRACT'
        z.inputs[1].default_value=(x*.001,y*.001,0)
        nt.links.new(uv,z.inputs[0]);nt.links.new(z.outputs[0],t.inputs[0])
        r=radius(nt,scaled(nt,t.outputs[0],(635,1000,0)))
        c=add(r,add(mul(7,sub(stain,.5)),mul(.68,sub(grain,.45))))
        mask=clamp(mul(.45,sub(7.9,c)))
        whorl=op(nt,'SINE',add(mul(10.6,r),mul(4.2,stain)))
        return mul(mask,clamp(add(.41,add(mul(.38,whorl),mul(2.4,sub(stain,.4))))))
    spots=((-39.5,-66.4,2.3),(-57.5,92.6,1.1)) if not side else ((-97.,1.9,.35),(45.,77.2,2.17))
    print_mask=add(*(finger(*pos) for pos in spots))
    # Fine bright scour, only at the land used when threading the deck.
    band=clamp(mul(141.,sub(distance,.1197)))
    wipe=mul(band,clamp(mul(3.28,sub(stain,.39))))
    rough=p.inputs['Roughness'].links[0].from_socket
    nt.links.new(op(nt,'MAXIMUM',.125,add(sub(rough,mul(.063,wipe)),mul(.226,print_mask))),p.inputs['Roughness'])
    col=p.inputs['Base Color'].links[0].from_socket
    nt.links.new(blend(nt,mul(.432,print_mask),col,rgb('#796961')),p.inputs['Base Color'])

def workshop():
    material('Scar','#888D90',.64,.49)
    material('Alloy','#DBDACC',.81,.154)
    material('Splice red','#954131',.04,.33)
    material('Etch','#5F6060',.42,.47)
    parents=[o for o in COLL.objects if o.name.startswith(P+'Platter')]
    for side,p in enumerate(parents):
        reel_marks(p,side)
        spindle_detail(p,side)
        rim_nicks(p,side)
    shield_wear()


def web_tension(strip):
    """Quarter-inch tape under tension. The free span breathes very slightly
    between bearings. Shape deltas are exactly zero at the pole faces, at
    both journals and at the capstan. Two modes on the same piece of film."""
    def free_span(x):
        for a,b in ((-178,-122),(-46,-14),(-3,178)):
            if a<x<b:
                return (x-a)/(b-a)
        return 0.
    for j in range(2):
        key=strip.shape_key_add(name=('Tension','Lateral')[j],from_mix=False)
        key.slider_min=-1.
        for k in range(2*(N_TANGENT_STEPS+2),len(key.data)-2*(N_TANGENT_STEPS+2)):
            v=key.data[k].co
            u=free_span(v.x*1000.)
            w=sin(pi*u)**1.49
            if not j:
                v.y+=w*(.00028 if v.x>0 else .00021)
                v.z+=w*.00011
            else:
                v.y+=w*(.00017*cos(pi*u)+.000077*(1-2*(k%2)))
                v.z+=w*.00019*cos(pi*u*.84)
        # The low component is a repeat on the pinch wheel. The higher
        # component wanders with take-up tension. Pre-sample in F frames.
        for f in range(-6,852):
            t=f/base.FPS
            key.value=(.51*sin(17.318*t+1.64*j)+.25*sin(35.8*t+1.13*sin(t*3.9)+j)+
                       .214*cos((9.1+4.3*j)*t+.73*j))
            key.keyframe_insert(data_path='value',frame=f)
    for f in base.action_curves(strip.data.shape_keys.animation_data.action):
        if 'After cut' not in f.data_path:
            for pt in f.keyframe_points:
                pt.interpolation='BEZIER'
                pt.handle_right_type=pt.handle_left_type='AUTO_CLAMPED'
            f.update()

def spindle_detail(parent,side):
    """A contact ring, the joint in the phenolic locking ears and the
    little paint checks made after tightening the service screws."""
    g=random.Random(2785+side)
    b=[o for o in parent.children if o.name.startswith(P+'Hub bolt')]
    lock=next(o for o in parent.children if o.name.startswith(P+'Lock') and o.type=='EMPTY')
    # As moulded, two halves meet along the side, just below the finger ribs.
    ridge=[]
    for i in range(97):
        a=tau*i/96
        t=.5+.5*cos(a*3)
        ridge.append(polar(10.4+7.43*(t**2.15),a,3.87+.06*sin(7*a)))
    line('Mould witness',ridge,.092,'Bakelite',lock)
    for k in range(8):
        a=g.randrange(3)*tau/3+g.uniform(-.16,.16)
        pts=[]
        for i in range(12):
            q=a+i*.012
            r=10.4+7.43*(.5+.5*cos(q*3))**2.15-1.68
            pts.append(polar(r,q,6.593))
        streak('Key scuff',pts,[sin(pi*i/11)**.28*g.uniform(.06,.24) for i in range(12)],
               'Jacket',lock)
    # Hairline divots across the raised grip ridges. Worn material remains
    # brown at the root of the nick, with a paler exposed corner.
    for i in range(3):
        a=i*tau/3
        for k in range((1,3,2)[i]):
            r=10.13+1.45*g.randrange(4)
            w=g.uniform(.27,.64)
            y0=g.uniform(-1.95,1.66)
            pts=[((r+q)*cos(a)-(y0+q*.71)*sin(a),
                  (r+q)*sin(a)+(y0+q*.71)*cos(a),6.846-.061*(q/.23)**2)
                 for q in (-.231,-.111,.0,.123,.233)]
            streak('Grip nick',pts,[.04,.63*w,w,.74*w,.019],
                   'Jacket' if k else 'Fibre washer',lock)
    ring('Worn insert',(0,0,4.14),16.16,16.55,.105,'Burnish',parent,112)
    ring('Lathe line',(0,0,1.227),24.33,24.72,.068,'Iron',parent,128)
    ring('Lathe line',(0,0,1.245),30.98,31.17,.09,'Rim',parent,128)
    # A different setting gives the take-up the older yellow metal insert.
    washer=b[1 if side else 0]
    for o in washer.children:
        if o.name.startswith(P+'Washer'):
            o.material_slots[0].link='OBJECT'
            o.material_slots[0].material=MAT['Nickel' if side else 'Rim']
    ring('Tab washer',(0,0,.136),3.84,4.39,.21,'Nickel' if side else 'Burnish',washer,48)
    stripe=[(1.25,1.08),(2.42,1.08),(2.85,1.036),(3.04,.889),
            (3.15,.58),(3.46,.56),(3.79,.442),(4.1,.31),(4.43,.103),(4.82,.086)]
    streak('Lock varnish',[polar(r,1.42+.38*side+g.uniform(-.067,.047),z) for r,z in stripe],
           [.46,1.51,1.67,1.3,1.06,.91,1.34,1.28,.67,.15],
           'Red seal' if not side else 'Cloth',washer)
    for i in range(9):
        r=g.uniform(24.85,31.11)
        a=g.uniform(0,tau)
        wear_arc('Steel rub',(0,0,1.241+.005*i),r,a,a+g.uniform(.43,.98),
                 g.uniform(.073,.20),'Wipe' if i%3 else 'Alloy',parent,18,.132)

def shield_wear():
    # Very shallow marks in the black crackle enamel over the head bridge.
    # Newer fastener on the take-up side. Bright contact only on the edges.
    g=random.Random(1711)
    p=obj('Cover face',loc=(-82,-246,MID+14))
    for x,y,r in [(-50,-5.09,4.69),(51,-5,4.47)]:
        for j in range(4):
            a=g.uniform(-2.33,2.32)
            wear_arc('Seal bed',(x,y,.021+j*.009),r+.19*j,a,a+.92,
                     (.91,.16,.31,.48)[j],'Wipe' if j==2 else 'Iron',p,25,.27)
    for x,w,y in [(-52,15,-18.78),(-31,11,-18.13),(13,23,-18.71),(22,10,-17.92),
                  (46,4,-18.45),(-32,17,15.62),(46,10,15.44)]:
        pts=[]; widths=[]
        for i in range(23):
            t=i/22
            pts.append((x+w*t,y+.31*sin(pi*t*2)+g.gauss(0,.086),.036))
            widths.append(max(.03,g.uniform(.12,.95)*sin(pi*t)**.57))
        streak('Shield nick',pts,widths,'Iron',p)
        streak('Chip edge',[(x,y-.13,z+.022) for x,y,z in pts],
                [r*.41 for r in widths],'Burnish',p)
    # Short, off-centre threading arrow. A nick at the heel and an area
    # of thinned ink where the operator has thumbed the guard open.
    arrow=[(-10.81,-.66),(1.73,-.66),(1.73,-2.12),(9.78,0),
           (1.98,2.12),(1.89,.68),(-8.72,.68),(-8.86,.39),(-10.74,.56)]
    stamp('Thread',(.6,-5.81,.033),arrow,.083,'Wipe',.023,p)
    for j in range(12):
        x=g.uniform(-9,1)
        streak('Worn ink',[(x,-6.48,.082),(x+.75,-5.66,.09),(x+1.04,-5.2,.09)],
            [.04,g.uniform(.09,.55),.062],'Hammered',p)
    for x in (-116,-84,-52):
        block('Pole index',(x,-267.487,MID+10.53),(.612,.121,2.63),'Iron',.049)
        # Small head contacts locking the feet through the bridge.
        cyl('Recess cap',(x,-233.12,MID+14.03),2.03,.29,'Carbon',.11,n=20)
        ring('Honed edge',(x,-233.12,MID+14.1),1.73,2.38,.162,'Iron',n=24)
        block('Set screw groove',(x,-233.12,MID+14.19),(2.63,.44,.105),'Black',.044,
              rot=(0,0,g.uniform(.4,2.97)))


def contact_wear():
    """Wear runs along a finger's stroke. The machine was already in use
    on the ground. Stop, Play and Record have the heaviest polish. The
    replacement forward key has yet to acquire the same yellow cast."""
    shades=('Key','Spare','Key','Play cap','Red')
    g=random.Random(89)
    material('Old resin','#A9A393',.05,.38)
    material('Wear dust','#A78C76',.14,.57)
    for j,tag in enumerate(KEYS):
        p=next(o for o in COLL.objects if o.name==P+tag)
        p.rotation_euler.z+=(-.014,.011,-.018,-.008,.017)[j]
        p.rotation_euler.x+=(.017,-.009,.012,-.011,.003)[j]
        p.rotation_euler.y+=(-.016,.006,.009,.022,-.014)[j]
        p.location.z+=(.00029,-.00043,.00051,-.00068,-.00007)[j]
        key=next(c for c in p.children if c.name.startswith(P+'Cap'))
        ma=MAT['Old resin' if j==0 else shades[j]]
        if j==0:
            key.material_slots[0].link='OBJECT'
            key.material_slots[0].material=ma
        ink=material('Key ink '+str(j),'#DBD3B5' if j==4 else '#1B1A1C',.04,.28)
        for c in p.children:
            if c.name.startswith((P+'Square',P+'Record dot',P+'Arrow')):
                c.material_slots[0].link='OBJECT'
                c.material_slots[0].material=ink
        if j!=2:
            nt=ma.node_tree
            bs=nt.nodes['Principled BSDF']
            uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
            msk=nt.nodes.new('ShaderNodeVectorMath')
            msk.operation='SUBTRACT'
            nt.links.new(uv,msk.inputs[0])
            msk.inputs[1].default_value=((-.002,.001,.0,-.0021,.003)[j],-.005,0)
            q=scaled(nt,msk.outputs[0],(126,83,0))
            grin=noise(nt,uv,364,2.41)
            bloom=noise(nt,uv,147,2.98)
            thumb=op(nt,'SUBTRACT',1.52,op(nt,'ADD',radius(nt,q),op(nt,'MULTIPLY',.46,bloom)))
            mask=op(nt,'MAXIMUM',0.,op(nt,'MINIMUM',1.,op(nt,'MULTIPLY',2.,thumb)))
            polish=(.193,.098,.151,.207,.238)[j]
            rough=op(nt,'SUBTRACT',op(nt,'ADD',.291,op(nt,'MULTIPLY',.286,grin)),
                     op(nt,'MULTIPLY',polish,mask))
            nt.links.new(rough,bs.inputs['Roughness'])
            bs.inputs['Coat Weight'].default_value=.156
            bs.inputs['Coat Roughness'].default_value=.27
            old=bs.inputs['Base Color']
            c=old.links[0].from_socket if old.is_linked else tuple(old.default_value)
            dirt=op(nt,'MULTIPLY',.29 if j!=4 else .46,op(nt,'SUBTRACT',1.,mask))
            grime=blend(nt,grin,rgb('#523F2A' if j!=4 else '#66271B'),rgb('#554743' if j!=4 else '#712B21'))
            nt.links.new(blend(nt,dirt,c,grime),old)
        nt=ink.node_tree
        u=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        decay=noise(nt,scaled(nt,u,(1280,639,470)),1.,2.75)
        dull=noise(nt,u,413,2.1)
        mark=op(nt,'ADD',op(nt,'MULTIPLY',.55,decay),op(nt,'MULTIPLY',.45,dull))
        spot=op(nt,'MULTIPLY',9.,op(nt,'SUBTRACT',mark,(.624,.657,.598,.561,.579)[j]))
        bs=nt.nodes['Principled BSDF']
        nt.links.new(blend(nt,spot,tuple(ink.diffuse_color),tuple(ma.diffuse_color)),bs.inputs['Base Color'])
        nt.links.new(op(nt,'ADD',.152,op(nt,'MULTIPLY',.442,mark)),bs.inputs['Roughness'])
        emboss(nt,bs,mark,.039,.41)
        # Mould line in the rounded toe and dark residue at the outer corners.
        block('Mould line',(0,-17.887,4.45),(20.97,.113,.16),
            'Bakelite' if j==4 else 'Beading',.047,p)
        for h in range((4,2,6,8,6)[j]):
            w=g.uniform(.133,.586)
            start=g.uniform(-8.48,4.06)
            length=g.uniform(1.13,5.21)
            v=g.uniform(-14.89,-9.21)
            slope=g.uniform(-.44,.65)
            path=[(start+length*i/8,v+slope*length*i/8+g.gauss(0,.065),7.048+h*.006) for i in range(9)]
            streak('Thumb scrape',path,[w*sin(pi*i/8)**.81 for i in range(9)],
                ('Worn red' if j==4 else ('Rub' if h%2 else 'Beading')),p)
        for end in (-1,1):
            block('Key felt',(end*10.62,.02,-1.23),(.81,29.6,7.68),'Black',.32,p)
    deposit()

def deposit():
    """Broken lines of oxide and dust at the guide and inside key gaps.
    Filings are independent grains, grouped by material to spare object cost."""
    g=random.Random(280)
    vert=[[],[],[]]; faces=[[],[],[]]
    for i in range(233):
        if i<104:
            a=g.uniform(-pi,.27)
            r=12.13+g.expovariate(.34)
            x,y,z=-178+r*cos(a),-254+r*sin(a),D+.02
        elif i<188:
            x=g.choice((-152,-140,-91,-63,-42))+g.gauss(0,3.45)
            y=-329.58+g.uniform(-.56,.59)
            z=D+9.694
        else:
            x=-82+g.uniform(-52,54)
            y=-246+g.choice((-10.,12.15))+g.gauss(0,3.1)
            y=min(-227.54,max(-264.35,y))
            z=MID+14.011
        size=g.uniform(.048,.265)*(.65 if i>188 else 1.)
        if g.random()<.11:size*=1.75
        j=g.choices([0,1,2],weights=[.44,.35,.21])[0]
        v,f=vert[j],faces[j]
        k=len(v)
        a=g.uniform(0,tau)
        for h in range(4):
            t=a+h*pi/2
            v.append((x+size*cos(t)*1.33,y+size*sin(t),z-size*.13))
        v.append((x+.15*size,y-.07*size,z+size*g.uniform(.24,.97)))
        for h in range(4): f.append((k+h,k+(h+1)%4,k+4))
        f.append((k+3,k+2,k+1,k))
    for i,name in enumerate(('Chocolate','Beading','Wear dust')):
        mesh('Dust',vert[i],faces[i],name)


def dial_fittings(p,j):
    """The covers have been off for calibration. The thread of a scratch
    follows the curve of the clear casting rather than the flat scale."""
    g=random.Random(751+j)
    for s in (-1,1):
        x=s*23.
        y=-11.
        ring('Scale eyelet',(x,y,1.613),.63,1.18,.198,'Iron',p,n=32)
        cyl('Scale screw',(x,y,1.83),.84,.35,'Burnish',.147,p,24)
        block('Slot',(x,y,2.013),(1.43,.231,.063),'Black',.027,p,rot=(0,0,g.uniform(0,pi)))
    if j:
        for k in range(3):
            pts=[];w=[]
            for i in range(34):
                t=i/33
                x=12.21+14.4*t+.13*k+.92*sin(t*pi)+g.uniform(-.06,.06)
                y=-11.05+9.*t+.14*k+.319*sin(t*pi)+g.uniform(-.046,.046)
                pts.append((x,y,lens_z(y)+.027+.007*k))
                w.append((.107 if k==0 else .066)*g.uniform(.54,1.11)*sin(t*pi)**.54)
            streak('Perspex scratch',pts,w,'Nickel' if not k else 'Rub',p)
    for i in range(5+j):
        x=g.choice([-1,1])*g.uniform(17.85,26.64)
        y=g.uniform(-13.23,12.7)
        cyl('Dust in crystal',(x,y,5.27),g.uniform(.033,.183),.056,
             'Carbon' if i%2 else 'Nickel',.02,p,8)
    # The seal is dark all round. A few fibres, shed from its edge,
    # have collected on the bottom of the silver channel.
    for k in range(2):
        x=g.uniform(-24.,16.4)
        line('Thread',[ (x+i*.488,-15.36+.19*sin(.69*i+k),5.04+.15*sin(i*.43))
             for i in range(g.randint(5,12))],.077,'Beading',p)
    # Nicks along the black edge of the casing where the cover was pried.
    for x,y in ((-22.,-17.46),(23.,-17.62),(-26.94,17.53)):
        for i in range(3):
            t=g.uniform(.192,.53)
            length=g.uniform(1.3,5.41)
            pts=[(x+length*z/11,y+t*sin(z*.19)+g.uniform(-.09,.09),6.166+.006*i) for z in range(12)]
            streak('Rim chip',pts,[sin(k*pi/11)**.66*g.uniform(.12,.53) for k in range(12)],
               'Iron' if i!=1 else 'Burnish',p)
    # Pilot two has a darker, older ruby. The filament stays at strength 5.
    if j:
        gem=MAT['Ruby'].copy()
        gem.name=P+'Deep red'
        bs=next(n for n in gem.node_tree.nodes if n.type=='BSDF_GLASS')
        bs.inputs['Color'].default_value=(.872,.407,.275,1)
        bs.inputs['Roughness'].default_value=.169
        cover=next(o for o in p.children_recursive if o.name.startswith(P+'Jewel cover'))
        cover.material_slots[0].link='OBJECT'
        cover.material_slots[0].material=gem

def filament(nt,scale,axis_u,axis_v,gain,age):
    """Dirt in the leading edge of the older card. The unequal voltages
    at the ends of the dial give two soft pools across the moving coil."""
    def add(a,b):return op(nt,'ADD',a,b)
    def sub(a,b):return op(nt,'SUBTRACT',a,b)
    def mul(a,b):return op(nt,'MULTIPLY',a,b)
    def sq(a):return mul(a,a)
    left=scale=='ScaleA'
    # Direction of the feed, and long falloff from the aluminium bezel.
    shading=add(.94 if left else .84,mul(axis_u,-.172 if left else .206))
    d=add(sq(mul(sub(axis_u,-.55 if left else .34),1.41)),
          sq(mul(sub(axis_v,.716 if left else -.42),1.94)))
    stain=op(nt,'DIVIDE',.26 if left else .354,add(1.,mul(2.4,d)))
    shade=mul(gain,sub(shading,mul(stain,add(.39,mul(1.,age)))))
    # Thermal inertia of the bulbs suppresses rapid supply variations.
    v=nt.nodes.new('ShaderNodeValue')
    v.label='Warm filament'
    for f in range(-12,856,4):
        t=f/base.FPS
        amp=1+.024*sin(3.86*t)+.013*sin(11.1*t+.43)+.017*sin((7.61 if left else 6.92)*t)
        v.outputs[0].default_value=amp
        v.outputs[0].keyframe_insert(data_path='default_value',frame=f)
    base.sequence(nt)
    nt.animation_data.action.name=P+'Card light '+scale
    return mul(shade,v.outputs[0])


def jamb_scuffs():
    # Scuffed paint from the drawer, with the marks following its direction
    # of withdrawal. Gouges have a core of old primer and a much narrower
    # strip of freshly exposed alloy on only one side of the cut.
    g=random.Random(1957)
    frame=obj('Left return',loc=(0,FRONT,.0),rot=FACE)
    for x,y,size,angle,n in ((-250,-286,19,1.03,4),(-261,-309,15,.37,3),
              (-307,-292,25,-.38,3),(-252,-357,29,1.41,3),
              (-243,-266,8,.104,5),(-151,-266,19,.22,2),(183,-261,27,-.08,2),
              (-264,-387,24,-.456,3),(106,-418,27,.066,3)):
        for i in range(n):
            w=g.uniform(.18,.76) if i else .98
            d=g.uniform(.48,1.09)*size
            h=g.uniform(-.16,.16)+angle
            y0=y+g.uniform(-1.41,1.5)
            x0=x+g.uniform(-1.26,1.22)
            pts=[];ws=[]
            for j in range(24):
                t=j/23-.5
                u=x0+cos(h)*t*d
                v=y0+sin(h)*t*d+g.gauss(0,.091)
                if abs(u)<246.7 and -412.7<v<-269.4:continue
                pts.append((u,v,.034+.007*i))
                ws.append(max(.025,w*(1.-4*t*t)**.67*g.uniform(.47,1.34)))
            if len(ws)>=3:
                streak('Enamel score',pts,ws,'Primer' if i%2 else 'Beading',frame)
                streak('Fresh cut',[(a+.12,b-.22,z+.009) for a,b,z in pts],
                       [w*.57 for w in ws],'Rim' if i%3 else 'Cadmium',frame)
    # Partial compression rings under the two replacement cup washers.
    for x,y in ((-264,-303),(-229,-262),(-94,-262),(264,-382)):
        for j in range(4):
            a=g.uniform(-2.91,2.72)
            wear_arc('Old washer',(x+g.uniform(-.61,.49),y,.032+j*.012),
                     g.uniform(5.48,6.94),a,a+g.uniform(.61,2.2),g.uniform(.38,1.06),
                     'Fibre washer' if j==1 else 'Primer',frame,24,.38)
    # Old rub downwards near the cutout. The grooves run across the
    # grey paint but never extend past the rollover into empty space.
    for j in range(4):
        y=-339.4-j*5.74
        k=0
        for x in (-284,-267,-251):
            a=g.uniform(-.8,-.11)
            b=g.uniform(.36,.85)
            l=min(g.uniform(2,11),-246.86-x)
            ys=y+g.uniform(-1,2)
            pts=[(x+t*.1*l,ys+sin(t*.24)*a,.021+k*.007) for t in range(11)]
            streak('Wipe line',pts,[sin(t*pi/10)**.82*b*g.uniform(.28,1.45) for t in range(11)],
                   'Primer' if g.random()<.5 else 'Rub',frame)
            k+=1


def build():
    global COLL,ROOT,MAT,rng,MESH_CACHE,MARKS
    MESH_CACHE={}
    MARKS={}
    COLL=bpy.data.collections.new('TAPE')
    bpy.context.scene.collection.children.link(COLL)
    ROOT=None
    ROOT=obj('Machine',loc=(SLOT_X*1000,0,0))
    rng=random.Random(SEED)
    MAT={}
    materials()
    for name,col in [('Chocolate','#392724'),('Polyester','#614133')]:
        ma=material(name,col,.11,.71)
        ma.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.125
    material('Beading','#575653',.04,.48)
    material('Roll edge','#755142',.22,.55)
    stock_finish()
    surfaces()
    crystal()
    stock('ScaleA','#D76F31','#FFBD78',.31)
    stock('ScaleB','#B87432','#FFB963',.56)
    hard_finishes()
    enclosure()
    for i in range(2): spool(i)
    tape()
    rollers()
    headstack()
    controls()
    for i in range(2): meter(i)
    tape_finishes()
    field_marks()
    fasteners()
    jamb_scuffs()
    return_wiring()
    workshop()
    contact_wear()
    for (name,finish,parent,rot,loc),(v,f) in MARKS.items():
        mesh(name,v,f,finish,loc,parent,rot)
    MARKS.clear()
    MESH_CACHE.clear()
