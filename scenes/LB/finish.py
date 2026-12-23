"""Physical clearances at the ML-1 / vehicle interfaces. Applied once at build."""
import bpy


def _present(name):
    # In --only builds the base also provides meshes for omitted packages.
    package = name.partition('_')[0]
    if bpy.data.collections.get('PROXY_' + package) is None:
        obj = bpy.data.objects.get(name)
        collection = bpy.data.collections.get(package)
        if obj and collection and name in collection.objects:
            return obj


def _shoe_clearance():
    pin = _present('HOLD_Split pin.002')
    flange = _present('MASTS_Mounting flange')
    if pin and flange and pin.parent:
        # Clock the entire cotter, including its two drilled ends. The last
        # few mm of the splayed tail otherwise go through the folded return.
        cotter = pin.parent
        if (cotter.name.startswith('HOLD_Cotter direction') and cotter.parent
                and cotter.parent.name.startswith('HOLD_Shoe stud seat')
                and abs(cotter.rotation_euler.z - .82) < .001):
            cotter.rotation_euler.z = 1.22

    heel = _present('MASTS_Heel.002')
    if (heel and heel.type == 'MESH' and heel.parent and heel.parent.name.endswith('Shoe3')
            and _present('STACK_SV.Tail interface.001') and _present('STACK_SV.Tail interface.002')
            and abs(heel.dimensions.y - .712) < .001 and len(heel.data.vertices) == 8):
        # The two west receiver backs straddle this flange. Take 22 mm
        # from either end, leaving the full 641 mm shoe and both pins seated.
        heel.scale.y *= .668 / .712


def _relieve_base(plate):
    """Mill the underside of the inboard corner over the 89.5 mm raised lip.
    Leave the loading face and all bolts in place. The original bevel runs
    around the step too. Work on a private mesh as the three plates share one.
    """
    if not plate or plate.type != 'MESH' or plate.data.shape_keys:
        return
    src = plate.data
    if len(src.vertices) != 8 or len(src.polygons) != 6:
        return
    vertices = [v.co.copy() for v in src.vertices]
    # Require the original shared plate blank in its original local axes.
    for i, v in enumerate(vertices):
        expect = (.755 if i%4 in (1,2) else -.755, .635 if i%4>=2 else -.635,
                  .119 if i>=4 else -.119)
        if any(abs(a-b) > 1.e-4 for a,b in zip(v,expect)):
            return
    p = [plate.matrix_world @ v for v in vertices[:4]]
    if any(abs(v.z - 2.8) > .001 for v in p):
        return
    # Outside edge of the trim is at |X| = 7.000.
    d = [abs(v.x)-7.012 for v in p]
    if sum(x < -.05 for x in d) != 1 or min(map(abs,d)) < .025:
        return
    faces = [(4,5,6,7)]
    bottom = [[],[]]
    seam = []
    for i in range(4):
        j = (i+1)%4
        inside = int(d[i]<0)
        bottom[inside].append(i)
        edge = [i]
        if d[i]*d[j] < 0:
            cut = vertices[i].lerp(vertices[j], d[i]/(d[i]-d[j]))
            n = len(vertices)
            vertices.extend([cut,cut.copy()])
            for k in (0,1):
                bottom[k].append(n+k)
            edge.extend((n+inside,n+1-inside))
            seam.extend((n+inside,n+1-inside))
        faces.append((*edge,j,j+4,i+4))
    for i in bottom[1]:
        vertices[i].z += .098
    faces.extend([bottom[0][::-1],bottom[1][::-1],seam[::-1]])
    mesh = src.copy()
    mesh.clear_geometry()
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    plate.data = mesh


def _flow_sampling():
    # Keep the complete baked fields. Only change the integration spacing on
    # the tested caches, and defer to any explicit setting from later passes.
    setups = (
        ('JETS_S2.VDB_', 'ce75902d37e1e30ac07f', .193),
        ('CHANNEL_S2_deflector.VDB_', '1b2e0e16aa63ebbe51ce', .18),
        ('JETS_S5.VDB_', 'd657623b4f937c70f1cb', .235),
    )
    for prefix, key, metres in setups:
        group = bpy.data.collections.get(prefix.partition('_')[0])
        if not group:
            continue
        for ob in group.objects:
            if ob.type != 'VOLUME' or not ob.name.startswith(prefix):
                continue
            data = ob.data
            if data.get('gas_key') == key and data.render.step_size == 0:
                data.render.step_size = metres


def finish():
    _flow_sampling()
    bpy.context.view_layer.update()
    _shoe_clearance()
    rim = _present('DECK_Shell.Throat')
    if rim and rim.type == 'MESH' and abs(rim.dimensions.z - .101) < .001:
        for suffix in ('', '.001', '.002'):
            _relieve_base(_present('MASTS_Base' + suffix))
