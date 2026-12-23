"""E / S4   Florida looking back from AS-506.

Both meshes, transforms and light are from shared.atlantic and flight_sky.
Geography is object-space throughout. Distances in the regional model are
kilometres east/north of LC-39A (FACTS 26), in a local equirectangular chart.
Finer coastal features are an interpretation between the 8K map samples.

    _redistribute     angular spacing only, no new faces
    _map              packed local Cape and wetland masks
    _interior         larger freshwater lakes on the day map
    _tracers          packed, sheared water masses and current boundaries
    _surface          native keys, air-tinted ground and opaque rough water
    _optical_table    two rows of path integrals, camera and reflections
    _atmosphere       uses the existing shell and one directional emission

The open sea behind the departing joint should be the quietest part of
the cut. For colour changes start with the linear values below. Atmosphere
response and upper-air rolloff are in _optical_table. Wind patches are
defined by FETCH. Clouds and all cast cloud shadows belong to LIFE.
"""
import math
import numpy as np
import bpy
import base as b
import shared
import sky

R = b.EARTH_R
SITE = (28.608422, -80.604133)
KX = R * .001 * math.cos(math.radians(SITE[0]))
KY = R * .001
AIR_M = 60000.
COLUMN_SAMPLES = 1537
QUADRATURE = 256
OPTICAL_DEPTH = ((.047,.048,.018),(.096,.052,.028),(.207,.06,.003))
RES = (1280, 4480)
LIMITS = (-78., 26., -222., 136.)
OBLIQUE = .43
SEED = 39011969
# Linear RGB before lighting and attenuation. Keep the deep blues.
SHELF_BLUE = (.0025, .035, .081)
STREAM_BLUE = (.0014, .0066, .029)
SURF_BLUE = (.009, .088, .113)
INLAND = (.0065, .013, .016), (.031, .056, .039)
MARSH_BLUE = (.0038, .013, .025)
DRY_GROUND = (.073, .069, .046)
CONCRETE = (.083, .094, .104)
SAND = (.105, .127, .139)
UPPER_AIR_KM = (1.81, 2.51, 4.42)
THIN_AIR_KM = 11.4
HAZE_RESPONSE = .41
DRIFT = shared.PAD_WIND     # ENU, m/s
STREAM = (-.36, 1.55, 0.) # representative surface speed, m/s
# [north of launch, east of launch]. The cusp is south of the launch head.
# The beach at LC-39A matches shared._barrier in slope and offset.
BEACH = (
    (-225,55.),(-186,52.),(-163,45.6),(-154.,41.1),(-148,39.),(-139.,36.57),
    (-132.,32.67),(-127.36,31.1),(-126.52,31.24),(-125.9,30.77),(-116,27.87),
    (-108,25.05),(-102.,21.72),(-95.,19.22),(-89.71,16.58),(-83.1,14.92),
    (-82.7,14.4),(-79.1,12.36),(-73,10.03),(-65.,6.19),(-61,5.2),(-55,3.3),
    (-46,1.1),(-39,-.31),(-33,-.53),(-27,.23),(-23,1.8),(-20.,3.8),
    (-18.,5.63),(-16.,7.7),(-15.4,7.87),(-14.,7.38),(-10.,4.59),
    (-7.2,3.32),(-4,2.25),(0,1.08),(2.6,.37),(6.,-1.26),(11.,-4.2),
    (17.,-7.47),(21.,-10.08),(27.,-14.42),(33.,-18.62),(41.2,-23.12),
    (46.8,-26.09),(49.6,-27.22),(51.1,-27.98),(52.,-28.41),
    (52.5,-29.12),(53.2,-29.52),(56.,-30.77),(61.,-33.81),
    (68.,-38.67),(76.,-42.83),(84.,-46.13),(91.,-48.82),
    (102.,-53.11),(117.,-58.6),(140.,-66.7))
# [north, west bank, east bank]   dry slivers between channels are islands.
INDIAN = (
    (-61,1.9,4.5),(-56,.05,2.9),(-51,-3.,.1),(-46,-4.75,-1.39),
    (-42,-6.28,-2.71),(-34,-10.9,-5.4),(-30,-11.45,-6.7),(-26,-10.73,-7.6),
    (-22,-11.96,-8.64),(-16,-13.73,-10.56),(-12,-15,-9.79),(-9,-16.5,-10.17),
    (-5,-17.2,-10.2),(-2,-18.6,-10.55),(1,-18.3,-11.8),(4,-18.5,-13.6),
    (8,-21.56,-16.5),(12,-24.05,-19.3),(16,-24.22,-21.2),(20,-23.6,-23.6))
BANANA = (
    (-51,.85,.85),(-47,-.84,.4),(-41,-3.08,-.97),(-32,-4.86,-1.45),
    (-26,-4.73,-.9),(-23,-4.29,.22),(-18,-5.17,.03),(-15,-6.42,1.6),
    (-11,-5.13,1.86),(-8,-3.87,1.53),(-6,-2.8,.65),(-3,-1.45,-1.45))
MOSQUITO = (
    (6,-5.,-5.),(8,-6.2,-3.87),(12,-11.3,-5.48),(16,-15.21,-7.8),
    (20,-16.22,-10.84),(27,-20.81,-15.4),(35,-22.94,-20.76),
    (39,-24.18,-22.84),(43,-25.89,-24.68),(49,-29.42,-28.15),
    (52,-31.67,-29.54),(54,-32.27,-31.11),(56,-32.86,-32.86))
INLETS = ((-126.7,.32),(-83.,.19),(-22.7,.31),(52.,.45))
# St Johns marsh and channel centre relative to the site. Width of the
# floodplain varies greatly between the chain of shallow lakes.
RIVER = (
    (-92,2.,1.),(-82,-2.,3.),(-73,-10.,3.1),(-59,-15.,2.1),
    (-47,-22.,3.6),(-39,-22.,2.3),(-35,-24.,3.),(-28,-23.,4.5),
    (-22,-25.,4.5),(-17,-29.,4.1),(-12,-30.,2.5),(-7,-30.,3.2),
    (-3,-28.,2.2),(1,-31.,3.7),(4,-35.,1.1),(9,-37.,1.8),
    (13,-38.,2.3),(17,-42.,1.4),(20,-45.,1.))
LAKES = ((-24.4,-25.3,3.45,5.6,.25),(-22.3,-41.3,1.6,3.,-.12),
         (-15.,-55.,2.1,4.,.28),(-28.,-16.,1.55,1.7,.3),
         (-29.6,-13.,1.7,1.5,.8),(-30.2,-9.,.96,1.85,.42),
         (-28.7,-2.,.93,1.78,-.42),(-39.,13.2,3.25,4.3,.38))
# Marsh coves, flats and low spits on both sides of the two rivers.
# x,y, two radii, shear (west with north), water bias
MARSH = (
    (-5.,3.3,4.3,10.7,.32,.42),(-5.,-3.6,4.6,2.9,-.35,.5),
    (-7.3,-11.2,1.1,9.8,.27,.3),(-10.,-2.,1.3,4.1,.1,.37),
    (-14.7,12.,4.3,10.5,.52,.59),(-19.,18.4,5.2,7.1,.43,.44),
    (-24.7,34.,3.,19.,.49,.54),(-28.6,46.,1.54,7.8,.5,.44),
    (-.4,-3.8,1.14,5.2,.35,.52),(1.1,-14.6,2.8,5.8,.33,.64),
    (-14.7,-17.2,1.8,4.2,.43,.4),(-6.,-34.,1.7,11.,.31,.51))
# Low sheltered reaches with spits, narrow inlets and unresolved breakers.
SPITS = ((-2.9,-23.9,1.2,5.4,.49),(-13.9,6.,.56,3.9,.46),
         (-4.8,-14.5,1.1,2.1,-.65),(-16.,20.,1.23,7.,.4),
         (-10.8,14.,.6,5.,.43),(-25.21,42.,.86,9.,.45))
# Broad eddy boundaries, shallow streaks and wind lanes are in Earth space.
SHELF = ((18.,-54.,9.,28.),(21.,-13.,18.,11.),(-4.,57.,13.,28.))
FETCH = ((59.,-64.,18.,32.),(52.,68.,16.,29.),(72.,12.,16.,25.),(13.,-29.,11.,22.))
HAZE = ((-264.,-209.,123.,48.),(-93.,-46.,54.,31.),(-184.,72.,144.,65.))


# The Florida Current meets the bank obliquely. Tracers at 119 m grid
# spacing are pulled north past the shoals, while approaching the swift
# core the shearing increases. No wave displacement at this distance.
BASIN = (-25.,150.,-177.,126.)
CURRENT_RES = (1472, 2544)
ROTORS = (  # cross-shelf km, N km, radii, angle swept in core (radians)
    (48.,13.,11.,22.5,-3.16), (31.,-29.,7.2,10.,2.57),
    (53.,-47.,10.,19.,-1.7), (71.,-11.,15.,19.,.94),
    (47.,68.,13.,23.,3.), (35.,48.,7.5,10.,-2.9),
    (17.8,-3.4,8.6,11.,2.8), (29.,6.,4.1,5.2,-2.5),
    (26.,-71.,9.6,14.,2.3), (27.,32.,8.,12.,1.63),
    (14.,12.,4.,6.,-2.2), (59.,24.,6.,8.,-1.7),
    (9.,-18.,5.,6.,-1.96), (84.,61.,15.,17.,-2.3),
    (35.,-4.,5.5,7.2,-1.77), (39.,23.,3.6,6.4,-2.25),
    (53.,-13.,4.2,8.1,2.3), (65.,19.2,6.7,11.6,-1.7),
    (78.,23.,8.3,11.,2.26), (14.,27.,2.44,7.3,1.75),
    (22.,7.,3.1,3.4,-1.56), (67.,-46.,4.8,7.4,-1.96),
    (43.,-80.,9.8,12.7,-2.4), (63.,56.,6.7,13.6,2.46))


# The broad clearings from the first reel. Shared.cape south approach
# and west leg, FACTS 26, L01/L03. Other land use and causeways are
# reconstructed. Centres on the barrier, no modern landing strip.
PAD_CLEARINGS=((0.,0.),(-1.73,2.13))
PAVEMENT=(
    (.065,.63,((0.,-.43),(0.,-.61),(-1.15,-2.682),(-5.2,-2.682))),
    (.063,.56,((-1.73,1.79),(-2.05,.81),(-2.05,-2.682))),
    (.094,.55,((-4.72,-2.82),(-5.24,-5.5),(-5.13,-10.85),(-5.5,-12.))),
    (.078,.59,((-16.1,-10.79),(-12.55,-10.79),(-9.95,-10.35),(-4.75,-10.35),
                (-1.9,-11.16),(1.35,-9.78),(3.86,-11.08))),
    (.081,.48,((-15.75,-24.6),(-12.41,-24.65),(-6.32,-25.01),(-.54,-24.64))),
    (.055,.49,((-12.42,-28.2),(-9.53,-28.34),(-6.4,-28.25),(-3.3,-28.41),(-.15,-28.42))),
    (.052,.52,((-17.37,1.85),(-14.6,2.64),(-10.97,2.71),(-7.55,3.17),(-4.93,3.27))),
    # Pale strips in L01 and L03. Other short service routes between
    # the filled ground and the port are reconstructed.
    (.057,.56,((-4.65,-2.03),(-4.8,1.65),(-4.93,3.27),(-5.42,5.74))),
    (.047,.63,((-7.89,2.95),(-7.71,.14),(-6.68,-1.38),(-5.15,-2.09))),
    (.061,.54,((-5.18,-5.86),(-2.3,-5.88),(-1.04,-6.23),(.64,-6.63),(1.3,-7.15))),
    (.053,.59,((.49,-.78),(1.2,-3.85),(1.65,-6.4),(2.4,-8.62),(3.49,-10.83),
               (4.78,-13.29),(5.93,-14.47),(5.19,-16.25),(3.63,-17.94),(1.91,-21.63))),
    (.044,.6,((-2.89,-2.77),(-2.81,-4.33),(-2.3,-5.88))),
    (.056,.49,((-6.18,-11.19),(-7.07,-15.2),(-6.82,-19.49),(-5.56,-24.65),
               (-5.02,-27.97),(-5.38,-32.07),(-5.55,-35.44))),
    (.069,.55,((-20.43,-9.5),(-16.1,-10.79),(-15.24,-8.72),(-16.38,-5.18),
               (-18.01,-3.61),(-19.07,.22),(-20.32,4.49))),
    (.064,.51,((-19.27,-2.71),(-17.98,-6.1),(-17.04,-11.82),(-15.37,-16.43),
               (-13.57,-20.2),(-12.17,-24.77),(-11.27,-29.13),(-10.32,-32.78))),
)
GROVES=((-36.,-62.,8.,28.,-.29),(-18.,-54.,7.,13.,.34),
        (-41.,-26.,10.,18.,-.15),(-47.,-7.,15.,6.,.2),
        (-21.,-4.5,3.,9.,.34),(-13.6,-25.,4.,12.,.23),
        (-15.,-77.,5.,22.,.46),(-43.,32.,8.,14.,.31))


# Suspended sand in the shallows. [origin x,y, offshore x span,
# northing swept, arc deflection, half width, visibility]. Reconstructed
# broken fan of shoals seaward of the Cape, one shorter streak at Sebastian.
SHOALS=(
    (7.72,-15.43,13.7,-4.1,1.74,1.,.55),
    (7.16,-14.22,18.,-1.45,1.03,.54,.46),
    (7.16,-14.22,14.3,1.55,2.34,.83,.24),
    (6.6,-17.56,8.,-5.54,-1.25,.51,.31),
    (-.33,.51,10.7,7.12,.73,.52,.32),
    (-5.,11.,9.42,7.11,-1.25,.85,.21),
    (15.,-83.1,7.8,2.42,.6,.81,.34))


def _redistribute(obj, radius):
    """Concentrate the supplied mesh's rings over the visible cap.

    Keep every quad and both poles. A uniform 512x256 globe has a
    chord error of order 200 m at this latitude, larger than one pixel
    in the foreground. Here the same quads approximate the cap to ~5 m.
    """
    mesh = obj.data
    ns = int(round((2*len(mesh.polygons))**.5))
    nt = ns//2
    assert ns*nt == len(mesh.polygons) and len(mesh.vertices) == ns*(nt-1)+2
    # Span the entire visible Earth and blend spacing well out of sight.
    lat, lon = b.SEA_LATLON
    def grid(x, anchor, extent):
        return np.interp(x,[0,.16,.84,1], [extent[0],anchor-13,anchor+13,extent[1]])
    u = np.deg2rad(grid(np.arange(ns)/ns, lon, (lon-180, lon+180)))
    w = np.deg2rad(grid(np.arange(1,nt)/nt, lat, (-90,90)))[:,None]
    verts = np.empty((len(mesh.vertices),3),np.float32)
    mid = verts[1:-1].reshape(nt-1,ns,3)
    mid[:,:,0] = np.cos(w)*np.cos(u)*radius
    mid[:,:,1] = np.cos(w)*np.sin(u)*radius
    mid[:,:,2] = np.sin(w)*radius
    verts[0] = (0.,0.,-radius)
    verts[-1] = (0.,0.,radius)
    mesh.vertices.foreach_set('co',verts.ravel())
    mesh.update()


# Kilometres from the launch complex. Selected dark shapes from the
# supplied day map, whose texels here are about 4.3 x 4.9 km. Each row
# gives N, W and E shore offsets. Resolve drowned margins separately from
# the large-scale 8K ocean mask, which omits fresh water.
INTERIOR=(-188.,12.,-236.,149.)
PENINSULA=(
    ((-210.,-15.,-15.),(-206.,-21.,-8.),(-201.,-28.,-5.),
     (-196.,-33.,-3.),(-190.,-34.,-2.),(-185.,-40.,-2.5),
     (-180.,-34.,-4.),(-175.,-30.,-6.),(-170.,-25.,-9.),
     (-164.,-20.,-12.),(-160.,-17.,-17.)),   # Okeechobee
    ((63.,-94.,-94.),(69.,-98.,-91.),(74.,-102.,-91.),
     (79.,-101.,-92.),(83.,-99.,-94.),(86.,-97.,-97.)),  # George
    ((-88.,-63.,-63.),(-82.,-68.,-61.),(-79.,-68.,-58.),
     (-75.,-71.,-60.),(-70.,-72.,-64.),(-67.,-68.,-68.)),
    ((-147.,-64.,-64.),(-141.,-69.,-62.),(-134.,-71.,-61.),
     (-131.,-68.,-65.),(-128.,-70.,-70.)),
    ((-102.,-15.,-15.),(-97.,-19.,-15.),(-91.,-19.5,-11.),
     (-87.,-17.,-12.),(-83.,-16.,-16.)),
    ((-51.,-80.,-80.),(-47.,-83.,-78.),(-41.,-84.,-77.),
     (-37.,-79.,-75.),(-33.,-78.,-78.)),
    ((-45.,-72.,-72.),(-42.,-72.,-66.),(-37.,-71.,-64.),
     (-32.,-67.,-65.),(-29.,-68.,-68.)),
    ((2.,-96.,-96.),(5.,-99.,-92.),(10.,-101.,-90.),
     (13.,-95.,-89.),(15.,-94.,-94.)),
    ((9.,-118.,-118.),(17.,-121.,-113.),(20.,-120.,-110.),
     (24.,-116.,-116.)),
    ((14.,-82.,-82.),(21.,-87.,-80.),(24.,-85.,-79.),(27.,-83.,-83.)),
    ((-64.,-68.,-68.),(-60.,-71.,-67.),(-57.,-70.,-64.),(-53.,-67.,-67.)),
    ((-90.,-81.,-81.),(-85.,-84.,-79.),(-80.,-81.,-77.),(-77.,-79.,-79.)),
    ((-79.,-77.,-77.),(-75.,-79.,-75.),(-72.,-75.,-73.),(-69.,-73.,-73.)),
    ((89.,-92.,-92.),(94.,-96.,-89.),(99.,-96.,-92.),(102.,-94.,-94.)),
    ((90.,-85.,-85.),(98.,-91.,-85.),(104.,-87.,-83.),(109.,-84.,-84.)),
)


def _interpolate(grid,i,j,u,v):
    """Bilinear lookup at smoothstep coordinates within each random cell.
    Flattening keeps the four large lookups on a single contiguous axis.
    The last row and column are padding for i+1, j+1.
    """
    stride=grid.shape[1]
    off=i+j*stride
    line=grid.ravel()
    def row(offset):
        return (line.take(offset,mode='clip')*(1.-u)
                +line.take(offset+1,mode='clip')*u)
    return row(off)*(1.-v)+row(off+stride)*v


class Chart:
    """A strip sheared parallel to the coast. The final samples are
    georeferenced to *unwarped* longitudes and latitudes."""
    def __init__(self):
        nx,ny=RES
        l,r,s,n=LIMITS
        self.y=(s+(np.arange(ny,dtype=np.float32)+.5)*((n-s)/ny))[:,None]
        self.x=l+(np.arange(nx,dtype=np.float32)+.5)*((r-l)/nx)-OBLIQUE*self.y
        self.rng=np.random.default_rng(SEED)
        self.backwater=np.zeros_like(self.x)
        self.wetland=np.zeros_like(self.x)
        self.shoal=np.zeros_like(self.x)
        self.coast=(self.profile(BEACH) + .045*self.lines(2.)+
                    .018*self.lines(.51)+.012*self.lines(.19))
        self.d=self.x-self.coast

    def lines(self,step):
        s,n=LIMITS[2:]
        stops=np.arange(s-1,n+step+1,step)
        return np.interp(self.y,stops,self.rng.normal(0,1,len(stops))).astype(np.float32)

    def profile(self,table,col=1):
        a=np.array(table)
        return np.interp(self.y,a[:,0],a[:,col]).astype(np.float32)

    def area(self,ypos,k):
        return slice(*np.searchsorted(self.y.ravel(),[ypos-k,ypos+k]))

    def turbulence(self,sl,km,stretch=1.,shear=.32):
        """Local value field. Use short slices for the finest channels."""
        y=self.y[sl]
        if km<.15:
            return self.rng.random(self.x[sl].shape,dtype=np.float32)-.5
        ux=(self.x[sl]+y*shear)/km
        uy=(y-y[0])/(stretch*km)
        ux-=ux.min()
        ix=ux.astype(np.int32)
        iy=uy.astype(np.int32)
        p,q=ux-ix.astype(np.float32),uy-iy.astype(np.float32)
        p*=p*(3-2*p)
        q*=q*(3-2*q)
        grid=self.rng.random((2+iy.max(),2+ix.max()),dtype=np.float32)-.5
        return _interpolate(grid,ix,iy,p,q)


def _edge(v,width=.16):
    return np.clip(.5+v/width,0,1)


def _estuaries(a):
    for table,scallop in ((INDIAN,.92),(BANANA,.94),(MOSQUITO,.57)):
        w,e=(a.profile(table,i)+scallop*(.48*a.lines(1.6)+.19*a.lines(.52)+.076*a.lines(.15)) for i in (1,2))
        lo,hi=table[0][0],table[-1][0]
        sl=a.area(.5*(lo+hi),.5*(hi-lo))
        # Insets, narrows, fingers of salt marsh.
        bank=np.minimum(a.x[sl]-w[sl],e[sl]-a.x[sl])
        bank+=scallop*(.34*a.turbulence(sl,.25)+.12*a.turbulence(sl,.12))
        a.backwater[sl]=np.maximum(a.backwater[sl],_edge(bank,.21))
        a.wetland[sl]=np.maximum(a.wetland[sl],_edge(1.-abs(bank),1.6)*.54)
    # Long southern lagoon behind the narrow barrier islands
    width=2.8+.8*a.lines(8.)+.28*a.lines(2.)
    back=.79+.14*a.lines(3.)+.097*a.lines(.44)
    south=_edge(np.minimum(-a.d-back,a.d+np.maximum(width,1.6)))*_edge(-a.y-57.,6.)
    a.backwater=np.maximum(a.backwater,south)
    for yi,h in INLETS:
        sl=a.area(yi,2.9)
        d=a.d[sl]
        throat=_edge(h*.6+.048*a.lines(.25)[sl]-abs(a.y[sl]-yi-.19*d),.13)
        a.backwater[sl]=np.maximum(a.backwater[sl],throat*_edge(3.+d,.33))
        plume=np.exp(-.22*((a.y[sl]-yi-.53*d)**2+.46*d*d))
        a.shoal[sl]=np.maximum(a.shoal[sl],plume)


def _northern_barrier(a,ground,light):
    """Follow the sweep of the 8K day map into the distance. The narrow
    channel and intervening strips at the mouth are reconstructed.
    """
    sl=a.area(68.,35.)
    y=a.y[sl]
    d=a.d[sl]
    broken=a.turbulence(sl,.58,2.,.46)+.51*a.turbulence(sl,.18,1.6,.52)
    # Halifax River. The widest part just north of the Ponce inlet is
    # threaded by mud flats and low islands. Tapering into Tomoka Basin.
    flank=.84+.19*a.lines(1.94)[sl]+.092*a.lines(.32)[sl]
    width=np.interp(y,[50.,52.,54.,59.,61.,68.,71.,76.,81.,84.,92.,100.],
                      [0.,1.65,2.46,1.5,.88,1.,.89,.46,.52,1.1,.22,.04]).astype(np.float32)
    bank=np.minimum(-d-flank,d+flank+width)
    channel=_edge(bank+.46*broken,.21)*_edge(y-51.,1.6)*_edge(96.-y,7.)
    tidal=_edge(8.-abs(y-54.),6.)*_edge(1.64-abs(d+1.72),.59)
    channel=np.maximum(channel,tidal*_edge(.08-broken,.45))
    channel*=1.-tidal*_edge(broken-.31,.47)
    # Drainage and irregular stands of palms inland of the strip
    # of pale development. Soft partial coverage beside the channel.
    inland=_edge(2.-abs(d+3.36+.48*broken),1.28)*_edge(25.-abs(y-68.),8.)
    ridge=_edge(.37-abs(d+.56),.36)*_edge(17.-abs(y-67.),6.)
    rows=a.turbulence(sl,.24,1.6,.52)
    tracts=a.turbulence(sl,1.46,1.32,.44)
    band=_edge(.21+.76*broken+.69*rows+tracts,.6)*(.56*inland+.49*ridge)
    a.backwater[sl]=np.maximum(a.backwater[sl],channel)
    ground[sl]*=1.-channel
    light[sl]=np.maximum(light[sl],ground[sl]*band)
    # Silt and foam downstream of the throat, diverging from the beach.
    f=np.clip(d/9.,0.,1.)
    wake=(y-52.-3.6*f*f-.71*broken)/(.56+1.48*f)
    silt=.38*np.exp(-wake*wake)*_edge(.56-f,.88)*_edge(d-.28,.55)
    light[sl]=np.maximum(light[sl],silt*(1.+.4*broken))


def _southern_barrier(a,ground,light):
    """Vary the backshore along the Indian River Lagoon. The long sandy
    runs are only a few pixels wide in the south of the shot."""
    sl=a.area(-109.,55.)
    d,y=a.d[sl],a.y[sl]
    parcels=a.turbulence(sl,.42,1.37,.37)+.58*a.turbulence(sl,.18,1.,.48)
    marsh=a.turbulence(sl,1.7,2.,.45)+.4*a.turbulence(sl,.54,2.6,.24)
    # Oyster beds and low islets in the broad stretches of the lagoon.
    bank=_edge(1.23-abs(d+2.5+.34*marsh),.45)
    muddy=_edge(.55-abs(parcels+.74*marsh+.86),.31)
    fade=_edge(49.-abs(y+110.),7.)
    islets=muddy*bank*fade
    ground[sl]=np.maximum(ground[sl],islets)
    a.backwater[sl]*=1.-islets
    # Intermittent clear patches are concentrated at the two old ports.
    towns=_edge(11.-abs(y+127.),7.)+.79*_edge(9.-abs(y+105.),8.)
    parcels=_edge(.18+parcels+.83*marsh,.56)
    plain=_edge(2.7-abs(d+5.1-1.6*marsh),1.49)
    developed=(.32+.26*towns)*parcels*plain*ground[sl]*fade
    light[sl]=np.maximum(light[sl],developed)
    # Uneven wash immediately offshore. Keep the banks low-contrast.
    shallows=_edge(.66-abs(d-1.1-.47*marsh),.76)
    light[sl]=np.maximum(light[sl],.35*shallows*fade*_edge(.21+marsh,.41))


def _st_johns(a):
    """Soft dark floodplain, with a narrower, more reflective flooded core."""
    sl=a.area(-36.,56.)
    x,y=a.x[sl],a.y[sl]
    centre=a.profile(RIVER,1)+a.lines(3.)*.87+a.lines(.8)*.46+a.lines(.36)*.14
    d=x-centre[sl]
    width=a.profile(RIVER,2)[sl]
    # Tannin stain permeates the lower shore of the drainage basin
    field=(a.turbulence(sl,2.4,1.4)+.7*a.turbulence(sl,.76,1.7)+
           .45*a.turbulence(sl,.24)+.19*a.turbulence(sl,.13))
    soft=_edge(1.-abs(d)/width+field*.75,.85)*_edge(55.-abs(y+36.),6.)
    a.wetland[sl]=np.maximum(a.wetland[sl],soft)
    ponds=soft*_edge(.38-abs(.91+field),.44)
    a.backwater[sl]=np.maximum(a.backwater[sl],np.maximum(ponds,_edge(.081-abs(d),.16)))
    # The lakes bleed into the tangled smaller channels.
    for xi,yi,rx,ry,shear in LAKES:
        sl=a.area(yi,ry*1.6)
        dy=a.y[sl]-yi
        disturb=(.63*a.turbulence(sl,2.)+.32*a.turbulence(sl,.88)+
                 .25*a.turbulence(sl,.3)+.12*a.turbulence(sl,.13))
        dx=a.x[sl]-xi+shear*dy+.42*a.lines(1.32)[sl]
        q=1.-(dx/rx)**2-(dy/ry)**2+1.39*disturb
        a.backwater[sl]=np.maximum(a.backwater[sl],_edge(q,.22))
        a.wetland[sl]=np.maximum(a.wetland[sl],_edge(q+.5,.61))


def _flats(a):
    """Stranded old shorelines running obliquely through the refuge.
    From orbit the surrounding shallows, roads and ponds merge into them."""
    for xi,yi,w,h,shear,bias in MARSH:
        sl=a.area(yi,1.42*h)
        dx,dy=a.x[sl]-xi,a.y[sl]-yi
        q=((dx+shear*dy)/w)**2+(dy/h)**2
        fluted=(a.turbulence(sl,.49,3.8,shear)+.84*a.turbulence(sl,.24,2.8,shear)+
                .47*a.turbulence(sl,.16,1.4,shear)+.39*a.turbulence(sl,1.6,1.,shear))
        shelf=_edge(1.-q+.25*fluted,.6)*_edge(-a.d[sl]-.24,.14)
        a.wetland[sl]=np.maximum(a.wetland[sl],shelf)
        a.backwater[sl]=np.maximum(a.backwater[sl],shelf*_edge(bias-.56+fluted,.34))
    for xi,yi,w,h,shear in SPITS:
        sl=a.area(yi,h*1.4)
        dx,dy=a.x[sl]-xi,a.y[sl]-yi
        q=((dx+shear*dy)/w)**2+(dy/h)**2
        knots=a.turbulence(sl,.43,1.7,shear)+.8*a.turbulence(sl,.19,1.5,shear)
        exposed=_edge(.76-q+knots,.44)
        a.backwater[sl]*=1.-exposed
        a.wetland[sl]=np.maximum(exposed,a.wetland[sl])


def _shoals(a):
    """Tapered stirred tongues over the long bars beyond the headland."""
    for x0,y0,length,extent,curve,width,gain in SHOALS:
        sl=a.area(y0+.5*extent,abs(extent)*.5+abs(curve)+width*4)
        f=np.clip((a.x[sl]-x0)/length,0.,1.)
        offset=a.y[sl]-y0-extent*f-curve*f*(1.-f)*4.
        stir=a.turbulence(sl,.84,1.12,.25)
        fringes=a.turbulence(sl,.27,.76,.1)
        striation=(offset/width+stir*.72+fringes*.42)/(1.+.32*f)
        along=_edge(f-.115,.23)*_edge(.72-f,.56)
        plume=gain*along*np.exp(-striation**2)*(1.+stir*.63+.38*fringes)
        a.shoal[sl]+=plume*_edge(a.d[sl]-.57,1.1)


def _islands(a):
    """Ragged island chains on the lee of the Holocene dune ridges.

    At 80 m these are clusters, not surveyed outlines. Narrow the gaps
    unequally, following the long axis of the two lagoons. Keep the outer
    Atlantic-facing beach continuous except at the four actual openings.
    """
    rng=np.random.default_rng(SEED+85)
    # centres and widths of island groups in wet ground. Stop at the
    # shoal edge to avoid drawing a row of artificial islands offshore.
    for cx,cy,shear,w,h,num in (
            (-3.8,-19.,.29,.68,4.2,6),(-1.45,-10.7,.37,.63,3.2,4),
            (-11.7,-6.5,.20,.9,5.4,5),(-16.3,3.7,.39,.83,5.6,5),
            (-12.9,16.3,.64,1.08,7.3,7),(-21.,32.,.42,.63,5.,4)):
        for _ in range(num):
            dy=rng.normal(0.,h*.51)
            y=cy+dy
            x=cx-shear*dy+rng.normal(0.,w*.67)
            sx,sy=w*rng.uniform(.18,.52),rng.uniform(.34,1.81)
            sl=a.area(y,sy*1.35)
            across=a.x[sl]-x+(shear+rng.uniform(-.21,.14))*(a.y[sl]-y)
            q=(across/sx)**2+((a.y[sl]-y)/sy)**2
            ragged=a.turbulence(sl,.23,2.2,shear)+.52*a.turbulence(sl,.10)
            dry=_edge(.89-q+.89*ragged,.66)*_edge(-a.d[sl]-.56,.35)
            a.backwater[sl]*=1.-dry
            a.wetland[sl]=np.maximum(a.wetland[sl],.8*dry)
    # Straight navigation channel through the Canaveral barrier at the port,
    # with the two irregular basins behind the throat. No extra ocean cuts.
    sl=a.area(-22.8,2.3)
    x,y=a.x[sl],a.y[sl]+22.8
    ripple=a.turbulence(sl,.28)
    wide=_edge(.79-((x+.51)/1.09)**2-((y-.3)/.54)**2+.34*ripple,.24)
    dock=_edge(.32-np.maximum(abs(x-1.11),abs(y+.14)*.51),.15)
    mouth=_edge(.12-abs(y-.085*(x-1.4)),.14)*_edge(1.72-abs(x-1.47),.42)
    a.backwater[sl]=np.maximum(a.backwater[sl],np.maximum(wide,np.maximum(mouth,dock)))


def _banks(a):
    """Bright suspended fines dispersed seaward, with rip channels.
    Large streaks are fragmentary even when integrated over a pixel.
    """
    # Use a short distance strip. The scene is seen almost along the
    # shoreline, so cross-shore changes over 0.3 to 5 km survive the lens.
    sl=a.area(-40.,143.)
    d=a.d[sl]
    field=(a.turbulence(sl,1.8,4.,.48)+.69*a.turbulence(sl,.68,2.2,.51)
           +.39*a.turbulence(sl,.28,1.8,.28)+.22*a.turbulence(sl,.11))
    shelf=np.maximum(1.35,3.55+1.23*a.lines(11.)[sl]+.68*a.lines(3.32)[sl])
    x=np.maximum(d,0.)/shelf
    fringe=np.exp(-x*1.49)*np.clip(.51+.48*field,.16,.85)
    bar=np.exp(-((x-.83-.44*field)/.24)**2)*_edge(field+.02,.75)
    lace=np.exp(-((x-.32-.17*field)/.094)**2)*_edge(.22-field,.73)
    flock=np.clip(.73+.38*a.lines(10.5)[sl]+.175*a.lines(3.3)[sl],.13,1.14)
    water=flock*(fringe+.44*bar+.21*lace)*_edge(d-.044,.19)
    a.shoal[sl]+=water*_edge(135.-abs(a.y[sl]+40.),14.)


def _littoral(a):
    """Exposed sand between offshore sediment and wet ground."""
    _shoals(a)
    _banks(a)
    # Gaps on a few length scales. Never outline the whole peninsula.
    sand=np.clip(.46+.45*a.lines(5.5)+.39*a.lines(1.76)+
                 .19*a.lines(.44)+.12*a.lines(.15),0.,1.)
    # Feather, then break up suspended sediment. It is the shoals and
    # inlet plumes which should read through the blue, not the beach.
    wash=np.exp(-np.maximum(0,a.d)/np.maximum(1.2,3.1+1.4*a.lines(8.)))
    roll=np.clip(.69+.22*a.lines(15.)+.19*a.lines(4.),.2,1.)
    beach=_edge(.085+.081*sand-abs(a.d+.070),.16)
    # Preserve intermittent breakers on the exposed headland.
    # Their sandy water extends beyond the dry crown of the beach.
    breaker=_edge(6.9-abs(a.y+15.),4.4)*_edge(.093-abs(a.d-.053),.23)
    sand=(beach*(.025+.94*sand**1.6)+breaker*roll*.31)*_edge(.53-a.backwater,.28)
    silt=.12*roll*wash*_edge(a.d,.47)+.92*a.shoal
    return np.clip(sand,0.,1.),np.clip(silt*_edge(a.d,.14),0.,1.)


def _raised(a,ground,light,sl,coverage,value):
    """Thin features contribute in proportion to the area of a texel."""
    ground[sl]=np.maximum(ground[sl],coverage)
    light[sl]=np.maximum(light[sl],coverage*value)


def _cape(a,ground,light):
    # Counterpart of the pale octagons and river-stone tracks of A.
    for xi,yi in PAD_CLEARINGS:
        sl=a.area(yi,.73)
        dx,dy=abs(a.x[sl]-xi),abs(a.y[sl]-yi)
        distance=np.maximum(np.maximum(dx,dy),(dx+dy)*.7071)
        wall=_edge(.54-distance,.13)
        sand=.48+.17*_edge(.07-abs(.486-distance),.14)+.27*_edge(.126-distance,.1)
        _raised(a,ground,light,sl,wall,sand)
    # Roads and narrower embankments, below pixel size in long sections.
    for width,value,chain in PAVEMENT:
        for (x0,y0),(x1,y1) in zip(chain,chain[1:]):
            sl=a.area((y0+y1)*.5,abs(y1-y0)*.5+.29)
            x,y=a.x[sl]-x0,a.y[sl]-y0
            dx,dy=x1-x0,y1-y0
            f=np.clip((dx*x+dy*y)/(dx*dx+dy*dy),0.,1.)
            offset=np.hypot(x-f*dx,y-f*dy)
            weight=_edge(.5*width-offset,.118)*min(1.,width/.08)
            _raised(a,ground,light,sl,weight,value*1.47)
    # Handling area west of the track and its irregular basin on the south.
    sl=a.area(-2.9,1.2)
    dx,dy=a.x[sl]+4.67,a.y[sl]+2.61
    flat=_edge(.69-np.maximum(abs(dx),abs(dy)),.22)
    _raised(a,ground,light,sl,flat,.535+a.turbulence(sl,.15)*.32)
    basin=_edge(.42-np.hypot(dx-.55,dy+.84),.16)
    ground[sl]*=1.-basin
    a.backwater[sl]=np.maximum(a.backwater[sl],basin)


def _cultivation(a,ground,light):
    # Mottled blocks cut out of pine cover and low scrub. Broken up by
    # wet ground and drainage taking precedence over the property lines.
    for xi,yi,rx,ry,shear in GROVES:
        sl=a.area(yi,1.48*ry)
        dx,dy=a.x[sl]-xi,a.y[sl]-yi
        q=((dx+shear*dy)/rx)**2+(dy/ry)**2
        d=a.turbulence(sl,3.7,1.1)+a.turbulence(sl,1.51,1.6)*.49
        zone=_edge(.83-q+d,.72)*_edge(.37-a.wetland[sl],.45)
        # Mixed broad fields and smaller parcels, mostly unresolved.
        def parcels(step_x,step_y,theta):
            def cuts(u,step):
                span=u.max()-u.min()
                widths=a.rng.uniform(.48,1.78,int(2.1*span/step)+4)
                return np.searchsorted(np.cumsum(widths*step),u-u.min())
            y=cuts(dy+theta*dx,step_y)
            shift=a.rng.normal(0.,.46*step_x,y.max()+1)
            x=cuts(dx-theta*dy+shift[y],step_x)
            lut=a.rng.random((y.max()+1,x.max()+1),dtype=np.float32)
            return lut[y,x]
        angle=a.rng.uniform(-.12,.19)
        rows=parcels(a.rng.uniform(.64,1.24),a.rng.uniform(.67,1.41),angle)
        lots=parcels(.33,.2,angle)
        stripes=a.turbulence(sl,.21,2.,angle)
        tone=(.221+.211*rows+.134*lots+.24*stripes)
        planted=zone*_edge(rows-.36+.6*stripes+.135*lots,.59)*ground[sl]
        light[sl]=np.maximum(light[sl],tone*planted)
    # Small clearings on the edge of the settled strip.
    sl=a.area(-18.,37.)
    west=a.profile(INDIAN)[sl]-1.24
    x,y=a.x[sl],a.y[sl]
    scatter=a.turbulence(sl,.39,1.27,.15)
    station=a.turbulence(sl,.19)
    spread=np.exp(-((x-west)/1.64)**2)*_edge(32.-abs(y+19.),6.1)
    area=spread*_edge(scatter+.4*station+.21,.39)
    light[sl]=np.maximum(light[sl],ground[sl]*area*(.33+.18*station))


def _dune_ridges(a,ground,light):
    """Pale dry ridges recur between the parallel flooded hollows in L01.
    This is local to the refuge. Keep the broad channels open and break
    up consecutive ridges at the filled approaches and the higher scrub.
    """
    sl=a.area(-2.,23.)
    x,y=a.x[sl],a.y[sl]
    width=_edge(6.85-abs(x+5.3+y*.37),2.)*_edge(18.9-abs(y+2.),5.)
    rake=.37+.07*a.lines(12.)[sl]
    bend=(.73*a.turbulence(sl,1.9,1.35)+.24*a.turbulence(sl,.48,2.2)
          +.73*a.lines(7.)[sl]+.061*a.lines(.66)[sl])
    across=x+rake*y+bend
    hummocks=a.turbulence(sl,.41,3.1,.41)+.74*a.turbulence(sl,.12)
    damp=a.turbulence(sl,1.88,1.27,.46)+.6*a.turbulence(sl,.62,2.,.51)
    strips=np.zeros_like(across)
    centres=np.cumsum(a.rng.uniform(.22,.91,30))-13.7
    for c in centres:
        gap=a.rng.uniform(.074,.211)
        strips=np.maximum(strips,_edge(gap-abs(across-c),.18))
    # Drainage and strips of wetland have different reflectance from
    # clear open lagoon water. Mainly visible close to the pad causeway.
    strong=width*_edge(.22-damp+.23*hummocks,.71)*_edge(-a.d[sl]-1.04,1.18)
    ridges=strong*strips*ground[sl]
    wet=strong*(1.-strips)*_edge(.16+hummocks+.4*damp,.61)
    a.wetland[sl]=np.maximum(a.wetland[sl],wet)
    light[sl]=np.maximum(light[sl],ridges*(.4+.13*hummocks))
    # Clusters of cleared scrub behind the lee of the beach. Old service
    # roads and pads merge as the camera recedes. The lagoon bank remains
    # darker than the terraces most exposed to the Atlantic.
    band=_edge(.68-abs(a.d[sl]+1.14+.56*damp),.67)
    gap=_edge(8.8-abs(y+12.),3.8)
    bank=band*gap*_edge(.27+hummocks-.44*damp,.41)*ground[sl]
    light[sl]=np.maximum(light[sl],bank*(.41+.24*damp))


def _mainland(a,ground,light):
    """A thin, uneven belt of development on the western bank and south
    of the port. Intervening tidal creeks break the pale blocks apart.
    """
    sl=a.area(-10.,45.)
    y=a.y[sl]
    x=a.x[sl]
    relative=x-a.profile(INDIAN)[sl]
    ribbons=relative+.31*a.lines(4.2)[sl]
    scrub=a.turbulence(sl,.66,1.66,.36)+.57*a.turbulence(sl,.19,1.,.25)
    low=a.turbulence(sl,2.5,1.94,.27)
    station=a.turbulence(sl,.17,1.41,.4)
    centers=_edge(32.-abs(y+17.),7.)*_edge(2.1-abs(ribbons+2.+low),1.1)
    # Cleared streets run roughly along the lagoon with occasional
    # easterly cross-cuts. Treat them only as a change in albedo.
    reach=_edge(1.+scrub-abs(ribbons+1.),1.2)
    cross=_edge(.22-abs(scrub),.28)
    strip=_edge(.134-abs(ribbons+1.09+.32*scrub),.41)
    blocks=centers*_edge(.12+1.1*scrub-.55*low,.47)
    blocks*=.26+.19*cross+.14*reach+.18*station
    parcel=np.maximum(blocks,.74*strip*centers)
    light[sl]=np.maximum(light[sl],parcel*ground[sl])
    # Dark swales inland follow the drainage between settled areas.
    ditch=_edge(.19-abs(scrub+.4*station+.6*low),.29)
    creek=_edge(4.1-abs(relative+5.46),3.)*_edge(31.-abs(y+16.),6.)*ditch
    a.wetland[sl]=np.maximum(a.wetland[sl],.81*creek)


def _map():
    """Red stores solid ground, green the littoral, blue
    the sheltered water. One packed set of masks, no external files."""
    a=Chart()
    _estuaries(a)
    _st_johns(a)
    _flats(a)
    a.rng=np.random.default_rng(SEED+9)
    _islands(a)
    nx,ny=RES
    px=np.empty((ny,nx,4),np.float32)
    px[:,:,0]=_edge(-a.d)*(1.-a.backwater)
    px[:,:,1]=0.
    sand,littoral=_littoral(a)
    # Decouple edits to field divisions from the coastal masks and sites.
    a.rng=np.random.default_rng(SEED+11)
    _cultivation(a,px[:,:,0],px[:,:,1])
    a.rng=np.random.default_rng(SEED+23)
    _dune_ridges(a,px[:,:,0],px[:,:,1])
    _mainland(a,px[:,:,0],px[:,:,1])
    a.rng=np.random.default_rng(SEED+31)
    _cape(a,px[:,:,0],px[:,:,1])
    a.rng=np.random.default_rng(SEED+43)
    _northern_barrier(a,px[:,:,0],px[:,:,1])
    a.rng=np.random.default_rng(SEED+59)
    _southern_barrier(a,px[:,:,0],px[:,:,1])
    # Shell banks, salt pans and turbid water at the edges of the
    # lagoons. Keep the open channels, break up their dark margins.
    sl=a.area(-11.,73.)
    a.rng=np.random.default_rng(SEED+135)
    pools=a.turbulence(sl,.64,3.2,.38)+.62*a.turbulence(sl,.21,2.,.44)
    clumps=a.turbulence(sl,1.81,1.74,.51)+.49*pools
    bank=a.wetland[sl]*_edge(.82-abs(clumps),.53)*_edge(a.d[sl]+21.,6.)
    tidal=bank*a.backwater[sl]*_edge(pools+.42*clumps-.085,.37)
    px[sl,:,0]=np.maximum(px[sl,:,0],.86*tidal)
    px[sl,:,1]=np.maximum(px[sl,:,1],tidal*(.30+.23*clumps))
    a.backwater[sl]*=1.-.86*tidal
    px[:,:,2]=a.backwater*_edge(-a.d)
    px[:,:,3]=1.
    # A separate pair of masks keeps wetland independent from beach
    # sand, and stops cultivation bleeding into light coastal sediment.
    use=np.zeros_like(px)
    use[:,:,0]=a.wetland
    use[:,:,1]=px[:,:,1]
    use[:,:,2]=sand
    use[:,:,3]=1.
    px[:,:,1]=littoral
    return _packed('Cape and lagoons',px),_packed('Floodplain and clearings',use)


def _interior():
    """Precompute the distant lake basins and marsh margins.

    The haze there hides detail smaller than a few hundred metres.
    Roughen banks across three length scales and rework the wet edges
    into partly drowned reed beds. No repeated stamp or hard oval.
    """
    l,r,s,n=INTERIOR
    nx,ny=880,1694
    x=(l+(np.arange(nx,dtype=np.float32)+.5)*((r-l)/nx))[None,:]
    y=(s+(np.arange(ny,dtype=np.float32)+.5)*((n-s)/ny))[:,None]
    px=np.zeros((ny,nx,4),np.float32)
    rng=np.random.default_rng(SEED+96)

    def field(dx,dy):
        # Smoothly interpolate the irregular banks and flanking wetland.
        u=(x-l)/dx
        v=(y-s)/dy
        i=u.astype(np.int32)
        j=v.astype(np.int32)
        p=u-i.astype(np.float32)
        q=v-j.astype(np.float32)
        z=rng.random((j.max()+2,i.max()+2),dtype=np.float32)-.5
        return _interpolate(z,i,j,p*p*(3.-2*p),q*q*(3.-2*q))

    reed=field(.44,.65)
    low=field(3.6,5.1)
    dx=low*2.66+field(1.16,1.9)*1.37+reed*.72
    dy=field(4.4,2.7)*2.34+field(.94,.86)*1.27+reed*.62
    for idx,outline in enumerate(PENINSULA):
        north,west,east=np.array(outline).T
        sl=slice(*np.searchsorted(y.ravel(),(north[0]-9.,north[-1]+9.)))
        u=y[sl]+dy[sl]
        w=np.interp(u,north,west)
        e=np.interp(u,north,east)
        a=x+dx[sl]
        offset=np.minimum(np.minimum(a-w,e-a),np.minimum(u-north[0],north[-1]-u))
        # Western shoals of the large southern lake are heavily vegetated.
        if idx==0:
            offset-=4.35*_edge(-23.-a,9.)*_edge(.14-low[sl]+.34*reed[sl],.5)
        bank=_edge(offset+.37,.68)
        flooded=_edge(offset+2.9+3.75*low[sl],4.32)
        px[sl,:,0]=np.maximum(px[sl,:,0],bank)
        px[sl,:,1]=np.maximum(px[sl,:,1],flooded)
    # Broken portions of the north and south basins seen from over the
    # shelf, with smaller irregular sloughs among fields and scrub.
    region=field(14.,23.)+.38*low
    for cx,cy,w,h in ((-110.,16.,28.,39.),(-90.,-16.,14.,24.),
                      (-75.,-66.,18.,33.),(-55.,-106.,10.,34.),
                      (-88.,-94.,12.,35.),(-40.,-21.,13.,19.)):
        q=((x-cx)/w)**2+((y-cy)/h)**2
        m=_edge(.83-q+.43*region,.96)
        fingers=_edge(.76*low+.61*reed+region-.45,.36)
        px[:,:,0]=np.maximum(px[:,:,0],fingers*m*.91)
        px[:,:,1]=np.maximum(px[:,:,1],m*_edge(low+region-.23,.47))
    px[:,:,3]=1.
    return _packed('Inland water',px)


def _tracers():
    """Backtrack a front along the shelf. Each deflection is a twist
    of the water, not a change in elevation. Small vortices are applied
    first (late in the advection) to fold the large-scale water masses."""
    rng=np.random.default_rng(SEED+79)
    l,r,b0,n=BASIN
    wgrid,hgrid=CURRENT_RES
    u=l+(np.arange(wgrid,dtype=np.float32)[None,:]+.5)*((r-l)/wgrid)
    v=b0+(np.arange(hgrid,dtype=np.float32)[:,None]+.5)*((n-b0)/hgrid)
    a,y=(z.copy() for z in np.broadcast_arrays(u,v))

    def plume(x,y,k,aniso=1.):
        # Interpolated field without a tiling seam over the sample area.
        x=x/k
        y=y/(k*aniso)
        x-=x.min()
        y-=y.min()
        i=x.astype(np.int32)
        j=y.astype(np.int32)
        u=x-i.astype(np.float32)
        v=y-j.astype(np.float32)
        u*=u*(3.-2*u)
        v*=v*(3.-2*v)
        z=rng.random((j.max()+2,i.max()+2),dtype=np.float32)-.5
        return _interpolate(z,i,j,u,v)

    def eddy(x0,y0,wid,height,angle):
        # Restrict the calculation to where this eddy can affect the plate.
        j0,j1=np.searchsorted(v.ravel(),(y0-3*height-22,y0+3*height+22))
        i0,i1=np.searchsorted(u.ravel(),(x0-3*wid-22,x0+3*wid+22))
        s=np.s_[j0:j1,i0:i1]
        x=(a[s]-x0)/wid
        dy=(y[s]-y0)/height
        theta=angle*np.exp(-1.18*(x*x+dy*dy))
        c=np.cos(theta)
        d=np.sin(theta)
        a[s]=x0+wid*(c*x-d*dy)
        y[s]=y0+height*(d*x+c*dy)

    # The spiral at a meander is not circular. The NE stream advects
    # the inner bank much farther than the outside. Include the shear
    # on both sides of a front to leave long, torn filaments behind.
    a+=.28*plume(a,y,.53,1.7)+.75*plume(a,y,1.68,1.28)
    y+=.66*plume(a,y,.83,1.9)
    # Young small folds strung out along both banks of the current.
    # Resolve only groups large enough to read from the bracket.
    short=np.random.default_rng(SEED+81)
    for axis in (22.,42.,61.):
        for centre in short.uniform(-128.,96.,18):
            width=short.uniform(.95,3.24)
            eddy(axis+.089*centre+short.normal(0.,6.3),centre,
                 width,width*short.uniform(1.05,2.18),
                 short.choice((-1.,1.))*short.uniform(.74,1.97))
    # Fine shear is strongest in isolated reaches. Preserve this field
    # in geographic space to vary the visibility of advected streaks.
    reach=plume(a,y,5.6,1.44)+.71*plume(a,y,1.14,1.36)
    meander=13.*np.exp(-((a-48.-.17*y)/16.)**2)
    y-=meander
    a-=.32*meander
    for vtx in sorted(ROTORS,key=lambda q:q[2]):
        eddy(*vtx)
    a+=1.6*plume(a,y,3.65,1.9)+4.6*plume(a,y,8.7,1.61)
    drift=54.*np.exp(-((a-55.-.14*y)/23.)**2)
    y-=drift
    a-=.14*drift
    a+=3.1*plume(a,y,9.4,1.45)+8.1*plume(a,y,17.4,2.6)
    fine=plume(a,y,1.31,4.1)+.54*plume(a,y,.57,2.3)
    veil=plume(a,y,6.21,2.9)+.6*fine
    front=a-(38.+.13*y+.0065*np.maximum(-30.-y,0.)**1.65)
    outer=np.exp(-((front-5.)/14.)**2)
    shelf=_edge(-front,21.)*np.clip(.48+.34*veil+.36*plume(a,y,13.,2.3),0.,1.)
    shelf+=.11*outer
    core=_edge(front-4.,22.)*_edge(57.-front,29.)
    core=np.clip(core*(.83-.23*veil)+.16*veil,0,1)

    # Deposit narrow patches of entrained sediment on the two current
    # boundaries. Backtracking has already corkscrewed their tail ends.
    # Different lengths and longitudinal gaps keep the sheens discontinuous.
    filament=plume(a,y,.39,5.3)
    rough=plume(a,y,.89,9.)
    bands=front+1.3*veil+.42*fine+.16*filament
    sheen=np.zeros_like(a)
    for x0,y0,w,h,k,lean in (
            (-22.,-3.,.49,37.,.48,-.14), (-13.,-69.,.31,31.,.46,.02),
            (-6.,-27.,.24,52.,.74,.08),  (-2.,11.,1.18,42.,.53,.09),
            (3.,-55.,.46,77.,.97,-.024), (15.,-76.,.38,82.,.74,.12),
            (23.,26.,.76,61.,.48,.07),   (38.,-42.,.31,54.,.70,-.07),
            (45.,-5.,.73,58.,.66,.16),   (56.,-10.,1.2,65.,.57,-.13)):
        dy=(y-y0)/h
        across=bands-x0-lean*(y-y0)
        r=across/(w*np.clip(1.26+.92*veil+.62*reach,.52,2.13))
        # Uneven tongues of shear, dissolving into separate strands.
        # Keep one diffuse side to each front, with no paired outline.
        gradient=np.exp(-r*r*np.clip(1.+.64*np.tanh(r),.36,1.64))
        gradient+=.28*np.exp(-((r+2.3+rough)*1.84)**2)*_edge(fine,.61)
        sheen+=k*gradient*_edge(1.-dy*dy,1.7)
    broken=plume(a,y,3.8,3.4)
    sheen*=np.clip(.32+.86*reach+.94*broken+.81*rough+.72*filament,0.,.92)
    threads=plume(a,y,.33,8.3)*(.65+rough)+.76*fine
    out=np.empty((hgrid,wgrid,4),np.float32)
    out[:,:,0]=np.clip(shelf+.085*sheen,0,1)
    out[:,:,1]=core
    out[:,:,2]=np.clip(.416+.21*veil+.40*sheen+.203*threads+.067*reach,0,1)
    out[:,:,3]=1.
    return out


class Field(sky._T):
    """Shader helpers. Coordinates in km unless explicitly in metres."""
    def add(self,a,b): return self.math('ADD',a,b)
    def sub(self,a,b): return self.math('SUBTRACT',a,b)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)
    def mad(self,a,b,c): return self.math('MULTIPLY_ADD',a,b,c)
    def scaled(self,v,a): return self.vmath('SCALE',v,scale=a)
    def offset(self,v,a): return self.vmath('ADD',v,a)
    def octaves(self,v,km,detail=4,rough=.55):
        return self.noise(v,1./km,detail,rough,dims='2D')
    def moving(self,p,velocity,label):
        """Advect just a texture, in km and on the 40 fps capture clock."""
        n=self.new('ShaderNodeVectorMath',operation='ADD')
        n.label=label
        self.link(p,n.inputs[0])
        q=n.inputs[1]
        for f in (0,b.N+1):
            dt=b.T(f)-b.RELEASE
            q.default_value=tuple(-v*dt*.001 for v in velocity)
            q.keyframe_insert('default_value',frame=f)
        return n.outputs[0]
    def patch(self,p,q):
        x,y,w,h=q
        local=self.vmath('MULTIPLY',self.offset(p,(-x,-y,0.)),(1./w,1./h,0.))
        return self.ramp(self.vmath('LENGTH',local),1.66,.12)
    def zone(self,p,table):
        masks=[self.patch(p,q) for q in table]
        out=masks.pop()
        for m in masks: out=self.math('MAXIMUM',out,m)
        return out
    def chart(self,vector):
        # Direction as returned by sky._globe_vector (y reversed).
        x,y,z=self.sep(vector)
        east=self.math('ARCTAN2',self.mul(y,-1.),x)
        north=self.math('ARCSINE',z)
        return self.xyz(self.mad(east,KX,-math.radians(SITE[1])*KX),
                        self.mad(north,KY,-math.radians(SITE[0])*KY),0.)


def _coast(t,point,day,sea):
    l,r,s,n=LIMITS
    x,y,_=t.sep(point)
    a=t.mad(y,OBLIQUE,x)
    u=t.mad(a,1/(r-l),-l/(r-l))
    v=t.mad(y,1/(n-s),-s/(n-s))
    # Cubic reconstruction feathers the subpixel portion of the
    # sand and causeways across the 80 m chart cells.
    shores,fields=_map()
    tex=t.new('ShaderNodeTexImage', image=shores, extension='EXTEND', interpolation='Cubic')
    tex.label='Barrier islands • LC-39A'
    t.link(t.xyz(u,v,0.),tex.inputs[0])
    solid,silt,lagoon=t.sep(tex.outputs[0])
    use=t.new('ShaderNodeTexImage',image=fields,extension='EXTEND',interpolation='Cubic')
    use.label='Wetland • buildings and cultivated areas'
    t.link(tex.inputs[0].links[0].from_socket,use.inputs[0])
    peat,works,sand=t.sep(use.outputs[0])
    def feather(q,h):
        return t.mul(t.ramp(q,.006,h),t.ramp(q,.994,1-h))
    influence=t.mul(feather(u,.17),feather(v,.084))
    red,_,blue=t.sep(day)
    # The day chart resolves the peninsula better than the smoothed ocean
    # mask. Use the mask on the open water beyond the continental shelf.
    chroma=t.sub(blue,red)
    # Smooth the distant Gulf edge over roughly two native samples and
    # break up the last hard part of the wide edge at inlet scale.
    wash=t.mad(t.octaves(point,7.,3.,.59).outputs[0],.031,-.0155)
    bluewater=t.ramp(t.add(chroma,wash),-.009,.114)
    offshore=t.mul(sea,t.ramp(chroma,.007,.048))
    water=t.math('MAXIMUM',bluewater,offshore)
    land=t.mad(influence,t.sub(solid,t.sub(1.,water)),t.sub(1.,water))
    sand,silt,lagoon,peat,works=(t.mul(mask,influence) for mask in (sand,silt,lagoon,peat,works))
    l,r,s,n=INTERIOR
    interior=t.new('ShaderNodeTexImage',image=_interior(),extension='CLIP',interpolation='Cubic')
    interior.label='Inland water through humid air'
    t.link(t.xyz(t.mad(x,1./(r-l),-l/(r-l)),t.mad(y,1./(n-s),-s/(n-s)),0.),interior.inputs[0])
    fresh,fringe,_=t.sep(interior.outputs[0])
    pool=t.mul(land,fresh)
    return t.sub(land,pool),sand,silt,t.add(lagoon,pool),t.math('MAXIMUM',peat,fringe),works


def _packed(name,pixels,floating=False):
    h,w,_=pixels.shape
    im=bpy.data.images.new('OCEAN_'+name,width=w,height=h,alpha=False,float_buffer=floating)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im


def _water(t,point,day,shore,lagoon):
    """Gulf Stream shear, pale tongues on the shelf, then wind on water."""
    l,r,s,n=BASIN
    x,y,_=t.sep(t.moving(point,STREAM,'Along the shelf • surface transport'))
    a=t.mad(y,.36,x)
    u=t.mad(a,1/(r-l),-l/(r-l))
    v=t.mad(y,1/(n-s),-s/(n-s))
    tex=t.new('ShaderNodeTexImage',image=_packed('Florida Current',_tracers()),
              extension='EXTEND',interpolation='Cubic')
    tex.label='Suspended sediment • fast water • filaments'
    t.link(t.xyz(u,v,0.),tex.inputs[0])
    red,green,blue=t.sep(tex.outputs[0])
    def feather(q,h):
        return t.mul(t.ramp(q,.002,h),t.ramp(q,.998,1.-h))
    here=t.mul(feather(u,.11),feather(v,.09))
    # Filaments and tongues should read as subtle colour differences.
    eddy=t.octaves(point,37.,5,.58).outputs[1]
    p=t.offset(point,t.scaled(t.offset(eddy,(-.5,-.5,0.)),20.))
    tint=t.mix(t.ramp(day,.009,.054),(.0013,.008,.037),(.003,.0165,.061))
    body=t.mix(t.mul(here,green),tint,STREAM_BLUE)
    shelf=t.mul(red,t.mad(t.zone(p,SHELF),.57,.54))
    body=t.mix(t.mul(here,shelf),body,SHELF_BLUE)
    plankton=t.mul(here,t.sub(blue,.416))
    body=t.scaled(body,t.mad(plankton,1.29,1.))
    # Broken sheen at convergences. Dense tracers contribute more
    # green just at the front, leaving the centre of the stream deep.
    ribbons=t.mul(t.ramp(blue,.602,.95),here)
    body=t.mix(t.mul(ribbons,.216),body,(.010,.068,.109))
    # Lighter outer shore. Lagoon mouths and shallow stained flats.
    body=t.mix(t.mul(shore,t.mad(plankton,.63,.85)),body,SURF_BLUE)
    flat=t.octaves(p,3.7,4,.58).outputs[0]
    river=t.mix(t.ramp(flat,.32,.69),(.0009,.004,.013),(.006,.024,.027))
    body=t.mix(lagoon,body,river)
    # Swaths of rougher water, streaked by a light southerly breeze.
    drift=t.moving(point,DRIFT,'Surface breeze • from 175 degrees')
    dx,dy,_=t.sep(drift)
    w=math.hypot(*DRIFT[:2])
    cross=t.mad(dx,DRIFT[1]/w,t.mul(dy,-DRIFT[0]/w))
    along=t.mad(dx,DRIFT[0]/w,t.mul(dy,DRIFT[1]/w))
    coords=t.xyz(cross,t.mul(along,.4),0.)
    gust=t.octaves(coords,8.2,5,.59).outputs[0]
    lee=t.zone(p,FETCH[:2])
    wind=t.math('MAXIMUM',lee,t.zone(p,FETCH[2:]))
    breeze=t.octaves(coords,2.7,3.,.53)
    streaks=t.offset(coords,t.scaled(t.offset(breeze.outputs[1],(-.5,-.5,0.)),.41))
    cap=t.octaves(streaks,.63,1.7,.54).outputs[0]
    rough=t.mad(wind,.091,t.ramp(gust,.31,.73,.229,.414))
    rough=t.mad(cap,.136,t.sub(rough,t.mad(ribbons,.106,.068)))
    # At a shear boundary patches of glassier water break up the
    # wind streaks. Kilometre-scale changes survive optical averaging.
    windlet=t.octaves(p,.77,1.46,.55).outputs[0]
    lit=t.ramp(windlet,.28,.71,-.41,.37)
    folds=t.mul(t.ramp(blue,.2,.68),here)
    variation=t.mul(lit,t.mad(folds,.31,t.mul(wind,.26)))
    waves=t.mad(gust,.48,t.mad(cap,.44,.54))
    body=t.scaled(body,t.add(waves,variation))
    # Two patches of weak scattered glitter outside the centre.
    glint=t.mul(lee,t.ramp(gust,.284,.70,.27,.92))
    # Subpixel glitter on the broken water, with rough reflections above it.
    patches=t.ramp(breeze.outputs[0],.31,.76,.24,.88)
    glint=t.mul(glint,t.mul(patches,t.ramp(cap,.38,.74,.19,.88)))
    # Clusters of rough patches, several hundred metres across. An
    # individual ocean wave is far below the angular resolution here.
    glint=t.mul(glint,t.mad(lit,1.29,1.05))
    # A camera pixel integrates many facets. The mean water masses
    # and the patches of wind translate on their respective clocks,
    # while the *amount* of reflected light in an unresolved cluster
    # changes with the facets. Interpolate its statistics continuously
    # over ~1.6 seconds of physical time, only in the two rougher areas.
    phase=t.new('ShaderNodeValue')
    phase.label='Short chop • correlation time'
    for f in (0,b.N+1):
        phase.outputs[0].default_value=(b.T(f)-b.RELEASE)/1.62
        phase.outputs[0].keyframe_insert('default_value',frame=f)
    s=t.vmath('MULTIPLY',streaks,(1/.112,1/.089,0.))
    facets=t.offset(s,t.xyz(0.,0.,phase.outputs[0]))
    micro=t.noise(facets,1.,detail=.78,rough=.5,dims='3D').outputs[0]
    grain=t.ramp(micro,.514,.756,.18,3.71)
    rough=t.mad(t.mul(lee,t.sub(micro,.50)),.23,rough)
    glint=t.mul(glint,grain)
    body=t.mix(t.mul(glint,t.sub(1.,lagoon)),body,(.032,.066,.105))
    return body,t.math('MAXIMUM',.145,t.mad(lagoon,-.074,rough))


def _ground(t,p,base,shore,peat,works,day):
    """Wet woods, dry ridges, cleared parcels, salt marsh and coquina.
    The day map carries the more distant peninsula. Aerial perspective
    progressively hides warm tones as the sightline lengthens inland.
    """
    drift=t.octaves(p,8.9,3.2,.56).outputs[1]
    q=t.offset(p,t.scaled(t.offset(drift,(-.5,-.5,0.)),2.6))
    terrain=t.octaves(q,16.,4.,.58).outputs[0]
    dark=t.octaves(q,3.6,3.3,.6).outputs[0]
    speckle=t.octaves(q,.76,1.6,.57).outputs[0]
    pigment=t.mad(terrain,.51,t.mad(dark,.34,t.mul(speckle,.15)))
    tinted=t.mix(t.ramp(pigment,.36,.65),*INLAND)
    tinted=t.mix(.24,tinted,base)
    # Preserve the dark forested shoulders and lighter, settled river
    # basins on the supplied day map under the shorter-scale variations.
    green=t.sep(day)[1]
    shading=t.ramp(green,.008,.065,.78,1.29)
    tinted=t.scaled(tinted,shading)
    tinted=t.mix(t.mul(peat,t.ramp(dark,.23,.74,.99,.48)),tinted,MARSH_BLUE)
    # Cleared ground around the track and the agricultural districts is
    # broken by clumps of trees and ranges from dry tan to concrete grey.
    developed=t.mix(t.ramp(speckle,.33,.71),DRY_GROUND,CONCRETE)
    tinted=t.mix(t.ramp(works,.034,.73,0.,.79),tinted,developed)
    tinted=t.scaled(tinted,t.mad(speckle,.98,.51))
    return t.mix(t.mul(shore,.82),tinted,SAND)


def _surface(obj):
    tree=obj.data.materials[0].node_tree
    pb=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    env={n.image.name:n for n in tree.nodes if n.type=='TEX_ENVIRONMENT'}
    day=env['OCEAN_day']
    sea=env['OCEAN_water']
    day.label='Continental daylight'
    sea.label='Offshore water'
    day.interpolation='Cubic'
    sea.interpolation='Cubic'
    aerial=pb.inputs['Base Color'].links[0].from_node.inputs[6].links[0].from_socket
    t=Field(tree,'OCEAN_Tides')
    p=t.chart(day.inputs[0].links[0].from_socket)
    land,shore,silt,lagoon,peat,works=_coast(t,p,day.outputs[0],sea.outputs[0])
    sea_color,rough=_water(t,p,day.outputs[0],silt,lagoon)
    slate=_ground(t,p,aerial,shore,peat,works,day.outputs[0])
    tone=t.mix(land,sea_color,slate)
    tone.node.label='Ocean, lagoons and blue land'
    t.link(tone,pb.inputs['Base Color'])
    t.link(t.mad(land,t.sub(.88,rough),rough),pb.inputs['Roughness'])
    t.link(t.mad(land,.11,1.333),pb.inputs['IOR'])
    t.link(t.mad(land,-.317,.5),pb.inputs['Specular IOR Level'])
    b._linear(tree)
    if tree.animation_data and tree.animation_data.action:
        tree.animation_data.action.name='OCEAN_Wind and current'


def _optical_table():
    """Column of air between observer and ocean, through the full
    spherical path when the ray clears the ground. Distances in km.
    The table stores relative single scattering and transmission on two
    lines. A contrast response keeps the high air thin at this exposure.
    """
    radius=R*.001
    top=AIR_M*.001
    u=np.linspace(0.,1.,COLUMN_SAMPLES)[:,None]
    # Signed closest approach measured relative to sea level. Use
    # sqrt spacing on the lower side to resolve grazing rays.
    h=np.where(u<.75,-radius*(1.-u/.75)**2,top*(4.*u-3.))
    impact=radius+h
    begin=np.sqrt((radius+top)**2-impact**2)
    end=np.where(h<=0.,np.sqrt(np.maximum(radius**2-impact**2,0.)),-begin)
    step=(begin-end)/QUADRATURE
    z=np.hypot(impact,begin-(np.arange(QUADRATURE)+.5)*step)-radius
    molecular,aerosol=7.95,1.46
    air=np.exp(-z/molecular)/molecular
    haze=np.exp(-z/aerosol)/aerosol
    ozone=np.exp(-.5*((z-23.)/6.7)**2)/(6.7*math.sqrt(2.*math.pi))
    color=[]
    depth=[]
    # Effective visible optical depths, warm to cool. The incident
    # direction at the lower atmosphere is approximated by a fixed
    # zenith cosine. Phase follows the real Sun in the shader.
    for r,m,o in OPTICAL_DEPTH:
        extinction=(air*r+haze*m+ozone*o)*step
        eye=np.cumsum(extinction,axis=1)-.5*extinction
        solar=(molecular*air*r+aerosol*haze*m+(.5-.5*np.tanh((z-23.)/8.35))*o)/.54
        scatter=(air*r*.43+haze*m*.092)*np.exp(-solar-eye)*step
        color.append(scatter.sum(axis=1))
        depth.append(extinction.sum(axis=1))
    # Calibrate against the cool ocean end of LOOK 08. Raise the
    # relative weight of the long grazing paths at the edge, suppress
    # red and green in the upper air and hold the blue to the last.
    mu=np.sqrt(np.maximum(0.,-2.*h/radius))
    gain=(.104,.151,.191)+np.exp(-mu/(.096,.114,.121))*(.809,1.572,1.524)
    # On shorter paths scatter less blue into the line of sight.
    # The sunlit shelf and its real cloud shadows show through the air.
    # This depends only on the column, never on a screen-space mask.
    clear=np.clip((mu-.312)/.408,0.,1.)
    gain*=1.-clear*clear*(3.-2.*clear)*(.42,.56,.61)
    upper=np.maximum(0.,h)
    gain*=np.exp(-upper/UPPER_AIR_KM-(upper/THIN_AIR_KM)**2)
    tau=np.array(depth).T
    tau=tau*.08+.92*tau.mean(axis=1,keepdims=True)
    strength=.12+.86*np.exp(-(mu/.209)**2)
    px=np.ones((2,COLUMN_SAMPLES,4),np.float32)
    px[0,:,:3]=np.array(color).T*gain
    px[1,:,:3]=np.exp(-strength*tau)
    # Keep the faint upper air and smooth tonal steps of the limb.
    return _packed('Path integrals',px,floating=True)


def _local_air(t,normal,ray,sin_theta):
    """Look up lower-air humidity where this sightline actually enters
    it, instead of at the outer 60 km boundary of the optical shell."""
    rad=R+AIR_M
    close=t.mul(t.vmath('DOT_PRODUCT',normal,ray),rad)
    dist=t.mul(sin_theta,rad)
    inside=t.mul(t.sub(R+5400.,dist),t.add(R+5400.,dist))
    stop=t.math('SQRT',t.math('MAXIMUM',0.,inside))
    p=t.offset(t.scaled(normal,rad),t.scaled(ray,t.sub(stop,close)))
    x,y,z=t.sep(t.vmath('NORMALIZE',p))
    coord=t.chart(t.xyz(x,t.mul(-1.,y),z))
    var=t.octaves(coord,61.,4.6,.6)
    q=t.offset(coord,t.scaled(t.offset(var.outputs[1],(-.5,-.5,0.)),40.))
    pools=t.zone(q,HAZE)
    haze=t.mul(pools,t.ramp(var.outputs[0],.18,.79))
    # Slant paths across the Gulf sample several air masses. Give
    # their projected humidity a small correlated variation, bounded
    # away from the clear upper edge. No second cloud texture.
    marine=t.octaves(q,116.,4.,.59).outputs[0]
    far=t.mul(t.ramp(dist,R-230000.,R-28000.),t.ramp(dist,R+3400.,R-1800.))
    damp=t.mul(t.mad(marine,2.31,-1.027),far)
    # Humid boundary layer running over the barrier islands. Air above
    # the headland takes some contrast out of the river banks, and
    # clears unequally over the open shelf on either side.
    east,north,_=t.sep(coord)
    shore=t.mad(north,.42,east)
    edge=t.mad(var.outputs[0],41.,t.sub(shore,18.))
    marine=t.mul(t.ramp(edge,-78.,-24.),t.ramp(edge,64.,21.))
    wisps=t.octaves(q,16.4,4.3,.59).outputs[0]
    # Near the tangent, blend humidity over long paths. Almost all the
    # variation is in the troposphere. Preserve unbroken blue above it.
    horizon=t.mul(t.ramp(dist,R-89000.,R-18500.),t.ramp(dist,R+1500.,R-3700.))
    damp=t.mad(horizon,t.mad(wisps,2.12,-1.003),damp)
    marine=t.mul(marine,t.ramp(wisps,.2,.8,.03,.48))
    return t.add(t.add(haze,damp),marine)


def _atmosphere(obj):
    """Keep the shared directional emission and transmission closures.
    The camera and specular returns see the narrow line, with black
    beyond. No additional lamps, diffuse light, fog, or cloud layers."""
    mat=obj.data.materials[0]
    tree=mat.node_tree
    t=Field(tree,'OCEAN_Path')
    tr=next(n for n in tree.nodes if n.type=='BSDF_TRANSPARENT')
    em=next(n for n in tree.nodes if n.type=='EMISSION')
    geo=next(n for n in tree.nodes if n.type=='NEW_GEOMETRY')
    rays=next(n for n in tree.nodes if n.type=='LIGHT_PATH')
    view=t.add(rays.outputs['Is Camera Ray'],rays.outputs['Is Glossy Ray'])
    front=t.mul(view,t.sub(1.,geo.outputs['Backfacing']))
    # The radial normal is independent of interpolation on the mesh.
    radial=t.vmath('NORMALIZE',t.new('ShaderNodeTexCoord').outputs['Object'])
    direction=geo.outputs['Incoming']
    transform=t.new('ShaderNodeVectorTransform',vector_type='VECTOR',convert_from='WORLD',convert_to='OBJECT')
    t.link(direction,transform.inputs['Vector'])
    ray=t.vmath('NORMALIZE',transform.outputs[0])
    sine=t.vmath('LENGTH',t.vmath('CROSS_PRODUCT',radial,ray))
    impact=t.mad(sine,R+AIR_M,-R)
    height=t.math('MAXIMUM',impact,0.)
    dep=t.math('MAXIMUM',t.mul(-1.,impact),0.)
    factor=t.math('SQRT',t.mul(dep,1./R))
    u=t.mad(height,.25/AIR_M,t.mad(factor,-.75,.75))
    u=t.mad(u,(COLUMN_SAMPLES-1)/COLUMN_SAMPLES,.5/COLUMN_SAMPLES)
    table=_optical_table()
    def lookup(v):
        n=t.new('ShaderNodeTexImage',image=table,extension='EXTEND',interpolation='Linear')
        n.label='Transmission' if v>.5 else 'Single scattering'
        t.link(t.xyz(u,v,0.),n.inputs[0])
        return n.outputs[0]
    scatter=lookup(.25)
    transmission=lookup(.75)
    haze=_local_air(t,radial,ray,sine)
    haze=t.mul(haze,t.ramp(height,4800.,0.))
    az,el=map(math.radians,(b.SUN_AZ,b.SUN_EL))
    sun=(math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el))
    cosine=t.vmath('DOT_PRODUCT',direction,sun)
    phase=t.mad(t.mul(cosine,cosine),.36,.695)
    humid=t.math('MAXIMUM',0.,haze)
    filtered=t.scaled(transmission,t.mad(humid,-.23,1.))
    t.link(t.mix(front,(1.,1.,1.),filtered),tr.inputs[0])
    t.link(scatter,em.inputs[0])
    t.link(t.mul(front,t.mul(phase,t.mad(haze,HAZE_RESPONSE,1.))),em.inputs[1])
    mat.cycles.emission_sampling='NONE'


def _finish_graph(tree):
    """Remove unused factory branches and lay out the surviving wiring.
    The scene remains editable without finding controls under other nodes.
    """
    output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    parents={n:[] for n in tree.nodes}
    for link in tree.links:
        parents[link.to_node].append(link.from_node)
    columns={}
    def visit(node,depth):
        if columns.get(node,-1)>=depth:
            return
        columns[node]=depth
        for parent in parents[node]:
            visit(parent,depth+1)
    visit(output,0)
    row={}
    for n in list(tree.nodes):
        if n not in columns:
            tree.nodes.remove(n)
            continue
        if not n.name.startswith('OCEAN_'):
            n.name='OCEAN_'+n.name.split('.')[-1]
        d=columns[n]
        small=n.type in {'MATH','VECTOR_MATH','COMBXYZ','SEPXYZ'} and not n.label
        n.hide=small
        n.location=(-263*d,row.get(d,0))
        row[d]=n.location.y-(78 if small else 420)


def build():
    if not b.AFT:
        return
    surface=next(o for o in b.owned('OCEAN') if o.name.startswith('OCEAN_Blue water'))
    shell=next(o for o in b.owned('OCEAN') if o.name.startswith('OCEAN_Atmosphere'))
    assert surface.parent==shell.parent==b.fx('Sea')['centre']
    _redistribute(surface,R)
    _redistribute(shell,R+AIR_M)
    _surface(surface)
    _atmosphere(shell)
    for obj in (surface,shell):
        _finish_graph(obj.data.materials[0].node_tree)
    print('OCEAN S4 |',sum(len(o.data.polygons) for o in (surface,shell)),'shared faces')
