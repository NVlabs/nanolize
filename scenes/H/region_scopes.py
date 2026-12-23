"""Apollo MOCR-2 | the television monitors below the writing lights.

Local x right, y into the console, z up (zero at the centre of the CRT).
The face, rim, pulls and spill are keyed in shot frames. Tube
artwork is drawn in memory and packed in the blend. Serial 0 is at
the left of the trench as seen from the gallery. Data sources and levels are per serial.
"""
import math
import random
from math import pi, sin, cos
import bpy
import numpy as np
import base
import shared
import region_scopes_raster as raster

PREFIX = 'SCOPES_'
SEED = 690720
COUNT = 50
CHANNELS = ('31','17','34','11','16','63','47','33','13','41','14','37','36')
# The support is centred on the bay mark. The aperture sits a little
# left of centre in that support, leaving room for the right-hand knobs.
TUBE_X = -.010
WINDOW_X, WINDOW_Z = .157, .116
DIAL_X, RAIL_X = .15965, .1833
KNOB_VARIANTS = 8
# Serial numbers run left to right, trench to gallery, starting at zero.
# BOOSTER is 1 & 2. The single just left of the three CAPCOM seats is also dark.
STANDBY = (0, 1, 2, 12, 23, 38, 42, 47)
GREEN = (3, 13, 19, 25, 30, 34, 40, 45)
BLUE = (6, 10, 16, 22, 29, 43, 49)
WEAK = (4, 7, 11, 15, 20, 28, 31, 39, 48)
MISREGISTER = (3, 13, 24, 37, 46)
POLISH = (4, 6, 9, 13, 16, 22, 27, 32, 36, 42, 46)
FADED = (1, 4, 11, 17, 20, 31, 41, 48)
REPLACED = (7, 25, 44)
EXPOSED_HUB = (11, 24, 46)
GHOST = (1, 14, 33, 45)
DUST = (0, 2, 12, 32, 42, 47)
TAPED = (6, 15, 29, 44, 45)
WORN_GRIP = (1, 11, 14, 24, 33, 38, 48)
HANDLED = (1, 2, 3, 5, 10, 12, 13, 20, 22, 29, 32, 39, 43, 46, 47)
# Delay between the successive telemetry requests. The CAPCOM group
# includes the next tube at his left, visible between the shoulders.
UPDATES = ((8, (9, 8)), (17, (6, 7)), (30, (36, 35, 34)),
           (38, (14, 15)), (45, (18, 16, 17)))
WATTS = dict(GUIDO=.55, FLIGHT=.57, CAPCOM=.73, MGR=.36)
# Selected pages and picture levels, in the same order as the monitor serials.
PAGES = (
    0, 0, 0, 1, 5, 8, 6, 5, 0, 1,
    9, 7, 0, 6, 7, 2, 4, 0, 12, 10,
    11, 1, 3, 0, 9, 7, 6, 10, 7, 5,
    11, 10, 9, 8, 7, 5, 0, 10, 0, 11,
    4, 1, 0, 2, 3, 5, 8, 0, 10, 1,
)
# The active three stations have an open path to the gallery between
# shoulders. Alternate washed and tired sets elsewhere. In particular
# the near consoles have their brightness turned down for dark adaptation.
LEVELS = (
    0, 0, 0, .66, .51, .64, .95, .51, .82, 1.32,
    .50, .51, 0, .78, .86, .88, 1.33, 1.15, 1.42, .54,
    .55, .61, .50, 0, .50, .56, .51, .52, .54, .51,
    .52, .55, .60, .51, .55, .69, 1.09, .53, 0, .50,
    .51, .52, 0, .51, .54, .50, .51, 0, .50, .52,
)
FW, FH = base.CRT_FRAME
W, H = base.CRT_W, base.CRT_H
GY = base.CRT_GLASS_Y
# Data tiles have the same 4:3 aspect as the aperture.
NEGATIVE = (3, 6, 7, 11, 13, 20, 21, 25, 26, 30, 31, 33, 39, 43, 49)
NX, NZ = raster.W, raster.H
NUM_COLS = 8
NUM_ROWS = (COUNT + NUM_COLS-1)//NUM_COLS


def paint(name, code, rough=.45, metal=0., texture=0):
    m = bpy.data.materials.new(PREFIX+name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    m.diffuse_color = shared._rgba(code)
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if texture:
        nd = m.node_tree.nodes
        lk = m.node_tree.links.new
        noise = nd.new('ShaderNodeTexNoise')
        noise.location = -750, 724
        noise.inputs['Scale'].default_value = texture
        noise.inputs['Detail'].default_value = 2.0
        rng = nd.new('ShaderNodeMapRange')
        rng.location = -500, 713
        rng.inputs[3].default_value = max(.02,rough-.135)
        rng.inputs[4].default_value = rough+.135
        lk(noise.outputs['Fac'], rng.inputs[0])
        lk(rng.outputs[0], p.inputs['Roughness'])
        if metal > .1:
            # Subtle differences in the batch of enamel or plated alloy.
            c = m.diffuse_color
            a = nd.new('ShaderNodeObjectInfo')
            a.location = -903,155
            b = nd.new('ShaderNodeMixRGB')
            b.location = -503,155
            b.inputs[1].default_value = (.82*c[0],.86*c[1],.91*c[2],1.)
            b.inputs[2].default_value = (1.10*c[0],1.06*c[1],.99*c[2],1.)
            lk(a.outputs['Random'],b.inputs[0])
            lk(b.outputs[0],p.inputs['Base Color'])
    return m


def glass_finish(m,standby=False):
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Coat Weight'].default_value = 1. if standby else .89
    p.inputs['Coat Roughness'].default_value = .087 if m.name.endswith('old tube') else .031
    p.inputs['Coat IOR'].default_value = 1.65
    p.inputs['Specular IOR Level'].default_value = .88 if standby else .79
    return m


def tint(m,weight):
    """Use object colour for each tube's return or selector bulb.

    The area lights aim out from in front of the handles. They miss the
    side return on the bow and the narrow plate between the two knobs.
    Those parts share a little of the inner lip's changing phosphor light.
    """
    m.name = PREFIX+'EMIT_'+m.name[len(PREFIX):]
    m.cycles.emission_sampling = 'NONE'
    nt = m.node_tree
    info = nt.nodes.new('ShaderNodeObjectInfo')
    info.location = -507,-311
    p = nt.nodes['Principled BSDF']
    nt.links.new(info.outputs['Color'],p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value = weight
    return m


def finishes():
    return dict(
        metal=paint('Screw',shared.DURAL,.29,.74,20),
        pull=tint(paint('Pull','D6DBD9',.27,.52,13),.075),
        rubbed=tint(paint('Polished casting',shared.DURAL,.19,.70,11),.068),
        scale=tint(paint('Control plate','D0D0C3',.39,.22,12),.061),
        washer=tint(paint('Nickel ferrule','ADB3B4',.29,.64,16),.025),
        case=tint(paint('Enamel',base.MINT,.42,.125,21),.016),
        alt=tint(paint('Service plate','ACB2A7',.41,.15,18),.012),
        edge=paint('Seams',base.LIP,.50,.32),
        blackout=paint('Recess','121316',.64),
        mask=paint('Hood','232628',.305,.15,6),
        faded=paint('Chalked moulding','545354',.54,.10,5),
        seal=paint('Compression seal',shared.CARBON,.58),
        glaze=tint(paint('Bevel','202327',.268),.058),
        inside=tint(paint('Inner moulding','191B1E',.47),.012),
        off=glass_finish(paint('Cold glass','516065',.112,.15,7),True),
        cold=glass_finish(paint('Cold replacement','53646F',.089,.19,8),True),
        film=glass_finish(paint('Cold old tube','80847C',.18,.13,5),True),
        throat=tint(paint('Lip','1D1C21',.47),.067),
        amber=tint(paint('Numeral','694225',.39),.78),
        fringe=tint(paint('Diffusion','694225',.39),.165),
        filter=paint('Smoked filter','191B1E',.245,0.),
        trim=paint('Satin strip','7F8784',.31,.55),
        black=paint('Phenolic','1C1B1C',.39),
        upper=paint('Pressed resin','222123',.33),
        lower=paint('Plain cap','303032',.35),
        used=paint('Buffed rim','49423B',.13,.21,4),
        thumb=tint(paint('Worn hub','61564B',.165,.32,3),.032),
        grip=paint('Hand oil','7E827C',.18,.53,5),
        bright=tint(paint('Machined ring','C2BCB4',.19,.60,8),.04),
        spine=tint(paint('Satin bow edge','E0DBD4',.24,.44,7),.111),
        bare=paint('Exposed sleeve','9C8C72',.26,.62,6),
        cap=paint('Replacement','E4D9B9',.28,.12,6),
        ivory=paint('Fibre cap','B6A586',.42,.11,5),
        marker=paint('Lacquer index',shared.PORCELAIN,.43),
        old=paint('Adhesive residue','514434',.66),
        clean=paint('Under paper','CAD1BB',.41),
        dirt=paint('Fine dust','918878',.85),
        lint=paint('Lint','BBB39A',.87),
        linen=paint('Old tape','BFAE88',.76,0.,10),
        paper=paint('Torn tape','DDD4BB',.73,0.,13),
    )


class Parts:
    """Profile sweeps. Consecutive loops run CCW in x,z, the camera side."""
    def __init__(self):
        self.verts, self.faces, self.materials, self.indices, self.smooth = [], [], [], [], []

    def face(self, indices, mat, smooth=False):
        self.faces.append(indices)
        if mat not in self.materials:
            self.materials.append(mat)
        self.indices.append(self.materials.index(mat))
        self.smooth.append(smooth)

    def band(self, ring, previous, mat, smooth=False):
        p = len(self.verts)
        self.verts.extend(ring)
        if previous is not None:
            for i in range(len(ring)):
                j = (i+1)%len(ring)
                self.face((previous+i,previous+j,p+j,p+i),mat,smooth)
        return p

    def plate(self, x, z, w, h, back, front, rad, mat, bevel=.001, steps=2, back_cap=True):
        k = self.band(loop(w,h,rad,back,x,z,steps),None,mat)
        n = len(self.verts)-k
        if back_cap:
            self.face(tuple(reversed(range(k,k+n))),mat)
        k = self.band(loop(w,h,rad,front+bevel,x,z,steps),k,mat)
        k = self.band(loop(w-bevel*2,h-bevel*2,rad-bevel,front,x,z,steps),k,mat)
        self.face(tuple(range(k,k+n)),mat)

    def turn(self, x, z, profile, n=12):
        k = None
        for radius, y, mat in profile:
            pts = [(x+radius*cos(2*pi*i/n),y,z+radius*sin(2*pi*i/n))
                   for i in range(n)]
            k = self.band(pts,k,mat,True)
        self.face(tuple(range(k,k+n)),mat)

    def make(self,name,uv=False,dx=0.):
        me = bpy.data.meshes.new(PREFIX+name)
        verts = [(x+dx,y,z) for x,y,z in self.verts] if dx else self.verts
        me.from_pydata(verts,[],self.faces)
        for m in self.materials:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',self.smooth)
        if uv:
            layer = me.uv_layers.new(name=PREFIX+'Raster')
            for i,c in enumerate(me.loops):
                x,y,z = self.verts[c.vertex_index]
                # A half-texel guard on each side protects glancing views
                # of the portion of the glass tucked under the gasket.
                layer.data[i].uv = (max(.5/NX,min(1.-.5/NX,x/W+.5)),
                                    max(.5/NZ,min(1.-.5/NZ,z/H+.5)))
        me.update()
        return me


def loop(w,h,r,y,x=0.,z=0.,steps=5,div=0):
    """Rounded rectangle with extra vertices along straights for the glass."""
    pts = []
    for k,(i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        cx, cz = x+i*(w*.5-r), z+j*(h*.5-r)
        for n in range(steps+1):
            a = (k+n/steps)*pi/2
            pts.append((cx+r*cos(a),y,cz+r*sin(a)))
        u,_,v = pts[-1]
        for n in range(1,div+1):
            f = n/(div+1)
            if k%2:
                pts.append((u,y,v-f*j*(h-2*r)))
            else:
                pts.append((u-f*i*(w-2*r),y,v))
    return pts


# A few batches of replacement tubes from the stores. Sag is in metres
# from centre glass to the rubber lip. The corners flatten to fit the seat.
# The second pair of coefficients changes the roll at the shoulders.
CROWNS = ((.0176,.0190,.16,.39),
          (.0124,.0142,.08,.19),
          (.0191,.0183,.19,.58),
          (.0162,.0168,.07,.68),
          (.0156,.0187,.24,.29),
          (.0186,.0194,.18,.50))


def lens_depth(x,z,die):
    dx,dz,bx,bz = CROWNS[die]
    u,v = (x/(W*.5))**2,(z/(H*.5))**2
    cu,cv = u*(1.-bx+bx*u),v*(1.-bz+bz*v)
    corner = .0197
    return GY+dx*cu+dz*cv+(corner-dx-dz)*cu*cv


def glass(m,die):
    """Crowned glass with the cut edge tucked under the rubber throat."""
    p = Parts()
    k = None
    for step in range(10,0,-1):
        a = step/10.
        path = loop((W+.003)*a,(H+.003)*a,.035*a,0.,steps=5,div=9)
        pts = [(x,lens_depth(x,z,die),z) for x,_,z in path]
        k = p.band(pts,k,m['off'],True)
    p.face(tuple(range(k,len(p.verts))),m['off'],True)
    return p.make('Tube envelope %d'%die,uv=True,dx=TUBE_X)


def bezel(m):
    p = Parts()
    k = None
    # Rounded outside shoulder, worn high point, flocked setback,
    # discontinuity, retaining gasket and the inner lip facing the light.
    for w,h,r,y,material in (
            (.310,.251,.057,-.010,'edge'),
            (.310,.251,.057,-.028,'mask'),
            (.309,.249,.056,-.034,'mask'),
            (.306,.245,.053,-.0385,'mask'),
            (.303,.241,.051,-.040,'mask'),
            (.298,.234,.048,-.040,'mask'),
            (.293,.228,.044,-.038,'mask'),
            (.286,.217,.037,-.033,'inside'),
            (W,H,.034,-.031,'inside'),
            (W-.002,H-.002,.033,-.029,'seal'),
            (W-.002,H-.002,.033,-.0117,'throat')):
        # The rolled lower edge picks up a broader reflection of the
        # bright face. The upper bevel looks dark from the gallery.
        ring = loop(w,h,r,y,steps=8,div=3)
        k = p.band(ring,k,m[material],material=='mask')
        if material=='inside':
            if m['glaze'] not in p.materials:
                p.materials.append(m['glaze'])
            lower = p.materials.index(m['glaze'])
            for j,(_,_,z) in enumerate(ring):
                if z < -.092:
                    p.indices[j-len(ring)] = lower
    return p.make('Mask and gasket',dx=TUBE_X)


def pull(p,m,x):
    """Satin cast bow with a hand-buffed ridge and two flanged feet."""
    for z in (-.061,.061):
        p.plate(x,z,.0143,.026,-.0046,-.013,.005,m['washer'],.0015)
    path = [(-.012,-.061,-pi/2,1.),(-.018,-.061,-pi/2,.94)]
    for j in range(5):
        a = -pi/2+j*pi/8
        path.append((-.037-.014*cos(a),-.047+.014*sin(a),a,.94))
    path.extend([(-.052,-.029,0,.96),(-.053,0,0,1.),(-.052,.029,0,.96)])
    for j in range(5):
        a = j*pi/8
        path.append((-.037-.014*cos(a),.047+.014*sin(a),a,.94))
    path += [(-.018,.061,pi/2,.94),(-.012,.061,pi/2,1.)]
    k = None
    for y,z,a,scale in path:
        ring = []
        for j in range(12):
            t = 2*pi*j/12
            # Flat sides, a broad outer radius and a narrower inside bevel.
            u = .00695*scale*max(-1,min(1,cos(t)*1.13))
            v = .0092*scale*sin(t)
            ring.append((x+u,y+v*cos(a),z-v*sin(a)))
        k = p.band(ring,k,m['rubbed' if abs(z)<.048 and a==0 else 'pull'],True)
        if -.061<z<.062 and y<-.035:
            if m['spine'] not in p.materials:
                p.materials.append(m['spine'])
            # A narrow ground flat along the crown catches the strip.
            for j in (8,9):
                p.indices[j-len(ring)] = p.materials.index(m['spine'])


def fasteners(p,m):
    # Three captive screws and their dark shoulders. The last corner
    # is reserved for the selector window.
    for x,z in ((-.169,-.119),(-.169,.119),(.169,-.119)):
        p.turn(x,z,[(.005,-.011,m['edge']),(.005,-.0126,m['edge']),
                    (.0044,-.0129,m['trim']),(.0044,-.0142,m['metal']),
                    (.0034,-.015,m['metal'])],8)
        p.plate(x,z,.006,.0012,-.0149,-.0152,.00025,m['edge'],.0001,1)


def housing(m,powered):
    p = Parts()
    # Back of the shim is open against the upright.
    p.plate(0,0,.380,.281,0.,-.005,.006,m['alt'],back_cap=False)
    p.plate(0,0,FW,FH,-.0048,-.0115,.004,m['case'],.0016)
    p.plate(TUBE_X,-.130,.282,.008,-.011,-.014,.0014,m['trim'])
    # Smoked channel window at the upper right. No alarm legends.
    p.plate(WINDOW_X,WINDOW_Z,.047,.033,-.011,-.015,.002,m['blackout'])
    p.plate(WINDOW_X,WINDOW_Z,.042,.029,-.0148,-.016,.0015,m['filter'],.0003)
    fasteners(p,m)
    for x in (-RAIL_X,RAIL_X):
        pull(p,m,x)
    # Narrow raised plate punched for the two dials and the short switch.
    p.plate(.1607,0,.0309,.170,-.01135,-.014,.003,m['scale'],.0012)
    for z in (-.054,0.):
        p.turn(DIAL_X,z,[(.0145,-.0138,m['edge']),(.0145,-.015,m['trim']),
                        (.0132,-.016,m['washer'])],12)
    p.plate(DIAL_X,.020,.0038,.0095,-.0138,-.0146,.0006,m['marker'],.0002)
    start = len(p.verts)
    p.turn(DIAL_X,.054,[(.0105,-.0139,m['edge']),(.0105,-.015,m['metal']),
                       (.0092,-.0165,m['washer']),(.0038,-.017,m['black']),
                       (.0038,-.029,m['metal']),(.0075,-.035,m['black']),
                       (.006,-.041,m['black'])],8)
    # Lever travel is about 24 mm at the tip between on and off.
    angle = -.51 if powered else .51
    for j,(x,y,z) in enumerate(p.verts[start+32:],start+32):
        dy,dz = y+.017,z-.054
        p.verts[j] = (x,-.017+dy*cos(angle)-dz*sin(angle),
                      .054+dy*sin(angle)+dz*cos(angle))
    return p.make('Monitor and pulls '+('live' if powered else 'off'))


def knob(p,m,single,z,angle,rim,cap):
    """Fine flutes, raised hub, inset cap, painted pointer."""
    r = (.0136 if single else .0132)
    k = None
    for size,y,mat,grooves in ((.68,-.015,rim,0.),(1.,-.020,rim,.07),
                              (1.,-.0348,rim,.07),(.89,-.0369,rim,0.),
                              (.77,-.0375,cap,0.)):
        ring = []
        for j in range(20):
            t = angle+pi*j/10
            rad = size*r*(1.-grooves*(j%2))
            ring.append((DIAL_X+rad*cos(t),y,z+rad*sin(t)))
        k = p.band(ring,k,mat,not grooves)
    p.face(tuple(range(k,k+20)),cap)
    # Painted radial slash below the fixed index.
    s = len(p.verts)
    p.plate(0,.006,.0034,.008,-.0374,-.0377,.0003,m['marker'],.0001,1)
    for j,(x,y,d) in enumerate(p.verts[s:],s):
        p.verts[j] = (DIAL_X+x*cos(angle)+d*sin(angle),y,z+d*cos(angle)-x*sin(angle))


def knobs(m,single,index,open_hub=False):
    rng = random.Random(SEED+11*index)
    p = Parts()
    knob(p,m,single,0.,rng.uniform(-2.18,2.19),m['upper'],m['seal'])
    knob(p,m,single,-.054,rng.uniform(-1.98,2.27),m['black'],
         m['blackout' if open_hub else 'lower'])
    if open_hub:
        p.turn(DIAL_X,-.054,[(.0085,-.0372,m['bare']),(.0085,-.0392,m['bare']),
                            (.007,-.040,m['metal'])],12)
        p.plate(DIAL_X,-.054,.011,.002,-.0399,-.0403,.0004,m['edge'],.0001,1)
    return p.make(('Single' if single else 'Twin')+' controls %d'%index)


def dust_strip(m,index):
    """Dirt catches on the lower sloping face of the rubber gasket.

    Follow the 5.5 mm land between the two moulding radii. Ragged breaks
    where someone has tried to clean the edge with the tip of a cloth.
    """
    rng = random.Random(SEED+index*59)
    p = Parts()
    a = rng.uniform(-.098,-.062)
    for chunk in range(6):
        length = min(.098-a,rng.uniform(.016,.054))
        if length<.002:
            break
        k = None
        for j in range(7):
            x = a+length*j/6
            lo = rng.uniform(.012,.21)
            hi = rng.uniform(.36,.98)
            def edge(f,h):
                return (x,-.033-.005*f-h,-.1085-.0055*f+h)
            path = [edge(lo,-.00012),edge(lo,.00017),
                    edge(hi,.00011),edge(hi,-.00012)]
            k = p.band(path,k,m['dirt' if rng.random()>.22 else 'lint'])
        a += length+rng.uniform(.0015,.0092)
    return p.make('Lint %d'%index,dx=TUBE_X)


def adhesive(m,index):
    """Slightly crooked ghost. A shallow stained edge around cleaner enamel."""
    p = Parts()
    rng = random.Random(SEED+index*59)
    angle = rng.uniform(-.043,.035)
    x,z = -.142,.129
    w = rng.uniform(.036,.044)
    k = None
    for width,height,y in ((w,.0121,-.01157),(w-.0055,.0074,-.01169)):
        points = []
        for a,_,b in loop(width,height,.0017,y,steps=2,div=3):
            points.append((x+a*cos(angle)-b*sin(angle),y,
                           z+b*cos(angle)+a*sin(angle)+rng.uniform(-.00041,.00041)))
        k = p.band(points,k,m['old'])
    p.face(tuple(range(k,len(p.verts))),m['clean'])
    return p.make('Label outline %d'%index)


def marker_tape(m,index):
    """A torn remnant of paper tape folded over a short part of the hood.

    Follow the extruded section at the straight part of the bezel. Only
    the free end lifts from the shell. Keep clear of the active picture.
    """
    p = Parts()
    rng = random.Random(SEED+653*index)
    center = rng.choice((-.052,-.035,.047,.022))
    width = rng.uniform(.048,.079)
    rise = rng.uniform(-.0026,.0026)
    side = 1. if index in (6,29,45) else -1.
    lift = rng.uniform(.0004,.0025)
    curve = ((-.034,.1096),(-.038,.114),(-.040,.117),
             (-.040,.1205),(-.0385,.1225),(-.034,.1245),
             (-.028,.1255),(-.022,.1255))
    mat = m['linen' if index%2 else 'paper']
    k = None
    for j in range(11):
        t = j/10
        x = center+width*(t-.5)
        peel = lift*max(0.,(t-.74)/.26)**2
        path = []
        for i,(y,z) in enumerate(curve):
            dx = (.00048*i if index%2 else -.00035*i)
            if j in (0,10):
                dx += rng.uniform(-.0013,.0013)
            # A diagonal leading edge on the bevel.
            if i==0:
                z += (t-.5)*rise+rng.uniform(-.0004,.0004)
                y = -.033-(z-.1085)*.005/.0055
            if i==len(curve)-1:
                y += (t-.5)*rise+rng.uniform(-.0011,.0011)
            a,b = curve[max(0,i-1)],curve[min(len(curve)-1,i+1)]
            dy,dz = b[0]-a[0],b[1]-a[1]
            offset = (.00025+peel)/math.hypot(dy,dz)
            path.append((x+dx,y-dz*offset,(z+dy*offset)*side))
        # Paper thickness at the torn ends.
        path += [(x,y+.00013,z-side*.00010) for x,y,z in reversed(path)]
        k = p.band(path if side<0 else path[::-1],k,mat)
        if j==0:
            p.face(tuple(reversed(range(k,len(p.verts)))),m['old'])
    p.face(tuple(range(k,len(p.verts))),m['old'])
    return p.make('Tape %d'%index,dx=TUBE_X)


# Two tiny incandescent numerals per selected source, below a smoked mask.
# Reconstructed channel assignments. They identify pages, never time.
NUMERALS = {
    '1': [(-2,2),(0,4),(0,-4)],
    '3': [(-2,3),(-1,4),(1,4),(2,3),(2,1),(0,0),(2,-1),
          (2,-3),(1,-4),(-1,-4),(-2,-3)],
    '4': [(1,-4),(1,4),(-2.5,-1),(2.5,-1)],
    '6': [(2,3),(1,4),(-1,4),(-2,2),(-2,-3),(-1,-4),(1,-4),
          (2,-3),(2,0),(1,1),(-1,1),(-2,0)],
    '7': [(-2,4),(2,4),(2,3),(-1,-1),(-1.5,-4)],
}


def selector(m,page):
    p = Parts()
    for i,g in enumerate(CHANNELS[page]):
        x0,z0 = WINDOW_X+(i-.5)*.0185,WINDOW_Z
        for wide,y,finish in ((.00195,-.01609,'fringe'),(.00106,-.01622,'amber')):
            k = None
            path = NUMERALS[g]
            for j,(x,z) in enumerate(path):
                a,b = path[max(0,j-1)],path[min(j+1,len(path)-1)]
                dx,dz = b[0]-a[0],b[1]-a[1]
                step = wide/max(.001,math.hypot(dx,dz))
                u,v = x0+.00232*x,z0+.00224*z
                k = p.band([(u-dz*step,y,v+dx*step),(u+dz*step,y,v-dx*step),
                            (u+dz*step,y+.000075,v-dx*step),
                            (u-dz*step,y+.000075,v+dx*step)],k,m[finish])
                if not j:
                    p.face((k+3,k+2,k+1,k),m[finish])
            p.face((k,k+1,k+2,k+3),m[finish])
    return p.make('Source '+CHANNELS[page])


def phosphor(i):
    # Blue filters deepen the edge falloff of the nominal 7600 K phosphor.
    rng = random.Random(SEED+i)
    dr,dg = rng.uniform(-.052,.052),rng.uniform(-.05,.05)
    if i in BLUE:
        return (.522+dr,.720+dg,1.)
    if i in GREEN:
        return (.881+dr,.928+dg,.684)
    return (.814+dr,.792+dg,.866+rng.uniform(-.062,.084))


def screen_atlas():
    atlas = np.zeros((NUM_ROWS*NZ,NUM_COLS*NX,4),np.float32)
    atlas[:,:,3] = 1.
    returns = {}
    for i in range(COUNT):
        z,x = (i//NUM_COLS)*NZ,(i%NUM_COLS)*NX
        tile = atlas[z:z+NZ,x:x+NX,:3]
        if i not in STANDBY:
            tile[:] = raster.channels(i,PAGES[i],cue(i),i in WEAK,
                                      i in MISREGISTER,i in NEGATIVE)
        if cue(i):
            returns[i] = return_curve(i,tile)
        if i in HANDLED:
            # Static tubes have a spare channel for the surface film.
            assert cue(i) is None
            film = raster.contact_film(i)
            tile[:,:,2] = film
            tile[:,:,:2] *= 1.-.38*film[:,:,None]
    im = bpy.data.images.new(PREFIX+'Monochrome',width=NUM_COLS*NX,
                             height=NUM_ROWS*NZ,alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(atlas.ravel())
    im.update()
    im.pack()
    return im,returns


def cue(i):
    for frame,group in UPDATES:
        if i in group:
            return frame+group.index(i)
    return None


def keys(block,prop,points,name):
    for f,v in points:
        setattr(block,prop,v)
        block.keyframe_insert(data_path=prop,frame=f)
    act = block.id_data.animation_data.action
    act.name = PREFIX+name
    for fc in act.fcurves:
        for k in fc.keyframe_points:
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'


def load_curve(i):
    # Data requests arrive in groups, but individual monitors settle
    # differently. The final refresh finishes at S2 f52.
    f = cue(i)
    lead = 2.+.34*(i%4)
    tail = 3.75+.38*(i%4)
    # Keep the other requests quieter than the three main returns.
    depth = (1. if i in (9,16,18,36) else (.8 if i in (8,17,35) else .62))
    return [(f-lead,0.),(f-.25,depth),(f+1.05,.64*depth),(f+tail,0.)]


def return_curve(i,tile):
    """Meter each request against its own picture.

    Linear luminance before the rewrite, with the lower part partially
    blanked, and as the new block comes up. The last level is held across
    the cut. Only the broad lamp averages with the neighbouring monitor.
    """
    old,new,mask = tile.transpose(2,0,1)
    start = float(old.sum())
    points = []
    for frame,load in load_curve(i):
        field = old if frame<cue(i) else new
        watts = float((field*(1.-load*(1.-mask))).sum())/start
        points.append((frame,watts))
    return points


def apply_curve(block,prop,curve,convert,name):
    """S1 sees old fields. S2 has the request. S3 gets a still end state."""
    if not curve or base.shot_id()=='S1':
        setattr(block,prop,convert(1.))
    elif base.shot_id()=='S3':
        setattr(block,prop,convert(curve[-1][1]))
    else:
        keys(block,prop,[(f,convert(q)) for f,q in curve],name)


def inner_reflection(part,i,label,curve):
    c = phosphor(i)
    level = LEVELS[i]*(.30 if i in NEGATIVE else .86)
    def rgba(q):
        return (*(level*v*q for v in c),1.)
    apply_curve(part,'color',curve,rgba,'Return_'+label)


def take(i,image,label,cold=None):
    if cold is not None:
        m = cold.copy()
        m.name = PREFIX+'Standby '+label
    else:
        tint_code = ('2F383E','3F4C50','434E4C','39474A')[i%4]
        m = glass_finish(paint('EMIT_'+label,tint_code,.106,0.,6))
        m.cycles.emission_sampling = 'NONE'
    nt = m.node_tree
    lk = nt.links.new
    def node(t,x,z=20):
        n = nt.nodes.new('ShaderNode'+t)
        n.location = x,z
        return n
    p = nt.nodes.get('Principled BSDF')
    p.location = 164,320
    nt.nodes['Material Output'].location = 500,320
    uv = node('TexCoord',-1590)
    tex = node('VectorMath',-1390)
    tex.operation = 'MULTIPLY_ADD'
    tex.inputs[1].default_value = (1/NUM_COLS,1/NUM_ROWS,1.)
    tex.inputs[2].default_value = ((i%NUM_COLS)/NUM_COLS,(i//NUM_COLS)/NUM_ROWS,0.)
    lk(uv.outputs['UV'],tex.inputs[0])
    img = node('TexImage',-1180)
    img.image = image
    lk(tex.outputs[0],img.inputs[0])
    sep = node('SeparateColor',-870)
    lk(img.outputs['Color'],sep.inputs[0])
    coat = p.inputs['Coat Roughness']
    if cold is None:
        coat.default_value = (.029,.045,.025,.061,.034,.036,.070)[i%7]
    if i in HANDLED:
        rough = node('Math',-255,680)
        rough.operation = 'MULTIPLY_ADD'
        rough.inputs[1].default_value = .49
        rough.inputs[2].default_value = coat.default_value
        lk(sep.outputs[2],rough.inputs[0])
        lk(rough.outputs[0],coat)
        dust = node('MixRGB',-483,554)
        dust.inputs[1].default_value = m.diffuse_color
        dust.inputs[2].default_value = shared._rgba('A59F90')
        lk(sep.outputs[2],dust.inputs[0])
        lk(dust.outputs[0],p.inputs['Base Color'])
    if cold is not None:
        return m
    cross = node('MixRGB',-670)
    lk(sep.outputs[0],cross.inputs[1])
    lk(sep.outputs[1],cross.inputs[2])
    cross.inputs[0].default_value = 0.
    out = cross.outputs[0]
    f = cue(i)
    # Animate the partial blanking upstream, leaving the static power
    # socket intact for the lighting team's per-bank exposure trim.
    if f is not None:
        if base.shot_id()=='S2':
            load = node('MixRGB',-645,-246)
            load.blend_type = 'MULTIPLY'
            lk(out,load.inputs[1])
            lk(sep.outputs[2],load.inputs[2])
            out = load.outputs[0]
            # Only the data change travels from top to bottom. A received
            # field replaces the old one over a frame with a soft trailing
            # edge from phosphor persistence. No rolling or moving picture.
            axis = node('SeparateXYZ',-1240,-473)
            sweep = node('Math',-890,-473)
            sweep.operation = 'MULTIPLY_ADD'
            sweep.use_clamp = True
            lk(uv.outputs['UV'],axis.inputs[0])
            lk(axis.outputs['Y'],sweep.inputs[0])
            sweep.inputs[1].default_value = 1.72
            lk(sweep.outputs[0],cross.inputs[0])
            keys(sweep.inputs[2],'default_value',
                 [(f-.50,-1.72),(f+.92,1.)],'Load_'+label)
            keys(load.inputs[0],'default_value',load_curve(i),'Load_'+label)
        elif base.shot_id()=='S3':
            cross.inputs[0].default_value = 1.
    # Thick face glass looks more blue where the picture fades.
    response = node('MixRGB',-452,-231)
    c = phosphor(i)
    # The glass filter is most visible in shadow. It differs slightly
    # between batches, including on the negative presentations.
    if i in GREEN:
        low = (.57,.641,.554)
    elif i in BLUE:
        low = (.315,.412,.777)
    else:
        low = (.510,.472,.655)
    response.inputs[1].default_value = (*low,1.)
    response.inputs[2].default_value = (*c,1.)
    lk(out,response.inputs[0])
    hue = node('MixRGB',-268)
    hue.blend_type='MULTIPLY'
    hue.inputs[0].default_value = 1.
    lk(response.outputs[0],hue.inputs[2])
    lk(out,hue.inputs[1])
    gain = node('VectorMath',-40,-100)
    gain.operation = 'SCALE'
    gain.inputs['Scale'].default_value = raster.FIELD_RANGE
    lk(hue.outputs[0],gain.inputs[0])
    lk(gain.outputs[0],p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value = LEVELS[i]
    return m


def mount(coll,tag,mesh,pos,rot=0.,changes=None):
    ob = bpy.data.objects.new(PREFIX+tag,mesh)
    coll.objects.link(ob)
    ob.location = pos
    ob.rotation_euler.y = rot
    if changes:
        for slot in ob.material_slots:
            if slot.material in changes:
                dst = changes[slot.material]
                slot.link = 'OBJECT'
                slot.material = dst
    return ob


def spill(coll,role,curve):
    name = PREFIX+'LAMP_'+role
    lamp = bpy.data.lights.new(name,'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = .310,.179
    lamp.color = (.704,.830,1.)
    lamp.cycles.max_bounces = 1
    w = WATTS[role]
    # The area represents the right tube plus a fraction of light
    # from the other side of the casting. Leave MGR steady.
    apply_curve(lamp,'energy',curve,lambda q:w*(.25+.75*q),'Spill_'+role)
    ob = bpy.data.objects.new(name,lamp)
    coll.objects.link(ob)
    ob.location = base.local(role,base.CRT_CENTRES[1],-.061,base.CRT_Z)
    ob.rotation_euler.x = -pi/2


def build():
    coll = bpy.data.collections.new('SCOPES')
    bpy.context.scene.collection.children.link(coll)
    m = finishes()
    atlas,returns = screen_atlas()
    sources = [selector(m,i) for i in range(len(CHANNELS))]
    shell = {k:housing(m,k) for k in (True,False)}
    surround = bezel(m)
    glassware = [glass(m,k) for k in range(len(CROWNS))]
    control = {(single,i):knobs(m,single,i) for single in (False,True)
               for i in range(KNOB_VARIANTS)}
    i = 0
    rng = random.Random(SEED)
    for b in base.BAYS:
        for j,x in enumerate(b.crt):
            tag = (b.role if b.role!='-' else b.id)+'_'+('R' if j else 'L')
            curve = returns.get(i)
            p = base.local(b,x,0.,base.CRT_Z)
            roll = rng.uniform(-.004,.004)
            def add(kind,data,swaps=None):
                return mount(coll,kind+'_'+tag,data,p,roll,swaps)
            variants = {m['case']:m['alt']} if i%6==3 else {}
            if i in WORN_GRIP:
                variants[m['rubbed']] = m['grip']
                variants[m['spine']] = m['grip']
            if i in POLISH:
                variants[m['washer']] = m['bright']
            plate = add('Rack',shell[i not in STANDBY],variants)
            inner_reflection(plate,i,'Rack_'+tag,curve)
            rim_swap = {}
            if i in FADED:
                rim_swap[m['mask']] = m['faded']
            if i in STANDBY:
                rim_swap[m['throat']] = m['seal']
            bezel_ob = add('Bezel',surround,rim_swap)
            inner_reflection(bezel_ob,i,tag,curve)
            if i not in STANDBY:
                source = add('Source',sources[PAGES[i]])
                intensity = .95 if cue(i) else .66+rng.uniform(-.14,.15)
                source.color = (intensity,.451*intensity,.158*intensity,1.)
            changes = {}
            if i in POLISH:
                changes[m['upper']] = m['used']
                changes[m['seal']] = m['thumb']
            if i in REPLACED:
                changes[m['lower']] = m['ivory' if i==25 else 'cap']
            module = control[len(b.crt)==1,i%KNOB_VARIANTS]
            if i in EXPOSED_HUB:
                module = knobs(m,len(b.crt)==1,i,True)
            knob_set = add('Controls',module,changes)
            if i in POLISH:
                inner_reflection(knob_set,i,'Thumb_'+tag,curve)
            if i in TAPED:
                add('Tape',marker_tape(m,i))
            if i in DUST:
                add('Lint',dust_strip(m,i))
            if i in GHOST:
                add('Print',adhesive(m,i))
            if i in STANDBY:
                # The retired pair at BOOSTER keep different coatings.
                mat = m['film' if i==47 else ('off','film','cold')[i%3]]
                if i in HANDLED:
                    mat = take(i,atlas,tag,mat)
            else:
                mat = take(i,atlas,tag)
            face = glassware[(i+2*(i//3))%len(CROWNS)]
            tube = add('CRT',face,{m['off']:mat} if mat!=m['off'] else None)
            tube['serial'] = i
            tube['bay'] = b.id
            tube['channel'] = 'OFF' if i in STANDBY else CHANNELS[PAGES[i]]
            tube['S2_update'] = cue(i) or 0
            if j==1 and b.role in WATTS:
                spill(coll,b.role,curve)
            i += 1
    assert i==COUNT and len(LEVELS)==len(PAGES)==COUNT
    assert all((i in STANDBY)==(w==0) for i,w in enumerate(LEVELS))
    assert len({PAGES[j] for j in range(COUNT) if j not in STANDBY})==len(CHANNELS)
