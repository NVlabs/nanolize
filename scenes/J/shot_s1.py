"""J1–211. A shadow overtakes a stone.

Keep the 55 degree field and local right-eye transform supplied by base.
The two travelling layers catch different parts of the same shadow.
"""
from math import radians

import bpy
from mathutils import Euler, Matrix, Vector

import base
import filmlook


def _handles(cam):
    """Keep the measured splice velocity and attitude for the head handle."""
    lm = base.ob(base.FLIGHT)
    attitude = Euler(base.HANDOFF_ROT).to_matrix().to_4x4()
    step = Vector(base.HANDOFF_V) / base.FPS
    mount = base.lm_matrix('S1', 1).inverted() @ base.camera_matrix('S1', 1)
    for frame in (*range(-8, 1), *range(212, 221)):
        if frame <= 0:
            lm.location = Vector(base.HANDOFF_POS) + (frame - 1) * step
            lm.rotation_euler = base.HANDOFF_ROT
            lm.keyframe_insert('location', frame=frame)
            lm.keyframe_insert('rotation_euler', frame=frame)
            m = Matrix.Translation(lm.location) @ attitude @ mount
        else:
            m = base.camera_matrix('S1', frame)
        cam.location = m.translation
        cam.rotation_quaternion = m.to_quaternion()
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_quaternion', frame=frame)
    for ob in (lm, cam):
        for curve in ob.animation_data.action.fcurves:
            if curve.data_path in ('location', 'rotation_euler', 'rotation_quaternion'):
                for key in curve.keyframe_points:
                    if key.co.x <= 0 or (ob == cam and key.co.x > 211):
                        key.interpolation = 'LINEAR'

    # The source of the sheets moves at the heel of the lander. Travel
    # already extrapolates in both directions. Extend the moving origin too.
    source = base.ob(base.DUST)
    for curve in source.animation_data.action.fcurves:
        if curve.data_path != 'location' or curve.range()[0] < 1:
            continue
        v = (step.x, step.y, .00035)[curve.array_index]
        key = curve.keyframe_points.insert(-8, curve.evaluate(1) - 9*v)
        key.interpolation = 'LINEAR'
        curve.update()


def _panel_return(scene):
    """A narrow bounce off the top lip of the panel under the window.
    Allow a cool reflection on the rubbed underside of the crash bar.
    """
    if not scene.objects.get('CAB_Core.LMP.Grip'):
        return
    name = 'S1_LAMP_Panel return'
    light = bpy.data.lights.new(name, 'AREA')
    light.shape = 'RECTANGLE'
    light.size, light.size_y = .24, .055
    light.energy = .0059
    light.color = (.49, .73, 1.)
    light.use_temperature = True
    light.temperature = 5060
    light.spread = radians(113)
    light.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name, light)
    scene.collection.objects.link(ob)
    ob.parent = base.ob(base.CABIN)
    ob.location = (-.705, -1.630, 4.947)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (Vector((-.717, -1.718, 5.142))-ob.location).to_track_quat('-Z', 'Y')


def _ground_return():
    # This view is more than twelve metres above the resolved contact
    # texture in optical range. Keep the broad relief and the photographed
    # small clods. The contact layers below a pixel are only used in the close views.
    soil = base.ob(base.GROUND)
    for m in soil.data.materials:
        if m.name not in ('SITE_Core.Fines','RANGE_Shallow phase', 'RANGE_Quiet fines'):
            continue
        nt = m.node_tree
        ns = nt.nodes
        p = ns.get('Principled BSDF')
        # Retain the photographed relief. Submillimetre dust and the
        # macro pebble mask contribute only at the surface camera.
        grains = next(n for n in ns if n.type=='VECT_MATH' and n.operation=='SCALE'
                      and n.location.x==21)
        nt.links.new(grains.outputs[0],p.inputs['Base Color'])
        clod = next(n for n in ns if n.type=='BUMP' and n.location.x==-247)
        nt.links.new(clod.outputs['Normal'], p.inputs['Normal'])
        p.inputs['Specular IOR Level'].default_value = .08
    # Recover a little light from the broad splintered faces. Preserve
    # the dark cleavage, carried attributes and the buried toe.
    mat = base.ob(base.ROCK).active_material
    tree = mat.node_tree
    color = tree.nodes['Principled BSDF'].inputs['Base Color']
    val = tree.nodes.new('ShaderNodeVectorMath')
    val.operation = 'SCALE'
    val.inputs['Scale'].default_value = 1.43
    tree.links.new(color.links[0].from_socket, val.inputs[0])
    tree.links.new(val.outputs[0], color)


def _launch_map():
    """A time history of releases across the two eroding arcs. U is the
    launch bearing and V the time in 58 m/s equivalent metres. Long pulses
    deplete into short clusters with independent gaps along their edges.
    All coordinates are at the source, independent of camera or screen.
    """
    import numpy as np
    w,h = 2048,1024
    rng = np.random.default_rng(27131)
    field = np.ones((h,w,4),np.float32)
    x = np.linspace(-.8,.8,w,dtype='f')[None,:]
    t = np.linspace(-125,640,h,dtype='f')[:,None]
    def noise(nx,ny):
        a,b = np.arange(w)*nx/w,np.arange(h)*ny/h
        i,j = np.floor(a).astype(int),np.floor(b).astype(int)
        u,v = a-i,b-j
        u,v = (q*q*(3-2*q) for q in (u,v))
        n = rng.standard_normal((ny+1,nx+1))
        m = n[:,i]*(1-u)+n[:,i+1]*u
        return (m[j]*(1-v[:,None])+m[j+1]*v[:,None]).astype('f')
    for layer in range(2):
        large = noise(12,21)
        pulses = noise(25,53)
        fine = noise(97,121)
        ribbons = noise(204,135)
        jets = noise(594,296)
        release = .57 + .31*large + .24*pulses + .155*fine
        for theta,born,spread,length,k in (
                (-.21,63,.1,25,.5),(.28,140,.047,26,.44),
                (-.28,206,.051,42,.31),(.147,229,.070,24,.62),
                (.35,262,.12,10,-.66),(-.14,312,.074,33,.57),
                (.27,390,.08,29,.55),(-.32,452,.135,34,.62),
                (.17,487,.096,29,.68)):
            a = (x-theta-.045*layer+.00068*(t-born))/spread
            release += k*np.exp(-a*a-((t-born+layer*8)/length)**2)
        fine = (.12*ribbons+.07*jets+.043*noise(920,268))
        field[:,:,layer] = np.clip((release+fine)*.73,0,1)
    field[:,:,2] = np.clip(.52+.16*noise(47,67)+.1*noise(185,116),0.,1.)
    im = bpy.data.images.new('LIFE_S1 Radial releases',w,h,alpha=False,is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(field.ravel())
    im.pack()
    return im


def _fans():
    """Merge gradually from the I/J release into separate sprays, using
    the original sheet heights, ballistic speeds and the same moving source.
    Omit empty sectors outright. The gap between the westward fans travels
    across the split stone as the exhaust turns out of the drift.
    """
    import bmesh
    from math import hypot
    source = base.ob(base.DUST)
    orig = source.active_material
    tree = orig.node_tree
    nodes = tree.nodes
    mix = nodes['FLOW_Core.MixShader']
    # Hand off while the coarse, lower group is still barely visible.
    a = nodes.new('ShaderNodeMath')
    a.operation = 'MULTIPLY'
    tree.links.new(mix.inputs[0].links[0].from_socket,a.inputs[0])
    tree.links.new(a.outputs[0],mix.inputs[0])
    for j,v in ((1,1.),(18,.51),(38,0.)):
        a.inputs[1].default_value = v
        a.inputs[1].keyframe_insert('default_value',frame=j)
    source.hide_render = False
    source.keyframe_insert('hide_render',frame=37)
    source.hide_render = True
    source.keyframe_insert('hide_render',frame=38)

    # Trim the shared two ballistic surfaces to the live angular intervals.
    # The coarser fraction runs out sooner. Feather all the outsides.
    mesh = source.data.copy()
    mesh.name = 'LIFE_Westward surges'
    bm = bmesh.new()
    bm.from_mesh(mesh)
    skim = bm.verts.layers.float['FLOW_Core.Skim']
    opacity = bm.verts.layers.float.new('LIFE_Plume spread')
    def ease(u):
        u = min(1,max(0,u))
        return u*u*(3-2*u)
    for v in bm.verts:
        x,y,_ = v.co
        r = hypot(x,y)
        k = v[skim]
        u = y/r
        opening = ease((abs(u-.022)-.020)/.069)
        right = .41 + .59*ease((abs(u-.378+.033*k)-.019)/.069)
        edge = ease((.65-abs(u))/.13)
        fall = ease((24.-r)/10.) if k>.5 else ease((70.-r)/46.)
        v[opacity] = opening*right*edge*fall if x<0 else 0.
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if not any(v[opacity] for v in f.verts)],context='FACES')
    bm.to_mesh(mesh)
    bm.free()
    spray = bpy.data.objects.new('LIFE_Fans under right window',mesh)
    bpy.data.collections['LIFE'].objects.link(spray)
    spray.parent = source
    # The high fine fraction rides just clear of the original distribution
    # throughout the brief overlap, without any coincident faces.
    spray.location.z = .011
    spray.hide_render = True
    spray.keyframe_insert('hide_render',frame=1)
    spray.hide_render = False
    spray.keyframe_insert('hide_render',frame=2)
    spray.visible_shadow = spray.visible_diffuse = spray.visible_glossy = False
    mat = bpy.data.materials.new('LIFE_S1 Sunlit fines')
    mesh.materials[0] = mat
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    def node(kind):
        n = tree.nodes.new('ShaderNode'+kind)
        i = len(tree.nodes)-1
        n.location = (195*(i%9),-432*(i//9))
        return n
    def put(n,i,x):
        if isinstance(x,bpy.types.NodeSocket):
            tree.links.new(x,n.inputs[i])
        else:
            n.inputs[i].default_value = x
    def op(kind,*args):
        n = node('Math')
        n.operation = kind
        for i,x in enumerate(args):
            put(n,i,x)
        return n.outputs[0]
    def mad(x,y,z):
        return op('MULTIPLY_ADD',x,y,z)
    def mul(x,y):
        return op('MULTIPLY',x,y)
    def attr(key):
        n = node('Attribute')
        n.attribute_name = key
        return n.outputs['Fac']
    def keys(name,poses):
        n = node('Value')
        n.name = name
        for j,value in poses:
            n.outputs[0].default_value = value
            n.outputs[0].keyframe_insert('default_value',frame=j)
        return n.outputs[0]
    travel = keys('Travel',[(-9,-10*58/24),(241,240*58/24)])
    density = keys('Density',[(j,d) for j,_,d in base.DUST_PASS])
    transfer = keys('Transition',[(1,0.),(18,.59),(38,1.)])
    for curve in tree.animation_data.action.fcurves:
        if 'Travel' in curve.data_path:
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'
    local = node('TexCoord').outputs['Object']
    separate = node('SeparateXYZ')
    put(separate,0,local)
    n = node('VectorMath')
    n.operation = 'LENGTH'
    put(n,0,local)
    radius = n.outputs['Value']
    low = attr('FLOW_Core.Skim')
    # Finite erosion ring, pressure extrema on opposite sides of the
    # throat. Sort according to the time the fines have been in flight.
    lateral = separate.outputs[1]
    side = op('TANH',mul(.49,lateral))
    bearing = op('DIVIDE',mad(side,mad(low,-1.53,2.06),lateral),radius)
    born = mad(radius,mad(low,1-1/.69,-1.),travel)
    uv = node('CombineXYZ')
    put(uv,0,mad(bearing,1/1.6,.5))
    put(uv,1,mad(born,1/765,125/765))
    tex = node('TexImage')
    tex.image = _launch_map()
    tex.extension = 'EXTEND'
    put(tex,0,uv.outputs[0])
    channels = node('SeparateColor')
    put(channels,0,tex.outputs[0])
    top,bottom,fleck = channels.outputs[:3]
    pulse = mad(low,op('SUBTRACT',bottom,top),top)
    opacity = mul(mul(transfer,density),mul(attr('LIFE_Plume spread'),pulse))
    opacity = mul(opacity,mad(low,-.10,.78))
    # Mild opposition effect without a white blanket in the forward view.
    n = node('VectorMath')
    n.operation = 'DOT_PRODUCT'
    put(n,0,node('NewGeometry').outputs['Incoming'])
    put(n,1,base.LM_SUN)
    phase = op('POWER',op('MAXIMUM',0.,n.outputs['Value']),10.)
    albedo = mul(mad(phase,.57,.47),mad(fleck,.49,.75))
    tint = node('VectorMath')
    tint.operation = 'SCALE'
    put(tint,0,(.204,.206,.218))
    put(tint,'Scale',albedo)
    dust = node('BsdfDiffuse')
    put(dust,'Color',tint.outputs[0])
    put(dust,'Roughness',.68)
    mix = node('MixShader')
    put(mix,0,opacity)
    put(mix,1,node('BsdfTransparent').outputs[0])
    put(mix,2,dust.outputs[0])
    put(node('OutputMaterial'),'Surface',mix.outputs[0])

def _wash(scene):
    """The two panes return a little of the bright regolith into the
    dark side of the print. A wide, weak internal scatter, ahead of AgX.
    No black offset. The incident light changes with the view."""
    if not scene.use_nodes:
        return
    nt = scene.node_tree
    tone = nt.nodes.get('LOOK_Print')
    if not tone:
        return
    downstream = [link.to_socket for link in tone.outputs[0].links]
    blur = nt.nodes.new('CompositorNodeBlur')
    blur.filter_type = 'FAST_GAUSS'
    blur.use_relative = False
    blur.inputs['Size'].default_value = (550.,550.)
    blur.location = tone.location + Vector((0,-380))
    nt.links.new(tone.outputs[0],blur.inputs[0])
    wash = nt.nodes.new('CompositorNodeMixRGB')
    wash.name = 'S1_Optical scatter'
    wash.location = tone.location + Vector((210,-200))
    wash.inputs[0].default_value = .019
    nt.links.new(tone.outputs[0],wash.inputs[1])
    nt.links.new(blur.outputs[0],wash.inputs[2])
    for s in downstream:
        nt.links.new(wash.outputs[0],s)


def _rays():
    """Small, low fractured ejecta. Extend the actual RANGE slab field at
    its near boundary. Leave the marker's talus and its bed entirely alone."""
    import random
    import region_range as rr
    rng = random.Random(6231)
    if 'RANGE_Fractured basalt' not in bpy.data.materials:
        return
    batch = rr._Deposit()
    cache = {}
    for j,(x,y,d,n) in enumerate((
            (-16.5,9.39,.32,7), (-18.6,10.14,.26,5), (-22.65,11.94,.31,4),
            (-20.48,10.56,.19,3), (-27.07,13.07,.43,6), (-17.24,11.9,.16,3),
            (-15.4,8.92,.145,4), (-24.6,-5.26,.23,3), (-29.2,14.35,.19,3))):
        for k in range(n):
            a,b,w = x,y,d
            if k:
                a += rng.gauss(0,.82)
                b += rng.gauss(0,.43)
                w *= rng.uniform(.14,.66)
                if (a-x)**2+(b-y)**2 < (.8*d)**2:
                    continue
            rr._block(batch,a,b,w,rng.uniform(-130,140),8 if not k else 4,rng,cache,j)
    batch.link(bpy.data.collections['RANGE'],'Window spalls',base.ob(base.GROUND),
               bpy.data.materials['RANGE_Fractured basalt'])


def apply():
    scene = bpy.context.scene
    cam = scene.camera
    _handles(cam)
    cam.data.lens = 34.58
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36.
    cam.data.dof.focus_object = None
    cam.data.dof.focus_distance = 18.4
    cam.data.dof.aperture_blades = 9
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 16.
    _ground_return()
    _wash(scene)
    _rays()
    _fans()
    _panel_return(scene)

    # Retain more detail in the window clips at the corners. Keep the
    # single, replaceable lens pass built in look and the I/J exposure.
    if scene.use_nodes and scene.node_tree:
        fall = scene.node_tree.nodes.get('FILM_lens_fall')
        if fall and fall.operation == 'MULTIPLY_ADD':
            fall.inputs[1].default_value = -.18

    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.042)
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 8
    # The panels are enclosed in the opaque hull. Cull only their fine
    # back fittings outside the field of the window lens.
    for ob in scene.objects:
        if ob.type in ('MESH','CURVE','FONT') and ob.name.startswith(('CHECK_', 'BLUE_', 'HAND_')):
            ob.hide_render = True
        if ob.name.startswith('ORB_Core.'):
            ob.hide_render = True
    # The two films have only a weak return at this viewing angle. Retain
    # both panes, but send almost all of the light straight through.
    for suffix in ('Pane1','Pane2'):
        pane = base.ob('CAB_Core.LMP.' + suffix)
        tree = pane.active_material.node_tree
        mix = next(n for n in tree.nodes if n.type=='MIX_SHADER')
        mix.inputs[0].default_value = .017
        tr = next(n for n in tree.nodes if n.type=='BSDF_TRANSPARENT')
        tr.inputs[0].default_value = (.938,.942,.948,1.)
    filmlook.motion_blur(scene, shutter=.25)
    scene.frame_set(1)
