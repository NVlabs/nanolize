"""Low airborne sand over eastern Niger. H coordinates, metres in the scene.

One extinction and in-scatter calculation, on one curved surface. Two
packed maps describe the inversion and the sand settling beneath it.
Features are in kilometres at H281, u towards bearing 308 (WNW,
screen right on the starboard mount), v away on 218. The prevailing flow
runs approximately right to left in these coordinates. The 110 mm sees
v=87..150, the 50 mm sees v=93..149. The port lens grazes u=60..145,
v=30..75.

LIP and _fork locate the S1 gap. PATCHES[1] is beyond the fin on the
right. LANES controls the cuts over the flats. The longer lens sees
their far reach in _south. FRONTS[0:3] meet on that near edge in S2.
_lee mixes the western reach along the wind. SETTLING holds four lower
trails seen through the openings. WEST controls the aft view. GAIN keys
the Sky return control. Column density adjusts the whole veil.
No other department has to supply data for this package.
"""
import math
from functools import lru_cache
import bpy
import numpy as np
import base
import shared

SEED = 730630
AZ = 218.
RADII = (8000., 172000.)
SEGMENTS, RINGS = 256, 112
EXTENT = (-50., 160., -5., 165.)
RES = (3072, 1920)
KEYS = (-12, base.C3, 840)
SAG_KEYS = sorted(set(KEYS).union(range(0,840,72)))
HEAVE_M = 148.               # signed noise (~0.12 rms) x metres
STEP_M = 54.                 # vertical sampling interval in the inversion
PROFILE = ((-2,.065), (-1,.19), (0,.48), (1,.20), (2,.065))
TAU_SCALE = 2.8
LIGHT_SCALE = 2.55           # preserve radiance peaks in the packed map
FADE = (102000., 157000.)
CROSSWIND = (-8., 7.)        # m/s, local u,v relative to DUST
SHEAR = 4.                   # relative m/s on either side of the current
LIFT_WIND = (-3.8, 1.6)      # local wind increase per 54 m of height, m/s

# (u, v, along, across, slope dv/du, column). Sizes are Gaussian radii.
STREAMS = ((27.,116.,28.,12.8,.28,.54), (11,82,14,7,.45,.66),
           (3,57,13,4.2,-.19,.59))
LANES = ((-1.6,71,17,9.8,.28,.94), (-4,91,22,9.8,.14,.85))
WISPS = ((6.3,82,8.2,2.5,.56,.82), (6,61,7,1.3,.64,.68),
         (11,101,14,2.1,-.40,.62), (22.5,126.,19.,3.1,.27,.68))
POCKETS = ((11,84,4.8,4.2,.26,.92), (-6,53,5.2,2.5,-.24,.71))
SMEARS = ((4,55,6.7,1.3,.46,.78), (8.5,58,8,1.7,-.31,.74),
          (11,86,8.9,1.65,-.41,.65))
PATCHES = ((9,71,6.,6.1,.70,.98), (27.45,119.6,11.3,9.3,1.26,.86))
TAILS = ((1,54,8.4,1.6,-.2,.37), (-9,52,6.9,.83,.21,.36),
         (2,79,10,1.5,.26,.52), (4,85,7.8,.88,.11,.33),
         (-3,109,16.,1.4,-.08,.45))
STREAKS = ((10,69,6.4,1.6,-.15,.65), (7,68,10,.85,.54,.41),
           (6,68,4.8,1.12,-.26,.59))
TROUGH = (5.,108.,17.,5.1,-.33,.98)
CURL = (10.6,106.,6.8)
FLATS = (5.15,62.5)  # scoured lee of the nearer lane above the flats
FLATS_CLEAR = .94    # 0 retains the background load, 1 clears the centre
TROUGH_SHADE = (20.2,110.7,5.7,6.4,.61,.58)
SPUR = (8.4,69.8)    # end of the nearer clear lane, between streaks
# u,v relative to the confluence, core radius (km), shear angle (rad)
ROLLS = ((3.61,-1.59,2.26,-2.12), (6.45,-3.35,2.2,1.19),
         (1.1,1.47,2.38,1.57), (-1.65,1.28,2.41,-1.85))
LIP = (11.7,113.4)   # western end of the break just above the wing
FEATURE_COUNTS = dict(veil=1, streams=len(STREAMS), corridors=len(LANES),
                      ochre=1, torn=len(WISPS), pockets=len(POCKETS),
                      smears=len(SMEARS), trough=1, patches=len(PATCHES),
                      tails=len(TAILS), curl=1, merged=len(STREAKS))

# Expose the mineral colours and density for the next lighting pass.
SHADE = (.0155,.013,.016)
SUNWARD = (.059,.037,.026)
PORT = (.038,.031,.028)
HIGH_AIR = (.044,.042,.051)
DEPTH = 1.0
GAIN = ((0,.78),(52,.84),(113,.98),(169,1.12),(225,1.18),
        (421,1.22),(532,1.25),(615,1.34),(840,1.42))


def _smooth(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


@lru_cache(maxsize=32)
def _table(seed):
    return np.random.default_rng(SEED+seed).uniform(-1.,1.,(512,512)).astype('f')


def _eddy(x, y, seed):
    """Smooth value noise on a long-period lattice in kilometres."""
    table = _table(seed)
    i, j = np.floor(x).astype('i'), np.floor(y).astype('i')
    s, t = _smooth(x-i.astype('f')), _smooth(y-j.astype('f'))
    a, b = i&511, j&511
    c, d = (i+1)&511, (j+1)&511
    return ((1.-s)*table[b,a]+s*table[b,c])*(1.-t)+((1.-s)*table[d,a]+s*table[d,c])*t


def _ribbon(x, y, params):
    u,v,a,b,slope,weight = params
    p = x-u
    q = y-v-slope*p
    return weight*np.exp(-((p/a)**2+(q/b)**2))


def _sum(x, y, rows):
    return sum(_ribbon(x,y,s) for s in rows)


def _streams(x,y,bow):
    # A deeper core slumps onto the lower shoulder at a different grade
    # in each current. The longest of the three is behind the fin.
    field = 0.
    for row in STREAMS:
        u,v,a,b,slope,weight = row
        p = (x-u)/a
        widening = 1.+.32*_smooth(.25-p)
        d = (y-v-slope*(x-u)-b*.15*bow)/(b*widening)
        field += weight*np.exp(-p*p-d*d)/widening
    return field


def _corridors(x,y):
    return 1.-np.minimum(.95,_sum(x,y,LANES))


def _spur(u,v,shear,fray):
    # A tongue of clearer air overtaking the three converging streaks.
    # Give the break a narrow root and let sand unravel back into it.
    d = v-SPUR[1]+.76*fray
    x = u-SPUR[0]+.48*d+.52*shear
    w = 1.45+1.35*_smooth(.21+d/6.)
    tip = np.exp(-(x/w)**2-((d-.3)/3.8)**2)
    # The near side of the lane widens out in the lee of the turn.
    # A long diagonal opening lets a ridge pass under the veil in S2.
    p = u-FLATS[0]+.49*shear
    q = v-FLATS[1]-.58*p+1.12*shear+.42*fray
    width = 2.1+3.8*_smooth(.72-.16*p+.22*fray)
    lee = np.exp(-np.square((p-.22*q)/6.2)-np.square(q/width))
    return tip,lee


def _tails(x,y,streak):
    # Fine material running out in the lee. Entrained air widens the
    # tails as the suspended column diminishes towards negative u.
    result = 0.
    for u,v,length,b,slope,weight in TAILS:
        p = (u-x)/length
        width = .6+1.04*_smooth(.42+p*.83)
        d = (y-v-slope*(x-u))/(width*b)
        tail = np.exp(-np.square(p/(.66+.67*_smooth(.5+p)))-d*d)
        result += weight*tail*(1.+.42*streak)/width
    return result


def _pockets(x,y,fray):
    # Cool, deep pockets where air has converged, with a compact head.
    column = _sum(x+fray,y,POCKETS)
    return .5*column+.61*_smooth((column-.07)/.93)


def _smears(x,y,knots):
    # Cross-shear cuts through the darker cores at a steeper angle.
    return _sum(x-.7*knots,y+.41*knots,SMEARS)


def _patches(x,y,knots,streak):
    # Finer, paler material overtaken by the brown load.
    return _sum(x,y,PATCHES)*(1.-.57*knots)*(1.+.28*streak)


def _confluence(u,v,shear,fray):
    # The high end of the stream curls into a slower tongue from below.
    # Pull the common tail off the line of the separate incoming strands.
    p = u-SPUR[0]+.53*shear
    q = v-SPUR[1]+.52*fray
    wake = np.exp(-np.square((p-.6)/9.1)-np.square(q/6.5))
    bend = 3.5*np.tanh((p-.17*q)/2.7)+.85*fray+1.86*shear
    # Pull finer threads from the edges by the same shear.
    split = _eddy((p-.67*q)/2.3,(q+.22*p+.6*bend)/.36,11)
    return wake*(bend+.57*split)


def _merged(x,y,fray):
    # Three tails coalesce gradually around a common line of flow.
    merge = _smooth((7.6-x)/6.)
    middle = 67.1+.39*(x-4.)+.86*fray
    plume = 0.
    for u,v,length,b,slope,weight in STREAKS:
        local = v+slope*(x-u)
        q = y-((1.-merge)*local+merge*middle)
        plume += weight*np.exp(-((x-u)/length)**2-(q/b)**2)
    return plume*(1.-.29*merge)


def _curl(x, y):
    # Roll the down-shear lip of the trough into its lee.
    u,v,r = CURL
    dx,dy = x-u,y-v
    k = 1.7*np.exp(-(dx*dx+.82*dy*dy)/(r*r))
    c,s = np.cos(k),np.sin(k)
    return u+c*dx-s*dy, v+s*dx+c*dy


def _trough(x,y):
    u,v,a,b,m,depth = TROUGH
    p = x-u
    width = b*(1.55-.87*_smooth(.5+p/20.))
    return depth*np.exp(-((p/a)**2+((y-v-m*p)/width)**2))


def _lip(u,v,bow,shear,fray,broken):
    # Narrow mouth of the trough under the ice. The near side of the
    # break has already been scoured out, the far side is a lit slope
    # of sand in the air. Pass the pointed end of the opening over the
    # land by parallax alone. Never key a hole in the sky.
    x = u-LIP[0]+.59*shear+.44*fray
    y = v-LIP[1]-.46*x+1.66*shear+.58*fray+.85*bow+.52*broken
    # Crossflow shreds the edge into wisps along the opening.
    gust = _eddy((x+.48*y)/2.23,(y+.19*x+.77*fray)/.87,15)
    y += .99*gust+.86*broken
    width = (1.13+4.1*_smooth(.15-x/5.8))*(1.+.24*gust+.22*shear)
    tip = _smooth(.63-(x+1.4*gust)/2.27)*np.exp(-((x+2.6)/8.1)**2)
    clear = tip*np.exp(-np.square(y/width))
    brow = np.exp(-np.square((y-width*1.24)/3.31)-np.square((x+2.8)/7.7))
    brow += .84*np.exp(-np.square((x-.42*y)/1.67)-np.square((y-.65)/4.24))
    brow *= .31+1.06*_smooth(.46+.89*broken+.56*gust-.28*fray)
    return clear,brow


def _wisps(x,y,breaks):
    w = 0.
    for row in WISPS:
        # Pull the thin tips apart while the upwind roots are still intact.
        t = _smooth(.65+(row[0]-x)/row[2])
        w += _ribbon(x,y,row)*(1.-t*_smooth(.55+1.5*breaks))
    return w


def _fold(x,y,phase,wave,length,push):
    """Pair of oblique shears. Keep area in the fine material map as
    successive transverse gusts fold the same thin strands."""
    s,c = math.sin(phase),math.cos(phase)
    a,b = x*c+y*s, y*c-x*s
    a = a + push*np.sin(b/wave+length)
    b = b + .47*push*np.sin(a/length-phase)
    return a*c-b*s, b*c+a*s


def _loft(u,v,fray,shear,streak,thread):
    # Fine sand lifts above the darker, heavier current at the turn.
    # The finer grains intercept the brighter air to the west first.
    p = u-SPUR[0]+1.8+.52*shear
    q = v-SPUR[1]-.48*fray+.53*shear
    reach = np.exp(-np.square(p/5.7)-np.square((q+.61*p)/5.4))
    glancing = _eddy((u-.43*v)/2.87,(v+.32*u+.65*shear+.28*fray)/.77,12)
    silt = _smooth(.56+.53*streak+.42*glancing+.14*fray)
    # Dust gathers on the outer edge of a turn. Trace the separated
    # material back through the eddies in the shear between the streams.
    a,b = p-.31*shear-.26*fray,q+.28*fray-.34*shear
    for x,y,rad,angle in ROLLS:
        dx,dy = a-x,b-y
        f = angle*np.exp(-(dx*dx+dy*dy)/(rad*rad))
        c,s = np.cos(f),np.sin(f)
        a,b = x+c*dx-s*dy, y+s*dx+c*dy
    t = b+.45*a+1.12*np.tanh((a-2.)/1.62)
    drawn = _eddy((a-.61*b)/3.5,(t+.34*glancing)/.69,16)
    strand = np.exp(-np.square((t-.51+.76*drawn)/1.16))
    strand += .55*np.exp(-np.square((t+2.46-.23*a+.58*glancing)/.66))
    fines = _smooth(.34+.81*drawn+.28*glancing)
    loft = reach*(.13+.35*silt+1.66*strand*(.52+.97*fines)+.36*fines)
    return loft*_smooth(.42+.88*thread),reach,strand


def _strata(u,v,bow,shear,fray):
    # Uneven sorting in the high wind along the edge of the pale western
    # patch. Stretch a few reaches, then break them with oblique crossflow.
    a,b = u-PATCHES[1][0],v-PATCHES[1][1]
    a,b = _fold(a,b,-.63,1.24,3.7,1.14)
    p = a+.75*shear+.3*fray
    q = b-.89*p+1.98*bow+2.30*shear+.56*fray
    local = np.exp(-np.square((p+.85)/12.3)-np.square(q/10.6))
    curl = _eddy((p-.45*q)/4.,(q+.36*p)/1.5,13)
    fringe = _eddy((p+.61*q)/1.46,(q+curl-.18*p)/.53,14)
    f = q+1.48*curl+.74*fringe
    # Follow the streaks across a darker, heavier load.
    front = f-.24*p-2.1*np.tanh((p-3.)/2.1)
    width = 3.9+3.1*_smooth(.39-p/11.)
    edge = np.exp(-np.square(front/width))
    lobe = _smooth(.55+.67*curl+.52*fringe+.37*shear)
    high = local*edge*(.21+1.07*lobe)
    load = local*_smooth(.68-.23*(f+.23*p)+.36*curl-.41*fringe)
    return high,load


# Outlying pieces of the currents on the far side of the two old cuts.
# Positions in the wind frame, kilometres. The dense end faces into the
# wind. Radius, length into the lee, slope, relative load and iron tint.
# The first three trails join, two follow the trough, four feather out
# across the light on the western side. Leave the dark reach ahead quiet.
FRONTS = (
    (12.8,  94.4, 1.31,10.2, .65, .84, .27),
    (10.3,  91.6,  .74, 7.5, .37, .61, .56),
    ( 7.9,  88.0,  .56, 4.9,-.28, .46, .15),
    (17.3, 103.0, 1.65, 8.2, .53, .78, .11),
    (20.5,  97.0,  .78, 6.4,-.85, .62, .73),
    (24.1,  90.2, 1.87,12.3,-.36, .88, .33),
    ( 2.6, 102.4, 1.12, 6.5, .84, .70, .32),
    (11.5, 114.1,  .84, 8.4, .35, .69, .05),
    (16.1, 109.7, 1.44, 5.8,-.63, .51, .33),
    (24.8, 117.9, 1.26, 7.9, .58, .77, .56),
    (30.4, 121.8,  .83, 6.4,1.03, .59, .12),
    (26.1, 128.1, 1.93,11.3, .33, .42, .28),
    (35.4, 113.8, 1.36, 9.7,-.61, .74, .48),
    (-8.2, 107.5, 1.72, 9.1,-.26, .53, .44),
    (-1.4, 122.1,  .95,10.4, .78, .44, .14),
)
# Thin lobes of denser brown air, crossed obliquely by a lower wind.
CORES = ((15.7,94.9,4.,3.1,-.64,.88), (21.8,111.4,4.3,4.2,.53,.77))
CROSSED = ((13.8,95.,5.6,.81,.76,.7),(16.1,94.4,5.7,1.23,-.71,.84),
           (18.6,111.1,6.8,1.6,-.56,.74))
# Weak overturning from the lee of the western core to the lip of the
# trough. Curl the incoming trajectories rather than drawing a spiral.
TURNS = ((9.3,92.9,2.2,1.46), (17.5,100.3,2.7,-1.27), (5.6,100.7,2.63,1.13),
         (11.1,111.6,3.1,-1.59), (22.4,116.,2.9,1.37), (27.1,120.,2.6,-1.21))

# Aft, where the view rotates nearly down the flow, much longer profiles
# are foreshortened into a narrow wedge behind the port wing.
WEST = ((78.,41.,16.,3.7,.14,.76), (89.,45.,10.,2.8,-.54,.87),
        (80.,53.,18.,3.6,.29,.66), (106.,59.,14.,5.7,-.27,.92),
        (118.,48.,17.,3.3,.44,.62), (121.,67.,21.,4.2,.34,.71))

# The base of the same column trails the inversion. At the shallow
# angle of S2 we see it kilometres beyond the upper opening.
DROP = 1.65                    # km below the nominal scattering height
FOOT = (-12.,92.,36.,50.)      # left, near, width, length (km)
# u,v, slope du/dv, length, width, turn displacement, density
SETTLING = ((5.6,109.3,.36,8.6,.98,1.93,.37),
            (8.9,110.8,.28,5.3,.38,-.81,.28),
            (1.3,115.8,.54,6.6,.89,-1.58,.24),
            (9.4,122.7,.30,6.3,.94,1.12,.56))

STRANDS = tuple(4+i%3 for i in range(len(FRONTS)))
FEATURE_COUNTS.update(fronts=len(FRONTS), upper_strands=sum(STRANDS),
                      secondary_pockets=len(CORES), crossed=len(CROSSED),
                      turns=len(TURNS), fork=1, aft_lobes=len(WEST),
                      aft_tails=3*len(WEST), settling=len(SETTLING))


def _fronts(x, y, billow, comb):
    """Unequal lobes at the windward edge shed filaments of fine silt."""
    load = np.zeros_like(x)
    scatter = np.zeros_like(x)
    tint = np.zeros_like(x)
    torn = _smooth(.43+.86*comb-.38*billow)
    for i,(u,v,b,length,m,amount,iron) in enumerate(FRONTS):
        t = (u-x)/length
        # One steep fading brow, a long sheared skirt and a secondary
        # slipstream. Less material survives at the ends in the crosswind.
        back = _smooth(t+.16)
        w = b*(.82+.84*back+.18*billow)
        a = (y-v+m*(u-x)+b*back*(1.43*math.sin(i*2.3)+.7*billow))/w
        core = np.exp(-np.square(a))
        side = (1.38*math.cos(3.01*i)+.57*back)
        split = np.exp(-np.square((a-side+.22*comb)*2.33))
        edge = np.exp(-np.square(np.minimum(t,0.)*length/(b*.83)))
        body = amount*edge*np.exp(-np.square(t*1.24))
        body *= (.78+.46*torn)*(1.-.86*back*(1.-torn))
        weight = body*(core+.64*split)
        load += weight
        scatter += weight*(.81+.51*comb-.49*back)+.34*body*split
        tint += weight*iron
    return load,scatter,tint


# The finest suspension peels away above the main current. At grazing
# incidence it is less blurred than the material throughout the column.
# Carry the signed change in scattering on the unused fourth channel of
# the same map. These strands slide with the upper sample in _profile.
def _skeins(u,v,x,y,comb,billow):
    # A seam can shear and turn without having the full depth of the
    # larger feature. Keep its own weaker displacement in the crosswind.
    sx = .63*x+.37*u
    sy = .57*y+.43*v+.072*billow
    pulled = _eddy((sx-.15*sy)/1.16,(sy+.61*sx)/.32,26)
    snag = _eddy((sx+.71*sy)/.44,(sy-.95*sx)/.17,27)
    sy += .13*pulled+.054*snag
    trace = np.zeros_like(x)
    rng = np.random.default_rng(SEED+308)
    for i,(head,level,b,length,m,mass,_) in enumerate(FRONTS):
        # Local strips only. Offsets are bounded by the wake and the
        # roll at the head. The Gaussian is negligible at these margins.
        a,z = np.searchsorted(u[0],(head-2.35*length-9.,head+11.))
        sl = np.s_[:,a:z]
        west = head-sx[sl]
        high = sy[sl]-level
        for _ in range(STRANDS[i]):
            start = rng.uniform(-.63,.25)*length
            reach = length*rng.uniform(.14,.56)
            slope = m+rng.uniform(-.36,.46)
            width = rng.uniform(.105,.32)
            drift = rng.uniform(-1.45,1.45)
            shear = rng.uniform(-.66,.66)
            r = (west+start)/reach
            q = high+slope*west+b*drift+shear*np.tanh(1.38*r)
            d = q/(width*(1.+.55*_smooth(r+.36)))
            tail = np.exp(-np.square(r*(1.88-1.16*_smooth(r+.5))))
            # Windward scattering gives way to a broader hollow. The
            # shadow is softer in the thinnest parts and along the tail.
            gleam = np.exp(-d*d)
            hollow = np.exp(-np.square(.57*d-.83))
            trace[sl] += mass*tail*(gleam-.51*hollow)
    turn = _smooth(.54+.47*comb+.61*pulled+.31*snag)
    return trace*(.42+.94*turn),pulled,snag


def _fork(u,v,x,y,ripple,billow,comb):
    # The lower lip of the opening winds back into the old trough.
    # One sharp end rolls up at the western edge. A little sand torn
    # off below it blows past the breach, letting the ground show
    # between the forks. The gap passes the wing by parallax.
    p = .81*u+.19*x-11.9
    q = .63*v+.37*y-105.6-.24*p-4.55*_smooth(.64+p/4.8)
    q += .38*ripple+.29*billow
    t = _smooth(.57-.19*p)
    edge = np.exp(-np.square((p+.92)/4.5))
    split = 1.85*t+.46*comb
    q += .46*comb-.38*billow
    strands = np.exp(-np.square(q/(.88+.79*t)))
    strands += .78*np.exp(-np.square((q+split+.58)/.64))
    high = _smooth(.48+.76*comb+.59*billow-.37*ripple)
    wake = edge*strands*(.32+.89*high)*(1.-.39*t)
    mouth = _ribbon(x,y,(10.2,110.7,3.1,1.95,.59,.75))
    return wake,mouth


def _south(u,v,tau,value,mineral,top):
    # A screen pixel in S2 spans ~9 m across the wind but ~65 m along
    # the sightline. Keep the broad, low-contrast shapes continuous and
    # concentrate the short scales in the fine material leaving the cores.
    wind = _eddy((u-.18*v)/14.,(v+.31*u)/6.6,17)
    curl = _eddy((u+.4*v)/4.3,(v-.28*u)/2.24,18)
    x,y = u+.64*wind+.48*curl, v+1.92*wind+.65*curl
    for cx,cy,r,spin in TURNS:
        dx,dy = x-cx,y-cy
        a = spin*np.exp(-(dx*dx+dy*dy)/(r*r))
        c,s = np.cos(a),np.sin(a)
        x,y = cx+c*dx-s*dy,cy+c*dy+s*dx
    ripple = _eddy((x+.26*y)/1.17,(y-.27*x)/.65,19)
    x += .22*ripple
    y += .36*ripple
    billow = _eddy((x-.59*y)/.78,(y+.32*x)/.56,20)
    comb = _eddy((x+.47*y)/2.77,(y-.58*x+.29*billow)/.36,21)
    comb += .55*_eddy((x-.73*y)/.86,(y+.46*x+.14*ripple)/.21,22)
    load,light,iron = _fronts(x,y+.17*billow,billow,comb)
    core = _sum(x,y,CORES)
    cross = _sum(x-.36*billow,y+.37*comb,CROSSED)
    # The thin outer reach of the second lane. Ridges show intermittently
    # through these scallops. Leave the original opening below it intact.
    a = x-4.1
    b = y-95.5-.56*a+.64*comb
    width = 2.24+3.6*_smooth(.52-a/9.+.18*billow)
    window = np.exp(-np.square(a/8.7)-np.square(b/width))
    across = _smooth(.53+.89*curl-.47*ripple+.39*billow)
    # Carry the same channel above the S1 glint and through S2.
    trough = _ribbon(x,y,(7.9,109.2,9.3,3.9,.18,.88))
    clear = (1.-.95*window)*(1.-trough)
    # Crests of fresh, fine dust pick up cool skylight. Their lower,
    # coarser, iron-rich flanks stay dark in the core's own shade.
    weight = _smooth((v-79.)/7.)*_smooth((146.-v)/13.)
    weight = weight*_smooth((u+31.)/14.)*_smooth((51.-u)/14.)
    higher = _smooth((u+7.)/17.)
    grain = .29*wind+.42*curl+.28*ripple+.15*billow+.32*comb
    body = (tau+.85*load+.72*core)*np.exp(grain)
    fork,mouth = _fork(u,v,x,y,ripple,billow,comb)
    body = body*clear*(.55+.77*across)*(1.-mouth)+.96*fork
    trace,pulled,snag = _skeins(u,v,x,y,comb,billow)
    # Tops of turbulent eddies and hollows between them. The edge of
    # the clear lane stays thin even when a filament passes overhead.
    fine = .73*trace+.15*comb+.14*pulled+.10*snag+.09*billow
    # The deeper, near-side columns scatter into their own shadows.
    # Calm the busy low side while retaining the sharp, raised ends.
    deep = _smooth((107.-v)/12.)*_smooth((u-9.)/9.)
    fine *= _smooth(.19+body+.27*load)*(1.-.32*deep)
    top += weight*np.tanh(1.75*fine)*.50
    vnew = value*(.87+.19*across)+(.64+.34*higher)*light
    vnew += .13*ripple+.1*comb+.15*grain-.24*core-.53*cross
    vnew *= 1.-.15*window
    vnew += 1.06*fork-.10*mouth
    vnew += .20*deep*(.30-vnew)
    tnew = mineral+.26*core+.27*cross+.16*comb+.74*(iron-.45*load)
    tnew += .085-.085*_smooth(body-.54)-.17*fork
    tau += weight*(body-tau)
    value += weight*(vnew-value)
    mineral += weight*(tnew-mineral)


def _west(u,v,tau,value,mineral,top):
    # Long alternating sweeps remain diffuse through the close focus on
    # the sill. The high side of each lobe faces the recovering sky.
    bow = _eddy(u/19.,v/11.,23)
    curl = _eddy((u+.32*v)/6.1,(v-.18*u)/3.1,24)
    x,y = u+1.8*bow+.61*curl,v+2.4*bow+1.35*curl
    fringe = _eddy((x-.45*y)/3.2,(y+.35*x)/.9,25)
    # Two oblique crosswinds break up the long parallel edges. Broad
    # turns here have to hold together through the defocus in S5.
    x,y = _fold(x,y,-.61,2.8,5.7,1.97)
    x,y = _fold(x,y,.28,4.3,7.3,2.12)
    depth = _sum(x,y+.61*fringe,WEST)
    weather = _smooth(.53+.71*curl+.37*fringe)
    lit = _sum(x+1.1,y-1.1+.58*fringe,WEST)*(.48+.9*weather)
    # Entrained streaks cross the broad oblique wakes. Several small
    # breaks share the same changing wind as their source.
    lines = _eddy((x+.35*y)/13.,(y-.26*x+.43*fringe)/1.86,28)
    gaps = _smooth(.21+.88*lines-.25*bow-.34*fringe)
    # Three long trails per lobe. Most are lost in defocus, leaving
    # short changing glints on the ragged side of each bank.
    slip = 0.
    for i,(a,b,length,width,slope,load) in enumerate(WEST):
        t = x-a
        m = slope+.3*math.sin(i*2.07)
        d = y-b-m*t+1.12*fringe+.74*curl
        run = np.exp(-np.square((t+length*.27)/(length*.77)))
        slip += run*load*(np.exp(-np.square((d-.72*width)/1.34))
                          +.75*np.exp(-np.square((d+.12*t+width)/.84))
                          +.48*np.exp(-np.square((d-.83-.23*t)/.71)))
    # High rim of the last two sweeps. At the grazing angle aft the
    # lit ends overlap. Cold light shows on the back of the crest and
    # gives way to warm heavy sand on its lower face.
    p = u-109.+.79*curl
    q = v-53.2+.06*p+1.34*bow+1.27*curl+.76*fringe
    q -= 2.35*np.tanh((p+3.5)/4.6)
    far = np.exp(-np.square((p-1.7)/12.6))
    front = far*np.exp(-np.square(q/(3.6+.82*weather)))
    shoulder = far*np.exp(-np.square((q-3.25+.27*p)/2.55))
    overrun = _smooth(.48+.44*weather+.43*fringe-.35*lines)
    depth = (depth+.35*slip)*(1.-.94*gaps)
    lit = (lit+.53*slip)*(.82+.36*lines)*(1.-.68*gaps)
    depth += (1.04*front+.78*shoulder)*(.46+.74*overrun)
    lit += (1.13*front+1.34*shoulder)*(.39+.92*overrun)
    strength = _smooth((u-49.)/14.)*_smooth((93.-v)/16.)
    strength = strength*_smooth((v-16.)/12.)
    tau += strength*(.12+.97*depth+.12*weather-.74*tau)
    value += strength*(.10+1.16*lit-.24*depth-.62*value)
    mineral += strength*(.44*bow-.31*lit+.33*depth+.18*front-.36*shoulder)
    top += .16*strength*np.tanh(slip-.41*depth)


def _refine(u,v,tau,value,mineral,top):
    # Work only inside the two sectors. Each support tapers to zero
    # within its bounds. All channels share a single material and map.
    for a,b,c,d,func in ((-31.,51.,79.,146.,_south),(49.,160.,16.,93.,_west)):
        i,j = np.searchsorted(u[0],(a,b))
        k,n = np.searchsorted(v[:,0],(c,d))
        if n<=k:
            continue
        sl = np.s_[k:n,i:j]
        func(u[:,i:j],v[k:n],tau[sl],value[sl],mineral[sl],top[sl])


def _lee(data):
    """Spread the suspended fraction in the lee of the western current.

    Work on the finished chart so the flow crosses strip boundaries.
    Integrate along the turning wind, leaving the denser heads and a
    little loose silt intact. This keeps the sand distinct from the ice.
    """
    w,h = RES
    u0,u1,v0,v1 = EXTENT
    du,dv = (u1-u0)/w,(v1-v0)/h
    i,j = int((5.-u0)/du),int((48.-u0)/du)
    k,n = int((78.-v0)/dv),int((144.-v0)/dv)
    chart = data[k:n,i:j]
    y,x = np.indices(chart.shape[:2],dtype='f')
    u,v = (x+i+.5)*du+u0,(y+k+.5)*dv+v0
    meander = _eddy((u+.53*v)/10.,(v-.39*u)/7.,29)
    shear = _eddy((u-.41*v)/3.9,(v-.71*u)/3.1,30)
    slope = .52+.88*meander+.29*shear
    dx = 1./np.sqrt(1.+slope*slope)
    dy = dx*slope
    # Along-wind mixing over 0.1 to 3 km. Use the same footprint for
    # density and scattered light so a clearing doesn't glow at its edge.
    plume = chart.copy()
    plume[:,:,1:3] *= plume[:,:,0:1]
    for distance in (.11,.22,.44,.88,1.76):
        mixed = .46*plume
        for sign,amount in ((1.,.36),(-1.,.18)):
            a = np.clip(x+sign*distance*dx/du,0.,j-i-1.001)
            b = np.clip(y+sign*distance*dy/dv,0.,n-k-1.001)
            p,q = a.astype('i'),b.astype('i')
            s,t = (a-p.astype('f'))[:,:,None],(b-q.astype('f'))[:,:,None]
            mixed += amount*((1.-t)*((1.-s)*plume[q,p]+s*plume[q,p+1])
                             +t*((1.-s)*plume[q+1,p]+s*plume[q+1,p+1]))
        plume = mixed
    plume[:,:,1:3] /= np.maximum(plume[:,:,0:1],1.e-6)
    # Shade under the turning current. Light grazes the high side and
    # falls off towards the low sand between the overlapping streaks.
    lee = _smooth((u-7.1+1.1*shear)/8.)*_smooth((45.-u)/9.)
    lee *= _smooth((v-80.)/8.)*_smooth((141.-v)/12.)
    quiet = _smooth(.58-.53*meander+.29*shear)
    share = lee*(.32+.49*quiet)
    chart += share[:,:,None]*(plume-chart)
    chart[:,:,1] *= 1.-lee*(.09+.19*quiet)
    chart[:,:,2] += .09*lee*quiet


def _column(u, v):
    # Lateral and transverse displacement are correlated only over long
    # distances. Fold the low sheet once, then tear its thin trailing edges.
    broad = _eddy(u/16.,(v+.23*u)/9.,1)
    bow = _eddy((u-.3*v)/24.,(v+.13*u)/14.,2)
    x,y = _curl(u+1.8*broad,v+3.4*bow)
    shear = _eddy(x/6.,(y-.1*x)/3.1,3)
    fray = _eddy((x+.3*y)/1.7,(y+.07*x)/.87,4)
    # Trace the shear backwards, from little rolls in the leading edge
    # to the large ribbon they have been pulled off.
    x = x+.43*shear+.09*fray
    y = y+.97*shear+.24*fray+_confluence(u,v,shear,fray)
    x,y = _fold(x,y,.63,.42,.79,.35)
    x,y = _fold(x,y,-.28,1.15,1.5,1.33)
    x,y = _fold(x,y,.17,3.06,2.90,2.05)
    rip = _eddy(x/.92,(y-.23*x)/.48,5)
    streak = _eddy((x-.14*y)/4.4,(y+.15*x)/1.4,6)
    wake = _eddy((x-.57*y)/1.13,(y+.33*x)/.66,7)
    broken = .84*streak+.56*rip+.26*fray+.23*wake
    tail = _tails(x,y,streak)
    knots = _pockets(x,y,fray)
    thread = _wisps(x,y,broken)+_merged(x,y,fray)+tail
    streams = _streams(x,y,bow)
    thin = _corridors(x,y)*(1.-_trough(x,y))
    scoured,lee = _spur(u,v,shear,fray)
    bloom = _patches(x,y,knots,streak)
    dark = _smears(x,y,knots)
    tau = (.42+.20*broad+streams+.34*bloom+.73*knots)*thin
    tau += (.95*thread+.041)*(.54+1.19*_smooth(.42+.64*broken))
    tau *= 1.-.68*scoured
    tau *= np.exp(.20*shear+.48*streak+.16*fray+.22*rip+.1*wake)
    # Separate the extinction from the colour of the returned light.
    # The shorter ranges receive more light through breaks in the ice.
    nearby = _smooth((108.-v)/46.)
    cap = _smooth(.39+broken+.19*rip+.14*fray)
    sunlit = .31*cap*(thread+.09*streams)+.17*nearby
    value = .28+.12*shear+.1*broad+.10*broken+.47*bloom-.32*dark-.19*knots+sunlit
    mineral = .38+.32*knots+.22*dark+.21*streak-.16*bloom+.15*bow+.13*nearby
    loft,reach,strand = _loft(u,v,fray,shear,streak,thread)
    value += 1.29*loft-.085*reach
    mineral += (.19-.38*strand)*loft
    tau += .66*loft
    tau *= (1.-FLATS_CLEAR*lee)**1.65
    clear,brow = _lip(u,v,bow,shear,fray,broken)
    tau = (tau+.78*brow)*(1.-.99*clear)**1.81
    far = _smooth((v-96.)/18.)
    warm = bloom*(.55*fray+.35*streak+.27*wake)
    high,load = _strata(u,v,bow,shear,fray)
    value += 1.13*brow+.18*warm*far-.11*scoured
    # More sky reaches the fine suspended material under the western bank.
    value += .97*high-.09*load
    value += .15*far*_smooth((u-14.+3.*shear)/13.)
    # The denser load shades the low side of the open trough.
    shade = _ribbon(u+.8*fray,v+1.1*shear,TROUGH_SHADE)
    value *= 1.-shade
    mineral += .41*load-.37*high
    tau *= 1.+.42*high+.22*load
    mineral -= .11*brow+.10*warm
    # On the western extension let the broader variations in the layer
    # survive defocus. Fine structures here are behind the port wing.
    west = _smooth((u-.54*v-6.)/15.)
    value += west*(.31*bow-.18*broad+.07*shear)
    return tau, value, mineral


def _atlas():
    """Packed RGBA. Loading, light, tint and upper silt scatter.
    These are smoothly neutralised at the outer margins beyond the views.
    """
    w,h = RES
    u0,u1,v0,v1 = EXTENT
    data = np.empty((h,w,4),dtype='f')
    u = (u0+(np.arange(w,dtype='f')+.5)*((u1-u0)/w))[None,:]
    # The deep lee is outside the three main currents. Fade to the
    # background there before working on the western tributaries.
    j = np.searchsorted(u[0],74.)
    fade = _smooth((74.-u[:,:j])/18.)
    # Work in strips to bound peak memory on assembly. Deterministic edges.
    for row in range(0,h,128):
        band = data[row:row+128]
        v = (v0+(np.arange(row,row+len(band),dtype='f')+.5)*((v1-v0)/h))[:,None]
        band[:] = (.51,.32,.43,.5)
        for i,channel in enumerate(_column(u[:,:j],v)):
            band[:,:j,i] += fade*(channel-band[:,:j,i])
        tau,value,mineral,top = np.moveaxis(band,2,0)
        _refine(u,v,tau,value,mineral,top)
        shoulder = np.maximum(value-1.9,0.)
        value -= shoulder*shoulder/(.65+shoulder)
        inside = _smooth(np.minimum(np.minimum(u-u0,u1-u),np.minimum(v-v0,v1-v))/7.)
        band[:,:,0] = (.51+inside*(tau-.51))/TAU_SCALE
        band[:,:,1] = (.32+inside*(value-.32))/LIGHT_SCALE
        band[:,:,2] = .43+inside*(mineral-.43)
    _lee(data)
    _table.cache_clear()
    np.clip(data,0.,1.,out=data)
    im = bpy.data.images.new('DUST_Column',width=w,height=h,alpha=True,is_data=True)
    im.alpha_mode = 'CHANNEL_PACKED'
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


def _shell(group):
    # A tangent patch of the Earth, rotated back onto its sphere as it
    # translates. Full azimuth so there is no exposed lateral seam.
    angles = np.linspace(0.,math.tau,SEGMENTS,endpoint=False)
    r = np.linspace(*RADII,RINGS+1)[:,None]
    x,y = r*np.cos(angles),r*np.sin(angles)
    # Height of the effective scattering surface. Couple the very broad
    # overturning to the large structures in the advected density field.
    u,v = x*.001,y*.001
    relief = 69.*_eddy((u-.3*v)/24.,(v+.13*u)/14.,2)
    relief += 31.*_eddy((u+.2*v)/14.,(v-.16*u)/9.,9)
    z = relief-base.sag(r)
    points = np.stack((x,y,z),-1).reshape(-1,3)
    i = np.arange(x.size).reshape(x.shape)[:-1]
    j = np.roll(i,-1,axis=1)
    faces = np.stack((i,i+SEGMENTS,j+SEGMENTS,j),-1).reshape(-1,4)
    me = bpy.data.meshes.new('DUST_Suspended')
    me.from_pydata(points.tolist(),[],faces.tolist())
    me.update()
    ob = bpy.data.objects.new('DUST_Suspended',me)
    group.objects.link(ob)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    # u=bearing(AZ+90), v=bearing(AZ)
    yaw = math.radians(-AZ)
    loc,rot = [],[]
    for h in SAG_KEYS:
        p = base.deck_offset(h,'DUST')
        a,b = p.dot(base.bearing(AZ+90)),p.dot(base.bearing(AZ))
        loc.append((h,(p.x,p.y,base.DUST_Z-base.sag(p.xy.length))))
        rot.append((h,(-b/base.EARTH_R,a/base.EARTH_R,yaw)))
    base.hkey(ob,'location',loc)
    base.hkey(ob,'rotation_euler',rot).name = 'DUST_Advection'
    return ob


class _Graph(shared._Graph):
    def node(self,kind,col,label=None):
        # Collapse arithmetic, leaving the exposure, density and falloff controls easy to find.
        n = super().node(kind,col,label)
        if kind in ('VectorMath','Math') and label is None:
            n.hide = True
        if kind in ('MapRange','TexImage','TexNoise','VectorTransform','NewGeometry'):
            self.heights[col] -= 178
        if kind=='TexImage' and label!='Column +0 m':
            n.hide = True
        if kind=='Value':
            n.use_custom_color = True
            n.color = (.34,.23,.12)
        return n

    def remap(self, x, a, b, lo, hi, col, label):
        n = self.node('MapRange',col,label)
        n.interpolation_type = 'SMOOTHSTEP'
        return self.bind(n,enumerate((x,a,b,lo,hi)))

    def mix(self, x, a, b, col, label):
        n = self.node('MixRGB',col,label)
        return self.bind(n,enumerate((x,a,b)))

    def noise(self, xyz, scale, col, label):
        coord = self.vec('MULTIPLY',xyz,scale,col)
        n = self.node('TexNoise',col+1,label)
        return self.bind(n,[('Vector',coord),('Scale',1.),('Detail',3.5),('Roughness',.56)])

    def timed(self, socket, keys, curve='LINEAR'):
        base.hkey(socket,'default_value',keys,curve).name = 'DUST_Current and scatter'
        return socket


def _fallout():
    """A little settling sand caught in two oblique shear zones below
    the opening. The loose side shreds, the loaded edge stays narrow.
    """
    w,h = 640,768
    x0,y0,sx,sy = FOOT
    u = x0+(np.arange(w,dtype='f')[None,:]+.5)*(sx/w)
    v = y0+(np.arange(h,dtype='f')[:,None]+.5)*(sy/h)
    bend = _eddy((u-.41*v)/3.4,v/6.1,31)
    shear = _eddy((u+.32*v)/1.5,v/2.6,32)
    dust = _eddy((u-.58*v)/.38,v/.98,33)
    x = u+.83*bend+.32*shear+.085*dust
    y = v+.81*shear-.62*bend
    lift = _eddy((x-.35*y)/.77,y/2.7,34)
    torn = _eddy((x-.41*y)/.24,(y+.38*x)/.59,35)
    # Shear tears fine fingers off the bends. The coarse fraction
    # sinks back into shadow between them.
    x,y = _fold(x,y,.47,.52,1.26,.48)
    bristle = _eddy((x-.4*y)/.26,(y+.23*x)/.29,36)
    ribbon = _eddy((x+.83*y)/.74,(y-.66*x)/.19,37)
    fray = .61*bristle+.49*ribbon
    a = _smooth(.46+.54*lift+.33*dust+.32*torn+.51*fray)
    fine = .28+1.14*a
    m = np.zeros_like(x)
    for p,q,slope,length,width,turn,amount in SETTLING:
        t = (y-q)/length
        edge = x-p-(y-q)*slope+turn*np.tanh(2.*t)+.11*torn
        b = edge/(width*(.72+.55*_smooth(.37-t)+.22*lift))
        broad = np.exp(-np.square(b/np.where(b>0.,.6,1.54)))
        crest = np.exp(-np.square((b-.12)/.38))
        peel = np.exp(-np.square((b+1.3-.42*t-.28*dust)/.32))
        m += np.exp(-t*t)*amount*(.40*broad+.53*crest+.42*peel*a)
    fade = _smooth(np.minimum(sx*.5-abs(u-x0-sx*.5),sy*.5-abs(v-y0-sy*.5))/4.)
    data = np.ones((h,w,4),dtype='f')
    data[:,:,0] = m*fine*fade*(1.+.29*fray)
    data[:,:,1] = .39+.53*a+.11*lift-.09*bend+.18*fray
    data[:,:,2] = _smooth((v-111.)/9.)
    _table.cache_clear()
    np.clip(data,0.,1.,out=data)
    im = bpy.data.images.new('DUST_Fallout',width=w,height=h,is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


def _base_sample(g,uv,ray,z,seconds):
    # Continue the camera ray down through the column. Heavier grains
    # near its foot travel with the slower air closer to the plain.
    x0,y0,sx,sy = FOOT
    length = g.math('DIVIDE',-DROP,g.math('MAXIMUM',z,.075,5),6)
    below = g.vec('ADD',uv,g.vec('SCALE',ray,length,7),8)
    slip = g.vec('SCALE',(-.004,.003,0.),seconds,8)
    low = g.vec('ADD',below,slip,9)
    curl = g.noise(low,(3.1,4.4,0.),10,'Unravelling in the lee')
    gust = g.vec('SUBTRACT',curl.node.outputs['Color'],(.5,.5,.5),12)
    swing = g.vec('MULTIPLY',gust,(.55,1.75,0.),13)
    chart = g.vec('ADD',g.vec('ADD',low,swing,14),(-x0,-y0,0.),15)
    uvw = g.vec('MULTIPLY',chart,(1./sx,1./sy,0.),16)
    tex = g.node('TexImage',17,'Lower current')
    tex.image = _fallout()
    tex.interpolation = 'Cubic'
    tex.extension = 'CLIP'
    rgb = g.bind(tex,[(0,uvw)])
    c = g.node('SeparateColor',18,'Settling sand')
    g.bind(c,[(0,rgb)])
    thin = g.remap(curl,.23,.78,.32,1.29,18,'In the slower wind')
    return g.math('MULTIPLY',c.outputs[0],thin,19),c.outputs[1],c.outputs[2]


def _combine(g,low,tau,light,mineral):
    # The upper current masks the low one. The side facing the western
    # light catches up first as the shadow recedes from the cloud break.
    density,glow,lip = low
    opening = g.remap(tau,.03,.43,1.,0.,27,'Through the gap')
    amount = g.math('MULTIPLY',density,opening,28)
    rise = g.timed(g.value('Under the ice',0.,22),
                   [(-12,.08),(19,.18),(57,.53),(103,1.),(840,1.)],'BEZIER')
    shade = g.math('MULTIPLY',lip,g.math('SUBTRACT',1.,rise,23),24)
    amount = g.math('MULTIPLY',amount,.46,29)
    radiance = g.math('MULTIPLY',glow,g.math('SUBTRACT',1.13,shade,25),26)
    total = g.math('ADD',tau,amount,30)
    share = g.math('DIVIDE',amount,total,31)
    light = g.mix(share,light,radiance,32,'Low sky return')
    mineral = g.mix(share,mineral,(.54,.54,.54,1.),32,'Coarse sand')
    return total,light,mineral


def _profile(g,uv,coord,incoming,heave,seconds):
    # Slant average through a thin elevated layer. The same map appears
    # at small offsets along the line of sight. One evaluation of the
    # surface returns both the dimmed ground and the air above it.
    u0,u1,v0,v1 = EXTENT
    local = g.node('VectorTransform',3)
    local.vector_type = 'VECTOR'
    local.convert_from = 'WORLD'
    local.convert_to = 'OBJECT'
    ray = g.bind(local,[(0,incoming)])
    z = g.vec('DOT_PRODUCT',ray,(0.,0.,1.),4)
    step = g.math('DIVIDE',STEP_M*.001,g.math('MAXIMUM',z,.075,5),6)
    delta = g.vec('MULTIPLY',ray,(1./(u1-u0),1./(v1-v0),0.),7)
    delta = g.vec('SCALE',delta,step,8)
    # The inversion heaves a little under the upward eddies. Offset
    # all five intersections along the ray together. No extra hits.
    coord = g.vec('ADD',coord,g.vec('SCALE',delta,heave,10),11)
    # The top drifts faster in the prevailing wind. The fines also
    # cross the bulk motion by a few m/s at each height interval.
    fall = (-.001*LIFT_WIND[0]/(u1-u0),-.001*LIFT_WIND[1]/(v1-v0),0.)
    drift = g.vec('SCALE',fall,seconds,8)
    delta = g.vec('ADD',delta,drift,9)
    image = _atlas()
    colour = summed = None
    densities = {}
    for i,(k,w) in enumerate(PROFILE):
        p = g.vec('ADD',coord,g.vec('SCALE',delta,k,10),11) if k else coord
        tex = g.node('TexImage',12,'Column %+.0f m'%(STEP_M*k))
        tex.image = image
        tex.interpolation = 'Cubic'
        tex.extension = 'EXTEND'
        rgb = g.bind(tex,[(0,p)])
        if k==1:
            lifted = g.math('SUBTRACT',tex.outputs['Alpha'],.5,14)
        # Radiance per grain and tint are carried by the sand. Integrate
        # them by mass, so a clear interval adds no stray light to a wisp.
        densities[k] = g.vec('DOT_PRODUCT',rgb,(1.,0.,0.),13)
        mass = g.math('MULTIPLY',densities[k],w,14)
        layer = g.vec('SCALE',rgb,mass,15)
        summed = mass if summed is None else g.math('ADD',summed,mass,15+i)
        colour = layer if colour is None else g.vec('ADD',colour,layer,15+i)
    # Faint modelling where lofted sand catches light on the higher lip.
    slope = g.math('SUBTRACT',densities[1],densities[-1],14)
    mean = g.vec('DIVIDE',colour,summed,20)
    return mean,slope,summed,lifted,_base_sample(g,uv,ray,z,seconds)


def _winnow(g,q,d,grain):
    # The pale material unravels in the shear. Follow the high current
    # on the same weather coordinates, where shear is strongest.
    wind = g.vec('ADD',q,g.vec('MULTIPLY',d,(.49,.93,0.),8),9)
    wind = g.vec('ADD',wind,g.vec('SCALE',grain.node.outputs['Color'],.35,10),11)
    along = g.vec('DOT_PRODUCT',wind,(.78,-.63,0.),12)
    across = g.vec('DOT_PRODUCT',wind,(.63,.78,0.),12)
    p = g.bind(g.node('CombineXYZ',13),[(0,along),(1,across)])
    dust = g.noise(p,(1.52,4.12,0.),14,'Torn strands')
    return g.remap(dust,.22,.85,-.25,.41,16,'Fine silt')


def _flow(g,uv,incoming):
    # Kilometres over the tangent plane. The finer wind crosses the bulk
    # drift at about 11 m/s. The same filaments survive the cut.
    u0,u1,v0,v1 = EXTENT
    s = g.timed(g.value('Seconds from contact',0.,0),
                [(h,(h-base.C3)/base.FPS) for h in KEYS])
    depth = g.vec('DOT_PRODUCT',uv,(0.,1.,0.),2)
    shear = g.remap(depth,45.,130.,-.001*SHEAR,.001*SHEAR,3,'Shear speed')
    shift = g.math('MULTIPLY',shear,s,4)
    xy = g.vec('ADD',uv,g.bind(g.node('CombineXYZ',5),[(0,shift)]),6)
    offset = tuple(-.001*v for v in CROSSWIND)+(0.,)
    flow = g.vec('ADD',uv,g.vec('SCALE',offset,s,2),3)
    n = g.noise(flow,(.96,1.53,0.),4,'Crossflow')
    d = g.vec('SUBTRACT',n.node.outputs['Color'],(.5,.5,.5),6)
    eddies = g.vec('MULTIPLY',d,(.36,.74,0.),7)
    xy = g.vec('ADD',xy,eddies,8)
    xy = g.vec('ADD',xy,(-u0,-v0,0.),9)
    coord = g.vec('MULTIPLY',xy,(1./(u1-u0),1./(v1-v0),0.),10)
    # A weak upward drift carries suspended silt to different heights.
    # Finer ripples roll out across the now-disturbed boundary.
    q = g.vec('ADD',flow,eddies,8)
    grain = g.noise(q,(4.23,2.89,0.),9,'Winnowing on the lip')
    dz = g.vec('DOT_PRODUCT',grain.node.outputs['Color'],(.48,.53,-1.01),10)
    heave = g.math('MULTIPLY',dz,HEAVE_M/STEP_M,10)
    col,slope,loading,lifted,low = _profile(g,uv,coord,incoming,heave,s)
    split = g.node('SeparateColor',21,'Light · tint')
    g.bind(split,[(0,col)])
    fine = g.math('ADD',g.math('SUBTRACT',n,.5,6),g.math('SUBTRACT',grain,.5,11),12)
    # Fast, fine rippling dies down outside the stronger currents.
    detail = g.remap(loading,.037,.58,.43,1.11,20,'Uneven mixing')
    fine = g.math('MULTIPLY',fine,detail,21)
    fine = g.math('MULTIPLY',fine,g.remap(depth,73.,90.,.73,1.,21,'Low turbulence'),21)
    scatter = g.math('MULTIPLY',split.outputs[1],LIGHT_SCALE,22)
    scatter = g.math('ADD',scatter,g.math('MULTIPLY',lifted,.96,15),23)
    light = g.math('ADD',scatter,g.math('MULTIPLY',slope,.27,16),23)
    light = g.math('ADD',light,g.math('MULTIPLY',.47,fine,22),24)
    torn = _winnow(g,q,d,grain)
    reach = g.remap(scatter,.39,1.03,0.,1.,23,'Loose edges')
    resolve = g.remap(depth,69.,123.,.61,.25,5,'Loss at distance')
    reach = g.math('MULTIPLY',resolve,reach,24)
    torn = g.math('MULTIPLY',torn,reach,25)
    light = g.math('ADD',light,g.math('MULTIPLY',torn,1.02,26),27)
    fine = g.math('ADD',fine,torn,26)
    fine = g.math('ADD',fine,g.math('MULTIPLY',lifted,.40,25),27)
    factor = g.math('MAXIMUM',0.,g.math('ADD',1.,fine,27),28)
    tau = g.math('MULTIPLY',loading,factor,29)
    return _combine(g,low,tau,light,split.outputs[2])


def _return(g,position,r,port,light,mineral):
    # Soft lateral skylight from beyond the penumbra. Evaluate distance
    # normal to the solar ray at this height, following the shared filter.
    centre = g.node('VectorMath',0,'Distance from axis')
    centre.operation = 'SUBTRACT'
    g.timed(centre.inputs[1],[(h,base.shadow_pos(h)+base.AXIS-base.TAIL) for h in KEYS])
    p = g.bind(centre,[(0,position)])
    t = g.vec('CROSS_PRODUCT',p,tuple(base.U),1)
    radius = (base.AXIS-base.TAIL).cross(base.U).length
    dist = g.vec('LENGTH',t,None,2)
    sun = g.remap(dist,radius-27000.,radius+32000.,0.,1.,3,'Light from the west')
    incident = g.mix(sun,(*SHADE,1.),(*SUNWARD,1.),5,'Cinnamon return')
    rich = g.mix(mineral,(.91,1.08,1.23,1.),(1.13,.89,.70,1.),22,'Mineral tint')
    # The long slant through fine pale dust admits more cold skylight.
    # Keep the lower reaches and patches rich in iron warmer.
    distance = g.remap(r,81500.,136000.,0.,.37,4,'Long path')
    blue = g.math('MULTIPLY',sun,distance,5)
    blue = g.math('MULTIPLY',blue,g.math('SUBTRACT',1.,mineral,22),23)
    incident = g.mix(blue,incident,(*HIGH_AIR,1.),24,'Cool shoulder')
    tone = g.vec('MULTIPLY',incident,rich,25)
    lift = g.math('ADD',.46,g.math('MULTIPLY',light,1.25,28),29)
    tone = g.vec('SCALE',tone,g.math('MAXIMUM',lift,.24,30),31)
    return g.mix(port,tone,(*PORT,1.),32,'Quiet under port wing')


def _opacity(g,r,port,tau):
    # Optical path increases at grazing incidence. At long ranges the
    # distant air in Hair takes over both extinction and in-scatter.
    air = g.remap(r,33000.,123000.,.71,1.25,3,'Grazing angles')
    far = g.remap(r,*FADE,1.,0.,3,'Dissolve into Hair')
    near = g.remap(r,22000.,34000.,0.,1.,3,'Inner feather')
    fade = g.math('MULTIPLY',near,far,4)
    tau = g.mix(port,tau,(.255,.255,.255,1.),30,'Port suspension')
    strength = g.math('MULTIPLY',g.value('Column density',DEPTH,21),air,22)
    tau = g.math('MULTIPLY',tau,strength,31)
    tr = g.math('EXPONENT',g.math('MULTIPLY',tau,-TAU_SCALE,32),0.,33)
    return g.math('MULTIPLY',fade,g.math('SUBTRACT',1.,tr,34),35)


def _material():
    g = _Graph('DUST_EMIT_Scatter')
    g.mat.cycles.emission_sampling = 'NONE'
    uv = g.vec('MULTIPLY',g.node('TexCoord',0).outputs['Object'],(.001,.001,0.),1)
    geo = g.node('NewGeometry',-1)
    pos = geo.outputs['Position']
    r = g.vec('LENGTH',g.vec('MULTIPLY',pos,(1.,1.,0.),0),None,1)
    cosine = g.vec('DOT_PRODUCT',g.vec('NORMALIZE',uv,None,2),(1.,0.,0.),3)
    port = g.remap(cosine,.39,.75,0.,.44,4,'Western sector')
    tau,light,mineral = _flow(g,uv,geo.outputs['Incoming'])
    tone = _return(g,pos,r,port,light,mineral)
    alpha = _opacity(g,r,port,tau)
    # A little more extinction in blue. Tint tends to zero at both
    # extremes, so the far dissolve still transmits neutral white.
    trans = g.math('SUBTRACT',1.,alpha,36)
    tint = g.vec('SCALE',(.084,.0,-.125),g.math('MULTIPLY',trans,alpha,37),38)
    trans = g.vec('ADD',tint,g.vec('SCALE',(1.,1.,1.),trans,37),39)
    tr = g.bind(g.node('BsdfTransparent',40),[(0,trans)])
    gain = g.timed(g.value('Sky return',1.,36),GAIN,'BEZIER')
    em = g.bind(g.node('Emission',40),[(0,tone),(1,g.math('MULTIPLY',alpha,gain,37))])
    g.to_surface(g.bind(g.node('AddShader',41),[(0,tr),(1,em)]),42)
    return g.mat


def build():
    c = bpy.data.collections.new('DUST')
    bpy.context.scene.collection.children.link(c)
    veil = _shell(c)
    veil.data.materials.append(_material())
