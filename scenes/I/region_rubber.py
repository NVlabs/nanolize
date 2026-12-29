"""I / RUBBER · old rubber at Fort-Lamy and the eight new prints.

All distances are field metres. Positive X is behind the landing aircraft.
The old traffic is accumulated as optical depths on ONE surface so that light
can still find the PAINT and the aggregate. Fresh rubber has an actual moving
leading edge at the contact point. Both coverage maps are built here, packed
and sampled in the moving frame. No external files or frame handlers.

OLD_STRENGTH and FRESH_STRENGTH scale the optical depth of the pigment.
CROSSWIND, LIFTS and ROLLS locate paired landing scars and torn edges
in S2. See Pavement.develop for the light window, _fresh_tread for the
slipping tread and RUBBER_Aft_x for the following pressure pass. The
S2 shutter spans about 68 cm of travel. _worn_boundaries breaks up old
rubber at the paving joint and _release_edges follows the lifting shoulders.
See _late_landings and _brake_wear for the S3 rollout.
"""
import math
import random
import numpy as np
import bpy
import base


# Independent seeds let the next pass change one cohort at a time.
SEED = 19730630
SEEDS = dict(bloom=10, paired=100, overstrike=201, single=300, tangle=401, nose=460,
             chalk=469, rib=500, powder=601, brake=700, patch=810, fresh=920,
             tear=1311, gouge=1420, scour=1550, crumb=1602, casing=2440, split=2610, fibre=0,
             chalkwear=2750, shoulder=2800, pickup=2900, scrubline=3000,
             stripping=3200, pores=3300, slipwear=3400,
             crosswind=3500, peel=3600, chatter=3700,
             axles=3810, braking=3910, chipped=4010, roll=4100, pill=4200, runout=4300, overroll=4400,
             release=4500, fatigue=4600, wash=4700, relaid=4800, lock=4900,
             joint=5000)
BLOOMS, PAIRS, SINGLES, TANGLES = 2, 36, 57, 18
RIB_SETS, BRAKES, FRESH, CLUSTERS = 16, 11, 8, 8
MEANDERS, SKEW, ONE_SIDE, SCRUBS, TAILS = 6, 3, 7, 4, 12
OVERSTRIKES, OXIDE, REPAIRS, SKIPS = 6, 4, 3, 7
NOSE_SIGNS, ABRASIONS = 2, 13
CHALK_LIFTS = 7
# Earlier landings across the dash. Under a low side load the next tyre
# scours a curved path in the compacted rubber and leaves a heavier edge.
# x, y, length, drift, half width, loss, leading shoulder
CENTRE_SCRUBS = (
    (209.,-.83,26.4,.88,.146,.36,1), (193.6,.74,29.,-.55,.211,.82,-1),
    (180.,.09,18.2,-.62,.17,.78,-1), (172.2,-1.16,11.,.31,.13,.68,1),
    (168.2,.52,33.4,-.69,.174,.76,-1), (156.5,-.30,27.2,-.24,.18,.91,-1),
    (145.8,.05,23.4,.48,.21,.88,1), (136.,-.86,22.,.88,.178,.57,1),
    (126.5,.45,19.8,-.28,.157,.71,-1), (119.2,-.27,22.,-.47,.215,.72,-1),
    (122.3,-.16,19.5,.37,.162,.82,1), (186.1,-1.26,9.1,.31,.134,.86,-1))
SLIP_FRAMES = {'A':7.2, 'F':6.8}  # Matches base.spin, in frames per axle
SLIP_SAMPLES, TREAD_HOOKS, EDGE_STRANDS = 37, 41, 26
GRAB_FANS = 13
SLIP_PATCHES = (2.03,2.99,4.67,6.42,7.59,9.32,10.44,13.53,16.71,20.49)
DRY_SPOTS = (2.56,3.39,5.68,6.54,7.15,9.85,12.55,14.65,17.9)
OLD_STRENGTH = .96
FRESH_STRENGTH = 1.51
# Give the near strip several times the sampling of the distant pavement.
# These are both mesh stations and knots of the piecewise-linear UV map.
X_GRID = [(-760,0), (-255,640), (-116,1408), (75,4992), (254,6272), (313,6528)]
Y_GRID = [(-8.4,0), (1.0,928), (6.9,2720), (8.4,2944)]
FRESH_RES = (2048, 320)
FRESH_HALF = base.TYRE_W * .5
WHEELS = tuple(s+'.'+a+'.'+w for a in ('A','F') for s in ('S','P') for w in ('I','O'))
# Scrubbed places and tar repairs interrupt several generations of rubber.
# x, y, length, width, skew dX/dY. The film of dust lifts at the edges.
SWEEPS = ((165.5,3.65,8.6,1.35,.93), (37.2,-3.61,13.,1.95,-.25),
          (-34.8,2.38,6.2,.91,.86), (-91.5,-.6,10.5,2.3,-1.23))
PATCHES = ((127.14,1.95,2.90,1.48,.084), (57.7,6.1,5.52,1.57,-.158),
           (-61.52,3.91,3.04,1.08,.029))
# Hand-placed where the dolly looks across a tyre print. x, y, run, drift.
RIB_PATHS = (
    (237.,-3.82,39.,.32),(189.3,3.71,36.,-.5),(150.,-.16,45.,.42),
    (122.,4.58,27.,.21),(91.,6.21,55.,-.27),(60.,4.55,21.,.33),
    (35.1,5.11,19.,-.38),(28.3,3.86,12.,-.15),(17.2,2.13,32.,.34),
    (11.5,3.02,10.,-.33),(-3.2,2.16,21.,-.27),(-19.8,2.91,15.,.08),
    (-39.6,2.31,31.,.5),(-64.,3.78,25.,-.14),(-89.6,5.77,42.,.72),
    (-162.,6.19,51.,-.42))
# Each of these is a little tear along a much larger print. x, y, reach,
# cross-run drift, remaining mass. Deliberately grouped with long bare reaches.
CRUMB_SITES = ((45.91,5.03,3.1,-.11,.73), (31.46,4.96,4.5,.08,.88),
               (18.49,3.84,2.5,-.054,.95), (10.87,2.84,5.7,-.18,.68),
               (4.15,2.49,1.5,.067,.58), (-13.27,2.15,3.4,-.09,.91),
               (-38.43,2.47,4.4,.072,.82), (-56.97,3.08,2.9,.03,.79))

STRIPPED_EDGES = ((34.9,4.54,2.07,.19,.19), (8.76,2.39,1.94,.141,.09),
                  (-17.27,2.45,2.29,.108,-.18),(-38.19,2.68,2.57,.146,.19),
                  (-42.16,2.9,1.16,.085,-.03))

# Oblique edges of patches of old film. x, y, half span across the lane,
# longitudinal reach, skew dx/dy and remaining grip on the weathered side.
FILM_EDGES=(
    (46.6,5.33,.86,.43,1.93,.34), (33.8,5.67,1.28,.69,-.89,.24),
    (28.04,5.43,1.12,.52,1.29,.06), (20.52,4.48,.8,.87,2.42,.21),
    (19.03,3.86,.34,.56,1.73,.43), (15.07,4.21,.97,.55,-1.88,.17),
    (4.43,2.4,.39,.76,3.32,.27), (-13.61,2.11,.42,.61,-2.57,.22),
    (-24.84,2.49,.64,.62,.97,.1), (-25.58,2.76,.29,.43,1.71,.15),
    (-38.63,2.48,.87,.49,-2.28,.09),(-49.21,3.35,.56,.71,2.46,.26))

# Surviving hard bites on two different generations of tread. Each run
# begins with a broad rub, then progressively thinner, broken rib tips.
# Start, lateral, length, drift, deposit. None crosses the contact window.
PICKUP_PATHS=(
    (203.7,4.21,24.2,-.83,.55),(192.36,2.14,17.93,.38,.82),
    (179.7,-2.31,36.53,-.89,.75),(129.6,1.93,24.21,.45,.95),
    (115.6,3.52,27.66,-.32,.66),
    (47.6,5.04,18.4,-.25,.81),(25.1,4.42,10.2,.26,.83),
    (13.1,2.76,16.8,-.37,1.02),(-9.2,1.91,20.9,.42,.89),
    (-31.6,2.98,23.6,-.33,1.21),(-38.2,2.19,12.8,.41,.94),
    (-61.3,3.33,14.7,-.06,.93))

F32 = np.float32


def _clip(t):
    return np.clip(t,0.,1.)


def _step(t):
    q=_clip(t)
    return q*q*(3.-2.*q)


def _random(family, index=0):
    return np.random.default_rng(SEED+SEEDS[family]+index)


def _wave(t, size, rng):
    """Smooth irregular changes, aperiodic, in metres."""
    n=int(np.ptp(t)/size)+4
    samples=rng.uniform(-1,1,n).astype(F32)
    u=(t-t.min())/size
    j=u.astype(np.int32)
    return samples[j]+_step(u-j.astype(F32))*(samples[j+1]-samples[j])


def _axis(grid):
    m,p=zip(*grid)
    return np.interp(np.arange(p[-1])+.5,p,m).astype(F32)


class Pavement:
    """Additive pigment depth. Red measures carbon, green oxidation, blue burnish."""
    def __init__(self):
        self.x,self.y=_axis(X_GRID),_axis(Y_GRID)
        self.map=np.zeros((len(self.y),len(self.x),4),dtype=F32)

    def crop(self,x0,x1,y0,y1):
        x=slice(*np.searchsorted(self.x,[x0,x1]))
        y=slice(*np.searchsorted(self.y,[y0,y1]))
        return self.x[None,x],self.y[y,None],self.map[y,x]

    def develop(self):
        # Leave a pale reach under S.A.I at the instant of contact. Broad
        # shoulders to the window, so that it never looks like a clean box.
        x,y,m=self.crop(-54.,41.,.75,7.)
        w=_step((25.-abs(x+6.2-.63*y))/16.)
        v=_step((1.67-abs(y-3.85-.04*np.sin(x*.47)))/.82)
        m*=1.-(.901*v*w)[...,None]
        # The last visible dash must carry the nose into J.
        x,y,m=self.crop(-760.,-395.,-2.,2.)
        m*=1.-(_step((-403.-x)/88.)*_step((1.77-abs(y))/1.1))[...,None]
        # Preserve a narrow lip of bare pavement outside the last marks.
        self.map*=_step((8.4-abs(self.y))/.35)[:,None,None]
        self.map*=_step((313.-self.x)/4.)[None,:,None]
        self.map*=_step((self.x+760.)/40.)[None,:,None]
        d=self.map[:,:,0]
        self.map[:,:,1]/=np.maximum(.03,d)
        self.map[:,:,2]/=np.maximum(.03,d)
        np.multiply(d,-OLD_STRENGTH,out=d)
        np.exp(d,out=d)
        np.subtract(1.,d,out=d)
        return self.map


def _print(m,amount,age,polish):
    m[:,:,0]+=amount
    if age: m[:,:,1]+=amount*age
    if polish: m[:,:,2]+=amount*polish


def _broad_deposits(bed):
    """Diffuse graphite in and between the most often used wheel paths."""
    for i in range(BLOOMS):
        g=_random('bloom',i)
        side=(-1,1)[i]
        # Work in strips to keep the scratch buffers small.
        x,y,m=bed.crop(-505,301,-8.4,8.4)
        path=side*(3.39+.22*_wave(x,63.,g)+.07*_wave(x,22.,g))
        half=2.34+.28*_wave(x,43.,g)
        drift=.84+.16*_wave(x,13.,g)+.09*_wave(x,5.,g)
        lane=1.+.19*_wave(y,.48,g)+.13*_wave(y,.09,g)+.079*_wave(y,.022,g)
        cross=.58*_wave(x,86.,g)
        for j in range(0,len(y),160):
            sl=slice(j,j+160)
            v=y[sl]
            dust=.52*np.exp(-((v-path)/half)**2)
            dust+=.159*np.exp(-((v-.72*side-cross)/2.45)**2)
            # Old narrow jets and the first touches of nose pairs leave a
            # pale graphite fan among the heavier main trails on the chalk.
            fan=.34*np.exp(-((v-.43*side+cross*.54)/1.08)**2)
            fan*=_step((259.-x)/83.)*_step((x+260.)/182.)
            dust+=fan
            run=_step((286.-x-3.*(v-path)**2)/134.)*_step((x+487.-4.*v**2)/373.)
            _print(m[sl],dust*drift*lane[sl]*run,.21,.035)


def _wheel(bed,g,x0,y0,length,dy,width,density,*,bend=0.,lazy=0.,age=0.,
           grip=.23,gaps=0,feather=.22,ribs=0,skid=.57,take=None):
    """A single landing, on a wandering centre path. Width in metres.
    Contact pressure, missing ribs and shoulder stripes are local to the tyre.
    All marks go in the landing direction. The tail dries in separate wisps.
    """
    pad=width+abs(bend)+abs(lazy)+.04
    x,y,m=bed.crop(x0-length,x0,min(y0,y0+dy)-pad,max(y0,y0+dy)+pad)
    if not x.size or not y.size: return
    s=x0-x
    u=s/length
    path=y0+u*dy+bend*(4*u*(1-u))
    path+=lazy*np.sin(u*math.tau*g.uniform(.75,1.24))*np.sin(u*math.pi)
    path+=.004*_wave(s,3.,g)+.0017*_wave(s,.39,g)
    # A narrow forehead settles onto both shoulders. The last pigment
    # can hang quite a while on one edge after the tread has spun up.
    take=take if take is not None else g.uniform(.16,1.4)
    # Use a separate stream for the brushed pattern. Altering its detail
    # should never move a later landing to another part of the airfield.
    fibre=_random('fibre',int(abs(x0*95431+y0*37958)))
    heel=fibre.uniform(.66,.93)
    half=width*.5*(heel+(1.-heel)*_step(s/g.uniform(.9,4.2)))
    half*=1.-g.uniform(.06,.42)*u**2+.049*_wave(s,3.3,g)+.028*_wave(s,.46,g)
    r=(y-path)/half
    # Uneven loading, with a ragged shoulder and occasional double edge.
    torn=.25*_wave(y,.034,g)*_wave(s,.85,g)
    torn+=.136*_wave(y,.011,fibre)*_wave(s,2.7,fibre)
    torn+=.092*_wave(y,.029,fibre)
    edge=abs(r)+torn
    feather*=fibre.uniform(1.07,1.83)
    profile=_step((1.+feather-edge)/(2.*feather))
    mist=_step((1.51+.4*feather-edge)/.72)
    profile=.79*profile+.21*mist
    # Individual ribs arrive at different distances. Portions of the
    # smudge begin at irregular shoulders, sharp or barely perceptible.
    heel=take*(.37+.51*_wave(y,width*.27,fibre)+.32*_wave(y,.012,fibre))
    onset=_step((s-heel-r*r*take*.16)/(take*fibre.uniform(.77,2.27)))
    onset*=_step(s/.39)
    rise=np.maximum(0.,1.+g.uniform(-.35,.36)*r)
    end=1.-u+(.119*r+.134*_wave(y,width*.225,fibre))*_step((1.-u)*4.)
    fade=_step(end/skid)
    strength=.94+.21*_wave(s,5.2,g)+.11*_wave(s,.9,g)+.072*_wave(s,.18,g)
    strength*=1.-u*g.uniform(.14,.58)
    if gaps:
        for _ in range(gaps):
            cy=g.uniform(.25,.83)*length
            gap=g.uniform(.03,.12)*length
            strength*=.1+.9*_step((abs(cy-s)-gap*.31)/(gap*.63))
    # Broken raised bands. A few old contacts still resolve individual ribs.
    if ribs:
        pitch=2./ribs
        groove=np.abs(((y-path)/(pitch*.5*width)+.5*ribs+.5)%1.-.5)
        transfer=.13+.87*_step((groove-.017)/.127)
        # A worn shoulder leaves one or two much stronger strips.
        transfer*=.79+.25*np.sin(2.16*(y-path)/(pitch*.5*width)+fibre.uniform(0,6))
        transfer+=.31*_wave(s,1.21,fibre)*_wave(y,.056,fibre)
        transfer+=.12*_wave(y,.031,g)*_wave(s,1.37,g)
        profile*=_clip(transfer)
    else:
        profile*=1.+.14*_wave(y,width*.21,g)+.09*_wave(y,.016,g)*_wave(s,1.7,g)
    # Some stony pockets hold, some tear the contact into separate threads.
    # Simulate the effects in the tread frame so that the grain wanders with
    # the truck. The material then contributes the stationary stone texture.
    if width>.088:
        draught=(y-path)/(width*fibre.uniform(.055,.147))
        fibre1=np.sin(draught*2.75+_wave(s,3.06,fibre)*.8)
        fibre2=np.sin(draught*4.15+_wave(s,1.92,fibre)*1.48)
        comb=.90+.20*fibre1+.14*fibre2
        comb+=.369*_wave(y,.037,fibre)*_wave(s,2.,fibre)
        comb+=.31*_wave(y,.013,fibre)*_wave(s,.46,fibre)
        # Successive loads can scrape back a part or all of the centre tread.
        scrape=.49*_wave(s,6.,fibre)+.23*_wave(y,width*.29,fibre)
        comb*=(.33+.67*_step((.56-scrape)/.45))
        profile*=np.maximum(.051,comb)
        # Saturation is reserved for fresh slip and the centreline overlaps.
        if abs(y0)>1.4: density*=.81
        if x0>241.: density*=.78
    amount=profile*onset*rise*fade*strength*density
    _print(m,amount,age,grip)


def _paired_streaks(bed):
    """Two adjacent wheels per track. Related pairs across the runway
    share a landing angle and a first bite, but do not land simultaneously.
    """
    g=_random('paired')
    # Near the threshold, then a flurry about the aiming blocks, then rollout.
    starts=(297.,262.,235.,216.,205.,192.,179.,158.,136.,125.,106.,79.,
            58.,29.,-18.,-63.,-122.,-177.)
    records=[]
    for k in range(PAIRS):
        if k%2==0:
            j=k//2
            centre=g.uniform(-1.6,1.5)
            track=g.uniform(2.18,5.52)
            length=g.uniform(61.,191.)
            theta=g.uniform(-.0073,.0082)
            pitch=g.uniform(.43,.81)
            width=g.uniform(.18,.344)
            beta=g.uniform(-.35,.37)
        side=1 if k%2 else -1
        x=starts[j]+g.uniform(-11.,6.)
        y=centre+track*side
        run=length*g.uniform(.76,1.17)
        drift=theta*run
        if k in (7,14,27)[:SKEW]:
            drift=(1 if k==14 else -1)*g.uniform(1.30,2.32)
            run*=.63
        curve=g.uniform(-.39,.39) if k%6==3 and k//6<MEANDERS else 0.
        depth=g.uniform(.27,.91)*(.54 if j<2 else 1.)
        age=g.uniform(.74,1.) if k%9==2 and k//9<OXIDE else g.uniform(0.,.14)
        takes=g.uniform(.23,4.8)
        for a in (-1,1):
            hard=k%5==1 and k//5<ONE_SIDE
            weight=(1.55 if a==side else .45) if hard else g.uniform(.78,1.09)
            _wheel(bed,g,x+g.uniform(-.48,.25),y+a*pitch*.5,
                   run*g.uniform(.8,1.06),drift,width*g.uniform(.87,1.13),
                   depth*weight,bend=beta,lazy=curve,age=age,
                   grip=g.uniform(.08,.26),skid=g.uniform(.33,.92),
                   feather=g.uniform(.16,.51),take=takes*g.uniform(.44,1.7))
        records.append((x,y,run,drift,pitch,width))
    return records


def _overstrikes(bed,records):
    g=_random('overstrike')
    for k in range(OVERSTRIKES):
        x,y,run,drift,pitch,width=records[5*k+3]
        spacing=pitch*(1.35 if k%2 else .64)
        for sign in (-1,1):
            _wheel(bed,g,x-g.uniform(12.,23.),y+sign*spacing*.5+.18,
                   run*.57,-drift*.36,width*.87,g.uniform(.39,.76),
                   grip=.32,feather=.32)


def _single_touches(bed):
    g=_random('single')
    for k in range(SINGLES):
        x=g.uniform(-205.,247.)
        y=g.choice([-1,1])*g.uniform(.93,6.9)
        if k<16:
            y=g.uniform(2.3,6.7)
            x=g.uniform(-94.,173.)
        _wheel(bed,g,x,y,g.uniform(6.2,44.),g.uniform(-.48,.45),
               g.uniform(.095,.317),g.uniform(.65,1.8),grip=g.uniform(.24,.75),
               feather=g.uniform(.15,.42),skid=g.uniform(.49,.94),take=g.uniform(.074,1.45))


def _tangles(bed):
    g=_random('tangle')
    for k in range(TANGLES):
        x=g.uniform(-141.,241.)
        if k<6: x=(286.,229.,198.,148.,96.,25.)[k]
        start=g.uniform(.13,1.06)*(-1 if k%2 else 1)
        _wheel(bed,g,x,start,g.uniform(62.,203.),-start*g.uniform(1.04,2.51),
               g.uniform(.14,.32),g.uniform(.69,1.51),
               bend=g.uniform(-.22,.18),feather=.30,grip=.33,skid=g.uniform(.3,.74))


def _old_nose_pairs(bed):
    # The chalk has caught a lot of old, narrow nose tyres. At 172 knots
    # these need to group as one stain with just a few surviving hairlines.
    signs=((218.6,-.21,137.3,.346,.441), (197.7,.056,139.8,-.124,.373))
    for k,(x,y,length,dy,pitch) in enumerate(signs[:NOSE_SIGNS]):
        g=_random('nose',k)
        for side in (-1,1):
            _wheel(bed,g,x+g.uniform(-.33,.44),y+side*pitch/2,
                   length,dy,g.uniform(.150,.205),g.uniform(.69,1.32),
                   bend=.072*side,grip=.48,feather=.286,skid=.46,take=g.uniform(.85,3.11))
    # Smaller, dusty powder contacts on the edges of the two warm chalk
    # bars. The rough build-up grabs more readily than the bare bitumen.
    g=_random('chalk')
    x,y,m=bed.crop(40.,257.,-1.25,1.25)
    upset=.025*_wave(x,7.,g)+.022*_wave(x,1.06,g)
    rake=1.+.27*_wave(y,.057,g)+.16*_wave(y,.019,g)+.15*_wave(x,.86,g)
    loose=_step((base.CENTER_WIDTH*.5+.145-abs(y-upset))/.233)
    # Broken licks on the slightly raised mineral paint. Give the
    # intervening paving air between the passes of the narrow wheels.
    paint=np.zeros_like(x)
    for start in base.DASH_STARTS:
        if 40.<start-base.DASH_LENGTH<257.:
            paint+=_step((start+1.47-x)/3.08)*_step((x-start+base.DASH_LENGTH+1.)/2.47)
    churn=.15+.26*_wave(x,9.3,g)+.09*_wave(x,1.27,g)
    clots=1.+.25*_wave(x,4.4,g)+.22*_wave(y,.102,g)*_wave(x,2.1,g)
    dose=(np.maximum(.03,churn)+1.63*paint*clots)*_step((242.-x)/41.)*_step((x-56.)/47.)
    _print(m,loose*dose*rake,.045,.28)


def _centre_scrubs(bed):
    """Scrub away the oldest rubber across the raised centre dashes.
    Split the advancing edge into dragged threads. The tyre can catch
    along either shoulder and pull the residue into the adjoining stone.
    """
    for i,(a,b,length,dy,w,loss,side) in enumerate(CENTRE_SCRUBS):
        g=_random('scrubline',i)
        x,y,m=bed.crop(a-length,a,min(b,b+dy)-.7,max(b,b+dy)+.7)
        u=(a-x)/length
        path=b+dy*u+g.uniform(-.095,.095)*4*u*(1-u)
        path+=.015*_wave(x,1.16,g)+.007*_wave(x,.42,g)
        z=side*(y-path)/w
        grain=.56*_wave(y,.046,g)+.23*_wave(y,.018,g)
        drag=.37*_wave(x,2.71,g)+.31*_wave(x,.71,g)*_wave(y,.047,g)
        ragged=grain+.34*_wave(x,1.13,g)*_wave(y,.069,g)+.19*_wave(x,.49,g)
        extent=_step((u-.048*ragged)/.21)*_step((1.-u)/.38)
        bare=_step((1.18+.65*ragged-abs(z))/.78)
        wear=_clip(.90+drag+.28*grain+.31*np.sin(z*9.2))
        # Scrubbing can lift the surface film, but scuffed paint keeps
        # carbon in the hollows. Don't cut a clean white path right through.
        film=_step((m[:,:,0]-.46)/1.92)
        tooth=.34+.43*film+.19*_wave(x,1.86,g)*_wave(y,.106,g)
        m*=1.-(loss*bare*extent*wear*tooth)[:,:,None]
        crest=_step((.68+.39*ragged-abs(z-1.18))/.47)
        _print(m,crest*extent*_clip(.8+drag-.6*grain)*.65,.18,.17)
    # Two later contacts catch partly on stone and partly on the paint.
    # Let the dense first metre cut across older, lighter edges.
    for i,(x,y,l,dy) in enumerate(((192.,-.355,18.2,.266),(121.1,-.162,17.5,-.344))):
        _wheel(bed,_random('scrubline',100+i),x,y,l,dy,.253,1.49,
               grip=.35,feather=.26,ribs=4,skid=.69,take=.47)


def _chalk_lifts(bed):
    """Traffic slowly lifts the hard film from the raised paint and drags
    narrow fingers of it away. Vary the attack across one tyre width.
    """
    # x,y, half-length, half-width, lateral travel over a half-length.
    scars=((194.,.28,5.6,.193,.19), (187.2,-.21,8.3,.119,-.089),
           (178.8,.035,4.3,.145,.114), (168.,-.34,7.4,.204,.102),
           (132.7,-.05,9.1,.142,-.26), (125.4,.20,6.3,.137,.176),
           (113.8,-.24,6.7,.202,-.14))
    for i,(a,b,reach,w,skew) in enumerate(scars[:CHALK_LIFTS]):
        g=_random('chalkwear',i)
        x,y,m=bed.crop(a-reach,a+reach,b-.72,b+.72)
        u=(x-a)/reach
        z=(y-b-skew*u+.009*_wave(x,.63,g))/w
        rake=.43*_wave(y,.038,g)+.20*_wave(y,.019,g)
        end=_step((1.-abs(u)+.17*rake)/.58)*_step((1.-abs(u))/.11)
        peel=_step((1.-abs(z)+rake+.17*_wave(x,.72,g))/.71)
        loss=_clip(.73+.36*rake+.25*_wave(x,1.61,g)+.16*np.sin(z*6.87))
        m*=1.-(.62*loss*peel*end)[:,:,None]


def _rib_sets(bed):
    for k,(x,y,l,dy) in enumerate(RIB_PATHS[:RIB_SETS]):
        g=_random('rib',k)
        _wheel(bed,g,x,y,l,dy,g.uniform(.204,.302),g.uniform(.83,1.67),
               grip=.65,feather=.161,ribs=int(g.integers(3,7)),skid=.48,
               gaps=(1 if k in (0,2,5,7,10,13,14)[:SKIPS] else 0))


def _powder_tails(bed):
    for k in range(TAILS):
        g=_random('powder',k)
        x,y,l,dy=RIB_PATHS[k+2]
        for j in range(int(g.integers(9,25))):
            t=g.uniform(.53,1.2)
            _wheel(bed,g,x-t*l,y+t*dy+g.normal(0,.103),
                   g.uniform(1.3,8.6),g.normal(.027,.04),g.uniform(.012,.085),
                   g.uniform(.07,.35),age=.39,grip=.04,feather=.64,skid=.86)


def _braking(bed):
    g=_random('brake')
    for k in range(BRAKES):
        y=g.uniform(1.55,6.02)*(-1 if k%2 else 1)
        _wheel(bed,g,g.uniform(-264.,-87.),y,g.uniform(260.,596.),
               g.uniform(-.71,1.02),g.uniform(.19,.39),g.uniform(.077,.285),
               bend=g.uniform(-.52,.48),age=.23,grip=.054,take=g.uniform(5.,28.),
               gaps=int(g.integers(1,4)),feather=.50,skid=.6)


def _erased(bed):
    for k,(x0,y0,l,w,skew) in enumerate(SWEEPS[:SCRUBS]+PATCHES[:REPAIRS]):
        g=_random('patch',k)
        x,y,m=bed.crop(x0-l,x0+l,y0-w,y0+w)
        repaired=k>=SCRUBS
        dx=abs(x-x0-skew*(y-y0))
        dy=abs(y-y0)
        rough=.038 if repaired else .25
        sx=.04 if repaired else l*.36
        sy=.035 if repaired else w*.39
        wipe=_step((.52*l-dx+rough*_wave(y,.11,g))/sx)*_step((.52*w-dy+rough*.34*_wave(x,.37,g))/sy)
        if not repaired:
            wipe*=.86+.12*_wave(y,.079,g)
        if repaired:
            # Repeated light scuffing survives on the repaired area too.
            wipe*=.63+.105*_wave(y,.065,g)+.14*_wave(x,.44,g)
        m*=1.-.96*wipe[:,:,None]


def _tears(i):
    """Impulses where an old casing shed scales. Positions also seed the mesh."""
    x,y,run,drift,power=CRUMB_SITES[i]
    rng=random.Random(SEED+SEEDS['tear']+i)
    yield x,y,.68,power,drift/run
    for j in range(rng.randint(3,7)):
        u=rng.uniform(-.51,.58)
        yield (x+u*run,y+u*drift+rng.gauss(0,.053),
               rng.uniform(.14,.65),power*rng.uniform(.19,.73),
               drift/run+rng.uniform(-.054,.054))


def _scraped_transfer(bed):
    """Short, hot gouges and vitrified flecks in the older rubber sequence."""
    for i in range(CLUSTERS):
        g=_random('gouge',i)
        for a,b,l,force,slope in _tears(i):
            # A tattered smear with a burst of graphite going down the track.
            x,y,m=bed.crop(a-3.4*l,a+l,b-.44,b+.44)
            lateral=(y-b)-(x-a)*slope+.012*_wave(x,.12,g)
            w=g.uniform(.021,.065)
            back=_step((a+.7*l-x)/(.43*l))
            rear=_step((x-a+3.3*l)/(3.35*l))
            arc=np.exp(-(lateral/w)**2)
            grain=.77+.45*_wave(y,.0104,g)+.33*_wave(y,.033,g)
            stain=arc*back*rear*grain
            _print(m,stain*force,.13,.34)
            for j in range(g.integers(2,7)):
                offset=g.normal(0,w*1.26)
                fall=g.uniform(.85,3.02)
                _wheel(bed,g,a+g.uniform(-.23,.29),b+offset,
                       fall*l,-slope*fall*l+g.uniform(-.035,.032),
                       g.uniform(.007,.029),g.uniform(.18,.54)*force,
                       grip=.39,feather=.34,skid=.87,take=.08)


def _scoured_lanes(bed):
    """Little groups of stone that lost their coating. A long pore picks
    up repeatedly as hot rubber pulls away. Scatter is local to traffic.
    """
    sites=((220.,-1.68),(187.9,-.08),(154.9,3.01),(135.92,3.81),
           (116.2,.21),(88.3,4.77),(45.,5.23),(19.01,3.83),
           (4.8,2.23),(-15.49,2.18),(-29.45,2.92),(-43.26,3.1),(-81.9,3.86))
    for i,(a,b) in enumerate(sites[:ABRASIONS]):
        g=_random('scour',i)
        for j in range(int(g.integers(15,47))):
            x0=a+g.normal(0,2.3)
            y0=b+g.normal(0,.175)
            extent=g.uniform(.18,2.84)
            w=g.uniform(.007,.043)
            x,y,m=bed.crop(x0-extent,x0+extent,y0-.25,y0+.25)
            l=abs(x-x0)/extent
            trans=y-y0-(x-x0)*g.uniform(-.04,.04)
            rake=.006*_wave(x,.19,g)
            strength=g.uniform(.19,.76)*_step((1.-l)/.68)
            mask=_step((w-abs(trans+rake))/(.7*w))*strength
            m*=1.-mask[:,:,None]
    # A few older, much larger tears in the heavily used inboard lane
    # expose pale stone through the rubber even in the travelling shadow.
    for i,(a,b,run,w,skew) in enumerate(STRIPPED_EDGES):
        g=_random('split',i)
        x,y,m=bed.crop(a-run,a+run,b-.52,b+.52)
        u=(x-a)/run
        centre=b+skew*u+.018*_wave(x,.29,g)
        v=y-centre
        torn=.27*_wave(y,.015,g)+.31*_wave(y,.048,g)+.21*_wave(x,.39,g)
        weight=_step((1.-abs(u))/.46)*_step((1.+torn-abs(v)/w)/.61)
        edge=_step((1.-abs(u-.15))/.58)*_step((.27+torn-abs(v/w-1.3))/.23)
        _print(m,edge*.36,.19,.25)
        m*=1.-.81*weight[:,:,None]


def _broken_pickups(bed):
    """Thin flakes of old deposit have torn away with a later touchdown.
    The adhering edge catches more rubber. Terminate the ribs independently
    and leave a tail on the lee side of the more tenacious ones.
    """
    for i,(a,b,l,dy,force) in enumerate(PICKUP_PATHS):
        g=_random('pickup',i)
        x,y,m=bed.crop(a-l,a,min(b,b+dy)-.55,max(b,b+dy)+.55)
        u=(a-x)/l
        drift=b+dy*u+g.uniform(-.061,.074)*np.sin(u*math.pi)
        drift+=.012*_wave(x,.82,g)
        z=y-drift
        reach=_step((a-x)/.56)*_step((1.-u)/.26)
        w=g.uniform(.109,.168)
        # Patchy loss on the shoulder first. The angle of the tearing
        # edge can cut across several ribs at once.
        side=g.choice((-1.,1.))
        lip=.71*_wave(x,1.18,g)+.33*_wave(x,.39,g)+.39*_wave(y,.082,g)
        shear=side*z/w
        bare=_step((1.32-abs(shear-.36)+.33*lip)/.63)
        release=bare*reach*_step((lip+.69)/.78)
        m*=1.-.72*release[:,:,None]
        # A handful of broken strips, each made of finer filaments.
        pitch=g.uniform(.042,.079)
        centre=g.uniform(-.036,.025)
        for j in range(-2,3):
            d=z-centre-j*pitch
            offset=g.uniform(.14,1.14)
            front=offset+.32*_wave(y,.031,g)
            active=_step((a-x-front)/.26)*_step((g.uniform(.58,1.26)-u)/.24)
            grip=.66*_wave(x,1.13,g)+.51*_wave(x,.42,g)
            hold=_step((grip+g.uniform(.18,.62))/.50)
            width=pitch*g.uniform(.32,.66)*(.39+.61*hold)
            tattered=.31*_wave(y,.012,g)+.28*_wave(y,.028,g)*_wave(x,.43,g)
            # Fainter graphite dust extends into the space between ribs.
            v=abs(d)/width-tattered
            rib=.46*_step((1.17-v)/.92)+.28*_step((2.59-v)/2.34)
            dose=force*reach*active*rib*(.06+hold)*(1.-u*.51)
            _print(m,dose*g.uniform(.67,1.67),.12,.37)


def _stripped_film(bed):
    """Hot rubber pulls off in sheets over the coarser stone. Tear across
    the older tread and drag the loose ends in the direction of travel.
    Keep the motion in field metres. The longest drags cross a shutter.
    """
    for i,(a,b,span,reach,skew,grip) in enumerate(FILM_EDGES):
        g=_random('stripping',i)
        pad=abs(skew)*span+reach*4.
        x,y,m=bed.crop(a-pad,a+pad,b-span,b+span)
        across=(y-b)/span
        rim=a+skew*(y-b)+.42*_wave(y,.26,g)+.14*_wave(y,.061,g)
        tooth=.63*_wave(y,.052,g)+.36*_wave(y,.017,g)+.25*_wave(y,.009,g)
        along=(rim-x)/reach+.49*tooth
        edge=_step((1.-abs(across))/.36)
        # Not every pore gives up its load. Long jagged openings with
        # striations that stop independently along the torn edge.
        bond=.68*_wave(y,.13,g)+.54*_wave(y,.041,g)*_wave(x,.29,g)
        bond+=.44*_wave(y,.016,g)*_wave(x,.66,g)+.28*_wave(x,.16,g)
        peeled=_step((along+.44+bond)/.53)*_step((1.28-along+tooth+bond)/.98)
        bare=(1.-grip)*edge*peeled*_step((bond+.84)/.73)
        # The edge rolls over and is pressed down into the neighbouring
        # streak. Nothing here can darken a clean place on the runway.
        lip=_step((along+1.47+tooth)/.67)*_step((.18-along-bond)/.75)
        gather=edge*lip*_clip(.78+bond-tooth*.59)
        carbon=np.minimum(m[:,:,0],.83)
        m*=1.-bare[:,:,None]
        _print(m,carbon*gather*(1.94 if a>0 else 1.09),.34,.61)


def _grain(x,y,dx,dy,rng):
    """Uneven retention in two dimensions. Scale in metres in each axis."""
    def fraction(t,size):
        u=(t-t.min())/size
        j=u.astype(np.int32)
        return j,_step(u-j.astype(F32))
    i,fx=fraction(x[0],dx)
    j,fy=fraction(y[:,0],dy)
    lattice=rng.uniform(-1.,1.,(j[-1]+2,i[-1]+2)).astype(F32)
    rows=lattice[j]+fy[:,None]*(lattice[j+1]-lattice[j])
    return rows[:,i]+fx*(rows[:,i+1]-rows[:,i])


def _carbon_in_stone(bed):
    """On the starboard strip, track the old rubber sticking to groups
    of stones, leaving others almost completely bare. The finer dragged
    grain in the shader continues this below the spacing of the map.
    """
    g=_random('pores')
    x,y,m=bed.crop(-82.,74.,1.,6.9)
    zone=_step((78.-abs(x+4.))/9.)*_step((2.93-abs(y-3.95))/.55)
    exposed=_grain(x,y,1.64,.374,g)+.72*_grain(x,y,.52,.164,g)
    grain=_grain(x,y,.39,.035,g)+.77*_grain(x,y,.18,.078,g)
    grain+=.55*_grain(x,y,.148,.016,g)
    active=zone*(.21+.79*_step((exposed+.54)/.99))
    pore=_step((grain-.26)*2.14)
    ridge=_step((-grain+.054)*1.63)
    # Uncoated tops, compacted brown crumbs in the hollows nearby.
    deposit=active*ridge*np.minimum(.87,m[:,:,0])
    m*=1.-(.92*active*pore)[:,:,None]
    _print(m,deposit*1.12,.63,.18)


# A later generation with shoulders that bit hard on the dusty side of
# the runway. Follow the line of an axle as it straightens. Keep some
# empty pavement between landings. Tuples give x, y of inboard wheel,
# run, drift, spacing, optical depth and fraction of red soil.
CROSSWIND = (
    (67.1,5.15,33.,-.48,.57,1.83,.16), (54.3,6.64,26., .68,.74,2.43,.67),
    (42.5,4.07,21.,-.18,.61,3.17,.08), (35.6,7.07,25.,-.92,.49,1.74,.22),
    (29.7,3.43,13., .34,.65,2.13,.52), (23.1,5.14,37., .67,.77,2.61,.08),
    (14.6,1.89,22., .44,.64,2.02,.86), ( 8.2,6.74,42.,-.36,.59,1.82,.18),
    ( 3.8,1.78,28.,-.17,.70,2.81,.10), (-8.2,2.85,11.,-.28,.54,2.42,.69),
    (-15.4,4.67,32.,-.82,.64,1.64,.16),(-18.5,1.32,27., .68,.71,1.49,.56),
    (-21.3,6.59,41., .35,.55,2.03,.31),(-30.5,3.01,27.,-.36,.60,2.98,.08),
    (-36.2,2.11,19.,-.54,.44,2.23,.94),(-41.5,4.64,27.,-.42,.74,2.48,.27),
    (-44.1,3.51,33., .71,.64,2.86,.07),(-52.7,4.63,19., .43,.59,2.32,.57),
)

# Rubber has come up where the mineral crowns were exposed again, at
# repairs, and along the sides of the sealed joint. The line tears
# obliquely across several tyres and gathers into small rolls at its lip.
# Centre x/y, radii along/across, dx/dy and fraction removed at centre.
LIFTS = (
    (47.38,6.51,1.26,.71,-.76,.77), (40.53,6.57,1.65,.63, .16,.85),
    (30.91,4.92,1.09,.38,-1.92,.92), (24.83,4.46,.83,.54,1.63,.68),
    (18.19,3.55,.72,.45,.82,.83), (14.93,2.72,.63,.28,-.66,.74),
    (4.37,2.33,.69,.35,1.21,.93), (.63,2.24,.68,.24,-2.23,.82),
    (-9.61,1.97,.67,.41,-.86,.85),(-16.31,2.22,.84,.51,2.86,.83),
    (-20.16,2.44,.91,.44,-1.72,.83),(-24.06,5.82,1.43,.51,.19,.84),
    (-27.4,2.65,.54,.36,2.61,.77),(-32.46,2.39,.81,.46,-1.6,.84),
    (-38.33,2.45,.76,.39,.96,.91),(-45.76,2.42,1.14,.65,-1.44,.93),
    (-45.17,3.47,.72,.41,2.32,.76),(-53.12,3.51,.85,.37,-.94,.72),
    # Sunward edge of the broad deposits. Break a long pair where
    # gusts took dust back across an already scuffed tyre shoulder.
    (19.85,6.47,1.17,.39,1.93,.94),(4.07,6.69,1.58,.44,-2.31,.99),
    (-1.82,7.34,1.96,.61,1.46,.79),(-22.91,6.61,1.39,.56,-.94,.84),
)


def _crosswind(bed):
    """A broad rubbed band, sometimes with just a few ribs left along it."""
    for k,(a,b,run,drift,pitch,depth,age) in enumerate(CROSSWIND):
        g=_random('crosswind',k)
        width=g.uniform(.292,.426)
        lead=g.choice((-1,1))
        first=g.uniform(.08,.76)
        bend=g.uniform(-.136,.142)
        ribs=int(g.integers(3,6))
        for side in (-1,1):
            load=depth*(g.uniform(.88,1.15) if side==lead else g.uniform(.27,.65))
            _wheel(bed,g,a+g.uniform(-.66,.53),b+(pitch if side>0 else 0.),
                   run*g.uniform(.89,1.09),drift,width*g.uniform(.91,1.07),
                   load,bend=bend,lazy=.058 if k%3==1 else .0,
                   ribs=ribs if k%3!=2 else 0,age=age,grip=.64-.53*age,
                   take=first*g.uniform(.78,2.11),gaps=(k+side)%3,
                   feather=g.uniform(.18,.43),skid=g.uniform(.31,.62))


def _peel(bed):
    for k,(a,b,l,w,slope,amount) in enumerate(LIFTS):
        g=_random('peel',k)
        pad=1.86*l+abs(slope)*w
        x,y,m=bed.crop(a-pad,a+pad,b-w,b+w)
        z=(y-b)/w
        rim=a+slope*(y-b)+.23*_wave(y,.16,g)+.09*_wave(y,.045,g)
        u=(rim-x)/l
        grab=_grain(x,y,.23,.062,g)+.53*_grain(x,y,.44,.023,g)
        tooth=.43*_wave(y,.04,g)+.31*_wave(y,.016,g)
        r=u*u+z*z+.28*grab+.48*tooth
        mask=_step((1.15-r)/.68)*_step((1.-abs(z))/.18)
        patch=mask*_clip(.96+.43*grab)
        lip=_step((1.55-r)/.43)*(1.-mask)*_step((1.-abs(z))/.29)
        # Mirror the shear. Fragments of the original deposit stick
        # preferentially along the down-run edge of the opening.
        edge=lip*_step(.84*u+.31+tooth)*_step(.39+.84*grab)
        dust=edge*np.minimum(1.03,m[:,:,0])*1.69
        m*=1.-(patch*amount)[:,:,None]
        _print(m,dust,.64,.31)


# Longer landings at the far side of the touchdown zone. The long lens
# sees mostly the side of the strip. The widths of adjacent tyres merge
# in elevation but their different start points and releases survive.
LATE_AXLES = (-172.,-188.,-213.,-225.,-257.,-268.,-285.,-288.,
              -305.,-319.,-327.,-351.,-359.,-364.,-381.,-395.,
              -398.,-416.,-432.,-451.,-467.,-487.,-522.,-544.)
BRAKE_BITES = 64


def _late_landings(bed):
    for k,station in enumerate(LATE_AXLES):
        g=_random('axles',k)
        axle=g.uniform(2.92,5.08)
        side=g.uniform(-1.06,1.24)
        angle=g.uniform(-.021,.024)
        span=g.uniform(24.,52.)
        pitch=g.uniform(.49,.77)
        bend=g.uniform(-.21,.18)
        section=g.uniform(.275,.423)
        # Leave distinctly more light in the last reach of the rollout.
        falloff=1.-.76*float(_step((-station-361.)/186.))
        sharp=(k%5 in (1,3))
        depth=falloff*(g.uniform(1.18,2.53) if sharp else g.uniform(.64,1.11))
        age=(.08,.45,.79,.17,.57)[k%5]
        for truck in (-1,1):
            x=station+g.uniform(-5.5,4.)
            y=side+truck*axle
            run=span*g.uniform(.78,1.14)
            load=depth*g.uniform(.65,1.42)
            slope=g.uniform(.31,1.02) if sharp else g.uniform(1.,4.53)
            for i in (-1,1):
                _wheel(bed,g,x+g.uniform(-.76,.41),y+i*pitch*.5,
                       run,run*angle,section,load*g.uniform(.62,1.25),
                       take=slope,grip=.26,age=age,bend=bend,
                       feather=g.uniform(.23,.51),gaps=int((k+i)%4==0),
                       skid=g.uniform(.28,.67))
    for k in range(BRAKE_BITES):
        g=_random('braking',k)
        x=g.uniform(-518.,-194.)
        y=(-1 if k%2==0 else 1)*g.uniform(1.96,6.04)
        run=g.uniform(10.,51.)
        power=g.uniform(.43,1.96)*(1.-.64*float(_step((-x-363.)/171.)))
        _wheel(bed,g,x,y,run,run*g.uniform(-.022,.025),g.uniform(.25,.437),
               power,bend=g.uniform(-.18,.14),age=g.uniform(.1,.91),
               grip=.13,feather=.34,take=g.uniform(.16,1.26),skid=.56,gaps=k%2)
    # Short scuffed intervals across older paint. None near the outgoing
    # white dash. Narrow traces have the scale of earlier, smaller aircraft.
    for k,(x,y,drift) in enumerate(((-226.,.30,-.61),(-280.,-.40,.58),
                                   (-343.,.41,-.68),(-409.,-.34,.74))):
        g=_random('chipped',k)
        for sign in (-1,1):
            _wheel(bed,g,x+g.uniform(-.6,.3),y+sign*.184,g.uniform(16.,31.),
                   drift,g.uniform(.18,.243),g.uniform(.85,1.47),age=.42,
                   bend=.084,grip=.17,gaps=k%2,skid=.67)


    # Repeated light overrun between these harder bites. Avoid pairs
    # of isolated dark rails either side of pristine white paint.
    x,y,m=bed.crop(-522.,-153.,-7.,7.)
    g=_random('runout')
    fade=_step((x+505.)/137.)*_step((-x-164.)/104.)
    smear=_grain(x,y,13.5,.88,g)+.47*_grain(x,y,4.3,.31,g)
    along=_step((6.86-abs(y)) / 2.54)
    dose=.217*fade*along*_clip(.71+.55*smear+.24*_wave(y,.14,g))
    _print(m,dose,.36,.17)
    # Abrasion around transverse repairs takes out adjacent tyres.
    # Patches catch differently along each shoulder of the runway.
    for j,(a,b,l,skew) in enumerate(((-250.,-4.8,1.9,.35),(-294.,3.1,2.81,-.16),
                       (-306.,-3.67,2.33,.31),(-335.,4.14,1.64,-.35),
                       (-364.,-3.41,2.48,.78),(-382.,3.77,2.92,.93),
                       (-400.,-3.58,1.72,.79),(-410.,4.2,2.89,-.49),
                       (-421.,-3.65,2.56,.52),(-436.,3.35,1.97,-.69),
                       (-453.,-4.1,2.79,-.58),(-477.,3.21,1.65,.32))):
        x,y,m=bed.crop(a-6.,a+6.,b-2.19,b+2.19)
        u=(x-a-skew*(y-b))/l
        v=(y-b)/2.17
        scab=_grain(x,y,1.53,.46,g)+.38*_wave(y,.19,g)
        bare=_step((1.-abs(v))/.39)*_step((1.-abs(u)+.19*scab)/.41)
        m*=1.-(bare*_clip(.73+.26*scab))[:,:,None]


# Old, bonded edges where a sliding shoulder caught up a strip of
# partly cured rubber. Positions identify the *end* of a tear. The
# opening is raked across the run and the tongue is drawn down-run.
# x,y, exposed length, span, shoulder dy/dx, mass, age, pill count
ROLLS = (
    (49.44,5.12,2.26,.39,-.117,.84,.35,18),
    (31.22,4.88,1.32,.44, .183,.83,.86,39),
    (18.64,3.84,1.8,.37,-.195,1.04,.11,24),
    (11.76,6.68,2.48,.61,-.089,.94,.19,21),
    (4.42,2.37,1.7,.51, .193,1.04,.43,29),
    (1.19,2.27,1.11,.39,-.119,.77,.18,24),
    (-2.34,2.56,1.32,.38, .143,.89,.87,34),
    (-9.34,2.43,1.65,.42,-.163,1.21,.41,32),
    (-12.94,1.88,1.45,.32,.208,.96,.22,22),
    (-21.16,2.17,2.24,.59,-.16,.88,.27,21),
    (-27.5,2.04,1.93,.38, .106,1.15,.91,23),
    (-36.65,2.82,2.4,.46,-.09,1.01,.14,18),
    (-45.1,3.55,1.82,.52, .148,1.19,.07,38),
    (-46.28,2.32,1.45,.39,-.189,1.18,.74,26),
    (-54.11,3.82,1.2,.27, .177,.76,.68,16),
)


def _rolled_edges(bed):
    """Asymmetrical fans of pressure at the end of a dragged patch.
    Use the existing stain to locate surviving dark threads. Small
    bonded shreds gather along the same lip as these threads.
    """
    for k,(a,b,l,span,slope,power,age,count) in enumerate(ROLLS):
        g=_random('roll',k)
        x,y,m=bed.crop(a-l*2.1,a+l*1.54,b-span,b+span)
        z=(y-b)/span
        drift=(y-b)/(slope*l)
        v=(a-x)/l
        grain=_grain(x,y,.29,.026,g)+.53*_grain(x,y,.14,.013,g)
        grain+=.43*_wave(y,.05,g)+.25*_wave(y,.008,g)
        teeth=.152*_wave(y,.048,g)+.069*_wave(y,.012,g)
        # A pale, fan-shaped scar contained within the older deposit.
        skew=v+drift+teeth
        breadth=_step((.74-abs(z))/.33)*_step((1.52-abs(v))/.62)
        scraped=_step((skew+.83)/.24)*_step((.19-skew)/.33)
        clear=breadth*scraped*_clip(1.1+.57*grain)
        clear=np.minimum(1.,clear*power*1.18)
        carbon=m[:,:,0].copy()
        m*=1.-.982*clear[:,:,None]
        # A rolled edge is narrow and darker than the original sheet.
        # Pressure breaks up across the width of the tyre.
        rollover=_step((.42-abs(skew-.22))/.28)
        thick=breadth*rollover*_step((grain+.51)/.78)
        depth=thick*np.minimum(carbon*2.6,1.81)*power
        _print(m,depth,age,.52)
        # Longest fingers of the torn lip and the spaces between them
        # remain distinct after the shutter has swept through ~0.68 m.
        for j in range(g.integers(6,12)):
            tip=g.uniform(-.24,.25)*span
            start=a+tip/slope+g.uniform(-.29,.08)
            along=(start-x)/g.uniform(.88,2.31)
            curve=tip+g.uniform(-.027,.042)*_step(along)
            width=g.uniform(.012,.053)*(1.-.82*_step(along))
            arm=_step((width-abs(y-b-curve))/(.53*width))
            arm*=_step((along+.11)/.22)*_step((1.-along)/.80)
            arm*=_step((2.08-v)/.35)
            _print(m,arm*_clip(.72+.51*grain)*g.uniform(.26,1.34),age,.44)


def _brake_wear(bed):
    """Rollout. Across the paver joints at -3.38 and +2.61, the reseal
    breaks up groups of long faint tracks. A few later, shorter braking
    scuffs run on from old rubber into the newly exposed stone.
    """
    for side,b in enumerate((-3.38,2.61)):
        g=_random('relaid',side)
        x,y,m=bed.crop(-497.,-258.,b-3.8,b+3.8)
        run=_step((x+497.)/50.)*_step((-258.-x)/43.)
        width=_step((3.8-abs(y-b))/1.18)
        brush=_grain(x,y,5.2,.86,g)+.54*_grain(x,y,2.4,.56,g)
        rake=_grain(x,y,8.,.16,g)+.42*_wave(y,.19,g)
        peel=_step((brush+.32*rake+.53)/1.08)
        # Older light deposits cling in patches. Do not cut a white
        # rectangle out of the middle of a pair of braking tracks.
        m*=1.-(.76*peel*width*run)[:,:,None]
    # Field station, lateral, drag length, lateral displacement, age.
    # The former aircraft is already rolling here. These are short
    # asymmetric applications of brakes with uneven pressure release.
    bites=((-289.,-4.52,9.2,.19,.34),(-329.,3.49,12.6,-.21,.58),
           (-352.,-3.12,7.3,-.22,.18),(-375.,4.68,16.8,-.26,.26),
           (-386.,-4.15,10.7,-.15,.32),(-404.,2.98,8.9,.23,.41),
           (-416.,-3.66,13.3,-.18,.08),(-425.,4.38,6.7,.09,.56),
           (-442.,-4.86,7.9,.16,.62),(-466.,3.18,14.4,-.12,.46))
    for k,(a,b,run,drift,age) in enumerate(bites):
        g=_random('lock',k)
        spacing=g.uniform(.48,.75)*(-1 if b>0 else 1)
        depth=g.uniform(1.53,2.79)*(1.-.57*float(_step((-a-413.)/68.)))
        for i in range(2):
            _wheel(bed,g,a-i*g.uniform(.82,2.46),b+i*spacing,
                   run*g.uniform(.66,1.12),drift,g.uniform(.33,.43),
                   depth*(.48 if i else 1.),bend=g.uniform(-.094,.112),
                   take=g.uniform(.11,.71),feather=.44,grip=.42,age=age*.76,
                   skid=g.uniform(.45,.76))


def _worn_boundaries(bed):
    """Where the worn paver joint sheds carbon, the new edge cuts across
    every generation of tracks. Abrasion is strongest on the inboard
    lip. Break up the second, much lighter group out in the sun too.
    """
    g=_random('fatigue')
    x,y,m=bed.crop(-60.,48.,1.05,3.34)
    lane=_step((y-1.05)/.66)*_step((3.34-y)/.67)
    strength=lane*_step((54.-abs(x+6.))/12.)
    # Peaks of piled up carbon weather faster. Leave traces of the
    # older streaks even where the last tyre has scrubbed off their tops.
    ridges=_step((m[:,:,0]-.49)/1.1)
    scar=_grain(x,y,2.66,.41,g)+.37*_grain(x,y,.46,.079,g)
    fade=(.27+.35*_step((scar+.46)/.92))*ridges
    m*=1.-(strength*fade)[:,:,None]

    # Each group has a different direction of abrasion. Tear a scalloped
    # edge into fingers that stay attached at different points along it.
    # x, y, rake (dx/dy), half-length, transverse reach, lost fraction
    edges=((27.6,4.36,-1.76,1.19,.93,.68),(11.3,3.04,1.97,1.58,.55,.87),
           (5.24,6.86,-1.61,2.38,1.17,.95),(4.14,2.65,.78,1.32,.57,.84),
           (1.43,2.46,-1.33,1.44,.58,.71),(-1.75,2.29,.42,1.13,.73,.83),
           (-6.91,2.17,1.19,1.36,.82,.87),(-9.08,2.53,-1.27,1.85,.63,.94),
           (-14.36,2.06,-2.42,1.23,.44,.71),(-16.29,2.62,.75,1.71,.59,.95),
           (-20.93,2.46,1.19,1.35,.78,.93),(-23.31,6.28,-.86,2.41,1.26,.75),
           (-27.29,2.18,-.95,1.86,.87,.88),(-34.03,2.59,2.03,1.55,.68,.86),
           (-45.99,2.47,-.71,1.59,.66,.86))
    for i,(a,b,skew,l,r,lift) in enumerate(edges):
        g=_random('wash',i)
        ext=2.6*l+r*abs(skew)
        x,y,m=bed.crop(a-ext,a+ext,b-r,b+r)
        v=(y-b)/r
        rough=_grain(x,y,.39,.047,g)+.5*_grain(x,y,.17,.08,g)
        fray=.18*_wave(y,.089,g)+.09*_wave(y,.018,g)+.15*rough
        # The down-run rim has hard scraps and tiny uncoated seams.
        u=(a-x+skew*(y-b))/l+.37*v*v+fray
        span=_step((1.-abs(v))/.43)
        gate=_step((1.-abs(u-.87))/.46)
        bare=gate*span*_clip(.87+.48*rough)
        toe=_step((.38-abs(u+.096))/.31)*span
        tooth=_step((rough+_wave(y,.072,g)*.71+.22)/.74)
        pigment=np.minimum(m[:,:,0],.98)*tooth*toe
        m*=1.-(lift*bare)[:,:,None]
        _print(m,pigment*1.24,.67,.31)

    # Tyres work the coarse edge of the inner paving pass. Weave from
    # the darkened lip across the sealant into the paler stone beside it.
    # Only the high side of each torn patch retains a dark transfer.
    for i,(a,b,w,dy,drag,force) in enumerate((
            (15.8,2.43,.19,.18,2.26,.59),(4.69,2.71,.13,-.09,1.79,.64),
            (-2.13,2.52,.18,.17,1.32,.48),(-9.74,2.63,.19,-.16,2.03,.78),
            (-16.16,2.59,.11,.11,1.74,.83),(-20.56,2.62,.23,-.18,1.44,.71),
            (-27.74,2.47,.18,.21,2.41,.97),(-39.32,2.57,.21,.11,2.21,.84))):
        g=_random('joint',i)
        x,y,m=bed.crop(a-drag-1.3,a+1.5,b-.68,b+.68)
        width=(y-b)/w
        mottled=_grain(x,y,.24,.032,g)+.42*_wave(y,.019,g)
        front=a+.22*_wave(y,.052,g)+.11*_wave(y,.014,g)
        u=(front-x)/drag
        q=width-(dy/w)*_step(u)+.25*mottled
        margin=_step((1.27-abs(q))/.74)
        soot=margin*_step((u+.14)/.19)*_step((1.-u+.22*mottled)/.83)
        clip=margin*_step((u+.61)/.28)*_step((.07-u)/.21)
        m*=1.-(.88*clip)[:,:,None]
        _print(m,force*soot*_clip(.79+.68*mottled),.68 if i%3 else .13,.26)


def _old_traffic():
    bed=Pavement()
    _broad_deposits(bed)
    _overstrikes(bed,_paired_streaks(bed))
    _single_touches(bed)
    _tangles(bed)
    _old_nose_pairs(bed)
    _rib_sets(bed)
    _powder_tails(bed)
    _braking(bed)
    _crosswind(bed)
    _late_landings(bed)
    _erased(bed)
    _scraped_transfer(bed)
    _chalk_lifts(bed)
    _centre_scrubs(bed)
    _scoured_lanes(bed)
    _broken_pickups(bed)
    _stripped_film(bed)
    _carbon_in_stone(bed)
    _peel(bed)
    _rolled_edges(bed)
    _worn_boundaries(bed)
    _brake_wear(bed)
    return bed.develop()


def _slip(wheel):
    """Use the aircraft clock, right down to the radius at the footprint.
    Same 7.2 / 6.8 frame spin-up windows as base.spin. Keep subframe keys.
    """
    rear='.A.' in wheel
    f0=base.REAR if rear else base.FRONT
    lag=SLIP_FRAMES['A' if rear else 'F']
    f1=f0+lag
    contact=base.contact(f0,wheel)
    fs=np.linspace(f0,f1,SLIP_SAMPLES)
    ds=[contact.x-base.contact(f,wheel).x for f in fs]
    return contact,fs,np.array(ds)


def _fresh_tread(tile,wheel,k):
    """Five raised lands of shared._gear_wheel(). The two pairs of
    circumferential voids stay put as load spreads out across the tread.
    """
    g=_random('fresh',k)
    _,frames,dist=_slip(wheel)
    nx,ny=FRESH_RES
    x=(np.arange(nx,dtype=F32)[None,:]+.5)*dist[-1]/nx
    y=FRESH_HALF*(2.*(np.arange(ny,dtype=F32)[:,None]+.5)/ny-1.)
    t=np.interp(x,dist,frames)
    # Differentiate the roll angle. Transfer follows slip and bearing load.
    omega=np.array([-(base.spin(f+.002,wheel)-base.spin(f-.002,wheel))*base.FPS/.004 for f in frames])
    slip=1.-np.interp(t,frames,omega)*base.R/np.interp(t,frames,[base.speed(f) for f in frames])
    load=np.interp(t,frames,[1.-base.extension(f)/base.TRAVEL for f in frames])
    slip=_clip(slip.astype(F32))
    load=load.astype(F32)
    # The first few centimetres of the circumference are dragged over
    # metres. Later worn patches flash by rapidly and disappear into blur.
    arc=-base.R*np.interp(t,frames,[base.spin(f,wheel) for f in frames]).astype(F32)
    contact_arc=arc+.047*x
    casing=_random('casing',k)
    scrub=_wave(contact_arc,.24,casing)
    take=1.-np.exp(-x/g.uniform(.6,1.35))
    # The first kiss of the central rib precedes the shoulders. At this
    # speed even the first 40 ms of load take up almost three and a half
    # metres. The fore axle lands flatter, into an already scuffed path.
    loading=x/base.speed(frames[0])
    ramp=.27+.73*_step((loading-casing.uniform(.012,.019))/
                         (.027 if '.A.' in wheel else .022))
    half=.041+(.101+.013*scrub)*take*(.52+.48*ramp)+.033*np.sqrt(load)
    v=y+.0013*_wave(x,.41,g)+.0018*_wave(x,1.51,g)
    a=abs(v)
    # Edge grip breaks up first. Keep the two faces of each groove
    # independent of the growing footprint, just like the rotating mesh.
    crown=_step((half-a+.027+.013*_wave(x,.15,g))/.069)
    crown*=.81+.19*_step((half-a+.006)/.084)
    # .151..184 and .507..548 of half section, plus the sloping edges.
    for c,j in ((.169,.017),(.528,.021)):
        groove=_step((abs(a-c*FRESH_HALF)-j*FRESH_HALF+.0012)/.0035)
        crown*=.059+.941*groove
    pressure=take*slip**.62*(.91+.09*load)*ramp
    pressure*=1.+.32*scrub+.155*_wave(x,.67,casing)
    if '.A.' in wheel:
        # Transfer load to the fore axle as the truck levels.
        pressure*=1.-.31*_step((t-base.FRONT+.5)/.96)
    serration=1.+.28*_wave(y,.009,g)+.22*_wave(y,.0027,g)+.15*_wave(x,.313,g)
    serration+=.38*_wave(x,.162,g)*_wave(y,.019,g)+.26*_wave(x,1.15,g)*_wave(y,.063,g)
    serration+=g.uniform(-.73,.73)*v
    # Warm tyres pull a torn striation as they spin, ending in the thin
    # brush of powder near rolling speed. Pull varies independently per rib.
    bias=g.uniform(-.45,.45)
    serration+=bias*v/half
    for yc in (-.135,-.067,0.,.067,.135):
        q=(v-yc)/.035
        rake=.45*_wave(x,.87,g)+.31*_wave(x,.38,g)+g.uniform(-.19,.19)
        # Each land has its own wear path, fixed on the turning tread.
        buff=.51*_wave(contact_arc,.29,casing)+.25*_wave(contact_arc,.11,casing)
        serration+=(rake+buff)*_step(1.26-np.abs(q)*.88)
    margin=a/half
    serration+=.49*_wave(y,.015,g)*_wave(x,.84,g)
    serration+=.27*_wave(y,.019,g)*_wave(x,1.29,g)
    dragging=np.maximum(.01,serration)
    mass=g.uniform(1.47,2.08)*pressure*crown*dragging
    fleck=1.14*_wave(y,.012,g)+.66*_wave(x,.43,g)*_wave(y,.02,g)
    mass+=.34*_step((1.58-margin)*2.)*pressure*_step(fleck-.16)
    # Bias the first loaded rib of each tyre towards the adjacent tyre.
    # This separates inboard and outboard marks in the grazing shot.
    inner=1 if wheel[0]=='S' else -1
    biased=(.45 if wheel[-1]=='I' else -.295)*inner
    mass*=1.+biased*np.tanh((v+.035*inner)/.036)*np.exp(-x/8.)
    _shred_ribs(mass,x,y,pressure,half,g,casing)
    _shoulder_transfer(mass,x,y,k,pressure,half,biased)
    _slip_wear(mass,x,y,k)
    # Four snatches of grip as the axle winds up. Slip is measured in
    # metres of strip, so a skip stays on the stone where it was made.
    # Stagger the transitions across the tread. Two edges of the same rib
    # may grip differently. Leave a dark dragged edge alongside each skip.
    chatter=_random('chatter',k)
    lean=chatter.choice((-1.,1.))
    for j,bite in enumerate((2.1,5.7,9.5,14.6)):
        middle=bite+chatter.uniform(-.49,.36)
        span=chatter.uniform(.66,1.31)
        sl=slice(*np.searchsorted(x[0],[middle-2.2*span,middle+2.2*span]))
        transverse=y*lean*(-1 if j%2 else 1)/.14
        pull=.22*_wave(y,.024,chatter)+.15*_wave(y,.009,chatter)
        phase=(x[:,sl]-middle)/span+.43*transverse+pull
        peak=_step((1.-abs(phase-.28))/.82)
        letgo=_step((.63-abs(phase+.57))/.43)
        mass[:,sl]*=1.+(.54+transverse*.37)*peak-.74*letgo*_step(.83-transverse)
    # The hot shoulder and crown do not print simultaneously.
    # A short rub survives in the troughs of the first skip, then one
    # edge drags furthest as the tread lifts. Draw in metres so a
    # shutter's travel does not erase all variation across the ribs.
    grab=_step((x-.43)/1.17)*_step((8.41-x)/4.62)
    crown_wear=.74+.34*_grain(x,y,.58,.031,chatter)
    central=_step((.103-a)/.045)
    mass+=grab*pressure*central*crown*crown_wear*.94
    # A few flattened slivers pulled out of the edge of the deposited
    # rubber. The outboard side picks up first on the forward axle.
    direction=inner*(1. if '.F.' in wheel else -1.)
    for sign in (direction,-direction):
        q=y*sign
        for j,onset in enumerate((1.7,4.37,8.8,13.3)):
            delay=.84 if sign!=direction else 0.
            onset+=delay+chatter.uniform(-.49,.36)
            length=chatter.uniform(1.4,3.44)
            sl=slice(*np.searchsorted(x[0],[onset,onset+length]))
            u=(x[:,sl]-onset)/length
            axis=.102+chatter.uniform(.026,.073)*_step(u)
            width=chatter.uniform(.014,.052)*(1.-u*.81)
            split=.011*_wave(y,.012,chatter)+.012*_wave(x[:,sl],.27,chatter)
            lip=_step((width-abs(q-axis+split))/(width*.55))
            fade=_step(u/.16)*_step((1.-u)/.72)
            mass[:,sl]+=lip*pressure[:,sl]*chatter.uniform(.65,1.88)*fade
    _release_edges(mass,x,y,k,pressure,half)
    mass*=_step((FRESH_HALF-a)/.04)
    tile[:,:,0]=1.-np.exp(-mass*FRESH_STRENGTH)
    # Green encodes how the following axle will work this print.
    # Aft tyres are last in line. The four forward prints will be
    # pressed again about 19 ms later. The rear tyre picks up a little
    # from exposed crowns but drives rubber deeper between them.
    tile[:,:,1]=.5
    if '.F.' in wheel:
        g2=_random('overroll',k)
        shear=_grain(x,y,.68,.049,g2)+.52*_grain(x,y,.27,.024,g2)
        shear+=.54*_wave(y,.034,g2)+.27*_wave(x,.81,g2)
        coverage=_step((.154-abs(y))/.061)
        for centre in (.169,.528):
            coverage*=_step((abs(abs(y)-centre*FRESH_HALF)-.0035)/.0037)
        tile[:,:,1]+=.5*coverage*(2.*_step((shear+.75)/1.09)-1.)
    tile[:,:,2]=.72+.16*_wave(y,.035,g)+.11*_wave(x,1.1,g)


def _release_edges(mass,x,y,k,pressure,half):
    """The outer lands come free in pieces. Keep circumferential grooves
    registered to the tyre. As slip falls, the shoulder breaks away in
    long tapering smears before the middle of the contact stops printing.
    """
    g=_random('release',k)
    for sign in (-1,1):
        q=sign*y
        tooth=_grain(x,y,.39,.016,g)
        pull=.61*_wave(x,.76,g)+.43*_wave(x,.32,g)+.23*tooth
        reach=half+.026+.049*pull+.008*_wave(y,.011,g)
        outside=_step((q-.078)/.037)
        coverage=_step((reach-q)/.052)
        mass*=1.-outside*(1.-coverage)*.89
        # A rolled lip from the last few mm of adhered tread. Continue
        # over a partial skip, with no extension past the footprint.
        lip=_step((.027-abs(q-reach+.024))/.021)*outside
        mass+=lip*_step(.73+.84*tooth)*pressure*1.35
        # Slip onset on successive ribs is staggered. Interrupt a strip
        # across the groove and leave the adjoining land dark.
        for station in (2.83,6.06,9.92,13.42,17.84):
            centre=station+g.uniform(-.39,.38)
            sl=slice(*np.searchsorted(x[0],[centre-1.8,centre+1.8]))
            skew=g.uniform(-5.,5.)
            rake=(q-.112)*skew+.16*_wave(y,.014,g)
            along=x[:,sl]-centre+rake+.10*tooth[:,sl]
            loss=_step((.72-abs(along))/.42)
            part=_step((q-g.uniform(.047,.094))/.052)
            mass[:,sl]*=1.-.84*loss*part
    # The shoulders lift before the crown. Worn edges of the centre
    # three lands leave a continuous, low density smear in the pores.
    dry=_grain(x,y,.49,.026,g)
    hold=_step((.136-abs(y)+.024*dry)/.044)
    mass+=pressure*hold*_clip(.59+.51*dry)*.76


def _slip_wear(mass,x,y,k):
    """Even the centre of the first hot rib leaves gaps. A small bald
    area can stay under the tyre for a metre while spin is still slow.
    Leave the surrounding torn filaments in contact a little longer.
    """
    g=_random('slipwear',k)
    for i,along in enumerate(SLIP_PATCHES):
        reach=g.uniform(.36,.64)
        a=along+g.uniform(-.33,.28)
        start=g.uniform(-.022,.022) if i==1 else g.uniform(-.087,.087)
        width=g.uniform(.044,.084)
        sl=slice(*np.searchsorted(x[0],[a-reach,a+reach]))
        u=(x[:,sl]-a)/reach
        side=g.choice((-1.,1.))
        z=side*(y-start)/width+u*g.uniform(-.54,.54)
        edge=.39*_wave(y,.015,g)+.31*_wave(y,.006,g)
        edge+=.12*_wave(y,.003,g)
        dist=abs(z)+edge+.23*_wave(x[:,sl],.19,g)
        taper=_step((1.-abs(u))/.33)
        gap=_step((1.-dist)/.54)*taper
        hot=_step((.62-abs(z-.93+edge))/.41)*taper
        mass[:,sl]*=1.-.94*gap+1.18*hot
    # Flecks of dry, dusty stone stay open even under the dark core.
    grain=_grain(x,y,.39,.017,g)+.62*_grain(x,y,.23,.009,g)
    mass*=.21+1.64*_step((grain+.59)/.99)


def _shoulder_transfer(mass,x,y,k,pressure,half,biased):
    """The scuff builds from the crown out. Let one side take before the
    other, and let the strip show in the rubbed hollows of individual ribs.
    All lengths below are distances travelled along the runway.
    """
    g=_random('shoulder',k)
    cross=.011*_wave(y,.013,g)+.003*_wave(y,.006,g)
    lag=(abs(y)+cross)*g.uniform(14.,23.)+g.uniform(.27,.70)
    lag-=np.sign(biased)*y*7.1
    mass*=.26+.74*_step((x-lag)/.83)
    # Partial loss of purchase on a dusty strip. Clusters are long
    # enough to carry through the shutter, with one dark rib left intact.
    for sign in (-1.,1.):
        r=sign*y
        loss=.78*_wave(x,.72,g)+.45*_wave(x,.29,g)
        shoulder=_step((r-.029+cross)/.028)
        mask=_step((loss+.52*_wave(y,.044,g)+.18)/.81)
        mass*=1.-.64*mask*shoulder
        # Fibrous curls trailing the pressed edge fan out a few cm.
        for j in range(GRAB_FANS):
            along=g.uniform(1.45,7.3) if j<8 else g.uniform(8.1,17.8)
            reach=g.uniform(.47,1.44)
            sl=slice(*np.searchsorted(x[0],[along,along+reach]))
            u=(x[:,sl]-along)/reach
            w=g.uniform(.013,.041)*(1.-.79*u)
            pos=half[0,sl.start]+g.uniform(-.05,.011)+g.uniform(.018,.066)*_step(u)
            tail=_step((w-abs(r-pos)+.45*cross)/(.73*w))
            tail*=_step(u/.19)*_step((1.-u)/.63)
            mass[:,sl]+=tail*pressure[:,sl]*g.uniform(.55,1.67)
    # Dust in shallow hollows leaves ragged, low-transfer islands. A
    # slight skew across the grooves keeps the ends from all reading as
    # one continuous comb. Use a separate sequence for each casing.
    for along in DRY_SPOTS:
        reach=g.uniform(.19,.54)
        a=along+g.uniform(-.31,.31)
        b=g.uniform(-.088,.088)
        w=g.uniform(.032,.087)
        sl=slice(*np.searchsorted(x[0],[a-1.,a+1.]))
        v=(y-b+cross)/w
        d=(x[:,sl]-a)/reach+.46*v+.32*_wave(y,.025,g)
        dry=_step((1.-abs(d))/.49)*_step((1.-abs(v))/.52)
        mass[:,sl]*=1.-.95*dry


def _shred_ribs(mass,x,y,pressure,half,g,casing):
    # Carbon snags on high aggregate and tears away in narrow, broken hooks.
    for j in range(TREAD_HOOKS):
        along=g.uniform(.6,6.7 if j<TREAD_HOOKS//2 else 19.3)
        z=g.uniform(-.139,.139)
        follow=g.uniform(.16,1.44)
        width=g.uniform(.0025,.016)
        col=slice(*np.searchsorted(x[0],[along-1.5*follow,along+.64*follow]))
        dx=(x[:,col]-along)/follow
        bent=y-z+g.uniform(-.019,.02)*_step(.5-dx)
        strand=_step((width-abs(bent))/(width*.51))*_step((dx+1.5)/1.34)*_step((.62-dx)/.55)
        mass[:,col]*=1.+g.uniform(-.92,.85)*strand
    # Thin tails from the shoulder can stretch a metre or break off at once.
    for sign in (-1.,1.):
        for _ in range(EDGE_STRANDS):
            near=casing.uniform(.03,17.4)
            drag=casing.uniform(.48,2.41)
            sl=slice(*np.searchsorted(x[0],[near,near+drag]))
            u=(x[:,sl]-near)/drag
            throat=min(.15,float(half[0,sl.start]))
            depth=casing.uniform(.015,.076)
            w=casing.uniform(.0018,.0095)
            track=throat-casing.uniform(.023,.054)+depth*_step(u)
            tendril=_step((w-abs(y-sign*track))/(w*.83))
            transfer=tendril*_step(u/.13)*_step((1.-u)/.94)
            mass[:,sl]+=transfer*pressure[:,sl]*casing.uniform(.13,.52)


def _pack(label,pixels):
    """Blender byte image, non-colour data. Stays packed with autoexec off."""
    h,w=pixels.shape[:2]
    # No second full-resolution float copy, especially in a combined set.
    pixels[:,:,3]=1.
    im=bpy.data.images.new('RUBBER_'+label,width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.reshape(-1))
    im.update()
    im.pack()
    return im


def _material(name,image,fresh=False):
    mat=bpy.data.materials.new('RUBBER_'+name)
    mat.use_nodes=True
    nt=mat.node_tree
    nt.nodes.clear()
    def node(what,x,y,*values):
        n=nt.nodes.new('ShaderNode'+what)
        n.location=(x*204,y)
        for i,v in enumerate(values):
            if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,n.inputs[i])
            elif v is not None: n.inputs[i].default_value=v
        return n
    def mathnode(op,x,y,*values,clamp=False):
        n=node('Math',x,y,*values)
        n.operation=op
        n.use_clamp=clamp
        return n.outputs[0]
    def mul(x,y,a,b):
        n=node('VectorMath',x,y,a,b)
        n.operation='MULTIPLY'
        return n.outputs[0]
    def noise(x,y,v,bands):
        n=node('TexNoise',x,y,v)
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=bands
        n.inputs['Roughness'].default_value=.64
        return n.outputs[0]
    co=node('TexCoord',-10,40).outputs
    uv=co['UV']
    p=co['Object']
    if fresh:
        # The front moves with deformation blur. Read metres in the object
        # frame to leave each dyed grain fixed where it was laid down.
        x=node('SeparateXYZ',-9,630,co['Object']).outputs[0]
        length=node('Attribute',-9,420)
        length.attribute_name='RUBBER_slip_m'
        u=mathnode('DIVIDE',-7,650,x,length.outputs['Fac'])
        u=mathnode('MULTIPLY',-6,650,u,-1.)
        v=node('SeparateXYZ',-7,310,uv).outputs[1]
        uv=node('CombineXYZ',-5,595,u,v,0.).outputs[0]
        # Use the same broken aggregate across new, old and overprinted
        # tracks, even on the moving face. Offset is in field metres.
        offset=node('Attribute',-10,-330)
        offset.attribute_name='RUBBER_offset'
        field=node('VectorMath',-9,-255,p,offset.outputs['Vector'])
        field.operation='ADD'
        p=field.outputs[0]
    sample=node('TexImage',-4,600,uv)
    sample.image=image
    sample.extension='EXTEND'
    rgb=node('SeparateXYZ',-3,600,sample.outputs['Color']).outputs
    # Torn pigment at the scale of the mineral and a longer dragged grain.
    # Transparent colour is absorptive. Bare stone and paint retain their
    # own true light, normals and specular variation through the stain.
    grit=noise(-7,-80,mul(-8,-80,p,(84.,106.,1.)),3.)
    drag=noise(-7,-520,mul(-8,-520,p,(6.,161.,1.)),4.)
    flake=noise(-7,-960,mul(-8,-960,p,(1.86,58.,1.)),3.)
    weight=mathnode('MULTIPLY_ADD',-6,-100,grit,.96,-.59)
    weight=mathnode('MULTIPLY_ADD',-5,-290,drag,1.13,weight)
    weight=mathnode('MULTIPLY_ADD',-4,-680,flake,1.09,weight)
    if fresh:
        # Position of the second pass of the truck, in strip metres.
        # The two trucks roll level together. Key the same continuous
        # landing clock as the mesh fronts. Four aft maps are neutral.
        rear=node('Value',-8,1120)
        rear.name='RUBBER_Aft_x'
        rear.label='Second pressure on the fore tracks'
        socket=rear.outputs[0]
        for j in range(41):
            frame=base.FRONT-1.+.25*j
            socket.default_value=base.contact(frame,'S.A.I').x
            socket.keyframe_insert(data_path='default_value',frame=frame)
        action=nt.animation_data.action
        action.name='RUBBER_Second_pass'
        for fc in action.fcurves:
            for pt in fc.keyframe_points: pt.interpolation='LINEAR'
        base.sync(nt)
        # Keep the change behind the footprint. Ease out over the
        # shutter distance so a newly worked patch does not pop.
        station=node('SeparateXYZ',-8,1430,p).outputs[0]
        dist=mathnode('SUBTRACT',-7,1280,station,socket)
        wiped=mathnode('MULTIPLY_ADD',-6,1290,dist,1.67,.06,clamp=True)
        bearing=mathnode('MULTIPLY_ADD',-5,994,rgb[1],2.,-1.)
        pressed=mathnode('MULTIPLY',-4,1240,wiped,bearing)
        weight=mathnode('MULTIPLY_ADD',-3,1090,pressed,.54,weight)
    depth=mathnode('MULTIPLY',-2,430,weight,rgb[0],clamp=True)
    cool=(.046,.051,.061,1) if fresh else (.092,.105,.122,1)
    tint=cool if fresh else node('MixRGB',-2,100,rgb[1],cool,(.34,.187,.088,1)).outputs[0]
    absorb=node('MixRGB',-1,400,depth,(1.,1.,1.,1.),tint).outputs[0]
    transmitted=node('BsdfTransparent',0,435,absorb).outputs[0]
    pigment=node('BsdfPrincipled',0,105)
    if fresh:
        pigment.inputs['Base Color'].default_value=(.025,.024,.023,1.)
    else:
        base_tone=node('MixRGB',-1,-810,rgb[1],(.034,.035,.038,1.),(.095,.061,.039,1.))
        nt.links.new(base_tone.outputs[0],pigment.inputs['Base Color'])
    dry=mathnode('MULTIPLY_ADD',-3,-255,grit,.37,.452 if fresh else .621)
    rough=mathnode('MULTIPLY_ADD',-2,-185,rgb[2],-.32 if fresh else -.17,dry)
    if fresh:
        rough=mathnode('MULTIPLY_ADD',-1,-120,pressed,-.092,rough,clamp=True)
    nt.links.new(rough,pigment.inputs['Roughness'])
    bump=node('Bump',-1,-390)
    bump.inputs['Strength'].default_value=.24
    bump.inputs['Distance'].default_value=.0011
    nt.links.new(grit,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],pigment.inputs['Normal'])
    binder=mathnode('MULTIPLY_ADD',-1,720,rgb[2],.145 if fresh else .06,.025)
    if not fresh:
        # Several generations of compacted tread actually cover the
        # substrate. At that depth even the chalk takes on graphite value.
        thick=mathnode('MULTIPLY_ADD',-2,1030,rgb[0],3.65,-2.61,clamp=True)
        binder=mathnode('MULTIPLY_ADD',-1,1010,thick,.49,binder)
    mix=mathnode('MULTIPLY',0,700,binder,depth)
    coat=node('MixShader',2,470,mix,transmitted,pigment.outputs[0]).outputs[0]
    # Do not filter the bounce from the same patch of ground again.
    # As with visible_shadow, the transfer affects each exitant ray once.
    back=node('NewGeometry',1,1000).outputs['Backfacing']
    clear=node('BsdfTransparent',2,760,(1.,1.,1.,1.)).outputs[0]
    paint=node('MixShader',3,470,back,coat,clear).outputs[0]
    node('OutputMaterial',4,470,paint)
    return mat


def _mesh(col,name,verts,faces,mat,uvs=None):
    name='RUBBER_'+name
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.materials.append(mat)
    if uvs is not None:
        layer=me.uv_layers.new(name='RUBBER_transfer')
        for loop in me.loops:
            layer.data[loop.index].uv=uvs[loop.vertex_index]
    me.update()
    ob=bpy.data.objects.new(name,me)
    col.objects.link(ob)
    ob.parent=base.field()
    ob.visible_shadow=False
    return ob


def _old_film(col):
    image=_pack('Traffic',_old_traffic())
    mat=_material('Weathered',image)
    vertices,uv,faces=[],[],[]
    n=len(X_GRID)
    for j,(y,t) in enumerate(Y_GRID):
        for i,(x,s) in enumerate(X_GRID):
            v=len(vertices)
            vertices.append((x,y,base.RUBBER_Z))
            uv.append((s/image.size[0],t/image.size[1]))
            if i and j: faces.append((v-n-1,v-n,v,v-1))
    _mesh(col,'Landings',vertices,faces,mat,uv)


def _fresh_films(col):
    nx,ny=FRESH_RES
    data=np.zeros((ny*FRESH,nx,4),dtype=F32)
    for k,wheel in enumerate(WHEELS):
        _fresh_tread(data[k*ny:(k+1)*ny],wheel,k)
    mat=_material('New_transfer',_pack('Spinup',data),fresh=True)
    for k,wheel in enumerate(WHEELS):
        p,frames,ds=_slip(wheel)
        name='Grab_'+wheel
        h=FRESH_HALF
        z=base.RUBBER_Z+(.00025 if '.A.' in wheel else .00046)
        # Use the developed print for the basis. This gives the mesh
        # valid normals and UVs even when inspected outside the shot.
        run=float(ds[-1])
        verts=[(0,-h,0),(0,h,0),(-run,h,0),(-run,-h,0)]
        uv=[(0,k/FRESH),(0,(k+1)/FRESH),(1,(k+1)/FRESH),(1,k/FRESH)]
        ob=_mesh(col,name,verts,[(0,1,2,3)],mat,uv)
        ob.location=(p.x,p.y,z)
        length=ob.data.attributes.new(name='RUBBER_slip_m',type='FLOAT',domain='FACE')
        length.data[0].value=run
        co=ob.data.attributes.new(name='RUBBER_offset',type='FLOAT_VECTOR',domain='FACE')
        co.data[0].vector=(p.x,p.y,base.RUBBER_Z)
        ob.cycles.motion_steps=3
        ob.cycles.use_deform_motion=True
        ob.shape_key_add(name='RUBBER_Developed')
        key=ob.shape_key_add(name='RUBBER_Untouched')
        keys=ob.data.shape_keys
        keys.name='RUBBER_'+name
        for j in (2,3): key.data[j].co.x=0.
        for f,d in zip(frames,ds):
            key.value=1.-d/run
            key.keyframe_insert(data_path='value',frame=float(f))
        action=keys.animation_data.action
        action.name='RUBBER_'+name+'_motion'
        for fc in action.fcurves:
            for pt in fc.keyframe_points: pt.interpolation='LINEAR'
        base.sync(keys)


def _flake_material():
    mat=bpy.data.materials.new('RUBBER_Bonded')
    mat.use_nodes=True
    nt=mat.node_tree
    bsdf=nt.nodes.get('Principled BSDF')
    co=nt.nodes.new('ShaderNodeTexCoord')
    co.location=(-1000,-260)
    grain=nt.nodes.new('ShaderNodeTexNoise')
    grain.location=(-780,-260)
    grain.inputs['Scale'].default_value=386.
    grain.inputs['Detail'].default_value=3.
    nt.links.new(co.outputs['Object'],grain.inputs[0])
    rand=nt.nodes.new('ShaderNodeNewGeometry')
    rand.location=(-980,350)
    amount=nt.nodes.new('ShaderNodeMath')
    amount.location=(-650,360)
    amount.operation='MULTIPLY_ADD'
    amount.inputs[1].default_value=.58
    nt.links.new(rand.outputs['Random Per Island'],amount.inputs[0])
    nt.links.new(grain.outputs[0],amount.inputs[2])
    aged=nt.nodes.new('ShaderNodeValToRGB')
    aged.location=(-430,370)
    for e,t,c in zip(aged.color_ramp.elements,(.43,1.),
                     ((.026,.024,.025,1.),(.136,.107,.086,1.))):
        e.position=t
        e.color=c
    nt.links.new(amount.outputs[0],aged.inputs[0])
    nt.links.new(aged.outputs[0],bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value=.76
    bump=nt.nodes.new('ShaderNodeBump')
    bump.location=(-390,-160)
    bump.inputs['Strength'].default_value=.23
    bump.inputs['Distance'].default_value=.00057
    nt.links.new(grain.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],bsdf.inputs['Normal'])
    return mat


def _flake(verts,faces,g,a,b,bearing):
    # Irregular nubs or drawn narrow strings. A dome, curled arris and
    # feather edge. Bury the foot a little in the film, within our layer.
    n=g.randrange(6,12)
    r=.00072+.0064*g.random()**1.37
    l=r*(g.uniform(4.,9.) if g.random()<.28 else g.uniform(1.05,3.76))
    tilt=bearing+g.uniform(-.24,.24)
    curve=r*g.uniform(-.84,.84)
    z=base.RUBBER_Z-.00006
    h=g.uniform(.00028,.00061)
    u0=g.uniform(-.32,.28)*l
    bias=g.uniform(-.51,.51)
    start=len(verts)
    for j in range(n):
        angle=math.tau*(j+g.uniform(-.24,.24))/n
        u=l*math.cos(angle)*g.uniform(.65,1.13)
        v=r*math.sin(angle)*g.uniform(.58,1.12)*(1.+bias*u/l)
        v+=u*tilt+curve*(u/l)**2
        frac=g.uniform(.61,.91)
        verts.extend(((a+u,b+v,z),(a+frac*u,b+frac*v,z+h*g.uniform(.47,1.03))))
    peak=len(verts)
    verts.append((a+u0,b+tilt*u0,z+1.17*h))
    for j in range(n):
        v=start+j*2
        w=start+(j+1)%n*2
        faces.extend(((v,w,w+1,v+1),(v+1,w+1,peak)))


def _pressed_rolls(col,mat):
    """Short strings of rubber pressed into the gravel.
    Ragged crescent footprint with a thicker, undercut side. Even at
    the curl the entire skin is below the 1.4 mm limit of the layer.
    """
    for k,(a,b,l,span,slope,power,age,count) in enumerate(ROLLS):
        g=random.Random(SEED+SEEDS['pill']+k)
        verts,faces=[],[]
        for j in range(count):
            tip=g.uniform(-.24,.24)*span
            cx=a+tip/slope-g.uniform(.02,.33)*l
            cy=b+tip+g.gauss(0,.034)
            length=g.uniform(.018,.133)*power
            half=g.uniform(.0015,.0075)
            arc=half*g.uniform(-1.97,1.89)
            twist=g.uniform(-.19,.16)
            rise=g.uniform(.00038,.00063)
            n=g.randrange(4,9)
            for i in range(n+1):
                u=i/n
                dx=length*u
                y=cy+twist*dx+arc*4.*u*(1.-u)+half*g.uniform(-.17,.17)
                w=half*(.09+.91*math.sin(math.pi*u)**.53)*g.uniform(.66,1.21)
                h=rise*(.16+.84*math.sin(math.pi*u)**.68)*g.uniform(.76,1.05)
                z=base.RUBBER_Z-.00007
                v=len(verts)
                for scale,t in ((-1.,0.),(-.59,.83),(.23,1.),(1.,0.)):
                    verts.append((cx-dx,y+scale*w,z+t*h))
                if i:
                    for q in (v,v+1,v+2):
                        faces.append((q-4,q-3,q+1,q))
        _mesh(col,'Rolled_edge_%02d'%k,verts,faces,mat)


def _adhered_crumbs(col):
    """Hot shreds pressed into old stains. No loose or airborne rubber."""
    mat=_flake_material()
    _pressed_rolls(col,mat)
    for i in range(CLUSTERS):
        verts,faces=[],[]
        g=random.Random(SEED+SEEDS['crumb']+i)
        for x,y,reach,force,slope in _tears(i):
            for _ in range(int(g.uniform(40,75)*force)):
                run=g.gauss(0,reach*.279)
                a=x+run
                b=y+slope*run+g.gauss(0,.026+abs(run)*.11)
                _flake(verts,faces,g,a,b,slope)
        _mesh(col,'Set_into_stone_%02d'%i,verts,faces,mat)


def build():
    col=bpy.data.collections.new('RUBBER')
    bpy.context.scene.collection.children.link(col)
    _old_film(col)
    _fresh_films(col)
    _adhered_crumbs(col)
