"""J, S1 • A chip lifting through the last coat of apron paint.
All drawing is in millimetres, (x, y) = (t, d) in base.stripe. +y points
towards the jet. Stock.finish places each mesh on the survey once.
LIP and HINGE move together. The same outline cuts the
opening below. Use LIP_MIX to turn up the free edge without moving focus.
WEAR_MAP controls the photographed wear mask.
"""
from math import cos, sin, pi, hypot, atan2
from random import Random

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from mathutils.noise import noise

import base
import shared


SEED = 376071
RUN = tuple(t * 1000 for t in base.MACRO_RUN)
HALF = base.STRIPE_WIDTH * 500
Z = base.PAINT_Z * 1000
CX, CY = (round(d * 1000, 7) for d in base.stripe_td(*base.FLAKE[:2]))
CREST = base.FLAKE[2] * 1000
COATS = (.235, .455, Z)
LIP_POWER = 11.7
LIP_MIX = .442
LIP_SWEEP = .0027
WEAR_MAP = 'painted_concrete'
WEAR_ORIGIN = (.518, .835, 0.)
WEAR_SCALE = 3.52
SPRAY_DROPS = 15

# The schedules are also the counts. x, y and radii in mm.
# Larger losses are asymmetric little clusters, usually along the near side.
NIBBLES = (
    (-349, 22, 8), (-162, 29, 6), (-108, 15, 11), (-83, 6, 4),
    (-59, 8, 2.3), (10, 22, 8.2), (164, 11, 5), (352, 32, 9),
)
# Eroded shelves below the lift. Each outline records
# penetration into the top coat, measured in from the camera-side edge.
SHELVES = (
    ((-78,-1),(-77,1.9),(-72,2.2),(-71,4.6),(-69.3,4.7),(-68,3.1),
     (-65,2.3),(-64.6,3.4),(-60.3,3.7),(-57.5,5.3),(-56.8,3.6),
     (-55.1,3.9),(-52.5,3.1),(-49,2.4),(-48,-1)),
    ((-43,-1),(-42,1.3),(-40.5,1.1),(-40.2,4),(-39,2.1),
     (-37.2,2.65),(-36,1.7),(-35,2.),(-33,-1)),
    ((-29.6,-1),(-27,1.9),(-23,3.9),(-21.9,6.8),(-16.7,7.9),
     (-16.45,6.5),(-14.1,7.45),(-10.5,5.14),(-9.6,5.7),(-7.4,4.5),
     (-6.9,2.84),(-1.4,2.8),(1,-1)),
)
# Local through-losses. Small pockets of the lower coats survive at
# different depths. A few crumbs of the first wash remain on the slab.
POCKETS = (
    (-121,-44,3.8,2.4),(-119,-46,2.9,1.4),(-113,-45,1.7,2.3),
    (-82,-49,2.8,1.4),(-77,-50,1.5,2.1),(-66,-49,3.6,2.9),
    (-62,-49,1.44,1.7),(-53,-47.1,1.2,1.3),(-41,-48.5,1.6,1.3),
    (-31,-50,2.6,1.5),(-29.1,-48.7,1.22,1.95),(-24,-49,1.8,2.5),
    (-20.3,-44.1,3.1,2.5),(-16.5,-45.7,2.7,2.1),(-13.5,-46.2,1.47,2.2),
    (-12.2,-47,1.02,2.62),(-9.4,-46,2.12,1.3),(-6.8,-45.7,1.2,1.6),
    (3,-46.5,2.9,2.7),(4,-45.1,2.4,1.9),(7.2,-44.5,2.8,2.2),
    (16,-48.5,2.5,2.5),(18.3,-46.5,2,1.6),(21.4,-46,2.1,2.6),
)
RESIDUE = ((-127,-47,3.5,2.3,22),(-102,-50,2.6,2.2,8),(-70,-51,5.1,1.9,17),
           (-61,-49,1.9,1.4,8),(-35,-50,3.9,1.5,5),(-18,-47,3.8,2.7,33),
           (-10,-48,2.7,1.3,11),(5,-47,2.3,2.1,14),(14.7,-47,4.6,2.4,31))
TAR_LOSSES = ((22,18,9),(-41,19,11),(-30,10,9),(14,16,7),(37,11,8),(-23,5,5))
# Abrasion centres, standard deviations, number of grain losses.
WEAR = ((-141,-40,6,2.6,14),(-114,-34,5.4,3.5,37),(-93,-13,3.7,2.8,19),
        (-76,-15,3,4,14),(-65,-40,3.1,3.7,11),(-57,-46,6,1.3,11),
        (-5,-33,5,3.4,26),(10,-39,7,5.2,41),(20,-30,3,3.4,13),
        (-56,16,4.2,4.3,25),(165,-24,13,10,12),(217,14,8,16,14),
        (-69,-47.6,4,1.7,21),(-53,-46,2.3,1.3,11),(-21,-44,3.8,1.9,37),(-8,-46,6,2.8,16),
        (-130,20,2.1,2.21,5),(-132,19,1.45,1.2,2),(-106,-10,1.5,1.3,3))
PINHOLES = (
    (-140, -27, 1.6), (-137, -25, .66), (-144, -24, .5),
    (-130, 20, 1.05), (-126.95, 20.7, .47), (-116, -36, .62),
    (-102, -33, 1.3), (-101, -30, .62), (-92, -12, 1.14),
    (-89.7, -11.8, .49), (-85, -16, .78), (-78, -.75, .7),
    (-75, -26, 1.2), (-72, -28, .5), (-60, 15, .7),
    (-58.7, 16.7, .91), (-47, 25, 1.21), (-45.4, 24.7, .39),
    (-2, -33, .8), (6, -30, 1.5), (10, -28, .52), (21, 18, .9),
    (24, 20, .63), (139, -33, 1.2), (144, -32, 2.6),
    (159, -37, .75), (186, 20, 2.15), (204, -2, 1.7),
)
DRAGGED_PITS = {3:-1,4:1,8:1,10:-1,15:-1,16:1}
ABRASIONS = ((-131,20,12.,5.),(-104,-10,8.,4.),(-92,-12,6.,3.5))
BUBBLES = (
    (-94,-36),(-91,-34),(-88,-35),(-70,-15),(-67,-12),(-61,-7),
    (-44,-38),(-41,-39),(-34,-40),(-12,-35),(-10,-36),(-5,-26),(3,-17),
)
RIDGES = ((-100,-22.56,17,.84),(-116,-25.76,30,.56),(-55,10,15,.78))
RUBS = ((-118,4,56,16.8),(-116,-16.4,43,12.9))
RUB_FEATHER = (-68,4.34,49,11,.222)  # trailing smear of first scuff
POLISH = ((-150,24,19,6),(-118,-33,9,4),(-79,-19,8,4),(-7,11,10,3),(18,-33,6,3))
IMPACTS = ((-106,-11,2.56,.8),(-80,-4,2.2,-.42),(10,-18,3.2,2.4))
# Hand-placed stress lines, split at aggregate. First point in missing skin.
CRACKS = (
    ((-62,-19),(-68,-17.3),(-70,-19),(-75,-18.3),(-75.7,-19),(-81,-17.6),(-85,-18)),
    ((-51,-8),(-54,-3.6),(-57,-3),(-58,3),(-63,8),(-63.2,12.7),(-67,14)),
    ((-14,-7),(-5,-8),(-3,-5.5),(2.3,-5.3),(7,-1.8),(14,-3),(19,-2)),
    ((-10,-16),(-5,-19),(-4,-23),(2,-25),(5.8,-30.5),(12,-32),(13,-36),(17,-37)),
    ((-72,-18.7),(-74,-22),(-77,-24),(-79,-28),(-83,-29)),
)
# x,y, length, breadth, heading, lift. Contact on the back edge.
SCALES = (
    (-77.5,-6.6,6.3,3.3,-.78,.23),(-78,-14,2.7,1.65,.28,.14),(-59,3,6,3,.66,.23),
    (-8,-27,5.7,4.8,-.46,.48),(-3,-24.5,3.1,2.5,1.68,.29),(-3,-13,7,5,.68,.46),
    (15,-36,6.9,3.4,1.22,.22),(-107,-36,8,2.9,-.4,.49),(147,-17,12,5,.1,.36),
)
# Broad crumbs lie just outside the stripe, a few splinters lodged in the break.
CHIPS = (
    (-142,-55,8,2.5,-.21),(-136,-53,3,1.2,-.12),(-120,-57,2,1.3,1.1),
    (-105,-51.7,6,2.4,.34),(-100,-48.2,3,1.1,-.53),(-98,-52,2.4,2,.5),
    (-82,-52,3.4,1.3,-.28),(10.4,-58.7,3.8,1.3,1.24),(10.2,-48,3.1,2.2,.49),
    (6,-52,8,4.2,-.96),(11.65,-54.1,2.6,1.4,.32),(145,-54,6,1.9,-.18),
    (158,-52,3,1.6,.18),(218,-53,5.2,2,.4),(259,18,14,6,.87),(267,11,5,3,.29),
    (-76.6,-55.3,5.,3.9,1.53),(-80.1,-54.1,1.44,.95,.29),(-78.2,-59,2.9,1.,5.61),
    (-22.6,-49.3,3.3,2.3,-.36),(-18.3,-51.67,2.1,1.51,-.61),
    (-11.3,-51.,1.03,.8,-.91),(.6,-53.3,1.7,1.15,.72),(2.58,-58.,1.41,1.09,1.12),
    (8.8,-54.9,1.,.54,2.9),(12.2,-51.2,3.6,2.3,1.82),(18.6,-50.1,5.4,4.7,1.24),
)
GRIT = ((-111,-27),(-97,-33),(-92,-32),(-74,-15),(-65,-13),
        (-52,-36),(-43,-37),(-8,-30),(5,-19),(8,-35),(18,-37))
FILM_SPLITS = (
    (((-49,-29),(-48,-23),(-49,-21.7),(-48.2,-16),(-50.1,-13.3),
      (-50,-12.8),(-53.2,-12.6),(-54.7,-12.1)),.82,75),
    (((-28,-31),(-27,-24),(-25,-19),(-25.8,-17.8),(-22,-14),
      (-19.1,-10),(-15.7,-10.8),(-15.1,-7.4),(-13.5,-7.1),(-11.6,-7.9)),.88,445),
    (((-46.2,-28.7),(-45.4,-26.7),(-44.4,-25),(-44.8,-24.6),
      (-44.6,-23.8),(-43,-23.2),(-42.7,-22.86)),.33,196),
    (((-48.8,-22.),(-50.,-21.6),(-51.3,-20.5),(-52.15,-20.38),
      (-53.,-18.7),(-54.66,-18.1)),.235,198),
    (((-13.,-26.),(-14.6,-23.),(-13.4,-20.9),(-14.5,-18.),
      (-14.47,-17.),(-15.63,-16.4)),.395,206),
)
FILM_PITS = ((-55,-18,.34),(-52,-17,.28),(-43,-21,.63),(-40,-22,.26),
             (-31,-25,.32),(-22.76,-14.6,.98),(-22,-18,.24),(-18,-13,.38))
# A sheared end of the loose chip at the near edge of the right hand loss.
SHARD = ((-1,-.36),(-.54,-.67),(-.1,-.55),(.04,-.87),(.28,-.76),(.97,-.9),
         (.72,-.04),(.61,.34),(.1,.93),(-.23,.68),(-.69,.63))
# Limits, maximum overhang, maximum drop, position of deepest sag.
DELAM = ((-64.2,-60.8,.42,.13,.46),(-58.7,-50.4,.63,.39,.73),
         (-47.9,-45.2,.37,.24,.26),(-43.8,-36.9,1.52,1.42,.68),
         (-36.45,-31.4,.54,.29,.22),(-24.7,-20.4,.41,.36,.76))
# Remnants in the bed where the middle coat tore. x, distance forward
# of the fracture, lateral and transverse spread, number of splinters,
# optional radius of the leading sliver. Largest at the left split.
CAVITY = ((-60.,2.2,1.1,1.18,8,0),(-56.8,3.22,.75,.7,5,0),
          (-49.18,1.15,1.55,1.61,16,1.305),(-47.8,5.71,.91,.94,5,0),
          (-41.7,2.4,1.25,1.35,4,0),(-28.8,1.26,1.16,1.6,12,0),
          (-26.2,3.54,.64,1,6,0),(-23.8,5.47,1.5,1.14,4,0))
CRUMB_FIELDS = ((-114,-33,5,4,31),(-92,-16,3,4,16),(-71,-14,3,1.6,7),
                (-73,-23,3,2,5),(-63,-40,3,3,8),(-49,-35,1.6,1,8),
                (-29,-36,1.2,1,6),(-9,-31,2,2,19),(3,-19,2.7,3,17),
                (9,-37,4.3,5,30),(23,-43,1.2,1.1,10))
CRUMB_LIP = ((-61,-17,.42,.84,5),(-47,-21,1.72,2.3,12),(-30,-18,1.14,2.1,7),
             (-23,-11,2.28,2.15,13),(-15,-18,1.44,3.1,7))
DUST_TRAPS = 6
COLD_CHIPS = (6,7,8,17,19,26)
OVERSPRAY = 1

# Free edge from left to right. A broad triangular break on the left and
# a short squared tear on the right give the two ends different stresses.
# Coordinates relative to FLAKE. Keep (0,0) as the focus vertex.
LIP = (
    (-33.4,7.8),(-32.6,7.4),(-31.3,7.08),(-30.76,6.9),(-28.7,6.34),(-28,6.69),
    (-27.3,6.38),(-26.8,6.73),(-25.9,6.96),(-25.5,8.4),(-25.1,8.31),
    (-24.96,7.13),(-23.3,6.4),
    (-21.6,5.8),(-19.8,6.2),(-17.7,5.2),(-16,4.87),(-14.4,4.95),
    (-13.4,5.9),(-11.2,4.95),(-10.5,6.2),(-9.4,6.),(-8.7,3.42),(-6,2.3),
    (-5.1,2.78),(-4.9,2.11),(-4.5,1.7),(-3.9,1.87),(-3.22,1.36),
    (-1.8,.83),(0,0),(.6,.09),(1.05,.64),(1.64,.8),(2.95,.3),
    (3.8,.52),(5.3,1.3),(5.87,1.72),(6.12,1.17),(7.5,1.3),
    (8.3,2.65),(10.2,3.1),(10.6,3.0),(11.9,3.6),(13.6,3.3),(16.3,3.6),
    (16.7,4.1),(18.3,4.3),(20.2,6.2),(22.5,6.5),(23.4,8.5),
    (24.1,8.2),(25.2,9.4),(24.5,12.6),(27.3,15.8),(27,18.2),
    (28.3,20.2),(27.7,24.1),(25,25),(24.7,28.3),
)
HINGE = (
    (22.2,30.4),(18.1,31.6),(14,34.5),(8,33),(5,33.6),(.8,31.8),
    (-3.3,28.5),(-6,27.6),(-11.1,26.7),(-14.3,23.4),(-17.8,22.4),
    (-21.8,19.2),(-24.7,18),(-25.4,16.4),(-28.1,14.3),(-30.6,10.6),
)


def clamp(a):
    return max(0., min(1., a))


def smooth(a, b, x):
    f = clamp((x-a)/(b-a))
    return f*f*(3-2*f)


def grain(x, y, size, seed=0):
    return noise((x/size+4.91, y/size-13.17, seed+7.42), noise_basis='PERLIN_NEW')


def ragged(points, step, rough, seed, closed=True):
    """Unequal fractures at a few scales. Preserve all the drawn corners."""
    rnd = Random(seed)
    out = []
    def edge(a,b):
        x,y = a
        dx,dy = b[0]-x,b[1]-y
        l = hypot(dx,dy)
        if l < step*1.35:
            out.append(a)
            return
        w = rnd.uniform(.38,.62)
        h = rnd.uniform(-rough,rough)*min(1.,(2.8/l)**.45)
        mid = (x+dx*w+dy*h, y+dy*w-dx*h)
        edge(a,mid)
        edge(mid,b)
    for a,b in zip(points,points[1:]):
        edge(a,b)
    if closed:
        edge(points[-1],points[0])
    else:
        out.append(points[-1])
    return out


def contour(x,y,rx,ry,angle,seed,n=14,rough=.27):
    """A chipped fragment, CCW. Not a scaled copy."""
    rnd = Random(seed)
    c,s = cos(angle),sin(angle)
    out = []
    for i in range(n):
        a = (i+rnd.uniform(-.29,.29))*2*pi/n
        r = rnd.uniform(1.-rough,1.+rough)
        u,v = rx*cos(a)*r,ry*sin(a)*r
        out.append((x+c*u-s*v,y+s*u+c*v))
    return out


def stroke(points,width,seed):
    """Turn a tapered fracture into a negative contour."""
    path = ragged(points,.38,.19,seed,False)
    rnd = Random(seed)
    left,right = [],[]
    for i,(x,y) in enumerate(path):
        a,b = path[max(0,i-1)],path[min(len(path)-1,i+1)]
        dx,dy = b[0]-a[0],b[1]-a[1]
        s = width*(1-.87*i/(len(path)-1))*rnd.uniform(.32,.67)/hypot(dx,dy)
        left.append((x+dy*s,y-dx*s))
        right.append((x-dy*s,y+dx*s))
    return left+right[::-1]


def stipple(box, step, seed):
    rnd = Random(seed)
    a,b,c,d = box
    return [(x+rnd.uniform(.13,.87)*step,y+rnd.uniform(.13,.87)*step)
            for x in (a+i*step for i in range(int((b-a)/step)))
            for y in (c+j*step for j in range(int((d-c)/step)))]


def cut(positive, negative, inside, retry=0):
    """CDT over the outlines, minus the UNION of all the losses.
    Return CCW triangles and oriented boundary edges for the broken section."""
    pts,loops = [],[]
    for loop in [positive]+negative:
        loops.append(list(range(len(pts),len(pts)+len(loop))))
        pts.extend(Vector(p) for p in loop)
    pts.extend(Vector(p) for p in inside)
    verts,_,faces,_,_,which = delaunay_2d_cdt(pts,[],loops,0,.006)
    remap,used,tri,border = {},[],[],{}
    for f,region in zip(faces,which):
        if region != [0]:
            continue
        t = []
        for p in f:
            if p not in remap:
                remap[p] = len(used)
                used.append(tuple(verts[p]))
            t.append(remap[p])
        tri.append(t)
        for a,b in zip(t,(t[1],t[2],t[0])):
            if (b,a) in border:
                del border[b,a]
            else:
                border[a,b] = True
    # A narrow fissure may collapse to a point in the triangulation.
    # Punch it back open before extending the two banks into side walls.
    if retry < 2:
        seen,tears = set(),[]
        for a,b in border:
            if a in seen:
                x,y = used[a]
                r = .035*(1+retry)
                tears.append(contour(x,y,r,r,.11,SEED+a,7,.16))
            seen.add(a)
        if tears:
            return cut(positive,negative+tears,inside,retry+1)
    return used,tri,list(border)


class Stock:
    """A batch of related parts sharing a material and motion history."""
    def __init__(self):
        self.v,self.f,self.mat,self.soft = [],[],[],[]

    def vertex(self,x,y,z):
        self.v.append((x*.001,y*.001,z*.001))
        return len(self.v)-1

    def face(self,f,mat,smooth=False):
        self.f.append(f)
        self.mat.append(mat)
        self.soft.append(smooth)

    def finish(self,name,coll,materials):
        name = 'PAINT_'+name
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.f)
        keys = list(dict.fromkeys(self.mat))
        for key in keys:
            me.materials.append(materials[key])
        lookup = {key:i for i,key in enumerate(keys)}
        me.polygons.foreach_set('material_index',[lookup[k] for k in self.mat])
        me.polygons.foreach_set('use_smooth',self.soft)
        # The grit and cracks move with the paint. Use rest coordinates
        # on every part that shares the family of stripe materials.
        from array import array
        rest = me.attributes.new('PAINT_rest','FLOAT_VECTOR','POINT')
        co = array('f',[0.])* (3*len(me.vertices))
        me.vertices.foreach_get('co',co)
        rest.data.foreach_set('vector',co)
        me.update()
        obj = bpy.data.objects.new(name,me)
        coll.objects.link(obj)
        obj.location = base.stripe(0.,0.,0.)
        obj.rotation_euler.z = base.STRIPE_YAW
        return obj


# Material coordinates use the same local metres as the meshes. Keep the
# chalk low in chroma. The thin broken section exposes yellowed binder.
SWATCH = {
    'Size':('#A9936C',.855),
    'Old':('#C3B79B',.79),
    'Line':(base.LINE_TINT,.74),
    'Dry edge':('#C9BC9E',.82),
    'Curl':('#DFDDD1',.726),
    'Cut':('#E7DECE',.77),
    'Under':('#B9B7AD',.85),
    'Primer':('#E4DFCB',.821),
    'Flint':('#65594D',.795),
    'Quartz':('#C3B39D',.68),
    'Grey':('#919393',.68),
    'Umber':('#775034',.91),
    'Ochre':('#BD8954',.88),
    'Stone':('#7B7263',.65),
}


def attr_weather(x,y,k):
    """Rubber deposits, burnished chalk and dry pigment gathered in cracks.
    Store three continuous factors. No lighting information baked into them."""
    if x < -195 or x > 75:
        return 0,0,0

    def island(a,b,w,h,d):
        u = (x-a)/w
        v = (y-b+d*(x-a))/h
        return smooth(1.15,.30,u*u+v*v-.43*grain(x,y,3,2))

    rubber = max(island(*r,.19) for r in RUBS)
    rubber = max(rubber, island(*RUB_FEATHER))
    polish = max(island(*r,.1) for r in POLISH)
    dust = 0
    if -91 < x < 24:
        for line in CRACKS[:DUST_TRAPS-1]:
            for (a,b),(c,d) in zip(line,line[1:]):
                u,v = c-a,d-b
                q = clamp(((x-a)*u+(y-b)*v)/(u*u+v*v))
                dist = hypot(a+q*u-x,b+q*v-y)
                dust = max(dust,smooth(2.0,.2,dist))
        # Ledge of the surviving first wash beneath the flake.
        dust = max(dust,island(CX+3,CY+1,24,5.8,-.03))
        dust = max(dust,island(-14.,-28.,7.2,2.15,-.24),island(-8.8,-23.3,3.3,2.,-.62))
    return rubber,polish,dust*(.91 if k==2 else 1.)


def weather(obj,k):
    attr = obj.data.attributes.new('PAINT_use','FLOAT_VECTOR','POINT')
    memo = {}
    for v,a in zip(obj.data.vertices,attr.data):
        xy = (v.co.x*1000,v.co.y*1000)
        if xy not in memo:
            memo[xy] = attr_weather(*xy,k)
        a.vector = memo[xy]



# Raking light resolves a line only a couple of tenths of a millimetre
# wide. Keep the fine surface checks in register on both sides of each
# split. The through cuts, steps and occlusion still come from geometry.
# Width in mm, then stations of a shrinkage crack. Abrasion has wiped
# whole portions of the cells away. Some of the fractures meet the
# exposed edges of the film, others just die out.
CHECKS = (
    (.18,((-62,-19),(-61.4,-16.9),(-58,-16.1),(-55.4,-13.2),(-54,-12.8))),
    (.16,((-51,-8),(-50.4,-10.3),(-47.6,-11.7),(-46.2,-14.3),(-48.4,-16))),
    (.245,((-48.6,-16.6),(-45.9,-16.6),(-44.2,-18.3),(-42.8,-18.6),
           (-43,-20.8),(-41,-21.9),(-40.3,-21.94))),
    (.17,((-44.7,-18.),(-43.9,-14.4),(-41.3,-13),(-40,-9.6),(-38,-8.3))),
    (.135,((-42.7,-23.),(-41.,-22.5),(-40.6,-21.9),(-38.4,-23.2),(-37.,-23.2),
           (-35.46,-24.33),(-34.65,-25.8),(-33.33,-25.6),(-31,-25))),
    (.26,((-31.,-25.),(-31.55,-23.6),(-30,-21.7),(-28.2,-21.6),(-26.4,-20.2))),
    (.15,((-31.,-25.),(-32.1,-26.9),(-31.4,-27.6),(-31.7,-29.),(-30.3,-30.1))),
    (.19,((-38.,-1.),(-38.6,-3.1),(-36.,-5.1),(-36.7,-7.6),(-35.65,-9.3),
           (-35.4,-11.),(-33.,-11.2),(-30.9,-13.6),(-28.1,-13.),(-25.3,-13.4),(-23.,-14.6))),
    (.135,((-30.9,-13.6),(-32.,-14.7),(-31.6,-16.4),(-32.2,-18.31))),
    (.28,((-15,-7.4),(-17,-6.36),(-19.8,-7.4),(-21.75,-6.1),(-23.3,-6.6),
           (-24.6,-5.),(-24.,-3.6),(-26.1,-1.),(-25.,3.5),(-23.,4.7))),
    (.22,((-20.4,-26.8),(-20.,-23.7),(-21.4,-22.4),(-20.3,-20.3),(-22.,-18.),
          (-22.76,-14.6))),
    (.32,((-20.3,-20.3),(-18.,-19.4),(-15.5,-16.3),(-10.,-16.))),
    (.18,((-18.,-13.),(-17.,-15.),(-15.63,-16.4),(-15.,-10.6))),
    (.235,((-126,21),(-114,23),(-110,25),(-102,22),(-95,27),(-83,26),(-77,30),
           (-66,24),(-63,25),(-60,15),(-49,11),(-48,4),(-50,1),(-51,-8))),
    (.33,((-78,-1),(-80,4),(-76,8),(-76,11),(-71,14),(-67,14),(-63,17),(-60,15))),
    (.19,((-76,11),(-85,15),(-87,21),(-85,23),(-83,26))),
    (.37,((-146,-16),(-136,-9),(-129,-10),(-122,-13),(-118,-9),(-110,-9),(-106,-11),
          (-103,-6),(-103,-1),(-94,6),(-88,5),(-84,2),(-80,1),(-78,-1),(-74,-3),
          (-72,-9),(-69,-11),(-68,-17.3))),
    (.23,((-76,-18.3),(-79,-14),(-85,-16),(-92,-12),(-93,-10),(-99,-12),
           (-102,-10),(-106,-11))),
    (.31,((-93,-10),(-91,-7),(-92,-3),(-89,-1),(-88,5))),
    (.18,((-79,-28),(-84,-23),(-86,-24),(-90,-19),(-94,-21),(-102,-19),(-107,-16))),
    (.29,((-120,-33),(-116,-36),(-112,-32),(-107,-34),(-101,-30),(-96,-31),
           (-94,-36),(-89,-37),(-87,-34),(-79,-28),(-70,-28),(-67,-32),(-68,-38),
           (-62,-40),(-60,-48))),
    (.167,((-67,-32),(-64,-30),(-61,-30.8),(-58,-27),(-55,-28),(-53,-26))),
    (.22,((-45,-51),(-46.6,-47),(-43.6,-45.7),(-44,-38),(-41.7,-36.6),
           (-40.,-32),(-38.5,-30.),(-37.,-29.4))),
    (.152,((-44,-38),(-47.7,-37.8),(-48.8,-39),(-55.6,-39),(-58.,-37.6))),
    (.28,((-34,-40),(-30,-35),(-27.5,-35),(-23.,-31.),(-18.,-32.7),(-14.,-30.8),
          (-10.,-31.),(-5.,-29.),(-4.,-23.))),
    (.23,((-23,-31),(-21.6,-35),(-22,-37),(-20,-42))),
    (.28,((-47,25),(-49,22),(-44,15),(-39,15),(-34,11),(-29,12),(-26,9),
          (-23.,4.7),(-17.,4),(-14.,1),(-10.,1.5),(-5,-8))),
    (.18,((-39,15),(-40,9),(-44,5),(-45,5),(-48,4))),
    (.33,((-14,1),(-11,4),(-9,10),(-4,12),(2,7),(6,9),(13,2),(14,-3))),
    (.31,((-9,10),(-11,17),(-9,23),(-16,26),(-14,30),(-18,39))),
    (.23,((-4,-23),(.6,-17.6),(4,-19.1),(7,-17.),(11,-18),(14,-16),
           (19,-18),(22,-17),(24,-19),(33,-16),(38,-21))),
    (.36,((7,-17),(4,-11),(5,-9),(2.3,-5.3))),
    (.28,((10,-18),(9,-24),(6,-30))),
    (.23,((5.8,-30.5),(9,-37),(9,-40),(6,-43),(8,-46))),
    (.24,((14,-16),(16,-11),(20,-10),(19,-2),(21,2),(24,2),(27,7),(32,6),(42,11))),
    (.32,((17,-37),(19,-32),(24,-29),(21,-24),(24,-19))),
    (.19,((13,2),(16,9),(12,14),(14,20),(21,18),(29,23))),
)
FIELD = (-136.,56.,-54.,54.)
RESOLUTION = 14     # samples per mm


def surface_map():
    """A packed four-channel record of wear in stripe coordinates.
    Red = checks, green = scoring, blue = dust, alpha = rubber pickup."""
    import numpy as np
    rng = Random(SEED+7743)
    gen = np.random.default_rng(SEED+7736)
    x0,x1,y0,y1 = FIELD
    w,h = int((x1-x0)*RESOLUTION),int((y1-y0)*RESOLUTION)
    values = np.zeros((h,w,4),np.float32)
    x = x0+(np.arange(w,dtype='f')+.5)/RESOLUTION
    y = y0+(np.arange(h,dtype='f')+.5)/RESOLUTION

    def patch(xa,xb,ya,yb):
        a,b = max(0,int((xa-x0)*RESOLUTION)),max(0,int((xb-x0)*RESOLUTION+1))
        c,d = max(0,int((ya-y0)*RESOLUTION)),max(0,int((yb-y0)*RESOLUTION+1))
        return values[c:d,a:b],x[None,a:b],y[c:d,None]

    def stroke_map(points,width,ink,k):
        # Build up a single interrupted mark with an uneven edge and a
        # taper. Cracks have a lighter, wider band of stained binder too.
        amount = 1.
        for j,((a,b),(c,d)) in enumerate(zip(points,points[1:])):
            r = width*rng.uniform(.76,1.39)*(.54+.46*smooth(1.,.76,j/(len(points)-1)))
            ext = r*2.2+.16
            m,u,v = patch(min(a,c)-ext,max(a,c)+ext,min(b,d)-ext,max(b,d)+ext)
            if not m.size:
                continue
            i,t = c-a,d-b
            q = np.clip(((u-a)*i+(v-b)*t)/(i*i+t*t+1e-9),0,1)
            dist = np.hypot(u-a-q*i,v-b-q*t)
            amount = (.71*amount+.29*rng.uniform(.13,1.31)) if not k else rng.uniform(.48,1.06)
            a0 = np.clip((.62*r+.042-dist)/(.081+.19*r),0,1)
            np.maximum(m[:,:,k],a0*ink*amount,out=m[:,:,k])
            if not k:
                a1 = np.maximum(0.,1.-dist/ext)
                np.maximum(m[:,:,2],a1*ink*.71,out=m[:,:,2])

    for i,(width,path) in enumerate(CHECKS):
        if 20 <= i <= 25:
            # Tyres have knocked the lips off this exposed bank.
            width *= .75
        chain = ragged(path,.48 if i<13 else .73,rng.uniform(.117,.225),SEED+2001+i,False)
        stroke_map(chain,width,rng.uniform(.74,1.3)*(.8 if 20<=i<=25 else 1.),0)
        if i%4 != 1 and len(chain)>6:
            j = rng.randint(1,len(chain)-3)
            a,b = chain[j]
            theta = 1.4+atan2(chain[j+1][1]-b,chain[j+1][0]-a)
            length = rng.uniform(1.09,4.8)
            branch = [(a,b),(a+length*cos(theta),b+length*sin(theta))]
            stroke_map(ragged(branch,.34,.21,SEED+2330+i,False),.68*width,.79,0)

    # Parallel striae where the aggregate caught the tyre. A few longer
    # scratches on the paint predate the lift and line up across the seam.
    for a,b,dx,dy,slope,reach,n in (
            (-91,2,23,5,-.222,65,63),(-112,-18,13,6,-.245,43,43),
            (-61,-9,6,1.29,-.176,27,17),(-35,-21,5,.57,.151,15,8),
            (-26,-20,7,3,.09,9,11),(-12,-3,7,4,-.27,14,21),
            (15,-23,7,5,.374,13,26)):
        for _ in range(n):
            u,v = rng.gauss(a,dx),rng.gauss(b,dy)
            length = reach*rng.uniform(.06,1.0)
            phi = slope+rng.gauss(0,.022)
            line = [(u-length*.5,v-length*.5*phi),(u+length*.5,v+length*.5*phi)]
            fine = ragged(line,1.24,.011,SEED+rng.randrange(2000),False)
            k = 3 if rng.random()<(.6 if a<-50 else .22) else 1
            stroke_map(fine,rng.uniform(.065,.46) if k==3 else rng.uniform(.055,.196),
                       rng.uniform(.38,.99),k)

    # Dust tends to catch in pockets around the tears and in the lee
    # of the lifted section. The local colour follows the film, never light.
    for a,b,s,t,gain,n in ((-61,-24,2.4,1.21,.62,14),(-49,-23,2.,1.5,.7,9),
            (-41,-20,1.4,2.1,.47,12),(-25,-18,3.,3.3,.62,14),(-18,-13,4.5,5.1,.44,19),
            (-14,-27,4.2,1.44,.9,32),(-8,-23,2.4,2.9,.94,26),(-3,-29,2.4,1.6,.84,18),
            (12,-37,6.,3.7,.74,19),(-76,-18,4.1,2.6,.83,26),(-80,-42,6.,3.8,.9,31),
            (9.8,-40.7,5.1,1.66,.86,42),(-13.5,-42.6,2.9,2.19,.97,31),
            (-31.5,-32.7,2.3,.83,.77,12)):
        for i in range(n):
            cx,cy = rng.gauss(a,s),rng.gauss(b,t)
            r = rng.uniform(.18,1.43)**1.6
            m,u,v = patch(cx-r*2,cx+r*2,cy-r,cy+r)
            rad = np.hypot((u-cx)/rng.uniform(r,2*r),(v-cy)/rng.uniform(.38*r,r))
            m[:,:,2] += np.maximum(0.,1.-rad)*gain*rng.uniform(.26,.98)

    # Rub-through varies with pigment level at sub-mm scale.
    values[:,:,:] *= gen.uniform(.67,1.23,(h,w,1)).astype('f')
    values[:,:,:] *= np.clip((x[None,:,None]-x0-1)/11.,0.,1.)
    np.clip(values,0.,1.,out=values)
    im = bpy.data.images.new('PAINT_Dry checks',width=w,height=h,alpha=True,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.alpha_mode='CHANNEL_PACKED'
    im.pixels.foreach_set(values.ravel())
    im.update()
    im.pack()
    return im


def material(key,scuff,checks):
    color,rough = SWATCH[key]
    mat = bpy.data.materials.new('PAINT_'+key)
    tint = shared._linear(color)
    mat.diffuse_color = tint
    mat.use_nodes = True
    t = mat.node_tree
    p = t.nodes['Principled BSDF']
    p.location = (1290,400)
    t.nodes['Material Output'].location = (1630,400)
    p.inputs['Base Color'].default_value = tint
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = .134 if key=='Line' else (.26 if key=='Curl' else .32)
    if key in ('Curl','Cut','Primer'):
        # Only on the thin closed chips and film. The open stripe and
        # exposed first coats keep the ordinary opaque surface.
        p.inputs['Subsurface Weight'].default_value = {'Curl':.21,'Cut':.235,'Primer':.32}[key]
        p.inputs['Subsurface Radius'].default_value = (1.,.79,.52)
        p.inputs['Subsurface Scale'].default_value = .000307 if key=='Primer' else .000245
    def node(kind,x,y,label):
        n = t.nodes.new('ShaderNode'+kind)
        n.location = x,y
        n.label = label
        return n

    def send(value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            t.links.new(value,socket)
        else:
            socket.default_value = value

    def math(op,a,b,x,y,label=''):
        n = node('Math',x,y,label)
        n.operation = op
        send(a,n.inputs[0])
        send(b,n.inputs[1])
        return n.outputs[0]

    def remap(f,lo,hi,a,b,x,y,label=''):
        n = node('MapRange',x,y,label)
        for i,value in enumerate((f,lo,hi,a,b)):
            send(value,n.inputs[i])
        return n.outputs[0]

    def mix(f,a,b,x,y,label='',mode='MIX'):
        n = node('MixRGB',x,y,label)
        n.blend_type = mode
        for i,v in enumerate((f,a,b)):
            send(v,n.inputs[i])
        return n.outputs[0]

    def texture(uv,scale,detail,x,y,label):
        n = node('TexNoise',x,y,label)
        send(uv,n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .64
        return n.outputs[0]

    def factor(f):
        return tuple(v*f for v in tint[:3])+(1,)

    local = node('Attribute',-2120,190,'Coordinates at rest')
    local.attribute_name = 'PAINT_rest'
    uv = local.outputs['Vector']
    chalk = texture(uv,119.,4.4,-1820,840,'Oxidation blooms')
    chips = texture(uv,850.,3.4,-1820,410,'Fine weathering')
    fine = texture(uv,2940.,2.1,-1820,-50,'Crushed grain')
    a = remap(chalk,.29,.63,0,1,-1480,850)
    pigment = mix(a,factor(.47 if key=="Line" else .65),factor(1.04 if key=="Line" else 1.07),-1180,925,'Chalk')
    spots = remap(chips,.23,.39,.95,.0,-1480,410,'Open binder')
    pigment = mix(spots,pigment,factor(.33),-860,840,'Pits')
    coarseness = remap(chalk,.31,.69,rough+.127,rough-.088,-890,340,'Variable gloss')
    pits = math('MULTIPLY',spots,.86,-1150,-80)
    texture_h = math('ADD',chips,fine,-1150,-285)
    texture_h = math('SUBTRACT',texture_h,pits,-845,-260)
    if scuff is not None and key in ('Line','Curl','Old'):
        # One photographed wear mask. Sample the same patch on both sides
        # of each split. Its paint colour and large-scale relief aren't used.
        mapping = node('Mapping',-2130,2220,'Wear, 284 mm field')
        mapping.inputs['Location'].default_value = WEAR_ORIGIN
        mapping.inputs['Rotation'].default_value = (0,0,-.282)
        mapping.inputs['Scale'].default_value = (WEAR_SCALE,)*3
        send(uv,mapping.inputs['Vector'])
        image = node('TexImage',-1870,2220,'Photographed abrasion')
        image.image = scuff
        send(mapping.outputs[0],image.inputs['Vector'])
        luma = node('RGBToBW',-1490,2200,'Loss')
        send(image.outputs[0],luma.inputs[0])
        worn = remap(luma.outputs[0],.082,.294,0,.84 if key!='Curl' else .675,-1250,2220)
        pigment = mix(worn,pigment,shared._linear('#7F7157'),-580,650,'Sand abrasion')
        coarseness = mix(worn,coarseness,(.86,.86,.86,1),-540,35,'Dry pinholes')
        depth = math('MULTIPLY',worn,1.54 if key!='Curl' else 1.85,-550,-255)
        texture_h = math('SUBTRACT',texture_h,depth,-285,-288,'Worn into the binder')
    if key == 'Curl':
        # The anchored, dirtier end of the curl still carries the wheel
        # film. At the torn edge, the chalk breaks clean.
        pos = node('SeparateXYZ',-1730,-550,'Film height')
        send(uv,pos.inputs[0])
        old = remap(pos.outputs[2],.00085,.00228,.58,0,-1480,-555,'Old end')
        drag = remap(chalk,.34,.68,1,.31,-1150,-558,'Embedded dirt')
        deposit = math('MULTIPLY',drag,old,-935,-542)
        pigment = mix(deposit,pigment,shared._linear('#A09378'),66,847,'Old traffic')
        coarseness = mix(deposit,coarseness,(.883,.883,.883,1),68,283,'Dull back')
        # The worn band at the leading edge has patches of exposed hard
        # binder. This makes a broken catch of light on the turning side.
        attr = node('Attribute',-1500,1680,'Rim, dust and bruises')
        attr.attribute_name = 'PAINT_skin'
        faces = node('SeparateXYZ',-1220,1680,'Surface zones')
        send(attr.outputs['Vector'],faces.inputs[0])
        marks = remap(chips,.33,.58,.18,1.,-924,1860,'Grain survival')
        hard = math('MULTIPLY',faces.outputs[0],marks,-670,1700)
        coarseness = mix(hard,coarseness,(.554,.554,.554,1),313,311,'Worn ridge')
        gleam = remap(hard,0,1,.134,.346,504,1220,'Exposed binder')
        send(gleam,p.inputs['Specular IOR Level'])
        # Where traffic has worn away the chalk, a grainy grey skin
        # breaks through. Preserve isolated catches along the fresh tear.
        hollows = math('ADD',chalk,math('MULTIPLY',chips,.57,-1430,60),-1050,65)
        open_skin = remap(hollows,.47,.754,.88,0.,-748,94,'Broken chalk')
        oxide = math('MULTIPLY',open_skin,remap(hard,.25,.91,1.,.31,-362,140),-112,125)
        pigment = mix(oxide,pigment,shared._linear('#736854'),120,1230,'Exposed old binder')
        texture_h = math('SUBTRACT',texture_h,oxide,40,-411,'Rubbed hollows')
        stain = math('MULTIPLY',faces.outputs[1],marks,-716,1420)
        pigment = mix(stain,pigment,shared._linear('#885A31'),271,1030,'Clinging dust')
        bite = math('MULTIPLY',faces.outputs[2],marks,-720,1230)
        pigment = mix(bite,pigment,shared._linear('#544A3C'),542,987,'Broken inclusions')
        texture_h = math('SUBTRACT',texture_h,bite,218,-252,'Lost grains')
    if key == 'Under':
        # Aggregate transferred from the substrate to the backs of loose
        # flecks. Dark, porous and very local. Key grains are geometric.
        trap = remap(chips,.31,.472,.92,.02,-796,-519,'Scoured reverse')
        pigment = mix(trap,pigment,shared._linear('#605847'),96,771,'Stone print')
        texture_h = math('ADD',texture_h,trap,18,-247,'Cement fines')
    if key in ('Line','Old','Size'):
        mask = node('Attribute',-1880,1470,'Rubber, burnish, ochre')
        mask.attribute_name = 'PAINT_use'
        sep = node('SeparateXYZ',-1630,1470,'Use')
        send(mask.outputs['Vector'],sep.inputs[0])
        grain_uv = node('VectorMath',-1940,-510,'Direction of travel')
        grain_uv.operation = 'DOT_PRODUCT'
        send(uv,grain_uv.inputs[0])
        grain_uv.inputs[1].default_value = (77,357,0)
        mark = node('TexNoise',-1640,-540,'Rubber transfer')
        mark.noise_dimensions = '1D'
        send(grain_uv.outputs['Value'],mark.inputs['W'])
        mark.inputs['Scale'].default_value = 1.
        mark.inputs['Detail'].default_value = 2.
        track = remap(mark.outputs[0],.28,.66,.43,.97,-1330,-505)
        rub = math('MULTIPLY',sep.outputs[0],track,-900,1450)
        seal = remap(chips,.35,.64,.21,1.,-1320,1210)
        polish = math('MULTIPLY',sep.outputs[1],seal,-870,1180)
        dust = math('MULTIPLY',sep.outputs[2],seal,-690,1620)
        pigment = mix(polish,pigment,shared._linear('#ADAFA4'),-495,855,'Burnished binder')
        pigment = mix(rub,pigment,shared._linear('#393330'),-255,933,'Abraded rubber')
        pigment = mix(dust,pigment,shared._linear('#A16A37'),-20,972,'Silt ground into fissures')
        coarseness = mix(polish,coarseness,(.56,.56,.56,1),-345,300,'Polish')
        coarseness = mix(dust,coarseness,(.94,.94,.94,1),-65,302,'Powder')
        # Return to the specified value and gloss where APRON takes over.
        along = node('SeparateXYZ',-1210,-840,'t')
        send(uv,along.inputs[0])
        dist = math('ABSOLUTE',along.outputs[0],0,-832,-812)
        main = remap(dist,RUN[1]*.001-.16,RUN[1]*.001-.004,1.,0.,-548,-825,'Apron join')
        if key == 'Line':
            # More of the long-lived traffic film on the flat runs. The
            # fractured centre retains a flash of the newer white above it.
            traffic = remap(chalk,.25,.61,.475,.09,-315,1336,'Baked-in soil')
            pigment = mix(traffic,pigment,shared._linear('#979081'),243,1076,'Stained old chalk')
            coarseness = mix(traffic,coarseness,(.905,.905,.905,1),210,375,'Worn flat')
            # A patch of rubber ground into the binder is matte, even
            # where the chalk is burnished on either side of the track.
            gleam = remap(rub,0,1,.134,.015,357,1233,'Rubber residue')
            send(gleam,p.inputs['Specular IOR Level'])
        pigment = mix(main,tint,pigment,475,780,'Match the outer run')
        coarseness = mix(main,(rough,rough,rough,1),coarseness,519,297)
    else:
        main = 1.
    if key in ('Curl','Line','Old','Size'):
        x0,x1,y0,y1 = FIELD
        reg = node('Mapping',-2170,2990,'Surveyed film')
        reg.inputs['Scale'].default_value = (1000./(x1-x0),1000./(y1-y0),1.)
        reg.inputs['Location'].default_value = (-x0/(x1-x0),-y0/(y1-y0),0.)
        send(uv,reg.inputs[0])
        finewear = node('TexImage',-1860,3010,'Checks, score, silt, scuff')
        finewear.image = checks
        finewear.extension = 'CLIP'
        send(reg.outputs[0],finewear.inputs[0])
        chan = node('SeparateXYZ',-1520,2970,'Bare binder')
        send(finewear.outputs[0],chan.inputs[0])
        pits,scores,powder = chan.outputs[:]
        depth = 1. if key in ('Curl','Line') else .41
        worn = math('MULTIPLY',pits,1.53*depth,-930,2740,'Lost chalk')
        restrike = math('MULTIPLY',scores,.68*depth,-910,2500,'Hairline gouges')
        texture_h = math('SUBTRACT',texture_h,worn,450,-532)
        texture_h = math('SUBTRACT',texture_h,restrike,675,-557)
        stain = remap(powder,.06,.89,0.,.76,-735,2870,'Pockets')
        pigment = mix(stain,pigment,shared._linear('#96663B'),770,1760,'Ochre')
        coarseness = mix(stain,coarseness,(.925,.925,.925,1),492,213,'Chalk dust')
        pigment = mix(restrike,pigment,shared._linear('#B3AC98'),1010,1770,'Scored white')
        carbon = math('MULTIPLY',finewear.outputs[1],.82*depth,-915,3175,'Carbon scuff')
        pigment = mix(carbon,pigment,shared._linear('#2C2C30'),1230,1770,'Tyre')
        soot = remap(pits,.139,.82,0,depth,-619,3100,'Checking')
        pigment = mix(soot,pigment,shared._linear('#332D28'),1460,1780,'Open checks')
        p.location = (1720,522)
        t.nodes['Material Output'].location = (2050,500)
    bump = node('Bump',770,-159,'Chalk pores')
    send(texture_h,bump.inputs['Height'])
    send(main,bump.inputs['Strength'])
    bump.inputs['Distance'].default_value = .000091 if key=='Curl' else .000117
    send(bump.outputs[0],p.inputs['Normal'])
    send(pigment,p.inputs['Base Color'])
    send(coarseness,p.inputs['Roughness'])
    return mat


def margin(x,side,k):
    """Misregistered application edges. Only touch full dimensions at the joins."""
    fade = smooth(0,125,min(x-RUN[0],RUN[1]-x))
    recede = .34+side*.27 + .98*grain(x,side,8.,1)+.81*grain(x,side,1.5,3)+.54*grain(x,side,.51,2)
    if k:
        recede += max(.08,.48-side*.25 + .94*grain(x,side,17.,10) + .57*grain(x,side,.78,6))
    if k==2:
        recede += max(.085,.89+side*.34 + 1.44*grain(x,side,11.,12) + .76*grain(x,side,.62,4))
    if side>0:
        recede += 3.7*max(0,grain(x,side,21,8)+.05)**1.3
    return side*(HALF - fade*recede)


def edge_losses(k):
    """Tongues of paint left in rectangular spalls, following the roller.
    The outer layers flake widest. Some of the first coat survives."""
    cuts = []
    shapes = (
        ((-.94,-.2),(-1,.3),(-.61,.47),(-.55,.69),(-.18,.67),(-.17,1.),
         (.1,.95),(.3,.88),(.46,.56),(.42,.39),(.81,.37),(1.0,-.3)),
        ((-.94,-.2),(-.96,.72),(-.6,.68),(-.5,.45),(-.28,.47),(-.17,.94),
         (.58,1.05),(.76,.69),(.74,.33),(1.14,.38),(.98,-.5)),
        ((-.9,-.4),(-1.1,.51),(-.56,.67),(-.32,1),(.12,1.14),(.21,.51),
         (.24,.46),(.32,.74),(.54,.81),(.62,.53),(.92,.4),(.93,-.3)),
    )
    for i,(x,w,h) in enumerate(NIBBLES):
        u = w*(.65+.17*k)
        v = h*((.51 if i%2 else .27)+(.46 if i%2 else .71)*k*.5)
        shape = shapes[(i*5+1)%len(shapes)]
        if i in (1,3,4,6):
            shape = [(-a,b) for a,b in shape[::-1]]
        pts = [(x+a*u,-HALF+b*v) for a,b in shape[::-1]]
        path = ragged(pts,.42 if abs(x)<200 else 1.31,.213,SEED+713+i,False)
        cuts.append(path+[(path[-1][0],-HALF-10),(path[0][0],-HALF-10)])
    for i,shelf in enumerate(SHELVES):
        scale = ((.12,.78,1.),(.31,.5,1.),(.17,.45,1.))[i][k]
        pts = [(x,-HALF+scale*h) for x,h in reversed(shelf)]
        path = ragged(pts,.33,.247,SEED+814+i+k,False)
        cuts.append(path+[(path[-1][0],-HALF-4),(path[0][0],-HALF-4)])
    for i,(x,y,w,h) in enumerate(POCKETS):
        scale = (.91,.99,1.1)[k]
        shape = contour(x,y,w*scale,h*scale,sin(i*1.84),SEED+2150+i,13,.46)
        cuts.append(ragged(shape,.29,.195,SEED+1890+i+k))
    # Worn down to the first coat at a glancing angle. The upper
    # margin is lost across a larger area than the first and second pass.
    for i,x,y,w,h,heading in (
            (0,-34,-48.4,5.9,3.3,.69),(1,-17.8,-45.,4.1,5.8,-.72),
            (3,-5.,-46.,4.,4.1,-.47),
            (4,16.1,-43.8,6.1,2.9,-.13),(5,21.,-42.2,3.2,2.5,-.88),
            (6,-52,49.3,8.6,3.6,.4),(7,8.3,48.3,6.8,4.5,-.7)):
        d = (.46,.84,1.1)[k]
        border = contour(x,y,w*d,h*d,heading,SEED+6900+i,14,.34)
        cuts.append(ragged(border,.37,.185,SEED+7210+i+k))
    return cuts


def fracture_lace(k):
    """Small angular failures where the edges have already started to fray."""
    rnd = Random(SEED+307)
    cuts = []
    for x,y,w,h,n in WEAR:
        for j in range(n):
            u,v = (rnd.gauss(x,w),rnd.gauss(y,h))
            r = rnd.uniform(.19,1.16)**1.55
            theta = rnd.uniform(-1.75,1.3)
            m = rnd.randint(5,10)
            radius = r*(.6+.2*k)
            depth = rnd.random()
            if depth < (.23,.51,1.)[k]:
                loop = contour(u,v,radius*1.51,radius*.74,theta,SEED+j,m,.44)
                cuts.append(loop)
    return cuts


def abraded_tar(k):
    """Ragged bays exposing the earlier coats along the repair."""
    cuts = []
    for j,(offset,span,depth) in enumerate(TAR_LOSSES):
        side = j%2
        t = base.tar_edges(offset*.001)[side]*1000
        x = t+(-1 if side==0 else 1)*depth*.26
        a = .58+.22*k
        path = contour(x,offset,a*depth,a*span,.14,SEED+325+j,14,.39)
        cuts.append(ragged(path,1,.24,SEED+j))
    return cuts


def banks(k):
    # Sample more often where the lens can resolve a broken edge.
    step = (.96,.69,.31)[k]
    stations = []
    for lo,hi,dx in ((RUN[0],-235,7),(-235,45,step),(45,370,1.4),(370,RUN[1],7)):
        n = int((hi-lo)/dx)+1
        stations.extend(lo+(hi-lo)*i/n for i in range(n))
    stations.append(RUN[1])
    return ([(x,margin(x,-1,k)) for x in stations]+
            [(x,margin(x,1,k)) for x in reversed(stations)])


def gaps(k):
    """Sample straight in v for the joint, d for the tar. Do not project
    the crumbled joint back to a straight across-stripe line."""
    cuts = []
    for repair in (False,True):
        edges = [[],[]]
        count = 140 if repair else 366
        for i in range(count+1):
            offset = -.12 + .24*i/count if not repair else -.055+.11*i/count
            v = base.SLOT_V+offset
            limits = base.tar_edges(offset) if repair else base.joint_edges(v)
            for j,sign in enumerate((-1,1)):
                setback = ((1.1 if repair else 2.3)+k*1.12+
                           .93*grain(offset*1000,j,3.2,6)+.55*grain(offset*1000,j,.75,3+k))
                setback = max(1.58 if not repair else .36,setback)
                pos = limits[j]+.001*sign*setback
                x,y = (pos,offset) if repair else base.stripe_td(pos,v)
                edges[j].append((x*1000,y*1000))
        cuts.append(edges[1]+edges[0][::-1])
    return cuts


def peel_outline():
    pts = [(CX+x,CY+y) for x,y in LIP+HINGE]
    return ragged(pts,.18,.18,SEED+17)


# Secondary breaks in the stripe. Use a couched hinge in the original
# stripe and let only the loosest corner lift. End coordinates in mm.
CORNERS = (
    ((-77.7,-29.4),(-72.8,-34.7),.74,
      ((-81,-29),(-79,-31),(-78.3,-32.2),(-76.8,-32.3),(-75.8,-34.1),
       (-72.8,-34.7),(-72.3,-33.6),(-72.5,-32.4),(-71.2,-31.8),
       (-72.1,-28.2),(-75,-27.4),(-77.6,-28.2))),
    ((-64.3,10.3),(-57.1,13.7),.388,
      ((-67,11),(-66,7),(-63,8),(-60,7),(-58.4,9.7),(-57,11),
       (-57.1,13.7),(-60.3,12.5),(-62.2,15.3),(-64.2,14),(-64.3,12))),
    ((-3.5,-33.1),(-9.6,-36.5),.835,
      ((-9.6,-36.5),(-7.6,-37.4),(-6.7,-37.2),(-6,-38),(-3.3,-36.3),
       (-2.9,-36.6),(-.2,-35.1),(-1.4,-32.),(-4.1,-31.6),(-6.1,-32.3),
       (-7.65,-31.7),(-7.5,-34.1),(-9,-34.4))),
    ((10.3,-24.7),(12,-20.1),.69,
      ((7.2,-23.7),(10,-25.6),(12.6,-25.4),(12.9,-23),(11.8,-22.7),
       (12,-20.1),(10,-20.8),(9.6,-21.4),(7.1,-22.6))),
    ((21.4,-8.),(29.1,-12.2),.44,
      ((17.6,-10.1),(21.2,-11.4),(25.6,-10.3),(26.,-11.7),(27.1,-11.1),
       (29.1,-12.2),(28.3,-8.7),(26.2,-7.6),(26.2,-4.5),(24.7,-4.4),
       (23.1,-3.1),(19.4,-4.2))),
)


def buckle_outline(j,loss):
    (x,y),(tx,ty),lift,loop = CORNERS[j]
    path = ragged(loop,.285,.20,SEED+6600+j)
    if not loss:
        return path
    # Tuck the fixed end under the succeeding coat. Leave a variable
    # width fissure on the opposite side, opening into the grain.
    edge = []
    dx,dy = tx-x,ty-y
    for u,v in path:
        q = ((u-x)*dx+(v-y)*dy)/(dx*dx+dy*dy)
        gap = -.054+.136*smooth(.03,.49,q)+.059*grain(u,v,1.65,5)
        edge.append((u+(u-x)*gap,v+(v-y)*gap))
    return edge


def buckles(coll,mats):
    g = Stock()
    for j,((x,y),(tx,ty),lift,loop) in enumerate(CORNERS):
        path = buckle_outline(j,False)
        dx,dy = tx-x,ty-y
        inside = stipple((x-9,x+9,y-9,y+9),.48,SEED+6607+j)
        cuts = []
        if j==2:
            cuts = [stroke(((-8.1,-38),(-7.1,-35.9),(-7.3,-35.36),(-6.2,-34.9)),.34,SEED+68)]
        pts,tris,edges = cut(path,cuts,inside)
        norm = boundary_normals(pts,edges)
        top,bevel,basev = [],{},[]
        for i,(u,v) in enumerate(pts):
            q = ((u-x)*dx+(v-y)*dy)/(dx*dx+dy*dy)
            q = clamp(.22+.78*q+.061*grain(u,v,2.4,j))
            z = skin(u,v,2)-.039+lift*(.67*q**1.9+.33*q**4.7)
            top.append(g.vertex(u,v,z))
            thick = .375+.14*grain(u,v,1.27,j)
            basev.append(g.vertex(u,v,z-thick-max(0.,.104-.31*q)))
            if i in norm:
                a,b,length = norm[i]
                bevel[i] = g.vertex(u+a*min(.04,.08*length),v+b*min(.04,.08*length),z-.055)
        key = ('Old','Line','Line','Old','Line')[j]
        for a,b,c in tris:
            g.face((top[a],top[b],top[c]),key,True)
            g.face((basev[c],basev[b],basev[a]),'Under',True)
        for a,b in edges:
            g.face((top[b],top[a],bevel[a],bevel[b]),'Dry edge')
            g.face((bevel[b],bevel[a],basev[a],basev[b]),'Under')
    obj = g.finish('Loose corners',coll,mats)
    weather(obj,2)
    return obj


def losses(k,outline):
    cuts = gaps(k)+edge_losses(k)+fracture_lace(k)+abraded_tar(k)
    for i,(x,y,r) in enumerate(PINHOLES):
        d = r + (.0,.16,.4)[k]
        if i in DRAGGED_PITS:
            # Scalloped leading pit. The next pass of a wheel dragged
            # off a little more of the skin in the direction of travel.
            side = DRAGGED_PITS[i]
            poly = contour(x,y,d,.72*d,sin(i*19),SEED+i,11,.46)
            cuts.append(ragged(poly,.4,.25,SEED+73+i))
            if k:
                short = .34*k
                cuts.append(contour(x+side*d,y-.39*d,d*short,d*.62,-.56*side,SEED+614+i,9,.42))
        else:
            cuts.append(contour(x,y,(.86+.68*abs(sin(i)))*d,(.63+.31*cos(i))*d,sin(i*19),SEED+i,9+i%8,.29))
    if k == 2:
        cuts.extend(buckle_outline(j,True) for j in range(len(CORNERS)))
        # Negative of the sheet which lifted. Tuck its heel under intact paint.
        missing = []
        for x,y in outline:
            dx = x-CX
            dy = y-CY
            r = smooth(31,17,dy)*(.96+.74*grain(x,y,2.7,16))
            r += smooth(-24,-33,dx)*(.86+.51*grain(x,y,.81,11))
            missing.append((x+r*dx/21,y-r*(1-dy/16)-.84*smooth(19,32,dy)))
        cuts.append(missing)
        for i,(x,y) in enumerate(BUBBLES):
            r = .29+.115*cos(i*17)
            cuts.append(contour(x,y,r,.8*r,i,SEED+i+31,10))
        for i,chain in enumerate(CRACKS):
            cuts.append(stroke(chain,.79 if i<4 else .4,SEED+230+i))
        for i,(x,y,r,a) in enumerate(IMPACTS):
            chain = [(x+r*cos(a+j*.32)*(1+.18*sin(j*6.89)),y+.74*r*sin(a+j*.32)*(1+.26*sin(j*2.5))) for j in range(15)]
            if i:
                cuts.append(stroke(chain,.54,SEED+330+i))
            else:
                cuts.append(stroke(chain[:7],.41,SEED+330))
                cuts.append(stroke(chain[8:12],.25,SEED+331))
                cuts.append(stroke([chain[4], (-109.7,-9.9),(-111.4,-10.45)],.35,SEED+332))
        for i,(x,y,w,h,theta,lift) in enumerate(SCALES):
            cuts.append(contour(x+sin(theta)*h*.12,y-cos(theta)*h*.12,w*.542,h*.53,theta,SEED+404+i,9+i%6,.27))
    if k == 1:
        cuts.append(ragged([(-62,-19),(-56,-27),(-51,-27),(-40,-32),(-38,-31),
                            (-32,-33),(-24,-30),(-15,-27),(-13,-20),(-28,-22),
                            (-33,-17),(-42,-22),(-61,-15)],.54,.27,SEED+221))
    return cuts


def skin(x,y,k):
    fade = smooth(0,120,min(x-RUN[0],RUN[1]-x))
    # Loose sand exposed by abrasion gives a few small asperities over
    # a broader undulating bed. Keep the flat runs comparatively quiet.
    broken = .64+.48*grain(x,y,16,1)
    dz = .081*grain(x,y,7,2)+broken*(.068*grain(x,y,2,9)+.049*grain(x,y,.77))
    if k == 2:
        for j,(a,b,w,h) in enumerate(RIDGES):
            if abs(x-a)<w:
                t = (y-b+.025*(x-a)+.26*sin(.27*x)+.38*grain(x,y,6,8))/h
                if abs(t)<1:
                    dry = smooth(-.38,.23,grain(x,y,4.7,13))
                    ridge = (.028+.066*dry)
                    if j == 0:
                        ridge *= .18+.56*smooth(.23,-.31,grain(x,y,2.3,1))
                    dz += ridge*(1-t*t)**2*(1-((x-a)/w)**2)
        if abs(y)>41:
            crease = smooth(42,49.5,abs(y)+grain(x,y,1.72)*2.5)
            dz -= (.13+.18*grain(x,y,8,3))*crease
    if k == 2 and -146 < x < -70:
        # Abrasion around the shallow group of pits. Grind the glaze
        # down toward the older white in the most polished stretches.
        q = 0.
        for a,b,w,h in ABRASIONS:
            q = max(q,1.-((x-a)/w)**2-((y-b+.17*(x-a))/h)**2)
        dz -= .043*q*q*(1.+.54*grain(x,y,3.35,2))
    if y < -41 and -155 < x < 35:
        # Wind and tyres grind the exposed ends of the film down almost
        # to the previous coat. Let shallow patches survive between them.
        drag = smooth(-41,-50,y)*smooth(-155,-122,x)*smooth(35,27,x)
        dz -= (.14,.14,.16)[k]*drag*smooth(-.26,.34,grain(x,y*1.64,5.3,k))
        pressure = smooth(-38.,-49.44,y)*smooth(-.34,.35,grain(x,y,5.9,2))
        dz -= pressure*(.28,.265,.334)[k]
    z = max((.106,.26,.43)[k],COATS[k]+fade*dz*(.60+.20*k))
    # A shallow run of wheel abrasion continues under the narrow point.
    # It leaves a thin shelf of old chalk catching a sliver of sunlight.
    if k==2 and -76<x<-52 and -24<y<3:
        u = x+65.84-.162*(y+18.)+.74*grain(x,y,3.3,27)
        reach = smooth(5.83,2.17,abs(u))*smooth(-24,-18,y)*smooth(3,-3,y)
        floor = .447+.024*max(0.,y+18.7)+.024*grain(x,y,1.63,6)
        z -= reach*max(0.,z-floor)
    return z


def fill_points(k):
    pts = stipple((RUN[0],RUN[1],-49,49),14,SEED+35*k)
    pts += stipple((-230,410,-50,50),7.1,SEED+41+k)
    if k == 2:
        # Concentrate the survey around the narrow plane of focus. Far
        # side sits several cm behind it, but all cut contours survive.
        pts += stipple((-133,39,-50,9),.78,SEED+112)
        pts += stipple((-187,-133,-50,9),1.38,SEED+114)
        pts += stipple((-187,54,9,50),1.46,SEED+115)
    else:
        pts += stipple((-187,54,-50,50),(4.3,3.9)[k],SEED+110+k)
    if k < 2:
        pts += stipple((-138,28,-50,-41),.72,SEED+135+k)
    if k == 2:
        # Sample the little banks either side of the lift more closely.
        for i,box in enumerate(((-87,-61,-36,-4),(-12,20,-41,-16))):
            pts += stipple(box,.53,SEED+119+i)
        pts += stipple((128,236,-49,44),2.17,SEED+122)
    elif k==1:
        for chain in CRACKS:
            pts.extend(ragged(chain,.56,.15,SEED+155,False))
    return pts


def boundary_spacing(pts,edges):
    """Clearance across a fissure, for controlling the radius of the rolled edge."""
    from mathutils.kdtree import KDTree
    samples = []
    for j,(a,b) in enumerate(edges):
        u,v = pts[a]
        dx,dy = pts[b][0]-u,pts[b][1]-v
        n = int(hypot(dx,dy)/.18)+1
        samples.extend(((u+dx*i/n,v+dy*i/n,0),j) for i in range(n))
    tree = KDTree(len(samples))
    for point,j in samples:
        tree.insert(point,j)
    tree.balance()
    result = {}
    for i,_ in edges:
        x,y = pts[i]
        size = .43
        for _,j,distance in tree.find_range((x,y,0),size):
            a,b = edges[j]
            if i==a or i==b:
                continue
            u,v = pts[a]
            dx,dy = pts[b][0]-u,pts[b][1]-v
            t = clamp(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy))
            size = min(size,hypot(u+t*dx-x,v+t*dy-y))
        result[i] = size
    return result


def boundary_normals(pts,edges):
    # CCW top faces put the outside to the right along both rims and voids.
    vectors = {}
    for a,b in edges:
        u,v = pts[a]
        x,y = pts[b]
        length = hypot(x-u,y-v)
        for i in (a,b):
            dx,dy,scale = vectors.get(i,(0,0,1))
            vectors[i] = dx+(y-v)/length,dy+(u-x)/length,min(scale,length)
    return vectors


def coat(k,outline,coll,mats):
    pts,tris,edges = cut(banks(k),losses(k,outline),fill_points(k))
    g = Stock()
    key = ('Size','Old','Line')[k]
    cutmat = ('Size','Under','Dry edge')[k]
    rim = boundary_normals(pts,edges)
    for i,(x,y) in enumerate(pts):
        z = skin(x,y,k)
        if i in rim:
            z -= smooth(0,35,min(x-RUN[0],RUN[1]-x))*(.045+.042*grain(x,y,.47,3))
        g.vertex(x,y,z)
    for f in tris:
        g.face(f,key,True)
    # The lower edge cuts into the preceding coat. First wash enters
    # the concrete by 35 microns. Keep the two butt joints open.
    spacing = boundary_spacing(pts,edges) if k else {}
    foot,fillet = {},{}
    for i,(dx,dy,length) in rim.items():
        x,y = pts[i]
        taper = smooth(0,.5,min(x-RUN[0],RUN[1]-x))
        foot[i] = g.vertex(x,y,(-.035,.102,.275)[k])
        z = g.v[i][2]*1000
        if k and taper:
            bevel = min(.134 if k==2 else .073,length*.23,spacing[i]*.28)
            bevel *= taper*(.79+.57*grain(x,y,.84,17))
            bevel = min(bevel,.82*(z-g.v[foot[i]][2]*1000))
            fillet[i] = g.vertex(x+dx*bevel*.51,y+dy*bevel*.51,z-bevel*.75)
        else:
            fillet[i] = i
    for a,b in edges:
        if pts[a][0] == pts[b][0] and pts[a][0] in RUN:
            continue
        if k:
            corners = tuple(dict.fromkeys((b,a,fillet[a],fillet[b])))
            if len(corners)>2:
                g.face(corners,key)
        g.face((fillet[b],fillet[a],foot[a],foot[b]),cutmat)
    obj = g.finish(('First wash','Old white','Guide stripe')[k],coll,mats)
    weather(obj,k)
    return obj


def lip_z(x,y):
    dx,dy = x-CX,y-CY
    radius = hypot(dx,dy)
    front = LIP_SWEEP*dx*dx if dx>0 else max(0,-dx*.248-.32)
    q = clamp((32.5-dy)/(32.5-front))
    left = .523+.477*smooth(-34,0,dx)
    right = 1-.905*smooth(3,24,dx)
    lift = ((1-LIP_MIX)*q**1.56+LIP_MIX*q**LIP_POWER) * left * right
    # The two outer tongues twist independently where the film has split.
    # Pinch the far end of each tear back to the continuous heel.
    fold = smooth(-49.3,-48.6,x-.123*(y+29))*smooth(-16,-26,y)
    fold *= smooth(-42,-48,x)
    step = smooth(-28.6,-27.8,x-.17*(y+31))*smooth(-13,-27,y)
    step *= smooth(-15,-25,x)
    dz = (.132*grain(x+.32*y,y*.38,3.8,5)+.085*grain(x,y,1.1,5)
          +.045*grain(x,y,.39,2))
    z = Z-.066+(CREST-Z+.066)*lift + smooth(0,2,radius)*dz
    z += .37*fold-.32*step
    # A short, harder bend where the left tongue narrows to a point.
    z += (.41*smooth(-51,-63,x)-.147*smooth(-65,-70,x))*smooth(-12,-24,y)
    # The two faces bow differently. The smaller tongue turns up more
    # sharply across the crack, giving a grazing line a short way back.
    z += .28*smooth(-48.1,-49.3,x)*smooth(-59,-54,x)*smooth(-15,-25,y)
    z += (.157*grain(x,y,1.92,12)+.066*grain(x,y,.73,8))*smooth(.2,3.4,radius)*smooth(9,1,dy-front)
    z -= .13*smooth(-54,-39,x)*smooth(-22,-32,x)*smooth(2,4,dy)*smooth(13,6,dy)
    return min(z, CREST-.018*clamp(radius))


def film_weather(obj,pts,rim,heights):
    """Old fractures collect ochre, recent ones expose fresh white binder.
    Distance in mm from the free edge, holes or split, in the unrolled film."""
    from mathutils.kdtree import KDTree
    tree = KDTree(len(rim))
    for i in rim:
        tree.insert((*pts[i],0),i)
    tree.balance()
    attrs = obj.data.attributes.new('PAINT_skin','FLOAT_VECTOR','POINT')
    for i,(x,y) in enumerate(pts):
        _,j,d = tree.find((x,y,0))
        soft = grain(x,y,2.68,21)
        fresh = smooth(1.,2.56,heights[i])*smooth(3.93,.26,d+soft*1.32)
        # Worn high spots on the upper surface, interrupted by silt
        # and losses. The same smear reaches across the two tears.
        lean = y+.106*(x+44.)
        band = smooth(-10.,-19.,lean)*smooth(-28.,-22.,lean)
        drag = smooth(-.38,.26,grain(x*.67,y,4.7,22)+.68*soft)
        fresh = max(fresh,band*(.22+.77*drag)*smooth(-15,-31,x))
        soil = smooth(3.8,.61,d)*smooth(3.68,1.08,heights[i])
        soil *= smooth(-.23,.47,grain(x,y,3.22,7)+.35*grain(x,y,.84,31))
        bruise = smooth(1.6,.08,d)*smooth(-.1,.42,soft+.43*grain(x,y,1.06,17))
        attrs.data[i].vector = fresh,.81*soil,.84*bruise


def curl(outline,coll,mats):
    """Intact film at the foot, thinning into two torn laminations."""
    g = Stock()
    field = stipple((CX-33,CX+29,CY,CY+35),.44,SEED+9)
    splits = [stroke(path,width,SEED+seed) for path,width,seed in FILM_SPLITS]
    for i,(x,y,r) in enumerate(FILM_PITS):
        splits.append(contour(x,y,r,r*.67,sin(i),SEED+94+i,11,.32))
    # A pinched group of losses either side of the larger tears.
    holes = Random(SEED+2584)
    for x,y,w,h,n in [(-64.5,-23.1,1.74,.4,6),(-52.4,-18.1,1.7,1.3,5),
                      (-46,-25.8,.88,.83,3),(-41.1,-22.,.81,1.57,7),
                      (-30.6,-26.6,.71,.58,4),(-17.1,-16.7,2.8,2.1,11)]:
        for j in range(n):
            r = holes.uniform(.12,.46)
            splits.append(contour(holes.gauss(x,w),holes.gauss(y,h),r,r*holes.uniform(.48,1.),
                                  holes.uniform(-2.,1.),holes.randrange(99999),7,.35))
    pts,tris,edges = cut(outline,splits,field)
    rim = {i for e in edges for i in e}
    under = []
    heights = [lip_z(x,y) for x,y in pts]
    # A shallow roll on the edges of the split catches the sun even when
    # the fracture itself narrows to a hairline.
    for i in rim:
        x,y = pts[i]
        rise = smooth(-19,-11,y)*smooth(-3,-9,y)*smooth(-5,-17,x)
        heights[i] += rise*(.13+.12*grain(x,y,2.18,3))
    for (x,y),z in zip(pts,heights):
        g.vertex(x,y,z)
    for i,(x,y) in enumerate(pts):
        thickness = .466+.205*grain(x,y,2.1,6)+.132*grain(x,y,.53,9)
        if i in rim:
            thickness -= .069+.094*grain(x,y,3.45,21)
        thickness = max(.281,min(.607,thickness))
        under.append(g.vertex(x,y,heights[i]-thickness))
    for a,b,c in tris:
        g.face((a,b,c),'Curl',True)
        g.face((under[c],under[b],under[a]),'Under',True)
    side = {}
    for i in sorted(rim):
        x,y = pts[i]
        z = heights[i]
        dz = z - g.v[under[i]][2]*1000.
        y2 = y-.043-.073*grain(x,y,.72)
        side[i] = [i,g.vertex(x,y2,z-dz*.16),
                   g.vertex(x,y2+.005+.046*grain(x,y,.78),z-dz*(.55+.36*grain(x,y,.51))),
                   under[i]]
    for a,b in edges:
        u,v = side[a],side[b]
        for k,m in enumerate(('Curl','Primer','Under')):
            g.face((v[k],u[k],u[k+1],v[k+1]),m)
    obj = g.finish('Lifted film',coll,mats)
    film_weather(obj,pts,rim,heights)
    return obj


def lip_trace(x):
    """Position of the front fracture, ignoring sub-grain grit."""
    u = x-CX
    for (a,b),(c,d) in zip(LIP,LIP[1:]):
        if a<=u<=c:
            return CY+b+(d-b)*(u-a)/(c-a)
    return CY+12.


def lamination(coll,mats):
    """Where the primer came with the upper coat, scraps are starting to
    separate from its torn section. Roll a thin strip under, opening small
    pockets. Last two rings bury in the parent film."""
    g = Stock()
    rnd = Random(SEED+246)
    for x1,x2,reach,sag,peak in DELAM:
        rows = []
        count = round((x2-x1)/.163)
        for i in range(count+1):
            t = i/count
            x = x1+(x2-x1)*t
            y = lip_trace(x)
            z = lip_z(x,y)
            # Sheared remnants of primer. A long thin ledge on the left,
            # a deeper twist with an abrupt torn corner under the crest.
            end = min(t/peak,(1-t)/(1-peak))
            if reach > 1.:
                end = (.28*smooth(.0,.19,t)+.72*smooth(.32,.78,t))*smooth(.96,.83,t)
                end *= 1.-.67*smooth(.41,.48,t)*smooth(.6,.51,t)
            elif x1 < -58 and reach>.5:
                end = smooth(.03,.31,t)*smooth(.88,.72,t)*(.95+.33*grain(x,y,1.2,12))
            gap = (.09+.91*end)*(.8+.67*grain(x,y,1.25)+.36*grain(x,y,.55))
            step = gap*reach+rnd.uniform(-.08,.085)
            forward = sag*(.19+end*.81)*(.94+.38*grain(x,y,1.2)+.19*grain(x,y,.48))
            if reach > 1:
                # Only one end of the tear turns back under the film.
                step *= 1.-.91*smooth(.57,.89,t)
                forward += .14*grain(x,y,.35,21)
            step *= 1.15
            forward *= .87+.45*grain(x,y,1.8,2)
            down = max(.061,.128+.127*grain(x,y,.78)+.09*grain(x,y,.3))
            anchors = ((-step,z-.354-forward),(.31-step*.28,z-.41-forward*.81),
                       (.81,lip_z(x,y+.81)-.429-forward*.25),
                       (1.35,lip_z(x,y+1.35)-.336),
                       (2.1,lip_z(x,y+2.1)-.231))
            up = [g.vertex(x,y+d,h) for d,h in anchors]
            bottom = [g.vertex(x,y+d+.042,h-down) for d,h in anchors]
            rows.append(up+bottom[::-1])
        for a,b in zip(rows,rows[1:]):
            for j,mat in enumerate(('Cut','Old','Under','Under','Under',
                                    'Under','Under','Under','Under','Primer')):
                m = (j+1)%len(a)
                g.face((a[j],b[j],b[m],a[m]),mat,j in (1,2,6,7,8))
        g.face(rows[0],'Under')
        g.face(rows[-1][::-1],'Under')
    return g.finish('Separating primer',coll,mats)


def teeth(g,x,y,z,r,rng,mat,normal):
    # Fine angular inclusions. Two opposed crowns, one embedded, one
    # protruding from the paint. Build in the actual local tangent plane.
    n = rng.choice((4,5,5,6,7))
    center = Vector((x,y,z))
    s = Vector((1,.0,.0)).cross(normal)
    if s.length < .1:
        s = Vector((0,1,0)).cross(normal)
    s.normalize()
    t = normal.cross(s)
    a = rng.uniform(0.,2*pi)
    u,v = s*cos(a)+t*sin(a),t*cos(a)-s*sin(a)
    slim = rng.uniform(.48,1.)
    height = rng.uniform(.43,1.18)*r
    corners = []
    for j in range(n):
        q = (j+rng.uniform(-.27,.27))*2*pi/n
        scale = rng.uniform(.72,1.29)*r
        xy = u*(scale*cos(q))+v*(slim*scale*sin(q))
        corners.append(g.vertex(*(center+xy+normal*(height*rng.uniform(-.16,.46)))))
    head = g.vertex(*(center+normal*height+u*(.21*r)))
    foot = g.vertex(*(center-normal*(.86*r)-v*(r*.23)))
    for j in range(n):
        g.face((corners[j-1],corners[j],head),mat)
        g.face((corners[j],corners[j-1],foot),mat)


def support_tree(obj):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons([v.co*1000 for v in obj.data.vertices],
                                [p.vertices[:] for p in obj.data.polygons])


def adherents(coll,mats,exposed,lower):
    """A few patches of concrete stuck to the lifted film, biggest near
    its sharp left edge. Cast onto the skin so each grain is half buried."""
    rng = Random(SEED+23112)
    g = Stock()
    occupied = []
    field = ((-66.1,1.22,18),(-63.3,.42,14),(-60.7,1.8,51),
             (-53.7,.92,33),(-50.1,.91,26),(-46.3,.87,15),
             (-42.4,.6,14),(-39.9,1.2,21),(-33.6,.67,14),(-31.3,.53,11),
             (-29.6,.76,17),(-26,1.26,26),(-19.9,1.65,32))
    for group,(x,dx,count) in enumerate(field):
        for i in range(count):
            r = rng.uniform(.20,.55)**2
            if i==0 and group in (2,4,5,7,12):
                r = rng.uniform(.3,.43)
            for _ in range(26):
                u = rng.gauss(x,dx)
                y = lip_trace(u)
                if i%5 in (0,2):
                    # Traces on the broken cross section.
                    z = lip_z(u,y)-rng.uniform(.12,.49)
                    p,n,_,_ = exposed.ray_cast((u,y-1.15,z),(0,1,0),1.55)
                    if p is None or p.z+r>3.975 or n.y>-.53:
                        continue
                else:
                    v = y+rng.uniform(-.54,1.24)
                    p,n,_,_ = lower.ray_cast((u,v,.0),(0,0,1),4.)
                    if p is None:
                        p,n,_,_ = exposed.ray_cast((u,v,.0),(0,0,1),4.)
                    if p is None or n.z>-.21 or p.z < .93+r:
                        continue
                if all((p-q).length_squared > (.94*(r+s))**2 for q,s in occupied):
                    occupied.append((p,r))
                    break
            else:
                continue
            mat = rng.choices(('Primer','Under','Flint','Grey','Quartz','Stone','Ochre'),
                              weights=(2,2,2,1.2,3.3,1,.92))[0]
            teeth(g,*p,r,rng,mat,n)
    return g.finish('Fines locked in primer',coll,mats)


def chip_shell(g,pts,x,y,top,thick,mat,back,seed):
    """An asymmetric dry scale with blunt as well as freshly sheared sectors."""
    rnd = Random(seed)
    n = len(pts)
    centers = g.vertex(x,y,top(x,y)+.015),g.vertex(x,y,top(x,y)-thick)
    loops = []
    for j,(s,dz) in enumerate(((.57,.0),(.94,.01),(1.,.19),(.98,.80),(.91,1.))):
        row = []
        for u,v in pts:
            q = s+rnd.uniform(-.025,.025)
            a,b = x+(u-x)*q,y+(v-y)*q
            row.append(g.vertex(a,b,top(a,b)-thick*dz+rnd.uniform(-.022,.022)))
        loops.append(row)
    for i in range(n):
        j = (i+1)%n
        g.face((centers[0],loops[0][i],loops[0][j]),mat,True)
        for k,(a,b) in enumerate(zip(loops,loops[1:])):
            finish = mat if k<2 else ('Cut' if k==2 else back)
            g.face((a[j],a[i],b[i],b[j]),finish,k==0)
        g.face((centers[1],loops[-1][j],loops[-1][i]),back)


def attached_scales(coll,mats):
    g = Stock()
    for i,(x,y,w,h,a,lift) in enumerate(SCALES):
        pts = contour(x,y,w*.50,h*.50,a,SEED+404+i,9+i%6,.27)
        pts = ragged(pts,.5,.11,SEED+101+i)
        def top(u,v):
            q = clamp(.4+((u-x)*sin(a)-(v-y)*cos(a))/h)
            return .812 + lift*q*q + .07*grain(u,v,1.2,i)
        chip_shell(g,pts,x,y,top,.455,'Line' if i%3 else 'Old','Under',SEED+318+i)
    return g.finish('Scales in place',coll,mats)


def split_shard(g,outline,x,y,thick,tilt):
    """Two unequal portions of a crushed scale. Its thinner half is
    turned over, with a trace of chalk still on the dusty back."""
    # A notch bitten into the corner nearest the lens with a narrow
    # shear continuing across the fragment to separate it in two.
    slit = ((2.9,-55.2),(5.3,-54.92),(5.85,-53.71),(6.61,-53.51),
            (6.32,-52.75),(6.64,-52.1),(6.38,-51.4),(7.01,-50.31),(8.9,-48.34))
    notch = ((6.18,-56.6),(7.43,-55.6),(6.98,-54.18),
             (6.52,-54.34),(6.24,-53.18),(5.76,-53.85))
    gaps = [stroke(slit,.598,SEED+5221),ragged(notch,.22,.12,SEED+5288)]
    field = stipple((2.,10.,-57.,-46.),.45,SEED+7011)
    pts,tris,edges = cut(outline,gaps,field)
    norm = boundary_normals(pts,edges)
    # Label connected sectors on the two banks of the shear.
    halves = list(range(len(pts)))
    def root(i):
        while halves[i] != i:
            i = halves[i]
        return i
    for a,b,c in tris:
        halves[root(a)] = root(c)
        halves[root(b)] = root(c)
    polished = root(max(range(len(pts)),key=lambda i:pts[i][0]))
    upper,lower,edge = [],[],{}
    for i,(u,v) in enumerate(pts):
        old = root(i)==polished
        q = smooth(6.95,4.62,u) if not old else smooth(-50.2,-54.,v)
        h = thick*(.87 if old else 1.)+.06*grain(u,v,.67,2)
        z = h-.06+(.28 if old else tilt*.76)*q**1.8
        if old:
            u+=.18
            v+=.22
        upper.append(g.vertex(u,v,z))
        lower.append(g.vertex(u,v,z-h))
        if i in norm:
            a,b,length = norm[i]
            w = min(.042,.15*length)
            edge[i] = g.vertex(u+a*w,v+b*w,z-.05)
    for a,b,c in tris:
        g.face((upper[a],upper[b],upper[c]),'Grey' if root(a)==polished else 'Old',True)
        g.face((lower[c],lower[b],lower[a]),'Under')
    for a,b in edges:
        g.face((upper[b],upper[a],edge[a],edge[b]),'Dry edge')
        g.face((edge[b],edge[a],lower[a],lower[b]),'Under')


def loose_chips(coll,mats):
    g = Stock()
    rnd = Random(SEED+1011)
    rubbed = set(COLD_CHIPS)
    orientation = Random(SEED+763)
    for i,(x,y,w,h,a) in enumerate(CHIPS):
        if i<11 or i>=16:
            a += orientation.uniform(0.,2*pi)
        corners = (4+i%4) if i in (1,2,4,7,8,10,16,18,19,20,23,26) else 9+i%6
        pts = contour(x,y,w*.50,h*.50,a,SEED+770+i,corners,.31)
        if i==9:
            pts = [(x+(u*w*cos(a)-v*h*sin(a))*.5,y+(u*w*sin(a)+v*h*cos(a))*.5)
                   for u,v in SHARD]
        pts = ragged(pts,.56,.13,SEED+410+i)
        thick = rnd.uniform(.24,.48)
        tilt = rnd.uniform(.035,.14)
        if i in (7,9,16,19,25):
            tilt = min(.72,h*orientation.uniform(.17,.40))
        # Seat a length of the back, not just a point at one corner.
        def top(u,v):
            q = clamp(.246+((u-x)*sin(a)-(v-y)*cos(a))/h)
            return thick-.048 + q*tilt + .054*grain(u,v,.6)
        mat = rnd.choice(('Line','Old','Dry edge','Cut'))
        if i==9:
            split_shard(g,pts,x,y,thick,tilt)
            continue
        back = 'Grey' if i in rubbed else 'Under'
        if i in rubbed and i%2:
            mat,back = back,mat
        chip_shell(g,pts,x,y,top,thick,mat,back,SEED+711+i)
    return g.finish('Dislodged chips',coll,mats)


def grains(coll,mats,bed):
    g = Stock()
    rnd = Random(SEED+132)
    for i,(x,y) in enumerate(GRIT):
        r = rnd.uniform(.21,.58)
        pts = contour(x,y,r,r*.82,rnd.random(),SEED+870+i,8)
        z = max((p.z for t in bed if (p:=t.ray_cast((x,y,5),(0,0,-1))[0])),default=0.)
        def top(u,v):
            return z+(.18 if i in (3,7,9) else .36)*r-.21*hypot(x-u,y-v)+.044*grain(u,v,.29,i)
        chip_shell(g,pts,x,y,top,.65*r,'Stone' if i%3 else 'Ochre','Umber',SEED+831+i)
    return g.finish('Embedded aggregate',coll,mats)


def wash_residue(coll,mats,tree):
    """Granular traces of the first coat embedded beside the worn margin."""
    rnd = Random(SEED+987)
    g = Stock()
    occupied = []
    for x,y,s,t,n in RESIDUE:
        for i in range(n):
            r = rnd.uniform(.175,.84)**1.28
            for attempt in range(50):
                u,v = rnd.gauss(x,s),rnd.gauss(y,t)
                if v < -55 or tree.ray_cast((u,v,4),(0,0,-1))[0]:
                    continue
                if all(hypot(u-a,v-b)>1.18*(c+r) for a,b,c in occupied):
                    occupied.append((u,v,r))
                    break
            else:
                continue
            pts = contour(u,v,r*1.39,r*.83,rnd.uniform(-.9,.9),rnd.randrange(200000),rnd.randint(6,10),.41)
            mat = rnd.choice(('Old','Size','Line','Dry edge','Under'))
            h = rnd.uniform(.07,.235)
            def top(a,b):
                return h+.036*grain(a,b,.46)-.038*hypot(a-u,b-v)/r
            chip_shell(g,pts,u,v,top,h+.064,mat,'Size',rnd.randrange(200000))
    return g.finish('Remnants of first coat',coll,mats)


def torn_bed(coll,mats,bed):
    """Slivers of the old wash caught at the mouths of the two tears.
    Seat them on whichever layer is left. Use the exposed slopes to
    pick up a little cool sky under the overhang."""
    rnd = Random(SEED+2173)
    g = Stock()
    occupied = []
    for x,d,s,t,n,lead in CAVITY:
        for i in range(n):
            r = rnd.uniform(.22,.66)**1.61 if i or n<8 else rnd.uniform(.61,.92)
            if lead and i == 0:
                r = lead
            w = r*rnd.uniform(.3,.92)
            for attempt in range(160):
                u = rnd.gauss(x,s)
                v = lip_trace(u)-rnd.gauss(d,t)
                if all(hypot(u-a,v-b)>1.42*(c+r) for a,b,c in occupied):
                    occupied.append((u,v,r))
                    break
            else:
                continue
            z = max((hit.z for tree in bed if (hit:=tree.ray_cast((u,v,4),(0,0,-1))[0])),default=0)
            pts = contour(u,v,r*1.43,w,rnd.uniform(-1.37,1.37),rnd.randrange(500000),rnd.randint(6,10),.43)
            mat = rnd.choice(('Old','Size','Cut','Ochre','Under','Dry edge'))
            h = min(.25,.23*r)+.05
            lift = r*rnd.uniform(.14,.435)
            def top(a,b):
                return z+h+.056*grain(a,b,.55)+lift*clamp(.41+(b-v+.4*(a-u))/r)
            chip_shell(g,pts,u,v,top,h+.46*lift+.053,mat,'Size',rnd.randrange(500000))
    # A splinter of primer still pinched in the bed just inside the lip.
    # Tip up its back to present a small broken face to the sky.
    path = ((-35.8,-30.42),(-35.1,-31.4),(-34.4,-31.22),(-33.9,-31.65),
            (-32.25,-31.93),(-32.54,-31.1),(-32.11,-30.23),
            (-33.42,-30.05),(-33.52,-29.62),(-34.55,-30.21))
    outline = ragged(path,.241,.18,SEED+2024)
    def resting(a,b):
        return max((p.z for t in bed if (p:=t.ray_cast((a,b,5),(0,0,-1))[0])),default=0.)
    basez = resting(-34.,-31.27)
    def catch(a,b):
        q = smooth(-31.51,-29.48,b+.16*(a+34.))
        return basez+.142+.787*q+.076*grain(a,b,.74)
    chip_shell(g,outline,-33.95,-30.75,catch,.242,'Primer','Size',SEED+1010)
    # A second patch came apart within the oldest coat. Its two sides
    # have curled out of the bed by unequal amounts. Bury the lower
    # edge of each remnant, leaving the full gap above their torn ends.
    scraps = (
        (-55.8,-26.92,-.13,.43,'Size',
            ((-2.48,-.37),(-1.62,-.91),(-1.18,-.73),(-.34,-1.32),(.8,-.59),
             (2.19,-.74),(2.54,.43),(1.76,.29),(1.25,.58),(.96,.31),
             (.49,1.13),(-.62,1.42),(-1.56,.62))),
        (-53.3,-28.23,-.21,.31,'Quartz',
            ((-1.38,-.1),(-.53,-.38),(.34,-.69),(.67,-.37),(1.27,-.52),
             (1.12,.17),(.23,.64),(-.38,.23),(-.89,.49))),
        (-46.16,-28.17,-.47,.46,'Old',
            ((-1.48,-.79),(-.34,-.7),(.14,-.97),(.64,-.31),(1.24,-.04),
             (1.12,.65),(.32,.51),(-.35,.94),(-1.13,1.05),(-.81,.43))),
    )
    for j,(u,v,tilt,lift,mat,trace) in enumerate(scraps):
        border = ragged([(u+a,v+b) for a,b in trace],.211,.127,SEED+739+j)
        floor = resting(u,v-.45)
        def curled(a,b):
            h = smooth(-.61,1.17,b-v+tilt*(a-u))
            return floor+.117+lift*h**1.55+.086*grain(a,b,.81,21)
        chip_shell(g,border,u,v,curled,.222,mat,'Size',SEED+276+j)
    # Broken chalk lodged against the upward edges.
    for j,(u,v,rx,ry,n) in enumerate(((-56.3,-27.,1.1,.7,15),(-51.62,-26.7,.66,.62,8),
                                (-45.6,-29.1,.69,.62,11),(-35.7,-31.61,.94,.49,21))):
        for _ in range(n):
            a,b = rnd.gauss(u,rx),rnd.gauss(v,ry)
            r = .065+.29*rnd.random()**1.5
            teeth(g,a,b,resting(a,b),r,rnd,
                  rnd.choice(('Cut','Quartz','Ochre','Old','Stone')),Vector((0,0,1)))
    return g.finish('Torn bed',coll,mats)


def tar_remnant(coll,mats):
    """A pale drag and sputter of old paint parted by the bituminous mend."""
    g = Stock()
    rnd = Random(SEED+950)
    occupied = []
    for _ in range(OVERSPRAY):
        for i in range(SPRAY_DROPS):
            for _ in range(50):
                m = rnd.uniform(.0,11.5)
                y = 30.-m*1.28+rnd.gauss(0,1.4)
                x = .46+1000*base.tar_edges(y*.001)[0]+m
                r = .92/(1+.26*m)*rnd.uniform(.34,1.1)
                if all(hypot(x-a,y-b)>1.82*(r+c) for a,b,c in occupied):
                    occupied.append((x,y,r))
                    break
            else:
                continue
            pts = contour(x,y,r*1.4,r*.81,-.76,SEED+396+i,9,.33)
            def top(a,b):
                return .112 + grain(a,b,.33)*.036
            chip_shell(g,pts,x,y,top,.17,'Old','Size',SEED+920+i)
    return g.finish('Overspill on repair',coll,mats)


# The first through-split releases the windward tongue. A brief pressure
# pulse builds as the dust comes over it, followed by a much smaller
# rebound. The crown and the adhesive bed stay fixed at all times.
GUST = ((1,.02),(22,.01),(32,.0),(39,.05),(43,.145),(46,.07),
        (50,.19),(53,.565),(55,.41),(57,1.),(59,.24),(61,.46),
        (63,.137),(66,-.061),(69,.0),(72,.12),(75,.02),(80,0.),(216,0.))


def quiver(obj,start=0):
    obj.shape_key_add(name='PAINT_At rest',from_mix=False)
    key = obj.shape_key_add(name='PAINT_Windward tongue',from_mix=False)
    key.slider_min = -.25
    for i in range(start,len(key.data)):
        v = key.data[i]
        x,y,z = v.co*1000.
        if x>-47. or y>-12.4:
            continue
        lever = .78*(-52.-x)+.625*(-12.4-y)
        if lever<=0.:
            continue
        amount = smooth(-47.,-52.3,x)*smooth(-12.4,-21.,y)
        angle = .0258*amount*smooth(0.,13.,lever)
        # Turn away from the wind about a line through the last attached
        # chalk. Keep the sidewall thickness and the primer in register.
        tip = lever*sin(angle)+(z-Z)*(cos(angle)-1.)
        slide = lever*(1.-cos(angle))+(z-Z)*sin(angle)
        v.co = (.001*(x+.78*slide),.001*(y+.625*slide),.001*(z+tip))
    data = obj.data.shape_keys
    data.name = obj.name+' flex'
    for f,q in GUST:
        key.value = q
        key.keyframe_insert(data_path='value',frame=f)
    key.value = 0.
    data.animation_data.action.name = obj.name+' breeze'


def binder(coll,mats,top,film):
    """Hard flecks of broken binder still in the parent film. Contact
    heights are measured on the two actual meshes, including broken edges."""
    rnd = Random(SEED+604)
    g = Stock()
    occupied = []
    for tree,seeds in ((top,CRUMB_FIELDS),(film,CRUMB_LIP)):
        if tree==film:
            start = len(g.v)
        for x,y,spread,width,n in seeds:
            for i in range(n):
                r = rnd.uniform(.10,.56)**1.19 * (.76 if tree == film else 1.)
                for _ in range(55):
                    u,v = rnd.gauss(x,spread),rnd.gauss(y,width)
                    hit,nrm,_,_ = tree.ray_cast((u,v,8),(0,0,-1))
                    if not hit or nrm.z <= .83 or hit.z >= 3.56:
                        continue
                    if all(hypot(u-a,v-b)>1.6*(r+c) for a,b,c in occupied):
                        occupied.append((u,v,r))
                        break
                else:
                    continue
                # A low angular crown on a little fractured stalk. Some
                # are grey from abrasion, a few stained with ochre.
                h = r*rnd.uniform(.21,.68)*(.65 if tree==film or u<-59 else 1.)
                if tree == top and -29 < u < 23 and v < -16:
                    h *= .17+.79*smooth(-.17,.42,grain(u,v,1.75,3))
                    if -15.1 < u < -11.5:
                        h *= .32
                if tree == top and -112 < u < -76:
                    h *= .30+.70*smooth(-22.,-12.,v)
                mat = rnd.choices(('Old','Line','Under','Ochre','Dry edge','Cut'),
                                  weights=(5,6,2,.9,4,4))[0]
                poly = contour(u,v,r*1.21,r*.68,rnd.uniform(-1.5,1.5),rnd.randrange(200000),rnd.randint(5,8),.34)
                foot,cap = [],[]
                for a,b in poly:
                    dx,dy = a-u,b-v
                    z0 = hit.z-(nrm.x*dx+nrm.y*dy)/nrm.z
                    foot.append(g.vertex(a,b,max(-.048,z0-max(.065,r*.48))))
                    w = rnd.uniform(.49,.82)
                    cap.append(g.vertex(u+dx*w,v+dy*w,z0+h*rnd.uniform(.4,.84)))
                apex = g.vertex(u+.17*r,v,hit.z+h)
                g.face(foot[::-1],mat)
                for j in range(len(cap)):
                    g.face((foot[j-1],foot[j],cap[j],cap[j-1]),mat)
                    g.face((cap[j-1],cap[j],apex),mat,True)
    baked = g.finish('Crumbled binder',coll,mats)
    quiver(baked,start)
    return baked



def crushed_chalk(coll,mats,coats,film):
    """Grains left in the white when the topping flaked off. Most have
    been worn almost flush. Build their facets on the actual bank,
    including the fine rolled edge where the focus lands."""
    rng = Random(SEED+48274)
    g = Stock()
    rows = (
        # Centres, radii of fields, count, typical diameter, maximum lift.
        ((-72,-31,2.1,1.2,24,.29,.136),(-64,-37,3.2,1.42,33,.28,.116),
         (-52,-30,1.22,1.6,27,.21,.093),(-49,-29.2,2.4,1.61,47,.28,.148),
         (-42,-35,2.2,.94,21,.23,.08),(-30,-33.6,1.17,1.73,19,.23,.12),
         (-26,-29.4,2.1,.95,36,.25,.093),(-17.1,-28.8,1.92,.78,31,.28,.09),
         (-12,-26.4,2.4,1.14,52,.25,.12),(-10,-31,1.4,1.3,22,.34,.14),
         (-7,-36.6,2.3,1.8,17,.19,.094),(6,-39,3.1,1.3,45,.29,.156),
         (16.2,-43.7,4.4,1.45,41,.32,.15),(24.6,-35.9,.94,.6,14,.22,.089)),
        ((-65,-23.8,.85,.56,12,.20,.086),(-60,-19.,1.6,.74,23,.25,.1),
         (-53,-16.7,.96,1.9,21,.22,.093),(-47.1,-22.1,.76,1.9,24,.25,.125),
         (-44.8,-24.9,1.32,.43,18,.19,.091),(-41.8,-21.7,.92,1.34,21,.28,.141),
         (-37.7,-18.2,1.5,.53,9,.18,.066),(-33.1,-17.6,1.75,.89,13,.25,.125),
         (-30.2,-23.,.81,1.88,16,.23,.17),(-24.1,-21.7,1.21,1.88,18,.28,.147),
         (-17.7,-20,1.12,1.7,21,.22,.124),(-14.6,-13.4,1.75,.64,19,.31,.135)))
    occupied = []
    for mobile,trees in enumerate((coats,[film])):
        if mobile:
            moving = len(g.v)
        for x,y,w,h,count,d,up in rows[mobile]:
            for _ in range(count):
                size = d*rng.uniform(.38,1.47)**1.31
                for attempt in range(13):
                    u,v = rng.gauss(x,w),rng.gauss(y,h)
                    p,n,_,_ = max((tree.ray_cast((u,v,5),(0,0,-1)) for tree in trees),
                                 key=lambda hit:hit[0].z if hit[0] else -8)
                    if not p or n.z<.73 or p.z>3.57 or (mobile and p.z<.915):
                        continue
                    if all((u-a)**2+(v-b)**2>.31*(r+size)**2 for a,b,r in occupied):
                        occupied.append((u,v,size))
                        break
                else:
                    continue
                bright = ('Primer','Dry edge','Quartz','Old','Grey','Size','Ochre','Flint')
                mat = rng.choices(bright,weights=(3.,2.5,1.9,2.,1.,1.9,1.25,.75))[0]
                num = len(g.v)
                teeth(g,*p,size*.61,rng,mat,n)
                # Flatten protrusions most on the exposed tops. Uneven
                # sidewalls keep the low glint off the flat centre.
                scale = rng.uniform(.18,1.13)*up/(.49*d)
                for j in range(num,len(g.v)):
                    q = Vector(g.v[j])*1000
                    dist = (q-p).dot(n)
                    if dist>0.:
                        q += n*(min(dist*scale,up*1.38)-dist)
                        g.v[j] = tuple(q*.001)
    ob = g.finish('Chalk in fretted edges',coll,mats)
    quiver(ob,moving)
    return ob


def build():
    coll = bpy.data.collections.new('PAINT')
    bpy.context.scene.collection.children.link(coll)
    scuff = None
    if WEAR_MAP:
        import assets
        scuff = bpy.data.images.load(assets.path(WEAR_MAP,'color'),check_existing=False)
        scuff.name = 'PAINT_Abrasion'
    checks = surface_map()
    mats = {key:material(key,scuff,checks) for key in SWATCH}
    outline = peel_outline()
    coats = [coat(k,outline,coll,mats) for k in range(len(COATS))]
    bed = [support_tree(ob) for ob in coats]
    wash_residue(coll,mats,bed[0])
    torn_bed(coll,mats,bed)
    film = curl(outline,coll,mats)
    lifted = support_tree(film)
    lining = lamination(coll,mats)
    attached = adherents(coll,mats,lifted,support_tree(lining))
    for member in (film,lining,attached):
        quiver(member)
    binder(coll,mats,bed[-1],lifted)
    buckles(coll,mats)
    attached_scales(coll,mats)
    loose_chips(coll,mats)
    grains(coll,mats,bed)
    crushed_chalk(coll,mats,bed,lifted)
    tar_remnant(coll,mats)
