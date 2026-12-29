"""H | Light beyond the footprint.

Refine the *existing* exit horizon only. Air varies slowly with azimuth.
The occulting material low on it has its own parallax. Both are evaluated
on world directions by Hair.rim, including from a specular reflection.

Units in the tables below are compass degrees along the limb and thousandths
of vertical direction cosine relative to the sea tangent (roughly mrad).
The two atmospheric profiles come from the shared radiances. All fields
are built here from numbers, then packed into the file as shader data.
"""
import math
import bpy
import numpy as np
import base

SEED = 19730630
# Coverage includes the S1 mount, S2 chase and S5 reverse, with overlap
# into the shared horizon. Never tile an angular field around the globe.
AIR_A = (164., 320.)
AIR_E = (-55., 290.)
AIR_SIZE = (768, 1024)
DUST_A = (186., 267.)
DUST_E = (-26., 32.)
DUST_SIZE = (9216, 576)
CENTRE = .5 * sum(AIR_A)
# Widths and counts are set by these tables. The broad veils carry
# four narrower streaks. Tune VEILS before SLITS to change a silhouette.
# bearing, angular half length, elevation, half height, tilt, optical depth
VEILS = ((201.9, 10.4,  8.8, 2.5, -.29,  .81),
         (213.8,  6.1,  3.8, 1.6,  .19,  .61),
         (231.4, 10.2,  6.8, 3.2, -.19,  .76))
SLITS = ((205.8,  5.3, 15.9, 1.05, -.21,  .58),
         (211.4,  2.9,  9.9,  .67, -.28,  .93),
         (223.5,  3.6, 10.9,  .72,  .04,  .50),
         (233.6,  3.4, 15.7,  .53,  .39,  .35))
# centre bearing, width, amount
THIN = ((198.9, 2.3, .42), (213.4, 2.5, .30), (234.3, 2.9, .39))
GAPS = ((217.2, 2.8, .74), (220.5, 1.9, .53))
COOL = ((205.5, 3.1, .34), (222.3, 2.8, .51))
SOFT = ((202.3, 4.7, .41), (217.3, 3.1, .45), (232., 6.8, .56))
WARM = (227.6, 5.6, .24)
# Raised optical depth at the southern end and above the aftmost dust.
# The thin high path varies on much broader scales than individual veils.
COLUMNS = ((201.,6.8,.26), (212.8,3.1,.18), (224.6,2.9,.23), (234.,5.7,.47))
PATCHES = ((202.,4.1,.41), (216.9,2.7,.17), (233.,9.2,.81))
# Wider dust columns that soften the central core towards the axis.
DUST_COLUMNS = ((215.2, 3.4, .43), (220.4, 1.9, .31), (234.5, 3.6, .42))
FIBRES_PER_DEGREE = 3.4
# Glancing sightlines through ice near 7.5 km. The tops blow out
# horizontally in the shear. Bearing and widths in degrees either
# side, height relative to tangent, thickness, tilt, optical depth.
FEATHERS = ((208.7, 5.8, 8.3, 20.7, 1.37, -.40,  .68),
            (213.5, 1.6, 3.5, 12.5,  .45, -.40,  .44),
            (225.4, 5.2, 2.8, 16.3,  .74, -.51,  .66),
            (231.2, 1.7, 4.7, 19.2,  .61,  .41,  .51),
            (248.4, 2.8, 3.1, 14.7, 1.15, -.52,  .94),
            # A more transparent remnant on the opposite slope of
            # the inversion. It cuts only partway into the opening.
            (216.2, 1.3, 3.2, 19.6,  .96,  .34,  .63),
            (220.9, 2.6, 1.3, 16.8,  .43, -.43,  .50))
ROOF_VEIL = (249.5, 5.7, 13.)
LOW_DUST_RANGE = 428000.
# Thin layers compressed by the long sightline below the 7.5 km ice.
# azimuth and half-length (degrees), height ASL and depth (m),
# rise along layer (m/degree), optical depth at the head
SHEETS = ((200.7, 5.1, 2480., 315.,   8., .67),
          (207.4, 3.8, 3730., 130., -57., .51),
          (210.1, 4.1, 1850., 310., -48., .57),
          (215.2, 2.8, 3620., 186.,  31., .54),
          (218.2, 1.6, 3060.,  83.,  -8., .32),
          (222.6, 5.7, 1330., 296.,  39., .56),
          (223.2, 2.9, 4860., 128.,  35., .44),
          (230.4, 5.1, 5140., 191., -46., .36),
          (235.9, 3.1, 2920., 372.,  44., .46),
          (216.4, 3.4, 4020., 211.,  81., .76),
          (220.6, 2.5, 3400.,  95., -29., .54))
# Drift in angular units at the high layer, converted to metres.
DRIFT_DISTANCE = base.SPEED * (base.DRIFT_KEYS[-1][0]-base.DRIFT_KEYS[0][0]) / base.FPS
HIGH_RANGE = DRIFT_DISTANCE / (base.DRIFT_KEYS[-1][1]-base.DRIFT_KEYS[0][1])
# Laminar outflow above the broken ice. From the denser windward
# shoulder to the last shred. Bearings in degrees, height ASL, fall
# along the layer, initial depth in metres, optical depth, strands.
OUTFLOW = ((212.4, 218.95, 9490., 415., 415., .46, 13),
           (222.6, 219.55, 7950., 627., 117., .62,  6),
           (229.6, 226.45, 9840., 547., 349., .63,  9))
# Small groups of falling ice at the two ends of the western opening.
# Bearing, height above the tangent, change of height per degree,
# drift along the shear, optical depth and number of parent tufts.
FALLS = ((216.39, 21.8,-.64,  1.93, .39, 7),
         (220.43, 14.9,-.28,  -.87, .76, 4),
         (229.43, 25.6, .83, -2.21, .49, 9))


def _smooth(x, a, b):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def _lobes(x, specs):
    return sum(amplitude*np.exp(-((x-centre)/width)**2)
               for centre, width, amplitude in specs)


def _grid(bounds, count):
    a, b = bounds
    return a + (b-a)*(np.arange(count, dtype='f')+.5)/count


def _profile(tree, name, y):
    """Monotone cubic in log radiance. No corners in blue falloff near
    34/44/59 mrad, which become visible steps through the 76 mm lens."""
    ramp = tree.nodes[name].color_ramp
    x = np.array([(e.position-.2)*250. for e in ramp.elements], dtype='f')
    c = np.log(np.array([e.color[:3] for e in ramp.elements], dtype='f'))
    d = np.diff(c, axis=0)/np.diff(x)[:, None]
    m = np.zeros_like(c)
    d0, d1 = d[:-1], d[1:]
    same = d0*d1 > 0.
    m[1:-1][same] = 2.*(d0*d1)[same]/(d0+d1)[same]
    i = np.clip(np.searchsorted(x, y)-1, 0, len(x)-2)
    h = (x[i+1]-x[i])[..., None]
    u = np.clip((y-x[i])[..., None]/h, 0., 1.)
    t = u*u*(3.-2.*u)
    return np.exp(c[i]+t*(c[i+1]-c[i])+h*u*(1.-u)*((1.-u)*m[i]-u*m[i+1]))


def _colour(v):
    return np.asarray(v, dtype='f')


def _diffuse(rgb, spread):
    """Angular spread from crossing strata at slightly different heights.
    Smooth in log radiance. 'spread' is sigma, in mrad."""
    sigma = spread * AIR_SIZE[1]/(AIR_E[1]-AIR_E[0])
    radius = int(3*sigma+.5)
    shifts = np.arange(-radius,radius+1, dtype='f')
    kernel = np.exp(-.5*(shifts/sigma)**2)
    a = np.pad(np.log(rgb), ((radius,radius),(0,0),(0,0)), mode='edge')
    out = np.zeros_like(rgb)
    for k, w in enumerate(kernel/sum(kernel)):
        out += w*a[k:k+len(out)]
    return np.exp(out)


def _air(tree, partial):
    """A narrower, warmer path facing the shadow. A brighter crest
    above BANK and a wider band of blue aft as the shadow runs ahead."""
    a = _grid(AIR_A, AIR_SIZE[0])[None, :]
    q = _grid(AIR_E, AIR_SIZE[1])[:, None]
    west = _smooth(a, 200., 236.)
    axis = np.maximum(0., np.cos(np.radians(a-base.AXIS_AZ)))
    thin = _lobes(a, THIN)
    cool, warm = _lobes(a, COOL), _lobes(a, (WARM,))
    soft = _lobes(a, SOFT)
    # Local optical width changes independently of peak altitude.
    # Make some room beneath the crest for the taller western bank.
    peak = 17.9 + .7*west + 18.*warm - 1.6*axis + .31*np.sin(.41*a)
    # The peak tracks transmittance above the fixed geometric limb.
    # A lifted inversion admits a shallower blue path over the aft
    # quadrant. Its eastern edge dies in dust ahead of the aircraft.
    shelf = _lobes(a, ((211.6,3.2,.49), (221.8,2.7,.76), (229.,6.9,1.)))
    peak += .79*shelf - _lobes(a, ((217.4,2.1,.81),(224.2,1.6,.4)))
    # A shallower grazing ray clears the tops of the western ice.
    # Raise only the altitude of maximum transmission, never the dip.
    ice = _smooth(a,216.8,224.2)*_smooth(a,233.9,227.5)
    peak += 1.86*ice
    column = _lobes(a,COLUMNS)
    # Beyond the last bank a clearer western sky comes into view just
    # above the port glazing. Keep the returning blue there broad.
    clear = _smooth(a,238.,249.)
    width = .78 + .031*west - .16*axis - .20*thin + .065*soft - .28*column
    width += .036*shelf - .092*_lobes(a, ((217.7,3.7,1.),(224.9,1.9,.67)))
    width += .094*clear
    shoulder = _smooth(q, 14., 48.)
    t = 18.+(q-peak)/(width + shoulder*(.076*west+.11*cool+.038*shelf))
    # In the upper air each ray samples a much longer column above
    # the weather. Do not carry the scalloped dust profile up with it.
    high = _smooth(a,209.,233.)
    tall = .716 + .149*high - .175*axis + .11*clear
    long_ray = 18.+(q-17.4-2.4*high)/tall
    above_ice = .91*_smooth(q,22.,46.)
    t += above_ice*(long_ray-t)
    name = 'Penumbral sky' if partial else 'Afterglow'
    rgb = _profile(tree, name, t)
    if partial:
        # Only the distant air is coming into the light. Split its
        # colours above the warm band and leave the low country dim.
        rgb *= (.26+.72*west+.29*clear)[..., None]
        rgb *= (.41+.59*_smooth(q, 12., 51.))[..., None]
        rgb *= _colour((.83,.94,1.09))
        # In the view back along the windows the blue extends well
        # above the last knot of the shared ramp. Approximate its
        # three penumbral shoulders by continuous curves through
        # 33, 60, 102 and 199 mrad, with the shortest waves reaching
        # highest. Continue falling off into the top of the frame.
        slant = np.maximum(q,0.)[...,None] / _colour((34.,47.,114.))
        day = _colour((1.40,1.20,.97))/(1.+slant**_colour((2.25,1.88,1.90)))
        # The northwestern column is clearing first. Longer warm
        # paths still pass through dust near the tangent.
        westward = _smooth(a,249.,288.)
        day = day * (.75+.33*westward)[...,None]
        blend = _smooth(a,243.,262.)*_smooth(q,21.,47.)
        rgb += blend[...,None]*(day-rgb)
        return _diffuse(rgb, 3.8)
    # Chroma in totality. A slightly green-blue path on the edge, with
    # less of the short wavelengths getting through toward the axis.
    rgb *= (.87-.57*axis**1.5-.36*thin*(1.-above_ice)+.01*west)[..., None]
    rgb *= 1.+(shoulder*axis)[..., None]*_colour((-.10,-.27,-.32))
    rgb *= 1.+_smooth(t, 28., 73.)[..., None]*_colour((.64,-.08,-.09))
    blue = np.exp(-((t-43.)/16.)**2)
    rgb *= 1.+blue[...,None]*_colour((.04,-.31,.10))
    # A small long-wave component through the crossover into blue.
    # This keeps the red response smooth at the edge of the film gamut.
    diffuse = np.exp(-((t-35.1)/9.)**2)
    rgb *= 1.+diffuse[...,None]*_colour((.37,.012,.054))
    aqua = np.exp(-((t-26.)/6.)**2)
    rgb *= 1.+aqua[...,None]*_colour((-.52,.22,-.075))
    rgb *= 1.+(cool*aqua)[...,None]*_colour((-.32,.13,.29))
    # Long path through powder. A trace of pale gold lies immediately
    # below the cream, and several muted patches interrupt the seam.
    lo = np.exp(-((t-3.)/13.)**2)
    rgb *= 1.+lo[...,None]*_colour((-.24,.094,1.04))
    rgb *= 1.+np.exp(-((t-13.)/6.5)**2)[...,None]*_colour((.044,.018,-.22))
    rgb *= 1.+(warm*lo)[...,None]*_colour((.72,.05,-.28))
    amount = (soft*np.exp(-((q-12.)/12.)**2)*.42)[...,None]
    rgb += amount*(rgb.mean(axis=2, keepdims=True)-rgb)
    # At bearings toward the umbra the direct, long-path component
    # is lost first. Keep a warm leak below the blue in that direction.
    long_path = _smooth(a, 219., 196.)
    tau = long_path * np.exp(-((t-19.)/13.5)**2)
    rgb *= np.exp(-tau[...,None]*_colour((.12,.84,1.08)))
    # Diffuse scatter remains even along the most extinguished rays.
    fill = _smooth(q, 37., 81.)*axis
    rgb += fill[...,None]*_colour((.0036,.0039,.0048))
    # Soften successive transitions, retaining a slimmer continuous
    # white stroke along the densest part of the limb.
    # The long tangent warms the low light. More of the high contrast
    # survives at the very peak than in the blue or the dusty foot.
    light = np.exp(-((t-17.9)/10.5)**2)
    rgb *= np.exp(-(light * (.54+column-.41*clear))[...,None]*_colour((.88,.93,1.06)))
    rgb *= 1.+(clear*lo)[...,None]*_colour((.38,.14,.02))
    # Above the tangent the lowest blue paths still cross the shadow.
    # Partial adds the lit high-altitude component as the path clears.
    above = _smooth(t, 18., 36.)*_smooth(t, 90., 49.)
    rgb *= np.exp(-((.24+.44*long_path)*above)[...,None]*_colour((1.04,1.,.76)))
    smooth = _diffuse(rgb, 3.4)
    strength = .42+.55*_smooth(q, 19., 32.)
    rgb += strength[...,None]*(smooth-rgb)
    # A short clear reach beside the warm path. Widen the upper side
    # towards aqua, leaving copper underneath even at the crest.
    aperture = _lobes(a, ((209.,2.1,.24),(218.,1.8,.46),(222.9,2.2,.72),
                          (228.4,2.65,1.),(235.6,1.7,.32)))
    sigma = 1.60 + 1.03*aperture + .48*_smooth(t,17.,22.)
    core = np.exp(-((t-17.8)/sigma)**2)*(.12+.88*west)
    rgb += (core*(1.-soft)*(.58+.74*aperture))[...,None]*_colour((.80,.78,.45))
    # Slant optical depth through the last tens of kilometres of
    # suspended sand. Towards the forward view colour and light
    # go out together. Only the lowest paths stay warm. The gap in
    # this layer is behind the brightest of the western banks.
    occlusion = _smooth(a, 229., 205.)*_smooth(a,196.,207.)
    occlusion += _lobes(a, DUST_COLUMNS)
    low_path = np.exp(-((t-18.)/18.)**2)
    low_path += .17*np.exp(-((t-44.)/20.)**2)
    rgb *= np.exp(-(occlusion*low_path)[...,None]*_colour((.79,.92,.91)))
    muted = occlusion*np.exp(-((t-24.)/11.)**2)
    rgb += .29*muted[...,None]*(rgb.mean(axis=2,keepdims=True)-rgb)
    # Long-path dust intrudes above the warm component. A little of
    # its amber survives beneath the western bank, further south its
    # upper shadow cuts through to the blue.
    crossing = _lobes(a, ((214.8,3.6,.19),(220.6,1.57,.18),(231.7,2.1,.16)))
    rgb *= np.exp(-(crossing*np.exp(-((q-18.8)/7.3)**2))[...,None]
                  *_colour((.81,1.06,1.18)))
    # Aerosol extinction under the inversion. The deepest path drops
    # away first, then a thinner patch above the western bank. A short
    # stretch of clear air lies just east of it. Keep its bright crest
    # distinct from the warm scatter lower down, even on the long lens.
    below = ice*np.exp(-((t-10.2)/6.4)**2)
    haze = _lobes(a, ((221.5,1.31,.31),(224.3,1.83,.16),
                      (228.7,1.24,.39),(231.2,1.7,.20)))
    tau = .47*below + haze*np.exp(-((t-18.8)/7.4)**2)
    rgb *= np.exp(-tau[...,None]*_colour((1.02,1.,.94)))
    clear_path = _lobes(a, ((222.8,1.17,.105),(226.65,1.77,.29)))
    rgb += (clear_path*np.exp(-((t-18.)/2.)**2))[...,None]*_colour((1.,.97,.59))
    # Under the shadow the lower haze loses its direct illumination.
    # The sky component persists above it. Scatter through two clear
    # reaches leaves a trace of warm light underneath the cool one.
    forward = _smooth(a,220.,202.)*_smooth(a,190.,198.)
    windows = _lobes(a, ((201.1,1.53,.77),(210.7,1.91,.60)))
    under = forward*(1.-windows)*np.exp(-((t-8.5)/15.)**2)
    rgb *= np.exp(-under[...,None]*_colour((1.36,1.09,.60)))
    twilight = forward*np.exp(-((t-25.)/14.)**2)
    rgb *= 1.+twilight[...,None]*_colour((.03,-.23,.21))
    rgb += (twilight*(.25+.75*windows))[...,None]*_colour((.035,.036,.034))
    # Ease the red cutoff in cobalt where the column is thinnest.
    scattering = np.exp(-((t-49.)/17.)**2)*_smooth(a,242.,231.)
    rgb += scattering[...,None]*_colour((.008,.001,0.))
    return rgb


def _noise(rng, x, y, stepx, stepy):
    """Anisotropic value field. Lift small scales only where extinction
    is changing. No Blender noise texture stretched over the whole limb."""
    u, v = (x-DUST_A[0])/stepx+3., (y-DUST_E[0])/stepy+3.
    i, j = np.floor(u).astype('i'), np.floor(v).astype('i')
    a = rng.standard_normal((int(j.max())+2, int(i.max())+2), dtype='f')
    du, dv = u-i.astype('f'), v-j.astype('f')
    u = du*du*(3.-2.*du)
    v = dv*dv*(3.-2.*dv)
    # Separable interpolation. Work only on knot rows until the last
    # step to keep build time and peak memory down.
    i, j = i[0], j[:,0]
    p = a[:,i]
    along = p + u*(a[:,i+1]-p)
    bottom = along[j,:]
    return bottom + v*(along[j+1,:]-bottom)


def _sheets(a, q, low):
    """Long, shallow inversions in the far layer. Project each height
    through the same curvature as the near dust. Dust settles below
    a cap, giving it a sharper upper edge and a diffuse lower one."""
    rng = np.random.default_rng(SEED+1)
    dip = math.sqrt(1.-(base.EARTH_R/(base.EARTH_R+base.ALTITUDE))**2)
    z = q*.001-dip
    asl = base.ALTITUDE+base.sag(LOW_DUST_RANGE)+LOW_DUST_RANGE*z/np.sqrt(1.-z*z)
    def wind(step):
        return _noise(rng,a,q[:1],step,1.)
    draft = 155.*wind(2.53)+65.*wind(.74)+27.*wind(.19)
    ripples = _noise(rng,a,q,.53,.51)+.52*_noise(rng,a,q,.14,.25)
    fine = _noise(rng,a,q,.076,.44)+.55*_noise(rng,a,q,.032,.18)
    tau = np.zeros_like(low)
    for az,w,top,h,slope,depth in SHEETS:
        l,r = np.searchsorted(a[0], (az-3.*w,az+3.*w))
        b = np.s_[:,l:r]
        x = a[b]-az
        # The sheet frays into separate short lengths. Accumulation
        # varies much faster along the top than the height of the cap.
        swell = (wind(.95)+.54*wind(.37)+.27*wind(.096))[b]
        cap = top+slope*x+draft[b]+.33*h*swell
        height = h*(1.+.50*np.tanh(.87*swell))
        density = np.clip(.86+.51*swell+.35*fine[b]+.44*ripples[b],0.,2.2)
        f = (asl-cap-27.*ripples[b]-15.*fine[b])/height
        thickness = np.exp(-(x/w)**2-f*f*np.where(f>0.,2.22,.46))
        tau[b] += depth*density*thickness
    # The downwind edge is open where the low sheets have dispersed.
    holes = _lobes(a, ((217.6,.92,.83),(219.98,.46,.92),(222.4,1.3,.78)))
    tau *= 1.-holes*_smooth(q,4.,8.)
    return 1.-(1.-low)*np.exp(-tau)


def _feathers(a, q, lanes, fray):
    """High ice seen edge on. Each head sheds a long tapered end
    with finer threads seen in transmission below the top."""
    rng = np.random.default_rng(SEED+2)
    def flow(width):
        return _noise(rng,a,q[:1],width,1.)
    broken = _noise(rng,a,q,.29,.26)+.54*_noise(rng,a,q,.083,.21)
    plume = np.zeros_like(lanes)
    eddy = np.random.default_rng(SEED+3)
    for az,left,right,el,h,slope,tau in FEATHERS:
        l,r = np.searchsorted(a[0],(az-left*1.6,az+right*1.6))
        sl = np.s_[:,l:r]
        x = a[sl]-az
        u = x/np.where(x<0.,left,right)
        # Displace a coherent lid. Keep the small turbulent eddies
        # subordinate to the long shear along the layer.
        flow1 = flow(1.81)[sl]
        flow2 = flow(.42)[sl]
        ceiling = el+slope*x+.28*flow1+.105*flow2+.05*flow(.12)[sl]
        shape = _smooth(abs(u),1.52,.06)
        vent = .54+.46*np.tanh(.86*flow1-.51*flow2+.53)
        shape *= vent
        width = .15 + h*(.21+.79*shape)*(.88+.37*np.tanh(flow1+.58*flow2))
        z = (q-ceiling-.062*broken[sl]-.024*fray[sl])/width
        lid = np.exp(-z*z*np.where(z>0.,2.9,.56))
        fibres = .54*broken[sl]+.25*fray[sl]+.39*lanes[sl]
        holes = .85+.39*flow(.93)[sl]+.24*flow2
        # A detached shred below the main sheet, stretched by wind.
        under = np.exp(-((z+2.07+.22*flow2)/.46)**2)
        density = lid*np.clip(holes+.53*fibres,0.,1.85)
        density += .47*under*np.clip(.5+.41*fibres-.43*flow2,0.,1.52)
        patch = plume[sl]
        patch += tau*shape*density
        # Thin fibres are pulled off these lids. Some are less than
        # 100 m deep, just a couple of pixels in the long shot.
        for _ in range(round(FIBRES_PER_DEGREE*(left+right))):
            centre = eddy.uniform(-left,right)
            span = eddy.uniform(.36, 2.4)
            x0,x1 = np.searchsorted(x[0],(centre-span,centre+span))
            b = np.s_[:,x0:x1]
            dx = (x[b]-centre)/span
            lip = ceiling[b]+eddy.uniform(-2.8,.9)*h
            lip += eddy.uniform(-.35,.55)*dx+.044*flow(.05)[sl][b]
            dz = q-lip-.025*fray[sl][b]
            size = eddy.uniform(.104,.31)
            fil = np.exp(-3.*dx*dx-(dz/size)**2)
            fil *= np.clip(.76+.22*fray[sl][b]+.39*broken[sl][b],.04,1.52)
            patch[b] += eddy.uniform(.18,.69)*shape[b]*tau*fil
    return plume


def _outflow(a, q, lanes, fray, tongues, shine):
    """Seen nearly edge-on at 315 km. A thin stable cap, falling ice
    underneath, then a few narrow strands separating in shear. All
    self-shadow and forward scatter share the moving high-air mask."""
    rng = np.random.default_rng(SEED+8)
    top = base.ALTITUDE + base.sag(HIGH_RANGE)
    dip = math.sqrt(1.-(base.EARTH_R/(base.EARTH_R+base.ALTITUDE))**2)
    sine = q*.001-dip
    height = top + HIGH_RANGE*sine/np.sqrt(1.-sine*sine)
    for head,tail,alt,drop,depth,tau,count in OUTFLOW:
        span = tail-head
        l,r = np.searchsorted(a[0], sorted((head-.19*span,tail)))
        s = np.s_[:,l:r]
        def wind(step):
            return _noise(rng,a,q[:1],step,1.)[s]
        x = (a[s]-head)/span
        u = np.maximum(0.,x)
        rise = _smooth(x,-.19,.055)
        fade = rise*_smooth(x,1.,.10)
        # A broad draught raises the top. Only small ripples reach the
        # cap, while a ragged underside falls out in longer streamers.
        roll = wind(.82) + .29*wind(.21)
        rough = wind(.11) + .58*wind(.028)
        crest = alt-drop*u**1.42 + 59.*roll + 12.*rough + 7.*fray[s]
        z = (height-crest)/depth
        swell = .67+.24*np.tanh(roll+.31*rough) + .07*lanes[s]
        neck = .17+rise*(.28+.4*fade)*np.maximum(.14,swell)
        dz = (z+.38*neck)/neck
        lid = np.exp(-dz*dz*np.where(dz>0.,5.4,1.12))
        vapour = .45*lanes[s]+.23*fray[s]+.28*roll+.12*rough
        body = lid*np.clip(.91+vapour,.04,1.72)
        # Fragments peel off with different settling speeds, then
        # trail almost level and disappear into the longer column.
        for _ in range(count):
            start = rng.uniform(-.05,.47)
            end = rng.uniform(start+.16,1.)
            draw = _smooth(x,start,end)
            flow = .063*wind(.23)+.045*wind(.062)
            fall = rng.uniform(.22,1.27)+rng.uniform(.23,2.8)*draw+flow
            thin = rng.uniform(.075,.31)*(1.-.53*draw)
            fil = np.exp(-((z+fall)/thin)**2)*draw*(1.-draw)
            body += fil*rng.uniform(.24,1.25)*np.clip(.88+vapour,.04,1.58)
        tongues[s] += tau*fade*body
        shine[s] += tau*fade*np.exp(-((dz-.31)/.49)**2)*np.clip(.63+.21*vapour,0.,1.)


def _fallstreaks(a, q, lanes, fray, tongues, shine):
    """Ice leaves the underside of a cap, accelerates in the shear
    and evaporates. Only the exposed tops see returning sunlight."""
    rng = np.random.default_rng(SEED+22)
    wind = np.random.default_rng(SEED+23)
    # Break the long parallel edges in the lee of the upper shelf.
    breaks = _lobes(a, ((215.8,1.03,.62),(221.19,.64,.74),(224.27,1.05,.91),
                        (226.09,.57,.66)))
    tongues *= 1.-breaks*_smooth(q,10.,16.)*_smooth(q,23.,19.)
    for az, el, tilt, shear, depth, count in FALLS:
        w = abs(shear)
        x0,x1 = np.searchsorted(a[0],(az-2.4*w,az+2.4*w))
        y0,y1 = np.searchsorted(q[:,0],(el-8.,el+5.))
        sl = np.s_[y0:y1,x0:x1]
        x = a[:,x0:x1]-az
        # The large eddies bend entire groups. Only the smallest
        # ones disturb the ceiling itself.
        z = q[y0:y1]-el-tilt*x-.15*lanes[sl]-.047*fray[sl]
        # Sharp, intermittent caps where the lifted air reaches
        # saturation. The crest breaks before the falling ice does.
        ruffle = _noise(wind,a[:,x0:x1],q[:1],.084,1.)
        ice = np.zeros_like(z)
        for _ in range(count):
            centre = w*rng.uniform(-.56,.57)
            shoulder = rng.uniform(.10,.39)*w
            thick = rng.uniform(.29,.99)
            dz = z-rng.uniform(-.68,.66)
            fall = np.maximum(-dz,0.)
            tail = rng.uniform(1.35,4.1)
            u = np.minimum(1.,fall/tail)
            drift = shear*rng.uniform(.44,1.23)*u**1.47
            dx = x-centre-drift
            across = dx/(shoulder*(1.+.66*u))
            edge = dz/thick+.48*across*across
            cap = np.exp(-1.07*across**2-np.where(edge>0.,5.8,1.8)*edge**2)
            lip = dz+.15*across**2-.043*ruffle
            skin = np.exp(-.58*across**2-(lip/.126)**2)
            skin *= np.clip(.87+.58*ruffle+.33*fray[sl],0.,1.53)
            # The narrow filaments fan out under dense parts of the
            # top, then the smallest grains disappear into the veil.
            plume = np.exp(-across**2)*_smooth(u,1.,.05)*_smooth(dz,.1,-thick)
            threads = 0.
            for _ in range(3):
                stem = across+rng.uniform(-.95,.95)+rng.uniform(-.82,.86)*u
                stem += .05*fray[sl]
                threads += np.exp(-(stem/rng.uniform(.09,.34))**2)
            ice += rng.uniform(.35,.87)*(cap+.89*skin+plume*(.24+.65*threads))
        tau = depth*ice*np.clip(.85+.28*lanes[sl]+.28*fray[sl],.07,1.68)
        tongues[sl] += tau
        # Integrate extinction from the top down. Thin edges transmit
        # the warm light, dense tails retain a cooler self-shadow.
        step = (DUST_E[1]-DUST_E[0])/DUST_SIZE[1]
        above = np.cumsum(tau[::-1],axis=0)[::-1]*step
        shine[sl] += 3.7*tau*np.exp(-4.5*above)


def _shafts(a, q, tongues):
    """Very soft shadows cast down into the illuminated dust. March
    from top to bottom, shifting the optical depth along the projected
    solar ray. Scatter and the depth of the layer blur it with distance."""
    x0,x1 = np.searchsorted(a[0],(197.,242.))
    y0,y1 = np.searchsorted(q[:,0],(3.,31.))
    depth = tongues[y0:y1,x0:x1]
    bearing = a[0,x0:x1]
    dz = q[1,0]-q[0,0]
    shift = math.degrees(.001*dz)/(bearing[1]-bearing[0])
    shift *= 1./math.tan(math.radians(base.SUN_EL))
    step = shift*np.sin(np.radians(base.SUN_AZ-bearing))
    lit = _smooth(bearing,197.,204.)*_smooth(bearing,242.,236.)
    source = depth*_smooth(q[y0:y1],12.,18.)
    tau = np.zeros_like(bearing)
    for i in reversed(range(len(source))):
        tau += step*(np.roll(tau,-1)-tau)
        tau = .97*(.64*tau+.18*(np.roll(tau,3)+np.roll(tau,-3)))
        depth[i] += .26*lit*(1.-np.exp(-tau))*_smooth(q[i+y0,0],3.,10.)
        tau += dz*source[i]


def _dust():
    """Optical depths on the tangent. Red holds the high shreds,
    green the more distant low material and blue the warm light
    scattered back at the boundaries of the dust.

    At 315 km, one mrad covers 315 metres vertically. Fields hundreds
    of metres deep can leave very long, fine marks here.
    """
    rng = np.random.default_rng(SEED)
    a = _grid(DUST_A, DUST_SIZE[0])[None, :]
    q = _grid(DUST_E, DUST_SIZE[1])[:, None]
    def along(size):
        return _noise(rng,a,np.zeros((1,1),dtype='f'),size,1.)
    def field(dx, dy):
        return _noise(rng,a,q,dx,dy)
    # Wide striations with discontinuities over hundreds of metres.
    # Vary optical depth more than crest height on the short scales.
    lanes = field(2.2,1.2) + .48*field(.71,.59) + .29*field(.16,.34)
    heads = field(.31,2.1) + .62*field(.133,1.04) + .38*field(.059,.52)
    fray = field(.12,.37) + .58*field(.053,.21) + .37*field(.027,.18)
    drift = along(2.81)+.39*along(.75)+.13*along(.32)
    bend = .38*drift+.093*lanes+.052*heads+.024*fray
    gates = 1.-_lobes(a,GAPS)
    tongues = np.zeros_like(bend)
    shine = np.zeros_like(bend)
    for i, (az, w, el, h, slope, depth) in enumerate(VEILS+SLITS):
        # Beyond this support, the largest change in opacity would
        # be less than a hundredth of a code value in the packed mask.
        l, r = np.searchsorted(a[0],(az-3.6*w,az+3.6*w))
        patch = np.s_[:,l:r]
        dx = a[patch]-az
        x = dx/w
        k = (along(.91+.22*i)+.36*along(.46)+.14*along(.17))[patch]
        wide = i < len(VEILS)
        wind = (.51 if wide else .31)*k+bend[patch]
        dz = q-el-slope*dx-wind
        # Veils release long tails with occasional denser upstream heads.
        spread = h*np.maximum(.25,1.+.41*np.tanh(k)+.11*heads[patch]-.21*x*x)
        r = dz/spread
        line = np.exp(-(1.15*x*x+r*r))
        relief = .59*lanes[patch] + .3*heads[patch] + .32*fray[patch] + .32*k
        thick = np.clip(1.+relief*(.73 if wide else 1.03),.015,2.21)
        under = np.exp(-(.78*x*x+(.43*r+.53)**2))
        thick = line*thick+.27*under*np.clip(.8+.32*lanes[patch], .18,1.5)
        tongues[patch] += depth*thick
        # Weak forward scatter on the upper folds. Dies before the tail.
        shine[patch] += np.exp(-2.*x*x-((r-.82)/.61)**2)*np.clip(.54+.34*heads[patch],0.,1.)
    # A very distant, high remnant over the southern edge. Several
    # hundred km of backlighting strip the colour out of its upper lip.
    top = 24.2-.16*(a-202.)+.49*along(3.36)+.24*along(.61)+.12*lanes+.04*heads
    cap = np.exp(-((q-top)/(1.54+.72*np.tanh(along(1.53))))**2)
    cap *= np.clip(1.+.14*heads+.23*lanes+.06*fray,.18,1.48)
    # The lee side of the southern cap is eroding. Keep the broad
    # shadow but split the lower edge just above the cold return.
    breach = _lobes(a, ((200.8,1.22,.81),(205.6,1.86,.60)))
    rift = _smooth(q-top+.34*lanes+.13*heads,1.4,-.79)
    tongues += cap*.82*_smooth(a,215.,195.)*(1.-breach*(.47+.53*rift))
    tongues *= gates
    axis = np.maximum(0., np.cos(np.radians(a-base.AXIS_AZ)))
    # The western veil trails off in a finer grazing layer seen only
    # for a moment above the white roof. Quiet and hazier here.
    roof, w, h = ROOF_VEIL
    tail = np.exp(-((a-roof)/w)**2)
    f = q-h-.26*(a-roof)-.4*bend
    soft = np.exp(-((f-2.8)/1.02)**2)*.47+np.exp(-(f/3.95)**2)*.57
    tongues += tail * soft * np.clip(.47+.26*lanes+.12*heads,0.,1.)

    # A low, blown-away layer. The longest streaks nearly disappear on
    # the left. The openings on the right let more of the red light
    # through. Most of the air between the leading edge and limb is clear.
    west = _smooth(a,204.,232.)
    strata = field(1.47,2.68) + .39*field(.58,1.65) + .18*heads
    y = q+.59*lanes+.72*strata+.14*fray
    floor = -6.7+1.47*drift+1.35*along(6.4)-4.7*west
    low = 1.-_smooth(y, floor, 7.7+1.37*drift+4.*axis)
    patch = _lobes(a,PATCHES)
    bounce = np.exp(-((y+2.*drift+2.)/7.2)**2)*np.clip(.49+.21*strata,.05,.9)
    # Return the masks precisely to their boundary conditions. EXTEND
    # can then carry the clear and obscured values away to infinity.
    support = _smooth(q,DUST_E[0]+.5,-18.)*_smooth(q,DUST_E[1]-.5,27.)
    low = _sheets(a,q,low)
    tongues += _feathers(a, q, lanes, fray)
    _outflow(a, q, lanes, fray, tongues, shine)
    _fallstreaks(a,q,lanes,fray,tongues,shine)
    _shafts(a,q,tongues)
    in_scatter = np.clip((patch+.27)*bounce+.73*shine*gates,0.,1.)
    return np.stack(((1.-np.exp(-tongues))*support,low,in_scatter*support),axis=2)


def _image(label, rgb, floating=True):
    """Pack shader measurements, no external dependency after build."""
    h, w = rgb.shape[:2]
    im = bpy.data.images.new('RIM_'+label, width=w, height=h,
                             alpha=False, float_buffer=floating, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((h, w, 4), dtype='f')
    rgba[..., :3] = rgb
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


class _Graph:
    """A shader group to keep the shared controls in their usual places."""
    def __init__(self):
        t = self.tree = bpy.data.node_groups.new('RIM_Tangent light', 'ShaderNodeTree')
        for name, kind in (('Shared','Color'), ('Direction','Vector'), ('Height','Float'),
                           ('Drift','Float'), ('Partial','Float'), ('Cover','Float'),
                           ('Dust','Color')):
            t.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocket'+kind)
        t.interface.new_socket(name='Light', in_out='OUTPUT', socket_type='NodeSocketColor')
        self.columns = {}
        self.start = t.nodes.new('NodeGroupInput')
        self.start.name = 'RIM_Exit atmosphere'
        self.start.location = (-250., 0.)
        self.io = self.start.outputs
        self.end = t.nodes.new('NodeGroupOutput')
        self.end.name = 'RIM_Radiance'

    def make(self, kind, label='', **props):
        n = self.tree.nodes.new('ShaderNode'+kind)
        for k, v in props.items():
            setattr(n, k, v)
        n.name = 'RIM_'+(label or n.name)
        n.label = label
        return n

    def bind(self, node, ins, out=0):
        col = 0
        for port, v in ins:
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, node.inputs[port])
                col = max(col, 1+int(v.node.location.x/250.))
            else:
                node.inputs[port].default_value = v
        node.location = (col*250., self.columns.get(col,0.))
        self.columns[col] = node.location.y - (510 if node.type in ('TEX_IMAGE','LIGHT_PATH','MAP_RANGE') else 286)
        return node.outputs[out] if node.outputs else None

    def op(self, name, *args, label=''):
        return self.bind(self.make('Math', label, operation=name), enumerate(args))

    def path(self, mode, a, b, label=''):
        socket = 3 if mode=='SCALE' else 1
        return self.bind(self.make('VectorMath',label,operation=mode),
                         [(0,a),(socket,b)], 'Value' if mode=='DOT_PRODUCT' else 'Vector')

    def blend(self, x, a, b, label=''):
        return self.bind(self.make('MixRGB',label), enumerate((x,a,b)))

    def ease(self, x, a, b, c=0., d=1., label=''):
        n = self.make('MapRange',label, interpolation_type='SMOOTHSTEP')
        return self.bind(n, enumerate((x, a, b, c, d)))

    def lookup(self, a, q, arange, qrange, image):
        def coord(x, bounds):
            l, h = bounds
            return self.op('MULTIPLY_ADD', x, 1./(h-l), -l/(h-l))
        uv = self.bind(self.make('CombineXYZ'), [(0,coord(a,arange)),(1,coord(q,qrange))])
        return self.bind(self.make('TexImage',image.name[4:],image=image,
                                   extension='EXTEND',interpolation='Linear'), [(0,uv)])

    def az(self, direction):
        sin = self.path('DOT_PRODUCT',direction,base.bearing(CENTRE+90.))
        cos = self.path('DOT_PRODUCT',direction,base.bearing(CENTRE))
        return self.op('MULTIPLY_ADD',self.op('ARCTAN2',sin,cos),180./math.pi,CENTRE,
                       label='True bearing')


def _sky(g, a, q, total, penumbra):
    """The advancing shadow moves the upper air, not the tangent. Move
    the blue end of the profile more at bearings astern."""
    mul = lambda x,y: g.op('MULTIPLY',x,y)
    partial = g.io['Partial']
    # The first glimmer in S1 then the longer rise through S2.
    opened = g.op('ADD',g.ease(partial,.002,.041,0.,.46),
                  g.ease(partial,.007,.143,0.,.54),label='Bars 61 to 63')
    west = g.ease(a,205.,232.,.04,1., label='Western shoulder')
    # The westernmost column sees the light first. Vary the rate
    # across the sky, leaving both end states and the tangent fixed.
    offset = g.ease(a,213.,232.,-.67,.46)
    travel = mul(opened,g.op('SUBTRACT',1.,opened))
    opened = g.op('MULTIPLY_ADD',travel,offset,opened,label='Clearing west to east')
    # Farther around to the west, daylight has already reached the
    # entire column. It no longer has a narrow advancing upper edge.
    front = mul(west,g.ease(a,237.,258.,1.,0.))
    slope = mul(g.ease(q,16.,45.), mul(opened, front))
    y = g.op('SUBTRACT',q, mul(slope, g.op('MULTIPLY_ADD',q,.334,-6.012)))
    a0 = g.lookup(a, y, AIR_A, AIR_E, total)
    a1 = g.lookup(a, y, AIR_A, AIR_E, penumbra)
    return g.blend(g.io['Cover'], a0, a1, 'Partial on the long path')


def _low_air(g, a, q, sky, dust):
    # The streaks travel right with parallax from aircraft translation.
    # Drift covers .046 radians in 614 frame intervals, equivalent to
    # an effective distance of ~315 km at the common ground speed.
    v = g.io['Direction']
    t = g.path('SCALE', base.bearing(base.HEADING), g.io['Drift'])
    az = g.az(g.path('ADD', v, t))
    masks = g.lookup(az, q, DUST_A, DUST_E, dust)
    split = g.make('SeparateXYZ','Distant lanes, shelf, scatter')
    g.bind(split, [(0,masks)])
    lanes, _, scatter = split.outputs[:]
    # The bottom of the atmosphere, 400–470 km away, slips more slowly.
    far = g.az(g.path('ADD',v,g.path('SCALE',t,HIGH_RANGE/LOW_DUST_RANGE)))
    low = g.lookup(far,q,DUST_A,DUST_E,dust)
    shelf = g.bind(g.make('SeparateXYZ','Distant dust'),[(0,low)],1)
    cloud = g.blend(shelf, sky, g.io['Dust'], 'Copper and dust')
    cloud = g.blend(lanes, cloud, g.io['Dust'], 'Broken light')
    # Upper edges catch light before the long rays below them. The
    # broad scattering below the ice keeps its original low value.
    lift = g.op('MULTIPLY',g.ease(q,13.,19.),g.ease(az,209.,219.))
    lift = g.op('MULTIPLY',lift,g.ease(g.io['Partial'],.006,.133,0.,1.))
    tint = g.blend(lift,(.053,.034,.024,1.),(.39,.265,.176,1.),'Light on ice')
    glow = g.path('SCALE', tint, scatter)
    cloud = g.path('ADD', cloud, glow)
    # The air continues past the dust and ice. The farther westward
    # sightline over the port fin still sees the clear upper air.
    reverse = g.op('MULTIPLY',g.ease(a,245.,257.),g.ease(a,306.,293.))
    reverse = g.op('MULTIPLY',reverse,g.ease(q,18.,42.))
    clear = g.blend(reverse,g.io['Shared'],sky,'Port quarter')
    factor = g.op('MULTIPLY',g.ease(az,DUST_A[0],196.),g.ease(az,DUST_A[1],258.))
    return g.blend(factor,clear,cloud,'Low air')


def _high_air(g):
    """An almost empty deep field during contact. The part of the sky
    facing the bright western air very gently recovers in the long lens."""
    away = -base.bearing(base.AXIS_AZ)
    direct = g.path('DOT_PRODUCT', g.io['Direction'], away)
    p = g.io['Partial']
    light = g.ease(direct, .155, .312, .11, .59)
    open_air = g.ease(p, .32, .548, 0., 1., 'High air returning')
    v = g.op('MULTIPLY_ADD',open_air,light,.845)
    high = g.path('SCALE', g.io['Shared'], v)
    pale = g.path('MULTIPLY', high, (1.53,1.03,.94))
    high = g.blend(g.ease(p, .211, .426),high,pale)
    # The long path obliquely away from the axis clears first. Through
    # the tracking lens this places the first blue low behind the tail.
    # Offset from the true solar ray. Independent of camera pan and roll.
    offset = g.op('SUBTRACT',direct,base.U.dot(away))
    opening = g.ease(p,.32,.53,-.006,.005)
    path = g.ease(g.op('ADD',offset,opening),-.014,.025,0.,1.,'Long paths first')
    # Let the short wavelengths return first. Keep the luminance
    # below the passing wing even at the end of the tracking shot.
    field = g.blend(path,(.77,.79,.84,1.),(1.18,.98,1.37,1.))
    after = g.path('MULTIPLY',high,field)
    # Desaturate gently in the broad forward-scattering direction,
    # over several solar radii. All the corona itself lives in Hsun.
    d = g.path('SUBTRACT',g.io['Direction'],base.U)
    angle2 = g.path('DOT_PRODUCT',d,d)
    forward = g.op('DIVIDE',1.,g.op('MULTIPLY_ADD',angle2,4600.,1.))
    wash = g.path('SCALE',(.0025,.0031,.0048),forward)
    after = g.path('ADD',after,wash)
    upper = g.op('MULTIPLY',g.ease(p,.32,.444),g.ease(g.io['Height'],.73,.94))
    high = g.blend(upper,high,after)
    return g.blend(g.ease(g.io['Height'],.29,.87), g.io['Shared'], high,
                   'Above the delta')


def _return(g, air):
    """Longer slant paths brighten before the zenith. Seen in S5 as a
    gradient across the glass, which reflects 12–37 degrees up. Leave
    the two telescopic fields high above this extra scatter."""
    height = g.io['Height']
    back = g.path('DOT_PRODUCT',g.io['Direction'],-base.bearing(base.HEADING))
    west = g.ease(back, .42, .90)
    open_air = g.ease(g.io['Partial'],.344,.765, label='Return aft')
    # Smooth path length factor through the upper air. The low edge
    # of this contribution is absorbed in the dust.
    tr = g.op('MULTIPLY',g.ease(height,.009,.195),g.ease(height,.84,.084))
    lift = g.op('MULTIPLY',tr,g.op('MULTIPLY',west,open_air))
    blue = g.path('MULTIPLY', air, (1.94,2.29,2.04))
    return g.blend(lift, air, blue, 'Slant path')


def _group(tree):
    total = _image('Totality',_air(tree,False))
    penumbra = _image('Western air',_air(tree,True))
    dust = _image('Long veils',_dust(), False)
    g = _Graph()
    a = g.az(g.io['Direction'])
    q = g.op('MULTIPLY',g.io['Height'],1000., label='Above sea tangent')
    sky = _sky(g,a,q,total,penumbra)
    air = _low_air(g,a,q,sky,dust)
    high = _high_air(g)
    reach = g.ease(a,239.,260.,0.,73.)
    upper = g.ease(g.op('SUBTRACT',q,reach),132.,211.)
    air = g.blend(upper,air,high,'Clear air')
    air = _return(g,air)
    lightpath = g.make('LightPath')
    camera = g.bind(lightpath, [], 'Is Camera Ray')
    # Give the adjoining scene its exact calibrated wing thread. Bring
    # the new structure into the reflection as the shoulder opens.
    match = g.ease(g.io['Partial'],.0001,.122, label='Wing match')
    use = g.op('MAXIMUM',match,camera)
    result = g.blend(use,g.io['Shared'],air,'Horizon and return')
    g.bind(g.end, [(0,result)])
    for n in g.tree.nodes:
        n.select = False
    return g.tree


def build():
    mat = bpy.data.materials[base.RIM_MAT]
    tree = mat.node_tree
    nodes = tree.nodes
    # Already built and H-keyed by base._common. Preserve those exact
    # sockets, time bases and all subsequent adjustments by the look.
    if not tree.animation_data or not tree.animation_data.action:
        for name, keys in [('Partial',base.PARTIAL_KEYS),('Gain',base.GAIN_KEYS),
                           ('Drift',base.DRIFT_KEYS)]:
            base.hkey(nodes[name].outputs[0],'default_value',keys)
    emission = next(n for n in nodes if n.type=='EMISSION')
    xyz = next(n for n in nodes if n.bl_idname=='ShaderNodeSeparateXYZ')
    direction = xyz.inputs[0].links[0].from_socket
    above_sea = next(l.to_node for l in xyz.outputs['Z'].links if l.to_node.operation=='ADD')
    group = _group(tree)
    c = bpy.data.collections.new('RIM')
    bpy.context.scene.collection.children.link(c)
    # Shared geometry stays in H_SHARED. Make the one splice only after
    # everything has built, so the shared material remains usable on error.
    output = next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
    slot = nodes.new('ShaderNodeGroup')
    slot.node_tree = group
    slot.name = slot.label = 'RIM_Tangent light'
    slot.width = 200
    slot.location = (emission.location.x, 115.)
    emission.location.x += 260
    output.location.x += 260
    for dest, source in (('Shared',emission.inputs[0].links[0].from_socket),
                         ('Direction',direction), ('Height',above_sea.outputs[0]),
                         ('Drift',nodes['Drift'].outputs[0]),
                         ('Partial',nodes['Partial'].outputs[0]),
                         ('Cover',nodes['Air'].inputs[0].links[0].from_socket),
                         ('Dust',nodes['Dust colour'].outputs[0])):
        tree.links.new(source,slot.inputs[dest])
    tree.links.new(slot.outputs[0],emission.inputs[0])
