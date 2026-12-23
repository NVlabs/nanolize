"""S4, Columbia alone. Stay on the glass while the two probes slide by."""
import bpy
import numpy as np
from mathutils import Vector
import base
import filmlook


# Metres aft, across and down in a frame frozen halfway through the yaw.
# Then the location of Columbia's shoulder on the screen and roll in degrees.
# Let the bell travel across the top of frame while the probes close in.
HEAD = (3.79, -1.53, 1.015, .488, .598, -14.5)
TAIL = (4.21,  1.745, 1.565, .525, .566, -2.25)
STOP = 5.8
LAST = 105


def lens(f):
    # Widen continuously as the moving foreground brings the rods closer.
    return 25.70 - 3.20 * (f - 1) / (LAST - 1)


def camera(f):
    t = (f - 1) / (LAST - 1)
    aft, right, drop, sx, sy, roll = [p + (q-p)*t for p, q in zip(HEAD, TAIL)]
    # Leave the carriage on a straight coast. Ease the pan so the cabin
    # settles under the second probe while the bell keeps travelling left.
    sx += .032*t*(1-t)
    sy -= .032*t*(1-t)
    origin, align, _, _ = base.pose('S4', 53)
    forward = (base.X + base.Y).normalized()
    side = forward.cross(base.Z)
    eye = base.along(origin, align, -aft*forward + right*side - drop*base.Z)

    _, _, aft_rim, attitude = base.pose('S4', f)
    shoulder = base.along(aft_rim, attitude, (0., 0., 4.27))
    glass = base.along(aft_rim, attitude, (0., -1.172, 5.796))
    rotation = base.orientation(eye, shoulder, align @ base.Z, roll)
    # Aim through the selected point on the 36 mm gate. Measure focus
    # along the optical axis to the round port on the sloping hatch.
    ray = Vector(((sx-.5)*36., (.5-sy)*20.25, -lens(f)))
    rotation = rotation @ ray.rotation_difference(-base.Z)
    focus = (glass-eye).dot(rotation @ -base.Z)
    return eye, rotation, focus


def _highlands(scene):
    # Keep the silhouette at the measured height. Carry a little more
    # depth on the near crater walls. Displace radially, in Moon space.
    moon = scene.objects.get('MOON_Relief')
    if moon is None or 'MOON_Ground' not in moon.data.attributes:
        return
    mesh = moon.data
    xyz = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co',xyz)
    xyz = xyz.reshape((-1,3)).astype(float)
    radial = np.linalg.norm(xyz,axis=1)
    unit = xyz/radial[:,None]
    nadir = moon.rotation_quaternion.inverted() @ (-base.moon_pos('S4',53)).normalized()
    km = np.linalg.norm(unit-np.array(nadir),axis=1)*base.MOON_R*.001
    w = np.clip((525.-km)/210.,0.,1.)
    rise = (radial-base.MOON_R)*.57*w*w*(3.-2.*w)
    xyz += rise[:,None]*unit
    mesh.vertices.foreach_set('co',xyz.astype(np.float32).ravel())
    mesh.update()

    # Light-toned rock at the breaks of slope and slumped darker
    # material in the bowls. Keep the existing distributions.
    attr = mesh.attributes['MOON_Ground'].data
    soil = np.empty((len(attr),3),dtype=np.float32)
    attr.foreach_get('vector',soil.ravel())
    soil[:,0] = np.clip(1.+(soil[:,0]-1.)*1.48,.33,2.25)
    # The coarse facets of the broken walls shelter grains on their
    # lee side. The macro normal and lunar vertical use the same frame.
    sun = moon.rotation_quaternion.inverted() @ Vector(base.SUN_DIR)
    normals = np.empty_like(soil)
    mesh.vertices.foreach_get('normal',normals.ravel())
    delta = np.sum((normals-unit)*np.array(sun),axis=1)
    cosine = (normals*unit).sum(axis=1)
    tangent = delta+(1.-cosine)*np.sum(unit*np.array(sun),axis=1)
    soil[:,0] *= np.clip(1.+.42*delta+1.68*tangent,.65,1.25)
    soil[:,2] *= 1.30
    attr.foreach_set('vector',soil.ravel())

    # Slopes smaller than the mesh are analytic sections. They receive
    # light from the same Sun. Increase contrast across the steep bank
    # opposite the Sun while retaining the parallax of the rim.
    nt = mesh.materials[0].node_tree
    for n in nt.nodes:
        if n.type=='VECT_MATH' and n.operation=='SCALE' and not n.inputs[0].is_linked:
            if abs(n.inputs[0].default_value[0]+.029)<.0001:
                n.inputs[0].default_value = (-.043,.004,.113)
        if n.type=='GROUP' and n.inputs.get('Fines'):
            strength = n.inputs['Strength'].links[0].from_node
            if '0.67 km' in n.label:
                field = n.inputs['Field'].links[0].from_node.inputs[0].links[0].from_node
                field.inputs['Scale'].default_value = 1./.497
                n.label = 'Simple impacts  0.50 km spacing'
            strength.inputs[0].default_value *= 1.13 if '16.10 km' in n.label else 1.32
        if n.type=='MAP_RANGE' and abs(n.inputs[1].default_value+.60)<1.e-4:
            n.inputs[3].default_value = -.46
            n.inputs[4].default_value = .100
        if n.type=='TEX_NOISE' and n.label in {'Weathered soil','Kilometre fragments','Patchy highland bedrock'}:
            level = n.outputs[0].links[0].to_node
            level.inputs[1].default_value *= 1.35
            level.inputs[2].default_value = (1. if n.label=='Patchy highland bedrock' else 0.) - .5*level.inputs[1].default_value


def _gear():
    # These parts already have a changing folded silhouette and tension
    # keys. Let a glint turn continuously through a crease, keeping the
    # sharp seams but losing the extra flat normals on each quad.
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH' or not ob.name.startswith(('LEGS_Thermal sleeve','LEGS_Cross tube')):
            continue
        me = ob.data
        split = me.attributes.get('custom_normal')
        if split is not None:
            me.attributes.remove(split)
            me.set_sharp_from_angle(angle=1.13)
            me.update()
    # Over taut struts keep long glints running up the length of the
    # insulation. Develop both scales of fold in the original roll axes.
    for mat in bpy.data.materials:
        if not mat.name.startswith(('LEGS_', 'FEET_')) or not mat.use_nodes:
            continue
        if 'Probe' in mat.name or 'Black blanket' in mat.name:
            continue
        nt = mat.node_tree
        stock = next((n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image
                      and 'foil002' in n.image.name), None)
        if stock is None:
            continue
        leg = mat.name.startswith('LEGS_')
        stretch = stock.inputs['Vector'].links[0].from_node
        stretch.inputs['Scale'].default_value *= 2.1 if leg else 1.71
        for n in nt.nodes:
            if n.type == 'BUMP':
                source = n.inputs['Height'].links[0].from_node.type
                if source == 'TEX_IMAGE':
                    n.inputs['Distance'].default_value *= .53 if leg else .68
                elif source == 'TEX_VORONOI':
                    n.inputs['Distance'].default_value *= .46
                elif source == 'TEX_NOISE':
                    n.inputs['Distance'].default_value = .000255
            elif n.type == 'TEX_VORONOI':
                n.inputs['Scale'].default_value = 42.
            elif n.type == 'TEX_NOISE':
                n.inputs['Scale'].default_value = 330.
                n.inputs['Detail'].default_value = 1.
                for link in n.outputs['Color'].links:
                    if link.to_node.type=='VECT_MATH' and link.to_node.operation=='SCALE':
                        link.to_node.inputs['Scale'].default_value = .007
            elif n.type == 'MAP_RANGE':
                # Keep a satin toe in the reflected crescent, even where
                # an edge turns sharply from the Moon to black space.
                n.inputs[3].default_value = .108
                n.inputs[4].default_value = .318
        p = nt.nodes.get('Principled BSDF')
        if p:
            metal = p.inputs['Metallic']
            metal.default_value = min(metal.default_value, .78 if leg else .82)
            c = mat.diffuse_color
            if c[0]>2.1*c[2]:
                # A little more straw through the thinner stretched film.
                for n in nt.nodes:
                    if n.type == 'VECT_MATH' and n.operation == 'MULTIPLY' and not n.inputs[0].is_linked:
                        x,y,z = n.inputs[0].default_value
                        if x > .26 and x>2*z and y>0:
                            n.inputs[0].default_value = (min(.95,x*1.40),y*2.05,z*.91)
            elif mat.name in ('FEET_Nickel facing', 'FEET_Burnished foil return'):
                p.inputs['Coat Weight'].default_value = .25
                p.inputs['Coat Tint'].default_value = (1.,.75,.37,1.)


def _bell(scene):
    # Existing lathe sections at both sides of the weld. Height measured
    # from the nozzle lip. Cold, with straw colour in the shop weld only.
    for side,sign in [('inside',-1),('outside',1)]:
        ob = scene.objects.get('KEEL_DPS '+side)
        if not ob or 'KEEL_Alloy' not in ob.data.attributes:
            continue
        me = ob.data
        count = len(me.vertices)
        xyz = np.empty((count,3),dtype=np.float32)
        me.vertices.foreach_get('co', xyz.ravel())
        z = xyz[:,2]+ob.parent.location.z+ob.location.z-base.BELL_LIP
        a = np.arctan2(xyz[:,1],xyz[:,0])
        bead = z-.229+.0012*np.sin(27*a+np.cos(14*a))
        width = .0048+.0007*np.cos(23*a)
        ridge = np.exp(-(bead/width)**2)
        radius = np.linalg.norm(xyz[:,:2],axis=1)
        xyz[:,:2] *= (1.+sign*.0005*ridge/radius)[:,None]
        me.vertices.foreach_set('co', xyz.ravel())
        polish = me.attributes['KEEL_Polish'].data
        val = np.empty(count,np.float32)
        polish.foreach_get('value',val)
        val *= 1.15
        val -= .052*np.exp(-(bead/.012)**2)
        polish.foreach_set('value',val)
        colour = me.attributes['KEEL_Alloy'].data
        colour.foreach_get('vector',xyz.ravel())
        band = np.exp(-(bead/.017)**2)*(.66+.34*np.sin(9*a))
        xyz[:,0] *= 1.12+.72*band
        xyz[:,1] *= 1.05+.23*band
        xyz[:,2] *= 1.-.20*band
        colour.foreach_set('vector',xyz.ravel())
        me.update()


def _cabin(scene):
    # The existing turned edge on Columbia is polished only on its
    # rolled face. Let the single Sun make a travelling glint across it.
    fold = scene.objects.get('CONE_F.Foil turnback')
    if fold:
        metal = fold.data.materials[0].copy()
        metal.name = 'CONE_S4 drawn edge'
        fold.data.materials[0] = metal
        p = metal.node_tree.nodes['Principled BSDF']
        rough = p.inputs['Roughness']
        if rough.is_linked:
            metal.node_tree.links.remove(rough.links[0])
        rough.default_value = .105
        p.inputs['Metallic'].default_value = .98
        fold.data.polygons.foreach_set('use_smooth', np.ones(len(fold.data.polygons),bool))
        fold.data.set_sharp_from_angle(angle=.57)
        # The rolled edge is lightly gathered. Let one of its shallow
        # ribs return the Sun during the pause at the fifth beat.
        keys = fold.data.shape_keys
        if keys:
            for key in keys.key_blocks:
                co = np.empty((len(key.data),3),dtype=np.float32)
                key.data.foreach_get('co',co.ravel())
                radius = (np.hypot(co[:,0],co[:,1])-base.CM_RADIUS)*1000.
                theta = np.arctan2(co[:,1],co[:,0])
                t = (theta-.652)/.012
                weight = np.clip((15.-radius)/3.,0.,1.)*np.clip((radius+4.)/3.,0.,1.)
                co[:,2] -= weight*t*np.exp(-t*t)*.00075
                key.data.foreach_set('co',co.ravel())

    # Retain the stepped cap and all three supports inside
    # the nickel rim. Preserve the separate 23 cm port below it.
    struts = bpy.data.materials.get('SEAL_F.Satin struts')
    if struts:
        p = struts.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (.082,.10,.126,1.)
        p.inputs['Metallic'].default_value = .94
        p.inputs['Roughness'].default_value = .32
    # In the well, use the darker steel and dry film already on the
    # recess. Keep the tiny machined edges and the seating ring bright.
    for name in ['SEAL_CSM_Recessed three arm support', 'SEAL_CSM_Hatch cap']:
        item = scene.objects.get(name)
        if item:
            for slot in item.material_slots:
                if slot.name in ('SEAL_F.Plated heads','SEAL_F.Polished cap','SEAL_F.Bolt coining'):
                    slot.material = bpy.data.materials['SEAL_F.Hardened seat']
                elif (slot.name in ('SEAL_F.Turned nickel','SEAL_F.Anodized recess')
                      or (name.endswith('Hatch cap') and slot.name == 'SEAL_F.Hardened seat')):
                    slot.material = bpy.data.materials['SEAL_F.Dry film lubricant']
    # A dark ring of sealant inside the polished retainer sets off
    # the round hatch port. Keep bright metal outside the rebate.
    seat = scene.objects.get('CONE_Glazing seat and baffle')
    if seat and 'CONE_F.Hatch polished retainer' in seat.data.materials:
        for slot in seat.material_slots:
            if slot.name in ('CONE_F.Brushed flange','CONE_F.Fluorosilicone'):
                slot.material = bpy.data.materials['CONE_F.Carbon lip']


def _print(scene):
    # Use the existing distance grade. The highlands can print a little
    # lighter while holding the dark port against the reflected Moon.
    if not scene.use_nodes:
        return
    ground = scene.node_tree.nodes.get('LOOK_Highlands')
    if ground is None:
        return
    colour = ground.inputs[2].default_value
    if 'S4_negative' not in ground:
        ground['S4_negative'] = colour[:3]
        ground['S4_exposure'] = scene.view_settings.exposure
    colour[:] = [v * 2**(-.545) for v in ground['S4_negative']] + [1.]
    # The key seen directly off the foil is harder than the lunar
    # return. Keep the halo tight around the few overloaded pinpoints.
    lens = scene.node_tree.nodes.get('FILM_lens_halation')
    if lens:
        lens.inputs['Threshold'].default_value = 1.76
        lens.inputs['Strength'].default_value = .062
        lens.inputs['Size'].default_value = .39
    aperture = scene.node_tree.nodes.get('FILM_lens_aperture')
    if aperture:
        aperture.inputs['Threshold'].default_value = 7.
        aperture.inputs['Strength'].default_value = .027
    scene.node_tree.nodes['LOOK_Rim shadow'].inputs[2].default_value = (4.6,)*3+(1.,)
    scene.node_tree.nodes['LOOK_Daylight'].inputs[2].default_value = (.94,1.04,1.09,1.)
    scene.node_tree.nodes['LOOK_Highlight gain'].inputs[1].default_value = .12
    scene.node_tree.nodes['LOOK_Return'].inputs[2].default_value = (1.26,1.45,1.74,1.)
    scene.node_tree.nodes['LOOK_White level'].inputs[2].default_value = (.67,)*3+(1.,)
    scene.view_settings.exposure = ground['S4_exposure'] + .36


def apply():
    scene = bpy.context.scene
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None

    # Eight extra frames at either end and a frame for the open shutter.
    last = None
    for f in range(1 - 9, LAST + 10):
        eye, rot, focus = camera(f)
        last = base._key(cam, eye, rot, f, last)
        data.lens = lens(f)
        data.keyframe_insert('lens', frame=f)
        data.dof.focus_distance = focus
        data.dof.keyframe_insert('focus_distance', frame=f)
    base._linear(cam)
    base._linear(data)

    # Flight keys start at -1 and radar elevation at 0. Carry both into
    # the head handle, preserving the authored keys through the tail.
    for name in (base.LM, base.CSM, base.MOON, base.DISH):
        obj = scene.objects.get(name)
        if obj and obj.animation_data and obj.animation_data.action:
            for curve in obj.animation_data.action.fcurves:
                if curve.data_path in {'location', 'rotation_quaternion', 'rotation_euler'}:
                    curve.extrapolation = 'LINEAR'

    # Continue the seam and sleeve shape keys back through the pickup.
    for ob in scene.objects:
        if ob.type!='MESH' or not ob.name.startswith(('CONE_','LEGS_')):
            continue
        keys = ob.data.shape_keys
        if keys and keys.animation_data and keys.animation_data.action:
            for fc in keys.animation_data.action.fcurves:
                fc.extrapolation = 'LINEAR'

    scene.frame_set(scene.frame_current)
    filmlook.dof(cam, 'wide', fstop=STOP)
    filmlook.quality(scene, 'wide', threshold=.038)
    filmlook.motion_blur(scene, shutter=.5)
    # These are edits to the flight meshes built for this shot. Re-keying
    # the camera in the same set should never add height a second time.
    if not scene.get('S4_flight_finishes'):
        _highlands(scene)
        _gear()
        _bell(scene)
        _cabin(scene)
        scene['S4_flight_finishes'] = True
    _print(scene)
