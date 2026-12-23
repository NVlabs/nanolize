"""Fixed optical return and ground braid on the LUT.
Right handed. Local +X points into the view, +Y back to the eye, Z up.
The useful crop is roughly -260..+310 mm in z, 0..+110 mm in x.
"""
import random
from math import sin,cos,pi,tau
from mathutils import Vector
import base as b, shared as s
import region_steel_paint as paint
import region_steel_braid as braid
import region_steel_bolts as bolts

SEED=413507
STUD_PAIRS=(
    ((.073,-.182),(.042,-.235),.047),
    ((.054,.221),(.026,.274),.044),
    ((-.06,-.163),(-.095,-.195),.047),
    ((-.052,.218),(-.096,.267),.044))
BRACKET_BOLTS=((.042,.065),(.041,-.033),(-.061,.112),(-.094,-.093))
CLIP_Z=tuple(pt[2] for pt in braid.KEEPERS)
LUGS=(.179,-.123)
MATERIALS={
 # sRGB albedo, metal fraction, roughness, spatial scale and relief
 'red':    ('AB4229',.16,.50,23,.00046),
 'primer': ('632B22',.23,.54,48,.00051),
 'sun':    ('C87659',.11,.59,27,.00045),
 'iron':   ('414040',.65,.44,90,.00024),
 'zinc':   ('959892',.69,.40,154,.00016),
 'dull':   ('78766D',.62,.54,143,.00019),
 'plated': ('B3B4AD',.77,.345,220,.000084),
 'wrap':   ('D7D2BF',.21,.53,64,.00028),
 'dark':   ('222123',.18,.61,102,.00023),
 'wire':   ('B6B1A6',.78,.33,176,.000115),
 'old':    ('704936',.63,.54,166,.00019),
 'stud':   ('57534D',.78,.47,182,.00012),
 'seal':   ('262327',.05,.62,150,.00016),
 'gland':  ('69583F',.78,.39,154,.00013),
 'weld':   ('693224',.47,.48,109,.00051),
}
COATS=(('mill','452621'),('patch','5C261B'),('baked','6F3021'))
RZ=(-pi/2,0,0)                            # cylinder axis along +Y

def materials(k):
    mats={key:k.mat(key,c,metal,r,noise=n,bump=d)
          for key,(c,metal,r,n,d) in MATERIALS.items()}
    for name,c in COATS:
        mats[name]=k.mat(name,c,.18,.54,noise=155,bump=.00026)
    return mats

def sheet(k,par,name,outline,y0,y1,mat,bev=.0012):
    """Plate cut in X/Z, seen from its +Y side. Orient winding here."""
    n=len(outline)
    if sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(outline,outline[1:]+outline[:1]))<0:
        outline=outline[::-1]
    v=[(x,y,z) for y in (y0,y1) for x,z in outline]
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((j+n,(j+1)%n+n,(j+1)%n,j) for j in range(n))
    return k.mesh(name,v,faces,mat,par,bevel=bev)


def shield(k,m,par):
    # Closed return with scarfed and doubled ends, and a packing seam.
    outline=[(-.159,-.414),(.018,-.414),(.053,-.352),(.053,-.144),
             (.044,-.112),(.044,.164),(.052,.19),(.052,.384),(-.159,.415)]
    sheet(k,par,'Cheek heat screen',outline,-.023,.000,m['patch'],.002)
    k.box('Back angle',(-.149,.046,.004),(.020,.092,.744),m['mill'],par,bevel=.003)
    k.box('Seating gasket',(-.048,.003,.0),(.168,.006,.73),m['seal'],par,bevel=.0009)
    fl=[(-.142,-.341),(.072,-.341),(.101,-.301),(.101,-.181),(.078,-.125),(-.142,-.125)]
    # Two knocks in the sheared rear lip, short of the washer seats.
    lip=fl[:3]+[(.101,-.273),(.10009,-.266),(.10047,-.261),
                (.101,-.239),(.101,-.213),(.09947,-.209),(.1001,-.201),
                (.101,-.198)]+fl[3:]
    sheet(k,par,'Flange return',lip,.006,.032,m['mill'],.00178)
    upper=[(-.142,.165),(.058,.165),(.086,.190),(.086,.365),(-.142,.365)]
    sheet(k,par,'Top ear',upper[:3]+[(.086,.197),(.0849,.201),
          (.086,.211),(.086,.252),(.08413,.257),(.086,.268)]+upper[3:],
          .006,.029,m['mill'],.0016)
    sheet(k,par,'Shoulder upper',[(x-.004,z+.003) for x,z in upper],.029,.044,m['baked'])
    sheet(k,par,'Shoulder lower',[(x-.004,z-.005) for x,z in fl],.032,.047,m['patch'])
    sheet(k,par,'Web', [(-.142,-.125),(.066,-.125),(.066,.165),(-.142,.165)],.006,.018,m['patch'])
    sheet(k,par,'Backing shim',[(-.142,-.119),(.06,-.119),(.06,.162),(-.142,.162)],.018,.023,m['mill'],.0008)
    # Fold seen edge-on by the lens.
    k.box('Scorched hem',(.047,-.014,.015),(.008,.028,.313),m['iron'],par,bevel=.0013)


def keeper(k,m,par,j,z):
    """A spring passivated P-clip, rubber lining, turned ear and fastener."""
    x,y,_=braid.KEEPERS[j]
    ob=k.empty('Keeper %d'%j,(x,y,z),(0,(.064,-.099,.119)[j],0),par)
    # The pad is welded to the red web. The thin strap peels off the ear,
    # encircles the cable and returns over its own double thickness.
    k.box('Stand-off',(-.017,-.023,0),(.019,.031,.024),m['iron'],ob,bevel=.0016)
    strap=('dull','zinc','gland')[j]
    width=(.0112,.0169,.0126)[j]
    for r0,r1,z1,ma in ((.00539,.00727,width+.0042,'seal'),(.00714,.00885,width,strap)):
        path=[(-.018,r0*-1.06),(-.006,-r0)]
        path.extend((r0*cos(a),r0*sin(a)) for i in range(23)
                    for a in [-pi/2+1.72*pi*i/22])
        path.extend([(-.009,.001),(-.013,-r0+.002),(-.018,-r0+.002)])
        # Rounded bend made from an offset ribbon swept in the XY plane.
        n=len(path)
        v=[]
        for t,(u,w) in enumerate(path):
            g=(Vector(path[min(t+1,n-1)])-Vector(path[max(t-1,0)])).normalized()
            for a,b1 in ((0,-1),(r1-r0,-1),(r1-r0,1),(0,1)):
                v.append((u+a*g.y,w-a*g.x,b1*z1/2))
        faces=[(0,1,2,3)]
        for i in range(n-1):
            for t in range(4):
                a=4*i+t
                c=4*i+(t+1)%4
                faces.append((a,c,c+4,a+4))
        faces.append((4*n-1,4*n-2,4*n-3,4*n-4))
        faces[1:-1]=[tuple(reversed(q)) for q in faces[1:-1]]
        clip=k.mesh('Neoprene' if ma=='seal' else 'Keeper bend',v,faces,m[ma],ob,bevel=.00027)
        for f in clip.data.polygons[1:-1]:
            if f.index%2==0: f.use_smooth=True
    # Folded mounting tongue, off-centre rivets and dressed screw slots.
    k.box('Retainer tongue',(-.018,-.0049,.0004),(.0117,.0028,width),m[strap],ob,bevel=.00084)
    k.cyl('Rivet seat',(-.017,-.00296,0),.00551,.00124,m['iron'],ob,RZ,n=20,bevel=.00028)
    k.cyl('Clamp fastener',(-.017,-.00108,0),.00467,.00287,
          m['stud' if j!=1 else 'zinc'],ob,RZ,n=24 if j!=1 else 6,bevel=.00053)
    if j==1:
        k.cyl('Rivet dimple',(-.017,.00030,0),.00188,.00027,m['iron'],ob,RZ,n=12)
    else:
        drive(k,m,ob,-.71 if j else .31)


def eye(k,m,par,j,z,ma):
    """Forged ear on the return. A D-shaped tab bored on Z, left flat
    leads into the mounting pad. The gland is accessible from the other side.
    """
    x,y=braid.PIN_XY
    n=36
    sign=(1,-1)[j]
    # Concentric rings run around the 16 mm inlet in the same direction.
    # The straight sided shoulder is 30 mm wide at the base of the pad.
    v,f=[],[]
    for step in (.00765,.0133):
        for outer in (False,True):
            for i in range(n):
                a=tau*i/n
                if outer:
                    d=.01555 if cos(a)>=0 else .01555/max(abs(sin(a)),-cos(a)*.62)
                else:
                    d=.00805
                v.append((x+cos(a)*d,y+sin(a)*d,z+sign*step))
    for i in range(n):
        t=(i+1)%n
        for face in ((i,t,n+t,n+i),(n+i,n+t,3*n+t,3*n+i),
                     (2*n+i,3*n+i,3*n+t,2*n+t),(i,2*n+i,2*n+t,t)):
            f.append(face[::sign])
    e=k.mesh('Bored ear',v,f,ma,par,bevel=.00058)
    for f in e.data.polygons:
        if f.index%4==3 or (f.index%4==1 and cos(tau*(f.index//4+.5)/n)>0):
            f.use_smooth=True
    # Behind the nut only the threaded stem passes through the lug.
    k.cyl('Lock stem',(x,y,z+sign*.0121),.0079,.0093,m['stud'],par,n=32)
    k.cyl('Pin shoulder',(x,y,z+sign*.01368),.0117,.00096,m['zinc'],par,n=32,bevel=.00018)


def sleeves(k,m,par):
    for j,z in enumerate(CLIP_Z):
        keeper(k,m,par,j,z)
    for j,z in enumerate(LUGS):
        # The mechanical shoulder of each projecting ear lies against one
        # of the raised straps; an escutcheon covers the bedded joint.
        h=.044 if not j else .047
        ma=m['baked' if j else 'patch']
        ol=[(.043,z-.014),(.059,z-.014),(.065,z-.008),
            (.065,z+.011),(.062,z+.0148),(.042,z+.0148)]
        sheet(k,par,'Lug',ol,h-.0007,.064,ma,.00142)
        eye(k,m,par,j,z,ma)
        if j:
            k.box('Double block',(.051,.0339,z+.0078),(.024,.0267,.0149),m['mill'],par,bevel=.0013)
            k.box('Lug tongue',(.051,.0318,z-.0031),(.024,.0291,.0082),m['mill'],par,bevel=.0009)
        x,y=braid.PIN_XY
        sign=(1,-1)[j]
        for name,d,rad,ht,ma,n,bevel in (
              ('Packing',.00658,.0146,.00233,'iron',24,.00053),
              ('Thimble',-.012,.0114,.0058,'stud',36,.00043),
              ('Lip',-.0155,.0109,.0017,'zinc',32,.00031),
              ('Ferrule',-.0204,.0087,.0082,'zinc',32,.00044),
              ('Rubber shoulder',-.024,.00775,.004,'dark',32,.00072),
              ('Swage',.01583,.0108,.00356,'gland',24,.00045)):
            k.cyl(name,(x,y,z+d*sign),rad,ht,m[ma],par,(0,0,(.105,.45)[j]),n=n,bevel=bevel)
        gland(k,m,par,x,y,z-.0021*sign,(.105,.45)[j])
        for q in range(3):
            k.cyl('Top seal band',(x,y,z-sign*(.0174+.00155*q)),.00889,.00054,
                  m['iron'],par,n=32,bevel=.00011)
        bolts.socket(k,m,par,(.052,.0637,z),(.243,.907)[j])
    stop(k,m,par)


def stop(k,m,par):
    """Small stop pin bedded in a welded double ear. The split retainer
    slides into the neck under the lower ear and the pin is peened above.
    """
    for z in (braid.Z_BOW-.010,braid.Z_BOW+.010):
        k.box('Stop ear',(.075,.017,z),(.030,.012,.0044),m['patch'],par,bevel=.001)
    x,y,z=.0864,.019,braid.Z_BOW
    k.cyl('Stop pin',(x,y,z),.0034,.0256,m['stud'],par,n=24,bevel=.00024)
    k.cyl('Stop buffer',(x,y,z),.00578,.0165,m['seal'],par,n=36,bevel=.00056)
    k.cyl('Rivet flange',(x,y,z+.01247),.00488,.00084,m['iron'],par,n=24,bevel=.00017)
    k.cyl('Peened head',(x,y,z+.01335),.00448,.00117,m['zinc'],par,
          n=24,bevel=.00029,r2=.00373)
    k.cyl('Stop neck',(x,y,z-.01375),.00298,.00267,m['iron'],par,n=24)
    k.cyl('Stop foot',(x,y,z-.01472),.00365,.00104,m['stud'],par,n=24,bevel=.00025)
    # A split retainer, flat steel with a void in front of the pin.
    v,f=[],[]
    for i in range(31):
        t=tau*(.402+i*.795/30)
        for rad,h in ((.00294,-.01432),(.00491,-.01432),(.00491,-.01261),(.00294,-.01261)):
            v.append((x+cos(t)*rad,y+sin(t)*rad,z+h))
        if i:
            for j in range(4):
                a=i*4+j
                c=i*4+(j+1)%4
                f.append((a-4,a,c,c-4))
    f.extend(((0,1,2,3),(123,122,121,120)))
    ring=k.mesh('C washer',v,f,m['wire'],par,bevel=.00022)
    for p in ring.data.polygons:
        p.use_smooth=p.index<120 and p.index%2==1


def fittings(k,m):
    p=k.empty('Camera port',b.PORT_CHEEK,(0,0,b.PORT_YAW),b.LUT)
    stains=paint.stencil([point for a,c,h in STUD_PAIRS[:2] for point in (a,c)])
    for layer,(name,c) in enumerate(COATS):
        paint.paint(m[name],layer,stains,p)
    for key in ('wire','stud','plated','old','gland','iron','zinc','dull'):
        paint.patina(m[key],.000095 if key=='plated' else .00018)
    for key in ('stud','plated','old'):
        paint.tool_marks(m[key])
    shield(k,m,p)
    seam(k,m,p)
    bolts.studs(k,m,p,STUD_PAIRS,BRACKET_BOLTS)
    sleeves(k,m,p)
    braid.build(k,m,p)
    finishing(k,m,p)


def finishing(k,m,par):
    """Fretted ferrule edges, socketed end fittings on the permanent lead,
    stub welds on the stop ears and the stepped brackets."""
    for x,z,y in ((-.016,.180,.044),(-.015,-.163,.047)):
        k.cyl('Terminal seat',(x,y+.0023,z),.0177,.005,m['seal'],par,RZ,n=28,bevel=.00046)
        k.cyl('Cable terminal',(x,y+.0092,z),.0133,.013,m['iron'],par,RZ,n=6,bevel=.00076)
        k.cyl('Cable boot',(x,y+.016,z),.0083,.0067,m['seal'],par,RZ,n=20,bevel=.00072)
    # Six staggered beads. Millimetre scale variation catches the sun at
    # the heat shield reliefs where the metal was built up by hand.
    rng=random.Random(SEED)
    beadlines=[((.066,.017,h-.003),(.066,.017,h+.003),.0018)
               for h in (braid.Z_BOW-.010,braid.Z_BOW+.010)]
    beadlines += [
        ((.0425,.045,.171),(.0425,.045,.190),.0019),
        ((.052,.044,.194),(.061,.044,.194),.0017),
        ((.046,.047,-.137),(.06,.047,-.137),.00155),
        ((.060,.018,.085),(.060,.018,.143),.0016),
    ]
    v,f=[],[]
    for p,q,rad in beadlines:
        a=Vector(p)
        t=Vector(q)-a
        step=t.normalized()
        x=step.cross(Vector((0,1,0))).normalized()
        y=step.cross(x)
        n=max(14,round(t.length/.00052))
        start=len(v)
        for j in range(n+1):
            u=j/n
            r=rad*(rng.uniform(.94,1.05)+.14*sin(tau*5.32/6*j))*(.61 if j in (0,n) else 1.)
            cen=a+u*t+x*rng.uniform(-.00025,.00025)+y*rng.uniform(-.00016,.00016)
            v.extend(cen+r*(x*cos(angle)+y*sin(angle)) for i in range(7) for angle in [tau*i/7])
            if j==0: continue
            for i in range(7):
                c=start+(j-1)*7
                d,e=c+i,c+(i+1)%7
                f.append((d,e,e+7,d+7))
        f.append(tuple(reversed(range(start,start+7))))
        f.append(tuple(range(len(v)-7,len(v))))
    k.mesh('Fillet beads',v,f,m['weld'],par,smooth=True)
    # Surface of the ground lead is protected by crimp rings at its two ends.
    for j,z in enumerate(LUGS):
        x,y=braid.PIN_XY
        sign=(1,-1)[j]
        k.cyl('Compression seat',(x,y,z+sign*.00519),.0139,.00079,m['iron'],par,n=32,bevel=.00019)
        k.cyl('Crimp edge',(x,y,z-sign*.02367),.00893,.00109,m['stud' if j else 'zinc'],
              par,n=32,bevel=.00026)
        k.cyl('Lip seat',(x,y,z-sign*.01381),.01156,.00053,m['iron'],par,n=28,bevel=.00012)


def drive(k,m,ob,angle):
    """Two forged shoulders separated by a true slot across a small head."""
    v,f=[],[]
    for sign in (-1,1):
        start=len(v)
        r=.00452
        for j,(d,r1) in enumerate(((.00021,r),(.00089,r),(.00136,r-.00049))):
            for i in range(13):
                a=.14+(pi-.28)*i/12
                x,z=sign*r1*cos(a),sign*r1*sin(a)
                v.append((-.017+x*cos(angle)+z*sin(angle),d,z*cos(angle)-x*sin(angle)))
            if j:
                for i in range(13):
                    a=start+(j-1)*13+i
                    c=start+(j-1)*13+(i+1)%13
                    f.append((a,a+13,c+13,c))
        f.append(tuple(range(start,start+13)))
        f.append(tuple(reversed(range(start+26,start+39))))
    o=k.mesh('Slotted head',v,f,m['zinc'],ob)
    for p in o.data.polygons:
        p.use_smooth=(p.index%28)<26 and p.index%28 not in (12,25)


def seam(k,m,par):
    """Starts and stops in the corner fillet. The middle fills first,
    leaving crescent ripples that fade into the two faces of the land."""
    v,f=[],[]
    rng=random.Random(24614)
    prof=((-.12,1.03),(.084,.917),(.266,.775),(.393,.648),(.56,.504),
          (.779,.269),(.911,.088),(1.01,-.177),(-.164,-.19))
    count=len(prof)
    for x,y,lo,hi,r in ((.082,.029,.209,.249,.00389),(.082,.029,.260,.281,.00329),
                        (.097,.032,-.284,-.241,.00374),(.097,.032,-.227,-.211,.00316)):
        n=round((hi-lo)/.00068)
        start=len(v)
        phase=rng.uniform(0,tau)
        rate=1.2
        for j in range(n+1):
            rate=min(1.76,max(.86,rate+rng.uniform(-.25,.235)))
            phase+=rate
            h=lo+(hi-lo)*j/n
            t=r*(rng.uniform(.943,1.039)+.082*sin(j*.287))*min(1.,.31+.14*min(j,n-j))
            bias=.058*sin(j*.429+.18)+rng.uniform(-.046,.046)
            for u,w in prof:
                weight=max(0.,1.-(u-w)**2)
                q=phase+1.89*(u-w-.05)**2
                ripple=(.055*cos(q)-.017*sin(q*2)+rng.uniform(-.021,.021))*weight
                v.append((x+t*(u*(1+bias)+ripple),y+t*(w*(1-bias)+ripple),h))
            if j:
                for i in range(count):
                    a=start+(j-1)*count+i
                    c=start+(j-1)*count+(i+1)%count
                    f.append((a,a+count,c+count,c))
        f.extend((tuple(range(start,start+count)),tuple(reversed(range(len(v)-count,len(v))))))
    paint.patina(m['weld'],.00019)
    k.mesh('Shoulder seam',v,f,m['weld'],par,smooth=True)


def gland(k,m,par,x,y,z,theta):
    """Brass compression nut. Two turned bevels and a narrow undercut."""
    verts,faces=[],[]
    for j,(h,r) in enumerate(((-.0075,.01251),(-.00656,.01362),
                              (-.00519,.01362),(-.0048,.0131),(-.00442,.01362),
                              (.00635,.01362),(.0075,.01212))):
        for i in range(6):
            t=theta+tau*i/6
            verts.append((x+r*cos(t),y+r*sin(t),z+h))
            if j:
                a=(j-1)*6+i
                c=(j-1)*6+(i+1)%6
                faces.append((a,c,c+6,a+6))
    faces.extend((tuple(reversed(range(6))),tuple(range(len(verts)-6,len(verts)))))
    ob=k.mesh('Compression nut',verts,faces,m['gland'],par,bevel=.00021)
    ob.data.materials.append(m['old'])
    for face in ob.data.polygons[12:18]:face.material_index=1
