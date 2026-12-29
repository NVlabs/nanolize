"""Fort-Lamy 23/05. A dry, thin coat following the stones in the bitumen.

All coordinates live in the field's frame. z is identical across the coat.
Old offsets and overspray share an edge with the main mark. Holes reveal
the actual pavement. Rubber, all moving ground transforms and lights live
elsewhere. Only loose silt on the edge moves independently of the bed.

On approach, follow the comb, d00 at f35 and b300S near f76. On rollout
b900P and d12 appear together. Keep the fresh length of d15 between
x -610 and -601 pale for the join. Along-strip variation is deliberately
grouped over several metres to survive a metre or more of shutter travel.
"""
from math import ceil, sin, exp, hypot
from random import Random
import bpy
import base
import shared

SEED = 19730630
EDGE_SEED, DASH_SEED, COMB_SEED, ZONE_SEED = 300, 400, 600, 700
ENDS = ('23','05')
SIDES = (-1,1)
DIGIT_LENGTH, DIGIT_WIDTH, DIGIT_GAP = 12., 4., 3.
DIGIT_SETBACK = 12.   # clear of the back of the comb
STENCIL_STEP = .169
HERO_DASH = 15        # x -583 ... -613, bar 76
AIM_AT = 300
LIMIT = 45000
N_DASHES = len(base.DASH_STARTS)
N_EDGES = len(SIDES)
N_NUMBERS = len(ENDS)
N_FINGERS = len(base.FINGER_X)*len(SIDES)*len(base.FINGER_Y)
N_AIMS = len(ENDS)*len(SIDES)*base.BLOCKS.count(AIM_AT)
N_BLOCKS = len(ENDS)*len(SIDES)*len(base.BLOCKS)-N_AIMS

# dNN is the centre dash index. bNNN is a block on the 23 approach.
# fN counts fingers from the inside out. S = starboard (+y), P = port.
# Positions on a mark increase with x. (-1, +1) refer to the two long edges.
# Damage is a loss of thickness and colour, including removal down to stone.
CUTS = {                    # station fraction, side, half length, depth in m
    0:(.61, 1,2.6,.072), 1:(.35,-1,1.8,.115), 2:(.67,-1,3.5,.13),
    3:(.42, 1,4.6,.105), 4:(.62,-1,3.3,.11), 5:(.22,-1,2.5,.072),
    7:(.54, 1,2.8,.095), 10:(.75,1,4.2,.11),
    9:(.21,-1,3.6,.14), 12:(.19,1,3.9,.154), 13:(.49,-1,5.4,.12),
    15:(.73,1,2.3,.066)
}
# Wear inside the existing edge cuts. Offset from centre of cut in metres,
# lateral centre in stripe widths, half-length, half-width, peak loss. The
# paint gradually disappears from the high spots between the tread ribs.
SCRUB = {
    'd02':((-2.4,.18,6.9,.16,.35), (3.9,.62,5.8,.14,.22)),
    'd03':((-.9,.77,10.8,.23,.38), (-4.9,.40,3.3,.16,.27),
           (4.1,.24,7.6,.095,.25)),
}
NOZZLE = {'f2S':1,'f5S':-1,'d00':1,'d02':-1,'b150S':1,'b300S':-1,
          'b750P':-1,'d12':1}
RECOAT = {'f4S':'#E8E7E1', 'd01':'#E5E0CA', 'b150S':'#E6E3D8', 'b300S':'#DCDACF'}
GHOSTS = {                   # fading sliver left outside a narrower second coat
    'd01':(1,.11,.96,.076), 'f3S':(-1,.03,.91,.145), 'b300S':(1,.08,.86,.18),
    'd08':(-1,.05,.91,.061), 'd12':(-1,.02,.99,.079), 'd15':(1,.33,.94,.068)
}
SCOUR = {'b150S':-1,'b150P':1,'b300S':1,'b300P':-1,
         'b450S':1,'b600P':1,'b750S':-1,'b750P':-1,'b900P':1}
FLAKES = {                   # end, side
    'f1S':(1,1),'f3P':(1,-1),'f6S':(-1,1),'f4P':(-1,1),
    'b150S':(-1,-1),'b300S':(1,-1),'b450S':(1,1),'b600P':(1,1),
    'd00':(-1,-1),'d01':(-1,1),'d02':(1,-1),'d03':(-1,1),
    'b750P':(-1,1),'b900P':(1,-1),'d10':(-1,1),'d12':(-1,1)
}
REVEALS = {                  # position, across 0..1, half axes in m
    'f3S':(.51,.65,.84,.29), 'b300S':(.48,.29,1.63,.42), 'd02':(.39,.5,.96,.17),
    'b900P':(.36,.32,1.72,.44), 'b600S':(.57,.79,1.12,.33)
}
STONE = {
    'd00':(.28,.52,2.93,.24), 'f2S':(.18,.62,2.37,.41),
    'b150S':(.68,.36,3.14,.68), 'b300S':(.21,.70,4.86,.82),
    'b750P':(.30,.47,4.21,.55), 'b900P':(.77,.22,2.95,.42),
    'b600S':(.43,.12,3.42,.24)
}
# Weak join between adjacent runs of the striping rig. Position across,
# position down, half-length, half-width and maximum loss. Wear stops
# partway down the pass. The neighbouring overlap holds more chalk.
LAPS = {
    'b300S':((.126,.54,12.3,.079,.28),(.332,.64,8.4,.042,.55),
             (.606,.37,10.9,.051,.42),(.875,.71,11.1,.095,.38)),
    'b150S':((.225,.51,9.6,.061,.42),(.626,.41,6.2,.075,.47)),
    'b450S':((.304,.57,6.5,.062,.38),),
    'f1S':((.66,.26,6.3,.048,.39),), 'f2S':((.35,.54,8.5,.066,.48),),
    'f5S':((.69,.72,9.1,.085,.43),), 'f4P':((.36,.58,11.6,.06,.52),),
    'd01':((.276,.54,13.1,.061,.32),), 'd03':((.32,.33,5.2,.065,.36),)
}
FINGER_STRENGTH = {1:(.902,.883,.956,.89,.851,.912),-1:(.974,.889,.87,.96,.911,.952)}
# Older passes where the binder thinned first. Each follows a single run
# of the spray rig, sometimes catching the edge of its neighbour. Across
# and along are fractional, half-length and half-width are metres.
# The much newer f4S stays largely intact.
THIN_PASSES = {
    'f1S':((.21,.56,10.6,.32,.36),(.69,.80,3.9,.41,.53)),
    'f2S':((.77,.65,11.4,.43,.50),(.24,.30,5.5,.19,.22)),
    'f3S':((.58,.54,6.6,.24,.27),(.82,.46,5.1,.27,.51)),
    'f5S':((.02,.38,9.2,.27,.39),),
    'f1P':((.85,.84,5.6,.41,.31),),
    'f2P':((.45,.42,12.9,.27,.39),),
    'f3P':((.95,.55,10.3,.50,.46),),
    'f6P':((.35,.13,6.7,.25,.25),),
    'b150S':((.01,.37,7.2,.35,.48),(.46,.79,6.8,.38,.46)),
    'b150P':((.8,.45,8.8,.84,.37),),
    'b450S':((.33,.55,10.3,.36,.42),(.95,.12,6.8,.65,.32)),
    'b600S':((.64,.24,7.1,.68,.53),(.37,.74,6.7,.35,.40)),
    'b750P':((.81,.41,10.2,.71,.59),(.07,.78,5.7,.61,.46)),
    'b750S':((.24,.24,6.7,.63,.64),),
    'b900P':((.11,.56,12.4,.56,.48),(.77,.79,10.3,.54,.54)),
    'b900S':((.74,.22,9.8,.54,.55),),
    'b300S':((.024,.32,12.,.53,.61),(.285,.59,17.3,.42,.37),
             (.16,.623,4.3,.32,.73),(.759,.49,6.5,.41,.48),
             (.439,.28,9.1,.18,.48),(.88,.38,9.8,.23,.40),
             (.611,.56,12.6,.30,.48),(.965,.76,8.2,.45,.65)),
}
# Where a gun cut out short of the guide line. End, side, reach, loss.
DRY_ENDS = {'f1S':(1,-1,3.4,.40), 'f2P':(-1,-1,5.6,.41),
            'f3P':(1,1,3.7,.66),'f5S':(1,-1,4.8,.45),
            'f6S':(1,-1,5.5,.55),'f3S':(1,1,6.8,.67),
            'f1P':(1,-1,5.1,.42)}
# Widths and staggering of partial replacement passes differ on each mark.
RECOAT_AT = {'f4S':.32, 'd01':.535, 'b150S':.612, 'b300S':.487}
SPRAY = {                    # side, start, stop, reach in m
    'd00':(-1,.72,.96,.073),'d01':(-1,.21,.42,.065),'d02':(1,.34,.46,.086),
    'd03':(-1,.51,.75,.068),'f1S':(-1,.48,.75,.07),'f2S':(-1,.08,.16,.086),
    'f4S':(1,.31,.63,.083),'f5S':(1,.86,.97,.052),'f1P':(1,.22,.49,.078),
    'f3P':(-1,.15,.28,.084),'b150S':(1,.23,.71,.079),'b300S':(-1,.39,.78,.12),
    'b300P':(1,.87,.98,.085),'b450S':(-1,.56,.83,.063)
}
# Only the far edge has breaks. Keep the entire near line in S3.
BREAKS = ((61.3,62.55),(282.74,285.86))
RESTRIPES = {1:((308.2,325.6),(249.8,254.3),(161.8,173.1)),
            -1:((-336.1,-319.5),(-504.2,-495.6),(-656.3,-633.7))}
# Ruts in the port shoulder feed fans of laterite downwind. A few wash
# over newer, still bright, stretches. Field x, e-folding distance, load.
SHOULDER_DUST = (
    (-236.4,1.91,.83),(-281.9,1.38,1.31),(-292.8,1.61,.94),
    (-327.8,2.2,.84),(-373.3,1.72,1.10),(-411.5,1.51,.99),
    (-448.1,1.68,.81),(-471.4,1.29,1.34),(-501.8,1.1,.76),
    (-556.2,1.74,1.13),(-592.6,.91,.84),(-637.3,1.53,.76),
    (-646.7,1.54,1.02))
# Inboard erosion on the port edge. Station, half length and maximum
# fraction of the width washed thin.
WASHOUTS = ((-273.4,4.7,.46),(-349.3,3.5,.51),(-456.4,5.6,.61),
            (-520.1,3.8,.54),(-578.7,4.2,.65),(-623.8,3.7,.49))
LATERITE = shared._linear('#B27151')
# Loose laterite just downwind of selected edge fixtures on the port side.
# Keyed by index into the shared post stations. Span and depth are unequal.
DRIFTS = {3:(.64,.60),5:(1.45,.75),8:(.87,.49),10:(1.65,.62),
          11:(1.29,.79),14:(1.08,.58),16:(.94,.73),17:(1.24,.90)}
# Rubbed and spalled lengths at the outside of the starboard line.
# Station, reach along the strip, fraction of stripe affected, loss.
SPALLS = ((-554.,7.2,.87,.72),(-485.5,11.,1.18,.89),(-388.9,4.4,1.23,.85),
          (-345.,8.2,.85,.49),(-254.4,10.5,1.08,.82),(-172.9,6.8,.79,.65),
          (-140.1,9.4,.94,.85),(-45.,8.9,1.19,.81),(407.,5.5,.66,.53),(379.6,9.7,.77,.70),(365.4,2.7,.95,.74),
          (341.,6.95,1.12,.86),(332.1,3.4,.75,.63),(297.,9.6,.87,.83),
          (268.,6.4,.71,.65),(241.6,6.75,1.26,.91),(231.5,9.2,.76,.68),
          (193.4,14.8,.89,.75),(178.1,2.9,1.18,.85),(139.4,6.1,.85,.83))
FRESH = '#EDEBDF'
BASE_DASH = '#E2DFD1'
BASE_BAR = '#DBD8CA'
BASE_LINE = '#D9D4C5'
# Wear from backtracking traffic straightening on the axis of 23. Offsets
# from the curved path, half widths and loss of binder for the twin tracks.
TURN_IN = ((-3.64,.50,.58),(-3.07,.28,.41),(3.02,.39,.30),(3.55,.57,.49))
STRAIGHT_AT = base.THRESHOLD-60.
TURN_RADIUS = 168.
# Less wear further from touchdown. Relative thickness, distance from
# the high-x end, half length of a weak patch (both metres), peak loss.
ROLLOUT = {
    'd07':(.88,14.8,6.4,.36), 'd08':(1.055,8.8,4.2,.36),
    'd09':(.804,13.5,4.6,.29), 'd10':(.906,8.4,5.6,.42),
    'd11':(.938,23.9,3.1,.28), 'd12':(1.056,13.1,5.3,.27),
    'd13':(.915,4.7,3.8,.43), 'd14':(.969,19.4,6.2,.41),
    'd%02d'%HERO_DASH:(1.104,12.8,4.3,.355)
}


# Contact along the axis of the strip. Scrubbing lifts chalk and leaves
# the remainder grey. RUBBER supplies the deposits over this surface.
# Centre (field x,y), half-length, half-width, lateral drift, intensity.
# After touchdown, the two narrow wheels tend to track either side of
# the line. Keep much of the newest coat below the bow undisturbed.
AXIAL = {
    'd00':((298.,.16,8.3,.225,-.19,.91),(303.,-.19,11.8,.15,.11,.68)),
    'd01':((249.,.03,6.6,.22,.26,.64),),
    'd07':((-128.,-.18,9.2,.29,-.06,.77),),
    'd08':((-181.,.095,7.4,.26,.19,.98),(-172.,-.22,9.6,.24,-.08,.56)),
    'd09':((-238.,.09,9.7,.29,-.17,.85),),
    'd10':((-302.,.14,11.8,.31,.115,.89),(-298.,-.28,8.1,.22,.11,.86)),
    'd11':((-355.,-.03,10.3,.28,.21,.93),),
    'd12':((-427.8,-.01,4.6,.25,.131,.94),(-425.,-.26,7.3,.19,.11,.75),
           (-410.,.11,6.4,.24,-.04,.85)),
    'd13':((-478.,.18,9.7,.27,-.18,.94),),
    'd14':((-527.,-.17,8.3,.24,.047,.82),(-549.,.21,5.1,.17,.08,.79)),
    # Two wheels return towards the renewed run at different angles.
    # One just nips the edge of the clean paint, the other cuts across
    # the far lip and lifts a deeper pocket on the way back to centre.
    'd15':((-591.5,-.14,4.4,.20,.115,.81),(-611.,.19,3.8,.17,.052,.81),
           (-598.6,.119,3.19,.212,-.16,.82),(-599.4,-.236,1.87,.127,-.09,.55)),
}
# Individual ages within the portion that's been used for landing.
DASH_COLOURS = {7:'#CBC8BA', 8:'#E8E4D7', 9:'#CAC3B2', 10:'#D9D5CA',
                11:'#D7D5CA', 12:'#E9E6DA', 13:'#D5CEC0', 14:'#D9D7CF'}
FINGER_COLOURS = {'f2P':'#DAD3BF','f2S':'#C9C5B9','f3S':'#CBC9C0',
                  'f5P':'#CCC4B1','f5S':'#D1D0C6', 'f6P':'#C8C4B4'}
BLOCK_COLOURS = {'b300S':'#C6C2B2', 'b150P':'#CECBBA',
                 'b450S':'#C9C4B6', 'b600S':'#D2CCBA', 'b750P':'#D1CFC3',
                 'b750S':'#C9C5BA', 'b900P':'#D9D6C7','b900S':'#CFC7B4'}


# Six marks lie over a longitudinal bond in the seven
# paving courses. Preserve the run of the seam through the white.
LONG_JOINTS = {'f1S':(3,2.61), 'f3S':(4,9.03),
               'b300S':(4,9.03), 'b300P':(1,-9.44),
               '2':(2,-3.38), '3':(3,2.61)}
# Fresh strokes held over the cold joint in places. Beside the repair,
# the edge of the older paint shed a broader strip of chalk. Each patch
# has a position along the seam and a half length in metres.
SEALED = {'f1S':(417.,3.6,426.5,1.5), 'f3S':(411.,6.4,419.9,2.3),
          'b300S':(141.7,2.18,144.63,1.39)}
# Three full-width headers (333, 61.7, -294) and local transverse splits.
# x, skew across the mark, width of the field of chips either side.
SPLITS = {
    'Edge_P0':((333.,.04,.20),(61.7,-.06,.24),(-294.,.02,.28),
               (-365.3,-.71,.39),(-466.,.68,.34),(-604.3,.49,.21)),
    'Edge_S0':((-294.,-.07,.29),(-399.4,.91,.23)),
    'Edge_S2':((333.,.08,.14),),
    'd10':((-294.,.06,.25),), 'd11':((-349.2,-.61,.33),),
    'd12':((-418.,.54,.30),), 'd00':((310.2,.59,.15),),
    'f2S':((412.8,-.67,.24),), 'b150S':((287.4,-.23,.26),),
    'b750P':((-307.1,.62,.32),), 'b900P':((-454.4,.74,.36),)
}


def fracture(key,x,y,mid):
    """Interpolate signed distance, so even a fine cut survives coarse
    tessellation. Weight dies away before changing to the next split.
    """
    if key in LONG_JOINTS:
        i,centre=LONG_JOINTS[key]
        slow=sin(.0581*x+i*4.51)
        centre+=.038*sin(.0741*x+i*8.3+.31*slow)+.017*slow
        centre+=(.013+.005*slow)*sin(.43*x+i*3.8)
        # The more recent pass bridged the smaller fissures. On a few
        # lengths the lips came away with the coating on the next hot day.
        strength=.61+.36*sin(.78*x+y)+.26*sin(.39*x+1.67)
        width=.054+.026*sin(1.4*x)
        if key in ('2','3'):
            # The stencils were touched up at different times. On the
            # head of the 2 the new pass entirely bridges the joint.
            if key=='2':
                strength*=.13+.78*base.smooth((x-384.)/6.)
                width+=.13*exp(-((x-390.7)/1.45)**2)
            else:
                strength*=1.-.87*base.smooth((x-386.)/4.)
                width+=.083*exp(-((x-381.9)/1.8)**2)
        elif key in SEALED:
            bridge,span,peel,run=SEALED[key]
            strength*=1.-.96*exp(-((x-bridge)/span)**4)
            width+=.17*exp(-((x-peel)/run)**2)
            if key=='b300S':
                width+=.132*exp(-((x-136.6)/1.47)**2)
        return y-centre,width,max(.1,strength)
    splits=SPLITS.get(key)
    if splits:
        a,skew,span=min(splits,key=lambda p:abs(x-p[0]))
        if abs(x-a)<3.4:
            d=x-a-skew*(y-mid)+.032*sin(13.7*y+x)
            b=span*(.86+.34*sin(4.7*y+a)+.12*sin(11.2*y))
            return d,b,base.smooth((3.4-abs(x-a))/1.1)
        return (3.4 if x>a else -3.4),.10,0.
    return 1.,.1,0.


def tyre_wear(x,y,tracks,phase):
    loss=0.
    for a,b,span,r,drift,load in tracks:
        u=(x-a)/span
        if abs(u)>=1.:
            continue
        z=(y-b-drift*u+.018*sin(.74*x+phase))/r
        if abs(z)<1.:
            lobe=(1.-u*u)**.61*(1.-z**4)
            force=.94+.12*sin(x*1.7+z*6.3+phase)+.09*sin(x*4.-z*2.4)
            loss=max(loss,lobe*load*force)
    return min(1.,loss)


def chalk(lineup=False,edge=False):
    """Thickness combines local history, gun streaks and the aggregate's pores."""
    label='Turn onto 23' if lineup else ('Shoulder' if edge else 'Lime and bitumen')
    mat = bpy.data.materials.new('PAINT_'+label)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    def node(kind,x,y,label=''):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        n.label = label
        return n
    def put(socket, value):
        if isinstance(value,bpy.types.NodeSocket):
            tree.links.new(value,socket)
        else:
            socket.default_value=value
    def calc(op,a,b,x,y,label=''):
        n=node('Math',x,y,label)
        n.operation=op
        put(n.inputs[0],a)
        put(n.inputs[1],b)
        return n.outputs[0]
    def remap(socket,a,b,c,d,x,y,label=''):
        n=node('MapRange',x,y,label)
        for i,v in enumerate((socket,a,b,c,d)):
            put(n.inputs[i],v)
        return n.outputs[0]
    uv=node('TexCoord',-1850,130,'Field metres').outputs['Object']
    def fleck(scale,detail,y,label):
        v=node('VectorMath',-1630,y)
        v.operation='MULTIPLY'
        put(v.inputs[0],uv)
        put(v.inputs[1],scale)
        n=node('TexNoise',-1400,y,label)
        n.noise_dimensions='3D'
        put(n.inputs['Vector'],v.outputs[0])
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.62
        return n.outputs[0]
    wash=fleck((.234,1.14,1.),4.,410,'Long sun-bleached patches')
    gun=fleck((.394,7.6,1.),3.,0,'Worn tracks in the dry spray')
    tooth=fleck((2.98,11.5,1.),3.,-420,'Ragged binder')
    grit=fleck((51.,56.,1.),2.,-826,'Mineral tips')
    scale=fleck((10.,19.,1.),2.3,-1220,'Flaking chalk over the chippings')
    coat=node('VertexColor',-1380,710,'Pigment and deposited thickness')
    coat.layer_name='PAINT_Coat'
    wear=node('Attribute',-1530,1125,'Edge distance, gun, mineral')
    wear.attribute_name='PAINT_Wear'
    xyz=node('SeparateXYZ',-1310,1125)
    put(xyz.inputs[0],wear.outputs['Vector'])
    lip=remap(scale,.27,.73,-.022,.022,-1080,-950,'Broken paint edge')
    margin=calc('ADD',xyz.outputs[0],lip,-1080,1175)
    border=remap(margin,0.,.073,.71,0.,-850,1175,'Thin along the lip')
    depth=calc('SUBTRACT',coat.outputs['Alpha'],border,-830,840)
    # A few cm of bare binder, chalk spalling across a much broader
    # reach. The lips shear differently along either side of each cut.
    joint=node('Attribute',-2290,-1550,'Distance to seam, chipping, weight')
    joint.attribute_name='PAINT_Joint'
    channel=node('SeparateXYZ',-2060,-1550)
    put(channel.inputs[0],joint.outputs['Vector'])
    dist=calc('ADD',channel.outputs[0],lip,-1830,-1550)
    dist=calc('ABSOLUTE',dist,0.,-1600,-1550)
    mask=remap(dist,.022,channel.outputs[1],1.,0.,-1370,-1550,'Torn along seam')
    grain=remap(tooth,.29,.71,.50,1.34,-1370,-1900)
    chip=calc('MULTIPLY',mask,grain,-1130,-1550)
    crack=calc('MULTIPLY',chip,channel.outputs[2],-900,-1550)
    depth=calc('SUBTRACT',depth,crack,-610,845)
    dry=remap(wash,.22,.78,-.295,.28,-1080,460)
    pull=remap(gun,.275,.725,-.315,.258,-1080,130)
    pores=remap(tooth,.23,.77,-.291,.291,-1080,-220)
    # Tyres scrub pigment off high stones first. The recesses retain chalk.
    crown=remap(grit,.18,.82,.235,-.235,-1080,-590)
    scales=remap(scale,.29,.71,-.235,.235,-850,-970)
    rocks=calc('ADD',crown,scales,-650,-780)
    local=calc('MULTIPLY',pull,xyz.outputs[1],-860,145,'Gun pressure')
    tips=calc('MULTIPLY',rocks,xyz.outputs[2],-855,-538,'Protruding stone')
    streak=calc('ADD',dry,local,-819,431)
    depth=calc('ADD',depth,streak,-605,655)
    chips=calc('ADD',pores,tips,-618,-188)
    if lineup:
        # The same sweep crosses separate bars and the lettering. Evaluate
        # between vertices too, including inside the wide stencil faces.
        xy=node('SeparateXYZ',-3320,1990,'Threshold metres')
        put(xy.inputs[0],uv)
        along=calc('SUBTRACT',xy.outputs[0],STRAIGHT_AT,-3110,1990)
        curve=calc('MULTIPLY',along,along,-2900,1990)
        curve=calc('DIVIDE',curve,2.*TURN_RADIUS,-2690,1990,'Taxi turn')
        across=calc('ADD',xy.outputs[1],curve,-2480,1990)
        loss=0.
        for i,(centre,radius,strength) in enumerate(TURN_IN):
            y=2510-i*396
            d=calc('SUBTRACT',across,centre,-2270,y)
            d=calc('ABSOLUTE',d,0.,-2060,y)
            brushed=remap(d,0.,radius,strength,0.,-1850,y,'Scuff on high stones')
            loss=calc('ADD',loss,brushed,-1590,y)
        broken=remap(gun,.27,.73,1.44,.55,-1080,1590,'Surviving binder')
        # Fresher stencils on the straight suffer less lateral shear.
        shear=remap(along,12.,24.,.83,1.,-1300,1940,'Straightening')
        broken=calc('MULTIPLY',broken,shear,-1040,1940)
        loss=calc('MULTIPLY',loss,broken,-820,1590)
        depth=calc('SUBTRACT',depth,loss,-603,1090,'Wear through to tarmac')
    value=calc('ADD',depth,chips,-385,465,'Remaining pigment')
    opacity=remap(value,.385,.515,0.,1.,-132,205,'Bare patches')
    reflect=remap(value,.36,1.08,.321,1.038,-126,525,'Chalk dust')
    tone=node('MixRGB',139,560,'Bone and ochre')
    tone.blend_type='MULTIPLY'
    put(tone.inputs[0],1.)
    put(tone.inputs[1],coat.outputs['Color'])
    put(tone.inputs[2],reflect)
    rough=remap(tooth,.24,.76,.69,.91,128,-110)
    bump=node('Bump',140,-423,'Optical relief only')
    bump.inputs['Strength'].default_value=.47
    bump.inputs['Distance'].default_value=.0018
    put(bump.inputs['Height'],grit)
    colour=tone.outputs[0]
    if edge:
        # Only the loose fraction of the laterite is transported. A thin
        # moving stain modulates the outer, abraded half of the edge.
        # The heavier spill, old coats and binder are all fixed to the bed.
        slide=node('VectorMath',-1880,1870,'Loose fines in the crosswind')
        slide.operation='SUBTRACT'
        put(slide.inputs[0],uv)
        drift=slide.inputs[1]
        for f in range(-4,393,4):
            # A little less than half air speed at the surface, easing
            # through gusts. Integrated distance, along the surveyed wind.
            t=(f-1.)/base.FPS
            run=.42*t+.11*sin(t*1.36)-.024*sin(t*3.04)
            drift.default_value=tuple(run*u for u in base.WIND)
            drift.keyframe_insert(data_path='default_value', frame=f)
        tree.animation_data.action.name='PAINT_Skimming silt'
        base.sync(tree)
        stretch=node('VectorMath',-1660,1870)
        stretch.operation='MULTIPLY'
        put(stretch.inputs[0],slide.outputs[0])
        put(stretch.inputs[1],(.314,2.51,1.))
        fines=node('TexNoise',-1450,1870,'Wind ripple')
        fines.noise_dimensions='2D'
        put(fines.inputs['Vector'],stretch.outputs[0])
        put(fines.inputs['Scale'],1.)
        put(fines.inputs['Detail'],3.)
        amount=remap(fines.outputs[0],.499,.698,0.,.69,-1170,1870)
        xy=node('SeparateXYZ',-1660,2240)
        put(xy.inputs[0],uv)
        distance=calc('ABSOLUTE',xy.outputs[1],0.,-1440,2240)
        lip=remap(distance,base.EDGE_LINE-.17,base.EDGE-.045,0.,1.,-1170,2240)
        flow=calc('MULTIPLY',amount,lip,-930,1870)
        silt=node('MixRGB',390,916,'Carried across the paint')
        put(silt.inputs[0],flow)
        put(silt.inputs[1],colour)
        put(silt.inputs[2],LATERITE)
        colour=silt.outputs[0]
    bs=node('BsdfPrincipled',622,560)
    bs.inputs['Specular IOR Level'].default_value=.26
    put(bs.inputs['Alpha'],opacity)
    put(bs.inputs['Base Color'],colour)
    put(bs.inputs['Normal'],bump.outputs[0])
    put(bs.inputs['Roughness'],rough)
    out=node('OutputMaterial',1030,560)
    put(out.inputs['Surface'],bs.outputs[0])
    mat.diffuse_color=shared._linear(BASE_DASH)
    return mat


class Film:
    """One nonoverlapping surface per marking. Per-vertex colour is scene linear."""
    def __init__(self,coll,mat,name):
        self.coll,self.mat,self.name=coll,mat,'PAINT_'+name
        self.coords,self.faces,self.rgba,self.wear,self.joints=[],[],[],[],[]
    def point(self,x,y,rgb,density,margin,gun=.48,stone=1.,joint=(1.,.1,0.)):
        self.coords.append((x,y,base.PAINT_Z))
        self.rgba.extend((*rgb[:3],density))
        self.wear.extend((margin,gun,stone))
        self.joints.extend(joint)
        return len(self.coords)-1
    def connect(self,a,b):
        # Running length +x, each section ordered in +y
        for i in range(1,len(a)):
            self.faces.append((a[i-1],b[i-1],b[i],a[i]))
    def link(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.coords,[],self.faces)
        me.materials.append(self.mat)
        c=me.color_attributes.new(name='PAINT_Coat',type='FLOAT_COLOR',domain='POINT')
        c.data.foreach_set('color',self.rgba)
        a=me.attributes.new(name='PAINT_Wear',type='FLOAT_VECTOR',domain='POINT')
        a.data.foreach_set('vector',self.wear)
        j=me.attributes.new(name='PAINT_Joint',type='FLOAT_VECTOR',domain='POINT')
        j.data.foreach_set('vector',self.joints)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        self.coll.objects.link(ob)
        ob.parent=base.field()
        ob.visible_shadow=False
        return len(self.faces)


def patch(u,v,length,width,site):
    x,y,a,b=site
    return exp(-((u-x)*length/a)**2-((v-y)*width/b)**2)


def lift(f,v,length,width,site):
    """Irregular loss of a curl of paint, tapering away to smaller flakes."""
    x,y,a,b=site
    t=(f-x)*length/a
    d=(v-y)*width/b-.19*sin(5.*t)
    peeled=1.47*exp(-1.75*t*t-(d+.31*t)**2)
    trail=1.15*exp(-3.2*(t-1.34)**2-6.*(d+.46)**2)
    rim=.94*exp(-4.2*(t+.4)**2-18.*(d-.91)**2)
    return max(peeled,trail,rim)*(.97+.132*sin(7.*d+2.*t)+.085*sin(13.7*t))


def sections(key,width,div,edge):
    """Keep cuts narrow without tessellating the unworn paint around them."""
    cross={j/div for j in range(div+1)}
    if edge:
        cross.add(.81 if edge>0 else .19)
    if edge<0:
        cross.add(.32)
    if edge>0:
        cross.add(.23)
    if key in RECOAT:
        cross.update((RECOAT_AT[key]-.025/width,RECOAT_AT[key]+.025/width))
    if key in REVEALS:
        _,v,_,r=REVEALS[key]
        cross.update(v+d*r/width for d in (-1.2,-.62,0.,.43,.92,1.36))
    for lane,k,span,r,_ in LAPS.get(key,()):
        cross.update(lane+d*r/width for d in (-1.,0.,1.,1.7))
    xs=[]
    for v in sorted(cross):
        if 0.<=v<=1. and (not xs or (v-xs[-1])*width>.002):
            xs.append(v)
    return xs


def pass_wear(f,v,length,width,phase,lanes):
    loss=0.
    for lane,k,span,r,amount in lanes:
        t=abs((f-k)*length/span)
        if t>=1.:
            continue
        d=(v-lane)*width/r
        q=phase+lane*13.4
        weak=(1.-t*t)**.66*(.96+.27*sin(.9*f*length+q)+.14*sin(4.81*f*length-q))
        loss+=weak*amount*(max(0,1.-abs(d))-.38*max(0.,1.-abs(d-1.)))
    return loss


def worn_passes(s,v,length,width,phase,passes):
    """Spray skips run out gradually. The exposed tips of the stones
    interrupt them long before the entire coat goes.
    """
    loss=0.
    for lane,station,span,r,amount in passes:
        t=(s-station*length)/span
        if abs(t)>=1.:
            continue
        p=phase+lane*17.
        off=.036*sin(s*.8+p)+.019*sin(s*2.66-p)
        d=((v-lane)*width+off)/r
        if abs(d)>=1.:
            continue
        gaps=.75+.21*sin(s*.94+p+1.7*d)+.14*sin(s*2.8+3.1*d)+.11*sin(s*6.8-p)
        loss+=amount*(1.-t*t)**.65*(1.-abs(d)**1.4)*gaps
    return loss


def recoat_extent(key,s,v,phase):
    """The outermost two runs on the aiming mark were spot repairs.
    The older paint shows at different stations under the two guns.
    """
    if key!='b300S' or v<.615:
        return 1.
    start=14.7 if v<.84 else 17.6
    return base.smooth((s-start+.48*sin(v*25+phase)+1.2)/1.8)


def scrubbed_chalk(tracks,d,y,width,phase):
    """Rub through the paint with a drifting wheel, leaving islands
    of chalk in the loaded strip. No added pigment or rubber layer.
    """
    loss=0.
    for offset,c,span,r,amount in tracks:
        t=(d-offset)/span
        if abs(t)>=1.:
            continue
        cross=(y-(c-.5)*width-.032*t)/r
        if abs(cross)>=1.:
            continue
        p=phase+6.*cross
        load=.80+.23*sin(d*.74-p*.23)+.14*sin(1.43*d+p)+.11*sin(4.9*d-p)
        loss+=amount*(1.-t*t)**.7*(1.-cross*cross)*load
    return min(.57,loss)


def roadside(a,phase,refilled):
    """Local shoulder dust and loss of adhesion on the lip of the paving."""
    amount=.38+.26*sin(a*.235+phase)+.20*sin(a*.64)+.13*sin(a*.075-phase)
    drift=max(0.,sin(.34*a+phase)+.42*sin(.89*a+phase)-.47)
    return max(.05,amount+.42*drift)*(.63 if refilled else 1.)


def spalled_lip(x,v):
    """Older lengths where the edge has crumbled into the shoulder.
    The inboard thread stays intact. Leave the newer repairs alone.
    """
    for centre,span,reach,wear in SPALLS:
        t=(x-centre)/span
        if abs(t)>=1.:
            continue
        bite=reach*(1.-t*t)**.62*(.97+.16*sin(1.7*x)+.09*sin(3.3*x+v))
        distance=(1.-v)/bite
        if distance<1.:
            return wear*(1.-distance**1.6)*(.88+.16*sin(.67*x+5.*v))
    return 0.


def dust_fan(x,y):
    """Wind from true 200 blows fines from the disturbed soil a little
    aft onto the near edge. Taper them away over the width of the paint.
    """
    dx=(y+base.POST_Y)*base.WIND[0]/base.WIND[1]
    for i,(span,strength) in DRIFTS.items():
        distance=x-base.EDGE_POSTS[i]-dx
        if abs(distance)<3*span:
            return strength*exp(-(distance/span)**2)
    return 0.


def port_dust(x,y,out,dust,refilled):
    """Windward lip. Bleached paint survives along the inboard side,
    even where laterite obscures the outer half of an older pass.
    """
    # Align longer incursions with the wind across the shoulder.
    u=x-(y+base.EDGE)*base.WIND[0]/base.WIND[1]
    broad=max(0.,.21+.42*sin(u*.109)+.31*sin(u*.44-.67)+.19*sin(u*.80))
    cover=.73*dust+broad*(.32 if refilled else .78)
    fan=dust_fan(x,y)
    for centre,span,strength in SHOULDER_DUST:
        t=(u-centre)/span
        if abs(t)<4.:
            fan+=strength*(exp(-t*t)+.34*exp(-4.*(t-1.72)**2))
    deposit=cover*(.13+out**1.23)+fan*(.41+.89*out)
    loss=cover*(.052+1.14*out**1.48)+fan*(.20+1.05*out)
    # Silt reaches further across porous old stretches than on the three
    # sound repairs. One edge of the stripe still catches the high light.
    leach=base.smooth(.45+.33*sin(.095*u)+.26*sin(.229*u+1.7)+.13*sin(.58*u))
    porous=leach*(.31 if refilled else 1.)*(.04+.92*out**1.14)
    deposit+=.52*porous
    loss+=.58*porous
    # Even a deep drift leaves a narrow line on the high, inboard side.
    retain=.31+.69*base.smooth(out/.54)
    # Narrow washed-out pockets on the inboard lip, beyond the red
    # tails. A thread of the old coat survives between these and the
    # laterite. At grazing angles this gives the nearer rim a change
    # in width without taking away the continuous line.
    if not refilled:
        for centre,span,reach in WASHOUTS:
            t=(x-centre-.84*out)/span
            if abs(t)<1.:
                depth=reach*(1.-t*t)**.68*(.96+.13*sin(2.37*x))
                bite=base.smooth(1.-out/depth)
                loss+=1.61*bite
                deposit+=.29*bite
    return min(1.,deposit)*retain,min(.91,loss*.81)*retain


def stations(x,length,step,edge):
    """Keep the full 2800 m. Thin the survey well beyond the rollout."""
    lo=x-length/2
    hi=x+length/2
    if edge and lo < -810 < hi:
        split=(-810.-lo)/length
        n0=ceil(split*length/11.)
        n1=ceil((1.-split)*length/step)
        dist=[split*i/n0 for i in range(n0)]+[split+(1.-split)*i/n1 for i in range(n1+1)]
    else:
        n=2*ceil(.5*length/step)
        dist=[i/n for i in range(n+1)]
    if edge<0:
        # Four extra samples per metre where dust and chips meet a post.
        refined=[]
        for f,g in zip(dist,dist[1:]):
            refined.append(f)
            if any(abs(lo+f*length-base.EDGE_POSTS[i]-2.5)<4.75 for i in DRIFTS):
                refined.extend(f+(g-f)*j/5 for j in range(1,5))
        dist=refined+[1.]
    if edge>0:
        refined=[]
        for f,g in zip(dist,dist[1:]):
            refined.append(f)
            if min(f,1.-g)*length<2.65:
                refined.extend(f+(g-f)*j/6 for j in range(1,6))
        dist=refined+[1.]
    return dist


def broken_edge(v,s,length,lo,hi):
    """A feathered loss near the first touchdown bar. The shorter
    interruption nearer the mains has a clean resurfacing cut.
    """
    if lo>base.END and s<2.1:
        sign,d,lip=1.,s,lo
    elif hi<base.THRESHOLD and length-s<2.1:
        sign,d,lip=-1.,length-s,hi
    else:
        return 0.,0.
    fade=(1.-d/2.1)**1.5
    if lip<=BREAKS[0][-1]+.01:
        return .116*v*fade,.21*fade
    split=abs(sin(v*6.34+lip))
    rag=.59*v*v+.21*split
    return sign*rag*fade, (.17+.19*split+.27*v+.077*sin(d*8.3+lip))*fade


def fringe(mesh,rows,dist,params,rng,old):
    """Build the outside crescent of an old stripe or a spitting nozzle.
    End rows are tapered. The joint abuts the surviving pigment exactly.
    """
    side,start,end,reach=params
    tint=shared._linear('#D6CDB1' if old else '#DDD9CC')
    prev=None
    for row,f in zip(rows,dist):
        if not start<=f<=end:
            continue
        t=(f-start)/(end-start)
        i=row[0] if side<0 else row[-1]
        x,y,_=mesh.coords[i]
        r=reach*(.18+.82*sin(t*3.14159)**.4)
        r*=rng.uniform(.88,1.05) if old else rng.uniform(.28,1.18)
        density=(.81-.11*t if old else .55)*rng.uniform(.9,1.1)
        if old:
            # The former coat survives in islands. Each tapered end dies
            # independently, leaving the new edge exposed in between.
            decay=max(0.,.42*sin(x*1.41+y)+.42*sin(x*.62-y)+.22*sin(x*2.77))
            density*=1.03-.8*decay
            r*=1.-.69*decay
        a=mesh.point(x,y,tint,density,1.)
        b=mesh.point(x,y+side*r,tint,.57*density if old else .07,1.)
        curr=[a,b] if side>0 else [b,a]
        if prev is not None:
            mesh.connect(prev,curr)
        prev=curr


# Remnants of four earlier, slightly longer dashes. One lip of the
# surviving coat is almost abraded flush. Build outwards from the end
# of the new dash, so the two never overlap or cast a second shadow.
OLD_ENDS = {'d01':(-1,.52), 'd08':(1,.37), 'd12':(-1,.62), 'd15':(1,.49)}


def old_end(mesh,row,key,rng):
    end,reach=OLD_ENDS[key]
    side,_,_,offset=GHOSTS[key]
    tint=shared._linear('#D9C697')
    prev=None
    for t in (0.,.28,.68,1.):
        curr=[]
        for i,id0 in enumerate(row):
            x,y,_=mesh.coords[id0]
            k=i/(len(row)-1)
            density=.88-.56*t-.16*abs(2*k-1)+rng.uniform(-.11,.11)
            span=reach*(.89+.11*sin(7.*k)+rng.uniform(-.065,.07))
            curr.append(mesh.point(x+end*span*t,y+t*offset*side,
                                   tint,density,.17,.94,1.42))
        if prev is not None:
            mesh.connect(*((prev,curr) if end>0 else (curr,prev)))
        prev=curr


def ribbon(coll,mat,name,key,seed,x,y,length,width,colour,thick,step,div,
           cut=None,edge=0):
    """Make a measured stripe along field X. Separate seeds localize edits."""
    mesh=Film(coll,mat,name)
    rng=Random(SEED+seed)
    phase=rng.uniform(0.,6.28)
    rgb=shared._linear(colour)
    fresh=shared._linear(RECOAT.get(key,FRESH))
    cross=sections(key,width,div,edge)
    lanes=LAPS.get(key,())
    passes=THIN_PASSES.get(key,())
    rollout=ROLLOUT.get(key)
    tracks=AXIAL.get(key)
    pressure=.82 if key.startswith('d') else (.49 if edge else .666)
    dist=stations(x,length,step,edge)
    rows=[]
    for f in dist:
        s=f*length
        a=x-length*.5+s
        turn=.012*sin(.49*s+phase)+.007*sin(1.71*s-phase)
        bounds=[y-width/2+turn+rng.uniform(-.009,.009),
                y+width/2+turn+rng.uniform(-.009,.009)]
        refilled=edge and any(lo<=a<=hi for lo,hi in RESTRIPES[edge])
        if refilled:
            bounds[0]-=.015
            bounds[1]+=.033
        if edge:
            dust=roadside(a,phase,refilled)
            fray=max(0.,dust-.45)*rng.uniform(.045,.195)
            bounds[0 if edge<0 else 1]-=edge*fray
            bounds[0]=max(-base.EDGE+.002,bounds[0])
            bounds[1]=min(base.EDGE-.002,bounds[1])
        gouge=0.
        if cut:
            k,side,span,loss=cut
            gouge=max(0.,1.-abs(f-k)*length/span)**.48*rng.uniform(.73,1.14)
            bounds[0 if side<0 else 1]-=side*gouge*loss
        puff=0.
        if key in NOZZLE:
            side=NOZZLE[key]
            puff=max(0.,1.-(length-s)/2.96)**1.55
            bounds[0 if side<0 else 1]+=side*puff*.081
        row=[]
        thick0=thick+rng.uniform(-.017,.017)+.028*sin(.41*s+phase)
        for v in cross:
            b=bounds[0]*(1-v)+bounds[1]*v
            q=a
            tint=rgb
            depth=thick0
            stone=1.
            gun=pressure+.148*sin(2.5*b+phase)+.09*sin(.85*s-phase)
            # One run of the paint wagon has a weak edge.
            depth-=.033*abs(2*v-1)+.025*sin(3.8*b+phase)
            if refilled or (key in RECOAT and v>RECOAT_AT[key]):
                old=depth
                depth=1.044+rng.uniform(-.017,.017)
                tint=fresh
                gun*=.52
                if key in RECOAT:
                    # Pressure off at the start and finish of each repair.
                    # The most recent pass is still discernible under the sun.
                    seam=(v-RECOAT_AT[key])*width
                    recover=.5+.5*sin(.93*s+phase+1.2*seam)
                    ends=max(0.,1.-min(s,length-s+1.1)/3.4)
                    depth-=(.055+.18*ends)*recover
                    depth-=.21*max(0.,1.-seam/.17)*recover**2
                    if key=='b300S':
                        # An island of the previous coat still shows where
                        # the far gun skipped. The next run overlaps it.
                        old_coat=lift(f,v,length,width,(.701,.835,2.38,.51))
                        old_coat=min(1.,old_coat)
                        tint=tuple(c*(1.-.285*old_coat) for c in tint)
                        depth-=old_coat*.46
                        stone+=old_coat*1.3
                    cover=recoat_extent(key,s,v,phase)
                    if cover<1.:
                        tint=tuple(o+(n-o)*cover for o,n in zip(rgb,fresh))
                        depth=depth*cover+(old-.076-.061*recover)*(1.-cover)
                        gun*=2.-cover
            if edge:
                # Iron-rich dust on the ravelled outer edge, with a few
                # windblown tongues reaching further out onto the stripe.
                out=v if edge>0 else 1.-v
                if edge<0:
                    ochre,loss=port_dust(a,b,out,dust,refilled)
                else:
                    ochre=min(1.,dust*(out**1.47+.23*dust))
                    loss=.53*ochre
                    if not refilled and a>-605.:
                        scab=spalled_lip(a,v)
                        ochre=min(1.,ochre+.74*scab)
                        loss+=scab
                        stone+=1.3*scab
                        gun+=.72*scab
                # Thin at the outer lip so the actual windblown soil on
                # the bed continues into the stripe. Stained flecks of
                # paint persist on undamaged islands.
                stain=min(.86,.87*ochre**1.34)
                tint=tuple(c+(t-c)*stain for c,t in zip(tint,LATERITE))
                gun+=.35*ochre
                stone+=.65*ochre
                depth-=loss
                if edge>0:
                    offset,worn=broken_edge(v,s,length,x-length/2,x+length/2)
                    q+=offset
                    depth-=worn
            if lanes:
                depth-=pass_wear(f,v,length,width,phase,lanes)
            if rollout:
                _,at,span,loss=rollout
                t=(length-s-at)/span
                if abs(t)<1.:
                    lateral=.46+.21*sin(phase+1.3*t)
                    load=1.-.72*((v-lateral)/.62)**2
                    depth-=loss*(1.-t*t)*load*(.98+.25*sin(1.61*s+phase+3.*v))
            if tracks:
                load=tyre_wear(a,b,tracks,phase)
                if load:
                    tint=tuple(c*(1.-.34*load) for c in tint)
                    depth-=.54*load
                    stone+=1.73*load
                    gun+=.93*load
            if passes:
                weak=worn_passes(s,v,length,width,phase,passes)
                depth-=weak
                gun+=1.9*weak
                stone+=1.45*weak
            if key in DRY_ENDS:
                end,side,reach,amount=DRY_ENDS[key]
                fade=max(0.,1.-(s if end<0 else length-s)/reach)
                across=v if side>0 else 1.-v
                depth-=amount*fade*(.27+across**1.5+.21*sin(s+8.*v+phase))
            if cut:
                near=v if cut[1]>0 else 1-v
                depth-=.41*gouge*near**3
                depth-=.29*gouge*near*max(0.,sin(1.6*s+4.1*v+phase))
                if key in SCRUB:
                    lost=scrubbed_chalk(SCRUB[key],s-cut[0]*length,b,width,phase)
                    depth-=lost
                    gun+=lost*1.26
                    stone+=lost*1.73
            if key in NOZZLE:
                dep=(v if NOZZLE[key]>0 else 1-v)**1.7
                depth+=.29*puff*dep
                q+=.085*puff*dep
            if key in FLAKES:
                end,side=FLAKES[key]
                reach=length-s if end>0 else s
                corner=max(0.,1.-reach/.69)*(v if side>0 else 1-v)**3
                q-=end*.235*corner
                depth-=.69*corner
            if key in SCOUR:
                d=length-s if SCOUR[key]>0 else s
                depth-=max(0.,1.-d/4.6)**1.4*(.34+.23*sin(7.*b+phase)+rng.uniform(-.12,.12))
            if key in REVEALS:
                depth-=lift(f,v,length,width,REVEALS[key])
            if key in STONE:
                mineral=patch(f,v,length,width,STONE[key])
                depth-=.46*min(1.,mineral*1.27)
                stone+=2.1*mineral
            if not edge:
                q+=max(0.,1.-min(s,length-s)/.43)*(.039*(.5-v)+rng.uniform(-.022,.022))
            margin=min(s,length-s,v*width,(1.-v)*width)
            row.append(mesh.point(q,b,tint,max(0.,depth),margin,gun,stone,
                                  fracture(key,q,b,y)))
        if rows:
            mesh.connect(rows[-1],row)
        rows.append(row)
    if key in OLD_ENDS:
        old_end(mesh,rows[-1 if OLD_ENDS[key][0]>0 else 0],key,rng)
    if key in GHOSTS:
        fringe(mesh,rows,dist,GHOSTS[key],rng,True)
    if key in SPRAY:
        fringe(mesh,rows,dist,SPRAY[key],rng,False)
    return mesh.link()


def edge_lines(c,m):
    count=0
    for side,tag in zip(SIDES,('P','S')):
        gaps=BREAKS if side>0 else ()
        ranges=zip([base.END]+[b for a,b in gaps],[a for a,b in gaps]+[base.THRESHOLD])
        for i,(lo,hi) in enumerate(ranges):
            key='Edge_'+tag+str(i)
            count+=ribbon(c,m,key,key,EDGE_SEED+side*10+i,(lo+hi)*.5,side*base.EDGE_LINE,
                          hi-lo,base.EDGE_WIDTH,BASE_LINE,.961,1.65 if hi<65. else 1.,2,edge=side)
    return count


def centreline(c,m):
    count=0
    for i,start in enumerate(base.DASH_STARTS):
        near=i<=5
        hero=i==HERO_DASH
        key='d%02d'%i
        div=6 if key in SCRUB else (4 if near or key in AXIAL else 2)
        colour=FRESH if hero else DASH_COLOURS.get(i,BASE_DASH)
        density=ROLLOUT[key][0] if key in ROLLOUT else (.842 if 2<=i<10 else .944)
        count+=ribbon(c,m,'Dash_%02d'%i,key,DASH_SEED+i,start-base.DASH_LENGTH*.5,0.,
            base.DASH_LENGTH,base.CENTER_WIDTH,colour,density,
            (.185 if i<4 else .31) if near else (.56 if i<=16 else 2.),div,cut=CUTS.get(i))
    return count


def threshold_fingers(c,m,approach):
    count=0
    for end,(rw,x) in enumerate(zip(ENDS,base.FINGER_X)):
        for side,tag in zip(SIDES,('P','S')):
            for i,y in enumerate(base.FINGER_Y,1):
                key='f%d%s'%(i,tag)
                label='Comb_'+rw+'_'+key
                div=2 if end else (6 if key in THIN_PASSES else 4)
                count+=ribbon(c,m if end else approach,label,rw+key if end else key,COMB_SEED+end*25+side*7+i,
                              x,side*y,base.FINGER_L,base.FINGER_W,
                              BASE_BAR if end else FINGER_COLOURS.get(key,BASE_BAR),FINGER_STRENGTH[side][i-1],
                              .30 if not end else 2.,div)
    return count


def touchdown_blocks(c,m):
    count=0
    for end,(rw,x) in enumerate(zip(ENDS,(base.THRESHOLD,base.END))):
        for side,tag in zip(SIDES,('P','S')):
            for i,st in enumerate(base.BLOCKS):
                l,w=base.BLOCK_SIZE[st]
                key='b%d%s'%(st,tag)
                name=('Aim_' if st==AIM_AT else 'Block_')+rw+'_'+key
                close=end==0 and st<=450
                step,div=1.12,2
                if close:
                    step=(.235 if st==300 else .2) if side>0 else .46
                    div={'b300S':12,'b300P':8}.get(key,6)
                elif not end and key in THIN_PASSES:
                    step,div=.775,7
                tint=BASE_BAR if end else BLOCK_COLOURS.get(key,BASE_BAR)
                count+=ribbon(c,m,name,rw+key if end else key,ZONE_SEED+end*25+side*7+i,
                    x+(st if end else -st),side*base.BLOCK_Y,l,w,tint,
                    .872 if st==450 else .923,step,div)
    return count


# A stretched runway stencil, in a 4 by 12 m box. Local +v points down the
# runway, +u to the arriving pilot's right. Split zero to keep its counter open.
DIGITS={
    '2':[[(0,0),(4,0),(4,2.1),(1.02,2.1),(1.02,3.68),(4,7.08),
          (4,10.7),(3.36,12),(.65,12),(0,10.7),(0,8.64),(.98,8.64),
          (.98,9.92),(3.02,9.92),(3.02,7.97),(0,4.45)]],
    '3':[[(0,1.27),(.65,0),(3.36,0),(4,1.27),(4,4.98),(3.44,6.05),(4,7.2),
          (4,10.65),(3.36,12),(.65,12),(0,10.65),(0,8.75),(.98,8.75),
          (.98,9.92),(3.,9.92),(3.,7.03),(1.58,7.03),(1.58,5.04),
          (3.,5.04),(3.,2.1),(.98,2.1),(.98,3.36),(0,3.36)]],
    '0':[[(0,1.28),(.62,0),(2,0),(2,2.1),(1.,2.1),(1.,9.9),
          (2,9.9),(2,12),(.62,12),(0,10.72)],
         [(4,10.72),(3.38,12),(2,12),(2,9.9),(3,9.9),(3,2.1),
          (2,2.1),(2,0),(3.38,0),(4,1.28)]],
    '5':[[(0,1.28),(.62,0),(3.35,0),(4,1.28),(4,5.83),(3.35,7.12),
          (1.,7.12),(1.,9.92),(4,9.92),(4,12),(0,12),(0,5.06),
          (3.,5.06),(3.,2.1),(1.,2.1),(1.,3.32),(0,3.32)]]
}


def stencil(mesh,glyph,outline,sign,x0,y0,rng):
    """Lay a soft, slightly crooked mask lip around a field-painted figure.

    Work in the pilot's coordinates, in metres. Offset the corners along
    their mitres. The middle of the split zero is one uninterrupted coat.
    """
    rgb=shared._linear('#D0CABC' if glyph=='2' else BASE_BAR)
    pts=[(u*DIGIT_WIDTH/4,v*DIGIT_LENGTH/12) for u,v in outline]
    def normal(a,b):
        if glyph=='0' and a[0]==b[0]==DIGIT_WIDTH*.5:
            return (0.,0.)
        u,v=b[0]-a[0],b[1]-a[1]
        d=hypot(u,v)
        return (-v/d,u/d)
    def vertex(u,v,depth,margin):
        x,y=x0+sign*v,-sign*(y0+u)
        if sign<0:
            # Tread clips the stroke that faces the turn. Old paint
            # comes up along the stencil edge first. The short vertical
            # on the 2 has been brushed back in with a paler batch.
            if glyph=='2':
                worn=.61*lift(v,u,1.,1.,(4.65,.25,1.86,.47))
                refresh=base.smooth((v-7.5)/1.1)*base.smooth((1.24-u)/.48)
                tone=1.+.14*refresh-.085*base.smooth((u-2.)/1.4)
                depth+=.094*refresh-.028
            else:
                worn=.47*lift(v,u,1.,1.,(1.79,3.66,1.39,.47))
                worn+=.48*lift(v,u,1.,1.,(10.67,.76,1.38,.56))
                tone=1.-.05*base.smooth((7.-v)/3.)
            depth-=.51*worn
            tint=tuple(c*tone for c in rgb)
            return mesh.point(x,y,tint,max(0.,depth),margin,.72+.52*worn,
                              1.1+1.4*worn,fracture(glyph,x,y,0.))
        return mesh.point(x,y,rgb,depth,margin,.32)
    pairs=list(zip(pts,pts[1:]+pts[:1]))
    norms=[normal(a,b) for a,b in pairs]
    inside=[]
    for k,(u,v) in enumerate(pts):
        (ax,ay),(bx,by)=norms[k-1],norms[k]
        d=.137/(1.+ax*bx+ay*by)
        inside.append((u+(ax+bx)*d,v+(ay+by)*d))
    core=[]
    rim=[]
    for k,((u,v),(x,y)) in enumerate(pairs):
        nx,ny=norms[k]
        (a,b),(c,d)=inside[k],inside[(k+1)%len(inside)]
        split=(nx==ny==0)
        n=1 if split else ceil(hypot(x-u,y-v)/STENCIL_STEP)
        for j in range(n):
            t=j/n
            p=u+t*(x-u)
            q=v+t*(y-v)
            scuff=max(0.,sin(2.25*q+1.77*p)+.37*sin(5.23*p-q)-.62)
            skew=0. if j==0 else rng.uniform(-.021,.023)+.042*scuff
            wobble=0. if j==0 else rng.uniform(-.012,.014)
            depth=.939+.046*sin(p*3.5+q*.6)-scuff*.11
            core.append(vertex(a+t*(c-a)+wobble*nx,b+t*(d-b)+wobble*ny,depth,.13))
            rim.append((vertex(p+nx*skew,q+ny*skew,depth-rng.uniform(.04,.23),0.),split))
    mesh.faces.append(core)
    for i,(out,split) in enumerate(rim):
        if not split:
            j=(i+1)%len(rim)
            mesh.faces.append((out,rim[j][0],core[j],core[i]))


def designations(c,m,approach):
    count=0
    for sign,rw,x in zip(SIDES,ENDS,base.FINGER_X):
        rng=Random(SEED+int(rw))
        x0=x+sign*(base.FINGER_L/2+DIGIT_SETBACK)
        mesh=Film(c,approach if rw=='23' else m,'Designation_'+rw)
        for i,glyph in enumerate(rw):
            y0=-(DIGIT_WIDTH+DIGIT_GAP/2)+i*(DIGIT_WIDTH+DIGIT_GAP)
            for outline in DIGITS[glyph]:
                stencil(mesh,glyph,outline,sign,x0,y0,rng)
        count+=mesh.link()
    return count


def build():
    coll=bpy.data.collections.new('PAINT')
    bpy.context.scene.collection.children.link(coll)
    mat=chalk()
    approach=chalk(lineup=True)
    polys=edge_lines(coll,chalk(edge=True))
    polys+=centreline(coll,mat)+touchdown_blocks(coll,mat)
    polys+=threshold_fingers(coll,mat,approach)+designations(coll,mat,approach)
    if polys>LIMIT:
        raise RuntimeError('PAINT exceeded the source polygon budget')
