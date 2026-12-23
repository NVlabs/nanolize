"""C62–123. Measure the climbing black point against the yellow arch."""
import math
import random
import bpy
from mathutils import Vector
import base as b
import shared as s
import craft
import filmlook

# The long axis of the head is normal to the horizontal line joining
# the tip and the crown at the crossing. Frame with the sliding back.
MOUNT = (574.65, -139.8, -20.65)
LENS = 129.6
AIM_YZ = (5.8, 93.35)
FOCUS = 598.
STOP = 5.6

def _head(cam):
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    for track in list(cam.constraints):
        cam.constraints.remove(track)
    cam.rotation_mode = 'XYZ'
    cam.location = MOUNT
    cam.delta_location = (0., 0., 0.)
    cam.delta_rotation_euler = (0., 0., 0.)
    lens = cam.data
    lens.type = 'PERSP'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = LENS
    lens.dof.focus_object = None
    lens.dof.focus_distance = FOCUS
    lens.dof.aperture_blades = 9
    print("S2 DOF", filmlook.dof(cam, 'medium', fstop=STOP, coc_mm=36./3840.))
    x,y,z = MOUNT
    ty,tz = AIM_YZ
    crossing = b.world_at((0.,0.,b.TIP),31)
    # The near end is the high point of the silhouette from this bank.
    theta = math.atan2(b.SHED_X[1], b.RIDGE[1]-crossing.y)
    pitch = math.radians(1.65)
    cam.rotation_euler = (math.pi/2+pitch, 0., math.pi/2-theta)
    along = x*math.cos(theta)+(ty-y)*math.sin(theta)
    across = -x*math.sin(theta)+(ty-y)*math.cos(theta)
    d = along*math.cos(pitch)+(tz-z)*math.sin(pitch)
    lens.shift_x = LENS/36. * across/d
    lens.shift_y = LENS/36. * ((tz-z)*math.cos(pitch)-along*math.sin(pitch))/d
    # Hold the horizon. The long-range instrument mount feels the blast
    # as a very small, irregular pitch and yaw through the head.
    n, pre = b.N, 10
    s.pad_shiver(cam,n+2*pre,b.time_at(1-pre),site='metric',slow=b.SLOW,
                 first_frame=1-pre,seed=507)


def _daylight(scene):
    scene.view_settings.exposure = .965
    key = bpy.data.objects.get('BASE_LAMP_East')
    if key:
        key.data.energy = 3.09
    if scene.world and scene.world.use_nodes:
        nodes = scene.world.node_tree.nodes
        fill = nodes.get('Background')
        if fill:
            fill.inputs['Strength'].default_value = .285
        # Hold the high veil at almost the neighbouring print exposure.
        # Ease the deep blue over the mast as the sightline rises.
        if nodes.get('LOOK_Horizon'):
            sky = next((n for n in nodes if n.type=='BACKGROUND' and n!=fill),None)
            tint = next((n for n in nodes if n.type=='MIX_RGB'
                        and not n.name.startswith('LOOK_')),None)
            if sky and tint:
                sky.inputs['Strength'].default_value = 1.10
                tint.inputs[1].default_value = (.158,.247,.376,1.)
                tint.inputs[2].default_value = (.056,.112,.199,1.)
                overcast = nodes.get('LOOK_High overcast')
                if overcast:
                    overcast.inputs[4].default_value = .129
    if scene.node_tree:
        for node in scene.node_tree.nodes:
            if node.label == 'FILM_lens_grain':
                node.inputs[0].default_value = .6
    # Account for screening by the near rolling bank. Keep the cast on
    # the throat of the tower but let the high tank go back to enamel.
    for name, trim in (('South',-2.25),('North',-1.06),
                       ('Impact',1.38),('Column',1.16)):
        lamp = bpy.data.objects.get('FIRE_LAMP_'+name)
        if lamp:
            lamp.data.exposure += trim
    # The sunlit return from the west side of the boiling deck wash
    # catches the trailing drops and the steam behind the trucks.
    if bpy.data.objects.get('FIRE_LAMP_Impact'):
        light = bpy.data.lights.new('S2_Deck return','AREA')
        light.shape = 'DISK'
        light.size = 16.
        light.color = (1.,.74,.455)
        # More of the column shines back through the rising spray.
        for f in range(-9,b.N+11):
            light.energy = 8150. + 685.*s.rise(b.time_at(f))
            light.keyframe_insert('energy',frame=f)
        ob = bpy.data.objects.new('S2_Deck return',light)
        scene.collection.objects.link(ob)
        ob.location = (-28.,8.,44.)
        ob.rotation_euler = (Vector((0.,7.,72.))-ob.location).to_track_quat('-Z','Y').to_euler()


def _veiling_glare(sc):
    """The film print's bloom only sees sources inside the gate. The open
    column is several degrees below it. Approximate its wider scatter by
    the projected solid angle of the flame times an inverse-square wing.
    Work in linear light ahead of the shared print, on the same lens.
    """
    from bpy_extras.object_utils import world_to_camera_view
    nt = sc.node_tree
    if not nt:
        return
    veil = next((n for n in nt.nodes if n.label=='Low altitude scattering'),None)
    coords = next((n for n in nt.nodes if n.label=='FILM_lens_xy'),None)
    if not veil or not coords:
        return
    p = filmlook._new(nt,'SeparateXYZ','S2_Projected gate',-1680,1120)
    nt.links.new(coords.outputs['Normalized'],p.inputs[0])
    def op(label,kind,*args,x,y):
        return filmlook._math(nt,'S2_'+label,kind,*args,x=x,y=y)
    dx = op('Across','SUBTRACT',p.outputs[0],.45,x=-1450,y=1280)
    dy = op('Above','MULTIPLY_ADD',p.outputs[1],9./16.,.22,x=-1450,y=1060)
    d2 = op('Source radius','MULTIPLY_ADD',dx,dx,.002,x=-1230,y=1280)
    dist = op('Radial falloff','MULTIPLY_ADD',dy,dy,d2,x=-995,y=1120)
    scatter = op('Wide angle scatter','DIVIDE',.0014,dist,x=-790,y=1120)
    sc.camera.update_tag()
    bpy.context.view_layer.update()
    for f,t in b.samples(10,10):
        visible = max(.0,s.rise(t)-b.BAND-b.DECK_Z)
        z = b.DECK_Z + visible*.61
        pt = world_to_camera_view(sc,sc.camera,Vector((0.,0.,z)))
        for pin,value in ((dx.node.inputs[1],pt.x),
                          (dy.node.inputs[2],-pt.y*9./16.),
                          (scatter.node.inputs[0],.00074+.000087*visible)):
            pin.default_value = value
            pin.keyframe_insert('default_value',frame=f)
    base = veil.inputs[1]
    flare = filmlook._mix(nt,'S2_Column glare','ADD',base.links[0].from_socket,
                          (1.,.551,.212,1.),x=-540,y=865)
    nt.links.new(scatter,flare.node.inputs[0])
    nt.links.new(flare,base)


def _steel_print():
    """Preserve the underlying seam masks and the wet/dry response.
    Let the high, sun-bleached red lead separate from the lower runs.
    Keep the yellow end distinct from the hot reflections on the arm."""
    for name in ('STEEL_Seasoned oxide','STEEL_Fixed.red',
                 'STEEL_Fixed.Weathered red lead','STEEL_Fixed.Thick weld primer'):
        m = bpy.data.materials.get(name)
        if not m:
            continue
        for node in m.node_tree.nodes:
            if node.type!='VALTORGB' or len(node.color_ramp.elements)!=9:
                continue
            for stop in node.color_ramp.elements:
                r,g,blue,a = stop.color
                f = stop.position
                stop.color = (r*(.84+.20*f),g*(.91+.42*f),blue*(.93+.49*f),a)
    mat = bpy.data.materials.get('CROWN_Coat.Vault')
    if mat:
        nt = mat.node_tree
        base = nt.nodes['Principled BSDF'].inputs['Base Color']
        dye = nt.nodes.new('ShaderNodeMixRGB')
        dye.label = 'Sunlit yellow enamel'
        dye.blend_type = 'MULTIPLY'
        dye.inputs[0].default_value = 1.
        dye.inputs[2].default_value = (1.07,1.055,.53,1.)
        nt.links.new(base.links[0].from_socket,dye.inputs[1])
        nt.links.new(dye.outputs[0],base)


def _steam():
    """The southern turn just enters left when looking along the lagoon.
    Continue the shared mouth at this shot's 30 fps, with edit handles.
    """
    if any(o.type == 'VOLUME' and o.name.startswith('SOUTH_')
           for o in bpy.context.scene.objects):
        return
    walls = tuple(w for w in b.SOLIDS if '.Wall' in w.name)
    first, last = -8, b.N+9
    mat = s.exhaust_material('S2_Wet', 'south', density=.98, anisotropy=.36)
    # The shared shader passes in the grid density on its input already.
    pv = next(n for n in mat.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
    pv.inputs['Density Attribute'].default_value = ''
    # Let the thin spray evaporate gradually. Use the simulated density
    # itself to pick up the edges of the condensing, denser curls.
    nt = mat.node_tree
    grid = next(n for n in nt.nodes if n.type=='ATTRIBUTE'
                and n.attribute_name=='density').outputs['Fac']
    mass = nt.nodes.new('ShaderNodeMapRange')
    mass.label = 'Condensation'
    mass.location = (pv.location.x-560, pv.location.y-480)
    mass.interpolation_type = 'SMOOTHSTEP'
    for pin,value in zip(list(mass.inputs)[1:5], (.03,.13,.046,1.72)):
        pin.default_value = value
    nt.links.new(grid,mass.inputs[0])
    gain = nt.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    gain.location = (pv.location.x-240, pv.location.y-400)
    nt.links.new(pv.inputs['Density'].links[0].from_socket,gain.inputs[0])
    nt.links.new(mass.outputs[0],gain.inputs[1])
    nt.links.new(gain.outputs[0],pv.inputs['Density'])
    with b.active('S2_Steam') as col:
        vol = s.launch_gas('S2_Ramp', kind='south',
                   T=b.time_at(first), frames=(first,last), slow=b.SLOW,
                   box=((-79.,-222.,b.GRADE), (85.,-36.,193.)),
                   obstacles=walls, res=112, wind=b.WIND,
                   warm=161, seed=505, threads=16, detail=1,
                   buoyancy=4.1, collection=col, look=mat, hold=True)
    # Turn the lifted bank into the northward breeze, about the mouth
    # itself. As the rising gas slows the top is carried further inland.
    # The rolling detail and timing remain those of the simulated flow.
    pivot = Vector((0.,b.MOUTHS[0],-17.8))
    vol.scale.y = .79
    for f,t in b.samples(10,10):
        vol.rotation_euler.x = -math.atan2(b.WIND[1],38.-19.*s._ease((t-2.68)/2.82))
        vol.location = pivot - vol.rotation_euler.to_matrix() @ Vector(
                (0.,vol.scale.y*pivot.y,pivot.z))
        vol.keyframe_insert('location',frame=f)
        vol.keyframe_insert('rotation_euler',frame=f)
    for ob in vol.children:
        ob.data.render.step_size = 1.78


def _remnant(ob):
    # The disconnect bakes have exactly the cut length. Carry the edge
    # grids out into the handles on the wind, falling as the gas cools.
    curves = craft.curves(ob)
    gate = next((fc for fc in curves if fc.data_path=='hide_render'),None)
    if not gate:
        return
    for frame, extra in ((1,-9), (b.N,9)):
        if gate.evaluate(frame) > .5 or gate.evaluate(frame+extra)<.5:
            continue
        for fc in curves:
            if fc.data_path in ('hide_render', 'hide_viewport'):
                for key in fc.keyframe_points:
                    if abs(key.co.x-(frame+math.copysign(1,extra))) < .01:
                        key.co.y = 0.
                fc.update()
        if 'Breakaway' in ob.name:
            for f in (frame, frame+extra):
                dt = (f-frame)/b.RATE
                ob.delta_location = (b.WIND[0]*dt, b.WIND[1]*dt, -1.55*dt)
                ob.keyframe_insert('delta_location', frame=f)
            for fc in craft.curves(ob):
                if fc.data_path=='delta_location':
                    for key in fc.keyframe_points:
                        key.interpolation='LINEAR'


def _chips(ob):
    # The linked plates are normally scaled out half a frame past the
    # shutter. Extend flights already in the air at either edge.
    curves = craft.curves(ob)
    z = next((c for c in curves if c.data_path=='location' and c.array_index==2),None)
    if z is None or max(z.evaluate(f) for f in (1,b.N)) < 36.:
        return
    birth = b.frame_at(ob['release_T'])
    for fc in curves:
        if fc.data_path in ('location','rotation_quaternion'):
            fc.extrapolation = 'LINEAR'
        elif fc.data_path=='scale':
            pts=fc.keyframe_points
            if len(pts)<4:
                continue
            if (abs(pts[0].co.x-.02)<.02 and pts[1].co.y>0.
                    and birth+b.SLOW<=pts[1].co.x):
                pts[0].co = (birth+b.SLOW,pts[1].co.y)
                pts.insert(birth,0.).interpolation='LINEAR'
            if (abs(pts[-1].co.x-b.N-.98)<.02 and pts[-2].co.y>0.
                    and pts[-2].co.y>=pts[-3].co.y):
                pts[-1].co.y=pts[-2].co.y
            fc.update()


def _handles(scene):
    # The common rig already carries long preroll and two post frames.
    for f in range(b.N+3,b.N+11):
        t = b.time_at(f)
        s.set_stack(b.STACK,t,f)
        s.set_tower(b.LUT,t,f)
    for ob in scene.objects:
        if ob.type=='VOLUME' and ob.name.startswith('DOUSE_'):
            _remnant(ob)
        elif ob.name.startswith('LIFE_') and 'release_T' in ob:
            _chips(ob)
        elif ob.name.startswith(('CROWN_', 'ARMS_', 'FIRE_LAMP_')):
            for fc in craft.curves(ob):
                if fc.data_path in ('location','rotation_euler','delta_rotation_euler'):
                    fc.extrapolation='LINEAR'


def _hose_handles(scene):
    """Keep the slack lines flexing even if the cut uses the handles.
    Extend the original arm solver with its original initial conditions.
    Leave the original keys intact for every in-shot exposure.
    """
    import sys
    from types import SimpleNamespace
    arms = sys.modules.get('region_arms')
    if not arms or not hasattr(arms,'hose_motion'):
        return
    padded = SimpleNamespace(**vars(b))
    padded.N = b.N+16
    padded.time_at = lambda f: b.time_at(f-8)
    padded.samples = lambda pre,end: b.samples(pre+8,end+8)
    # tail_shape needs material names only to assign faces. Here we are
    # sampling positions on the existing mesh, so slots go unused.
    swatches = SimpleNamespace(**{k:k for k in
        'hose linen rubber steel ochre brass graphite tin'.split()})
    for ob in scene.objects:
        if ob.type!='MESH' or not ob.name.startswith('ARMS_'):
            continue
        keys = ob.data.shape_keys
        if not keys or not keys.name.startswith('ARMS_Free line '):
            continue
        if len(keys.key_blocks)!=b.N+2 or keys.use_relative:
            continue
        i = int(keys.name.rsplit(' ',1)[-1])
        fc = next(curve for curve in craft.curves(keys) if curve.data_path=='eval_time')
        # Only the solver needs the longer clock. Restore it before baking.
        original = arms.b
        try:
            arms.b = padded
            path = dict(arms.hose_motion(i))
        finally:
            arms.b = original
        def pose(f,axes):
            return arms.tail_shape(i,path[f],swatches,axes).v
        def append(f,verts):
            key = ob.shape_key_add(name='S2_End %d'%f,from_mix=False)
            key.interpolation = 'KEY_LINEAR'
            key.data.foreach_set('co',[x for v in verts for x in v])
            return key.frame
        # Transport the cross section from frame 0 in each direction.
        axes = {}
        for f in range(b.N+2):
            pose(f,axes)
        for f in range(b.N+2,b.N+10):
            value=append(f,pose(f,axes))
        fc.keyframe_points.insert(f,value).interpolation='LINEAR'
        # Absolute keys can only append. Join the two identical copies of
        # frame 0 with a constant step just before 0 to run into the shot.
        axes = {}
        zero = append(0,pose(0,axes))
        for f in range(-1,-9,-1):
            value=append(f,pose(f,axes))
        fc.keyframe_points.insert(-8.,value).interpolation='LINEAR'
        fc.keyframe_points.insert(-.02,zero).interpolation='CONSTANT'
        fc.update()


def _grit_handles():
    """Carry airborne flecks past the end gates of LIFE's instance cloud.
    Each key is four rows of N triples: position, two axes and scale.
    The original half-frame keys remain intact through both shutters.
    """
    import numpy as np
    ob = bpy.data.objects.get('LIFE_Grit')
    if not ob or not ob.get('flights'):
        return
    keys = ob.data.shape_keys
    if not keys or len(keys.key_blocks)!=2*(b.N+1)+1:
        return
    fc = next(c for c in craft.curves(keys) if c.data_path=='eval_time')
    def sample(k):
        row = np.empty((4,ob['flights'],3),dtype='f')
        keys.key_blocks[k].data.foreach_get('co',row.ravel())
        return row
    def append(name,coords):
        key = ob.shape_key_add(name='S2_Grains '+name,from_mix=False)
        key.interpolation = 'KEY_LINEAR'
        key.data.foreach_set('co',coords.ravel())
        return key.frame
    for index,step,frame in ((2*(b.N+1),-1,b.N+9), (0,1,-8)):
        edge,inner,next_row = (sample(index+j*step) for j in range(3))
        keep = ((edge[0,:,2]>43.) & (inner[3,:,0]>.0001)
                & (inner[3,:,0]>=.999*next_row[3,:,0]))
        edge[3,keep] = inner[3,keep]
        keys.key_blocks[index].data.foreach_set('co',edge.ravel())
        if index==0:
            zero = append('0',edge)
            fc.keyframe_points.insert(-.02,zero).interpolation='CONSTANT'
        # Coast on the last half-frame velocity with a little gravity.
        finish = edge.copy()
        finish[0,keep] += (inner[0,keep]-next_row[0,keep])*16.
        finish[0,keep,2] -= .5*9.81*(8./b.RATE)**2
        finish[1:3,keep] += (inner[1:3,keep]-next_row[1:3,keep])*8.
        value=append(str(frame),finish)
        fc.keyframe_points.insert(frame,value).interpolation='LINEAR'
        print('S2 continuing grains',frame,int(keep.sum()))
    fc.update()


def _fractures():
    """A little spall from the upper two rime belts. Each row names a
    real cell of the launch adhesion field, its broadest piece in metres
    and the number of smaller splinters. Use LIFE's own broken edges.
    """
    lumps = ((2,5658,.54,13), (1,4067,.77,16), (2,8692,.36,6),
             (2,3427,.68,22), (1,6131,.52,8), (2,2460,.43,10),
             (1,6944,.81,17), (2,5990,.37,6),
             (2,10161,.69,7), (1,1500,.65,9), (1,2145,.74,11),
             (1,4064,.55,5), (2,12074,.56,7))
    casts = sorted({o.data for o in bpy.context.scene.objects if o.type=='MESH'
                    and o.data.name.startswith('LIFE_Rime.P')},key=lambda m:m.name)
    if not casts:
        return
    first, last = -8, b.N+9
    masks = s._ice_sources()
    clock = {}
    with b.active('S2_Rime') as col:
        for stage,cell,span,count in lumps:
            _,n,rows,r,z0,z1 = s.ICE_BELTS[stage]
            row,idx = divmod(cell,n)
            cells,release = masks[stage]
            t = float(release[(cells==cell).nonzero()[0][0]])
            rng = random.Random(50600+cell)
            for j in range(count+1):
                u = math.tau*idx/n + rng.uniform(-.56,.56)*span/r
                z = z0+(z1-z0)*row/rows + rng.uniform(-.23,.23)*span
                tick = round((t+rng.uniform(0.,.135))*48.)
                w = span if not j else span*(.12+.53*rng.random()**2.3)
                path,end = s._ice_motion(rng,stage,u,z,tick,w,clock,math.ceil(b.time_at(last+1)*48))
                if len(path)<4 or (end and end<b.time_at(first)):
                    continue
                shape = rng.choice(casts)
                i = int(shape.name.split('.P')[-1].split('.')[0])//6
                width = (.078,.29,.745)[i]
                depth = (.007,.011,.016)[i]
                scale = (w/width,min(.009,w*.065)/depth,w/width*rng.uniform(.53,1.1))
                ob = bpy.data.objects.new('S2_Spall_%04d_%02d'%(cell,j),shape)
                col.objects.link(ob)
                ob.rotation_mode='QUATERNION'
                ob['release_T']=tick/48.
                s._ice_keys(ob,path,end,first,last,b.RATE,b.time_at(first),scale)
        print('S2 spall',len(col.objects),'fragments')


def _peeling_rime():
    """Split the two thin collars into an anchored lip and a curling crust.
    Partition the original quads at a jagged fracture. Both parts retain
    the common keyed adhesion mask and the solidifier's ice cross section.
    """
    import bmesh
    import numpy as np
    for stage,n,rows,r,lo,hi in s.ICE_BELTS[1:]:
        ice = bpy.data.objects.get('SV.'+stage+'.Ice')
        if not ice or 'STACK_density' not in ice.data.attributes:
            continue
        crust = ice.copy()
        crust.data = ice.data.copy()
        crust.name = crust.data.name = 'STACK_'+stage+' lifting rime'
        b.collection('STACK').objects.link(crust)
        rng = np.random.default_rng(716+rows+int(lo))
        def patches(count):
            samples = rng.uniform(0.,1.,count)
            grid = np.arange(n)*count/n
            return np.interp(grid,np.arange(count+1),np.r_[samples,samples[0]])
        edge = (.04 + .15*patches(23) + .055*patches(81))*rows
        height = (.008 + .082*patches(39)**2)*(.6+.4*patches(86))
        opening = (.48+.52*patches(32))
        for ob,loose in ((ice,False),(crust,True)):
            mesh = bmesh.new()
            mesh.from_mesh(ob.data)
            cut = [p for p in mesh.faces if
                   (p.index//n >= edge[p.index%n]) != loose]
            bmesh.ops.delete(mesh,geom=cut,context='FACES')
            mesh.to_mesh(ob.data)
            mesh.free()
            ob.data.update()
        # The bottom lip remains bedded. The thinner the ice at a loose
        # edge, the further it lifts in the airstream before it breaks.
        basis = crust.shape_key_add(name='Bed')
        move = crust.shape_key_add(name='Wind under crust',from_mix=False)
        v = np.empty((len(basis.data),3),dtype='f')
        basis.data.foreach_get('co',v.ravel())
        i = np.round(np.arctan2(v[:,1],v[:,0])*n/math.tau).astype(int)%n
        u = np.clip(((v[:,2]-lo)/(hi-lo)-edge[i]/rows-.06)*1.32,0.,1.)
        mass = np.empty(len(v),dtype='f')
        crust.data.attributes['STACK_density'].data.foreach_get('value',mass)
        lift = height[i]*u**2 * (1.-.61*mass) * opening[i]
        v[:,:2] *= (1.+lift/r)[:,None]
        v[:,2] -= .22*lift
        move.data.foreach_set('co',v.ravel())
        for f,t in b.samples(10,10):
            move.value = .10 + .90*s._ease((t-(2.59 if stage=='SII' else 3.01))/2.84)
            move.keyframe_insert('value',frame=f)


def _breakaway():
    """Liquid carried with the cold breath. Keep the different charge
    histories, carrier positions, drag and wind from the DOUSE solution.
    Each parent packet fans into streaks of finer entrained droplets.
    """
    import numpy as np
    import region_douse_water as water
    col = bpy.data.collections.get('DOUSE')
    if not col:
        return
    for index,factor in ((4,1.27),(5,1.48),(7,2.04)):
        m = bpy.data.materials.get('DOUSE_S2_Breakaway%d.relief'%index)
        if not m:
            continue
        for node in m.node_tree.nodes:
            if node.type=='MAP_RANGE' and node.interpolation_type=='SMOOTHSTEP':
                for pin in (node.inputs[3],node.inputs[4]):
                    if not pin.is_linked:
                        pin.default_value *= factor
    mat = water.water('Cold spray',.10,.29,(.89,.957,1.),.18)
    nt = mat.node_tree
    # Air between the drops, especially at the edges of a fine spray.
    feather = nt.nodes.new('ShaderNodeLayerWeight')
    feather.inputs[0].default_value = .57
    fill = nt.nodes.new('ShaderNodeMapRange')
    fill.inputs[3].default_value = .245
    fill.inputs[4].default_value = .014
    nt.links.new(feather.outputs['Facing'],fill.inputs[0])
    mix = next(n for n in nt.nodes if n.type=='MIX_SHADER')
    nt.links.new(fill.outputs[0],mix.inputs[0])
    water.layout(nt)
    group = water._flight(col,mat,'Cold spray')
    for arm in range(4,9):
        src = bpy.data.objects.get('DOUSE_A%02d_CouplingMist'%arm)
        if not src:
            continue
        me = src.data
        rng = np.random.default_rng(6506+arm)
        n = len(me.vertices)
        x = np.empty((n,3),'f')
        me.vertices.foreach_get('co',x.ravel())
        def get(name,dim=1):
            a = np.empty((n,dim),'f')
            me.attributes[name].data.foreach_get('value' if dim==1 else 'vector',a.ravel())
            return a
        birth = get('released')
        vel = get('terminal',3)+get('excess',3)
        def spread(a):
            return np.repeat(a,14,axis=0)
        count = 14*n
        def draw(lo,hi):
            return rng.uniform(lo,hi,(count,1))
        tau = draw(.31,1.03)
        vt = np.tile(b.WIND,(count,1))
        vt[:,2] = -9.81*tau[:,0]
        velocity = spread(vel) + rng.normal((0,.53,.0),(.68,1.06,1.18),(count,3))
        radius = .011+.030*draw(0.,1.)**1.25
        length = draw(.04,.257)*(.77+.28*tau)
        stream = np.hstack((spread(x),spread(birth),draw(1.02,1.81),tau,vt,
                            velocity-vt,radius,length,draw(.024,.19)))
        ob = water._drops(col,arm,group,stream.astype('f'),'Blown condensate')
        ob.visible_diffuse = ob.visible_volume_scatter = False


def apply():
    sc = bpy.context.scene
    current = sc.frame_current
    _head(sc.camera)
    _steam()
    _daylight(sc)
    _steel_print()
    _veiling_glare(sc)
    _handles(sc)
    _hose_handles(sc)
    _grit_handles()
    _fractures()
    _peeling_rime()
    _breakaway()
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.028)
    sc.cycles.volume_step_rate = 1.36
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, shutter=.5)
    sc.frame_set(current)
