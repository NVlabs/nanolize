"""Columbia's unified S-band high-gain antenna.

All dimensions in metres. The shared azimuth datum owns the fixed hinge bed.
In HGA space -Z is down the boom. In DishHead space +Y is back towards the
hinge and +Z looks out through the horns. One tracking move combines a turn
about the spindle coaxial with the boom (+Y) with a small pitch on the fork.
"""
from math import pi, tau, sin, cos, radians, exp, sqrt
import random

from mathutils import Vector as V
import base
import shared


SEED = 1071969
DISH_COUNT, RIB_COUNT = 4, 8                         # per head, per aperture
R = shared.CSM_DISH_DIAMETER / 2
Z_LIP, BOWL = .118, .113
RIM_STEPS, RIB_STEPS = 144, 16
WINDOW_STEPS = 24
JACKET_STEPS = (32, 10)
HORN_SEAMS = (22, 214, 106, 313)
WIRE_LAY = (16, -23, 33, -8)
JOINTS = (.121, .591, 1.113, 1.237)                 # supplied boom clamps
SIDES = (-1, 1)
X_AXIS = (0, pi / 2, 0)
INDEX_DEGREES, PITCH_DEGREES = 4.8, -2.7
SPINDLE_SEAT = .151
SWING_START, INDEX_START, INDEX_END = 32, 96, 105
SPLICES = (115, 61, 299, 194)                       # seam angles on the die
BIAS = {0: 4, 1: 0, 3: 2}                           # re-hemmed screen sectors


def csm(name):
    return base.part('CSM.' + name)


def pieces(parent, title):
    name = 'ARRAY_CSM.' + title
    return sorted((o for o in parent.children
                   if o.name == name or o.name.startswith(name + '.')),
                  key=lambda o: o.name)


def coat(ob, mat):
    ob.data.materials[0] = mat
    return ob


def at(a, r, z):
    return (r*cos(a), r*sin(a), z)


def height(r):
    return Z_LIP - BOWL + BOWL*(r/R)**2


def cable_curve(k, name, parent, material, radius, controls, n=4):
    """A restrained line, interpolated through the clip centres."""
    p = list(map(V, controls))
    p.insert(0, 2*p[0]-p[1])
    p.append(2*p[-1]-p[-2])
    path = []
    for j in range(1, len(p)-2):
        a,b,c,d = p[j-1:j+3]
        for i in range(n):
            t = i/n
            path.append(b + .5*t*((c-a)+t*(2*a-5*b+4*c-d+t*(3*b-a-3*c+d))))
    path.append(p[-2])
    return k.tube(name, path, radius, material, parent, res=2)


def mesh_cloth(k, bias=False):
    """A filtered wire screen, with a finite open area in the shadows too.

    Individual wires are well below a pixel here. Let the side of each wire
    close up its neighbour's opening at grazing angles. Use the much longer
    tension variations across and along the weave in place of a fine grid.
    """
    mat = k.mat('Cut on bias' if bias else 'Woven metal',
                '393835' if bias else '303335', .405, .53)
    nt = mat.node_tree
    link = nt.links.new

    def node(t,x,y):
        n=nt.nodes.new('ShaderNode'+t)
        n.location=(x,y)
        return n

    def modify(source,x,y,scale,offset):
        n=node('Math',x,y)
        n.operation='MULTIPLY_ADD'
        link(source,n.inputs[0])
        n.inputs[1].default_value=scale
        n.inputs[2].default_value=offset
        return n.outputs[0]

    def combine(a,b,x,y,op):
        n=node('Math',x,y)
        n.operation=op
        link(a,n.inputs[0])
        link(b,n.inputs[1])
        return n.outputs[0]

    # UVs carry the cutting direction and extra cloth needed at the lip.
    # The individual wires cannot resolve. Represent their average openings
    # and only the slow, low contrast pick variation in groups of wires.
    uv=node('UVMap',-2580,260)
    uv.uv_map='ARRAY_cut'
    axes=node('SeparateXYZ',-2350,220)
    link(uv.outputs[0],axes.inputs[0])
    grain=[]
    for i,(pitch,scale) in enumerate(((.0217,(31,4,1)),(.0229,(4,31,1)))):
        y=510-435*i
        v=node('VectorMath',-2310,y)
        v.operation='MULTIPLY'
        link(uv.outputs[0],v.inputs[0])
        v.inputs[1].default_value=scale
        n=node('TexNoise',-2100,y)
        n.inputs['Scale'].default_value=1
        n.inputs['Detail'].default_value=1
        link(v.outputs[0],n.inputs['Vector'])
        phase=modify(axes.outputs[i],-2080,y-170,tau/pitch,0)
        wave=node('Math',-1680,y-130)
        wave.operation='SINE'
        link(combine(phase,n.outputs[0],-1880,y-140,'ADD'),wave.inputs[0])
        # Keep both intersections and longer variations in wire tension.
        grain.append(combine(modify(wave.outputs[0],-1470,y-130,.153,0),
                             n.outputs[0],-1280,y,'ADD'))
    cross=combine(*grain,-1070,390,'ADD')
    sector=node('Attribute',-1070,145)
    sector.attribute_name='ARRAY_tension'
    density=combine(modify(cross,-880,390,.29,-.29),sector.outputs['Fac'],-690,390,'ADD')

    geo=node('NewGeometry',-1200,920)
    facing=node('VectorMath',-960,920)
    facing.operation='DOT_PRODUCT'
    link(geo.outputs['Incoming'], facing.inputs[0])
    link(geo.outputs['Normal'], facing.inputs[1])
    opening=node('MapRange',-750,920)
    opening.interpolation_type='SMOOTHSTEP'
    for j,v in enumerate((.045,.99,.022,.152 if bias else .202),1):
        opening.inputs[j].default_value=v
    link(facing.outputs[1],opening.inputs[0])

    p=nt.nodes['Principled BSDF']
    p.inputs['Specular IOR Level'].default_value=.18
    p.inputs['Anisotropic'].default_value=.58
    tangent=node('Tangent',-340,-660)
    tangent.direction_type='UV_MAP'
    tangent.uv_map='ARRAY_cut'
    link(tangent.outputs['Tangent'],p.inputs['Tangent'])
    p.inputs['Sheen Weight'].default_value=.045
    p.inputs['Sheen Roughness'].default_value=.72
    p.inputs['Sheen Tint'].default_value=shared._rgba('74787A')
    glazing=node('Attribute',-1070,-230)
    glazing.attribute_name='ARRAY_burnish'
    modulation=combine(modify(cross,-860,-50,-.45,.45),glazing.outputs['Fac'],-648,-70,'ADD')
    reflectance=node('VectorMath',-407,-30)
    reflectance.operation='SCALE'
    reflectance.inputs[0].default_value=mat.diffuse_color[:3]
    link(modulation,reflectance.inputs['Scale'])
    link(reflectance.outputs[0],p.inputs['Base Color'])
    link(modify(modulation,-389,-308,-.15,.678),p.inputs['Roughness'])
    tr=node('BsdfTransparent',-110,510)
    mix=node('MixShader',150,720)
    link(combine(opening.outputs[0],density,-475,810,'MULTIPLY'),mix.inputs[0])
    link(p.outputs[0],mix.inputs[1])
    link(tr.outputs[0],mix.inputs[2])
    nt.nodes['Material Output'].location=(395,720)
    link(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    return mat


def finishes(k):
    m = dict(
        screen=mesh_cloth(k), bias=mesh_cloth(k, True),
        carbon=k.mat('Graphite enamel', shared.CARBON, .14, .58, noise=36),
        rim=k.mat('Burnished black rim','222327',.32,.51,noise=24),
        graphite=k.mat('Baked seam','161719',.18,.60,noise=38),
        fold=k.mat('Folded rib shoulders','424142',.58,.46,noise=44),
        rubbed=k.mat('High spots','7C7A72',.63,.38,noise=22),
        lip=k.mat('Rolled return','B4B5AF',.63,.37,noise=23),
        blued=k.mat('Tempered bead','413F3D',.47,.46,noise=38),
        nickel=k.mat('Nickel plate', 'D1CEBE', .85, .29, noise=52),
        shell=k.mat('Conversion coat', '828787', .62, .40, noise=19),
        satin=k.mat('Dural', shared.DURAL, .68, .36, noise=37),
        pale=k.mat('Heat control', shared.PORCELAIN, .07, .49, noise=43),
        tape=k.mat('Dielectric binding','C7C1AC',.045,.55,noise=50),
        alloy=k.mat('Vacuum metallised tape','ADA897',.70,.36,noise=27),
        brown=k.mat('Joint insulation','533E2D',.24,.51,noise=29),
        line=k.mat('Braided sleeve', '5C5D59', .52, .48, noise=63),
        boot=k.mat('Potting', '242323', .06, .55),
        hot=k.mat('Braze', 'A57344', .68, .31, noise=53),
        face=k.mat('Aperture', '24211F', .24, .57, noise=27,bump=.00032),
        slide=k.mat('Thermal jacket','B7B8B0',.12,.58,noise=31),
        barrel=k.mat('Tube stock','8A918E',.28,.61,noise=25),
        frame=k.mat('Etched alloy','736F68',.29,.59,noise=61),
        cap=k.mat('Oxidised collar','35373A',.52,.45,noise=31),
        cover=k.mat('Access plate','555B59',.53,.55,noise=39),
        wrap=k.mat('Thermal facing','AAA69C',.71,.377,noise=32,bump=.00033),
        seam=k.mat('Folded aluminium','999A90',.53,.48,noise=26),
        flange=k.mat('Insulating washer','67523A',.42,.52,noise=41),
    )
    for key,level in (('face',.185),('slide',.24),('frame',.29),('barrel',.26),
                      ('carbon',.155),('graphite',.175),('rim',.26),('cap',.23)):
        m[key].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=level
    pane=m['face'].node_tree.nodes['Principled BSDF']
    pane.inputs['Sheen Weight'].default_value=.065
    pane.inputs['Sheen Tint'].default_value=shared._rgba('80664A')
    return m


def hinge(k, m, arm):
    """Fit the trunnion within the valley between the two SM blankets."""
    axis = csm('Antenna axis')
    hub = k.empty('Static clevis', arm.location, parent=axis)
    bed = coat(csm('HGA hinge bed'), m['shell'])
    bed.location = arm.location+V((0,-.072,.081))
    bed.scale = (.238/.317, .19/.364, .018/.146)
    spindle = coat(csm('Hinge'),m['nickel'])
    spindle.scale = (.046/.105, .046/.105, .325/.426)
    for s in SIDES:
        k.box('Fixed lug',(s*.105,-.033,.043),(.025,.107,.075),m['shell'],hub,bevel=.009)
        k.cyl('Bearing',(s*.105,0,0),.065,.035,m['satin'],hub,X_AXIS,n=32,bevel=.004)
        k.cyl('Race',(s*.135,0,0),.055,.023,m['rim'],hub,X_AXIS,n=32,bevel=.003)
        k.cyl('Thrust washer',(s*.151,0,0),.05,.011,m['nickel'],arm,X_AXIS,n=28)
        k.cyl('Axle retainer',(s*.168,0,0),.033,.025,m['shell'],arm,X_AXIS,n=6,bevel=.002)
    k.cyl('Pivot shoulder',(0,0,0),.070,.161,m['shell'],arm,X_AXIS,n=32,bevel=.005)
    # Exposed polish tracks around the oscillating pin ends.
    for x,a,b in ((-.157,-.83,1.78),(.157,-.92,-.05),(.157,.2,2.54)):
        k.tube('Buffed arc',[(x,.046*cos(a+(b-a)*t/24),.046*sin(a+(b-a)*t/24))
                             for t in range(25)], .0016, m['satin'], arm)


def boom(k,m,arm):
    # Keep the square-section tube and the four split bands. Leave a bare
    # neck for the journal between the last saddle and the head.
    tube=coat(csm('Boom'),m['barrel'])
    length = -csm('DishHead').location.z
    tube.scale.z = (length-SPINDLE_SEAT)/1.424
    tube.location.z = -.5*(length-SPINDLE_SEAT)
    k.box('Outer slide',(0,0,-.305),(.124,.122,.472),m['slide'],arm,bevel=.01)
    k.box('Shoulder',(0,0,-.517),(.13,.128,.063),m['barrel'],arm,bevel=.006)
    k.box('Slide seal',(0,0,-.559),(.12,.121,.023),m['boot'],arm,bevel=.004)
    for i,o in enumerate(pieces(arm,'Boom band')):
        coat(o, m['frame'])
        o.location.z = -JOINTS[i]
        o.scale.y = .904
        if i in (0,2):
            k.box('Dark strap',(0,0,o.location.z+.003),(.173,.134,.017),m['carbon'],arm,bevel=.003)
        for s in SIDES:
            y=-.026 if s<0 and i<2 else .029
            k.box('Clip',(s*.081,y,o.location.z),(.034,.072,.026),m['nickel'],arm,bevel=.007)
            k.cyl('Clip nut',(s*.102,y-.007,o.location.z),.014,.016,m['satin'],arm,X_AXIS,n=6)
    # Folded flanges either side of the guide, with one exposed splice.
    for s in SIDES:
        k.box('Guide',(s*.044,-.054,-.851),(.013,.009,.527),m['shell'],arm,bevel=.002)
        k.box('Slide lip',(s*.049,-.061,-.307),(.012,.007,.36),m['satin'],arm,bevel=.002)
    k.box('Slide closing plate',(.004,-.061,-.381),(.06,.006,.178),m['cap'],arm,bevel=.002)
    for z in (-.311,-.456):
        for x in (-.014,.021):
            k.cyl('Plate screw',(x,-.064,z),.006,.003,m['frame'],arm,rot=(pi/2,0,0),n=8)
    k.box('Field join',(.018,-.055,-.745),(.033,.006,.119),m['blued'],arm,bevel=.001)
    k.box('Joint binding',(0,0,-.724),(.118,.12,.021),m['cover'],arm,bevel=.003)
    # A thin return of dull foil passes the near side of the sleeve. Its lap
    # steps across the exposed face and interrupts the long solar reflection.
    for x,depth,z,h in ((.058,-.003,-.242,.124),(.056,.001,-.315,.056)):
        k.box('Foil return',(x,-.061+depth/2,z),(.015,.005,h),m['seam'],arm,bevel=.001)
    k.box('Splice clamp',(0,-.062,-.178),(.122,.007,.016),m['frame'],arm,bevel=.002)


def sleeve(k,m,arm):
    """One foil overlap on the exposed beam between the guide rails."""
    # Clip the return under the feet of both flanges, let the middle lift.
    vv,ff=[],[]
    n=12
    for i in range(29):
        z=i/28
        for j in range(n+1):
            x=j/n
            pinned=sin(pi*x)*sin(pi*z)
            crease=sin(16*z+2*x)+.51*sin(43*z-9*x)+.3*sin(28*x-15*z)
            y=-.055-pinned*(.0021+.00175*crease)
            t=len(vv)
            vv.append((.083*(x-.5),y,-.807-.233*z-.009*x))
            if i and j:
                ff.append((t-n-2,t-1,t,t-n-1))
    cover=k.mesh('Beam overlap',vv,ff,m['shell'],arm,smooth=True)
    cover.modifiers.new('ARRAY_HGA.Binding gauge','SOLIDIFY').thickness=.0005
    k.box('Fold over',(-.004,-.056,-.814),(.087,.004,.015),m['seam'],arm,
          rot=(0,.098,0),bevel=.0016)
    k.box('Slide stop',(0,0,-1.057),(.119,.121,.027),m['cap'],arm,bevel=.004)
    k.box('Heel',(0,-.0605,-1.055),(.052,.011,.032),m['shell'],arm,bevel=.0025)


def dress_line(k,m,arm,cable,s):
    # Use the centreline of the actual curve so that the swages follow
    # its two non-circular bends exactly. One branch has a brazed joint.
    pts=[p.co.xyz for p in cable.data.splines[0].points]
    # Six spline intervals between successive clips or control bends.
    for a,b,mat in ((13,14,'boot'),(15,16,'shell'),(21,22,'hot' if s>0 else 'frame'),
                    (22,23,'boot')):
        k.rod('Line sleeve',pts[a],pts[b],.0165,m[mat],arm,n=12)
    # One standoff on each run, offset along the boom. A darker binding
    # wraps over the feed against the saddle. Keep a visible open span.
    i=20 if s>0 else 16
    v=pts[i]
    k.box('Saddle',(.066*s,v.y,v.z),(.038,.038,.031),m['shell'],arm,bevel=.005)
    k.rod('Strain relief',(.076*s,v.y,v.z),v,.014,m['shell'],arm,n=8)
    t=(pts[i+1]-pts[i-1]).normalized()
    k.rod('Lashing',v-.014*t,v+.014*t,.019,m['carbon'],arm,n=14)


def feeds(k,m,arm,head,spindle):
    flex = []
    for o in pieces(arm,'Feed cable'):
        o.hide_render = True
    for s in SIDES:
        x = .079*s
        h = .013 if s<0 else .018
        y=.025*s
        pts=[(.071*s,.012*s,-.044),(x,y,-JOINTS[0]),(x+s*h,-.056 if s<0 else .031,-.335),
             (x,y,-JOINTS[1]), (x+s*(.012 if s<0 else .026),-.024 if s<0 else .017,-.859), (x,.025,-JOINTS[2]),
             (x,.025,-JOINTS[3])]
        line=cable_curve(k,'Clamped line',arm,m['line' if s<0 else 'rubbed'],.0125,pts,6)
        dress_line(k,m,arm,line,s)
        # Restrained loops flex between the last fixed clips and the turning
        # journal. Keep both ends captive, including during the tracking set.
        y = -head.location.z-JOINTS[-1]
        drop=.127 if s<0 else .156
        loop=cable_curve(k,'Return loop',head,m['line' if s<0 else 'seam'],.0115,[
                    (x,y+.005,-.025),(s*.09,y-.029,-.055),(s*.089,.141,-.093),
                    (s*.086,.091,-drop),(s*.072,.041,-drop-.001),
                    (s*.072,.010,-.101),(s*.072,.008,-.075)],6)
        loop.shape_key_add(name='ARRAY_Latched')
        bent=loop.shape_key_add(name='ARRAY_Tracking')
        loop.data.shape_keys.name='ARRAY_HGA.Loop flex'
        for i,pt in enumerate(bent.data):
            turn=INDEX_DEGREES*base.ease((i-4)/(len(bent.data)-11))
            pt.co=base.ry(turn) @ pt.co
        flex.append(bent)
        k.cyl('Coupling',(s*.072,.008,-.076),.020,.037,m['rubbed' if s<0 else 'shell'],spindle,n=8)
        k.cyl('Loop sleeve',(s*.072,.008,-.096),.013,.018,m['boot'],spindle,n=14)
    return flex


def gimbal(k,m,head):
    spindle = k.empty('Index',parent=head)
    stage = k.empty('Pitch',parent=spindle)
    for o in list(head.children):
        if o.name.startswith('ARRAY_CSM.'):
            o.parent = stage
    # End the square tube at the outer bearing. The spindle carries
    # the transverse axle, the four reflectors ride on its common fork.
    axial = (pi/2,0,0)
    k.cyl('Spindle seat',(0,SPINDLE_SEAT,0),.065,.036,m['shell'],head,axial,n=32,bevel=.003)
    k.cyl('Dust seal',(0,.128,0),.058,.014,m['boot'],head,axial,n=32,bevel=.002)
    k.cyl('Spindle',(0,.081,0),.054,.088,m['satin'],spindle,axial,n=32,bevel=.003)
    k.cyl('Thrust ring',(0,.108,0),.063,.018,m['shell'],spindle,axial,n=32,bevel=.002)
    k.cyl('Pitch axle',(0,0,0),.063,.169,m['shell'],spindle,X_AXIS,n=32,bevel=.004)
    for s in SIDES:
        k.cyl('Pitch bearing',(s*.091,0,0),.068,.032,m['rim'],spindle,X_AXIS,n=32,bevel=.003)
        k.cyl('Pitch cover',(s*.126,0,0),.071,.041,m['shell'],stage,X_AXIS,n=32,bevel=.003)
        k.cyl('Pitch boss',(s*.149,0,0),.048,.015,m['satin'],stage,X_AXIS,n=24,bevel=.003)
        k.cyl('Pitch plug',(s*.16,0,0),.027,.012,m['nickel'],stage,X_AXIS,n=8)
        k.box('Crosshead',(s*.124,0,.056),(.031,.193,.068),m['shell'],stage,bevel=.009)
        for d in SIDES:
            k.box('Fork arm',(s*.124,d*.089,.015),(.031,.099,.089),m['shell'],stage,
                  rot=(-d*.3,0,0),bevel=.008)

    drives(k,m,head,stage)
    return spindle,stage


def drives(k,m,head,stage):
    """Concentric actuator casings around the two existing bearings."""
    axial=(pi/2,0,0)
    # Fixed azimuth motor. A shadow joint separates the moving shaft
    # from the mount. The fasteners sit inside the diameter of the flange.
    k.cyl('Drive body',(0,.174,0),.075,.034,m['cover'],head,axial,n=32,bevel=.005)
    k.cyl('Drive rim',(0,.155,0),.081,.016,m['blued'],head,axial,n=32,bevel=.003)
    k.cyl('Drive seal',(0,.141,0),.069,.016,m['carbon'],head,axial,n=32,bevel=.002)
    for i in range(6):
        a=i*tau/6+.11
        k.cyl('Cover stud',(.074*cos(a),.146,.074*sin(a)),.0055,.006,m['nickel'],head,axial,n=6)
    # Pitch drive on the nearer trunnion with a dark isolator and
    # a shallow spun cup. The smaller far end is a plain bearing.
    k.cyl('Pitch motor',(.151,0,0),.077,.028,m['frame'],stage,X_AXIS,n=32,bevel=.004)
    k.cyl('Pitch seal',(.166,0,0),.069,.009,m['boot'],stage,X_AXIS,n=32)
    k.cyl('Pitch can',(.180,0,0),.066,.023,m['satin'],stage,X_AXIS,n=32,r2=.057,bevel=.005)
    k.cyl('Pitch key',(.192,0,0),.037,.011,m['cap'],stage,X_AXIS,n=24,bevel=.003)
    k.cyl('Key head',(.198,0,0),.016,.007,m['nickel'],stage,X_AXIS,n=6)
    for i in range(6):
        a=i*tau/6+.36
        k.cyl('Motor stud',(.193,.047*cos(a),.047*sin(a)),.0063,.006,m['cover'],stage,X_AXIS,n=6)
    # Three short polish marks on the exposed edge of the index bearing.
    for a,b in ((.24,.92),(1.29,1.73),(2.31,2.96)):
        k.tube('Index polish',[(.080*cos(a+(b-a)*i/12),.155,.080*sin(a+(b-a)*i/12))
                                for i in range(13)],.004,m['nickel'],head)
    # Short load straps carry the light case into the moving crosshead.
    for s in SIDES:
        k.box('Tie plate',(.14,s*.066,.101),(.011,.042,.115),m['shell'],stage,
              rot=(.13*s,-.09,0),bevel=.003)
        k.cyl('Tie screw',(.146,s*.062,.134),.009,.008,m['nickel'],stage,X_AXIS,n=6)

    # Jumper from the pitch case to the square feed. Both sockets turn
    # together. Keep the arch inboard of the four reflector rims.
    cable_curve(k,'Braided jumper',stage,m['seam'],.011,[
        (.179,-.019,.048),(.196,-.026,.081),(.207,-.017,.137),
        (.196,.023,.194),(.174,.032,.211),(.146,.032,.212)])
    k.cyl('Jumper plug',(.15,.032,.212),.021,.034,m['cap'],stage,X_AXIS,n=8)
    k.cyl('Jumper ferrule',(.166,.032,.212),.017,.012,m['nickel'],stage,X_AXIS,n=12)
    k.rod('Boot',(.177,-.019,.047),(.192,-.025,.074),.016,m['boot'],stage,n=12)


def fork_lag(frame):
    """Torsion under the boom's acceleration, in radians.

    The base drives -90 degrees with cubic ease, so the acceleration
    during deployment is a linear ramp. Superpose two damped responses
    to switch that load off at the stop. Stiffness and damping are
    reconstructed. The tracking servo takes out the last small residual.
    """
    if frame <= SWING_START or frame >= INDEX_END:
        return 0.
    t=(frame-SWING_START)/base.FPS
    span=(INDEX_START-SWING_START)/base.FPS
    omega=tau*1.78
    decay=.31*omega
    w=sqrt(omega**2-decay**2)
    static=3*pi/(span*omega)**2

    def ramp(seconds,slope):
        if seconds <= 0.:
            return 0.
        p=static*(1-2*decay*slope/omega**2)
        v=static*slope
        return p+v*seconds-exp(-decay*seconds)*(
            p*cos(w*seconds)+(v+decay*p)/w*sin(w*seconds))

    load=ramp(t,-2/span)+ramp(t-span,2/span)
    return load*base.ease((INDEX_END-frame)/(INDEX_END-INDEX_START))


def tracking(spindle,stage,flex):
    # One compliant fork carries all four screens. Azimuth turns the
    # two cable ends at the journal, pitch is downstream of the sockets.
    @base.on_shot
    def acquire(sid):
        stage.animation_data_clear()
        spindle.animation_data_clear()
        for key in flex:
            key.id_data.animation_data_clear()
        deploy=sid=='S2'
        frames=(0,*range(SWING_START,INDEX_END+1),217) if deploy else (0,217)
        for f in frames:
            t=base.ease((f-INDEX_START)/(INDEX_END-INDEX_START)) if deploy else float(sid!='S1')
            stage.rotation_euler.x=radians(PITCH_DEGREES)*t+(fork_lag(f) if deploy else 0.)
            stage.keyframe_insert('rotation_euler',index=0,frame=f)
            if 0<f<INDEX_START:
                continue
            spindle.rotation_euler.y=radians(INDEX_DEGREES)*t
            spindle.keyframe_insert('rotation_euler',index=1,frame=f)
            for key in flex:
                key.value=t
                key.keyframe_insert('value',frame=f)
        base.linear(spindle)
        base.linear(stage)
        for key in flex:
            base.linear(key.id_data)


def mitred(profile, centre=0, closed=False):
    """Eight points around each square section, clipped to clear the rims."""
    verts, faces = [], []
    for r,cut,z in profile:
        q=r-cut
        verts.extend((x,y,z-centre) for x,y in (
            (r,-q),(r,q),(q,r),(-q,r),(-r,q),(-r,-q),(-q,-r),(q,-r)))
    for n in range(len(profile)-int(not closed)):
        a=n*8
        b=(a+8)%len(verts)
        faces.extend((a+j,a+(j+1)%8,b+(j+1)%8,b+j) for j in range(8))
    if not closed:
        faces.extend((tuple(reversed(range(8))),tuple(range(len(verts)-8,len(verts)))))
    return verts,faces


def window(k,m,stage):
    """Thin dark RF window behind a turned-down metal lip and shadow gap."""
    face = coat(csm('Feed face'),m['face'])
    face.location.z=.2825
    # Broad, shallow draw in the skin, constrained by a crimp on each edge.
    # Give the lower corner a little more take-up under the fastener.
    n=WINDOW_STEPS
    vv,ff=[],[]
    for j in range(n+1):
        y=j*2/n-1
        for i in range(n+1):
            x=i*2/n-1
            p=len(vv)
            t=(1-x*x)*(1-y*y)
            z=-.0065*t+.0026*t*sin(4*x+2*y-1)
            z+=.0015*t*sin(10*y-4*x)*(.7+.3*x)
            z+=.0013*sin(16*y-3*x)*(x**6-x**12)+.0014*sin(14*x+7*y)*(y**6-y**12)
            vv.append((.122*x,.122*y,z))
            if i and j:
                ff.append((p-n-2,p-n-1,p,p-1))
    face.data.clear_geometry()
    face.data.from_pydata(vv,[],ff)
    face.data.polygons.foreach_set('use_smooth',[True]*len(ff))
    face.data.update()
    skin=face.modifiers.new('ARRAY_HGA.Window skin','SOLIDIFY')
    skin.thickness=.001
    vv,ff=mitred([(.14,.008,.269),(.14,.008,.296),(.135,.008,.301),
                  (.121,.009,.301),(.115,.010,.295),(.115,.010,.275),
                  (.119,.008,.272),(.119,.008,.269)],closed=True)
    ret=k.mesh('Window frame',vv,ff,m['frame'],stage,bevel=.001)
    for key in ('boot','shell','seam'):
        ret.data.materials.append(m[key])
    for f in ret.data.polygons:
        f.material_index=(2,3,0,2,1,1,1,1)[f.index//8]
    # An inner seat leaves a dark shoulder between the satin edging and
    # the drawn face. The clamping strips butt against the corner washers.
    vv,ff=mitred([(.118,.010,.278),(.118,.010,.288),(.111,.011,.287),
                  (.105,.011,.284),(.104,.011,.278)],closed=True)
    seat=k.mesh('Window seat',vv,ff,m['cap'],stage)
    seat.data.materials.append(m['rubbed'])
    for f in seat.data.polygons:
        if f.index//8==2: f.material_index=1
    for a in range(4):
        for d in (-.093,.091):
            pos=(.128,d,.302)
            k.cyl('Window screw',base.rz(90*a)@V(pos),.0083,.004,m['carbon'],stage,n=8)
        k.box('Edge return',base.rz(90*a)@V((.128,.002,.302)),
              (.011,(.112,.148,.101,.123)[a],.004),m[('shell','rubbed','seam','frame')[a]],
              stage,rot=(0,0,pi*a/2),bevel=.0015)
    k.box('Corner clip',(.124,.119,.302),(.03,.032,.008),m['blued'],stage,
          rot=(0,0,-.04),bevel=.003)
    k.cyl('Corner screw',(.124,.119,.308),.008,.005,m['nickel'],stage,n=6)


def central_feed(k,m,stage):
    # Trim the existing square box around the inboard rim quadrants. Full
    # 280 mm square at the window. The narrower foot clears all four beads.
    feed=coat(csm('Central feed'),m['slide'])
    vv,ff=mitred([(.131,.029,.081),(.131,.029,.14),(.137,.011,.176),
                  (.137,.011,.259),(.139,.008,.264),(.139,.008,.268)],feed.location.z)
    feed.data.clear_geometry()
    feed.data.from_pydata(vv,[],ff)
    feed.data.update()
    feed.modifiers[0].width=.0026

    window(k,m,stage)
    for name,z,w,r,c,mat in [('Feed gasket',.092,.015,.134,.032,'rim'),
                             ('Feed crimp',.181,.011,.139,.012,'satin'),
                             ('Top seal',.264,.012,.1395,.011,'rim')]:
        vv,ff=mitred([(r,c,z-w/2),(r,c,z+w/2)])
        k.mesh(name,vv,ff,m[mat],stage,bevel=.002)
    jacket(k,m,stage)
    cover_edges(k,m,stage)


def jacket(k,m,stage):
    """Lapped thermal facing between the two retaining bands."""
    nv,nh=JACKET_STEPS
    vv,ff=[],[]
    for j in range(nh+1):
        t=j/nh
        for i in range(nv+1):
            u=i/nv
            a=sin(pi*u)*sin(pi*t)
            pleat=sin(17*u+4*t)+.7*sin(32*u-2*t+.1)+.24*sin(52*u+7*t)
            h=.0011+a*(.0026+.00228*pleat)
            if i in (0,nv) or j in (0,nh):
                h=-.001
            p=len(vv)
            vv.append(((u-.5)*.252,-.137-h,.186+t*.076))
            if i and j:
                ff.append((p-nv-2,p-nv-1,p,p-1))
    facing=k.mesh('Folded facing',vv,ff,m['wrap'],stage,smooth=True)
    facing.modifiers.new('ARRAY_HGA.Jacket skin','SOLIDIFY').thickness=.00045


def cover_edges(k,m,stage):
    # Rolled edge on the aft return of the square housing. The lower skin
    # overlaps the two side pieces. Three inset fixings leave the middle bare.
    q = (pi/2,0,0)
    k.box('Return seam',(.004,-.137,.192),(.246,.006,.015),m['rubbed'],stage,bevel=.002)
    k.box('Return cleat',(-.089,-.140,.223),(.034,.007,.075),m['shell'],stage,bevel=.002)
    for x,y,z in ((-.089,-.143,.217),(-.089,-.143,.251),(.096,-.140,.193)):
        k.cyl('Seat',(x,y,z),.0085,.003,m['flange'],stage,q,n=12)
        k.cyl('Capture screw',(x,y-.0023,z),.0053,.003,m['nickel'],stage,q,n=6)
    # A narrow shadow under the crimp separates the thin cover from its base.
    vv,ff=mitred([(.138,.011,.169),(.138,.011,.178)])
    k.mesh('Compression seam',vv,ff,m['frame'],stage,bevel=.0013)
    k.box('Cover lap',(.137,-.091,.223),(.005,.021,.080),m['seam'],stage,bevel=.0015)


def junction(k,m,dish):
    # Terminate each supplied tube on its own side of the fork.
    yoke = coat(pieces(dish,'Dish yoke')[0],m['shell'])
    to_head=V((-dish.location.x,-dish.location.y,.033)).normalized()
    centre=V((0,0,-.045))
    length=.407
    yoke.scale.z=length / (-2*yoke.data.vertices[0].co.z)
    yoke.location=centre+to_head*length*.5
    yoke.rotation_quaternion=to_head.to_track_quat('Z','Y')
    k.rod('Yoke socket',centre+.051*to_head,centre+.126*to_head,.030,m['satin'],dish,n=16,r2=.028)
    k.rod('Feed junction',centre+.328*to_head,centre+.414*to_head,.035,m['shell'],dish,n=16)
    k.rod('Ferrule',centre+.344*to_head,centre+.365*to_head,.037,m['nickel'],dish,n=16)


def insulation(k,m,dish,index,a):
    """Folded white insulating wrap. The original coax still runs inside."""
    # The 200 mm exposed span has a slightly flattened lap. Pinch the
    # closing tape into the collars instead of leaving a free edge.
    n=24
    verts,faces=[],[]
    run=[(.078,.023),(.086,.031),(.109,.032),(.121,.029),(.174,.031),
         (.213,.0325),(.254,.035),(.269,.034),(.277,.031)]
    for i,(z,r) in enumerate(run):
        for j in range(n):
            angle=a+j*tau/n
            wrinkle=(.00087*sin(7*angle+3*z)+.00062*sin(10*angle-21*z+index))
            radius=r+wrinkle+(.0012 if j==1 else 0)
            v=len(verts)
            verts.append(at(angle,radius,z+.00081*cos(angle*2+index)))
            if i:
                nxt=i*n+(j+1)%n
                faces.append((v-n,nxt-n,nxt,v))
    shroud=k.mesh('Horn wrap',verts,faces,m['pale'],dish,smooth=True)
    shroud.data.materials.append(m['tape'])
    for f in shroud.data.polygons:
        if f.index%n<=1 or f.index//n==0: f.material_index=1
    # The two darker bindings on the lower pair sit at different heights.
    z=(.105,.119,.099,.108)[index]
    mat=('tape','brown','boot','tape')[index]
    k.cyl('Feed binding',(0,0,z),.0345,.016,m[mat],dish,n=24,r2=.034,bevel=.0014)
    k.rod('Stalk lap',at(a,.030,.104),at(a+.034,.034,.269),.0034,m['slide'],dish,n=8)


def horn(k,m,dish,index):
    """Pale stalk above a dark, shallow conical seat. Stepped end fittings."""
    rec=coat(pieces(dish,'Receiver')[0],m['carbon'])
    cap=coat(pieces(dish,'Horn cap')[0],m['cap'])
    stalk=coat(pieces(dish,'Feed horn')[0],m['pale'])
    cap.scale.z=.033/.023
    cap.location.z=.302
    for ob,radius in ((rec,.0025),(cap,.0018),(stalk,.001)):
        k._bevel(ob,radius)
    k.cyl('Receiver skirt',(0,0,.008),.09,.033,m['rim'],dish,n=32,r2=.07,bevel=.002)
    k.cyl('Receiver lip',(0,0,.031),.073,.012,m['graphite'],dish,n=32,bevel=.001)
    k.cyl('Feed pedestal',(0,0,.049),.043,.036,m['shell'],dish,n=24,r2=.033)
    k.cyl('Insulator',(0,0,.069),.032,.022,m['boot'],dish,n=18)
    k.cyl('Pedestal ring',(0,0,.077),.034,.008,m['rim'],dish,n=20,r2=.028)

    # Pale folded dielectric sleeve. Its closing seam runs up one side.
    a=radians(HORN_SEAMS[index])
    insulation(k,m,dish,index,a)
    k.cyl('Neck ring',(0,0,.278),.034,.009,m['shell'],dish,n=24)
    k.cyl('End gasket',(0,0,.291),.034,.013,m['rim'],dish,n=24)
    # A rolled edge and socket on the cap. The dark core is recessed
    # within the ring. The little crimp always lines up with its own lap.
    lip=('frame','rubbed','cover','frame')[index]
    k.cyl('End shoulder',(0,0,.317),.038,.010,m[lip],dish,n=24,r2=.032)
    k.cyl('End button',(0,0,.322),.026,.006,m['cap'],dish,n=24,r2=.023)
    k.cyl('End socket',(0,0,.325),.017,.003,m['graphite'],dish,n=8)
    k.tube('Cap turn',[at(tau*j/24,.023,.325) for j in range(24)],.0035,m['blued'],dish,cyclic=True)
    k.box('Crimp',at(a,.035,.307),(.008,.025,.028),m['seam'],dish,
          rot=(0,0,a),bevel=.003)
    k.cyl('Feed lug',at(a,.039,.306),.0066,.007,m['nickel'],dish,
          rot=(0,pi/2,a),n=6)


def bowl(m,dish,index):
    """Keep the shared lathe and its naming, crease gently towards the ribs."""
    screen = coat(pieces(dish,'Reflector')[0],m['screen'])
    me=screen.data
    me.attributes.new(name='ARRAY_tension',type='FLOAT',domain='CORNER')
    me.attributes.new(name='ARRAY_burnish',type='FLOAT',domain='CORNER')
    uv=me.uv_layers.new(name='ARRAY_cut')
    tension=me.attributes['ARRAY_tension']
    burnish=me.attributes['ARRAY_burnish']
    # Small variations from one wedge to the next come from the edge fixings.
    rng=random.Random(SEED+31*index)
    pull=[rng.uniform(.91,1.08) for _ in range(RIB_COUNT)]
    sag=[rng.uniform(.00115,.0027) for _ in range(RIB_COUNT)]
    finish=[rng.uniform(.92,1.08)*(.91,1.095,.97,1.035)[index] for _ in range(RIB_COUNT)]
    cut=[radians(WIRE_LAY[index]+rng.uniform(-2,2)+(39 if j==BIAS.get(index) else 0))
         for j in range(RIB_COUNT)]
    n=sum(abs(v.co.z-Z_LIP)<.0001 for v in me.vertices)
    step=n//RIB_COUNT
    if index in BIAS:
        me.materials.append(m['bias'])
    for f in me.polygons:
        j=(f.index%n)//step
        if j==BIAS.get(index):
            f.material_index=1
        for i in f.loop_indices:
            v=me.loops[i].vertex_index
            r=(me.vertices[v].co.xy.length/R)
            t=sin(pi*(v%step)/step)
            tension.data[i].value=pull[j]*(.67+.33*t)*(.51+.49*sin(pi*r))
            burnish.data[i].value=finish[j]*(.84+.16*t+.12*sin(pi*r))
            x,y=me.vertices[v].co.xy
            # Integrate the radial stretch of the 113 mm deep parabola.
            d=1+.052*r*r
            a=cut[j]
            uv.data[i].uv=(d*(x*cos(a)+y*sin(a)),d*(y*cos(a)-x*sin(a)))
    for v in me.vertices:
        j=(v.index%n)//step
        t=sin(pi*(v.index%step)/step)
        r=v.co.xy.length/R
        v.co.z-=sag[j]*t*sin(pi*r)**2
        # Shallow draw towards the seam nearest the rim. All edges remain
        # pinned to their beads, the common focus and mount stay fixed.
        v.co.z+=.0011*t*sin(4*pi*r+j)*sin(pi*r)*r
    me.update()


def ribs(k,m,dish,index):
    """Closed folded webs, tapering into the rim, topped by the shared beads."""
    for rib in pieces(dish,'Parabolic rib'):
        coat(rib,m['graphite'])
        rib.data.bevel_depth=.0045
    vv,ff,rolled=[],[],[]
    rng=random.Random(SEED+37*index)
    inward=-dish.location.normalized()
    for j in range(RIB_COUNT):
        a=tau*j/RIB_COUNT
        near_tube=V(at(a,1,0)).dot(inward)>.99
        # The narrow pressed returns vary slightly with the draw of the die.
        width=rng.uniform(.965,1.04)
        catch=rng.randint(5,11)
        for i in range(RIB_STEPS+1):
            t=i/RIB_STEPS
            r=.064+t*(R-.071)
            h=height(r)
            w=(.0147-.0043*t)*width
            d=(.013 if near_tube else .032)*(1-t)+.010*t
            p=len(vv)
            cross=[(-w*.58,-d+.003),(-w*.36,-d),(w*.36,-d),(w*.58,-d+.003),
                   (w*.58,-.0055),(w,-.0035),(w,.001),(w*.75,.004),
                   (-w*.74,.004),(-w,.0005),(-w,-.0035),(-w*.58,-.0055)]
            nv=len(cross)
            vv.extend((r*cos(a)-x*sin(a),r*sin(a)+x*cos(a),h+z) for x,z in cross)
            if i:
                for v in range(nv):
                    u=p+v
                    b=p+(v+1)%nv
                    if v in (6,8):
                        polished=(v==6 and catch<=i<catch+3) or (v==8 and i>14)
                        rolled.append((len(ff),2 if polished else 1))
                    ff.append((u-nv,b-nv,b,u))
            else:
                ff.append(tuple(reversed(range(p,p+nv))))
        ff.append(tuple(range(p,p+nv)))
    web=k.mesh('Tapered ribs',vv,ff,m['carbon'],dish)
    web.data.materials.append(m['fold'])
    web.data.materials.append(m['seam'])
    for i,mat in rolled: web.data.polygons[i].material_index=mat


def tension_tabs(k,m,dish,index):
    # Trap the bead ends beneath the rolled lip. Stamp the two ears as part
    # of the same clip. One mesh for the whole course of small fittings.
    vv,ff=[],[]
    rng=random.Random(SEED+91*index)
    # The backs of the little folded shoulders meet the light only at a
    # few roll angles. Most of the dark lacquer stays on the keeper.
    polished=((2,7),(4,),(3,6),(1,5))[index]
    for j in range(RIB_COUNT):
        a=j*tau/RIB_COUNT
        p=len(vv)
        r=R-.031
        w=rng.uniform(.0125,.0155)
        start=rng.uniform(-.014,-.007)
        path=[(start,-.007),(-.003,-w),(.02,-w),(.02,w),(-.003,w),(start,.007)]
        for dz in (.002,.009):
            for x,y in path:
                kick=.004 if dz>.007 and x<0 and j in polished else 0.
                vv.append(((r+x)*cos(a)-y*sin(a),(r+x)*sin(a)+y*cos(a),height(r+x)+dz+kick))
        ff.append(tuple(reversed(range(p,p+6))))
        ff.append(tuple(range(p+6,p+12)))
        ff.extend((p+i,p+(i+1)%6,p+6+(i+1)%6,p+6+i) for i in range(6))
    ears=k.mesh('Rim keepers',vv,ff,m['graphite'],dish,bevel=.0013)
    ears.data.materials.append(m['blued'])
    ears.data.materials.append(m['rubbed'])
    ears.data.materials.append(m['lip'])
    for f in ears.data.polygons:
        j,d=divmod(f.index,8)
        if d==1:
            f.material_index=2 if j in polished else 1
        elif d==7 and j in polished:
            f.material_index=3


def rim(k,m,dish,index):
    bead = coat(pieces(dish,'Wire rim')[0],m['rim'])
    bead.scale = (.979,.979,.824)
    bead.location.z=Z_LIP-.118*.824-.003
    # A formed channel. The web is 790 mm across. The lap sits on a flat
    # drawn across the circular die. Shallow bends in the hem break up the glint.
    seam = radians(SPLICES[index])
    rng = random.Random(SEED+index)
    phase=rng.uniform(.21,6.1)
    flat=radians(6.1+.32*index)
    section = [(-.016,-.016),(-.003,-.016),(0,-.010),(0,.002),
               (-.0052,.0076),(-.015,.0065),(-.020,.002),(-.020,-.010)]
    # Binding the channel loads the two spans either side of the splice.
    # Give each a little set in the metal and a rubbed strip at the turn.
    bends=((rng.uniform(.68,1.48),rng.uniform(.14,.27)),
           (rng.uniform(3.8,5.7),rng.uniform(.21,.37)))
    vv,ff,high=[],[],[]
    ns=len(section)
    for i in range(RIM_STEPS):
        a=seam+tau*i/RIM_STEPS
        da=tau*min(i,RIM_STEPS-i)/RIM_STEPS
        r=R*cos(flat)/cos(da) if da<flat else R
        draw=sum(max(0,1-((a-seam-u)/w)**2)**2 for u,w in bends)
        r-=.00165*draw
        z=Z_LIP+.00076*sin(a*5+phase)+.00048*sin(19*a+phase)-.00135*draw
        lip=.0012*sin(7*a-phase)+.0004*sin(23*a+phase)+.0011*draw
        high.append(draw)
        vv.extend(at(a,r+x,z+y+(lip if j==4 else 0)) for j,(x,y) in enumerate(section))
        for j in range(ns):
            p=i*ns+j; q=i*ns+(j+1)%ns
            ff.append((p,(p+ns)%(RIM_STEPS*ns),(q+ns)%(RIM_STEPS*ns),q))
    edge=k.mesh('Bound rim',vv,ff,m['rim'],dish,smooth=True)
    for key in ('lip','blued','rubbed','fold'):
        edge.data.materials.append(m[key])
    for f in edge.data.polygons:
        i,j=divmod(f.index,ns)
        a=tau*i/RIM_STEPS+phase
        if j==3:
            f.material_index=1 if sin(4*a)+.72*cos(9*a)>-.2 else 3
        elif j==4 and high[i]>.05:
            f.material_index=3 if high[i]>.54 else 2
        elif j==5:
            f.material_index=4 if cos(a*3+index)<.5 else 2
    # The lap wraps the flat on the die. Alternate the handedness of the
    # closing fold. Keep the metal set in from the shared outside diameter.
    rot=(0,0,seam)
    w=(.049,.058,.047,.056)[index]
    r=R-.0115
    metal=('seam','frame','lip','shell')[index]
    k.box('Lap',at(seam,r,Z_LIP-.003),(.022,w,.029),m[metal],dish,rot=rot,bevel=.003)
    end=seam+SIDES[index%2]*(w/2-.004)/r
    k.box('Hem fold',at(end,r-.001,Z_LIP-.003),(.024,.009,.033),m['graphite'],dish,rot=rot,bevel=.0018)
    k.cyl('Draw rivet',at(seam,r,Z_LIP+.012),.006,.005,m['nickel'],dish,n=8)
    k.box('Fold tab',at(end,r-.011,Z_LIP+.011),(.022,.017,.004),m['rubbed'],dish,
          rot=(0,.21,seam),bevel=.001)


def build():
    k = shared._Kit('ARRAY_HGA')
    k.collection = base.collection('ARRAY')
    m = finishes(k)
    arm, head = csm('HGA'), csm('DishHead')
    hinge(k,m,arm)
    boom(k,m,arm)
    sleeve(k,m,arm)
    spindle,stage = gimbal(k,m,head)
    flex = feeds(k,m,arm,head,spindle)
    tracking(spindle,stage,flex)
    central_feed(k,m,stage)
    for i in range(DISH_COUNT):
        dish=csm('Dish %d'%(i+1))
        junction(k,m,dish)
        horn(k,m,dish,i)
        bowl(m,dish,i)
        ribs(k,m,dish,i)
        tension_tabs(k,m,dish,i)
        rim(k,m,dish,i)
