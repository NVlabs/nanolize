"""Four holes. Follow the silver edge towards the gate."""
import math
import numpy as np

import bpy
from mathutils import Vector, Matrix
import base
import filmlook
import craft


def _head(x, y, z):
    """Millimetres from the aperture, on the tilted machine."""
    return base.M(0, x*.001, y*.001, z*.001)


def _station(cam, pos, uv, roll, point=(10.2, 2.7, 109.1)):
    # Framing mark on the free leg of the loop. Resolve the nodal point
    # and required direction with roll measured about the optical axis.
    origin = _head(*pos)
    u, v = uv
    a = math.radians(roll)
    x, y = (u-.5)*36/cam.data.lens, (.5-v)*20.25/cam.data.lens
    x, y = x*math.cos(a)-y*math.sin(a), x*math.sin(a)+y*math.cos(a)
    d = (Vector(base.MACRO) - origin).normalized()
    pitch = math.asin(d.z*math.sqrt(1+x*x/(1+y*y))) - math.atan(y)
    pan = math.atan2(-d.x, d.y) + math.atan2(x, math.cos(pitch)-y*math.sin(pitch))
    rotation = (Matrix.Rotation(pan, 3, 'Z') @ Matrix.Rotation(math.pi/2+pitch, 3, 'X')
                @ Matrix.Rotation(a, 3, 'Z'))
    cam.location = origin
    cam.rotation_euler = rotation.to_euler('XYZ')
    # Bias 0.67 mm into the bend to keep the picture-side scratches
    # inside the sharp zone as well as the slightly nearer perforations.
    cam.data.dof.focus_distance = (_head(*point)-origin).dot(-rotation.col[2]) + .00067


def _camera(cam, lens, stop):
    data = cam.data
    cam.constraints.clear()
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.lens = lens
    data.sensor_width = 36
    data.sensor_fit = 'HORIZONTAL'
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None
    preset = filmlook.dof(cam, 'close', fstop=stop)
    # The normal close preset stops at f/11. At this reproduction
    # ratio the shivering print needs the smaller macro aperture.
    data.dof.aperture_fstop = max(preset['fstop'], stop)
    data.dof.aperture_blades = 8


def _trim(name, stops):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.exposure += stops


def _quality(scene):
    cap = scene.cycles.samples
    filmlook.quality(scene, 'close', threshold=.035)
    scene.cycles.max_bounces = 6
    scene.cycles.glossy_bounces = 3
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, .009)


def _glint(name, origin, aim, dims, rgb, watts, spread, twist=0):
    d = bpy.data.lights.new('S3_' + name, 'AREA')
    d.shape = 'RECTANGLE'
    d.size, d.size_y = [m*.001 for m in dims]
    d.spread = math.radians(spread)
    d.color = rgb
    d.energy = watts
    d.cycles.max_bounces = 1
    o = bpy.data.objects.new(d.name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = _head(*origin)
    basis = (_head(*aim)-o.location).to_track_quat('-Z','Y').to_matrix()
    o.rotation_euler = (basis @ Matrix.Rotation(math.radians(twist), 3, 'Z')).to_euler()
    return o


def _spill(scene):
    # The small work lamp behind the web is the key. Take the broad
    # reflections down so it can be seen right through the moving picture.
    for name, stops in (
        ('GATE_LAMP_thread_I', -2.37),
        ('LOOK_condenser', -3.6),
        ('LOOK_aperture return', -1.94),
        ('LOOK_cream enamel', -2.55),
        ('LOOK_opal return', -3.65),
        ('LOOK_east plaster', -4.7),
        ('LOOK_paper return', -5.2),
        ('LOOK_dirty port', -1.5),
        ('HEAD_LAMP_I_objective', -1.12),
        ('LOOK_outer lip', -1.12),
        ('REELS_LAMP_I_observation', -2),
        ('REELS_LAMP_I_service', -1),
        ('ROOM_LAMP_indirect', -4.7),
    ):
        _trim(name, stops)
    scene.view_settings.exposure -= .27

    # Small patches of light reflected into the loop by the polished guides.
    # Tungsten falls off across the band, crossed by cooler aperture spill.
    shoe = _glint('Shoe return', (6,22,87), (4,2,107), (22,3), (1,.58,.24), .00435, 74)
    # The bright patch in the guide slides across the print, falls
    # with the failing work light and returns over the rising joint.
    for f,x,z,gain in [(-4,14,84,.76),(19,11,87,1.12),(34,8,88,.66),
                       (41,6,87,1.),(49,3,86,1.17),(75,-2,88,.94),(89,-3,89,.89)]:
        shoe.location = _head(x,22,z)
        shoe.keyframe_insert('location',frame=f)
        shoe.data.energy = .00435*gain
        shoe.data.keyframe_insert('energy',frame=f)
    _glint('Gate rim', (-24,2,138), (13,8,115), (23,3), (.49,.76,1), .00113, 49)
    line = _glint('Condenser line', (-3,-22,111.2), (9,3,110), (20,3.75),
                  (.78,.91,1), .00030, 72, twist=33)
    line.data.shape = 'ELLIPSE'
    _glint('Flange', (70,105,114), (23,57,86), (42,13), (.81,.87,1), .00235, 55)
    hole = _glint('Pierced edge', (17,22,89), (13,4,113), (5,9), (.54,.81,1), .00185, 48)
    lip = _glint('Trap lip', (-8,15,73), (11,1,92), (28,5), (.60,.78,1), .00154, 50)
    # These two catch the same wandering arc. Their keys are local to S3.
    for lamp in (hole, lip):
        craft.flicker(lamp, amount=.11, frames_per_change=3.2, seed=31)


def _travel(cam):
    _camera(cam, 92, 32)
    # Keep some forward momentum at both cuts. Resolve focus throughout
    # the diagonal slide to avoid bowing away from the silver track.
    for frame in range(-2, 86, 3):
        u = (frame-1)/81
        t = .42*u + .58*u*u*(3 - 2*u)
        _station(cam, (154-49*t, -188+4*t, 242-40*t),
                 (.366+.028*t, .616+.078*t), 13.3)
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        cam.data.dof.keyframe_insert('focus_distance', frame=frame)
    for owner in (cam, cam.data):
        ad = owner.animation_data
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if bag:
                    for curve in bag.fcurves:
                        for k in curve.keyframe_points:
                            k.interpolation = 'BEZIER'
                            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
                        curve.update()


def apply():
    scene = bpy.context.scene
    _quality(scene)
    _spill(scene)
    _travel(scene.camera)
    _macro()
    scene.frame_set(1)


def _plate(node):
    w,h = node.image.size
    rgba = np.empty((h,w,4), dtype='f')
    node.image.pixels.foreach_get(rgba.ravel())
    return rgba


def _pack(node, img):
    from region_gate_print import pack
    node.image = pack('S3 '+node.image.name[5:], np.clip(img,0.,1.))


def _repair(node):
    # Adhesive squeezed out at both cut edges, clouded glue, air
    # blisters, a little greasy dirt caught along the butt joint.
    a = _plate(node)
    h,w = a.shape[:2]
    y,x = np.ogrid[:h,:w]
    y = ((y+.5)/h-.5)*22.8
    x = ((x+.5)/w-.5)*34.975
    scar,foam,tape = (a[:,:,i] for i in range(3))
    rng = np.random.default_rng(98021)
    noise = rng.standard_normal((h,w),dtype='f')
    lip = abs(y+.03492*x-.08) - 9.45
    lining = np.clip(.65+.23*np.sin(x*3.1)+.19*noise,.08,1.)
    scar += .67*np.exp(-((lip-.20)/.16)**2)*lining
    foam += .50*np.exp(-((lip+.23)/.16)**2)*lining
    foam += tape*(.035+.012*noise+.013*np.sin(x*2+y*.5))
    # A split in the glue where the two pieces do not quite meet.
    joint = y-.007*x-.018*np.sin(3.5*x)
    foam += np.exp(-(joint/.115)**2)*.74
    scar += .7*np.exp(-((joint-.19)/.10)**2)
    for u,v,rx,ry,slant in [(3.56,-3.8,1.10,.41,.23),(4.98,-3.4,.24,.16,.4),
                             (-5.81,1.8,.49,.24,-.27)]:
        r = (x-u)/rx
        t = (y-v+(x-u)*slant)/ry
        d = np.hypot(r,t)+.05*np.sin(r*4.0+t*3.)+.025*np.sin(t*11.)
        foam += .13*np.clip((1.-d)*6,0,1)+.61*np.exp(-((d-.83)/.16)**2)*np.clip(.55-.58*t,0,1)
        scar += .86*np.exp(-((d-1.02)/.16)**2)*np.clip(.72+.5*t,0,1)
    _pack(node,a)


def _spring(keys):
    # Keep the pulldown cyclic. Let the unsupported margins ripple
    # further than the drum centre, which is still constrained by tension.
    rest = keys.reference_key
    a = np.empty((len(rest.data),3),'f')
    rest.data.foreach_get('co',a.ravel())
    for name,scale in (('edge wave 0',2.8),('edge wave 1',2.8),
                       ('loop slack',1.32),('gate flutter',1.28),('torsion',1.45)):
        block = keys.key_blocks[name]
        v = np.empty_like(a)
        block.data.foreach_get('co',v.ravel())
        block.data.foreach_set('co',(a+scale*(v-a)).ravel())
    # Bring both the lifted corners and their matching print forward
    # two exposures. The sprockets still advance four pitches per frame.
    for fc in keys.animation_data.action.fcurves:
        if 'split perforation' in fc.data_path:
            for k in fc.keyframe_points:
                k.co.x -= 2
                k.handle_left.x -= 2
                k.handle_right.x -= 2
            fc.update()


def _macro():
    web = bpy.data.objects.get('GATE_I_positive | KS 1870')
    if not web:
        return
    _spring(web.data.shape_keys)
    nodes = web.active_material.node_tree.nodes
    for n in list(nodes):
        if n.type == 'MATH' and n.operation == 'SUBTRACT':
            if n.inputs[1].default_value in (base.GATE_SPLICE+.5,base.GATE_SPLICE+1.):
                n.inputs[1].default_value -= 2
        if n.type == 'MIX_RGB' and n.blend_type == 'MULTIPLY':
            if abs(n.inputs[2].default_value[1]-.815)<.001:
                n.inputs[2].default_value = (1.,.73,.335,1.)
        if n.type == 'TEX_IMAGE' and 'butt splice tape' in n.image.name:
            _repair(n)
            _pencil(n)
        if n.type == 'TEX_IMAGE' and 'edge print and variable area' in n.image.name:
            _sound(n)
        if n.type == 'TEX_IMAGE' and 'water positive' in n.image.name:
            _print(n)
    # Cool reflected light from the slot in the condenser skirt
    # grazes the service lid. Preserve the low value of the negative space.
    _glint('Oiler return',(-9,-34,116),(-38,-1,85),(31,12),(.70,.94,.87),.00104,70)
    mat = bpy.data.materials.get('GATE_sunken enamel')
    if mat:
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        mix = bsdf.inputs[0].links[0].from_node
        for i,gain in ((1,.70),(2,1.24)):
            mix.inputs[i].default_value = (.33*gain,.39*gain,.252*gain,1.)


def _sound(node):
    # A half-second of mono optical sound. Synthesise wheel noise and
    # the double knock of rail joints with a decaying, resonant ring.
    # Print the same signal on both sides of the opaque centre line.
    img = _plate(node)
    h,w = img.shape[:2]
    rng = np.random.default_rng(4077)
    t = np.arange(h)*.5/h
    noise = rng.normal(size=h)
    freqs = np.fft.rfftfreq(h,.5/h)
    high = np.fft.irfft(np.fft.rfft(noise)/(1+(freqs/1400)**2))
    low = np.fft.irfft(np.fft.rfft(noise)/(1+(freqs/157)**2))
    sound = .55*low+.097*high+.055*np.sin(2*np.pi*84*t)
    for time,weight in ((.027,.68),(.082,1.),(.292,.81),(.347,.49)):
        dt = (t-time)%.5
        ring = np.sin(2*np.pi*141*dt)+.52*np.sin(2*np.pi*495*dt+.44)+.28*high
        sound += weight*ring*np.exp(-dt/.034)*np.minimum(dt*520,1.)
    half = .234+.207*np.tanh(1.88*sound)
    x = (1-(np.arange(w)+.5)/w)*34.975
    lane = abs(x-6.35)
    k = lane<1.077
    reveal = np.clip(.5+31*(half[:,None]-abs(lane[k]-.559)),0.,1.)
    img[:,k,0] = .029+.65*reveal+rng.normal(0,.014,reveal.shape)
    _pack(node,img)


def _pencil(repair):
    # A broken stroke of chinagraph on the outside of the tape by a
    # stretched perforation. No added layer across the punched openings.
    from region_gate_print import pack
    h,w=456,672
    j,i=np.ogrid[:h,:w]
    x=((i+.5)/w-.5)*34.975
    y=((j+.5)/h-.5)*22.8
    rng=np.random.default_rng(1827)
    dist=y+4.63+.39*(x-14.95)-.062*np.sin(x*3.68)
    stroke=np.clip((.46-abs(dist))*7,0,1)*np.clip((2.33-abs(x-15.47))*2,0,1)
    stroke*=np.clip(.81+.16*np.cos(dist*25)+rng.normal(0,.17,(h,w)),0,1)
    a=np.ones((h,w,4),'f')
    a[:,:,:3]=stroke[:,:,None]
    nt=repair.id_data
    n=nt.nodes.new('ShaderNodeTexImage')
    n.image=pack('S3 carmine wax',a)
    n.extension='CLIP'
    nt.links.new(repair.inputs[0].links[0].from_socket,n.inputs[0])
    # Mix into the last optical density stage before surface response.
    scatter=next(p for p in nt.nodes if p.type=='BSDF_TRANSLUCENT')
    source=scatter.inputs[0].links[0].from_socket
    sockets=[l.to_socket for l in source.links]
    ink=nt.nodes.new('ShaderNodeMixRGB')
    ink.inputs[2].default_value=(.57,.009,.017,1.)
    nt.links.new(n.outputs[0],ink.inputs[0])
    nt.links.new(source,ink.inputs[1])
    for sock in sockets:
        nt.links.new(ink.outputs[0],sock)


def _print(node):
    # A finer contact sheet, still four perforations to the picture.
    # Keep the same river, wire, mill and camera travel as the other shots.
    import region_gate_print as lab
    size=lab.CELL
    try:
        lab.CELL=w,h=600,408
        node.image=lab.river()
    finally:
        lab.CELL=size
    a=_plate(node)
    nx,ny=lab.ATLAS
    v,u=np.ogrid[:h,:w]
    v=((v+.5)*2/h-1).astype('f')
    u=(1-(u+.5)*2/w).astype('f')
    rng=np.random.default_rng(4266)
    for i in range(nx*ny):
        im=a[i//nx*h:(i//nx+1)*h,i%nx*w:(i%nx+1)*w,:3]
        # Suppress residual orange in dense post shadows.
        im[:,:,0]=np.minimum(im[:,:,0],.99*im[:,:,1]+.007)
        t=2*math.pi*i/(nx*ny)
        loc=.484*math.sin(t-.63)
        # Small cross ripples break up long specular streaks.
        tide=np.sin(41*u+22*v+5*t)
        r=np.sin(193*v-57*u+1.8*tide+11*t)+np.cos(359*v+128*u-15*t)
        r+=np.sin(301*v-117*u+2.9*tide+17*t)
        lit=np.clip((im[:,:,1]-.021)*14.,0.,1.)*np.clip((v+.47)*95,0.,1.)
        grain=rng.normal(0,.011,(h,w)).astype('f')
        reflection=lit*(.024*r+np.maximum(0,r-1.75)**2*.32)
        im+=((grain+reflection)[:,:,None])
        # Fine, drooping return wire and the clips on each passing post.
        slide=(u+1.74*t/math.pi+1.18+.025*v)%1.74
        sag=.16+.173*(slide-.81)**2
        wire=np.exp(-((v-sag-.057)/.008)**2)
        im*=1.-.60*wire[:,:,None]
        for x0,wid in ((.197,.066),(1.07,.042)):
            dx=abs(slide-x0)
            post=np.clip((wid-dx)*115,0,1)
            clamp=np.clip((wid+.046-dx)*140,0,1)*np.clip((.034-abs(v-sag-.051))*145,0,1)
            im*=1.-.58*np.maximum(post,clamp)[:,:,None]
            rim=np.exp(-((slide-x0-wid+.013)/.008)**2)
            im+=((.011+.006*np.sin(v*37+t))*rim)[:,:,None]
        # Luminous windows break up the far shoreline.
        for shift,radius in ((-.066,.011),(.044,.016),(.111,.010)):
            light=np.exp(-((u-loc-shift)/radius)**2-((v+.544)/.017)**2)
            im+=light[:,:,None]*np.array([.51,.36,.15],dtype='f')
    src=node.image
    _pack(node,a)
    if not src.users:
        bpy.data.images.remove(src)
