"""C / The height of the tower. S5, ESE tracker. All frames are local."""
import math
import bpy
from mathutils import Vector
import base
import shared
import craft
import filmlook


# A fixed pier. The long glass finishes coming in as the tail reaches
# the roof. Let the descent of the roof in frame pick up speed *after*
# the crossing. The operator finds the lower stage again on the way up.
# Tuples are frame, value, rate per frame, with eight frames of handles.
PIER = (2598.2, -692.68, 2.52)
HEIGHT = (
    (-12,111.25,.205), (1,115.25,.420), (14,121.44,.398),
    (27,125.45,.153), (36,127.65,.403), (41,129.11,.174),
    (53,132.04,.631), (61,139.76,1.294), (71,152.34,1.216),
    (84,170.10,1.38), (95,181.56,.882),
    (105,190.76,1.12), (116,205.55,1.467),
)
NORTH = (
    (-12,15.73,.082), (4,16.29,.002), (21,14.87,-.118),
    (36,12.82,-.094), (50,11.38,-.135), (58,9.89,-.265),
    (73,4.52,-.382), (86,.586,-.197), (94,.03,.074), (116,2.33,.059),
)
PULL = (
    (-12,511.,3.52), (1,578.,6.78), (22,741.,6.35),
    (35,795.,0.), (53,779.,-1.71), (66,766.,0.),
    (85,775.,.175), (105,767.,-.41), (117,764.,-.21),
)


def _aim(cam):
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.location = PIER
    cam.rotation_mode = 'XYZ'
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.shift_x = d.shift_y = 0.
    for f in range(-8,115):
        y,z,mm = (shared._interp(seq,f,True) for seq in (NORTH,HEIGHT,PULL))
        direct = Vector((0.,y,z)) - cam.location
        cam.rotation_euler = (math.pi/2 + math.atan2(direct.z, math.hypot(direct.x,direct.y)),
                              0., math.atan2(-direct.x,direct.y))
        cam.keyframe_insert('rotation_euler',frame=f)
        d.lens = mm
        d.keyframe_insert('lens',frame=f)
    for owner in (cam,d):
        for curve in craft.curves(owner):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    # Report the narrowest sharp zone. The keyed lens is evaluated again
    # at the original scene time at the end of apply().
    d.lens = max(mm for _,mm,_ in PULL)
    d.dof.focus_object = None
    d.dof.focus_distance = 2696.
    d.dof.aperture_blades = 9
    print('S5 long focus', filmlook.dof(cam,'medium',fstop=6.3))


def _meter(scene):
    # Retain porcelain in direct sun. Hold the narrow glare off the metal
    # rims and give the broad gold return a little more reach on the lattice.
    scene.view_settings.exposure -= .36
    for name, ev in (('BASE_LAMP_East',.32), ('FIRE_LAMP_Lips',-.54),
                     ('FIRE_LAMP_Column',-.21)):
        lamp = scene.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure += ev
    if scene.node_tree:
        for n in scene.node_tree.nodes:
            if n.name == 'LOOK.Veil':
                n.inputs['Strength'].default_value = .031
                n.inputs['Size'].default_value = .322
                n.inputs['Tint'].default_value = (1.,.686,.180,1.)
            elif n.type == 'GLARE' and n.label == 'FILM_lens_halation':
                n.inputs['Strength'].default_value = .084
                n.inputs['Size'].default_value = 1.
                n.inputs['Tint'].default_value = (1.,.70,.28,1.)
            elif n.label == 'Low altitude scattering':
                n.inputs[2].default_value = (.014,.026,.055,1.)
            elif n.label == 'FILM_lens_fall':
                n.inputs[1].default_value = -.256
            elif n.label == 'FILM_lens_grain':
                n.inputs[0].default_value = .65


def _jet():
    """Integrate the cooler soot at the mixing boundary once on the
    way out of the volume. A tangent ray sees more of that layer.
    Leave the bright centre, the burn front and all five VDB feeds."""
    import region_fire
    m = bpy.data.materials.get('FIRE_EMIT_Pad')
    if not m:
        return
    for mat in bpy.data.materials:
        if mat.name.startswith('FIRE_EMIT_Mantle'):
            mat.node_tree.nodes['Afterburn'].outputs[0].default_value = .34
            # Give the eye a dark edge precisely at the metal exit.
            # Leave the illuminated downstream breakup at full strength.
            field = region_fire.Field(mat)
            _,z = field.stack()
            e = next(n for n in field.tree.nodes if n.type=='EMISSION')
            level = e.inputs['Strength']
            field.wire(field.times(level.default_value,field.ramp(z,.025,2.15,.48,1.)),level)
        if mat.name.startswith('FIRE_EMIT_Lip') or mat == m:
            field = region_fire.Field(mat)
            inlet = field.tree.nodes['Thrust'].inputs[0]
            field.wire(field.times(inlet.links[0].from_socket, .61 if mat==m else .53),inlet)
    F = region_fire.Field(m)
    xy, aft = F.stack()
    # Impact parameter of the ray in the section normal to the column.
    # Evaluate an annular path with a soft outside edge. This additional
    # optical depth is applied only once, on the near crossing.
    geo = F.node('ShaderNodeNewGeometry')
    transverse = F.vec('MULTIPLY',geo.outputs['Incoming'],(1.,1.,0.))
    tangent = F.vec('CROSS_PRODUCT',xy,F.vec('NORMALIZE',transverse))
    radius = F.vec('LENGTH',tangent)
    phase = F.op('MULTIPLY_ADD',aft,.56,F.tree.nodes['Shear time'].outputs[0])
    cells = F.grain(F.vec('ADD',xy,F.xyz(0.,0.,phase)),.79,2.48)
    worn = F.ramp(cells,.285,.69,.21,1.)
    limb = F.ramp(radius,1.85,5.96)
    tau = F.times(worn,limb,F.ramp(radius,6.21,7.49,1.,0.),
                  F.ramp(aft,2.71,5.06),F.op('SUBTRACT',1.,geo.outputs['Backfacing']))
    transmission = F.mix((1.,1.,1.,1.),(.462,.175,.019,1.),tau)
    soot = F.node('ShaderNodeBsdfTransparent')
    soot.label = 'Transmission through entrained soot'
    F.wire(transmission,soot.inputs[0])
    out = next(n for n in F.tree.nodes if n.type=='OUTPUT_MATERIAL')
    F.wire(soot.outputs[0],out.inputs['Surface'])


def _veil(scene):
    """Long path through broken cloud. Pick up the finer wisps in the
    same photograph on a second angular scale. The wind is already
    applied to the incoming ray. Keep daylight and reflections intact."""
    nt = scene.world.node_tree
    cirrus = nt.nodes.get('LOOK_High cirrus')
    drift = nt.nodes.get('MOTION_Cloud parallax')
    if not cirrus or not drift:
        return
    source = next(n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT')
    new, link = nt.nodes.new, nt.links.new
    ray = drift.outputs[0]
    right = new('ShaderNodeVectorMath')
    right.operation = 'DOT_PRODUCT'
    right.inputs[1].default_value = (.25765,.96623,0.)
    link(ray,right.inputs[0])
    height = new('ShaderNodeSeparateXYZ')
    link(ray,height.inputs[0])
    uv = new('ShaderNodeCombineXYZ')
    for idx,feed,scale,offset in ((0,right.outputs['Value'],10700/4096,1384/4096),
                                  (1,height.outputs['Z'],8300/2048,1.-1235/2048)):
        coord = new('ShaderNodeMath')
        coord.operation = 'MULTIPLY_ADD'
        coord.inputs[1].default_value = scale
        coord.inputs[2].default_value = offset
        link(feed,coord.inputs[0])
        link(coord.outputs[0],uv.inputs[idx])
    detail = new('ShaderNodeTexImage')
    detail.image = source.image
    detail.interpolation = 'Cubic'
    detail.extension = 'EXTEND'
    link(uv.outputs[0],detail.inputs[0])
    depth = new('ShaderNodeMapRange')
    depth.interpolation_type='SMOOTHSTEP'
    link(detail.outputs[0],depth.inputs[0])
    for idx,value in enumerate((.76,1.19,.0,.285),1):
        depth.inputs[idx].default_value=value
    haze = new('ShaderNodeMixRGB')
    haze.name='S5_Near horizon veil'
    haze.inputs[2].default_value=(.452,.501,.551,1.)
    link(depth.outputs[0],haze.inputs[0])
    link(cirrus.inputs[1].links[0].from_socket,haze.inputs[1])
    link(haze.outputs[0],cirrus.inputs[1])
    nt.nodes['LOOK_Lagoon air'].inputs[2].default_value=(.266,.375,.513,1.)
    for fc in craft.curves(nt):
        if 'Northward drift' in fc.data_path:
            fc.extrapolation='LINEAR'


def _shield_panels():
    """Form each bay of the stack's spun heat shields between the
    existing retainers. A few mm of crown pick up the rising return.
    Leave the folded bottom lip, seam strips and their pins in place."""
    if not bpy.data.collections.get('STACK'):
        return
    import random
    import region_stack as skin
    rng=random.Random(50636)
    with base.active('STACK'):
        k=shared._Kit('STACK_Flight')
        gold=skin.metal(k,'Aft rolled nickel','837464',.368,.72,rolled=True)
        satin=skin.metal(k,'Aft drawn sheet','91877B',.387,.77,rolled=True)
        for name in skin.SECONDARY:
            root=base.fin(name)
            aft=next((o for o in root.children if o.name.startswith('SV.Engine cowl')
                      and len(o.data.vertices)==243 and abs(o.data.vertices[0].co.z-4.1)<.001),None)
            if not aft:
                continue
            # Replace the sloped course only, leaving no underlying skin.
            import bmesh
            bm=bmesh.new()
            bm.from_mesh(aft.data)
            bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z>5.5],context='VERTS')
            bm.to_mesh(aft.data)
            bm.free()
            batch=skin.Fittings(k,dict(shade=aft.material_slots[0].material,
                                       gold=gold,satin=satin),root,'Drawn shields '+name)
            for j in range(-6,7):
                a0=max(-6.,j-.5)*math.pi/12
                a1=min(6.,j+.5)*math.pi/12
                tone=rng.choice(('satin','gold','shade','shade'))
                crown=rng.uniform(.0004,.00285)
                for low,high in ((4.18,4.822),(4.822,5.52)):
                    height=high-low
                    nx=10
                    for row,u in enumerate((0.,.018,.065,.24,.54,.85,.952,.985,1.)):
                        z=low+u*height
                        for col in range(nx+1):
                            v=col/nx
                            angle=a0+v*(a1-a0)
                            relief=crown*16*u*(1-u)*v*(1-v)
                            if row in (1,7):relief-=.0008
                            r=skin._cowl_radius(z)+relief
                            q=len(batch.v)
                            batch.v.append((shared.SV_F1_RING+r*math.cos(angle),r*math.sin(angle),z))
                            if col and row:
                                batch.face((q-nx-2,q-nx-1,q,q-1),tone,True)
            batch.end()


def _spray(scene):
    # The upstream part of the column reaches the eighth truck just as
    # the header starts. Let the light come through the falling shower.
    if not bpy.data.collections.get('DOUSE'):
        return
    name = 'S5_LAMP_Header'
    d = bpy.data.lights.new(name,'SPOT')
    lamp = bpy.data.objects.new(name,d)
    scene.collection.objects.link(lamp)
    lamp.location = (-5.44,3.93,91.65)
    lamp.rotation_euler = (Vector((-4.85,15.,92.04))-lamp.location).to_track_quat('-Z','Y').to_euler()
    d.color = (1.,.692,.329)
    d.spot_size = math.radians(38.)
    d.spot_blend = .82
    d.shadow_soft_size = 1.54
    d.use_custom_distance = True
    d.cutoff_distance = 20.
    d.cycles.max_bounces = 1
    for f in range(-8,115):
        height = shared.rise(base.time_at(f))
        d.energy = 26800. * shared._ease((height-89.)/10.4)
        d.keyframe_insert('energy',frame=f)


def _shimmer(scene):
    """Long air path. Slight deflection of the rays before the print,
    on eddies sampled in a moving layer between the pier and the pad."""
    nt = scene.node_tree
    air = nt and next((n for n in nt.nodes if n.label=='Low altitude scattering'),None)
    if not air or not air.inputs[1].is_linked:
        return
    raw = air.inputs[1].links[0].from_socket
    field = bpy.data.textures.new('S5_Crosswind', 'CLOUDS')
    field.noise_basis = 'IMPROVED_PERLIN'
    field.noise_scale = .022
    field.noise_depth = 2
    field.cloud_type = 'COLOR'
    tx = filmlook._new(nt,'Texture','S5_Thermals',-920,-545)
    tx.texture = field
    for f in range(-8,115,2):
        y,z,focal = (shared._interp(sequence, f, True) for sequence in (NORTH,HEIGHT,PULL))
        t = base.time_at(f)-base.T0
        width = 18.*2696./focal
        tx.inputs['Scale'].default_value = (.01*width,.005625*width,1.)
        tx.inputs['Offset'].default_value = ((y*.966-t*3.19)*.01,(z-t*2.6)*.01,.043*t+.42)
        for i in ('Offset','Scale'):
            tx.inputs[i].keyframe_insert('default_value',frame=f)
    uv = filmlook._new(nt,'ImageCoordinates','S5_Ray',-1020,-935)
    nt.links.new(raw,uv.inputs[0])
    half = filmlook._mix(nt,'S5_Zero mean','SUBTRACT',tx.outputs['Color'],.5,x=-665,y=-555)
    disp = filmlook._new(nt,'Displace','S5_Refraction',-116,120)
    nt.links.new(raw,disp.inputs['Image'])
    nt.links.new(half,disp.inputs['Vector'])
    size=[]
    for i,name in enumerate(('Pixel','Normalized')):
        comp=filmlook._new(nt,'SeparateXYZ','S5_'+name,-833,-937-170*i)
        nt.links.new(uv.outputs[name],comp.inputs[0])
        size.append(comp.outputs[0])
    w = filmlook._math(nt,'S5_Width','DIVIDE',*size,x=-572,y=-994)
    for i,s in enumerate((3.95,5.18)):
        gain = filmlook._math(nt,'S5_Scale'+'XY'[i],'MULTIPLY',w,s/3840.,x=-325,y=-918-199*i)
        nt.links.new(gain,disp.inputs[i+2])
    edge=filmlook._new(nt,"AlphaOver","S5_Edge",80,80)
    nt.links.new(raw,edge.inputs[1])
    nt.links.new(disp.outputs[0],edge.inputs[2])
    nt.links.new(edge.outputs[0],air.inputs[1])


def _preroll_volume(ob):
    # The solver switches on each grid for one frame. Bring the first
    # grid on earlier, retaining its switch to the second grid.
    for fc in craft.curves(ob):
        if fc.data_path in ('hide_render','hide_viewport'):
            fc.keyframe_points[0].co.y = 0.
            fc.update()


def _air_handles(scene):
    # The first and last cached solver steps go with the exit plane
    # outside the cut. The flow within them continues to advect.
    for edge, far in ((1,-8), (105,114)):
        v = scene.objects.get('FIRE_S5_Column.VDB_%04d' % edge)
        if not v or v.type != 'VOLUME':
            continue
        if edge == 1:
            _preroll_volume(v)
        z = v.location.z
        h = shared.rise(base.time_at(edge))
        for f in range(min(far,edge), max(far,edge)+1):
            v.location.z = z + shared.rise(base.time_at(f)) - h
            v.keyframe_insert('location',index=2,frame=f)
        for fc in craft.curves(v):
            if fc.data_path == 'location':
                for k in fc.keyframe_points:
                    k.interpolation = 'LINEAR'
    for mat in bpy.data.materials:
        if mat.name.startswith('FIRE_') and mat.node_tree:
            for fc in craft.curves(mat.node_tree):
                if 'Shear time' in fc.data_path:
                    fc.extrapolation = 'LINEAR'
                    for k in fc.keyframe_points:
                        k.interpolation = 'LINEAR'


def _water_handle(scene):
    # Truck 7 parks just before the incoming handle. Its first cached
    # mist and ligament geometry have run farther down than at T+9.06.
    # Carry the leading edge back to its ballistic height at that time.
    header_z = base.QUENCH[7][0][2]
    stop = base.PARK_T[6]
    for name, edge in (('DOUSE_S5_Quench07.VDB_0001',1),
                       ('DOUSE_A07_FallingWater',0)):
        ob = scene.objects.get(name)
        if not ob:
            continue
        # The empty containing the mist is fixed in pad coordinates.
        if ob.type == 'VOLUME':
            _preroll_volume(ob)
        p, s = ob.location.z, ob.scale.z
        age = base.time_at(edge)-stop
        for f in range(-8,edge+1):
            t = max(0.,base.time_at(f)-stop)
            length = t*(10.+4.905*t)/(age*(10.+4.905*age))
            ob.location.z = header_z + length*(p-header_z)
            ob.scale.z = s*length
            ob.keyframe_insert('scale',index=2,frame=f)
            ob.keyframe_insert('location',index=2,frame=f)


def _handles(scene):
    # The stack already has the full preroll. Add the missing tail
    # through the next shutter. Keep the common rise and attitude.
    for f in range(108,115):
        shared.set_stack(base.STACK,base.time_at(f),f)
    wash = scene.objects.get('FIRE_Wash.Bounce')
    jet = scene.objects.get('FIRE_Heart.Pad')
    if jet:
        length = -min(v.co.z for v in jet.data.vertices)
    for f in (*range(-8,0),*range(107,115)):
        t = base.time_at(f)
        if wash and all(wash.get(k) for k in ('Lips','Column','Ridge','North','South','Impact')):
            shared.set_flame_light(wash,t,f)
        if jet and length>0.:
            jet.scale.z = (shared.rise(t)+jet.location.z-base.APRON_Z)/length
            jet.keyframe_insert('scale',index=2,frame=f)
    _air_handles(scene)
    _water_handle(scene)
    # Keep already airborne pieces in flight over the cut. Preserve
    # the original release, breakup and impact keys within the take.
    for piece in scene.objects:
        if not piece.name.startswith('LIFE_') or 'release_T' not in piece:
            continue
        # The fine chips flatten to pinpoints at this distance. Give the
        # smaller castings a broader torn face, with the same thickness,
        # spin, release and centre of mass. Keep metre plates close to size.
        if piece.name.startswith('LIFE_Rime.Chip'):
            size=int(piece.data.name.split('.P')[-1].split('.')[0])//6
            wide=(1.82,1.56,1.12)[size]
            piece.delta_scale=(wide,wide,1.)
        for fc in craft.curves(piece):
            pts = fc.keyframe_points
            if fc.data_path == 'scale' and len(pts)>=4:
                if abs(pts[0].co.x-.02)<.001 and pts[1].co.y>0.:
                    birth = base.frame_at(piece['release_T'])
                    pts[0].co.x = min(birth, .02)
                    pts[1].co.x = min(birth+base.SLOW, .49)
                if abs(pts[-1].co.x-105.98)<.001 and pts[-2].co.y>0.:
                    pts[-1].co.x = 115.
                    pts[-2].co.x = 114.
                fc.update()
            elif fc.data_path in ('location','rotation_quaternion'):
                fc.extrapolation = 'LINEAR'


def apply():
    scene = bpy.context.scene
    frame = scene.frame_current
    _aim(scene.camera)
    _meter(scene)
    _jet()
    _veil(scene)
    _shield_panels()
    _shimmer(scene)
    _spray(scene)
    _handles(scene)
    filmlook.motion_blur(scene,shutter=.5)
    budget = scene.cycles.samples
    filmlook.quality(scene,'medium',threshold=scene.cycles.adaptive_threshold)
    scene.cycles.volume_step_rate = 1.55
    scene.cycles.samples = budget
    scene.frame_set(frame)
