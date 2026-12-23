"""S4 • Across the lagoon. The white column lengthens against still steel."""
from math import pi

import bpy
from mathutils import Vector
import base
import shared as s
import craft
import filmlook
import tremble


def _camera(cam):
    # Keep the height reference steady. A little optical rise keeps the
    # verticals parallel and the lens axis close to the horizon.
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.location = (906.31, -422.62, -19.64)
    cam.rotation_euler = (Vector((0., 2., 51.)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    lens = cam.data
    lens.sensor_width = 36.
    lens.sensor_fit = 'HORIZONTAL'
    lens.lens = 64.5
    lens.shift_x = -.001
    lens.shift_y = .070
    lens.dof.focus_object = None
    lens.dof.focus_distance = 1009.
    print('S4', filmlook.dof(cam, 'wide', fstop=8.))

    # The blast reaches the mount after almost three seconds. A trace of
    # vibration, no rolling horizon, no pan following the rocket.
    name = 'S4_Lagoon'
    tremble.PRESETS[name] = dict(tremble.PRESETS['shiver'], fast_hz=(5., 12.),
                                 roll=(0., 0., 0.), bump=(0., 0.), calm=.49)
    try:
        move = tremble.bake(cam, frames=77, first_frame=-7, substeps=6, seed=39506,
                            preset=name, location=False, peak_px=1.48, width=3840,
                            envelope=lambda f: .76 + .0028*f)
        print('S4', move['say'])
    finally:
        del tremble.PRESETS[name]


def _light(sc):
    sc.view_settings.exposure = .85
    for key, stops in (('South', -.75), ('North', -.60), ('Ridge', -.2),
                       ('Impact', 1.41), ('Column', .19), ('Lips', .38)):
        lamp = bpy.data.objects.get('FIRE_LAMP_' + key)
        if lamp is None:
            continue
        lamp.data.exposure += stops
        if key in {'South', 'North', 'Ridge', 'Impact'}:
            # Those are *bounce* sources within the trench. In the lagoon
            # reflect the actual moving steam, not the lamps' round shapes.
            lamp.visible_glossy = False
    if sc.world and sc.world.use_nodes:
        for n in sc.world.node_tree.nodes:
            if n.type == 'BACKGROUND':
                n.inputs['Strength'].default_value *= .61 if n.name == 'Background' else .977
            if n.name == 'LOOK_High cirrus':
                n.inputs[2].default_value = (.236, .244, .258, 1.)
            if n.name == 'LOOK_Lagoon air':
                n.inputs[2].default_value = (.26,.358,.43,1.)
    if sc.use_nodes:
        for n in sc.node_tree.nodes:
            if n.type == 'GLARE':
                if n.name == 'LOOK.Veil':
                    n.inputs['Size'].default_value = .417
                    n.inputs['Strength'].default_value = .143
                else:
                    n.inputs['Strength'].default_value *= 1.31
            if n.label == 'Low altitude scattering':
                n.inputs[2].default_value = (.039, .054, .074, 1.)
            if n.label == 'FILM_lens_fall':
                n.inputs[1].default_value = -.34
    # A broad patch of bright eastern sky reflected along the enamel.
    # Its fill falls off by the apron. Keep the actual 5200 K sun.
    light = bpy.data.lights.new('S4_EasternVeil','AREA')
    light.shape = 'RECTANGLE'
    light.size, light.size_y = 105., 132.
    light.color = (.91, .957, 1.)
    light.energy = 210000.
    light.use_custom_distance = True
    light.cutoff_distance = 296.
    lamp = bpy.data.objects.new('S4_EasternVeil', light)
    sc.collection.objects.link(lamp)
    lamp.location = (119.,102.,202.)
    lamp.rotation_euler = (Vector((0.,0.,134.))-lamp.location).to_track_quat('-Z','Y').to_euler()
    lamp.visible_volume_scatter = False


def _return(nt, pv, deck):
    """Hot light returned by unresolved droplets. Tie the return to the
    simulation's local scattering mass, fading away from the luminous
    sheet over the deck, or the moving column alongside the trucks.
    """
    power = pv.inputs['Emission Strength']
    d = pv.inputs['Density']
    if power.is_linked or power.default_value or not d.is_linked:
        return
    # Leave this exposure branch below the builder's density network.
    y = min(n.location.y for n in nt.nodes) - 510.
    def node(kind, col, row=0):
        n = nt.nodes.new(kind)
        n.location = (pv.location.x-245.*col, y-435.*row)
        return n

    L = nt.links.new
    fall = node('ShaderNodeMapRange', 2, 1)
    fall.name = 'S4_Reflected fire'
    fall.interpolation_type = 'SMOOTHSTEP'
    if deck:
        mass = d.links[0].from_socket
        if pv.inputs['Density Attribute'].default_value == 'density':
            att = node('ShaderNodeAttribute', 3)
            att.attribute_name = 'density'
            prod = node('ShaderNodeMath', 2)
            prod.operation = 'MULTIPLY'
            L(att.outputs['Fac'],prod.inputs[0])
            L(mass,prod.inputs[1])
            mass = prod.outputs[0]
        geom = node('ShaderNodeNewGeometry', 4, 1)
        distance = node('ShaderNodeVectorMath', 3, 1)
        distance.operation = 'DISTANCE'
        L(geom.outputs['Position'],distance.inputs[0])
        distance.inputs[1].default_value = (0., 0., base.DECK_Z + 2.)
        L(distance.outputs['Value'],fall.inputs[0])
        bounds = (6., 46., 1.76, 0.)
    else:
        mass = d.links[0].from_socket
        coord = node('ShaderNodeTexCoord', 4, 1)
        coord.object = base.STACK
        axes = node('ShaderNodeSeparateXYZ', 3, 1)
        L(coord.outputs['Object'],axes.inputs[0])
        L(axes.outputs['Z'],fall.inputs[0])
        bounds = (-9., 23., 1.16, .16)
    for pin,value in zip(list(fall.inputs)[1:],bounds):
        pin.default_value = value
    bounce = node('ShaderNodeMath', 1)
    bounce.name = 'S4_Spray bounce'
    bounce.operation = 'MULTIPLY'
    L(mass,bounce.inputs[0])
    L(fall.outputs[0],bounce.inputs[1])
    pv.inputs['Emission Color'].default_value = (1., .659, .32, 1.)
    L(bounce.outputs[0],power)


def _quench():
    # Bring up scattering from fine drops in the air *below* each parked
    # truck. Keep the simulation's falloff and the header timings.
    for mat in bpy.data.materials:
        deck = mat.name == 'SPRAY_S4.steam'
        if not mat.use_nodes or not (deck or mat.name.startswith('DOUSE_S4_Quench')):
            continue
        nt = mat.node_tree
        for pv in list(nt.nodes):
            if pv.type != 'PRINCIPLED_VOLUME':
                continue
            d = pv.inputs['Density']
            if not d.is_linked:
                continue
            if deck:
                _return(nt, pv, True)
                continue
            gain = nt.nodes.new('ShaderNodeMath')
            gain.location = (pv.location.x-245., min(n.location.y for n in nt.nodes)-450.)
            gain.name = 'S4_Water in sunlight'
            gain.operation = 'MULTIPLY'
            gain.inputs[1].default_value = 3.45
            nt.links.new(d.links[0].from_socket, gain.inputs[0])
            nt.links.new(gain.outputs[0], d)
            pv.inputs['Anisotropy'].default_value = .39
            _return(nt, pv, False)


def _jets(sc):
    """The wet headers reflect the hot column below the far edge of the
    rocket. Resolve its elongated reflection on the water filaments.
    """
    wet = bpy.data.collections.get('DOUSE')
    if not wet:
        return
    light = bpy.data.lights.new('S4_ColumnInWater','AREA')
    light.shape = 'RECTANGLE'
    light.size = 11.2
    light.color = (1.,.768,.47)
    light.use_custom_distance = True
    light.cutoff_distance = 49.
    lamp = bpy.data.objects.new(light.name, light)
    sc.collection.objects.link(lamp)
    lamp.light_linking.receiver_collection = wet
    lamp.rotation_euler.x = pi/2
    lamp.visible_volume_scatter = False
    lamp.location = (0., 6.94, 0.)
    for f in range(-8,71):
        h = s.rise(base.time_at(f)) - 3.9 - base.DECK_Z
        lamp.location.z = base.DECK_Z + h*.5
        light.size_y = h
        light.energy = 352.*light.size*h
        lamp.keyframe_insert('location', index=2, frame=f)
        light.keyframe_insert('size_y', frame=f)
        light.keyframe_insert('energy', frame=f)


def _flow_handles(sc):
    """Carry the outermost solves over the edit handles only.

    Each domain was baked on 1..61. Use the boundary grid and continue
    its bulk flow about the outlet. Never run the billows in reverse.
    """
    for ob in sc.objects:
        if ob.type != 'VOLUME' or not ob.data.get('gas_key'):
            continue
        name = ob.name
        if name.endswith('_0001'):
            edge, end = 1, -8
        elif name.endswith('_0061'):
            edge, end = 61, 70
        else:
            continue
        # No start-up or cutoff flash seen at the handles.
        for fc in craft.curves(ob):
            if fc.data_path in ('hide_render','hide_viewport'):
                k = fc.keyframe_points[0 if edge == 1 else -1]
                if k.co.x == (0 if edge == 1 else 62):
                    fc.keyframe_points.remove(k)
                    fc.update()

        # Expand about the fixed outlet. In the tall jet, stretch the
        # solve to the rising source.
        outlet = Vector((0.,0.,base.GRADE))
        if name.startswith('SOUTH_'):
            outlet.y = base.MOUTHS[0]
            rates = (.07, .09, .185 if edge == 1 else .098)
        elif name.startswith('NORTH_'):
            outlet.y = base.MOUTHS[1]
            rates = (.084, .125, .075 if edge == 1 else .014)
        elif name.startswith('FIRE_'):
            rates = (0., 0., 0.)
        elif name.startswith('SPRAY_') and 'Deck' in name:
            outlet.z = base.DECK_Z
            rates = (.09, .085, .076)
        elif name.startswith('DOUSE_'):
            arm = int(name.split('Quench')[-1][:2]) if 'Quench' in name else 0
            if arm not in base.QUENCH:
                continue
            outlet = Vector(base.QUENCH[arm][0])
            rates = (.0, .0, .225)
        else:
            continue
        for f in (edge, end):
            if name.startswith('FIRE_'):
                a = s.rise(base.time_at(f)) - outlet.z
                c = s.rise(base.time_at(edge)) - outlet.z
                ob.delta_scale = (1., 1., a / c)
            else:
                ob.delta_scale = tuple(1. + r*(f-edge)/24. for r in rates)
            ob.delta_location = tuple((x-y)*(k-1.) for x,y,k in
                                      zip(ob.location, outlet, ob.delta_scale))
            for prop in ('delta_location', 'delta_scale'):
                ob.keyframe_insert(prop, frame=f)
        for fc in craft.curves(ob):
            if fc.data_path in ('delta_location','delta_scale'):
                for k in fc.keyframe_points:
                    k.interpolation = 'LINEAR'


def _water_handles():
    """Extend the builder's exact flow at the headers through the handles.
    Add only samples the existing absolute shape sequence omitted.
    """
    import sys
    spray = sys.modules.get('region_douse')
    w = getattr(spray, 'water', None)
    if not hasattr(spray, 'SEED') or not hasattr(spray, 'HEADER_M3_MIN'):
        return
    if not all(hasattr(w, name) for name in ('_jets', '_drains', '_deform')):
        return
    seed = spray.SEED
    for i in range(1, 8):
        ob = bpy.data.objects.get('DOUSE_A%02d_FallingWater' % i)
        if ob is None or not ob.data.shape_keys:
            continue
        keys = ob.data.shape_keys
        fc = next((c for c in craft.curves(keys) if c.data_path == 'eval_time'), None)
        if fc is None or fc.keyframe_points[-1].co.x != 62:
            continue
        spec = w._jets(i,seed,spray.HEADER_M3_MIN) + w._drains(i,seed)
        flow = w._deform(spec,seed+i)
        if len(flow(base.time_at(62))) != len(ob.data.vertices):
            continue

        def sample(f):
            k = ob.shape_key_add(name='S4_Stream_%03d'%f,from_mix=False)
            k.interpolation = 'KEY_LINEAR'
            k.data.foreach_set('co',flow(base.time_at(f)).ravel())
            return k.frame

        for f in range(63,71):
            fc.keyframe_points.insert(f,sample(f)).interpolation = 'LINEAR'
        # Absolute keys can only be appended. For the three already open
        # headers lead into the same shape as frame 0, then change banks
        # there. Old and new banks both contain the identical frame 0.
        if base.PARK_T[i-1] == 0.:
            for f in range(-8,0):
                fc.keyframe_points.insert(f,sample(f)).interpolation = 'LINEAR'
            join = fc.keyframe_points.insert(-.05,sample(0))
            join.interpolation = 'CONSTANT'
        fc.update()


def _handles(sc):
    # The shared motion has full preroll and ends two frames after the
    # cut. Sample the same clock through the extra shutter interval.
    for f in range(64,71):
        t = base.time_at(f)
        s.set_stack(base.STACK,t,f)
        s.set_cape(base.CAPE,t,f)
        s.set_pad(base.PAD,t,f)
    wash = sc.objects.get('FIRE_Wash.Bounce')
    core = sc.objects.get('FIRE_Heart.Pad')
    for f in (*range(-8,0), *range(63,71)):
        t = base.time_at(f)
        if wash and all(wash.get(k) for k in ('Ridge','Lips','South','North','Impact','Column')):
            s.set_flame_light(wash,t,f)
        if core:
            length = -min(v.co.z for v in core.data.vertices)
            core.scale.z = (s.rise(t)+core.location.z-base.APRON_Z)/length
            core.keyframe_insert('scale',index=2,frame=f)
    for mat in bpy.data.materials:
        if mat.name.startswith('FIRE_') and mat.use_nodes:
            for fc in craft.curves(mat.node_tree):
                if 'Shear time' in fc.data_path:
                    fc.extrapolation = 'LINEAR'
    # Each wind field is translated at the measured speed of the wind.
    for group in bpy.data.node_groups:
        ad = group.animation_data
        if ad and ad.action and ad.action.name.startswith('SITE_') and ' gust' in ad.action.name:
            for fc in craft.curves(group):
                if len(fc.keyframe_points)==2 and fc.keyframe_points[0].interpolation=='LINEAR':
                    fc.extrapolation = 'LINEAR'
    _water_handles()
    _flow_handles(sc)


def _fire():
    """Wide lens transfer. Track the mixing layer in metres from the bells.
    Preserve the dark turbine film, the five inlets and the simulated plume.
    Use one shear field for the incandescent core and the turbulent margin.
    """
    from region_fire import Field
    for core in (True, False):
        m = bpy.data.materials.get('FIRE_EMIT_Pad' if core else 'FIRE_EMIT_Mantle.column')
        if not m:
            continue
        F = Field(m)
        nodes = F.tree.nodes
        xy, z = F.stack()
        op, vec, ramp, mul = F.op, F.vec, F.ramp, F.times
        r = vec('LENGTH', xy)
        # The large eddies drift through about 4 m per frame. Small
        # streaks are unresolved at a kilometre through the half shutter.
        offset = F.scalar(0.,'S4 downstream')
        for f in (-9, 71):
            offset.default_value = -94.*(f-1)/24.
            offset.keyframe_insert('default_value', frame=f)
        for c in craft.curves(F.tree):
            if 'S4 downstream' in c.data_path:
                for k in c.keyframe_points:
                    k.interpolation = 'LINEAR'
        pos = vec('ADD',xy,F.xyz(0.,0.,op('ADD',z,offset)))
        shear = F.grain(pos,.155,2.1)
        dev = op('MULTIPLY_ADD',shear,5.1,-2.55)
        width = ramp(z,3.,49.,6.38,7.46)
        front = op('MULTIPLY_ADD',dev,ramp(z,3.,36.,.45,1.28),r)
        edge = op('SUBTRACT',front,width)
        em = next(n for n in nodes if n.type=='EMISSION')
        if core:
            # Slightly wider and cooler downstream. Keep the axial
            # radiance many stops above the sunlit paint all the way down.
            out = nodes['Thrust'].inputs[0]
            radiance = mul(ramp(z,2.91,6.5),ramp(z,7.,78.,4.65,2.42),
                           ramp(edge,-3.2,1.06,1.,0.))
            F.wire(radiance,out)
            F.wire(F.mix((1.,.864,.59,1.),(1.,.325,.016,1.),
                         ramp(edge,-4.1,-.16)),em.inputs['Color'])
        else:
            # Use the actual VDB at the edge, around the exits and over
            # the liner. Average subpixel striations in the turbine gas.
            grids={n.attribute_name:n.outputs['Fac'] for n in nodes if n.type=='ATTRIBUTE'}
            d=base.BELL_XY[0][0]
            near=op('MINIMUM',r,vec('DISTANCE',vec('ABSOLUTE',xy),(d,d,0.)))
            heat = op('MINIMUM',grids['flame'],1.)
            gas = op('MINIMUM',op('MULTIPLY_ADD',grids['density'],3.5,heat),1.)
            lit = ramp(op('MULTIPLY_ADD',dev,.54,z),2.48,3.19)
            tau = mul(gas,ramp(z,-.02,.03),op('SUBTRACT',1.,lit),
                      ramp(near,1.5,1.97,5.7,0.))
            v = F.node('ShaderNodeSeparateXYZ')
            F.link(F.node('ShaderNodeNewGeometry').outputs['Position'], v.inputs[0])
            at_deck = ramp(v.outputs[2],2.,9.,3.5,0.)
            skin = ramp(op('SUBTRACT',edge,at_deck),-1.54,1.1,1.,0.)
            hot = mul(lit,skin,heat)
            power = mul(hot,op('POWER',op('MULTIPLY_ADD',heat,.76,.24),4.),
                        ramp(edge,-1.8,.57,2.2,.51))
            spectrum = F.mix((1.,.847,.41,1.),(1.,.272,.018,1.),ramp(edge,-2.4,.42))
            glow = vec('ADD',vec('SCALE',spectrum,power),
                       vec('SCALE',(.124,.031,.008),tau))
            F.wire(glow,em.inputs[0])
            ab = next(n for n in nodes if n.type=='VOLUME_ABSORPTION')
            F.wire(op('MULTIPLY_ADD',hot,.098,tau), ab.inputs['Density'])


def _air(sc):
    # Let hard sunlight through high, thin cirrus, with less difference
    # between clear sky and the brightest veils over the pad.
    for n in sc.world.node_tree.nodes:
        if n.name == 'LOOK_High overcast':
            n.inputs[4].default_value = .154
        if n.name == 'LOOK_High cirrus':
            n.inputs[2].default_value = (.249,.265,.294,1.)
        if n.type=='MIX_RGB' and abs(n.inputs[1].default_value[0]-.129)<1e-5:
            n.inputs[2].default_value = (.053,.111,.206,1.)
    for n in sc.node_tree.nodes:
        if n.label == 'FILM_lens_grain':
            n.inputs[0].default_value = .62
    # Wind is in the existing shader's animated coordinate system.
    water = base.CAPE['cape_water'].node_tree
    for n in water.nodes:
        if n.label=='Two scales of chop':
            n.inputs[1].links[0].from_node.inputs[1].default_value=(.233,.34,0.)
        if n.label=='Swell':
            n.inputs['Detail'].default_value = 3.4


def _banks(sc):
    """Meter the reflected light under the drifting scrolls separately
    from the white-hot flame. Preserve cooler, dilute fringes aloft.
    """
    for m in bpy.data.materials:
        if m.name.startswith('SOUTH_EMIT_Crest'):
            for n in m.node_tree.nodes:
                if n.label=='Condensed heads':
                    n.inputs[1].default_value=.205
                    n.inputs[2].default_value=.508
                if n.label=='Mist and dense heads':
                    n.inputs[1].default_value=(.69,.74,.79,1.)
                    n.inputs[2].default_value=(1.,.959,.875,1.)
                if n.label=='Direct return':
                    n.inputs[1].default_value=.34
                    n.inputs[4].default_value=1.92
                if n.type=='MAP_RANGE' and n.inputs[2].default_value==85.:
                    n.inputs[2].default_value=69.
        if m.name.startswith('NORTH_EMIT_S4'):
            for n in m.node_tree.nodes:
                if n.label=='Lifting folds':
                    n.inputs[1].default_value=(.955,.878,.805,1.)
                    n.inputs[2].default_value=(.697,.452,.339,1.)
                if n.label=='Soot load':
                    n.inputs[1].default_value=.34
                    n.inputs[2].default_value=.82
                if n.label=='Wet rim and dense core':
                    n.inputs[1].default_value=.40
                    n.inputs[4].default_value=2.39
    # Keep the source at the fixed deck. Let the top of the steam
    # run up the steel faster as the rising column heats the inner bays.
    m = bpy.data.materials.get('SPRAY_S4.steam')
    if m:
        for n in m.node_tree.nodes:
            if n.name.startswith('Dissipation') and n.inputs[2].default_value==41.:
                for pin,a,b in ((n.inputs[1],28.,43.),(n.inputs[2],43.,59.)):
                    for f in (-8,70):
                        pin.default_value=a+(f-1)/60.*(b-a)
                        pin.keyframe_insert('default_value', frame=f)
            if n.name=='S4_Reflected fire':
                n.inputs[2].default_value=54.
                n.inputs[3].default_value=1.64
            if n.name=='Entrained water at ground level':
                n.inputs[1].default_value=3.
                n.inputs[2].default_value=22.
                n.inputs[3].default_value=4.2
            if n.name=='Droplet fraction':
                n.inputs[4].default_value=3.7
        for o in sc.objects:
            if o.type=='VOLUME' and o.name.startswith('SPRAY_S4_Deck'):
                f = int(o.name.split('_')[-1])
                rise = 1.04 + .46*(f-1)/60.
                o.location.z = base.DECK_Z+(o.location.z-base.DECK_Z)*rise
                o.scale.z *= rise


# Keep the packed voxel fields. For the two distant banks,
# cache in-scattered daylight in the moving gas in world metres.
_lighting_grids = []

def _inscatter(grid,north):
    import numpy as np
    import openvdb as vdb
    lo,hi=grid.evalActiveVoxelBoundingBox()
    h=grid.transform.voxelSize()[0]
    dim=tuple(h-l+1 for h,l in zip(hi,lo))
    mass=np.zeros(dim,'f')
    grid.copyToArray(mass,ijk=lo)
    # Concentrate the dense, cool droplets in the rolling sheets.
    # Restore contrast over a two-cell stencil before transporting light.
    edge=np.zeros_like(mass)
    for j in range(3):
        a=mass.swapaxes(0,j)
        e=edge.swapaxes(0,j)
        diff=a[2:]-a[:-2]
        e[2:]+=diff
        e[:-2]-=diff
    mass+=np.clip((.026 if north else .144)*edge,-.44*mass,.18)
    del edge,diff
    grid.clear()
    grid.copyFromArray(mass,ijk=lo,tolerance=.044)
    # March east to west along the solar vector. Interpolate the incoming
    # beam across each YZ plane. Transmittance to a cell centre is half a
    # step inside that cell. Unit incoming irradiance in clear air.
    depth=mass*mass*(.89 if north else 1.21)*h
    depth*=np.clip((mass-.108)*3.4,.085,1.)
    beam=np.exp(-.626*depth)
    incoming=np.ones_like(beam[0])
    for i in range(len(beam)-1,-1,-1):
        sky=beam[i]
        flux=incoming*sky
        incoming=flux*sky
        beam[i]=flux
        incoming[:-1]+=.114*(incoming[1:]-incoming[:-1])
        incoming[:,:-1]+=.745*(incoming[:,1:]-incoming[:,:-1])
        incoming[-1,:]=1.
        incoming[:,-1]=1.
    # Diffuse skylight with overhead occlusion. Eight local scattering
    # steps with increasing mean free path. Diffusion leaves narrow
    # cast shadows in the direct component.
    top=np.cumsum(depth[:,:,::-1],axis=2)[:,:,::-1]
    top-=.5*depth
    np.exp(-.65*top,out=top)
    source=.70*beam+.30*top
    del top,depth
    diffuse=source.copy()
    for step in (1,1,2,2,2,3,4,5):
        for j in range(3):
            p=diffuse.swapaxes(0,j)
            p[step:-step]=.5*p[step:-step]+.25*(p[:-2*step]+p[2*step:])
    light=.35*source+.65*diffuse
    # Store the product. Dark neighbouring cells should not brighten or
    # darken the boundary based on the interpolation of empty air.
    light*=mass
    illum=vdb.FloatGrid()
    illum.name='skylight'
    illum.transform=grid.transform
    illum.saveFloatAsHalf=True
    illum.copyFromArray(light,ijk=lo,tolerance=.008)
    return illum


def _bank_bounce(sc):
    import os, tempfile,openvdb as vdb
    from region_fire import Field
    tmp=tempfile.TemporaryDirectory(prefix='S4_daylight_')
    _lighting_grids.append(tmp)
    from concurrent.futures import ThreadPoolExecutor
    # Each worker receives plain paths and processes one independent
    # numerical field. All access to Blender stays on the main thread.
    def illuminate(args):
        path,dst,north=args
        grids=vdb.readAll(path)[0]
        d=next(g for g in grids if g.name=='density')
        grids.append(_inscatter(d,north))
        vdb.write(dst,grids=grids)

    records=[]
    media=set()
    for o in sc.objects:
        if o.type!='VOLUME' or not o.name.startswith(('NORTH_S4_Bank','SOUTH_S4_Ramp')):
            continue
        dst=os.path.join(tmp.name,o.name+'.vdb')
        records.append((o.data, (bpy.path.abspath(o.data.filepath),dst,o.name.startswith('NORTH'))))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(illuminate, [job for data,job in records]))
    for data,job in records:
        data.filepath=job[1]
        data['gas_key']='Daylight_'+data['gas_key']
        media.add(data.materials[0])
    for m in media:
        F=Field(m)
        n=m.node_tree.nodes
        north=m.name.startswith('NORTH')
        pv=next(a for a in n if a.type=='PRINCIPLED_VOLUME')
        out=next(a for a in n if a.type=='OUTPUT_MATERIAL')
        attr=F.node('ShaderNodeAttribute')
        attr.attribute_name='skylight'
        mass=next(a for a in n if a.type=='ATTRIBUTE' and a.attribute_name=='density').outputs['Fac']
        gain=F.op('DIVIDE',attr.outputs['Fac'],mass)
        gain=F.op('MINIMUM',gain,1.)
        def src(key): return pv.inputs[key].links[0].from_socket
        ext=src('Density')
        if not north:
            ext=F.times(ext,mass)
        col=src('Color')
        if north:
            bottom=next(a for a in n if a.label=='Entrained fraction')
            gain=F.op('MULTIPLY_ADD',bottom.outputs[0],.18,gain)
        value=F.op('MULTIPLY_ADD',gain,.902 if north else 1.01,.051 if north else .097)
        sun=F.vec('MULTIPLY',col,(1.,.724,.582) if north else (1.,.902,.747))
        scatter=F.vec('SCALE',sun,F.times(value,ext))
        heat=F.vec('SCALE',src('Emission Color'),F.times(src('Emission Strength'),1.42 if north else 1.83))
        extinction=F.node('ShaderNodeVolumeAbsorption')
        extinction.inputs[0].default_value=(0.,0.,0.,1.)
        F.wire(ext,extinction.inputs[1])
        light=F.node('ShaderNodeEmission')
        F.wire(F.vec('ADD',scatter,heat),light.inputs[0])
        mix=F.node('ShaderNodeAddShader')
        F.wire(light.outputs[0],mix.inputs[0])
        F.wire(extinction.outputs[0],mix.inputs[1])
        F.wire(mix.outputs[0],out.inputs['Volume'])


def _march(sc):
    # Each medium has a characteristic scale. Sample finely where the
    # layers meet below the bells and coarsely in the distant trench gas.
    sc.cycles.volume_step_rate = 3.85
    for m in bpy.data.materials:
        if m.get('gas_look') or m.name.startswith('FIRE_EMIT'):
            m.cycles.volume_sampling = 'DISTANCE'
        if m.name.startswith('FIRE_EMIT'):
            m.cycles.volume_step_rate = 3.8
    for o in sc.objects:
        if o.type != 'VOLUME':
            continue
        name=o.name.split('_')[0]
        step = dict(SOUTH=1.45, NORTH=1.45, FIRE=.72, SPRAY=1.19, DOUSE=.65).get(name)
        if any(x in o.name for x in ('Wedge','Channels','Runout')):
            step = 2.35
        if step:
            o.data.render.step_size=step


def _lagoon_handles(sc):
    # The later motion pass starts its sky drift and bird poses at -1.
    # Continue the actual wind and the first stroke back over the handle.
    import random
    for fc in craft.curves(sc.world.node_tree):
        if 'MOTION_Northward drift' in fc.data_path:
            fc.extrapolation='LINEAR'
    wings=sorted([o for o in sc.objects if o.name.startswith('MOTION_Lagoon.Pinions')],
                 key=lambda o:o.name)
    for j,(wing,hz) in enumerate(zip(wings,(2.43,2.52,2.29))):
        body=wing.parent
        if not body or not wing.data.shape_keys:
            continue
        rate=random.Random(69169+j*131).uniform(.942,1.071)
        period=base.RATE/(hz*rate)
        for fc in craft.curves(body):
            if fc.data_path in ('location','rotation_euler'):
                # Continue the bank and horizontal velocity at the first
                # sample. Average the lift over one beat of the wings.
                start=fc.evaluate(-1)
                span=period if (fc.data_path=='location' and fc.array_index==2) else 1.
                speed=(fc.evaluate(-1+span)-start)/span
                fc.keyframe_points.insert(-9,start-8*speed).interpolation='LINEAR'
                fc.update()
        for fc in craft.curves(wing.data.shape_keys):
            samples=[(f,fc.evaluate(f+period)) for f in range(-9,-1)]
            for f,x in samples:
                fc.keyframe_points.insert(f,x).interpolation='LINEAR'
            fc.update()


def _refine(sc):
    _lagoon_handles(sc)
    _fire()
    _banks(sc)
    _air(sc)
    _bank_bounce(sc)
    _march(sc)


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _handles(sc)
    _light(sc)
    _quench()
    _jets(sc)
    ceiling = sc.cycles.samples
    filmlook.quality(sc, 'wide')
    sc.cycles.samples = ceiling
    _refine(sc)
    filmlook.motion_blur(sc, .5)
    sc.frame_set(1)
