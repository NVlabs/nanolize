"""001 / Fort-Lamy. Dress the shared rolling meshes and the two visible hub covers.

All fittings use the installed angle of Tyre.*. Fixed hardware belongs to BOGIE.
+Y faces the viewer of the outer face, +X is zero on the rim, +Z a quarter turn.
The two S inboards fill the frame, so get the detailed castings and scuffs.

region_wheels_rubber owns the polar map, contact response and the wear keys.
region_wheels_alloy makes the three face maps and dresses small hardware.
region_wheels_load adds circumferential shear and sidewall bow on the mains.
Only the two close faces replace any geometry inside the existing Tyre
objects. Their original sections, pivots and nodal footprints remain.
"""
from math import cos, sin, tau, pi, hypot
import numpy as np
import bpy
import base
import shared
import region_wheels_rubber as rubber
import region_wheels_alloy as alloy
import region_wheels_load as load

SEED = 3760913
CLOSE = ('S.A.I', 'S.F.I')
MAINS = CLOSE + ('S.A.O', 'S.F.O', 'P.A.I', 'P.F.I', 'P.A.O', 'P.F.O')
NOSES = ('N.S', 'N.P')
VENTS = alloy.VENTS
GRIT_PER = 12
FLEX_STEPS = 4   # 8 deformation intervals across the shutter, for the two close faces
ROT = tau/VENTS
VALVE = ROT/2
W = base.TYRE_W/2
RIM = base.RIM_R
NAME = 'WHEELS_'

ARC = 16
WALL = 12
N_RIM = ARC*VENTS
BOLT_CIRCLE = .47*RIM
VENT_CIRCLE = .74*RIM
VALVE_R = .76*RIM
FRESH = alloy.FRESH

YELLOWED = ('S.A.I','P.F.O')
INDEX = {'S.A.I':3.32,'S.F.I':5.45,'P.A.O':.056,'P.F.I':4.21}
# (angle, distance from crown along the mould in mm, stones in group)
GRIT_CLUSTERS = (((.62,278.,5),(3.813,325.,3),(5.81,253.,3),(6.25,377.,1)),
                 ((4.99,273.,3),(5.872,340.,5),(5.158,218.,3),(.484,238.,1)))


SIZE = '45X15.75-21'
RUBBED = ({0,6,9},{1,3,7})
MOULD_CORNERS = rubber.LOCATORS
MOULD_BARS = rubber.MOULD_BARS

def material(tag, color, rough, metal=0.):
    m=bpy.data.materials.new(NAME+tag)
    m.use_nodes=True
    m.diffuse_color=shared._linear('#'+color)
    n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=m.diffuse_color
    n.inputs['Roughness'].default_value=rough
    n.inputs['Metallic'].default_value=metal
    return m

def place(coll, tyre, tag, mesh, flex=False):
    key=tyre.parent.name.split('Wheel.')[-1]
    ob=bpy.data.objects.new(NAME+key+'.'+tag, mesh)
    coll.objects.link(ob)
    ob.parent=tyre
    if flex:
        ob.modifiers.new(NAME+'Load', 'NODES').node_group=tyre.modifiers[base.PREFIX+'.Footprint'].node_group
    ob.cycles.motion_steps=tyre.cycles.motion_steps if flex else 3
    return ob

class Turning:
    """Batch a family of parts in one mesh. Sections in (radius,y) metres.
    Section order goes up the outside and radially in across the face.
    """
    def __init__(self):
        self.v=[]; self.f=[]; self.shade=[]; self.index=[]; self.mats=[]
    def ring(self,r,y,n,x=0,z=0,phase=0):
        k=len(self.v)
        self.v.extend((x+r*cos(phase+tau*i/n),y,z+r*sin(phase+tau*i/n)) for i in range(n))
        return list(range(k,k+n))
    def face(self,loop,mat,soft=False):
        if mat not in self.mats: self.mats.append(mat)
        self.f.append(tuple(loop))
        self.index.append(self.mats.index(mat))
        self.shade.append(soft)
    def connect(self,a,b,mat,soft=True):
        if mat not in self.mats: self.mats.append(mat)
        self.f.extend((i,j,l,k) for i,j,l,k in zip(a,b,b[1:]+b[:1],a[1:]+a[:1]))
        self.index.extend([self.mats.index(mat)]*len(a))
        self.shade.extend([soft]*len(a))
    def turn(self,section,mat,n=32,x=0,z=0,phase=0,soft=True,closed=True):
        loops=[self.ring(r,y,n,x,z,phase) for r,y in section]
        for i,(a,b) in enumerate(zip(loops,loops[1:]+(loops[:1] if closed else []))):
            self.connect(a,b,mat[i] if isinstance(mat,list) else mat,soft)
        return loops
    def make(self,tag):
        m=bpy.data.meshes.new(NAME+tag)
        m.from_pydata(self.v,[],self.f)
        for mat in self.mats: m.materials.append(mat)
        m.polygons.foreach_set('material_index',self.index)
        m.polygons.foreach_set('use_smooth',self.shade)
        m.update()
        return m

def valve(kit, nose=False):
    """Rubber foot, retaining hex, valve dust cap. Stem is already present."""
    s=.1778/RIM if nose else 1.
    w=.136525 if nose else W
    r=.76*RIM*s
    x,z=r*cos(VALVE),r*sin(VALVE)
    b=Turning()
    def roll(points,material,n,soft=True):
        b.turn([(r*s*.001,y*w) for r,y in points],kit[material],n,x,z,.214,soft)
    roll([(16.25,.634),(16.15,.653),(14.67,.66),(12.6,.66),(11.,.64)],'bore',24)
    roll([(13.6,.647),(13.23,.661),(12.5,.665),(8,.665),(8,.651)],'seal',24)
    roll([(10.47,.659),(10.49,.686),(9,.696),(5,.696),(5,.659)],'pin',6,False)
    roll([(6.4,.685),(6.4,.734),(5,.734),(5,.685)],'brass',12)
    roll([(6.86,.726),(7.07,.733),(7.07,.776),(6,.783),(.02,.783),(.02,.725)],'cap',16)
    roll([(7.49,.729),(7.54,.737),(6.93,.739),(6.89,.729)],'brass',16)
    if not nose:
        # Low axial knurl worn off at the end of the cap.
        last=None
        for r,y,amt in [(7.,.735,0.),(7.2,.741,.54),(7.2,.769,.53),(7.24,.773,0.)]:
            ring=[]
            for j in range(36):
                t=tau*j/36
                d=.001*(r+amt*(j%2))
                ring.append(len(b.v))
                b.v.append((x+d*cos(t),y*w,z+d*sin(t)))
            if last: b.connect(last,ring,kit['cap'],False)
            last=ring
        roll([(7.12,.77),(7.4,.774),(7.,.782),(5.9,.785),(5.3,.778),(5.54,.77)],'key',24)
    return b.make('valve'+('.N' if nose else ''))

def fuse_plug(kit):
    """Small hexagonal fusible insert and crush washer opposite the stem.
    The mounting boss grows out of the cast web. Its centre is unpainted.
    """
    b=Turning()
    a=VALVE+pi
    x,z=alloy.FUSE_R*.001*cos(a),alloy.FUSE_R*.001*sin(a)
    def turn(section,mat,n,flat=False):
        b.turn([(.001*r,.001*h) for r,h in section],kit[mat],n,x,z,a-.09,not flat)
    turn([(15.7,118.),(15.3,127.9),(14.,129.7),(12.7,130.5),
          (9.,130.5),(8.,128.),(8.,118.)],'throat',28)
    turn([(12.1,130.),(12.,131.1),(11.2,131.8),(8.,131.8),(7.,130.)],'brass',22)
    turn([(9.7,131.),(10.4,131.8),(10.4,136.6),(9.,137.83),
          (5.64,137.83),(5.,136.4),(5.,131.)],'key',6,True)
    turn([(6.1,130.),(6.1,136.6),(5.27,137.09),(4.4,137.09),
          (4.,135.4),(4.,130.)],'washer',20)
    turn([(4.83,130.),(4.8,135.1),(4.31,136.32),(3.37,136.53),
          (1.2,136.27),(.02,136.5),(.02,130.)],'fusible',20)
    return b.make('Fusible insert')

def bead(kit):
    b=Turning()
    b.turn([(.303,.170),(.299,.178),(.296,.180),(.291,.180),(.287,.178),(.287,.163)],kit['seal'],144)
    b.turn([(.289,.171),(.289,.1778),(.287,.18),(.284,.181),(.283,.178),(.285,.17)],kit['edge'],144)
    return b.make('bead seat')

# The critical two faces. Same positions and sizes as shared._gear_wheel,
# but mill the vent openings right through the front dish. Every ring
# on this dish is geometry, including the small radius into the bore.
def casting(kit):
    b=Turning()
    paint,turn,steel,well,dark=[kit[t] for t in ('face','edge','hardware','well','cap')]
    bore=kit['throat']
    # Barrel and lips, outer edge carefully rolled into the turned land.
    r=RIM
    span=ROT*.5
    section=[
        (1.01,-.89),(1.08,-.89),(1.092,-.87),(1.092,-.82),
        (1.065,-.8),(1.,-.8),(1.,.81),(1.07,.81),(1.09,.83),
        (1.09,.868),(1.085,.884),(1.076,.895),(1.063,.9),
        (1.046,.901),(1.041,.898),(1.035,.897),(1.030,.899),
        (1.019,.899),(1.009,.893),(1.000,.884),(.993,.87),
        (.984,.83),(.976,.784),(.965,.73),(.958,.710),(.948,.695),
        (.938,.688),(.932,.684),(.928,.678),(.925,.667),
        (.918,.657),(.91,.651),(.899,.646),(.889,.644)]
    mats=[paint]*(len(section)-1)
    mats[10]=turn
    mats[14]=steel
    mats[18]=turn
    outer=b.turn([(h*r,y*W) for h,y in section],mats,N_RIM,phase=-span,closed=False)
    # Interior flange and shoulder leading back to the fixed brake stack.
    section=[(.58,.644),(.565,.649),(.549,.656),(.54,.661),
             (.508,.662),(.448,.662),(.431,.660),(.411,.651),
             (.386,.647),(.362,.653),(.354,.671),(.349,.68),(.33,.68),
             (.326,.663),(.322,.65),(.303,.641),(.29,.64),
             (.28,.61),(.17,.605),(.16,-.864),(.18,-.88),(.98,-.88)]
    mats=[paint]*12+[steel]*3+[well]*6
    inner=b.turn([(h*r,y*W) for h,y in section],mats,N_RIM,phase=-span,closed=False)
    b.connect(inner[-1],outer[0],well)
    # Shoulders along shared sector boundaries. No overlapping triangles
    # across the cast fillet and no dark circles painted onto the web.
    hi,lo=outer[-1],inner[0]
    y=.644*W
    def arc(group,start):
        return [group[i%N_RIM] for i in range(start*ARC,start*ARC+ARC+1)]
    edges=[]
    for i in range(VENTS):
        a=i*ROT-span
        line=[]
        for j in range(1,WALL):
            h=r*(.889+(.58-.889)*j/WALL)
            line.append(len(b.v))
            b.v.append((h*cos(a),y,h*sin(a)))
        edges.append(line)
    for j in range(VENTS):
        a=j*ROT
        x,z=VENT_CIRCLE*cos(a),VENT_CIRCLE*sin(a)
        border=arc(hi,j)+edges[(j+1)%VENTS]+arc(lo,j)[::-1]+edges[j][::-1]
        angles=[np.arctan2(b.v[i][2]-z,b.v[i][0]-x) for i in border]
        # Inner wall runs down into the shadow from the metal fillet.
        # Cast bell mouth, taper on the inner wall and a short machined
        # step. The far side of the taper takes light even head on.
        section=[(37.7,128.84,paint),(35.2,129.24,paint),(33.2,130.2,paint),
                 (31.8,131.8,paint),(30.4,132.65,paint),
                 (28.64,132.94,paint),(27.65,132.51,turn),
                 (26.65,131.2,turn),(26.21,129.30,bore),
                 (24.89,124.3,bore),(24.43,121.3,bore),
                 (24.06,118.65,steel),(22.66,117.4,turn),(22.14,116.15,bore),
                 (22.04,109.,well),(22.43,101.,well),(24.3,99.4,well)]
        for rad,depth,mat in section:
            ring=[]
            for ang in angles:
                ring.append(len(b.v))
                b.v.append((x+.001*rad*cos(ang),.001*depth,z+.001*rad*sin(ang)))
            if rad==37.7:
                source=border
                for t in (.27,.53,.79):
                    patch=[]
                    for ia,ib in zip(source,ring):
                        patch.append(len(b.v))
                        b.v.append(tuple((1.-t)*s+t*e for s,e in zip(b.v[ia],b.v[ib])))
                    b.connect(border,patch,paint)
                    border=patch
            b.connect(border,ring,mat)
            border=ring
    # The web rises back towards the tie-bolt seats and turns up under
    # the flange. A slight crown gives room for sky and ground to trade
    # places across the same patch of enamel as the gear takes load.
    for i,(x,y,z) in enumerate(b.v):
        r0=hypot(x,z)
        if .095<y<.166 and .145<r0<.264:
            ridge=.00355*max(0.,1.-((r0-.148)/.041)**2)**2
            ridge*=base.smooth((r0-.145)/.011) if r0<.156 else 1.
            flare=.003*max(0.,1.-((r0-.247)/.035)**2)**2
            flare*=base.smooth((.26-r0)/.017)
            # Shallow scallops in the web between vent bosses, running
            # out to zero before the valve seat and the machined lip.
            a=np.arctan2(z,x)
            web=max(0.,1.-((r0-.194)/.046)**2)**2
            recess=.0046*(.5-.5*cos(VENTS*a))**2*web
            if cos(a-VALVE)>.938: recess*=base.smooth(abs(sin(a-VALVE))/.127)
            b.v[i]=(x,y+(ridge+flare-recess)*base.smooth((y-.096)/.021),z)
    # A recessed thermal shield. The slight step and shoulder are visible
    # on the far sides of the openings, particularly obliquely in S1.
    b.turn([(.242,.024),(.242,.061),(.226,.084),(.211,.091),
            (.205,.086),(.188,.086),(.184,.094),(.168,.094),
            (.155,.052),(.15,.024)],[well,well,bore,steel,bore,turn,bore,well,well,well],96)
    b.turn([(h*r,d*W) for h,d in [(.85,-1.01),(.85,-.88),
            (.20,-.88),(.20,-1.01)]],well,80)
    # Actual stem between vents, entering through the rubber seat.
    b.turn([(.0056,.125),(.0056,.152),(.0004,.152),(.0004,.125)],
           dark,12,VALVE_R*cos(VALVE),VALVE_R*sin(VALVE))
    return b.make('DrilledDish')

def torque_seal(b,kit,x,z,phase,idx,j):
    """A short, imperfect brush stroke across the end and one flat of a
    recently fitted tie nut onto the washer. Millimetres in nut space."""
    rng=np.random.default_rng(SEED+168*idx+j)
    # Direction normal to a flat. Local r points along the brushstroke.
    a=phase+pi/6.+(j+idx)*pi/3.
    mat=kit['ochre'] if j==9 else kit['red'] if idx else kit['lacquer']
    width=rng.uniform(1.57,2.31)
    slope=rng.uniform(-.18,.18)
    last=None
    # path entries (radius, axial, surface normal angle, width)
    for r,h,u,k in ((4.1,149.8,pi/2,.54),(6.9,149.8,pi/2,.85),
                    (7.7,149.,.37,1.),(7.75,147.48,.39,1.13),
                    (8.3,147.15,1.42,1.12),(11.26,147.15,1.57,.91),
                    (13.16,145.61,.42,.88),(13.16,141.,0.,1.),
                    (13.16,137.,0.,.92),(13.56,136.95,1.53,1.),
                    (15.62,136.95,1.57,.81),(16.4,136.18,.84,.45)):
        ring=[]
        for t,depth in ((-1.12,-.38),(-.97,.22),(-.6,.41),
                        (.35,.46),(.88,.29),(1.02,-.26)):
            w=k*width*t+slope*(r-8.)+rng.uniform(-.12,.12)
            rr=r+depth*cos(u)
            ring.append(len(b.v))
            b.v.append((x+.001*(rr*cos(a)-w*sin(a)),.001*(h+depth*sin(u)),
                        z+.001*(rr*sin(a)+w*cos(a))))
        if last is not None: b.connect(last,ring,mat,False)
        else: b.face(ring,mat)
        last=ring
    b.face(last[::-1],mat)

def ties(kit,idx):
    """Twelve through bolts, shouldered washers with slight flats and witness dimples."""
    b=Turning()
    rng=np.random.default_rng(SEED+idx*174)
    for j in range(VENTS):
        a=j*ROT
        x,z=BOLT_CIRCLE*cos(a),BOLT_CIRCLE*sin(a)
        m=kit['new'] if j in FRESH[idx] else kit['hardware']
        steel=kit['new'] if j in FRESH[idx] else kit['pin']
        washer=kit['washer']
        phase=rng.uniform(0,ROT*2.)
        def part(points,mat,n=20,soft=True):
            b.turn([(.001*r,.001*y) for r,y in points],mat,n,x,z,phase,soft)
        # Black oxide on cup seat. 25 mm wrench across the flats.
        part([(19.2,131),(19.9,132.3),(19.9,133.8),(18.6,135.3),(16.9,135.7),
              (10.,135.7),(10.,130.2)],washer)
        part([(16.6,134.7),(16.55,135.9),(16.2,136.75),
              (15.8,136.95),(12,136.95),(11,134.)],kit['edge'],22)
        part([(14.0,136.4),(15.2,137.5),(15.2,145.6),(13.,147.15),
              (9.,147.15),(8.,146.),(8.,136.4)],
              [m,m,kit['key'] if j in FRESH[idx] else steel,m,m,m,m],6,False)
        part([(7.75,134.),(7.75,146.3),(7.05,147.1),(7.75,147.48),
              (7.7,149.),(6.9,149.8),(2.,149.8),(1.38,148.9),
              (.05,148.9),(.05,134.)],steel,16)
        if j in FRESH[idx]: torque_seal(b,kit,x,z,phase,idx,j)
    return b.make('TieBolts.'+str(idx))

def carrier(kit):
    """Bearing carrier, keeper screws, centre cap and rolled seal."""
    b=Turning()
    m=kit['hardware']
    edge=kit['edge']
    washer=kit['washer']
    well=kit['well']
    def part(points,mat,n=112,soft=True):
        b.turn([(.001*r,.001*y) for r,y in points],mat,n,0.,0.,.067,soft)
    part([(92.,117.),(92.,131.),(93.,134.),(92.,137.),(90.,139.),
          (86.,140.),(80.,140.),(78.,141.),(77.,143.),(76.,147.),
          (74.,159.),(73.,163.),(71.,169.),(68.,172.1),(64.,174.2),
          (62.,174.5),(46.,174.5),(45.,172.),(40.,165.),(37.,163.),
          (37.,117.)],m)
    part([(66.,172.),(65.,175.2),(63.,176.9),(60.,177.25),(57.,177.25),
          (56.,176.7),(56.,171.)],edge)
    part([(55.7,172.),(55.,175.4),(54.,176.),(51.,176.),
          (50.,175.5),(49.,172.)],washer)
    part([(46.,162.),(46.,169.6),(44.,171.),(43.5,171.),
          (42.9,169.),(39.4,167.),(38.,162.)],well,72)
    for i in range(6):
        a=(i+.41)*2*ROT
        x,z=.084*cos(a),.084*sin(a)
        b.turn([(.0069,.136),(.0069,.141),(.0059,.142),(.003,.142),(.003,.136)],
                washer,16,x,z)
        b.turn([(.0056,.138),(.0056,.145),(.0049,.146),(.0002,.146),(.0002,.138)],
                kit['pin'],6,x,z,a+.55*ROT+.123*sin(i*1.447),False)
    return b.make('Carrier')


def cap_insert(kit):
    """Octagonal service fitting on the turning hub cover. The threaded
    back seats in the conical carrier just behind the dark seal."""
    b=Turning()
    washer,m,well=(kit[x] for x in ('washer','hardware','well'))
    def part(points,mat,n=112,soft=True):
        b.turn([(.001*r,.001*y) for r,y in points],mat,n,0.,0.,.067,soft)
    part([(37.1,146.),(37.1,162.),(34.9,164.),(34.5,167.),
          (32.,171.),(17.,171.),(16.,146.)],well,64)
    # Break the eight tool edges and turn a circular recess in the face.
    # Dress 0.9 mm along each corner to catch the sky on the wrench flats.
    rings=[]
    for r,y,round_bore in [(36.,166.,False),(39.3,171.,False),
                           (39.3,189.8,False),(34.3,194.,False),
                           (29.,194.,True),(26.,192.,True),(25.5,185.,True),
                           (21.,183.,True),(18.,181.,True),(18.,166.,True)]:
        ring=[]
        for i in range(8):
            for j in range(3):
                q=(j-1)*(1/3 if round_bore else .473)*pi/4
                a=.067+(i+.5)*pi/4+q
                radius=r if round_bore else r*cos(pi/8)/cos(q)
                ring.append(len(b.v))
                b.v.append((.001*radius*cos(a),.001*y,.001*radius*sin(a)))
        rings.append(ring)
    for k,(lower,upper) in enumerate(zip(rings,rings[1:]+rings[:1])):
        b.connect(lower,upper,kit['pin'] if k<5 else m,k in (5,6,7,8))
    part([(25.,162.),(25.,182.),(22.,185.),(19.5,185.),(18.75,183.),
          (18.,170.),(16.,168.),(12.,167.),(.02,167.),(.02,162.)],washer,64)
    part([(13.8,164.),(13.8,167.),(12.,169.3),(11.,169.3),(10.3,168.4),
          (8.,168.4),(8.,164.)],m,40)
    part([(9.15,164.),(9.15,167.),(7.9,169.),(6.,170.),(.02,171.),(.02,164.)],well,32)
    return b.make('Cover insert')

def locking_tab(kit,idx):
    """A tab washer on the centre insert. Narrow tab turned back across a flat.
    Geometry in mm, for the octagon of cap_insert()."""
    a=.067+pi/8+(5 if idx==0 else 1)*pi/4
    b=Turning()
    b.turn([(.042,.1695),(.042,.1708),(.0417,.17145),(.04,.17148),
            (.038,.17148),(.037,.1702),(.037,.1695)],kit['washer'],72)
    def tab(angle,width,path):
        last=None
        for r,y,phi in path:
            ring=[]
            for u,h in [(-1.0,-.06),(-1.0,.85),(-.92,1.13),(.93,1.13),(1.,.85),(1.,-.06)]:
                x=.001*(r+h*cos(phi))
                z=.001*(width*u)
                ring.append(len(b.v))
                b.v.append((x*cos(angle)-z*sin(angle),.001*(y+h*sin(phi)),
                            x*sin(angle)+z*cos(angle)))
            if last:
                b.connect(last,ring,kit['key'],False)
            else:
                b.face(ring,kit['key'])
            last=ring
        b.face(last[::-1],kit['key'])
    tab(a,6.5,[(34.7,170.,-.67),(36.17,171.7,-.34),(36.33,173.,0.),
               (36.33,188.84,0.),(36.22,189.73,.53),(31.91,193.92,.85),
               (31.13,194.,1.35),(28.3,194.,1.54)])
    tab(a+pi,4.4,[(35.3,170.5,-.51),(36.3,171.8,-.25),
                 (36.3,176.,0.),(36.67,178.,.14)])
    return b.make('Keeper.'+str(idx))

def close_rubber(mesh):
    """The shared steel is joined to its tyre. Retain just the rubber groups
    in this local copy for the two machined faces. Leave shared data alone."""
    import bmesh
    m=mesh.copy()
    m.name=NAME+'Close.Section'
    b=bmesh.new()
    b.from_mesh(m)
    # The lettering, rib banks and wear locators are re-cut at their
    # original positions, filleted to meet the curved section.
    replaced=[f for f in b.faces if f.material_index!=0]
    bmesh.ops.delete(b,geom=replaced,context='FACES')
    b.to_mesh(m)
    b.free()
    m.update()
    return m


class Wall:
    """Positive side of shared section, including the small bead ridges."""
    def __init__(self,m):
        n=rubber.AROUND
        points=[m.vertices[i*n].co[:2] for i in range(72,49,-1)]
        rings=np.array([m.vertices[i*n].co[:2] for i in range(36,73)])
        self.arc=1000.*np.cumsum(np.r_[0.,np.linalg.norm(np.diff(rings,axis=0),axis=1)])
        self.radii=rings[:,0]
        self.r=np.array([p[0] for p in points])
        self.y=np.array([p[1] for p in points])
    def __call__(self,angle,r):
        # Use actual polygon apothem for the paint, not the circumscribed
        # circle. Fractional millimetres matter when looking along the lip.
        sector=tau/rubber.AROUND
        d=angle%sector-.5*sector
        u=r*cos(d)/cos(.5*sector)
        return float(np.interp(u,self.r,self.y))

def balance_spot(kit,key,idx,wall):
    """Half worn balance spot close to the stem. Small and sun-faded."""
    rng=np.random.default_rng(SEED*3+idx)
    b=Turning()
    mat=kit['ochre'] if key in YELLOWED else kit['red']
    a=VALVE+rng.uniform(-.016,.016)
    size=rng.uniform(.007,.0098)
    radius=.3135
    n=48
    coords=[]
    for i in range(n):
        t=tau*i/n
        w=size*(.96+.057*sin(t*3+.8)+rng.uniform(-.065,.05))
        coords.append((w*cos(t),w*sin(t)*1.11))
    last=None
    # Nearly flush paint. The ragged rim runs back into the rubber.
    for f,h in [(1.,-.00028),(.95,.00017),(.72,.00025),(.334,.00023),(.001,.00023)]:
        ring=[]
        for x,z in coords:
            ang=a+f*z/radius
            r=radius+f*x
            ring.append(len(b.v))
            b.v.append((r*cos(ang),wall(ang,r)+h,r*sin(ang)))
        if last: b.connect(last,ring,mat)
        last=ring
    return b.make('Balance.'+key)

def index_mark(kit,key,idx,wall):
    """A dab from a narrow brush, split across tyre, seat and rim."""
    a=INDEX[key]
    b=Turning()
    rng=np.random.default_rng(SEED*5+idx)
    width=rng.uniform(.0026,.0041)
    mat=kit['red'] if idx in (0,6) else kit['lacquer']
    # Let a few bristles run out. The small change in direction follows
    # the roller lip down, and the ends trail off by a millimetre or so.
    for points in (
        [(r,wall(a,r)) for r in np.linspace(.315,.303,10)],
        [(.302,.17648),(.299,.178),(.296,.18),(.291,.180),(.289,.1793)],
        [(.2883,.1797),(.287,.18),(.284,.181),(.2833,.1808),(.282,.18025),
         (.279,.18025),(.2773,.17965),(.276,.1796),(.274,.1799),
         (.272,.1799),(.270,.1792),(.269,.1788)]
    ):
        last=None
        for r,y in points:
            ring=[]
            left=-1+rng.uniform(-.15,.11)
            right=1+rng.uniform(-.12,.14)
            for sign,h in [(left-.035,-.00022),(left,.00029),
                           (left+.16,.00029),(right-.15,.00028),
                           (right,.00028),(right+.044,-.00023)]:
                terminal=(r>.3145 or r<.2697)
                ran=rng.uniform(-.0011,.0008) if terminal else 0.
                da=width*sign+.133*(r-.297)+.00056*sin(219.*r+.62*idx)
                t=a+da/r
                ring.append(len(b.v))
                b.v.append(((r+ran)*cos(t),y+h+.27*ran,(r+ran)*sin(t)))
            if last: b.connect(last,ring,mat,False)
            last=ring
    return b.make('Index.'+key)

def grit(kit,idx,wall):
    """Sharp bits of trapped aggregate in rubbed areas of the two close tyres."""
    b=Turning()
    rng=np.random.default_rng(SEED+500*idx)
    groups=[(a,p) for a,p,count in GRIT_CLUSTERS[idx] for _ in range(count)]
    assert len(groups)==GRIT_PER
    for j in range(GRIT_PER):
        u,v=groups[j]
        a=u+rng.normal(0,.012)
        r=np.interp(v+rng.normal(0,2.54),wall.arc,wall.radii)
        w=rng.uniform(.00128,.00327)
        material=kit[('grit','flint','aggregate')[(j+idx)%3]]
        angle=rng.uniform(0.,tau)
        n=6
        shape=[]
        for i in range(n):
            t=angle+(i+rng.uniform(-.27,.27))*tau/n
            shape.append((w*cos(t)*rng.uniform(.63,1.),w*sin(t)*rng.uniform(.78,1.29)))
        top=rng.uniform(.36,.84)
        last=None
        for f,h in [(1.,-.48),(.86,.21),(.43,top),(.01,top*1.12)]:
            ring=[]
            for x,z in shape:
                ang=a+f*z/r
                rho=r+f*x
                ring.append(len(b.v))
                b.v.append((rho*cos(ang),wall(ang,rho)+h*w,rho*sin(ang)))
            if last: b.connect(last,ring,material,False)
            last=ring
    return b.make('Grit.'+str(idx))


def rubber_stubs(kit,idx,wall):
    """Remnants from the little vent pins in the tyre mould. Most have
    been trimmed flush. A few on the protected cheek still cast a shadow.
    Kept on the same row as the embedded pin impressions in the UV map.
    """
    b=Turning()
    rng=np.random.default_rng(SEED-159*idx)
    for j in ((1,2,3,9,14,24,29,33,37,39),(2,6,9,12,18,19,27,28,31,34,36,38))[idx]:
        a=.034+j*tau/rubber.PIN_STATIONS
        r=np.interp(298.,wall.arc,wall.radii)
        radius=rng.uniform(.0014,.00215)
        height=rng.uniform(.00165,.0052)
        lean=rng.uniform(-.6,.2)
        hip=rng.uniform(-.13,.38)
        last=None
        mat=kit['letter'] if j%4 else kit['rubbed']
        for s,t in ((1.22,-.49),(1.,.14),(.72,.39),(.63,.91),(.44,1.)):
            ring=[]
            for k in range(8):
                phi=tau*k/8
                f=s*radius*rng.uniform(.91,1.06)
                x=r+f*cos(phi)+hip*max(0,t)*height
                angle=a+(f*sin(phi)+lean*max(0,t)*height)/r
                y=wall(angle,x)+t*height
                ring.append(len(b.v))
                b.v.append((x*cos(angle),y,x*sin(angle)))
            if last: b.connect(last,ring,mat)
            last=ring
        b.face(last[::-1],mat)
    return b.make('Vent sprues.'+str(idx))

# The original legends stand in the right place. Recut the two large sets
# with the same nominal dimensions in round-shouldered mould punches.
# Coords are the centrelines of the punches, in mm. Six tuples are cubic
# controls and end-point. A new path is a separate stroke.
PUNCHES = {
    '1': [[(2,25),(9.4,32.8),(9.4,1.)], [(2,1.4),(17,1.4)]],
    '2': [[(.8,25.),(1.,35.8,18.1,36.4,18.1,25.5),(18.1,21.3,15.,18.4,11.3,15.),
           (8.1,12.),(5.,9.,2.,6.,.8,1.2),(18.9,1.2)]],
    '4': [[(13.,32.2),(.2,11.6),(19.7,11.6)],[(13.8,33.),(13.8,.7)]],
    '5': [[(17.2,32.6),(3.4,32.6),(1.6,18.),(6.8,23.3,18.2,21.2,18.2,11.4),
           (18.2,-2.,3.,-2.6,.6,6.9)]],
    '7': [[(.4,32.6),(18.5,32.6),(11.,22.8,6.1,10.2,5.4,.75)]],
    'X': [[(.45,30.2),(17.55,1.4)],[(17.28,30.2),(.54,1.2)]],
    '-': [[(1.4,15.9),(15.9,15.9)]],
    '.': [[(2.,.9),(2.,2.9)]]
}

def stroke_points(path):
    last=np.array(path[0],dtype=float)
    pts=[last]
    for t in path[1:]:
        if len(t)==2:
            end=np.array(t)
            cnt=max(1,int(np.linalg.norm(end-last)/5.))
            pts.extend(last+(end-last)*u/cnt for u in range(1,cnt+1))
        else:
            c,d,end=np.array(t).reshape(3,2)
            for u in np.linspace(.125,1.,8):
                h=1.-u
                pts.append(h**3*last+3.*u*h*h*c+3.*h*u*u*d+u**3*end)
        last=pts[-1]
    return pts

def legends(kit,idx,wall):
    b=Turning()
    def punch(points,theta,offset,top):
        vec=np.diff(points,axis=0)
        vec/=np.linalg.norm(vec,axis=1)[:,None]
        direction=np.vstack((vec[0],vec[1:]+vec[:-1],vec[-1]))
        direction/=np.linalg.norm(direction,axis=1)[:,None]
        # Round bevels on the wide faces. Each stroke grows out of the
        # curved casing, and the letters share the live footprint.
        profile=[(-2.54,-.68),(-2.17,.54),(-1.94,1.2),(-1.45,1.71),
                 (-.82,1.85),(.86,1.85),(1.5,1.7),(1.98,1.16),
                 (2.22,.54),(2.54,-.65)]
        for i,(v,(dx,dy)) in enumerate(zip(points,direction)):
            ring=[]
            for w,h in profile:
                x=v[0]-w*dy
                y=v[1]+w*dx
                angle=theta+(x-9.)/376.
                r=.3565+y*.001
                depth=wall(angle,r)+(.001*h+offset)
                ring.append(len(b.v))
                b.v.append((r*cos(angle),depth,r*sin(angle)))
            if i:
                b.connect(last,ring,top)
            else:
                b.face(ring,kit['letter'])
            last=ring
        b.face(last[::-1],kit['letter'])
    for j,c in enumerate(SIZE):
        theta=pi/2+(j-5)*.075
        if j==5: theta+=.007
        if j>5: theta-=.025
        m=kit['rubbed'] if j in RUBBED[idx] else kit['letter']
        for k,path in enumerate(PUNCHES[c]):
            punch(stroke_points(path),theta,-.00013*k,m)
    return b.make('Size.'+str(idx))

def locators(kit,wall):
    """Small sidewall bars and triangular wear locators from shared._gear_wheel.
    The punch has round shoulders. Its ends tail back into the section.
    The arrow is a continuous stroke around three circular corners.
    """
    b=Turning()
    mat=kit['letter']
    radius=1000.*base.R
    section=[(-1.70,-.34),(-1.46,.37),(-1.13,1.02),(-.68,1.37),
             (-.26,1.48),(.38,1.47),(.81,1.31),(1.29,.86),(1.53,.34),(1.71,-.34)]
    def sample(a,r,dx,dr,scale=1.,h=1.,sink=0.):
        ring=[]
        for w,d in section:
            rho=.001*(r+scale*w*dx)
            t=a-scale*w*dr/r
            y=wall(t,rho)+.001*(h*d-sink)
            ring.append(len(b.v))
            b.v.append((rho*cos(t),y,rho*sin(t)))
        return ring
    for start in MOULD_CORNERS:
        for j in range(MOULD_BARS):
            last=None
            for u,h in ((0,.13),(.009,.63),(.025,1.),(.31,1.),(.56,1.),
                        (.69,1.),(.79,1.),(.972,1.),(.991,.64),(1.,.14)):
                a=start+.015*j+.016*u
                r=radius*(.60+.096*u)
                slope=.016*r/(.096*radius)
                line=sample(a,r,slope,1.,.83+.16*h,h,.23*(1.-h))
                if last:
                    b.connect(last,line,mat)
                else:
                    b.face(line,mat)
                last=line
            b.face(last[::-1],mat)
        # For each vertex, move along the bisector to the centre of a
        # small tangent arc. Keep the inside of the stamp rounded too.
        triangle=np.array([(-12.,.706*radius),(0.,.679*radius),(12.,.706*radius)])
        loop=[]
        for j,p in enumerate(triangle):
            incoming=p-triangle[j-1]
            outgoing=triangle[(j+1)%3]-p
            incoming/=np.linalg.norm(incoming)
            outgoing/=np.linalg.norm(outgoing)
            bisector=outgoing-incoming
            bisector/=np.linalg.norm(bisector)
            fillet=3.16
            center=p+bisector*fillet/np.dot(bisector,(-incoming[1],incoming[0]))
            alpha=np.arctan2(-incoming[0],incoming[1])
            turn=np.arccos(np.dot(incoming,outgoing))
            for a in np.linspace(alpha,alpha+turn,6):
                x,r=center+fillet*np.array((cos(a),sin(a)))
                line=sample(start+.24+x/r,r,-sin(a),cos(a),1.28,1.27)
                loop.append(line)
        for old,line in zip(loop[-1:]+loop[:-1],loop):
            b.connect(old,line,mat)
    return b.make('Mould bars')

def kit_finishes():
    return {
        'grit':material('Grit','ac9981',.79),
        'flint':material('Flint','817165',.72),
        'aggregate':material('Stone','ccbda2',.71),
        'ochre':material('Aged yellow','b29451',.72),
        'red':material('Faded red','a4463d',.658),
        'lacquer':material('Old ivory','bdb3a0',.63),
        'washer':material('Oxide','4f4946',.49,.67),
        'well':material('Shield','343236',.59,.54),
        'throat':material('Scorched bore','776c62',.508,.53),
        'fusible':material('Fusible plug','867e73',.46,.69),
        'pin':material('Pin','939593',.352,.83),
        'new':material('New','c3c4c2',.276,.75),
        'seal':material('Seat','312f30',.61),
        'edge':material('Turned','a9a8a5',.283,.81),
        'hardware':material('Nut','605c5a',.437,.76),
        'key':material('Tab','aeaaa0',.335,.69),
        'brass':material('Stem','ae8656',.34,.76),
        'cap':material('Cap','424041',.48,.21),
        'face':material('Enamel','a8a6a0',.42,.57),
        'distant':material('Rolled Alloy','aaa8a4',.42,.57),
        'letter':material('Mould','525054',.565),
        'rubbed':material('Rubbed high','71695f',.505),
        'bore':material('Vent bore','b0aca3',.417,.38),
    }


def prepare_maps():
    """Compute the independent wear masks in memory. Only NumPy and ordinary
    Python run on the workers. They all join before calling bpy again."""
    from concurrent.futures import ThreadPoolExecutor
    def compound(idx,key):
        size=rubber.RES[idx] if idx<len(CLOSE) else (
            rubber.WING_RES if key in rubber.BRUSH else rubber.DISTANT_RES)
        clusters=GRIT_CLUSTERS[idx] if key in CLOSE else ()
        return rubber.Casing(key,SEED+idx*61,size).pixels(idx,clusters)
    def metal(idx):
        return alloy.Dish(idx,SEED+977*idx).pixels()
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[('HubWear.'+str(idx),pool.submit(metal,idx)) for idx in (0,1)]
        jobs.extend((key+'.Rubber',pool.submit(compound,i,key))
                    for i,key in enumerate(MAINS+NOSES))
        jobs.append(('HubWear.2',pool.submit(metal,2)))
    return {tag: job.result() for tag,job in jobs}

def pack(tag,maps):
    rgb=maps.pop(tag)
    h,w=rgb.shape[:2]
    im=bpy.data.images.new(NAME+tag,width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgb.ravel())
    im.update()
    im.pack()
    return im

def build():
    maps=prepare_maps()
    coll=bpy.data.collections.new('WHEELS')
    bpy.context.scene.collection.children.link(coll)
    kit=kit_finishes()
    for k in ('key','edge','hardware','washer','letter','rubbed','bore','pin',
              'new','brass','cap','seal','red','lacquer','ochre','distant','throat','fusible'):
        alloy.worked(kit[k],.53 if k=='new' else 1.,1.2 if k=='letter' else 1.,
                     fragile=k in ('red','lacquer','ochre'))
    valves=[valve(kit,n) for n in (False,True)]
    seats=bead(kit)
    casings={}
    mould=None
    dish=casting(kit)
    hub=carrier(kit)
    insert=cap_insert(kit)
    plug=fuse_plug(kit)
    flex={axle:load.crease(axle=='F') for axle in ('A','F')}
    for idx,key in enumerate(MAINS+NOSES):
        tyre=next(o for o in base.part('Wheel.'+key).children
                  if o.name.startswith(base.PREFIX+'.Tyre.'))
        nose=key in NOSES
        if key in CLOSE: tyre.cycles.motion_steps=FLEX_STEPS
        place(coll,tyre,'Valve',valves[nose])
        if not nose: place(coll,tyre,'Bead',seats)
        # Keep the assembly and its existing deformation intact.
        if nose not in casings:
            m=tyre.data.copy()
            m.name=NAME+('Twin' if nose else 'Main')+'.Section'
            rubber.unwrap(m)
            casings[nose]=m
        if not nose:
            wall=Wall(casings[False])
            place(coll,tyre,'Balance',balance_spot(kit,key,idx,wall),True)
            if key in INDEX:
                place(coll,tyre,'Index',index_mark(kit,key,idx,wall),True)
        if key in CLOSE:
            if mould is None: mould=locators(kit,wall)
            place(coll,tyre,'Locators',mould,True)
            place(coll,tyre,'Size',legends(kit,idx,wall),True)
            place(coll,tyre,'Grit',grit(kit,idx,wall),True)
            place(coll,tyre,'Sprues',rubber_stubs(kit,idx,wall),True)
            if 'close' not in casings:
                casings['close']=close_rubber(casings[nose])
            tyre.data=casings['close']
            web=place(coll,tyre,'Casting',dish)
            slot=web.material_slots[dish.materials.find(kit['face'].name)]
            slot.link='OBJECT'
            slot.material=alloy.cast_finish(kit['face'],idx,pack('HubWear.'+str(idx),maps))
            place(coll,tyre,'Bearing',hub)
            place(coll,tyre,'Plug',plug)
            place(coll,tyre,'Ties',ties(kit,idx))
            place(coll,tyre,'Insert',insert)
            place(coll,tyre,'Tab',locking_tab(kit,idx))
        else:
            tyre.data=casings[nose]
        if not nose:
            load.fit(tyre,flex[key[2]])
        tread=rubber.tread(tyre.data.materials[0],key,pack(key+'.Rubber',maps))
        rim=alloy.cast_finish(kit['face'],2,pack('HubWear.2',maps)) if key=='S.F.O' else kit['distant']
        for ix,mat in [(0,tread),(5,kit['letter']), (1,rim)]:
            slot=tyre.material_slots[ix]
            slot.link='OBJECT'
            slot.material=mat
