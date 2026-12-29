"""Flight 376 · bars 35–36 · Two lines in the dark."""
from math import atan, atan2, radians, cos, sin
import bpy
from mathutils import Vector
import base
import filmlook
import shared

MOUNT = (-36.62, 11.61, -1.091)
LENS = 44.5
PIN = .360
FOCUS = 4.90


def _mount(scene, pos=MOUNT, lens=LENS, pin=PIN, focus=FOCUS, stop=11.):
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    cam.location = pos
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = lens
    d.clip_end = 1200000.
    d.dof.focus_object = None
    d.dof.focus_distance = focus
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'close', fstop=stop)

    # Fixed port mount. Earth vertical is up. Let the tip lift against
    # the slit on the existing flex, then settle the slit onto row 864.
    nav = base.world(base.NAV) - Vector(pos)
    yaw = atan2(-nav.x, nav.y) + atan((pin - .5) * 36. / lens)
    # The cream peak is 3.216 degrees below horizontal. Leave one
    # tenth of the 20.25 mm gate height between the peak and centre.
    pitch = radians(3.216) + atan(.10 * 20.25 / lens)
    for f in range(-3, 118):
        t = (f - 1) / 111.
        # Bake residual pitch and yaw into the file, including handles.
        a = yaw + radians(.273 * (.5 - t) + .017 * sin(7.15*t + .7) + .006 * cos(18.7*t))
        b = pitch + radians(.487 * (1 - t) + .029 * sin(7.2*t - 1.2) + .009 * sin(17.9*t + .54))
        sightline = Vector((-cos(b)*sin(a), cos(b)*cos(a), -sin(b)))
        cam.rotation_euler = sightline.to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('rotation_euler', frame=f)
    for fc in cam.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _slit():
    # Balance the same rim seen in the sky and in the varnish. Lose
    # some western light and let a little dust show through the cream.
    m = bpy.data.materials.get('E_Air.rim')
    if m and m.use_nodes:
        ramps = {'LOOK_Cloud transmission': (-.95, -.37, .22, 1.52),
                 'LOOK_Thin path': (-.062, -.040, 1., 0.)}
        for label, limits in ramps.items():
            n = m.node_tree.nodes.get(label)
            if n:
                for i, v in enumerate(limits, 1):
                    n.inputs[i].default_value = v
        # Keep the near return subordinate to the narrow opening aft.
        gloss = m.node_tree.nodes.get('LOOK_Catches')
        if gloss:
            gloss.inputs[1].default_value = -.413


def _strip(scene, name, azimuth, elevation, size, watts, colour):
    """Parts of the luminous atmosphere caught at grazing incidence."""
    group = bpy.data.collections.get('LOOK_Airframe')
    if not group:
        return
    d = bpy.data.lights.new(name, 'AREA')
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.light_linking.receiver_collection = group
    d.shape = 'ELLIPSE'
    d.size, d.size_y = size
    d.color = colour
    d.energy = watts
    p = base.world((43.2, -10.8, -1.04))
    v = shared._bearing(azimuth, elevation)
    o.location = p + 65. * v
    o.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
    o.visible_diffuse = o.visible_volume_scatter = False
    # Feather all the way to the edge. A bare lamp leaves a cutout
    # in the paint at this angle, particularly over the hinge.
    d.use_nodes = True
    t = d.node_tree
    co = t.nodes.new('ShaderNodeTexCoord')
    co.location = (-720, -335)
    radius = t.nodes.new('ShaderNodeVectorMath')
    radius.operation = 'DISTANCE'
    radius.inputs[1].default_value = (.5, .5, 0.)
    t.links.new(co.outputs['UV'], radius.inputs[0])
    radius.location = (-500, -335)
    fade = t.nodes.new('ShaderNodeMapRange')
    fade.location = (-280, -285)
    fade.interpolation_type = 'SMOOTHSTEP'
    for i, value in enumerate((.04, .52, 1., 0.), 1):
        fade.inputs[i].default_value = value
    t.links.new(radius.outputs['Value'], fade.inputs[0])
    t.links.new(fade.outputs[0], t.nodes['Emission'].inputs['Strength'])


def _ruby(scene):
    """Scattered red just at the foot of the glass, following its lattice."""
    lens = bpy.data.objects.get('TIP_Port_Cover')
    group = bpy.data.collections.get('LOOK_Airframe')
    if not lens or not group or lens.type != 'MESH' or not lens.data.vertices:
        return
    target = Vector(base.NAV) + Vector((-.028, -.023, .040))
    close = min(lens.data.vertices, key=lambda p: (target - p.co).length_squared)
    if (target - close.co).length > .038:
        return
    d = bpy.data.lights.new('S5_Port spill', 'POINT')
    o = bpy.data.objects.new(d.name, d)
    scene.collection.objects.link(o)
    o.parent = lens
    o.parent_type = 'VERTEX'
    o.parent_vertices[0] = close.index
    o.location = (.115, .070, .104)
    o.light_linking.receiver_collection = group
    o.visible_volume_scatter = False
    d.energy = 1.64
    o.visible_glossy = False
    d.color = (1., .013, .006)
    d.shadow_soft_size = .057
    d.cycles.max_bounces = 1


def _shells():
    """Separate the removable painted skins at their real joints. Keep
    the bend, pressure keys, custom normals and attributes on both banks."""
    import bmesh
    import numpy as np

    def separate(host, cuts):
        mesh = host.data
        normal = np.empty(len(mesh.loops)*3, np.float32)
        mesh.corner_normals.foreach_get('vector', normal)
        # Remember the original corner normals across the rolled edge.
        # A new open border would otherwise show up in the reflected sky.
        tag = mesh.attributes.new('S5_roll', 'FLOAT_VECTOR', 'CORNER')
        tag.data.foreach_set('vector', normal)

        def cut(ob, mask):
            me = ob.data
            m = bmesh.new()
            m.from_mesh(me)
            drop = [f for f, remove in zip(m.faces, mask) if remove]
            bmesh.ops.delete(m, geom=drop, context='FACES')
            m.to_mesh(me)
            m.free()
            me.update()
            tag = me.attributes['S5_roll']
            ns = np.empty(len(me.loops)*3, np.float32)
            tag.data.foreach_get('vector', ns)
            me.attributes.remove(tag)
            me.normals_split_custom_set(ns.reshape(-1,3))
            me.update()

        used = np.zeros(len(mesh.polygons), dtype=bool)
        for region, label, faces in cuts:
            # The individual skins retain their attributes and lattice,
            # so each can take its own polish under the same light.
            ob = host.copy()
            ob.name = region+'_'+label
            ob.data = mesh.copy()
            ob.data.name = ob.name
            bpy.data.collections[region].objects.link(ob)
            bpy.data.collections['LOOK_Airframe'].objects.link(ob)
            cut(ob, ~faces)
            used |= faces
        cut(host, used)

    wing = bpy.data.objects[base.OGIVE]
    me = wing.data
    slot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('material_index',slot)
    outer = np.array([f.center.y < -8.49 for f in me.polygons])
    separate(wing, [(region, name, outer & (slot == me.materials.find(base.skin(region).name)))
                    for region, name in (('SKIN','Outer upper sheet'),('EDGE','Outer nose skins'))])
    tip = bpy.data.objects['E_001.Port.Tip']
    # Follow the camber line to separate the upper sheet from the belly.
    face = np.array([f.center.z > .5*(base.Z(f.center.x, f.center.y) +
                                      base.Z(f.center.x, f.center.y,False))
                     for f in tip.data.polygons])
    separate(tip,[('TIP','Port upper shell',face)])


def _balance(scene):
    """Open the crests facing the pale strip. Keep the bases in shadow."""
    gains = {
        'LOOK_BANKS radiance': (1.32, 1.28, 1.19),
        'LOOK_DISTANT radiance': (1.55, 1.53, 1.52),
        'LOOK_TOWERS radiance': (1.44, 1.42, 1.42),
        'LOOK_MOTION radiance': (3.86, 3.52, 2.95),
    }
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        for node in m.node_tree.nodes:
            factor = gains.get(node.label)
            if not factor:
                continue
            if node.label == 'LOOK_BANKS radiance':
                source = next(n.to_node for n in node.outputs[0].links)
                if source.label == 'Eastern horizon through dust':
                    factor = (3.24, 2.67, 2.32)
                elif source.label == 'Diffuse light between lobes':
                    factor = (1.18, 1.18, 1.18)
            v = node.inputs[1].default_value
            v[:] = tuple(c*k for c,k in zip(v,factor))

    # Separate the warm, deep dust from the much closer blue ice.
    dust = bpy.data.materials['LIFE_EMIT_Suspended']
    next(n for n in dust.node_tree.nodes if n.label == 'Airlight').inputs['Strength'].default_value = 1.96

    # Upper curls facing outward still catch the light of the horizon.
    tower = bpy.data.materials['TOWERS_EMIT_Droplets']
    tint = next(n for n in tower.node_tree.nodes if n.label == 'Totality')
    sky = tint.inputs[3].links[0].from_node
    sky.inputs[1].default_value = .0108
    sky.inputs[2].default_value = .0067

    # Reduce colour separation in the lens. The real blue
    # shoulder above the cream remains in the sky and its reflection.
    scene.node_tree.nodes['FILM_lens_glass'].inputs['Dispersion'].default_value = .00066

    # Light transmitted through the exposed shoulder of the ruby glass.
    # Keep the core's keyed 8 and the common contact timing intact.
    lens = bpy.data.objects['TIP_Port_Cover']
    for sample in lens.data.color_attributes['TIP_Filter'].data:
        r, g, b, a = sample.color
        sample.color = (min(.997, r*1.87), min(.997,g*1.35), min(.997,b*1.31), a)

    # Transmitted light just reaches the rounded ground edge of the glass.
    heel = bpy.data.materials['TIP_FrostedHeel']
    press = heel.node_tree.nodes['Principled BSDF']
    press.inputs['Emission Color'].default_value = (1.,.016,.007,1.)
    press.inputs['Emission Strength'].default_value = .84
    heel.cycles.emission_sampling='NONE'

    # Keep the entrance pose and the crest near bar 36. Carry the
    # mechanical tremor along with the slow bend on the common lattice.
    keys = bpy.data.objects['E_Flex'].data.shape_keys
    for fc in keys.animation_data.action.fcurves:
        if 'Port' in fc.data_path:
            for k in fc.keyframe_points:
                f = k.co.x
                k.co.y *= 1. + .44 * min(1., max(0., (f-1.)/16.))
            fc.update()


def _tooling():
    """Pressed lap joints, screw collars and the trails under them. Chart
    in aircraft plan, so flex in Z can't make the enamel slide on the ribs."""
    import numpy as np
    import region_skin as skin
    rng = np.random.default_rng(37634)
    dx = .00125
    w,h = 4480,2656
    x0,s0 = 39.1,8.45
    # RGB store loss of paint, change of gloss and local height, all with
    # neutral at 128. This is material data, never a projected reflection.
    a = np.zeros((h,w,4),dtype='f')
    x = x0+(np.arange(w,dtype='f')+.5)*dx
    s = s0+(np.arange(h,dtype='f')+.5)*dx
    def patch(cx,cy,u,v):
        i,j = np.searchsorted(x, (cx-u, cx+u))
        k,l = np.searchsorted(s, (cy-v, cy+v))
        return a[k:l,i:j], x[None,i:j]-cx,s[k:l,None]-cy

    def g(d,r):
        return np.exp(-np.square(d/r))

    def lap(xa,xb,ss,power):
        b,u,v=patch(.5*(xa+xb),ss,.5*(xb-xa),.094)
        q = v+.00024*np.sin(27*u)+.00012*np.cos(183*u)
        fade = .82+.14*np.sin(7*u)+.064*np.sin(68*u)
        seam = g(q,.00245)
        rim = g(q-.0036,.0023)
        halo = g(q-.005,.015)
        b[:,:,0] += power*fade*(-.59*seam+.105*rim-.067*halo)
        b[:,:,1] += power*fade*(.44*seam-.12*rim+.08*halo)
        b[:,:,2] += power*fade*(-.185*seam+.10*rim+.064*halo-.09*g(q+.024,.029))
        # The exposed side of the lap was cleaned back after sealing.
        b[:,:,3] += power*fade*(.34*seam+.065*halo)
        for offset, weight, phase in ((.021,1.02,.0),(-.017,.66,.016)):
            for j,xx in enumerate(np.arange(xa+.025+phase,xb,.033)):
                yy = ss+offset+rng.normal(0,.00052)
                d,X,Y = patch(xx,yy,.017,.017)
                rr = np.hypot(X,Y)
                k = power*weight*rng.uniform(.30,1.19)*(.85+.19*sin(7*xx))
                head = g(rr,.0056)
                annulus = g(rr-.0058,.00132)
                land = g(rr-.0079,.00142)
                # A thin burnish remains on one side of some struck heads.
                theta = j*2.41 + ss*3.7
                brush = np.maximum(0.,(X*cos(theta)+Y*sin(theta))/.008)
                arc = land*brush*max(0.,cos(j*1.43+ss))
                d[:,:,0] += k*(-.37*head-.34*annulus+.17*land+.39*arc)
                d[:,:,1] += k*(-.12*head+.32*annulus-.19*arc)
                d[:,:,2] += k*(-.17*head-.106*annulus+.054*land+.083*arc)
                d[:,:,3] += k*(.26*head+.37*annulus-.35*arc)
                # Uneven runs of worn polish and old grey sealant in the airflow.
                if rng.random() < .20:
                    L = rng.uniform(.04,.28)
                    d,X,Y=patch(xx+L/2,yy,L/2,.022)
                    q = X/L+.5
                    drag = g(Y+.005*q,.0029+.006*q)*np.square(1.-q)
                    d[:,:,0]-=.18*drag
                    d[:,:,1]+=.19*drag
    for ss,power in ((9.08,1.0),(9.68,1.),(10.28,.56),(10.88,.69),(11.41,.45)):
        lap(max(x0,base.LE(ss)+.58),44.6,ss,power)
    # Brush-out in the lee of each joint. Work the old primer into
    # the satin on the replacement sheet without an overall dirt veil.
    for xa,xb,low,high,tone,sheen in (
            (40.05,43.28,9.08,9.68,-.063,.036),
            (40.05,43.28,9.68,10.28,.026,-.010),
            (39.1,40.05,8.49,9.08,-.045,.042),
            (39.1,40.05,9.08,9.68,.05,-.033),
            (40.05,43.28,10.28,10.88,-.043,.056)):
        b,u,v=patch((xa+xb)/2,(low+high)/2,(xb-xa)/2,(high-low)/2)
        b[:,:,0]+=tone
        b[:,:,1]+=sheen
    for cx,cy,scale in ((40.05,8.84,.40),(40.05,9.102,.31),
                        (40.05,9.28,.46),(41.06,9.70,.30),(41.75,9.89,.20),
                        (43.28,10.31,.31)):
        for k in range(13):
            L=rng.uniform(.25,1.)*scale
            b,u,v=patch(cx+L*.44,cy+rng.normal(0,.017),.64*L,.043)
            t=u/L+.44
            streak=g(v+rng.uniform(-.019,.019)*t,rng.uniform(.0017,.0075))
            streak*=g(t-.26,.34)
            b[:,:,0]-=rng.uniform(.01,.11)*streak
            b[:,:,1]+=rng.uniform(-.05,.12)*streak
    # Spanwise breaks already exist in the geometry at 40.05 and 43.28.
    for station in (40.05,43.28):
        b,u,v = patch(station,10.,.18,2.)
        seam = g(u,.004)
        edge = g(u-.007,.004)
        b[:,:,0] += -.38*seam-.10*g(u-.028,.033)+.165*edge
        b[:,:,1] += .32*seam+.081*g(u-.028,.033)-.09*edge
        b[:,:,2] += -.14*seam+.14*edge-.115*g(u+.04,.031)
        b[:,:,3] += .25*seam
    # Three inspection discs in the return from the high blue sky.
    # The turned edge breaks through the paint in uneven arcs.
    for j in (22,23,24):
        xx = skin.COVER_X0+skin.COVER_PITCH*j
        r = skin.SMALL if j%3 else skin.LARGE
        yy = skin.COVER_ROWS[-1]
        b,u,v = patch(xx,yy,.29,.24)
        phi = np.arctan2(v,u)
        d = np.hypot(u,v)-r
        worn = .63+.26*np.sin(6*phi+j)+.12*np.cos(17*phi)
        rim = g(d,.0029)*(.61+.45*worn)
        run = g(d-.017,.017)*worn
        b[:,:,0] += -.28*rim-.14*run
        b[:,:,1] += .31*rim-.16*run
        b[:,:,2] += -.16*rim+.077*run-.11*g(d+.018,.016)
        b[:,:,3] += .38*rim
        if j == 24:
            continue
        # The two smaller covers use the same six painted-in slotted
        # fasteners as the nearer access plugs. Only the crowns show.
        screws=skin.Sheet()
        for k in range(6):
            theta = k*skin.TURN/6 + (.196 if j==22 else -.05)
            cx = xx + skin.PLUG_BOLT_CIRCLE*cos(theta)
            cy = yy + skin.PLUG_BOLT_CIRCLE*sin(theta)
            paint = rng.uniform(.13,.72)
            drive = skin.blend(skin.STEEL, skin.PAINT, paint)
            lip = skin.blend(skin.HONED,skin.KEY,paint)
            screws.round(cx,cy,24,[(.00070,.00025,skin.SLOT,.0037),
                (.00114,.00048,lip,.0037),(.00495,.00050,drive),
                (.00574,.00029,skin.SLOT),(.00622,.00023,skin.SEAL),
                (.00730,.00025,skin.PAINT),(.0081,.00012,skin.WHITE)],
                rng.uniform(-3.,3.),slot=True,worn=paint<.43,cap=True,paint=paint)
            b,u,v=patch(cx,cy,.06,.028)
            groove=g(np.hypot(u,v)-.006,.0017)
            b[:,:,0]-=.22*groove
            b[:,:,3]+=.23*groove
            if k==2 or k==5:
                drag=g(u-.025,.027)*g(v-.067*u,.002)
                b[:,:,0]-=.28*drag
                b[:,:,1]+=.23*drag
        label='Outboard plug screws %02d'%j
        screws.emit(label,bpy.data.collections['SKIN'],bpy.data.materials['SKIN_Inspection'])
        bpy.data.collections['LOOK_Airframe'].objects.link(bpy.data.objects['SKIN_'+label])
    img=bpy.data.images.new('S5 • upper skin impressions',width=w,height=h,alpha=True,is_data=True)
    img.alpha_mode='CHANNEL_PACKED'
    img.colorspace_settings.name='Non-Color'
    neutral=128./255.
    np.clip(a+neutral,0.,1.,out=a)
    img.pixels.foreach_set(a.ravel())
    img.update()
    img.pack()
    # The same chart covers the real inspection lids and the surrounding
    # outside sheet. The lower face and the turned leading edge stay clean.
    for mat in (base.skin('SKIN'),bpy.data.materials['SKIN_Inspection']):
        tree = mat.node_tree
        p = tree.nodes['Principled BSDF']
        def node(kind,i,j):
            n = tree.nodes.new('ShaderNode'+kind)
            n.location=(p.location.x+i*215,p.location.y+j*215)
            return n
        def put(port,s):
            if isinstance(s,(int,float,tuple)):
                port.default_value=s
            else:
                tree.links.new(s,port)
        def op(kind,i,j,*args):
            n=node('Math',i,j)
            n.operation=kind
            for port,src in zip(n.inputs,args):
                put(port,src)
            return n.outputs[0]
        def old(key):
            port=p.inputs[key]
            return port.links[0].from_socket if port.is_linked else port.default_value

        loc=node('TexCoord',-10,-12)
        uv=node('VectorMath',-9,-12)
        uv.operation='MULTIPLY_ADD'
        put(uv.inputs[0],loc.outputs['Object'])
        put(uv.inputs[1],(1./(w*dx),-1./(h*dx),0.))
        put(uv.inputs[2],(-x0/(w*dx),-s0/(h*dx),0.))
        tex=node('TexImage',-8,-12)
        tex.image=img
        tex.extension='EXTEND'
        put(tex.inputs[0],uv.outputs[0])
        rgb=node('SeparateXYZ',-6,-12)
        put(rgb.inputs[0],tex.outputs['Color'])
        val,gloss,height=rgb.outputs
        tone=node('VectorMath',-3,-11)
        tone.operation='SCALE'
        put(tone.inputs[0],old('Base Color'))
        put(tone.inputs[3],op('MULTIPLY_ADD',-5,-11,val,1.68,1.-1.68*neutral))
        put(p.inputs['Base Color'],tone.outputs[0])
        rough=op('MULTIPLY_ADD',-5,-12,gloss,.42,-neutral*.42)
        put(p.inputs['Coat Roughness'],op('MAXIMUM',-2,-12,.025,
            op('ADD',-3,-12,old('Coat Roughness'),rough)))
        lift=op('MULTIPLY_ADD',-5,-13,tex.outputs['Alpha'],-1.78,1.+neutral*1.78)
        put(p.inputs['Coat Weight'],op('MULTIPLY',-3,-13,old('Coat Weight'),lift))
        bump=node('Bump',-3,-14)
        bump.inputs['Distance'].default_value=.00082
        bump.inputs['Strength'].default_value=.83
        put(bump.inputs['Height'],height)
        put(bump.inputs['Normal'],old('Normal'))
        for nm in ('Coat Normal','Normal'):
            put(p.inputs[nm],bump.outputs['Normal'])


def _red_layer(scene):
    """The dye bloom from the red-sensitive layer stays close to the core."""
    tree=scene.node_tree
    node=tree.nodes['FILM_lens_halation']
    feed=node.inputs['Image']
    source=feed.links[0].from_socket
    x,y=node.location
    split=tree.nodes.new('CompositorNodeSeparateColor')
    split.location=(x-1140,y-1540)
    tree.links.new(source,split.inputs[0])
    def calc(i,op,a,b):
        n=tree.nodes.new('CompositorNodeMath')
        n.location=(x-960+175*i,y-1540)
        n.operation=op
        tree.links.new(a,n.inputs[0])
        if isinstance(b,float):
            n.inputs[1].default_value=b
        else:
            tree.links.new(b,n.inputs[1])
        return n.outputs[0]
    excess=calc(1,'SUBTRACT',split.outputs[0],calc(0,'MULTIPLY',split.outputs[1],3.5))
    core=calc(3,'MAXIMUM',calc(2,'SUBTRACT',excess,.45),0.)
    soft=filmlook._blur(tree,'S5 • red scatter',core,22.,x-260,y-1540)
    bloom=filmlook._mix(tree,'S5 • emulsion','MULTIPLY',soft,(.142,.004,.002,1.),x=x-60,y=y-1540)
    signal=filmlook._mix(tree,'S5 • ruby','ADD',source,bloom,x=x-55,y=y-1250)
    tree.links.new(signal,feed)


def _polish():
    """Ease the rolled crown and the overspray at the outer lamp."""
    import numpy as np
    ob=bpy.data.objects['EDGE_Outer nose skins']
    for layer, scale in (('EDGE_Fit',(.77,.77,1.)),('EDGE_Film',(1.,.88,.76))):
        attr=ob.data.attributes[layer]
        vals=np.empty(len(attr.data)*3, np.float32)
        attr.data.foreach_get('vector',vals)
        vals.reshape((-1,3))[:] *= scale
        attr.data.foreach_set('vector',vals)
    ob=bpy.data.objects['TIP_Port upper shell']
    coat=ob.data.attributes['TIP_Clearcoat']
    for p in coat.data:
        p.value=max(.019,p.value*.87)
    # Retain a little of the blue shoulder reflected in the joint.
    m=bpy.data.materials['E_Air.rim']
    t=m.node_tree
    n=next(n for n in t.nodes if n.type=='EMISSION')
    c=n.inputs['Color']
    rgb=c.links[0].from_socket
    sat=t.nodes.new('ShaderNodeHueSaturation')
    sat.location=(n.location.x-260,n.location.y+185)
    sat.inputs['Saturation'].default_value=.68
    t.links.new(t.nodes['LOOK_Path'].outputs['Is Glossy Ray'],sat.inputs['Fac'])
    t.links.new(rgb,sat.inputs['Color'])
    t.links.new(sat.outputs[0],c)


def apply():
    scene = bpy.context.scene
    cap = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.022)
    scene.cycles.samples = cap
    scene.cycles.adaptive_min_samples = 24
    filmlook.motion_blur(scene, .5)
    scene.view_settings.exposure = .475
    _mount(scene)
    _slit()
    _strip(scene, 'S5_Blue shoulder', -58.15, 2.05,
           (29.0, 5.55), 205., (.48, .68, .91))
    _strip(scene, 'S5_Cream opening', -48.5, -3.25,
           (24., .53), 111., (1., .945, .72))
    _ruby(scene)
    # Partial builds for other departments can omit surfaces or the look.
    if (bpy.data.collections.get('LOOK_Airframe') and
        all(bpy.data.collections.get(n) for n in ('TIP','SKIN','EDGE','TOWERS','LIFE'))):
        _shells()
        _balance(scene)
        _tooling()
        _polish()
        _red_layer(scene)
    scene.frame_set(1)
