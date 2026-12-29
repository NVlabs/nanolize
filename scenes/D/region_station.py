"""001 · the engineer's starboard writing station. Metres in base coordinates.

The writing plane belongs to the shelf. Nothing projects through DESK_Z under
the chart. Keep the practical and its anti-glare vanes in the same local frame.
Geometry is batched by assembly. The injection lead and the straightedge
line settle with keyed deformations. OLD_CLIP and RULE_PIVOT locate the
small hardware behind the working rectangle.
The paper, hand, camera, global light and grade are independent.

For the insert, start with laminate(), writing_mask(), lamp() and louvres().
VANE_LENGTH, VANE_FOCUS and VANE_Y set the cutoff. The two graphite tests behind
the folded corner are the first two entries in GRAPHITE. Its paint, wear and
roughness data are stored in the scene and use the shelf's local coordinates.
"""
from math import sin, cos, pi, tau, radians, sqrt, exp, copysign, atan2, hypot
from random import Random
import bpy
from mathutils import Matrix, Vector
import base, shared, craft

PREFIX = 'STATION_'
SEED = 730630
LAMP_W, LAMP_H, LAMP_POWER = .130, .056, 1.6
LAMP_COLOR = (1., .61, .32)
LAMP_ROLL, LAMP_SPREAD = radians(-4), radians(119)
VANE_LENGTH, VANE_FOCUS = .068, .519
VANE_COLUMNS = 7
VANE_Y = (-.0045, .008, .018)
VANE_TIP = (-.0027, -.0002, -.0006)  # offset at open end of each horizontal vane
GAUGE_ROWS, ENGINES = 3, 4
SWITCH_PAIRS = 6
KNOB_ANGLES = (-.75,.036,-.56,1.33)
CAPTIVES, SHELF_SCREWS = 22, 8
LOOM_RUNS, LOOM_CLIPS = 2, 7
CLIP_OFFSETS = (.933,1.244,1.526)
TEST_CLIP_X = 1.605
BINDING_MASK_RES = (3072,192)
WEAR_SEED, BINDING_SEED = SEED+123, SEED+45
SPALL_FLAKES, TRANSFER_DABS = 13, 42
TAPE_SECTIONS = 80
TAPE_WRINKLES = ((.223,.00032,-.033),(.784,.00041,.075),
                 (.889,.00022,.028),(1.307,.00036,-.037))
SETTLE_KEYS = ((1,.77),(13,-.39),(27,.31),(41,-.20),(54,.092),
               (67,-.055),(81,.027),(102,0.))

X0, X1 = base.DESK_X
Y0, Y1 = base.DESK_Y
Z = base.DESK_Z
CX, CY = (X0+X1)*.5, (Y0+Y1)*.5
W, H = X1-X0, Y1-Y0
RX0, RX1 = base.RACK_X
RY = base.RACK_Y
UP, X, FRONT = Vector((0,0,1)), Vector((1,0,0)), Vector((0,-1,0))
ID = Matrix.Identity(3)
FACE = Matrix.Rotation(pi/2, 3, 'X')    # local xy on the rack, +z into cabin
AXLE = Matrix.Rotation(pi/2, 3, 'Y')


PLATES = ((.018,.318),(.327,.721),(.730,1.065),(1.074,1.519))
GAUGE_PITCH = .083
DIAL_ROW_Z = (.14,.237,.334)
CLUSTER = RX0+.524
PANEL_Y = RY-.0085
DIAL_Y = PANEL_Y-.004
PATCH_X = 1.417
INSCRIPTIONS = (
    (.524,.397,'ENGINE'),(.524,.381,'N2  PERCENT'),
    (.524,.284,'JET PIPE TEMP'),(.524,.187,'L.P. FUEL PRESS'),
    (.894,.335,'G.T.S.'),(.906,.202,'SHUT-OFF SELECTOR'),
    (1.285,.335,'INTAKE SINE WAVE INJECTION'),(PATCH_X-.046,.188,'HOLD'))
N2 = (98,99,97,98)
ANGLES = ((.55,.61,.53,.65),(.28,.31,.35,.32),tuple(4.64*(n/120-.5) for n in N2))


# The pressure laminate has a polished centre, a print below the resin and
# discrete cut / rubbed marks on top. All distances in this section are mm
# from the centre of the working face. No raised geometry under the log.
MASK_RES = (3072,2688)
SCUFF_FAMILIES = (
    (-89,124, .18,  55, 4.0,11),   # sliding rule, rear of chart
    (-75,115,-.62,  20, 1.9, 6),
    (-97,108,2.21,  14, 3.0, 5),
    ( 13,-132,-.42,  71, 7.1, 7),   # ferrule / cuff contact
    (-21,-144,.85,  33, 4.1, 8),
    (134,-77,1.11,  94,17.0,17),
    (162,-228,.14, 113,11.4,19),
    (-274,87,.73,  111,17.7,18),
    (-155,-201,-.47,66,11.0, 9),
    (77,199,-.38,  107,21.0,11))
GRAPHITE = ( # x, y, length, angle, bow, half-width, remaining pigment
    (-120,104.9,14.8,.121,.29,.249,.371), (-114.2,106.23,5.9,.238,-.082,.189,.442),
    (-33.1,-110.25,8.4,-1.37,.21,.17,.32), (-25.,86.2,9.7,-.77,-.32,.207,.35))
PITS = ((-81.72,106.91,.47),(-79.1,105.7,.779),(-74.87,99.1,.594))
RUBS = ((.117,.035),(.348,.091),(.526,.047))  # position from X0 and length, in metres


# ---- Geometry helpers ----------------------------------------------------

def _placed(c, m, p):
    return Vector(c) + m @ Vector(p)


def _outline(w,h,r,n):
    """CCW round rectangle in XY, same order for joining profile stations."""
    for k, (i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        if not n:
            yield i*w*.5,j*h*.5
        else:
            for a in range(n+1):
                t=(k+a/n)*pi/2
                yield i*(w*.5-r)+r*cos(t), j*(h*.5-r)+r*sin(t)


class Batch:
    """One transform, multiple joined solids. All bevels are actual geometry."""
    def __init__(self, name, origin=(0,0,0), basis=ID):
        self.name = PREFIX+name
        self.v, self.f, self.m, self.smooth = [], [], [], []
        self.origin, self.basis = Vector(origin), basis

    def face(self, ids, mat, smooth=False):
        self.f.append(tuple(ids))
        self.m.append(mat)
        self.smooth.append(smooth)

    def loft(self, loops, mat, *, caps=True, close=False, smooth=True, wrap=True):
        # Each loop is ccw from its positive end. A closed profile can have
        # a different finish on each successive strip.
        i=len(self.v)
        n=len(loops[0])
        for loop in loops:
            self.v.extend(loop)
        if caps:
            self.face(reversed(range(i,i+n)), mat[0] if isinstance(mat,list) else mat)
        for k in range(len(loops)-1+int(close)):
            a=i+k*n
            b=i+((k+1)%len(loops))*n
            m=mat[k] if isinstance(mat,list) else mat
            sm=smooth[k] if isinstance(smooth,list) else smooth
            for j in range(n if wrap else n-1):
                q=(j+1)%n
                self.face((a+j,a+q,b+q,b+j),m,sm)
        if caps:
            k=i+len(loops)*n
            self.face(range(k-n,k),mat[-1] if isinstance(mat,list) else mat)

    def box(self,c,size,mat,r=0,e=0,M=ID,n=3):
        """Formed panel. r is plan radius, e is the edge break."""
        w,h,d=size
        e=min(e,.49*min(size))
        r=min(max(r,e*1.05),.499*min(w,h))
        if not r: n=0
        profile=[(0,-d/2),(0,d/2)]
        if e:
            profile=[(e,-d/2),(.293*e,-d/2+.293*e),(0,-d/2+e),
                     (0,d/2-e),(.293*e,d/2-.293*e),(e,d/2)]
        loops=[[_placed(c,M,(x,y,z)) for x,y in _outline(w-2*a,h-2*a,r-a,n)]
               for a,z in profile]
        self.loft(loops,mat,smooth=bool(r))

    def turn(self,c,profile,mat,M=ID,n=24,ring=False,smooth=True):
        circle=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
        loops=[[_placed(c,M,(r*x,r*y,z)) for x,y in circle] for r,z in profile]
        self.loft(loops,mat,caps=not ring,close=ring,smooth=smooth)

    def disc(self,c,r,d,mat,M=ID,n=24,e=0):
        e=min(e,.45*d,.45*r)
        pr=[(r,-d/2),(r,d/2)]
        if e:
            pr=[(r-e,-d/2),(r,-d/2+e),(r,d/2-e),(r-e,d/2)]
        self.turn(c,pr,mat,M,n)

    def rod(self,a,b,r,mat,n=16,e=0):
        a,b=Vector(a),Vector(b)
        self.disc((a+b)*.5,r,(b-a).length,mat,(b-a).to_track_quat('Z','Y').to_matrix(),n,e)

    def tube(self,pts,r,mat,n=12):
        pts=list(map(Vector,pts))
        rings=[]
        normal=None
        for k,p in enumerate(pts):
            v=(pts[min(k+1,len(pts)-1)]-pts[max(k-1,0)]).normalized()
            if normal is None:
                normal=v.orthogonal()
            normal=(normal-v*normal.dot(v)).normalized()
            other=v.cross(normal)
            rings.append([p+r*(cos(tau*i/n)*normal+sin(tau*i/n)*other) for i in range(n)])
        self.loft(rings,mat)

    def make(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        keys=list(dict.fromkeys(self.m))
        for key in keys: me.materials.append(MATS[key])
        for f,key,sm in zip(me.polygons,self.m,self.smooth):
            f.material_index=keys.index(key)
            f.use_smooth=sm
        me.update()
        ob=bpy.data.objects.new(self.name, me)
        COL.objects.link(ob)
        ob.location=self.origin
        ob.rotation_euler=self.basis.to_euler()
        return ob


def _surface(key,rgb,rough,metal=0,grain=0):
    m=bpy.data.materials.new(PREFIX+key)
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if grain:
        craft.vary(m,hue=.006,value=.074,rough=.073 if metal else .118,scale=grain,seed=SEED%83)
    MATS[key]=m
    return m


def materials():
    for key in ('rack','loom','testlead','rubber','alloy','steel','well','gasket','dark','scorch'):
        MATS[key]=shared.finish(key,prefix=PREFIX+'Airframe')
    _surface('Putty',(.207,.215,.196),.56)
    _surface('Binding',(.020,.019,.018),.44,0,33)
    _surface('Milled',(.104,.118,.123),.38,.58,39)
    _surface('Clip_crown',(.127,.138,.142),.269,.64,64)
    _surface('Side',(.047,.056,.064),.51,.22,8)
    _surface('Face',(.009,.010,.013),.63)
    _surface('Webbing',(.021,.022,.021),.78,0,40)
    _surface('Vinyl',(.015,.020,.027),.52,0,16)
    _surface('Burnish',(.335,.292,.207),.27,.79,47)
    _surface('Phenolic',(.013,.012,.012),.35,0,64)
    _surface('Lacquer',(.189,.201,.214),.46,.2,27)
    _surface('Graduations',(.54,.507,.423),.48)
    craft.vary(MATS['rack'],hue=.004,value=.054,rough=.083,scale=12.,seed=14)
    _surface('Stamp',(.402,.401,.364),.53)
    _surface('Safe_range',(.118,.229,.146),.48)
    _surface('Meter_card',(.367,.338,.273),.64)
    _surface('Flag',(.289,.038,.012),.4)
    _surface('Old_nylon',(.33,.276,.175),.54)
    _surface('Shade',(.065,.055,.044),.45,.42,26)
    _surface('Opal',(.61,.494,.317),.37)
    rail_paint()


def rail_paint():
    # Isolated nicks through dark paint on the exposed tubular handles.
    mat=_surface('Handle',(.016,.018,.022),.39,.16,53)
    nt=mat.node_tree
    p=craft.principled(mat)
    islands=craft._noise(nt,177.,2.6,seed=11).outputs[0]
    through=craft._math(nt,'SUBTRACT',islands,.702)
    chip=craft._math(nt,'MULTIPLY',through,17.,clamp=True)
    paint=p.inputs['Base Color'].links[0].from_socket
    nt.links.new(craft._mix_color(nt,chip,paint,(.145,.144,.126)),p.inputs['Base Color'])
    exposed=craft._math(nt,'MULTIPLY',chip,.68)
    nt.links.new(craft._math(nt,'ADD',exposed,.16),p.inputs['Metallic'])


def shelf():
    b=Batch('Leaf',(CX,CY,Z))
    b.box((0,0,-.017),(W-.008,H-.008,.029),'Side',.025,.0015,n=12)
    b.box((0,0,-.0015),(W-.012,H-.012,.003),'Putty',.023,.00048,n=12)
    b.make()
    # One continuous dark extruded bumper, feathered over the edge of the core.
    b=Batch('Edge_binding',(CX,CY,Z))
    profile=[(.0065,-.032),(.003,-.032),(.001,-.0311),(.00015,-.0296),
             (.00024,-.024),(0,-.016),(.00008,-.009),(.0006,-.004),(.0019,-.0017),
             (.0035,-.00065),(.0056,-.0004),(.0064,-.00085),(.0064,-.0035)]
    b.loft([[(x,y,h) for x,y in _outline(W-2*a,H-2*a,.029-a,14)] for a,h in profile],
           'Binding',caps=False,close=True)
    b.make()


def hinges():
    for k,x in enumerate((X0+.068,X1-.068)):
        b=Batch('Hinge_%d'%(k+1),(x,Y1,Z))
        # The knuckles alternate between the two leaves of the hinge.
        b.box((0,-.0065,-.071),(.079,.092,.0136),'Milled',.009,.0016,FACE)
        for j in (-1,0,1):
            c=(j*.021,-.016,-.035)
            b.disc(c,.009,.0203,'Milled' if j else 'steel',AXLE,32,.00065)
        b.disc((0,-.016,-.035),.0045,.070,'alloy',AXLE,24,.001)
        b.box((0,-.071,-.034),(.057,.12,.006),'Milled',.005,.0012)
        b.make()
        support(x,k)
    catch()


def support(x,k):
    b=Batch('Stay_%d'%(k+1),(x,Y1,Z))
    pts=[(0,-.028,-.361),(0,-.227,-.201),(0,-.410,-.048)]
    for j,(a,c) in enumerate(zip(pts,pts[1:])):
        a,c=Vector(a),Vector(c)
        u=(c-a).normalized()
        offset=X*(.0048 if j else -.0048)
        m=Matrix((u,X.cross(u),X)).transposed()
        mid=(a+c)*.5+offset
        d=(c-a).length
        b.box(mid,(d+.026,.026,.009),'Milled',.0129,.0013,m,8)
        # Narrow pressed web down the side of the link.
        for s in (-1,1):
            b.box(mid+s*.0046*X,(d-.049,.014,.0019),'Side',.0068,.00078,m,4)
    for j,p in enumerate(pts):
        w=.034 if j!=1 else .024
        b.disc(p,.0074,w,'steel',AXLE,24,.0006)
        for s in (-1,1):
            c=Vector(p)+s*w*.5*X
            b.disc(c,.0083,.0015,'Milled',AXLE,24,.00032)
            b.disc(c,.0043,.0027,'alloy',AXLE,24,.00058)
    # Two U clevises fix the ends to the rack and the underside of the shelf.
    b.box((0,-.004,-.36),(.048,.071,.0086),'Side',.006,.001,FACE)
    b.box((0,-.412,-.035),(.048,.072,.008),'Side',.005,.001)
    for s in (-1,1):
        b.box((s*.0125,-.022,-.361),(.026,.036,.005),'Side',.009,.0008,AXLE,4)
        b.box((s*.0125,-.410,-.048),(.024,.039,.005),'Side',.006,.0008,AXLE,4)
        for loc,M in (((0,-.0084,-.36+s*.026),FACE),
                     ((0,-.412+s*.026,-.039),FACE@FACE)):
            b.disc(loc,.0044,.0029,'steel',M,24,.00088)
    # Over-centre stop.
    b.box((0,-.226,-.211),(.026,.012,.014),'steel',.003,.001)
    b.make()


def catch():
    b=Batch('Stowage_catch',(X1-.059,Y0,Z-.0175))
    b.box((0,0,0),(.054,.022,.003),'Milled',.005,.0007,FACE)
    b.box((0,-.0017,0),(.032,.016,.0026),'well',.004,.0007,FACE)
    b.box((0,-.0034,0),(.025,.012,.0065),'Burnish',.003,.001,FACE)
    for s in (-1,1):
        b.disc((.021*s,-.0017,0),.0032,.0018,'steel',FACE,24,.0005)
        b.box((.0092*s,-.0064,0),(.004,.011,.0011),'scorch',.001,.00042,FACE)
    for i in range(-3,4):
        b.box((.00195*i,-.00678,0),(.001,.009,.00053),'Burnish',.0004,.0002,FACE)
    # A sliding tongue under the lip, and the receiver low on the rack.
    b.box((0,.012,-.0165),(.032,.036,.0038),'Milled',.003,.0008)
    b.box((0,.012,-.020),(.018,.018,.0061),'steel',.002,.001)
    # Rotate the tongue about the knuckle to locate the socket in stow.
    height=-.0175+.012-(H-.016)
    b.box((0,H-.008,height),(.045,.044,.017),'Side',.007,.001,FACE)
    b.box((0,H-.020,height),(.026,.022,.008),'Milled',.004,.001,FACE)
    b.box((0,H-.0236,height),(.021,.014,.002),'well',.002,.0005,FACE)
    for s in (-1,1):
        b.disc((s*.0157,H-.0166,height+s*.0142),.003,.0027,'steel',FACE,18,.00044)
    b.make()


def rack():
    # Rolled crown follows the sidewall. Port carries only a shallow return.
    for sign,tag in ((1,'Starboard'),(-1,'Port')):
        b=Batch(tag+'_frame')
        path=[]
        for k in range(11):
            x=RX0+(RX1-RX0)*k/10
            section=[]
            for z in (base.FLOOR,-.42,0.,.44,.565,.713):
                inside=RY-max(0,z-.44)*.665 if sign>0 else base.wall_y(x,z)-.077
                section.append((x,sign*inside,z))
            for z in (.713,.565,.44,0.,-.42,base.FLOOR):
                section.append((x,sign*min(base.wall_y(x,z)+.001,1.224),z))
            path.append(section[::-1] if sign>0 else section)
        b.loft(path,'Side',smooth=False)
        b.make()
    b=Batch('Rack_rails')
    for z in (.039,.431):
        b.box(((RX0+RX1)*.5,RY-.005,z),(RX1-RX0-.004,.017,.012),'Milled',.004,.0015,FACE)
    b.make()
    b=Batch('Instrument_panels')
    for xa,xb in PLATES:
        b.box((RX0+(xa+xb)/2,RY-.004,.235),(xb-xa,.363,.009),'rack',.012,.0017,FACE,6)
    b.make()


# ---- Engineer's seat -------------------------------------------------------

def cushion(b,w,h,d,back=False):
    """Soft pad with a rolled return. The seam and the stuffing have separate
    profiles. Origin is the reference point on its exposed broad face.
    """
    a=w*.5
    r=.048
    c=h*.5
    def gauss(v):
        return exp(-v*v)
    def relief(x,y):
        side=abs(x)
        if back:
            bulge=.013*gauss((y+.218)/.127)
            head=gauss((y-.266)/.081)
            channel=.0054*gauss((y-.145)/.009)
            base=bulge+.006*head-channel-.016*y
        else:
            base=.004*gauss((y-.17)/.042)
        base+=.008*gauss((side-.164)/.036)*gauss((y+.04)/(.225 if back else .145))
        # The welts sink toward the hip. Broad areas stay uncreased.
        seam=.119+.0012*sin(21*y)+.002*y
        base-=.0033*gauss((side-seam)/.005)
        base+=.0012*sin(66*x+3*y)*gauss((side-.14)/.036)
        u=x+.104
        base+=.0011*sin(220*y+sin(19*x))*gauss((y+c-.03+u*.34)/.043)*gauss(u/.055)
        return base
    datum=relief(0,0)
    def point(u,v,inset,z,blend):
        # Round only the corners, leaving the long stretches uninflated.
        x,y=u*(a-inset),v*(c-inset)
        radius=r-.42*inset
        ax,ay=abs(x)-a+inset+radius,abs(y)-c+inset+radius
        if ax>0 and ay>0:
            x+=copysign(1,x)*ax*(sqrt(1-.5*(ay/radius)**2)-1)
            y+=copysign(1,y)*ay*(sqrt(1-.5*(ax/radius)**2)-1)
        lift=relief(x,y)-datum
        if back:
            x*=1-.066*(.5+y/h)-.045/(1+exp(-(y-.19)*32))
        return Vector((x,y,z+lift*blend))

    # Denser rows at the seams than in the middle of each cushion.
    us=sorted(set([i/20 for i in range(-20,21)]+
                  [s*x/(a-.023) for s in (-1,1) for x in (.112,.117,.119,.121,.126)]))
    nv=56 if back else 32
    vs=[-1+2*j/nv for j in range(nv+1)]
    if back:
        vs=sorted(vs+[v/(c-.023) for v in (.138,.142,.145,.148,.154)])
    perimeter=([(u,-1) for u in us[:-1]]+[(1,v) for v in vs[:-1]]+
               [(u,1) for u in us[:0:-1]]+[(-1,v) for v in vs[:0:-1]])
    stations=[(.029,-d,0),(.016,-d+.001,0),(.006,-d+.006,.05),
              (.001,-d+.016,.08),(0,-.035,.25),(.0006,-.018,.58),
              (.0028,-.012,.67),(.006,-.007,.84),(.011,-.003,.95),
              (.018,-.0004,1),(.023,0,1)]
    rings=[[point(u,v,*s) for u,v in perimeter] for s in stations]
    base_ix=len(b.v)
    b.loft(rings,'Vinyl',caps=False)
    b.face(reversed(range(base_ix,base_ix+len(perimeter))),'Vinyl')
    rim={uv:i+len(b.v)-len(perimeter) for i,uv in enumerate(perimeter)}
    last=[]
    for v in vs:
        row=[]
        for u in us:
            if (u,v) in rim:
                row.append(rim[u,v])
            else:
                row.append(len(b.v))
                b.v.append(point(u,v,*stations[-1]))
        if last:
            for j in range(len(row)-1):
                b.face((last[j],last[j+1],row[j+1],row[j]),'Vinyl',True)
        last=row
    # Welt cord follows the turn at the shoulder.
    path=[point(u,v,.0001,-.0175,.59) for u,v in perimeter]
    b.tube(path+[path[0]],.00165,'Binding',8)


def seat_brackets(b):
    """Bent sections under the pan, returning into the back at both sides."""
    for s in (-1,1):
        x=.172*s
        bend=[(-.116,.2478,0)]
        for i in range(10):
            t=i*pi/18
            bend.append((-.235-.031*sin(t), .2788-.031*cos(t), t))
        bend.append((-.266,.327,pi/2))
        rings=[]
        for y,z,t in bend:
            normal=Vector((0,sin(t),cos(t)))
            rings.append([Vector((x,y,z))+X*dx+normal*dh
                          for dx,dh in _outline(.032,.018,.004,3)])
        b.loft(rings,'Side')
        for y in (-.139,-.184):
            b.disc((x,y,.2386),.009,.0017,'Milled',n=18,e=.00035)
            b.disc((x,y,.2348),.0068,.0064,'steel',n=6)


def seat():
    x,y,z=base.ENGINEER_SEAT
    b=Batch('Swivel',(x,y,base.FLOOR))
    b.box((0,0,.021),(.321,.355,.042),'Side',.023,.004)
    b.disc((0,0,.069),.125,.092,'Milled',ID,36,.005)
    b.disc((0,0,.153),.08,.148,'steel',ID,32,.004)
    b.disc((0,0,.235),.098,.080,'Milled',ID,32,.006)
    b.box((0,0,.278),(.403,.417,.044),'Side',.031,.008)
    seat_brackets(b)
    for t in range(8):
        phi=t*pi*.25+.18
        b.disc((.133*cos(phi),.133*sin(phi),.045),.007,.007,'Milled',n=6)
    # Release handle tucked under the seat, off the centreline.
    b.rod((.07,.013,.20),(.217,.077,.224),.009,'Milled')
    b.box((.208,.074,.225),(.065,.026,.025),'Phenolic',.009,.005,Matrix.Rotation(.4,3,'Z'))
    b.make()

    vinyl=MATS['Vinyl']
    nt=vinyl.node_tree
    grain=craft._noise(nt,1430.,3)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.46
    bump.inputs['Distance'].default_value=.00020
    nt.links.new(grain.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],craft.principled(vinyl).inputs['Normal'])

    b=Batch('Cushion',(x,y,z))
    cushion(b,.437,.442,.103)
    b.make()
    b=Batch('Backrest',(x,y-.176,z+.321),Matrix((-X,UP,-FRONT)).transposed())
    b.box((0,0,-.076),(.399,.774,.036),'Side',.053,.014,n=9)
    cushion(b,.431,.785,.069,back=True)
    for s in (-1,1):
        b.box((s*.172,-.262,-.090),(.036,.306,.023),'Side',.013,.005)
        b.disc((s*.172,-.376,-.102),.021,.009,'Milled',n=24,e=.0015)
        screw(b,(s*.172,-.376,-.1065),.0062,.965*s,FACE@FACE,'steel',segments=16)
    b.make()


def lamp_frame():
    direction=base.NOTE-base.DESK_LAMP
    return direction.to_track_quat('-Z','Y').to_matrix() @ Matrix.Rotation(LAMP_ROLL,3,'Z')


def lamp_finishes():
    # Pale hot glass inside the shade. Only the assigned area illuminates the set.
    opal=MATS['Opal']
    opal.name=PREFIX+'EMIT_Opal'
    opal.cycles.emission_sampling='NONE'
    nt=opal.node_tree
    p=craft.principled(opal)
    lightpath=nt.nodes.new('ShaderNodeLightPath')
    lightpath.location=(-680,-220)
    view=nt.nodes.new('ShaderNodeMath')
    view.operation='MAXIMUM'
    view.location=(-435,-218)
    for i,kind in enumerate(('Is Camera Ray','Is Glossy Ray')):
        nt.links.new(lightpath.outputs[kind],view.inputs[i])
    p.inputs['Emission Color'].default_value=(2.9,1.35,.51,1)
    nt.links.new(view.outputs[0],p.inputs['Emission Strength'])
    # Browning of enamel nearest the socket, strongest behind the louvres.
    nt=MATS['Shade'].node_tree
    p=craft.principled(MATS['Shade'])
    co=nt.nodes.new('ShaderNodeTexCoord')
    co.location=(-1190,-310)
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location=(-957,-310)
    nt.links.new(co.outputs['Object'],sep.inputs[0])
    fade=nt.nodes.new('ShaderNodeMapRange')
    fade.location=(-735,-310)
    fade.inputs['From Min'].default_value=-.05
    fade.inputs['From Max'].default_value=.012
    nt.links.new(sep.outputs['Z'],fade.inputs[0])
    alloy=p.inputs['Base Color'].links[0].from_socket
    heat=nt.nodes.new('ShaderNodeMixRGB')
    heat.location=(-410,-310)
    heat.inputs[2].default_value=(.12,.073,.043,1)
    nt.links.new(fade.outputs[0],heat.inputs[0])
    nt.links.new(alloy,heat.inputs[1])
    nt.links.new(heat.outputs[0],p.inputs['Base Color'])


def louvres(b):
    """Rolled housing, crossed vanes and shade. The wider slot favours
    the turning upper corner. Changing depth changes the pool on the fold.
    """
    d=VANE_LENGTH
    for s in (-1,1):
        b.box((s*.0666,0,-d*.5),(.0028,.061,d+.005),'Shade',.0008,.00032)
        b.box((0,s*.02934,-d*.5),(.131,.00245,d+.006),'Shade',.0009,.00036)
        # Thin rolled safety edges and a pair of peened heads on each cheek.
        b.rod((-.066,s*.0296,-d-.0027),(.066,s*.0296,-d-.0027),.00126,'scorch',14,.00025)
        for v in (-.023,.023):
            b.disc((s*.068,v,-.004),.00245,.0013,'steel',AXLE,18,.0003)
    # A wider slit towards the rack admits light to the rising paper curl.
    for v,dy in zip(VANE_Y,VANE_TIP):
        incline=Matrix.Rotation(atan2(dy,d),3,'X')
        b.box((0,v+dy*.5,-d*.5),(.132,.00069,hypot(d,dy)+.0012),
              'dark',.00023,.00017,M=incline,n=2)
    # The cross blades toe in towards a point just past the writing surface.
    # A pencil over the note sees the whole width of the opal diffuser.
    for i in range(1,VANE_COLUMNS):
        x=LAMP_W*(i/VANE_COLUMNS-.5)
        dx=-x*d/VANE_FOCUS
        incline=Matrix.Rotation(-atan2(dx,d),3,'Y')
        b.box((x+dx*.5,0,-d*.5),(.00074,.057,hypot(dx,d)+.0008),
              'dark',.00023,.00017,M=incline,n=2)


def lamp():
    """The task pool falls from above the far left corner of the folded chart."""
    pos=base.DESK_LAMP
    M=lamp_frame()
    lamp_finishes()
    b=Batch('Reading_hood',pos,M)
    b.box((0,0,.0101),(.144,.067,.017),'Shade',.008,.003)
    b.box((0,0,.003),(.141,.065,.0026),'Milled',.007,.0006)
    b.box((0,0,.0028),(.132,.057,.004),'Opal',.005,.0008)
    louvres(b)
    b.make()
    b=Batch('Lamp_socket')
    anchor=Vector((pos.x-.060,RY-.014,pos.z-.043))
    b.box(anchor,(.052,.071,.022),'Milled',.006,.001,FACE)
    neck=_placed(pos,M,(.036,0,.019))
    b.rod(anchor,neck,.009,'steel',24,.001)
    b.disc(neck,.014,.027,'Milled',M@AXLE,28,.0007)
    b.disc(anchor+FRONT*.011,.0162,.007,'Side',FACE,28,.0006)
    for s in (-1,1):
        b.disc(anchor+FRONT*.011+UP*.028*s,.0031,.0028,'alloy',FACE,16,.00065)
    b.make()
    name=PREFIX+'LAMP_log'
    d=bpy.data.lights.new(name,'AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y=LAMP_W,LAMP_H
    d.energy,d.color=LAMP_POWER,LAMP_COLOR
    d.spread=LAMP_SPREAD
    d.cycles.max_bounces=1
    ob=bpy.data.objects.new(name,d)
    COL.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=M.to_euler()


# ---- Removable instruments -------------------------------------------------

def screw(b,c,r,theta,M=ID,mat='steel',depth=0,segments=24):
    """A shallow countersink, visible ferrule, two cheeks and actual slot."""
    F=M@Matrix.Rotation(theta,3,'Z')
    c=Vector(c)
    b.turn(c,[(r*1.205,-r*.09),(r*1.18,r*.11),(r*1.03,r*.13),
              (r*.94,.012*r)],'well',F,segments,True)
    c+=F@Vector((0,0,depth))
    b.disc(c,r,.22*r,'dark',F,segments)
    for side in (-1,1):
        loops=[]
        for size,h in ((.99,.045),(.995,.235),(.86,.344)):
            row=[]
            for j in range(segments//2):
                t=.131+(pi-.262)*j/(segments//2-1)
                row.append(c+F@Vector((side*r*size*cos(t),side*r*size*sin(t),h*r)))
            loops.append(row)
        b.loft(loops,mat,smooth=True)


def fittings():
    rng=Random(SEED+3)
    b=Batch('Captive_quarter_turns')
    screws=[(RX0+dx,PANEL_Y,z) for xa,xb in PLATES for dx in (xa+.014,xb-.014)
            for z in (.068,.402)]
    for z in DIAL_ROW_Z:
        for side in (-1,1):
            screws.append((CLUSTER+side*.173,DIAL_Y,z))
    assert len(screws)==CAPTIVES
    for i,c in enumerate(screws):
        screw(b,c,.0052,rng.uniform(-pi,pi),FACE,'alloy' if i==9 else 'Milled')
    b.make()

    b=Batch('Leaf_fastenings')
    locs=[]
    for x in (X0+.068,X1-.068):
        for side in (-1,1):
            locs.extend([((x+.019*side,Y1-.112,Z-.037),FACE@FACE),
                         ((x+.029*side,RY-.0135,Z-.100),FACE)])
    assert len(locs)==SHELF_SCREWS
    for j,(loc,m) in enumerate(locs):
        # An older countersink cut deep and a replacement head standing proud.
        screw(b,loc,.0041,rng.uniform(-pi,pi),m,'alloy' if j in (2,6) else 'steel',
              {2:.00039,5:-.00054}.get(j,0),24)
    b.make()


def glass(key,rough,reflection):
    m=bpy.data.materials.new(PREFIX+key)
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.remove(craft.principled(m))
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=reflection
    through=nt.nodes.new('ShaderNodeBsdfTransparent')
    through.inputs['Color'].default_value=(.94,.955,.964,1)
    gl=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    gl.inputs['Roughness'].default_value=rough
    nt.links.new(through.outputs[0],mix.inputs[1])
    nt.links.new(gl.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    MATS[key]=m


# Single-weight rounded instrument numerals, in eighths of a cap height.
NUMERALS={
    '0': ((2,0),(4,0),(5,1.3),(5,6.7),(4,8),(2,8),(.9,6.7),(.9,1.3)),
    '1': ((1,6.6),(3.3,8),(3.3,0)),
    '2': ((.85,6.3),(1.3,7.4),(2.2,8),(3.8,8),(5,7),(5,5.4),(.8,0),(5.1,0)),
    '3': ((.68,7.6),(5,7.6),(2.4,4),(4,4),(5,3.1),(5,1.2),(4,0),(2,0),(.7,1.1)),
    '4': ((4.4,0),(4.4,8),(.44,2.5),(5.8,2.5)),
    '5': ((5.2,8),(1.2,8),(.85,4.4),(3.9,4.4),(5,3.1),(5,1.2),(4,0),(2,0),(.7,1.1)),
    '6': ((4.6,8),(1.2,4.1),(.8,2), (1.9,0),(4,0),(5.1,1.5),(5.1,3.3),(4.1,4.35),(1.2,4.1)),
    '7': ((.8,8),(5.2,8),(1.9,0)),
    '8': ((3,4),(.95,5.45),(.95,7),(2,8),(4,8),(5,7),(5,5.45),
          (3,4),(.7,2.7),(.7,1.1),(2,0),(4,0),(5.3,1.1),(5.3,2.7),(3,4)),
    '9': ((1.4,0),(4.8,4),(5.2,6),(4.1,8),(2,8),(.9,6.5),(.9,4.7),(1.9,3.65),(4.8,4))}


def numerals(b,loc,text,h,ink='Graduations',stroke=1.03):
    """Tiny flat ink strips, joined into the corresponding dial mesh."""
    text=str(text)
    for i,digit in enumerate(text):
        points=NUMERALS[digit]
        center=Vector(loc)+X*((i-(len(text)-1)/2)*h*.8125)
        loops=[]
        pts=[Vector(((x-3)*.84,y-4,0)) for x,y in points]
        ring=digit=='0'
        for j,point in enumerate(pts):
            prev=(point-pts[j-1 if ring else max(j-1,0)]).normalized()
            nxt=(pts[(j+1)%len(pts) if ring else min(j+1,len(pts)-1)]-point).normalized()
            t=(prev+nxt).normalized()
            miter=min(1.76,1/max(.25,abs(t.dot(prev if j else nxt))))
            offset=t.cross(UP)*(.5*stroke*miter)
            loops.append([center+h/8*(point+s*offset) for s in (-1,1)])
        b.loft(loops,ink,smooth=False,caps=False,wrap=False,close=ring)


def arc(b,c,r,a0,a1,w,material,n):
    loops=[]
    for j in range(n+1):
        t=a0+(a1-a0)*j/n
        loops.append([Vector(c)+Vector((sin(t),cos(t),0))*(r+s*w/2) for s in (1,-1)])
    b.loft(loops,material,smooth=False,caps=False,wrap=False)


def face_details(b,p,scale,row,col):
    # PSI, hundreds of degrees C, percent. A slightly misaligned last drum.
    values=(range(0,61,10),range(2,11),range(0,121,20))[row]
    for k,num in enumerate(values):
        a=-2.32+4.64*k/(len(values)-1)
        numerals(b,p(.0159*sin(a),.0159*cos(a),.00384),num,.0026*scale)
    if row==2:
        for j,d in enumerate('%03d'%N2[col]):
            offset=(.00013*sin(col+2*j)) if j else 0.
            numerals(b,p((j-1)*.0048,.009+offset,.00435),d,.00368*scale,stroke=1.31)
    arc(b,p(0,0,.00384),.0242*scale,(1.98,1.71,1.61)[row],2.346,
        .00117*scale,'Flag',11)
    arc(b,p(0,0,.00384),.0241*scale,(-.16,-.35,1.25)[row],(.81,.58,1.53)[row],
        .00068*scale,'Safe_range',14)
    # The little shield beneath the pivot and the individual engine index.
    b.box(p(0,-.0107,.00393),(.009,.006,.00022),'Side')
    numerals(b,p(0,-.0107,.00408),col+1,.00358,stroke=1.22)
    for s in (-1,1):
        b.box(p(.007*s,-.012,.00389),(.0022,.00034,.00011),'Graduations')


def meter():
    """Moving-coil meter alongside the intake injection patch socket."""
    b=Batch('Injection_meter',(RX0+1.206,PANEL_Y,.222),FACE)
    b.box((0,0,.002),(.169,.19,.005),'Lacquer',.009,.0014)
    b.box((0,.004,.011),(.126,.111,.018),'Phenolic',.012,.002)
    b.box((0,.004,.020),(.113,.096,.003),'Side',.007,.00067)
    b.box((0,.004,.022),(.107,.090,.002),'Meter_card',.006,.0007)
    pivot=Vector((0,-.041,.02314))
    arc(b,pivot,.073,-.72,.72,.00038,'Face',36)
    arc(b,pivot,.073,.517,.72,.0028,'Flag',8)
    for j in range(41):
        a=.036*(j-20)
        y=.068 if j%5==0 else .071
        b.box(pivot+Vector((y*sin(a),y*cos(a),.00012)),(.00082 if j%5==0 else .00043,
              .009 if j%5==0 else .004,.00016),'Face',M=Matrix.Rotation(-a,3,'Z'))
        if j%10==0:
            numerals(b,pivot+Vector((.057*sin(a),.057*cos(a),0)),abs(j-20)//5,.0042,'Face')
    b.box((.00092,-.005,.025),(.0012,.079,.0007),'Face',M=Matrix.Rotation(-.024,3,'Z'))
    i=len(b.v)
    b.v.extend((x,y+.004,.027) for x,y in _outline(.108,.091,.006,4))
    b.face(range(i,len(b.v)),'Glass')
    b.turn((0,-.038,.017),[(.022,.0),(.023,.013),(.020,.017),(.017,.018)],
           'Phenolic',n=40)
    screw(b,(0,-.038,.035),.005,.42,mat='steel',segments=16)
    b.make()


def patch_plate():
    b=Batch('Injection_patch',(RX0+PATCH_X,PANEL_Y,0),FACE)
    b.box((0,.262,.002),(.078,.078,.005),'Side',.007,.00065)
    for i in (-1,1):
        for j in (-1,1):
            b.disc((i*.031,.262+j*.031,.005),.0047,.0022,'Milled',n=16,e=.0006)
    b.turn((0,.262,.004),[(.028,0),(.030,.003),(.029,.005),(.021,.006),(.019,0)],
           'Milled',n=36,ring=True)
    # Ribbed boot and ferrule at the test point.
    b.turn((0,.262,.008),[(.016,0),(.017,.006),(.0137,.014),(.011,.019)],
           'rubber',n=32)
    for i in range(4):
        b.disc((0,.262,.015+i*.0031),.017-i*.0013,.0017,'well',n=24,e=.00042)
    # Guarded hold button to the left of the installed lead.
    b.box((-.046,.147,.002),(.056,.059,.005),'Milled',.004,.001)
    b.disc((-.046,.147,.006),.016,.008,'Phenolic',n=24,e=.00075)
    b.disc((-.046,.147,.012),.012,.009,'Lacquer',n=20,e=.00135)
    for i in (-1,1):
        x=-.046+i*.022
        b.rod((x,.124,.003),(x,.124,.025),.0036,'steel')
        b.rod((x,.170,.003),(x,.170,.025),.0036,'steel')
        b.rod((x,.121,.025),(x,.173,.025),.0036,'steel',e=.00085)
    b.make()


def gauge(b,x,y,row,column):
    # Coordinates in the plane of the instrument carrier.
    c=Vector((x,y,0))
    size=(.026,.029,.028)[row]
    scale=size/.028
    def p(u,v,h): return c+Vector((u*scale,v*scale,h))
    if row!=2:
        b.box(p(0,0,.0013),(.071,.068,.0038),'Milled' if row else 'Side',
              .005,.00065,n=2)
        for i in (-1,1):
            for j in (-1,1):
                screw(b,c+Vector((i*.030,j*.028,.00315)),.0029,
                      3*sin(8.5*x+2*i+5*j+row),mat='steel',segments=12)
    else:
        b.disc(p(0,0,.0015),size+.0036,.0035,'well',n=36,e=.0004)
    # Rolled black surround on the recessed seat.
    b.turn(c,[(size+.003,.002),(size+.003,.008),(size+.0026,.009),
              (size+.001,.0096),(size,.0096),(size-.0006,.009),
              (size-.0006,.0054),(size-.001,.003)],
           ['Phenolic','Milled','Phenolic','Phenolic','Milled','well','well','well'],
           n=36,ring=True)
    b.disc(p(0,0,.0034),size,.0008,'Face',n=36)
    # Engraved fan. The short ticks are paint on the dial card.
    def fan(t,d,h=.00383):
        return p(sin(t)*d,cos(t)*d,h)
    divisions=(30,40,30)[row]
    for k in range(divisions+1):
        a=-2.32+k*4.64/divisions
        w,rad=(.021,.0187) if k%5==0 else (.011,.02145)
        i=len(b.v)
        b.v.extend((fan(a-w,rad),fan(a+w,rad),
                    fan(a+w,.0234),fan(a-w,.0234)))
        b.face((i,i+1,i+2,i+3),'Flag' if k>divisions-4 else 'Graduations')
    face_details(b,p,scale,row,column)
    # Hub, counterweight and fine painted aluminium needle.
    t=ANGLES[row][column]
    tip=fan(t,.0212,.00565)
    heel=fan(t,-.006,.00565)
    u=Vector((cos(t),-sin(t),0))
    needle=(heel-.0011*u,heel+.0011*u,tip+.00028*u,tip-.00028*u)
    b.loft([[pt+UP*offset for pt in needle] for offset in (-.00022,0)],
           'Graduations',smooth=False)
    b.disc(p(0,0,.00443),.00166,.00174,'steel',n=12)
    b.disc(p(0,0,.0055),.0037,.0011,'Phenolic',n=16,e=.0003)
    b.disc(p(0,0,.0061),.00165,.0003,'Milled',n=12)
    if row==2:
        b.box(p(0,.009,.00397),(.016,.0064,.00041),'Milled')
        for j in range(3):
            b.box(p((j-1)*.0048,.009,.0042),(.0044,.005,.00025),'Face')
    i=len(b.v)
    for j in range(36):
        t=tau*j/36
        b.v.append(c+Vector((size*cos(t),size*sin(t),.0081)))
    b.face(range(i,i+36),'Hazed' if (row,column)==(1,2) else 'Glass')


def gauges():
    glass('Glass',.055,.086)
    glass('Hazed',.214,.161)
    meter()
    patch_plate()
    assert len(DIAL_ROW_Z)==GAUGE_ROWS and len(N2)==ENGINES
    for row,z in enumerate(DIAL_ROW_Z):
        b=Batch('Engine_row_%d'%(row+1),(CLUSTER,DIAL_Y,z),FACE)
        b.box((0,0,-.002),(.366,.078,.0042),'Lacquer',.009,.0008,n=5)
        for col in range(ENGINES):
            gauge(b,(col-(ENGINES-1)*.5)*GAUGE_PITCH,0,row,col)
        b.make()


def label(name,loc,text,size,mat='Graduations'):
    c=bpy.data.curves.new(PREFIX+name,'FONT')
    c.body=text
    c.size=size
    c.align_x=c.align_y='CENTER'
    c.space_character=1.08
    c.resolution_u=2
    c.materials.append(MATS[mat])
    o=bpy.data.objects.new(c.name,c)
    COL.objects.link(o)
    o.location=loc
    o.rotation_euler=FACE.to_euler()
    return o


def labels():
    b=Batch('Engraved_plates')
    for i,(dx,z,title) in enumerate(INSCRIPTIONS):
        size=.010 if i in (0,4) else .0078
        w=.011+len(title)*size*.676
        y=PANEL_Y-.001
        b.box((RX0+dx,y,z),(w,size+.004,.0022),'well',.0028,.00042,FACE,n=2)
        label('Legend_%02d'%i,(RX0+dx,y-.00114,z),title,size)
    b.make()


def return_rails():
    """Quiet rail and breaker tray returns against the curving liner."""
    b=Batch('Port_return_trim')
    def port_at(x,z,stand=.0):
        # interpolate the broad backing facets rather than the circular wall
        levels=(base.FLOOR,-.42,0.,.44,.565,.713)
        a,c=next((a,c) for a,c in zip(levels,levels[1:]) if a<=z<=c)
        station=(x-RX0)*10/(RX1-RX0)
        k=min(9,max(0,int(station)))
        w=station-k
        def sample(z):
            u,v=(RX0+(RX1-RX0)*j/10 for j in (k,k+1))
            return (1-w)*base.wall_y(u,z)+w*base.wall_y(v,z)
        return Vector((x,.077-((c-z)*sample(a)+(z-a)*sample(c))/(c-a)+stand,z))
    for level in (-.374,-.097,.017,.226,.428):
        # Extruded channels with the lower edge folded back under.
        path=[]
        for j in range(11):
            x=RX0+(RX1-RX0)*j/10
            path.append([port_at(x,level+dz,dep) for dep,dz in (
                (-.001,-.009),(.013,-.009),(.019,-.007),(.021,-.004),(.021,.003),
                (.019,.007),(.014,.009),(-.001,.009))])
        b.loft(path,'Milled')
    for u,v in ((.014,.493),(.502,1.040),(1.049,1.670)):
        for z1,z2 in ((-.354,-.113),(.034,.208),(.246,.41)):
            path=[]
            for i in range(5):
                x=RX0+u+(v-u)*i/4
                path.append([port_at(x,z,d) for d,z in ((-.002,z1),(.006,z1),(.008,z1+.003),
                        (.008,z2-.003),(.006,z2),(-.002,z2))])
            b.loft(path,'well' if z1<0 else 'Side',smooth=False)
            for side in (u+.023,v-.023):
                p=port_at(RX0+side,z2-.036,.006)
                q=port_at(RX0+side,z1+.036,.006)
                b.tube(spline((p,p+Vector((0,.025,-.012)),q+Vector((0,.025,.012)),q),4),
                       .005,'Handle',10)
    b.make()
    b=Batch('Canted_closure')
    M=Matrix.Rotation(.586,3,'X')@FACE
    for j,(u,v) in enumerate(((.013,.718),(.728,1.062),(1.071,1.668))):
        p=Vector((RX0+(u+v)/2,RY-.665*.133,.573))
        b.box(p+M@(UP*.002),(v-u,.304,.006),'Side',.014,.001,M,3)
        for side in (-1,1):
            b.box(p+M@Vector((0,.138*side,.005)),(v-u-.022,.006,.004),
                  'Milled',.002,.0008,M,2)
    b.make()


def plate_marks():
    """Dull silkscreen partitions, panel pins and indexing dashes."""
    b=Batch('Enamel_rules',(RX0,PANEL_Y,0),FACE)
    for x,z,w,h in ((.341,.236,.0024,.320),(.709,.236,.0024,.320),
                    (.894,.236,.269,.0025),(1.297,.315,.326,.0024),
                    (1.467,.222,.0024,.188)):
        b.box((x,z,.000115),(w,h,.00027),'Stamp')
    for i,(dx,z,title) in enumerate(INSCRIPTIONS):
        size=.010 if i in (0,4) else .0078
        w=.011+len(title)*size*.676
        for s in (-1,1):
            b.disc((dx+s*(w*.5-.0033),z,.00212),.00128,.00054,'steel',n=12,e=.00016)
    for j in range(ENGINES):
        for t in (-.0285,.0285):
            x=.524+(j-1.5)*GAUGE_PITCH
            for side in (-1,1):
                p=(x+side*.034,DIAL_ROW_Z[2]+t,.00408)
                screw(b,p,.00285,sin(x*7+t*18+side*2.6),mat='Milled',segments=12)
    b.make()


def switches():
    b=Batch('Selector_keys',(RX0,PANEL_Y,0),FACE)
    for k in range(SWITCH_PAIRS):
        u=.783+.111*(k%3)
        v=.286 if k<3 else .151
        b.box((u,v,.001),(.091,.052,.0027),'Lacquer',.004,.00068,ID,2)
        b.box((u,v,.00239),(.0006,.033,.00013),'Stamp')
        for s in (-1,1):
            b.disc((u+.039*s,v+.018*s,.00267),.0026,.0014,'steel',n=12,e=.0003)
        for j in (-1,1):
            x=u+j*.020
            b.disc((x,v,.0038),.012,.003,'dark',n=24)
            b.disc((x,v,.0065),.009,.0035,'steel',n=6)
            b.disc((x,v,.0089),.0057,.0021,'Phenolic',n=16,e=.00032)
            numerals(b,(x,v+.018,.0024),1,.005,'Stamp')
            numerals(b,(x,v-.018,.0024),0,.005,'Stamp')
            tilt=-.42 if (k,j) not in ((0,-1),(4,1),(5,1)) else .49
            M=Matrix.Rotation(tilt,3,'X')
            p=Vector((x,v,.007))
            a=p+M@Vector((0,0,.019))
            b.rod(p,a,.003,'alloy',n=12)
            b.box(a,(.013,.009,.013),'Phenolic' if (k,j)!=(2,1) else 'Milled',.002,.0012,M,2)
            b.box(a+M@(UP*.0065),(.0078,.0011,.00021),'Stamp',M=M)
            b.disc(p+M@(UP*.0105),.0046,.003,'scorch',M,16,.00045)
    b.make()


def knobs():
    b=Batch('Rotary_switches',(RX0,PANEL_Y,0),FACE)
    for k,t in enumerate(KNOB_ANGLES):
        x=.094+.148*(k%2)
        v=.235 if k<2 else .129
        c=Vector((x,v,.002))
        b.disc(c,.037,.004,'Side',n=36,e=.0007)
        for j in range(-4,5):
            a=j*.42
            b.box(c+Vector((.031*sin(a),.031*cos(a),.002)),(.001,.006,.00024),
                  'Graduations',M=Matrix.Rotation(-a,3,'Z'))
        b.turn(c,[(.021,.002),(.024,.005),(.023,.012),(.017,.017),(.016,.025),
                  (.014,.027)],'Phenolic',n=36)
        M=Matrix.Rotation(-t,3,'Z')
        b.box(c+Vector((0,0,.024)),(.014,.044,.014),'rubber',.004,.002,M)
        b.box(c+M@Vector((0,.013,.031)),(.0023,.013,.0005),'Graduations',M=M)
    b.make()


# ---- Wiring / webbing ------------------------------------------------------

def spline(through,n=6):
    """Interpolate through both saddles and the low points between them."""
    pts=list(map(Vector,through))
    points=[2*pts[0]-pts[1],*pts,2*pts[-1]-pts[-2]]
    result=[]
    for a,b,c,d in zip(points,points[1:],points[2:],points[3:]):
        for j in range(n):
            t=j/n
            result.append(b + .5*t*((c-a) + t*((2*a-5*b+4*c-d) + t*(3*b-3*c+d-a))))
    return result+[pts[-1]]


def strap(b,through,width,depth,across,mat,steps=6,polish=None):
    pts=spline(through,steps)
    loops=[]
    for i,p in enumerate(pts):
        tangent=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        side=(across-tangent*across.dot(tangent)).normalized()
        normal=tangent.cross(side)
        # rolled edges and a shallow belly
        loops.append([p+side*x*width+normal*z*depth for x,z in
                      ((-.5,-.24),(-.46,-.54),(0,-.69),(.46,-.54),(.5,-.24),
                       (.5,.24),(.46,.54),(0,.31),(-.46,.54),(-.5,.24))])
    start=len(b.f)+1  # skip the end cap
    b.loft(loops,mat)
    if polish:
        # Only the outside of the bent clamp catches a finger.
        for i in range(4*steps,10*steps):
            j=start+len(loops[0])*i
            b.m[j+1]=b.m[j+2]=polish


def lamp_cord():
    pos=base.DESK_LAMP
    m=lamp_frame()
    plug=Vector((RX0+.057,PANEL_Y,.348))
    b=Batch('Lamp_supply')
    b.disc(plug,.012,.012,'Phenolic',FACE,24,.001)
    b.disc(plug+FRONT*.009,.007,.016,'rubber',FACE,16,.001)
    tail=_placed(pos,m,(.069,0,.016))
    b.rod(tail,tail+m@X*.019,.0065,'rubber',16,.0006)
    cable=[plug+FRONT*.012,plug+FRONT*.037,plug+Vector((.005,-.078,-.024)),
           plug+Vector((.023,-.125,-.030)),plug+Vector((.045,-.139,.009)),
           tail+m@X*.026,tail+m@X*.010]
    b.tube(spline(cable,9),.0037,'Phenolic',n=12)
    b.make()


def clip(b,x,y,z,r,rotation=0):
    m=Matrix.Rotation(rotation,3,'Y')
    origin=Vector((x,y,z))
    def q(d,h): return origin+m@Vector((0,d,h))
    p=r+.00126
    path=[q(RY-y,-p),q(0,-p)]
    for i in range(1,12):
        a=pi*i/12
        path.append(q(-p*sin(a),-p*cos(a)))
    path.extend((q(0,p),q(RY-y-.002,p+.002),q(RY-y-.002,p+.022)))
    strap(b,path,.014,.0018,m@X,'Milled',3,polish='Clip_crown')
    b.box(q(RY-y-.001,-p),(.014,.015,.003),'steel',.002,.0004,FACE,n=2)
    screw(b,q(RY-y-.0034,p+.014),.0038,rotation+.35,FACE,'steel',segments=12)


def cable_runs():
    b=Batch('Loom_clips')
    line=Batch('Distribution_looms')
    r=shared.FLIGHT_LOOM_D/2
    y=RY-.018
    assert LOOM_CLIPS==LOOM_RUNS*len(CLIP_OFFSETS)+1
    for row in range(LOOM_RUNS):
        z=-.098-.048*row
        dx=.019*row
        pts=[(RX0+.841,RY+.001,z+.009),(RX0+.869,y,z)]
        for j,u in enumerate(CLIP_OFFSETS):
            x=RX0+u+dx
            point=(x,y,z)
            if j:
                prev=pts[-1]
                pts.append(((prev[0]+x)/2,y-.006+.001*row,z-(.009+.003*j-.002*row)))
            pts.append(point)
            roll={(0,1):.155,(1,2):-.21}.get((row,j),0)
            clip(b,*point,r,roll)
        pts.extend(((RX1-.071,y,z),(RX1-.044,RY+.007,z+.009)))
        line.tube(spline(pts,8),r,'loom',n=16)
        for x in (pts[0][0],pts[-1][0]):
            line.disc((x,RY-.002,z+.008),.020,.008,'rubber',FACE,n=24,e=.001)
    line.make()
    # A yellowed nylon strap behind the two heads of the cable clamp.
    x=RX0+1.074
    b.turn((x,y-.005,-.109),[(.011,-.0038),(.0124,-.0038),(.0124,.0038),(.011,.0038)],
           'Old_nylon',AXLE,24,True)
    b.box((x,y-.017,-.109),(.011,.006,.007),'Old_nylon',.001,.0005)
    b.box((x,y-.014,-.117),(.006,.001,.014),'Old_nylon',.0004)
    clip(b,RX0+TEST_CLIP_X,RY-.011,-.034,shared.TEST_LEAD_D/2,pi/2)
    b.make()


def test_lead():
    b=Batch('Injection_jacks')
    y=PANEL_Y
    x0,x1=RX0+PATCH_X,RX0+TEST_CLIP_X
    p0,p1=Vector((x0,y,.262)),Vector((x1,RY,.087))
    for p in (p0,p1):
        b.disc(p,.019,.008,'Milled',FACE,n=28,e=.001)
        b.disc(p+FRONT*.005,.013,.008,'steel',FACE,n=6)
        b.rod(p+FRONT*.006,p+FRONT*.033,.011,'Phenolic',18,.0008)
        b.rod(p+FRONT*.031,p+FRONT*.045,.006,'rubber',14,.00055)
    b.make()
    slack=Batch('Injection_loop')
    through=[p0+.04*FRONT,p0+.071*FRONT,p0+Vector((.012,-.085,-.073)),
             (x0+.017,RY-.073,.012),(x0+.034,RY-.054,-.217),
             ((x0+x1)*.5+.012,RY-.040,-.279),(x1-.051,RY-.047,-.244),
             (x1-.012,RY-.046,-.168),(x1-.003,RY-.043,-.10),
             (x1,RY-.021,-.061),(x1,RY-.0116,-.046),(x1,RY-.011,-.034),
             (x1,RY-.0116,-.022),(x1,RY-.017,-.003),
             (x1,RY-.029,.024),p1+.061*FRONT-.024*UP,p1+.053*FRONT,p1+.04*FRONT]
    slack.tube(spline(through,8),shared.TEST_LEAD_D/2,'testlead',n=12)
    ob=slack.make()
    # Low-frequency, sub-millimetre response of the free bight only.
    ob.shape_key_add(name=PREFIX+'At_rest')
    sway=ob.shape_key_add(name=PREFIX+'Cabin_draft')
    ob.data.shape_keys.name=PREFIX+'Injection_slack'
    sway.slider_min=-1
    for v in sway.data:
        w=max(0,-v.co.z-.042)/.24
        v.co+=Vector((.00018,-.00092,.00009))*w*w
    for f,a in SETTLE_KEYS:
        sway.value=a
        sway.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name=PREFIX+'Injection_settle'


def harness():
    x,y,z=base.ENGINEER_SEAT
    b=Batch('Folded_webbing',(x,y,z))
    strap(b,[(.077,-.25,.677),(.078,-.238,.704),(.079,-.216,.714),
             (.079,-.19,.709),(.081,-.177,.684),(.084,-.169,.622),
             (.096,-.161,.51),(.112,-.152,.315),(.144,-.143,.128),
             (.153,-.133,.048),(.159,-.115,.017),(.163,-.084,.0093),
             (.168,-.035,.0082),(.174,.012,.0074),(.175,.037,.0167),
             (.172,.031,.0254),(.168,-.008,.024),(.163,-.043,.0205)],
          .047,.0035,X,'Webbing')
    b.box((.163,-.046,.020),(.061,.028,.009),'Milled',.005,.0018)
    b.box((.163,-.046,.024),(.047,.011,.005),'Phenolic',.002,.0009)
    b.make()


# A captive metric straightedge. Only the last few centimetres intrude into
# the insert. The cord runs from the swivel to a captive on the rack.
# The swivel and old screw positions are in mm from the centre of the leaf.
OLD_CLIP=(7.11,84.21)
RULE_PIVOT=(-71.75,125.7)
RULE_YAW=radians(-15.6)


def _drawn_grain(rng,shape,sx,sy):
    """Smooth random changes on a rectangular grain of sx by sy texels."""
    import numpy as np
    h,w=shape
    block=rng.standard_normal((h//sy+2,w//sx+2),dtype=np.float32)
    def axis(n,stride):
        q=np.arange(n)/stride
        i=q.astype(int)
        t=(q-i).astype('f')
        return i,t*t*(3-2*t)
    i,r=axis(w,sx)
    j,t=axis(h,sy)
    rows=block[:,i]*(1-r)+block[:,i+1]*r
    return rows[j,:]*(1-t[:,None])+rows[j+1,:]*t[:,None]


def steel_texture():
    """Bake longitudinal brushing, worn nickel and a thumb-smoothed end into
    one data map in blade space. A texel is a tenth of a millimetre."""
    import numpy as np
    rng=np.random.default_rng(297+SEED)
    nx,ny=1730,180
    x=(np.arange(nx,dtype='f')[None,:]+.5)*.1-164
    y=(np.arange(ny,dtype='f')[:,None]+.5)*.1-9
    def grain(sx,sy):
        return _drawn_grain(rng,(ny,nx),sx,sy)
    mill=grain(165,1)*.33+grain(56,1)*.25+grain(14,2)*.23+grain(1,1)*.19
    soil=grain(42,27)*.33+grain(11,8)*.39+grain(6,4)*.19
    def ellipse(x0,y0,rx,ry,slope):
        return np.maximum(0,1-((x-x0)/rx)**2-((y-y0-(x-x0)*slope)/ry)**2)**1.6
    grip=ellipse(-21,1.1,14.,7.9,-.16)+ellipse(-41.,6.,7.,4.,-.21)
    stain=ellipse(-50.,-3.2,10.,6.7,.2)+ellipse(-8.,-5.,6.3,4.,-.56)
    tarnish=np.exp(-((np.hypot(x,y)-3.64)/.79)**2)
    cut=np.zeros_like(soil)
    for _ in range(29):
        u=rng.uniform(-66.,.5)
        v=rng.uniform(-8.,8.)
        cut+=ellipse(u,v,rng.uniform(.9,14.),rng.uniform(.077,.262),rng.normal(0,.198))
    pixels=np.ones((ny,nx,4),dtype='f')
    # R follows the depth of brushed finish, G the polish, B ingrained
    # residue. Use the same map for the bevel to carry the dirt over it.
    # The fine grinding runs the length of the blade. The last couple of
    # passes miss the heel. Graphite is dragged along parts of the bevel.
    draw=grain(316,6)*.38+grain(177,3)*.21
    lap=ellipse(-34.,2.1,42.,3.9,.023)
    heel=ellipse(-50.,-8.1,15.,.97,-.003)+ellipse(-13.,-8.1,7.8,1.17,.019)
    pixels[:,:,0]=.664+.20*mill+.118*soil+.20*cut+.164*draw+.24*lap
    pixels[:,:,1]=.501+.146*mill+.052*soil-.23*grip+.15*stain+.211*cut-.103*draw+.10*heel
    pixels[:,:,2]=(.28*stain+.161*grip+.54*tarnish+.18*heel)*np.clip(1.14+soil*.89,0.,2.)
    pixels[:,:,2]+=np.maximum(0,.36*soil-.238)+np.maximum(0,.12*mill-.038)
    im=bpy.data.images.new(PREFIX+'Scale_satin',nx,ny,alpha=False,is_data=True)
    im.pixels.foreach_set(np.clip(pixels.ravel(),0.,1.))
    im.update()
    im.pack()
    return im


def rule_finishes():
    blade=_surface('Satin_chrome',(.482,.45,.412),.456,.34)
    _surface('Scale_land',(.26,.24,.215),.463,.51,290)
    edge=_surface('Hone',(.546,.527,.463),.285,.76)
    image=steel_texture()
    for m in (blade,edge):
        nt=m.node_tree
        p=craft.principled(m)
        tex=nt.nodes.new('ShaderNodeTexCoord')
        tex.location=(-1160,50)
        mapping=nt.nodes.new('ShaderNodeMapping')
        mapping.location=(-972,50)
        mapping.inputs['Scale'].default_value=(1000/173,1000/18,1.)
        mapping.inputs['Location'].default_value=(164/173,.5,0)
        nt.links.new(tex.outputs['Object'],mapping.inputs['Vector'])
        sample=nt.nodes.new('ShaderNodeTexImage')
        sample.image=image
        sample.location=(-764,50)
        nt.links.new(mapping.outputs[0],sample.inputs[0])
        rgb=nt.nodes.new('ShaderNodeSeparateXYZ')
        rgb.location=(-483,50)
        nt.links.new(sample.outputs[0],rgb.inputs[0])
        printthrough,polish,dirt=rgb.outputs
        if m==blade:
            basecoat=craft._mix_color(nt,printthrough,(.259,.23,.185),(.845,.823,.772))
            nt.links.new(polish,p.inputs['Roughness'])
        else:
            basecoat=m.diffuse_color[:]
            nt.links.new(craft._math(nt,'MULTIPLY',polish,.609),p.inputs['Roughness'])
        nt.links.new(craft._mix_color(nt,dirt,basecoat,(.081,.043,.019)),p.inputs['Base Color'])
    _surface('Burr',(.374,.323,.243),.509,.52,190)
    _surface('Etch',(.034,.031,.027),.53,.23,157)
    _surface('Worn_etch',(.174,.146,.112),.5,.38,117)
    _surface('Phosphor_bronze',(.418,.249,.131),.341,.64,65)
    braid=_surface('Lanyard',(.076,.064,.049),.509)
    p=craft.principled(braid)
    p.inputs['Sheen Weight'].default_value=.137
    p.inputs['Sheen Tint'].default_value=(.264,.196,.142,1)
    nt=braid.node_tree
    yarn=nt.nodes.new('ShaderNodeVertexColor')
    yarn.layer_name=PREFIX+'Cordage'
    yarn.location=(-270,220)
    nt.links.new(yarn.outputs['Color'],p.inputs['Base Color'])
    _surface('Serving',(.258,.166,.084),.54,0,291)
    _surface('Knot',(.129,.077,.038),.57,0,273)
    _surface('Pressed_eye',(.266,.276,.26),.284,.79,69)
    _surface('Old_slot',(.416,.344,.248),.311,.69,83)


def straightedge():
    rule_finishes()
    pivot=Vector((CX+RULE_PIVOT[0]*.001,CY+RULE_PIVOT[1]*.001,Z))
    orient=Matrix.Rotation(RULE_YAW,3,'Z')
    b=Batch('Scale_150mm',pivot,orient)
    # Rounded hanging end, a fine bevel where the pencil meets the rule,
    # knocked back slightly here and there by the ferrule.
    rng=Random(SEED+340)
    Wm,half_height=.167,.0084
    # Individual nicks on the near ground edge. Position, radius and depth.
    chips=((-54.18,.28,.118),(-53.20,.29,.026),(-33.20,.74,.038),
           (-32.48,.13,.032),(-19.86,.22,.043),(-17.76,.63,.126),
           (-15.93,.39,.081),(-2.25,.32,.024),(-1.31,.36,.039))
    cuts=sorted({(x+u*r)*.001 for x,r,d in chips for u in (-1.,-.6,-.12,.23,.63,1.)}
                |{-.001*j for j in range(81)})
    def outside(inset,z):
        pts=[]
        for i,(x,y) in enumerate(_outline(Wm-2*inset,2*(half_height-inset),.003-inset,9)):
            pts.append(Vector((x-.0773,y,z)))
            if i!=29: continue
            for xx in cuts:
                mm=xx*1000
                depth=max(d*max(0.,1.-abs((mm-t)/r)) for t,r,d in chips)
                w=.000017*sin(11.5*mm)+.00002*cos(1.22*mm)+.000016*sin(.68*mm)
                # Small changes of grind angle run out over longer patches.
                w+=.000097*exp(-((mm+35.9)/4.3)**2)-.000086*exp(-((mm+58)/6.)**2)
                w+=.000059*exp(-((mm+23)/1.93)**2)
                v=depth*.001
                h=z
                # Change the facet first. The large faces must stay flat.
                if .0004<z<.0006: h-=w+.75*v
                elif .0007<z<.00081: h-=.31*v
                pts.append(Vector((xx,y+v,h)))
        return pts
    loops=[outside(i,h) for i,h in ((.000144,-.00001),(.000023,.000072),
           (0,.000422),(.000062,.000494),(.000647,.000805),(.000721,.00082))]
    b.loft(loops,['Scale_land','Scale_land','Satin_chrome','Hone','Satin_chrome'],
           smooth=[True,True,True,False,True])
    n=len(loops[0])
    for i,t in enumerate(cuts):
        if any(abs(t*1000-x)<r*.71 for x,r,d in chips):
            b.m[1+3*n+30+i]='Burr'
    # Each engraved interval is exact. Small differences in the fill survive.
    # Divisions with worn inlay, offset and length measured from the rim in mm.
    damage={94:(.36,.49),105:(.1,.9),106:(0,.8),122:(.31,.6),
            136:(1.12,.61),141:(0,1.3),142:(0,.46)}
    for i in range(151):
        x=(i-159)*.001
        major=i%10==0
        middle=i%5==0
        for sgn in (-1,1):
            if sgn>0 and not middle: continue
            d=(.00465 if major else .00347 if middle else .00223) if sgn<0 else (.00278 if major else .00173)
            wid=(.000237 if major else .000179 if middle else .000136)*rng.uniform(.94,1.07)
            edge=.007658-rng.uniform(0,.00009)
            fill='Etch' if rng.random()>.076 or middle else 'Worn_etch'
            worn=damage.get(i)
            if sgn<0 and worn:
                lo,hi=worn[0]*.001,sum(worn)*.001
                for a,t,paint in ((0,lo,fill),(lo,hi,'Worn_etch'),(hi,d,fill)):
                    if t>a: b.box((x,(a+t)*.5-edge,.000822),(wid,t-a,.000016),paint)
            else:
                b.box((x,sgn*(edge-d/2),.000822),(wid,d,.000016),fill)
        if major:
            f=len(b.f)
            numerals(b,(x,-.00086,.000832),str(i//10),.00282,'Etch',stroke=.866)
            if i in (120,140) and len(b.m)>f+2:
                b.m[f+2]='Worn_etch'
                b.m[-1]='Worn_etch'
    b.make()
    # The line is captive under a slotted stud. Its folded terminal bears
    # on the brass washer and swivels independently of the scale.
    b=Batch('Line_swivel',pivot)
    b.turn((0,0,.00082),[(.00357,-.00006),(.00374,.00007),
           (.00379,.00029),(.00364,.00046),(.00296,.00048),
           (.00291,.00024),(.00289,.00006)],'Phosphor_bronze',ring=True,n=44)
    direction=Matrix.Rotation(radians(-5.1),3,'Z')
    b.disc((0,0,.00154),.00331,.00068,'Milled',e=.000163,n=44)
    b.box((.00412,-.00036,.00153),(.00698,.00383,.00054),'Milled',.00077,.00012,direction,n=5)
    screw(b,(0,0,.00191),.00236,.729,mat='Old_slot',segments=42)
    # Swaged terminal and two indentations. Work from the eye outwards.
    along=direction@AXLE
    b.turn((0,0,.00251),[(.00112,.00533),(.00143,.00552),(.00144,.00669),
           (.00122,.00704),(.00121,.00741),(.00143,.00777),(.0014,.00919),
           (.00122,.0095),(.0012,.00991),(.00142,.01022),(.0014,.0118),
           (.00125,.01199)],'Pressed_eye',along,28)
    b.make()
    rule_line(pivot)


def rule_line(pivot):
    b=Batch('Line_to_rack',pivot)
    captive=Vector((RX0+PLATES[1][0]+.014,PANEL_Y,.068))-pivot
    b.turn(captive,[(.007,-.00006),(.007,.00019),(.00677,.00039),
           (.00554,.00039),(.00552,.00016)],'Clip_crown',FACE,n=32,ring=True)
    b.rod(captive-.006*UP,captive-.006*UP+.005*FRONT,.00158,'Milled',e=.0004)
    b.make()
    # The line leaves the crimp nearly horizontal. A shallow fold in the
    # slack gives way to tension as the line climbs to the captive washer.
    points=[(.0109,-.000973,.00251),(.01355,-.00121,.00251),(.0185,-.00172,.00222),
            (.026,-.00281,.00127),(.033,-.00428,.00124),(.042,-.00634,.00158),
            (.052,-.00784,.00235),(.061,-.00724,.00327),(.070,-.0027,.00439),
            (.076,.0055,.00541),(.078,.018,.0064),(.073,.037,.00757),
            (.057,.063,.0107),(.033,.092,.0174),(-.014,.126,.0325),
            captive+Vector((.004,-.014,-.012)),captive+Vector((0,-.004,-.006))]
    b=Batch('Scale_lanyard',pivot)
    samples=spline(points,28)[:28*11]+spline(points,8)[8*11:]
    n=24
    b.tube(samples,.00106,'Lanyard',n)
    # One faded linen tracer in the braid. Bake its crossings into the
    # vertices so every strand follows both bends under deformation.
    tones=[]
    dist=0.
    yarn=Random(SEED+42)
    for k,p in enumerate(samples):
        if k: dist+=(p-samples[k-1]).length
        mm=dist*1000
        u=mm*tau/8.42 + .15*sin(.31*mm)
        rub=.237+.162*exp(-((mm-21.)/9.)**2)+.097*cos(.34*mm)-.109*exp(-((mm-11.)/4.)**2)
        for j in range(n):
            a=j*tau/n
            under=cos(4*(a-u)+.43)
            over=cos(4*(a+u))
            cross=cos(2*(a-u))
            exposed=(.5+.5*cos(a+u))**15*(.67+.33*cross)
            fleck=yarn.uniform(.73,1.23)
            height=.057*over+.037*under+.024*sin(2*a)+.066*exposed+.074*(fleck-1.)
            base=(.083+.016*over+.014*under)*fleck
            pale=rub*exposed*fleck
            tones.extend((base+.59*pale,base*.862+.425*pale,base*.7+.249*pale,1.))
            index=k*n+j
            b.v[index]=p+(b.v[index]-p)*(1.+height)
    cord=b.make()
    tone=cord.data.color_attributes.new(name=PREFIX+'Cordage',type='FLOAT_COLOR',domain='POINT')
    tone.data.foreach_set('color',tones)
    animate_line(cord,samples,n)
    b=Batch('Wax_binding',pivot)
    # Darkened tie-over with an old end tucked across the turns.
    for j,distance in enumerate((12.36,12.82,13.31,13.71,14.11,14.58,15.03,15.45)):
        t=distance*.001
        b.turn((t,-.089*t,.00254-.000023*j),[(.000966,-.000231),
            (.00123,-.000211),(.00132,-.00002),(.00121,.00019),(.00096,.00024)],
            'Serving' if j not in (0,5,7) else 'Knot',
            Matrix.Rotation(-.096+.06*sin(j),3,'Z')@AXLE,n=16,ring=True)
    thread=[(.01268,-.00228,.00223),(.01296,-.00233,.00308),
            (.01335,-.00191,.00361),(.01424,-.00139,.00373),
            (.01478,-.00054,.00345),(.01531,-.000231,.00275)]
    b.tube(spline(thread,4),.00023,'Knot',8)
    b.make()


def animate_line(cord,samples,n):
    """The stud, binding and the pressed-down portion stay firmly seated.
    Roll the slack about the chord of the two fixed ends as the aircraft
    levels. The eased keys give one small lift, a return and a tail."""
    cord.shape_key_add(name=PREFIX+'Line_rest')
    key=cord.shape_key_add(name=PREFIX+'Free_bend')
    cord.data.shape_keys.name=PREFIX+'Line_flex'
    anchor=samples[102]
    axis=(samples[-1]-anchor).normalized()
    for i in range(102,len(samples)):
        t=min(1.,(i-102)/50)
        R=Matrix.Rotation(-.131*t*t*(3.-2.*t),3,axis)
        for v in key.data[n*i:n*(i+1)]:
            v.co=anchor+R@(v.co-anchor)
    for f,v in ((-6,.65),(4,1.),(18,.085),(28,.42),(41,.13),
                (53,.224),(63,.146),(76,.172),(91,.156),(110,.16)):
        key.value=v
        key.keyframe_insert('value',frame=f)
    # The slack at the lower end lags the free bend. A smaller rotation
    # around its own chord dies out before the turn towards the rack.
    lag=cord.shape_key_add(name=PREFIX+'Trailing_bend',from_mix=False)
    start,finish=111,316
    toe=samples[start]
    chord=(samples[finish]-toe).normalized()
    for i in range(start,finish):
        t=(i-start)/(finish-start)
        amount=sin(pi*t)**2
        R=Matrix.Rotation(-.048*amount,3,chord)
        for v in lag.data[n*i:n*(i+1)]:
            v.co=toe+R@(v.co-toe)
    for f,v in ((-5,.11),(9,1.),(21,.014),(31,.36),(45,.048),
                (56,.15),(66,.069),(79,.093),(99,.084)):
        lag.value=v
        lag.keyframe_insert('value',frame=f)
    cord.data.shape_keys.animation_data.action.name=PREFIX+'Line_damping'


def blanking_screw():
    """The retainer moved. A short slotted screw plugs the old hole, set
    just proud of the surface behind the working rectangle. One tool mark
    breaks the slot into the rim. There is a trace of grey on the washer."""
    b=Batch('Retainer_plug',(CX+.001*OLD_CLIP[0],CY+.001*OLD_CLIP[1],Z))
    _surface('Plug_plating',(.328,.326,.291),.365,.69,103)
    _surface('Plug_dark',(.079,.065,.052),.539,.26,198)
    _surface('Mastic',(.159,.169,.154),.57,.04,349)
    b.turn((0,0,0),[(.00323,-.00016),(.00324,.000034),(.003148,.000101),
                     (.00278,.000125),(.00263,.000079),(.00251,-.000076)],
                     ['Plug_dark','Mastic','Mastic','Plug_dark','well','well'],
                     n=52,ring=True)
    b.turn((0,0,0),[(.00274,-.000067),(.00274,.00012),(.00263,.00019),(.00254,.00018),
           (.00243,.000126),(.00243,.000052)],'Milled',n=52,ring=True)
    # Sunk slot and two halves of the head just above the laminate.
    b.disc((0,0,.000025),.00256,.000071,'well',n=52)
    R=Matrix.Rotation(-.91,3,'Z')
    for side in (-1,1):
        loops=[]
        for r,y,h in ((2.46,.316,.033),(2.47,.295,.184),(2.39,.353,.266),
                      (2.23,.381,.34),(1.67,.390,.372)):
            pts=[]
            angle=atan2(y,sqrt(r*r-y*y))
            for k in range(27):
                t=angle+(pi-2*angle)*k/26
                notch=max(0.,1.-k*.81) if side==1 else 0.
                pts.append(R@Vector((side*cos(t)*(r-.138*notch)*.001,
                                     side*sin(t)*r*.001,(h-.016*notch)*.001)))
            loops.append(pts)
        b.loft(loops,['Plug_dark','Pressed_eye','Plug_plating','Plug_plating'])
    b.make()


# ---- Writing surface --------------------------------------------------------
def writing_mask():
    """Bake three signed channels into a small packed data map. A scratch
    can expose lighter pigment but is still a cut. Avoid shader or ray tricks.
    R: pigment, G: relief, B: polish. A neutral pixel is 128 in each channel.
    """
    import numpy as np
    rng=Random(WEAR_SEED)
    noise=np.random.default_rng(SEED)
    nx,ny=MASK_RES
    sx,sy=nx/(1000*W),ny/(1000*H)
    pixels=np.zeros((ny,nx,4),np.float32)

    def region(x,y,rx,ry):
        i0=max(0,int((x-rx)*sx+nx*.5))
        i1=min(nx,int((x+rx)*sx+nx*.5)+1)
        j0=max(0,int((y-ry)*sy+ny*.5))
        j1=min(ny,int((y+ry)*sy+ny*.5)+1)
        xx=(np.arange(i0,i1,dtype=np.float32)+.5-nx*.5)/sx-x
        yy=(np.arange(j0,j1,dtype=np.float32)+.5-ny*.5)/sy-y
        return pixels[j0:j1,i0:i1], xx[None,:], yy[:,None]

    def oval(x,y,rx,ry,angle,levels):
        c,s=cos(angle),sin(angle)
        patch,u,v=region(x,y,abs(rx*c)+abs(ry*s),abs(rx*s)+abs(ry*c))
        a,b=(u*c+v*s)/rx,(v*c-u*s)/ry
        mask=np.maximum(0,1-a*a-b*b)**2
        for k,value in enumerate(levels):
            if value: patch[:,:,k]+=value*mask

    def scratch(x,y,length,angle,bow,width,values):
        c,s=cos(angle),sin(angle)
        # Integrate the narrow cuts across a texel. Retain their area as
        # they pass from nearly horizontal to oblique on the pressed face.
        w=sqrt(width*width+.64*((s/sx)**2+(c/sy)**2))
        pad=w*2.8+abs(bow)+.4
        patch,u,v=region(x,y,length*.5*abs(c)+pad,length*.5*abs(s)+pad)
        a,b=(u*c+v*s)/(length*.5),v*c-u*s
        q=1-a*a
        phase=rng.uniform(0,tau)
        groove=b-q*bow+.037*np.sin(a*11+phase)+.024*np.sin(a*20)
        line=(width/w)*np.exp(-1.45*(groove/w)**2)*np.maximum(q,0)**.6
        # Edges lose contact in patches. The gap spacing is independent of
        # the length of the scratch, and differs between adjacent passes.
        mm=a*(length*.5)
        contact=np.clip(.832+.329*np.sin(mm*(.58+.15*sin(phase))+phase)
                       +.273*np.sin(1.95*mm-phase)+.263*np.cos(.78*mm+phase*2),.048,1.24)
        line*=contact+.218*noise.standard_normal(a.shape,dtype=np.float32)
        for k,value in enumerate(values):
            patch[:,:,k]+=value*line

    # The contact path goes obliquely across the right half of the leaf.
    oval(135,-117,167,83,-.72,(-.07,-.012,-.65))
    oval(-52,10,233,178,.13,(-.024,0,-.45))
    for x,y,direction,length,spread,count in SCUFF_FAMILIES:
        for i in range(count):
            a=direction+rng.gauss(0,.095)
            u,v=rng.gauss(0,length*.195),rng.gauss(0,spread)
            w=rng.uniform(.055,.174) if i else .245
            brightness=rng.uniform(.21,.72)*rng.choice((1,1,1,-1))
            scratch(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),
                    length*rng.uniform(.24,1.15),a,rng.uniform(-.8,.8),w,
                    (brightness,-rng.uniform(.23,.78),.53))
    for x,y,l,a,k,w,intensity in GRAPHITE:
        oval(x,y,l*.59,w*8,a,(-.18,0,.08))
        scratch(x,y,l,a,k,w,(-intensity*1.2,-.073,-.42))
        scratch(x,y-.21,l*.89,a,k,w*.43,(-intensity*.48,-.03,-.37))
    # Fine crescent on the operator side, left by arcing a clip over the
    # laminate. Light, partial, interrupted by the sliding paper.
    for x,y,span,a,bow,width in ((-14.,-119.,32.,-.62,2.49,.237),
                                 (-20.8,-113.74,9.,-.37,.26,.172),
                                 (-10.91,-118.79,10.26,-.738,.315,.202)):
        scratch(x,y,span,a,bow,width,(.54,-.41,.52))
    # The rim cuts deeper at first, then rides up and leaves a pale bruise.
    oval(-24.61,-111.55,4.9,1.69,-.37,(.26,-.15,.61))
    oval(-24.98,-111.65,2.13,.46,-.31,(-.76,-.77,-.23))
    oval(-20.3,-112.71,1.5,.55,-.39,(.66,-.62,.62))
    oval(-20.9,-113.14,1.01,.27,-.34,(.42,-.42,.58))
    oval(-16.6,-114.59,.63,.50,-.34,(.61,-.37,.47))
    # A few embedded fibres and small impact pits, heavier toward the
    # side of the rack where instruments and the spring clip touch down.
    for centre in ((-85,111),(-201,156),(181,-21),(124,74),(141,155),(-41,-106)):
        for j in range(19):
            v=rng.uniform(.26,.49)
            x,y=centre[0]+rng.gauss(0,19),centre[1]+rng.gauss(0,11)
            oval(x,y,v*1.67,v,rng.uniform(-pi,pi),(rng.uniform(-1.,1.),-.38,.34))
    # Small spall at the end of a dragged rule. The exposed fibre is light
    # along the leading edge and graphite has lodged in the low side.
    oval(-88.6,99.4,4.6,1.92,-.37,(.16,-.10,.41))
    oval(-88.4,99.4,1.18,.71,-.43,(-.63,-.73,-.16))
    for j in range(SPALL_FLAKES):
        u=rng.uniform(-1.95,1.73)
        oval(-88.42+u,99.8-.4*u+rng.gauss(0,.16),rng.uniform(.21,.99),
             rng.uniform(.15,.42),-.48,(.69,-.46,.62))
    scratch(-94.8,102.45,7.2,-.415,.26,.156,(.46,-.37,.42))
    scratch(-95.5,102.4,8.4,-.38,.18,.147,(.41,-.32,.21))
    # The broken imprint of a previous carbon sheet angled across the desk.
    # A swipe of a sleeve has spread wax a couple of millimetres beyond it.
    smear=Random(WEAR_SEED+49)
    for j in range(TRANSFER_DABS):
        x=smear.gauss(-23.1,7.6)
        level=smear.uniform(.025,.13)
        y=-108.45-.21*(x+19)+smear.uniform(-.18,1.56)**2
        oval(x,y,smear.uniform(.4,3.9),smear.uniform(.16,.89),-.2+smear.gauss(0,.063),
             (-level,-.04,-level*.97))
    oval(-21.45,-108.42,14.5,3.36,-.18,(-.09,0,-.18))
    # Slender abrasions through the printed top coat where wrists bear.
    for x,length in RUBS:
        u=(x-W*.5)*1000
        for k in range(18):
            v=-H*500+6+rng.uniform(0,4.5)**1.48
            scratch(u+rng.gauss(0,7),v,length*1000*rng.uniform(.18,.9),rng.gauss(0,.049),
                    rng.uniform(-.5,.5),rng.uniform(.14,.65),(.53,-.23,.28))
    # The stop at the back of the chart has been used with previous sheets.
    # Impacts split the transparent facing film over a compressed dark point.
    for i,(x,y,r) in enumerate(PITS):
        sub,u,v=region(x,y,2*r,2*r)
        a=np.arctan2(v,u)
        t=np.hypot(u+.135*v,v*1.23)/r
        t*=1+.06*np.sin(3*a+i)+.039*np.sin(7*a-i)
        inner=np.maximum(0.,1-t)**.66
        rim=np.exp(-((t-1.03)/.277)**2)
        torn=rim*np.maximum(0.,np.sin(a-1.35+i*.37))
        sub[:,:,0]+=torn*1.07-inner*1.31+.063*rim
        sub[:,:,1]+=.36*rim-1.17*inner
        sub[:,:,2]+=torn*.78-inner*.7
        scratch(x+r*.33,y-r*.33,r*2.6,-.4+.15*i,.17,.163,(-.29,-.41,-.13))
    # The crescent worn by the moving end of the straightedge. One contact
    # breaks into several unequal tracks as the rule is pushed to the back.
    wear=Random(WEAR_SEED+21)
    for i in range(37):
        x,y,a,span,scatter=(( -124.,107.,-.28,41.,3.35) if i<14 else
                            ( -63.,100., .31,37.,7.12) if i<20 else
                            ( -91.,161., .63,58.,6.33) if i<28 else
                            (   0.,-127.,-.55,35.,7.15))
        x+=wear.gauss(0,span*.34)
        y+=wear.gauss(0,scatter)
        length=wear.uniform(5.,span)
        strength=wear.uniform(.16,.58)*wear.choice((-1,1,1))
        heading=wear.gauss(a,.065)
        scratch(x,y,length,heading,wear.uniform(-.8,1.55),wear.uniform(.075,.23),
                (strength,-.32,.37))
        if i%5==1:
            oval(x-length*.41*cos(heading),y-length*.41*sin(heading),
                 .83,.37,heading,(.45,-.63,.57))
    # A faint dirty witness line, broken across the old, slightly skewed
    # position of the chart. Carbon wax is drawn out along the grain.
    for x0,y0,len_mm,a in ((-124.,82.8,43.,-.042),(-49.,79.,61.,-.090),
                                       (5.,77.6,36.,-.054),(-6.,-108.7,61.,-.09)):
        oval(x0,y0,len_mm*.69,3.12,a,(-.185,-.03,-.116))
        for j in range(40):
            t=wear.gauss(0,.292)*len_mm
            x=x0+t*cos(a)
            y=y0+t*sin(a)+wear.gauss(0.,.82)
            f=wear.uniform(.013,.133)
            oval(x,y,wear.uniform(.69,5.1),wear.uniform(.19,.88),wear.gauss(a,.039),
                 (-f,0,-f*1.2))
    # A trace of the moved retainer's foot, a little left of its present
    # seat. Two oblique corners and a stain that trails into the page.
    u,v=OLD_CLIP
    oval(u+.44,v-.5,9.11,5.17,-.13,(-.186,-.01,-.221))
    scratch(u+1.11,v+2.86,11.9,-.139,.14,.45,(-.38,-.211,-.35))
    scratch(u+5.88,v+.85,5.1,1.14,.09,.29,(.412,-.438,.175))
    oval(u-3.62,v+3.43,1.11,.93,.18,(.32,-.4,.44))
    oval(u-2.75,v+2.97,.97,.52,.18,(-.64,-.47,-.66))
    oval(u,v,6.61,6.2,-.28,(-.36,-.28,-.37))
    scratch(u+3.64,v-2.89,5.16,-.73,.177,.24,(.51,-.38,.71))

    def flake(x,y,l,r,a):
        """Exposed underprint follows the cut in the facing. Do not carry
        identical white streaks through to the opposite edge of the desk."""
        patch,u,v=region(x,y,l+r,l+r)
        p=(u*cos(a)+v*sin(a))/l
        q=(v*cos(a)-u*sin(a))/r+.094*np.sin(6*p)+.17*p
        ang=np.arctan2(q,p)
        rough=.1*np.sin(ang*4+x)+.14*np.sin(ang*9+y)
        rr=np.hypot(p,q)
        rr*=1.+rough+.078*noise.standard_normal(rr.shape,dtype=np.float32)
        profile=np.clip((1.-rr)*3.5,0.,1.)
        lip=np.exp(-((rr-1.062)/.29)**2)
        grit=noise.standard_normal(rr.shape,dtype=np.float32)
        patch[:,:,0]+=profile*(.23+.44*q+grit*.103)+lip*(.53*q+.023)
        patch[:,:,1]+=-profile*.79+lip*.213
        patch[:,:,2]+=profile*.68
        oval(x-l*.37*cos(a),y-l*.37*sin(a)-.11,l*.55,r*.64,a,(-.72,-.4,-.46))
    flake(-89.87,99.82,1.94,.72,-.57)
    flake(-56.,96.3,1.45,.862,.73)
    flake(-124.2,164.7,2.43,.814,.65)
    flake(-16.6,-114.86,2.01,.77,-.42)
    # Paler satin where an arm slides back, and a clean patch where the
    # straightedge is picked up with a thumb.
    oval(25.,-132.,115.,64.,-.7,(.205,-.024,-.79))
    oval(-76.,111.,62.,33.,.19,(.105,0,-.32))
    oval(-81.,104.,19.,7.8,.12,(.082,0,-.28))
    oval(-43.,106.,32.,13.,.18,(-.082,0,-.19))

    # Short resin inclusions and grit at the edges of the two wear paths.
    # Leave the rubbed centres clearer than the sides.
    grain=Random(SEED+479)
    for x,y,w,h,count in ((-100.,167.,55.,14.,56),(-120.,87.,32.,4.,47),
                         (-51.,87.,14.,3.,19),(12.,82.,12.,7.,33),
                         (-18.,-129.,38.,13.,44)):
        for j in range(count):
            u=grain.gauss(x,w*.56)
            v=grain.gauss(y,h*.48)-.066*(u-x)
            r=grain.uniform(.21,.53)
            a=grain.uniform(-2.,1.81)
            contrast=grain.choice((-.79,-.71,.89,.74))*grain.uniform(.47,1.)
            oval(u,v,grain.uniform(1.,2.36)*r,r,a,(contrast,-.16,.23))
            if j%6==1:
                oval(u+r*.83,v+.17,.85*r,.65*r,a,(-contrast*.94,.11,.28))
    # Fine debris in the carbon smear, brushed by the heel of a hand
    # and dragged under the edge of an earlier chart. Bake the
    # displaced edges and broken deposits directly into the wear channels.
    def smear_patch(x,y,rx,ry,angle,tone):
        c,s=cos(angle),sin(angle)
        patch,u,v=region(x,y,rx*1.5,abs(s)*rx*1.5+ry*1.5)
        a=(u*c+v*s)/rx
        b=(v*c-u*s)/ry
        def mottling(sx,sy):
            return _drawn_grain(noise,a.shape,sx,sy)
        soft=mottling(22,15)
        drag=mottling(15,2)
        grit=mottling(3,3)
        tooth=mottling(1,1)
        dist=(a+.074*soft)**2+(b+.12*soft+.097*a*a+.065*grit)**2
        shape=np.clip((1-dist)*1.52,0.,1.)
        wax=shape*np.clip(.87+.325*soft+.351*drag+.25*grit+.25*tooth,.0,1.7)
        patch[:,:,0]+=tone*wax
        patch[:,:,1]+=shape*(.085*grit+.067*tooth)
        patch[:,:,2]-=abs(tone)*wax*1.74
    smear_patch(-116.1,105.,18.3,5.24,.16,-.166)
    smear_patch(-108.7,111.6,16.2,3.38,.15,.113)
    smear_patch(-63.,119.,19.75,7.3,-.35,-.169)
    smear_patch(-31.,79.,27.55,3.02,-.104,-.162)
    smear_patch(-20.,-111.25,17.72,3.76,-.29,-.168)
    smear_patch(-8.,-119.4,15.1,5.85,-.423,.116)
    pixels[:,:,:3]*=127/255
    pixels[:,:,:3]+=128/255
    np.clip(pixels,0,1,out=pixels)
    pixels[:,:,3]=1
    image=bpy.data.images.new(PREFIX+'Leaf_relief',nx,ny,alpha=False,is_data=True)
    image.pixels.foreach_set(pixels.reshape(-1))
    image.update()
    image.pack()
    return image


def laminate():
    import assets
    m=MATS['Putty']
    p=craft.principled(m)
    nt=m.node_tree
    link=nt.links.new
    def node(kind,name,u,v):
        n=nt.nodes.new('ShaderNode'+kind)
        n.name=n.label=name
        n.location=u,v
        return n

    p.location=(610,40)
    nt.nodes['Material Output'].location=(970,40)
    coord=node('TexCoord','Shelf space',-1890,50).outputs['Object']
    def mapped(image,w,h,y,offset=(.5,.5,0)):
        mp=node('Mapping',image.name+' UV',-1660,y)
        mp.inputs['Scale'].default_value=(1/w,1/h,1)
        mp.inputs['Location'].default_value=offset
        link(coord,mp.inputs['Vector'])
        im=node('TexImage',image.name,-1440,y)
        im.image=image
        link(mp.outputs[0],im.inputs[0])
        return im.outputs[0]

    def noise(name,scale,detail,y,coords=coord):
        n=node('TexNoise',name,-1400,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        link(coords,n.inputs[0])
        return n.outputs[0]

    def calc(a,mul,c,name,x,y):
        n=node('Math',name,x,y)
        n.operation='MULTIPLY_ADD'
        for inp,v in zip(n.inputs,(a,mul,c)):
            if isinstance(v,(float,int)): inp.default_value=v
            else: link(v,inp)
        return n.outputs[0]

    maps=mapped(writing_mask(),W,H,80)
    rgb=node('SeparateXYZ','Pigment, relief, polish',-1130,100)
    link(maps,rgb.inputs[0])
    pigment,depth,scuffs=rgb.outputs
    resin=noise('Pressure resin',1630,2,-655)
    pigment_grain=noise('Print fines',539,3,450)
    fibre=node('VectorMath','Pressed fibres',-1620,791)
    fibre.operation='MULTIPLY'
    link(coord,fibre.inputs[0])
    fibre.inputs[1].default_value=(.3,1,1)
    speck=noise('Embedded flakes',574,1.75,770,fibre.outputs[0])
    # pale and dark inclusions in the pressure laminate under the clear coat
    inclusions=node('ValToRGB','Isolated flecks',-1125,840)
    ramp=inclusions.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].position=.215
    ramp.elements[1].position=.785
    ramp.elements.new(.385).color=(.493,.493,.493,1)
    ramp.elements.new(.615).color=(.507,.507,.507,1)
    link(speck,inclusions.inputs[0])
    speck=inclusions.outputs[0]
    blot=noise('Variations in the print',38,4,1100)
    # A real patch of rubbed plastic contributes the reflection breakup.
    pic=bpy.data.images.load(assets.path('acg_plastic013a','rough'),check_existing=False)
    pic.name=PREFIX+'acg_plastic013a.rough'
    pic.colorspace_settings.name='Non-Color'
    pic.pack()
    wipe=mapped(pic,.237,.237,-272,(.408,.104,0))
    warm=node('MixRGB','Grey and putty grains',-940,555)
    warm.inputs[1].default_value=(.209,.195,.158,1)
    warm.inputs[2].default_value=(.406,.362,.335,1)
    link(pigment_grain,warm.inputs[0])
    variation=calc(blot,.53,.735,'Clouding',-885,1090)
    variation=calc(speck,.78,calc(variation,1.,-.39,'Base',-610,1030),'Flecks',-425,890)
    variation=calc(pigment,1.85,calc(variation,1.,-.93,'Print',-232,801),'Cuts & graphite',-46,701)
    variation=calc(wipe,-.172,calc(variation,1.,.059,'Wear balance',96,920),'Transferred oils',315,830)
    color=node('VectorMath','Through the wear layer',388,550)
    color.operation='SCALE'
    link(warm.outputs[0],color.inputs[0])
    safe=node('Math','Laminate undercoat',188,628)
    safe.operation='MAXIMUM'
    safe.inputs[1].default_value=.083
    link(variation,safe.inputs[0])
    link(safe.outputs[0],color.inputs['Scale'])
    link(color.outputs[0],p.inputs['Base Color'])
    rough=calc(scuffs,.412,-.248,'Pressure polish',-714,-140)
    rough=calc(resin,.14,rough,'Tooth',-417,-197)
    rough=calc(wipe,.668,calc(rough,1.,.312,'Satin',-241,-334),'Handling',-48,-206)
    link(rough,p.inputs['Roughness'])
    h=calc(resin,.086,depth,'Cut into resin',-708,-472)
    bump=node('Bump','Compressed skin',18,-523)
    bump.inputs['Distance'].default_value=.000277
    bump.inputs['Strength'].default_value=.73
    link(h,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])


def bumper_finish():
    """Integrate the scuffed patches into the edge material, so overlapping
    wear can never flicker against the rounded lip as the camera moves.
    """
    import numpy as np
    nx,ny=BINDING_MASK_RES
    rng=Random(BINDING_SEED)
    noise=np.random.default_rng(SEED+221)
    paint=np.zeros((ny,nx,4),np.float32)
    u=(np.arange(nx,dtype=np.float32)[None,:]+.5)*W/nx
    v=(np.arange(ny,dtype=np.float32)[:,None]+.5-ny)*.032/ny
    for j,(cx,l) in enumerate(RUBS):
        for k in range(49):
            x=cx+rng.uniform(-.35,.35)*l
            z=-.0033+rng.gauss(.0003*j,.00155)
            power=rng.uniform(.1,.45)
            angle=rng.uniform(-.04,.06)
            radius=l*rng.uniform(.045,.39)
            depth=rng.uniform(.00009,.00058)
            if k in (0,1):
                radius=l*.52
                depth=.004
                power=.085
            i0=max(0,int(nx*(x-radius)/W))
            i1=min(nx,int(nx*(x+radius)/W)+1)
            a=u[:,i0:i1]-x
            b=(v-z-angle*a)/depth
            area=1-(a/radius)**2-b*b
            paint[:,i0:i1,0]+=power*np.maximum(0,area)
    pigment=paint[:,:,0]
    pigment[:]=np.clip(pigment*noise.normal(.97,.34,pigment.shape),0,1)
    paint[:,:,1]=paint[:,:,2]=pigment
    paint[:,:,3]=1
    image=bpy.data.images.new(PREFIX+'Bumper_contact',nx,ny,alpha=False,is_data=True)
    image.pixels.foreach_set(paint.reshape(-1))
    image.update()
    image.pack()
    nt=MATS['Binding'].node_tree
    p=craft.principled(MATS['Binding'])
    co=nt.nodes.new('ShaderNodeTexCoord')
    coords=nt.nodes.new('ShaderNodeMapping')
    coords.inputs['Rotation'].default_value=(-pi/2,0,0)
    coords.inputs['Scale'].default_value=(1/W,1,1/.032)
    coords.inputs['Location'].default_value=(.5,1,0)
    nt.links.new(co.outputs['Object'],coords.inputs[0])
    rub=nt.nodes.new('ShaderNodeTexImage')
    rub.image=image
    rub.extension='EXTEND'
    nt.links.new(coords.outputs[0],rub.inputs[0])
    end=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co.outputs['Object'],end.inputs[0])
    # Restrict to the front edge of the shelf.
    w=nt.nodes.new('ShaderNodeMath')
    w.operation='LESS_THAN'
    nt.links.new(end.outputs[1],w.inputs[0])
    w.inputs[1].default_value=-H/2+.028
    mask=craft._math(nt,'MULTIPLY',rub.outputs[0],w.outputs[0])
    col=p.inputs['Base Color'].links[0].from_socket
    rough=p.inputs['Roughness'].links[0].from_socket
    nt.links.new(craft._mix_color(nt,mask,col,(.118,.106,.084)),p.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',rough,craft._math(nt,'MULTIPLY',mask,.149)),
                 p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.invert=True
    bump.inputs['Distance'].default_value=.000086
    bump.inputs['Strength'].default_value=.67
    nt.links.new(mask,bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])


def edge_repair():
    # Pressure-sensitive cloth repair, slightly skewed as it passes the radius.
    # Both sides are built. The last end wrinkles over the rolled shoulder.
    rng=Random(SEED+7)
    tape=_surface('Repair',(.061,.057,.046),.594,0,144)
    _surface('Frayed',(.131,.111,.088),.78,0,372)
    nt=tape.node_tree
    weave=craft._noise(nt,3500.,1.7)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000089
    bump.inputs['Strength'].default_value=.65
    nt.links.new(weave.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],craft.principled(tape).inputs['Normal'])
    b=Batch('Edge_repair',(X1-.029,Y0+.029,Z))
    radius=.029
    loops=[]
    # inset from perimeter, height, direction of the adhesive layer
    stations=((.011,.000315,0,-1),(.0104,.000326,0,-1),(.008,.000319,0,-1),
              (.006,.00032,0,-1),(.00338,-.00008,.28,-.96),
              (.0013,-.00134,.78,-.63),(-.00006,-.0041,.99,-.14),
              (-.00039,-.009,1,0),(-.00039,-.023,1,0),(-.00023,-.029,1,.22),
              (.00068,-.03137,.66,.75),(.003,-.03243,.25,.94),(.005,-.03243,0,1),
              (.008,-.03212,0,1),(.014,-.03189,0,1))
    for k in range(TAPE_SECTIONS+1):
        t=k/TAPE_SECTIONS
        outer=[]
        inner=[]
        offset=.00084*cos(3*t+.74)+.00016*sin(25*t)+rng.uniform(-.00012,.00012)
        for i,(inset,h,dy,dz) in enumerate(stations):
            a=t*1.799-.086+.213*h/.032
            if k in (0,TAPE_SECTIONS):
                a+=rng.uniform(-.011,.011)
            # Small gathers where the tape has to turn two corners at once.
            lip=max(0,1-i/7)
            inset+=offset*max(0,1-i/3)
            crease=0
            for angle,rise,skew in TAPE_WRINKLES:
                crease+=rise*max(0,1-abs(a-angle-skew*lip)/(.031+.039*lip))**2
            dr=crease*lip**1.2+.000033*sin(33*a+.2*i)
            q=max(0,min(a,pi/2))
            dx=min(a,0)*radius
            dv=max(0,a-pi/2)*radius
            def at(depth):
                r=radius-inset-dy*depth
                return (r*sin(q)+dx,-r*cos(q)+dv,h+dz*depth)
            outer.append(at(-dr))
            inner.append(at(.00034-dr))
        loops.append(outer+inner[::-1])
    n=len(stations)
    b.loft(loops,'Repair',caps=False)
    # Intermittent pale fibres at the sheared edge. Cap each short edge
    # across the tape thickness so its rolled silhouette triangulates cleanly.
    for k in range(TAPE_SECTIONS):
        if rng.random()<.38: b.m[(k+1)*2*n-1]='Frayed'
    for end in (0,TAPE_SECTIONS):
        offset=end*2*n
        for i in range(n-1):
            a=offset+i
            c=offset+2*n-1-i
            b.face((a,a+1,c-1,c) if end else (a,c,c-1,a+1),
                   'Frayed' if rng.random()<.56 else 'Repair')
    b.make()


def build():
    """Install the single STATION collection without changing scene settings."""
    global COL,MATS
    COL=bpy.data.collections.new('STATION')
    bpy.context.scene.collection.children.link(COL)
    MATS={}
    materials()

    laminate()
    shelf()
    straightedge()
    blanking_screw()
    bumper_finish()
    edge_repair()
    hinges()

    rack()
    return_rails()
    fittings()
    gauges()
    labels()
    plate_marks()
    switches()
    knobs()

    seat()
    harness()

    lamp()
    lamp_cord()
    cable_runs()
    test_lead()
