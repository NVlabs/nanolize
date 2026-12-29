"""Four seconds | D | 10:50:30 | flight deck in the penumbra.

One balance, in aircraft metres. AIR supplies the visible rim. These are the
apertures that project it into the cockpit and the lights within the shell.
"""
import math
import random
import bpy
from mathutils import Vector
import base
import filmlook


def _area(col, name, xyz, aim, size, watts, rgb, spread=160, paths=1):
    data = bpy.data.lights.new('LOOK_' + name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy = watts
    data.color = rgb
    data.spread = math.radians(spread)
    data.cycles.max_bounces = paths
    lamp = bpy.data.objects.new(data.name, data)
    col.objects.link(lamp)
    lamp.location = xyz
    lamp.rotation_euler = (Vector(aim) - Vector(xyz)).to_track_quat('-Z', 'Y').to_euler()
    return lamp


def _last_light(lamp):
    # The low, bright band follows the loss of light in AIR. The broad blue
    # of the upper sky remains. The steady desk and instrument lamps hold.
    light = lamp.data
    reference = light.energy
    for f, value in ((-30,.422),(1,.405),(15,.397),(43,.343),
                     (57,.322),(70,.312),(102,.299),(216,.272)):
        light.energy = reference * value/.36
        light.keyframe_insert('energy', frame=f)
    action = light.animation_data.action
    action.name = lamp.name + ' in penumbra'
    for key in action.fcurves[0].keyframe_points:
        key.interpolation = 'BEZIER'
        key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    light.energy = action.fcurves[0].evaluate(bpy.context.scene.frame_current_final)


def _outside(sc):
    w = bpy.data.worlds.new('LOOK_High air')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (.098,.181,.33,1)
    sc.world = w
    for ob in list(sc.objects):
        if ob.type == 'LIGHT' and ob.name.startswith('BASE_LAMP_'):
            bpy.data.objects.remove(ob, do_unlink=True)
    group = bpy.data.collections.new('LOOK_Pressure shell')
    sc.collection.children.link(group)
    # Cool spill shaped by the shallow glazing. Harder to port, nearer the
    # high arc of bright sky. No direct sunlight, even on polished metal.
    _area(group, 'Port pane', (6.749,-.761,.374), (7.286,.174,.36),
          (.391,.14), 5.85, (.256,.564,.97),108,2)
    reveal = _area(group, 'Port reveal', (6.618,-.650,.397), (6.261,-.451,.379),
                   (.267,.197), .387, (.202,.429,.889))
    _area(group, 'Starboard pane', (6.94,.795,.39), (7.09,-.15,.049),
          (.46,.286), 1.68, (.246,.48,1.),126,2)
    shield = _area(group, 'Shield glass', (6.24,-.309,.523), (7.31,.298,.291),
                   (.376,.127), .74, (.513,.863,1.),86,2)
    # A brighter band of horizon skims the enamel and draws the grips.
    horizon = _area(group, 'Lower horizon', (7.34,-.719,.269), (6.657,.257,-.084),
                    (.25,.092), 1.1, (.31,.61,1.),92)
    for lamp in (reveal, shield, horizon):
        _last_light(lamp)
    # Keep the brightest part of the window in the rolled rim at seven.
    _area(group, 'Starboard sill', (7.255,.783,.259), base.dial(-.062,-.034),
          (.081,.022), .018, (.247,.69,1.),12.8)
    _area(group, 'Window return', (7.09,.60,.235), (6.713,-.389,-.015),
          (.24,.053), .44, (.516,.81,.97),71)
    # Port aft slit on the side rack. A soft blue reflection of the rack
    # separates the moving red sleeve from the black dial.
    _area(group, 'Aft horizon', (7.93,-.683,.414), (9.065,-1.117,.055),
          (.239,.023), 5.27, (.141,.501,1.),11)
    # Light returned from the cream liner and a hooded overhead lamp.
    _area(group, 'Liner return', (8.305,.385,.645), (7.40,-.168,.121),
          (.98,.51), 1.13, (.675,.791,.875))
    _area(group, 'Upper', base.OVERHEAD_FILL, base.FOREARM, (.29,.124),
          .044, (.988,.788,.65),29)
    # Average return of the PPI on the surrounding enamel. The sweeping
    # beam itself and the moving blue reflection belong to SCOPES.
    spill = _area(group, 'Phosphor spill', (6.704,-.154,-.016), base.RADAR,
                  (.113,.048), .027, (1.,.35,.052),143)
    spill.visible_glossy = False
    # Rake the pads from the side, below the plane of the knuckles.
    # The hand stays dark from behind but opens up in the Mach reflection.
    _area(group, 'Hood lip', (6.957,.243,-.153), base.HAND+Vector((0,-.016,-.019)),
          (.036,.011), .018, (1.,.625,.367),18)
    _area(group, 'Map light', (6.70,.25,.034), (7.11,0,-.128),
          (.046,.018), .054, (1.,.764,.57),22)
    # Diffuse bounce from the projector housing. No duplicate specular
    # stripe on the sleeve. The wrist leaves this pool as the hand lifts.
    bounce = _area(group, 'Projector return', (6.83,.258,-.095), (7.326,-.049,-.054),
                   (.104,.029), .041, (1.,.53,.295),12.4)
    bounce.visible_glossy = False
    _area(group, 'Quadrant return', (6.784,-.152,-.218), base.HAND+Vector((0,-.045,-.012)),
          (.041,.012), .090, (1.,.889,.684),22)
    # Last daylight raking back from the starboard sill into the writing bay.
    _area(group, 'Chart spill', (7.882,.732,.369), base.NOTE,
          (.29,.14), .123, (.25,.51,1.),83)
    # A strip reflected off the rack just clears the top of the page.
    # Flag the bounce to the moving hand so it can never fill in the
    # graphite shadow or cast a second one along the fold.
    pencil = bpy.data.collections.get('PENCIL')
    if pencil:
        strip = _area(group, 'Task reflector', (8.30,.874,.215),
                      base.sheet(.056,.029,.062), (.093,.018),
                      .009, (1.,.63,.36),16)
        strip.light_linking.receiver_collection = pencil
    # Spill from the louvre catches the headset plug at the start of S1.
    _area(group, 'Log return', (8.16,.804,.337), (7.446,.333,.38),
          (.155,.056), .022, (1.,.554,.315),33)
    # Thin returns along the pencil lacquer, as it rolls past a reflection
    # of the metal edge on the left and of the clip rail under the task lamp.
    _area(group, 'Shelf lip', (8.116,.544,.042), base.sheet(.03,.014,.026),
          (.086,.012), .031, (1.,.699,.479),83)
    _area(group, 'Rack return', (8.415,.903,.116), base.sheet(.055,.019,.063),
          (.048,.019), .018, (1.,.528,.283),58)
    # A very low return from the polished desk trim. It clears the paper
    # until the loose corner rolls up into the light.
    _area(group, 'Desk edge', (8.455,.392,.031), base.sheet(-.096,.065,.015),
          (.042,.007), .0022, (1.,.696,.469),4.8)


# Filaments in linear RGB, on the stock's white balance.
def _bulb(k):
    samples = ((1850,.206,.008),(2100,.26,.034),(2400,.339,.075),
               (2700,.393,.11),(3000,.446,.16),(3500,.542,.267),
               (4000,.624,.38),(4650,.735,.521),(5300,.821,.697))
    for (a,g,b), (c,h,d) in zip(samples,samples[1:]):
        if k <= c:
            t = max(0.,(k-a)/(c-a))
            return (1.,g+(h-g)*t,b+(d-b)*t)
    return (1.,.85,.75)


def _practical(ob, pack, name):
    d = ob.data
    # Stable across edits to other packages. Keep a newly installed lamp on
    # its builder's dimmer, with the same dye and supply tolerances as its bank.
    rng = random.Random('376.' + pack + '.' + name)
    drift, out = rng.uniform(-300,300), rng.uniform(.68,1.32)
    gain = dict(PANEL=.79, STATION=.85, FLIGHT=.80, POWER=.66, SHELL=.68).get(pack,.82)
    temp = 2400 + drift
    bounces = 1
    panel_bank = ('trim','centre','center','port','starboard','0','1','2')
    if pack == 'PANEL' and d.type == 'AREA' and name in panel_bank:
        # The three shields are independent. The left rheostat runs low.
        if name == 'trim':
            temp, gain, angle = 3710 + drift, .131, 22
        elif name in ('centre','center','2'):
            temp, gain, angle = 2060 + drift, 1.55,134
        elif name in ('port','0'):
            gain, angle = .955,142
        else:
            temp, gain, angle = 2630 + drift, .925,138
        d.spread = math.radians(angle)
    elif pack == 'STATION' and d.type == 'AREA' and name == 'log':
        # Light the inner 96 mm of the 130 mm diffuser. The real louvres
        # soften its edges as the point lifts.
        d.spread = math.radians(16.2)
        d.size, d.size_y = .096, .035
        d.energy = .04922
        temp, gain, bounces = 3460 + drift, 1., 2
    else:
        gain *= {'AREA':1.,'POINT':.88,'SPOT':.83}.get(d.type,.75)
        if any(k in name for k in ('tube','fluor','overhead')):
            temp = 4200 + drift
        elif any(k in name for k in ('amber','digit')):
            temp = 2150 + drift
        elif any(k in name for k in ('desk','task','trim')):
            temp = 3460 + drift
    d.energy *= gain * out
    # A signal, a blue lamp or a green monitor retains its own filter.
    if max(d.color) - d.color[0] < .02 and d.color[0] > .01 and d.color[1] > d.color[0]*.17:
        d.color = _bulb(temp)
    d.cycles.max_bounces = bounces


def _phosphor(m, pack, name):
    # Keep the colour and animation of the phosphors, silk screens and sky.
    if not m.use_nodes or pack == 'AIR':
        return
    gain = {'PANEL':.75, 'SCOPES':1.12, 'MACH':1.30, 'POWER':.65, 'FLIGHT':.72,
            'STATION':.86}.get(pack,.89)
    if pack == 'SCOPES' and ('map' in name or 'opal' in name):
        gain = 1.68
    elif pack == 'SCOPES' and 'ppi' in name:
        gain = 1.58
    elif pack == 'MACH':
        # Keep the light guide and edge of the rolling wheels alive.
        # The needle alone should read white across the warm reflection.
        gain *= {'lacquer':.51, 'blade':1.32, 'guide':1.83,
                 'legend':.66, 'ink':1.08, 'drum':1.42,
                 'wheel':1.43}.get(name,1.)
    elif pack == 'PANEL':
        gain *= {'lit':3.9, 'scale':1.28, 'redline':1.18,
                 'numeral':1.3, 'button':1.3}.get(name,1.)
    if pack != 'SCOPES':
        gain *= random.Random('D.' + m.name).uniform(.87,1.13)
    nt = m.node_tree
    action = nt.animation_data.action if nt.animation_data else None
    paths = {f.data_path for f in action.fcurves} if action else set()
    for n in list(nt.nodes):
        if n.type == 'EMISSION':
            s = n.inputs.get('Strength')
        elif n.type == 'BSDF_PRINCIPLED':
            s = n.inputs.get('Emission Strength')
        else:
            continue
        if s is None:
            continue
        if s.is_linked:
            a = s.links[0].from_socket
            v = nt.nodes.new('ShaderNodeMath')
            v.operation = 'MULTIPLY'
            v.name = v.label = 'LOOK_Dimmer'
            v.inputs[1].default_value = gain
            v.location = (n.location.x-184,n.location.y-120)
            nt.links.new(a,v.inputs[0])
            nt.links.new(v.outputs[0],s)
        elif s.path_from_id('default_value') not in paths:
            s.default_value *= gain
        else:
            # Work on a fixed colour for a keyed strength.
            c = n.inputs['Color' if n.type == 'EMISSION' else 'Emission Color']
            if not c.is_linked:
                c.default_value = (*[x*gain for x in c.default_value[:3]],1.)


def _balance(sc):
    # Some fittings share a data block. A second call can also pick up a
    # late practical without turning down the rest of its bank a second time.
    for ob in sc.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data.get('LOOK_balanced'):
            continue
        pack, name = ob.name.removeprefix('PROXY_').split('_LAMP_',1)
        if pack in ('BASE','LOOK'):
            continue
        _practical(ob,pack,name.lower())
        ob.data['LOOK_balanced'] = True
    for m in bpy.data.materials:
        if '_EMIT_' in m.name and m.users and not m.get('LOOK_balanced'):
            pack, name = m.name.split('_EMIT_',1)
            _phosphor(m,pack,name.lower())
            m['LOOK_balanced'] = True


def _stock(sc):
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = .50
    filmlook.grade(sc, saturation=.972, look='AgX - Medium High Contrast')
    # Preserve ink in the deepest joints under AgX's shoulder and toe.
    nt, out, src = filmlook._tree(sc)
    toe = filmlook._mix(nt,'LOOK_Print black','ADD',src,(.0042,.0053,.0078,1.),
                        x=out.location.x,y=-110)
    nt.links.new(toe,out.inputs[0])
    out.location.x += 230
    filmlook.lens(sc, grain=.038, grain_size=1.48, chroma=.24, halation=.36,
                  chromatic=.003, distortion=-.004, vignette=.22)
    bloom = nt.nodes.get('FILM_lens_halation')
    if bloom:
        bloom.inputs['Threshold'].default_value = .76
        bloom.inputs['Size'].default_value = .705
        bloom.inputs['Tint'].default_value = (1.,.462,.161,1.)


def apply():
    sc = bpy.context.scene
    if not sc.collection.children.get('LOOK_Pressure shell'):
        _outside(sc)
    _balance(sc)
    filmlook.motion_blur(sc,.5)
    # base already used filmlook.quality. Keep the farm's sample and time caps.
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6,2,4
    c.transmission_bounces, c.transparent_max_bounces = 5,12
    c.volume_bounces = 0
    c.sample_clamp_indirect, c.sample_clamp_direct = 5.,35.
    c.use_light_tree = True
    c.caustics_reflective = c.caustics_refractive = False
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    if not sc.node_tree or not sc.node_tree.nodes.get('LOOK_Print black'):
        _stock(sc)
