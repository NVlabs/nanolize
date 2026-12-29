"""The trade wind, S1. Fire reflected in scarred steel."""
import math

import bpy
import numpy as np
import base
import filmlook
import sky
import shared
from mathutils import Quaternion
from camera_s1_s4 import _frame


def pose(f):
    t = (f-1)/69.
    # The first move brings the near screws into focus. Keep moving aft
    # through the last two beats to see past the lip of the next pipe.
    u = .31*t + .69*base.smooth(1., 36., f)
    v = math.sin(math.pi*u)
    e = v*v*(1.35-.7*u)
    w = base.smooth(33., 74., f)
    eye = base.aircraft_point(f, 49.74+.85*u-.04*e+1.28*w,
                              6.095+1.02*u-.086*e-.33*w, -1.43+.63*u-.041*e-.206*w)
    mark = base.aircraft_point(f, *base.CATCH)
    bolt = base.aircraft_point(f, base.HEAD_X, 6.75, -1.16)
    focus = mark.lerp(bolt, base.smooth(9., 30., f))
    xy = (.62+.275*u+.019*v+.047*e-.047*w, .44+.007*u+.063*v-.031*w)
    return _frame(eye, mark, xy, 69., focus, 10.5)


def camera(sc):
    cam = sc.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    cam.data.dof.focus_object = None
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36.
    cam.data.shift_x = cam.data.shift_y = 0.
    for f in range(0,72):
        cam.location, cam.rotation_euler, cam.data.lens, dist, stop = pose(f)
        cam.data.dof.focus_distance = dist
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        cam.data.dof.keyframe_insert('focus_distance', frame=f)
    for block in (cam, cam.data):
        for curve in block.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = 'LINEAR'
    sc.frame_set(1)
    filmlook.dof(cam, 'close', fstop=stop)


def _group(sc, name, parts):
    group = bpy.data.collections.new('S1_'+name)
    for ob in sc.objects:
        if ob.name in parts:
            group.objects.link(ob)
    return group


def _point(delta):
    return base.aircraft_point(1, *(x+d for x,d in zip(base.HERO,delta)))


def _place(ob, delta, target, roll):
    ob.location = _point(delta)
    aim = ob.location - _point(target)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = aim.to_track_quat('Z','Y') @ Quaternion((0,0,1),roll)


def _light(sc, group, name, delta, target, size, watts, tint, roll=0.):
    data = bpy.data.lights.new('S1_'+name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy, data.color = watts, tint
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(data.name, data)
    sc.collection.objects.link(ob)
    _place(ob, delta, target, roll)
    ob.light_linking.receiver_collection = group
    return ob


def _first_sector(mat):
    """Let a single pocket of the existing reheat take the clover glint."""
    tree = mat.node_tree
    emit = next((n for n in tree.nodes if n.type == 'EMISSION'), None)
    if not emit or not emit.inputs['Strength'].is_linked:
        return
    strength = emit.inputs['Strength']
    t = sky._T(tree, 'S1_Catch_')
    origin = t.new('ShaderNodeTexCoord').outputs['Object']
    yz = t.vmath('MULTIPLY', origin, (0,1,1))
    delta = (0,base.CATCH[1]-base.HERO[1],base.CATCH[2]-base.HERO[2])
    r = t.vmath('DISTANCE', yz, delta)
    # Even the hottest part should retain the dark threads in the gas.
    attenuation = t.ramp(r, .029, .192, -.247, -.637)
    front = t.new('ShaderNodeValue', label='Clover to full pressure').outputs[0]
    for f, amount in ((-2,.97),(1,1.),(5,.86),(10,.31),(15,.02),(18,0.)):
        front.default_value = amount
        front.keyframe_insert('default_value',frame=f)
    gain = t.math('MULTIPLY_ADD', attenuation, front, 1.)
    result = t.math('MULTIPLY', strength.links[0].from_socket, gain)
    t.link(result, strength)
    for i,node in enumerate(n for n in tree.nodes if n.name.startswith('S1_Catch_')):
        node.location = (emit.location.x-1750+225*i, emit.location.y+850)


def _partial_shadow(sc):
    """Keep the underside cool. Reunite the full beam at the outer lip."""
    sun = bpy.data.objects.get('LOOK_East')
    if not sun or sun.type!='LIGHT':
        return
    rim = bpy.data.collections.get('RIM')
    if not rim:
        return
    lobe = sun.copy()
    lobe.data = sun.data.copy()
    lobe.name = lobe.data.name = 'S1_Direct on outer pipe'
    sc.collection.objects.link(lobe)
    objects = [ob.name for ob in rim.objects if ob.name.endswith('.4')]
    objects.extend(base.PREFIX+'.Starboard.Lip.'+part for part in ('Heads','Slots'))
    lobe.light_linking.receiver_collection = _group(sc, 'Sunward', objects)
    lobe.data.energy *= .85
    sun.data.energy *= .15


def _shear(number):
    """Strongest on rays passing down the core. Fade out over the liner so
    the metal keeps its shape while the deeper struts breathe in the heat."""
    mat = bpy.data.materials.get('RIM_Shear.' + str(number))
    if not mat or not mat.use_nodes:
        return
    # The close ray intersects a long run of hot gas before reaching the
    # port side of this mouth. The two tapers are measured at the exit.
    limits = {(.606,.642): (.482,.632), (.62,.644): (.567,.642)}
    for n in mat.node_tree.nodes:
        if n.type == 'MAP_RANGE' and n.data_type == 'FLOAT':
            window = tuple(round(i.default_value,3) for i in n.inputs[1:3])
            if window in limits:
                n.inputs[1].default_value, n.inputs[2].default_value = limits[window]
            elif window == (.26,.74):
                # Resolve the webs, then let the spread grow with pressure.
                for f, lo, hi in ((1,.041,.114), (18,.056,.140)):
                    n.inputs[3].default_value, n.inputs[4].default_value = lo, hi
                    for socket in n.inputs[3:5]:
                        socket.keyframe_insert('default_value', frame=f)
        if n.type == 'BSDF_REFRACTION' and n.inputs['IOR'].is_linked:
            ior = n.inputs['IOR'].links[0].from_node
            if (ior.type == 'MATH' and ior.operation == 'MULTIPLY_ADD' and
                    not ior.inputs[1].is_linked and not ior.inputs[2].is_linked and
                    abs(ior.inputs[2].default_value-1.) < .0001):
                ior.inputs[1].default_value = .0067 if number == 4 else .009


def _blanks(number):
    """Store the temper and finish on the actual pieces. A replacement
    petal carries its own polish right around the return and onto the skirt."""
    rng = np.random.default_rng(59300 + number)
    rough = rng.uniform(.80, 1.20, 20)
    oxidation = rng.uniform(.15, .96, 20)
    oxidation[[2, 4, 8, 11] if number == 4 else [1, 18]] = .98
    polish = rng.uniform(.25, 1., (2, 20))
    pitch = math.tau / 20
    for part in ('Turned end returns', 'Outer skirts', 'Hinged inner leaves',
                 'Heat shields and expansion lips', 'Liner joint steps'):
        ob = bpy.data.objects.get('RIM_' + part + '.' + str(number))
        if not ob:
            continue
        mesh = ob.data
        co = np.empty((len(mesh.vertices), 3), dtype=np.float32)
        mesh.vertices.foreach_get('co', co.ravel())
        x, y, z = co.T
        r = np.hypot(y, z)
        a = np.arctan2(z, y) / pitch
        j = np.rint(a).astype(int) % 20
        edge = a - np.rint(a)
        patina = oxidation[j]
        gloss = rough[j]
        if part == 'Hinged inner leaves':
            # Retain the curled lap and the fasteners. Take the swell out
            # of the pressed flats without moving either end of a leaf.
            rows = r.reshape((-1, 30))
            datum = np.median(rows[:, 8:24], axis=1).repeat(30)
            depth = np.clip((-x-.08)/.08, 0, 1) * np.clip((x+.635)/.09, 0, 1)
            weight = np.clip((.42-np.abs(edge))*22, 0, 1) * depth
            co[:,1:] *= (1 + .70 * weight * (datum/r-1))[:,None]
            mesh.vertices.foreach_set('co', co.ravel())
            # Heat draws back from the cold end and collects behind the seal.
            distance = np.minimum(np.abs(x+.612)/.166, np.abs(x+.079)/.059)
            patina = (.32+.63*patina) * np.clip(1.44-distance, 0, 1)
        elif part.startswith('Heat shields'):
            distance = np.minimum(np.abs(x+.81), np.abs(x+1.461))/.136
            patina = (.62+.27*np.cos(9*a)) * np.clip(1.46-distance, 0, 1)
            gloss = np.ones_like(a)
        elif part == 'Turned end returns':
            # Witness arcs left by a slipped tool around individual screws.
            s = (np.abs(edge)-.33)*pitch*.623
            d = np.hypot(s, r-.623)
            rub = polish[(edge>0).astype(int), j] * np.exp(-((d-.011)/.004)**2)
            gloss = gloss * (1.-.32*rub)
            width = .018 + .026*patina + .008*np.sin(11*edge + j)
            distance = np.minimum(d/.036, np.abs(x+.052)/width)
            patina = patina * np.clip(1.22-distance, 0, 1) * (1.-.92*rub)
        elif part == 'Outer skirts':
            distance = np.abs(x+.121)/.125
            patina = patina * np.clip(1.15-distance, 0, 1)
            # The inboard mouth has one old alignment mark on the cooler
            # skirt just beside the yoke. Store its local stencil coordinates.
            mark = np.column_stack((x+.176,(a-1.71)*pitch*.662,
                                    np.full_like(x, number==3)))
            uv = mesh.attributes.new('S1 index', 'FLOAT_VECTOR', 'POINT')
            uv.data.foreach_set('vector',mark.astype(np.float32).ravel())
        else:
            gloss = np.ones_like(a)
            distance = np.minimum(np.abs(x+.681),np.abs(x+1.338))/.064
            patina = .54 + .28*np.sin(3*a)
        attr = mesh.attributes.new('S1 temper', 'FLOAT_VECTOR', 'POINT')
        data = np.column_stack((gloss, np.minimum(distance, 1.55), patina))
        attr.data.foreach_set('vector', data.astype(np.float32).ravel())
        mesh.update()


def _finish_metal(name):
    mat = bpy.data.materials.get('RIM_' + name)
    if not mat:
        return
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    col = bsdf.inputs['Base Color']
    rough = bsdf.inputs['Roughness']
    t = sky._T(tree, 'S1_Alloy_')
    finish = t.new('ShaderNodeAttribute', attribute_name='S1 temper')
    gloss, d, amount = t.sep(finish.outputs['Vector'])
    hot = tree.nodes['Oxide blooms'].outputs[0]
    grain = next(n for n in tree.nodes if n.type == 'TEX_NOISE'
                 and round(n.inputs['Scale'].default_value) == 432).outputs[0]
    original = col.links[0].from_socket
    if name == 'Oxidised nickel':
        for label in ('Blown deposits', 'Film streaks'):
            vec = tree.nodes[label].inputs['Vector'].links[0].from_node
            vec.inputs[1].default_value[0] *= 4.
        for n in tree.nodes:
            if n.type == 'BUMP':
                n.inputs['Distance'].default_value *= .30
        # Fine peppering, caught preferentially on the cooler portion.
        grain.node.inputs['Scale'].default_value = 492.
        soot = t.ramp(grain,.589,.743,1.,.22)
        original = t.vmath('SCALE',original,scale=soot)
    phase = t.math('MULTIPLY_ADD',hot,.87,t.math('MULTIPLY_ADD',d,.79,-.31))
    film = t.new('ShaderNodeValToRGB', label='Oxide thickness at rolled edge')
    t.link(phase,film.inputs[0])
    ramp = film.color_ramp
    ramp.elements.remove(ramp.elements[1])
    for pos, hue in ((0.,'#729DA7'),(.23,'#4162A1'),(.42,'#5C477D'),
                     (.58,'#A66355'),(.73,'#BF9859'),(.93,'#C6BB98')):
        elem = ramp.elements.new(pos) if pos else ramp.elements[0]
        elem.color = shared._linear(hue)
    opacity = t.math('MULTIPLY', amount, t.ramp(grain,.31,.70,1.,.39))
    surface = t.mix(opacity,original,film.outputs[0])
    if name == 'Nacelle fairings':
        u,v,mask = t.sep(t.new('ShaderNodeAttribute', attribute_name='S1 index').outputs['Vector'])
        margin = t.math('ABSOLUTE',t.math('MULTIPLY_ADD',u,.091,v))
        edge = t.ramp(margin,.0033,.0043,1.,0.)
        tip = t.ramp(t.math('ABSOLUTE',u),.028,.032,1.,0.)
        chips = t.ramp(t.math('MULTIPLY_ADD',hot,.47,grain),.493,.834,.85,0.)
        area = t.math('MULTIPLY',t.math('MULTIPLY',tip,edge),t.math('MULTIPLY',mask,chips))
        surface = t.mix(area,surface,shared._linear('#AF372C')[:3])
    t.link(surface,col)
    t.link(t.math('MULTIPLY',rough.links[0].from_socket,gloss),rough)
    for i, node in enumerate(n for n in tree.nodes if n.name.startswith('S1_Alloy_')):
        node.location = (bsdf.location.x-2350+210*i, bsdf.location.y+880)


def _burner(number):
    """Resolve the leading edge of the flame and the short, hot ripples
    downstream. Keep both depths of shared gas, Flow, phase, pressure,
    the opening catch, linked reflections and the ten actual struts."""
    import region_rim

    mat = bpy.data.materials.get('RIM_EMIT_Reheat.'+str(number))
    if not mat:
        return
    ob = next(o for o in bpy.context.scene.objects if o.active_material == mat)
    tree = mat.node_tree
    nodes = tree.nodes
    # At a glancing angle the long gap between emission depths puts a
    # second image of the ring across the guide vanes. Bring the second
    # layer into the near wake. Its radiance falls to zero at the wall.
    # The centre of the pipe contains no burning mixture. Cut out the
    # inactive area so rays to the hub need neither shader evaluation.
    points, faces = [], []
    n = 96
    for x in (0., .108):
        start = len(points)
        for r in (.253, .5675):
            points.extend((x, r*math.cos(i*math.tau/n), r*math.sin(i*math.tau/n)) for i in range(n))
        for i in range(n):
            a, b = start+i, start+(i+1)%n
            faces.append((a, a+n, b+n, b))
    gas = bpy.data.meshes.new('S1_Annular reheat.'+str(number))
    gas.from_pydata(points, [], faces)
    gas.materials.append(mat)
    gas.update()
    ob.data = gas
    for node in nodes:
        if node.type != 'MAP_RANGE':
            continue
        a, b, c, d = (round(s.default_value,3) for s in node.inputs[1:5])
        if (a,b)==(0.,.39):
            node.inputs[2].default_value = .08
            sheet = node.outputs[0]
        elif (a,b)==(.346,.65):
            node.inputs[3].default_value = .26
            supply = node.outputs[0]
    nodes['First pressure rise'].inputs[3].default_value = .55
    nodes['Eddies'].inputs['Scale'].default_value = 11.
    nodes['Spreading streamers'].inputs['Scale'].default_value = 29.
    # Shorten the faint veil across the stays. Its two extremes should
    # separate enough to see through the hot gas at the end of the shot.
    for n in nodes:
        if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD':
            if round(n.inputs[1].default_value,3)==.056:
                n.inputs[1].default_value = .021
    # Extend the two existing shaders using their own spatial and
    # temporal noise fields. No extra layer in the light path.
    class Tail(region_rim.Graph):
        def __init__(self):
            self.mat, self.nt = mat, tree
            self.h, self.d = {i:1400 for i in range(60)}, {}
    g = Tail()
    # Each sheet is a section perpendicular to X. Use that spare axis
    # for advection instead of evaluating a fourth spatial dimension.
    for label in ('Eddies','Shear at the inner boundary','Spreading streamers',
                  'Jets of hot gas','Sector width'):
        n = nodes[label]
        old = n.inputs['Vector'].links[0].from_socket
        time = n.inputs['W'].links[0].from_socket
        vec = g.vec('ADD',old,g.join(time,0.,0.))
        n.noise_dimensions = '3D'
        tree.links.new(vec,n.inputs['Vector'])
    nodes['Eddies'].inputs['Distortion'].default_value = 0.
    radius = next(n.outputs[1] for n in nodes if n.type == 'VECT_MATH' and n.operation == 'LENGTH')
    theta = next(n.outputs[0] for n in nodes if n.type == 'MATH' and n.operation == 'ARCTAN2')
    eddies = nodes['Eddies'].outputs[0]
    streams = nodes['Spreading streamers'].outputs[0]
    fine = nodes['Jets of hot gas'].outputs[0]
    sectors = nodes['Burning sectors'].outputs[0]
    low = nodes['Shear at the inner boundary'].outputs[0]
    plume = nodes['Combustion'].inputs[0].links[0].from_socket
    out = nodes['LOOK_Filter'].inputs[0] if nodes.get('LOOK_Filter') else nodes['Reheat'].inputs[0]
    glow = out.links[0].from_socket

    # Twelve folds of varying width in the mixing layer. The phase is
    # continuous through +/- pi. Local velocities split their tips.
    shift = g.mad(low,9.,g.mad(eddies,4.,g.mad(sheet,1.14,-6.5)))
    jet = g.op('COSINE',g.mad(theta,12.,shift))
    jet = g.remap(jet,-.35,.913,.036,1.,name='Streamwise folds')
    # Narrow white-gold line behind the struts. Keep the incandescent
    # runner between them below this line even on the opening frame.
    waviness = g.mad(eddies,.093,g.mad(streams,.026,g.mad(low,.055,-.087)))
    line = g.add(radius,g.mad(waviness,g.mad(sheet,.80,1.),-.384))
    width = g.mad(sectors,.032,g.mad(jet,.011,.007))
    body = g.remap(g.op('ABSOLUTE',line),.001,width,1.,0.,name='Hot front')
    froth = g.mad(fine,.38,g.mad(streams,.44,g.mul(eddies,.18)))
    breaks = g.remap(froth,.369,.635,.03,1.96)
    burst = g.mad(nodes['Clover catch'].outputs[0],-.34,1.)
    load = g.mul(g.mad(supply,.92,.115),g.remap(sectors,.29,.65,.12,1.46),burst)
    inner = g.mul(body,breaks,load,g.mad(sheet,-.82,1.),g.mad(jet,.78,.52))
    # A thinner spray pulled out from the gutter. Brighter knots are
    # cooler in colour than the surrounding amber. Their roots stay dark.
    fringe = g.mul(g.remap(line,-.041,.015),g.remap(line,.026,.143,1.,0.),
                   g.remap(froth,.424,.638,.0,1.39),jet,load,g.mad(sheet,.72,.28))
    mask = g.remap(plume,.627,.982,.42,1.32)
    broad = g.mad(sheet,-.34,.88)
    color = g.scale(glow,g.mul(broad,mask))
    color = g.vec('ADD',color,g.scale((2.59,1.145,.391),inner))
    color = g.vec('ADD',color,g.scale((1.33,.376,.112),fringe))
    # Less luminous gas immediately behind each stay, with scattered
    # light filling the cool wake as it recedes from the metal.
    cool = g.remap(g.op('COSINE',g.mul(theta,10.)),.803,.998,0.,1.)
    clear = g.mul(cool,g.mad(sheet,-.39,.93),g.remap(radius,.394,.517,1.,.17),
                  g.remap(radius,.305,.35))
    hot_zone = g.remap(radius,.254,.318)
    tree.links.new(g.scale(color,g.mul(g.mad(clear,-1.,1.),hot_zone)),out)


def _combustion():
    for number in (4,3):
        _burner(number)
    mat = bpy.data.materials.get('RIM_EMIT_Soaked runner')
    if mat and mat.node_tree.nodes.get('LOOK_Filter'):
        gain = mat.node_tree.nodes['LOOK_Filter'].inputs[1]
        gain.default_value = tuple(.49*v for v in gain.default_value)
    mat = bpy.data.materials.get('RIM_Recess')
    if mat:
        for node in mat.node_tree.nodes:
            if node.type=='MAP_RANGE' and round(node.inputs[3].default_value,2)==.18:
                node.inputs[3].default_value = .46


def _webs():
    """Expose a narrow worn face on each stationary guide. Let the same
    light catch the shoulder of the cone while keeping the cap dark."""
    ob = bpy.data.objects.get('RIM_Guide webs in deep shadow.4')
    if not ob:
        return
    mesh = ob.data
    lands = [bpy.data.materials['RIM_'+name] for name in
             ('Stabiliser flanges','Dull keeper','Nickel rubbed through')]
    first = len(mesh.materials)
    for mat in lands:
        mesh.materials.append(mat)
    cap = mesh.materials.find('RIM_Carbon in the joints')
    start = 45.192-base.LIP_X
    for face in mesh.polygons:
        x,y,z = face.center
        x -= start
        r = math.hypot(y,z)
        if .134 < r < .244 and .010 < x < .065:
            # In each strip of four quads the aft-most facet sees the pipe.
            v0, v1 = (mesh.vertices[i].co for i in face.vertices[:2])
            if .0017 < v0.x-v1.x < .0023:
                n = round(38*(math.atan2(z,y)-1.14*r-.036*math.cos(r*29))/math.tau)
                face.material_index = first + (2 if n%9==1 else int(n%7==3))
        elif .133 < r < .145 and .029 < x < .036:
            face.material_index = first + 2
        elif x > .2455 and r < .003 and cap >= 0:
            face.material_index = cap
    mesh.update()


def _lights(sc):
    sc.view_settings.exposure += .105
    for name, scale in (('LOOK_Runway', .52), ('LOOK_Hardstand', .60)):
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.energy *= scale

    feed = None
    for number, gain in ((3,.66),(4,1.08)):
        mat = bpy.data.materials.get('RIM_EMIT_Reheat.' + str(number))
        if mat and mat.use_nodes:
            filt = mat.node_tree.nodes.get('LOOK_Filter')
            if filt and not filt.inputs[1].is_linked:
                filt.inputs[1].default_value = tuple(gain*v for v in filt.inputs[1].default_value)
            if number == 4:
                _first_sector(mat)
                # Sample the existing pressure at build time. Both reflections
                # can follow the actual irregular surges without a driver.
                tree = mat.node_tree
                node = tree.nodes.get('Delivery')
                ad = tree.animation_data
                if node and node.outputs and ad and ad.action:
                    path = node.outputs[0].path_from_id('default_value')
                    feed = ad.action.fcurves.find(path)

    recess = _group(sc, 'Inside', ('RIM_Guide webs in deep shadow.4',
                  'RIM_Flameholder return and saddles.4', base.PREFIX+'.Starboard.OlympusPair'))
    lip = _group(sc, 'Milled edges', ('RIM_Turned end returns.4','RIM_Dished screw seats.4',
           'RIM_Heat shields and expansion lips.4','RIM_Liner joint steps.4',
           'RIM_Guide webs in deep shadow.4',
           'RIM_Hinged inner leaves.4','RIM_Witness marks.4','RIM_Rolled driver burrs.4',
           'RIM_Tool slot cheeks.4', 'RIM_Rib pivot ends.4', 'RIM_Button head swages.4',
           base.PREFIX+'.Starboard.Lip.Heads',base.PREFIX+'.Starboard.Lip.Slots'))

    # On the forward side of the flame, warm return in the deep recess.
    soaked = _light(sc, recess, 'Gutter', (-1.85,.024,.038),(-2.33,0,0),
                    (.344,.272),2.5,(1,.304,.105),-.25)

    # Narrow return from the pale sky on one shoulder of the turned lip.
    _light(sc, lip, 'Open sky', (2.35,.38,.75),(0,0,.15),
           (1.46,.212),12.8,(.47,.741,1.),-.22)
    _light(sc, lip, 'Sunlit concrete', (.87,.26,.422),(0,.38,.501),
           (.166,.033),.57,(1.,.90,.775),-.56)

    # Let the hot reflection break and shift across the two heads per leaf.
    arc = _light(sc, lip,'Gas return',(.67,.38,.27),(0,.46,.43),
                 (.196,.048),.7,(1,.215,.037),-.891)
    for f in range(0,72):
        pressure = feed.evaluate(f) if feed else 1.
        beat = .5+.5*math.sin(.441*f+.18)
        kick = .5+.5*math.sin(.703*f+.65)
        shift = .22*math.sin(.173*f)+.095*math.sin(.58*f)+.04*math.sin(1.71*f)
        a = .67+shift
        _place(arc,(.67,.45*math.cos(a),.45*math.sin(a)),(0,.46,.43),a-math.pi/2)
        arc.keyframe_insert('location',frame=f)
        arc.keyframe_insert('rotation_quaternion',frame=f)
        arc.data.energy = (.28+.73*beat+.43*kick+.21*math.sin(.951*f)) * (.58+.42*pressure)
        arc.data.keyframe_insert('energy',frame=f)
        distribution = .64+.36*base.smooth(2., 16., f)
        soaked.data.energy = 1.35 * (1.53+.43*beat+.61*kick+.31*math.sin(.27*f)) * (.46+.54*pressure) * distribution
        soaked.data.keyframe_insert('energy',frame=f)
    sc.frame_set(1)


def apply():
    sc = bpy.context.scene
    camera(sc)
    _lights(sc)
    _partial_shadow(sc)
    _shear(4)
    _shear(3)
    _blanks(4)
    _blanks(3)
    for name in ('Drawn edges','Oxidised nickel','Nacelle fairings'):
        _finish_metal(name)
    _combustion()
    _webs()
    filmlook.motion_blur(sc, shutter=1/3)
    filmlook.quality(sc, 'close')
    # Keep the direct image, the return from the adjacent panel, and
    # one further reflection. Bound the paths between opposing leaves.
    sc.cycles.glossy_bounces = 2
