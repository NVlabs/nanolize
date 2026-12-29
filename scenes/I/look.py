"""Fort-Lamy, scene I. Light held in the gap, between ground and broken cloud."""
import math
import random
import bpy
import base
import filmlook
import sky
from mathutils import Vector

EXPOSURE = 1.09
CONTRAST = 'AgX - Medium High Contrast'

def _deck(t, d, z, dot, west, clear):
    """An optically thin view of the distant altocumulus in projection.

    Intersect the 4.5 km ceiling over curved ground, then sample through the
    layer at two heights. The edge lit from above shows between darker bases.
    Key the change of origin, in km, so the ceiling goes by at the ground's
    speed. Using the moving frame's actual origin keeps the cut continuous.
    """
    h = base.CEILING * .001
    u = t.math('MAXIMUM',z,0.)
    uz = t.math('SQRT',t.math('MULTIPLY_ADD',u,u,2*h/6371.))
    km = t.math('DIVIDE',2*h,t.math('ADD',uz,u))
    p = t.vmath('MULTIPLY',d,(1.,1.,0.))
    p = t.vmath('SCALE',p,scale=km)
    drift = t.new('ShaderNodeCombineXYZ')
    drift.label = 'Over the NE end   /   km'
    for f in (-1,113,166,201,235,265,311,390):
        off = -.001 * base.field_pos(f)
        for i in (0,1):
            s = drift.inputs[i]
            s.default_value = off[i]
            s.keyframe_insert(data_path='default_value',frame=f)
    nt = t.nt
    for fc in nt.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation='LINEAR'
    base.sync(nt)
    # The field breaks into smaller windrows below a soft, thin veil.
    def sample(q, lower):
        q = t.vmath('ADD',q,drift.outputs[0])
        shelf = t.noise(q,.042,detail=2.6,rough=.52,dims='2D').outputs[0]
        b = t.noise(q,.144,detail=3.5,rough=.56,dims='2D').outputs[0]
        detail = t.noise(t.vmath('MULTIPLY',q,(.92,1.24,1.)),.58,
                         detail=4.5,rough=.6,dims='2D').outputs[0]
        body = t.math('MULTIPLY_ADD',shelf,1.42,b)
        value = t.math('MULTIPLY_ADD',detail,.72,body)
        return t.ramp(value,1.14,1.85 if lower else 1.695)
    far = sample(t.vmath('SCALE',p,scale=1.057),False)
    near = sample(p,True)
    east_limb = t.mix(west,(.306,.324,.331),(.68,.674,.638))
    shade = t.mix(west,(.044,.059,.101),(.133,.169,.235))
    deck = t.mix(far,clear,east_limb)
    deck = t.mix(near,deck,shade)
    # Along grazing rays the layer dissolves into dust. Above it, leave
    # a broad break centred on the actual (partially occulted) solar ray.
    vis = t.ramp(z,.022,.115,.013,.64)
    vis = t.math('MULTIPLY',vis,t.ramp(dot,.835,.976,1.,0.))
    return t.mix(vis,clear,deck)

def _sky(sc):
    # Use the physical calibration and the true bearing. The angular extent is
    # the area-equivalent diameter of the remaining segment of the solar disc.
    old = bpy.data.objects.get('LOOK_Sun')
    if old:
        lamp = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if not lamp.users:
            bpy.data.lights.remove(lamp)
    s = sky.daylight(sc, base.SUN_EL, base.SUN_AZ, altitude_m=base.ALTITUDE,
                     strength=1.37, turbidity=2.8, sun_scale=base.SUN_SCALE,
                     sun_disc=False)
    sun = s['sun']
    sun.name = sun.data.name = 'LOOK_Sun'
    sun.data.angle = math.radians(.524 * math.sqrt(1.-base.MASK))
    sun.data.color = (1., .887, .764)

    w = sc.world
    w.name = 'LOOK_Fort Lamy'
    w.node_tree.nodes.clear()
    t = sky._T(w.node_tree, 'LOOK_Air_')
    d = t.new('ShaderNodeTexCoord').outputs['Generated']
    z = t.sep(d)[2]
    dot = t.vmath('DOT_PRODUCT', d, sky._dir(base.SUN_EL,base.SUN_AZ))
    # Forward scatter through the haze and the bright hole in the western sky.
    west = t.ramp(dot,-.102,.621)
    dust = t.mix(west, (.081,.104,.148), (.629,.55,.449))
    low = t.mix(west, (.009,.025,.056), (.183,.265,.355))
    air = t.mix(t.ramp(z,.055,.62),low,(.036,.088,.201))
    air = t.mix(t.ramp(dot,.72,1.),air,(.83,.83,.81))
    # A faint upper veil above the horizon. More air between us and the
    # distant breaks than between us and the overhead.
    cloudy = _deck(t,d,z,dot,west,air)
    colour = t.mix(t.ramp(z,-.021,.058), dust, cloudy)
    # Long, uneven streaks of light behind the more distant cloud line.
    strand = t.vmath('MULTIPLY',d,(5.2,4.84,14.6))
    veil = t.noise(strand,1.6,detail=5.,rough=.508).outputs[0]
    amount = t.ramp(veil,.28,.67,.131,0.)
    colour = t.mix(amount,colour,(.348,.335,.311))
    lp = t.new('ShaderNodeLightPath')
    scale = t.mix(lp.outputs['Is Diffuse Ray'], (1.,1.,1.), (.69,.898,1.03))
    bg = t.new('ShaderNodeBackground')
    bg.name = 'LOOK_Sky'
    t.link(t.vmath('MULTIPLY',colour,scale),bg.inputs[0])
    out = t.new('ShaderNodeOutputWorld')
    t.link(bg.outputs[0],out.inputs['Surface'])

def _cloud_shadow(sc):
    # Only the portion between the Sun and the field casts a visible shadow.
    # In field coordinates a cloud at (0,0) in the mask shadows the first
    # point of contact. The SUN's own angle supplies the final penumbra.
    name = 'LOOK_Cloud break'
    if name in bpy.data.objects:
        old = bpy.data.objects[name]
        mesh = old.data
        mat = mesh.materials[0]
        bpy.data.objects.remove(old,do_unlink=True)
        if not mesh.users:
            bpy.data.meshes.remove(mesh)
        if not mat.users:
            bpy.data.materials.remove(mat)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-4200,-2400,0),(2300,-2400,0),(2300,2400,0),(-4200,2400,0)],[],[(0,1,2,3)])
    ob = bpy.data.objects.new(name,mesh)
    sc.collection.objects.link(ob)
    ob.parent = base.field()
    u = sky._dir(base.SUN_EL,base.SUN_AZ)
    ob.location = base.level().rotation_euler.to_matrix().transposed() @ (u*base.CEILING/u.z)
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_volume_scatter = ob.visible_transmission = False
    ob.display_type = 'WIRE'
    mat = bpy.data.materials.new(name)
    mesh.materials.append(mat)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    t = sky._T(mat.node_tree,'LOOK_Shade_')
    p = t.new('ShaderNodeTexCoord').outputs['Object']
    x,y,z = t.sep(p)
    small = t.noise(p,.00365,detail=3,rough=.5,dims='2D').outputs[0]
    broad = t.noise(p,.00141,detail=2,rough=.54,dims='2D').outputs[0]
    width = t.mix(t.ramp(y,-10.,30.),(.259,)*3,(.783,)*3)
    dist = t.math('DIVIDE',t.math('ABSOLUTE',y),width)
    dist = t.math('MAXIMUM',dist,t.math('MULTIPLY_ADD',x,1.15,-425.))
    d = t.math('MULTIPLY_ADD',small,-86.,dist)
    opening = t.ramp(d,19.,94.,1.,0.)
    scattered = t.ramp(broad,.359,.724,.016,.586)
    trans = t.mix(opening,scattered,(1.,1.,1.))
    shader = t.new('ShaderNodeBsdfTransparent')
    t.link(trans,shader.inputs[0])
    t.link(shader.outputs[0],t.new('ShaderNodeOutputMaterial').inputs['Surface'])

# Nominal lamp colours in scene-linear values. Keep the variation tied to
# the fitting, even if a new fixture is inserted before it in a later build.
_KELVIN = ((1700,(1.,.172,.009)), (2050,(1.,.24,.025)),
           (2400,(1.,.322,.071)), (3000,(1.,.444,.165)),
           (3500,(1.,.53,.263)), (4200,(1.,.642,.419)),
           (5000,(1.,.779,.62)), (6000,(1.,.913,.84)))

def _balance(pkg, label):
    code = label.lower()
    rng = random.Random('376.I.' + pkg + '.' + code)
    spread = rng.uniform(.69,1.31)
    if 'nav' in code or 'position' in code:
        return None, spread   # retain the coloured filter
    default = dict(NOSE=3200, BAY=3200, VERGE=3000, HORIZON=3000)
    k = default.get(pkg,3000)
    tube = 'fluor' in code or 'tube' in code
    if 'sodium' in code: k = 2050
    elif 'meter' in code: k = 2400
    elif tube: k = 4200
    elif 'landing' in code or 'taxi' in code: k = 3200
    k += rng.uniform(-300.,300.)
    for (a,low),(b,high) in zip(_KELVIN,_KELVIN[1:]):
        if a <= k <= b:
            c = Vector(low).lerp(Vector(high),(k-a)/(b-a))
            if tube: c.y *= rng.uniform(1.025,1.09)
            # The verge fixtures and the distant apron are unlit by day.
            return tuple(c), 0. if pkg in ('VERGE','HORIZON') else spread

def _practicals():
    # No change to the receiver set or the timing of the physical glint.
    fleck = bpy.data.objects.get('BASE_LAMP_Fleck')
    if fleck:
        fleck.data.color = (.87,.964,1.)
        fleck.data.exposure = -.72
    for ob in bpy.data.objects:
        pkg, marker, label = ob.name.partition('_LAMP_')
        if not marker or ob.type != 'LIGHT' or ob == fleck or pkg == 'LOOK':
            continue
        l = ob.data
        if 'LOOK_nominal' not in l:
            l['LOOK_nominal'] = l.energy
        c, gain = _balance(pkg,label)
        if c is not None: l.color = c
        l.energy = gain*l['LOOK_nominal']
        l.cycles.max_bounces = 1

    nav = {base.PREFIX+'.'+k+'light' for k in ('red','green','white')}
    for m in bpy.data.materials:
        if m.name in nav:
            # Keep the shared 8 / 7 / 5 position lights and their filters.
            m.cycles.emission_sampling = 'NONE'
            continue
        pkg, marker, label = m.name.partition('_EMIT_')
        if not marker or not m.use_nodes: continue
        c, gain = _balance(pkg,label)
        m.cycles.emission_sampling = 'NONE'
        for n in m.node_tree.nodes:
            if n.type=='EMISSION':
                colour, power = n.inputs['Color'], n.inputs['Strength']
            elif n.type=='BSDF_PRINCIPLED':
                colour, power = n.inputs['Emission Color'], n.inputs['Emission Strength']
            else: continue
            if c is not None and not colour.is_linked:
                colour.default_value = (*c,1.)
            if not power.is_linked:
                if 'LOOK_nominal' not in n: n['LOOK_nominal'] = power.default_value
                power.default_value = gain*n['LOOK_nominal']

def _receivers(label, objects):
    """An unparented light-link set. Leave each mesh in its original collection."""
    name = 'LOOK_' + label
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for o in list(col.objects):
        col.objects.unlink(o)
    for o in objects:
        if o.type in ('MESH','CURVE'):
            col.objects.link(o)
    return col

def _bounces(sc):
    # Supplement the inboard view of the right bogie with low bright
    # arcs of horizon and pavement. Reserve the mirror for the one
    # travelling glint, including on a replacement ram in later builds.
    catch = bpy.data.collections.get(base.CATCH)
    col = _receivers('Bogies', (o for o in base.part('Gear.S').children_recursive
                                if not catch or o.name not in catch.objects))
    def patch(name, pos, dims, colour, power, diffuse, aim=(0.,base.HALF_TRACK,1.06), receivers=col, follow=True):
        name = 'LOOK_' + name
        ob = bpy.data.objects.get(name)
        if not ob:
            ob = bpy.data.objects.new(name,bpy.data.lights.new(name,'AREA'))
            sc.collection.objects.link(ob)
        ob.parent = base.level()
        ob.location = pos
        ob.rotation_euler = (Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
        ob.light_linking.receiver_collection = receivers
        # The reference origin lags by ten metres late in the rollout.
        if follow and not ob.animation_data:
            for f in range(168,305,4):
                ob.location.x = pos[0] + base.drift(f)
                ob.keyframe_insert(data_path='location',index=0,frame=f)
            ob.location.x = pos[0]
            base.sync(ob)
        l = ob.data
        l.shape = 'RECTANGLE'
        l.size,l.size_y = dims
        l.color,l.energy = colour,power
        l.volume_factor,l.diffuse_factor = 0.,diffuse
        l.cycles.max_bounces = 1
        return l
    patch('Sky slot',(-2.8,-2.9,2.65),(10.5,1.12),(.494,.75,1.),117.,.66)
    patch('Paving',(3.8,1.25,.25),(3.55,1.32),(1.,.76,.53),38.,.72)

    # The opposite truck is well inside the delta's shadow. Bring out
    # the spinning outboard rims with a low, unobstructed strip of sky.
    port = _receivers('Port',base.part('Gear.P').children_recursive)
    patch('Port bounce',(-1.86,-8.52,1.31),(8.3,1.52),(.778,.881,1.),60.,1.,
          (0.,-base.HALF_TRACK,1.02),port)

    # Warm return from the far edge of the runway.
    edge = patch('Sunlit edge',(2.,6.85,1.38),(7.6,1.46),(1.,.823,.655),80.,1.,
                 (1.25,3.74,.33),col)
    edge.volume_factor = 1.
    edge.transmission_factor = 0.
    # In Cycles, linked receivers do not include volume scattering.
    # The same bright edge through the smoke. Leave a dark contact
    # under the heel in the first moment of slip.
    patch('Across smoke',(2.,6.85,1.38),(7.6,1.46),(.879,.932,1.),250.,0.,
          (1.25,3.74,.33),None)
    smoke_light = bpy.data.objects['LOOK_Across smoke']
    smoke_light.data.volume_factor = 1.
    smoke_light.visible_diffuse = False
    smoke_light.visible_glossy = False
    smoke_light.visible_transmission = False

    # Cool return from the underside of the white delta. Keep the moving
    # contact hard and the shadow legible even on old dark rubber.
    ground = ('TARMAC_', 'RUBBER_', 'PAINT_', 'PROXY_TARMAC_', 'PROXY_PAINT_', 'PROXY_RUBBER_')
    asphalt = _receivers('Asphalt', (o for o in bpy.data.objects if o.name.startswith(ground)))
    patch('Underwing',(.25,2.34,2.71),(7.7,4.8),(.59,.786,1.),112.,1.,(0.,3.84,0.),asphalt)

    # A narrow bright bank of high cloud, caught only at grazing angles.
    enamel = (base.PREFIX+'.Monocoque','NOSE_')
    hull = _receivers('Lacquer', (o for o in bpy.data.objects if o.name.startswith(enamel)))
    patch('Silver edge',(81.,36.,25.),(57.,8.),(1.,.912,.782),11200.,0.,(-18.,0.,5.),hull,follow=False)

    # A second, thinner cloud above the canopy. Its reflection crosses
    # the laminated glass as the nose comes down through the last 3 degrees.
    screens = ('NOSE_Windscreen',base.PREFIX+'.Windscreen')
    windows = _receivers('Glass', (o for o in bpy.data.objects if o.name.startswith(screens)))
    if windows.objects:
        l = patch('Cloud streak',(-13.,5.,51.),(24.,3.2),(.841,.93,1.),218.,0.,
                  (-32.,-.38,5.78),windows,follow=False)
        l.shape = 'ELLIPSE'
        streak = bpy.data.objects['LOOK_Cloud streak']
        streak.visible_diffuse = streak.visible_transmission = streak.visible_volume_scatter = False

def _quality(sc):
    # Adapt filmlook.quality for the rotating rubber and mixed transmission
    # paths, leaving the farm sample cap and time limit untouched.
    c = sc.cycles
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .031
    c.adaptive_min_samples = 24
    c.use_denoising = c.use_light_tree = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces = 6,2,3
    c.transparent_max_bounces,c.transmission_bounces = 12,5
    c.volume_bounces = 1
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct,c.sample_clamp_indirect = 32.,5.
    c.blur_glossy = .45
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = CONTRAST
    sc.view_settings.exposure = EXPOSURE

def _air(sc):
    """Thin dust in low hot air. At 20 km visibility about 4% light
    is lost in the first 200 m. A constant source in daylight allows
    analytic transport instead of a noisy scattering event per path.
    The light must pass through the refractive wake before it reaches us.
    A post-process interpolation on Mist would stop at the wake."""
    k = .00021
    filmlook.haze(sc, density=k, box=((-625,-555,-25),(545,690,95)),layers=1,bounces=1)
    ob = bpy.data.objects['FILM_haze_0']
    mesh = ob.data
    mesh.update()
    if mesh.polygons[0].normal.z > 0:
        mesh.flip_normals()
    ob.visible_shadow = ob.visible_glossy = ob.visible_diffuse = False
    mat = mesh.materials[0]
    mat.cycles.emission_sampling = 'NONE'
    nt = mat.node_tree
    nt.nodes.clear()
    t = sky._T(nt,'LOOK_Dust_')
    loss = t.new('ShaderNodeVolumeAbsorption')
    loss.inputs['Color'].default_value = (0.,0.,0.,1.)
    loss.inputs['Density'].default_value = k
    gain = t.new('ShaderNodeEmission')
    gain.inputs[0].default_value = (.209,.245,.285,1.)
    gain.inputs[1].default_value = k
    both = t.new('ShaderNodeAddShader')
    t.link(loss.outputs[0],both.inputs[0])
    t.link(gain.outputs[0],both.inputs[1])
    t.link(both.outputs[0],t.new('ShaderNodeOutputMaterial').inputs['Volume'])

def _shoulder(nt, src):
    """Keep colour in speculars before they hit the print stock's shoulder."""
    y = filmlook._new(nt,'RGBToBW','LOOK_Negative',-60,-220)
    nt.links.new(src,y.inputs[0])
    def op(name,func,a,b,x):
        return filmlook._math(nt,'LOOK_'+name,func,a,b,x=x,y=-220)
    onset = 1.15
    length = 2.42
    lum = op('Shoulder','MAXIMUM',y.outputs[0],onset,120)
    head = op('Highlights','SUBTRACT',lum,onset,300)
    bend = op('Rolloff','ADD',head,length,480)
    compressed = op('Density','DIVIDE',head,bend,660)
    newlum = filmlook._math(nt,'LOOK_Compressed','MULTIPLY_ADD',compressed,length,onset,x=840,y=-220)
    factor = op('Pull','DIVIDE',newlum,lum,1020)
    return filmlook._mix(nt,'LOOK_Chrome','MULTIPLY',src,factor,x=1210,y=250)

def _finish(sc):
    _air(sc)
    nt,out,src = filmlook._tree(sc)
    # When adjusting the balance, replace the
    # existing print once, keeping anything upstream of this pass.
    entry = nt.nodes.get('LOOK_Negative')
    if entry and entry.inputs[0].is_linked:
        filmlook._clear(nt,out,'lens')
        filmlook._clear(nt,out,'grade')
        src = entry.inputs[0].links[0].from_socket
        for n in list(nt.nodes):
            if n.name.startswith('LOOK_'):
                nt.nodes.remove(n)
    src = _shoulder(nt,src)
    toe = filmlook._mix(nt,'LOOK_Base density','ADD',src,(.00142,.00175,.00237,1.),x=1380,y=235)
    nt.links.new(toe,out.inputs[0])
    out.location.x = 1580
    filmlook.grade(sc,saturation=1.11,look=CONTRAST)
    filmlook.lens(sc,grain=.022,grain_size=1.5,chroma=.24,halation=.16,
                  chromatic=.002,distortion=-.003,vignette=.235)

def apply():
    sc = bpy.context.scene
    _quality(sc)
    _sky(sc)
    _practicals()
    _bounces(sc)
    _cloud_shadow(sc)
    _finish(sc)
