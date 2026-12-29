"""H | Light through one pass, 12:07:30 UT.

Work on the two shared layers already under Hsun.totality. The mesh attributes
are linear radiance, before Bead^2, the three shared gates, H_FarVeil and the
show's contact gain. The farm uses the mesh attributes, material nodes and linear keys.

Adjustment guide
    PASS is a profile in arcseconds in the plane of the first opening.
    _opening measures the projected slit at full Bead. Both the point
    and the scattered light through the port use this same aperture.
    CORE_FLUX and SLIT_FLUX are independent calibrations of the point and
    nearby openings. The existing Hsun.contact gain multiplies both.
    _shoulder controls the long tail. _scatter controls its lateral spread.
    _port propagates one window surface under the two limiting apertures.
    _neighbours uses the original three staggered gates. COLOUR stores
    only the wavelength balance of the five delayed openings.
    SLOPES holds the difference between the initial slit and the open slit
    for each gate. WINGS holds the change at the first point and in its halo.
    _lens_cut switches only the optics on the cut to the 830 mm lens.
    _veil only affects the faint colour just inside the occulting edge.
"""
import math
import bpy
import bmesh
import numpy as np
import base

# The optical functions take apparent arcseconds (x out and y up the limb).
# Solar radius in these units on base.solar().
R = math.degrees(math.atan(base.SOLAR_R / base.SKY_D)) * 3600.
AZ = base.CONTACT_ANGLE
RADIAL = np.array((math.cos(AZ), math.sin(AZ)))
TANGENT = np.array((-math.sin(AZ), math.cos(AZ)))
WINGS = "VALLEY_Wings"
SLOPES = "VALLEY_Slopes"
COLOUR = "VALLEY_Spectrum"
RADIANCE = base.SUN + '.radiance'
VALLEYS = base.SUN + '.valleys'
CUTS = 15                  # cuts in each of five original boundary edges
EDGE_RADIUS = 480          # sample the illuminated lip this far either way
EDGE_BLUR_RADIUS = 24
OUTER_ROWS = 40            # keep the remainder of the shared grid for the core
CORE_STEPS = 33
SLIT_STEPS = 81           # odd, includes the centre of each opening
CORE_FLUX = 15200.
SLIT_FLUX = 505.
FIRST_FULL_H = next(h for h, v in base.BEAD_KEYS if v >= 1.)

# The colour insert borrows the station's long lens. Diffraction through a
# 100 mm objective puts the first minimum near 1.4" at 550 nm. Use seven
# bands in the visible for a polychromatic point-spread, baked on the mesh.
OBJECTIVE = .100
BANDS = (455,486,516,548,576,607,646)
PUPIL_SEED = 376
FFT_N = 384
DA = .22                   # arcseconds per Fourier sample
STRIAE = 66
BLADES = 9
POLISH_SEED = 1939
POLISH_COUNT = 96
TRACKING_SEED = 421
WINDOW_STEP = .8            # spacing of the secondary field in arcseconds
WINDOW_HALF = 78            # samples from centre to edge
TRACKING_PUPIL = .001*base.LENS['S4']/base.FSTOP['S4']
TRACKING = ('VALLEY_830_pin', 'VALLEY_830_wings', 'VALLEY_830_valleys', 'VALLEY_830_slopes',
            'VALLEY_830_spectrum')

# Tangent, normal from contact. The last values either side join the existing
# surface. A shelf, a steeper cut, then a broken point on the upper shoulder.
PASS = ((-5.07,.91),(-4.74,.83),(-4.48,.61),(-4.11,.72),
        (-3.89,1.08),(-3.52,1.11),(-3.23,1.64),(-2.82,1.97),
        (-2.39,1.93),(-2.12,1.51),(-1.89,1.29),(-1.53,1.31),
        (-1.28,.82),(-1.06,.37),(-.67,.14),(-.44,.056),(-.21,.014),
        (0.,0.),(.26,.038),(.56,.13),(.81,.36),(1.02,1.08),
        (1.38,1.18),(1.56,1.54),(1.69,2.17),(1.96,2.38),
        (2.56,2.31),(2.79,2.06),(3.19,1.84),(3.45,1.35),
        (3.67,1.22),(3.83,1.43),(4.08,1.31),(4.28,.86),(4.52,.72))
# shared.eclipse angles, gate channel, relative flux, widths on the two slopes.
# The three last points share a gate. Angles are in radians.
NEIGHBOURS = ((.098,0,1.,3.92,.94),(-.152,1,.86,1.30,3.05),
              (.187,2,.38,.76,1.61),(-.061,2,.77,4.69,1.09),(.055,2,.58,.86,2.56))
# Position along the lip, distance outside, width, relative intensity.
LEAKS = ((-5.62,.35,2.61,36.4),(4.31,.26,1.96,19.2),
         (10.84,.11,1.51,20.4),(-14.23,.46,1.82,12.44))


def _scale(moon, flash):
    """Account for the two planes' different distances from the pinhole."""
    return ((base.SKY_D - base.SOLAR_R * flash.location.z) /
            (base.SKY_D - base.SOLAR_R * moon.location.z))


def _points(mesh):
    pos = np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',pos.ravel())
    return pos.astype(float)


def _write(mesh, name, array):
    attr = mesh.attributes.get(name)
    if attr is None:
        attr = mesh.attributes.new(name,'FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.asarray(array,dtype=np.float32).ravel())


def _lip(moon, flash):
    """Refine the five edges bracketing the contact ray."""
    bm = bmesh.new()
    bm.from_mesh(moon.data)
    # Project the outer ring onto the plane of the Bead. The Moon is offset
    # from the Sun, and 2.74 m behind the point-spread layer at 100 km.
    scale = _scale(moon, flash)
    def at(v):
        p = (np.array(v.co[:2]) + base.MOON) * scale
        return p @ TANGENT * R, (p @ RADIAL - 1)*R
    # Boundary search keeps this independent of shared ring counts.
    at_rim = [v for v in bm.verts if v.is_boundary]
    near = [v for v in at_rim if -5.5<at(v)[0]<5.0 and abs(at(v)[1])<4.]
    near.sort(key=lambda v:at(v)[0])
    edges = [bm.edges.get((i,j)) for i,j in zip(near,near[1:])]
    assert len(near) >= 4 and all(edges), "Cannot locate shared lunar boundary"
    start, end = at(near[0]), at(near[-1])
    # Keep a higher shelf at the far end of the right shoulder.
    end = (end[0],max(.37,end[1]))
    section = [start] + [p for p in PASS if start[0]<p[0]<end[0]] + [end]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=CUTS)
    profile = np.array(section).T
    for v in bm.verts:
        if not v.is_boundary: continue
        y, x = at(v)
        if start[0]<y<=end[0]+.0001 and abs(x)<4.:
            if abs(y)<.04:
                v.co.x -= y*TANGENT[0]/(R*scale)
                v.co.y -= y*TANGENT[1]/(R*scale)
                y = 0.
            h = np.interp(y,*profile)
            v.co.x += (h-x)*RADIAL[0]/(R*scale)
            v.co.y += (h-x)*RADIAL[1]/(R*scale)
    # Leave no long concave polygon on the silhouette.
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
    _veil(bm, moon)
    bm.normal_update()
    return bm


def _edge_samples(bm, moon):
    """Estimate the light just outside the mountains on the shared sky.
    Read Hsun.corona directly if it has the shared point attribute.
    These numbers are used once to tint the inward scatter on Hsun.moon.
    """
    from mathutils import Vector, geometry
    from mathutils.bvhtree import BVHTree
    corona = bpy.data.objects.get(base.SUN+'.corona')
    if corona is None or corona.type!='MESH' or corona.parent!=base.solar():
        return
    mesh = corona.data
    att = mesh.attributes.get(RADIANCE)
    if att is None or att.data_type!='FLOAT_VECTOR' or att.domain!='POINT':
        return
    # Work in Sun coordinates throughout. Filter before building a small BVH.
    p = _points(mesh)
    mx = np.array(corona.matrix_basis)
    p = p @ mx[:3,:3].T + mx[:3,3]
    p[:,:2] /= 1.-(base.SOLAR_R/base.SKY_D)*p[:,2,None]
    p[:,2] = 0.
    q = p[:,:2]
    in_arc = (q@RADIAL>.77)&((q*q).sum(1)<1.12**2)
    if not np.any(in_arc):
        return
    mesh.calc_loop_triangles()
    ids = np.empty((len(mesh.loop_triangles),3),'i')
    mesh.loop_triangles.foreach_get('vertices',ids.ravel())
    ids = ids[in_arc[ids].any(axis=1)]
    if not len(ids):
        return
    pp, inv = np.unique(ids.ravel(),return_inverse=True)
    tris = inv.reshape(-1,3)
    points = [Vector(pt) for pt in p[pp]]
    tree = BVHTree.FromPolygons(points,tris.tolist(),all_triangles=True)
    colors = np.empty(p.shape,'f')
    att.data.foreach_get('vector',colors.ravel())
    spectral = [Vector(c) for c in colors[pp]]
    def at(pt):
        loc,_,index,_ = tree.find_nearest(Vector((*pt,0.)),.003)
        if index is None:
            return None
        i,j,k = tris[index]
        return geometry.barycentric_transform(loc,points[i],points[j],points[k],
                                               spectral[i],spectral[j],spectral[k])
    # Convolve in a very narrow strip near the edge. Use a regular angular
    # grid to avoid weighting the densely tessellated notch more heavily.
    rim = np.array([v.co[:2] for v in bm.verts if v.is_boundary])
    samples = np.arange(-EDGE_RADIUS, EDGE_RADIUS+1)/R
    radii = rim@RADIAL
    heights = rim@TANGENT
    front = radii>.86
    order = np.argsort(heights[front])
    x = np.interp(samples,heights[front][order],radii[front][order])
    rim = x[:,None]*RADIAL + samples[:,None]*TANGENT
    scale = 1.-(base.SOLAR_R/base.SKY_D)*moon.location.z
    sky = []
    for pt in rim:
        row = [at((base.MOON+pt)/scale+d/R*pt/base.MOON_R) for d in (.9,4.,11.,22.)]
        if any(c is None for c in row):
            return
        sky.append(row)
    # The linear continuum is modulated again in the actual field, in
    # particular under the spicules. Read the irradiance on each slope,
    # *before* the integrator adds the chromaticity on the inside of the
    # contact. A proxy corona has no density map.
    sky = np.asarray(sky)*base.CORONA_GAIN
    import sys
    fields = sys.modules.get('region_corona')
    image = bpy.data.images.get('CORONA_Density')
    params = ('NA','NR','GUARD','INNER_H','OUTER_H','SCALE_H')
    if (image and image.has_data and image.channels==4 and
            all(hasattr(fields,key) for key in params) and
            tuple(image.size)==(fields.NA+2*fields.GUARD,fields.NR)):
        data = np.empty((fields.NR,image.size[0],4),'f')
        image.pixels.foreach_get(data.ravel())
        offset = np.array((.9,4.,11.,22.))[None,:,None]/R
        field = (rim[:,None,:]+base.MOON)/scale+offset*rim[:,None,:]/base.MOON_R
        theta = np.arctan2(field[:,:,1],field[:,:,0])-corona.rotation_euler.z
        height = np.hypot(field[:,:,1],field[:,:,0])-1.
        lo,hi = np.log1p(np.array((fields.INNER_H,fields.OUTER_H))/fields.SCALE_H)
        u = fields.GUARD+fields.NA*(theta/(2*math.pi)%1)
        v = np.clip((fields.NR-1)*(np.log1p(height/fields.SCALE_H)-lo)/(hi-lo),0,fields.NR-1.001)
        i,j = u.astype(int),v.astype(int)
        q,w = (u-i)[...,None], (v-j)[...,None]
        ratio = ((1.-w)*((1.-q)*data[j,i,:3]+q*data[j,i+1,:3])+
                  w*((1.-q)*data[j+1,i,:3]+q*data[j+1,i+1,:3]))
        # Keep a contribution from the nearby continuum even at an opaque
        # ribbon of H-alpha. Its colour is matched in finish.match_limb_scatter.
        sky *= .15+.85*np.maximum(.04,ratio[:,:,:1])
    sky = np.clip(sky,0.,7.)
    if not np.isfinite(sky).all():
        return None
    inner = .78*sky[:,0]+.22*sky[:,1]
    outer = .34*sky[:,1]+.43*sky[:,2]+.23*sky[:,3]
    def blur(a,width):
        offsets = np.arange(-EDGE_BLUR_RADIUS, EDGE_BLUR_RADIUS+1)
        g = np.exp(-.5*(offsets/width)**2)
        return np.stack([np.convolve(v,g/g.sum(),'same') for v in a.T],axis=1)
    return blur(inner,1.08),blur(outer,5.6),x


def _veil(bm, moon):
    """Keep a very short, softly coloured return inside the dark edge."""
    sample = _edge_samples(bm, moon)
    layer = bm.verts.layers.float_vector[RADIANCE]
    for v in bm.verts:
        if v.co.length < 1.047: continue
        x,y = v.co.xy
        h = x*RADIAL[0]+y*RADIAL[1]
        if h<.93: continue
        u = x*TANGENT[0]+y*TANGENT[1]
        w = math.exp(-(u/.314)**4)
        w *= min(1.,max(0.,(v.co.length-1.048)/.028))
        if w<1e-4 or abs(u)*R > EDGE_RADIUS-3: continue
        old = np.array(v[layer])
        if sample is None:
            tint = old*[1.17,.49,.45]
        else:
            near,far,edge = sample
            t = u*R+EDGE_RADIUS
            k = int(t)
            def value(line):
                return line[k]+(t-k)*(line[k+1]-line[k])
            d = 0. if v.is_boundary else max(0.,(value(edge)-h)*R)
            # The rose illuminates the opening between two dark slopes.
            # Reduce the broad fill under the shoulders, where it otherwise
            # washes out the three pixels of relief at the long lens.
            # Half-widths of the edge response on the 100 mm aperture.
            # At a crest only a thin part of the red forest is exposed,
            # leaving the last few pixels of the pass dark against it.
            local = math.exp(-((u*R)/5.1)**2)
            tint = (old*[.132,.105,.114] + (.235-.155*local)*value(near)*math.exp(-d/.72)
                    + .018*value(far)*math.exp(-d/3.9))
            # Ease back to the inherited edge outside the contact area.
            coverage = math.exp(-(u*R/320.)**4)
            native = (old*[.38,.27,.23] + .33*value(near)*math.exp(-d/.94)
                      + .029*value(far)*math.exp(-d/5.7))
            tint = native + coverage*(tint-native)
        v[layer] = old+w*(tint-old)


def _retreat(moon):
    """Translate the silhouette rigidly. Exactly MOON at H281."""
    def pos(h):
        p = base.MOON - RADIAL*((h-base.C3)*base.RADIAL_ARCSEC_S/(R*base.FPS))
        return (*p,moon.location.z)
    action = base.hkey(moon,'location',[(h,pos(h)) for h in (0,base.C3,840)])
    action.name = 'VALLEY_Lunar motion'


def _sampling(mesh):
    """Redistribute the original polar samples. Same layer, faces, outer edge and
    object transform. Put columns on the *curved* line through all five pores.
    Allocate extra samples near the pin and at each delayed opening.
    """
    pos = _points(mesh)
    rho = np.linalg.norm(pos[1:,:2],axis=1)
    cols = int(np.count_nonzero(rho < 1.001*rho.min()))
    rings = len(rho)//cols
    grid = np.linspace(0.,.235,6001)
    cost = 1. + 7*np.exp(-grid/.006)
    for a,*_ in NEIGHBOURS:
        cost += 3.*np.exp(-((grid-2*math.sin(abs(a)/2))/.0045)**2)
    mass = np.cumsum(cost)
    fine = np.interp(np.linspace(0,mass[-1],rings-OUTER_ROWS+1)[1:],mass,grid)
    r = np.r_[fine,np.geomspace(.241,3.,OUTER_ROWS)][:,None]
    a = np.arange(cols)[None,:]*(2*math.pi/cols)
    # Past the last pore, the rays need radial columns. Unwind the fold
    # well out in the smooth skirt. Turning it back quickly at .24 leaves
    # little triangular steps along the brighter rays of the short lens.
    fold = np.clip((r-.014)/.056,0,1)*np.clip((2.-r)/1.2,0,1)
    angle = a + fold*(.402*np.sin(2*a) + np.arcsin(np.minimum(.5*r,.105))*np.sin(a))
    pos[1:,0] = (r*np.cos(angle)).ravel()
    pos[1:,1] = (r*np.sin(angle)).ravel()
    return pos


def _diffraction(tracking):
    """Broadband point. Weak astigmatism and the port's thermal striae.
    A single fixed wavefront for the entire shot, averaged over seeing.
    """
    N = FFT_N
    a = np.arange(N)-N/2
    pupil_diameter = TRACKING_PUPIL if tracking else OBJECTIVE
    scale = N*math.radians(DA/3600.)*pupil_diameter/1e-9
    image = np.zeros((N,N,3))
    rng = np.random.default_rng(PUPIL_SEED)
    # Mostly transverse index gradients, plus a few finer oblique ones.
    f = rng.uniform(2.,17.,STRIAE)
    ang = rng.normal(1.23,.31,STRIAE)
    phase = rng.uniform(0.,2*np.pi,STRIAE)
    path = rng.uniform(3.,12.,STRIAE)*(7/(f+3))**.35
    cx,cy = rng.uniform(-.95,.95,(2,STRIAE))
    envelope = rng.uniform(.28,.75,STRIAE)
    striae = tuple(zip(f,ang,phase,path,cx,cy,envelope)) if not tracking else ()
    for nm in BANDS:
        diameter = scale/nm
        margin = int(diameter/2)+2
        ij = slice(N//2-margin,N//2+margin+1)
        u,v = np.meshgrid(a[ij]*(2./diameter),a[ij]*(2./diameter))
        d2 = u*u+v*v
        # Softly rounded nine leaves and small errors in optical path, nm.
        clocking = .241 if tracking else .023
        blade = (np.arctan2(v,u)+clocking)%(2.*np.pi/BLADES) - np.pi/BLADES
        stop = .40+.60*math.cos(np.pi/BLADES)/np.cos(blade)
        pupil = np.clip(.5+.5*diameter*(stop-np.sqrt(d2)),0.,1.)
        wave = (49*(u*u-v*v)+51*u*v + 77*(3*d2-2.)*(.68*u-.57*v)
                + (.51*(nm-550.)-14.)*(2*d2-1.) + 24*(6*d2*(d2-1.)+1.))
        # The exterior tracking camera doesn't look through the hot port.
        if tracking:
            wave *= .63
        for k,t,p,b,tx,ty,w in striae:
            grating = k*(u*math.cos(t)+v*math.sin(t))
            env = np.exp(-((u-tx)**2+(v-ty)**2)/w**2)
            wave += b*np.sin(np.pi*(grating+.77*u*v)+p)*env
        field = np.zeros((N,N),complex)
        field[ij,ij] = pupil*np.exp((2j*np.pi/nm)*wave)
        power = np.abs(np.fft.fft2(field))**2
        sensor = np.exp(-.5*((nm-np.array((606.,544.,469.)))/42.)**2)
        image += (power/power.sum())[:,:,None]*sensor
    freq = np.fft.fftfreq(N,DA)*2.*math.pi
    seeing = np.exp(-.5*((freq[:,None]*.47)**2+(freq[None,:]*.36)**2))
    blurred = np.fft.ifft2(np.fft.fft2(image,axes=(0,1))*seeing[:,:,None],axes=(0,1))
    light = np.fft.fftshift(blurred.real,axes=(0,1))
    return light/light.sum(axis=(0,1))/DA**2


def _lookup(image,x,y,step=DA):
    """Bilinear sample at source offsets, x normal to the limb."""
    n = len(image)
    i = np.clip(x/step + n//2,0,n-1.00001)
    j = np.clip(y/step + n//2,0,n-1.00001)
    u,v = i.astype(int),j.astype(int)
    p,q = (i-u)[:,None],(j-v)[:,None]
    return ((1.-q)*(image[v,u]*(1.-p)+image[v,u+1]*p) +
            q*(image[v+1,u]*(1.-p)+image[v+1,u+1]*p))


def _opening(profile):
    """Angular opening integrated across the pass. Start unresolved.
    At full Bead the floor is still less than an arcsecond below tangency.
    """
    t = np.linspace(-1.5,1.5,CORE_STEPS)
    h = (FIRST_FULL_H-base.C3)*base.RADIAL_ARCSEC_S/base.FPS
    # profile includes the curvature of the returning photosphere.
    opening = np.maximum(0.,h-np.interp(t/R,*profile))
    total = opening.sum()
    assert total>0., 'Slit still closed at full Bead'
    # Each illuminated slice lies between the mountains and the circular
    # photosphere. Include the sag of the latter in its centroid.
    active = opening>0.
    width,offset = opening[active],t[active]
    return -.5*(width+offset*offset/R),offset,width,width/total


def _core(x,y,aperture,psf):
    """Convolve the unresolved image with the same pass at full Bead."""
    window = np.hypot(x,y)
    m = window<39.
    a,b = x[m],y[m]
    first = _lookup(psf,a,b)
    late = np.zeros_like(first)
    for centroid,offset,_,weight in zip(*aperture):
        late += _lookup(psf,a-centroid,b-offset)*weight
    tint = np.array((1.,.976,.902))*CORE_FLUX
    fade = np.clip((39.-window[m])/10.,0.,1.)[:,None]*tint
    rgb = np.zeros((len(x),3))
    diff = np.zeros_like(rgb)
    rgb[m] = fade*first
    diff[m] = fade*(late-first)
    return rgb,diff


def _shoulder(x,y,r):
    """One continuous lens veil. Keep the shared falloff by the time we
    reach the centre of the Moon. H_FarVeil will then act on this tail."""
    u = r/R
    taper = np.maximum(0.,1.-u/3.)
    far = (.0057/(u+.012)**2.38+.021/(u+.085)**1.72)*taper**2
    bloom = .088*np.exp(-u/.39)*taper
    # A long low neutral tail, with only a short warm fringe at the pin.
    # Retain the distant skirt of the shared response at the lunar centre.
    fade = np.clip((u-.73)/.41,0.,1.)[:,None]
    fade = fade*fade*(3.-2.*fade)
    outer = far[:,None]*[1.,.93,.91] + bloom[:,None]*[.87,.45,.395]
    inner = (.031*far[:,None]*[.90,.958,1.]+.085*bloom[:,None]*[1.1,1.,1.] +
             .0086*taper[:,None]**1.32*[.84,.979,1.12])
    # A thin warm fringe. Halation from the pin must have a continuous
    # tail, or the colour change reads as the edge of a second disc.
    red = (1.+((x+3.1-.28*y)/14.)**2+((y+4.)/21.)**2)**-1.73
    return (1.-fade)*inner+fade*outer+red[:,None]*[6.87,1.41,.71]


def _fan(x,y,r,tracking):
    """Uneven scatter through the pupil, fading into the outer veil."""
    # Wrapped distribution of angular streaks. Only the inner few dozen
    # pixels receive the stronger amber scatter.
    a = np.arctan2(y,x)
    spread = np.exp(-r/68.)/(1.+(r/23.)**2)
    u = x+.295*y
    v = y-.295*x
    lo = np.exp(-((u-2.1)/(2.3+.081*np.abs(v)))**2-np.abs(v)/27.)
    hi = np.exp(-((u+.06*v)/(5.2+.23*np.abs(v)))**2-np.abs(v)/50.)
    # Backlit striae in the port. A scratch produces light in a narrow
    # ribbon perpendicular to the scratch. Superpose families of different
    # widths. Shorter wavelengths concentrate nearer the centre, longer
    # wavelengths carry on past them. Use one path per family on the lens.
    rng = np.random.default_rng(TRACKING_SEED if tracking else POLISH_SEED)
    n = POLISH_COUNT
    theta = np.r_[rng.normal(1.74,.185,n//2),rng.normal(-.155,.53,n-n//2)]
    widths = rng.uniform(.012,.072,n)
    strengths = rng.lognormal(0.,.99,n)
    lengths = rng.uniform(33.,132.,n)
    asym = rng.normal(0.,.32,n).clip(-.54,.54)
    decentre = rng.uniform(-1.2,1.2,n)
    # Scatter at the broadest/least coherent scales is in _shoulder.
    # Once out in the long tail leave no residual straight streak.
    m = r<340.
    px,py,rho = x[m],y[m],r[m]
    smear = np.zeros((len(r),3))
    partial = np.zeros((len(rho),3))
    for i in range(n):
        t = theta[i]
        c = math.cos(t)*px+math.sin(t)*py
        d = math.cos(t)*py-math.sin(t)*px-decentre[i]
        w = 1.03 + widths[i]*rho
        factor = strengths[i]*(1.+asym[i]*c/(14.+rho))*np.exp(-rho/lengths[i])
        power = factor/(1.+(d/w)**2)**1.58
        # Blend the first diffraction minimum over each colour band. The
        # droop from fine to coarse angular resolution is continuous.
        span = lengths[i]*(.61+.17*math.sin(3*t))
        lobe = (c/span)**2
        for j,wavelength in enumerate((1.14,1.,.884)):
            partial[:,j] += power*(.4+.6/(1.+(lobe/wavelength**2)**2))
    partial *= (np.clip((340.-rho)/140.,0,1)**2/(1.+(rho/23.)**2))[:,None]
    smear[m] = partial
    # A glancing pair through the skirt, slightly different axes and lengths.
    streak = np.exp(-((u-.057*v)/(1.4+.037*r))**2 - r/24.)
    streak *= 1.+.64*v/(14.+r)
    skim = np.exp(-((u+.13*v)/(1.82+.087*r))**2 - r/19.)
    skim *= 1.-.62*v/(19.+r)
    diffuse = 1.+(.46*np.sin(2*a+.91)+.26*np.cos(4*a+.43))*r/(r+12.)
    return ((diffuse*spread)[:,None]*[.48,.49,.52] +
            smear*[.37,.394,.483] + lo[:,None]*[4.1,3.55,2.93] +
            hi[:,None]*[1.48,1.43,1.41] + streak[:,None]*[5.3,4.,2.9] +
            skim[:,None]*[3.4,2.6,2.32])


def _port(x,y,r,aperture):
    """Broad-angle scatter from the finish of the window, in the weak
    phase limit. Anisotropic polishing leaves spatial frequencies in bands.
    Propagate one such surface through the projected objective. Incoherent
    integration across the visible spectrum pulls the speckle into fine
    radial structure. This lives on the existing layer and has no clock.
    """
    # The 100 mm beam spans 398 samples. At 550 nm the angular field
    # is 451 arcseconds. Reserve the outermost part as a guard band.
    n, beam = 640,398.
    step = math.degrees(550e-9/OBJECTIVE)*3600.*beam/n
    f = np.fft.fftfreq(n)*n*step
    fx,fy = f[None,:],f[:,None]
    freq = np.hypot(fx,fy)
    # Direction normal to a run of marks, width of the core, angular
    # spread, correlation length expressed as its reciprocal, power.
    # The pitch lap changes direction over the footprint of the beam.
    # Distribute the power across overlapping strokes. A single perfectly
    # straight mark in each family gave three hard spikes at the same time.
    strokes = np.random.default_rng(POLISH_SEED+1)
    spectrum = .32/(1.+(freq/24.)**2)**1.49
    envelope = 1./(1.+(freq/20.)**2)
    for angle,spread,length,power in ((-.39,.114,72.,4.1),
                                      (.691,.21,54.,2.8),
                                      (1.827,.161,88.,6.2),
                                      (2.354,.24,46.,1.9)):
        for j in range(8):
            a = strokes.normal(angle,spread)
            width = strokes.uniform(.92,2.7)
            slope = strokes.uniform(.014,.088)
            limit = length*strokes.uniform(.64,1.2)
            d = math.cos(a)*fy-math.sin(a)*fx
            k = power*strokes.uniform(.45,1.55)/8
            spectrum += k*envelope*np.exp(-(d/(width+slope*freq))**2-(freq/limit)**1.85)
    rng = np.random.default_rng(POLISH_SEED)
    fft,ifft = np.fft.fft2,np.fft.ifft2
    white = rng.standard_normal((n,n))
    surface = ifft(fft(white)*np.sqrt(spectrum)).real
    a = (np.arange(n)-n*.5)*(2./beam)
    u,v = a[None,:],a[:,None]
    d2 = u*u+v*v
    stop = np.clip(.5+.5*beam*(1.-np.sqrt(d2)),0.,1.)
    # Carry the low-order wave error at the reference wavelength.
    path = 49*(u*u-v*v)+51*u*v+77*(3*d2-2)*(.68*u-.57*v)
    wave = stop*surface*np.exp((2j*math.pi/550.)*path)
    power = np.abs(fft(wave))**2/(stop*stop).sum()
    # Average the finite opening and sub-resolution shear at the port.
    f = np.fft.fftfreq(n,step)*(2.*math.pi)
    blur = np.exp(-.5*((.84*f[:,None])**2+(.76*f[None,:])**2))
    # Each illuminated slice has a rectangular radial section. Fourier
    # transform the strip and accumulate its contribution, weighted by
    # area. As the opening grows, the light from different parts of the
    # photosphere overlays and softens the pattern from the window.
    cx,cy,width,weight = aperture
    normal = np.exp(-1j*cx[:,None]*f)*np.sinc(width[:,None]*f/(2*math.pi))
    tangent = np.exp(-1j*f[:,None]*cy)*weight
    slit = tangent @ normal
    point = fft(power)*blur
    pair = np.stack((ifft(point).real,ifft(point*slit).real),axis=-1)
    power = np.maximum(0.,np.fft.fftshift(pair,axes=(0,1)))
    # At each wavelength read the same surface on a scaled Fourier grid.
    # The frequency dependence of phase and solid angle each contributes
    # an inverse square. Calibrate integrated flux for the three emulsions.
    m = r<172.
    glow = np.zeros((len(x),2,3))
    px,py,dist = x[m],y[m],r[m]
    rgb = np.zeros((len(px),2,3))
    total = np.zeros(3)
    for nm in np.linspace(435.,675.,27):
        scale = 550./nm
        bands = np.exp(-.5*((nm-np.array((604.,542.,475.)))/40.)**2)
        u,v = px*(scale/step)+n/2,py*(scale/step)+n/2
        i,j = u.astype(int),v.astype(int)
        tx,ty = (u-i)[:,None],(v-j)[:,None]
        w = ((1.-ty)*(power[j,i]*(1.-tx)+power[j,i+1]*tx)+
                   ty*(power[j+1,i]*(1.-tx)+power[j+1,i+1]*tx))
        rgb += w[:,:,None]*(bands*scale**4)
        total += bands*scale**2
    fade = np.clip((172.-dist)/80.,0.,1.)
    fade *= fade*(3.-2.*fade)
    # Overlap of the three colour records softens the colour separation
    # of an individual speckle without softening the angular detail.
    rgb /= total
    white_light = rgb @ np.array((.26,.61,.13))
    glow[m] = (.55*rgb+.45*white_light[:,:,None])*fade[:,None,None]*[1.16,1.,.91]
    return glow[:,0],glow[:,1]


def _glass(x,y):
    """Directional scatter within a few dozen pixels of the point.
    No change of pupil or colour in time. The light reaching it grows.
    """
    u = x-.078*y
    v = y+.078*x
    glow = (27./(1.+(u/3.1)**2+(v/5.6)**2)**1.23+
            4.8/(1.+(x/10.)**2+(y/14.)**2)**1.48)
    # At first contact the brightest scatter is short and rakes the lip.
    # A sharp shoulder on one side of the slot, a longer leak on the other.
    along = 225*np.exp(-((u-.12)/(.79+.046*np.abs(v)))**2-
                       np.abs(v)/np.where(v>0.,3.8,1.65))
    above = np.exp(-.5*((x+3.6)/9.8)**2-.5*((y-6.8)/15.1)**2)
    below = np.exp(-.5*((x-1.5)/13.5)**2-.5*((y+8.4)/12.3)**2)
    return (along[:,None]*[1.,.939,.86]+glow[:,None]*[.188,.122,.086] +
            above[:,None]*[1.72,.52,.34]+below[:,None]*[1.73,.51,.34])


def _scatter(x,y):
    """Two unequal lobes and the longer, pale wing across the edge."""
    t = y-.24*x
    q = x+.24*y
    near = 34.*(1.+(q/7.1)**2+(t/np.where(t>0,14.,10.))**2)**-1.65
    line = 26*np.exp(-(q/(2.16+.11*np.abs(t)))**2-np.abs(t)/14.)
    # Follow the curvature of the limb for the short streak within
    # the veil. Leave a break low on one side before the nearest pore.
    d = x + .035*y + .5*y*y/R
    edge = np.exp(-np.abs(y)/15.1-(y/35.)**4)
    edge *= np.exp(-(d/(1.67+.057*np.abs(y)))**2)
    edge *= 1.-.68*np.exp(-((y+24.)/4.2)**2)
    diffuse = 2.71*(1.+((x+.22*y)/18.)**2+(y/26.)**2)**-2.08
    glow = .136*(1.+(x/43.)**2+(y/55.)**2)**-1.94
    outer = .83*(1.+((x-6.)/26.)**2+((y-.13*x)/47.)**2)**-2.2
    rear = .152*(1.+((x+6.)/52.)**2+((y-2.)/53.)**2)**-2.06
    return (near[:,None]*[1.,.95,.89]+line[:,None]*[1.,.91,.74] +
            diffuse[:,None]*[1.,.9,.78]+glow[:,None]*[.87,.97,1.] +
            outer[:,None]*[1.,.51,.19]+rear[:,None]*[.66,.85,1.] +
            edge[:,None]*[64.,54.,45.])


def _leaks(x,y,profile):
    """Scatter from the adjacent breaks under the limiting ridges."""
    # Follow the terrain immediately outside the pass. Keep the light
    # grazing even the lower slopes instead of extending a chord into space.
    crest = np.interp(y/R,*profile)-.5*y*y/R
    hot = np.zeros_like(x)
    for off,outside,width,intensity in LEAKS:
        z = y-off
        skew = .26*math.sin(off)
        h = z/(width*(1.+skew*np.tanh(z)))
        local = x-crest-outside+skew*z
        hot += intensity*np.exp(-(local/1.06)**2-h*h)
    # The ridge below the bead interrupts the glancing spur.
    hot += 26.4*np.exp(-((x-crest-.19)/.86)**2-((y+19.9)/4.8)**2)*(
        1.-.98*np.exp(-((y+18.65)/1.87)**2))
    return hot[:,None]*[1.,.89,.73]


def _combine(tree, name):
    """Put the growing scatter upstream of the shared gates and strengths.
    Use the existing Bead factor so the edit cannot introduce a second cue.
    """
    n = tree.nodes
    link = tree.links.new
    bead = n['Bead'].outputs[0]
    original = next(node for node in n if node.type=='ATTRIBUTE' and node.attribute_name==RADIANCE)
    output = original.outputs['Vector']
    dest = output.links[0].to_socket
    attr = n.new('ShaderNodeAttribute')
    attr.name = name
    attr.attribute_name = name
    attr.label = 'Valley | aperture change'
    scale = n.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.name = 'VALLEY_Growth'
    scale.label = 'Valley | Bead × change'
    scale.location = (-71,287)
    link(attr.outputs['Vector'],scale.inputs[0])
    link(bead,scale.inputs['Scale'])
    add = n.new('ShaderNodeVectorMath')
    add.name = 'VALLEY_Spread'
    add.label = 'Valley | unresolved + spread'
    add.operation = 'ADD'
    add.location = (252,96)
    link(output,add.inputs[0])
    link(scale.outputs[0],add.inputs[1])
    link(add.outputs[0],dest)


def _contour(bm,moon,flash):
    """Height of the existing limb in the solar coordinate system at C3."""
    rim = np.array([v.co[:2] for v in bm.verts if v.is_boundary])
    p = (rim + base.MOON) * _scale(moon, flash)
    a = np.arctan2(p@TANGENT,p@RADIAL)
    order = np.argsort(a)
    return a[order],(np.linalg.norm(p[order],axis=1)-1.)*R


def _gate_distances(tree):
    """Retreat in arcseconds at the beginning and end of each shared gate."""
    gates = next(n for n in tree.nodes if n.type=='COMBXYZ')
    frame,bead = np.array(base.BEAD_KEYS[1:-1]).T
    def distance(socket):
        gate = socket.links[0].from_node
        levels = [gate.inputs[j].default_value for j in (1,2)]
        when = np.interp(levels,bead,frame)
        return (when-base.C3)*(base.RADIAL_ARCSEC_S/base.FPS)
    return [distance(i) for i in gates.inputs]


def _slit(psf,profile,x,y,angle,channel,lo,hi,retreat,late):
    """Integrate a newly lit and a fully exposed slit separately. Use the
    measured height of each ridge, including its displacement from the smooth
    solar limb. Small shelves within one mesh interval break up the leaks."""
    offsets = np.linspace(-10.,10.,SLIT_STEPS)
    widths = np.where(offsets<0.,lo,hi)
    height = np.interp(angle+offsets/R,*profile)
    delta = height[len(offsets)//2]-height
    slope = (offsets/widths)**2
    rim = .17*slope-.34*delta
    if channel==0:
        # A rounded scarp cuts across the first opening, leaving a
        # tongue of light as the neighbouring shoulder begins to clear.
        rim += .59*np.exp(-((offsets+3.58)/.82)**2)
        rim += .107*np.exp(-((offsets+1.46)/.56)**2)
    elif channel==1:
        rim += .28*np.exp(-((offsets-2.14)/1.13)**2)
    else:
        # Each of the last three slopes has a shallow scrape at
        # a different height. Keep the same rise of the solar limb.
        side = -1 if lo>hi else 1
        rim += .27*np.exp(-((offsets-side*max(lo,hi)*.76)/.84)**2)
    gap = .48 if late else .063
    slit = np.clip(gap-rim,0.,gap*1.7)*np.exp(-.21*slope)
    # Two half-lit shelves. The shorter one breaks through the shoulder
    # above the first bead. The other traces the long, shallow lower slope.
    # Pass both through the same pupil as their adjoining valley.
    if late and channel==0:
        slit += .048*np.exp(-((offsets-8.15)/.92)**2)
    if late and channel==1:
        slit += .014*np.exp(-((offsets+5.22)/2.84)**2)
    # Limb darkening is stronger in blue than in red. The first opening
    # samples the gentler part of the red profile, against the hydrogen.
    mu = np.sqrt(np.maximum(0.,slit)/R)
    limb = 1. + mu[:,None]*np.array([.82,1.49,2.6])
    area = (.71 if late else (.083 if channel==2 else .43))*(lo+hi)
    weight = area*slit/slit.sum()
    cx = height - retreat*math.cos(angle) + .5*slit - offsets**2/(2.*R)
    flux = np.zeros((len(x),3))
    radius = np.hypot(x,y)
    m = radius<23.
    a,b = x[m],y[m]
    local = np.zeros((len(a),3))
    for center,s,w,colour in zip(cx,offsets,weight,limb):
        if w>1e-4:
            local += _lookup(psf,a-center,b-s)*(w*colour)
    flux[m] = local*SLIT_FLUX*np.clip((23.-radius[m])/5.,0.,1.)[:,None]
    return flux


def _neighbours(x,y,profile,psf,distances,window):
    """Render all five slits through the same optics in three shared groups.
    Preserve the three scalar exposures. Also keep the light's local colour
    ratios across the aperture, where the diffraction maxima separate.
    """
    flux = np.zeros((len(x),3))
    change = np.zeros_like(flux)
    spectrum = np.zeros_like(flux)
    weights = np.array((.23,.68,.09))
    for theta,channel,gain,lo,hi in NEIGHBOURS:
        c,s = math.cos(theta),math.sin(theta)
        u,v = x+(1.-c)*R,y-s*R
        across,along = u*c+v*s,v*c-u*s
        d = np.hypot(across,along)
        width = np.where(along<0.,lo,hi)
        start,end = distances[channel]
        pin = _slit(psf,profile,across,along,theta,channel,lo,hi,start,False)
        open_pin = _slit(psf,profile,across,along,theta,channel,lo,hi,end,True)
        # The glancing leak wraps the local silhouette. A straight stripe
        # here would either climb onto the Moon or float above the rim.
        crest = np.interp(theta+along/R,*profile)-end*c-.5*along**2/R
        edge = np.exp(-((across-crest-.27)/.73)**2-(along/(width*2.57))**2)
        open_pin += (8.4 if channel==0 else 4.)*edge[:,None]*[1.28,.84,.61]
        # A short, warm return on the emulsion. Let a little of the
        # cooler fringe escape on the far side of the shoulder.
        k = .72 if channel==0 else (.49 if channel==1 else .34)
        fog = 4.4*np.exp(-d/36.)/(1.+(d/5.8)**2)
        fog += 3.1*np.exp(-((across-.24*along)/(3.7+.18*d))**2-d/(9.+width))
        glaze = np.exp(-((across+1.78-.22*along)/6.1)**2-((along+lo)/8.82)**2)
        wash = k*(fog[:,None]*[1.07,.91,.94]+glaze[:,None]*[3.7,.87,.42])
        if window is not None:
            # All the openings illuminate the same port in S3. The small
            # rays stay in lens coordinates even as the lunar normal turns.
            # Average across the aperture so that no two prints are alike.
            wash *= .53
            m = d<56.
            # Drop to zero with zero slope. Keep only the bright, short
            # roots of the striae at these much lower exposures.
            fade = np.clip((56.-d[m])/39.,0.,1.)
            falloff = (.78 if channel==0 else .58)*fade**2*(3.-2.*fade)
            falloff /= 1.+(d[m]/28.)**2
            intensity = .71*(lo+hi)*SLIT_FLUX/CORE_FLUX
            for t,weight in ((-.65*lo,.26),(0.,.53),(.65*hi,.21)):
                local = _lookup(window,u[m]+t*s,v[m]-t*c,WINDOW_STEP)
                wash[m] += local*(weight*intensity*falloff[:,None])
        elif channel==2:
            # At the wider angle the long axis of each small highlight
            # already covers the brilliant corona. Limit the tangential
            # skirt to preserve some dark shoulder between neighbouring holes.
            wash *= (.56+.32*np.exp(-((along/7.)**2)))[:,None]
        # The gate controls both size and brightness of the aperture.
        first = gain*(pin+.32*wash)
        last = gain*(open_pin+wash)
        flux[:,channel] += first @ weights
        change[:,channel] += (last-first) @ weights
        spectrum += .39*first+.61*last
    level = (spectrum@weights)[:,None]
    tint = np.clip((spectrum+.008)/(level+.008),.41,1.94)
    tint = (.27+.73*tint)*[1.,.926,.844]
    return flux,change,tint


def _expose_slopes(tree):
    """Interpolate each aperture with its own existing gate, ahead of the
    shared exposure dot product. No independent cues or additional keys."""
    n = tree.nodes
    link = tree.links.new
    attr = next(node for node in n if node.type=='ATTRIBUTE' and node.attribute_name==VALLEYS)
    dest = attr.outputs['Vector'].links[0].to_socket
    gates = next(node for node in n if node.type=='COMBXYZ')
    # Keep the gate vector and the two aperture attributes together.
    n['Bead'].location = (-525,-145)
    for socket in gates.inputs:
        socket.links[0].from_node.location.x = -515
    gates.location.x = -310
    delta = n.new('ShaderNodeAttribute')
    delta.name = delta.attribute_name = SLOPES
    delta.label = 'Valley | five slits'
    mix = n.new('ShaderNodeVectorMath')
    mix.operation = 'MULTIPLY'
    mix.name = 'VALLEY_Opening'
    # Keep the three shared gates and their dot product intact. The third
    # group opens onto a shelf. Only a narrow part clears at first, then
    # the exposed area increases rapidly once the slope flattens. Use
    # the third gate itself for the area change. No extra timing keys.
    shelf = n.new('ShaderNodeMath')
    shelf.name = 'VALLEY_Shelf'
    shelf.operation = 'POWER'
    shelf.location = (-278,-1160)
    shelf.inputs[1].default_value = 4.
    link(gates.inputs[2].links[0].from_socket,shelf.inputs[0])
    widths = n.new('ShaderNodeCombineXYZ')
    widths.name = 'VALLEY_Widths'
    widths.location = (-87,-1050)
    for k in (0,1):
        link(gates.inputs[k].links[0].from_socket,widths.inputs[k])
    link(shelf.outputs[0],widths.inputs[2])
    mix.location = (110,-920)
    link(delta.outputs['Vector'],mix.inputs[0])
    link(widths.outputs[0],mix.inputs[1])
    val = n.new('ShaderNodeVectorMath')
    val.operation = 'ADD'
    val.name = 'VALLEY_Apertures'
    val.location = (306,-800)
    link(attr.outputs['Vector'],val.inputs[0])
    link(mix.outputs[0],val.inputs[1])
    link(val.outputs[0],dest)
    # Keep the gate dot product and the existing SCALE node in place.
    # Replace only the latter's constant white by the measured ratios.
    tint = n.new('ShaderNodeAttribute')
    tint.name = tint.attribute_name = COLOUR
    tint.label = 'Valley | spectral smear'
    tint.location = (-1250,-1280)
    colour = dest.node.outputs['Value'].links[0].to_node
    link(tint.outputs['Vector'],colour.inputs[0])


def _lens_cut(tree):
    """Select one optical prescription per shot before the common Bead
    curve and gates. No blend through the cut, even on a subframe."""
    n, link = tree.nodes, tree.links.new
    switch = n.new('ShaderNodeValue')
    switch.name = 'VALLEY_Lens'
    switch.label = 'Valley | 0 port, 1 tracking'
    switch.location = (-1480,535)
    cut = base.START['S4']
    base.hkey(switch.outputs[0],'default_value',[(cut-1,0.), (cut-.5,1.)],'CONSTANT')
    for k,(name,other) in enumerate(zip((RADIANCE,WINGS,VALLEYS,SLOPES,COLOUR),TRACKING)):
        port = next(a for a in n if a.type=='ATTRIBUTE' and a.attribute_name==name)
        old = port.outputs['Vector']
        dest = old.links[0].to_socket
        alt = n.new('ShaderNodeAttribute')
        alt.name = alt.attribute_name = other
        row = (0,1,-2,-1,-3)[k]*410
        alt.location = (-1060,row)
        port.location = (-1250,row)
        mix = n.new('ShaderNodeMix')
        mix.name = 'VALLEY_Lens_' + str(k)
        mix.label = 'Valley | lens at cut'
        mix.data_type = 'VECTOR'
        mix.location = (-855,row)
        link(switch.outputs[0],mix.inputs[0])
        link(old,mix.inputs[4])
        link(alt.outputs['Vector'],mix.inputs[5])
        link(mix.outputs[1],dest)


def _response(x,y,r,profile,distances,tracking):
    """Project the same six openings through the two different pupils."""
    psf = _diffraction(tracking)
    aperture = _opening(profile)
    pin,delta = _core(x,y,aperture,psf)
    # At the smaller entrance pupil the scatter spreads through a wider
    # angle. The film stays warm next to the point in both lenses.
    window = None
    if tracking:
        a = -.33
        u = .76*(x*math.cos(a)-y*math.sin(a))
        v = .76*(x*math.sin(a)+y*math.cos(a))
        fan = .19*_fan(u,v,r*.76,True)
        glass = .47*_glass(.76*x,.98*y)
        # Keep the broad return across the limb but shorten the flare
        # along it. The tracking lens has no quartz port ahead of it.
        soft = .54*_scatter(.96*x,1.54*y)
    else:
        soft = _scatter(x,y)
        # Sample a small regular area of the same optical field for the
        # five fainter openings, in addition to the main polar mesh.
        grid = np.arange(-WINDOW_HALF,WINDOW_HALF+1)*WINDOW_STEP
        a,b = np.meshgrid(grid,grid)
        px,py = np.r_[x,a.ravel()],np.r_[y,b.ravel()]
        pr = np.hypot(px,py)
        rays = .46*_fan(px,py,pr,False)
        early,late = _port(px,py,pr,aperture)
        window = (rays[len(x):]+1.49*late[len(x):]).reshape(len(grid),len(grid),3)
        fan,early,late = rays[:len(x)],early[:len(x)],late[:len(x)]
        pin += .56*early
        delta += 1.49*late - .56*early
        glass = _glass(x,y)
    taper = np.clip(1.-r[:,None]/(3*R),0.,1.)
    veil = _shoulder(x,y,r)
    # The broad wash grows with the exposed area. Leave a sliver of
    # diffraction visible before the veil takes the contrast off the slopes.
    close = np.exp(-(r[:,None]/140.)**2)*veil
    leaks = _leaks(x,y,profile)
    rgb = pin + glass + veil - .97*close + .01*soft + .16*fan + .62*leaks
    growth = delta + (.97*close + .99*soft + .84*fan + .38*leaks)*taper
    flux,change,tint = _neighbours(x,y,profile,psf,distances,window)
    assert all(np.isfinite(a).all() and a.min() >= -1e-7 for a in
               (rgb, rgb+growth, flux, flux+change,tint))
    return rgb,growth,flux,change,tint


def build():
    # The package edits shared objects in place. Keep their names,
    # collection membership and transforms under base.solar().
    group = bpy.data.collections.new('VALLEY')
    bpy.context.scene.collection.children.link(group)
    moon = bpy.data.objects[base.SUN+'.moon']
    flash = bpy.data.objects[base.CONTACT_MAT]
    assert moon.parent == flash.parent == base.solar()
    # Do all calculations before committing to either of the shared meshes.
    bm = _lip(moon,flash)
    mesh = flash.data
    pos = _sampling(mesh)
    x,y = pos[:,:2].T*R
    r = np.hypot(x,y)
    tree = bpy.data.materials[base.CONTACT_MAT].node_tree
    profile = _contour(bm,moon,flash)
    distances = _gate_distances(tree)
    port = _response(x,y,r,profile,distances,False)
    tracking = _response(x,y,r,profile,distances,True)
    added = len(bm.faces) - len(moon.data.polygons)
    group["VALLEY_faces_added"] = added
    group["VALLEY_anchors"] = moon.name + " / " + flash.name

    mesh.vertices.foreach_set('co',pos.astype('f').ravel())
    for name,data in zip((RADIANCE,WINGS,VALLEYS,SLOPES,COLOUR)+TRACKING,port+tracking):
        _write(mesh,name,data)
    mesh.update()
    _combine(tree,WINGS)
    _expose_slopes(tree)
    _lens_cut(tree)
    bm.to_mesh(moon.data)
    bm.free()
    moon.data.update()
    _retreat(moon)
