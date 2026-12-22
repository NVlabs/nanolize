"""Common hardware for The first car of the morning, Blender 4.5 LTS.
Metres, local X across line, Y normal, Z along line. Does nothing on import.
Build calls return an Empty to move as a unit. On the sea set, for example:

    r = shared.ribbon((0,0,14990), shared.SEA_ROT, 'A_line_', length=30000)
    c = shared.car((0,0,12.5), shared.SEA_ROT, 'A_run_')
    # Full physical action from release. Select the start and crown ranges
    # for the edit, or bake just those intervals on separate frame ranges.
    for frame in range(1, 24*49 + 2):
        t = (frame-1)/24
        shared.key_travel(c, frame, .1075*t*t)

At the station, in the team's local east, north, up frame:

    r = shared.ribbon(position=(0,0,0), rotation=shared.GEO_ROT,
                      prefix="IN_Line_", geo=True, length=100000)
    c = shared.car(position=(0,0,-5.84), rotation=shared.GEO_ROT,
                   prefix="IN_07_", geo=True)
    for f in range(1,338):
        t = (f-1)/24
        d = 5.8 - .08*(10-t) - .05*(10-t)**2 if t < 10 else 5.84 - .04*max(0,11-t)**2
        shared.key_travel(c, f, d)
    rest = shared.car((0,19,0), shared.GEO_ROT, "IN_12_", geo=True, number="12")

proof_light(position, rotation, prefix, on_frame=f) builds the separately
mounted two-window signal. Each instance has an independent on-frame.
Use distinct short prefixes. No selection changes or active object required.
Only key_travel and proof_light(on_frame=...) insert keys. No handlers.
"""
import math
import bpy
from mathutils import Vector, Matrix, Euler

SEA_ROT = (0., 0., 0.)
GEO_ROT = (0., 0., -math.pi/2)
CAR_SIZE = (8., 7., 12.)     # stowed keep-out box
CAR_EXTENTS = (8., 6.902, 11.962)    # full width, depth and height of the build
DOOR_NUMBER_HEIGHT = 2.336
CAP_NUMBER_HEIGHT = 1.55
PROOF_SIZE = (.48,.18,.24)
THROAT = (10., 9.)
PIN_DIAMETER = .36
PIN_SEAT_LENGTH = .53
PIN_CENTRES = tuple((3.82*x, 2.*y, 4.4) for x in (-1,1) for y in (-1,1))
PICKUPS = tuple((4.*x, 2.*y, 4.4) for x in (-1,1) for y in (-1,1))  # outer tangent
CAR_NUMBER = '07'
PARKED_NUMBER = '12'
GROSS_KG = 20000
DRUM_RADIUS = .2795
DRUM_PITCH = 1.2
RECEIVER_DIAMETER = 5.
BAND_WIDTH = .75
BAND_GAP = .02
BAND_CENTRES = (-1.155, -.385, .385, 1.155)
LANE_WIDTH = .58
RIBBON_WIDTH = 3.06
SEA_GAUGE, GEO_GAUGE = .002, .006
SUN_SEA = (92.94, -.83)     # compass azimuth, geometric elevation in degrees
SUN_GEO = (89.15, -81.32)
TO_SUN_GEO = (.15083,.00224,-.98856)
SALT_IVORY = '#E4DDC9'
GRAPHITE = '#3A4149'
INK = '#17212B'
SATIN_ALLOY = '#A6B1B7'
MIDNIGHT = '#192A43'
SIGNAL_VERMILION = '#E44727'
MARIGOLD = '#F5B637'
SEA_MINT = '#63D8AE'
PALETTE = dict(ivory=SALT_IVORY, graphite=GRAPHITE, ink=INK, alloy=SATIN_ALLOY,
               tile=MIDNIGHT, red=SIGNAL_VERMILION, yellow=MARIGOLD, mint=SEA_MINT)
LAMP_K = dict(window=2800, deck=3200, inspection=4400, navigation=5600, filtered=5000)
_FINISHES = {
    'ivory': (SALT_IVORY,.13,.355), 'graphite': (GRAPHITE,.42,.39),
    'ink': (INK,.08,.465), 'alloy': (SATIN_ALLOY,.79,.29),
    'tile': (MIDNIGHT,.36,.22), 'red': (SIGNAL_VERMILION,.09,.32),
    'yellow': (MARIGOLD,.18,.34), 'mint': (SEA_MINT,.12,.24),
    'copper': ('#AE6942',.76,.28), 'rubber': ('#11171C',.01,.60)
}

def linear(hexcolor):
    """Display sRGB hex string to scene-linear RGBA."""
    def channel(s):
        c = int(s,16) / 255.
        return c / 12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
    c = hexcolor.lstrip('#')
    return tuple(channel(c[i:i+2]) for i in (0,2,4)) + (1.,)

def _surface(name, hexcolor, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = linear(hexcolor)
    m.metallic, m.roughness = metal, rough
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    return m

def material(key='ivory', prefix='Film_'):
    """One new common finish, addressed by PALETTE key, plus copper/rubber."""
    return _surface(prefix + key, *_FINISHES[key])

_BOX_FACES = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
_SIGNS = ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
          (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))
_ZERO = (0.,0.,0.)

class _Build:
    def __init__(self, prefix, label, position, rotation):
        self.p = prefix
        self.collection = bpy.context.collection or bpy.context.scene.collection
        self.root = None
        self.root = self.empty(label, position)
        self.root.rotation_euler = rotation
        self.root.empty_display_size = .60
        self.m = {}

    def _obj(self, label, data, center, parent):
        ob = bpy.data.objects.new(self.p+label, data)
        self.collection.objects.link(ob)
        ob.parent = parent if parent is not None else self.root
        ob.location = center
        return ob

    def empty(self, label, center, parent=None):
        ob = self._obj(label, None, center, parent)
        ob.empty_display_size = .15
        return ob

    def mat(self, label, hexcolor, metal=0., rough=.4):
        return _surface(self.p+label, hexcolor, metal, rough)

    def mesh(self, label, verts, faces, mat, bevel=0., parent=None):
        data = bpy.data.meshes.new(self.p+label)
        data.from_pydata(verts, [], faces)
        data.materials.append(mat)
        data.update()
        ob = self._obj(label, data, _ZERO, parent)
        if bevel > 0:
            mod = ob.modifiers.new(self.p+'Milled edge','BEVEL')
            mod.width = bevel
            mod.segments = 3 if bevel >= .02 else 2
            mod.limit_method = 'ANGLE'
            mod.angle_limit = .55
            mod.harden_normals = True
        return ob

    def box(self,label,center,size,mat,bevel=0.,rot=_ZERO,parent=None):
        a,h,k = [v*.5 for v in size]
        ob = self.mesh(label,[(a*x,h*y,k*z) for x,y,z in _SIGNS],_BOX_FACES,mat,bevel,parent)
        ob.location, ob.rotation_euler = center,rot
        return ob

    def cyl(self,label,center,radius,depth,mat,axis='Z',bevel=0.,n=32,parent=None):
        verts = [(radius*math.cos(i*math.tau/n), radius*math.sin(i*math.tau/n), s*depth/2)
                 for s in (-1,1) for i in range(n)]
        faces = [tuple(reversed(range(n))), tuple(range(n,n*2))]
        for i in range(n):
            j = (i+1)%n
            faces.append((i,j,n+j,n+i))
        ob = self.mesh(label,verts,faces,mat,bevel,parent)
        ob.data.polygons.foreach_set('use_smooth',[False,False]+[True]*n)
        ob.location = center
        ob.rotation_euler = {'X':(0.,math.pi/2,0.),'Y':(-math.pi/2,0.,0.),'Z':_ZERO}[axis]
        return ob

    def rod(self,label,start,end,radius,mat,n=12,parent=None):
        d = Vector(end)-Vector(start)
        ob = self.cyl(label, (Vector(start)+Vector(end))*.5, radius,d.length,mat,n=n,parent=parent)
        ob.rotation_euler = d.to_track_quat('Z','Y').to_euler()
        return ob

def ribbon(position=_ZERO, rotation=SEA_ROT, prefix='Line_', geo=False, length=60000.):
    """Fixed four-band bundle. Centre it halfway between desired ends.
    Example for the sea shaft from z=-10 to +29990: Z=14990, length=30000.
    No end attachments. Draw faces as adjacent strips so tracks stay flush.
    """
    b = _Build(prefix,'Ribbon',position,rotation)
    depth = (GEO_GAUGE if geo else SEA_GAUGE)/2
    mats = [b.mat('Edge foil','#939B9E',.68,.32), b.mat('Witness',SALT_IVORY,.29,.37)]
    for i,(carbon,polish) in enumerate([('#4C5358','#3F484F'),('#363B43','#272F36'),
                                        ('#40454C','#30363E'),('#525861','#414955')]):
        mats += [b.mat('Lay %d'%(i+1),carbon,.33,.43-i*.011),
                 b.mat('Track %d'%(i+1),polish,.49,.24+i*.017)]
    for mat in mats[2:]:
        _finish(mat,(16,1,.103),.24)
    # The four tracks have independent polished lands. A narrow datum lives
    # on the first edge only, away from all tire contact.
    for i,x in enumerate(BAND_CENTRES):
        c = 2+i*2
        strips = [(-.375,0),(-.367,c),(-.29,c+1),(.29,c),(.366,0),(.375,0)]
        if i == 0:
            strips[2:2] = [(-.35,1),(-.321,c)]
        verts,faces,mi = [],[],[]
        # Loop in XY, CCW as seen from above, then extrude along Z.
        loop = [(u,-depth,j) for u,j in strips]
        loop += [(strips[k][0],depth,strips[k-1][1] if k else 0)
                 for k in reversed(range(len(strips)))]
        n = len(loop)
        for s in (-1,1):
            verts.extend((x+u,v,s*length*.5) for u,v,j in loop)
        for k,(_,_,idx) in enumerate(loop):
            q = (k+1)%n
            faces.append((k,q,q+n,k+n))
            mi.append(idx)
        faces.extend([tuple(reversed(range(n))),tuple(range(n,n*2))])
        ob = b.mesh('Band %02d'%(i+1),verts,faces,mats[0])
        for m in mats[1:]:
            ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',mi+[0,0])
    b.root['breadth_m'] = RIBBON_WIDTH
    b.root['gauge_m'] = depth*2
    return b.root


def _drive(b, half):
    """Opposed bogies. All moving parts are local to ten +X-axis pivots.
    One direct motor on each shaft, at alternate ends for weight balance.
    The static cheek rails, preload packs and coolant headers stay on the car.
    """
    m = b.m
    ti = b.mat("Ti contact skin", "#8C9090", .73, .295)
    iron = b.mat("Machined drive", "#53636A", .68, .35)
    graphite, ink, alloy = m['graphite'], m['ink'], m['alloy']
    red, ivory, copper = m['red'], m['ivory'], m['copper']
    # Batch small turned pieces by material and pivot. A flat end face
    # isolates each ring of side normals so the end caps stay flat.
    batch = {}
    def turn(mat, p, r, length, axis=0, n=32):
        v, f, smooth = batch.setdefault(mat, ([], [], []))
        j = len(v)
        d0 = length / 2
        profile = ((-d0,r),(d0,r))
        if n >= 24 and length >= .02 and r >= .09:
            edge = min(.004, d0*.18)
            profile = ((-d0,r-edge),(-d0+edge,r),(d0-edge,r),(d0,r-edge))
        for d,radius in profile:
            for k in range(n):
                a = k * math.tau / n
                u,w = math.cos(a)*radius, math.sin(a)*radius
                dx,dy,dz = ((d,u,w),(w,d,u),(u,w,d))[axis]
                v.append((p[0]+dx, p[1]+dy, p[2]+dz))
        last = j + (len(profile)-1)*n
        f.extend((tuple(range(j+n-1,j-1,-1)),tuple(range(last,last+n))))
        smooth.extend((False,False))
        for base in range(j,last,n):
            for k in range(n):
                h = (k+1) % n
                f.append((base+k,base+h,base+h+n,base+k+n))
                smooth.append(n >= 12)
    def flush(label, parent=None):
        for mat,(v,f,smooth) in batch.items():
            ob = b.mesh(label, v, f, mat, parent=parent)
            ob.data.polygons.foreach_set('use_smooth', smooth)
        batch.clear()

    rows = (-2.4, -1.2, 0., 1.2, 2.4)
    for side in (-1,1):
        y = side*(.2795 + half)
        for row,z in enumerate(rows):
            pivot = b.empty('Rotor %sY %02d' % ('+' if side > 0 else '-',row+1),(0,y,z))
            pivot['roll_sign'] = side
            turn(iron,(0,0,0),.127,3.36,n=40)
            for x in (-1.155,-.385,.385,1.155):
                # 580 mm flat land with a 4 mm chamfer at each shoulder.
                turn(ti,(x,0,0),.2795,.588,n=96)
                turn(graphite,(x,0,0),.269,.599,n=48)
                turn(alloy,(x,0,0),.248,.607,n=48)
                turn(iron,(x,0,0),.206,.614,n=40)
                turn(alloy,(x,0,0),.152,.628)
            for e in (-1,1):
                # The motor is longer than the bearing-only end.
                x = 2.62 if e == side else 2.13
                turn(iron,(e*x,0,0),.216,.059,n=48)
                turn(alloy,(e*(x+.031),0,0),.211,.013,n=48)
                turn(graphite,(e*(x+.040),0,0),.187,.013,n=48)
                turn(iron,(e*(x+.047),0,0),.099,.038)
                turn(alloy,(e*(x+.074),0,0),.072,.034,n=6)
                turn(ink,(e*(x+.092),0,0),.042,.006,n=24)
                phase = (row*1.29 + e*.61 + side*.36)
                for k in range(6):
                    a = k*math.tau/6 + phase
                    u,w = .137*math.cos(a),.137*math.sin(a)
                    turn(ink,(e*(x+.047),u,w),.027,.007,n=16)
                    turn(alloy,(e*(x+.053),u,w),.016,.012,n=6)
                phi = phase+math.pi/6
                b.box("Rotation index", (e*(x+.049),.145*math.cos(phi),.145*math.sin(phi)),
                      (.006,.109,.038), ivory, rot=(phi,0,0), parent=pivot)
            flush('Drum and index', pivot)

    for e in (-1,1):
        for side in (-1,1):
            y = side*(.2795 + half)
            b.box("Load spine",(e*1.754,side*.889,0),(.33,.22,7.76),graphite,.037)
            b.box("Load spine flange",(e*1.93,side*.889,0),(.05,.221,7.8),iron,.009)
            # A pair of static feed and return headers on each drive side.
            # The shorter branches on the opposite side cool the bearings.
            feed = ((2.24,.708),(2.10,.843)) if e == side else ((2.02,.723),)
            for i,(x,h) in enumerate(feed):
                turn(alloy,(e*x,side*h,0),.028,6.37,2,20)
                for sign in (-1,1):
                    turn(iron,(e*x,side*h,sign*3.106),.046,.121,2,20)
                    turn(m['yellow'] if i else red,(e*x,side*h,sign*2.937),.032,.073,2,20)
                    turn(iron,(e*x,side*(h+.98)/2,sign*3.183),.041,.98-h,1,20)
                    turn(graphite,(e*x,side*.958,sign*3.183),.057,.08,1,6)
            if e == side:
                b.box("Power bus",(e*.904,side*.907,0),(.07,.088,6.15),alloy,.012)
            for z in rows:
                b.box("Journal slide",(e*1.745,y,z),(.36,.482,.52),iron,.045)
                turn(alloy,(e*1.935,y,z),.255,.041,n=48)
                turn(graphite,(e*1.975,y,z),.263,.045,n=48)
                # Sliding journal ways with projecting fasteners.
                for sign in (-1,1):
                    zz = z + sign*.321
                    b.box("Guide",(e*1.756,side*.471,zz),(.338,.872,.122),graphite,.018)
                    for h in (.113,.395,.66):
                        turn(iron,(e*1.93,side*h,zz),.046,.022,n=20)
                        turn(alloy,(e*1.951,side*h,zz),.034,.036,n=6)
                        turn(ink,(e*1.973,side*h,zz),.017,.01,n=6)
                for i,(x,h) in enumerate(feed):
                    zz = z + (.067 if i else -.067)
                    turn(copper,(e*x,side*(.461+h)/2,zz),.024,h-.461,1,16)
                    turn(iron,(e*x,side*.551,zz),.041,.086,1,6)
                    turn(iron,(e*x,side*h,zz),.038,.147,2,16)
                    turn(alloy,(e*x,side*(h-.053),zz),.032,.067,1,16)
                if e == side:
                    b.box("Inverter",(e*1.25,side*.823,z),(.683,.267,.779),iron,.036)
                    b.box("Bus tap",(e*1.124,side*.669,z),(.276,.060,.493),graphite,.017)
                    for h in (-.129,0,.129):
                        turn(copper,(e*1.02,side*.663,z+h),.029,.205,n=16)
                        turn(iron,(e*.928,side*.748,z+h),.037,.19,1,16)
                    turn(iron,(e*2.213,y,z),.231,.449,n=48)
                    for i in range(8):
                        turn(graphite,(e*(2.025+.045*i),y,z),.253,.025,n=48)
                    turn(alloy,(e*2.405,y,z),.24,.033,n=48)
                    turn(graphite,(e*2.497,y,z),.269,.158,n=48)
                    turn(red,(e*2.57,y,z),.271,.029,n=48)
                    turn(ink,(e*2.59,y,z),.222,.025,n=48)
                else:
                    turn(iron,(e*2.045,y,z),.238,.113,n=48)
                    turn(ink,(e*2.095,y,z),.245,.019,n=48)
                # Belleville stack behind the floating bank, fixed seats opposite.
                turn(iron,(e*1.75,side*.654,z),.098,.335,1,20)
                if side > 0:
                    for k in range(8):
                        turn(alloy,(e*1.75,.543+.031*k,z),.132,.017,1,24)
                else:
                    turn(graphite,(e*1.75,-.657,z),.139,.27,1)
            for z in (-3.5,3.5):
                b.box("Jaw link",(e*1.76,side*.46,z),(.25,.91,.25),iron,.029)
                turn(alloy,(e*1.92,side*.355,z),.088,.087,n=24)
                turn(ink,(e*1.963,side*.355,z),.063,.026,n=6)
        for z in (-3.5,3.5):
            b.box("Clevis keeper",(e*1.909,0,z),(.085,.59,.212),red,.021)
            turn(iron,(e*1.81,0,z),.118,.34,n=28)
            turn(alloy,(e*1.994,0,z),.085,.047,n=24)
            turn(ink,(e*2.025,0,z),.062,.033,n=6)
    flush('Bogie hardware')




def _receivers(b):
    """Stowed GaAs collectors. Each folds out about its low X axis to face the Earth."""
    m = b.m
    violet = b.mat('PV violet', '#242B48', .39, .24)
    slate = b.mat('PV slate', '#1C344A', .33, .23)
    for s in (-1, 1):
        side = 'PV +' if s > 0 else 'PV -'
        def pos(x, d, h):
            return (x, s*d, -2.67+h)

        b.cyl(side+' core', pos(0, 3.258, 0), 2.48, .084, m['graphite'], 'Y', .006, 144)
        b.cyl(side+' gasket', pos(0, 3.300, 0), 2.388, .022, m['rubber'], 'Y', .004, 144)
        verts, faces, indices = [], [], []
        mats = [m[k] for k in ('tile', 'copper', 'alloy', 'ivory', 'graphite', 'rubber')] + [violet, slate]

        def face(ids, mat):
            faces.append(ids if s == 1 else ids[::-1])
            indices.append(mat)

        def sweep(sections, mat):
            # Sections wind CCW when seen looking back along their path.
            base = len(verts)
            n = len(sections[0])
            for i, section in enumerate(sections):
                verts.extend(section)
                if i:
                    k = len(verts) - n*2
                    for j in range(n):
                        p, q = k+j, k+(j+1)%n
                        face([p,q,q+n,p+n], mat)
            face(list(range(base+n-1,base-1,-1)), mat)
            face(list(range(len(verts)-n,len(verts))), mat)

        # Replaceable rim sections with inset conductive lands and captive screws.
        for i in range(16):
            a = i*math.pi/8
            arc = [a+.002+(math.pi/8-.004)*k/12 for k in range(13)]
            lip = [(2.36,3.29),(2.5,3.29),(2.5,3.348),(2.488,3.36),
                   (2.373,3.36),(2.36,3.347)]
            land = [(2.365,3.338),(2.39,3.338),(2.39,3.362),(2.365,3.362)]
            for profile, mat in ((lip, 2 if i%4==3 else 3), (land, 4)):
                sweep([[pos(r*math.cos(t),d,r*math.sin(t)) for r,d in profile] for t in arc], mat)
            for t in (a+.019, a+.374):
                x,z = 2.437*math.cos(t), 2.437*math.sin(t)
                for radius, depth, mat, n in [(.025,3.364,5,12),(.017,3.377,2,6),(.007,3.378,4,6)]:
                    sweep([[pos(x+radius*math.cos(j*math.tau/n), d, z-radius*math.sin(j*math.tau/n))
                            for j in range(n)] for d in (3.359, depth)], mat)

        # Chamfered crystal tiles on a 160 mm pitch, grouped in four-cell strings.
        octagon = [(-.068,-.077),(-.077,-.068),(-.077,.068),(-.068,.077),
                   (.068,.077),(.077,.068),(.077,-.068),(.068,-.077)]
        for j in range(-15,15):
            z = (j+.5)*.16
            for i in range(-15,15):
                x = (i+.5)*.16
                if (abs(x)+.078)**2 + (abs(z)+.078)**2 > 2.36**2:
                    continue
                v = (i*7+j*13+i*j)%19
                sweep([[pos(x+u,d+.00025*(v-9)*u,z+w) for u,w in octagon] for d in (3.310,3.316)],
                      6 if v < 3 else 7 if v > 15 else 0)
        for i in range(-12,13,4):
            u = .16*i
            h = math.sqrt(2.36**2-u*u)-.01
            for a in (u-.002,u+.002):
                for horizontal in (True,False):
                    d = 3.314 if horizontal else 3.313
                    strip = [(a-.0008,-h),(a-.0008,h),(a+.0008,h),(a+.0008,-h)]
                    sweep([[pos(-z,y,x) if horizontal else pos(x,y,z) for x,z in strip]
                           for y in (3.310,d)], 1)

        for e in (-1,1):
            # Twin 102 mm carbon box members, travel stop and stow catch.
            x = e*.76
            b.box(side+' arm', (x,s*3.165,-3.2), (.102,.102,4.33), m['graphite'], .008)
            b.box(side+' stop', (x,s*3.113,-5.33), (.56,.16,.39), m['alloy'], .024)
            b.cyl(side+' knuckle', (x,s*3.223,-5.33), .129,.50,m['graphite'],'X',.009)
            b.cyl(side+' hinge pin', (x,s*3.223,-5.33), .073,.604,m['alloy'],'X',.006)
            for offset in (-.216,.216):
                b.cyl(side+' bearing', (x+offset,s*3.223,-5.33), .142,.061,m['alloy'],'X',.007)
            b.box(side+' catch base', pos(e*1.90,3.195,1.90), (.22,.325,.22), m['graphite'],.014)
            b.box(side+' catch', pos(e*1.81,3.386,1.81), (.186,.064,.46), m['alloy'],.014,
                  rot=(0,e*math.pi/4,0))
            b.cyl(side+' catch pin', pos(e*1.90,3.42,1.90),.071,.036,m['graphite'],'Y',.003)
            b.cyl(side+' keeper', pos(e*1.90,3.441,1.90),.04,.02,m['red'],'Y',.003,6)
            # The copper braid runs from the collector backplane around the moving knuckle.
            b.box(side+' feed', (x,s*3.212,-5.114), (.164,.102,.158), m['rubber'],.012)
            braid = ((-.013,.165),(.013,.165),(.013,.159),(-.013,.159))
            for j in range(4):
                u = x+e*(j-1.5)*.029
                path = []
                for k in range(21):
                    t = k*math.pi/20
                    path.append([(u+w,s*(3.22+r*math.sin(t)),-5.33+r*math.cos(t))
                                 for w,r in braid])
                path.append([(u+w,s*3.17,-5.33-r) for w,r in braid])
                sweep(path,1)
        plate = b.mesh(side+' cell field and bezel', verts, faces, mats[0])
        for mat in mats[1:]:
            plate.data.materials.append(mat)
        plate.data.polygons.foreach_set('material_index', indices)



def _panel(b,label,poly,y0,y1,mat,bevel=.0):
    """Extrude a CCW XZ contour through an interval in Y."""
    lo,hi = sorted((y0,y1))
    n = len(poly)
    verts = [(x,y,z) for y in (lo,hi) for x,z in poly]
    faces = [tuple(range(n)),tuple(reversed(range(n,n*2)))]
    faces += [(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    return b.mesh(label,verts,faces,mat,bevel)

def _oct(a,b,c,d,k):
    return [(a+k,b),(c-k,b),(c,b+k),(c,d-k),(c-k,d),(a+k,d),(a,d-k),(a,b+k)]

def _print(b,label,polys,origin,right,up,mat):
    o,r,u = Vector(origin),Vector(right),Vector(up)
    verts,faces = [],[]
    for poly in polys:
        first = len(verts)
        verts.extend(tuple(o+x*r+y*u) for x,y in poly)
        f = tuple(range(first,len(verts)))
        area = sum(x*t-y*s for (x,y),(s,t) in zip(poly,poly[1:]+poly[:1]))
        faces.append(f if area>0 else f[::-1])
    return b.mesh(label,verts,faces,mat)

def _number(b,number,origin,right,up,height):
    # Cut steel masks. Two bridges preserve the counter of the zero.
    glyphs = {
        '0': [[(.012,.517),(.012,.873),(.139,1),(.488,1),(.61,.873),
               (.61,.517),(.418,.517),(.418,.788),(.38,.832),(.24,.832),
               (.205,.788),(.205,.517)],
              [(.012,.483),(.012,.127),(.139,0),(.488,0),(.61,.127),
               (.61,.483),(.418,.483),(.418,.212),(.38,.168),(.24,.168),
               (.205,.212),(.205,.483)]],
        '7': [[(.01,.738),(.01,1),(.61,1),(.61,.823),(.302,0),(.09,0),
               (.407,.815),(.175,.815),(.175,.738)]],
        '1': [[(.02,.82),(.29,1),(.45,1),(.45,.17),(.59,.17),(.59,0),
               (.06,0),(.06,.17),(.25,.17),(.25,.755),(.02,.605)]],
        '2': [[(.01,.732),(.01,.872),(.138,1),(.484,1),(.609,.875),
               (.609,.602),(.203,.226),(.203,.17),(.61,.17),(.61,0),(.01,0),
               (.01,.301),(.412,.683),(.412,.8),(.38,.835),(.239,.835),
               (.204,.8),(.204,.732)]]
    }
    polys = []
    for j,char in enumerate(number):
        for p in glyphs[char]:
            polys.append([((x-.66+j*.70)*height,(y-.5)*height) for x,y in p])
    _print(b,'Fleet '+number,polys,origin,right,up,b.m['ink'])



class _Fittings:
    """Batch the small, stationary details, keeping object count down."""
    def __init__(self,b):
        self.b = b
        self.groups = {}

    def add(self,mat,points,faces,smooth=()):
        v,f,s = self.groups.setdefault(mat,([],[],[]))
        j = len(v)
        v.extend(points)
        f.extend(tuple(j+k for k in face) for face in faces)
        s.extend(smooth or [False]*len(faces))

    def block(self,mat,c,size,rot=_ZERO):
        a,b,d = [u*.5 for u in size]
        v = Vector(c)
        R = Euler(rot).to_matrix()
        self.add(mat,[tuple(v + R @ Vector((a*i,b*j,d*k))) for i,j,k in _SIGNS],_BOX_FACES)

    def rod(self,mat,a,b,r,n=12):
        p,q = Vector(a),Vector(b)
        R = (q-p).to_track_quat('Z','Y').to_matrix()
        cross = [R @ Vector((math.cos(math.tau*i/n)*r,math.sin(math.tau*i/n)*r,0.)) for i in range(n)]
        verts = [tuple(o+x) for o in (p,q) for x in cross]
        self.add(mat,verts,[tuple(reversed(range(n))),tuple(range(n,n*2))]+
                 [(j,(j+1)%n,n+(j+1)%n,j+n) for j in range(n)],[False,False]+[n>8]*n)

    def tube(self,mat,points,r,n=12):
        # Tube along a sampled route, with mitred tangent rings.
        p = list(map(Vector,points))
        verts,faces = [],[tuple(reversed(range(n)))]
        normal = None
        for i,c in enumerate(p):
            axis = (p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
            if normal is None:
                normal = axis.orthogonal().normalized()
            side = axis.cross(normal).normalized()
            normal = side.cross(axis).normalized()
            verts.extend(tuple(c + normal*(r*math.cos(j*math.tau/n)) + side*(r*math.sin(j*math.tau/n))) for j in range(n))
            if i:
                k = (i-1)*n
                faces.extend((k+j,k+(j+1)%n,k+n+(j+1)%n,k+n+j) for j in range(n))
        faces.append(tuple(range(len(verts)-n,len(verts))))
        self.add(mat,verts,faces,[False]+[True]*(len(faces)-2)+[False])

    def done(self):
        for mat,(v,f,s) in self.groups.items():
            o = self.b.mesh('Small fittings',v,f,mat)
            o.data.polygons.foreach_set('use_smooth',s)

def _type(b,text,point,normal,up,size,mat):
    """Engraving or transfer type on plane. Uses the built-in vector font."""
    n,z = Vector(normal),Vector(up)
    d = bpy.data.curves.new(b.p+'Plate text','FONT')
    d.body = text
    d.align_x = 'CENTER'
    d.align_y = 'CENTER'
    d.size = size
    d.space_character = 1.10
    d.resolution_u = 6
    d.materials.append(mat)
    ob = b._obj('Plate text',d,point,None)
    ob.rotation_euler = Matrix([z.cross(n),z,n]).transposed().to_euler()
    return ob

def _finish(mat,scale=(1,1,1),wear=.2,chip=None,level=.70):
    """Local coordinates in metres. Lacquer bloom, gloss breakup and small paint losses."""
    tree = mat.node_tree
    nodes,links = tree.nodes,tree.links
    p = nodes.get('Principled BSDF')
    base = tuple(p.inputs['Base Color'].default_value)
    rough = p.inputs['Roughness'].default_value
    def node(kind,x,y):
        ob=nodes.new('ShaderNode'+kind)
        ob.location=(x,y)
        return ob
    uv=node('TexCoord',-1200,50)
    vec=node('VectorMath',-1020,40)
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=scale
    links.new(uv.outputs['Object'],vec.inputs[0])
    def grain(y,freq,detail):
        noise=node('TexNoise',-810,y)
        noise.inputs['Scale'].default_value=freq
        noise.inputs['Detail'].default_value=detail
        noise.inputs['Roughness'].default_value=.62
        links.new(vec.outputs[0],noise.inputs['Vector'])
        return noise.outputs['Fac']
    large=grain(290,1.9,5.)
    little=grain(-115,66.,2.5)
    def ramp(signal,x,y,lo,hi,a,c):
        r=node('ValToRGB',x,y)
        u,v=r.color_ramp.elements
        u.position,v.position=a,c
        u.color,v.color=lo,hi
        links.new(signal,r.inputs[0])
        return r.outputs[0]
    paint=ramp(large,-555,325,tuple(v*(1-wear) for v in base[:3])+(1.,),base,.23,.76)
    gloss=ramp(large,-565,-12,(max(.04,rough-.10),)*3+(1.,),(rough+.12,)*3+(1.,),.20,.80)
    links.new(gloss,p.inputs['Roughness'])
    if chip:
        gather=node('MixRGB',-553,-283)
        gather.inputs[0].default_value=.68
        links.new(large,gather.inputs[1])
        links.new(little,gather.inputs[2])
        mask=ramp(gather.outputs[0],-317,-330,(0,0,0,1),(1,1,1,1),level-.02,level+.008)
        lose=node('MixRGB',-210,316)
        links.new(mask,lose.inputs[0])
        links.new(paint,lose.inputs[1])
        lose.inputs[2].default_value=linear(chip)
        paint=lose.outputs[0]
    links.new(paint,p.inputs['Base Color'])
    bump=node('Bump',-100,-40)
    bump.inputs['Strength'].default_value=.22
    bump.inputs['Distance'].default_value=.00042
    links.new(little,bump.inputs['Height'])
    links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return mat

def _door(b,f,s,number,iron):
    m=b.m
    ink,ivory,grey,red,yellow,alloy,rubber = (m[k] for k in ('ink','ivory','graphite','red','yellow','alloy','rubber'))
    # The door unseals at the waist. Fork slots and latches clear the receiver.
    _panel(b,'Container seal',_oct(-2.95,.35,2.95,5.65,.55),s*2.83,s*3.058,rubber,.057)
    _panel(b,'Aluminium coaming',_oct(-2.91,.385,2.91,5.61,.54),s*2.94,s*3.092,alloy,.029)
    _panel(b,'Rebate',_oct(-2.847,.44,2.847,5.55,.53),s*3.072,s*3.119,ink,.018)
    _panel(b,'Freight door',_oct(-2.795,.495,2.795,5.50,.51),s*3.10,s*3.173,ivory,.022)
    # Livery is indexed to the same +X shoulder on both halves.
    sash = [[(1.06,.62),(1.84,.62),(2.692,4.96),(1.912,4.96)],
            [(.785,.62),(.938,.62),(1.79,4.96),(1.637,4.96)]]
    if s>0:
        sash = [[(-x,z) for x,z in p] for p in sash]
    _print(b,'Broken sash',sash,(0,s*3.175,0),(-s,0,0),(0,0,1),red)
    _number(b,number,(-.655,s*3.176,2.998),(-s,0,0),(0,0,1),DOOR_NUMBER_HEIGHT)
    # The same ragged strike through the foot of the zero travels to the dock.
    if s<0 and number=='07':
        cuts=[[(0,0),(.076,.038),(.079,.026),(.256,.092),(.298,.09),(.441,.164),
               (.574,.201),(.396,.113),(.313,.098),(.22,.048),(.16,.046),(.092,.013)],
              [(.185,.026),(.289,.069),(.278,.05),(.194,.018)],
              [(.2,-.014),(.38,.047),(.34,.042)]]
        _print(b,'Handling scar',cuts,(-2.03,-3.177,1.953),(1,0,0),(0,0,1),ivory)
    # A brushed load card with a row of little punch marks.
    def tag(text,x,z,w,h,bg,fg):
        b.box('Rating plate',(x,s*3.181,z),(w,.014,h),bg,.005)
        for hsign in (-1,1):
            for wsign in (-1,1):
                u=x+wsign*(w*.5-.021)
                v=z+hsign*(h*.5-.021)
                f.rod(iron,(u,s*3.187,v),(u,s*3.192,v),.0095,12)
                f.rod(ink,(u,s*3.191,v),(u,s*3.1925,v),.004,6)
        _type(b,text,(x,s*3.18835,z),(0,s,0),(0,0,1),h*.605,fg)
    tag('GROSS    20 000 kg',-1.575,1.129,1.26,.191,ink,ivory)
    tag('CL  '+number+'    /    G4',-.336,1.129,.989,.191,alloy,ink)
    tag('UNLOCK   4   3   2   1',-.61,4.957,1.442,.159,ivory,ink)
    # Every group of five marks a series of completed returns.
    for i in range(31 if number=='07' else 16):
        f.block(iron,(-1.299+(i//5)*.139+(i%5)*.023,s*3.1736,.847),
                (.011,.0015,.078),rot=(0,.14,0))
    for e in (-1,1):
        # Door dogs at both sides with keyway, bearing and contrasting witness.
        for j,z in enumerate((1.41,3.97)):
            f.block(grey,(e*2.816,s*3.124,z),(.374,.126,.474))
            b.box('Cam keeper',(e*2.79,s*3.22,z),(.328,.111,.279),iron,.032)
            f.rod(rubber,(e*2.806,s*3.26,z),(e*2.806,s*3.286,z),.112,24)
            f.rod(alloy,(e*2.806,s*3.28,z),(e*2.806,s*3.32,z),.082,6)
            f.block(ink,(e*2.806,s*3.323,z),(.081,.009,.021),rot=(0,.53,0))
            f.block(yellow,(e*2.677,s*3.280,z),(.062,.011,.16))
            for h in (-1,1):
                f.rod(alloy,(e*2.82,s*3.18,z+h*.18),(e*2.82,s*3.207,z+h*.18),.027,6)
        for z in (.76,5.23):
            x=e*1.83
            f.block(iron,(x,s*3.187,z),(.605,.058,.194))
            f.rod(grey,(x-.326,s*3.208,z),(x+.326,s*3.208,z),.058,16)
            for offset in (-.249,.249):
                f.rod(alloy,(x+offset-.059,s*3.208,z),(x+offset+.059,s*3.208,z),.071,16)
        # Captive fastener runs follow the flat areas of the coaming.
        for i in range(15):
            z=1.064+i*.275
            x=e*2.74
            f.rod(iron,(x,s*3.173,z),(x,s*3.182,z),.017,10)
        for i in range(10):
            for z in (.555,5.434):
                x=e*(.145+.228*i)
                f.rod(iron,(x,s*3.173,z),(x,s*3.184,z),.019,10)
        for z in (2.04,2.89,4.54):
            x=e*3.006
            for u in (-.269,.269):
                f.block(iron,(x,s*3.035,z+u),(.135,.308,.114))
            f.tube(yellow if e<0 else alloy,
                   [(x,s*3.135,z-.278),(x,s*3.27,z-.278),(x,s*3.315,z-.25),
                    (x,s*3.315,z+.25),(x,s*3.27,z+.278),(x,s*3.135,z+.278)],.025)

def _power(b,f,s,iron):
    m=b.m
    ink,ivory,grey,red,yellow,alloy,rubber = (m[k] for k in ('ink','ivory','graphite','red','yellow','alloy','rubber'))
    # The inboard frame runs between the roller load spines. Open trusses
    # support the receiver arms. From beneath one can see between its tanks.
    _panel(b,'Battery rack',_oct(-2.07,-5.55,2.07,.39,.44),s*.98,s*2.025,grey,.087)
    b.box('Lower yoke',(0,s*2,-5.34),(4.12,2.08,.56),iron,.055)
    b.box('Latch beam',(0,s*2.908,-.76),(4.18,.26,.28),iron,.029)
    for j in range(3):
        x = (j-1)*1.29
        b.box('Power drawer',(x,s*2.255,-2.799),(1.176,.545,4.32),ink,.058)
        f.block(iron,(x,s*2.548,-2.798),(.925,.058,4.13))
        for z in (-1.01,-2.8,-4.56):
            f.block(alloy,(x,s*2.565,z),(.992,.059,.062))
    for e in (-1,1):
        # Rounded pressure stores. Alternating strakes and saddles.
        x = e*2.278
        y = s*2.023
        b.cyl('Accumulator',(x,y,-2.55),.494,4.85,alloy,'Z',.238,48)
        for z in (-.655,-2.693,-4.423):
            b.cyl('Belly strap',(x,y,z),.517,.158,grey,'Z',.012,44)
            f.block(iron,(x,s*2.515,z),(.271,.147,.13))
        f.rod(iron,(x,y,-.17),(x,y,.4),.178,20)
        f.rod(iron,(x,y,-4.96),(x,y,-5.35),.172,20)
        for z in (-5.055,-.056):
            f.rod(m['copper'],(x,y,z-.041),(x,y,z+.041),.218,8)
        f.rod(iron,(e*1.775,s*1.151,-4.83),(e*1.775,s*1.151,1.08),.133,12)
        f.rod(alloy,(e*1.78,s*1.15,-5.45),(e*3.2,s*1.34,-4.68),.105,12)
        f.rod(iron,(e*1.75,s*1.087,-3.82),(e*3.09,s*1.335,-4.60),.083)
        f.rod(iron,(e*1.76,s*1.113,-1.88),(e*3.14,s*1.364,-.32),.083)
        f.rod(iron,(e*1.68,s*2.902,-5.30),(e*2.152,s*2.90,.21),.106)
        f.rod(iron,(e*1.82,s*2.9,-4.81),(e*3.02,s*2.414,-4.39),.078)
        f.rod(iron,(e*1.895,s*2.92,-.765),(e*3.08,s*2.433,-1.82),.078)
        for z in (-.259,-4.396):
            f.rod(iron,(e*1.735,s*1.12,z),(e*1.989,s*2.9,z),.099,12)
            f.block(iron,(e*1.997,s*2.90,z),(.305,.235,.41))
        # Scaled feed and return lines with a restrained S bend.
        for j in range(2):
            u = 2.54+j*.136
            pts=[(e*(u-.19),s*2.57,-.08),(e*(u-.09),s*2.788,-.203),
                 (e*u,s*2.835,-.482),(e*u,s*2.835,-4.10),
                 (e*(u-.03),s*2.792,-4.43),(e*(u-.13),s*2.673,-4.72),
                 (e*(u-.24),s*2.3,-4.94)]
            f.tube(m['copper'] if j else alloy,pts,.047)
            for z in (-.894,-3.697):
                f.rod(iron,(e*u,s*2.835,z-.106),(e*u,s*2.835,z+.106),.073,6)
                f.rod(red if j else ivory,(e*u,s*2.835,z+.118),(e*u,s*2.835,z+.178),.053)
        # Double-ended electrical take-off, near the top seam.
        f.block(ink,(e*1.927,s*2.917,.097),(.616,.282,.36))
        for j in (-1,0,1):
            u=e*(1.917+.187*j)
            f.rod(iron,(u,s*3.015,.106),(u,s*3.105,.106),.08)
            f.rod(rubber,(u,s*3.10,.106),(u,s*3.118,.106),.055)
    # Inspection sockets, reachable from the hall platform.
    b.box('Isolator',(0,s*2.83,.084),(2.294,.379,.406),grey,.042)
    for j in range(11):
        f.block(ink,((j-5)*.158,s*3.03,.098),(.091,.026,.215))
    f.block(yellow,(-.95,s*3.039,.083),(.096,.039,.213))

def _cap(b,f,s,t,number,iron):
    m=b.m
    ink,ivory,grey,red,yellow,alloy,rubber = (m[k] for k in ('ink','ivory','graphite','red','yellow','alloy','rubber'))
    b.box('Split cap',(0,s*1.94,t*5.755),(5.08,2.27,.31),iron,.071)
    b.box('Cap rebate',(0,s*1.94,t*5.881),(5,2.242,.109),rubber,.039)
    b.box('Cap plate',(0,s*1.94,t*5.918),(4.94,2.21,.092),ivory,.041)
    _number(b,number,(-.42,s*1.94,t*5.968),(1,0,0),(0,t,0),CAP_NUMBER_HEIGHT)
    _print(b,'End stripe',[[(.99,-.978),(1.8,-.978),(2.26,.978),(1.45,.978)],
                          [(.74,-.978),(.86,-.978),(1.32,.978),(1.20,.978)]],
           (0,s*1.94,t*5.966),(1,0,0),(0,t,0),red)
    for e in (-1,1):
        for k in range(11):
            x=-2.36+k*.468
            y=s*1.94+e*1.023
            f.rod(iron,(x,y,t*5.963),(x,y,t*5.976),.025,10)
            f.rod(ink,(x,y,t*5.975),(x,y,t*5.977),.011,6)
        # Guide optics look up and down the edges of the tapes.
        f.block(ink,(e*1.755,s*.781,t*5.58),(.636,.569,.575))
        f.rod(iron,(e*1.755,s*.687,t*5.81),(e*1.755,s*.687,t*5.949),.153,32)
        f.rod(rubber,(e*1.755,s*.687,t*5.936),(e*1.755,s*.687,t*5.973),.124,32)
        f.rod(m['tile'],(e*1.755,s*.687,t*5.965),(e*1.755,s*.687,t*5.98),.093,32)
        f.rod(iron,(e*1.75,s*.72,t*5.4),(e*1.75,s*.984,t*4.729),.083)
        # Exposed rib and a short panel of braided service leads.
        b.box('Lifting cheek',(e*2.644,s*1.902,t*5.474),(.301,1.925,.412),grey,.043)
        for j in range(3):
            u=e*(2.547+j*.086)
            f.tube(alloy if j==1 else iron,[(u,s*.884,t*5.19),(u,s*.884,t*5.656),
                  (u,s*1.02,t*5.777),(u,s*1.331,t*5.80),(u,s*2.61,t*5.80),
                  (u,s*2.813,t*5.721),(u,s*2.914,t*5.47)],.032)
        for z in (1.339,2.574):
            f.block(iron,(e*2.633,s*z,t*5.8),(.318,.094,.088))
    for j in (-1,1):
        # Optical registration crosses at one end of the door.
        y=s*1.94+j*.702
        f.rod(ink,(-2.141,y,t*5.96),(-2.141,y,t*5.971),.146,36)
        f.rod(ivory,(-2.141,y,t*5.968),(-2.141,y,t*5.974),.102,36)
        f.block(ink,(-2.141,y,t*5.977),(.215,.023,.007))
        f.block(ink,(-2.141,y,t*5.9775),(.023,.215,.007))
    for j in range(7):
        f.block(grey,(-2.143,s*1.94+(j-3)*.102,t*5.97),(.179,.032,.015))

def _radiator(b,f,e,s,number,iron,grey,new):
    m=b.m
    # Two staggered leaves under each outer plate. White ceramic in six bays.
    b.box('Leaf pack',(e*3.397,s*2,0),(.22,1.492,7.25),m['ink'],.044)
    for j in range(6):
        z = (j-2.5)*1.216
        skin = new if number=='07' and (s,e,j)==(-1,-1,4) else grey
        for offset in (3.534,3.621):
            f.block(iron,(e*offset,s*2,z),(.051,1.814,1.156))
        b.box('Radiator back',(e*3.704,s*2,z),(.092,1.867,1.167),m['graphite'],.023)
        b.box('Folded radiator',(e*3.747,s*2,z),(.057,1.652,1.101),skin,.014)
        f.rod(m['alloy'],(e*3.69,s*1.167,z+.61),(e*3.69,s*2.833,z+.61),.036,16)
        for sign in (-1,1):
            y = s*2+sign*.723
            f.rod(iron,(e*3.693,y-.08,z+.61),(e*3.693,y+.08,z+.61),.061)
            f.block(m['alloy'],(e*3.779,y,z+.547),(.036,.112,.125))
            for dz in (-.484,.484):
                f.rod(iron,(e*3.772,y,z+dz),(e*3.795,y,z+dz),.022,8)
            y = s*2+sign*.904
            f.rod(iron,(e*3.738,y,z-.463),(e*3.738,y,z+.463),.051)
            for dz in (-.401,.401):
                f.rod(m['alloy'],(e*3.738,y,z+dz-.045),(e*3.738,y,z+dz+.045),.065,8)
            if j<5:
                f.tube(m['rubber'],[(e*3.738,y,z+.455),(e*3.822,y,z+.515),(e*3.854,y,z+.605),
                                    (e*3.822,y,z+.686),(e*3.738,y,z+.788)],.034)
    for u in (1.29,2.71):
        f.rod(m['alloy'],(e*3.285,s*u,-4.35),(e*3.285,s*u,4.21),.063,16)
        for z in (-3.744,-1.805,.062,1.916,3.725):
            f.rod(iron,(e*3.285,s*u,z-.088),(e*3.285,s*u,z+.088),.092,8)
    for z in (-3.59,-1.191,1.191,3.59):
        f.block(iron,(e*3.202,s*2,z),(.305,1.455,.114))

def _catch(b,f,s,e,iron,polish):
    m=b.m
    ink,ivory,grey,red,yellow,alloy,rubber=(m[k] for k in ('ink','ivory','graphite','red','yellow','alloy','rubber'))
    # 360 mm contact diameter, Y parallel shaft, clearance for a wrap-around hook.
    b.box('Shoe root',(e*3.291,s*2,4.4),(.36,1.455,1.132),ink,.049)
    for j in (-1,1):
        y=s*2+j*.525
        b.box('Clevis ear',(e*3.645,y,4.4),(.685,.198,.92),yellow,.081)
        f.rod(grey,(e*3.82,y-.126,4.4),(e*3.82,y+.126,4.4),.179,32)
        for z in (4.138,4.662):
            f.rod(iron,(e*3.543,y-.121,z),(e*3.543,y+.121,z),.077,18)
            f.rod(alloy,(e*3.543,y-.144,z),(e*3.543,y+.144,z),.052,6)
        f.block(iron,(e*3.989,y,4.4),(.008,.122,.592))
        for z in (4.239,4.54):
            f.block(alloy,(e*3.992,y,z),(.010,.058,.104))
    b.cyl('Catch pin',(e*3.82,s*2,4.4),.168,1.41,iron,'Y',.018,48)
    b.cyl('Wear band',(e*3.82,s*2,4.4),PIN_DIAMETER/2-.0004,PIN_SEAT_LENGTH,polish,'Y',.007,96)
    # Machined circumferential grooves clear of the seat centre.
    for d in (-.246,-.216,-.181,.181,.216,.246):
        f.rod(iron,(e*3.82,s*2+d-.002,4.4),(e*3.82,s*2+d+.002,4.4),.180,96)
    f.rod(rubber,(e*3.82,s*2.651,4.4),(e*3.82,s*2.713,4.4),.158,32)
    b.cyl('Lock nut',(e*3.82,s*2.73,4.4),.125,.09,alloy,'Y',.009,6)
    f.rod(ink,(e*3.82,s*2.768,4.4),(e*3.82,s*2.778,4.4),.054,6)
    # The fitter's orange witness crosses the fastener and its fixed washer.
    f.block(red,(e*3.82,s*2.777,4.479),(.021,.009,.073))
    f.block(red,(e*3.82,s*2.716,4.533),(.021,.01,.045))
    for z in (4.144,4.705):
        f.rod(alloy,(e*3.166,s*2.693,z),(e*3.166,s*2.776,z),.036,6)
    # The stamped shoe position and two paint marks. One lockwired pair per ear.
    for h in (-1,1):
        z=4.4+h*.262
        f.rod(ink,(e*3.543,s*2.666,z),(e*3.543,s*2.671,z),.024,6)
    for j in (-1,1):
        path=[]
        for k in range(45):
            a=math.pi*k/2
            u=k/44
            path.append((e*(3.543-.034*math.sin(u*math.pi)+j*.0026*math.cos(a)),
                        s*(2.671+j*.0026*math.sin(a)),4.138+u*.524))
        f.tube(alloy,path,.00235,7)
    # Loss of enamel around the access side of the clevis.
    chips = [[(.016,.0),(.064,.005),(.106,-.004),(.158,.009),(.16,.013),
              (.085,.005),(.058,.012),(.03,.004)],
             [(.068,.023),(.076,.016),(.128,.016),(.137,.023),(.133,.018)],
             [(.019,.011),(.029,.009),(.043,.016),(.032,.015)]]
    _print(b,'Enamel losses',chips,(e*3.705,s*2.625,4.185),(-s,0,0),(0,0,1),iron)
    _print(b,'Rubbed edge',chips,(e*3.695,s*2.625,4.756),(-s*.65,0,0),(0,0,1),alloy)
    f.block(ink,(e*3.756,s*2.629,4.08),(.277,.009,.092))
    _type(b,'K'+str(1+(e>0)+2*(s>0))+'   09',(e*3.758,s*2.636,4.08),(0,s,0),(0,0,1),.065,ivory)
    for k in (0,1):
        f.block(ink,(e*(3.735+.087*k),s*2.628,4.732),(.038,.008,.121),rot=(0,.4,0))
    b.box('Heel shoe',(e*3.23,s*2,-4.356),(.412,1.512,1.06),grey,.042)
    b.box('Heel pad',(e*3.499,s*2,-4.302),(.155,1.386,.707),iron,.032)
    for u in (-.441,.441):
        y=s*2+u
        f.block(rubber,(e*3.587,y,-4.32),(.069,.337,.49))
        f.block(alloy,(e*3.62,y,-4.32),(.026,.158,.435))
        for z in (-4.587,-4.00):
            f.rod(alloy,(e*3.57,y,z),(e*3.61,y,z),.044,6)
    # The truss beneath the power rack.
    for u in (1.36,2.64):
        f.rod(iron,(e*3.192,s*u,-4.72),(e*2.45,s*u,-5.5),.109,14)
        f.rod(iron,(e*3.21,s*u,4.768),(e*2.472,s*u,5.606),.105,14)
        f.rod(alloy,(e*3.022,s*u,4.898),(e*2.765,s*u,5.26),.132,14)
        f.rod(m['graphite'],(e*3.116,s*u,-4.318),(e*3.116,s*u,4.318),.129,12)
    for u in (1.174,2.826):
        for j in range(3):
            z=-3.62+2.37*j
            a=e*(3.171 if j%2 else 2.202)
            d=e*(2.202 if j%2 else 3.171)
            f.rod(iron,(a,s*u,z),(d,s*u,z+2.37),.065)
            f.rod(alloy,(a,s*u,z),(a+.112*(d-a),s*u,z+.265),.082)

def _hull(b,number):
    m = b.m
    f = _Fittings(b)
    iron = _finish(b.mat('Titanium forgings','#66717A',.69,.335),(1.,1.,2.),.27)
    grey = _finish(b.mat('Ceramic leaves','#BFC3BB',.18,.48),(.3,1,4),.14)
    new = b.mat('Fresh ceramic','#F0EEE2',.12,.43)
    polish = _finish(b.mat('Nickel seat','#D7D8CB',.84,.21),(.65,.65,23.),.45)
    for s in (-1,1):
        # Split load path. Short open sections between the cassettes leave
        # the centreline and the lower return pipework visible from below.
        _panel(b,'Freight cell', _oct(-3.004,.22,3.004,5.763,.682),
               s*.98,s*2.96,m['graphite'],.062)
        _door(b,f,s,number,iron)
        _power(b,f,s,iron)
        for t in (-1,1):
            _cap(b,f,s,t,number,iron)
        for e in (-1,1):
            _radiator(b,f,e,s,number,iron,grey,new)
            _catch(b,f,s,e,iron,polish)
    f.done()

def car(position=_ZERO, rotation=SEA_ROT, prefix='Car_', geo=False, number='07'):
    """Build closed 07 or its sister 12. A ribbon is always built separately.
    Geo only alters roller separation. Set rotation=GEO_ROT on both at station.
    """
    if number not in ('07','12'):
        raise ValueError("Use '07' for the moving car or '12' for the one on the siding.")
    b = _Build(prefix,'Car '+number,position,rotation)
    b.m.update({k:material(k,prefix) for k in _FINISHES})
    if number=='12':
        b.m['red'] = b.mat('Relief stripe','#AE5037',.14,.43)
    for name,exposure,loss in [('ivory',.21,'#918779'),('red',.22,SALT_IVORY),
                               ('ink',.18,'#43515B'),('yellow',.26,'#655549')]:
        _finish(b.m[name],(1.3,1.,.77),exposure,loss,.643 if name=='yellow' else .707)
    _finish(b.m['alloy'],(1,1,3),.18)
    _finish(b.m['graphite'],(1,1,1),.27)
    _hull(b,number)
    _drive(b,(GEO_GAUGE if geo else SEA_GAUGE)*.5)
    _receivers(b)
    b.root['fleet_number'] = number
    b.root['initial_xyz'] = tuple(float(c) for c in position)
    return b.root

def key_travel(root, frame, metres):
    """Key a cumulative signed distance measured from the initial build position.
    Call for samples in ascending frame order before changing the root's parent.
    Inclined builds rise on their own +Z. No drivers, handlers or render scripts.
    """
    root.location = Vector(root['initial_xyz']) + root.rotation_euler.to_matrix() @ Vector((0,0,metres))
    root.keyframe_insert(data_path='location',frame=frame)
    for pivot in root.children:
        if 'roll_sign' in pivot:
            pivot.rotation_euler.x = pivot['roll_sign']*metres/DRUM_RADIUS
            pivot.keyframe_insert(data_path='rotation_euler',index=0,frame=frame)
    return root



def proof_light(position=_ZERO, rotation=SEA_ROT, prefix='Proof_', on_frame=None, strength=4.):
    """A pair of green proof windows in a common die-cast housing at both docks.
    Position is the back plate centre. Front looks along LOCAL -Y. Angle freely.
    Without on_frame the unit is lit. With it, it stays dark up to the preceding
    frame, then lights and stays lit. Uses only material emission, no point lamp.
    """
    b = _Build(prefix,'Proof indicator',position,rotation)
    ink = _finish(material('ink',prefix), (1.3,1.1,1.4),.185,'#858E8C',.657)
    rim = _finish(material('alloy',prefix),(1.,3.,1.),.22)
    rubber = material('rubber',prefix)
    body = _finish(b.mat('Die casting','#566065',.39,.49),(1.,1.,2.),.18,'#908772',.661)
    # A narrow visor keeps direct sunlight off the lens.
    b.box('Mount',(0,-.012,0),(.48,.024,.24),body,.011)
    b.box('Seal',(0,-.026,0),(.422,.022,.224),rubber,.009)
    _panel(b,'Case',_oct(-.208,-.109,.208,.109,.033),-.105,-.023,ink,.012)
    _panel(b,'Bezel',_oct(-.197,-.098,.197,.098,.028),-.115,-.104,rim,.004)
    _panel(b,'Face',_oct(-.188,-.089,.188,.089,.023),-.119,-.113,ink,.002)
    b.box('Shade',(0,-.128,.112),(.422,.104,.012),ink,.004)
    b.box('Worn lip',(-.091,-.179,.113),(.078,.002,.003),rim,.0006)
    glass=b.mat('Prismatic glass','#17382F',.12,.21)
    node=glass.node_tree.nodes.get('Principled BSDF')
    node.inputs['Emission Color'].default_value=linear(SEA_MINT)
    power=node.inputs['Emission Strength']
    if on_frame is not None:
        power.default_value=0.
        power.keyframe_insert(data_path='default_value',frame=on_frame-1)
    power.default_value=strength
    if on_frame is not None:
        power.keyframe_insert(data_path='default_value',frame=on_frame)
    f=_Fittings(b)
    for sign in (-1,1):
        x=sign*.077
        # Two recessed glass windows separated by a real dark mullion.
        for inset,mat,y0,y1 in ((0.,rubber,-.127,-.117),(.008,glass,-.131,-.124)):
            _panel(b,'Lens',_oct(x-.072+inset,-.056+inset,x+.072-inset,.073-inset,.013),
                   y0,y1,mat,.0021)
        for i in range(9):
            u=x+(i-4)*.013
            f.rod(glass,(u,-.130,-.04),(u,-.130,.057),.00165,8)
        for e in (-1,1):
            for u,v,h,r in [(.222,.087,.024,.013),(.169,.06,.119,.008)]:
                f.rod(rubber,(u*sign,-h,v*e),(u*sign,-h-.002,v*e),r,16)
                f.rod(rim,(u*sign,-h-.001,v*e),(u*sign,-h-.007,v*e),r*.82,6)
                f.rod(ink,(u*sign,-h-.006,v*e),(u*sign,-h-.0073,v*e),r*.42,6)
    _type(b,'P R O V E D',(0,-.12,-.071),(0,-1,0),(0,0,1),.021,rim)
    f.done()
    return b.root
