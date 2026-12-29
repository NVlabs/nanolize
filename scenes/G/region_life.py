"""LIFE | Dust below the southern rim, 11:30 UT, Mali.

One S5 ray passes through kilometres of suspended mineral dust. Represent
each air mass by its slant optical depth on a curved section. Along each
section, x runs clockwise in metres along the arc and h is metres MSL.
The fields travel with the sections. The packed maps hold optical parameters
only. The openings reveal the sky behind the dust. tau is optical depth,
halo weights scattered skylight and shade lowers the return from cooler
banks near the edge of the shadow. s and t are sheared x and height offsets.

Nine curved meshes. In Blender, each LIFE_EMIT_ material exposes two unkeyed
values, Opacity and Radiance. Only Wisp has an additional animated factor.
To alter shapes, edit the profiles or their individual seeds and rebuild.
"""
from math import ceil, cos, radians, sin
import numpy as np
import bpy
from mathutils import Vector
import base
import shared

# A separate seed for each air mass so tuning one leaves the others alone.
SEEDS = dict(Shelf=3006, Veil=7301, East=1168, West=1782, Crest=6401, Wisp=340,
             Fetch=1136, Return=9902, Fall=2974)
SHELF, VEIL = base.SHELVES
LEFT, RIGHT = base.S5_BEARINGS
# Counts follow the tuples. The three groups on the far section share a
# wind, differing in length and climb. Pass strand() arc station in km,
# vertical offset in m, half span in km, sigma in m, optical depth, climb
# in m/km and optionally the ratio of lower to upper feather.
STREAKS = (
    ((-25.,-80,9.5,115,.58, 8), (-20.,167,5.,67,.36,6),
     (-30.,-430,4.6,82,.36,-39)),
    ((1.,-280,16.6,175,.76,14), (5.5,380,12.,68,.70,19),
     (-4.,128,6.,98,.43,-44), (7.,-725,8.4,75,.54,7)),
    ((34.,-600,17.,123,1.03,-9), (23.,520,13.,96,.92,4),
     (41.,335,12.,117,.83,-58), (36.,-1040,5.8,85,.69,8)))
# Windows cut across the three groups (arc km, half span km,
# vertical offset and thickness m, change in height over each half).
WINDOWS = ((-24.5,2.35,-120,390.,-170.), (7.3,5.8,-190,269.,-146.),
           (30.5,11.8,-194,182.,230.))
# Bearing, range, MSL, width, vertical extent and (east,north) wind.
BANKS = (('East',LEFT+15.7,157000.,6260.,51400.,3700.,(-8.,2.)),
         ('West',RIGHT-12.,186000.,4380.,60000.,3910.,(-5.,-3.)))
SCUDS = ((-24.,-1030,4.8,86,.58,27),(-17.3,-1350,7.3,95,.63,-28),
         (14.6,-1260,9.8,78,.57,13))
# East and north wind in m/s. Stronger westward flow on top.
WINDS = dict(Shelf=(-14.,-2.), Veil=(-11.,3.), Crest=(-16.,1.), Wisp=(-9.,5.))
# Direct light fraction, only over our range outside the edge (shared.shadow).
PENUMBRA = ((50000,.0063),(100000,.0171),(200000,.0444),(350000,.0932))
BACKLIGHT = ((-32,1.),(1,.96),(42,.86),(84,.32),(113,.17),(base.LAST,.09))
# Source radiance at the dark underside, copper foot and the cool lip.
SCATTER = ((0.,(.024,.015,.016)),(.27,(.059,.034,.032)),
           (.48,(.109,.059,.042)),(.64,(.165,.098,.068)),
           (.79,(.185,.134,.114)),(1.,(.202,.182,.191)))
# Relative amounts of warm light from the horizon and diffuse blue
# from above. The uppermost, backlit grains are the most neutral.
CAST = dict(Shelf=(1.04,1.,.95), Wisp=(.97,1.,1.10), East=(.94,.98,1.22),
            Crest=(.96,1.,1.14), West=(1.,.98,1.16), Veil=(1.04,.98,.97),
            Fetch=(.99,1.,1.04), Return=(.95,1.,1.13), Fall=(1.03,1.,1.04))
OPACITY = 1.
RADIANCE = 1.
TEXELS_PER_PIXEL = 1.20
GRID_M = 550.
ROWS = 12

def ease(x):
    u = np.clip(x,0.,1.)
    return u*u*(3.-2.*u)

def eddies(rng, x, z, dx, dz):
    """Smooth signed eddies at one anisotropic scale, no texture repeats."""
    a, b = x/dx, z/dz
    a = a-a.min()+rng.random()
    b = b-b.min()+rng.random()
    i, j = a.astype(np.int32), b.astype(np.int32)
    u, v = ease(a-i.astype('f')), ease(b-j.astype('f'))
    q = rng.standard_normal((j.max()+2,i.max()+2)).astype('f')
    return (1.-v)*((1.-u)*q[j,i]+u*q[j,i+1])+v*((1.-u)*q[j+1,i]+u*q[j+1,i+1])

class Section:
    """One curved, wind-sheared section. Bake depth, local light and tint."""
    def __init__(self, name, az, r, h, span, bottom, top, wind=None):
        self.name, self.az, self.r, self.h = name, az, r, h
        self.span, self.bottom, self.top = span, bottom, top
        self.wind = wind or WINDS[name]
        rng = np.random.default_rng(SEEDS[name])
        self.phase = rng.uniform(0,6.28)
        spacing = r * 36. / (base.MOUNT_MM*3840.*TEXELS_PER_PIXEL)
        w = ceil(span/spacing)
        n = ceil((top-bottom)/spacing)
        x = ((np.arange(w,dtype='f')+.5)/w-.5)[None,:]*span
        z = ((np.arange(n,dtype='f')+.5)/n)[:,None]*(top-bottom)+bottom-h
        self.x, self.z = x,z
        self.tau = np.zeros((n,w),'f')
        self.halo = 0.
        self.shade = 0.
        self.sunward = 0.
        self.lee = 0.
        # Large wind shear displaces the same way in adjacent filaments.
        lift = eddies(rng,x,z,5100,1570)
        wash = eddies(rng,x,z,1530,620)
        self.s = x + 490*lift + 270*wash
        self.t = z + 77*lift + 32*wash
        roll = eddies(rng,self.s,self.t,880,264)
        fine = eddies(rng,self.s,self.t,205,125)
        self.s += 104*roll
        self.t += 21*roll + 13*fine
        self.body = eddies(rng,self.s,self.t,4250,620)
        self.shreds = eddies(rng,self.s,self.t,1190,174)
        self.grit = .65*fine + .35*eddies(rng,self.s,self.t,116,66)
        self.relief = roll
        self.dye = .23*self.body+.14*self.shreds+.11*self.grit
        self.fibres = eddies(rng,self.s,self.t,2270,88)
        self.tangle = eddies(rng,self.s,self.t,490,135)
        # Sheared knots where two winds mix across a cap.
        curl = eddies(rng, self.s+1.65*self.t, self.t, 720., 172.)
        self.rolls = eddies(rng, self.s+183.*curl+2.35*self.t, self.t+37.*curl, 458., 85.)

    def strand(self, mid, dh, length, sigma, depth, slope, under=1.65):
        """A sloping filament hanging below a temperature inversion."""
        u = (self.s*.001-mid)/length
        w = np.maximum(0.,1.-u*u)
        z = self.t-dh-slope*u*length
        z /= sigma*(.38+.62*w)*(1.+(z<0.).astype('f')*(under-1.))
        self.tau += (depth*w*w*np.exp(-.5*z*z)).astype('f')

    def streamer(self, start, end, height, climb, thickness, depth, sag=0.):
        """One end banks up against an inversion. At the other end, fine
        grains travel farther at the top, opening a fork in the drifting dust.
        Arc stations in km. Vertical offsets and bow in m.
        """
        k = ((.44*self.s+.56*self.x)*.001-start)/(end-start)
        u = np.clip(k,0.,1.)
        rim = height + climb*u - 4.*sag*u*(1.-u)
        a = .59*self.t+.41*self.z - rim + (14.+29.*u)*self.shreds + 13.*self.tangle
        reach = ease((k+.025*self.relief)/.19)*ease((1.-k+.04*self.fibres)/.58)
        width = thickness*(1.-.62*u)*np.clip(1.+.17*self.body,.6,1.5)
        # Narrow dark seam on the skyward edge, slower settling below it.
        seam = np.exp(-.5*((a+.16*width)/(.23*width+31.))**2)
        veil = ease(.80-a/(.37*width+95.))*ease(1.+a/(1.95*width))
        veil *= ease(1.08+.52*self.fibres+.22*self.shreds-.66*u)
        self.tau += depth*reach*(.67*seam+.65*veil)

    def fray(self, start, end, height, climb, thickness, depth, bend=0.):
        """Dust combed out by a crosswind. The sharper top fragments first.
        Start and end are arc stations in km. The bend in metres is positive
        upwards. Let the air below take a longer, softer path.
        """
        k = (.001*(self.x+.27*(self.s-self.x))-start)/(end-start)
        u = np.clip(k,0.,1.)
        top = height+u*climb+4.*bend*u*(1.-u)
        d = .65*self.t+.35*self.z-top
        d += 26.*self.shreds + 19.*self.tangle + 12.*self.grit + 18.*self.rolls
        mixed = ease(.59-.36*self.body+.38*self.relief-.24*self.shreds)
        tail = ease((k+.032*self.shreds)/.18)*ease((1.-k+.07*self.fibres)/.54)
        width = thickness*(1.-.44*u)*(.82+.47*mixed)
        sweep = ease(.70-d/(94.+mixed*131.))*ease(1.+d/(width+51.))
        gaps = ease(1.14-.71*u+.45*self.fibres+.37*self.shreds-.28*mixed+.26*self.rolls)
        torn = ease(1.04-.71*u+.28*self.tangle+.19*self.grit+.26*self.body)
        hang = ease(.63-(d+110.)/266.)*ease(1.+(d+110.)/(width*2.2))
        self.tau += depth*tail*(sweep*gaps*(.49+1.03*torn)+.42*hang)

    def lip(self,start,end,height,climb,thickness,tau):
        """An abrupt upper inversion. Fine grains drift farther downwind."""
        k = (self.s*.001-start)/(end-start)
        # Small, narrow incursions from below. A pair of ragged trailing
        # edges at different heights erode into one another as the air shears.
        a = self.t-height-climb*k + 42*self.shreds + 33*self.tangle
        strength = ease(k/.13)*ease((1.-k)/.46)
        fall = thickness*np.clip(1.-k*.82,.22,1.)
        blur = 158.+128.*ease(.52+.47*self.body) + 145*ease(k)
        fringe = np.clip(1.+.29*self.fibres+.27*self.grit,.15,1.65)
        tear = ease(1.22-.23*self.relief-.25*self.tangle-k*.54)
        self.tau += strength*tau*ease(.62-a/blur)*ease(1.+a/fall)*fringe*tear
        self.tau += strength*tau*.36*ease(.66-(a+175.)/320.)*ease(1.+(a+175.)/(fall*1.45))

    def front(self, head, end, cap, fall, depth, weight, light, shear):
        """Thin sheets piling up at the leading edge of a moving bank.

        The front is steep on one side and drawn out on the other.
        Warmer air entrained above the inversion breaks the top in
        small tongues. In the lee, alternating currents comb the dust
        into much finer trailing strands. Arc stations in km, vertical
        distances in metres. Light controls the exposed return only.
        """
        x = self.x + .27*(self.s-self.x) + shear*(self.t-cap)
        f = (x*.001-head)/(end-head)
        u = np.clip(f,0.,1.)
        curl = .54*self.relief + .34*self.shreds + .32*self.tangle
        nose = ease((f+.026*curl+.014*self.rolls)/.145)
        tail = ease((1.-f+.063*self.fibres+.034*curl)/.59)
        gust = ease(.55+.49*self.body-.34*curl)
        depth_here = depth*(.57+.5*gust)*(1.-.67*u)
        top = cap - fall*u - .30*depth*(1.-nose) + (.25*gust-.12)*depth
        # Turbulent mixing at the front. A few cells poke above the
        # inversion. They develop tails and split up on the downwind side.
        billow = ease(.28+.73*self.relief+.39*self.rolls-.21*self.shreds)
        uplift = (174.+.24*depth_here)*billow*(.44+.61*gust)
        d = top-(.54*self.t+.46*self.z) + 93.*curl + 38.*self.rolls + 28.*self.grit
        mixed = ease(.54+.58*self.body-.28*self.shreds)
        d += (uplift - .23*depth_here) * (.44+.45*mixed+.23*self.fibres)

        # The edge between clear and dusty air frays. Only a few
        # sheltered stretches retain a comparatively steep falloff.
        soft = 61. + 62.*gust + 168.*u*u
        cap_mask = ease(.53+d/soft)
        body = cap_mask*ease(1.-d/(depth_here+137.))
        under = ease(.33+d/328.)*ease(1.-d/(depth_here*1.82+125.))
        strands = ease(.75-.59*u+.57*self.fibres+.28*self.shreds+.21*self.rolls)
        lace = ease(.75+.29*self.grit+.36*self.tangle-.42*curl)
        loaded = nose*tail*(.50+.54*gust)
        holes = ease(.35+.41*self.shreds+.32*self.tangle+.19*self.grit)
        loaded *= 1.-.73*holes*u
        self.tau += weight*loaded*(body*(.42+.96*strands+.58*lace)+.48*under)
        # A thin aureole along the exposed patches and redder, dimmer
        # dust beneath it. Separate the two even where opacity saturates.
        cracks = ease(.44+.49*self.body-.51*self.shreds+.19*self.fibres)
        rim = np.exp(-.5*((d-82.)/(62.+.125*depth_here+49.*u))**2)
        self.sunward += loaded*rim*light*(.26+.68*lace)*(.32+.87*cracks)
        self.lee += loaded*ease((d-56.)/194.)*ease(1.-d/(depth_here*1.48+76.))
        self.lee += .36*loaded*body*(.54+strands)

    def comb(self, start, end, height, climb, spread, count, strength):
        """Several shreds peeled from a cap. In a given gust the grains
        share the same wind shear, but settle at different rates. A few
        of the thinner ones lift back across the flow.
        """
        rng = np.random.default_rng(SEEDS[self.name]+round(start*100.)+6100)
        # Pull the finest streaks straight, leaving the low knots behind.
        t = .75*self.z+.25*self.t+18.*self.rolls+9.*self.grit
        fractured = ease(.62+.45*self.fibres+.31*self.tangle+.32*self.shreds)
        for j in range(count):
            offset = rng.uniform(0.,.72)
            span = min(1.-offset, rng.uniform(.32,.85))
            k = ((self.x*.001-start)/(end-start)-offset)/span
            u = np.clip(k,0.,1.)
            bend = rng.uniform(-67,124)
            dh = rng.uniform(-spread,spread)
            tilt = rng.uniform(-94,86)
            if j == 0 and count >= 4:
                tilt -= np.sign(climb)*309.
            d = t - height - climb*(u*span+offset) - dh - tilt*u - 4.*bend*u*(1.-u)
            width = rng.uniform(32.,71.) * (.65+.48*fractured)
            path = ease((k+.046*self.shreds)/.22)*ease((1.-k+.05*self.fibres)/.57)
            strand = path*np.exp(-.5*(d/width)**2)*(.32+.78*fractured)
            self.tau += strand*strength*rng.uniform(.41,1.23)
            if rng.random()<.48:
                self.sunward += .51*strand
            else:
                self.lee += .64*strand

    def radius(self,x,h):
        bow = 2920.*np.sin(x/13100.+self.phase) + 650.*np.sin(x/5030.-self.phase)
        lean = (h-self.h)*(.67+.38*np.sin(x/5700.+2.*self.phase))
        return self.r + bow + lean

    def channels(self):
        """R stores sqrt(opacity) for precision in the faintest ends,
        G selects the scatter colour, B weights the return from overhead.
        """
        fade = ease((self.span*.5-np.abs(self.x))/(self.span*.075))
        under = 580. + 420.*ease(self.body+.5)
        fade = fade * ease((self.z+self.h-self.bottom)/under)*ease((self.top-self.h-self.z)/340.)
        tau = self.tau * np.clip(1.+.20*self.body+.16*self.shreds+.12*self.relief+.10*self.grit+.15*self.fibres,0.,2.6)
        # Uneven slant paths. Thin the well mixed zones in broad
        # patches. Preserve dense clusters and a few exposed ridges.
        patch = ease(.50+.48*self.body-.19*self.shreds+.28*self.relief)
        tau *= .60+.67*patch
        # Wind tears the dust into knots on the most exposed edges.
        edge = ease(.37+.45*self.shreds-.27*self.body)
        tau *= np.clip(1.+(.10*self.grit+.16*self.rolls)*edge,.12,1.65)
        tau = 2.98*np.tanh(tau*fade/2.98)
        # Sky-facing dust sees more light. Earthward edge disappears into umber.
        h = self.z+self.h
        r = self.radius(self.x,h)
        z0 = np.sqrt((base.EARTH_R+h.astype('d'))**2-r.astype('d')**2)-base.EARTH_R-base.ALT
        rise = np.arctan2(z0,r)+radians(base.DIP)
        warm = .47 + rise*26. + .138*self.dye - .058*tau + .164*self.halo - .071*self.shade
        warm += .16*self.sunward - .115*self.lee
        # A weak return from above. Accumulate intervening column to keep
        # the thin leading rim bright and the hanging underside in half-light.
        above = np.cumsum(tau[::-1],axis=0)[::-1]*(self.top-self.bottom)/len(tau)
        bearing = radians(self.az)+self.x/self.r
        ax = base.GROUND_AXIS.x + h*base.U.x/base.U.z
        ay = base.GROUND_AXIS.y + h*base.U.y/base.U.z
        outside = np.hypot(r*np.sin(bearing)-ax,r*np.cos(bearing)-ay)-base.R_UMBRA
        direct = np.interp(outside,*zip(*PENUMBRA))
        overhead = np.exp(-above/610.) * (.47 + direct*8.8)
        low = self.name in ('Fetch','Return','Fall')
        if low:
            # Nearer the ground, a weak skylight glances off a few
            # protruding tongues. The rest lies deep in the shadow.
            lip = ease(.41+.36*self.sunward-.09*self.lee+.17*self.relief+.22*self.dye)
            # Dusty air remains nearly dark over the plain. Thinner
            # windows in the higher dust light just part of each front.
            patches = np.cos(self.x/5130.+self.phase)
            pools = ease(.69+.41*patches+.25*self.body+.14*self.shreds)
            warm = .067+.084*self.dye+(.105+.067*pools)*lip
            overhead = .36*overhead+(.068+.076*pools)*lip
        a = np.zeros((*self.tau.shape,4),'f')
        a[:,:,0] = np.sqrt(1.-np.exp(-tau))
        sky = overhead+.10+self.dye*.12+.27*self.halo-.52*self.shade
        if low:
            sky += .17*self.sunward-.185*self.lee
        else:
            sky += .49*self.sunward-.39*self.lee
        if self.name=='West':
            detached = ease((-self.t-574.)/433.)
            warm += detached*(.179+.044*self.dye-warm)
            sky += detached*(.379+.080*self.shreds+.060*self.body-sky)
        if self.name=='Crest':
            # The highest part is outside the deepest shadow. A warm
            # graze from below replaces some of the diffuse blue.
            graze = ease((-self.x-5700.)/7800.)*ease((h-6430.)/830.)
            warm += graze*(.64+.046*self.dye-warm)
            sky += graze*(.93+.065*self.shreds+.025*self.relief-sky)
        a[:,:,1] = np.clip(warm,0.,1.)
        a[:,:,2] = np.clip(sky,0.,1.)
        a[:,:,3] = 1.
        return a

    def material(self,data):
        n,w = data.shape[:2]
        image = bpy.data.images.new('LIFE_Depth.'+self.name,w,n,alpha=False,is_data=True)
        image.pixels.foreach_set(data.ravel())
        image.update()
        image.pack()
        g = shared._Graph('LIFE_EMIT_'+self.name)
        g.mat.cycles.emission_sampling = 'NONE'
        tex = g.node('TexImage',-6,'Slant integral')
        tex.image = image
        tex.extension = 'EXTEND'
        g.bind(tex,[(0,g.node('TexCoord',-7).outputs['UV'])])
        rgb = g.node('SeparateXYZ',-5)
        g.bind(rgb,[(0,tex.outputs[0])])
        d,l,m = rgb.outputs
        alpha = g.math('MULTIPLY',d,d,-4)
        gain = g.value('Opacity',OPACITY,-4)
        if self.name=='Wisp':
            backlight = g.value('Backlight',1.,-5)
            for f,k in BACKLIGHT:
                backlight.default_value = k
                backlight.keyframe_insert(data_path='default_value',frame=f)
            g.tree.animation_data.action.name = 'LIFE_Backlit'
            gain = g.math('MULTIPLY',gain,backlight,-3)
        opacity = g.math('MULTIPLY',alpha,gain,-3)
        opacity.node.use_clamp = True
        scatter = [(f, tuple(k*v for k,v in zip(CAST[self.name],rgb))) for f,rgb in SCATTER]
        dust = g.ramp(l,scatter,-3,'Ochre into grey')
        power = g.value('Radiance',RADIANCE,-3)
        shadow = g.bind(g.node('MapRange',-3,'Diffuse sky'),[(0,m),(3,.57),(4,1.76)])
        light = g.math('MULTIPLY',power,shadow,-2)
        em = g.bind(g.node('Emission',-1),[(0,dust),(1,light)])
        # More blue is scattered out of the cooling line of sight.
        # Keep empty patches at unit transmission in all three channels.
        tr_col = g.bind(g.node('MixRGB',-2,'Mineral extinction'),
                        [(0,opacity),(1,(1.,1.,1.,1.)),(2,(1.,.825,.69,1.))])
        tr = g.bind(g.node('BsdfTransparent',-1),[(0,tr_col)])
        g.to_surface(g.bind(g.node('MixShader',0),[(0,opacity),(1,tr),(2,em)]),1)
        return g.mat

    def shear(self,ob,origin,velocity,vs,uv):
        """Carry the baked field on the wind, keeping the height MSL.

        The aircraft's tangent plane changes a little over the cut. A
        simple XY drift would raise these banks by up to tens of metres.
        Compute the new height on the sphere per rib, including local
        winds in the inversion. At 4K these small differentials bend a
        torn tip about a pixel while the arc travels 40 to 110 pixels.
        """
        dt = (base.LAST-1)/base.FPS
        p = np.array(vs)
        u,v = np.asarray(uv).T
        x = (u-.5)*self.span
        az = radians(self.az) + x/self.r
        h = self.bottom+v*(self.top-self.bottom)
        # Faster westerly travel at the top. The fine dust has more
        # time aloft. The shear layer undulates with the wider eddies.
        bend = np.sin(x/1560.+self.phase)
        flow = np.cos(x/4700.-self.phase)
        jet = np.tanh((h-self.h+293.*flow+164.*bend)/512.)
        cross = 4.8*jet+1.8*bend
        up = 1.22*bend-.71*flow*jet
        p[:,0] += dt*cross*np.cos(az)
        p[:,1] -= dt*cross*np.sin(az)
        target = origin+velocity*dt
        p[:,2] = [base.ground_z(q[0]+target.x,q[1]+target.y,z)-target.z
                  for q,z in zip(p,h+up*dt)]
        ob.shape_key_add(name=ob.name+'.Still')
        wind = ob.shape_key_add(name=ob.name+'.Shear',from_mix=False)
        wind.data.foreach_set('co',p.astype('f').ravel())
        keys = ob.data.shape_keys
        keys.name = ob.name+'.Wind'
        for f,k in ((1,0.),(base.LAST,1.)):
            wind.value = k
            wind.keyframe_insert('value',frame=f)
        # Blender 4.5 may put the Key and the Object in different
        # slots of one action. Set both sets of curves to steady speed.
        for owner in (ob,keys):
            ad = owner.animation_data
            ad.action.name = ob.name+'.Flow'
            for layer in ad.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        if bag.slot != ad.action_slot:
                            continue
                        for curve in bag.fcurves:
                            curve.extrapolation = 'LINEAR'
                            for key in curve.keyframe_points:
                                key.interpolation = 'LINEAR'

    def build(self,coll):
        """Arc follows Earth curvature at real MSL. Thin ends close inboard."""
        data = self.channels()
        n,w = data.shape[:2]
        steps = ceil(self.span/GRID_M)
        p = shared._bearing(self.az)*self.r
        p.z = base.ground_z(p.x,p.y,self.h)
        vs, fs, uv = [], [], []
        for j in range(steps+1):
            u = j/steps
            x = (u-.5)*self.span
            az = radians(self.az)+x/self.r
            # Trim each rib to the occupied region on either side. A few
            # transparent texels beyond that keep filtered ends invisible.
            left,right = max(0,int((j-1)*w/steps)-2),ceil((j+1)*w/steps)+2
            used = np.nonzero(np.max(data[:,left:right,0],axis=1)>.001)[0]
            if len(used):
                lo = self.bottom+max(0,used[0]-4)*(self.top-self.bottom)/n
                hi = self.bottom+min(n,used[-1]+5)*(self.top-self.bottom)/n
            else:
                lo,hi = self.h-40.,self.h+40.
            for k in range(ROWS+1):
                h = lo+k/ROWS*(hi-lo)
                r = self.radius(x,h)
                a,b = r*sin(az),r*cos(az)
                vs.append((a-p.x,b-p.y,base.ground_z(a,b,h)-p.z))
                uv.append((u,(h-self.bottom)/(self.top-self.bottom)))
                if j and k:
                    q = len(vs)-1
                    fs.append((q-ROWS-2,q-1,q,q-ROWS-1))
        name = 'LIFE_'+self.name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vs,[],fs)
        coords = np.array(uv,'f')[np.array(fs)].ravel()
        mesh.uv_layers.new(name='LIFE_Flow').data.foreach_set('uv',coords)
        mesh.update()
        mesh.materials.append(self.material(data))
        ob = bpy.data.objects.new(name,mesh)
        coll.objects.link(ob)
        # Exclude all secondary rays so the real AIR reflection on the
        # lacquer and the hero cover remains intact through the bank.
        ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = False
        ob.visible_volume_scatter = ob.visible_shadow = False
        velocity = base.V_LAND+Vector((*self.wind,0))
        for f in (1,base.LAST):
            ob.location = p+velocity*((f-1)/base.FPS)
            ob.keyframe_insert('location',frame=f)
        self.shear(ob,p,velocity,vs,uv)
        return ob

def suspended_shelf(c):
    """The two torn ends frame a clearing to the left of the glint."""
    az,r,h,w,d = SHELF
    a = Section('Shelf',az,r,h,w*1.34,h-1.64*d,h+.66*d)
    a.strand(-14.,-740,33.,522,1.42,4,2.1)
    a.fray(-5.,-27.,-65.,-305.,340.,1.22,-74.)
    a.streamer(-26.,-.5,-260.,410.,430.,.92,78.)
    a.strand(-13.,-460,8.,88,.78,9)
    a.strand(-9.,-1380,16.,90,.48,22)
    a.tau *= 1.-.78*ease((a.t+340.)/660.)
    # The far end separates into two strands around a wind-scoured slot.
    a.strand(12.,-420,17.,254,.77,-11)
    a.fray(22.,-1.,338.,-521.,268.,1.20,-103.)
    a.strand(10.,246.,8.6,53,.82,28.)
    a.strand(14.,-123,6.7,85,.61,14)
    a.strand(8.,-303,6.,66,.56,-33)
    a.strand(18.,73,8.,102,.46,12)
    a.strand(12.,-1080,18.,292,1.50,-16)
    a.fray(4.,22.,-575.,-158.,227.,1.21,-45.)
    a.shade = .36*ease((a.t+430.)/306.)*ease((a.s-5700.)/7600.)
    a.halo = .61*np.exp(-((a.t+445.)/640.)**2-((a.s-8300.)/11900.)**2)
    a.tau *= 1.-.82*ease(1.-np.abs((a.s+.9*a.t+1840)/7600.))
    a.tau *= 1.-.52*ease((a.t+260.)/705.)*ease(.46+.66*a.shreds-.6*a.body)
    slot = (a.s-12900.-5.4*(a.t+250.))/3170.
    a.tau *= 1.-.78*ease(1.-slot*slot+.35*a.fibres-.28*a.shreds)*ease((a.t+930.)/590.)
    a.front(-14.7,1.1,681.,411.,714.,1.26,.19,2.25)
    a.front(17.,6.,483.,230.,330.,.94,.54,-1.52)
    a.streamer(20.,7.,330.,-62.,247.,.76,-28.)
    a.comb(-13.,-.8,601.,-165.,181.,4,.61)
    a.comb(15.3,3.3,584.,-49.,285.,3,.65)
    # A cross-current has mixed one of the tight fronts into a longer
    # wake. Leave only a few broken, denser clots in the clearer air.
    turn = ease((a.t+530.)/868.)*ease((-a.s+1200.)/5400.)
    reach = ease(1.-((a.s+8100.+3.7*a.t)/4140.)**2+.19*a.fibres)
    a.tau *= 1.-turn*(.25+.68*reach)
    a.lee *= 1.-.65*turn
    a.fray(-11.,2.4,236.,232.,326.,.57,-44.)
    a.strand(-6.7,74.,8.2,104.,.52,25.,2.8)
    a.tau *= 1.-.68*ease(1.-((a.s+5530.-2.7*a.t)/2190.)**2+.29*a.tangle)*turn
    # Remnants wind round the brighter slot on the other side.
    curl = ease(.9-((a.s-14400.-3.2*a.t)/2850.)**2+.29*a.shreds)
    a.tau *= 1.-.67*curl*ease((a.t+217.)/552.)
    a.streamer(9.7,19.7,414.,-137.,165.,.63,85.)
    a.build(c)

def far_streaks(c):
    """The thin copper breaks, and three openings in the dusty air."""
    az,r,h,w,d = VEIL
    a = Section('Veil',az,r,h,w*1.76,h-1.73*d,h+.88*d)
    # Long path in dusty air at the western end. The penumbra feeds
    # weak diffuse light through the low shelf even below the direct rim.
    a.halo = 1.68*ease((a.s+18000.)/37600.)*np.exp(-.5*((a.t+1490.)/1290.)**2)
    a.tau += 1.37*a.halo
    a.strand(15.,-1230,40.,612,.81,4,1.85)
    a.strand(39.,-1790,18.,333,.65,-10,1.8)
    a.strand(51.,-470,17.,380,.70,23,2.6)
    a.streamer(47.,7.,337.,-513.,452.,1.48,-73.)
    a.streamer(6.,39.,-684.,-130.,343.,1.36,180.)
    # Gaps between two weakly backlit tails, feathering obliquely.
    branch = ease(1.-np.abs((a.s+3.7*a.t-20400.)/8600.))
    a.tau *= 1.-.76*branch*ease((-a.t+120.)/780.)*ease(.81+.33*a.fibres)
    for group in STREAKS:
        for shape in group:
            a.strand(*shape)
    for mid,width,offset,depth,climb in WINDOWS:
        x = (a.s*.001-mid)/width
        z = (.42*a.t+.58*a.z-offset-climb*x+24*a.tangle+9*a.grit)/depth
        aperture = 1.-.68*x*x-z*z-.24*a.shreds
        a.tau *= 1.-.81*ease(aperture-.24*x+.26*a.fibres)
    # Beyond the thinnest high streak much of the copper returns
    # through holes in the descending veil, in two crossing currents.
    thinning = ease((a.s+14000.)/15400.)
    slots = ease(.59+.46*a.body+.36*a.shreds+.14*a.fibres)
    a.tau *= 1.-.71*thinning*slots
    a.halo *= 1.-.37*thinning*(1.-slots)
    # The high veil runs out in a frayed, shallow tongue across
    # the copper. Only the last few shreds reach into the clearing.
    a.fray(-31.7,-48.1,1269.,-759.,268.,.45,91.)
    a.streamer(-33.4,-46.6,677.,-539.,198.,.31,-62.)
    a.fray(-19.3,-29.,-75.,-433.,294.,.72,134.)
    a.front(-32.4,-15.7,1150.,623.,582.,1.12,.45,2.47)
    a.fray(-23.8,-35.,1162.,-233.,246.,.97,51.)
    a.front(2.1,15.6,1051.,416.,718.,1.33,.51,1.33)
    a.shade = .36*ease((-a.s-16000.)/6500.)*ease((a.t-325.)/540.)
    a.front(43.3,21.,72.,605.,1064.,1.19,.86,-1.5)
    a.comb(-33.,-21.,1291.,-169.,200.,4,1.12)
    a.comb(4.6,21.,889.,121.,293.,5,.96)
    a.comb(32.1,47.,-305.,-461.,392.,3,.91)
    # A wind-scoured strip to separate high thin dust from the low
    # shadow. The low bank in front travels through the open reaches.
    across = ease((a.s-7200.)/19200.)
    opening = (a.t+616.-.028*(a.s-24500.)+68.*a.shreds)/379.
    a.tau *= 1.-.73*across*ease(1.-opening*opening+.30*a.fibres-.24*a.relief)
    a.tau *= 1.-.68*across*ease((a.t-60.)/710.)
    # A weak amber return below the thin tongue where it lies across
    # the cooler gap. Keep the light showing through the open centre.
    a.fray(-24.2,-8.4,-217.,-327.,341.,.62,44.)
    a.strand(-16.7,-483.,7.4,193.,.46,31.)
    a.halo += .44*np.exp(-((a.t+453.)/396.)**2-((a.s+18400.)/7400.)**2)
    # Where both nearer banks cross, discard the empty tail of the veil.
    # The remaining upper streak sits above them, keeping paths short.
    reach = 926.+3164.*ease((a.x+11500.)/9200.)
    a.tau *= ease((a.z+reach)/580.)
    a.build(c)

def east_bank(a):
    """Near bank at 157 km. The slanting slit lets the copper move behind it."""
    a.strand(-3.,-120,22.,406,.85,-15,2.35)
    a.strand(-12.,260,13.,163,.37,18)
    a.strand(-5.,460,21.,164,.95,-10,2.05)
    # A torn edge. Let the distant warm veil appear through
    # narrow channels as the two depths pass each other.
    a.lip(-19.,8.,975.,-316.,618.,1.03)
    a.fray(-13.,16.,1500.,-181.,345.,1.61,-39.)
    a.strand(6.,1280.,14.,256.,.46,-7.,1.28)
    a.strand(-6.,754.,7.2,190.,.74,11.)
    a.streamer(17.,-7.,1358.,-370.,262.,1.28,-47.)
    a.strand(-7.,810.,7.1,72,.91,21)
    hollow = ((a.s+1540.+4.2*(a.t-930.))/2860.)**2
    a.tau *= 1.-.83*ease(1.-hollow+.33*a.tangle)*ease((a.t-320.)/540.)
    a.strand(7.,553,11.,147,.98,11)
    a.strand(14.,-260,12.,124,.59,9)
    a.halo = .78*np.exp(-((a.t-950.)/528.)**2-((a.s+5510.)/6600.)**2)
    a.halo += .79*np.exp(-((a.t-1190.)/459.)**2-((a.s-8590.)/8500.)**2)
    a.shade = .24*ease((a.s+3440.)/4780.)*ease((a.t-634.)/444.)
    slit = a.t-1076.-.024*a.s+34.*a.shreds
    a.tau *= 1.-.92*ease(1.-np.abs(slit)/235.)*ease(.99+.37*a.fibres+.28*a.grit)
    a.front(-11.3,1.,1647.,308.,927.,1.81,.85,1.96)
    a.front(3.8,17.9,1110.,-309.,792.,1.85,.44,.74)
    a.comb(-8.8,-.2,1446.,-226.,240.,4,.52)
    # The narrow crest arcs the other way across the near bank.
    a.streamer(14.,4.3,1588.,-324.,196.,1.26,-33.)
    a.strand(10.4,1621.,6.3,62.,1.04,32.)
    a.shade += .14*ease((a.s-4100.)/2870.)*ease((a.t-1300.)/325.)
    # Warm diffuse light leaks into the exposed flecks. Let some
    # red persist in the detached fingers above the dark underside.
    ridge = ease((a.s-1400.)/3810.) * ease((a.t-160.)/562.)
    a.lee *= 1.-.34*ridge
    a.halo += .12*ridge*ease(a.lee+.31*a.fibres)

def west_bank(a):
    """At 186 km the lower breaks slide past the luminous veil farther out."""
    a.strand(-7.,-32,25.,323,.67,9,1.54)
    a.strand(-21.,-202,9.,183,.41,23)
    a.streamer(-24.,1.,510.,-210.,405.,.96,-150.)
    a.strand(-15.,-781,12.,108,.47,-5)
    a.strand(-14.,720.,17.,397,.91,-19,1.8)
    a.strand(-17.,880.,11.,170.,.42,-25)
    a.fray(-4.,-25.,1770.,-735.,474.,.97,74.)
    a.strand(-6.,1200.,12.,186.,.54,32.)
    # Keep the west bank under the first wind streak where
    # both would cross the east bank.
    cap = 1120.+970.*ease((a.x+20100.)/9640.)
    a.tau *= ease((cap-.56*a.z-.44*a.t+40.*a.fibres)/402.)
    a.strand(17.,435,16.,216,1.36,-22)
    a.strand(9.,-90,8.,104,.54,9)
    a.fray(26.,-1.,1380.,-645.,392.,1.36,-11.)
    a.streamer(8.,27.,1320.,-765.,399.,1.17,89.)
    a.fray(20.,-3.,1680.,-637.,348.,1.12,9.)
    a.strand(11.,802.,13.,99.,1.12,-25)
    a.shade = .33*ease((a.s-600.)/13240.)*ease((a.t-240.)/717.)
    cleft = ((a.s-17450.+5.3*(a.t-1150.))/3800.)**2
    a.tau *= 1.-.83*ease(1.-cleft+.13*a.shreds)*ease((a.t-200.)/790.)
    # A second shelf comes into view through this worn edge. Its
    # broken top moves across the fading base of the distant veil.
    scour = ease(.44+.62*a.shreds+.32*a.body+.25*a.fibres)
    a.tau *= 1.-.81*scour*ease((a.s-3100.)/5400.)
    a.front(-8.7,5.2,1690.,753.,836.,1.56,.93,1.56)
    a.front(8.1,24.6,1677.,537.,695.,1.26,1.12,2.05)
    a.comb(-6.,5.2,1455.,-170.,200.,3,.73)
    a.comb(12.1,25.4,933.,-451.,297.,4,.89)
    for shape in SCUDS:
        a.strand(*shape)
    a.tau *= 1.-.71*ease((a.body-.30)*.86)*ease((-a.t-610.)/550.)
    # A little in-scatter persists through the densest parts of
    # these detached shreds. Their redder lower edges thin out first.
    a.strand(-18.4,-1325.,4.2,57.,.39,12.)
    a.strand(12.3,-1144.,5.8,69.,.46,17.)
    a.halo = 1.24*ease((-a.t-360.)/730.)*ease(.96+.21*a.shreds)
    a.halo += .79*ease((a.s-950.)/23700.)*np.exp(-((a.t+170.)/462.)**2)
    a.lee *= 1.-.29*ease((a.s-4700.)/5200.)*ease((a.t-470.)/503.)
    a.halo += .17*ease((a.s-5000.)/7800.)*ease((a.t-460.)/610.)
    a.halo += .60*np.exp(-((a.t-917.)/643.)**2-((a.s+12000.)/11900.)**2)

def low_banks(c):
    """Two overlapping ranges below the bright rim. A few loose scuds
    underneath catch the far light where the denser mass has petered out.
    """
    for name,az,r,h,w,d,wind in BANKS:
        a = Section(name,az,r,h,w,h-.65*d,h+.52*d,wind)
        if name=='East':
            east_bank(a)
        else:
            west_bank(a)
        a.build(c)

def high_crest(c):
    """Last grey trace crossing the pale edge of the orange band."""
    a = Section('Crest',VEIL[0]+5.4,VEIL[1]+20100.,6550.,48100.,4680.,8240.)
    a.fray(19.,-20.,-732.,1030.,381.,1.55,126.)
    a.strand(9.8,-595,7.,123,.57,-8)
    a.strand(-5.5,-474,13.,85,.44,-35)
    a.strand(14.,-712,12.,78,.62,21)
    # One cooler, unusually high strand. Both fingers thin out in
    # the lee of the crest. Let the brighter sky cut back through it.
    a.front(10.3,-3.2,694.,821.,571.,1.62,.24,-2.8)
    a.fray(16.2,-15.6,821.,-741.,404.,1.54,-55.)
    a.streamer(1.4,13.7,268.,-364.,279.,1.32,74.)
    a.comb(15.2,1.4,646.,-328.,282.,4,1.28)
    slot = a.t-398.-.023*a.s
    a.tau *= 1.-.72*ease(1.-np.abs(slot)/232.+.29*a.shreds)
    a.shade = .51*ease((a.t+121.)/471.)
    a.tau *= .32+.68*ease(.85+.49*a.shreds-.49*a.body)
    # An oblique veil drifts across the two high, distant filaments.
    # Fade the underside slowly so the last strands mingle with the rim.
    a.strand(-15.4,1055.,7.4,242.,.52,-92.,1.37)
    a.fray(-18.5,-7.1,1276.,-1136.,441.,.72,136.)
    a.strand(-14.1,941.,4.9,94.,.47,-42.)
    a.tau *= 1.-.61*ease((-a.s-6250.)/5400.)*ease(.37+.36*a.shreds-.31*a.body)
    a.build(c)

def backlit_wisp(c):
    """Behind the shelf on the left, the last light thins out of the wisp."""
    a = Section('Wisp',SHELF[0]-.65,VEIL[1]+19300.,5240.,32700.,3960.,7930.)
    a.streamer(-12.,15.,46.,460.,310.,.85,-48.)
    a.strand(-4.,-65,10.,104,.62,16)
    a.strand(7.,125,9.,69,.50,8)
    a.strand(-2.4,568,10.6,91,.95,22,1.37)
    a.fray(-7.5,12.,742.,-310.,270.,.89,-63.)
    a.front(-9.2,8.4,1116.,483.,629.,1.65,.37,1.75)
    a.strand(-7.5,865,6.4,103.,.78,-31.)
    a.shade = .46*ease((a.t-444.)/399.)
    # A detached sliver along the top first cuts the copper
    # then disperses in the clearing just above the dense shelf.
    a.fray(-8.9,13.7,1991.,-526.,476.,1.40,31.)
    a.strand(-2.3,1937.,7.5,112.,1.01,-11.,1.89)
    a.strand(3.4,1423.,8.,81.,1.19,26.,1.47)
    a.halo = .19
    a.comb(-9.,8.7,2111.,-123.,120.,3,.89)
    gully = (a.s+2.15*a.t-4670.)/1640.
    a.tau *= 1.-.74*ease(1.-gully*gully+.25*a.rolls)*ease((a.t-1220.)/744.)
    a.build(c)

def low_air(c):
    """At the foot of the penumbra. The near edge of a slanting,
    sedimenting layer catches a little skylight from the south. Most
    of the plain stays in the clear. No overlap with the rim itself.
    """
    # Coarse grains settle out of the southern shelf in a long, sloping
    # fan between the high bank and the faintest foreground wisps.
    a = Section('Fall',198.8,150800.,3890.,33000.,1680.,5740.,(-6.,2.))
    a.strand(-3.,348.,13.7,742.,.27,-129.,1.54)
    a.fray(-13.8,5.1,1650.,-1890.,878.,.55,-122.)
    a.streamer(-8.5,12.3,751.,-1591.,626.,.37,325.)
    a.fray(-.4,10.2,226.,-1167.,568.,.56,121.)
    a.strand(5.,-1080.,8.6,172.,.52,-52.,1.8)
    a.halo = .34*ease((a.t+1170.)/2480.)
    a.tau *= .47+.49*ease(.56+.32*a.shreds+.51*a.body)
    a.tau *= ease((a.z+1410.)/590.+ease((a.x+1000.)/5100.))
    # The upper edge descends before the two higher banks overlap.
    cap = 1920.-970.*ease((a.x+5400.)/5920.)
    a.tau *= ease((cap-a.z)/510.)
    a.build(c)
    a = Section('Fetch',201.5,126500.,3330.,36700.,1600.,5290.,(-4.,4.))
    a.strand(-5.6,-150.,15.2,405.,.41,-37.,1.39)
    a.strand(-2.,281.,12.,245.,.42,-22.,2.17)
    a.front(-13.7,-1.5,1632.,654.,1030.,.75,.88,1.18)
    a.front(-2.5,14.9,476.,891.,1254.,.84,1.1,2.1)
    a.comb(-.3,11.7,264.,-884.,441.,3,.65)
    a.fray(7.,15.1,-281.,-263.,370.,.54,55.)
    a.streamer(-6.7,5.4,981.,-975.,444.,.55,-123.)
    a.fray(-8.7,3.9,843.,-536.,557.,.55,91.)
    a.halo = .24*ease((a.t+728.)/1140.)*ease((9700.-a.s)/7630.)
    a.strand(4.,-920.,7.,106.,.43,-61.)
    a.strand(-11.,-778.,7.,74.,.63,-18.)
    a.tau *= .29+.49*ease(.51+.56*a.body+.39*a.shreds)
    a.build(c)
    a = Section('Return',220.7,136500.,3820.,39900.,1610.,5330.,(-9.,-1.))
    a.strand(6.,-530.,16.,370.,.32,12.,2.1)
    a.strand(-9.,-454.,9.,164.,.41,51.)
    a.front(-13.,-.5,-432.,-812.,712.,.58,.92,.75)
    a.comb(-10.3,-1.5,-95.,267.,303.,3,.54)
    a.front(14.1,-4.6,1190.,328.,930.,.89,.86,-2.08)
    a.front(1.5,17.1,-343.,438.,733.,.72,1.01,2.52)
    a.streamer(17.,6.,-1125.,403.,412.,.77,73.)
    a.strand(-6.,-820.,8.,92.,.44,24.)
    a.fray(-16.6,6.4,596.,-1196.,392.,.47,-106.)
    a.streamer(6.5,16.6,476.,-819.,281.,.60,-170.)
    a.halo = .24*ease((a.t+441.)/1049.)*ease((a.s+9400.)/15600.)
    a.tau *= .43+.39*ease(.42-.29*a.shreds+.54*a.body)
    a.build(c)

def build():
    c = base.collection('LIFE')
    suspended_shelf(c)
    far_streaks(c)
    low_banks(c)
    high_crest(c)
    backlit_wisp(c)
    low_air(c)
