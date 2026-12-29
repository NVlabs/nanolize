"""Flight 376 • side glass and forward entry, in aircraft coordinates.

The handedness here is that of the shared 001. All new meshes are static
relative to the airframe. The glass has a second, keyed return under its
live reflection. The C clock is shifted by base.setup_shot at assembly.
"""
from math import sin, cos, pi, tau, sqrt, atan2, tan, ceil, exp
from random import Random
import bpy
from mathutils import Vector
import base
import shared
import region_cheek_wear as wear_plate

PREFIX = 'CHEEK_'
SEED = 3760319
SIDES = (-1, 1)
LIGHTS = ('SlidingLight', 'AftLight')
# Projected aperture fillets (front upper, rear upper, rear lower, front lower)
RADII = ((.034, .048, .055, .066), (.038, .052, .058, .042))
DENTS = ((.92, .287), (.06, .799))  # fraction of perimeter, by window and side
CATCHES = {(-1,0): ((.81,.015),), (1,0): ((.06,.018),(.52,.017))}
PATCHES = {(-1, 2), (1, 0)}
FRAME_STEP = .018
FRAME_ARC = 14
GLASS_RINGS = 14
SCREW_SPACING = .076
STRAKE_STEPS = 117
# Frame profile and all other fitting dimensions in metres unless marked.
MM = .001

# Interlayer reflection drift in C frames and two cloth passes in metres.
SWEEP = ((1,-1.45),(174,-1.035),(197,-.851),(211,-.731),(225,-.607),
         (239,-.486),(254,-.357),(281,.493),(296,.695),(309,.836),
         (325,1.021),(351,1.27),(400,1.8))
POLISH = ((6.632,.279,.172),(7.605,.326,.207))
REVEAL = (0.,1.5,3.,5.,7.5,10.,14.,19.,25.,30.)  # rebate bands, mm
# Reflected cloud amplitude towards the aft and forward cameras.
ICE_GAIN = (.94,.415)

# Blade, entry and paint. Jamb offsets are measured from the lock axis.
STRAKE_DATA = tuple(zip(base.STRAKE_X, base.STRAKE_EXT))
STENCIL_RUNS = ((6.456,'NE PAS MARCHER'),(7.104,'DO NOT STEP'))
STENCIL_PITCH = .034
BLADE_RETURN = .00127
EDGE_SCUFFS = 8
JAMB_OFFSETS = (-.55,-.20,.22,.59)
LOCK_SCREWS = 3
SERVICE_ROWS = ((8.047,.74,4),(8.045,1.31,6),(10.941,.83,5))  # x, crown angle, count

# (centre x, z, side, direction, length, width) of three old wash remnants.
# All stay aft of SLIDER_END, ending well before the first frame joint.
WASH_LINES = ((7.091,.146,1,-.219,.251,.0104),(7.909,.164,1,-.215,.191,.017),
              (7.204,.114,-1,-.58,.226,.0124))


def handed(s):
    return '.P' if s < 0 else '.S'


class Mesh:
    """Batch one type of hardware. Rings run clockwise in side elevation."""
    def __init__(self, name, side):
        self.name = PREFIX + name + handed(side)
        self.side = side
        self.verts, self.faces, self.ids, self.materials = [], [], [], []

    def add(self, points):
        a = len(self.verts)
        self.verts.extend(points)
        return list(range(a, len(self.verts)))

    def face(self, ids, material, flip=False):
        reverse = (self.side < 0) != flip
        self.faces.append(ids[::-1] if reverse else ids)
        if material not in self.materials:
            self.materials.append(material)
        self.ids.append(self.materials.index(material))

    def bridge(self, inner, outer, material, closed=True, flip=False):
        n = len(inner)
        for i in range(n if closed else n-1):
            j = (i+1) % n
            self.face((inner[i],outer[i],outer[j],inner[j]),material,flip)

    def link(self, smooth=True):
        if not self.verts:
            return
        data = bpy.data.meshes.new(self.name)
        data.from_pydata(self.verts, [], self.faces)
        data.update()
        for mat in self.materials:
            data.materials.append(mat)
        data.polygons.foreach_set('material_index',self.ids)
        if smooth:
            data.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        ob = bpy.data.objects.new(self.name,data)
        self.collection.objects.link(ob)
        ob.parent = base.jet()
        return ob


def enamel(m, colour=None, rough=None, metal=None, coat=None):
    p = m.node_tree.nodes.get('Principled BSDF')
    if colour:
        m.diffuse_color = shared._linear(colour)
        p.inputs['Base Color'].default_value = m.diffuse_color
    for socket,v in (('Roughness',rough),('Metallic',metal),('Coat Weight',coat)):
        if v is not None:
            for link in list(p.inputs[socket].links):
                m.node_tree.links.remove(link)
            p.inputs[socket].default_value = v
    return m


def finishes():
    m = {k:shared.finish(k,PREFIX+'Hardware') for k in
         ['white','alloy','steel','rubber','gasket','well','red','seam','ink']}
    def add(name,ref,*args):
        mat = m[ref].copy()
        mat.name = PREFIX+name
        m[name] = enamel(mat,*args)
    add('Land','white','#E6E6DF',None,.065,.46)
    add('Rematched','white','#E1DED4',None,.06,.32)
    add('Cured','rubber','#3F3B39')
    add('Kerf','ink','#26262B',.55,.02)
    add('Buried','gasket','#514439',.36,.18)
    add('Primer','seam','#AC9981',.43,.14)
    add('Alclad','alloy','#9FA8A9',None,.72)
    add('Touch','white','#CED0C9',None,.16,.22)
    add('Bronzed','alloy','#A4947F',None,.69)
    add('Bright','alloy','#C4C8C9',.23)
    add('Dural','alloy','#CCD0CD',.28,.53,.08)
    add('Driver','steel','#9E998D',.315,.46)
    add('Caulk','rubber','#463E35',.455,.09)
    add('Glaze','rubber','#343434',.31,.07,.13)
    add('Rebead','rubber','#544F47',.39,.05,.085)
    add('Putty','rubber','#70675B',.49,.035)
    add('Smoothed','rubber','#564D42',.29,.068)
    add('Flank','seam','#B1B0AA',.37,.04,.38)
    add('Washed','seam','#CAC9C1',.38,.04,.36)
    add('Oxide','red','#B13849',.32,.05,.43)
    add('Faded','red','#CA625F',.34,.052,.46)
    add('Rub','seam','#979996',.39,.28,.085)
    aged_finishes(m)
    return m


def belt(image):
    """The fore and aft cut rings are already isolated in the welded hull."""
    mat = base.paint('CHEEK')
    t = mat.node_tree
    co = next(n for n in t.nodes if n.type=='TEX_COORD')
    grain = t.nodes.new('ShaderNodeTexNoise')
    grain.location = (-720,60)
    grain.label = 'Acrylic clearcoat • size of spray'
    grain.inputs['Scale'].default_value = 290
    grain.inputs['Detail'].default_value = 3
    t.links.new(co.outputs['Object'],grain.inputs[0])
    satin = t.nodes.new('ShaderNodeMapRange')
    satin.location = (-450,60)
    satin.inputs[3].default_value = .036
    satin.inputs[4].default_value = .070
    t.links.new(grain.outputs[0],satin.inputs[0])
    wash(Graph(mat),co.outputs['Object'],satin.outputs[0])
    wear_plate.apply(Graph(mat),image,True)
    # A painted stroke casts no separate shadow.
    ink = shared.finish('ink',PREFIX+'Lettering')
    # A continuous varnish follows the underlying shell, including across
    # disconnected strokes. Keep the artwork and its ink colour unaltered.
    g = Graph(ink)
    pos = g.node('TexCoord').outputs['Object']
    film = g.noise(pos,8.,4.)
    g.put(g.p.inputs['Coat Weight'],.87)
    g.put(g.p.inputs['Coat IOR'],1.66)
    g.put(g.p.inputs['Coat Roughness'],g.remap(film,.24,.76,.111,.177))
    g.put(g.p.inputs['Roughness'],g.remap(film,.17,.82,.235,.326))
    g.put(g.p.inputs['Specular IOR Level'],.71)
    g.layout()
    for s in SIDES:
        title = base.part('Concorde',s)
        title.visible_shadow = False
        title.data.materials[0] = ink
        # The capital's upper terminal has the reverse winding. Match the
        # local face orientation so Cycles can shade either side correctly.
        normals = []
        for v in title.data.vertices:
            n = normal_at(v.co,s)
            normals.append(n if v.normal.dot(n)>0 else -n)
        title.data.normals_split_custom_set_from_vertices(normals)


def rounded(corners, radii, arc=8, step=.026):
    """Circular tangent fillets in a local developed chart. Each point
    returns (position, exterior normal). Concentric offsets share tangents.
    """
    points = []
    for i,p in enumerate(corners):
        left = (corners[i-1]-p).normalized()
        right = (corners[(i+1)%len(corners)]-p).normalized()
        a = left.angle(right)*.5
        r = radii[i]
        c = p + (left+right).normalized()*(r/sin(a))
        n0 = (p+left*r/tan(a)-c).normalized()
        n1 = (p+right*r/tan(a)-c).normalized()
        points.append((c,r,atan2(n0.y,n0.x),-n0.angle(n1)))
    contour = []
    for i,(c,r,theta,turn) in enumerate(points):
        for j in range(arc+1):
            a = theta + turn*j/arc
            n = Vector((cos(a),sin(a)))
            contour.append((c + r*n,n))
        start = contour[-1][0]
        q,b,t,_ = points[(i+1)%len(points)]
        end = q + Vector((cos(t),sin(t)))*b
        count = max(1,ceil((end-start).length/step))
        contour.extend((start.lerp(end,j/count),n) for j in range(1,count))
    return contour


def rect(x,z,w,h,r,arc=6,step=.024):
    corners = [Vector((x+i*w*.5,z+j*h*.5)) for i,j in ((-1,1),(1,1),(1,-1),(-1,-1))]
    return rounded(corners,[r]*4,arc,step)


def skin(s):
    return lambda p,d:base.side_skin(p.x,p.y,s,d)


def profile(mesh, contour, surface, rows, dent=None):
    """Offset and height in mm. Material belongs to the strip just ended."""
    last = None
    for a,h,mat in rows:
        def point(i,p,n):
            da,dh = dent(i,a) if dent else (0,0)
            return surface(p+n*((a+da)*MM),(h+dh)*MM)
        ring = mesh.add(point(i,p,n) for i,(p,n) in enumerate(contour))
        if last is not None:
            mesh.bridge(last,ring,mat)
        last = ring
    return last


def fill(mesh, contour, surface, centre, height, material, steps=6):
    root = mesh.add([surface(centre,height)])[0]
    for i in range(1,steps+1):
        ring = mesh.add(surface(centre.lerp(p,i/steps),height) for p,n in contour)
        if i==1:
            for j,v in enumerate(ring):
                mesh.face((root,ring[j-1],v),material)
        else:
            mesh.bridge(last,ring,material)
        last = ring


def distances(contour,offset):
    run = [0.]
    for i,(p,n) in enumerate(contour):
        q,b = contour[(i+1)%len(contour)]
        run.append(run[-1]+(q+offset*b-p-offset*n).length)
    return run


def along(contour,run,t,offset):
    d = (t%1)*run[-1]
    j = next(i for i in range(len(contour)) if run[i+1]>d)
    f = (d-run[j])/(run[j+1]-run[j])
    p,n = contour[j]
    q,m = contour[(j+1)%len(contour)]
    normal = n.lerp(m,f).normalized()
    return p.lerp(q,f)+offset*normal,normal


def head(mesh,m,centre,normal,r,rng,mat='alloy',precision=False,slotted=False):
    """Flush head in a shallow countersink. On the visible glazing the cross
    is milled into the face so a tiny flash comes and goes along its edges."""
    e = Vector((1,0,0))
    a = (e-normal*e.dot(normal)).normalized()
    b = mesh.side*normal.cross(a)
    phase = rng.random()*pi
    c,s = cos(phase),sin(phase)
    def pos(x,y,z):
        return centre + r*(a*(x*c-y*s)+b*(x*s+y*c)+normal*z)
    def ring(radius,h,steps):
        return mesh.add(pos(radius*cos(i*tau/steps),radius*sin(i*tau/steps),h)
                        for i in range(steps))
    steps = 24 if precision else 12
    last = ring(1.16,-.19,steps)
    for radius,h,finish in ((1.12,.008,'Washed'),(.994,.019,'seam'),(.958,.008,'Kerf'),
                            (.879,.069,mat),(.751,.091,mat)):
        row = ring(radius,h,steps)
        mesh.bridge(row,last,m[finish])
        last = row
    if slotted:
        # Four replacement screws with a single cut. Keep the walls
        # of the slot high enough to catch light on their milled edge.
        for j in (0,12):
            sign = 1 if not j else -1
            inner = mesh.add(pos(x*sign,y*sign,.092) for x,y in
                             ((-.612,.105),(.612,.105)))
            outer = last[j:j+12]+[last[(j+12)%24]]
            mesh.face(outer+inner,m[mat])
            wall = mesh.add(pos(x*sign,.076*sign,-.033) for x in (-.568,.568))
            mesh.bridge(inner,wall,m['Driver'],False,True)
            if j:
                mesh.face(floor+wall,m['well'],True)
                for tip in (0,1):
                    mesh.face([end[1-tip],inner[tip],wall[tip],floor[1-tip]],m['steel'],tip==1)
            end,floor = inner,wall
        return
    if not precision:
        mesh.face(last,m[mat])
        slit = mesh.add(pos(x,y,.103) for x,y in ((-.56,-.089),(.56,-.089),(.56,.089),(-.56,.089)))
        mesh.face(slit,m['well'])
        return
    # Four lobes of the recess with a chamfer rolled by the driver tip.
    points = []
    for i in range(4):
        ca,sa = cos(i*pi/2),sin(i*pi/2)
        for x,y in ((.52,0),(.485,.096),(.223,.104),(.126,.126),(.104,.223),(.096,.485)):
            points.append((x*ca-y*sa,x*sa+y*ca))
    for scale,h,key in ((1.08,.095,mat),(.96,.075,'steel'),(.72,-.005,'well')):
        row = mesh.add(pos(x*scale,y*scale,h) for x,y in points)
        mesh.bridge(row,last,m[key])
        last = row
    mesh.face(last,m['Kerf'])


def normal_at(p,s):
    x,_,z = p
    tx = base.side_skin(x+.002,z,s)-base.side_skin(x-.002,z,s)
    tz = base.side_skin(x,z+.002,s)-base.side_skin(x,z-.002,s)
    return s*tz.cross(tx).normalized()


class Window:
    def __init__(self,s,k):
        self.s,self.k = s,k
        self.tag = LIGHTS[k]
        self.name = self.tag+handed(s)
        self.mid = base.pane_uv(self.tag,s,.5,.5,0)
        self.norm = normal_at(self.mid,s)
        # Develop from the tangent at centre. Avoid the shortening of the upper rim.
        self.stretch = sqrt(1+(self.norm.z/self.norm.y)**2)
        def chart(u,v):
            p = base.pane_uv(self.tag,s,u,v,0,False)
            return Vector((p.x,p.z*self.stretch))
        self.centre = chart(.5,.5)
        self.outline = rounded([chart(u,v) for u,v in ((0,0),(1,0),(1,1),(0,1))],
                               RADII[k],FRAME_ARC,FRAME_STEP)

    def surface(self,p,h):
        return base.side_skin(p.x,p.y/self.stretch,self.s,h)


# --------------------------------------------------------------------------
# Triplex. The outer face sees the real moving cloud field. Underneath that,
# approximate the weak, broken second return of the interlayer in ray space.
# This is a coloured substrate, never emission, and leaves the dark well and
# fine straw edge inside the opening. Phase is in C frames, increasing north.
class Graph:
    """Small local shader helper. Node layout follows the links for inspection."""
    def __init__(self,material):
        self.tree = material.node_tree
        self.p = self.tree.nodes.get('Principled BSDF')

    def put(self,socket,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.tree.links.new(v,socket)
        elif v is not None:
            socket.default_value = v
        return socket

    def node(self,name,*params,**kwargs):
        n = self.tree.nodes.new('ShaderNode'+name)
        for k,v in kwargs.items():
            setattr(n,k,v)
        for i,v in enumerate(params):
            self.put(n.inputs[i],v)
        return n

    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]

    def vector(self,op,*args):
        n = self.node('VectorMath',*args,operation=op)
        return n.outputs['Value' if op in ('LENGTH','DOT_PRODUCT') else 'Vector']

    def noise(self,point,scale,detail=3.,rough=.54):
        n = self.node('TexNoise',point)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return n.outputs[0]

    def remap(self,x,a,b,lo=0.,hi=1.):
        return self.node('MapRange',x,a,b,lo,hi,interpolation_type='SMOOTHSTEP').outputs[0]

    def mix(self,f,a,b,blend='MIX'):
        return self.node('MixRGB',f,a,b,blend_type=blend).outputs[0]

    def layout(self):
        # Place after wiring so changes in graph depth remain readable.
        columns, parents = {}, {}
        for link in self.tree.links:
            parents.setdefault(link.to_node,[]).append(link.from_node)
        def walk(n,depth):
            if columns.get(n,-1) >= depth:
                return
            columns[n] = depth
            for source in parents.get(n,()):
                walk(source,depth+1)
        walk(self.tree.nodes.get('Material Output'),0)
        for i in set(columns.values()):
            batch = [n for n,d in columns.items() if d==i]
            for j,n in enumerate(batch):
                n.location = (320-265*i,230+((len(batch)-1)*.5-j)*475)


def wipe_arc(g,w,co):
    """One partial arc per starboard light from a damp polishing cloth."""
    x,z,r = POLISH[w.k]
    delta = g.vector('SUBTRACT',co,(x,0.,z))
    p = g.vector('MULTIPLY',delta,(1,0,w.stretch))
    # A broad elbow stroke eases at the end. The cloth twists and the
    # outside of the trail loses contact before the inside.
    across = g.vector('DOT_PRODUCT',p,(.63,0.,-.78))
    bias = g.math('MULTIPLY_ADD',across,.109,1.)
    dist = g.math('MULTIPLY',g.vector('LENGTH',p),bias)
    wobble = g.math('MULTIPLY_ADD',g.noise(co,8.7,2.3),.0136,-.0068)
    rad = g.math('ADD',dist,wobble)
    threads = g.node('TexNoise',None,rad,noise_dimensions='1D',label='Chamois')
    threads.inputs['Scale'].default_value = 282
    threads.inputs['Detail'].default_value = 2.
    fine = g.remap(threads.outputs[0],.41,.69,.04,1.)
    sector = g.remap(g.noise(co,10.9,3.2,.59),.445,.662)
    strain = g.math('MULTIPLY_ADD',across, .16, r)
    band = g.remap(g.math('ABSOLUTE',g.math('SUBTRACT',rad,strain)),.001,.039,1.,0.)
    return g.math('MULTIPLY',g.math('MULTIPLY',fine,sector),band)


def buried_return(g,w,r):
    phase = g.node('VectorMath',r,operation='SUBTRACT',label='Northbound ice • C clock')
    phase.name = PREFIX+'Northbound ice'
    for c,y in SWEEP:
        phase.inputs[1].default_value = (0.,y,0.)
        phase.inputs[1].keyframe_insert('default_value',index=1,frame=c)
    ray = phase.outputs[0]
    offset = g.vector('DOT_PRODUCT',ray,(0,1,-.737))
    # From high astern the ragged lip cuts the ray fan obliquely. Hold
    # its centre on the forward pane and stretch the slant downwind.
    north = g.node('SeparateXYZ',r).outputs['Y']
    edge_on = g.remap(north,-.39,.12,1.22,0.)
    shear = g.math('ADD',north,.438)
    offset = g.math('MULTIPLY_ADD',edge_on,shear,offset)
    wind = g.vector('MULTIPLY',ray,(1.65,.65,1.12))
    warp = g.math('MULTIPLY_ADD',g.noise(wind,6.9,4.7,.58),.204,-.102)
    d = g.math('ADD',offset,warp)
    ice = g.remap(g.math('ABSOLUTE',d),.006,.083,1.,0.)
    # A torn seam along the back of the lip, separated from the main return.
    curl = g.remap(g.math('ABSOLUTE',g.math('ADD',d,.109)),.001,.028,.47,0.)
    field = g.math('ADD',ice,curl)
    structure = g.remap(g.noise(wind,16.,5.,.6),.34,.66,.19,1.)
    # In the forward close-up these panes see the darker, leeward end.
    gain = g.remap(north,-.24,.47,*ICE_GAIN)
    crest = g.math('MULTIPLY',g.math('MULTIPLY',field,structure),gain)
    ice_colour = g.mix(crest,low_sky(g,w,r,phase),(.485,.538,.573,1))
    # Thin sunward margin. Break it with shear and leave one end unlit.
    ripple = g.noise(wind,33.,4.5,.61)
    scallop = g.math('MULTIPLY_ADD',ripple,.043,-.035)
    lip = g.math('ADD',g.math('MULTIPLY_ADD',warp,.79,offset),scallop)
    lit_margin = g.remap(g.math('ABSOLUTE',lip),.0013,.022,1.,0.)
    tear = g.remap(ripple,.332,.582,.04,1.)
    edge = g.math('MULTIPLY',g.math('MULTIPLY',lit_margin,tear),gain)
    return g.mix(edge,ice_colour,(.938,.923,.880,1.))


def low_sky(g,w,r,phase):
    # Cold colour through the laminate. The high air is clearest, the sea
    # dark below -3.27 degrees. A far horizontal wisp shears more slowly than
    # the close one. Both are carried by the same motion in reflection space.
    z = g.node('SeparateXYZ',r).outputs['Z']
    height = g.remap(z,.061,.322,1.,0.)
    high = (.044,.058,.097,1.) if not w.k else (.068,.083,.096,1.)
    low = (.169,.291,.443,1.) if not w.k else (.127,.211,.249,1.)
    sea = (.017,.028,.054,1.) if not w.k else (.031,.044,.058,1.)
    sky = g.mix(g.remap(z,-.079,.107),sea,g.mix(height,high,low))
    slow = g.vector('MULTIPLY',phase.outputs[0],(.0,.092,-.003))
    v = g.vector('ADD',r,slow)
    # The two banks are distant enough to pass slowly through the return.
    # One is low in the haze. The upper lip grazes the glass as the jet climbs.
    wind = g.vector('MULTIPLY',v,(1.,.81,3.14))
    field = g.noise(wind,54.,4.4,.63)
    roll = g.math('MULTIPLY_ADD',g.noise(v,23.,4.4,.63),.044,-.022)
    broken = g.math('ADD',z,roll)
    for altitude,spread,power in ((-.049,.017,.402),(.147,.014,.34)):
        dz = g.math('SUBTRACT',broken,altitude)
        veil = g.remap(g.math('ABSOLUTE',dz),.001,spread,1.,0.)
        white = g.remap(field,.35,.717,.016,power)
        sky = g.mix(g.math('MULTIPLY',veil,white),sky,(.528,.573,.596,1.))
    # Broken tops emerge from the reflected haze at the Atlantic dip.
    # A cool base and a thinner warm edge live in the same angular field.
    drift = g.vector('MULTIPLY',v,(1.1,.94,1.82))
    lift = g.remap(g.noise(drift,23.,4.2,.65),.35,.668,.0,.035)
    cut = g.math('MULTIPLY_ADD',field,.028,-.014)
    fog = g.math('ADD',g.math('ADD',z,.056),cut)
    back = g.math('SUBTRACT',fog,lift)
    body = g.math('MULTIPLY',g.remap(fog,-.011,.004),g.remap(back,-.0048,.0041,1.,0.))
    lit = g.remap(g.math('ABSOLUTE',back),.0003,.0061)
    gaps = g.remap(g.noise(drift,51.,4.2,.63),.359,.608,.0,.634)
    tint = g.mix(lit,(.857,.871,.861,1.),(.224,.304,.361,1.))
    sky = g.mix(g.math('MULTIPLY',body,gaps),sky,tint)
    return sky


def spacer(g,c,pos):
    """Parallax of the clamp under the laminate. At oblique angles one
    return shows while the opposite one disappears behind the lip."""
    edge = g.node('Attribute',attribute_name=PREFIX+'Rebate')
    v = g.node('NewGeometry').outputs['Incoming']
    incidence = g.vector('DOT_PRODUCT',v,edge.outputs['Vector'])
    border = g.node('Attribute',attribute_name=PREFIX+'Distance').outputs['Fac']
    # The cement bed wanders a fraction of a millimetre along the inner edge.
    roll = g.math('MULTIPLY_ADD',g.noise(pos,9.2,2.),2.35,17.1)
    depth = g.math('MULTIPLY_ADD',incidence,roll,border)
    aperture = g.remap(depth,7.2,16.)
    # The cement line is slightly uneven. One edge of the captured metal
    # strip shows at grazing incidence and ghosts through the second sheet.
    ragged = g.math('MULTIPLY_ADD',g.noise(pos,128.,2.7),1.8,-.9)
    line = g.math('ADD',g.math('SUBTRACT',depth,4.3),ragged)
    shape = g.remap(g.math('ABSOLUTE',line),.82,2.92,1.,0.)
    gleam = g.remap(g.noise(pos,17.,2.5),.313,.681,.45,1.)
    foil = g.math('MULTIPLY',shape,gleam)
    g.put(g.p.inputs['Metallic'],g.math('MULTIPLY_ADD',foil,.286,.033))
    strip = g.mix(foil,(.008,.009,.012,1.),(.623,.441,.211,1.))
    offset = g.math('ABSOLUTE',g.math('SUBTRACT',depth,11.6))
    echo = g.remap(offset,.37,2.93,.63,.0)
    # A faint second image, losing definition as the cloth reaches the lip.
    echo = g.math('MULTIPLY',echo,g.remap(g.noise(pos,22.7),.2,.73,.18,.97))
    pane = g.mix(aperture,strip,c)
    pane = g.mix(echo,pane,(.272,.398,.459,1.))
    wedge = g.remap(depth,13.,28.,.145,0.)
    pane = g.mix(wedge,pane,strip)
    # The edge of the next sheet is visible obliquely at the bottom
    # of the opening. A fine sliver of light comes back off the bevel.
    rear = g.math('MULTIPLY_ADD',incidence,33.,border)
    rear = g.math('MULTIPLY_ADD',ragged,.56,rear)
    edge = g.remap(g.math('ABSOLUTE',g.math('SUBTRACT',rear,4.2)),.4,3.8)
    sheen = g.mix(edge,(.698,.748,.71,1.),(.096,.139,.183,1.))
    shelf = g.remap(rear,-6.8,3.3)
    shelf = g.math('MULTIPLY',shelf,g.remap(rear,5.3,11.,.63,.0))
    shelf = g.math('MULTIPLY',shelf,g.remap(incidence,-.12,-.44))
    shelf = g.math('MULTIPLY',shelf,g.remap(border,27.,35.,1.,.0))
    # Slightly green cast through the doubled margin, under the outer film.
    cast = g.remap(depth,8.,42.,.17,.0)
    pane = g.mix(cast,pane,(.892,1.7,1.04,1.),'MULTIPLY')
    return g.mix(g.math('MULTIPLY',shelf,gleam),pane,sheen),border


def edges(g,pos,tint,rough):
    """A few dry flecks in the strip the wiping cloth couldn't reach."""
    tint,border = spacer(g,tint,pos)
    margin = g.remap(border,1.,31.,1.,0.)
    feather = g.remap(g.noise(pos,26.,4.),.4,.63,.025,1.)
    rubbed = g.math('MULTIPLY',feather,margin)
    motes = g.node('TexVoronoi',pos,label='Trace of dried polish')
    motes.inputs['Scale'].default_value = 87.
    dust = g.remap(motes.outputs['Distance'],.042,.169,1.,0.)
    dust = g.math('MULTIPLY',dust,rubbed)
    dirt = g.math('MULTIPLY_ADD',rubbed,.117,dust)
    tint = g.mix(dirt,tint,(.53,.461,.362,1.))
    rough = g.math('MULTIPLY_ADD',rubbed,.105,rough)
    return tint,g.math('MULTIPLY_ADD',dust,.26,rough)


def glass_material(w):
    hazy = w.s>0 and w.k==1
    mat = shared.finish('glass',PREFIX+w.name)
    g = Graph(mat)
    p = g.p
    p.inputs['Coat Weight'].default_value = .133
    p.inputs['Coat Tint'].default_value = (.74,.81,.89,1.)
    p.inputs['Specular Tint'].default_value = (.53,.61,.72,1.)
    p.inputs['IOR'].default_value = 1.51
    p.inputs['Specular IOR Level'].default_value = .21
    co = g.node('TexCoord')
    pos = co.outputs['Object']
    tint = buried_return(g,w,co.outputs['Reflection'])
    fine = g.noise(pos,112.,2.2)
    rough = g.remap(fine,.18,.84,.038,.073)
    if w.s>0:
        wipe = wipe_arc(g,w,pos)
        rough = g.math('MULTIPLY_ADD',wipe,.172,rough)
        tint = g.mix(g.math('MULTIPLY',wipe,.17),tint,(.372,.391,.403,1.))
    if hazy:
        rough = g.math('ADD',rough,.061)
    tint,rough = edges(g,pos,tint,rough)
    if w.s<0:
        # The port cheek is directly sunlit. Suppress diffuse colour under
        # this side's laminate so it doesn't turn the ice into a white patch.
        # The live reflection on the outside stays at the same strength.
        tint = g.mix(.245,(.005,.008,.012,1.),tint)
    g.put(p.inputs['Coat Roughness'],rough)
    g.put(p.inputs['Roughness'],g.math('ADD',rough,.037))
    g.put(p.inputs['Base Color'],tint)
    g.layout()
    base.flight_keys(g.tree).name = PREFIX + w.name + '.Laminate'
    return mat


def glass(w):
    mesh = Mesh(w.tag+'.Triplex',w.s)
    # A narrow return inside the glass, continued into a low curvature field.
    # Rebate depth is stored in mm. The perimeter vector is in world space.
    inner = [(p-REVEAL[-1]*MM*n,n) for p,n in w.outline]
    mat = glass_material(w)
    fill(mesh,inner,w.surface,w.centre,.00265,mat,GLASS_RINGS)
    count = len(w.outline)
    last = list(range(len(mesh.verts)-count,len(mesh.verts)))
    # Continue distance into the clear field. A constant beyond the last
    # band lets the oblique return reach the centre along radial faces.
    distances = [190.]
    for i in range(1,GLASS_RINGS+1):
        distances.extend(REVEAL[-1]+(p-w.centre).length*(1-i/GLASS_RINGS)/MM
                         for p,n in inner)
    for d in reversed(REVEAL[:-1]):
        ring = mesh.add(w.surface(p-MM*d*n,.00265) for p,n in w.outline)
        mesh.bridge(last,ring,mat)
        distances.extend([d]*count)
        last = ring
    ob = mesh.link()
    edge, normals = [], []
    for i,(v,d) in enumerate(zip(mesh.verts,distances)):
        x,_,z = v
        n = normal_at(v,w.s)
        e = w.outline[(i-1)%count][1]
        # Extend a unit transverse field across the rebate only.
        f = Vector((e.x,0,e.y/w.stretch))
        f.y = -(n.x*f.x+n.z*f.z)/n.y
        f.normalize()
        edge.extend(base.JET_MATRIX @ f)
        # Almost planar, with heat-formed edge roll and two slow optical ripples.
        lean = .211 if not w.k else .243
        norm = w.norm.lerp(n,lean)
        norm += .024*max(0.,1.-d/26.)**2*f
        norm.x += .0028*sin(17*x-5*z)+.0007*cos(57*z+18*x)
        norm.z += .0035*cos(24*z+6*x)+.00046*sin(67*x+48*z)
        normals.append(norm.normalized())
    ob.data.normals_split_custom_set_from_vertices(normals)
    vec = ob.data.attributes.new(PREFIX+'Rebate','FLOAT_VECTOR','POINT')
    vec.data.foreach_set('vector',edge)
    attr = ob.data.attributes.new(PREFIX+'Distance','FLOAT','POINT')
    attr.data.foreach_set('value',distances)


def aged_finishes(m):
    """Localized rub and age. Leave the uninterrupted white fields clean."""
    for name,strength,tint in (('Land',.067,(.37,.335,.29,1.)),
                               ('Alclad',.16,(.23,.202,.173,1.)),
                               ('alloy',.075,(.28,.272,.26,1.)),
                               ('rubber',.37,(.011,.008,.007,1.)),
                               ('Cured',.26,(.028,.027,.021,1.))):
        g = Graph(m[name])
        pos = next(n for n in g.tree.nodes if n.type=='TEX_COORD').outputs['Object']
        fine = g.noise(pos,382.,2.8,.57)
        p = g.p
        speckle = g.remap(fine,.41,.78)
        first = g.noise(pos,42.,3.5,.62)
        masks = g.math('MULTIPLY',speckle,g.remap(first,.3,.63,0.,strength))
        current = p.inputs['Base Color'].default_value[:]
        g.put(p.inputs['Base Color'],g.mix(masks,current,tint))
        if name == 'Land':
            g.put(p.inputs['Coat Roughness'],g.remap(first,.22,.72,.048,.144))
        if name in ('rubber','Cured'):
            g.put(p.inputs['Roughness'],g.remap(fine,.18,.83,.415,.665))
        g.layout()


def witness_marks(w,mesh,m,pt,r,at):
    """Small crescents of exposed primer and star-shaped nicks at heads
    which have been backed out. Reject the quiet stretches outright."""
    rng = Random(SEED+101*w.s+320*w.k+at)
    if rng.random()>.39:
        return
    phase = rng.uniform(0,tau)
    for j in range(rng.choice((1,1,2,3))):
        centre = phase+rng.uniform(-.76,.98)
        span = rng.uniform(.24,1.25)
        width = rng.uniform(.28,.71)
        tone = m[rng.choice(('Washed','Flank','Primer','Primer','Alclad'))]
        for k in range(8):
            a = centre+span*(k/7-.5)
            delta = Vector((cos(a),sin(a)))
            bite = width*(.028+sin(pi*k/7))*rng.uniform(.34,1.24)
            ring = mesh.add(w.surface(pt+r*factor*delta,h)
                            for factor,h in ((1.044,.00289+j*.00003),
                                             (1.14+bite,.00283+j*.00003)))
            if k:
                mesh.bridge(prev,ring,tone,False)
            prev = ring


def frame(w,m):
    """Contact strip, buried adhesive, elastomer heel, alloy flashing and land."""
    mesh = Mesh(w.tag+'.Clamp',w.s)
    bead = 'Cured' if w.s>0 and w.k==1 else 'rubber'
    crown = 'Rebead' if bead=='Cured' else 'Glaze'
    rows = [(-3.6,2,None),(-3.1,2.85,'Kerf'),(-1.7,3.03,'Caulk'),
            (-.7,3.1,'well'),(.05,4.1,'Kerf'),(.6,4.6,crown),
            (1.7,5.0,crown),(4.3,5.16,bead),(6.4,5.25,bead),(7.25,4.95,crown),
            (7.96,3.6,'Kerf'),(8.5,3.58,'Kerf'),(9.15,4.5,bead),
            (10.1,4.65,crown),(11.6,4.46,crown),(12.3,3.18,'well'),
            (13.4,3.15,'well'),(14.1,3.78,'Bright'),(14.7,3.84,'alloy'),
            (16.8,3.74,'Dural'),(17.6,3.4,'steel'),(18.2,2.16,'Kerf'),
            (18.95,2.28,'gasket'),(20.1,2.81,'Land'),(22.4,2.87,'Land'),
            (25.2,2.73,'Land'),(42.,2.64,'Land'),(44.,2.36,'Land'),
            (45.,1.4,'Flank'),(45.58,.72,'gasket'),(46.65,.55,'seam'),
            (47.8,.48,'Washed'),(48.4,-.8,'Land')]
    run = distances(w.outline,.006)
    centre = DENTS[w.k][int(w.s==1)]
    def dent(i,d):
        phase = run[i]/run[-1]
        fall = exp(-((d-5)/5.85)**4)
        press = exp(-((phase-centre)/.012)**2)
        tool = .25*sin(phase*tau*17+w.k)+.136*cos(phase*tau*29)
        # The aft replacement bead stands a little wider under the flash.
        spread = 1.03 if bead=='Cured' else .0
        edge = exp(-((d-46)/2.5)**4)
        lip = exp(-((d-1)/4.)**4)
        roll = tool-.34*press-.34*sin(phase*tau*7)
        # Allow the compressed inner shoulder to spread under the retainer.
        bulge = exp(-((d-2.)/5.)**2)
        da = fall*(tool+spread*.55)+edge*.65*roll+lip*roll
        da -= bulge*(1.39*press+spread)
        dh = fall*(tool*.48-press*1.33+spread*.27)+edge*.18*roll
        return da,dh
    profile(mesh,w.outline,w.surface,[(x,h,m.get(k)) for x,h,k in rows],dent)
    mesh.link()


def bedding(w,m):
    """Interrupted slivers of softened sealant just inside the compression
    bead. Most of it has been wiped away. The inner edge dies in the glass."""
    if w.s<0:
        return
    mesh = Mesh(w.tag+'.Cement',w.s)
    runs = ((.238,.076),(.468,.086),(.729,.053),(.828,.027),(.928,.036))
    if w.k:
        runs = ((.754,.067),(.85,.032))
    run = distances(w.outline,-.002)
    rng = Random(SEED+399*w.k)
    for j,(start,length) in enumerate(runs):
        count = ceil(length*run[-1]/.00217)
        for i in range(count+1):
            t = i/count
            p,n = along(w.outline,run,start+t*length,0.)
            thick = sin(t*pi)**.58*(.95+.286*sin(14*t+j)+.15*cos(43*t)+rng.uniform(-.17,.16))
            # Inner foot disappears below the outer sheet at 2.65 mm.
            lane = [(-2.1-3.95*thick,2.43),(-1.9-3.26*thick,2.67+.31*thick),
                    (-1.71-1.7*thick,2.8+.52*thick),(-.24,2.7+.29*thick)]
            section = mesh.add(w.surface(p+n*(x*MM),h*MM) for x,h in lane)
            if i:
                tone = 'Smoothed' if (i+3*j)%37<14 else 'Putty'
                for k,finish in enumerate(('Caulk',tone,'Buried')):
                    mesh.face((last[k],last[k+1],section[k+1],section[k]),m[finish])
            last = section
    mesh.link()


def fasteners(w,m,rng):
    mesh = Mesh(w.tag+'.Fasteners',w.s)
    run = distances(w.outline,.033)
    count = round(run[-1]/SCREW_SPACING)
    wear = Random(1303+w.k+30*w.s)
    w.holes = []
    for i in range(count):
        # A fitter works in from each end of a run. The pitches close
        # up a little at the bends. Keep the catch's screw clear.
        f = (i+.36+wear.uniform(-.048,.047)+.077*sin(i*1.14))/count
        pt,n = along(w.outline,run,f,.033+rng.uniform(-.00095,.00095))
        loc = w.surface(pt,.00280)
        slot = w.s>0 and i in ((4,18,27) if not w.k else (24,))
        radius = rng.uniform(.00429,.0048)
        if slot:
            radius = .00514
        w.holes.append((loc,radius,slot))
        witness_marks(w,mesh,m,pt,radius,i)
        finish = rng.choice(['alloy','Alclad','alloy','Bright','Touch','Flank','Touch',
                             'Washed','Dural','Bronzed'])
        if w.s>0 and not w.k and i<9:
            finish = ('Dural','Washed','Touch','Alclad','Driver','Dural',
                      'alloy','Alclad','Touch')[i]
        head(mesh,m,loc,normal_at(loc,w.s),radius,rng,
             'Driver' if slot else finish,precision=(w.s>0),slotted=slot)
    mesh.link()


def catches(w,m,rng):
    """Shallow bent alloy tangs. Screw roots on the land, noses on the seal."""
    mesh = Mesh(w.tag+'.Catches',w.s)
    run = distances(w.outline,.021)
    for t,width in CATCHES.get((w.s,w.k),()):
        point,n = along(w.outline,run,t,.021)
        e = Vector((n.y,-n.x))
        def transform(p,h):
            # Jog the pressing over the alloy step. Roll under at the nose.
            z = min(1., max(0.,(.002-p.y)/.011))
            bent = .00285+.00299*z*z*(3.-2.*z)-.00081*max(0.,(-p.y-.0127)/.003)
            u = p.x*(1.0-.29*z)
            # A swaged rib stiffens the bent tongue. The tip of the
            # rib tapers away just before it bears on the rubber.
            rib = exp(-((p.x+.00038)/.0033)**2-((p.y+.0066)/.0069)**4)
            rise = .00036*max(0.,1.-(p.x*2/width)**2)*z+.00148*rib
            return w.surface(point+e*(u+.050*p.y)+n*p.y,bent+h+rise)
        loop = rect(0.,-.002,width,.027,.0031,5,.0024)
        fill(mesh,loop,transform,Vector((0.,-.002)),.00173,m['Dural'],12)
        profile(mesh,loop,transform,[(0,1.73,None),(.36,1.65,m['Bright']),
                    (.72,1.18,m['alloy']),(.75,.15,m['Alclad']),(.32,-.31,m['steel'])])
        loc = transform(Vector((.0,.0055)),.00186)
        head(mesh,m,loc,normal_at(loc,w.s),.00368,rng,'Bronzed',True)
    mesh.link()


def lights(s,m,rng,retire,windows):
    for k,tag in enumerate(LIGHTS):
        w = Window(s,k)
        glass(w)
        frame(w,m)
        bedding(w,m)
        fasteners(w,m,rng)
        catches(w,m,rng)
        if s>0:
            windows.append(w)
        retire.extend(base.part(tag+suffix,s)
                      for suffix in ('','.seal','.rim','.Trim.Heads','.Trim.Slots'))


# --------------------------------------------------------------------------
# Ledges. The upper skin, letter fragments and worn edges use one surface.
# Wording on the prototype is unconfirmed. Eroded traces of short bilingual
# warnings on its ledges, using separate cut strokes in a small spray mask.
MASK = {
    'A': ('06 20 46','15 35'), 'C': ('41 30 10 01 05 16 36 45',),
    'D': ('06 00 30 41 45 36 06',), 'E': ('40 00 06 46','03 33'),
    'H': ('00 06','40 46','03 43'), 'M': ('06 00 23 40 46',),
    'N': ('06 00 46 40',), 'O': ('20 10 01 05 16 36 45 41 30 20',),
    'P': ('06 00 30 41 42 33 03',),'R': ('06 00 30 41 42 33 03','23 46'),
    'S': ('41 30 10 01 02 13 33 44 45 36 16 05',), 'T': ('00 40','20 26'),
}


def blade_material(m):
    """Leave wear at the rim and traces of dirt in the root caulking.
    Distances are in metres from the body and outer edge.
    """
    mat = m['white'].copy()
    mat.name = PREFIX+'Blade'
    g = Graph(mat)
    co = next(n for n in g.tree.nodes if n.type=='TEX_COORD').outputs['Object']
    y = g.node('Attribute',attribute_name=PREFIX+'Chord').outputs['Vector']
    lengths = g.node('SeparateXYZ',y)
    fine = g.noise(co,239,3.7,.59)
    patch = g.noise(co,30,4.,.64)
    grit = g.math('ADD',g.math('MULTIPLY',fine,.6),g.math('MULTIPLY',patch,.4))
    corner = g.math('MULTIPLY_ADD',grit,.004,lengths.outputs['X'])
    fillet = g.remap(corner,.0035,.009,1.,0.)
    dirt = g.math('MULTIPLY',fillet,g.remap(patch,.24,.73,.38,.78))
    paint = g.mix(dirt,mat.diffuse_color[:],(.168,.131,.108,1.))
    # A stippled margin of aluminium, interrupted by sound enamel.
    edge = g.math('MULTIPLY_ADD',grit,.007,lengths.outputs['Y'])
    lip = g.remap(edge,.005,.012,1.,0.)
    wear = g.math('MULTIPLY',lip,g.remap(patch,.27,.615,1.,.07))
    colour = g.mix(wear,paint,(.476,.491,.494,1.))
    burnish = g.remap(edge,.006,.021,1.,0.)
    dull = g.math('MULTIPLY',burnish,g.remap(grit,.31,.59,.0,.172))
    g.put(g.p.inputs['Base Color'],colour)
    g.put(g.p.inputs['Metallic'],g.math('MULTIPLY_ADD',wear,.79,.055))
    g.put(g.p.inputs['Roughness'],g.math('MULTIPLY_ADD',burnish,-.068,
                                            g.remap(patch,.235,.721,.24,.322)))
    g.put(g.p.inputs['Coat Weight'],g.math('MULTIPLY_ADD',dirt,-.49,.79))
    g.put(g.p.inputs['Coat IOR'],g.math('MULTIPLY_ADD',burnish,.21,1.51))
    g.put(g.p.inputs['Coat Roughness'],g.math('ADD',dull,g.remap(fine,.25,.78,.039,.103)))
    g.layout()
    m['Blade'] = mat


def blade_width(x):
    """Fair one continuous curve through the four specified edge stations.
    Run the rolled margin out into the body at the forward tip."""
    extension = 0.
    for a,f in STRAKE_DATA:
        for b,_ in STRAKE_DATA:
            if b != a:
                f *= (x-b)/(a-b)
        extension += f
    return extension+.004*min(1.,(x-base.STRAKE_X[0])/.092)


def ledge(s,x,u,bottom=False,d=0.):
    """u from inner fillet to knife edge. d is offset above skin, in m."""
    leading = base.STRAKE_X[0]
    ext = blade_width(x)
    rise = min(1.,(x-leading)/.42)
    depth = (.010+.032*rise*(2.-rise))
    depth *= 1.-.18*(x-leading)/2.
    z = -.343+.014*(x-6.)
    # A shallow convex skin rolls into the outer edge. The last few mm are
    # still thin, with a small radius that reflects sky as the angle changes.
    camber = depth*(1-u)*(1+.35*u)
    cut = (.00169+.00051*rise)*min(1.,.18+(x-leading)/.03)
    y = -.014*(1.-u)+ext*u
    roll = min(1.,max(0.,(ext-y)/.0168))
    bevel = min(1.,max(0.,(ext-y)/.0033))
    camber += (.0038*roll*(2.-roll)+.00355*bevel)*rise
    # Vary the radius of the hand-finished fillet at the fuselage.
    # The reflection running down it narrows and broadens in the close-up.
    h = .0118+.00113*sin(17*x)+.00043*cos(66*x)
    radius = .0234+.00221*sin(23*x)+.00072*cos(49*x)
    root = h*min(1.32,max(0.,1.-y/radius))**3 * rise
    h = -(camber*1.16+cut+root) if bottom else camber+cut+root
    return base.side_skin(x,z+h+d,s,y)


def strake(s,m,retire):
    mesh = Mesh('Strake.Blade',s)
    x0,x1 = base.STRAKE_X[0],base.STRAKE_X[-1]
    # Return around both radii of a blunted knife edge. Roll the final
    # millimetre and a quarter around the cut end of the trailing face.
    stations = [(x0 + (x1-BLADE_RETURN-x0)*i/STRAKE_STEPS,0.) for i in range(STRAKE_STEPS)]
    for k in range(6):
        a = .1*pi*k
        stations.append((x1-BLADE_RETURN*(1.-sin(a)),BLADE_RETURN*(1.-cos(a))))
    values = []
    for i,(x,roll) in enumerate(stations):
        ext = blade_width(x)
        # Resolve the narrow gap at the body even as the ledge tapers.
        join = .014/(.014+ext)
        recipe = [0.,.48*join,.81*join,.96*join,join]
        recipe += [join+(1-join)*a for a in (.005,.013,.026,.04,.056,.074,.093,
                   .12,.18,.265,.36,.475,.58,.70,.81,.91,.94,.957,.97,.98,.985,.99,.996,1.)]
        if not i:
            recipe = [j/(len(recipe)-1) for j in range(len(recipe))]
        top = [ledge(s,x,u,d=-roll) for u in recipe]
        bottom = [ledge(s,x,u,True,roll) for u in recipe[::-1]]
        upper,lower = top[-1],bottom[0]
        mid = (upper+lower)/2
        e = Vector((0,s*(.00145-roll)*min(1.,.08+(x-x0)/.031),0))
        rim = [mid+(upper-mid)*cos(t*pi/8)+e*sin(t*pi/8) for t in range(1,8)]
        section = mesh.add(top+rim+bottom)
        for u in recipe+[1.]*7+recipe[::-1]:
            values.extend((-.014*(1-u)+ext*u,(.014+ext)*(1-u),0.))
        if i:
            mesh.bridge(prev,section,m['Blade'])
        else:
            mesh.face(section,m['white'])
        prev = section
    mesh.face(section,m['Land'],True)
    ob = mesh.link()
    attr = ob.data.attributes.new(PREFIX+'Chord','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',values)
    ob.data.polygons[0].use_smooth = ob.data.polygons[-1].use_smooth = False
    retire.append(base.part('Strake',s))


def fillet_heads(m):
    """Service row in the visible root, behind the curve of the fillet.
    Follow the chord at each station so the heads bed into the camber."""
    mesh = Mesh('Strake.Root',1)
    rng = Random(SEED+165)
    for i in range(14):
        x = 6.223+.1226*i+rng.uniform(-.0035,.0035)
        gap = .0228+rng.uniform(-.00085,.00084)
        def seat(a,d):
            return ledge(1,a,(gap+d+.014)/(blade_width(a)+.014))
        fore = seat(x+.002,0.)-seat(x-.002,0.)
        out = seat(x,.002)-seat(x,-.002)
        normal = fore.cross(out).normalized()
        at = seat(x,0.)+normal*.00017
        # Some screws were left in for the last spray. On these, lacquer
        # fills the driver imprint, leaving the merest annulus in the finish.
        if i in (1,2,4,7,8,9,12):
            a = fore.normalized()
            b = normal.cross(a)
            last = None
            for r,h,key in ((4.8,-.5,''),(4.45,.022,'Touch'),(3.93,.041,'Flank'),
                            (3.61,.015,'Washed'),(3.2,.085,'white')):
                ring = mesh.add(at+MM*(r*(cos(tau*k/18)*a+sin(tau*k/18)*b)+h*normal)
                                for k in range(18))
                if last:
                    mesh.bridge(ring,last,m[key])
                last = ring
            mesh.face(last,m['Land' if i in (4,8) else 'white'])
        else:
            key = 'Alclad' if i in (5,11) else rng.choice(('Washed','Touch','Flank'))
            head(mesh,m,at,normal,rng.uniform(.00382,.00449),rng,key,True)
    mesh.link()


def stencil_ink(m):
    """Let the polished ledge show back through the worn spray mask."""
    for key,low,high in (('Oxide',.161,.924),('Faded',.08,.767)):
        g = Graph(m[key])
        pos = next(n for n in g.tree.nodes if n.type=='TEX_COORD').outputs['Object']
        flake = g.noise(pos,195.,3.,.64)
        age = g.noise(pos,21.,3.)
        dots = g.math('ADD',g.math('MULTIPLY',flake,.67),g.math('MULTIPLY',age,.33))
        f = g.remap(dots,.386,.588,low,high)
        col = g.mix(f,shared._linear(shared.ENAMEL),m[key].diffuse_color[:])
        g.put(g.p.inputs['Base Color'],col)
        g.put(g.p.inputs['Coat Weight'],.71)
        g.put(g.p.inputs['Coat Roughness'],g.remap(flake,.24,.69,.047,.122))
        g.layout()


def stencils(s,m):
    mesh = Mesh('Strake.Warning',s)
    rng = Random(SEED+64*s)
    pitch = STENCIL_PITCH
    for index,(x0,run) in enumerate(STENCIL_RUNS):
        erased = (s>0 and index==0)
        sign = -s
        origin = x0+pitch*(len(run)-1) if s>0 else x0
        for j,letter in enumerate(run):
            def point(code):
                return Vector((origin+sign*(pitch*j+int(code[0])*.00545),
                               (int(code[1])-3)*.00526))
            def paint(p,h):
                ext = blade_width(p.x)
                return ledge(s,p.x,.543+p.y/(.014+ext),d=h)
            for line in MASK.get(letter,()):
                path = [point(code) for code in line.split()]
                for a,b in zip(path,path[1:]):
                    if rng.random() < (.31 if erased else .19):
                        continue
                    v = (b-a).normalized()
                    across = Vector((-v.y,v.x))
                    p = a.lerp(b,rng.uniform(-.037,.161))
                    q = a.lerp(b,rng.uniform(.44 if erased else .62,1.06))
                    h = rng.uniform(.00016,.00026)
                    tone = m['Faded' if erased or rng.random()<.24 else 'Oxide']
                    count = max(1,ceil((p-q).length/.005))
                    for k in range(count+1):
                        c = p.lerp(q,k/count)
                        half = across*rng.uniform(.00222,.00313)
                        ring = mesh.add((paint(c-half,h),paint(c+half,h)))
                        if k:
                            mesh.bridge(last,ring,tone,False)
                        last = ring
    mesh.link().visible_shadow = False


def scuffs(s,m,rng):
    mesh = Mesh('Strake.EdgeWear',s)
    x0 = 6.78 if s<0 else 7.38
    for j in range(EDGE_SCUFFS):
        # A short scuff near the leading third and a longer grey rub
        # at the heel. Keep the actual rolled metal visible in between.
        left = (6.67 if s==1 and j<4 else x0) + rng.uniform(-.067,.054)
        width = rng.uniform(.008,.034)
        length = rng.uniform(.014,.067)
        for i in range(9):
            x = left+length*i/8
            u = (.987 if j<5 else .962)-.0043*cos(i*.41+j*3.2)
            f = width*(.04+sin(i*pi/8))*rng.uniform(.5,1.2)
            pair = mesh.add(ledge(s,x,a,d=.00032) for a in (u-f,u))
            if i:
                mesh.bridge(last,pair,m[('Rub','Touch','Flank','Washed')[j%4]],False)
            last = pair
    mesh.link(False).visible_shadow = False


# --------------------------------------------------------------------------
# Entry and turned catches below the cheek. The exact factory title remains.
def lock(mesh,m,at,surface,rng):
    # The rotating cylinder seats within an annular escutcheon.
    ring = [(at+.051*Vector((cos(a),-sin(a))),Vector((cos(a),-sin(a))))
            for a in (tau*j/44 for j in range(44))]
    profile(mesh,ring,surface,[
        (-27,9.5,None),(-22,10.4,m['alloy']),(-20,9.9,m['Bright']),
        (-19,3.5,m['steel']),(-16,3.6,m['gasket']),(-15,6.3,m['alloy']),
        (-13,7.1,m['Bright']),(1,6.7,m['Alclad']),(2,6.3,m['alloy']),
        (3,4.8,m['steel']),(4,1.2,m['Kerf']),(5.,-.8,m['Flank'])])
    mesh.face(mesh.add(surface(at+.0243*n,.0096) for p,n in ring),m['steel'])
    for k in range(LOCK_SCREWS):
        a = k*tau/LOCK_SCREWS+.61
        loc = surface(at+.043*Vector((cos(a),sin(a))),.00699)
        head(mesh,m,loc,normal_at(loc,-1),.0037,rng,'steel')
    # Seat the grip over the lock and let it flare at the outer end.
    shape = rect(.067,0,.170,.023,.0106,6,.008)
    def paddle(p,d):
        u = p.x/.15
        h = p.y*(1+.26*cos(u*tau)) # pinched waist
        lift = .006*u
        return surface(at+Vector((p.x+.302*h,h-.302*p.x)),d+lift)
    fill(mesh,shape,paddle,Vector((.067,0.)),.018,m['Alclad'],6)
    back = profile(mesh,shape,paddle,[(0,18,None),(.65,17.88,m['Bright']),
             (1.45,16.94,m['alloy']),(1.51,8.2,m['Alclad']),
             (1,7.4,m['steel']),(0,7.25,m['steel'])])
    mesh.face(back,m['steel'],True)
    rivet = paddle(Vector((0.,0.)),.01815)
    head(mesh,m,rivet,normal_at(rivet,-1),.0062,rng,'alloy')


def entry_tabs(x,z,m,retire):
    """Keep both red tab footprints. Follow the curvature at paint thickness."""
    surface = skin(-1)
    mesh = Mesh('Entry.Tabs',-1)
    for i,key in enumerate(('Entry.tab','Entry.tab.001')):
        at = Vector((x+(-.21 if not i else .21),z+.303))
        loop = rect(at.x,at.y,.254,.114,.0037,6,.016)
        fill(mesh,loop,surface,at,.00039,m['red'],7)
        profile(mesh,loop,surface,[(0,.39,None),(.25,.27,m['Oxide']),(.44,-.9,m['Faded'])])
        retire.append(base.part(key))
    mesh.link().visible_shadow = False


def door(s,m,rng,retire):
    x,z,w,h = base.DOOR
    mesh = Mesh('Entry.Return',s)
    surface = skin(s)
    loop = rect(x,z,w,h,.152,16,.012)
    # Pilot side access door darker, right hand cut barely picked out.
    rows = ([(-25,-.8,None),(-24,.78,'Land'),(-21,1.43,'alloy'),
             (-17,1.57,'Bright'),(-15,.84,'gasket'),(-13,.68,'Kerf'),
             (7,.69,'well'),(11,.95,'rubber'),(13,1.66,'gasket'),
             (14.5,1.87,'seam'),(16,1.59,'Land'),(18,-.95,'white')]
            if s<0 else
            [(-6,-.8,None),(-4,.96,'Land'),(-2,1.1,'Flank'),
             (-1.5,.87,'seam'),(1,.74,'seam'),(2.,.83,'gasket'),
             (3.,.92,'Flank'),(4.5,1.12,'Land'),(6,-.8,'Land')])
    profile(mesh,loop,surface,[(a,b,m.get(k)) for a,b,k in rows])
    mesh.link()
    retire.append(base.part('Entry',s))
    if s>0:
        return
    retire.append(base.part('Entry.lip'))
    mesh = Mesh('Entry.Furniture',s)
    # Keep the seal unbroken as in the arrival photo. Put the paired
    # screw seats on the sill and frame just clear of the black return.
    for t in JAMB_OFFSETS:
        for offset,finish in ((-.034,'Washed'),(.028,'Touch')):
            p = surface(Vector((x+w*.5+offset,z+t)),.00017)
            head(mesh,m,p,normal_at(p,s),.0048,rng,finish)
    lock(mesh,m,Vector((x-.05,z)),surface,rng)
    entry_tabs(x,z,m,retire)
    mesh.link()
    retire.extend([base.part('Entry.boss'), base.part('Entry.handle')])


def latches(s,m,rng,retire):
    mesh = Mesh('Latches',s)
    tabs = Mesh('Latches.Levers',s)
    surface = skin(s)
    for k,(x,z) in enumerate(base.CHEEK_LATCHES):
        old = k+int(s>0)*(len(base.CHEEK_LATCHES)+1)
        suffix = '.%03d'%old if old else ''
        retire.extend(base.part(tag+suffix) for tag in ('Latch','Latch.tab'))
        at = Vector((x,z))
        loop = rect(x,z,.284,.112,.044,7,.019)
        inside = [(p-.009*n,n) for p,n in loop]
        fill(mesh,inside,surface,at,.0012,m['seam'],5)
        repair = (s,k) in PATCHES
        patch = 'Rematched' if repair else 'Land'
        # Slightly wider, irregular brush edge after changing these two locks.
        def margin(i,d):
            if not repair or d<9:
                return (0,0)
            p = i*tau/len(loop)
            return (1.9*sin(3*p)+1.3*cos(7*p+.73)+.79*sin(p*15),.0)
        profile(mesh,loop,surface,[
            (-9,1.2,None),(-6,1.7,m['alloy']),(-4,1.74,m['steel']),
            (-3,.86,m['gasket']),(1,.81,m['well']),(2,1.7,m['Flank']),
            (5,1.5,m[patch]),(12 if repair else 6.6,.9,m[patch]),
            (12.8 if repair else 7.5,-.9,m[patch])],margin)
        tab = rect(x,z,.147,.021,.008,4,.023)
        fill(tabs,tab,surface,at,.0048,m['alloy'],3)
        profile(tabs,tab,surface,[(0,4.8,None),(1,4.1,m['Bright']),
                                  (1.6,1.8,m['steel']),(3,1.51,m['gasket']),(3.6,.32,m['seam'])])
        for j in (-1,1):
            loc = surface(at+Vector((.110*j,.0)),.00155)
            head(tabs,m,loc,normal_at(loc,s),.0067,rng,'steel')
    mesh.link()
    tabs.link()


def service(s,m,rng):
    mesh = Mesh('Service.Screws',s)
    for x,t,count in SERVICE_ROWS:
        for j in range(count):
            p = base.skin(x+rng.uniform(-.0009,.0009),s*(t+j*.055),.00018)
            head(mesh,m,p,normal_at(p,s),.0039,rng,rng.choice(['Land','Washed','Flank']))
    mesh.link()


def wash(g,co,grain):
    """Faint downstream streaks embedded in the paint, with no decal edges."""
    vector = g.vector('MULTIPLY',co,(.75,.1,2.9))
    breaks = g.remap(g.noise(vector,41,3.),.31,.677,.012,.322)
    warp = g.math('MULTIPLY_ADD',g.noise(co,32,2.),1.68,-.84)
    field = 0.
    y = g.node('SeparateXYZ',co).outputs['Y']
    for x,z,side,angle,length,width in WASH_LINES:
        centre = base.side_skin(x,z,side)
        p = g.vector('SUBTRACT',co,centre)
        dx,dz = cos(angle),sin(angle)
        along = g.vector('DOT_PRODUCT',p,(2*dx/length,0,2*dz/length))
        across = g.vector('DOT_PRODUCT',p,(-2*dz/width,1.3*side,2*dx/width))
        across = g.math('ADD',across,warp)
        # Taper aft with a split in the wash just downwind of the seam.
        lead = g.remap(along,-1.13,-.69)
        fade = g.remap(along,-.53,1.,1.,0.)
        body = g.remap(g.math('ABSOLUTE',across),.025,1.04,1.,0.)
        drift = g.math('MULTIPLY_ADD',along,.704,1.55)
        delta = g.math('ABSOLUTE',g.math('SUBTRACT',across,drift))
        wisp = g.remap(delta,.01,.585,.514,0.)
        mark = g.math('ADD',body,wisp)
        # Discard the projection through the opposite side of the plane.
        keep = g.math('GREATER_THAN' if side>0 else 'LESS_THAN',y,0.)
        stripe = g.math('MULTIPLY',mark,g.math('MULTIPLY',lead,fade))
        field = g.math('MULTIPLY_ADD',stripe,keep,field)
    strength = g.math('MULTIPLY',breaks,field)
    clean = g.p.inputs['Base Color'].default_value[:]
    g.put(g.p.inputs['Base Color'],g.mix(strength,clean,(.245,.213,.186,1.)))
    g.put(g.p.inputs['Coat Roughness'],g.math('MULTIPLY_ADD',strength,.33,grain))
    g.layout()


def build():
    Mesh.collection = bpy.data.collections.new('CHEEK')
    bpy.context.scene.collection.children.link(Mesh.collection)
    m = finishes()
    retire,windows = [],[]
    stencil_ink(m)
    blade_material(m)
    for s in SIDES:
        rng = Random(SEED+s)
        lights(s,m,rng,retire,windows)
        strake(s,m,retire)
        stencils(s,m)
        scuffs(s,m,rng)
        door(s,m,rng,retire)
        latches(s,m,rng,retire)
        service(s,m,rng)
    fillet_heads(m)
    image = wear_plate.bake(windows)
    wear_plate.apply(Graph(m['Land']),image,False)
    belt(image)
    # Commit only when all replacements are in place. Do not delete shared parts.
    for ob in retire:
        ob.hide_render = ob.hide_viewport = True
