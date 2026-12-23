"""A110–212. A bracket under arm 3, watching three umbilicals come free."""
from math import radians, sin, cos, ceil, sqrt, expm1
import bpy
from mathutils import Vector
import base
import shared
import filmlook
import craft
import random

# Mount XYZ, heading CCW from east, elevation, millimetres, gate offsets, N.
HEAD = ((-11.98, 17.25, 41.71), -29., -4., 34.0, -.008, .006, 4.2)
FIRST, LAST = -8, 112


def _socket():
    """Conditioned air trapped on the vehicle side after the valve closes.

    LIFE's third pulse ends at 51. Keep its wake, continue the discharge
    at lower pressure in a small Eulerian grid sheltered by the seat.
    """
    import gas
    import region_life as air
    coll = base.collection('LIFE')
    x,y,z = base.RECEIVERS[1]
    vents = []
    for a,b,v,dz,wet,dx in ((52, 73, 1.74, -.18, .26, .06),
                            (70, 94,  1.46, -.29, .22, .135),
                            (90,109,  1.32, -.22, .195, -.04)):
        jet = gas.opening((x,y+.032,z-.013), (.108,.094), v, (dx,1.,dz),
                          smoke=wet,heat=-.62,spread=.38,ramp=.23,start=a,stop=b)
        jet['shape']='disc'
        vents.append(jet)
    mat=air._cold('Return line', 'relief', 22., .27, .93)
    gas.simulate('LIFE_Return', ((-.63,y-.22,z-1.17),(.61,y+1.93,z+.49)),
                 vents, frames=(52,LAST), res=123, floor=False, swirl=.74,
                 buoyancy=.86, fade=.49, wind=tuple(.095*w for w in base.WIND),
                 seed=392, threads=8, look=mat, **air._args(coll))


def _head(sc, setup):
    cam = sc.camera
    data = cam.data
    loc, yaw, up, focal, sx, sy, stop = setup
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.delta_location = (0., 0., 0.)
    cam.location = loc
    cam.rotation_euler = (radians(90 + up), 0., radians(yaw - 90))
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = focal
    data.shift_x, data.shift_y = sx, sy
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    data.dof.aperture_rotation = radians(14)
    # Follow the carrier in dioptres. Its broad front is oblique to this
    # lens, so protect the edges of both outboard flanges during the turn.
    axis = cam.rotation_euler.to_matrix() @ Vector((0., 0., -1.))
    for f in range(FIRST, LAST+1):
        nose, a = base.carrier_pose(base.time_at(f, 'S2'))
        centre = Vector(nose) + .082 * Vector((-sin(a), cos(a), 0.))
        depth = (centre - cam.location).dot(axis)
        spread = abs(Vector((cos(a), sin(a), 0.)).dot(axis)) * .43
        data.dof.focus_distance = depth - spread * spread / depth
        data.dof.keyframe_insert('focus_distance', frame=f)
    filmlook.dof(cam, 'close', fstop=stop)
    shared.pad_shiver(cam, LAST-FIRST+1, base.time_at(FIRST, 'S2'),
                      first_frame=FIRST, site='tower')


def _patch(label, pos, target, dims, energy, tint, roll=0., diffuse=1., spec=1., vol=1.):
    """Static rectangles of reflected daylight. The steel moves through them."""
    name = 'S2_' + label
    data = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, data)
    base.collection('S2').objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target)-ob.location).to_track_quat('-Z', 'Y').to_euler()
    ob.rotation_euler.rotate_axis('Z', radians(roll))
    data.shape = 'RECTANGLE'
    data.size, data.size_y = dims
    data.color = tint
    data.energy = energy
    data.diffuse_factor = diffuse
    data.specular_factor = spec
    data.volume_factor = vol
    data.cycles.max_bounces = 1
    return ob


def _light(sc):
    # Broad returns from the ivory barrel and the opening between arms.
    # Keep the checked stripe dark as the line exhausts in front of it.
    _patch('Barrel', (-3.45, 6.5, 44.1), (-7.9, 13.65, 41.3),
           (1.15, 4.), 161., (1., .94, .814), 7)
    _patch('Skylight', (-12.02, 14.98, 45.84), (-7.86, 14.9, 41.25),
           (.82, .33), 158., (.776, .904, 1.), 16)
    # Two edges of bright roof against darker ground on the turning rims.
    _patch('South', (-7.95, 8.8, 40.35), (-7.74, 14.2, 41.15),
           (1.68, .32), 10.4, (1., .843, .663), 20)
    _patch('Southwest', (-11.83, 10.42, 40.21), (-7.9, 15.66, 41.2),
           (1.85, .31), 14.8, (.792, .923, 1.), -28)
    # The last cold breath comes into the same skylight. Restrict this
    # grazing return to the mist so the washers keep their dark centres.
    lip = _patch('Lip', (-8.25, 12.84, 42.84), (-8.31, 15.32, 40.78),
                 (1.44, .95), 66., (1., .982, .951), -14, diffuse=0., spec=0.)
    lip.visible_diffuse = lip.visible_glossy = lip.visible_transmission = False
    # Steeper separation between direct sunlight and the soft return
    # through the high cloud. Retain the solar disc, elevation and azimuth.
    bpy.data.objects[base.SUN].data.energy = 4.15
    sky = sc.world.node_tree.nodes.get('LOOK_Illuminance')
    if sky:
        sky.inputs[2].default_value *= .82
    sc.view_settings.exposure = 1.19
    # Much of the mottling in clear sky comes after the Cycles denoise.
    # Keep the same engineering stock with less apparent grain contrast.
    grain = sc.node_tree.nodes.get('LOOK.FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value = .54
    mist = sc.node_tree.nodes.get('LOOK_Scatter')
    if mist:
        mist.inputs[1].default_value = .276


def _tail():
    """The grids keep velocity and phase from the separate gas solves.
    Increase the fraction condensing into visible droplets as flow slows.
    """
    for label, curve in (
        ('Conditioned air', ((-8,1.), (19,1.1), (35,1.13), (52,1.68),
                             (64,1.91), (80,2.23), (96,2.35), (112,1.7))),
        ('Air through strainer', ((-8,1.), (32,1.21), (57,1.65), (84,2.57), (103,3.58), (112,2.5))),
        ('Vacant seal', ((-8,1.), (27,1.12), (47,1.68), (60,2.1), (72,1.55))),
        ('Weep', ((82,2.1), (93,2.78), (99,3.03), (103,3.16), (112,2.55))),
    ):
        mat=bpy.data.materials.get('LIFE_'+label+'.relief')
        if not mat:
            continue
        nt=mat.node_tree
        dest=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME').inputs['Density']
        gain=nt.nodes.new('ShaderNodeMath')
        gain.operation='MULTIPLY'
        gain.name='S2_Condensed'
        nt.links.new(dest.links[0].from_socket,gain.inputs[0])
        nt.links.new(gain.outputs[0],dest)
        for f,v in curve:
            gain.inputs[1].default_value=v
            gain.inputs[1].keyframe_insert('default_value',frame=f)
        if label=='Weep':
            # The dilute downward lobe mixes out before the bottom chord.
            xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
            nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
            dry=nt.nodes.new('ShaderNodeMapRange')
            dry.interpolation_type='SMOOTHSTEP'
            for i,value in enumerate((40.69,40.955,.03,1.),1):
                dry.inputs[i].default_value=value
            nt.links.new(xyz.outputs['Z'],dry.inputs[0])
            mist=nt.nodes.new('ShaderNodeMath')
            mist.operation='MULTIPLY'
            nt.links.new(dry.outputs[0],mist.inputs[0])
            nt.links.new(gain.outputs[0],mist.inputs[1])
            nt.links.new(mist.outputs[0],dest)


def _spring():
    """Let the jumper crowns carry a little farther through braking.
    Keep the fitted modes shared with both ties and the original timing.
    Extension, ferrules and endpoint positions are unchanged.
    """
    gains={'Swing':1.17, 'Brake':1.37, 'Cinch':1.37, 'Recoil':1.5, 'Cinch return':1.5}
    for keys in bpy.data.shape_keys:
        if not keys.name.startswith('HOSES_'):
            continue
        for fc in craft.curves(keys):
            if not fc.data_path.startswith('key_blocks["HOSES_'):
                continue
            mode=fc.data_path.split('"')[1][6:]
            if mode in gains:
                for p in fc.keyframe_points:
                    p.co.y *= gains[mode]
                fc.update()


def _frost():
    """Let the damp powder creep higher in the flutes. Use the existing
    fields built from the tank courses and the uneven edge of the ice.
    """
    group=bpy.data.node_groups.get('FROST_Warm and cold ends')
    if group:
        for n in group.nodes:
            if n.type!='MAP_RANGE':
                continue
            lo,hi=(round(n.inputs[i].default_value,3) for i in (1,2))
            if (lo,hi)==(.018,.157):
                n.inputs[1].default_value=.032
                n.inputs[2].default_value=.325
            elif (lo,hi)==(.25,.77):
                n.inputs[3].default_value=.048
                n.inputs[4].default_value=.51
            elif (lo,hi)==(.23,.79):
                n.inputs[3].default_value=-.146
                n.inputs[4].default_value=.146
    mat=bpy.data.materials.get('FROST_Body')
    if mat:
        for n in mat.node_tree.nodes:
            if n.type=='ATTRIBUTE' and n.attribute_name=='FROST_Thermal':
                thermal=n.outputs['Fac'].links[0].to_node
                thermal.inputs[1].default_value=shared._rgba('B3C2C4')
                thermal.inputs[2].default_value=shared._rgba('F7F6F1')


def _cape():
    """Wind streaks on the water, and low growth along the mown swale."""
    sea=bpy.data.materials.get('LAGOON_Atlantic')
    if sea:
        for node in sea.node_tree.nodes:
            if node.label=='Wind shadows' and node.type=='MAP_RANGE':
                node.inputs[1].default_value=.54
                node.inputs[2].default_value=.89
    if not bpy.data.materials.get('CAPE_Land.Wax myrtle'):
        return
    import region_cape as land
    c=land.Cape()
    check=land.Paved(c)
    rng=random.Random(10777)
    palette=[bpy.data.materials['CAPE_Land.'+name] for name in
             ('Wax myrtle','Reeds','Bunchgrass')]
    # Ditch banks and the run-off basins, clear of tarmac and wheel ruts.
    for x,y,width,j in ((249,-163,10,8),(238,-140,7,6),(304,-193,14,13),
                        (327,-226,10,6),(372,-197,8,7),(188,-114,8,7),
                        (225,-144,5,6),(188,15,12,6),(201,21,8,6)):
        for _ in range(j):
            d=rng.gauss(0.,width*.64)
            a,b=x+d,y-.76*d+rng.gauss(0.,2.65)
            r=rng.uniform(.77,1.84)
            for i in range(rng.randint(6,17)):
                u,v=a+r*rng.gauss(0.,.93), b+r*rng.gauss(0.,.78)
                sz=r*rng.uniform(.29,.95)
                if not check.clear(u,v,2.4*sz):
                    continue
                m=rng.choices(palette,(.45,.29,.26))[0]
                h=sz*rng.uniform(.48,1.19)
                land.crown(c,rng,m,u,v,base.GRADE-.04,sz,sz*.81,h,5)
    c.flush('Swale shoulders')


def _water():
    """Pick up the reflection of a sunlit edge on the falling water."""
    drops = [ob for ob in bpy.data.objects if ob.type == 'MESH'
             and ob.name.startswith(('LIFE_Air.Bead ', 'LIFE_Air.Pinch '))]
    if not drops:
        return
    # Link only to the water. Floods on the tower stay off. Keep this
    # sharp specular image out of the matte paint and the fog lighting.
    refl = _patch('Wet edge', (-10.2, 13.22, 43.2), (-7.9, 15., 40.8),
                  (1.25, 4.), 3520., (.875, .95, 1.), diffuse=0., vol=0.)
    receivers = bpy.data.collections.new('S2_Condensate')
    refl.light_linking.receiver_collection = receivers
    for ob in drops:
        receivers.objects.link(ob)
        _fall(ob)


def _drainage():
    """Continue LIFE's condensate across the vertical faces of the shoe.

    Millimetres in carrier axes. The cold barrels, washer seats and the
    underside of the lap joint shed irregular tongues of water. A shallow
    meniscus glances in the light, with dry paint between the fingers.
    """
    body = bpy.data.materials.get('COUPLE_Alloy.body')
    if body is None:
        return
    k = shared._Kit('LIFE_Air')
    k.collection = base.collection('LIFE')
    wet = body.copy()
    wet.name = 'LIFE_Plate condensate'
    nt=wet.node_tree
    p=nt.nodes.get('Principled BSDF')
    tint=nt.nodes.new('ShaderNodeMixRGB')
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=1.
    tint.inputs[2].default_value=(.67,.71,.735,1.)
    color=p.inputs['Base Color']
    nt.links.new(color.links[0].from_socket,tint.inputs[1])
    nt.links.new(tint.outputs[0],color)
    for key,val in (('Coat Weight',1.),('Coat Roughness',.14),('Coat IOR',1.333)):
        sock=p.inputs[key]
        for link in list(sock.links):
            nt.links.remove(link)
        sock.default_value=val
    rng=random.Random(1639)
    verts,faces,ends=[],[],[]
    def trail(u,z,h,w,side=0):
        # Two different steel thicknesses on the visible cheek.
        def pt(x,d,t):
            if side:
                return (-side-d,x,t)
            return (x,206.-d,t)
        last=None
        n=round(h/4.)+1
        drift=rng.uniform(-.042,.043)
        centre=u
        span=1.
        for j in range(n+1):
            t=j/n
            centre+=rng.uniform(-.64,.64)+h/n*drift
            span=.79*span+.21*rng.uniform(.38,1.56)
            pin=min(1.,(1-t)*n*.63+.02,t*n+.03)
            width=w*span*pin*(.29+.75*(1-t)**2+.21*t**12)
            deep=rng.uniform(.18,.42)*(.68+1.77*t**16)*pin
            y=z-t*h
            row=[]
            for q,b in ((-1.,-.07),(-.84,.52),(-.37,.95),(.19,1.),(.80,.72),(1.,-.07)):
                row.append(len(verts))
                x=centre+q*width*rng.uniform(.91,1.09)
                verts.append(pt(x,deep*b,y))
            if last:
                for i in range(5):
                    quad=(last[i],last[i+1],row[i+1],row[i])
                    faces.append(quad if side else quad[::-1])
            if j==n-1 and t>.90:
                ends.append((pt(centre,0.,y),side))
            last=row
    # Pool along the low side of the cold air and pneumatic lines. A few
    # tongues seep down to the lower fasteners. Keep the pins dry.
    for x in (-310,0):
        for j in range(12):
            dx=(j-6)*13+rng.uniform(-4,4)
            start=-sqrt(124**2-dx**2)
            h=rng.uniform(27,104)+(56 if j in (2,7) else 0)
            trail(x+dx,start,h,rng.uniform(6.,17.))
    for u,z in ((-404,286),(-202,286),(0,286),(202,286),(-202,-277),(0,-277)):
        for j in range(rng.randint(2,4)):
            x=rng.uniform(-28,27)
            trail(u+x,z-sqrt(43**2-x*x),rng.uniform(19,47 if z<0 else 133),rng.uniform(5.,14.))
    for z in (-119,-13,94,215):
        for a in (-9.,6.,15.):
            trail(250+a,z-19,rng.uniform(40,88),rng.uniform(6.,11.),561.5)
    for u,z,h in ((237,343,91),(272,325,205),(229,74,181),(267,-130,197),
                  (353,337,217),(368,341,78),(385,332,156),(335,-75,221),
                  (355,-73,117),(375,-85,160),(397,-69,62),(418,-85,86)):
        trail(u,z,h,rng.uniform(9.,16.),561.5 if u<300 else (558.5 if z>0 else 548.5))
    ob=k.mesh('Cold runs', [tuple(.001*a for a in v) for v in verts],
              faces,wet,base.lut('Carrier2'),True)
    # Water hangs on the rough paint. A few drops coalesce at the tips.
    drop=bpy.data.objects.get('LIFE_Air.Bead 01')
    if not drop:
        return
    for i,(pos,side) in enumerate(ends[::3]):
        size=rng.uniform(.00088,.00242)
        bead=k._obj('Held bead %02d'%i,drop.data,tuple(.001*q for q in pos),
                    (0.,0.,0.),ob.parent)
        onset=rng.uniform(-45,75)
        for f,q in ((-12,.46),(max(-8,onset),.54),(onset+60,1.),(125,1.12)):
            r=size*q
            bead.scale=(.61*r,r,1.18*r) if side else (r,.61*r,1.18*r)
            bead.keyframe_insert('scale',frame=f)


def _fall(ob):
    """Continue any still falling drops past LIFE's last position sample."""
    xyz = sorted((fc for fc in craft.curves(ob) if fc.data_path == 'location'),
                 key=lambda fc: fc.array_index)
    if len(xyz) != 3:
        return
    last = xyz[2].range()[1]
    if not (103 <= last < LAST) or xyz[2].evaluate(last) < 39.8:
        return
    # Integrate the same linear drag from a backward velocity estimate.
    def at(f):
        return Vector(tuple(fc.evaluate(f) for fc in xyz))
    pos = at(last)
    v = (3*pos - 4*at(last-1/3) + at(last-2/3)) * (1.5 * base.FPS)
    diameter = max(.1, ob.get('wet_diameter_mm', 5.))
    drag = .24 * sqrt(5.6 / diameter)
    terminal = Vector(base.WIND)*.47 + Vector((0., 0., -9.80665/drag))
    for i in range(1, 2+ceil((LAST-last)*3)):
        f = last + i/3.
        dt = (f-last)/base.FPS
        ob.location = pos + terminal*dt + (v-terminal)*(-expm1(-drag*dt)/drag)
        ob.keyframe_insert('location', frame=f)


def _air_handles(sc):
    """Carry the baked fields through a possible eight-frame extension.

    The main shot retains every frame of the solver. On either side of
    its cache let the boundary grids ride with the outlet or blow clear
    in the residual wind. The deflector is out of frame.
    """
    # Keep the background cloud field on LOOK's constant wind, too.
    tree = sc.world.node_tree if sc.world and sc.world.use_nodes else None
    if tree and (cloud := tree.nodes.get('LOOK_Cloud displacement')):
        path = cloud.inputs[0].path_from_id('default_value')
        for curve in craft.curves(tree):
            if curve.data_path == path:
                curve.extrapolation = 'LINEAR'
    for key in ('Bleed', 'Throat', 'Socket', 'Lip'):
        group = bpy.data.objects.get('LIFE_' + key)
        if not group:
            continue
        for cut, outside in ((1, FIRST), (103, LAST)):
            step = 1 if outside > cut else -1
            def grid(f):
                return bpy.data.objects.get(group.name + '_%04d' % f)
            ob = grid(cut)
            if ob is None or grid(cut+step) is not None:
                continue
            # The kit keys the outer neighbour invisible. Extend just
            # that side of this frame's visibility, leaving the cut intact.
            for prop in ('hide_viewport', 'hide_render'):
                setattr(ob, prop, False)
                ob.keyframe_insert(prop, frame=cut+step)
            if cut == 1 and key == 'Bleed':
                # The long field already inherits the local wind. Back
                # that out to put the mouth on the moving centre bore.
                wind = group.parent
                tracks = [fc for fc in craft.curves(wind) if fc.data_path == 'location'] if wind else []
                origin = Vector(base.carrier_pose(base.time_at(1, 'S2'))[0])
                for f in range(FIRST, 2):
                    move = Vector(base.carrier_pose(base.time_at(f, 'S2'))[0]) - origin
                    for fc in tracks:
                        move[fc.array_index] -= fc.evaluate(f) - fc.evaluate(1)
                    ob.delta_location = move
                    ob.keyframe_insert('delta_location', frame=f)
            elif cut == 103:
                # Residual transverse speed, in the local frame of each
                # cache. The close bore grid already rides with the plate.
                drift = {'Bleed': (-.47, 0., -.64), 'Throat': (0., -.11, -.08),
                         'Lip': (-.68, .05, -.52)}.get(key)
                if drift:
                    for f in range(cut, LAST+1):
                        ob.delta_location = Vector(drift) * ((f-cut)/base.FPS)
                        ob.keyframe_insert('delta_location', frame=f)
                _evaporate(ob)


def _evaporate(ob):
    # The gain is exactly unity within the 103-frame shot.
    mat = ob.active_material
    if not mat or not mat.use_nodes:
        return
    tree = mat.node_tree
    pv = next((n for n in tree.nodes if n.type == 'PRINCIPLED_VOLUME'), None)
    if not pv or not pv.inputs['Density'].is_linked:
        return
    dest = pv.inputs['Density']
    src = dest.links[0].from_socket
    loss = tree.nodes.new('ShaderNodeMath')
    loss.operation = 'MULTIPLY'
    loss.name = 'S2_Residual'
    loss.location = pv.location + Vector((-180, -340))
    tree.links.new(src, loss.inputs[0])
    tree.links.new(loss.outputs[0], dest)
    for f, gain in ((103, 1.), (107, .60), (112, .24)):
        loss.inputs[1].default_value = gain
        loss.inputs[1].keyframe_insert('default_value', frame=f)


def apply():
    sc = bpy.context.scene
    _head(sc, HEAD)
    _light(sc)
    _water()
    _drainage()
    _spring()
    _frost()
    _cape()
    _socket()
    _air_handles(sc)
    _tail()
    filmlook.motion_blur(sc, .5)
    cap = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = cap
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 6
    sc.cycles.volume_step_rate = 1.20
    sc.frame_set(sc.frame_current)
