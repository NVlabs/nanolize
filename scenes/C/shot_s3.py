"""The locked nose. C197–280, on the moving nose datum."""
from math import sin, exp

import bpy
from mathutils import Vector, Matrix, noise

import base
import filmlook
import look
from camera_s2_s3 import _compose


# From the higher position, the upper edge of the farther light stays
# inside the silhouette. Let the point rise into open water as we drop aft.
IN = (-14.36, 13.38, 19.22)
OUT = (-13.28, 14.95, 18.59)
PRIME = 55.
STOP = 6.3


def _pose(f):
    t = (f-1.)/83.
    u = t + .45*t*(1.-t)*(2.*t-1.)
    eye = Vector(IN).lerp(Vector(OUT),u)
    # The mount follows the glass, with some speed through both cuts. Its
    # life is no longer written here: see _breathe.
    x = .573 - .053*u + .048*u*(1.-u)
    y = .425 - .027*u
    roll = 4.8 + 3.11*u
    rot = _compose(eye,base.HERO_POINT,(x,y),roll,PRIME)
    # The focus pull stays the delivered one, to the millimetre.
    held = _compose(eye,base.HERO_POINT,(x+.00059*sin(9.1*t+.33),y+.00106*sin(11.2*t-.17)),
                    roll+.04*sin(6.2*t-.71),PRIME)
    return eye,rot,(eye-base.HERO_POINT).dot(held.col[2])


# The last cloud passes under the nose on the beat at C239 (frame 43); the
# nose is out of its shade between the beats at frames 57 and 71.
BUMP = 41.
SHADE = (57.,71.)


def _settle(f):
    s = min(1.,max(0.,(f-SHADE[0])/(SHADE[1]-SHADE[0])))
    return 1.-.75*s*s*(3.-2.*s)


def _breathe(sc):
    """A camera flying alongside, and a hair of attitude on the aircraft.

    Three movements from the kit's seeded noise, each keyed on delta
    transforms at quarter frames. The camera wanders slowly in pitch, yaw
    and roll and is brought back by its operator; the ship that carries it
    bobs, so that the near metal shifts against the far sea; a small fast
    part comes in gusts. All of it settles as the nose leaves the shade.
    The ship takes one bump as the last cloud goes under the nose. It turns
    about a point on the sight line, so the sea kicks more than the metal.
    The aircraft itself only changes attitude very slowly about its datum.
    """
    import tremble
    cam = sc.camera
    jet = base.jet()
    sizes = tremble.PRESETS
    sizes['S3 alongside'] = dict(sizes['chase'],slow=(.17,.13),fast=(.026,.021),bump=(0.,0.),
                                 roll=(.09,.012,0.),loc_slow=(.035,.047,.03),
                                 gust_every=2.2,calm=.12,recentre=.7,slow_hz=.36)
    sizes['S3 rough air'] = dict(sizes['shiver'],slow=(0.,0.),fast=(0.,0.),bump=(1.,0.),
                                 roll=(0.,0.,0.),loc_fast=(0.,0.,0.),bump_every=3.)
    sizes['S3 attitude'] = dict(sizes['mount'],slow=(.075,.05),fast=(0.,0.),bump=(0.,0.),
                                roll=(.03,0.,0.),slow_hz=.3)
    was = sc.frame_current
    sc.frame_set(43)
    eye,rot,d = _pose(43)
    ship = bpy.data.objects.new('S3_Camera ship',None)
    sc.collection.objects.link(ship)
    ship.location = eye - .45*d*rot.col[2]
    cam.parent = ship
    cam.matrix_parent_inverse = Matrix.Translation(-ship.location)
    bpy.context.view_layer.update()
    said = []
    # One bump only: this seed draws a single one, and the series is laid
    # so that it begins at BUMP.
    seed = 4
    air = tremble.channels(86,seed,'S3 rough air',sc.render.fps)['pitch']
    top = max(abs(v-air[0]) for v in air)
    onset = next(i for i,v in enumerate(air) if abs(v-air[0]) > 1e-6*top)
    said.append(tremble.bake(ship,84,seed=seed,preset='S3 rough air',peak_px=9.,
                             camera=cam,location=False,first_frame=BUMP+1.-onset/4.))
    said.append(tremble.bake(jet,84,seed=7,preset='S3 attitude',camera=cam,location=False))
    said.append(tremble.bake(cam,84,seed=22,preset='S3 alongside',envelope=_settle))
    for got in said:
        print('S3',got['say'])
    sc.frame_set(was)


def _track(sc):
    ob = sc.camera
    lens = ob.data
    ob.animation_data_clear()
    lens.animation_data_clear()
    for constraint in list(ob.constraints):
        ob.constraints.remove(constraint)
    ob.rotation_mode = 'XYZ'
    lens.sensor_fit, lens.sensor_width = 'HORIZONTAL',36.
    lens.lens = PRIME
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 8
    last = None
    for f in range(0,86):
        eye,m,d = _pose(f)
        last = m.to_euler('XYZ', last) if last is not None else m.to_euler('XYZ')
        ob.location,ob.rotation_euler = eye,last
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
        lens.dof.focus_distance = d
        lens.dof.keyframe_insert('focus_distance',frame=f)
    base.linear(ob)
    base.linear(lens)
    sc.frame_set(sc.frame_current)
    filmlook.dof(ob,'medium',STOP)


def _light(sc, name, origin, direction, along, size, power, temperature, tint,
           reflection_only=True, patterned=True):
    """A ribbon of light returned by a broken edge of ice."""
    lamp = bpy.data.lights.new('S3_'+name, 'AREA')
    ob = bpy.data.objects.new(lamp.name,lamp)
    sc.collection.objects.link(ob)
    z = Vector(direction).normalized()
    y = z.cross(Vector(along)).normalized()
    ob.rotation_euler = Matrix((y.cross(z),y,z)).transposed().to_euler()
    ob.location = Vector(origin) + Vector(direction)
    lamp.shape = 'ELLIPSE'
    lamp.size, lamp.size_y = size
    lamp.energy = power
    lamp.volume_factor = 0.
    lamp.cycles.max_bounces = 1
    look._colour(lamp,temperature,tint)
    if reflection_only:
        lamp.diffuse_factor = 0.
        ob.visible_diffuse = False
    if patterned:
        look._edge(lamp)
    return ob


def _trim(name, power):
    ob = bpy.data.objects.get('LOOK_'+name)
    if ob is not None and ob.type == 'LIGHT':
        ob.data.energy *= power


def _marine_light():
    """Control sky return and forward scatter on this steep line of sight."""
    gains = {'SEA_Broken skylight':1.65, 'SEA_Torn whitecaps':1.73}
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith('SEA_EMIT_'):
            continue
        t = m.node_tree
        # Use the same moving patches of wind as the specular response.
        # High contrast in a few gusts, let the gaps stay dark around the point.
        add = look._nodes(t)
        gust = add('S3_Gust','MapRange',-260,-601,
                   t.nodes['SEA_Patches of broken light'].outputs[0],
                   .36,.683,.17,1.12,interpolation_type='SMOOTHSTEP').outputs[0]
        for n in list(t.nodes):
            if n.name in gains and n.type == 'MIX_RGB' and not n.inputs[2].is_linked:
                rgb = n.inputs[2].default_value
                n.inputs[2].default_value = (*(v*gains[n.name] for v in rgb[:3]),1.)
                fac = n.inputs[0]
                sheen = add('S3_Sheen','Math',n.location.x-200,n.location.y-400,
                            fac.links[0].from_socket,gust,operation='MULTIPLY')
                t.links.new(sheen.outputs[0],fac)
            if n.name.startswith('LOOK_Radiance.') and n.type == 'MIX_RGB' and n.inputs[2].is_linked:
                source = n.inputs[2].links[0].from_socket
                scale = t.nodes.new('ShaderNodeMixRGB')
                scale.name = 'S3_Atlantic'
                scale.blend_type = 'MULTIPLY'
                scale.inputs[0].default_value = 1.
                scale.inputs[2].default_value = (1.07,.99,.817,1.)
                scale.location = n.location + Vector((-195.,375.))
                t.links.new(source,scale.inputs[1])
                t.links.new(scale.outputs[0],n.inputs[2])

    # The passing wake in the optional motion pass is under the same
    # haze as the whitecaps. Keep a subdued sense of the distance down.
    vessel = bpy.data.objects.get('Air_Ship_3')
    if vessel:
        vessel.scale = (1.47,1.71,1.)
        vessel.location += Vector((-452.,-590.,0.))
        _freighter(vessel)
    for name,k in (('Wake',1.13),('Hull',.86)):
        m = bpy.data.materials.get('Air_'+name)
        if m is None or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'EMISSION' and not n.inputs['Strength'].is_linked:
                n.inputs['Strength'].default_value *= k
            if name == 'Hull' and n.type == 'VALTORGB' and len(n.color_ramp.elements) == 2:
                n.color_ramp.elements[0].color = (.036,.06,.096,1.)
                n.color_ramp.elements[1].color = (.239,.28,.35,1.)
                n.color_ramp.elements.new(.2).color = (.106,.087,.084,1.)
                n.color_ramp.elements.new(.37).color = (.091,.12,.152,1.)


def _freighter(ob):
    """A few large contrasts that can resolve through ten kilometres of air.
    Use the hull and wake's own attributes for the rusty covers, deckhouse
    shadow, foamy bow wave and long broken arms of the wake.
    """
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    grade = bm.verts.layers.float['air_a']
    for v in bm.verts:
        x,y,z = v.co
        if z==0.:
            if abs(y)>15. or x<0:
                v[grade] *= 2.14+.64*sin(.203*x+.04*y)
            elif x>0:
                v[grade] *= .89+.165*sin(.29*x)
    def face(corners,z,k,mat=1):
        verts = []
        for x,y in corners:
            v = bm.verts.new((x,y,z))
            v[grade] = k
            verts.append(v)
        bm.faces.new(verts).material_index = mat
    for j in range(5):
        a = -102.+15.*j
        face(((a,-6),(a+12,-6),(a+12,6),(a,6)),5.2,.27)
    face(((-30,-9),(-24,-9),(-24,9),(-30,9)),5.7,.42)
    face(((-20,-5),(-15,-5),(-15,5),(-20,5)),7.2,.41)
    face(((-11,-2.5),(-6,-2.5),(-6,2.5),(-11,2.5)),8.3,.02)
    for side in (-1,1):
        face(((-119,0),(-102,side*9),(-78,side*12),
              (-99,side*13.8),(-115,side*6)),1.2,.33,0)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def _shreds():
    # Depth and backscatter along the five near shreds. These are fields
    # on the existing moving ice. Two rifts continue the ones in finish.py
    # a little higher up the bank, for the steeper view of the crown.
    shreds = {'Head':(1.88,1.21), 'Split':(1.44,1.08), 'Crown':(1.63,1.19),
              'Riven':(1.24,1.02), 'Sublimation':(1.47,1.13)}
    gaps = {'Crown':(1246.,-58.39,-.042,1.08,53.,.86),
            'Riven':(1248.,-56.35,-.063,1.18,38.,.71)}
    for name,(depth,gain) in shreds.items():
        ob = bpy.data.objects.get('BREAK_S3_'+name)
        if ob is None or ob.type != 'MESH' or ob.parent != base.air():
            continue
        att = ob.data.attributes.get('BREAK_profile')
        if not att or att.domain != 'POINT' or att.data_type != 'FLOAT_VECTOR':
            continue
        to_air = ob.matrix_parent_inverse @ ob.matrix_basis
        for v,a in zip(ob.data.vertices,att.data):
            p = to_air @ v.co
            # Irregular fingers, longer in the direction of travel.
            along = p.y*.047
            w = (p.z+p.y*.05143)*1.6
            ed = noise.fractal((p.x*1.08,along,w),.72,2.,3)
            tuft = noise.fractal((p.x*.6,along*2.35,w*1.6),.84,2.,3)
            strength = max(.19,min(1.73,1.+.78*ed+.48*tuft))
            if name in gaps:
                y,z,s,r,l,k = gaps[name]
                d = p.y-y
                h = p.z-z-s*d+.18*ed
                strength *= 1.-k*exp(-(d/l)**2-(h/r)**2)
            a.vector.y *= depth*strength
            a.vector.z *= gain
        ob.data.update()
    ob = bpy.data.objects.get('BREAK_Shoulder')
    if ob is not None and ob.type == 'MESH':
        att = ob.data.attributes.get('BREAK_profile')
        if att and att.data_type == 'FLOAT_VECTOR':
            # Project along the shared key onto the flight path. A
            # tongue of shade brushes the cheek as the visor lights up.
            slope = base.SUN_VECTOR.y/base.SUN_VECTOR.z
            zero = base.TOP_FRAME - base.ENTRY['S3']
            for v,field in zip(ob.data.vertices,att.data):
                p = ob.location + v.co
                f = zero - (p.y-7.-p.z*slope)/(base.DRIFT.y-base.DRIFT.z*slope)
                tongue = exp(-((f-42.)/5.86)**2)
                v.co.x += 1.42*tongue
                field.vector.x *= (1.38+2.1*exp(-((p.y-1845.)/125.)**2))*(1.+.62*tongue)
            ob.data.update()


def _passage(ob, keys):
    light = ob.data
    peak = light.energy
    for f,m in keys:
        light.energy = peak*m
        light.keyframe_insert('energy',frame=f)
    for fc in base.action_curves(light.animation_data.action):
        for k in fc.keyframe_points:
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'


def _rift():
    """A rising edge in the near layer, opening the view to the far shelf.

    Bend all the folds with the same updraft including any wind shape keys.
    The existing air rig moves the opening over the flight path.
    """
    for name in ('Crown','Riven','Hook','Head','Split'):
        ob = bpy.data.objects['BREAK_S3_'+name]
        mesh = ob.data
        fields = [mesh.vertices]
        if mesh.shape_keys:
            fields.extend(k.data for k in mesh.shape_keys.key_blocks)
        for pts in fields:
            for v in pts:
                y = ob.location.y + v.co.y
                v.co.z += (10.9*exp(-((y-1243.)/60.)**2)
                           +6.2*exp(-((y-1862.)/75.)**2))
        mesh.update()
    # The lower lobe runs out just before the gap. Behind it the detached
    # south tip of the shelf picks up the same light, at a slower parallax.
    for ob in bpy.data.collections['BREAK'].objects:
        if ob.name.startswith('BREAK_S3_Fall'):
            ob.location.y += 56.
    for ob in bpy.data.collections['SHELF'].objects:
        if 'Spindrift' in ob.name:
            pivot = Vector((1370.,-62.,-153.))
            ob.rotation_euler.x = .057
            ob.scale = (1.05,.93,1.13)
            ob.location = Vector((746.,1156.,-768.)) - ob.rotation_euler.to_matrix() @ (pivot*ob.scale)
            light = (.761,.722,.704,1.)
            t = ob.data.materials[0].node_tree
            add = look._nodes(t)
            # The baked upper and lower sheets carry separate sunlight
            # and bounce. Leave blue light in the dense side of each fold.
            rim = next(n for n in t.nodes if n.label=='Sunlit rim')
            fill = rim.inputs[1].links[0].from_node
            fill.inputs[1].default_value = (.041,.077,.159,1.)
            fill.inputs[2].default_value = (.18,.24,.345,1.)
            crest = add('S3_Crest','MapRange',-20,330,rim.inputs[0].links[0].from_socket,
                        .022,.79,0.,1.,interpolation_type='SMOOTHSTEP')
            t.links.new(crest.outputs[0],rim.inputs[0])
            opacity = next(n for n in t.nodes if n.type=='MIX_SHADER').inputs[0]
            dense = add('S3_Lip','Math',451,535,opacity.links[0].from_socket,
                        1.51,operation='MULTIPLY',use_clamp=True)
            t.links.new(dense.outputs[0],opacity)
        elif 'Trailing ice' in ob.name:
            light = (.746,.74,.761,1.)
        else:
            continue
        for n in ob.data.materials[0].node_tree.nodes:
            if n.label == 'Sunlit rim':
                n.inputs[2].default_value = light
    # The first tendril over the glass belongs to the next shot. Keep the
    # reflection through this cut but let the tendril just miss the crown.
    bpy.data.objects['LIFE_Precursor'].location -= 1.45*base.DRIFT


def _fray(ob,du,dv,scale,k,seed,levels=(.385,.60,.075)):
    """Break the luminous edge into drifting pieces in reflection."""
    t = ob.data.node_tree
    n = look._nodes(t)
    src = t.nodes['Centre'].outputs[0]
    pos = n('Ranks','VectorMath',-1230,-400,src,(du,dv,1.),operation='MULTIPLY').outputs[0]
    drift = n('In the wind','VectorMath',-1020,-415,pos,(.0,.0,seed),operation='ADD')
    for f,w in ((-1,-.25),(85,.20)):
        drift.inputs[1].default_value[1] = w
        drift.inputs[1].keyframe_insert('default_value',index=1,frame=f)
    base.linear(t)
    ice = n('Streaks','TexNoise',-806,-435,drift.outputs[0],None,scale,4.,.635)
    edge = n('Underside','MapRange',-587,-415,ice.outputs[0],*levels,k,
             interpolation_type='SMOOTHSTEP')
    spread = n('Aperture','Math',-275,-185,t.nodes['Light through ice'].outputs[0],
               edge.outputs[0],operation='MULTIPLY')
    t.links.new(spread.outputs[0],t.nodes['Return'].inputs[0])


def _billows(ob,stretch,height,wind,seed):
    # A straight bright edge reads like a strip light reflected in the
    # windows. Vary the height of the scattered strip along its length.
    t = ob.data.node_tree
    n = look._nodes(t)
    src = t.nodes['Centre'].outputs[0]
    pos = n('Plume','VectorMath',-2160,570,src,stretch,operation='MULTIPLY').outputs[0]
    add = n('Ice edge','VectorMath',-1940,570,pos,(0.,0.,seed),operation='ADD')
    for f,w in ((-1,-wind),(85,wind)):
        add.inputs[1].default_value[0] = w
        add.inputs[1].keyframe_insert('default_value',index=0,frame=f)
    base.linear(t)
    fold = n('Thick edge','TexNoise',-1730,570,add.outputs[0],None,1.,4.,.61).outputs[0]
    h = n('Shear','MapRange',-1530,610,fold,.265,.72,-height,height,
          interpolation_type='SMOOTHSTEP').outputs[0]
    rise = n('Rise','CombineXYZ',-1320,600,0.,h,.0).outputs[0]
    curl = n('Curl','VectorMath',-1120,600,src,rise,operation='ADD').outputs[0]
    t.links.new(curl,t.nodes['Radius'].inputs[0])


def _blue():
    # The near pane looks back up the unlit side of the bank. Cool the
    # scattered light on this flank, keeping its coverage and timing.
    glass = bpy.data.materials.get('VISOR_EMIT_S_Triplex')
    if glass is not None and glass.use_nodes:
        for n in glass.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                reflection = n.inputs['Emission Color']
                if not reflection.is_linked:
                    r,g,b,a = reflection.default_value
                    reflection.default_value = (r*.587,g*.795,b,a)
    bank = bpy.data.materials.get('LIFE_EMIT_Shelf')
    if bank is None or not bank.use_nodes:
        return
    t = bank.node_tree
    n = look._nodes(t)
    for trim in list(t.nodes):
        if not trim.name.startswith('LOOK_Radiance.') or trim.type != 'MIX_RGB':
            continue
        src = trim.inputs[1]
        if not src.is_linked:
            continue
        a = n('S3_Air','Attribute',-1170,-1430,attribute_name='LIFE_Fold').outputs['Vector']
        angle = n('S3_Slant','SeparateXYZ',-960,-1430,a).outputs[0]
        cold = n('S3_Blue flank','MapRange',-780,-1430,angle,-32.,9.,1.,0.,
                 interpolation_type='SMOOTHSTEP').outputs[0]
        rgb = n('S3_Bank shade','MixRGB',-535,-1430,cold,(1.,1.,1.,1.),(.24,.46,.85,1.))
        tint = n('S3_Cold scatter','MixRGB',-210,-1460,1.,src.links[0].from_socket,
                 rgb.outputs[0],blend_type='MULTIPLY')
        t.links.new(tint.outputs[0],src)


def _link(beam,name,parts):
    link = bpy.data.collections.new('S3_'+name)
    beam.light_linking.receiver_collection = link
    for ob in parts:
        link.objects.link(ob)


def _small_returns(sc):
    # Light from farther along the same bank in the polished steel.
    # Restrict this return to the probe to avoid lighting the paint twice.
    parts = [o for o in sc.objects if o.name.startswith(('BASE_001.Probe','SLIDER_Probe'))]
    if parts:
        beam = _light(sc,'Bow',(0.,0.,-.9),(4.,-17.,14.),(.41,.78,.53),
                      (22.,9.),5970.,6040,(.99,.98,1.),reflection_only=False)
        _link(beam,'Probe',parts)
    # A little skylight on the blade under the windows. At this angle
    # the shaded blade and the shaded skin almost merge.
    parts = [o for o in sc.objects if o.name.startswith('CHEEK_Strake.')
             and o.name.endswith('.S')]
    if parts:
        beam = _light(sc,'Blue bank',(-1.32,6.9,-.73),(-8.5,-2.56,4.7),(.13,1.,.1),
                      (14.,6.5),231.,7020,(.922,1.,.989),reflection_only=False,
                      patterned=False)
        _link(beam,'Ledge',parts)


def _returns(sc):
    _trim('Partial',1.01)
    _trim('White bank',1.33)
    _trim('Low ice S',.79)
    _marine_light()
    _blue()
    _shreds()
    _rift()
    _small_returns(sc)
    # In thin cloud the sun spreads into a softer reflection on the crown.
    # Keep the diffuse key, including its moving shadows.
    key = bpy.data.objects.get('LOOK_Partial')
    if key is not None and key.type == 'LIGHT':
        key.data.temperature = 5500.
        key.visible_glossy = True
        glow = _light(sc,'Thin cloud',(0.,10.6,.3),(17.9,-4.9,23.53),(.07,.97,.25),
                      (27.,8.),3990.,5970,(1.,.984,.979))
        _fray(glow,.5,1.21,2.1,1.86,.35)
        _passage(glow,[(-6,1.01),(6,.68),(15,.49),(23,.38),(34,.89),(47,.86),
                       (58,.34),(71,.58),(94,.8)])
    # The sunlit edge comes back at bar 18. The near and far panes
    # catch different parts of the same bank as the camera slides aft.
    lip = _light(sc,'Sunlit ice',(0.,3.85,0.),(18.,-19.3,18.),(.03,.71,.71),
                 (24.,5.8),5420.,5430,(1.,.99,.93))
    _passage(lip,[(-4,.53),(10,.14),(23,.25),(29,1.),(40,.88),(53,.51),(68,.81),(96,.53)])
    _fray(lip,1.,.71,2.9,1.88,1.32)
    high = _light(sc,'High ice',(0.,5.7,0.),(1.,-15.65,25.6),(.92,.41,.17),
                  (7.35,4.16),110.,9280,(.59,.805,1.))
    high.rotation_euler.rotate_axis('Z',-.182)
    _passage(high,[(-6,.4),(11,.12),(26,.35),(34,1.),(46,.65),(58,.27),(77,.99),(92,.90)])
    _fray(high,.78,2.17,3.9,3.25,.94,(.475,.542,.027))
    _billows(high,(4.4,.508,0.),.46,1.25,1.77)
    east = _light(sc,'East',(0.,5.7,0.),(26.7,-12.94,.9),(.52,.84,.28),
                  (8.,3.27),36.,8000,(.76,1.,1.))
    east.rotation_euler.rotate_axis('Z',-1.04)
    _passage(east,[(-1,.57),(18,.22),(29,.73),(44,.9),(65,.35),(86,.52)])
    _fray(east,1.61,1.8,4.3,2.,.0,(.45,.555,.027))
    _billows(east,(6.,.95,.0),.321,-1.56,2.03)


def apply():
    sc = bpy.context.scene
    _track(sc)
    _breathe(sc)
    _returns(sc)
    _skin()
    sc.view_settings.exposure -= .05
    sc.render.filter_size = 1.24
    samples = sc.cycles.samples
    filmlook.quality(sc,'medium',threshold=.028)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc,shutter=1./3.)
    sc.frame_set(sc.frame_current)


def _skin_chart():
    """A developed patch of the forward barrel, at 2 mm per texel.
    The three bands carry pigment loss, polish and shallow relief. The fasteners
    are flush and painted over. Only their seats read through the filler.
    """
    import numpy as np
    rng = np.random.default_rng(19730630)
    w,h = 3072,1536
    x = 6.10 + (np.arange(w,dtype='f')+.5)*.002
    y = -.69 + (np.arange(h,dtype='f')+.5)*.002
    u,v = x[None,:],y[:,None]
    chart = np.empty((h,w,4),dtype='f')
    soil,rough,relief,alpha = chart.transpose(2,0,1)
    alpha.fill(1.)

    def bell(d):
        return np.exp(-d*d)

    def field(nx,ny):
        # A few different lengths of waviness between adjacent frames.
        a = rng.standard_normal((ny,nx)).astype('f')
        def stretch(a,size):
            t = np.linspace(0,a.shape[0]-1.001,size,dtype='f')
            i = t.astype('i')
            r = (t-i).astype('f')[:,None]
            r = r*r*(3.-2.*r)
            return a[i]*(1.-r) + a[i+1]*r
        return stretch(stretch(a.T,w).T,h)

    laid = field(15,8)
    buff = field(26,137)
    tool = field(89,65)
    # The edges of each paint batch follow the existing joints.
    centre = (u>8.02) & (u<10.97)
    top = v < .405
    soil[:] = .046+.013*laid+.012*buff+.004*tool
    soil += np.where(centre, np.where(top,.043,-.015),np.where(top,-.025,.018))
    rough[:] = .43+.072*laid+.08*buff+.02*tool + np.where(centre,.12,-.07)
    relief[:] = .50+.103*field(31,19)+.024*tool+.014*buff

    def patch(a,b,dx,dy):
        i,j = np.searchsorted(x,(a-dx,a+dx))
        k,l = np.searchsorted(y,(b-dy,b+dy))
        return (slice(k,l),slice(i,j)),u[:,i:j]-a,v[k:l,:]-b

    def seat(a,b,weight):
        s,dx,dy = patch(a,b,.018,.018)
        r = np.sqrt(dx*dx+dy*dy)
        lip = bell((r-.0044)/.00155)
        pit = bell(r/.0045)
        halo = bell(r/.010)
        soil[s] += weight*(.43*lip+.126*pit+.06*halo)
        rough[s] += weight*(.27*halo-.19*pit)
        relief[s] += weight*(.084*lip-.119*pit-.095*halo)

    def streak(a,b,length,width,drift,k):
        s,dx,dy = patch(a+length*.5,b,length*.53,abs(drift)+.055)
        f = dx/length+.5
        d = dy-drift*f
        dry = bell(d/(width*(1+1.5*f)))*np.clip(f*35,0,1)*np.clip(1-f,0,1)**1.4
        drag = k*dry*np.clip(1+.25*buff[s]+.15*tool[s],.05,1.45)
        soil[s] += drag
        rough[s] += drag*.71

    # Clamped butt straps at the two visible ring seams, with small local
    # runs of discoloured stop putty. Wear is heavier around the door.
    for a in (8.02,10.97):
        d = u-a
        relief -= .16*bell(d/.026)
        soil += (.11*bell(d/.005)+.081*bell((d-.006)/.021))*np.clip(.72+.29*buff,0,1.3)
        rough += .16*bell(d/.039)
        for side in (-1,1):
            for i in range(107):
                b = -.56+.025*i
                if side<0 and a<9 and .81<b<1.58: continue
                weight = rng.uniform(.42,1.1)*(.67+.31*sin(b*8.2+a+side))
                seat(a+side*.016+rng.normal(0,.0006),b+rng.normal(0,.00054),weight)
                if side>0 and rng.random()<.083:
                    streak(a+.014,b,rng.uniform(.085,.33),rng.uniform(.003,.011),
                           rng.uniform(-.003,.015),rng.uniform(.086,.182))

    # Small changes of slope where the skin meets the underlying frames.
    for i in (1,2,3,4,5):
        a = 8.02 + base.FRAME_PITCH*i
        d = u-a
        relief -= .088*bell(d/.035)
        z = rng.uniform(-.32,.67)
        for j in range(19):
            seat(a,z+j*.026,rng.uniform(.095,.36))
    # Longitudinal lap above the name, tucked clear of the side lights.
    edge = v-.405
    strip = np.clip((u-6.71)*4.,0.,1.) * np.clip((10.973-u)*150.,0.,1.)
    soil += strip*bell(edge/.00285)*np.clip(.255+.11*tool,.043,.41)
    relief += strip*(.097*bell((edge-.007)/.012)-.131*bell((edge+.008)/.021))
    for a in np.arange(6.92,10.96,.025):
        seat(a,.389+rng.normal(0,.0006),rng.uniform(.23,.86))
    # Wind trails start on the aft jamb or the lower corner of a service cut.
    for a,b,length,width,slope in ((7.91,1.286,.49,.011,.026),(7.90,1.304,.22,.004,.013),
                                   (7.71,.887,.354,.005,.008),(7.93,1.275,.25,.003,.011),
                                   (11.964,1.161,.166,.008,.007),(11.91,.87,.242,.006,.023)):
        streak(a,b,length,width,slope,.172)

    fade = np.clip((u-6.13)*3,0,1)*np.clip((12.16-u)*8.,0,1)
    fade = fade*np.clip((v+.68)*7,0,1)*np.clip((2.37-v)*5,0,1)
    soil *= fade
    rough[:] = .5+(rough-.5)*fade
    relief[:] = .5+(relief-.5)*fade
    np.clip(chart,0.,1.,out=chart)
    im = bpy.data.images.new('S3_Lacquer over filled joints',width=w,height=h,alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(chart.ravel())
    im.update()
    im.pack()
    return im


def _skin():
    # Let more of the remaining oxide print through the white scuff marks
    # along the strake. Preserve the gaps in the actual strokes.
    for ink in ('CHEEK_Oxide','CHEEK_Faded'):
        for node in bpy.data.materials[ink].node_tree.nodes:
            if node.type=='MAP_RANGE' and abs(node.inputs[1].default_value-.386)<.0001:
                node.inputs[1].default_value = .297
                node.inputs[2].default_value = .522

    t = base.paint('CHEEK').node_tree
    bs = next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    n = look._nodes(t)
    co = n('S3_Airframe','TexCoord',-2560,-1810).outputs['Object']
    x,y,z = n('S3_Station','SeparateXYZ',-2350,-1810,co).outputs
    height = n('S3_Datum','Math',-2140,-1970,z,.095,operation='ADD').outputs[0]
    ang = n('S3_Around','Math',-1930,-1910,y,height,operation='ARCTAN2').outputs[0]
    u = n('S3_Aft','MapRange',-1710,-1610,x,6.10,12.244,0.,1.).outputs[0]
    v = n('S3_Arc','MapRange',-1710,-1920,ang,-.69/1.28,2.382/1.28,0.,1.).outputs[0]
    xy = n('S3_Surface','CombineXYZ',-1490,-1690,u,v,0.).outputs[0]
    coat = n('S3_Flush joints','TexImage',-1280,-1690,xy,image=_skin_chart(),extension='EXTEND')
    soil,sheen,h = n('S3_Service','SeparateXYZ',-970,-1710,coat.outputs[0]).outputs
    paint = bs.inputs['Base Color']
    rgb = n('S3_Wash','MixRGB',-510,-1370,soil,paint.links[0].from_socket,(.065,.048,.034,1.))
    t.links.new(rgb.outputs[0],paint)
    val = n('S3_Variation','Math',-725,-1840,sheen,.50,operation='SUBTRACT').outputs[0]
    for i,(key,k) in enumerate((('Roughness',.43),('Coat Roughness',.31))):
        socket = bs.inputs[key]
        r = n('S3_Satin','Math',-470,-1720-i*207,val,k,socket.links[0].from_socket,
              operation='MULTIPLY_ADD',use_clamp=True)
        t.links.new(r.outputs[0],socket)
    # Feed both the ground coat and the existing clearcoat normal.
    prev = bs.inputs['Normal'].links[0].from_socket
    dest = [link.to_socket for link in prev.links]
    bump = n('S3_Frame print','Bump',-490,-2300)
    bump.inputs['Strength'].default_value = .87
    bump.inputs['Distance'].default_value = .00385
    t.links.new(h,bump.inputs['Height'])
    t.links.new(prev,bump.inputs['Normal'])
    for socket in dest:
        t.links.new(bump.outputs[0],socket)
    # Catch the real solar reflection without washing out the top of the
    # door. Keep the stronger mirror finish on the curved metal shield.
    for owner in ('HULL','CHEEK','SLIDER'):
        mat = base.paint(owner)
        for node in mat.node_tree.nodes:
            if node.type=='BUMP' and node.name.startswith('Skin_'):
                node.inputs['Strength'].default_value = .59
            if node.type=='BSDF_PRINCIPLED' and owner!='SLIDER':
                node.inputs['Coat Weight'].default_value = .42
                node.inputs['Coat IOR'].default_value = 1.39
                node.inputs['Specular IOR Level'].default_value = .385
