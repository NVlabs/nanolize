"""F | Observer seats and the test deck. Datum from base, aft in +X.

A laminated deck with four recessed anchor rails.  The observer's seats are
built locally at (back x, centre y, 0), so their heights are aircraft z.
In S5 the visible side is the back of seat 3. See packet(), shoulder_bar()
and pocket(). S1 f1 sees the second rail below the wrist at x32.
The two loose ends at the aft seat use keyed deformations. No simulation,
runtime script, driver or geometry modifier at load.
"""
import math
from math import sin, cos, pi, tau, sqrt, exp
from random import Random

import bpy
from mathutils import Vector as V
from mathutils.geometry import tessellate_polygon
from mathutils.bvhtree import BVHTree
import base
import shared

PREFIX = "TRACKS_"
SEED = 376
N_FIELDS, JOINTS_PER_RUN = 36, 16
HALF_FIELDS = {0, 7, 14, 18, 20, 22, 25, 29, 32}
FIRST_FASTENED_FIELD = 19
N_SCREWS, N_EDGE_SCREWS = 72, 12
EXTRA_FIXINGS = (19,21,23)  # panels with four more screws on the port side
N_SEATS = len(base.SEATS)
N_PADS, N_FEET, N_HARNESSES, N_SLIDES = 2, 4, 1, 4  # per seat
Z = base.FLOOR
END = base.XEND
TRACKS = base.TRACKS
W = sqrt(base.RAD**2 - Z**2)
HALF_RAIL = .0195
PITCH = .0254     # reconstructed pitch of the keyways
Q = base.QMC
# (field index, bay between rail centres). 0 and 4 touch the kick plates.
PATCHES = {(19,1), (20,2), (21,1), (22,1), (23,1), (25,1), (29,2), (31,2)}
# Unoccupied shoes stay recessed. No loose assembly in the port passage.
DOGS = ((26.01,2),(28.99,3),(32.51,0),(30.96,1),(31.88,0),(32.012,1),
        (33.66,1),(34.16,0),(36.41,2),(39.05,3),(40.55,2))
BOOTS = ((31.666,1,1),(32.648,0,1),(32.963,0,-1),(31.95,1,-1),(31.078,1,-1))
SHADOWS = ((31.351,1),(32.836,0))
PATHS = ((31.42,-.33,1.14,.206),(32.69,-.655,1.12,.238),
         (35.47,-.735,.74,.15),(38.30,-.298,1.25,.22))
# Pivots interrupt the longer streaks where a boot turns across a rail.
HEEL_TURNS = ((32.635,-.696,.116,1),(31.907,-.341,.098,-1))

# Exposed keyways in X, indexed by track. A protective strip fills the slot
# away from the workstations. NECK is the half width of the narrow opening.
OPEN = (((30.8,35.21),), ((30.84,34.72),), ((32.00,33.58),(39.1,41.20)),
        ((33.58,35.1),(39.34,40.1)))
NECK = .0053
SOCKET_R = .0102

# Flotation packet height references. The compressed cover ends about
# 10 mm below these. S2 starts just above the middle seat.
VEST_HEIGHTS = (.453, .437, .496)
# Width stations (m) of the two retaining straps on each wrapped life jacket.
TIES = (((-.091,.032),(.072,.034)),
        ((-.073,.036),(.084,.031)),
        ((-.069,.034),(.094,.031)))
GREY = (2,-1)
REPAIR = 2
ROLLED = (2,-1)
A = V((1,0,0))
B = V((0,1,0))
C = V((0,0,1))
SIDES = (-1,1)
LEAN = .112  # about six degrees
UP = (C-A*LEAN).normalized()
FRONT = B.cross(UP)
BAR_Z = .091


# ---------- Surfaces --------------------------------------------------------

class Finish:
    """Small node vocabulary. Scale and bump distance in real metres."""
    def __init__(self,mat):
        self.mat=mat
        self.nt=mat.node_tree
        self.bs=self.nt.nodes['Principled BSDF']
        self.rgb=tuple(mat.diffuse_color)
        self.rough=self.bs.inputs['Roughness'].default_value
        self.co=self.node('TexCoord').outputs['Object']
    def node(self,kind):
        return self.nt.nodes.new('ShaderNode'+kind)
    def plug(self,socket,val):
        if isinstance(val,bpy.types.NodeSocket):self.nt.links.new(val,socket)
        else:socket.default_value=val
    def noise(self,scale,detail=2,co=None):
        n=self.node('TexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.57
        self.plug(n.inputs[0],self.co if co is None else co)
        return n.outputs['Fac']
    def remap(self,f,a,b,lo=0,hi=1):
        n=self.node('MapRange')
        for i,v in enumerate((f,a,b,lo,hi)):self.plug(n.inputs[i],v)
        return n.outputs[0]
    def math(self,op,a,b):
        n=self.node('Math'); n.operation=op
        self.plug(n.inputs[0],a); self.plug(n.inputs[1],b)
        return n.outputs[0]
    def vec(self,op,a,b=None):
        n=self.node('VectorMath'); n.operation=op
        self.plug(n.inputs[0],a)
        if b is not None:self.plug(n.inputs[1],b)
        return n.outputs[1 if op=='LENGTH' else 0]
    def mix(self,f,a,b):
        n=self.node('MixRGB')
        for i,c in enumerate((f,a,b)):self.plug(n.inputs[i],c)
        return n.outputs[0]

    def bumpy(self,height,gain,mm):
        n=self.node('Bump')
        self.plug(n.inputs['Height'],height)
        self.plug(n.inputs['Strength'],gain)
        self.plug(n.inputs['Distance'],mm*.001)
        self.plug(self.bs.inputs['Normal'],n.outputs[0])

    def tint(self,k):
        return tuple(x*k for x in self.rgb[:3])+(1.,)
    def finish(self,rgb,r):
        self.plug(self.bs.inputs['Base Color'],rgb)
        self.plug(self.bs.inputs['Roughness'],r)
        # Leave the graphs inspectable for the surface pass.
        levels={}
        def place(n,h):
            if levels.get(n,-1)>=h:return
            levels[n]=h
            for x in n.inputs:
                for l in x.links:place(l.from_node,h+1)
        place(self.bs,0)
        y={}
        for n,h in levels.items():
            if h:
                n.location=(self.bs.location.x-h*238,y.get(h,370))
                y[h]=n.location.y-(520 if n.type.startswith('TEX') else 323)


def deck_finish(mat,grit):
    """Dull grit at the sides, a broken, thinner sheen where boots turn out of
    the passage. The same four zones cross the boundaries of the inserts."""
    f=Finish(mat)
    # Local anisotropic distances along the walk. The edges are feathered and
    # broken with two scales of wear along the shared tread path.
    runs=[]
    for x,y,w,h in PATHS:
        d=f.vec('SUBTRACT',f.co,(x,y,Z))
        runs.append(f.vec('LENGTH',f.vec('MULTIPLY',d,(1/w,1/h,1.))))
    dist=f.math('MINIMUM',f.math('MINIMUM',*runs[:2]),f.math('MINIMUM',*runs[2:]))
    mott=f.noise(6.7,4)
    mask=f.remap(f.math('ADD',dist,f.math('MULTIPLY',mott,2.04)),1.26,2.32,1.,0.)
    # Smears along the walk interrupted by short, finer drag marks.
    # Short mottled tracks broken up by the crosswise brushing of shoes.
    long=f.noise(1.,3,f.vec('MULTIPLY',f.co,(19,66,23)))
    cross=f.noise(1.,2,f.vec('MULTIPLY',f.co,(58,37,21)))
    streak=f.math('ADD',f.math('MULTIPLY',long,.54),f.math('MULTIPLY',cross,.46))
    polish=f.math('MULTIPLY',mask,f.remap(streak,.32,.68,.055,1.))
    grit_noise=f.noise(740 if grit else 315,2)
    fraction=f.math('ADD',mott,f.math('MULTIPLY',grit_noise,.65 if grit else .27))
    cloud=f.remap(fraction,.58 if grit else .42,1.12 if grit else .89)
    bg=f.mix(cloud,f.tint(.66 if grit else .78),f.tint(1.16))
    rubbed=f.mix(polish,bg,f.tint(2.35 if grit else 1.87))
    mark=f.noise(1.,2,f.vec('MULTIPLY',f.co,(21,488,14)))
    scratch=f.math('MULTIPLY',mask,f.remap(mark,.68,.772,0,.51))
    col=f.mix(scratch,rubbed,f.tint(.51))
    dull=f.remap(cloud,0,1,f.rough+.061,f.rough-.053)
    rough=f.math('SUBTRACT',dull,f.math('MULTIPLY',polish,.166))
    # The rubber cuts an interrupted arc in the surface dirt. Darker
    # at the outside, grey on the burnished inner part, without decals.
    scuffs=[]
    dirt=[]
    ridges=f.noise(1,2,f.vec('MULTIPLY',f.co,(36,153,12)))
    for x,y,r,side in HEEL_TURNS:
        d=f.vec('SUBTRACT',f.co,(x,y,Z))
        if side<0:
            # At the bench a heel slides aft before it lifts off the deck.
            turn=f.node('VectorRotate')
            turn.rotation_type='Z_AXIS'
            f.plug(turn.inputs['Vector'],d)
            turn.inputs['Angle'].default_value=.47
            d=f.vec('MULTIPLY',turn.outputs['Vector'],(.465,1,1))
        dist=f.vec('LENGTH',d)
        # Clip the far half of the arc and taper it close to the leading toe.
        a=f.vec('LENGTH',f.vec('SUBTRACT',d,(r*.25,r*side,0.)))
        fade=f.remap(a,r*.05,r*(.85 if side<0 else 1.03),.53 if side<0 else 1,0)
        # Scratches from the stones embedded in the tread break the outer
        # heel mark into a few arcs, tapering with the changing pressure.
        cuts=f.noise(1.,2,f.vec('MULTIPLY',d,(59,47,1)))
        fade=f.math('MULTIPLY',fade,f.remap(cuts,.33,.58,.095,1))
        arc=f.math('ADD',dist,f.math('MULTIPLY',ridges,.008))
        ramp=f.math('MULTIPLY',f.remap(arc,r-.021,r-.008),
                    f.remap(arc,r+.005,r+.012,1,0))
        if side<0:
            # The broad streak splits into two on the grit.
            trail=f.math('MULTIPLY',f.remap(arc,r-.044,r-.035,0,.36),
                         f.remap(arc,r-.028,r-.024,1,0))
            ramp=f.math('ADD',ramp,trail)
        scuffs.append(f.math('MULTIPLY',ramp,fade))
        drag=f.math('MULTIPLY',f.remap(arc,r+.006,r+.014),
                    f.remap(arc,r+.017,r+.024,1,0))
        dirt.append(f.math('MULTIPLY',drag,fade))
    rub=f.math('MAXIMUM',*scuffs)
    # Broken edges of two scrapes expose the dull aluminium grey beneath
    # the graphite. A little black rubber at the trailing side of a scuff.
    clean=f.math('MULTIPLY',rub,f.remap(ridges,.23,.67,.41,1))

    # The turn cuts across the straight marks left along the aisle.
    wipe=f.math('MULTIPLY',mask,f.remap(streak,.38,.72,.21,.73))
    col=f.mix(wipe,col,f.tint(3.14 if grit else 2.54))
    col=f.mix(clean,col,(.69,.662,.621,1.))
    skid=f.math('MULTIPLY',f.math('MAXIMUM',*dirt),f.remap(mark,.26,.64,.18,.83))
    col=f.mix(skid,col,f.tint(.37))
    rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',rub,.16))
    # Narrow dust strip along the foot of the kick return. Split the
    # otherwise continuous sheen beside the plates with dry tread rubs.
    if not grit:
        loc=f.node('SeparateXYZ')
        f.plug(loc.inputs[0],f.co)
        wall=f.math('ABSOLUTE',loc.outputs[1],0)
        atwall=f.math('ADD',wall,f.math('MULTIPLY',mott,.043))
        dust=f.remap(atwall,.997,1.045)
        col=f.mix(dust,col,(.054,.046,.038,1))
        rough=f.math('ADD',rough,f.math('MULTIPLY',dust,.17))
        # Shadow of an old seat shoe. Two interrupted dull outlines
        # beside the exposed teeth and cleaner metal inside the outline.
        marks=[]
        for x,j in SHADOWS:
            at=f.vec('SUBTRACT',f.co,(tick(x),TRACKS[j],Z))
            xy=f.node('SeparateXYZ')
            f.plug(xy.inputs[0],f.vec('ABSOLUTE',at))
            ends=f.math('MULTIPLY',xy.outputs[0],18.2)
            sides=f.math('MULTIPLY',xy.outputs[1],24.4)
            marks.append(f.math('MAXIMUM',ends,sides))
        d=f.math('MINIMUM',*marks)
        d=f.math('ADD',d,f.math('MULTIPLY',ridges,.17))
        rubout=f.noise(1.,2,f.vec('MULTIPLY',f.co,(18,49,15)))
        remains=f.remap(f.math('ADD',rubout,f.math('MULTIPLY',ridges,.57)),
                        .60,.96,.13,.95)
        mark=f.math('MULTIPLY',f.remap(d,.97,1.04),f.remap(d,1.06,1.18,1,0))
        mark=f.math('MULTIPLY',mark,remains)
        stain=f.math('MULTIPLY',f.remap(d,.83,1.04,.72,0),remains)
        col=f.mix(stain,col,(.57,.537,.49,1))
        col=f.mix(mark,col,(.064,.053,.041,1))
        rough=f.math('ADD',rough,f.math('MULTIPLY',stain,.1))
    else:
        # Chalky breaks at the top of the granular coating where a boot
        # dragged out of the rail. A coarser patch of grit around each scar.
        skid=f.vec('SUBTRACT',f.co,(32.42,-.48,Z))
        turn=f.node('VectorRotate')
        turn.rotation_type='Z_AXIS'
        f.plug(turn.inputs['Vector'],skid)
        turn.inputs['Angle'].default_value=.268
        brush=turn.outputs[0]
        radius=f.vec('LENGTH',f.vec('MULTIPLY',brush,(3.34,18.,1)))
        dragging=f.remap(radius,.08,1,1,0)
        tracers=f.noise(1.,2,f.vec('MULTIPLY',brush,(16,181,2)))
        dragging=f.math('MULTIPLY',dragging,f.remap(tracers,.36,.62,.025,.85))
        col=f.mix(dragging,col,(.472,.466,.445,1))
        rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',dragging,.102))
    # At the operating position the abrasive is clogged with rubber.
    # One dark, diffuse standing area on both the facing and the insert.
    offset=f.vec('SUBTRACT',f.co,(32.267,-.728,Z))
    planted=f.vec('LENGTH',f.vec('MULTIPLY',offset,(5.65,5.04,1)))
    pressure=f.remap(f.math('ADD',planted,f.math('MULTIPLY',mott,.49)),.86,1.8,.79,0.)
    col=f.mix(pressure,col,(.016,.015,.014,1))
    rough=f.math('ADD',rough,f.math('MULTIPLY',pressure,.18))
    f.bumpy(grit_noise,.5 if grit else .29,.40 if grit else .13)
    f.finish(col,rough)


def metal_finish(mat,along):
    f=Finish(mat)
    fleck=f.noise(20.3,3)
    aniso=(4,570,296) if along else (175,83,197)
    scuff=f.noise(1.0,2,f.vec('MULTIPLY',f.co,aniso))
    grime=f.remap(f.math('ADD',fleck,scuff),.67,1.38)
    rgb=f.mix(grime,f.tint(.84),f.tint(1.13))
    f.bumpy(scuff,.13,.054)
    f.finish(rgb,f.remap(grime,0,1,f.rough+.055,f.rough-.045))


def cheek_finish(mat):
    """Side cheeks of the aft seat. Paint rubbed off by the passing hand
    and by the belt swivel, with an oxide line down low."""
    f=Finish(mat)
    n=f.noise(72,2)
    fleck=f.noise(211,1)
    tone=f.noise(1,3,f.vec('MULTIPLY',f.co,(55,72,16)))
    edge=f.node('SeparateXYZ')
    f.plug(edge.inputs[0],f.co)
    # Measure the two long edges in the frame's own inclined coordinates.
    x=f.math('ADD',edge.outputs[0],f.math('MULTIPLY',edge.outputs[2],LEAN))
    along=f.math('ABSOLUTE',f.math('SUBTRACT',x,.073),0)
    across=f.math('ABSOLUTE',edge.outputs[1],0)
    corner=f.math('ADD',along,f.math('SUBTRACT',across,.194))
    outer=f.remap(corner,.022,.033)
    z=edge.outputs[2]
    hand=f.remap(z,.028,.159)
    band=f.remap(z,-.189,-.301)
    traffic=f.math('MAXIMUM',hand,band)
    chips=f.math('ADD',tone,f.math('ADD',f.math('MULTIPLY',fleck,.42),n))
    broken=f.math('ADD',chips,f.math('MULTIPLY',traffic,.57))
    bare=f.math('MULTIPLY',outer,f.remap(broken,1.73,1.94))
    smooth=f.remap(f.math('ADD',tone,f.math('MULTIPLY',n,.36)),.43,.92)
    painted=f.mix(smooth,f.tint(.58),f.tint(1.21))
    rgb=f.mix(bare,painted,(.59,.564,.504,1))
    f.plug(f.bs.inputs['Metallic'],f.remap(bare,0,1,.32,.69))
    rough=f.math('SUBTRACT',f.remap(smooth,0,1,.546,.353),f.math('MULTIPLY',bare,.121))
    f.bumpy(f.math('ADD',n,f.math('MULTIPLY',bare,.65)),.27,.29)
    f.finish(rgb,rough)


def rail_finish(mat):
    """Leave oxides in the field of the extrusion. Erode the anodising
    through to aluminium where a shoe scuffed across several sockets."""
    f=Finish(mat)
    wear=[]
    for x,j,s in BOOTS:
        d=f.vec('SUBTRACT',f.co,(x,TRACKS[j]+s*.012,Z))
        wear.append(f.vec('LENGTH',f.vec('MULTIPLY',d,(14,66,20))))
    nearest=wear[0]
    for q in wear[1:]:nearest=f.math('MINIMUM',nearest,q)
    grain=f.noise(1.,3,f.vec('MULTIPLY',f.co,(16,544,88)))
    scrape=f.noise(1.,3,f.vec('MULTIPLY',f.co,(127,12,42)))
    chips=f.math('ADD',f.math('MULTIPLY',grain,.76),scrape)
    inside=f.remap(f.math('ADD',nearest,chips),1.4,2.18,1.,0.)
    bare=f.math('MULTIPLY',inside,f.remap(scrape,.25,.54,.24,1))
    # Longitudinal weathering where the front edge of a mounting foot
    # has ridden along the rail. Short clear breaks only, no runway stripes.
    dragged=f.noise(1.,3,f.vec('MULTIPLY',f.co,(4.7,53,9)))
    dull=f.remap(f.math('ADD',dragged,f.math('MULTIPLY',grain,.47)),.536,.934)
    ground=f.mix(dull,f.tint(.41),f.tint(1.57))
    rgb=f.mix(bare,ground,(.827,.806,.754,1.))
    f.plug(f.bs.inputs['Metallic'],f.remap(bare,0,1,.31,.45))
    f.bumpy(chips,.25,.096)
    f.finish(rgb,f.math('SUBTRACT',f.remap(dull,0,1,.64,.39),
                        f.math('MULTIPLY',bare,.103)))


def flank_finish(mat):
    """Rubbed flats on the two shallow beads of each extrusion. Tangent
    follows the drawn direction of the alloy and the sliding seat dogs."""
    f=Finish(mat)
    cut=f.noise(1,3,f.vec('MULTIPLY',f.co,(4.2,106,195)))
    pit=f.noise(1,2,f.vec('MULTIPLY',f.co,(130,229,41)))
    f.plug(f.bs.inputs['Tangent'],(1,0,0))
    f.plug(f.bs.inputs['Anisotropic'],.44)
    clear=f.remap(f.math('ADD',cut,f.math('MULTIPLY',pit,.44)),.58,.88)
    # Fine exposed aluminium at the two beads catches the window
    # in short, abraded segments where the carriage slid along the track.
    f.plug(f.bs.inputs['Metallic'],f.remap(clear,0,1,.78,.24))
    f.bumpy(pit,.19,.086)
    f.finish(f.mix(clear,f.tint(.28),f.tint(1.1)),f.remap(clear,0,1,.52,.24))


def socket_finish(mat):
    """Dirt caught around the lower bearing, bright scoured upper edge.
    The pedestals keep local x/y and aircraft z."""
    f=Finish(mat)
    scale=f.noise(63.,3)
    grains=f.noise(306.,2)
    z=f.node('SeparateXYZ')
    f.plug(z.inputs[0],f.co)
    t=f.math('ADD',z.outputs[2],f.math('MULTIPLY',scale,.026))
    clean=f.remap(t,Z+.021,Z+.054)
    mott=f.remap(f.math('ADD',scale,grains),.70,1.37)
    colour=f.mix(mott,f.tint(.78),f.tint(1.14))
    colour=f.mix(clean,f.mix(mott,f.tint(.37),f.tint(.81)),colour)
    f.bumpy(grains,.15,.084)
    f.finish(colour,f.math('SUBTRACT',f.remap(mott,0,1,.67,.5),
                            f.math('MULTIPLY',clean,.14)))


def textile(mat,kind):
    f=Finish(mat)
    # Broad changes of dye, nap or handling. Drier fibres on the webbing,
    # soft grain in the oilcloth, directional pick on the two woven straps.
    mott=f.noise(11,4)
    fabric=kind in ('web','twill')
    weave=f.noise(1.,2,f.vec('MULTIPLY',f.co,
                  {'web':(602,993,783),'twill':(930,580,622),
                   'vinyl':(412,614,564),'oilcloth':(283,340,481)}[kind]))
    v=f.remap(f.math('ADD',mott,f.math('MULTIPLY',weave,.49)),.49,1.01)
    rgb=f.mix(v,f.tint(.73),f.tint(1.16))
    rough=f.remap(v,0,1,f.rough+.104,f.rough-.11)
    if kind=='web':
        # Subtle ribs about a millimetre apart. Mesh eyelets and webbing
        # selvedges provide larger-scale structure as the camera defocuses.
        rib=f.node('TexWave')
        rib.bands_direction='Y'
        f.plug(rib.inputs['Vector'],f.co)
        rib.inputs['Scale'].default_value=204
        rib.inputs['Distortion'].default_value=.67
        weave=f.math('ADD',weave,f.math('MULTIPLY',rib.outputs['Fac'],.22))
    if kind=='oilcloth':
        # A little bleach in the warm fabric under the translucent coating.
        dye=f.noise(1.,2,f.vec('MULTIPLY',f.co,(41,36,19)))
        fog=f.remap(f.math('ADD',mott,dye),.68,1.24)
        rgb=f.mix(fog,f.tint(.84),(.397,.162,.085,1))
        rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',fog,.079))
        f.plug(f.bs.inputs['Coat Weight'],.172)
        f.plug(f.bs.inputs['Coat Roughness'],f.remap(v,0,1,.49,.236))
    if mat.name in (PREFIX+'band',PREFIX+'new'):
        # Gripped fibres on the two pull ends and the pinched edge
        # of a replacement shoulder strap darken where handled.
        z=f.node('SeparateXYZ')
        f.plug(z.inputs[0],f.co)
        end=.322 if mat.name==PREFIX+'band' else .163
        stain=f.remap(f.math('ADD',z.outputs[2],f.math('MULTIPLY',mott,.043)),
                      end-.018,end+.044,.53,.0)
        stain=f.math('MULTIPLY',stain,f.remap(v,.19,.81,1,.25))
        rgb=f.mix(stain,rgb,f.tint(.28))
        rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',stain,.18))
    if mat.name==PREFIX+'gum':
        # Worn through to the dark adhesive along several filaments.
        rip=f.noise(84,2)
        dry=f.remap(f.math('ADD',rip,f.math('MULTIPLY',v,.37)),.51,.87)
        rgb=f.mix(dry,(.068,.054,.044,1),f.tint(1.41))
        rough=f.remap(dry,0,1,.48,.81)
    if mat.name==PREFIX+'heel':
        # Hands and overalls polish the front corner only.
        off=f.vec('SUBTRACT',f.co,(.40,-.212,-.268))
        wear=f.vec('LENGTH',f.vec('MULTIPLY',off,(7.4,28,32)))
        clean=f.remap(f.math('ADD',wear,mott),.50,1.86,1,0)
        rgb=f.mix(clean,rgb,f.tint(1.58))
        rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',clean,.126))
    if mat.name==PREFIX+'pocket':
        # Waxy handling polish concentrated at the elastic mouth. Less
        # rubbing and a warmer, dustier colour towards the bottom seam.
        z=f.node('SeparateXYZ')
        f.plug(z.inputs[0],f.co)
        dip=f.math('ADD',z.outputs[2],f.math('MULTIPLY',mott,.093))
        hands=f.remap(dip,.006,.097)
        rgb=f.mix(hands,rgb,f.mix(v,f.tint(.67),f.tint(1.7)))
        rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',hands,.092))
        rub=f.noise(1,2,f.vec('MULTIPLY',f.co,(31,19,42)))
        wax=f.remap(f.math('ADD',rub,f.math('MULTIPLY',mott,.62)),.70,1.07,0,.83)
        rgb=f.mix(wax,rgb,f.tint(1.31))
        rough=f.math('SUBTRACT',rough,f.math('MULTIPLY',wax,.156))
    f.bumpy(weave,.39 if fabric else .24,.204 if fabric else .144)
    f.finish(rgb,rough)


def palette():
    colors = {k: shared.finish(k, PREFIX+'Fix') for k in
              ('steel', 'alloy', 'rubber', 'rack', 'dark', 'gasket')}
    def put(k, hx, rough, metal=0, sheen=0):
        mat = bpy.data.materials.new(PREFIX+k)
        colors[k]=mat
        mat.use_nodes=True
        mat.diffuse_color=shared._linear('#'+hx)
        p=mat.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value=mat.diffuse_color
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        p.inputs['Sheen Weight'].default_value=sheen
    put('leaf','ded3b4',.79)
    put('bakelite','4d2924',.33)
    put('brassed','c5ad7d',.34,.67)
    put('carbon','555861',.67)
    put('copy','d3ccbc',.73)
    put('ruling','81524a',.71)
    put('core','B59368',.84)
    put('deck','848687',.53,.16)
    put('grip','5b5e5f',.66,.07)
    put('track','b9b7ab',.43,.52)
    put('chamfer','c1bfb6',.49,.39)
    put('turnscrew','cac6bd',.38,.27)
    put('shine','e5e1d9',.36,.91)
    flank_finish(colors['shine'])
    put('edge','8d8d89',.36,.81)
    put('clamp','575550',.41,.73)
    put('throat','706c61',.53,.38)
    put('scuff','eeeae0',.46,.16)
    put('nick','edeadf',.27,.75)
    put('anodised','979692',.51,.43)
    put('shoe','969389',.47,.39)
    put('frame','696b69',.407,.29)
    put('cheek','6b6e69',.41,.29)
    put('heel','aa9e86',.63,0,.24)
    put('crease','c2ad87',.58,0,.21)
    put('lapedge','b4a27e',.71,0,.17)
    put('lapweb','897556',.65,0,.18)
    put('cuff','584f40',.555,0,.14)
    cheek_finish(colors['cheek'])
    put('shell','897965',.535,.03)
    put('pad','737063',.61,0,.12)
    put('spare','aea081',.69,0,.16)
    put('gum','b2a17e',.69)
    put('pocket','77614e',.586,0,.045)
    put('piping','504037',.43)
    put('rim','927158',.49)
    put('vest','9b5a40',.54)
    put('binding','a38565',.62,0,.05)
    put('band','a69176',.64,0,.08)
    put('belt','615945',.604,0,.16)
    put('selvedge','39332b',.53,0,.14)
    put('new','91948b',.63,0,.15)
    put('fold','877159',.70,0,.08)
    put('lip','675344',.56,0,.07)
    put('tape','988d74',.71)
    put('thread','8c8267',.67)
    put('release','853531',.36,.25)
    deck_finish(colors['deck'],False)
    deck_finish(colors['grip'],True)
    rail_finish(colors['track'])
    socket_finish(colors['shoe'])
    for key in ('edge','scuff','frame','clamp','release','anodised','chamfer','turnscrew'):
        metal_finish(colors[key],key=='anodised')
    for k,kind in (('heel','twill'),('pad','twill'),('crease','twill'),
                   ('lapweb','web'),('lapedge','web'),('spare','twill'),('tape','twill'),('gum','twill'),('vest','oilcloth'),
                   ('pocket','vinyl'),('rim','vinyl'),('shell','vinyl'),('belt','web'),
                   ('new','web'),('band','web'),('fold','web'),('piping','vinyl')):
        textile(colors[k],kind)
    return colors


# ---------- Mesh building ---------------------------------------------------

def unit(v,axis):
    # Projection onto plane normal to axis (unit length).
    return (v-axis*axis.dot(v)).normalized()


def curve(controls, steps=3):
    """Centripetal Catmull-Rom sections. Short turns after long drops are safe."""
    pts=[V(p) for p in controls]
    ext=[2*pts[0]-pts[1],*pts,2*pts[-1]-pts[-2]]
    for a,b,c,d in zip(ext,ext[1:],ext[2:],ext[3:]):
        l,m,n=[sqrt(max(.000001,(y-x).length)) for x,y in ((a,b),(b,c),(c,d))]
        u=m*((b-a)/l-(c-a)/(l+m)+(c-b)/m)
        v=m*((c-b)/m-(d-b)/(m+n)+(d-c)/n)
        for i in range(steps):
            t=i/steps
            yield b.lerp(c,t*t*(3-2*t)) + u*(t*(t-1)**2) + v*(t*t*(t-1))
    yield pts[-1]


def axes(points, across, twist=None):
    """Material frames for line work. Width follows a fixed axis projected
    into the section, except on free tubing, which parallel-transports it."""
    last=None
    for i,p in enumerate(points):
        d=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        q=across(i/(len(points)-1),d) if callable(across) else across
        w=unit(q if q is not None else (last if last is not None else d.orthogonal()),d)
        if twist:
            a=twist(i/(len(points)-1))
            w=w*cos(a)+d.cross(w)*sin(a)
        yield p,w,d.cross(w)
        last=w


def rectangle(w,h,r):
    return ((w-r,-h),(w,-h+r),(w,h-r),(w-r,h),(-w+r,h),
            (-w,h-r),(-w,-h+r),(-w+r,-h))


class Batch:
    """A mesh per assembly, in that assembly's own axes, with named finishes."""
    def __init__(self,kit,name,origin=(0,0,0)):
        self.kit, self.name, self.origin = kit,PREFIX+name,origin
        self.v=[]; self.f=[]; self.ids=[]; self.norm=[]; self.mats={}
    def face(self,indices,mat,s=False):
        self.f.append(indices)
        self.ids.append(self.mats.setdefault(mat,len(self.mats)))
        self.norm.append(s)
    def ring(self,points):
        k=len(self.v)
        self.v.extend(points)
        return list(range(k,len(self.v)))
    def join(self,a,b,mat,s=False,closed=True):
        for j in range(len(a) if closed else len(a)-1):
            i=(j+1)%len(a)
            self.face((a[j],a[i],b[i],b[j]),mat[j] if type(mat)==list else mat,s)
    def loft(self,rows,mat,s=False,cap=True):
        prev=None
        for row in rows:
            ii=self.ring(row)
            if prev is not None:
                self.join(prev,ii,mat,s)
            elif cap:
                self.face(ii[::-1],mat[0] if type(mat)==list else mat)
            prev=ii
        if cap:self.face(prev,mat[0] if type(mat)==list else mat)
    def box(self,o,size,mat,r=0,x=A,y=B):
        o,x,y=V(o),V(x),V(y)
        z=x.cross(y)
        w,h,t=(q*.5 for q in size)
        if not r:
            pts=[o+x*(i*w)+y*(j*h) for i,j in ((1,-1),(1,1),(-1,1),(-1,-1))]
            self.loft([[q+z*(s*t) for q in pts] for s in SIDES],mat)
            return
        r=min(r,w*.85,h*.85,t*.85)
        self.loft([[o+x*u+y*v+z*k for u,v in rectangle(w-a,h-a,r-a*.55)]
                   for k,a in ((-t,r*.72),(-t+r*.72,0),(t-r*.72,0),(t,r*.72))],mat)
    def tube(self,points,r,mat,n=8,cap=True):
        pts=[V(p) for p in points]
        xy=[(r*cos(i*tau/n),r*sin(i*tau/n)) for i in range(n)]
        self.loft(([o+x*u+y*v for u,v in xy] for o,x,y in axes(pts,None)),mat,True,cap)
    def rod(self,a,b,r,mat,n=10): self.tube([a,b],r,mat,n)
    def finish(self):
        coll,materials=self.kit
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for key in self.mats: me.materials.append(materials[key])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.norm)
        me.update()
        obj=bpy.data.objects.new(self.name,me)
        coll.objects.link(obj)
        obj.location=self.origin
        return obj


# ---------- Floor sandwich, countersinks and rails --------------------------

def fields():
    bounds=[END[0]]
    for i in range(N_FIELDS-1):
        bounds.append(bounds[-1]+base.FRAME_PITCH*(1 if i in HALF_FIELDS else 2))
    return bounds+[END[1]]


def disc(x,y,r,z=Z,n=12,a=0):
    return [(x+r*cos(tau*i/n+a),y+r*sin(tau*i/n+a),z) for i in range(n)]


def screw(g,x,y,a,i):
    # Two semicircular halves of a slotted screw. The slot has a real bottom.
    def pt(r,z,t):return (x+r*cos(t+a),y+r*sin(t+a),Z+z)
    top='turnscrew' if i%11 else 'scuff'
    g.loft([disc(x,y,.0042,Z-.0011,10,a)[::-1],disc(x,y,.0057,Z,10,a)[::-1]],'clamp',True,False)
    g.loft([disc(x,y,.00465,Z-.00087,10,a),disc(x,y,.00465,Z-.00036,10,a)],'dark')
    for d in (0,pi):
        g.loft([[pt(r,z,d+.090+(pi-.18)*j/5) for j in range(6)]
                for r,z in ((.00465,-.0004),(.00421,-.00009))],top)
    return disc(x,y,.0057,Z,10,a)


def perimeter(x0,x1,y0,y1,z):
    # Shear the hidden ends of the floor into the bore. Only the upper
    # contact plane reaches the full specified span.
    w=sqrt(base.RAD**2-z*z)
    lo=max(-w,y0)
    hi=min(w,y1)
    return [(x0,lo,z),(x1,lo,z),(x1,hi,z),(x0,hi,z)]


def sandwich(g,l,r):
    # Alloy underskin, sealed balsa and a thin supporting skin under the facing.
    zs=(Z-.066,Z-.0648,Z-.0154,Z-.014)
    loops=[g.ring(perimeter(l,r,-W,W,z)) for z in zs]
    g.face(loops[0][::-1],'frame')
    for u,v,m in zip(loops,loops[1:],('frame','core','clamp')):
        g.join(u,v,m)
    g.face(loops[-1],'clamp')


def panel(g,x0,x1,y0,y1,holes):
    def rect(m,z):
        return perimeter(x0+m,x1-m,y0+m,y1-m,z)
    g.loft((rect(0,Z-.005),rect(0,Z-.00104),rect(.00135,Z)),'track',False,False)
    facing(g,rect(.00135,Z),holes,'deck')


def facing(g,outer,holes,finish):
    if not holes:
        g.face(g.ring(outer),finish)
        return
    # Insets share their borders with the facing. All four contact surfaces at Z.
    loops=[[V(p) for p in outer]]+[[V(p) for p in reversed(h)] for h in holes]
    ids=g.ring(p for l in loops for p in l)
    for tri in tessellate_polygon(loops):
        g.face(tuple(ids[i] for i in tri),finish)


def patch(g,cx,cy,w,h,field):
    outer=[(cx+x,cy+y,Z) for x,y in rectangle(w,h,.019)]
    if field!=21:
        g.loft([[(x,y,Z-.001) for x,y,_ in outer], outer],'grip')
        return outer

    # At the toe of the worn heel arc the abrasive coating is cracking
    # across the edge of the insert. A narrow remnant of the dull brown
    # bond between exposed alloy and grit. Keep the whole bearing face at Z.
    rng=Random(SEED+121)
    scar=[[],[],[]]
    for i in range(35):
        y=-.141+i*.0043
        t=(i+rng.uniform(-.37,.32))/34
        depth=.0014+.0021*rng.random()
        depth+=.009*exp(-((t-.182)/.084)**2)+.0048*exp(-((t-.486)/.13)**2)
        depth+=.0017*sin(i*1.41)+.0021*sin(i*.89+.53)
        depth=max(.00035,depth)*sin(pi*(i+.5)/35)**.44
        for line,q in zip(scar,(0.,rng.uniform(.37,.79),1.)):
            line.append((cx+w-depth*q,cy+y,Z))
    boundary=outer[:2]+scar[0]+outer[2:]
    bottom=g.ring([(x,y,Z-.001) for x,y,_ in boundary])
    side=g.ring(outer)
    a,b,c=[g.ring(line) for line in scar]
    g.face(bottom[::-1],'grip')
    g.join(bottom,side[:2]+a+side[2:],'grip')
    g.join(a,b,['scuff' if rng.random()>.30 else 'deck' for k in a],False,False)
    g.join(b,c,'carbon',False,False)
    g.face(side[:2]+[a[0],b[0]]+c+[b[-1],a[-1]]+side[2:],'grip')
    return boundary


def cloth_mark(g,index):
    """Gummed cloth burnished into the alloy facing and torn along a thread.
    Only a short ragged remnant and the outline on the deck still adhere.
    A true inset in the plate, its highest point is exactly the floor."""
    x,y,length,w,angle=((32.095,-.906,.085,.024,1.22),
                        (31.581,-.361,.057,.017,-.49))[index]
    rng=Random(1323+index)
    a=A*cos(angle)+B*sin(angle)
    b=B*cos(angle)-A*sin(angle)
    origin=V((x,y,Z))
    top=[]
    for i in range(2):
        s=1-2*i
        top.append(origin+a*(s*length*.07)-b*(s*w*.5))
        for j in range(13):
            f=j/12
            end=length*.5+rng.uniform(-.002,.002)
            if i!=index:
                end-=.019*f+.004*(j>8)
            else:
                end-=.008*sin(5.2*f)**8
            top.append(origin+s*a*end+b*(s*(f-.5)*w))
    g.loft([[p-.00045*C for p in top],top],'gum')
    return top


def adaptor(g,at,y0,y1):
    """Slotted flush face on the transverse load transfer from a narrow
    single seat to rails wider than the distance between its feet."""
    yc=.5*(y0+y1)
    w=(y1-y0)*.5
    def rect(b,z):
        return [(at+x,yc+y,Z+z) for x,y in rectangle(.029-b,w-b,.005)]
    g.loft([rect(.0003,-.005),rect(.0003,-.001),rect(.0013,0)],'frame',False,False)
    holes=[]
    for y in (y0+.0155,y1-.016):
        # A washer in a shallow drilled pocket. Socket recess in the centre.
        rim=disc(at,y,.0071,Z,12)
        g.loft([disc(at,y,.0058,Z-.0016,12)[::-1],rim[::-1]],'clamp',True,False)
        g.loft([disc(at,y,.0062,Z-.002,12),disc(at,y,.0059,Z-.00044,12)],'edge')
        g.loft([disc(at,y,.0034,Z-.0006,6),disc(at,y,.0034,Z-.00028,6)],'dark')
        holes.append(rim)
    facing(g,rect(.0013,0),holes,'anodised')
    return rect(0,0)


def cross_ties(g,i):
    x,y=base.SEATS[i]
    for u in (.094,.486):
        # The hidden alloy stretcher continues through the core to both T-slots.
        g.box((x+u,.5*(TRACKS[2]+max(TRACKS[3],y+.21)),Z-.019),
              (.058,max(TRACKS[3],y+.21)-TRACKS[2]+.021,.018),'clamp',.0025)
        for v in TRACKS[2:]:
            for j in SIDES:
                g.rod((x+u+j*PITCH,v,Z-.013),(x+u+j*PITCH,v,Z-.0052),.0078,'steel',8)
        for s in SIDES:
            g.box((x+u,y+.176*s,Z-.008),(.045,.041,.010),'clamp')


def deck(kit):
    l,r=END
    core=Batch(kit,'Underlay')
    sandwich(core,l,r)
    # A returned edge under each kick plate closes even the transverses.
    edge=W-.006
    for sign in SIDES:
        a,b=sorted((sign*edge,sign*W))
        core.loft([perimeter(l,r,a,b,Z-.007),perimeter(l,r,a,b,Z)],'gasket')
    bays=list(zip([-edge]+[y+HALF_RAIL+.001 for y in TRACKS],
                  [y-HALF_RAIL-.001 for y in TRACKS]+[edge]))
    for y0,y1 in bays:
        bottom_loop=core.ring(perimeter(l,r,y0,y1,Z-.014))
        top_loop=core.ring(perimeter(l,r,y0,y1,Z-.004))
        core.join(bottom_loop,top_loop,'rubber')
        core.face(top_loop,'rubber')
    core.finish()
    ties=Batch(kit,'SeatTies')
    for seat in range(N_SEATS):cross_ties(ties,seat)
    field=Batch(kit,'Fields')
    screwkit=Batch(kit,'Countersinks')
    edgekit=Batch(kit,'EdgeFixings')
    edge_rng=Random(SEED+15)
    strips=Batch(kit,'NonSlip')
    fasteners=Random(SEED+82)
    rng=Random(SEED)
    xx=fields()
    k=0
    for i,(x0,x1) in enumerate(zip(xx,xx[1:])):
        for j,(y0,y1) in enumerate(bays):
            holes=[]
            if 0<=i-FIRST_FASTENED_FIELD<N_EDGE_SCREWS//2 and j==0:
                # A second line at the toe of the kick plate. Leave it on
                # the walking surface, 36 mm clear of the wall return.
                for x in (x0+.021,x1-.021):
                    holes.append(screw(edgekit,x,base.AISLE[0]+.036,edge_rng.uniform(0,pi),i+4))
            if 0<=i-FIRST_FASTENED_FIELD<N_SCREWS//12 and j in (1,2,3):
                for x in (x0+.021,x1-.021):
                    for y in (y0+.023,y1-.023):
                        holes.append(screw(screwkit,x,y,rng.uniform(0,pi),k))
                        k+=1
            # An extra line of countersunk fixings along the long panels
            # at London, also part way along the abraded side of the kick.
            if i in EXTRA_FIXINGS and j in (0,1):
                xp=.52*(x1-x0)+x0+fasteners.uniform(-.024,.014)
                for py in ((y1-.024,base.AISLE[0]+.036) if j==0 else (y0+.023,y1-.023)):
                    holes.append(screw(screwkit,xp,py,fasteners.uniform(.0,pi),k))
                    k+=1
            if (i,j)==(21,0):holes.append(cloth_mark(edgekit,0))
            if (i,j)==(20,1):holes.append(cloth_mark(edgekit,1))
            if (i,j) in PATCHES:
                holes.append(patch(strips,(x1+x0)/2,(y1+y0)/2+rng.uniform(-.014,.01),
                                   (x1-x0)/2-rng.uniform(.038,.079),
                                   (y1-y0)/2-rng.uniform(.048,.075),i))
            if j in (3,4):
                for x,y in base.SEATS:
                    for p in (x+.094,x+.486):
                        if x0<p<x1 and (j==3 or y+.176>y0):
                            holes.append(adaptor(ties,p,y0+.002,min(y1-.002,y+.22)))
            panel(field,x0+.0012,x1-.0012,y0,y1,holes)
    ties.finish()
    field.finish()
    screwkit.finish()
    edgekit.finish()
    strips.finish()


def index(x):
    return round((x-Q)/PITCH)


def tick(x):
    return Q+index(x)*PITCH


def profile(g,j,s,l,r):
    y=TRACKS[j]
    # Outer edge, a narrow bead and return under the lips. The outside
    # shoulders and upper faces on both sides are at the same hard datum.
    # Shallow rounded channels between the coplanar bearing surfaces.
    # The two slopes catch different parts of the neighbouring slit.
    outline=((.0117,0),(.0125,-.00043),(.0135,-.00025),(.0151,0),
             (.0154,-.00028),(.0158,0),(.0163,0),(.0187,-.00118),
             (.0195,-.00139),(.0195,-.010))
    left=[(l,y+s*v,Z+z) for v,z in outline]
    right=[(r,y+s*v,Z+z) for v,z in outline]
    if s<0: left,right=right,left
    g.join(g.ring(right),g.ring(left),['edge','shine','shine','clamp',
                                          'track','track','shine','edge','clamp'],False,False)
    g.box(((l+r)*.5,y+s*.0154,Z-.0068),(r-l,.0072,.0056),'clamp')
    # Upper flange with its circular plunger cutouts. True chamfer on the
    # inner lip and dark relieved edge underneath.
    def lip(pts):
        inner=g.ring((x,y+s*v,Z-.004) for x,v in pts)
        top=g.ring((x,y+s*v,Z-.00074) for x,v in pts)
        edge=g.ring((x,y+s*(v+.00106),Z) for x,v in pts)
        band=g.ring((x,y+s*.0117,Z) for x in (pts[0][0],pts[-1][0]))
        # Close the bottom of each overhanging lip into the side of the rail.
        toe=g.ring((x,y+s*.0118,Z-.004) for x in (pts[0][0],pts[-1][0]))
        xmid=.5*(pts[0][0]+pts[-1][0])
        heel=any(j==channel and s==side and abs(xmid-x)<.037 for x,channel,side in BOOTS)
        vacant=any(j==channel and abs(xmid-x)<.033 for x,channel in SHADOWS)
        if s<0:
            for row in (inner,top,edge,band,toe):row.reverse()
        if heel or vacant:
            # Leave islands of dull finish where the heel rubbed. Narrow the
            # worn strip as it leaves a tooth, keeping it flush with the deck.
            pts2=pts if s>0 else pts[::-1]
            u=g.ring((x,y+s*(v+.00106+(.01064-v)*(.51+.24*sin(x*350)+.13*sin(x*715))),Z)
                     for x,v in pts2)
            g.face(u+band[::-1],'frame' if vacant else 'track')
            g.join(edge,u,'clamp' if vacant else 'scuff',False,False)
        else:g.face(edge+band[::-1],'track')
        g.face(inner[::-1]+toe,'clamp')
        g.join(inner,top,'throat',False,False)
        if heel:
            # Each kick leaves a few facets polished across the dull crown.
            bevel=['nick' if sin(x*413+v*82)>.1 else 'scuff' for x,v in pts2]
        else:
            bevel='dark' if vacant else 'chamfer'
        g.join(top,edge,bevel,False,False)
    m=math.acos(NECK/SOCKET_R)
    # Most of the starboard slots are under the racks. Keep their pitch
    # and throat, but use fewer facets on the sheltered arcs.
    steps=5 if j<2 else 2
    arc=[(SOCKET_R*sin(m*k/steps),SOCKET_R*cos(m*k/steps))
         for k in range(-steps,steps+1)]
    left=l
    for start,end in OPEN[j]:
        for k in range(index(start),index(end)):
            x=Q+k*PITCH
            pts=[(x+u,v) for u,v in arc]
            lip([(left,NECK),pts[0]])
            lip(pts)
            left=pts[-1][0]
    lip([(left,NECK),(r,NECK)])


def fittings(kit):
    g=Batch(kit,'ParkedShoes')
    for at,j in DOGS:
        y=TRACKS[j]
        x=tick(at)
        g.box((x,y,Z-.0055),(.074,.0098,.0094),'clamp',.0009)
        # The small bridge of an exposed clamp sits just below the
        # working plane. Its hardened locking pin and plain stop differ.
        if any(a<x<b for a,b in OPEN[j]):
            g.box((x,y,Z-.00082),(.041,.0092,.00079),'turnscrew',.00032)
            g.box((x-.001,y,Z-.00043),(.027,.0046,.00031),'clamp',.00013)
        for d in (-PITCH,PITCH):
            # Flush retaining studs when the keyhole is open. Leave
            # the smaller head on the lengths behind the protective strip.
            if any(a<x+d<b for a,b in OPEN[j]):
                r=.00845
                g.loft([disc(x+d,y,rad,Z-dz,14) for rad,dz in
                        ((r,.0045),(r,.0013),(r-.00086,.0005))],'anodised')
                if d>0:
                    g.rod((x+d,y,Z-.00068),(x+d,y,Z-.00034),.0048,'scuff',12)
                    g.rod((x+d,y,Z-.00048),(x+d,y,Z-.00027),.00265,'clamp',6)
                else:
                    g.rod((x+d,y,Z-.00087),(x+d,y,Z-.00037),.0052,'throat',12)
            else:
                g.rod((x+d,y,Z-.001),(x+d,y,Z-.0004),.0046,'edge',10)
                g.rod((x+d,y,Z-.0005),(x+d,y,Z-.00032),.002,'dark',6)
            g.rod((x+d,y,Z-.008),(x+d,y,Z-.0044),.009,'steel',10)
    # Raised rim inside one vacant seat shoe. A steel circlip holds down
    # the old plunger in the socket. Its split is turned towards the aisle.
    x,y=tick(32.51),TRACKS[0]
    for side in SIDES:
        xx=x+side*PITCH
        a=1.64+side*.8
        ring=[(xx+.0066*cos(a+j*.346),y+.0066*sin(a+j*.346),Z-.00066)
                  for j in range(18)]
        g.tube(ring,.00064,'scuff',6)
    # Stale packing and a bight of the old jaw rubber left in the
    # slot after the seat came out. The lip remains entirely clear.
    for at,j in SHADOWS:
        y=TRACKS[j]
        x=tick(at)
        g.box((x,y,Z-.005),(.071,.009,.004),'gasket',.001)
        for s in SIDES:
            p=x+s*PITCH
            g.rod((p,y,Z-.008),(p,y,Z-.003),.0089,'rubber',12)
            g.rod((p,y,Z-.0032),(p,y,Z-.0026),.0049,'throat',12)
    g.finish()


def rails(kit):
    l,r=END
    g=Batch(kit,'JointInserts')
    for j,y in enumerate(TRACKS):
        rail=Batch(kit,'Extrusion'+str(j+1))
        rail.box(((r+l)*.5,y,Z-.012),(r-l,.039,.006),'rubber')
        for s in SIDES: profile(rail,j,s,l,r)
        # Where the T-slot packing ends there is a slightly lower joint insert.
        clear=list(OPEN[j])+[(x-.066,x+.066) for x,c in DOGS if j==c]
        for k in range(JOINTS_PER_RUN):
            x=tick(l+4*(k+.5)*base.FRAME_PITCH)
            g.box((x,y,Z-.006),(.052,.0101,.007),'clamp',.0007)
            g.rod((x,y,Z-.003),(x,y,Z-.0023),.0034,'edge',8)
            clear.append((x-.028,x+.028))
        x=l
        for a,b in sorted(clear+[(r,r)]):
            if a>x:rail.box(((a+x)/2,y,Z-.0052),(a-x,.0092,.0078),'gasket')
            x=max(b,x)
        rail.finish()
    g.finish()
    fittings(kit)


# ---------- Seat frame and shaped padding ---------------------------------

def rear(z):
    return .055-LEAN*z


def head_band(g,i,h):
    """Wide nape strap at the base of the headrest. Wrapped around both
    mounting posts, with a shallow dip where it gives under load."""
    z=min(.351,h-.114)
    w=z-.243
    centre=z-.50*w
    ctl=[]
    for s in SIDES:
        for j in range(6):
            q=j*pi/5
            ctl.append((.064+.0154*s*cos(q),s*(.086+.0154*sin(q)),centre+.002))
        for j in (1,2,3,4):
            t=j/5
            v=sin(pi*t)**2
            ctl.append((.064-.0154*s+.007*v,s*.086*(1-2*t),
                        centre+.002-.0038*v-.0006*sin(i+4*t)))
    web(g,ctl+ctl[:1],w,'belt',C,.0025,steps=2)
    # A folded binding runs along the upper edge of the sling. Two pairs
    # of press studs fasten its return, clear of the adjustment posts.
    ridge=[V(p)+C*(.5*w-.006) for p in ctl]
    g.tube(curve(ridge+ridge[:1],2),.0021,'selvedge',6)
    for s in SIDES:
        for off in (-1,1):
            y=s*.065
            z=centre+off*(w*.5-.015)
            g.rod((.050,y,z),(.045,y,z),.0053,'selvedge',10)
            g.rod((.048,y,z),(.044,y,z),.0039,'clamp',10)


def pedestal(g):
    """Two spreader rails. Each leg bears on a pinned jaw. The diagonal
    terminates at that jaw rather than on the upper surface of the deck."""
    for x in (.094,.486):
        g.box((x,0,Z+.006),(.054,.399,.010),'anodised',.002)
        g.box((x,0,Z+.011),(.037,.341,.007),'frame',.002)
        for off in (-.023,.023):
            g.box((x+off,0,Z+.011),(.004,.322,.004),'edge',.001)
    for s in SIDES:
        y=.176*s
        for x,pin in ((.094,.138),(.486,.457)):
            g.box((x,y,Z+.007),(.095,.061,.014),'frame',.003)
            g.box((x,y,Z+.026),(.046,.042,.025),'shoe',.0032)
            for e in SIDES:
                # Ears of the clevis and dished feet for the hold-downs.
                g.box((x,y+e*.020,Z+.029),(.031,.009,.031),'shoe',.0028)
                g.rod((x+e*.035,y,Z+.013),(x+e*.035,y,Z+.015),.0094,'steel')
                g.rod((x+e*.035,y,Z+.014),(x+e*.035,y,Z+.019),.007,'edge',6)
            a,b=V((x,y,Z+.031)),V((pin,y,-.357))
            g.rod(a,b,.0147,'frame',14)
            g.rod(a,a.lerp(b,.129),.017,'edge',12)
            g.rod(a.lerp(b,.128),a.lerp(b,.141),.0177,'anodised',12)
            g.rod(a.lerp(b,.86),b,.0164,'frame',12)
            g.rod(a.lerp(b,.855),a.lerp(b,.875),.0172,'edge',12)
            g.rod(b-B*.026,b+B*.026,.009,'clamp')
            for r,l,mat,n in ((.009,.026,'edge',10),(.005,.03,'clamp',6)):
                g.rod(a-B*l,a+B*l,r,mat,n)
        # Compression strut with a socket at each end.
        a,b=V((.475,y,Z+.033)),V((.155,y,-.36))
        g.rod(a,b,.009,'anodised',12)
        for p,q in ((a,b),(b,a)):
            g.rod(p,p.lerp(q,.106),.012,'clamp')
            g.rod(p.lerp(q,.095),p.lerp(q,.107),.0127,'edge')
        g.box((.311,y,-.36),(.458,.027,.037),'frame',.002)
        g.rod((.143,y+s*.017,-.322),(.143,y+s*.038,-.322),.023,'clamp',16)
        g.rod((.143,y+s*.036,-.322),(.143,y+s*.045,-.322),.012,'edge',8)
        g.rod((.143,y+s*.044,-.322),(.143,y+s*.047,-.322),.007,'steel',6)
    for x in (.134,.465):
        g.rod((x,-.198,-.365),(x,.198,-.365),.015,'frame')
    g.box((.322,0,-.343),(.48,.414,.012),'frame',.005)


def cheek(g,s,y):
    """Continuous radiused aluminium section. Swaged sockets locally thicken
    the cheek around the top bearing and seat pan."""
    p=V((rear(-.048)+.018,y,-.048))
    def rim(k,extent,r):
        for j in range(4):
            x=(1 if j in (0,3) else -1)*(.0235+extent-r)
            v=(1 if j<2 else -1)*(.013+extent-r)
            for l in range(4):
                t=(j+l/3)*pi*.5
                yield p+UP*k+FRONT*(x+r*cos(t))+B*(v+r*sin(t))
    g.loft([rim(h,d,.0065) for h,d in ((-.2785,-.0018),(-.276,0),
           (.276,0),(.2785,-.002))],'cheek',True)
    for z,b in ((-.286,.021),(.202,.015)):
        h=(z-p.z)/UP.z
        g.loft([rim(h+u,d,.0078) for u,d in
                ((-b,-.0002),(-b+.002,.0023),(b-.002,.0023),(b,-.0002))],
               'frame' if z<0 else 'clamp',True,False)
        g.loft([rim(h-b+u,d,.0078) for u,d in
                ((.0017,.00225),(.0026,.0028),(.0041,.0028),(.005,.00225))],
               'anodised',True,False)
        pin=p+h*UP
        q=pin-FRONT*.0253
        g.rod(q,q-.0026*FRONT,.0063,'anodised',12)
        g.rod(q-.0023*FRONT,q-.0035*FRONT,.0033,'clamp',8)
    # Thrust washer and lock nut at the high roller.
    shaft=V((.044,.207*s,.234))
    g.rod(shaft,shaft+B*.004*s,.013,'clamp',16)
    g.rod(shaft+.003*s*B,shaft+B*.0053*s,.010,'anodised',16)
    g.rod(shaft+.0052*s*B,shaft+B*.007*s,.0069,'edge',6)


def seat_end(g,row,outer):
    """Rolled-under seat side. The old cushion bulges between two seams
    and pulls into short diagonal pleats in front of the belt."""
    base=V((.335,-.215,-.290))
    rng=Random(SEED+322)
    folds=[(x,rng.uniform(-.42,.41),rng.uniform(.007,.015))
           for x in (.168,.201,.228,.293,.335,.376,.439,.482,.519)]
    last=outer
    for scale in (.964,.89,.785,.68,.55,.41,.26,.13):
        rim=[]
        for q in row:
            p=base.lerp(V(q),scale)
            fall=exp(-((p.z+.266)/.037)**2)
            t=0
            for x,k,w in folds:
                u=(p.x-x-k*(p.z+.29))/w
                t+=.0047*(exp(-u*u)-.56*exp(-((u-1.22)/1.32)**2))
            p.y+=min(1,(1-scale)*9)*(.002*exp(-((scale-.9)/.073)**2)+fall*t
                 -.0035*(1-scale*scale)+.00115*sin(57*p.x-42*p.z))
            rim.append(p)
        inside=g.ring(rim)
        g.join(inside,last,'heel',True)
        if scale==.89:
            # Round cord with constant gauge, including at the narrow ends.
            g.tube(rim+rim[:1],.00188,'crease',6)
        last=inside
    g.face(last[::-1],'heel',True)


def frame(g,i):
    # Stamped back pan and the two side cheeks. The roller lets out both straps.
    g.box((rear(-.055),0,-.055),(.015,.373,.554),'shell',.006,FRONT,B)
    for s in SIDES:
        y=s*.194
        if i==2:cheek(g,s,y)
        else:g.box((rear(-.048)+.018,y,-.048),(.047,.026,.557),'frame',.008,FRONT,B)
        for z in (-.291,-.15,.143,.205):
            x=rear(z)+.016
            g.rod((x,y,z),(x,y+s*.015,z),.007,'edge')
            g.rod((x,y+s*.015,z),(x,y+s*.016,z),.0032,'dark',6)
    g.rod((.044,-.201,.234),(.044,.201,.234),.0128,'edge',16)
    for s in SIDES:
        g.rod((.044,.19*s,.234),(.044,.209*s,.234),.0156,'frame',12)
        g.rod((.044,.208*s,.234),(.044,.212*s,.234),.0065,'alloy',6)
    shoulder_bar(g)


def power(v,t):
    return math.copysign(abs(v)**t,v)


def pad(kit,i,back):
    """Sweep a foam cross section across the seat. Roll under at the selvage,
    take a set under load, soften the one corner usually caught by a thigh."""
    kind='BackPad' if back else 'PanPad'
    g=Batch(kit,kind+str(i+1),(*base.SEATS[i],0))
    n=(48 if not back else 40) if i==2 else (32 if i==1 else 36)
    def section(v):
        y=v*(.192 if back else .215)
        roll=1-sqrt(max(0,1-(max(0,abs(v)-.86)/.14)**2))
        a=(.267 if back else .054)-roll*.020
        b=(.049 if back else .234)-roll*.023
        pts=[]
        for k in range(n):
            q=tau*k/n
            t=power(cos(q),.48 if back else .65)
            u=power(sin(q),.65 if back else .46)
            # Compression where the two side seams were sewn. Keep long
            # stretches quiet, concentrate short ripples towards the piping.
            dart=.0019*exp(-((abs(v)-.93)/.032)**2)
            phase=15*q+11*v+2.17*i
            rumple=(.00182*sin(phase)+.00065*cos(22*q-9*v))*abs(v)**5
            if back:
                z=-.025+t*(a-dart)
                x=.113-LEAN*z+u*(b-dart)
                x-=.012*exp(-((z-.067)/.16)**2-((v+.04)/.57)**2)*max(u,0)
                x+=.009*exp(-((z+.112)/.09)**2)*max(u,0)
                x+=max(u,0)*(rumple-.0025*exp(-((z-.164)/.016)**2))
                z+=.0023*t**8*sin(4*v+i)+.001*sin(12*v)*t
            else:
                x=.335+u*(b-dart)
                z=-.29+(a-dart)*t+.019*(x-.35)
                thigh=exp(-((u-.87)/.25)**2-((v-(-.78,.76,-.67)[i])/.35)**2)
                z-=max(t,0)*((.023 if i==2 else .018)*exp(-((u+.23)/.66)**2-((v-.03)/.6)**2)
                            +.018*thigh)
                z+=max(t,0)*(rumple+.002*sin(33*u+13*v+.7)*thigh)
                x+=u**7*(.0027*sin(6*v+i)-.007*thigh+.0011*sin(18*v))
                z-=.0021*exp(-((u-.80)/.046)**2)*max(0,t)
            pts.append((x,y,z))
        return pts
    nx=(17 if not back else 14) if i==2 else (12 if i==1 else 14)
    vs=[-1,-.992,-.974,-.952,-.93,-.90]+[k/nx for k in range(2-nx,nx-1)]
    vs+= [.90,.93,.952,.974,.992,1]
    rows=[section(v) for v in vs]
    ii=[g.ring(row) for row in rows]
    if i==2 and not back:seat_end(g,rows[0],ii[0])
    else:g.face(ii[0][::-1],'shell')
    for k,(lo,hi) in enumerate(zip(ii,ii[1:])):
        cover='spare' if i==0 else 'pad'
        g.join(lo,hi,'shell' if abs((vs[k]+vs[k+1])*.5)>.93 else cover,True)
    g.face(ii[-1],'shell')
    # Welts return around both contours, following the sag.
    for v in (-.93,.93):
        loop=rows[vs.index(v)]
        g.tube(loop+[loop[0]],.00185,'piping',6)
    for k in ((7,17) if back else (5,43)):
        g.tube([r[round(k*n/48)] for r in rows[4:-4]],.00162,'piping',6)
    g.finish()
    if not back:return BVHTree.FromPolygons(g.v,g.f)


# ---------- Soft trim -------------------------------------------------------

def web(g,controls,w,mat='belt',across=B,gauge=.0028,steps=3,twist=None):
    """Ribbon along a gravity-shaped centre line, with rolled edges."""
    points=list(curve(controls,steps))
    rows=[]
    if w>.039:
        # Contrasting bound edges woven into the tape. Keep actual thickness
        # at the free end. Stagger the thicker ribs slightly from the edge.
        b=w/2
        h=gauge/2
        cross=[(-b+.00245,-h),(b-.00245,-h),(b-.0006,-h-.00023),
               (b,-h+.00079),(b,h-.00079),(b-.0006,h+.00023)]
        cross+= [(-x,-y) for x,y in cross]
        sel={'belt':'selvedge','lapweb':'lapedge'}.get(mat,'gasket')
        mat=([mat,sel,sel,sel,sel,sel])*2
    else: cross=rectangle(w*.5,gauge*.5,.00069)
    frames=list(axes(points,across,twist))
    for p,u,v in frames:
        rows.append([p+u*x+v*y for x,y in cross])
    g.loft(rows,mat,True)
    return frames


def bartack(g,frame,half_width,thread):
    """Cross seam on the outer face of 2.8 mm webbing."""
    p,u,v=frame
    mid=p+.00145*v
    g.rod(mid-u*half_width,mid+u*half_width,.00079,thread,6)


def pocket(g,i):
    """The vinyl map pocket on the forward side. Gathered on elastic at
    the mouth. Secondary folds fork away from the gathers, die out at the foot.
    u runs from left to right, v from the bottom binding up to the elastic."""
    width=.169
    wphase=(2.9,.8,1.68)[i]
    def pt(u,v):
        arch=1-u*u
        # Slack collecting towards one corner. Leave a broad stretched
        # section between the folds instead of carrying each pleat down.
        a=u*24+1.76*sin(6*u+wphase)+.56*sin(u*14+3*v)+wphase+2*v
        a+=1.23*sin(3.75*u-2.6*v+1.61*i)+1.52*(1-v)**2*sin(6*u+3*v)
        slack=.25+.75*(.5+.5*cos(7.35*u+wphase+.7))
        # The seam is fixed almost straight along the base. The elastic has
        # pulled out a little above the repair and the mouth hangs unevenly.
        pull=(.027,.029,.041)[i]
        sag=arch*(pull+.033*u+.006*sin(5*u+wphase))
        sag+=arch*(.005*sin(10*u+1.28*i)+.0028*cos(13*u-1.43*i))
        z=.073-.306*(1-v)-.011*arch*(1-v)-v*sag+.004*u*sin(wphase)
        z+=.0018*sin(5*u+1.4*i)+.0011*cos(a*2.1)*v**8
        y=u*(width-.017*abs(u)**9*(1-v)**24) + .006*arch*sin(v*3.3+wphase)
        belly=(1-abs(u)**18)*(1-exp(-v*41))
        gather=slack*(sin(a)*.005+.0017*sin(2.1*a+u*2))*v**6
        fall=.0037*sin(.48*a+2.1*v+wphase)+.0025*sin(a*.86+u*3.14+6*v)
        fall*=(.27+.85*v*v)*(.32+.68*slack)
        # A few tension folds fan down from the top corners. The narrow
        # valley catches a grazing reflection only near the point of pull.
        def dart(dist,along,w):
            return exp(-along*along)*(.56*exp(-((dist-.086)/(w*1.48))**2)
                                      -exp(-(dist/w)**2))
        fall+=.0105*dart(u+.82*v*v+.075-.03*sin(6*v), (v-.80)/.29, .074)
        fall+=.010*dart(u-.09-.6*v*v, (v-.71)/.32, .063)
        fall+=.007*dart(u-.48+.15*v-.39*v*v, (v-.69)/.27, .109)
        fall+=.010*dart(v-.53-.24*u-.19*u*u,(u-.48)/.39,.034)
        fall+=.009*dart(v-.19+.12*u-.19*u*u,(u+.55)/.44,.039)
        fall+=.010*dart(v-.117-.092*u-.11*u*u,(u-.16)/.48,.037)
        fall+=.007*dart(v-.098+.08*u-.15*u*u,(u+.68)/.28,.030)
        if i==REPAIR:
            # The broad diagonal from a loaded corner, two short fans
            # at the hem and the much straighter outline of the paper.
            fall+=.005*sin(56*v+u*18)*exp(-((u+.8)/.24)**2-((v-.82)/.19)**2)
            fall+=.013*dart(v-.44+.18*u-.057*u*u,(u+.58)/.43,.035)
            fall+=.009*dart(v-.31+.22*u-.21*u*u,(u-.73)/.34,.031)
            fall+=.007*dart(v-.208-.08*u-.16*u*u,(u+.65)/.34,.031)
            fall+=.005*dart(v-.114+.01*u-.049*u*u,(u+.31)/.40,.033)
            fall+=.004*dart(u-.48+.24*(v-.8),(v-.78)/.25,.035)
            # Flat paper presses against the centre, stretching the front
            # between gathers. A raised ridge just below the pen cap.
            stack=exp(-((u-.17)/.42)**6-((v-.725)/.29)**6)
            fall=fall*(1-.69*stack)+.0083*stack
            # The bottom corner of the folded sheets pulls the soft vinyl
            # taut. A diagonal follows the load down to the side stitching.
            fall+=.0059*dart(u-.68+.18*(v-.38),(v-.57)/.25,.049)
            fall+=.009*dart(v-.45-.13*u-.035*u*u,(u-.41)/.36,.027)
            fall+=.006*dart(v-.14-.34*(u-.34)**2,(u-.44)/.43,.032)
            fall+=.0072*dart(v-.23+.40*(u+.22),(u+.43)/.36,.036)
            fall+=.006*exp(-((u+.263+.16*(v-.93))/.057)**2-((v-.844)/.21)**6)
        # A welt, below that the line drawn tight by the elastic.
        inset=.013+.005*sin(v*pi)+.003*arch+.005*exp(-((v-.24)/.19)**2)
        inset+=.006*exp(-((u-.33)/.39)**2-((v-.96)/.29)**2)
        inset+=.003*exp(-((v-.982)/.017)**2)-.006*exp(-((v-.94)/.020)**2)
        inset+=gather+fall*(.53+.47*sin(pi*v))+.0023*sin(61*v+40*u)*u**10
        if i==REPAIR:
            inset+=.0054*exp(-((v-.20)/.15)**2-((u+.31)/.65)**2)
            inset-=.0035*exp(-((v-.058)/.021)**2)
            inset+=.0027*exp(-((v-.037)/.016)**2)
        return V((rear(z)-.0089-inset*belly,y,z))
    n=(44,34,96)[i]
    vs=[0,.012,.03,.075,.14,.23,.33,.42,.53,.62,.71,.78,
        .83,.87,.90,.923,.939,.95,.966,.982,1]
    if i==REPAIR:
        vs=sorted(vs+[.056,.101,.121,.163,.18,.21,.254,.28,.301,.355,.38,.402,
                      .45,.48,.503,.555,.58,.645,.67,.688,.73,.75,.81,.85])
    rows=[[pt(2*j/n-1,v) for j in range(n+1)] for v in vs]
    ids=[g.ring(row) for row in rows]
    # Outer side of the pocket faces -X.
    for v,lo,hi in zip(vs,ids,ids[1:]):
        key='rim' if v>=.966 else 'piping' if .923<=v<.939 else 'pocket'
        g.join(hi,lo,key,True,False)
    top=rows[-1]
    fold=g.ring(p+V((.004,0,-.0005)) for p in top)
    g.join(fold,ids[-1],'piping',True,False)
    g.join(g.ring(p+V((.0047,0,0)) for p in rows[vs.index(.939)]),
           fold,'piping',True,False)
    # The piping is also the sewn edge against the pressed plate.
    hem=[r[0] for r in rows[::-1]]+rows[0][1:]+[r[-1] for r in rows[1:]]
    g.tube(hem,.0026,'piping',5)
    g.tube([p-A*.0005 for p in rows[-5]],.00094,'selvedge',5)
    for y in (-width,width):
        for z in (.075,-.204):
            x=rear(z)-.007
            g.rod((x,y,z),(x-.004,y,z),.0058,'clamp')
            g.rod((x-.003,y,z),(x-.005,y,z),.002,'edge',8)
    if i==REPAIR:
        # A tear at the grab corner has been taped and stitched. Sample the
        # folded vinyl itself for the patch, including the compressed edge,
        # so that the tape stays in contact across the valleys in the cloth.
        surface=BVHTree.FromPolygons(g.v,g.f)
        def patchpoint(t,q):
            u=-.943+.420*t+.012*q+.003*sin(7*q+2*t)
            v=.744+.062*t+.005*sin(t*4.75)
            v+=q*(.098+.004*sin(19*t)-.011*abs(2*t-1)**8)
            p=pt(u,v)
            hit=surface.ray_cast((-.01,p.y,p.z),A)[0]
            return hit if hit is not None else p
        sections=[]
        for j in range(19):
            t=j/18
            row=[patchpoint(t,q)-A*(.00248+.00023*cos(16*q+3*t))
                 for q in (-1,-.91,-.7,-.4,-.2,0,.24,.45,.69,.91,1)]
            sections.append(row+[p+A*.0035 for p in row[::-1]])
        g.loft(sections,['lip']+['tape']*8+['lip']*13,True)
        # Slanted, slightly irregular hand stitching at the pulled edge.
        # A second pair of tacks arrests the other end of the cut.
        for k in range(12):
            t=.068+.004*sin(k*1.6) if k<9 else .89
            s=-.74+.19*k+.022*cos(5.01*k) if k<9 else (k-10)*.22
            p=patchpoint(t-.045+.005*cos(k*2),s-.032+.015*sin(k*4))
            q=patchpoint(t+.037+.008*sin(k*3.05),s+.027)
            g.tube([p-A*.0007,p.lerp(q,.4)-A*.00311,q-A*.0012],.00087,'selvedge',5)
        # A turned seam running just inside the bound edge. Interrupted at
        # the mended corner where the cotton has been pulled out.
        seam=[pt(-.95,v) for v in vs[-13:2:-2]]
        seam+=[pt(j/20,.039) for j in range(-19,20)]
        seam+=[pt(.95,v) for v in vs[4:-4:2]]
        g.tube([p-A*.0011 for p in seam],.00138,'rim',5)
        paperwork(g)
        clip_pen(g,pt)


def clip_pen(g,pt):
    """Capped pen beside the carbon. The sprung clip bears on the elastic.
    The top clears the spindle, everything else stays in the pocket."""
    # Set each clip height from the actual gathered lip.
    top=pt(-.275,1.)
    p=V((rear(.078)-.016,top.y-.007,.078))
    d=V((.086,.17,-1)).normalized()
    def at(t):
        return p+t*d
    g.rod(at(.001),at(.109),.0052,'bakelite',12)
    for b,e,r,mat in ((.000,.003,.0055,'brassed'),(.003,.028,.006,'bakelite'),
                      (.028,.032,.00615,'brassed'),(.032,.036,.0059,'bakelite')):
        g.rod(at(b),at(e),r,mat,12)
    # A narrow domed metal tongue curls under the lip. Bed its lower
    # end in the pleat so that it reads as sprung, not hanging in the air.
    bow=pt(-.265,.964)
    lip=pt(-.259,.92)
    contact=pt(-.248,.846)
    web(g,[p-.002*A+.002*d,p-.009*A+.003*d,
        V((min(top.x,bow.x)-.004,p.y+.001,p.z-.008)),
        top-.0045*A, bow-.004*A, lip-.0065*A,pt(-.253,.873)-.004*A,contact-.001*A],
        .0057,'brassed',B,.0022,steps=2)
    g.rod(contact-.002*A,contact+.0006*A,.003,'brassed',8)


def paperwork(g):
    """Edges of folded notes tucked into the back pocket. The darker second
    layer is the copy paper. Only a corner has worked above the elastic."""
    for layer,key in enumerate(('leaf','carbon','copy')):
        rows=[]
        for j in range(20):
            t=j/19
            y=-.022+t*.132-.0053*layer
            # The original has slipped to the left, the carbon sits skew
            # and the folded outer copy has a broken dog-ear at one corner.
            y+=(.014,.005,0)[layer]
            edge=(.048+.033*t,.037+.037*t,.056-.007*t)[layer]
            edge+=.00115*cos(t*5+layer*.7)
            if layer==2:
                edge-=.012*max(0.,1-t/.15)
                edge-=.003*max(0.,(t-.84)/.16)
            edge-=max(0,t-(.92,.89,.86)[layer])*(.184,.082,.115)[layer]
            edge-=max(0,.12-t)*.071
            edge-=(.0021 if layer<2 else .0006)*exp(-((t-.46)/.066)**2)
            row=[]
            for v in (0,.50,.78,.92,1):
                z=-.057+v*(edge+.057)
                b=y+.003*(1-v)
                u=(b+.022)/.132
                a=(z+.057)/.12
                curl=.0023*sin(7*u+1.1*a)-.0017*sin(15*u+a*2)
                crease=.002*exp(-((u-.46-.06*(1-a))/.075)**2)
                # The lower fold bears against the back pan.
                x=rear(z)-.0119-.00091*layer+(curl+crease)*a*.68
                x-=.004*max(0.,a-.65)*layer
                x-=.0015*max(0.,a-.34)*layer
                if layer==2:
                    x-=.0046*a*a*exp(-((t-.12)/.22)**2)
                    x+=.001*exp(-((t-.49)/.063)**2)*a
                row.append(V((x,b,z)))
            rows.append(row[::-1]+[p-.00028*A for p in row])
        g.loft(rows,key,True)
        if key=='copy':
            # Pair of faded rules on the front leaf. Use the existing
            # control edges of the fold so the ink lies against the sheet.
            for band,dz in ((.006,.0021),(.010,.00085)):
                line=[]
                for r in rows[2:-2]:
                    top,below=r[-1],r[-2]
                    u=top.lerp(below,band/(top.z-below.z))-.00009*A
                    l=top.lerp(below,(band+dz)/(top.z-below.z))-.00009*A
                    line.append([u,l,l+.00022*A,u+.00022*A])
                g.loft(line,'ruling',True)


def trim(g):
    # The seated side is padded. On this side a return in vinyl hides the raw
    # edge of the well. A few countersunk rivets, bright only at the tilting rim.
    for s in SIDES:
        y=.186*s
        x=lambda z: rear(z)-.0075
        g.tube(curve([(x(z),y+(0 if z<.207 else -.003*s),z)
                      for z in (-.31,-.17,.166,.202,.211,.219)],2),.0043,'piping')
        g.box((rear(-.050)-.008,y*.958,-.050),(.004,.013,.53),'piping',.0015,FRONT,B)
        for z in (-.296,.112,.194):
            centre=V((x(z),y*.964,z))
            g.rod(centre,centre-FRONT*.005,.0052,'clamp')
            g.rod(centre-FRONT*.0045,centre-FRONT*.0054,.0028,'edge',8)
        # Shoulders of the stamped pan curling round the roller bearings.
        g.rod((.049,.193*s,.193),(.044,.193*s,.235),.0123,'frame')
    g.tube([(.023,-.179,.209),(.025,-.154,.216),(.025,.157,.216),
            (.023,.181,.209)],.0032,'piping')
    g.tube([(.079,-.182,-.308),(.078,-.148,-.314),(.078,.145,-.314),
            (.079,.18,-.308)],.005,'piping')


def headrest(g,i):
    """Split metal supports, short pressed tray and strapped flotation roll."""
    h=VEST_HEIGHTS[i]
    for s in SIDES:
        y=s*.086
        g.rod((.064,y,.211),(.064,y,h-.103),.0105,'edge',12)
        g.rod((.064,y,.230),(.064,y,.262),.014,'frame',14)
        g.rod((.064,y,.260),(.064,y,.266),.0142,'clamp',14)
        g.rod((.064,y,h-.126),(.064,y,h-.106),.014,'frame',12)
        g.rod((.064,y,h-.119),(.064,y,h-.113),.019,'clamp',12)
    # Pressed pan with rolled-down corners. The straps pass through the
    # two narrow keepers on the lip. A thin rubber pad under the vest.
    def outline(z,shrink):
        for j in range(4):
            x=.087+(.054-shrink)*(1 if j in (0,3) else -1)
            y=(.133-shrink)*(1 if j<2 else -1)
            for k in range(5):
                a=(4*j+k)*pi/8
                yield V((x+.019*cos(a), y+.019*sin(a),h-z))
    g.loft([list(outline(z,b)) for z,b in
            ((.113,.002),(.111,0),(.100,0),(.098,.0019))],'frame')
    g.loft([list(outline(.101,.001)),list(outline(.097,.0015))],'pad')
    for y in (-.123,.121):
        g.rod((.016,y,h-.105),(.012,y,h-.105),.0043,'edge',12)
        g.rod((.013,y,h-.105),(.0117,y,h-.105),.0022,'dark',6)
    packet(g,i,h)
    head_band(g,i,h)


def packet(g,i,h):
    """Flotation pack. The corded overlap is part of the oilcloth surface
    so the pale seam cannot pop through a crease or float off a corner."""
    ties=TIES[i]
    drift=(.056,-.048,-.078)[i]
    phase=i*3.73+.97
    n=(24,24,40)[i]
    def profile(q):
        return power(cos(q),.52),power(sin(q),.405)
    def skew(c,s):
        return drift*(.04*c+.031*s)
    def shell(y,q,over=0,welt=0):
        c,s=profile(q)
        d=min(abs(y-a-skew(c,s))-.5*b for a,b in ties)
        pinch=exp(-(max(0,d-.002)/.010)**2)
        if over:pinch=1.
        end=max(0,abs(y)-.121)/.031
        narrow=.018*(1-sqrt(max(0,1-end*end)))
        # The soft filling pushes against the top seam and seats against the
        # tray. Diagonal tucks run from the straps, opening over the crown.
        tuck=.0017*sin(y*73+2.3*c+phase)+.0011*cos(140*y+1.5*s+3*c)
        tuck+=.0013*sin(9*q+43*y+phase)*(.3+end)
        for k,(a,b) in enumerate(ties):
            u=(y-a)*(1 if k==0 else -1)
            crease=u-.031-(.024 if k else .037)*(c+.25)
            tuck-=.0068*exp(-(crease/.0058)**2-((c-.24)/.61)**2)
            tuck+=.0025*exp(-((crease-.009)/.009)**2-((c-.13)/.75)**2)
        tuck-=.004*exp(-((abs(y)-.130-.018*c)/.0063)**2)
        tuck-=.005*exp(-((y-.026*c+.005*s+.002)/.007)**2-((c-.06)/.73)**2)
        # One side has been pulled tight and the short diagonal wrinkles
        # spring out from the near end, above a flatter tucked-under face.
        tuck-=.006*exp(-((y+.111+.021*c)/.0049)**2-((c-.05)/.68)**2)
        tuck+=.0039*exp(-((y+.102+.021*c)/.006)**2-((c-.1)/.68)**2)
        tuck-=.0031*exp(-((y-.026+.018*c)/.007)**2-((c-.29)/.6)**2)
        if i==2:
            # A trapped corner and a broad wrinkle below it, both drawn
            # towards the tight band. Opposite side compressed by the tray.
            near=max(0,-s)
            d=y+.108-.039*c+.016*c*c
            tuck-=near*.0092*exp(-(d/.007)**2-((c-.05)/.65)**2)
            tuck+=near*.0042*exp(-((d+.010)/.01)**2-((c-.21)/.55)**2)
            tuck-=near*.006*exp(-((c+.43+5*(y+.08))/.111)**2-((y+.116)/.032)**2)
            # Two finger-wide tucks caught under the inner buckle.
            fold=y-.059+.023*c
            tuck-=near*.0075*exp(-(fold/.0068)**2-((c-.24)/.6)**2)
            tuck+=near*.0039*exp(-((fold-.012)/.009)**2-((c-.28)/.62)**2)
            tuck+=.0026*exp(-((y-.054+.016*c)/.013)**2)*sin(q*6)
            end_dart=y+.114+.042*c-.014*c*c
            tuck-=near*.0093*exp(-(end_dart/.0068)**2-((c-.25)/.57)**2)
            tuck+=near*.0046*exp(-((end_dart-.012)/.011)**2-((c-.33)/.53)**2)
            tuck-=.0069*exp(-((y+.017+.025*s)/.0091)**2-((c-.94)/.47)**2)
        bloat=(1-pinch)*tuck-(.0096 if i==2 else .0076)*pinch
        ripple=.0014*sin(44*y+phase)+.0017*cos(58*y-1)+.0018*s*end
        z=h-.056+(.042+bloat-narrow*.66+over)*c+ripple
        if i==2:
            # Pull the binding down a few millimetres on the unfastened end.
            z+=.0048*sin(17*y+.4)*(1-pinch)*max(0,-s)**3
            z-=.0037*exp(-((y+.086)/.021)**2)*max(0,-s)**2
            z+=.0053*exp(-((y-.052)/.028)**2)*max(0,-s)**3*(1-pinch)
            z-=.005*exp(-((y+.126)/.018)**2)*max(c,0)
        z-=.005*end*exp(-((s+.33)/.32)**2)*max(0,c)
        # Ease the last few millimetres into the turned end. Keep the end
        # contour convex so that the closing flap never folds through itself.
        edge=max(0,(abs(y)-.141)/.011)**2
        z+=edge*(h-.056+(.042-narrow*.66)*c+.0013*s-z)
        z=max(h-.0978,z)
        x=.088+(.069+bloat-narrow+over+welt)*s
        x+=.0013*cos(31*y+phase)+.0025*c-.0012*sin(3*q+23*y)
        x+=edge*(.088+(.069-narrow+welt)*s+.0025*c-x)
        return V((x,y,z))
    ys=sorted(set([.12*j/(28 if i==2 else 14)
                   for j in range(-28 if i==2 else -14,29 if i==2 else 15)]
                  +[s*k for s in SIDES for k in (.126,.134,.141,.146,.150,.152)]
                  +[a+b*t for a,b in ties for t in (-.5,.5)]))
    # Two halves of the cover close over each other below the thickest
    # part. The binding runs straight across the two folded end panels,
    # using the same vertices as the longer faces at the turned corners.
    qjoin=round(.28*n)
    top=[]
    hem=[]
    for k in range(n//2+1):
        q=tau*k/n
        if k==qjoin:
            for a,w,m in ((-.076,.0013,'vest'),(-.055,.0028,'binding'),
                          (.056,.0025,'piping'),(.078,-.0007,'vest')):
                top.append((q+a,w))
                hem.append(m)
        else:
            top.append((q,0))
            if k<n//2:hem.append('vest')
    shape=top+[(-q,w) for q,w in top[-2:0:-1]]
    finishes=hem+hem[::-1]
    rows=[[shell(y,q,welt=w) for q,w in shape] for y in ys]
    main=[g.ring(row) for row in rows]
    for a,b in zip(main,main[1:]):g.join(a,b,finishes,True)
    def close_end(s):
        rim=main[0 if s<0 else -1]
        steps=19 if i==2 else 7
        last=[rim[0]]
        for k,(q,w) in enumerate(top[1:],1):
            row=[rim[-k]]
            if k<len(hem):
                p1,p2=g.v[rim[-k]],g.v[rim[k]]
                centre=[]
                for j in range(1,steps):
                    t=j/steps
                    p=p1.lerp(p2,t)
                    r=sin(t*pi)
                    # The two ears tuck inwards under a folded flap. Tilt
                    # the centre seam very slightly down at the loose side.
                    u=(p.z-h+.063)
                    v=p.x-.086
                    fold=.006*exp(-((v-1.29*u-.013)/.0075)**2)
                    fold+=.0044*exp(-((v+.93*u+.009)/.007)**2)
                    if i==2 and s<0:
                        # The near gusset is pulled in under the lower half
                        # before the upper flap comes over it. A pleat opens
                        # into a broad soft ear next to the old binding.
                        a=v+.022-.68*u
                        b=v-.040+.94*u
                        fold+=.007*exp(-(a/.0088)**2-((u-.022)/.026)**2)
                        fold-=.0042*exp(-((a+.014)/.009)**2-((u-.019)/.024)**2)
                        fold+=.006*exp(-(b/.0078)**2-((u-.009)/.036)**2)
                        p.z-=.0042*r*exp(-((v+.016)/.023)**2)*sin(q)**3
                        p.x+=.004*r*sin(q*3+1.3)*sin(3*t)
                    p.y+=s*r**.55*sin(q)**.68*(.007+.0018*cos(q*7+3*t+phase)-fold+w)
                    p.z+=r*sin(q)**3*(.0023*sin(5*t+s)+.001*cos(9*t+phase)-.0019)
                    centre.append(p)
                row+=g.ring(centre)+[rim[k]]
            # Rows run from nose to tail across the end, top to bottom.
            if len(last)==1:
                for j in range(steps):
                    g.face((last[0],row[j],row[j+1])[::-s],'vest',True)
            elif len(row)==1:
                for j in range(steps):
                    g.face((last[j],row[0],last[j+1])[::-s],'vest',True)
            elif s<0:g.join(row,last,hem[k-1],True,False)
            else:g.join(last,row,hem[k-1],True,False)
            last=row
    for s in SIDES:close_end(s)
    for j,(centre,width) in enumerate(ties):
        def rib(q,u):
            return centre + width*u + skew(*profile(q))
        rows=[]
        # Smooth across each strap, with a slightly proud reinforced edge.
        for k in range(-qjoin,qjoin+1):
            q=tau*k/n
            row=[shell(rib(q,u),q,.0042+abs(u)*.0015) for u in (-.5,0,.5)]
            rows.append(row)
        rows.insert(0,[V((.014,p.y,h-.108)) for p in rows[0]])
        rows.insert(1,[V((.012,p.y,h-.090)) for p in rows[0]])
        rows.extend([[V((.162,p.y,h-.096)) for p in rows[-1]],
                     [V((.161,p.y,h-.109)) for p in rows[-1]],
                     [V((.139,p.y,h-.115)) for p in rows[-1]]])
        thick=[]
        for k,row in enumerate(rows):
            d=rows[min(k+1,len(rows)-1)][1]-rows[max(k-1,0)][1]
            normal=d.cross(B).normalized()
            thick.append(row+[p-.0032*normal for p in row[::-1]])
        g.loft([row[::-1] for row in thick],'band',True)
        # A doubled tail behind the friction bar with the last inch
        # curling back towards the tray. Raise one worn keeper on its edge.
        y=rows[0][1].y
        tilt=.061*sin(1.83*i+2.12*j)
        along=B*cos(tilt)+C*sin(tilt)
        up=C*cos(tilt)-B*sin(tilt)
        pin=V((.008,y,h-.096+(.0032*j if i==2 else 0)))
        m=width*.5+.004
        for dy in (-m,m):
            g.box(pin+dy*along,(.008,.005,.021),'anodised',.0019,A,along)
        g.box(pin+.001*A+.009*up,(.006,2*m,.004),'clamp',.001,A,along)
        g.box(pin-.0038*A-.007*up,(.0055,2*m,.0054),'edge',.0017,A,along)
        g.rod(pin-.003*A-m*along-.0047*up,pin-.003*A+m*along-.0047*up,
              .0017,'anodised',10)
        if i==2:
            retainer(g,j,pin,width,tilt)
            continue
        fall=(.064+.006*sin(i*3.3)) if j==0 else (.029+.003*i)
        bias=1 if j==0 else -1
        tail=web(g,[(.018,y,h-.089),(.012,y,h-.086),(.009,y,h-.09),
               (.009,y,h-.101),(.008,y+.0008*bias,h-.101-fall*.23),
               (.007,y+.002*bias,h-.101-fall*.54),
               (.010,y+.005*bias,h-.101-fall*.80),(.016,y+.008*bias,h-.101-fall)],
               width*.98,'band',steps=3,twist=lambda t:.47*bias*t**4)
        for pos in (-3,-2):
            p,u,v=tail[pos]
            bartack(g,(p,u,-v),width*.43,'thread')


def retainer(g,j,pin,width,tilt):
    """The two free lengths below the vest's friction bars. The longer one
    bears a pressed-out fold and curls back under at its doubled hem."""
    w=.5*width-.0006
    pts=[(.0097,0,.008), (.003,0,.011), (.001,0,.006),
         (.001,0,-.003), (0,0,-.011)]
    if j:
        pts.extend([(.002,.001,-.022),(.006,.004,-.038),
                    (.010,.009,-.048),(.015,.016,-.059)])
    else:
        pts.extend([(.002,-.001,-.026),(.006,-.004,-.049),(.010,-.009,-.063),
                    (.012,-.012,-.078),(.0098,-.014,-.094),(.009,-.021,-.115)])
    anchor=pin-.011*C
    batch=Batch(g.kit,'VestTail3'+('R' if j else 'L'),g.origin)
    # Work a twist into the hanging length. Where it curls back, hold
    # its width axis fixed so both selvedges take the same bend.
    def turn(t):
        start=.49 if j else .39
        u=max(0,(t-start)/(1-start))
        # The old set in the webbing is just below halfway. The free
        # end turns through the light before it rolls back on itself.
        angle=(.13 if j else -.68)*u*u*(3-2*u)
        if not j:angle+=.52*sin(pi*u)**3
        return (tilt*.7)*(1-u)+angle
    line=list(curve([pin+V(p) for p in pts],3))
    frame=list(axes(line,B,turn))
    tip=len(frame)-1
    p,u,n=frame[-1]
    d=u.cross(n)
    radius=.0076 if j else .0066
    for k in range(1,11):
        a=(1.32 if j else 2.27)*k/10.
        q=p+radius*(d*sin(a)+n*(1-cos(a)))
        frame.append((q,u,n*cos(a)-d*sin(a)))
    rows=[]
    for k,(p,u,n) in enumerate(frame):
        bow=.0015*sin(.31*k)*max(0,k/len(line)-.3)
        if not j:
            bow+=.0021*exp(-((k-tip+4)/2.4)**2)
            bow-=.0017*exp(-((k-tip+6)/1.2)**2)
        w1=w-.0019
        rows.append([p+u*x+n*y for x,y in (
            (-w,-.00075),(-w1,-.00148),(0,-.00138+bow),(w1,-.00148),
            (w,-.00075),(w,.00076),(w1,.00148),(0,.00138+bow),
            (-w1,.00148),(-w,.00076))])
    ii=[batch.ring(row) for row in rows]
    batch.face(ii[0][::-1],'lip')
    for k,(a,b) in enumerate(zip(ii,ii[1:])):
        col='lip' if k>=tip+6 else ('fold' if j or k>=tip-2 else 'band')
        # Reinforced folded edge with a darker return on the reverse.
        batch.join(a,b,['fold',col,col,'fold','lip',
                        'thread',col,col,'thread','lip'],True)
    batch.face(ii[-1],'lip')
    # Short doubled-over tip, not a hair-thin cut end.
    for k in (tip-3,tip-2):
        p,u,n=frame[k]
        batch.rod(p-u*(w-.001)-.00157*n,p+u*(w-.001)-.00157*n,.00088,'thread',6)
    p,u,n=frame[-1]
    batch.rod(p-w*u,p+w*u,.0029,'fold')
    obj=batch.finish()
    # In cruise only the light, unweighted ends give to the airflow.
    # Deflect from the friction bar, maximum near the hem. Cuff, anchor,
    # buckle and the loaded part of the tape remain fixed. Use local time.
    neutral=obj.shape_key_add(name='Rest')
    keys=obj.data.shape_keys
    keys.name=obj.name+'_Keys'
    sway=obj.shape_key_add(name='Give')
    sway.slider_min=-1
    length=.053 if j else .116
    for b,q in zip(neutral.data,sway.data):
        p=b.co-anchor
        t=min(1,max(0,-p.z/length))
        fade=t*t*(2-t)
        q.co=b.co+fade*(B*(.00335 if j else .006)+A*(.002 if j else -.0018))
        q.co.z+=fade*(p.y*.054+p.x*(.018 if j else -.016))
        # A slight torsional response about the centre of the hem.
        offset=p.y+(.013 if not j else -.012)*t
        q.co.x+=fade*offset*(.11 if j else .155)
        if not j:q.co.y-=fade*(p.x-.012*t)*.155
    for f in range(-4,224,2):
        # A short response to vibration dies away into much smaller motion.
        a=f/24
        damp=.36+.46*exp(-((a-2.0)/.72)**2)+.25*exp(-((a-5.8)/.96)**2)
        sway.value=damp*sin(tau*(1.56+.49*j)*a+.38*sin(4*a)+j*2.8)+.14*sin(a*4+2.3*j)
        sway.keyframe_insert('value',frame=f)
    keys.animation_data.action.name=obj.name+'_Drift'


# ---------- Restraints ------------------------------------------------------

def adjuster(g,p,w,d):
    """Stamped slide with two half-round shoulders and a darker locking bar."""
    w=V(w).normalized()
    d=unit(V(d),w)
    p=V(p)
    for s in SIDES:
        g.box(p+w*(s*.026),(.005,.039,.006),'clamp',.001,w,d)
        g.box(p+d*(s*.017),(.051,.005,.006),'edge',.001,w,d)
    g.rod(p-w*.026,p+w*.026,.0034,'steel',8)
    g.rod(p-w*.030,p+w*.030,.0021,'edge',8)


def tongue(g,p,d):
    """Stamped tongue. Hole in the nose accepts the radial latch. p marks
    the webbing bar, d is its pointing direction along the cushion."""
    w=C.cross(d).normalized()
    n=d.cross(w).normalized()
    def at(x,y):return p+x*d+y*w
    g.box(p,(.007,.048,.005),'edge',.0015,d,w)
    for s in SIDES:
        g.box(at(.008,.024*s),(.023,.004,.005),'edge',.001,d,w)
        g.box(at(.032,.010*s),(.022,.007,.004),'edge',.001,d,w)
    g.box(at(.019,0),(.010,.049,.005),'edge',.0015,d,w)
    g.box(at(.044,0),(.007,.025,.004),'edge',.0014,d,w)
    # Doubled sewn-in end, a little proud of the steel crosspiece.
    g.box(p+n*.0022-d*.009,(.028,.043,.0038),'selvedge',.001,d,w)
    for u in (-.015,-.019):
        g.rod(at(u,-.018)+n*.004,at(u,.018)+n*.004,.00056,'thread',5)


def release(g,p,d):
    """Rotary lap lock on the port belt, claw hanging free."""
    w=C.cross(d).normalized()
    n=d.cross(w).normalized()
    for r,h,z,mat in ((.031,0,.004,'rubber'),(.033,.003,.012,'edge'),
                      (.030,.012,.016,'clamp'),(.025,.016,.020,'shell'),
                      (.009,.019,.021,'steel')):
        g.rod(p+n*h,p+n*z,r,mat,24)
    for j in (-1,0,1):
        a=j*pi/2
        g.box(p+(d*cos(a)+w*sin(a))*.031+C*.008,(.005,.022,.005),
              'dark',.0008,d*cos(a)+w*sin(a),w*cos(a)-d*sin(a))
    g.box(p+n*.023,(.014,.050,.008),'release',.003,d,w)
    for a in (-.016,.016):
        g.rod(p+w*a+n*.026,p+w*a+n*.028,.0022,'edge',8)
    for s in SIDES:
        g.box(p+w*.024*s-d*.029+n*.007,(.021,.005,.006),'edge',.001,d,w)
    g.rod(p-d*.039-w*.025+n*.007,p-d*.039+w*.025+n*.007,.003,'alloy')


def bottom(tree,x,y,extra=0):
    # Evaluate the actual compressed pad surface, including welts. Used for
    # setting down loose hardware, never evaluated during animation.
    pt=tree.ray_cast((x,y,0),(0,0,-1))[0]
    return V((x,y,(pt.z if pt is not None else -.257)+extra))


def tangent(tree,p,d):
    return (bottom(tree,p.x+d.x*.018,p.y+d.y*.018)-
            bottom(tree,p.x-d.x*.010,p.y-d.y*.010)).normalized()


def shoulder_pin():
    return V((rear(BAR_Z)-.009,0,BAR_Z))-.017*FRONT+.002*UP


def shoulder_bar(g):
    """Load-bearing spindle just clear of the pan, above the elastic pocket."""
    p=V((rear(BAR_Z)-.009,0,BAR_Z))
    pin=shoulder_pin()
    g.rod(pin-.159*B,pin+.159*B,.005,'edge',14)
    for s in SIDES:
        q=p+s*.146*B
        g.box(q,(.005,.024,.035),'frame',.0022,FRONT,B)
        g.box(q-.010*FRONT+.002*UP,(.024,.0054,.016),'track',.0024,FRONT,B)
        g.rod(pin+s*.14*B,pin+s*.155*B,.0071,'clamp',10)
        g.rod(pin+s*.154*B,pin+s*.158*B,.0058,'edge',8)
        for h in (-.011,.012):
            a=q+h*UP
            g.rod(a,a-.005*FRONT,.0037,'edge',8)
    g.rod(pin-.058*B,pin+.036*B,.0066,'clamp',12)


def shoulder_anchor(i,s):
    """Return the webbing around the bar. The short end lies flat behind
    the loaded part. Give the slacker belt a slightly looser turn."""
    y=(.070 if s>0 else -.112)+.004*sin(i+2*s)
    pin=shoulder_pin()+y*B
    draw=.003 if s<0 else .022
    ret=pin+(-.001 if s<0 else -.009)*A+.057*C+s*draw*B
    mid=pin+(-.004 if s<0 else -.0073)*A+.031*C+s*draw*.26*B
    return [ret+.0036*A,mid+.0034*A,pin+.003*A+.014*C,
            pin+.0067*A,pin+.0046*A-.0048*C,pin-.0067*C,
            pin-.0047*A-.0046*C,pin-.0066*A,mid,ret]


def shoulder(g,i,s,tree):
    hue='new' if (i,s)==GREY else 'belt'
    y=s*(.135+.003*sin(i*2+s))
    z=(.101,.037,.048)[i]+.031*sin(4.02*i+s)
    e=y+.011*sin(5*i+1.5*s)
    # The two loose tongues askew on the forward seat.
    x=((.285,.326),(.294,.301),(.309,.275))[i][s>0]
    b=((-.044,.089),(-.075,.079),(-.082,.063))[i][s>0]
    yaw=((.44,-.28),(.08,-.05),(.07,-.11))[i][s>0]
    p=bottom(tree,x,b,.0029)
    d=tangent(tree,p,V((cos(yaw),sin(yaw),0)))
    tongue(g,p,d)
    h=V((.170-.12*z,e,z))
    # Roller, leading edge, adjuster, lumbar bolster. Webbing hangs just
    # clear of the foam until it folds where the weighted tongue has fallen.
    u=V((.113,0,-1)).normalized()
    points=shoulder_anchor(i,s)+[
            (.010 if s>0 else .016,s*(.116 if s>0 else .124),.18),
            (.012 if s>0 else .015,y,.207),(.021,y,.223),(.029,y,.232),
            (.0325,y,.244),(.045,y,.249),(.082,y,.246),
            (.121,y,.225),(.144,y,.18),
            h-u*.024-A*.003,h-u*.011,h+A*.004,h+u*.012,h+u*.026-A*.003,
            (.182+.005*i,e*.85+b*.15,-.083),(.193,b*.41+e*.59,-.153),
            (.216,b*.62+e*.38,-.205),p-.044*d+C*.012,p-.017*d+C*.002,p]
    substeps=4 if i==2 else 3
    # The loose return bows towards the nose. Turn the cloth a few degrees
    # there, leaving the doubled section and the part on the roller flat.
    def twist(t):
        lead=(.23 if s>0 else -.14)*exp(-((t-.362)/.043)**2)
        if (i,s)==GREY:lead-=.26*exp(-((t-.334)/.037)**2)
        return lead+s*.095*sin(max(t-.35,0)*pi*4)**3
    frames=web(g,points,.045,hue,steps=substeps,twist=twist)
    # Three staggered rows through the last section of the doubled loop.
    for k in (substeps*8,substeps*8+1,substeps*9-1):
        bartack(g,frames[k],.018,'thread')
    if (i,s)==GREY:
        # A snug slipped keeper, slightly skewed. Reinforcement at the bar
        # is the old olive even on the replacement harness.
        rows=[]
        for k in (28,29,30,31,32):
            p,w,n=frames[k]
            row=[p+w*x+n*y+UP*(.10*x) for x,y in rectangle(.0247,.0047,.0025)]
            rows.append([q-n*.0016 for q in row])
        g.loft(rows,'cuff',True)
        # Cross stitching in the doubled grey web, between cuff and roller.
        for a,b in ((-.016,.016),(.016,-.016)):
            seam=[]
            for k in range(33,41):
                p,w,n=frames[k]
                seam.append(p+w*(a+(b-a)*(k-33)/7)+n*.0015)
            g.tube(seam,.00095,'cuff',5)
        for k in (29,31):
            p,w,n=frames[k]
            g.rod(p-.021*w+.0032*n-.0021*UP,p+.021*w+.0032*n+.0021*UP,
                  .00091,'thread',6)
    adjuster(g,h,B,u)


def folded_end(g,i,s,p,d):
    """Loose lap adjuster tails. One was wound back around two fingers."""
    w=C.cross(d).normalized()
    b=V((d.x,d.y,0)).normalized()
    def q(t,x,z):return p+x*w+t*b+z*C
    if (i,s)==ROLLED:
        ctl=[q(0,0,0),q(-.018,.001,.007),q(-.024,.003,.016)]
        for j in range(21):
            a=pi*.93-j*.48
            r=.019-j*.000405
            ctl.append(q(-.004+r*cos(a),.004,.018+r*sin(a)))
        # The light undyed edge of this lap belt shows on the roll.
        web(g,ctl,.041,'lapweb',w,.0032,2)
    else:
        t=.037+.012*cos(s*1.46+i*4)
        k=.006*s*sin(s*2+i*3)
        ctl=[q(.0,0,.0),q(.018,0,.006),q(.025,k*.3,.014),
             q(.021,k,.022), q(.007,k,.022),q(-.017,k*1.21,.014),
             q(-t,k,.011),q(-t-.014,k*.61,.009)]
        web(g,ctl,.042,'belt',w,.0028,3,twist=lambda x:.084*sin(2*pi*x))
        r=ctl[-1]+b*.005
        g.rod(r-w*.018,r+w*.018,.0017,'selvedge',6)


def lap(g,i,s,tree):
    e=.427+.017*sin(i*1.73+s*.5)
    lock=s<0
    if lock:
        p=bottom(tree,e,-.042,.0007)
        d=tangent(tree,p,V((.22,.976,0)))
        release(g,p,d)
        end=p-d*.039+C*.007
    else:
        p=bottom(tree,e+.027,.070,.0027)
        d=tangent(tree,p,V((.202,-.979,0)))
        tongue(g,p,d)
        end=p
    # Short turn up from the swivel and across the sitting cushion.
    slide=bottom(tree,e-.050,.141*s,.006)
    axis=(end-slide).normalized()
    w=C.cross(axis).normalized()
    ctl=[(.143,.216*s,-.322),(.187,.218*s,-.298),(.238,.218*s,-.26),
         (.258,.208*s,-.239),(.289,.191*s,-.232),
         slide-axis*.039+C*.006,slide-axis*.023,slide-axis*.012,
         slide+.004*C,slide+axis*.011,slide+axis*.023,(slide+end)*.5+C*.001,end]
    def direction(t,d):
        f=max(0,min(1,(t-.29)*4.80))
        return A.lerp(s*C.cross(d),f)
    folded=(i,s)==ROLLED
    length=web(g,ctl,.043,'lapweb' if folded else 'belt',direction,steps=4 if i==2 else 3)
    if folded:
        # Two pairs of transverse reinforcing seams near the load point.
        for k in (5,6,9,10):
            p,u,n=length[k]
            bartack(g,(p,u,n if n.y<0 else -n),.019,'lapedge')
    adjuster(g,slide,w,axis)
    folded_end(g,i,s,slide+C*.004,axis)


def harness(kit,i,tree):
    for s in SIDES:
        g=Batch(kit,'Shoulder'+str(i+1)+('L' if s<0 else 'R'),(*base.SEATS[i],0))
        shoulder(g,i,s,tree)
        g.finish()
        g=Batch(kit,'Lap'+str(i+1)+('L' if s<0 else 'R'),(*base.SEATS[i],0))
        lap(g,i,s,tree)
        g.finish()


def seats(kit):
    for i,(x,y) in enumerate(base.SEATS):
        for name,fn,args in (('Pedestal',pedestal,()),('Pan',frame,(i,)),
                             ('Trim',trim,()),('MapPocket',pocket,(i,)),
                             ('Head',headrest,(i,))):
            g=Batch(kit,name+str(i+1),(x,y,0))
            fn(g,*args)
            g.finish()
        pad(kit,i,True)
        pan=pad(kit,i,False)
        harness(kit,i,pan)


def build():
    col=bpy.data.collections.new('TRACKS')
    bpy.context.scene.collection.children.link(col)
    kit=(col,palette())
    deck(kit)
    rails(kit)
    seats(kit)
