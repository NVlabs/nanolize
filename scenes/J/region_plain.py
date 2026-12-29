"""Fort-Lamy, 17:16 UT. Dry pans and a worn service spur beyond the slabs.

All distances here in the survey frame of base.py. One surface with an open
PAD and a flush TURNOUT. The old bitumen, scuffs and stains of red clay are
inlaid into that surface with one packed map for the apron fringe and a
second for the silt beds under the trees. No overlay geometry or transparent cards.

For colour and contrast start with field_material(). For a silhouette
adjustment edit ISLANDS and VERGES in projection. Setting GRAVEL_MASK to None omits the
CC0 gravel contribution. All detail moves or shades in the saved scene.
"""
from math import sin, cos, pi, sqrt, exp, tau
import random

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

import assets
import base
import shared

# Layout, in u,v. Keep an open run for the nose, a longer one behind the
# upper fuselage and two breaks in the outer rough. Only the edges of the
# wide angle see thorn. Most stems are scarcely higher than a hand.
SEED_SOIL, SEED_GRASS, SEED_THORN, SEED_CHIP = 7603, 953, 1147, 467
SEED_BLADE, SEED_LITTER, SEED_STUBBLE = 970, 1188, 1273
SEED_TWIG, SEED_BASAL = 1166, 1167
SEED_PATCH, SEED_LODGED = 891, 536
SEED_HABIT, SEED_RUNNERS, SEED_SHELTER = 4753, 294, 417
SHELTER_CLUMPS = 4
PAD_LEFT, PAD_RIGHT, PAD_NEAR, LIP = base.PAD
TURN_LEFT, TURN_RIGHT, TURN_NEAR, TURN_FAR = base.TURNOUT
MAP_RANGE = (-58., 158., LIP-2., LIP+350.)
MAP_PIXELS = (3456, 1536)
SEED_PAN = 91134
PAN_RANGE = (-147.,342.,307.,base.PLAIN[3])
PAN_PIXELS = (1920,640)
GRAVEL_MASK = 'coast_sand_01'
BASE_CLAY = '#BCB8AA'
TAXI_HALF_WIDTH = 5.8
# Lengths along lip (midpoint, half-length, reach in v, splay).
CHIPS = ((-12.3,1.6,.78,-.28), (-2.5,3.7,.62,.23), (13.8,.9,.44,.24),
         (17.4,1.4,1.1,.1), (34.7,4.2,1.4,-.1), (50.5,.91,.72,.15), (68.,3.6,1.,.36))
FANS = ((-8.,8.,14.), (24.,6.4,10.), (53.,11.,19.))  # u, half width, reach
# Three runs of bitumen. Lengths, centre depth from PAD, skew, half-width.
BITUMEN = ((-64.,2.,22.,-.26,11.5),(-4.,31.,10.,.048,6.8),(39.,130.,9.,-.106,7.4))
REPAIRS = ((-3.,13.2,3.5,4.0),(46.,16.3,4.6,4.4))
# u,v, half-length, half-width. Wind is towards +u and slightly +v.
GRIT = ((-16.,76.,6.,.94), (-6.,54.,3.7,.42), (.5,45.3,6.2,.69),
        (13.,61.,2.6,.84), (31.,43.,5.7,.49), (39.,87.,7.,1.2),
        (58.,48.,4.,.8), (66.,74.,7.6,1.04), (-13.,206.,11.,1.15))
LATERITE = ((-6.,92.,8.,8.),(52.,63.,11.,4.6))
# Shallow, wind-scoured spots in the old surfacing and in the turf.
# u,v, area radii, number of exposures in each patch.
EXPOSURES = ((-19.,62.,3.,5.,19), (-5.,57.,1.3,6.,23),
             (18.,52.,5.,3.,31), (38.,48.,2.6,3.1,28),
             (67.,55.,6.,6.,18), (-18.,139.,4.,7.,54),
             (-27.,178.,3.2,9.,26), (90.,150.,6.,7.,51),
             (123.,290.,10.,8.,60))
# Old paint in three interrupted remnants, along v on an earlier bearing.
# u,v, half-length, half-width, slope (du/dv).
TRACES = ((-22.3,209.,1.85,.084,.24), (-20.33,217.2,3.45,.087,.24), (-15.53,237.2,2.3,.08,.24))
SCUFFS = ((-38.,51.,5.,10.),(-35.,61.,4.,6.),(-22.,196.,2.2,7.7),
          (-15.2,208.,5.4,8.),(-10.4,213.,4.8,6.),
          (-21.6,168.,2.,9.1),(-8.4,237.6,3.5,12.))
# The two bands bend across the former shoulder. Seeded as clusters, with
# variable bare intervals. Five blowouts are kept bare in albedo AND mesh.
ROUGH = ((-39.,119.,152.,-.24,8.8),(-45.,170.,309.,-.17,15.2))
BALD = ((-8.,162.,13.,8.), (8.,160.,8.,10.),(48.,148.,11.,16.),
        (30.,317.,21.,15.),(113.,300.,8.,12.))
STRAYS = ((-14.5,126.4), (88.,123.), (95.,137.), (123.6,306.))
STEMS = ((-17.,132.6), (15.,144.), (62.,137.), (92.,137.), (99.,162.))
# Broken mats of lodged grass in the rough. u,v, spread across and
# along the swale, shear, height fraction and number of root clusters.
MATS = ((-19.8,135.2,1.48,3.8,-1.24,.93,17),
        (-16.9,144.8,.91,2.,.25,.59,5),
        (-31.8,302.,4.9,6.,1.85,.67,14),
        (89.6,143.,2.3,9.6,1.8,.78,23),
        (98.1,172.,2.7,11.,2.1,.69,12),
        (105.4,227.,1.34,10.,.91,.57,6),
        (129.4,321.,4.1,9.4,.71,.69,15))
# 12 islands. Inverse projection onto survey rays through base.wide_u.
# (projected u, v, u radius, v radius, number of thorn bushes, max height).
ISLANDS = ((-11.96,136.,2.7,5.4,1,.65), (-13.55,297.,4.,11.,2,.95),
           (-17.,313.,5.2,4.6,2,.74), (-25.,281.,7.,4.,1,1.11),
           (61.,156.,4.1,17.5,3,.87), (63.14,129.,2.9,7.5,1,.48),
           (59.81,220.,3.1,20.,2,.44), (64.6,328.,11.,23.,3,.99),
           (78.,329.,11.,9.,4,.92), (92.,181.,5.5,3.,2,1.18),
           (118.,295.,7.,11.,3,1.32), (143.,207.,4.,5.,2,1.28))
# du/dv of the banks carrying the roots, one per island.
SHEAR = (.04,0.,0.,0.,.211,.08,.23,-.24,0.,.06,0.,0.)
CLEAR_RUNS = ((-10.,57.),(66.,73.),(82.,88.),(100.,110.))
GRASS_GROUPS = (68,64)
N_TUFTS, N_SPENT, N_STRAY, N_CENTRES = 46, 72, 9, 12
# Cured stems in a few pockets of the lee side of the windbreak. Survey
# x as projected by wide_u, offset before TREES, widths, and bundle count.
STUBBLE = ((-10.9,27.,7.,23.,147),(-7.1,-114.,7.,16.,72),
           (-2.42,-133.,5.4,31.,114),
           (22.6,38.,4.,18.,86),(24.3,-16.,7.,19.,152),
           (54.8,7.,13.,12.,183),(61.,55.,14.,18.,164))
CHIP_LOAD = (113,184,58,84,176,49,136)
FAN_LOAD = 120
# Tail of each little deposit follows the draining hollow, in metres.
LODGED = ((-11.25,2.6,.52,21),(-4.2,4.2,.15,31),(.16,1.9,1.5,9),
          (16.7,2.38,.89,24),(33.8,3.1,.15,12),(49.7,4.2,.37,26),
          (65.4,3.3,1.1,27))
WIND_LOAD = (82,97,121,52,115,62,73,68,0)
PREFIX = 'PLAIN_'


def linear(col):
    return shared._linear(col)


def mesh(collection, title, pts, faces, mats, indices=None):
    name = PREFIX+title
    data = bpy.data.meshes.new(name)
    data.from_pydata(pts, [], faces)
    for m in mats:
        data.materials.append(m)
    if indices:
        data.polygons.foreach_set('material_index', np.asarray(indices, dtype=np.int32))
    data.update()
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.rotation_euler = base.ROT
    obj.location = base.at(0.,0.,base.GROUND_Z)
    return obj


def finish(title, col, roughness, spec):
    mat = bpy.data.materials.new(PREFIX+title)
    mat.diffuse_color = linear(col)
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = mat.diffuse_color
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Specular IOR Level'].default_value = spec
    return mat


def smooth(t):
    t = np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def noise(rng, shape, sx, sy, extent=MAP_RANGE):
    # Nonrepeating two-dimensional value noise, in survey metres.
    h,w = shape
    u0,u1,v0,v1 = extent
    x = np.arange(w,dtype='f')*((u1-u0)/(sx*w))+.28
    y = np.arange(h,dtype='f')*((v1-v0)/(sy*h))+.61
    a,b = x.astype(int),y.astype(int)
    raw = rng.random((b[-1]+2,a[-1]+2),dtype='f')*2.-1.
    tx = smooth(x-a.astype('f'))
    ty = smooth(y-b.astype('f'))[:,None]
    strips = raw[:,a]*(1.-tx)+raw[:,a+1]*tx
    return strips[b,:]*(1.-ty)+strips[b+1,:]*ty


def packed_map(name,rgba):
    """Preserve linear pigment and material coverage independently."""
    h,w = rgba.shape[:2]
    image = bpy.data.images.new(PREFIX+name,w,h,alpha=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image


class Soil:
    """Single patch of the field, scaled for the glancing view. RGB is
    scene linear, A tracks exposed binder for the roughness and specular.
    Each operation acts on just the necessary area, measured in metres.
    """
    def __init__(self):
        w,h = MAP_PIXELS
        a,b,c,d = MAP_RANGE
        self.x = (np.arange(w,dtype='f')+.5)*((b-a)/w)+a
        self.y = (np.arange(h,dtype='f')+.5)*((d-c)/h)+c
        self.rgba = np.empty((h,w,4),dtype='f')
        self.rgba[:,:,:3] = linear(BASE_CLAY)[:3]
        self.rgba[:,:,3] = 0.
        rng = np.random.default_rng(SEED_SOIL)
        self.large = noise(rng,(h,w),10.,18.)
        self.wash = noise(rng,(h,w),2.4,6.2)
        self.grain = noise(rng,(h,w),.56,1.7)
        self.dry = rng.random((h,w),dtype='f')*2.-1.

    def window(self,a,b,c,d):
        x0,x1 = np.searchsorted(self.x,(a,b))
        y0,y1 = np.searchsorted(self.y,(c,d))
        idx = np.s_[y0:y1,x0:x1]
        return (idx,self.x[None,x0:x1],self.y[y0:y1,None],
                self.large[idx],self.wash[idx],self.grain[idx],self.dry[idx])

    def coat(self,idx,k,color,binder=0.):
        k = np.clip(k,0.,1.)
        for j,part in enumerate((*linear(color)[:3],binder)):
            layer = self.rgba[idx][:,:,j]
            layer += (part-layer)*k

    def pack(self):
        # Fade to the base colour before hitting the sides. Texture
        # extension uses that same constant, detail continues in the shader.
        a,b,c,d = MAP_RANGE
        edge = smooth(np.minimum(self.x-a,b-self.x)/9.)[None,:]*smooth((d-self.y)/32.)[:,None]
        edge *= smooth((self.y-c)/1.36)[:,None]
        for j,part in enumerate((*linear(BASE_CLAY)[:3],0.)):
            v = self.rgba[:,:,j]
            v[:] = part+(v-part)*edge
        return packed_map('Old pan survey',self.rgba)


def make_shoulder(p):
    idx,u,v,s,w,g,t = p.window(PAD_LEFT,PAD_RIGHT,LIP-2.,LIP+29.)
    d = v-LIP
    chips = 0.
    for x,l,b,c in CHIPS:
        chips += smooth(1.-abs((u-x-c*d)/l)) * smooth(1.-d/(2.3*b))
    grit = .57*w+.39*g+.27*t
    # Older compacted ballast leached by water at the slab edge.
    p.coat(idx,smooth((13.+4.*s+4.*grit-d)/7.), '#968875',.24)
    p.coat(idx,smooth((3.7+1.8*grit-d)/2.2),base.PAD_TINT,.51)
    p.coat(idx,.83*chips*(1.+.54*g+.27*t),'#645847',.27)


def erode(p):
    for x,width,l in FANS:
        idx,u,v,s,w,g,t = p.window(x-width*2,x+width*2,LIP-2,LIP+1.4*l)
        q = (v-LIP)/l
        k = (u-x-q*1.3)/width + .12*w + .045*g
        shape = smooth((.1+q*.84-abs(k)+g*.06)*5.)*smooth((1.-q+.12*w)*4.)
        runs = (.62+.26*np.sin(27.*k/(.25+q))+.26*g+.15*t)
        # Bleached silt at the head, then shallow fingers and a darker
        # foot where the receding water dropped its load.
        braid = smooth(.62+.67*np.cos(19.*k/(.37+q)+.4*w)+.41*t+.3*g)
        rim = smooth((q-.49+g*.16+w*.16)*3.)
        p.coat(idx,.94*shape*runs,'#E0D3B9')
        p.coat(idx,.72*shape*braid*rim,'#735B47',.6)
        for slope in (-.46+.12*cos(x),.27+.14*sin(x)):
            bend = slope*(q+.13)+.072*np.sin(q*6.4+x)
            fork = abs(k-bend+.08*w+.025*t)
            channel = smooth((.12+.11*q-fork+.046*g)/.12)
            channel *= smooth((1.08-q+.12*g+.22*w)/.47)
            p.coat(idx,.86*channel*(.67+.33*braid),'#DDC6AA',.03)
        falls = smooth((.2-abs(k+.01+w*.026)+.063*g)/.2)*smooth((.62-q+.1*t)*3.3)
        p.coat(idx,falls*.79,'#6B5744',.57)


def make_bitumen(p):
    for a,b,h,slope,half in BITUMEN:
        idx,u,v,s,w,g,t = p.window(a-6.,b+6.,LIP-2.,LIP+48.)
        d = (v-LIP)-h-slope*(u-.5*(a+b))
        dist = np.minimum(half-abs(d), np.minimum(u-a,b-u))
        edge = 2.6*s+1.65*w+.95*g+.58*t
        wear = smooth((dist+edge+1.1)/2.7)*(.76+.26*s+.14*g+.14*t)
        p.coat(idx,wear,'#646866',.85)
    for x,h,l,r in REPAIRS:
        idx,u,v,s,w,g,t = p.window(x-2*l,x+2*l,LIP,LIP+30.)
        d = np.maximum(abs(u-x)-l,abs((v-LIP)-h-.08*(u-x))-r)
        mend = smooth((.42+.55*w+.36*g+.26*t-d)/.74)
        p.coat(idx,mend*(.81+.18*t+.14*g),'#4D5152',.98)
        p.coat(idx,smooth(.42-abs(d+.36*w+.4*g)+.23*t)*.78,'#3E3933',1.)


def taxi_axis(v):
    return TURN_LEFT-3.8 + (v-LIP)*(21./(TURN_NEAR-LIP))


def make_taxi(p):
    idx,u,v,s,w,g,t = p.window(TURN_LEFT-19.,TURN_RIGHT,LIP-2.,TURN_NEAR+.4)
    dx = u-taxi_axis(v)
    flare = smooth((v-TURN_NEAR+16.)/16.)*7.+smooth((LIP+10.-v)/10.)*4.
    dist = TAXI_HALF_WIDTH+flare-abs(dx)
    margin = smooth((dist+.52+.45*w+.31*g+.22*t)/1.02)
    p.coat(idx,margin*(.84+.09*w+.1*s+.09*t),'#70675B',.89)
    lanes = smooth((1.4-abs(abs(dx)-1.88)+g*.32)/1.65)
    # Abrasion over the usable five metres almost erases the binder.
    # A few old tyre paths remain just either side of the crown.
    span = smooth((2.84-abs(dx)+.27*g+.31*w+.09*t)/.72)
    p.coat(idx,.68*span*(1.+w*.22-t*.34),'#515050',.95)
    p.coat(idx,.68*lanes*(1.+w*.34),'#3E3938',1.)


def make_turnout(p):
    a,b,c,d = base.TURNOUT
    idx,u,v,s,w,g,t = p.window(a-5.,b+5.,c-3.,d+4.)
    k = np.minimum(np.minimum(u-a,b-u),np.minimum(v-c,d-v))
    cut = np.maximum(abs(u-(a+b)/2.)-(b-a)/2.+6.,0.)**2
    cut = np.sqrt(cut+np.maximum(abs(v-(c+d)/2.)-(d-c)/2.+6.,0.)**2)
    k = np.minimum(k,6.-cut)
    erosion = 1.9*w+.93*g+1.16*t+.67*s
    edge = smooth((k+1.46+erosion)/3.7)
    # Leave only intermittent bitumen visible where wind has carried
    # silt past the east end. Taper the mask on both sides of the corner.
    tongue = smooth((u-b+11.+.095*(v-c)+2.*s+2.8*w+g+t)/8.)
    edge *= 1.-.91*tongue
    p.coat(idx,edge*(.91+.11*s+.15*g+.14*t),'#60686C',.89)
    # Air from the parked aircraft often blew sand across the upfield
    # edge. Leave losses on this side, extending into the turning area.
    rake = smooth(.19+.65*w+.38*g+.41*t+.42*s)
    p.coat(idx,.74*rake*smooth((10.-k+.78*g+2.8*w)/6.),'#BDA983',.08)
    for x,y,l,r in SCUFFS:
        idx,u,v,s,w,g,t = p.window(x-2.*l,x+2.*l,y-2.*r,y+2.*r)
        q = (v-y)/r
        dx = (u-x)/l-.48*q*q+.23*q+.025*g
        ring = smooth((.7-abs(dx))/.58)*smooth((1.-abs(q))/.54)
        p.coat(idx,ring*(.73+.22*w+.27*t),'#3C3C3B',1.)


def wind_runs(p):
    m = base.WIND_UV[1]/base.WIND_UV[0]
    for x,y,l,r in GRIT:
        idx,u,v,s,w,g,t = p.window(x-l*1.5,x+l*1.5,y-5.,y+5.)
        q = (u-x)/l
        k = (v-y-m*(u-x)-.13*g)/r
        ridge = smooth((1.-abs(k)-q*q+.24*w+.09*g)*2.)
        p.coat(idx,ridge*(.81-.22*q+.13*t),'#D7C29F')
    for x,y,l,r in LATERITE:
        idx,u,v,s,w,g,t = p.window(x-2.*l,x+2.*l,y-2.*r,y+2.*r)
        k = 1.-((u-x)/l)**2-((v-y)/r)**2
        # At the rim a red wash is dragged towards the tail of the fan.
        rusty = smooth(k+w*.71+g*.42+t*.28)
        p.coat(idx,.78*rusty,'#A75F43',.27)
        iron = 1.4-((u-x-.16*(v-y))/(l*.45))**2-((v-y)/(r*.72))**2
        p.coat(idx,.7*smooth(iron+.72*w+.47*g+.41*t),'#853F30',.55)


def grass_line(u,row):
    a,b,y,m,r = row
    return y+(u-.5*(a+b))*m+2.8*np.sin(.135*u)


def make_rough(p):
    for row in ROUGH:
        a,b,y,m,r = row
        idx,u,v,s,w,g,t = p.window(a-4.,b+4.,y-4*r-25.,y+4*r+25.)
        k = 1.-abs(v-grass_line(u,row))/r+.53*s+.51*w+.22*g+.2*t
        for x,q,l,h in BALD:
            k -= 2.6*smooth(1.4-((u-x)/l)**2-((v-q)/h)**2)
        k *= smooth(np.minimum(u-a,b-u)/8.)
        if y>TURN_FAR:
            # The second band is all but gone behind the silver line.
            proj = base.wide_u(u,v)
            k *= (1.-.91*smooth(np.minimum(proj+11.,57.-proj)/9.))
        # A bare interval between clumps widens under the sparser straw.
        mat = .34+.66*smooth(.41+.83*w+.66*g+.48*t)
        p.coat(idx,.72*mat*smooth(k),'#797F52',.52)
        p.coat(idx,.51*mat*smooth(k-.2+w*.38),'#627050',.65)


def gravel(p):
    """A 15 m CC0 patch of mixed gravel. Use only the distribution of
    stones as a local weathering mask. Rotate and re-index samples, bury
    exposed stones in fines. Bake into the infield so there is no tiled map.
    """
    if not GRAVEL_MASK:
        return
    image = bpy.data.images.load(assets.path(GRAVEL_MASK,'color'),check_existing=False)
    image.name = PREFIX+'Aggregate source'
    try:
        w,h = image.size
        src = np.empty(w*h*4,'f')
        image.pixels.foreach_get(src)
        src = src.reshape(h,w,4)[:,:,1]
        # Low-pass the 7 mm original into measured irregular 30 mm clasts.
        gravel_map = src.reshape(h//4,4,w//4,4).mean(axis=(1,3))
    finally:
        bpy.data.images.remove(image)
    gravel_map = (gravel_map-gravel_map.mean())/gravel_map.std()
    scale = gravel_map.shape[0]/assets.info(GRAVEL_MASK)['size_m']
    idx,u,v,s,w,g,t = p.window(*MAP_RANGE)
    def sample(x,y):
        a = (x*scale).astype('i')%gravel_map.shape[1]
        b = (y*scale).astype('i')%gravel_map.shape[0]
        return gravel_map[b,a]
    # Original footprints preserved at the scale of the visible grains.
    first = sample(.963*u-.269*v+.81*s, .269*u+.963*v+.43*w)
    other = sample(-.63*u-.777*v+.6*w, .777*u-.63*v+.92*s)
    f = smooth(.5+.72*s+.24*w)
    rock = np.clip(first*f+other*(1.-f),-2.5,2.9)
    amt = (.36+.41*smooth(.4+w)+.24*g)*smooth((364.-v)/230.)
    grit = rock*amt
    for j in range(3):
        p.rgba[:,:,j] *= np.clip(1.+.175*grit,.48,1.5)
    binder = p.rgba[:,:,3]
    binder[:] = np.clip(binder+.205*grit,0.,1.)


def baked_earth(p):
    """Silty skins in the hollows, red grit, small exposures of old hard
    ground. Shallow weathering has a much greater reach than the rills."""
    idx,u,v,s,w,g,t = p.window(*MAP_RANGE)
    # Residual darker loamy soil coming through the sandy top layer.
    loam = smooth(.29-.52*s+.28*w+.29*g+.21*t)
    hardpan = smooth(.23+.66*s+.34*g-.19*w+.14*t)
    p.coat(idx,.49*loam,'#747F68',.49)
    p.coat(idx,.43*hardpan,'#C3AE92',.07)
    # Narrower rivulets merge into the old washes. Warm fine deposits
    # interlock with cooler patches of dark exposed earth.
    veer = 1.25*s+.55*w+.31*g+.15*t
    wet = np.sin(.65*u+.17*v+veer)+.78*np.cos(.44*u+.06*v+.6*veer)
    swale = smooth(.13-.45*s+.29*wet+.18*w+.18*g+.11*t)
    bar = smooth(-.1+.27*w+.46*wet-.3*g+.22*t)
    p.coat(idx,.38*swale,'#807760',.6)
    p.coat(idx,.4*bar,'#D0BEA1',.038)
    # Thin remains of a rough lane, largely lost to drifting powder.
    q = v-LIP-42.+.226*u-.0016*(u+9.)**2+.087*s+.082*g
    rut = smooth(1.32-abs(abs(q)-1.04)+.2*t+.17*g)
    breaks = smooth(.33+.64*s+.26*w+.36*g-.21*t)
    p.coat(idx,breaks*rut*.59,'#8A7657',.76)


def lag(p):
    """Coarser grey ferruginous pavement left where the sandy top blew
    out. Eroded at three scales. No repetition of a grit photograph."""
    idx,u,v,s,w,g,t = p.window(*MAP_RANGE)
    rng = np.random.default_rng(4912)
    patch = noise(rng,s.shape,3.8,12.7)
    shingle = noise(rng,s.shape,1.17,4.3)
    # Roughly a quarter of the soil has a gravel skin, with warm and
    # grey interiors, pale spill at the margins and irregular bare bits.
    f = patch+.28*s+.28*w+.24*shingle+.18*g+.13*t
    shape = smooth((f-.17)*3.2)
    scab = smooth(.56+.65*shingle+.47*g+.33*t)
    leave = smooth((v-LIP-2.)/6.)*(.77-.34*smooth((v-70.)/67.))
    p.coat(idx,.27*smooth(.88-abs(f-.15)*4.)*scab*leave,'#D3BFA3',.04)
    p.coat(idx,shape*(.46+.49*scab)*leave,'#68726F',.81)
    p.coat(idx,shape*smooth(.24-w-.23*shingle+.31*t)*leave*.78,'#98674A',.52)
    # A trace of the old grass roots persists where fines were held.
    remnant = smooth(.13+.58*s+.48*patch+.62*shingle+.29*g+.22*t)
    p.coat(idx,remnant*smooth((v-109.)/67.)*.44,'#75764E',.76)


def alluvium(rng,extent,bank,grit,speck):
    """Irregular fingers of coarser sediment between the old channels.
    Vary the run and direction locally as water parts around harder ground.
    Work in the two soil surveys so this costs nothing per render sample."""
    h,w = bank.shape
    a,b,c,d = extent
    spacing = w/(b-a)
    def field(l,r):
        return noise(rng,(h,w),l,r,extent)
    bend = field(8.,32.)*1.62+field(2.7,9.1)*.43
    x = np.arange(w,dtype='f')+spacing*(bend+.13*grit)
    col = np.clip(x.astype('i'),0,w-2)
    f = np.clip(x-col.astype('f'),0.,1.)
    rows = np.arange(h)[:,None]
    raw = field(1.19,18.)+.72*field(.43,6.8)+.34*field(.32,2.4)
    vein = raw[rows,col]*(1.-f)+raw[rows,col+1]*f
    rim = vein+.34*bank+.27*grit+.22*speck
    return smooth((rim-.25)*2.1),smooth((-rim-.34)*2.3)


def scours(p):
    """A few wind-stripped patches of pavement or lateritic hardpan.
    Use localised changes of reflectance, keeping the relief very low."""
    rng = random.Random(SEED_PATCH)
    for x,y,l,r,count in EXPOSURES:
        in_grass = y>LIP+70.
        for i in range(count):
            a,b = x+l*rng.gauss(0.,.81), y+r*rng.gauss(0.,.83)
            h = rng.uniform(.43,1.57)
            w = h*rng.uniform(.15,1.4)
            idx,u,v,s,q,g,t = p.window(a-3.*w,a+3.*w,b-2*h,b+2*h)
            cross = (u-a)/w
            along = (v-b-.085*(u-a))/h
            rim = 1.-(cross+.43*g+.25*q)**2-along**2+.45*t+.33*g
            pale = rng.random()<.36
            opening = smooth(rim*2.)*rng.uniform(.48,1.)
            if pale:
                p.coat(idx,opening,'#D2B88D',.04)
            else:
                p.coat(idx,opening,'#69633E' if in_grass else '#595754',.94)


def grass_stools():
    """Use the same irregular beds for accumulated litter, stems and
    the surviving woody leaders. Keep holes between the hummocks."""
    rng = random.Random(5063)
    for sx,y,l,r,h,num,n in VERGES:
        x = projected(sx,y)
        m = 3+num//28
        nodes = []
        for j in range(m):
            a,b = rng.gauss(0.,.58),rng.gauss(0.,.54)
            if j==0:
                a,b=.1,-.06
            d = rng.uniform(.19,.46)
            nodes.append((x+l*(a+b*.22),y+r*b,d*l,d*r,
                          rng.uniform(.54,1.3),rng.choice((0,1,2,3,4,5,6,7,8))))
        yield (sx,y,l,r,h,num,n),nodes


def pasture(p):
    """Mats of clinging dry stems under the open thorn canopy. The
    skinnier remnants that escape an island lie further downwind."""
    for slope,(sx,y,l,r,n,h) in zip(SHEAR,ISLANDS,strict=True):
        x = projected(sx,y)
        if x-l*3.>=MAP_RANGE[1] or x+l*3.<MAP_RANGE[0]:
            continue
        idx,u,v,s,w,g,t = p.window(x-3.*l,x+4.*l,y-3.*r,y+3.*r)
        q = (u-x-slope*(v-y))/l
        k = (v-y-.08*(u-x))/r
        seeds = .42*w+.49*g+.32*t
        band = 1.-(.63*q)**2-(.7*k)**2+seeds
        p.coat(idx,.73*smooth(band+.18*s),'#91804E',.57)
        p.coat(idx,.56*smooth(band-.39+w*.31),'#696034',.76)
        shreds = smooth(1.-(.61*(q-1.1))**2-(k*2.)**2+seeds)
        p.coat(idx,.56*shreds,'#AB915A',.24)

    for (_,y,_,_,h,_,_),beds in grass_stools():
        if y>MAP_RANGE[3]:
            continue
        for x,b,l,r,life,_ in beds:
            idx,u,v,s,w,g,t = p.window(x-3*l,x+4*l,b-3*r,b+3*r)
            dx = (u-x-.24-.14*(v-b)*sin(x))/(1.76*l+.37)
            dy = (v-b)/(1.51*r+.82)
            breaks = .27*w+.43*g+.36*t
            roots = smooth(1.72-dx**2-dy**2+breaks)
            tint = min(.99,life*h*3.3)
            p.coat(idx,roots*.78*tint,'#807651',.67)
            fine = smooth(.88-dx**2-dy**2+.44*w+.64*g+.37*t)
            p.coat(idx,fine*tint,'#494D30',.95)

    # Exposed stalks are rooted in a little cushion of humus and grit.
    for x,y,h,rich in thorn_plants():
        if not rich:
            continue
        idx,u,v,s,w,g,t = p.window(x-2.7,x+3.8,y-5.,y+5.)
        patch = 1.-((u-x-.26*h)/(1.52*h))**2-((v-y)/(2.9*h))**2
        p.coat(idx,.74*smooth(patch+.37*w+.34*g+.39*t),'#776842',.64)


def deposits(p):
    # Dust covers the scraped lip in shallow, widening tongues near the
    # wash-outs. A few sharp fragments remain under the broad wind tails.
    for i,(x,l,h,m) in enumerate(CHIPS):
        idx,u,v,s,w,g,t = p.window(x-6.*l,x+8.*l,LIP,LIP+19.)
        d = v-LIP
        a = (u-x-d*m)/(l*.7+.16*d)
        k = abs(a)-.52*w-.31*g-.18*t
        # Bridge some stretches of brittle binder with the colour of the
        # exposed sand. Let the harder parts be deeply undercut.
        strength = (.87,.52,.36,.82,.73,.4,.82)[i]
        mask = smooth((1.41-k)*1.3)*smooth(1.1-d/(h*10.)+.19*g+.33*w)
        p.coat(idx,mask*strength,'#B6A288',.11)
        bite = smooth((1.11-abs(a)+.28*g+.21*t)*2.9)*smooth((h*2.-d)/.72+.31*w)
        p.coat(idx,.67*bite,'#685B49',.74)
    # Longer sweeps where the bituminous layers feather into the flat.
    for n,(a,b,y,tilt,l) in enumerate(BITUMEN):
        idx,u,v,s,w,g,t = p.window(a-3.,b+3.,LIP,LIP+45.)
        along = smooth(np.minimum(b-u,u-a)/6.)
        dv = v-LIP-y-tilt*(u-.5*(a+b))
        core = smooth((l-abs(dv)+g+w+.45*t)/2.)*along
        patchy = smooth(.17-.39*s-.38*w+.28*g+.33*t)
        p.coat(idx,.78*patchy*core,'#574F47',1.)
        seam = smooth(1.-abs(dv+.33*l+.13*g+.14*w)/.81)
        p.coat(idx,.41*seam*core,'#433E3C',.97)
        # Roll-over close to the far edge, with silt flowing in from gaps.
        wash = smooth(.38+.73*s+.51*w+.37*g+.33*t)
        p.coat(idx,.86*wash*core,'#B8A48B',.17)


def stand_wear(p):
    a,b,c,d = base.TURNOUT
    idx,u,v,s,w,g,t = p.window(a,b,c,d)
    k = np.minimum(np.minimum(u-a,b-u),np.minimum(v-c,d-v))
    curtailed = smooth((k-.17*w-.09*g)/2.4)
    seams = smooth(.91-abs(((u+.052*v+.043*g+2.1)%4.32)-2.16)*2.7)
    weather = curtailed*smooth(.52+.28*s+.37*w-.33*g+.25*t)
    p.coat(idx,.61*seams*weather,'#3A3A39',1.)
    p.coat(idx,.65*weather*smooth((5.-k+1.2*g+3.1*w)/4.),'#BFA47D',.23)
    fills = curtailed*smooth(.3+s*.52+w*.27+g*.41+t*.38)*smooth((7.-k)/4.)
    p.coat(idx,.61*fills,'#B29471',.15)
    # Two dark pivots in the lanes where a small twin has turned in.
    x,y,_ = base.VISITOR
    radii = np.sqrt((u-x-8.)**2+(v-y+9.)**2)
    k = smooth((v-y+11.)/6.)*smooth((x+6.-u)/4.)
    arcs = smooth(1.-abs(abs(radii-10.)-2.05)*1.82+.11*t)
    p.coat(idx,.94*arcs*k*(1.+w*.39-.2*g),'#353433',1.)
    # Old, matte engine stains where successive twins have parked on
    # the same heading. Each dribble sits directly below the cowling.
    angle = base.VISITOR_YAW-base.YAW
    along = (u-x)*cos(angle)+(v-y)*sin(angle)
    cross = -(u-x)*sin(angle)+(v-y)*cos(angle)
    for side in (-1.,1.):
        dx = along+1.83+.19*side
        dy = cross-2.19*side
        wear = 1.4-(dx/5.1)**2-((dy+.21*w+.15*g)/1.14)**2
        p.coat(idx,.92*smooth(wear+.39*t+.46*g),'#413B37',.98)
        pit = 1.2-(dx/(1.45-side*.45))**2-((dy+.09*t)/.57)**2
        p.coat(idx,smooth(pit+.62*g+.59*t),'#26282A',1.)
    # A second set of rolling marks runs under the wing. This one
    # stops short in the middle of the hardstand beside the oil drips.
    arc = np.sqrt((u-x+8.6)**2+(v-y+7.1)**2)
    bend = smooth((v-y+14.)/6.)*smooth((y+4.9-v)/4.)*smooth((u-x+13.)/6.)
    polished = smooth((.81-abs(abs(arc-9.)-2.19)+.24*t+.21*g)/.63)
    p.coat(idx,polished*bend*(.79+.37*w+.13*s),'#393837',.99)
    # Maintenance traffic and spill follow the old swept boundary near
    # the outside of the stand. Exposed pale grit at the ends of patches.
    groove = (v-219.)-.37*(u+8.)+.051*(u+8.)**2+.09*g
    p.coat(idx,smooth((.54-abs(groove)+.29*t+.22*g)/.7)*curtailed*.92,
           '#3C3534',1.)
    losses = smooth(.32+.54*g+.46*w+.64*t)
    pale = smooth((2.11-abs(groove-.85)+g+.81*t)/1.2)
    p.coat(idx,losses*pale*curtailed*.91,'#C2B399',.14)
    # At this stop the spill has wicked through exposed aggregate.
    # Powder clings to the edge where it has caught in the old oil.
    for side in (-1.,1.):
        x0 = along+2.33+.47*side
        y0 = cross-side*2.19+.19*g+.15*w
        dark = ((x0+.5*side)/(3.55-.65*side))**2+(y0/(.98+.13*side))**2
        edge = smooth(1.68-dark+.65*t+.52*g+.28*w)
        p.coat(idx,edge*.9,'#342D2A',1.)
        drift = smooth(1.51-((x0+1.3)/5.3)**2-((y0+.35)/1.87)**2+.49*g+.52*t)
        p.coat(idx,(1.-edge)*drift*losses*.78,'#B49E78',.23)
        # Stains from an earlier parking position, offset across the stand.
        old = ((x0-3.8)/3.25)**2+((y0+2.13+.14*x0)/.98)**2
        p.coat(idx,smooth(1.23-old+.48*g+.71*t)*.82,'#423731',1.)
    swept = np.hypot(u-x-4.2,v-y-7.)
    bend = smooth((7.-abs(v-y-3.))/4.)*smooth((x-u-2.)/5.)
    trace = smooth((.56-abs(abs(swept-12.)-2.23)+.11*g+.16*t)/.44)
    p.coat(idx,bend*trace*(.64+.38*w+.32*g),'#D0BE9C',.19)
    # A patch of spilled fuel and clean circles where old drums stood.
    dr = np.sqrt((u+25.62)**2+(.52*(v-221.))**2)
    da = smooth((3.8-dr+.7*w+.55*g+.32*t)/1.6)
    p.coat(idx,da*(.87+.24*g+.14*t),'#393632',.91)
    for x,y in ((-25.,221.),(-26.3,222.1),(-23.7,219.8)):
        ring = np.sqrt((u-x)**2+(v-y)**2)
        p.coat(idx,.91*smooth((.36-ring+.09*t)/.16),'#A9A08C',.46)
    # The short strips of chalk were painted in a previous layout.
    for x,y,l,r,m in TRACES:
        idx,u,v,s,w,g,t = p.window(x-1.5,x+1.5,y-l-.4,y+l+.4)
        dist = abs(u-x-m*(v-y)+.022*t)
        hit = smooth((r+.056-dist)/.084)*smooth((l-abs(v-y)+.21*g)/.47)
        p.coat(idx,hit*(.71+.33*w+.38*g+.44*t),'#D4C8B1',.22)



# Surveyed wheel paths from the hardstand. (v, u), in metres. None
# continues into the apron or into the occupied part of the stand.
RUTS = (((45.,-19.),(82.,-7.1),(108.,-5.9),(155.,-10.2),(196.,-22.9)),
        ((65.,-25.),(108.,-10.),(134.,-6.8),(169.,-5.7),(204.,-2.1)),
        ((48.,63.9),(89.,76.2),(148.,79.6),(178.,86.),(254.,110.1),(300.,153.)))


def traffic(p):
    """Broken-in 2 m gauge paths through the dry service margin. Rut
    bottoms lie close to grade. Lighter loose soil rides the outer lips."""
    for route,opacity in zip(RUTS,(.66,.42,.45)):
        lo,hi = route[0][0],route[-1][0]
        left = min(pt[1] for pt in route)
        right = max(pt[1] for pt in route)
        idx,u,v,s,w,g,t = p.window(left-5.,right+5.,lo,hi)
        # Cubic Hermite centreline and slope, with continuous tangent.
        nodes,values = np.array(route,'f').T
        slope = np.gradient(values,nodes)
        i = np.clip(np.searchsorted(nodes,v)-1,0,len(route)-2)
        length = nodes[i+1]-nodes[i]
        q = (v-nodes[i])/length
        delta = (values[i+1]-values[i])/length
        a = slope[i]
        b = 3.*delta-2.*a-slope[i+1]
        c = a+slope[i+1]-2.*delta
        x = values[i]+q*length*(a+q*(b+q*c))
        tangent = a+q*(2.*b+3.*q*c)
        normal = (u-x)/np.sqrt(1.+tangent*tangent)+.048*w+.036*g+.031*t
        fade = smooth(np.minimum(v-lo,hi-v)/9.5)
        drift = smooth(.62-.33*s+.39*w+.38*g+.27*t)
        visible = opacity*fade*(.17+.83*drift)*(.92+.23*s+.25*g)
        # A wind-blown bar cuts across the older bend below the fin.
        if left>0.:
            visible *= 1.-.82*smooth((32.-abs(v-136.)+4.*w+1.9*g)/19.)
        strip = smooth((1.94-abs(normal)+.29*g+.23*t)/.78)
        p.coat(idx,.62*visible*strip,'#C2AE8B',.36)
        # Repeated trips scour a wide shallow gutter. The last traces
        # are narrow and sharp, split where the older wheel prints wander.
        wheel = abs(normal+.056*np.cos(.13*v))-.99
        hollow = smooth((.46-abs(wheel)+.09*t+.11*g)/.42)
        edge = smooth((.27-abs(wheel-.37)+.06*t+.07*w)/.23)
        track = smooth((.17-abs(wheel-.03+.056*s)+.046*t)/.089)
        p.coat(idx,visible*edge,'#DDC7A0',.05)
        p.coat(idx,visible*hollow,'#675E4C',.83)
        p.coat(idx,visible*track,'#514F46',.96)


def survey():
    p = Soil()
    baked_earth(p)
    lag(p)
    idx,u,v,s,w,g,t = p.window(*MAP_RANGE)
    dark,light = alluvium(np.random.default_rng(796),MAP_RANGE,w,g,t)
    bare = smooth((v-LIP-3.)/24.)*(.62+.38*smooth((v-99.)/105.))
    p.coat(idx,.39*bare*dark,'#656453',.76)
    p.coat(idx,.49*bare*light,'#D4C6A9',.15)
    make_shoulder(p)
    make_bitumen(p)
    deposits(p)
    erode(p)
    make_rough(p)
    pasture(p)
    scours(p)
    traffic(p)
    make_taxi(p)
    make_turnout(p)
    stand_wear(p)
    wind_runs(p)
    gravel(p)
    return p.pack()


def floodplain_map():
    """Dark silt gathers at the edges of old flood channels. Leaves
    islands of paler powder in the loops and occasional short turf."""
    width,height = PAN_PIXELS
    a,b,c,d = PAN_RANGE
    u = a+(np.arange(width,dtype='f')+.5)*((b-a)/width)
    v = (c+(np.arange(height,dtype='f')+.5)*((d-c)/height))[:,None]
    rng = np.random.default_rng(SEED_PAN)
    def vary(x,y):
        return noise(rng,(height,width),x,y,PAN_RANGE)
    # Braided channels with small remnants of the banks.
    roll = vary(69.,102.)
    shingle = vary(11.,54.)
    rough = vary(3.,18.)
    seed = vary(.79,8.)
    flecks = rng.random((height,width),dtype='f')*2.-1.
    flow = .76*roll+.35*shingle+.12*rough+.04*seed+.024*flecks
    bank = smooth(1.1-abs(flow+.14)*8.)
    rill = smooth(1.2-abs(flow-.275)*13.)
    crust = smooth(.5+shingle+.65*rough+.85*seed+.48*flecks)
    sediment = smooth(.21-.76*roll+.71*shingle+.48*rough+.41*seed+.25*flecks)
    # Sparse growth is confined to the edges of a wash. A few small
    # pockets of spent stems survive in these shallow hollows.
    sod = np.zeros_like(roll)
    for sx,offset,l,r,n in STUBBLE:
        y = base.TREES[2]-offset
        x = projected(sx,y)
        norm = ((u-x)/l)**2+((v-y)/r)**2
        sod += smooth(1.16-.34*norm+.28*shingle+.49*rough+.36*seed+.27*flecks)
    for (_,y,_,_,h,_,_),beds in grass_stools():
        if y<400.:
            continue
        for x,cy,l,r,life,_ in beds:
            x0,x1 = np.searchsorted(u,(x-4.*l,x+4.*l))
            y0,y1 = np.searchsorted(v[:,0],(cy-3.5*r,cy+3.5*r))
            area = np.s_[y0:y1,x0:x1]
            yy = v[y0:y1]-cy
            xx = u[None,x0:x1]-x-.18*yy*sin(x)
            den = .18*(xx/l)**2+.25*(yy/r)**2
            grit = .51*rough[area]+.35*seed[area]+.37*flecks[area]
            sod[area] += smooth(1.43-den+grit)*min(1.,life*h*3.65)
    material = np.empty((height,width,4),dtype='f')
    material[:,:,:3] = linear('#C8C8B4')[:3]
    material[:,:,3] = .0
    def layer(amount,colour,matte):
        for j,part in enumerate((*linear(colour)[:3],matte)):
            field = material[:,:,j]
            field += (part-field)*amount
    # Small remnants of the gritty soil continue through the last
    # strip below the trees. Their outlines break into short pixels in
    # the distance and their contrast falls off in the light's dust.
    lag = vary(4.6,19.9)
    gravel = smooth(2.9*(lag+.29*rough+.18*seed+.17*flecks-.21))
    layer(.63*sediment,'#858B7C',.52)
    layer(.43*gravel*(.22+.78*crust),'#686F5F',.83)
    layer(.73*bank*(.29+.71*crust),'#787C58',.65)
    layer(.89*rill*crust,'#716B51',.88)
    dark,light = alluvium(rng,PAN_RANGE,rough,seed,flecks)
    layer(.42*dark,'#686E53',.72)
    layer(.43*light,'#D8D2BE',.18)
    layer(.95*np.minimum(1.,sod)*(.48+.52*crust),'#525834',1.)
    # Feather the local survey back into the unchanged peripheral soil.
    fade = smooth(np.minimum(u-a,b-u)/32.)*smooth((v-c)/59.)*smooth((d-v)/174.)
    for j,part in enumerate((*linear('#D0CBBD')[:3],0.)):
        f = material[:,:,j]
        f[:] = part+(f-part)*fade
    return packed_map('Silt banks',material)


def field_material():
    mat = finish('Dust and cold mix', BASE_CLAY, .89, .18)
    tree = mat.node_tree
    link = tree.links.new
    bs = tree.nodes.get('Principled BSDF')
    def node(key,x,y):
        n = tree.nodes.new('ShaderNode'+key)
        n.location = x,y
        return n
    def grain(source,scale,detail,x,y):
        tex = node('TexNoise', x, y)
        tex.inputs['Scale'].default_value = scale
        tex.inputs['Detail'].default_value = detail
        tex.inputs['Roughness'].default_value = .63
        link(source,tex.inputs['Vector'])
        return tex.outputs[0]
    def remap(inp,a,b,c,d,x,y):
        n = node('MapRange',x,y)
        for i,t in enumerate((a,b,c,d)):
            n.inputs[i+1].default_value=t
        link(inp,n.inputs[0])
        return n.outputs[0]
    def product(a,b,x,y):
        n = node('Math',x,y)
        n.operation = 'MULTIPLY'
        link(a,n.inputs[0])
        link(b,n.inputs[1])
        return n.outputs[0]
    def tint(factor,col,x,y):
        mix = node('MixRGB',x,y)
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        link(col,mix.inputs[1])
        link(factor,mix.inputs[2])
        return mix.outputs[0]
    # Object space is the survey. Each pixel corresponds to a fixed spot
    # of the infield. The detailed plan is embedded when the scene is saved.
    uv = node('TexCoord',-1700,240).outputs['Object']
    def mapped(image,extent,y):
        a,b,c,d = extent
        coords = node('VectorMath',-1450,y)
        coords.operation = 'MULTIPLY_ADD'
        coords.inputs[1].default_value = 1./(b-a),1./(d-c),0.
        coords.inputs[2].default_value = -a/(b-a),-c/(d-c),0.
        link(uv,coords.inputs[0])
        paint = node('TexImage',-1200,y)
        paint.image = image
        paint.extension = 'EXTEND'
        link(coords.outputs[0],paint.inputs['Vector'])
        return paint
    paint = mapped(survey(),MAP_RANGE,600)
    # Crumbs of dry crust and sub-metre corrugation. At this low
    # elevation, long variations in the diffuse read as parallel bands.
    drift = grain(uv,.92,3.,-1160,190)
    fine = grain(uv,2.83,2.,-1160,-250)
    density = remap(drift,.38,.62,.74,1.26,-875,220)
    grit = remap(fine,.34,.66,.58,1.37,-875,-110)
    # Compacted aggregate continues right round the pan, outside the
    # detailed ground plan. Across the far belt the silty top layer is pale.
    apron = node('Attribute',-1600,1140)
    apron.attribute_name = PREFIX+'Shoulder'
    silt = node('Attribute',-1600,910)
    silt.attribute_name = PREFIX+'Dried silt'
    outer = node('MixRGB',-1160,1170)
    link(apron.outputs['Fac'],outer.inputs[0])
    link(paint.outputs[0],outer.inputs[1])
    outer.inputs[2].default_value = linear('#968675')
    pale = node('MixRGB',-884,1020)
    link(silt.outputs['Fac'],pale.inputs[0])
    link(outer.outputs[0],pale.inputs[1])
    pan = mapped(floodplain_map(),PAN_RANGE,1580)
    link(pan.outputs[0],pale.inputs[2])
    color = tint(density,pale.outputs[0],-570,635)
    color = tint(grit,color,-290,580)
    link(color,bs.inputs['Base Color'])
    binder = node('Math',-810,540)
    binder.operation='MAXIMUM'
    soil = node('Math',-1090,816)
    soil.operation = 'MAXIMUM'
    link(paint.outputs[1],soil.inputs[0])
    link(pan.outputs[1],soil.inputs[1])
    link(soil.outputs[0],binder.inputs[0])
    link(apron.outputs['Fac'],binder.inputs[1])
    asphalt = binder.outputs[0]
    rough = remap(asphalt,0.,1.,.912,.835,-575,310)
    var = remap(drift,.26,.74,1.019,.979,-575,20)
    link(product(rough,var,-300,145),bs.inputs['Roughness'])
    spec = remap(asphalt,0.,1.,.197,.32,-575,-260)
    link(spec,bs.inputs['Specular IOR Level'])
    # Grazing light on the mat of bleached fibres in drying silt.
    bs.inputs['Sheen Tint'].default_value = linear('#B8C8CD')
    bs.inputs['Sheen Roughness'].default_value = .61
    link(remap(silt.outputs['Fac'],0.,1.,0.,.25,-1028,-547),bs.inputs['Sheen Weight'])
    # Powder interrupts the film of exposed stone. Its dry burial varies
    # locally, nowhere does the sand carry a uniform grazing reflection.
    dust = node('BsdfDiffuse',95,550)
    dust.inputs['Roughness'].default_value = .48
    link(color,dust.inputs['Color'])
    raise_grain = node('Bump',-295,-202)
    link(fine,raise_grain.inputs['Height'])
    raise_grain.inputs['Distance'].default_value=.014
    raise_grain.inputs['Strength'].default_value=.84
    link(raise_grain.outputs[0],bs.inputs['Normal'])
    link(raise_grain.outputs[0],dust.inputs['Normal'])
    gloss = remap(asphalt,0.,.97,.477,.09,-327,-500)
    far = remap(silt.outputs['Fac'],0.,1.,1.,1.52,-319,-842)
    response = remap(fine,.28,.72,.72,1.26,-555,-684)
    mix = node('MixShader',476,390)
    link(product(product(gloss,response,33,-542),far,222,-384),mix.inputs[0])
    link(dust.outputs[0],mix.inputs[1])
    link(bs.outputs[0],mix.inputs[2])
    # Close to the slabs the fine debris has been rolled and polished.
    # Its grazing reflection survives in patches between the washouts.
    fines = node('Attribute',25,-1490)
    fines.attribute_name = PREFIX+'Compacted fines'
    # Peeling edges between compacted and loose material. Vary
    # coverage faster than the broad shape of the compressed patches.
    flats = remap(drift,.32,.63,.54,1.14,35,-1770)
    peels = remap(fine,.37,.63,.29,1.45,35,-2040)
    mottled = product(flats,peels,294,-1430)
    pressed = product(fines.outputs['Fac'],mottled,550,-1230)
    polish = node('BsdfPrincipled',604,-770)
    polish.inputs['Base Color'].default_value = linear('#9F9381')
    link(remap(fine,.28,.72,.752,.813,289,-1000),polish.inputs['Roughness'])
    lip = node('MixShader',860,-60)
    link(pressed,lip.inputs[0])
    link(mix.outputs[0],lip.inputs[1])
    link(polish.outputs[0],lip.inputs[2])
    out = tree.nodes.get('Material Output')
    # Feather only the distant boundary into the actual world beyond.
    # Geometry extends to the full limit. Keep all indirect light intact.
    edge = node('Attribute',-310,-1010)
    edge.attribute_name = PREFIX+'Boundary'
    ray = node('LightPath',-310,-1290)
    clear = node('BsdfTransparent',498,105)
    sky_edge = node('MixShader',1100,378)
    link(product(edge.outputs['Fac'],ray.outputs['Is Camera Ray'],151,-906),sky_edge.inputs[0])
    link(lip.outputs[0],sky_edge.inputs[1])
    link(clear.outputs[0],sky_edge.inputs[2])
    out.location = (1350,378)
    link(sky_edge.outputs[0],out.inputs[0])
    return mat


def level(u,v):
    # Flush at apron and hardstand. Beyond the traffic keep relief shallow
    # against the 2 degree sun. GROVE has a level planting bed.
    d = v-LIP
    if d<=0. or v>=base.TREES[2]-10.:
        return 0.
    if TURN_LEFT-6.<u<TURN_RIGHT+4. and TURN_NEAR-6.<v<TURN_FAR+5.:
        return 0.
    if v<TURN_NEAR and abs(u-taxi_axis(v))<TAXI_HALF_WIDTH+6.:
        return 0.
    # Wind-polished high spots and small eroded divots, less than
    # a hand's depth. Jitter phase so the shadows do not form ripples.
    phase = 1.3*sin(u*.64-v*.28)+.82*cos(u*1.03+.15*v)
    h = .007*sin(u*.39+v*.22+phase)+.005*cos(u*.11-v*.414+phase*.6)
    h += .01*cos(.18*u+.051*v+.74*phase)
    h += .014*sin(5.34*u+.197*v+3.31*phase)*cos(.84*v+.9*u+phase)
    h += .008*sin(3.*u-1.49*v+.6*phase)
    h *= min(1.,d*.22)
    if d<29.:
        for x,w,r,m in CHIPS:
            mask = max(0., 1.-abs((u-x-m*d)/w))*max(0.,1.-d/(1.7*r))
            h -= .045*mask*min(1.,7.*d)
        for x,w,l in FANS:
            k = d/l
            if k<1.:
                h -= .037*sin(k*pi)*max(0.,1.-abs((u-x-k*1.3)/w)/(.14+k))
    return h


def compacted_fines(x,y):
    # The crushed cement used to bind the shoulder has mostly washed
    # away at the seven chipped lengths and the ends of the saw cuts.
    d = y-LIP
    joint = abs((x-base.SLOT_U+.5*base.SLAB)%base.SLAB-.5*base.SLAB)
    amount = 1.-.54*smooth(1.-joint/1.01)
    for u,l,h,slope in CHIPS:
        amount *= 1.-.93*smooth(1.31-abs(x-u-slope*d)/l)
    depth = 3.22+.83*np.sin(x*.61+d*.36)+.85*np.cos(.93*x-.75*d)
    strip = smooth((depth-d)/2.7)*smooth((x-PAD_LEFT)/11.)*smooth((PAD_RIGHT-x)/11.)
    return np.where(d>=0.,strip*amount,0.)


def land(coll):
    a,b,c,d = base.PLAIN
    # Keep a matched boundary with APRON on every side. Dense only where
    # the glancing view will pick up the low wear of the old shoulder.
    us = sorted(set((a,PAD_LEFT,PAD_RIGHT,b,TURN_LEFT,TURN_RIGHT,
                     PAD_LEFT-1.5,PAD_LEFT-4.,PAD_LEFT-11.,
                     PAD_RIGHT+1.5,PAD_RIGHT+4.,PAD_RIGHT+11.,
                     *range(-60,-20,3),*np.arange(-20.,78.,.76),
                     *range(78,152,3),*range(198,281,12))))
    vs = sorted(set((c,PAD_NEAR-11.,PAD_NEAR-4.,PAD_NEAR-1.5,PAD_NEAR,LIP,LIP+.18,LIP+.53,LIP+1.,LIP+1.6,
                     *range(int(LIP)+2,int(LIP)+18),*range(int(LIP)+18,140,2),
                     *range(140,380,6),TURN_NEAR,TURN_FAR,420.,480.,535.,551.,580.,base.TREES[2],680.,764.,849.,base.TREES[3],977.,1014.,d)))
    pts = [(x,y,level(x,y)) for y in vs for x in us]
    faces = []
    n = len(us)
    for j in range(len(vs)-1):
        for i in range(n-1):
            if PAD_NEAR<=vs[j]<LIP and PAD_LEFT<=us[i]<PAD_RIGHT:
                continue
            k = j*n+i
            faces.append((k,k+1,k+1+n,k+n))
    obj = mesh(coll,'Infield',pts,faces,[field_material()])
    X,Y,_ = np.asarray(pts,'f').T
    out_x = np.maximum(PAD_LEFT-X,X-PAD_RIGHT)
    out_y = np.maximum(PAD_NEAR-Y,Y-LIP)
    dist = np.hypot(np.maximum(out_x,0.),np.maximum(out_y,0.))
    off_map = smooth(np.maximum.reduce((MAP_RANGE[0]+9.-X,X-MAP_RANGE[1]+9.,LIP-Y))/9.)
    edge = .49*off_map*smooth((9.+np.cos(X*.8+Y*.46)*2.8-dist)/8.)
    silt = (.9+.09*np.sin(X*.038-Y*.013))*smooth((Y-312.)/234.)
    # Roots must stay buried with the final trees too. Only taper the
    # remaining 110 m of the plain (around twelve pixels in S2).
    boundary = smooth((Y-base.TREES[3])/(d-base.TREES[3]))
    for name,data in (('Shoulder',edge),('Compacted fines',compacted_fines(X,Y)),
                      ('Dried silt',silt),
                      ('Boundary',boundary)):
        att = obj.data.attributes.new(PREFIX+name,'FLOAT','POINT')
        att.data.foreach_set('value',data.astype('f'))
    obj.data.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    obj.data.update()
    return soil_height(obj)


def soil_height(obj):
    # Use the actual ground triangles. Far from the apron the spacing can
    # exceed a metre, so re-evaluating the analytic surface there lifts
    # spindly outer stems slightly off the mesh.
    data = obj.data
    data.calc_loop_triangles()
    tree = BVHTree.FromPolygons([v.co[:] for v in data.vertices],
                                [t.vertices[:] for t in data.loop_triangles],
                                all_triangles=True)
    def surface(u,v):
        point = tree.ray_cast((u,v,.30),(0.,0.,-1.),.6)[0]
        if point is None:
            raise ValueError('Outside PLAIN ground at %.3f, %.3f'%(u,v))
        return point.z
    return surface


def projected(x,v):
    # At a constant depth the survey projects linearly onto v=0.
    start = base.wide_u(0.,v)
    return (x-start)/(base.wide_u(1.,v)-start)


def plantable(u,v):
    if TURN_LEFT-4.<u<TURN_RIGHT+4. and TURN_NEAR-5.<v<TURN_FAR+5.:
        return False
    if v<TURN_NEAR and abs(u-taxi_axis(v))<TAXI_HALF_WIDTH+3.:
        return False
    for x,y,l,h in BALD:
        if ((u-x)/l)**2+((v-y)/h)**2 < 1.:
            return False
    return True


def leaf(name,col):
    """Thin sun-transmitting foliage, a more golden reverse than front."""
    mat = finish(name,col,.85,.17)
    if name not in ('Bark','Spent'):
        t = mat.node_tree
        bs = t.nodes.get('Principled BSDF')
        back = t.nodes.new('ShaderNodeBsdfTranslucent')
        back.location = (0,480)
        shade = linear(col)
        back.inputs['Color'].default_value = tuple(min(.78,a*k) for a,k in
            zip(shade[:3],(1.16,1.29,1.12)))+(1.,)
        mix = t.nodes.new('ShaderNodeMixShader')
        mix.location = (410,390)
        if name in ('Dried culms','Pale tops','Graminaceous','Ochre','Dry runners','Low olive'):
            transmission = .166
        elif name in ('Roots','Thorn shadow'):
            transmission = .21
        else:
            transmission = .39
        mix.inputs[0].default_value = transmission
        t.links.new(bs.outputs[0],mix.inputs[1])
        t.links.new(back.outputs[0],mix.inputs[2])
        out = t.nodes.get('Material Output')
        out.location = (684,360)
        t.links.new(mix.outputs[0],out.inputs[0])
    return mat


class Brush:
    def __init__(self,surface,cols,material=leaf):
        self.surface = surface
        self.points, self.faces, self.cols = [],[],[]
        self.mats = [material(name,shade) for name,shade in cols]

    def triangle(self,a,b,c,m):
        n = len(self.points)
        self.points.extend((a,b,c))
        self.faces.append((n,n+1,n+2))
        self.cols.append(m)

    def quad(self,a,b,c,d,m):
        n = len(self.points)
        self.points.extend((a,b,c,d))
        self.faces.append((n,n+1,n+2,n+3))
        self.cols.append(m)

    def polygon(self,pts,m):
        n = len(self.points)
        self.points.extend(pts)
        self.faces.append(tuple(range(n,n+len(pts))))
        self.cols.append(m)

    def flush(self,coll,name):
        ob = mesh(coll,name,self.points,self.faces,self.mats,self.cols)
        self.points,self.faces,self.cols = [],[],[]
        return ob


def tuft(batch,rng,u,v,size,m):
    z = batch.surface(u,v)-.017
    # Broad lower sheaves and a few curled standing stems. Each blade
    # stands for a small bundle at this scale (3-5 cm across a pixel).
    lean = rng.uniform(.07,.49)
    # Coarser bunches lodge in the wind at the edge of a swale.
    bed = .835+.112*sin(4.31*u+.56*v)+.084*cos(6.78*v-2.04*u)
    for i in range(rng.randint(4,8)):
        a = rng.uniform(0.,tau)
        k = rng.uniform(.21,.97)
        xx,yy = cos(a),sin(a)
        h = size*(1.08-k*.48)*rng.uniform(.59,1.29)*bed
        w = size*rng.uniform(.032,.09)
        x,y = u+xx*size*.12,v+yy*size*.12
        dx,dy = (xx*k+1.25*lean)*size,(yy*k+.11*lean)*size
        ox,oy = yy*w,-xx*w
        shade = m if i%3 else rng.randrange(1,5)
        root0,root1 = (x+ox,y+oy,z),(x-ox,y-oy,z)
        p,q = x+dx*.44,y+dy*.44
        # Splayed tips sag further than the centre of the clump.
        t = z+h*(.52+.38*k)
        tip = x+dx,y+dy,z+h*(1.-.28*k*k)
        mid0,mid1 = (p+.62*ox,q+.62*oy,t),(p-.62*ox,q-.62*oy,t)
        if h<.114:
            batch.triangle(root0,root1,tip,shade)
        else:
            batch.quad(root0,root1,mid1,mid0,shade if i else 2)
            batch.triangle(mid0,mid1,tip,shade)
        if i==1 and h>.142 and rng.random()<.41:
            p,q,t = u+.34*dx+.1*h,v+.45*dy,z+1.18*h
            end = p+.14*h,q+.05*h,t+.34*h
            batch.triangle((u-.006,v,z),(u+.006,v,z),(p,q,t+.015),0)
            batch.quad((p,q,t),(p-.009,q+.016,t+.126*h),end,(p+.024,q-.012,t+.16*h),1)


def runners(batch):
    """Pockets of grass with a creeping habit. Dry blades bend back to
    earth from low green centres in between the upright bunch grass."""
    rng = random.Random(SEED_RUNNERS)
    for x,y,reach,depth,shear,scale,count in MATS:
        for i in range(count):
            a = x+rng.gauss(0.,.73*reach)
            b = y+rng.gauss(0.,depth)+shear*(a-x)
            size = rng.uniform(.09,.31)*scale
            scatter = rng.uniform(.13,.55)
            tone = rng.choice((2,3,6,6,7))
            for j in range(rng.randint(5,13)):
                u = a+rng.gauss(0.,scatter)
                v = b+rng.gauss(0.,scatter*1.75)
                if not plantable(u,v) or -8.<base.wide_u(u,v)<57.:
                    continue
                z = batch.surface(u,v)-.012
                az = rng.uniform(-pi,pi)
                for blade in range(6):
                    az += rng.uniform(1.9,2.7)
                    lean = rng.uniform(.58,1.57)
                    l = size*rng.uniform(.45,1.23)
                    dx = l*(cos(az)*lean+.39)
                    dy = l*(sin(az)*lean+.034)
                    w = rng.uniform(.052,.125)*l
                    h = z+l*(1.08-.31*lean)
                    m = tone if blade%3 else rng.choice((0,1,2,3,4))
                    # Cross-sections turn with the blade, then twist as
                    # the dry tip falls. Only a few flash at grazing angles.
                    rx,ry = -w*sin(az), w*cos(az)
                    a0 = (u-rx,v-ry,z)
                    a1 = (u+rx,v+ry,z)
                    bx,by = u+.41*dx,v+.41*dy
                    roll = az+.62*sin(3.*az+v)
                    rx,ry = -.64*w*sin(roll),.64*w*cos(roll)
                    b0 = (bx-rx,by-ry,h+.18*w)
                    b1 = (bx+rx,by+ry,h-.18*w)
                    tip = u+dx,v+dy,h+l*rng.uniform(-.46,.28)
                    batch.quad(a0,a1,b1,b0,tone)
                    batch.triangle(b0,b1,tip,m)


def undergrowth(batch):
    """Clumps protected by the wood, with longer sprays downwind. Low
    outer blades bend to the soil. Use the actual centre of each thorn."""
    rng = random.Random(SEED_SHELTER)
    for u,v,height,rich in thorn_plants():
        if not rich:
            continue
        # Exposed stem in a sheltered pocket of longer grass.
        h = min(height,.88)
        for i in range(SHELTER_CLUMPS):
            x,y = u+h*rng.uniform(-.45,1.04),v+h*rng.uniform(-.56,.75)
            if not i:
                x,y = u,v-.05
            tone = rng.choice((0,1,2,3,6,7))
            size = rng.uniform(.13,.27)*(.43+.73*h)
            for j in range(rng.randint(6,10)):
                a,b = x+rng.gauss(.0,.18*h),y+rng.gauss(.0,.35*h)
                if not plantable(a,b):
                    continue
                z = batch.surface(a,b)-.012
                s = size*rng.uniform(.55,1.15)
                # Fan of folded blades. A few taller dry spikes persist.
                for k in range(5):
                    angle = rng.uniform(0.,tau)
                    lift = s*rng.uniform(.54,1.37)
                    side = s*rng.uniform(.35,1.17)
                    dx,dy = side*cos(angle)+.52*lift,side*sin(angle)+.048*lift
                    w = rng.uniform(.048,.125)*s
                    ox,oy = -w*sin(angle),w*cos(angle)
                    p,q = a+.54*dx,b+.54*dy
                    roll = rng.uniform(-.55,.55)
                    peak = z+lift*(1.-.35*side/s)
                    mid0 = p+.66*ox,q+.66*oy,peak+roll*w
                    mid1 = p-.66*ox,q-.66*oy,peak-roll*w
                    tip = a+dx,b+dy,peak+rng.uniform(-.53,.34)*lift
                    batch.quad((a+ox,b+oy,z),(a-ox,b-oy,z),mid1,mid0,rng.choice((2,3,7)))
                    batch.triangle(mid0,mid1,tip,tone)


def island_cover(u,v,x,y,l,r):
    return exp(-.74*((u-x)/l)**2-.67*((v-y)/r)**2)


def build_grass(coll,surface):
    batch = Brush(surface,(('Dried culms','#A59777'),('Pale tops','#BCAF8D'),
                   ('Roots','#857355'),('Graminaceous','#878050'),('Ochre','#957F58'),
                   ('Spent','#58462D'),('Dry runners','#A29B78'),('Low olive','#7E7C57')))
    rng = random.Random(SEED_GRASS)
    forms = random.Random(SEED_BLADE)
    litter = random.Random(SEED_LITTER)
    for row,count in zip(ROUGH,GRASS_GROUPS):
        a,b,y,m,r = row
        for i in range(count):
            x = rng.uniform(a,b)
            q = grass_line(x,row)+rng.gauss(0.,r*.72)
            if not plantable(x,q):
                continue
            hue = rng.choice((0,0,1,2,3))
            reach = rng.uniform(.83,5.8)
            h = rng.uniform(.084,.27)
            for j in range(rng.randint(13,N_TUFTS)):
                u,v = x+rng.gauss(0.,reach*.59),q+rng.gauss(0.,reach*.41)
                if not plantable(u,v):
                    continue
                su = base.wide_u(u,v)
                if -7.<su<21. and rng.random()<.96:
                    continue
                scale = .58 if -10.<su<57. else 1.
                size = h*scale*rng.uniform(.62,1.28)
                if v>TURN_FAR and -9.<su<57.:
                    continue
                tuft(batch,forms,u,v,size,hue)
    for x,y in STRAYS:
        for i in range(N_STRAY):
            tuft(batch,forms,x+rng.gauss(.0,.13),y+rng.gauss(.0,.07),rng.uniform(.13,.29),1)
    for slope,(sx,y,l,r,n,h) in zip(SHEAR,ISLANDS,strict=True):
        x = projected(sx,y)
        # Outliers occur where runoff from the same scrape collects.
        for j in range(rng.randint(41,109)):
            u,v = x+rng.gauss(.0,l*.73),y+rng.gauss(0.,r*.57)
            u += slope*(v-y)
            if plantable(u,v) and not -10.<base.wide_u(u,v)<57.:
                height = rng.uniform(.088,.30)*(.69+.31*island_cover(u-slope*(v-y),v,x,y,l,r))
                tuft(batch,forms,u,v,height,rng.randrange(0,4))
    # Narrow lying clumps, intermittent in the lee of the leading bushes.
    for slope,(sx,y,l,r,n,h) in zip(SHEAR,ISLANDS,strict=True):
        if sx<-15. or sx>67.:
            continue
        x = projected(sx,y)
        for j in range(11*n):
            u = x+l*litter.gauss(.36,.86)
            v = y+r*litter.gauss(.0,.8)
            u += slope*(v-y)
            if plantable(u,v) and not -9.<base.wide_u(u,v)<57.:
                for k in range(litter.randint(4,10)):
                    tuft(batch,litter,u+litter.gauss(.0,.29),v+litter.gauss(.0,.14),
                         litter.uniform(.062,.174),litter.choice((0,2,2,3)))
    runners(batch)
    undergrowth(batch)
    far_stems(batch)
    standing = batch.flush(coll,'Bunch grass')
    stir(standing,surface)
    for x,y in STEMS:
        for i in range(N_SPENT):
            u,v = x+rng.gauss(0.,.35),y+rng.gauss(0.,.28)
            z = batch.surface(u,v)-.014
            b = rng.uniform(.12,.42)
            batch.triangle((u,v,z),(u+.031,v+.023,z),(u+b,v+rng.uniform(-.2,.2),z+rng.uniform(.035,.108)),5)
    batch.flush(coll,'Spent stems')


def far_stems(batch):
    rng = random.Random(SEED_STUBBLE)
    for sx,offset,l,r,count in STUBBLE:
        y = base.TREES[2]-offset
        x = projected(sx,y)
        centroids = [(x+rng.gauss(.0,l), y+rng.gauss(0.,r),
                      rng.uniform(.32,1.80),rng.choice((0,1,2,3)),rng.uniform(.09,.218)) for _ in range(N_CENTRES)]
        for i in range(count):
            a,b,w,m,height = rng.choice(centroids)
            u,v = a+rng.gauss(.0,w),b+rng.gauss(.0,2.15*w)
            tuft(batch,rng,u,v,height*rng.uniform(.46,1.29),m)


def stir(ob,surface):
    """Advected bend modes. The roots stay fixed at grade. The high stalks
    lean a few cm along WIND_UV and flutter independently of the tree line.
    """
    wind = np.array(base.WIND_UV,'f')/base.WIND_SPEED
    pts = np.empty(len(ob.data.vertices)*3,'f')
    ob.data.vertices.foreach_get('co',pts)
    pts = pts.reshape((-1,3))
    x,y,z = pts.T
    floor = np.array([surface(float(u),float(v)) for u,v in zip(x,y)],'f')
    disp = (.37*np.maximum(0.,z-floor-.02)**1.54)[:,None]*wind
    disp[:,2] -= disp[:,0]*.24
    ob.shape_key_add(name=PREFIX+'At rest',from_mix=False)
    keys = ob.data.shape_keys
    keys.name = PREFIX+'Dry grass'
    for i,(span,amp) in enumerate(((2.24,.77),(.87,.27))):
        phase = (x+.087*y)*tau/span+.67*np.sin(y*1.41+i)+.34*np.cos(x*3.1-i)
        for j,mode in enumerate((np.sin,np.cos)):
            key = ob.shape_key_add(name=PREFIX+'Lean %d.%d'%(i,j),from_mix=False)
            key.slider_min = -1.
            co = pts+disp*mode(phase)[:,None]*amp
            key.data.foreach_set('co',co.ravel())
            for f in range(-6,225,3):
                s = f/base.FPS
                speed = s*base.WIND_SPEED*.69+.081*sin(s*4.5)+.09*cos(s*2.3-i)
                lull = .23+.52*exp(-((f-41.-i*3.)/19.)**2)+.19*sin(s*2.7+.43*i)**2
                key.value = lull*(cos(speed*tau/span) if not j else -sin(speed*tau/span))
                key.keyframe_insert('value',frame=f)
    keys.animation_data.action.name = PREFIX+'Stir of grass'


def twig(batch,p,q,w,r):
    # Three sided tapered branch. A fine side shoot becomes one section
    # only when it is narrower than a pixel in both views.
    x,y,z = p
    u,v,t = q
    if w<.008:
        batch.triangle((x-w,y,z),(x+w,y,z),q,0)
        return
    a,b = [],[]
    for k in range(3):
        s,c = sin(k*tau/3), cos(k*tau/3)
        a.append((x+w*c,y+w*s,z))
        b.append((u+r*c,v+r*s,t))
    for k in range(3):
        batch.quad(a[k-1],a[k],b[k],b[k-1],0)


def spray(batch,rng,foot,tip,scale,tone,rich):
    twig(batch,foot,tip,.0054,.001)
    dx,dy,dz = (b-a for a,b in zip(foot,tip))
    n = rng.randint(8,12) if rich else rng.randint(4,7)
    angle = rng.uniform(0.,tau)
    for i in range(n):
        f = rng.uniform(.17,1.)
        u,v,z = foot[0]+dx*f,foot[1]+dy*f,foot[2]+dz*f
        angle += rng.uniform(2.,3.14)
        l = scale*rng.uniform(.047,.128)
        x,y = cos(angle)*l,sin(angle)*l
        h = l*rng.uniform(-.42,.76)
        w = rng.uniform(.123,.368)
        mid = z+h*.55+l*.25
        batch.quad((u,v,z),(u+.53*x-w*y,v+.53*y+w*x,mid-.012),
                   (u+x,v+y,z+h),(u+.57*x+w*y,v+.57*y-w*x,mid+.006),
                   tone if i%3 else rng.choice((1,2,3,4,5)))


def thorn(batch,rng,habit,x,y,size,rich):
    """Mostly open multi-stem bushes. Offset leaders and squat lateral
    sprays cast broken shadows, a few shoots have already lost their leaves.
    """
    z = batch.surface(x,y)-.027
    radius = size*rng.uniform(.92,1.42)
    tone = rng.choice((2,3,4,2))
    basal = rng.uniform(.07,.27)*size
    # From low, grazing-damaged stools to taller, open thorn. One side
    # of a stool often keeps its long leaders above the younger brush.
    tall = habit.uniform(.69,1.04)
    high_side = habit.uniform(-.42,.46)
    flush = habit.uniform(.59,.96)
    pole = habit.uniform(.64,1.22)
    heart = x+rng.uniform(-.084,.13)*size,y+rng.uniform(-.11,.11)*size,z+basal
    twig(batch,(x,y,z),heart,.041*size,.022*size)
    n = rng.randint(6,9)
    angle = rng.uniform(0.,tau)
    span = rng.uniform(.58,1.24)
    for i in range(n):
        angle += rng.uniform(1.71,3.09)
        dist = .07 if not i else rng.uniform(.35,1.)
        cx,cy = radius*cos(angle)*dist,radius*sin(angle)*dist*span
        h = size*(.87-.23*dist*dist)*rng.uniform(.71,1.)
        h *= min(1.,max(.36,tall+high_side*cos(angle)))
        top = x+cx*.79+.16*size,y+cy*.69,z+h*.79
        joint = x+.28*cx+.04*size,y+.35*cy,z+(.45*h+.26*basal)
        twig(batch,heart,joint,.015*size,.011*size)
        twig(batch,joint,top,.011*size,.006*size)
        for k in range(rng.randint(5,8) if rich else rng.randint(3,5)):
            a = rng.uniform(0.,tau)
            u,v = top[0]+.15*cx+.23*size*cos(a),top[1]+.14*cy+.198*size*sin(a)
            t = top[2]+size*rng.uniform(-.033,.18)*pole
            twig(batch,top,(u,v,t),.007,.005)
            jcol = tone if k%3 else rng.choice((1,2,2,4,5))
            for j in range(rng.choice((2,2,3))):
                b = a+2.4*j
                end = (u+size*.21*cos(b),v+.20*size*sin(b),t+size*rng.uniform(-.024,.19))
                if rng.random()>flush:
                    twig(batch,(u,v,t),end,.004,.001)
                else:
                    spray(batch,rng,(u,v,t),end,min(1.17,.34+size*.74),jcol,rich)


def thorn_plants():
    """Replay the same layout for the ground map, straw and branches."""
    rng = random.Random(SEED_THORN)
    for slope,(sx,y,l,r,n,h) in zip(SHEAR,ISLANDS,strict=True):
        x = projected(sx,y)
        for i in range(n):
            for attempt in range(64):
                u,v = x+rng.uniform(-l*.8,l*.8),y+rng.uniform(-r*.85,r*.85)
                u += slope*(v-y)
                if plantable(u,v) and not any(a<base.wide_u(u,v)<b for a,b in CLEAR_RUNS):
                    break
            else:
                raise ValueError('Thorn group conflicts with hardstanding near %s'%sx)
            height = h*(1. if i==0 else rng.uniform(.46,.91))
            yield u,v,height,-14.<sx<67.


def build_scrub(coll,surface):
    batch = Brush(surface,(('Bark','#71604A'),('Dead thorn','#A6926B'),('Olive','#76804F'),
                   ('Thorn shadow','#707448'),('Underleaf','#889365'),('After drought','#ADA273')))
    forms = random.Random(SEED_TWIG)
    basal = random.Random(SEED_BASAL)
    habit = random.Random(SEED_HABIT)
    for u,v,height,rich in thorn_plants():
        thorn(batch,forms,habit,u,v,height,rich)
        coppice(batch,basal,u,v,height)
    batch.flush(coll,'Broken thorn')


def shale(b,rng,u,v,radius,m):
    """A small sliver of aggregate half buried in the compacted layer."""
    n = rng.choice((4,4,5,5,6))
    angle = rng.random()*tau
    h = radius*rng.uniform(.067,.20)
    squeeze = rng.uniform(.42,.94)
    scale = rng.uniform(.55,.94)
    z = b.surface(u,v)-min(h*.53,.0016)
    lower,upper = [],[]
    tilt = rng.uniform(-.34,.34)
    for i in range(n):
        k = tau*(i+rng.uniform(-.21,.21))/n
        a = radius*rng.uniform(.78,1.12)
        s,c = a*sin(k)*squeeze,a*cos(k)
        x = c*cos(angle)-s*sin(angle)
        y = c*sin(angle)+s*cos(angle)
        lower.append((u+x,v+y,z-.012-h*.44))
        upper.append((u+x*scale,v+y*scale,z+h*(.81+tilt*cos(k)+rng.uniform(-.12,.1))))
    for i in range(n):
        b.quad(lower[i-1],lower[i],upper[i],upper[i-1],m)
    b.polygon(upper,m)


def lodged(b):
    """Washed gravel caught where water leaves a joint. Little clusters
    of stripped grass get caught against the stone after the water goes."""
    rng = random.Random(SEED_LODGED)
    for u,reach,pitch,count in LODGED:
        # A few nests at the leading sides, each thinning out to leeward.
        for i in range(count):
            q = rng.random()**1.53
            x = u+q*reach
            d = .13+(.21+.64*q)*rng.random()+q*pitch
            y = LIP+d
            a = rng.uniform(.034,.105)*(1.-.56*q)
            shale(b,rng,x,y,a,rng.choice((0,0,1,1,1,2,2,3)))
            if i%4 or q>.39:
                continue
            for j in range(rng.randint(5,12)):
                angle = rng.gauss(.19,.62)
                l = rng.uniform(.056,.30)
                r = rng.uniform(.006,.017)
                h = rng.uniform(.019,.066)
                u0,v0 = x+rng.gauss(0.,.048),max(LIP+.054,y+rng.gauss(0.,.067))
                u1,v1 = u0+l*cos(angle),max(LIP+.03,v0+l*sin(angle))
                jx,jy = .6*u0+.4*u1,.6*v0+.4*v1
                z0,z1 = b.surface(u0,v0)-.008,b.surface(u1,v1)+h*rng.uniform(.12,.99)
                mid = z0+h
                m = rng.choice((0,0,2,2,2,3))
                b.quad((u0,v0,z0),(u0,v0,z0+r),(jx,jy,mid+r),(jx,jy,mid),m)
                b.triangle((jx,jy,mid),(jx,jy,mid+r),(u1,v1,z1),m)


def crumble(coll,surface):
    # Gravel dragged free at the lip, washed into erosion fans, sorting
    # in the wind. Larger dark chips at the seat of a break, smaller
    # pale grit in the runs. The bald spaces between them stay clean.
    rng = random.Random(SEED_CHIP)
    b = Brush(surface,(('Joint ballast','#A69A83'),('Stone','#BCB3A3'),
               ('Leached fines','#AE8A62'),('Clinker','#827466'),
               ('Tar cake','#70685D'),('Broken clay','#AA6B4C')),
              lambda name,col:finish(name,col,.82,.35))
    for i,(x,l,h,m) in enumerate(CHIPS):
        for j in range(CHIP_LOAD[i]):
            w = rng.random()**1.3
            d = rng.uniform(.13,.72)+w*3.62*h
            a = rng.gauss(0.,.53)
            u,v = x+a*l+m*d,LIP+d
            r = rng.uniform(.016,.066)*(1.1-.54*w)
            # A few flat broken pieces remain in the hollow. Never cross
            # the edge or lift a ridge in front of the 2 degree sun.
            if j%7==0 and w<.52:
                r = min(d*.79,.117,r*1.98)
            shale(b,rng,u,v,r, rng.choice((0,0,1,2,3,4)))
    for x,w,l in FANS:
        for j in range(FAN_LOAD):
            q = rng.uniform(.11,1.04)
            a = rng.choice((-1.,1.))
            u,v = x+q*1.3+a*w*(.12+.72*q)*rng.gauss(.84,.24),LIP+l*q
            r = rng.uniform(.015,.054)*(1.1-.35*q)
            shale(b,rng,u,v,r,rng.choice((0,0,1,1,2,3,5)))
    lodged(b)
    b.flush(coll,'Washed aggregate')
    for i,(x,y,l,r) in enumerate(GRIT):
        # Nothing loose on the second stand. The last streak is only dust.
        if TURN_NEAR<=y<=TURN_FAR:
            continue
        for j in range(WIND_LOAD[i]):
            q = (.17 if j%6 else -.64)+rng.gauss(-.32,.29)
            u,v = x+l*q,y+.087*l*q+r*rng.gauss(0.,.95)
            a = rng.uniform(.014,.041)*min(1.2,1.-.35*q)
            shale(b,rng,u,v,a,rng.choice((0,1,2,2,3,5)))
    b.flush(coll,'Sorted gravel')


def coppice(batch,forms,x,y,h):
    # Small live and spent side shoots. The stem of a distant shrub is
    # thinner than a single sample, so what roots it is chiefly this
    # rough low skirt of foliage and the broken light reaching through it.
    z = batch.surface(x,y)-.023
    for n in range(forms.randint(14,22)):
        a = forms.random()*tau
        r = forms.uniform(.10,.72)*h
        foot = x+r*cos(a)*.44,y+r*sin(a)*.44,z
        apex = x+r*cos(a),y+r*sin(a),z+forms.uniform(.11,.51)*h
        twig(batch,foot,apex,.009,.006)
        for j in range(forms.randint(1,3)):
            b = a+forms.uniform(-1.3,1.3)
            tip = apex[0]+.15*h*cos(b),apex[1]+.13*h*sin(b),apex[2]+.08*h
            spray(batch,forms,apex,tip,.48+.45*h, forms.choice((1,2,2,3,4)),False)


def wind_rotation(put,connect,rest,bend):
    """Rooted sprays in a moving gust. Evaluate wind at each clump in
    the survey, independently of its orientation. The gust front travels
    downwind at about 1 m/s and settles before the last bar."""
    time = put('GeometryNodeInputSceneTime',-2010,-201)
    wind = put('ShaderNodeVectorMath',-1800,-232)
    wind.operation = 'SCALE'
    wind.inputs[0].default_value=(-1.01,-.088,0.)
    connect(time.outputs['Seconds'],wind.inputs['Scale'])
    pos = put('GeometryNodeInputPosition',-1778,-78)
    sample = put('ShaderNodeVectorMath',-1570,-103)
    sample.operation = 'ADD'
    connect(pos.outputs[0],sample.inputs[0])
    connect(wind.outputs[0],sample.inputs[1])
    gust = put('ShaderNodeTexNoise',-1370,-102)
    gust.inputs['Scale'].default_value = .78
    gust.inputs['Detail'].default_value = 1.73
    gust.inputs['Roughness'].default_value = .5
    connect(sample.outputs[0],gust.inputs[0])
    swing = put('ShaderNodeMapRange',-1142,-110)
    connect(gust.outputs['Fac'],swing.inputs[0])
    for k,x in enumerate((.24,.76,-.6*bend,1.2*bend)):
        swing.inputs[k+1].default_value=x
    gusts = put('ShaderNodeMath',-929,-135)
    gusts.operation = 'MULTIPLY'
    connect(swing.outputs[0],gusts.inputs[0])
    amount = gusts.inputs[1]
    for f,value in ((-10,.43),(13,.52),(27,.69),(40,1.),(54,.77),
                    (71,.35),(88,.41),(109,.28),(131,.39),(163,.32),(217,.41)):
        amount.default_value=value
        amount.keyframe_insert('default_value',frame=f)
    gusts.id_data.animation_data.action.name=gusts.id_data.name+' breeze'
    angle = put('ShaderNodeVectorMath',-722,-337)
    angle.operation = 'SCALE'
    angle.inputs[0].default_value=(-.0872,.9962,0.)
    connect(gusts.outputs[0],angle.inputs['Scale'])
    rot = put('FunctionNodeRotateRotation',-315,-79)
    rot.rotation_space = 'GLOBAL'
    connect(rest,rot.inputs['Rotation'])
    connect(angle.outputs[0],rot.inputs['Rotate By'])
    return rot.outputs[0]


def scatter(coll,name,library,places,bend=0.):
    """Sparse clusters on the surveyed ground. Each placement has a
    stable variant, Euler rotation and nonuniform scale, all in the file.
    The library collection is private to this point mesh."""
    points,variants,angle,scale = zip(*places)
    ob = mesh(coll,name,points,[],[])
    for title,kind,values in (('Turn','FLOAT_VECTOR',angle),('Size','FLOAT_VECTOR',scale),
                               ('Form','INT',variants)):
        attr = ob.data.attributes.new(PREFIX+title,kind,'POINT')
        if kind=='INT':
            attr.data.foreach_set('value',np.array(values,'i'))
        else:
            attr.data.foreach_set('vector',np.array(values,'f').ravel())
    group = bpy.data.node_groups.new(PREFIX+name,'GeometryNodeTree')
    group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def put(kind,x,y):
        n = group.nodes.new(kind)
        n.location = (x,y)
        return n
    connect = group.links.new
    points_in = put('NodeGroupInput',-580,490)
    out = put('NodeGroupOutput',290,490)
    inst = put('GeometryNodeInstanceOnPoints',0,490)
    inst.inputs['Pick Instance'].default_value = True
    src = put('GeometryNodeCollectionInfo',-580,330)
    src.inputs['Collection'].default_value = library
    src.inputs['Separate Children'].default_value = True
    src.inputs['Reset Children'].default_value = True
    connect(points_in.outputs[0],inst.inputs['Points'])
    connect(src.outputs[0],inst.inputs['Instance'])
    for title,kind,slot,level in (('Form','INT','Instance Index',130),
                                  ('Turn','FLOAT_VECTOR','Rotation',-80),
                                  ('Size','FLOAT_VECTOR','Scale',-287)):
        attr = put('GeometryNodeInputNamedAttribute',-565 if slot=='Rotation' else -321,level)
        attr.data_type = kind
        attr.inputs['Name'].default_value = PREFIX+title
        value = attr.outputs['Attribute']
        if slot=='Rotation' and bend:
            value = wind_rotation(put,connect,value,bend)
        connect(value,inst.inputs[slot])
    connect(inst.outputs[0],out.inputs[0])
    ob.modifiers.new(PREFIX+name,'NODES').node_group=group


# Centres of gravel pockets in the old scours, at the mouths and forks of
# the three fans and where the bank of rough has been worn bare. x,y, radii,
# clast count. No loose stones on the apron, service spur or remote stand.
FLOORS = ((-13.3,44.3,1.4,3.7,19),(-8.3,51.2,2.4,1.6,24),
          (-1.4,55.7,1.1,3.6,13),(13.45,44.6,.74,1.1,16),
          (18.1,50.7,2.6,3.8,33),(26.8,47.9,1.7,1.4,17),
          (35.4,43.1,2.4,1.1,18),(43.7,55.2,2.7,2.4,11),
          (58.6,53.4,2.9,3.1,22),(67.9,45.2,1.7,2.9,39),
          (-17.6,94.,1.3,3.5,21),(-13.5,122.3,1.8,5.5,13),
          (-5.2,66.8,2.4,6.4,12),(3.7,92.1,2.3,5.4,14),
          (9.8,79.8,1.2,3.2,7),(50.8,85.,3.2,3.1,9),
          (66.4,99.6,3.,5.,21),(81.3,120.1,3.,5.,17),
          (-14.,158.3,2.3,6.4,20),(-26.9,274.,3.7,8.6,27),
          (87.,179.3,2.9,4.,26),(112.,296.,5.1,8.,25))


def coarse_lag(coll,surface):
    """Loose clasts project only a few pixels above grade. One picked
    edge in light, a darker foot, a broken little shadow towards us."""
    lib = bpy.data.collections.new(PREFIX+'Scour stones')
    stone = Brush(None,(('Weathered clay','#9D755D'),('Fresh break','#978E80'),
               ('Sandy crust','#BDAF91'),('Calcrete','#CABDA6'),('Buried edge','#938270'),
               ('Washed gravel','#8F8B80'),('Basalt','#68635D')),
               lambda name,col:finish(name,col,.76,.32))
    rng = random.Random(53771)
    for j in range(10):
        n = rng.randrange(5,8)
        flat = rng.uniform(.58,.94)
        h = rng.uniform(.18,.29)
        r = rng.uniform(.48,.85)
        base_ring,waist,top = [],[],[]
        tilt = rng.uniform(-.073,.084)
        for i in range(n):
            a = tau*(i+rng.uniform(-.23,.23))/n
            x,y = cos(a)*rng.uniform(.38,.54),sin(a)*flat*rng.uniform(.35,.53)
            base_ring.append((x*.83,y*.87,-.16))
            waist.append((x,y,(h+tilt*x)*rng.uniform(.11,.6)))
            top.append((x*r-.041,y*r+.027,h+tilt*x+rng.uniform(-.045,.03)))
        tone = (1,5,2,0,3,6,5,3,2,1)[j]
        for k in range(n):
            stone.quad(base_ring[k-1],base_ring[k],waist[k],waist[k-1],4 if k%3 else tone)
            stone.quad(waist[k-1],waist[k],top[k],top[k-1],tone)
        stone.polygon(top,tone if j%3 else 2)
        stone.flush(lib,'Clast %02d'%j)
    places = []
    for x,y,l,r,count in FLOORS:
        # Vary the spacing of the pockets within each fan.
        beds = [(rng.gauss(x,.82*l),rng.gauss(y,.68*r),rng.uniform(.1,.64))
                for _ in range(2+count//7)]
        for i in range(count):
            for attempt in range(21):
                a,b,rad = rng.choice(beds)
                u,v = rng.gauss(a,l*rad),rng.gauss(b,r*rad)
                if v<LIP+.38 or TURN_NEAR-1.<v<TURN_FAR+1. and TURN_LEFT-1.<u<TURN_RIGHT+1.:
                    continue
                if v<TURN_NEAR and abs(u-taxi_axis(v))<TAXI_HALF_WIDTH+3.:
                    continue
                if -13.1<base.wide_u(u,v)<64.:
                    break
            else:
                continue
            d = rng.uniform(.056,.12)+.28*rng.random()**2.95
            if -7.<base.wide_u(u,v)<50.:
                d *= .71
            # Most of a gravel cobble is below the crust. Only its
            # broken upper faces and short lee shadow should show.
            burial = .058+.027*sin(.88*u+1.21*v)
            if v<LIP+24.:
                # Near the concrete the roller has crushed the crests.
                # Broad flat chips sit further in and show less dark flank.
                d = min(d,.146)+.61*max(0.,d-.146)
                burial += .012+.077*max(0.,d-.15)/.16
            loc = u,v,surface(u,v)-burial*d
            rot = rng.uniform(-.14,.13),rng.uniform(-.18,.22),rng.random()*tau
            width = rng.uniform(.78,1.16)
            height = rng.uniform(.63,1.) * (.84 if v<LIP+24. else 1.)
            scale = d,d*width,d*height
            places.append((loc,rng.randrange(10),rot,scale))
    # The gravel that winnows out of each pocket is finer, flatter,
    # paler and more widely dispersed than the remaining clasts.
    rng = random.Random(4854)
    for x,y,l,r,count in FLOORS:
        for j in range(2+count//7):
            u0,v0 = x+rng.gauss(.1,l*.94),y+rng.gauss(0.,r*.85)
            radius = rng.uniform(.27,1.94)
            for i in range(rng.randrange(12,66)):
                u = u0+rng.gauss(.18,radius)
                v = v0+rng.gauss(0.,radius*1.42)
                if v<LIP+.28 or TURN_NEAR-2.<v<TURN_FAR+2. and TURN_LEFT-2.<u<TURN_RIGHT+2.:
                    continue
                if v<TURN_NEAR and abs(u-taxi_axis(v))<TAXI_HALF_WIDTH+3.:
                    continue
                if not -13.1<base.wide_u(u,v)<63.9:
                    continue
                d = rng.uniform(.04,.136)
                loc = u,v,surface(u,v)-.034*d
                rot = rng.uniform(-.09,.09),rng.uniform(-.11,.11),rng.random()*tau
                scale = d,d*rng.uniform(.61,1.26),d*rng.uniform(.29,.64)
                places.append((loc,rng.choice((0,2,3,4,7,8)),rot,scale))
    scatter(coll,'Coarse gravel',lib,places)


# Rough sheltered pieces of turf, patches of sun-killed straw and the
# ends of shallow swales. Projected u, v, u and v radii, typical height,
# number of little bunches and of thorn stools. Preserve long intervals
# of unrestricted sight over the pan behind the nose and crown.
VERGES = (
    (-12.91,129.,2.6,9.4,.34,101,5),(-9.86,148.,2.,5.4,.20,34,1),
    (-11.6,175.,4.,5.,.16,68,2),(-11.6,287.,4.1,16.,.26,121,7),
    (-12.8,329.,3.,8.,.24,48,2),(-9.2,383.,2.9,11.,.2,39,1),
    (2.6,318.,4.5,15.,.17,47,0),(12.1,321.,4.1,9.,.14,23,0),
    (30.8,372.,7.1,17.,.17,78,0),(41.72,466.,2.4,32.,.136,22,0),
    (58.9,138.,3.7,7.,.19,77,3),(62.3,159.,6.,13.,.29,124,8),
    (62.1,209.,3.,9.,.34,41,2),(60.4,238.,5.3,12.,.19,66,3),
    (59.7,293.,4.,23.,.35,92,6),(62.7,325.,5.,11.,.32,104,7),
    (-11.8,541.,7.7,17.,.36,65,5),(-7.8,688.,9.,16.,.31,81,4),
    (-5.7,846.,4.4,29.,.34,38,4),(4.1,714.,8.9,33.,.31,95,6),
    (7.6,573.,6.8,17.,.22,81,4),(15.2,678.,7.,12.,.25,63,3),
    (22.2,600.,8.4,14.,.21,99,2),(32.9,536.,11.,15.,.24,91,4),
    (40.4,722.,13.2,18.,.23,57,2),(42.34,529.,6.4,22.,.26,73,1),
    (57.1,832.,9.,29.,.38,114,7),(61.7,542.,7.2,21.,.3,82,5))


def sheaf_brush():
    return Brush(None,(('Straw neck','#AB9266'),('Grazed ends','#D4BD89'),
               ('Dark heart','#6F6547'),('Couch','#747C4C'),('Rush','#859062'),
               ('Spent','#645038'),('Silver stem','#AEA783'),('Low olive','#72764B')))


def sheaf_forms():
    """Uneven fans of straw, a split at the base, rain-flattened
    blades near the ground and sharper seed stems over the green core."""
    lib = bpy.data.collections.new(PREFIX+'Last grasses')
    b = sheaf_brush()
    rng = random.Random(3776)
    for j in range(10):
        tone = (0,7,6,2,4,1,3,7,4,5)[j]
        # Origin pinned just above root level. The low ends are buried
        # deep enough to allow a few degrees of motion in either direction.
        reach = rng.uniform(.51,1.33)
        lean = rng.uniform(.01,.53)
        for i in range(rng.randrange(16,29)):
            a = rng.random()*tau
            side = rng.uniform(.04,1.03)
            lift = rng.uniform(.61,1.18)*(1.-.41*side)
            x = rng.gauss(0.,.096)
            y = rng.gauss(0.,.104)
            dx = cos(a)*side*reach+lean
            dy = sin(a)*side*reach
            r = rng.uniform(.034,.093)
            ox,oy = -r*sin(a),r*cos(a)
            butt = x-ox,y-oy,-.154
            foot = x+ox,y+oy,-.154
            p,q = x+dx*.42,y+dy*.35
            h = lift*(.46+.52*side)
            m0,m1 = (p-.67*ox,q-.67*oy,h),(p+.67*ox,q+.67*oy,h)
            tip = x+dx,y+dy,lift*(1.-.57*side**3)
            b.quad(butt,foot,m1,m0,tone if i%4 else 2)
            b.triangle(m0,m1,tip,tone if i%3 else rng.choice((0,1,4,6)))
        for i in range(j%4):
            x,y = rng.uniform(-.36,.29)+lean*.9,rng.uniform(-.28,.28)
            h = rng.uniform(.82,1.4)
            b.triangle((-.027,0.,-.145),(.03,.015,-.145),(x,y,h+.09),0)
            b.quad((x-.02,y,h-.083),(x+.045,y-.03,h+.093),
                   (x+.21,y+.023,h+.26),(x+.116,y+.02,h+.071),1 if i else 6)
        b.flush(lib,'Sward %02d'%j)
    return lib


def seed_ground(coll,surface):
    lib = sheaf_forms()
    rng = random.Random(54165)
    places = []
    def tuft_at(u,v,h,form,squat=1.):
        w = rng.uniform(.77,1.59)*h
        rot = rng.uniform(-.16,.16),rng.uniform(.05,.33),rng.uniform(-1.84,1.84)
        scale = w,w*rng.uniform(.79,1.38),h*squat
        places.append(((u,v,surface(u,v)-.006),form,rot,scale))

    for (sx,y,l,r,h,num,n),centres in grass_stools():
        for i in range(num):
            a,b,rx,ry,life,m = rng.choice(centres)
            # The strongest shoots thicken the centre. Outlying ones
            # flatten or bleach and give way to naked gravel.
            dx,dy = rng.gauss(0.,.93),rng.gauss(0.,.91)
            u,v = a+dx*rx+.16*dy*ry*sin(a),b+dy*ry
            if not plantable(u,v) or not -13.8<base.wide_u(u,v)<64.:
                continue
            size = h*life*rng.uniform(.64,1.46)
            lift = .49+.51*exp(-.52*(dx*dx+dy*dy))
            tuft_at(u,v,size,m if i%3 else rng.randrange(10),lift)
            for j in range(rng.choice((0,1,1,2,4))):
                du,dv = rng.gauss(.49,.96)*size,rng.gauss(.0,1.1)*size
                if plantable(u+du,v+dv):
                    tuft_at(u+du,v+dv,size*rng.uniform(.75,1.42),rng.choice((2,4,6,7,9)),
                            lift*rng.uniform(.27,.54))
    # Lodged litter among the stones, some isolated taller pale sprays.
    # The living clumps stay well clear of the hard surfaces.
    for x,y in STEMS:
        if not -13.8<base.wide_u(x,y)<64.:
            continue
        for i in range(rng.randint(11,31)):
            u,v = x+rng.gauss(.04,.42),y+rng.gauss(.0,.68)
            if plantable(u,v):
                tuft_at(u,v,rng.uniform(.12,.31),9,rng.uniform(.25,.55))
    for x,y in STRAYS:
        for i in range(rng.randrange(5,11)):
            u,v = x+rng.gauss(.04,.43),y+rng.gauss(.0,.9)
            if plantable(u,v):
                tuft_at(u,v,rng.uniform(.235,.49),rng.choice((0,2,3,6)),rng.uniform(.39,1.01))
    # The old banks expose bare pockets of clay where the fibres
    # stick out at their margins. We leave the centre of each clear.
    rng = random.Random(5982)
    for x,y,l,r in ((-4.,441.,2.6,21.), (23.,376.,4.1,10.), (43.,421.,6.2,17.),
                    (108.2,348.,9.6,19.),(136.,305.,3.,8.), (-17.9,94.,1.8,4.4),
                    (-16.1,143.,1.3,6.),(81.7,123.,2.6,6.)):
        for i in range(rng.randrange(8,20)):
            az = rng.uniform(-2.6,.73)+x
            ax = x+cos(az)*l*rng.uniform(.6,1.14)
            ay = y+sin(az)*r*rng.uniform(.47,1.41)
            w = rng.uniform(.36,1.14)
            for j in range(rng.randrange(7,21)):
                u,v = rng.gauss(ax,.71*w),rng.gauss(ay,1.57*w)
                if not plantable(u,v):
                    continue
                tuft_at(u,v,rng.uniform(.09,.25),rng.choice((1,2,5,6,9)),rng.uniform(.21,.48))
    for x,y in ((-16.,103.),(-13.8,121.),(5.6,81.),(74.3,98.),(84.,117.)):
        for j in range(rng.randrange(13,34)):
            u,v = rng.gauss(x,.56),rng.gauss(y,1.4)
            if plantable(u,v):
                aged = (6,1,9) if j%3==0 else (2,9,9)
                tuft_at(u,v,rng.uniform(.14,.32),rng.choice(aged),rng.uniform(.1,.29))
    for u,v,n in ((-10.,50.8,11),(-.84,45.6,18),(16.1,46.1,17),
                  (27.,47.4,7),(36.6,43.7,20),(57.2,55.6,23),(67.2,46.1,16)):
        for k in range(n):
            spread = rng.expovariate(1.62)
            x,y = u+spread+rng.gauss(.0,.22),v+.21*spread+rng.gauss(.0,.56)
            tuft_at(x,y,rng.uniform(.077,.24),rng.choice((1,5,6,9)),
                    rng.uniform(.14,.44)/(1.+spread))
    scatter(coll,'Leeward straw',lib,places,.29)


def scrub_forms():
    lib = bpy.data.collections.new(PREFIX+'Young thorn')
    stems = Brush(None,(('Bark','#736654'),('Thorn shadow','#52583B'),('Small leaf','#667D51'),
               ('Sun leaf','#878F63'),('Dun bud','#988257'),('Old bud','#81734F'),
               ('Dry thorn','#9E9787'),('Twigs','#867D6B')))
    rng = random.Random(19876)
    for j in range(10):
        dry = j>=8
        habit = rng.uniform(.68,1.36)
        rise = rng.uniform(-.32,.36)
        colour = (3,1,4,2,5,1,3,2,6,7)[j]
        # Fingers split well below the horizontal sprays. Some dead
        # wood projects right through the thin part of the canopy.
        ax,ay = rng.uniform(-.11,.14),rng.uniform(-.08,.09)
        knee = ax,ay,rng.uniform(.09,.26)
        twig(stems,(0.,0.,-.14),knee,.061,.039)
        for b in range(7 if dry else 6):
            az = (b+1)*2.39996+rng.uniform(-.45,.45)
            spread = .2 if not b else rng.uniform(.46,1.1)
            u,v = habit*cos(az)*spread,habit*sin(az)*spread
            h = min(1.,max(.33,rng.uniform(.77,.98)-spread*.27+rise*cos(az)))
            a = ax+u*.43,ay+v*.43,h*.55
            c = u+.12,v,h*.9
            twig(stems,knee,a,.026,.022)
            twig(stems,a,c,.019,.013)
            for q in range(3 if dry else 2):
                angle = az+2.4*q+rng.uniform(-.76,.76)
                dx,dy = .29*cos(angle),.29*sin(angle)
                apex = c[0]+dx,c[1]+dy,min(1.13,c[2]+rng.uniform(.015,.31))
                twig(stems,c,apex,.011,.003)
                if dry:
                    mid = tuple(.55*x+.45*y for x,y in zip(c,apex))
                    end = mid[0]-dy*.68,mid[1]+dx*.68,mid[2]+.14
                    stems.triangle((mid[0]-.015,*mid[1:]),(mid[0]+.013,*mid[1:]),end,colour)
                    continue
                if rng.random()>.91:
                    continue
                # Irregular folded sprays, with a few bare spaces. Each
                # stands in for several overlapping packets of leaflets.
                for k in range(rng.randrange(4,9)):
                    angle += 2.4
                    f = rng.uniform(.08,1.03)
                    x,y,z = (p*(1.-f)+r*f for p,r in zip(c,apex))
                    d = rng.uniform(.092,.33)
                    ux,uy = d*cos(angle),d*sin(angle)
                    r = rng.uniform(.17,.41)
                    height = rng.uniform(-.083,.179)
                    p = x+.47*ux-r*uy,y+.47*uy+r*ux,z+.13*d+height*.67
                    q = x+.53*ux+r*uy,y+.53*uy-r*ux,z-.11*d+height*.43
                    tip = x+ux,y+uy,z+height
                    stems.quad((x,y,z),p,tip,q,colour if k%4 else rng.choice((1,2,3,5)))
        if dry:
            stems.cols[:] = [rng.choice((6,6,7)) if not m else m for m in stems.cols]
        stems.flush(lib,'Sapling %02d'%j)
    return lib


def low_thorn(coll,surface):
    rng = random.Random(7856)
    bushes = []
    for (sx,y,l,r,h,num,n),nodes in grass_stools():
        for i in range(n):
            for attempt in range(20):
                x,b,rx,ry,life,m = rng.choice(nodes)
                u,v = x+rng.gauss(.08,rx*.69),b+rng.gauss(0.,ry*.69)
                su = base.wide_u(u,v)
                if not plantable(u,v) or not -13.3<su<63.8:
                    continue
                if y<400. and -9.5<su<57.8:
                    continue
                if y<400. and v<126.:
                    continue
                break
            else:
                continue
            scale = h*rng.uniform(1.01,2.14)*(.79+.32*life)
            if y>490.:
                scale *= 1.49
            if not i:
                scale *= 1.25
            scale = min(1.01,scale)
            dry = len(bushes)%10==5
            form = rng.randrange(8,10) if dry else rng.randrange(8)
            wide = scale*rng.uniform(.67,1.35)
            rot = (rng.uniform(-.09,.09),rng.uniform(-.12,.14),rng.uniform(-pi,pi))
            place = (u,v,surface(u,v)-.011)
            bushes.append((place,form,rot,(wide,rng.uniform(.7,1.2)*wide,scale)))
    scatter(coll,'Thorn remnants',scrub_forms(),bushes)


def field_marks(coll,surface):
    """Old unlit guides set back from the worn surfacing. A battered
    whitewashed casing, a rusting pin. No diagonal crosses the flight line."""
    b = Brush(surface,(('Tyre casing','#4C4942'),('Old lime','#BAAE8C'),
           ('Lime worn','#8F8870'),('Dull oxide','#804836'),('Steel post','#554A40')),
           lambda name,col:finish(name,col,.77,.29))
    rng = random.Random(46854)
    def band(x,y,z,r,n,profile,tint,lean=0.):
        start = rng.uniform(0.,tau)
        offsets = [rng.uniform(.925,1.065) for _ in range(n)]
        old = []
        for i,(h,f) in enumerate(profile):
            ring = []
            for k in range(n):
                az = start+tau*k/n
                radius = r*f*offsets[k]
                ring.append((x+radius*cos(az)+lean*h,y+radius*sin(az),
                             z+h+.021*r*sin(3.*az)+.043*r*cos(az)))
            if i:
                for k in range(n):
                    tone = tint[i-1]
                    if tone==1 and rng.random()<.41:
                        tone = 2 if rng.random()<.76 else 0
                    b.quad(old[k-1],old[k],ring[k],ring[k-1],tone)
            old = ring
        b.polygon(ring,4 if lean else 0)
    # The pin has gone missing in the other casing on the hardstand.
    for u,v,r,l,lean in ((-18.2,153.7,.34,.72,-.26),(-25.51,218.31,.33,.14,0.)):
        z = surface(u,v)-.035
        band(u,v,z,r,12,((-.05,.77),(.043,1.),(.143,.97),(.193,.79),
                         (.203,.58),(.146,.52),(.018,.53)),(0,2,1,1,0,0))
        if l>.16:
            band(u,v,z,r*.173,6,((-.04,1.),(.51*l,.88),(.84*l,.83),(l,.82)),
                 (4,3,1),lean)
    b.flush(coll,'Old guides')


def empties(coll,surface):
    """Small unmarked drums tucked into the back of the old turn.
    Pressed hoops, dented sides and rims worn through to dull steel."""
    b = Brush(surface,(('Oxide red','#985B44'),('Sun grey','#C2B9A2'),
                 ('Bitumen tin','#8C918B'),('Lip of tin','#94816A'),
                 ('Dark iron','#423D36'),('Burnished steel','#A39D93')),
                 lambda name,col:finish(name,col,.61,.31))
    rng = random.Random(377)
    n = 12
    profile = ((.0,.296),(.025,.302),(.047,.287),
               (.273,.287),(.305,.306),(.323,.287),
               (.567,.287),(.598,.305),(.623,.287),
               (.841,.287),(.863,.304),(.89,.301),(.887,.278),(.87,.27))
    # Two upright, one rolled away, end facing across the field.
    for j,(u,v,yaw) in enumerate(((-26.63,222.5,-.68),(-26.11,225.54,.13),
                                  (-24.01,211.8,-.72))):
        z = surface(u,v)-.005
        fallen = j==2
        c,s = cos(yaw),sin(yaw)
        def point(x,y,h):
            if fallen:
                x,y,h = h-.445,y,.303-x
            elif j==1:
                x,y,h = .94*x,.94*y,.84*h
            return (u+c*x-s*y,v+s*x+c*y,z+h)
        offset = [rng.uniform(-.06,.006) for i in range(n)]
        old = []
        for row,(h,r) in enumerate(profile):
            ring = []
            for k in range(n):
                a = tau*k/n
                side = offset[k] if row in (2,3,5,6,8,9) else 0.
                ring.append(point((r+side)*cos(a),(r+side)*sin(a),h))
            if row:
                for k in range(n):
                    tint = (0,1,2)[j]
                    if row in (1,2,11,12,13):
                        tint = rng.choice((3,4,5))
                    elif row in (4,7) and rng.random()<.41:
                        tint = 3
                    elif row in (8,9,10) and j==0:
                        tint = 1 if k%5 else 3
                    b.quad(old[k-1],old[k],ring[k],ring[k-1],tint)
            else:
                b.polygon(ring[::-1],3)
            old = ring
        b.polygon(old,j)
        b.polygon([point(.176+.043*cos(i*tau/6),.046+.043*sin(i*tau/6),.876)
                   for i in range(6)],4)
    b.flush(coll,'Empties')


def build():
    coll = bpy.data.collections.new('PLAIN')
    bpy.context.scene.collection.children.link(coll)
    surface = land(coll)
    crumble(coll,surface)
    coarse_lag(coll,surface)
    build_grass(coll,surface)
    build_scrub(coll,surface)
    seed_ground(coll,surface)
    low_thorn(coll,surface)
    field_marks(coll,surface)
    empties(coll,surface)
