"""Exposed inboard edge of the two LM pressure frames.
The small relief is built in the local plane of the metal, in millimetres.
"""
from math import sin, cos, exp, pi, asin
from random import Random
from mathutils import Vector as V
import shared, craft
from region_window_form import spindle
from region_window_optics import Graph
from region_window_wear import tint,noise

def mixes(k,m):
    m.update(cement=k.mat('Grey polysulfide','58534C',.095,.46,noise=285,bump=.00019),
             neck=k.mat('Sealant under lip','343234',.036,.69,noise=152,bump=.00017),
             zinc=k.mat('Replaced stud','858A86',.66,.415,noise=292,bump=.000049),
             tin=k.mat('Bent lock washer','87837B',.73,.363,noise=118,bump=.000034),
             keeper=k.mat('Cotton binding','2E2F2F',.014,.735,noise=456,bump=.00012),
             ochre=k.mat('Lock compound','9C5231',.13,.43,noise=192,bump=.00008),
             lip=k.mat('Shorn rim','92958B',.79,.396,noise=272,bump=.00003),
             primer=k.mat('Thin zinc primer','69664E',.34,.573,noise=231,bump=.000039))
    for i,name in enumerate(('tin','keeper','zinc','cement','neck','lip','primer','ochre')):
        craft.vary(m[name],hue=.012,value=.33,rough=.14,scale=64,seed=110+i)
    # Differences between compressed and exposed velvet, brushed with a glove.
    bs=craft.principled(m['flock'])
    g=Graph(m['flock'],clear=False)
    p=g.node('TexCoord',1).outputs['Object']
    nap=noise(g,2,p,58,3.4)
    crushed=g.falloff(3,nap,.37,.69)
    g.set(bs,'Sheen Weight',g.math(4,'MULTIPLY_ADD',crushed,-.19,.32))
    g.set(bs,'Sheen Tint',tint(g,4,crushed,shared._rgba('706D69'),shared._rgba('4D4A45')))
    g.set(bs,'Roughness',g.math(4,'MULTIPLY_ADD',crushed,-.2,.86))

def bead(k,m,win,rim):
    """Uneven squeeze-out at the lip. The pinched portion under the spring
    flattens and narrows. The unbroken fillet follows the three corner radii."""
    rng=Random(659+rim.sign)
    verts=[]; faces=[];slots=[]
    profile=((-6.58,.17),(-6.26,.41),(-5.00,1.66),(-4.36,2.51),(-3.5,2.89),(-2.98,2.88))
    n=len(profile)
    for i,(pt,out,e,u) in enumerate(rim.line):
        g=rim.eye.lerp(pt,shared.LM_LPD_PANES[1])
        c=.42 if rim.sign<0 else .618
        load=exp(-((u-c)/.026)**2) if e==0 else 0
        spread=.31*sin(.948*i+3*e)+.19*cos(2.36*i)+rng.uniform(-.17,.17)
        high=rng.uniform(-.24,.19)+.32*cos(.56*i+e)+.14*cos(2.62*i)
        for j,(r,h) in enumerate(profile):
            t=j/(n-1)
            dr=spread*(1-t)+.66*load
            dh=(high-1.28*load)*sin(t*pi)
            verts.append(g+.001*((r+dr)*out+(h+dh)*rim.n))
            if j:
                a=i*n+j-1
                b=(a+n)%(n*len(rim.line))
                f=(a,a+1,b+1,b)
                faces.append(f if rim.sign<0 else f[::-1])
                slots.append(0 if j in (1,5) else 1)
    o=k.mesh('Squeezed fillet',verts,faces,m['neck'],win,smooth=True)
    o.data.materials.append(m['cement'])
    o.data.polygons.foreach_set('material_index',slots)

def head(k,m,o):
    """Split the shallow domed cap at a milled slot. Beneath the slot is
    the dark base of the screw, visible between its two flanks."""
    profile=[(-.58,7.11,'seat'),(.16,7.47,'seat'),(.48,7.33,'tin'),
             (.88,7.04,'tin'),(1.01,6.66,'tin'),(1.05,5.92,'hardware'),
             (1.42,5.86,'hardware'),(2.3,5.84,'zinc'),(3.35,5.84,'zinc'),
             (3.42,5.76,'toe')]
    o.data=spindle(k,m,'Slot washer',profile,24)
    cap(k,m,o)

def cap(k,m,o):
    v=[]; f=[]; slots=[]
    # The two flanks taper outward very slightly.
    sides=14
    for side in (-1,1):
        for j,(r,h,bite) in enumerate(((5.82,3.4,.61),(5.84,4.13,.615),(5.65,4.62,.67),
                       (5.29,4.98,.73),(4.94,5.15,.81),(4.,5.28,.87))):
            a0=asin(bite/r)
            b=len(v)
            for l in range(sides+1):
                a=a0+(pi-2*a0)*l/sides
                v.append((side*r*.001*cos(a),side*r*.001*sin(a),h*.001))
            if j:
                for l in range(sides+1):
                    u=b+l
                    z=b+(l+1)%(sides+1)
                    f.append((u-sides-1,z-sides-1,z,u))
                    slots.append(2 if l==sides and j<4 else 1 if l==sides or (j==3 and l in (2,3,4)) else 0)
        f.append(tuple(range(b,len(v))))
        slots.append(0)
    cap=k.mesh('Milled cap',v,f,m['zinc'],o,smooth=False)
    cap.data.materials.append(m['lip'])
    cap.data.materials.append(m['toe'])
    cap.data.polygons.foreach_set('material_index',slots)
    # Keep speculars on the round part, preserve hard slot shoulders.
    for i,poly in enumerate(cap.data.polygons):
        poly.use_smooth=(i%76)%15<14 and i%76!=75

    return cap

def lock(k,m,o,side):
    """Part of the tab washer folded up against one flat after torquing."""
    sec=[(2.8,.58,2.99),(6.92,.59,2.98),(7.56,.62,2.7),(8.11,.82,2.64),
         (8.35,1.13,2.58),(8.29,1.61,2.61),(7.97,2.06,2.59),
         (6.1,2.54,2.56),(5.29,2.96,2.53),(5.02,3.39,2.52),(5.01,4.41,2.45),(5.13,4.75,1.83)]
    verts=[]; faces=[]
    for i,(r,z,w) in enumerate(sec):
        for j in (-1,1):
            verts.append((.001*(r+.048*j),.001*w*j,.001*(z+.124*j*i/12)))
        b=i*2
        if i:faces.append((b-2,b,b+1,b-1))
    tab=k.mesh('Folded stop',verts,faces,m['tin'],o,smooth=True)
    tab.rotation_euler.z=pi/6+pi/3*side
    md=tab.modifiers.new('Stamp thickness','SOLIDIFY')
    md.thickness=.00031
    md.offset=0.
    k._bevel(tab,.00013)

def stripe(k,m,o,side):
    """Small irregular witness stroke from the plate across the washer."""
    stroke=[(9.9,-.014,.23),(9.27,.07,.7),(8.23,.048,.86),(7.48,.133,1.),
            (7.28,.69,.84),(6.97,1.05,.8),(5.4,1.1,1.12),(5.19,1.34,.73),
            (5.04,1.87,.89),(5.10,3.77,1.14),(4.89,4.54,.85),(4.35,4.99,.76),
            (3.88,5.17,.56),(3.22,5.17,.13)]
    v=[];f=[]
    for i,(r,h,w) in enumerate(stroke):
        for j in (-1,1):
            v.append((.001*r,.001*(w*j+.244*sin(.87*i)),.001*h))
        b=i*2
        if i:f.append((b-2,b-1,b+1,b))
    s=k.mesh('Torque check',v,f,m['ochre'],o,smooth=True)
    s.rotation_euler.z=pi/6+pi/3*side
    md=s.modifiers.new('Dry film','SOLIDIFY')
    md.thickness=.000135
    md.offset=0.

def fastener(k,m,win,rim,o,j,i):
    if j:return
    # Only the exposed inboard flange. Preserve the pressure fastener pitch.
    if i==(5 if rim.sign<0 else 3):
        head(k,m,o)
    elif i in ((4,7) if rim.sign<0 else (2,6)):
        lock(k,m,o,(i+1)%6)
    elif i in ((3,6) if rim.sign<0 else (4,8)):
        # Pick a flat facing the long unoccupied strip of plate.
        angles=[pi/6+pi/3*a for a in range(6)]
        side=max(range(6),key=lambda s:(o.rotation_quaternion@V((cos(angles[s]),sin(angles[s]),0))).dot(rim.d[0]))
        stripe(k,m,o,side)

def edge_scars(k,m,win,rim):
    """Fretting on exposed enamel. The narrow dings wrap the chamfer
    rather than facing the lens. A few larger tool slips bare the undercoat."""
    rng=Random(1234+rim.sign)
    rr=rng.uniform
    v=[];f=[];s=[]
    # Developed cross section of the frame's 3.5 mm corner, from the
    # shoulder up to the flange. Stand 30 to 50 microns off its surface.
    knots=((8.35,37.86),(8.68,40.7),(9.20,42.),(10,43.11),
           (11.52,43.84),(14.55,44.24),(34.8,44.52))
    def coords(u,a,b):
        n=int(a)
        x=a-n
        w,h=[p*(1.-x)+q*x for p,q in zip(knots[n],knots[n+1])]
        return rim.point(0,u,w-.043,h+.045)+rim.d[0]*b*.001
    centers=(.125,.182,.272,.344,.421,.502,.627,.683) if rim.sign<0 else (.068,.141,.294,.408,.514,.594,.674)
    for i in range(20):
        u=centers[i%len(centers)]+rr(-.014,.019)
        halfsize=rr(1.4,5.3) if i<6 else rr(.25,1.98)
        xc=rr(1.88,3.75)
        run=rr(-.71,.71)
        hw=rr(.37,1.2) if i<6 else rr(.13,.44)
        bare=1 if rng.random()<.26 else 0
        for z in range(10):
            t=2*z/9.-1
            h=hw*rr(.65,1.2)*(1.-.88*t*t)
            a=xc+run*t+rr(-.12,.12)
            b=len(v)
            for y in (-1,0,1):
                v.append(coords(u,min(4.96,max(.15,a+h*y)),t*halfsize))
            if z:
                f.extend(((b-3,b,b+1,b-2),(b-2,b+1,b+2,b-1)))
                s.extend((bare,1 if z<3 or z>7 else bare))
    patch=k.mesh('Spanner marks',v,f,m['lip'],win,True)
    patch.data.materials.append(m['primer'])
    patch.data.polygons.foreach_set('material_index',s)

def binding(k,m,win,rim,profile,sections):
    """A lap of cloth at the joint in the anti-glare baffle. Folded just
    over its narrow free edge, pinched down by the existing rivet.
    The V-shaped notch around the seat is formed in section.
    """
    if rim.sign>0:return
    v=[]; f=[];s=[]
    # Make a rubbing of the existing irregular return. The cloth follows that
    # surface around both sides of the turned lip instead of cutting through it.
    def height(u):
        for (l,a),(r,b) in zip(sections,sections[1:]):
            if u<=r:return a+(u-l)/(r-l)*(b-a)
        return 1
    # shoulder, folds under the rivet, broad run across baffle, over lip
    pts=[(27.18,50.9),(27.48,51.45),(28.65,54.6),(29.63,58.7),
         (30.55,61.86),(31.42,64.8),(32.10,66.6),(33.62,72.),
         (35.05,77.),(36.96,83.8),(38.3,88.5),(39.47,92.67),(41.2,98.8)]+profile[10:]
    widths=(-7.7,-7.35,-6.95,-6.11,-5.76,-5.11,-4.5,-3.98,-3.1,-2.,.1,1.7,3.9,5.37,6.65,7.08,7.44)
    n=len(widths)
    for i,(r,h) in enumerate(pts):
        p0=pts[max(i-1,0)]
        p1=pts[min(i+1,len(pts)-1)]
        dr,dh=(p1[0]-p0[0]),(p1[1]-p0[1])
        norm=(dr*dr+dh*dh)**.5
        for l,w in enumerate(widths):
            skew=.105*(h-62)+.28*sin(.91*i)+.15*cos(.63*l)
            u=.365+(w+skew)/610.
            a=height(u)
            # Pressure rises sharply at the washer. Two shallow wrinkles
            # and a lifted corner remain at the free end.
            wrinkle=exp(-((w+5-.012*(h-65))/.91)**2)*.72+.19*cos(.56*i+.63*l)
            wrinkle+=1.11*exp(-((h-93)/6)**2-((w-7)/2.4)**2)
            tight=exp(-((w/3.9)**2+((h-62)/3.8)**2))
            bump=1.51+wrinkle-.9*tight
            R=27.48+(r-27.48)*a if h>51 else r
            H=51.45+(h-51.45)*a if h>51 else h
            v.append(rim.point(0,u,R-dh*bump/norm,H+dr*bump/norm))
            if i and l:
                b=len(v)-1
                f.append((b-n-1,b-n,b,b-1))
                s.append(1 if l==3 or l==n-1 else 0)
    lap=k.mesh('Baffle lap',v,f,m['keeper'],win,smooth=True)
    lap.data.materials.append(m['black'])
    lap.data.polygons.foreach_set('material_index',s)
    md=lap.modifiers.new('Folded binding','SOLIDIFY')
    md.thickness=.00059
    md.offset=0.
    # Cover the actual fastener base and leave a crisp ring through the felt.
    pc=rim.point(0,.365,30.39,61.7)
    axis=(-rim.out[0]+.27*rim.n).normalized()
    mb=spindle(k,m,'Baffle collar',[(-1.5,4,'hardware'),(1.,4.86,'black'),
       (1.75,4.86,'hardware'),(2.24,4.46,'hardware'),(2.27,3.48,'toe'),
       (2.32,3.16,'toe'),(2.66,2.93,'brushed'),(3.05,2.67,'brushed'),
       (3.22,1.66,'toe'),(3.18,1.12,'black'),(2.43,.85,'black')],18)
    k._obj('Binding eye',mb,pc,axis.to_track_quat('Z','Y'),win)


def spring_ring(k,m,parent,p,d,x):
    '''The inner stop retaining the bar against its thrust collar. The
    gap in the spring and the turned-up ends are visible from the seat.'''
    from region_window_form import turn
    turn(k,m,'Thrust washer',p,d,[(22.06,12.49,'toe'),(22.25,13.51,'shim'),
            (22.46,13.69,'primer'),(23.51,13.68,'primer'),(23.82,13.51,'shim'),
            (23.89,13.08,'shim'),(23.89,11.96,'toe')],parent,48)
    profile=[(11.93,23.81),(13.32,23.81),(13.5,23.88),(13.69,24.09),
             (13.68,25.75),(13.56,25.96),(13.37,26.06),(11.95,26.06)]
    y=d.cross(x)
    v=[];f=[];slots=[]
    path=[0,.004,.011,.017,.022,.029,.036,.042]+[.05+i*.018 for i in range(51)]+[.958,.964,.971,.978,.983,.989,.996,1.]
    for i,t in enumerate(path):
        a=.282+.154+t*(2*pi-.308)
        end=min(t,1.-t)
        rise=exp(-((end-.017)/.017)**2)
        for j,(r,h) in enumerate(profile):
            R=r+(2.145*rise if j not in (0,7) else 0)
            v.append(p+.001*(d*(h+.033*cos(a*2.32))+R*(cos(a)*x+sin(a)*y)))
            if i:
                b=i*8+j
                c=i*8+(j+1)%8
                f.append((b-8,b,c,c-8))
                slots.append(1 if j==4 or (end<.027 and j in (2,3)) else 0)
    f.extend([tuple(range(8)),tuple(reversed(range(len(v)-8,len(v))))])
    slots.extend([1,1])
    o=k.mesh('Split retaining ring',v,f,m['hardware'],parent,smooth=True)
    o.data.materials.append(m['brushed'])
    o.data.polygons.foreach_set('material_index',slots)
    for f in o.data.polygons[-2:]:f.use_smooth=False
