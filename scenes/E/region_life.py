"""Flight 376 / LIFE. Suspended dust between the Sahara and the cloud bases.

Five curved surfaces carry column densities in the moving earth frame. The
long structures are in wind coordinates, the small ones travel within them.
The core and dispersed silt shear separately within one optical depth.
LIFE_EMIT_Suspended integrates extinction and airlight on the same ray.
No dependence on a particular lens, frame handler, cache or image.

Broad gaps and the initial uplift are sampled on the mesh. Long striae
follow the bent currents, loose silt crosses those currents, and the fine
fringes shear in metres, independent of the stretching of the mesh.
"""
from math import cos, sin, radians
import bpy
import numpy as np
import base

# Same order as base.DUST. Each fetch has an optical depth multiplier,
# a plan axis in degrees north of east and two NE wind components in m/s.
SEED = 19730630
NU, NV = 146, 100
U_EXT, V_EXT = 1.241, 1.365
COLUMN_SCALE = 1.0
AIRLIGHT_GAIN = 1.0
SLIP_KM_S = (.0046,.00185,0.)
# Scene-linear scattered radiance. The ambient component of the western
# shadow is independent of ore colour. The light from the east reveals it.
MINERALS = ((.427,.388,.331,1.), (.669,.431,.155,1.))
SHADOW = (.055,.089,.159,1.)
TWILIGHT = ((.021,.016,.016,1.), (.043,.033,.025,1.))
WESTERN_TOWER = 0
NEAR_LIFT = 306.      # metres above the mean plane of the northern lobe
NEAR_SWING = 1.04     # deflection of the hooked tip in plan radii
EAST_SCATTER = .098   # last contribution to daylight weight in the east
VALLEY_BEND = 12.75   # degrees of veer at the far downstream end
VALLEY_LIFT = 410.    # metres above the unperturbed valley surface
SILT_VEER = -37.      # relative rotation of texture coordinates, degrees
# Within a single slant column there is older dust below the broken top.
# Core and dispersed weights, along/across diffusion lengths and wind
# offsets, in the local wind coordinates of each fetch (metres).
MIXING = (
    (.96, .92, 2220., 1820., -1530., 610.),
    (.98, .84, 1450., 1140., -1360., -1180.),
    (.91, .74, 2170., 1910., -1840., 720.),
    (1., 0., 0., 0., 0., 0.),
    (.88, .78, 2080., 1680., -810., -1420.),
)
FETCHES = (
    ('Western',     .168, 27., 8.4, 4.5),
    ('NearSand',    .205,  5., 9.2, 5.7),
    ('Valley',      .112, 31., 7.1, 5.1),
    ('LowForeland', .153, 34., 8.7, 5.2),
    ('FarFlats',    .089, 12., 6.3, 3.5),
)
# Each entry is (fetch, along, across, reach, width, shear, loading).
# Lengths in local plan radii. +along is upwind, +across to the left.
OCHRE = ((0,.58,-.255,.44,.41,-.07,.75), (1,-.30,.57,.69,.54,.33,.81))
STREAMERS = ((0,.01,.23,.93,.164,-.16,.53), (2,-.47,.18,.93,.24,-.42,.50),
             (4,.32,-.36,.78,.42,-.12,.46))
VEILS = ((0,-.30,.02,.56,.46,.38,.54), (2,-.88,.38,.41,.62,-.31,.95),
         (3,.08,-.18,.52,.54,-.32,.60), (4,-.34,.13,.59,.51,.17,.39))
COMBS = ((0,-.13,-.18,.46,.062,.16,.28), (0,-.11,-.31,.55,.079,.30,.26),
         (1,-.32,.75,.46,.133,.45,.45), (2,-.34,.24,.56,.084,-.08,.26),
         (3,.41,.31,.54,.182,.08,.38), (4,.25,-.06,.58,.125,-.48,.32))
CHANNELS = ((0,-.22,.02,.48,.145,.36,.96), (1,.08,.32,.50,.166,-.28,.98),
            (2,-.22,-.11,.63,.123,-.11,.93))
BROWS = ((1,-.58,.45,.23,.53,-.37,.43), (2,-.94,.38,.19,.53,.44,.41))
HOLES = ((0,.25,-.35,.18,.26,-.75,.95), (2,-.76,-.04,.12,.25,.44,.88),
         (2,-.05,.31,.17,.21,.65,.98))
EDDY = ((2,-.34,.21,.27,.30,-.48,.24),)
LOFTED_SILT = ((2,-.84,.78,.50,.46,-.75,.68),)
WAVES = ((1,-.38,.19,.57,.34,-.24,.22), (2,-.38,-.33,.52,.21,.28,.31))
SEDIMENT = ((1,-.28,.41,.44,.089,-.53,.28), (2,-.39,-.26,.44,.076,-.29,.23),
            (3,.23,.51,.54,.102,.18,.22))
WISPS = ((0,.55,-.42,.42,.048,-.31,.21), (2,-.22,.48,.62,.044,-.14,.19),
         (3,.27,.64,.36,.064,.39,.27))
# Two strands parting from one current, four tails getting lost in the sand.
SPLIT = ((2,-.30,.05,.31,.087,-.17,.21), (2,-.39,.02,.46,.070,.035,.31))
TAILS = ((0,-.46,.56,.51,.162,-.05,.28), (1,-.55,.90,.46,.29,-.26,.59),
         (2,-.84,-.13,.39,.18,-.43,.34), (3,.32,.65,.56,.28,.11,.49))

# A little differential advection. The cool return in the middle fetch bends
# the two parting strands. Arguments after the centre are two radii and a turn.
TURNS = (
    (0,.07,.17,.31,.47,.71), (0,.60,-.22,.27,.39,-.88),
    (1,-.28,.54,.33,.41,.76), (1,.36,.66,.39,.48,-.85),
    (2,-.31,.21,.41,.38,-.42), (2,-.76,.02,.20,.52,.45),
    (1,-.53,.66,.15,.29,-1.13), (2,-.18,-.16,.23,.36,.28),
    (3,.31,.28,.26,.59,.92), (3,.57,-.28,.24,.42,-.87),
    (4,-.35,-.17,.36,.52,.94), (4,.29,.26,.30,.65,-1.17),
)

# Dry entrainment in the most loaded parts of the fronts.
# These are soft low-density shoulders, separate from the deeper windows.
DRY = ((1,-.32,.64,.14,.26,-.69,.73), (2,-.31,.23,.135,.32,-1.27,.92),
       (3,.23,.46,.19,.25,.55,.72),
       (1,.11,.73,.125,.33,-1.1,.87), (4,-.095,-.10,.24,.64,.78,.98))

# The older dust comes through in the lee of the descending air. These
# intrusions reach different depths into the diffuse component. Keep the
# openings irregular, widely spaced, and partly filled by transported silt.
BREAKS = (
    (0,-.48,.26,.135,.24,-.85,.90), (0,.055,.39,.110,.29,.92,.74),
    (1,-.51,.29,.15,.33,1.31,.84),
    (2,-.458,.643,.085,.25,-1.15,.96),
    (3,.51,.15,.106,.22,-1.65,.79), (4,.59,.04,.142,.23,-.77,.90),
    (4,.137,-.04,.124,.38,1.36,.81), (4,-.332,-.428,.078,.275,1.15,.968))

# Suspended at different levels within a single light path. Entries are
# (fetch, along, across, length, girth, slope, bend, vertical optical depth).
# Lengths in local radii. Straight-line upwind distance controls dispersion.
TRACES = (
    (0,-.54,.109,.395,.119,.72,-.18,.063),
    (0,-.08,.431,.420,.065,-.51,-.11,.047),
    (1,-.41,.348,.407,.168,.28,.19,.110),
    (1,-.07,.176,.249,.068,.84,.16,.068),
    (2,-.46,.71,.205,.124,-.42,.084,.074),
    (2,-.35,.225,.227,.117,.60,-.21,.089),
    (2,-.265,-.158,.157,.060,.083,.13,.068),
    (3,.56,.30,.211,.132,1.11,-.12,.087),
    (3,.41,-.06,.319,.070,-.56,.12,.064),
    (4,-.38,.283,.264,.146,.065,-.19,.061),
    (4,.285,.218,.368,.123,.48,-.27,.050),
    (4,.613,-.31,.246,.084,.75,-.24,.061))

# Keep counts derived from the placement lists so one edit suffices.
COUNTS = dict(fetches=len(FETCHES), ochre=len(OCHRE), streamers=len(STREAMERS),
              cool_veils=len(VEILS), combs=len(COMBS), channels=len(CHANNELS),
              brows=len(BROWS), crosswind=1, holes=len(HOLES), split=len(SPLIT),
              tails=len(TAILS), cool_eddy=len(EDDY), waves=len(WAVES),
              sediment=len(SEDIMENT), minerals=len(MINERALS), wisps=len(WISPS),
              tower_window=1, dry_pockets=len(DRY), lofted_silt=len(LOFTED_SILT),
              mixed_wakes=sum(row[1]>0. for row in MIXING), near_break=1,
              entrained_traces=len(TRACES), downdrafts=len(BREAKS), upper_fork=2,
              low_opening=1, eddy_filament=1,
              lee_channels=4, crosswind_tongues=2)

def _ease(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)

def _noise(x,y,random):
    """Smooth seeded value noise, in units of one eddy."""
    i,j=np.floor(x).astype(int),np.floor(y).astype(int)
    r,s=_ease(x-i),_ease(y-j)
    grid=random.uniform(-1.,1.,(j.max()-j.min()+2,i.max()-i.min()+2))
    i-=i.min()
    j-=j.min()
    return (1.-s)*((1.-r)*grid[j,i]+r*grid[j,i+1])+s*((1.-r)*grid[j+1,i]+r*grid[j+1,i+1])

def _plume(u,v,spec):
    _,a,b,reach,width,slope,amount=spec
    d=(u-a)/reach
    # Elliptical cross-section opens to leeward.
    t=(v-b-slope*(u-a))/(width*(1.-.23*np.tanh(d)))
    return amount*np.exp(-(d*d+t*t))

def _features(i,u,v,specs):
    return sum((_plume(u,v,s) for s in specs if s[0]==i),np.zeros_like(u))

def _divergence(i,u,v):
    d=np.maximum(.015-u,0.)
    return sum((_plume(u,v+sign*(.46*d*d+.06*d),s)
                for s,sign in zip(SPLIT,(-1,1)) if s[0]==i),0.)

def _open_western_gap(x,y):
    """A broad clear patch around the FAR[0] footprint and its shadow."""
    cx,cy,_,_,rx,ry=base.FAR[WESTERN_TOWER]
    radius=np.sqrt(((x-cx+.22*rx)/rx)**2+((y-cy)/ry)**2)
    return .026+.974*_ease((radius-.90)/.97)

def _currents(i,s,t):
    # Backtrace through local eddies. Each rotation preserves area, so the
    # tracer filaments can curve, spread and recirculate without gaining mass.
    for j,x,y,p,q,turn in TURNS:
        if i!=j: continue
        dx,dy=(s-x)/p,(t-y)/q
        phase=turn*np.exp(-(dx*dx+dy*dy))
        c,r=np.cos(phase),np.sin(phase)
        s,t=x+p*(dx*c-dy*r),y+q*(dy*c+dx*r)
    return s,t

def _brows(i,s,t,peel,weather):
    # Dust rolls over at the leading end. A narrow rise followed by a
    # diffuse skirt closer to the ground, cut away by descending air.
    crest=_features(i,s,t,BROWS)
    broken=_ease(.71+.65*peel+.40*weather)
    return crest*broken

def _waves(i,s,t,weather,chop):
    # Two broad interrupted concentrations. The ripples caused by uplift
    # are at different angles to the wind in each fetch.
    waves=_features(i,s,t,WAVES)
    normal=t+.34*s if i==1 else t-.19*s
    bulge=.77+.23*np.sin(9.*normal-2.7*weather)
    return waves*bulge*_ease(.57+.98*weather+.41*chop)

def _trails(i,s,t,peel,chop):
    combs=_features(i,s,t,COMBS)
    ends=_features(i,s,t,TAILS)
    sediment=_features(i,s,t,SEDIMENT)
    thin=_features(i,s,t,WISPS)
    tracks=combs+sediment+_divergence(i,s,t)
    return (tracks*(.90+.23*chop)+thin*(.86+.34*peel)+
            ends*_ease(.66+.71*peel+.48*chop))

def _openings(i,x,y,s,t,peel,chop):
    # Scallop out channels and deeper windows. Leave room for projected
    # cloud shadows, even for a very oblique line of sight.
    channels=_features(i,s,t,CHANNELS)
    gaps=_features(i,s+.046*peel,t+.064*chop,HOLES)
    injection=_features(i,s+.023*chop,t+.071*peel,DRY)
    clear=(1.-channels)*(1.-gaps)*(1.-injection*_ease(.77+.31*chop-.39*peel))
    if i==0: clear*=_open_western_gap(x,y)
    return np.maximum(clear,0.)

def _high_silt(i,u,v,bend):
    # Fines from the older valley streamer survive the gaps below.
    # Taper the faintest tails to zero to avoid whole empty rows of quads.
    silt=_features(i,u,v+.086*bend,LOFTED_SILT)
    return silt*_ease((silt-.001)/.008)

def _disperse(i,a,b,mass,margin,clear,weather):
    # Approximate the shallow, better mixed part of the column by advecting
    # and spreading the original concentration along and across the current.
    # Work in the initial wind grid. Subsequent bending of the footprint
    # carries both components together and costs one transparent crossing.
    core,mix,du,dv,ou,ov=MIXING[i]
    if not mix:
        return mass,np.zeros_like(mass)
    dispersed=mass
    for axis,scale,sigma,offset in ((1,a*2*U_EXT/NU,du,ou),(0,b*2*V_EXT/NV,dv,ov)):
        span=int(np.ceil((2.8*sigma+abs(offset))/scale))
        delta=np.arange(-span,span+1)*scale
        w=np.exp(-.5*((delta-offset)/sigma)**2)
        w/=w.sum()
        dispersed=np.apply_along_axis(
            lambda row:np.convolve(row,w,'full')[span:span+len(row)],axis,dispersed)
    dispersed*=mix*margin*clear*(.95+.23*weather)
    return mass*core+dispersed,dispersed

def _near_break(u,v,peel,chop):
    # A descending tongue of cleaner air shears through the near plume.
    # Its lower edge trails a few kilometres into the next clear channel.
    d=u+.275-.18*(v-.65)+.062*peel+.042*chop
    notch=np.exp(-((d/.14)**2+((v-.80)/.29)**2))
    return 1.-.89*notch

def _entrain(i,u,v,weather,peel,chop,tau,ore,fraction):
    """Resolve air entering the column and the lees of the lifted streaks."""
    s=u+.034*peel+.017*chop
    t=v+.112*weather+.079*peel+.033*chop
    # Keep a little strain at the turn while the upwind side feeds the core.
    s,t=_currents(i,.5*(s+u),.5*(t+v))
    s,t=.45*s+.55*u,.48*t+.52*v+.037*peel
    gap=_features(i,s+.02*chop,t+.056*chop,BREAKS)
    lift=np.zeros_like(u)
    for j,x,y,p,q,angle,bow,load in TRACES:
        if i!=j: continue
        d=(s-x)/p
        lobe=t-y-angle*(s-x)-bow*d*d
        width=q*(1.-.37*np.tanh(1.7*d)+.17*chop)
        lift+=load*np.exp(-d*d-(lobe/width)**2)
    if i==1:
        # A last hole in the older, lower portion of the near streamer.
        # It trails into the existing opening behind the rising edge.
        x=u+.632+.043*peel+.013*chop
        y=v-.493-.91*x+.049*weather+.072*chop
        gap=np.maximum(gap,.81*np.exp(-((x/.149)**2+(y/.228)**2)))
    if i==2:
        # One loosely connected pair leaves the older high valley streamer.
        # The northern strand fans out and the southern one falls away.
        d=s+.238
        fan=np.maximum(0.,-d-.012)
        bend=.51+.093*peel-.45*d
        lift+=.102*np.exp(-((d+.060)/.137)**2-((t-bend-5.1*fan*fan)/.076)**2)
        lift+=.079*np.exp(-((d+.178)/.214)**2-((t-bend+3.04*fan*fan)/.054)**2)
        # A return current just below the high silt. Draw the faint
        # arc out on one flank, letting it die into the existing eddy.
        x=(u+.35+.011*chop)/.145
        y=(v-.185-.74*(u+.35)+.040*peel+.03*chop)/.323
        angle=1.81*np.exp(-.64*(x*x+y*y))
        cross=y*np.cos(angle)-x*np.sin(angle)
        dry=np.exp(-.98*x*x-((cross-.39)/.61)**2)
        tip=np.exp(-.62*x*x-((cross+.23)/.29)**2)
        gap=np.maximum(gap,.73*dry)
        lift+=.099*tip
    # No new footprint. Stronger mixing where a thread crosses older dust.
    lift*=_ease(tau/.024)*(.75+.49*_ease(.60+.83*peel-.52*chop))
    broken=_ease(.63+.44*weather-.49*peel+.68*chop)
    tau*=1.-gap*(.62+.38*broken)
    lift*=1.-.73*gap
    share=lift/np.maximum(tau+lift,.0001)
    fraction=fraction*(1.-.74*share)+.14*share
    # The older suspended fraction appears paler. Let the warmly coloured
    # compact streaks break through at different depths in the same field.
    ore=np.clip(ore+.32*share+.37*(tau-.06)-.32*fraction+.13*chop,0.,1.)
    if i==2:
        ore=np.maximum(0.,ore-.72*tip)
    return tau+lift*(1.-np.clip(tau/.43,0.,1.)),ore,fraction

def _lee(i,u,v,peel,chop,tau,ore,fraction):
    # Shallow dry air undercuts the denser crests on the lee side.
    # Leave the outer envelope and the window around FAR[0] in place.
    s=u+.015*chop
    t=v+.066*peel+.039*chop
    if i==0:
        # Disperse the western ribbon as it crosses the flats, carrying
        # only the windward wisps through a broad diagonal interruption.
        x=s+.19
        groove=np.exp(-((x/.22)**2+((t-.07-1.31*x)/.28)**2))
        tau*=.87-.53*groove
        fraction+=.19*(1.-fraction)*_ease((.42-u)/.85)
    elif i==1:
        # Extend the leeward notch into the thinner part of the wake,
        # where the shadow of the small broken bank falls on the sand.
        x=s+.66
        tau*=1.-.59*np.exp(-((x/.15)**2+((t-.19-.87*x)/.255)**2))
    elif i==2:
        # Warmer dust lifts into the cool return flow. A darker pocket
        # separates the two paths where the current folds back on itself.
        x=(s+.422)/.132
        y=t-.277+.126*x-.087*x*x
        dry=np.exp(-(.91*x*x+((y-.035)/.153)**2))
        rim=np.exp(-(.63*(x-.26)**2+((y+.112)/.070)**2))
        plume=np.exp(-(((s+.357)/.112)**2+((t-.585-1.45*(s+.36)+.048*chop)/.093)**2))
        crest=(.145*rim+.068*plume)*_ease(tau/.045)
        tau=tau*(1.-.76*dry)+crest*(.8+.33*peel)
        ore=np.clip(ore+.29*plume-.45*rim,0.,1.)
        fraction*=1.-.51*rim
    elif i==3:
        # Let the near trail die irregularly into the sand.
        tau*=1.-.56*_ease((s+.11*t-.37)/.45)
    elif i==4:
        # Stretch one oblique tongue of clear air across the parallel
        # sediment lines in the high, thin end of the eastern fetch.
        x=s+.324
        opening=np.exp(-((x/.157)**2+((t-.18-2.05*x)/.458)**2))
        tau*=1.-.72*opening
        ore*=.68+.32*_ease((s+.24+.24*t)/.62)
    return tau,ore,fraction

def _column(i,a,b,x,y,u,v):
    """Unresolved thickness, varying particle mix and height at each sample."""
    rng=np.random.default_rng(SEED+137*i)
    def eddies(p,q): return _noise(u*a/p+3.19,v*b/q+4.47,rng)
    # Warp streamlines at a few scales shared by entrained layers. Residual
    # concentration varies much faster across the current than along it.
    bend=eddies(10900,7000)
    weather=eddies(6200,2670)
    peel=eddies(3430,1040)
    chop=eddies(1720,630)
    s=u+.11*eddies(6670,3700)+.043*peel+.018*chop
    t=v+.24*bend+.137*eddies(5030,2560)+.052*peel+.026*chop
    s,t=_currents(i,s,t)
    # A ragged upstream margin as fresh air curls into the longer streamers.
    wear=_ease(.48+.51*weather+.31*peel)
    margin=_ease((U_EXT-np.abs(u)-.085*wear)/.41)
    margin*=_ease((V_EXT-np.abs(v)-.213*wear)/.49)
    envelope=margin*_ease((1.63-(s*s+.72*t*t)+.19*peel-.22*weather)/1.06)
    ochre=_features(i,s,t,OCHRE)
    slate=_features(i,s,t,VEILS)
    cool=_features(i,s,t,EDDY)
    brows=_brows(i,s,t,peel,weather)
    waves=_waves(i,s,t,weather,chop)
    trails=_trails(i,s,t,peel,chop)
    mass=.115+.106*weather+.088*peel+_features(i,s,t,STREAMERS)
    mass+=ochre+slate+cool+brows+waves+trails
    clear=_openings(i,x,y,s,t,peel,chop)
    mass*=envelope*clear*np.maximum(.03,.96+.40*weather+.33*peel+.21*chop)
    suspended=_high_silt(i,u,v,bend)
    mass+=suspended*margin*(.84+.24*weather+.14*peel)
    if i==1:
        mass*=_near_break(u,v,peel,chop)
    mass,mixed=_disperse(i,a,b,np.maximum(0.,mass),margin,clear,weather)
    fraction=mixed/np.maximum(.0001,mass)
    # Concentration flattens at high loads as adjacent filaments mix.
    tau=.298*np.tanh(mass*FETCHES[i][1]/.298)
    mineral=np.clip(.52+ochre-.63*slate-1.3*cool+.20*weather+.11*peel,0.,1.)
    # Very shallow folds. Gradients stay far from the grazing angles of sight.
    dz=106*bend+57*eddies(8900,5370)-182*brows+22*weather
    if i==1:
        dz+=NEAR_LIFT*_ease((v+.05)/.89)*_ease(1.25-u*u+.28*bend)
    if i==2:
        # The older updraft spreads at a higher altitude under the far head.
        dz+=VALLEY_LIFT*_ease((v+.20)/1.24)*_ease((-u+.3)/1.25)
    dz+=305.*suspended
    # Fine grains retain a little of the prevailing wind in a turn.
    along=(.75*u+.25*s)*a*.001
    across=(.62*t+.38*v)*b*.001
    # Mixing bends the core's wind field well away from the flanks.
    # Interrupt long runs of streaks where air is descending.
    if i in (1,2,4):
        crossflow=(.52*weather-.45*bend+.38*peel+.11*chop)
        across+=(.39 if i==2 else .90)*crossflow
        along+=.29*chop-.41*peel
    # Dust entrained from broken surface features has coherent gaps at
    # scales between broad weather and the moving small filaments.
    if MIXING[i][1]:
        fine=eddies(1360.,780.)
        wake=eddies(2420.,1670.)
        drop=_ease(.54+.84*fine+.50*chop-.53*wake)
        tau*=.54+.79*drop
    tau,mineral,fraction=_entrain(i,u,v,weather,peel,chop,tau,mineral,fraction)
    tau,mineral,fraction=_lee(i,u,v,peel,chop,tau,mineral,fraction)
    winds=np.stack((along,across,np.full_like(u,7.47*i)),axis=-1)
    return tau,mineral,dz,winds,fraction

def _drift(i,centre,t):
    """At C2 all centres coincide with the geographic anchors.

    Reconstructed northeasterly wind relative to the moving E_Earth parent.
    """
    x,y,z=centre
    _,_,_,vx,vy=FETCHES[i]
    w=.143*t+i*1.9
    return (x-vx*t+7.*(sin(w)-sin(i*1.9)),
            y-vy*t+4.*(cos(.91*w)-cos(.91*i*1.9)),z)

def _footprint(tau):
    """Remove only cells with exactly zero dust at all four corners.

    Cycles still counts a transparent crossing through an empty face. Keep
    every soft fringe through its zero edge but discard the empty space.
    """
    k=np.arange(tau.size).reshape(tau.shape)
    cells=np.stack((k[:-1,:-1],k[:-1,1:],k[1:,1:],k[1:,:-1]),axis=-1).reshape(-1,4)
    keep=(tau.ravel()[cells]>0.).any(axis=1)
    points,remap=np.unique(cells[keep].ravel(),return_inverse=True)
    return points,remap.reshape(-1,4).tolist()

def _fetch(collection,material,i,anchor):
    x,y,h,a,b=anchor
    label,_,bearing,_,_=FETCHES[i]
    name='LIFE_'+label
    c,s=cos(radians(bearing)),sin(radians(bearing))
    u,v=np.meshgrid(np.linspace(-U_EXT,U_EXT,NU+1),np.linspace(-V_EXT,V_EXT,NV+1))
    v=v*(.846+.154*(v/V_EXT)**2)  # more samples across the narrow strands
    if i==2:
        # This older, spreading end bends north below the second far tower.
        # Carry the sampling frame round the bend with it.
        bearing=bearing-VALLEY_BEND*_ease((-u-.32)/.70)
        c,s=np.cos(np.deg2rad(bearing)),np.sin(np.deg2rad(bearing))
    across=v
    if i==1:
        # Turn the upwind end of the northern lobe into the NE flow.
        # Leave the centre fixed and ease out the turn before the far end.
        spur=_ease((u+.42)/.55)*_ease((.95-u)/.89)
        across=v+NEAR_SWING*spur*_ease(v/.74)
        across+=.28*_ease((.12-u)/.66)*_ease((v-.33)/.61)
    if i==2:
        spread=_ease((-u-.07)/.9)
        across=v+spread*(.46*_ease(v/.95)-.16*_ease(-v/.77))
    if i==4:
        # Deflect the lower part of the crosswind south of the main stream.
        across=v-.69*np.exp(-((u+.31)/.36)**2)*_ease((1.16-v)/1.04)
    east=x+c*a*u-s*b*across
    north=y+s*a*u+c*b*across
    tau,ore,dz,winds,fraction=_column(i,a,b,east,north,u,v)
    centre=base.geo(x,y,h)
    points,quads=_footprint(tau)
    coords=np.stack((east,north,h+dz),axis=-1).reshape(-1,3)[points]
    vertices=[base.geo(px,py,pz)-centre for px,py,pz in coords]
    me=bpy.data.meshes.new(name)
    me.from_pydata(vertices,[],quads)
    me.update()
    # Keep a physical distance scale in the fine airborne dust. A turn or
    # a fold can flatten the broad waves but should not squeeze their noise
    # into straight lines. Only the large eddies use the full curved chart.
    phi=radians(FETCHES[i][2])
    dx,dy=(east-x)*.001,(north-y)*.001
    metric=np.stack((cos(phi)*dx+sin(phi)*dy,cos(phi)*dy-sin(phi)*dx,
                     winds[...,2]),axis=-1)
    # Depth from the breaking surface to the centre of the older silt,
    # in km. The lower sample stays above 0.95 km even in the troughs.
    depth=np.minimum((h+dz-970.)*.001,(.37,.68,.49,0.,.19)[i])
    layers=np.stack((np.full_like(u,-phi),depth,np.zeros_like(u)),axis=-1)
    for key,data in (('LIFE_Layers',layers), ('LIFE_Column',np.stack((tau,ore,dz*.001),axis=-1)),
                     ('LIFE_Wind',winds), ('LIFE_Distance',metric)):
        attr=me.attributes.new(key,'FLOAT_VECTOR','POINT')
        values=data.reshape(-1,3)[points]
        attr.data.foreach_set('vector',np.asarray(values,dtype=np.float32).ravel())
    mist=me.attributes.new('LIFE_Dispersed','FLOAT','POINT')
    mist.data.foreach_set('value',fraction.ravel()[points].astype(np.float32))
    me.materials.append(material)
    ob=bpy.data.objects.new(name,me)
    collection.objects.link(ob)
    ob.parent=base.earth()
    ob.location=centre
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    base.animate(ob,'location',lambda t:_drift(i,centre,t),step=16)

class _Air:
    """Compact node wiring. Scalar sockets stay linear including optical depth."""
    def __init__(self,tree):
        self.tree=tree
        self.rows={}
    def node(self,kind,col,label=''):
        n=self.tree.nodes.new('ShaderNode'+kind)
        row=self.rows.get(col,0)
        n.location=(col*250,-row*340)
        self.rows[col]=row+(1.57 if kind=='TexNoise' else 1.)
        if label:
            n.name=label if label.startswith('LIFE_') else 'LIFE_'+label
            n.label=label
        else:
            n.name='LIFE_'+n.name
        return n
    def link(self,v,n,dest):
        if isinstance(v,bpy.types.NodeSocket): self.tree.links.new(v,n.inputs[dest])
        else: n.inputs[dest].default_value=v
    def pair(self,kind,col,a,b,op):
        n=self.node(kind,col)
        n.operation=op
        self.link(a,n,0)
        if b is not None: self.link(b,n,1)
        return n.outputs[0]
    def op(self,col,operation,a,b=None):
        return self.pair('Math',col,a,b,operation)
    def vec(self,col,operation,a,b):
        return self.pair('VectorMath',col,a,b,operation)
    def mix(self,col,w,a,b,label):
        n=self.node('MixRGB',col,label)
        for j,s in enumerate((w,a,b)): self.link(s,n,j)
        return n.outputs[0]
    def ramp(self,col,s,ends,values,label):
        n=self.node('MapRange',col,label)
        n.interpolation_type='SMOOTHSTEP'
        for j,x in enumerate((s,*ends,*values)): self.link(x,n,j)
        return n.outputs[0]
    def attribute(self,key):
        n=self.node('Attribute',0,key)
        n.attribute_name=key
        return n.outputs['Vector']
    def separate(self,col,v):
        n=self.node('SeparateXYZ',col)
        self.link(v,n,0)
        return n.outputs
    def noise(self,col,v,dist,octaves,label):
        p=self.vec(col,'MULTIPLY',v,dist)
        n=self.node('TexNoise',col+1,label)
        self.link(p,n,0)
        for key,value in (('Scale',1.),('Detail',octaves),('Roughness',.55)):
            n.inputs[key].default_value=value
        return n.outputs[0]

def _shear(g,f,column):
    wind=g.attribute('LIFE_Wind')
    metric=g.attribute('LIFE_Distance')
    # Wind speed increases with height above the mean surface. The independent
    # crosswind shifts the residual streaks by tens of metres during a take.
    speed=g.op(3,'ADD',1.,g.op(2,'MULTIPLY',column[2],1.15))
    travel=g.op(4,'MULTIPLY',speed,f['Seconds'])
    slip=g.vec(5,'MULTIPLY',SLIP_KM_S,travel)
    bent=g.mix(3,.52,metric,wind,'At the crest')
    front=g.vec(6,'ADD',bent,slip)
    roll=g.noise(7,front,(.354,.665,1.),3.1,'Wake rotation')
    turbulence=g.vec(9,'MULTIPLY',roll.node.outputs['Color'],(1.24,.94,.21))
    stream=g.vec(10,'ADD',turbulence,front)
    rag=g.noise(11,stream,(.99,2.11,1.),3.1,'Air at the fringes')
    flutes=g.noise(11,stream,(.285,.95,1.),3.7,'Combing')
    # The finest residual strata are hundreds of metres long. Suppress
    # them where an oblique ray integrates a thicker slice through the dust.
    # The filaments follow the distorted flanks of the broader
    # current. No extra texture lookup or independent noise animation.
    curls=g.vec(13,'MULTIPLY',rag.node.outputs['Color'],(.34,.245,.12))
    loose=g.vec(7,'ADD',metric,g.vec(6,'MULTIPLY',slip,(1.55,1.92,0.)))
    fine_flow=g.vec(14,'ADD',g.mix(12,.36,loose,stream,'Differential drift'),curls)
    threads=g.noise(15,fine_flow,(3.31,6.57,1.26),2.75,'Streamwise filaments')
    strength=g.ramp(11,f['Range'],(30000.,92000.),(3.95,1.12),'Slant diffusion')
    residual=g.op(17,'SUBTRACT',threads,.5)
    wisps=g.op(19,'ADD',1.,g.op(18,'MULTIPLY',residual,strength))
    wisps=g.op(20,'MAXIMUM',.05,wisps)
    fine=g.ramp(13,rag,(.30,.68),(.36,1.66),'Dissipation')
    coarse=g.ramp(13,flutes,(.28,.71),(.29,1.64),'Entrainment')
    edge=g.op(21,'MULTIPLY',wisps,g.op(14,'MULTIPLY',fine,coarse))
    body=_mixed_silt(g,_lower_sample(g,metric),slip,roll)
    mist=g.node('Attribute',0,'Dispersed fraction')
    mist.attribute_name='LIFE_Dispersed'
    ratio=mist.outputs['Fac']
    upper=g.op(22,'MULTIPLY',edge,g.op(4,'SUBTRACT',1.,ratio))
    lower=g.op(22,'MULTIPLY',body,ratio)
    return upper,lower,flutes

def _lower_sample(g,metric):
    # Follow the ray down to the mixed layer in Earth coordinates. Only
    # advect its local variations, leaving the integrated envelope in
    # place. Both samples still cost a single transparent crossing.
    angle,depth,_=g.separate(1,g.attribute('LIFE_Layers'))
    ray=g.node('VectorTransform',1,'Ray in earth frame')
    ray.vector_type='VECTOR'
    ray.convert_from='WORLD'
    ray.convert_to='OBJECT'
    g.link(g.node('NewGeometry',0).outputs['Incoming'],ray,0)
    turn=g.node('VectorRotate',2,'Ray along wind')
    turn.rotation_type='Z_AXIS'
    g.link(ray.outputs[0],turn,'Vector')
    g.link(angle,turn,'Angle')
    direction=turn.outputs[0]
    mu=g.op(3,'MAXIMUM',.20,g.separate(2,ray.outputs[0])[2])
    slant=g.op(4,'DIVIDE',depth,mu)
    shift=g.vec(5,'MULTIPLY',direction,(1.,1.,0.))
    return g.vec(7,'SUBTRACT',metric,g.vec(6,'MULTIPLY',shift,slant))

def _mixed_silt(g,wind,slip,roll):
    # Veering wind in the more thoroughly mixed dust. The slower inner flow
    # shares the broad curls of the core and moves independently across them.
    # The broad return eddy lags the leading flow by about 7 m/s. Relative
    # to the ground both the inner and lofted material still drift southwest.
    inner=g.vec(9,'ADD',wind,g.vec(7,'MULTIPLY',slip,(-.47,.41,0.)))
    turn=g.node('VectorRotate',9,'Wind veer')
    turn.rotation_type='Z_AXIS'
    g.link(inner,turn,'Vector')
    turn.inputs['Angle'].default_value=radians(SILT_VEER)
    shear=g.vec(10,'ADD',turn.outputs[0],g.vec(9,'MULTIPLY',roll.node.outputs['Color'],(1.54,1.23,.3)))
    bloom=g.noise(12,shear,(.54,1.67,.7),3.6,'Silt carried across the core')
    return g.ramp(15,bloom,(.32,.67),(.32,1.63),'Older silt')

def _extinction(g,f,column,upper,lower):
    # Integrate two shallow strata in the same crossing. Total transmission
    # T = Tu * Tl. The upper air returns (1-Tu) of its source radiance, the
    # lower returns Tu*(1-Tl). Calculate their shares before mixing with LAND.
    incident=g.node('NewGeometry',0).outputs['Incoming']
    mu=g.op(2,'ABSOLUTE',g.separate(1,incident)[2])
    path=g.op(3,'MAXIMUM',mu,.225)
    thickness=g.op(4,'DIVIDE',column[0],path)
    shown=g.op(5,'SUBTRACT',1.,f['Fade'])
    visible=g.op(6,'MULTIPLY',shown,thickness)
    scale=g.node('Value',6,'Column scale').outputs[0]
    scale.default_value=COLUMN_SCALE
    depth=g.op(7,'MULTIPLY',visible,scale)
    exponent=g.op(8,'MULTIPLY',depth,-1.)
    def through(load):
        return g.op(24,'EXPONENT',g.op(23,'MULTIPLY',exponent,load))
    top=through(upper)
    bottom=through(lower)
    opacity=g.op(26,'SUBTRACT',1.,g.op(25,'MULTIPLY',top,bottom))
    share=g.op(28,'DIVIDE',g.op(25,'SUBTRACT',1.,top),g.op(27,'MAXIMUM',.00001,opacity))
    return opacity,share

def _scatter(g,f,column,flutes,share):
    # Two fine mineral washes. Saturation returns only in surviving light.
    ore=g.op(14,'ADD',g.op(4,'MULTIPLY',column[1],.81),g.op(13,'MULTIPLY',flutes,.19))
    lit=g.mix(15,ore,*MINERALS,'Pale silt and yellow ochre')
    day=g.mix(16,f['Sky'],SHADOW,lit,'Western shadow')
    # Wind sorts the fresher, ochre-rich threads from the quieter grey
    # return below them. At contact lose this separation as well as the key.
    tint=g.mix(29,share,(.77,.84,.97,1.),(1.098,1.076,1.036,1.),'Settled and lifted grains')
    day=g.vec(30,'MULTIPLY',day,tint)
    # Close to C2 the dusty air and the flats converge in colour. Even
    # directly beneath the aircraft some scattered light still gets through.
    dusk=g.ramp(5,f['Partial'],(0.,.092),(0.,1.),'Last light in the east')
    east=g.mix(6,dusk,TWILIGHT[1],(.089,.061,.040,1.),'Residual light')
    low=g.mix(7,f['Sky'],TWILIGHT[0],east,'Umber after contact')
    # In the east scattered light lingers while nearer air cools.
    # Distance measures separation from the moving umbra boundary.
    # The extra component vanishes smoothly at contact.
    p=f['Partial']
    eastward=g.ramp(5,f['Distance'],(14000.,57000.),(.14,1.15),'Raking skylight')
    shoulder=g.ramp(6,p,(0.,.039),(0.,1.),'Low eastern light')
    decay=g.ramp(6,p,(.043,.18),(EAST_SCATTER,0.),'Dusk shoulder')
    last=g.op(8,'MULTIPLY',eastward,g.op(7,'MULTIPLY',shoulder,decay))
    time=g.op(9,'ADD',g.op(8,'POWER',p,.85),last)
    return g.mix(31,time,low,day,'Scattered skylight')

def _material():
    m=bpy.data.materials.new('LIFE_EMIT_Suspended')
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    tree=m.node_tree
    tree.nodes.clear()
    g=_Air(tree)
    field=base.field(tree)
    field.name='LIFE_Shared field'
    field.location=(-260,0)
    f=field.outputs
    column=g.separate(1,g.attribute('LIFE_Column'))
    upper,lower,flutes=_shear(g,f,column)
    opacity,share=_extinction(g,f,column,upper,lower)
    scatter=_scatter(g,f,column,flutes,share)
    dust=g.node('Emission',32,'Airlight')
    dust.inputs['Strength'].default_value=AIRLIGHT_GAIN
    g.link(scatter,dust,0)
    tr=g.node('BsdfTransparent',32)
    mix=g.node('MixShader',33,'Suspension')
    for j,socket in enumerate((opacity,tr.outputs[0],dust.outputs[0])): g.link(socket,mix,j)
    g.link(mix.outputs[0],g.node('OutputMaterial',34),0)
    return m

def build():
    col=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(col)
    mat=_material()
    for i,anchor in enumerate(base.DUST):
        _fetch(col,mat,i,anchor)
