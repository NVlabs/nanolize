"""Gando 001, dry lacquer and the three single roof windows.

Coordinates below are metres in base's apron frame. Hand contact on the
clover is untouched. The paint has shading relief only. The jet is
static except the cotton snag. Real lamp and camera motion move the glints.
"""
import random
from math import exp, floor, asin, cos, sin, atan2, sqrt, pi, tau, hypot, radians, ceil

import bpy
from mathutils import Vector

import shared
import base

ID = 'BACK'
SEED = 73630
SIDES = ((-1, 'Port'), (1, 'Starboard'))

# Single roof stations. Index into base.CROWN_X, shared part, wipe phase.
PORTS = ((0, 'QMC', .23), (2, 'IAP', -.36), (3, 'LANL', .59))
DEPTH = {0:.024, 2:.029, 3:.023}
# Offset of the milling land beyond the clear radius in mm, outer roughness.
# The short far return is clear of the main beam, so the polish matters.
# Indexing of individual lands is deliberate. The facets at the port
# edge have normals near the bisectors of the lamp and the S3 track.
# Their clocks differ by fractions of a tool step.
TURN = {'QMC':(8.903,.196,-1.22), 'IAP':(9.030,.178,1.42), 'LANL':(9.104,.123,-.75)}
LAND_FACETS = 96
BED_FACETS = 144
PORT_WIPES = 4

# Access lids, then the overwing working areas. Pairs index lid and head.
LIDS = (39.13, 40.19)
LATCH_XY = ((-.118,-.110),(0.,-.110),(.118,-.110))
SLOT_AZIMUTH = ((.08,-.07,.11),(.021,.14,-.105))
SLIPS = ((1,2),(1,0))
WITNESSES = ((0,1),(1,2),(1,0))
SERVICE_PANELS = {-1:(36.885,2.96),1:(37.046,2.94)}
FILLET_ROWS = 272
WING_JOINTS = (29.41,31.73,35.90,40.05,42.19)
RINGS = ((33.95,2.944,.109),(34.925,2.944,.109),(40.775,2.944,.138))
STOCK_COVERS = ((13,1.96),(14,3.47),(15,1.96),(16,3.47),(16,1.96),
                (17,1.96),(21,1.96),(22,1.96),(23,1.96),(21,3.47))
WALK_COVERS = ((18,1.96),(18,3.47),(19,1.96),(19,3.47),(20,3.47))
# One key is cropped by the 39.80 lid. Three scuffed tips on the walk.
COVER_KEY = 34
WORN_DASHES = {-1:(41,),1:(7,25)}

# Light work on the lacquer. Xs match the frame beads in shared._loft.
SEAM_T = .565
FRAMES = (28.39,31.58,34.79,37.98,41.18,44.38)
HEAD_PITCH = .055
# flank, transverse offset, start, counts, interruptions at fair paint
RUNS = ((-1,-.023,31.829,49,((6,10),(28,37))),
        (-1, .023,35.011,51,((4,8),(24,38))),
        (-1,-.023,38.027,54,((11,14),(35,51))),
        ( 1, .022,33.714,70,((7,12),(20,27),(45,59))))
DIRT_AT = (46,13,21,62)
TRAILS = ((34.79,-.796,.113),(37.98,.320,.080),(41.18,-.414,.151))
PATCH_WIPES = 7
SCUFFS = ((34.01,-.223,-1.82),(39.04,-.269,-1.53))
HAIRLINES = ((33.19,-.18,.037,.080),(33.21,-.155,.032,.068),
             (35.86,-.412,.026,.092),(35.874,-.385,.011,.043),
             (37.69,-.28,-.019,.120))

# Keep these together for tuning the spray in a 100% S4 crop.
FRAME_SET = .00134
PRESS_DEPTH = .00426
SPRAY_SCALE = 797.                 # inverse metres
SPRAY_RELIEF = .000035
PRIMER_SCALE = 336.
ARC_RELIEF = .276
ARC_TONE = .571
SPRAY_VALUE = .171                 # linear change per unit noise
WHITE = shared._linear(shared.ENAMEL)


def jet(name):
    return bpy.data.objects[base.PREFIX + '.' + name]


def private(ob, label, index=0):
    """Only replace this object's slot. The template materials are shared."""
    m = ob.data.materials[index].copy()
    m.name = ID+'_'+label
    ob.data.materials[index] = m
    return m


def metal(label, color, rough, metallic=0., coat=0.):
    m = bpy.data.materials.new(ID+'_'+label)
    m.use_nodes = True
    m.diffuse_color = shared._linear(color)
    p = bsdf(m)
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = .224
    return m


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


class Shader:
    """Small node helpers. Keep outputs editable on the material itself."""
    def __init__(self, m):
        self.tree = m.node_tree
        self.p = bsdf(m)
        for n in list(self.tree.nodes):
            if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'):
                self.tree.nodes.remove(n)
        self.p.location = (260,350)
        next(n for n in self.tree.nodes if n.type=='OUTPUT_MATERIAL').location=(630,350)
        self.xyz = self.node('TexCoord', 'Metres', (-1820,50)).outputs['Object']

    def link(self, n, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, n.inputs[socket])
        else:
            n.inputs[socket].default_value = value

    def node(self, typ, label, pos, *args, **kwargs):
        n = self.tree.nodes.new('ShaderNode'+typ)
        n.label = label
        n.location = pos
        for k,v in kwargs.items():
            setattr(n,k,v)
        for k,v in enumerate(args):
            self.link(n,k,v)
        return n

    def noise(self, label, pos, scale, detail, co=None, rough=.5):
        n = self.node('TexNoise',label,pos,self.xyz if co is None else co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return n.outputs['Fac']

    def math(self, op, pos, *args):
        return self.node('Math','',pos,*args,operation=op).outputs[0]

    def vec(self, op, pos, *args):
        return self.node('VectorMath','',pos,*args,operation=op).outputs[0]

    def remap(self, label, pos, a, low, high, frm=0., to=1.):
        return self.node('MapRange',label,pos,a,frm,to,low,high).outputs[0]

    def bump(self, label, pos, field, strength, distance, normal=None):
        n = self.node('Bump',label,pos)
        for key,v in (('Height',field),('Strength',strength),('Distance',distance),('Normal',normal)):
            if v is not None:
                self.link(n,key,v)
        return n.outputs[0]

    def to(self, target, source):
        self.link(self.p,target,source)


def buff(g,grain,close):
    """Very small changes of gloss and tooth following a curved rub.
    One off-axis origin keeps the polish from drawing circles around the
    panes. This is shading in the lacquer only. Dust lives in GLASS."""
    d = g.vec('SUBTRACT',(-1998,1571),g.xyz,
              (base.CLOVER_X-.084,.057,base.RADIUS))
    r = g.node('VectorMath','',(-1772,1585),d,operation='LENGTH').outputs['Value']
    nap = g.node('TexNoise','Cotton',(-1546,1546),noise_dimensions='1D')
    tremor = g.noise('Wrist',(-2194,2232),73.,1.74)
    sweep = g.math('MULTIPLY_ADD',(-1778,1860),tremor,.000768,r)
    g.link(nap,'W',sweep)
    g.link(nap,'Scale',568.)
    g.link(nap,'Detail',1.18)
    f = g.remap('Combed',(-1297,1514),nap.outputs[0],0.,1.,.604,.77)
    pad = g.noise('Pressure falloff',(-1540,1977),88.,1.80)
    pressure = g.remap('Pressure',(-1283,1942),pad,0.,1.,.415,.637)
    hand = g.remap('Worked area',(-1274,2266),r,1.,0.,.223,.337)
    press = g.math('MULTIPLY',(-1031,1925),pressure,hand)
    streak = g.math('MULTIPLY',(-837,1698),press,f)
    visible = g.math('MULTIPLY',(-663,1438),streak,close)
    height = g.math('MULTIPLY_ADD',(-484,1333),visible,-ARC_RELIEF,grain)
    return height,visible


def cloth_track(g,close):
    """One oblique, curved pass of old polishing compound in the lacquer.
    Only in the macro view. Map distance from a point outside the crop
    across the nap, distance along the old stroke along it. The mask dies
    away before it can repeat. All dust and moving deposits belong to IR."""
    import assets
    img=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'), check_existing=False)
    img.name=ID+'_Buffing film'
    img.colorspace_settings.name='Non-Color'
    local=g.vec('SUBTRACT',(-2534,2981),g.xyz,(base.CLOVER_X,.0,base.RADIUS))
    grip=g.vec('ADD',(-2311,3015),local,(-.219,.338,0.))
    r=g.node('VectorMath','Radius',(-2089,3004),grip,operation='LENGTH').outputs['Value']
    a=g.node('VectorMath','Stroke',(-2089,2708),local,(.84,.545,0.),operation='DOT_PRODUCT').outputs['Value']
    off=g.math('MULTIPLY_ADD',(-1833,3010),r,2.05,-.314)
    along=g.math('MULTIPLY_ADD',(-1833,2704),a,1.885,.542)
    uv=g.node('CombineXYZ','Wrist',(-1553,2835),off,along,0.).outputs[0]
    tex=g.node('TexImage','Lap',(-1303,2862),uv,image=img,extension='EXTEND')
    span=g.node('VectorMath','Extent',(-1750,3417),local,operation='LENGTH').outputs['Value']
    fade=g.remap('Old polish',(-1255,3417),span,1.,0.,.175,.251)
    limit=g.math('MULTIPLY',(-967,3378),close,fade)
    wrinkles=g.remap('Nap',(-919,2726),tex.outputs[0],-.185,.815,.038,.411)
    return g.math('MULTIPLY',(-701,2674),wrinkles,limit)


def barrel_variation(g,split,sheen,rough):
    """Subtle colour differences at three sheet boundaries in S3.
    Return the same enamel on the forebody, including the cheek."""
    x,y,z=split.outputs[:3]
    def between(a,b,v,u):
        lo=g.remap('Sheet begins',(u,-2100),v,0.,1.,a-.002,a+.002)
        hi=g.remap('Sheet ends',(u,-2422),v,1.,0.,b-.002,b+.002)
        return g.math('MULTIPLY',(u+180,-2170),lo,hi)
    top=between(-SEAM_T,SEAM_T,y,-2270)
    port=g.remap('Near',( -2260,-2700),y,1.,0.,-SEAM_T-.002,-SEAM_T+.002)
    first=between(31.58,34.79,x,-1850)
    mid=between(34.79,37.98,x,-1430)
    aft=between(37.98,41.18,x,-1010)
    light=g.remap('Above the band',(-1779,-2839),z,0.,1.,.55,.642)
    warm=g.math('MULTIPLY',(-1779,-2665),first,port)
    fresh=g.math('MULTIPLY',(-1307,-2659),mid,top)
    cool=g.math('MULTIPLY',(-936,-2668),aft,top)
    tint=g.node('MixRGB','Older shoulder',(-1448,-2959),warm,
                 (1.,1.,1.,1.),(.989,.968,.927,1.)).outputs[0]
    tint=g.node('MixRGB','Over the clover',(-1186,-2959),fresh,tint,
                 (1.025,1.027,1.034,1.)).outputs[0]
    tint=g.node('MixRGB','Aft of the lab',(-916,-2959),cool,tint,
                 (.944,.953,.961,1.)).outputs[0]
    tint=g.node('MixRGB','Spray limits',(-619,-2963),light,(1.,1.,1.,1.),tint).outputs[0]
    value=g.vec('MULTIPLY',(-185,-2805),tint,sheen)
    variation=g.math('MULTIPLY_ADD',(-458,-2391),fresh,.008,rough)
    variation=g.math('MULTIPLY_ADD',(-229,-2391),cool,.024,variation)
    return value,g.node('MixRGB','Fair in',(-2,-2418),light,rough,variation).outputs[0]


def enamel():
    """The shell is the lead's semi-gloss sprayed lacquer. Long shallow
    press marks bend a reflection a fraction of a degree. They don't move
    the surface at the hand. Fine spray and micro-abrasion resolve in S4."""
    m = private(jet('Monocoque'), 'Sprayed enamel')
    g = Shader(m)
    g.xyz.node.location=(-2290,13)
    # First coat, wiped along the aircraft. Long strokes in groups.
    draw = g.vec('MULTIPLY',(-2010,3),g.xyz,(17.,90.,87.))
    fibres = g.vec('MULTIPLY',(-2010,-294),g.xyz,(35.,1515.,1365.))
    wipe = g.noise('Under the buff',(-1765,205),1.,2.14,draw,.39)
    fibre = g.noise('Fine nap',(-1765,-179),1.,1.2,fibres,.41)
    stroke = g.remap('Where rubbed',(-1475,177),wipe,.075,.49,.402,.68)
    grain = g.math('SUBTRACT',(-1475,-127),fibre,.47)
    # Finish coat. Shift the coordinates away from simple integral multiples
    # of the tube radius to keep a single octave from lining up on the crown.
    spray_co = g.vec('ADD',(-2010,643),g.xyz,(.00721,-.013773,.09584))
    spray = g.noise('Spray',(-1765,647),SPRAY_SCALE,1.35,spray_co,.45)
    both = g.math('MULTIPLY_ADD',(-1231,395),stroke,grain,spray)
    var = g.math('SUBTRACT',(-977,340),both,.51)
    dist = g.node('CameraData','',(-1566,986)).outputs['View Distance']
    close = g.remap('Unresolved beyond reach',(-1240,983),dist,1.,0.,1.5,5.)
    fine = g.math('MULTIPLY',(-709,424),var,close)
    tooth,track = buff(g,both,close)
    nap=cloth_track(g,close)
    track=g.math('MULTIPLY_ADD',(-511,1838),nap,1.10,track)
    # A few millimetres across. Remains after defocus hides the small
    # orange peel. No discrete dust particles on this layer.
    primer = g.noise('Undercoat',(-1746,1204),PRIMER_SCALE,2.4,spray_co,.41)
    peen = g.math('MULTIPLY_ADD',(-1133,1188),primer,.403,-.2015)
    fine = g.math('MULTIPLY_ADD',(-566,705),peen,close,fine)
    fine = g.math('MULTIPLY_ADD',(-341,691),track,-ARC_TONE,fine)
    # The shallow draw is still resolved in the medium shots.
    sheen = g.math('MULTIPLY_ADD',(-1120,691),wipe,.054,.973)
    val = g.math('MULTIPLY_ADD',(-440,420),fine,SPRAY_VALUE,sheen)
    # Keep the average roughness at the value set for this apron.
    polish = g.math('MULTIPLY_ADD',(-949,58),stroke,-.072,.320)
    rough = g.math('MULTIPLY_ADD',(-647,136),fine,.024,polish)
    rough = g.math('MULTIPLY_ADD',(-434,137),track,.098,rough)
    # Low-amplitude forming marks travel along the longer axis of a sheet.
    formed = g.vec('MULTIPLY',(-2010,-700),g.xyz,(2.3,5.83,5.12))
    wave = g.noise('Rolled skin',(-1752,-705),1.,1.42,formed,.38)
    metal_n = g.bump('Sheet',(-999,-610),wave,.85,PRESS_DEPTH)
    # Three full barrel frames in view. The pressure skin flattens very
    # slightly at each. Fade out the reconstruction fore and aft.
    split = g.node('SeparateXYZ','',(-2010,-1120),g.xyz)
    val,rough=barrel_variation(g,split,val,rough)
    rough=g.math('MAXIMUM',(-215,-2740),rough,.281)
    g.to('Base Color',g.vec('MULTIPLY',(-85,447),val,WHITE[:3]))
    g.to('Roughness',rough)
    x = split.outputs['X']
    station = g.math('SUBTRACT',(-1772,-1050),x,37.98)
    frames = g.math('PINGPONG',(-1543,-1030),station,1.60)
    rise = g.node('MapRange','Frame land',(-1312,-1070),frames,.003,.076,-1.,0.,
                  interpolation_type='SMOOTHSTEP').outputs[0]
    section = g.remap('Aft',(-1748,-1400),x,1.,0.,42.,43.)
    root = g.remap('Forward',(-1748,-1720),x,0.,1.,28.,30.)
    span = g.math('MULTIPLY',(-1450,-1440),section,root)
    shoulder = g.remap('Shoulder',(-1452,-1723),split.outputs['Z'],0.,1.,.10,.59)
    crown = g.math('MULTIPLY',(-1190,-1461),span,shoulder)
    # Slightly duller shoulder beside the walk, feathered into the rest of
    # the recently worked crown. Keep the long reflection below the name.
    dull = g.remap('Washed shoulder',(-1111,-1590),split.outputs['Z'],1.,0.,.89,1.32)
    flank = g.math('MULTIPLY',(-845,-1461),crown,dull)
    coat = g.math('MULTIPLY_ADD',(-272,75),rough,.65,-.0015)
    g.to('Coat Roughness',g.math('MULTIPLY_ADD',(-52,-201),flank,.034,coat))
    impress = g.math('MULTIPLY',(-1030,-1202),crown,rise)
    frame_n = g.bump('Impression',(-732,-986),impress,1.,FRAME_SET,metal_n)
    ripple = g.bump('Overspray',(-663,-646),wipe,.63,.000072,frame_n)
    relief = g.bump('Orange peel',(-451,-358),tooth,close,SPRAY_RELIEF,ripple)
    g.to('Normal',relief)
    g.to('Coat Normal',relief)
    # Keep this large diagram usable in Blender. The polish runs along the
    # top. The two embossing stages and frame spacing sit below.
    for n in g.tree.nodes:
        n.location.x *= 1.43
        n.location.y *= 1.86


def trim_iap():
    """Terminate the frame on the *outside* of the packing. Re-use the
    existing 160-point curve, opening a gap under the retainer only."""
    x = base.CROWN_X[2]-.020
    frame = next(o for o in bpy.data.collections['JET'].objects
                 if o.name.startswith(base.PREFIX+'.Frame') and o.type == 'CURVE'
                 and abs(o.data.splines[0].points[0].co.x-x)<.0001)
    cv = frame.data.copy()
    cv.name = ID+'_Frame by IAP'
    frame.data = cv
    old = cv.splines[0]
    points = [tuple(p.co) for p in old.points]
    cv.splines.remove(old)
    half = sqrt((base.PORT_D[2]/2+.007)**2 - (base.CROWN_X[2]-x)**2)
    def end(sign):
        # End the bead just inside the outer land, well below the glass.
        return (x, sign*half, base.bare_roof(half)-base.AXIS_H+.0001,1.)
    pts = [end(1)] + points[2:-1] + [end(-1)]
    spl = cv.splines.new('POLY')
    spl.points.add(len(pts)-1)
    for p,pt in zip(spl.points,pts):
        p.co = pt
        if pt[2]>0:
            p.radius = .31+.69*min(1., max(0., (abs(pt[1])-half)/.32))


def dress_joints():
    """A thinner line over the crown where the two skins are faired.
    Preserve the lower half of the tube and all of the forebody."""
    for ob in bpy.data.collections['JET'].objects:
        if not ob.name.startswith(base.PREFIX+'.Frame') or ob.type!='CURVE':
            continue
        x=ob.data.splines[0].points[0].co.x
        if not any(abs(x-s)<.0001 for s in FRAMES):
            continue
        if not ob.data.name.startswith(ID+'_'):
            ob.data=ob.data.copy()
            ob.data.name=ID+'_Upper joint %.2f'%x
        for p in ob.data.splines[0].points:
            z=p.co.z
            if z>=-.001:
                # The broad joint just breaks the red decal plane otherwise,
                # making a white slit that flickers between the windows.
                p.radius=min(p.radius,.634+.059*sin(p.co.y*8.46+x)+.052*cos(z*37+x*3))


def optical_well(mat,idx):
    """Shallow virtual reveal in the opaque backing. Intersect the real
    refracted eye ray with a recessed stop, so that the exposed inner wall
    changes with viewing angle. No glow or painted highlight."""
    g=Shader(mat)
    g.xyz.node.location=(-1700,650)
    inc=g.node('NewGeometry','',(-1950,-260)).outputs['Incoming']
    obj=g.node('VectorTransform','Ray at seat',(-1720,-180),inc,vector_type='VECTOR',
               convert_from='WORLD',convert_to='OBJECT').outputs[0]
    c=g.node('SeparateXYZ','',(-1470,-174),obj).outputs['Z']
    safe=g.math('MAXIMUM',(-1250,-170),c,.16)
    depth=DEPTH[idx]
    d=g.math('DIVIDE',(-1010,-170),-depth,safe)
    step=g.node('VectorMath','',(-779,-65),obj,operation='SCALE')
    g.link(step,'Scale',d)
    v=g.vec('ADD',(-773,570),g.xyz,step.outputs[0])
    xy=g.vec('MULTIPLY',(-498,634),v,(1.,1.,0.))
    length=g.node('VectorMath','',(-293,648),xy,operation='LENGTH').outputs['Value']
    edge=g.math('SUBTRACT',(-45,636),base.PORT_D[idx]/2,length)
    r=g.node('ValToRGB','Baffle', (410,599),g.remap('Depth', (151,608),edge,0.,1.,-.018,.012))
    ramp=r.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=shared._linear('#657684')
    ramp.elements[1].color=shared._linear({0:'#384C5A',2:'#223B43',3:'#334745'}[idx])
    # Dark recess, turned edge, two steps back to the black stop.
    stops=((.20,'#374048'), (.27,'#899795'), (.55,'#C4C6C1'), (.61,'#262B33'),
           (.715,'#182433'), (.741,'#DEDFD4'), (.863,'#E1E7E0'), (.895,'#1E2D39'))
    for d,col in stops:
        ramp.elements.new(d).color=shared._linear(col)
    # The shadow of the tube falls across the inner metal. Below
    # the two steps the instruments sit a little off the port centres.
    bearing=(.677,.736,0.) if idx==0 else ((.883,.469,0.) if idx==2 else (.928,.373,0.))
    side=g.node('VectorMath','Into the recess',(-240,112),xy,bearing,operation='DOT_PRODUCT').outputs[1]
    shade=g.remap('Wall falloff',(34,128),side,.21,1.04,-.048,.069)
    shoulder=g.vec('MULTIPLY',(770,441),r.outputs[0],shade)
    offset={0:(.010,-.016,.0),2:(-.003,.004,.0),3:(.013,-.012,.0)}[idx]
    l=g.node('VectorMath','Collector',(-231,-470),xy,offset,operation='DISTANCE').outputs[1]
    lip=g.remap('Bottom of stop',(240,-280),edge,0.,1.,.0095,.013)
    field=g.remap('Bore',(61,-595),l,0.,1.,.0,base.PORT_D[idx]*.43)
    optic=g.node('ValToRGB','Receiver',(332,-720),field)
    ramp=optic.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=shared._linear('#1B2931')
    ramp.elements[1].color=shared._linear('#1E2C32')
    ramp.elements.new(.65).color=shared._linear('#364049')
    ramp.elements.new(.87).color=shared._linear({0:'#77878C',2:'#525E62',3:'#6C8077'}[idx])
    cavity=g.node('MixRGB','Mount',(857,33),lip,shoulder,optic.outputs[0])
    g.p.location=(1156,570)
    next(node for node in mat.node_tree.nodes if node.type=='OUTPUT_MATERIAL').location=(1590,540)
    g.to('Base Color',cavity.outputs[0])
    g.to('Metallic',.02)
    g.to('Roughness',.305)
    g.to('Coat Weight',.096)


def turn_retainer(tag,radius):
    """Roll a physically broad outer return on the existing metal seat.
    Keep the top, bore and original screw lands. The shallowest flange
    runs nearly parallel to the mast and the steep bevel can return it."""
    o=jet(tag+'.Retainer')
    m=o.data.materials[0]
    # The narrow outer band is left in flats by the final tool pass.
    # Tiny differences between the quartz and the two silica seats.
    land,finish,clock=TURN[tag]
    clock=radians(clock)
    # in millimetres, offsets outside the clear aperture
    land=9.54-(9.39-land)*1.12/.81
    prof=((9.61,-5.),(9.61,.15),(9.60,.28),(9.59,.36),(9.54,.47),
          (land,1.59),(land-.082,1.64),(8.58,1.689),(8.25,1.74),
          (7.91,1.79),(7.76,1.80),(4.50,1.80),(3.89,1.61),
          (3.62,1.33),(3.60,-3.))
    n=LAND_FACETS
    v=[((radius+.001*r)*cos(tau*i/n+clock),(radius+.001*r)*sin(tau*i/n+clock),.001*z)
       for r,z in prof for i in range(n)]
    faces=[]
    for j in range(len(prof)-1):
        for i in range(n):
            a=j*n+i
            b=j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    mesh=bpy.data.meshes.new(ID+'_'+tag+' milled seat')
    mesh.from_pydata(v,[],faces)
    mesh.polygons.foreach_set('use_smooth',[i//n!=4 for i in range(len(faces))])
    mesh.materials.append(m)
    bright=metal(tag+' edge','#D8DADB',finish,.94,.06)
    mesh.materials.append(bright)
    mesh.polygons.foreach_set('material_index',[int(1<=j//n<7) for j in range(len(faces))])
    mesh.update()
    o.data=mesh


def crystal(pane,tag,r):
    glass=pane.data.materials[0]
    n=128
    prof=((-1.,.00),(-.25,.0),(-.09,.13),(-.035,.20),(0.,.37),
          (0.,.75),(-.05,.91),(-.24,1.10),(-.68,1.225),(-1.4,1.285),(-2.2,1.3))
    verts=[((r+.001*w)*cos(tau*i/n),(r+.001*w)*sin(tau*i/n),.001*z)
           for w,z in prof for i in range(n)]
    faces=[]
    for j in range(len(prof)-1):
        for i in range(n):
            a=j*n+i
            e=j*n+(i+1)%n
            faces.append((a,e,e+n,a+n))
    faces.extend((tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))))
    me=bpy.data.meshes.new(ID+'_'+tag+' lapped crystal')
    me.from_pydata(verts,[],faces)
    me.materials.append(glass)
    me.polygons.foreach_set('use_smooth',[True]*(len(faces)-2)+[False,False])
    me.update()
    pane.data=me


def optics():
    """The same cold glass against three different wells. Vary wipe origin
    in the supplied quartz/silica nodes. Polish the rolled metal and glass
    returns that can actually see the low work lamp."""
    for idx,tag,phase in PORTS:
        pane = jet(tag+'.Pane')
        m = private(pane, tag+' polished')
        for n in m.node_tree.nodes:
            if n.type=='VECT_MATH' and n.operation=='ADD':
                n.inputs[1].default_value = (.120*cos(phase),.120*sin(phase),0)
            if n.type=='MAP_RANGE':
                n.inputs['To Min'].default_value = .031
                n.inputs['To Max'].default_value = .104
        # Recently installed clear optical blanks.
        bsdf(m).inputs['Base Color'].default_value = shared._linear('#F3F9FC' if not idx else '#F5FBFB')
        # Shallow, protected optical edge. The last 2 mm are lapped
        # in a succession of angles so different facets can see the broad
        # bright breaks in the sky. The central faces stay plane-parallel.
        crystal(pane,tag,base.PORT_D[idx]/2)
        collar = private(jet(tag+'.Retainer'), tag+' turned alloy')
        for n in collar.node_tree.nodes:
            if n.type=='MAP_RANGE':
                n.inputs['To Min'].default_value = .15 + .023*phase
                n.inputs['To Max'].default_value = .24 + .023*phase
        p = bsdf(collar)
        p.inputs['Base Color'].default_value = shared._linear('#E2E1D7')
        p.inputs['Metallic'].default_value = .43
        backing = private(jet(tag+'.Backing'), tag+' well')
        # The crystal admits shadow rays. The underlying backing still
        # casts the solid shadow, and direct transmission has no caustics.
        pane.visible_shadow=False
        optical_well(backing,idx)
        turn_retainer(tag,base.PORT_D[idx]/2)


# Geometry in apron coordinates. Use a separate close origin per assembly,
# especially on the optical edges. A zero custom normal lets Blender solve
# the real bent or turned metal. On flush paint use the skin normal instead.
class Mesh:
    def __init__(self, name, origin):
        self.name = ID+'_'+name
        self.origin = Vector(origin)
        self.v, self.f, self.ix, self.smooth = [], [], [], []
        self.normals, self.weight, self.materials = [], [], []

    def vert(self, p, n=(0.,0.,0.), pressure=1.):
        self.v.append(tuple(Vector(p)-self.origin))
        self.normals.append(n)
        self.weight.append(pressure)
        return len(self.v)-1

    def face(self, material, inds, smooth=False):
        if material not in self.materials:
            self.materials.append(material)
        self.f.append(tuple(inds))
        self.ix.append(self.materials.index(material))
        self.smooth.append(smooth)

    def connect(self, a, b, mat, loop=False, flip=False, smooth=True):
        # a and b are successive courses of vertices.
        for j in range(len(a) if loop else len(a)-1):
            k=(j+1)%len(a)
            q=(a[j],a[k],b[k],b[j])
            self.face(mat, q[::-1] if flip else q, smooth)

    def lathe(self, pos, normal, profile, mats, sides=24, cap=None, angle=0.):
        """Profiles run from the buried outside edge up and in to the face."""
        axis = Vector(normal).normalized()
        sy = axis.cross(Vector((1.,0.,0.))).normalized()
        sx = sy.cross(axis)
        pos = Vector(pos)
        radial = [cos(angle+tau*i/sides)*sx+sin(angle+tau*i/sides)*sy for i in range(sides)]
        for i,(r,h) in enumerate(profile):
            ctr = pos + h*axis
            cur = [self.vert(ctr+r*d) for d in radial]
            if i:
                self.connect(prev,cur,mats[i-1],loop=True)
            prev = cur
        if cap:
            self.face(cap,prev)
        return sx,sy

    def put(self, coll, root, shadow=True):
        if not self.f:
            return
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.materials:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.ix)
        me.polygons.foreach_set('use_smooth',self.smooth)
        if min(self.weight)<1.:
            a=me.attributes.new(ID+'_Pressure','FLOAT','POINT')
            a.data.foreach_set('value',self.weight)
        me.update()
        if any(n[2] for n in self.normals):
            me.normals_split_custom_set_from_vertices(self.normals)
        ob = bpy.data.objects.new(self.name,me)
        coll.objects.link(ob)
        ob.parent=root
        ob.location=self.origin
        ob.visible_shadow=shadow
        return ob


def crown(s,t,d=0.):
    return (s,t,base.bare_roof(t)+d)


def crown_n(s,t):
    return (0.,t/base.RADIUS,(base.roof(t)-base.AXIS_H)/base.RADIUS)


def wing(s,t,d=0.):
    return (s,t,base.AXIS_H+shared._wing_z(s,t)+d)


def wing_n(s,t):
    z=shared._wing_z
    return tuple(Vector((z(s-.005,t)-z(s+.005,t),z(s,t-.005)-z(s,t+.005),.010)).normalized())


def plane(z):
    return lambda x,y,h: (x,y,z+h)


def stroke(batch, path, width, h, mat, surface=crown, normal=crown_n,
           strength=1., soft=False, closed=False):
    """Drape a line over either surface. 'soft' gives the pigment or polish
    a feathered edge and tapers the pressure at both ends of the swipe."""
    for i,(x,y) in enumerate(path):
        a,b=path[i-1 if i or closed else 0]
        c,d=path[(i+1)%len(path) if closed else min(len(path)-1,i+1)]
        l=hypot(c-a,d-b)
        u=i/(len(path)-1)
        w=.5*(width(u) if callable(width) else width)
        if soft and not closed:
            w*=.21+.79*sin(u*pi)**.42
        dx,dy=(b-d)*w/l,(c-a)*w/l
        cross=((-1.,0.),(-.19,.95),(.23,1.),(1.,0.)) if soft else ((-1.,1.),(1.,1.))
        cur=[]
        power=strength(u) if callable(strength) else strength
        if soft and not closed:
            power*=sin(u*pi)**.65
        for k,f in cross:
            xx,yy=x+k*dx,y+k*dy
            cur.append(batch.vert(surface(xx,yy,h),normal(xx,yy),f*power))
        if i:
            batch.connect(prev,cur,mat,flip=True)
        else:
            start=cur
        prev=cur
    if closed:
        batch.connect(prev,start,mat,flip=True)


def line(x,y,X,Y,n):
    return [(x+(X-x)*i/n,y+(Y-y)*i/n) for i in range(n+1)]


def circle(x,y,r,a=0.,length=tau,n=48,oval=1.):
    return [(x+r*cos(a+length*i/n),y+oval*r*sin(a+length*i/n))
            for i in range(n+int(length<tau))]


def rect(x,y,w,d,r):
    pts=shared._perimeter(x,y,w,d,r,7)
    path=[]
    for i,p in enumerate(pts):
        q=pts[(i+1)%len(pts)]
        path.extend(line(*p,*q,max(1,ceil(hypot(p[0]-q[0],p[1]-q[1])/.021)))[:-1])
    return path


def trace(label, color, rough, gloss, substrate=WHITE, under_rough=.302, under_coat=.315):
    """Opaque pigment or a change in gloss. Fade to the same underlying
    paint at zero pressure to avoid another layer of transmissive surfaces."""
    mat=metal(label,color,rough)
    g=Shader(mat)
    attr=g.node('Attribute','Pressure',(-990,225),attribute_name=ID+'_Pressure').outputs['Fac']
    f=g.noise('Broken edge',(-965,-55),243.,2.3)
    var=g.math('MULTIPLY_ADD',(-738,-44),f,.7,.65)
    k=g.math('MULTIPLY',(-545,127),var,attr)
    g.to('Base Color',g.node('MixRGB','Pigment',(-216,356),k,substrate,shared._linear(color)).outputs[0])
    g.to('Roughness',g.remap('Rub',(-232,64),k,under_rough,rough))
    g.to('Coat Roughness',g.remap('Clear',(-232,-202),k,.195,gloss))
    g.to('Coat Weight',g.remap('Amount',(-17,-92),k,under_coat,.42 if gloss<.19 else .10))
    g.to('Metallic',.055)
    return mat


def finishes():
    return dict(
        joint=metal('Fine joint', '#A9A69E',.48,.15),
        lip=metal('Soft return', '#D1D1C9',.28,.22,.22),
        shade=metal('Seal recess', '#736F65',.5,.12),
        rubber=metal('Fluoro packing', '#353336',.56),
        nickel=metal('Nickel', '#C7C6BD',.227,.77),
        matt=metal('Oxide', '#A39F91',.406,.62),
        putty=metal('Fairing compound','#B49F78',.43,.11),
        cad=metal('Cadmium', '#B2A68C',.301,.68),
        slot=metal('Relief', '#383332',.56,.28),
        button=metal('Painted head', '#DEDDD2',.39,.16,.18),
        red=metal('Torque stripe', '#933023',.48),
        smear=trace('Rubbed smooth', '#E6E4DA',.192,.136),
        scour=trace('Burnish', '#D0CCBE',.239,.125),
        dust=trace('Retained', '#847161',.62,.40),
        amber=trace('Seal bleed', '#BB935F',.39,.32),
        rubbermark=trace('Heel arc', '#79746E',.54,.39),
        grit=trace('Fine scratch', '#B5B3A9',.565,.31),
    )


def station_rims(coll,root,mats):
    """Narrow milled land in the flush bedding compound. On the port side
    the rolled change of section is broad enough to see the low tungsten."""
    rng=random.Random(SEED)
    for idx,tag,phase in PORTS:
        s=base.CROWN_X[idx]
        r=base.PORT_D[idx]/2
        p=(s,0.,base.CROWN_H)
        b=Mesh(tag+' seal',p)
        # Sit under the existing r+9 mm retainer at its inner end.
        sections=[(.0142,-.00018),(.0134,.00022),(.0123,.00036),
                  (.0117,.00048),(.0110,.00051),(.0103,.00052),(.0087,.00052)]
        for j,(dr,h) in enumerate(sections):
            cur=[]
            for k in range(BED_FACETS):
                a=tau*k/BED_FACETS
                rr=r+dr+(.00022*sin(a*14+phase)+.00015*sin(23*a))*(1.-j/6)
                y=rr*sin(a)
                z=base.bare_roof(y)+h+(j/6)*(base.CROWN_H-base.bare_roof(y))
                cur.append(b.vert((s+rr*cos(a),y,z)))
            if j:
                b.connect(prev,cur,(mats['joint'],mats['lip'],mats['lip'],
                                    mats['nickel'],mats['shade'],mats['rubber'])[j-1],loop=True)
            prev=cur
        # Low fillet of pale compound squeezed out under the seat.
        # Tooling varies at the end of a pass. No second glass or glow.
        for j,(dr,h) in enumerate(((.0172,-.00014),(.0154,.00016),(.0141,.00028),
                                   (.0135,.00027),(.0127,.000025))):
            cur=[]
            for k in range(96):
                a=tau*k/96
                rr=r+dr+(.00043*sin(a*11+phase)+.00033*sin(a*23+j*.16))*(1.-.187*j)
                cur.append(b.vert(crown(s+rr*cos(a),rr*sin(a),h)))
            if j:
                b.connect(prev,cur,(mats['lip'],mats['button'],mats['putty'],mats['shade'])[j-1],loop=True)
            prev=cur
        # Dished recess around the eight supplied flush slotted heads.
        for i in range(8):
            a=tau*(i+.5)/8.
            ctr=(s+(r+.0061)*cos(a),(r+.0061)*sin(a),base.CROWN_H+.0018)
            b.lathe(ctr,(0,0,1),[(.00237,-.00016),(.00217,.00004),
                    (.00186,.000075),(.00158,.00002)],
                    [mats['nickel'],mats['shade'],mats['slot']],16)
        b.put(coll,root)
        # The cloth travelled past the machined edge, breaking the gloss in
        # fans offset from the instrument.
        b=Mesh(tag+' wipe',p)
        a=phase - (pi if idx==3 else pi*.67)
        for k in range(3):
            ang=.46+phase-1.57*k
            tr=circle(s,0.,r+.017+k*.00075,ang,.79+.28*k,27)
            stroke(b,tr,.0085,.00010+k*.000013,mats['amber' if k!=1 else 'dust'],
                   strength=lambda u:.62+.20*sin(u*23+phase),soft=True)
        for j in range(PORT_WIPES):
            angle=a+rng.uniform(-.16,.19)+.091*j
            tr=circle(s-.010+.003*sin(j+phase),.002,r+.029+.008*j,angle,
                      rng.uniform(.82,1.87),30,.98)
            stroke(b,tr,.0165 if j==0 else rng.uniform(.003,.009),.00013+j*.000025,
                   mats['scour'] if j in (1,2) else mats['smear'],strength=lambda v:.75+.20*sin(17*v+j),soft=True)
        b.put(coll,root,shadow=False)


def latches(b, s, i, mats):
    """Quarter-turns, countersinks and two slips of the flat driver."""
    top=base.CROWN_H+.003
    plate=plane(top)
    up=lambda x,y:(0,0,1)
    for j,(dx,y) in enumerate(LATCH_XY):
        x=s+dx
        p=(x,y,top)
        head=mats['cad'] if i==0 and j==2 else mats['nickel']
        b.lathe(p,(0,0,1),[(.0118,-.0003),(.0112,.00017),(.0091,.00029),(.0085,.00039),
                (.0083,.00078),(.0072,.0012),(.0063,.00131)],
                [mats['shade'],mats['matt'],mats['slot'],head,head,head],32,head)
        a=SLOT_AZIMUTH[i][j]
        u,v=.0067*cos(a),.0067*sin(a)
        stroke(b,[(x-u,y-v),(x+u,y+v)],.0025,.00134,mats['slot'],plate,up)
        if (i,j) in SLIPS:
            # A turn against resistance. Two nicks made when the second
            # cover went on, one across the primer, one a little deeper.
            a=2.68 if j==2 else 1.23
            dx,dy=cos(a),sin(a)
            for k in range(3):
                path=[]
                for h in range(11):
                    u=h*.1
                    along=.008+u*((.037 if j else .029)-k*.005)
                    off=.0031*k+.0019*sin(u*4.06)+.00056*cos(u*13)
                    path.append((x+dx*along-dy*off,y+dy*along+dx*off))
                stroke(b,path,lambda t:(.0046-k*.00072)*(1.-.76*t),
                       .000136+.000025*k,mats[('shade','nickel','matt')[k]],plate,up)
            stroke(b,circle(x,y,.0116,a-.104,.978,11),.0039,
                   .00045,mats['nickel' if j else 'cad'],plate,up)
        if (i,j) in WITNESSES:
            # Paint follows the countersunk head and escapes onto the plate.
            levels=((.0047,.00134),(.0068,.00136),(.008,.00105),(.0088,.00046),
                    (.0102,.00035),(.012,.000195),(.0245,.0002))
            for k,(r,h) in enumerate(levels):
                cx=x-.001+.0026*(r/.022)
                half=.00225+.00029*sin(k*4.63+j)
                cur=[b.vert((cx+u,y+r,top+h)) for u in (-half,half)]
                if k:
                    b.connect(prev,cur,mats['red'])
                prev=cur


def hinges(b,s,top,mats):
    """A pair of short hinges on the far edge. The pin shows through the
    two breaks in the folded knuckles."""
    up=lambda x,y:(0.,0.,1.)
    for k in (-1.,1.):
        x=s+.087*k
        stroke(b,[(x-.032,.129),(x+.032,.129)],.016,.00025,mats['lip'],plane(top),up)
        for dx in (-.021,.021):
            b.lathe((x+dx,.129,top),up(0,0),[(.0038,.00018),(.0035,.00045),(.0032,.00062)],
                    [mats['shade'],mats['matt']],16,mats['matt'])
        stroke(b,[(x-.032,.138),(x+.032,.138)],.002,.00006,mats['shade'],plane(top),up)
        for seg in range(3):
            x0=x-.032+seg*.0215
            for j,(u,r) in enumerate(((0.,.00236),(.00038,.00266),(.01972,.00266),(.0201,.00236))):
                cur=[b.vert((x0+u,.138+r*cos(tau*n/16),top-.00097+r*sin(tau*n/16))) for n in range(16)]
                if j:
                    b.connect(prev,cur,mats['nickel' if seg==1 else 'matt'],loop=True)
                else:
                    b.face(mats['shade'],cur[::-1])
                prev=cur
            b.face(mats['matt'],prev)


def hatch_use(coll,root,mats):
    """A quarter-turn arrow, narrow tooling strokes and an older strip
    of paint on each access lid. Keep the surface flat under the shoes."""
    ink=metal('Service marking','#865B50',.46,.13)
    key=metal('Latch arrow','#675A50',.43,.14)
    rub=trace('Handling at latch','#A79C88',.47,.322,
              substrate=shared._linear('#E4E4DA'),under_rough=.29,under_coat=.19)
    rng=random.Random(SEED+119)
    for i,s in enumerate(LIDS):
        top=base.CROWN_H+.003
        surface=plane(top)
        up=lambda x,y:(0,0,1)
        b=Mesh('Tool wear '+str(i),(s,0.,top))
        for j,(dx,t) in enumerate(LATCH_XY):
            x=s+dx
            # Exposed at each end of the work space, at the two most
            # handled corners. The arrow follows the turn of the fastener.
            if j!=1:
                a=-.106+.062*j
                path=circle(x,t,.0168,a,1.82,22)
                stroke(b,path,.0021,.000116,ink if i==0 else key,surface,up)
                b.face(key,[b.vert(surface(x+u,t+v,.000126)) for u,v in
                        ((-.013,.012),(-.003,.011),(-.006,.020))])
            # No hard circular outlining. Intermittent pressure only.
            for k in range(4):
                a=rng.uniform(.58,2.52)
                path=circle(x,t,.013+.0027*k,a,rng.uniform(.65,1.61),15)
                stroke(b,path,rng.uniform(.0025,.0067),.000038+.000014*k,rub,surface,up,
                       strength=.71 if not i else .44,soft=True)
        # Flexible stopping at the foot of the plinth. Cross the
        # curvature without leaving a gap at the two low corners.
        perimeter=rect(s,0.,.297,.290,.006)
        for turn,(offset,d) in enumerate(((.0102,-.00015),(.0081,.00019),
                          (.0043,.00038),(.0032,.00068),(.0015,.0011),(-.002,.0017))):
            cur=[]
            for u,v in perimeter:
                a=u-s
                dx=a-max(-.1425,min(.1425,a))
                dy=v-max(-.139,min(.139,v))
                length=hypot(dx,dy)
                r=offset*(1.+.089*sin(137*a+231*v)+.047*cos(142*v-87*a))
                t=v+r*dy/length
                cur.append(b.vert(crown(u+r*dx/length,t,d)))
            if turn:
                mat=('lip','joint','shade','rubber','shade')[turn-1]
                b.connect(prev,cur,mats[mat],loop=True)
            prev=cur
        # Matched witness dabs at the forward hinge. The adjacent stopping
        # is a little warmer where it was changed on the first lid.
        dy=.075 if not i else .064
        for j in range(2):
            x=s-.141+.009*j
            stroke(b,[(x+.001,dy),(x+.007,dy+.0006)],.0052,.00009,ink,surface,up)
        for k in range(4):
            path=circle(s-.095,dy-.012,.047-.0034*k,1.64,.93+.071*k,17)
            stroke(b,path,.009,.000056+.000008*k,rub,surface,up,
                   strength=.62 if not i else .36,soft=True)
        b.put(coll,root,shadow=False)


def root_fixings(b,s,curve,rng,mats):
    """End-loaded screws in the turned port-side root strip. Use the
    section tangent so that each head beds in the actual swept fillet."""
    if not 35.<s<42.5:
        return
    for j,u in enumerate((.193,.838)):
        v=curve(u+.0005)-curve(u-.0005)
        axis=Vector((0,v.z,-v.y)).normalized()
        p=curve(u)+Vector((rng.uniform(-.001,.001),0,0))
        r=.0047 if j else .0040
        role=rng.random()+.1*cos(s*7)
        if role>.87: edge,face=mats['shade'],mats['matt']
        elif role>.32: edge,face=mats['joint'],mats['button']
        else: edge,face=mats['lip'],mats['button']
        b.lathe(p,axis,[(r+.0017,-.00035),(r+.0011,.00019),
                        (r,.00023),(r-.0006,.00049),(r-.0011,.00054)],
                [edge,edge,face,face],10,face)


def access_lids(coll,root,mats):
    for i,s in enumerate(LIDS):
        suffix='.001' if i else ''
        # Both are in place. Stop the aluminium lid reading like a fifth port.
        frame=private(jet('Crown.access'+suffix),'Lid seat '+str(i))
        p=bsdf(frame)
        p.inputs['Base Color'].default_value=shared._linear('#ACA99F' if i else '#9E9C97')
        lid=private(jet('Crown.lid'+suffix),'Fresh lid' if i else 'Oxidised lid')
        p=bsdf(lid)
        p.inputs['Base Color'].default_value=shared._linear('#F0F1E9' if i else '#DFDFD6')
        p.inputs['Metallic'].default_value=.065 if i else .14
        p.inputs['Coat Weight'].default_value=.28 if i else .14
        p.inputs['Coat Roughness'].default_value=.21
        top=base.CROWN_H+.003
        b=Mesh('Lid hardware '+str(i),(s,0,top))
        up=lambda x,y:(0.,0.,1.)
        stroke(b,rect(s,0,.286,.278,.004),.0026,.00008,mats['shade'],
               plane(top-.0005),up,closed=True)
        latches(b,s,i,mats)
        hinges(b,s,top,mats)
        b.put(coll,root)

# Skin lap, interruptions in paint over countersunk heads, polished patches.
# Positions are stations on the constant-radius part of the shared tube.
def lap(s,t,d):
    if s<=43.:
        return crown(s,t,d)
    # Follow the faceted crown as the fuselage begins to taper into the fin.
    # The same fractional position along the same 160-sided section as
    # bare_roof(). The adjacent shared rings are about 154 mm apart here.
    step=tau/160.
    k=floor(asin(t/base.RADIUS)/step)
    u,v=sin(k*step),sin((k+1)*step)
    p=base.skin(s,k*step)
    q=base.skin(s,(k+1)*step)
    pos=p.lerp(q,(t/base.RADIUS-u)/(v-u))
    return (s,pos.y,pos.z+d+.000017)


def splices(coll,root,mats):
    rng=random.Random(SEED+1)
    putty=metal('Dressed seal','#908D80',.448,.204)
    for sign,side in SIDES:
        joint=Mesh(side+' crown joint',crown(36.,sign*SEAM_T))
        for a,b in zip(FRAMES[:-1],FRAMES[1:]):
            step=ceil((b-a)/.068)
            for i in range(step+1):
                x=a+.0015+(b-a-.003)*i/step
                y=sign*(SEAM_T+.00016*sin(x*2.6))
                w=rng.uniform(.91,1.12)
                # Barely rolled under the lacquer. Nominal 2.7 mm dark key
                # and catches of a softer edge, with minimal cast shadow.
                sec=((-4.6,.083),(-2.9,.32),(-1.63,.30),(-1.30,.09),
                     (1.37,.087),(1.69,.37),(3.5,.42),(4.85,.08))
                cur=[joint.vert(lap(x,y+.001*w*t,h*.001)) for t,h in sec]
                if i:
                    for k,key in enumerate(('button','lip','joint','joint','joint','lip','button')):
                        material=putty if k==3 and (x<34.8 or x>37.98) else mats[key]
                        joint.connect(prev[k:k+2],cur[k:k+2],material,flip=True)
                prev=cur
        joint.put(coll,root,shadow=False)

    for run,(side,offset,a,count,omitted) in enumerate(RUNS):
        y=side*SEAM_T+offset
        heads=Mesh('Lap fasteners '+str(run+1),crown(a,y))
        marks=Mesh('Fastener deposits '+str(run+1),crown(a,y))
        for i in range(count):
            if any(lo<=i<=hi for lo,hi in omitted):
                continue
            x=a+i*HEAD_PITCH+rng.uniform(-.0007,.0007)
            t=y+rng.uniform(-.00045,.00045)
            n=crown_n(x,t)
            color='matt' if (run,i) in ((0,18),(2,21),(1,13)) else rng.choice(('button','button','button','lip'))
            r=rng.uniform(.00384,.00439)
            heads.lathe(crown(x,t),n,[(r+.00155,-.00012),(r+.00096,.00013),
                        (r,.00016),(r-.0003,.00031),(r-.0007,.00035)],
                        [mats['joint'],mats['shade' if sin(x*14+run)>.0 else 'joint'],mats[color],mats[color]],
                        sides=12,cap=mats[color],angle=.19*run)
            if i==DIRT_AT[run]:
                stroke(marks,circle(x,t,r+.00072,-1.20,2.09,14),
                       .0048,.00023,mats['dust'],strength=.99,soft=True)
                for j in range(4):
                    u=x+rng.uniform(.003,.016)
                    v=t+rng.uniform(-.003,.003)
                    stroke(marks,[(u,v),(u+.003,v+.0003),(u+.0082,v)],
                           .0036,.00032+j*.000022,mats['dust'],strength=.67,soft=True)
        heads.put(coll,root,shadow=False)
        marks.put(coll,root,shadow=False)


def lap_returns(coll, root, mats):
    """Pair the exposed counterbores across the two skin laps. Keep the
    new ones under varying amounts of primer. Many are all but gone under
    the final spray. Hit centres stagger by half a pitch on the frames."""
    rng=random.Random(SEED+927)
    buried=metal('Under primer','#DBDAD0',.365,.084,.11)
    ferrule=metal('Countersink','#AAA79C',.42,.22,.13)
    ash=metal('Silver grey','#BEBDB5',.31,.32,.22)
    dark=metal('Deep key','#847F73',.49,.24,.028)
    def head(b,x,t,exposure):
        x+=rng.uniform(-.00062,.00062)
        t+=rng.uniform(-.00049,.00049)
        r=.00405+rng.uniform(-.00044,.00032)
        # Slight dish at the edge of the head. A fraction of a mm of
        # rounded highlight and a dark line under the outer turn.
        if exposure<.22: rim,fill=mats['lip'],mats['button']
        elif exposure<.48: rim,fill=ferrule,buried
        elif exposure<.74: rim,fill=mats['shade'],mats['button']
        elif exposure<.94: rim,fill=dark,ash
        else: rim,fill=mats['shade'],mats['matt']
        z=rng.uniform(.00031,.00054)
        b.lathe(crown(x,t),crown_n(x,t),[(r+.0017,-.000105),(r+.00064,.00013),
                (r-.00022,.00012),(r-.00072,z),(r-.00137,z+.00002)],
                [rim,rim,fill,fill],10,fill,angle=rng.random()*.614)
    for sign,side in SIDES:
        for row in (-1,1):
            b=Mesh(side+' lap '+str(row),crown(37,sign*SEAM_T))
            # Respect the earlier runs. Complete their painted out areas
            # where the opposed rows would otherwise stop short.
            t=sign*SEAM_T+row*.023
            for j,(a,d) in enumerate(zip(FRAMES[1:4],FRAMES[2:5])):
                count=63
                for i in range(count):
                    x=a+.055+(i+.24*row)*(d-a-.11)/(count-1)
                    skip=False
                    for flank,offset,start,total,voids in RUNS:
                        if flank!=sign or offset*row<0:
                            continue
                        k=round((x-start)/HEAD_PITCH)
                        if 0<=k<total and not any(lo<=k<=hi for lo,hi in voids):
                            skip=True
                    if skip: continue
                    showing=.35+.15*cos(8*x+row*1.76)+.10*sin(3.26*x)+rng.uniform(-.35,.31)
                    head(b,x,t,showing)
            b.put(coll,root,shadow=False)
    for j,x in enumerate(FRAMES[2:5]):
        b=Mesh('Frame %02d heads'%j,crown(x,0.))
        for half in (-1.,1.):
            for i in range(-45,29):
                a=(i+.26*half)*.0246
                s=x+half*.020
                t=base.RADIUS*sin(a)
                if abs(abs(t)-SEAM_T)<.040:
                    continue
                if j==1 and hypot(t,s-base.CROWN_X[2])<.098:
                    continue
                exposure=.385+.24*sin(a*7-j*1.19)+.14*cos(a*26+j*4)+rng.uniform(-.229,.28)
                head(b,s,t,exposure)
        b.put(coll,root,shadow=False)


def handling(coll,root,mats):
    rng=random.Random(SEED+2)
    b=Mesh('Short trails',crown(36.,-.52))
    for j,(s,y,length) in enumerate(TRAILS):
        # The leading paint lip sheltered the start of a fine dusty tear.
        for k in range(3):
            path=[]
            for i in range(18):
                t=i/17
                path.append((s+.0017+t*length*(1.-k*.192),
                             y+.005*k+.004*t*t+.0013*sin(t*4+k)+rng.uniform(-.0006,.0006)))
            stroke(b,path,lambda u:(.013-.003*k)*(1.01-u)**.8,.00017+k*.00004,
                   mats['dust'],strength=lambda u:(1-u)*(.57-.13*k),soft=True)
        if j==2:
            path=[(s+.006+.0007*cos(k*.7),y-.045+.0034*k) for k in range(25)]
            stroke(b,path,.012,.00030,mats['amber'],strength=.67,soft=True)
    b.put(coll,root,shadow=False)
    b=Mesh('Heel trace',crown(base.CROWN_X[2],-.28))
    for j in range(3):
        path=circle(base.CROWN_X[2]+.228,-.275,.049-.0052*j,
                    -1.82+j*.11,1.77-.23*j,21,.9)
        stroke(b,path,lambda t:.0091+.0028*sin(37*t),.00018+j*.00003,mats['rubbermark'],
               strength=lambda t:.52+.17*sin(23*t+1.4*j),soft=True)
    b.put(coll,root,shadow=False)
    for idx,(x,t,a) in enumerate(SCUFFS):
        b=Mesh('Hand polish '+str(idx+1),crown(x,t))
        for j in range(PATCH_WIPES):
            u=a+rng.uniform(-.6,.32)
            path=circle(x+.005*cos(j*2.1),t+.007*sin(j*1.91),.075+.0065*j,
                        u,rng.uniform(.66,1.67),18,.77)
            stroke(b,path,rng.uniform(.004,.013),.00014+j*.000021,
                   mats['smear' if j%3 else 'scour'],strength=lambda v:.69+.23*cos(21*v+j),soft=True)
        b.put(coll,root,shadow=False)
    b=Mesh('Cleaning hairlines',crown(36.,-.46))
    for x,t,dx,dy in HAIRLINES:
        path=[(x+dx*u+.003*sin(pi*u),t+dy*u) for u in (j/16 for j in range(17))]
        stroke(b,path,rng.uniform(.00112,.00168),.000166,mats['dust'],soft=True,strength=.805)
        stroke(b,[(s+.0012,v) for s,v in path],.00092,.000194,mats['smear'],soft=True,strength=.76)
    b.put(coll,root,shadow=False)

def used_skin(coll,root,mats):
    """Dry traces of work. Very little sticks to the waxed belly of the
    lap except at the low side of a head or the return on a seal.
    The narrow tails go aft. Across the slope the older tide marks turn
    outboard under gravity. No new surfaces near the working cloth."""
    rng=random.Random(SEED+50)
    dirt=trace('Lead grey','#81796E',.49,.36)
    stone=trace('Turned sole','#827970',.386,.32)
    chalk=trace('Hard wax','#D9D7D0',.225,.163)
    # Origin on an obstructing lip, length of the old wash, lateral drift,
    # relative pigment. Avoid the central part of the recently wiped ridge.
    slips=((33.023,-.077,.213,-.076,.36),
           (33.78,-.589,.342,-.212,.26),
           (34.806,-.66,.192,-.047,.29),
           (35.716,-.59,.372,-.040,.28),
           (36.166,-.598,.301,-.241,.19),
           (37.614,-.536,.287,-.012,.18),
           (38.010,-.086,.261,-.141,.35),
           (38.019,.239,.242,.086,.32),
           (38.951,-.589,.386,-.241,.24),
           (39.275,-.126,.249,-.092,.34),
           (40.331,-.097,.342,-.123,.36),
           (41.187,-.481,.398,-.062,.24),
           (41.524,-.074,.170,-.054,.36))
    marks=Mesh('Feathered runs',crown(37.,-.34))
    for i,(x,t,dx,dy,weight) in enumerate(slips):
        for j in range(3+(i%3==0)):
            dist=rng.uniform(.42,.69) if j else 1.
            amp=weight*(1. if not j else rng.uniform(.49,.74))
            ang=dy*rng.uniform(.81,1.13)
            v0=t+rng.uniform(-.004,.004)*j
            drift=rng.uniform(-.005,.005)
            width=.014*rng.uniform(.51,1.17) if j else .027
            path=[]
            for k in range(37):
                u=(k/36)**1.29
                path.append((x+u*dx*dist,v0+u*ang*dist*(1.28-.28*u)+drift*sin(6*u)+.00047*sin(29*u)))
            stroke(marks,path,lambda u:width*(1.-.73*u+.135*cos(32*u+j)),
                   .000147+.000026*j,dirt if j!=2 else mats['scour'],
                   soft=True,strength=lambda u:amp*(1.-u)**.85*(1.+.19*sin(52*u+i)))
    marks.put(coll,root,shadow=False)
    # A few incomplete heel and ball transfers. The turn at IAP continues
    # the faltering half-moon; every other mark has been rubbed out more.
    heels=((33.683,.170,2.61,.19),(34.216,-.176,2.87,.24),
           (35.958,.176,-.57,.23),(36.247,-.207,.27,.20),
           (37.437,.176,2.83,.12),(38.228,-.275,-.34,.39),
           (38.77,-.156,-.61,.255),(40.448,.211,-.16,.245))
    batch=Mesh('Welt transfers',crown(37.,0.))
    for i,(x,y,a,force) in enumerate(heels):
        def pt(u,v):
            return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)
        for j in range(3):
            width=rng.uniform(.004,.015)
            off=rng.uniform(-.78,-.19)
            phi=rng.uniform(.68,1.64)
            path=[pt(u,v) for u,v in circle(.0,.0,.046-.0068*j,off,phi,26,.923)]
            stroke(batch,path,lambda t:width*(1.+.23*cos(29*t+.4*j)),.000236+j*.000027,
                   stone if j!=1 else mats['rubbermark'],strength=lambda u:force*(1.+.4*sin(20*u+i)),soft=True)
        # Only the high ridges show. Skip most of a print. Rub out a
        # crossing with the toe of the boot and a smear of buffing wax.
        for j in range(rng.randint(3,6)):
            u0=.011*j-.023
            side=-1 if j==2 else 1
            run=rng.uniform(.020,.057)
            path=[pt(u0+.004*cos(v*3)+.0021*sin(v*7+j),side*.036-side*v*run)
                  for v in (k/12 for k in range(13))]
            stroke(batch,path,.0065,.000172+j*.000026,stone,soft=True,
                   strength=lambda u:force*(.91+.31*cos(27*u+j)))
        for j in range(2):
            path=[pt(-.036+v*.081,.02-.014*j-.013*v*v) for v in (k/15 for k in range(16))]
            stroke(batch,path,.032,.00031+j*.000027,chalk if j else stone,
                   strength=.21 if i==5 else .103,soft=True)
    batch.put(coll,root,shadow=False)
    # Edges of a larger clean-down beside the near knee. These arcs are
    # outside the clover exclusion square, dying away before the fasteners.
    b=Mesh('Old clean down',crown(35.,-.38))
    for i in range(7):
        path=circle(35.583+.004*sin(i),-.148,.261+.009*i,
                    -2.13+.073*i,rng.uniform(.73,1.40),48,.95)
        path=[p for p in path if p[1]<-.365]
        stroke(b,path,rng.uniform(.002,.013),.00011+i*.000024,
               mats['scour'] if i%3 else dirt,soft=True,
               strength=lambda u:.195+.115*sin(u*18+.78*i))
    b.put(coll,root,shadow=False)


def painted_joints(coll,root):
    """The paint line passes over the frame joint, and over the heads
    either side of it. Match the exposed ends at both edges of the
    stripe. Visible aft portion on the port side of the barrel only."""
    b=Mesh('Enamel over two frames',(39.5,-1.408,base.AXIS_H+shared.WINDOW_Z))
    seat=metal('Varnish in joint','#651D28',.418,.115,.14)
    edge=metal('Rolled red edge','#AC2937',.275,.093,.25)
    colour=metal('Repainted over countersinks',shared.TEST_RED,.306,.09,.26)
    oxide=metal('Old red edging','#862132',.376,.145,.22)
    def side(x,z,d):
        return (x,-sqrt(base.RADIUS**2-z*z)-.003-d,base.AXIS_H+z)
    def axis(x,z):
        return (0.,-sqrt(1.-(z/base.RADIUS)**2),z/base.RADIUS)
    lo=shared.WINDOW_Z-.5*shared.STRIPE_H
    hi=lo+shared.STRIPE_H
    rng=random.Random(SEED+104)
    for x in FRAMES[3:5]:
        for i in range(67):
            t=lo+i*(hi-lo)/66
            scale=1.+.07*sin(45*t+x)
            profile=((-3.2,.10),(-2.13,.24),(-1.37,.24),(-1.17,.07),
                     (1.20,.07),(1.42,.31),(2.08,.33),(3.14,.10))
            cur=[b.vert(side(x+u*scale*.001,t,v*.001)) for u,v in profile]
            if i:
                for j,mat in enumerate((colour,oxide,seat,seat,seat,edge,colour)):
                    b.connect(prev[j:j+2],cur[j:j+2],mat)
            prev=cur
        # The first joint runs right alongside a window. Its return masks
        # the heads there. Leave a clean margin for the strip of sealant.
        for half in (-1.,1.):
            for i in range(-63,-45):
                a=(i+.26*half)*.0246
                z=base.RADIUS*cos(a)
                if not lo+.007<z<hi-.007:
                    continue
                u=x+half*.020+rng.uniform(-.00046,.00046)
                if abs(z-shared.WINDOW_Z)<.17 and min(abs(u-w) for w in shared.WINDOW_X)<.125:
                    continue
                v=z+rng.uniform(-.00042,.00042)
                k=rng.random()
                inner=edge if k>.89 else colour
                lip=seat if k>.62 else oxide
                b.lathe(side(u,v,0),axis(u,v),[(.0057,-.000135),(.00472,.000155),
                        (.00374,.000141),(.00302,.00038),(.00234,.00041)],
                        [lip,lip,inner,inner],10,inner)
    b.put(coll,root,shadow=False)


def sills(coll,root,mats):
    """Reveal at the port-side windows over the aft wing, including
    the red plug. Keep the original apertures, blank and livery. Six mm
    of rolled metal protects the outside of the twelve mm rubber key."""
    sills=Mesh('Port window lips',(38.,-1.40,base.AXIS_H+shared.WINDOW_Z))
    packing=metal('Window seal','#373538',.526,.09)
    bed=metal('Window cement','#6A473E',.55,.16)
    land=metal('Port return','#979791',.288,.49,.12)
    matt=metal('Protected edge','#7D7E7C',.37,.55,.11)
    varnish=metal('Window rebate','#931F30',.36,.114,.186)
    cold=metal('Laminated edge','#465259',.157,.29,.38)
    # Rim centres are taken from the same profile as the glazing.
    def outside(x,z,d):
        return x,-sqrt(base.RADIUS**2-z*z)-d,base.AXIS_H+z
    for i,x in enumerate(shared.WINDOW_X):
        if not 35.2<x<42.4: continue
        blank=i in shared.PLUGS
        profile=[(.021,.0028),(.018,.0044),(.0165,.0062),(.0158,.0087),
                 (.0141,.0100),(.0120,.0107),(.0106,.0110),(.0086,.0103),
                 (.0073,.0102),(.0064,.0111),(.0028,.0112),(.0013,.0106),
                 (.0,.0098),(-.0018,.0084),(-.0025,.0065)]
        for j,(d,h) in enumerate(profile):
            pts=shared._perimeter(x,shared.WINDOW_Z,shared.WINDOW_W+2*d,
                                  shared.WINDOW_H+2*d,shared.WINDOW_R+d,12)
            row=[]
            for k,(u,v) in enumerate(pts):
                # Straight sections follow the compound curvature too.
                a,b=pts[(k+1)%len(pts)]
                count=8 if abs(b-v)>.11 else 1
                for q in range(count):
                    uu,vv=u+(a-u)*q/count,v+(b-v)*q/count
                    row.append(sills.vert(outside(uu,vv,h)))
            if j:
                finish=[varnish,bed,matt,land if i%3 else matt,land,matt,
                        packing,mats['slot'],packing,packing,mats['rubber'],
                        mats['slot'],varnish if blank else cold,packing][j-1]
                sills.connect(prev,row,finish,loop=True)
            prev=row
    sills.put(coll,root)
    # The glossy outer layer still reflects the real sky. Behind that,
    # each shaded well has a slightly different density. Keep S2 quiet.
    obj=jet('Windows')
    if obj.data.vertices[0].co.y>0.:
        obj=jet('Windows.001')
    mat=obj.data.materials[0].copy()
    mat.name=ID+'_Port laminate'
    g=Shader(mat)
    xyz=g.node('SeparateXYZ','Through the pane',(-1440,405),g.xyz)
    sky=g.remap('Well',(-1180,400),xyz.outputs[2],0.,1.,.235,.443)
    temper=g.noise('Interior shadow',(-1290,45),3.71,1.4)
    v=g.math('MULTIPLY_ADD',(-898,323),temper,.55,sky)
    # The outside pane projects a small distance past the opaque inner
    # window. A second curved boundary is visible inside the lower seal.
    # Keep the gradient from reading as a flat painted ellipse.
    pz=g.math('SUBTRACT',(-1250,1098),xyz.outputs[2],shared.WINDOW_Z-.013)
    z=g.math('ABSOLUTE',(-1017,1128),pz)
    z=g.math('MAXIMUM',(-836,1128),g.math('SUBTRACT',(-927,1425),z,.062),.0)
    xpos=g.math('SUBTRACT',(-1477,1690),xyz.outputs[0],13.885+.013)
    px=g.math('PINGPONG',(-1237,1710),xpos,.2665)
    x=g.math('MAXIMUM',(-773,1776),g.math('SUBTRACT',(-975,1680),px,.022),.0)
    radius=g.node('CombineXYZ','Glazing',(-595,1357),x,z,.0).outputs[0]
    d=g.node('VectorMath','Well',(-361,1430),radius,operation='LENGTH').outputs['Value']
    lip=g.remap('Inner step',(-145,1501),d,0.,1.,.043,.050)
    roll=g.remap('Rolled shoulder',(-135,1180),d,1.,0.,.050,.054)
    rim=g.math('MULTIPLY',(49,1477),lip,roll)
    lining=g.math('MULTIPLY',(43,1186),rim,.393)
    # Colour behind the laminate, with the less-oblique bottom lip
    # receiving more diffuse fill from the wing.
    mix=g.node('MixRGB','Shade',(-481,306),v,shared._linear('#5B6870'),shared._linear('#19242E'))
    mix=g.node('MixRGB','Inner shadow',(251,1157),lip,mix.outputs[0],shared._linear('#152331'))
    mix=g.node('MixRGB','Inner rim',(478,1196),lining,mix.outputs[0],shared._linear('#68747F'))
    g.p.location=(742,541)
    next(n for n in g.tree.nodes if n.type=='OUTPUT_MATERIAL').location=(1090,542)
    g.to('Base Color',mix.outputs[0])
    scuff=g.noise('Wiped perspex',(-1160,-336),65.,2.7)
    g.to('Roughness',g.remap('Acrylic',(-539,-20),scuff,.106,.21))
    g.to('Coat Weight',.59)
    g.to('Coat Roughness',.124)
    g.to('Metallic',.221)
    slot=len(obj.data.materials)
    obj.data.materials.append(mat)
    obj.data.polygons.foreach_set('material_index',[slot if p.material_index==0 and
        35.2<p.center.x<42.4 else p.material_index for p in obj.data.polygons])


# Upper wing. The plan of the walk, doors, registration, service
# apertures and major joints are supplied with the aircraft.
def fairings(coll,root,mats):
    """A swept fillet under the window band. Tangent to the tube and
    the ogive at the two ends. Feather into the shared model fore and aft."""
    m=metal('Root paint', '#E5E4DD',.346,.055,.212)
    g=Shader(m)
    u=g.vec('MULTIPLY',(-1509,317),g.xyz,(11.,53.,65.))
    brush=g.noise('Fairing run',(-1224,285),1.,2.2,u,.453)
    g.to('Roughness',g.remap('Walk edge',(-810,223),brush,.302,.386))
    g.to('Coat Roughness',g.remap('Binder',(-810,-79),brush,.232,.324))
    g.to('Normal',g.bump('Rub down',(-557,-338),brush,.61,.00042))
    tone=g.math('MULTIPLY_ADD',(-846,610),brush,.165,.9175)
    g.to('Base Color',g.vec('MULTIPLY',(-493,523),shared._linear('#E5E4DD')[:3],tone))
    for sign,side in SIDES:
        b=Mesh(side+' root',wing(36,sign*1.6))
        fasteners=Mesh(side+' fillet screws',wing(38.5,sign*1.55))
        rng=random.Random(SEED+916)
        for j in range(FILLET_ROWS+1):
            s=28.39+(43.28-28.39)*j/FILLET_ROWS
            k=min(1.,j/16,(FILLET_ROWS-j)/18)
            k=k*k*(3-2*k)
            z=shared._wing_z(s,1.43)
            start=z+.196*k-.010*(1.-k)
            angle=sign*(pi*.5-atan2(start,sqrt(base.RADIUS**2-start**2)))
            p=base.skin(s,angle,-.001)
            q=Vector(wing(s,sign*(1.679-.39*(1.-k)),-.0012))
            # The skin is inside the coat at both cut lines.
            a=p+Vector((0.,sign*cos(abs(angle)),-sin(abs(angle))))*.116*k
            c=q-Vector((0.,sign,
                    (shared._wing_z(s,abs(q.y)+.01)-shared._wing_z(s,abs(q.y)-.01))/.02))*.144*k
            def fillet(t):
                v=1.-t
                return p*(v*v*v)+a*(3*v*v*t)+c*(3*t*t*v)+q*(t*t*t)
            if sign<0:
                root_fixings(fasteners,s,fillet,rng,mats)
            # At the upper rim the sealant beds onto the shoulder.
            sections=(0.,.050,.105,.114,.120,.140)+tuple(i/18 for i in range(3,19))
            cur=[b.vert(fillet(t)) for t in sections]
            if j:
                b.connect(prev[:3],cur[:3],m,flip=sign>0)
                b.connect(prev[2:4],cur[2:4],mats['lip'],flip=sign>0)
                b.connect(prev[3:5],cur[3:5],mats['joint'],flip=sign>0)
                b.connect(prev[4:],cur[4:],m,flip=sign>0)
            prev=cur
        b.put(coll,root)
        fasteners.put(coll,root,shadow=False)
        t=sign*1.678
        seam=Mesh(side+' root seal',wing(36,t))
        for a,c in zip(WING_JOINTS[:-1],WING_JOINTS[1:]):
            path=line(a,t,c,t,ceil((c-a)/.042))
            stroke(seam,path,.005,.00059,mats['joint'],wing,wing_n)
            for j in range(1,4):
                x=a+j*.089
                y=t+sign*.022
                seam.lathe(wing(x,y,.0002),wing_n(x,y),
                        [(.0062,.00002),(.0054,.00032),(.0041,.00054)],
                        [mats['joint'],mats['button']],12,mats['button'])
        # Curve inboard as the fairing runs out. Meet the last true
        # transverse joint at 43.28, return under the skin at the front.
        for s0,s1,y in ((WING_JOINTS[-1],43.28,1.58),(WING_JOINTS[0],28.39,1.396)):
            path=[]
            for j in range(41):
                u=j/40.
                path.append((s0+(s1-s0)*u,t+(sign*y-t)*(u*u*u)))
            stroke(seam,path,.005,.00059,mats['joint'],wing,wing_n)
        seam.put(coll,root,shadow=False)
        rub=Mesh(side+' polish on root',wing(36,t))
        sx=40.11 if sign<0 else 38.488
        for i in range(5):
            y=t+sign*(.017+i*.013)
            path=[(x,y+.009*sin(x*12+i*.72)) for x,_ in line(sx-.111+.008*i,0,sx+.241-.024*i,0,21)]
            stroke(rub,path,.025-.002*i,.00042+i*.000038,mats['smear'],wing,wing_n,
                   strength=lambda u:.78+.22*cos(u*19.),soft=True)
        rub.put(coll,root,shadow=False)
        sill=Mesh(side+' overwing threshold',wing(33,t))
        # Entry at the shared .54 m overwing door. Most rubbed just outside
        # the root seal, where a shoe finds purchase after the curve.
        x=13.885+.533*(29 if sign<0 else 36)
        for i in range(9):
            w=1.794+.027*i
            path=circle(x-.13+.024*i,sign*w,.135,radians(15+4*i),1.23,24,.59)
            stroke(sill,path,.052,.00032+.000025*i,
                   mats['rubbermark' if i in (2,3,5) else 'scour'],wing,wing_n,
                   strength=.33 if i==2 else .224,soft=True)
        sill.put(coll,root,shadow=False)


def walk_paint():
    """A thin flour of grit in binder. Newly painted around the rim, buffed
    and faintly grey underfoot. No opaque black asphalt or extra dashes."""
    mat=metal('Walk compound','#D7D7CA',.51,.022,.05)
    g=Shader(mat)
    wear=g.node('Attribute','Tread',(-1420,123),attribute_name=ID+'_Pressure').outputs['Fac']
    coarse=g.noise('Binder',(-1178,-260),35,2.4)
    grit=g.noise('Pumice',(-1178,-624),180,1.7)
    edge=g.math('MULTIPLY_ADD',(-839,120),coarse,1.02,.49)
    rub=g.math('MULTIPLY',(-563,156),edge,wear)
    g.to('Base Color',g.node('MixRGB','Thin film',(-239,306),rub,WHITE,
                              shared._linear('#B6B4AA')).outputs[0])
    g.to('Roughness',g.remap('Step',(-251,35),rub,.457,.356))
    g.to('Normal',g.bump('Grit',(-280,-386),grit,.47,.00024))
    return mat


def walk(sgn,side,mat,coll,root):
    """One path, made as two strips following the flared shared key line."""
    b=Mesh(side+' walk',wing(38.5,sgn*2.72))
    # A few different routes over the walk, drifting sideways at the turn.
    # Nonperiodic centres keep the wear from reading as a repeated weave.
    rng=random.Random(SEED+619+sgn)
    traffic=[]
    for lane in (-1.,1.):
        for k in range(4):
            u=1.84+k*.49+rng.uniform(-.13,.13)
            s=38.22+.16*(u-2.)+.17*lane+rng.uniform(-.09,.09)
            traffic.append((s,u,.132,.251,rng.uniform(.135,.295)))
    traffic.extend(((37.91,3.71,.32,.13,.22),(38.60,3.68,.24,.13,.19),
                    (39.03,3.63,.19,.16,.342),(39.66,3.56,.20,.12,.235)))
    def strip(t0,t1,n,left,right,count):
        for i in range(n+1):
            v=i/n
            t=t0+(t1-t0)*v
            x0,x1=left(t),right(t)
            cur=[]
            for j in range(count+1):
                x=x0+(x1-x0)*j/count
                # Unequal traffic on shoulder and stem.
                pressure=.29+sum(1.35*f*exp(-((x-s)/a)**2-((t-u)/b)**2)
                                  for s,u,a,b,f in traffic)
                cur.append(b.vert(wing(x,t*sgn,.00032),wing_n(x,t*sgn),pressure))
            if i:
                b.connect(prev,cur,mat,flip=sgn<0)
            prev=cur
    strip(1.688,3.396,55,lambda t:37.755,lambda t:38.716+.405*(t-1.37),58)
    strip(3.396,3.91,20,lambda t:37.186,lambda t:39.982,96)
    b.put(coll,root,shadow=False)


def fit_cover_joints(paint,side,sign):
    """The upper cross-joint at s35.9 runs through the centres of a row
    of circular covers in the template. Keep the full outer circles, stop
    the four small bars at each lip. Trim last fragments under our fillet.
    The private data are the existing seam ink only. No shell re-meshing."""
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(paint.data)
    discard=[]
    for f in bm.faces:
        if len(f.verts)!=4 or f.normal.z<.1:
            continue
        s=f.calc_center_median().x
        if min(abs(s-x) for x in WING_JOINTS[1:4])>.00015:
            continue
        if max(v.co.x for v in f.verts)-min(v.co.x for v in f.verts)>.005:
            continue
        t0=min(abs(v.co.y) for v in f.verts)
        t1=max(abs(v.co.y) for v in f.verts)
        if t1-t0<.09:
            continue
        lo,hi=max(t0,1.677),t1
        if abs(s-35.90)<.00015:
            for y in (1.96,3.47,5.07,6.76):
                if s<=shared._wing_le(y)+1.10:
                    continue
                if lo<y+.109 and hi>y-.109:
                    if lo<y-.109:
                        hi=y-.109
                    else:
                        lo=y+.109
        if hi<lo+.0001:
            discard.append(f)
        elif lo!=t0 or hi!=t1:
            for v in f.verts:
                t=lo if abs(v.co.y)<(t0+t1)*.5 else hi
                v.co.y=sign*t
                v.co.z=shared._wing_z(v.co.x,t)+.0009
    bmesh.ops.delete(bm,geom=discard,context='FACES')
    new=bpy.data.meshes.new(ID+'_'+side+' hatch breaks')
    new.materials.append(paint.data.materials[0])
    bm.to_mesh(new)
    bm.free()
    new.update()
    paint.data=new


def wing_lacquer(m):
    """The same enamel, flattened by the broad wing.
    Follow the polishing direction down the chord. The difference is in the
    edge of the reflection. Do not darken the plane with a weathering map."""
    g=Shader(m)
    sheet=g.vec('MULTIPLY',(-1489,437),g.xyz,(2.84,4.3,5.))
    brush=g.vec('MULTIPLY',(-1489,-249),g.xyz,(17.4,57.,63.))
    coarse=g.noise('Machined sheet',(-1159,450),1.,1.65,sheet,.41)
    fine=g.noise('Rub down',(-1159,-104),1.,2.61,brush,.42)
    k=g.math('MULTIPLY_ADD',(-857,235),coarse,.28,fine)
    g.to('Roughness',g.remap('Enamel',(-314,137),k,.259,.37,.29,.95))
    g.to('Coat Roughness',g.remap('Seal',(-380,-201),fine,.129,.225))
    g.to('Coat Weight',.345)
    satin=g.math('MULTIPLY_ADD',(-594,430),k,.122,.92192)
    g.to('Base Color',g.vec('MULTIPLY',(-241,460),satin,WHITE[:3]))
    relief=g.bump('Wing',(-792,-393),coarse,.8,.0032)
    surface=g.bump('Paint',(-566,-501),fine,.56,.000218,relief)
    g.to('Normal',surface)
    g.to('Coat Normal',surface)


def cover_faces(coll,root,mats):
    """Repainted covers in the shared dark rings at three stock pitches,
    plus the small infill plates. No marks cross the walk keys."""
    faded=trace('Old touch up','#C1BEB3',.423,.30)
    new=trace('New touch up','#F5F6EF',.26,.181)
    for sign,side in SIDES:
        rng=random.Random(SEED+248+sign)
        b=Mesh(side+' plate finishes',wing(38,2.65*sign))
        stock=[(20.30+n*.975,t,.147 if n%3==0 else .110) for n,t in STOCK_COVERS+WALK_COVERS]
        if sign>0:
            stock.extend((20.30+n*.975,5.07,.147 if n%3==0 else .11) for n in range(16,23))
        for k,(s,t,r) in enumerate(list(RINGS)+stock):
            y=t*sign
            light=k in ((1,4,6,10) if sign>0 else (0,5,9,11))
            mat=new if light else faded
            strength=rng.uniform(.45,.82) if light else rng.uniform(.185,.383)
            angle=rng.uniform(-pi,pi)
            # The walk is a 0.32 mm applied coat. The area under a lid
            # was masked. Bring those five per side up through the binder,
            # still well under the existing keys, screws and rings.
            on_walk=len(RINGS)+len(STOCK_COVERS)<=k<len(RINGS)+len(STOCK_COVERS)+len(WALK_COVERS)
            if on_walk:
                mat=faded
                strength=rng.uniform(.265,.50)
            h=.000447 if on_walk else .00017
            ctr=b.vert(wing(s,y,h),wing_n(s,y),strength)
            def ring(t):
                arc=[]
                for i,(x,Y) in enumerate(circle(s,y,t*(r-.003),angle,n=42)):
                    theta=tau*i/42
                    pressure=strength+(.245+.127*cos(theta)+.071*cos(5*theta))*(t**7)
                    arc.append(b.vert(wing(x,Y,h),
                                      wing_n(x,Y),pressure))
                return arc
            a=ring(.42)
            for i in range(len(a)):
                b.face(mat,(ctr,a[i-1],a[i]),smooth=True)
            for u in (.81,.946,1.):
                c=ring(u)
                b.connect(a,c,mat,loop=True,flip=True)
                a=c
            if k in (0,2,4,8):
                # Traces from easing a reluctant cover up, under the rim.
                for j in range(2):
                    arc=circle(s,y,r+.005+.0034*j,angle-j*.11,.61-.14*j,22)
                    stroke(b,arc,.0066-.0022*j,.00022+.000025*j,
                           mats['scour' if not j else 'grit'],wing,wing_n,
                           strength=.39+.13*j,soft=True)
            if k < len(RINGS) or on_walk:
                continue
            if k in (4,8,10) and (s<34.8 or (sign<0 and s<37.8)):
                # Two small extraction sockets on a few plainer blank covers.
                for th in (angle,angle+pi):
                    x,Y=s+(r-.019)*cos(th),y+(r-.019)*sin(th)
                    b.lathe(wing(x,Y,.00032),wing_n(x,Y),
                        [(.0053,-.00022),(.005,.0003),(.0038,.00034)],
                        [mats['lip'],mats['nickel']],16,mats['shade'])
        b.put(coll,root,shadow=False)


def wing_finish(coll,root,mats):
    walk_mat=walk_paint()
    for sign,side in SIDES:
        # Confine all finish changes to polygons on the upper wing.
        ob=jet(side+'.Ogive')
        m=ob.data.materials[0].copy()
        m.name=ID+'_'+side+' upper enamel'
        wing_lacquer(m)
        ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',
                    [int(poly.normal.z>0 and poly.center.x>28.) for poly in ob.data.polygons])
        walk(sign,side,walk_mat,coll,root)

        # Hatches and seam paint shouldn't cut black slots across the wing.
        paint=jet(side+'.Skin.seam')
        fit_cover_joints(paint,side,sign)
        seam=paint.data.materials[0].copy()
        seam.name=ID+'_'+side+' upper seam'
        p=bsdf(seam)
        p.inputs['Base Color'].default_value=shared._linear('#BDBCB4')
        p.inputs['Metallic'].default_value=.115
        paint.data.materials.append(seam)
        paint.data.polygons.foreach_set('material_index',
                  [int(poly.normal.z>0 and poly.center.x>28.) for poly in paint.data.polygons])
    # Inspection only. The shared starboard registration sits high and clear
    # of the ring runs. Do not duplicate either it or the lettering.
    reg=jet('Starboard.WingReg')
    if reg.type=='MESH' and len(reg.data.vertices):
        zmin=min(v.co.z-shared._wing_z(v.co.x,v.co.y) for v in reg.data.vertices)
        print('BACK Starboard paint minimum clearance %.2f mm'%(1000*zmin))


def plate_leaf(b,x,y,w,h,r,mat,level):
    """Thin sprayed lid, on the local wing. Supported right to the rim."""
    loop=rect(x,y,w,h,r)
    center=b.vert(wing(x,y,level),wing_n(x,y))
    for i,t in enumerate((.23,.54,.78,.98,1.)):
        row=[]
        for X,Y in loop:
            u=x+(X-x)*t
            v=y+(Y-y)*t
            row.append(b.vert(wing(u,v,level if i<4 else level-.000081),wing_n(u,v)))
        if i==0:
            for j in range(len(row)):
                b.face(mat,(center,row[j-1],row[j]),True)
        else:
            b.connect(prev,row,mat,loop=True,flip=True)
        prev=row


def panel_clasp(b,x,y,sg,mats):
    """The recessed pull sits in a stadium-shaped pocket. Two pins and a
    scallop where fingers or the nose of a screwdriver can get under it."""
    x+=.133
    plate_leaf(b,x,y,.082,.034,.016,mats['shade'],.00050)
    stroke(b,rect(x,y,.082,.034,.016),.003,.0008,mats['matt'],wing,wing_n,closed=True)
    for j,(dt,h) in enumerate(((-.007,.00044),(-.006,.00167),(-.005,.00215),
                              (.0048,.00215),(.006,.00169),(.007,.00044))):
        t=y+dt
        cur=[b.vert(wing(x+u,t,h+v)) for u,v in
              ((-.029,-.00015),(-.026,.00001),(-.012,0),(.023,0),(.027,-.0001))]
        if j:
            b.connect(prev,cur,mats['cad' if j==3 else 'matt'])
        prev=cur
    for u in (-.029,.028):
        b.lathe(wing(x+u,y),wing_n(x+u,y),[(.0043,.0003),(.0039,.00175),(.0034,.00228)],
                 [mats['slot'],mats['nickel']],14,mats['matt'])
    # A dragged crescent away from the edge, more visible on the port side.
    for j in range(4):
        path=circle(x+.002,y,.026+.0035*j,sg*pi/2-.75,.91+.114*j,19,.827)
        stroke(b,path,.006,.00055+j*.000029,mats['scour' if j>0 else 'grit'],
               wing,wing_n,strength=(.78 if sg<0 else .57),soft=True)


def access_panels(coll,root,mats):
    sprayed=[metal('Cover warm','#E0E0D6',.316,.069,.23),
             metal('Cover cool','#F4F4EC',.357,.05,.28)]
    rng=random.Random(SEED+5)
    for sg,side in SIDES:
        # Scattered smaller inspection covers between, not on top of, the
        # three inboard runs at 1.96, 3.47 and 5.07. Same diameter family.
        b=Mesh(side+' inspection rings',wing(36,sg*2.94))
        for i,(x,t,r) in enumerate(RINGS):
            y=sg*t
            stroke(b,circle(x,y,r),.0035,.00057,mats['joint'],wing,wing_n,closed=True)
            stroke(b,circle(x,y,r-.0034),.0021,.00058,mats['lip'],wing,wing_n,closed=True)
            for j in range(8):
                a=tau*(j+.15)/8
                xx,yy=x+(r-.014)*cos(a),y+(r-.014)*sin(a)
                b.lathe(wing(xx,yy,.00017),wing_n(xx,yy),[(.0047,.0001),(.0041,.0005),(.0034,.00063)],
                        [mats['joint'],mats['lip']],12,mats['button' if j%3 else 'lip'])
            if i==2:
                b.lathe(wing(x,y,.0001),wing_n(x,y),
                        [(.012,.0001),(.011,.00048),(.009,.00069)],
                        [mats['shade'],mats['nickel']],24,mats['matt'])
                stroke(b,[(x-.006,y-.006),(x+.006,y+.006)],.003,.0011,mats['slot'],wing,wing_n)
        b.put(coll,root,shadow=False)

        x,t=SERVICE_PANELS[sg]
        y=sg*t
        b=Mesh(side+' test panel',wing(x,y))
        plate_leaf(b,x,y,.504,.349,.05,sprayed[int(sg>0)],.000286)
        for w,h,r,width,material in ((.511,.356,.054,.0045,'joint'),(.503,.348,.05,.0022,'lip')):
            stroke(b,rect(x,y,w,h,r),width,.00065,mats[material],wing,wing_n,closed=True)
        for u,v in ((0.,.151),(.152,.151),(.231,.085),(.231,-.085),
                    (.152,-.151),(0.,-.151),(-.152,-.151),(-.231,-.085),(-.231,.085),(-.152,.151)):
            xx,yy=x+u,y+v
            b.lathe(wing(xx,yy,.00024),wing_n(xx,yy),[(.0075,.00011),(.0064,.00044),(.0057,.00066)],
                    [mats['shade'],mats['lip']],16,mats['nickel' if u<0. else 'matt'])
            a=rng.uniform(-pi,pi)
            dx,dy=.0049*cos(a),.0049*sin(a)
            stroke(b,[(xx-dx,yy-dy),(xx+dx,yy+dy)],.0018,.00104,mats['slot'],wing,wing_n)
        panel_clasp(b,x,y,sg,mats)
        # Two faded alignment slashes and the traces of a lever stroke.
        if sg>0:
            for end in (-1,1):
                u=x+end*.252
                t=y-.069
                stroke(b,line(u-.014,t,u+.015,t+.002,8),.008,.00095,mats['matt'],wing,wing_n)
            for k in range(6):
                path=circle(x+.246,y-.11,.049-.0051*k,-1.63,1.45,16)
                stroke(b,path,.0069,.00033+k*.000021,mats['dust' if k in (2,4) else 'scour'],
                       wing,wing_n,strength=.52,soft=True)
        b.put(coll,root,shadow=False)
    b=Mesh('Drag outside walk',wing(39.,4.206))
    line1=[(x,4.16+.10*u+.018*sin(u*3.8)) for x,u in line(38.411,0.,39.213,1.,61)]
    stroke(b,line1,lambda u:.011+.006*cos(34*u),.00043,mats['rubbermark'],wing,wing_n,
           soft=True,strength=lambda u:.462+.18*sin(18*u))
    b.put(coll,root,shadow=False)


def wing_returns(coll, root, mats):
    """Shallow rolled reveals inside the existing dark keys. Light can
    glance off the rim and out of the screwdriver depressions. Preserve
    the unbroken stretches between the routes in the wing photograph."""
    alloy = metal('Satin return','#D8D6CB',.29,.37,.12)
    putty = metal('Old stopping','#B4AC9A',.43,.17)
    warm = metal('Touched in','#CECABF',.36,.13,.17)
    silver = metal('Relieved head','#BCBAB0',.251,.52,.086)
    # Which of the stock circular panels are visible along the upper walk.
    for sign,side in SIDES:
        b=Mesh(side+' inner lips',wing(39.,3.*sign))
        rng=random.Random(SEED+881+sign)
        paths=((1.96,18,23),(3.47,19,21)) if sign<0 else (
               (1.96,17,23),(3.47,15,23),(5.07,16,22),(6.76,18,18))
        for t,n0,n1 in paths:
            y=sign*t
            for n in range(n0,n1+1):
                x=20.30+n*.975
                if x<shared._wing_le(y)+1.1:
                    continue
                keyed=n%3==0
                r=.147 if keyed else .110
                # Light fillet just outside and a narrow turn of exposed
                # metal on the recess. On some lids this was painted over.
                fill=rng.choice((mats['lip'],warm,alloy))
                under=rng.choice((mats['shade'],putty,mats['joint']))
                courses=((.0035,.19),(.0011,.47),(.0,.38),(-.005,.50),
                         (-.00545,.965),(-.0078,.98),(-.0107,.50))
                for j,(dr,h) in enumerate(courses):
                    row=[b.vert(wing(s,u,h*.001)) for s,u in circle(x,y,r+dr,n=60)]
                    if j and j!=3:
                        b.connect(prev,row,(warm,mats['lip'],under,under,fill,fill)[j-1],loop=True)
                    prev=row
                # A repeatable fastener geometry with individual screwdriver
                # angles and differing amounts of precious bright metal left.
                if keyed:
                    for k in range(8):
                        a=k*pi/4
                        s=x+.124*cos(a)
                        u=y+.124*sin(a)
                        b.lathe(wing(s,u),wing_n(s,u),[(.0105,.00031),(.0091,.00081),
                                (.0077,.00095),(.0068,.00078)],
                                [fill,warm,under],12)
                else:
                    opposite=rng.uniform(.12,pi)
                    for k in (0,1):
                        a=opposite+k*pi
                        s=x+.089*cos(a)
                        u=y+.089*sin(a)
                        b.lathe(wing(s,u),wing_n(s,u),[(.0081,.00040),(.0074,.00080),
                                (.0058,.00087),(.00535,.00101),(.00475,.00120)],
                                [fill,under,mats['slot'],silver],12,silver if k else fill)
                        yaw=rng.uniform(-pi,pi)
                        dx,dy=.0046*cos(yaw),.0046*sin(yaw)
                        stroke(b,[(s-dx,u-dy),(s+dx,u+dy)],.0024,.00126,mats['slot'],wing,wing_n)
                # Little sheltered fans of grey at the downwind edge,
                # longer on the older removable plates. Keep clear of ink.
                if (n,t) in ((18,3.47),(18,1.96),(19,5.07),(21,3.47),(16,3.47),(21,1.96)):
                    a=rng.uniform(-.64,.36)
                    for j in range(rng.randint(2,4)):
                        x0=x+(r+.008)*cos(a)
                        t0=y+(r+.008)*sin(a)+j*.011
                        dx=rng.uniform(.049,.225)
                        path=[(x0+dx*v,t0+.011*v*v+.0007*sin(16*v)) for v in (i/21 for i in range(22))]
                        stroke(b,path,lambda v:(.019+.004*j)*(1-v*.83),.00061+.000024*j,
                               mats['dust'],wing,wing_n,soft=True,strength=lambda v:(.53-.068*j)*(1.-v))
        b.put(coll,root,shadow=False)


def walk_use(coll,root,mats):
    """Faint suggestions of a sole where people turn onto the walkway.
    Contact is broken up over the grit. Never a stamped whole footprint."""
    graphite=trace('Rubber on pumice','#64635D',.55,.34,
                   substrate=shared._linear('#DCDBD3'),under_rough=.43,under_coat=.06)
    slip=trace('Slip on pumice','#A9A79F',.36,.26,
               substrate=shared._linear('#DCDBD3'),under_rough=.43,under_coat=.06)
    for sign,side in SIDES:
        b=Mesh(side+' walk traffic',wing(38.5,sign*2.45))
        rng=random.Random(SEED+13+sign)
        turns=([(38.14,2.55,2.75),(38.48,3.07,-.81),(38.78,3.68,1.07),
                (37.62,3.73,-.73),(39.12,3.57,-1.1)] if sign>0 else
               [(38.73,2.27,1.07),(38.22,1.96,-1.4)])
        for i,(x,t,a) in enumerate(turns):
            for j in range(rng.randint(3,5)):
                path=circle(x,sign*t,.052+j*.008,a+rng.uniform(-.28,.08),rng.uniform(.75,1.69),17,.88)
                stroke(b,path,rng.uniform(.006,.019),.00052+j*.000021,
                       slip if j%2 else graphite,wing,wing_n,soft=True,
                       strength=lambda u:.34+.14*cos(22*u+j))
            for j in range(2):
                path=[(x+.045*cos(a)+u*.126+j*.014,
                       sign*t+.048*sin(a)+u*.034+.006*sin(u*pi)+j*.018) for u in (k/16 for k in range(17))]
                stroke(b,path,.026-j*.011,.00067+j*.000024,graphite,wing,wing_n,
                       strength=.22 if i in (1,2) else .29,soft=True)
        b.put(coll,root,shadow=False)


def dash_ends(coll,root,mats):
    # Each shared dash is one quad. Scuff the free ends, leave the original
    # plan unaltered, lose the levitating cast shadow from decal clearance.
    for sign,side in SIDES:
        ob=jet(side+'.Skin.ink')
        ob.visible_shadow=False
        me=ob.data.copy()
        me.name=ID+'_'+side+' walk keys'
        ob.data=me
        m=private(ob,side+' faded ink')
        g=Shader(m)
        rng=random.Random(SEED+771+sign)
        wear=[.0]*len(me.vertices)
        for i,p in enumerate(me.polygons):
            # The stencil brush made a rather narrow line. Vary both
            # deposits and the position of the taped edge by millimetres.
            width=rng.uniform(.776,.892)
            ends=[rng.uniform(-.002,.002) for _ in range(2)]
            oxidation=rng.uniform(.033,.26)
            for j,vi in enumerate(p.vertices):
                pt=me.vertices[vi].co
                other=me.vertices[p.vertices[3-j]].co.copy()
                if j<2:
                    half=(pt+other)*.5
                    d=pt-half
                    offset=d.normalized()*ends[j]
                    pt.xy=(half+d*width+offset).xy
                    mate=me.vertices[p.vertices[3-j]].co
                    mate.xy=(half-d*width+offset).xy
                pt.z=shared._wing_z(pt.x,pt.y)+.00145
                # At the 39.8 m bay the original key crosses the lip of a
                # round inspection cover. Mask it tangent to the cover with
                # two millimetres to spare. Keep both existing long edges.
                edge=j in ((0,3) if i==COVER_KEY else (1,2))
                if i==COVER_KEY and edge:
                    pt=me.vertices[vi].co
                    pt.x=39.745-1.82*(abs(pt.y)-3.37)+.0006*sign
                    pt.z=shared._wing_z(pt.x,pt.y)+.00145
                worn=i in WORN_DASHES[sign] and edge
                wear[vi]=(1.26 if worn else oxidation+.026*sin(5.22*i+j))
        me.update()
        attr=me.attributes.new(ID+'_Scuff','FLOAT','POINT')
        attr.data.foreach_set('value',wear)
        pressure=g.node('Attribute','Worn tips',(-959,280),attribute_name=ID+'_Scuff').outputs['Fac']
        patch=g.noise('Chips',(-986,-125),78.,1.95)
        k=g.math('MULTIPLY_ADD',(-721,240),patch,1.38,pressure)
        fray=g.remap('Broken ink',(-503,254),k,.0,1.,.67,1.94)
        g.to('Base Color',g.node('MixRGB','Wear',(-193,216),fray,shared._linear('#898B89'),
                  shared._linear('#D9D8CD')).outputs[0])
        g.to('Roughness',g.remap('Oxidation',(-245,-195),patch,.35,.58))


def snag(coll,root):
    """A few warp threads caught under a QMC screw on an earlier pass.
    The slipstream lies along s. A slower pull changes the tension,
    small waves move downstream in the two loose ends. Integrating the
    tangent holds the length instead of stretching the yarn. Absolute
    keys include an extra pose at either end of the exposure range."""
    a=pi/8
    r=base.PORT_D[0]*.5+.0061
    at=Vector((base.CROWN_X[0]+r*cos(a),r*sin(a),base.CROWN_H+.00187))
    yarn=metal('Cotton pick','#DBD0B9',.78)
    bsdf(yarn).inputs['Sheen Weight'].default_value=.31
    raw=metal('Split end','#E9E4D6',.81)
    bsdf(raw).inputs['Sheen Weight'].default_value=.23
    b=Mesh('Caught warp',at)
    def shape(f,build=False):
        verts=[]
        for k,(length,radius,sh,steps) in enumerate(((.090,.000675,.0,34),
                                                     (.074,.00048,1.42,29),
                                                     (.057,.000409,-1.69,22))):
            pos=at.copy()
            for j in range(steps+1):
                u=j/steps
                local=f-u*2.9
                tug=.74*exp(-((local-24)/6.)**2)+.59*exp(-((local-65)/4.2)**2)
                snap=.128*sin(.47*local-5*u+.5)+.12*cos(.73*local-4*u+sh)
                lift=.121+.089*cos(.219*local)+.079*sin(.338*local+1.09)
                lift+=.49*tug+snap+.295*cos(12*u-sh-.24*local)+.193*sin(21*u-.26*local+sh)
                yaw=.09*sin(.326*local-.2)+.119*cos(7*u-.28*local+sh)+.263*sh*u
                yaw+=.258*sin(9.6*u-.59*local+.18*sh)+base.WIND[1]
                # Two tight kinks at the trapped end, then untwist.
                lift=lift*min(1.,u*9.)+.74*exp(-(u/.067)**2)
                yaw=yaw*min(1.,u*8.)+.53*sin(34*u+sh)*exp(-(u/.248)**2)
                v=Vector((cos(yaw)*cos(lift),sin(yaw)*cos(lift),sin(lift)))
                if j:
                    pos+=v*(length/steps)
                    pos.z=max(pos.z,base.bare_roof(pos.y)+radius+.00022)
                tangent=Vector((-sin(yaw),cos(yaw),0.))
                across=v.cross(tangent)
                twist=17*u+.9*sin(14*u-.56*local)*u+sh
                size=radius*(1.+.34*sin(39*u+k))*(1-.85*u**4)
                row=[]
                for q in range(6):
                    phi=tau*q/6.
                    point=pos+size*(1.53*cos(phi)*(cos(twist)*tangent+sin(twist)*across)
                                  +.72*sin(phi)*(-sin(twist)*tangent+cos(twist)*across))
                    if build:
                        row.append(b.vert(point))
                    else:
                        verts.extend(point-at)
                if build:
                    if j:
                        b.connect(prev,row,yarn if not k else raw,loop=True)
                    else:
                        b.face(yarn,row[::-1])
                    prev=row
            if build:
                b.face(raw,prev)
        return verts
    shape(-1,True)
    obj=b.put(coll,root)
    basis=obj.shape_key_add(name=ID+'_Selvage',from_mix=False)
    keys=obj.data.shape_keys
    keys.name=ID+'_Cotton in the wind'
    keys.use_relative=False
    basis.interpolation='KEY_CATMULL_ROM'
    for f in range(1,220,2):
        key=obj.shape_key_add(name=ID+'_Thread %03d'%f,from_mix=False)
        key.interpolation='KEY_CATMULL_ROM'
        key.data.foreach_set('co',shape(f))
    for frame,value in ((-1,0.),(f,key.frame)):
        keys.eval_time=value
        keys.keyframe_insert(data_path='eval_time',frame=frame)
    action=keys.animation_data.action
    action.name=ID+'_Cotton lift'
    for curve in action.fcurves:
        for p in curve.keyframe_points:
            p.interpolation='LINEAR'


def build():
    """Refine assigned JET surfaces and link new pieces under BACK_Apron."""
    coll,root=base.package(ID)
    enamel()
    trim_iap()
    dress_joints()
    optics()
    mats=finishes()
    station_rims(coll,root,mats)
    access_lids(coll,root,mats)
    hatch_use(coll,root,mats)
    splices(coll,root,mats)
    lap_returns(coll,root,mats)
    handling(coll,root,mats)
    used_skin(coll,root,mats)
    painted_joints(coll,root)
    sills(coll,root,mats)
    fairings(coll,root,mats)
    wing_finish(coll,root,mats)
    cover_faces(coll,root,mats)
    access_panels(coll,root,mats)
    dash_ends(coll,root,mats)
    wing_returns(coll,root,mats)
    walk_use(coll,root,mats)
    snag(coll,root)
