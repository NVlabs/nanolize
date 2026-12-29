"""One valley on the Moon   |   H225–420, 24 fps

A correction in the damped IAP mount. At C3 the aim almost holds still.
The point then slips towards its position in the 830 mm view.
"""
from math import cos, pi
import bpy
import bmesh
import numpy as np
from mathutils import Vector
import base
import filmlook


# On the same 36 mm gate, match a fourfold change of scale at the cut.
FOCAL = 3320.
# Contact in gate fractions from top left, then velocity in pixels per frame
# at 4K. Track past the cuts to preserve the shutter exposure on both sides.
GUIDE = (
    (-12, .5586, .5790, -1.89, -.30),
    (  1, .5515, .5770, -2.17, -.36),
    ( 36, .5317, .5696, -1.40, -.32),
    ( 57, .5280, .5684,  -.20,  .03),
    ( 98, .5125, .5740, -2.45,  .71),
    (141, .4790, .5940, -3.34, 1.40),
    (196, .4371, .6241, -2.37,  .65),
    (208, .4300, .6271, -2.18,  .44),
)
# Slight residual drift of the guided image, largely vertical. About one
# arcsecond at most. The two long settles straddle first light and the cut.
RESIDUAL = (
    (-12, -.8, -1.1), (8, .52, .92), (24, -.76, 1.6), (35, .18, -.32),
    (54, 0., 0.), (65, -.06, .09), (78, .64, -.83), (88, .21, -.34),
    (108, -.61, .67), (119, -.24, .36), (137, .32, -1.42),
    (156, -.53, .48), (168, -.39, .32), (178, .22, -.65),
    (193, 0., 0.), (208, 0., 0.),
)


def _pin(f):
    # A Hermite spline in the image plane keeps the actual contact speed
    # smooth even though the axis is almost vertical in aircraft space.
    a, b = next((a,b) for a,b in zip(GUIDE, GUIDE[1:]) if a[0] <= f <= b[0])
    i, j = next((i,j) for i,j in zip(RESIDUAL, RESIDUAL[1:]) if i[0] <= f <= j[0])
    w = .5 - .5*cos(pi*(f-i[0])/(j[0]-i[0]))
    length = b[0]-a[0]
    t = (f-a[0])/length
    mix = t*t*(3.-2.*t)
    for k, dim in enumerate(base.RESOLUTION, 1):
        v = (1.-t)*a[k+2] - t*b[k+2]
        offset = (1.-w)*i[k] + w*j[k]
        yield (1.-mix)*a[k] + mix*b[k] + (length*t*(1.-t)*v + offset)/dim


def _follow(cam):
    # Stay registered to the sky basis. The mount translates with the
    # aeroplane and the solar layer follows via its original constraint.
    cam.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    cam.location = base.world(base.IAP)
    d = cam.data
    d.lens = FOCAL
    d.dof.focus_object = None
    d.dof.focus_distance = base.SKY_D
    d.dof.use_dof = True
    d.dof.aperture_fstop = base.FSTOP['S3']
    target = base.CONTACT_UNIT * base.SOLAR_R - Vector((0,0,base.SKY_D))
    for f in range(GUIDE[0][0], GUIDE[-1][0]+1):
        x, y = _pin(f)
        ray = Vector(((x-.5)*36., (.5-y)*20.25, -d.lens))
        cam.rotation_quaternion = base.Q @ ray.rotation_difference(target)
        cam.keyframe_insert(data_path='rotation_quaternion', frame=f)
    ad = cam.animation_data
    for fc in base._curves(ad.action, ad.action_slot):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
        fc.update()


def _meter(material, factor):
    mat = bpy.data.materials.get(material)
    if not (mat and mat.use_nodes):
        return
    n = mat.node_tree.nodes.get('LOOK_meter')
    if n and not n.inputs[1].is_linked:
        n.inputs[1].default_value *= factor


def _field(mesh, name=None):
    xyz = np.empty((len(mesh.vertices), 3), 'f')
    if name is None:
        mesh.vertices.foreach_get('co', xyz.ravel())
    else:
        mesh.attributes[name].data.foreach_get('vector', xyz.ravel())
    return xyz


def _store(mesh, name, xyz):
    mesh.attributes[name].data.foreach_set('vector', np.asarray(xyz, 'f').ravel())


def _smooth(v):
    v = np.clip(v, 0., 1.)
    return v*v*(3.-2.*v)


def _hydrogen(field, theta, h):
    """Resolve the low, optically thick layer under CORONA's tall spicules.
    Heights here are projected 4K pixels above the *solar* photosphere.
    Only the actual, moving lunar terrain cuts this field off.
    """
    scale = FOCAL * base.RESOLUTION[0]/36. * base.SOLAR_R/base.SKY_D
    x, z = theta*scale, h*scale
    def gauss(v):
        return np.exp(-v*v)

    # Absorption fluctuates along the bed, just under the taller wisps.
    # Its central 3 px survive the low passes. Allow the higher hills to
    # interrupt the ends, and let the existing white-light wash expose it.
    crest = (4.95 + .56*np.sin(x/24.) + .34*np.sin(x/7.3+.62)
             + .25*np.sin(x/3.7) + .58*gauss((x+222)/57.))
    bed = _smooth((crest+1.4-z)/2.9)*_smooth((560.-abs(x))/188.)
    bed *= .86+.082*np.sin(x/17.+.6)*np.cos(x/11.)

    # Faint sheared loops above the existing pair of active regions. Each
    # is visible through the original forest, and tapers into the continuum.
    cloud = np.zeros_like(bed)
    for foot, width, top, lean, weight in (
            (-164., 28., 29., .27, .75), (-160., 20., 22., .35, .48),
            (231., 38., 25., -.68, .45), (229., 23., 19., -.61, .20),
            (314., 12., 16., .48, .39), (-392., 18., 18., .19, .47)):
        u = (x-foot-lean*z)/width
        curve = top*(1.-u**2) + 2.6*u + .97*np.sin(5.*u+foot)
        v = (z-curve)/np.sqrt(1.+(2.*u*top/width)**2)
        thread = gauss(v/1.6) + .32*gauss((v-3.+2.*u)/1.3) + .31*gauss(v/4.7)
        cloud += weight*thread*gauss((u+.31)/.92)*(.73+.22*np.sin(.41*x+.1*z))
    # Above the short spur the low plume splits and spills back towards
    # the equator. The second thread only catches light around its apex.
    u = (x+153.+.43*z-.026*z*z)/29.
    trace = z-31.8+6.*u+12.*u**2+1.1*np.cos(5.*u)
    curl = (gauss(trace/1.65)+.53*gauss((trace-3.1+2.*u)/1.23))
    cloud += .82*curl*gauss((u+.29)/.61)*(.65+.35*np.sin(.39*x-.27*z))
    mix = 1. - (1.-bed)*np.exp(-1.48*cloud)
    colour = (.51+.11*np.sin(x/13.+.25*z)+.23*cloud)[...,None]*[1.,.019,.123]
    field += (colour-field)*mix[...,None]
    # Integrate about one arcsecond along the tangent. Preserve the finely
    # cut lunar silhouette and avoid smoothing the white-light filaments.
    low = _smooth((50.-z)/15.)*_smooth((670.-abs(x))/135.)
    blurred = .36*field
    for shift, w in ((1,.238),(2,.082)):
        blurred += w*(np.roll(field,shift,axis=1)+np.roll(field,-shift,axis=1))
    field += (blurred-field)*low[...,None]


def _plumes(theta,height):
    """Small, unresolved bundles in projection across the open field.

    Angular separation changes as one group fans out and others gather.
    The two flanks of each sheet have unequal optical depth. The pitch
    of the polar grid near contact is 0.83 pixel on this negative.
    """
    rng = np.random.default_rng(376281)
    density = np.zeros((height.size,theta.size),'f')
    for base_angle, spread, lean, bend, reach, count in (
        (-1.095,.067,-.02,.28,.37,8), (-.987,.024,-.19,.05,.48,12),
        (-.921,.049,-.26,.22,.41,6), (-.752,.033,-.05,.32,.27,6),
        (-.692,.053,-.24,.34,.47,14), (-.542,.018,-.12,-.33,.55,9),
        (-.438,.023,-.36,.44,.46,7), (-.323,.032,-.18,-.31,.44,11),
        (-.191,.034,-.13,-.30,.20,7), (-.11,.017,-.21,.20,.27,5),
        (.063,.018,-.26,.07,.24,8), (.241,.031,-.17,.16,.39,5),
        (.386,.048,-.08,-.18,.53,10), (.628,.065,.05,.33,.51,8),
        (.777,.029,.09,.36,.72,12), (.89,.081,.25,-.24,.66,5)):
        for _ in range(count):
            a = base_angle + rng.normal(0,spread*.7)
            length = reach*rng.uniform(.47,1.24)
            stop = np.searchsorted(height[:,0],length)
            r = height[:stop]
            slope = lean + rng.normal(0,.038)
            shear = bend + rng.normal(0,.083)
            axis = a + r*(slope+shear*r)/(1.+.73*r)
            first,last = np.searchsorted(theta,[axis.min()-.055,axis.max()+.055])
            width = rng.uniform(.0009,.0026)*(1.+r*rng.uniform(-.56,3.6))
            phase = (theta[None,first:last]-axis)/width
            amp = rng.uniform(.16,.46)*rng.choice([1,1,1,-.64])
            fade = _smooth((length-r)/(.74*length))*_smooth((r-.003)/rng.uniform(.033,.14))
            core = np.exp(-phase*phase) - .36*np.exp(-((phase+2.5)/1.6)**2)
            density[:stop,first:last] += amp*fade*core
    return np.exp(.61*np.tanh(density/.61))


def _rays(corona):
    # Correct the locally sampled densities once. The result stays attached
    # to the original north-up mesh as the lens follows the limb.
    import region_corona as rc
    im = bpy.data.images['CORONA_Density']
    w,h = im.size
    tex = np.empty((h,w,4),'f')
    im.pixels.foreach_get(tex.ravel())
    low,high = np.log1p(np.array([rc.INNER_H,rc.OUTER_H])/rc.SCALE_H)
    height = rc.SCALE_H * np.expm1(np.linspace(low,high,h,dtype='f')[:,None])
    angle = (np.arange(w,dtype='f')-rc.GUARD)*(2.*pi/rc.NA)-rc.C3
    zone = slice(np.searchsorted(angle,-.46),np.searchsorted(angle,.46))
    rows = slice(0,np.searchsorted(height[:,0],.035))
    _hydrogen(tex[rows,zone,:3],angle[None,zone],height[rows])

    # Unequal divergence of the low western sheets. Keep every foot fixed,
    # stretch the thin upper parts of groups, open gaps between neighbours.
    a = (angle[None,:]+pi)%(2*pi)-pi
    bend = _smooth((-.24-a)/.37)*_smooth((a+1.71)/.42)
    above = _smooth((height-.024)/.18)
    curve = (.0077*np.sin(17*a+height*5.2) + .0038*np.sin(42*a-height*4.3)
             + .0012*np.sin(79*a+.93))
    pool = tex[:,rc.GUARD:rc.GUARD+rc.NA,0]
    rays = tex[:,:,:3]
    for i in range(0,h,24):
        b = slice(i,i+24)
        shift = bend*above[b]*curve[b]*(rc.NA/(2*pi))
        pos = np.arange(w)[None,:]-rc.GUARD+shift
        j = np.floor(pos).astype('i')
        t = pos-j
        k = np.arange(i,min(h,i+24))[:,None]
        p = (1.-t)*pool[k,j%rc.NA]+t*pool[k,(j+1)%rc.NA]
        p = np.maximum(p,.02)**(1.23+.13*bend)
        strength = _smooth((height[b]-.022)/.043)
        rays[b] += (p[...,None]-rays[b])*strength[...,None]
    # These sheets cross the polar seam. Extend the exact two guard
    # intervals before interpolating so no radial line appears in the fan.
    order = np.argsort(a[0,rc.GUARD:-rc.GUARD])+rc.GUARD
    rays[:,order] *= _plumes(a[0,order],height)[...,None]
    rays[:,:rc.GUARD] = rays[:,rc.NA:rc.NA+rc.GUARD]
    rays[:,-rc.GUARD:] = rays[:,rc.GUARD:2*rc.GUARD]
    im.pixels.foreach_set(tex.ravel())
    im.update()
    im.pack()

    mesh = corona.data
    x,y,_ = _field(mesh).T
    a = np.arctan2(y,x)-rc.C3
    r = np.hypot(x,y)
    # Let two long polar fans run into the quiet right side. Keep the
    # dark lane between them, and reduce the broad left foot.
    outer = _smooth((r-1.09)/.48)
    reach = (.88 + 1.20*np.exp(-((a-.55+.09*(r-1.))/.103)**2)
             + 1.55*np.exp(-((a-.79-.25*(r-1.))/.080)**2))
    weight = 1. + reach*_smooth((a-.19)/.43)*outer
    weight *= 1. - .17*np.exp(-((a+.71)/.50)**2-((r-1.07)/.29)**2)
    for name in (base.SUN+'.radiance', 'CORONA_Continuum'):
        _store(mesh,name,_field(mesh,name)*weight[:,None])


def _separate_inner(ob, name, radius, limit):
    """Separate the package's resolved field from the broad shared veil.

    Cut along an existing ring. Both edges have identical corner samples,
    projection, parent and material, with no doubled surface at the join.
    """
    radii = np.linalg.norm(_field(ob.data), axis=1)
    seam = radii[np.argmin(abs(radii-radius))]
    inner = ob.copy()
    inner.name = name
    inner.data = bpy.data.meshes.new(name)
    inner.data.materials.append(ob.active_material)
    bpy.data.collections[name.split('_')[0]].objects.link(inner)
    for target, remove in ((inner, radii > seam + 1.e-5),
                           (ob, (radii < seam - 1.e-5) | (radii > limit))):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        drop = [bm.verts[int(k)] for k in np.flatnonzero(remove)]
        bmesh.ops.delete(bm, geom=drop, context='VERTS')
        bm.to_mesh(target.data)
        bm.free()
        target.data.update()


def _optical_layers():
    # The original transparent contact swathe covered the whole 36 mm gate
    # out to 3 R. Feather off the negligible far tail, keeping the PSF and
    # the atmospheric veil on their shared Bead exposure. Outside the veil
    # the camera can now see the coronal and lunar surfaces directly.
    flash = bpy.data.objects[base.CONTACT_MAT]
    corona = bpy.data.objects[base.SUN+'.corona']
    if 'CORONA_Density' in bpy.data.images and 'CORONA_Continuum' in corona.data.attributes:
        _rays(corona)
        _separate_inner(corona, 'CORONA_Inner rays and hydrogen', 1.36, 8.01)
    mesh = flash.data
    if 'VALLEY_Wings' not in mesh.attributes:
        return
    x,y,_ = _field(mesh).T
    radius = np.hypot(x,y)
    taper = _smooth((.625-radius)/.315)[:,None]
    # Keep the unresolved peak. Tighten the diffuse light beside it and
    # let the red shoulder outlast the green one by a few arcseconds.
    edge = _smooth((radius-.0024)/.011)[:,None]
    warmth = np.exp(-((radius-.049)/.059)**2)[:,None]
    scale = (1.-edge*.49) * (1.+warmth*[.36,.038,-.068])
    # Retain the measured, asymmetric diffraction maxima through the
    # falloff. Compare each radial sample to a small arc at the same
    # radius, so the pupil's actual fine structure supplies the peaks.
    psf = _field(mesh,base.SUN+'.radiance')+.53*_field(mesh,'VALLEY_Wings')
    rings = psf[1:,1].reshape(-1,512)
    floor = sum(np.roll(rings,k,axis=1) for k in range(-16,17,2))/17.
    edges = np.clip((rings-floor)/(floor+.003),-.44,1.4)
    accent = _smooth((radius-.007)/.015)*_smooth((.154-radius)/.065)
    scale[1:] *= (1.+.64*edges.ravel()*accent[1:])[:,None]
    for name in (base.SUN+'.radiance', 'VALLEY_Wings'):
        _store(mesh, name, _field(mesh,name)*taper*scale)

    # The first gate also grazes the tips of the next two ridges. Transfer
    # a little of their pinhole flux into that gate's late opening. The
    # three existing gates still determine when the full slits appear.
    pin = _field(mesh,base.SUN+'.valleys')
    slope = _field(mesh,'VALLEY_Slopes')
    for ch, amount in ((1,.44), (2,.91*_smooth((.115-radius)/.038))):
        first = amount*pin[:,ch]
        slope[:,0] += first
        pin[:,ch] -= first
    _store(mesh,base.SUN+'.valleys',pin)
    _store(mesh,'VALLEY_Slopes',slope)
    # Remove the unused 830 mm branch for this insert only.
    tree = flash.active_material.node_tree
    for k in range(5):
        mix = tree.nodes['VALLEY_Lens_'+str(k)]
        src = mix.inputs[4].links[0].from_socket
        for wire in list(mix.outputs[1].links):
            tree.links.new(src, wire.to_socket)
    _separate_inner(flash, 'VALLEY_Resolved openings', .235, .69)


def _flash():
    # Let the tiny first opening expose fully. The look's shoulder rolls
    # this extra gain off over a longer interval as the five others open.
    # Nothing here changes Bead, the gates or the flash colour.
    m = bpy.data.materials.get(base.CONTACT_MAT)
    if m and m.use_nodes:
        roll = m.node_tree.nodes.get('LOOK_Flash shoulder')
        if roll and roll.type == 'MAP_RANGE':
            roll.inputs['From Max'].default_value = .61
            roll.inputs['To Min'].default_value = 2.68


def _line():
    # A colour exposure for the bright continuum would lose the thin line
    # at 656 nm. Give the excess red of the hydrogen a separate sensitivity.
    # Sample downstream of CORONA's own local wash, ahead of the white tint.
    m = bpy.data.materials.get(base.SUN+'.corona')
    if not (m and m.use_nodes):
        return
    tree = m.node_tree
    tint = tree.nodes.get('LOOK_White light')
    if tint and tint.inputs[0].is_linked:
        tint.inputs[1].default_value = (.868, .945, 1.058)
        src = tint.inputs[0].links[0].from_socket
        link = tree.links.new

        def operation(name, op, x, y):
            n = tree.nodes.new('ShaderNodeMath' if op == 'MAXIMUM'
                               else 'ShaderNodeVectorMath')
            n.operation = op
            n.name = n.label = 'S3_' + name
            n.location = x,y
            return n

        red = operation('Line excess', 'DOT_PRODUCT', -740, 840)
        link(src, red.inputs[0])
        red.inputs[1].default_value = (1., -1.1, 0.)
        line = operation('Hydrogen', 'MAXIMUM', -550, 840)
        link(red.outputs['Value'], line.inputs[0])
        line.inputs[1].default_value = 0.
        stock = operation('Red response', 'SCALE', -360, 840)
        stock.inputs[0].default_value = (1.91, .018, .157)
        link(line.outputs[0], stock.inputs['Scale'])
        joined = operation('Colour print', 'ADD', -160, 760)
        link(src, joined.inputs[0])
        link(stock.outputs[0], joined.inputs[1])
        link(joined.outputs[0], tint.inputs[0])

    m = bpy.data.materials.get(base.SUN+'.moon')
    if m and m.use_nodes:
        # The very inside of the limb carries the scattered continuum.
        for n in m.node_tree.nodes:
            if n.type == 'EMISSION' and not n.inputs['Strength'].is_linked:
                n.inputs['Strength'].default_value *= .48
        # A very low earthshine gradient. Both edge colour fields share
        # it so that the advancing wash cannot make the black flash.
        mesh = bpy.data.objects[m.name].data
        x,y,_ = _field(mesh).T
        earth = (.5+.34*x-.28*y)[:,None]*[.0054,.0062,.0081]
        for name in (base.SUN+'.radiance', 'H_EdgeColour'):
            if name in mesh.attributes:
                _store(mesh,name,_field(mesh,name)+earth)


def _print(sc):
    # Keep the set's grain, spherical glass and halation. Hold the print
    # black of the exposed Moon near 5–6 with the existing look controls.
    if not sc.use_nodes:
        return
    nodes = sc.node_tree.nodes
    for name, size, strength in (('LOOK_Forward scatter', .435, .188),
                                 ('FILM_lens_halation', .41, .275)):
        glow = nodes.get(name)
        if glow:
            glow.inputs['Size'].default_value = size
            glow.inputs['Strength'].default_value = strength
    pedestal = nodes.get('LOOK_Print black')
    if pedestal:
        ink = pedestal.inputs[2]
        for f in (sc.frame_start, sc.frame_end):
            ink.default_value = (.0124, .0127, .0132, 1.)
            ink.keyframe_insert(data_path='default_value', frame=f)
    fall = nodes.get('FILM_lens_fall')
    if fall:
        fall.inputs[1].default_value = -.27


def _high_field(sc):
    # The entire cone is above 73 degrees. The low layers are all behind
    # the camera and none of the optical layers receives indirect light.
    # Spare Cycles their motion BVHs. Keep the shared sky and its controls.
    for layer in sc.view_layers:
        for child in layer.layer_collection.children:
            if child.name in ('DUNES', 'DUST', 'BANK', 'SILK'):
                child.exclude = True
    # In this field the blend to the high air is exactly one and the
    # additional slant-path reflection is zero. Evaluate that branch only.
    air = bpy.data.node_groups.get('RIM_Tangent light')
    if air and 'RIM_Above the delta' in air.nodes:
        air.links.new(air.nodes['RIM_Above the delta'].outputs[0],
                      air.nodes['RIM_Radiance'].inputs[0])


def apply():
    sc = bpy.context.scene
    _follow(sc.camera)
    filmlook.quality(sc, 'close', threshold=.023)
    # The sightline contains emission and clear transmission only. Keep
    # the fine, sub-pixel openings off the denoiser's smoothing pass.
    sc.cycles.use_denoising = False
    sc.cycles.filter_width = 1.35
    filmlook.motion_blur(sc, .5)
    sc.view_settings.exposure += .49
    _meter(base.SUN+'.corona', .373)
    _meter('LIFE_EMIT_Internal reflection', .94)
    _line()
    _flash()
    _print(sc)
    _optical_layers()
    _high_field(sc)
    sc.frame_set(sc.frame_current)
