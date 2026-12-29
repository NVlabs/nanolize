"""Flight 376, scene E. Broken distant weather off the port side.

The seven fronts are Earth-fixed cross sections in metres. Collapsing each
cloud's internal structure into a column density keeps its outer contour soft
even in a reflection and costs one transparent hit. Ice on three more distant
arcs provides parallax. Only the shared rim supplies the backlight.

CELLS, LOBES and TRACES use horizontal positions in fractions of each
base.SHELVES half-length. LEVEL, elevations in LOBES and TRACES and the
fourth entry in THREAD are metres above sea level. For overall contrast
change OPTICAL_DEPTH. The three optical channels pack into one image per
surface at build time. Both wind shear and local overturn are shape keys.
"""
import math
import numpy as np
import bpy
import base

SEED = 19730630
FRAY_SEED = 20453
ICE_SEED = 37001
N_CLOUDS = 7
OPTICAL_DEPTH = 1.24
SHEAR_PER_KM = (-1.53, .42)  # east and north m/s gained per kilometre up
# Indices run from west to east in base.SHELVES. In the selected cameras,
# S5 sees 0 and the western end of 1. S4 sees 4, 5 and 6 across the profile.
# Front numbers on the objects start at 01, one higher than these indices.
SHELF = (0, 1, 4)
DUST = (1, 2, 3, 5)
# A second, very thin, higher layer. Limits in half-lengths of each anchor,
# northing offset, metres ASL, rise toward east, optical depth. Side limits
# keep these off all overlapping sight lines between the low fronts.
THREAD = {0:(-.93,.48,13600.,5010.,-115.,.67),
          1:(-.97,-.09,18400.,5970.,286.,.94),
          5:(-.69,.958,17200.,5220.,-96.,1.14)}
HIGH = (1, 4)
FORK = (1, 5)
RAIN, WARM_PATCH = 4, 1
ASL_MIN = 2010.
ASL_MAX = (5940., 7380., 8020., 6670., 7220., 5970., 5290.)
LEVEL = (3930., 4580., 5950., 4420., 4580., 3900., 3290.)
# Northing gradient, wind E/N (m/s) at C2. Main travel is already on earth().
SLOPE = (.48, .25, -.081, -.16, -.21, -.42, -.29)
WIND = ((-9.,-4.),(-15.,-1.),(-12.,-5.),(-11.,-3.),(-16.,-2.),(-9.,-4.),(-7.,-3.))
STEP_X = (32., 38., 38., 65., 48., 58., 72.)
STEP_Z = (25., 25., 30., 43., 36., 36., 42.)
# Optical sections are sampled in metres. At 50 mm, one pixel covers
# about 45 metres here. Most detail lives on the second and fifth anchors.
# Cells (relative easting, relative horizontal radius, height above level,
# half depth in altitude, optical depth). Large cells are split further.
CELLS = (
    ((-.726,.177,39,196,1.48),(-.558,.167,267,496,2.38),
     (.384,.314,680,148,1.47),(.652,.188,783,215,1.20)),
    ((-.82,.138,-80,340,.93),(-.50,.255,180,650,1.26),
     (-.306,.17,115,505,1.15),(-.054,.20,-195,249,.77),
     (.153,.11,320,655,1.28),(.53,.18,506,257,.68),(.661,.16,307,438,.88)),
    ((-.583,.18,214,320,.70),(-.235,.19,-81,448,.53),(.234,.195,261,312,.81),
     (.43,.24,548,690,.97)),
    ((-.681,.215,270,565,1.17),(-.46,.29,162,525,.94),(-.39,.12,586,411,.87),
     (-.23,.17,330,280,.55),(.455,.31,-91,330,.81),(.768,.15,330,430,.64)),
    ((-.68,.212,-80,325,.78),(-.337,.312,32,290,.79),(.21,.15,56,376,.91),
     (.398,.235,313,631,1.24),(.68,.211,120,305,.82)),
    ((-.81,.13,322,205,.47),(-.284,.455,110,620,.94),(-.185,.29,267,345,1.13),
     (.10,.21,-113,402,.67),(.63,.244,295,605,.98)),
    ((-.645,.31,-40,410,.8),(-.467,.11,430,320,.57),(.218,.44,10,340,.92),
     (.665,.28,155,448,.795)),
)


def _smooth(x):
    f = np.clip(x, 0., 1.)
    return f*f*(3.-2.*f)


def _bell(x):
    return np.exp(-1.65*x*x)


def _noise(rng, x, z, dx, dz):
    """Separable cubic value noise sampled at physical intervals."""
    a, b = (x-x.min())/dx, (z-z.min())/dz
    i, j = a.astype(np.int32), b.astype(np.int32)
    p, q = _smooth(a-i), _smooth(b-j)
    values = rng.standard_normal((j.max()+2, i.max()+2)).astype(np.float32)
    v = values[:, i]*(1.-p) + values[:, i+1]*p
    return v[j]*(1.-q[:,None]) + v[j+1]*q[:,None]


def _bounds(i,high):
    if high:
        lo,hi,_,h,_,_ = THREAD[i]
        return lo,hi,h-1480.,min(ASL_MAX[i],h+1120.)
    return -1.,1.,ASL_MIN,ASL_MAX[i]


class _Section:
    def __init__(self, i, high):
        self.index = i
        self.high = high
        self.rng = np.random.default_rng((ICE_SEED if high else SEED) + 173*i)
        w = self.radius = base.SHELVES[i][2]
        lo,hi,bottom,top = _bounds(i, high)
        nx = math.ceil((hi-lo)*w/STEP_X[i])
        nz = math.ceil((top-bottom)/STEP_Z[i])
        self.x = ((np.arange(nx)+.5)*(hi-lo)/nx+lo)*w
        self.z = bottom + (np.arange(nz)+.5)*(top-bottom)/nz
        self.u = self.x[None,:]/w
        self.h = self.z[:,None] - LEVEL[i]
        self.spacing = (self.x[1]-self.x[0], self.z[1]-self.z[0])
        self.depth = np.zeros((nz,nx))
        self.warm = np.zeros_like(self.depth)
        # Shared eddies bend neighbouring cloud strata in the same wind.
        self.tide = 164*self.noise(7950,3800) + 79*self.noise(2520,1260)
        self.eddy = 61*self.noise(890,610) + 28*self.noise(380,250) + 11*self.noise(151,103)
        self.relative_height = self.h - self.tide - self.eddy
        self.breakup = self.noise(4200,615) + .56*self.noise(1350,285) + .30*self.noise(535,148)
        self.lace = self.noise(334,158) + .53*self.noise(120,65)

    def noise(self, dx, dz):
        return _noise(self.rng, self.x, self.z, dx, dz)


def _cell_depth(s, wave, centre, span, height, radius):
    """A flat base under patches of buoyant air at the top of each cell."""
    x = (s.u-centre)/span
    h = (s.h-height)/radius
    top = (wave-height)/radius
    w = (s.tide+.53*s.eddy)/radius
    bottom = h-.41*w
    sides = (1.-.85*x*x)*.77+.43*s.breakup+.17*s.lace
    body = np.minimum(sides+bottom*1.85+.93,sides-top*1.34+.495)
    body = np.minimum(body,1.1-x*x-.13*top*top+.19*s.breakup)
    return 1.13*body


def _cloud(s):
    """Wind-flattened cores, raised on one side and torn across the top."""
    brow = np.maximum(0.,s.noise(1420,1370) + .46*s.noise(625,630))
    d = s.relative_height - 168*brow*_smooth(s.relative_height/630+.23)
    if s.index==0:
        # The outflow to the east of the gap is much flatter and thinner.
        amount = .79-.55*_smooth(s.u/.22)
        d = s.h+amount*(d-s.h)
    for centre, span, height, radius, depth in CELLS[s.index]:
        body = _cell_depth(s,d,centre,span,height,radius)
        s.depth += depth*_smooth(body+.23)*(.82+.15*s.breakup)
    # Small horizontal holes in the cores. Lifted outflow is streakier than
    # the underlying dust, and the smallest detail develops at its edges.
    s.depth *= 1.-.65*_smooth(.53*s.noise(2925,93)+.17*s.lace-.138)
    if s.index in HIGH:
        _head(s,d)
    _windward(s,d)
    if s.index==0:
        _islands(s)


def _islands(s):
    """Sheltered air beneath the broken western pair, open to the glow."""
    u = s.u
    z = s.h-.18*s.tide-.30*s.eddy
    # A stratified underside with a low broken lip on the first island.
    flow = s.noise(2760,145)+.49*s.noise(750,115)
    east = _smooth((u-.02)/.18)
    base_z = -271+944*east+190*(u-.46)*east+33*flow
    clear = _smooth((z-base_z+158)/240)
    s.depth *= .23+.77*clear
    lower = _bell((z+212+122*u)/149)*_bell((u+.53)/.39)
    s.depth += .68*lower*_smooth(.64+.39*flow+.26*s.breakup)
    # Westward outflow from the steeper head of the first island.
    # A warm opening under the lifted end, already fraying into threads.
    shear = z - 532 - 438*(u+.53) - 50*flow
    lift = _bell((u+.672)/.245)
    s.depth *= 1.-.84*lift*_bell((z+20+.25*s.eddy)/154)
    s.depth += 1.43*_bell(shear/176)*lift*_smooth(.76+.31*flow+.14*s.lace)
    s.depth += .77*_bell((z+105+476*(u+.49))/96)*_bell((u+.338)/.194)*_smooth(.65+.54*flow)
    s.depth *= 1.-.81*_bell((u+.703+.018*s.breakup+.00009*z)/.054)
    s.depth += 1.12*_bell((z-129-115*u)/92)*_bell((u+.458)/.219)*_smooth(.61+.49*flow)
    # A rag of outflow combed back from the second island. The lee end
    # thins to a few streaks that float apart over the copper.
    run = _smooth((u-.006)/.44)*_smooth((.923-u)/.19)
    jet = z-755-225*(u-.45)-118*_bell((u-.561)/.154)
    s.depth += 1.02*run*_bell(jet/(95+75*run))*_smooth(.85+.28*flow)
    s.depth *= 1.-.54*run*_smooth(.28+.46*flow+.24*s.lace)
    s.depth += .92*run*_bell((jet+250+473*(u-.36))/117)*_smooth(.39+.61*flow)
    s.depth *= 1.-.61*_bell((u-.308)/.046)*_smooth(.68+.39*flow)


def _head(s,d):
    # Two rising cloud edges. A sheared, flattened shelf to the west and a
    # much steeper broken summit lifting over evaporating rain to the east.
    u = -.421 if s.index==1 else .394
    x = (s.u-u)*s.radius
    frays = .34*s.breakup + .21*s.lace
    if s.index==1:
        x = x + .47*(d-910)
        cap = 1.-(x/3410)**2-((d-907-.097*x)/652)**2
        crown = 1.-((x-1310)/1510)**2-((d-1262)/879)**2
        # The cap forks along a narrow rising pocket.
        crown = np.maximum(crown,1.-((x-2085)/663)**2-((d-1574)/472)**2)
        s.depth += 1.07*_bell((x-1260)/1804)*_bell((d-1064)/519)
        tail = _bell((x+5120)/6660)*_bell((d-947+.028*x)/164)
        # Hotter return along the thinner lip east of the lifted head.
        s.warm += .145*_bell((x-2610)/987)*_bell((d-1270)/493)
        # A slit of light under the wind-driven shoulder.
        s.depth *= 1.-.67*_bell((x+4250)/3150)*_bell((d-541-.054*x)/185)
    else:
        x = x + .56*(d-720)
        cap = 1.-(x/1520)**2-((d-917)/1140)**2
        crown = 1.-((x-1830)/995)**2-((d-650)/701)**2
        tail = _bell((x+1740)/4320)*_bell((d-1490-.055*x)/221)
        # The high wind thins out the cap to the west of the updraft.
        edge = _bell((x+4180)/3430)*_bell((d-1490-.038*x)/395)
        s.depth += .54*edge*_smooth(.61+frays+.17*s.breakup)
        s.warm += .14*_bell((x-1260)/654)*_bell((d-1266)/433)
    head = _smooth(np.maximum(cap,crown)+frays+.08*s.noise(116,152))
    s.depth += 1.69*head + .88*tail*_smooth(.65+frays)


def _windward(s,d):
    # Fragments close to the bodies of the clouds but already eroding in
    # dry air. A few broad fragments hold, the smaller ones dissolve.
    off = s.noise(3290,298) + .47*s.noise(978,160)
    t = s.noise(575,185) + .48*s.lace
    wisps = _smooth(.27+.41*off+.23*t)
    veil = _smooth(.17+.51*off+.29*t+.13*s.lace)
    local = _smooth(s.depth*.68)
    edge = np.zeros_like(local)
    for dx,dz in ((1851,-155),(856,-208),(0,-312),(-475,-170)):
        delta=(round(dz/STEP_Z[s.index]),round(dx/STEP_X[s.index]))
        edge += .25*np.roll(local,delta,(0,1))
    s.depth += .70*wisps*edge
    s.depth += .41*veil*(1.-local)*_bell((d-370)/981)
    if s.index==0:
        # A thinning shadow west of the last clear window.
        gap=_smooth((s.u+.2)/.22)*_smooth((.26-s.u)/.22)
        s.depth *= 1.-.84*gap


def _shelf(s):
    """A longer, less dense layer under the cores with eroded scallops."""
    if s.index not in SHELF:
        return
    u = {0:.34,1:-.265,4:-.435}[s.index]
    surface = s.h - .55*s.tide - .48*s.eddy
    layer = .58*_bell((surface+385)/605)*_smooth((1.-abs(s.u))/.31)
    missing = _bell((s.u-u)/.132)*_bell((surface+440)/710)
    layer *= _smooth(.76+.35*s.breakup-1.24*missing)
    s.depth += layer
    if s.index==1:
        tongue = _bell((surface+362+290*s.u)/172)*_bell((s.u+.54)/.511)
        s.depth += 1.65*tongue*_smooth(1.+.41*s.breakup)


def _dust(s):
    if s.index not in DUST:
        return
    centre = {1:-.26,2:.16,3:-.35,5:.425}[s.index]
    path = s.h + 865 - .53*s.tide - .27*s.eddy
    air = _bell((s.u-centre)/.72)*_bell(path/942)*_smooth(.91+.23*s.breakup)
    s.depth += .94*air
    s.warm += .076*air
    if s.index==2:
        # Under the high bank, slant light through sparse receding layers
        # of dust. Just their undersides graze the long lens.
        wave = s.h-.41*s.tide-.26*s.eddy
        stretch = s.noise(2300,357)+.56*s.noise(850,145)
        down = wave+1860-341*s.u-82*stretch
        a = _bell((s.u+.235)/.41)*_bell(down/221)
        b = _bell((s.u-.364)/.305)*_bell((down+485+533*s.u)/123)
        c = _bell((s.u-.542)/.338)*_bell((down-360-170*s.u)/268)
        s.depth += (.85*a+1.21*b+.64*c)*_smooth(.7+.34*stretch)
        s.warm += .13*c


def _dry_slots(s):
    """Dry air cuts through the low banks at different angles.
    Leave different depths of warm light showing under the taller masses.
    """
    if s.index==5:
        # East of the rain, the bases evaporate in a dry downdraft.
        # The ragged tops remain visible over the gap.
        wind = s.u + .24 - .000083*s.relative_height
        s.depth *= 1.-.95*_bell((wind+.036*s.breakup)/.277)
        s.depth *= .39+.61*_smooth((s.relative_height+530)/945)
    if s.index not in (1,2):
        return
    wave = s.u+.019*s.breakup+.009*s.lace
    if s.index==1:
        gap = _bell((wave-.37)/.174)+_bell((wave-.89)/.242)
        gap += .44*_bell((wave+.117)/.12)
    else:
        gap = _bell((wave+.027)/.232)+_bell((wave-.826)/.255)
        gap += .81*_bell((wave+.772)/.289)
    s.depth *= 1.-.95*_smooth(gap)
    s.depth *= .35+.65*_smooth((s.relative_height+834)/854)


def _warm_haze(s):
    if s.index != WARM_PATCH:
        return
    sunlit = _bell((s.u+.073)/.166)*_bell((s.relative_height+380-525*s.u)/484)
    s.warm += .78*sunlit*_smooth(.78+.21*s.breakup+.245*s.noise(3180,124))
    s.depth += .65*s.warm


def _filament(s):
    """Strands resolving one by one out of a smeared layer of ice."""
    lo,hi,_,level,lean,strength=THREAD[s.index]
    x=(2*s.u-hi-lo)/(hi-lo)
    z=s.z[:,None]-level-lean*x-.44*s.tide-.35*s.eddy
    edge=_smooth((1.-abs(x))/.57)
    # The shear pulls one end out to a fine point. Narrow drifting windows.
    width=(109+166*edge)*(1.-.58*x)
    cloudlets=s.noise(1883,113) + .38*s.noise(608,68)
    shred=_smooth(.66+.35*s.breakup+.21*cloudlets+.08*s.lace)
    s.depth += strength*_bell(z/width)*edge*shred
    if s.index in FORK:
        fork=z+153+545*x-.18*s.tide
        if s.index==1:
            # This fork passes above a clear slot in S5. Keep a gap to
            # the right of the high crown as downdrafts pull the ice apart.
            fork += 91*s.breakup + 353*_bell((x-.29)/.243)
            s.depth *= 1.-.51*_bell((x-.32)/.096)
        split=_smooth(.61+.53*cloudlets-.31*s.breakup)
        s.depth += .57*_bell(fork/(width*.64))*edge*split*_smooth(.94+x)
        s.depth *= 1.-.79*_bell((x-.21)/.14)*_smooth(.42+s.breakup)
    else:
        s.depth *= 1.-.86*_bell((x-.26)/.12)
    # Flecks pulled further than the leading tongue.
    fibres=_bell((z-128+158*x)/332)*_smooth(.16+.54*cloudlets+.11*s.lace)
    s.depth += .69*fibres*edge
    if s.index==5:
        # Ice advected westward from a shallow hook. A narrow fork
        # breaks off, splitting from the lower condensation line.
        hook = z-338*_bell((x+.202)/.303)-.51*s.eddy
        s.depth += 1.42*edge*_bell(hook/217)*_smooth(.72+.41*cloudlets)
        s.depth *= .28+.72*_smooth(.55+.45*s.breakup+.27*cloudlets)
        s.depth *= 1.-.85*_bell((x+.431+.043*s.breakup)/.108)
        slot = _smooth((.45-x+.06*s.breakup)/.32)*_smooth((x+.08+.05*cloudlets)/.18)
        s.depth *= 1.-.94*slot
    if s.index==1:
        # A gap in the strand lets the lower head rise against warm air.
        s.depth *= 1.-_smooth(1.46*_bell((x+.19+.018*s.lace)/.412))
        s.depth *= 1.-.79*_bell((x-.626)/.146)*_smooth(.75+.53*s.breakup)


# A stream of cirriform ice has an origin, a bend, a denser central shaft
# and a tip torn into fibres. Work in the section itself so the breaks
# follow the weather in the view, the wing reflection and the other shots.
# Each trace is (west, east, altitude ASL at each end, bow, half-width,
# depth). The outer two traces at 02 diverge over the low copper opening.
TRACES = {
    0: ((-.84, -.14, 5430, 5120, 124, 94, 1.47),
        (-.58,  .32, 4900, 5120, -54, 66, 1.08)),
    1: ((-.96, -.60, 5680, 6050, 105, 108, 1.02),
        (-.915,-.722,5460, 5780,-104, 80, .86),
        (-.838,-.67, 6090, 6420, 73, 77, 1.09),
        (-.49, -.201,6270, 6050,-136, 93, 1.08)),
    5: ((-.673,-.139,4790, 5375,-151, 118, 1.13),
        (-.451, .358,5470, 5660, 119, 105, 1.36),
        (-.046, .698,5300, 4860, -81, 86, 1.31)),
}


def _traces(s):
    """Broken, tapering strands in the same high sheared layer."""
    s.depth *= .66
    bends = .26*s.tide + .27*s.eddy
    flow = s.noise(1870,166)+.36*s.noise(495,88)+.18*s.lace
    for k, (west,east,z0,z1,sag,radius,depth) in enumerate(TRACES[s.index]):
        t = np.clip((s.u-west)/(east-west),0.,1.)
        tip = _smooth(t/.33)*_smooth((1.-t)/.39)
        axis = z0+(z1-z0)*t+4.*sag*t*(1.-t)
        head = t if k%2 else 1.-t
        profile = radius*(.27+.51*tip+.86*head)
        z = (s.z[:,None]-axis-bends-15*flow)/profile
        air = _smooth(.88+.17*s.breakup+.24*flow+.08*s.lace)
        fibres = .46*_bell((z+1.32+.55*head)/.59)*_smooth(.36+.5*flow)
        s.depth += depth*tip*(_bell(z)*air+fibres)
    # Little folds crossing the outflow give broken, luminous gaps. Keep
    # one sharp section of shaft with softer ice falling out beneath it.
    cleft = {0:(-.171,.111), 1:(-.81,.037), 5:(.17,.119)}
    u,r=cleft[s.index]
    shear = (s.z[:,None]-THREAD[s.index][3])*.9/s.radius
    cut = _bell((s.u-u+shear+.22*r*flow)/r)
    s.depth *= 1.-.84*_smooth(1.41*cut)
    s.depth *= .32+.68*_smooth(.79+.35*s.breakup+.25*flow+.12*s.lace)
    s.warm += .21*_smooth(.65-.59*flow+.17*s.breakup)


def _erosion(s):
    """Dry air entering the west face, with light reaching under the cap.

    A warm opening is visible through the overhanging anvil. Continue the
    shelf past that opening, broken into scud along its evaporating edge.
    """
    u=s.u
    z=s.h-.26*s.eddy-.18*s.tide
    flow=s.noise(1740,190)+.51*s.noise(635,137)
    if s.index==1:
        # Copper cuts in from the west. One deeper hollow just behind
        # the nose of the shelf and a thinner one in the upper outflow.
        low = _bell((u+.739-.000049*z+.012*flow)/.087)
        lip = _bell((u+.61)/.20)
        slot = _bell((z-598-498*(u+.58)+45*flow)/314)
        air = _bell((u+.48)/.128)*_bell((z-283-1140*(u+.48)+23*flow)/216)
        s.depth *= 1.-.975*_smooth(1.43*lip*slot+air+low)
        # The warm scatter is confined to air sheltered under the ledge.
        leak = _bell((u+.536)/.112)*_bell((z-419-893*(u+.48))/335)
        s.warm += .56*leak*_smooth(.88+.23*flow)
        s.depth += .27*leak
        # Sheltered dry air eats into two lower faces, leaving the long
        # low tongue intermittently separated from the upper shelf.
        gap = _bell((u+.689)/.213)*_bell((z+19+19*flow)/156)
        gap += _bell((u+.287-.000041*z-.012*flow)/.105)*_bell((z+348)/893)
        s.depth *= 1.-.96*_smooth(1.33*gap)
        # The upper edge of a flattened cap. Secondary wisps thin towards
        # its wind-torn tip, with the lee side dropping away beneath them.
        x = (u+.534)/.192
        run = _smooth((1.-abs(x))/.50)
        d = z-998-148*x-103*x*x-37*flow
        s.depth += 1.42*run*_bell(d/(141+72*run))*_smooth(.84+.31*flow)
        s.depth += .87*run*_bell((d-286+124*x)/107)*_smooth(.59+.38*flow)
        s.depth += .78*_bell((u+.757)/.175)*_bell((z+188+328*(u+.72))/90)*_smooth(.65+.41*flow)
        # A deeper notch in the underside of the overhang.
        notch = _bell((u+.518-.000047*(z-740)+.006*flow)/.032)
        s.depth *= 1.-.83*_smooth(notch*1.28*_bell((z-756)/456))
    elif s.index==0:
        # Keep the two independent islands. Wind gets in just beneath
        # the eastern island to expose narrow flecks of light beneath ice.
        gap = _bell((u-.231+.035*s.breakup)/.164)*_bell((z-558)/335)
        slit = _bell((u+.429)/.255)*_bell((z-110-163*(u+.53)+24*flow)/132)
        s.depth *= 1.-.94*_smooth(1.17*gap+slit)
        tuft = _bell((u+.561)/.122)*_bell((z-556-162*(u+.59))/239)
        s.depth += 1.17*tuft*_smooth(.68+.36*flow+.2*s.breakup)
        s.warm += .29*slit
        # Flecks of the raised western lip hang clear of the darker body.
        under = _bell((u+.596)/.235)*_bell((z-405-185*(u+.47)+18*flow)/106)
        s.depth *= 1.-.84*under
        torn = _smooth((u+.884)/.184)*_smooth((-.39-u)/.241)
        s.depth += 1.45*torn*_bell((z-793-380*(u+.5)-37*flow)/133)*_smooth(.8+.27*flow)
        s.depth += .75*torn*_bell((z-977-249*(u+.5)-21*flow)/77)*_smooth(.39+.33*flow)
        s.warm += .22*under
        # A folded lip throws one last strand out over the west island.
        # The east end opens to the copper below it.
        tear = _bell((u+.389+.018*flow)/.079)*_bell((z-393)/483)
        s.depth *= 1.-.86*_smooth(tear*1.23)
        roll = z-1170-342*(u+.46)+39*flow
        s.depth += 1.38*_bell((u+.648)/.192)*_bell(roll/104)*_smooth(.77+.32*flow)
        # The eastern island breaks where the rising air meets the jet.
        # A wisp lifts out of it to the west, separated by transmitted light.
        shear = u-.413-.000083*(z-690)+.017*flow
        break_up = _bell(shear/.071)*_bell((z-745)/452)
        break_up += _bell((u-.747+.022*flow)/.15)*_bell((z-933)/313)
        s.depth *= 1.-.98*_smooth(break_up*1.39)
        wind = z-1223-662*(u-.512)-24*flow-.32*s.eddy
        crest = _bell((u-.435)/.273)
        s.depth += 1.36*crest*_bell(wind/121)*_smooth(.64+.35*s.breakup+.28*flow)
        s.depth += .78*crest*_bell((wind-187+548*(u-.334))/92)*_smooth(.47+.42*flow)
        trail = _bell((u-.714)/.2)*_bell((z-557+973*(u-.661)-27*flow)/156)
        s.depth += 1.08*trail*_smooth(.68+.38*flow)
        # A thin sheared remnant below the warm slot. The faster flow
        # above it pulls the dark body apart into a ragged fan.
        slit = z-629-440*(u-.59)-31*flow
        lee = _bell((u-.645)/.286)
        s.depth *= 1.-.87*_smooth(1.52*lee*_bell(slit/153))
        s.depth += .87*lee*_bell((slit+243+603*(u-.51))/89)*_smooth(.51+.36*flow)
        s.warm += .19*lee*_bell((slit-105)/181)*_smooth(.64+.29*flow)


# Local overturning lobes. Position on front, centre ASL, horizontal and
# vertical radii in metres, optical depth. Two isolated updrafts stand out
# above the scud, with several much smaller remnants close to the decks.
LOBES = {
    0: ((-.572,4490,852,253,1.19),(-.502,4610,457,204,1.02),
        (.536,4790,1025,166,.72),(.588,4930,1011,254,1.04),
        (.645,5050,377,159,.78)),
    1: ((-.408,6095,1114,673,2.17),(-.392,6195,486,386,1.32),
        (-.452,5830,924,284,1.45),(-.366,5495,605,441,.86),
        (-.854,4860,907,310,1.19),(.145,5190,1403,442,1.21)),
    2: ((.471,6570,1179,404,1.54),(.508,6595,496,537,.73)),
    3: ((-.497,4950,2750,394,.96),(-.416,5034,823,591,1.03),
        (-.509,5510,1425,536,1.37),(-.53,5860,668,323,.94)),
    4: ((.359,6130,984,677,1.88),(.38,6400,575,446,1.32),
        (.303,5970,930,401,1.23),(.473,5780,719,342,.88),
        (-.351,5170,670,418,1.03),(-.318,5054,473,226,.72),
        (.281,5400,692,381,.82),(.323,6555,503,356,1.18),
        (.427,5930,380,554,.93)),
    5: ((.641,4610,1564,440,.97),(.57,4410,985,271,1.07),
        (-.419,4910,563,288,.61),(-.477,4690,948,285,.98)),
    6: ((-.412,3666,886,510,.99),(.61,4050,2095,212,.63)),
}


def _boil(s):
    """Break up a few upwind contours, keeping the more distant air soft."""
    # Each rising parcel folds the preceding one. Couple the distortion to
    # a common eddy field, so that neighbouring shoulders share their lean.
    wind = s.noise(860,535)+.35*s.noise(323,272)
    fine = s.noise(187,150)+.4*s.noise(103,104)
    motion = 84*wind+36*fine+17*s.lace
    b = np.zeros_like(s.depth)
    for k,(u,z,r,h,w) in enumerate(LOBES[s.index]):
        # Work on a small neighbourhood instead of processing a whole
        # 90 km front per detail.
        left,right = s.x.searchsorted((u*s.radius-2.4*r, u*s.radius+2.4*r))
        bottom,top = s.z.searchsorted((z-2.15*h,z+2.15*h))
        p = np.s_[bottom:top,left:right]
        dz = s.z[bottom:top,None]-z
        dx = s.x[None,left:right]-u*s.radius+.39*dz
        x = (dx + 1.15*s.eddy[p]+36*fine[p])/r
        t = (dz-motion[p])/h
        # Convex cauliflower shoulders, ragged outside, denser near the
        # ascending core. The smaller bubbles blend into the lower edge.
        skin = 1.-x*x-t*t
        side = -1. if k%2 else 1.
        for a,c,rx,ry in ((-.632,.342,.489,.516),
                          (.56,.586,.37,.363),
                          (.21,.78,.49,.425)):
            pocket = 1.-((x-side*a)/rx)**2-((t-c)/ry)**2
            skin = np.maximum(skin,.63*pocket)
        b[p] = np.maximum(b[p], w*_smooth(.09+1.86*skin)*_smooth(.98+.23*wind[p]+.18*s.lace[p]))
    s.depth += b


def _gaps(s):
    """Low stratified air beyond the anvil. Break up continuous dark runs."""
    i=s.index
    u = s.u
    z = s.relative_height
    if i==4:
        # The broken top of the rain column is pulled into an overhang.
        drift = .24*s.tide+.19*s.eddy+19*s.lace
        hood = s.h-1482-187*(u-.37)-drift
        reach = _smooth((u+.061)/.29)*_smooth((.408-u)/.137)
        s.depth += 1.31*reach*_bell(hood/(75+110*reach))*_smooth(.65+.36*s.breakup+.27*s.lace)
        s.depth += .81*reach*_bell((hood-317+601*(u-.056))/92)*_smooth(.53+.35*s.breakup)
        s.depth *= 1.-.97*_smooth(1.4*_bell((u-.139)/.178)*_bell((hood+448)/397))
        # One thin stream runs clear of the hook in the rising air.
        hook = _bell((u-.251-.014*s.breakup)/.093)
        s.depth *= 1.-.59*_smooth(hook*1.45*_bell((hood+108)/519))
        rim = _bell((u-.225)/.169)*_bell((hood-462+710*(u-.335))/122)
        s.depth += 1.07*rim*_smooth(.81+.23*s.breakup+.18*s.lace)
        # Two inlets in the broken shelf, to different heights.
        edge = u+.022*s.breakup+.01*s.lace
        pocket = _bell((edge+.05-.000069*z)/.156)*_bell((z+296)/971)
        pocket += _bell((edge+.474)/.125)*_bell((z+148)/598)
        s.depth *= 1.-.96*_smooth(pocket*1.41)
        # A little light through the centre of the lower deck.
        shelf = _bell((u+.68)/.306)
        band = s.h+151-319*(u+.655)-drift
        s.depth *= 1.-.93*_smooth(1.63*shelf*_bell(band/170))
        scud = _bell((u+.783)/.204)
        s.depth += .81*scud*_bell((band+340-560*(u+.67))/137)*_smooth(.61+.51*s.breakup)
        s.warm += .31*shelf*_bell(band/388)
        s.depth *= 1.-.81*_bell((u+.678+.022*s.lace)/.06)*_bell((band+170)/309)
    elif i==5:
        pocket = _bell((u-.31+.046*s.breakup)/.237)*_bell((z+129)/785)
        s.depth *= 1.-.91*_smooth(1.22*pocket)
    elif i in (3,6):
        pocket = _bell((u-.037+.07*s.breakup)/.347)
        s.depth *= 1.-.94*_smooth(pocket*1.29)


def _outflow(s):
    """Break the broad tops with a few shear layers at different depths."""
    u = s.u
    h = s.h - .43*s.tide - .28*s.eddy
    rag = _smooth(.62+.33*s.breakup+.24*s.lace)
    if s.high:
        # Ice behind the sixth front. Upper strands angle away from the
        # hooked lip, with a brief gap where clear air gets beneath it.
        z = s.z[:,None]-5320.-.27*s.tide-.32*s.eddy
        cut = _bell((u+.125+.000139*z+.022*s.breakup)/.201)
        s.depth *= 1.-.96*_smooth(1.62*cut)
        wing = _bell((u+.224)/.276)
        w = z-273.-1113*(u+.334)-27*s.lace
        s.depth += 1.56*wing*_bell(w/101)*rag
        s.depth += .82*wing*_bell((w+330+1660*(u+.265))/92)*rag
        s.depth *= 1.-.93*_bell((u-.014+.021*s.lace)/.084)
    elif s.index==5:
        # One shallow ridge with a westward trail. Light sifts through
        # the lee side rather than consistently outlining every billow.
        cap = _bell((u+.426)/.19)
        w = h-791.-1195*(u+.47)-34*s.lace
        s.depth += 1.39*cap*_bell(w/149)*rag
        slit = _bell((u+.519)/.192)*_bell((w+345+760*(u+.51))/181)
        s.depth *= 1.-.91*_smooth(1.47*slit)
        s.depth *= 1.-.61*_bell((u+.397-.000084*w)/.062)*_bell((h-986)/481)
    elif s.index==3:
        # Sunlit side of the panorama. One pressed-down outflow curling
        # away from a small rising cell, the lower shelf dissolving in dust.
        w = h-1028.-.34*s.eddy-840*(u+.56)
        cap = _bell((u+.61)/.251)
        s.depth += 1.18*cap*_bell(w/156)*rag
        pocket = _bell((u+.663+.014*s.lace)/.139)*_bell((w+576)/528)
        s.depth *= 1.-.97*_smooth(1.51*pocket)
        s.depth *= 1.-.83*_bell((u+.364-.000064*h+.022*s.breakup)/.094)
        s.warm += .27*_bell((u+.44)/.13)*_bell((w+248)/660)
    else:
        # A much softer sliver in the more distant air.
        w = h-1185.+526*(u-.24)-24*s.lace
        t = _bell((u-.39)/.564)
        s.depth += 1.94*t*_bell(w/146)*rag
        s.depth += 1.27*t*_bell((w+321+857*(u-.25))/118)*_smooth(.57+.39*s.breakup)
        s.depth *= 1.-.97*_smooth(1.29*_bell((u-.35-.000096*h+.039*s.breakup)/.179))


def _anvil(s):
    """The outflow thins and splits where dry air enters from below."""
    u = s.u
    h = s.h - 1430 - .30*s.tide - .48*s.eddy
    rags = _smooth(.61+.31*s.breakup+.23*s.lace)
    # Take light through the projecting lobe, preserving the ragged base
    # of the updraft behind it. Some ice still spills out to the west.
    tip = _bell((u-.241-.000045*h+.011*s.breakup)/.092)
    gap = _bell((h-87+703*(u-.32)+38*s.lace)/194)
    s.depth *= 1.-.95*_smooth(tip*(.76+1.08*gap))
    fork = _bell((u-.296)/.104)*_bell((h-167-2070*(u-.28)+21*s.lace)/119)
    s.depth *= 1.-.91*_smooth(1.38*fork)
    s.depth += .87*_bell((u-.17)/.169)*_bell((h+135-633*(u-.17))/105)*rags
    # A narrow updraft breaks the level underside. Dry air on the far
    # side lifts the smaller billow away from the dense lower deck.
    edge = u - .485 + .000043*(h+595) + .014*s.breakup
    split = _bell(edge/.056)*_bell((h+653-1390*edge)/521)
    s.depth *= 1.-.83*_smooth(split*(1.17+.19*s.lace))
    s.warm += .11*split
    s.warm += .22*gap*tip


def _virga(s):
    if s.index != RAIN:
        return
    # Follow falling drops back to a broken edge. The lower wind carries
    # the veil west, spreading and twisting it as the drops evaporate.
    drop = (503.-s.h)/2290
    drift = (313*drop+1360*drop**2+118*s.noise(2630,815)
             +307*drop*s.noise(1230,1162)+.89*s.eddy)
    dx = (s.u-.376)*s.radius + drift
    strength = (.74+.28*s.noise(1930,1310)+.21*s.noise(495,1180)
                +.09*s.noise(192,840))
    rows,cols = strength.shape
    u = np.clip(np.arange(cols)+drift/s.spacing[0],0,cols-1.001)
    i,j = u.astype(np.int32),np.arange(rows)[:,None]
    streak = (i+1.-u)*strength[j,i]+(u-i)*strength[j,i+1]
    core = _bell((dx+370)/(1670+1033*drop))
    spray = _bell((dx-1610-729*drop)/905)
    # The dense centre falls further than the edges. Let wind comb out
    # thin streaks into the dry air before they reach the bottom.
    fade = _smooth(1.20-drop+.18*core+.095*s.breakup+.05*s.lace)
    fall = (core+.59*spray*fade)*fade*_smooth(.39+4*drop)
    # A denser wisp just inside the windward side of the veil.
    plume = _bell((dx+1121+1240*drop)/714)
    fall += .37*plume*_smooth(.21+drop*3)*fade**2
    # An intermittent curtain of rain fans out as it evaporates. Soften
    # the lee edge with light coming through this thinner air column.
    rag = _smooth(.79+.29*s.noise(1270,610)+.23*s.breakup)
    spill = _bell((dx-1268+1545*drop*drop)/(812+916*drop))
    haze = spill*_smooth(.52+3.1*drop)*fade*rag
    s.depth += np.maximum(0.,streak)*fall*(.57+.64*rag)+.26*haze
    strand = _bell((dx-42+467*drop)/(295+147*drop))
    s.depth += .37*strand*_smooth(3.*drop)*_smooth(1.49-drop+.19*s.lace)
    s.warm += .018*fall*_smooth(.42+.46*streak)+.185*haze


def _stir(s):
    """Sheared eddies lift ragged fragments from a dissolving edge."""
    rng = np.random.default_rng(FRAY_SEED + 23*s.index + int(s.high))
    def noise(x,z):
        return _noise(rng,s.x,s.z,x,z)
    # A horizontal shear over a couple of km is broken by smaller currents.
    # Stir density, then take sunlight through the distorted section.
    dx,dz = s.spacing
    x = (473*noise(1820,423) + 159*noise(691,215) + 47*noise(229,107))/dx
    z = (104*noise(836,536) + 43*noise(347,237) + 21*noise(106,91))/dz
    h,w = s.depth.shape
    u = np.clip(np.arange(w)+x,0,w-1.001)
    v = np.clip(np.arange(h)[:,None]+z,0,h-1.001)
    i,j = u.astype(np.int32),v.astype(np.int32)
    p,q = u-i, v-j
    def sample(a):
        lower = a[j,i]*(1.-p)+a[j,i+1]*p
        upper = a[j+1,i]*(1.-p)+a[j+1,i+1]*p
        return lower*(1.-q)+upper*q
    # In the ice plumes, most of the wind is along the strand.
    amount = .27 if s.high else .43
    def stir(a):
        return (1.-amount)*a+amount*sample(a)
    fray = .64*noise(2014,128)+.37*noise(586,136)+.19*noise(183,69)
    openings = 1.-.52*_smooth(fray-.18)
    s.depth = stir(s.depth)*openings
    s.warm = stir(s.warm)


def _scatter(s):
    """The upper and eastern edges catch some of the remaining skylight."""
    # Oblique optical depth looking up toward the sun. Sideways transport
    # goes east by 458 m for every km climbed. Dust softens the last light.
    shield = np.zeros_like(s.depth)
    slope = base.SUN_RAY.x/base.SUN_RAY.z
    for k in (90.,220.,405.,620.,887.,1225.):
        du = round(slope*k/STEP_X[s.index])
        dv = round(k/STEP_Z[s.index])
        shield[:-dv] += np.roll(s.depth[dv:],-du,1)
    sky = np.exp(-.47*shield)
    ridge = .14*_smooth(s.relative_height/1340+.47)+.59*sky
    return np.clip(.23+ridge+.072*s.breakup+.03*s.lace,0,1)


def _section_image(i, name, high):
    """RGB holds column opacity, directional scattering and warm return."""
    s = _Section(i,high)
    if high:
        _filament(s)
        _traces(s)
    else:
        _shelf(s)
        _cloud(s)
        _dust(s)
        _dry_slots(s)
        _warm_haze(s)
        if i in (0,1):
            _erosion(s)
        _gaps(s)
        _boil(s)
        if i == RAIN:
            _anvil(s)
    if i in (3,5,6):
        _outflow(s)
    _stir(s)
    if not high:
        _virga(s)
    # Optical depth to coverage. The margin always reaches unit transmission.
    lo,hi,bottom,top = _bounds(i,high)
    mask = _smooth(np.minimum(s.u-lo,hi-s.u)/.107)
    mask = mask*_smooth((s.z[:,None]-bottom)/456)*_smooth((top-s.z[:,None])/390)
    opacity = 1.-np.exp(-OPTICAL_DEPTH*np.maximum(s.depth,0.))
    # A small penumbra on the outside of each cloud, filtered through the
    # intervening air. Preserve an occasional sharper edge inside the layer.
    veil = opacity
    for axis in (0,1,0,1):
        veil = .45*veil + .275*(np.roll(veil,1,axis)+np.roll(veil,-1,axis))
    # The contour where rising air condenses can stay fairly crisp even
    # at this range. Keep the dust base and lee edges much softer.
    if high:
        sharper = .77
    else:
        sharper = _smooth(.47+.36*s.breakup+.51*_smooth(s.relative_height/511))
        sharper *= _smooth((s.relative_height+227)/673)
    edge = _smooth((opacity-.14)/.56)
    opacity = mask*(.86*veil+.14*opacity+.56*sharper*(edge-veil))
    opacity = np.clip(opacity,0.,1.)
    scatter = _scatter(s)
    if not high:
        # Low copper skylight in the upwind margins, warm along one side.
        fringe = scatter * scatter * _smooth(1.-s.depth*.77)
        s.warm += .17*fringe*_smooth(s.relative_height/650)
        # Forward scatter on the sunward side of an exposed lip, fading
        # out under the overhang and across its less dense western face.
        feather = _smooth((s.relative_height-80)/864)
        s.warm += .23*feather*_smooth(2.45*scatter-1.26)*_smooth(1.85*s.depth)
        # More scattered light reaches exposed shoulders. Compare
        # transmission once more 257 m toward the bright eastern sky.
        side = _smooth((s.relative_height+130)/940)
        light = _smooth(2.34*scatter-.89)
        sunward = np.roll(opacity,-round(257/STEP_X[i]),axis=1)
        relief = _smooth(.43+1.65*(opacity-sunward))
        s.warm += .31*side*light*relief*_smooth(1.65*opacity)
        # Vaporising rags receive a trace of golden scatter on the low
        # side, where red sunlight has been filtered through more dust.
        s.warm += .083*(1.-side)*_smooth(.34+.46*s.breakup)*light
        scatter *= .86+.18*light
        if i==0:
            # Suppress the bright line along the whole exposed island.
            # Just the high, thin edge and the rising lobe catch the light.
            shade = _smooth((s.u-.04)/.34)*_smooth((1173-s.h+.45*s.eddy)/402)
            s.warm *= 1.-.51*shade
            scatter *= 1.-.18*shade
        if i==5:
            s.warm *= 1.-.72*_bell((s.u+.422)/.148)
    # Force the last half-texel clear even if the sampling step is changed.
    opacity[[0,-1],:] = 0.
    opacity[:,[0,-1]] = 0.
    rgba = np.stack((opacity,scatter,np.clip(s.warm,0.,1.),np.ones_like(opacity)),axis=2)
    nz,nx = opacity.shape
    im = bpy.data.images.new(name,width=nx,height=nz,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.update()
    im.pack()
    return im


def _optics():
    """One transfer function for all layers. No terrain fade at this height."""
    t = bpy.data.node_groups.new('RIM_Transfer','ShaderNodeTree')
    t.interface.new_socket(name='Density, scatter, warmth',in_out='INPUT',socket_type='NodeSocketColor')
    t.interface.new_socket(name='Air',in_out='OUTPUT',socket_type='NodeSocketShader')
    def put(a,b):
        if isinstance(a,bpy.types.NodeSocket):
            t.links.new(a,b)
        else:
            b.default_value=a
    def node(ty,col,row,*inputs,label=None):
        n=t.nodes.new(ty if ty.startswith('Node') else 'ShaderNode'+ty)
        n.location=(240*col,280*row)
        if label: n.name=n.label=label
        for j,v in enumerate(inputs): put(v,n.inputs[j])
        return n
    def op(code,col,row,*a):
        n=node('Math',col,row,*a)
        n.operation=code
        return n.outputs[0]
    def ramp(label,col,row,value,lo,hi,x=0.,y=1.):
        n=node('MapRange',col,row,value,lo,hi,x,y,label=label)
        n.interpolation_type='SMOOTHSTEP'
        return n.outputs[0]
    a=node('NodeGroupInput',0,3)
    density,scatter,warm=node('SeparateXYZ',1,3,a.outputs[0]).outputs
    f=base.field(t)
    f.location=(0,0)
    day=f.outputs['Partial']
    distance=f.outputs['Distance']
    far=f.outputs['Range']
    pos=node('NewGeometry',0,1.9).outputs['Position']
    z=node('SeparateXYZ',1,1.9,pos).outputs['Z']
    slope=op('DIVIDE',2,2,z,far)
    rel=op('ADD',3,2,slope,math.sqrt((1+base.ALT/base.R)**2-1.))
    top=ramp('Leave the cream open',4,2,rel,.0107,.0143,1.,0.)
    low=ramp('Merge with shadow',4,.8,rel,-.025,-.005)
    fog=ramp('Range softening',4,-.4,far,145000.,328000.,.943,.555)
    # Low cloud contrast is veiled by dusty intervening air in partial
    # daylight, especially where several bodies overlap close to the sand.
    dust=ramp('Through low dust',4,4,rel,-.009,.003,.85,.07)
    clarity=op('MULTIPLY_ADD',5,4,dust,op('MULTIPLY',3,4,day,-1.),1.)
    weight=op('MULTIPLY',5,2,top,low)
    apparent=op('MULTIPLY',5,3,clarity,density)
    alpha=op('MULTIPLY',6,3,apparent,op('MULTIPLY',6,2,weight,fog))
    tr=node('BsdfTransparent',8,3,op('SUBTRACT',7,3,1.,alpha))
    # Combine transmitted light with the small amount scattered back to us.
    # Charcoal and faint blue shadows; dusty, warmer lobes looking east.
    sun=ramp('Remaining skylight',1,-1,distance,0.,215000.,.29,.95)
    incident=op('MULTIPLY_ADD',2,-1,sun,day,op('MULTIPLY',1,-2.25,sun,.062))
    color=node('MixRGB',3,-1.6,incident,(.008,.012,.019,1.),(.224,.172,.138,1.))
    tint=node('MixRGB',5,-1.7,warm,color.outputs[0],(.294,.122,.050,1.))
    light=op('MULTIPLY_ADD',4,3,scatter,.85,.51)
    sh=node('Emission',8,.5,tint.outputs[0],op('MULTIPLY',7,1.3,alpha,light))
    summed=node('AddShader',9,2,tr.outputs[0],sh.outputs[0])
    node('NodeGroupOutput',10,2,summed.outputs[0])
    return t


def _material(name,section,transfer):
    m=bpy.data.materials.new('RIM_EMIT_'+name)
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    t=m.node_tree
    t.nodes.clear()
    source=t.nodes.new('ShaderNodeTexImage')
    source.image=section
    source.extension='EXTEND'
    source.location=(-460,0)
    group=t.nodes.new('ShaderNodeGroup')
    group.node_tree=transfer
    group.width=230
    group.location=(-100,0)
    out=t.nodes.new('ShaderNodeOutputMaterial')
    out.location=(210,0)
    t.links.new(source.outputs['Color'],group.inputs[0])
    t.links.new(group.outputs[0],out.inputs[0])
    return m


def _bank(c,i,transfer,high=False):
    """An open swath following the Earth and the front's varying depth."""
    name=('Ice_' if high else 'Front_')+'%02d'%(i+1)
    x,y,w=base.SHELVES[i]
    xmin,xmax,bottom,top=_bounds(i,high)
    vx,vy=WIND[i]
    if high:
        y+=THREAD[i][2]
        vx-=6.
        vy+=1.4
    nx,nz=math.ceil((xmax-xmin)*w/455.),6
    coords,uv,faces=[],[],[]
    for j in range(nx+1):
        f=xmin+(xmax-xmin)*j/nx
        u=j/nx
        dx=f*w
        dy=SLOPE[i]*dx + 1.65e3*math.sin(dx/6500.)+570.*math.sin(dx/2670.)
        for k in range(nz+1):
            h=bottom+(top-bottom)*k/nz
            v=k/nz
            north=y+dy+(h-LEVEL[i])*.24
            assert base.RIM_Y[0]<north<base.RIM_Y[1]
            coords.append((x+dx,north,h))
            uv.append((u,v))
            if j*k:
                q=len(coords)-1
                faces.append((q-nz-2,q-1,q,q-nz-1))
    mesh=bpy.data.meshes.new('RIM_'+name)
    mesh.from_pydata([base.geo(*p) for p in coords],[],faces)
    mesh.update()
    uvs=mesh.uv_layers.new(name='RIM_East_Altitude')
    uvs.data.foreach_set('uv',np.asarray(uv,dtype=np.float32)[np.asarray(faces)].ravel())
    ob=bpy.data.objects.new('RIM_'+name,mesh)
    c.objects.link(ob)
    ob.parent=base.earth()
    ob.visible_diffuse=ob.visible_shadow=ob.visible_volume_scatter=False
    section=_section_image(i,'RIM_OpticalDepth_'+name,high)
    mesh.materials.append(_material(name,section,transfer))
    _drift(ob,i,coords,vx,vy)
    _roll(ob,i,coords,high)


def _drift(ob,i,coords,vx,vy):
    """A weak vertical wind shear below the east winds at flight level.
    One key 150 s back is sufficient. Curvature error of the interpolation is
    well below a pixel, even across the ellipses between the shots.
    """
    ob.shape_key_add(name='RIM_Contact')
    key=ob.shape_key_add(name='RIM_Easterly')
    ob.data.shape_keys.name=ob.name+'_Shear'
    key.slider_min=-.25
    key.slider_max=1.25
    for v,(x,y,h) in zip(key.data,coords):
        height_km=(h-LEVEL[i])/1000
        dx=(vx+SHEAR_PER_KM[0]*height_km)*base.T0['S1']
        dy=(vy+SHEAR_PER_KM[1]*height_km)*base.T0['S1']
        v.co=base.geo(x+dx,y+dy,h)
    base.animate(key,'value',lambda t:t/base.T0['S1'],32)


def _roll(ob,i,coords,high):
    """A curl in an ice plume, or the overturning edge of one updraft.

    The moving observer supplies most of the drift. Wind at the updraft
    increases the westward speed of the high droplets, then the lee
    margin subsides. Store just the local offset from the C2 shape.
    """
    if not high and i not in HIGH and i!=0:
        return
    cx,_,width=base.SHELVES[i]
    if high:
        u,asl={0:(-.24,5110),1:(-.783,5790),5:(.038,5350)}[i]
        radius=4620.
        vertical=850.
        duration=26.
        start={0:4.,1:-7.,5:-4.}[i]
        lift=84.
    elif i==0:
        u,asl=.585,4850.
        radius=1380.
        vertical=750.
        duration=14.
        start=3.
        lift=132.
    else:
        u,asl=(-.407,6210) if i==1 else (.363,5980)
        radius=1830.
        vertical=1410.
        duration=17. if i==1 else 13.
        start=1. if i==1 else -3.
        lift=183.
    key=ob.shape_key_add(name='RIM_Ice_curl' if high else 'RIM_Thermal')
    key.slider_min=-1.5
    key.slider_max=1.5
    # A rise above the core and a weaker return along the trailing edge.
    for v,(x,y,h) in zip(key.data,coords):
        a=(x-cx-width*u)/radius
        b=(h-asl)/vertical
        core=math.exp(-a*a-.9*b*b)
        lee=math.exp(-.75*(a+1.74)**2-1.27*(b+.17)**2)
        z=lift*(core-.63*lee)
        dx=-lift*(.66+b)*core-.79*lift*lee
        if not high and i==RAIN:
            # The lower curtain fans west beneath the rising head.
            rain=math.exp(-.55*(a+.25)**2-((h-3550)/970.)**2)
            dx-=113.*rain
            z-=68.*rain
        v.co=base.geo(x+dx,y,h+z)
    # One short part of a longer-lived thermal. Offsets vanish at contact
    # even though the air is still moving through it.
    def growth(t):
        return math.tanh((t-start)/duration)+math.tanh(start/duration)
    base.animate(key,'value',growth,12)


def build():
    """Build after base.build_base(), before the common shot setup."""
    c=bpy.data.collections.new('RIM')
    bpy.context.scene.collection.children.link(c)
    transfer=_optics()
    for i in range(N_CLOUDS):
        _bank(c,i,transfer)
        if i in THREAD:
            _bank(c,i,transfer,True)
