"""G / 001 · registration and returned horizon on the upper starboard panels.

All marks are in aircraft metres. The shared planform, smooth normals, stencil,
Skin batches and horizon remain the source of the two pictures. The service map
records wear only, driven by panel stations in this file, never by screen space.

Finish controls
  S4  Adjust the angular lobe with BLUE_CENTRE and BLUE_WIDTH, then its peak
      with BLUE_INK and BLUE_WHITE. Keep the actual coating in registration().
  S5  DULL_JOINTS locates the local interruptions. COAT is the shared nominal
      roughness. AIR and aircraft attitude determine the position of the return.
  Height  The stencil follows the actual station of each Skin mark. Do not
      offset the entire lettering to clear just the countersunk fasteners.
"""
from math import sin, cos, pi, tau, sqrt, ceil
import random

import bpy
import numpy as np
from mathutils import Vector

import base
import shared


# Stations of the existing marks in shared._wing_markings.
PREFIX = 'INK_'
SIDE = base.JET + '.Starboard.'
SEED = 730630
SEED_BAY = SEED+111
SEED_EDGE, SEED_PLUG, SEED_CLOTH = SEED+9, SEED+21, SEED+44
SEED_SPLICE, SEED_LEADING, SEED_DRIVER = SEED+50, SEED+63, SEED+95
REG_X, REG_Y, REG_W, REG_H = base.REG
ROOT, TIP = base.ROOT_END, base.TIP_START
STOP = base.HINGE_X - .010
STRIP = base.LIP_WIDTH - .025
SECTION_Y = (7.30, 7.88, 8.49, 9.08, 9.68, 10.28, 10.88, 11.41)
LONG = (7.95, 8.04)
ROWS = (7.92, 8.07)
# Inner two already have hairlines. Outer two close a forward bay and the
# fixed skin before the elevon hinges.
CROSS = (38.53, 40.05, 43.28, 44.24)
CAPS = ((40.775, 8.43), (43.70, 8.43), (43.70, 9.98))
PLUGS = ((38.825, 8.43), (39.80, 8.43), (41.75, 8.43), (42.725, 8.43),
         (41.75, 9.98), (42.725, 9.98))
SCREWS = 8
PLUG_BOLTS = 6
RIM_STEPS, HEAD_STEPS = 144, 14
# Lid above its seating at the key, shoulder and screw circle, metres.
CAP_SECTIONS = ((.00071, .00090, .00078),
                (.00079, .00059, .00072),
                (.00077, .00090, .00068))
# Outer faces of rolled beads. Diameters and hole positions are fixed.
# A few millimetres of flat in the radius pick up the remote rim as the
# airframe banks. Small differences of set and finish from cap to cap.
LIP_PHASE = (2.43,2.16,2.29)
CAP_RAKE = (.2492,.3057,.2510)
PLUG_RAKE = (.1824,.2208,.262,.2814,.1778,.2191)
PLUG_PHASE = (2.47,2.57,2.35,2.22,2.11,2.42)
CAP_RADII = (.0187,.020,.024,.032,.042,.054,.068,.080,.092,.103,.110,
             .116,.120,.124,.128,.132,.135,.137)
# Centre height and clocking of the six smaller pressed inspection plates.
PLUG_DEPTH = (.00041, .00069, .00086, .00043, .00057, .00083)
PLUG_ANGLE = (-.06,.23,.23,-.06,.23,.23)
PLUG_STEPS = 90
PLUG_RADII = (.011,.022,.036,.048,.06,.07,.078,.082,.085,.089,.094,.100,.104)
EDGE_PITCH, HEAD_PITCH = .123, .16
BAY_SPAN, BAY_COUNT, BAY_INSET = 18, 5, .040
HEAD_COUNT, HEAD_START = 160, 19.31    # Before clipping to the ogive
WIPE_FIBRES = 14
STRIP_GLOSS = (.010, .008, .045, .011, .007, -.019, .000, .009, .011)
# In CAPS + PLUGS order. Add to the lacquer's reflectance scale and coat roughness.
AGE_DENSITY = (.074, -.194, -.042, -.139, -.088, -.17, .044, -.149, -.069)
AGE_SCATTER = (-.012, .048, .015, .032, -.008, .028, .002, .023, -.008)
# Change in clearcoat at scarf joints. These extend back over the entire panel.
DULL_JOINTS = ((CROSS[0], .019, .116), (CROSS[1], .034, .121), (CROSS[2], .051, .151))
# x, y of a screw or latch, reach aft, cross-flow
TAILS = ((40.899, 8.43, .416, -.012), (43.70, 9.856, .324, .021),
         (39.79, ROWS[1], .745, .017))
# Centre, reach, angle, arc swept by hand at a service opening
WIPES = ((40.76, 8.42, .336, 2.99, .84), (43.60, 8.54, .445, 1.91, .65))
# Points on the actual shared glyphs. Units across are fifths of REG_W, units
# up are REG_H. Then tangent, length in metres, scatter count and pigment loss.
CHAFES = ((.15, .26, 0., .052, 7, .91), (1.456, .0, pi/2, .071, 11, .93),
          (2.675, .35, 0., .057, 8, .82), (3.608, .427, pi/2, .049, 9, .9))
# Forward edges of F, W, T and both S strokes. First pair gives a range
# across a horizontal stroke, third value the height in the stencil.
FRONT = ((.035,.67,1.), (.21,.54,.58), (1.194,1.32,1.), (2.06,2.19,1.),
         (2.27,2.92,1.), (3.15,3.84,1.), (3.32,3.84,.573),
         (4.16,4.84,1.), (4.32,4.84,.573))

# One 2.44 mm texel covers less than one S4 pixel. Non-colour channels are
# density, scatter width and local paint loss. Texture values only, no stored light.
MAP_ORIGIN = (34.85, 6.95)
MAP_SIZE = (10., 5.)
MAP_WIDTH = 4096
COAT = .050
DENSITY_UNIT = .80
BUFF = ((39.34,8.34,2.08,.86,.008),
        (41.98,8.98,1.91,1.28,-.034),
        (43.42,9.48,1.15,1.68,.067))
ROUGH_UNIT = 4.
INK_HEIGHT = .00032
INK_AT_SEALS = .00121
BLUE_CENTRE = .096
BLUE_WIDTH = .0126
BLUE_WHITE, BLUE_INK = .597, .258


def ease(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def bell(t):
    return np.exp(-np.minimum(t*t, 28.))


class Service:
    """Local masks baked once. Work on small windows to keep memory down."""
    def __init__(self):
        self.w = MAP_WIDTH
        self.h = int(self.w * MAP_SIZE[1] / MAP_SIZE[0])
        self.step = MAP_SIZE[0] / self.w
        self.x, self.y = (a + (np.arange(n, dtype='f')+.5)*self.step
                          for a, n in zip(MAP_ORIGIN, (self.w, self.h)))
        self.le = np.array([base.LE(float(v)) for v in self.y], dtype='f')
        self.data = np.zeros((self.h, self.w, 4), dtype='f')
        self.data[:] = (1, COAT, 0, 1)
        self.rng = random.Random(SEED)

    def patch(self, x, y, w, h):
        i, j = np.searchsorted(self.x, [x-w, x+w])
        k, l = np.searchsorted(self.y, [y-h, y+h])
        return (self.x[None, i:j]-x, self.y[k:l, None]-y,
                self.data[k:l, i:j], self.le[k:l, None])

    def pack(self):
        # Fade all the way back to the shared finish across ownership boundaries.
        # The first columns of the ogive are tightly curved. Keep their normals.
        for i in range(0, self.h, 128):
            a = self.data[i:i+128]
            y = self.y[i:i+128, None]
            edge = self.le[i:i+128, None]
            f = ease((y-ROOT)/.175) * ease((TIP-y)/.097)
            f = f * ease((STOP-self.x)/.081) * ease((self.x-edge)/.050)
            a[:,:,0] = (1. + f*(a[:,:,0]-1.))*DENSITY_UNIT
            a[:,:,1] = (COAT + f*(a[:,:,1]-COAT))*ROUGH_UNIT
        img = bpy.data.images.new(PREFIX+'Service', width=self.w, height=self.h,
                                  alpha=False, float_buffer=False, is_data=True)
        img.colorspace_settings.name = 'Non-Color'
        np.clip(self.data, 0, 1, out=self.data)
        img.pixels.foreach_set(self.data.ravel())
        img.update()
        img.pack()
        return img


def detachable_strip(s):
    """Wear at the seats of the individual interchangeable nose sections."""
    edges = (ROOT,) + SECTION_Y + (TIP,)
    for n, (a, b) in enumerate(zip(edges, edges[1:])):
        mid = (a+b)/2
        u, v, m, le = s.patch(base.LE(mid)+STRIP/2, mid, 1.4, (b-a)/2)
        d = u + base.LE(mid)+STRIP/2-le
        inside = ease((STRIP-d)/.012)
        scuff = bell((STRIP-d)/.017)
        # Two pieces were repolished separately. The older one has a cloudier
        # edge, the fresher one a brighter crown.
        width = STRIP_GLOSS[n]
        m[:,:,1] += inside * width + scuff*.051
        m[:,:,0] -= inside*(.012 + width*1.1) + scuff*.09
        for k in (a, b):
            joint = bell((v+mid-k)/.029)
            m[:,:,1] += inside * joint*.081
            m[:,:,0] -= inside * joint*.099


def bay_fasteners():
    """The first nose section comes off together with a fairing extension.
    One L-shaped run of flush heads closes the extension. The other two
    sides are already anchored into the swept strip and the long splice.
    """
    y = SECTION_Y[0]+BAY_INSET
    x = CROSS[0]-BAY_INSET
    start = base.LE(y)+STRIP+BAY_INSET
    for n in range(BAY_SPAN):
        yield start+(x-start)*n/BAY_SPAN,y
    for n in range(BAY_COUNT):
        yield x,y+n*(ROWS[0]-BAY_INSET-y)/(BAY_COUNT-1)


def skin_joins(s):
    """Lapped shoulder and old sealant at the four cross seams."""
    half = (TIP-ROOT)/2
    for x in CROSS:
        u, v, m, le = s.patch(x, ROOT+half, .26, half)
        joint = ease((x+u-le-STRIP)/.018)
        if x == CROSS[0]:
            joint *= ease((v+ROOT+half-SECTION_Y[0])/.064)
        if x == CROSS[-1]:
            joint *= ease((v+ROOT+half-LONG[1])/.08)
        f = bell(u/.014)*.19 + bell((u-.016)/.063)*.037
        m[:,:,0] -= f*joint
        m[:,:,1] += joint*(.014*bell((u-.017)/.067)+.048*bell(u/.011))
    for x, w, haze in DULL_JOINTS:
        u, v, m, le = s.patch(x, ROOT+half, .36, half)
        swing = .006*np.sin(11.*v) + .002*np.cos(47*v)
        joint = ease((x+u-le-STRIP)/.018)
        f = bell((u-.016-swing)/(w*(1.+.14*np.sin(v*13))))
        # A narrow rubbed-back margin on the older side and a longer,
        # feathered patch of retouching on the newer side.
        feather = .28+.14*np.cos(14*v+3*x)+.14*np.sin(37*v+u*6)
        f += feather*bell((u-w*1.56-swing)/(w*2.13))
        if x == CROSS[0]:
            joint *= ease((v+ROOT+half-SECTION_Y[0])/.064)
        m[:,:,1] += joint*haze*f
    # The forward bay is just a little cloudier. Match both the inboard
    # return and its extension toward the first joint of the removable strip.
    a, b = SECTION_Y[0], LONG[0]
    u, v, m, le = s.patch(CROSS[0]-1.54, (a+b)*.5, 1.62, .43)
    d = CROSS[0]-1.54+u-le-STRIP
    inside = ease(d/.02) * ease((1.54-u)/.016)
    dv = v+(b-a)*.5
    panel = inside*ease(dv/.016)*ease((b-a-dv)/.018)
    cloud = .036 + .014*np.cos(11*dv+1.2*u) + .006*np.sin(81*dv-7*u)
    m[:,:,1] += panel*cloud + inside*bell(dv/.017)*.062
    m[:,:,0] -= panel*.058 + inside*bell(dv/.014)*.16
    # The panel immediately ahead of the hinge carries an older polish.
    u, v, m, le = s.patch(CROSS[2]+.76,9.32,.82,1.66)
    aft = ease((u+.76)/.021)*ease((v+1.28)/.021)*ease((1.43-v)/.021)
    scale = ease((u+.8)/.64)*.56+.44
    spent = (.080+.021*np.sin(12*v+2*u)+.008*np.cos(31*v-3*u))
    spent += .034*bell((u-.20)/.075)
    m[:,:,1] += aft*scale*spent
    m[:,:,0] -= aft*.076
    mid = sum(LONG)/2
    u, v, m, le = s.patch(40., mid, 5., .18)
    back = ease((40+u-le-STRIP-.02)/.032)
    tape = ease((.047-np.abs(v))/.004)
    m[:,:,1] += back*.016*tape
    m[:,:,0] -= back*.051*tape
    for y in LONG:
        lip = bell((v+mid-y)/.012)
        m[:,:,1] += back*.043*lip
        m[:,:,0] -= back*.139*lip


def access_wear(s):
    for i, (x, y) in enumerate(CAPS + PLUGS):
        u, v, m, le = s.patch(x, y, .234, .234)
        r = np.hypot(u, v)
        phi = np.arctan2(v, u)
        rad = .147 if i < len(CAPS) else .110
        f = ease((rad-r)/.007)
        # Access doors with different dates of service.
        m[:,:,0] += f*AGE_DENSITY[i]
        m[:,:,1] += f*AGE_SCATTER[i]
        rubbed = (.68 + .22*np.sin(3*phi+2*i) + .14*np.sin(9*phi+i))
        seat = bell((r-rad)/.0085)
        m[:,:,1] += rubbed*(seat*.083 + .018*bell((r-rad)/.035))
        m[:,:,0] -= rubbed*(seat*.207 + .076*bell((r-rad)/.037))
        # Worn crescents where a latch is pulled. Dry polish at one side,
        # oxidised residue in the shallow shoulder. Keep the bore circular.
        a0 = (2.37,-1.78,.16,1.6,2.01,.62,2.58,-.84,-2.11)[i]
        an = np.arctan2(np.sin(phi-a0),np.cos(phi-a0))
        pull = bell(an/.79)
        offset = r-rad-.019-.0022*np.sin(13*phi+i)
        scrapes = bell(offset/.007) + .44*bell((offset-.014-.004*an)/.0027)
        scrapes *= pull*(.75+.24*np.sin(28*phi)+.17*np.cos(89*phi+i))
        m[:,:,1] -= .055*scrapes
        m[:,:,0] -= .217*scrapes


def aft_tails(s):
    for x, y, length, offset in TAILS:
        u, v, m, le = s.patch(x+length/2, y, length*.61, .090)
        t = u/length+.5
        drift = v - t*offset - .0018*np.sin(t*6.)
        onset = ease(t/.041)
        strength = onset * ease(1.-t)
        w = .005 + .022*t
        main = bell(drift/w)
        fork = bell((drift+.010-t*.011)/(.003+.007*t))
        dirt = (.22*main + .12*fork)*strength
        m[:,:,0] -= dirt*1.67
        m[:,:,1] += dirt*.28


def polish(s):
    for x, y, rad, a, sweep in WIPES:
        u, v, m, le = s.patch(x, y, rad+.12, rad+.12)
        r = np.hypot(u, v)-rad
        phi = np.arctan2(v*cos(a)-u*sin(a), u*cos(a)+v*sin(a))
        pressure = ease((sweep-np.abs(phi))/(sweep*.6))
        trace = bell(r/.058)*.31
        for i in range(WIPE_FIBRES):
            pos = s.rng.uniform(-.055, .055)
            width = s.rng.uniform(.002, .008)
            trace += bell((r-pos-.012*phi)/width) * s.rng.uniform(.09, .47)
        m[:,:,1] += pressure*trace*.101
        m[:,:,0] -= pressure*trace*.174
    # A thumb-width patch of poorly buffed varnish by the inboard foot of W.
    u, v, m, le = s.patch(REG_X+.31, REG_Y+1.51*REG_W/5, .41, .34)
    worn = bell((u+.4*v)/.175)*bell(v/.103)*(.82+.14*np.cos(95*v+22*u))
    m[:,:,1] += worn*.062
    m[:,:,0] -= worn*.053


def wash_edge(s):
    """Old residues along the edges of buffed areas. Narrow ribbons of
    altered roughness disturb the returning band without bending the normals.
    """
    # Where the cloth ran up to the seal, one pass broke short of the other.
    rng = random.Random(SEED_CLOTH+29)
    for x,y,a,b,heading in ((39.67,8.42,.25,.43,.37),
                            (40.772,8.44,.35,.41,2.64),
                            (41.59,8.43,.24,.42,2.44),
                            (42.82,9.984,.32,.48,1.38)):
        u,v,m,_ = s.patch(x,y,a+.15,b+.15)
        rad = np.hypot(u/a,v/b)
        phi = np.arctan2(v*cos(heading)-u*sin(heading),u*cos(heading)+v*sin(heading))
        streak = rad+.024*np.cos(7*phi)+.018*np.sin(12*phi)
        hazy = .24*bell((streak-.91)/.123)
        for k in range(7):
            hazy += rng.uniform(.19,.68)*bell((streak-rng.uniform(.77,1.09))/rng.uniform(.013,.055))
        smear = ease((1.38-np.abs(phi))/.73)*hazy*(.81+.24*np.cos(17*phi))
        m[:,:,1] += .041*smear
        m[:,:,0] -= .035*smear
    # At the end of two panels the shine runs right up to the joint in
    # some spots, turns to haze in others. A thin dragged edge remains.
    for x,y,scale,tilt in ((40.05,8.38,.67,-.11),(43.28,9.21,1.33,-.03)):
        u,v,m,_ = s.patch(x,y,.28,scale)
        lead = u + (.046+.009*np.sin(v*24.)+.004*np.cos(v*57.))+tilt*v
        mark = bell(lead/.011)+.49*bell((lead+.036)/.029)
        mark *= bell(v/(scale*.55))*(.68+.33*np.sin(32*v+21*u)+.14*np.cos(52*v))
        m[:,:,1] += .063*mark
        m[:,:,0] -= .065*mark


def flow_stains(s):
    """Long dried wash marks led away from fasteners and lips, in +X.

    Station, length, outwash in metres, opacity and initial half-width. A clean
    streak opens up beside the deposit. Only old residue remains in flight.
    """
    marks = (
        (39.883,8.45,.84,.009,.19,.011),
        (41.35,7.92,1.17,.021,.22,.007), (41.03,8.07,1.79,.019,.15,.009),
        (41.75,8.511,1.21,.022,.23,.013), (41.82,8.481,.87,.008,.13,.007),
        (41.68,8.373,.64,-.006,.17,.006),
        (40.05,8.914,1.94,.009,.097,.008),
        (41.77,9.899,1.50,.017,.20,.008), (41.81,9.924,1.14,.018,.18,.012),
        (41.78,10.06,.74,-.009,.12,.006),
        (42.67,10.78,1.01,-.013,.19,.011))
    rng = random.Random(SEED_CLOTH+41)
    for x,y,length,off,weight,w in marks:
        u,v,m,le = s.patch(x+length*.5,y,length*.51,.136)
        t = u/length+.5
        path = v-t*off-.0021*np.sin(t*8.+rng.uniform(-1.,1.))*t
        speed = ease(t/.061) * ease((1.-t)/.81)
        wid = w*(.76+3.3*t)
        fade = .82+.12*np.sin(u*24+path*54)+.06*np.cos(u*66+path*147)
        stain = bell(path/wid)*.65 + .45*bell((path+.002)/(.43*wid))
        draw = bell((path-wid*1.08)/(.53*wid))
        wash = weight*speed*fade
        m[:,:,0] -= wash*(1.31*stain-.38*draw)
        m[:,:,1] += wash*(.236*stain-.12*draw)
        m[:,:,2] += wash*.53*stain


def scuffs(s):
    """Scattered dry heel scuffs on the approach to the fastenings.

    Thin arcs cut across one another instead of repeating a boot sole.
    Lateral pressure feathers out before either end of the heel stroke.
    """
    rng = random.Random(SEED_CLOTH+8)
    for x,y,a,size in ((41.32,7.613,-.34,.81), (41.03,8.865,.92,1.),
                       (43.088,9.552,-.52,.76), (43.98,8.21,.67,.64)):
        u,v,m,_ = s.patch(x,y,.43,.43)
        p,q = (u*cos(a)+v*sin(a))/size, (v*cos(a)-u*sin(a))/size
        f = bell(p/.138)*bell((q-p*.33)/.086)
        press = f*.27
        for j in range(19):
            cx,cy = rng.uniform(-.109,.122), rng.gauss(.0,.041)
            slip = q-cy-p*rng.uniform(-.34,.03) + (p-cx)**2*.68
            shape = bell((p-cx)/rng.uniform(.041,.095))*bell(slip/rng.uniform(.0024,.012))
            press += rng.uniform(.082,.52)*shape
        trail = np.clip(press,0,.98)*(.54 if x>43 else .84)
        m[:,:,1] += trail*.094
        m[:,:,0] -= trail*.139


def service_indices(s):
    """Dull, worn panel indices and small lock marks in the enamel.

    Two digits are the station index from the shared inspection row. These
    are reconstructed locating marks, read from aft. No separate decal planes.
    """
    digits = {
        '0': (((.46,0),(.17,0),(.02,.14),(.02,.86),(.17,1),(.49,1),(.63,.86),(.63,.14),(.54,.05)),),
        '1': (((.08,.77),(.33,1),(.33,0)),((.06,0),(.59,0))),
        '2': (((.03,.76),(.03,.88),(.15,1),(.52,1),(.63,.87),(.63,.62),
               (.04,.16),(.04,0),(.64,0)),),
        '3': (((.01,.93),(.12,1),(.54,1),(.62,.9),(.62,.65),(.42,.53),(.24,.53)),
              ((.43,.53),(.64,.40),(.64,.13),(.51,0),(.13,0),(.02,.12))),
        '4': (((.46,0),(.46,1),(.0,.37),(.0,.29),(.68,.29)),),
    }
    def apply(x,y,a,size,paths,width,opacity):
        u,v,m,_ = s.patch(x,y,.108,.108)
        p = (v*cos(a)-u*sin(a))/size
        q = (-u*cos(a)-v*sin(a))/size
        mask = np.zeros(m.shape[:2],dtype='f')
        for line in paths:
            for (ax,ay),(bx,by) in zip(line,line[1:]):
                px,py = bx-ax,by-ay
                t = np.clip(((p-ax)*px+(q-ay)*py)/(px*px+py*py),0,1)
                r = np.hypot(p-ax-px*t,q-ay-py*t)*size
                mask = np.maximum(mask,ease(.5+(width*.5-r)/.0026))
        fade = .91+.16*np.sin(337*u+113*v)-.084*np.cos(720*v-135*u)
        d = np.minimum(.97,mask*opacity*fade)
        m[:,:,0] *= 1.-d
        m[:,:,1] += .113*d
    # Keyed doors and two neighbouring smaller blanks. Mixed dates of service.
    for x,y,a,size,age in ((40.775,8.43,.012,.032,.85),
                           (43.70,8.43,-.029,.033,.89),
                           (43.70,9.98,.016,.031,.53),
                           (39.80,8.43,-.022,.029,.58),
                           (42.725,9.98,.009,.029,.75)):
        j = round((x-20.3)/.975)
        mark = []
        for k,ch in enumerate(str(j)):
            for line in digits[ch]:
                mark.append([(p+k*.934-.794,q-.48) for p,q in line])
        radius = .217 if j%3==0 else .167
        apply(x+radius,y-.016,a,size,mark,.0056,age)
    arrow = [((-.53,-.24),(-.26,.09),(.23,.11),(.51,-.16)),
             ((.5,.096),(.51,-.16),(.24,-.215))]
    flag = [((-.47,0),(.46,0)),((-.47,.26),(.46,.26))]
    for j,(x,y) in enumerate(CAPS):
        apply(x-.057,y,(-.21,.03,.09)[j],.063,arrow,.0064,(.92,.74,.80)[j])
    for which,a,age in ((1,.81,.82),(2,1.65,.38),(4,.59,.67)):
        x,y = PLUGS[which]
        apply(x+.106*cos(a),y+.106*sin(a),a-pi/2,.051,flag,.0067,age)


def hand_buff(s):
    """An old polish on the work area, with locally renewed varnish.

    Use the CC0 opacity of ambientCG SurfaceImperfections003 for small drag
    marks only. Three differently cut, slightly skewed passes run aft. Clip each
    to a work area. Bake into the two scalar channels, sparing both the normals
    and the original shapes. No library image is needed after build().
    """
    import assets
    source = bpy.data.images.load(assets.path('acg_surfaceimperfections003', 'opacity'),
                                  check_existing=False)
    source.name = PREFIX+'Cloth'
    try:
        source.colorspace_settings.name = 'Non-Color'
        w, h = source.size
        pixels = np.empty((h,w,4), dtype='f')
        source.pixels.foreach_get(pixels.ravel())
        marks = pixels[:,:,0].copy()
        del pixels
    finally:
        bpy.data.images.remove(source)
    rng = random.Random(SEED_CLOTH)
    for x,y,r,b,tilt in BUFF:
        u,v,m,le = s.patch(x,y,r,b)
        p, q = rng.uniform(.12,.86), rng.uniform(.17,.89)
        # No repeat inside any pass. Patch cuts are feathered before the edge.
        off = (.5+v*(.485/b)+.013*np.sin(9*u)+tilt*u)
        wide = .5+u*(.47/r)+.033*np.sin(6*v+p)+tilt*v
        ix = ((off+p)*w).astype(np.int32)%w
        iy = ((wide+q)*h).astype(np.int32)%h
        drag = marks[iy,ix]
        fuzz = ease((1.-(v/b)**2-(u/r)**2)*1.7)
        wear = np.clip((drag-.181)*6.5,-.64,1.46)*fuzz
        m[:,:,0] -= wear*(.086 if x>CROSS[2] else .127) + fuzz*.032
        m[:,:,1] += wear*(.024 if x>CROSS[2] else .042)
        # Long passes leave a clearer centre and faint ridges of compound
        # in the photographed wipe. The older panel aft of the seam and
        # the rougher sealant take less polish.
        polish = ease((.123-m[:,:,1])/.051)*(.21 if x>CROSS[2] else 1.)
        m[:,:,1] += polish*(.048*np.maximum(wear,0.)-.013*fuzz)
        # A hard rub opens up isolated translucent patches in the black.
        m[:,:,2] += .12*ease((wear-.05)/.84)


def stencil_edges(s):
    """A trace left by the masking tape. Derive the perimeter from WingReg
    itself, including the shared W mitres. No font, auxiliary decal or UV seam.
    """
    mesh = bpy.data.objects[SIDE+'WingReg'].data
    x = REG_X
    y = REG_Y + REG_W*.5
    u,v,m,le = s.patch(x,y,REG_H/2+.04,REG_W/2+.04)
    xx = u[0] + x
    yy = v[:,0] + y
    coverage = np.zeros(m.shape[:2],dtype=bool)
    # Convex quads and triangles, each small enough to process inside its bbox.
    for poly in mesh.polygons:
        points = [mesh.vertices[j].co.xy for j in poly.vertices]
        px,py = zip(*points)
        i,j = np.searchsorted(xx, (min(px),max(px)))
        k,l = np.searchsorted(yy, (min(py),max(py)))
        a,b = xx[None,i:j], yy[k:l,None]
        inside = True
        for p,q in zip(points,points[1:]+points[:1]):
            inside = inside & ((q.x-p.x)*(b-p.y) >= (q.y-p.y)*(a-p.x)-1e-8)
        coverage[k:l,i:j] |= inside
    def edge(n):
        return ((coverage ^ np.roll(coverage,n,0)) |
                (coverage ^ np.roll(coverage,-n,0)) |
                (coverage ^ np.roll(coverage,n,1)) |
                (coverage ^ np.roll(coverage,-n,1)))
    rng = np.random.default_rng(SEED_EDGE)
    grain = rng.random(coverage.shape,dtype='f')
    scuffed = edge(1)+.38*edge(2)
    # Tiny islands where masking tape tugged up pigment.
    # Edge paint follows the bite of a masking knife, roughly 1–3 mm.
    bite = (grain+np.roll(grain,1,0)+np.roll(grain,1,1))/3
    loss = scuffed*(.037+.49*grain**5+.66*ease((bite-.62)/.26))
    m[:,:,2] += loss
    m[:,:,1] += scuffed*(grain-.30)*.041
    m[:,:,0] -= loss*.42
    # A little pigment has thinned in the same areas rubbed on the white.
    # Leave the cleanest passages at their original density.
    worn = ease((.97-m[:,:,0])/.15)
    m[:,:,2] += coverage * worn * (.027+.018*grain)
    # Rounded tape at the six convex bends on each S. Keep both square
    # open ends, all inside corners, stroke widths and character boxes.
    for start in (3.12,4.13):
        for l,h,dx,dy,r in ((0,1,1,1,.027),(.75,1,1,-1,.024),
                            (0,.427,-1,1,.022),(.75,.573,1,-1,.026),
                            (0,0,-1,1,.026),(.75,0,-1,-1,.029)):
            x = REG_X+(.5-h)*REG_H
            y = REG_Y+(start+l)*REG_W/5
            u,v,m,_ = s.patch(x,y,r+.006,r+.006)
            d = np.hypot(np.maximum(r-u*dx,0),np.maximum(r-v*dy,0))
            m[:,:,2] += ease((d-r+.0015)/.003)
    # A thin coat on one pass, a second touch-up over the same corner.
    # Small variations in opacity read as older lacquer through the black.
    for l,h,w,d,tilt,loss in ((.34,.54,.183,.102,.22,.26),
                              (3.54,.494,.135,.203,-.45,.255),
                              (4.73,.245,.12,.146,.16,.195)):
        x = REG_X+(.5-h)*REG_H
        y = REG_Y+l*REG_W/5
        u,v,m,_ = s.patch(x,y,d*2,w*2)
        area = bell((u-tilt*v)/d)*bell(v/w)
        m[:,:,2] += loss*area*(.83+.17*np.sin(u*61-v*36))
    # Tape over removable blanks and the raised shoulders around them.
    # A small scuffed margin survives outside the tape.
    for i, radius in ((3,.129),(4,.125),(5,.131)):
        x,y = PLUGS[i]
        u,v,m,_ = s.patch(x,y,.165,.165)
        phase = np.arctan2(v,u)
        rubbed = .53 + .28*np.cos(194*u-82*v) + .19*np.sin(385*v)
        mask = radius + .0023*np.cos(7*phase+i)
        distance = np.hypot(u,v) - mask - .0028*rubbed
        m[:,:,2] += ease((.002-distance)/.004)
        m[:,:,2] += bell(distance/.010)*(.10+.24*rubbed)
        m[:,:,1] += bell(distance/.008)*.017
    # Let the two faint scores pass through the hyphen as hairlines.
    # At the outboard S the seal runs up to the swept strip before it ends.
    for y in (*LONG,10.75):
        u,v,m,le = s.patch(REG_X,y,REG_H*.5+.03,.025)
        score = ease((.0033-np.abs(v))/.0026) * ease((REG_X+u-le-STRIP)/.012)
        m[:,:,2] += score + bell((v-.003)/.0036)*.074
    u,v,m,le = s.patch(REG_X,10.75,.45,.08)
    for y in (10.72,10.78):
        for x in splice_stations(y):
            if abs(x-REG_X) < .44:
                d = np.hypot(u+REG_X-x,v+10.75-y)
                m[:,:,2] += .44*bell((d-.006)/.0025)+.114*bell(d/.013)
    # The outer corner grazes the aft seat of the removable nose strip.
    u,v,m,le = s.patch(REG_X,10.65,.44,.193)
    m[:,:,2] += ease((.006-np.abs(REG_X+u-le-STRIP))/.004)


def service_marks(s):
    """A few rubs where a driver slipped or a head was touched up.
    Confine the dark part to the crown, and let the polish run a little wider.
    """
    rng = random.Random(SEED_DRIVER)
    for i, (x, y) in enumerate(CAPS):
        for j in range(SCREWS):
            a = j*tau/SCREWS
            dx, dy = base.COVER_BOLT_R*cos(a), base.COVER_BOLT_R*sin(a)
            u, v, m, le = s.patch(x+dx, y+dy, .060, .060)
            d = np.hypot(u,v)
            q = rng.uniform(0.,tau)
            rub = bell((d-rng.uniform(.016,.026))/.004) * ease(.3+(u*cos(q)+v*sin(q))/.023)
            dimple = bell(d/.016)*rng.uniform(.25,.63)
            m[:,:,0] -= dimple*.25 + rub*.081
            m[:,:,1] += dimple*.078 + rub*.048
    # Flush screws draw the lacquer into a shallow hollow. Near a few,
    # spent compound remains in a narrow crescent where the driver slipped.
    local = random.Random(SEED_DRIVER+7)
    for j, (x,y) in enumerate(PLUGS):
        for i in range(PLUG_BOLTS):
            a = tau*i/PLUG_BOLTS + PLUG_ANGLE[j]
            u,v,m,_ = s.patch(x+.085*cos(a),y+.085*sin(a),.038,.038)
            d = np.hypot(u,v)
            q = a + local.uniform(-1.1,1.1)
            pull = ease(.45+(u*cos(q)+v*sin(q))/.021)
            milled = bell(d/local.uniform(.009,.017))*local.uniform(.08,.32)
            scuff = bell((d-.015)/.0036)*pull*local.uniform(.0,.43)
            m[:,:,0] -= milled + scuff*.54
            m[:,:,1] += milled*.21 - scuff*.17
    for x,y in bay_fasteners():
        u,v,m,le = s.patch(x,y,.065,.065)
        d = np.hypot(u,v)
        side = u*cos(y*11)+v*sin(y*11)
        burnish = bell((d-.015)/.013) * ease(.4+side/.021)
        m[:,:,0] -= bell(d/.014)*.23
        m[:,:,1] += bell(d/.016)*.040 - burnish*.023
    for y in ROWS:
        for x in splice_stations(y):
            u,v,m,le = s.patch(x,y,.060,.060)
            d = np.hypot(u,v)
            pressure = rng.uniform(.12,.42)
            polished = rng.random() < .16
            shade = (-.23 if polished else pressure)*bell(d/(.024 if polished else .012))
            m[:,:,0] -= shade*.55
            m[:,:,1] += shade*.075


def pigment_loss(s):
    """Four local rubs plus small isolated chips on the windward edges."""
    rng = random.Random(SEED_EDGE+10)

    def pit(p,q,cell,radius,strength):
        oval = np.hypot(p/(1.32*radius),q/radius)
        fracture = .12*np.sin(900*p+231*q)+.17*np.cos(641*q-425*p)
        scar = ease((1.34-oval+fracture)/.7)
        cell[:,:,2] += scar*strength
        cell[:,:,1] += scar*.021
    for i,(l,h,a,length,count,fraction) in enumerate(CHAFES):
        x = REG_X + REG_H*(.5-h)
        y = REG_Y + REG_W*l/5
        u,v,m,_ = s.patch(x,y,.122,.122)
        p = u*cos(a)+v*sin(a)
        q = (v*cos(a)-u*sin(a)) * (-1 if i in (1,3) else 1)
        # In the stroke tangent frame q runs out of the paint. A drag along
        # F catches its edge, the shorter diagonal scuff on T grazes inward.
        slope = (.14, -.48, .65, -.21)[i]
        drag = q - p*slope
        base_pass = bell(p/(length*.71))*bell((drag+.006)/.014)
        rub = base_pass * (.16+.07*np.cos(440*drag)+.04*np.sin(119*p))
        for k in range(3):
            tip = p + (.019, .009, .001)[k]
            track = drag + (.004, .011, .018)[k] + tip*(k-1)*.059
            rub += (.32,.24,.15)[k]*bell(track/.0026)*bell(tip/(length*.54))
        m[:,:,2] += rub
        m[:,:,1] += .054*rub
        m[:,:,0] -= .11*rub
        for j in range(count):
            t = rng.uniform(-length/2,length/2)
            along = rng.uniform(-.009,.005)
            size = (.0083,.0049,.0038,.0067)[i] if not j else rng.uniform(.0018,.0055)
            pit((p-t)*(.82 if i==0 else 1.14),q-along-(p-t)*slope,m,size,
                rng.uniform(.64,1.38)*fraction)
    for idx in range(39):
        a,b,h = FRONT[idx%len(FRONT)]
        y = REG_Y+REG_W*rng.uniform(a,b)/5
        x = REG_X+REG_H*(.5-h)+rng.uniform(.0002,.005)
        u,v,m,_ = s.patch(x,y,.026,.026)
        pit(u,v,m,rng.uniform(.0017,.0075),rng.uniform(.49,1.05))


class Finish(shared._Graph):
    """Extend only the private copies. Preserve the underlying RR58 finish."""
    def node(self, kind, col, label=None):
        n = super().node(kind, col, label)
        if kind in ('MapRange', 'NewGeometry', 'TexImage'):
            self.heights[col] -= 175
        return n

    def __init__(self, material, img):
        self.mat = material
        self.tree = material.node_tree
        self.heights = {}
        self.p = next(n for n in self.tree.nodes if n.type == 'BSDF_PRINCIPLED')
        self.end = next(n for n in self.tree.nodes if n.type == 'OUTPUT_MATERIAL')
        for n in self.tree.nodes:
            n.location.x += 2200
            n.location.y += 840
        self.p.location = (2360, 1120)
        self.end.location = (3190, 530)
        self.co = self.node('TexCoord', -4).outputs['Object']
        uv = self.vec('SUBTRACT', self.co, (*MAP_ORIGIN, 0.), -3)
        uv = self.vec('MULTIPLY', uv, (1./MAP_SIZE[0], 1./MAP_SIZE[1], 0.), -2)
        tex = self.node('TexImage', -1, 'Maintenance')
        tex.image = img
        tex.extension = 'EXTEND'
        channels = self.node('SeparateXYZ', 0)
        self.bind(channels, [(0, self.bind(tex, [(0,uv)]))])
        self.density = self.math('DIVIDE', channels.outputs[0], DENSITY_UNIT, 1)
        self.coat = self.math('DIVIDE', channels.outputs[1], ROUGH_UNIT, 1)
        self.density.node.label = 'Variation from fresh enamel'
        self.coat.node.label = 'Clearcoat after service'
        self.chip = channels.outputs[2]
        self.flow = self.vec('MULTIPLY', self.co, (.40, 2.4, 1.), -2)
        self.air = self.noise(self.flow, 3.1, -1, 'Flow lines')
        self.grain = self.noise(self.co, 54., -1, 'Enamel')
        self.pos = self.node('SeparateXYZ', -1)
        self.bind(self.pos, [(0, self.co)])

    def noise(self, pos, scale, col, name):
        n = self.node('TexNoise', col, name)
        return self.bind(n, [(0,pos),('Scale',scale),('Detail',3.),('Roughness',.57)])

    def remap(self, a, lo, hi, start, end, col, smooth=False):
        n = self.node('MapRange', col)
        if smooth:
            n.interpolation_type = 'SMOOTHSTEP'
        return self.bind(n, [(0,a),(1,lo),(2,hi),(3,start),(4,end)])

    def channel(self, socket, value):
        self.bind(self.p, [(socket,value)])

    def envelope(self):
        x, y = self.pos.outputs[:2]
        v = self.remap(y, ROOT, ROOT+.64, 0., 1., 0, True)
        w = self.remap(y, TIP-.17, TIP, 1., 0., 0, True)
        u = self.remap(x, STOP-.13, STOP, 1., 0., 0, True)
        return self.math('MULTIPLY', self.math('MULTIPLY', v,w,1), u, 2)

    def white(self):
        weight = self.envelope()
        broad = self.remap(self.air, .22, .79, -.108,.055,1)
        fine = self.remap(self.grain,.23,.76,-.069,.052,1)
        tint = self.math('ADD', broad, fine, 2)
        density = self.math('ADD', self.density, self.math('MULTIPLY', weight,tint,3), 4)
        albedo = self.vec('SCALE', self.mat.diffuse_color[:3], density, 5)
        # Older varnish is just perceptibly warmer, fresh lacquer a little cooler.
        age = self.remap(self.density,.765,1.066,-.235,.066,3)
        shift = self.vec('SCALE',(-.117,-.028,.245),age,4)
        self.channel('Base Color', self.vec('ADD',albedo,shift,6))
        self.varnish(weight, fine)
        self.raking_blue(weight,BLUE_WHITE)

    def varnish(self, weight, fine):
        # The last clear pass spans both colours. At the side window a ray
        # grazing the S strokes sees essentially the same film as on white.
        rough = self.remap(self.air,.25,.75,-.019,.037,1)
        rough = self.math('ADD', rough,self.math('MULTIPLY',fine,.29,2), 3)
        coat = self.math('ADD', self.coat,self.math('MULTIPLY',weight,rough,4),5)
        self.channel('Coat Roughness', self.math('MAXIMUM',coat,.027,6))
        # Surface haze scatters some of the sharp coat lobe, strongest where
        # fresh sealant sits above the older lacquer between two panels.
        haze = self.remap(self.coat,.067,.211,.56,.304,6,True)
        haze.node.label = 'Scattering over seams'
        self.channel('Coat Weight', haze)

    def black(self):
        # Variation between passes across the original stencil.
        y = self.pos.outputs[1]
        a = self.remap(y, REG_Y+.46, REG_Y+.92, 1.24,.86,0,True)
        b = self.remap(y, REG_Y+2.33, REG_Y+2.65, 0.,.47,0,True)
        density = self.math('ADD', a, b, 1)
        grain = self.remap(self.grain,.26,.78,-.28,.31,1)
        value = self.math('ADD',density,grain,2)
        body = self.vec('SCALE',self.mat.diffuse_color[:3],value,3)
        enamel = base.skin_material('INK').diffuse_color[:]
        # The more opaque passes remain dark under the glaze. A trace of
        # oxidised binder around the rubs lifts the adjacent tone.
        bloom = self.remap(self.air,.255,.785,.103,.0,2,True)
        thin = self.math('ADD', self.chip, bloom, 3)
        pigment = self.bind(self.node('MixRGB',4,'Chafed edge'),[(0,thin),(1,body),(2,enamel)])
        self.channel('Base Color',pigment)
        self.channel('Roughness',self.remap(self.air,.24,.75,.254,.389,1))
        self.varnish(self.envelope(), self.remap(self.grain,.23,.76,-.069,.052,1))
        # Chalking and edge wear broaden the blue return over the older
        # strokes. At grazing incidence there is no secondary lobe.
        chalk = self.remap(thin,.016,.31,.898,1.37,4,True)
        self.raking_blue(chalk,BLUE_INK)
        self.flush_underside()

    def flush_underside(self):
        # A ray leaving the wing at a grazing angle must see the sky all
        # the way up to the edge of the ink. The tiny lift over proud screws
        # otherwise occludes a pixel of reflected AIR under the hyphen.
        facing = self.node('NewGeometry',11).outputs['Backfacing']
        gaps = self.remap(self.chip,.51,.81,0.,1.,9,True)
        visible = self.math('MAXIMUM',facing,gaps,10)
        clear = self.node('BsdfTransparent',11,'Seal gaps and worn edges')
        face = self.end.inputs[0].links[0].from_socket
        mix = self.node('MixShader',12,'Single-sided paint')
        paint = self.bind(mix,[(0,visible),(1,face),(2,clear.outputs[0])])
        self.end.location.x += 320
        self.bind(self.end,[(0,paint)])

    def raking_blue(self, field, amount):
        # A broad cool secondary gloss lobe in the hand-buffed lacquer. Its
        # response depends on the normal relative to the *fixed* starboard sky.
        # The real roll moves the return. At grazing incidence the native clear
        # coat alone catches the southern band. Both closures reflect actual AIR.
        geo = self.node('NewGeometry',-1)
        normal = geo.outputs['Normal']
        side = tuple(base.world((0,1,0)))
        pitch = self.vec('DOT_PRODUCT',normal,side,0)
        eye = self.vec('DOT_PRODUCT',normal,geo.outputs['Incoming'],0)
        front = self.remap(eye,.19,.36,0.,1.,1,True)
        front.node.label = 'Fade at grazing angles'
        # Flow-aligned buffing also responds to the orientation of the whole
        # panel. Its direction turns with the jet. This widens the travel over
        # the W without altering the camber normals or keying a colour.
        up = self.node('VectorTransform',-1,'Panel direction')
        up.vector_type = 'NORMAL'
        up.convert_from = 'OBJECT'
        up.convert_to = 'WORLD'
        vertical = self.bind(up,[(0,(0,0,1))])
        bank = self.vec('DOT_PRODUCT',vertical,side,0)
        incidence = self.math('ADD',pitch,bank,1)
        distance = self.math('SUBTRACT',incidence,BLUE_CENTRE,2)
        roll = self.math('ABSOLUTE',distance,0.,2)
        buff = self.remap(roll,0.,BLUE_WIDTH,amount,0.,3,True)
        buff.node.label = 'Raking blue'
        cloud = self.remap(roll,.0,.043,amount*.362,amount*.042,3,True)
        sheen = self.math('ADD',buff,cloud,4)
        scatter = self.remap(self.coat,.035,.144,1.045,.35,3,True)
        flow = self.remap(self.air,.235,.745,.74,1.26,3)
        variance = self.math('MULTIPLY',scatter,flow,4)
        spread = self.math('MULTIPLY',variance,sheen,5)
        strength = self.math('MULTIPLY',front,spread,6)
        x = self.pos.outputs[0]
        run_in = self.remap(x,37.85,41.1,.17,1.,5,True)
        run_out = self.remap(x,43.4,44.62,1.,.22,5,True)
        sweep = self.math('MULTIPLY',run_in,run_out,6)
        polished = self.math('MULTIPLY',sweep,field,7)
        strength = self.math('MULTIPLY',strength,polished,8)
        pearl = self.vec('SCALE',(.85,.962,1.),strength,9)
        g = self.node('BsdfAnisotropic',10,'Sky in polish')
        glint = self.bind(g,[('Color',pearl),('Roughness',.112)])
        add = self.node('AddShader',11)
        self.bind(self.end,[(0,self.bind(add,[(0,self.p.outputs[0]),(1,glint)]))])


def stencil_height(x,y):
    """Almost flush except at stencil intersections with the shared marks.

    A cell at the edge of the paint is at most 45 mm across. Keep full height
    in the neighbouring cells as well, and use a soft falloff from there.
    """
    by_seam = min(abs(y-v) for v in (*LONG, *ROWS, 10.72, 10.75, 10.78))
    by_cap = min(abs(sqrt((x-u)**2+(y-v)**2)-.107) for u,v in PLUGS)
    t = min(1.,max(0.,(min(by_seam,by_cap)-.055)/.074))
    return INK_AT_SEALS + (INK_HEIGHT-INK_AT_SEALS)*t*t*(3.-2.*t)


def registration():
    """Preserve original outline and squareness. Match interpolated camber on ink."""
    reg = bpy.data.objects[SIDE+'WingReg']
    mesh = reg.data
    norms = []
    eps = .0005
    for vertex in mesh.vertices:
        x, y, _ = vertex.co
        z = base.Z(x,y)
        vertex.co.z = z + stencil_height(x,y)
        normal = Vector((base.Z(x-eps,y)-base.Z(x+eps,y),
                         base.Z(x,y-eps)-base.Z(x,y+eps), 2.*eps))
        norms.append(normal.normalized())
    mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
    mesh.update()
    mesh.normals_split_custom_set_from_vertices(norms)
    ink = mesh.materials[0].copy()
    ink.name = PREFIX+'Stencil'
    mesh.materials[0] = ink
    return ink


# Shallow hardware. Indices into a shared small rack of materials, with a few
# exposed corners against generally enamelled fastenings.
GLAZE, BRUSH, POLISH, SLATE, MASTIC, NICKEL, SLOT, OLD, LACQUER, LAPPED, REDOX, PRIMER = range(12)


def hardware_finishes():
    def stock(tag, key, color, roughness, metal, clear):
        mat = shared.finish(key, PREFIX+tag)
        p = mat.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = mat.diffuse_color = shared._linear(color)
        p.inputs['Metallic'].default_value = metal
        p.inputs['Coat Weight'].default_value = clear
        p.inputs['Coat Roughness'].default_value = max(.075,roughness*.51)
        socket = p.inputs['Roughness']
        if socket.is_linked:
            n = socket.links[0].from_node
            n.inputs['To Min'].default_value = max(.032,roughness-.083)
            n.inputs['To Max'].default_value = roughness+min(.083,roughness*.46)
        else:
            socket.default_value = roughness
        return mat
    return [
        stock('Fairing','white','#D7D7D0',.259,.116,.36),
        stock('Satin','alloy','#BBC1C3',.295,.69,.09),
        stock('Bright','alloy','#C7CDCF',.077,.89,.11),
        stock('BlueSteel','steel','#818791',.37,.72,.07),
        stock('Seal','gasket','#757577',.53,.18,0.),
        stock('Washer','alloy','#B5AD9E',.24,.73,.06),
        stock('Recess','well','#37363B',.44,.26,0.),
        stock('Retouch','white','#BEBDB2',.351,.12,.18),
        base.skin_material('INK'),
        stock('Turned','alloy','#D7D9D7',.044,.95,.015),
        stock('Torque','red',shared.TEST_RED,.351,.05,.19),
        stock('Primer','gasket','#D5AE45',.392,.13,.04),
    ]


class Metal:
    """One small batch per fitting type. Profile heights are above camber."""
    def __init__(self, name, coll, materials):
        self.name = PREFIX + name
        self.coll, self.materials = coll, materials
        self.v, self.f, self.index, self.smooth = [], [], [], []

    def point(self, x, y, dz):
        self.v.append((x, y, base.Z(x, y)+dz))

    def face(self, points, material, smooth=True):
        self.f.append(points)
        self.index.append(material)
        self.smooth.append(smooth)

    def roll(self, x, y, profile, finish, n=RIM_STEPS, sectors=(), height=None):
        """Radii increase outwards. Use a different polish in partial sectors."""
        start = len(self.v)
        for j, (r,dz) in enumerate(profile):
            for i in range(n):
                a = i*tau/n
                self.point(x+r*cos(a), y+r*sin(a), dz if height is None else dz*height(a))
                if j:
                    mat = finish[j-1]
                    for lo, hi, band, which in sectors:
                        if band==j-1 and lo < a < hi:
                            mat = which
                    k = start+(j-1)*n
                    u, v = k+i, k+(i+1)%n
                    self.face((u,u+n,v+n,v),mat)

    def disc(self, x, y, r, dz, mat, n=HEAD_STEPS):
        k = len(self.v)
        for i in range(n):
            a = tau*i/n
            self.point(x+r*cos(a), y+r*sin(a), dz)
        self.face(tuple(range(k,k+n)),mat,False)

    def slot(self, x, y, length, angle, dz):
        k = len(self.v)
        c, s = cos(angle),sin(angle)
        for a, b in ((-.5,-.10),(.5,-.10),(.5,.10),(-.5,.10)):
            self.point(x+length*(a*c-b*s),y+length*(a*s+b*c),dz)
        self.face((k,k+1,k+2,k+3), SLOT,False)

    def rail(self, coords, profile, tags):
        """Increasing station follows +y. Cross section is in +x, dz."""
        n = len(profile)
        for j, (x,y) in enumerate(coords):
            k = len(self.v)
            for off,h in profile:
                self.point(x+off,y,h)
            if j:
                for i, mat in enumerate(tags):
                    a = k+i
                    self.face((a-n,a-n+1,a+1,a),mat)

    def publish(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v, [], self.f)
        for mat in self.materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', self.index)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        self.coll.objects.link(ob)
        ob.parent = base.jet()
        return ob


def cover_face(b, x, y, index):
    """Fit a slightly sprung disc between the key and the outside seal.

    The real fasteners and key on the Skin batch sit .9 to 1.5 mm high.
    Press the lacquer back under each head, leaving both slots and seats.
    """
    key, high, seat = CAP_SECTIONS[index]
    n = RIM_STEPS
    for j,r in enumerate(CAP_RADII):
        t = (r-CAP_RADII[0])/(.124-CAP_RADII[0])
        z = key+(seat-key)*t + (high-(key+seat)*.5)*sin(pi*t)
        start = len(b.v)
        for k in range(n):
            angle = tau*k/n
            pinch = (.5+.5*cos(SCREWS*angle))**3
            press = max(0.,1.-((r-.124)/.021)**2)**2
            offset = .000049*sin(3*angle+.91*index)*sin(pi*t)
            offset -= .000107*pinch*press
            b.point(x+r*cos(angle),y+r*sin(angle),z+offset)
            if j:
                a, c = start+k, start+(k+1)%n
                b.face((a-n,a,c,c-n), LACQUER)
    return z


def lock_collars(b,x,y,i):
    """Machined collar around each shared slotted centre.

    Leave the centre and driver slot exposed. A lip of primer and interrupted
    torque paint at two shoulders show where the tool has passed.
    """
    r = (.0174,.01795,.01718)[i]
    worn = (2.17, 2.48, 1.71)[i]
    lip = (.00162,.00143,.00168)[i]
    def wear(a):
        return (.964+.018*cos(a*9-i)+.012*sin(a*4)+.045*cos(a-worn))
    b.roll(x,y, ((.01481,.00091),(.01522,lip-.00011),(.01578,lip+.00004),
                 (r,lip),(.0205,.00085),(.02102,.00042)),
           [SLATE,NICKEL if i==1 else BRUSH,POLISH,BRUSH,OLD],72,height=wear,
           sectors=((worn-.43,worn+.37,3,POLISH),(.12,1.44,2,SLATE)))
    # Retain the outer crescents of the original witness daub on the
    # shoulder. A few hard-edged islands of primer follow. All dimensions
    # are physical. Avoid the shadow and unused underside of the wing.
    if i==1:
        return
    theta = (.03,0.,-1.22)[i]
    for u0,u1,width,mat in ((.021,.033,.0067,REDOX),(.034,.039,.0049,REDOX),
                            (.022,.026,.0017,PRIMER)):
        direction = theta+(.23 if mat==PRIMER else 0.)
        c,t = cos(direction),sin(direction)
        st = len(b.v)
        for j in range(9):
            h = j/8
            wid = width*(.46+.071*sin(j*3.85+i)+.091*cos(2.38*j))
            for side in (-1,1):
                u = u0+h*(u1-u0)+.00061*sin(1.7*j+side)
                v = wid*side +.0004*cos(3*j+i)
                if mat==PRIMER:
                    v += .0028
                dx,dy = u*c-v*t,u*t+v*c
                # Follow the crown, within 0.1 mm of the local lacquer.
                key,high,seat = CAP_SECTIONS[i]
                q = (sqrt(dx*dx+dy*dy)-CAP_RADII[0])/(.124-CAP_RADII[0])
                z = key+(seat-key)*q+(high-(key+seat)*.5)*sin(pi*q)
                z += .000049*sin(3*direction+.91*i)*sin(pi*q)
                b.point(x+dx,y+dy,z+.000087)
            if j:
                a = st+2*j
                b.face((a-2,a,a+1,a-1),mat)


def access_surrounds(coll, materials):
    """Roll back either side of the three shared 294 mm cover seals.
    The shared eight slotted screws and central keys remain exposed.
    """
    b = Metal('ServiceLips', coll, materials)
    for i, (x,y) in enumerate(CAPS):
        z = cover_face(b,x,y,i)
        def edge(a):
            ridge = min(1.,1.45*max(0.,cos(a-LIP_PHASE[i]))**4)
            return (.48+.52*ridge)*(1.+.009*sin(7*a+i)+.004*cos(11*a+i))
        arcs = (((.33,1.91,1,POLISH),(3.19,4.84,2,NICKEL)),
                ((.88,2.57,1,POLISH),(3.87,4.25,1,OLD)),())[i]
        b.roll(x,y, ((.135,z-.00010),(.137,z+.00004),(.1409,z+.00004),
                     (.1417,z),(.1423,.0003)),
               [GLAZE,LACQUER,BRUSH,SLATE], sectors=arcs)
        # Crown of the seat, shoulder, short turned bevel and eased edge.
        # Bright metal survives only in sections of two abraded edges.
        rake = CAP_RAKE[i]
        width = (.00782,.00594,.00478)[i]
        shoulder = .14843+width
        peak = .00023+width*rake
        mat = (BRUSH, NICKEL, BRUSH)[i]
        arcs = ((2.09,2.72),(2.25,2.65),(1.93,2.34))[i]
        b.roll(x,y, ((.1467,.00027),(.14756,peak-.00014),(.14805,peak+.00004),
                     (.14843,peak),(.14872,peak-.00029*rake),
                     (shoulder-.00031,.00023+.00031*rake),(shoulder,.00023),
                     (shoulder+.00056,.000097),(shoulder+.001,.00006)),
               [SLATE,OLD,GLAZE,mat,mat,mat,BRUSH,GLAZE], height=edge,
               sectors=tuple((*arcs,k,LAPPED if i==0 else POLISH) for k in (3,4,5)))
        lock_collars(b,x,y,i)
        for j in range(SCREWS):
            a = j*tau/SCREWS
            rim = POLISH if (j+2*i)%7==2 else BRUSH
            b.roll(x+base.COVER_BOLT_R*cos(a),y+base.COVER_BOLT_R*sin(a),
                   ((.0066,.00080),(.0072,.00112),(.0081,.00119),
                    (.0084,.00112),(.01023,.00063),(.0106,.00047)),
                   [SLATE,rim,GLAZE,rim,GLAZE],24)
    b.publish()


def countersunk(b, rng, x, y, r, over_shared=False, height=1., floor=0.):
    """Retain the shared countersink as a narrow margin on existing rivets."""
    cap = rng.choices([GLAZE, OLD, BRUSH, NICKEL, SLATE],weights=[45,22,18,6,9])[0]
    rim = BRUSH if cap != BRUSH else GLAZE
    if over_shared:
        b.roll(x,y, ((r,.00031),(r*1.06,.00048),(r*1.18,.00029)),[rim,GLAZE],HEAD_STEPS)
        b.disc(x,y,r*.744,.00107,cap)
    else:
        b.roll(x,y, ((r*.81,floor+.00049*height),(r,floor+.00068*height),
                     (r*1.11,floor+.00076*height),(r*1.31,floor+.00013*height)),
               [MASTIC,rim,GLAZE],HEAD_STEPS)
        b.disc(x,y,r*.822,floor+.00053*height,cap)
    if not over_shared or cap not in (GLAZE,OLD):
        b.slot(x,y,r*1.09, rng.uniform(0.,pi),.00115 if over_shared else floor+.00063*height)


def inspection_face(b, x, y, j):
    """Slight spring in the removable plates between the six flush heads."""
    n = PLUG_STEPS
    for k, r in enumerate(PLUG_RADII):
        t = min(r/.085,1.)
        s = (1.-t*t)**2
        start = len(b.v)
        for i in range(n):
            a = tau*i/n
            mid = PLUG_DEPTH[j]+.00023*t*cos(a-1.23*j)
            pinch = (.5+.5*cos(PLUG_BOLTS*(a-PLUG_ANGLE[j])))**3
            pressed = max(0.,1.-((r-.085)/.016)**2)**2
            dz = .00064*(1.-s)+mid*s-.000112*pinch*pressed
            b.point(x+r*cos(a),y+r*sin(a),dz)
            if k:
                u, v = start+i, start+(i+1)%n
                b.face((u-n,u,v,v-n), LACQUER)
        if not k:
            b.face(tuple(range(start,start+n)),LACQUER)


def smaller_surrounds(coll, materials):
    b = Metal('InspectionSeats', coll, materials)
    rng = random.Random(SEED_PLUG)
    for j, (x, y) in enumerate(PLUGS):
        inspection_face(b,x,y,j)
        # The inner edge of the turned seat laps a different amount of the
        # shared compressed gasket depending on the service plate.
        stop = (.1068,.1062,.1074,.1079,.1067,.1074)[j]
        b.roll(x,y,((.1031,.00057),(.1042,.00068),(.1056,.00102),
                    (stop-.0004,.00107),(stop,.00091)),
               [GLAZE,LACQUER,GLAZE,BRUSH],PLUG_STEPS)
        def crown(a):
            wear = 1.+.009*sin(8*a+1.32*j)+.007*sin(4*a-j)
            return wear*(.43+.57*min(1.,1.39*max(0.,cos(a-PLUG_PHASE[j]))**4))
        rake = PLUG_RAKE[j]
        peak = .00016+.00363*rake
        mat = BRUSH if j in (1,2,4) else GLAZE
        arcs = ((), ((2.26,2.65,4,LAPPED),), ((2.22,2.59,4,POLISH),),
                ((2.13,2.49,4,LAPPED), (2.51,2.77,4,BRUSH)),
                ((2.06,2.22,4,POLISH),), ((2.16,2.5,4,LAPPED),))[j]
        b.roll(x,y,((.1096,.00012),(.1106,peak-.00011),(.1111,peak+.000035),
                    (.1115,peak),(.11176,peak-.00026*rake),
                    (.1148,peak-.00330*rake),(.11513,.00016),(.1157,.00007)),
               [OLD,GLAZE,GLAZE,BRUSH,mat,mat,GLAZE],PLUG_STEPS,
               sectors=arcs,height=crown)
        for i in range(PLUG_BOLTS):
            a = tau*i/PLUG_BOLTS + PLUG_ANGLE[j]
            cx,cy = x+.085*cos(a),y+.085*sin(a)
            if (j,i) in ((1,2),(2,3),(2,4),(3,0),(3,3),(4,1),(5,1),(5,5)):
                # Paint brushed across a replacement fastener. The driver
                # slot and a broken arc of the original washer show through.
                b.roll(cx,cy,((.0049,.00092),(.0056,.00112),(.0069,.00088),
                              (.0091,.00059)),[BRUSH,LACQUER,LACQUER],18,
                       sectors=((a-.62,a+.63,1,POLISH),))
                b.disc(cx,cy,.0051,.00098,LACQUER,18)
                b.slot(cx,cy,.0084,rng.uniform(0.,pi),.00106)
            else:
                countersunk(b,rng,cx,cy,.0057,height=.4,floor=.00057)
    b.publish()


def splice_stations(y):
    for j in range(HEAD_COUNT):
        x = HEAD_START + HEAD_PITCH*j
        if base.LE(y)+.65 <= x <= STOP-.100:
            yield x


def changed_heads(b,x,y,index):
    """Four oversize countersinks and two enamelled replacements at the splice."""
    a = (1.13,.89,-.56,1.72,.24,-.52)[index]
    cap = (GLAZE,NICKEL,OLD,BRUSH,LACQUER,GLAZE)[index]
    r = (.0079,.0084,.0081,.0086,.0068,.0067)[index]
    ring = (BRUSH,GLAZE,SLATE,POLISH,BRUSH,NICKEL)[index]
    # Only a trace of the original seal is visible at the foot of the new head.
    b.roll(x,y,((r*.62,.000984),(r*.80,.00115),(r*.87,.00125),
                (r*1.08,.00077),(r*1.21,.00020)),
           [SLATE,ring,ring,GLAZE],24,sectors=((2.2,2.68,2,LAPPED),) if index==3 else ())
    b.disc(x,y,r*.67,.001068,cap,24)
    b.slot(x,y,r*1.12,a,.00122)


def splice_heads(coll, materials):
    """Close the two runs whose faint octagonal seats are already on the skin."""
    rng = random.Random(SEED_SPLICE)
    b = Metal('SpliceHeads', coll, materials)
    repairs = ((0,121),(0,136),(1,139),(1,128),(0,149),(1,127))
    for row,y in enumerate(ROWS):
        for x in splice_stations(y):
            station = row,round((x-HEAD_START)/HEAD_PITCH)
            if station in repairs:
                changed_heads(b,x,y,repairs.index(station))
            else:
                countersunk(b,rng,x,y,.006,True)
    b.publish()


def leading_strip(coll, materials):
    """Rolled aft seat and a run of retaining screws on removable sections."""
    b = Metal('NoseSeats', coll, materials)
    rng = random.Random(SEED_LEADING)
    cuts = (ROOT,) + SECTION_Y + (TIP,)
    for j,(a,d) in enumerate(zip(cuts,cuts[1:])):
        a += .008
        d -= .008
        length = sqrt((base.LE(d)-base.LE(a))**2+(d-a)**2)
        n = ceil(length/.022)
        path = [(base.LE(y)+STRIP,y) for y in (a + (d-a)*i/n for i in range(n+1))]
        b.rail(path,[(-.022,.00006),(-.014,.00031),(-.009,.00043),(-.0041,.00024)],
               [GLAZE,GLAZE,POLISH if j in (3,6) else BRUSH])
        b.rail(path,[(.0041,.00023),(.008,.00042),(.013,.00011)], [OLD,GLAZE])
        nh = max(2,round(length/EDGE_PITCH))
        for k in range(nh):
            y = a+(k+.5)*(d-a)/nh
            countersunk(b,rng,base.LE(y)+STRIP-.067,y,.0061)
    b.publish()


def splice_ends(b):
    """Short tapers between the existing 6 mm rules and the closing seams."""
    for y in (*LONG, 10.75):
        # The long Skin rules begin 600 mm aft of the leading edge and
        # stop 30 mm ahead of the rear corner. Do not cross the hinge.
        front = base.LE(y) + base.LIP_WIDTH
        rear = STOP - .030
        for stations, join in (((front-.021,front-.010,front),2),
                               ((rear,rear+.015,STOP-.002),0)):
            for i,x in enumerate(stations):
                k = len(b.v)
                h = .00087 if i==join else .00050
                for dy,dz in ((-.005,.00012),(-.003,h),(.003,h),(.005,.00010)):
                    b.point(x,y+dy,dz)
                if i:
                    for j,mat in enumerate((OLD,MASTIC,GLAZE)):
                        a = k+j
                        b.face((a-4,a,a+1,a-3),mat)


def transverse_joins(coll, materials):
    """Two fine closing seams, matching the two skin rules through this field."""
    b = Metal('BayReturns', coll, materials)
    splice_ends(b)
    for x in (CROSS[0],CROSS[-1]):
        lo, hi = (LONG[1]+.003 if x==CROSS[-1] else SECTION_Y[0]+.0017), TIP-.01
        while base.LE(hi)>x-STRIP-.010:
            hi -= .005
        count = ceil((hi-lo)/.026)
        edge = [(-.006,.00007),(-.0022,.00038),(-.0018,.00019),
                (.0018,.00019),(.0022,.00038),(.0075,.00006)]
        if x == CROSS[0]:
            edge = [(u*.82,z*.72) for u,z in edge]
        b.rail([(x,lo+(hi-lo)*i/count) for i in range(count+1)],edge,
               [GLAZE,OLD,MASTIC,OLD,GLAZE])
    rng = random.Random(SEED_BAY)
    for x,y in bay_fasteners():
        countersunk(b,rng,x,y,.0052,height=rng.uniform(.31,.60))
    # Return the forward panel onto the adjacent detachable section.
    y = SECTION_Y[0]
    start = base.LE(y)+STRIP+.007
    count = ceil((CROSS[0]-start)/.032)
    for i in range(count+1):
        x = start + (CROSS[0]-start)*i/count
        j = len(b.v)
        for dy, dz in ((-.004,.00007),(-.002,.00037),(.002,.00037),(.005,.00009)):
            b.point(x,y+dy,dz)
        if i:
            for k, idx in enumerate((GLAZE,MASTIC,GLAZE)):
                n = j+k
                b.face((n-4,n,n+1,n-3),idx)
    b.publish()


def lap_seats(coll, materials):
    """Short, irregular paint laps over the edges of the two strap joints.

    The shared seal spans 6 mm. Keep it open down the middle. The new lips
    are 80 to 130 microns of paint on its edges, tapering off before each
    crossing. The narrowest gap is by the masked hyphen.
    """
    b = Metal('LapEdges',coll,materials)
    for j,y in enumerate((*LONG,10.75)):
        lo = base.LE(y)+base.LIP_WIDTH+.046
        hi = STOP-.078
        for sign in (-1,1):
            n = ceil((hi-lo)/.019)
            for i in range(n+1):
                x = lo+(hi-lo)*i/n
                phase = 3.62*j+2.49*sign
                grain = .47*sin(8*x+phase)+.34*cos(31*x+phase)+.19*sin(58*x-phase)
                sweep = min(1.,max(0.,(min(x-lo,hi-x)-.014)/.148))
                cross = min(abs(x-k) for k in CROSS)
                width = sweep * min(1.,max(0.,(cross-.011)/.038))
                under = min(1.,max(0.,(.153-abs(x-REG_X))/.082)) if j<2 else 0.
                start = .00289 - width*(.00114+.00089*under+.00078*grain)
                k = len(b.v)
                for dy,dz in ((start,.001009),(.00295,.001024)):
                    b.point(x,y+sign*dy,dz)
                if i:
                    mat = LACQUER if under>.19 or grain>.13 else GLAZE
                    face = (k-2,k,k+1,k-1)
                    b.face(face if sign==1 else face[::-1],mat)
    b.publish()


def build():
    coll = base.collection('INK')
    s = Service()
    detachable_strip(s)
    skin_joins(s)
    access_wear(s)
    hand_buff(s)
    aft_tails(s)
    polish(s)
    wash_edge(s)
    flow_stains(s)
    scuffs(s)
    service_indices(s)
    stencil_edges(s)
    pigment_loss(s)
    service_marks(s)
    image = s.pack()
    del s
    materials = hardware_finishes()
    access_surrounds(coll, materials)
    smaller_surrounds(coll, materials)
    splice_heads(coll, materials)
    lap_seats(coll, materials)
    leading_strip(coll, materials)
    transverse_joins(coll, materials)
    Finish(base.skin_material('INK'), image).white()
    Finish(registration(), image).black()
