"""Columbia E • the Moon behind the hatch glass.

The four dated bodies share the same measured maps. base.globe supplies the
orientation of each globe and registers each return with the camera cut.

RINGS and SECTORS distribute vertices around each tangent.
CHARTS sets the footprint and sample count for the two illuminated strips.
The surveyed lunar heights are used at full scale. Finer features are an
interpretation made from smaller-scale copies of *different* measured
profiles. No astronomical textures come from the reference photographs.
"""
import numpy as np
import bpy
from mathutils import Vector
import base
import shared

SEGMENTS = {'M88': 224, 'M13': 256, 'M45': 810, 'M98': 1380}
# At the farthest ranges one ground sample covers several times more
# screen space along the limb than it does towards the viewer.
TANGENT_GRID = {'M88': (672,40), 'M13': (768,46), 'M45': (1120,292)}
EARTHSHINE = {'M88': .070, 'M13': .062}
SEED = 19690719
SEED_OFFSETS = {'M88': 224, 'M13': 256, 'M45': 810, 'M98': 1380}
EARTHLIGHT_AXIS = (.65,-.13,1.)  # staged visibility of markings, lunar XYZ
GRAZING_TINT = (1.29,1.39,1.52)
PHASE_GAIN = {'M45': 1.49, 'M98': 1.}
ALBEDO_MAX = 1.65
SOLAR_SAMPLES = ((-.41,.135),(-.21,.23),(0.,.27),(.21,.23),(.41,.135))
# Wavelength in metres and relative height. At the coarser first return,
# the last resolved octave also carries the variance of the finer slopes.
ROUGH_BANDS = {
    'M45': ((3520.,.004),(1610.,.009),(805.,.021),(580.,.042)),
    'M98': ((3520.,.004),(1610.,.010),(805.,.017),(428.,.031),(272.,.035),(222.,.032))
}

# Relative sampling density as the sight line sweeps across the surface.
# Radius from the subobserver point, then bearing from the projected Sun
# (positive right), both in degrees. Include a guard for the camera zones.
RINGS = {
    'M88': [(0,1), (78,1), (82,12), (88,12), (91,.36), (180,.25)],
    'M13': [(0,1), (75,1), (80,12), (87,12), (90,.36), (180,.25)],
    'M45': [(0,.023), (42,.03), (46,1.25), (54,1.25), (64,.84), (70,.87), (73,.02), (180,.012)],
    'M98': [(0,.026), (12,.065), (15,1.45), (22,1.5), (28,.90), (38,.65), (42,.72), (45,.04), (180,.016)]
}
SECTORS = {
    'M88': [(-180,.23), (-85,.38), (-52,1), (52,1), (85,.38), (180,.23)],
    'M13': [(-180,.23), (-85,.38), (-52,1), (52,1), (85,.38), (180,.23)],
    'M45': [(-180,.023), (-68,.03), (-58,1), (34,1), (43,.03), (180,.023)],
    'M98': [(-180,.016), (-44,.032), (-39,1), (16,1), (23,.035), (180,.016)]
}


# Detail footprints, in spherical coordinates fixed to the Moon.
# beta across the arc and phi towards the Sun, degrees. The last two
# values are texel counts. Outside these charts the measured mesh continues.
CHARTS = {
    'M45': (-57., 42., 40., 74., 5120, 1792),
    'M98': (-25.5, 12.5, 10., 46., 5120, 4864)
}
DEG = np.pi / 180
GRID = shared.MOON_R * np.pi / 2048.


# The slope map resolves much smaller pits than the source DEM. Use a
# different small, measured depression for each one. Their *positions*
# and sizes below the native grid are reconstructed.
IMPACTS = {'M45': (2680, 3050., 8500.), 'M98': (7600, 1170., 6010.)}
PIT_RADIUS = 3.0  # samples in the source grid


def _height_map(surface):
    tex = next(n for n in surface.data.materials[0].node_tree.nodes
               if n.type == 'TEX_ENVIRONMENT' and n.image.name.endswith('.tif'))
    return tex.image


def _elevations(im):
    w,h = im.size
    raw = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(raw)
    return raw.reshape(h,w,-1)[:,:,0]*32767.5 - 10000.


def _cubic(t):
    # Interpolating cubic. Pass through all the original measurements.
    return (-.5*t*(1.-t)**2, 1.-t*t*(2.5-1.5*t),
            .5*t*(1.+t*(4.-3.*t)), -.5*t*t*(1.-t))


def _elevation(v, dem):
    h,w = dem.shape
    u = (.5 + np.arctan2(v[:,1], v[:,0])/(2*np.pi))*w - .5
    t = (.5 + np.arcsin(v[:,2].clip(-1,1))/np.pi)*h - .5
    i,j = np.floor(u).astype(np.int32), np.floor(t).astype(np.int32)
    xs = [(i+d)%w for d in (-1,0,1,2)]
    cu,ct = _cubic(u-i), _cubic(t-j)
    z = np.zeros(len(v))
    for dy,wy in enumerate(ct,-1):
        y = (j+dy).clip(0,h-1)
        z += wy * sum(wx*dem[y,x] for x,wx in zip(xs,cu))
    return z


def _integrate(density, count):
    angle = np.linspace(density[0][0], density[-1][0], 16385)
    weights = np.interp(angle, *zip(*density))
    s = np.cumsum(weights)
    return np.deg2rad(np.interp(np.linspace(s[0],s[-1],count+1),s,angle))


def _blur(a,n):
    """Separable binomial filter. Overlap strips by the kernel radius."""
    result = np.empty_like(a)
    rows = max(16,94000//a.shape[1])
    for i in range(0,len(a),rows):
        r = max(0,i-n)
        b = a[r:i+rows+n].copy()
        c = np.empty_like(b)
        for _ in range(n):
            c[0],c[-1] = b[0],b[-1]
            c[1:-1] = .5*b[1:-1] + .25*(b[2:] + b[:-2])
            b[:,0],b[:,-1] = c[:,0],c[:,-1]
            b[:,1:-1] = .5*c[:,1:-1] + .25*(c[:,2:] + c[:,:-2])
        result[i:i+rows] = b[i-r:i-r+rows]
    return result


def _resize(a,h,w):
    """Cubic interpolation, including both endpoints. Work in short strips
    to keep strides contiguous without duplicating the full output.
    """
    def rows(a, count):
        u = np.linspace(0,len(a)-1,count,dtype=np.float32)
        i = np.floor(u).astype(np.int32)
        weights = _cubic(u-i.astype(np.float32))
        indices = tuple((i+j).clip(0,len(a)-1) for j in (-1,0,1,2))
        dst = np.empty((count,a.shape[1]),np.float32)
        for j in range(0,count,96):
            seg = slice(j,j+96)
            buf = a[indices[0][seg]] * weights[0][seg,None]
            for t,ii in zip(weights[1:],indices[1:]):
                buf += a[ii[seg]] * t[seg,None]
            dst[seg] = buf
        return dst
    return rows(rows(a.T.copy(),w).T.copy(),h)


def _bandpass_relief(dem, h, w, step, start):
    """Extract the small-scale part of measured lunar relief.
    Preserve irregular bowls within bowls and the different degrees of
    burial. Discard the regional elevations and large structures.
    """
    y,x = start
    sample = dem[y:y+h,(np.arange(w)+x)%dem.shape[1]]
    return (sample-_blur(sample,8))*(step/GRID)


def _mineral_contrast(albedo, h, w, start):
    """Use the corresponding 8k colour samples at twice the DEM resolution.
    Retain the fine radial streaks and pale overturned soil, without
    importing the large-scale brightness of the sampled region.
    """
    y,x = start
    patch = np.take(albedo[2*y:2*(y+h)],(np.arange(2*w)+2*x)%albedo.shape[1],axis=1)
    old = _blur(patch,11)
    return np.clip((patch-old)/(.024+old),-.42,.74)


def _reflectance_map(surface):
    # The source is nearly monochromatic. Use green for luminance here,
    # preserving the full colour signal at its native scale in the shader.
    im = next(n.image for n in surface.data.materials[0].node_tree.nodes
              if n.type == 'TEX_ENVIRONMENT' and n.image.name.endswith('.jpg'))
    w,h = im.size
    samples = np.empty(len(im.pixels),np.float32)
    im.pixels.foreach_get(samples)
    return samples.reshape(h,w,-1)[:,:,1].copy()


def _catalogue(dem):
    """Find isolated small bowls. Judge prominence against the apron
    and reject open slopes. Work clear of the distorted poles.
    """
    h,w = dem.shape
    m = 385
    field = dem[m:-m]
    low = np.ones(field.shape,dtype=bool)
    for axis in (0,1):
        for i in (-1,1,2,-2):
            low &= field <= np.roll(field,i,axis)
    y,x = np.nonzero(low)
    y += m
    lat = (y-h*.5)*np.pi/h
    cos_lat = np.cos(lat)
    ref = dem[y,x]
    a = np.arange(12)*np.pi/6
    dx = np.rint(np.cos(a)*PIT_RADIUS/cos_lat[:,None]).astype(int)
    dy = np.rint(np.sin(a)*PIT_RADIUS).astype(int)
    rim = dem[y[:,None]+dy,(x[:,None]+dx)%w]-ref[:,None]
    apron = dem[y[:,None]+2*dy,(x[:,None]+2*dx)%w]
    depth = rim.mean(axis=1)
    promin = depth+ref-apron.mean(axis=1)
    accept = ((rim.std(axis=1) < .60*depth) & (rim.min(axis=1)>0) &
              (depth>GRID*PIT_RADIUS*.064) & (promin > -.255*depth))
    ids = np.random.default_rng(SEED+17).permutation(np.flatnonzero(accept))
    # Plane fit on the surrounding apron removes the regional tilt.
    tx = ((apron @ np.cos(a))/12)
    ty = ((apron @ np.sin(a))/12)
    library = np.column_stack((x,y,cos_lat,apron.mean(axis=1),tx,ty,depth))[ids]
    result = {}
    start = 0
    for k,(number,_,_) in IMPACTS.items():
        result[k] = library[start:start+number]
        start += number
    return result


def _impacts(key,field,dem,albedo,samples,dy,dx,rough):
    """Put the observed relief on a range of smaller scales. Vary the
    azimuth and depth, keeping each impact's asymmetric rim and ejecta.
    """
    h,w = field.shape
    rng = np.random.default_rng(SEED+SEED_OFFSETS[key]+2)
    n = len(samples)
    _,lo,hi = IMPACTS[key]
    power = 1.75
    diam = lo/(1.-rng.random(n)*(1.-(lo/hi)**power))**(1./power)
    xs = rng.uniform(.02*w,.98*w,n)
    ys = rng.uniform(.02*h,.98*h,n)
    yaw = rng.uniform(0.,np.pi*2,n)
    beta0,beta1 = CHARTS[key][:2]
    # The meridians converge as beta changes across the image columns.
    sp = dy*np.cos((beta0+xs/w*(beta1-beta0))*DEG)
    # Mostly softened impacts and a few conspicuously young ones.
    # Use the measured depth to the apron. Keep only a small fraction
    # deep and sharp, expose pale rock on those same walls. Avoid
    # piling a deep new bowl on top of an already steep depression.
    strength = rng.uniform(.78,1.23,n)
    youth = rng.uniform(.0,1.,n)**2.25
    depth = samples[:,6]/(GRID*PIT_RADIUS)
    wear = np.clip(strength*(.155+.22*youth)/depth,.60,2.55)
    dust = np.zeros_like(field)
    fresh = youth*(1.08-.21*rough[ys.astype(int),xs.astype(int)])
    for d0 in np.arange(lo,hi,lo*.5):
        ids = np.where((diam>=d0) & (diam<d0+lo*.5))[0]
        if not len(ids): continue
        radius = diam[ids,None,None]*.5
        scale = wear[ids,None,None]*radius/(GRID*PIT_RADIUS)
        size = int(radius.max()*2/min(dx,sp.min()))+1
        dr = np.arange(-size,size+1)
        ix = np.floor(xs[ids]).astype(int)[:,None,None]+dr[None,None,:]
        iy = np.floor(ys[ids]).astype(int)[:,None,None]+dr[None,:,None]
        ix,iy = ix.clip(0,w-1),iy.clip(0,h-1)
        u = (ix-xs[ids,None,None])*dx/radius
        v = (iy-ys[ids,None,None])*sp[ids,None,None]/radius
        c,s = np.cos(yaw[ids,None,None]), np.sin(yaw[ids,None,None])
        xx,yy = u*c-v*s, u*s+v*c
        x,y,coslat,alt,gx,gy = samples[ids,:6].T[:,:,None,None]
        sx = x+PIT_RADIUS*xx/coslat
        sy = y+PIT_RADIUS*yy
        i = np.floor(sx).astype(int)
        j = np.floor(sy).astype(int)
        fx = sx-i
        fy = sy-j
        i0,i1 = i%dem.shape[1], (i+1)%dem.shape[1]
        z = (1-fy)*((1-fx)*dem[j,i0]+fx*dem[j,i1])+fy*((1-fx)*dem[j+1,i0]+fx*dem[j+1,i1])
        blend = ((1.96-np.sqrt(u**2+v**2))/.85).clip(0.,1.)
        blend *= blend*(3.-2.*blend)
        # Preserve the uneven perimeter of each observed crater. Limit
        # old regional relief that survived the apron plane subtraction.
        profile = (z-alt-gx*xx-gy*yy)*scale/radius
        ceiling = np.where(profile<0.,.50,.18)
        relief = radius*blend*ceiling*np.tanh(profile/ceiling)
        np.add.at(field,(iy,ix),relief)
        # Fresh exposed faces and their apron vary around the bowl.
        # Take that variation from the same footprint in the albedo map.
        colour = albedo[(2*sy+1).astype(int),(2*sx+1).astype(int)%albedo.shape[1]]
        apron = (colour-colour.mean((1,2),keepdims=True))/(.04+colour)
        ejecta = (profile/.15+.5).clip(.0,1.)*fresh[ids,None,None]
        np.add.at(dust,(iy,ix),blend*(ejecta+.77*apron.clip(-.42,.58)))
    return dust


def _fines(key,dem,albedo,dy,dx,rough,samples):
    """Reconstruct the relief missing between the 2.66 km map samples."""
    h,w = rough.shape
    rng = np.random.default_rng(SEED+SEED_OFFSETS[key]+1)
    def dims(spacing):
        return (round(h*dy/spacing),round(w*dx/spacing))
    step = 950. if key=='M98' else 1270.
    a,b = dims(step)
    # Filter and reduce a continuous section of the highlands.
    origin = (401,3200) if key=='M98' else (540,2210)
    upper = _bandpass_relief(dem,a,b,step,origin)
    fields = _resize(upper,h,w)*.63
    if key=='M98':
        # Shorter spatial periods in the rocks that rise out of the plain.
        a,b = dims(493.)
        half = a//2+99
        def blend_strips(fetch, scale):
            low = fetch((379,2977))
            high = fetch((482,1054))[::-1,::-1]
            overlap = scale*(2*half-a)
            mix = np.linspace(.0,1.,overlap,dtype='f')[:,None]
            high[:overlap] = high[:overlap]*mix + low[-overlap:]*(1.-mix)
            return _resize(np.concatenate((low[:-overlap],high)),h,w)
        fields += .98*blend_strips(lambda xy: _bandpass_relief(dem,half,b,493.,xy),1)
        mineral = blend_strips(lambda xy: _mineral_contrast(albedo,half,b,xy),2)
    else:
        mineral = _resize(_mineral_contrast(albedo,a,b,origin),h,w)
    # Disaggregated rock on the flanks of the bowls, sparse on the plains.
    for spacing, amp in ROUGH_BANDS[key]:
        if spacing < min(dx,dy)*.8: continue
        field = rng.standard_normal(dims(spacing),dtype=np.float32)
        fields += _resize(field,h,w)*(amp*spacing)
    # Leave the broad mare plains quieter than the broken uplands.
    # Group rough patches by actual small-scale variations in the DEM.
    # The flatter stretches between them let isolated pits stand out.
    relief = _bandpass_relief(dem,*dims(4600.),4600.,(732,469))
    strength = (.97+.37*np.tanh(relief/190.))
    fields *= rough * _resize(strength,h,w)
    dust = _impacts(key,fields,dem,albedo,samples,dy,dx,rough)
    dust += mineral*(.92+.64*rough)
    # Change in reflectance of newly exposed ridges and rough ejecta.
    smooth = _blur(fields,4)
    ridges = (fields - _blur(smooth,1)) / min(dx,dy)
    dust += 1.47*np.clip(ridges, -.28, .42)
    return fields,dust,smooth


def _bind_chart(surface, key, basis, v, smooth):
    """Geographic texture coordinates and displacement go on the same mesh.
    Fade back to the global map outside the field of the port.
    """
    b0,b1,p0,p1,w,h = CHARTS[key]
    tv = v @ basis.T
    u = (np.arcsin(tv[:,2].clip(-1,1))/DEG-b0)/(b1-b0)
    t = (np.arctan2(tv[:,1],tv[:,0])/DEG-p0)/(p1-p0)
    fade = (np.minimum.reduce([u,1-u,t,1-t])*28.).clip(0.,1.)
    uv = np.column_stack(((.5+u*(w-1))/w, (.5+t*(h-1))/h, fade)).astype('f')
    at = surface.data.attributes.new('MOON_Chart','FLOAT_VECTOR','POINT')
    at.data.foreach_set('vector',uv.ravel())

    # Only the part resolvable by the mesh affects silhouettes and intercepts
    # shadow rays. The remaining relief is in the surface normals.
    ix = u.clip(0,.999999)*(w-1)
    iy = t.clip(0,.999999)*(h-1)
    i,j = ix.astype(int), iy.astype(int)
    fx,fy = ix-i,iy-j
    return ((1-fy)*((1-fx)*smooth[j,i]+fx*smooth[j,i+1])+
            fy*((1-fx)*smooth[j+1,i]+fx*smooth[j+1,i+1]))*fade


def _horizon(key, phi, rock):
    """Approximate the fine-scale shadowing of the regolith. Look up each
    meridian towards the Sun and test the horizon across its finite width.
    Cycles handles the shadows cast by the mesh.
    """
    delta = Vector(base.DIR[key]).angle(Vector(base.SUN[key]))
    vis = np.zeros_like(rock)
    floor = .035
    for radius,weight in SOLAR_SAMPLES:
        angle = phi+delta+radius*base.SUN_D*DEG
        height = (shared.MOON_R+rock)*np.sin(angle)
        highest = np.maximum.accumulate(height[::-1],axis=0)[::-1]
        vis += weight*(height>=highest)
        if not radius:
            # The mesh already intercepts rays well below the skyline.
            # Keep those walls reflective to indirect light. Apply the
            # fine-scale visibility test where a ridge grazes a ray.
            depth = ((highest-height-200.)/750.).clip(0.,1.)
            floor = .035+.22*depth*depth*(3.-2.*depth)
    vis += (1.-vis)*floor
    return vis


def _slopes(key, basis, rock, dust, dx, dy):
    """RGB holds the fine-scale normal in the local axes of the globe.
    A holds solar visibility times the albedo change at fresh cuts.
    Work in strips so memory scales mostly with the final texture size.
    """
    b0,b1,p0,p1,w,h = CHARTS[key]
    beta = np.linspace(b0*DEG,b1*DEG,w,dtype='f')[None,:]
    phi = np.linspace(p0*DEG,p1*DEG,h,dtype='f')[:,None]
    cb,sb = np.cos(beta),np.sin(beta)
    pixels = np.empty((h,w,4),np.float32)
    vis = _horizon(key,phi,rock)
    for start in range(0,h,96):
        stop = min(h,start+96)
        section = slice(start,stop)
        cp,sp = np.cos(phi[section]),np.sin(phi[section])
        # A two-row overlap keeps the fourth-order slopes continuous.
        lo,hi = max(0,start-2),min(h,stop+2)
        rows = slice(start-lo,stop-lo)
        dphi,dbeta = np.gradient(rock[lo:hi])
        dphi[2:-2] += (2.*dphi[2:-2]-dphi[1:-3]-dphi[3:-1])/6.
        dbeta[:,2:-2] += (2.*dbeta[:,2:-2]-dbeta[:,1:-3]-dbeta[:,3:-1])/6.
        dphi = dphi[rows]*(1/(cb*dy))
        dbeta = dbeta[rows]*(1/dx)
        front = (cb+sb*dbeta)*cp + sp*dphi
        up = (cb+sb*dbeta)*sp - cp*dphi
        right = sb-cb*dbeta
        inv_len = 1./np.sqrt(front**2+up**2+right**2)
        for k,(nx,ny,nz) in enumerate(basis.astype('f').T):
            pixels[section,:,k] = .5+.5*inv_len*(nx*front+ny*up+nz*right)
        slope = ((1.-inv_len)*30.).clip(0.,1.)
        # Unweathered scarps have a higher reflectance. Temper this
        # contribution near the flat bottoms and on old eroded walls.
        chalk = (.932+.335*slope+.94*dust[section])/ALBEDO_MAX
        pixels[section,:,3] = vis[section]*chalk.clip(.20,1.)

    im = bpy.data.images.new('MOON_'+key+'.Fine slopes',width=w,height=h,alpha=True)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im


def _solar_chart(surface, key, basis, v, dem, albedo, samples):
    """Measure local slope variation to identify smooth mare patches.
    Register the added relief, small cast shadows and bright lips together
    on the same longitude grid. Spacecraft roll carries all of them.
    """
    b0,b1,p0,p1,w,h = CHARTS[key]
    dx = (b1-b0)*DEG*shared.MOON_R/(w-1)
    dy = (p1-p0)*DEG*shared.MOON_R/(h-1)
    stride = 4 if key=='M98' else 2
    s = np.linspace(b0*DEG,b1*DEG,w//stride)[None,:]
    t = np.linspace(p0*DEG,p1*DEG,h//stride)[:,None]
    dirs = np.stack(np.broadcast_arrays(np.cos(t)*np.cos(s),
                                        np.sin(t)*np.cos(s),np.sin(s)),axis=2)
    topo = _elevation(dirs.reshape(-1,3) @ basis,dem).reshape(dirs.shape[:2]).astype('f')
    dev = np.abs(topo-_blur(topo,9))
    low, high = (.385,1.17) if key=='M45' else (.29,1.12)
    rough = low+(high-low)*(_blur(dev,12)/118).clip(0.,1.)
    fine,dust,smooth = _fines(key,dem,albedo,dy,dx,_resize(rough,h,w),samples)
    extra = _bind_chart(surface,key,basis,v,smooth)
    del smooth
    fine += _resize(topo,h,w)
    return extra, _slopes(key,basis,fine,dust,dx,dy)


def _redistribute(surface, columns, rows):
    """Reweave the existing globe with more samples around the horizon.
    Keep shared.moon's axes, face winding, pole fans and closed topology.
    """
    mesh = surface.data
    mesh.clear_geometry()
    indices = np.arange(1,1+columns*(rows-1),dtype=np.int32).reshape(-1,columns)
    other = np.roll(indices,-1,axis=1)
    start = np.stack((np.zeros_like(indices[0]),indices[0],other[0]),axis=-1)
    bands = np.stack((indices[:-1],indices[1:],other[1:],other[:-1]),axis=-1)
    end = np.stack((np.full_like(indices[0],indices.size+1),other[-1],indices[-1]),axis=-1)
    loops = np.concatenate((start.ravel(),bands.ravel(),end.ravel()))
    lengths = np.full(columns*rows,4,np.int32)
    lengths[:columns] = lengths[-columns:] = 3
    mesh.vertices.add(indices.size+2)
    mesh.loops.add(len(loops))
    mesh.polygons.add(len(lengths))
    mesh.loops.foreach_set('vertex_index',loops)
    mesh.polygons.foreach_set('loop_start',lengths.cumsum(dtype=np.int32)-lengths)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(lengths),bool))


def _relief(surface,key,dem,albedo,samples):
    """Reparameterise the rings of shared.moon around the Sun's bearing.
    A closed globe with a fine mesh only where light can reach the lens.
    The object transform, geographic orientation and radius are unchanged.
    """
    count = SEGMENTS[key]
    rows = count//2
    if key in TANGENT_GRID:
        count,rows = TANGENT_GRID[key]
        _redistribute(surface,count,rows)
    rim = _integrate(SECTORS[key],count)[::-1]
    ring = _integrate(RINGS[key],rows)
    az, r = np.meshgrid(rim[:-1],ring[1:-1])
    rng = np.random.default_rng(SEED+SEED_OFFSETS[key])
    r += rng.uniform(-.085,.085,r.shape) * np.diff(ring)[1:,None]
    az += rng.uniform(-.095,.095,r.shape) * np.diff(rim)
    r = r.ravel()
    az = az.ravel()
    d = Vector(base.DIR[key])
    x = d.cross(Vector(base.SUN[key])).normalized()
    z = x.cross(d).normalized()
    # Map our front, solar meridian and right into selenographic coordinates.
    inv = surface.rotation_quaternion.inverted()
    basis = np.asarray([inv @ v for v in (-d,z,x)])
    a = np.sin(r)
    body = np.column_stack((np.cos(r), a*np.cos(az), a*np.sin(az))) @ basis
    v = np.vstack((basis[0],body,-basis[0]))
    v /= np.linalg.norm(v,axis=1)[:,None]
    image = None
    height = _elevation(v,dem)
    if key in CHARTS:
        extra, image = _solar_chart(surface,key,basis,v,dem,albedo,samples)
        height += extra
    v *= (shared.MOON_R + height)[:,None]
    mesh = surface.data
    mesh.vertices.foreach_set('co',np.ascontiguousarray(v,np.float32).ravel())
    mesh.update(calc_edges=key in TANGENT_GRID)
    surface.cycles.shadow_terminator_geometry_offset = .26
    return image


def _sector(surface, key, height_map):
    """Low unsampled earthlight on only part of the dark disc.

    Both of these returns are entirely inside the solar eclipse.
    Evaluate the faint Earth return directly and terminate the ray. This
    avoids sending shadow rays back across 15,000 km to the cabin lamps.
    """
    m = surface.data.materials[0]
    m.name = 'MOON_EMIT_' + key + '_Earthshine'
    m.cycles.emission_sampling = 'NONE'
    tree = m.node_tree
    nodes, link = tree.nodes, tree.links.new
    p = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    out = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
    light = nodes.new('ShaderNodeEmission')
    light.location = (260,315)
    light.name = 'MOON_' + key + '.Reflected Earthlight'
    # The reflected spectrum is cooler than direct sunshine on the same
    # soil. Keep the actual basalt pools in the albedo map distinct.
    albedo = p.inputs['Base Color'].links[0].from_socket
    albedo.node.inputs[1].default_value = (.011,.012,.012)
    albedo.node.inputs[0].links[0].from_node.inputs[1].default_value = (.454,.482,.506)
    link(albedo,light.inputs['Color'])
    link(light.outputs[0],out.inputs['Surface'])
    nodes.remove(p)
    # The survey resolves slopes smaller than the occulting mesh.
    colour = next(n for n in nodes if n.type=='TEX_ENVIRONMENT')
    topo = nodes.new('ShaderNodeTexEnvironment')
    topo.image = height_map
    topo.location = (-1570,710)
    link(colour.inputs[0].links[0].from_socket,topo.inputs[0])
    g = nodes.new('ShaderNodeBump')
    g.location = (-1150,700)
    g.inputs['Strength'].default_value = .52
    g.inputs['Distance'].default_value = 32767.5
    link(topo.outputs[0],g.inputs['Height'])
    obj = nodes.new('ShaderNodeVectorTransform')
    obj.vector_type = 'NORMAL'
    obj.convert_from, obj.convert_to = 'WORLD','OBJECT'
    obj.location = (-900,700)
    link(g.outputs['Normal'],obj.inputs[0])
    cos = nodes.new('ShaderNodeVectorMath')
    cos.operation = 'DOT_PRODUCT'
    cos.location = (-670,700)
    cos.inputs[1].default_value = Vector(EARTHLIGHT_AXIS).normalized()
    link(obj.outputs[0],cos.inputs[0])
    fall = nodes.new('ShaderNodeMapRange')
    fall.interpolation_type = 'SMOOTHSTEP'
    fall.inputs[1].default_value = .61
    fall.inputs[2].default_value = 1.
    fall.inputs[4].default_value = EARTHSHINE[key]
    fall.location = (-400,700)
    link(cos.outputs[1], fall.inputs[0])
    # Only the broad Earth-facing cap receives a return. Local slopes
    # modulate that return without making isolated specks in the dark.
    radial = nodes.new('ShaderNodeVectorMath')
    radial.operation = 'DOT_PRODUCT'
    radial.location = (-660,1060)
    radial.inputs[1].default_value = Vector(EARTHLIGHT_AXIS).normalized()
    xyz = nodes.new('ShaderNodeVectorMath')
    xyz.operation = 'NORMALIZE'
    xyz.location = (-1660,1060)
    link(next(n for n in nodes if n.type=='TEX_COORD').outputs['Object'], xyz.inputs[0])
    link(xyz.outputs[0],radial.inputs[0])
    # The large distance makes the displaced rings a poor estimate of
    # slope across the disc. Take the sphere as the base for the survey
    # normal, independent of the long narrow polygons at the tangent.
    sphere = nodes.new('ShaderNodeVectorTransform')
    sphere.vector_type = 'NORMAL'
    sphere.convert_from, sphere.convert_to = 'OBJECT','WORLD'
    sphere.location = (-1410,1040)
    link(xyz.outputs[0],sphere.inputs[0])
    link(sphere.outputs[0],g.inputs['Normal'])
    cap = nodes.new('ShaderNodeMapRange')
    cap.location = (-390,1060)
    cap.interpolation_type = 'SMOOTHSTEP'
    cap.inputs[1].default_value, cap.inputs[2].default_value = .56,.85
    link(radial.outputs[1],cap.inputs[0])
    level = nodes.new('ShaderNodeMath')
    level.location = (-150,735)
    level.operation = 'MULTIPLY'
    link(cap.outputs[0],level.inputs[0])
    link(fall.outputs[0],level.inputs[1])
    link(level.outputs[0],light.inputs['Strength'])


def _highlands(surface,key,image):
    """Set sub-grid normals upstream of the shared grazing-light correction."""
    m = surface.data.materials[0]
    tree = m.node_tree
    nodes,link = tree.nodes,tree.links.new
    p = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Roughness'].default_value = .47
    ls = p.inputs['Base Color'].links[0].from_node
    layers = ls.inputs[0].links[0].from_node
    base_color = layers.inputs[0].links[0].from_socket
    # Preserve the albedo map's darker plains and the pale fresh rays.
    add = base_color.node
    if key == 'M45':
        # Resolve pale uplands and darker basalt between the two edges.
        add.inputs[1].default_value = (.001,.001,.001)
        add.inputs[0].links[0].from_node.inputs[1].default_value = (.538,.534,.52)
    else:
        add.inputs[1].default_value = (.005,.005,.004)
        add.inputs[0].links[0].from_node.inputs[1].default_value = (.495,.493,.483)
    geom = next(n for n in nodes if n.type=='NEW_GEOMETRY')
    angles = [n for n in nodes if n.type=='VECT_MATH' and n.operation=='DOT_PRODUCT']
    def node(typ,x,y,label):
        n = nodes.new('ShaderNode'+typ)
        n.location = (x,y)
        n.label = label
        n.name = "MOON_"+key+"."+label
        return n
    attrs = node('Attribute',-2340,1630,'Meridian and parallel')
    attrs.attribute_name = 'MOON_Chart'
    chart = attrs.outputs['Vector']
    bound = node('SeparateXYZ',-2100,1750,'Boundary')
    link(chart,bound.inputs[0])
    tex = node('TexImage',-2100,1510,'Finer slopes and solar visibility')
    tex.image = image
    tex.extension = 'EXTEND'
    link(chart,tex.inputs[0])
    offset = node('VectorMath',-1720,1510,'Normal')
    offset.operation = 'SUBTRACT'
    link(tex.outputs[0],offset.inputs[0])
    offset.inputs[1].default_value = (.5,.5,.5)
    rel = node('VectorTransform',-1500,1510,'To vehicle axes')
    rel.vector_type = 'NORMAL'
    rel.convert_from, rel.convert_to = 'OBJECT','WORLD'
    link(offset.outputs[0],rel.inputs[0])
    mix = node('MixRGB',-1270,1510,'Off-chart fallback')
    link(bound.outputs[2],mix.inputs[0])
    link(geom.outputs['Normal'],mix.inputs[1])
    link(rel.outputs[0],mix.inputs[2])
    normal = node('VectorMath',-1040,1510,'Surface normal')
    normal.operation = 'NORMALIZE'
    link(mix.outputs[0],normal.inputs[0])
    for n in angles: link(normal.outputs[0],n.inputs[0])
    link(normal.outputs[0],p.inputs['Normal'])
    wash = node('MixRGB',-1710,550,'Self shadow')
    wash.blend_type = 'MULTIPLY'
    link(bound.outputs[2],wash.inputs[0])
    link(base_color,wash.inputs[1])
    gain = node('Math',-2020,580,'Fines')
    gain.operation = 'MULTIPLY'
    link(tex.outputs[1],gain.inputs[0])
    gain.inputs[1].default_value = ALBEDO_MAX
    link(gain.outputs[0],wash.inputs[2])
    tint = node('VectorMath',-1410,490,'Grazing return')
    tint.operation = 'MULTIPLY'
    link(wash.outputs[0],tint.inputs[0])
    tint.inputs[1].default_value = tuple(c*PHASE_GAIN[key] for c in GRAZING_TINT)
    link(tint.outputs[0],ls.inputs[0])
    # Remove disconnected procedural craters from the original assembly.
    while True:
        unused = [n for n in nodes if n.type!='OUTPUT_MATERIAL' and not any(s.is_linked for s in n.outputs)]
        if not unused: break
        for n in unused: nodes.remove(n)


def build():
    """Install all four returns without examining or changing the active shot."""
    col = base.group('MOON')
    surfaces = {}
    for key,n in SEGMENTS.items():
        root = base.globe(key,col,segments=n,relief=key not in EARTHSHINE)
        surfaces[key] = next(o for o in root.children if o.type=='MESH')
    height_map = _height_map(surfaces['M98'])
    dem = _elevations(height_map)
    albedo = _reflectance_map(surfaces['M98'])
    samples = _catalogue(dem)
    for key,surface in surfaces.items():
        surface["MOON_sampled_impacts"] = len(samples.get(key,()))
        image = _relief(surface, key, dem, albedo, samples.get(key))
        if key in EARTHSHINE:
            _sector(surface, key, height_map)
        else:
            _highlands(surface,key,image)
