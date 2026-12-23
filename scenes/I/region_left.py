"""The CDR's pressure window, seen from inside the LM. All dimensions in metres
except the machined profiles and shop dimensions which are specified in mm.
The descent moves beneath the rigid sight. Only two short lengths of flex move.
"""
import bpy
import math
import random
from math import pi, tau, sin, cos, exp, radians
from mathutils import Vector, Matrix
import base
import shared


SEED = 196907
STUDS = 12                       # per side
BROWN_WELLS = (0, 3, 8, 19, 31)
WRENCH_SCARS = (3, 7, 19)
POLISH = ((0, 389., 51.), (2, 239., 39.))
NAP = ((0, 410., 29.), (2, 218., 44.))
CLIPS = ((1, 105.), (2, 470.))
TRAPS = ((0, 383.2), (2, 224.3))
CORNERS = 28                     # segments per bend
BORE = 36                        # multiples of four for adjoining bolt lands
WASHER = 32
RADIUS = 31.0                    # centre of return bend from nominal edge
FACIA = 61.5                     # distance towards the crew from outer pane
MM = .001
SPLICE_PINS = (-3.28,-10.09)    # mm on the land
SPLICE_DIVISIONS = 20
PILE_TUFTS = 67                  # per compressed patch
# The outer and inner patterns are similar figures centred on the same
# entrance pupil. Scale everything (including type and cut width) together.
RULING_WIDTH = base.LPD_WIDTH
INK_LIFT = .000022
MINOR, MAJOR, CROSS = 1.06, 2.0, 7.
CROSS_LEVELS = (0,50)
ELEVATIONS = tuple(range(0,61,2))
LETTER_HEIGHT = 1.116                    # centreline height in degrees
LETTER_STROKE = .000785
LABEL_RISE = .095                       # side labels, degrees of elevation
TINT = {'Inner':('D19395',.504,'F8E3E4'), 'Outer':('AACCB5',.587,'D0F9E4')}
FACTORY_CUTS = 1 + len(ELEVATIONS) + 2*len(CROSS_LEVELS)

EYE = Vector(base.LM_EYE)
V = list(map(Vector, base.LM_WINDOW))
N = (V[2]-V[0]).cross(V[1]-V[0]).normalized()    # faces into cabin
DEPTH = (EYE-V[0]).dot(N)
Z_IN = DEPTH * (1.-base.LM_LPD_PANES[1]) / MM
L = [(V[(i+1)%3]-p).length / MM for i,p in enumerate(V)]
T = [(V[(i+1)%3]-p).normalized() for i,p in enumerate(V)]
U = [t.cross(N) for t in T]        # points from the jamb into the opening
BEND = [(U[i-1]+U[i])*(MM*RADIUS/(1+U[i-1].dot(U[i]))) for i in range(3)]
START = [BEND[i].dot(T[i])/MM for i in range(3)]
END = [L[i]+BEND[(i+1)%3].dot(T[i])/MM for i in range(3)]


def edge(i, x, d, z):
    """Station along a straight, inset, height. 0 inboard, 1 sill, 2 crown."""
    return V[i] + MM*(x*T[i] + d*U[i] + z*N)


def basis(i):
    return Matrix((T[i], -U[i], N)).transposed().to_quaternion()


def grain_width(ob,values):
    # Track the die width continuously even around the bends.
    a=ob.data.attributes.new('LEFT_Mill','FLOAT','POINT')
    a.data.foreach_set('value',values)


def sweep(k, root, name, profile, mat, closed=True, soft=None, steps=3, opening=None):
    """Constant section with true concentric bends. List (inset, height) from
    inside to outside. Optional deformation for compressed flexible lips."""
    rings = []
    for i in range(3):
        phi = U[i-1].angle(U[i])
        for j in range(CORNERS+1):
            a = j/CORNERS
            u = (sin(phi*(1-a))*U[i-1]+sin(phi*a)*U[i])/sin(phi)
            rings.append((V[i]+BEND[i]-RADIUS*MM*u, u, i, a*START[i]))
        for j in range(1, steps):
            x = START[i] + (END[i]-START[i])*j/steps
            rings.append((edge(i,x,0,0), U[i], i, x))
    verts = []
    faces = []
    m = len(profile)
    for idx,(p, u, i, x) in enumerate(rings):
        for j,(d,z) in enumerate(profile):
            if soft:
                d,z = soft(p, i, x, d, z)
            verts.append(p + MM*(d*u + z*N))
            if j==opening and idx%(CORNERS+steps)>=CORNERS:
                continue
            if closed or j+1 < m:
                f,g = m*idx, m*((idx+1)%len(rings))
                jj = (j+1) % m
                faces.append((f+j, g+j, g+jj, f+jj))
    ob = k.mesh(name, verts, faces, mat, root, smooth=True)
    if opening is not None:
        grain_width(ob,[d*MM for _ in rings for d,_ in profile])
    ob.data.set_sharp_from_angle(angle=radians(39))
    return ob


def strip_factory_rim(root):
    # Only our own simplified cylindrical blocking parts get re-profiled.
    drop = [o for o in root.children if o.name.split('.')[1] in
            ('Frame', 'Seal', 'Wire', 'Captive nut', 'Heater')]
    bpy.data.batch_remove(ids=drop)
    for group in (bpy.data.curves,bpy.data.meshes):
        unused = [d for d in group if not d.users and d.name.startswith('LEFT_W.')]
        if unused:
            bpy.data.batch_remove(ids=unused)


def finishes(k):
    m = {'black':k.mat('Velvet paint','101114',.04,.73,noise=840,bump=.000036),
         'seal':k.mat('Graphite rubber','29272A',.015,.48,noise=660,bump=.000019),
         'edge':k.mat('Blue edge','344C48',.46,.22,noise=400,bump=.000009),
         'bond':k.mat('Sealant','44322A',.08,.46,noise=299,bump=.000046),
         'trim':k.mat('Anodised return','777973',.58,.42,noise=420,bump=.000023),
         'reveal':k.mat('Recessed channel','343534',.52,.46,noise=312,bump=.000019),
         'bright':k.mat('Satin land',shared.DURAL,.52,.28,noise=850,bump=.000011),
         'well':k.mat('Nut well','393634',.57,.51,noise=656,bump=.000022),
         'stain':k.mat('Preservative','241E1B',.32,.54,noise=582,bump=.000038),
         'nut':k.mat('Cadmium','A8A898',.58,.34,noise=679,bump=.000014),
         'sleeve':k.mat('Collar','989482',.65,.44,noise=422,bump=.00002),
         'stud':k.mat('Stud end','7A7872',.62,.34,noise=910,bump=.000016),
         'braid':k.mat('Jacket','343333',.04,.51,noise=1260,bump=.000059),
         'tab':k.mat('Contact strip','ACA79A',.7,.36,noise=473,bump=.000015),
         'felt':bpy.data.materials['LEFT_W.Velvet'],
         'bus':bpy.data.materials['LEFT_W.Bus'],
         'lead':bpy.data.materials['LEFT_W.Coil'],
         'wall':bpy.data.materials['LEFT_W.Wall']}
    for key in ('black','felt','seal','bond'):
        bs = m[key].node_tree.nodes['Principled BSDF']
        bs.inputs['Specular IOR Level'].default_value = .17
    bs=m['felt'].node_tree.nodes['Principled BSDF']
    bs.inputs['Sheen Weight'].default_value = .27
    bs.inputs['Sheen Tint'].default_value=shared._rgba('4E4D4A')
    return m


def cabin_return(k,root,m):
    # Shadow line behind the glazing rests on the hull's exterior mask.
    # Its heater and its clips, if fitted, are on the vacuum side.
    sweep(k,root,'Deep set',[(17.3,9.3),(17.0,11.8),(14.,14.6),
          (7.,17.3),(-24.,19.),(-30.,9.5),(-24.,3.8),(14.,4.5)],m['black'])
    # Deep straight jamb behind the rolled caul. The inboard pressure mask
    # slopes up at ~2.35:1 next to the panel. Set the bolt land clear of it.
    sweep(k,root,'Frame',[(8.3,14.),(8.3,25.),(8.,27.),(7.25,28.),
          (6.,28.5),(5.25,29.),(5.0,30.),(4.8,30.8),(4.8,32.4),(5.,32.93),
          (5.65,33.38),(5.9,33.97),(5.9,34.5),(5.55,34.93),(4.9,35.24),
          (4.3,36.),(4.25,37.),(4.2,49.),(4.44,49.64),(5.1,50.12),
          (6.7,50.88),(7.61,51.82),(8.,52.9),(8.2,54.5),(8.,57.),
          (7.,58.45),(4.,59.),(-15.,59.),(-16.7,58.8),(-17.1,58.),
          (-17.7,56.8),(-17.7,21.),(-16.,19.),(-14.,18.5),(-13.,12.)],m['reveal'])
    sweep(k,root,'Trim',[(9.2,52.),(9.27,55.5),(9.12,56.1),(8.85,56.52),
          (8.32,56.71),(7.64,56.71),(7.31,56.26),(7.31,56.12),(6.07,56.12),
          (5.8,56.46),(5.,57.3),(3.5,60.),(2.7,61.),(1.7,61.4),
          (.5,FACIA),(-.1,FACIA),(-13.4,FACIA),(-14.2,FACIA),
          (-14.65,61.17),(-14.9,60.5),(-15.78,60.5),(-16.02,60.96),
          (-16.91,61.),(-17.45,60.8),(-17.65,60.),(-17.65,55.8),
          (-15.,55.6),(-4.,55.3),(-1.,52.)],m['trim'],opening=15,steps=STUDS)
    # A narrow bright return. A broader satin reflection keeps a ragged
    # white highlight off the corner without dulling the turned washers.
    satin=k.mat('Satin bead','ADB5B3',.54,.348,noise=582,bump=.000006)
    sweep(k,root,'Fold',[(7.,28.1),(7.,29.),(6.6,29.45),(6.1,29.55),
          (5.82,29.33),(5.42,29.),(5.,28.)],satin)
    def inboard(p,i,x,d,z):
        # Raised overlap on the side facing the glare fence. The pressure
        # mask behind it is steepest along the inboard straight.
        side=max(0.,min(1.,1.-(p-V[0]).dot(U[0])/.022))
        return d, z+side*side*(3-2*side)*max(0.,z-38.)*.81
    sweep(k,root,'Hem',[(-17.15,47.),(-17.52,51.1),(-17.63,53.2),
          (-17.96,55.9),(-18.43,57.7),(-18.82,58.4),(-19.52,58.9),(-20.35,58.93),
          (-21.09,58.7),(-21.59,58.05),(-21.96,56.7),(-22.4,53.),
          (-22.68,48.),(-21.7,30.),(-16.,27.)],m['black'],soft=inboard)
    def recess(p,i,x,d,z):
        blend=max(0.,min(1.,1.-(p-V[0]).dot(U[0])/.027))
        return d-.85*blend*(d+19.9),z
    sweep(k,root,'Pressure rail',[(-20.,27.),(-21.7,49.),(-24.,48.),
          (-26.,46.),(-28.,18.),(-27.,10.),(-23.,7.)],m['reveal'],soft=recess)


def gasket(k,root,m):
    # Clear both the 60 sight line and the edge of the outer bevel.
    sweep(k,root,'Foil bond',[(17.9,15.38),(17.7,16.),(16.4,16.8),
          (14.8,17.),(12.,16.8),(10.,15.6),(12.,14.9),(16.,14.9)],m['bond'])
    sweep(k,root,'Seal',[(16.63,16.5),(16.7,18.2),(16.57,18.85),
          (16.22,19.4),(15.7,19.7),(14.32,19.74),(13.95,19.5),
          (13.72,19.11),(13.4,18.75),(13.,18.94),(13.,22.2),(8.,22.6),
          (7.,16.),(14.,16.33)],m['seal'])
    def compress(p, i, x, d, z):
        c = exp(-((p-V[0]).length/.078)**2)
        a = p.x*91 + p.z*107
        r = .163*sin(a) + .104*sin(.673*a+2.) + .067*sin(2.34*a)
        return d + r - c*.77, z + .8*r - c*(.16*max(z-17,0)+.24)
    sweep(k,root,'Felt',[(13.74,18.82),(13.89,20.5),(14.23,21.65),
          (14.1,22.85),(13.61,23.6),(12.92,24.04),(12.47,24.6),
          (12.12,25.24),(11.5,25.5),(10.4,25.36),(10.2,25.71),
          (10.34,26.8),(10.1,27.84),(9.63,28.31),(8.57,28.47),
          (7.79,28.1),(7.47,27.32),(7.16,22.),(7.8,17.)],
          m['felt'],soft=compress,steps=37)


def buses(k,root,m):
    # Twin silver lands adjacent to the transparent heater film on the
    # vacuum face of the inner pane. Hide the inboard ends under the seal.
    z=Z_IN
    sweep(k,root,'Ground edge',[(23.38,z-.26),(23.27,z-.18),(22.93,z-.1),
          (17.4,z-.1),(16.42,z-.5),(16.,14.),(22.8,z-.72)],m['edge'])
    for d,w in ((22.85,1.72),(20.02,1.05)):
        sweep(k,root,'Heater',[(d,z-.14),(d-.1,z-.043),(d-.22,z-.02),
              (d-w+.09,z-.02),(d-w,z-.087),(d-w,z-.27),(d,z-.31)],m['bus'])


def turned_mesh(k, name, profile, materials, hexhead=False, close=False, sides=24):
    """Turn a shared stud, nut or washer around the surface normal.
    Each station is radius, height, material index. A negative radius
    describes a machined hex between the circular shoulder and chamfer."""
    angles=[radians(i*60+j) for i in range(6) for j in (0,3,17,30,43,57)] if hexhead else [
        tau*i/sides for i in range(sides)]
    n=len(angles)
    verts=[]
    faces=[]
    slots=[]
    for l,(r,h,mi) in enumerate(profile):
        for j,a in enumerate(angles):
            rad=r
            if r<0:
                rad=-r*.8660254/cos(a%(pi/3)-pi/6)
                if j%6==0: rad-=.039
            verts.append((MM*rad*cos(a),MM*rad*sin(a),h*MM))
            if l+1<len(profile):
                u,v=n*l+j,n*l+(j+1)%n
                faces.append((u,v,v+n,u+n))
                slots.append(mi)
    if close:
        faces.append(tuple(range(len(verts)-n,len(verts))))
        slots.append(profile[-1][2])
    me=k._geo(name,verts,faces,materials[0],True)
    for mat in materials[1:]:
        me.materials.append(mat)
    me.polygons.foreach_set('material_index',slots)
    me.set_sharp_from_angle(angle=radians(38))
    return me


def stud_centres(i):
    rng=random.Random(SEED+i)
    pitch=(END[i]-START[i])/STUDS
    for j in range(STUDS):
        x=START[i]+pitch*(j+.5)+rng.uniform(-.92,.92)
        d=-6.67+rng.uniform(-.34,.34)
        yield i*STUDS+j, x,d,pitch


def lands(k,root,m):
    # Flat face with open 12 mm counterbores. Each hole has a true lip and
    # a dark bed below the surface of the containing strip.
    verts=[]
    faces=[]
    for i in range(3):
        q=BORE//4
        for idx,x,d,pitch in stud_centres(i):
            a=START[i]+pitch*(idx%STUDS)
            b=a+pitch
            corners=((b,-13.4),(a,-13.4),(a,-.1),(b,-.1))
            c=len(verts)
            verts.extend(edge(i,u,v,FACIA) for u,v in corners)
            h=len(verts)
            verts.extend(edge(i,x+6.03*cos(j*tau/BORE),d-6.03*sin(j*tau/BORE),FACIA)
                         for j in range(BORE))
            for j in range(BORE):
                outer=c+j//q
                u=h+j
                v=h+(j+1)%BORE
                faces.append((outer,v,u))
                if j%q==q-1:
                    faces.append((outer,c+((j+1)//q)%4,v))
    obj=k.mesh('Bolt land',verts,faces,m['trim'],root)
    points_per_side=len(verts)//3
    grain_width(obj,[(p-V[i]).dot(U[i]) for i in range(3)
                     for p in verts[i*points_per_side:(i+1)*points_per_side]])


def fasteners(k,root,m):
    lands(k,root,m)
    rng=random.Random(SEED+6)
    well=[turned_mesh(k,'Counterbore',[(6.03,0,0),(5.93,-.022,0),
              (5.58,-.35,0),(5.53,-.46,1),(5.53,-1.,1),(1.92,-1.,1)],
              [m['trim'],m[key]],sides=BORE) for key in ('well','stain')]
    washer=turned_mesh(k,'Washer',[(5.11,-1.,0),(5.22,-.9,0),
            (5.22,-.06,0),(5.16,.08,1),(5.02,.18,1),(4.93,.205,0),
            (2.28,.205,0),(2.1,.04,0)],[m['sleeve'],m['bright']],sides=WASHER)
    # The thin washers in the darker bores expose more of their bed.
    thin=washer.copy()
    thin.name='LEFT_W.Narrow collar'
    for v in thin.vertices:
        if v.co.xy.length>.004:
            v.co.x*=.908
            v.co.y*=.908
    nut=turned_mesh(k,'Captive nut',[(3.52,.19,0),(-4.16,.48,0),
            (-4.2,.57,0),(-4.2,2.72,0),(-4.17,2.82,1),(3.53,3.12,1),
            (3.41,3.14,0),(2.47,3.14,1),(2.37,3.08,1),
            (2.09,2.86,2),(2.02,2.65,2),(2.02,.21,2)],
            [m['nut'],m['bright'],m['well']],hexhead=True)
    studs=[]
    for j in range(5):
        h=3.53+.147*j
        studs.append(turned_mesh(k,'Stud',[(2.06,2.55,0),(2.08,3.1,0),
                  (2.,3.21,0),(2.065,3.32,1),(2.065,h-.19,1),(1.93,h-.047,1),
                  (1.83,h,0),(.59,h,0),(.4,h-.11,2),(.19,h-.16,2)],
                  [m['stud'],m['nut'],m['well']],close=True))
    for i in range(3):
        for idx,x,d,_ in stud_centres(i):
            p=edge(i,x,d,FACIA)
            rot=basis(i)
            q=rot@Matrix.Rotation(rng.uniform(-pi,pi),3,'Z').to_quaternion()
            for name,data,orientation in (
                    ('Seat',well[idx in BROWN_WELLS],rot),
                    ('Washer',thin if idx in BROWN_WELLS else washer,q),('Captive nut',nut,q),
                    ('Stud',rng.choice(studs),rot)):
                ob=k._obj(name,data,p,orientation,root)
                if name=='Captive nut':
                    ob.scale.z=1.+.019*sin(2.335*idx+1.)


def round_path(points,steps=4):
    """Bend a short fixed strap or lead without hard kinks."""
    line=[points[0]]
    for a,b,c in zip(points,points[1:],points[2:]):
        r=.37*min((a-b).length,(b-c).length)
        u=b+(a-b).normalized()*r
        v=b+(c-b).normalized()*r
        for i in range(steps+1):
            t=i/steps
            line.append((1.-t)**2*u+2.*(1.-t)*t*b+t*t*v)
    line.append(points[-1])
    return line


def terminal(k,root,m,i,x,slip):
    # Bent spring across the reveal. The short lug on the bus is held
    # between the inner skirt of the clip and a pale insulating block.
    axis=basis(i)
    pt=lambda u,d,z:edge(i,x+u,d,z)
    k.box('Insulator',pt(slip,20.,16.8),(.01165,.006,.00236),
          m['tab'],root,axis,.00065)
    k.box('Heel',pt(0,-1.,61.77),(.0128,.009,.00095),
          m['black'],root,axis,.00037)
    path=round_path([pt(slip*max(0,d)/22,d,z) for d,z in (
          (22.1,18.75),(18.3,18.75),(16.3,22.1),(15.2,28.),
          (12.,34.),(11.75,52.),(10.1,57.),(5.,62.95),(-5.9,62.95))])
    v=[]
    for j,p in enumerate(path):
        w=5.-(.61 if j in (0,len(path)-1) else 0.)
        v.extend((p-T[i]*w*MM,p+T[i]*w*MM))
    ob=k.mesh('Heater clip',v,[(u,u+1,u+3,u+2) for u in range(0,len(v)-2,2)],
              m['tab'],root,smooth=True)
    grain_width(ob,[(p-pt(0.,0.,0.)).dot(T[i]) for p in v])
    ob.modifiers.new('LEFT_Spring wall','SOLIDIFY').thickness=.00083
    k._bevel(ob,.0003)
    for u,d,h,r in ((slip,20.36,18.9,1.39),(0.,1.66,63.14,2.04)):
        center=pt(u,d,h)
        k.cyl('Tab lock',center,r*.001,.00082,m['stud'],root,axis,n=20,bevel=.00021)
        k.cyl('Punch',center+N*.000385,r*.00043,.00008,m['well'],root,axis,n=14)
    for u in (-4.48,4.48):
        k.tube('Rolled edge',[p+T[i]*u*MM for p in path[2:-2]],.00029,m['sleeve'],root)


def connections(k,root,m):
    for j,(i,x) in enumerate(CLIPS):
        axis=basis(i)
        terminal(k,root,m,i,x,.58*j)
        # The lead leaves the tab through a swaged eye. Carry it into a
        # grommet seated on the outboard shoulder, leaving the next nut clear.
        pt=lambda u,d,z:edge(i,x+u,d,z)
        k.box('Strain pad',pt(0,-6.,63.97),(.0093,.0071,.0048),
              m['reveal'],root,axis,.00122)
        k.box('Feed through',pt(36.,-25.1,46.45),(.0154,.0118,.0105),
              m['wall'],root,axis,.00123)
        p=[pt(u,d,z) for u,d,z in ((0.,-4.6,64.6),(0.,-12.,65.55),(.77,-20.,66.42),
           (2.7,-24.59,66.6),(8.3,-27.8,66.3),(19.9,-28.8,64.81),
           (28.,-28.43,62.6),(34.37,-26.6,59.1),(36.,-25.2,54.),(36.,-25.2,49.2))]
        lead=k.tube('Jacket',round_path(p),.00217,m['braid'],root,res=2)
        springback(lead,i)
        k.rod('Ferrule',p[0],p[1],.00293,m['nut'],root,n=20)
        for t in (.22,.81):
            k.rod('Swage',p[0].lerp(p[1],t),p[0].lerp(p[1],t+.11),
                  .00322,m['stud'],root,n=20)
        k.rod('Sleeve',p[1],p[1].lerp(p[2],.82),.00267,m['lead'],root,n=20)
        k.rod('Band',p[1].lerp(p[2],.58),p[1].lerp(p[2],.68),.00271,m['sleeve'],root,n=20)
        k.cyl('Grommet',pt(36.,-25.2,51.7),.00537,.0027,m['seal'],root,axis,n=20,bevel=.00072)
        k.cyl('Socket',pt(36.,-25.2,53.46),.00373,.003,m['sleeve'],root,axis,n=6,bevel=.00035)
        k.cyl('Boot',pt(36.,-25.2,55.38),.00297,.00148,m['black'],root,axis,n=16,bevel=.00027)


def seam(k,root,m):
    # The little joggle between fasteners. A dark cut edge remains at the
    # downstream end of the overlap. Two shallow spun rivets retain the strap.
    i=0
    x=(START[i]+END[i])/2.
    axis=basis(i)
    k.box('Joint',edge(i,x,6.46,56.33),(.00048,.0054,.00051),
          m['well'],root,axis,.00014)
    k.box('Butt',edge(i,x,-6.5,FACIA+.119),(.0118,.0144,.00033),
          m['seal'],root,axis,.000117)
    # Formed shim bows slightly between the two rivets. The closing punch
    # dimples the sheet around each seat, leaving a lip under the head.
    profile=[(2.1,61.26,5.14),(1.69,61.81,5.27),(.8,62.15,5.54)]
    for j in range(27):
        profile.append((-.5-12.4*j/26,62.22,5.55))
    profile.extend([(-13.8,62.01,5.55),(-14.61,61.51,5.28),(-14.88,60.64,5.14)])
    verts=[]
    faces=[]
    n=SPLICE_DIVISIONS
    for d,z,w in profile:
        for j in range(n+1):
            u=w*(2*j/n-1)
            dz=.073*exp(-((d+6.55)/2.17)**2)*(.44+u/w)
            for pin in SPLICE_PINS:
                r=math.hypot(u,d-pin)
                dz+=-.128*exp(-(r/2.1)**4)+.057*exp(-((r-2.38)/.53)**2)
            a=len(verts)
            verts.append(edge(i,x+u+.022*d,d,z+dz))
            if a>n and j:
                faces.append((a-n-2,a-n-1,a,a-1))
    ob=k.mesh('Splice',verts,faces,m['tab'],root,smooth=True)
    grain_width(ob,[(p-edge(i,x,0.,0.)).dot(T[i]) for p in verts])
    ob.modifiers.new('LEFT_Overlap','SOLIDIFY').thickness=.00054
    k._bevel(ob,.000183)
    for d in SPLICE_PINS:
        p=edge(i,x+.022*d,d,62.132)
        k.cyl('Stake seat',p,.001985,.000312,m['well'],root,axis,n=16,bevel=.00014)
        rivet=k.ball('Stake',p+N*.00012,.0018,m['nut'],root,(1.,1.,.42),n=16)
        rivet.rotation_mode='QUATERNION'
        rivet.rotation_quaternion=axis
        k.cyl('Peen',p+N*.000842,.000366,.000084,m['stud'],root,axis,n=12)


def abrasion(k,root,label,points,sizes,depth,axis,mat):
    """A small tapered trace crossing the surface at an oblique angle."""
    verts=[]
    faces=[]
    for j,(pt,w) in enumerate(zip(points,sizes)):
        v=pt+axis*MM*depth
        along=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
        side=axis.cross(along).normalized()
        verts.extend((v-side*w*.0005,v+side*w*.0005))
        if j:
            a=2*j
            faces.append((a-2,a,a+1,a-1))
    k.mesh(label,verts,faces,mat,root)


def rub_marks(k,root,m):
    rng=random.Random(SEED+2)
    bare=k.mat('Exposed dural','A19D90',.59,.22,noise=962,bump=.000009)
    rub=k.mat('Thumb polish','8B8E85',.62,.24,noise=440,bump=.000012)
    # Broken narrow tracks on the raised edges. Much narrower than a tick.
    for i,x,length in POLISH:
        d=.195 if i==0 else -13.69
        for f,g in ((-.5,-.37),(-.334,-.1),(-.059,.36),(.416,.5)):
            pts=[edge(i,x+length*(f+(g-f)*j/8),d+rng.uniform(-.058,.058),FACIA) for j in range(9)]
            widths=[rng.uniform(.36,.75)*(.14+sin(pi*j/8)) for j in range(9)]
            abrasion(k,root,'Polish',pts,widths,.017,N,rub)
    abrasion(k,root,'Edge scuff',[edge(0,367.+j*.85,7.8+.038*j,56.71)
              for j in range(10)],[.03,.09,.36,.52,.43,.51,.36,.25,.13,.018],.021,N,bare)
    # Slight witness arcs left by a socket engaging at an angle. Only three
    # fasteners on the two near sides have walked on the machined flat.
    for idx in WRENCH_SCARS:
        i=idx//STUDS
        _,x,d,_=list(stud_centres(i))[idx%STUDS]
        a=rng.uniform(-.73,.1)+(pi if idx%2 else 0.)
        for h,mat in ((0.,bare),(.185,m['well'])):
            pts=[]
            widths=[]
            for j in range(16):
                phi=a+j*.057
                r=6.27+h+j*.036+rng.uniform(-.027,.027)
                pts.append(edge(i,x+r*cos(phi),d+r*sin(phi),FACIA))
                widths.append(.025+sin(pi*j/15)*rng.uniform(.127,.318))
            abrasion(k,root,'Wrench trace',pts,widths,.013,N,mat)
    for j,(i,x) in enumerate(TRAPS):
        loc=edge(i,x,23.54,Z_IN+.048)
        speck=k.ball('Inclusion',loc,.000356,m['well'] if not j else m['sleeve'],
                     root,(1.48,.88,.51),n=10)
        speck.rotation_mode='QUATERNION'
        speck.rotation_quaternion=basis(i)@Matrix.Rotation(.29-.58*j,3,'Z').to_quaternion()


def nap(k,root,m):
    # Local pile run over by the lip during assembly. Short hooked tips only
    # at the two crushed patches. Elsewhere the felt is represented by sheen.
    rng=random.Random(SEED+3)
    for i,x,w in NAP:
        verts=[]
        faces=[]
        for _ in range(PILE_TUFTS):
            u=rng.triangular(-w,w,0.)
            start=edge(i,x+u,13.8,21.3+rng.uniform(-.51,1.04))
            tip=start+U[i]*rng.uniform(.00057,.00132)
            side=T[i]*rng.uniform(.00029,.0007)*(-1 if i else 1)
            h=N*rng.uniform(.000034,.000106)
            a=len(verts)
            middle=(start+tip)*.5+side*.29
            verts.extend((start-h,start+h,middle-h,middle+h,tip+side))
            faces.extend(((a,a+1,a+3,a+2),(a+2,a+3,a+4)))
        k.mesh('Compressed pile',verts,faces,m['felt'],root,True)


def pigment(mat):
    # Pale back-lit varnish. Light and dark ground still read through the
    # shallow cut when the two patterns line up. No generated brightness.
    rgb, density, tint = TINT[mat.name.split('.')[-1]]
    mat.diffuse_color=shared._rgba(rgb)
    tree=mat.node_tree
    nodes,link=tree.nodes,tree.links.new
    pr=nodes['Principled BSDF']
    pr.inputs['Base Color'].default_value=mat.diffuse_color
    pr.inputs['Roughness'].default_value=.49
    pr.inputs['Specular IOR Level'].default_value=.34
    tr=nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value=shared._rgba(tint)
    tr.location=(25,490)
    mix=nodes.new('ShaderNodeMixShader')
    # The pigmented frit leaves denser grains at the bottom of the cut.
    g=Surface(mat)
    ref=g.node('TexCoord',-1220,257)
    ref.object=bpy.data.objects['LEFT_W.Left']
    grit=g.noise(ref.outputs['Object'],1640.,-927,297,2.2)
    wash=g.noise(ref.outputs['Object'],413.,-932,657,1.85)
    mottle=g.op('MULTIPLY_ADD',(grit,.76,wash),-681,554)
    # The two firings have different fill depths. A few grains have
    # fallen out of the frit, leaving little clear pits with soft edges.
    strength=g.node('ObjectInfo',-989,977).outputs['Random']
    loading=g.remap(strength,0.,1.,-.048,.047,-705,1002)
    lay=g.remap(mottle,.49,1.24,density-.183,density+.164,-465,759)
    film=g.op('ADD',(loading,lay),-254,816)
    pits=g.remap(wash,.185,.313,.115,1.,-562,1138,True)
    amount=g.op('MULTIPLY',(film,pits),-52,735)
    # The continuous vertical pass holds slightly less frit along the
    # crown than the sides. Let the bright shoulder show through the rule.
    crown=g.node('Attribute',-509,1420)
    crown.attribute_name='LEFT_Crown'
    clear=g.op('MULTIPLY',(crown.outputs['Fac'],.052),-265,1240)
    g.link(g.op('SUBTRACT',(amount,clear),97,781),mix.inputs[0])
    g.link(shades(g,wash,*(
        ('DFADA7','C37E8B') if mat.name.endswith('Inner')
        else ('B6D2B7','83AC98')),-388,379),pr.inputs['Base Color'])
    g.link(g.remap(grit,.27,.76,.67,.39,-420,175),pr.inputs['Roughness'])
    bump=g.node('Bump',-477,-55)
    bump.inputs['Distance'].default_value=.000022
    bump.inputs['Strength'].default_value=.41
    g.link(grit,bump.inputs['Height'])
    g.link(bump.outputs['Normal'],pr.inputs['Normal'])
    mix.location=(335,385)
    out=nodes['Material Output']
    out.location=(575,385)
    link(tr.outputs[0],mix.inputs[1])
    link(pr.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs[0])


def line_mesh(ob, paths, scale, rng, mark):
    """Dress an original factory Etch. Keep its long axis and radial scale
    convention. A shallow etched flat with rolled shoulders instead of round
    wire. Tiny width variation lives at the edges, never on the sight axis.
    Short gaps around numbers are parts of the original 0 and 50 rulers."""
    ob.scale.x=ob.scale.y=RULING_WIDTH/.00114
    a,b=paths[0][0],paths[-1][1]
    direction=(b-a).normalized()
    right=N.cross(direction).normalized()
    ob.location=(a+b)*.5
    ob.rotation_quaternion=Matrix((right,N,direction)).transposed().to_quaternion()
    vertices=[]
    faces=[]
    # Normals across the bevel always face into the cabin.
    for start,end in paths:
        length=(end-start).length
        z0=(start-ob.location).dot(direction)
        ns=math.ceil(length/.0033)
        def band(z,taper):
            idx=len(vertices)
            # Preserve the central ray even where the cutter has flared.
            h=.00057*scale*taper*rng.triangular(.914,1.09,1.)
            shore=rng.uniform(.63,.84)
            for x,y in ((-1,-.000063),(-shore,0),(shore,0),(1.,-.000063)):
                vertices.append((h*x,y,z0+z))
            if z:
                for j in range(3):
                    v=idx+j
                    faces.append((v-4,v,v+1,v-3))
        band(0.,.77)
        band(.000061,1.)
        for j in range(1,ns):
            band(length*j/ns,1.)
        band(length-.000061,1.)
        band(length,.77)
    mesh=ob.data
    mesh.clear_geometry()
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    if mark=='vertical':
        crown=mesh.attributes.new('LEFT_Crown','FLOAT','POINT')
        crown.data.foreach_set('value',[0.,1.,1.,0.]*(len(vertices)//4))
    ob['mark']=mark


def glyph(d):
    """Round drafting hand, single stroke. Units are numeral height."""
    if d=='0':
        def oval(x):
            return math.copysign(abs(x)**.875,x)
        return [(.302*oval(cos(i*tau/44)),.5*oval(sin(i*tau/44))) for i in range(44)],True
    pts=[]
    def draw(*points):
        pts.extend(points)
    def curve(c1,c2,end):
        a=pts[-1]
        steps=22 if d=="3" else 16
        for j in range(1,steps+1):
            t=j/steps
            pts.append(tuple(a[i]*(1-t)**3+3*c1[i]*t*(1-t)**2+
                       3*c2[i]*t*t*(1-t)+end[i]*t**3 for i in range(2)))
    if d=='1':
        draw((-.21,.304),(.02,.49),(.02,-.5))
    elif d=='2':
        draw((-.28,.245))
        curve((-.247,.58),(.27,.596),(.27,.236))
        curve((.27,.034),(.043,-.056),(-.299,-.49))
        draw((.286,-.49))
    elif d=='3':
        # Continuous outline at the waist so the double-back of the tracing
        # tool does not leave two overlapping transparent faces.
        draw((-.311,.311))
        curve((-.240,.621),(.270,.661),(.287,.263))
        curve((.290,.169),(.239,.092),(.151,.056))
        curve((.281,.012),(.342,-.078),(.340,-.210))
        curve((.336,-.634),(-.239,-.685),(-.332,-.311))
        curve((-.347,-.241),(-.239,-.221),(-.226,-.287))
        curve((-.157,-.529),(.222,-.516),(.231,-.206))
        curve((.231,-.074),(.124,.002),(-.041,.002))
        curve((-.111,.002),(-.111,.109),(-.041,.109))
        curve((.105,.109),(.186,.171),(.181,.264))
        curve((.174,.507),(-.152,.503),(-.208,.284))
        curve((-.225,.212),(-.326,.241),(-.311,.311))
        return pts[:-1],None
    elif d=='4':
        draw((.15,-.50),(.15,.5),(-.327,-.196),(.312,-.196))
    elif d=='5':
        draw((.246,.486),(-.175,.486),(-.244,.042))
        curve((-.027,.221),(.283,.136),(.283,-.17))
        curve((.283,-.504),(-.115,-.623),(-.288,-.336))
    elif d=='6':
        draw((.196,.429))
        curve((-.047,.656),(-.321,.34),(-.292,-.194))
        curve((-.292,-.612),(.292,-.593),(.292,-.187))
        curve((.292,.162),(-.113,.232),(-.268,-.069))
    return pts,False


def merge_cuts(verts,faces):
    """Join the crossing and closed strokes into one ink film. A second
    pass of the stylus through a 4 should not absorb light twice."""
    from mathutils.geometry import delaunay_2d_cdt
    org=verts[0]
    u,v=T[0],-U[0]
    xy=[Vector(((p-org).dot(u),(p-org).dot(v)))/MM for p in verts]
    pts,_,tri,_,_,orig = delaunay_2d_cdt(xy,[],faces,1,.002)
    return ([org+(u*x+v*y)*MM for x,y in pts],
            [face for face,parents in zip(tri,orig) if parents])


def stroke(verts,faces,pp,loop,rr):
    # Round caps give each pass the small radius of the engraving tool.
    ix=len(verts)
    n=len(pp)
    if loop is None:
        verts.extend(pp)
        faces.append(tuple(reversed(range(ix,ix+n))))
        return
    for i,pt in enumerate(pp):
        a=(pt-pp[i-1]).normalized()
        b=(pp[(i+1)%n]-pt).normalized()
        if not loop and i==0:a=b
        if not loop and i==n-1:b=a
        tangent=(a+b).normalized()
        right=N.cross(tangent).normalized()
        width=rr/max(.56,tangent.dot(b))
        verts.extend((pt-right*width,pt+right*width))
        if i+1<n or loop:
            s,t=ix+i*2,ix+((i+1)%n)*2
            faces.append((s,t,t+1,s+1))
    if not loop:
        for j,neighbor in ((0,1),(n-1,n-2)):
            end=pp[j]
            out=(end-pp[neighbor]).normalized()
            up=N.cross(out)
            s=len(verts)
            verts.append(end)
            verts.extend(end+rr*(out*sin(t*pi/8)-up*cos(t*pi/8)) for t in range(9))
            faces.extend((s,s+t+1,s+t+2) for t in range(8))


def number(k,root,value,level,h,scale,mark,small=False):
    # The alignments are physical. Each character is etched onto its pane
    # at the rays defining its baseline and cap, including the second 5s.
    verts=[]
    faces=[]
    # Centre type inside the cross rulers. The freestanding side labels
    # sit just under a stroke higher, clearing the far tick at entry.
    tuck=LABEL_RISE if not small and level not in CROSS_LEVELS else 0.
    size=LETTER_HEIGHT*(.84 if small else 1.)
    rr=LETTER_STROKE*.5*scale*(.88 if small else 1.)
    for idx,d in enumerate(str(value)):
        path,loop=glyph(d)
        ct=h+size*.82*(idx-(len(str(value))-1)*.5)
        pp=[base.sight(level-tuck-y*size,ct+x*size,scale-INK_LIFT/DEPTH)
            for x,y in path]
        if d in '14':
            for j in range(len(pp)-1):
                stroke(verts,faces,pp[j:j+2],False,rr)
        elif d=='2':
            stroke(verts,faces,pp[:-1],False,rr)
            stroke(verts,faces,pp[-2:],False,rr)
        elif d=='5':
            stroke(verts,faces,pp[:2],False,rr)
            stroke(verts,faces,pp[1:3],False,rr)
            stroke(verts,faces,pp[2:],False,rr)
        else:
            stroke(verts,faces,pp,loop,rr)
    if str(value)[0] not in '03':
        verts,faces=merge_cuts(verts,faces)
    label=k.mesh('Azimuth' if small else 'LPD',verts,faces,mark,root)
    label['numeral']=str(value)
    label['level']=level


def calibrate(root):
    # Replace only the stock type. Keep all 36 factory rulings per pane,
    # including the existing short vertical fiducials across the long rulers.
    old=[o for o in root.children if o.type=='FONT']
    bpy.data.batch_remove(ids=old+[ob.data for ob in old])
    k=shared._Kit('LEFT_W')
    rng=random.Random(SEED+1)
    for i,scale in enumerate(base.LM_LPD_PANES):
        mark=bpy.data.materials['LEFT_W.'+('Inner' if i else 'Outer')]
        pigment(mark)
        strokes=sorted((ob for ob in root.children
                       if '.Etch' in ob.name and ob.active_material==mark),
                       key=lambda ob:ob.name)
        assert len(strokes)==FACTORY_CUTS
        # Shared cylinders have separate data except for occasional equal
        # lengths. Detach only those before machining them to flat marks.
        def etch(paths, tag):
            ob=strokes.pop(0)
            if ob.data.users>1:ob.data=ob.data.copy()
            line_mesh(ob,paths,scale,rng,tag)
        def sight(v,h,lift=0.):
            return base.sight(v,h,scale-(INK_LIFT+lift)/DEPTH)
        # Keep the vertical centre of the cut a few microns deeper than
        # the transverse passes. The crossings never share a flat face.
        etch([(sight(-2,0,-.000005),sight(60,0,-.000005))],'vertical')
        for deg in ELEVATIONS:
            span=CROSS if deg in CROSS_LEVELS else (MINOR if deg%10 else MAJOR)
            if deg in CROSS_LEVELS:
                pos=2.58
                margin=.77 if deg==0 else 1.12
                sections=((-span,pos-margin),(pos+margin,span))
            else:
                pos=3.25
                # Short outboard end of the last tick leaves room for
                # the lower gasket without losing registration at 60.
                sections=((-span if deg!=60 else -.625,span),)
            etch([(sight(deg,left),sight(deg,right)) for left,right in sections],
                 'elevation %02d'%deg)
            if not deg%10:
                number(k,root,deg,deg,pos,scale,mark)
            if deg in CROSS_LEVELS:
                for h in (-5,5):
                    etch([(sight(deg-1,h,-.000005),sight(deg+1,h,-.000005))],'azimuth %d at %d'%(h,deg))
                    number(k,root,5,deg-1.98,h,scale,mark,small=True)


class Surface:
    """Node conveniences. All maps use metres in model space."""
    def __init__(self,mat):
        self.nodes=mat.node_tree.nodes
        self.link=mat.node_tree.links.new
    def node(self,what,x,y,label=''):
        n=self.nodes.new('ShaderNode'+what)
        n.location=(x,y)
        if label:n.label=label
        return n
    def wire(self,v,s):
        if hasattr(v,'is_output'):self.link(v,s)
        else:s.default_value=v
    def op(self,kind,args,x,y):
        n=self.node('Math',x,y)
        n.operation=kind
        for i,a in enumerate(args):self.wire(a,n.inputs[i])
        return n.outputs[0]
    def vector(self,kind,a,b,x,y):
        n=self.node('VectorMath',x,y)
        n.operation=kind
        self.wire(a,n.inputs[0])
        self.wire(b,n.inputs[1])
        return n.outputs[1 if kind in ('DISTANCE','DOT_PRODUCT') else 0]
    def remap(self,v,lo,hi,a,b,x,y,smooth=False):
        n=self.node('MapRange',x,y)
        if smooth:n.interpolation_type='SMOOTHSTEP'
        for i,val in enumerate((v,lo,hi,a,b)): self.wire(val,n.inputs[i])
        return n.outputs[0]
    def noise(self,p,scale,x,y,detail=2.):
        n=self.node('TexNoise',x,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        self.wire(p,n.inputs['Vector'])
        return n.outputs[0]


def margin_film(g, pos):
    # A narrow tide line where the wiping cloth met the seal. Fade across
    # the rim before reaching the clear central sight. Fixed on the glass.
    ds=[]
    for i in range(3):
        proj=g.vector('DOT_PRODUCT',pos,U[i],-2140,260-i*220)
        ds.append(g.op('SUBTRACT',(proj,V[i].dot(U[i])),-1940,260-i*220))
    dist=g.op('MINIMUM',(ds[0],ds[1]),-1720,250)
    dist=g.op('MINIMUM',(dist,ds[2]),-1520,60)
    grain=g.noise(pos,369.,-1740,565,1.5)
    # A pale, imperfect edge to the optical coating, where the cloth
    # stops against the bus. The working centre stays entirely clear.
    feather=g.remap(grain,.26,.76,.206,.085,-1520,455)
    v=g.noise(pos,44.,-1460,-935,1.4)
    reach=g.remap(v,.26,.77,.037,.052,-1470,740)
    fade=g.remap(dist,.022,reach,feather,0.,-1190,150,True)
    radius=g.vector('DISTANCE',pos,edge(0,376.,-233.,Z_IN),-1900,-455)
    arc=g.op('SUBTRACT',(radius,.292),-1660,-415)
    r=g.op('ABSOLUTE',(arc,),-1460,-388)
    streaks=g.noise(radius,452.,-1450,-614,1.4)
    trace=g.op('MULTIPLY',(streaks,grain),-1210,-615)
    pressure=g.remap(v,.25,.74,.027,.215,-1025,-915)
    a=g.remap(trace,.099,.36,.003,pressure,-980,-640)
    # Narrow fan of cloth striations in the pushed-up end of that arc.
    # Neither this nor the wider cloudy residue extends over the 35 ray.
    edge_line=g.remap(r,.00014,.00056,.105,0.,-999,-282,True)
    hairline=g.op('MULTIPLY',(edge_line,streaks),-769,-215)
    wet=g.op('ADD',(a,hairline),-739,-714)
    tint=g.remap(r,.002,.0095,wet,0.,-612,-449,True)
    return g.op('ADD',(fade,tint),-535,90)


def glazing(mat, outer=False):
    """One optically thin plate. Parallel faces leave the terrain ray parallel.
    Use one transmission event, no refraction through a fictitious prism.
    The two actual depths and angles are responsible for the reflected shift.
    """
    g=Surface(mat)
    g.nodes.clear()
    tr=g.node('BsdfTransparent',230,380)
    tr.inputs['Color'].default_value=(.993,.997,.999,1.)
    pr=g.node('BsdfPrincipled',230,120,'Anti-reflection layer')
    pr.inputs['Metallic'].default_value=.65 if outer else .80
    pr.inputs['Base Color'].default_value=shared._rgba('ACBCC4' if outer else 'C4D7DC')
    pr.inputs['Roughness'].default_value=.205 if outer else .178
    fr=g.node('Fresnel',-520,610)
    fr.inputs['IOR'].default_value=1.455
    if outer:
        rate=g.op('MULTIPLY',(fr.outputs[0],.366),-240,450)
    else:
        coord=g.node('TexCoord',-2380,200)
        film=margin_film(g,coord.outputs['Object'])
        # Higher optical path length through the thin remnant of the
        # applied treatment. Very slight cool attenuation at the edge.
        shade=g.remap(film,0.,.28,0.,1.,-234,947)
        tr.location=(238,610)
        g.link(shades(g,shade,'FEFFFF','DCE9EB',-19,1018),tr.inputs['Color'])
        rate=g.op('MULTIPLY_ADD',(fr.outputs[0],.865,film),-240,450)
        rough=g.op('MULTIPLY_ADD',(film,1.44,.178),-225,60)
        g.link(rough,pr.inputs['Roughness'])
    mix=g.node('MixShader',580,480,'Clear centre')
    g.link(rate,mix.inputs[0])
    g.link(tr.outputs[0],mix.inputs[1])
    g.link(pr.outputs[0],mix.inputs[2])
    out=g.node('OutputMaterial',840,480)
    g.link(mix.outputs[0],out.inputs[0])


def coating(root):
    # Use the incident face for Fresnel. On a reversed thin sheet the
    # cabin would be inside silica, giving a false critical angle at ~43°.
    for ob in root.children:
        if '.Pane' in ob.name and ob.data.polygons[0].normal.dot(N)<0.:
            ob.data.flip_normals()
            ob.data.update()
    # The hull fillets finish at 6.8% of each adjacent edge. Grind back
    # only the buried outer corners from the factory 6.4% to 7.2%, keeping
    # the silica and the hull's black fillets out of the same plane there.
    pane=bpy.data.objects['LEFT_W.Pane1']
    for pt in pane.data.vertices:
        corner=min(V,key=lambda v:(v-pt.co).length_squared)
        pt.co=corner.lerp(pt.co,.072/.064)
    pane.data.update()
    film=bpy.data.materials['LEFT_W.Silica']
    outer=film.copy()
    outer.name='LEFT_W.UV filter'
    bpy.data.objects['LEFT_W.Pane1'].data.materials[0]=outer
    glazing(film)
    glazing(outer,True)


def shades(g,fac,low,high,x,y):
    m=g.node('MixRGB',x,y)
    m.inputs[1].default_value=shared._rgba(low)
    m.inputs[2].default_value=shared._rgba(high)
    g.link(fac,m.inputs[0])
    return m.outputs[0]


def millgrain(mat, spring=False):
    # Linear satin grain across the whole retained strip. Both the punched
    # flat and rolled return use a common datum, so strokes span the seam.
    g=Surface(mat)
    p=g.nodes['Principled BSDF']
    for n in list(g.nodes):
        if n.type not in ('OUTPUT_MATERIAL','BSDF_PRINCIPLED'):
            g.nodes.remove(n)
    pos=g.node('TexCoord',-1650,15).outputs['Object']
    width=g.node('Attribute',-1380,402)
    width.attribute_name='LEFT_Mill'
    b=width.outputs['Fac']
    r=g.op('MULTIPLY',(b,3110. if spring else 2540.),-1160,362)
    length=g.vector('MULTIPLY',pos,(93.,93.,93.),-1360,59)
    axis=g.vector('ADD',length,r,-967,365)
    tooth=g.noise(axis,1.,-777,440,1.8)
    dapple=g.noise(pos,275.,-812,20,2.9)
    count=g.op('MULTIPLY_ADD',(dapple,.6,tooth),-580,390)
    variation=g.remap(count,.56,.989,0.,1.,-385,516)
    lo,hi,rough,satin=('9E9C91','B2AFA2',.394,.326) if spring else ('60655F','8A8C84',.54,.32)
    # Mill streaks survive under the broader burnish where fingers and
    # assembly tools have passed along the lip.
    rub=g.noise(pos,46.,-766,-423,2.6)
    rubbed=g.remap(rub,.3,.75,-.16,.20,-579,-465)
    overlay=g.op('ADD',(variation,rubbed),-356,762)
    g.link(shades(g,overlay,lo,hi,-166,460),p.inputs['Base Color'])
    roughness=g.remap(overlay,.0,1.,rough,satin,-350,135)
    g.link(roughness,p.inputs['Roughness'])
    bump=g.node('Bump',-195,-176)
    bump.inputs['Strength'].default_value=.42
    bump.inputs['Distance'].default_value=.000011 if spring else .000019
    g.link(count,bump.inputs['Height'])
    g.link(bump.outputs[0],p.inputs['Normal'])


def lathe_finish(mat, dark, light):
    g=Surface(mat)
    p=g.nodes['Principled BSDF']
    ob=g.node('ObjectInfo',-1158,441)
    pos=g.node('TexCoord',-1330,730).outputs['Object']
    flat=g.vector('MULTIPLY',pos,(1.,1.,0.),-1110,755)
    r=g.vector('DISTANCE',flat,(0.,0.,0.),-910,722)
    tooth=g.noise(r,3620.,-690,735,1.5)
    varied=g.op('MULTIPLY_ADD',(ob.outputs['Random'],.422,tooth),-455,664)
    f=g.remap(varied,.36,1.048,.0,1.,-280,666)
    g.link(shades(g,f,dark,light,-90,554),p.inputs['Base Color'])
    # The freshly burnished wrench flats catch a much narrower band of
    # window light than the dull early fittings.
    sheen=g.remap(ob.outputs['Random'],.08,.92,.268,.529,-684,1045)
    tooth=g.remap(tooth,.23,.76,-.072,.072,-438,1073)
    g.link(g.op('ADD',(sheen,tooth),-157,916),p.inputs['Roughness'])


def velvet(mat):
    g=Surface(mat)
    p=g.nodes['Principled BSDF']
    pos=g.node('TexCoord',-1415,853).outputs['Object']
    amp=None
    for j,(i,x,span) in enumerate(NAP):
        r=g.vector('DISTANCE',pos,edge(i,x,12.,23.),-1100,901-j*308)
        mask=g.remap(r,.004,span*MM,1.,0.,-903,894-j*309,True)
        amp=mask if amp is None else g.op('MAXIMUM',(amp,mask),-682,669)
    fiber=g.noise(pos,2194.,-665,1019,1.45)
    v=g.op('MULTIPLY_ADD',(amp,.345,fiber),-472,888)
    f=g.remap(v,.25,.95,.0,1.,-300,887)
    g.link(shades(g,f,'161519','454441',-85,869),p.inputs['Base Color'])
    p.inputs['Sheen Tint'].default_value=shared._rgba('848172')
    g.link(g.remap(amp,0.,1.,.34,.69,-341,520),p.inputs['Sheen Weight'])


def treatments(m):
    millgrain(m['trim'])
    millgrain(m['tab'],spring=True)
    lathe_finish(m['nut'],'706C63','C1BDAC')
    lathe_finish(m['sleeve'],'7B796F','AAA795')
    lathe_finish(m['stud'],'5A5957','979590')
    velvet(m['felt'])


def caulking(k,root,m):
    # The pressure seal leaves a very narrow bead on the top face of the pane.
    # Over the length of the jamb there are hollows at the clamp positions
    # and a few longer tongues where excess compound was struck off.
    compound=k.mat('Pressed cement','514B40',.14,.38,noise=805,bump=.000053)
    rng=random.Random(SEED+43)
    for i,x0,x1,count in ((0,35.,548.,164),(1,194.,554.,81),(2,59.,605.,113)):
        verts=[]
        faces=[]
        for j in range(count+1):
            t=j/count
            x=x0+t*(x1-x0)
            d=max(0.,min(1.,min(t,1.-t)*14))
            w=d*(.47+.11*sin(.39*x)+.15*sin(.162*x+cos(.07*x))+
                 .16*sin(.081*x)+rng.uniform(-.085,.085))
            h=d*(.37+.105*cos(.46*x)+.065*cos(.081*x))
            if i==0:
                w+=.67*exp(-((x-417.)/5.6)**2)+.81*exp(-((x-243.)/11.)**2)
            if i==2:
                w+=.57*exp(-((x-226.)/11.)**2)
            a=len(verts)
            # Crown touches the rubber seal, toe makes a feather edge.
            for r,z in ((0.,-.1),(0.,.33),(.16,.93),(.44,1.),(.78,.59),(1.,-.09)):
                verts.append(edge(i,x,16.43+(1.79+w*.88)*r,Z_IN+.59*(1-r)+h*z-.065*r))
            if j:
                for b in range(a,a+5):
                    faces.append((b-6,b-5,b+1,b))
        k.mesh('Squeezed lip',verts,faces,compound,root,smooth=True)


def witness(k,root,m):
    # Short, differently loaded remnants of inspection lacquer across the
    # turned shoulders. Keep each mark attached to the chamfer of its nut.
    wax=k.mat('Amber varnish','985F36',.22,.37,noise=550,bump=.000018)
    buff=k.mat('Faded ochre','B29B69',.15,.46,noise=783,bump=.000023)
    rng=random.Random(SEED+45)
    for idx,ang,width,mat in ((3,.6,1.0,wax),(7,3.84,.76,buff),(8,.97,1.19,wax),
                              (19,4.32,.92,buff),(27,2.19,1.2,wax),(32,3.,.7,buff)):
        i=idx//STUDS
        _,x,d,pitch=list(stud_centres(i))[idx%STUDS]
        p=edge(i,x,d,FACIA)
        ax=T[i]*cos(ang)-U[i]*sin(ang)
        across=-T[i]*sin(ang)-U[i]*cos(ang)
        # A flattened dab, narrowed where the brush clears the recess.
        verts=[]
        faces=[]
        for r,z,w in ((4.14,.232,.2),(4.4,.297,1.1),(4.9,.31,1.),(5.19,.207,.94),
                      (5.43,.04,.65),(5.78,-.046,.72),(6.05,.08,.96),(6.36,.084,.75),
                      (6.65,.043,.5),(6.86,.025,.05)):
            q=p+MM*(ax*r+N*z+across*rng.uniform(-.105,.12))
            a=len(verts)
            for h in (-1.,0.,1.):
                v=q+across*MM*h*w*width*.5*rng.uniform(.82,1.11)
                verts.append(v+N*MM*(.065-.139*abs(h)))
            if a:
                for b in (a,a+1):faces.append((b-3,b,b+1,b-2))
        k.mesh('Seal check',verts,faces,mat,root,True)


def springback(lead,i):
    # Only the unrestrained span moves: no motion of either terminal,
    # either pane, or any part of the calibration. Apply two frequencies
    # to the short overhanging loop and bake the deflection in LM time.
    lead.shape_key_add(name='LEFT_Crimped')
    key=lead.shape_key_add(name='LEFT_Return')
    owner=lead.data.shape_keys
    owner.name='LEFT_Heater flex'
    key.slider_min=-1.
    for pt in key.data:
        v=pt.co.copy()
        u=((v-V[i]).dot(T[i])/MM-CLIPS[i-1][1]-2.8)/32.
        if 0.<u<1.:
            pt.co=v+(.00108*U[i]+(.00043*u-.00016)*N)*sin(pi*u)**2
    for f in range(1,849,2):
        # Small shiver under braking. Displacement is in millimetres.
        w=f+.71*i
        pitch=base.telemetry(f)[3]
        load=.24*cos(.034*w)+.029*(pitch+9.)
        load=min(.37,max(-.37,load))
        amplitude=.071+.185*exp(-((f-545.)/18.)**2)+.217*exp(-((f-598.)/24.)**2)
        key.value=load+amplitude*(sin(w*1.071)+.62*sin(.692*w+.63))
        key.keyframe_insert(data_path='value',frame=f)
    base.clock(owner)


def heater_laps(k,root,m):
    # Short insulating overlaps bridge the step where the foil was jointed.
    # Their scalloped ends turn under the edge of the rubber. These are
    # within the shadowed border, well clear of the sight.
    coat=k.mat('Glass tape','625344',.17,.39,noise=1020,bump=.000048)
    seam=k.mat('Selvedge','9A876F',.36,.37,noise=655,bump=.000028)
    for i,x,w,skew in ((0,399.,3.43,-.16),(2,269.,4.85,.22)):
        sec=[(16.08,2.36),(16.31,2.44),(16.58,2.14),(16.83,1.4),
             (17.35,1.18),(18.27,.96),(18.77,.57),(19.28,.37),
             (20.72,.32),(21.19,.37),(22.55,.31),(23.11,.24),(23.64,.09)]
        verts=[]
        faces=[]
        # The tape has been rubbed down from the toe to the glass.
        # Two shallow diagonal pressure ridges, no mirror symmetry.
        sections=(-1.,-.94,-.82,-.71,-.63,-.52,-.4,-.31,-.19,-.07,.0,
                  .097,.19,.29,.39,.48,.59,.65,.71,.79,.91,1.)
        count=len(sections)
        for j,(d,h) in enumerate(sec):
            for r in sections:
                u=w*r+skew*(d-20.)+.08*sin(3*r+d*1.47)
                z=Z_IN+h+.047*cos(7*r+.34*d)+.14*exp(-((r-.8)*8)**2)
                z+=.127*exp(-((r+.4+(d-19.)*.11)*7)**2-.18*(d-18.)**2)
                z+=.095*exp(-((r-.28+(d-20.)*.08)*9)**2-.21*(d-20.)**2)
                z+=.013*sin(d*3.23+5*r)*sin(19*r)
                a=len(verts)
                verts.append(edge(i,x+u,d,z))
                if j and r!=-1.:
                    faces.append((a-count-1,a-1,a,a-count))
        ob=k.mesh('Foil lap',verts,faces,coat,root,True)
        ob.data.materials.append(seam)
        for j,face in enumerate(ob.data.polygons):
            if j%(count-1)==count-3:face.material_index=1
        ob.modifiers.new('LEFT_Tape thickness','SOLIDIFY').thickness=.000118


def build():
    with base.collection('LEFT'):
        root = shared.lm_window('LEFT_W',left=True)
        k = shared._Kit('LEFT_W')
        strip_factory_rim(root)
        m = finishes(k)
        treatments(m)
        cabin_return(k,root,m)
        gasket(k,root,m)
        buses(k,root,m)
        fasteners(k,root,m)
        connections(k,root,m)
        seam(k,root,m)
        rub_marks(k,root,m)
        nap(k,root,m)
        caulking(k,root,m)
        heater_laps(k,root,m)
        witness(k,root,m)
        calibrate(root)
        coating(root)
