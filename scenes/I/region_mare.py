"""The exposed sea and Eagle's landing patch in site coordinates, metres.

Use the same pre-contact surface as scene J. The site moves as one assembly.
The named rocks, their chips and the split target in Rays and fragments
must survive at their exact positions, including the coordinate origins
used by both regolith shaders.

Relief is static. The only cut through the SW quadrant belongs to the
large background hollow in S5. The eastern edits to terrain heights
are beyond FIELD_LIMIT. At Little West only the rubble bed is subdivided.
Surface detail stops before CLEAR_RADIUS. Adjust CROWN_LIFT if WEST covers
the exposed break.
"""
from math import cos, radians, sin

import numpy as np
from mathutils import Euler, Vector

import base
import shared

PREFIX = 'MARE_G'
SIGHT_DEG = 35.0

# West's walls and the unnamed distant SW depression are distinct from the
# contact field. Distances and bearings are fixed in the soil, never in camera.
WEST_R = base.WEST[2] * .5
FIELD_LIMIT = 300.
# One aged bowl in S5, centre 305 m from the LM. The inner rim comes to
# 145 m. Centre E/N, radius, depth, rim fraction, axis ratio, phase.
SOUTHWEST = (-177.4448, -248.297, 152.8638, 39.2575, .199238, 1.02762, 2.27599)

# Terrain variation and slumps on the lit wall.
TONE = PREFIX + '.Fresh fines'
AGE_SEED = 1969072054
LITTLE_SEED = 740420
LITTLE_CONTRAST = 3.8
SECONDARY_TRIALS = 1950
WALL_SEED = 325
MANTLE_SEEDS = (738, 736, 735, 192, 223)
SCOOPS = (  # east, north (from West centre), radius x/y, depth
    (-55, 39, 8.7, 5.3, .91), (-68, -13, 9., 7., .54),
    (-30, -46, 4.3, 3.8, .85), (-36, -65, 5., 7., .70),
)
SLIPS = (  # bearing CCW from east, radius, half-width, amplitude, length
    (125, 64., 11., 1.37, 18.), (138, 56., 8., .75, 11.),
    (154, 72., 17., 1.26, 16.), (185, 68., 9., .83, 12.),
    (202, 67., 13., .80, 23.), (217, 58., 8., 1.02, 16.),
    (240, 57., 17., .60, 21.),
)

# Only the existing sighted block gets this extra pale break.
CROWN_LIFT = .85
ROCK_SEED = 881107
TALUS_SEED = 721054
ROCK_AGE = PREFIX + '.Exposed crown'
EDGE_ANGLE = 38.
LOOSE_TALUS = 144
# Remnants of the broken upper lip. Bearings CCW from east, range, width.
OUTCROPS = (
    (125.4, 78., 2.55), (130.8, 83.4, 3.08), (131.9, 81.3, 1.4),
    (132.2, 86., 1.67), (134.4, 76.2, 1.12), (137.1, 68.9, 1.89),
    (147.5, 69., 2.18), (161., 77., 1.42), (167., 53.6, 1.52),
    (191., 59., 1.27), (203.2, 68.5, 1.48), (211., 74., 1.63),
    (215.8, 83., 2.75), (216.9, 81., 1.03), (218.1, 78.2, 1.48),
    (221.5, 73., 2.02), (222.2, 75., 1.12), (231., 81., 2.6),
)
# (azimuth degrees from east, upper radius, distance fallen, spread, abundance)
FALLS = (
    (112., 85.,21.,  3.3, 48),  (126., 92.,27., 4.7, 72),
    (134., 66.,13.,  4.2, 32),  (149., 82.,35., 2.6, 57),
    (152., 91.,21.,  3.2, 66),  (173., 84.,12., 5.2, 37),
    (187., 74.,21.,  1.7, 22),  (199., 89.,29., 4.8, 65),
    (205., 78.,21.,  7.2, 90),  (227., 91.,24., 3.4, 55),
    (241., 80.,19.,  5.1, 40),
)

# Relief small enough to fall between mesh samples at West, large enough
# to resolve in the left glass. One sheet of *slopes* and exposure, never
# a shaded picture. The site rotation and real light still do the work.
IMPACT_SEED = 174521
STEP = .16
RES = 4096, 3328
ORIGIN = FIELD_LIMIT, base.WEST[1]-267.
# Number, min and max radius per age class
IMPRINTS = ((970,1.74,3.89),(4190,.82,1.74),(11800,.38,.82))
GRAIN_SLOPE = 1.
GRAIN_VALUE = 1.
FAN_SCALES = ((66, 1.), (201, .77), (458, .48), (1064, .39))


def _fade(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t*t*(3. - 2.*t)


def _age_southwest(x, y, z):
    """Fade the prominence of that hollow, leaving its overprinted pits."""
    u, v, r, depth, rim, squash, phase = SOUTHWEST
    a, b = x-u, y-v
    angle = np.arctan2(b, a)
    q = np.hypot(a, b/squash) / r
    q *= 1. + .026*(np.sin(3*angle+phase) + np.cos(7*angle-phase)
                     + .46*np.sin(17*angle+2*phase))
    raised = np.exp(-((q-1.03)/.172)**2) * rim * (1.+.23*np.sin(6*angle))
    bowl = np.maximum(0., 1.-q*q)**1.31
    radius = np.hypot(x,y)
    # Keep the outer shoulder where it carries scattered fragments.
    lo = _fade(183., 245., radius)
    weight = _fade(-84., -105., y)
    deposit = 7.4*np.exp(-((radius-164.)/102.)**2) * _fade(1.09,.94,q)
    delta = .90*depth*(bowl-raised) + deposit
    z += (np.maximum(delta,0.) + np.minimum(delta,0.)*lo) * weight * _fade(1.53,1.32,q)


def _relief(ground):
    """Deform the existing graded latitude rows in place, preserving topology."""
    mesh = ground.data
    co = np.empty((len(mesh.vertices),3), np.float32)
    mesh.vertices.foreach_get('co',co.ravel())
    nx = np.flatnonzero(co[:,1] != co[0,1])[0]
    grid = co.reshape(-1,nx,3)
    xs, ys = grid[0,:,0], grid[:,0,1]
    tone = np.ones(grid.shape[:2], dtype='f')

    def patch(xspan, yspan):
        i,j = np.searchsorted(xs, xspan)
        k,l = np.searchsorted(ys, yspan)
        return xs[None,i:j], ys[k:l,None], grid[k:l,i:j,2], tone[k:l,i:j]

    def west(half):
        x,y = base.WEST[:2]
        return patch((x-half, x+half), (y-half, y+half))

    # The most distant pits in S5 and early S6 sit in darker,
    # weathered material. Preserve the whole western field seen at I844.
    x,y,z,t = patch((-850.,372.),(-705.,470.))
    d = np.hypot(x,y)
    guard = _fade(232.,307.,d)*_fade(756.,465.,d)*_fade(338.,168.,x)
    crust = _scatter_noise(x,y,39.,1907)
    hard = _scatter_noise(x,y,9.76,1981)
    slope = np.hypot(*np.gradient(z,y[:,0],x[0]))
    t += guard*(.092*crust+.083*hard-.055-.227*_fade(.058,.34,slope))
    x,y,z,_ = patch((-450.,95.), (-536.,-79.))
    _age_southwest(x,y,z)
    _inner_wall(*west(92.))
    x,y,_,t = west(413.)
    _ejecta_tone(x,y,t)
    x,y,z,t = west(490.)
    _secondaries(x.ravel(),y.ravel(),z,t)
    x,y,z,_ = patch((594.,690.), (11.,88.))
    _occluded_scar(x,y,z)

    cx,cy,_ = base.LITTLE_ZONE
    x,y,_,t = patch((cx-28.,cx+28.), (cy-28.,cy+28.))
    _little_mantle(x,y,t)
    mesh.vertices.foreach_set('co', co.ravel())
    mesh.update()
    return _set_tone(ground,tone)


def _occluded_scar(x,y,z):
    """The older NE cup shoals into West's ejecta. Never lower the bed
    under the shared debris. Keep its northern half visible and asymmetric.
    """
    u, v = x-638.43, y-48.85
    bearing = np.arctan2(v,u)
    rim = np.hypot(u,v/.8444)/32.974
    rim *= 1.+.026*(np.sin(3*bearing+2.644)+np.cos(7*bearing-2.644)+
                    .46*np.sin(17*bearing+5.288))
    depth = 9.71*np.maximum(0.,1.-rim*rim)**1.31
    shroud = _fade(20.,-14.,v+.19*u)
    z += (.32+.53*shroud)*depth


def _scatter_noise(x, y, period, seed):
    """Smoothed variation on rotated axes. Evaluated once when making soil."""
    rng = np.random.default_rng(seed)
    a = rng.uniform(-3., 3.)
    p = (x*cos(a) + y*sin(a))/period
    q = (y*cos(a) - x*sin(a))/period
    p -= p.min()
    q -= q.min()
    cells = rng.uniform(-1., 1., (int(q.max())+2,int(p.max())+2)).astype('f')
    i, j = p.astype('i'),q.astype('i')
    p -= i
    q -= j
    p *= p*(3.-2.*p)
    q *= q*(3.-2.*q)
    return ((1.-q)*((1.-p)*cells[j,i] + p*cells[j,i+1]) +
            q*((1.-p)*cells[j+1,i] + p*cells[j+1,i+1]))


def _inner_wall(x, y, z, tone):
    """Keep the sampled profile and introduce irregular downslope slips."""
    u, v = x-base.WEST[0], y-base.WEST[1]
    r = np.hypot(u,v)
    # The closest vertex of shared rubble measures r=90.64 m.
    edge = _fade(WEST_R-8., WEST_R-18., r)
    # The smooth factory profile misses the small high at the centre and
    # the shoulder at +72 m. Use the measured cross section for these.
    section = np.searchsorted(y.ravel(), -104.)
    for i, wx, wy in ((4, 5.2, 9.), (7, 16., 28.)):
        px, target = base.WEST_PROFILE[i]
        h = np.interp(px,x.ravel(),z[section])
        z += edge*(target-h)*np.exp(-((x-px-.12*v)/wx)**2-((v+1.)/wy)**2)

    coarse = _scatter_noise(u,v,9.,WALL_SEED)
    chips = _scatter_noise(u,v,3.42,WALL_SEED+1)
    grit = _scatter_noise(u,v,1.42,WALL_SEED+2)
    movement = .24*coarse + .17*chips + .083*grit
    for az, distance, width, height, length in SLIPS:
        a = radians(az)
        along = u*cos(a) + v*sin(a) - distance + 1.7*coarse + .87*chips
        across = v*cos(a) - u*sin(a) + 1.3*coarse
        span = np.exp(-(across/width)**2)
        # A shallow scoop below a broken shoulder, and a low lobe at
        # the foot of each scar. No continuous terrace round the bowl.
        slip = span*np.exp(-(along/length)**2)
        toe = span*np.exp(-((along+.89*length)/(.34*length))**2)
        movement += height*(.58*toe-slip)
        tone += edge*(.11*slip-.13*toe)
    # One crescent of lighter soil has slid downhill, leaving a short,
    # uneven shoulder like that inside the bright wall in LOOK 22.
    ledge = _fade(-42.,-51.,u) * _fade(-13.,8.,v) * _fade(56.,26.,v)
    wear = .80 + .23*coarse + .21*chips
    crest = u + 57. - .009*(v-11.)**2 + 1.41*np.sin(.18*v)
    crest += .91*coarse + .38*chips
    fall = np.exp(-(crest/3.71)**2)
    lip = np.exp(-((crest+3.32)/2.12)**2)
    movement += ledge * wear * (1.33*fall - .73*lip)
    tone += ledge * (.17*fall - .14*lip)
    z += movement*edge
    # Dark seams of more mature material remain between the fresh slips.
    # Set them along the fall line but interrupt them as the slope eases.
    for az, dist, w, scale, shade in (
            (122,76,4.8,19,-.21),(142,62,2.7,16,-.26),(156,66,3.7,21,.17),
            (174,77,5.4,12,-.30),(181,72,1.8,15,-.23),(201,67,6.4,18,-.18),
            (213,72,2.2,15,.27),(221,69,4.2,24,-.34),(230,74,3.1,13,-.22)):
        a = radians(az)
        along = u*cos(a)+v*sin(a)-dist+2.8*coarse+chips
        across = v*cos(a)-u*sin(a)+1.4*coarse+.7*chips
        tone += edge*shade*np.exp(-(along/scale)**2-(across/w)**2)
    tone += edge*(.20*coarse+.21*chips+.156*grit)
    # Two weathered scoops, a fresher nick and a small collapse on the south.
    for p,q,w,h,d in SCOOPS:
        s = np.hypot((u-p)/w, (v-q)/h) + .085*chips
        z += d*edge*(.15*np.exp(-((s-1.)/.31)**2)-np.maximum(0.,1.-s*s)**1.48)


def _ejecta_tone(x,y,tone):
    """Patchy bright subsoil on the inside, more mature soil between rays."""
    u,v = x-base.WEST[0], y-base.WEST[1]
    r = np.hypot(u,v)
    crust = _scatter_noise(u,v,24.,MANTLE_SEEDS[0])
    broken = _scatter_noise(u,v,6.73,MANTLE_SEEDS[1])
    clumps = _scatter_noise(u,v,2.5,MANTLE_SEEDS[2])
    fans = _scatter_noise(u/(r+7.),v/(r+7.),.138,MANTLE_SEEDS[3])
    strings = _scatter_noise(u/(r+4.),v/(r+4.),.039,MANTLE_SEEDS[4])
    inner = _fade(WEST_R+13., WEST_R-28., r+5.*crust+2.*broken)
    mantle = np.exp(-((r-WEST_R)/59.)**2)
    radius = np.hypot(x,y)
    field = _fade(FIELD_LIMIT, 359., radius)*_fade(405., 258., r)
    micro = .064*crust + .09*broken + .102*clumps
    tone += field*(micro+.30*inner+mantle*(.086+.195*fans+.094*strings
                                      +.16*broken+.08*clumps))
    # Subdue the older satellite hollows. Preserve the shared phase curve.
    tone -= field*.302*np.exp(-((x-638.)/42.)**2-((y-49.)/34.)**2)
    tone -= field*.207*np.exp(-((x-411.)/41.)**2-((y-41.)/37.)**2)
    # A small, less reflective bed makes the pale split crown readable
    # at approach, without changing the sighted block itself.
    cx,cy,_ = base.AIM_HIT
    tone -= .214*np.exp(-((x-cx+1.2)/6.)**2-((y-cy+.3)/8.4)**2)


def _little_mantle(x, y, tone):
    """Subtle changes of soil colour between Little West's floor and lip.
    Only albedo here. Keep the profile, all contacts and the bare clearing.
    """
    u,v = x-base.LITTLE_WEST[0], y-base.LITTLE_WEST[1]
    r = np.hypot(u,v)
    crust = _scatter_noise(u,v,3.91,LITTLE_SEED)
    fines = _scatter_noise(u,v,1.91,LITTLE_SEED+1)
    rays = _scatter_noise(u/(r+1.),v/(r+1.),.143,LITTLE_SEED+2)
    where = _fade(base.CLEAR_RADIUS+2.,base.CLEAR_RADIUS+7.,x)
    where = where*_fade(25.,17.,r+.97*crust)
    bank = np.exp(-((r-14.)/5.5)**2)
    edge = _scatter_noise(u,v,.78,LITTLE_SEED+3)
    tone += where*(.14*crust+.143*fines+.119*edge+bank*(.126+.27*rays)-
                   .236*_fade(11.,6.,r))
    # Short collapses along the lip, in soil of different age. The pale
    # lobe ends under the north shoulder where the largest blocks collect.
    for a,h,w,reach,shade in ((137,17,2.1,4.9,-.25),(161,14,1.6,5.,.22),
                              (199,15,2.8,6.,-.24),(207,12,1.,4.,.22),
                              (239,18,3.,5.,-.19),(119,12,4.,3.,.16)):
        s,c = sin(radians(a)),cos(radians(a))
        down = c*u+s*v-h
        side = c*v-s*u+.46*fines+.31*crust
        tone += where*shade*np.exp(-(side/w)**2-(down/reach)**2)


def _secondaries(xs,ys,z,tone):
    """Fray the edges of the supplied dense field on the open plain."""
    rng = np.random.default_rng(AGE_SEED)
    u = rng.uniform
    count = 0
    for _ in range(SECONDARY_TRIALS):
        cx = u(310.,968.)
        cy = u(-544.,228.)
        if np.hypot(cx-base.WEST[0],cy-base.WEST[1]) < 181.:
            continue
        # The field has no edges. Weather down a few larger bowls and
        # taper the density of small pits near the existing fall.
        r = 2.4 + 9.3*rng.random()**3.75
        dx = np.interp(cx,xs[1:],np.diff(xs))
        dy = np.interp(cy,ys[1:],np.diff(ys))
        if r < max(dx,dy)*1.09:
            continue
        if (cx<770. and -319.<cy<200.) and rng.random()<.68:
            continue
        i,j = np.searchsorted(xs, (cx-1.8*r,cx+1.8*r))
        l,h = np.searchsorted(ys, (cy-1.8*r,cy+1.8*r))
        x,y = xs[None,i:j],ys[l:h,None]
        if x.min()<FIELD_LIMIT or (cx<831. and cy>-355. and
                np.hypot(cx-base.WEST[0],cy-base.WEST[1])<290.+1.8*r):
            continue
        a,b = x-cx, y-cy
        phi = np.arctan2(b,a)
        phase = u(-3.,3.)
        q = np.hypot(a,b*u(.90,1.21))/r
        q *= 1.+.044*np.sin(3*phi+phase)+.030*np.cos(7*phi-phase)
        s = rng.random()
        rise = np.exp(-((q-1.051)/(.32-.159*s))**2)
        bowl = np.maximum(0.,1.-q*q)**(1.67-.47*s)
        depth = r*(.041+.193*s**2.65)
        z[l:h,i:j] += depth*(u(.06,.21)*rise - bowl)
        tone[l:h,i:j] += s*(u(.04,.32)*rise + .098*bowl)
        count += 1
    print('MARE secondaries',count)


def _set_tone(ground, tone):
    """The multiplier is exactly 1 throughout the two scenes' clearing."""
    data = ground.data.attributes.new(name=TONE,type='FLOAT',domain='POINT')
    # Store an offset so another object using the material gets unity.
    data.data.foreach_set('value', (np.clip(tone,.60,1.96)-1.).ravel())
    tree = ground.active_material.node_tree
    base_color = tree.nodes['Principled BSDF'].inputs['Base Color']
    soil = base_color.links[0].from_socket
    attr = tree.nodes.new('ShaderNodeAttribute')
    attr.name = attr.attribute_name = TONE
    attr.location = (18,668)
    tint = tree.nodes.new('ShaderNodeMath')
    tint.operation = 'ADD'
    tint.location = (176,748)
    tint.inputs[1].default_value = 1.
    tree.links.new(attr.outputs['Fac'], tint.inputs[0])
    scale = tree.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.location = (263,401)
    tree.links.new(soil,scale.inputs[0])
    tree.links.new(tint.outputs[0],scale.inputs['Scale'])
    tree.links.new(scale.outputs['Vector'],base_color)
    return scale.inputs['Scale']


def _field(ground):
    return next(obj for obj in ground.children if obj.name == PREFIX+'.Rays and fragments')


def _break_bed(mesh):
    """Add chipped edges on the 198 blocks in the bottom of Little West.

    The factory appends these after all apron debris. Subdivide only this
    tail, in island order. Retain every old sample and every upstream index
    (including the sight face). Use actual triangle caps on the slab tops.
    """
    count = 198
    xyz = np.empty((len(mesh.vertices),3), 'f')
    indices = np.empty(len(mesh.loops),'i')
    loops = np.empty(len(mesh.polygons),'i')
    mesh.vertices.foreach_get('co',xyz.ravel())
    mesh.loops.foreach_get('vertex_index',indices)
    mesh.polygons.foreach_get('loop_start',loops)
    # Each of these isolated stones has two polygon caps and triangular sides.
    caps = np.flatnonzero(np.diff(loops,append=len(indices))>3)
    q = caps[-2*count::2]
    ring = loops[q+1]-loops[q]
    faces = q-4*ring
    first = indices[loops[faces]]
    lx,ly = base.LITTLE_ZONE[:2]
    if np.hypot(xyz[first[0]:,0]-lx,xyz[first[0]:,1]-ly).max() > 13.:
        return
    # Split long faces with rough, slightly convex cuts. Carry one point per
    # edge, even on the broken upper cap, so all shadows stay watertight.
    rng = np.random.default_rng(740410)
    points = [xyz[:first[0]]]
    offset = int(first[0])
    triangles = []
    for start,n in zip(first,ring):
        pts = xyz[start:start+3*n].copy()
        size = np.ptp(pts[:,:2],axis=0).max()
        j = np.arange(n,dtype='i')
        nxt = (j+1)%n
        sides = np.vstack((np.column_stack((j,nxt,j+n)),
                           np.column_stack((nxt,nxt+n,j+n))))
        tri = np.vstack((sides,sides+n))
        # An asymmetric crumbled crest instead of a planar polygon lid.
        mid = np.stack([pts[:n].mean(0),pts[2*n:].mean(0)])
        mid[1,2] += size*rng.uniform(-.014,.12)
        pts = np.vstack((pts,mid))
        tri = np.vstack((tri,np.column_stack((nxt,j,0*j+3*n)),
                         np.column_stack((j+2*n,nxt+2*n,0*j+3*n+1))))
        levels = int(size>.34) + int(size>1.05)
        for level in range(levels):
            edges = tri[:,(0,1,1,2,2,0)].reshape(-1,2)
            ab,inv = np.unique(np.sort(edges,axis=1),axis=0,return_inverse=True)
            a,b,c = tri.T
            i,j,k = inv.reshape(-1,3).T + len(pts)
            p,t = pts[ab[:,0]],pts[ab[:,1]]
            oblique = rng.uniform(.34,.66,(len(p),1))
            mid = p+oblique*(t-p)
            normal = np.zeros_like(pts)
            face = np.cross(pts[b]-pts[a],pts[c]-pts[a])
            face /= np.maximum(1.e-7,np.linalg.norm(face,axis=1,keepdims=True))
            for index in (a,b,c):
                np.add.at(normal,index,face)
            normal /= np.maximum(1.e-7,np.linalg.norm(normal,axis=1,keepdims=True))
            na,nb = normal[ab[:,0]],normal[ab[:,1]]
            # Blend tangents only very slightly. Leave abrupt conchoidal
            # fractures sharper than wind-rounded terrestrial scree.
            along = np.sum((t-p)*(nb-na),axis=1,keepdims=True)
            split = rng.uniform(-.081,.061,(len(p),1))
            height = .053*along + split*np.linalg.norm(t-p,axis=1,keepdims=True)
            mid += (na+nb)*np.clip(height,-.03*size,.04*size)
            pts = np.vstack((pts,mid.astype('f')))
            tri = np.vstack([np.column_stack(f) for f in
                             ((a,i,k),(b,j,i),(c,k,j),(i,j,k))])
        points.append(pts)
        triangles.append(tri+offset)
        offset += len(pts)
    extra = np.vstack(triangles).astype('i')
    vertices = np.vstack(points)
    cut = loops[faces[0]]
    corners = np.r_[indices[:cut],extra.ravel()]
    starts = np.r_[loops[:faces[0]],cut+3*np.arange(len(extra),dtype='i')]
    if len(starts)-len(loops)>70500:
        return
    mesh.clear_geometry()
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set('co',vertices.ravel())
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set('vertex_index',corners)
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set('loop_start',starts)
    mesh.update(calc_edges=True)
    print('MARE Little West bed:',count,'islands, added',len(starts)-len(loops),'faces')


def _shade_rock(ground, sight_face):
    """Ease shallow facet boundaries on distant apron stones, retaining
    the discontinuities at fresh breaks. Keep the landing field flat shaded.
    """
    field = _field(ground)
    mesh = field.data
    xyz = np.empty((len(mesh.vertices),3),dtype='f')
    starts = np.empty(len(mesh.polygons),dtype='i')
    corners = np.empty(len(mesh.loops),dtype='i')
    mesh.vertices.foreach_get('co', xyz.ravel())
    mesh.polygons.foreach_get('loop_start', starts)
    mesh.loops.foreach_get('vertex_index', corners)
    # Each rock in the factory batch occupies one contiguous vertex run.
    # A new one starts at each boundary which no polygon straddles.
    first = np.minimum.reduceat(corners,starts)
    last = np.maximum.reduceat(corners,starts)
    index = np.arange(len(xyz),dtype='i')
    stop = index.copy()
    np.maximum.at(stop,first,last)
    ends = np.flatnonzero(np.maximum.accumulate(stop) == index)
    begin = np.r_[0,ends[:-1]+1]
    ids = np.repeat(np.arange(len(ends),dtype='i'),ends-begin+1)
    # Where a contact is visible, the exposed crown is pale above a
    # darker broken flank. Use per-stone rise relative to its own bed.
    bottom = np.minimum.reduceat(xyz[:,2],begin)
    height = np.maximum.reduceat(xyz[:,2],begin)-bottom
    d = np.hypot(xyz[:,0],xyz[:,1])
    far = np.minimum.reduceat(d,begin) > FIELD_LIMIT
    rng = np.random.default_rng(ROCK_SEED)
    height_in_stone = (xyz[:,2]-bottom[ids])/np.maximum(.001,height[ids])
    age = rng.uniform(-.18,.21,len(begin))
    amount = far[ids]*(age[ids]+.826+.46*_fade(.48,.95,height_in_stone))
    # A fresher, slightly canted break on the sighted stone. Use its
    # actual mesh island so no fragment on either side inherits the edge.
    if sight_face is not None:
        island = ids[first[sight_face]]
        area = slice(begin[island],ends[island]+1)
        tilted = height_in_stone[area]+.057*(xyz[area,1]-base.AIM_HIT[1])
        amount[area] += CROWN_LIFT*_fade(.53,.91,tilted)
    # Vary fracture tones and blur only the gentler joins of the floor
    # boulders. No change inside the shared landing patch.
    little = np.hypot(xyz[begin,0]-base.LITTLE_WEST[0],xyz[begin,1]-base.LITTLE_WEST[1]) < 11.8
    small = little[ids]
    amount[small] = (.81 + 1.59*age[ids[small]] +
                     .57*_fade(.39,.93,height_in_stone[small]))
    smooth = (far | little)[ids[first]]
    # Blender also smooths every face when it makes this edge mask.
    # Write our restricted mask *after* that call to keep the J stones flat.
    mesh.set_sharp_from_angle(angle=radians(EDGE_ANGLE))
    mesh.polygons.foreach_set('use_smooth',smooth)
    data = mesh.attributes.new(name=ROCK_AGE,type='FLOAT',domain='POINT')
    data.data.foreach_set('value',amount.astype('f'))
    mesh.update()
    _rock_material(field.active_material)
    low = np.minimum.reduceat(xyz[:,:2],begin,axis=0)
    high = np.maximum.reduceat(xyz[:,:2],begin,axis=0)
    widths = np.max(high-low,axis=1)
    main = far & (widths>.98)
    print('MARE independent apron fragments',far.sum(),'of',len(ends))
    def locations(use):
        return np.column_stack(((low[use]+high[use])*.5,widths[use]))
    return locations(main), locations(little & (widths>.34))


def _rock_material(mat):
    """A coarse mineral pattern on broken faces, masked by ROCK_AGE."""
    # Use the shared scalar map at the scale of the 2–3 m faces,
    # centring it on the mean brightness of this rock sample.
    tree = mat.node_tree
    add, wire = tree.nodes.new,tree.links.new
    bs = tree.nodes['Principled BSDF']
    tex = next(n for n in tree.nodes if n.type=='TEX_COORD')
    patch = shared._detail_map(mat,PREFIX,'rock_boulder_dry',
                           'color.jpg',tex.outputs['Object'],6.81,(-1180,-1280),True)
    attr = add('ShaderNodeAttribute')
    attr.name = attr.attribute_name = ROCK_AGE
    attr.location = (-1060,922)
    mask = add('ShaderNodeMath')
    mask.location = (-845,872)
    mask.operation = 'GREATER_THAN'
    wire(attr.outputs['Fac'],mask.inputs[0])
    mask.inputs[1].default_value = .02
    mottled = add('ShaderNodeMath')
    mottled.location = (-640,884)
    mottled.operation = 'MULTIPLY_ADD'
    wire(patch,mottled.inputs[0])
    mottled.inputs[1].default_value = 2.63
    mottled.inputs[2].default_value = -1.-2.63*.617
    crown = add('ShaderNodeMath')
    crown.location = (-449,884)
    crown.operation = 'ADD'
    wire(mottled.outputs[0],crown.inputs[0])
    wire(attr.outputs['Fac'],crown.inputs[1])
    exposure = add('ShaderNodeMath')
    exposure.label = 'Exposed basalt'
    exposure.location = (-258,884)
    exposure.operation = 'MULTIPLY_ADD'
    wire(mask.outputs[0],exposure.inputs[0])
    wire(crown.outputs[0],exposure.inputs[1])
    exposure.inputs[2].default_value = 1.
    floor = add('ShaderNodeMath')
    floor.location = (-68,884)
    floor.operation = 'MAXIMUM'
    wire(exposure.outputs[0],floor.inputs[0])
    floor.inputs[1].default_value = .32
    color = bs.inputs['Base Color']
    scale = add('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.location = (252,412)
    wire(color.links[0].from_socket,scale.inputs[0])
    wire(floor.outputs[0],scale.inputs['Scale'])
    wire(scale.outputs[0],color)
    relief = add('ShaderNodeBump')
    relief.location = (146,-981)
    relief.inputs['Distance'].default_value = .061
    wire(mask.outputs[0],relief.inputs['Strength'])
    wire(patch,relief.inputs['Height'])
    normal = bs.inputs['Normal']
    wire(normal.links[0].from_socket,relief.inputs['Normal'])
    wire(relief.outputs['Normal'],normal)


def _talus(ground):
    """Broken trails on the *inside* of West. The lips and apron stay
    available for WEST. Each stone is planted against the measured slope.
    """
    import random
    from math import tau
    rng = random.Random(TALUS_SEED)
    u = rng.uniform
    verts, faces, bank = [], [], []

    def block(a, d, width):
        x,y = base.WEST[0]+d*cos(a), base.WEST[1]+d*sin(a)
        ok, point, n, _ = ground.ray_cast((x,y,100.), (0.,0.,-1.))
        if not ok:
            return
        if width > .53:
            bank.append((x,y,width))
        # Strike lies along the broken scarp for the largest remnants.
        yaw = a + (u(-.67,.67)+1.57 if width>1.2 else u(-3.14,3.14))
        axis = Vector((cos(yaw),sin(yaw),0))
        v = n.cross(axis).normalized()
        b = v.cross(n)
        ratio, height = u(.39,.98), u(.32,.85)
        size = rng.randint(5,8)
        tilt, shear = u(-.3,.27), u(-.27,.24)
        profiles = []
        for j in range(size):
            ray = tau*(j+u(-.19,.19))/size
            radius = u(.38,.61)
            profiles.append((radius*cos(ray),radius*sin(ray)*ratio,u(.55,1.08)))
        start = len(verts)
        burial = u(-.45,.07)
        # Flared, buried base, splintered face, then narrow crown. Offset
        # and nick the upper arris so the silhouette isn't a prism.
        for i,(h,rate) in enumerate(((-.82,.82),(.13,1.),(.67,.90),(.76,u(.38,.77)))):
            for j,(p,q,breakage) in enumerate(profiles):
                w = rate*u(.90,1.04)
                t = (h*breakage + tilt*p + u(-.087,.087) + burial)*height
                verts.append(tuple(point+width*((p*w+shear*h)*b + q*w*v + t*n)))
                if i:
                    left = start+(i-1)*size
                    k,l = left+j,left+(j+1)%size
                    faces.append((k,l,l+size,k+size))
        faces.append(tuple(reversed(range(start,start+size))))
        faces.append(tuple(range(start+3*size,start+4*size)))

    for az,crest,travel,spread,count in FALLS:
        angle = radians(az)
        for _ in range(count):
            size = .105 + u(.62,1.99)*rng.random()**4.23
            fall = rng.random()**1.9
            d = crest-travel*fall
            a = angle+rng.gauss(0.,spread*(.56+.96*fall))/d
            block(a,d,size)
    for _ in range(LOOSE_TALUS):
        block(radians(u(100.,257.)),u(41.,88.),.18+.83*rng.random()**2.8)
    for az, distance, diameter in OUTCROPS:
        block(radians(az),distance,diameter)
    # Spalls near an outcrop collect on the low side. Keep the top
    # of the cliff quiet where the neighbouring package dresses its lip.
    for az, distance, diameter in OUTCROPS:
        a = radians(az)
        for _ in range(rng.randint(9,34)):
            drop = rng.random()**1.8
            along = distance - drop*diameter*4.
            side = rng.gauss(0.,diameter*(.51+.69*drop))
            block(a+side/along,along,u(.118,.58)*(1.-.38*drop))
    print('MARE rockfall fragments',sum(len(f)>4 for f in faces)//2)
    k = shared._Kit(PREFIX)
    rubble = k.mesh('Wall falls',verts,faces,_field(ground).active_material,ground,True)
    rubble.data.set_sharp_from_angle(angle=radians(33.))
    return np.asarray(bank)


def _fine_fans(x, y, h, value, rng):
    # Thin downward fans and washed patches of regolith inside the rim.
    # Compute only in the immediate vicinity of West.
    u, v = x-base.WEST[0], y-base.WEST[1]
    i,j = np.searchsorted(u, (-198.,198.))
    k,l = np.searchsorted(v, (-198.,198.))
    a,b = u[None,i:j], v[k:l,None]
    R = np.hypot(a,b)
    scarp = _fade(34.,78.,R) * _fade(184.,102.,R)
    T = np.arctan2(b,a)
    drift = .82*np.sin(.154*a+.061*b) + .35*np.sin(.161*b-.343*a)
    drift += .24*np.sin(.33*a+.883*b) + .095*np.cos(1.72*a-.7*b)
    # Variable age, blurred, interrupted striae and occasional hard tracks.
    lines = np.zeros_like(R)
    for size, gain in FAN_SCALES:
        t = (T+drift/108.) * (size/6.2831853)
        seq = rng.uniform(-1.,1.,size+1).astype('f')
        seq[-1]=seq[0]
        floor = np.floor(t)
        left = floor.astype('i') % size
        t -= floor
        t *= t*(3.-2.*t)
        lines += gain*(seq[left]*(1.-t)+seq[left+1]*t)
    h[k:l,i:j] += scarp*.023*lines
    age = _fade(93.,76.,R)
    value[k:l,i:j] += scarp*((.102+.119*age)*lines + .032*drift)


def _sockets(x, y, h, value, rocks, rng):
    # Interrupted rolls of soil pushed up along one edge of deeper blocks.
    # Coordinates are derived from the actual apron, not a second scatter.
    for px,py,w in rocks:
        i,j = np.searchsorted(x,(px-1.38*w,px+1.38*w))
        k,l = np.searchsorted(y,(py-1.38*w,py+1.38*w))
        a = (x[None,i:j]-px)/w
        b = (y[k:l,None]-py)/w
        strike = rng.uniform(-3.14,3.14)
        side = cos(strike)*a+sin(strike)*b
        q = np.hypot(a,b)*(1.+.08*np.sin(side*11.))
        displaced = np.exp(-((q-.59)/.175)**2)
        part = np.maximum(0.,1.+1.9*side)
        h[k:l,i:j] += .028*w*part*displaced
        value[k:l,i:j] += .05*part*displaced - .257*np.exp(-(q/.65)**2)


def _imprints(rocks):
    """Mix half-filled scars and crisp young cups left by small impacts."""
    nx,ny = RES
    x = ORIGIN[0] + (np.arange(nx,dtype='f')+.5)*STEP
    y = ORIGIN[1] + (np.arange(ny,dtype='f')+.5)*STEP
    age = np.random.default_rng(IMPACT_SEED)
    h = np.zeros((ny,nx), 'f')
    value = np.zeros_like(h)
    # Isolated scars across the bed, less intact at the fresh inner wall.
    for count, lo, hi in IMPRINTS:
        events = age.random((count,10))
        for i,j,k,s,rot,stretch,a,b,p,t in events:
            u = int(nx*i)
            v = int(ny*j)
            r = lo + (hi-lo)*k**1.6
            m = int(np.ceil(1.9*r/STEP))
            if min(u,nx-u,v,ny-v) <= m:
                continue
            d = np.hypot(x[u]-base.WEST[0],y[v]-base.WEST[1])
            if (d<90 and t<.8) or (90.<d<182. and t<.53):
                continue
            # Ellipticity and asymmetric depth of the blown-over crown.
            dx = (x[None,u-m:u+m+1]-x[u]+(a-.5)*STEP)/r
            dy = (y[v-m:v+m+1,None]-y[v]+(b-.5)*STEP)/r
            ca,sa = cos(6.283*rot),sin(6.283*rot)
            axis = ca*dx + sa*dy
            cross = (sa*dx-ca*dy)*(.94+.34*stretch)
            rho = np.hypot(axis,cross)*(1.+.068*np.sin(5.*axis)*np.sin(2.4*cross+p*5.))
            bed = np.maximum(1.-rho*rho,0.)**(1.28+.48*a)
            rim = np.exp(-((rho-1.033)/(.32-.11*s))**2)
            dz = r*(.042+.19*s**2.)
            lip = rim*(.07+.12*p)*np.maximum(0.,1.+.47*axis)
            window = np.s_[v-m:v+m+1,u-m:u+m+1]
            h[window] += dz*(lip-bed)
            value[window] += (.026+.184*s)*rim*(.57+.42*axis)-.05*bed

    # Grain is coarsest on the broken shoulder. Variance falls off towards
    # the undisturbed plain and in the slip fans at the bottom of the wall.
    r = np.hypot(y[:,None]-base.WEST[1], x[None,:]-base.WEST[0])
    coarse = np.exp(-((r-WEST_R)/83.)**2)
    t = (_fade(0.,38.,x[None,:]-ORIGIN[0])*_fade(0.,38.,x[-1]-x[None,:])
         *_fade(0.,29.,y[:,None]-y[0])*_fade(0.,29.,y[-1]-y[:,None]))
    grain = age.standard_normal(h.shape,dtype='f')
    broad = grain.copy()
    for _ in range(2):
        for axis in (0,1):
            broad = (np.roll(broad,1,axis)+2.*broad+np.roll(broad,-1,axis))*.25
    h += (grain*.00145+broad*.009)*(.72+.86*coarse)
    value += (grain*.033+broad*.119)*(.6+.76*coarse)
    del grain,broad,coarse,r
    _fine_fans(x,y,h,value,age)
    _sockets(x,y,h,value,rocks,age)
    return _encode(h,value,STEP,t)


def _encode(h,value,step,t):
    ny,nx = h.shape
    dy,dx = np.gradient(h,step)
    rgba = np.empty((ny,nx,4),'f')
    rgba[:,:,0] = 128./255.-dx*t
    rgba[:,:,1] = 128./255.-dy*t
    rgba[:,:,2] = 128./255.+.61*t*value
    rgba[:,:,3] = 1.
    np.clip(rgba,0.,1.,out=rgba)
    return rgba


# The last 300 m east of touchdown are close enough in S5 to separate
# individual chipped rims from the finer aggregate in the shared shader.
PLAIN_ORIGIN = (55.35,-143.)
PLAIN_RES = (3200,2304)
PLAIN_STEP = .09
PLAIN_SEED = 110704
OUTER_ORIGIN = (-243.,-115.)
OUTER_RES = (2048,2560)


def _pass_imprints(bed,outer=False):
    """Between the two big craters. Low old saucers and interrupted strings
    of much smaller pits. Local slope and grey, never pre-lit shading.
    """
    nx,ny = OUTER_RES if outer else PLAIN_RES
    origin = OUTER_ORIGIN if outer else PLAIN_ORIGIN
    x = origin[0] + (np.arange(nx,dtype='f')+.5)*PLAIN_STEP
    y = origin[1] + (np.arange(ny,dtype='f')+.5)*PLAIN_STEP
    h = np.zeros((ny,nx),'f')
    value = np.zeros_like(h)
    rng = np.random.default_rng(PLAIN_SEED+int(outer))
    u = rng.uniform
    lx,ly = base.LITTLE_WEST[:2]
    impacts = 0

    def print_cup(px,py,r,depth):
        nonlocal impacts
        i,j = np.searchsorted(x,(px-1.78*r,px+1.78*r))
        k,l = np.searchsorted(y,(py-1.78*r,py+1.78*r))
        if j-i < 4 or l-k < 4:
            return
        a = (x[None,i:j]-px)/r
        b = (y[k:l,None]-py)/r
        phi = np.arctan2(b,a)
        ph = u(-3.14,3.14)
        ragged = .047*np.sin(3*phi-ph)+.032*np.cos(8*phi+ph)
        rho = np.hypot(a,b*u(.82,1.23))*(1.+ragged)
        depth *= u(.6,1.2)
        bowl = np.maximum(0.,1.-rho*rho)**u(1.19,1.9)
        edge = np.exp(-((rho-1.06)/u(.185,.37))**2)
        gap = np.maximum(.03,.93+.78*np.sin(phi+ph)+4.2*ragged)
        # Several generations of grey ejecta. A worn crown may only
        # survive on one side. Fresh cups expose lighter broken material.
        h[k:l,i:j] += r*depth*(u(.072,.23)*edge*gap - bowl)
        value[k:l,i:j] += depth*(.74*gap*edge-u(.10,.77)*bowl)
        impacts += 1

    for count,lo,hi in ((83,1.9,4.6),(1190,.52,1.8),(5470,.18,.60)):
        for px,py,d,s in rng.random((count,4)):
            px = x[0]+px*(x[-1]-x[0])
            py = y[0]+py*(y[-1]-y[0])
            r = lo + (hi-lo)*d*d
            if np.hypot(px-lx,py-ly)<20.+r:
                continue
            print_cup(px,py,r,.024+.158*s**2.7)
    if outer:
        # The shallow, older imprints on the approaches to the opening
        # between ejecta rays. Low relief, no new silhouettes by the LM.
        silt = rng.standard_normal(h.shape,dtype='f')
        for axis in (1,0,1,0):
            silt = (np.roll(silt,1,axis)+2.*silt+np.roll(silt,-1,axis))*.25
        h += .0118*silt
        value += .275*silt
        for pitch,amount in ((7.53,.103),(1.17,.077),(.39,.071)):
            value += amount*_scatter_noise(x[None,:],y[:,None],pitch,PLAIN_SEED+int(pitch*100))
        alpha = (_fade(x[0],x[0]+42.,x[None,:])*_fade(x[-1],x[-1]-14.,x[None,:])
                 *_fade(y[0],y[0]+30.,y[:,None])*_fade(y[-1],y[-1]-28.,y[:,None]))
        print('MARE outer worn impacts',impacts)
        return _encode(h,value,PLAIN_STEP,.94*alpha)

    # Secondary pit trains. Off-line satellites, gaps, overlapping pairs
    # and progressively smaller fragments along each oblique scatter.
    for _ in range(52):
        cx,cy = u(81.,326.),u(-121.,46.)
        theta = u(-.49,.91)
        reach = u(4.,19.)
        for _ in range(rng.integers(5,26)):
            t = rng.random()
            px = cx+t*reach*cos(theta)+rng.normal(0,.36)
            py = cy+t*reach*sin(theta)+rng.normal(0,.78+t*1.8)
            if np.hypot(px-lx,py-ly)>22.:
                print_cup(px,py,u(.17,.82)*(1.-.49*t),u(.058,.193))
    # The lofted wall of Little West, most worn near the bottom. Keep its
    # silhouette, raking shadows and the actual seating of the bed intact.
    for _ in range(222):
        a = u(-3.14,3.14)
        r = u(11.,23.)
        print_cup(lx+r*cos(a),ly+r*sin(a),u(.16,.57),u(.046,.173))
    i,j = np.searchsorted(x,(lx-26.,lx+26.))
    k,l = np.searchsorted(y,(ly-26.,ly+26.))
    dx,dy = x[None,i:j]-lx,y[k:l,None]-ly
    q = np.hypot(dx,dy)
    rim = _fade(7.,16.,q)*_fade(25.,19.,q)
    steps = _scatter_noise(dx,dy,1.52,PLAIN_SEED+1)
    chips = _scatter_noise(dx,dy,.41,PLAIN_SEED+2)
    grit = _scatter_noise(dx,dy,.19,PLAIN_SEED+3)
    h[k:l,i:j] += rim*(.037*steps+.014*chips+.0047*grit)
    value[k:l,i:j] += rim*(.113*chips+.136*grit)
    _sockets(x,y,h,value,bed,rng)
    # Sparse smooth runs amongst the coarser portions. Blend out before
    # the shared clearing. In particular the J camera sees no changed soil.
    grain = rng.standard_normal(h.shape,dtype='f')
    coarse = grain.copy()
    for axis in (1,0,0,1,0,1,1,0):
        coarse = (np.roll(coarse,1,axis)+2.*coarse+np.roll(coarse,-1,axis))*.25
    h += .00092*grain+.009*coarse
    value += .032*grain+.205*coarse
    alpha = (_fade(x[0],x[0]+9.,x[None,:])*_fade(x[-1],x[-1]-23.,x[None,:])
             *_fade(y[0],y[0]+29.,y[:,None])*_fade(y[-1],y[-1]-16.,y[:,None]))
    print('MARE imprints in pass',impacts)
    return _encode(h,value,PLAIN_STEP,alpha)


def _slope_sheet(tr, rgba, step, origin, label, row):
    """Store slopes and albedo in a packed linear map with a neutral border."""
    import bpy
    ny,nx = rgba.shape[:2]
    sheet = bpy.data.images.new(PREFIX+'.'+label,width=nx,height=ny,alpha=False)
    sheet.colorspace_settings.name='Non-Color'
    sheet.pixels.foreach_set(rgba.ravel())
    del rgba
    sheet.update()
    sheet.pack()
    add, connect = tr.nodes.new, tr.links.new
    tex = next(n for n in tr.nodes if n.type == 'TEX_COORD')
    uv = add('ShaderNodeVectorMath')
    uv.label = label+'  |  site metres'
    uv.operation = 'MULTIPLY_ADD'
    uv.location = (-1302,row)
    connect(tex.outputs['Object'],uv.inputs[0])
    uv.inputs[1].default_value = (1./(step*nx),1./(step*ny),0.)
    uv.inputs[2].default_value = (-origin[0]/(step*nx),-origin[1]/(step*ny),0.)
    surface = add('ShaderNodeTexImage')
    surface.location = (-1076,row)
    surface.image = sheet
    surface.extension = 'EXTEND'
    connect(uv.outputs['Vector'],surface.inputs['Vector'])
    decoded = add('ShaderNodeVectorMath')
    decoded.location = (-748,row)
    decoded.operation = 'SUBTRACT'
    decoded.inputs[1].default_value = (128./255.,)*3
    connect(surface.outputs['Color'],decoded.inputs[0])
    return decoded.outputs[0]


def _pockmarks(ground, rocks, bed, factor):
    tr = ground.active_material.node_tree
    add, connect = tr.nodes.new, tr.links.new
    west = _slope_sheet(tr,_imprints(rocks),STEP,ORIGIN,'Secondary impacts',-2075)
    plain = _slope_sheet(tr,_pass_imprints(bed),PLAIN_STEP,PLAIN_ORIGIN,
                         'Old ejecta',-2510)
    # Low-angle view of the western fines washes out as the projected
    # width of each scar shrinks. Evaluate the emergence angle in site
    # space. Full attenuation by 12 degrees preserves the J view. Only
    # the extra microrelief is filtered, never the phase law or shadows.
    outer = _slope_sheet(tr,_pass_imprints(None,outer=True),PLAIN_STEP,
                         OUTER_ORIGIN,'West of the clearing',-2980)
    geo = next(n for n in tr.nodes if n.type=='NEW_GEOMETRY')
    local = add('ShaderNodeVectorTransform')
    local.vector_type = 'VECTOR'
    local.convert_from,local.convert_to = 'WORLD','OBJECT'
    local.location = (-1350,-3430)
    connect(geo.outputs['Incoming'],local.inputs[0])
    xyz = add('ShaderNodeSeparateXYZ')
    xyz.location = (-1115,-3430)
    connect(local.outputs[0],xyz.inputs[0])
    strength = add('ShaderNodeMapRange')
    strength.interpolation_type = 'SMOOTHSTEP'
    strength.location = (-908,-3430)
    strength.inputs['From Min'].default_value = .213
    strength.inputs['From Max'].default_value = .307
    connect(xyz.outputs['Z'],strength.inputs['Value'])
    filtered = add('ShaderNodeVectorMath')
    filtered.operation = 'SCALE'
    filtered.location = (-528,-2878)
    connect(outer,filtered.inputs[0])
    connect(strength.outputs[0],filtered.inputs['Scale'])
    either = add('ShaderNodeVectorMath')
    either.operation = 'ADD'
    either.location = (-500,-2420)
    connect(filtered.outputs[0],either.inputs[0])
    connect(plain,either.inputs[1])
    decoded = add('ShaderNodeVectorMath')
    decoded.operation = 'ADD'
    decoded.location = (-715,-1860)
    connect(west,decoded.inputs[0])
    connect(either.outputs[0],decoded.inputs[1])
    slopes = add('ShaderNodeVectorMath')
    slopes.location = (-520,-1930)
    slopes.operation = 'MULTIPLY'
    slopes.inputs[1].default_value = (GRAIN_SLOPE,GRAIN_SLOPE,0.)
    connect(decoded.outputs[0],slopes.inputs[0])
    convert = add('ShaderNodeVectorTransform')
    convert.vector_type = 'VECTOR'
    convert.convert_from, convert.convert_to = 'OBJECT','WORLD'
    convert.location = (-271,-1930)
    connect(slopes.outputs[0],convert.inputs[0])
    bs = tr.nodes['Principled BSDF']
    n = bs.inputs['Normal']
    tilt = add('ShaderNodeVectorMath')
    tilt.label = 'Eastern field slopes'
    tilt.operation = 'ADD'
    tilt.location = (284,-1376)
    connect(n.links[0].from_socket,tilt.inputs[0])
    connect(convert.outputs[0],tilt.inputs[1])
    normal = add('ShaderNodeVectorMath')
    normal.operation = 'NORMALIZE'
    normal.location = (517,-1376)
    connect(tilt.outputs[0],normal.inputs[0])
    connect(normal.outputs[0],n)
    exposure = add('ShaderNodeSeparateXYZ')
    exposure.location = (-437,974)
    connect(decoded.outputs[0],exposure.inputs[0])
    adjust = add('ShaderNodeMath')
    adjust.operation = 'MULTIPLY_ADD'
    adjust.location = (-196,974)
    connect(exposure.outputs['Z'],adjust.inputs[0])
    adjust.inputs[1].default_value = GRAIN_VALUE/.61
    adjust.inputs[2].default_value = 1.
    both = add('ShaderNodeMath')
    both.operation = 'MULTIPLY'
    both.location = (105,931)
    connect(factor.links[0].from_socket,both.inputs[0])
    connect(adjust.outputs[0],both.inputs[1])
    connect(both.outputs[0],factor)


def _little_grain(ground, factor):
    """Resolve the grey variation in fines inside the 40 m bowl only.
    No change to facet normals, phase, heights, contact or named stones.
    """
    mat = ground.active_material
    tr = mat.node_tree
    add, wire = tr.nodes.new, tr.links.new
    coord = next(node for node in tr.nodes if node.type=='TEX_COORD').outputs['Object']
    dist = add('ShaderNodeVectorMath')
    dist.location = (-1160,1300)
    dist.operation = 'DISTANCE'
    wire(coord, dist.inputs[0])
    x, y, diameter, depth = base.LITTLE_WEST
    dist.inputs[1].default_value = (x,y,-depth*.58)
    mask = add('ShaderNodeMapRange')
    mask.location = (-941,1300)
    mask.interpolation_type = 'SMOOTHSTEP'
    wire(dist.outputs['Value'], mask.inputs['Value'])
    mask.inputs['From Min'].default_value = diameter*.30
    mask.inputs['From Max'].default_value = x-base.CLEAR_RADIUS-.45
    mask.inputs['To Min'].default_value = 1.
    mask.inputs['To Max'].default_value = 0.
    # Sample the shared aggregate once across the bowl. Its mean is .5053.
    grain = shared._detail_map(mat,PREFIX,'moon_macro_01','disp.png',
                               coord,40.083,(-1110,1880))
    delta = add('ShaderNodeMath')
    delta.operation = 'MULTIPLY_ADD'
    delta.location = (-742,1880)
    wire(grain,delta.inputs[0])
    delta.inputs[1].default_value = LITTLE_CONTRAST
    delta.inputs[2].default_value = -.5053*LITTLE_CONTRAST
    tint = add('ShaderNodeMath')
    tint.label = 'Little West  |  fines'
    tint.operation = 'MULTIPLY_ADD'
    tint.location = (-470,1602)
    wire(delta.outputs[0],tint.inputs[0])
    wire(mask.outputs[0],tint.inputs[1])
    tint.inputs[2].default_value = 1.
    mult = add('ShaderNodeMath')
    mult.operation = 'MULTIPLY'
    mult.location = (189,1236)
    wire(tint.outputs[0],mult.inputs[0])
    wire(factor.links[0].from_socket,mult.inputs[1])
    wire(mult.outputs[0],factor)


def _site_materials(ground):
    """Apply the LM-to-site direction correction once per shared shader."""
    materials = {obj.active_material for obj in (ground, *ground.children)}
    for mat in materials:
        base.orient_fines(mat)
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and not node.image.packed_file:
                node.image.pack()


def _check_sight(ground):
    """Optical check in metres from the eye, without the cabin or proxies."""
    attitude = Euler(base.WEST_ROT).to_matrix()
    eye = Vector(base.WEST_POS) + attitude @ Vector(base.LM_EYE)
    angle = radians(SIGHT_DEG)
    ray = attitude @ Vector((0., -cos(angle), -sin(angle)))
    field = _field(ground)
    ok, hit, _, face = field.ray_cast(eye, ray)
    error = (hit - Vector(base.AIM_HIT)).length if ok else float('inf')
    print(f'MARE I{base.WEST_FRAME}: {field.name} polygon {face}, '
          f'offset from AIM_HIT {error:.5f} m')
    return face if error < .002 else None


def build():
    """Assemble one shared ground, its two materials and the additional talus."""
    with base.collection('MARE'):
        ground = shared.tranquility(PREFIX, stones=True)
        ground.parent = base.site()
        factor = _relief(ground)
        _break_bed(_field(ground).data)
        face = _check_sight(ground)
        blocks, bed = _shade_rock(ground, face)
        bank = _talus(ground)
        _pockmarks(ground, np.vstack((blocks,bank)), bed, factor)
        _little_grain(ground, factor)
        _site_materials(ground)
