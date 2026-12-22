"""The first mark. Below the departing car, looking north from the south grating."""
from math import cos, exp, pi, radians, sin, tau
import bpy
from mathutils import Vector
import filmlook


def mount(scene):
    camera = scene.camera
    camera.animation_data_clear()
    data = camera.data
    data.animation_data_clear()
    data.lens = 26.
    data.sensor_width = 36
    data.sensor_fit = 'HORIZONTAL'
    data.shift_x = data.shift_y = 0
    data.dof.focus_object = None
    data.dof.focus_distance = 5.15
    filmlook.dof(camera, 'wide', fstop=11)
    camera.rotation_mode = 'XYZ'
    for frame in range(-2, 144):
        t = (frame-1)/139
        # Ease with the change in bearing. Keep moving through both cuts.
        ease = (1.-exp(-1.85*t))/(1.-exp(-1.85))
        follow = .18*t + .82*ease
        elevation = 72.95 + 4.7*follow
        # Pitch only. Subpixel settling of the head keeps the ribbon vertical.
        settle = .00023*sin(.129*frame) + .00010*sin(.213*frame+.56)
        camera.rotation_euler = (radians(90+elevation)+settle, 0, 0)
        camera.location = (0, -11.786-.113*t*t*(3-2*t), 176.749+.013*t)
        for channel in ('location', 'rotation_euler'):
            camera.keyframe_insert(channel, frame=frame)
    linear(camera, extrapolate=True)


def linear(obj, extrapolate=False):
    for curve in obj.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'
        curve.extrapolation = "LINEAR" if extrapolate else "CONSTANT"


def bounce(sc, name, loc, dst, tint, energy, width, height, spread):
    light = bpy.data.lights.new('S4_'+name, 'AREA')
    ob = bpy.data.objects.new(light.name, light)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(dst)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    light.shape = 'RECTANGLE'
    light.size, light.size_y = width, height
    light.spread = radians(spread)
    light.energy = energy
    light.color = tint
    light.cycles.max_bounces = 1
    return ob


def balance(sc):
    # First copper light returned by the west portal onto the shadowed belly.
    bounce(sc, 'West return', (-6.4, -4.4, 185.6), (-.3, 0, 197),
           (1, .475, .178), 369, 5, 4, 62)
    # The cool reflection off the wet walk under the fork.
    bounce(sc, 'Gallery return', (-1, -16.1, 170), (0, 1, 193),
           (.483, .673, 1), 807, 22, 11, 100)
    # The bright sliver of open sky reflected by the field repair.
    bounce(sc, 'Break in cloud', (-1.31, -12.49, 178.46), (-.62, -11.64, 177.77),
           (.598, .777, 1), .126, .44, .095, 44)
    for name, stops in (('TOWER_LAMP_Inspection W', -.52),
                        ('TOWER_LAMP_Inspection E', -.405),
                        ('LOOK_First rim', -.58)):
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.exposure += stops
    # The long beam of the eastern inspection can is aimed above the near floods.
    src = bpy.data.objects.get('TOWER_LAMP_Inspection E')
    if src and src.type == 'LIGHT':
        d = bpy.data.lights.new('S4_Upper inspection', 'SPOT')
        ob = bpy.data.objects.new(d.name, d)
        sc.collection.objects.link(ob)
        ob.location = src.matrix_world.translation
        ob.rotation_euler = (Vector((-1.9, -2.1, 236.5))-ob.location).to_track_quat('-Z', 'Y').to_euler()
        d.energy = 20800
        d.color = (1, .438, .139)
        d.spot_size = radians(15.6)
        d.spot_blend = .79
        d.shadow_soft_size = .098
        d.cycles.max_bounces = 1


def flight():
    # Bring the pair through separate updraughts beyond the two forks.
    # Preserve their speed, wingspan, articulated strokes and bank.
    for i, offset in enumerate(((5.85, -5.25, -12.5), (19.3, 12.8, -13.8))):
        bird = bpy.data.objects.get('LIFE_Upper tern '+str(i))
        if not bird or not bird.animation_data or not bird.animation_data.action:
            continue
        for curve in bird.animation_data.action.fcurves:
            if curve.data_path == 'location':
                for point in curve.keyframe_points:
                    point.co_ui.y += offset[curve.array_index]
                curve.update()


def rain(sc):
    """A bead grows on the end of the lower cable fitting and lets go."""
    socket = bpy.data.objects.get('GALLERY_Lead cleats')
    if not socket:
        return
    contact = socket.matrix_world @ Vector((.030, .0486, -.3458))
    rings, sides, radius = 20, 24, .0028

    def skin(held):
        # Give the suspended drop a thin neck above its centre of mass.
        verts = []
        for j in range(rings + 1):
            c = cos(j * pi / rings)
            r = sin(j * pi / rings)
            z = c
            if held:
                z = c + .45 * exp(3.5 * (c - 1))
                r *= 1 - .366 * max(c, 0)**1.6
            for i in range(sides if 0 < j < rings else 1):
                a = i * tau / sides
                verts.append((r * cos(a) * radius, r * sin(a) * radius, z * radius))
        return verts

    def vertex(j, i):
        if j == 0:
            return 0
        if j == rings:
            return 1 + (rings - 1) * sides
        return 1 + (j - 1) * sides + i % sides

    faces = []
    for j in range(rings):
        for i in range(sides):
            quad = (vertex(j, i), vertex(j+1, i), vertex(j+1, i+1), vertex(j, i+1))
            faces.append(tuple(dict.fromkeys(quad)))
    mesh = bpy.data.meshes.new('S4_Rain')
    mesh.from_pydata(skin(False), [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    drop = bpy.data.objects.new('S4_Ferrule drop', mesh)
    sc.collection.objects.link(drop)
    water = bpy.data.materials.new('S4_Fresh water')
    water.use_nodes = True
    bs = water.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (.99, .997, 1, 1)
    bs.inputs['Roughness'].default_value = .038
    bs.inputs['IOR'].default_value = 1.333
    bs.inputs['Transmission Weight'].default_value = 1.
    mesh.materials.append(water)
    drop.shape_key_add(name='S4_Free')
    neck = drop.shape_key_add(name='S4_Hanging')
    for v, pt in zip(neck.data, skin(True)):
        v.co = pt
    for f in (-1, 95, 96):
        neck.value = float(f < 96)
        neck.keyframe_insert('value', frame=f)

    # Sample breakaway at quarter frames. Gravity and WNW drag take the
    # drop off screen to the left. Stop at the grating, below the lens.
    for f in list(range(-2, 95)) + [95 + i*.25 for i in range(43)]:
        t = max(f - 95, 0) / 24
        k = min(1, max(0, (f + 14) / 109))
        size = .48 + .52 * k
        stretch = 1 + .021 * sin(.71*f) + .09 * k**8
        if t:
            stretch = 1 + .09 * exp(-9*t) * sin(104*t)
        size *= min(1., max(.0001, (105.5 - f) * 2.))
        drop.scale = (size / stretch**.5, size / stretch**.5, size * stretch)
        depth = 1.33 * size * radius * stretch if not t else .00375
        drop.location = contact + Vector((-.00041*size - .048*t - .7*t*t,
                                          .00008 + .17*t*t, -depth - 4.88*t*t))
        drop.keyframe_insert('scale', frame=f)
        drop.keyframe_insert('location', frame=f)
    linear(drop)


def cloud_break(sc):
    """Another shoulder of the same drifting cloud field, above the east arm."""
    import sky
    nt = sc.world.node_tree
    def old(i):
        return nt.nodes.get('LOOK_Sky_%03d' % i)
    if not old(99) or not old(99).image:
        return
    t = sky._T(nt, 'S4_Bank_')
    M, V, R = t.math, t.vmath, t.ramp
    # Use the upper wind vector already animated in the world. Project the
    # scalloped side of the eastern bank clear of the sun in the source sky.
    wind = old(86).outputs[0]
    a = old(87).outputs[0]
    u = M('ADD', 2026., V('DOT_PRODUCT',wind,(-1195.,-315.,0.)))
    v = M('ADD', 219., V('DOT_PRODUCT',wind,(-92.,592.,0.)))
    field = t.new('ShaderNodeTexEnvironment', interpolation='Cubic')
    field.image = old(99).image
    field.label = 'East bank • Kloofendal'
    # Share the environment sampler and its GPU copy with the high deck.
    lon = M('MULTIPLY_ADD',u,-pi/1024,pi)
    lat = M('MULTIPLY_ADD',v,-pi/1024,pi/2)
    t.link(t.xyz(M('COSINE',lon),M('SINE',lon),M('TANGENT',lat)),field.inputs[0])
    red,_,blue = t.sep(field.outputs[0])
    density = M('MAXIMUM',0.,M('MULTIPLY_ADD',blue,-.425,red))
    # Let bright cloud tops roll off well below the warm light on the car.
    white = M('MAXIMUM',0.,M('SUBTRACT',density,.075))
    thick = M('DIVIDE',white,M('MULTIPLY_ADD',white,1.58,.79))
    edge = M('MULTIPLY',R(a,.035,.104),R(v,295.,254.))
    edge = M('MULTIPLY',edge,R(v,28.,93.))
    edge = M('MULTIPLY',edge,R(u,1170.,1420.))
    both = M('MAXIMUM',old(102).outputs[0], M('MULTIPLY',thick,edge))
    t.link(both,old(116).inputs[0])
    t.link(both,old(118).inputs[1])
    # Ease the extreme directional stretch of the high wisps.
    old(106).inputs[1].default_value = (1.62,2.25,1.44)
    old(109).inputs[1].default_value = .217
    old(112).inputs[7].default_value = (.466,.604,.757,1)
    # The low horizon is outside this gallery angle. Its sub-degree detail
    # reaches us in rough reflections only. Keep the shapes and colour.
    for idx in (23,44,52,67):
        old(idx).inputs['Detail'].default_value = 1.


def distance(sc):
    # Preserve the short path to the car. Beyond it the line disappears
    # through remnant rain haze into the blue at the zenith.
    if not sc.use_nodes:
        return
    nt=sc.node_tree
    far=nt.nodes.get('LOOK_Air09')
    if far and far.operation=='POWER':
        depth=far.inputs[1].links[0].from_socket
        limit=sc.world.mist_settings.depth
        start=filmlook._math(nt,'S4_Above car','SUBTRACT',depth,84/limit,x=860,y=620)
        free=filmlook._math(nt,'S4_Path','MAXIMUM',0.,start,x=1030,y=620)
        loss=filmlook._math(nt,'S4_Extinction','MULTIPLY',free,limit/190,x=1200,y=620)
        far.inputs[0].default_value=.36787944
        nt.links.new(loss,far.inputs[1])
        nt.nodes['LOOK_Scatter'].inputs[2].default_value=(.054,.101,.194,1.)
    grain=nt.nodes.get('FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value=.66


def contrast():
    # Leave the pressure and transfer maps in place. Vary resin density
    # and keep the two more worn centre tapes dark at grazing incidence.
    import sky
    for i,gain in enumerate((1.26,.65,1.04,1.46),1):
        for label in ('Track','Lay'):
            m=bpy.data.materials.get('LINE_%s %d'%(label,i))
            if not m:
                continue
            nt=m.node_tree
            p=nt.nodes.get('Principled BSDF')
            c=p.inputs['Base Color']
            if not c.links:
                continue
            t=sky._T(nt,'S4_Resin_')
            tint=t.vmath('SCALE',c.links[0].from_socket,scale=gain)
            tint.node.location=(895,750)
            t.link(tint,c)
            p.inputs['Specular IOR Level'].default_value *= (1.12,.74,.90,1.09)[i-1]
    m=bpy.data.materials.get('LINE_Edge foil')
    if m:
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Metallic'].default_value=.83
        p.inputs['Specular IOR Level'].default_value=.81


def gusts():
    """Let lateral gusts run along the sewn rings, with the mouth pinned."""
    import numpy as np
    cone = bpy.data.objects.get('TOWER_WNW wind cone')
    if cone and cone.data.shape_keys and len(cone.data.vertices)==56*40:
        verts = np.empty((56,40,3),np.float32)
        s = np.linspace(0.,1.,56)
        for i,key in enumerate(cone.data.shape_keys.key_blocks):
            key.data.foreach_get('co',verts.ravel())
            t=(i-5)/24.-s*2.098/6.4
            wave=(.195*np.sin(3.64*t+.72)+.106*np.sin(6.10*t-.87)
                  +.245*np.exp(-((t-4.13)/.37)**2)+.094*np.exp(-((t-2.72)/.26)**2))
            yaw=wave*np.minimum(s*3,1)
            c,sn=np.cos(yaw),np.sin(yaw)
            # Rotate the tangents and reintegrate to preserve the arc length.
            centre=verts.mean(axis=1,dtype=np.float64)
            delta=np.diff(centre,axis=0,prepend=centre[:1])
            new=delta.copy()
            new[:,0]=delta[:,0]*c-delta[:,1]*sn
            new[:,1]=delta[:,0]*sn+delta[:,1]*c
            path=centre[0]+np.cumsum(new,axis=0)
            x,y=(verts-centre[:,None,:]).transpose(2,0,1)[:2]
            verts[:,:,0]=path[:,0,None]+x*c[:,None]-y*sn[:,None]
            verts[:,:,1]=path[:,1,None]+x*sn[:,None]+y*c[:,None]
            key.data.foreach_set('co',verts.ravel())
    # Second gust after the droplet has cleared the paper. Swing about
    # the existing grommet, leaving the first arc and drop path intact.
    tag=bpy.data.objects.get('LIFE_Permit swivel')
    if tag and tag.animation_data:
        for fc in tag.animation_data.action.fcurves:
            if fc.data_path!='rotation_euler':
                continue
            for k in fc.keyframe_points:
                t=k.co.x/24.
                if t<2.85:
                    continue
                gust=exp(-((t-4.14)/.62)**2)
                turn=(.12*sin(8.4*t), .43*cos(t*5.73+.49), .245*sin(t*6.6-1.1))
                k.co_ui.y += gust*turn[fc.array_index]
            fc.update()


def service():
    """One longer pair of flexible returns, two different repair primers."""
    for obj in bpy.data.objects:
        if obj.name.startswith('TOWER_Travel rams and hoses'):
            for vert in obj.data.vertices:
                x,y,z=vert.co
                if 6.82<x<8.20 and z<198.03 and y<0:
                    weight=min(1.,(x-6.82)/.40,(8.20-x)/.28,(198.03-z)/.30)
                    vert.co.z -= .06*weight*weight*(3.-2.*weight)
            obj.data.update()
        if not obj.name.startswith('TOWER_Shoulder repairs'):
            continue
        for slot in obj.material_slots:
            tint={'TOWER_recoat':(.35,1.04,1.01,1.),
                  'TOWER_wash':(.44,.94,.72,1.)}.get(slot.name)
            if not tint:
                continue
            paint=slot.material.copy()
            paint.name='S4_Patch '+slot.name
            slot.material=paint
            nt=paint.node_tree
            base=nt.nodes.get('Principled BSDF').inputs['Base Color']
            stain=nt.nodes.new('ShaderNodeMixRGB')
            stain.blend_type='MULTIPLY'
            stain.inputs[0].default_value=1.
            stain.inputs[2].default_value=tint
            nt.links.new(base.links[0].from_socket,stain.inputs[1])
            nt.links.new(stain.outputs[0],base)


def apply():
    sc = bpy.context.scene
    mount(sc)
    balance(sc)
    flight()
    rain(sc)
    cloud_break(sc)
    distance(sc)
    contrast()
    gusts()
    service()
    filmlook.quality(sc, 'wide')
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_current)
