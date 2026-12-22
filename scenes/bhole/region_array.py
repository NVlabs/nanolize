"""TERN • metrology bench, fixed science pair, and separate two-band relay.

The relay corrects its pointing, the standby dish eases to its park stop and
the cable takes up the slack. The collectors remain fixed. In the dish frame Y
is boresight, Z is dorsal. All other geometry is in metres from its station.
No operators, runtime scripting or dependencies on adjoining regions.
"""
import math
from math import sin, cos, pi, tau, radians, sqrt
from random import Random
import bpy
from mathutils import Vector as V, Matrix
import base
import craft

SEED = 92571
BAYS = 86
RAIL_PITCH = .84
MAST_ROLL = -26
LOOSE_LOOPS = (7, 17, 39)
SERVICE_PATCHES = (5, 12, 15, 34)
RAILS = 4
STAYS_PER_BAY = 2
COLD_CHANNELS = 4
JACKET_RAILS = 8
CLAMP_SCARS = ((.67,.211),(4.11,.164))
CLOCK_CENTER = V((-2.024,-.06,0))
TARGETS = 3
TRIPOD = 3
STANDBY_R = 1.40
STANDBY_ARM = (3.49, .225, -7.661)
STANDBY_NECK = .517
PARK_EL, PARK_AZ = 5, 34
RF_PANELS = 12
ELEVATION_KEYS = ((-9,36),(10,35.88),(34,34.44),(98,28.6),(122,27.41),(142,27.5))
TRACK_KEYS = ((-9,-26), (10,-25.8), (34,-23.2), (98,-12.2), (122,-9.54), (142,-10))
AUX_TRIM = ((10,0.),(24,.035),(69,.665),(95,.965),(111,1.))
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
O = V((0,0,0))
M = {}
COL = None

def material(name, col, metal, rough, light=0):
    m = bpy.data.materials.new('ARRAY_'+name)
    m.use_nodes = True
    m.diffuse_color = (*col,1.)
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*col,1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if light:
        p.inputs['Emission Color'].default_value = (*col,1)
        p.inputs['Emission Strength'].default_value = light
        m.cycles.emission_sampling = 'NONE'
    M[name] = m

def finishes():
    material('Invar', (.45,.46,.455), .57,.285)
    material('Ti', (.285,.264,.245), .71,.285)
    material('MLI', (.465,.48,.54), .58,.325)
    material('Kapton', (.67,.36,.085), .63,.27)
    material('Tape', (.68,.296,.063), .29,.415)
    material('Ceramic', (.63,.592,.522), .10,.44)
    material('Bone', (.47,.455,.416), .19,.41)
    material('Carbon', (.063,.068,.074), .29,.32)
    material('Vane', (.015,.018,.024), .18,.45)
    material('Glass', (.017,.051,.061), .43,.095)
    material('Indigo', (.047,.055,.08), .36,.36)
    material('EMIT_range', (.16,.81,.67), .12,.28, 2.)

    material('Quartz_cloth', (.43,.407,.378), .15,.51)
    material('Clock_MLI', (.762,.474,.165), .943,.145)
    material('Clock_fold', (.712,.372,.091), .891,.159)
    material('Clock_return', (.582,.268,.067), .968,.116)
    material('Polyimide', (.341,.202,.089), .562,.325)
    material('Jacket', (.32,.319,.312), .317,.473)
    material('Collar', (.277,.298,.312), .563,.296)
    material('Electropolish', (.56,.55,.5), .67,.129)
    material('Alumina', (.716,.718,.699), .12,.294)
    material('Protected_Ag', (.224,.331,.371), .971,.076)
    # Frosted silver on the hot-side relay. Different firings of the
    # dielectric overcoat at the perimeter and a darker conductive bond.
    material('Silicate', (.381,.421,.477), .573,.236)
    material('Silicate_warm', (.39,.402,.406), .58,.295)
    material('Silicate_cool', (.424,.456,.496), .506,.224)
    material('Silicate_spare', (.326,.358,.397), .59,.324)
    material('Undercoat', (.137,.129,.122), .405,.487)
    material('Bond', (.16,.152,.145), .48,.418)
    material('Foot_flange', (.248,.253,.253), .549,.382)
    material('Nickel_weave', (.296,.312,.347), .691,.306)
    material('Dark_nickel', (.152,.164,.186), .634,.257)
    material('Repair_web', (.505,.265,.079), .328,.388)
    material('Coax', (.418,.239,.092), .534,.31)
    material('Shroud', (.24,.241,.249), .49,.327)
    material('Graphite', (.071,.079,.094), .615,.327)
    material('Laminate', (.043,.055,.073), .59,.225)
    material('Laminate_inner', (.044,.054,.073), .562,.164)
    # Woven conductive cloth on the standby dish catches light towards
    # the lip, especially on the uphill side where it grazes the key.
    for skin in ('Laminate','Laminate_inner'):
        bs=craft.principled(M[skin])
        bs.inputs['Sheen Weight'].default_value=.64 if skin=='Laminate' else .41
        bs.inputs['Sheen Roughness'].default_value=.364
        bs.inputs['Sheen Tint'].default_value=(.315,.336,.385,1.)
    material('Edge', (.255,.24,.213), .23,.37)
    for name,val,freq in (('Bone',.16,2.8), ('Quartz_cloth',.22,2.7), ('Kapton',.32,3.2), ('Clock_MLI',.25,3.3), ('Jacket',.273,3.7), ('MLI',.25,3.9),
                          ('Silicate',.215,1.33), ('Silicate_warm',.213,1.51), ('Silicate_spare',.191,1.57), ('Silicate_cool',.165,1.3),
                          ('Laminate',.245,2.3), ('Laminate_inner',.212,3.4),('Indigo',.14,1.55),('Invar',.17,3.7)):
        craft.vary(M[name],hue=.007,value=val,rough=.14,scale=freq,seed=6.)

def link(name, data, pos, parent=None):
    o = bpy.data.objects.new('ARRAY_'+name,data)
    COL.objects.link(o)
    if parent: o.parent = parent
    o.location = pos
    return o

def axes(w):
    w=V(w).normalized()
    u=(X if abs(w.x)<.8 else Y)
    v=w.cross(u).normalized()
    return v.cross(w), v, w

class Shop:
    """Batch small static parts by assembly. Closed profiles run CCW in (r, axial distance)."""
    def __init__(self):
        self.v=[]; self.f=[]; self.mi=[]; self.sm=[]; self.slots={}
    def face(self, f, mat, smooth=False):
        self.f.append(f)
        self.mi.append(self.slots.setdefault(mat,len(self.slots)))
        self.sm.append(smooth)
    def row(self, verts):
        start=len(self.v)
        self.v.extend(tuple(v) for v in verts)
        return tuple(range(start,len(self.v)))
    def join(self, a, b, mat, smooth=True, close=True):
        for i in range(0 if close else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),mat,smooth)
    def turn(self,c,d,profile,mat,n=32,closed=True,smooth=True):
        u,v,w=axes(d)
        ring=[u*cos(i*tau/n)+v*sin(i*tau/n) for i in range(n)]
        rows=[self.row(V(c)+w*h+p*r for p in ring) for r,h in profile]
        for i in range(0 if closed else 1,len(rows)):
            self.join(rows[i-1],rows[i],mat,smooth)
        if not closed:
            self.face(rows[0][::-1],mat)
            self.face(rows[-1],mat)
    def rod(self,a,b,r,mat,n=10,r2=None):
        a,b=V(a),V(b)
        self.turn(a,b-a,[(r,0),(r if r2 is None else r2,(b-a).length)],mat,n,False,n>=7)
    def band(self,a,b,r,mat,start,end,n=10):
        a,b=V(a),V(b)
        self.rod(a.lerp(b,start),a.lerp(b,end),r,mat,n)
    def box(self,c,s,mat,bev=0,rot=None):
        x,y,z=V(s)*.5
        u,v,w=(X,Y,Z) if rot is None else (rot@X,rot@Y,rot@Z)
        b=min(bev,x*.46,y*.46,z*.46)
        def layer(h,t):
            dx,dy=x-t,y-t
            shape=((-dx,-dy),(dx,-dy),(dx,dy),(-dx,dy)) if not b else (
                (-dx+b,-dy),(dx-b,-dy),(dx,-dy+b),(dx,dy-b),
                (dx-b,dy),(-dx+b,dy),(-dx,dy-b),(-dx,-dy+b))
            return self.row(V(c)+u*i+v*j+w*h for i,j in shape)
        rings=[layer(-z,b),layer(-z+b,0),layer(z-b,0),layer(z,b)] if b else [layer(-z,0),layer(z,0)]
        self.face(rings[0][::-1],mat)
        for a,b in zip(rings,rings[1:]): self.join(a,b,mat,False)
        self.face(rings[-1],mat)
    def cable(self,pts,r,mat,n=7,sub=4):
        # Cardinal spline through support clips, with a transported cross-section
        ctrl=[V(p) for p in pts]
        line=[]
        for i in range(len(ctrl)-1):
            a,b,c,d=ctrl[max(0,i-1)],ctrl[i],ctrl[i+1],ctrl[min(len(ctrl)-1,i+2)]
            for k in range(sub):
                t=k/sub
                line.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a))))
        line.append(ctrl[-1])
        u=axes(line[1]-line[0])[0]
        for i,p in enumerate(line):
            w=(line[min(i+1,len(line)-1)]-line[max(0,i-1)]).normalized()
            v=w.cross(u).normalized(); u=v.cross(w)
            b=self.row(p+r*(u*cos(k*tau/n)+v*sin(k*tau/n)) for k in range(n))
            if i: self.join(prev,b,mat)
            else: self.face(b[::-1],mat)
            prev=b
        self.face(prev,mat)
    def finish(self,name,pos=O,parent=None):
        mesh=bpy.data.meshes.new('ARRAY_'+name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.slots: mesh.materials.append(M[m])
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',self.sm)
        mesh.update()
        return link(name,mesh,pos,parent)

def spoke(t):
    return X*cos(t)+Y*sin(t)

def grip(a,anchor,u,v,length=.68,r=.036):
    """Bowed tubular handgrip, two dark pedestal blocks."""
    p=V(anchor)
    e=.5*length
    for j in (-1,1):
        a.rod(p+j*e*u-v*.057,p+j*e*u+v*.06,r*1.91,'Carbon',10)
    a.cable([p+u*k*e+v*h for k,h in ((-1,.04),(-1,.136),(-.78,.198),
        (.78,.198),(1,.136),(1,.04))],r,'Bone',8,4)

def service_plate(a,c,normal,across,width,height,bright=False):
    # Small etched service plates on the metal surfaces. Paired inspection
    # punches and registration strips are what survives at this distance.
    n,u=normal.normalized(),across.normalized()
    v=n.cross(u)
    rot=Matrix((u,v,n)).transposed()
    a.box(c,(width,height,.042),'Invar' if bright else 'Graphite',.012,rot)
    for x,y in ((-.405,-.337),(.404,.338)):
        p=c+n*.018+u*x*width+v*y*height
        a.rod(p,p+n*.016,.019,'Ti' if bright else 'Invar',6)
    for i,(l,r) in enumerate(((.46,.135),(.305,-.146))):
        p=c+n*.023+u*(l*.5-.29)*width+v*r*height
        a.box(p,(width*l,height*.129,.007),'Carbon' if bright else 'Bone',0,rot)
    a.box(c+u*.303*width+n*.024-v*.033*height,(width*.14,height*.49,.008),
          'Graphite' if bright else 'Repair_web',0,rot)

def canister_jacket(a):
    """Soft thermal wrap, tied into the two spool collars, with local bunching
    around the vertical guide channels. Ripples are in the actual silhouette."""
    rnd=Random(SEED+120)
    n=80
    m=30
    for j in range(m+1):
        t=j/m
        row=[]
        z=1.025+t*2.66
        hem=sin(pi*t)**.42
        for i in range(n):
            phi=tau*i/n
            valley=abs(sin(4*phi+.46))
            fold=(.021*sin(9*phi+t*12)+.016*sin(15*phi-27*t)+
                  .02*sin(5*phi+9*t)+.012*sin(27*phi+5*t))
            # The hard guide channels pinch loose cloth into fans of folds.
            fold+=.032*sin(22*phi-12*t+1.7*sin(6*phi+12*t))*valley
            rad=1.032+hem*(valley**.8*.125+1.32*fold+rnd.uniform(-.026,.026))
            row.append(spoke(phi)*rad+Z*(z+rnd.uniform(-.022,.022)*hem))
        r=a.row(row)
        if j: a.join(prev,r,'Jacket',True)
        prev=r
    for i in range(JACKET_RAILS):
        phi=tau*i/JACKET_RAILS-.115
        v=spoke(phi); u=spoke(phi+pi*.5)
        rot=Matrix.Rotation(phi,3,'Z')
        p=v*1.097
        a.box(p+Z*2.34,(.092,.10,2.615),'Invar' if i%3 else 'Kapton',.018,rot)
        for z in (1.27,3.42):
            a.box(p+Z*z,(.126,.21,.26),'Edge',.02,rot)
            a.rod(p+v*.047+Z*z,p+v*.091+Z*z,.058,'Ceramic',6)
        if i in (2,4,6): grip(a,p+Z*2.417,v= v,u=Z,length=.95,r=.04)
    # Two small service pads on the guide straps. Cable entry below.
    for t,h,w in ((pi/2-.115,2.707,.474),(pi-.115,1.611,.393)):
        u,v=spoke(t),spoke(t+pi/2)
        q=u*1.145+Z*h
        a.box(q,(.132,w+.078,.319),'Ti',.024,Matrix.Rotation(t,3,'Z'))
        service_plate(a,q+u*.079,u,v,w,.23,h<2)
    v=spoke(2.741)
    p=v*1.142+Z*2.831
    a.rod(p-v*.183,p+v*.082,.176,'Carbon',12)
    a.rod(p+v*.079,p+v*.173,.134,'Ti',10)
    a.rod(p+v*.157,p+v*.211,.096,'Invar',7)
    a.cable([p+v*.185,p+v*.368-Z*.136,p+v*.381-Z*.422,
             p+v*.183-Z*.719,p+v*.045-Z*1.03,p+v*.073-Z*1.418,
             p+v*.127-Z*1.713,p+v*.201-Z*1.922,p+v*.342-Z*2.128,
             p+v*.268-Z*2.516],.047,'Dark_nickel',7,4)
    a.rod(v*1.407+Z*.269,v*1.407+Z*.459,.107,'Graphite',10)
    a.rod(v*1.407+Z*.437,v*1.407+Z*.517,.084,'MLI',10)
    a.rod(v*1.038+Z*1.466,v*1.257+Z*1.466,.081,'Invar',8)
    # Narrow maintenance keyway under the hard shoulder
    p=spoke(2.29)*1.105
    rot=Matrix.Rotation(2.29,3,'Z')
    for h in (1.48,3.215):
        a.box(p+h*Z,(.15,.45,.21),'Ti',.032,rot)
        a.box(p*1.061+h*Z,(.036,.34,.134),'Vane',.006,rot)
    a.cable([p*1.044+Z*h+X*k for h,k in ((1.48,0),(1.73,-.099),(2.39,-.016),(2.92,.05),(3.21,0))],.044,'Kapton')

def shoe(a):
    """Station shoe with a separate dark thermal break and 12 triangular feet."""
    a.box((0,0,.078),(2.94,3.41,.156),'Carbon',.032)
    a.box((0,0,.189),(2.9,3.38,.093),'Invar',.02)
    a.rod(Z*.227,Z*.36,1.445,'Ti',32)
    a.rod(Z*.36,Z*.91,1.249,'MLI',32,1.04)
    a.rod(Z*.39,Z*.557,1.292,'Vane',32,1.233)
    for i in range(12):
        phi=(i+.5)*tau/12
        v=spoke(phi); u=spoke(phi+pi/2)
        rot=Matrix.Rotation(phi,3,'Z')
        a.box(v*1.236+Z*.39,(.391,.225,.132),'Ti',.029,rot)
        a.rod(v*1.35+Z*.445,v*1.35+Z*.533,.079,'Bone',6)
        a.rod(v*1.265+Z*.365,v*1.027+Z*.923,.084,'Invar',7,.067)
        a.rod(v*1.187+Z*.669-u*.114,v*1.187+Z*.669+u*.114,.083,'Ti',9)
    for i in (-1,1):
        for j in (-1,1):
            p=V((i*1.229,j*1.456,.249))
            a.box(p,(.37,.344,.114),'Carbon',.026)
            a.rod(p+Z*.045,p+Z*.092,.149,'Ti',12)
            a.rod(p+Z*.09,p+Z*.153,.104,'Invar',6)

def payout_ring(a,h):
    """Top guides sit over the reel. Long standoffs carry the fixed inboard bench."""
    a.rod(Z*3.885,Z*4.14,.91,'Vane',24)
    a.rod(Z*3.994,Z*4.19,.817,'Ti',24)
    for i in range(4):
        p=V((.54*(-1)**i,.54*(-1)**(i//2),0))
        a.rod(Z*4+p,Z*h+p,.084,'Invar')
        a.rod(Z*4+p,Z*(h-1.044)+V((p.x,-p.y,0)),.047,'Bone')
        a.box(p+Z*4.09,(.376,.336,.312),'Bone',.041)
        a.rod(p+Z*4.2,p+Z*4.5,.125,'Indigo',10)
        a.rod(p+Z*4.26,p+Z*4.42,.14,'MLI',10)
        a.rod(p+Z*(h-1.47),p+Z*(h-1.1),.149,'Kapton',10)
        a.box(p+Z*(h-1.12),(.43,.39,.212),'Invar',.033)
    for i in range(12):
        t=(i+.3)*tau/12
        p=spoke(t)*1.057
        rot=Matrix.Rotation(t,3,'Z')
        a.box(p+Z*3.84,(.24,.177,.345),'Invar',.022,rot)
        a.rod(p+Z*3.95,p+Z*4.10,.069,'Ti',7)
    # Copper take-up and the umbilical folding back under the receiver
    for i in range(3):
        x=-.78-i*.087
        a.cable([(x,.244,3.94),(x-.078,.24,4.24),(x-.26,.43,4.53),
            (x-.235,.45,4.981),(x-.15,.38,5.31),(x,.24,5.82)],.042,
            ('Bone','Ti','Kapton')[i],7,6)

def pedestal():
    h=base.HEAD_A[2]-base.ARRAY_FOOT[2]
    a=Shop()
    shoe(a)
    a.rod(Z*.8,Z*3.88,1.022,'Carbon',40)
    for z,thick,mat in ((.771,.133,'Carbon'),(.856,.174,'Bone'),(1.022,.091,'Ti'),
                       (3.557,.146,'MLI'),(3.717,.17,'Carbon'),(3.881,.104,'Bone')):
        a.turn(O,Z,[(1.005,z),(1.135,z),(1.158,z+.022),(1.158,z+thick-.021),
                (1.141,z+thick),(1.004,z+thick)],mat,40)
    # Captive bolts and Belleville washers, on two load flanges.
    for i in range(12):
        v=spoke((i+.497)*tau/12)
        for z in (.94,3.788):
            foot=v*1.142+Z*z
            a.rod(foot-v*.031,foot+v*.042,.076,'Graphite',10)
            a.rod(foot+v*.034,foot+v*.098,.059,'Invar' if i!=4 else 'Ti',6)
    payout_ring(a,h)
    a.finish('Launch_canister',base.ARRAY_FOOT)
    b=Shop()
    canister_jacket(b)
    b.finish('Reel_insulation',base.ARRAY_FOOT)

def latch(a,p,j,i,rng):
    """Stamped sleeves lock the hinge pins; the broad face alternates with the fold."""
    side=spoke((j+.5)*pi/2+pi)
    k=(i+2*j)%7
    dt=rng.uniform(.004,.018)
    # The cold-side housings are uncoated, and the outward fasteners
    # are brighter. Let the two sides of the truss separate in projection.
    finish=(('Ti','Dark_nickel','Nickel_weave','Invar') if j==1 else
            ('Invar','Ceramic','MLI','Alumina') if j==3 else
            ('Invar','Ti','Nickel_weave','MLI'))[(k+j*i)%4]
    a.rod(p-Z*.057,p+Z*.059,.059,finish,8)
    a.rod(p-Z*.059,p-Z*(.083+dt),.052,'Ti',8)
    axis=X if (i+j)%2 else Y
    a.rod(p-axis*.078,p+axis*.078,.037,'Invar',7)
    if k==2 or j==1:
        a.rod(p+Z*.052,p+Z*(.112+dt),.044,'MLI',8)
    if (j==2 and i%3!=1) or (j==3 and i%5==4):
        # The saddle covers interrupt the darker resin chord. Flashed nickel
        # on the rotating jaw is the glint, with no emissive material.
        a.rod(p+side*.048,p+side*.092,.052,'Alumina',8)
        a.rod(p+side*.084,p+side*.111,.037,'Electropolish',8)
        a.rod(p+Z*.112,p+Z*.176,.043,'Alumina' if i%3==2 else 'MLI',7)
    if i%13==4 and j!=0:
        a.box(p+side*.046,(.119,.104,.123),'Bone',.012,Matrix.Rotation(.79,3,'Z'))

def service_loop(a,p,step,i,rng):
    """Single folded flex bus fitted over the aft cold rail. Each loop keeps
    a little of the original storage bend. No gravitational drape."""
    loose=i in LOOSE_LOOPS
    # Retain the set of the flat cable. Three service bends fold out of
    # plane, ordinary spans lie close along the chord between repairs.
    bow=rng.uniform(.441,.582) if loose else rng.uniform(.068,.226)
    skew=rng.uniform(-.42,.385)
    twist=rng.uniform(-.51,.93)
    outside=rng.uniform(-.342,-.251) if loose else rng.uniform(-.119,.099)
    if i==17:
        outside,twist,skew=-.136,-.38,.40
    if i==39:
        bow,twist,skew=.431,.58,-.388
    if i in (3,4,12,13,25,26,27,35,36,37,44):
        outside=.011
        bow*=.56
    facing=('Quartz_cloth' if i in (2,3,9,12,18,19,25,35,37) else
            'MLI' if loose or i in (4,6,14,30,32,40,41,42) else
            'Ti' if i in (8,10,11,20,21,27,28,33,38,43) else 'Nickel_weave')
    points=[]; wire=[]
    n=15 if loose else 11
    for k in range(n+1):
        s=k/n
        t=s+skew*sin(pi*s)/pi
        bend=sin(pi*t)
        x=.068+bow*bend**(1.13 if loose else 1.52)
        y=outside*bend+.039*sin(2*pi*t)
        c=p-X*x+Y*y+Z*(step*s+(.061*sin(tau*s) if i==39 else 0))
        theta=twist*sin(pi*t)+.16*sin(2*pi*t)
        u=Y*cos(theta)-X*sin(theta)
        v=X*cos(theta)+Y*sin(theta)
        points.append((c,u,v))
        wire.append(c+u*.085-v*.018)
    for k,(c,u,v) in enumerate(points):
        w=(points[min(k+1,n)][0]-points[max(k-1,0)][0]).normalized()
        t=u.cross(w).normalized()
        row=a.row(c+u*y+t*x for x,y in ((-.014,-.086),(.014,-.086),(.014,.086),(-.014,.086)))
        if k:
            a.join(prev,row,facing,False)
        else: a.face(row[::-1],'Ti')
        prev=row
    a.face(prev,'Ti')
    a.cable(wire,.016,'MLI' if loose else 'Invar',5,1)
    if loose:
        # The grounding braid is peeled off the flex at both ends and
        # takes a shorter path around the outside of the storage bend.
        a.cable([c-u*.068+X*(.145*sin(pi*k/n))+Y*(.033*sin(pi*k/n))
                 for k,(c,u,v) in enumerate(points)],.019,'Ceramic',6,1)
        for k in (2,n-3):
            c,u,v=points[k]
            d=(points[k+1][0]-points[k-1][0]).normalized()
            a.rod(c-d*.038,c+d*.037,.09,'Graphite',8)
            a.rod(c-d*.022,c+d*.019,.096,'MLI',8)
    a.box(p-X*.051,(.215,.213,.068),'Ti')
    a.rod(p-X*.092-Y*.106,p-X*.092+Y*.12,.046,'Invar',8)
    if i in SERVICE_PATCHES:
        ang=rng.uniform(-.214,.14)
        # A folded clamp shoe bridging the split in the thermal sleeve.
        # Wrap clears the hinge pin. The tab pinches under the buckle.
        c=p-X*.092+Z*.093
        rot=Matrix.Rotation(ang,3,'Y')@Matrix.Rotation(.107,3,'X')
        a.box(c,(.288,.304,.177),'Repair_web',.024,rot)
        a.box(c-X*.133+Y*.039,(.081,.193,.119),'Graphite',.014,rot)
        a.rod(c-X*.187-Y*.086,c-X*.179+Y*.155,.036,
              'MLI' if i!=12 else 'Kapton',8)
        a.cable([points[t][0]+points[t][1]*.079-X*.019
                 for t in range(1,6 if i!=15 else 5)],.037,'Repair_web',7,3)
        a.box(c+Y*.086-X*.191,(.035,.067,.103),'Invar',.009,rot)

def relay_bench(a,corners,h):
    """Guide rails transfer the square section into the detector saddle."""
    for p in corners:
        d=1 if h==0 else -1
        p=p+Z*h
        a.rod(p+d*Z*.989,p+d*Z*1.353,.109,'Ti',12,.075)
        a.rod(p+d*Z*1.207,p+d*Z*1.234,.116,'Kapton',12)
        a.box(p+d*Z*1.121,(.305,.292,.196),'MLI',.029)
        a.rod(p+d*Z*1.36,p+d*Z*1.45,.065,'Bone',8)
        a.rod(p+d*Z*1.119,p+d*Z*1.405,.052,'Invar',8)

def strain_muff(a,p,length,rng):
    # Pinched metalised wrap over the strain bridge, locked to the near
    # longeron. End collars follow the pressed folds of the blanket.
    for k in range(21):
        s=k/20
        d=.062+.038*sin(pi*s)**.48
        row=a.row(p+spoke(tau*j/14)*(d+.014*sin(j*2+11*s)+rng.uniform(-.014,.014))+
                  Z*(s*length+rng.uniform(-.009,.009)) for j in range(14))
        if k: a.join(prev,row,'MLI' if k not in (5,12) else 'Ti',False)
        else: a.face(row[::-1],'Carbon')
        prev=row
    a.face(row,'Dark_nickel')
    for dz in (.015,length-.051):
        a.rod(p+Z*dz,p+Z*(dz+.053),.089,'Graphite',10)

def bridge_loom(a,p,step,height,strand):
    # Two local leads on the same edge as the bus. The bends between
    # anchors come from winding on the storage drum. No free trailing ends.
    side=1 if strand else -1
    rng=Random(SEED+828+strand)
    last=p-X*.122
    for j in range(height):
        base=p+Z*(step*j)
        tip=base+Z*step-X*.122
        flex=rng.uniform(.106,.227)
        bow=Y*side*flex-X*rng.uniform(.01,.089)
        a.cable([last,last.lerp(tip,.33)+bow*.87,last.lerp(tip,.615)+bow,tip],
                .024,'Nickel_weave' if strand else 'Dark_nickel',6,3)
        if j not in (1,4):
            a.rod(base-X*.091,base-X*.18,.073,'Dark_nickel',8)
            a.rod(base-X*.161,base-X*.207,.054,'Invar' if j!=3 else 'Polyimide',8)
        last=tip

def mast():
    a=Shop(); b=Shop(); c=Shop()
    span=base.HEAD_B[2]-base.HEAD_A[2]
    step=span/BAYS
    r=RAIL_PITCH/2
    corners=[V((x*r,y*r,0)) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for p in corners:
        a.rod(p,p+span*Z,.038,'Carbon')
    for h in (0,span):
        relay_bench(a,corners,h)
    strain_muff(c,corners[3]+Z*(18*step+.321),.986,Random(SEED+171))
    bridge_loom(b,corners[0]+Z*(2*step),step,6,0)
    bridge_loom(b,corners[0]+Z*(28*step),step,7,1)
    rnd=Random(SEED)
    ribbon_rng=Random(SEED+76)
    for i in range(BAYS+1):
        z=i*step
        for j,pt in enumerate(corners):
            p=pt+Z*z
            q=corners[j-1]+Z*z
            a.rod(p,q,.021,'Dark_nickel' if i in (15,16) and j==3 else
                  ('Invar','Ti','Nickel_weave','Invar')[j],7)
            latch(c,p,j,i,rnd)
            if (j==2 and i in (4,31)) or (j==3 and i==18):
                # Two probes on the outer corner, the third receiver set
                # against the sleeve on the longeron facing the camera.
                d=1 if i==4 else -1
                offset=-X if i==18 else Y
                rot=Matrix.Rotation(-pi/2 if j==2 else 0,3,'Z')
                local=p+Z*.236*d
                c.rod(local-.135*Z,local+.137*Z,.082,'Ti',10)
                c.rod(local-.012*Z,local+.081*Z,.089,'Nickel_weave',10)
                c.box(local+.075*offset,(.201,.242,.209),'Graphite',.021,rot)
                c.box(local+.171*offset,(.075,.186,.197),'MLI' if i!=31 else 'Invar',.01,rot)
                c.rod(local+.188*offset,local+.246*offset,.068,'Carbon',10)
                c.rod(local+.231*offset,local+.263*offset,.046,'Invar',8)
                c.rod(local+.148*offset+Z*d*.063,local+.148*offset+Z*d*.137,.046,'Ti',8)
                c.cable([local+.121*offset-.089*X,local+.145*offset-Z*.122*d-.144*X,
                         p+.085*offset-.051*X,p+Y*.014],.022,'Kapton' if i==4 else 'Invar',6,3)
                if i!=18:
                    tip=local+Y*(.293 if i==4 else .231)+Z*d*(.781 if i==4 else .581)
                    q0=local+.148*Y+Z*d*.116
                    c.rod(q0,tip,.022,'MLI',7,.016)
                    c.band(q0,tip,.045,'Invar',0,.19,8)
                    c.band(q0,tip,.033,'Alumina',.90,1.04,8)
            if i<BAYS and (j+i)%(RAILS//STAYS_PER_BAY)==0:
                # Two titanium stays on opposing faces, switching faces on
                # successive bays, with the tension adjuster staggered.
                tip=q+Z*step
                a.rod(p,tip,.014,('Ceramic','Invar','Bone','Alumina')[j],6)
                u=.15 if (i//2+j//2)%2==0 else .735
                a.band(p,tip,.025,'Invar',u,u+.104,7)
                a.band(p,tip,.032,'Ti',u-.027,u,6)
        if i!=BAYS:
            service_loop(b,corners[0]+Z*z,step,i,ribbon_rng)
    for name,s in [('Carbon_lattice',a),('Folded_bus',b),('Invar_latches',c)]:
        ob=s.finish(name,base.HEAD_A)
        ob.rotation_euler.z=radians(MAST_ROLL)

def collector(a):
    """Broadband collector. Recessed off the filter rim, the primary mirror
    should catch a mobile sliver of the source as S2 tracks forward."""
    # The primary vertex is at y=.824. Recess the two hidden end walls,
    # retaining the original outside shoulder around the mirror cell.
    a.box((0,-.118,0),(2.312,1.854,2.264),'Ti',.119)
    a.turn(O,Y,[(1.095,-1.33),(1.095,.91),(.728,.91),(.728,.818)],
           'Indigo',32,closed=False,smooth=False)
    for x in (-1,1):
        for z in (-1,1):
            a.box((x*1.038,-.078,z*1.033),(.339,1.858,.315),'MLI',.057)
            a.rod(V((x*1.017,.754,z*1.018)),V((x*1.025,.99,z*1.025)),.123,'Invar',8)
    a.rod(-Y*1.378,-Y*1.142,.922,'MLI',20)
    # Slip rings and barrel ribs outside the matte-black suppression vanes
    a.turn(O,Y,[(1.082,.738),(1.221,.738),(1.462,1.824),
                (1.512,2.117),(1.437,2.122),(1.355,1.822)],'Carbon',64)
    a.turn(O,Y,[(1.12,.654),(1.277,.707),(1.34,.856),(1.34,.948),(1.09,.94)],'MLI',48)
    for i in range(10):
        t=2*pi*(i+.34)/10
        u=ray(t)
        a.rod(u*1.252+Y*.9,u*1.516+Y*2.092,.049,'Ti',8)
        a.rod(u*1.44+Y*1.878,u*1.50+Y*2.043,.073,'Invar',10)
        p=u*1.485+Y*2.126
        a.rod(p-Y*.133,p+Y*.034,.061,'Invar',8)
        a.rod(p+Y*.029,p+Y*.053,.039,'Ti',6)
    for r,h in [(1.31,1.19),(1.383,1.5),(1.45,1.807)]:
        a.turn(O,Y,[(r-.169,h),(r+.027,h),(r+.04,h+.036),(r-.179,h+.062)],'Vane',56)
    a.turn(O,Y,[(1.423,2.025),(1.527,2.012),(1.55,2.068),(1.55,2.124),
                (1.529,2.157),(1.436,2.157),(1.419,2.141)],'Collar',72)
    # Partial clamping lands and discontinuous edge highlights on the
    # retaining ring. Leave the baffle and the silver mirror in deep shade.
    arc(a,1.537,2.141,0,tau,.019,'Invar',80)
    for i in (1,3,4,7,9):
        t=(i+.34)*tau/10
        v=ray(t)
        arc(a,1.485,2.147,t-.115,t+.102,.048,'MLI' if i!=7 else 'Ti',7)
        a.rod(v*1.486+Y*2.163,v*1.486+Y*2.22,.067,'Carbon',10)
        a.rod(v*1.486+Y*2.214,v*1.486+Y*2.245,.043,'Invar',6)
    for t in (2.66,3.67):
        v=ray(t)
        q=v*1.412+Y*1.461
        a.box(q,(.195,.321,.215),'Ti',.027,Matrix.Rotation(-t,3,'Y'))
        a.rod(q+v*.06,q+v*.195,.077,'MLI',10)
        a.cable([q+.152*v,q+v*.266-Y*.095,q+v*.244-Y*.306,
                 q+v*.137-Y*.633,q-v*.147-Y*.797],.031,'Nickel_weave',6,3)
    a.turn(O,Y,[(1.367,1.973),(1.507,1.965),(1.507,2.003),(1.36,2.004)],'Polyimide',72)
    a.rod(.697*Y,.773*Y,1.177,'Vane',56)
    # Concave surface, all reflections from the scene world
    row=None
    for i in range(16):
        r=1.158-i*.064
        r0=a.row(q*r+Y*(.824+.216*r*r) for q in (ray(tau*k/64) for k in range(64)))
        if row: a.join(r0,row,'Protected_Ag')
        row=r0
    a.rod(.732*Y,.986*Y,.225,'Carbon',28)
    a.rod(.964*Y,.996*Y,.149,'Glass',28)
    a.rod(Y*1.882,Y*2.046,.246,'Carbon',20,.301)
    a.rod(Y*2.03,Y*2.079,.315,'Ti',24)
    a.rod(Y*2.065,Y*2.102,.269,'Vane',24)
    a.rod(Y*2.099,Y*2.123,.137,'Indigo',16)
    a.rod(Y*2.118,Y*2.141,.101,'Graphite',14)
    a.rod(Y*2.136,Y*2.177,.049,'Nickel_weave',8)
    for i in range(3):
        u=ray(i*tau/3+.25)
        a.rod(Y*2.073+u*.23,Y*2.138+u*.23,.039,'Invar',6)
        q=u*1.441+Y*2.04
        a.rod(q-u*.18,q+u*.071,.073,'Dark_nickel',8)
    for i in range(3):
        t=i*tau/3+.25
        a.rod(.222*ray(t)+Y*1.972,1.489*ray(t)+Y*2.044,.027,'Ti',8)

def coldplate(a):
    c=CLOCK_CENTER
    for z in (-.736,.724):
        a.box(c+V((.78,.01,z)),(.368,1.51,.21),'Invar',.04)
        a.box(c+V((-.78,.01,z)),(.376,1.4,.23),'Ti',.036)
    a.box(c-X*.986,(.143,1.902,2.153),'Invar',.033)
    a.box(c-X*1.065,(.038,1.816,2.032),'Carbon',.008)
    for j in range(COLD_CHANNELS):
        # Long heat pipes are brazed to the panel. A little band of manifold
        # at the top is visible over the outboard edge of the clock.
        q=c+V((-1.107,-.673+.445*j,0))
        a.box(q,(.056,.409,1.818),('Jacket','Quartz_cloth','Nickel_weave','Jacket')[j],.013)
        a.rod(q-X*.027-Z*.914,q-X*.027+Z*.902,.032,'Ti',7)
        for k in (-1,1):
            a.rod(q+Z*.769*k,q+Z*.944*k,.061,'Invar',8)
            a.rod(q+Z*.879*k,q+Z*.972*k,.067,'Kapton',8)
    for y,z,light in ((.559,.503,False),(-.519,-.685,True)):
        q=c+V((-1.18,y,z))
        a.box(q,(.11,.533,.24),'Carbon',.024)
        service_plate(a,q-X*.061,-X,-Y,.481,.193,light)
    p=c+V((-1.061,-.80,.961))
    a.rod(p,p+Y*1.597,.061,'MLI',8)
    a.cable([p+Y*1.58,p+Y*1.753+X*.067,p+Y*1.783+X*.27,
             p+Y*1.671+X*.38,p+Y*1.28+X*.39],.044,'Ti')
    for y in (-.882,.875):
        for z in (-.784,.107,.768):
            q=c+V((-1.086,y,z))
            a.box(q,(.167,.072,.119),'MLI',.012)
            a.rod(q-X*.083,q-X*.107,.041,'Ti',6)
    # Protected clock harness out of the radiator's top face
    for j in (0,1):
        y=.32+j*.189
        a.cable([(-2.92,y,.67),(-2.8,y,1.086+j*.068),(-2.58,y,1.195+j*.068),
            (-2.183,y-.057,1.081+j*.069),(-1.563,y-.054,1.25),
            (-1.253,y-.07,1.304),(-.942,y-.103,1.005)],.052,'Carbon' if j else 'Bone',7,5)

def blanket_tab(a,c):
    # Doubled flap pinched under a catch; worn foil back shows at the curl.
    for i,(x,y,z,s) in enumerate(((-.53,.808,.29,.115),(-.504,.941,.49,.159),
        (-.556,1.065,.778,.206),(-.446,1.175,.87,.18),(-.25,1.257,.673,.133))):
        p=c+V((x,y,z))
        top=(p-X*s-Y*.021,p-Y*.076+Z*.035,p+X*s+Z*.019)
        row=a.row((*top,*(v-Y*.012-Z*.01 for v in top[::-1])))
        if i: a.join(prev,row,'Kapton' if i<4 else 'MLI',False)
        else: a.face(row[::-1],'Kapton')
        prev=row
    a.face(row,'Clock_fold')
    a.cable([c+V(t) for t in ((-.645,.804,.29),(-.663,.922,.485),
            (-.762,1.044,.773),(-.626,1.144,.879),(-.383,1.232,.67))],
            .02,'Clock_return',6,3)
    a.rod(c+V((-.541,.82,.44)),c+V((-.541,.971,.44)),.069,'Ti',7)

def clock_cover(index,anchor):
    """Two thermometer jackets pulled onto identical boxes. The tension field
    runs from the metal buckles to the hem and falls away under the tapes."""
    a=Shop()
    c=CLOCK_CENTER
    rng=Random(SEED+index*39)
    a.box(c,(1.349,1.49,1.76),'Ti',.156)
    n,m=92,43
    def profile(i):
        k=i/(n//4)
        t=math.atan(2*(k-int(k))-1)+int(k)*pi/2
        v=V((.794*cos(t),.891*sin(t),0))/(cos(t)**10+sin(t)**10)**.1
        low=-.537+.123*cos(t+1.71*index)+.063*sin(3*t)
        high=.375+.097*sin(t-.76*index)-.047*sin(4*t+.53)
        return t,v,low,high
    def valley(x,w): return math.exp(-(x/w)**2)
    def skin(i,z):
        t,v,lo,hi=profile(i)
        # One fan of creases at each buckle. The fold running diagonally
        # across the broad face turns up under the narrow seam strip.
        u=v.x*(1-2*index)
        phi=math.atan2(z-lo,u-.29)
        beta=math.atan2(z-hi,u+.18)
        creases=.056*valley(z-lo,.7)*sin(11*phi+.62*sin(7*u))
        creases+=.054*valley(z-hi,.63)*sin(9*beta-2.4*z)
        creases+=.048*valley(z+.08-.417*u,.053)-.037*valley(z+.146-.417*u,.071)
        creases+=.023*sin(11*t+15*z+index)+.024*sin(13*t-8*z+index)
        creases+=rng.uniform(-.017,.017)
        draw=valley(z-lo,.083)+valley(z-hi,.086)
        ends=valley(1-abs(z),.108)
        height=1.055+1.018*creases+.032*sin(8*t+z)
        puff=(1-draw)*height+draw*.886
        rad=max(.867,(1-ends)*puff+ends*.904)
        return c+v*rad+Z*(z+rng.uniform(-.013,.013))
    for j in range(m+1):
        z=2*j/m-1
        ring=a.row(skin(i,z) for i in range(n))
        if j:
            for i in range(n):
                mat='Clock_MLI'
                # Keep the seam reinforcements pulled into the folds.
                if 38<=i<=46 and 14<=j<=28:
                    f=j+.61*(i-38)
                    if f<21: mat='Clock_fold'
                    elif f<23: mat='Clock_return'
                if i in (27,49,88): mat='Clock_return'
                if i==28: mat='MLI'
                if (32<=i<=35 and 24<=j<=26) or (42<=i<=46 and 5<=j<=7):
                    mat='Polyimide'
                if 46<=i<=49 and 32<=j<=36: mat='Nickel_weave'
                if j in (1,m): mat='Ti'
                # Triangles break the facets at the direction of the fold.
                v0,v1,v2,v3=last[i-1],last[i],ring[i],ring[i-1]
                if rng.random()<.5: v0,v1,v2,v3=v1,v2,v3,v0
                a.face((v0,v1,v2),mat)
                a.face((v0,v2,v3),mat)
        else: a.face(ring[::-1],'MLI')
        last=ring
    a.face(last,'Kapton')
    for lane in range(2):
        # Folded-edge tape and a nickel hook on the visible face.
        for ofs,rad in ((-.061,.958),(-.052,.989),(.05,.988),(.061,.959)):
            coords=[]
            for i in range(n):
                t,v,lo,hi=profile(i)
                z=(lo,hi)[lane]+ofs
                coords.append(c+v*(rad+.012*sin(5*t+lane))+Z*z)
            ring=a.row(coords)
            if ofs>-.06: a.join(last,ring,'MLI' if not lane else 'Bone',True)
            last=ring
        x=(.324,-.146)[lane]*(1-2*index)
        i=min(range(n//4,n//2),key=lambda i: abs(profile(i)[1].x-x))
        q=c+V((x,.886,profile(i)[2+lane]))
        a.box(q,(.243,.09,.188),'Ti',.025,Matrix.Rotation(-.09+.21*lane,3,'Y'))
        a.box(q+.055*Y,(.156,.032,.073),'Invar',.011)
        a.rod(q+Y*.074-X*.082,q+Y*.074+X*.082,.023,'Carbon',8)
    if not index: blanket_tab(a,c)
    a.finish('Clock_boot_'+'AB'[index],anchor)

def science():
    a=Shop()
    collector(a)
    coldplate(a)
    s=a.finish('Science_A',base.HEAD_A)
    link('Science_B',s.data,base.HEAD_B)
    for i,anchor in enumerate((base.HEAD_A,base.HEAD_B)): clock_cover(i,anchor)

def metrology():
    """Clear line at x=1.45, y=-.17 off the rail pack, above the cold-side fork."""
    for end,anchor in enumerate((base.HEAD_A,base.HEAD_B)):
        a=Shop(); w=Z*(1-2*end)
        p=V((1.45,-.17,0))+w*1.067
        a.box(p,(1.09,1.08,.265),'Bone',.049)
        a.box(p-w*.13,(.89,.937,.145),'Ti',.038)
        for y in (-.416,.416):
            a.rod(p+X*.423+Y*y,p-X*.41+Y*y-w*.801,.076,'MLI')
        a.rod(p+w*.119,p+w*.205,.32,'Ti',18)
        a.rod(p+w*.202,p+w*.507,.264,'Carbon',20)
        a.rod(p+w*.266,p+w*.332,.287,'Kapton',20)
        a.turn(p,w,[(.219,.445),(.281,.446),(.281,.541),(.227,.544)],'Invar',20)
        a.rod(p+w*.494,p+w*.519,.216,'Glass' if not end else 'Ti',20)
        if end:
            # Three mutually perpendicular mirrors meeting in the vertex.
            u,v,d=axes(w)
            tri=[p+w*.721+.191*(u*cos(tau*k/3)+v*sin(tau*k/3)) for k in range(3)]
            vertex=p+w*(.721-.191/sqrt(2))
            a.rod(p+w*.442,vertex,.079,'Carbon')
            for k in range(3):
                a.face(a.row((vertex,tri[k-1],tri[k])),'Protected_Ag')
                a.rod(tri[k-1],tri[k],.016,'Invar',6)
            for k in range(TARGETS):
                q=p+.404*spoke(tau*k/TARGETS+.33)
                a.rod(q+w*.1,q+w*.274,.111,'Ti',12)
                a.rod(q+w*.27,q+w*.305,.071,'EMIT_range',12)
        a.finish('Range_return' if end else 'Range_tracker',anchor)

def adjustable(a,p,q,r,col,anchor=True):
    """Drawn structural tube with swaged ferrules."""
    a.rod(p,q,r,col,12)
    d=(q-p).normalized()
    for pt,w in ((p,d),(q,-d)):
        a.rod(pt+w*.038,pt+w*(r*2.25),r*1.24,'Ti',12)
        a.rod(pt+w*(r*2.20),pt+w*(r*3.36),r*1.244,'Invar',12,r*1.081)
        a.rod(pt+w*(r*3.28),pt+w*(r*3.62),r*1.135,'Carbon',12)
        if anchor:
            a.rod(pt+w*.12,pt+w*(r*1.66),r*1.41,'MLI',12)
    if (q-p).length>3.2:
        a.band(p,q,r*1.07,'Ti',.448,.465,12)

def cinch(a,start,end,r,seed):
    # Oversized aluminised insulation over the two strut junctions.
    # Pulling the straps in on the diagonal leaves short fans of creases.
    rng=Random(SEED+seed)
    u,v,w=axes(end-start)
    length=(end-start).length
    count=19
    for j in range(29):
        t=j/28
        pts=[]
        for i in range(count):
            phi=tau*i/count
            s=sin(pi*t)**.46
            y=length*t+.035*s*cos(phi+.13*j)
            crease=(.019*sin(phi*3-9*t)+.011*sin(phi*5+17*t)+.008*sin(11*phi-16*t))
            draw=math.exp(-((t-.347)/.053)**2)+math.exp(-((t-.826)/.051)**2)
            h=r+.019+(.068+crease+rng.uniform(-.017,.016))*s*(1-.91*draw)
            pts.append(start+w*y+(u*cos(phi)+v*sin(phi))*h)
        row=a.row(pts)
        if j:
            for i in range(count):
                face=(prev[i-1],prev[i],row[i],row[i-1])
                mat='Nickel_weave' if i==7 else 'MLI'
                a.face(face[:3],mat)
                a.face((face[0],face[2],face[3]),mat)
        else: a.face(row[::-1],'Ti')
        prev=row
    a.face(row,'Ti')
    for j,(t,m) in enumerate(((.02,'Graphite'),(.347,'Dark_nickel'),(.826,'Invar'),(.98,'Ti'))):
        p=start.lerp(end,t)
        v0=(w+u*(.065-.052*j)).normalized()
        a.rod(p-v0*.037,p+v0*.037,r+.044,m,14)
        q=p+Y*(r+.02)
        a.rod(q-.045*Y,q+.071*Y,.052,'Ti' if j!=1 else 'Repair_web',7)

def elbow(a,p):
    # Folding hinge pin is locked in a splined socket, with side plugs
    for side in (-1,1):
        w=side*Y
        a.rod(p,p+w*.667,.438,'Carbon',16)
        a.rod(p+w*.318,p+w*.575,.528,'MLI',16)
        a.rod(p+w*.528,p+w*.680,.494,'Bone',24,.431)
        a.rod(p+w*.660,p+w*.744,.327,'Ti',24)
        a.rod(p+w*.733,p+w*.78,.281,'Graphite',18)
        a.rod(p+w*.771,p+w*.804,.229,'Nickel_weave',16)
        a.rod(p+w*.801,p+w*.827,.171,'Ti',12)
        a.rod(p+w*.812,p+w*.855,.114,'Kapton',8)
        a.rod(p+w*.851,p+w*.886,.074,'Graphite',6)
        for k in range(7):
            u=ray(tau*(k+.11)/7)
            a.rod(p+w*.66+u*.386,p+w*.726+u*.386,.043,'Carbon',6)
    for phi in (.47, 2.118, 4.509):
        v=ray(phi)
        a.rod(p+v*.45-Y*.545,p+v*.45+Y*.553,.079,'Invar',10)

def motor(a,center,small):
    """Two independent azimuth drives; the standby got a new unpainted
    shroud. The upper shell rotates just clear of the fixed casing."""
    w=.62 if small else 1.
    def p(z): return center+Z*w*z
    def drum(lo,hi,r,col,end=None):
        a.rod(p(lo),p(hi),w*r,col,32,w*end if end else None)
    drum(-1.417,-1.099,.337,'Ti',.526)
    drum(-1.176,-.983,.553,'Invar')
    drum(-1.091,-.431,.519,'Carbon')
    drum(-1.041,-.579,.574,'MLI' if small else 'Quartz_cloth')
    drum(-.578,-.465,.571,'Ti')
    # A two millimetre annular clearance around the rotating shoulder.
    # The captive spindle fits underneath, inside a graphite gland.
    a.turn(center,Z,[(w*r,w*z) for r,z in ((.173,-.458),(.47,-.458),
           (.47,-.329),(.173,-.329))],'Vane',32)

    a.turn(center,Z,[(r*w,z*w) for r,z in ((.457,-.371),(.479,-.371),(.479,-.344),(.457,-.344))],'Kapton',32)
    for k in range(12):
        u=spoke(tau*(k+.396)/12)
        b=p(-.853)+u*(.565*w)
        a.box(b,(.073*w,.088*w,.432*w),'Invar' if k%3 else 'Ti',.013,
                Matrix.Rotation(tau*(k+.396)/12,3,'Z'))
        a.rod(b+Z*(.239*w),b+Z*(.331*w),.054*w,'Ti',7)
    m=p(-.83)-X*.558*w
    a.box(m,(.416*w,.505*w,.667*w),'Ti',.048)
    m+=Y*.047*w-X*.130*w
    a.box(m,(.227*w,.516*w,.61*w),'Kapton' if small else 'MLI',.043)
    for j in (-1,1):
        a.rod(m+Z*.156*w*j-X*.092*w,m+Z*.156*w*j-X*.153*w,.068*w,'Vane',8)
    a.cable([p(-1.05)+Y*w*.412,p(-1.067)+(Y*.63-X*.21)*w,m+w*(Y*.522-Z*.12),m+Y*.244*w],.061*w,'Carbon')

def yoke(parent,small):
    """Rotation bearing output. Cross shaft goes through the centre of the horn axis."""
    a=Shop()
    w=.62 if small else 1.
    a.rod(-Z*.418*w,-Z*.251*w,.171*w,'Carbon',28)
    a.rod(-Z*.327*w,-Z*.145*w,.424*w,'Invar',28)
    a.rod(-Z*.268*w,-Z*.189*w,.457*w,'Ti',28)
    a.rod(-X*.78*w,X*.78*w,.235*w,'Invar',18)
    for j in (-1,1):
        u=X*j*w
        a.rod(u*.305-Z*.174*w,u*.629,.135*w,'Bone',10)
        a.rod(u*.542,u*.724,.324*w,'MLI',24)
        a.rod(u*.695,u*.774,.285*w,'Indigo',24)
        a.rod(u*.744,u*.809,.200*w,'Invar',16)
        a.rod(u*.803,u*.834,.112*w,'Ti',8)
        for k in range(5):
            v=w*(Y*cos(tau*k/5)+Z*sin(tau*k/5))*.244
            a.rod(u*.742+v,u*.788+v,.027*w,'Bone',7)
    a.finish('Aux_trunnion' if small else 'Moving_trunnion',O,parent)

def standby_drive(a,p,e):
    # Remote motor controller on the short arm, visible beyond the dish.
    # A brushed alloy exchange cover with a proud dark edge, plus a row
    # of connector boots facing the cable bends at the back.
    u=p+V((.148,.311,-.096))
    v=e+V((-.029,.135,-.598))
    c=u.lerp(v,.508)
    a.box(c-Y*.197,(.632,.621,.545),'Ti',.055)
    a.box(c+Y*.089,(.647,.143,.514),'Graphite',.031)
    a.box(c+Y*.187,(.588,.159,.466),'MLI',.039)
    a.rod(c+Y*.252,c+Y*.311,.202,'Dark_nickel',16)
    a.rod(c+Y*.303,c+Y*.349,.169,'Invar',16)
    a.rod(c+Y*.345,c+Y*.387,.086,'Ti',8)
    for i in (-1,1):
        for j in (-1,1):
            q=c+X*i*.225+Z*j*.158
            a.rod(q+Y*.232,q+Y*.29,.036,'Graphite',7)
        q=c-X*.224+Y*.001+Z*i*.154
        a.rod(q,q-X*.173,.093,'Graphite',10)
        a.rod(q-X*.152,q-X*.212,.087,'Kapton' if i==1 else 'Invar',9)
        a.rod(q-X*.201,q-X*.253,.063,'Ti',9)
        q=c+X*.236+Z*i*.147
        a.rod(q,q+X*.198,.092,'Ti',9)
        a.rod(q+X*.185,q+X*.254,.078,'Nickel_weave',9)
    service_plate(a,c-X*.317-Y*.107,-X,-Y,.336,.212,True)
    # Two returns through the arm cut-out into the stationary drive.
    for side in (-1,1):
        a.cable([c+X*.46+Z*.146*side,c+X*.671+Z*.184*side+Y*.125,
                 e+V((-.785,.216,-.198+.165*side)),
                 e+V((-.471,.202,-.391+.12*side)),e+V((-.224,.128,-.524+.101*side))],
                 .041,'Nickel_weave' if side>0 else 'MLI',7,4)
    return c

def takeup_loop(p,q):
    # Free return behind the take-up guide. Its two terminations are
    # crimped. Store a short elastic recovery after the parked drive stops.
    a=Shop()
    a.cable([q+Y*.239,p+V((-.53,.882,-.297)),p+V((-.491,.899,-.612)),
             p+V((-.082,.828,-.763)),p+V((.414,.746,-.556)),p+V((.601,.411,-.18))],
             .043,'Nickel_weave',8,6)
    obj=a.finish('Slack_return',base.ARRAY_FOOT)
    obj.shape_key_add(name='ARRAY_At_rest')
    bend=obj.shape_key_add(name='ARRAY_Take_up')
    obj.data.shape_keys.name='ARRAY_Service_bend'
    for i,pt in enumerate(bend.data):
        f=(i//8)/30
        pt.co+=sin(pi*f)**2*(.103*X+.082*Y+.066*Z)
    bend.slider_min=-.5
    for frame,value in ((13,0),(34,.18),(72,.96),(97,.54),(113,-.25),(128,.13),(148,.033)):
        bend.value=value
        bend.keyframe_insert('value',frame=frame)
    keys=obj.data.shape_keys
    keys.animation_data.action.name='ARRAY_Lead_recovery'
    for k in keys.animation_data.action.fcurves[0].keyframe_points:
        k.interpolation='BEZIER'
        k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
    base.sync(keys,'S2')

def feed_runs(a,p,d,e):
    """Fibre and power lines clipped at the ends and at the hinge.
    The later, brighter RF coax passes over the lateral spreader."""
    ctr=V((.574,.883,2.864))
    a.rod(ctr,ctr+Y*.213,.159,'Ti',10)
    primary=[ctr+Y*.187,(.839,1.247,2.863),(1.5,1.225,3.217),
             (2.09,1.066,3.34),(3.216,.901,3.847),(4.012,.869,4.231),
             p+V((-.389,.621,.156))]
    for bias,rad,m in ((0,.073,'Indigo'),(.109,.054,'MLI'),(-.119,.052,'Bone')):
        a.cable([V(c)+Z*bias+Y*bias*.345 for c in primary],rad,m,8,6)
    # Upper gimbal cable ducks under a retaining hook, kept on the cold side
    cable=[p+V((.251,.517,.153)),p+V((.579,.615,.618)),
        p+V((.739,.506,1.459)),p+V((.975,.637,2.451)),
        d+V((.081,.331,-3.212)),d+V((.418,.345,-1.596)),
        d+V((.573,.28,-1.205)),d+V((.402,.132,-.805))]
    for j in (-1,1):
        a.cable([pt+X*j*.048 for pt in cable],.051,'Carbon' if j<0 else 'MLI',7,6)
    # The parked receiver's power branch plugs into the motor controller.
    c=standby_drive(a,p,e)
    aux=[p+V((.17,.355,-.272)),p+V((.6,.556,-.468)),
         p+V((1.53,.747,-.556)),c+V((-.87,.28,.272)),
         c+V((-.654,.059,.166)),c+V((-.452,0,.154))]
    a.cable(aux,.054,'Bone',8,6)
    a.cable([p+V((.214,.323,-.206)),p+V((.589,.396,-.352)),
             p+V((1.29,.553,-.543)),c+V((-1.29,.25,-.032)),
             c+V((-.855,.202,-.161)),c+V((-.448,.0,-.154))],.039,'Dark_nickel',8,5)
    # A soft loop around the locked folding joint, with both boots
    # against the existing bearing block.
    q=p+V((-.263,.541,-.199))
    a.rod(q-Y*.092,q+Y*.206,.097,'Ti',9)
    a.rod(q+Y*.176,q+Y*.257,.083,'Carbon',9)
    takeup_loop(p,q)
    # Upper pair dive behind the spreader clips.
    for t in (2,4):
        anchor=cable[t]
        bar=(p+V((.155,.299,.096))).lerp(d+V((.25,.221,-1.155)),(.25 if t==2 else .642))
        a.rod(bar,anchor,.046,'Ti',7)
        a.box(anchor,(.242,.15,.102),'Graphite',.014)
        a.box(anchor+Y*.077,(.177,.055,.093),'Invar',.01)
    # Small pressure-equalising loop on the warm side of the bracket.
    a.cable([d+V((-.311,.14,-.987)),d+V((-.451,.337,-1.27)),
             d+V((-.482,.41,-1.704)),d+V((-.18,.471,-1.939)),
             d+V((.108,.298,-1.828)),d+V((.214,.244,-1.579))],.041,'MLI',7,4)
    # Tied retrofit. Three distinctly different eyelets on the front chord.
    start=p+V((-.215,.076,.246))
    stop=d+V((-.689,.17,-.904))
    r0=p+V((-.155,-.299,.096))
    r1=d+V((-.25,-.221,-1.155))
    axis=(r1-r0).normalized()
    stations=[]
    for t,m,lug in ((.184,'Ti',.147),(.55,'Ceramic',.144),(.847,'Tape',.179)):
        b=r0.lerp(r1,t)
        u=V((-.972,.202,.127)).normalized()
        seat=b+u*.278
        stations.append(seat)
        a.rod(b,b+u*.188,.102,'Invar',7)
        dep=.091 if m=='Tape' else .054
        a.turn(seat,axis,[(.087,-dep),(lug,-dep),(lug,dep),(.087,dep)],m,10)
        for j in (-1,1):
            a.rod(seat+axis*j*dep,seat+axis*j*(dep+.041),.101,'Graphite',9)
        q=seat+u*(lug-.048)
        a.rod(q,q+u*.095,.051,'MLI' if m!='Ceramic' else 'Carbon',7)
        a.rod(b-axis*.056,b+axis*.056,.196,'Carbon',10)
    l,m,n=stations
    a.cable([start,p+V((-.491,-.04,.645)),l,l.lerp(m,.3)+Y*.123-X*.044,
             l.lerp(m,.71)+Y*.292-X*.202,m,m.lerp(n,.61)-X*.192+Y*.106,
             n,d+V((-.723,.031,-1.514)),stop],.068,'Coax',9,8)
    for pt,v0 in ((start,p+V((-.491,-.04,.645))), (stop,d+V((-.723,.031,-1.514)))):
        a.band(pt,v0,.112,'Dark_nickel',-.052,.332,9)
        a.band(pt,v0,.096,'Invar',.326,.49,10)

def trunnions():
    d=V(base.DISH)-V(base.ARRAY_FOOT)
    e=d+V(STANDBY_ARM)
    p=V((4.719,.54,4.756))
    a=Shop()
    elbow(a,p)
    for j in (-1,1):
        # A-frame rooted above and below the launch sleeve
        b=V((.789,j*.669,.673))
        t=V((.699,j*.791,3.511))
        joint=p+Y*j*.379
        a.box(b,(.557,.357,.479),'Ti',.055)
        a.box(t,(.43,.426,.479),'Bone',.043)
        adjustable(a,b,joint,.169,'Jacket' if j>0 else 'Shroud')
        if j==1:
            # Field-spliced saddle on the main brace and a witness band.
            a.band(b,joint,.186,'Graphite',.263,.331,12)
            a.band(b,joint,.194,'MLI',.268,.32,12)
            a.band(b,joint,.196,'Nickel_weave',.277,.286,12)
            q=b.lerp(joint,.297)+Y*.164
            a.box(q,(.193,.151,.166),'Ti',.021)
            a.rod(q+.051*Y,q+.113*Y,.065,'Carbon',8)
            a.rod(q+.11*Y,q+.168*Y,.046,'Invar',6)
        adjustable(a,t,joint,.115,'Invar')
        a.rod(b.lerp(joint,.47),t.lerp(joint,.317),.079,'Carbon',8)
        a.rod(t.lerp(joint,.317),b.lerp(joint,.727),.047,'MLI',8)
        # Open, stayed upper fork
        v=p+V((j*.155,j*.299,.096))
        w=d+V((j*.25,j*.221,-1.155))
        adjustable(a,v,w,.152 if j<0 else .173,'Shroud' if j<0 else 'Invar')
        if j<0:
            a.band(v,w,.164,'Nickel_weave',.292,.386,12)
            a.band(v,w,.178,'Graphite',.327,.347,12)
        else:
            a.band(v,w,.193,'Ti',.682,.753,12)
            a.band(v,w,.204,'Graphite',.709,.744,12)
            a.band(v,w,.209,'MLI',.716,.735,12)
        if j==1: cinch(a,v.lerp(w,.172),v.lerp(w,.429),.173,12)
        opposite=d+V((-j*.25,-j*.221,-1.155))
        far=p+V((-j*.155,-j*.299,.096))
        a.rod(v.lerp(w,.455),opposite,.043,'Ti',8)
        a.rod(v.lerp(w,.455),far,.043,'Invar',8)
        # Lighter arm for the parked dish
        u=p+V((.148,j*.311,-.096))
        q=e+V((-.029,j*.135,-.598))
        adjustable(a,u,q,.091 if j<0 else .117,'Nickel_weave' if j<0 else 'MLI',False)
        if j==1:
            a.band(u,q,.139,'Graphite',.59,.74,10)
            a.band(u,q,.152,'Invar',.617,.718,10)
            a.band(u,q,.161,'Ti',.67,.691,10)
        if j==1: cinch(a,u.lerp(q,.119),u.lerp(q,.411),.117,36)
        a.rod(u.lerp(q,.508),p+V((.05,j*.223,.624)),.056,'Ti',8)
    v=p+V((-.155,-.299,.096))
    w=d+V((-.25,-.221,-1.155))
    for t in (.18,.448,.821):
        c=v.lerp(w,t)
        q=(p+V((.155,.299,.096))).lerp(d+V((.25,.221,-1.155)),t)
        a.rod(c,q,.068,'Invar',8)
        a.rod(c-X*.108+Y*.117,q,.077,'Ti',7)
        a.rod(c-Z*.101,c+Z*.108,.187,'Invar',12)
        a.rod(q-Z*.101,q+Z*.108,.194,'Ti',12)
    a.finish('Relay_fork',base.ARRAY_FOOT)
    b=Shop()
    motor(b,d,False)
    motor(b,e,True)
    b.finish('Azimuth_drives',base.ARRAY_FOOT)
    c=Shop()
    feed_runs(c,p,d,e)
    c.finish('Relay_looms',base.ARRAY_FOOT)

def ray(phi):
    return X*cos(phi)+Z*sin(phi)

def arc(a,r,y,start,end,width,mat,n=10,sides=6):
    a.cable([ray(start+(end-start)*i/n)*r+Y*y for i in range(n+1)],width,mat,sides,1)

def rf_panels(a,q,small,n,depth,dish,count):
    """Surface splits at the rim and throat, so the optical normal follows
    the paraboloid exactly. The outer stretch-formed panels have been fired
    separately. Keep their drift in value small."""
    axis=tau*.39/count
    dirs=[ray(axis+tau*k/n) for k in range(n)]
    front='Laminate_inner' if small else 'Silicate'
    width=n//count
    edge=.612
    radii=[1-(1-edge)*k/12 for k in range(12)]
    radii.extend(edge-(edge-.088)*k/depth for k in range(depth+1))
    for j,r in enumerate(radii):
        row=a.row(q*r*u+Y*dish(r) for u in dirs)
        if j:
            for i in range(n):
                # Camera-facing normal on +Y. No grooves across the inner collector.
                sector=i//width
                m=front
                if j<=12 and not small:
                    if sector in (0,4,5,9): m='Silicate_warm'
                    if sector in (2,7): m='Silicate_cool'
                    if sector==1: m='Silicate_spare'
                elif j<=12 and small: m='Laminate'
                l=(i+1)%n
                a.face((row[i],row[l],prev[l],prev[i]),m,True)
        prev=row
    # Back shell with support for the peripheral rim seal and collar.
    for j,(r,h) in enumerate(((.088,dish(.088)/q),(.088,.263),(.44,.28),(.78,.435),(1.,.57),(1.,.65))):
        row=a.row(q*(r*u+h*Y) for u in dirs)
        if j: a.join(row,prev,'Carbon',False)
        prev=row

def clamp_wear(a,q,dish):
    """Scattered through-wear on the two old tool landings. Gold film
    is lifted here and a little of the dark laminate shows beside the lip."""
    rng=Random(SEED+504)
    for h,length in CLAMP_SCARS:
        for start,end,w in ((0,.19,.011),(.20,.62,.014),(.655,1,.009)):
            arc(a,.995*q,.653*q,h+start*length,h+end*length,w*q,'Graphite',5,6)
        for k in range(13):
            u=k/12
            t=h+u*length
            mark=sin(pi*u)**.4
            r=.988-rng.uniform(.013,.043)*mark
            p=ray(t)
            row=a.row([p*q*.999+Y*(dish(.999)+.005),p*q*r+Y*(dish(r)+.006)])
            if k: a.join(prev,row,'Graphite' if k%4 else 'Ti',False,False)
            prev=row

def reflector_wear(a,q,dish):
    # Scattered impacts in the dielectric, each with a curled bright edge.
    # The patch on the right follows the clamp removal direction.
    rng=Random(SEED+101)
    for j in range(18):
        t=rng.uniform(.05,tau)
        r=rng.uniform(.29,.94)
        u=ray(t)
        pt=q*u*r+Y*dish(r)
        normal=(Y-u*(.658*r)).normalized()
        size=rng.uniform(.016,.035)
        a.rod(pt-normal*.012,pt+normal*.004,size*1.31,'Invar',7)
        a.rod(pt+normal*.002,pt+normal*.006,size,'Undercoat',6,.66*size)
    for k in range(3):
        for j in range(19):
            f=j/18
            x=-.681+.31*f
            z=.575+.206*f+.012*k+(.012+.008*k)*sin(f*pi)
            r=math.hypot(x,z)
            p=q*(x*X+z*Z)+Y*(dish(r)+.003)
            w=.006+(.006 if k==1 else .003)*rng.random()*sin(pi*f)
            row=a.row([p,p+w*(Z-X*.61+Y*.658*(z-.61*x))])
            if j and rng.random()>.19: a.join(prev,row,'Edge',False,False)
            prev=row

def bowl(a,q,small):
    """Sandwich panels, metallised RF skin and a rolled, riveted perimeter."""
    n=84 if small else 144
    d=12 if small else 18
    count=6 if small else RF_PANELS
    def dish(r):
        return q*(.321+.329*r*r)
    rf_panels(a,q,small,n,d,dish,count)
    a.turn(O,Y,[(q*.987,q*.571),(q*.997,q*.56),(q*1.002,q*.568),
        (q*1.002,q*.641),(q*.99,q*.651)],'Carbon',n)
    a.turn(O,Y,[(q*.994,q*.634),(q*1.005,q*.638),(q*1.005,q*.646),
        (q*1.002,q*.653),(q*.994,q*.655),(q*.991,q*.645)],'Invar' if small else 'Kapton',n)
    a.turn(O,Y,[(q*.998,q*.574),(q*1.004,q*.574),(q*1.004,q*.606),(q*.998,q*.608)],'MLI',n)
    # Narrow bonding seams only along the outer panels; no painted spokes.
    edge='Bond' if not small else 'Vane'
    rnd=Random(SEED+21+small)
    for k in range(count):
        t=(k+.39)*tau/count
        p=ray(t)
        start=.184 if k%2==0 and not small else .612
        a.cable([p*q*r+Y*(dish(r)-.002) for r in (start+(1-start)*j/16 for j in range(17))],
                .009 if small else .0115,edge,5,1)
        for da in (-.023,.025):
            r=.964
            pt=ray(t+da)*q*r+Y*dish(r)
            a.rod(pt-Y*.019,pt+Y*.010,.012*q,'Graphite',8)
            a.rod(pt+Y*.008,pt+Y*.021,.0078*q,'Invar',6)
        # short thermal skirt tiebacks, alternating lengths
        t1=t+rnd.uniform(.072,.119)
        arc(a,1.004*q,.597*q,t,t1,.011*q,'Invar' if k!=2 else 'Tape',4,5)
        for v in (t,t1):
            a.rod(ray(v)*q+Y*q*.596,ray(v)*q*1.017+Y*q*.596,q*.010,'Ti',7)
    # The silver return at the front of the lip sits just inboard of
    # the dark seal. Only a few lengths have exposed braided straps.
    arc(a,.985*q,dish(.985),0,tau,.012 if small else .026,'Vane' if small else 'Graphite',n,6)
    arc(a,.612*q,dish(.612)-.002,0,tau,.009 if small else .012,edge,n,5)
    if not small:
        clamp_wear(a,q,dish)
        reflector_wear(a,q,dish)
        for angle, length in ((.093,.109), (2.27,.145), (2.57,.072),(5.12,.165)):
            arc(a,1.002*q,.628*q,angle,angle+length,.041,'Ti',6)
            for theta in (angle,angle+length):
                u=ray(theta)
                a.rod(u*.99*q+Y*.617*q,u*1.027*q+Y*.617*q,.078,'Graphite',8)
                a.rod(u*1.025*q+Y*.617*q,u*1.038*q+Y*.617*q,.051,'Invar',6)
    else:
        # An exposed waveguide jumper around the backup reflector's edge
        a.cable([q*ray(t)*r+Y*q*y for t,r,y in
                 ((3.48,.87,.56),(3.46,1.03,.67),(3.35,1.12,.72),
                  (3.17,1.14,.73),(3.03,1.10,.71),(2.95,.98,.59))],.041,'Kapton')
        for t,r,y in ((3.48,.882,.583),(2.95,.975,.631)):
            v=ray(t)
            p=q*(v*r+Y*y)
            a.rod(p-.102*Y,p+.038*Y,.077,'Carbon',10)
            a.rod(p+.026*Y,p+.057*Y,.055,'MLI',10)
    # Back blanket stretched across the dish ribs. Folds converge on the hub.
    nn=60 if small else 108
    for j in range(10):
        t=j/9
        line=[]
        for i in range(nn):
            phi=tau*i/nn
            pinch=.007*sin(16*phi-1.2*t)+.003*sin(33*phi+t*3.9)+rnd.uniform(-.005,.005)
            r=.25+.748*t
            h=.181+.383*t-.062*sin(pi*t)+pinch*(.36+sin(pi*t))
            line.append(q*(ray(phi)*r+Y*h))
        row=a.row(line)
        if j: a.join(prev,row,'MLI',False)
        prev=row
    a.rod(.08*Y*q,.25*Y*q,.19*q,'Ti',24,.31*q)
    a.rod(.168*Y*q,.222*Y*q,.324*q,'Kapton',36)
    a.rod(.192*Y*q,.215*Y*q,.332*q,'Invar',36)

def front_end(a,q,small):
    """On-axis corrugated horn, short spun cone and aperture stop."""
    def ring(r1,r2,y1,y2,m,n=32):
        a.rod(Y*(q*y1),Y*(q*y2),q*r1,m,n,r2*q)
    ring(.174,.167,.301,.338,'Graphite' if small else 'Foot_flange')
    ring(.167,.152,.337,.345,'Ti')
    ring(.138,.138,.252,.351,'Carbon')
    ring(.117,.108,.349,.372,'Invar')
    ring(.080,.059,.369,.527,'MLI',12)
    ring(.082,.083,.463,.485,'Ti')
    ring(.062,.098,.514,.624,'Bone')
    ring(.098,.098,.618,.632,'Ti')
    ring(.080,.080,.630,.635,'Vane')
    ring(.035,.035,.631,.636,'Indigo')
    if not small:
        for i in range(6):
            t=tau*i/6
            a.rod(q*(.099*ray(t)+.366*Y),q*(.077*ray(t)+.516*Y),.019,'Ti')
        for i in range(4):
            h=.521+i*.022; r=.07+i*.007
            ring(r,r,h,h+.008,'Invar')
    # Small convex secondary and insulated back
    ring(.119,.141,1.219,1.248,'Invar',36)
    ring(.141,.138,1.246,1.267,'Ti',36)
    ring(.138,.121,1.267,1.284,'Bone',36)
    ring(.108,.098,1.283,1.299,'Kapton',24)
    ring(.076,.076,1.296,1.312,'Indigo',9)
    if not small:
        for i in range(6):
            u=ray((i+.18)*tau/6)
            p=q*(.098*u+1.288*Y)
            a.rod(p-Y*.012,p+Y*.043,.037,'Ti',7)
        for r in (.081,.069,.058,.048):
            a.turn(O,Y,[(q*r,.634*q),(q*r,.640*q),
                (q*(r-.004),.640*q),(q*(r-.004),.634*q)],'Ti',24,True,False)
    ring(.047,.038,1.310,1.318,'Invar',12)
    ring(.033,.030,1.317,1.326,'Graphite',12)
    for i in range(3):
        t=i*tau/3+radians(27 if small else -89)
        v=ray(t)
        a.rod(q*(.061*v+1.309*Y),q*(.125*v+1.296*Y),q*.014,'Ti',7)

def feed_tripod(a,q,small):
    """Three bifurcated stays. All shadows on the bowl are cast by geometry."""
    for i in range(TRIPOD):
        ang=tau*i/TRIPOD+radians(27 if small else -89)
        v=ray(ang); t=ray(ang+pi*.5)
        for sign in ((1,) if small else (-1,1)):
            foot=q*(.863*v+Y*.571+t*sign*(.011 if small else .07))
            top=q*(.122*v+Y*1.254+t*sign*.025)
            normal=(Y-.534*v).normalized()
            # Shallow laminated doublers bonded into the reflector under
            # the six sockets. The skin steps up to the black load ring.
            a.rod(foot-normal*q*.016,foot+normal*q*.006,.063*q,
                  'Graphite' if small else 'Foot_flange',18,.057*q)
            a.rod(foot-normal*q*.004,foot+normal*q*.013,.051*q,'Carbon',16)
            a.rod(foot-normal*q*.001,foot+normal*q*.024,.040*q,'Vane',14)
            a.rod(foot+normal*q*.017,foot+normal*q*.037,.032*q,'Ti',12,.024*q)
            r=q*(.020 if small else .0165 if sign==1 else .0125)
            # Insulated main spar, lighter carbon return. Mixed finishes
            # keep both legs distinct against their own crossing shadows.
            a.rod(foot,top,r,'MLI' if small else ('Edge' if sign==1 else 'Graphite'),10)
            a.band(foot,top,r*1.33,'Ti',.012,.094)
            a.band(foot,top,r*1.21,'Invar',.864,.98)
            a.band(foot,top,r*1.17,'Vane',.629,.677)
            a.band(foot,top,r*1.19,'Carbon',.151,.17)
            if not small and i==2 and sign>0:
                a.band(foot,top,r*1.15,'Kapton',.274,.334)
                a.band(foot,top,r*1.16,'Ti',.336,.39)
            if i==1 and sign>0:
                # Insulated heater lead, pinned to the strut except for
                # service bends at its two connectors.
                a.cable([foot.lerp(top,f)+q*(t*s+Y*h) for f,s,h in
                         ((.016,.008,.004),(.048,.061,.026),(.125,.053,.034),
                          (.163,.021,.001),(.433,.025,.013),(.65,.02,.002),
                          (.871,.022,.002),(.953,.041,.031),(1.,.006,.028))],
                        q*(.014 if small else .008),'Kapton' if small else 'Carbon',7,4)
                a.band(foot,top,r*1.38,'MLI',.416,.46)
            if small:
                for k in (.48,.527):
                    a.band(foot,top,r*1.19,'MLI',k,k+.024)
                a.rod(foot+normal*.036,foot+normal*.082,.036,'Invar',6)
            if not small:
                # Hoop of tension wire linking the two truss legs near the foot
                a.rod(foot.lerp(top,.23),foot.lerp(top,.23)-t*sign*.061*q,.021,'Ti',7)
        p=q*(.122*v+Y*1.272)
        a.rod(p-Y*q*.051,p+Y*q*.035,.027*q,'MLI',9)
        a.rod(p+Y*q*.028,p+Y*q*.043,.016*q,'Ti',8)

def reflector(parent,small=False):
    q=STANDBY_R if small else base.RELAY_DIAMETER/2
    a=Shop()
    # Narrow neck clears the non-rotating motor. A longer parked spindle
    # puts the auxiliary bowl beyond the cable loop.
    shift=STANDBY_NECK if small else .115
    r=.134 if small else .244
    a.rod(-Y*(shift+.102),Y*.11,r,'Ti',24,r)
    a.rod(Y*.088,Y*(.19*q),r,'Invar',24,.22*q)
    if small:
        a.rod(Y*(-shift+.167),Y*(-shift+.391),r+.023,'Bone',16)
        a.rod(Y*(-shift+.389),Y*(-shift+.43),r+.031,'Carbon',16)
    bowl(a,q,small)
    a.finish('Standby_K' if small else 'Relay_HGA',Y*shift,parent)
    a=Shop()
    front_end(a,q,small)
    feed_tripod(a,q,small)
    a.finish('Standby_feed' if small else 'Relay_tripod',Y*shift,parent)

def drive(axis,channel,keys):
    for frame,deg in keys:
        axis.rotation_euler[channel]=radians(deg)
        axis.keyframe_insert(data_path='rotation_euler',index=channel,frame=frame)
    for k in axis.animation_data.action.fcurves[0].keyframe_points:
        k.interpolation='BEZIER'
        k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
    base.sync(axis,'S2')

def relay():
    # The two axes together trace a 16 degree slew. Both axes move
    # the horn, reflector and secondary as a single rigid body.
    pivot=link('Azimuth_bearing',None,base.DISH)
    moving=link('Elevation_cradle',None,O,pivot)
    drive(pivot,2,TRACK_KEYS)
    drive(moving,0,ELEVATION_KEYS)
    yoke(pivot,False)
    reflector(moving)
    bearing=link('Parked_bearing',None,V(base.DISH)+V(STANDBY_ARM))
    backup=link('Parked_elevation',None,O,bearing)
    drive(bearing,2,[(f,PARK_AZ-4.8*t) for f,t in AUX_TRIM])
    drive(backup,0,[(f,PARK_EL-2.96*t) for f,t in AUX_TRIM])
    yoke(bearing,True)
    reflector(backup,True)

def build():
    global COL
    COL=bpy.data.collections.new('ARRAY')
    bpy.context.scene.collection.children.link(COL)
    finishes()
    pedestal()
    mast()
    science()
    metrology()
    trunnions()
    relay()
