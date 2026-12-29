"""Four seconds, S3. A hand clears 2.05."""
import math

import bpy
import numpy as np
from mathutils import Vector, Quaternion

import base
import craft
import filmlook


def _camera(camera, *, focal=105.5, stop=55., dist=.339,
            image=(.0034, -.0146), aim=(.0006, -.0138), roll=4.6, push=.0021):
    # Find the reflected knuckle first. Push towards the short tick, crossing
    # a few mm to port to follow the reflected cuff before the fingers lift.
    first = base.reflection_camera(dist, base.dial(*image))
    mark = base.needle_tip(2.05, r=.04050, d=base.SCALE_D)
    axis = (mark - first).normalized()
    travel = axis * push - .0055 * base.MACH_RIGHT + .0007 * base.UP
    direction = (base.dial(*aim, -.0076) - first).normalized()
    orientation = direction.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), math.radians(roll))
    camera.animation_data_clear()
    camera.constraints.clear()
    c = camera.data
    c.animation_data_clear()
    c.type = 'PERSP'
    c.sensor_width = 36.
    c.sensor_fit = 'HORIZONTAL'
    c.shift_x = c.shift_y = 0.
    c.lens = focal
    camera.rotation_mode = 'XYZ'
    c.dof.use_dof = True
    c.dof.focus_object = None
    # Effective stop at macro extension. Even at f/32 the virtual hand
    # at almost a metre tends to merge into a single shape on the glass.
    c.dof.aperture_fstop = stop
    c.dof.aperture_blades = 8
    # Keep the index fixed throughout the push. Bias focus 1.65 mm off
    # that plane towards the hub to hold the screw and both ends of the 2.05.
    for f, g in ((-6, -.012), (1, 0), (15, .181), (29, .614), (43, .912),
                 (57, .986), (71, 1), (90, 1.006)):
        eye = first + travel * g
        correction = axis.rotation_difference((mark - eye).normalized())
        camera.location = eye
        camera.rotation_euler = (correction @ orientation).to_euler()
        camera.keyframe_insert('location', frame=f)
        camera.keyframe_insert('rotation_euler', frame=f)
        c.dof.focus_distance = (mark - eye).dot(correction @ direction) - .00165
        c.keyframe_insert('dof.focus_distance', frame=f)
    # A little give in the mount, less than the printed width of the tick.
    craft.sway(camera, index=0, amplitude=.00025, frames_per_swing=29, seed=81, frame=90)
    craft.sway(camera, index=2, amplitude=.00029, frames_per_swing=34, seed=52, frame=90)


def _release():
    # Spread at the first joints, with the pads still on their own cylinders.
    # Use the original rest positions as the weights, including the nails.
    hand = bpy.data.objects.get('REACH_Right_hand')
    if not hand:
        return
    mesh = hand.data
    rest = np.empty((len(mesh.vertices), 3), dtype='f')
    mesh.vertices.foreach_get('co', rest.ravel())
    offsets = np.zeros(len(rest), dtype='f')
    for digit, splay, root in [('Index',-3.8,11), ('Middle',-.95,10),
                               ('Ring',1.65,17), ('Little',4.15,26)]:
        group = hand.vertex_groups['REACH_' + digit].index
        idx = [v.index for v in mesh.vertices if any(m.group == group for m in v.groups)]
        t = np.clip((root - 1000 * rest[idx,0] - 3.) / 33., 0., 1.)
        offsets[idx] = .001 * splay * t*t*(3.-2.*t)
    for key in mesh.shape_keys.key_blocks:
        frame = int(key.name[-2:]) if key.name[-2:].isdigit() else 1
        if frame > 46:
            continue
        t = np.clip((frame - 29.) / 17., 0., 1.)
        pts = np.empty_like(rest)
        key.data.foreach_get('co', pts.ravel())
        pts[:,1] += offsets * (1.-t*t*(3.-2.*t))
        key.data.foreach_set('co', pts.ravel())
    # Keep the grip, lever travel and release on their beats. Give the
    # wrist and its shadow a little longer to come to rest afterwards.
    def ease(x):
        u = max(0., x-43.)
        return x + .34 * u*u/(u+8.)
    for ob in bpy.data.collections['REACH'].objects:
        for owner in (ob, ob.data.shape_keys):
            if not owner or not owner.animation_data or not owner.animation_data.action:
                continue
            for fc in owner.animation_data.action.fcurves:
                for k in fc.keyframe_points:
                    for p in (k.co, k.handle_left, k.handle_right):
                        p.x = ease(p.x)
                fc.update()


def _print():
    m = bpy.data.materials.get('MACH_EMIT_Hairline')
    if not m:
        return
    tree = m.node_tree
    tint = craft.principled(m).inputs['Base Color']
    mul = tree.nodes.new('ShaderNodeVectorMath')
    mul.name = 'S3_Fine divisions'
    mul.operation = 'SCALE'
    mul.inputs['Scale'].default_value = 1.15
    mul.location = (tint.node.location.x - 205, tint.node.location.y + 120)
    tree.links.new(tint.links[0].from_socket, mul.inputs[0])
    tree.links.new(mul.outputs[0], tint)


def _reflected_outline(sc, edge):
    """Project the moving hand cage into the flat part of the actual mirror.

    Take the convex envelope in 64 directions. Leave some room for the
    circle of confusion and roll off over 4 mm outside the envelope. Keep
    ring correspondence through the release even at the edge of the dial.
    """
    hand = bpy.data.objects['REACH_Right_hand']
    keys = hand.data.shape_keys
    poses = np.empty((len(keys.key_blocks),len(hand.data.vertices),3),'f')
    for block, pos in zip(keys.key_blocks, poses):
        block.data.foreach_get('co',pos.ravel())
    poses = poses[:,::8].copy()
    poses[1:] -= poses[0]
    theta = np.arange(64)*math.tau/64
    normals = np.stack((np.cos(theta), np.sin(theta)))
    axes = np.array([base.MACH_RIGHT, base.UP, base.MACH_N]).T
    def loc(ob, f):
        return np.array([fc.evaluate(f) for fc in ob.animation_data.action.fcurves
                         if fc.data_path == 'location'])
    for f in (1,8,15,22,28,32,35,38,40,42,44,46,48,50,52,54,56,58,61,65,69,74,80,84):
        weights = [1.] + [fc.evaluate(f) for fc in keys.animation_data.action.fcurves]
        verts = np.einsum('i,ijk->jk',weights,poses)
        pts = (verts + loc(hand,f) - base.MACH[:]) @ axes
        eye = (loc(sc.camera,f) - base.MACH[:]) @ axes
        projected = eye[:2] + (pts[:,:2] - eye[:2])*eye[2]/(eye[2]+pts[:,2:])
        mid = projected.mean(axis=0)
        mid *= min(1.,.031 / np.linalg.norm(mid))
        rays = edge[:,:2]-mid
        limit = np.maximum(.0009, ((projected-mid) @ normals).max(axis=0))
        den = np.maximum(1.e-7,rays @ normals)
        def fit(margin, clip):
            t = np.minimum(clip, ((limit+margin)/den).min(axis=1))
            return np.column_stack((mid + t[:,None]*rays, np.zeros(len(edge))))
        yield f, np.r_[mid,0.], fit(.005,.985), fit(.001,.96)


def _track(ob, frames):
    # The reflection translates in panel coordinates. Its contour changes
    # as the fingers uncurl. The optical datum and surface normal never move.
    ob.shape_key_add(name='Basis',from_mix=False)
    for i,(f,centre,points) in enumerate(frames):
        if centre.any():
            ob.location = centre
            ob.keyframe_insert('location',frame=f)
        key = ob.shape_key_add(name='Reflection %02d'%f, from_mix=False)
        key.data.foreach_set('co',np.asarray(points-centre,dtype='f').ravel())
        for j in range(max(0,i-1),min(len(frames),i+2)):
            key.value = float(i==j)
            key.keyframe_insert('value',frame=frames[j][0])
    # Blender can put location and shape keys in different slots of the
    # same action. Linear interpolation on both keeps the contours sewn.
    for bag in ob.data.shape_keys.animation_data.action.layers[0].strips[0].channelbags:
        for fc in bag.fcurves:
            for k in fc.keyframe_points:
                k.interpolation='LINEAR'


def _reflection(sc):
    """Allocate more glossy paths to the reflected hand at the same spp.

    Partition the single plane along the projected hand. The REACH image
    itself still comes from a real bounce to the fully posed, lit 3D hand.
    This is a sampling matte, with no image texture, second pane or duplicate
    reflection. Retain the original glass-to-face transmission everywhere.
    """
    cover = bpy.data.objects.get('MACH_Cover')
    hand = bpy.data.objects.get('REACH_Right_hand')
    if not cover or not hand:
        return
    me = cover.data
    surface = me.materials[0]
    nt = surface.node_tree
    # Use the common glass datum for the wipe and every speck of oil.
    for node in nt.nodes:
        if node.type == 'TEX_COORD' and not node.object:
            node.object = cover.parent
        if node.type == 'OBJECT_INFO':
            for link in list(node.outputs['Random'].links):
                link.to_socket.default_value = .414
                nt.links.remove(link)
    # No high-angle GGX skirt on the image. Let the macro lens resolve
    # the edge instead of the long tails of the microfacet distribution.
    gloss = next(n for n in nt.nodes if n.label=='Single reflection')
    gloss.distribution = 'BECKMANN'
    rgb = gloss.inputs['Color']
    weight = nt.nodes.new('ShaderNodeAttribute')
    weight.attribute_name = 'REACH_image'
    weight.location = (gloss.location.x-690,gloss.location.y-110)
    gain = nt.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY_ADD'
    gain.label = 'More paths into the reflected fingers'
    gain.location = (gloss.location.x-460,gloss.location.y-110)
    nt.links.new(weight.outputs['Fac'],gain.inputs[0])
    gain.inputs[1].default_value = .86
    gain.inputs[2].default_value = 1.
    scale = nt.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.location = (gloss.location.x-225,gloss.location.y-110)
    if rgb.is_linked:
        nt.links.new(rgb.links[0].from_socket,scale.inputs[0])
    else:
        scale.inputs[0].default_value = rgb.default_value[:3]
    nt.links.new(gain.outputs[0],scale.inputs['Scale'])
    nt.links.new(scale.outputs[0],rgb)
    # Balance the gain on the reflected skin, leaving the cuff return
    # untouched. The reflected pores fall well below the blur circle.
    for name in ('Warm_bare_skin','Trimmed_nails','Vellus'):
        m = bpy.data.materials['REACH_'+name]
        tree = m.node_tree
        bs = craft.principled(m)
        bs.inputs['Subsurface Weight'].default_value=0.
        bs.inputs['Specular IOR Level'].default_value *= .5
        for link in list(bs.inputs['Normal'].links):
            tree.links.remove(link)
        c = bs.inputs['Base Color']
        dim = tree.nodes.new('ShaderNodeVectorMath')
        dim.operation = 'SCALE'
        dim.location = (bs.location.x-205,bs.location.y+130)
        dim.inputs['Scale'].default_value = .445
        tree.links.new(c.links[0].from_socket,dim.inputs[0])
        tree.links.new(dim.outputs[0],c)
    # Retain the edge roll, replacing only the central n-gon with a pair
    # of meshes sharing the exact boundary at every subframe.
    vertices = np.array([v.co[:] for v in me.vertices])
    ring = list(max(me.polygons,key=lambda p:len(p.vertices)).vertices)
    n = len(ring)
    outline = list(_reflected_outline(sc,vertices[ring]))
    def band(a,b):
        return [(a+i,b+i,b+(i+1)%n,a+(i+1)%n) for i in range(n)]
    faces = [p.vertices[:] for p in me.polygons if len(p.vertices)<n]
    rim = np.vstack((vertices,outline[0][2]))
    me.clear_geometry()
    me.from_pydata(rim.tolist(),[],faces+band(len(vertices),0))
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    me.update()
    # Keep the roll stationary. Only its inner tessellation follows the
    # edge of the sampling region.
    patch = bpy.data.meshes.new('REACH_Hand in glass')
    image = bpy.data.objects.new(patch.name,patch)
    bpy.data.collections['REACH'].objects.link(image)
    image.parent = cover.parent
    patch.from_pydata(np.vstack((outline[0][2],outline[0][3],outline[0][1])).tolist(),
                      [],band(n,0)+[(2*n,n+i,n+(i+1)%n) for i in range(n)])
    patch.materials.append(surface)
    strength = patch.attributes.new('REACH_image','FLOAT','POINT')
    strength.data.foreach_set('value',np.r_[np.zeros(n),np.ones(n+1)].astype('f'))
    patch.update()
    # The trim lamp shines directly through the thin plate. Account for
    # its throughput at the light and skip the costly second wipe lookup.
    cover.visible_shadow = image.visible_shadow = False
    _track(cover,[(f,np.zeros(3),np.vstack((vertices,outer))) for f,_,outer,_ in outline])
    _track(image,[(f,c,np.vstack((outer,inner,c))) for f,c,outer,inner in outline])


def _power(name, factor):
    lamp = bpy.data.objects.get(name)
    if not lamp or lamp.type != 'LIGHT':
        return
    d = lamp.data
    action = d.animation_data and d.animation_data.action
    if action:
        for curve in action.fcurves:
            if curve.data_path == 'energy':
                for key in curve.keyframe_points:
                    key.co_ui = (key.co.x, key.co.y * factor)
                curve.update()
                return
    d.energy *= factor


def _glow(name, factor):
    # Individual dimmers on the scale, the wheels and the luminous blade.
    m = bpy.data.materials.get('MACH_EMIT_' + name)
    if not (m and m.use_nodes):
        return
    tree = m.node_tree
    for node in list(tree.nodes):
        if node.type != 'BSDF_PRINCIPLED':
            continue
        s = node.inputs['Emission Strength']
        if not s.is_linked:
            s.default_value *= factor
            continue
        dim = tree.nodes.new('ShaderNodeMath')
        dim.name = 'S3_Dimmer'
        dim.operation = 'MULTIPLY'
        dim.location = (node.location.x - 190, node.location.y - 500)
        dim.inputs[1].default_value = factor
        tree.links.new(s.links[0].from_socket, dim.inputs[0])
        tree.links.new(dim.outputs[0], s)


def _strip(sc, name, loc, target, wh, watts, rgb, spread, link, glossy=False):
    receivers = bpy.data.collections.get(link)
    if not receivers:
        return
    d = bpy.data.lights.new('S3_' + name, 'AREA')
    d.shape = 'RECTANGLE'
    d.size, d.size_y = wh
    d.energy = watts
    d.color = rgb
    d.cycles.max_bounces = 1
    d.spread = math.radians(spread)
    ob = bpy.data.objects.new(d.name, d)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    ob.light_linking.receiver_collection = receivers
    ob.visible_glossy = glossy


def _light(sc):
    # Hold the outer enamel back in the blue. Let the moving hand change
    # what we see in the glass. Keep the index itself out of its shadow.
    sc.view_settings.exposure = .65
    for name, factor in (
            ('PANEL_LAMP_starboard', .24), ('LOOK_Starboard sill', .43),
            ('LOOK_Starboard pane', .39), ('LOOK_Lower horizon', .27),
            ('LOOK_Window return', .41), ('LOOK_Hood lip', .09),
            ('LOOK_Aft horizon', .78), ('LOOK_Projector return', .084),
            ('LOOK_Quadrant return', .421), ('LOOK_Map light', .18),
            ('LOOK_Upper', 1.68), ('PANEL_LAMP_trim', .29)):
        _power(name, factor)
    sky = bpy.data.lights.get('LOOK_Aft horizon')
    if sky:
        level = sky.energy
        for f, gain in ((1,1.), (66,1.), (84,1.27), (90,1.28)):
            sky.energy = level*gain
            sky.keyframe_insert('energy',frame=f)
    for name, gain in (('Legend', .455), ('Scale', .308), ('Ink', .82),
                       ('OldInk', .80), ('Blade', 1.25), ('Hairline', .422)):
        _glow(name, gain)
    d = base.dial
    # Low end of the instrument light guide, and the slit of daylight
    # reflected in the watchmaker's screw. Flag spill off the controls.
    _strip(sc, 'Lower lamp', d(-.035, -.046, .053), d(-.016, -.033, -.008),
           (.026, .010), .00107, (1., .47, .197), 24, 'MACH')
    _strip(sc, 'Sill', d(.054, .018, .062), d(0., 0., -.004),
           (.031, .005), .00083, (.44, .71, 1.), 16, 'MACH', True)
    # Keep the reflected rectangle entirely off the glass. Only the
    # rolled seat and the irregularities in the wiped edge pick it up.
    _strip(sc, 'Window edge', d(-.162, .022, .158), d(-.044, .004, 0.),
           (.021, .022), .000092, (.227, .64, 1.), 24, 'MACH', True)
    # The reflected hand passes between thin returns from the map housing
    # and the starboard side of the quadrant. Keep the pads in the light
    # until the release, without lighting the four caps behind the tick.
    _strip(sc, 'Cuff', (7.101, .143, .082), (7.337, -.081, -.062),
           (.094, .043), .109, (1., .809, .645), 21, 'REACH')
    # A narrow return from the map housing. The watch clears its lower
    # edge as the sleeve slides back into the pilot's lap.
    twill = bpy.data.objects.get('REACH_Flying_suit')
    if twill:
        cloth = bpy.data.collections.new('S3_Cloth')
        cloth.objects.link(twill)
        _strip(sc, 'Cuff return', (6.99, .056, -.088), (7.485, -.225, .004),
               (.068, .037), .091, (1., .638, .437), 12, cloth.name)
    _strip(sc, 'Fingers', (7.002, -.195, -.025), (7.136, -.011, -.097),
           (.022, .056), .167, (1., .864, .594), 24, 'REACH', True)
    _strip(sc, 'Rim', (6.949, .197, -.168), (7.125, -.015, -.122),
           (.039, .016), .032, (.867, .902, 1.), 18.3, 'REACH', True)


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _release()
    _print()
    _light(sc)
    _reflection(sc)
    # Take the close-up paths and keep the production sample cap.
    cap = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = cap
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 3
    sc.cycles.max_bounces = 5
    filmlook.motion_blur(sc, .50)
    sc.render.compositor_device = 'CPU'
