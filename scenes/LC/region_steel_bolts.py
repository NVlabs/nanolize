"""Cross-drilled hex bolts and lockwire at the optical port.
Ports in opposite flats. A loop follows the first head back to its hole,
then a twisted pair bridges the flats, with the tag end folded back.
"""
from math import pi,tau,sin,cos,sqrt
from mathutils import Vector
import random

UP=Vector((0,1,0))
N=16
R=.0168
FLAT=R*sqrt(.75)
WIRE=.000683
RING=.00127
PITCH=.00547
BORE=.007
SEED=6144
RZ=(-pi/2,0,0)


def washer(k,m,par,cen,phase,ma):
    """Spring ring with rectangular profile, not a length of round stock."""
    n=34
    v=[]
    f=[]
    for i in range(n+1):
        a=phase+(tau-.107)*i/n
        for r,dep in ((.0105,0),(.01798,0),(.01798,.0042),(.0105,.0042)):
            v.append(cen+Vector((r*cos(a),dep+.00067*i/n-.00031,r*sin(a))))
        if i:
            for j in range(4):
                a=i*4+j
                c=i*4+(j+1)%4
                f.append((a-4,c-4,c,a))
    f.extend(((3,2,1,0),(4*n,4*n+1,4*n+2,4*n+3)))
    ob=k.mesh('Spring washer',v,f,ma,par,bevel=.00033)
    for p in ob.data.polygons:
        p.use_smooth=p.index<4*n and p.index%2==1


def forging(k,m,par,p,u,ma,phase):
    """Three low upset ribs in the die, centred between rim and pilot.
    They bed into the head to catch a grazing light on one flank only."""
    verts,faces=[],[]
    for j in range(3):
        a=phase+tau*j/3
        t=u*cos(a)+UP.cross(u)*sin(a)
        v=UP.cross(t)
        base=len(verts)
        for h,r in ((.01370,.00108),(.01440,.00094),(.01474,.00055)):
            for n in range(10):
                b=tau*(n-2)/10
                x=.00884 if n<5 else .00451
                verts.append(p+UP*h+t*(x+r*cos(b))+v*(r*sin(b)))
        for a in (base,base+10):
            for i in range(10):
                c=a+i
                d=a+(i+1)%10
                faces.append((c,d,d+10,c+10))
        faces.append(tuple(range(base+20,base+30)))
        faces.append(tuple(range(base+9,base-1,-1)))
    ob=k.mesh('Forging',verts,faces,ma,par)
    for q in ob.data.polygons:
        q.use_smooth=q.index%22<20


def hexagon(k,m,par,p,u,ma):
    """Solid bolt with a through-bore, countersunk lips and a turned crown."""
    v=UP.cross(u)
    verts=[]
    faces=[]
    def add(h,rad):
        ids=[]
        for j in range(6):
            a=tau*(j-.5)/6
            ids.append(len(verts))
            verts.append(p+UP*h+(u*cos(a)+v*sin(a))*rad)
        return ids
    lo=add(.0,R-.0012)
    foot=add(.00108,R)
    top=add(.01228,R)
    faces.append(tuple(reversed(lo)))
    for j in range(6):
        jj=(j+1)%6
        faces.append((lo[j],lo[jj],foot[jj],foot[j]))
        if j not in (0,3):
            faces.append((foot[j],foot[jj],top[jj],top[j]))
    inside=[]
    for i,sign in ((0,1),(3,-1)):
        # Both holes share the same angle convention in the v/Y plane.
        # Reverse the negative flat to give its normal the opposite sense.
        loop=[]
        for depth,rad in ((FLAT,RING+.00036),(FLAT-.00038,RING)):
            ids=[]
            for j in range(N):
                a=tau*j/N-3*pi/4
                ids.append(len(verts))
                verts.append(p+u*(depth*sign)+v*(rad*cos(a))+UP*(BORE+rad*sin(a)))
            loop.append(ids)
        out,inn=loop
        inside.append(inn)
        corners=[foot[i],foot[i+1],top[i+1],top[i]] if sign>0 else [foot[i+1],foot[i],top[i],top[i+1]]
        for j in range(4):
            idx=[corners[j],corners[(j+1)%4]]
            idx.extend(out[h%N] for h in range((j+1)*4,j*4-1,-1))
            faces.append(tuple(idx[::sign]))
        for j in range(N):
            j1=(j+1)%N
            faces.append((out[j],out[j1],inn[j1],inn[j])[::sign])
    fr,bk=inside
    for j in range(N):
        j1=(j+1)%N
        faces.append((fr[j],fr[j1],bk[j1],bk[j]))
    # The lathe tool cuts a narrow slope to a slightly recessed seat.
    end=top
    for i,(rad,y) in enumerate(((.01365,.0140),(.0129,.01431),(.01177,.01431),(.01131,.01405),(.0099,.01401))):
        ids=[]
        for j in range(36):
            a=tau*(j-3)/36
            ids.append(len(verts))
            verts.append(p+UP*y+(u*cos(a)+v*sin(a))*rad)
        if i:
            faces.extend((end[j],end[(j+1)%36],ids[(j+1)%36],ids[j]) for j in range(36))
        else:
            for j in range(6):
                # Flat to round transition, three narrow triangles either side of centre.
                corners=(top[j],top[(j+1)%6])
                for q in range(6):
                    a=j*6+q
                    faces.append((corners[q//3],ids[(a+1)%36],ids[a]))
                faces.append((*corners,ids[j*6+3]))
        end=ids
    faces.append(tuple(end))
    ob=k.mesh('Drilled bolt',verts,faces,ma,par,bevel=.000235)
    # Bore darkening inside the cap. The light still travels through it.
    ob.data.materials.append(m['iron'])
    for poly in ob.data.polygons[51:67]:poly.material_index=1


def loop_around(p,u,sign):
    v=UP.cross(u)
    height=FLAT+.00079
    half=R/2+.0004
    # Trace three flats from the far hole. The wire never dives through a corner.
    w=v*sign
    path=[p-u*(FLAT-.0004),p-u*(FLAT+.00054),p-u*height+w*(half-.00044),
          p-u*(height-.00051)+w*(half+.00051),p+w*(R+.00085),
          p+u*(height-.00053)+w*(half+.00055),p+u*height+w*(half-.00043),
          p+u*height+w*(.0015)]
    return path


def seizing(k,m,par,centers,axes,j):
    # The loose strand wraps the rim before it is twisted to the drilled one.
    a,c=centers
    u,v=axes
    p=a+u*(FLAT+.00145)
    q=c+v*(FLAT+.00145)
    side=UP.cross((q-p).normalized())
    # Last turn of the pliers introduces a slight set into the finished span.
    camber=side*(.00144 if j else -.00224)+UP*.00094
    turns=max(4,round((q-p).length/PITCH))
    for sign in (1,-1):
        pts=[]
        if sign==1:
            pts.append(a-u*(FLAT+.00048))
            pts.append(a+u*(FLAT+.00031))
        else:
            pts.extend(loop_around(a,u,-1))
        for i in range(turns*10+1):
            phase=i*tau/10
            t=i/(turns*10)
            h=UP*sin(phase)
            pts.append(p.lerp(q,t)+camber*(4.*t*(1.-t))+(side*cos(phase)+h)*(WIRE*.99*sign))
        if sign==1:
            pts.extend(reversed(loop_around(c,v,-1)))
        else:
            pts.extend((c+v*(FLAT+.00024),c-v*(FLAT+.0005)))
        k.tube('Seizing',pts,WIRE,m['wire'],par,res=1 if j<2 else 0)
    if j>1:
        return
    # Pigtail on the outside of the second head, kinked back toward the flat.
    start=c-v*(FLAT+.00054)
    across=v.cross(UP)*(-1. if j==0 else 1.)
    for sign in (-1,1):
        pts=[]
        for i in range(39):
            t=i/38
            theta=t*7*pi
            s=sign*WIRE*.98
            x=(.025-.003*j)*t-(.020-.002*j)*t**3
            z=.014*t*t+.002*t**4
            tangent=-v*((.025-.003*j)-3*(.020-.002*j)*t*t)+across*(.028*t+.008*t**3)
            normal=tangent.normalized().cross(UP)
            pts.append(start-v*x+across*z+UP*((.0017-.005*j)*t+s*sin(theta))+normal*s*cos(theta))
        k.tube('Folded tail',pts,WIRE,m['wire'],par)


def lacquer(k,par,x,z,rad,phase,j):
    """Cured witness paint in relief on the two smaller retainer heads.
    One stroke has cracked away from the corner at the spring seat."""
    mat=k.mat('Aged telltale' if j==0 else 'Setting lacquer',
              '8B4A2B' if j==0 else '967B4B',.025,.69,noise=910,bump=.00016)
    rng=random.Random(317+j)
    a=phase+pi/6+(2 if j==0 else 3)*pi/3
    along=Vector((cos(a),0,-sin(a)))
    cross=along.cross(UP)
    root=Vector((x,0,z))
    r=rad*sqrt(.75)
    h=.03686
    # Follow the two-segment radius of the head down to the washer.
    path=[(.00282+j*.00132,h,.32),(.00397+j*.00118,h,.83),(.00547,h,1.),
          (r-.00202,h,.94),(r-.00077,h,.96),(r-.00023,h-.00023,.99),
          (r,h-.0008,1.),(r,h-.0021,.92),(r,h-.0048,.89),
          (r,.0291,.86),(r,.02785,.87),(r+.0001,.02731,.91),
          (r+.00064,.02702,1.1),(.01222,.027,1.16),(.01303,.027,.72),(.01333,.027,.21)]
    if not j:path=path[:9]+[(r,h-.0058,.28)]
    v,f=[],[]
    for i,(d,y,w) in enumerate(path):
        prev=path[max(0,i-1)]
        nxt=path[min(i+1,len(path)-1)]
        up=(along*(prev[1]-nxt[1])+UP*(nxt[0]-prev[0])).normalized()
        drift=(.00037-.000053*i+rng.uniform(-.00011,.00011))*(-1 if j else 1)
        width=(.00106 if j else .00095)*w
        for c in range(8):
            theta=tau*c/8
            l=width*sin(theta)*rng.uniform(.76,1.18)
            dh=(.000154 if c in (0,1,7) else .00046*cos(theta))*rng.uniform(.81,1.13)
            v.append(root+along*d+UP*y+cross*(l+drift)+up*dh)
        if i:
            for c in range(8):
                u=(i-1)*8+c
                b1=(i-1)*8+(c+1)%8
                f.append((u,b1,b1+8,u+8))
    f.extend((tuple(reversed(range(8))),tuple(range(len(v)-8,len(v)))))
    k.mesh('Torque witness',v,f,mat,par,smooth=True)


def studs(k,m,par,pairs,small):
    rng=random.Random(SEED)
    for pair,(one,two,y) in enumerate(pairs):
        centers=[]
        axes=[]
        for j,(x,z) in enumerate((one,two)):
            p=Vector((x,y,z))
            k.cyl('Bearing washer',p+UP*.00165,.021,.00346,m['iron' if j or pair==1 else 'old'],par,RZ,n=36,bevel=.00044)
            if pair<3:
                ring=('zinc','dull','old','zinc','stud','dull')[2*pair+j]
                washer(k,m,par,p+UP*.00345,rng.random()*tau,m[ring])
            bottom=p+UP*(.00763 if pair<3 else .00335)
            ma=m[('stud','plated','old','stud','stud','old','stud','stud')[2*pair+j]]
            d=Vector((two[0]-one[0],0,two[1]-one[1])).normalized()*(1-2*j)
            a=rng.uniform(.29,.62)
            axis=d*cos(a)+UP.cross(d)*sin(a)
            hexagon(k,m,par,bottom,axis,ma)
            if pair<=2:
                forging(k,m,par,bottom,axis,ma,pi/6 if pair else -pi/6)
            centers.append(bottom+UP*BORE)
            axes.append(axis)
        if pair==1:
            centers.reverse()
            axes.reverse()
        seizing(k,m,par,centers,axes,pair)
    for index,(x,z) in enumerate(small):
        k.cyl('Machine bolt seat',(x,.025,z),.014,.004,m['iron'],par,RZ,n=24,bevel=.0006)
        phase=rng.uniform(-pi,pi)
        rad=(.0106,.0116,.0106,.011)[index]
        k.cyl('Machine bolt',(x,.03186,z),rad,.010,m['old' if index==0 else 'stud'],par,
              (-pi/2,phase,0),n=6,bevel=.0008)
        if index<2:
            lacquer(k,par,x,z,rad,phase,index)


def socket(k,m,par,p,rotation):
    """Recessed drive on a smaller lug screw. 6 mm hex key."""
    p=Vector(p)
    k.cyl('Lug spring',p+UP*.0008,.00848,.0018,m['iron'],par,RZ,n=28,bevel=.00018)
    v,f=[],[]
    # Round shank, bevel, six-sided inlet and bottom.
    for rad,h,n in ((.00647,.00163,24),(.00647,.0061,24),(.00582,.00686,24),
                    (.00386,.00686,6),(.00344,.00642,6),(.00344,.00317,6)):
        v.extend(p+Vector((rad*cos(a),h,-rad*sin(a))) for i in range(n)
                 for a in [rotation+tau*i/n])
    f.append(tuple(reversed(range(24))))
    for s0 in (0,24):
        for i in range(24):
            a,t=s0+i,s0+(i+1)%24
            f.append((a,t,t+24,a+24))
    for i in range(6):
        f.append(tuple(48+(4*i+j)%24 for j in range(5))+(72+(i+1)%6,72+i))
    for s0 in (72,78):
        for i in range(6):
            a,t=s0+i,s0+(i+1)%6
            f.append((a,t,t+6,a+6))
    f.append(tuple(range(84,90)))
    ob=k.mesh('Lug screw',v,f,m['stud'],par,bevel=.00011)
    ob.data.materials.append(m['dark'])
    for face in ob.data.polygons:
        face.use_smooth=1<=face.index<=24
        if face.index>60: face.material_index=1
