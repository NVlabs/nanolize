"""Tranquility Base. One fixed view west for J648–863 and the handles."""
from math import cos, radians, sin, tau
from random import Random

import bpy
import base
import filmlook


def _mount(cam):
    # The optical axis lies on the horizon. Raise the gate for Earth
    # instead of pitching the camera and keystoning the legs.
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    cam.location = (6.03, -8.40, 1.75)
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = base.direction(272., 0.).to_track_quat('-Z', 'Y')
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.0
    data.shift_x, data.shift_y = .169, .208
    data.clip_end = 1.e9

    # A single spherical wide lens, directly sampled by Cycles at any crop.
    # Its radial projection keeps the home planet nearly round even at 59°
    # and controls the stretch of the right foot. Fit -1.6 atan(r / (1.6 f))
    # in radians, for r in mm out to 2.72 focal lengths. The central slope
    # fixes the focal length. The field limit is outside the shifted gate.
    data.type = 'PANO'
    data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
    data.fisheye_lens = data.lens = 10.28
    data.fisheye_fov = radians(210.)
    scale = 10.3 / data.lens
    data.fisheye_polynomial_k0 = 0.
    data.fisheye_polynomial_k1 = -1. / data.lens
    data.fisheye_polynomial_k2 = 3.30334624e-4 * scale**2
    data.fisheye_polynomial_k3 = 8.44937462e-5 * scale**3
    data.fisheye_polynomial_k4 = -1.73347876e-6 * scale**4
    data.dof.focus_object = None
    data.dof.focus_distance = 8.5
    data.dof.aperture_blades = 9
    filmlook.dof(cam, 'wide', fstop=8.)


def _splinters(scene):
    """Half-buried chips at the foot of a foreground rock, below the line."""
    ground = scene.objects.get(base.GROUND)
    field = scene.objects.get(base.FIELD_ROCKS)
    if not ground or not field or not field.data.materials:
        return
    # Both meshes share the local coordinates of the site. Seat the small
    # chips on the evaluated ground and leave existing blocks clear.
    random = Random(1176142)
    between = random.uniform
    verts, faces, occupied = [], [], []

    def chip(x, y, width):
        if any((x-u)**2 + (y-v)**2 < (.41*(width+d))**2 for u, v, d in occupied):
            return
        down = (0., 0., -1.)
        ok, p, _, _ = ground.ray_cast((x, y, 2.), down, distance=4.)
        if not ok:
            return
        hit, q, _, _ = field.ray_cast((x, y, 2.), down, distance=4.)
        if hit and q.z > p.z + width*.05:
            return
        occupied.append((x, y, width))
        phase = between(0., tau)
        c, s = cos(phase), sin(phase)
        count = random.randrange(5, 9)
        aspect = between(.38, .91)
        height = width * between(.125, .42)
        tilt, split = between(-.52, .59), between(-.25, .29)
        shoulder = between(.37, .88)
        start = len(verts)
        for i in range(count):
            angle = (i + between(-.26, .26))*tau/count
            radius = between(.74, 1.12)
            u, v = radius*cos(angle), aspect*radius*sin(angle)
            # A worn lower edge and one broad fracture plane.
            rings = ((.786, -.27*width),
                     (1., height*between(.10, .45)),
                     (shoulder*between(.84, 1.12),
                      height*(1. + tilt*u + split*v + between(-.16, .13))))
            for factor, dz in rings:
                length = .5 * width * factor
                verts.append((x+length*(u*c-v*s), y+length*(v*c+u*s), p.z+dz))
        for j in range(count):
            a, b = start+3*j, start+3*((j+1) % count)
            for k in (0, 1):
                faces.extend(((a+k, b+k, b+k+1), (a+k, b+k+1, a+k+1)))
        faces.append(tuple(start+3*i+2 for i in range(count)))
        faces.append(tuple(start+3*i for i in reversed(range(count))))

    for xyz in ((3.349, -9.704, .072), (3.335, -9.617, .032), (3.38, -9.81, .037),
                (3.312, -10.028, .044), (3.39, -9.724, .027), (3.396, -9.932, .041),
                (3.18, -9.575, .031), (3.11, -9.52, .021), (3.205, -10.066, .048),
                (3.155, -10.084, .034), (3.02, -10.226, .017), (2.9, -10.442, .036)):
        chip(*xyz)
    for cx, cy, count, sx, sy in ((3.364, -9.68, 81, .056, .076),
                                  (3.34, -10.07, 53, .061, .049),
                                  (3.4, -9.84, 55, .05, .052),
                                  (3.039, -9.49, 38, .088, .077),
                                  (2.85, -10.45, 43, .135, .089),
                                  (3.17, -9.94, 56, .17, .56)):
        for _ in range(count):
            x, y = random.gauss(cx, sx), random.gauss(cy, sy)
            width = .003 + .019 * random.random()**3.5
            if 2.75 < x < 3.56 and -10.8 < y < -9.1:
                chip(x, y, width)
    if verts:
        mesh = bpy.data.meshes.new('S6_Splinters')
        mesh.from_pydata(verts, [], faces)
        mesh.materials.append(field.data.materials[0])
        mesh.update()
        scene.collection.objects.link(bpy.data.objects.new('S6_Splinters', mesh))



def _outcrop(scene):
    """Continue RANGE's southern bank into the near corner of this gate.

    Use the same exposed fraction, fracture planes and per-point powder
    as the slabs farther up the bank. Keep the trough between them clear.
    """
    import region_range as field
    import bmesh
    from math import hypot
    from mathutils.noise import noise

    slabs = scene.objects.get('RANGE_Banks • slabs in fines')
    grit = scene.objects.get('RANGE_Broken edges • South')
    stones = scene.objects.get(base.FIELD_ROCKS)
    if not (slabs and grit and stones):
        return
    rng = Random(729131)
    chips, fines, cache = field._Deposit(), field._Deposit(), {}
    # Same batch, including the fracture rind used by the basalt material.
    def extend(obj, deposit, smooth):
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        rind = bm.verts.layers.float['RANGE_Rind']
        vs = []
        for co, amount in zip(deposit.points, deposit.rind):
            v = bm.verts.new(co)
            v[rind] = amount
            vs.append(v)
        for tri in deposit.faces:
            f = bm.faces.new([vs[j] for j in tri])
            f.smooth = smooth
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    sites = ((3.645,-11.12,.277,82,4), (3.77,-10.895,.125,42,11),
             (3.42,-11.35,.091,106,1), (3.47,-10.62,.097,36,7),
             (3.65,-10.38,.071,71,3), (3.09,-11.21,.048,-21,4),
             (2.84,-8.54,.186,146,6), (2.88,-8.72,.083,106,4),
             (2.92,-8.39,.051,52,8), (3.22,-8.85,.104,145,3),
             (2.80,-7.28,.124,172,2), (2.74,-7.15,.079,133,15),
             (-1.17,-13.85,.215,66,4), (-1.23,-14.07,.111,113,6))
    def clear(x,y,w):
        hit,p,_,_ = stones.ray_cast((x,y,2.), (0.,0.,-1.), distance=4.)
        return not hit or p.z < base.height(x,y)+.01*w
    placed = []
    for x,y,w,a,k in sites:
        if not clear(x,y,w):
            continue
        first = len(chips.points)
        field._block(chips,x,y,w,a,19 if w>.14 else 10,rng,cache,k)
        # Erode the exposed edges at pebble scale. Vary fractures and
        # thickness from slab to slab and leave the buried face intact.
        h = base.height(x,y)
        for i in range(first,len(chips.points)):
            u,v,z = chips.points[i]
            q = noise((u*36,v*36,z*36))
            lift = min(1., max(0., (z-h)/(.08*w)+.15))
            chips.points[i][2] += lift*(min(.009,w*.052)*q + .027*w)
            chips.rind[i] *= .87+.18*q
        placed.append((x,y,w))
    seeds = list(placed)
    for x,y,w in seeds:
        for _ in range(round(370*w)):
            u,v = rng.gauss(x,.92*w),rng.gauss(y,1.48*w)
            d = .006+rng.random()**2*.036
            if hypot(u,v)<7.4 or not clear(u,v,d):
                continue
            if any(hypot(u-xx,v-yy)<.46*(d+dd) for xx,yy,dd in placed):
                continue
            field._grain(fines,u,v,d,rng)
            placed.append((u,v,d))
    extend(slabs,chips,True)
    extend(grit,fines,False)


def _displaced_soil(scene):
    """At rest, fill the outermost curl of the two loaded banks.

    Leave the original dents, under-surface and the soles themselves
    precisely on the PRESS contact solution. Read the settled shape,
    including the tilted bed. The southward shear breaks up into tongues
    of different length outside the rolled edge of the dish.
    """
    from math import atan2
    from mathutils.noise import noise
    rng=Random(20769)
    for side in ('Left','Aft'):
        rim=scene.objects.get('SITE_Core.'+side+' soil')
        if not (rim and rim.data.shape_keys):
            continue
        cx,cy,_=base.PAD_CENTRES[side]
        final=rim.data.shape_keys.key_blocks[1]
        for i,item in enumerate(final.data):
            # Original radial sections run from the underside to undisturbed
            # soil. Pin both ends and the underside, curl the crest outward.
            idx=i%10
            if idx<3 or idx==9:
                continue
            x,y,z=item.co
            u,v=x-cx,y-cy
            a=atan2(v,u)
            along=max(0.,.52*cos(a)-.854*sin(a))
            lump=noise((17*x,17*y,32*z))
            fine=noise((57*x,57*y,53*z))
            roll=(.18+.82*along**.74)
            torn=min(1.5,max(.04,1.+.43*lump+.22*fine+.19*sin(23*a+cy)+.17*sin(39*a)))
            lip=(0.,0.,0.,.13,.59,1.,.95,.55,.18,0.)[idx]
            bias=.018 if side=="Aft" else .021
            dz=roll*lip*(bias*torn + rng.uniform(-.003,.003))
            shift=roll*lip*(.011+.008*lump)
            item.co=(x+shift*cos(a),y+shift*sin(a),z+dz)
        rim.data.update()
    bpy.context.view_layer.update()
    # Less weathered, darker undersoil shows on steep broken walls.
    crushed=bpy.data.materials.get('PRESS_Folded silt')
    if crushed and crushed.node_tree:
        tree=crushed.node_tree
        socket=tree.nodes['Principled BSDF'].inputs['Base Color']
        if socket.is_linked:
            scale=tree.nodes.new('ShaderNodeVectorMath')
            scale.operation='SCALE'
            scale.inputs['Scale'].default_value=.76
            tree.links.new(socket.links[0].from_socket,scale.inputs[0])
            tree.links.new(scale.outputs[0],socket)
    # Small banks of broken crust on the sunward shoulder, thinning quickly
    # into individual clods. Each chip straddles the actual raised surface.
    from region_range import _Deposit, _grain
    bed=scene.objects.get(base.GROUND)
    mat=bpy.data.materials.get('PRESS_Agglutinates')
    if not (bed and mat):
        return
    pile=_Deposit()
    for side in ('Left','Aft'):
        rim=scene.objects.get('SITE_Core.'+side+' soil')
        if not rim:
            continue
        cx,cy,_=base.PAD_CENTRES[side]
        for _ in range(37 if side=="Left" else 45):
            direction=rng.gauss(-1.,.93)
            count=rng.randint(2,10)
            for j in range(count):
                a=rng.gauss(direction,.062)
                r=rng.gauss(.484,.024) if j else rng.uniform(.504,.62)
                x,y=cx+r*cos(a),cy+r*sin(a)
                d=.005+.036*rng.random()**2.35
                hit,p,_,_=rim.ray_cast((x,y,1.),(0.,0.,-1.),distance=3.)
                start=len(pile.points)
                _grain(pile,x,y,d,rng)
                if hit:
                    delta=max(0.,p.z-base.height(x,y))
                    for k in range(start,len(pile.points)):
                        X,Y,Z=pile.points[k]
                        pile.points[k]=(X,Y,Z+delta)
    if pile.points:
        me=bpy.data.meshes.new('S6_Crushed bank')
        me.from_pydata(pile.points,[],pile.faces)
        me.materials.append(mat)
        me.update()
        scene.collection.objects.link(bpy.data.objects.new('S6_Crushed bank',me))


def _grains():
    # Restore breakup lost to the low angle of view and pixel filtering.
    # Use the existing packed field and its local falloff, no extra lookup.
    for name in ('SITE_Core.Fines','RANGE_Quiet fines','RANGE_Shallow phase','PRESS_Fresh section'):
        m=bpy.data.materials.get(name)
        if not m:
            continue
        for n in m.node_tree.nodes:
            if n.label=='SF1  Local material':
                n.inputs[1].default_value=8.4
                n.inputs[2].default_value=15.7
            if n.label=='SF1  Differences in packing':
                n.inputs[1].default_value=1.75
                n.inputs[2].default_value=-.875
            if n.label=='SF1  Broken fines':
                n.inputs['Distance'].default_value=.0082



def _near_rocks(scene):
    """Fracture the big sunward shoulder and small stones right at the lens.
    Work on single connected islands. The distant field and the two named
    halves at the end of the shadow are separate from these stones.
    """
    import bmesh
    import numpy as np
    from mathutils.noise import noise
    from math import exp
    ob=scene.objects.get(base.FIELD_ROCKS)
    if not ob:
        return
    mesh=ob.data
    xyz=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',xyz.ravel())
    x,y=xyz[:,:2].T
    ids=np.flatnonzero((x>2.25)&(x<4.13)&(y>-12.45)&(y<-7.14))
    if not len(ids):
        return
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    groups,seen=[],set()
    for i in ids:
        if i in seen:
            continue
        root=bm.verts[i]
        island=set()
        queue=[root]
        while queue:
            v=queue.pop()
            if v.index in island:
                continue
            island.add(v.index)
            queue.extend(e.other_vert(v) for e in v.link_edges)
        seen.update(island)
        group=xyz[sorted(island)]
        extent=np.ptp(group,axis=0).max()
        if extent>.064:
            groups.append((sorted(island),float(extent)))
    # Batch by resolution. The parent field contains half a million
    # vertices. Avoid retessellating or recomputing it for every chip.
    for cuts in (3,6):
        bm.verts.ensure_lookup_table()
        group=[bm.verts[j] for ids,size in groups if (size>.32)==(cuts==6) for j in ids]
        if not group:
            continue
        fs=sorted({f for v in group for f in v.link_faces if len(f.verts)>3},key=lambda f:f.index)
        if fs:
            bmesh.ops.triangulate(bm,faces=fs)
        bm.edges.index_update()
        edges=sorted({e for v in group for e in v.link_edges},key=lambda e:e.index)
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=cuts,use_grid_fill=True)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    for indices,size in groups:
        root=bm.verts[indices[0]]
        points={root}
        queue=[root]
        while queue:
            v=queue.pop()
            for e in v.link_edges:
                u=e.other_vert(v)
                if u not in points:
                    points.add(u)
                    queue.append(u)
        pts=sorted(points,key=lambda v:v.index)
        bmesh.ops.smooth_vert(bm,verts=pts,factor=.64,use_axis_x=True,use_axis_y=True,use_axis_z=True)
        for v in pts:
            for face in v.link_faces:
                face.normal_update()
            v.normal_update()
        for v in pts:
            p=v.co
            coarse=noise(p*18.3)
            fine=noise(p*52.7)
            relief=min(.008,.041*size)*(1.31*coarse+.65*fine)
            if size>.32:
                # Oblique spall on the lit face, an eroded edge, then
                # a much quieter older plane above it.
                plane=p.z-.319+.39*(p.x-3.19)-.26*(p.y+9.82)
                p.z-=.68*max(plane,0.)
                split=p.x-3.222+.53*(p.y+9.83)+.19*(p.z-.27)+.009*coarse
                relief-=.011*exp(-(split/.013)**2)*min(1.,max(0.,(p.z-.17)/.092))
            v.co+=v.normal*relief
        for v in pts:
            for f in v.link_faces:
                f.smooth=True
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _sheet_metal(scene):
    """Low amplitude oil canning of thin side panels between their edges."""
    from mathutils.noise import noise
    import bmesh
    for obj in scene.objects:
        if obj.hide_render or obj.type!='MESH':
            continue
        if obj.name.startswith(('LM_Core.Side cover','LM_Core.Aft panel','LM_Core.Tank shroud')):
            if len(obj.data.vertices)<300:
                continue
            bm=bmesh.new()
            bm.from_mesh(obj.data)
            bm.normal_update()
            for v in bm.verts:
                if v.is_boundary or not v.is_manifold:
                    continue
                p=v.co
                a=18.*p.x+14.*p.y-19.*p.z
                b=11.*p.z-6.*p.y+4.*p.x
                # Let a narrow bright line travel partway along a diagonal.
                rise=.0031*noise(p*5.4)+.0015*(abs(sin(a+.54*sin(b)))-.64)*sin(b)
                v.co+=v.normal*rise
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()
        elif obj.name.startswith(('GEAR_LM.Left.','GEAR_LM.Aft.')) and any(
                k in obj.name for k in ('Cheeks and gudgeons','Cylinder and gland',
                                        'Knee toggle','Socket retainers','Hinge cuffs')):
            bevel=obj.modifiers.new('S6_Turned edge','BEVEL')
            bevel.width=.002
            bevel.segments=2
            bevel.limit_method='ANGLE'
            bevel.angle_limit=radians(46)
            bevel.harden_normals=True
    # Open up the roughness range of stretched film. Take some of the
    # intensity out of the nickel stripes on the near leg.
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        if mat.name.startswith(('GEAR_nickel','GEAR_5mil','GEAR_thin','GEAR_2mil')):
            for n in mat.node_tree.nodes:
                if n.label=='SF1  Tension':
                    n.inputs[1].default_value+=.038
                    n.inputs[2].default_value+=.036 if 'nickel' in mat.name else .011
        if mat.name.startswith(('ASCENT_Shoulder.','ASCENT_Metal.Anodized','ASCENT_Shrouds.Shoulder')):
            for n in mat.node_tree.nodes:
                if n.type=='MAP_RANGE' and not n.label:
                    n.inputs['To Min'].default_value-=.049
                    n.inputs['To Max'].default_value+=.049


def _emulsion(scene):
    # The common finish already seeds fine grain per frame. Retain its
    # size, chroma and neutral midpoint. Nothing in the view itself moves.
    if not scene.use_nodes:
        return
    n=scene.node_tree.nodes
    gain=n.get('FILM_lens_noise_gain')
    bias=n.get('FILM_lens_noise_one')
    if gain and bias:
        x=gain.inputs[2].default_value[0]*(.026/.016)
        gain.inputs[2].default_value=(x,x,x,1.)
        bias.inputs[2].default_value=(1.-.5*x,)*3+(1.,)


def apply():
    scene = bpy.context.scene
    _mount(scene.camera)
    _splinters(scene)
    _outcrop(scene)
    _displaced_soil(scene)
    _grains()
    _near_rocks(scene)
    _sheet_metal(scene)
    _emulsion(scene)
    # Keep the one Sun, ground bounce and common print.
    scene.view_settings.exposure = 2.16
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.031)
    scene.cycles.samples = cap
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.filter_width = 1.63
    scene.render.use_motion_blur = False
    bpy.context.view_layer.update()
