"""MOCR-2 | clock header, faceted screen surround and indoor colours.

The drawing on a timing cell is a small incandescent projection. The masks
below are drawn at build time and packed. The two banks share a timebase,
but each changing cell carries its own native stepped UV offset.
"""
import bpy
import math
import random
from math import pi, sin, cos, tan
import numpy as np
from mathutils import Vector
import craft
import base
import shared

SEED = 691020
END_FRAME = 216
PANELS_PER_BANK = 4
FLAG_YAW = -.885
FABRIC_X, FABRIC_Y = 156, 92
EDGE = base.BOARD_C / 2
END = EDGE + base.BOARD_SIDE + base.INNER
BANKS = ((-END, -EDGE), (-EDGE, EDGE), (EDGE, END))
NAME = 'BOARD_'
PITCH = .114
# The two-digit hours bank has space for a wider break after the legend.
# Keep the full time clear of the gallery-side edge throughout the S1 pan.
GMT_OFFSET = .059
GMT_LEGEND = -.600
NUMERAL_H = .118
NAME_H = .108
SCALE_H = .063
GET_POWER = 4.60
AMBER = (1., .266, .023, 1.)         # ~2100 K, linear
DIM_CELLS = {('GET', 1): .625, ('GET', 4): .743, ('GET', 6): .94,
             ('GMT', 0): .67, ('GMT', 4): .77}
HOT_CELLS = {('GET', 2): 1.19, ('GMT', 3): 1.18}
# Off-axis lamp seating, in fractions of one cell's illumination.
# Positive slopes put the hot side of the lens to the right or above.
LAMP_SLOPES = {
    'GET': ((.06,.13),(.28,.07),(-.11,-.166),(-.15,.35),(.23,-.08),(.17,-.365),(-.22,.25)),
    'GMT': ((-.08,.14),(-.16,-.21),(.19,.14),(.25,-.14),(-.22,.10),(.13,-.26)),
}
# Shims in the channels tip each pane a fraction of a degree. The GMT
# pane catches the strip just above its figures in the opening view.
TILT = (.009, .007, .0166, -.007, -.002, .004, .007, .011, .008)
GLASS_SAMPLES = (136,48)
RAIL_REPAIRS = (5, 7, 9)
REPLACEMENT_HEADS = ((5,1),(6,-1),(9,1),(15,-1))
SHIFTED = {2:.016, 4:-.014}
CRESCENTS = {2:(1,True,.097),3:(-1,False,.143),4:(-1,True,.122)}
DUST_COUNT, WIPE_COUNT, GET_WIPE_COUNT = 340, 205, 372
HEAD_SIDES, HOOK_SIDES = 24, 10
TOUCHED = ((0,1),(1,-1),(2,1),(3,1))
SCUFFS = ((-8.958,.224,.31),(-6.595,.245,.175),(8.014,.209,.221))
PANEL_OFFSETS = ((0,.003,0,-.002,0),(0,-.003,.002,0,0),(0,0,.003,-.001,0))
ATLAS_W, ATLAS_H, COLS = 160, 280, 6
MASK_GAP = 19
ALPHABET = '0123456789:GETMBNSCRHIY'
FIELD_W, FIELD_H = .84, 1.47
# Each line is a start followed by lines or cubic Beziers in mask coordinates.
# Y up. Slightly squared loops, thin stems and a short, unmistakeable flag on 1.
DRAW = {
'0': [[(.20,1),(.014,1,.004,.865,.004,.50),(.004,.15,.016,0,.20,0),
        (.384,0,.396,.15,.396,.50),(.396,.865,.386,1,.20,1)]],
'1': [[(.067,.865),(.218,1),(.235,1),(.235,0)],[(.092,0),(.372,0)]],
'2': [[(0,.79),(.018,.923,.087,1,.196,1),(.35,1,.40,.88,.40,.737),
        (.40,.49,.085,.346,0,.055),(0,0),(.408,0)]],
'3': [[(.003,.854),(.07,1.066,.386,1.07,.386,.769),
        (.386,.585,.287,.52,.119,.52),(.27,.52,.41,.46,.41,.261),
        (.41,-.035,.093,-.092,0,.154)]],
'4': [[(.335,0),(.335,1),(.28,1),(-.024,.308),(.464,.308)]],
'5': [[(.388,1),(.042,1),(.023,.561),(.092,.624,.40,.702,.40,.315),
        (.40,-.050,.106,-.083,0,.118)]],
'6': [[(.371,.900),(.235,1.14,0,.984,0,.443),(0,.092,.07,0,.203,0),
        (.33,0,.398,.09,.398,.295),(.398,.674,.10,.654,.006,.46)]],
'7': [[(-.005,1),(.424,1),(.217,.557,.153,.298,.114,0)]],
'8': [[(.2,.53),(.056,.591,.019,.653,.019,.777),(.019,1.073,.381,1.073,.381,.777),
        (.381,.653,.344,.591,.2,.53),(.013,.452,0,.358,0,.25),
        (0,-.087,.4,-.087,.4,.25),(.4,.358,.387,.452,.2,.53)]],
'9': [[(.015,.113),(.157,-.14,.402,-.008,.402,.56),(.402,.878,.35,1,.205,1),
        (.075,1,0,.904,0,.701),(0,.35,.31,.326,.4,.538)]],
':': [[(.2,.831),(.2,.831)],[(.2,.150),(.2,.150)]],
'G': [[(.398,.827),(.356,1.05,.12,1.077,.051,.813),
        (-.036,.507,-.034,0,.203,0),(.28,0,.354,.036,.40,.11),(.40,.46),(.216,.46)]],
'E': [[(.392,1),(0,1),(0,0),(.403,0)],[(0,.53),(.303,.53)]],
'T': [[(-.024,1),(.424,1)],[(.2,1),(.2,0)]],
'M': [[(-.043,0),(-.043,1),(.2,.206),(.447,1),(.447,0)]],
'B': [[(0,0),(0,1),(.158,1),(.465,1,.451,.54,.167,.54),(0,.54)],
      [(.167,.54),(.48,.54,.47,0,.176,0),(0,0)]],
'N': [[(0,0),(0,1),(.40,0),(.40,1)]],
'S': [[(.39,.85),(.31,1.09,.006,1.029,.006,.761),(.006,.511,.40,.454,.40,.244),
        (.40,-.065,.079,-.067,0,.125)]],
'C': [[(.39,.84),(.315,1.144,0,1.089,0,.5),(0,-.08,.31,-.15,.40,.154)]],
'R': [[(0,0),(0,1),(.146,1),(.483,1,.483,.484,.146,.484),(0,.484)],
      [(.146,.484),(.435,0)]],
'H': [[(0,0),(0,1)],[(.4,0),(.4,1)],[(0,.518),(.4,.518)]],
'I': [[(.2,1),(.2,0)]],
'Y': [[(-.016,1),(.2,.54),(.416,1)],[(.2,.54),(.2,0)]]
}


class Board(shared._Kit):
    def __init__(self):
        super().__init__('BOARD')
        self.collection = bpy.data.collections.new('BOARD')
        bpy.context.scene.collection.children.link(self.collection)
        self.rng = random.Random(SEED)
        self.timing_mats = {}

    def _name(self, name):
        return NAME + name

    def block(self, name, u, z, w, h, v, depth, mat, edge=0.):
        """u and z at centre. v at the front skin."""
        return self.box(name, base.wall(u,z,v+depth/2), (w,depth,h), mat,
                        None, (0,0,base.wall_rot(u)), edge)

    def bank(self, name, span, bottom, top, face, back, mat, radius=.001):
        """Miter to the bisector on both bends, even well behind the screens."""
        lo, hi = span
        mid = (lo+hi)*.5
        a = base.wall_rot(mid)
        def point(u,v,z):
            du = u-mid
            if abs(u) == EDGE:
                du += v*tan(base.WING_YAW/2)*(1 if abs(mid)<EDGE else -1)*math.copysign(1,u)
            x,y,z = base.wall(mid,z,v)
            return x+du*cos(a),y+du*sin(a),z
        verts = [point(u,v,z) for z in (bottom,top)
                 for u,v in ((lo,face),(hi,face),(hi,back),(lo,back))]
        faces = [(3,2,1,0),(4,5,6,7)]+[(j,(j+1)%4,(j+1)%4+4,j+4) for j in range(4)]
        return self.mesh(name,verts,faces,mat,None,bevel=radius)


def finishes(b):
    b.ash = b.mat('Body','868178',.08,.51,noise=30,bump=.00023)
    craft.vary(b.ash,hue=.013,value=.21,rough=.10,scale=5.,seed=62.)
    b.back = b.mat('Photographic black','211F23',.06,.65,noise=15)
    b.foot = b.mat('Kickplate','3B3635',.15,.59,noise=29)
    b.reveal = b.mat('Seal',shared.CARBON,0.,.68,noise=35)
    b.frame = b.mat('Stove enamel','C1C2B9',.05,.36,noise=135,bump=.00026)
    b.refit = b.mat('Service enamel','BDC9C9',.08,.294,noise=80,bump=.00022)
    b.old_paint = b.mat('Original finish','A9A699',.11,.471,noise=71,bump=.00031)
    b.flash = b.mat('Primer line','5F5349',.21,.55,noise=84)
    b.lacquer = b.mat('Witness lacquer','9F503A',.03,.34,noise=115)
    b.resin = b.mat('Old glue','B6A380',.02,.55,noise=55,bump=.00024)
    paint = b.frame.node_tree.nodes['Principled BSDF']
    paint.inputs['Coat Weight'].default_value = .22
    paint.inputs['Coat Roughness'].default_value = .216
    b.rail = b.mat('Aluminium',shared.DURAL,.69,.297,noise=21)
    b.older = b.mat('Aluminium aged','878279',.46,.49,noise=30,bump=.00004)
    b.bright = b.mat('Bright edges',shared.DURAL,.78,.188,noise=40)
    b.dull = b.mat('Brushed black','353238',.38,.36,noise=34)
    b.clip = b.mat('Spring steel','A8A59D',.78,.252,noise=35)
    b.nickel = b.mat('Nickel plate','E1DDCE',.79,.204,noise=60)
    b.edge = b.mat('Spun stock','ADB5B3',.68,.274,noise=21)
    b.glass = diffuser(b,'Rear diffuser')
    b.mask = b.mat('Lamp baffles','2C293A',.05,.48,noise=24)
    b.shoe = b.mat('Bevel in smoke','584C44',.34,.31,noise=52)
    craft.vary(b.shoe,hue=.013,value=.22,rough=.11,scale=22.,seed=83.)
    b.filter = optical_cover(b)
    b.dust = b.mat('Dry dust','8B8271',.03,.67)
    b.rubber = b.mat('Rubber transfer','4F4843',0,.63)
    b.gasket = b.mat('Perished seal','57514E',.01,.61,noise=21)
    b.panels = [b.mat('Wall %d'%i,c,.04,.51,noise=16,bump=.00018)
                for i,c in enumerate(('9A9990','A19D92','99988D','9D9A94'))]
    b.brass = b.mat('Brass','D4B671',.72,.293,noise=24)
    b.verdigris = b.mat('Old brass','907848',.63,.45,noise=31)
    b.pole = b.mat('Lacquered brass','DEC58C',.42,.285,noise=25)
    b.pole.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = .35
    draw_marks(b.pole,6)
    for i,m in enumerate((b.refit,b.old_paint,b.resin,b.flash)):
        craft.vary(m,hue=.012,value=.194,rough=.15,scale=28.,seed=i+109.)
    for i,m in enumerate((b.frame,b.clip,b.older,b.rail,b.brass,b.verdigris,*b.panels)):
        craft.vary(m,hue=.011,value=.14 if i<6 else .136,rough=.11,
                   scale=9. if i<6 else 3.7,seed=i+7)
    for i,m in enumerate(b.panels):
        craft.grime(m,amount=.545,height=.55,streaks=False,seed=i+3.)
    for i,m in enumerate((b.rail,b.older,b.clip,b.brass,b.verdigris)):
        draw_marks(m,i)
    draw_marks(b.edge,5)


def diffuser(b,name):
    # A continuous finish across lit and unlit areas of the rear glass.
    # World coordinates keep the grain registered between separate cells.
    mat = b.mat(name,'3A354E',.03,.53,noise=10)
    mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .34
    tree = mat.node_tree
    tex = next(n for n in tree.nodes if n.type=='TEX_COORD')
    grain = next(n for n in tree.nodes if n.type=='TEX_NOISE')
    tree.nodes.remove(tex)
    point = tree.nodes.new('ShaderNodeNewGeometry')
    point.location = (-1120,412)
    tree.links.new(point.outputs['Position'],grain.inputs['Vector'])
    return mat


def draw_marks(m,i):
    # Brushing in the long axis of the stock, patchier on older metal.
    nt = m.node_tree
    new,link = nt.nodes.new, nt.links.new
    point = new('ShaderNodeTexCoord')
    point.location = (-1330,-580)
    stretch = new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (5,100,305) if i in (2,5) else (310,130,7)
    stretch.location = (-1090,-580)
    link(point.outputs['Object'],stretch.inputs[0])
    grain = new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 1
    grain.inputs['Detail'].default_value = 2
    grain.location = (-830,-580)
    link(stretch.outputs[0],grain.inputs['Vector'])
    bump = new('ShaderNodeBump')
    bump.location = (-420,-580)
    bump.inputs['Distance'].default_value = .00022 if i==2 else .00015
    bump.inputs['Strength'].default_value = .55
    link(grain.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],nt.nodes['Principled BSDF'].inputs['Normal'])


def used_sill(rail,index,pitch):
    """Dirt at the channel and burnished enamel where the glass comes out.
    The spring traps a dark line around its seat. Cleaning misses the
    corners and polishes the adjacent paint in the direction of the rail.
    Only the three long-lens lengths need a close surface."""
    w,h = 1792,48
    rng = np.random.default_rng(SEED+index*89)
    x = np.linspace(-pitch*.5,pitch*.5,w,dtype=np.float32)[None,:]
    z = np.linspace(.042,0.,h,dtype=np.float32)[:,None]
    grit = rng.random((h,w),dtype=np.float32)
    def fall(t):
        return np.exp(-t*t)
    dx = pitch*.5-abs(x)
    dust = (.17*fall(dx/.021)+.11*fall(dx/.076)
           +.36*fall(z/.0055)+.16*fall((z-.042)/.003))
    polish = np.zeros_like(dust)
    for side in (-1,1):
        pos = side*(pitch*.5-.122)+SHIFTED.get(index,0.)
        # Footprint of a removed clip and its replacement.
        off = x-pos
        radius = .0225 if 2*index+(side>0) in RAIL_REPAIRS else .0195
        gap = np.maximum(abs(off)-radius, z-.023)
        dust += .47*fall(gap/.0047)+.28*fall(gap/.017)
        dust += .19*fall((off-.011*side)/.048)*fall((z-.013)/.026)
        # Shallow glancing strokes from wiping against the obstruction.
        u = off+side*.061
        polish += fall(u/.061)*fall((z-.026-.042*u)/.012)
        for _ in range(5):
            width = rng.uniform(.0006,.0022)
            y = rng.uniform(.014,.037)+rng.uniform(-.066,.075)*u
            scratch = fall((z-y)/width)*fall((u+rng.uniform(-.03,.019))/rng.uniform(.017,.085))
            dust += rng.uniform(.06,.31)*scratch
            polish += .55*scratch
    blot = .89+.19*np.cos(83*x+22*z)+.14*np.cos(310*x-183*z)
    dust *= blot*(.53+grit*.96)
    polish *= .65+grit*.55
    buf = np.ones((h,w,4),np.float32)
    buf[:,:,0] = np.clip(dust,0.,1.)
    buf[:,:,1] = np.clip(.5+.29*dust-.30*polish,0.,1.)
    img = bpy.data.images.new(NAME+'Channel wear %02d'%index,width=w,height=h,alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(buf.ravel())
    img.update()
    img.pack()
    mat = rail.data.materials[0].copy()
    mat.name = NAME+'Sill enamel %02d'%index
    rail.data.materials[0] = mat
    uv = rail.data.uv_layers.new()
    for coord,loop in zip(uv.data,rail.data.loops):
        k = loop.vertex_index
        coord.uv = (float(k%4 in (1,2)),float(k>=4))
    new = mat.node_tree.nodes.new
    link = mat.node_tree.links.new
    basecoat = mat.node_tree.nodes['Principled BSDF']
    tex = new('ShaderNodeTexImage')
    tex.location = (-825,646)
    tex.extension = 'EXTEND'
    tex.image = img
    split = new('ShaderNodeSeparateColor')
    split.location = (-488,646)
    link(tex.outputs['Color'],split.inputs[0])
    col = basecoat.inputs['Base Color']
    shade = new('ShaderNodeMixRGB')
    shade.location = (-211,730)
    shade.inputs[2].default_value = shared._rgba('534336')
    link(split.outputs[0],shade.inputs[0])
    link(col.links[0].from_socket,shade.inputs[1])
    link(shade.outputs[0],col)
    rough = basecoat.inputs['Roughness']
    offset = new('ShaderNodeMath')
    offset.operation = 'SUBTRACT'
    offset.location = (-292,482)
    link(split.outputs[1],offset.inputs[0])
    offset.inputs[1].default_value = .5
    value = new('ShaderNodeMath')
    value.operation = 'ADD'
    value.location = (-93,482)
    link(rough.links[0].from_socket,value.inputs[0])
    link(offset.outputs[0],value.inputs[1])
    link(value.outputs[0],rough)


def fascias(b,j,span):
    # Each upper timing unit can be pulled separately. A flush joint
    # in the cover strips between units, a longer joint in the corner cap.
    first,last = span
    pitch = base.CLOCK_PITCH if j==1 else base.BOARD_SIDE/3
    k = 3*j
    left = base.CLOCK_U[k]+pitch/2
    right = base.CLOCK_U[k+2]-pitch/2
    for k,(a,d) in enumerate(((first,left-.0012),(left+.0012,right-.00095),(right+.00095,last))):
        i = 3*j+k
        # Splices on three units stand a little off the centre line of
        # the mullion. The middle lintel has had a fresh coat of paint.
        dx = (.0017 if j==1 else -.0011 if j==0 else .0013)
        lo = a+(dx if k==1 else 0.)
        hi = d+(dx if k==0 else 0.)
        b.bank('Top closure',(lo,hi),base.CLOCK_Z+base.CLOCK_H/2,base.HEAD_Z,
               -.041+.0012*sin(i*7.9),.019,b.refit if i==3 else b.frame,.0015)
        rail = b.bank('Head rail',(a,d),base.SCREEN_TOP+.038,base.CLOCK_Z-base.CLOCK_H/2,
                      -.047,.020,b.old_paint if i==2 else b.frame,.00235)
        if 2<=i<=4:
            used_sill(rail,i,pitch)
    for a,d in ((first,right-.0018),(right+.0018,last)):
        b.bank('Cap ridge',(a,d),base.HEAD_Z-.010,base.HEAD_Z+.004,
               -.053,-.040,b.edge,.002)
    # Flexible seal between the removable casings and the fixed soffit.
    b.bank('Felt strip',span,base.HEAD_Z+.001,base.HEAD_Z+.017,
           -.014,.015,b.dull,.002)


def wall_body(b):
    """A dark, continuous light stop behind the three independent banks."""
    for j,span in enumerate(BANKS):
        b.bank('Backing',span,.002,base.HEAD_Z,.025,.51,b.back)
        # Separate lengths of sheet above the header. Narrow dark seams,
        # staggered a little relative to the demountable timer fronts.
        panel = (span[1]-span[0])/3
        for k in range(3):
            lo,hi = span[0]+k*panel,span[0]+(k+1)*panel
            b.bank('Soffit',(lo+.0012 if k else span[0],hi-.0012 if k<2 else span[1]),
                   base.HEAD_Z,base.CEILINGS[0][2]-.001,.016,.51,b.ash,.002)
        fascias(b,j,span)
        b.bank('Rubber skirting',span,0,.116,.018,.024,b.foot,.001)
        b.bank('Shadow base',span,.105,.144,-.019,.017,b.reveal,.002)
        a,z = span
        cuts = [a+(z-a)*i/PANELS_PER_BANK+dx for i,dx in enumerate(PANEL_OFFSETS[j])]
        for i,(lo,hi) in enumerate(zip(cuts,cuts[1:])):
            offset = b.rng.uniform(-.001,.001)
            bot,top = .121+offset, base.SCREEN_Z-.042
            b.block('Plain panel', (lo+hi)/2, (bot+top)/2,hi-lo-.016,top-bot,
                    -.027+offset,.043,b.rng.choice(b.panels),.0045)
            # Rubber of six different ages in the panel gaps. Some has
            # receded into the reveal, others have rolled towards the aisle.
            if i and PANEL_OFFSETS[j][i]:
                gap = .016
                side = math.copysign(1.,PANEL_OFFSETS[j][i])
                width = (4.5+1.88*sin(3*j+5*i))*.001
                b.block('Edge seal',lo+side*(gap-width)*.5,(bot+top)*.5,width,
                        top-bot-.009,-.023+.0031*cos(j+2*i),.032,b.gasket,.0017)
            b.block('Bottom fold',(lo+hi)/2,bot+.006,hi-lo-.021,.011,-.0285+offset,
                    .006,b.old_paint if (i+j)%3 else b.older,.0028)
        b.bank('Plinth reveal',span,base.SCREEN_Z-.045,base.SCREEN_Z-.033,-.024,.020,b.reveal)
    # Narrow folded returns at the two outside ends.
    for s in (-1,1):
        b.block('End cheek',s*(END+.028),base.HEAD_Z/2,.055,base.HEAD_Z,
                -.038,.55,b.frame,.004)


def apertures(b):
    # Recede toward the projection plane at the inside of each moulding.
    # This keeps even the outermost tick labels clear at the S1 angle.
    h,mid = base.SCREEN_H,base.SCREEN_Z+base.SCREEN_H/2
    for i,u in enumerate(base.SCREEN_U):
        w = base.SCREEN_W if i == 2 else base.SQUARE
        for s in (-1,1):
            x = u+s*(w/2+.017)
            b.block('Jamb',x,mid,.032,h,-.006,.030,b.frame,.001)
            profile(b,'Light trap',x,mid,h-.002,
                    [(s*(a-.017),v) for a,v in
                     ((.0005,-.006),(.007,-.016),(.020,-.022),(.020,-.005),(.0005,-.005))],
                    b.reveal,.0004,True)
            profile(b,'Sloped stile',x,mid,h-.001,
                    [(s*(a-.017),v) for a,v in
                     ((.008,-.015),(.011,-.021),(.017,-.026),(.030,-.026),
                      (.034,-.021),(.034,-.006),(.022,-.006),(.021,-.018))],
                    b.rail,.001,True)
            b.block('Trim seam',u+s*(w/2+.027),mid,.002,h-.004,-.0265,.001,
                    b.older,.0003)
            for sign in (-1,1):
                slotted(b,u+s*(w/2+.021),mid+sign*(h/2-.032),-.026,
                        (i+1)*2.669+s*1.4+sign,b.older,.0046)
            z = mid+s*(h/2+.019)
            profile(b,'Projection rail',u,z,w+.067,
                    [(v,s*(a-.019)) for v,a in
                     ((-.011,.002),(-.020,.010),(-.041,.018),(-.044,.021),
                      (-.044,.035),(-.042,.038),(.019,.038),(.019,.002))],
                    b.frame,.0014)
            profile(b,'Black flock',u,z,w+.0005,
                    [(v,s*(a-.019)) for v,a in
                     ((-.009,.0004),(-.019,.003),(-.028,.012),(-.024,.012),
                      (-.015,.005),(-.004,.002))],b.reveal,.00052)
            b.block('Polished lip',u,mid+s*(h/2+.021),w+.066,.005,-.0465,.006,b.edge,.002)
            b.block('Rebate',u,mid+s*(h/2+.034),w+.066,.0022,-.0445,.002,b.older,.0005)
    for s in (-1,1):
        b.block('Bend stile',s*(EDGE+.0525),mid,.033,h+.076,-.024,.047,b.frame,.002)
        for dz in (0,-1,1):
            # Saddle plate and two end caps stop the angled joint.
            if dz:
                z=mid+dz*(h/2+.019)
                b.block('Splice cap',s*(EDGE+.027),z,.063,.038,-.052,.029,b.frame,.0022)
            else:
                b.block('Joint saddle',s*(EDGE+.019),mid,.036,h,-.026,.049,b.frame,.002)
                b.cyl('Joint cover',base.wall(s*EDGE,mid,-.021),.0105,h-.002,b.rail,None,n=20)
        # A bead in the vertical hairline between the two split cover strips.
        b.cyl('Angle bead',base.wall(s*EDGE,base.CLOCK_Z,-.037),.0095,base.CLOCK_H-.001,b.frame,None,n=18)



def profile(b,name,u,z,length,shape,material,edge=.0005,vertical=False):
    """Extrusion of a folded edge. Profile in v,z or (vertical) in u,v."""
    n = len(shape)
    if sum(a*d-c*f for (a,f),(c,d) in zip(shape,shape[1:]+shape[:1])) < 0:
        shape = shape[::-1]
    key = ('Fold',vertical,length,tuple(shape),material)
    if key not in b.cache:
        pts = [(a,y,k) if vertical else (k,a,y)
               for k in (-length*.5,length*.5) for a,y in shape]
        faces = [tuple(reversed(range(n))),tuple(range(n,n+n))]
        faces += [(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
        b.cache[key] = b._geo(name,pts,faces,material,False)
    ob = b._obj(name,b.cache[key],base.wall(u,z),(0,0,base.wall_rot(u)),None)
    return b._bevel(ob,edge)


def slotted(b,u,z,v,angle,mat,r=.006,seat=None):
    """Dished finishing washer, split domed head and screwdriver slot."""
    key = 'Hardware',r,mat,seat
    if key not in b.cache:
        verts,faces = [],[]
        def add(coords):
            off = len(verts)
            verts.extend(coords)
            return list(range(off,len(verts)))
        def ring(a,c):
            for i,j in enumerate(a):
                faces.append((a[i-1],j,c[i],c[i-1]))
        shoulder = ((1.15,.0006),(1.15,-.00048),(1.05,-.00105))
        if seat:
            shoulder = ((1.48,.0004),(1.48,-.00054),(1.37,-.00145),
                        (1.16,-.00178),(1.05,-.00105))
        flange = [add([(rr*r*cos(j*2*pi/HEAD_SIDES),d,rr*r*sin(j*2*pi/HEAD_SIDES))
                       for j in range(HEAD_SIDES)])
                  for rr,d in shoulder]
        for a,c in zip(flange,flange[1:]):
            ring(a,c)
        faces.append(flange[-1])
        dark = len(faces)
        for s in (1,-1):
            rows = []
            for rr,d in ((1,-.001),(.98,-.0024),(.78,-.00333),(.52,-.00382)):
                end = math.asin(.13/rr)
                arc = [j*(pi-2*end)/14+end for j in range(15)]
                rows.append(add([(s*rr*r*cos(t),d,s*rr*r*sin(t)) for t in arc]))
            for a,c in zip(rows,rows[1:]):
                ring(a,c)
            faces.append(rows[-1])
        mesh = b._geo('Machine head',verts,faces,b.dull,False)
        mesh.materials.append(mat)
        indices = [0]*dark+[1]*(len(faces)-dark)
        if seat:
            mesh.materials.append(seat)
            indices[HEAD_SIDES:3*HEAD_SIDES] = [2]*(2*HEAD_SIDES)
        mesh.polygons.foreach_set('material_index',indices)
        b.cache[key] = mesh
    return b._obj('Machine head',b.cache[key],base.wall(u,z,v),
                  (0,angle,base.wall_rot(u)),None)


def witness(b,u,z,shift,width,number):
    """A pale patch where the old spring sat and two short tool marks.
    Only the moved pairs expose an earlier seat on the painted flange."""
    rng = random.Random(SEED+3000+number)
    side = -math.copysign(1.,shift)
    edge = u+side*width/2
    x = edge-shift
    verts,faces = [],[]
    for j in range(18):
        h = z-.0225+.021*j/17
        k = len(verts)
        verts.extend((base.wall(edge,h,-.04722),
                      base.wall(x+rng.uniform(-.0011,.0011),h,-.04722)))
        if j:
            q = (k-2,k-1,k+1,k)
            faces.append(q if side>0 else q[::-1])
    b.mesh('Old clip seat',verts,faces,b.ash,None)
    for k in range(2):
        length = rng.uniform(.009,.022)
        flake(b,'Seat rub',x+side*.0015,z-.018+k*.014,-.04745,length,.0021,
              rng.uniform(-.24,.24),b.bright,SEED+3200+2*number+k)


def retain(b,u,z,side,number):
    # A spring strip is screwed flat to the rail and bent back against
    # a fibre shoe. A fine worn line runs along the fold facing the viewer.
    z0 = z - base.CLOCK_H*.5
    metal = b.older if number in RAIL_REPAIRS else b.clip
    width = (.045 if number in RAIL_REPAIRS else .039)+.0015*cos(4.5*number)
    if number//2 in SHIFTED:
        witness(b,u,z0,SHIFTED[number//2],width,number)
    rise = .00195*sin(2.17*number)
    pad = b.block('Cork pad',u,z0+.034+rise,width-.003,.018,-.030,.005,b.reveal,.001)
    yz = [(-.047,-.023),(-.050,-.023),(-.050,-.002),(-.051,.0004),
          (-.055,.0038),(-.056,.0063),(-.056,.012),(-.0554,.015),
          (-.053,.0175),(-.035,.029+rise),(-.033,.032+rise),(-.033,.039+rise),
          (-.030,.039+rise),(-.030,.031+rise),(-.032,.027+rise),
          (-.0515,.0148),(-.053,.012),(-.053,.006),(-.047,-.0005)]
    spring = profile(b,'Retaining clip',u,z0,width,yz,metal,.00078)
    lip = [(-.033,.036),(-.035,.039),(-.035,.041),
           (-.033,.042),(-.030,.042),(-.030,.038)]
    rim = profile(b,'Turned lip',u,z0+rise,width-.001,lip,b.edge,.00064)
    # Tilt the assembly very slightly about the screw, after tightening.
    turn = .036*sin(1.74*number)+.014*cos(2.8*number)
    if number==8:
        turn += .32
    pivot = Vector(base.wall(u,z0-.011,-.05))
    for ob in (rim,spring,pad):
        before = ob.rotation_euler.to_matrix()
        ob.rotation_euler.y += turn
        ob.location = pivot + ob.rotation_euler.to_matrix() @ before.transposed() @ (ob.location-pivot)
    slotted(b,u+side*.00045,z0-.011,-.050,number*.907,
            b.verdigris if number==8 else b.nickel,.0075 if number==8 else .0064,b.older)


def clock_frame(b,i,u,bw,w,h,z):
    """Rolled hood, setting channel, clamp pads, paired brushed rails."""
    yz = [(-.081,-.006),(-.080,.006),(-.076,.009),(-.041,.009),
          (-.041,-.001),(-.008,-.001),(-.008,-.009),(-.074,-.009),
          (-.076,-.006)]
    profile(b,'Hood %02d'%i,u,z+h/2,w+.001,yz,b.dull,.0007)
    profile(b,'Folded rim',u,z+h/2,w+.002,
            [(-.081,.004),(-.0825,.008),(-.079,.012),(-.042,.012),
             (-.042,.009),(-.077,.009),(-.079,.004)],b.frame,.00084)
    b.block('Hood gasket',u,z+h/2-.012,w,.006,-.040,.032,b.reveal,.0013)
    profile(b,'Setting channel',u,z-h/2,w,
            [(-.048,0),(-.048,.009),(-.044,.013),(-.025,.013),(-.025,.007),
             (-.020,.007),(-.020,.013),(-.010,.013),(-.010,0)],b.dull)
    b.block('Weather bead',u,z-h/2+.0025,w,.004,-.050,.003,b.edge,.00135)
    for j,s in enumerate((-1,1)):
        k = 2*i+j
        metal = {5:b.clip,7:b.older,9:b.bright}.get(k,b.rail)
        start,end = u+s*(w/2+.002),u+s*(bw/2-.0017)
        # Stop just shy of the mitre on the two angled joins.
        if abs(abs(end)-EDGE) < .005:
            end -= s*.0067
        skin = {5:b.old_paint,7:b.refit}.get(k,b.frame)
        b.block('Divider',(start+end)/2,z,abs(end-start),h,-.043,.067,skin,.0021)
        profile(b,'Brushed stiles',u+s*w/2,z,h-.001,
                [(s*a,v) for a,v in ((-.003,-.036),(-.003,-.045),(.000,-.048),
                 (.002,-.049),(.013,-.049),(.017,-.046),(.017,-.043),
                 (.008,-.043),(.008,-.039),(.004,-.036))],metal,.00078,True)
        b.block('Side seal',u+s*(w/2-.005),z,.01,h-.022,-.039,.027,b.reveal,.0016)
        b.block('Spun edge',u+s*(w/2+.0185),z,.0027,h-.004,-.044,.0021,
                b.older if k in RAIL_REPAIRS else b.bright,.00043)
        du = s*(w/2-.058)+SHIFTED.get(i,0.)
        retain(b,u+du,z,s,k)
        for sign in (-1,1):
            replacement = (k,sign) in REPLACEMENT_HEADS
            rng = random.Random(SEED+6000+3*k+sign)
            pos = u+s*(w/2+.037)+rng.uniform(-.0008,.0008)
            height = z+sign*(h/2-.050)+rng.uniform(-.0015,.0015)
            angle = rng.uniform(0.,pi)
            slotted(b,pos,height,-.043,angle,
                    b.nickel if replacement else b.rail,.0075 if replacement else .0062,
                    b.verdigris if replacement else b.older)
            if (k,sign) in ((5,1),(7,-1),(9,1)):
                # Remains of a check dab from tightening. It just bridges
                # the washer edge. The top one has long since broken away.
                s0 = 1 if k!=7 else -1
                paint_loss(b,'Lock mark',pos+s0*.0044,height+.0018,-.0471,
                           .0067,.003,.27*s0,b.lacquer,k)
                paint_loss(b,'Check remnant',pos+s0*.0124,height+.0043,
                           -.04335,.0076 if k!=5 else .003,.0033,.19*s0,b.lacquer,k+7)


def cleaning_traces():
    """Residue and gloss on the three covers facing the long lens.

    Two long rag strokes per cover. The central overlap is clear. A little
    whiting stays in the return of each stroke, finer than the pane mesh.
    The finger smears are only where a pane is held to refit the springs.
    """
    w,h = 1248,400
    buf = np.zeros((3*h,w,4),np.float32)
    buf[:,:,3] = 1.
    for j in range(3):
        rng = np.random.default_rng(SEED+137*j)
        a = ((base.BOARD_SIDE/3 if j==0 else base.CLOCK_PITCH)-.131)/2
        c = (base.CLOCK_H-.014)*.5
        x = np.linspace(-a,a,w,dtype=np.float32)[None,:]
        y = np.linspace(-c,c,h,dtype=np.float32)[:,None]
        def gauss(z):
            return np.exp(-z*z)
        grain = rng.random((h,w),dtype=np.float32)
        dust = .092*gauss((c+y-.009)/.009)+.033*gauss((a-abs(x)-.01)/.016)
        gloss = .042*gauss((c-abs(y))/.029)+.017*gauss((a-abs(x))/.04)
        for k,s in enumerate((-1,1)):
            # Curvature of the stroke changes a little as the wrist turns.
            ox,oy = s*rng.uniform(.38,.61),-rng.uniform(.29,.58)
            radius = rng.uniform(.62,.82)
            u = x-ox
            v = y-oy+.021*np.sin(5*x+j)
            r = np.sqrt(u*u+v*v)-radius
            q = r+.003*np.sin(33*x+12*y+j)+.0012*np.sin(65*y-15*x)
            t = .65+.22*np.sin(34*x+9*y)+.13*np.cos(95*y-55*x)
            strength = t*gauss((s*x-.745)/.31)
            marks = (gauss(q/.040)+.65*gauss((q-.044)/.008)
                     +.40*gauss((q+.059)/.005))
            streak = .54+.26*np.cos(691*q+2*y)+.2*np.sin(1103*q+4*x)
            dust += .049*marks*strength*streak
            gloss += .077*marks*strength*streak
        # A final pass along the upper channel leaves a shallow arc of
        # overlapping streaks. The clear part reflects the strip cleanly.
        q = y-.236+.44*(x-.713)**2 + .0029*np.sin(19*x+j)+.0009*np.cos(38*x-9*y)
        upper = gauss((x-.577)/.257)*gauss(q/.041)
        tracks = (.5+.25*np.sin(1054*q)+.25*np.sin(505*q+3*x))**2
        gloss += upper*(.014 + .116*tracks)*(.6+.4*np.cos(55*q))
        dust += upper*(.018+.072*tracks)*(.6+.4*np.cos(55*q))
        for index,u,v,width,height,ang in (
            (0,.855,-.203,.017,.030,-.41),
            (1,.862,.237,.019,.038,.56),
            (2,-.827,-.208,.029,.014,-.31)):
            if j!=index:
                continue
            uu,vv = (x-u)*cos(ang)+(y-v)*sin(ang),(y-v)*cos(ang)-(x-u)*sin(ang)
            rub = gauss(uu/width)*gauss(vv/height)
            rub += .56*gauss((uu-.009)/(.61*width))*gauss((vv-.024)/(.83*height))
            rub *= .87+.13*np.sin(1395*uu+216*vv+5*np.sin(88*vv))
            dust += .119*rub
            gloss += .079*rub
        film = buf[j*h:(j+1)*h]
        film[:,:,0] = dust*(.40+1.20*grain)
        film[:,:,1] = gloss*(.59+.8*grain)
    # Unmapped outlying bays use the clean corner, away from any stroke.
    buf[:4,:4,:2] = 0.
    image = bpy.data.images.new(NAME+'Cleaning marks',width=w,height=h*3,alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(buf.ravel())
    image.update()
    image.pack()
    return image


def optical_cover(b):
    """Thin smoked glass. One Fresnel encounter represents the two surfaces.
    Transmit parallel rays without the noise of a volume or extra bounce."""
    m = b.mat('Safety glass','272639',.06,.12)
    tree = m.node_tree
    nodes,new,link = tree.nodes,tree.nodes.new,tree.links.new
    nodes.remove(nodes['Principled BSDF'])
    coat = new('ShaderNodeBsdfAnisotropic')
    coat.inputs['Color'].default_value = (.236,.259,.345,1)
    coat.location = (-115,95)
    clear = new('ShaderNodeBsdfTransparent')
    clear.inputs['Color'].default_value = (.945,.927,.903,1)
    clear.location = (-110,345)
    f = new('ShaderNodeFresnel')
    f.inputs['IOR'].default_value = 1.49
    f.location = (-285,525)
    mix = new('ShaderNodeMixShader')
    mix.location = (171,280)
    link(f.outputs[0],mix.inputs[0])
    link(clear.outputs[0],mix.inputs[1])
    link(coat.outputs[0],mix.inputs[2])
    out = nodes['Material Output']
    out.location = (807,280)
    weight = new('ShaderNodeAttribute')
    weight.attribute_name = 'BOARD_residue'
    weight.location = (108,568)
    dust = new('ShaderNodeBsdfDiffuse')
    dust.location = (134,66)
    dust.inputs['Color'].default_value = shared._rgba('938A79')
    film = new('ShaderNodeMixShader')
    film.location = (477,280)
    link(mix.outputs[0],film.inputs[1])
    link(dust.outputs[0],film.inputs[2])
    link(film.outputs[0],out.inputs[0])
    co = new('ShaderNodeTexCoord')
    co.location = (-1140,55)
    noise = new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 7
    noise.inputs['Detail'].default_value = 6
    noise.inputs['Roughness'].default_value = .575
    noise.location = (-893,0)
    link(co.outputs['Object'],noise.inputs['Vector'])
    rs = new('ShaderNodeMapRange')
    rs.location = (-570,132)
    rs.inputs['To Min'].default_value = .002
    rs.inputs['To Max'].default_value = .018
    link(noise.outputs[0],rs.inputs['Value'])
    wipe = new('ShaderNodeAttribute')
    wipe.attribute_name = 'BOARD_polish'
    wipe.location = (-573,-141)
    add = new('ShaderNodeMath')
    add.operation = 'ADD'
    add.location = (-354,112)
    link(rs.outputs[0],add.inputs[0])
    link(wipe.outputs['Fac'],add.inputs[1])
    image = new('ShaderNodeTexImage')
    image.image = cleaning_traces()
    image.extension = 'EXTEND'
    image.location = (-1140,-440)
    link(co.outputs['UV'],image.inputs['Vector'])
    channels = new('ShaderNodeSeparateColor')
    channels.location = (-792,-440)
    link(image.outputs['Color'],channels.inputs[0])
    for k,src,dst,pos in ((0,weight.outputs['Fac'],film.inputs[0],(304,548)),
                          (1,add.outputs[0],coat.inputs['Roughness'],(-313,-122))):
        combine = new('ShaderNodeMath')
        combine.operation = 'ADD'
        combine.location = pos
        link(src,combine.inputs[0])
        link(channels.outputs[k],combine.inputs[1])
        link(combine.outputs[0],dst)
    return m


def glass_v(i,x,z):
    # Bow less than a millimetre across a two metre width. Local z above
    # centre, with the bottom clips maintaining the same optical datum.
    t = (z+.5*base.CLOCK_H-.033)
    warp = .00039*(1-x*x)*sin(5.45*t)*(1+.27*cos(4*x+i))
    # A few hundredths of a millimetre of draw in a large sheet disturb
    # the reflected strip. Let the two lower clips seat on a flat edge.
    warp += min(1.,abs(t)*9.) * (.000026*sin(22*t+5*x+4*i)*cos(9*x-i)
                                +.000012*cos(33*t+10*x+i)*sin(13*x+2*i))
    return -.025-TILT[i]*t-warp


def polish(i,x,y):
    """Long swipes through the thin film on a cleaned cover. The reflection
    softens across their edges. Keep the centre transparent to the lamps."""
    p = .5+.5*sin(3.7*x-2*i+3*y)*cos(7*y+1.77*i)
    level = .003+.009*p*p
    for k in range(2):
        ox = (.48 if k else -.56)+.19*sin(i*2.333+k)
        oy = -.43+.052*sin(4.52*i+k)
        r = math.hypot(x-ox,y-oy)
        sweep = r-.563-.107*sin(i*1.65+3.8*k)
        level += .011*math.exp(-(sweep/.046)**2)+.013*math.exp(-((sweep-.084)/.023)**2)
    level += .023*math.exp(-((y-.086)/.041)**2)
    return level


def glass_plate(b,u,z,w,h,i,title):
    """A 17 mm air gap over the slide masks. The inner borders of the pane
    retain a slight haze, mainly down at the setting channel."""
    a,c = (w-.003)/2,(h-.014)/2
    name = (title+'_' if title else '')+'Filter %02d'%i
    nx,ny = GLASS_SAMPLES if 2<=i<=4 else (36,16)
    xx = [-a]+[(a-.013)*(2*k/nx-1) for k in range(nx+1)]+[a]
    zz = [-c,-c+.005,-c+.009]+[(c-.017)*(2*k/ny-1) for k in range(ny+1)]+[c]
    coords,faces,film,rub = [],[],[],[]
    rng = random.Random(SEED+1000+i)
    for k,y in enumerate(zz):
        for j,x in enumerate(xx):
            bottom = .17*math.exp(-max(0,c+y-.004)/.012)
            edges = .062*math.exp(-(a-abs(x))/.021)+.026*math.exp(-(c-y)/.026)
            residue = min(.23,(bottom+edges)*rng.uniform(.61,1.36))
            coords.append((x,glass_v(i,x,y),y))
            film.append(residue)
            rub.append(polish(i,x,y) * (1. if i==2 else .78))
            if k and j:
                n = len(coords)-1
                faces.append((n-len(xx)-1,n-len(xx),n,n-1))
    obj = b.mesh(name,coords,faces,b.filter,None,smooth=True)
    obj.location = base.wall(u,z)
    obj.rotation_euler.z = base.wall_rot(u)
    dust = obj.data.attributes.new('BOARD_residue','FLOAT','POINT')
    dust.data.foreach_set('value',film)
    gloss = obj.data.attributes.new('BOARD_polish','FLOAT','POINT')
    gloss.data.foreach_set('value',rub)
    if 2<=i<=4:
        uv = obj.data.uv_layers.new()
        ids = np.empty(len(obj.data.loops),np.int32)
        obj.data.loops.foreach_get('vertex_index',ids)
        samples = np.asarray(coords)
        uv.data.foreach_set('uv',np.column_stack((.5+samples[:,0]/(2*a),
            (i-1.5+samples[:,2]/(2*c))/3.))[ids].astype(np.float32).ravel())
    if title:
        deposits(b,u,z,w,h,i)


def deposits(b,u,z,w,h,index):
    """Fine settling dust. Three partial sweeps missed by the cleaning rag."""
    rng = random.Random(SEED+2000+index)
    lo = z-h/2
    verts,faces = [],[]
    def fleck(x,y,q,scale):
        n = len(verts)
        r = rng.uniform(-.00013,.00013)
        verts.extend(base.wall(x+sx*q,y+sy*q*scale,glass_v(index,x-u,y-z)-.00036+r)
                     for sx,sy in ((-1,-.17),(.19,-.82),(1,.08),(.22,1)))
        faces.append((n,n+1,n+2,n+3))
    # Flakes gather where the brush catches on a clip or frame.
    for j in range(DUST_COUNT):
        x = rng.uniform(-w/2+.014,w/2-.014)
        v = .013+abs(rng.gauss(0,.0036 if abs(x) < w*.439 else .0076))
        fleck(u+x,lo+v,rng.uniform(.00036,.00166),rng.uniform(.36,1.3))
    if index in CRESCENTS:
        side,top,radius = CRESCENTS[index]
        zm = (z+h/2-.023-radius) if top else (lo+.027+radius)
        xm = u+side*(w/2-.031-radius)
        for j in range(GET_WIPE_COUNT if index==3 else WIPE_COUNT):
            a = rng.uniform(.08,1.37 if index==3 else .94)
            if index==3 and .54<a<.78 and j%5:
                continue
            gap = abs(rng.gauss(.002,.0035)) if j%3 else rng.uniform(0,.022)
            r = radius+gap+.0017*sin(8*a)
            x = xm+side*cos(a)*r
            y = zm+(1 if top else -1)*sin(a)*r
            size = rng.uniform(.00036,.00172)*sin(2*a)**.55
            fleck(x,y,size,rng.uniform(.45,1.1))
    b.mesh('Dust at rebate',verts,faces,b.dust,None)


def flake(b,name,u,z,v,width,height,tilt,mat,seed):
    """A dry mark rubbed along the surface, broken at the two ends."""
    rng = random.Random(seed)
    verts,faces = [],[]
    for i in range(7):
        y0 = rng.uniform(-.5,.5)*height
        half = .5*width*rng.uniform(.31,1.0)
        x0 = rng.uniform(-.5,.5)*(width-2*half)
        k = len(verts)
        for j in range(25):
            x = x0+half*(j/12-1.)
            y = y0+tilt*x+height*rng.uniform(-.02,.02)
            r = height*rng.uniform(.021,.114)*(.04+sin(j*pi/24))
            for dy in (-r,r):
                verts.append(base.wall(u+x,z+y+dy,v-.0001*i))
            if j and rng.random()>.18:
                a=k+2*j
                faces.append((a-2,a,a+1,a-1))
    b.mesh(name,verts,faces,mat,None)


def paint_loss(b,name,u,z,v,length,width,angle,mat,seed):
    """A ragged sliver where something sharp skated along the enamel."""
    rng = random.Random(SEED+4200+seed)
    verts,faces = [],[]
    for i in range(19):
        x = .5*length*(i/9.-1)
        half = width*(.11+sin(i*pi/18)**.6)*rng.uniform(.34,.58)
        offset = width*(.14*sin(i*.49)+rng.uniform(-.085,.085))
        for side in (-1,1):
            y = offset+side*half
            verts.append(base.wall(u+x*cos(angle)-y*sin(angle),z+x*sin(angle)+y*cos(angle),v))
        if i:
            k=2*i
            faces.append((k-2,k,k+1,k-1))
    b.mesh(name,verts,faces,mat,None)


def dry_edge(b,index):
    """Uneven dust caught in the cap seam, with clean gaps near screws."""
    rng = random.Random(SEED+4900+index)
    u = base.CLOCK_U[index]
    span = base.BOARD_SIDE/3 if index==2 else base.CLOCK_PITCH
    count = 450
    verts,faces = [],[]
    for j in range(count):
        x = span*(j/(count-1)-.5)*.973
        top = base.HEAD_Z+.0037
        band = .0018*(1+.33*sin(18*x+index)+.26*sin(46*x+1.1*index))
        t = rng.uniform(.31,1.62)
        verts.extend((base.wall(u+x,top-band*t,-.05332),base.wall(u+x,top,-.05332)))
        if j and rng.random()>.119:
            i=2*j
            faces.append((i-2,i,i+1,i-1))
    b.mesh('Dust seam',verts,faces,b.dust,None)


def torn_end(b,u,z):
    """A ragged end of paper tape lifting from an old strip of adhesive."""
    rng = random.Random(SEED+934)
    verts,faces = [],[]
    v = -.041+.0012*sin(4*7.9)
    for j in range(16):
        f = j/15
        y = .016*(f-.5)
        end = -.015-.008*f+rng.uniform(-.0026,.0026)
        start = -.039+.002*f+rng.uniform(-.0005,.0005)
        for i in range(8):
            s = i/7
            x = start+s*(end-start)
            lift = .0034*max(0.,(s-.48)/.52)**2*(1.-.37*f)
            verts.append(base.wall(u+x,z+y-.044*x,v-.00046-lift))
            if i and j:
                n = len(verts)-1
                faces.append((n-9,n-8,n,n-1))
    tape = b.mesh('Tape end',verts,faces,b.resin,None,smooth=True)
    solid = tape.modifiers.new('BOARD_Backing','SOLIDIFY')
    solid.thickness,solid.offset = .00027,-1
    flake(b,'Glue edge',u+.007,z-.008,v-.00021,.060,.003,-.044,b.older,181)
    flake(b,'Glue edge',u-.003,z+.008,v-.00020,.046,.002,-.044,b.dust,187)


def service(b):
    # Local traces from the service ladder and pulling the safety glass.
    # The left end of the GET sill and the lower right corner of TBS.
    for i in (2,3,4):
        dry_edge(b,i)
    sill = base.CLOCK_Z-base.CLOCK_H/2
    join = base.CLOCK_U[3]+base.CLOCK_PITCH*.5
    for k,(x,z,v,w,h,theta) in enumerate((
        (-EDGE+.164,sill-.026,-.047,.018,.006,.08),
        (join-.157,sill-.011,-.047,.011,.009,-.267),
        (join+.160,sill-.003,-.047,.016,.005,-.08),
        (join+.026,sill+.075,-.043,.006,.014,-.19),
        (join-.045,base.HEAD_Z-.028,-.0422,.010,.005,.04))):
        paint_loss(b,'Enamel chip',x,z,v-.00045,w,h,theta,b.flash,k)
        paint_loss(b,'Bright scar',x-.095*w,z+.07*h,v-.00066,.68*w,.61*h,
                   theta,b.bright,k+31)
        if k in (0,2):
            flake(b,'Tool chatter',x+.012,z-.002,v-.0005,w*2.4,.005,theta,b.older,k+200)
    # A small ragged mark left by the edge of masking tape. The centre
    # was cleaned when the lintel went on. No extra words on the clock.
    torn_end(b,join+.214,base.HEAD_Z-.042)


def handling(b):
    # The lower corners are within reach. Paint polished through by fingers
    # and equipment, with a trace of shoe rubber on the plinth farther down.
    for k,(i,side) in enumerate(TOUCHED):
        w = base.SCREEN_W if i==2 else base.SQUARE
        u = base.SCREEN_U[i]+side*(w/2-.098)
        flake(b,'Handling',u,base.SCREEN_Z-.027,-.04445,.185,.012,.017*side,
              b.older if k%2 else b.bright,SEED+2700+k)
        paint_loss(b,'Rubbed bead',u+side*.038,base.SCREEN_Z-.021,-.04682,
                   .106+.022*k,.0045,.006*side,b.bright,k+85)
        paint_loss(b,'Worn corner',u+side*.12,base.SCREEN_Z+.051,-.0268,
                   .073+.009*k,.011,.5*pi,b.older if k%2 else b.bright,k+12)
    for i,(u,z,length) in enumerate(SCUFFS):
        angle = (.371,-.187,.052)[i]
        flake(b,'Scuff',u,z,-.02855,length,(.022,.041,.057)[i],angle,
              b.rubber if i==1 else b.gasket,SEED+2800+i)
        if i!=1:
            flake(b,'Heel rub',u-.067,z+.021,-.02865,length*.47,.027,angle*.67,
                  b.older if not i else b.dust,SEED+2810+i)
        else:
            paint_loss(b,'Heel',u-.061,z+.009,-.02957,length*.28,.016,
                       angle,b.gasket,SEED+2840+i)


def clocks(b):
    for i,(u,title) in enumerate(zip(base.CLOCK_U,base.CLOCK_NAMES)):
        bw = base.CLOCK_PITCH if abs(u) < EDGE else base.BOARD_SIDE/3
        w,h,z = bw-.128, base.CLOCK_H,base.CLOCK_Z
        b.block('Well %02d'%i,u,z,w+.002,h-.001,-.007,.031,b.glass,.002)
        glass_plate(b,u,z,w,h,i,title)
        clock_frame(b,i,u,bw,w,h,z)
        if title:
            display(b,u,title)
        else:
            # The unassigned bays still have the lamp carriers behind the
            # smoke. No slides, scales or illuminated zeros in these five.
            for j in (0,1,2,4,5,7,8):
                field_stop(b,u-.169+j*PITCH,z-.052,False)


def outline(path):
    x,y = path[0]
    yield x,y
    for q in path[1:]:
        if len(q) == 2:
            x,y = q
            yield x,y
        else:
            a,b,c,d,e,f = q
            for k in range(1,17):
                t = k/16
                s = 1-t
                yield (s*s*s*x+3*s*s*t*a+3*s*t*t*c+t*t*t*e,
                       s*s*s*y+3*s*s*t*b+3*s*t*t*d+t*t*t*f)
            x,y = e,f


def atlas():
    """Distance to a hand-drawn centre line. Store the mask, edge and
    diffused tail in one linear packed RGB map. No system font or file."""
    rows = math.ceil(len(ALPHABET)/COLS)
    w,h = ATLAS_W,ATLAS_H
    # Black leader all around each mask keeps the image filter inside
    # its own cell in the much smaller gallery view.
    tw,th = w+2*MASK_GAP,h+2*MASK_GAP
    rgba = np.zeros((rows*th,COLS*tw,4),np.float32)
    rgba[:,:,3] = 1.
    x0 = ((np.arange(w,dtype=np.float32)[None,:]+.5)/w-.5)*FIELD_W+.2
    y0 = ((np.arange(h,dtype=np.float32)[:,None]+.5)/h-.5)*FIELD_H+.5
    for n,ch in enumerate(ALPHABET):
        rng = np.random.default_rng(SEED+211*n)
        # Faint misregister across the component slides in a projection cell.
        x = x0 + .0038*np.sin(6*y0+1.2*n) + .0018*np.cos(13*y0+6*x0)
        y = y0 + .0035*np.cos(8*x0+.31*n) - .0017*np.sin(5*y0+8*x0)
        ds = np.full((h,w),1,np.float32)
        for path in DRAW[ch]:
            pts = list(outline(path))
            for i,((a,b),(c,d)) in enumerate(zip(pts,pts[1:])):
                r,s = c-a,d-b
                length2 = max(1.e-12,r*r+s*s)
                t = ((x-a)*r+(y-b)*s)/length2
                u = np.clip(t,0,1)
                d2 = (x-a-u*r)**2+(y-b-u*s)**2
                # Square-cut terminals. The top and bottom curves of a narrow
                # numeral take less ink than the long uprights.
                if pts[0]!=pts[-1]:
                    if i==0:
                        d2 += np.minimum(0,t)**2*(7*length2)
                    if i==len(pts)-2:
                        d2 += np.maximum(0,t-1)**2*(7*length2)
                np.minimum(ds,d2*(1+.34*r*r/length2),out=ds)
        dist = np.sqrt(ds)
        rad = (.047 if ch==':' else .044 if ch.isdigit() else .052)
        rad = rad*(1+.046*np.sin(8*y-7*x+2*n))
        # Project a flat aperture through a slightly miscentred condenser.
        # Density falls away on the far side of each lamp's circle of light.
        # A narrow penumbra opens up towards the ends of the slide.
        cx,cy = rng.uniform(.094,.306),rng.uniform(.33,.68)
        d = ((x-cx)/.43)**2+((y-cy)/.83)**2
        spread = rng.uniform(.033,.060)+.056*d
        m = np.clip(.5+(rad-dist)/spread,0,1)
        core = m*m*(3-2*m)/(1+(.96 if ch.isdigit() else .36)*(dist/rad)**2)
        haze = .032*np.exp(-((dist/.084)**2)) + .0065*np.exp(-((dist/.149)**2))
        # Weak second image from the inside face of the cover. Roughly
        # twice the 17 mm gap times the off-axis slope to the gallery.
        ghost = np.roll(np.roll(core,-10,axis=1),-13,axis=0)
        haze += .029*ghost if ch.isdigit() else .016*ghost
        # Incomplete extinction inside the rectangular slide mount.
        edge = np.clip((.412-abs(x-.2))/.067,0,1)*np.clip((.717-abs(y-.5))/.075,0,1)
        vignet = np.clip(1.09-.79*d,.30,1.)
        # Most of the lamp pattern belongs to the stationary carrier,
        # not to the numeral. Keep only small defects with the stencil.
        bias = .31 if ch.isdigit() else 1.
        bright = vignet*(.97+bias*(.224*np.sin(6*x+7*y+1.4*n)+.136*np.cos(8*y-5*x)))
        lens = np.exp(-(((x-.2)/.325)**6+((y-.5)/.641)**6))
        bright *= 1+rng.normal(0,.137,size=bright.shape).astype(np.float32)
        if ch.isdigit():
            # Fine crossed grain in a translucent cell. The pattern stays
            # fixed when the lamp changes and filters down in the wide view.
            a0,b0 = (x0+.105*y0)*190.,(y0-.105*x0)*201.
            mesh = (1+np.cos(a0))**3+(1+np.cos(b0))**3
            bright *= 1.19-.035*mesh
            # A trace of amber on the narrow lip of the field stop.
            stop = np.maximum(abs((x-.2)/.371),abs((y-.50)/.680))
            haze += .007*np.exp(-((stop-1)/.023)**2)*np.clip(.78-y,0,1)
        a,c = (n//COLS)*th+MASK_GAP,(n%COLS)*tw+MASK_GAP
        for k,(p,r) in enumerate(((1.,1.06),(1.49,.88),(1.98,.62))):
            # The reflector leaves a fine hot centre along the stroke,
            # edged by more diffuse amber near the edge of the stencil.
            aperture = core**(1+(.416 if ch.isdigit() else .196)*k)*(1+.077*k)
            rgba[a:a+h,c:c+w,k] = (aperture+haze*r+.0041*lens)*bright**p*edge
    img = bpy.data.images.new(NAME+'Monogram masks',width=COLS*tw,height=rows*th,
                              alpha=False,float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


def address(ch):
    n = ALPHABET.index(ch)
    return ((n%COLS)/COLS, (n//COLS)/math.ceil(len(ALPHABET)/COLS), 0.)


def emitter(b,bank,part,power,sequence):
    timed = len(sequence)>1
    key = (bank,part)
    if key in b.timing_mats:
        return b.timing_mats[key]
    mat = diffuser(b,'EMIT_'+bank+'_'+part)
    mat.cycles.emission_sampling = 'NONE'
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    shader = nodes['Principled BSDF']
    shader.inputs['Emission Strength'].default_value = power
    uv = nodes.new('ShaderNodeTexCoord')
    uv.location = (-1240,-400)
    uvout = uv.outputs['UV']
    if timed:
        move = nodes.new('ShaderNodeVectorMath')
        move.operation = 'ADD'
        move.label = 'Seconds | centre of closed shutter'
        move.location = (-1010,-400)
        link(uvout,move.inputs[0])
        uvout = move.outputs[0]
        for frame,ch in sequence:
            move.inputs[1].default_value = address(ch)
            move.inputs[1].keyframe_insert('default_value',frame=frame)
        act = mat.node_tree.animation_data.action
        act.name = NAME+bank+'_'+part+'_change'
        for fc in act.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'
    tex = nodes.new('ShaderNodeTexImage')
    tex.location = (-780,-400)
    tex.image = b.atlas
    tex.extension = 'EXTEND'
    link(uvout,tex.inputs['Vector'])
    obj = nodes.new('ShaderNodeObjectInfo')
    obj.location = (-735,-725)
    mult = nodes.new('ShaderNodeMixRGB')
    mult.blend_type = 'MULTIPLY'
    mult.inputs[0].default_value = 1
    mult.location = (-400,-420)
    link(tex.outputs['Color'],mult.inputs[1])
    link(obj.outputs['Color'],mult.inputs[2])
    # Ground glass and uneven lamp transmission. This field stays put
    # across a change of mask and varies even between identical figures.
    point = next(n for n in nodes if n.type=='NEW_GEOMETRY')
    point.location = (-1410,412)
    grit = nodes.new('ShaderNodeTexNoise')
    grit.location = (-1090,156)
    grit.inputs['Scale'].default_value = 189
    grit.inputs['Detail'].default_value = 2.4
    link(point.outputs['Position'],grit.inputs[0])
    density = nodes.new('ShaderNodeMapRange')
    density.location = (-794,156)
    density.inputs['From Min'].default_value = .241
    density.inputs['From Max'].default_value = .72
    density.inputs['To Min'].default_value = .555 if bank=='GET' else .627
    density.inputs['To Max'].default_value = 1.38 if bank=='GET' else 1.315
    link(grit.outputs[0],density.inputs[0])
    # Soft patches on each ground glass. Use position so the field stays
    # registered on the diffuser even as the projected seconds change.
    mottling = nodes.new('ShaderNodeTexNoise')
    mottling.location = (-1080,-116)
    mottling.inputs['Scale'].default_value = 18.5
    mottling.inputs['Detail'].default_value = 2.0
    link(point.outputs['Position'],mottling.inputs[0])
    pool = nodes.new('ShaderNodeMapRange')
    pool.location = (-796,-122)
    pool.inputs['From Min'].default_value = .216
    pool.inputs['From Max'].default_value = .77
    pool.inputs['To Min'].default_value = .58
    pool.inputs['To Max'].default_value = 1.31
    link(mottling.outputs[0],pool.inputs[0])
    level = nodes.new('ShaderNodeMath')
    level.location = (-488,40)
    level.operation = 'MULTIPLY'
    link(density.outputs[0],level.inputs[0])
    link(pool.outputs[0],level.inputs[1])
    transmission = nodes.new('ShaderNodeVectorMath')
    transmission.operation = 'SCALE'
    transmission.location = (-200,-235)
    link(mult.outputs[0],transmission.inputs[0])
    link(level.outputs[0],transmission.inputs['Scale'])
    colour = transmission.outputs[0]
    if part == 'Digits' or timed:
        falloff = nodes.new('ShaderNodeVertexColor')
        falloff.layer_name = 'BOARD_spill'
        falloff.location = (-189,-530)
        burn = nodes.new('ShaderNodeVectorMath')
        burn.operation = 'MULTIPLY'
        burn.location = (0,-260)
        link(colour,burn.inputs[0])
        link(falloff.outputs['Color'],burn.inputs[1])
        colour = burn.outputs[0]
    link(colour,shader.inputs['Emission Color'])
    b.timing_mats[key] = mat
    return mat


def cell(b,u,title,part,seq,x,dz,height,power,gain=1.,width=1.,slope=None):
    """Optical plane in front of the case. Only live cells key a node."""
    ch = seq[0][1]
    mat = emitter(b,title,part,power,seq)
    key = mat,ch,height,width,slope
    if key not in b.cache:
        a = height*FIELD_W*width/2
        c = height*FIELD_H/2
        # Sample the condenser footprint on a stationary screen. A
        # second, weak, defocused pool comes from the reflector behind
        # the filament. Repeated figures have different bright arcs.
        nx,ny = (12,22) if slope else (1,1)
        verts = [(a*(2*i/nx-1),0,c*(2*j/ny-1))
                 for j in range(ny+1) for i in range(nx+1)]
        faces = [(k,k+1,k+nx+2,k+nx+1) for j in range(ny) for k in range(j*(nx+1),j*(nx+1)+nx)]
        mesh = b._geo(title+'_'+part+'_'+ch,verts,faces,mat,False)
        if slope:
            # The lamp is stationary while the stencil on this cell steps.
            # Let the dim edge run warmer on the ground glass.
            light = mesh.color_attributes.new('BOARD_spill','FLOAT_COLOR','POINT')
            rng = random.Random(SEED+round((u+x)*10000))
            phase = rng.uniform(0,2*pi)
            cx,cy = rng.uniform(-.207,.207),rng.uniform(-.38,.38)
            angle = rng.uniform(-1.,1.)
            for i,(xx,_,zz) in enumerate(verts):
                sx,sy = xx/height, zz/height
                field = 2*(sx*slope[0]+sy*slope[1])
                dx,dy = sx-cx,sy-cy
                major = (dx*cos(angle)+dy*sin(angle))/.195
                minor = (dy*cos(angle)-dx*sin(angle))/.358
                image = math.exp(-major*major-minor*minor)
                band = sin(8.4*sx+4*sy+phase)*cos(9.7*sy+phase)
                gain0 = max(.34, .895+1.27*field+.402*image+.245*band)
                light.data[i].color = (gain0,gain0**1.65,gain0**2.06,1.)
        uv = mesh.uv_layers.new()
        tx,ty,_ = address(ch) if len(seq)==1 else (0,0,0)
        for l,loop in zip(uv.data,mesh.loops):
            idx = loop.vertex_index
            dx,dy = (idx%(nx+1))/nx,(idx//(nx+1))/ny
            tu = (dx*ATLAS_W+MASK_GAP)/(ATLAS_W+2*MASK_GAP)
            tv = (dy*ATLAS_H+MASK_GAP)/(ATLAS_H+2*MASK_GAP)
            l.uv = (tx+tu/COLS,ty+tv/math.ceil(len(ALPHABET)/COLS))
        b.cache[key] = mesh
    dz += b.rng.uniform(-.00165,.00165)
    obj = b._obj(title+'_'+part+'_'+ch,b.cache[key],
                 base.wall(u+x,base.CLOCK_Z+dz,-.00735),
                 (0,b.rng.uniform(-.011,.011),base.wall_rot(u)),None)
    # A projected mask does not cast a hard rectangular shadow on its glass.
    obj.visible_shadow = False
    obj.color = (gain, AMBER[1]*gain*b.rng.uniform(.88,1.12), AMBER[2]*gain, 1)
    return obj


def field_stop(b,u,z,lit):
    """Pressed black dividers inside a timing unit, behind the smoked pane.
    The bottom bevel catches some light. The individual lamps are baffled
    even in the two timer units where only the legends are switched on."""
    key = 'Die struck',lit
    if key not in b.cache:
        points,faces,indices = [],[],[]
        profile = ((.045,.079,.011,-.00755),
                   (.046,.081,.011,-.0092),
                   (.048,.082,.011,-.0107),
                   (.052,.088,.010,-.0107),
                   (.054,.090,.010,-.0095),
                   (.054,.090,.010,-.007))
        for n,(x,y,r,v) in enumerate(profile):
            for i in range(4):
                cx,cz = (x-r)*(1 if i in (0,3) else -1),(y-r)*(1 if i<2 else -1)
                for j in range(6):
                    a = (i+j/5)*pi/2
                    points.append((cx+r*cos(a),v,cz+r*sin(a)))
            if n:
                for j in range(24):
                    k,l = 24*n+j,24*n+(j+1)%24
                    faces.append((k,l,l-24,k-24))
                    indices.append(int(n in (2,4)))
        if not lit:
            faces.append(tuple(range(24)))
            indices.append(2)
        mesh = b._geo('Optical mask',points,faces,b.mask,False)
        mesh.materials.append(b.shoe)
        mesh.materials.append(b.glass)
        mesh.polygons.foreach_set('material_index',indices)
        b.cache[key] = mesh
    # Small seating tolerances remain the same when a different number
    # comes up. Keep neighbouring units clear of one another.
    rng = random.Random(SEED+round(u*10000))
    pos = base.wall(u+rng.uniform(-.00075,.00075),z+rng.uniform(-.00147,.00147))
    b._obj('Cell housing',b.cache[key],pos,
           (0,rng.uniform(-.010,.010),base.wall_rot(u)),None)


def filament(obj,title,index,sequence):
    """Ageing lamps are a little redder. Very small supply fluctuations,
    then a short thermal rise when a new slide is switched in. The *time*
    always steps between exposures, only the warmth can lag a frame."""
    seed = index+(0 if title=='GET' else 7)
    rng = random.Random(SEED+1050+seed)
    r,g,b,_ = obj.color
    if (title,index) in DIM_CELLS:
        g *= .72 if (title,index)==('GET',1) else .87
        b *= .66
    elif (title,index) in HOT_CELLS:
        g *= 1.11
        b *= 1.30
    # Use the underlying mission second for the phase through the cut.
    start = base.START_TICKS[base.shot_id()]
    phase = rng.random()*2*pi
    amp = rng.uniform(.028,.050)
    ticks = [int(f+.5) for f,_ in sequence[1:]]
    frames = set(range(0,END_FRAME+6,5))
    for t in ticks:
        frames.update((t-1,t,t+1,t+2,t+4))
    for f in sorted(frames):
        p = f+start
        gain = 1+amp*(.69*sin(p*.348+phase)+.31*cos(p*.186+2*phase))
        if f in ticks:
            gain *= .78 if title=='GET' else .86
        elif f-1 in ticks:
            gain *= .950 if title=='GET' else 1.
        obj.color = (r*gain,g*gain**1.58,b*gain**2.19,1.)
        obj.keyframe_insert('color',frame=f)
    action = obj.animation_data.action
    action.name = NAME+title+'_Filament_%d'%index
    for fc in action.fcurves:
        for pt in fc.keyframe_points:
            pt.handle_left_type = pt.handle_right_type = 'AUTO_CLAMPED'


def display(b,u,title):
    """The hours, minutes and seconds sit directly above their legends."""
    active = title in ('GMT','GET')
    p = GET_POWER*(1 if title=='GET' else .25)
    middle = -.052
    slide = GMT_OFFSET if title=='GMT' else 0.
    first = -.169+slide
    def line(word,part,centre,z,pitch,h,power,width=1):
        for j,ch in enumerate(word):
            cell(b,u,title,part,[(None,ch)],centre+pitch*(j-(len(word)-1)/2),
                 z,h,power,b.rng.uniform(.87,1.02),width)
    line(title,'Name',GMT_LEGEND if title=='GMT' else -.511,middle,.112 if len(title)==3 else .090,NAME_H,
         p*.55 if active else .212,.9)
    legends = p*(.315 if title=='GMT' else .245) if active else .094
    hours = 1.5 if title=='GMT' else 1.
    for word,ix in zip(('HR','MIN','SEC'),(hours,4.5,7.5)):
        line(word,'Scale',first+ix*PITCH,-.212,.058 if word=='HR' else .044,SCALE_H,legends,.82)
    for j in range(int(title=='GMT'),9):
        if j not in (3,6):
            field_stop(b,u+first+j*PITCH,base.CLOCK_Z+middle,active)
    if not active:
        return
    seconds = range(math.floor(base.seconds(1)),math.floor(base.seconds(END_FRAME))+1)
    samples = [(base.at_second(s)-.5,base.clock(base.at_second(s),gmt=title=='GMT'))
               for s in seconds]
    k = 0
    for j,ch in enumerate(samples[0][1]):
        x = first+(j+(1 if title=='GMT' else 0))*PITCH
        if ch==':':
            cell(b,u,title,'Dots',[(None,ch)],x,middle,NUMERAL_H,p*.78)
            continue
        sequence = []
        for f,digits in samples:
            if not sequence or sequence[-1][1]!=digits[j]:
                sequence.append((f,digits[j]))
        gain = DIM_CELLS.get((title,k),HOT_CELLS.get((title,k),1.))
        part = ('Step%d'%k) if len(sequence)>1 else 'Digits'
        obj = cell(b,u,title,part,sequence,x,middle,NUMERAL_H,p,gain,slope=LAMP_SLOPES[title][k])
        filament(obj,title,k,sequence)
        k += 1


def fabric(grid,u,v):
    """Catmull-Rom over the measured shape at rest. The grid is arranged
    from the lower hoist corner. Preserve the full edge slope on the fly."""
    ny,nx,_=grid.shape
    def cubic(a,b,c,d,phase):
        t = phase[:,None]
        return b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-3*c+d-a)))
    def axis(uv,n):
        p = np.clip(uv,0,1)*(n-1)
        i = np.clip(p.astype(int),0,n-2)
        return i,p-i
    row,fr = axis(v,ny)
    col,fc = axis(u,nx)
    g = np.concatenate((2*grid[:1]-grid[1:2],grid,2*grid[-1:]-grid[-2:-1]))
    g = np.concatenate((2*g[:,:1]-g[:,1:2],g,2*g[:,-1:]-g[:,-2:-1]),axis=1)
    lines = [cubic(*(g[row+y,col+x] for x in range(4)),fc) for y in range(4)]
    return cubic(*lines,fr)


def pole_fittings(b,top):
    x,y,z = base.FLAG_BASE
    b.cyl('Flag_Pad',(x,y,z+.007),.171,.014,b.reveal,None,n=48,bevel=.003)
    b.cyl('Flag_Weight',(x,y,z+.040),.176,.055,b.verdigris,None,n=48,
          r2=.167,bevel=.006)
    b.cyl('Flag_Crown',(x,y,z+.081),.167,.035,b.brass,None,n=48,r2=.064,bevel=.005)
    b.cyl('Flag_Ferrule',(x,y,z+.153),.058,.137,b.verdigris,None,r2=.038,bevel=.007)
    for j,(radius,at,breadth) in enumerate(((.177,.024,.006),(.173,.058,.008),
                                            (.057,.122,.012),(.045,.206,.009))):
        b.cyl('Flag_Turning',(x,y,z+at),radius,breadth,b.brass,None,n=40,bevel=.002)
    b.cyl('Flag_Staff',(x,y,(top+.04+z+.120)*.5),.019,top+.04-z-.120,
          b.pole,None,n=24,bevel=.002)
    b.cyl('Flag_Sleeve',(x,y,z+.718),.022,.072,b.brass,None,n=24,bevel=.0015)
    b.cyl('Flag_Reed',(x,y,z+.697),.023,.009,b.verdigris,None,n=24,bevel=.0015)
    b.cyl('Flag_Lip',(x,y,z+.755),.023,.007,b.pole,None,n=24,bevel=.0015)
    b.rod('Flag_Lock',(x-.022,y-.027,z+.158),(x-.049,y-.060,z+.158),
          .008,b.verdigris,None)
    b.rod('Flag_Lock head',(x-.060,y-.073,z+.158),(x-.047,y-.058,z+.158),
          .018,b.brass,None,n=16)
    b.cyl('Flag_Socket',(x,y,top+.034),.029,.056,b.verdigris,None,bevel=.004)
    b.cyl('Flag_Neck',(x,y,top+.060),.038,.026,b.brass,None,n=24,bevel=.005,r2=.025)
    b.ball('Flag_Finial',(x,y,top+.113),.061,b.brass,None,scale=(1,1,1.08))


def snap_hooks(b,top):
    """Two brass wire snap hooks over the thick rolled hoist seam."""
    x,y,_ = base.FLAG_BASE
    a = FLAG_YAW
    radius = .00365
    sides = HOOK_SIDES
    for i,h in enumerate((top-.020, top-base.FLAG_HEIGHT+.022)):
        b.cyl('Flag_Collar',(x,y,h),.024,.024,b.brass,None,bevel=.002)
        pts = [Vector(p) for p in
               ((0,-.020,.007),(0,-.037,.012),(-.004,-.047,.012),
                (-.008,-.056,.006),(-.006,-.061,0),(.001,-.061,-.006),
                (.003,-.052,-.010),(.003,-.039,-.012),(.002,-.019,-.008))]
        verts,faces = [],[]
        normal = Vector((1,0,0))
        for j,p in enumerate(pts):
            tangent = (pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            binormal = tangent.cross(normal).normalized()
            normal = binormal.cross(tangent)
            for k in range(sides):
                t = 2*pi*k/sides
                verts.append(tuple(p+radius*(cos(t)*normal+sin(t)*binormal)))
                if j:
                    v = j*sides+k
                    w = j*sides+(k+1)%sides
                    faces.append((v-sides,w-sides,w,v))
        hook = b.mesh('Flag_Clip',verts,faces,b.brass,None,smooth=True)
        hook.location = x,y,h
        hook.rotation_euler.z = a


def cut_bunting(mesh):
    """Cut the shared artwork on all the factory boundaries. Constrained
    triangulation sets the 50 stars into the blue without floating patches."""
    from mathutils.geometry import delaunay_2d_cdt
    h = base.FLAG_HEIGHT
    width = shared.FLAG_ASPECT*h
    xy = [tuple(v.co[:2]) for v in mesh.vertices]
    polys = [tuple(p.vertices) for p in mesh.polygons]
    col = [p.material_index for p in mesh.polygons]
    def edges(extent,count):
        return [-extent/2+.004,*np.linspace(-extent/2,extent/2,count),extent/2-.004]
    # Match the grid lines to the stripes and to the .4-width canton.
    # Keep the regular grid a few millimetres off the star points. Long
    # triangles through an entire stripe would bridge across the pleats.
    grid = np.array([(x,y) for y in edges(h,FABRIC_Y)
                     for x in edges(width,FABRIC_X)])
    keep = np.ones(len(grid),bool)
    for i,p in enumerate(polys):
        if len(p)!=10:
            continue
        star = np.array([xy[j] for j in p])
        centre = star.mean(axis=0)
        local = np.abs(grid-centre)
        keep &= (local[:,0]**2+local[:,1]**2)>.034**2
        xy.append(tuple(centre))
        # Give each arm two half-length edges and an intermediate point.
        contour = []
        for j,(v,t) in enumerate(zip(star,np.roll(star,-1,axis=0))):
            contour.extend((p[j],len(xy)))
            xy.append(tuple(.5*(v+t)))
            if j%2:
                xy.append(tuple(centre+(v-centre)*2.05))
        polys[i] = tuple(contour)
    xy.extend(grid[keep].tolist())
    coords,_,faces,_,_,origin = delaunay_2d_cdt(xy,[],polys,1,1.e-6)
    idx = [col[max(o)] if o else 0 for o in origin]
    x,y = np.array(coords).T
    return np.clip(x/width+.5,0,1),np.clip(y/h+.5,0,1),faces,idx


def dress_flag(b,top):
    from region_board_fold import rest_shape
    h = base.FLAG_HEIGHT
    width = shared.FLAG_ASPECT*h
    obj = shared.us_flag(prefix='BOARD_Flag',height=h,location=base.FLAG_CENTRE)
    for col in list(obj.users_collection):
        col.objects.unlink(obj)
    b.collection.objects.link(obj)
    mesh = obj.data
    u,v,faces,idx = cut_bunting(mesh)
    # The artwork lies on the settled 3D surface, with a doubled-over hem.
    grid = rest_shape()
    # Roll the top corner out of the wire clip. The tight first pleat
    # would otherwise touch its return along the pin line.
    grid[-1,1:4] = ((.026,-.054,-.036),(.032,-.055,-.079),(.029,-.068,-.120))
    cloth = fabric(grid,u,v)
    ds = fabric(grid,u+.0005,v)-fabric(grid,u-.0005,v)
    dt = fabric(grid,u,v+.0005)-fabric(grid,u,v-.0005)
    normal = np.cross(ds,dt)
    normal /= np.maximum(np.linalg.norm(normal,axis=1)[:,None],1e-8)
    edge = np.minimum(np.minimum(u,1-u)*width,np.minimum(v,1-v)*h)
    roll = .0017*np.exp(-((edge-.005)/.006)**2)
    roll -= .00075*np.exp(-((edge-.021)/.006)**2)
    # Narrow shadow of the seam in the sewn field.
    seam = np.exp(-(np.abs((v*13+.5)%1-.5)/.085)**2)
    roll += .00126*seam*(.93+.43*np.cos(42*u+83*v))
    # The settled shape has a broad flat return. Preserve its line of
    # fall but put back two narrow creases fanning out from the top hook,
    # beneath the spacing of the coarse cloth calculation. Fade at pins.
    run,drop = width*u,h*(1-v)
    dist = np.hypot(run,drop)
    fan = np.arctan2(drop,run)
    weight = np.clip((run-.29)/.44,0.,1.)*np.clip((drop-.064)/.13,0.,1.)
    weight = weight*weight*(3.-2.*weight)
    for angle,sag,depth in ((.276,.018,-.014),(.413,.043,.024),(.682,-.057,-.021)):
        d = (fan-angle)*dist+sag*np.sin(4.1*dist+angle)
        wrinkle = np.exp(-(d/.044)**2)-.53*np.exp(-((d+.061)/.038)**2)
        roll += depth*wrinkle*weight
    # Fine creases where the weight hangs off the diagonal selvedge.
    roll += .0038*np.sin(59*fan+1.7*np.cos(8*dist))*weight*np.exp(-((fan-.47)/.32)**2)
    # Ease in the doubled edge and a little puckering in the heavier hem.
    hem = np.exp(-((width-run)/.11)**2)
    roll += .013*hem*np.sin(31*drop+3.*run)
    cloth[:,2] -= .018*hem*(.6+.4*np.sin(18*drop+2.1))
    cloth += roll[:,None]*normal
    a = FLAG_YAW
    x,y,dz = cloth.T
    sx,sy,_ = base.FLAG_BASE
    cx,cy,cz = base.FLAG_CENTRE
    # Hang the finished cloth off the near-left side of the staff. Turn
    # the fold so the obverse is presented to the viewing room.
    xyz = np.column_stack((sx-cx-x*cos(a)-y*sin(a),top-cz+dz,
                           cy-sy+x*sin(a)-y*cos(a)))
    mesh.clear_geometry()
    mesh.from_pydata(xyz.tolist(),[],faces)
    mesh.polygons.foreach_set('material_index',idx)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.update()
    coords = mesh.uv_layers.new()
    loops = np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',loops)
    coords.data.foreach_set('uv',np.column_stack((u,v))[loops].astype(np.float32).ravel())
    for i,m in enumerate(mesh.materials):
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Roughness'].default_value = .64
        p.inputs['Sheen Weight'].default_value = .18
        p.inputs['Specular IOR Level'].default_value = .26
        craft.vary(m,hue=.001,value=.06,rough=.095,scale=25.,seed=i+1)
        nt = m.node_tree
        opposite = nt.nodes.new('ShaderNodeBsdfTranslucent')
        opposite.location = (63,-565)
        opposite.inputs['Color'].default_value = m.diffuse_color
        blend = nt.nodes.new('ShaderNodeMixShader')
        blend.inputs[0].default_value = .16 if i==0 else .105
        blend.location = (360,80)
        nt.links.new(p.outputs[0],blend.inputs[1])
        nt.links.new(opposite.outputs[0],blend.inputs[2])
        out = nt.nodes['Material Output']
        out.location = (604,80)
        nt.links.new(blend.outputs[0],out.inputs[0])
    rim = obj.modifiers.new('BOARD_Bunting','SOLIDIFY')
    rim.thickness = .00054
    rim.offset = 0


def colours(b):
    top = base.FLAG_CENTRE[2]+base.FLAG_HEIGHT
    pole_fittings(b,top)
    snap_hooks(b,top)
    dress_flag(b,top)


def build():
    b = Board()
    finishes(b)
    wall_body(b)
    apertures(b)
    handling(b)
    b.atlas = atlas()
    clocks(b)
    service(b)
    colours(b)
