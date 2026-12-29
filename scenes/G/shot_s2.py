"""Keeping station · The Moon above a blade of silver."""
from math import radians, sin, cos, tan, pi

import bpy
import numpy as np
from mathutils import Vector
import base
import filmlook
import shared
import shot_s2_flame

# The orientation on the last frame of the chosen S1.
MM = 468.
ROLL = -69.75
FOCUS = 1320.
STOP = 8.


def _chase(cam):
    # The solar plane remains constrained to translation only. Ease the
    # pan as the green comes back, into a held disc for the cut at bar 56.
    cam.animation_data_clear()
    d = cam.data
    d.lens = MM
    d.dof.focus_distance = FOCUS
    # At f/8 the wing and infinity both fall inside the 0.024 mm circle.
    filmlook.dof(cam, 'medium', fstop=STOP)
    for f in range(-1, 143):
        t = (f - 1.)/139.
        pan = 1. - (1. - t)**2 * (1. + 1.19*t)
        # A little inertia in the head, two or three pixels in 4K.
        u = .393 + .156 * pan + (2.1*sin(.075*f) + .56*sin(.214*f)) / 3840.
        v = .311 + .108 * pan - .023*sin(pi*t)**2 + (1.8*sin(.089*f-1.2) + .36*sin(.26*f)) / 2160.
        glide = t * (.50 + t * (1.65 - 1.15*t))
        side = 1.61 * t
        dx = .74 - 1.51 * glide + side * cos(radians(ROLL))
        dy = .30 - .57 * glide + side * sin(radians(ROLL))
        cam.location, orient = base.chase_pose(dx, dy, u, v, ROLL, MM)
        cam.rotation_euler = orient.to_euler('XYZ', cam.rotation_euler)
        for channel in ('location', 'rotation_euler'):
            cam.keyframe_insert(channel, frame=f)
    for fc in cam.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'


def _trim(name, factor):
    lamp = bpy.data.objects.get(name)
    if lamp and lamp.type == 'LIGHT':
        lamp.data.energy *= factor


def _zenith():
    """The chase lens sees only the highest few degrees of the AIR shell.
    Retain its long blue/violet gradient and shear. The very dilute column
    above the aircraft scatters light around the actual solar direction.
    All reflected paths still see the original complete twilight rim.
    """
    # Put the upper boundary between the eclipse and the shadow filter.
    # Keep the sides at 550 km so the dip and far rim are unaffected.
    roof = bpy.data.objects['AIR_EMIT_G.Horizon'].data
    for vertex in roof.vertices:
        if vertex.co.z > 0:
            vertex.co.z = 150000.
    roof.update()
    tree = base.air_mat().node_tree
    nodes = tree.nodes
    link = tree.links.new
    out = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
    old = out.inputs[0].links[0].from_socket
    def node(kind, name, x, y):
        n = nodes.new('ShaderNode'+kind)
        n.name = n.label = 'S2 '+name
        n.location = old.node.location + Vector((x,y))
        return n
    dist = node('VectorMath','Separation',-1060,-620)
    dist.operation = 'DISTANCE'
    incoming = node('NewGeometry','Sightline',-1280,-620).outputs['Incoming']
    link(incoming,dist.inputs[0])
    dist.inputs[1].default_value = -base.U
    angle = node('Math','Angular width',-850,-620)
    angle.operation = 'MULTIPLY'
    link(dist.outputs['Value'],angle.inputs[0])
    angle.inputs[1].default_value = 83.
    square = node('Math','Forward scatter',-640,-620)
    square.operation = 'MULTIPLY_ADD'
    for i in (0,1):
        link(angle.outputs[0],square.inputs[i])
    square.inputs[2].default_value = 1.
    falloff = node('Math','Falloff',-420,-620)
    falloff.operation = 'POWER'
    link(square.outputs[0],falloff.inputs[0])
    falloff.inputs[1].default_value = -1.72
    air = node('VectorMath','Thin column',-420,-310)
    air.operation = 'MULTIPLY'
    link(nodes['High path'].outputs[0],air.inputs[0])
    air.inputs[1].default_value = (.48,.54,.45)
    shear = nodes['High shear']
    shear.inputs[1].default_value = (.42,.49,.69,1.)
    shear.inputs[2].default_value = (1.58,1.51,1.31,1.)
    mix = node('MixRGB','Sky near the Sun',-190,-350)
    mix.blend_type = 'ADD'
    link(falloff.outputs[0],mix.inputs[0])
    link(air.outputs[0],mix.inputs[1])
    mix.inputs[2].default_value = (.062,.106,.182,1.)
    # A shallow change in the height of scattering air. Weight the existing
    # wind shear by distance along and across the layer in sky coordinates.
    def axis(deg):
        return base.Q @ Vector((cos(radians(deg)),sin(radians(deg)),0))
    centre = (base.U - .028*axis(ROLL) + .009*axis(ROLL+90)).normalized()
    vec = node('VectorMath','To high air',-1030,-970)
    vec.operation = 'ADD'
    link(incoming,vec.inputs[0])
    vec.inputs[1].default_value = centre
    normal = axis(ROLL+71.)
    height = node('VectorMath','Crosswind',-820,-1130)
    height.operation = 'PROJECT'
    link(vec.outputs[0],height.inputs[0])
    height.inputs[1].default_value = normal
    reach = node('VectorMath','Layer depth',-610,-1140)
    reach.operation = 'SCALE'
    link(height.outputs[0],reach.inputs[0])
    reach.inputs['Scale'].default_value = 4.4
    width = node('VectorMath','Angular distance',-400,-940)
    width.operation = 'DISTANCE'
    link(vec.outputs[0],width.inputs[0])
    link(reach.outputs[0],width.inputs[1])
    fade = node('MapRange','Thin aerosol',-190,-950)
    fade.interpolation_type = 'SMOOTHERSTEP'
    link(width.outputs['Value'],fade.inputs[0])
    fade.inputs[1].default_value = .024
    fade.inputs[2].default_value = 0.
    shear_mask = node('Math','Optical depth',-190,-1320)
    shear_mask.operation = 'MULTIPLY_ADD'
    link(nodes['Thin air'].outputs[0],shear_mask.inputs[0])
    shear_mask.inputs[1].default_value = 2.3
    shear_mask.inputs[2].default_value = -.68
    shear_mask.use_clamp = True
    strength = node('Math','Overhead shear',20,-960)
    strength.operation = 'MULTIPLY'
    link(fade.outputs[0],strength.inputs[0])
    link(shear_mask.outputs[0],strength.inputs[1])
    haze = node('MixRGB','Sheared light',225,-760)
    haze.blend_type = 'ADD'
    link(strength.outputs[0],haze.inputs[0])
    link(mix.outputs[0],haze.inputs[1])
    haze.inputs[2].default_value = (.008,.011,.022,1.)
    sky = node('Emission','Zenith',450,-350)
    link(haze.outputs[0],sky.inputs[0])
    link(nodes['Gain'].outputs[0],sky.inputs[1])
    split = node('MixShader','Direct sightline',680,0)
    link(node('LightPath','Path',20,420).outputs['Is Camera Ray'],split.inputs[0])
    link(old,split.inputs[1])
    link(sky.outputs[0],split.inputs[2])
    link(split.outputs[0],out.inputs[0])
    out.location.x = split.location.x + 240


def _limb():
    """Small, fixed hydrogen prominences above the occulted chromosphere.
    Sculpt their radiance in the original, north-up coronal mesh. The
    Moon still cuts them off, including the relief along its limb.
    """
    mesh = bpy.data.objects[base.SUN_PREFIXES[0]+'.corona'].data
    attr = mesh.attributes[base.SUN_PREFIXES[0]+'.radiance'].data
    xyz = np.empty((len(mesh.vertices),3),dtype='f')
    rgb = np.empty_like(xyz)
    mesh.vertices.foreach_get('co',xyz.ravel())
    attr.foreach_get('vector',rgb.ravel())
    x,y = xyz.T[:2]
    r = np.hypot(x,y)
    a = np.arctan2(y,x)
    t = a - radians(base.NORTH)
    h = np.hypot(r*np.cos(t)-base.MOON[0], r*np.sin(t)-base.MOON[1]) - shared.MOON_RATIO
    # Retain a little more density in the valleys immediately outside
    # the limb, so the overexposed shoulders stay separated.
    rgb *= (1.-.28*np.exp(-((h-.09)/.24)**2))[:,None]
    # Reconstructed angles, heights and brightness. Use narrow doubled
    # arches with footpoints under the limb, a fine spray to one side.
    for theta,top,span,power,slope in ((215.,.027,.016,13.,-.25),
                                        (259.7,.034,.026,14.,.46),
                                        (266.,.012,.010,7.,-.14),
                                        (330.,.028,.021,17.,-.39)):
        select = (abs(h)<.075) & (np.cos(a-radians(theta))>.995)
        z = h[select]
        s = np.sin(a[select]-radians(theta)) - slope*z
        d = np.hypot(s/span, (z+.012)/(top+.012))
        v = np.exp(-((d-1.)/.225)**2) + .34*np.exp(-((d-.58)/.26)**2)
        v *= .77+.23*np.sin(230*s+84*z)
        v += .21*np.exp(-((s+.78*span)/.022)**2-(z/.016)**2)
        # The dense prominences absorb part of the white continuum.
        rgb[select] *= np.exp(-.92*v[:,None])
        rgb[select] += (power*v[:,None])*[1.,.004,.047]
    attr.foreach_set('vector',rgb.ravel())
    mesh.update()


def _glass(scene):
    # Lift the dimmer facets of the prismatic lens. Keep its electrical
    # power, the shuttering by the hood and the slight supply ripple.
    mesh = bpy.data.objects['G_001.Starboard.Nav'].data
    lens = next(a for a in mesh.attributes if 'filament' in a.name)
    values = np.empty(len(lens.data),dtype='f')
    lens.data.foreach_get('value',values)
    lens.data.foreach_set('value',np.clip(1.8*values**.58,0.,1.))
    mesh.update()
    tree = scene.node_tree
    halo = tree.nodes['FILM_lens_halation']
    halo.inputs['Tint'].default_value = (1.,.86,.78,1.)
    # A short, colour-preserving flare over the film's broader halation.
    # Derive it solely from highlights, so it goes out under the hood.
    src = halo.inputs[0].links[0].from_socket
    x,y = halo.location
    hot = tree.nodes.new('CompositorNodeMixRGB')
    hot.name = 'S2 Bright sources'
    hot.location = (x-550,y-600)
    hot.blend_type = 'SUBTRACT'
    hot.use_clamp = True
    hot.inputs[0].default_value = 1.
    tree.links.new(src,hot.inputs[1])
    hot.inputs[2].default_value = (.66,.66,.66,1.)
    spread = filmlook._blur(tree,'S2 Inner scatter',hot.outputs[0],9.,x-360,y-600)
    add = tree.nodes.new('CompositorNodeMixRGB')
    add.name = 'S2 Emulsion'
    add.location = (x-180,y-430)
    add.blend_type = 'ADD'
    add.inputs[0].default_value = .24
    tree.links.new(src,add.inputs[1])
    tree.links.new(spread,add.inputs[2])
    tree.links.new(add.outputs[0],halo.inputs[0])


def _breath():
    """Increase only the scattered portion of the existing root light.
    Preserve its timing, the radiance of the streamers and their structure."""
    root = base.solar_root()
    if not root:
        return
    prefix = root.name.rsplit('.', 1)[0]
    for suffix, gain in (('.corona', 3.75), ('.moon', 2.15)):
        mat = bpy.data.materials.get(prefix + suffix)
        tree = mat.node_tree if mat and mat.use_nodes else None
        if not tree or not tree.animation_data or not tree.animation_data.action:
            continue
        node = tree.nodes.get('Root glare')
        if not node:
            continue
        path = node.outputs[0].path_from_id('default_value')
        for curve in tree.animation_data.action.fcurves:
            if curve.data_path == path:
                for key in curve.keyframe_points:
                    key.co[1] *= gain
                curve.update()


def _tip(scene):
    """One low opening in the bright southern horizon, seen in the varnish
    that curves round the lamp. Let it travel inboard into the existing band.
    Keep the hood itself and the glazed port on the original light."""
    receiver = bpy.data.collections.new('S2_Starboard wing')
    for ob in scene.objects:
        if ob.type != 'MESH':
            continue
        if ob.name.startswith(('TRIM_Starboard.', 'BLADE_Right.', 'G_001.Starboard.Tip',
                               'G_001.Starboard.Ogive', 'G_001.Starboard.Elevon',
                               'G_001.Starboard.Skin.', 'G_001.Starboard.HingeSeal')):
            receiver.objects.link(ob)
    light = bpy.data.lights.new('S2_Southern opening', 'AREA')
    ob = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(ob)
    ob.light_linking.receiver_collection = receiver
    light.shape = 'RECTANGLE'
    light.size, light.size_y = 6.2, 1.45
    light.color = (.54, .786, 1.)
    # Keep the low strip specular. Its occasional grazing diffuse hits
    # otherwise leave bright mottling on the quiet panel behind the lip.
    light.diffuse_factor = 0.
    ob.visible_diffuse = False
    light.cycles.max_bounces = 0
    opening = base.world((base.LAMP_X,base.LAMP_Y,base.LAMP_Z))
    angle = radians(-23.)
    direction = base.world((sin(angle),cos(angle),0))
    direction.z = -tan(radians(8.))
    side = direction.cross(Vector((0,0,1))).normalized()
    ob.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    for f, travel, watts in ((-28,4.4,390.),(1,2.6,540.),(34,0.,610.),(70,-2.9,475.),
                             (111,-5.,210.),(152,-6.7,168.)):
        ob.location = opening + direction*10. + side * travel
        ob.keyframe_insert('location',frame=f)
        light.energy = 2.4 * watts
        light.keyframe_insert('energy',frame=f)


def apply():
    scene = bpy.context.scene
    _chase(scene.camera)
    _trim('G_LAMP_Cool', 1.1)
    _trim('G_LAMP_Warm', 1.58)
    _trim('BLADE_LAMP_Southern band', 4.35)
    _trim('PODS_LAMP_SouthernRim', 1.72)
    _tip(scene)
    # The cruise flame at the four exits (shot_s2_flame.py).
    shot_s2_flame.add(scene)
    _zenith()
    _glass(scene)
    _limb()
    scene.world.node_tree.nodes['LOOK_Diffuse sky'].inputs['Strength'].default_value = .61
    blade = bpy.data.lights['BLADE_LAMP_Southern band']
    for f, tint in ((-12,(.66,.84,1.)),(54,(1.,.8,.57)),(112,(1.,.84,.67)),(159,(.67,.82,1.))):
        blade.color = tint
        blade.keyframe_insert('color',frame=f)
    _breath()
    scene.view_settings.exposure = .10
    filmlook.motion_blur(scene)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.033)
    # Smooth direct emission dominates this field. Let the adaptive
    # sampler finish there early and concentrate on the moving edges.
    scene.cycles.adaptive_min_samples = 10
    scene.cycles.samples = samples
    scene.frame_set(1)
