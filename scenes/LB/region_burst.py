"""AS-506, fuel-rich start transient. Shot S3 only.
Keep the material independent of the flow parameters. Everything animated in
the shot is in the packed simulation. Axes, event times and rate from base.
"""
from math import sin, cos, radians
import types
import base
import shared as s
import gas

SEED = 506
QUADRANTS, PORTS, DRAFTS = 4, 3, 8
RES = 150
DOMAIN = ((-22., -22., -4.6), (22., 22., 25.))
# One group per outboard engine. Order from camera left around the viewer
# side to the tower and the back. Each row is a gap in the square well.
# azimuth, bearing of throw, cold diameter, m/s, rise/run, start (s after puff),
# hot arrival (s before breakout), m/s, rise/run, richness, duration after peak.
GAPS = (
    (-146,-141,3.12,64,1.74,-.078,.179,71,1.57,1.15,.064),
    (-132,-112,3.38,66,1.88,-.102,.154,78,1.71,1.48,.133),
    (-107,-112,2.72,52,1.32,-.023,.134,63,1.25,1.12,.105),
    ( -57, -59,2.56,49,1.13, .022,.099,60,1.23, .92,.105),
    ( -39, -34,3.11,56,1.74,-.052,.102,62,1.52,1.08,.123),
    ( -16, -19,2.48,48,1.46,-.003,.082,59,1.32, .83,.017),
    (  26,  45,2.81,55,1.38,-.007,.135,80,1.27,1.51,.178),
    (  43,  54,3.39,59,1.47,-.049,.159,86,1.52,1.67,.152),
    (  58,  68,3.06,58,1.27,-.026,.127,77,1.87,1.32,.129),
    ( 112, 106,2.43,52,1.67, .070,.096,64,1.45,1.04,.169),
    ( 131, 138,3.02,53,1.37, .035,.072,58,1.27, .91,.139),
    ( 163, 170,2.64,48,1.66, .028,.059,61,1.77,1.06,.184),
)


def outlet(src, i):
    """Soot has a head start. Hot mixture shears across the slower plume."""
    a, throw, w, v, uz, delay, advance, u, uz2, fuel, stop = GAPS[i]
    x,y = cos(radians(a)),sin(radians(a))
    r = (base.RIM-1.19)/max(abs(x),abs(y))
    lead = (base.PUFF+.077+.84*delay, base.PEAK-.17+.38*delay)
    glow = (base.FIRE+(.071,.058,.021,.052)[i//PORTS]-advance,
            base.PEAK+stop-(.063,.028,.018,.039)[i//PORTS])
    for hot, (t0,t1) in enumerate((lead,glow)):
        q=src[2*i+hot]
        az=radians(throw+(22,13,11,10,-7,9,-8,-18,-25,-3,-9,-18)[i]*hot)
        q.update(at=(x*r,y*r,base.DECK_Z-(1.47 if hot else 1.48)),
                 size=(w*(.92 if hot else 1.08),)*2,
                 speed=u*(1.35,1.48,1.52,1.41)[i//PORTS] if hot else v*(2.21,2.02,2.12,2.04)[i//PORTS],
                 direction=(cos(az),sin(az),uz2*1.62 if hot else uz*1.93),
                 fuel=fuel if hot else 0.,smoke=.14 if hot else .98,
                 start=base.frame_at(t0),stop=base.frame_at(t1),
                 core=1.,spread=.56 if hot else .51,
                 ramp=(.088 if hot else .091)*base.SLOW)


def drawdown(src):
    """Jet pump in the throat plus air induced over the edges."""
    edge = 2*PORTS*QUADRANTS
    for j in range(DRAFTS):
        q=src[edge+j]
        a=radians(45*j+(9,1,-6,7,-3,-8,5,2)[j])
        skew=a+radians((13,-16,22,-15,-12,15,9,-17)[j])
        speed=(49.,56.,61.,54.,43.,72.,59.,59.)[j]
        slope=(2.7,1.64,2.0,1.86,2.8,2.14,1.9,2.1)[j]
        x,y=cos(a),sin(a)
        q.update(at=(x*12.35,y*12.35,base.DECK_Z+19.63),
                 direction=(-cos(skew),-sin(skew),-slope),size=(9.38,10.7),
                 speed=speed,core=1.26,spread=.127,
                 start=base.frame_at(base.DRAW-.566+.018*((j+2)%4)),
                 ramp=.26*base.SLOW)
    src[-1].update(at=(0.,0.,base.DECK_Z+2.12),speed=167.,size=(12.8,12.8),
                   start=base.frame_at(base.DRAW-.470),ramp=.282*base.SLOW,
                   core=.84,spread=.06)


def simulate(name, box, sources, **opts):
    """Refit the 12 paired sources, 8 air intakes and well of the start preset."""
    assert len(sources)==2*PORTS*QUADRANTS+DRAFTS+1
    for i in range(QUADRANTS*PORTS):
        outlet(sources,i)
    drawdown(sources)
    return gas.simulate(name,box,sources,**opts)


def start_flow(collection,look):
    # launch_gas has no source override keyword. Give just this call its
    # own gas interface so no other builder sees our source adjustments.
    preset=s.launch_gas
    api=types.SimpleNamespace(nozzle=gas.nozzle,opening=gas.opening,simulate=simulate)
    launch=types.FunctionType(preset.__code__,dict(preset.__globals__,_gas=lambda:api),
                              preset.__name__,preset.__defaults__,preset.__closure__)
    launch.__kwdefaults__=preset.__kwdefaults__
    return launch('BURST_S3_start',kind='start',stack=base.STACK,obstacles=base.SOLIDS,
                  collection=collection,look=look,res=RES,box=DOMAIN,seed=SEED,
                  warm=0,fade=0.,swirl=.91,burn=.69,soot=1.23,buoyancy=1.27,detail=1,
                  **base.window(9,base.N+1))


def material():
    m=s.exhaust_material('BURST_EMIT_Start',kind='start',density=4.14,flame_gamma=1.54,
               t_lo=578.,emission=26.6,edge=(1.,.039,.001),heart=(1.,.288,.004),
               color=(.105,.091,.084),glow=0.,anisotropy=.115)
    vol=next(n for n in m.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
    vol.inputs['Density Attribute'].default_value=''
    from region_burst_detail import temper
    temper(m,(1,base.N))
    m.cycles.volume_step_rate=1.19
    return m


def build():
    c=base.package('BURST')
    if base.SID=='S3':
        from region_burst_flow import entrain
        root=start_flow(c,material())
        entrain(root,base.DECK_Z,base.RIM,base.VEHICLE_D*.5,
                base.frame_at(base.PEAK),base.RATE,base.PEAK-base.PUFF)
        from region_burst_eddies import refine
        refine(root)
