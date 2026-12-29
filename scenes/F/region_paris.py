"""Paris / Kitt Peak infrared station. F-WTSS, looking aft.

Geometry is in metres from x=base.IR. In head coordinates +X runs
along the trunnions towards screen left, +Y faces the lens and +Z
points up. Pitch carries the silver, journals and sector together.
The cell centre is one JOURNAL_DEPTH out along its moving normal.

For a new camera first check S2 frames 1, 43 and 84. Change the
TRIM knots in F time if necessary. Keep (155, 0, 0) for the lead eye.
The shared roof is the only source of the glass image. Keep the
front polygon of First surface optically flat and clear of the clips.

Build the rigid head around mount_axes(), the bench in frame() and
table(), the vessel in dewar(). The hose transition uses relative
shape keys. consolidate() groups fiddly hardware as the last step.
"""
import bisect
import math
from math import pi, tau, radians, cos, sin, atan2
import random
import bpy
from mathutils import Vector as V, Matrix
import base, shared

SEED = 376
N_CLIPS = 3
N_LEADS = 5
HOSE_SIDES, HOSE_DIVS, HOSE_PITCH = 42, 13, .01035
SIDE = (-1,1)
STATIONS = (-.295, .473)  # bench outriggers, offsets from IR
RAIL_LINES = (-.334, .259)
BEARINGS = (-.162, .338)
N_TEETH, N_RACK = 24, 77
N_FLUTES, N_VERNIER, N_VENTS = 72, 17, 8
N_SOLDER, N_BAND_SLOTS, N_WHEEL_SPOKES = 414, 14, 3
N_WINDOWS = 14  # two solid positions at the pivots
N_LID_BOLTS, N_DRAWERS, N_RIM_SCREWS = 8, 3, 6
FINGERHOLDS=(.978,2.22)
N_BLANK = 224
N_SHELL, N_BRAZE = 192, 169
# Small, tapered scuffs near the outlet and just under the spanner flats.
# Each tuple gives start angle, turn, height, rise and half width.
TOOL_MARKS = ((.873,.189,.550,.0037,.000211),
              (.902,.254,.548,.0046,.000132),
              (.984,.078,.5488,.0012,.000152),
              (1.632,-.224,.616,-.0029,.00018),
              (1.545,-.207,.614,-.0028,.00014),
              (1.414,-.054,.610,-.0008,.000127))
BANDS = (.216, .478)
CLIP_TRIM = (.015,-.021,-.054)
WIRE_RADIUS = (.0037,.0032,.00344,.0035,.00355)
WIRE_FINISH = ('loom','wire','wire','testlead','wire')
LACING = (11,24,35,44,57)
ORIGIN = V((base.IR, 0, 0))
CENTER = V(base.MIRROR) - ORIGIN
NORMAL = V(base.MIRROR_N)
R = base.MIRROR_R
VESSEL = V(base.VESSEL) - ORIGIN
OUTLET = V((.109,.022,.555-VESSEL.z))
OUTLET_AXIS = V((.684,.131,.715)).normalized()
# Radius and absolute height, including both returns of the rolled shoulder.
# The braze at the base of the oblique outlet is fitted to the same profile.
SHELL = ((.116,.124),(.12,.128),(.121,.145),(.128,.150),(.131,.158),
         (.131,.204),(.133,.208),(.133,.497),(.135,.502),(.135,.518),
         (.1343,.521),(.1335,.5228),(.1328,.5246),(.1325,.5258),
         (.1315,.5276),(.1298,.5295),(.1284,.5311),(.1278,.5322),
         (.1272,.5341),(.1261,.5363),(.1246,.5385),(.122,.5427),
         (.119,.5467),(.1159,.5502),(.1081,.5577),(.0986,.5659),
         (.0873,.5747),(.0788,.5811),(.0732,.5858),(.0688,.5901),
         (.0656,.594),(.0622,.5991),(.0597,.6035),(.0568,.6087),
         (.0537,.6139),(.0517,.6174),(.05,.6205),(.048,.6241),
         (.0473,.6268),(.047,.6299),(.047,.6353),(.0475,.6366),
         (.0488,.6375),(.051,.6381),(.0527,.6391),(.0537,.6407),
         (.054,.6422),(.054,.6448),(.053,.646),(.034,.646))
SHELL_Z = tuple(z-VESSEL.z for r,z in SHELL)
Z = V((0,0,1))
X = V((1,0,0))
Y = V((0,1,0))
ZERO = (0,0,0)
TILT = -math.acos(NORMAL.z)
AZ = atan2(-NORMAL.x, NORMAL.y)
JOURNAL_DEPTH = .039
PIVOT = V((0, JOURNAL_DEPTH*sin(TILT), CENTER.z-JOURNAL_DEPTH*cos(TILT)))
# Frame, fore-aft travel in mm. Hold close to the reference eye at F155.
TRAVEL = ((0,-4),(55,-8),(97,-11),(112,-10.6),(129,-7.7),(144,-3),
          (155,0),(164,1.6),(175,5.4),(191,9.8),(203,10.6),(218,10.3),
          (277,7),(346,4),(411,-3),(512,-9),(666,2),(740,8),(850,4))
# Local pitch & azimuth corrections in degrees, never continuous motor scan.
TRIM = ((0,-.3,.46), (83,-1.72,.85), (103,-1.456,1.21),
        (114,-1.262,1.055), (123,-.936,.897), (133,-.221,.525),
        # The gyro crosses and checks once on acquisition. It passes the
        # boresight on F155, quite independently of the moving table.
        (137,-.043,.341), (143,-.313,.153), (148,-.222,.081),
        (151,-.197,.064), (155,0,0), (159,.288,-.056), (164,.553,-.073),
        (170,1.075,.023), (179,1.978,.412), (182,2.083,.563),
        (188,1.681,.753), (191,1.635,.783), (196,1.373,.764),
        (200,1.449,.712), (208,1.481,.482),
        (221,1.13,-.17), (287,.42,-.13),
        (410,-.41,.51), (518,-.84,.78), (666,-.13,.24),
        (822,.7,-.25), (850,.83,-.29))
TAG = "PARIS_"


class Surface:
    """Object-space patina in real units, attached to the moving part."""
    def __init__(self,mat):
        self.mat=mat
        self.tree=mat.node_tree
        self.bs=self.tree.nodes['Principled BSDF']
        self.color=tuple(self.bs.inputs['Base Color'].default_value)
        self.rough=self.bs.inputs['Roughness'].default_value
        self.y=620
        self.coords=self.node('TexCoord',-1800).outputs['Object']

    def node(self,kind,x):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.location=(x,self.y)
        self.y-=120
        return n

    def feed(self,sock,value):
        if isinstance(value,(tuple,list,float,int)): sock.default_value=value
        else: self.tree.links.new(value,sock)

    def set(self,name,value):
        self.feed(self.bs.inputs[name],value)

    def noise(self,scale,depth=2.5,coords=None):
        if coords is None: coords=self.coords
        if isinstance(scale,tuple):
            n=self.node('VectorMath',-1560)
            n.operation='MULTIPLY'
            self.feed(n.inputs[0],coords)
            n.inputs[1].default_value=scale
            coords=n.outputs[0]
            scale=1.
        n=self.node('TexNoise',-1310)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=depth
        n.inputs['Roughness'].default_value=.61
        self.feed(n.inputs['Vector'],coords)
        return n.outputs['Fac']

    def math(self,op,a,b=None):
        n=self.node('Math',-970)
        n.operation=op
        self.feed(n.inputs[0],a)
        if b is not None: self.feed(n.inputs[1],b)
        return n.outputs[0]

    def distance(self,pos=ZERO):
        n=self.node('VectorMath',-1480)
        n.operation='DISTANCE'
        self.feed(n.inputs[0],self.coords)
        self.feed(n.inputs[1],pos)
        return n.outputs['Value']

    def remap(self,fac,lo,hi,i=.27,j=.73):
        n=self.node('MapRange',-713)
        n.clamp=True
        for k,val in enumerate((fac,i,j,lo,hi)): self.feed(n.inputs[k],val)
        return n.outputs[0]

    def mix(self,fac,a,b):
        n=self.node('MixRGB',-450)
        for k,val in enumerate((fac,a,b)): self.feed(n.inputs[k],val)
        return n.outputs[0]

    def tint(self,factors):
        if isinstance(factors,(float,int)): factors=(factors,)*3
        return tuple(self.color[i]*f for i,f in enumerate(factors))+(1,)

    def bump(self,height,depth):
        n=self.node('Bump',-405)
        n.inputs['Strength'].default_value=.48
        n.inputs['Distance'].default_value=depth
        self.feed(n.inputs['Height'],height)
        self.set('Normal',n.outputs[0])


def worn_finish(mat,tone=.14,spread=.11,brush=False,paint=False,contacts=(),
                handling=None):
    s=Surface(mat)
    broad=s.noise(22 if paint else 42,4)
    pore=s.noise((12,12,1710) if brush else 790,2)
    value=s.math('ADD',s.math('MULTIPLY',.72,broad),s.math('MULTIPLY',.28,pore))
    low=s.tint((1-tone,1-1.12*tone,1-1.24*tone))
    high=s.tint(1+tone*.63)
    colour=s.mix(s.remap(value,0,1,.29,.69),low,high)
    grime=s.math('ADD',s.math('MULTIPLY',.52,pore),s.math('MULTIPLY',.48,broad))
    roughness=s.remap(grime,s.rough+spread,s.rough-spread,.29,.71)
    if contacts:
        # Residue of the oiled rag around actual fastener positions. Use
        # the object coordinates of one casting, never a repeating mask.
        distance=s.distance(contacts[0])
        for site in contacts[1:]:
            distance=s.math('MINIMUM',distance,s.distance(site))
        mottling=s.noise(134,4)
        reach=s.math('ADD',distance,s.math('MULTIPLY',.008,mottling))
        strength=s.math('MULTIPLY',s.remap(reach,.94,0,.0091,.021 if paint else .017),
            s.remap(mottling,.19,.91,.313,.667))
        colour=s.mix(strength,colour,s.tint((.253,.19,.131)))
        roughness=s.math('SUBTRACT',roughness,s.math('MULTIPLY',strength,.155))
    if handling is not None:
        # Yellowed areas of the two-part coating. Thinner and glossy on
        # the chamfer, with the odd grey print where the casting is held.
        dirt=s.noise((118,112,76),3.3)
        lean=s.remap(s.noise(32,4),0,.39,.327,.679)
        colour=s.mix(lean,colour,s.tint((.94,.748,.481)))
        patch=s.distance(handling)
        shadow=s.math('ADD',patch,s.math('MULTIPLY',.022,dirt))
        dirty=s.math('MULTIPLY',s.remap(shadow,1,0,.018,.062),
                     s.remap(dirt,.05,.62,.27,.765))
        colour=s.mix(dirty,colour,s.tint((.223,.209,.198)))
        roughness=s.math('ADD',roughness,s.math('MULTIPLY',dirty,.25))
    s.set('Base Color',colour)
    s.set('Roughness',roughness)
    s.bump(pore,.000126 if paint else .000065 if brush else .000052)
    if paint:
        s.set('Coat Weight',.16)
        s.set('Coat Roughness',.26)


def silver_finish(mat):
    """One plane with true silver in the active field. Minute traces of
    polishing compound cling to the outside and to the toes of the clips.
    No normal map, film layer or distortion on the reflective polygon."""
    s=Surface(mat)
    radius=s.distance()
    fine=s.noise(578,1.7)
    broke=s.noise(77,4.0)
    # A curved stroke of the polishing cloth stops short of each spring.
    # Use the actual local coordinates so the residue stays on the flat.
    contact=None
    for k in range(N_CLIPS):
        a=pi*(.164+k/N_CLIPS*2)+CLIP_TRIM[k]
        dist=s.distance((.173*cos(a),.173*sin(a),0))
        contact=dist if contact is None else s.math('MINIMUM',dist,contact)
    heel=s.remap(contact,1,0,.009,.031)
    outer=s.remap(radius,.07,1,.053,.154)
    rough_edge=s.math('ADD',radius,s.math('MULTIPLY',.0034,broke))
    edge=s.remap(rough_edge,0,1,.1648,.1679)
    spot=s.remap(fine,0,.39,.706,.814)
    def trace(origin,lo,hi,scale):
        w=s.node('TexNoise',-1170)
        w.noise_dimensions='1D'
        w.inputs['Scale'].default_value=scale
        w.inputs['Detail'].default_value=2.1
        q=s.distance(origin)
        s.feed(w.inputs['W'],s.math('ADD',q,s.math('MULTIPLY',.00068,broke)))
        stroke=s.remap(w.outputs['Fac'],0,1,.46,.78)
        fade=s.remap(s.math('ABSOLUTE',s.math('SUBTRACT',q,(lo+hi)*.5)),1,0,
                     (hi-lo)*.085,(hi-lo)*.5)
        return s.math('MULTIPLY',fade,stroke)
    sweep=s.math('ADD',trace((.042,-.068,0),.072,.126,866),
                       trace((-.093,.063,0),.056,.103,543))
    veil=s.remap(broke,.006,.113,.341,.74)
    wipe=s.math('MULTIPLY',s.math('MULTIPLY',sweep,outer),veil)
    wipe=s.math('MULTIPLY',wipe,s.remap(s.noise(24,2),.026,1,.385,.594))
    deposit=s.math('MULTIPLY',s.math('ADD',edge,heel),
                   s.math('ADD',s.math('MULTIPLY',.90,veil),spot))
    freckles=s.math('MULTIPLY',s.remap(radius,.072,.267,.097,.142),spot)
    dust=s.math('ADD',wipe,s.math('ADD',deposit,freckles))

    # Two broader overlapping passes of the chamois. Vary reflectivity only.
    # The roof and its screws move across this field as the gyro follows them.
    def mul(a,b): return s.math('MULTIPLY',a,b)
    def add(a,b): return s.math('ADD',a,b)
    wipe1=trace((.142,-.118,0),.159,.240,505)
    wipe2=trace((-.141,.091,0),.161,.194,791)
    streaks=mul(add(wipe1,wipe2),s.remap(broke,.001,.029,.343,.692))
    film=s.remap(s.noise(10.2,2.1),.002,.334,.30,.739)
    shade=s.mix(add(film,mul(7.9,streaks)),s.color,s.tint((.31,.30,.255)))
    # The rag missed a little crescent at the end of a pass. Keep its
    # polish parallel to the stroke and break it into separate flecks.
    crescent=mul(trace((.042,.055,0),.101,.132,658),
                 s.remap(s.distance((.108,-.045,0)),1.,0,.009,.052))
    smear=mul(crescent,s.remap(broke,.007,.115,.38,.682))
    dust=add(dust,smear)
    # A partial thumb drag at the shoulder, just above the empty socket.
    # The pad grazed the silver as the rim went back on. Broken ridges
    # only at the edge, outside the working field of the flat.
    contact=add(s.distance((.057,.155,0)),mul(.0053,broke))
    touch=s.remap(contact,1,0,.005,.014)
    drag=trace((.054,.168,0),.002,.028,1190)
    sweat=mul(s.remap(s.noise(331,3),.009,.234,.35,.695),add(.26,mul(.9,drag)))
    dust=add(dust,mul(touch,sweat))
    # Spots on the first surface, not on the roof or in the air. Subtle
    # in silhouette against the panes, pale where the plate goes black.
    grains=s.node('TexVoronoi',-1270)
    grains.voronoi_dimensions='2D'
    grains.inputs['Scale'].default_value=76
    s.feed(grains.inputs['Vector'],s.coords)
    spread=add(grains.outputs['Distance'],mul(.049,fine))
    field=s.remap(broke,.0,.581,.417,.671)
    grit=s.remap(grains.outputs['Color'],.51,1.44,.281,.749)
    pin=mul(s.remap(spread,1,0,.013,.069),mul(field,grit))
    fringe=mul(edge,s.remap(fine,.061,.451))
    surface=add(dust,add(pin,add(streaks,fringe)))
    s.set('Base Color',s.mix(add(mul(3.78,pin),add(mul(1.1,fringe),mul(.19,heel))),
                             shade,shared._linear('#484236')))
    s.set('Metallic',s.math('MAXIMUM',.064,s.math('SUBTRACT',.9985,surface)))
    s.set('Roughness',add(.016,mul(surface,.291)))


def cell_wall(mat,lip=False):
    """Two oily grip sites, broken circumferential turning marks and spots
    of hand polish. Both turnings use the centre of the flat as origin."""
    s=Surface(mat)
    def mul(a,b): return s.math('MULTIPLY',a,b)
    def add(a,b): return s.math('ADD',a,b)
    sites=[s.distance((.178*cos(a),.178*sin(a),-.0125)) for a in FINGERHOLDS]
    rag=s.noise(175,3.0)
    smear=s.noise((33,36,104),3.5)
    reach=add(s.math('MINIMUM',*sites),add(mul(.012,rag),mul(.019,smear)))
    grip=s.remap(reach,1.,0.,.021,.053)
    broad=s.noise(47,3.5)
    # Hairline tool marks on the front face follow its radius. Those on
    # the barrel follow its axis. Break both up where the rag passed.
    if lip:
        brush=s.node('TexNoise',-1170)
        brush.noise_dimensions='1D'
        brush.inputs['Scale'].default_value=1914.
        brush.inputs['Detail'].default_value=2.2
        s.feed(brush.inputs['W'],add(s.distance(),mul(.00038,broad)))
        brush=brush.outputs['Fac']
    else:
        brush=s.noise((17,17,1520),2.0)
    satin=add(mul(.58,broad),mul(.42,brush))
    plain=s.mix(s.remap(satin,0,1,.34,.69),s.tint((.68,.62,.59)),s.tint(1.35))
    oily=mul(grip,s.remap(smear,.15,.98,.355,.63))
    cut=mul(grip,s.remap(rag,.16,.99,.402,.73))
    contact=s.mix(cut,plain,shared._linear('#CDCAB7' if lip else '#9B9F9E'))
    s.set('Base Color',s.mix(oily,contact,shared._linear('#65564B' if lip else '#514337')))
    rough=s.remap(satin,s.rough+.136,s.rough-.104,.31,.68)
    s.set('Roughness',s.math('MAXIMUM',.104,add(rough,add(mul(-.146,cut),mul(.16,oily)))))
    s.bump(add(brush,mul(.5,rag)),.000099)


def spun_copper(mat):
    s=Surface(mat)
    stain=s.noise((15,15,11),3.8)
    cloud=s.remap(stain,0,1,.29,.72)
    clean=s.mix(cloud,shared._linear('#BB602F'),shared._linear('#EDAC66'))
    # Cooled flux near the join, interleaved with old fingerprint-sized patches.
    n=s.node('SeparateXYZ',-1500)
    s.feed(n.inputs[0],s.coords)
    z=n.outputs['Z']
    offset=s.math('ADD',z,s.math('MULTIPLY',s.noise(81,3),.019))
    band=s.remap(s.math('ABSOLUTE',s.math('SUBTRACT',offset,.2055)),
                 .77,0,.0022,.017)
    # Distinct traces left by the torch and then by cleaning the joint.
    # The heated annulus breaks up away from the edge of the fitting.
    reach=s.math('ADD',s.distance(tuple(OUTLET)),s.math('MULTIPLY',.007,s.noise(107,3.5)))
    heat=s.remap(reach,.87,0,.042,.055)
    band=s.math('MAXIMUM',band,heat)
    burn=s.mix(band,clean,shared._linear('#793A2A'))
    # Heat-affected copper at the brazed nipple and a narrow run of
    # pickling stain just shy of the wiped solder. Keep the neck clean.
    flow=s.noise((83,91,32),4)
    flux=s.math('MULTIPLY',s.remap(flow,.015,.77,.343,.681),
                 s.math('MAXIMUM',s.remap(reach,1,0,.04,.068),
                 s.remap(s.math('ABSOLUTE',s.math('SUBTRACT',offset,.201)),1,0,.002,.012)))
    burn=s.mix(flux,burn,shared._linear('#563528'))
    # Widely spaced turns still visible in the rolled-out shoulder.
    chatter=s.noise((5.7,7.3,372),2)
    strokes=s.remap(chatter,0,.33,.51,.78)
    s.set('Base Color',s.mix(strokes,burn,shared._linear('#E4A757')))
    # Oxide dulls the sheet between the polished turns. The neck and
    # straight walls keep the longer, more specular light of the original.
    shoulder=s.math('MULTIPLY',s.remap(z,0,1,.19,.202),s.remap(z,1,0,.282,.298))
    oxide=s.math('MULTIPLY',shoulder,s.remap(chatter,.171,.077,.32,.69))
    s.set('Metallic',s.math('SUBTRACT',.764,oxide))
    brush=s.noise((16,16,1950),2)
    rough=s.math('ADD',s.remap(brush,.066,-.067),s.remap(stain,.386,.211))
    s.set('Roughness',s.math('ADD',rough,s.math('MULTIPLY',band,.109)))
    tangent=s.node('Tangent',-710)
    tangent.direction_type='RADIAL'
    tangent.axis='Z'
    s.set('Tangent',tangent.outputs[0])
    s.set('Anisotropic',.52)
    # Subtle variation in the local normal of the spun sheet.
    wave=s.noise((71,71,13),3)
    rolled=s.math('ADD',wave,s.math('MULTIPLY',chatter,.314))
    s.bump(s.math('ADD',rolled,s.math('MULTIPLY',brush,.118)),.00071)


def nut_finish(mat):
    """The spanner has polished the edges of the flats but dulled their
    centres. Distance from the spindle distinguishes the six corners."""
    s=Surface(mat)
    grain=s.noise((81,97,1511),2)
    scuff=s.noise((173,112,96),4)
    high=s.remap(s.distance(),.03,1.,.0198,.0227)
    dull=s.mix(s.remap(scuff,.02,.94,.29,.74),s.tint(.59),s.tint(1.23))
    layer=s.mix(high,dull,shared._linear('#D7AF77'))
    s.set('Base Color',layer)
    filth=s.math('ADD',s.remap(grain,-.071,.096),s.remap(scuff,.058,-.039))
    s.set('Roughness',s.math('ADD',s.remap(high,.437,.291,0,1),filth))
    s.bump(s.math('ADD',scuff,s.math('MULTIPLY',grain,.371)),.000198)


def oxidised_joint(mat):
    """Three salt blooms spreading over the shoulder of the cap union."""
    s=Surface(mat)
    grain=s.noise(1463,2.8)
    bloom=s.noise(591,3.8)
    ring=s.noise((38,51,850),2.8)
    radius=None
    for theta,z,r in ((3.646,.0086,.00197),(3.832,.0109,.00106),(3.926,.0063,.00127)):
        bore=.018+max(0.,(.008-z)/3.)
        d=s.distance((bore*cos(theta),bore*sin(theta),z))
        d=s.math('DIVIDE',d,r)
        radius=d if radius is None else s.math('MINIMUM',d,radius)
    ragged=s.math('ADD',radius,s.remap(bloom,-.58,.51,.31,.68))
    dark=s.remap(ragged,1,0,.75,2.76)
    green=s.remap(ragged,1,0,.38,1.23)
    crust=s.mix(s.remap(grain,0,1,.37,.68),shared._linear('#3B6756'),
                shared._linear('#94BA9A'))
    patina=s.mix(s.remap(ring,0,1),s.tint(.76),s.tint(1.2))
    under=s.mix(dark,patina,shared._linear('#473C29'))
    s.set('Base Color',s.mix(green,under,crust))
    s.set('Metallic',s.remap(dark,.78,.19,0,1))
    s.set('Roughness',s.math('ADD',s.remap(ring,.419,.304),s.math('MULTIPLY',dark,.292)))
    s.bump(s.math('ADD',ring,s.math('MULTIPLY',green,grain)),.000245)


def grip_finish(mat):
    """Small breaks in the blackening where fingers slide over high spots."""
    s=Surface(mat)
    v=s.node('VectorMath',-1430)
    v.operation='MULTIPLY'
    s.feed(v.inputs[0],s.coords)
    s.feed(v.inputs[1],(1,1,0))
    v2=s.node('VectorMath',-1210)
    v2.operation='LENGTH'
    s.feed(v2.inputs[0],v.outputs[0])
    tips=s.remap(v2.outputs['Value'],0,1,.0627,.06329)
    hands=s.math('MINIMUM',s.distance((.033,.053,.105)),s.distance((-.018,.06,.094)))
    pressure=s.remap(hands,.85,.045,.008,.039)
    grit=s.noise((467,432,247),3.9)
    tool=s.noise((35,39,1650),2.1)
    wear=s.math('MULTIPLY',tips,s.math('MULTIPLY',pressure,s.remap(grit,.03,.78,.53,.71)))
    coat=s.mix(s.remap(tool,0,1),s.tint(.67),s.tint(1.32))
    s.set('Base Color',s.mix(wear,coat,shared._linear('#ABA18B')))
    s.set('Roughness',s.math('SUBTRACT',s.remap(grit,.439,.229),s.math('MULTIPLY',wear,.114)))
    s.bump(s.math('ADD',tool,s.math('MULTIPLY',grit,.62)),.000077)


def coated_bellows(mat):
    """A lightly soiled, cream-coated flexible duct. Use the coordinates
    of the unstretched jacket, including for the darkening at the roots."""
    s=Surface(mat)
    pt=s.node('Attribute',-1700)
    pt.attribute_name=TAG+'As laid'
    fold=s.node('Attribute',-1700)
    fold.attribute_name=TAG+'Gather'
    s.coords=pt.outputs['Vector']
    grain=s.noise(957,2.2)
    aging=s.remap(s.noise(35,4),0,.54,.31,.73)
    seam=s.node('Attribute',-1700)
    seam.attribute_name=TAG+'Split'
    line=s.remap(s.math('ABSOLUTE',seam.outputs['Fac']),1,0,.002,.016)
    brass_transfer=s.math('ADD',aging,fold.outputs['Fac'])
    colour=s.mix(brass_transfer,shared._linear('#ECE9E0'),shared._linear('#ADA184'))
    # Rubber takes a small set at the grip, and rubbed chalk stays in the
    # mould line. The mould line, crease and oxidation all follow the flex.
    drag=s.remap(s.distance((.388,.028,.66)),1,0,.019,.070)
    trap=s.math('MULTIPLY',drag,s.remap(s.noise(123,3.7),0,.45,.491,.69))
    split=s.math('MULTIPLY',line,s.remap(grain,.06,.47))
    s.set('Base Color',s.mix(s.math('ADD',trap,split),colour,shared._linear('#827B6A')))
    s.set('Roughness',s.math('ADD',s.remap(grain,.326,.54),
                                 s.math('MULTIPLY',fold.outputs['Fac'],.18)))
    s.bump(s.math('ADD',grain,s.math('MULTIPLY',line,1.74)),.000178)


def scale_enamel(mat):
    """A napped patch at the middle of the arc where the indicator fouled
    the lacquer before it was shimmed up. Radial polish, asymmetric wear."""
    s=Surface(mat)
    hand=s.distance((.0023,.063,.011))
    tooth=s.noise((122,115,415),3.5)
    wear=s.math('MULTIPLY',s.remap(hand,1,0,.003,.021),
                s.remap(tooth,.09,.78,.33,.75))
    spin=s.noise((32,25,1237),2.)
    var=s.mix(s.remap(spin,0,1),s.tint(.76),s.tint(1.27))
    s.set('Base Color',s.mix(wear,var,shared._linear('#998F79')))
    s.set('Roughness',s.math('SUBTRACT',s.remap(tooth,.429,.235),s.math('MULTIPLY',.086,wear)))
    s.bump(spin,.000083)


def cuff_finish(mat):
    """At both ends the clamp squeezes a softer unreinforced sleeve."""
    s=Surface(mat)
    n=s.node('SeparateXYZ',-1500)
    s.feed(n.inputs[0],s.coords)
    z=n.outputs['Z']
    grain=s.noise(814,2.4)
    stain=s.noise(72,3.5)
    band=s.math('ABSOLUTE',s.math('SUBTRACT',z,.0177))
    squeeze=s.remap(band,1,0,.0052,.011)
    transfer=s.remap(z,.66,0,-.005,.0032)
    stain=s.math('MULTIPLY',s.remap(stain,.18,.81,.29,.70),
                 s.math('MAXIMUM',squeeze,transfer))
    body=s.mix(s.remap(grain,0,1),s.tint(.94),s.tint(1.08))
    # Dark impression of the band's old position. Runs out on the heel.
    old=s.math('ADD',z,s.math('MULTIPLY',.087,n.outputs['X']))
    scar=s.remap(s.math('ABSOLUTE',s.math('SUBTRACT',old,.0289)),1,0,.00021,.0028)
    stain=s.math('ADD',stain,s.math('MULTIPLY',scar,s.remap(grain,.19,.63)))
    s.set('Base Color',s.mix(stain,body,shared._linear('#7D6C51')))
    s.set('Roughness',s.math('SUBTRACT',s.remap(grain,.365,.554),
                            s.math('MULTIPLY',squeeze,.14)))
    s.bump(s.math('SUBTRACT',grain,s.math('MULTIPLY',scar,1.78)),.000186)


def finishes():
    m={}
    def mat(k, hx, metal=0., rough=.4):
        m[k] = base._mat(TAG+k, hx, metal, rough)
    mat('inlay','#BFB9A5',.02,.57)
    mat('residue','#9F9B85',.11,.58)
    mat('scale','#545E5D',.53,.32)
    scale_enamel(m['scale'])
    mat('cloth tape','#C0B18A',.02,.71)
    mat('blue pencil','#515567',.06,.55)
    mat('stamp','#6D6A5D',.16,.48)
    for k in ('inlay','residue','cloth tape','stamp'):
        worn_finish(m[k],.22,.14)
    mat('silver', '#F3F4F2', 1., .016)
    mat('burnish','#E0E5E6',.965,.121)
    mat('ground', '#A7B4AD', .45,.26)
    mat('ivory','#CFC8B0',.1,.38)
    mat('cream','#DAD8C9',.13,.33)
    mat('warm','#CAB796',.17,.32)
    mat('barrel','#2A2E2C',.56,.31)
    mat('blackening','#2B2D2B',.61,.32)
    grip_finish(m['blackening'])
    mat('housing','#626967',.57,.32)
    mat('turned','#697070',.68,.30)
    mat('bezel','#A8A89B',.80,.251)
    cell_wall(m['turned'])
    cell_wall(m['bezel'],True)
    mat('shellac','#9D3924',.16,.355)
    mat('lacquer','#DFBB78',.18,.341)
    mat('bronze','#B6925E',.74,.322)
    worn_finish(m['bronze'],.38,.145,contacts=((.00045,.01035,.00081),(.00045,-.01035,.00081)))
    mat('edge','#B9B7A8',.88,.235)
    mat('brass','#D4AB6E',.78,.27)
    mat('union brass','#B98A48',.777,.363)
    nut_finish(m['union brass'])
    mat('spring','#B3B8B2',.643,.31)
    worn_finish(m['spring'],.24,.112,contacts=((.00045,.01035,.00081),(.00045,-.01035,.00081)))
    mat('armour','#898C86',.85,.28)
    mat('tarnish','#765441',.74,.46)
    mat('copper','#D58044',.76,.25)
    mat('gold','#E69C54',.83,.25)
    mat('conduit','#DDD8C6',.015,.46)
    mat('sleeve','#DAD5C6',.04,.47)
    mat('wire','#343735',.08,.42)
    mat('pencil','#5D554B',.21,.49)
    mat('oxide','#76503C',.73,.41)
    oxidised_joint(m['oxide'])
    mat('oldgrease','#312E27',.42,.29)
    mat('grease','#514135',.435,.235)
    worn_finish(m['grease'],.42,.155,brush=True)
    mat('braid','#565045',.33,.486)
    worn_finish(m['braid'],.32,.118)
    mat('oxide primer','#79614B',.14,.49)
    mat('galvanised','#A3A596',.71,.295)
    worn_finish(m['galvanised'],.276,.117)
    mat('solder','#8D867C',.66,.45)
    mat('seam','#B4AA92',.61,.432)
    mat('braze','#E3B772',.59,.327)
    worn_finish(m['braze'],.32,.152)
    mat('pliable','#D8D2BA',.02,.44)
    cuff_finish(m['pliable'])
    mat('index','#AA3A23',.14,.39)
    worn_finish(m['index'],.31,.16)
    mat('indicator','#D4AB6E',.78,.253)
    worn_finish(m['indicator'],.211,.128,contacts=((.244,0,.002),))
    for sign,shade in ((1,'#CFC8B0'),(-1,'#DAD8C9')):
        lug='knuckle'+str(sign)
        strip='cheek'+str(sign)
        mat(lug,shade,.112,.345)
        mat(strip,shade,.106,.368)
        seats=[(.008,-.078,.015*j) for j in SIDE]
        holes=[(0 if sign==1 else -.006,.009,.057*j) for j in SIDE]
        worn_finish(m[lug],.19,.17,paint=True,contacts=seats,handling=(.025,-.051,.024*sign))
        worn_finish(m[strip],.194,.17,paint=True,contacts=holes,
                    handling=(sign*.023,.008,.007 if sign<0 else .036))
        for side in SIDE:
            k='jaw %d %d'%(sign,side)
            mat(k,shade if side<0 else ('#D7D4BF' if sign==1 else '#D1CDBB'),.111,.357)
            worn_finish(m[k],.181,.142,paint=True,
               contacts=[(j*.017,.006,side*.009) for j in SIDE],
               handling=(.021*side*sign,.019,.005*sign))
    for key in ('rack','testlead','loom','alloy','steel','rubber','ink','chrome','gasket'):
        m[key]=shared.finish(key,TAG+'lab')
    worn_finish(m['seam'],.36,.17)
    coated_bellows(m['conduit'])
    silver_finish(m['silver'])
    spun_copper(m['copper'])
    worn_finish(m['warm'],.25,.14,paint=True,
                contacts=[(-.011,.0014,-.032),(.011,.0014,.028),(0,.0014,-.005)],
                handling=(.013,.0007,-.031))
    for k in ('cream','ivory'):
        worn_finish(m[k],.142,.119,paint=True)
    for k in ('edge','armour','brass','housing','barrel','gold'):
        worn_finish(m[k],.23,.142,brush=True)
    for k in ('sleeve','solder','tarnish','ground','wire'):
        worn_finish(m[k],.14,.084)
    return m


# These small parts can be grouped without losing their edit-time movement.
# The main turnings, individual leads and bearing blocks stay separate.
BATCH = {
    k: label for label,parts in (
        ('Gear teeth', ('Tooth','Gear tooth')),
        ('Gripping ribs', ('Knurl','Flute','Band notch','Lacing')),
        ('Scale inlay', ('Inlay',)),
        ('Fastenings', ('Washer','Hex head','Cup','Adjust','Slot shadow','Split cap',
                         'Dowel','Counterbore','Peened head','Peen','Socket screw')),
        ('Witnesses', ('Rub','Chipped enamel','Bare core','Spanner slip','Buckle rub','Draw wear',
                        'Helicoid mark','Wear ridge','Tying ends','Ink','Stamp')),
        ('Vents', ('Vent lips','Vent lip','Vent boss','Vent rib')),
    ) for k in parts
}


class Shop:
    def __init__(self):
        self.col=bpy.data.collections.new('PARIS')
        bpy.context.scene.collection.children.link(self.col)
        self.rng=random.Random(SEED)
        self.m=finishes()
        self.linked={}

    def add(self, parent, name, pos=ZERO, data=None, rot=None):
        ob=bpy.data.objects.new(TAG+name,data)
        self.col.objects.link(ob)
        if parent: ob.parent=parent
        ob.location=pos
        if rot is not None: ob.rotation_euler=rot
        if not data: ob.empty_display_size=.015
        return ob

    def mesh(self, parent, name, pos, verts, faces, mat, rot=None, smooth=False):
        # Linked duplicates for the stationary stock shapes and fittings.
        key=None
        if len(verts)<540 and name not in BATCH:
            key=(name,mat,len(faces),tuple(tuple(round(u,7) for u in v) for v in verts))
            if key in self.linked:
                return self.add(parent,name,pos,self.linked[key],rot)
        me=bpy.data.meshes.new(TAG+name)
        if key is not None: self.linked[key]=me
        me.from_pydata(verts,[],faces)
        me.update()
        me.materials.append(self.m[mat])
        if smooth:
            for p in me.polygons: p.use_smooth=True
        return self.add(parent,name,pos,me,rot)

    def turn(self, parent, name, pos, section, mat, n=64, rot=None, caps=False):
        """Turn a radial profile about Z, in order from foot outwards then up.
        Axis ends get flat caps if requested. Else return to the start on inside."""
        ring=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
        verts=[(r*c,r*s,z) for r,z in section for c,s in ring]
        rows=len(section)
        faces=[]
        for j in range(rows-int(caps)):
            a=j*n
            b=((j+1)%rows)*n
            faces.extend((a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n))
        if caps:
            faces.extend([tuple(reversed(range(n))),tuple(range((rows-1)*n,rows*n))])
        ob=self.mesh(parent,name,pos,verts,faces,mat,rot,True)
        # Leave the annular lands optically flat at changes of direction.
        me=ob.data
        me.set_sharp_from_angle(angle=1.15)
        for j in range(rows-int(caps)):
            if abs(section[j][1]-section[(j+1)%rows][1])<1e-7:
                for k in range(n*j,n*(j+1)): me.polygons[k].use_smooth=False
        if caps:
            for k in (-2,-1): ob.data.polygons[k].use_smooth=False
        return ob

    def bevel(self,ob,b,segments=2):
        if b:
            bev=ob.modifiers.new('Broken edge','BEVEL')
            bev.width=b
            bev.segments=segments
            bev.limit_method='ANGLE'
            bev.angle_limit=.46
            bev.harden_normals=True
            bev.use_clamp_overlap=True
            norm=ob.modifiers.new('Plane normals','WEIGHTED_NORMAL')
            norm.keep_sharp=True
        return ob

    def plate(self,parent,name,pos,xy,h,mat,b=.001,rot=None):
        # CCW prism, z=0 at midplane
        n=len(xy)
        if sum(xy[i-1][0]*y-xy[i-1][1]*x for i,(x,y) in enumerate(xy))<0:
            xy=xy[::-1]
        v=[(x,y,z) for z in (-h/2,h/2) for x,y in xy]
        f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        f.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
        return self.bevel(self.mesh(parent,name,pos,v,f,mat,rot),b)

    def box(self,parent,name,pos,d,mat,b=.001,rot=None):
        x,y,h=d[0]/2,d[1]/2,d[2]
        return self.plate(parent,name,pos,[(-x,-y),(x,-y),(x,y),(-x,y)],h,mat,b,rot)

    def beam(self,parent,name,a,b,w,h,mat,edge=.001):
        d=V(b)-V(a)
        rot=d.to_track_quat('Z','Y').to_euler()
        return self.box(parent,name,V(a)+d*.5,(w,h,d.length),mat,edge,rot)

    def shaft(self,parent,name,a,b,r,mat,n=32,edge=.0):
        d=V(b)-V(a)
        h=d.length
        rot=d.to_track_quat('Z','Y').to_euler()
        if n<=10:
            xy=[(r*cos(tau*i/n),r*sin(tau*i/n)) for i in range(n)]
            return self.plate(parent,name,V(a)+d*.5,xy,h,mat,edge,rot)
        sec=[(r,0),(r,h)]
        if edge: sec=[(r-edge,0),(r,edge),(r,h-edge),(r-edge,h)]
        return self.turn(parent,name,a,sec,mat,n,rot,True)

    def line(self,parent,name,pts,r,mat,n=8,closed=False):
        return tube(self,parent,name,pts,r,mat,n,closed)

    def bolt(self,parent,pos,axis,r=.007,mat='steel'):
        v=V(axis).normalized()*r
        a=V(pos)
        self.shaft(parent,'Washer',a-v*.05,a+v*.18,r*1.37,'alloy',16)
        ob=self.shaft(parent,'Hex head',a+v*.16,a+v*.92,r,mat,6,r*.09)
        ob.rotation_euler.rotate_axis('Z',self.rng.random()*pi)
        return ob

    def consolidate(self):
        """Keep the rig easy to pose. Collect small fixed parts on the
        same moving parent with identical finish and edge treatment.
        No dependency on selection, view layer, frame, or evaluated state.
        """
        flattened={'Gear datum','Scale figure','Vent','End bolt','Trim screw'}
        groups={}
        remove=set()
        old=set()
        for ob in list(self.col.objects):
            if ob.type!='MESH' or ob.animation_data or ob.data.shape_keys: continue
            part=ob.name[len(TAG):].split('.')[0]
            if part not in BATCH: continue
            par=ob.parent
            mat=ob.data.materials[0]
            placement=ob.matrix_basis.copy()
            if par.name[len(TAG):].split('.')[0] in flattened:
                placement=par.matrix_basis @ placement
                remove.add(par)
                par=par.parent
            edge=ob.modifiers[0].width if ob.modifiers else 0
            group=groups.setdefault((par,mat,edge,BATCH[part]),[])
            group.append((ob,placement))
        for (parent,mat,edge,label),group in groups.items():
            if len(group)==1 and group[0][0].parent==parent: continue
            verts=[]
            faces=[]
            smooth=[]
            for ob,placement in group:
                i=len(verts)
                verts.extend(placement@v.co for v in ob.data.vertices)
                for poly in ob.data.polygons:
                    faces.append(tuple(i+j for j in poly.vertices))
                    smooth.append(poly.use_smooth)
                old.add(ob.data)
                remove.add(ob)
            key=next(key for key,value in self.m.items() if value==mat)
            out=self.mesh(parent,label,ZERO,verts,faces,key)
            if any(smooth):
                out.data.set_sharp_from_angle(angle=1.15)
                for poly,flag in zip(out.data.polygons,smooth):
                    poly.use_smooth=flag
            if edge: self.bevel(out,edge)
        bpy.data.batch_remove(ids=list(remove))
        bpy.data.batch_remove(ids=[me for me in old if me.users==0])


def tube(p,parent,name,points,r,mat,n=10,closed=False):
    pts=list(map(V,points))
    verts=[]
    ref=None
    rings=len(pts)
    for i,pt in enumerate(pts):
        nxt=pts[(i+1)%rings] if i+1<rings or closed else pt
        prv=pts[i-1] if i or closed else pt
        t=(nxt-prv).normalized()
        if ref is None: ref=t.orthogonal().normalized()
        lateral=t.cross(ref).normalized()
        ref=lateral.cross(t).normalized()
        for j in range(n):
            rr=r if isinstance(r,(int,float)) else r[i]
            a=tau*j/n
            verts.append(pt+rr*(ref*cos(a)+lateral*sin(a)))
    faces=[]
    for i in range(rings-1+int(closed)):
        u=i*n
        v=((i+1)%rings)*n
        faces.extend((u+j,u+(j+1)%n,v+(j+1)%n,v+j) for j in range(n))
    if not closed:
        faces.extend([tuple(reversed(range(n))),tuple(range((rings-1)*n,rings*n))])
    ob=p.mesh(parent,name,ZERO,verts,faces,mat,smooth=True)
    if not closed:
        for k in (-1,-2): ob.data.polygons[k].use_smooth=False
    return ob


def bent(pts,sub=6):
    """Catmull-Rom through a list of fairlead and sag points."""
    result=[]
    controls=[V(v) for v in pts]
    for i in range(len(controls)-1):
        a,b=controls[i],controls[i+1]
        c=(b-controls[i-1])*.5 if i else b-a
        d=(controls[i+2]-a)*.5 if i+2<len(controls) else b-a
        for j in range(sub):
            t=j/sub
            result.append(a + t*c + t*t*(3*(b-a)-2*c-d) + t*t*t*(2*(a-b)+c+d))
    return result+[controls[-1]]


def keyed(ob, path, index, pairs):
    for f,val in pairs:
        getattr(ob,path)[index]=val
        ob.keyframe_insert(data_path=path,index=index,frame=f)
    base.sequence(ob)


def mount_axes(p,root):
    slide=p.add(root,'Travel')
    keyed(slide,'location',0,[(f,x/1000) for f,x in TRAVEL])
    yaw=p.add(slide,'Azimuth')
    keyed(yaw,'rotation_euler',2,[(f,AZ+radians(a)) for f,t,a in TRIM])
    gyro=p.add(yaw,'Pitch',PIVOT)
    keyed(gyro,'rotation_euler',0,[(f,TILT+radians(t)) for f,t,a in TRIM])
    face=p.add(gyro,'CellCentre',(0,0,JOURNAL_DEPTH))
    return slide,yaw,gyro,face


def flat(p,face):
    """Front-silvered blank. The first surface is one planar polygon, no bump.
    The ground edge rolls out just beyond it. Never shade the face smooth
    across that edge or the reflected clover bends into a barrel."""
    ob=p.turn(face,'Ground edge',ZERO,[
        (R-.001,-.028),(R+.00069,-.026),(R+.00069,-.0011),
        (R+.00067,-.00076),(R+.00058,-.00052),(R+.00025,-.00014),
        (R+.00014,-.00006),(R,0.)],'ground',N_BLANK,caps=True)
    ob.data.materials.append(p.m['silver'])
    ob.data.polygons[-1].material_index=1
    # The deposited metal runs just over the break of the chamfer.
    ob.data.materials.append(p.m['burnish'])
    for facet in ob.data.polygons[4*N_BLANK:-2]:
        facet.material_index=2
    ob.name=TAG+'First surface'


def screw(p,parent,pos,normal,r=.0036,mat='steel',angle=None):
    """Trapped washer, then two machined lands either side of a real slot."""
    rot=V(normal).to_track_quat('Z','Y').to_euler()
    rot.rotate_axis('Z',p.rng.uniform(0,pi) if angle is None else angle)
    a=p.add(parent,'Trim screw',pos,rot=rot)
    p.turn(a,'Cup',ZERO,[(1.25*r,-r*.12),(1.25*r,.09*r),(1.19*r,.19*r),
           (r,.19*r),(.96*r,.1*r),(.91*r,-r*.11)],'barrel',28)
    p.shaft(a,'Adjust',-Z*(r*.06),Z*(r*.55),r,mat,28,r*.07)
    p.shaft(a,'Slot shadow',Z*(r*.54),Z*(r*.57),r*.965,'ink',24)
    for sign in SIDE:
        d=.128
        angles=[d+(pi-2*d)*j/13 for j in range(14)]
        xy=[(sign*r*cos(t),sign*r*sin(t)) for t in angles]
        p.plate(a,'Split cap',(0,0,r*.665),xy,r*.244,mat,r*.075)
    return a


def rub_arc(p,parent,rad,a0,a1,z,mat='edge',size=.00043,name='Rub'):
    v=[]
    for j in range(22):
        a=a0+(a1-a0)*j/21
        u=rad+p.rng.uniform(-.000074,.000074)
        v.append((u*cos(a),u*sin(a),z+p.rng.uniform(-.00006,.00006)))
    p.line(parent,name,v,[size*sin(.04+3.06*i/21)**.52*p.rng.uniform(.66,1.2)
                           for i in range(22)],mat,5)


def witness_drop(p,parent,origin,angle,mat,r=.00356):
    """Raised, brushed-on torque mark dragged off the screw onto the seat."""
    a=p.add(parent,'Seal',origin,rot=(0,0,angle))
    # A ragged start, convex meniscus and split tail from the small brush.
    rows=[(.29,.024,.771),(.42,.173,.797),(.79,.28,.802),(.94,.245,.771),
          (1.04,.217,.57),(1.07,.21,.293),(1.18,.214,.188),
          (1.31,.234,.068),(1.64,.184,.047),(1.77,.096,.021),(1.91,.028,.007)]
    verts=[]; faces=[]
    for i,(x,w,h) in enumerate(rows):
        for k,(y,z) in enumerate(((-w,-.048),(-w*.83,.015),(0,.046),(w*.79,.008),(w,-.053))):
            verts.append((r*(x+.078*sin(11*i+k)), r*(y+.043*sin(2*i+.4*k)), r*(h+z)))
            if i and k:
                n=5*i+k
                faces.append((n-6,n-1,n,n-5))
    p.mesh(a,'Seal paint',ZERO,verts,faces,mat,smooth=True)


def retainer(p,face,k):
    """Phosphor bronze spring and black fibre interlayer. The upper clip
    has a replacement lamina, still showing the bare yellow plate."""
    a=pi*(.164+k/N_CLIPS*2)+CLIP_TRIM[k]
    clip=p.add(face,'Retainer',(.173*cos(a),.173*sin(a),0),rot=(0,0,a))
    p.box(clip,'Block',(.002,0,-.0024),(.012,.036,.0068),'housing',.00096)
    p.box(clip,'Paper shim',(.002,0,.00112),(.011,.035,.00051),'tarnish',.00022)
    p.plate(clip,'Fibre toe',(0,0,.00084),[(-.016,-.011),(-.011,-.016),
      (-.007,-.016),(-.007,.016),(-.011,.016),(-.016,.011)],.00195,'rubber',.00042)
    mat=('spring','spring','bronze')[k]
    shape=[(-.0155,-.01),(-.014,-.012),(-.007,-.018),(-.004,-.019),
            (.006,-.019),(.009,-.016),(.009,.016),(.006,.019),
            (-.004,.019),(-.007,.018),(-.014,.012),(-.0155,.01)]
    p.plate(clip,'Clip',(.00035,0,.00275),shape,.0028,mat,.00076)
    p.plate(clip,'Keeper',(.00055,0,.00488),[(-.005,-.017),(.005,-.017),
              (.0065,-.014),(.0065,.014),(.005,.017),(-.005,.017)],
              .00165,'armour' if k==0 else mat,.00038)
    if k!=2:
        # Rolled outer edge of the exposed spring, from the sheared
        # corner round into the straight toe. It catches light in the flat.
        p.line(clip,'Bare arris',[(x+.00035,y,.00383)
              for x,y in (shape[-2],shape[-1],*shape[:3])],.00029,'burnish',9)
    for s in SIDE:
        pos=(.001,.01035*s,.00564)
        screw(p,clip,pos,Z,.00356,
              'steel' if k==2 else 'bronze' if k==1 and s==1 else 'edge' if s==1 else 'armour')
        if k==1 and s==-1: witness_drop(p,clip,pos,1.18,'shellac')
        if k==2 and s==1: witness_drop(p,clip,pos,-1.79,'shellac')
        if k==0 and s==1: witness_drop(p,clip,pos,-1.95,'lacquer')
    if k==1:
        p.box(clip,'Varnish',(.001,.0152,.00578),(.0013,.0034,.00035),'index',.00012,(0,0,.14))
    for j in range(2+k):
        u=p.rng.uniform(-.012,-.007)
        v=p.rng.uniform(-.009,.008)
        p.line(clip,'Spanner slip',[(u,v,.00416),(u+.002,v+.001,.00416),
                   (u+.0028,v+.00135,.00416)],.00011,'solder',5)


def relief(p,face):
    """Aerospace lightening pockets milled through the annular skirt.
    Round-ended windows are recessed to the smaller diameter of the web."""
    n=N_WINDOWS
    step=tau/n
    for j in range(n):
        a=j*step
        # Construct two bands around each gap. Share the same ring profile
        # so a change of tool radius still leaves a complete load path.
        pocket=abs(sin(a))>.22
        n_arc=5
        h=.0062
        u=.101
        seq=[(-step/2,0),(-u-h/.18-.010,0)]
        if pocket:
            seq += [(-u-h*cos(i*pi/(2*n_arc))/.18,h*sin(i*pi/(2*n_arc)))
                        for i in range(n_arc+1)]
            seq += [(-u+.2*u*i,h) for i in range(1,10)]
            seq += [(u+h*cos(i*pi/(2*n_arc))/.18,h*sin(i*pi/(2*n_arc)))
                        for i in range(n_arc,-1,-1)]
        else:
            seq += [(-.14+i*.028,0) for i in range(11)]
        seq += [(u+h/.18+.010,0),(step/2,0)]
        # At the two pivot axes the material remains solid.
        v=[];f=[]
        for sign in SIDE:
            start=len(v)
            for i,(angle,gap) in enumerate(seq):
                c=cos(a+angle);s=sin(a+angle)
                for r,t in ((.176,gap),(.1793,gap),(.18,gap+.0007),
                            (.18,.0117),(.176,.0117)):
                    v.append((r*c,r*s,-.0488+sign*t))
                if i:
                    idx=start+(i-1)*5
                    for k in range(4):
                        f.append((idx+k,idx+k+5,idx+k+6,idx+k+1)[::sign])
        ob=p.mesh(face,'Scallop',ZERO,v,f,'housing',smooth=True)
        ob.data.set_sharp_from_angle(angle=.62)
    p.turn(face,'Strip',ZERO,[(.176,-.059),(.180,-.059),(.18,-.037),
               (.176,-.037)],'barrel',144).scale=(.978,.978,1)
    # Chamfered outer shoulders meet the milled band over a dark inner bore.
    p.turn(face,'Lower bead',ZERO,[(.177,-.063),(.179,-.0618),(.180,-.0604),
                (.180,-.0592),(.177,-.0585)],'armour',170)


def cell(p,face):
    # Front rim, relieved backing cell, gasket and machined reflection breaks.
    p.turn(face,'Cell',ZERO,[(.173,-.064),(.1754,-.062),(.1754,-.0369),
             (.18,-.0369),(.181,-.035),(.181,-.028),(.179,-.026),(.179,-.008),
             (.177,-.005),(.168,-.005),(.167,-.007),(.167,-.029),
             (.148,-.029),(.147,-.031),(.147,-.062),(.149,-.064)],'turned',192)
    p.turn(face,'Black bed',ZERO,[(.1685,-.028),(.1685,-.0031),(.16634,-.0021),
                                   (.1663,-.028)],'rubber',184)
    p.turn(face,'Lip',ZERO,[(.1789,-.008),(.17965,-.0072),(.1798,-.0065),
                           (.1798,-.0055),(.17942,-.00495),(.1786,-.0045),
                           (.170,-.0045),(.1693,-.0049),(.1688,-.0056),(.1688,-.008)],
                           'bezel',196)
    p.turn(face,'Rebate',ZERO,[(.180,-.036),(.1813,-.0345),(.1813,-.031),
                               (.1805,-.0304),(.1798,-.0304)],'armour',176)
    # Narrow concave return on the inside of the silver retaining ring.
    # Its slope sweeps from the flat to the ground wall of the blank. This
    # returns small glimpses of the real fittings and the lights overhead.
    p.turn(face,'Inner bevel',ZERO,[
           (.1684,-.0049),(.1708,-.0049),(.1704,-.00435),
           (.1699,-.00406),(.1693,-.00384),(.16896,-.00348),
           (.16868,-.00286),(.16845,-.00172),(.16827,-.00075),
           (.16818,-.00031),(.16802,-.00018),(.16774,-.00026),
           (.1671,-.00059),(.16698,-.00099),(.1670,-.00385)],'burnish',212)
    # Machined silver tool lines outside the light path.
    for z in (-.0108,-.0241):
        p.turn(face,'Parting line',(0,0,z),[(.1788,-.00066),(.17932,-.00039),
                                 (.17932,.00042),(.1788,.00069)],'edge',174)
    p.turn(face,'Shadow groove',(0,0,-.0124),[(.1789,-.0005),(.17914,-.00046),
                          (.17914,.00068),(.1789,.0007)],'barrel',164)
    relief(p,face)
    p.shaft(face,'Spider',(0,0,-.069),(0,0,-.0275),.052,'housing',48,.002)
    for i in range(6):
        a=i*tau/6
        p.box(face,'Web',(.094*cos(a),.094*sin(a),-.045),(.117,.014,.033),'housing',.002,(0,0,a))
    # Rim polish limited to two grip points.
    for a in FINGERHOLDS:
        for i in range(5):
            d=.007+p.rng.random()*.015
            rub_arc(p,face,.17908,a+p.rng.uniform(-.045,.04),a+p.rng.uniform(.05,.165),
                    -d,'edge' if i%2 else 'solder',p.rng.uniform(.00018,.00037))
        for i in range(3):
            rub_arc(p,face,p.rng.uniform(.170,.177),a-.046,a+.056,-.0045,'armour',.00021)
    for k in range(N_CLIPS):
        retainer(p,face,k)
    for i in range(N_RIM_SCREWS):
        a=.328*pi+tau*i/N_RIM_SCREWS
        at=(.174*cos(a),.174*sin(a),-.00455)
        screw(p,face,at,Z,.0032,('steel','bronze','steel','steel','armour','steel')[i])
        if i==0: witness_drop(p,face,at,a+1.6,'lacquer',.0032)
    centering_stops(p,face)


def centering_stops(p,face):
    """Plugged centring holes in the cell and one vacant wrench socket.
    All in the 11 mm annulus below the break, behind the first surface."""
    for j,a in enumerate((.796,1.241,1.982,2.367)):
        r=.179
        pos=(r*cos(a),r*sin(a),-.0182)
        pad=p.add(face,'Radial socket',pos,rot=(pi/2,0,a+pi/2))
        p.turn(pad,'Bead',ZERO,[(.0051,-.00061),(.00535,.00031),(.005,.00054),
               (.00379,.00054),(.00347,.00035),(.00347,-.00059)],'armour',26)
        p.shaft(pad,'Dark bore',-.00039*Z,.000106*Z,.00368,'ink',24)
        if j!=1:
            p.shaft(pad,'Setting plug',.00002*Z,.0007*Z,.00317,
                    'bronze' if j==3 else 'steel',24,.00022)
            p.shaft(pad,'Keyway',.00068*Z,.00074*Z,.0018,'ink',6).rotation_euler.z=j*.651
    # Short bites from a slipping wrench next to the vacant centring hole.
    for i,(u,v,z) in enumerate(((1.21,1.16,-.0191),(1.204,1.16,-.0182),(1.199,1.187,-.0173))):
        rub_arc(p,face,.17899,u,v,z,'solder' if i==2 else 'edge',.00033)


def front_band(p,a,fore,lower,width,thick,mat):
    """Tapered front flange on a raking cheek. Left/right viewed from +Y."""
    start,end=V(fore),V(lower)
    height=(end-start).length
    alpha=-atan2(start.y-end.y,start.z-end.z)
    pivot=p.add(a,'Flange',(start+end)/2,rot=(alpha,0,0))
    p.box(pivot,'Milled cheek',(0,-thick/2,0),(width,thick,height),mat,.0016)
    return pivot,height


def scrape(p,parent,at,span,width,angle,mat='solder',tag='Chipped enamel'):
    # Ragged footprint of a short, directional scrape on a panel facing +Y.
    outline=[]
    for j in range(17):
        t=j*tau/17
        k=p.rng.uniform(.58,1.18)
        outline.append((k*span*cos(t)*.5,k*width*sin(t)*.5))
    rot=(pi/2,angle,0)
    p.plate(parent,tag,at,outline,.00013,'pencil',0,rot)
    p.plate(parent,'Bare core',V(at)+Y*.000059,
            [(.85*x,.77*y) for x,y in outline],.00015,mat,0,rot)


def broken_edge(p,parent,width,bevel,y,side,z,length,depth):
    """Chip wrapped over the two cut facets of a rounded edge. Exposed
    zinc, with a ragged border of primer on its way back to the enamel."""
    rng=random.Random(round(1e7*(z+length))+SEED)
    v=[]; f=[]
    n=11
    for j in range(n):
        u=j/(n-1)
        delta=length*(u-.5)
        l=depth*(.08+.94*sin(u*pi)**.6)*rng.uniform(.58,1.2)
        h=bevel*.727-l*.15+delta*.105
        for k,t in enumerate((h-l,h-l*.801,h-l*.41,h,h+l*.34,h+l*.78,h+l)):
            if t<0:
                x,d=t,0
            elif t<bevel*.765367:
                x,d=.92388*t,.382683*t
            elif t<bevel*1.530734:
                x=bevel-(1.530734*bevel-t)*.382683
                d=bevel-(1.530734*bevel-t)*.92388
            else:
                x,d=bevel,t-.530734*bevel
            v.append(((width*.5-bevel+x+.000042)*side,y-d+.000042,z+delta))
            if j and k:
                idx=len(v)-1
                f.append((idx-8,idx-1,idx,idx-7)[::side])
    flake=p.mesh(parent,'Lifted paint',ZERO,v,f,'oxide primer')
    flake.data.materials.append(p.m['galvanised'])
    for i,poly in enumerate(flake.data.polygons):
        if i%6 in (1,2,3,4) and 6<=i<54: poly.material_index=1


def paint_loss(p,a,upper,s):
    # Where the pin spanner comes off the nut the tool catches the sharp
    # corner and often takes the primer off as well. Keep the flat quiet.
    if s==-1:
        top=[(1,.004,.0038,.00081),(1,.0069,.00157,.00055),
             (-1,-.014,.0023,.00097),(-1,-.0108,.00112,.00066)]
        body=[(1,.107,.0048,.00061),(1,.104,.0013,.00047),(-1,.044,.003,.00082)]
    else:
        top=[(1,.0142,.0029,.00092),(-1,-.0123,.00374,.00091)]
        body=[(1,.073,.0036,.00115),(1,.0697,.0015,.00071),(-1,.097,.0029,.00087)]
    for side,z,l,d in top:
        broken_edge(p,a,.059,.0017,.0585,side,z,l,d)
    for side,z,l,d in body:
        broken_edge(p,upper,.051,.0016,0.,side,z,l,d)
    # Wrap the same chips onto the forward edge of the sloping gusset.
    pivot=p.add(a,'Tool edge',(0,.008,-.078),rot=(-.639,0,0))
    sites=((-1,.015,.0033,.0013),(1,-.022,.00195,.00057),
           (-1,.019,.0014,.00087)) if s==-1 else (
           (-1,-.0186,.00369,.00095),(1,.026,.0021,.00083),
           (1,.022,.0027,.00066),(1,.0195,.0013,.00047))
    for side,z,l,d in sites:
        broken_edge(p,pivot,.053,.002,0.,side,z,l,d)
    for u,z,r,w,t in ([(.009,-.008,.0024,.00064,.9),(.006,-.005,.0041,.00059,.79),
                  (.010,-.009,.0012,.00048,.81)] if s==-1 else
                  [(-.009,.001,.0042,.0009,.72),(-.007,-.002,.002,.00065,.88)]):
        scrape(p,pivot,(u,.000032,z),r,w,t,'armour')
    if s==1:
        check_mark(p,pivot)


def check_mark(p,pivot):
    """A pencil note from the June 23 trial on torn cloth tape. Millimetres
    on the surface. Crooked date and a diagonal fold at the lifting corner."""
    tag=p.add(pivot,'Check slip',(.0016,.000088,-.0215),rot=(0,.082,0))
    xy=((15,5.2),(-13.6,5.2),(-13.1,4.8),(-14.7,4.1),(-14.4,2.6),(-15,1.4),
        (-14.6,.2),(-15.5,-2.7),(-14.8,-3.1),(-15.3,-5.6),(12.2,-5.6),
        (15.7,-2.7),(15.4,-.1),(15.7,.35),(14.9,2.9),(15.2,3.4))
    p.plate(tag,'Check strip',ZERO,[(x*.001,z*.001) for x,z in xy],.00026,'cloth tape',.000042,(pi/2,0,0))
    p.plate(tag,'Fold',(0,.00017,0),[(.0121,-.00556),(.01254,-.00285),(.01554,-.00265)],
            .00012,'warm',.00003,(pi/2,0,0))
    # Biro pressure thins on the upstroke. Positive X goes to screen left.
    strokes=[
      [(0,4.1),(.8,5.2),(2.4,5.75),(3.15,5.08),(2.6,3.61),(-.4,.1),(.4,.26),(3.45,.33)],
      [(5,5.17),(7.93,5.55),(5.74,3.11),(7.26,3.44),(7.97,2.7),
        (7.4,.81),(5.4,-.05),(4.75,.53)],
      [(8.54,-1.16),(10.99,3.1),(13.31,6.88)],
      [(18,5.52),(16.96,5.85),(15.6,5.07),(14.2,2.29),(14.26,.58),
       (15.52,.09),(17,1.05),(17.4,2.62),(16.5,3.37),(15.28,3.21),(14.45,2.23)]]
    for stroke in strokes:
        pts=bent([((8.6-x)*.001,.000146,(z-2.49)*.00092) for x,z in stroke],3)
        p.line(tag,'Ink',pts,[.000242*(1-.21*cos(i*1.12)) for i in range(len(pts))],
               'blue pencil',6)


def matching_letters(p,a,s):
    """Faint paired G/D stamps on the split lug, left and right as seen
    by the operator. Prevent swapping the journals during assembly."""
    if s<0:
        coords=[(0,0),(2.1,0),(3.37,.98),(3.66,2.4),(3.42,3.98),(2.1,5),(0,5),(0,0)]
    else:
        coords=[(3.6,4.3),(2.7,4.99),(1.16,5),(0,3.8),(-.05,1.63),(.8,.21),
                (2.25,.02),(3.51,.61),(3.51,2.25),(2.19,2.25)]
    for i in SIDE:
        pts=[(-.0179-x*.00091+.00021*i,.058465,
             (i*.0089+(z-2.5)*.001+x*.00005*i)) for x,z in coords]
        p.line(a,'Stamp',pts,.000257 if i<0 else .000219,'stamp',7)


def witness(p,a,s):
    if s==-1:
        # Two halves brushed across the split pinching face. One chip on
        # the more exposed lower corner has torn into the original primer.
        for j in SIDE:
            x=.0083+j*.00046
            coords=[(x-.00086,.002*j),(x-.0011,.008*j),(x-.00075,.0118*j),
                (x-.00047,.010*j),(x,.0126*j),(x+.0008,.0108*j),
                (x+.0014,.0055*j),(x+.00089,.0026*j)]
            if j<0:
                coords=[(x-.00091,-.0021),(x-.00119,-.0062),(x-.00047,-.0135),
                   (x-.00031,-.0102),(x+.00028,-.0131),(x+.00058,-.0098),
                   (x+.00091,-.0112),(x+.0013,-.0076),(x+.00141,-.003),
                   (x+.00091,-.00322),(x+.00063,-.0022)]
            p.plate(a,'Brush tell',(0,.05854,0),coords,.00022,'index',0,(pi/2,0,0))
        p.line(a,'Bristle',[(.0101,.05852,.0047),(.0100,.05854,.0091),(.00954,.0585,.0119)],
               [.00027,.00015,.00006],'index',6)
        xy=[(-.0041,-.002),(-.0028,-.0019),(-.0033,-.0008),(-.002,-.0014),
            (-.0011,.0001),(-.0003,.0007),(.0008,.0027),(.00082,.001),
            (.0015,.0016),(.0016,-.0003),(.003,.0001),(.002,-.0012),(.0039,-.0026)]
        p.plate(a,'Nick',(.020,.05854,-.014),xy,.00019,'pencil',0,(pi/2,.11,0))
        p.plate(a,'Alloy showing',(.020,.05862,-.0142),
                [(.76*x,.8*z) for x,z in xy],.00023,'solder',0,(pi/2,.11,0))
        for dx,z,w in [(.0224,-.010,.00097),(.0169,-.0134,.0016),(-.023,.0046,.0042)]:
            scrape(p,a,(dx,.05855,z),w,.00077,.27)
    else:
        for j in SIDE:
            p.line(a,'Pencil tick',[(-.008+.00038*i,.0586,j*.002+j*i*.0023)
                    for i in range(5)],.00031,'pencil',6)
        scrape(p,a,(-.023,.05853,-.0133),.005,.0018,.77)


def flange_details(p,a,upper,s):
    # Flush peened fasteners along the slanting face at the top of the
    # casting. Offset side stops on the replacement half.
    at=V((0,.008,-.078))
    normal=V((0,.807,-.59)).normalized()
    for sign in SIDE:
        centre=at+X*sign*.015
        rim='armour' if sign==1 else 'galvanised'
        p.shaft(a,'Counterbore',centre-.002*normal,centre+.0011*normal,.0057,rim,32,.00039)
        p.shaft(a,'Grommet',centre+.00106*normal,centre+.00125*normal,.00462,'oldgrease',28)
        p.shaft(a,'Peened head',centre,centre+.00235*normal,.00394,
                'armour' if sign*s>0 else 'bronze' if s>0 else 'steel',32,.00069)
        p.shaft(a,'Peen',centre+.0022*normal,centre+.0025*normal,.00105,'barrel',14)
    # Adjacent contact blemishes, localized to lug edges and fasteners.
    for x,z,w in [(s*.022,.078,.00093),(s*.0228,.072,.0017),(-s*.019,.061,.0012),
                  (-s*.006,-.047,.00125),(-s*.008,-.048,.00068)]:
        scrape(p,upper,(x,.00002,z),w*3.3,w,1.2 if abs(x)>.02 else -.71)
    if s==1:
        for j in range(3):
            scrape(p,upper,(-.009+.004*j,.00206,.058+.004*j),.0032,.00078,-.46)
    paint_loss(p,a,upper,s)


def bond_clip(p,arm,at,spacing):
    """Loop of tinned strip over a short sleeve. Leaves run under washer."""
    end=p.add(arm,'P clip',at)
    shape=[(spacing+.00355,.00017),(0,.00017)]
    for i in range(1,20):
        a=-pi/2-i*1.42*pi/19
        shape.append((.00369*cos(a),.00386+.00369*sin(a)))
    shape.extend([(.00466,.0024),(.00612,.00131),(spacing+.00355,.00131),
                  (spacing+.00355,.00071),(.00591,.00071),(.00414,.00178)])
    for i in reversed(range(20)):
        a=-pi/2-i*1.42*pi/19
        shape.append((.00315*cos(a),.00386+.00315*sin(a)))
    shape.append((spacing+.00355,.00068))
    p.plate(end,'Jumper clip',ZERO,shape,.0081,'galvanised',.00014)
    p.shaft(end,'Grommet',(0,.00386,-.0051),(0,.00386,.0051),.00327,'wire',24,.00054)


def bonding_lead(p,a,upper):
    """Short earth around the paint and the bearing. Two fixed clips, a
    live loop and the crimp eye under the third bolt. Work in casting axes."""
    top=p.add(a,'Upper bond',(0,.008,-.078),rot=(-.639,0,0))
    bond_clip(p,top,(-.025,0,0),.010)
    bond_clip(p,upper,(-.018,0,.057),.012)
    hi=lambda x,y,z: top.matrix_basis @ V((x,y,z))
    lo=lambda x,y,z: upper.matrix_basis @ V((x,y,z))
    v=V((0,.748,-.664)).normalized()
    root=V((-.065,0,0))+.054*v
    plug=p.add(a,'Bonding terminal',root,rot=v.to_track_quat('Z','Y').to_euler())
    p.shaft(plug,'Solder washer',-Z*.002,Z*.003,.0073,'armour',28,.00048)
    p.shaft(plug,'Coupling nut',Z*.0029,Z*.0074,.0062,'bronze',6,.00049)
    p.shaft(plug,'Grip',Z*.007,Z*.0103,.00478,'galvanised',24,.00041)
    p.turn(plug,'Boot',ZERO,[(.0038,.01),(.0043,.0108),(.0043,.013),
           (.00376,.014),(.0033,.019),(.00306,.0194)],'wire',26,caps=True)
    tail=lo(-.006,.0016,-.057)
    seat=lo(-.017,.0041,-.044)
    neck=lo(-.012,.0032,-.050)
    p.shaft(a,'Eyelet',neck,tail,.00361,'bronze',16,.00036)
    p.shaft(a,'Crimp',seat,neck,.00324,'galvanised',16,.00031)
    p.shaft(upper,'Lug seat',(-.006,.0005,-.057),(-.006,.00167,-.057),.00836,'bronze',24,.00029)
    start=hi(-.025,.00386,0)
    stop=lo(-.018,.00386,.057)
    controls=[root+v*.017,root+v*.022,(-.060,.061,-.060),
        (-.046,.053,-.067),(-.032,.029,-.071),hi(-.0255,.0042,.009),
        start,hi(-.0246,.0041,-.009),hi(-.022,.0086,-.034),
        lo(-.016,.0089,.086),lo(-.018,.0041,.066),stop,
        lo(-.018,.0042,.048),lo(-.019,.0086,.031),
        lo(-.021,.0125,-.008),lo(-.020,.0064,-.037),seat,neck]
    pts=bent(controls,7)
    line=p.line(a,'Earth wire',pts,.00225,'braid',12)
    # The sheath remains captive right through both clips. A few tenths of
    # a millimetre of recoil below the last wrap, broader under the can.
    line.shape_key_add(name='Laid')
    live=line.shape_key_add(name='Yield')
    key=line.data.shape_keys
    key.name=TAG+'Jumper'
    for k in range(len(pts)):
        u=k/7
        w=0.
        for lo_i,hi_i,mag in ((1,5,1.2),(7,10,-.59),(12,15.8,.91)):
            if lo_i<u<hi_i:
                w=mag*sin(pi*(u-lo_i)/(hi_i-lo_i))**2
        for i in range(12):
            live.data[12*k+i].co+=w*V((-.00144,.00074,-.00052))
    live.slider_min=-1.
    for f,x in ((0,.22),(62,-.18),(94,-.01),(112,-.42),(120,.18),(124,.61),
               (130,-.24),(137,.034),(142,-.38),(147,-.02),(152,.27),
               (156,-.105),(163,.69),(168,.87),(175,-.45),(180,.19),
               (184,-.103),(192,.09),(203,-.16),(245,.26),(558,-.18),(850,.13)):
        live.value=x
        live.keyframe_insert(data_path='value',frame=f)
    base.sequence(key)


def standard(p,yaw,s):
    # Twin hollow-webbed triangular brackets in Y,Z. The deep cutback
    # underneath clears both the shoulder of the Dewar and its shifted band.
    a=p.add(yaw,'Standard',PIVOT+s*X*.232)
    mat='ivory' if s==1 else 'cream'
    low=.147-PIVOT.z
    yz=[(.031,-.027),(-.034,-.115),(-.139,-.324),(-.211,low),
        (-.359,low),(-.235,-.299),(-.124,-.103),(-.036,.017),(-.005,.023)]
    p.plate(a,'Cast web',ZERO,yz,.021,mat,.003,(pi/2,0,pi/2))
    p.beam(a,'Long rib',(0,-.027,.011),(0,-.135,-.125),.041,.019,mat,.002)
    p.beam(a,'Rib',(0,-.132,-.122),(0,-.232,-.307),.036,.021,mat,.002)
    p.beam(a,'Stiffener',(0,-.227,-.296),(0,-.354,low),.036,.021,mat,.002)
    p.plate(a,'Head flange',ZERO,[(.043,-.019),(.04,-.035),(-.024,-.121),
            (-.047,-.109),(-.004,-.025)],.053,'knuckle'+str(s),.002,(pi/2,0,pi/2))
    upper,h=front_band(p,a,(0,-.022,-.113),(0,-.128,-.326),.051,.018,'cheek'+str(s))
    lower,_=front_band(p,a,(0,-.128,-.324),(0,-.198,low),.057,.022,mat)
    for off in (.057,-.057):
        p.bolt(upper,(0 if s==1 else -.006,.002 if s==1 and off>0 else 0,off),Y,.0067,'armour')
    p.bolt(lower,(0,0,.11),Y,.0075)
    # Visible parting line and slight difference in casting colour at one joint.
    p.box(upper,'Packing',(0,-.005,h/2-.003),(.052,.008,.002),'gasket',.00038)
    if s==1:
        p.box(upper,'Repair',(0,.0006,.062),(.039,.0028,.089),'warm',.0011,(0,.018,0))
        p.shaft(upper,'Dowel',(-.011,.001,.030),(-.011,.004,.030),.004,'steel',24,.0005)
        p.shaft(upper,'Dowel',(.011,.001,.090),(.011,.004,.090),.004,'steel',24,.0005)
    flange_details(p,a,upper,s)
    if s<0: bonding_lead(p,a,upper)
    # Low feet transfer the side load to the common bridge.
    p.box(a,'Heel',(0,-.273,low+.011),(.101,.196,.021),mat,.003)
    for y in (-.345,-.212):
        for u in SIDE:
            p.bolt(a,(u*.036,y,low+.0214),Z,.0068,'edge')
    return a


def trunnion(p,a,gyro,s):
    # Oscillating stub, split stationary bearing, narrow bronze flotation ring.
    rot=(0,s*pi/2,0)
    p.turn(gyro,'Trunnion',ZERO,[(.025,.174),(.025,.182),(.026,.183),(.026,.187),
            (.025,.188),(.021,.188),(.020,.189),(.020,.195),(.019,.1955),(.019,.198),
            (.020,.1985),(.020,.265),(.018,.268),(.014,.269)],'edge',56,rot,True)
    p.turn(a,'Bush',ZERO,[(.025,-.0365),(.029,-.034),(.029,.029),(.027,.031),
        (.021,.031),(.020,.030),(.020,-.0355)],'brass',64,rot)
    mat='cream' if s==-1 else 'ivory'
    p.turn(a,'Shoulder',ZERO,[(.035,-.033),(.041,-.031),(.043,-.027),
        (.043,.025),(.042,.028),(.039,.030),(.028,.030),(.028,-.033)],mat,80,rot)
    p.turn(a,'Oil seal',ZERO,[(.0315,-.034),(.0315,-.031),(.028,-.031),(.028,-.034)],
           'barrel',56,rot)
    p.turn(a,'Oil ring',ZERO,[(.0303,-.03327),(.0318,-.03319),(.0346,-.03292),
           (.0348,-.03255),(.0311,-.03234)],'grease',64,rot)
    p.turn(a,'End seal',ZERO,[(.033,.029),(.034,.030),(.034,.033),(.033,.034),
                          (.019,.034),(.019,.029)],'armour',56,rot)
    # Two pieces pulled up on studs, with the black joint visible between.
    for t in SIDE:
        p.box(a,'Parting lug',(0,.041,t*.0094),(.059,.035,.0174),'jaw %d %d'%(s,t),.0017)
    p.box(a,'Joint',(0,.047,0),(.057,.022,.00165),'wire',.00032)
    for j in SIDE:
        x=j*.017
        stud=p.add(a,'Stud axis',(x,.047,0))
        p.shaft(stud,'Stud',(0,0,-.027),(0,0,.026),.004,'steel',26,.00046)
        thread(p,stud,.00405,-.0266,-.018,pitch=.00137,mat='armour')
        p.bolt(a,(x,.047,.018),Z,.006,'armour')
    p.shaft(a,'Cup',(0,0,.042),(0,0,.048),.008,'armour',36,.001)
    p.shaft(a,'Oiler',(0,0,.047),(0,0,.052),.0068,'brass',32,.0008)
    p.shaft(a,'Ball',(0,0,.052),(0,0,.0525),.0025,'ink',18)
    witness(p,a,s)
    matching_letters(p,a,s)


def yoke(p,yaw,gyro):
    for s in SIDE:
        cheek=standard(p,yaw,s)
        trunnion(p,cheek,gyro,s)
    p.box(yaw,'Spreader',(0,-.306,.138),(.564,.188,.024),'rack',.004)


def engraving(p,disk,radius):
    """The inlay follows the cylinder. Each division is one solid, 0.27 mm
    deep in the lacquer. Turn the tens from the worn zero in both directions."""
    v=[]
    f=[]
    def mark(x0,x1,a,width):
        i=len(v)
        for r in (radius,radius-.00027):
            for x,b in ((x0,a-width*.5),(x1,a-width*.5),(x1,a+width*.5),(x0,a+width*.5)):
                v.append((x,r*cos(b),r*sin(b)))
        f.extend([(i+3,i+2,i+1,i),(i+4,i+5,i+6,i+7)])
        for j in range(4):
            f.append((i+j,i+(j+1)%4,i+4+(j+1)%4,i+4+j))
    for i in range(-50,51):
        a=radians(i)
        if i:
            long=i%10==0
            mid=i%5==0
            mark(-.022,-.001 if long else -.006 if mid else -.013,a,
                 .0095 if long else .0067 if mid else .0047)
        else:
            mark(-.021,-.015,a,.0083)
            mark(-.0135,-.009,a,.005)
            mark(-.008,-.0015,a,.008)
    for i in range(-4,0):
        mark(.0174,.0215,radians(i*10),.009)
    p.mesh(disk,'Divisions',ZERO,v,f,'inlay')
    font={
      '0':[(1.5,0),(2.52,.29),(3,1.16),(3,3.8),(2.59,4.7),(1.5,5),(.51,4.68),
           (0,3.81),(0,1.16),(.47,.32),(1.5,0)],
      '1':[(0,3.8),(1.65,5),(1.65,0)],
      '2':[(0,3.8),(.18,4.47),(.79,4.94),(1.6,5.07),(2.52,4.83),(3,4.17),
           (2.96,3.37),(2.36,2.59),(.21,.26),(0,0),(3.11,0)],
      '3':[(0,4.3),(.48,4.77),(1.55,5),(2.5,4.78),(3,4.2),(3,3.55),
           (2.61,2.96),(1.54,2.65),(2.35,2.52),(3,1.96),(3.15,1.13),
           (2.79,.41),(2.,.03),(.95,.02),(.23,.36),(0,.7)],
      '4':[(2.45,0),(2.45,5),(-.1,1.54),(3.1,1.54)]}
    for i in range(-4,5):
        a=radians(i*10)
        parent=p.add(disk,'Scale figure',rot=(a,0,0))
        number=str(abs(i)*10)
        for k,ch in enumerate(number):
            pts=[]
            coords=font[ch]
            if ch in '023':
                curve=bent([(x,z,0) for x,z in coords],3)
                coords=[(pt.x,pt.y) for pt in curve]
            for x,z in coords:
                b=(z-2.5)*.00160/radius
                u=.009+(.5*len(number)-k-.5)*.0071-(x-1.5)*.00168
                pts.append((u,(radius-.00027)*cos(b),(radius-.00027)*sin(b)))
            p.line(parent,'Inlay',pts,.000424 if i else [
                   .000383+.000038*sin(j*1.84)-.00016*math.exp(-((j-4.5)/1.96)**2)
                   -.000112*math.exp(-((j-18.2)/2.55)**2) for j in range(len(pts))],
                   'inlay' if i else 'residue',8)


def sector(p,yaw,gyro):
    drum=p.add(gyro,'Sector',(.298,0,0),rot=(-TILT,0,0))
    # A continuous counterweight and a calibrated arc facing the operator.
    rot=(0,pi/2,0)
    p.turn(drum,'Sector rim',ZERO,[(.036,-.0315),(.053,-.03),(.064,-.03),
             (.065,-.029),(.065,-.026),(.064,-.0255),(.064,.025),
             (.065,.026),(.065,.029),(.063,.031),(.054,.031),(.053,.029),
             (.052,.023),(.03,.023),(.029,.025),(.029,.032),
             (.026,.034),(.022,.034)],'scale',176,rot,True)
    for x in (-.0245,.023):
        p.turn(drum,'Turned line',(x,0,0),
            [(.064,-.001),(.06435,-.0005),(.06435,.0004),(.064,.001),(.063,.001),(.063,-.001)],
            'edge',104,rot)
    p.shaft(drum,'Through spindle',(-.034,0,0),(.044,0,0),.019,'edge',44,.0012)
    p.shaft(drum,'Half nut',(.043,0,0),(.057,0,0),.016,'armour',6,.001)
    engraving(p,drum,.064055)
    # Abrasion left by the pointer sweeping this small piece of the arc.
    for j,(x,low,high) in enumerate(((-.0173,-.125,.182),(-.01688,-.166,.095),
                                     (-.0161,-.087,.112),(-.0159,-.116,.019))):
        pts=[]
        for i in range(24):
            t=i/23
            b=low+(high-low)*t
            pts.append((x+.000067*sin(i*.64+j),.064027*cos(b),.064027*sin(b)))
        p.line(drum,'Rub',pts,[.000205*(.4+.6*sin(pi*k/23)) for k in range(24)],
               'edge' if j==0 else 'barrel' if j==2 else 'solder',5)
    # The pointer bracket remains stationary with respect to the standard.
    a=p.add(yaw,'Vernier',PIVOT)
    p.box(a,'Heel plate',(.244,.064,0),(.026,.014,.032),'armour',.0011)
    p.box(a,'Shim',(.25,.06785,0),(.018,.00061,.025),'tarnish',.00021)
    hand=p.add(a,'Read off',(.244,0,0),rot=(0,radians(-1.48),0))
    p.plate(hand,'Index finger',(-.244,.070,0),[(.233,-.012),(.251,-.012),(.270,-.006),
        (.284,0),(.270,.006),(.251,.012),(.233,.012)],.004,'indicator',.00078,(pi/2,0,0))
    p.plate(hand,'Needle',(0,.072025,0),[(.0097,-.00053),(.0349,-.00068),(.0389,0),
        (.0378,.00049),(.026,.00057),(.0102,.00065)],.00016,'index',.00005,(pi/2,0,0))
    p.line(hand,'Rub',[(.019,.07193,.0008),(.0309,.07196,.00077),(.036,.07198,.00068)],
           [.000136,.000184,.00009],'braze',6)
    screw(p,a,(.244,.072,0),Y,.0046,'edge')
    scrape(p,a,(.249,.07202,-.0048),.004,.00096,-1.07,'armour')
    scrape(p,a,(.246,.07202,-.007),.0024,.00083,.59,'armour')


def gyro_can(p,yaw):
    # Cylindrical motor case is fixed to the right cheek.
    o=p.add(yaw,'Gyroscope',PIVOT+V((-.265,0,0)),rot=(0,-pi/2,0))
    p.turn(o,'Can',ZERO,[(.03,-.001),(.051,.002),(.057,.006),(.058,.008),
             (.058,.014),(.057,.016),(.055,.016),(.055,.106),(.056,.108),
             (.056,.120),(.054,.124),(.052,.127),(.044,.131),(.026,.131)],'housing',84,caps=True)
    for h in (.008,.109): p.shaft(o,'Band',(0,0,h),(0,0,h+.005),.059,'armour',76,.0008)
    p.shaft(o,'Rear',(0,0,.129),(0,0,.145),.034,'armour',56,.002)
    p.shaft(o,'Balance',(0,0,.144),(0,0,.148),.021,'barrel',56,.0009)
    p.box(o,'Plug flange',(-.028,.042,.085),(.046,.017,.042),'rack',.003,(0,0,.591))

    # Oil film and varnish at the gyroscope end bell. The ventilation
    # apertures with blackened edges sit to the side of the plug.
    p.turn(o,'Bell gap',ZERO,[(.0548,.019),(.0554,.019),(.0554,.021),
                   (.0548,.021)],'barrel',84)
    for j in range(6):
        t=tau*j/6+.147
        a=p.add(o,'End bolt',rot=(0,0,t))
        p.box(a,'Vent boss',(0,.054,.032),(.012,.007,.023),'housing',.0012)
        p.bolt(a,(0,.0574,.032),Y,.0042,'armour')
    boss=p.add(o,'Signal socket',(-.028,.042,.085),rot=(0,0,.591))
    for j in SIDE:
        for k in SIDE:
            p.shaft(boss,'Socket screw',(j*.017,.007,k*.016),(j*.017,.0103,k*.016),
                    .0028,'edge',16,.0004)
    for j in range(N_VENTS):
        t=.04-.093*j
        a=p.add(o,'Vent',rot=(0,0,t))
        p.box(a,'Vent lip',(0,.055,.071),(.0029,.0013,.038),'barrel',.00063)
        p.box(a,'Vent rib',(-.00166,.0553,.071),(.00133,.0014,.039),'armour',.00054)
    for i in range(4):
        rub_arc(p,o,.05514,1.08-.017*i,1.336,.096-.001*i,'armour',.00021,'Rub')


def frame(p,root):
    """Two outriggers tie the four feet directly to the inboard rails."""
    c=p.add(root,'Bench')
    f=base.FLOOR
    a,b=base.AISLE[1],.448
    for x in STATIONS:
        p.box(c,'Stretcher',(x,(a+b)*.5,f+.041),(.063,b-a,.044),'rack',.003)
        p.box(c,'Upper cross',(x,(a+b)*.5,-.003),(.068,b-a,.046),'ivory',.003)
        for y in base.TRACKS[1:3]:
            p.box(c,'Shoe',(x,y,f+.01),(.159,.072,.020),'alloy',.002)
            for s in SIDE:
                p.bolt(c,(x+s*.054,y,f+.020),Z,.01)
        for y in (a+.031,b-.031):
            p.box(c,'Post',(x,y,(f+.063-.026)/2),(.049,.048,-.026-f-.061),'ivory',.003)
            p.box(c,'Anchor',(x,y,f+.084),(.059,.056,.057),'rack',.003)
    for y in (a+.031,b-.031):
        for z in (-.02,f+.102):
            p.box(c,'Stringer',(.089,y,z),(.764,.038,.046),'ivory',.002)
    p.box(c,'Bed',(.089,-.042,.028),(.934,1.014,.022),'rack',.0018)

    # Twin longitudinal skids bear on the transverse outriggers, below
    # the cabinet tray. The knees take the fore-aft torque of the yoke.
    for y in (-.380,.291):
        p.box(c,'Skid',(.089,y,f+.0725),(.81,.05,.022),'armour',.0021)
        for x in STATIONS:
            p.bolt(c,(x,y,f+.0835),Z,.0064)
    for x in STATIONS:
        for y,d in ((a+.029,1),(b-.029,-1)):
            p.plate(c,'Knee',(x-.022,y,-.020),
                [(0,-.004),(0,-.147),(d*.019,-.147),(d*.097,-.021),
                 (d*.097,-.004)],.01,'rack',.0014,(pi/2,0,pi/2))
            for r,z in ((.013,-.118),(.078,-.041)):
                p.bolt(c,(x-.027,y+r*d,z),-X,.0067,'armour')
    # Fixed shoe for the hose fitting, cantilevering out from the bed.
    p.box(c,'Outlet foot',(-.263,.451,.029),(.114,.108,.0195),'rack',.002)
    for x in (-.311,-.218):
        p.bolt(c,(x,.483,.03875),Z,.0052)


def cabinet(p,root):
    box=p.add(root,'Electronics',(.071,-.075,-.34))
    p.box(box,'Supply',ZERO,(.678,.749,.548),'rack',.008)
    for j in range(N_DRAWERS):
        z=-.183+j*.183
        p.box(box,'Door',(0,-.378,z),(.664,.014,.178),'rack',.0026)
        for s in SIDE:
            pts=[(.244*s,-.382,z-.053),(.244*s,-.428,z-.045),(.244*s,-.428,z+.045),(.244*s,-.382,z+.053)]
            p.line(box,'Pull',bent(pts,4),.0058,'edge',10)
            p.bolt(box,(s*.274,-.385,z),-Y,.006)
    for i in range(8):
        p.box(box,'Vent lips',(0,-.386,-.232+i*.014),(.214,.005,.007),'gasket',.001)
    p.box(box,'Tray',(0,0,-.282),(.68,.87,.03),'alloy',.002)

    # Inactive equipment, panel seams and cooling slots only.
    p.box(box,'Rear panel',(0,.377,.013),(.617,.008,.459),'rack',.003)
    for u in (-.287,.287):
        for z in (-.187,.205):
            p.bolt(box,(u,.381,z),Y,.0046)
    for j in range(7):
        p.box(box,'Vent lips',(.133,.3813,.038+j*.019),(.188,.008,.006),
              'gasket',.001,(.27,0,0))
    p.box(box,'Terminal strip',(-.172,.383,-.056),(.157,.012,.084),'housing',.003)
    for x in (-.217,-.176,-.137):
        p.shaft(box,'Capstan seat',(x,.388,-.056),(x,.396,-.056),.016,'armour',6,.001)
        p.shaft(box,'Blanking cap',(x,.395,-.056),(x,.414,-.056),.013,'wire',24,.0009)
    for j in range(3):
        for d in SIDE:
            p.box(box,'Slide',(d*.339,-.03,-.24+.183*j),(.012,.664,.017),'armour',.0018)
    # Plain bail below the trim handle. Keep the case quiet.
    p.box(box,'Bail',(0,-.386,.181),(.189,.009,.06),'armour',.003)
    for x in (-.058,.058):
        p.shaft(box,'Latching nut',(x,-.39,.18),(x,-.4,.18),.014,'steel',6,.001)
        p.shaft(box,'Locking post',(x,-.398,.18),(x,-.419,.18),.011,'barrel',24,.001)
    for s in SIDE:
        p.box(box,'Hanger',(.283*s,.094,-.272),(.039,.533,.035),'steel',.002)


def table(p,root,slide):
    for y in RAIL_LINES:
        p.shaft(root,'Ground rail',(-.354,y,.069),(.538,y,.069),.018,'chrome',32,.001)
        for x in (-.335,.518):
            p.box(root,'Stop',(x,y,.063),(.033,.072,.049),'housing',.003)
            p.bolt(root,(x,y,.0875),Z,.007)
            direction=1 if x<0 else -1
            p.shaft(root,'Oil', (x+.016*direction,y,.069),
                    (x+.061*direction,y,.069),.0184,'oldgrease',24)
        for x in BEARINGS:
            p.box(slide,'Pillow',(x,y,.07),(.156,.069,.047),'ivory',.0024)
    p.box(slide,'Carriage',(.096,-.054,.101),(.825,.81,.019),'ivory',.002)
    p.shaft(slide,'Azimuth seat',(0,0,.109),(0,0,.126),.276,'armour',92,.0012)
    p.box(slide,'Thrust bed',(.268,-.197,.117),(.474,.510,.015),'rack',.002)
    p.shaft(slide,'Foot spreader',(.36,-.046,.122),(.36,-.046,.127),.052,'edge',48,.0008)
    p.shaft(slide,'Foot spreader',(.08,-.36,.122),(.08,-.36,.127),.052,'edge',48,.0008)

    # Each rail crosses two pairs of bronze bushes. The oily trace ends
    # short of the end stop and carries a bright wiped edge.
    for y in RAIL_LINES:
        for x in BEARINGS:
            for sign in SIDE:
                p.shaft(slide,'Linear bearing',(x+sign*.074,y,.069),
                        (x+sign*.085,y,.069),.023,'brass',32,.0011)
                p.shaft(slide,'Rail seal',(x+sign*.083,y,.069),
                        (x+sign*.088,y,.069),.020,'barrel',28,.00082)
            for u in (-.050,.042):
                p.bolt(slide,(x+u,y,.1105),Z,.0058,'steel')
        for x,d in ((-.335,1),(.518,-1)):
            t=x+d*(.062 if x>0 else .0615)
            p.shaft(root,'Old oil',(t,y,.069),(t+d*.002,y,.069),
                    .01868,'tarnish',24,.00043)


def rack_drive(p,root,slide):
    # The little rack is outside the carriage. Positive Y turns the
    # underside of the wheel towards -X. Tooth flanks have a relief angle.
    y=-.475
    z=.103
    p.box(slide,'Rack',(.08,y,z-.033),(.488,.022,.014),'armour',.001)
    for x in (-.126,.28):
        p.box(slide,'Rack lug',(x,y+.019,z-.021),(.024,.019,.030),'steel',.001)
    pitch=tau*.024/N_TEETH
    for i in range(-(N_RACK//2),N_RACK//2+1):
        p.plate(slide,'Tooth',(.08+pitch*i,y,z-.024),
            [(-.00196,-.0026),(.00196,-.0026),(.00084,.0016),(-.00084,.0016)],
            .021,'steel',0,(pi/2,0,0))
    p.box(root,'Pillow block',(.08,-.498,.078),(.086,.017,.082),'housing',.002)
    w=p.add(root,'Pinion',(.08,y,z))
    keyed(w,'rotation_euler',1,[(f,-dx/24.) for f,dx in TRAVEL])
    p.shaft(w,'Spindle',ZERO,(0,-.062,0),.008,'edge',24,.001)
    p.shaft(w,'Gear',(0,-.011,0),(0,.011,0),.022,'brass',48,.0007)
    for j in range(N_TEETH):
        a=tau*(j+.5)/N_TEETH
        gear=p.add(w,'Gear datum',rot=(0,a,0))
        p.plate(gear,'Gear tooth',(0,0,.024),
            [(-.00196,-.0026),(.00196,-.0026),(.00084,.0016),(-.00084,.0016)],
            .021,'brass',0,(pi/2,0,0))
    p.line(w,'Trim wheel',[(.051*cos(tau*j/52),-.051,.051*sin(tau*j/52))
                          for j in range(52)],.007,'wire',12,True)
    for k in range(N_WHEEL_SPOKES):
        a=tau*k/N_WHEEL_SPOKES
        p.shaft(w,'Spoke',(0,-.050,0),(.051*cos(a),-.051,.051*sin(a)),.005,'alloy',12)
    p.shaft(w,'Centre grip',(0,-.037,0),(0,-.065,0),.017,'armour',32,.001)


def solder(p,v):
    # A wiped tin joint. Turn the retaining shoulder into the rolled shell
    # with little surges in the fillet where the soldering iron dwelt.
    points=[];faces=[]
    n=N_SOLDER
    profile=[(-.0029,.0018),(-.0011,.0024),(.0001,.00138),(.00122,.00092),
             (.00172,.00043),(.00179,-.00023),(.00146,-.0014),(.00147,-.00225),
             (.00168,-.00345),(.00128,-.00387),(-.0013,-.00301)]
    count=len(profile)
    rng=random.Random(SEED+7)
    for i in range(n):
        a=tau*i/n
        r=.13342+.00016*sin(32*a)+.00021*cos(12*a+.42)
        z=.5222-VESSEL.z+.00033*sin(a*7)-.00031*cos(11*a)
        bead=0
        for phi,scale,width in ((1.04,.86,.029),(1.139,.59,.018),(1.372,1.31,.047),
                 (1.885,.88,.020),(2.01,.57,.087),(2.176,.78,.024),(4.13,1.6,.11)):
            bead+=scale*math.exp(-((a-phi)/width)**2)
        for k,(rad,dz) in enumerate(profile):
            nr=r+rad*.97+rng.uniform(-.00011,.00016)+.00038*bead
            nz=z+dz*(.763+sin(15*a+.49)*.078+rng.uniform(-.047,.071))
            if dz<0:
                nz+=dz*bead*.419
            points.append((nr*cos(a),nr*sin(a),nz))
            x=i*count
            y=(i+1)%n*count
            j=(k+1)%count
            faces.append((x+j,y+j,y+k,x+k))
    p.mesh(v,'Solder lip',ZERO,points,faces,'seam',smooth=True)
    rub_arc(p,v,.13415,.77,1.54,.5197-VESSEL.z,'tarnish',.0006,'Flux')
    rub_arc(p,v,.13422,1.83,2.36,.5188-VESSEL.z,'tarnish',.00083,'Flux')


def straps(p,v):
    for j,z in enumerate(BANDS):
        band=p.add(v,'Strap',(0,0,z-VESSEL.z),rot=(.019*j,-.015*j,0))
        p.turn(band,'Strap stock',ZERO,[(.132,-.014),(.1373,-.014),
               (.13788,-.0133),(.13788,.0133),(.1373,.014),(.132,.014)],'edge',132)
        p.turn(band,'Fibre',ZERO,[(.1325,-.015),(.1354,-.015),
               (.1354,.015),(.1325,.015)],'tarnish',120)
        # A narrow ghost where the upper strap used to lie square.
        if j:
            rub_arc(p,v,.133,.89,2.43,z-.015-VESSEL.z,'tarnish',.00068,'Band line')
            rub_arc(p,v,.133,.79,2.44,z-.014-VESSEL.z,'gold',.00044,'Band line')
        a=.48 if j else -.23
        t=p.add(band,'Toggle',rot=(0,0,a))
        p.box(t,'Overlap',(0,.1377,0),(.056,.0068,.024),'armour',.0012)
        p.box(t,'Insert',(0,.1412,0),(.0203,.0009,.0211),'brass',.0004)
        for s in SIDE:
            p.bolt(t,(.016*s,.141,0),Y,.005)
            p.box(t,'Folded ear',(s*.005,.147,0),(.0028,.013,.021),'edge',.00086)
        p.shaft(t,'Draw bolt',(-.012,.149,0),(.01,.149,0),.00261,'steel',20,.00035)
        p.shaft(t,'Lock',(.006,.149,0),(.010,.149,0),.004,'edge',6,.00025)
        for k in range(4):
            rub_arc(p,band,.13793,.91+.04*k,1.046+.045*k,p.rng.uniform(-.008,.01),
                    'armour',.00023,'Buckle rub')


def shell_radius(z):
    j=bisect.bisect_right(SHELL_Z,z)
    t=(z-SHELL_Z[j-1])/(SHELL_Z[j]-SHELL_Z[j-1])
    return (1-t)*SHELL[j-1][0]+t*SHELL[j][0]


def tool_marks(p,v):
    """Fine witness of a tool dragged across the turning grain."""
    rng=random.Random(SEED+164)
    for k,(a,turn,h,rise,width) in enumerate(TOOL_MARKS):
        verts=[]; radii=[]
        for i in range(22):
            u=i/21
            angle=a+turn*u
            z=h-VESSEL.z+rise*u+.00024*sin(pi*u)+rng.uniform(-.00004,.00004)
            r=shell_radius(z)-.000035
            verts.append((r*cos(angle),r*sin(angle),z))
            radii.append(width*(.12+.88*sin(pi*u)**.68)*rng.uniform(.68,1.17))
        p.line(v,'Spanner slip',verts,radii,'braze' if k in (0,3,5) else 'tarnish',6)


def lid_wire(p,v):
    """Three drilled lid bolts, wired in the tightening sense. Gentle kinks
    at the ends of each run where the lockwire pliers released the pair."""
    z=.6564-VESSEL.z
    def point(j,rad):
        a=tau*j/N_LID_BOLTS+.27
        return V((rad*cos(a),rad*sin(a),z))
    for j in (1,2):
        start=point(j,.0424)
        end=point(j+1,.0476)
        chord=end-start
        cross=Z.cross(chord).normalized()
        for sign in SIDE:
            points=[]
            for i in range(61):
                u=i/60
                t=9.33*tau*u+.38*sin(u*tau)
                hang=sin(pi*u)
                rise=-.00052*hang+.00023*sin(u*3*pi)
                lead=sign*.00036*(cross*cos(t)+Z*sin(t))
                points.append(start+u*chord+Z*rise+cross*.00073*hang+lead)
            p.line(v,'Lid lockwire',points,.00034,'galvanised' if sign==1 else 'armour',6)
    end=point(3,.04715)
    tail=[end,end+V((-.004,-.002,.0002)),end+V((-.005,-.006,.0007)),
          end+V((-.003,-.008,.00023)),end+V((-.0024,-.009,-.0015))]
    p.line(v,'Turned end',bent(tail,4),.00049,'armour',7)


def dewar(p,yaw):
    """Spun reservoir with a brazed conical shoulder and spun-out mouth."""
    v=p.add(yaw,'Dewar',Matrix.Rotation(-AZ,3,'Z')@VESSEL)
    zd=VESSEL.z
    p.turn(v,'Copper',ZERO,[(r,z-zd) for r,z in SHELL],'copper',N_SHELL,caps=True)
    tool_marks(p,v)
    solder(p,v)
    straps(p,v)
    p.turn(v,'Top joint',Z*(.646-zd),[(.041,-.002),(.0535,-.0006),
           (.053,.0017),(.041,.0017)],'tarnish',108)
    p.turn(v,'Bonnet',Z*(.646-zd),[(.051,.001),(.054,.002),(.054,.007),
         (.053,.008),(.037,.008),(.032,.009),(.029,.011),(.022,.013)],'gold',120,caps=True)
    for k in range(N_LID_BOLTS):
        a=tau*k/N_LID_BOLTS+.27
        p.bolt(v,(.045*cos(a),.045*sin(a),.6539-zd),Z,.0044,'armour')
    lid_wire(p,v)
    # The twisted pair doubles back through an eye under a cover bolt.
    p.plate(v,'Locking tab',(0,0,.65443-zd),
            [(.032,.0014),(.04,.0014),(.0485,.009),(.0488,.014),(.044,.0175),
             (.0401,.016),(.032,.006)],.00109,'armour',.00026)
    p.turn(v,'Wire eye',(.036,.002,.6587-zd),
           [(.0034,-.00071),(.00373,-.0004),(.00373,.00043),
            (.00338,.00072),(.0018,.00072),(.00159,.00051),
            (.00159,-.00044),(.00181,-.00071)],'housing',44,(pi/2,0,.235))
    p.box(v,'Eye foot',(.036,.002,.6556-zd),(.0076,.0014,.0026),'armour',.00032,(0,0,.235))
    return v


def draw_scale(p,b):
    """Fine register at the junction of travelling sleeve and stationary
    barrel. Tarnished cut marks, kept below the value of the pivot scale."""
    pos=1.458
    for k in range(N_VERNIER):
        i=k-N_VERNIER//2
        a=pos+i*tau/N_FLUTES
        r=.06097
        off=V((r*cos(a),r*sin(a),.06685))
        p.line(b,'Helicoid mark',[off,off+Z*(.0053 if i%4==0 else .0031)],
              .000347 if i%4==0 else .000253,'solder',7)
    centre=p.add(b,'Draw datum',rot=(0,0,pos-pi/2))
    p.plate(centre,'Fine index',(0,.058055,.0485),
        [(-.0016,-.004),(.0016,-.004),(0,.0028)],.00031,'residue',0,(pi/2,0,0))
    p.line(centre,'Helicoid mark',[(0,.06095,.056),(0,.06095,.0597)],
        .00036,'residue',6)
    # Isolated high spots where the blackening has rubbed off the flutes.
    for i,z,length in ((-6,.105,.0047),(-2,.097,.0022),(-2,.105,.0026),
                       (-1,.106,.0049),(3,.091,.003),(4,.093,.0021)):
        a=(17+i)*tau/N_FLUTES+.012
        v=V((.063256*cos(a),.063256*sin(a),z))
        p.line(b,'Wear ridge',[v,v+.48*length*Z,v+length*Z],
               [.000056,.00025,.000069],'solder',6)
    # Low reflection break on the shoulder of the fixed barrel.
    p.turn(b,'Barrel joint',ZERO,[(.0578,.041),(.05835,.0414),
                (.05835,.0421),(.0578,.0426)],'housing',92)


def receiver(p,yaw):
    """Inclined baffled receiving barrel, eyepiece lock and short relay."""
    # Bore meets the steering flat at its neutral centre. The low elbow
    # at the other end goes into the horizontal relay beside the dewar.
    elbow=V((-.19,.058,.445))
    axis=(V((0,0,CENTER.z))-elbow).normalized()
    b=p.add(yaw,'Receiver',elbow+.091*axis,rot=Z.rotation_difference(axis).to_euler())
    p.turn(b,'Stop',ZERO,[(.044,-.11),(.06,-.101),(.062,-.077),(.058,-.073),
        (.058,.052),(.061,.055),(.061,.137),(.0607,.139),(.059,.14),(.053,.14),
        (.052,.136),(.052,.05),(.048,.047),(.048,-.10)],'barrel',90)
    for lo,diam,m in [(.031,.063,'armour'),(.060,.0625,'edge'),
                      (.073,.064,'housing'),(.127,.062,'armour')]:
        p.turn(b,'Barrel band',(0,0,lo),[(diam-.001,0),(diam,.001),
                         (diam,.005),(diam-.001,.006),(.057,.006),(.057,0)],m,76)
    # Internal stops, no false disk, no illumination.
    for h in (.081,.099,.119):
        p.turn(b,'Knife edge',(0,0,h),[(.0525,0),(.0525,.0028),(.047,.0002)],'ink',64)
    p.shaft(b,'Sight',(0,0,.046),(0,0,.055),.052,'ink',72,.001)
    p.turn(b,'Draw sleeve',ZERO,[(.060,.082),(.0617,.083),(.0617,.114),
             (.0613,.116),(.060,.117)],'housing',96)
    # Low relief flutes on a single mesh. Round bore and chamfered rack.
    v=[];f=[]
    n=N_FLUTES
    # Small radii on the shoulder of each raised flute. Keep the width
    # and pitch of the ground tool. Only the exposed blackening varies.
    profile=((-.027,.0),(-.015,.907),(-.012,.986),(-.008,1.),
             (.008,1.),(.012,.986),(.015,.907),(.027,.0))
    heights=((.086,.0001),(.08747,.00169),(.08794,.0018),
             (.11076,.0018),(.11124,.00169),(.1127,.0001))
    for j in range(n):
        a=j*tau/n
        k=len(v)
        for h,depth in heights:
            for u,ratio in profile:
                r=.0615+ratio*depth
                v.append((r*cos(a+u),r*sin(a+u),h))
        row=len(profile)
        for i in range(len(heights)-1):
            for q in range(row-1):
                l=k+row*i+q
                f.append((l,l+1,l+row+1,l+row))
    p.mesh(b,'Fluting',ZERO,v,f,'blackening',smooth=True)
    p.turn(b,'Focuser',ZERO,[(.057,.007),(.062,.008),(.063,.010),(.063,.023),
                          (.062,.025),(.057,.025)],'housing',88)
    grip=p.add(b,'Lock datum',rot=(0,0,.43))
    p.shaft(grip,'Boss',(0,.057,.016),(0,.074,.016),.010,'armour',32,.001)
    p.shaft(grip,'Lock ring',(0,.07,.016),(0,.077,.016),.011,'brass',6,.001)
    p.shaft(grip,'Stop',(0,.075,.016),(0,.092,.016),.004,'steel',24,.00051)
    p.shaft(grip,'Bakelite',(0,.085,.016),(0,.099,.016),.0115,'wire',36,.002)
    for i in range(18):
        t=tau*i/18
        p.box(grip,'Flute',(.0112*cos(t),.092,.016+.0112*sin(t)),
                         (.0017,.0098,.0021),'wire',.00049,(0,-t,0))
    # The locking knob has its own trapped slotted head.
    p.shaft(grip,'Lock inset',(0,.0987,.016),(0,.0992,.016),.0062,'steel',26,.0004)
    p.shaft(grip,'Lock pin',(0,.0991,.016),(0,.0996,.016),.00378,'armour',24,.00021)
    p.box(grip,'Pin slot',(0,.09962,.016),(.0072,.00015,.00115),'ink',.00006,(0,.78,0))
    draw_scale(p,b)
    axis=V((cos(2.084),sin(2.084),0))
    screw(p,b,.06085*axis+.12171*Z,axis,.00246,'armour',.49)
    # Uneven pencil witness and hand contact on the lens barrel.
    p.line(b,'Setting',[(.007,.06073,.1176),(.0067,.06078,.121),
                         (.0061,.06082,.1266)],.00059,'ivory',6)
    for k in range(5):
        rub_arc(p,b,.06104,1.14+.064*k,1.37+.053*k,.121+.001*k,
                'armour',.0002,'Draw wear')
    p.shaft(yaw,'Low receiver',(-.19,.058,.125),(-.19,.058,.453),.067,'housing',64,.002)
    p.shaft(yaw,'Receiver foot',(-.19,.058,.124),(-.19,.058,.141),.081,'alloy',64,.002)
    p.turn(yaw,'Casting',(-.19,.058,.445),[(.066,-.021),(.073,-.019),(.074,-.012),
           (.074,.012),(.071,.019),(.061,.031),(.046,.04),(.028,.041)],
           'barrel',64,caps=True)
    p.box(yaw,'Relay',(-.074,.046,.418),(.192,.096,.098),'warm',.004)
    p.box(yaw,'Relay cover',(-.067,.095,.418),(.149,.007,.078),'housing',.004)
    for k in SIDE:
        for m in SIDE:
            p.bolt(yaw,(-.067+.059*k,.098,.418+.027*m),Y,.005,'armour')
    p.shaft(yaw,'Cap',(-.056,.096,.418),(-.056,.119,.418),.027,'barrel',36,.002)
    p.shaft(yaw,'Cap rim',(-.056,.116,.418),(-.056,.121,.418),.019,'armour',36,.001)
    # Low mounting bolts of the input tube.
    for i in range(4):
        t=i*pi/2+.55
        p.bolt(yaw,(-.19+.074*cos(t),.058+.074*sin(t),.141),Z,.0055)


def thread(p,parent,r,z0,z1,pitch=.0016,mat='edge'):
    """Exposed end of the threaded stock. A helical crest with rounded flanks."""
    pts=[]
    for i in range(1+int(24*(z1-z0)/pitch)):
        a=tau*i/24
        pts.append((r*cos(a),r*sin(a),z0+i*pitch/24))
    p.line(parent,'Thread crest',pts,.295*pitch,mat,5)


def pipe_union(p,parent,start,direction,size=1.,cap=False):
    o=p.add(parent,'Union',start,rot=V(direction).to_track_quat('Z','Y').to_euler())
    o.scale=(size,)*3
    p.turn(o,'Compression fitting',ZERO,[(.018,-.009),(.021,.0004),
           (.021,.003),(.019,.005),(.018,.008),(.018,.017),(.016,.018),
           (.012,.018),(.012,.054),(.011,.055)],'oxide' if cap else 'tarnish',
           76 if cap else 36,caps=True)
    p.shaft(o,'Ring',(0,0,.013),(0,0,.0188),.0198,'edge',40,.001)
    nut=p.shaft(o,'Flare nut',(0,0,.0184),(0,0,.034),.022,
                'union brass' if cap else 'brass',6,.0011)
    nut.rotation_euler.z=p.rng.uniform(.18,.41)
    if cap:
        # Witnesses lie on one flat with the nut's own origin and rotation.
        reach=.022*cos(pi/6)
        tool=p.add(nut,'Jaw witness',rot=(0,0,2*pi/3))
        for dx,dz,l,w,angle in ((-.007,.0012,.0049,.00061,-1.07),
                               (-.0062,.0025,.0043,.00057,-1.22),
                               (.008,-.004,.0031,.00134,-.322)):
            scrape(p,tool,(dx,reach+.00002,dz),l,w,angle,'braze')
    p.shaft(o,'Slip ring',(0,0,.0337),(0,0,.036),.018,'armour',40,.00047)
    thread(p,o,.01205,.036,.047,.00175)
    p.turn(o,'Cap',ZERO,[(.014,.046),(.016,.047),(.016,.057),
                         (.015,.059),(.011,.060)],'brass',44,caps=True)
    p.shaft(o,'Sealing tip',(0,0,.059),(0,0,.061),.0105,'barrel',36,.00052)
    if cap:
        for j in range(24):
            a=j*tau/24
            p.box(o,'Knurl',(.0159*cos(a),.0159*sin(a),.052),
                  (.00166,.002,.009),'brass',.00042,(0,0,a))
        # Lockwire tab left behind on the final cap.
        p.box(o,'Loop',(-.016,0,.051),(.012,.004,.009),'brass',.00054)
        for j in range(2):
            wire=bent([(-.019,-.001,.050),(-.027,.005,.045),(-.039,.011,.031),
                       (-.041,.020,.008),(-.0353,.0236,-.0015),(-.0327,.0257,-.0039),
                       (-.031,.0274,-.0018),(-.0342,.0256,.0026),(-.036,.0246,.0055)],5)
            for k,pt in enumerate(wire):
                pt.y+=.0006*(-1)**j*cos(k*1.41)
                pt.x+=.00065*(-1)**j*sin(k*1.41)
            p.line(o,'Safety wire',wire,.00052,'armour',6)
    return o


def piping(p,v):
    top=V((0,0,.657-VESSEL.z))
    pipe_union(p,v,top,(-.09,.12,1),.85,True)
    pipe_union(p,v,(.096,.090,.089),(.728,.684,0),.76)
    pipe_union(p,v,(-.063,.114,.008),(-.45,.9,0),1.07)
    pipe_union(p,v,(-.117,.059,-.058),(-.90,.435,0),.81)


def clamp_tail(p,t,first):
    """Short, curled overlap of plated strip coming out of the drive."""
    v=[]
    f=[]
    size=9 if first else 7
    def radius(a):
        return .03461+.00206*(a/(.29+size*.079))**4
    for k in range(2*size+1):
        a=.29+.0395*k
        cut=.0019 if k==2*size else 0
        r=radius(a)
        for w,h in ((0,.0116+cut),(.00058,.0116+cut),
                    (.00058,.0239-cut),(0,.0239-cut)):
            v.append((-(r+w)*sin(a),(r+w)*cos(a),h))
        if k:
            i=k*4
            for j in range(4):
                nxt=(j+1)%4
                f.append((i-4+j,i-4+nxt,i+nxt,i+j))
    f.append((3,2,1,0))
    f.append(tuple(range(len(v)-4,len(v))))
    tail=p.mesh(t,'Band tail',ZERO,v,[face[::-1] for face in f],'armour',smooth=True)
    tail.data.set_sharp_from_angle(angle=.68)
    for i in range(size):
        a=.328+i*.079
        r=radius(a)+.00055
        p.box(t,'Band notch',(-r*sin(a),r*cos(a),.0179),
              (.00104,.00038,.00845),'housing',.00012,(0,.19,a))


def worm_pressing(p,t):
    """Rolled edges of the worm case and the two folded feet at its base."""
    for side in SIDE:
        end=p.add(t,'Worm roll',(side*.01027,.039,.0178),rot=(0,side*pi/2,0))
        p.turn(end,'Rolled edge',ZERO,[(.0051,-.0013),(.00558,-.00092),
              (.00574,-.00064),(.00562,.00025),(.00537,.00061),
              (.00495,.00073),(.0042,.00061),(.004,.00036),(.004,-.0013)],
              'galvanised' if side<0 else 'edge',30)
        pts=[(-.0068,.03447),(-.00651,.0384),(-.00561,.0401),
             (-.00448,.04127),(-.0038,.04107),(-.00495,.0397),
             (-.00572,.03818),(-.0061,.03447)]
        p.plate(t,'Pressing',(0,0,.0178),[(side*x,y) for x,y in pts],.0159,
                'galvanised',.00018,(0,pi/2,0))
    # A short exposed turn of the worm, then the actual slot across
    # the flats of the drive. One edge has picked up a fine burr.
    d=p.add(t,'Drive',(-.013,.039,.0178),rot=(0,-pi/2,0))
    thread(p,d,.00357,-.0021,-.00027,.00134,'edge')
    p.turn(d,'Thrust face',ZERO,[(.00371,-.00062),(.00483,-.00044),
                (.00512,-.00027),(.00515,.00021),(.00491,.00046),
                (.00363,.00045)],'bronze',30)
    land=[(.00059,-.00419),(.0024,-.00419),(.00486,0),(.0024,.00419),(.00059,.00419)]
    for sign in SIDE:
        p.plate(d,'Driver cheek',(0,0,.00548),[(x*sign,y) for x,y in land],.00111,
                'galvanised',.00017,(0,0,pi/2))
    p.line(d,'Burr',[(.0021,.00069,.006),(.00365,.00065,.00605),(.004,.00077,.006)],
           [.00013,.000221,.00004],'edge',6)


def hose_clamp(p,parent,pos,d,first):
    """Moulded PVC cuff, plated worm band, embossed rack and drive head."""
    ex=Y.cross(d).normalized()
    ey=d.cross(ex).normalized()
    q=Matrix((ex,ey,d)).transposed().to_euler()
    a=p.add(parent,'Cuff',pos,rot=q)
    sleeve=[(.032,-.006),(.034,-.0053),(.0348,-.0046),(.035,-.0036),
          (.035,-.0018),(.03455,-.00125),(.034,.0001),(.034,.004),
          (.03476,.0077),(.03482,.0092),(.0345,.0103),(.033,.0116),
          (.033,.024),(.0347,.0257),(.03484,.0274),(.0345,.029),
          (.034,.034),(.0336,.036),(.032,.0383),(.030,.039),(.029,.039),(.029,-.006)]
    p.turn(a,'Sleeve',ZERO,sleeve,'pliable',68 if first else 44)
    if first:
        # Thin mould parting line on the unturned land of the rubber,
        # pinched right down under the stainless drive.
        th=1.326
        points=[(cos(th)*r,sin(th)*r,z) for r,z in sleeve[1:-2]]
        p.line(a,'Mould flash',points,.00021,'sleeve',6)
    strap=p.add(a,'Retaining band',(.00042,-.00049,-.00023) if first else ZERO,
                rot=(-.027,-.023,0) if first else None)
    p.turn(strap,'Hose clamp',ZERO,[(.033,.011),(.034,.011),(.03425,.0114),
           (.03425,.0241),(.0338,.0247),(.0328,.0247)],'edge',68)
    # Tail exits the worm housing and lies slightly away at the cut end.
    t=p.add(strap,'Worm datum',rot=(0,0,-.067 if first else -.32))
    for j in range(N_BAND_SLOTS):
        angle=-.26-j*.079
        radius=.03433
        p.box(t,'Band notch',(-radius*sin(angle),radius*cos(angle),.018),
              (.00128,.00047,.0087),'armour',.00016,(0,.18,angle))
    clamp_tail(p,t,first)
    p.box(t,'Anchor ear',(0,.03475,.0178),(.021,.0041,.0156),'armour',.001)
    p.shaft(t,'Worm housing',(-.011,.039,.0178),(.011,.039,.0178),.0054,'edge',30,.0012)
    p.shaft(t,'Thread',(-.014,.039,.0178),(.013,.039,.0178),.0035,'armour',22,.00024)
    p.shaft(t,'Worm nut',(-.018,.039,.0178),(-.013,.039,.0178),.005,'armour',6,.00035)
    p.box(t,'Driver',(-.018,.039,.0178),(.00013,.0011,.0084),'wire',.000055,(0 if first else .49,0,0))
    if first: worm_pressing(p,t)


def loop_curve(start,d,end):
    # Cubic centreline, tangent to both metal stubs. A partial turn in depth
    # lets the lower bight droop back past the wide crossing on its own plane.
    a=start+.024*d
    b=V((.439,.005,.668))
    c=V((.530,.052,.503))
    g=V((.363,.153,.274))
    k=V((.212,.226,.368))
    l=end+Z*.064
    path=[a]
    def bez(u,v,w,samples=72):
        o=path[-1]
        for j in range(1,samples+1):
            t=j/samples
            path.append(o*(1-t)**3+3*u*t*(1-t)**2+3*v*t*t*(1-t)+w*t**3)
    bez(a+.06*d,b-V((.042,.006,.0)),b)
    bez(b+V((.064,.009,.0)),c-V((.002,.025,-.106)),c)
    bez(c+V((.002,.032,-.136)),g+V((.087,-.016,0)),g)
    bez(g-V((.091,-.017,0)),k+V((.044,-.065,0)),k)
    bez(k+V((-.072,.106,0)),l+Z*.125,l)
    bez(l-Z*.012,l-Z*.026,end+Z*.024,20)
    return path


def corrugation(p,parent,path):
    # Sample by arc length. Round the crown of each rib, pinch its root
    # and let the inside of each turn gather in shorter folds.
    ls=[0.]
    for a,b in zip(path,path[1:]): ls.append(ls[-1]+(a-b).length)
    def at(u):
        s=max(0,min(ls[-1],u))
        j=max(0,min(bisect.bisect(ls,s)-1,len(ls)-2))
        return path[j].lerp(path[j+1],(s-ls[j])/(ls[j+1]-ls[j]))
    rings=round(ls[-1]/HOSE_PITCH)
    n=HOSE_SIDES
    # Preserve the pitch, seams, rib count and loaded arc at full density.
    # Below the field of view the return only needs six steps per fold.
    full=round(rings*.316)
    sections=[j+k/(HOSE_DIVS if j<full else 6)
              for j in range(rings) for k in range(HOSE_DIVS if j<full else 6)]
    sections.append(rings)
    steps=len(sections)-1
    verts=[]
    faces=[]
    weights=[]
    gather=[]
    seam=[]
    bends=[]
    ref=Y
    for i,section in enumerate(sections):
        phase0=tau*section
        phase0-=.169*sin(phase0)  # put more facets on the exposed land
        u=phase0/(tau*rings)
        s=ls[-1]*u
        # A small change of pitch from compression by the two rigid clips.
        s+=.00115*sin(21*u)+.00052*sin(64*u)
        # A pair of compressed pleats where the hose was pushed onto the barb.
        s+=.00348*math.exp(-((u-.062)/.013)**2)-.00292*math.exp(-((u-.078)/.012)**2)
        s+=.00205*math.exp(-((u-.148)/.009)**2)-.00168*math.exp(-((u-.163)/.013)**2)
        c=at(s)
        t=(at(s+.0017)-at(s-.0017)).normalized()
        right=t.cross(ref).normalized()
        ref=right.cross(t).normalized()
        # Vary both ovality and the local rib phase. No two arcs silhouette alike.
        pinch=(.065*math.exp(-((u-.10)/.046)**2)+.039*math.exp(-((u-.157)/.018)**2)+
               .052*math.exp(-((u-.59)/.046)**2))
        sine=sin(13.8*u+.21)
        w=min(1,max(0,(u-.036)/.91))
        weights.append(1-w*w*(3-2*w))
        bends.append(sin(pi*min(1,max(0,(u-.041)/.248)))**2)
        for j in range(n):
            a=tau*j/n
            phase=phase0+.271*sin(3*a+9*u)+.104*sin(7*a+14*u)
            phase+=.87*sin(2*a-.58)*math.exp(-((u-.154)/.016)**2)
            ridge=cos(phase)
            # The crowns flatten against the hand. The wire stiffener extends
            # down the side with a little less curvature than the free skin.
            rr=.03172+.00264*ridge+(.000036+.000124*cos(36*u))*cos(2*phase-.13)
            flat=math.exp(-((u-.078)/.016)**2)*math.exp(-((cos(a)-.93)/.32)**2)
            rr-=flat*(.00187+.00132*ridge)
            gather.append(.162*(1-ridge)**1.93+.219*math.exp(-46*min(1-u,u)))
            seam.append(sin(a+.2448+.123*sin(14*u)+.052*sin(55*u)))
            shape=1.+.0082*sin(3*a+18*u)+.0044*sin(6*a-28*u)+.006*sine
            rr*=shape*(1-pinch*cos(2*a-.24))
            # Feather the root into the unpleated ends inside the cuffs.
            rr=.0305+(rr-.0305)*min(1,max(0,(section-.97)/1.07),(steps-i)/15)
            verts.append(c+rr*(ref*cos(a)+right*sin(a)))
        if i:
            k=(i-1)*n
            faces.extend((k+j,k+(j+1)%n,k+n+(j+1)%n,k+n+j) for j in range(n))
    import numpy as np
    ob=p.mesh(parent,'Hose',ZERO,verts,faces,'conduit',smooth=True)
    rest=ob.data.attributes.new(TAG+'As laid','FLOAT_VECTOR','POINT')
    rest.data.foreach_set('vector',np.asarray(verts,dtype=np.float32).reshape(-1))
    strength=ob.data.attributes.new(TAG+'Gather','FLOAT','POINT')
    strength.data.foreach_set('value',np.asarray(gather,dtype=np.float32))
    mould=ob.data.attributes.new(TAG+'Split','FLOAT','POINT')
    mould.data.foreach_set('value',np.asarray(seam,dtype=np.float32))
    return ob,weights,bends


def flex_hose(ob,weights,bends):
    # Relative shapes add. Small-angle error at the clamp is under .12 mm.
    ob.shape_key_add(name='Rest')
    tr=ob.shape_key_add(name='Travel')
    az=ob.shape_key_add(name='Azimuth')
    give=ob.shape_key_add(name='Take up slack')
    pleat=ob.shape_key_add(name='Loaded bend')
    key=ob.data.shape_keys
    key.name=TAG+'Hose'
    offset=Matrix.Rotation(-AZ,3,'Z')@V((.012,0,0))
    import numpy as np
    # One bulk update per shape, independently of dependency graph size.
    n=len(ob.data.vertices)
    w=np.repeat(np.array(weights,dtype=np.float32),HOSE_SIDES).reshape(n,1)
    fold=np.repeat(np.array(bends,dtype=np.float32),HOSE_SIDES).reshape(n,1)
    coords=np.empty((n,3),dtype=np.float32)
    ob.data.vertices.foreach_get('co',coords.reshape(-1))
    spin=np.column_stack((-coords[:,1],coords[:,0],np.zeros(n,dtype=np.float32)))
    for block,delta in (
        (tr,np.asarray(offset,dtype=np.float32)*w),
        (az,spin*radians(1.5)*w),
        (pleat,np.array([-.00309,.0014,.00485],dtype=np.float32)*fold),
        (give,np.array([-.0014,.0027,.0033],dtype=np.float32)*np.sin(pi*w))):
        block.data.foreach_set('co',(coords+delta).reshape(-1))
    for block,values in [(tr,[(f,x/12) for f,x in TRAVEL]),
                         (az,[(f,v/1.5) for f,t,v in TRIM]),
                         (pleat,[(f+7,-x/12) for f,x in TRAVEL]),
                         (give,[(f+4,-x/12) for f,x in TRAVEL])]:
        block.slider_min=-1.
        for f,value in values:
            block.value=value
            block.keyframe_insert(data_path='value',frame=f)
    base.sequence(key)


def outlet_joint(p,o):
    """Capillary fillet. Each generatrix lands on the rolled sheet, so
    the bead climbs the side of the outlet where the shell curves away."""
    basis=o.rotation_euler.to_matrix()
    rng=random.Random(SEED+101)
    def landing(root):
        lo,hi=-.025,.017
        for _ in range(13):
            h=(lo+hi)*.5
            q=root+h*OUTLET_AXIS
            rad=shell_radius(q.z)
            if math.hypot(q.x,q.y)>rad: hi=h
            else: lo=h
        return (lo+hi)*.5
    verts=[]; faces=[]
    profile=((1,-.00033),(.92,.00013),(.77,.00037),(.46,.00051),
             (.25,.00092),(.11,.00164),(-.12,.00214))
    stride=len(profile)
    for i in range(N_BRAZE):
        a=tau*i/N_BRAZE
        direction=V((cos(a),sin(a),0))
        radial=basis@direction
        spread=.00274+.00049*cos(4*a+.34)+.0003*sin(23*a)+rng.uniform(-.00026,.00031)
        high=1+.24*sin(8*a)+.13*cos(19*a)
        for k,(u,v) in enumerate(profile):
            r=.039+spread*u
            h=landing(OUTLET+r*radial)+v*high+rng.uniform(-.000076,.000076)
            verts.append(direction*r+Z*h)
            if k:
                j=i*stride+k
                l=(i+1)%N_BRAZE*stride+k
                faces.append((j-1,l-1,l,j))
    p.mesh(o,'Outlet braze',ZERO,verts,faces,'braze',smooth=True)


def hose(p,root,yaw):
    fixed=p.add(root,'Line',rot=(0,0,AZ))
    # Outlet is brazed into the spun shoulder above the top strap.
    d=OUTLET_AXIS
    shoulder=Matrix.Rotation(-AZ,3,'Z')@VESSEL+OUTLET
    start=shoulder+d*.054
    o=p.add(yaw,'Brazed neck',shoulder,rot=d.to_track_quat('Z','Y').to_euler())
    p.turn(o,'Outlet',ZERO,[(.035,-.018),(.039,-.011),(.039,.0018),(.036,.006),
                   (.033,.007),(.0312,.0082),(.0303,.0093),(.030,.011),
                   (.030,.045),(.031,.046),(.031,.061)],'brass',96,caps=True)
    outlet_joint(p,o)
    p.turn(o,'Spun collar',ZERO,[(.039,.0001),(.040,.001),(.038,.006),
                 (.034,.007),(.033,.005),(.037,-.004)],'tarnish',96)
    p.shaft(o,'Ferrule',(0,0,.034),(0,0,.039),.0315,'armour',52,.00048)
    end=V((.167,.492,.138))
    p.shaft(fixed,'Return',(.167,.492,.035),end+Z*.007,.039,'armour',32,.002)
    p.box(fixed,'Return shoe',(.167,.485,.057),(.071,.088,.037),'rack',.003)
    hose_clamp(p,yaw,start,d,True)
    hose_clamp(p,fixed,end,Z,False)
    hose_mesh,weights,bends=corrugation(p,fixed,loop_curve(start,d,end))
    flex_hose(hose_mesh,weights,bends)


def leads(p,yaw):
    """Five jacketed conductors from the rear bearing to a socket under the stage.
    Parallel transport the bundle around the bend and lace it in twine."""
    axis=V((0,cos(.591),-sin(.591)))
    start=PIVOT+V((-.350,.042,-.028))+axis*.007
    socket=p.add(yaw,'Connector',start,rot=axis.to_track_quat('Z','Y').to_euler())
    p.turn(socket,'Wire socket',ZERO,[(.015,-.004),(.016,.003),(.014,.005),
          (.014,.027),(.013,.030),(.012,.039),(.013,.041),(.013,.047),(.011,.048)],
          'armour',44,caps=True)
    p.shaft(socket,'Coupling',(0,0,.008),(0,0,.021),.018,'edge',8,.001)
    p.shaft(socket,'Cork seal',(0,0,.046),(0,0,.053),.011,'rubber',32,.001)
    for h in (.028,.036,.042):
        p.shaft(socket,'Ferrule rib',(0,0,h),(0,0,h+.0019),.014,'barrel',36,.0005)
    # Spring guard takes the load at the plug instead of the solder joints.
    p.turn(socket,'Taper bushing',ZERO,[(.011,.050),(.0117,.051),(.0117,.053),
        (.0105,.054),(.0104,.058),(.0101,.060),(.0092,.060),(.009,.050)],'wire',40)
    spring=[]
    for k in range(217):
        n=k/36
        phase=n*tau
        r=.01078-.00044*min(1,n/5)
        h=.05355+.00154*n+.00011*n*n
        spring.append((r*cos(phase),r*sin(phase),h))
    p.line(socket,'Cable guard',spring,.000825,'armour',8)
    # Cable passes in front of the cheek, held clear of both moving axes.
    end=V((-.292,-.066,.157))
    controls=[start+.05*axis, start+.071*axis, (-.363,.122,.755),
        (-.367,.135,.689),(-.333,.118,.612),(-.278,.045,.537),
        (-.262,-.013,.457),(-.279,-.048,.321),(-.293,-.066,.219),end]
    pts=bent(controls,7)
    dirs=[]
    first=X
    for j,pt in enumerate(pts):
        t=(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
        second=t.cross(first).normalized()
        first=second.cross(t).normalized()
        dirs.append((first,second,t))
    for i in range(N_LEADS):
        cable=[]
        for j,(pt,(x,y,t)) in enumerate(zip(pts,dirs)):
            a=tau*i/N_LEADS+j*.025+.15*sin(j*.34)
            radius=.0062+.0013*sin(j*.081)**2+.00054*sin(j*.354+i)
            cable.append(pt+(cos(a)*x+sin(a)*y)*radius)
        p.line(yaw,'Laced harness',cable,WIRE_RADIUS[i],
               WIRE_FINISH[i],10)
    for j in LACING:
        x,y,t=dirs[j]
        pt=pts[j]
        for m in (0,1):
            loop=[]
            for k in range(32):
                a=tau*k/32
                r=.0097+.0014*sin(j*.081)**2
                loop.append(pt+t*(m-.5)*.0016+(x*cos(a)+y*sin(a))*r)
            p.line(yaw,'Lacing',loop,.00108,'sleeve' if j!=24 else 'wire',6,True)
        if j==11:
            # A short tied-off end on the operator side of the first lashing.
            u,v=(.848*y-.53*x),(-.848*x-.53*y)
            core=pt+u*.0103
            for sign in SIDE:
                tail=[core-u*.001,core+v*.0012*sign+t*.0009*sign,
                      core+u*.0024-t*.0013*sign,core-v*.0019*sign+u*.0014,
                      core-v*.0022*sign+t*.003,
                      core-v*.0034*sign+u*.0018+t*(.007 if sign==1 else .0049)]
                p.line(yaw,'Tying ends',bent(tail,5),.00072,'sleeve',7)
        if j==35:
            knot=[pt+y*.009,pt+y*.014+x*.002,pt+y*.012-x*.002,pt+y*.01+t*.001,
                  pt+y*.016,pt+y*.018+V((-.001,.0001,-.010))]
            p.line(yaw,'Loose end',bent(knot,4),.001,'sleeve',6)
    p.shaft(yaw,'Wire socket',end-Z*.048,end+Z*.002,.017,'armour',28,.001)
    p.shaft(yaw,'Strain relief',end-Z*.013,end+Z*.015,.012,'rubber',20,.001)
    p.shaft(yaw,'Collar',end-Z*.016,end-Z*.005,.02,'edge',6,.001)


def build():
    """Add the PARIS station to the current scene in a single collection."""
    p=Shop()
    root=p.add(None,'Station',ORIGIN)
    slide,yaw,gyro,face=mount_axes(p,root)
    flat(p,face)
    cell(p,face)
    yoke(p,yaw,gyro)
    sector(p,yaw,gyro)
    gyro_can(p,yaw)
    frame(p,root)
    cabinet(p,root)
    table(p,root,slide)
    rack_drive(p,root,slide)
    v=dewar(p,yaw)
    receiver(p,yaw)
    piping(p,v)
    hose(p,root,yaw)
    leads(p,yaw)
    p.consolidate()
